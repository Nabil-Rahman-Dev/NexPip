# Changelog

All notable changes to NexPip are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/) and the
project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- `build SOURCE [-o DIR] [--sdist] [-y]` builds a wheel (or sdist) from a source
  archive or project folder in an isolated environment (PEP 517 via
  `pyproject_hooks`). Build requirements are installed with NexPip's verified
  downloads, archives are extracted safely, and build code receives only a
  minimal environment (no tokens or other secrets). Build code can still do
  anything the current user can do; this is not a sandbox.

## [0.3.0] - 2026-12-15

### Added
- `autoremove`: removes dependencies that NexPip installed and nothing needs any
  more. NexPip now records why a package was installed (`REQUESTED` and
  `NEXPIP_REASON` in `.dist-info`); packages without a marker are never removed.
- `uninstall` tells you when dependencies are no longer needed.
- `hash FILE [--algorithm sha256|sha384|sha512] [--check DIGEST]`.
- `export [-o FILE] [--top-level] [--force]` writes requirements.txt format.
- `audit [--lock FILE] [--json]` checks packages against the OSV database of known
  vulnerabilities (new `[security] osv_url` setting).
- `lock` writes exact wheels with SHA-256 hashes to `nexpip.lock`; `sync` installs
  exactly that and refuses files whose hash changed on the index.

## [0.2.0] - 2026-12-13

### Added
- `install` with dependency resolution, SHA-256 verified downloads and wheel
  installation (PyPA `installer`), `--dry-run`, `--pre`, `-r requirements.txt`
  and `--upgrade`.
- `uninstall` (RECORD based, never touches files outside the environment).
- `update PACKAGE` and `upgrade` (all installed packages, never downgrades).
- `cache info`, `cache clear`, `cache purge`.
- Simple Repository API client (PEP 503 / PEP 691), PEP 658 metadata,
  `versions`, `requires`, `resolve` and `download` helper commands.
- Installed versions are preferred during resolution unless upgrading.

### Release
- PyPI metadata, tag-triggered publishing through GitHub Actions Trusted
  Publishing (TestPyPI rehearsal via manual run).

### Safety
- Changes are refused outside a virtual environment unless `--system` is given.
- NexPip never uninstalls or replaces itself; replacements that would break
  other installed packages are refused.

## [0.1.0] - 2026-12-12

### Added
- Project foundation: `src/` layout, hatchling build, Apache-2.0 license.
- CLI: `--version`, `config`, `doctor`, `list` (`ls`), `freeze`,
  `show` (`info`), `check`.
- Terminal banner with NO_COLOR support.
- TOML configuration with defaults and user overrides.
- Installed-package inventory and dependency consistency check.
- GitHub Actions CI on Linux, Windows and macOS (Python 3.11-3.13).
