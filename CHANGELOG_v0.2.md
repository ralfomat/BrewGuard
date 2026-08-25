# BrewGuard Firmware v0.2

## Changes

- Added robust EMV button filtering:
  - 80 ms stable press
  - 50 ms stable release
  - simultaneous multi-key activity rejected
- RFID reader is initialized once instead of on every poll.
- Main RFID polling is limited to a 75 ms interval.
- Fixed MFRC522 IRQ polling logic that used C-style bitwise negation.
- Fixed `antenna_on()` bit test.
- Fixed invalid `MFRC522_PcdSelect()` call for long UIDs.
- Relay output explicitly starts in OFF state.
- Brew sequence uses `try/finally` so relay is switched OFF on exceptions.
- Coffee counter is saved after a completed brew cycle.
- User object no longer writes the complete user database on every local change.
- Reset-all writes `users.txt` only once.
- Invalid `users.txt` lines are skipped instead of aborting startup.
- User cache is cleared before reloading.
- User data is first written to `users.tmp` and then renamed.
- Missing menu timeouts added to Show All Users and Reset All confirmation.
- Admin-main selection is separated from local dialog selections.
