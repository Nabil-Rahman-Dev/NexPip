"""Inspect and clean the NexPip cache."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from nexpip.config.settings import cache_dir

# Only these sub-directories are ever deleted, never the cache root itself.
CACHE_SUBDIRS = ("artifacts", "metadata", "http")


@dataclass(frozen=True)
class CacheStats:
    """Number of files and bytes stored in one cache sub-directory."""

    name: str
    files: int
    size: int


def format_size(size: float) -> str:
    """Return a human-readable size such as ``1.8 MB``."""
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{int(size)} B" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"


def _tree_stats(path: Path) -> tuple[int, int]:
    if path.is_symlink() or not path.is_dir():
        return 0, 0
    files = size = 0
    for item in path.rglob("*"):
        try:
            if item.is_file() and not item.is_symlink():
                files += 1
                size += item.stat().st_size
        except OSError:
            continue
    return files, size


def cache_stats() -> list[CacheStats]:
    """Return statistics for every known cache sub-directory."""
    root = cache_dir()
    return [CacheStats(name, *_tree_stats(root / name)) for name in CACHE_SUBDIRS]


def _remove(names: tuple[str, ...]) -> tuple[int, int]:
    root = cache_dir()
    files = size = 0
    for name in names:
        target = root / name
        count, total = _tree_stats(target)
        if target.is_symlink():
            target.unlink()
        elif target.is_dir():
            shutil.rmtree(target)
        else:
            continue
        files += count
        size += total
    try:
        root.rmdir()  # succeeds only when nothing else is left inside
    except OSError:
        pass
    return files, size


def clear_artifacts() -> tuple[int, int]:
    """Delete downloaded package files; return (files removed, bytes freed)."""
    return _remove(("artifacts",))


def purge_cache() -> tuple[int, int]:
    """Delete everything NexPip caches; return (files removed, bytes freed)."""
    return _remove(CACHE_SUBDIRS)
