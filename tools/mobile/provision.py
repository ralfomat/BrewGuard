"""Run on the trusted USB workstation. Never ship this folder in the app."""
import argparse
import datetime
import getpass
import hashlib
import json
import re
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization as ser
from cryptography.hazmat.primitives.asymmetric import ec


def identity(host):
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, host)])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(days=1))
            .not_valid_after(now + datetime.timedelta(days=730))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName(host + ".local")]), False)
            .sign(key, hashes.SHA256()))
    return cert, key


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--host", default="brewguard")
    parser.add_argument("--name", default="BrewGuard")
    parser.add_argument("--approve", type=Path)
    args = parser.parse_args()
    root = args.directory.resolve()
    if any((p / ".git").exists() for p in (root, *root.parents)):
        parser.error("Use a private directory outside Git")
    if args.approve:
        data = args.approve.read_bytes()
        if not 0 < len(data) <= 65536 or args.approve.suffix != ".py":
            parser.error("Select a trusted firmware .py module up to 64 KiB")
        compile(data, args.approve.name, "exec")
        with (root / "approved.json").open("x") as file:
            json.dump(dict(file=args.approve.name, size=len(data),
                           sha256=hashlib.sha256(data).hexdigest()), file)
        return
    if not re.fullmatch("[a-z][a-z0-9-]{0,29}[a-z0-9]", args.host) or not 1 <= len(args.name) <= 32:
        parser.error("Invalid host or display name")
    ssid, password = input("Wi-Fi SSID: "), getpass.getpass("Wi-Fi password: ")
    if not ssid or not password:
        parser.error("Use a secured network")
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    cert, key = identity(args.host)
    (root / "device.der").write_bytes(cert.public_bytes(ser.Encoding.DER))
    (root / "device.key").write_bytes(key.private_bytes(
        ser.Encoding.DER, ser.PrivateFormat.TraditionalOpenSSL, ser.NoEncryption()))
    (root / "wifi.json").write_text(json.dumps(dict(ssid=ssid, password=password,
                                                   name=args.name, host=args.host)))
    print("Device SHA-256:", cert.fingerprint(hashes.SHA256()).hex())


if __name__ == "__main__":
    main()
