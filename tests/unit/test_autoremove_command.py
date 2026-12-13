import pytest
from fake_env import make_installed

from nexpip.cli import autoremove_command
from nexpip.cli.main import main
from nexpip.environment import uninstall as uninstall_module


@pytest.fixture
def env(tmp_path, monkeypatch):
    venv, site, dist = make_installed(tmp_path)
    state = {"orphans": [dist], "venv": venv, "site": site}
    monkeypatch.setattr(autoremove_command.sys, "prefix", "/venv-test")
    monkeypatch.setattr(autoremove_command.sys, "base_prefix", "/base-test")
    monkeypatch.setattr(autoremove_command, "find_orphans", lambda: state["orphans"])
    monkeypatch.setattr(uninstall_module, "default_root", lambda: venv)
    monkeypatch.setattr(uninstall_module, "default_stop_dirs", lambda: {site, venv / "bin"})
    return state


def test_removes_orphans_with_yes(env, capsys):
    assert main(["autoremove", "-y"]) == 0
    out = capsys.readouterr().out
    assert "Unused dependencies: demo_pkg-1.0" in out
    assert "Removed demo_pkg-1.0 (7 files)" in out
    assert not (env["site"] / "demo_pkg").exists()


def test_dry_run_removes_nothing(env, capsys):
    assert main(["autoremove", "--dry-run"]) == 0
    assert "Dry run" in capsys.readouterr().out
    assert (env["site"] / "demo_pkg" / "__init__.py").exists()


def test_declined_confirmation(env, monkeypatch, capsys):
    monkeypatch.setattr(autoremove_command, "confirm", lambda question: False)
    assert main(["autoremove"]) == 1
    assert "Aborted." in capsys.readouterr().out
    assert (env["site"] / "demo_pkg" / "__init__.py").exists()


def test_accepted_confirmation(env, monkeypatch):
    asked = []
    monkeypatch.setattr(
        autoremove_command, "confirm", lambda q: asked.append(q) or True
    )
    assert main(["autoremove"]) == 0
    assert "1 package" in asked[0]
    assert not (env["site"] / "demo_pkg").exists()


def test_nothing_to_remove(env, capsys):
    env["orphans"] = []
    assert main(["autoremove", "-y"]) == 0
    assert "Nothing to remove." in capsys.readouterr().out


def test_refuses_outside_virtualenv(env, monkeypatch, capsys):
    monkeypatch.setattr(autoremove_command.sys, "base_prefix", "/venv-test")
    assert main(["autoremove", "-y"]) == 1
    assert "virtual environment" in capsys.readouterr().err
    assert (env["site"] / "demo_pkg" / "__init__.py").exists()
