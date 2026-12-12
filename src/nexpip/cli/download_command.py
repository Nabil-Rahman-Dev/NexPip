"""The ``download`` subcommand."""

from __future__ import annotations

import argparse
import sys

from packaging.requirements import InvalidRequirement, Requirement

from nexpip.cache.store import artifacts_dir
from nexpip.config.settings import ConfigError, load_config
from nexpip.installer.download import download_file
from nexpip.registry.simple import RegistryError
from nexpip.resolver.pypi_source import IndexSource
from nexpip.resolver.resolve import ResolutionFailed, resolve


def _fail(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 1


def cmd_download(args: argparse.Namespace) -> int:
    """Resolve requirements and download verified wheels into the cache."""
    try:
        roots = [Requirement(text) for text in args.requirements]
    except InvalidRequirement as exc:
        return _fail(f"invalid requirement: {exc}")
    try:
        config = load_config()
        timeout = float(config["network"]["timeout"])
        source = IndexSource(config["registry"]["pypi_url"], timeout=timeout)
        result = resolve(roots, source, allow_prereleases=args.pre)
        for name in sorted(result):
            candidate = result[name]
            path = download_file(candidate.file, timeout=timeout)
            print(f"{candidate}  {path.stat().st_size:>10,} bytes  verified")
    except (ConfigError, RegistryError, ResolutionFailed) as exc:
        return _fail(str(exc))
    print(f"\nCache: {artifacts_dir()}")
    return 0
