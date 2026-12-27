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


## Gehäuse und 3D-Ansichten

Das freistehende Gehäuse misst **108 × 88 × 42,8 mm** ohne Tasterüberstand.
Der Steckdeckel trägt das 0,96-Zoll-OLED, die drei Tasterachsen für Hoch,
Runter und OK sowie das RC522-Modul unter der markierten Lesefläche.
Im Unterteil sitzen das Mainboard und der Raspberry Pi Pico.

![Zusammengebautes BrewGuard-Gehäuse mit OLED und drei Tastern](Housing/P1S/Ansicht/Montiert.png)

[Drehbare 3D-Ansicht (HTML)](Housing/P1S/Ansicht/BrewGuard.html) ·
[3D-Modell (GLB)](Housing/P1S/Ansicht/BrewGuard.glb) ·
[Alle Platinen im Überblick](Housing/P1S/Ansicht/Platinen.png)

| Innenansicht | Explosionsansicht |
|---|---|
| ![Transparentes Gehäuse mit eingebauten Platinen](Housing/P1S/Ansicht/Durchsicht.png) | ![Deckel, Display, Tasterachsen, Platinen und Unterteil in Explosionsansicht](Housing/P1S/Ansicht/Explosion.png) |

### Druckdateien für den Bambu Lab P1S

| Druckplatte | Bestückung | PETG | Geschätzte Zeit |
|---|---|---:|---:|
| [Komplettgehäuse für THT-Tastatur](Housing/P1S/BrewGuard-P1S.3mf) | Unterteil, Deckel, drei THT-Tasterkappen, zwei RC522-Halteclips | ca. 95 g | 2 h 49 min |
| [Komplettgehäuse für SMD-Tastatur](Housing/P1S/SMD-430753034832/BrewGuard-P1S-SMD.3mf) | Unterteil, Deckel, drei SMD-Tasterachsen, zwei RC522-Halteclips | ca. 95 g | 2 h 50 min |
| [Drei SMD-Tasterachsen für den vorhandenen Deckel](Housing/P1S/SMD-430753034832/Tasterachsen-3x.3mf) | Drei identische Achsen | ca. 1,27 g | 16 min |

Die Schätzungen stammen aus Bambu Studio mit P1S, 0,4-mm-Düse,
0,20 mm Schichthöhe und ohne Stützmaterial. Die 3MF-Dateien enthalten
Geometrie und Platzierung. [Druck- und Montageanleitung](Housing/P1S/README.md)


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

| Funktion | Anschluss |
|---|---|
| SSD1306, Adresse 0x3C | I²C0, SDA GP16, SCL GP17 |
| MFRC522 | SPI0, SCK GP2, MISO GP4, MOSI GP7, CS GP5, RST GP18 |
| Hoch, OK, Runter | GP12, GP11, GP10 gegen GND |
| Relais | GP22, aktiv High |

Ein RFID-Tag öffnet die Benutzersitzung. OK startet den Brühvorgang. Mit einer
Admin-Karte sind zusätzlich Benutzerverwaltung, Zähler und Brühzeit verfügbar.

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
