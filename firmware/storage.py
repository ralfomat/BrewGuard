"""Small snapshot writes for the Pico's LittleFS."""

import os


def write_snapshot(path, lines):
    temp = path + ".tmp"
    try:
        with open(temp, "w") as file:
            for line in lines:
                if file.write(line) != len(line):
                    raise OSError("Incomplete write to " + temp)
        # LittleFS rename replaces the destination in a single transaction.
        # CPython on Windows uses replace() for the same operation.
        getattr(os, "replace", os.rename)(temp, path)
    except OSError:
        try:
            os.remove(temp)
        except OSError:
            pass
        raise


# Only the marker makes staged files authoritative. Each rename consumes its
# source, so a reset between renames is safe to replay before reading any data.
PENDING = "restore.pending"
TARGETS = ("users.txt", "brew_time.txt")


def exists(path):
    try:
        os.stat(path)
        return True
    except OSError as exc:
        if exc.args and exc.args[0] == 2:
            return False
        raise


def recover_restore():
    if not exists(PENDING):
        return
    for target in TARGETS:
        staged = target + ".next"
        if exists(staged):
            getattr(os, "replace", os.rename)(staged, target)
        elif not exists(target):
            raise OSError("Missing restore target")
    os.remove(PENDING)


def commit_restore(users, seconds):
    write_snapshot("users.txt.next", (u.line() for u in users.values()))
    write_snapshot("brew_time.txt.next", (str(seconds),))
    write_snapshot(PENDING, ("1",))
    recover_restore()
