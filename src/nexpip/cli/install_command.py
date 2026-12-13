"""The ``install``, ``update`` and ``upgrade`` subcommands."""

from __future__ import annotations

import argparse
import importlib
import pkgutil
import sys
from dataclasses import dataclass
from pathlib import Path

from packaging.requirements import InvalidRequirement, Requirement
from packaging.version import InvalidVersion, Version

from nexpip.config.settings import ConfigError, load_config
from nexpip.core.requirements_file import (
    RequirementsFileError,
    parse_requirements_file,
)
from nexpip.environment.inventory import list_installed, normalize_name
from nexpip.environment.orphans import DEPENDENCY, REQUESTED, read_reason
from nexpip.environment.replace_check import dependents_conflicts
from nexpip.environment.uninstall import (
    PROTECTED,
    UninstallError,
    find_distribution,
    uninstall_distribution,
)
from nexpip.installer.download import download_file
from nexpip.installer.wheel import WheelError, install_wheel, validate_wheel
from nexpip.registry.simple import RegistryError
from nexpip.resolver.model import Candidate
from nexpip.resolver.pypi_source import IndexSource
from nexpip.resolver.resolve import ResolutionFailed, resolve

# Libraries NexPip itself imports; they are loaded fully into memory before
# being replaced so a running upgrade cannot break halfway through.
SELF_DEPENDENCIES = frozenset({"packaging", "resolvelib", "installer"})


def _fail(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 1


@dataclass(frozen=True)
class Plan:
    """What an installation will do."""

    install: list[Candidate]
    satisfied: list[str]
    replace: list[tuple[Candidate, str]]


def _same_version(installed: str, wanted: Version) -> bool:
    try:
        return Version(installed) == wanted
    except InvalidVersion:
        return installed == str(wanted)


def make_plan(result: dict[str, Candidate], installed: dict[str, str]) -> Plan:
    """Split a resolution into new installs, kept packages and replacements."""
    to_install: list[Candidate] = []
    satisfied: list[str] = []
    replace: list[tuple[Candidate, str]] = []
    for name in sorted(result):
        candidate = result[name]
        have = installed.get(name)
        if have is None:
            to_install.append(candidate)
        elif _same_version(have, candidate.version):
            satisfied.append(str(candidate))
        else:
            replace.append((candidate, have))
    return Plan(to_install, satisfied, replace)


def _preferred(installed: dict[str, str]) -> dict[str, Version]:
    versions: dict[str, Version] = {}
    for name, text in installed.items():
        try:
            versions[name] = Version(text)
        except InvalidVersion:
            continue
    return versions


def _preload(names: frozenset[str]) -> None:
    """Import every module of the given packages (best effort)."""
    for name in names:
        try:
            package = importlib.import_module(name)
        except ImportError:
            continue
        path = getattr(package, "__path__", None)
        if not path:
            continue
        for info in pkgutil.walk_packages(path, prefix=f"{name}."):
            try:
                importlib.import_module(info.name)
            except Exception:  # noqa: BLE001 - optional modules may fail to import
                continue


def _requested_flag(
    candidate: Candidate,
    explicit: frozenset[str],
    old_reason: str | None,
    replaced: bool,
) -> bool | None:
    """Decide how to record why a package is installed."""
    if normalize_name(candidate.name) in explicit:
        return True
    if not replaced:
        return False
    if old_reason == REQUESTED:
        return True
    if old_reason == DEPENDENCY:
        return False
    return None


def _make_source() -> tuple[IndexSource, float]:
    config = load_config()
    timeout = float(config["network"]["timeout"])
    return IndexSource(config["registry"]["pypi_url"], timeout=timeout), timeout


def _outside_virtualenv(args: argparse.Namespace) -> bool:
    return not args.system and sys.prefix == sys.base_prefix


_VENV_HINT = (
    "refusing to change packages outside a virtual environment "
    "(activate one, or pass --system to override)"
)


def _execute(
    roots: list[Requirement],
    args: argparse.Namespace,
    *,
    replace_ok: bool,
    prefer_installed: bool,
    explicit: frozenset[str] = frozenset(),
    source: IndexSource | None = None,
    timeout: float | None = None,
) -> int:
    """Resolve ``roots`` and apply the resulting plan."""
    if any(root.extras for root in roots):
        print("warning: extras are not resolved yet and will be ignored", file=sys.stderr)
    installed = {pkg.key: pkg.version for pkg in list_installed()}
    installed_names: list[str] = []
    try:
        if source is None or timeout is None:
            source, timeout = _make_source()
        preferred = _preferred(installed) if prefer_installed else None
        result = resolve(roots, source, allow_prereleases=args.pre, preferred=preferred)
        plan = make_plan(result, installed)

        for candidate, _ in plan.replace:
            if normalize_name(candidate.name) in PROTECTED:
                return _fail(f"refusing to replace {candidate.name} while it is running")
        if plan.replace and not replace_ok:
            lines = [f"{c.name} {old} is installed but {c.version} is needed"
                     for c, old in plan.replace]
            return _fail(
                "installed packages would have to change (use --upgrade):\n  "
                + "\n  ".join(lines)
            )
        if plan.replace:
            clashes = dependents_conflicts({c.name: c.version for c, _ in plan.replace})
            if clashes:
                return _fail(
                    "this would break installed packages:\n  " + "\n  ".join(clashes)
                )

        for item in plan.satisfied:
            print(f"Already satisfied: {item}")
        if not plan.install and not plan.replace:
            print("Nothing to install.")
            return 0
        if args.dry_run:
            if plan.install:
                print("Would install: " + ", ".join(str(c) for c in plan.install))
            for candidate, old in plan.replace:
                print(f"Would replace: {candidate.name} {old} -> {candidate.version}")
            return 0

        print("Downloading and verifying...")
        everything = plan.install + [c for c, _ in plan.replace]
        wheels = {c.name: download_file(c.file, timeout=timeout) for c in everything}
        for path in wheels.values():
            validate_wheel(path)

        if any(normalize_name(c.name) in SELF_DEPENDENCIES for c, _ in plan.replace):
            _preload(SELF_DEPENDENCIES)
        for candidate, old in plan.replace:
            dist = find_distribution(candidate.name)
            flag = _requested_flag(candidate, explicit, read_reason(dist), True)
            uninstall_distribution(dist)
            install_wheel(wheels[candidate.name], requested=flag)
            installed_names.append(f"{candidate.name}-{candidate.version}")
            print(f"  replaced {candidate.name} {old} -> {candidate.version}")
        for candidate in plan.install:
            flag = _requested_flag(candidate, explicit, None, False)
            install_wheel(wheels[candidate.name], requested=flag)
            installed_names.append(f"{candidate.name}-{candidate.version}")
            print(f"  installed {candidate}")
    except (ConfigError, RegistryError, ResolutionFailed, WheelError, UninstallError) as exc:
        if installed_names:
            print("changed before the failure: " + ", ".join(installed_names))
        return _fail(str(exc))
    print("\nSuccessfully installed " + " ".join(installed_names))
    return 0


def cmd_install(args: argparse.Namespace) -> int:
    """Install packages from the command line and/or requirements files."""
    if _outside_virtualenv(args):
        return _fail(_VENV_HINT)
    try:
        roots = [Requirement(text) for text in args.requirements]
        for file in args.requirement_files:
            roots.extend(parse_requirements_file(Path(file)))
    except InvalidRequirement as exc:
        return _fail(f"invalid requirement: {exc}")
    except RequirementsFileError as exc:
        return _fail(str(exc))
    if not roots:
        return _fail("no requirements given (name a package or use -r FILE)")
    return _execute(
        roots,
        args,
        replace_ok=args.upgrade,
        prefer_installed=not args.upgrade,
        explicit=frozenset(normalize_name(r.name) for r in roots),
    )


def cmd_update(args: argparse.Namespace) -> int:
    """Update named installed packages to the newest compatible release."""
    if _outside_virtualenv(args):
        return _fail(_VENV_HINT)
    try:
        roots = [Requirement(text) for text in args.packages]
    except InvalidRequirement as exc:
        return _fail(f"invalid requirement: {exc}")
    installed = {pkg.key for pkg in list_installed()}
    missing = [r.name for r in roots if normalize_name(r.name) not in installed]
    if missing:
        return _fail(f"not installed: {', '.join(missing)} (use 'nexpip install')")
    return _execute(
        roots,
        args,
        replace_ok=True,
        prefer_installed=False,
        explicit=frozenset(normalize_name(r.name) for r in roots),
    )


def cmd_upgrade(args: argparse.Namespace) -> int:
    """Upgrade every installed package that the index can provide."""
    if _outside_virtualenv(args):
        return _fail(_VENV_HINT)
    roots: list[Requirement] = []
    skipped: list[str] = []
    try:
        source, timeout = _make_source()
        for pkg in list_installed():
            if pkg.key in PROTECTED or pkg.key in SELF_DEPENDENCIES:
                skipped.append(pkg.key)
                continue
            try:
                current = Version(pkg.version)
                root = Requirement(f"{pkg.key}>={pkg.version}")
            except (InvalidVersion, InvalidRequirement):
                skipped.append(pkg.key)
                continue
            if any(c.version >= current for c in source.candidates(pkg.key)):
                roots.append(root)
            else:
                skipped.append(pkg.key)
    except (ConfigError, RegistryError) as exc:
        return _fail(str(exc))
    if skipped:
        print("Not upgraded (protected, or no compatible release on the index): "
              + ", ".join(sorted(skipped)))
    if not roots:
        print("Nothing to upgrade.")
        return 0
    return _execute(roots, args, replace_ok=True, prefer_installed=False,
                    source=source, timeout=timeout)
