import pytest

from app.models.job import IdentificationResult
from app.models.media import FileStatus, Genre, MediaFile, MediaRoot, Movie
from app.providers.base import MovieMetadata
from app.services.ingestion_service import LibraryIngestionService


class _StubMetadataService:
    async def get_movie(self, tmdb_id):
        return MovieMetadata(
            id=tmdb_id,
            title="Jerry and Marge Go Large",
            year=2022,
            genres=["Comedy", "Drama"],
        )


async def _make_media_file(db) -> MediaFile:
    root = MediaRoot(name="test", path=r"D:\Media", is_active=True)
    db.add(root)
    await db.flush()
    mf = MediaFile(
        media_root_id=root.id,
        file_path=r"D:\Media\Jerry_and_Marge_Go_Large.mkv",
        original_path=r"D:\Media\Jerry_and_Marge_Go_Large.mkv",
        relative_path="Jerry_and_Marge_Go_Large.mkv",
        filename="Jerry_and_Marge_Go_Large.mkv",
        extension="mkv",
        file_size=1,
        modified_at=1.0,
        fingerprint="abc",
        scan_status=FileStatus.IDENTIFIED,
    )
    db.add(mf)
    await db.flush()
    return mf


@pytest.mark.asyncio
async def test_updating_existing_movie_with_genres_does_not_lazy_load(db_session):
    """Regression: assigning genres on an existing Movie used to raise MissingGreenlet."""
    mf = await _make_media_file(db_session)
    id_result = IdentificationResult(
        media_file_id=mf.id,
        media_type="MOVIE",
        title="Jerry and Marge Go Large",
        year=2022,
        tmdb_id=751741,
        confidence=0.99,
        is_accepted=True,
    )
    db_session.add(id_result)
    await db_session.flush()

    service = LibraryIngestionService(db_session)
    service.metadata_service = _StubMetadataService()

    assert await service._ingest_movie(mf, id_result) is True
    await db_session.commit()

    # Force a fresh load so `genres` is not populated in the identity map.
    db_session.expunge_all()

    assert await service._ingest_movie(mf, id_result) is False
    await db_session.flush()

    movie = (await db_session.execute(
        Movie.__table__.select().where(Movie.media_file_id == mf.id)
    )).first()
    assert movie is not None

    genre_rows = (await db_session.execute(Genre.__table__.select())).all()
    genre_names = {row.name for row in genre_rows}
    assert "Comedy" in genre_names and "Drama" in genre_names
