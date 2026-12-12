import hashlib
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from nexpip.cli.main import main


def meta_text(version):
    return (
        "Metadata-Version: 2.1\nName: demo\nVersion: " + version + "\n"
        "Requires-Python: >=3.8\nRequires-Dist: requests>=2.0\n"
        'Requires-Dist: colorama; sys_platform == "nonexistent-os"\n'
    ).encode()


def entry(version, sha=None):
    name = f"demo-{version}-py3-none-any.whl"
    return {
        "filename": name,
        "url": f"/files/{name}",
        "hashes": {},
        "core-metadata": {"sha256": sha} if sha else True,
    }


def good(version):
    return entry(version, hashlib.sha256(meta_text(version)).hexdigest())


def page(name, *files):
    body = json.dumps({"name": name, "files": list(files)}).encode()
    return ("application/vnd.pypi.simple.v1+json", body)


def build_routes():
    routes = {
        "/simple/demo/": page("demo", good("1.0.0"), good("1.1.0"), good("2.0.0rc1")),
        "/simple/badhash/": page("badhash", entry("1.0.0", "00" * 32)),
        "/simple/nometa/": page(
            "nometa",
            {
                "filename": "demo-1.0.0-py3-none-any.whl",
                "url": "/files/demo-1.0.0-py3-none-any.whl",
                "hashes": {},
            },
        ),
    }
    for version in ("1.0.0", "1.1.0", "2.0.0rc1"):
        path = f"/files/demo-{version}-py3-none-any.whl.metadata"
        routes[path] = ("text/plain", meta_text(version))
    return routes


@pytest.fixture(scope="module")
def index_url():
    routes = build_routes()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            route = routes.get(self.path)
            if route is None:
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            content_type, body = route
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}/simple/"
    server.shutdown()
    server.server_close()


@pytest.fixture(autouse=True)
def configured(index_url, tmp_path, monkeypatch):
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    (cfg / "config.toml").write_text(f'[registry]\npypi_url = "{index_url}"\n')
    monkeypatch.setenv("NEXPIP_CONFIG_DIR", str(cfg))


def test_requires_picks_latest_stable(capsys):
    assert main(["requires", "demo"]) == 0
    out = capsys.readouterr().out
    assert "Version        : 1.1.0" in out
    assert "Requires (1):" in out
    assert "requests>=2.0" in out
    assert "colorama" not in out


def test_requires_pre(capsys):
    assert main(["requires", "demo", "--pre"]) == 0
    assert "Version        : 2.0.0rc1" in capsys.readouterr().out


def test_requires_explicit_version(capsys):
    assert main(["requires", "demo", "--version", "1.0.0"]) == 0
    assert "Version        : 1.0.0" in capsys.readouterr().out


def test_requires_invalid_version(capsys):
    assert main(["requires", "demo", "--version", "not-a-version"]) == 1
    assert "invalid version" in capsys.readouterr().err


def test_requires_hash_mismatch(capsys):
    assert main(["requires", "badhash"]) == 1
    assert "hash mismatch" in capsys.readouterr().err


def test_requires_no_metadata_file(capsys):
    assert main(["requires", "nometa"]) == 1
    assert "no separate metadata" in capsys.readouterr().err


def test_requires_unknown_package(capsys):
    assert main(["requires", "missing"]) == 1
    assert "not found" in capsys.readouterr().err
