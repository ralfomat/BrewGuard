"""Enroll the first BrewGuard admin from a USB console with firmware installed."""

from utime import sleep_ms, ticks_diff, ticks_ms

from rfid_reader import RFIDReader
from user_manager import UserManager


SCAN_TIMEOUT_MS = 30_000
POLL_INTERVAL_MS = 75


def scan_tag(reader):
    start = ticks_ms()
    while ticks_diff(ticks_ms(), start) < SCAN_TIMEOUT_MS:
        card_id = reader.read_card()
        if card_id is not None:
            return card_id
        sleep_ms(POLL_INTERVAL_MS)
    return None


def setup_admin():
    users = UserManager()
    users.load_users()
    if any(user.privileges == "admin" for user in users.users.values()):
        print("An administrator already exists. Use the existing admin tag.")
        return

    reader = RFIDReader()
    print("Hold the first admin tag over the reader within 30 seconds.")
    card_id = scan_tag(reader)
    if card_id is None:
        print("No tag detected. Run this script again to retry.")
        return

    print("Detected decimal tag ID:", card_id)
    if users.get_user(card_id) is not None:
        print("This tag already belongs to a user. Choose an unregistered tag.")
        return

    if input("Type YES to register this tag as an admin: ").strip() != "YES":
        print("Setup cancelled.")
        return

    users.add_user(card_id, "admin")
    print("Admin saved to users.txt. Remove the tag and reset the Pico.")


if __name__ == "__main__":
    try:
        setup_admin()
    except KeyboardInterrupt:
        print("\nSetup interrupted.")
    except OSError as exc:
        print("Setup failed:", exc)
        raise
