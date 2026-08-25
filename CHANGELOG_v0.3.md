# BrewGuard Firmware v0.3

## UI redesign

- New consistent monochrome UI design system
- Fixed header with separator line
- Inverted selection rows in admin menus
- Cleaner Brew / Admin home screens
- Reduced text density and improved hierarchy
- Modern READY / DONE / error states
- New live brewing screen with progress bar and countdown
- Coffee number displayed consistently in headers
- Unified footer action layout for dialogs
- Existing v0.2 safety, RFID, persistence and EMV improvements retained

## Firmware behavior

- Brew screen updates once per second
- Buttons remain intentionally disabled while brewing
- Coffee counter is persisted only after a completed brew cycle
- Relay fail-safe via try/finally remains active
