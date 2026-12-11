"""NexPip command-line entry point."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from nexpip import __version__


def build_parser() -> argparse.ArgumentParser:
    """Create the top-level argument parser."""
    parser = argparse.ArgumentParser(
        prog="nexpip",
        description="NexPip - Python Package Management Ecosystem",
    )
    parser.add_argument(
        "--version", action="version", version=f"nexpip {__version__}"
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return an exit code."""
    parser = build_parser()
    parser.parse_args(argv)
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
