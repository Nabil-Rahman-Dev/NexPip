from nexpip.cli.main import main
from nexpip.environment.check import CONFLICT, MISSING, find_problems


class FakeDist:
    def __init__(self, name, version, requires=None):
        self.metadata = {"Name": name}
        self.version = version
        self.requires = requires


def test_ok_environment():
    dists = [FakeDist("a", "1.0", ["b>=1"]), FakeDist("b", "1.5")]
    assert find_problems(dists) == []


def test_missing_dependency():
    problems = find_problems([FakeDist("a", "1.0", ["b>=1"])])
    assert len(problems) == 1
    assert problems[0].kind == MISSING
    assert "not installed" in problems[0].describe()


def test_version_conflict():
    dists = [FakeDist("a", "1.0", ["b>=2"]), FakeDist("b", "1.0")]
    problems = find_problems(dists)
    assert len(problems) == 1
    assert problems[0].kind == CONFLICT
    assert problems[0].installed == "1.0"


def test_marker_and_extra_requirements_ignored():
    dists = [
        FakeDist("a", "1.0", ["b; python_version < '3'", "c; extra == 'dev'"])
    ]
    assert find_problems(dists) == []


def test_name_normalization():
    dists = [FakeDist("a", "1.0", ["Foo_Bar>=1"]), FakeDist("foo-bar", "1.2")]
    assert find_problems(dists) == []


def test_check_command_on_clean_env(capsys):
    assert main(["check"]) == 0
    assert "No broken requirements" in capsys.readouterr().out
