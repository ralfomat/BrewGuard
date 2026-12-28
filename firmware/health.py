"""Feed only from the foreground path after progress, never from a timer."""
from utime import ticks_diff, ticks_ms

_timer = None
_pending = None
_ready_at = 0


def ready(factory):
    # USB tools often stop main.py on connection. Leave a non-blocking
    # service window after initialization, without delaying local operation.
    global _pending, _ready_at
    if _timer is None and _pending is None:
        _pending = factory
        _ready_at = ticks_ms()


def start(factory):
    global _timer, _pending
    _timer = factory(timeout=8000)
    _pending = None


def progress(before_brew=False):
    if _pending is not None and (before_brew or ticks_diff(ticks_ms(), _ready_at) >= 10000):
        start(_pending)
    if _timer is not None:
        _timer.feed()
