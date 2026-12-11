"""Package inventory subcommands."""

from __future__ import annotations

import argparse

from nexpip.environment.inventory import freeze_lines, list_installed


def cmd_list(args: argparse.Namespace) -> int:
    """Print a table of installed packages."""
    packages = list_installed()
    if not packages:
        print("No packages installed.")
        return 0
    width = max(len("Package"), *(len(p.name) for p in packages))
    print(f"{'Package':<{width}}  Version")
    print(f"{'-' * width}  {'-' * 7}")
    for pkg in packages:
        print(f"{pkg.name:<{width}}  {pkg.version}")
    return 0


def cmd_freeze(args: argparse.Namespace) -> int:
    """Print installed packages as ``name==version`` lines."""
    for line in freeze_lines():
        print(line)
    return 0
