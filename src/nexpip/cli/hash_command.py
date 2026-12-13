"""The ``hash`` subcommand."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from nexpip.core.hashing import digests_match, file_hexdigest


def cmd_hash(args: argparse.Namespace) -> int:
    """Print or verify the digest of a file."""
    path = Path(args.file)
    if not path.is_file():
        print(f"error: '{path}' is not a file", file=sys.stderr)
        return 1
    try:
        actual = file_hexdigest(path, args.algorithm)
    except OSError as exc:
        print(f"error: cannot read '{path}': {exc}", file=sys.stderr)
        return 1
    if args.check is None:
        print(f"{actual}  {path}")
        return 0
    if digests_match(actual, args.check):
        print(f"OK: {path} matches the given {args.algorithm} digest")
        return 0
    print(f"FAILED: {path} does not match", file=sys.stderr)
    print(f"  expected: {args.check.strip().lower()}", file=sys.stderr)
    print(f"  actual:   {actual}", file=sys.stderr)
    return 1
