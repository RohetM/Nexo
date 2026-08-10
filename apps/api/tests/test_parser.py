import pytest
from app.media.parser.filename_parser import MediaFilenameParser


@pytest.fixture
def parser():
    return MediaFilenameParser()


def test_breaking_bad_standard_s03e04(parser):
    res = parser.parse("Breaking.Bad.S03E04.1080p.WEB-DL.x265.mkv")
    assert res.media_type == "EPISODE"
    assert res.title == "Breaking Bad"
    assert res.normalized_title == "breaking bad"
    assert res.season == 3
    assert res.episode == 4
    assert res.resolution == "1080p"
    assert res.video_codec == "HEVC"
    assert res.source == "WEB-DL"
    assert res.parser_confidence >= 0.90


def test_breaking_bad_1x02(parser):
    res = parser.parse("BreakingBad_1x02.mp4")
    assert res.media_type == "EPISODE"
    assert res.title == "Breaking Bad"
    assert res.season == 1
    assert res.episode == 2
    assert res.parser_confidence >= 0.90


def test_breaking_bad_verbal_season_episode(parser):
    res = parser.parse("Breaking Bad - Season 2 Episode 7.mkv")
    assert res.media_type == "EPISODE"
    assert res.title == "Breaking Bad"
    assert res.season == 2
    assert res.episode == 7


def test_dark_knight_movie(parser):
    res = parser.parse("The.Dark.Knight.2008.1080p.BluRay.x264.mkv")
    assert res.media_type == "MOVIE"
    assert res.title == "The Dark Knight"
    assert res.year == 2008
    assert res.resolution == "1080p"
    assert res.source == "BluRay"
    assert res.video_codec == "H.264"
    assert res.parser_confidence >= 0.90


def test_inception_parentheses_year(parser):
    res = parser.parse("Inception (2010) 2160p.WEB-DL.mkv")
    assert res.media_type == "MOVIE"
    assert res.title == "Inception"
    assert res.year == 2010
    assert res.resolution == "2160p"
    assert res.source == "WEB-DL"


def test_spider_man_preservation(parser):
    res = parser.parse("Spider-Man.No.Way.Home.2021.1080p.mkv")
    assert res.media_type == "MOVIE"
    assert "Spider" in res.title
    assert res.year == 2021


def test_mr_robot_preservation(parser):
    res = parser.parse("Mr.Robot.S01E01.720p.mkv")
    assert res.media_type == "EPISODE"
    assert res.season == 1
    assert res.episode == 1
    assert "Mr Robot" in res.title or "Mr.Robot" in res.title


def test_csi_dots_preservation(parser):
    res = parser.parse("C.S.I.S01E03.mkv")
    assert res.media_type == "EPISODE"
    assert res.season == 1
    assert res.episode == 3


def test_multi_episode_s03e04e05(parser):
    res = parser.parse("Breaking.Bad.S03E04E05.mkv")
    assert res.media_type == "EPISODE"
    assert res.season == 3
    assert res.episode == 4
    assert res.episode_end == 5
    assert res.is_multi_episode is True


def test_multi_episode_hyphen_range(parser):
    res = parser.parse("Breaking.Bad.S01E01-E02.mkv")
    assert res.media_type == "EPISODE"
    assert res.season == 1
    assert res.episode == 1
    assert res.episode_end == 2
    assert res.is_multi_episode is True


def test_multi_part_movie(parser):
    res = parser.parse("The.Lord.of.the.Rings.Part1.1080p.mkv")
    assert res.part == 1

    res2 = parser.parse("Titanic.1997.CD2.avi")
    assert res2.media_type == "MOVIE"
    assert res2.year == 1997
    assert res2.part == 2


def test_random_unstructured_file_not_overparsed(parser):
    res = parser.parse("random_video_final_v2.mkv")
    assert res.media_type == "UNKNOWN"
    assert res.season is None
    assert res.episode is None
    assert res.year is None
    assert res.parser_confidence <= 0.35


def test_episode_mkv_generic_fallback(parser):
    res = parser.parse("episode.mkv")
    assert res.media_type == "UNKNOWN"
    assert res.season is None
    assert res.episode is None
    assert res.year is None
