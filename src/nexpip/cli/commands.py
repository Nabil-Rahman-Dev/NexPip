"""Implementations of NexPip CLI subcommands."""

from __future__ import annotations

import argparse
import json
import sys

from nexpip.config.settings import (
    ConfigError,
    cache_dir,
    config_file,
    load_config,
)
from nexpip.core.doctor import FAIL, OK, run_checks

_SYMBOLS = {OK: "[ok]  ", "warn": "[warn]", FAIL: "[fail]"}


def cmd_config(args: argparse.Namespace) -> int:
    """Show the effective configuration."""
    try:
        config = load_config()
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    path = config_file()
    state = "found" if path.is_file() else "not found, using defaults"
    print(f"Config file : {path} ({state})")
    print(f"Cache dir   : {cache_dir()}")
    print()
    for section, values in config.items():
        print(f"[{section}]")
        for key, value in values.items():
            print(f"{key} = {json.dumps(value)}")
        print()
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    """Run environment checks and report results."""
    checks = run_checks()
    for check in checks:
        print(f"{_SYMBOLS[check.status]} {check.name}: {check.detail}")
    failed = [c for c in checks if c.status == FAIL]
    print()
    if failed:
        print(f"{len(failed)} check(s) failed.")
        return 1
    print("All required checks passed.")
    return 0
