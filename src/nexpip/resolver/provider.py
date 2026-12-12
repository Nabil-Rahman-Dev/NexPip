"""resolvelib provider that picks the newest compatible releases."""

from __future__ import annotations

from typing import Any

from packaging.requirements import Requirement
from resolvelib import AbstractProvider

from nexpip.environment.inventory import normalize_name
from nexpip.resolver.model import Candidate, CandidateSource


class NexProvider(AbstractProvider):
    """Resolution policy: newest version first, stable before pre-release."""

    def __init__(self, source: CandidateSource, allow_prereleases: bool = False):
        self._source = source
        self._allow_pre = allow_prereleases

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
        return sorted(found, key=lambda c: c.version, reverse=True)

    def is_satisfied_by(self, requirement: Requirement, candidate: Candidate) -> bool:
        return requirement.specifier.contains(candidate.version, prereleases=True)

    def get_dependencies(self, candidate: Candidate) -> list[Requirement]:
        return self._source.dependencies(candidate)
