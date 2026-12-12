import pytest

from fake_env import make_installed
from nexpip.environment.uninstall import (
    NotInstalledError,
    UninstallError,
    find_distribution,
    uninstall_distribution,
)


def run(venv, site, dist):
    return uninstall_distribution(dist, root=venv, stop_dirs=[site, venv / "bin"])


def test_removes_files_and_empty_directories(tmp_path):
    venv, site, dist = make_installed(tmp_path)
    other = site / "other_pkg"
    other.mkdir()
    (other / "__init__.py").write_text("")
    result = run(venv, site, dist)
    assert result.name == "demo_pkg" and result.version == "1.0"
    assert len(result.removed) == 7
    assert not (site / "demo_pkg").exists()
    assert not (site / "demo_pkg-1.0.dist-info").exists()
    assert not (venv / "bin" / "demo-cli").exists()
    assert site.is_dir() and (venv / "bin").is_dir()
    assert (other / "__init__.py").exists()


def test_stale_bytecode_is_removed(tmp_path):
    venv, site, dist = make_installed(tmp_path)
    cache = site / "demo_pkg" / "__pycache__"
    cache.mkdir()
    (cache / "__init__.cpython-312.pyc").write_bytes(b"x")
    sub_cache = site / "demo_pkg" / "sub" / "__pycache__"
    sub_cache.mkdir()
    (sub_cache / "mod.cpython-312.pyc").write_bytes(b"x")
    (sub_cache / "mod.cpython-312.opt-1.pyc").write_bytes(b"x")
    run(venv, site, dist)
    assert not (site / "demo_pkg").exists()


def test_shared_directory_is_kept(tmp_path):
    venv, site, dist = make_installed(
        tmp_path, extra_record=["shared/a.py,,"]
    )
    (site / "shared").mkdir()
    (site / "shared" / "a.py").write_text("")
    (site / "shared" / "b.py").write_text("other package")
    run(venv, site, dist)
    assert not (site / "shared" / "a.py").exists()
    assert (site / "shared" / "b.py").read_text() == "other package"


def test_files_outside_environment_are_skipped(tmp_path):
    venv, site, dist = make_installed(
        tmp_path, extra_record=["../../../outside.txt,,"]
    )
    outside = tmp_path / "outside.txt"
    outside.write_text("precious")
    result = run(venv, site, dist)
    assert outside.read_text() == "precious"
    assert any("outside the environment" in note for note in result.skipped)


def test_symlink_is_removed_but_not_its_target(tmp_path):
    venv, site, dist = make_installed(tmp_path, extra_record=["link.py,,"])
    target = tmp_path / "target.py"
    target.write_text("keep")
    try:
        (site / "link.py").symlink_to(target)
    except (OSError, NotImplementedError):
        return  # symlinks unavailable here
    run(venv, site, dist)
    assert not (site / "link.py").is_symlink()
    assert target.read_text() == "keep"


def test_missing_files_are_ignored(tmp_path):
    venv, site, dist = make_installed(tmp_path, extra_record=["gone.py,,"])
    result = run(venv, site, dist)
    assert result.skipped == []


def test_directory_entries_are_skipped(tmp_path):
    venv, site, dist = make_installed(tmp_path, extra_record=["demo_pkg/sub,,"])
    result = run(venv, site, dist)
    assert any("is a directory" in note for note in result.skipped)


def test_missing_record_refused(tmp_path):
    venv, site, dist = make_installed(tmp_path)
    (site / "demo_pkg-1.0.dist-info" / "RECORD").unlink()
    with pytest.raises(UninstallError):
        run(venv, site, dist)
    assert (site / "demo_pkg" / "__init__.py").exists()


def test_nexpip_cannot_be_removed(tmp_path):
    venv, site, dist = make_installed(tmp_path, name="nexpip")
    with pytest.raises(UninstallError):
        run(venv, site, dist)
    assert (site / "nexpip" / "__init__.py").exists()


def test_find_distribution_missing():
    with pytest.raises(NotInstalledError):
        find_distribution("definitely-not-installed-xyz")
