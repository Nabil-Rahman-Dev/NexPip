"""Fail unless the git tag (GITHUB_REF_NAME) matches the package version."""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path


def package_version(root: Path) -> str:
    """Read __version__ from the package without importing it."""
    text = (root / "src" / "nexpip" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'^__version__ = "([^"]+)"', text, re.MULTILINE)
    if not match:
        raise SystemExit("error: __version__ not found in src/nexpip/__init__.py")
    return match.group(1)


def main() -> int:
    """Compare the tag with the version; return a process exit code."""
    version = package_version(Path(__file__).resolve().parent.parent)
    tag = os.environ.get("GITHUB_REF_NAME", "")
    if tag != f"v{version}":
        print(f"error: tag {tag!r} does not match package version v{version}")
        return 1
    print(f"ok: tag {tag} matches version {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
