"""NexPip command-line entry point."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from nexpip import __version__
from nexpip.cli.commands import cmd_config, cmd_doctor
from nexpip.cli.index_commands import cmd_versions
from nexpip.cli.requires_command import cmd_requires
from nexpip.cli.resolve_command import cmd_resolve
from nexpip.cli.download_command import cmd_download
from nexpip.cli.pkg_commands import cmd_check, cmd_freeze, cmd_list, cmd_show
from nexpip.utils.banner import print_banner

COMMANDS = {
    "config": cmd_config,
    "doctor": cmd_doctor,
    "list": cmd_list,
    "ls": cmd_list,
    "freeze": cmd_freeze,
    "versions": cmd_versions,
    "requires": cmd_requires,
    "resolve": cmd_resolve,
    "download": cmd_download,
    "check": cmd_check,
    "show": cmd_show,
    "info": cmd_show,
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
    sub.add_parser("list", aliases=["ls"], help="list installed packages")
    sub.add_parser("freeze", help="output installed packages as name==version")
    versions = sub.add_parser("versions", help="list versions available on the index")
    versions.add_argument("package", help="package name")
    requires = sub.add_parser(
        "requires", help="show dependencies of the best compatible release"
    )
    requires.add_argument("package", help="package name")
    requires.add_argument("--version", help="exact version to inspect")
    requires.add_argument(
        "--pre", action="store_true", help="allow pre-release versions"
    )
    resolve_p = sub.add_parser(
        "resolve", help="resolve requirements into exact versions"
    )
    resolve_p.add_argument(
        "requirements", nargs="+", help="requirement specifiers"
    )
    resolve_p.add_argument(
        "--pre", action="store_true", help="allow pre-release versions"
    )
    sub.add_parser("check", help="verify installed packages have compatible dependencies")
    show = sub.add_parser("show", aliases=["info"], help="show details of an installed package")
    show.add_argument("package", help="package name")
    download = sub.add_parser(
        "download", help="download verified wheels into the cache"
    )
    download.add_argument(
        "requirements", nargs="+", help="requirement specifiers"
    )
    download.add_argument(
        "--pre", action="store_true", help="allow pre-release versions"
    )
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
