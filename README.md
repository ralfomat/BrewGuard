# BrewGuard

BrewGuard adds RFID access and per-user brew counts to a coffee machine. A
Raspberry Pi Pico runs the MicroPython firmware and controls a relay for the
machine's low-voltage input. An OLED and three buttons let users start a brew
and administrators manage tags and counters.

[Quick Start](#quick-start) · [Print Files](#print-files-for-the-bambu-lab-p1s) ·
[PCB Design](#pcb-design) · [Licensing](#licensing)

![Assembled BrewGuard enclosure with an OLED display and three buttons](docs/assembly/Montiert.png)

## Quick Start

**Have a prepared BrewGuard 0.7.1?** Install [BrewGuardApp](https://github.com/ralfomat/BrewGuardApp), join the network with the private Wi-Fi card and scan the underside label in the app. Use your admin tag and choose **Admin tools → Pair phone** to obtain the six-digit approval code. [Setup and label printing](docs/MOBILE.md#customer-setup-and-printing)

The following steps are for builders and service technicians.

You need a Raspberry Pi Pico, an MFRC522/RC522 reader and compatible RFID tags,
a 128 × 64 I²C SSD1306 OLED, three momentary buttons, and the BrewGuard
mainboard or equivalent low-voltage relay circuit.

### 1. Connect the hardware

The table uses Pico GPIO numbers (GP), as defined in
[`firmware/board.py`](firmware/board.py).

| Function | Connection |
|---|---|
| SSD1306, address `0x3C` | I²C0, SDA GP16 and SCL GP17 |
| MFRC522 | SPI0, SCK GP2, MISO GP4, MOSI GP7, CS (often marked SDA) GP5, and RST GP18 |
| Up, OK, Down | GP12, GP11, and GP10, each switched to GND |
| Relay driver | GP22, active high |

Use a shared ground and power the RC522 from 3.3 V. Verify that the OLED's
SDA and SCL pull-ups are to 3.3 V before connecting them to the Pico. The
v0.1 mainboard supplies the OLED from USB VBUS, so the module's actual I²C
levels depend on its pull-ups. Leave the coffee machine disconnected while
setting up the Pico. [Pico datasheet](https://datasheets.raspberrypi.com/pico/pico-datasheet.pdf)

### 2. Install MicroPython and upload BrewGuard

1. If MicroPython is missing, download the UF2 for your exact Pico model.
   Hold **BOOTSEL** while connecting the Pico over USB, then copy the UF2 to
   the drive that appears. The Pico reboots after the copy.
   [MicroPython downloads](https://micropython.org/download/)
2. Back up the entire device privately before upgrading. For phone updates use
   the [one-time USB installation](docs/MOBILE.md#one-time-installation-and-recovery)
   with the matching public key and skip step 3. For a fresh local-only installation,
   open the repository root in VS Code with the MicroPico extension.
3. Run **MicroPico: Upload Project to Board** from the Command Palette.
   The project's sync folder is `firmware/`. On the Pico, confirm that
   `main.py` is at the device root and the OLED library is under `/lib/oled/`.
   [MicroPico documentation](https://github.com/paulober/MicroPico)

### 3. Register the first admin tag

With firmware 0.6.0 or later, hold **Up + Down** during a cold start for USB service.
This keeps the watchdog unarmed for the console. Release both keys after startup.

Close the MicroPico serial console to free the USB serial port. From a terminal
in the repository root, install [mpremote](https://docs.micropython.org/en/latest/reference/mpremote.html)
and copy the [setup script](tools/diagnostics/setup_admin.py) to the Pico.

```sh
python -m pip install mpremote
mpremote fs cp tools/diagnostics/setup_admin.py :setup_admin.py + repl
```

In the Pico console, press **Ctrl-C** if BrewGuard is running, then enter
these two lines at the `>>>` prompt.

```python
import setup_admin
setup_admin.setup_admin()
```

Hold the admin tag over the reader when prompted. The script prints its decimal
ID. Type **YES** to create the admin record at a brew count of zero in
`users.txt`. Existing users are preserved. If an admin already exists, use
that admin tag. Leave the console with **Ctrl-]**, remove the tag, and reset
the Pico. [Device data guide](data/README.md)

### 4. Set the brew duration and make the first coffee

1. Wait until the OLED shows **Ready**, then hold the admin tag over the
   reader. On the **Admin** screen, select **Admin tools**, then **Brew time**.
   Use Up and Down to set the relay pulse duration required by your machine,
   and press OK to save.
2. With the coffee machine still disconnected, choose **Back** at the end of
   the **Admin tools** list and select
   **Brew coffee** to check that the relay turns off at the end of the
   countdown. This dry run increments the admin counter. Remove the tag briefly
   before scanning it again.
3. Connect the verified low-voltage control input and prepare the coffee machine.
   Scan the admin tag again, select **Brew coffee**, and press OK. When the
   OLED shows **Done**, the relay pulse has finished and the brew count has
   been saved.
4. To register another tag, choose **Admin tools → Add user** and present
   that tag. A regular user can then scan their tag and press OK to brew.

## Repository Layout

| Directory | Contents |
|---|---|
| [`firmware/`](firmware/) | MicroPython application and OLED library for the Raspberry Pi Pico |
| [`hardware/pcb/`](hardware/pcb/) | KiCad projects and fabrication files for the mainboard and keypad |
| [`hardware/enclosure/`](hardware/enclosure/) | Enclosure CAD, print files, and assembly guides |
| [`hardware/reference/`](hardware/reference/) | Mechanical reference model for the RC522 module |
| [`docs/assembly/`](docs/assembly/) | Assembly images, interactive 3D viewer, and GLB model |
| [`tests/`](tests/) | Firmware and enclosure checks |
| [`tools/diagnostics/`](tools/diagnostics/) | Standalone button diagnostics |
| [`data/`](data/) | Setup instructions for local RFID user and brew duration files |

## Enclosure and 3D Views

The freestanding enclosure measures **108 × 88 × 42.8 mm**, excluding the
protruding buttons. The press-fit lid holds the 0.96-inch OLED display, three
button plungers for Up, Down, and OK, and the RC522 module beneath the marked
RFID scan area. Both the screw-mounted USB-C power breakout and the three
J3 wire entries face the rear. The lid covers the screw access recess when
closed. Lift it off to reach the three terminal screws through the slide-in
guide. The Pico's own USB port is internal, so complete USB setup before
installing the mainboard.

[Rear view](docs/assembly/Rueckseite.png) ·
[Terminal access with the lid removed](docs/assembly/Anschluesse.png)

[Interactive 3D viewer (HTML file)](docs/assembly/BrewGuard.html) ·
[3D model (GLB)](docs/assembly/BrewGuard.glb) ·
[Circuit board overview](docs/assembly/Platinen.png)

Download the HTML file and open it locally to switch between the E-Switch
through-hole keypad and the Würth SMD version. The GLB shows the E-Switch version.

| Interior View | Exploded View |
|---|---|
| ![Transparent enclosure showing the installed circuit boards](docs/assembly/Durchsicht.png) | ![Exploded view of the lid, display, button plungers, circuit boards, and base](docs/assembly/Explosion.png) |

### Print Files for the Bambu Lab P1S

| Build Plate | Parts | PETG | Estimated Print Time |
|---|---|---:|---:|
| [Complete enclosure for the TL6100DF130QP keypad](hardware/enclosure/p1s/BrewGuard-P1S.3mf) | Base, lid, J3 guide, three hollow caps, and two RC522 clips | Approx. 99 g | 3 h 03 min |
| [Complete enclosure for the SMD keypad](hardware/enclosure/p1s/SMD-430753034832/BrewGuard-P1S-SMD.3mf) | Base, lid, J3 guide, three SMD plungers, and two RC522 clips | Approx. 99 g | 3 h 05 min |
| [SMD button plungers for the existing lid](hardware/enclosure/p1s/SMD-430753034832/Tasterachsen-3x.3mf) | Three identical plungers | Approx. 1.27 g | 16 min |

Bambu Studio estimates use a P1S with a 0.4 mm nozzle, a 0.20 mm layer height,
and no supports. The 3MF files include the part geometry and build plate layout.
[Printing and assembly guide](hardware/enclosure/p1s/README.md)

**Check the keypad before ordering boards.** The TL6100DF130QP caps fit a
10 mm actuator height. The v0.1 keypad uses the correct 7.62 × 5.08 mm pin
spacing, but its 0.813 mm drills are smaller than the 0.95 ± 0.05 mm holes
in the [E-Switch layout](https://sten-eswitch-13110800-production.s3.amazonaws.com/system/asset/product_line/data_sheet/172/TL6100.pdf#page=2).


## PCB Design

![BrewGuard mainboard](hardware/pcb/mainboard/Coffee-Guard%20PCB.png)
BrewGuard Mainboard v0.1

![BrewGuard keypad](hardware/pcb/keypad/keyboard.png)
BrewGuard Keyboard v0.1

## Optional mobile administration

The [BrewGuard app](https://github.com/ralfomat/BrewGuardApp) targets Android
and iOS. The wireless target is the **Pico 2 W**. Firmware 0.7.1 can
[host a private Wi-Fi network](docs/MOBILE.md#direct-wi-fi-without-a-router)
for the phone or join an existing LAN. Local controls work offline. Follow the
[USB provisioning and migration guide](docs/MOBILE.md) before enabling TLS.
The app supports encrypted backup and restore, named phones and individual
revocation. In 0.7.1, the watchdog arms ten seconds after initialization or
before the first brew, whichever comes first. See [USB maintenance](docs/MOBILE.md#watchdog-and-maintenance)
before attaching a serial IDE.
The host simulator is separate from the machine. Hardware qualification is
still pending. No phone command starts a brew.

### Update from a phone

Save one `BrewGuard-VERSION.bgfw` on your phone, connect to the controller
and choose **Device → Update firmware**. Confirm the version and wait for
**Firmware ready**. Power-cycle the controller and verify the new version.
The Pico verifies the signature and tries the update in a separate slot.
Tags, counts, brew time and paired phones stay in place.
See [signed firmware packages](docs/MOBILE.md#signed-firmware-packages)
for the first USB setup, release signing and recovery.

## Firmware Data and Testing

Each line in `users.txt` contains a decimal tag ID, a brew count, and a role
(`admin` or `user`), separated by commas. A named record also carries a fourth
`v2:` field containing the hex-encoded UTF-8 name. If a tag ID is duplicated or a record
is invalid, the firmware stops loading the file. The OLED displays “Read error”
and the serial console reports the line number. The file stays available for
correction. “Count not saved” means the brew relay pulse finished but the
counter update failed.

Install optional test dependencies with
`py -m pip install cryptography -r tools/mobile/requirements-label.txt pypdfium2 zxing-cpp`.
Run the host tests with `py -B -m unittest discover -s tests -v`. The tests
check the firmware and compare the 3MF build plate with the STL files and drill
data for both PCBs. On the assembled device, check cold boot, RFID read range,
the relay pulse, button travel, and recovery after a bus error.

## Licensing

A project-wide license for the BrewGuard firmware, hardware, and documentation
is pending. See the [third-party notices](THIRD_PARTY_NOTICES.md) for bundled
code and assets.
