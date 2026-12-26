## BrewGuard

BrewGuard is a Smart Coffee Access & Analytics System. A solution that transforms regular coffee machines into smart, trackable brewing stations using RFID authentication and real-time monitoring. This system combines hardware and software components to manage coffee machine access and track usage.

## Key Features

-   RFID tag identification for coffee machine access
-   User permission management and access tracking
-   Support for multiple RFID tags and users
- User based tracking of coffee consumption



## Technical Stack

**Hardware**

-   RaspberryPi Pico based RFID reader integration
-   Coffee machine interface with Relay output
- 0.96" OLED Display
- Responsive UI

**Software**

-  Firmware written in MicroPython
-  PCBs designed in KICAD


This project is perfect for offices, shared workspaces, and environments where coffee consumption tracking and access control are essential.


## PCB Design

![Coffee-Guard PCB](https://github.com/user-attachments/assets/fa5381da-e028-4d2a-90a4-283047aab0d7)
BrewGuard Mainboard v0.1

![keyboard](https://github.com/user-attachments/assets/8c86f01f-7387-4c70-9dcd-54cfc227dfe8)
BrewGuard Keyboard v0.1

## Firmware 0.4.0

Die Firmware läuft auf dem Raspberry Pi Pico mit MicroPython. Auf das Gerät
gehören `main.py`, `board.py`, `buttons.py`, `menu.py`, `relay.py`,
`rfid_reader.py`, `mfrc522.py`, `storage.py`, `user_manager.py` und der
Ordner `lib/oled/` in derselben Struktur wie im Repository. Vor dem Update
`users.txt` und `brew_time.txt` vom Pico sichern und am Gerät behalten.
`main_old.py` und `main_button_diagnostics.py` gehören zur Historie bzw. Diagnose.

| Funktion | Anschluss |
|---|---|
| SSD1306, Adresse 0x3C | I²C0, SDA GP16, SCL GP17 |
| MFRC522 | SPI0, SCK GP2, MISO GP4, MOSI GP7, CS GP5, RST GP18 |
| Hoch, OK, Runter | GP12, GP11, GP10 gegen GND |
| Relais | GP22, aktiv High |

Ein RFID-Tag öffnet die Benutzersitzung. OK startet den Brühvorgang. Mit einer
Admin-Karte sind zusätzlich Benutzerverwaltung, Zähler und Brühzeit verfügbar.
Bei „Scan tag“ bricht OK die RFID-Abfrage ab. Der Brühzeit-Editor speichert
erst bei OK. Bei einem Timeout endet die gesamte Admin-Sitzung. Für die
nächste Freigabe mit demselben Tag das Lesefeld kurz
freimachen.

`users.txt` enthält pro Zeile eine dezimale Karten-ID, den Zähler und die
Rolle `admin` oder `user`, durch Kommas getrennt. Bei doppelten IDs oder
ungültigen Datensätzen stoppt der Ladevorgang. Das OLED zeigt „Read error“,
die serielle Konsole nennt die Zeilennummer. Die Datei bleibt zur Korrektur
erhalten. „Count not saved“ bedeutet, dass der Brühimpuls abgeschlossen
wurde und die Aktualisierung des Zählers fehlgeschlagen ist.

Die Host-Prüfung läuft mit `py -B -m unittest discover -s tests -v`.
Sie prüft die Firmware und gleicht die 3MF-Druckplatte mit den STL-Dateien
und den Bohrdaten der beiden Platinen ab.
Am Gerät sind besonders Kaltstart, Lesereichweite im Gehäuse, Relaisimpuls,
Tastenhub und Wiederanlauf nach einem Busfehler zu prüfen.

## Projektprüfung und Gehäuse

- KiCad 10 meldet bei beiden Platinen 0 unverbundene Pads und 0 Abweichungen
  zwischen Schaltplan und Layout. Der Layoutcheck des Mainboards ergibt 18
  Warnungen zu Bestückungsdruck und Footprints. Die Tastatur hat 3 Warnungen
  und 3 Fehler an der rechten Kante der Leiterbahn `/5VB` auf F.Cu.
  Der Kupferabstand beträgt dort 0,262 mm bei 0,500 mm Soll.
- Beim Schaltplancheck meldet KiCad am Mainboard 24 unverbundene Pins,
  7 ungetriebene Versorgungspins, 3 ungetriebene Eingänge und 2 Warnungen.
  Die Meldungen umfassen auch ungenutzte Pico-Anschlüsse und den IRQ-Pin
  des Lesers. Der Tastaturschaltplan besteht den Check ohne Meldungen.
- Am Mainboard liegt J1 Pin 2 für das OLED auf `/VCC` und damit auf VBUS
  des Pico, bei USB-Versorgung nominell 5 V. Die Pull-ups des konkreten
  OLED-Moduls sind im Schaltplan nicht enthalten. Vor dem Anschluss von
  SDA und SCL an den Pico die Ruhepegel am versorgten Modul gegen GND
  prüfen. Bei 5-V-Pull-ups eine Pegelanpassung auf 3,3 V vorsehen.
  [Pico-Datenblatt](https://datasheets.raspberrypi.com/pico/pico-datasheet.pdf#page=8)
  · [RP2040, elektrische Grenzwerte](https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf#page=592)
- Die gemeinsame Leitung der drei Taster heißt im Tastaturprojekt `/5VB`.
  Am Gegenstück J4 auf dem Mainboard ist dafür GND vorgesehen.
  Vor einer neuen Fertigung die Netzbezeichnung und den Leiterbahnabstand
  korrigieren sowie die offenen Schaltplanmeldungen am Mainboard prüfen.
- [Freistehendes Gehäuse für den Bambu Lab P1S](Housing/P1S/README.md)
- [Tasterachsen für die SMD-Tastatur mit Würth 430753034832](Housing/P1S/SMD-430753034832/README.md)
