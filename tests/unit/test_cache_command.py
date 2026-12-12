import pytest

from nexpip.cli import cache_command
from nexpip.cli.main import main


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("NEXPIP_CACHE_DIR", str(tmp_path / "cache"))


def fill(tmp_path):
    artifacts = tmp_path / "cache" / "artifacts"
    artifacts.mkdir(parents=True)
    (artifacts / "a.whl").write_bytes(b"x" * 2048)
    return artifacts


def test_info_on_empty_cache(capsys):
    assert main(["cache", "info"]) == 0
    out = capsys.readouterr().out
    assert "Cache location:" in out
    assert "total" in out and "0 files" in out


def test_info_shows_sizes(tmp_path, capsys):
    fill(tmp_path)
    assert main(["cache", "info"]) == 0
    out = capsys.readouterr().out
    assert "artifacts" in out and "1 files, 2.0 KB" in out


def test_clear_with_yes(tmp_path, capsys):
    artifacts = fill(tmp_path)
    assert main(["cache", "clear", "-y"]) == 0
    assert "Removed 1 files (2.0 KB)." in capsys.readouterr().out
    assert not artifacts.exists()


def test_clear_asks_and_can_abort(tmp_path, monkeypatch, capsys):
    artifacts = fill(tmp_path)
    monkeypatch.setattr(cache_command, "confirm", lambda question: False)
    assert main(["cache", "clear"]) == 1
    assert "Aborted." in capsys.readouterr().out
    assert artifacts.exists()


def test_purge_confirmed(tmp_path, monkeypatch, capsys):
    fill(tmp_path)
    monkeypatch.setattr(cache_command, "confirm", lambda question: True)
    assert main(["cache", "purge"]) == 0
    assert "Removed 1 files" in capsys.readouterr().out
    assert not (tmp_path / "cache").exists()


def test_action_is_required():
    with pytest.raises(SystemExit):
        main(["cache"])
