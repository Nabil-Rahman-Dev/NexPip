import io
import tarfile
import zipfile

import pytest
from packaging.requirements import Requirement

from nexpip.builder.build import build_from_source
from nexpip.builder.isolated import BuildError, minimal_environment

PYPROJECT = (
    '[build-system]\nrequires = {requires}\n'
    'build-backend = "tinybackend"\nbackend-path = ["."]\n'
)

BACKEND = '''
import os
import zipfile


def get_requires_for_build_wheel(config_settings=None):
    return {extra}


def get_requires_for_build_sdist(config_settings=None):
    return []


def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):
    name = "tinypkg-1.0-py3-none-any.whl"
    with zipfile.ZipFile(os.path.join(wheel_directory, name), "w") as bundle:
        bundle.writestr("tinypkg/__init__.py", "x = 1\\n")
        bundle.writestr("tinypkg/secret.txt", os.environ.get("MY_SECRET_TOKEN", "absent"))
        bundle.writestr("tinypkg/home.txt", "HOME" in os.environ and "yes" or "no")
        bundle.writestr("tinypkg-1.0.dist-info/METADATA",
                        "Metadata-Version: 2.1\\nName: tinypkg\\nVersion: 1.0\\n")
        bundle.writestr("tinypkg-1.0.dist-info/WHEEL",
                        "Wheel-Version: 1.0\\nGenerator: tiny\\nRoot-Is-Purelib: true\\nTag: py3-none-any\\n")
        bundle.writestr("tinypkg-1.0.dist-info/RECORD", "")
    return {returned}


def build_sdist(sdist_directory, config_settings=None):
    import tarfile
    name = "tinypkg-1.0.tar.gz"
    with tarfile.open(os.path.join(sdist_directory, name), "w:gz") as tar:
        data = b"hello"
        info = tarfile.TarInfo("tinypkg-1.0/README")
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
    return name
'''.replace("import os\n", "import io\nimport os\n", 1)


def make_project(directory, requires="[]", extra="[]", returned='name'):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "pyproject.toml").write_text(PYPROJECT.format(requires=requires))
    (directory / "tinybackend.py").write_text(BACKEND.format(extra=extra, returned=returned))
    return directory


def make_sdist(path, project):
    with tarfile.open(path, "w:gz") as tar:
        tar.add(project, arcname="tinypkg-1.0")
    return path


class Recorder:
    def __init__(self):
        self.calls = []

    def __call__(self, env, requirements, source, timeout):
        self.calls.append([str(r) for r in requirements])
        return []


def wheel_text(path, member):
    with zipfile.ZipFile(path) as bundle:
        return bundle.read(member).decode()


def test_builds_a_wheel_from_a_directory(tmp_path):
    project = make_project(tmp_path / "proj")
    wheel = build_from_source(project, tmp_path / "dist", install=Recorder())
    assert wheel == tmp_path / "dist" / "tinypkg-1.0-py3-none-any.whl"
    assert wheel_text(wheel, "tinypkg/__init__.py") == "x = 1\n"


def test_builds_a_wheel_from_an_sdist_archive(tmp_path):
    archive = make_sdist(tmp_path / "tinypkg-1.0.tar.gz", make_project(tmp_path / "src"))
    wheel = build_from_source(archive, tmp_path / "dist", install=Recorder())
    assert wheel.name == "tinypkg-1.0-py3-none-any.whl"
    assert wheel.is_file()


def test_builds_an_sdist_from_a_directory(tmp_path):
    project = make_project(tmp_path / "proj")
    result = build_from_source(project, tmp_path / "dist", sdist=True, install=Recorder())
    assert result.name == "tinypkg-1.0.tar.gz"


def test_sdist_option_rejects_archives(tmp_path):
    archive = make_sdist(tmp_path / "t.tar.gz", make_project(tmp_path / "src"))
    with pytest.raises(BuildError):
        build_from_source(archive, tmp_path / "dist", sdist=True, install=Recorder())


def test_build_requirements_are_installed_first(tmp_path):
    project = make_project(tmp_path / "proj", requires='["helper>=1", "other"]')
    recorder = Recorder()
    build_from_source(project, tmp_path / "dist", install=recorder)
    assert recorder.calls[0] == ["helper>=1", "other"]


def test_extra_requirements_from_the_backend_are_installed(tmp_path):
    project = make_project(tmp_path / "proj", extra='["wheelhelper"]')
    recorder = Recorder()
    build_from_source(project, tmp_path / "dist", install=recorder)
    assert recorder.calls[-1] == ["wheelhelper"]


def test_invalid_extra_requirement_is_an_error(tmp_path):
    project = make_project(tmp_path / "proj", extra='["???"]')
    with pytest.raises(BuildError) as exc:
        build_from_source(project, tmp_path / "dist", install=Recorder())
    assert "invalid requirement" in str(exc.value)


def test_secrets_in_the_environment_do_not_reach_build_code(tmp_path, monkeypatch):
    monkeypatch.setenv("MY_SECRET_TOKEN", "super-secret")
    project = make_project(tmp_path / "proj")
    wheel = build_from_source(project, tmp_path / "dist", install=Recorder())
    assert wheel_text(wheel, "tinypkg/secret.txt") == "absent"


def test_minimal_environment_contents(monkeypatch):
    monkeypatch.setenv("MY_SECRET_TOKEN", "x")
    monkeypatch.setenv("PATH", "/bin")
    env = minimal_environment({"EXTRA": "1"})
    assert "MY_SECRET_TOKEN" not in env
    assert env["PATH"] == "/bin" and env["EXTRA"] == "1"
    assert env["PYTHONNOUSERSITE"] == "1"


def test_backend_failure_shows_its_output(tmp_path):
    project = make_project(tmp_path / "proj")
    (project / "tinybackend.py").write_text(
        "def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):\n"
        "    raise RuntimeError('boom from the backend')\n"
    )
    with pytest.raises(BuildError) as exc:
        build_from_source(project, tmp_path / "dist", install=Recorder())
    assert "boom from the backend" in str(exc.value)


@pytest.mark.parametrize("returned", ['"../escape.whl"', '"missing-1.0-py3-none-any.whl"',
                                      '"tinypkg-1.0.zip"', "42"])
def test_suspicious_backend_results_are_rejected(tmp_path, returned):
    project = make_project(tmp_path / "proj", returned=returned)
    with pytest.raises(BuildError):
        build_from_source(project, tmp_path / "dist", install=Recorder())
    assert not (tmp_path / "escape.whl").exists()


def test_missing_source(tmp_path):
    with pytest.raises(BuildError):
        build_from_source(tmp_path / "nothing", tmp_path / "dist", install=Recorder())


def test_unsafe_archive_is_a_build_error(tmp_path):
    path = tmp_path / "evil.tar.gz"
    with tarfile.open(path, "w:gz") as tar:
        info = tarfile.TarInfo("../evil.py")
        info.size = 1
        tar.addfile(info, io.BytesIO(b"x"))
    with pytest.raises(BuildError):
        build_from_source(path, tmp_path / "dist", install=Recorder())


def test_progress_messages(tmp_path):
    messages = []
    project = make_project(tmp_path / "proj", requires='["helper"]')
    build_from_source(project, tmp_path / "dist", install=Recorder(), progress=messages.append)
    assert any("isolated build environment" in m for m in messages)
    assert any("helper" in m for m in messages)
    assert messages[-1] == "Building the wheel..."


def test_requirement_objects_reach_the_installer(tmp_path):
    seen = []

    def install(env, requirements, source, timeout):
        seen.extend(requirements)
        assert all(isinstance(r, Requirement) for r in requirements)
        assert env.python.exists() and "purelib" in env.scheme
        return []

    project = make_project(tmp_path / "proj", requires='["helper"]')
    build_from_source(project, tmp_path / "dist", install=install)
    assert [r.name for r in seen] == ["helper"]
