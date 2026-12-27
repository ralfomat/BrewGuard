# Tasterachsen für Würth WS-TASV 430753034832

Für Hoch, Runter und OK je eine identische Achse drucken. Die Kappe,
der Haltebund und der Druckfuß bilden ein Teil. Die Komplettplatte enthält
denselben [Deckel mit J3-Blende und Klemmeneinsatz](../README.md) wie die
THT-Version. Die Tasterpositionen bleiben unverändert. Vorausgesetzt ist die
vorhandene SMD-Platine mit 9,2 mm Abstand zwischen Platinenoberseite
und Deckelinnenseite. Die THT-Platine v0.1 im Repository hat andere Lötflächen.

![Tasterachse mit abgerundeter Kappe oben und Druckfuß unten](plunger.png)

## Druckdateien

- [Drei Achsen für den vorhandenen Deckel](Tasterachsen-3x.3mf)
- [Komplettes Gehäuse mit drei SMD-Achsen](BrewGuard-P1S-SMD.3mf)
- [Eine Achse als STL](plunger.stl) · [STEP](plunger.step) · [SolidCraft](plunger.sc)

Die 3MF-Dateien enthalten Geometrie und Platzierung. In Bambu Studio
den P1S, Generic PETG und die Textured PEI Plate wählen. Die Teile aufrecht
mit der kleinen Kontaktfläche auf dem Bett lassen. Mit 0,4-mm-Düse,
0,20 mm Schichthöhe, vier Wandlinien, 15 % Füllung und ohne Stützen slicen.
Für die drei Einzelachsen wurde ein 3 mm breiter Außenrand mit 0,1 mm
Abstand verwendet. Die Schätzung beträgt 1,27 g PETG und 16 Minuten
inklusive Vorbereitung. Für die komplette Platte mit automatischem Rand
beträgt sie 99 g und 3 h 05 min. Beide Varianten wurden in Bambu Studio
ohne Warnungen geslicet.

## Montage und Passprobe

1. Druckrand entfernen und die Kontaktfläche auf Grate prüfen. Sie liegt
   auf dem Silikon des Tasters. Die abgerundete Kappe von innen durch
   die Deckelöffnung stecken. Der breite Bund bleibt innen.
2. SMD-Platine mit den Tastern zu den Druckfüßen montieren. Die drei
   Achsen ersetzen die bisherigen Tasterkappen vollständig. Sie gleiten
   lose in den Öffnungen und werden durch die Platine gehalten.
3. Vor dem Schließen jede Taste einzeln prüfen. Im Ruhezustand muss der
   Kontakt offen sein. Beim Drücken muss er schließen und beim Loslassen
   wieder öffnen. Die Kappe darf dabei nicht klemmen.

## Maße und Toleranzen

Der [Würth-Taster](https://www.we-online.com/components/products/datasheet/430753034832.pdf)
hat eine Höhe von 3,4 ± 0,3 mm und einen Hub von 0,5 ± 0,2 mm.
Die Achse ist 9,8 mm lang. Der Schaft hat 6,32 mm Durchmesser für
die 6,84-mm-Bohrung. Der Haltebund misst 8,6 mm im Durchmesser.
Der Druckfuß hat 4 mm Durchmesser und an der Kontaktseite eine
0,2-mm-Fase.

Der Abstand vom Bundanschlag bis zum Druckfuß beträgt 5,4 mm. Daraus
ergeben sich nominell 9,2 − 5,4 − 3,4 = 0,4 mm axiales Spiel.
Bei maximaler Tasterhöhe bleiben rechnerisch 0,1 mm Spiel. Bei minimaler
Höhe und maximalem Hub ragt die Kappe noch 0,2 mm über den Deckel.
Lötzinn und Drucktoleranzen können diese Reserven verringern.

Falls die reale Platine abweicht, zuerst eine einzelne Achse probieren.
In `plunger.sc` den gemessenen Platinenabstand als `BoardGap` und die
tatsächliche Höhe des eingelöteten Tasters als `SwitchHeight` eintragen.
`FreePlay` bestimmt das Spiel. Ein größerer Wert verkürzt den Druckfuß.
Den Führungsdurchmesser bei der Anpassung beibehalten.
