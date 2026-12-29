import base64
import hashlib
import json
import os
import runpy
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import zipfile

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1])] + sys.path):
    from tools.mobile import build_firmware as builder
    import module_update as update
    from mobile_api import API, digest
    from wireless import Listener, parse
    import slots


class FirmwarePackages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = builder.new_key()
        cls.files = builder.sources()
        cls.version, cls.image = builder.package(cls.key, cls.files)

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(directory.name)
        self.addCleanup(setattr, slots, "trial", None)
        slots.trial = None
        self.clock = 0
        self.token = "a" * 64
        self.app = SimpleNamespace(users=SimpleNamespace(users={}), brew_time=30)
        Path("users.txt").write_bytes(b"1,5,admin\n")
        Path(slots.PUBLIC_KEY).write_bytes(builder.public_bytes(self.key))
        self.start()

    def start(self):
        self.api = API(self.app, "Lab", self.version, lambda: self.clock, lambda a, b: a - b)
        self.api.clients[digest(self.token.encode())] = ""

    def call(self, op, **args):
        r = dict(v=1, op=op, token=self.token)
        if op != "status":
            r["rev"] = self.api.rev
        r.update(args)
        frame = json.dumps(r, separators=(",", ":")).encode()
        self.assertLessEqual(len(frame), 4608)
        return self.api.handle(parse(frame))

    def send(self, data, offset=0, **kwargs):
        args = dict(offset=offset, size=len(data), digest=data[-416:-384].hex(),
                    chunk=base64.b64encode(data[offset:offset + update.CHUNK]).decode(),
                    confirm=True)
        args.update(kwargs)
        return self.call("package", **args)

    def transfer(self, image):
        for offset in range(0, len(image), update.CHUNK):
            r = self.send(image, offset)
            if not r["ok"]:
                return r["error"]
            self.assertEqual(r["data"]["next"], min(offset + update.CHUNK, len(image)))
        self.assertEqual(r["data"]["pendingFirmware"], self.version)

    def test_complete_reinstall_and_next_slot_preserve_runtime_and_loader(self):
        Path("main.py").write_bytes(b"original")
        for target in ("fwA", "fwB", "fwA"):
            self.assertIsNone(self.transfer(self.image))
            self.assertEqual(self.call("status")["data"]["pendingFirmware"], self.version)
            self.assertEqual(self.send(self.image)["error"], "busy")
            self.assertEqual(slots.select(), target)
            self.assertFalse(Path(slots.PENDING).exists())
            for name in update.FILES:
                self.assertEqual((Path(target) / name).read_bytes(), self.files[name])
            slots.confirm(self.version)
            self.assertEqual(slots.select(), target)
            self.assertIsNone(slots.trial)
            self.start()
        self.assertEqual(Path("main.py").read_bytes(), b"original")
        self.assertEqual(Path("users.txt").read_bytes(), b"1,5,admin\n")

    def test_trial_failure_and_interrupted_promotion_use_previous_image(self):
        for previous in (None, "fwA"):
            if previous:
                Path(slots.ACTIVE).write_text(previous + " " + self.version)
            self.start()
            self.assertIsNone(self.transfer(self.image))
            self.assertNotEqual(slots.select(), previous)
            with self.assertRaises(ValueError):
                slots.confirm("wrong")
            with patch.object(slots, "replace", side_effect=OSError("interrupted")):
                with self.assertRaises(OSError):
                    slots.confirm(self.version)
            self.assertEqual(slots.select(), previous)
            self.assertIsNone(slots.trial)

    def test_staged_bytes_must_match_signature_even_after_flash_write(self):
        original = update.extract

        def corrupt(file, target, size):
            original(file, target, size)
            (Path(target) / "menu.py").write_bytes(b"damaged")

        with patch.object(update, "extract", corrupt):
            self.assertEqual(self.transfer(self.image), "digest")
        self.assertIsNone(slots.select())
        self.assertFalse(Path(update.TEMP).exists())

    def test_incomplete_upload_or_storage_failure_never_changes_active_code(self):
        Path(slots.ACTIVE).write_text("fwA " + self.version)
        self.assertTrue(self.send(self.image)["ok"])
        self.assertEqual(slots.select(), "fwA")
        self.start()
        with patch.object(update, "write_snapshot", side_effect=OSError("full")):
            self.assertEqual(self.transfer(self.image), "storage")
        self.assertFalse(Path(slots.PENDING).exists())
        self.assertEqual(slots.select(), "fwA")
        self.assertFalse(Path(update.TEMP).exists())

    def test_corruption_wrong_key_and_downgrade(self):
        bad = bytearray(self.image)
        bad[45] ^= 1
        self.assertEqual(self.transfer(bad), "digest")
        bad[-416:-384] = hashlib.sha256(bad[:-416]).digest()
        self.assertEqual(self.transfer(bad), "approval")
        self.assertEqual(self.transfer(self.image[:-1]), "digest")
        self.api.version = "999.999.999"
        self.assertEqual(self.transfer(self.image), "downgrade")
        Path(slots.PUBLIC_KEY).write_bytes(builder.public_bytes(builder.new_key()))
        self.assertEqual(self.transfer(self.image), "approval")
        Path(slots.PUBLIC_KEY).unlink()
        self.assertEqual(self.send(self.image)["error"], "approval")
        self.assertIsNone(slots.select())

    def test_owner_revision_confirmation_bounds_cancel_and_expiry(self):
        self.assertEqual(self.send(self.image, confirm=False)["error"], "confirmation")
        self.assertEqual(self.send(self.image, size=524289)["error"], "package")
        self.assertEqual(self.send(self.image, rev="old")["error"], "conflict")
        self.assertEqual(self.send(self.image, chunk="AA==")["error"], "package")
        self.assertTrue(self.send(self.image)["ok"])
        self.api.clients[digest(b"b" * 64)] = ""
        self.assertEqual(self.send(self.image, token="b" * 64)["error"], "busy")
        self.assertEqual(self.call("packageCancel", token="b" * 64)["error"], "busy")
        self.assertTrue(self.call("packageCancel")["ok"])
        self.assertFalse(Path(update.TEMP).exists())
        self.assertTrue(self.send(self.image)["ok"])
        self.assertEqual(self.send(self.image, 123)["error"], "conflict")
        self.assertTrue(self.send(self.image)["ok"])
        self.clock += 60000
        self.api.expire()
        self.assertFalse(Path(update.TEMP).exists())
        self.assertIsNone(slots.select())

    def test_loader_sets_relay_low_before_trial_and_on_boot_exception(self):
        machine = Mock()
        machine.Pin.return_value.value.return_value = 1
        app = Mock()
        app.boot.side_effect = ValueError("trial startup failure")
        Path(slots.PENDING).write_text("fwA " + self.version)
        with patch.dict(sys.modules, machine=machine, application=app), \
                patch.object(sys, "path", sys.path.copy()):
            loader = runpy.run_path(str(builder.FIRMWARE / "main.py"))
            machine.Pin.assert_called_once_with(22, machine.Pin.OUT, value=0)
            with self.assertRaises(ValueError):
                loader["launch"]()
            self.assertEqual(sys.path, ["/fwA", ".frozen", "/fwA/lib"])
            machine.Pin.assert_called_with(22, machine.Pin.OUT, value=0)
            machine.reset.assert_called_once()
        self.assertIsNone(slots.select())

    def test_listener_keeps_only_the_package_stream_open(self):
        class Peer:
            def __init__(self):
                self.incoming = b""
                self.outgoing = b""
                self.closed = False

            def read(self, n):
                data, self.incoming = self.incoming[:n], self.incoming[n:]
                return data

            def write(self, data):
                # TLS may accept just part of an acknowledgement.
                self.outgoing += data[:17]
                return min(17, len(data))

            def close(self):
                self.closed = True

        listener = Listener.__new__(Listener)
        peer = Peer()
        listener.client, listener.api = peer, self.api
        listener.streaming = False
        listener.started = self.clock
        listener.reset_frame()

        def frame(body):
            data = json.dumps(body).encode()
            peer.incoming = len(data).to_bytes(2, "big") + data
            peer.outgoing = b""
            for _ in range(50):
                listener.step()
                if peer.closed or (peer.outgoing and listener.out is None):
                    return
            self.fail("No reply or close")

        for offset in range(0, len(self.image), update.CHUNK):
            self.assertFalse(peer.closed)
            block = self.image[offset:offset + update.CHUNK]
            frame(dict(v=1, token=self.token, op="package", rev=self.api.rev,
                       offset=offset, confirm=True, size=len(self.image),
                       chunk=base64.b64encode(block).decode(),
                       digest=self.image[-416:-384].hex()))
            self.assertEqual(int.from_bytes(peer.outgoing[:2], "big"), len(peer.outgoing) - 2)
            result = json.loads(peer.outgoing[2:])
            self.assertEqual(result["data"]["next"], offset + len(block))
            self.clock += 350
        self.assertTrue(peer.closed)
        self.assertEqual(result["data"]["pendingFirmware"], self.version)
        self.assertGreater(self.clock, 5000)

    def test_reject_large_non_package_frames_and_invalid_markers(self):
        with self.assertRaises(ValueError):
            parse(json.dumps(dict(op="status", value="a" * 1550)).encode())
        for marker in ("../app 0.7.0", "fwC 0.7.0", "fwA", "fwB "):
            Path(slots.PENDING).write_text(marker)
            with self.assertRaises(ValueError):
                slots.select()
        Path(slots.ACTIVE).write_text("fwA 0.7.0")
        Path(slots.PENDING).write_text("fwA 0.7.0")
        with self.assertRaises(ValueError):
            slots.select()

    def test_low_space_and_malformed_signed_layout_do_not_publish(self):
        with patch.object(os, "statvfs", create=True, return_value=(4096, 4096, 2, 1)):
            self.assertEqual(self.send(self.image)["error"], "storage")
        for broken in (b"", b"x" * 65537):
            _, image = builder.package(self.key, dict(self.files, **{"menu.py": broken}))
            self.assertEqual(self.transfer(image), "package")
        self.assertIsNone(slots.select())
        self.assertFalse(Path(update.TEMP).exists())

    def test_only_allowlisted_sources_in_outputs_and_no_key_overwrite(self):
        keys = Path("keys")
        key = builder.release_key(keys, True)
        with self.assertRaises(FileExistsError):
            builder.release_key(keys, True)
        self.assertEqual(builder.public_bytes(builder.release_key(keys)), builder.public_bytes(key))
        image, bootstrap = builder.build(key, Path("artifacts"))
        self.assertEqual(image.read_bytes(), builder.package(key, self.files)[1])
        with zipfile.ZipFile(bootstrap) as z:
            self.assertEqual(set(z.namelist()), set(update.FILES) | {"main.py", "slots.py", "release.pub"})
            self.assertEqual(z.read("release.pub"), builder.public_bytes(key))
        self.assertEqual(len(update.FILES), 22)
        self.assertTrue(all(f.endswith(".py") for f in update.FILES))
        self.assertFalse(set(update.FILES) & {"main.py", "slots.py"})
        self.assertNotIn(b"PRIVATE KEY-----", image.read_bytes())
        Path("repo/.git").mkdir(parents=True)
        with self.assertRaises(ValueError):
            builder.release_key(Path("repo/private"), True)
