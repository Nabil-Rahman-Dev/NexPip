"""Terminal banner for NexPip."""

from __future__ import annotations

import os
import sys
from typing import TextIO

BLUE = "\033[38;5;75m"
PURPLE = "\033[38;5;141m"
GREEN = "\033[38;5;78m"
BOLD = "\033[1m"
RESET = "\033[0m"


def _use_color(stream: TextIO) -> bool:
    """Return True if ANSI colors should be used for the stream."""
    if os.environ.get("NO_COLOR"):
        return False
    return hasattr(stream, "isatty") and stream.isatty()


def print_banner(stream: TextIO | None = None) -> None:
    """Print the NexPip banner to the given stream (default: stdout)."""
    out = stream if stream is not None else sys.stdout
    if _use_color(out):
        lines = [
            f"{BOLD}{BLUE}NexPip{RESET}",
            f"{PURPLE}Python Package Management Ecosystem{RESET}",
            "",
            "Founder: Nabil Rahman",
            f"{GREEN}Open-Source Project{RESET}",
        ]
    else:
        lines = [
            "NexPip",
            "Python Package Management Ecosystem",
            "",
            "Founder: Nabil Rahman",
            "Open-Source Project",
        ]
    print("\n".join(lines) + "\n", file=out)
