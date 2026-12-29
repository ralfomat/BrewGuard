import relay  # Configure the safe output before loading other peripherals.

try:
    import uasyncio as asyncio
except ImportError:
    import asyncio
from machine import I2C, Pin
from utime import ticks_add, ticks_diff, ticks_ms

import board
from admin import Admin
from buttons import Buttons
from menu import Menu
from oled import SSD1306_I2C
from rfid_reader import RFIDReader
from storage import recover_restore, write_snapshot
import health
import slots
from user_manager import UserManager

FIRMWARE_VERSION = "0.7.1"
BREW_TIME_FILE = "brew_time.txt"
RFID_POLL_MS = 75
_TOOLS = ("Add user", "Reset user", "User list", "Reset all", "Brew time")
ADMIN_ACTIONS = _TOOLS + ("Back",)
PHONE_ACTIONS = _TOOLS + ("Pair phone", "Revoke phones", "Back")


class SessionExpired(Exception):
    """Unwind nested admin screens without forwarding a late button release."""


def read_brew_time():
    try:
        with open(BREW_TIME_FILE) as file:
            return max(1, min(255, int(file.read().strip())))
    except OSError as exc:
        if not exc.args or exc.args[0] != 2:
            raise
        return 30
    except ValueError:
        return 30


async def run_brew(user, users, menu, seconds):
    menu.show_brewing(user.coffee_count + 1, seconds, seconds)
    try:
        health.progress(before_brew=True)
        relay.relay_on()
        deadline = ticks_add(ticks_ms(), seconds * 1000)
        remaining = seconds
        while True:
            delay = ticks_diff(deadline, ticks_ms())
            if delay <= 0:
                break
            next_second = (delay + 999) // 1000
            if next_second != remaining:
                health.progress()
                remaining = next_second
                menu.show_brewing(user.coffee_count + 1, remaining, seconds)
            else:
                await asyncio.sleep_ms((delay - 1) % 1000 + 1)
    finally:
        relay.relay_off()

    try:
        users.record_brew(user)
    except OSError:
        menu.notice("Storage", "Brew done", "Count not saved")
        raise
    menu.show_brew_complete(user.coffee_count)
    await asyncio.sleep_ms(1200)


class App:
    wireless = None

    def __init__(self):
        i2c = I2C(board.OLED_I2C, scl=Pin(board.OLED_SCL), sda=Pin(board.OLED_SDA),
                  freq=board.OLED_FREQUENCY)
        self.menu = Menu(SSD1306_I2C(128, 64, i2c, addr=board.OLED_ADDRESS))
        self.buttons = Buttons(board.BUTTON_PINS)
        self.reader = RFIDReader()
        self.users = UserManager()
        try:
            recover_restore()
            self.users.load_users()
            self.brew_time = read_brew_time()
        except OSError:
            self.menu.notice("Storage", "Read error", "Check data files")
            raise
        self.admin = Admin(self)
        try:
            import os
            os.stat("wifi.json")
            from wireless import Wireless
            self.wireless = Wireless(self, FIRMWARE_VERSION)
        except Exception as exc:
            if slots.trial:
                raise
            if not isinstance(exc, OSError) or not exc.args or exc.args[0] != 2:
                print("Mobile access unavailable")

    def network_step(self):
        health.progress()
        api = self.wireless.api
        try:
            self.wireless.poll()
        except Exception:
            try:
                self.wireless.close()
            except Exception:
                pass
            self.wireless = None
            print("Mobile access stopped")
        if getattr(api, "recovery_required", False):
            raise OSError("Reload restore transaction")

    async def idle_scan(self):
        if not self.wireless:
            return await self.scan()
        api = self.wireless.api
        api.local = False
        api.changed()
        next_poll = ticks_ms()
        shown = None
        while self.wireless:
            self.network_step()
            if not self.wireless:
                break
            if getattr(api, "upload", None):
                percent = api.upload[1] * 100 // api.upload[3]
                if shown != percent:
                    self.menu.notice("Firmware", str(percent) + "%", "OK to cancel")
                    if shown is None:
                        self.buttons.reset()
                    shown = percent
                if self.buttons.poll(("enter",)) == "enter":
                    api.cancel_upload()
                await asyncio.sleep_ms(10)
                continue
            state = api.scan and api.scan["state"]
            if shown != state:
                self.buttons.reset()
                if state:
                    heading = {"waiting": "Scan tag", "duplicate": "Exists",
                               "ready": "Tag read"}[state]
                    self.menu.notice("Phone", heading, "OK to cancel")
                else:
                    if getattr(api, "pending", None):
                        self.menu.notice("Firmware ready", api.pending, "Restart device")
                    else:
                        self.menu.show_main_menu()
                shown = state
            if state and self.buttons.poll(("enter",)) == "enter":
                api.cancel()
                continue
            now = ticks_ms()
            if ticks_diff(now, next_poll) >= 0:
                next_poll = ticks_add(now, RFID_POLL_MS)
                card = self.reader.read_card()
                if card is not None:
                    if state:
                        api.card(card)
                    else:
                        api.restore = api.upload = None
                        api.local = True
                        self.wireless.close()
                        return card
            await asyncio.sleep_ms(10)
        self.menu.show_main_menu()
        return await self.scan()

    async def pair_phone(self):
        api = self.wireless.api
        code = api.open_pairing()
        self.buttons.reset()
        detail = self.wireless.address() if self.wireless.direct else "OK to cancel"
        self.menu.notice("Pair phone", code, detail)
        try:
            while api.pin and self.wireless:
                if self.buttons.poll(("enter",)) == "enter":
                    break
                self.network_step()
                await asyncio.sleep_ms(10)
            # Flush the response before going back to local-only UI.
            api.pin = None
            if self.wireless and self.wireless.listener:
                for _ in range(50):
                    if not self.wireless.listener or not self.wireless.listener.client:
                        break
                    self.network_step()
                    await asyncio.sleep_ms(10)
        finally:
            api.pin = None
            if self.wireless:
                self.wireless.close()
            self.buttons.reset()

    async def notice(self, title, heading, detail):
        self.menu.notice(title, heading, detail)
        await asyncio.sleep_ms(1400)
        self.buttons.reset()

    async def scan(self, timeout_ms=None):
        deadline = None if timeout_ms is None else ticks_add(ticks_ms(), timeout_ms)
        next_poll = ticks_ms()
        while deadline is None or ticks_diff(deadline, ticks_ms()) > 0:
            health.progress()
            now = ticks_ms()
            if ticks_diff(now, next_poll) >= 0:
                card = self.reader.read_card()
                if card is not None:
                    return card
                next_poll = ticks_add(now, RFID_POLL_MS)
            if deadline is not None:
                # Keep navigation responsive while the admin is waiting for a tag.
                if self.buttons.poll(("enter",)) == "enter":
                    return None
            await asyncio.sleep_ms(RFID_POLL_MS if deadline is None else 5)
        await self.notice("RFID", "Timeout", "No new tag")
        raise SessionExpired()

    async def admin_step(self, timeout_ms=5000):
        """Use the same signed step for menu positions, users and brew time. OK confirms."""
        action = await self.buttons.wait(timeout_ms=timeout_ms)
        if action is None:
            raise SessionExpired()
        if action == "enter":
            return 0
        return 1 if action == "up" else -1

    async def choose(self, title, options, selected=0, timeout_ms=5000):
        while True:
            self.menu.options(title, options, selected)
            step = await self.admin_step(timeout_ms)
            if step == 0:
                return selected
            selected = (selected + step) % len(options)

    async def edit_brew_time(self):
        draft = self.brew_time
        while True:
            self.menu.show_set_time_menu(draft)
            step = await self.admin_step(15000)
            if step == 0:
                self.admin.change("admin", "duration", seconds=draft)
                return
            draft = max(1, min(255, draft + step))

    async def edit_user(self, adding):
        title = "Add user" if adding else "Reset user"
        self.menu.show_tag_prompt(title)
        card = await self.scan(10000)
        if card is None:
            return
        target = self.users.get_user(card)
        if adding:
            if target is not None:
                await self.notice(title, "Exists", "Already added")
            else:
                self.admin.change("admin", "create", card)
                await self.notice(title, "Added", "User registered")
        elif target is None:
            await self.notice(title, "Unknown", "Unregistered tag")
        elif await self.choose(title, ("Cancel", "Reset counter")) == 1:
            self.admin.change("admin", "reset", card, confirm=True)
            await self.notice(title, "Reset", "Counter cleared")

    async def show_users(self):
        users = list(self.users.users.values())
        index = 0
        while True:
            self.menu.show_all_users(users, index)
            step = await self.admin_step()
            if step == 0:
                return
            index = max(0, min(len(users) - 1, index + step))

    async def admin_tools(self):
        selected = 0
        while True:
            actions = PHONE_ACTIONS if self.wireless else ADMIN_ACTIONS
            selected = await self.choose("Admin tools", actions, selected % len(actions), 15000)
            action = actions[selected]
            if action == "Back":
                return
            if action == "Add user":
                await self.edit_user(True)
            elif action == "Reset user":
                await self.edit_user(False)
            elif action == "User list":
                await self.show_users()
            elif action == "Reset all":
                if await self.choose("Reset all?", ("Cancel", "Reset counters")) == 1:
                    self.admin.change("admin", "resetAll", confirm=True)
                    await self.notice("Counters", "Reset", "Counters cleared")
            elif action == "Brew time":
                await self.edit_brew_time()
            elif action == "Pair phone":
                await self.pair_phone()
                raise SessionExpired()
            elif action == "Revoke phones":
                if await self.choose("Revoke phones?", ("Cancel", "Revoke all")) == 1:
                    self.wireless.api.save_clients({})
                    await self.notice("Phones", "Revoked", "Pair again")

    async def run(self):
        while True:
            self.menu.show_main_menu()
            if slots.trial:
                # Check the display, reader and network initialization before
                # accepting the new image or processing any local operation.
                self.reader.read_card()
                if not self.wireless:
                    raise RuntimeError("No management service")
                self.wireless.poll()
                if self.wireless.direct and not self.wireless.listener:
                    raise RuntimeError("No AP listener")
                slots.confirm(FIRMWARE_VERSION)
            card = await self.idle_scan()
            user = self.users.get_user(card)
            self.buttons.reset()
            if user is None:
                await self.notice("RFID", "Unknown", "Unregistered tag")
                continue

            if user.privileges == "admin":
                try:
                    while await self.choose("Admin", ("Brew coffee", "Admin tools")) == 1:
                        await self.admin_tools()
                except SessionExpired:
                    continue
            else:
                self.menu.show_user_main_menu(user.coffee_count)
                if await self.buttons.wait(("enter",)) != "enter":
                    continue

            await run_brew(user, self.users, self.menu, self.brew_time)


async def main(watchdog):
    while True:
        app = None
        try:
            app = App()
            health.ready(watchdog)
            health.progress()
            await app.run()
        except OSError as exc:
            relay.relay_off()
            if slots.trial:
                raise
            # A handled retry with GP22 off is still foreground progress.
            # Never refresh from a background task during a driver stall.
            health.progress()
            print("BrewGuard I/O error:", exc)
            await asyncio.sleep_ms(1500)
        finally:
            relay.relay_off()
            if app and app.wireless:
                app.wireless.close()


def boot():
    relay.relay_off()
    # Service boot leaves the relay off and stays at the USB console. WDT
    # cannot be stopped once armed, so sample the physical keys first.
    if all(Pin(gpio, Pin.IN, Pin.PULL_UP).value() == 0
           for key, gpio in board.BUTTON_PINS if key in ("up", "down")):
        print("BrewGuard maintenance")
        return
    from machine import WDT
    asyncio.run(main(WDT))


if __name__ == "__main__":
    boot()
