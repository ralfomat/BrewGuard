"""Stable USB bootstrap. Application updates never overwrite this file."""
from machine import Pin

Pin(22, Pin.OUT, value=0)


def launch():
    import sys
    import machine
    import slots
    if not Pin(12, Pin.IN, Pin.PULL_UP).value() and not Pin(10, Pin.IN, Pin.PULL_UP).value():
        print("BrewGuard maintenance")
        return
    slot = slots.select()
    try:
        if slot:
            # Keep frozen modules available. No fallback to old application files.
            sys.path.clear()
            sys.path.extend(["/" + slot, ".frozen", "/" + slot + "/lib"])
        import application
        application.boot()
    except Exception:
        Pin(22, Pin.OUT, value=0)
        if slots.trial:
            print("BrewGuard trial failed, reverting")
            machine.reset()
        raise


if __name__ == "__main__":
    launch()
