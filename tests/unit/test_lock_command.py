import pytest
from packaging.requirements import Requirement
from packaging.version import Version

from nexpip.cli import lock_command
from nexpip.cli.main import main
from nexpip.core.lockfile import read_lockfile
from nexpip.registry.simple import DistributionFile
from nexpip.resolver.model import Candidate

PACKAGES = {"app": {"1.0": ["lib>=1"]}, "lib": {"1.0": [], "2.0": []}}


class FakeSource:
    def __init__(self, hashed=True):
        self.hashed = hashed

    def candidates(self, name):
        out = []
        for version in PACKAGES.get(name, {}):
            filename = f"{name}-{version}-py3-none-any.whl"
            item = DistributionFile(
                filename=filename,
                url="https://f.example/" + filename,
                kind="wheel",
                version=Version(version),
                sha256=("cd" * 32) if self.hashed else None,
                requires_python=None,
                yanked=False,
            )
            out.append(Candidate(name, Version(version), item))
        return out

    def dependencies(self, candidate):
        return [Requirement(d) for d in PACKAGES[candidate.name][str(candidate.version)]]


@pytest.fixture
def env(monkeypatch):
    state = {"hashed": True}
    monkeypatch.setattr(
        lock_command,
        "make_source",
        lambda: (FakeSource(state["hashed"]), 15.0, "https://idx.example/simple/"),
    )
    return state


def test_lock_writes_file(env, tmp_path, capsys):
    target = tmp_path / "nexpip.lock"
    assert main(["lock", "app", "-o", str(target)]) == 0
    assert "Locked 2 package(s)" in capsys.readouterr().out
    lock = read_lockfile(target)
    assert lock.index == "https://idx.example/simple/"
    assert [(p.name, p.version, p.requested) for p in lock.packages] == [
        ("app", "1.0", True),
        ("lib", "2.0", False),
    ]
    assert lock.packages[0].sha256 == "cd" * 32


def test_lock_from_requirements_file(env, tmp_path):
    reqs = tmp_path / "requirements.txt"
    reqs.write_text("app\n")
    target = tmp_path / "x.lock"
    assert main(["lock", "-r", str(reqs), "-o", str(target)]) == 0
    assert len(read_lockfile(target).packages) == 2


def test_existing_lock_not_overwritten(env, tmp_path, capsys):
    target = tmp_path / "nexpip.lock"
    target.write_text("keep me")
    assert main(["lock", "app", "-o", str(target)]) == 1
    assert "already exists" in capsys.readouterr().err
    assert target.read_text() == "keep me"


def test_force_overwrites(env, tmp_path):
    target = tmp_path / "nexpip.lock"
    target.write_text("old")
    assert main(["lock", "app", "-o", str(target), "--force"]) == 0
    assert "[[package]]" in target.read_text()


def test_missing_hash_refused(env, tmp_path, capsys):
    env["hashed"] = False
    target = tmp_path / "nexpip.lock"
    assert main(["lock", "app", "-o", str(target)]) == 1
    assert "no SHA-256" in capsys.readouterr().err
    assert not target.exists()


def test_unresolvable(env, tmp_path, capsys):
    assert main(["lock", "nosuch", "-o", str(tmp_path / "x.lock")]) == 1
    assert "cannot satisfy" in capsys.readouterr().err


def test_no_requirements(env, capsys):
    assert main(["lock"]) == 1
    assert "no requirements given" in capsys.readouterr().err


def test_invalid_requirement(env, capsys):
    assert main(["lock", "???"]) == 1
    assert "invalid requirement" in capsys.readouterr().err


def test_bad_requirements_file(env, tmp_path, capsys):
    reqs = tmp_path / "requirements.txt"
    reqs.write_text("-e .\n")
    assert main(["lock", "-r", str(reqs), "-o", str(tmp_path / "x.lock")]) == 1
    assert "unsupported option" in capsys.readouterr().err


def test_unwritable_output(env, tmp_path, capsys):
    assert main(["lock", "app", "-o", str(tmp_path / "nodir" / "x.lock")]) == 1
    assert "cannot write" in capsys.readouterr().err
