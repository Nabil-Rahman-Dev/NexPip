"""Parser for requirements.txt files (the subset NexPip supports)."""

from __future__ import annotations

import re
from pathlib import Path

from packaging.requirements import InvalidRequirement, Requirement

MAX_INCLUDE_DEPTH = 10

_COMMENT = re.compile(r"(^|\s+)#.*$")
_INCLUDE = re.compile(r"^(?:-r|--requirement)(?:\s+|=)(\S.*)$")
_INLINE_OPTION = re.compile(r"\s--[A-Za-z]")


class RequirementsFileError(Exception):
    """Raised when a requirements file cannot be read or understood."""


def _logical_lines(text: str) -> list[tuple[int, str]]:
    """Join lines ending in a backslash; keep the first line number."""
    lines: list[tuple[int, str]] = []
    buffer = ""
    start = 0
    for number, raw in enumerate(text.splitlines(), start=1):
        if not buffer:
            start = number
        if raw.endswith("\\"):
            buffer += raw[:-1] + " "
            continue
        lines.append((start, buffer + raw))
        buffer = ""
    if buffer:
        lines.append((start, buffer))
    return lines


def parse_requirements_file(
    path: Path | str, _stack: tuple[Path, ...] = ()
) -> list[Requirement]:
    """Return the requirements listed in ``path`` (``-r`` includes followed).

    Unsupported options are reported as errors instead of being ignored, so a
    file never silently installs something different from what it says.
    Requirements whose environment marker does not apply are skipped.
    """
    path = Path(path)
    resolved = path.resolve()
    if resolved in _stack:
        raise RequirementsFileError(f"circular -r include of {path}")
    if len(_stack) >= MAX_INCLUDE_DEPTH:
        raise RequirementsFileError(f"-r includes nested deeper than {MAX_INCLUDE_DEPTH}")
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise RequirementsFileError(f"cannot read {path}: {exc}") from exc

    stack = _stack + (resolved,)
    found: list[Requirement] = []
    for number, raw in _logical_lines(text):
        line = _COMMENT.sub("", raw).strip()
        if not line:
            continue
        where = f"{path}:{number}"
        if line.startswith("-"):
            match = _INCLUDE.match(line)
            if not match:
                option = line.split()[0]
                raise RequirementsFileError(f"{where}: unsupported option {option}")
            nested = path.parent / match.group(1).strip()
            found.extend(parse_requirements_file(nested, stack))
            continue
        if _INLINE_OPTION.search(line):
            raise RequirementsFileError(
                f"{where}: per-requirement options (such as --hash) are not supported"
            )
        try:
            req = Requirement(line)
        except InvalidRequirement as exc:
            raise RequirementsFileError(f"{where}: invalid requirement {line!r}: {exc}") from exc
        if req.url:
            raise RequirementsFileError(f"{where}: URL requirements are not supported")
        if req.marker is not None and not req.marker.evaluate():
            continue
        found.append(req)
    return found
