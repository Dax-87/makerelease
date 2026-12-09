import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def load_batch_module():
    spec = importlib.util.spec_from_file_location("batch_makerelease", ROOT / "batch_makerelease.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


batch = load_batch_module()


def make_video(path, name="movie.mkv"):
    path.mkdir(parents=True, exist_ok=True)
    video = path / name
    video.write_bytes(b"")
    return video


def test_get_paths_from_directory_is_case_insensitive_and_skips_hidden(tmp_path):
    make_video(tmp_path, "Movie.MKV")
    make_video(tmp_path, "Altro.mp4")
    make_video(tmp_path, ".nascosto.mkv")
    make_video(tmp_path, "._AppleDouble.mkv")
    (tmp_path / "note.txt").write_text("x")

    paths = batch.get_paths_from_directory(str(tmp_path))

    assert [Path(path).name for path in paths] == ["Altro.mp4", "Movie.MKV"]


def test_get_folders_from_directory_only_returns_folders_with_video(tmp_path):
    make_video(tmp_path / "Film", "film.mkv")
    make_video(tmp_path / "Serie" / "Stagione 1", "ep1.mkv")
    (tmp_path / "Vuota").mkdir()
    make_video(tmp_path / ".nascosta", "film.mkv")

    folders = batch.get_folders_from_directory(str(tmp_path))

    assert [Path(folder).name for folder in folders] == ["Film", "Serie"]


def test_resolve_release_type_defaults_and_validation(tmp_path):
    video = make_video(tmp_path, "film.mkv")
    folder = tmp_path / "Film"
    folder.mkdir()

    assert batch.resolve_release_type(None, [str(video)]) == batch.ReleaseType.MOVIE_FILE
    assert batch.resolve_release_type(None, [str(folder)]) == batch.ReleaseType.MOVIE_FOLDER

    with pytest.raises(ValueError):
        batch.resolve_release_type("movie", [str(folder)])

    with pytest.raises(ValueError):
        batch.resolve_release_type("movie", [str(video), str(folder)])


def test_process_batch_continues_after_errors_and_system_exit(tmp_path, monkeypatch, capsys):
    paths = [str(tmp_path / name) for name in ("ok", "saltato", "errore", "dopo")]
    behavior = {"ok": "ok", "saltato": "exit0", "errore": "exit1", "dopo": "ok"}
    processed = []

    class FakeRelease:
        def __init__(self, crew, rename, release_type, path, id_override):
            self.path = Path(path).name

        def make_release(self):
            processed.append(self.path)
            action = behavior[self.path]
            if action == "exit0":
                raise SystemExit(0)
            if action == "exit1":
                raise SystemExit(1)
            if action == "boom":
                raise RuntimeError("boom")

    monkeypatch.setattr(batch, "MakeRelease", FakeRelease)

    result = batch.process_batch(paths, None, False, batch.ReleaseType.MOVIE_FILE)

    assert processed == ["ok", "saltato", "errore", "dopo"]
    assert result["successful"] == 2
    assert [Path(path).name for path, _ in result["skipped"]] == ["saltato"]
    assert [Path(path).name for path, _ in result["failed"]] == ["errore"]
    assert "RIEPILOGO BATCH" in capsys.readouterr().out


def test_process_batch_handles_exceptions(tmp_path, monkeypatch):
    paths = [str(tmp_path / "errore"), str(tmp_path / "dopo")]

    class FakeRelease:
        def __init__(self, crew, rename, release_type, path, id_override):
            self.path = Path(path).name

        def make_release(self):
            if self.path == "errore":
                raise RuntimeError("boom")

    monkeypatch.setattr(batch, "MakeRelease", FakeRelease)

    result = batch.process_batch(paths, None, False, batch.ReleaseType.MOVIE_FILE)

    assert result["successful"] == 1
    assert len(result["failed"]) == 1
    assert "RuntimeError: boom" in result["failed"][0][1]
