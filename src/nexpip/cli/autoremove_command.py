"""The ``autoremove`` subcommand."""

from __future__ import annotations

import argparse
import sys

from nexpip.cli.prompt import confirm
from nexpip.environment.orphans import find_orphans
from nexpip.environment.uninstall import UninstallError, uninstall_distribution


def _fail(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 1


def cmd_autoremove(args: argparse.Namespace) -> int:
    """Remove dependencies that were installed by NexPip and are now unused."""
    if not args.system and sys.prefix == sys.base_prefix:
        return _fail(
            "refusing to change packages outside a virtual environment "
            "(activate one, or pass --system to override)"
        )
    orphans = find_orphans()
    if not orphans:
        print("Nothing to remove.")
        return 0
    listing = ", ".join(f"{d.metadata.get('Name')}-{d.version}" for d in orphans)
    print(f"Unused dependencies: {listing}")
    if args.dry_run:
        print("Dry run: nothing was removed.")
        return 0
    if not args.yes and not confirm(f"Remove {len(orphans)} package(s)?"):
        print("Aborted.")
        return 1
    status = 0
    for dist in orphans:
        try:
            result = uninstall_distribution(dist)
        except UninstallError as exc:
            status = _fail(str(exc))
            continue
        print(f"Removed {result.name}-{result.version} ({len(result.removed)} files)")
        for note in result.skipped:
            print(f"  skipped {note}")
    return status
