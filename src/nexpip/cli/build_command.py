"""The ``build`` subcommand."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from nexpip.builder.build import build_from_source
from nexpip.builder.isolated import BuildError
from nexpip.cli.prompt import confirm
from nexpip.cli.source import make_source
from nexpip.config.settings import ConfigError
from nexpip.installer.wheel import WheelError
from nexpip.registry.simple import RegistryError
from nexpip.resolver.resolve import ResolutionFailed


def _fail(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 1


def cmd_build(args: argparse.Namespace) -> int:
    """Build a wheel (or sdist) from a source archive or project directory."""
    source = Path(args.source)
    if not args.yes:
        print(
            f"Building '{source}' runs code from it (its build backend and build "
            "requirements) with your user's permissions.",
            file=sys.stderr,
        )
        if not confirm("Continue?"):
            print("Aborted.")
            return 1
    try:
        index_source, timeout, _index = make_source()
        result = build_from_source(
            source,
            args.output,
            index_source=index_source,
            timeout=timeout,
            sdist=args.sdist,
            progress=print,
        )
    except (BuildError, ConfigError, RegistryError, ResolutionFailed, WheelError) as exc:
        return _fail(str(exc))
    print(f"Built {result} ({result.stat().st_size:,} bytes)")
    return 0
