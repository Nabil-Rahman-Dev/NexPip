import pytest

from nexpip.cache.manage import (
    CACHE_SUBDIRS,
    cache_stats,
    clear_artifacts,
    format_size,
    purge_cache,
)


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("NEXPIP_CACHE_DIR", str(tmp_path / "cache"))


def fill(tmp_path):
    root = tmp_path / "cache"
    (root / "artifacts" / "ab" / "cd").mkdir(parents=True)
    (root / "artifacts" / "ab" / "cd" / "x.whl").write_bytes(b"1234567890")
    (root / "artifacts" / "y.whl").write_bytes(b"12345")
    (root / "metadata").mkdir()
    (root / "metadata" / "m.json").write_bytes(b"{}")
    return root


def test_stats_on_missing_cache():
    stats = cache_stats()
    assert [s.name for s in stats] == list(CACHE_SUBDIRS)
    assert all(s.files == 0 and s.size == 0 for s in stats)


def test_stats_count_files_and_bytes(tmp_path):
    fill(tmp_path)
    by_name = {s.name: s for s in cache_stats()}
    assert (by_name["artifacts"].files, by_name["artifacts"].size) == (2, 15)
    assert (by_name["metadata"].files, by_name["metadata"].size) == (1, 2)


def test_clear_only_removes_artifacts(tmp_path):
    root = fill(tmp_path)
    assert clear_artifacts() == (2, 15)
    assert not (root / "artifacts").exists()
    assert (root / "metadata" / "m.json").exists()


def test_purge_removes_all_known_dirs_and_empty_root(tmp_path):
    root = fill(tmp_path)
    assert purge_cache() == (3, 17)
    assert not root.exists()


def test_purge_keeps_unknown_files(tmp_path):
    root = fill(tmp_path)
    (root / "important.txt").write_text("keep me")
    purge_cache()
    assert (root / "important.txt").read_text() == "keep me"


def test_symlinked_subdir_is_unlinked_not_followed(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "precious.txt").write_text("data")
    root = tmp_path / "cache"
    root.mkdir()
    try:
        (root / "artifacts").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        return  # symlinks unavailable here
    clear_artifacts()
    assert (outside / "precious.txt").read_text() == "data"
    assert not (root / "artifacts").exists()


def test_clear_on_missing_cache_is_noop():
    assert clear_artifacts() == (0, 0)


def test_format_size():
    assert format_size(0) == "0 B"
    assert format_size(1023) == "1023 B"
    assert format_size(2048) == "2.0 KB"
    assert format_size(5 * 1024 * 1024) == "5.0 MB"
