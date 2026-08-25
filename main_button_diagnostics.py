import uasyncio as asyncio
from machine import Pin, I2C
from oled import Write, GFX, SSD1306_I2C
from oled.fonts import bookerly_20
import utime


WIDTH = 128
HEIGHT = 64

SCL_PIN = 17
SDA_PIN = 16

UP_PIN = 10
DOWN_PIN = 11
ENTER_PIN = 12

SAMPLE_MS = 2
VALID_PRESS_MS = 60
VALID_RELEASE_MS = 40
EMI_SHORT_PULSE_MS = 30
MULTI_EVENT_WINDOW_MS = 15


class ButtonStats:
    def __init__(self, name, pin):
        self.name = name
        self.pin = pin

        self.raw = 1
        self.last_raw = 1

        self.high_start = None
        self.low_start = None

        self.valid_presses = 0
        self.short_pulses = 0
        self.edges = 0
        self.last_pulse_ms = 0

        self.press_latched = False
        self.release_start = None


class DiagnosticUI:
    def __init__(self, display):
        self.display = display
        self.gfx = GFX(display.width, display.height, display.pixel)
        self.write20 = Write(display, bookerly_20)

    def hline(self, x, y, width, color=1):
        for px in range(x, x + width):
            self.display.pixel(px, y, color)

    def show(self, buttons, multi_events, uptime_ms):
        self.display.fill(0)

        self.display.text("BUTTON / EMC", 0, 0)
        self.hline(0, 11, WIDTH, 1)

        y = 15
        for b in buttons:
            state = "P" if b.raw == 0 else "R"   # Pressed / Released
            self.display.text(
                "{}:{} V:{} E:{}".format(
                    b.name[0],
                    state,
                    b.valid_presses,
                    b.short_pulses
                )[:16],
                0,
                y
            )
            y += 11

        self.hline(0, 49, WIDTH, 1)
        self.display.text("MULTI:{}".format(multi_events), 0, 52)
        self.display.text("{}s".format(uptime_ms // 1000), 96, 52)
        self.display.show()


def print_header():
    print("")
    print("BrewGuard Button / EMC Diagnostics")
    print("----------------------------------")
    print("Buttons wired to GND / active-low / PULL_UP")
    print("GPIO10 = UP")
    print("GPIO11 = DOWN")
    print("GPIO12 = ENTER")
    print("")
    print("Sampling every {} ms".format(SAMPLE_MS))
    print("Valid press >= {} ms LOW".format(VALID_PRESS_MS))
    print("EMC candidate pulse < {} ms LOW".format(EMI_SHORT_PULSE_MS))
    print("")


async def main():
    i2c = I2C(0, scl=Pin(SCL_PIN), sda=Pin(SDA_PIN), freq=400000)
    display = SSD1306_I2C(WIDTH, HEIGHT, i2c)
    ui = DiagnosticUI(display)

    buttons = [
        ButtonStats("UP", Pin(UP_PIN, Pin.IN, Pin.PULL_UP)),
        ButtonStats("DOWN", Pin(DOWN_PIN, Pin.IN, Pin.PULL_UP)),
        ButtonStats("ENTER", Pin(ENTER_PIN, Pin.IN, Pin.PULL_UP)),
    ]

    print_header()

    start_time = utime.ticks_ms()
    last_display_update = start_time

    last_any_edge_time = None
    last_edge_button = None
    multi_events = 0

    while True:
        now = utime.ticks_ms()

        for b in buttons:
            value = b.pin.value()
            b.raw = value

            if value != b.last_raw:
                b.edges += 1

                print(
                    "[{:>8} ms] EDGE {:5} {} -> {}".format(
                        utime.ticks_diff(now, start_time),
                        b.name,
                        b.last_raw,
                        value
                    )
                )

                if last_any_edge_time is not None:
                    delta = utime.ticks_diff(now, last_any_edge_time)

                    if (
                        delta >= 0
                        and delta <= MULTI_EVENT_WINDOW_MS
                        and last_edge_button != b.name
                    ):
                        multi_events += 1
                        print(
                            "             >>> EMC candidate: multiple GPIO edges within {} ms".format(delta)
                        )

                last_any_edge_time = now
                last_edge_button = b.name

                # Falling edge = button press begins on active-low wiring
                if value == 0:
                    b.low_start = now
                    b.release_start = None

                # Rising edge = button released
                else:
                    if b.low_start is not None:
                        pulse_ms = utime.ticks_diff(now, b.low_start)
                        b.last_pulse_ms = pulse_ms

                        print("             {} LOW pulse = {} ms".format(b.name, pulse_ms))

                        if pulse_ms < EMI_SHORT_PULSE_MS:
                            b.short_pulses += 1
                            print("             >>> EMC candidate: short pulse on {}".format(b.name))

                    b.low_start = None
                    b.release_start = now

                b.last_raw = value

            # Valid press detection: stable LOW
            if value == 0 and not b.press_latched:
                if b.low_start is not None:
                    low_ms = utime.ticks_diff(now, b.low_start)

                    if low_ms >= VALID_PRESS_MS:
                        b.valid_presses += 1
                        b.press_latched = True

                        print(
                            "[{:>8} ms] VALID PRESS: {} ({} ms stable LOW)".format(
                                utime.ticks_diff(now, start_time),
                                b.name,
                                low_ms
                            )
                        )

            # Release detection: stable HIGH
            if b.press_latched and value == 1:
                if b.release_start is None:
                    b.release_start = now

                release_ms = utime.ticks_diff(now, b.release_start)

                if release_ms >= VALID_RELEASE_MS:
                    b.press_latched = False
                    print(
                        "[{:>8} ms] RELEASE: {}".format(
                            utime.ticks_diff(now, start_time),
                            b.name
                        )
                    )

        if utime.ticks_diff(now, last_display_update) >= 500:
            ui.show(buttons, multi_events, utime.ticks_diff(now, start_time))
            last_display_update = now

        await asyncio.sleep_ms(SAMPLE_MS)


if __name__ == "__main__":
    asyncio.run(main())
