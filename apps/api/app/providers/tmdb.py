import asyncio
import httpx
from typing import List, Optional, Dict, Any
from app.core.config import settings
from app.core.logging import logger
from app.providers.base import (
    MetadataProvider,
    MetadataSearchResult,
    MovieMetadata,
    SeriesMetadata,
    SeasonMetadata,
    EpisodeMetadata,
)
from app.providers.errors import (
    MetadataProviderError,
    MetadataProviderTimeout,
    MetadataProviderRateLimited,
    MetadataProviderAuthenticationError,
    MetadataProviderUnavailable,
    MetadataNotFound,
)


class TMDBProvider(MetadataProvider):
    """Production TMDB API Client with rate limiting, retries, and error normalization."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: Optional[float] = None,
        max_retries: Optional[int] = None,
    ):
        self.api_key = api_key or settings.TMDB_API_KEY
        self.base_url = (base_url or settings.TMDB_BASE_URL).rstrip("/")
        self.image_base_url = settings.TMDB_IMAGE_BASE_URL.rstrip("/")
        self.timeout = timeout or settings.TMDB_TIMEOUT_SECONDS
        self.max_retries = max_retries or settings.TMDB_MAX_RETRIES
        self._semaphore = asyncio.Semaphore(5) # Max 5 concurrent requests

    async def is_available(self) -> bool:
        return bool(self.api_key and len(self.api_key.strip()) > 5)

    def _format_image_url(self, path: Optional[str], size: str = "w500") -> Optional[str]:
        if not path:
            return None
        if path.startswith("http://") or path.startswith("https://"):
            return path
        return f"{self.image_base_url}/{size}/{path.lstrip('/')}"

    async def _request(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if not await self.is_available():
            raise MetadataProviderAuthenticationError(
                "TMDB API key is not configured or missing",
                provider="tmdb",
            )

        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        req_params = {
            "api_key": self.api_key,
            "language": settings.TMDB_LANGUAGE,
        }
        if params:
            req_params.update(params)

        attempt = 0
        backoff = 0.5

        async with self._semaphore:
            while True:
                attempt += 1
                try:
                    async with httpx.AsyncClient(timeout=self.timeout) as client:
                        response = await client.get(url, params=req_params)

                        # Success
                        if response.status_code == 200:
                            return response.json()

                        # Authentication error
                        if response.status_code in (401, 403):
                            raise MetadataProviderAuthenticationError(
                                f"Invalid or unauthorized TMDB API key (HTTP {response.status_code})",
                                provider="tmdb",
                            )

                        # Not Found
                        if response.status_code == 404:
                            raise MetadataNotFound(
                                f"Resource not found on TMDB: {endpoint}",
                                provider="tmdb",
                            )

                        # Rate limited
                        if response.status_code == 429:
                            retry_after = float(response.headers.get("Retry-After", backoff))
                            if attempt > self.max_retries:
                                raise MetadataProviderRateLimited(
                                    "TMDB rate limit exceeded and maximum retries reached",
                                    provider="tmdb",
                                    retry_after=retry_after,
                                )
                            logger.warning(f"TMDB rate limited, retrying in {retry_after}s...")
                            await asyncio.sleep(retry_after)
                            backoff *= 2
                            continue

                        # Transient server errors
                        if response.status_code in (500, 502, 503, 504):
                            if attempt > self.max_retries:
                                raise MetadataProviderUnavailable(
                                    f"TMDB server unavailable (HTTP {response.status_code})",
                                    provider="tmdb",
                                )
                            await asyncio.sleep(backoff)
                            backoff *= 2
                            continue

                        # Unhandled HTTP error
                        raise MetadataProviderError(
                            f"TMDB API returned HTTP {response.status_code}: {response.text[:200]}",
                            provider="tmdb",
                        )

                except httpx.TimeoutException:
                    if attempt > self.max_retries:
                        raise MetadataProviderTimeout(
                            f"TMDB request timed out after {self.timeout}s on {endpoint}",
                            provider="tmdb",
                        )
                    await asyncio.sleep(backoff)
                    backoff *= 2

                except httpx.RequestError as exc:
                    if attempt > self.max_retries:
                        raise MetadataProviderUnavailable(
                            f"Network error connecting to TMDB: {str(exc)}",
                            provider="tmdb",
                        )
                    await asyncio.sleep(backoff)
                    backoff *= 2

    async def search_movie(self, query: str, year: Optional[int] = None) -> List[MetadataSearchResult]:
        params = {"query": query}
        if year:
            params["year"] = str(year)

        data = await self._request("search/movie", params)
        results = []
        for item in data.get("results", []):
            rel_date = item.get("release_date")
            item_year = int(rel_date[:4]) if rel_date and len(rel_date) >= 4 and rel_date[:4].isdigit() else None
            results.append(
                MetadataSearchResult(
                    id=item["id"],
                    title=item.get("title", ""),
                    original_title=item.get("original_title"),
                    media_type="movie",
                    year=item_year,
                    release_date=rel_date,
                    overview=item.get("overview"),
                    poster_path=self._format_image_url(item.get("poster_path")),
                    backdrop_path=self._format_image_url(item.get("backdrop_path"), size="original"),
                    vote_average=item.get("vote_average"),
                    popularity=item.get("popularity"),
                )
            )
        return results

    async def search_series(self, query: str, year: Optional[int] = None) -> List[MetadataSearchResult]:
        params = {"query": query}
        if year:
            params["first_air_date_year"] = str(year)

        data = await self._request("search/tv", params)
        results = []
        for item in data.get("results", []):
            first_air = item.get("first_air_date")
            item_year = int(first_air[:4]) if first_air and len(first_air) >= 4 and first_air[:4].isdigit() else None
            results.append(
                MetadataSearchResult(
                    id=item["id"],
                    title=item.get("name", ""),
                    original_title=item.get("original_name"),
                    media_type="series",
                    year=item_year,
                    release_date=first_air,
                    overview=item.get("overview"),
                    poster_path=self._format_image_url(item.get("poster_path")),
                    backdrop_path=self._format_image_url(item.get("backdrop_path"), size="original"),
                    vote_average=item.get("vote_average"),
                    popularity=item.get("popularity"),
                )
            )
        return results

    async def get_movie(self, movie_id: int) -> Optional[MovieMetadata]:
        try:
            data = await self._request(f"movie/{movie_id}", {"append_to_response": "credits"})
        except MetadataNotFound:
            return None

        rel_date = data.get("release_date")
        year = int(rel_date[:4]) if rel_date and len(rel_date) >= 4 and rel_date[:4].isdigit() else None

        genres = [g["name"] for g in data.get("genres", []) if "name" in g]
        cast = [c["name"] for c in data.get("credits", {}).get("cast", [])[:10] if "name" in c]
        directors = [
            crew["name"]
            for crew in data.get("credits", {}).get("crew", [])
            if crew.get("job") == "Director" and "name" in crew
        ]

        return MovieMetadata(
            id=data["id"],
            title=data.get("title", ""),
            original_title=data.get("original_title"),
            overview=data.get("overview"),
            release_date=rel_date,
            year=year,
            runtime_minutes=data.get("runtime"),
            vote_average=data.get("vote_average"),
            poster_path=self._format_image_url(data.get("poster_path")),
            backdrop_path=self._format_image_url(data.get("backdrop_path"), size="original"),
            genres=genres,
            cast=cast,
            directors=directors,
        )

    async def get_series(self, series_id: int) -> Optional[SeriesMetadata]:
        try:
            data = await self._request(f"tv/{series_id}", {"append_to_response": "credits"})
        except MetadataNotFound:
            return None

        first_air = data.get("first_air_date")
        year = int(first_air[:4]) if first_air and len(first_air) >= 4 and first_air[:4].isdigit() else None
        genres = [g["name"] for g in data.get("genres", []) if "name" in g]
        cast = [c["name"] for c in data.get("credits", {}).get("cast", [])[:10] if "name" in c]

        seasons_list = []
        for s in data.get("seasons", []):
            seasons_list.append(
                SeasonMetadata(
                    id=s["id"],
                    season_number=s.get("season_number", 1),
                    title=s.get("name"),
                    overview=s.get("overview"),
                    poster_path=self._format_image_url(s.get("poster_path")),
                    episodes=[],
                )
            )

        return SeriesMetadata(
            id=data["id"],
            title=data.get("name", ""),
            original_title=data.get("original_name"),
            overview=data.get("overview"),
            first_air_date=first_air,
            year=year,
            vote_average=data.get("vote_average"),
            poster_path=self._format_image_url(data.get("poster_path")),
            backdrop_path=self._format_image_url(data.get("backdrop_path"), size="original"),
            genres=genres,
            cast=cast,
            seasons=seasons_list,
        )

    async def get_season(self, series_id: int, season_number: int) -> Optional[SeasonMetadata]:
        try:
            data = await self._request(f"tv/{series_id}/season/{season_number}")
        except MetadataNotFound:
            return None

        episodes = []
        for ep in data.get("episodes", []):
            episodes.append(
                EpisodeMetadata(
                    id=ep["id"],
                    episode_number=ep.get("episode_number", 1),
                    season_number=ep.get("season_number", season_number),
                    title=ep.get("name", ""),
                    overview=ep.get("overview"),
                    still_path=self._format_image_url(ep.get("still_path")),
                    air_date=ep.get("air_date"),
                    vote_average=ep.get("vote_average"),
                    runtime_minutes=ep.get("runtime"),
                )
            )

        return SeasonMetadata(
            id=data["id"],
            season_number=data.get("season_number", season_number),
            title=data.get("name"),
            overview=data.get("overview"),
            poster_path=self._format_image_url(data.get("poster_path")),
            episodes=episodes,
        )

    async def get_episode(
        self,
        series_id: int,
        season_number: int,
        episode_number: int,
    ) -> Optional[EpisodeMetadata]:
        try:
            data = await self._request(f"tv/{series_id}/season/{season_number}/episode/{episode_number}")
        except MetadataNotFound:
            return None

        return EpisodeMetadata(
            id=data["id"],
            episode_number=data.get("episode_number", episode_number),
            season_number=data.get("season_number", season_number),
            title=data.get("name", ""),
            overview=data.get("overview"),
            still_path=self._format_image_url(data.get("still_path")),
            air_date=data.get("air_date"),
            vote_average=data.get("vote_average"),
            runtime_minutes=data.get("runtime"),
        )
