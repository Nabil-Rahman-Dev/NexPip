"""Reading the [build-system] table of a project (PEP 517 / PEP 518)."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from packaging.requirements import InvalidRequirement, Requirement

LEGACY_BACKEND = "setuptools.build_meta:__legacy__"
LEGACY_REQUIRES = ("setuptools>=40.8.0",)


class ProjectError(Exception):
    """Raised when a project's build configuration is invalid."""


@dataclass(frozen=True)
class BuildSystem:
    """How a project wants to be built."""

    requires: tuple[Requirement, ...]
    backend: str
    backend_path: tuple[str, ...]


def read_build_system(root: Path) -> BuildSystem:
    """Return the build system of the project in ``root``."""
    legacy = BuildSystem(
        tuple(Requirement(text) for text in LEGACY_REQUIRES), LEGACY_BACKEND, ()
    )
    path = Path(root) / "pyproject.toml"
    if not path.is_file():
        return legacy
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise ProjectError(f"cannot read {path.name}: {exc}") from exc
    table = data.get("build-system")
    if table is None:
        return legacy
    if not isinstance(table, dict):
        raise ProjectError("[build-system] must be a table")

    raw = table.get("requires")
    if not isinstance(raw, list) or not all(isinstance(item, str) for item in raw):
        raise ProjectError("[build-system] requires must be a list of strings")
    try:
        requires = tuple(Requirement(item) for item in raw)
    except InvalidRequirement as exc:
        raise ProjectError(f"invalid build requirement: {exc}") from exc

    backend = table.get("build-backend", LEGACY_BACKEND)
    if not isinstance(backend, str) or not backend:
        raise ProjectError("build-backend must be a non-empty string")

    paths = table.get("backend-path", [])
    if not isinstance(paths, list) or not all(isinstance(item, str) for item in paths):
        raise ProjectError("backend-path must be a list of strings")
    for item in paths:
        posix = PurePosixPath(item.replace("\\", "/"))
        if posix.is_absolute() or ".." in posix.parts:
            raise ProjectError(f"backend-path must stay inside the project: {item!r}")
    return BuildSystem(requires, backend, tuple(paths))
