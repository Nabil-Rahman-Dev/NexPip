import base64
import hashlib
import os
import subprocess
import sys
import zipfile

import pytest

from nexpip.installer.wheel import (
    WheelError,
    environment_scheme,
    install_wheel,
    validate_wheel,
)

DIST = "demo_pkg"
VERSION = "1.0"
INFO = f"{DIST}-{VERSION}.dist-info"


def record_line(path, data):
    digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest())
    return f"{path},sha256={digest.rstrip(b'=').decode()},{len(data)}"


def build_wheel(directory, extra=None):
    files = {
        f"{DIST}/__init__.py": b'def main():\n    print("hi from demo")\n',
        f"{INFO}/METADATA": b"Metadata-Version: 2.1\nName: demo-pkg\nVersion: 1.0\n",
        f"{INFO}/WHEEL": (
            b"Wheel-Version: 1.0\nGenerator: test\n"
            b"Root-Is-Purelib: true\nTag: py3-none-any\n"
        ),
        f"{INFO}/entry_points.txt": b"[console_scripts]\ndemo-cli = demo_pkg:main\n",
    }
    files.update(extra or {})
    lines = [record_line(p, d) for p, d in files.items()]
    record = "\n".join(lines) + f"\n{INFO}/RECORD,,\n"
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


def test_install_wheel(tmp_path, scheme):
    wheel = build_wheel(tmp_path)
    assert install_wheel(wheel, scheme) == (DIST, VERSION)
    lib = tmp_path / "lib"
    assert (lib / DIST / "__init__.py").is_file()
    info = lib / INFO
    assert (info / "INSTALLER").read_text() == "nexpip\n"
    assert f"{DIST}/__init__.py" in (info / "RECORD").read_text()
    scripts = [p.name for p in (tmp_path / "bin").iterdir()]
    assert any(name.startswith("demo-cli") for name in scripts)


def test_installed_package_is_importable(tmp_path, scheme):
    install_wheel(build_wheel(tmp_path), scheme)
    env = dict(os.environ, PYTHONPATH=str(tmp_path / "lib"))
    code = "import demo_pkg; demo_pkg.main()"
    result = subprocess.run(
        [sys.executable, "-c", code], env=env, capture_output=True, text=True
    )
    assert result.returncode == 0
    assert "hi from demo" in result.stdout


@pytest.mark.parametrize("bad", ["../evil.py", "/abs/evil.py", "a/../../evil.py"])
def test_unsafe_paths_rejected_and_nothing_installed(tmp_path, scheme, bad):
    wheel = build_wheel(tmp_path, extra={bad: b"x = 1\n"})
    with pytest.raises(WheelError):
        install_wheel(wheel, scheme)
    assert not (tmp_path / "lib").exists()
    assert not (tmp_path / "evil.py").exists()


def test_non_zip_rejected(tmp_path):
    fake = tmp_path / "x-1.0-py3-none-any.whl"
    fake.write_bytes(b"not a zip")
    with pytest.raises(WheelError):
        validate_wheel(fake)


def test_environment_scheme_has_required_keys():
    scheme = environment_scheme("demo")
    assert {"purelib", "platlib", "scripts", "data", "headers"} <= set(scheme)
