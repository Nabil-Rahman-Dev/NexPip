"""Package inventory subcommands."""

from __future__ import annotations

import argparse
import sys

from nexpip.environment.details import get_details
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


def cmd_show(args: argparse.Namespace) -> int:
    """Show details of an installed package."""
    details = get_details(args.package)
    if details is None:
        print(f"error: package '{args.package}' is not installed", file=sys.stderr)
        return 1
    rows = [
        ("Name", details.name),
        ("Version", details.version),
        ("Summary", details.summary),
        ("Home-page", details.home_page),
        ("Author", details.author),
        ("License", details.license),
        ("Requires-Python", details.requires_python),
        ("Location", details.location),
        ("Requires", ", ".join(details.requires)),
        ("Required-by", ", ".join(details.required_by)),
    ]
    for label, value in rows:
        print(f"{label}: {value or '-'}")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    """Verify installed packages have compatible dependencies."""
    from nexpip.environment.check import find_problems

    problems = find_problems()
    if not problems:
        print("No broken requirements found.")
        return 0
    for problem in problems:
        print(problem.describe())
    print()
    print(f"{len(problems)} problem(s) found.")
    return 1
