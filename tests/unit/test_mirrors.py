"""安装器镜像测速：小范围探测、排序、URL 列表解析。"""
from __future__ import annotations

import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from aiflow.tools import mirrors


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        if self.path.startswith("/slow"):
            time.sleep(0.3)
        body = b"x" * 4096
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        pass


def _free_port() -> int:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def _serve():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def test_normalize_urls_flattens_and_dedupes():
    assert mirrors.normalize_urls(
        ["https://a/x.tar.gz, https://b/y.tar.gz", "https://a/x.tar.gz"]
    ) == ["https://a/x.tar.gz", "https://b/y.tar.gz"]
    assert mirrors.normalize_urls("") == []
    assert mirrors.normalize_urls(None) == []


def test_probe_url_reports_reachable_and_dead():
    server, base = _serve()
    try:
        ok = mirrors.probe_url(f"{base}/fast.tar.gz", timeout=2)
        assert ok["ok"] is True and ok["error"] == ""
        assert ok["latency_ms"] is not None and ok["latency_ms"] >= 0

        dead = mirrors.probe_url(f"http://127.0.0.1:{_free_port()}/x", timeout=1)
        assert dead["ok"] is False and dead["error"]

        bad = mirrors.probe_url("ftp://example.test/x", timeout=1)
        assert bad["ok"] is False and "scheme" in bad["error"]
    finally:
        server.shutdown()
        server.server_close()


def test_rank_urls_prefers_faster_reachable_candidate():
    server, base = _serve()
    try:
        ranked, probes = mirrors.rank_urls(
            [f"{base}/slow.tar.gz", f"{base}/fast.tar.gz"], timeout=2
        )
        assert ranked[0] == f"{base}/fast.tar.gz"
        assert len(probes) == 2
        assert all(p["ok"] for p in probes)
    finally:
        server.shutdown()
        server.server_close()


def test_rank_urls_returns_empty_when_all_dead():
    dead = f"http://127.0.0.1:{_free_port()}/x"
    ranked, probes = mirrors.rank_urls([dead], timeout=1)
    assert ranked == []
    assert probes[0]["ok"] is False