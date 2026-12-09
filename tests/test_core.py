import os
from types import SimpleNamespace

import pytest

from makerelease import images, metadata, post, tag, utils
from makerelease.app import MakeRelease


def test_check_input_handles_empty_invalid_and_out_of_range():
    assert metadata.check_input("", 4) == 1
    assert metadata.check_input("  ", 4) == 1
    assert metadata.check_input("2", 4) == 2
    assert metadata.check_input("abc", 4) == 1
    assert metadata.check_input("9", 4) == 1


def test_extract_year_handles_missing_and_invalid_dates():
    assert metadata._extract_year("2024-05-01") == "2024"
    assert metadata._extract_year(None) == ""
    assert metadata._extract_year("") == ""
    assert metadata._extract_year("sconosciuta") == ""


def test_metadata_get_survives_missing_date_and_unknown_country(monkeypatch):
    fake = {
        "id": 42,
        "title": "Film",
        "original_title": "Film",
        "release_date": None,
        "poster_path": None,
        "overview": None,
        "genres": [],
        "production_countries": [{"iso_3166_1": "ZZ"}],
        "credits": {"cast": [], "crew": []},
        "videos": {"results": []},
    }
    monkeypatch.setattr(metadata.tmdb, "get_movie", lambda movie_id, type: fake)

    data = metadata.get("42", "movie")

    assert data["year"] == ""
    assert data["country"] == "ZZ"
    assert data["plot"] == ""
    assert data["tmdb_url"].endswith("/movie/42")


def test_metadata_search_auto_mode_picks_first_result(monkeypatch):
    results = {
        "total_results": 2,
        "results": [
            {"id": 7, "title": "Primo", "release_date": "2020-01-01"},
            {"id": 8, "title": "Secondo", "release_date": "2021-01-01"},
        ],
    }
    monkeypatch.setattr(metadata.tmdb, "search_movie", lambda title, year, type: results)

    assert metadata.search("film", "", "movie", auto_mode=True) == 7


def test_metadata_search_auto_mode_without_results_raises(monkeypatch):
    monkeypatch.setattr(
        metadata.tmdb, "search_movie", lambda title, year, type: {"total_results": 0, "results": []}
    )

    with pytest.raises(metadata.MetadataError):
        metadata.search("film", "", "movie", auto_mode=True)


def test_generate_text_creates_txt_for_multi_template(tmp_path, monkeypatch):
    config = tmp_path / "config"
    config.mkdir()
    (config / "template.jinja").write_text("{{ TITLE }}")
    (config / "template_x.jinja").write_text("{{ TITLE }} X")

    monkeypatch.setattr(post.constants, "config", str(config))
    monkeypatch.setattr(post.constants, "templates", ["template.jinja", "template_x.jinja"])

    out = tmp_path / "out"
    out.mkdir()
    data = {
        "tmdb_url": "https://themoviedb.org/movie/1",
        "title": "Film",
        "year": "2024",
        "poster_url": "",
        "original_title": "",
        "director": "",
        "country": "",
        "genre": "",
        "cast": [],
        "plot": "",
        "trailer": "",
    }

    post.generate_text(data, 1024, 90, "", "", [], {}, "magnet", str(out), "", 0)

    assert (out / "post.txt").read_text() == "Film"
    assert (out / "post_x.txt").read_text() == "Film X"


def test_ep_count_ignores_samples_and_handles_uppercase(tmp_path):
    (tmp_path / "EP1.MKV").write_bytes(b"")
    (tmp_path / "EP2.mkv").write_bytes(b"")
    (tmp_path / "sample.mkv").write_bytes(b"")
    (tmp_path / "Sample").mkdir()
    (tmp_path / "Sample" / "EP3.mkv").write_bytes(b"")
    (tmp_path / "note.txt").write_text("x")

    assert utils.get_ep_count(str(tmp_path)) == 2


def test_get_movies_accepts_more_extensions_and_skips_sample(tmp_path):
    (tmp_path / "Film.MOV").write_bytes(b"")
    (tmp_path / "sample.mkv").write_bytes(b"")
    (tmp_path / "note.txt").write_text("x")

    assert [os.path.basename(path) for path in utils.get_movies(str(tmp_path))] == ["Film.MOV"]


def test_tag_language_normalization():
    assert tag.get_language(SimpleNamespace(language="it", other_language=None)) == "ITA"
    assert tag.get_language(SimpleNamespace(language="Italian", other_language=None)) == "ITA"
    assert tag.get_language(SimpleNamespace(language="nu-eng", other_language=None)) == "ENG"
    assert tag.get_language(SimpleNamespace(language=None, other_language=["eng"])) == "ENG"
    assert tag.get_language(SimpleNamespace(language=None, other_language=None)) is None


def test_tag_detects_non_hearing_subtitles():
    assert tag.is_non_hearing(SimpleNamespace(title="Film SDH"))
    assert tag.is_non_hearing(SimpleNamespace(title="English CC"))
    assert not tag.is_non_hearing(SimpleNamespace(title="Forced"))


def test_upload_cache_reuses_existing_links(tmp_path):
    outputdir = tmp_path / "out"
    outputdir.mkdir()
    calls = []

    def fake_upload(path):
        calls.append(path)
        return {"full": "https://example/full.png", "thumb": "https://example/thumb.png"}

    paths = [str(tmp_path / "a.png"), str(tmp_path / "b.png")]

    first = images.upload_with_cache(paths, fake_upload, str(outputdir))
    second = images.upload_with_cache(paths, fake_upload, str(outputdir))

    assert len(calls) == 2
    assert first == second
    assert (outputdir / "images.json").exists()


def test_movie_folder_rename_fixes_previous_name_error(tmp_path):
    folder = tmp_path / "Vecchio Nome"
    folder.mkdir()
    (folder / "film.mkv").write_bytes(b"")

    release = MakeRelease(None, True, "movie_folder", str(folder), None)
    release._rename_release("Nuovo Nome", "")

    assert release.path == str(tmp_path / "Nuovo Nome")
    assert (tmp_path / "Nuovo Nome").is_dir()


def test_release_type_path_validation(tmp_path):
    folder = tmp_path / "Film"
    folder.mkdir()
    file = tmp_path / "film.mkv"
    file.write_bytes(b"")

    with pytest.raises(ValueError):
        MakeRelease(None, False, "movie", str(folder), None)

    with pytest.raises(ValueError):
        MakeRelease(None, False, "movie_folder", str(file), None)
