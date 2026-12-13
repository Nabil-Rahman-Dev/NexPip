from nexpip.environment.orphans import find_orphans, read_reason, reasons_by_name


class FakeDist:
    def __init__(self, name, requires=None, reason=None, version="1.0"):
        self.metadata = {"Name": name}
        self.version = version
        self.requires = requires
        self._reason = reason

    def read_text(self, filename):
        if filename != "NEXPIP_REASON" or self._reason is None:
            return None
        return self._reason + "\n"


def names(dists):
    return [d.metadata["Name"] for d in dists]


def test_needed_dependency_is_kept():
    dists = [
        FakeDist("app", ["lib"], reason="requested"),
        FakeDist("lib", reason="dependency"),
    ]
    assert find_orphans(dists) == []


def test_unneeded_dependency_is_orphan():
    dists = [FakeDist("app", reason="requested"), FakeDist("lib", reason="dependency")]
    assert names(find_orphans(dists)) == ["lib"]


def test_transitive_dependencies_are_orphans():
    dists = [
        FakeDist("lib", ["deep"], reason="dependency"),
        FakeDist("deep", reason="dependency"),
    ]
    assert names(find_orphans(dists)) == ["deep", "lib"]


def test_shared_dependency_kept_while_one_user_remains():
    dists = [
        FakeDist("app1", ["lib"], reason="requested"),
        FakeDist("lib", reason="dependency"),
    ]
    assert find_orphans(dists) == []


def test_unmarked_packages_are_never_orphans():
    dists = [FakeDist("pipinstalled"), FakeDist("older", reason="requested")]
    assert find_orphans(dists) == []


def test_requirements_of_unmarked_packages_are_kept():
    dists = [FakeDist("tool", ["lib"]), FakeDist("lib", reason="dependency")]
    assert find_orphans(dists) == []


def test_protected_names_are_never_removed():
    dists = [FakeDist("pip", reason="dependency"), FakeDist("nexpip", reason="dependency")]
    assert find_orphans(dists) == []


def test_markers_and_extras_do_not_keep_packages():
    dists = [
        FakeDist("app", ["lib; python_version < '3'", "other; extra == 'x'"],
                 reason="requested"),
        FakeDist("lib", reason="dependency"),
        FakeDist("other", reason="dependency"),
    ]
    assert names(find_orphans(dists)) == ["lib", "other"]


def test_dependency_cycle_with_no_user_is_orphaned():
    dists = [
        FakeDist("a", ["b"], reason="dependency"),
        FakeDist("b", ["a"], reason="dependency"),
    ]
    assert names(find_orphans(dists)) == ["a", "b"]


def test_name_normalization():
    dists = [
        FakeDist("app", ["Foo_Bar"], reason="requested"),
        FakeDist("foo-bar", reason="dependency"),
    ]
    assert find_orphans(dists) == []


def test_read_reason_handles_blank_and_missing():
    assert read_reason(FakeDist("x", reason="requested")) == "requested"
    assert read_reason(FakeDist("x", reason="")) is None
    assert read_reason(FakeDist("x")) is None


def test_reasons_by_name():
    dists = [FakeDist("App", reason="requested"), FakeDist("lib", reason="dependency"),
             FakeDist("old")]
    assert reasons_by_name(dists) == {"app": "requested", "lib": "dependency", "old": None}
