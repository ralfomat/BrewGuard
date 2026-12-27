# BrewGuard für den Bambu Lab P1S

[Drehbare 3D-Ansicht im Browser](../../../docs/assembly/BrewGuard.html) · [GLB-Modell](../../../docs/assembly/BrewGuard.glb) · [Durchsicht](../../../docs/assembly/Durchsicht.png) · [Explosionsansicht](../../../docs/assembly/Explosion.png)

Die HTML-Datei lokal in einem Browser mit WebGL 2 öffnen. Die Baugruppe
verwendet die Druckgeometrien der SMD-Version. Die Elektronik ist vereinfacht
dargestellt, ohne Verkabelung. Für die SMD-Platine sind der bisherige
Tastaturumriss und die bestätigten Tasterpositionen angenommen. Farben und
OLED-Anzeige illustrieren den Aufbau. Zum Drucken die 3MF-Dateien verwenden.

Freistehendes Gehäuse für Kleinspannung mit drei Tastern, versenktem OLED und
markierter RFID-Lesefläche. Das Gehäuse misst 108 × 88 × 42,8 mm zuzüglich
Tasterüberstand. Vier konische Zapfen halten den Deckel. Die Griffmulde an der
Bedienseite hilft beim Öffnen, USB und Kabelauslass liegen auf der Gegenseite.
Von der Bedienseite aus liegen Display und Tastatur links, die RFID-Antenne rechts.
Für die korrigierte Montagegeometrie Unterteil, Deckel und alle drei Tasterkappen
aus derselben Druckplatte verwenden.

**Für die SMD-Taster Würth 430753034832** gibt es [drei passende
Tasterachsen und eine eigene Komplettplatte](SMD-430753034832/README.md).
Der Deckel bleibt identisch. Bei einem vorhandenen Gehäuse genügt der
[Druck der drei Achsen](SMD-430753034832/Tasterachsen-3x.3mf).
Die folgenden Angaben zu den Tasterkappen gelten für die THT-Ausführung.

## Druck

In Bambu Studio [BrewGuard-P1S.3mf](BrewGuard-P1S.3mf) importieren, P1S und
das passende Filament wählen und slicen. Die Datei enthält die Geometrie und
Platzierung für alle sieben Teile. Die Druckprofile kommen aus Bambu Studio.

| Bauteil | Anzahl | STL | Editierbare SolidCraft-Quelle |
|---|---:|---|---|
| Unterteil | 1 | [base.stl](base.stl) | [base.sc](base.sc) |
| Deckel | 1 | [lid.stl](lid.stl) | [lid.sc](lid.sc) |
| Tasterkappen | 3 | [key.stl](key.stl) | [key.sc](key.sc) |
| RC522-Halteclips | 2 | [retainer.stl](retainer.stl) | [retainer.sc](retainer.sc) |

Bambu Studio hat alle sieben Teile gemeinsam mit dem P1S-Profil ohne Warnung
geslicet. Die Prüfeinstellungen waren Generic PETG, Textured PEI Plate,
0,4-mm-Düse, 0,20 mm Standard, vier Wandlinien, 15 % Füllung und deaktivierte
Stützen. Die Schätzung beträgt 95 g und 2 h 49 min einschließlich Vorbereitung.
Das Unterteil liegt mit der Standfläche und der Deckel mit der Sichtseite
auf dem Druckbett. Die USB-Öffnung ergibt eine 16-mm-Brücke.

## Montage

1. Mainboard auf den vier Abstandshaltern mit M2 × 5 fixieren. USB am
   Pico von außen anstecken und die Kleinspannungsleitung durch den
   Auslass daneben führen. Die Lage des USB-Ausschnitts basiert auf
   dem KiCad-Pico-Footprint und einer direkt montierten Pico-Platine.
2. Die drei Kappen von innen in den Deckel einsetzen. Die Tastaturplatine
   mit den Schaltern zu den Kappen auf die vier Abstandshalter setzen
   und mit M2 × 5 befestigen. Die Kappen sind für 4,7 mm Aktuatorhöhe
   ausgelegt. Bei 9,20 mm Abstand und 4,35 mm Kappenflansch bleiben
   rechnerisch 0,15 mm freier Weg bis zum Taster. Die 8,54 mm hohe
   Stiftleiste J1 hat ohne Gegenstecker 0,66 mm Luft zur Deckelinnenseite.
   Für ein aufgestecktes Kabel J1 auf der Platinenrückseite montieren
   oder die Leitungen direkt anlöten. Vor dem Schließen prüfen, dass
   jede Taste zurückfedert.
3. Das OLED mit den Pins zur Kabelseite und dem Glas zur Öffnung einsetzen.
   Die vier Befestigungen haben 22 × 22 mm Lochabstand, passend zur
   26 × 26 mm Modulplatine. Vorgesehen sind M1,6 × 3,5 bis 4.
   Das Fenster misst 23,2 × 12,4 mm und ist auf die aktive Fläche von
   21,74 × 10,86 mm ausgerichtet. [OLED-Maßzeichnung](https://cdn.shopify.com/s/files/1/0264/7629/files/OLED096-636_1024x1024.jpg?v=1536740962)
4. RC522 mit der glatten Platinenrückseite zum Deckel in die 40,8 × 60,8 mm
   Aufnahme setzen. Beim 40 × 60 mm großen Modul bleiben 0,4 mm Spiel pro
   Seite. Die Antennenspule liegt unter der Markierung und der Pinheader
   am kurzen Ende zur Kabelseite. Unter den Lötstellen ist 1 mm freigespart.
   Je einen gedruckten Halteclip auf die seitlichen Sockel schrauben,
   sodass der Clip die Platinenkante übergreift. Dafür M2 × 3 verwenden.
   [BerryBase-Moduldatenblatt](https://www.berrybase.de/en/product-datasheet/019234a3c5c171ba920f13432de927b8/create)
5. Kabel mit Spiel verlegen, Deckel aufstecken und RFID-Reichweite am
   vorgesehenen Stellplatz prüfen. Bei Bedarf rutschhemmende Klebefüße
   anbringen. Vor der Nutzung auf der Kaffeemaschine die Temperatur der
   Stellfläche gegen die Daten des gewählten Filaments prüfen.

## Anpassbare Maße

- `SocketRadius` in `base.sc` und `PlugRadius` in `lid.sc` steuern
  den Steckschluss. Die nominellen Durchmesser sind 4,90 mm für die
  Aufnahme und 4,96 mm am Zapfenansatz. Bei zu engem Sitz zuerst den
  Aufnahmedurchmesser in kleinen Schritten vergrößern.
- `KeyStandoff` und `KeyOpening` im Deckel sowie `StemRadius` und
  `FlangeHeight` in `key.sc` steuern den Sitz der Tasterkappen.
  Bei Änderungen der Abstandshöhe den Flansch um denselben Betrag anpassen.
- `OLEDWidth` und `OLEDHeight` steuern die Fenstergröße. `OLEDX` und
  `OLEDY` verschieben Fenster, Glastasche und Schraubenpositionen gemeinsam.

Die acht M2-Aufnahmen und die drei Tasterachsen wurden in Montagelage
mit den Bohrdateien beider KiCad-Fertigungsarchive abgeglichen. Steckkraft,
Steckerpassung, Tasterhub und Lesereichweite bleiben am ersten physischen
Aufbau zu prüfen.
