from packaging.tags import Tag
from packaging.version import Version

from nexpip.registry.simple import parse_html, parse_json
from nexpip.resolver.candidates import best_wheel, python_ok

BASE = "https://pypi.example/simple/demo/"
V = Version("1.0.0")
RANKS = {
    Tag("cp313", "cp313", "linux_x86_64"): 0,
    Tag("py3", "none", "any"): 5,
}


def make_index(*items):
    files = [
        {"filename": n, "url": "https://f.example/" + n, "hashes": {}, **extra}
        for n, extra in items
    ]
    return parse_json({"name": "demo", "files": files}, BASE)


def test_prefers_best_ranked_wheel():
    index = make_index(
        ("demo-1.0.0-py3-none-any.whl", {}),
        ("demo-1.0.0-cp313-cp313-linux_x86_64.whl", {}),
    )
    chosen = best_wheel(index.files, V, RANKS, "3.13.0")
    assert chosen.filename.endswith("linux_x86_64.whl")


def test_incompatible_platform_skipped():
    index = make_index(("demo-1.0.0-cp313-cp313-win_amd64.whl", {}))
    assert best_wheel(index.files, V, RANKS, "3.13.0") is None


def test_requires_python_filters():
    index = make_index(("demo-1.0.0-py3-none-any.whl", {"requires-python": ">=3.99"}))
    assert best_wheel(index.files, V, RANKS, "3.13.0") is None


def test_yanked_filtered():
    index = make_index(("demo-1.0.0-py3-none-any.whl", {"yanked": True}))
    assert best_wheel(index.files, V, RANKS, "3.13.0") is None


def test_other_version_and_sdist_ignored():
    index = make_index(
        ("demo-2.0.0-py3-none-any.whl", {}),
        ("demo-1.0.0.tar.gz", {}),
    )
    assert best_wheel(index.files, V, RANKS, "3.13.0") is None


def test_python_ok():
    assert python_ok(None, "3.13.0")
    assert python_ok(">=3.8", "3.13.0")
    assert not python_ok("<3.0", "3.13.0")
    assert not python_ok("not a specifier", "3.13.0")


def test_json_metadata_flags():
    index = make_index(
        ("a-1.0-py3-none-any.whl", {"core-metadata": {"sha256": "ab"}}),
        ("b-1.0-py3-none-any.whl", {"dist-info-metadata": True}),
        ("c-1.0-py3-none-any.whl", {}),
    )
    a, b, c = index.files
    assert a.has_metadata and a.metadata_sha256 == "ab"
    assert b.has_metadata and b.metadata_sha256 is None
    assert not c.has_metadata


def test_html_metadata_flags():
    html = (
        '<a href="/f/a.whl" data-core-metadata>a-1.0-py3-none-any.whl</a>'
        '<a href="/f/b.whl" data-dist-info-metadata="sha256=ff">'
        "b-1.0-py3-none-any.whl</a>"
        '<a href="/f/c.whl" data-core-metadata="false">c-1.0-py3-none-any.whl</a>'
        '<a href="/f/d.whl">d-1.0-py3-none-any.whl</a>'
    )
    a, b, c, d = parse_html(html, BASE, "demo").files
    assert a.has_metadata and a.metadata_sha256 is None
    assert b.has_metadata and b.metadata_sha256 == "ff"
    assert not c.has_metadata
    assert not d.has_metadata
