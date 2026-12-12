"""Download artifacts with mandatory SHA-256 verification."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from urllib import error, request

from nexpip import __version__
from nexpip.cache.store import artifact_path
from nexpip.registry.simple import DistributionFile, RegistryError, _check_url

MAX_DOWNLOAD_BYTES = 1024 * 1024 * 1024
CHUNK = 64 * 1024


class HashMismatchError(RegistryError):
    """Raised when a downloaded file does not match its published hash."""


def sha256_file(path: Path) -> str:
    """Return the hex SHA-256 digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _stream_to(url: str, tmp: Path, timeout: float, max_bytes: int) -> str:
    """Stream ``url`` into ``tmp`` and return the SHA-256 of what was written."""
    req = request.Request(url, headers={"User-Agent": f"nexpip/{__version__}"})
    digest = hashlib.sha256()
    size = 0
    try:
        with request.urlopen(req, timeout=timeout) as resp, tmp.open("wb") as out:  # noqa: S310
            _check_url(resp.geturl())
            while True:
                chunk = resp.read(CHUNK)
                if not chunk:
                    break
                size += len(chunk)
                if size > max_bytes:
                    raise RegistryError("download exceeds the size limit")
                digest.update(chunk)
                out.write(chunk)
    except error.HTTPError as exc:
        raise RegistryError(f"HTTP {exc.code} from {url}") from exc
    except error.URLError as exc:
        raise RegistryError(f"cannot reach {url}: {exc.reason}") from exc
    except OSError as exc:
        raise RegistryError(f"download failed for {url}: {exc}") from exc
    return digest.hexdigest()


def download_file(
    item: DistributionFile,
    timeout: float = 15.0,
    max_bytes: int = MAX_DOWNLOAD_BYTES,
) -> Path:
    """Return the cached, hash-verified file for ``item``, downloading if needed."""
    if not item.sha256:
        raise RegistryError(f"{item.filename} has no SHA-256 hash; refusing to download")
    expected = item.sha256.lower()
    try:
        target = artifact_path(expected, item.filename)
    except ValueError as exc:
        raise RegistryError(str(exc)) from exc

    if target.is_file():
        if sha256_file(target) == expected:
            return target
        target.unlink()

    _check_url(item.url)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + ".part")
    try:
        actual = _stream_to(item.url, tmp, timeout, max_bytes)
        if actual != expected:
            raise HashMismatchError(
                f"hash mismatch for {item.filename}: expected {expected}, got {actual}"
            )
        os.replace(tmp, target)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return target
