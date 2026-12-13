import base64
import hashlib
import zipfile
from importlib import metadata

import pytest

from nexpip.environment.orphans import read_reason
from nexpip.installer.wheel import install_wheel

DIST = "marker_pkg"
VERSION = "1.0"
INFO = f"{DIST}-{VERSION}.dist-info"


def record_line(path, data):
    digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest())
    return f"{path},sha256={digest.rstrip(b'=').decode()},{len(data)}"


def build_wheel(directory):
    files = {
        f"{DIST}/__init__.py": b"x = 1\n",
        f"{INFO}/METADATA": b"Metadata-Version: 2.1\nName: marker-pkg\nVersion: 1.0\n",
        f"{INFO}/WHEEL": (
            b"Wheel-Version: 1.0\nGenerator: test\n"
            b"Root-Is-Purelib: true\nTag: py3-none-any\n"
        ),
    }
    record = "\n".join(record_line(p, d) for p, d in files.items())
    record += f"\n{INFO}/RECORD,,\n"
    path = directory / f"{DIST}-{VERSION}-py3-none-any.whl"
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
        archive.writestr(f"{INFO}/RECORD", record)
    return path


@pytest.fixture
def scheme(tmp_path):
    return {
        "purelib": str(tmp_path / "lib"),
        "platlib": str(tmp_path / "lib"),
        "scripts": str(tmp_path / "bin"),
        "data": str(tmp_path / "data"),
        "headers": str(tmp_path / "headers"),
    }


def test_requested_package_is_marked(tmp_path, scheme):
    install_wheel(build_wheel(tmp_path), scheme, requested=True)
    info = tmp_path / "lib" / INFO
    assert (info / "REQUESTED").read_bytes() == b""
    assert (info / "NEXPIP_REASON").read_text() == "requested\n"
    record = (info / "RECORD").read_text()
    assert "NEXPIP_REASON" in record and "REQUESTED" in record


def test_dependency_is_marked(tmp_path, scheme):
    install_wheel(build_wheel(tmp_path), scheme, requested=False)
    info = tmp_path / "lib" / INFO
    assert (info / "NEXPIP_REASON").read_text() == "dependency\n"
    assert not (info / "REQUESTED").exists()


def test_unknown_reason_writes_no_marker(tmp_path, scheme):
    install_wheel(build_wheel(tmp_path), scheme)
    info = tmp_path / "lib" / INFO
    assert (info / "INSTALLER").read_text() == "nexpip\n"
    assert not (info / "NEXPIP_REASON").exists()
    assert not (info / "REQUESTED").exists()


def test_reason_can_be_read_back(tmp_path, scheme):
    install_wheel(build_wheel(tmp_path), scheme, requested=False)
    dist = metadata.PathDistribution(tmp_path / "lib" / INFO)
    assert read_reason(dist) == "dependency"
