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
