"""Independent active-low debounce with one event per complete tap."""

try:
    import uasyncio as asyncio
except ImportError:
    import asyncio
from machine import Pin
import health
from utime import ticks_add, ticks_diff, ticks_ms

from board import BUTTON_PRESS_MS, BUTTON_RELEASE_MS


class Button:
    def __init__(self, gpio):
        self.pin = Pin(gpio, Pin.IN, Pin.PULL_UP)
        self.reset()

    def reset(self):
        self.raw = self.stable = self.pin.value()
        self.changed_at = ticks_ms()
        self.pressed = False

    def sample(self, now):
        value = self.pin.value()
        if value != self.raw:
            self.raw = value
            self.changed_at = now

        settle_ms = BUTTON_PRESS_MS if value == 0 else BUTTON_RELEASE_MS
        if value == self.stable or ticks_diff(now, self.changed_at) < settle_ms:
            return False

        self.stable = value
        if value == 0:
            self.pressed = True
            return False

        pressed = self.pressed
        self.pressed = False
        return pressed


class Buttons:
    def __init__(self, pin_map):
        self.inputs = [(name, Button(gpio)) for name, gpio in pin_map]

    def reset(self):
        for _, button in self.inputs:
            button.reset()

    def poll(self, allowed):
        now = ticks_ms()
        action = None
        for name, button in self.inputs:
            if button.sample(now) and name in allowed and action is None:
                action = name
        return action

    async def wait(self, allowed=("up", "down", "enter"), timeout_ms=5000):
        deadline = ticks_add(ticks_ms(), timeout_ms)
        while ticks_diff(deadline, ticks_ms()) > 0:
            action = self.poll(allowed)
            health.progress()
            if action is not None:
                return action
            await asyncio.sleep_ms(5)
        return None
