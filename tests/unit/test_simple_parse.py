import pytest

from nexpip.registry.simple import (
    OTHER,
    SDIST,
    WHEEL,
    RegistryError,
    fetch_project,
    parse_html,
    parse_json,
    project_url,
)

BASE = "https://pypi.example/simple/demo/"

JSON_DOC = {
    "meta": {"api-version": "1.0"},
    "name": "demo",
    "files": [
        {
            "filename": "demo-1.0.0-py3-none-any.whl",
            "url": "../../files/demo-1.0.0-py3-none-any.whl",
            "hashes": {"sha256": "aa" * 32},
            "requires-python": ">=3.8",
            "yanked": False,
        },
        {
            "filename": "demo-2.0.0.tar.gz",
            "url": "https://files.example/demo-2.0.0.tar.gz",
            "hashes": {"sha256": "bb" * 32},
        },
        {
            "filename": "demo-3.0.0.tar.gz",
            "url": "https://files.example/demo-3.0.0.tar.gz",
            "hashes": {},
            "yanked": "broken release",
        },
        {
            "filename": "demo-4.0.0rc1.tar.gz",
            "url": "https://files.example/demo-4.0.0rc1.tar.gz",
            "hashes": {},
        },
    ],
}

HTML_DOC = """<!DOCTYPE html><html><body>
<a href="https://files.example/demo-1.0.0-py3-none-any.whl#sha256=aaaa"
   data-requires-python="&gt;=3.8">demo-1.0.0-py3-none-any.whl</a>
<a href="/files/demo-2.0.0.tar.gz#sha256=bbbb"
   data-yanked="bad release">demo-2.0.0.tar.gz</a>
<a href="/files/readme.txt">readme.txt</a>
</body></html>"""


def test_project_url_normalizes_name():
    assert project_url("https://x/simple", "Foo_Bar") == "https://x/simple/foo-bar/"


def test_parse_json_files():
    index = parse_json(JSON_DOC, BASE)
    wheel, sdist = index.files[0], index.files[1]
    assert wheel.kind == WHEEL
    assert wheel.url == "https://pypi.example/files/demo-1.0.0-py3-none-any.whl"
    assert wheel.sha256 == "aa" * 32
    assert wheel.requires_python == ">=3.8"
    assert sdist.kind == SDIST
    assert index.files[2].yanked is True


def test_json_versions_and_latest():
    index = parse_json(JSON_DOC, BASE)
    assert [str(v) for v in index.versions()] == ["1.0.0", "2.0.0", "4.0.0rc1"]
    assert "3.0.0" in [str(v) for v in index.versions(include_yanked=True)]
    assert str(index.latest()) == "2.0.0"


def test_parse_html_files():
    index = parse_html(HTML_DOC, BASE, "demo")
    wheel, sdist, other = index.files
    assert wheel.requires_python == ">=3.8"
    assert wheel.sha256 == "aaaa"
    assert sdist.yanked is True
    assert sdist.url == "https://pypi.example/files/demo-2.0.0.tar.gz"
    assert other.kind == OTHER and other.version is None


def test_invalid_json_page_rejected():
    with pytest.raises(RegistryError):
        parse_json({"files": "nope"}, BASE)


@pytest.mark.parametrize(
    "url",
    ["http://example.com/simple/", "file:///etc/passwd", "ftp://example.com/simple/"],
)
def test_insecure_urls_refused(url):
    with pytest.raises(RegistryError):
        fetch_project("demo", url)
