"""The ``audit`` subcommand."""

from __future__ import annotations

import argparse
import json
import sys
from urllib.parse import urlparse

from nexpip.config.settings import ConfigError, load_config
from nexpip.core.lockfile import LockfileError, read_lockfile
from nexpip.environment.inventory import list_installed
from nexpip.security.osv import OsvClient, OsvError, PackageFindings

CAVEAT = (
    "Note: this only checks a public database of KNOWN vulnerabilities. "
    "No findings does not mean a package is safe."
)


def _plural(count: int, word: str, many: str | None = None) -> str:
    if count == 1:
        return f"{count} {word}"
    return f"{count} {many or word + 's'}"


def _print_report(findings: list[PackageFindings]) -> int:
    total = 0
    for item in findings:
        if not item.vulns:
            continue
        print(f"{item.name} {item.version}")
        for vuln in item.vulns:
            total += 1
            extra = f" ({', '.join(vuln.aliases)})" if vuln.aliases else ""
            level = f" [{vuln.severity}]" if vuln.severity else ""
            print(f"  {vuln.id}{extra}{level}")
            print(f"    {vuln.summary}")
            fix = vuln.next_fix(item.version)
            print(f"    Fixed in: {fix}" if fix else "    Fixed in: no newer fixed version listed")
    affected = sum(1 for item in findings if item.vulns)
    found = _plural(total, "known vulnerability", "known vulnerabilities")
    print(f"\nFound {found} in {_plural(affected, 'package')}.")
    return total


def _json_report(findings: list[PackageFindings], checked: int) -> str:
    vulnerable = [
        {
            "name": item.name,
            "version": item.version,
            "vulnerabilities": [
                {
                    "id": v.id,
                    "aliases": list(v.aliases),
                    "summary": v.summary,
                    "severity": v.severity,
                    "fixed_in": list(v.fixed_in),
                    "next_fix": v.next_fix(item.version),
                }
                for v in item.vulns
            ],
        }
        for item in findings
        if item.vulns
    ]
    return json.dumps({"packages_checked": checked, "vulnerable": vulnerable}, indent=2)


def cmd_audit(args: argparse.Namespace) -> int:
    """Check installed (or locked) packages against the OSV database."""
    try:
        if args.lock:
            lock = read_lockfile(args.lock)
            packages = [(pkg.name, pkg.version) for pkg in lock.packages]
        else:
            packages = [(pkg.name, pkg.version) for pkg in list_installed()]
        config = load_config()
        base_url = config["security"]["osv_url"]
        timeout = float(config["network"]["timeout"])
    except (LockfileError, ConfigError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not packages:
        print("No packages to check.")
        return 0

    host = urlparse(base_url).netloc or base_url
    print(
        f"Checking {_plural(len(packages), 'package')} against OSV ({host}); "
        "package names and versions are sent to that service...",
        file=sys.stderr,
    )
    try:
        findings = OsvClient(base_url, timeout).query(packages)
    except OsvError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(_json_report(findings, len(packages)))
        return 1 if any(item.vulns for item in findings) else 0
    total = _print_report(findings) if any(item.vulns for item in findings) else 0
    if total == 0:
        print(f"No known vulnerabilities found in {_plural(len(packages), 'package')}.")
    print(CAVEAT)
    return 1 if total else 0
