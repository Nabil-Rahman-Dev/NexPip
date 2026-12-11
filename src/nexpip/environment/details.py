"""Detailed metadata for a single installed package."""

from __future__ import annotations

from dataclasses import dataclass
from importlib import metadata
from importlib.metadata import Distribution

from packaging.requirements import InvalidRequirement, Requirement

from nexpip.environment.inventory import normalize_name


@dataclass(frozen=True)
class PackageDetails:
    """Metadata and relationships of an installed package."""

    name: str
    version: str
    summary: str
    home_page: str
    author: str
    license: str
    requires_python: str
    location: str
    requires: tuple[str, ...]
    required_by: tuple[str, ...]


def applicable_requirements(dist: Distribution) -> list[Requirement]:
    """Return requirements whose markers apply to this environment."""
    result: list[Requirement] = []
    for raw in dist.requires or []:
        try:
            req = Requirement(raw)
        except InvalidRequirement:
            continue
        if req.marker is not None and not req.marker.evaluate({"extra": ""}):
            continue
        result.append(req)
    return result


def runtime_requirements(dist: Distribution) -> list[str]:
    """Return names of runtime dependencies that apply to this environment."""
    names: dict[str, str] = {}
    for req in applicable_requirements(dist):
        names.setdefault(normalize_name(req.name), req.name)
    return [names[key] for key in sorted(names)]


def _first_line(value: str | None) -> str:
    """Return the first non-empty line of ``value`` (or an empty string)."""
    if not value or not value.strip():
        return ""
    return value.strip().splitlines()[0]


def get_details(name: str) -> PackageDetails | None:
    """Return details for an installed package, or None if not installed."""
    try:
        dist = metadata.distribution(name)
    except metadata.PackageNotFoundError:
        return None
    meta = dist.metadata
    real_name = meta.get("Name") or name
    key = normalize_name(real_name)

    required_by: dict[str, str] = {}
    for other in metadata.distributions():
        other_name = other.metadata.get("Name")
        if not other_name:
            continue
        deps = {normalize_name(dep) for dep in runtime_requirements(other)}
        if key in deps:
            required_by.setdefault(normalize_name(other_name), other_name)

    return PackageDetails(
        name=real_name,
        version=dist.version,
        summary=_first_line(meta.get("Summary")),
        home_page=_first_line(meta.get("Home-page")),
        author=_first_line(meta.get("Author") or meta.get("Author-email")),
        license=_first_line(meta.get("License-Expression") or meta.get("License")),
        requires_python=_first_line(meta.get("Requires-Python")),
        location=str(dist.locate_file("")),
        requires=tuple(runtime_requirements(dist)),
        required_by=tuple(required_by[k] for k in sorted(required_by)),
    )
