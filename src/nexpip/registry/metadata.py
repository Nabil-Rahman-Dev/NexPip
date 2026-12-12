"""Fetch and parse wheel core metadata (PEP 658 / PEP 566)."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from email.parser import Parser
from typing import Any
from urllib import error, request

from packaging.requirements import InvalidRequirement, Requirement

from nexpip import __version__
from nexpip.registry.simple import DistributionFile, RegistryError, _check_url

MAX_METADATA_BYTES = 10 * 1024 * 1024


@dataclass(frozen=True)
class CoreMetadata:
    """The parts of a package's core metadata that NexPip needs."""

    name: str
    version: str
    requires_python: str | None
    requires: tuple[Requirement, ...]

    def applicable(self, environment: dict[str, Any] | None = None) -> list[Requirement]:
        """Return requirements whose markers hold (extras are not selected)."""
        env = {"extra": ""} | (environment or {})
        return [
            req
            for req in self.requires
            if req.marker is None or req.marker.evaluate(env)
        ]


def parse_core_metadata(text: str) -> CoreMetadata:
    """Parse a core-metadata document; invalid Requires-Dist lines are skipped."""
    msg = Parser().parsestr(text)
    name, version = msg.get("Name"), msg.get("Version")
    if not name or not version:
        raise RegistryError("invalid core metadata: missing Name or Version")
    requires: list[Requirement] = []
    for raw in msg.get_all("Requires-Dist") or []:
        try:
            requires.append(Requirement(raw))
        except InvalidRequirement:
            continue
    return CoreMetadata(name, version, msg.get("Requires-Python"), tuple(requires))


def fetch_metadata(item: DistributionFile, timeout: float = 15.0) -> CoreMetadata:
    """Download ``<file>.metadata`` and verify its hash when the index gave one."""
    if not item.has_metadata:
        raise RegistryError(f"{item.filename} has no separate metadata file")
    url = item.url + ".metadata"
    _check_url(url)
    req = request.Request(url, headers={"User-Agent": f"nexpip/{__version__}"})
    try:
        with request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            _check_url(resp.geturl())
            body = resp.read(MAX_METADATA_BYTES + 1)
    except error.HTTPError as exc:
        raise RegistryError(f"HTTP {exc.code} from {url}") from exc
    except error.URLError as exc:
        raise RegistryError(f"cannot reach {url}: {exc.reason}") from exc
    except OSError as exc:
        raise RegistryError(f"network error for {url}: {exc}") from exc
    if len(body) > MAX_METADATA_BYTES:
        raise RegistryError("metadata too large")
    if item.metadata_sha256:
        if hashlib.sha256(body).hexdigest() != item.metadata_sha256:
            raise RegistryError(f"metadata hash mismatch for {item.filename}")
    try:
        text = body.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise RegistryError("cannot decode metadata") from exc
    return parse_core_metadata(text)
