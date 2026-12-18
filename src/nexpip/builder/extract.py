"""Safe extraction of source archives (.tar.gz, .tar.bz2, .tar.xz, .zip)."""

from __future__ import annotations

import posixpath
import shutil
import stat
import tarfile
import zipfile
from pathlib import Path, PurePosixPath

MAX_FILES = 100_000
MAX_TOTAL_BYTES = 2 * 1024 * 1024 * 1024
CHUNK = 64 * 1024


class SourceError(Exception):
    """Raised when a source archive is unsafe or cannot be read."""


def _clean_name(name: str) -> PurePosixPath:
    """Return a safe relative path or raise SourceError."""
    normalized = name.replace("\\", "/")
    path = PurePosixPath(posixpath.normpath(normalized))
    unsafe = (
        path.is_absolute()
        or ".." in path.parts
        or (len(normalized) > 1 and normalized[1] == ":")
        or normalized.startswith("/")
        or "\0" in name
    )
    if unsafe:
        raise SourceError(f"unsafe path in archive: {name!r}")
    return path


def _write(target: Path, stream, remaining: int) -> int:
    """Copy ``stream`` into ``target``; return the number of bytes written."""
    written = 0
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("wb") as out:
        while True:
            chunk = stream.read(CHUNK)
            if not chunk:
                break
            written += len(chunk)
            if written > remaining:
                raise SourceError("archive is larger than the allowed size")
            out.write(chunk)
    return written


def _extract_tar(archive: Path, dest: Path) -> list[PurePosixPath]:
    names: list[PurePosixPath] = []
    total = 0
    try:
        with tarfile.open(archive) as tar:
            for member in tar:
                if len(names) >= MAX_FILES:
                    raise SourceError("archive has too many files")
                path = _clean_name(member.name)
                if str(path) == ".":
                    continue
                if member.isdir():
                    (dest / path).mkdir(parents=True, exist_ok=True)
                elif member.isfile():
                    stream = tar.extractfile(member)
                    if stream is None:
                        continue
                    total += _write(dest / path, stream, MAX_TOTAL_BYTES - total)
                else:
                    raise SourceError(
                        f"links and special files are not allowed: {member.name!r}"
                    )
                names.append(path)
    except tarfile.TarError as exc:
        raise SourceError(f"cannot read archive: {exc}") from exc
    return names


def _extract_zip(archive: Path, dest: Path) -> list[PurePosixPath]:
    names: list[PurePosixPath] = []
    total = 0
    try:
        with zipfile.ZipFile(archive) as bundle:
            for info in bundle.infolist():
                if len(names) >= MAX_FILES:
                    raise SourceError("archive has too many files")
                path = _clean_name(info.filename)
                if str(path) == ".":
                    continue
                mode = info.external_attr >> 16
                if stat.S_ISLNK(mode):
                    raise SourceError(f"links are not allowed: {info.filename!r}")
                if info.is_dir():
                    (dest / path).mkdir(parents=True, exist_ok=True)
                else:
                    with bundle.open(info) as stream:
                        total += _write(dest / path, stream, MAX_TOTAL_BYTES - total)
                names.append(path)
    except zipfile.BadZipFile as exc:
        raise SourceError(f"cannot read archive: {exc}") from exc
    return names


def extract_sdist(archive: Path, dest: Path) -> Path:
    """Extract ``archive`` into ``dest`` and return the project root.

    Absolute paths, ``..`` components, links and special files are rejected,
    and the number and total size of files are limited.
    """
    archive = Path(archive)
    dest.mkdir(parents=True, exist_ok=True)
    try:
        if zipfile.is_zipfile(archive):
            names = _extract_zip(archive, dest)
        else:
            names = _extract_tar(archive, dest)
    except SourceError:
        shutil.rmtree(dest, ignore_errors=True)
        raise
    tops = {path.parts[0] for path in names if path.parts}
    if len(tops) == 1:
        only = dest / next(iter(tops))
        if only.is_dir():
            return only
    return dest
