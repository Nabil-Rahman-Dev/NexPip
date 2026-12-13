import hashlib
from pathlib import Path

import pytest
from packaging.version import Version

from nexpip.cli import sync_command
from nexpip.cli.main import main
from nexpip.core.lockfile import LockedPackage, LockFile, render
from nexpip.environment.inventory import InstalledPackage
from nexpip.installer.wheel import WheelError
from nexpip.registry.simple import DistributionFile, ProjectIndex, RegistryError

INDEX = "https://idx.example/simple/"


def wheel_name(name, version, tag="py3-none-any"):
    return f"{name}-{version}-{tag}.whl"


def sha_of(filename):
    return hashlib.sha256(filename.encode()).hexdigest()


def locked(name, version, requested=True, tag="py3-none-any"):
    filename = wheel_name(name, version, tag)
    return LockedPackage(name, version, filename, sha_of(filename), requested)


def index_file(pkg, **override):
    fields = {
        "filename": pkg.filename,
        "url": "https://f.example/" + pkg.filename,
        "kind": "wheel",
        "version": Version(pkg.version),
        "sha256": pkg.sha256,
        "requires_python": None,
        "yanked": False,
    }
    fields.update(override)
    return DistributionFile(**fields)


@pytest.fixture
def env(monkeypatch, tmp_path):
    state = {
        "installed": [],
        "index": {},
        "wheels": [],
        "flags": {},
        "uninstalled": [],
        "preloaded": [],
        "conflicts": [],
        "fail_on": None,
        "lock": tmp_path / "nexpip.lock",
    }

    def fake_install(path, requested=None):
        if state["fail_on"] and state["fail_on"] in str(path):
            raise WheelError("boom")
        state["wheels"].append(str(path))
        state["flags"][str(path)] = requested

    def fake_fetch(name, index_url, timeout=15.0):
        if name not in state["index"]:
            raise RegistryError(f"project '{name}' not found")
        return ProjectIndex(name, tuple(state["index"][name]))

    def write_lock(*packages, index_files=True):
        state["lock"].write_text(render(LockFile(INDEX, (), tuple(packages))))
        if index_files:
            for pkg in packages:
                state["index"][pkg.name] = [index_file(pkg)]

    state["write_lock"] = write_lock
    monkeypatch.setenv("NEXPIP_CONFIG_DIR", str(tmp_path / "cfg"))
    monkeypatch.setattr(sync_command.sys, "prefix", "/venv-test")
    monkeypatch.setattr(sync_command.sys, "base_prefix", "/base-test")
    monkeypatch.setattr(
        sync_command,
        "list_installed",
        lambda: [InstalledPackage(n, v) for n, v in state["installed"]],
    )
    monkeypatch.setattr(sync_command, "fetch_project", fake_fetch)
    monkeypatch.setattr(
        sync_command, "download_file", lambda item, timeout=15.0: Path(item.filename)
    )
    monkeypatch.setattr(sync_command, "validate_wheel", lambda path: None)
    monkeypatch.setattr(sync_command, "install_wheel", fake_install)
    monkeypatch.setattr(sync_command, "find_distribution", lambda name: name)
    monkeypatch.setattr(
        sync_command, "uninstall_distribution", lambda dist: state["uninstalled"].append(dist)
    )
    monkeypatch.setattr(
        sync_command, "dependents_conflicts", lambda replacements: state["conflicts"]
    )
    monkeypatch.setattr(sync_command, "_preload", lambda names: state["preloaded"].append(names))
    return state


def run(env, *extra):
    return main(["sync", "-f", str(env["lock"]), *extra])


def test_installs_everything_missing(env, capsys):
    env["write_lock"](locked("app", "1.0"), locked("lib", "2.0", requested=False))
    assert run(env) == 0
    assert env["wheels"] == ["app-1.0-py3-none-any.whl", "lib-2.0-py3-none-any.whl"]
    assert env["flags"]["app-1.0-py3-none-any.whl"] is True
    assert env["flags"]["lib-2.0-py3-none-any.whl"] is False
    assert "Synchronized 2 package(s)." in capsys.readouterr().out


def test_already_in_sync(env, capsys):
    env["write_lock"](locked("app", "1.0"))
    env["installed"].append(("app", "1.0"))
    assert run(env) == 0
    out = capsys.readouterr().out
    assert "Already satisfied: app==1.0" in out
    assert "Everything is already in sync." in out
    assert env["wheels"] == []


def test_different_version_is_replaced(env, capsys):
    env["write_lock"](locked("lib", "2.0"))
    env["installed"].append(("lib", "1.0"))
    assert run(env) == 0
    assert env["uninstalled"] == ["lib"]
    assert env["wheels"] == ["lib-2.0-py3-none-any.whl"]
    assert "replaced lib 1.0 -> 2.0" in capsys.readouterr().out


def test_hash_mismatch_installs_nothing(env, capsys):
    pkg = locked("app", "1.0")
    env["write_lock"](pkg)
    env["index"]["app"] = [index_file(pkg, sha256="00" * 32)]
    assert run(env) == 1
    assert "does not match the locked hash" in capsys.readouterr().err
    assert env["wheels"] == []


def test_missing_hash_on_index_is_refused(env, capsys):
    pkg = locked("app", "1.0")
    env["write_lock"](pkg)
    env["index"]["app"] = [index_file(pkg, sha256=None)]
    assert run(env) == 1
    assert env["wheels"] == []


def test_file_gone_from_index(env, capsys):
    env["write_lock"](locked("app", "1.0"))
    env["index"]["app"] = []
    assert run(env) == 1
    assert "no longer available" in capsys.readouterr().err


def test_unknown_project(env, capsys):
    env["write_lock"](locked("app", "1.0"), index_files=False)
    assert run(env) == 1
    assert "not found" in capsys.readouterr().err


def test_python_requirement_is_checked(env, capsys):
    pkg = locked("app", "1.0")
    env["write_lock"](pkg)
    env["index"]["app"] = [index_file(pkg, requires_python=">=99")]
    assert run(env) == 1
    assert "Python version" in capsys.readouterr().err


def test_platform_incompatible_wheel(env, capsys):
    env["write_lock"](locked("app", "1.0", tag="cp27-cp27m-win32"))
    assert run(env) == 1
    assert "not compatible with this platform" in capsys.readouterr().err
    assert env["wheels"] == []


def test_yanked_file_warns_but_installs(env, capsys):
    pkg = locked("app", "1.0")
    env["write_lock"](pkg)
    env["index"]["app"] = [index_file(pkg, yanked=True)]
    assert run(env) == 0
    assert "yanked" in capsys.readouterr().err
    assert env["wheels"] == ["app-1.0-py3-none-any.whl"]


def test_dry_run(env, capsys):
    env["write_lock"](locked("app", "1.0"), locked("lib", "2.0"))
    env["installed"].append(("lib", "1.0"))
    assert run(env, "--dry-run") == 0
    out = capsys.readouterr().out
    assert "Would install: app==1.0" in out
    assert "Would replace: lib 1.0 -> 2.0" in out
    assert env["wheels"] == [] and env["uninstalled"] == []


def test_refuses_outside_virtualenv(env, monkeypatch, capsys):
    env["write_lock"](locked("app", "1.0"))
    monkeypatch.setattr(sync_command.sys, "base_prefix", "/venv-test")
    assert run(env) == 1
    assert "virtual environment" in capsys.readouterr().err
    assert run(env, "--system", "--dry-run") == 0


def test_missing_and_invalid_lock_files(env, capsys):
    assert run(env) == 1
    assert "cannot read" in capsys.readouterr().err
    env["lock"].write_text("garbage [")
    assert run(env) == 1
    assert "invalid TOML" in capsys.readouterr().err


def test_dependents_conflict_blocks_replacement(env, capsys):
    env["write_lock"](locked("lib", "2.0"))
    env["installed"].append(("lib", "1.0"))
    env["conflicts"] = ["other 1.0 requires lib<2, but lib would become 2.0"]
    assert run(env) == 1
    assert "would break installed packages" in capsys.readouterr().err
    assert env["uninstalled"] == []


def test_nexpip_is_never_replaced(env, capsys):
    env["write_lock"](locked("nexpip", "9.0"))
    env["installed"].append(("nexpip", "0.3.0.dev0"))
    assert run(env) == 1
    assert "refusing to replace nexpip" in capsys.readouterr().err


def test_self_dependency_replacement_preloads(env):
    env["write_lock"](locked("packaging", "27.0"))
    env["installed"].append(("packaging", "26.0"))
    assert run(env) == 0
    assert len(env["preloaded"]) == 1


def test_failure_reports_progress(env, capsys):
    env["write_lock"](locked("app", "1.0"), locked("lib", "2.0"))
    env["fail_on"] = "lib-2.0"
    assert run(env) == 1
    captured = capsys.readouterr()
    assert "boom" in captured.err
    assert "changed before the failure: app-1.0" in captured.out
