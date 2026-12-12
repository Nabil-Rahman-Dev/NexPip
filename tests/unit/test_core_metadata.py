import pytest

from nexpip.registry.metadata import parse_core_metadata
from nexpip.registry.simple import RegistryError

SAMPLE = """Metadata-Version: 2.1
Name: demo
Version: 1.0.0
Requires-Python: >=3.8
Requires-Dist: requests>=2.0
Requires-Dist: colorama; sys_platform == "win32"
Requires-Dist: pytest; extra == "dev"
Requires-Dist: ??? not valid

Long description here.
"""


def test_parse_basic_fields():
    meta = parse_core_metadata(SAMPLE)
    assert meta.name == "demo"
    assert meta.version == "1.0.0"
    assert meta.requires_python == ">=3.8"
    assert [r.name for r in meta.requires] == ["requests", "colorama", "pytest"]


def test_applicable_filters_markers_and_extras():
    meta = parse_core_metadata(SAMPLE)
    names = [r.name for r in meta.applicable({"sys_platform": "linux"})]
    assert names == ["requests"]
    names = [r.name for r in meta.applicable({"sys_platform": "win32"})]
    assert names == ["requests", "colorama"]


def test_missing_name_rejected():
    with pytest.raises(RegistryError):
        parse_core_metadata("Metadata-Version: 2.1\n\nbody")
