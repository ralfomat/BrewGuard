BrewGuard Firmware v0.3.3

This build is adapted for buttons wired to GND.

Use this version if:
- your buttons switch the GPIO input to GND
- you want the Pico internal pull-ups to hold the idle state

Electrical logic:
- released = HIGH
- pressed  = LOW

Included files:
- main.py                     -> normal BrewGuard firmware
- main_button_diagnostics.py  -> button / EMC diagnostics
