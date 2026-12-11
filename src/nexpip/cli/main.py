"""NexPip command-line entry point."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from nexpip import __version__
from nexpip.cli.commands import cmd_config, cmd_doctor
from nexpip.utils.banner import print_banner

COMMANDS = {
    "config": cmd_config,
    "doctor": cmd_doctor,
}


def build_parser() -> argparse.ArgumentParser:
    """Create the top-level argument parser."""
    parser = argparse.ArgumentParser(
        prog="nexpip",
        description="NexPip - Python Package Management Ecosystem",
    )
    parser.add_argument(
        "--version", action="version", version=f"nexpip {__version__}"
    )
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")
    sub.add_parser("config", help="show the effective configuration")
    sub.add_parser("doctor", help="check that your environment is healthy")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return an exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        print_banner()
        parser.print_help()
        return 0
    return COMMANDS[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
