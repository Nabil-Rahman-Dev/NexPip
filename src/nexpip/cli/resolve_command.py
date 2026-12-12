"""The ``resolve`` subcommand."""

from __future__ import annotations

import argparse
import sys

from packaging.requirements import InvalidRequirement, Requirement

from nexpip.config.settings import ConfigError, load_config
from nexpip.registry.simple import RegistryError
from nexpip.resolver.pypi_source import IndexSource
from nexpip.resolver.resolve import ResolutionFailed, resolve


def _fail(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 1


def cmd_resolve(args: argparse.Namespace) -> int:
    """Resolve requirements into exact versions without installing anything."""
    try:
        roots = [Requirement(text) for text in args.requirements]
    except InvalidRequirement as exc:
        return _fail(f"invalid requirement: {exc}")
    if any(root.extras for root in roots):
        print("warning: extras are not resolved yet and will be ignored", file=sys.stderr)
    try:
        config = load_config()
        source = IndexSource(
            config["registry"]["pypi_url"],
            timeout=float(config["network"]["timeout"]),
        )
        result = resolve(roots, source, allow_prereleases=args.pre)
    except (ConfigError, RegistryError, ResolutionFailed) as exc:
        return _fail(str(exc))
    for name in sorted(result):
        print(result[name])
    print(f"\nResolved {len(result)} package(s).")
    return 0
