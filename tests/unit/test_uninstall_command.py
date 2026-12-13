from types import SimpleNamespace

import pytest
from fake_env import make_installed

from nexpip.cli import uninstall_command
from nexpip.cli.main import main
from nexpip.environment import uninstall as uninstall_module
from nexpip.environment.uninstall import NotInstalledError


@pytest.fixture
def env(tmp_path, monkeypatch):
    venv, site, dist = make_installed(tmp_path)
    state = {"dists": {"demo_pkg": dist}, "required_by": (), "orphans": []}

    def fake_find(name):
        try:
            return state["dists"][name]
        except KeyError:
            raise NotInstalledError(f"package '{name}' is not installed") from None

    monkeypatch.setattr(uninstall_command.sys, "prefix", "/venv-test")
    monkeypatch.setattr(uninstall_command.sys, "base_prefix", "/base-test")
    monkeypatch.setattr(uninstall_command, "find_distribution", fake_find)
    monkeypatch.setattr(
        uninstall_command,
        "get_details",
        lambda name: SimpleNamespace(name="demo_pkg", required_by=state["required_by"]),
    )
    monkeypatch.setattr(uninstall_command, "find_orphans", lambda: state["orphans"])
    monkeypatch.setattr(uninstall_module, "default_root", lambda: venv)
    monkeypatch.setattr(uninstall_module, "default_stop_dirs", lambda: {site, venv / "bin"})
    state.update(venv=venv, site=site)
    return state


def test_uninstall_with_yes(env, capsys):
    assert main(["uninstall", "demo_pkg", "-y"]) == 0
    assert "Successfully uninstalled demo_pkg-1.0 (7 files)" in capsys.readouterr().out
    assert not (env["site"] / "demo_pkg").exists()


def test_alias_remove(env, capsys):
    assert main(["remove", "demo_pkg", "-y"]) == 0


def test_declined_confirmation_changes_nothing(env, monkeypatch, capsys):
    monkeypatch.setattr(uninstall_command, "confirm", lambda question: False)
    assert main(["uninstall", "demo_pkg"]) == 1
    assert "Aborted." in capsys.readouterr().out
    assert (env["site"] / "demo_pkg" / "__init__.py").exists()


def test_accepted_confirmation(env, monkeypatch, capsys):
    asked = []
    monkeypatch.setattr(
        uninstall_command, "confirm", lambda question: asked.append(question) or True
    )
    assert main(["uninstall", "demo_pkg"]) == 0
    assert "demo_pkg-1.0" in asked[0]


def test_unknown_package(env, capsys):
    assert main(["uninstall", "nosuch", "-y"]) == 1
    assert "not installed" in capsys.readouterr().err


def test_nothing_removed_if_any_name_is_unknown(env, capsys):
    assert main(["uninstall", "demo_pkg", "nosuch", "-y"]) == 1
    assert (env["site"] / "demo_pkg" / "__init__.py").exists()


def test_warns_about_dependents(env, capsys):
    env["required_by"] = ("other-app",)
    assert main(["uninstall", "demo_pkg", "-y"]) == 0
    assert "required by: other-app" in capsys.readouterr().out


def test_refuses_outside_virtualenv(env, monkeypatch, capsys):
    monkeypatch.setattr(uninstall_command.sys, "base_prefix", "/venv-test")
    assert main(["uninstall", "demo_pkg", "-y"]) == 1
    assert "virtual environment" in capsys.readouterr().err
    assert (env["site"] / "demo_pkg" / "__init__.py").exists()


def test_protected_package(env, tmp_path, capsys):
    _, _, dist = make_installed(tmp_path / "other", name="nexpip")
    env["dists"]["nexpip"] = dist
    assert main(["uninstall", "nexpip", "-y"]) == 1
    assert "cannot uninstall itself" in capsys.readouterr().err


def test_hints_about_unused_dependencies(env, capsys):
    env["orphans"] = [SimpleNamespace(metadata={"Name": "lib"})]
    assert main(["uninstall", "demo_pkg", "-y"]) == 0
    out = capsys.readouterr().out
    assert "No longer needed: lib" in out
    assert "nexpip autoremove" in out


def test_no_hint_when_nothing_is_unused(env, capsys):
    assert main(["uninstall", "demo_pkg", "-y"]) == 0
    assert "autoremove" not in capsys.readouterr().out
