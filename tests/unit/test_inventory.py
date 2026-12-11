from nexpip.cli.main import main
from nexpip.environment.inventory import (
    InstalledPackage,
    freeze_lines,
    list_installed,
    normalize_name,
)


def test_normalize_name():
    assert normalize_name("Foo_Bar.baz") == "foo-bar-baz"
    assert normalize_name("A--B") == "a-b"


def test_list_installed_contains_nexpip_and_is_sorted():
    packages = list_installed()
    keys = [p.key for p in packages]
    assert "nexpip" in keys
    assert keys == sorted(keys)
    assert len(keys) == len(set(keys))


def test_freeze_lines_format():
    pkgs = [InstalledPackage("Foo", "1.2.3")]
    assert freeze_lines(pkgs) == ["Foo==1.2.3"]


def test_list_command(capsys):
    assert main(["list"]) == 0
    out = capsys.readouterr().out
    assert "Package" in out
    assert "nexpip" in out


def test_ls_alias(capsys):
    assert main(["ls"]) == 0
    assert "Version" in capsys.readouterr().out


def test_freeze_command(capsys):
    assert main(["freeze"]) == 0
    assert any(
        line.startswith("nexpip==") for line in capsys.readouterr().out.splitlines()
    )
