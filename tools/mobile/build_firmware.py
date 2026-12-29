"""Build the signed phone update and a separate first-install USB archive."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import sys
import zipfile

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

FIRMWARE = Path(__file__).resolve().parents[2] / "firmware"
sys.path.insert(0, str(FIRMWARE))
import module_update as fmt
import slots


def new_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=3072)


def public_bytes(key):
    numbers = key.public_key().public_numbers()
    if key.key_size != 3072 or numbers.e != 65537:
        raise ValueError("BGFW1 requires a 3072-bit RSA key with exponent 65537")
    return numbers.n.to_bytes(fmt.SIGNATURE, "big")


def release_key(directory, initialize=False):
    directory = directory.resolve()
    if any((p / ".git").exists() for p in (directory, *directory.parents)):
        raise ValueError("Store the release key outside Git")
    private = directory / "release.pem"
    public = directory / slots.PUBLIC_KEY
    if initialize:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if public.exists() or private.exists():
            raise FileExistsError("Never replace an existing release key")
        key = new_key()
        with os.fdopen(os.open(private, os.O_CREAT | os.O_EXCL | os.O_WRONLY |
                               getattr(os, "O_BINARY", 0), 0o600), "wb") as file:
            file.write(key.private_bytes(serialization.Encoding.PEM,
                                         serialization.PrivateFormat.PKCS8,
                                         serialization.NoEncryption()))
        with public.open("xb") as file:
            file.write(public_bytes(key))
    key = serialization.load_pem_private_key(private.read_bytes(), password=None)
    if public_bytes(key) != public.read_bytes():
        raise ValueError("Release key mismatch")
    return key


def sources():
    files = {}
    for name in (*fmt.FILES, "main.py", "slots.py"):
        data = (FIRMWARE / name).read_bytes().replace(b"\r\n", b"\n")
        if not 0 < len(data) <= 65536:
            raise ValueError("Invalid source length: " + name)
        compile(data, name, "exec")
        files[name] = data
    return files


def package(key, files):
    version = re.search(rb'^FIRMWARE_VERSION = "([0-9.]+)"$',
                        files["application.py"], re.M)[1]
    fmt.version_tuple(version.decode())
    body = fmt.PREFIX + version + b"\n" + b"".join(
        len(files[name]).to_bytes(4, "big") + files[name] for name in fmt.FILES)
    signature = key.sign(body, padding.PKCS1v15(), hashes.SHA256())
    key.public_key().verify(signature, body, padding.PKCS1v15(), hashes.SHA256())
    data = body + hashlib.sha256(body).digest() + signature
    if len(data) > fmt.MAX_SIZE:
        raise ValueError("Package exceeds 512 KiB")
    return version.decode(), data


def build(key, output):
    files = sources()
    version, data = package(key, files)
    output.mkdir(parents=True, exist_ok=True)
    name = "BrewGuard-" + version
    image = output / (name + ".bgfw")
    bootstrap = output / (name + "-USB.zip")
    image.write_bytes(data)
    with zipfile.ZipFile(bootstrap, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, content in files.items():
            archive.writestr(path, content)
        archive.writestr(slots.PUBLIC_KEY, public_bytes(key))
    return image, bootstrap


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("keys", type=Path, help="Private directory outside Git")
    parser.add_argument("--init", action="store_true", help="Create a new release key once")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    for path in build(release_key(args.keys, args.init), args.out):
        print(hashlib.sha256(path.read_bytes()).hexdigest(), path)
