# Modellierung mit zwei Ansichten, Kleidung und Requisiten

[PowerShell im Projektordner vorbereiten](../SKILL.de.md#fachbeispiele-vorbereiten).

Die Beispiele erzeugen bearbeitbare Blender-Meshes. Die Maße für Figur und Spule werden in Metern angegeben. Python benötigt Pillow und NumPy, Blender läuft im Hintergrund. Für jeden Aufruf einen neuen Ausgabeordner wählen.

Für eigene Querschnittskörper, nahtlose Anschlüsse, eingefräste Fugen, Griffmontagen, Falten auf vorhandenen Kleidungsmeshes und den GLB-Rückimport dient der [Modellbau für eigene Assets](modellbau.md).

## Figur aus Front- und Seitenansicht

```powershell
python "$skill/scripts/formstudie.py" vorlagen --ausgabe arbeit/vorlagen
python "$skill/scripts/formstudie.py" figur --front arbeit/vorlagen/front.png --seite arbeit/vorlagen/seite.png --hoehe 1.72 --raster 96 --ausgabe arbeit/figur
python "$skill/scripts/studio.py" asset arbeit/figur/modell.blend arbeit/kontrolle --prefix Figur --views
```

Für eigene Vorlagen zwei orthografische Silhouetten verwenden. Die Person steht in beiden auf derselben Bildzeile, Scheitel und Standlinie sind gleich hoch und der Pixelmaßstab entspricht sich. Rechts in der Frontansicht entspricht +X, rechts in der Seitenansicht +Y. Die Bildbreiten dürfen variieren. Standard ist eine helle Figur auf dunklem Grund. Für einen dunklen Umriss `--maske dunkel` wählen, für freigestellte PNG-Dateien `--maske alpha`. Kamerafotos mit perspektivischer Verzerrung müssen vorher registriert und freigestellt werden.

Das Verfahren misst in jeder Höhe die belegten Breiten und Tiefen, verbindet sie mit elliptischen Querschnitten und glättet die Oberfläche. Der Wert `--raster` bestimmt die Zahl vertikaler Abtastungen. `vorlagenvergleich.json` nennt für beide Richtungen die Schnittmenge der projizierten und vorgegebenen Silhouette geteilt durch deren Vereinigungsmenge. Der Vergleich erfolgt auf dem gewählten Raster. Die Überlagerungen zeigen übereinstimmende Flächen in Weiß, fehlende Modellfläche in Rot und überstehende Modellfläche in Grün. Die JSON-Werte sind ohne Bildbetrachtung lesbar.

Die Rekonstruktion ergibt eine grobe Körperform. Aus zwei Konturen lassen sich weder Muskelverlauf noch Oberflächendetails ableiten. Überdeckte Gliedmaßen sind mehrdeutig, vertauschte Arm- oder Beintiefen können trotz guter Silhouettenwerte plausibel aussehen. Die Schrägansicht hilft, solche Fälle zu erkennen. [Zur Abhängigkeit von Silhouetten und Blickrichtungen](https://doi.org/10.1109/34.273735)

## Ein Gesicht nach Projektvorlagen modellieren

Bei einem neuen statischen Porträt im Projektordner beginnen. Breiten aus der Frontansicht, Vorsprung von Nase und Lippen aus dem Profil und den Verlauf von Wange und Kiefer aus der Schrägansicht bestimmen. Festhalten, was sichtbar ist und wo Verdeckung, Perspektive oder Mimik die Tiefe offenlassen. Die nachfolgende [Scanstudie](#ein-statisches-gesicht-modellieren-und-retopologisieren) zeigt die Prüfung am Beispiel.

1. Vorlagenblatt in Front, Profil und Schrägansicht teilen. Scheitel, Augenlinie und Unterkante ausrichten. In jeder Ansicht denselben körperlichen Ausschnitt verwenden. Die Profilnase zeigt nach links. Ein positiver Schrägwinkel zeigt die Nase links, mit 0° für Front und 90° für das linksgerichtete Profil. Ein nach rechts gerichtetes **Profil** samt Maske vor dem Messen spiegeln. Die Seitenzuordnung der übrigen Ansichten erhalten. Bei perspektivischen Fotos zuerst die Kameras ausrichten oder die orthografische Näherung angeben.
2. Einen JSON-Plan für das Projekt schreiben. `front`, `profile` und `oblique` enthalten je ein Objekt wie `{"image":"front.png"}` für ein freigestelltes Bild mit Alpha oder `{"image":"front.jpg","mask":"front-maske.png"}` für ein Foto mit weißer Silhouette auf Schwarz. Dateipfade sind relativ zum Plan. Hinzu kommen `height_m` (eine angenommene Höhe kennzeichnen), `oblique_degrees` mit Vorzeichen sowie `evidence` mit Befunden unter `nose`, `lips`, `cheeks` und `uncertain_depth`.
3. Unter `landmarks` erhält jeder Punkt **[horizontale Lage in der Front, horizontale Lage im Profil, Höhe über der Basis]**. Innerhalb des eng umschließenden Rechtecks der jeweiligen Silhouette messen. Links und unten sind 0, rechts und oben 1. Liegt eine Nasenspitze 122 Pixel vom linken Rand einer 240 Pixel breiten Frontkontur, 8 Pixel vom linken Rand des 215 Pixel breiten Profils und 109 Pixel über der Basis bei 300 Pixel Höhe, ergibt das `"nose_tip": [0.508, 0.037, 0.363]`. Am jeweiligen Gesicht `nose_root`, `nose_tip`, `nose_wing`, `mouth_corner`, `lip_seam`, `cheek`, `eye_inner`, `eye_outer` und `chin` messen. Bei paarigen Merkmalen die in der **Frontansicht rechte** Seite wählen. Der Aufbau spiegelt sie an der Mittellinie. Geschätzte Tiefen vermerken. Für die Lidöffnung `upper_lid` und `lower_lid` gemeinsam auf Höhe der Pupillenachse angeben, für die zentrale Lippenfülle `upper_lip` und `lower_lip`.
4. Modell erzeugen und in `comparison.jpg` Front, Profil und Schrägansicht jeder Stufe prüfen. Nasenbreite und -spitze, Lippenlinie und Wangenverlauf vergleichen. Bei schwacher Ähnlichkeit Messpunkte korrigieren oder den Projektsculpt in Blender nacharbeiten. Einen insgesamt geänderten Sitz in einen neuen Ordner bauen.

```powershell
python "$skill/scripts/formstudie.py" gesicht portraet.json --ausgabe portraet-aufbau
python "$skill/scripts/formstudie.py" gesicht-korrektur portraet-aufbau/portrait.blend --ausgabe portraet-nachpruefung
```

Der Aufbau beginnt mit elliptischen Querschnitten aus den gemessenen Konturen und passt die lizenzierte anatomische Grundlage ans Projekt an. Die Szene enthält Blockout, bearbeitbaren Projektsculpt, Grundnetz, gebackenes Multires-Ziel, feste Prüfkameras und eingebettete Referenzbilder. Alle Stufen verwenden dieselbe Kamera je Ansicht. Die Überdeckung in `portrait.json` misst die Kontur. Die Gesichtstiefe an den untexturierten Ansichten beurteilen.

Am Ziel Multires auf Stufe 0 stellen und die Augen- und Lippenringe im Edit Mode auswählen. Am Transfermesh die Gruppe **Upper lip witnesses** auswählen. Ausschalten des zweiten Shrinkwrap reproduziert den Treffer auf der gegenüberliegenden Lippe. Beim Einschalten werden die Punkte auf die vorgesehene Oberlippe beschränkt. Nach einer lokalen Bearbeitung des Sculpts eine Projektkopie speichern. Punktreihenfolge und Topologie beibehalten. `gesicht-korrektur` an dieser Kopie aktualisiert den Ausschnitt aus dem aktuellen Sculpt und überträgt die Prüfpunkte erneut. Falsche und korrigierte Abstände sowie die Bewegung außerhalb des Ausschnitts vergleichen. Der neue Ausgabeordner bewahrt die vorherige Fassung und Messung.

Für großflächige Formänderungen die bearbeitete Projektszene speichern und den Korrekturbefehl mit `--gesamt` aufrufen. Er überträgt den gesamten aktuellen Sculpt auf den Grundkäfig der Szene und bestimmt den Lippenausschnitt neu. Bei Änderungen allein im Prüfbereich die lokale Korrektur verwenden.

## Ein statisches Gesicht modellieren und retopologisieren

Öffne das [Gesichtsbeispiel in Blender](examples/face-study/face-study.blend). Sichtbar ist das fertige Zielnetz. Die sechs nummerierten Meshes liegen an derselben Stelle. Blende im Outliner mit dem Augensymbol jeweils nur die gewünschte Stufe ein. Für ein Rendering schalte auch die Kamerasymbole der Meshes um. Verwende für alle Stufen dieselbe Kamera Front, Profile oder Oblique.

![Vier Reihen zeigen Referenzscan, Blockout, Sculpt und Zielnetz. Im Profil springt die Nase schon beim Blockout vor. Von vorn reicht derselbe Wulst über beide Wangen. Am Sculpt sind Nasenrücken, Lippen und Wangen einzeln ausgearbeitet.](examples/face-study/comparison.jpg)

### Die Gesichtsform aus drei Ansichten lesen

Die erste Reihe zeigt orthografische Ansichten des Scans von Lee Perry-Smith. Mit den mitgelieferten Masken kannst du **02 Silhouette blockout** erneut bauen. Die Höhe von 0,33687 m ist der für die Büste gewählte Maßstab.

```powershell
$face = "$skill/references/examples/face-study"
python "$skill/scripts/formstudie.py" figur --front "$face/front.png" --seite "$face/profile.png" --hoehe 0.33687 --raster 96 --ausgabe arbeit/gesichtsblock
```

Die Konturen decken sich vorn zu 98,42 % und seitlich zu 98,57 %. Schräg ist trotzdem ein Wulst quer über das Mittelgesicht sichtbar. Stelle bei **03 Sculpt** beide Formschlüssel auf null. Erhöhe zuerst **Primary planes**, dann **Lips, lids and creases**. Die Formstufen beginnen auf der Blockout-Oberfläche und verwenden geglättete, am Scan abgetastete Positionen. Dadurch ist für die Übung auch die Tiefe bekannt.

- **Nase.** Bestimme vorn die Breite anhand der Nasenflügel. Ziehe im Profil Rücken und Spitze vor. Führe die Seitenwand in der Schrägansicht zum inneren Augenwinkel zurück. So bleibt der Vorsprung auf die Nase begrenzt.
- **Lippen.** Lege Mundwinkel und Lippenspalt von vorn fest. Das Profil zeigt den Vorsprung der Oberlippe und den Rücksprung unter der Unterlippe. Schräg erkennst du, wie schnell das Volumen zu den Mundwinkeln abnimmt. Im geschlossenen Mund bleiben die inneren Kontaktflächen verdeckt.
- **Wangen.** Verfolge schräg den Richtungswechsel unter dem äußeren Augenwinkel. Führe das Jochbein nach außen und die untere Wange zum Kiefer zurück. Aus der Schattierung von vorn allein bleibt die Tiefe mehrdeutig.

### Zielnetz prüfen und Details übertragen

**04 Target** hat 2.256 Basisflächen. Zweimaliges Un-Subdivide des Quadnetzes des Scans erhält die anatomischen Ringe. Stelle Multires im Ansichtsfenster auf Stufe 0. Hebe im Edit Mode die Auswahl auf, wähle eine Vertexgruppe und klicke auf **Select**. Jeder Lippenring hat 24 verbundene Kanten. Jedes Auge hat einen Lidrand mit 16 und einen äußeren Ring mit 19 Kanten. Die statische Büste bewahrt den Ausdruck des Scans mit geschlossenen Augen und Lippen.

**05 Transfer** ist eine Mesh-Kopie von Stufe 2 des Zielnetzes. Der erste Shrinkwrap verwendet **Nearest Surface Point** auf **03 Sculpt**. Blende **05** allein ein und deaktiviere den zweiten Modifikator im Ansichtsfenster. Die 19 Punkte der Gruppe **Upper lip witnesses** wurden vor der Projektion gezielt zur Gegenseite versetzt. Hebe im Edit Mode die Auswahl auf, wähle die Prüfgruppe mit **Select** und zentriere sie mit **Frame Selected**. Blicke mit aktivierter Röntgenansicht entlang des Lippenspalts. Beide Modifikatoren zeigen ihre Wirkung am Editierkäfig. So folgen die ausgewählten Punkte der Umschaltung. Trotz geringem Abstand zum Sculpt können Punkte der Oberlippe auf der Unterlippe landen.

Schalte den zweiten Shrinkwrap ein. Er wirkt nur auf die Prüfgruppe und verwendet **06 Source mask**, einen zusammenhängenden Ausschnitt der Oberlippe. Alle 19 Punkte liegen wieder weniger als 0,001 mm von der richtigen Fläche entfernt. Beim Fehlversuch waren es 0,31 bis 1,61 mm. Bei einem Lid isolierst du entsprechend das gewünschte Augenlid. An engen Falten behält die Übertragung außerdem die Käfigpositionen bei, wo die Projektion Dreiecke umklappen würde.

![Schnitt nahe der Mundmitte. Derselbe Punkt landet bei freier Projektion auf der unteren Fläche und mit isolierter Quelle wieder auf der oberen.](examples/face-study/lip-section.png)

Zum erneuten Übertragen duplizierst du **05** mit beiden aktiven Modifikatoren und wandelst das Duplikat in ein Mesh um. Blende **04** wieder ein. Wähle das umgewandelte Mesh und anschließend mit Umschalt **04 Target** als aktives Objekt im Object Mode. Stelle die Multires-Ansicht auf Stufe 2 und klicke auf **Reshape**. Im gespeicherten Zielnetz ist das Ergebnis bereits enthalten. Stufe 2 hat 35.656 Flächen. Der mittlere Abstand seiner Punkte zum Sculpt sank von 0,378 mm vor der Übertragung auf 0,0034 mm. In den letzten beiden Vergleichsreihen lassen sich Lippenlinie, Nasenprofil und Wangenkontur direkt vergleichen.

Beispiel und Abbildungen bearbeiten *Infinite, 3D Head Scan* von Lee Perry-Smith. Morgan McGuire und Guedis Cardenas konvertierten die Daten. Keijiro Takahashi bereitete die FBX-Datei auf. [Quelle](https://github.com/keijiro/InfiniteScan/tree/150b6c46ebb6a011b93ed2e0fee9b612df78281b) · [CC BY 3.0 und ursprüngliche Quellenangaben](examples/face-study/License.txt)

## Eng anliegendes Kleidungsstück

```powershell
python "$skill/scripts/formstudie.py" kleidung arbeit/figur/modell.blend --koerper Figur --unten 0.50 --oben 0.63 --abstand 0.007 --staerke 0.002 --ausgabe arbeit/kleidung
python "$skill/scripts/studio.py" asset arbeit/kleidung/modell.blend arbeit/passformbilder --prefix Figur --prefix Kleidungsband --views
```

Die beiden Höhen sind Anteile der Gesamthöhe entlang der Welt-Z-Achse. Der Helfer schneidet ein Oberflächenband aus dem ausgewerteten Körper, verwendet die größte zusammenhängende Fläche und versetzt sie entlang der Körpernormalen. So lässt sich etwa ein breites Leibband an einem aufrecht stehenden, geschlossenen Mesh modellieren. `abstand` und `staerke` beziehen sich auf Meter. Die Stoffstärke bleibt als Solidify-Modifikator editierbar. Originalkörper und abgeleitetes Kleidungsstück liegen in der neuen Blend-Datei.

`modellpruefung.json` prüft das fertige Kleidungsstück gegen die Körperoberfläche. Für eine durchdringungsfreie statische Passform müssen die Zahl überlappender Flächenpaare null und der kleinste signierte Punktabstand positiv sein. Bei `überarbeiten` die Höhen oder den Abstand anpassen und erneut prüfen. Bei Armkontakt im gewählten Höhenband kann die Fläche mit den Armen verbunden sein. Die Prüfung gilt für die gespeicherte Pose. Eine veränderte Pose benötigt eine neue Kollisionsprüfung. [Blender-Solidify-Modifikator](https://docs.blender.org/manual/en/latest/modeling/modifiers/generate/solidify.html)

## Gedrehte Requisite mit konstruktiven Maßen

```powershell
python "$skill/scripts/formstudie.py" requisite --radius 0.04 --hoehe 0.095 --bohrung 0.01 --ausgabe arbeit/spule
python "$skill/scripts/studio.py" asset arbeit/spule/modell.blend arbeit/spulenpruefung --prefix Spule --views --glb
```

Die Spule entsteht aus einem geschlossenen radialen Profil. Es enthält die Anschlüsse von Kern und Flanschen, kleine Fasen und die Innenwand der durchgehenden Bohrung. `--bohrung` gibt den Radius an. Die UV-Abwicklung läuft in einer Richtung um den Umfang und in der anderen über den Profilweg. Das Verfahren eignet sich auch als Vorlage für gedrehte Griffe oder Rollen. Für ein anderes Profil die Radien und Höhen in `spool()` an dessen Funktionsflächen anpassen und den tatsächlichen Durchmesser, freie Innenöffnung und Kanten prüfen.

## Automatische Topologie

`--konturfehler` bestimmt bei der Spule den zulässigen radialen Fehler in Metern (Standard 0,0001 m). Die Umfangssegmente folgen aus Radius und Sehnenfehler. Die Profilringe an Bohrung und Fasen bleiben erhalten. Bei 40 mm Radius entstehen 48 Segmente und 1.536 Dreiecke mit höchstens 0,086 mm radialer Abweichung. Die analytische UV-Abwicklung bleibt neben dem geprüften Texturatlas verfügbar.

Bei statischen Querschnittsmodellen können unter `topologie` die Grenzen `mass_m`, `silhouette_m` und `oberflaeche_m` im Modellplan stehen. Jede fehlende Grenze beträgt 0,1 % der größten Ausdehnung. Lokalstudio prüft die Dreiecksreduktion, Öffnungen, harte Kanten, Material- und UV-Grenzen vor der UV-Erzeugung. Maße werden in Weltkoordinaten gemessen, die Oberfläche in beiden Richtungen an Eckpunkten, Kantenmitten und Dreieckszentren. Für die Silhouette vergleicht der Skill in drei orthografischen Ansichten jeweils 64 horizontale und vertikale Schnitte einschließlich Öffnungen. Die beiden letzten Messungen sind Stichproben. Der Befund listet die geprüften Varianten und die Entscheidung.

Figur und Kleidung behalten ihre vorhandenen Kantenringe, Gewichte und Formschlüssel. Der Faltenplan kann mit `"pruefframes": [1, 9, 24]` wichtige Posen vorgeben. Ohne Vorgabe berücksichtigt der Skill den aktuellen Frame sowie Anfang, Mitte und Ende vorhandener Objekt-, Armatur- und Formschlüssel-Aktionen. Er prüft die ausgewerteten Posen auf endliche Koordinaten und kollabierte Dreiecke.

## Lokaler Funktionsnachweis

Aus den Übungsvorlagen entstand eine 1,72 m hohe Figur. Bei 96 Abtastungen betrug die Silhouettenübereinstimmung vorne 95,72 % und seitlich 95,00 %. Das Mesh hatte 9.152 Flächen, null nichtmannigfaltige Kanten und null flächenlose Polygone. Die vier Kontrollansichten wurden in Blender gerendert. Das 2 mm starke Kleidungsband ergab in dieser Pose null überschneidende Flächenpaare und 6,71 mm kleinsten gemessenen Abstand. Die 80 × 80 × 95 mm große Spule hatte eine Bohrung von 20 mm Durchmesser, in der früheren Fassung mit festen 72 Segmenten 1.152 Flächen und null nichtmannigfaltige Kanten. Sie wurde als GLB exportiert.
