# BrewGuard / CafeTrack

## Projektstruktur

- `firmware/main.py` ist der Einstiegspunkt für Raspberry Pi Pico mit MicroPython. `firmware/menu.py` rendert die Oberfläche für 128 × 64 Pixel.
- `board.py` enthält die produktive Pinbelegung. `buttons.py`, `relay.py`, `rfid_reader.py`, `mfrc522.py` und `lib/oled/` kapseln die Hardware.
- `user_manager.py` verwaltet die RFID-IDs, Rollen und Zähler. `users.txt` und `brew_time.txt` sind persistente Gerätedaten. Das CSV-Format `RFID-ID,Zähler,Rolle` und die dezimal kodierten Little-Endian-UIDs für bestehende Tags erhalten.
- `archive/firmware/main_old.py` ist historisch. `tools/diagnostics/main_button_diagnostics.py` ist ein separates Diagnoseprogramm.
- Die KiCad-Quellen unter `hardware/pcb/` sind die Referenz für die beiden Platinen, insbesondere `Edge.Cuts` und die Montagebohrungen. `archive/enclosure/` enthält ältere Entwürfe. Der RC522-STEP unter `hardware/reference/` dient als mechanische Referenz.

## Änderungen an Firmware und Gehäuse

- Pinbelegungen mit KiCad und dem tatsächlichen Aufbau abgleichen. Die vorhandene Tastatur hat drei aktive Low-Taster gegen GND für Hoch, Runter und Bestätigen.
- GPIO 22 startet ausgeschaltet. Die Relaisabschaltung muss auch bei Fehlern und Abbruch funktionieren. OLED-Ausgaben und Flash-Schreibvorgänge nach Ablauf der Brühzeit erst nach dem Abschalten ausführen.
- Bei Treiberänderungen zwischen Kartenabwesenheit und Busfehler unterscheiden. Auf dem Pico zusätzlich Kaltstart, erneutes Auflegen und liegen gelassene Tags sowie Prellen direkt am Gerät prüfen.
- Beim Gehäuse Platinenrevision, Bauteilhöhen, Steckerfreiraum und Toleranzen für Steckverbindungen dokumentieren. CAD-Quelle und druckorientierte Exporte gemeinsam aktualisieren.
- Die separate SMD-Tastatur mit Würth 430753034832 behält die drei bisherigen Tasterpositionen bei. Die Druckachsen unter `hardware/enclosure/p1s/SMD-430753034832/` sind für 3,4 mm Tasterhöhe ausgelegt. Bei Gehäuseänderungen beide Komplettplatten mit identischem Deckel aktualisieren.
- Die KiCad-Projektdateien je Platine zusammenhalten. Vorhandene Benutzerdaten im Repository liegen unter `data/`. Live-Benutzerdaten vor einem Firmware-Upload sichern.

## Prüfung

- Unter Windows mit `py -B -m unittest discover -s tests -v` die Host-Regressionstests ausführen. Die Host-Tests ersetzen weder die Prüfung auf dem RP2040 noch eine physische Passprobe.
- `tests/test_housing.py` vergleicht die sieben Teile in `hardware/enclosure/p1s/BrewGuard-P1S.3mf` mit den STL-Dateien und den Bohrdaten der Platinen v0.1. Bei einer neuen Platinenrevision auch die Referenzarchive und das Koordinatensystem prüfen.
- Mit `git diff --check` den Patch prüfen. Auf dem Pico Firmware inklusive `lib/oled/` übertragen. Eigene Benutzer- und Brühzeitdateien behalten.
