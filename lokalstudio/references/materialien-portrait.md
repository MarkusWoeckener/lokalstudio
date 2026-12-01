# Haut, Auge und Haar

Jede Datei unter `templates/materialien` enthält genau ein markiertes Material. Die Blender-Dateien sind eigenständig. Die Muster in `web/werkstoffkarten` enthalten jeweils Farbe in sRGB, ORM (Rot = Umgebungsverdeckung, Grün = Rauheit, Blau = Metallanteil) und Tangentennormale mit positivem Y. ORM und Normalen als Daten lesen. Die Augenkarte repräsentiert die innere farbige Oberfläche. Die Haarkarte ist eine deckende Annäherung für UV-Flächen. Einzelsträhnen und Hornhaut gehören als Geometrie in das Zielprojekt.

## Haut

`haut.blend` verwendet die metrischen Hautfelder, Poren, lokale Rauheit und den Principled-Streukörper des Materials „01 · Haut und Nagelbett“ aus der Handstudie. Die beiden Endfarben unter „Hautton“ bestimmen den Grundton. „Pigmentfarbe“ steuert die dunkleren Pigmentinseln. Rauheit, Streuung und Relief lassen sich separat ändern. Die Streuskala beträgt 1,15 mm. Meter als Szeneneinheit verwenden und die Skalierung des Meshes anwenden. Eigene Falten und anatomische Zonen am Zielmodell ergänzen. Die portable Hautkarte zeigt etwa 32 mm Hautfläche je Kachel.

Die Prüfgeometrie ist die bearbeitete „Rechte Hand“ aus der Handstudie. Der zugrunde liegende Scan ist [*Male Hand* von Lassi Kaukonen (thesidekick)](https://sketchfab.com/3d-models/male-hand-26b30d91fa114254a8defeca49042434), lizenziert unter [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Die Studiovorlage änderte unter anderem Fingerhaltung, Sehnen und Unterarmabschluss. Auf der Prüftafel kommen die Handlinien aus einer geometrischen Verschiebung. Die Kuppen nutzen die Fingerbeerenmaske und lokalen UV-Achsen der Studiovorlage. Innerhalb der Maske ersetzt ein feines, seitlich offenes Bogenrelief die allgemeinen Furchen und die fotografische Faltenprägung. Beide Wangenproben tragen das unveränderte Katalogmaterial. Die lokalen Feinfurchen, Poren, Pigmente und die Streuung kommen aus diesem Material. Die native Hautdatei enthält das Material ohne Scan oder Fotofarbe.

## Auge

Über **Datei → Anfügen → augenmodell.blend → Collection** die Sammlung **Auge · Bulbus und Hornhaut** anfügen. Der Bulbus misst 24 mm im Durchmesser. Die lokale +Z-Achse ist die Blickrichtung. Beide Objekte als Einheit drehen und skalieren. Der Bulbus trägt Sklera, Iris und Pupille. Die leicht eingesenkte Iris liegt hinter einer gewölbten, geschlossenen Hornhautschale mit eigener Dicke. Die Vorderseite bricht gegen Luft mit IOR 1,376. Die Rückseite nutzt das relative Verhältnis der Modellwerte für Hornhaut und Kammerwasser (1,376 / 1,336 ≈ 1,030). Lichtreflexe entstehen auf der Schale. Cycles eignet sich zum Beurteilen der Brechung.

Beim Anfügen nur des Materials benötigt der vordere Bulbus eine orthografische Frontal-UV. Die Iris sitzt in der Mitte des UV-Quadrats und füllt 48,5 Prozent seiner Breite. Der hintere Bulbus soll auf die äußere Sklerazone zeigen. Die portable Normalenkarte ausschließlich an die innere Schicht anschließen.

Die Hornhautvorderseite ist eine durchgehend konvexe Kugelkappe mit 7,8 mm Krümmungsradius. In der Kontrolltafel bleibt jede Leuchte in Glanz- und Brechungsstrahlen sichtbar. Die beiden hellen Rechtecke in der letzten Nahaufnahme entsprechen den zwei rechteckigen Leuchten. Eine Vergrößerung der scheinbaren Leuchtfläche vergrößert ihr Spiegelbild auf der Hornhaut.

## Haar

Über **Datei → Anfügen → straehnenproben.blend → Collection** die Beispielsammlung anfügen. Sie enthält getrennte Faserfelder für Kopfhaar, Augenbraue und Bart mit unterschiedlicher Wuchsrichtung, Länge, Dicke und Verjüngung. Jedes Feld besitzt einen gewölbten Hautträger. Einzelne Felder sind als Ausgangspunkt für Grooms verwendbar.

In Cycles auf echte Haar-Curves zuweisen. Der Haarknoten berechnet Reflexion und Transmission der Einzelfasern aus dem Melanin. Die Endwerte im Knoten „Ansatz bis Spitze“ stellen die Pigmentierung über die Haarlänge ein. „Random Color“ und „Random Roughness“ regeln Unterschiede zwischen den Haaren. Am Beispielsbart variieren zwei zusätzliche optionale Kurvenattribute pro Haar: „Bartpigment“ erhöht den Melaninwert, „Bartrauheit“ die Längsrauheit. Fehlende Attribute ergeben jeweils null Zugabe. Der Grundton ist Kastanienbraun. Für UV-Haarkarten die Längsrichtung an der V-Achse ausrichten. Die portable Flächenfassung enthält keine Deckkraftmaske.
