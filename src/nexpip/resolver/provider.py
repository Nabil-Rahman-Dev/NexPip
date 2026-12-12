"""resolvelib provider that picks the newest compatible releases."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from packaging.requirements import Requirement
from packaging.version import Version
from resolvelib import AbstractProvider

from nexpip.environment.inventory import normalize_name
from nexpip.resolver.model import Candidate, CandidateSource


class NexProvider(AbstractProvider):
    """Resolution policy: newest version first, stable before pre-release.

    ``preferred`` maps project names to versions (typically the ones already
    installed). A preferred version is tried first when it satisfies all
    requirements; otherwise the newest compatible version is used.
    """

    def __init__(
        self,
        source: CandidateSource,
        allow_prereleases: bool = False,
        preferred: Mapping[str, Version] | None = None,
    ):
        self._source = source
        self._allow_pre = allow_prereleases
        self._preferred = {
            normalize_name(name): version for name, version in (preferred or {}).items()
        }

    def identify(self, requirement_or_candidate: Any) -> str:
        return normalize_name(requirement_or_candidate.name)

    def get_preference(
        self, identifier, resolutions, candidates, information, backtrack_causes
    ):
        return identifier

    def find_matches(self, identifier, requirements, incompatibilities):
        reqs = list(requirements[identifier])
        rejected = {c.version for c in incompatibilities[identifier]}
        found = [
            c
            for c in self._source.candidates(identifier)
            if c.version not in rejected
            and all(r.specifier.contains(c.version, prereleases=True) for r in reqs)
        ]
        explicit_pre = any(r.specifier.prereleases for r in reqs)
        if not (self._allow_pre or explicit_pre):
            found = [c for c in found if not c.version.is_prerelease] or found
        ordered = sorted(found, key=lambda c: c.version, reverse=True)
        wanted = self._preferred.get(identifier)
        if wanted is not None:
            ordered.sort(key=lambda c: c.version != wanted)
        return ordered

    def is_satisfied_by(self, requirement: Requirement, candidate: Candidate) -> bool:
        return requirement.specifier.contains(candidate.version, prereleases=True)

    def get_dependencies(self, candidate: Candidate) -> list[Requirement]:
        return self._source.dependencies(candidate)
