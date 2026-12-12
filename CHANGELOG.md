# Changelog

All notable changes to NexPip are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/) and the
project adheres to [Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-12-12

### Added
- Project foundation: `src/` layout, hatchling build, Apache-2.0 license.
- CLI: `--version`, `config`, `doctor`, `list` (`ls`), `freeze`,
  `show` (`info`), `check`.
- Terminal banner with NO_COLOR support.
- TOML configuration with defaults and user overrides.
- Installed-package inventory and dependency consistency check.
- GitHub Actions CI on Linux, Windows and macOS (Python 3.11-3.13).

### Not yet implemented
- Package installation, dependency resolution, registry and security
  features are planned for later releases.
