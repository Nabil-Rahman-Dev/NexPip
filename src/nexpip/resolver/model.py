"""Data model shared by the resolver and its candidate sources."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from packaging.requirements import Requirement
from packaging.version import Version

from nexpip.registry.simple import DistributionFile


@dataclass(frozen=True)
class Candidate:
    """One concrete release of a project that could be installed."""

    name: str
    version: Version
    file: DistributionFile | None = None

    def __str__(self) -> str:
        return f"{self.name}=={self.version}"


class CandidateSource(Protocol):
    """Where the resolver gets releases and their dependencies from."""

    def candidates(self, name: str) -> list[Candidate]:
        """Return every installable release of the (normalized) project."""
        ...

    def dependencies(self, candidate: Candidate) -> list[Requirement]:
        """Return the requirements that apply to this environment."""
        ...
