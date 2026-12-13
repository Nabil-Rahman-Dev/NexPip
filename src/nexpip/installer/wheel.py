"""Install wheels into an environment using the PyPA ``installer`` library."""

from __future__ import annotations

import os
import sys
import sysconfig
import zipfile
from pathlib import Path, PurePosixPath

from installer import install
from installer.destinations import SchemeDictionaryDestination
from installer.sources import WheelFile
from installer.utils import get_launcher_kind

from nexpip.installer.markers import metadata_files


class WheelError(Exception):
    """Raised when a wheel is invalid, unsafe or cannot be installed."""


def validate_wheel(path: Path) -> None:
    """Reject wheels whose entries could escape the install directories."""
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
    except (zipfile.BadZipFile, OSError) as exc:
        raise WheelError(f"{path.name} is not a valid wheel: {exc}") from exc
    for name in names:
        posix = PurePosixPath(name)
        unsafe = (
            posix.is_absolute()
            or ".." in posix.parts
            or "\\" in name
            or (len(name) > 1 and name[1] == ":")
        )
        if unsafe:
            raise WheelError(f"{path.name} contains an unsafe path: {name!r}")


def environment_scheme(distribution: str) -> dict[str, str]:
    """Return install locations of the running environment."""
    paths = sysconfig.get_paths()
    return {
        "purelib": paths["purelib"],
        "platlib": paths["platlib"],
        "scripts": paths["scripts"],
        "data": paths["data"],
        "headers": os.path.join(paths["include"], distribution),
    }


def install_wheel(
    wheel: Path,
    scheme: dict[str, str] | None = None,
    interpreter: str | None = None,
    requested: bool | None = None,
) -> tuple[str, str]:
    """Install ``wheel`` and return its (distribution, version).

    ``requested`` records why the package is installed (see
    :func:`nexpip.installer.markers.metadata_files`).
    """
    wheel = Path(wheel)
    validate_wheel(wheel)
    try:
        with WheelFile.open(wheel) as source:
            name, version = source.distribution, source.version
            destination = SchemeDictionaryDestination(
                scheme or environment_scheme(name),
                interpreter=interpreter or sys.executable,
                script_kind=get_launcher_kind(),
            )
            install(
                source=source,
                destination=destination,
                additional_metadata=metadata_files(requested),
            )
    except Exception as exc:  # the installer library raises many error types
        raise WheelError(f"failed to install {wheel.name}: {exc}") from exc
    return name, version
