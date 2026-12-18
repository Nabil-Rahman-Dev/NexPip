import pytest

from nexpip.builder.isolated import BuildError
from nexpip.cli import build_command
from nexpip.cli.main import main
from nexpip.registry.simple import RegistryError


@pytest.fixture
def env(monkeypatch, tmp_path):
    state = {"calls": [], "confirm": True, "error": None, "asked": []}

    def fake_build(source, output, *, index_source, timeout, sdist, progress):
        if state["error"]:
            raise state["error"]
        state["calls"].append((str(source), str(output), sdist, timeout))
        progress("fake progress")
        target = tmp_path / "result.whl"
        target.write_bytes(b"x" * 1234)
        return target

    monkeypatch.setattr(build_command, "build_from_source", fake_build)
    monkeypatch.setattr(build_command, "make_source", lambda: (object(), 15.0, "https://i/"))
    monkeypatch.setattr(
        build_command, "confirm", lambda q: state["asked"].append(q) or state["confirm"]
    )
    return state


def test_builds_after_confirmation(env, capsys):
    assert main(["build", "proj", "-o", "out"]) == 0
    assert env["calls"] == [("proj", "out", False, 15.0)]
    captured = capsys.readouterr()
    assert "runs code from it" in captured.err
    assert "fake progress" in captured.out
    assert "result.whl (1,234 bytes)" in captured.out


def test_yes_skips_the_question(env):
    assert main(["build", "proj", "-y"]) == 0
    assert env["asked"] == []


def test_declining_builds_nothing(env, capsys):
    env["confirm"] = False
    assert main(["build", "proj"]) == 1
    assert "Aborted." in capsys.readouterr().out
    assert env["calls"] == []


def test_sdist_flag_and_default_output(env):
    assert main(["build", "proj", "--sdist", "-y"]) == 0
    assert env["calls"][0][1:3] == ("dist", True)


@pytest.mark.parametrize("error", [BuildError("backend broke"), RegistryError("no network")])
def test_errors_are_reported(env, capsys, error):
    env["error"] = error
    assert main(["build", "proj", "-y"]) == 1
    assert str(error) in capsys.readouterr().err


def test_real_build_of_a_tiny_project(tmp_path, monkeypatch, capsys):
    project = tmp_path / "proj"
    project.mkdir()
    (project / "pyproject.toml").write_text(
        '[build-system]\nrequires = []\nbuild-backend = "tinybackend"\nbackend-path = ["."]\n'
    )
    (project / "tinybackend.py").write_text(
        "import os, zipfile\n"
        "def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):\n"
        "    name = 'tiny-1.0-py3-none-any.whl'\n"
        "    with zipfile.ZipFile(os.path.join(wheel_directory, name), 'w') as z:\n"
        "        z.writestr('tiny/__init__.py', '')\n"
        "    return name\n"
    )
    monkeypatch.setattr(build_command, "make_source", lambda: (None, 15.0, "https://i/"))
    out = tmp_path / "out"
    assert main(["build", str(project), "-y", "-o", str(out)]) == 0
    assert (out / "tiny-1.0-py3-none-any.whl").is_file()
    assert "Built" in capsys.readouterr().out
