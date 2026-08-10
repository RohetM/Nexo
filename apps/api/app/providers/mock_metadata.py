from typing import List, Optional
from app.providers.base import (
    MetadataProvider,
    MetadataSearchResult,
    MovieMetadata,
    SeriesMetadata,
    SeasonMetadata,
    EpisodeMetadata,
)

# Curated high quality mock library
MOCK_MOVIES: List[MovieMetadata] = [
    MovieMetadata(
        id=155,
        title="The Dark Knight",
        original_title="The Dark Knight",
        overview="Batman raises the stakes in his war on crime. With the help of Lt. Jim Gordon and District Attorney Harvey Dent, Batman sets out to dismantle the remaining criminal organizations that plague the streets.",
        release_date="2008-07-16",
        year=2008,
        runtime_minutes=152,
        vote_average=8.5,
        poster_path="https://image.tmdb.org/t/p/w500/qJ2tW6WMUDux911r6m7haRef0WH.jpg",
        backdrop_path="https://image.tmdb.org/t/p/original/oHzw2lTqD6vQk4B3WbO4iWfH9M6.jpg",
        genres=["Action", "Crime", "Drama", "Thriller"],
        cast=["Christian Bale", "Heath Ledger", "Aaron Eckhart", "Michael Caine", "Maggie Gyllenhaal", "Gary Oldman"],
        directors=["Christopher Nolan"],
    ),
    MovieMetadata(
        id=27205,
        title="Inception",
        original_title="Inception",
        overview="Cobb, a skilled thief who commits corporate espionage by infiltrating the subconscious of his targets is offered a chance to regain his old life as payment for a task considered to be impossible: \"inception\".",
        release_date="2010-07-15",
        year=2010,
        runtime_minutes=148,
        vote_average=8.4,
        poster_path="https://image.tmdb.org/t/p/w500/ljsZTbVsrQSqZgWeep2P1P2Y8Fu.jpg",
        backdrop_path="https://image.tmdb.org/t/p/original/8ZTVqvKDQ8emSGUEMjsS4yUmCGe.jpg",
        genres=["Action", "Science Fiction", "Adventure"],
        cast=["Leonardo DiCaprio", "Joseph Gordon-Levitt", "Elliot Page", "Tom Hardy", "Ken Watanabe", "Cillian Murphy"],
        directors=["Christopher Nolan"],
    ),
    MovieMetadata(
        id=157336,
        title="Interstellar",
        original_title="Interstellar",
        overview="The adventures of a group of explorers who make use of a newly discovered wormhole to surpass the limitations on human space travel and conquer the vast distances involved in an interstellar voyage.",
        release_date="2014-11-05",
        year=2014,
        runtime_minutes=169,
        vote_average=8.4,
        poster_path="https://image.tmdb.org/t/p/w500/gEU2QniE6E77NI6lCU6MxlNBvIx.jpg",
        backdrop_path="https://image.tmdb.org/t/p/original/xJHokMbljvjADYdit5fK5VQsXEG.jpg",
        genres=["Adventure", "Drama", "Science Fiction"],
        cast=["Matthew McConaughey", "Anne Hathaway", "Jessica Chastain", "Michael Caine", "Matt Damon"],
        directors=["Christopher Nolan"],
    ),
    MovieMetadata(
        id=680,
        title="Pulp Fiction",
        original_title="Pulp Fiction",
        overview="A burger-loving hit man, his philosophical partner, a drug-addled gangster's moll and a washed-up boxer converge in this sprawling, comedic crime caper.",
        release_date="1994-09-10",
        year=1994,
        runtime_minutes=154,
        vote_average=8.5,
        poster_path="https://image.tmdb.org/t/p/w500/d5iIlFn5s0ImszYzBPb8JPIfbXD.jpg",
        backdrop_path="https://image.tmdb.org/t/p/original/suaEOtk1N1sgg2MTM7oZd2cfVp3.jpg",
        genres=["Crime", "Drama", "Thriller"],
        cast=["John Travolta", "Samuel L. Jackson", "Uma Thurman", "Bruce Willis", "Ving Rhames"],
        directors=["Quentin Tarantino"],
    ),
]

MOCK_SERIES: List[SeriesMetadata] = [
    SeriesMetadata(
        id=1396,
        title="Breaking Bad",
        original_title="Breaking Bad",
        overview="Walter White, a New Mexico chemistry teacher, is diagnosed with Stage III cancer and given a prognosis of two years left to live. He chooses to enter the dangerous world of drugs and crime with promising ex-student Jesse Pinkman.",
        first_air_date="2008-01-20",
        year=2008,
        vote_average=8.9,
        poster_path="https://image.tmdb.org/t/p/w500/ztkUQFLlC19CCMYHW9o1zWhJRNq.jpg",
        backdrop_path="https://image.tmdb.org/t/p/original/tsRy63Mu5cu8etL1X7ZLyf7UP1M.jpg",
        genres=["Drama", "Crime", "Thriller"],
        cast=["Bryan Cranston", "Aaron Paul", "Anna Gunn", "Dean Norris", "Betsy Brandt", "RJ Mitte", "Bob Odenkirk", "Giancarlo Esposito"],
        seasons=[
            SeasonMetadata(
                id=3572,
                season_number=1,
                title="Season 1",
                overview="High school chemistry teacher Walter White's life is suddenly turned upside down when he's diagnosed with Stage III terminal lung cancer.",
                poster_path="https://image.tmdb.org/t/p/w500/1yeVJox3rjo2jBKrrihIMj7uo9P.jpg",
                episodes=[
                    EpisodeMetadata(
                        id=62085,
                        episode_number=1,
                        season_number=1,
                        title="Pilot",
                        overview="When an unassuming chemistry teacher is diagnosed with terminal cancer, he teams up with a former student to manufacture methamphetamine.",
                        still_path="https://image.tmdb.org/t/p/w500/7d377hC98w6eO6sQ88v8hH9872.jpg",
                        air_date="2008-01-20",
                        vote_average=8.3,
                        runtime_minutes=58,
                    ),
                    EpisodeMetadata(
                        id=62086,
                        episode_number=2,
                        season_number=1,
                        title="Cat's in the Bag...",
                        overview="Walt and Jesse attempt to tie up loose ends following the botched drug deal in the desert.",
                        still_path="https://image.tmdb.org/t/p/w500/8d88hF7883jJ883k8d8393.jpg",
                        air_date="2008-01-27",
                        vote_average=8.0,
                        runtime_minutes=48,
                    ),
                ],
            ),
            SeasonMetadata(
                id=3573,
                season_number=2,
                title="Season 2",
                overview="Walt and Jesse realize just how dire the drug trade can be as they face escalating dangers.",
                poster_path="https://image.tmdb.org/t/p/w500/e3mG0pXvG6tS3m5qWwR8m2K6d1x.jpg",
                episodes=[
                    EpisodeMetadata(
                        id=62095,
                        episode_number=7,
                        season_number=2,
                        title="Negro y Azul",
                        overview="Walt and Jesse face rumors that Jesse killed a drug addict with an ATM machine, expanding their street rep.",
                        still_path="https://image.tmdb.org/t/p/w500/9k8377hC98w6eO6sQ88v8hH9872.jpg",
                        air_date="2009-04-19",
                        vote_average=8.7,
                        runtime_minutes=47,
                    ),
                ],
            ),
            SeasonMetadata(
                id=3574,
                season_number=3,
                title="Season 3",
                overview="Walt confronts new adversaries and expanding operations under Gus Fring.",
                poster_path="https://image.tmdb.org/t/p/w500/3k8377hC98w6eO6sQ88v8hH9872.jpg",
                episodes=[
                    EpisodeMetadata(
                        id=62102,
                        episode_number=4,
                        season_number=3,
                        title="Green Light",
                        overview="Walt loses control of his family life while Jesse takes matters into his own hands.",
                        still_path="https://image.tmdb.org/t/p/w500/4d88hF7883jJ883k8d8393.jpg",
                        air_date="2010-04-11",
                        vote_average=8.2,
                        runtime_minutes=47,
                    ),
                ],
            ),
        ],
    ),
    SeriesMetadata(
        id=66732,
        title="Stranger Things",
        original_title="Stranger Things",
        overview="When a young boy vanishes, a small town uncovers a mystery involving secret experiments, terrifying supernatural forces and one strange little girl.",
        first_air_date="2016-07-15",
        year=2016,
        vote_average=8.6,
        poster_path="https://image.tmdb.org/t/p/w500/49WJfeN0moxb9IPfGn8AIqMGskD.jpg",
        backdrop_path="https://image.tmdb.org/t/p/original/56v2KjBlU4XaOv9rVYEQypROD7P.jpg",
        genres=["Drama", "Fantasy", "Horror", "Mystery", "Science Fiction"],
        cast=["Millie Bobby Brown", "Finn Wolfhard", "David Harbour", "Winona Ryder", "Gaten Matarazzo"],
        seasons=[
            SeasonMetadata(
                id=77680,
                season_number=1,
                title="Season 1",
                overview="On his way home from a friend's house, young Will sees something terrifying. Nearby, a sinister secret lurks in the depths of a government lab.",
                poster_path="https://image.tmdb.org/t/p/w500/rbnuPvlRwRq52ez6bA3m0q0p1.jpg",
                episodes=[
                    EpisodeMetadata(
                        id=1198668,
                        episode_number=1,
                        season_number=1,
                        title="Chapter One: The Vanishing of Will Byers",
                        overview="On his way home from a friend's house, young Will sees something terrifying. Nearby, a sinister secret lurks in the depths of a government lab.",
                        still_path="https://image.tmdb.org/t/p/w500/5k377hC98w6eO6sQ88v8hH9872.jpg",
                        air_date="2016-07-15",
                        vote_average=8.4,
                        runtime_minutes=48,
                    ),
                ],
            )
        ],
    ),
]


class MockMetadataProvider(MetadataProvider):
    async def is_available(self) -> bool:
        return True

    async def search_movie(self, query: str, year: Optional[int] = None) -> List[MetadataSearchResult]:
        q_clean = "".join(c.lower() for c in query if c.isalnum())
        results = []
        for movie in MOCK_MOVIES:
            m_clean = "".join(c.lower() for c in movie.title if c.isalnum())
            orig_clean = "".join(c.lower() for c in (movie.original_title or "") if c.isalnum())
            if q_clean in m_clean or m_clean in q_clean or (orig_clean and (q_clean in orig_clean or orig_clean in q_clean)):
                results.append(
                    MetadataSearchResult(
                        id=movie.id,
                        title=movie.title,
                        original_title=movie.original_title,
                        media_type="movie",
                        year=movie.year,
                        release_date=movie.release_date,
                        overview=movie.overview,
                        poster_path=movie.poster_path,
                        backdrop_path=movie.backdrop_path,
                        vote_average=movie.vote_average,
                    )
                )
        return results

    async def search_series(self, query: str, year: Optional[int] = None) -> List[MetadataSearchResult]:
        q_clean = "".join(c.lower() for c in query if c.isalnum())
        results = []
        for show in MOCK_SERIES:
            s_clean = "".join(c.lower() for c in show.title if c.isalnum())
            orig_clean = "".join(c.lower() for c in (show.original_title or "") if c.isalnum())
            if q_clean in s_clean or s_clean in q_clean or (orig_clean and (q_clean in orig_clean or orig_clean in q_clean)):
                results.append(
                    MetadataSearchResult(
                        id=show.id,
                        title=show.title,
                        original_title=show.original_title,
                        media_type="series",
                        year=show.year,
                        release_date=show.first_air_date,
                        overview=show.overview,
                        poster_path=show.poster_path,
                        backdrop_path=show.backdrop_path,
                        vote_average=show.vote_average,
                    )
                )
        return results

    async def get_movie(self, movie_id: int) -> Optional[MovieMetadata]:
        for movie in MOCK_MOVIES:
            if movie.id == movie_id:
                return movie
        return None

    async def get_series(self, series_id: int) -> Optional[SeriesMetadata]:
        for show in MOCK_SERIES:
            if show.id == series_id:
                return show
        return None

    async def get_season(self, series_id: int, season_number: int) -> Optional[SeasonMetadata]:
        show = await self.get_series(series_id)
        if show:
            for season in show.seasons:
                if season.season_number == season_number:
                    return season
        return None

    async def get_episode(self, series_id: int, season_number: int, episode_number: int) -> Optional[EpisodeMetadata]:
        season = await self.get_season(series_id, season_number)
        if season:
            for ep in season.episodes:
                if ep.episode_number == episode_number:
                    return ep
        return None
