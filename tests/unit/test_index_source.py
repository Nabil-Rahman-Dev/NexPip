import pytest
from packaging.requirements import Requirement
from packaging.tags import Tag

from nexpip.cli.main import main
from nexpip.registry.metadata import parse_core_metadata
from nexpip.registry.simple import ProjectNotFoundError, parse_json
from nexpip.resolver import pypi_source
from nexpip.resolver.pypi_source import IndexSource
from nexpip.resolver.resolve import resolve

RANKS = {Tag("py3", "none", "any"): 0}
PROJECTS = {
    "app": {"1.0": ["lib>=1"], "2.0": ["lib>=2"]},
    "lib": {"1.0": [], "1.5": [], "2.0": []},
}
CALLS = {"metadata": 0}


def fake_fetch_project(name, index_url, timeout=15.0):
    if name not in PROJECTS:
        raise ProjectNotFoundError(name)
    files = [
        {
            "filename": f"{name}-{v}-py3-none-any.whl",
            "url": f"https://f.example/{name}-{v}-py3-none-any.whl",
            "hashes": {},
            "core-metadata": True,
        }
        for v in PROJECTS[name]
    ]
    return parse_json({"name": name, "files": files}, f"https://p.example/{name}/")


def fake_fetch_metadata(item, timeout=15.0):
    CALLS["metadata"] += 1
    name, version = item.filename.split("-")[:2]
    lines = ["Metadata-Version: 2.1", f"Name: {name}", f"Version: {version}"]
    lines += [f"Requires-Dist: {dep}" for dep in PROJECTS[name][version]]
    return parse_core_metadata("\n".join(lines) + "\n")


@pytest.fixture(autouse=True)
def patched(monkeypatch, tmp_path):
    CALLS["metadata"] = 0
    monkeypatch.setattr(pypi_source, "fetch_project", fake_fetch_project)
    monkeypatch.setattr(pypi_source, "fetch_metadata", fake_fetch_metadata)
    monkeypatch.setenv("NEXPIP_CONFIG_DIR", str(tmp_path / "cfg"))


def make_source():
    return IndexSource("https://p.example/simple/", ranks=RANKS, python_version="3.13.0")


def test_candidates_are_sorted_and_normalized():
    found = make_source().candidates("Lib")
    assert [str(c.version) for c in found] == ["1.0", "1.5", "2.0"]
    assert all(c.name == "lib" for c in found)


def test_unknown_project_has_no_candidates():
    assert make_source().candidates("nosuch") == []


def test_dependencies_are_cached():
    source = make_source()
    candidate = source.candidates("app")[0]
    first = source.dependencies(candidate)
    second = source.dependencies(candidate)
    assert [r.name for r in first] == ["lib"]
    assert first == second
    assert CALLS["metadata"] == 1


def test_resolve_with_index_source():
    result = resolve([Requirement("app")], make_source())
    assert {k: str(v) for k, v in result.items()} == {
        "app": "app==2.0",
        "lib": "lib==2.0",
    }


def test_resolve_older_app_when_constrained():
    result = resolve([Requirement("app<2"), Requirement("lib<2")], make_source())
    assert str(result["app"]) == "app==1.0"
    assert str(result["lib"]) == "lib==1.5"


def test_resolve_command_success(capsys):
    assert main(["resolve", "app"]) == 0
    out = capsys.readouterr().out
    assert "app==2.0" in out and "lib==2.0" in out
    assert "Resolved 2 package(s)." in out


def test_resolve_command_conflict(capsys):
    assert main(["resolve", "app", "lib<1"]) == 1
    assert "cannot satisfy" in capsys.readouterr().err


def test_resolve_command_invalid_requirement(capsys):
    assert main(["resolve", "???"]) == 1
    assert "invalid requirement" in capsys.readouterr().err
