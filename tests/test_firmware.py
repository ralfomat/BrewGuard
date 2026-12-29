import asyncio
import importlib
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch


class Clock:
    now = 0

    @staticmethod
    async def sleep_ms(delay):
        Clock.now += delay


class Pin:
    IN, OUT, PULL_UP = 0, 1, 2

    def __init__(self, number, mode=None, pull=None, value=1):
        self.level = value

    def value(self, level=None):
        if level is not None:
            self.level = level
        return self.level

    def on(self):
        self.level = 1

    def off(self):
        self.level = 0


class FrameBuffer:
    def __init__(self, buffer, width, height, format):
        self.width = width
        self.height = height
        self.buffer = buffer

    def fill(self, color):
        self.buffer[:] = bytes([255 if color else 0]) * len(self.buffer)

    def pixel(self, x, y, color):
        assert 0 <= x < self.width, (x, y)
        assert 0 <= y < self.height, (x, y)
        index = x + (y // 8) * self.width
        bit = 1 << (y % 8)
        self.buffer[index] = (self.buffer[index] | bit if color
                              else self.buffer[index] & ~bit)

    def hline(self, x, y, w, color):
        for dx in range(w):
            self.pixel(x + dx, y, color)

    def fill_rect(self, x, y, w, h, color):
        for dy in range(h):
            self.hline(x, y + dy, w, color)

    def rect(self, x, y, w, h, color):
        self.pixel(x, y, color)
        self.pixel(x + w - 1, y + h - 1, color)

    def text(self, value, x, y, color):
        if value:
            self.rect(x, y, len(value) * 8, 8, color)


def load_firmware():
    stubs = {
        "machine": types.SimpleNamespace(Pin=Pin, SPI=object, I2C=object),
        "uasyncio": types.SimpleNamespace(sleep_ms=Clock.sleep_ms),
        "utime": types.SimpleNamespace(
            ticks_add=lambda a, b: a + b,
            ticks_diff=lambda a, b: a - b,
            ticks_ms=lambda: Clock.now,
            sleep_ms=lambda delay: None,
        ),
        "micropython": types.SimpleNamespace(const=lambda x: x),
        "framebuf": types.SimpleNamespace(FrameBuffer=FrameBuffer, MONO_VLSB=0),
    }
    firmware_dir = Path(__file__).resolve().parents[1] / "firmware"
    firmware_paths = [str(firmware_dir), str(firmware_dir / "lib")]
    with (patch.dict(sys.modules, stubs),
          patch.object(os, "uname", lambda: ("rp2",), create=True),
          patch.object(sys, "path", firmware_paths + sys.path)):
        main = importlib.import_module("application")
        return main, sys.modules["mfrc522"].MFRC522


firmware, MFRC522 = load_firmware()


class FirmwareTests(unittest.TestCase):
    def test_mobile_scan_cannot_fall_through_to_local_brew(self):
        app = firmware.App.__new__(firmware.App)
        seen = []
        api = types.SimpleNamespace(local=True, changed=lambda: None,
                                    scan={"state": "waiting"})

        def capture(card):
            seen.append(card)
            api.scan = None

        api.card = capture
        app.wireless = types.SimpleNamespace(api=api, poll=lambda: None,
                                             close=lambda: seen.append("closed"))
        app.menu = types.SimpleNamespace(notice=lambda *args: None, show_main_menu=lambda: None)
        app.buttons = types.SimpleNamespace(reset=lambda: None, poll=lambda _: None)
        app.reader = types.SimpleNamespace(read_card=iter((0, 7)).__next__)
        with patch.object(firmware.relay, "relay_on") as on:
            self.assertEqual(asyncio.run(app.idle_scan()), 7)
            on.assert_not_called()
        self.assertEqual(seen, [0, "closed"])
        self.assertTrue(api.local)

    def test_network_exception_falls_back_to_reader(self):
        app = firmware.App.__new__(firmware.App)
        api = types.SimpleNamespace(local=True, changed=lambda: None, scan=None)
        def fail():
            raise OSError("network")
        app.wireless = types.SimpleNamespace(api=api, poll=fail, close=lambda: None)
        app.menu = types.SimpleNamespace(show_main_menu=lambda: None)
        app.reader = types.SimpleNamespace(read_card=iter((None, 42)).__next__)
        with patch("builtins.print"):
            self.assertEqual(asyncio.run(app.idle_scan()), 42)
        self.assertIsNone(app.wireless)

    def setUp(self):
        Clock.now = 0

    def test_watchdog_foreground_progress_and_relay_shutdown(self):
        from unittest.mock import Mock
        factory = Mock()
        with patch.object(firmware.health, "_timer", None):
            firmware.health.start(factory)
            factory.assert_called_once_with(timeout=8000)
            feeds = []
            factory.return_value.feed.side_effect = lambda: feeds.append(Clock.now)
            users = types.SimpleNamespace(record_brew=lambda user: None)
            asyncio.run(firmware.run_brew(types.SimpleNamespace(coffee_count=0), users, Mock(), 255))
            self.assertGreater(len(feeds), 240)
            self.assertLessEqual(max(b - a for a, b in zip(feeds, feeds[1:])), 1000)
            self.assertEqual(firmware.relay.relay_pin.value(), 0)
            asyncio.run(firmware.Buttons(()).wait(timeout_ms=15000))
            self.assertGreater(feeds[-1], 269000)

    def test_slow_boot_and_usb_interrupt_do_not_arm_watchdog_early(self):
        events = []
        attempts = []
        def create_app():
            attempts.append(Clock.now)
            if len(attempts) < 8:
                raise OSError("OLED not ready")
            async def interrupt():
                Clock.now += 2000
                firmware.health.progress()
                raise KeyboardInterrupt
            return types.SimpleNamespace(wireless=None, run=interrupt)

        def watchdog(timeout):
            events.append(Clock.now)
            return types.SimpleNamespace(feed=lambda: None)

        with patch.object(firmware, "App", create_app), \
                patch.object(firmware.asyncio, "run", asyncio.run, create=True), \
                patch.dict(sys.modules, machine=types.SimpleNamespace(WDT=watchdog)), \
                patch.dict(vars(firmware.health)), patch("builtins.print"):
            with self.assertRaises(KeyboardInterrupt):
                firmware.boot()
        self.assertGreater(Clock.now, 8000)
        self.assertEqual(events, [])
        self.assertEqual(firmware.relay.relay_pin.value(), 0)

    def test_ready_loop_arms_once_and_early_brew_always_has_watchdog(self):
        for early in (False, True):
            with self.subTest(early=early):
                Clock.now = 0
                armed = []
                feeds = []
                def watchdog(timeout):
                    armed.append(Clock.now)
                    return types.SimpleNamespace(feed=lambda: feeds.append(Clock.now))

                async def exercise():
                    if early:
                        def check_relay():
                            self.assertEqual(len(armed), 1)
                            self.assertEqual(firmware.relay.relay_pin.value(), 0)
                        with patch.object(firmware.relay, "relay_on", check_relay):
                            await firmware.run_brew(types.SimpleNamespace(coffee_count=0),
                                types.SimpleNamespace(record_brew=lambda u: None),
                                types.SimpleNamespace(show_brewing=lambda *a: None,
                                                      show_brew_complete=lambda *a: None), 1)
                    else:
                        self.assertEqual(armed, [])
                    for _ in range(150):
                        Clock.now += 100
                        firmware.health.progress()
                    raise KeyboardInterrupt

                app = types.SimpleNamespace(wireless=None, run=exercise)
                with patch.object(firmware, "App", return_value=app), \
                        patch.object(firmware.asyncio, "run", asyncio.run, create=True), \
                        patch.dict(sys.modules, machine=types.SimpleNamespace(WDT=watchdog)), \
                        patch.dict(vars(firmware.health)):
                    with self.assertRaises(KeyboardInterrupt):
                        firmware.boot()
                self.assertEqual(len(armed), 1)
                self.assertGreater(len(feeds), 1)
                self.assertEqual(firmware.relay.relay_pin.value(), 0)

    def test_watchdog_start_failure_prevents_relay_activation(self):
        def broken_watchdog(timeout):
            raise RuntimeError("watchdog unavailable")

        with patch.dict(vars(firmware.health)), patch.object(firmware.relay, "relay_on") as on:
            firmware.health.ready(broken_watchdog)
            with self.assertRaisesRegex(RuntimeError, "watchdog unavailable"):
                asyncio.run(firmware.run_brew(types.SimpleNamespace(coffee_count=0), None,
                    types.SimpleNamespace(show_brewing=lambda *args: None), 1))
            on.assert_not_called()
            self.assertEqual(firmware.relay.relay_pin.value(), 0)

    def test_maintenance_key_chord_keeps_relay_off(self):
        with patch.object(firmware, "Pin") as pin, patch.object(firmware.health, "start") as arm:
            pin.return_value.value.return_value = 0
            firmware.boot()
            arm.assert_not_called()
            self.assertEqual(firmware.relay.relay_pin.value(), 0)

    def test_stuck_key_does_not_block_enter_or_repeat(self):
        buttons = firmware.Buttons((("up", 12), ("enter", 11)))
        up, enter = [button.pin for _, button in buttons.inputs]
        up.level = 0
        self.assertIsNone(buttons.poll(("up", "enter")))
        Clock.now = 65
        self.assertIsNone(buttons.poll(("up", "enter")))
        enter.level = 0
        self.assertIsNone(buttons.poll(("up", "enter")))
        Clock.now = 130
        self.assertIsNone(buttons.poll(("up", "enter")))
        enter.level = 1
        self.assertIsNone(buttons.poll(("up", "enter")))
        Clock.now = 180
        self.assertEqual(buttons.poll(("up", "enter")), "enter")
        Clock.now = 5000
        self.assertIsNone(buttons.poll(("up", "enter")))

    def test_short_pulse_is_ignored(self):
        buttons = firmware.Buttons((("enter", 11),))
        pin = buttons.inputs[0][1].pin
        pin.level = 0
        self.assertIsNone(buttons.poll(("enter",)))
        Clock.now = 55
        pin.level = 1
        self.assertIsNone(buttons.poll(("enter",)))
        Clock.now = 200
        self.assertIsNone(buttons.poll(("enter",)))

    def test_relay_is_off_before_saving_and_showing_completion(self):
        user = types.SimpleNamespace(coffee_count=4)
        pulse = []
        render = []

        def record(user):
            self.assertEqual(firmware.relay.relay_pin.level, 0)
            pulse.append(Clock.now)
            user.coffee_count += 1

        menu = types.SimpleNamespace(
            show_brewing=lambda count, remaining, total: render.append(remaining),
            show_brew_complete=lambda count: self.assertEqual(
                firmware.relay.relay_pin.level, 0),
        )
        asyncio.run(firmware.run_brew(user, types.SimpleNamespace(record_brew=record), menu, 3))
        self.assertEqual(render, [3, 2, 1])
        self.assertEqual(pulse, [3000])
        self.assertEqual(user.coffee_count, 5)

    def test_relay_is_off_when_display_fails_during_brew(self):
        def draw(count, remaining, total):
            if remaining == 1:
                raise OSError("I2C unavailable")

        menu = types.SimpleNamespace(show_brewing=draw)
        with self.assertRaises(OSError):
            asyncio.run(firmware.run_brew(types.SimpleNamespace(coffee_count=0), None, menu, 2))
        self.assertEqual(firmware.relay.relay_pin.level, 0)

    def test_legacy_user_file_and_failed_update(self):
        users = firmware.UserManager()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "users.txt"
            path.write_text("1099511627776,12,admin\n7,2,user\n", encoding="ascii")
            users.USERS_FILE = str(path)
            users.load_users()
            user = users.get_user(1099511627776)
            self.assertEqual(user.privileges, "admin")
            users.record_brew(user)
            self.assertEqual(path.read_text().splitlines()[0], "1099511627776,13,admin")
            with patch.object(os, "replace", side_effect=OSError("flash full")):
                with self.assertRaises(OSError):
                    users.reset_counts(users.users.values())
            self.assertEqual(user.coffee_count, 13)
            self.assertEqual(users.get_user(7).coffee_count, 2)
            self.assertEqual(path.read_text().splitlines()[0], "1099511627776,13,admin")
            self.assertFalse(Path(str(path) + ".tmp").exists())

    def test_bad_user_file_cannot_be_silently_rewritten(self):
        users = firmware.UserManager()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "users.txt"
            users.USERS_FILE = str(path)
            for record in ("broken", "7,3,admin", "8,-1,user"):
                with self.subTest(record=record):
                    path.write_text("7,2,user\n" + record + "\n", encoding="ascii")
                    with self.assertRaises(OSError):
                        users.load_users()
                    self.assertIsNone(users.get_user(7))

    def test_short_write_keeps_previous_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "brew_time.txt"
            path.write_text("12", encoding="ascii")
            with patch("builtins.open") as file:
                file.return_value.__enter__.return_value.write.return_value = 1
                with patch.object(os, "replace") as replace:
                    with self.assertRaises(OSError):
                        firmware.write_snapshot(str(path), ("45",))
                    replace.assert_not_called()
            self.assertEqual(path.read_text(), "12")

    def admin_menu(self, keys, wireless=False):
        app = firmware.App.__new__(firmware.App)
        events = iter(keys)
        screens = []

        async def wait(*args, **kwargs):
            return next(events)

        app.buttons = types.SimpleNamespace(wait=wait, reset=lambda: None)
        app.menu = types.SimpleNamespace(
            options=lambda title, items, selected: screens.append((title, items[selected])))
        app.wireless = types.SimpleNamespace() if wireless else None
        return app, screens

    def test_admin_tools_direction_and_back_with_or_without_wireless(self):
        for wireless in (False, True):
            with self.subTest(wireless=wireless):
                app, screens = self.admin_menu(["up", "down", "down", "enter"], wireless)
                asyncio.run(app.admin_tools())
                self.assertEqual([item for _, item in screens],
                                 ["Add user", "Reset user", "Add user", "Back"])
                actions = firmware.PHONE_ACTIONS if wireless else firmware.ADMIN_ACTIONS
                self.assertEqual(actions[-1], "Back")
                self.assertEqual(actions.count("Back"), 1)

    def test_admin_tools_phone_actions_still_match_the_selected_row(self):
        from unittest.mock import AsyncMock, Mock

        app, screens = self.admin_menu(["down", "down", "down", "enter"], True)
        app.pair_phone = AsyncMock()
        with self.assertRaises(firmware.SessionExpired):
            asyncio.run(app.admin_tools())
        self.assertEqual(screens[-1], ("Admin tools", "Pair phone"))
        app.pair_phone.assert_awaited_once()

        app, screens = self.admin_menu(["down", "down", "enter", "enter", "up", "enter"], True)
        app.wireless.api = Mock()
        asyncio.run(app.admin_tools())
        self.assertEqual(screens[-4:], [("Admin tools", "Revoke phones"),
                                       ("Revoke phones?", "Cancel"),
                                       ("Admin tools", "Revoke phones"),
                                       ("Admin tools", "Back")])
        app.wireless.api.save_clients.assert_not_called()

    def test_user_list_uses_admin_tools_direction_and_stops_at_both_ends(self):
        app, _ = self.admin_menu(["down", "up", "up", "up", "down", "down", "enter"])
        app.users = types.SimpleNamespace(users={1: "A", 2: "B", 3: "C"})
        seen = []
        app.menu.show_all_users = lambda users, index: seen.append(users[index])
        asyncio.run(app.show_users())
        self.assertEqual(seen, ["A", "A", "B", "C", "C", "B", "A"])

    def test_main_menu_and_confirmations_still_toggle_in_both_directions(self):
        for title, items in (("Admin", ("Brew coffee", "Admin tools")),
                             ("Reset all?", ("Cancel", "Reset counters"))):
            for key in ("up", "down"):
                with self.subTest(title=title, key=key):
                    app, screens = self.admin_menu([key, key, "enter"])
                    self.assertEqual(asyncio.run(app.choose(title, items)), 0)
                    self.assertEqual(screens, [(title, items[0]), (title, items[1]),
                                               (title, items[0])])

    def test_admin_timeout_does_not_open_a_new_brew_prompt(self):
        app = firmware.App.__new__(firmware.App)
        admin = types.SimpleNamespace(privileges="admin", coffee_count=5)
        events = iter(["down", "enter", None, "enter"])
        screens = []

        async def wait(*args, **kwargs):
            return next(events)

        class BackAtReader(Exception):
            pass

        def idle():
            if screens:
                raise BackAtReader

        app.menu = types.SimpleNamespace(
            show_main_menu=idle, options=lambda title, items, selected: screens.append(title))
        app.buttons = types.SimpleNamespace(reset=lambda: None, wait=wait)
        app.reader = types.SimpleNamespace(read_card=lambda: 7)
        app.users = types.SimpleNamespace(get_user=lambda card: admin)
        app.brew_time = 2
        with self.assertRaises(BackAtReader):
            asyncio.run(app.run())
        self.assertEqual(screens, ["Admin", "Admin", "Admin tools"])

    def test_reader_fault_during_poll_is_not_a_missing_tag(self):
        driver = MFRC522.__new__(MFRC522)
        driver._wreg = lambda reg, value: None
        driver._rreg = lambda reg: 0xff
        with self.assertRaises(OSError):
            driver.request(driver.REQALL)

    def test_reader_timer_and_protocol_error_are_distinct(self):
        driver = MFRC522.__new__(MFRC522)
        registers = {0x04: 0x01, 0x06: 0}
        driver._wreg = lambda reg, value: None
        driver._rreg = lambda reg: registers.get(reg, 0)
        self.assertEqual(driver.request(driver.REQALL), (driver.NOTAGERR, 0))
        registers[0x04] = 0x03
        registers[0x06] = 0x01
        self.assertEqual(driver.request(driver.REQALL), (driver.ERR, 0))
        registers.update({0x04: 0x20, 0x06: 0, 0x0A: 2})
        self.assertEqual(driver.request(driver.REQALL), (driver.OK, 16))

    def test_brew_time_timeout_discards_unsaved_value(self):
        app = firmware.App.__new__(firmware.App)
        app.brew_time = 30
        events = iter(["up", "down", "down", None])
        values = []

        async def wait(**kwargs):
            return next(events)

        app.menu = types.SimpleNamespace(show_set_time_menu=values.append)
        app.buttons = types.SimpleNamespace(wait=wait)
        with patch.object(firmware, "write_snapshot") as save:
            with self.assertRaises(firmware.SessionExpired):
                asyncio.run(app.edit_brew_time())
            save.assert_not_called()
        self.assertEqual(values, [30, 31, 30, 29])
        self.assertEqual(app.brew_time, 30)

    def test_partial_oled_transfer_is_detected(self):
        def transfer(address, data):
            return len(data) - 1 if len(data) > 2 else len(data)

        with self.assertRaises(OSError):
            firmware.SSD1306_I2C(128, 64, types.SimpleNamespace(writeto=transfer))

    def test_uid_zero_and_removal_debounce(self):
        class Reader:
            OK, NOTAGERR, ERR, REQALL = 0, 1, 2, 0x52
            result = OK

            def request(self, mode):
                return self.result, 16

            def SelectTagSN(self):
                return self.OK, [0, 0, 0, 0]

            def halt(self):
                pass

        reader = firmware.RFIDReader.__new__(firmware.RFIDReader)
        reader.rfid = Reader()
        reader.present = reader.empty_since = None
        self.assertEqual(reader.read_card(), 0)
        self.assertIsNone(reader.read_card())
        reader.rfid.result = Reader.NOTAGERR
        Clock.now = 100
        self.assertIsNone(reader.read_card())
        reader.rfid.result = Reader.ERR
        Clock.now = 340
        self.assertIsNone(reader.read_card())
        reader.rfid.result = Reader.NOTAGERR
        Clock.now = 350
        self.assertIsNone(reader.read_card())
        Clock.now = 600
        self.assertIsNone(reader.read_card())
        reader.rfid.result = Reader.OK
        self.assertEqual(reader.read_card(), 0)

    def test_spi_releases_chip_select_on_error(self):
        driver = MFRC522.__new__(MFRC522)
        driver.cs = Pin(5, value=1)
        driver._tx = bytearray(2)
        driver._address = memoryview(driver._tx)[:1]

        def write(data):
            self.assertEqual(driver.cs.value(), 0)
            raise OSError("SPI unavailable")

        driver.spi = types.SimpleNamespace(write=write)
        for action in (lambda: driver._wreg(1, 2), lambda: driver._rreg(1)):
            with self.assertRaises(OSError):
                action()
            self.assertEqual(driver.cs.value(), 1)

    def test_uid_cascade_preserves_four_seven_and_ten_byte_ids(self):
        driver = MFRC522.__new__(MFRC522)
        for blocks in (
            [[1, 2, 3, 4]],
            [[0x88, 1, 2, 3], [4, 5, 6, 7]],
            [[0x88, 1, 2, 3], [0x88, 4, 5, 6], [7, 8, 9, 10]],
        ):
            cascade = iter(blocks)
            responses = iter([4] * (len(blocks) - 1) + [0])
            driver.anticoll = lambda code: (driver.OK, next(cascade) + [0])
            driver._select_sak = lambda serial, code: next(responses)
            self.assertEqual(driver.SelectTagSN(), (driver.OK, list(range(1, len(blocks) * 3 + 2))))

    def test_ssd1306_and_screen_bounds(self):
        frames = []

        def transfer(address, data):
            self.assertEqual(address, 0x3c)
            if data[0] == 0x40:
                self.assertEqual(len(data), 1025)
                frames.append(bytes(data[1:]))
            return len(data)

        display = firmware.SSD1306_I2C(128, 64, types.SimpleNamespace(writeto=transfer))
        menu = firmware.Menu(display)
        menu.show_main_menu()
        menu.show_user_main_menu(99999)
        for actions in (firmware.ADMIN_ACTIONS, firmware.PHONE_ACTIONS):
            menu.options("Admin tools", actions, len(actions) - 1)
        menu.show_brewing(99999, 255, 255)
        menu.show_brewing(99999, 1, 255)
        menu.show_brew_complete(99999)
        menu.show_set_time_menu(255)
        menu.show_tag_prompt("Reset user")
        menu.show_all_users([types.SimpleNamespace(
            rf_id=1208925819614629174706175, coffee_count=99999,
            privileges="admin")], 0)
        self.assertEqual(len(set(frames)), 11)


if __name__ == "__main__":
    unittest.main()
