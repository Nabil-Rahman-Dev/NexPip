"""The ``requires`` subcommand."""

from __future__ import annotations

import argparse
import sys

from packaging.version import InvalidVersion, Version

from nexpip.config.settings import ConfigError, load_config
from nexpip.registry.metadata import fetch_metadata
from nexpip.registry.simple import RegistryError, fetch_project
from nexpip.resolver.candidates import best_wheel, pick_version


def _fail(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 1


def cmd_requires(args: argparse.Namespace) -> int:
    """Show the dependencies of the best compatible release of a package."""
    try:
        config = load_config()
        timeout = float(config["network"]["timeout"])
        index = fetch_project(
            args.package, config["registry"]["pypi_url"], timeout=timeout
        )
        if args.version:
            try:
                wanted = Version(args.version)
            except InvalidVersion:
                return _fail(f"invalid version '{args.version}'")
            found = best_wheel(index.files, wanted)
            picked = (wanted, found) if found else None
        else:
            picked = pick_version(index, allow_prereleases=args.pre)
        if picked is None:
            return _fail(f"no compatible wheel found for '{args.package}'")
        version, wheel = picked
        meta = fetch_metadata(wheel, timeout=timeout)
    except (ConfigError, RegistryError) as exc:
        return _fail(str(exc))

    requirements = sorted(meta.applicable(), key=lambda r: r.name.lower())
    print(f"Package        : {index.name}")
    print(f"Version        : {version}")
    print(f"Wheel          : {wheel.filename}")
    print(f"Requires-Python: {meta.requires_python or '-'}")
    print(f"Requires ({len(requirements)}):")
    for req in requirements:
        print(f"  {req}")
    return 0
