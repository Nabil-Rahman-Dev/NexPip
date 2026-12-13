"""File hashing helpers."""

from __future__ import annotations

import hashlib
import hmac
from pathlib import Path

# Weak algorithms (md5, sha1) are deliberately not offered.
ALGORITHMS = ("sha256", "sha384", "sha512")
CHUNK = 64 * 1024


def file_hexdigest(path: Path | str, algorithm: str = "sha256") -> str:
    """Return the hex digest of a file."""
    if algorithm not in ALGORITHMS:
        raise ValueError(f"unsupported algorithm: {algorithm}")
    digest = hashlib.new(algorithm)
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def digests_match(actual: str, expected: str) -> bool:
    """Compare two hex digests in constant time, ignoring case and a prefix."""
    cleaned = expected.strip().lower()
    if "=" in cleaned:  # accept "sha256=<hex>" as used in index pages
        cleaned = cleaned.split("=", 1)[1]
    return hmac.compare_digest(actual.lower().encode(), cleaned.encode())
