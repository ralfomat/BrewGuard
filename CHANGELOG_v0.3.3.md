# BrewGuard Firmware v0.3.3

## Button hardware adaptation

This version adapts the firmware to the actual keyboard wiring:
buttons are connected to GND.

### Changes
- button inputs changed from `Pin.PULL_DOWN` to `Pin.PULL_UP`
- button logic changed from active-high to active-low
- valid press now means 60 ms stable LOW
- valid release now means 50 ms stable HIGH
- all UI / RFID / relay / persistence features from v0.3.2 are retained

### Electrical meaning
- not pressed = HIGH
- pressed     = LOW

Also included:
- `main_button_diagnostics.py`
  for testing the GND-wired / active-low buttons and identifying EMC pulses
