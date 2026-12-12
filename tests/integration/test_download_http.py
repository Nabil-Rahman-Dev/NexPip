import hashlib
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from packaging.version import Version

from nexpip.installer.download import HashMismatchError, download_file
from nexpip.registry.simple import WHEEL, DistributionFile, RegistryError

BODY = b"fake wheel bytes " * 1000
GOOD = hashlib.sha256(BODY).hexdigest()
HITS = []


@pytest.fixture(scope="module")
def base_url():
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            HITS.append(self.path)
            if self.path != "/files/demo-1.0-py3-none-any.whl":
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Length", str(len(BODY)))
            self.end_headers()
            self.wfile.write(BODY)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("NEXPIP_CACHE_DIR", str(tmp_path / "cache"))
    HITS.clear()


def make_item(url, sha256=GOOD, filename="demo-1.0-py3-none-any.whl"):
    return DistributionFile(
        filename=filename,
        url=url,
        kind=WHEEL,
        version=Version("1.0"),
        sha256=sha256,
        requires_python=None,
        yanked=False,
    )


def test_download_and_cache_reuse(base_url):
    item = make_item(base_url + "/files/demo-1.0-py3-none-any.whl")
    path = download_file(item)
    assert path.read_bytes() == BODY
    assert "artifacts" in path.parts
    assert download_file(item) == path
    assert len(HITS) == 1


def test_hash_mismatch_leaves_nothing_behind(base_url, tmp_path):
    item = make_item(base_url + "/files/demo-1.0-py3-none-any.whl", sha256="00" * 32)
    with pytest.raises(HashMismatchError):
        download_file(item)
    leftovers = [p for p in (tmp_path / "cache").rglob("*") if p.is_file()]
    assert leftovers == []


def test_corrupted_cache_is_redownloaded(base_url):
    item = make_item(base_url + "/files/demo-1.0-py3-none-any.whl")
    path = download_file(item)
    path.write_bytes(b"corrupted")
    assert download_file(item).read_bytes() == BODY
    assert len(HITS) == 2


def test_missing_hash_refused(base_url):
    item = make_item(base_url + "/files/demo-1.0-py3-none-any.whl", sha256=None)
    with pytest.raises(RegistryError):
        download_file(item)
    assert HITS == []


@pytest.mark.parametrize("name", ["../evil-1.0-py3-none-any.whl", "a\\b.whl", ".hidden.whl"])
def test_unsafe_filename_refused(base_url, name):
    with pytest.raises(RegistryError):
        download_file(make_item(base_url + "/files/x", filename=name))
    assert HITS == []


def test_size_limit(base_url):
    item = make_item(base_url + "/files/demo-1.0-py3-none-any.whl")
    with pytest.raises(RegistryError):
        download_file(item, max_bytes=100)


def test_http_error_and_insecure_url(base_url):
    with pytest.raises(RegistryError):
        download_file(make_item(base_url + "/files/missing.whl"))
    with pytest.raises(RegistryError):
        download_file(make_item("http://example.com/x.whl"))
