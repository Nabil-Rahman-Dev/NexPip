"""NexPip command-line entry point."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from nexpip import __version__
from nexpip.cli.audit_command import cmd_audit
from nexpip.cli.autoremove_command import cmd_autoremove
from nexpip.cli.build_command import cmd_build
from nexpip.cli.cache_command import cmd_cache
from nexpip.cli.commands import cmd_config, cmd_doctor
from nexpip.cli.download_command import cmd_download
from nexpip.cli.export_command import cmd_export
from nexpip.cli.hash_command import cmd_hash
from nexpip.cli.index_commands import cmd_versions
from nexpip.cli.install_command import cmd_install, cmd_update, cmd_upgrade
from nexpip.cli.lock_command import cmd_lock
from nexpip.cli.pkg_commands import cmd_check, cmd_freeze, cmd_list, cmd_show
from nexpip.cli.requires_command import cmd_requires
from nexpip.cli.resolve_command import cmd_resolve
from nexpip.cli.sync_command import cmd_sync
from nexpip.cli.uninstall_command import cmd_uninstall
from nexpip.core.hashing import ALGORITHMS
from nexpip.utils.banner import print_banner

COMMANDS = {
    "config": cmd_config,
    "doctor": cmd_doctor,
    "list": cmd_list,
    "ls": cmd_list,
    "freeze": cmd_freeze,
    "check": cmd_check,
    "show": cmd_show,
    "info": cmd_show,
    "versions": cmd_versions,
    "requires": cmd_requires,
    "resolve": cmd_resolve,
    "download": cmd_download,
    "install": cmd_install,
    "i": cmd_install,
    "uninstall": cmd_uninstall,
    "remove": cmd_uninstall,
    "rm": cmd_uninstall,
    "update": cmd_update,
    "upgrade": cmd_upgrade,
    "cache": cmd_cache,
    "autoremove": cmd_autoremove,
    "hash": cmd_hash,
    "export": cmd_export,
    "lock": cmd_lock,
    "sync": cmd_sync,
    "audit": cmd_audit,
    "build": cmd_build,
}


def _add_pre(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--pre", action="store_true", help="allow pre-release versions")


def _add_change_flags(parser: argparse.ArgumentParser) -> None:
    _add_pre(parser)
    parser.add_argument(
        "--dry-run", action="store_true", help="show what would change, change nothing"
    )
    parser.add_argument(
        "--system",
        action="store_true",
        help="allow changing packages outside a virtual environment",
    )


def build_parser() -> argparse.ArgumentParser:
    """Create the top-level argument parser."""
    parser = argparse.ArgumentParser(
        prog="nexpip",
        description="NexPip - Python Package Management Ecosystem",
    )
    parser.add_argument("--version", action="version", version=f"nexpip {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")

    sub.add_parser("config", help="show the effective configuration")
    sub.add_parser("doctor", help="check that your environment is healthy")
    sub.add_parser("list", aliases=["ls"], help="list installed packages")
    sub.add_parser("freeze", help="output installed packages as name==version")
    sub.add_parser("check", help="verify installed packages have compatible dependencies")
    show = sub.add_parser("show", aliases=["info"], help="show details of an installed package")
    show.add_argument("package", help="package name")

    versions = sub.add_parser("versions", help="list versions available on the index")
    versions.add_argument("package", help="package name")
    requires = sub.add_parser("requires", help="show dependencies of the best compatible release")
    requires.add_argument("package", help="package name")
    requires.add_argument("--version", help="exact version to inspect")
    _add_pre(requires)
    resolve_p = sub.add_parser("resolve", help="resolve requirements into exact versions")
    resolve_p.add_argument("requirements", nargs="+", help="requirement specifiers")
    _add_pre(resolve_p)
    download = sub.add_parser("download", help="download verified wheels into the cache")
    download.add_argument("requirements", nargs="+", help="requirement specifiers")
    _add_pre(download)

    install = sub.add_parser("install", aliases=["i"], help="install packages")
    install.add_argument("requirements", nargs="*", help="requirement specifiers")
    install.add_argument(
        "-r", "--requirement", dest="requirement_files", action="append",
        default=[], metavar="FILE", help="install from a requirements file",
    )
    install.add_argument(
        "-U", "--upgrade", action="store_true",
        help="allow replacing installed packages with other versions",
    )
    _add_change_flags(install)

    uninstall = sub.add_parser(
        "uninstall", aliases=["remove", "rm"], help="uninstall packages"
    )
    uninstall.add_argument("packages", nargs="+", help="package names")
    uninstall.add_argument("-y", "--yes", action="store_true", help="do not ask for confirmation")
    uninstall.add_argument(
        "--system", action="store_true",
        help="allow changing packages outside a virtual environment",
    )

    update = sub.add_parser("update", help="update installed packages to the newest release")
    update.add_argument("packages", nargs="+", help="installed package names")
    _add_change_flags(update)
    upgrade = sub.add_parser("upgrade", help="upgrade all installed packages")
    _add_change_flags(upgrade)

    autoremove = sub.add_parser(
        "autoremove", help="remove dependencies that are no longer needed"
    )
    autoremove.add_argument(
        "--dry-run", action="store_true", help="only list what would be removed"
    )
    autoremove.add_argument(
        "-y", "--yes", action="store_true", help="do not ask for confirmation"
    )
    autoremove.add_argument(
        "--system", action="store_true",
        help="allow changing packages outside a virtual environment",
    )
    hash_p = sub.add_parser("hash", help="print or verify the digest of a file")
    hash_p.add_argument("file", help="file to hash")
    hash_p.add_argument(
        "--algorithm", choices=ALGORITHMS, default="sha256", help="digest algorithm"
    )
    hash_p.add_argument("--check", metavar="DIGEST", help="expected digest to verify")
    export = sub.add_parser(
        "export", help="write installed packages in requirements.txt format"
    )
    export.add_argument("-o", "--output", metavar="FILE", help="write to FILE, not stdout")
    export.add_argument(
        "--top-level", action="store_true",
        help="leave out packages installed only as dependencies",
    )
    export.add_argument(
        "--force", action="store_true", help="overwrite an existing output file"
    )
    lock = sub.add_parser("lock", help="write exact, hash-pinned wheels to a lock file")
    lock.add_argument("requirements", nargs="*", help="requirement specifiers")
    lock.add_argument(
        "-r", "--requirement", dest="requirement_files", action="append",
        default=[], metavar="FILE", help="read requirements from FILE",
    )
    lock.add_argument(
        "-o", "--output", default="nexpip.lock", metavar="FILE",
        help="lock file to write (default: nexpip.lock)",
    )
    lock.add_argument("--force", action="store_true", help="overwrite an existing lock file")
    _add_pre(lock)
    sync = sub.add_parser("sync", help="install exactly what a lock file lists")
    sync.add_argument(
        "-f", "--file", default="nexpip.lock", metavar="FILE",
        help="lock file to read (default: nexpip.lock)",
    )
    sync.add_argument(
        "--dry-run", action="store_true", help="show what would change, change nothing"
    )
    sync.add_argument(
        "--system", action="store_true",
        help="allow changing packages outside a virtual environment",
    )
    audit = sub.add_parser(
        "audit", help="check packages against a database of known vulnerabilities"
    )
    audit.add_argument(
        "--lock", metavar="FILE", help="check the packages of a lock file instead"
    )
    audit.add_argument("--json", action="store_true", help="print machine-readable JSON")
    build = sub.add_parser(
        "build", help="build a wheel (or sdist) from a source archive or project folder"
    )
    build.add_argument("source", help="a .tar.gz/.zip source archive or a project directory")
    build.add_argument(
        "-o", "--output", default="dist", metavar="DIR", help="output directory (default: dist)"
    )
    build.add_argument(
        "--sdist", action="store_true", help="build a source distribution (directories only)"
    )
    build.add_argument("-y", "--yes", action="store_true", help="do not ask for confirmation")
    cache = sub.add_parser("cache", help="inspect or clean the cache")
    actions = cache.add_subparsers(dest="cache_command", metavar="ACTION", required=True)
    actions.add_parser("info", help="show cache location and size")
    for action, text in (("clear", "delete downloaded packages"),
                         ("purge", "delete everything NexPip caches")):
        item = actions.add_parser(action, help=text)
        item.add_argument("-y", "--yes", action="store_true", help="do not ask for confirmation")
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
