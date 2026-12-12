"""The ``cache`` subcommand (info, clear, purge)."""

from __future__ import annotations

import argparse

from nexpip.cache.manage import (
    cache_stats,
    clear_artifacts,
    format_size,
    purge_cache,
)
from nexpip.cli.prompt import confirm
from nexpip.config.settings import cache_dir


def _info() -> int:
    stats = cache_stats()
    print(f"Cache location: {cache_dir()}")
    for item in stats:
        print(f"  {item.name:<10}: {item.files} files, {format_size(item.size)}")
    total_files = sum(item.files for item in stats)
    total_size = sum(item.size for item in stats)
    print(f"  {'total':<10}: {total_files} files, {format_size(total_size)}")
    return 0


def _clean(args: argparse.Namespace, purge: bool) -> int:
    what = "everything in the NexPip cache" if purge else "downloaded package files"
    if not args.yes and not confirm(f"Delete {what}?"):
        print("Aborted.")
        return 1
    files, size = purge_cache() if purge else clear_artifacts()
    print(f"Removed {files} files ({format_size(size)}).")
    return 0


def cmd_cache(args: argparse.Namespace) -> int:
    """Dispatch the cache sub-actions."""
    if args.cache_command == "info":
        return _info()
    return _clean(args, purge=args.cache_command == "purge")
