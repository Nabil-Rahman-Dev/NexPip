# NexPip

A modern Python package manager written in Python. NexPip resolves
dependencies, downloads wheels with mandatory SHA-256 verification and
installs them into your virtual environment.

**Status: alpha (initial development).** It works for pure-Python and
platform wheels, but many things are not built yet (see below). Do not rely on
it for production environments.

Founder & Lead Developer: Nabil Rahman  
License: Apache-2.0

## Install

```
pip install nexpip
nexpip --version
```

Requires Python 3.11 or newer.

## Usage

Always work inside a virtual environment. NexPip refuses to change packages
outside one unless you pass `--system`.

```
nexpip install requests              # resolve, verify, install
nexpip install -r requirements.txt   # from a requirements file
nexpip install requests --dry-run    # show the plan, change nothing
nexpip install "idna<3.20" --upgrade # allow replacing installed versions
nexpip update requests               # newest compatible release
nexpip upgrade --dry-run             # preview upgrading everything
nexpip uninstall requests -y
nexpip autoremove                    # remove dependencies nothing needs
nexpip list | freeze | show NAME | check
nexpip cache info | clear | purge
nexpip doctor | config
nexpip audit [--lock FILE] [--json]  # known vulnerabilities (OSV database)
nexpip build . -o dist               # wheel from a project folder or source archive
nexpip hash FILE [--check DIGEST]    # sha256 (default), sha384, sha512
nexpip export [--top-level] -o requirements.txt
```

### Reproducible installs

```
nexpip lock requests -o nexpip.lock  # pin exact wheels with SHA-256 hashes
nexpip sync -f nexpip.lock           # install exactly what the lock lists
```

A lock file is resolved for the platform and Python version it was created
on. `sync` refuses any file whose hash on the index differs from the lock.
`autoremove` only removes packages that NexPip itself installed as
dependencies; packages installed by other tools are never touched, and
`export --top-level` cannot tell which of those you asked for.

Diagnostics: `nexpip versions NAME`, `nexpip requires NAME`,
`nexpip resolve REQ...`, `nexpip download REQ...`.

## What it does today

- `nexpip audit` asks the public OSV database (api.osv.dev) about the packages
  you have installed or locked. Package names and versions are sent to that
  service; set `[security] osv_url` in the config to use another one. It reports
  only KNOWN vulnerabilities: a clean result is not proof that a package is
  safe. Exit codes: 0 clean, 1 findings, 2 the check itself failed.

- Dependency resolution with backtracking (resolvelib), preferring versions
  you already have installed.
- PEP 503 / PEP 691 index client and PEP 658 metadata.
- Downloads are refused when the index gives no SHA-256 hash, and deleted when
  the hash does not match.
- Wheel installation through the PyPA `installer` library, with path checks.
- Uninstall driven by the installed `RECORD`; files outside the environment
  are never touched.
- Replacing a package is refused when it would break another installed one.
- Tested on Android (Termux), with unit tests running on Linux, macOS and
  Windows in CI.

## Not implemented yet

- Installing source distributions (sdist): `nexpip build` can build a wheel from a
  source archive, but `install` does not do that automatically yet.
- Extras (`package[extra]`) are ignored.
- The NexPip registry, publishing, signatures, audit and scanning commands.
- Rolling back a failed multi-package change (the error says what changed).
- Package search (PyPI offers no search API).

## Development

```
git clone https://github.com/Nabil-Rahman-Dev/NexPip.git
cd NexPip
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
```

See `CONTRIBUTING.md`, `SECURITY.md` and `CHANGELOG.md`.
