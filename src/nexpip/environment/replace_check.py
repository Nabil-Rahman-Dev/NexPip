"""Check that replacing packages does not break the ones that stay."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from importlib import metadata
from importlib.metadata import Distribution

from packaging.version import Version

from nexpip.environment.details import applicable_requirements
from nexpip.environment.inventory import normalize_name


def dependents_conflicts(
    replacements: Mapping[str, Version],
    dists: Iterable[Distribution] | None = None,
) -> list[str]:
    """Describe installed packages whose requirements the new versions break."""
    wanted = {normalize_name(name): version for name, version in replacements.items()}
    source = metadata.distributions() if dists is None else dists
    messages: list[str] = []
    seen: set[str] = set()
    for dist in source:
        name = dist.metadata.get("Name")
        if not name:
            continue
        key = normalize_name(name)
        if key in wanted or key in seen:
            continue
        seen.add(key)
        for req in applicable_requirements(dist):
            target = normalize_name(req.name)
            version = wanted.get(target)
            if version is not None and not req.specifier.contains(
                version, prereleases=True
            ):
                messages.append(
                    f"{name} {dist.version} requires {req}, "
                    f"but {target} would become {version}"
                )
    return sorted(messages)
