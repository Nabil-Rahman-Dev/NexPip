"""Candidate source backed by a PEP 503/691 package index."""

from __future__ import annotations

from packaging.requirements import Requirement
from packaging.tags import Tag

from nexpip.environment.inventory import normalize_name
from nexpip.registry.metadata import fetch_metadata
from nexpip.registry.simple import (
    ProjectIndex,
    ProjectNotFoundError,
    RegistryError,
    fetch_project,
)
from nexpip.resolver.candidates import best_wheel, supported_ranks
from nexpip.resolver.model import Candidate


class IndexSource:
    """Offers wheels from an index as resolver candidates.

    Only wheels compatible with this interpreter are offered. Extras of
    dependencies and source distributions are not supported yet.
    """

    def __init__(
        self,
        index_url: str,
        timeout: float = 15.0,
        ranks: dict[Tag, int] | None = None,
        python_version: str | None = None,
    ) -> None:
        self._index_url = index_url
        self._timeout = timeout
        self._ranks = supported_ranks() if ranks is None else ranks
        self._python_version = python_version
        self._indexes: dict[str, ProjectIndex] = {}
        self._deps: dict[tuple[str, str], list[Requirement]] = {}

    def _index(self, key: str) -> ProjectIndex:
        if key not in self._indexes:
            self._indexes[key] = fetch_project(key, self._index_url, self._timeout)
        return self._indexes[key]

    def candidates(self, name: str) -> list[Candidate]:
        """Return one candidate per version that has a compatible wheel."""
        key = normalize_name(name)
        try:
            index = self._index(key)
        except ProjectNotFoundError:
            return []
        found: list[Candidate] = []
        for version in index.versions():
            wheel = best_wheel(index.files, version, self._ranks, self._python_version)
            if wheel is not None:
                found.append(Candidate(key, version, wheel))
        return found

    def dependencies(self, candidate: Candidate) -> list[Requirement]:
        """Return the applicable requirements of a candidate (cached)."""
        key = (candidate.name, str(candidate.version))
        if key not in self._deps:
            if candidate.file is None:
                raise RegistryError(f"{candidate} has no file to read metadata from")
            meta = fetch_metadata(candidate.file, self._timeout)
            self._deps[key] = meta.applicable()
        return self._deps[key]
