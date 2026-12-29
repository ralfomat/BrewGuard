"""Exercise the actual TLS listener without Pico drivers or external addresses."""
from pathlib import Path
import socket
import ssl
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
with patch.object(sys, "path", [str(ROOT / "firmware"), str(ROOT / "tools/mobile")] + sys.path):
    from wireless import Listener
    try:
        from provision import identity, ser
    except ImportError:
        identity = None


@unittest.skipUnless(identity, "Install cryptography for the TLS integration tests")
class WireTests(unittest.TestCase):
    def setUp(self):
        with tempfile.TemporaryDirectory() as folder:
            cert, key = identity("test")
            c, k = Path(folder) / "c.pem", Path(folder) / "k.pem"
            c.write_bytes(cert.public_bytes(ser.Encoding.PEM))
            k.write_bytes(key.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.TraditionalOpenSSL,
                                            ser.NoEncryption()))
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(c, k)
            self.der = cert.public_bytes(ser.Encoding.DER)
        self.calls = []
        self.upload = None
        self.listener = Listener(self, ctx, "127.0.0.1", 0)
        self.address = self.listener.server.getsockname()
        self.stopped = threading.Event()
        self.worker = threading.Thread(target=self.worker_loop)
        self.worker.start()
        self.addCleanup(self.finish)

    def now(self):
        return time.monotonic() * 1000

    def diff(self, a, b):
        return a - b

    def expire(self):
        pass

    def handle(self, request):
        self.calls.append(request)
        return {"ok": True}

    def worker_loop(self):
        while not self.stopped.wait(.002):
            self.listener.poll()

    def finish(self):
        self.stopped.set()
        self.worker.join()
        self.listener.close()

    def connect(self):
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.load_verify_locations(cadata=self.der)
        wire = socket.create_connection(self.address, timeout=3)
        self.addCleanup(wire.close)
        incoming, outgoing = ssl.MemoryBIO(), ssl.MemoryBIO()
        tls = ctx.wrap_bio(incoming, outgoing, server_hostname="test.local")
        while True:
            try:
                tls.do_handshake()
                wire.sendall(outgoing.read())
                break
            except ssl.SSLWantReadError:
                wire.sendall(outgoing.read())
                block = wire.recv(8192)
                self.assertTrue(block)
                incoming.write(block)
        self.assertEqual(tls.getpeercert(binary_form=True), self.der)
        return tls, wire, outgoing

    def test_corrupted_tls_record_never_reaches_dispatch(self):
        tls, wire, outgoing = self.connect()
        tls.write(b"\x00\x02{}")
        message = bytearray(outgoing.read())
        message[-1] ^= 1
        wire.sendall(message)
        try:
            while wire.recv(4096):
                pass
        except ConnectionResetError:
            pass
        self.assertEqual(self.calls, [])

    def test_truncated_and_oversized_frames_release_listener(self):
        for frame in (b"\x00\x0f{", b"\xff\xff"):
            tls, wire, outgoing = self.connect()
            tls.write(frame)
            wire.sendall(outgoing.read())
            wire.close()
        tls, wire, outgoing = self.connect()
        tls.write(b"\x00\x02{}")
        wire.sendall(outgoing.read())
        for _ in range(100):
            if self.calls:
                break
            time.sleep(.01)
        self.assertEqual(self.calls, [{}])
