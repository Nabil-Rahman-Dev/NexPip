"""Choose an installable file for a project version."""

from __future__ import annotations

import sys
from collections.abc import Iterable

from packaging.specifiers import InvalidSpecifier, SpecifierSet
from packaging.tags import Tag, sys_tags
from packaging.utils import parse_wheel_filename
from packaging.version import Version

from nexpip.registry.simple import WHEEL, DistributionFile, ProjectIndex


def supported_ranks() -> dict[Tag, int]:
    """Map every tag this interpreter supports to its priority (0 = best)."""
    ranks: dict[Tag, int] = {}
    for rank, tag in enumerate(sys_tags()):
        ranks.setdefault(tag, rank)
    return ranks


def current_python() -> str:
    """Return the running Python version as ``major.minor.micro``."""
    return ".".join(str(part) for part in sys.version_info[:3])


def python_ok(requires_python: str | None, python_version: str | None = None) -> bool:
    """Check a Requires-Python specifier against a Python version.

    An unparseable specifier is treated as incompatible (conservative).
    """
    if not requires_python:
        return True
    try:
        spec = SpecifierSet(requires_python)
    except InvalidSpecifier:
        return False
    return spec.contains(python_version or current_python(), prereleases=True)


def best_wheel(
    files: Iterable[DistributionFile],
    version: Version,
    ranks: dict[Tag, int] | None = None,
    python_version: str | None = None,
) -> DistributionFile | None:
    """Return the most specific compatible wheel of ``version``, if any."""
    ranks = supported_ranks() if ranks is None else ranks
    best: DistributionFile | None = None
    best_rank: int | None = None
    for item in files:
        if item.kind != WHEEL or item.version != version or item.yanked:
            continue
        if not python_ok(item.requires_python, python_version):
            continue
        try:
            _, _, _, tags = parse_wheel_filename(item.filename)
        except ValueError:
            continue
        found = [ranks[tag] for tag in tags if tag in ranks]
        if not found:
            continue
        rank = min(found)
        if best_rank is None or rank < best_rank:
            best, best_rank = item, rank
    return best


def pick_version(
    index: ProjectIndex,
    ranks: dict[Tag, int] | None = None,
    python_version: str | None = None,
    allow_prereleases: bool = False,
) -> tuple[Version, DistributionFile] | None:
    """Return the newest version that has a compatible wheel, with that wheel."""
    ranks = supported_ranks() if ranks is None else ranks
    versions = sorted(index.versions(), reverse=True)
    if not allow_prereleases:
        versions = [v for v in versions if not v.is_prerelease] or versions
    for version in versions:
        wheel = best_wheel(index.files, version, ranks, python_version)
        if wheel is not None:
            return version, wheel
    return None
