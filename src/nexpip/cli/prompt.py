"""Small interactive helpers."""

from __future__ import annotations


def confirm(question: str) -> bool:
    """Ask a yes/no question; anything but yes (or no terminal) means no."""
    try:
        answer = input(f"{question} [y/N] ")
    except EOFError:
        return False
    return answer.strip().lower() in ("y", "yes")
