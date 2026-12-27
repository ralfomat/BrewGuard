## BrewGuard

BrewGuard is a Smart Coffee Access & Analytics System. A solution that transforms regular coffee machines into smart, trackable brewing stations using RFID authentication and real-time monitoring. This system combines hardware and software components to manage coffee machine access and track usage.

## Key Features

- RFID tag identification for coffee machine access
- User permission management and access tracking
- Support for multiple RFID tags and users
- User based tracking of coffee consumption



## Technical Stack

**Hardware**

- RaspberryPi Pico based RFID reader integration
- Coffee machine interface with Relay output
- 0.96" OLED Display
- Responsive UI

**Software**

- Firmware written in MicroPython
- PCBs designed in KICAD


This project is perfect for offices, shared workspaces, and environments where coffee consumption tracking and access control are essential.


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
| [`archive/`](archive/) | Earlier firmware and enclosure designs |

## Enclosure and 3D Views

The freestanding enclosure measures **108 × 88 × 42.8 mm**, excluding the
protruding buttons. The press-fit lid holds the 0.96-inch OLED display, three
button plungers for Up, Down, and OK, and the RC522 module beneath the marked
RFID scan area. The base houses the mainboard and Raspberry Pi Pico.

![Assembled BrewGuard enclosure with an OLED display and three buttons](docs/assembly/Montiert.png)

[Interactive 3D viewer (HTML file)](docs/assembly/BrewGuard.html) ·
[3D model (GLB)](docs/assembly/BrewGuard.glb) ·
[Circuit board overview](docs/assembly/Platinen.png)

Download the HTML file and open it locally in a browser to rotate and zoom the model.

| Interior View | Exploded View |
|---|---|
| ![Transparent enclosure showing the installed circuit boards](docs/assembly/Durchsicht.png) | ![Exploded view of the lid, display, button plungers, circuit boards, and base](docs/assembly/Explosion.png) |

### Print Files for the Bambu Lab P1S

| Build Plate | Parts | PETG | Estimated Print Time |
|---|---|---:|---:|
| [Complete enclosure for the through-hole keypad](hardware/enclosure/p1s/BrewGuard-P1S.3mf) | Base, lid, three button caps, and two RC522 retaining clips | Approx. 95 g | 2 h 49 min |
| [Complete enclosure for the SMD keypad](hardware/enclosure/p1s/SMD-430753034832/BrewGuard-P1S-SMD.3mf) | Base, lid, three SMD button plungers, and two RC522 retaining clips | Approx. 95 g | 2 h 50 min |
| [SMD button plungers for the existing lid](hardware/enclosure/p1s/SMD-430753034832/Tasterachsen-3x.3mf) | Three identical plungers | Approx. 1.27 g | 16 min |

Bambu Studio estimates use a P1S with a 0.4 mm nozzle, a 0.20 mm layer height,
and no supports. The 3MF files include the part geometry and build plate layout.
[Printing and assembly guide](hardware/enclosure/p1s/README.md)


## PCB Design

![Coffee-Guard PCB](https://github.com/user-attachments/assets/fa5381da-e028-4d2a-90a4-283047aab0d7)
BrewGuard Mainboard v0.1

![keyboard](https://github.com/user-attachments/assets/8c86f01f-7387-4c70-9dcd-54cfc227dfe8)
BrewGuard Keyboard v0.1

## Firmware 0.4.0

The firmware runs on a Raspberry Pi Pico with MicroPython. Upload the contents of
[`firmware/`](firmware/) to the Pico so that `main.py` is at the device root
and the OLED library is under `/lib/oled/`. This repository sets
`micropico.syncFolder` to `firmware` for the MicroPico project upload.

Before updating, back up the Pico's `users.txt` and `brew_time.txt`. For a new
device, create the files using the [device data guide](data/README.md), then copy
them separately to the device root.

| Function | Connection |
|---|---|
| SSD1306, address 0x3C | I²C0, SDA GP16, SCL GP17 |
| MFRC522 | SPI0, SCK GP2, MISO GP4, MOSI GP7, CS GP5, RST GP18 |
| Up, OK, Down | GP12, GP11, and GP10, each switched to GND |
| Relay | GP22, active high |

Tap an RFID tag to start a user session, then press OK to start brewing. An
admin tag also gives access to user management, brew counters, and the brew
duration setting.

Each line in `users.txt` contains a decimal tag ID, a brew count, and a role
(`admin` or `user`), separated by commas. If a tag ID is duplicated or a record
is invalid, the firmware stops loading the file. The OLED displays “Read error”
and the serial console reports the line number. The file stays available for
correction. “Count not saved” means the brew relay pulse finished but the
counter update failed.

Run the host tests with `py -B -m unittest discover -s tests -v`. The tests
check the firmware and compare the 3MF build plate with the STL files and drill
data for both PCBs. On the assembled device, check cold boot, RFID read range,
the relay pulse, button travel, and recovery after a bus error.
