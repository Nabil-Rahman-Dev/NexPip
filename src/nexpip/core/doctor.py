"""Environment health checks for ``nexpip doctor``."""

from __future__ import annotations

import os
import platform
import sys
from dataclasses import dataclass
from pathlib import Path

from nexpip.config.settings import ConfigError, cache_dir, load_config

OK = "ok"
WARN = "warn"
FAIL = "fail"


@dataclass(frozen=True)
class Check:
    """Result of a single health check."""

    name: str
    status: str
    detail: str


def _writable_target(path: Path) -> bool:
    """Check whether ``path`` (or its nearest existing parent) is writable."""
    probe = path
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    return os.access(probe, os.W_OK)


def run_checks() -> list[Check]:
    """Run all environment checks without modifying anything."""
    checks: list[Check] = []

    version = platform.python_version()
    checks.append(
        Check("Python version", OK if sys.version_info >= (3, 11) else FAIL,
              f"{version} (requires >= 3.11)")
    )

    in_venv = sys.prefix != sys.base_prefix
    checks.append(
        Check("Virtual environment", OK if in_venv else WARN,
              sys.prefix if in_venv else "not active (recommended)")
    )

    checks.append(Check("Platform", OK, f"{platform.system()} {platform.machine()}"))

    try:
        load_config()
        checks.append(Check("Configuration", OK, "loaded successfully"))
    except ConfigError as exc:
        checks.append(Check("Configuration", FAIL, str(exc)))

    cache = cache_dir()
    checks.append(
        Check("Cache directory", OK if _writable_target(cache) else FAIL, str(cache))
    )
    return checks
