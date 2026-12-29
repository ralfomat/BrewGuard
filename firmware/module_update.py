"""BGFW1 receiver. Only signed, complete images may reach an inactive slot."""
import gc
import os
from binascii import a2b_base64, hexlify, unhexlify
from hashlib import sha256

from admin import Invalid
from storage import exists, write_snapshot
import slots

# This order is part of BGFW1. There are no archive paths to interpret.
FILES = (
    "admin.py", "application.py", "board.py", "buttons.py", "health.py",
    "menu.py", "mfrc522.py", "mobile_api.py", "module_update.py", "relay.py",
    "restore.py", "rfid_reader.py", "storage.py", "user_manager.py", "wireless.py",
    "lib/oled/__init__.py", "lib/oled/gfx.py", "lib/oled/lazy.py",
    "lib/oled/ssd1306.py", "lib/oled/write.py", "lib/oled/fonts/__init__.py",
    "lib/oled/fonts/ubuntu_20.py",
)
PREFIX = b"BGFW1 PICO2W "
TEMP = "fw.part"
MAX_SIZE = 512 * 1024
CHUNK = 3072
SIGNATURE = 384


def version_tuple(text):
    parts = text.split(".")
    if len(parts) != 3 or any(not 1 <= len(p) <= 3 or not p.isdigit() or
                              str(int(p)) != p for p in parts):
        raise Invalid("package")
    return tuple(int(p) for p in parts)


def verify_signature(digest, signature):
    # RFC 8017 sections 8.2.2 and 9.2. RP2 provides SHA-256 and modular
    # exponentiation but no RSA API. Require the exact full SHA-256 encoding.
    with open(slots.PUBLIC_KEY, "rb") as f:
        key = f.read(SIGNATURE + 1)
    if len(key) != SIGNATURE or key[0] < 128 or len(signature) != SIGNATURE:
        raise Invalid("approval")
    n = int.from_bytes(key, "big")
    s = int.from_bytes(signature, "big")
    if s >= n:
        raise Invalid("approval")
    info = unhexlify("3031300d060960864801650304020105000420") + digest
    encoded = b"\x00\x01" + b"\xff" * (SIGNATURE - len(info) - 3) + b"\x00" + info
    if pow(s, 65537, n) != int.from_bytes(encoded, "big"):
        raise Invalid("approval")


def check_package(file, size, expected, current):
    remaining = size - SIGNATURE - 32
    check = sha256()
    while remaining:
        block = file.read(min(1024, remaining))
        if not block:
            raise Invalid("digest")
        check.update(block)
        remaining -= len(block)
    digest = check.digest()
    if file.read(32) != digest or hexlify(digest).decode() != expected:
        raise Invalid("digest")
    verify_signature(digest, file.read(SIGNATURE))
    if file.read(1):
        raise Invalid("package")
    file.seek(0)
    header = file.read(41)
    end = header.find(b"\n")
    if end < len(PREFIX) or not header.startswith(PREFIX):
        raise Invalid("package")
    version = header[len(PREFIX):end].decode()
    if version_tuple(version) < version_tuple(current):
        raise Invalid("downgrade")
    file.seek(end + 1)
    return version


def extract(file, target, size):
    for sub in ("", "/lib", "/lib/oled", "/lib/oled/fonts"):
        path = target + sub
        if not exists(path):
            os.mkdir(path)
    for name in FILES:
        length = int.from_bytes(file.read(4), "big")
        if not 0 < length <= 65536 or file.tell() + length > size - SIGNATURE - 32:
            raise Invalid("package")
        with open(target + "/" + name, "wb") as out:
            while length:
                block = file.read(min(1024, length))
                if not block or out.write(block) != len(block):
                    raise OSError("Firmware staging failed")
                length -= len(block)
    if file.tell() != size - SIGNATURE - 32:
        raise Invalid("package")


def verify_slot(target, version, expected):
    # Reconstruct the signed body from flash, including the length fields.
    check = sha256()
    check.update(PREFIX + version.encode() + b"\n")
    for name in FILES:
        path = target + "/" + name
        check.update(os.stat(path)[6].to_bytes(4, "big"))
        with open(path, "rb") as file:
            while True:
                block = file.read(1024)
                if not block:
                    break
                check.update(block)
    if hexlify(check.digest()).decode() != expected:
        raise Invalid("digest")


def discard():
    if exists(TEMP):
        os.remove(TEMP)


def receive(state, owner, request, current):
    offset, chunk, size = request["offset"], request["chunk"], request["size"]
    digest = request["digest"]
    if (type(offset) is not int or type(size) is not int or type(chunk) is not str
            or not SIGNATURE + 32 + 20 <= size <= MAX_SIZE or not 0 <= offset < size
            or len(chunk) > 4096 or type(digest) is not str or len(digest) != 64):
        raise Invalid("package")
    if state and state[0] != owner:
        raise Invalid("busy")
    if offset and state != (owner, offset, digest, size):
        raise Invalid("conflict")
    data = a2b_base64(chunk)
    if len(data) != min(CHUNK, size - offset):
        raise Invalid("package")
    if not offset:
        if not exists(slots.PUBLIC_KEY):
            raise Invalid("approval")
        if slots.read_marker(slots.PENDING):
            raise Invalid("busy")
        if not data.startswith(PREFIX):
            raise Invalid("package")
        discard()
        if hasattr(os, "statvfs"):
            fs = os.statvfs("/")
            if fs[1] * fs[3] < 2 * size + 160 * 1024:
                raise Invalid("storage")
    with open(TEMP, "ab" if offset else "wb") as file:
        if file.write(data) != len(data):
            raise OSError("Incomplete firmware write")
    offset += len(data)
    if offset < size:
        return (owner, offset, digest, size), None
    gc.collect()
    target = slots.inactive()
    with open(TEMP, "rb") as file:
        version = check_package(file, size, digest, current)
        extract(file, target, size)
    verify_slot(target, version, digest)
    discard()
    write_snapshot(slots.PENDING, (target + " " + version,))
    return None, version
