# BrewGuard Firmware v0.3.2

## Button input fix

v0.3.1 could reject all button input if any other keyboard GPIO was noisy or
remained HIGH. This was caused by the global multi-key/release validation.

v0.3.2 changes the filter to per-button validation:

- each button is evaluated independently
- 60 ms stable HIGH required for a valid press
- 50 ms stable LOW required for release
- only the recognized button must be released
- noise on another button input no longer blocks operation
- existing PULL_DOWN / active-HIGH hardware remains unchanged

All other v0.3.1 functionality is retained.
