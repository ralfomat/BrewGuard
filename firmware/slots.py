"""USB-installed boot selector. Only these two slot names may be booted."""
import os

ACTIVE = "fw.active"
PENDING = "fw.pending"
TRIAL = "fw.trial"
PUBLIC_KEY = "release.pub"
trial = None


def read_marker(name):
    try:
        with open(name) as f:
            value = f.read(48)
    except OSError as exc:
        if exc.args and exc.args[0] == 2:
            return None
        raise
    slot, version = value.split(" ")
    if slot not in ("fwA", "fwB") or not version:
        raise ValueError("Invalid firmware selector")
    return slot, version


def replace(src, dest):
    getattr(os, "replace", os.rename)(src, dest)


def inactive():
    active = read_marker(ACTIVE)
    return "fwB" if active and active[0] == "fwA" else "fwA"


def select():
    global trial
    trial = read_marker(PENDING)
    if trial:
        if trial[0] != inactive():
            raise ValueError("Active slot cannot be staged")
        # Consume this attempt before executing a single instruction from it.
        # If reset interrupts startup the next boot ignores fw.trial.
        replace(PENDING, TRIAL)
        return trial[0]
    active = read_marker(ACTIVE)
    return active[0] if active else None


def confirm(version):
    global trial
    if trial:
        if trial[1] != version:
            raise ValueError("Firmware version mismatch")
        replace(TRIAL, ACTIVE)
        trial = None
