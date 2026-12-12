"""Public entry point of the dependency resolver."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from packaging.requirements import Requirement
from packaging.version import Version
from resolvelib import BaseReporter, ResolutionImpossible, ResolutionTooDeep, Resolver

from nexpip.resolver.model import Candidate, CandidateSource
from nexpip.resolver.provider import NexProvider


class ResolutionFailed(Exception):
    """Raised when no consistent set of releases exists."""


def _describe(exc: ResolutionImpossible) -> str:
    parts = []
    for info in exc.causes:
        who = "requested directly" if info.parent is None else f"required by {info.parent}"
        parts.append(f"{info.requirement} ({who})")
    return "cannot satisfy: " + "; ".join(parts)


def resolve(
    requirements: Sequence[Requirement],
    source: CandidateSource,
    allow_prereleases: bool = False,
    max_rounds: int = 200,
    preferred: Mapping[str, Version] | None = None,
) -> dict[str, Candidate]:
    """Resolve requirements into one release per project (keyed by name)."""
    provider = NexProvider(source, allow_prereleases, preferred)
    resolver = Resolver(provider, BaseReporter())
    try:
        result = resolver.resolve(list(requirements), max_rounds=max_rounds)
    except ResolutionImpossible as exc:
        raise ResolutionFailed(_describe(exc)) from exc
    except ResolutionTooDeep as exc:
        raise ResolutionFailed("dependency resolution is too complex") from exc
    return dict(result.mapping)
