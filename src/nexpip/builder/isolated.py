"""An isolated virtual environment used to run a project's build backend."""

from __future__ import annotations

import json
import os
import subprocess
import venv
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from packaging.requirements import Requirement

# Only these variables are passed to build code, so tokens and other secrets in
# the caller's environment do not leak into it.
SAFE_ENVIRONMENT = (
    "PATH", "HOME", "USERPROFILE", "TMPDIR", "TEMP", "TMP", "LANG", "LC_ALL",
    "SYSTEMROOT", "COMSPEC", "PATHEXT", "TERM",
)


class BuildError(Exception):
    """Raised when a wheel or sdist cannot be built."""


@dataclass(frozen=True)
class IsolatedEnv:
    """A throw-away environment with its own interpreter and install paths."""

    root: Path
    python: Path
    scheme: dict[str, str]


def minimal_environment(extra: dict[str, str] | None = None) -> dict[str, str]:
    """Return the restricted environment given to build processes."""
    env = {key: os.environ[key] for key in SAFE_ENVIRONMENT if key in os.environ}
    env["PYTHONNOUSERSITE"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if extra:
        env.update(extra)
    return env


def create_env(path: Path) -> IsolatedEnv:
    """Create an empty virtual environment (without pip) at ``path``."""
    try:
        venv.EnvBuilder(with_pip=False, clear=True, symlinks=os.name != "nt").create(path)
    except (OSError, subprocess.SubprocessError) as exc:
        raise BuildError(f"cannot create the build environment: {exc}") from exc
    scripts = path / ("Scripts" if os.name == "nt" else "bin")
    python = scripts / ("python.exe" if os.name == "nt" else "python")
    probe = "import json, sysconfig; print(json.dumps(sysconfig.get_paths()))"
    try:
        result = subprocess.run(  # noqa: S603
            [str(python), "-c", probe],
            capture_output=True, text=True, env=minimal_environment(), check=True,
        )
        paths = json.loads(result.stdout)
    except (OSError, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
        raise BuildError(f"cannot inspect the build environment: {exc}") from exc
    scheme = {
        "purelib": paths["purelib"],
        "platlib": paths["platlib"],
        "scripts": paths["scripts"],
        "data": paths["data"],
        "headers": paths["include"],
    }
    return IsolatedEnv(path, python, scheme)


def install_requirements(
    env: IsolatedEnv,
    requirements: Sequence[Requirement],
    source: object,
    timeout: float,
) -> list[str]:
    """Resolve, download (hash-verified) and install requirements into ``env``."""
    if not requirements:
        return []
    from nexpip.installer.download import download_file
    from nexpip.installer.wheel import install_wheel, validate_wheel
    from nexpip.resolver.resolve import resolve

    result = resolve(list(requirements), source)  # type: ignore[arg-type]
    installed: list[str] = []
    for name in sorted(result):
        candidate = result[name]
        path = download_file(candidate.file, timeout=timeout)  # type: ignore[arg-type]
        validate_wheel(path)
        install_wheel(path, scheme=env.scheme, interpreter=str(env.python))
        installed.append(str(candidate))
    return installed
