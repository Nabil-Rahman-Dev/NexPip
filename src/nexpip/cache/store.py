"""On-disk artifact cache, addressed by SHA-256."""

from __future__ import annotations

import re
from pathlib import Path

from nexpip.config.settings import cache_dir

_SHA256 = re.compile(r"^[0-9a-f]{64}$")


def artifacts_dir() -> Path:
    """Return the directory that holds cached artifacts."""
    return cache_dir() / "artifacts"


def artifact_path(sha256: str, filename: str) -> Path:
    """Return the cache path of an artifact; reject unsafe input."""
    digest = sha256.lower()
    if not _SHA256.match(digest):
        raise ValueError("invalid SHA-256 digest")
    unsafe = (
        not filename
        or filename in (".", "..")
        or filename.startswith(".")
        or any(ch in filename for ch in "/\\\0")
    )
    if unsafe:
        raise ValueError(f"unsafe filename: {filename!r}")
    return artifacts_dir() / digest[:2] / digest / filename
