"""Extra files NexPip writes into a package's .dist-info directory."""

from __future__ import annotations


def metadata_files(requested: bool | None) -> dict[str, bytes]:
    """Return the extra .dist-info files for an installation.

    ``requested`` is True when the user asked for the package by name, False
    when it was installed only as a dependency, and None when unknown (no
    marker is written, so the package is never removed automatically).
    """
    files = {"INSTALLER": b"nexpip\n"}
    if requested is True:
        files["REQUESTED"] = b""
        files["NEXPIP_REASON"] = b"requested\n"
    elif requested is False:
        files["NEXPIP_REASON"] = b"dependency\n"
    return files
