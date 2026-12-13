"""Shared helper: build a candidate source from the user's configuration."""

from __future__ import annotations

from nexpip.config.settings import load_config
from nexpip.resolver.pypi_source import IndexSource


def make_source() -> tuple[IndexSource, float, str]:
    """Return (source, network timeout, index url) from the configuration."""
    config = load_config()
    timeout = float(config["network"]["timeout"])
    index_url = config["registry"]["pypi_url"]
    return IndexSource(index_url, timeout=timeout), timeout, index_url
