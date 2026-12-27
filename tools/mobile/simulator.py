"""Local-only disposable laboratory device. No machine or relay module loaded."""
import argparse
import hashlib
import json
import os
import ssl
import sys
import time
import tempfile
from pathlib import Path
from types import SimpleNamespace
from cryptography.hazmat.primitives import hashes, serialization as ser
from provision import identity

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "firmware"))
from user_manager import UserManager
from wireless import Listener, API


def serve(root, port):
    cert, key = identity("simulator")
    (root / "cert.pem").write_bytes(cert.public_bytes(ser.Encoding.PEM))
    (root / "key.pem").write_bytes(key.private_bytes(
        ser.Encoding.PEM, ser.PrivateFormat.TraditionalOpenSSL, ser.NoEncryption()))
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain("cert.pem", "key.pem")
    (root / "key.pem").unlink()
    (root / "cert.pem").unlink()
    users = UserManager()
    # An inert, multi-frame module used only by the cross-repository test.
    fixture = b"# fixture\n" * 100
    (root / "approved.json").write_text(json.dumps({
        "file": "menu.py", "size": len(fixture),
        "sha256": hashlib.sha256(fixture).hexdigest(),
    }))
    users.add_user(1, "admin", "Simulator")
    users.add_user(2, "user", "Müller").coffee_count = 8
    users.save_users()
    app = SimpleNamespace(users=users, brew_time=30)
    api = API(app, "BrewGuard SIM", "0.5.0-sim",
              lambda: int(time.monotonic() * 1000), lambda a, b: a - b)
    server = Listener(api, ctx, "127.0.0.1", port)
    print("SIMULATOR", server.server.getsockname()[1],
          cert.fingerprint(hashes.SHA256()).hex(), api.open_pairing(), flush=True)
    tag = 100
    try:
        while True:
            server.poll()
            if api.scan and api.scan["state"] == "waiting" and api.now() - api.scan["time"] >= 1200:
                api.card(tag)
                tag += 1
            if not api.pin and not api.clients:
                print("New simulator code", api.open_pairing(), flush=True)
            time.sleep(0.003)
    finally:
        server.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8443)
    args = parser.parse_args()
    cwd = Path.cwd()
    with tempfile.TemporaryDirectory() as directory:
        try:
            os.chdir(directory)
            serve(Path(directory), args.port)
        except KeyboardInterrupt:
            pass
        finally:
            os.chdir(cwd)
