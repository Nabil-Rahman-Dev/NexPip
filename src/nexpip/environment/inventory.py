"""Inventory of packages installed in the current environment."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from importlib import metadata


def normalize_name(name: str) -> str:
    """Normalize a distribution name as defined by PEP 503."""
    return re.sub(r"[-_.]+", "-", name).lower()


@dataclass(frozen=True)
class InstalledPackage:
    """A distribution installed in the current environment."""

    name: str
    version: str

    @property
    def key(self) -> str:
        """Normalized name used for comparison and sorting."""
        return normalize_name(self.name)


def list_installed() -> list[InstalledPackage]:
    """Return installed distributions, de-duplicated and sorted by name."""
    found: dict[str, InstalledPackage] = {}
    for dist in metadata.distributions():
        name = dist.metadata.get("Name")
        if not name:
            continue
        pkg = InstalledPackage(name, dist.version)
        found.setdefault(pkg.key, pkg)
    return sorted(found.values(), key=lambda p: p.key)


def freeze_lines(packages: Sequence[InstalledPackage] | None = None) -> list[str]:
    """Return ``name==version`` lines for the given (or installed) packages."""
    pkgs = list_installed() if packages is None else packages
    return [f"{p.name}=={p.version}" for p in pkgs]
