# Third-Party Notices

These notices document the terms identified for bundled components. A
repository-wide license for BrewGuard's own code, hardware, and documentation
is pending.

| Component | Source and license information |
|---|---|
| OLED library in `firmware/lib/oled/` | The package metadata for Yeison Cardona's `micropython-oled` 1.13 lists GNU GPL without a version. The bundled copy includes BrewGuard changes. [Package metadata](firmware/lib/micropython_oled-1.13.dist-info/METADATA) · [Upstream package](https://pypi.org/project/micropython-oled/1.13/) |
| GFX port in `firmware/lib/oled/gfx.py` | Its file header credits Tony DiCola and original GFX author Phil Burgess and identifies the port as MIT-licensed. [File header](firmware/lib/oled/gfx.py) |
| Three.js in the assembly viewer | MIT license. The full notice is embedded in the HTML viewer. [Assembly viewer](docs/assembly/BrewGuard.html) |

Before selecting a project-wide license, verify the exact GPL terms of the
bundled OLED release, the provenance of the RFID and display drivers, and the
redistribution terms of the generated font tables and the RC522 reference model.
