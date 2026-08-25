# BrewGuard Firmware v0.3.1

Bugfix release for OLED library compatibility.

- Removed direct calls to SSD1306_I2C.hline(), rect() and fill_rect().
- Added local drawing primitives implemented via display.pixel().
- Keeps the complete v0.3 UI design and progress display.
- No functional changes to RFID, buttons, relay or persistence.
