# Technische Modelle, Griffmontage und GLB-Rückprüfung

[PowerShell im Projektordner vorbereiten](../SKILL.md#set-up-the-specialist-examples).

## Bauteile für den 3D-Druck exportieren

Im Projektordner `python "$skill/scripts/run_tool.py" model-builder print-export baugruppe.blend druck.json druckausgabe` ausführen. Der Projektplan enthält die Außenmaße je Bauteil in X, Y und Z, die Maßtoleranz, die Mindestwandstärke und das erforderliche Spiel je Passung, jeweils in Millimetern. Im Ausgabeordner liegen die STL-Dateien. `befund.json` nennt die Messwerte aus dem Rückimport und ordnet jede Datei ihrem Bauteil zu. [Beispielplan und Messverfahren](en/modellbau.md#export-parts-for-3d-printing).

## Einen Körper im Stehen und Sitzen prüfen

Im Projektordner `python "$skill/scripts/run_tool.py" model-builder body-poses figur.blend plan.json posen` ausführen. Im [Beispielplan](examples/body-poses/plan.json) stehen die Gelenkpunkte in Blender-Weltkoordinaten, die Prüfradien und die Toleranzen. Die Figur steht mit Blick nach −Y und Z nach oben. In `posen/modell.blend` liegt die Stehpose auf Bild 1, die Sitzpose auf Bild 2. Beide lassen sich am Skelett im Pose-Modus bearbeiten. Die vier Ansichten und `befund.json` zeigen das Ergebnis der Prüfung. [Messverfahren und vollständiges Beispiel](en/modellbau.md#pose-a-humanoid-body).

## Einen Henkel mit editierbarem Profil und Zierringen bauen

Im Projektordner `python "$skill/scripts/modellbau.py" profilpfad bauteil.json ausgabe --szene projekt.blend` ausführen. Für ein einzelnes Bauteil `--szene` weglassen. Die XYZ-Punkte der Mittellinie in Weltkoordinaten und die gemessenen lokalen XY-Ecken des Profils in Millimetern angeben. Jede Profilecke einmal gegen den Uhrzeigersinn aufführen. Blender führt eine glatte Bézierkurve durch die Pfadpunkte.

```json
{
  "name": "Schrankgriff",
  "pfad_mm": [[17,0,12], [48,3,24], [50,9,80], [17,0,100]],
  "profil_mm": [[-5,-2], [5,-2], [5,1], [2,4], [-5,2]],
  "zier": {"anzahl": 7, "bereich": [0.15,0.85], "dicke_mm": 3}
}
```

Für ein glattes Bauteil `zier` weglassen. Die Anzahl schließt beide Grenzen des gewählten Bogenabschnitts ein. Der erzeugte Zierring ist 25 % breiter und tiefer als der Querschnitt. Für ein vorhandenes Projektornament `"dicke_mm": 3` durch `"objekt": "Ornament"` ersetzen. Sein lokaler Ursprung ist der Setzpunkt, seine lokale Z-Achse folgt der Tangente. Die Skalierung des Masters in der Ausgangsszene anwenden, damit seine Maße übernommen werden.

In `ausgabe/modell.blend` den benannten Pfad bearbeiten, um die Biegung zu ändern. Für Änderungen an allen Querschnitten das separate Objekt **- Profile** im Outliner einblenden und seine Kontur bearbeiten. Die gespeicherte Datei erneut öffnen. Profilbreite, lichte Öffnung, beide Ansätze, Gratlage und Ornamentabstand wie unten beschrieben an den eigenen Messpunkten und Projektflächen prüfen.

Öffne eine Arbeitskopie der [Blender-Beispieldatei](examples/curved-handle.blend). Der braune Henkel ist eine räumliche Bézierkurve namens **Handle path**. Beide Enden liegen bei Y = 0, der mittlere Punkt bei Y = 6 mm. Die neun goldenen Zierringe sind Instanzen von **Master collar**.

![Braunes Gefäß mit offenem Henkel rechts. Neun goldene Zierringe folgen der Biegung und lassen beide Ansätze frei.](examples/curved-handle.png)

1. **Henkel aufbauen.** Zeichne die Mittellinie als räumliche Bézierkurve und den geschlossenen Querschnitt als eigenes Kurvenobjekt um seinen lokalen XY-Ursprung. Das Beispielprofil hat eine 8 mm breite Rückseite und einen seitlich versetzten Grat. Verbinde im Geometry-Nodes-Modifier des Pfads die Eingabegeometrie mit **Curve to Mesh → Curve**. Schließe das Profil über **Object Info** im Raum **Original** mit ausgeschaltetem **As Instance** an **Profile Curve** an. Aktiviere **Fill Caps**. So lassen sich auch Handläufe und Profilleisten aufbauen.
2. **Biegung ändern.** Schalte bei **Handle path** im Modifier **Show trim** aus. Wähle im Bearbeitungsmodus nur den mittleren Kontrollpunkt und verschiebe ihn auf der globalen X-Achse um 10 mm. Die Enden bleiben in der Gefäßwand. Die lichte Öffnung wächst von 46,31 auf 56,32 mm, die Rückseite bleibt 8 mm breit.
3. **Querschnitt ändern.** Blende **Section - offset ridge** im Outliner über das Augensymbol ein. Wähle das Objekt und im Bearbeitungsmodus alle Profilpunkte. Stelle den Drehpunkt auf **Bounding Box Center** und skaliere entlang X mit Faktor 1,5. Die Rückseite misst jetzt an jedem Querschnitt 12 mm. Die Mittellinie behält ihre Biegung. Blende das Quellprofil wieder aus. Die Zierringe haben eigene Maße. Für breitere Ringe skaliere auch das Mesh von **Master collar** auf seiner lokalen X-Achse.
4. **Am Ergebnis messen.** Dupliziere den Henkel bei ausgeschalteten Zierringen im Objektmodus an Ort und Stelle. Wandle das Duplikat über **Object → Convert → Mesh** um. Miss mit Fang an den Eckpunkten die lange Rückkante eines Querschnitts. Für die lichte Öffnung schneide auf Höhe des Scheitels bei Z = 90 mm horizontal und miss bei Y = 6 mm parallel zu X von der Gefäßaußenseite bis zur nahen Henkelfläche. Prüfe an beiden Enden jeden Eckpunkt der Abschlussfläche im Schnitt gegen Außen- und Innenwand. Alle zehn Eckpunkte liegen im Ausgangsmodell innerhalb der Wand, entlang X gemessen 2,86–2,97 mm unter der Außenfläche. Gefäß und Henkel sind getrennte Objekte.
5. **Verdrehung prüfen.** Verfolge den seitlich versetzten Grat am Mesh vom unteren Ansatz über den Scheitel zum oberen Ansatz. Seine erhabene Seite weist unten nach unten, am Scheitel nach außen und oben nach oben. Eine unerwünschte Drehung korrigierst du am Kontrollpunkt des Originalpfads über **Tilt** (Strg+T). Prüfe danach die benachbarten Querschnitte und entferne das Messduplikat.
6. **Zierringe verteilen.** Aktiviere **Show trim** wieder. Ein zweiter Zweig führt denselben Pfad durch **Trim Curve** (12 % bis 88 %) und **Curve to Points** (Count = 9). Verbinde **Points** und **Rotation** mit **Instance on Points**. Schließe **Master collar** über einen zweiten **Object Info** als Instanzgeometrie an und führe die Instanzen mit dem Henkel zusammen. Die lokale Z-Achse jedes Rings folgt der Tangente. Für den Abstand entlang des Bogens teile die gekürzte Bogenlänge durch die Zahl der Zwischenräume. Im Ausgangsmodell ergeben 122,77 mm geteilt durch acht einen Mittenabstand von 15,35 mm. Änderst du die Biegung, verteilen sich die neun Ringe neu.

## Kantensteuerung aus der Vorlage ableiten

Zuerst die grobe Projektform mit aktivem Catmull-Clark-Modifier auswerten. Schnitt oder Fotoansicht und Maßstab der Vorlage nachstellen. Änderungen von Umriss oder Flächenrichtung am konkreten Kontrollnetz lokalisieren, auch auslaufende Linien und deren Endpunkte. Eine gemalte Linie, eine Bauteilfuge oder ein Reflex kann wie eine Falte aussehen. Bei Bedarf Schnitt, weitere Ansicht oder Silhouette hinzuziehen. Bleibt der Befund unklar, die Stelle editierbar lassen und die sichtbaren Indizien festhalten.

Für jede Stelle am neuen oder vorhandenen Modell entscheiden:

- Folgt die geglättete Fläche dem weichen Bogen bereits, das Netz dort belassen. Benachbarte scharfe Details begründen keine Schärfung der ganzen Fläche.
- Zeigt der Schnitt eine Rundung mit erkennbarer Breite, auf der enger zu führenden Seite eine Stützreihe setzen. Die Gegenseite nur bei entsprechendem Befund stützen. Den Startabstand aus der Übergangsbreite der Vorlage ableiten. Der Abstand entlang des Kontrollnetzes und der Radius der geglätteten Fläche sind verschiedene Maße. Am ausgewerteten Schnitt nachstellen.
- Läuft ein Knick oder Grat auf eine Linie zu, nur den zugehörigen Kantenzug gewichten. Die Enden der Linie beachten. Wo sie ausläuft, die Gewichte abschnittsweise absenken. Das Gewicht nur so weit erhöhen, bis Schnitt oder Lichtsaum passen. An einem Pol oder Dreieck kann ein kurzer gewichteter Kantenzug die Nachbarfläche schonen.

Im projektspezifischen Blender-Hintergrundskript die Helfer aus dem installierten `scripts/edge_control.py` importieren. Die Stelle auf geordnete Vertices des Projekt-BMesh abbilden und dort die gewählte Operation anwenden:

~~~python
from edge_control import set_crease, support_loop

set_crease(bm, knickpunkte, kantengewicht)
support_loop(bm, rundungspunkte, nachbarreihe, abstand_in_lokalen_einheiten)
~~~

Die zweite Funktion unterteilt die Quads zwischen zwei einander zugeordneten Reihen und liefert die neuen Vertices. Offene Streifen bis zum Netzrand führen. Für einen geschlossenen Ring `closed=True` setzen und den Startpunkt einmal angeben. Endet ein Merkmal mitten auf der Fläche, einen lokal auslaufenden Netzverlauf konstruieren oder das Kantengewicht entlang vorhandener Kanten abstufen. Bei Rig oder Shape Keys die Zuordnung der Vertices bewahren. Änderungen an einer separaten Mesh-Kopie ausführen und den Subdivision-Modifier editierbar lassen.

Nach jeder Korrektur aus derselben Ansicht neu auswerten. Schnitt, Umriss oder Lichtsaumbreite am bearbeiteten Merkmal **und an einer benachbarten weichen Stelle** vergleichen. Im Streiflicht auf Dellen oder einen abrupt endenden Reflex achten. Festhalten, welches Vorlagenmerkmal die Entscheidung begründet und was sich an der geglätteten Oberfläche geändert hat. Bei Fotos ohne Maßstab ausgerichtete Bildabstände oder Proportionen verwenden.

## Geschwungenes Bauteil mit profiliertem Absatz

Die Außenkontur aus der Projektzeichnung in der lokalen XY-Ebene erfassen. Mindestens acht annähernd gleichmäßig verteilte Punkte gegen den Uhrzeigersinn um einen glatten, streng konvexen Umriss setzen. Zwischen den Punkten gilt eine geschlossene kubische Interpolationskurve als Referenz. Eine Möbelrückwand beim Modellieren in diese Ebene legen. Gesamtdicke und Höhe des Absatzes entlang Z messen, die Absatzbreite senkrecht zur Kontur zwischen Außenwand und aufgesetztem Körper.

Beispiel für einen Projektplan in Millimetern:

~~~json
{"name":"Ovaler Deckel","kontur_mm":[[72,0],[51,34],[0,48],[-51,34],[-72,0],[-51,-34],[0,-48],[51,-34]],
 "hoehe_mm":18,"absatzhoehe_mm":6,"absatzbreite_mm":5,"stuetzabstand_mm":1,"kantenfalte":0.35,"toleranz_mm":0.4}
~~~

Mit `python "$skill/scripts/modellbau.py" profilkante plan.json entwurf` entsteht `entwurf/modell.blend` mit grobem Kontrollnetz und aktivem Catmull-Clark-Modifier. Den Stützabstand an der Breite des Lichtsaums in der Vorlage ausrichten. Größerer Abstand macht den Übergang weicher, ein höheres Kantengewicht (0 bis 1) bündelt ihn an Lippe und Absatzfuß. Der Abstand muss kleiner sein als die halbe Absatzbreite, ein Viertel der Absatzhöhe und ein Sechstel der darüberliegenden Höhe.

Für eine breitere Stufe `absatzbreite_mm` in einer Plankopie ändern. `python "$skill/scripts/modellbau.py" profilkante breiter.json revision --szene entwurf/modell.blend` verschiebt die vorhandenen Kontrollringe um die Maßänderung. Lokale Punktkorrekturen bleiben dabei erhalten. Objektname, Referenzpunkte und Netztopologie beibehalten. Für Handarbeit einzelne Ringe im Editiermodus über die benannten Vertexgruppen wählen. Kontrollnetz und Oberfläche aus derselben Dreiviertelansicht vergleichen. Im Streiflicht Stützabstand und Kantengewicht einzeln ändern und auf Einschnürungen oder Dellen achten.

`befund.json` misst die ausgewertete Oberfläche an acht Stellen je Konturabschnitt. Der Bericht vergleicht die vollständige Silhouette der Draufsicht entlang der Normalen mit der Sollkontur und nennt die Spannweite der Absatzbreite. Diese Breite wird zwischen den Wänden durch die Rundung hindurch gemessen, außen auf halber Absatzhöhe, innen auf einem Drittel des Anstiegs über dem Absatz. Bei überschrittener Toleranz bleiben Szene und Befund zur Korrektur erhalten (Exitcode 2). Das [editierbare Beispielgehäuse mit Streiflichtvergleich](examples/profile-ledge/README.md) zeigt den gemessenen Effekt beider Kantenkorrekturen.

## Querschnittskörper

`python "$skill/scripts/modellbau.py" querschnitte gehaeuse.json arbeit/gehaeuse` erzeugt ein Mesh, ein UV-Layout, die Blender-Datei und einen Befund zu jedem Bauabschnitt. Die Ringhöhen und XY-Koordinaten sind Meter. Jeder Ring verwendet dieselbe Anzahl Eckpunkte, beginnend am entsprechenden Punkt einer streng konvexen, gegen den Uhrzeigersinn geordneten Kontur. `xy` am Ring ersetzt bei Bedarf den Umfang dieses Querschnitts.

~~~json
{
  "name": "Gehäuse", "fase": 0.001,
  "teile": [
    {"name": "Grundkörper",
     "kontur": [[-0.06,-0.04],[0.06,-0.04],[0.06,0.04],[-0.06,0.04]],
     "ringe": [{"z":0,"faktor":[0.85,0.85]},{"z":0.01},{"z":0.10,"versatz":[0.01,0]}]},
    {"name": "Deckelnut", "operation": "abziehen",
     "kontur": [[-0.03,0.01],[0.03,0.01],[0.03,0.014],[-0.03,0.014]],
     "ringe": [{"z":0.096},{"z":0.11}]}
  ]
}
~~~

Weitere Teilkörper mit `vereinigen` benötigen einen Anschluss am bisherigen Bauteil. Für Nuten und Öffnungen mit `abziehen` muss der Schnitt tatsächlich Material abtragen. Die Prüfung kontrolliert die Volumenänderung, eine äußere Schale, eingeschlossene Hohlräume, konsistente geschlossene Kanten und Flächen positiver Größe. Der fertige Atlas umfasst auch die Fasen. Ein UV-Transfermodifikator hält Fasen und gewichtete Normalen editierbar. Ändert eine Bearbeitung die Flächenverbindungen, das Modell aus dem Plan neu erzeugen. Für mehrere gesonderte Gehäuseteile eigene Aufträge verwenden.

`--zwischenansichten` speichert jeden Bauzustand in einer eigenen Blender-Datei. Vier orthografische Ansichten zeigen jeweils dieselbe Position, Blickrichtung und Bildgröße, einschließlich der Endfassung nach Fase und Normalen. So lässt sich prüfen, in welchem Bauabschnitt eine sichtbare Abweichung entstanden ist.

### Automatische Flächenausrichtung

Der Modellbau korrigiert die Ausrichtung je zusammenhängender Schale. Außenflächen weisen nach außen, Wände eines eingeschlossenen Hohlraums in den Hohlraum. Der Befund nennt die Zahl der korrigierten Flächen und mehrdeutige Schalen. Sich schneidende Schalen und nicht mannigfaltige Kanten benötigen eine Modellierungsentscheidung. Bei offenen Flächen im Atlas-Bake lässt sich die Vorderseite über die Objekteigenschaft `front_direction` als lokale Richtung vorgeben, etwa `[0, 0, 1]`. Bei mehrdeutiger Vorderseite bleibt die vorhandene Ausrichtung erhalten. Die abschließende Prüfung kontrolliert Ecknormalen, bewahrt gestaltete Schattierung und scharfe Kanten und prüft die Tangenten auf der UV-Ebene des Normalen-Bakes.

## Eigene Modelle fertigstellen

Querschnitts- und Faltenmodellierung schreiben Topologie, Orientierung, Atlasvarianten und Schattierung in `befund.json`. Der Querschnittsplan akzeptiert unter `topologie` Toleranzen in Metern für Abmessungen (`mass_m`), Oberfläche (`oberflaeche_m`) und Silhouette (`silhouette_m`). Optional setzt `atlasgroesse` die Seitenlänge der Textur in Pixeln (Standard 512) und `texeldichte` die Zielauflösung in Pixeln pro Meter. Im Faltenplan gibt `pruefframes` die Posen für die Verformungsprüfung an. `vorderseite` beschreibt eine bekannte Vorderseite in lokalen Meshkoordinaten.

In einem eigenen Blender-Hintergrundskript das Verzeichnis `scripts` des installierten Skills in den Python-Importpfad aufnehmen. Nach dem Erzeugen des Objekts und seiner Materialien den gemeinsamen Modellbauschritt vor dem Speichern aufrufen. Die zurückgegebenen Messwerte gehören in den Modellbericht.

~~~python
from model_surface import finish_model

bericht = finish_model(obj, size=1024)
~~~

Bei Rigs und Formschlüsseln bleiben die Modellierungsschleifen erhalten. Für Animationen repräsentative Frames angeben, etwa `frames=[1, 12]`. Ändert eine Animation die Flächenverbindungen, den Atlas für die neue Topologie erzeugen. Vorhandene Texturen behalten ihre Quell-UVs. Der Bericht nennt die zusätzliche UV-Ebene für das Backen.

## Requisite am Handanker

`python "$skill/scripts/modellbau.py" griff quelle.blend griff.json arbeit/montiert` erzeugt Kopien der am gewählten Frame ausgewerteten Meshes in einem gemeinsamen Griffkoordinatensystem. Die Ausgangsobjekte werden in der Ausgabedatei ausgeblendet. Die Montage folgt der Animation des Handankers.

~~~json
{"name":"Gerätegriff","objekte":["Messgerät"],"handanker":"Handanker","frame":1,
 "ursprung":[0.7,0.4,0.36],"vorne":[1,0,0],"oben":[0,0,1]}
~~~

Ursprung und Richtungen beschreiben die ursprüngliche Requisite in Weltkoordinaten. Am Anker sind +Y vorne und +Z oben. Mit `ankervorne`, `ankeroben` und `versatz` lässt sich der Zielrahmen relativ zum Anker bestimmen. Die dritte Achse ergibt sich rechtshändig. Die Meshkopien halten ihre Form aus dem Bindeframe. Bei einem animierten Skelett einen unskalierten Objektanker an den Handknochen binden.

## Falten an einem vorhandenen Kleidungsmesh

`python "$skill/scripts/modellbau.py" falten figur.blend stoff.json arbeit/stoff` legt auf der benannten Geometrie einen relativen Formschlüssel an. Dessen Wert 0 zeigt den Ausgangsstand, 1 den vollen Hub. Die Gewichte der optionalen Vertexgruppe begrenzen den Einfluss, etwa zum Fixieren des Bundes.

~~~json
{"objekt":"Schürze","gruppe":"Stoff","verlauf":[1,0,0],"hub":[0,0,1],
 "amplitude_m":0.012,"wellenlaenge_m":0.08,"phase_grad":0}
~~~

Verlauf und Hub sind senkrechte Weltrichtungen. Amplitude und Wellenlänge gelten in Metern. Das Ausgangsnetz braucht genügend Punkte entlang der Welle. Die neue Oberfläche lässt sich anschließend mit der [Passform- und Kollisionsprüfung](passform-engine.md) gegen den Körper und weitere Lagen messen.

## Stoff unter Schwerkraft drapieren

Lege ein einlagiges Kleidungsmesh um einen geschlossenen Körper mit nach außen gerichteten Flächen. Speichere die Szene in der gewünschten Pose und im tatsächlichen Maßstab. Ohne Einheitensystem entspricht eine Blender-Einheit einem Meter. Male die Gewichte der Vertex-Gruppe am Bund oder an der Schulter auf. Gewicht 1 hält den Punkt fest. Zwischengewichte lassen den Stoff unter Schwerkraft nachgeben. Punkte mit Gewicht 0 oder ohne Gruppenzuordnung bleiben frei.

~~~json
{"body":"Dress form","garment":"Skirt","pin_group":"Waist","bending_stiffness":0.1}
~~~

Speichere den Plan als `soft.json` und starte `python "$skill/scripts/modellbau.py" drape cut.blend soft.json ergebnis`. Der Ausgabeordner muss neu sein. Die Objektnamen beziehen sich auf die aktive Ansichtsebene. Das Kleidungsobjekt muss lokal bearbeitbar sein. Höhere Biegesteifigkeit ergibt beim [Beispielrock](examples/skirt-drape/README.md) breitere Falten.

Öffne `ergebnis/modell.blend` und bearbeite das Kleidungsstück im Edit Mode. Die Szenenkopie enthält die ausgewertete Form samt Modifikatoren als festes Mesh. `befund.json` nennt Restbewegung und Eindringtiefe. Die Toleranz von 0,1 mm für den Versatz gilt für Punkte mit Gewicht 1. Fehlen solche Punkte, steht in `max_pin_drift_mm` der Wert `null`. Bei Überschreitung der Toleranz bleibt das Ergebnis zur Prüfung erhalten, der Befehl endet mit Code 2.

## GLB durch Rückimport prüfen

Der statische Export berechnet Normalmap-Tangenten auf Blenders Dreieckszerlegung jedes N-Gons. Bei verformbaren N-Gons prüft er den Tangentenraum an einer ausgewerteten Kopie. Die GLB erhält die ursprünglichen Morph-Daten, der Renderer leitet die Tangenten aus den UVs ab. Den gewählten Weg nennt `tangent_export` im Objektbericht.

Verwendet ein Material eine abweichende UV-Basis für die Normalmap oder ist die Basis im Knotennetz mehrdeutig, berechnet der Renderer die Tangenten für die gesamte GLB anhand der exportierten Texturkoordinaten je Material. Unter `tangent_export` nennt der Exportbericht die auslösenden Objekte und Gründe.

~~~powershell
python "$skill/scripts/studio.py" asset quelle.blend arbeit/export --prefix Messgerät --glb --views
python "$skill/scripts/modellbau.py" rueckimport quelle.blend arbeit/export/modell.glb arbeit/pruefung --objekt Messgerät
~~~

Jedes erwartete Mesh mit eigenem `--objekt` angeben. Der Test öffnet die GLB in einer leeren Blender-Szene. Er vergleicht Objektbestand, Weltursprünge, Dreieckszahl je Material, räumliche Eckpunkte in beiden Richtungen, Dreiecksorientierung und UVs an den Ecken. `--toleranz` gilt in Blender-Einheiten, voreingestellt 0,00001. Für die tatsächlichen Ecknormalen im Weltraum und die Dreiecksorientierung gilt ein Grad Toleranz. Der Befund nennt unter `max_ecknormalen_winkel_grad` den größten gemessenen Winkel je Vergleichsrichtung. Die Materialprüfung vergleicht direkt angebundene Principled-Basiskanäle, Konstanten und Bildinhalte unterstützter Farb-, Normalen- und Metall/Rauheitskarten mit 8-Bit-Präzision. Ein abweichender Kanal oder ein ungeklärtes Knotennetz erscheint als Befund. Der Status 2 kennzeichnet einen abgeschlossenen Vergleich mit Abweichung. Geprüft wird die statische Geometrie im aktuellen Frame. Erscheinungsbild im Zielrenderer und Animation benötigen eigene Abnahmen.

### Sichtseite eines Bereichs prüfen

Ergänze den Rückimport um `--region-views views.json`. Jede Zeile der JSON-Liste nennt den Bereich (`region`), den Mesh-Namen (`object`), einen Punkt innerhalb der Fläche (`target`) und den Beobachterstandort (`observer`). Beide Punkte sind XYZ-Weltkoordinaten in Blender-Einheiten nach der Platzierung. Größere Bereiche lassen sich mit mehreren Punkten prüfen. [JSON-Beispiel](en/modellbau.md#check-the-visible-side-of-a-region)

Der erste Treffer muss innerhalb von `--tolerance` am Ziel liegen und dessen Vorderseite zeigen. In `befund.json` stehen unter `region_views` der Bereich, die tatsächliche Strahlrichtung, der Treffer und der Befund: `front` (Vorderseite), `back` (Rückseite), `occluded` (verdeckt) oder `missed` (verfehlt). Einseitige Rückseiten vor dem Ziel lassen den Strahl durch. Alpha-Transparenz wird als undurchsichtig behandelt.

## Quellenvorrang im Modellplan

Im [Modellplan](en/modellplanung.md) kann jede Messstrecke mehrere `belege_cm` erhalten. `quellenvorrang` nennt alle beteiligten Schrittquellen in ihrer projektspezifischen Reihenfolge. Der erste Beleg bestimmt das Sollmaß. Für Formmerkmale funktioniert das gleiche Prinzip über `befunde` an einem Schritt.

~~~json
{"befunde":{"Ohrkontur":{
  "aussagen":{"Profilfoto":"Rückkante gebogen","Skizze":"Rückkante gerade"},
  "quellenvorrang":["Profilfoto","Skizze"]}}}
~~~

Die Quellen müssen am Schritt und im Quellenverzeichnis genannt sein. Abweichende ursprüngliche Beobachtungen und Maße bleiben im JSON erhalten. Die fachliche Rangfolge legt der Bearbeiter fest.

## Krümmung einer Baugruppe ändern

Die vorhandene Baugruppe in einer Projektkopie verwenden. Spannrichtung und Versatz in der Spannmitte aus der geänderten Zeichnung ablesen. An jedem Teil die Anschlüsse als Vertexgruppen markieren. Gewicht 1 fixiert den Anschluss, Zwischenwerte bilden den Übergang. Auf der Leiste alle Eckpunkte der Anlageflächen in einer eigenen Gruppe mit Gewicht 1 markieren. Für vorzeichenbehaftete Abstände muss der Grundkörper geschlossen sein und nach außen gerichtete Normalen haben.

Das [JSON-Beispiel](en/modellbau.md#revise-the-curvature-of-fitted-parts) zeigt die Felder. Objektnamen, Gruppen, Anschluss- und Passtoleranzen aus dem Projekt übernehmen. Koordinaten, Mittelversatz und Toleranzen in physischen Welt-Millimetern angeben. Einen unabhängigen Oberflächenpunkt für die Kontrolle zurückhalten. Einen [Modellplan](en/modellplanung.md) mit einem Sollmaß der neuen Vorlage bereitstellen.

```powershell
python "$skill/scripts/modellbau.py" baugruppe original.blend revision.json ueberarbeitet --modellplan masse.json
```

In `modell.blend` bleibt die mittlere Gitterebene im Edit-Modus verstellbar. `befund.json` enthält Kontrollpunktabstand, Anschlussverschiebung und vorzeichenbehaftete Spaltmaße an Eckpunkten, Kantenmitten und Dreieckszentren der Anlageflächen. `modellplan.json` prüft das Maß am gespeicherten Modell. Bei einer Toleranzüberschreitung bleiben Modell und Befunde erhalten (Exitcode 2). Original und Revision mit `studio.py render` aus derselben Projektkamera am selben Frame vergleichen. Nach weiteren Änderungen die Projektmaße an der erneut geöffneten Baugruppe prüfen.

[Übungsbaugruppe, geänderte Zeichnung, Pläne und Kameravergleich](examples/assembly-lattice/README.md). Die Anlageflächen müssen zum Grundkörper weisen. Der Befund prüft auch die Flächendeckung im erlaubten Spaltbereich entlang der Flächennormalen und das Eindringen der Leiste in den Grundkörper.
## Frisur aus Leitsträhnen erzeugen

Lege die bewachsene Kopfhaut als eigenes Mesh an und hänge es als starre Fläche an das Kopfobjekt oder den Kopfknochen. Zeichne in einem einzigen 3D-Kurvenobjekt offene Poly- oder Bézier-Splines vom Ansatz zur Spitze. Setze jeden Ansatz an eine eigene Stelle auf der Kopfhaut. Die Kurven bestimmen Richtung und Länge in Ruhe. Ihr aktives Material gibt die Haarfarbe vor.

Speichere die Objektnamen und die gewünschte Anzahl Haare pro Quadratzentimeter in `haar.json`. Für ein Standmodell kannst du `simulate` weglassen oder auf `false` setzen.

```json
{"scalp": "Scalp", "guides": "Tail guides", "density_per_cm2": 48, "simulate": true}
```

```powershell
python "$skill/scripts/modellbau.py" frisur kopf.blend haar.json ergebnis
```

Für einen Scheitel die Kopfhaut entlang der Scheitellinie in getrennte Mesh-Inseln desselben Objekts teilen. Die Kanten dürfen sich berühren, jede Seite braucht aber eigene Eckpunkte. Mindestens eine Leitsträhne im Inneren jeder Insel platzieren und `"part_by_islands": true` in den Plan aufnehmen. Jede Strähne mischt dann bis zu drei benachbarte Leitsträhnen ihrer Insel. Ohne diese Option wird über die gesamte Kopfhaut gemischt. [Vergleichsansicht und Messwerte](examples/guide-hair/README.md#part-the-scalp)

Öffne `ergebnis/modell.blend`. Jede Leitsträhne erhält einen Ansatz auf der Kopfhaut. Die weiteren Ansätze verteilen sich nach Fläche, ihre Form folgt den benachbarten Leitsträhnen. Das Standmodell verwendet den aktuellen Frame. Für Bewegung den Bildbereich auf die Kopfanimation einstellen und mit der Ruhepose beginnen. Ein gedämpftes Federmodell lässt die freien Spitzen nachschwingen. Die Bewegung ist als Shape Keys in der Datei gespeichert. Körper- und Haarkollisionen sind dabei unberücksichtigt.

Zum Überarbeiten das Leitkurvenobjekt über das Augensymbol im Outliner einblenden. Eine Leitsträhne in der gespeicherten Szene bearbeiten und speichern. Den Befehl mit dieser Datei und einem neuen Ausgabeordner wiederholen. Die Haarpartien dieses Kopfhaut-Kurven-Paars werden neu erzeugt. Nach Änderungen an Kopfbewegung oder Bildrate die Bewegung ebenfalls neu berechnen. [Beispielszene mit Pferdeschwanz](examples/guide-hair/ponytail.blend)
