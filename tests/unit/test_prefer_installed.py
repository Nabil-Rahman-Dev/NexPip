from packaging.requirements import Requirement
from packaging.version import Version

from nexpip.resolver.model import Candidate
from nexpip.resolver.resolve import resolve


class FakeSource:
    def __init__(self, packages):
        self.packages = packages

    def candidates(self, name):
        return [Candidate(name, Version(v)) for v in self.packages.get(name, {})]

    def dependencies(self, candidate):
        return [Requirement(d) for d in self.packages[candidate.name][str(candidate.version)]]


PKGS = {
    "app": {"1.0": ["lib>=1"]},
    "lib": {"1.0": [], "1.5": [], "2.0": []},
}


def versions(result):
    return {name: str(c.version) for name, c in result.items()}


def test_without_preference_newest_wins():
    assert versions(resolve([Requirement("app")], FakeSource(PKGS))) == {
        "app": "1.0",
        "lib": "2.0",
    }


def test_preferred_version_is_kept_when_it_fits():
    result = resolve(
        [Requirement("app")], FakeSource(PKGS), preferred={"lib": Version("1.5")}
    )
    assert versions(result)["lib"] == "1.5"


def test_preference_is_ignored_when_it_does_not_fit():
    result = resolve(
        [Requirement("app"), Requirement("lib>=2")],
        FakeSource(PKGS),
        preferred={"lib": Version("1.5")},
    )
    assert versions(result)["lib"] == "2.0"


def test_preference_for_unknown_version_is_ignored():
    result = resolve(
        [Requirement("app")], FakeSource(PKGS), preferred={"lib": Version("9.9")}
    )
    assert versions(result)["lib"] == "2.0"


def test_preferred_names_are_normalized():
    pkgs = {"foo-bar": {"1.0": [], "2.0": []}}
    result = resolve(
        [Requirement("Foo_Bar")], FakeSource(pkgs), preferred={"Foo_Bar": Version("1.0")}
    )
    assert versions(result) == {"foo-bar": "1.0"}
