import pytest
from packaging.requirements import Requirement
from packaging.version import Version

from nexpip.resolver.model import Candidate
from nexpip.resolver.resolve import ResolutionFailed, resolve


class FakeSource:
    def __init__(self, packages):
        self.packages = packages

    def candidates(self, name):
        return [Candidate(name, Version(v)) for v in self.packages.get(name, {})]

    def dependencies(self, candidate):
        deps = self.packages[candidate.name][str(candidate.version)]
        return [Requirement(d) for d in deps]


def run(packages, *roots, **kwargs):
    result = resolve([Requirement(r) for r in roots], FakeSource(packages), **kwargs)
    return {name: str(c.version) for name, c in result.items()}


def test_picks_newest_versions():
    pkgs = {"a": {"1.0": ["b>=1"]}, "b": {"1.0": [], "2.0": []}}
    assert run(pkgs, "a") == {"a": "1.0", "b": "2.0"}


def test_backtracks_to_older_release():
    pkgs = {
        "a": {"1.0": ["b>=1"], "2.0": ["b>=2"]},
        "b": {"1.0": [], "2.0": []},
    }
    assert run(pkgs, "a", "b<2") == {"a": "1.0", "b": "1.0"}


def test_conflict_reports_failure():
    pkgs = {"a": {"2.0": ["b>=1"]}, "b": {"1.0": []}}
    with pytest.raises(ResolutionFailed) as exc:
        run(pkgs, "a>=2", "b<1")
    assert "cannot satisfy" in str(exc.value)


def test_unknown_package_fails():
    with pytest.raises(ResolutionFailed) as exc:
        run({}, "nosuch")
    assert "nosuch" in str(exc.value)


def test_circular_dependencies_resolve():
    pkgs = {"a": {"1.0": ["b"]}, "b": {"1.0": ["a"]}}
    assert run(pkgs, "a") == {"a": "1.0", "b": "1.0"}


def test_prereleases_excluded_by_default():
    pkgs = {"a": {"1.0": [], "2.0rc1": []}}
    assert run(pkgs, "a") == {"a": "1.0"}
    assert run(pkgs, "a", allow_prereleases=True) == {"a": "2.0rc1"}
    assert run(pkgs, "a>=2.0rc1") == {"a": "2.0rc1"}


def test_name_normalization():
    pkgs = {"foo-bar": {"1.0": []}}
    assert run(pkgs, "Foo_Bar") == {"foo-bar": "1.0"}
