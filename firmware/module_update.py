"""Install one USB-approved application module by atomic replacement."""
import os
import json
from binascii import a2b_base64, hexlify
from hashlib import sha256
from admin import Invalid

APPROVAL = "approved.json"
TEMP = "module.tmp"
MODULES = ("menu.py", "buttons.py", "rfid_reader.py", "admin.py",
           "mobile_api.py", "wireless.py", "user_manager.py", "main.py")


def receive(state, owner, request):
    offset, chunk = request["offset"], request["chunk"]
    if type(offset) is not int or type(chunk) is not str or len(chunk) > 1024:
        raise Invalid("invalid")
    data = a2b_base64(chunk)
    with open(APPROVAL) as file:
        grant = json.load(file)
    name, size = grant["file"], grant["size"]
    if (name not in MODULES or request["digest"] != grant["sha256"]
            or not data or not 0 <= offset < offset + len(data) <= size <= 65536):
        raise Invalid("approval")
    if state and state[0] != owner:
        raise Invalid("busy")
    if offset and state != (owner, offset, request["digest"]):
        raise Invalid("conflict")
    with open(TEMP, "ab" if offset else "wb") as file:
        if file.write(data) != len(data):
            raise OSError("short write")
    offset += len(data)
    if offset < size:
        return (owner, offset, request["digest"])
    check = sha256()
    with open(TEMP, "rb") as file:
        while True:
            block = file.read(512)
            if not block:
                break
            check.update(block)
    if hexlify(check.digest()).decode() != grant["sha256"]:
        raise Invalid("digest")
    # Consume approval before activation. A cut here requires fresh USB approval.
    os.remove(APPROVAL)
    getattr(os, "replace", os.rename)(TEMP, name)
    return None
