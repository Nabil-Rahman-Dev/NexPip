from pathlib import Path

import pytest
from packaging.requirements import Requirement
from packaging.version import Version

from nexpip.cli import install_command
from nexpip.cli.main import main
from nexpip.environment.inventory import InstalledPackage
from nexpip.installer.wheel import WheelError
from nexpip.resolver.model import Candidate

PACKAGES = {
    "app": {"1.0": ["lib>=1"], "2.0": ["lib>=2"]},
    "lib": {"1.0": [], "1.5": [], "2.0": []},
    "packaging": {"26.0": [], "27.0": []},
    "nexpip": {"9.0": []},
}


class FakeSource:
    def candidates(self, name):
        return [
            Candidate(name, Version(v), f"{name}-{v}.whl")
            for v in PACKAGES.get(name, {})
        ]

    def dependencies(self, candidate):
        deps = PACKAGES[candidate.name][str(candidate.version)]
        return [Requirement(d) for d in deps]


@pytest.fixture
def env(monkeypatch, tmp_path):
    state = {
        "installed": [],
        "wheels": [],
        "uninstalled": [],
        "preloaded": [],
        "conflicts": [],
        "fail_on": None,
        "flags": {},
        "reasons": {},
    }

    def fake_install(path, requested=None):
        if state["fail_on"] and state["fail_on"] in str(path):
            raise WheelError("boom")
        state["wheels"].append(str(path))
        state["flags"][str(path)] = requested

    monkeypatch.setenv("NEXPIP_CONFIG_DIR", str(tmp_path / "cfg"))
    monkeypatch.setattr(install_command.sys, "prefix", "/venv-test")
    monkeypatch.setattr(install_command.sys, "base_prefix", "/base-test")
    monkeypatch.setattr(install_command, "_make_source", lambda: (FakeSource(), 15.0))
    monkeypatch.setattr(
        install_command,
        "list_installed",
        lambda: [InstalledPackage(n, v) for n, v in state["installed"]],
    )
    monkeypatch.setattr(
        install_command, "download_file", lambda item, timeout=15.0: Path(item)
    )
    monkeypatch.setattr(install_command, "validate_wheel", lambda path: None)
    monkeypatch.setattr(install_command, "install_wheel", fake_install)
    monkeypatch.setattr(install_command, "find_distribution", lambda name: name)
    monkeypatch.setattr(
        install_command, "read_reason", lambda dist: state["reasons"].get(dist)
    )
    monkeypatch.setattr(
        install_command,
        "uninstall_distribution",
        lambda dist: state["uninstalled"].append(dist),
    )
    monkeypatch.setattr(
        install_command, "dependents_conflicts", lambda replacements: state["conflicts"]
    )
    monkeypatch.setattr(
        install_command, "_preload", lambda names: state["preloaded"].append(names)
    )
    return state


def test_dry_run_changes_nothing(env, capsys):
    assert main(["install", "app", "--dry-run"]) == 0
    assert "Would install: app==2.0, lib==2.0" in capsys.readouterr().out
    assert env["wheels"] == [] and env["uninstalled"] == []


def test_install_all(env, capsys):
    assert main(["install", "app"]) == 0
    assert env["wheels"] == ["app-2.0.whl", "lib-2.0.whl"]
    assert "Successfully installed app-2.0 lib-2.0" in capsys.readouterr().out


def test_alias_i(env):
    assert main(["i", "lib"]) == 0
    assert env["wheels"] == ["lib-2.0.whl"]


def test_already_satisfied_is_skipped(env, capsys):
    env["installed"].append(("lib", "2.0"))
    assert main(["install", "app"]) == 0
    assert env["wheels"] == ["app-2.0.whl"]
    assert "Already satisfied: lib==2.0" in capsys.readouterr().out


def test_nothing_to_install(env, capsys):
    env["installed"] += [("app", "2.0"), ("lib", "2.0")]
    assert main(["install", "app"]) == 0
    assert "Nothing to install." in capsys.readouterr().out


def test_installed_version_is_preferred(env, capsys):
    env["installed"].append(("lib", "1.5"))
    assert main(["install", "app<2"]) == 0
    assert env["wheels"] == ["app-1.0.whl"]
    assert "Already satisfied: lib==1.5" in capsys.readouterr().out


def test_replacement_requires_upgrade_flag(env, capsys):
    env["installed"].append(("lib", "1.0"))
    assert main(["install", "lib>=2"]) == 1
    err = capsys.readouterr().err
    assert "lib 1.0 is installed but 2.0 is needed" in err
    assert "--upgrade" in err
    assert env["wheels"] == [] and env["uninstalled"] == []


def test_upgrade_flag_replaces(env, capsys):
    env["installed"].append(("lib", "1.0"))
    assert main(["install", "lib", "--upgrade"]) == 0
    assert env["uninstalled"] == ["lib"]
    assert env["wheels"] == ["lib-2.0.whl"]
    assert "replaced lib 1.0 -> 2.0" in capsys.readouterr().out


def test_dry_run_shows_replacements(env, capsys):
    env["installed"].append(("lib", "1.0"))
    assert main(["install", "lib", "-U", "--dry-run"]) == 0
    assert "Would replace: lib 1.0 -> 2.0" in capsys.readouterr().out
    assert env["uninstalled"] == []


def test_dependents_conflict_blocks_replacement(env, capsys):
    env["installed"].append(("lib", "1.0"))
    env["conflicts"] = ["other 1.0 requires lib<2, but lib would become 2.0"]
    assert main(["install", "lib", "--upgrade"]) == 1
    assert "would break installed packages" in capsys.readouterr().err
    assert env["uninstalled"] == [] and env["wheels"] == []


def test_nexpip_is_never_replaced(env, capsys):
    env["installed"].append(("nexpip", "0.1.0"))
    assert main(["install", "nexpip", "--upgrade"]) == 1
    assert "refusing to replace nexpip" in capsys.readouterr().err
    assert env["uninstalled"] == []


def test_self_dependencies_are_preloaded(env):
    env["installed"].append(("packaging", "26.0"))
    assert main(["install", "packaging>=27", "--upgrade"]) == 0
    assert len(env["preloaded"]) == 1
    assert "packaging" in env["preloaded"][0]


def test_refuses_outside_virtualenv(env, monkeypatch, capsys):
    monkeypatch.setattr(install_command.sys, "base_prefix", "/venv-test")
    assert main(["install", "app"]) == 1
    assert "virtual environment" in capsys.readouterr().err
    assert main(["install", "app", "--system", "--dry-run"]) == 0


def test_invalid_requirement(env, capsys):
    assert main(["install", "???"]) == 1
    assert "invalid requirement" in capsys.readouterr().err


def test_no_requirements_given(env, capsys):
    assert main(["install"]) == 1
    assert "no requirements given" in capsys.readouterr().err


def test_install_from_requirements_file(env, tmp_path, capsys):
    path = tmp_path / "requirements.txt"
    path.write_text("# my deps\napp<2\n")
    assert main(["install", "-r", str(path)]) == 0
    assert env["wheels"] == ["app-1.0.whl", "lib-2.0.whl"]


def test_requirements_file_and_arguments_combine(env, tmp_path):
    path = tmp_path / "requirements.txt"
    path.write_text("lib\n")
    assert main(["install", "app<2", "--requirement", str(path)]) == 0
    assert env["wheels"] == ["app-1.0.whl", "lib-2.0.whl"]


def test_bad_requirements_file(env, tmp_path, capsys):
    path = tmp_path / "requirements.txt"
    path.write_text("-e .\n")
    assert main(["install", "-r", str(path)]) == 1
    assert "unsupported option" in capsys.readouterr().err
    assert env["wheels"] == []


def test_unresolvable(env, capsys):
    assert main(["install", "nosuchpackage"]) == 1
    assert "cannot satisfy" in capsys.readouterr().err


def test_failure_reports_what_was_changed(env, capsys):
    env["fail_on"] = "lib-2.0"
    assert main(["install", "app"]) == 1
    captured = capsys.readouterr()
    assert "boom" in captured.err
    assert "changed before the failure: app-2.0" in captured.out


def test_update_replaces_to_newest(env, capsys):
    env["installed"].append(("lib", "1.0"))
    assert main(["update", "lib"]) == 0
    assert env["uninstalled"] == ["lib"]
    assert env["wheels"] == ["lib-2.0.whl"]
    assert "replaced lib 1.0 -> 2.0" in capsys.readouterr().out


def test_update_requires_installed_package(env, capsys):
    assert main(["update", "lib"]) == 1
    assert "not installed: lib" in capsys.readouterr().err


def test_update_already_newest(env, capsys):
    env["installed"].append(("lib", "2.0"))
    assert main(["update", "lib"]) == 0
    assert "Nothing to install." in capsys.readouterr().out


def test_upgrade_all(env, capsys):
    env["installed"] += [
        ("app", "1.0"),
        ("lib", "1.0"),
        ("packaging", "26.0"),
        ("nexpip", "0.1.0"),
        ("ghost", "1.0"),
    ]
    assert main(["upgrade"]) == 0
    out = capsys.readouterr().out
    assert "Not upgraded" in out
    assert "ghost, nexpip, packaging" in out
    assert env["uninstalled"] == ["app", "lib"]
    assert env["wheels"] == ["app-2.0.whl", "lib-2.0.whl"]


def test_upgrade_never_downgrades(env, capsys):
    env["installed"].append(("lib", "3.0"))
    assert main(["upgrade"]) == 0
    assert "Nothing to upgrade." in capsys.readouterr().out
    assert env["wheels"] == []


def test_upgrade_dry_run(env, capsys):
    env["installed"].append(("lib", "1.0"))
    assert main(["upgrade", "--dry-run"]) == 0
    assert "Would replace: lib 1.0 -> 2.0" in capsys.readouterr().out
    assert env["uninstalled"] == []


def test_upgrade_refuses_outside_virtualenv(env, monkeypatch, capsys):
    monkeypatch.setattr(install_command.sys, "base_prefix", "/venv-test")
    assert main(["upgrade"]) == 1
    assert "virtual environment" in capsys.readouterr().err


def test_fresh_install_records_why(env):
    assert main(["install", "app"]) == 0
    assert env["flags"]["app-2.0.whl"] is True
    assert env["flags"]["lib-2.0.whl"] is False


def test_named_dependency_counts_as_requested(env):
    assert main(["install", "app", "lib"]) == 0
    assert env["flags"]["lib-2.0.whl"] is True


def test_upgrade_keeps_previous_reasons(env):
    env["installed"] += [("app", "1.0"), ("lib", "1.0")]
    env["reasons"] = {"app": "requested", "lib": "dependency"}
    assert main(["upgrade"]) == 0
    assert env["flags"]["app-2.0.whl"] is True
    assert env["flags"]["lib-2.0.whl"] is False


def test_upgrade_leaves_unknown_reason_unknown(env):
    env["installed"].append(("lib", "1.0"))
    assert main(["upgrade"]) == 0
    assert env["flags"]["lib-2.0.whl"] is None


def test_update_marks_package_as_requested(env):
    env["installed"].append(("lib", "1.0"))
    env["reasons"] = {"lib": "dependency"}
    assert main(["update", "lib"]) == 0
    assert env["flags"]["lib-2.0.whl"] is True
