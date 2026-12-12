from nexpip.cli.main import main
from nexpip.environment.details import get_details


def test_details_for_installed_package():
    details = get_details("pytest")
    assert details is not None
    assert details.name.lower() == "pytest"
    assert "packaging" in [r.lower() for r in details.requires]


def test_required_by_is_reverse_of_requires():
    details = get_details("packaging")
    assert details is not None
    assert "pytest" in [r.lower() for r in details.required_by]


def test_details_missing_package():
    assert get_details("definitely-not-installed-xyz") is None


def test_show_command(capsys):
    assert main(["show", "nexpip"]) == 0
    out = capsys.readouterr().out
    assert "Name: nexpip" in out
    line = next(l for l in out.splitlines() if l.startswith("Requires:"))
    assert "packaging" in line


def test_info_alias(capsys):
    assert main(["info", "pytest"]) == 0
    assert "Name: pytest" in capsys.readouterr().out


def test_show_missing_returns_error(capsys):
    assert main(["show", "definitely-not-installed-xyz"]) == 1
    assert "not installed" in capsys.readouterr().err
