from packaging.tags import Tag

from nexpip.registry.simple import parse_json
from nexpip.resolver.candidates import pick_version

RANKS = {Tag("py3", "none", "any"): 0}
BASE = "https://pypi.example/simple/demo/"


def index(*names):
    files = [
        {"filename": n, "url": "https://f.example/" + n, "hashes": {}}
        for n in names
    ]
    return parse_json({"name": "demo", "files": files}, BASE)


def test_prefers_latest_stable():
    idx = index(
        "demo-1.0-py3-none-any.whl",
        "demo-2.0-py3-none-any.whl",
        "demo-3.0rc1-py3-none-any.whl",
    )
    version, wheel = pick_version(idx, RANKS, "3.13.0")
    assert str(version) == "2.0"
    assert wheel.filename == "demo-2.0-py3-none-any.whl"


def test_allow_prereleases():
    idx = index("demo-2.0-py3-none-any.whl", "demo-3.0rc1-py3-none-any.whl")
    version, _ = pick_version(idx, RANKS, "3.13.0", allow_prereleases=True)
    assert str(version) == "3.0rc1"


def test_skips_versions_without_compatible_wheel():
    idx = index("demo-2.0-cp313-cp313-win_amd64.whl", "demo-1.0-py3-none-any.whl")
    version, _ = pick_version(idx, RANKS, "3.13.0")
    assert str(version) == "1.0"


def test_only_prerelease_available():
    idx = index("demo-1.0rc1-py3-none-any.whl")
    version, _ = pick_version(idx, RANKS, "3.13.0")
    assert str(version) == "1.0rc1"


def test_none_when_no_wheel():
    assert pick_version(index("demo-1.0.tar.gz"), RANKS, "3.13.0") is None
