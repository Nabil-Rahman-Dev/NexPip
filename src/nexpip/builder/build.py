"""Build a wheel (or sdist) from a source archive or project directory."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path

from packaging.requirements import InvalidRequirement, Requirement
from pyproject_hooks import BuildBackendHookCaller

from nexpip.builder.extract import SourceError, extract_sdist
from nexpip.builder.isolated import (
    BuildError,
    IsolatedEnv,
    create_env,
    install_requirements,
    minimal_environment,
)
from nexpip.builder.project import BuildSystem, ProjectError, read_build_system

TAIL_LINES = 25

InstallFn = Callable[[IsolatedEnv, Sequence[Requirement], object, float], list[str]]


def _runner(cmd, cwd=None, extra_environ=None):  # type: ignore[no-untyped-def]
    """Run a build hook with a restricted environment, keeping its output."""
    try:
        result = subprocess.run(  # noqa: S603
            cmd,
            cwd=cwd,
            env=minimal_environment(extra_environ),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
        )
    except OSError as exc:
        raise BuildError(f"cannot run the build backend: {exc}") from exc
    if result.returncode != 0:
        tail = "\n".join(result.stdout.strip().splitlines()[-TAIL_LINES:])
        raise BuildError(f"the build backend failed:\n{tail}")


def _checked_name(name: object, out: Path, suffixes: tuple[str, ...]) -> Path:
    """Make sure the backend returned the name of a file it really created."""
    if not isinstance(name, str) or Path(name).name != name or not name.endswith(suffixes):
        raise BuildError(f"the build backend returned an invalid file name: {name!r}")
    produced = out / name
    if not produced.is_file():
        raise BuildError(f"the build backend did not create {name}")
    return produced


def _parse(extra: Sequence[str]) -> list[Requirement]:
    try:
        return [Requirement(text) for text in extra]
    except InvalidRequirement as exc:
        raise BuildError(f"the backend asked for an invalid requirement: {exc}") from exc


def build_from_source(
    source: Path | str,
    output_dir: Path | str,
    *,
    index_source: object = None,
    timeout: float = 15.0,
    sdist: bool = False,
    install: InstallFn = install_requirements,
    progress: Callable[[str], None] = lambda message: None,
) -> Path:
    """Build a wheel (or an sdist) and return the path of the result.

    ``source`` is a source archive or a project directory. The build runs in a
    temporary virtual environment; its requirements are installed with the
    same verified downloads NexPip uses everywhere else. Build code can still
    do anything the current user can do: this is isolation of packages, not a
    sandbox.
    """
    source = Path(source)
    output = Path(output_dir)
    with tempfile.TemporaryDirectory(prefix="nexpip-build-") as scratch:
        work = Path(scratch)
        try:
            if source.is_dir():
                root = source.resolve()
            elif source.is_file():
                if sdist:
                    raise BuildError("--sdist needs a project directory, not an archive")
                progress("Extracting the source archive...")
                root = extract_sdist(source, work / "src")
            else:
                raise BuildError(f"'{source}' does not exist")
            system: BuildSystem = read_build_system(root)
        except (SourceError, ProjectError) as exc:
            raise BuildError(str(exc)) from exc

        progress("Creating an isolated build environment...")
        env = create_env(work / "env")
        if system.requires:
            progress("Installing build requirements: " + ", ".join(map(str, system.requires)))
        install(env, system.requires, index_source, timeout)

        caller = BuildBackendHookCaller(
            str(root),
            system.backend,
            list(system.backend_path) or None,
            runner=_runner,
            python_executable=str(env.python),
        )
        try:
            wanted = (
                caller.get_requires_for_build_sdist()
                if sdist
                else caller.get_requires_for_build_wheel()
            )
            extra = _parse(wanted)
            if extra:
                progress("Installing more build requirements: " + ", ".join(map(str, extra)))
                install(env, extra, index_source, timeout)
            out = work / "out"
            out.mkdir()
            progress("Building the sdist..." if sdist else "Building the wheel...")
            name = caller.build_sdist(str(out)) if sdist else caller.build_wheel(str(out))
        except BuildError:
            raise
        except Exception as exc:  # noqa: BLE001 - pyproject_hooks raises several types
            raise BuildError(f"{type(exc).__name__}: {exc}") from exc

        produced = _checked_name(name, out, (".tar.gz",) if sdist else (".whl",))
        output.mkdir(parents=True, exist_ok=True)
        final = output / produced.name
        shutil.copy2(produced, final)
    return final
