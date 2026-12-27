import contextlib
import io
from pathlib import Path
import runpy
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

from test_firmware import firmware


SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "diagnostics" / "setup_admin.py"


class AdminSetupTests(unittest.TestCase):
    def run_setup(self, path, card_id=1234, answer="YES"):
        elapsed = 0

        def sleep_ms(delay):
            nonlocal elapsed
            elapsed += delay

        reader = types.SimpleNamespace(read_card=lambda: card_id)
        reader_module = types.SimpleNamespace(RFIDReader=lambda: reader)
        stubs = {
            "rfid_reader": reader_module,
            "user_manager": types.SimpleNamespace(UserManager=firmware.UserManager),
            "utime": types.SimpleNamespace(
                sleep_ms=sleep_ms, ticks_diff=lambda a, b: a - b, ticks_ms=lambda: elapsed
            ),
        }
        with (patch.dict(sys.modules, stubs),
              patch.object(firmware.UserManager, "USERS_FILE", str(path)),
              patch("builtins.input", return_value=answer) as confirm,
              contextlib.redirect_stdout(io.StringIO()) as output):
            runpy.run_path(str(SCRIPT))["setup_admin"]()
        return confirm.call_count, elapsed, output.getvalue()

    def test_saves_first_admin_and_preserves_existing_users(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "users.txt"
            path.write_text("99,4,user\n")
            count, _, output = self.run_setup(path, card_id=0)
            self.assertEqual(count, 1)
            self.assertIn("Detected decimal tag ID: 0", output)
            self.assertEqual(path.read_text().splitlines(), ["99,4,user", "0,0,admin"])

    def test_preserves_existing_admin_and_registered_user(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "users.txt"
            for record in ("987,4,admin\n", "1234,4,user\n"):
                with self.subTest(role=record.split(",")[-1].strip()):
                    path.write_text(record)
                    count, _, _ = self.run_setup(path)
                    self.assertEqual(count, 0)
                    self.assertEqual(path.read_text(), record)

    def test_cancellation_and_timeout_leave_a_fresh_device_unchanged(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "users.txt"
            self.assertEqual(self.run_setup(path, answer="no")[0], 1)
            self.assertFalse(path.exists())
            count, elapsed, _ = self.run_setup(path, card_id=None)
            self.assertEqual((count, elapsed), (0, 30_000))
            self.assertFalse(path.exists())

    def test_invalid_user_file_stops_setup(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "users.txt"
            path.write_text("malformed\n")
            with self.assertRaises(OSError):
                self.run_setup(path)
            self.assertEqual(path.read_text(), "malformed\n")
