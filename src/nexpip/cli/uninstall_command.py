"""The ``uninstall`` subcommand."""

from __future__ import annotations

import argparse
import sys

from nexpip.cli.prompt import confirm
from nexpip.environment.details import get_details
from nexpip.environment.inventory import normalize_name
from nexpip.environment.orphans import find_orphans
from nexpip.environment.uninstall import (
    PROTECTED,
    UninstallError,
    find_distribution,
    uninstall_distribution,
)


def _fail(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 1


def cmd_uninstall(args: argparse.Namespace) -> int:
    """Remove installed packages after checking and confirming."""
    if not args.system and sys.prefix == sys.base_prefix:
        return _fail(
            "refusing to uninstall outside a virtual environment "
            "(activate one, or pass --system to override)"
        )
    dists = {}
    try:
        for name in args.packages:
            dist = find_distribution(name)
            real = dist.metadata.get("Name") or name
            key = normalize_name(real)
            if key in PROTECTED:
                return _fail(f"{real} cannot uninstall itself while it is running")
            dists.setdefault(key, dist)
    except UninstallError as exc:
        return _fail(str(exc))

    for key, dist in dists.items():
        details = get_details(key)
        if details is None:
            continue
        others = [n for n in details.required_by if normalize_name(n) not in dists]
        if others:
            print(f"warning: {details.name} is required by: {', '.join(others)}")

    listing = ", ".join(f"{d.metadata.get('Name')}-{d.version}" for d in dists.values())
    if not args.yes and not confirm(f"Uninstall {listing}?"):
        print("Aborted.")
        return 1

    status = 0
    for dist in dists.values():
        try:
            result = uninstall_distribution(dist)
        except UninstallError as exc:
            status = _fail(str(exc))
            continue
        print(f"Successfully uninstalled {result.name}-{result.version} "
              f"({len(result.removed)} files)")
        for note in result.skipped:
            print(f"  skipped {note}")
    orphans = find_orphans()
    if orphans:
        names = ", ".join(d.metadata.get("Name") or "?" for d in orphans)
        print(f"\nNo longer needed: {names}")
        print("Run 'nexpip autoremove' to remove them.")
    return status
