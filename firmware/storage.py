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
