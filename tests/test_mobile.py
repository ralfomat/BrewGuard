import base64
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1] / "firmware")] + sys.path):
    from admin import Invalid
    from user_manager import UserManager
    from mobile_api import API
    import module_update
    from wireless import parse


class MobileTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(d.name)
        self.clock = 0
        self.users = UserManager()
        Path("users.txt").write_text("0,5,admin\n7,9,user\n")
        self.users.load_users()
        self.app = SimpleNamespace(users=self.users, brew_time=30)
        self.api = self.restart()
        self.token = "b" * 64
        self.assertTrue(self.call("pair", code=self.api.open_pairing())["ok"])

    def restart(self):
        return API(self.app, "Lab", "test", lambda: self.clock, lambda a, b: a - b)

    def call(self, op, **args):
        r = dict(v=1, op=op, token=self.token)
        if op not in ("pair", "status"):
            r["rev"] = self.api.rev
        r.update(args)
        return self.api.handle(r)

    def test_credentials_pair_limit_and_revoke(self):
        self.assertEqual(self.api.handle({})["error"], "version")
        for op in ("status", "users", "resetAll"):
            self.assertEqual(self.call(op, token="d" * 64)["error"], "auth")
        self.assertNotIn(self.token, Path("phones.json").read_text())
        self.assertTrue(self.call("revoke")["ok"])
        self.api = self.restart()
        self.assertEqual(self.call("status")["error"], "auth")
        pin = self.api.open_pairing()
        self.clock += 60000
        self.assertEqual(self.call("pair", code=pin)["error"], "auth")
        for _ in range(4):
            self.call("status")
        self.assertEqual(self.call("status")["error"], "limited")

    def test_migration_restart_rollback_and_invalid_names(self):
        self.assertEqual(self.call("status")["data"]["total"], 14)
        name = "Zoë, 李 ☕"
        self.assertTrue(self.call("edit", id="7", name=name, role="admin")["ok"])
        self.users.load_users()
        self.assertEqual(self.users.get_user(7).name, name)
        self.assertEqual(self.users.get_user(7).coffee_count, 9)
        self.assertEqual(self.call("status")["data"]["admins"], 2)
        with patch.object(os, "replace", side_effect=OSError()):
            self.assertEqual(self.call("delete", id="7", confirm=True)["error"], "storage")
        self.assertEqual(self.users.get_user(7).name, name)
        for bad in ("A\nB", "X" * 65, None):
            self.assertEqual(self.call("edit", id="7", role="user", name=bad)["error"], "name")
        Path("users.txt.tmp").write_text("partial")
        self.users.load_users()
        self.assertEqual(self.users.get_user(7).name, name)
        Path("users.txt").write_text("7,9,user,v2:zz\n")
        with self.assertRaises(OSError):
            self.users.load_users()

    def test_admin_invariants_and_stale_retry(self):
        with self.assertRaises(Invalid):
            self.api.admin.change("user", "resetAll", confirm=True)
        self.assertEqual(self.call("delete", id="0", confirm=True)["error"], "last_admin")
        self.assertEqual(self.call("resetAll", confirm=1)["error"], "confirmation")
        old = self.api.rev
        self.assertTrue(self.call("reset", id="7", confirm=True)["ok"])
        self.assertEqual(self.call("status")["data"]["total"], 5)
        self.users.record_brew(self.users.get_user(7))
        for _ in range(2):
            self.assertEqual(self.call("reset", id="7", confirm=True, rev=old)["error"], "conflict")
            self.api = self.restart()
        self.assertEqual(self.users.get_user(7).coffee_count, 1)
        self.assertTrue(self.call("resetAll", confirm=True)["ok"])
        self.assertEqual(self.call("status")["data"]["total"], 0)

    def test_enrollment_owner_cancel_timeout_duplicate(self):
        self.api.local = True
        self.assertEqual(self.call("start")["error"], "busy")
        self.api.local = False
        other = "e" * 64
        self.call("pair", token=other, code=self.api.open_pairing())
        self.call("start")
        self.assertEqual(self.call("cancel", token=other)["error"], "busy")
        self.api.card(0)
        self.assertEqual(self.call("status")["data"]["enrollment"], "duplicate")
        self.assertTrue(self.call("cancel")["ok"])
        self.call("start")
        self.clock += 60001
        self.assertEqual(self.call("status")["data"]["enrollment"], "idle")
        uid = (1 << 80) - 1
        self.call("start")
        self.api.card(uid)
        self.assertTrue(self.call("create", id=str(uid), name="Ada", role="user")["ok"])
        self.assertEqual(self.call("users", offset=2)["data"]["items"][0]["id"], str(uid))

    def test_schema_duration_and_frames(self):
        for bad in (True, 1.5, 0, 256, "1"):
            self.assertEqual(self.call("duration", seconds=bad)["error"], "duration")
        self.assertTrue(self.call("duration", seconds=255)["ok"])
        self.assertEqual(Path("brew_time.txt").read_text(), "255")
        for raw in (b"[]", b'{"a":[1]}', b'{"a":{}', b"bad"):
            with self.assertRaises(ValueError):
                parse(raw)
        for duplicate in (b'{"op":"a","op":"b"}', b'{"a":1,"\\u0061":2}'):
            with self.assertRaises(ValueError):
                parse(duplicate)
        self.assertEqual(parse(b'{"a":"b:c"}'), {"a": "b:c"})
        self.assertEqual(parse(b'{"name":"[}]"}')["name"], "[}]")
        self.assertEqual(self.call("status", extra=0)["error"], "invalid")
        self.assertEqual(self.call("brew")["error"], "unknown")

    def test_phone_list_aliases_revoke_and_legacy_migration(self):
        path = Path("phones.json")
        path.write_text(json.dumps(list(self.api.clients)))
        self.api = self.restart()
        other = "e" * 64
        self.call("pair", token=other, code=self.api.open_pairing())
        phones = self.call("status")["data"]["phones"]
        self.assertEqual(len(phones), 2)
        self.assertNotIn(next(iter(self.api.clients)), json.dumps(phones))
        current = next(p["id"] for p in phones if p["current"])
        second = next(p["id"] for p in phones if not p["current"])
        self.assertTrue(self.call("phoneName", phone=second, name="Küche ☕")["ok"])
        self.api = self.restart()
        self.assertIn("Küche ☕", self.api.clients.values())
        self.assertFalse(self.call("removePhone", phone=second, confirm=1)["ok"])
        self.assertFalse(self.call("removePhone", phone=current, confirm=True)["ok"])
        self.assertTrue(self.call("removePhone", phone=second, confirm=True)["ok"])
        self.api = self.restart()
        self.assertEqual(self.call("status", token=other)["error"], "auth")
        self.assertTrue(self.call("status")["ok"])

    def test_restore_transaction(self):
        self.assertTrue(self.call("restoreStart", count=1, seconds=17)["ok"])
        self.assertTrue(self.call("restoreRow", offset=0, id="0", role="admin",
                                  name="Zoë ☕", count=42)["ok"])
        self.assertEqual(self.users.get_user(0).coffee_count, 5)
        self.assertFalse(self.call("restoreCommit", confirm=1)["ok"])
        self.assertTrue(self.call("restoreCommit", confirm=True)["ok"])
        self.assertEqual(self.app.brew_time, 17)
        self.users.load_users()
        self.assertEqual(self.users.get_user(0).name, "Zoë ☕")
        self.assertEqual(self.users.get_user(0).coffee_count, 42)
        self.assertIsNone(self.users.get_user(7))
        self.assertEqual(Path("brew_time.txt").read_text(), "17")

    def test_restore_lock_cancel_expiry_and_validation(self):
        other = "f" * 64
        self.call("pair", token=other, code=self.api.open_pairing())
        self.assertFalse(self.call("restoreStart", count=257, seconds=1)["ok"])
        self.call("restoreStart", count=2, seconds=10)
        self.assertEqual(self.call("duration", seconds=42)["error"], "busy")
        self.assertEqual(self.call("restoreCancel", token=other)["error"], "busy")
        self.assertEqual(self.call("restoreCommit", confirm=True)["error"], "conflict")
        row = dict(offset=0, id="1", role="admin", name="", count=0)
        for changes in (dict(offset=1), dict(count=True), dict(count=-1), dict(role="owner"),
                        dict(id="01"), dict(id=str(1 << 80)), dict(name="x\n")):
            self.assertFalse(self.call("restoreRow", **dict(row, **changes))["ok"])
        self.assertTrue(self.call("restoreRow", **row)["ok"])
        self.assertFalse(self.call("restoreRow", **dict(row, offset=1))["ok"])
        self.call("restoreRow", **dict(row, offset=1, id="2"))
        self.assertEqual(self.call("restoreCommit", confirm=True)["error"], "last_admin")
        self.assertTrue(self.call("restoreCancel")["ok"])
        self.call("restoreStart", count=1, seconds=10)
        self.clock += 60001
        self.assertEqual(self.call("restoreCommit", confirm=True)["error"], "conflict")
        self.assertEqual(self.call("restoreCommit", confirm=True)["error"], "expired")
        self.assertEqual(Path("users.txt").read_text(), "0,5,admin\n7,9,user\n")

    def test_power_loss_during_each_restore_rename(self):
        from storage import recover_restore
        original = os.replace
        for fail in range(1, 6):
            with self.subTest(fail=fail), tempfile.TemporaryDirectory() as folder:
                before = os.getcwd()
                try:
                    os.chdir(folder)
                    Path("users.txt").write_text("0,5,admin\n")
                    Path("brew_time.txt").write_text("30")
                    self.api = self.restart()
                    self.call("pair", code=self.api.open_pairing())
                    self.call("restoreStart", count=1, seconds=15)
                    self.call("restoreRow", offset=0, id="0", role="admin", name="", count=8)
                    calls = []
                    def fail_at(src, dst):
                        calls.append(src)
                        if len(calls) == fail:
                            raise OSError("power cut")
                        original(src, dst)
                    with patch.object(os, "replace", side_effect=fail_at):
                        self.assertEqual(self.call("restoreCommit", confirm=True)["error"], "storage")
                    self.assertEqual(self.call("status")["error"], "storage")
                    recover_restore()
                    recover_restore()
                    self.assertEqual(Path("brew_time.txt").read_text(), "30" if fail <= 3 else "15")
                    self.assertEqual(Path("users.txt").read_text(),
                                     "0,5,admin\n" if fail <= 3 else "0,8,admin\n")
                finally:
                    os.chdir(before)

    def test_only_approved_module_can_be_replaced(self):
        data = b"# test module"
        sha = hashlib.sha256(data).hexdigest()
        path = Path("menu.py")
        path.write_bytes(b"old")
        Path("approved.json").write_text(json.dumps(dict(file="menu.py", size=len(data), sha256=sha)))
        def upload(chunk, offset=0):
            return self.call("upload", digest=sha, confirm=True, offset=offset,
                             chunk=base64.b64encode(chunk).decode())
        self.assertEqual(upload(b"x" * len(data))["error"], "digest")
        self.assertEqual(path.read_bytes(), b"old")
        self.assertFalse(upload(data[:3])["data"]["installed"])
        self.assertEqual(path.read_bytes(), b"old")
        self.assertTrue(upload(data[3:], 3)["data"]["installed"])
        self.assertEqual(path.read_bytes(), data)
        self.assertFalse(Path("approved.json").exists())
