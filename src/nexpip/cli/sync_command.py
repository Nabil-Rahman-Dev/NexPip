"""The ``sync`` subcommand."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from packaging.utils import InvalidWheelFilename, parse_wheel_filename
from packaging.version import InvalidVersion, Version

from nexpip.cli.install_command import SELF_DEPENDENCIES, _preload
from nexpip.config.settings import ConfigError, load_config
from nexpip.core.lockfile import LockedPackage, LockfileError, read_lockfile
from nexpip.environment.inventory import list_installed, normalize_name
from nexpip.environment.replace_check import dependents_conflicts
from nexpip.environment.uninstall import (
    PROTECTED,
    UninstallError,
    find_distribution,
    uninstall_distribution,
)
from nexpip.installer.download import download_file
from nexpip.installer.wheel import WheelError, install_wheel, validate_wheel
from nexpip.registry.simple import DistributionFile, RegistryError, fetch_project
from nexpip.resolver.candidates import python_ok, supported_ranks


class SyncError(Exception):
    """Raised when the lock file does not match what the index serves."""


def _fail(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 1


def _same_version(installed: str, wanted: str) -> bool:
    try:
        return Version(installed) == Version(wanted)
    except InvalidVersion:
        return installed == wanted


def locate_file(
    pkg: LockedPackage, files: tuple[DistributionFile, ...], ranks: dict
) -> DistributionFile:
    """Find the locked file on the index and make sure it is still the same."""
    for item in files:
        if item.filename != pkg.filename:
            continue
        if not item.sha256 or item.sha256.lower() != pkg.sha256:
            raise SyncError(
                f"{pkg.filename} on the index does not match the locked hash; "
                "refusing to install it"
            )
        if not python_ok(item.requires_python):
            raise SyncError(f"{pkg.filename} does not support this Python version")
        try:
            _, _, _, tags = parse_wheel_filename(item.filename)
        except InvalidWheelFilename as exc:
            raise SyncError(f"{pkg.filename} is not a valid wheel name") from exc
        if not any(tag in ranks for tag in tags):
            raise SyncError(
                f"{pkg.filename} is not compatible with this platform "
                "(the lock was created on a different one?)"
            )
        return item
    raise SyncError(f"{pkg.filename} is no longer available on the index")


def cmd_sync(args: argparse.Namespace) -> int:
    """Install exactly the wheels recorded in a lock file."""
    if not args.system and sys.prefix == sys.base_prefix:
        return _fail(
            "refusing to change packages outside a virtual environment "
            "(activate one, or pass --system to override)"
        )
    done: list[str] = []
    try:
        lock = read_lockfile(Path(args.file))
        installed = {pkg.key: pkg.version for pkg in list_installed()}
        to_install: list[LockedPackage] = []
        to_replace: list[tuple[LockedPackage, str]] = []
        for pkg in lock.packages:
            have = installed.get(pkg.name)
            if have is None:
                to_install.append(pkg)
            elif _same_version(have, pkg.version):
                print(f"Already satisfied: {pkg.name}=={pkg.version}")
            else:
                to_replace.append((pkg, have))
        for pkg, _old in to_replace:
            if normalize_name(pkg.name) in PROTECTED:
                return _fail(f"refusing to replace {pkg.name} while it is running")
        if to_replace:
            clashes = dependents_conflicts(
                {pkg.name: Version(pkg.version) for pkg, _ in to_replace}
            )
            if clashes:
                return _fail("this would break installed packages:\n  " + "\n  ".join(clashes))
        if not to_install and not to_replace:
            print("Everything is already in sync.")
            return 0
        if args.dry_run:
            if to_install:
                print("Would install: " + ", ".join(f"{p.name}=={p.version}" for p in to_install))
            for pkg, old in to_replace:
                print(f"Would replace: {pkg.name} {old} -> {pkg.version}")
            return 0

        timeout = float(load_config()["network"]["timeout"])
        ranks = supported_ranks()
        wheels = {}
        print("Downloading and verifying...")
        for pkg in [p for p, _ in to_replace] + to_install:
            project = fetch_project(pkg.name, lock.index, timeout)
            item = locate_file(pkg, tuple(project.files), ranks)
            if item.yanked:
                print(f"warning: {pkg.filename} has been yanked from the index", file=sys.stderr)
            wheels[pkg.name] = download_file(item, timeout=timeout)
        for path in wheels.values():
            validate_wheel(path)

        if any(normalize_name(p.name) in SELF_DEPENDENCIES for p, _ in to_replace):
            _preload(SELF_DEPENDENCIES)
        for pkg, old in to_replace:
            uninstall_distribution(find_distribution(pkg.name))
            install_wheel(wheels[pkg.name], requested=pkg.requested)
            done.append(f"{pkg.name}-{pkg.version}")
            print(f"  replaced {pkg.name} {old} -> {pkg.version}")
        for pkg in to_install:
            install_wheel(wheels[pkg.name], requested=pkg.requested)
            done.append(f"{pkg.name}-{pkg.version}")
            print(f"  installed {pkg.name}=={pkg.version}")
    except (
        ConfigError, LockfileError, RegistryError, SyncError, WheelError, UninstallError
    ) as exc:
        if done:
            print("changed before the failure: " + ", ".join(done))
        return _fail(str(exc))
    print(f"\nSynchronized {len(done)} package(s).")
    return 0
