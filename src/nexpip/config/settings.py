"""Configuration loading for NexPip."""

from __future__ import annotations

import copy
import os
import tomllib
from pathlib import Path
from typing import Any

DEFAULTS: dict[str, Any] = {
    "registry": {
        "default": "pypi",
        "pypi_url": "https://pypi.org/simple/",
    },
    "cache": {"enabled": True},
    "network": {"timeout": 15},
    "security": {"osv_url": "https://api.osv.dev"},
}


class ConfigError(Exception):
    """Raised when the configuration cannot be read or parsed."""


def config_dir() -> Path:
    """Return the user configuration directory."""
    override = os.environ.get("NEXPIP_CONFIG_DIR")
    if override:
        return Path(override)
    return Path.home() / ".config" / "nexpip"


def cache_dir() -> Path:
    """Return the cache directory."""
    override = os.environ.get("NEXPIP_CACHE_DIR")
    if override:
        return Path(override)
    return Path.home() / ".cache" / "nexpip"


def config_file() -> Path:
    """Return the path of the user configuration file."""
    return config_dir() / "config.toml"


def _merge(base: dict[str, Any], extra: dict[str, Any]) -> None:
    """Recursively merge ``extra`` into ``base`` in place."""
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _merge(base[key], value)
        else:
            base[key] = value


def load_config() -> dict[str, Any]:
    """Load defaults and overlay the user's config.toml if present."""
    config = copy.deepcopy(DEFAULTS)
    path = config_file()
    if path.is_file():
        try:
            with path.open("rb") as fh:
                user = tomllib.load(fh)
        except (OSError, tomllib.TOMLDecodeError) as exc:
            raise ConfigError(f"cannot read {path}: {exc}") from exc
        _merge(config, user)
    return config
