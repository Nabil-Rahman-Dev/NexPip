import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from nexpip.security.osv import (
    BATCH_SIZE,
    OsvClient,
    OsvError,
    Vulnerability,
    merge_duplicates,
    parse_vulnerability,
)

RECORD = {
    "id": "GHSA-aaaa-bbbb-cccc",
    "aliases": ["CVE-2024-0001"],
    "summary": "Header leak",
    "database_specific": {"severity": "high"},
    "affected": [
        {
            "package": {"name": "Requests", "ecosystem": "PyPI"},
            "ranges": [
                {"type": "ECOSYSTEM",
                 "events": [{"introduced": "0"}, {"fixed": "2.31.0"}, {"fixed": "2.32.0"}]}
            ],
        },
        {
            "package": {"name": "other", "ecosystem": "PyPI"},
            "ranges": [{"type": "ECOSYSTEM", "events": [{"fixed": "9.9"}]}],
        },
    ],
}


def test_parse_record():
    vuln = parse_vulnerability(RECORD["id"], RECORD, "requests")
    assert vuln.aliases == ("CVE-2024-0001",)
    assert vuln.summary == "Header leak"
    assert vuln.severity == "HIGH"
    assert vuln.fixed_in == ("2.31.0", "2.32.0")


def test_withdrawn_record_is_skipped():
    assert parse_vulnerability("X", {"id": "X", "withdrawn": "2024-01-01"}, "p") is None


def test_missing_record_keeps_the_id():
    vuln = parse_vulnerability("X-1", None, "p")
    assert vuln.id == "X-1" and "unavailable" in vuln.summary


def test_summary_falls_back_to_details():
    vuln = parse_vulnerability("X", {"details": "first line\nsecond"}, "p")
    assert vuln.summary == "first line"
    assert parse_vulnerability("X", {}, "p").summary == "(no description)"


def test_next_fix_picks_smallest_newer_version():
    vuln = Vulnerability("X", (), "s", "", ("1.0", "2.31.0", "2.32.0", "bad"))
    assert vuln.next_fix("2.0") == "2.31.0"
    assert vuln.next_fix("2.31.0") == "2.32.0"
    assert vuln.next_fix("3.0") is None
    assert vuln.next_fix("not a version") is None


def test_insecure_url_refused_before_any_request():
    with pytest.raises(OsvError):
        OsvClient("http://example.com").query([("requests", "1.0")])


class FakeOsv:
    """Local stand-in for api.osv.dev."""

    def __init__(self):
        self.batch_ids = {}      # (name, version) -> list of ids in the first answer
        self.page_ids = {}       # (name, version) -> list of ids on page two
        self.records = {}        # id -> record
        self.calls = []
        self.fail_with = None
        self.garbage = False


@pytest.fixture
def osv():
    state = FakeOsv()

    class Handler(BaseHTTPRequestHandler):
        def _send(self, code, body):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0))
            payload = json.loads(self.rfile.read(length))
            state.calls.append((self.path, payload))
            if state.fail_with:
                return self._send(state.fail_with, {})
            if state.garbage:
                return self._send(200, b"not json at all")
            if self.path == "/v1/querybatch":
                results = []
                for query in payload["queries"]:
                    key = (query["package"]["name"], query["version"])
                    item = {}
                    ids = state.batch_ids.get(key, [])
                    if ids:
                        item["vulns"] = [{"id": i} for i in ids]
                    if key in state.page_ids:
                        item["next_page_token"] = "page2"
                    results.append(item)
                return self._send(200, {"results": results})
            if self.path == "/v1/query":
                key = (payload["package"]["name"], payload["version"])
                return self._send(200, {"vulns": [{"id": i} for i in state.page_ids[key]]})
            return self._send(404, {})

        def do_GET(self):
            state.calls.append((self.path, None))
            vuln_id = self.path.rsplit("/", 1)[-1]
            if vuln_id in state.records:
                return self._send(200, state.records[vuln_id])
            return self._send(404, {})

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    state.url = f"http://127.0.0.1:{server.server_address[1]}"
    yield state
    server.shutdown()
    server.server_close()


def test_finds_vulnerabilities(osv):
    osv.batch_ids[("requests", "2.30.0")] = ["GHSA-aaaa-bbbb-cccc"]
    osv.records["GHSA-aaaa-bbbb-cccc"] = RECORD
    findings = OsvClient(osv.url).query([("requests", "2.30.0"), ("clean", "1.0")])
    assert [f.name for f in findings] == ["requests", "clean"]
    assert findings[0].vulns[0].severity == "HIGH"
    assert findings[0].vulns[0].next_fix("2.30.0") == "2.31.0"
    assert findings[1].vulns == ()


def test_nothing_found(osv):
    findings = OsvClient(osv.url).query([("a", "1"), ("b", "2")])
    assert all(f.vulns == () for f in findings)
    assert all(path != "/v1/vulns" for path, _ in osv.calls)


def test_follows_pagination(osv):
    osv.batch_ids[("p", "1")] = ["ID-1"]
    osv.page_ids[("p", "1")] = ["ID-2"]
    osv.records["ID-1"] = {"id": "ID-1", "summary": "one"}
    osv.records["ID-2"] = {"id": "ID-2", "summary": "two"}
    findings = OsvClient(osv.url).query([("p", "1")])
    assert [v.id for v in findings[0].vulns] == ["ID-1", "ID-2"]


def test_withdrawn_and_unknown_records(osv):
    osv.batch_ids[("p", "1")] = ["OLD", "GONE", "REAL"]
    osv.records["OLD"] = {"id": "OLD", "withdrawn": "2024-01-01"}
    osv.records["REAL"] = {"id": "REAL", "summary": "real"}
    findings = OsvClient(osv.url).query([("p", "1")])
    assert [v.id for v in findings[0].vulns] == ["GONE", "REAL"]
    assert "unavailable" in findings[0].vulns[0].summary


def test_large_inputs_are_batched(osv):
    packages = [(f"pkg{i}", "1.0") for i in range(BATCH_SIZE + 5)]
    OsvClient(osv.url).query(packages)
    batches = [payload for path, payload in osv.calls if path == "/v1/querybatch"]
    assert [len(b["queries"]) for b in batches] == [BATCH_SIZE, 5]


def test_query_sends_pypi_ecosystem(osv):
    OsvClient(osv.url).query([("requests", "2.30.0")])
    payload = osv.calls[0][1]
    assert payload["queries"][0] == {
        "package": {"name": "requests", "ecosystem": "PyPI"},
        "version": "2.30.0",
    }


def test_http_error_and_garbage(osv):
    osv.fail_with = 500
    with pytest.raises(OsvError):
        OsvClient(osv.url).query([("a", "1")])
    osv.fail_with = None
    osv.garbage = True
    with pytest.raises(OsvError):
        OsvClient(osv.url).query([("a", "1")])


def test_unreachable_server():
    with pytest.raises(OsvError):
        OsvClient("http://127.0.0.1:1", timeout=2).query([("a", "1")])


def test_duplicate_reports_are_merged():
    ghsa = Vulnerability("GHSA-1", ("CVE-1", "PYSEC-1"), "Real summary", "MODERATE", ("26.2.0",))
    pysec = Vulnerability("PYSEC-1", ("CVE-1", "GHSA-1"), "Long text", "", ("26.2",))
    merged = merge_duplicates([pysec, ghsa])
    assert len(merged) == 1
    assert merged[0].id == "GHSA-1"
    assert merged[0].aliases == ("CVE-1", "PYSEC-1")
    assert merged[0].severity == "MODERATE"
    assert merged[0].summary == "Real summary"
    assert len(merged[0].fixed_in) == 1  # 26.2 and 26.2.0 are the same version


def test_unrelated_vulnerabilities_stay_separate():
    one = Vulnerability("GHSA-1", ("CVE-1",), "a", "", ())
    two = Vulnerability("GHSA-2", ("CVE-2",), "b", "", ())
    assert [v.id for v in merge_duplicates([two, one])] == ["GHSA-1", "GHSA-2"]


def test_merge_without_ghsa_uses_the_record_with_severity():
    a = Vulnerability("PYSEC-1", ("CVE-1",), "(no description)", "", ())
    b = Vulnerability("OSV-9", ("CVE-1",), "Useful text", "HIGH", ())
    merged = merge_duplicates([a, b])
    assert merged[0].id == "OSV-9"
    assert merged[0].aliases == ("CVE-1", "PYSEC-1")
    assert merged[0].summary == "Useful text"


def test_placeholder_summary_is_replaced_by_a_real_one():
    ghsa = Vulnerability("GHSA-1", ("PYSEC-1",), "(details unavailable)", "LOW", ())
    pysec = Vulnerability("PYSEC-1", ("GHSA-1",), "Real text", "", ())
    assert merge_duplicates([ghsa, pysec])[0].summary == "Real text"


def test_client_merges_duplicates_end_to_end(osv):
    osv.batch_ids[("pip", "1.0")] = ["GHSA-1", "PYSEC-1"]
    osv.records["GHSA-1"] = {
        "id": "GHSA-1", "aliases": ["PYSEC-1", "CVE-1"], "summary": "Issue",
        "database_specific": {"severity": "MODERATE"},
    }
    osv.records["PYSEC-1"] = {"id": "PYSEC-1", "aliases": ["GHSA-1", "CVE-1"], "details": "Long"}
    findings = OsvClient(osv.url).query([("pip", "1.0")])
    assert [v.id for v in findings[0].vulns] == ["GHSA-1"]
    assert findings[0].vulns[0].aliases == ("CVE-1", "PYSEC-1")
