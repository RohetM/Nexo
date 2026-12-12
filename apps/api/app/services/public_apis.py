import os
import re
import json
import time
import httpx
from pathlib import Path
from typing import List, Dict, Any
from app.core.config import settings
from app.core.logging import logger

FALLBACK_PROVIDERS = [
    {
        "name": "The Movie Database (TMDb)",
        "description": "API for movie and TV show metadata, cast, and posters",
        "category": "Movies",
        "auth": "API Key",
        "https": True,
        "url": "https://www.themoviedb.org/documentation/api"
    },
    {
        "name": "OMDb API",
        "description": "Open Movie Database API for movie details and posters",
        "category": "Movies",
        "auth": "API Key",
        "https": True,
        "url": "http://www.omdbapi.com/"
    },
    {
        "name": "TVmaze",
        "description": "TV series database, schedules, and episode guide info",
        "category": "TV / Video",
        "auth": "No",
        "https": True,
        "url": "http://www.tvmaze.com/api"
    },
    {
        "name": "AniList",
        "description": "GraphQL API for searching anime and manga metadata",
        "category": "Anime",
        "auth": "OAuth",
        "https": True,
        "url": "https://github.com/AniList/ApiV2-GraphQL-Docs"
    },
    {
        "name": "MyAnimeList",
        "description": "Official REST API for MyAnimeList descriptions, covers, and scores",
        "category": "Anime",
        "auth": "OAuth",
        "https": True,
        "url": "https://myanimelist.net/apiconfig/references/api/v2"
    }
]


class PublicAPIsService:
    """Retrieves, parses, and caches relevant metadata provider endpoints from the public-apis index."""

    @staticmethod
    def _parse_markdown(md_content: str) -> List[Dict[str, Any]]:
        providers = []
        sections_to_extract = ["Anime", "Movies", "Video", "Entertainment"]
        
        lines = md_content.splitlines()
        current_category = None
        
        row_regex = re.compile(r'^\|\s*([^\|]+?)\s*\|\s*([^\|]+?)\s*\|\s*([^\|]+?)\s*\|\s*([^\|]+?)\s*\|\s*([^\|]+?)\s*\|\s*(.+?)\s*\|$')
        link_regex = re.compile(r'\[Link\]\((.+?)\)')

        for line in lines:
            line_stripped = line.strip()
            if line_stripped.startswith("### "):
                cat = line_stripped.replace("### ", "").strip()
                if any(sec.lower() in cat.lower() for sec in sections_to_extract):
                    current_category = cat
                else:
                    current_category = None
                continue
                
            if current_category and line_stripped.startswith("|"):
                if "---" in line_stripped or "API | Description" in line_stripped:
                    continue
                match = row_regex.match(line_stripped)
                if match:
                    name = match.group(1).strip()
                    desc = match.group(2).strip()
                    auth = match.group(3).strip()
                    https_str = match.group(4).strip()
                    cors_str = match.group(5).strip()
                    link_raw = match.group(6).strip()
                    
                    link_match = link_regex.search(link_raw)
                    url = link_match.group(1).strip() if link_match else link_raw
                    if url.startswith("http"):
                        providers.append({
                            "name": name,
                            "description": desc,
                            "category": current_category,
                            "auth": auth,
                            "https": https_str.lower() == "yes",
                            "url": url
                        })
        return providers

    @classmethod
    async def get_providers(cls) -> List[Dict[str, Any]]:
        cache_path = Path(settings.PUBLIC_APIS_CACHE_FILE)
        ttl_seconds = settings.PUBLIC_APIS_CACHE_TTL_HOURS * 3600
        
        if cache_path.exists():
            try:
                cache_data = json.loads(cache_path.read_text(encoding="utf-8"))
                cached_time = cache_data.get("timestamp", 0)
                if time.time() - cached_time < ttl_seconds:
                    logger.info("Returning cached Public APIs directory")
                    return cache_data.get("providers", [])
            except Exception as cache_err:
                logger.warning(f"Error reading Public APIs cache file: {cache_err}")

        logger.info(f"Fetching fresh Public APIs catalog from: {settings.PUBLIC_APIS_CATALOG_URL}")
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get(settings.PUBLIC_APIS_CATALOG_URL, timeout=10.0)
                resp.raise_for_status()
                md_text = resp.text
                
                providers = cls._parse_markdown(md_text)
                
                if providers:
                    try:
                        cache_data = {
                            "timestamp": time.time(),
                            "providers": providers
                        }
                        cache_path.write_text(json.dumps(cache_data, indent=2), encoding="utf-8")
                        logger.info(f"Saved {len(providers)} Public APIs entries to cache")
                    except Exception as write_err:
                        logger.warning(f"Could not save Public APIs cache: {write_err}")
                    return providers
        except Exception as net_err:
            logger.warning(f"Network error fetching Public APIs catalog: {net_err}. Using cache fallback.")

        if cache_path.exists():
            try:
                cache_data = json.loads(cache_path.read_text(encoding="utf-8"))
                logger.info("Using expired Public APIs cache due to network error")
                return cache_data.get("providers", [])
            except Exception:
                pass

        logger.info("Using bootstrap fallback list for Public APIs")
        return FALLBACK_PROVIDERS
