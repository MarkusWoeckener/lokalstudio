# Technische Modelle, Griffmontage und GLB-Rückprüfung

[PowerShell im Projektordner vorbereiten](../SKILL.de.md#fachbeispiele-vorbereiten).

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

## GLB durch Rückimport prüfen

Der statische Export berechnet Normalmap-Tangenten auf Blenders Dreieckszerlegung jedes N-Gons. Bei verformbaren N-Gons prüft er den Tangentenraum an einer ausgewerteten Kopie. Die GLB erhält die ursprünglichen Morph-Daten, der Renderer leitet die Tangenten aus den UVs ab. Den gewählten Weg nennt `tangent_export` im Objektbericht.

Verwendet ein Material eine abweichende UV-Basis für die Normalmap oder ist die Basis im Knotennetz mehrdeutig, berechnet der Renderer die Tangenten für die gesamte GLB anhand der exportierten Texturkoordinaten je Material. Unter `tangent_export` nennt der Exportbericht die auslösenden Objekte und Gründe.

~~~powershell
python "$skill/scripts/studio.py" asset quelle.blend arbeit/export --prefix Messgerät --glb --views
python "$skill/scripts/modellbau.py" rueckimport quelle.blend arbeit/export/modell.glb arbeit/pruefung --objekt Messgerät
~~~

Jedes erwartete Mesh mit eigenem `--objekt` angeben. Der Test öffnet die GLB in einer leeren Blender-Szene. Er vergleicht Objektbestand, Weltursprünge, Dreieckszahl je Material, räumliche Eckpunkte in beiden Richtungen, Dreiecksorientierung und UVs an den Ecken. `--toleranz` gilt in Blender-Einheiten, voreingestellt 0,00001. Für die tatsächlichen Ecknormalen im Weltraum und die Dreiecksorientierung gilt ein Grad Toleranz. Der Befund nennt unter `max_ecknormalen_winkel_grad` den größten gemessenen Winkel je Vergleichsrichtung. Die Materialprüfung vergleicht direkt angebundene Principled-Basiskanäle, Konstanten und Bildinhalte unterstützter Farb-, Normalen- und Metall/Rauheitskarten mit 8-Bit-Präzision. Ein abweichender Kanal oder ein ungeklärtes Knotennetz erscheint als Befund. Der Status 2 kennzeichnet einen abgeschlossenen Vergleich mit Abweichung. Geprüft wird die statische Geometrie im aktuellen Frame. Erscheinungsbild im Zielrenderer und Animation benötigen eigene Abnahmen.

## Quellenvorrang im Modellplan

Im [Modellplan](modellplanung.md) kann jede Messstrecke mehrere `belege_cm` erhalten. `quellenvorrang` nennt alle beteiligten Schrittquellen in ihrer projektspezifischen Reihenfolge. Der erste Beleg bestimmt das Sollmaß. Für Formmerkmale funktioniert das gleiche Prinzip über `befunde` an einem Schritt.

~~~json
{"befunde":{"Ohrkontur":{
  "aussagen":{"Profilfoto":"Rückkante gebogen","Skizze":"Rückkante gerade"},
  "quellenvorrang":["Profilfoto","Skizze"]}}}
~~~

Die Quellen müssen am Schritt und im Quellenverzeichnis genannt sein. Abweichende ursprüngliche Beobachtungen und Maße bleiben im JSON erhalten. Die fachliche Rangfolge legt der Bearbeiter fest.
