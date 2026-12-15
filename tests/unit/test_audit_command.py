import json

import pytest

from nexpip.cli import audit_command
from nexpip.cli.main import main
from nexpip.config.settings import load_config
from nexpip.core.lockfile import LockedPackage, LockFile, render
from nexpip.environment.inventory import InstalledPackage
from nexpip.security.osv import OsvError, PackageFindings, Vulnerability

VULN = Vulnerability(
    "GHSA-aaaa", ("CVE-2024-1",), "Header leak", "HIGH", ("2.31.0", "2.32.0")
)
OTHER = Vulnerability("GHSA-bbbb", (), "Other issue", "", ())


@pytest.fixture
def env(monkeypatch, tmp_path):
    state = {"vulns": {}, "calls": [], "error": None}

    class FakeClient:
        def __init__(self, base_url, timeout=15.0):
            state["url"] = base_url
            state["timeout"] = timeout

        def query(self, packages):
            state["calls"].append(list(packages))
            if state["error"]:
                raise OsvError(state["error"])
            return [
                PackageFindings(n, v, tuple(state["vulns"].get(n, ()))) for n, v in packages
            ]

    monkeypatch.setenv("NEXPIP_CONFIG_DIR", str(tmp_path / "cfg"))
    monkeypatch.setattr(audit_command, "OsvClient", FakeClient)
    monkeypatch.setattr(
        audit_command,
        "list_installed",
        lambda: [InstalledPackage("requests", "2.30.0"), InstalledPackage("idna", "3.7")],
    )
    return state


def test_reports_findings_and_fails(env, capsys):
    env["vulns"]["requests"] = (VULN, OTHER)
    assert main(["audit"]) == 1
    out = capsys.readouterr().out
    assert "requests 2.30.0" in out
    assert "GHSA-aaaa (CVE-2024-1) [HIGH]" in out
    assert "Header leak" in out
    assert "Fixed in: 2.31.0" in out
    assert "Fixed in: no newer fixed version listed" in out
    assert "Found 2 known vulnerabilities in 1 package." in out
    assert "does not mean a package is safe" in out


def test_singular_wording(env, capsys):
    env["vulns"]["idna"] = (OTHER,)
    assert main(["audit"]) == 1
    assert "Found 1 known vulnerability in 1 package." in capsys.readouterr().out


def test_clean_run_succeeds_with_caveat(env, capsys):
    assert main(["audit"]) == 0
    out = capsys.readouterr().out
    assert "No known vulnerabilities found in 2 packages." in out
    assert "does not mean a package is safe" in out


def test_announces_what_is_sent(env, capsys):
    main(["audit"])
    err = capsys.readouterr().err
    assert "api.osv.dev" in err and "sent to that service" in err


def test_checks_a_lock_file(env, tmp_path, capsys):
    lock = LockFile(
        "https://i/simple/",
        (),
        (LockedPackage("flask", "3.0", "flask-3.0-py3-none-any.whl", "ab" * 32, True),),
    )
    path = tmp_path / "nexpip.lock"
    path.write_text(render(lock))
    assert main(["audit", "--lock", str(path)]) == 0
    assert env["calls"] == [[("flask", "3.0")]]


def test_json_output(env, capsys):
    env["vulns"]["requests"] = (VULN,)
    assert main(["audit", "--json"]) == 1
    data = json.loads(capsys.readouterr().out)
    assert data["packages_checked"] == 2
    entry = data["vulnerable"][0]
    assert entry["name"] == "requests"
    assert entry["vulnerabilities"][0]["next_fix"] == "2.31.0"
    assert entry["vulnerabilities"][0]["aliases"] == ["CVE-2024-1"]


def test_json_clean(env, capsys):
    assert main(["audit", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["vulnerable"] == []


def test_service_errors_exit_with_two(env, capsys):
    env["error"] = "cannot reach https://api.osv.dev"
    assert main(["audit"]) == 2
    assert "cannot reach" in capsys.readouterr().err


def test_bad_lock_file_exits_with_two(env, tmp_path, capsys):
    assert main(["audit", "--lock", str(tmp_path / "missing.lock")]) == 2
    assert "cannot read" in capsys.readouterr().err


def test_no_packages(env, monkeypatch, capsys):
    monkeypatch.setattr(audit_command, "list_installed", lambda: [])
    assert main(["audit"]) == 0
    assert "No packages to check." in capsys.readouterr().out
    assert env["calls"] == []


def test_service_url_is_configurable(env, tmp_path):
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    (cfg / "config.toml").write_text('[security]\nosv_url = "https://osv.internal.example"\n')
    assert main(["audit"]) == 0
    assert env["url"] == "https://osv.internal.example"


def test_default_service_url(env):
    assert load_config()["security"]["osv_url"] == "https://api.osv.dev"
