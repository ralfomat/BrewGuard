"""Feed only from the foreground path after progress, never from a timer."""
_timer = None


def start(factory):
    global _timer
    _timer = factory(timeout=8000)


def progress():
    if _timer is not None:
        _timer.feed()
