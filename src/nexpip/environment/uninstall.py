"""Remove an installed distribution using the files listed in its RECORD."""

from __future__ import annotations

import os
import sys
import sysconfig
from collections.abc import Iterable
from dataclasses import dataclass, field
from importlib import metadata
from importlib.metadata import Distribution
from pathlib import Path

from nexpip.environment.inventory import normalize_name

# Distributions that must never be removed by NexPip itself.
PROTECTED = frozenset({"nexpip"})


class UninstallError(Exception):
    """Raised when a distribution cannot be removed."""


class NotInstalledError(UninstallError):
    """Raised when the named distribution is not installed."""


@dataclass
class UninstallResult:
    """What an uninstall removed and what it left alone."""

    name: str
    version: str
    removed: list[Path] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)


def find_distribution(name: str) -> Distribution:
    """Return the installed distribution called ``name``."""
    try:
        return metadata.distribution(name)
    except metadata.PackageNotFoundError as exc:
        raise NotInstalledError(f"package '{name}' is not installed") from exc


def default_root() -> Path:
    """Return the environment root; files outside it are never touched."""
    return Path(sys.prefix)


def default_stop_dirs() -> set[Path]:
    """Return install directories that must never be removed themselves."""
    paths = sysconfig.get_paths()
    keys = ("purelib", "platlib", "scripts", "data")
    return {Path(paths[key]) for key in keys if key in paths}


def _real(path: Path) -> Path:
    """Resolve symlinks in the directory part only (keep the final name)."""
    return Path(os.path.realpath(path.parent)) / path.name


def _remove_stale_bytecode(source: Path) -> Path | None:
    """Delete cached bytecode of a removed .py file; return the cache dir."""
    cache = source.parent / "__pycache__"
    if not cache.is_dir():
        return None
    prefix = source.stem + "."
    for item in cache.iterdir():
        if item.name.startswith(prefix) and item.suffix == ".pyc":
            try:
                item.unlink()
            except OSError:
                pass
    return cache


def _prune_empty_dirs(dirs: Iterable[Path], root: Path, stops: set[Path]) -> None:
    """Remove now-empty directories, deepest first, never above a stop dir."""
    seen: set[Path] = set()
    for start in sorted(set(dirs), key=lambda p: len(p.parts), reverse=True):
        current = start
        while current not in stops and current != root and current not in seen:
            if not current.is_relative_to(root):
                break
            try:
                current.rmdir()
            except OSError:
                break
            seen.add(current)
            current = current.parent


def uninstall_distribution(
    dist: Distribution,
    root: Path | None = None,
    stop_dirs: Iterable[Path] | None = None,
) -> UninstallResult:
    """Remove every file listed in the distribution's RECORD."""
    name = dist.metadata.get("Name") or "unknown"
    if normalize_name(name) in PROTECTED:
        raise UninstallError(f"{name} cannot uninstall itself while it is running")
    entries = dist.files
    if not entries:
        raise UninstallError(f"{name} has no RECORD file; refusing to guess its files")

    base = Path(os.path.realpath(root if root is not None else default_root()))
    chosen = default_stop_dirs() if stop_dirs is None else stop_dirs
    stops = {Path(os.path.realpath(p)) for p in chosen}

    result = UninstallResult(name, dist.version)
    touched: set[Path] = set()
    for entry in entries:
        target = _real(Path(dist.locate_file(entry)))
        if not target.is_relative_to(base):
            result.skipped.append(f"{entry}: outside the environment")
            continue
        if target.is_dir() and not target.is_symlink():
            result.skipped.append(f"{entry}: is a directory")
            continue
        if not (target.is_symlink() or target.exists()):
            continue
        try:
            target.unlink()
        except OSError as exc:
            result.skipped.append(f"{entry}: {exc.strerror or exc}")
            continue
        result.removed.append(target)
        touched.add(target.parent)
        if target.suffix == ".py":
            cache = _remove_stale_bytecode(target)
            if cache is not None:
                touched.add(cache)
    _prune_empty_dirs(touched, base, stops | {base})
    return result
