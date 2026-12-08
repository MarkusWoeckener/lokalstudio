# Material- und Lichtstudio

[PowerShell im Projektordner vorbereiten](../SKILL.md#set-up-the-specialist-examples).

Die aufgerufenen Werkzeuge starten Blender im Hintergrund. Jede Variante erhält eine eigene Datei.

## Sechs Oberflächen sehen und verändern

```powershell
python "$skill/scripts/look.py" swatches arbeit/materialstudio.blend
python "$skill/scripts/studio.py" render arbeit/materialstudio.blend arbeit/weich --samples 20
```

Die sechs Kugeln besitzen dieselbe Geometrie. Oben stehen Kalkstein, Eiche und Bronze von links nach rechts. Unten stehen Glas, glasierte Keramik und lackiertes Eisen. Die weiße Linie hinter dem Glas macht die Lichtbrechung sichtbar. Die Materialien lassen sich in Blender bearbeiten oder über **Datei → Anfügen → Material** in andere Projekte übernehmen. Die englischen Blender-Menüs nennen den Befehl **File → Append**.

- **Kalkstein:** Zwei mineralische Farbtöne, örtlich unterschiedliche Rauheit und feinkörniges Relief.
- **Eiche:** In einer Achse gestreckte, prozedurale Maserung. Die Orientierung folgt dem lokalen Koordinatensystem des Objekts.
- **Bronze:** Poliertes Metall und mattere, grünliche Patina. Eine gemeinsame Maske steuert Farbe, Metallanteil und Rauheit.
- **Glas:** Transmission und Lichtbrechung mit Brechungsindex 1,48. Für eine belastbare Brechung ein geschlossenes Volumen modellieren.
- **Keramik:** Farbiger Scherben mit klarer Glasurschicht. Das Glanzlicht reagiert getrennt auf die Rauheit der Glasur.
- **Lackiertes Eisen:** Roter Lack mit freiliegendem Metall. `--wear` steuert wie bei Bronze die sichtbare Schichtverteilung zwischen 0 und 1. Das Muster ist prozedural. Historisch belegte Schäden oder Inschriften müssen anhand ihrer Quellen platziert werden.

Ein Material auf vorhandene Bauteile übertragen:

```powershell
python "$skill/scripts/look.py" apply arbeit/bogen.blend arbeit/bronze.blend --object "Keil*" --material bronze --wear 0.72
```

`--object` akzeptiert einen Namen oder ein Suchmuster und kann wiederholt werden. Der Materialwechsel ersetzt alle Materialslots der passenden Meshes in der neuen Datei. Geteilte Meshdaten werden vorher eigenständig kopiert. Bei Bauteilen mit mehreren zu erhaltenden Materialzonen das Material in Blender nur dem vorgesehenen Slot zuweisen.

Für seidenmatten, warmweißen **Alabaster** stehen `look.py apply … --material alabaster` und der Werkstoffschlüssel `alabaster` der gemeinsamen Materialbibliothek zur Verfügung. Das eigenständige Blender-Asset liegt unter `templates/materialien/alabaster.blend`. Seine räumliche Maserung läuft durch das Objekt. Bei angewendeter Objektskalierung entsprechen die Materialmaße Metern. Das Material nutzt 4,8 mm Streumaßstab und benötigt in Blender keine UV-Karte.

## Porträt und historische Werkstoffe

Die neuen Werkstoffe sind über `look.py apply` und `materialfamilien.py zuweisen` unter ihrem Katalognamen verfügbar. [Haut, Auge und Haar](materialien-portrait.md), [Bauwerkstoffe und Einlagen](materialien-bau.md) und [Werkstoffe der Fundobjekte](materialien-objekte.md) dokumentieren Maßstab, Anwendung und Herkunft. [Geprüfte Materialproben öffnen](materialproben.html).

## Ergänzungen für KV62 und Sahure

[Materialbedarf und Quellenabgleich](aegypten-abdeckung.md) · [Prüftafeln und unabhängige Einzelurteile](aegypten-materialproben.html) · [Keramik, Metalle und Fassungen](aegypten-fund.md) · [Bau- und Gesteinsmaterialien](aegypten-mineral.md) · [Organische Materialien](aegypten-organik.md)

## Eigene Oberflächenfotos und PBR-Texturen

```powershell
python "$skill/scripts/look.py" apply arbeit/bogen.blend arbeit/stein.blend --object "Keil*" --albedo stein/farbe.png --roughness-map stein/rauheit.png --normal-map stein/normale.png --tiling 2
```

Den Befehl im Projektordner ausführen. Das Mesh braucht UV-Koordinaten. Das Werkzeug liest `--albedo` als sRGB und bettet alle Bilder in die neue Blender-Datei ein. Einzelne Graustufenkarten lassen sich mit `--roughness-map` und/oder `--metal-map` angeben. Für eine gepackte ORM-Textur gilt der folgende Aufruf. Grün liefert die Rauheit, Blau den Metallanteil. Rot (Umgebungsverdeckung) bleibt ungenutzt. Beide Varianten lesen Materialdaten und Normalen als Non-Color.

```powershell
python "$skill/scripts/look.py" apply arbeit/bogen.blend arbeit/stein-orm.blend --object "Keil*" --albedo stein/farbe.png --orm-map stein/orm.png --normal-map stein/normal-dx.png --normal-convention directx
```

Für Normalenkarten im Tangentenraum gilt standardmäßig OpenGL (+Y). Bei einer DirectX-Karte (−Y) in beiden Varianten `--normal-convention directx` ergänzen. `--tiling` gibt Wiederholungen pro UV-Einheit an. Für metrisch korrekte Texturgröße UV-Abwicklung und Aufnahmemaßstab abgleichen. Ein beleuchtetes Foto kann Schatten enthalten, die sich unter einer anderen Lichtquelle optisch verdoppeln.

## Licht vergleichen

```powershell
python "$skill/scripts/look.py" apply arbeit/materialstudio.blend arbeit/streif.blend --object "Probe-*" --rig streiflicht
python "$skill/scripts/look.py" apply arbeit/materialstudio.blend arbeit/kontur.blend --object "Probe-*" --rig gegenlicht
python "$skill/scripts/studio.py" render arbeit/streif.blend arbeit/streif --samples 20
```

`weich` zeigt breite Reflexe und weiche Schatten, `streiflicht` hebt seitliche Konturen hervor und `gegenlicht` betont die äußere Kante und transparente Materialien. Die Anordnung folgt der aktiven Kamera und der Ausdehnung der ausgewählten Meshes. Die neue Datei blendet vorhandene Lichtobjekte für den Render aus und erhält eine Studiowelt. Selbstleuchtende Geometrie bleibt Teil der Szene. Bei animierten Szenen Licht und Auswahl am vorgesehenen Vergleichsbild kontrollieren.

Ein eigenes equirektangulares HDR-/EXR-Panorama lässt sich als Weltlicht einbetten. Der angenommene Eingangsfarbraum ist Linear Rec.709. Für anders kodierte Quellen den vom Ersteller angegebenen OCIO-Farbraum über `--env-space` setzen. `--env-rotation` dreht das Panorama um die Z-Achse, `--env-strength` skaliert seine Helligkeit. Ohne neues Lichtsetup bleiben vorhandene Lichtobjekte aktiv.

```powershell
python "$skill/scripts/look.py" apply arbeit/materialstudio.blend arbeit/hoflicht.blend --object "Probe-*" --environment licht/hof.exr --env-strength 0.6 --env-rotation 45
```

Für eine reine Belichtungsprobe dieselbe Szene mit `--exposure -4` kopieren. Die Kamera und die Lampenpositionen bleiben dabei identisch. Für den anschließenden Vergleich siehe [regionale Bildkritik](bildkritik.md).

## Beide Seiten eines Reliefs prüfen

Zuerst ein gemeinsames Baumerkmal in Vorlage und Modell suchen, etwa eine abgeschrägte Ecke, ein Scharnier oder eine Kufe. Modellseite, Blickrichtung und Richtung nach oben festhalten. Bleiben wegen einer möglicherweise gespiegelten Abbildung oder eines verdeckten Merkmals zwei Zuordnungen plausibel, beide nennen und die zur Klärung benötigte Ansicht angeben.

Im [Tafelentwurf](examples/relief/design.svg) zeigt A die abgeschrägte Ecke oben rechts und einen Ring. Auf B liegt dieselbe Ecke oben links über zwei Winkelzeichen. Die lokale +Y-Achse weist nach oben. Seite A von +Z in Richtung −Z betrachten, Seite B von −Z in Richtung +Z. Beim Wenden um die Hochachse wechselt die Ecke wie im Entwurf die Bildseite.

Für die Oberflächenprüfung zeigen die orthografischen Cycles-Aufnahmen denselben Ausschnitt. Das Streiflicht fällt in beiden Bildern von links oben unter etwa 16° zur Tafelfläche ein. Zuerst die erhabenen Kanten und ihre Schlagschatten verfolgen, dann die freien Flächen jenseits der Schatten ansehen. Auf A wirft der Ring einen gebogenen Schatten. Auf B wirft jedes Winkelzeichen seinen eigenen abgewinkelten Schatten. Die großen Flächen unter und neben den Motiven zeigen einen weichen Helligkeitsverlauf ohne wiederkehrende Rippen.

![Seite A mit abgeschrägter Ecke oben rechts und erhabenem Ring auf glattem Grund](examples/relief/ring.png)

![Seite B mit abgeschrägter Ecke oben links, zwei erhabenen Winkelzeichen und freier Fläche darunter](examples/relief/chevrons.png)

## Backen und Übergabe an Spiel-Engines

```powershell
python "$skill/scripts/bake_asset.py" arbeit/materialstudio.blend Probe-2-eiche arbeit/eiche-export --size 512
```

Das Werkzeug übernimmt das statische Mesh mit ausgewerteten Modifikatoren und erzeugt ein eigenes UV-Atlaslayout. Cycles backt Albedo, Rauheit, Metallanteil und Tangentenraum-Normalen. Das Ergebnis enthält drei PNGs sowie `modell.glb` mit eingebetteten Texturen. Die kombinierte Karte enthält Rauheit im grünen und Metallanteil im blauen Kanal. Die GLB kann direkt in die Ziel-Engine importiert werden.

Modellbau und Bake vergleichen auf der fertigen Geometrie zwei Abwicklungen. *Minimum Stretch* übernimmt markierte Nähte. Ohne Markierungen verwendet es vorhandene UV-Sprünge, etwa die 0/1-Naht eines Drehkörpers. Dabei hat die Render-UV Vorrang vor der im Editor aktiven UV. Fehlen auch dort Schnitte, leitet das Werkzeug sie aus einer Winkelprojektion ab. *Smart UV Project* bildet den zweiten Kandidaten. Die Inseln erhalten eine einheitliche mittlere Texeldichte pro Quadratmeter Oberfläche und Platz für die Randpixel des Bakes. Mit `--size 1024 --pixels-per-meter 256` forderst du beispielsweise 256 Pixel pro Meter. Ohne feste Dichte füllt das Werkzeug den verfügbaren Atlas. Die Quell-UVs für Fotos, Masken und Inschriften werden beim Backen weiter für die Abtastung verwendet.

`uv_atlas` im Modellbericht bzw. in `asset.json` nennt für jeden gültigen Kandidaten die flächengewichtete Verzerrung (1 entspricht winkeltreuer Abwicklung), relative Dichtestreuung, belegte Atlasfläche und den gemessenen kleinsten Inselabstand in Pixeln. Bei nur einer Insel entfällt der Abstand. Kollabierte, nicht endliche, überlappende oder außerhalb des Atlas liegende UV-Dreiecke scheiden aus, ebenso zu eng gepackte Inseln. Der gültige Kandidat mit der kleinsten Summe aus Verzerrungsüberschuss, Dichtestreuung und freiem Flächenanteil gewinnt. Wenn keine Variante passt, nennt der Fehler die Gründe. Bei Platzmangel die Auflösung erhöhen oder die Zieldichte senken.

Der unterstützte Fall sind deckende Oberflächen mit einem direkt an den Materialausgang angeschlossenen Principled BSDF je Materialslot. Transparenz und Klarlack werden beim Prüfen der Quelle zurückgewiesen. Das Werkzeug bildet die genannten Kanäle ab. Für weitere Eigenschaften wie Emission, Subsurface oder Anisotropie einen passenden Zielshader verwenden. Schmale UV-Inseln und extreme Nahaufnahmen benötigen gegebenenfalls eine höhere Atlasauflösung.

### Spielmesh für ein detailliertes Modell übergeben

Nutze diese Übergabe, wenn ein fertiges, detailliertes Modell eine leichte Fassung für Spiel, Web oder Echtzeit braucht: ein Sculpt, ein per Boolean zusammengeführtes oder unterteiltes Objekt oder eine Sammlung von Teilen, etwa ein Krug mit Henkeln. Gib die detaillierte Quelle und ein Spielziel an. Das Ziel ist ein Dreiecksbudget, eine Abweichungstoleranz in Metern oder beides. Der erste Befehl läuft im Ordner des [Krug-Tutorials](en/storage-jar/tutorial.md) auf dessen `result/jar.blend`. Ohne `--game-mesh` reduziert das Werkzeug die Quelle selbst. Mit `--game-mesh` übernimmt es dein eigenes Low-Mesh unverändert und durchläuft denselben Bake, Export und Bericht.

```powershell
python "$skill/scripts/game_asset.py" result/jar.blend "Storage jar" krug-spiel --triangles 1500 --size 256 --size 1024
python "$skill/scripts/game_asset.py" "$skill/references/examples/face-study/face-study.blend" "04 Target - editable cage" arbeit/gesicht-spiel --triangles 3000 --tolerance 0.003 --regions arbeit/gesicht-regionen.json --size 1024
```

Die Quelle ist ein Mesh oder eine Sammlung. Bei einer Sammlung werden alle gerenderten Oberflächen in Weltkoordinaten zusammengeführt, auch Kurven wie die Krughenkel. Ohne Budget sucht das Werkzeug die kleinste Dreieckszahl, die die Toleranz einhält. Mit beiden Angaben bleibt es im Budget und meldet, ob die Toleranz hält. Relief, Verrundungen und feine Rillen, die das Spielmesh verliert, werden aus der Quelle in die Tangentenraum-Normalmap gebacken. Farbe, Rauheit und Metallanteil stammen aus dem Quellmaterial, ohne Material aus einem neutralen Grau. Die Strahllänge beträgt standardmäßig das Dreifache der gemessenen Abweichung. Setze `--ray-distance` in Metern, wenn eine Gegenwand näher liegt. Jede `--size` ergibt einen Bake-Ordner aus derselben Vorbereitung.

Regionen benennen die wichtigsten Teile. Eine Box erfasst einen Teil für Nahansichten in Weltmetern. Eine Silhouette erfasst die Oberfläche, die aus einer Blickrichtung bis 15° streifend erscheint. Eine Region ohne eigene Toleranz verwendet `--tolerance`.

```json
{"regions": [
  {"name": "mouth", "box": [[-0.03, -0.14, 0.16], [0.03, -0.06, 0.2]], "tolerance": 0.001},
  {"name": "profile", "silhouette": [1, 0, 0], "tolerance": 0.002}
]}
```

Der Ausgabeordner enthält `report.md`, `report.json`, `comparison.png`, die Bake-Vorbereitung `setup.blend` und je Texturgröße einen Ordner mit `modell.glb` und den PNGs. Lies den Bericht in dieser Reihenfolge:

1. **Ergebnis.** Eine nicht bestandene Prüfung endet mit Status 1 und behält den gemessenen Bericht. Jede Meldung nennt Budget, Gesamttoleranz oder Region.
2. **Dreiecke.** Gezählt im jeweils reimportierten GLB, verglichen mit dem Budget.
3. **Abweichung.** Gemessen am reimportierten GLB in beide Richtungen. *Source → game* zeigt verlorene Details, etwa eine abgeschnittene Rundung oder ein fehlendes Teil. *Game → source* zeigt, wo das Spielmesh die Oberfläche verlässt. Eine Richtung allein kann Fehler verbergen: Ein grobes Mesh kann auf der Quelloberfläche liegen und trotzdem eine ganze Rundung verfehlen. Das Maximum entscheidet. 95-%-Wert und Mittel zeigen, ob es eine örtliche Spitze oder ein allgemeiner Versatz ist. Eine Region über ihrer Toleranz fällt durch, auch wenn der Gesamtwert besteht.
4. **Texturen.** Dateigröße jeder Map und jedes GLB je Größe. *Difference to source* ist die mittlere RGB-Differenz je Ansicht. Dasselbe Mesh ohne Normalmap liefert den Vergleichswert. Ein kleinerer Wert mit Map zeigt das wiederhergestellte Relief.
5. **Vergleich.** Eine Zeile je Ansicht (vorn, Seite, schräg und eine Nahansicht der ersten Box-Region) und je eine Spalte für Quelle, jede Texturgröße und das Spielmesh ohne Normalmap. Alle Spalten teilen Kameras und Licht. Den Unterschied der Größen zeigt die Nahansicht. Ein ausgefranster Saum an einer harten Kante oder Lippenlinie bedeutet, dass die Strahlen die falsche Fläche trafen. Verkürze `--ray-distance`, erlaube mehr Dreiecke oder gib dem Teil eine Region mit eigener Toleranz.

Bei der Gesichtsstudie endet die Reduktion bei 2.831 Dreiecken aus dem Ziel mit 71.312 Dreiecken und hält den Kopf auf 2,0 mm genau, innerhalb der Toleranz von 3 mm. Die Normalmap stellt Lider, Nasenflügel und Ohrfalten wieder her, die das bloße Spielmesh verliert. Die Prüfung schlägt trotzdem fehl: Die Region am Mund weicht 1,74 mm ab, bei 1 mm Toleranz, und die Nahansicht zeigt eine gezackte Lippenlinie. Erlaube mehr Dreiecke, bevor du dieses Mesh für Nahaufnahmen des Mundes verwendest. Die Krugsammlung sinkt von 8.676 auf unter 1.500 Dreiecke, und die gebackene Map glättet die facettierten Henkel.

Für die Messung in Bildschirmgröße speichere die aktive Zielkamera, den gewünschten Frame und die Ausgabeauflösung samt Prozentsatz im Blend-Projekt. Dieselbe Übergabe rendert dann deckende Masken der Quelle und jedes Reimports. Die Messung verwendet NumPy und SciPy im Kommandozeilen-Python (`python -m pip install numpy scipy`). Unter **Project-camera silhouette** steht der maximale Abstand zur nächsten Kontur in beiden Richtungen in Ausgabepixeln. Er schließt Innenkanten wie die eines Henkels ein. Das Vergleichsbild markiert verlorene Fläche blau und hinzugekommene Fläche orange. Für jede nummerierte Öffnung steht dabei, ob sich an ihrer Position weiterhin eine geschlossene Öffnung befindet, die Fläche gefüllt ist oder eine Verbindung zum Außenraum besteht. Diese Messwerte ergänzen die Prüfung des Dreiecksbudgets und der Abstände in Metern. Fehlt eine aktive Projektkamera, nennt der Bericht den Grund und enthält weiterhin die bisherigen Ansichten.

### Spielmesh aus dem Bauplan neu erzeugen

Hast du das Modell mit den eigenen Bauwerkzeugen des Skills aus einem Plan gebaut, erzeuge das Spielmesh aus diesem Plan neu, statt das fertige Mesh zu reduzieren. Eine Reduktion verteilt Dreiecke gleichmäßig und kann fließende Formen brechen. Das Bauwerkzeug setzt Punkte nur dort, wo die Form sie braucht: Ein Profil behält Punkte, wo sich seine Krümmung ändert, und ein runder Querschnitt bekommt so viele Ecken, wie seine Größe braucht. Gib den Plan mit `--plan` an. Das Ergebnis durchläuft dasselbe Backen, denselben Export und denselben Bericht wie oben.

```powershell
python "$skill/scripts/game_asset.py" result/jar.blend "Storage jar" krug-plan-spiel --plan jar.json --outside 0.0015 --size 512
python "$skill/scripts/game_asset.py" leiste/modell.blend Leiste leiste-spiel --plan leiste.json --outside 0.0005
```

Diese Bauwerkzeuge können ihre Teile neu erzeugen:

- **Gedrehtes Gefäß** (Plan des Vorratskrugs): gedrehter Körper mit gezogenen Henkeln.
- **Profilpfad** (`profilpfad`-Plan): Schienen, Leisten, Griffe und andere Querschnitte entlang eines Pfads. Pläne mit Zierkopien werden abgelehnt; setze Ornamente gesondert auf das Spielmesh.
- **Profilkante** (`profilkante`-Plan): das Unterteilungsgehäuse. Die Außentoleranz wählt die gröbste Unterteilungsstufe, die sie einhält.

Modellierte oder freie Formen ohne Plan bleiben bei der Reduktion oder brauchen eine Retopologie von Hand. Auch was du nach dem Bau von Hand geändert hast, steht nicht im Plan. Das neu erzeugte Mesh baut nach, was der Plan sagt, und der Abweichungsbericht zeigt, wo das detaillierte Modell davon abweicht.

Wähle die Toleranzen in Metern:

| Option | Was sie begrenzt | Vorgabe |
| --- | --- | --- |
| `--outside` | Sichtbare Abweichung an Flächen, die im Spiel zu sehen sind. Ein gedrehtes Profil teilt sie zwischen weggelassenen Profilpunkten und Ringecken auf. Die Lippe eines Gefäßes zählt als außen. | `--tolerance` |
| `--inside` | Selten gesehene Flächen wie das Innere eines Gefäßes. Innere Ecken bleiben auf der gezeichneten Fläche, der Hohlraum wächst also nie in die Wand. | 4 × außen |
| `--sweep-path` | Wie weit ein neu abgetasteter Pfad seine Kurve abkürzen darf. | halbe Außentoleranz |
| `--section` | Wie weit Querschnittsecken den gezeichneten Querschnitt verlassen dürfen. Runde Querschnitte angesetzter Teile bleiben innerhalb ihres Kreises. | halbe Außentoleranz |
| `--lead-in` | Länge, die an jedem Ansatzende in der geplanten Richtung bleibt. | Breite des Querschnitts |

Beginne außen mit etwa 0,5 % der Objektgröße und verschärfe die Toleranz für Nahaufnahmen. Ein Ansatzende und sein Einlauf bleiben immer erhalten, damit ein Teil in der geplanten Richtung in seinen Träger läuft. Teile, die das detaillierte Modell mit einem Boolean verbindet, durchdringen sich im Spielmesh einfach, und die gebackene Normalmap liefert die Naht. Das Werkzeug prüft, dass kein angesetztes Teil durch die Fläche seines Trägers reicht, hinter der es bleiben muss, etwa das Innere eines Krugs. Ein Fehler nennt das Teil. Zum Beispiel streckt `--sweep-path 0.03 --lead-in 0.001` die Krughenkel so, dass sie in den Hohlraum schneiden: *Part 'Right handle' reaches through the inside surface of 'Jar body'*. Die Übergabe hält dann vor dem Backen an und behält den Bericht. Verlängere den Einlauf oder verschärfe die Pfadtoleranz.

Der Bericht ergänzt eine Tabelle der neu erzeugten Teile (Ringe und Ecken, Pfadpunkte, Querschnittsecken, Unterteilungsstufe). Dazu kommen die Regionen *outside surface* und *inside surface* mit je eigener Toleranz, eine Prüfung der Gesamtmaße gegen die Außentoleranz und die Abweichung einer Reduktion auf dasselbe Budget, gemessen vor dem Export.

Beim Vorratskrug ergeben 1,5 mm außen und die vorgegebenen 6 mm innen 1.034 Dreiecke aus 8.676, etwa ein Achtel. Die Außenhaut bleibt innerhalb von 1,20 mm, die Maße stimmen auf 1,4 mm. Eine Reduktion auf dasselbe Budget weicht außen 1,94 mm ab. Die Vorgabe spendiert innen wenige Dreiecke, deshalb ist ihr Gesamtwert schlechter als der der Reduktion. Vergleiche die Zeile *outside surface*. Mit `--inside 0.0015` (1.378 Dreiecke) hält der neu erzeugte Krug insgesamt 1,20 mm, die Reduktion 3,04 mm.

Erzeuge neu, wenn es einen Plan gibt und die Form gedreht oder gezogen ist und lange fließende Umrisse hat, besonders bei kleinen Budgets. Reduziere, wenn es keinen Plan gibt, wenn die Details modelliert sind oder wenn das detaillierte Modell nach dem Bau von Hand bearbeitet wurde.

### Gravuren von einem separaten Mesh backen

Ermittle in der Blend-Datei deines Projekts die Objektnamen von deckungsgleichem Sculpt und Spielmesh. Übergib das Spielmesh als Positionsargument und das Sculpt nach `--detail-source`. Wähle einen neuen Ausgabeordner und bestimme die Strahllänge für dieses Paar.

Im [Beispiel mit zweiseitiger Platte](examples/relief/engraving.blend) liefert `Plate` den 20 cm breiten Umriss, den quadratischen Durchbruch und das deckende Material mit 324 Dreiecken. Das deckungsgleiche Mesh `Engraving` liefert die feinen Rillen mit 102.240 Dreiecken. Starte den Bake aus deinem Projektordner.

```powershell
python "$skill/scripts/bake_asset.py" "$skill/references/examples/relief/engraving.blend" Plate arbeit/platten-export --detail-source Engraving --ray-distance 0.04 --size 1024
```

Cycles nutzt *Selected to Active* für die Tangentenraum-Normalmap. Albedo, Rauheit und Metallanteil stammen weiterhin vom Ziel. Wende die Objektskalierung des Ziels an, damit die Abstände vorhersehbar sind. Die Strahlen starten eine halbe Strahllänge vor der Oberfläche und laufen entlang der Normalen nach innen. Die Länge gilt in Blender-Einheiten. Bei dieser Platte erfasst 0,04 einen Bereich von je 0,02 vor und hinter der Oberfläche. Das reicht für die 0,011 tiefe Ringnut. Die Rückseite liegt 0,092 entfernt. Wähle die Länge bei anderen Modellen so, dass sie die tiefste Nut und die höchste Erhebung erfasst und die Gegenseite außerhalb des Strahlsegments liegt. Durchbrüche und Änderungen am Umriss gehören ins Zielmesh.

Erfasst diese Reichweite eine Nachbarwand, dupliziere das Ziel an Ort und Stelle als Projektionskäfig. Verschiebe seine Punkte nach außen über die Erhebungen, im engen Spalt aber nur bis vor die Nachbarwand. Punktindizes, Flächen und Flächenreihenfolge müssen nach Auswertung der Modifier mit dem Ziel übereinstimmen. Die Strahlen starten am Käfig und laufen zur entsprechenden Zieloberfläche. Wähle ihre Länge so, dass sie von dort den Nutgrund erreichen. Beispiel für die Objekte `Walls`, `Sculpt` und `Projection cage` in einer Projektdatei:

```powershell
python "$skill/scripts/bake_asset.py" channel.blend Walls arbeit/kanal-export --detail-source Sculpt --cage "Projection cage" --ray-distance 0.16
```

Importiere `modell.glb` erneut und vergleiche beide Seiten bei gleichem Streiflicht. Auf der Ringseite liegt die abgeschrägte Ecke oben rechts, auf der Winkelseite oben links. Folge jeder Nut über die mittige UV-Naht und prüfe dann das glatte Feld hinter dem Motiv der Gegenseite. Das Bild zeigt die Quelle links und das [exportierte Spielmesh](examples/relief/engraving.glb) rechts.

![Zwei Reihen im selben Streiflicht. Quelle links und GLB-Reimport rechts zeigen vorn je eine Ringnut und hinten je zwei Winkel. Der quadratische Durchbruch ist in allen vier Ansichten offen.](examples/relief/engraving-comparison.jpg)

Die verwendeten Nodes und Bake-Verfahren sind in der Blender-Dokumentation beschrieben. [Principled BSDF](https://docs.blender.org/manual/en/latest/render/shader_nodes/shader/principled.html) · [Cycles Texture Baking](https://docs.blender.org/manual/en/latest/render/cycles/baking.html) · [glTF-Materialien](https://docs.blender.org/manual/en/latest/addons/import_export/scene_gltf2.html)
