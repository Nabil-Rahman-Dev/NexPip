"""Helpers that build a fake installed distribution for tests."""

from importlib import metadata


def make_installed(tmp_path, name="demo_pkg", version="1.0", extra_record=()):
    """Create a fake environment with one installed distribution."""
    venv = tmp_path / "venv"
    site = venv / "lib" / "site-packages"
    bin_dir = venv / "bin"
    (site / name / "sub").mkdir(parents=True)
    bin_dir.mkdir(parents=True)
    (site / name / "__init__.py").write_text("x = 1\n")
    (site / name / "sub" / "__init__.py").write_text("")
    (site / name / "sub" / "mod.py").write_text("y = 2\n")
    (bin_dir / "demo-cli").write_text("#!/bin/sh\n")
    info = site / f"{name}-{version}.dist-info"
    info.mkdir()
    (info / "METADATA").write_text(f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n")
    (info / "INSTALLER").write_text("nexpip\n")
    record = [
        f"{name}/__init__.py,,",
        f"{name}/sub/__init__.py,,",
        f"{name}/sub/mod.py,,",
        "../../bin/demo-cli,,",
        f"{name}-{version}.dist-info/METADATA,,",
        f"{name}-{version}.dist-info/INSTALLER,,",
        f"{name}-{version}.dist-info/RECORD,,",
        *extra_record,
    ]
    (info / "RECORD").write_text("\n".join(record) + "\n")
    dist = metadata.PathDistribution(info)
    return venv, site, dist
