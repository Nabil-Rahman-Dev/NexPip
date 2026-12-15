"""Client for the OSV vulnerability database (https://osv.dev)."""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any
from urllib import error, request
from urllib.parse import quote

from packaging.version import InvalidVersion, Version

from nexpip import __version__
from nexpip.environment.inventory import normalize_name
from nexpip.registry.simple import RegistryError, _check_url

ECOSYSTEM = "PyPI"
BATCH_SIZE = 100
MAX_PAGES = 10
MAX_DETAIL_FETCHES = 500
MAX_BYTES = 10 * 1024 * 1024


class OsvError(Exception):
    """Raised when the vulnerability database cannot be queried."""


class OsvNotFound(OsvError):
    """Raised when the database has no record for an identifier (HTTP 404)."""


@dataclass(frozen=True)
class Vulnerability:
    """A known vulnerability affecting one package version."""

    id: str
    aliases: tuple[str, ...]
    summary: str
    severity: str
    fixed_in: tuple[str, ...]

    def next_fix(self, installed: str) -> str | None:
        """Return the smallest fixed version newer than ``installed``."""
        try:
            current = Version(installed)
        except InvalidVersion:
            return None
        newer: list[Version] = []
        for text in self.fixed_in:
            try:
                candidate = Version(text)
            except InvalidVersion:
                continue
            if candidate > current:
                newer.append(candidate)
        return str(min(newer)) if newer else None


@dataclass(frozen=True)
class PackageFindings:
    """Vulnerabilities found for one installed package version."""

    name: str
    version: str
    vulns: tuple[Vulnerability, ...]


def _dicts(value: object) -> Iterator[dict[str, Any]]:
    if isinstance(value, list):
        for item in value:
            if isinstance(item, dict):
                yield item


def _strings(value: object) -> tuple[str, ...]:
    if not isinstance(value, list):
        return ()
    return tuple(item for item in value if isinstance(item, str))


def _order(text: str) -> tuple[int, Version | str]:
    """Sort key: real versions first (by value), anything else after."""
    try:
        return (0, Version(text))
    except InvalidVersion:
        return (1, text)


def _fixed_versions(record: Mapping[str, Any], name: str) -> tuple[str, ...]:
    wanted = normalize_name(name)
    found: set[str] = set()
    for affected in _dicts(record.get("affected")):
        package = affected.get("package")
        title = package.get("name") if isinstance(package, dict) else None
        if not isinstance(title, str) or normalize_name(title) != wanted:
            continue
        for rng in _dicts(affected.get("ranges")):
            for event in _dicts(rng.get("events")):
                fixed = event.get("fixed")
                if isinstance(fixed, str):
                    found.add(fixed)

    return tuple(sorted(found, key=_order))


def _summary(record: Mapping[str, Any]) -> str:
    summary = record.get("summary")
    if isinstance(summary, str) and summary.strip():
        return summary.strip()
    details = record.get("details")
    if isinstance(details, str) and details.strip():
        return details.strip().splitlines()[0][:200]
    return "(no description)"


def _severity(record: Mapping[str, Any]) -> str:
    extra = record.get("database_specific")
    value = extra.get("severity") if isinstance(extra, dict) else None
    return value.upper() if isinstance(value, str) else ""


def parse_vulnerability(
    vuln_id: str, record: Mapping[str, Any] | None, name: str
) -> Vulnerability | None:
    """Build a Vulnerability from an OSV record (None when it was withdrawn)."""
    if record is None:
        return Vulnerability(vuln_id, (), "(details unavailable)", "", ())
    if record.get("withdrawn"):
        return None
    return Vulnerability(
        id=vuln_id,
        aliases=_strings(record.get("aliases")),
        summary=_summary(record),
        severity=_severity(record),
        fixed_in=_fixed_versions(record, name),
    )


def merge_duplicates(vulns: Sequence[Vulnerability]) -> list[Vulnerability]:
    """Merge records that describe the same issue under different identifiers.

    OSV lists one problem separately as GHSA-..., PYSEC-... and so on, each
    naming the others as aliases. Records sharing any identifier are merged;
    the GHSA record (or the one with a severity) is kept as the main entry.
    """
    parent: dict[str, str] = {}

    def find(item: str) -> str:
        while parent.setdefault(item, item) != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    for vuln in vulns:
        for other in vuln.aliases:
            parent[find(vuln.id)] = find(other)
    groups: dict[str, list[Vulnerability]] = {}
    for vuln in vulns:
        groups.setdefault(find(vuln.id), []).append(vuln)

    merged: list[Vulnerability] = []
    for members in groups.values():
        members = sorted(members, key=lambda v: v.id)
        primary = (
            next((v for v in members if v.id.startswith("GHSA-")), None)
            or next((v for v in members if v.severity), None)
            or members[0]
        )
        names = {i for v in members for i in (v.id, *v.aliases)} - {primary.id}
        summary = primary.summary
        if summary.startswith("("):  # a placeholder such as "(no description)"
            summary = next(
                (v.summary for v in members if not v.summary.startswith("(")), summary
            )
        fixed: dict[Version | str, str] = {}
        for vuln in members:
            for version in vuln.fixed_in:
                fixed.setdefault(_order(version)[1], version)
        merged.append(
            Vulnerability(
                id=primary.id,
                aliases=tuple(sorted(names)),
                summary=summary,
                severity=primary.severity or next((v.severity for v in members if v.severity), ""),
                fixed_in=tuple(sorted(fixed.values(), key=_order)),
            )
        )
    return sorted(merged, key=lambda v: v.id)


class OsvClient:
    """Minimal OSV API client (querybatch, query and vulns endpoints)."""

    def __init__(self, base_url: str, timeout: float = 15.0) -> None:
        self._base = base_url.rstrip("/")
        self._timeout = timeout

    def _call(self, path: str, payload: Mapping[str, Any] | None = None) -> dict[str, Any]:
        url = self._base + path
        try:
            _check_url(url)
        except RegistryError as exc:
            raise OsvError(str(exc)) from exc
        data = None if payload is None else json.dumps(payload).encode()
        headers = {"User-Agent": f"nexpip/{__version__}", "Accept": "application/json"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = request.Request(url, data=data, headers=headers)
        try:
            with request.urlopen(req, timeout=self._timeout) as resp:  # noqa: S310
                _check_url(resp.geturl())
                body = resp.read(MAX_BYTES + 1)
        except error.HTTPError as exc:
            if exc.code == 404:
                raise OsvNotFound(f"not found: {url}") from exc
            raise OsvError(f"HTTP {exc.code} from {url}") from exc
        except error.URLError as exc:
            raise OsvError(f"cannot reach {url}: {exc.reason}") from exc
        except RegistryError as exc:
            raise OsvError(str(exc)) from exc
        except OSError as exc:
            raise OsvError(f"network error for {url}: {exc}") from exc
        if len(body) > MAX_BYTES:
            raise OsvError("response too large")
        try:
            parsed = json.loads(body)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise OsvError(f"invalid JSON from {url}") from exc
        if not isinstance(parsed, dict):
            raise OsvError(f"unexpected response from {url}")
        return parsed

    @staticmethod
    def _query(name: str, version: str) -> dict[str, Any]:
        return {"package": {"name": name, "ecosystem": ECOSYSTEM}, "version": version}

    def _ids(self, name: str, version: str, item: Mapping[str, Any]) -> list[str]:
        ids = [v["id"] for v in _dicts(item.get("vulns")) if isinstance(v.get("id"), str)]
        token = item.get("next_page_token")
        pages = 1
        while isinstance(token, str) and token and pages < MAX_PAGES:
            page = self._call("/v1/query", {**self._query(name, version), "page_token": token})
            ids += [v["id"] for v in _dicts(page.get("vulns")) if isinstance(v.get("id"), str)]
            token = page.get("next_page_token")
            pages += 1
        return ids

    def _details(self, ids: Sequence[str]) -> dict[str, dict[str, Any] | None]:
        records: dict[str, dict[str, Any] | None] = {}
        for number, vuln_id in enumerate(ids):
            if number >= MAX_DETAIL_FETCHES:
                records[vuln_id] = None
                continue
            try:
                records[vuln_id] = self._call(f"/v1/vulns/{quote(vuln_id, safe='')}")
            except OsvNotFound:
                records[vuln_id] = None
        return records

    def query(self, packages: Sequence[tuple[str, str]]) -> list[PackageFindings]:
        """Return findings for every (name, version), in the given order."""
        found: list[list[str]] = []
        for start in range(0, len(packages), BATCH_SIZE):
            chunk = packages[start:start + BATCH_SIZE]
            data = self._call(
                "/v1/querybatch", {"queries": [self._query(n, v) for n, v in chunk]}
            )
            results = data.get("results")
            if not isinstance(results, list) or len(results) != len(chunk):
                raise OsvError("unexpected response to the batch query")
            for (name, version), item in zip(chunk, results):
                found.append(self._ids(name, version, item if isinstance(item, dict) else {}))
        records = self._details(sorted({i for ids in found for i in ids}))
        findings: list[PackageFindings] = []
        for (name, version), ids in zip(packages, found):
            vulns = [
                v
                for vuln_id in sorted(set(ids))
                if (v := parse_vulnerability(vuln_id, records.get(vuln_id), name)) is not None
            ]
            findings.append(PackageFindings(name, version, tuple(merge_duplicates(vulns))))
        return findings
