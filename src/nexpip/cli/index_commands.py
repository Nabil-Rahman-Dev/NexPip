"""Subcommands that query a package index."""

from __future__ import annotations

import argparse
import sys

from nexpip.config.settings import ConfigError, load_config
from nexpip.registry.simple import SDIST, WHEEL, RegistryError, fetch_project

SHOW_LAST = 10


def cmd_versions(args: argparse.Namespace) -> int:
    """List versions of a package available from the configured index."""
    try:
        config = load_config()
        index = fetch_project(
            args.package,
            config["registry"]["pypi_url"],
            timeout=float(config["network"]["timeout"]),
        )
    except (ConfigError, RegistryError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    versions = index.versions()
    wheels = sum(1 for f in index.files if f.kind == WHEEL)
    sdists = sum(1 for f in index.files if f.kind == SDIST)
    shown = ", ".join(str(v) for v in versions[-SHOW_LAST:]) or "-"
    prefix = "... " if len(versions) > SHOW_LAST else ""
    print(f"Package : {index.name}")
    print(f"Latest  : {index.latest() or '-'}")
    print(f"Versions: {prefix}{shown} ({len(versions)} total)")
    print(f"Files   : {wheels} wheels, {sdists} source distributions")
    return 0
