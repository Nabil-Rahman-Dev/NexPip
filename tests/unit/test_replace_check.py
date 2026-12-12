from packaging.version import Version

from nexpip.environment.replace_check import dependents_conflicts


class FakeDist:
    def __init__(self, name, version, requires=None):
        self.metadata = {"Name": name}
        self.version = version
        self.requires = requires


def test_no_conflict_when_new_version_fits():
    dists = [FakeDist("app", "1.0", ["lib>=1,<3"]), FakeDist("lib", "1.0")]
    assert dependents_conflicts({"lib": Version("2.0")}, dists) == []


def test_conflict_reported():
    dists = [FakeDist("app", "1.0", ["lib<2"]), FakeDist("lib", "1.0")]
    messages = dependents_conflicts({"lib": Version("2.0")}, dists)
    assert len(messages) == 1
    assert "app 1.0 requires lib<2" in messages[0]
    assert "lib would become 2.0" in messages[0]


def test_replaced_packages_are_not_checked_against_old_requirements():
    dists = [FakeDist("app", "1.0", ["lib<2"]), FakeDist("lib", "1.0")]
    assert dependents_conflicts({"app": Version("2.0")}, dists) == []


def test_markers_and_extras_ignored():
    dists = [FakeDist("app", "1.0", ["lib<2; python_version < '3'", "lib<2; extra == 'x'"])]
    assert dependents_conflicts({"lib": Version("2.0")}, dists) == []


def test_name_normalization():
    dists = [FakeDist("app", "1.0", ["Foo_Bar<2"])]
    assert len(dependents_conflicts({"foo-bar": Version("2.0")}, dists)) == 1
