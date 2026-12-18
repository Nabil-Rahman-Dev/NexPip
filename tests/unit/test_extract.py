import io
import tarfile
import zipfile

import pytest

from nexpip.builder import extract
from nexpip.builder.extract import SourceError, extract_sdist


def make_tar(path, members, mode="w:gz"):
    with tarfile.open(path, mode) as tar:
        for name, data in members:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return path


def test_single_top_directory_is_the_root(tmp_path):
    archive = make_tar(tmp_path / "pkg.tar.gz", [("pkg-1.0/a.py", b"x"), ("pkg-1.0/sub/b.py", b"y")])
    root = extract_sdist(archive, tmp_path / "out")
    assert root == tmp_path / "out" / "pkg-1.0"
    assert (root / "sub" / "b.py").read_bytes() == b"y"


def test_multiple_top_level_entries_use_dest_as_root(tmp_path):
    archive = make_tar(tmp_path / "pkg.tar.gz", [("a.py", b"x"), ("b.py", b"y")])
    assert extract_sdist(archive, tmp_path / "out") == tmp_path / "out"


@pytest.mark.parametrize("name", ["../evil.py", "/abs/evil.py", "a/../../evil.py", "C:evil.py"])
def test_unsafe_tar_paths_are_rejected(tmp_path, name):
    archive = make_tar(tmp_path / "bad.tar.gz", [(name, b"x")])
    with pytest.raises(SourceError):
        extract_sdist(archive, tmp_path / "out")
    assert not (tmp_path / "evil.py").exists()


def test_links_are_rejected(tmp_path):
    path = tmp_path / "link.tar.gz"
    with tarfile.open(path, "w:gz") as tar:
        info = tarfile.TarInfo("pkg/link")
        info.type = tarfile.SYMTYPE
        info.linkname = "/etc/passwd"
        tar.addfile(info)
    with pytest.raises(SourceError):
        extract_sdist(path, tmp_path / "out")


def test_zip_archives_work_and_unsafe_ones_fail(tmp_path):
    good = tmp_path / "good.zip"
    with zipfile.ZipFile(good, "w") as bundle:
        bundle.writestr("pkg-1.0/a.py", "x")
    assert (extract_sdist(good, tmp_path / "ok") / "a.py").read_text() == "x"
    bad = tmp_path / "bad.zip"
    with zipfile.ZipFile(bad, "w") as bundle:
        bundle.writestr("../evil.py", "x")
    with pytest.raises(SourceError):
        extract_sdist(bad, tmp_path / "out2")
    assert not (tmp_path / "evil.py").exists()


def test_zip_symlinks_are_rejected(tmp_path):
    path = tmp_path / "link.zip"
    with zipfile.ZipFile(path, "w") as bundle:
        info = zipfile.ZipInfo("pkg/link")
        info.external_attr = (0o120777) << 16
        bundle.writestr(info, "/etc/passwd")
    with pytest.raises(SourceError):
        extract_sdist(path, tmp_path / "out")


def test_not_an_archive(tmp_path):
    path = tmp_path / "junk.tar.gz"
    path.write_bytes(b"this is not an archive")
    with pytest.raises(SourceError):
        extract_sdist(path, tmp_path / "out")


def test_file_count_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(extract, "MAX_FILES", 2)
    archive = make_tar(tmp_path / "many.tar.gz", [(f"d/{i}.py", b"x") for i in range(5)])
    with pytest.raises(SourceError):
        extract_sdist(archive, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_size_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(extract, "MAX_TOTAL_BYTES", 10)
    archive = make_tar(tmp_path / "big.tar.gz", [("d/a.bin", b"x" * 100)])
    with pytest.raises(SourceError):
        extract_sdist(archive, tmp_path / "out")
