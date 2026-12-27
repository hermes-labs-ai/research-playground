"""Offline tests of the source link check, against a server on this computer."""

import os
import re
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import check_urls

SCRIPT = Path(check_urls.__file__).resolve()
REPOSITORY = SCRIPT.parents[2]
FILES = {"/file": b"data", "/empty": b""}


class Server(BaseHTTPRequestHandler):
    def do_GET(self):
        body = FILES.get(self.path)
        self.send_response(404 if body is None else 200)
        self.send_header("Content-Length", str(len(body or b"")))
        self.end_headers()
        self.wfile.write(body or b"")

    def log_message(self, *args):
        pass


class CheckTest(unittest.TestCase):
    def setUp(self):
        server = HTTPServer(("127.0.0.1", 0), Server)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        self.base = f"http://127.0.0.1:{server.server_port}"

    def check(self, *paths):
        return subprocess.run([sys.executable, str(SCRIPT), *(self.base + path for path in paths)],
                              capture_output=True, text=True, timeout=60, check=False,
                              env={**os.environ, "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"})

    def test_available_file_passes(self):
        done = self.check("/file")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_404_fails_even_when_another_file_is_available(self):
        done = self.check("/missing", "/file")
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertIn("404", done.stdout)
        self.assertIn("1 of 2 files unavailable", done.stdout)

    def test_empty_file_fails(self):
        self.assertEqual(self.check("/empty").returncode, 1)


class ListTest(unittest.TestCase):
    def test_each_url_is_pinned_to_the_revision_its_example_uses(self):
        for url, used_by in check_urls.URLS.items():
            with self.subTest(url=url):
                (revision,) = re.findall(r"/([0-9a-f]{40})/", url)
                self.assertIn(revision, (REPOSITORY / used_by).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
