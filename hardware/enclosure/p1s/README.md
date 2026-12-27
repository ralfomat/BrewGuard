# BrewGuard für den Bambu Lab P1S

[Drehbare 3D-Ansicht im Browser](../../../docs/assembly/BrewGuard.html) · [GLB-Modell](../../../docs/assembly/BrewGuard.glb) · [Durchsicht](../../../docs/assembly/Durchsicht.png) · [Explosionsansicht](../../../docs/assembly/Explosion.png)

Die HTML-Datei lokal in einem Browser mit WebGL 2 öffnen. Über die Schaltfläche
oben lässt sich zwischen THT und SMD wechseln. Das GLB zeigt die THT-Ausführung.
Die Elektronik ist vereinfacht
dargestellt, ohne Verkabelung. Für die SMD-Platine sind der bisherige
Tastaturumriss und die bestätigten Tasterpositionen angenommen. Farben und
OLED-Anzeige illustrieren den Aufbau. Zum Drucken die 3MF-Dateien verwenden.

Freistehendes Gehäuse für Kleinspannung mit drei Tastern, versenktem OLED und
markierter RFID-Lesefläche. Das Gehäuse misst 108 × 88 × 42,8 mm zuzüglich
Tasterüberstand. Vier konische Zapfen halten den Deckel. Seine Blende verdeckt
beim Aufstecken die Aussparung über der Klemme. An der Rückwand bleiben
die drei Drahteinführungen und die verschraubte USB-C-Buchse zugänglich.
Von der Bedienseite aus liegen Display und Tastatur links, die RFID-Antenne rechts.
Der RC522 und der Kreis mit der 0,6 mm tiefen RFID-Gravur sind für den Einsatz
um 4 mm nach vorn gerückt. Unterteil, Einsatz und Deckel gemeinsam ersetzen.

| Rückseite mit Blende | Schraubenzugang bei abgenommenem Deckel |
|---|---|
| ![Rückwand](../../../docs/assembly/Rueckseite.png) | ![Klemme](../../../docs/assembly/Anschluesse.png) |

**Für die SMD-Taster Würth 430753034832** gibt es [drei passende
Tasterachsen und eine eigene Komplettplatte](SMD-430753034832/README.md).
Beide Ausführungen teilen sich denselben Deckel. Für einen reinen Wechsel
auf die SMD-Tastatur genügt der
[Druck der drei Achsen](SMD-430753034832/Tasterachsen-3x.3mf).
Die folgenden Angaben zu den Tasterkappen gelten für die THT-Ausführung.

## Druck

In Bambu Studio [BrewGuard-P1S.3mf](BrewGuard-P1S.3mf) importieren, P1S und
das passende Filament wählen und slicen. Die Datei enthält die Geometrie und
Platzierung für alle acht Teile. Die Druckprofile kommen aus Bambu Studio.

| Bauteil | Anzahl | STL | Editierbare SolidCraft-Quelle |
|---|---:|---|---|
| Unterteil | 1 | [base.stl](base.stl) | [base.sc](base.sc) |
| Deckel | 1 | [lid.stl](lid.stl) | [lid.sc](lid.sc) |
| J3-Einsatz | 1 | [guide.stl](guide.stl) | [guide.sc](guide.sc) |
| Tasterkappen | 3 | [key.stl](key.stl) | [key.sc](key.sc) |
| RC522-Halteclips | 2 | [retainer.stl](retainer.stl) | [retainer.sc](retainer.sc) |

Als Alternative erlaubt der [offene Deckel](lid-open.stl) den Schraubenzugang
bei geschlossenem Gehäuse. Dafür in der Druckplatte nur den Deckel ersetzen.
Die [SolidCraft-Quelle](lid-open.sc) enthält denselben Ausschnitt für das OLED.

Bambu Studio hat alle acht Teile gemeinsam mit dem P1S-Profil ohne Warnung
geslicet. Die Prüfeinstellungen waren Generic PETG, Textured PEI Plate,
0,4-mm-Düse, 0,20 mm Standard, vier Wandlinien, 15 % Füllung und deaktivierte
Stützen. Die Schätzung beträgt 99 g und 3 h 03 min einschließlich Vorbereitung.
Das Unterteil liegt mit der Standfläche und der Deckel mit der Sichtseite
auf dem Druckbett. Den J3-Einsatz mit den drei Löchern auf das Druckbett stellen.

## Rückwand und Klemme

- Das USB-C-Breakout hat eine Frontplatte von 20,1 × 7 × 1,6 mm mit zwei
  Ø-2,2-mm-Bohrungen im Abstand von 16 mm. Die Aufnahme misst 20,8 × 7,7 mm,
  der Durchlass 10,6 × 5,4 mm. Die Sacklöcher sind 5,3 mm tief und haben
  1,65 mm Durchmesser. Die Buchse dient der Versorgung. Für die Programmierung
  den internen Pico-USB vor der Mainboardmontage verwenden.
- J3 misst 15 × 10 × 7,8 mm (B × H × T). Das 5-mm-Raster ist auf Pin 2
  zentriert. Die äußeren Positionen weichen dadurch um je 0,08 mm vom
  KiCad-Raster 5,08 mm ab. Von hinten gesehen liegen die Kontakte der
  Platine v0.1 von links nach rechts in der Reihenfolge **14, 11, 12**.
- Die Drahtkanäle messen je 4 × 5,9 mm. Angenommen sind 4,3 mm Höhe der
  Drahtmitten über der Platine sowie mittige Schraubenachsen über der Pinreihe.
  Der Einsatz sitzt nominell 0,8 mm über der Klemme. Die drei Führungen
  haben 3,4 mm Durchmesser und sind 1,8 mm lang. Die Blende hat seitlich
  und unten je 0,35 mm Spiel. Vor dem endgültigen Zusammenbau prüfen, dass
  die Schraubenköpfe unter den Führungen sitzen und der Einsatz frei bleibt.

## THT-Tastatur

Die Kappen sind für den [E-Switch TL6100DF130QP](https://www.digikey.de/de/products/detail/e-switch/TL6100DF130QP/659872)
mit 10 mm Höhe, 3 mm Schaftdurchmesser und 0,5 mm Hub ausgelegt. Der Schaft
taucht in eine 3,6 mm tiefe Tasche mit 4,2 mm Durchmesser ein. Bei 9,2 mm
Platinenabstand und 2,4 mm Bundhöhe bleiben 0,4 mm Spiel. Die Kappe steht
bei vollem Hub rechnerisch noch 0,7 mm über den Deckel.

**Vor der Platinenbestellung prüfen.** Das Lochraster von 7,62 × 5,08 mm
stimmt überein. Das Fertigungsarchiv der Tastatur v0.1 enthält jedoch
0,813-mm-Bohrungen. Die [E-Switch-Zeichnung](https://sten-eswitch-13110800-production.s3.amazonaws.com/system/asset/product_line/data_sheet/172/TL6100.pdf#page=2)
empfiehlt 0,95 ± 0,05 mm. Eine vorhandene Platine zuerst mit einem Taster prüfen.

## Montage

1. USB-C-Breakout von außen mit zwei M2 × 6 für Kunststoff montieren.
   Das Mainboard mit J3 zur Rückwand auf die vier Abstandshalter
   setzen und mit M2 × 5 fixieren. Die Drahtöffnungen zeigen zur Platinenkante.
2. Den J3-Einsatz mit der offenen Seite nach hinten von oben in die beiden
   Nuten schieben. Die Drähte von hinten zuführen und die Schrauben von
   oben durch den Einsatz erreichen. Zum Nachziehen den Deckel gerade abheben.
3. Die drei Kappen von innen in den Deckel einsetzen. Die Tastaturplatine
   mit den Schaltern zu den Kappen auf die vier Abstandshalter setzen
   und mit M2 × 5 befestigen. Die 8,54 mm hohe
   Stiftleiste J1 hat ohne Gegenstecker 0,66 mm Luft zur Deckelinnenseite.
   Für ein aufgestecktes Kabel J1 auf der Platinenrückseite montieren
   oder die Leitungen direkt anlöten. Vor dem Schließen prüfen, dass
   jede Taste zurückfedert.
4. Das OLED mit den Pins zur Rückwand und dem Glas zur Öffnung einsetzen.
   Die vier Befestigungen haben 22 × 22 mm Lochabstand, passend zur
   26 × 26 mm Modulplatine. Vorgesehen sind M1,6 × 3,5 bis 4.
   Das Fenster misst 23,2 × 12,4 mm und ist auf die aktive Fläche von
   21,74 × 10,86 mm ausgerichtet. [OLED-Maßzeichnung](https://cdn.shopify.com/s/files/1/0264/7629/files/OLED096-636_1024x1024.jpg?v=1536740962)
5. RC522 mit der glatten Platinenrückseite zum Deckel in die 40,8 × 60,8 mm
   Aufnahme setzen. Beim 40 × 60 mm großen Modul bleiben 0,4 mm Spiel pro
   Seite. Die Antennenspule liegt unter der Markierung und der Pinheader
   am kurzen Ende zur Kabelseite. Unter den Lötstellen ist 1 mm freigespart.
   Je einen gedruckten Halteclip auf die seitlichen Sockel schrauben,
   sodass der Clip die Platinenkante übergreift. Dafür M2 × 3 verwenden.
   [BerryBase-Moduldatenblatt](https://www.berrybase.de/en/product-datasheet/019234a3c5c171ba920f13432de927b8/create)
6. Kabel mit Spiel verlegen und die Blende senkrecht in den Einsatz führen.
   Deckel aufstecken und RFID-Reichweite am
   vorgesehenen Stellplatz prüfen. Bei Bedarf rutschhemmende Klebefüße
   anbringen. Vor der Nutzung auf der Kaffeemaschine die Temperatur der
   Stellfläche gegen die Daten des gewählten Filaments prüfen.

## Anpassbare Maße

- `SocketRadius` in `base.sc` und `PlugRadius` in `lid.sc` steuern
  den Steckschluss. Die nominellen Durchmesser sind 4,90 mm für die
  Aufnahme und 4,96 mm am Zapfenansatz. Bei zu engem Sitz zuerst den
  Aufnahmedurchmesser in kleinen Schritten vergrößern.
- `KeyStandoff` im Deckel und `BoardGap` in `key.sc` gleich halten.
  `SwitchHeight`, `FreePlay` und `SocketDiameter` bestimmen die Schaftaufnahme.
- `WireZ` in `base.sc` steuert die Höhe der Drahteinführungen ab Standfläche.
  `ToolY` in `guide.sc` verschiebt die Bohrungen ab der vorderen Einsatzkante.
  `CoverClearance` in `lid.sc` bestimmt das Spiel der Blende.
- `OLEDWidth` und `OLEDHeight` steuern die Fenstergröße. `OLEDX` und
  `OLEDY` verschieben Fenster, Glastasche und Schraubenpositionen gemeinsam.

Die acht M2-Aufnahmen und die drei Tasterachsen wurden in Montagelage
mit den Bohrdateien beider KiCad-Fertigungsarchive abgeglichen. Steckkraft,
Steckerpassung, Tasterhub und Lesereichweite bleiben am ersten physischen
Aufbau zu prüfen.
