"""Client for the PEP 503 / PEP 691 Simple Repository API."""

from __future__ import annotations

import json
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Any
from urllib import error, request
from urllib.parse import unquote, urldefrag, urljoin, urlparse

from packaging.utils import parse_sdist_filename, parse_wheel_filename
from packaging.version import Version

from nexpip import __version__
from nexpip.environment.inventory import normalize_name

ACCEPT = (
    "application/vnd.pypi.simple.v1+json, "
    "application/vnd.pypi.simple.v1+html;q=0.2, "
    "text/html;q=0.01"
)
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
MAX_RESPONSE_BYTES = 50 * 1024 * 1024

WHEEL = "wheel"
SDIST = "sdist"
OTHER = "other"


class RegistryError(Exception):
    """Raised when a registry cannot be queried or returns invalid data."""


class ProjectNotFoundError(RegistryError):
    """Raised when the registry has no such project."""


@dataclass(frozen=True)
class DistributionFile:
    """One downloadable file of a project."""

    filename: str
    url: str
    kind: str
    version: Version | None
    sha256: str | None
    requires_python: str | None
    yanked: bool
    has_metadata: bool = False
    metadata_sha256: str | None = None


@dataclass(frozen=True)
class ProjectIndex:
    """All files a registry lists for one project."""

    name: str
    files: tuple[DistributionFile, ...]

    def versions(self, include_yanked: bool = False) -> list[Version]:
        """Return known versions in ascending order."""
        found = {
            f.version
            for f in self.files
            if f.version is not None and (include_yanked or not f.yanked)
        }
        return sorted(found)

    def latest(self) -> Version | None:
        """Return the newest version, preferring final releases."""
        versions = self.versions()
        stable = [v for v in versions if not v.is_prerelease]
        pool = stable or versions
        return pool[-1] if pool else None


def _classify(filename: str) -> tuple[str, Version | None]:
    """Return the file kind and version parsed from a filename."""
    try:
        if filename.endswith(".whl"):
            _, version, _, _ = parse_wheel_filename(filename)
            return WHEEL, version
        _, version = parse_sdist_filename(filename)
        return SDIST, version
    except ValueError:
        return OTHER, None


def _metadata_info(value: object) -> tuple[bool, str | None]:
    """Interpret a core-metadata marker from an index page."""
    if value is None or value is False:
        return False, None
    if isinstance(value, dict):
        sha = value.get("sha256")
        return True, sha if isinstance(sha, str) else None
    if isinstance(value, str):
        if value.lower() == "false":
            return False, None
        if value.startswith("sha256="):
            return True, value[len("sha256="):]
    return True, None


def _html_metadata(attrs: dict[str, str | None]) -> object:
    """Return the core-metadata marker of an HTML link, if any."""
    for key in ("data-core-metadata", "data-dist-info-metadata"):
        if key in attrs:
            return attrs[key] or "true"
    return None


def _make_file(
    filename: str,
    url: str,
    sha256: str | None,
    requires_python: str | None,
    yanked: bool,
    metadata: object = None,
) -> DistributionFile:
    kind, version = _classify(filename)
    has_meta, meta_sha = _metadata_info(metadata)
    return DistributionFile(
        filename=filename,
        url=url,
        kind=kind,
        version=version,
        sha256=sha256,
        requires_python=requires_python or None,
        yanked=yanked,
        has_metadata=has_meta,
        metadata_sha256=meta_sha,
    )


def parse_json(data: dict[str, Any], base_url: str) -> ProjectIndex:
    """Parse a PEP 691 JSON project page."""
    name = data.get("name")
    raw_files = data.get("files")
    if not isinstance(name, str) or not isinstance(raw_files, list):
        raise RegistryError("invalid JSON project page")
    files: list[DistributionFile] = []
    for item in raw_files:
        if not isinstance(item, dict):
            continue
        filename, url = item.get("filename"), item.get("url")
        if not isinstance(filename, str) or not isinstance(url, str):
            continue
        hashes = item.get("hashes")
        sha256 = hashes.get("sha256") if isinstance(hashes, dict) else None
        yanked = item.get("yanked", False) not in (False, None)
        files.append(
            _make_file(
                filename,
                urljoin(base_url, url),
                sha256 if isinstance(sha256, str) else None,
                item.get("requires-python"),
                yanked,
                item.get("core-metadata", item.get("dist-info-metadata")),
            )
        )
    return ProjectIndex(name, tuple(files))


class _LinkParser(HTMLParser):
    """Collect <a> tags (attributes and text) from a PEP 503 page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[dict[str, str | None], str]] = []
        self._current: dict[str, str | None] | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "a":
            self._current = dict(attrs)
            self._text = []

    def handle_data(self, data: str) -> None:
        if self._current is not None:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._current is not None:
            self.links.append((self._current, "".join(self._text).strip()))
            self._current = None


def parse_html(text: str, base_url: str, name: str) -> ProjectIndex:
    """Parse a PEP 503 HTML project page."""
    parser = _LinkParser()
    parser.feed(text)
    parser.close()
    files: list[DistributionFile] = []
    for attrs, label in parser.links:
        href = attrs.get("href")
        if not href:
            continue
        url, fragment = urldefrag(urljoin(base_url, href))
        filename = label or unquote(urlparse(url).path.rsplit("/", 1)[-1])
        sha256 = fragment[len("sha256="):] if fragment.startswith("sha256=") else None
        files.append(
            _make_file(
                filename,
                url,
                sha256,
                attrs.get("data-requires-python"),
                "data-yanked" in attrs,
                _html_metadata(attrs),
            )
        )
    return ProjectIndex(name, tuple(files))


def project_url(index_url: str, name: str) -> str:
    """Return the project page URL for ``name`` under ``index_url``."""
    return index_url.rstrip("/") + "/" + normalize_name(name) + "/"


def _check_url(url: str) -> None:
    """Allow only https URLs (plain http only for local hosts)."""
    parts = urlparse(url)
    if parts.scheme == "https":
        return
    if parts.scheme == "http" and parts.hostname in LOCAL_HOSTS:
        return
    raise RegistryError(f"refusing insecure or unsupported URL: {url}")


def _download(url: str, name: str, timeout: float) -> tuple[str, str, str]:
    """Return (final_url, content_type, text) of the project page."""
    req = request.Request(
        url,
        headers={"Accept": ACCEPT, "User-Agent": f"nexpip/{__version__}"},
    )
    try:
        with request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            final_url = resp.geturl()
            _check_url(final_url)
            body = resp.read(MAX_RESPONSE_BYTES + 1)
            content_type = resp.headers.get_content_type()
            charset = resp.headers.get_content_charset() or "utf-8"
    except error.HTTPError as exc:
        if exc.code == 404:
            raise ProjectNotFoundError(f"project '{name}' not found at {url}") from exc
        raise RegistryError(f"HTTP {exc.code} from {url}") from exc
    except error.URLError as exc:
        raise RegistryError(f"cannot reach {url}: {exc.reason}") from exc
    except OSError as exc:
        raise RegistryError(f"network error for {url}: {exc}") from exc

    if len(body) > MAX_RESPONSE_BYTES:
        raise RegistryError("response too large")
    try:
        text = body.decode(charset)
    except (UnicodeDecodeError, LookupError) as exc:
        raise RegistryError("cannot decode response") from exc
    return final_url, content_type, text


def fetch_project(name: str, index_url: str, timeout: float = 15.0) -> ProjectIndex:
    """Fetch and parse the project page for ``name`` from a simple index."""
    url = project_url(index_url, name)
    _check_url(url)
    final_url, content_type, text = _download(url, name, timeout)
    if "json" in content_type:
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise RegistryError("invalid JSON from registry") from exc
        if not isinstance(data, dict):
            raise RegistryError("invalid JSON project page")
        return parse_json(data, final_url)
    return parse_html(text, final_url, name)
