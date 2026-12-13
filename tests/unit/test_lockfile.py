import pytest
from packaging.requirements import Requirement
from packaging.version import Version

from nexpip.core.lockfile import (
    LockedPackage,
    LockFile,
    LockfileError,
    build_lock,
    parse,
    read_lockfile,
    render,
)
from nexpip.registry.simple import DistributionFile
from nexpip.resolver.model import Candidate

SHA = "ab" * 32


def candidate(name, version, sha=SHA):
    filename = f"{name}-{version}-py3-none-any.whl"
    item = DistributionFile(
        filename=filename,
        url="https://f.example/" + filename,
        kind="wheel",
        version=Version(version),
        sha256=sha,
        requires_python=None,
        yanked=False,
    )
    return Candidate(name, Version(version), item)


def sample():
    return LockFile(
        "https://pypi.example/simple/",
        ("app",),
        (
            LockedPackage("lib", "2.0", "lib-2.0-py3-none-any.whl", SHA, False),
            LockedPackage("app", "1.0", "app-1.0-py3-none-any.whl", SHA, True),
        ),
    )


def table(**override):
    base = {
        "name": "app",
        "version": "1.0",
        "filename": "app-1.0-py3-none-any.whl",
        "sha256": SHA,
        "requested": True,
    }
    base.update(override)
    return base


def text_with(package):
    lines = ['version = 1', '', '[metadata]', 'index = "https://x/simple/"',
             'requirements = []', '', '[[package]]']
    for key, value in package.items():
        shown = str(value).lower() if isinstance(value, bool) else f'"{value}"'
        lines.append(f"{key} = {shown}")
    return "\n".join(lines) + "\n"


def test_build_lock_flags_requested_roots():
    result = {"app": candidate("app", "1.0"), "lib": candidate("lib", "2.0")}
    lock = build_lock(result, [Requirement("app")], "https://i/simple/")
    assert [(p.name, p.requested) for p in lock.packages] == [("app", True), ("lib", False)]
    assert lock.requirements == ("app",)


def test_build_lock_requires_hash():
    result = {"app": candidate("app", "1.0", sha=None)}
    with pytest.raises(LockfileError):
        build_lock(result, [Requirement("app")], "https://i/simple/")


def test_render_parse_roundtrip_is_sorted():
    parsed = parse(render(sample()))
    assert [p.name for p in parsed.packages] == ["app", "lib"]
    assert parsed.index == "https://pypi.example/simple/"
    assert parsed.requirements == ("app",)
    assert parsed.packages[0].requested is True
    assert parsed.packages[1].requested is False


def test_roundtrip_with_special_characters():
    lock = LockFile('https://x/a"b\\c', ('pkg>=1; python_version >= "3"',), ())
    parsed = parse(render(lock))
    assert parsed.index == lock.index
    assert parsed.requirements == lock.requirements


def test_name_is_normalized():
    parsed = parse(text_with(table(name="Foo_Bar")))
    assert parsed.packages[0].name == "foo-bar"


@pytest.mark.parametrize(
    "bad",
    [
        {"sha256": "xyz"},
        {"sha256": "ab" * 31},
        {"version": "not a version"},
        {"filename": "../evil-1.0-py3-none-any.whl"},
        {"filename": "a/b-1.0-py3-none-any.whl"},
        {"filename": ".hidden-1.0-py3-none-any.whl"},
        {"filename": "app-1.0.tar.gz"},
        {"requested": "yes"},
        {"name": ""},
    ],
)
def test_invalid_packages_rejected(bad):
    with pytest.raises(LockfileError):
        parse(text_with(table(**bad)))


def test_duplicate_package_rejected():
    text = text_with(table()) + "\n[[package]]\n" + "\n".join(
        f'{k} = "{v}"' if not isinstance(v, bool) else f"{k} = true"
        for k, v in table().items()
    ) + "\n"
    with pytest.raises(LockfileError):
        parse(text)


@pytest.mark.parametrize(
    "text",
    [
        "this is [not toml",
        "version = 2\n[metadata]\nindex = \"x\"\n",
        "version = 1\n",
        'version = 1\n[metadata]\nindex = ""\n',
        'version = 1\n[metadata]\nindex = "x"\nrequirements = "oops"\n',
        'version = 1\npackage = "oops"\n[metadata]\nindex = "x"\n',
    ],
)
def test_malformed_files_rejected(text):
    with pytest.raises(LockfileError):
        parse(text)


def test_read_lockfile(tmp_path):
    path = tmp_path / "nexpip.lock"
    path.write_text(render(sample()))
    assert len(read_lockfile(path).packages) == 2


def test_read_missing_and_invalid_files(tmp_path):
    with pytest.raises(LockfileError):
        read_lockfile(tmp_path / "missing.lock")
    bad = tmp_path / "bad.lock"
    bad.write_text("nonsense [")
    with pytest.raises(LockfileError) as exc:
        read_lockfile(bad)
    assert "bad.lock" in str(exc.value)
