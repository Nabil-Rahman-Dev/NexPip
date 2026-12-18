import pytest

from nexpip.builder.project import (
    LEGACY_BACKEND,
    ProjectError,
    read_build_system,
)


def write(tmp_path, text):
    (tmp_path / "pyproject.toml").write_text(text)
    return tmp_path


def test_no_pyproject_means_legacy_setuptools(tmp_path):
    system = read_build_system(tmp_path)
    assert system.backend == LEGACY_BACKEND
    assert [r.name for r in system.requires] == ["setuptools"]
    assert system.backend_path == ()


def test_pyproject_without_build_system_is_legacy(tmp_path):
    system = read_build_system(write(tmp_path, "[project]\nname = 'x'\n"))
    assert system.backend == LEGACY_BACKEND


def test_full_build_system(tmp_path):
    root = write(
        tmp_path,
        '[build-system]\nrequires = ["hatchling>=1.0", "foo"]\n'
        'build-backend = "hatchling.build"\nbackend-path = ["tools"]\n',
    )
    system = read_build_system(root)
    assert [str(r) for r in system.requires] == ["hatchling>=1.0", "foo"]
    assert system.backend == "hatchling.build"
    assert system.backend_path == ("tools",)


def test_missing_backend_defaults_to_legacy(tmp_path):
    system = read_build_system(write(tmp_path, '[build-system]\nrequires = ["setuptools"]\n'))
    assert system.backend == LEGACY_BACKEND


@pytest.mark.parametrize(
    "text",
    [
        "[build-system]\n",
        '[build-system]\nrequires = "oops"\n',
        '[build-system]\nrequires = ["???"]\n',
        '[build-system]\nrequires = []\nbuild-backend = ""\n',
        '[build-system]\nrequires = []\nbackend-path = "x"\n',
        '[build-system]\nrequires = []\nbackend-path = ["../escape"]\n',
        '[build-system]\nrequires = []\nbackend-path = ["/abs"]\n',
        'build-system = "oops"\n',
        "this is [not toml",
    ],
)
def test_invalid_configuration_is_rejected(tmp_path, text):
    with pytest.raises(ProjectError):
        read_build_system(write(tmp_path, text))
