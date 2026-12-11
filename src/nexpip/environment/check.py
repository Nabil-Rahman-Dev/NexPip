"""Verify that installed packages have their requirements satisfied."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from importlib import metadata
from importlib.metadata import Distribution

from packaging.version import InvalidVersion

from nexpip.environment.details import applicable_requirements
from nexpip.environment.inventory import normalize_name

MISSING = "missing"
CONFLICT = "conflict"


@dataclass(frozen=True)
class Problem:
    """A broken requirement of an installed package."""

    package: str
    version: str
    requirement: str
    kind: str
    installed: str = ""

    def describe(self) -> str:
        """Return a human-readable description of the problem."""
        who = f"{self.package} {self.version}"
        if self.kind == MISSING:
            return f"{who} requires {self.requirement}, which is not installed."
        return (
            f"{who} requires {self.requirement}, "
            f"but {self.installed} is installed."
        )


def find_problems(dists: Iterable[Distribution] | None = None) -> list[Problem]:
    """Return missing or conflicting requirements among installed packages."""
    source = metadata.distributions() if dists is None else dists
    unique: dict[str, Distribution] = {}
    for dist in source:
        name = dist.metadata.get("Name")
        if name:
            unique.setdefault(normalize_name(name), dist)

    versions = {key: dist.version for key, dist in unique.items()}
    problems: list[Problem] = []
    for dist in unique.values():
        name = dist.metadata.get("Name")
        for req in applicable_requirements(dist):
            have = versions.get(normalize_name(req.name))
            if have is None:
                problems.append(Problem(name, dist.version, str(req), MISSING))
                continue
            try:
                satisfied = req.specifier.contains(have, prereleases=True)
            except InvalidVersion:
                continue
            if not satisfied:
                problems.append(
                    Problem(name, dist.version, str(req), CONFLICT, have)
                )
    return sorted(problems, key=lambda p: (normalize_name(p.package), p.requirement))
