import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from nexpip.cli.main import main
from nexpip.registry.simple import (
    ProjectNotFoundError,
    RegistryError,
    fetch_project,
)

JSON_BODY = json.dumps(
    {
        "name": "demo",
        "files": [
            {
                "filename": "demo-1.0.0-py3-none-any.whl",
                "url": "/files/demo-1.0.0-py3-none-any.whl",
                "hashes": {"sha256": "aa" * 32},
            },
            {
                "filename": "demo-1.1.0.tar.gz",
                "url": "/files/demo-1.1.0.tar.gz",
                "hashes": {},
            },
        ],
    }
).encode()

HTML_BODY = (
    b'<html><body><a href="/files/old-0.5.tar.gz#sha256=cc">old-0.5.tar.gz</a>'
    b"</body></html>"
)

ROUTES = {
    "/simple/demo/": ("application/vnd.pypi.simple.v1+json", JSON_BODY),
    "/simple/old/": ("text/html; charset=utf-8", HTML_BODY),
    "/simple/broken/": ("application/vnd.pypi.simple.v1+json", b"{not json"),
}


@pytest.fixture(scope="module")
def index_url():
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            route = ROUTES.get(self.path)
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
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}/simple/"
    server.shutdown()
    server.server_close()


def test_fetch_json(index_url):
    index = fetch_project("demo", index_url)
    assert [str(v) for v in index.versions()] == ["1.0.0", "1.1.0"]
    assert index.files[0].url.startswith("http://127.0.0.1:")
    assert index.files[0].url.endswith("/files/demo-1.0.0-py3-none-any.whl")


def test_fetch_html(index_url):
    index = fetch_project("old", index_url)
    assert [str(v) for v in index.versions()] == ["0.5"]
    assert index.files[0].sha256 == "cc"


def test_not_found(index_url):
    with pytest.raises(ProjectNotFoundError):
        fetch_project("missing", index_url)


def test_invalid_json_raises(index_url):
    with pytest.raises(RegistryError):
        fetch_project("broken", index_url)


def test_unreachable_server_raises():
    with pytest.raises(RegistryError):
        fetch_project("demo", "http://127.0.0.1:1/simple/", timeout=2)


def test_versions_command(index_url, tmp_path, monkeypatch, capsys):
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    (cfg / "config.toml").write_text(f'[registry]\npypi_url = "{index_url}"\n')
    monkeypatch.setenv("NEXPIP_CONFIG_DIR", str(cfg))
    assert main(["versions", "demo"]) == 0
    out = capsys.readouterr().out
    assert "Package : demo" in out
    assert "Latest  : 1.1.0" in out
    assert "1 wheels, 1 source distributions" in out
    assert main(["versions", "missing"]) == 1
