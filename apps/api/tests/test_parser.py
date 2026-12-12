import pytest
from app.media.parser.filename_parser import MediaFilenameParser, folder_context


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


def test_tv_episode_year_extraction(parser):
    res = parser.parse("The.Mandalorian.2019.S01E01.1080p.mkv")
    assert res.media_type == "EPISODE"
    assert res.title == "The Mandalorian"
    assert res.year == 2019
    assert res.season == 1
    assert res.episode == 1

    res2 = parser.parse("Doctor.Who.2005.S01E01.mkv")
    assert res2.media_type == "EPISODE"
    assert res2.title == "Doctor Who"
    assert res2.year == 2005


# --- Regression: phone / Telegram / WhatsApp generated names are not movies ---------------
@pytest.mark.parametrize("name", [
    "video_2024-01-02_10-11-12.mp4",
    "VID_20230104_182233.mp4",
    "VID-20230104-WA0001.mp4",
    "WhatsApp Video 2023-05-01 at 10.11.12 PM.mp4",
    "Telegram Video (3).mp4",
    "Screen Recording 2024-02-02 at 4.03.11 PM.mov",
    "20230104_182233.mp4",
])
def test_generic_camera_and_messenger_names_are_unknown(parser, name):
    parsed = parser.parse(name)
    assert parsed.media_type == "UNKNOWN"
    assert parsed.parser_confidence < 0.5


@pytest.mark.parametrize("name,title", [
    ("Inception.2010.1080p.mkv", "Inception"),
    ("The.Matrix.1999.mkv", "The Matrix"),
    ("Video.Killed.The.Radio.Star.2004.mkv", "Video Killed The Radio Star"),
])
def test_real_titles_still_parse(parser, name, title):
    parsed = parser.parse(name)
    assert parsed.media_type == "MOVIE"
    assert parsed.title == title


# --- Anime / fansub bare-number episodes --------------------------------------------------
@pytest.mark.parametrize("name,series,ep", [
    ("01.[@AnimeDubbed_1] Isekai Cheat Magician (720p).mkv", "Isekai Cheat Magician", 1),
    ("03.[@AnimeDubbed_1] Isekai Cheat Magician (720p).mkv", "Isekai Cheat Magician", 3),
    ("[SubsPlease] Frieren - 05 (1080p).mkv", "Frieren", 5),
    ("Isekai Cheat Magician - 01.mkv", "Isekai Cheat Magician", 1),
])
def test_anime_names_with_series_parse_as_episodes(name, series, ep):
    parsed = MediaFilenameParser().parse(name)
    assert parsed.media_type == "EPISODE"
    assert parsed.title == series
    assert parsed.episode == ep
    assert parsed.season == 1 and "season_assumed" in parsed.parser_flags


def test_episode_title_only_without_folder_is_never_a_movie():
    parsed = MediaFilenameParser().parse("01 - Frightened Corpse.mkv")
    assert parsed.media_type == "UNKNOWN"
    assert "episode_number_without_series" in parsed.parser_flags


def test_episode_title_only_uses_series_and_season_from_folders():
    parsed = MediaFilenameParser().parse("04 - Flowing Blood.mkv", folder_parts=("Demon Slayer", "Season 2"))
    assert parsed.media_type == "EPISODE"
    assert parsed.title == "Demon Slayer" and parsed.season == 2 and parsed.episode == 4
    assert "season_assumed" not in parsed.parser_flags


def test_folder_context_skips_generic_folders():
    assert folder_context(("Telegram Desktop", "Downloads")) == (None, None)


@pytest.mark.parametrize("name", ["12.Angry.Men.1957.mkv", "Apollo 13 (1995).mkv", "300 (2006).mkv", "Inception.2010.mkv"])
def test_movies_with_years_are_not_treated_as_anime_episodes(name):
    assert MediaFilenameParser().parse(name).media_type == "MOVIE"


@pytest.mark.parametrize("name,title", [("300 (2006).mkv", "300"), ("1917 (2019).mkv", "1917"), ("2012 (2009).mkv", "2012")])
def test_numeric_movie_titles_are_not_generic_junk(name, title):
    parsed = MediaFilenameParser().parse(name)
    assert parsed.media_type == "MOVIE" and parsed.title == title


@pytest.mark.parametrize("name,series,season,ep", [
    ("Blue Exorcist [S1-E01] [720p] [Dual] @Anime_State.mkv", "Blue Exorcist", 1, 1),
    ("Classroom Of The Elite S04 - E01 [Dual] 720p @Index_Station.mkv", "Classroom Of The Elite", 4, 1),
    ("Jojos Bizzare S06 - E01 [Multi] 720p @Index_Station.mkv", "Jojos Bizzare", 6, 1),
])
def test_anime_bracket_and_dash_season_episode(name, series, season, ep):
    parsed = MediaFilenameParser().parse(name)
    assert parsed.media_type == "EPISODE"
    assert parsed.title == series
    assert parsed.season == season and parsed.episode == ep
    assert "season_assumed" not in parsed.parser_flags


@pytest.mark.parametrize("name,series,season,ep", [
    ("[S01-E01] Baki-Dou [1080p] [Multi] [@SoulSocietyHQ].mkv", "Baki Dou", 1, 1),
    ("[S05-E07] The Boys [720p] [@SoulSocietyHQ].mkv", "The Boys", 5, 7),
])
def test_leading_season_episode_tag(name, series, season, ep):
    parsed = MediaFilenameParser().parse(name)
    assert parsed.media_type == "EPISODE"
    assert parsed.title == series
    assert parsed.season == season and parsed.episode == ep


@pytest.mark.parametrize("name,series,season,ep", [
    ("Moriarty The Patriot S-1 [Dual] Ep - 01 720p.mkv", "Moriarty The Patriot", 1, 1),
    ("Moriarty The Patriot S-2 [Dual] Ep - 13 720p.mkv", "Moriarty The Patriot", 2, 13),
    ("New Saga [S1 E-01] [720p] [Multi] @AkatsukiXanimehub.mkv", "New Saga", 1, 1),
    ("S1E01 - Arcane [720p] [Sub] @Animated_Universe.mkv", "Arcane", 1, 1),
    ("S02E01 - Wistoria_ Wand and Sword.mkv", "Wistoria Wand and Sword", 2, 1),
    ("[S01-E11] [Dual] Vermeil in Gold [720p] @Finished_Anime.mkv", "Vermeil in Gold", 1, 11),
    ("Durarara!! S1 - 01 [720P] [Dual] @infinite_anime.mp4", "Durarara!!", 1, 1),
    ("[SA] Busou Shoujo - 01 - 720p Dual Audio Eng sub.mkv", "Busou Shoujo", 1, 1),
])
def test_anime_naming_variants(name, series, season, ep):
    parsed = MediaFilenameParser().parse(name)
    assert parsed.media_type == "EPISODE"
    assert parsed.title == series
    assert parsed.season == season and parsed.episode == ep


def test_leading_episode_tag_assumes_season_1():
    parsed = MediaFilenameParser().parse("[E02] [480p] Second Prettiest Girl [Sub] @AniXGalaxy.mkv")
    assert parsed.media_type == "EPISODE"
    assert parsed.title == "Second Prettiest Girl"
    assert parsed.season == 1 and parsed.episode == 2
    assert "season_assumed" in parsed.parser_flags


def test_underscore_release_with_resolution_suffix_parses_as_episode():
    parsed = MediaFilenameParser().parse("AnimePahe_Hyakuemu._Eng_Dub_-_01_720p_Netflix.mp4")
    assert parsed.media_type == "EPISODE"
    assert parsed.episode == 1
