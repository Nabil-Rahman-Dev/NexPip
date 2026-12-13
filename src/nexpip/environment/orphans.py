"""Find dependencies that nothing needs any more."""

from __future__ import annotations

from collections.abc import Iterable
from importlib import metadata
from importlib.metadata import Distribution

from nexpip.environment.details import applicable_requirements
from nexpip.environment.inventory import normalize_name

REASON_FILE = "NEXPIP_REASON"
REQUESTED = "requested"
DEPENDENCY = "dependency"

# Never removed automatically, whatever their marker says.
NEVER_REMOVE = frozenset({"nexpip", "pip", "setuptools", "wheel"})


def read_reason(dist: Distribution) -> str | None:
    """Return why NexPip installed ``dist`` ("requested"/"dependency") or None."""
    try:
        text = dist.read_text(REASON_FILE)
    except (OSError, UnicodeDecodeError):
        return None
    value = (text or "").strip()
    return value or None


def _unique(dists: Iterable[Distribution]) -> dict[str, Distribution]:
    found: dict[str, Distribution] = {}
    for dist in dists:
        name = dist.metadata.get("Name")
        if name:
            found.setdefault(normalize_name(name), dist)
    return found


def reasons_by_name(dists: Iterable[Distribution] | None = None) -> dict[str, str | None]:
    """Map normalized package names to their installation reason."""
    source = metadata.distributions() if dists is None else dists
    return {key: read_reason(dist) for key, dist in _unique(source).items()}


def find_orphans(dists: Iterable[Distribution] | None = None) -> list[Distribution]:
    """Return dependencies installed by NexPip that no remaining package needs.

    Only packages explicitly marked as dependencies can be orphans. Packages
    installed any other way (pip, older NexPip versions, by name) are treated
    as wanted, and everything they require is kept as well.
    """
    source = metadata.distributions() if dists is None else dists
    unique = _unique(source)
    removable = {
        key
        for key, dist in unique.items()
        if read_reason(dist) == DEPENDENCY and key not in NEVER_REMOVE
    }
    stack = [key for key in unique if key not in removable]
    kept = set(stack)
    while stack:
        key = stack.pop()
        for req in applicable_requirements(unique[key]):
            target = normalize_name(req.name)
            if target in unique and target not in kept:
                kept.add(target)
                stack.append(target)
    return [unique[key] for key in sorted(removable) if key not in kept]
