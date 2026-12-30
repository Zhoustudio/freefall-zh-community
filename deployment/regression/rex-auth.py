"""Offline mock peer: no real Freefall, credentials or actions."""
import importlib.util
import contextlib
import io
import json
import os
from pathlib import Path
import socket
import tempfile
import threading
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("rex040", Path(__file__).resolve().parents[1] / "rex-006.py")
rex = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rex)
FAKE = "ab" * 32

class RexAuthTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        root.chmod(0o700)
        self.sock = root / "control.sock"
        self.token = self.sock.with_suffix(".token")
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.addCleanup(self.server.close)
        self.server.bind(str(self.sock))
        self.sock.chmod(0o600)
        self.server.listen()
        self.server.settimeout(2)
        self.token.write_text(FAKE + "\n")
        self.token.chmod(0o600)
        self.patch = patch.object(rex, "SOCK", self.sock)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def test_auth_token_on_one_request(self):
        seen = []
        def peer():
            conn, _ = self.server.accept()
            with conn:
                with conn.makefile("rb") as f:
                    seen.append(json.loads(f.readline()))
                conn.sendall(b'{"value":[{"task_id":1}]}\n')
        t = threading.Thread(target=peer)
        t.start()
        try:
            self.assertEqual(rex.tasks(), [{"task_id": 1}])
        finally:
            t.join(3)
        self.assertEqual(seen, [{"op": "tasks", "token": FAKE}])

    def refused_before_connect(self):
        with self.assertRaises(rex.ControlError):
            rex.tasks()
        self.server.settimeout(.05)
        with self.assertRaises(socket.timeout):
            self.server.accept()

    def test_missing_token(self):
        self.token.unlink()
        self.refused_before_connect()

    def test_bad_token(self):
        self.token.write_text("not-a-token")
        self.refused_before_connect()

    def test_shared_token(self):
        self.token.chmod(0o644)
        self.refused_before_connect()

    def test_symlink_token(self):
        replacement = self.token.with_name("other")
        self.token.rename(replacement)
        self.token.symlink_to(replacement)
        self.refused_before_connect()

    def test_fifo_token(self):
        self.token.unlink()
        os.mkfifo(self.token, 0o600)
        self.refused_before_connect()

    def test_shared_socket(self):
        self.sock.chmod(0o666)
        self.refused_before_connect()

    def test_manual_outcome_not_presented_as_success(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rex.show_status({"outcome":"completed", "receipt_status":"manual", "report":"未经核验"})
        self.assertIn("手动标记完成（未经核验）", buf.getvalue())
        self.assertNotIn("状态： 已完成", buf.getvalue())

if __name__ == "__main__":
    unittest.main(verbosity=2)
