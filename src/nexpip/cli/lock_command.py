"""The ``lock`` subcommand."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from packaging.requirements import InvalidRequirement, Requirement

from nexpip.cli.source import make_source
from nexpip.config.settings import ConfigError
from nexpip.core.lockfile import LockfileError, build_lock, render
from nexpip.core.requirements_file import RequirementsFileError, parse_requirements_file
from nexpip.registry.simple import RegistryError
from nexpip.resolver.resolve import ResolutionFailed, resolve


def _fail(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 1


def cmd_lock(args: argparse.Namespace) -> int:
    """Resolve requirements and write exact, hash-pinned wheels to a lock file."""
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
    if any(root.extras for root in roots):
        print("warning: extras are not resolved yet and will be ignored", file=sys.stderr)

    target = Path(args.output)
    if target.exists() and not args.force:
        return _fail(f"'{target}' already exists (use --force to overwrite)")
    try:
        source, _timeout, index_url = make_source()
        result = resolve(roots, source, allow_prereleases=args.pre)
        lock = build_lock(result, roots, index_url)
    except (ConfigError, RegistryError, ResolutionFailed, LockfileError) as exc:
        return _fail(str(exc))
    try:
        target.write_text(render(lock), encoding="utf-8")
    except OSError as exc:
        return _fail(f"cannot write '{target}': {exc}")
    print(f"Locked {len(lock.packages)} package(s) in {target}")
    print("Note: the lock is resolved for this platform and Python version.")
    return 0
