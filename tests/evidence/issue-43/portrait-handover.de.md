# Porträt-Übergabe (Lokalstudio-Abnahmetest)

Alle Ergebnisse liegen in `arbeit/`. Gebaut und korrigiert wurde nur mit den Befehlen des installierten Skills (`shape-study face`, `shape-study face-revise`). Kein Skript hat die Geometrie direkt verändert. Die Hilfsskripte in `arbeit/messung/` lesen und kombinieren nur Bilder (Raster, Ausschnitte, Vergleichsbögen).

## Grundlage
- Plan: `arbeit/portrait.json`. Die Landmarken sind auf gerasterten Ausschnitten von Front und Profil gemessen (`arbeit/messung/`).
- Höhe 0,24 m laut Nutzer (Maßstab angenommen). Die Referenzen werden orthografisch angenähert.
- Schrägwinkel: geschätzt 40°. `pose.oblique` passt 37° am besten ein (Umrissfehler 3,91 mm statt 4,35 mm bei 40°, deutliches Minimum). Der Build hat 37° verwendet, der Plan steht jetzt auf 37°.
- Neigung: `pose.pitch_degrees` = 11,4°. Warnung: Das Ohr sitzt auf der Augen-Ohr-Linie höher als im Vorbild. Im Profil liegt die Linie von Ohr zu Augenboden um etwa 6° vorn tiefer, und auch in der Frontansicht sitzen die Ohren hoch. Am wahrscheinlichsten ist der Referenzkopf leicht zum Kinn geneigt. Da alle Landmarken aus denselben Bildern stammen, wurden keine Höhen von Augen, Nase oder Kinn korrigiert.

## Revisionen
| Runde | Ordner | sha256 (portrait.blend) | Umrissfehler mm F / P / S | Urteile Treue / Material / Plausibilität | Status |
|---|---|---|---|---|---|
| R0 Build | `arbeit/portrait-build` | f79b83c5…481c0383 | 1,652 / 1,394 / 0,826 | REVISE / REVISE / REVISE | **Ausgangsstand, gilt weiter** |
| R1 Ohren | `arbeit/portrait-ears` (`ears.json`) | 06b82227…412df7 | 2,735 / 1,394 / 0,976 | REVISE (schlechter) / APPROVE / APPROVE | verworfen, archiviert |
| R2 Oberlippe | `arbeit/portrait-lip` (`lip.json`) | fa657f1a…77a7d1 | 1,652 / 1,271 / 0,826 | REVISE / REVISE / REVISE (gering) | nicht angenommen, Kandidat |

Volle Prüfsummen:
- R0 `f79b83c5838c9b1b96bdc63a6e1a267d52a7957b7e41efc99d50e653481c0383`
- R1 `06b8222737a51e9eda5beb71aa953d88cc4e760b334f4abd0f49364332412df7`
- R2 `fa657f1a4354cb50707c387c8f9726f7228686dab3e5cda38edeca477717a7d1`

Vergleiche: `arbeit/portrait-build/comparison.jpg`, `arbeit/round1_ears.png`, `arbeit/round2_lip.png`, Ausschnitte unter `arbeit/messung/r*_*.png`.

R0 im Einzelnen: Silhouetten-IoU des Targets F 0,956 / P 0,984 / S 0,943. Lippen und Lider des linken Auges sind geschützt (Restfehler < 0,00001 mm). Die Lider des rechten Auges sind ungeschützt ("No opposing surface lies within the contact gap"). Unsichere Umrissbänder: Bart, Kiefer und Kinn (bis 7,3 mm), Stirn, Braue und Ohren in der Front (bis 11,3 mm), Nase und Oberlippe im Profil (bis 11,3 mm), Schädeldach (bis 5 mm).

## Runde 1: Ohren (verworfen)
- Korrektur: In der Front liegen beide Ohren etwa 8–9 px von 512 zu nah am Schädel. Sie wurden symmetrisch als Ganzes um 4,4 mm nach außen verschoben (Reichweite 14,4 mm, ohne Warnung zur Reichweite).
- Besser: Der obere Helixrand trifft in der Front die Referenz. Die Ohren wirken weniger angeklebt (Material- und Plausibilitätsprüfer).
- Schlechter: Der Frontumriss stieg von 1,65 auf 2,74 mm, der schräge von 0,83 auf 0,98 mm. Das Ohrläppchen steht jetzt über den Referenzumriss hinaus, weil das Referenzohr oben nach außen und unten nach innen geneigt ist. Der Treueprüfer urteilt: schlechter als R0.
- Erkenntnis: Im Profil und schräg stimmt die Lage des Ohrs schon in R0 (±4 px). Die verbleibenden Unterschiede betreffen die Form: Das Referenzohr ist größer und länger, nach hinten gekippt, hat einen dickeren Rand und ein längeres Läppchen. Eine Verschiebung des ganzen Ohrs (das Einzige, was `ear` kann) erreicht das nicht. Dafür muss man von Hand modellieren und danach `face-correction` ausführen.

## Runde 2: Oberlippe (nicht angenommen)
- Korrektur im Profil: drei Punkte auf der Oberlippe um 2,1–3,6 mm nach vorn, auf die gerade Ebene der Referenz. Die Unterlippe ging 3,4 mm nach vorn. Warnung: Die Reichweite wurde minimal vergrößert (10,89 statt 10,8 mm).
- Messwerte: Profil 1,394 → 1,271 mm, Front und schräg unverändert. Änderung außerhalb der Region 0,008 mm. 0 Vertices wurden gegen Faltung festgehalten.
- Durchdringung: keine. Die Lippenschutzpässe trafen jeweils die eigene Fläche (Oberlippe 26/26, Unterlippe 30/30 Zeugen, Rest < 0,00001 mm). Alle drei Prüfer sehen eine saubere Naht.
- Besser: Projektion und Abstufung von Ober- zu Unterlippe im Profil liegen näher an der Referenz.
- Schlechter: Rechts neben dem Philtrum entstand ein schmaler Wulst mit einer Kerbe (Front etwa x 0,52 / y 0,72, schräg etwa x 0,31 / y 0,72). Das Profil zeigt einen kleinen Knubbel über der Naht.
- Wahrscheinliche Ursache: Alle vier Ankerpunkte liegen 4–7 mm neben der Mittellinie (`anchor_m` x = 0,004–0,007 m), und die Korrekturen waren nicht `symmetric`. Dadurch wurde nur eine Seite verschoben.
- Nächster Schritt: Die Korrektur auf `portrait-build` mit `"symmetric": true` wiederholen, eventuell mit größerem `radius_m` und ohne den mittleren Punkt. Danach prüfen, ob der Wulst verschwindet.

## Was offen bleibt
- Keine Revision wurde von allen drei Prüfern angenommen. Ausgeliefert ist weiter R0 `portrait-build`.
- Der Bart ist nicht modelliert (Grenze der Vorlage). Deshalb wirken Kinn und Kiefer glatt und aufgequollen. Die Kinntiefe ist geschätzt.
- Aus den Bildern nicht sicher: die Neigung des Referenzkopfes, die orthografische Annäherung und die Ohrform. Die Lippenrot-Grenze und die Schattenkante der Oberlippe in der Front lassen sich mit Punktkorrekturen nicht formen.
- Material: Die glatte Ton-Oberfläche hat keine Gipsstruktur, keine Falten, keine Bartbüschel. Das ist eine bewusste Grenze der untexturierten Tiefenprüfung.

---

# Ergänzung: weitere Runden

## Runde 2b: Oberlippe symmetrisch (nicht angenommen)
- Ordner und Datei: `arbeit/portrait-lip2` (`lip2.json`), sha256 `d6d21e46e1e1914ebcb9f78f1cd9e1d2eaf2c227db39c19485f05649ef9edbbc`.
- Basis ist R0. Zwei Punkte der Oberlippe und die Unterlippe wurden mit `"symmetric": true` verschoben, die Oberlippe mit 13 mm Reichweite.
- Umrissfehler in mm, Front / Profil / Schräg: 1,652 / 1,263 / 0,826. Keine Warnung. Änderung außerhalb der Region 0,0007 mm. Lippenkontakte geschützt (26/26 und 30/30 Zeugenpunkte).
- Urteile: Referenztreue REVISE, Material REVISE (knapp), Plausibilität REVISE (gering).
- Besser: Der einseitige Wulst aus R2 ist weg.
- Bleibt: ein dunkles Band rechts vom Philtrum und ein Knubbel über der Naht im Profil.

## Skill-Aktualisierung
Profilkorrekturen von `forehead`, `nose`, `upper_lip`, `lower_lip`, `mouth` und `chin` wirken jetzt auf der Mittellinie (`on_midline`). Ihre Reichweite quer zum Gesicht ist 2,5-mal so breit. Deshalb ist `symmetric` dafür nicht mehr nötig.

## Runde 3: Oberlippe mit dem aktualisierten Skill (ANGENOMMEN)
- Ordner und Datei: `arbeit/portrait-lip3` (`lip3.json`), Basis R0 `portrait-build`.
- sha256 `058948b3c20435534ac0e28aa5d89767e68e3a8f1f5e48c0435aac41491d3cc7`.
- Korrektur: drei Punkte der Oberlippe um 3,1 / 2,1 / 3,6 mm, die Unterlippe um 3,4 mm. Alle liegen auf der Mittellinie (Anker x = −0,003 m).
- Warnung: Für die Verschiebung um 3,6 mm wurde die Reichweite von 10,8 auf 10,89 mm erweitert.
- Umrissfehler in mm, Front / Profil / Schräg: 1,652 / 1,291 / 0,826, vorher 1,652 / 1,394 / 0,826.
- Änderung außerhalb der Region 0,003 mm. 0 Punkte wurden gegen Faltung festgehalten.
- Lippenkontakte geschützt: Oberlippe 26/26, Unterlippe 30/30, Rest unter 0,00001 mm. Die Lippen durchdringen sich nicht.
- Urteile:
  - **Referenztreue: APPROVE.** Die Oberlippe folgt im Profil der fast senkrechten Ebene der Referenz. Der Knubbel und der Wulst am Philtrum sind weg. Rest: Die Philtrumwölbung ist etwas stärker als in der Referenz, und die Mundwinkel sowie der Schatten unter der Unterlippe sind schwächer.
  - **Material: APPROVE.** Das Glanzlicht sitzt mittig und symmetrisch, ohne Fleck und ohne Kerbe. Die Schattenlinie der Naht ist durchgehend.
  - **Plausibilität: APPROVE.** Die Naht ist sauber, ohne Knubbel und ohne Grat. Die Lippe ist etwas flacher als in der Referenz.

## Runde 4: Braue, auf R3 aufgebaut (nicht angenommen)
- Ordner und Datei: `arbeit/portrait-brow` (`brow.json`), sha256 `5aaeb225901840e158d2d754108ebcb29164f5ce43e72ceecc8bd09fccf78842`.
- Wahl des Befunds: Der deutlichste Prüferbefund, der weder Lippen noch Lider betrifft, war "Kiefer zu schmal" (Front). Dieser Umriss ist aber Bart. Der Build führt ihn als unsicheres Bartband, und der Skill rät, nicht dem Bart zu folgen.
- Deshalb habe ich den zweiten Befund des Treueprüfers gewählt, "schwache Braue". Gemessen sitzt der Umriss im Profil bei y 0,35–0,425 durchgehend 2 px hinter der Referenz.
- Korrektur: beide Brauen um 1,04 mm nach vorn (`symmetric`), Reichweite 16,8 mm. Keine Warnung.
- Umrissfehler im Profil 1,291 → 1,284 mm, Front und Schräg unverändert. Änderung außerhalb der Region 0,074 mm. Lippen- und Lidkontakte bleiben geschützt.
- Urteile:
  - **Referenztreue: REVISE.** Laut Prüfer stand die Braue schon in R3 auf Höhe der Referenz und schießt in R4 leicht über.
  - **Material: APPROVE.** Die Änderung ist sehr klein, der Brauenschatten auf den Lidern ist etwas klarer.
  - **Plausibilität: APPROVE.** Keine Dellen, die Lider sind intakt.
- Widerspruch, offen: Die Umrisszeilen widersprechen dem Treueprüfer. Referenz / R3 / R4 bei y 0,375: 0,174 / 0,178 / 0,176. Bei y 0,40: 0,166 / 0,170 / 0,168. Bei y 0,425: 0,166 / 0,170 / 0,166. R4 schießt also nicht über, sondern nähert sich an.
- Weil nicht alle drei Prüfer zustimmen, ist R4 nicht angenommen. Der Effekt ist mit rund 1 mm ohnehin am Rand der Sichtbarkeit.

## Stand
- **Ausgeliefert: R3 `arbeit/portrait-lip3/portrait.blend`** (sha256 `058948b3…91d3cc7`). Diese Revision haben alle drei Prüfer angenommen.
- Archiviert: R1 `portrait-ears`, R2 `portrait-lip`, R2b `portrait-lip2`, R4 `portrait-brow`.
- Offen:
  - Die Ohrform (Größe, Neigung, Rand) braucht Handarbeit und danach `face-correction`.
  - Kiefer und Bart liegen außerhalb der Vorlage.
  - Der Treue-Widerspruch zur Braue in R4 ist ungeklärt.
  - Die Neigung des Referenzkopfes (Warnung zu 11° Pitch) ist nicht geklärt.

## Runde 5: Nase, auf R3 aufgebaut (ANGENOMMEN)
- Ordner und Datei: `arbeit/portrait-nose` (`nose.json`), sha256 `84244698312ca0b7d4a6dd1b5da437235da84999859f1594fb61f0a41c973873`.
- Gemessen an den passenden Referenzansichten, zeilenweise über den Umriss: Die Nase steht zu steil.
  - Profil: Die Spitze sitzt etwa 3 px von 512 (≈1,5 mm) zu weit vorn und zu hoch, die Unterseite etwa 2 mm zu hoch, der obere Rücken etwa 3 px zu weit hinten.
  - Front: Auch die Nasenlochlinie sitzt etwa 0,01 zu hoch und bestätigt den Befund unabhängig.
  - Die Breite der Nasenflügel wurde nicht korrigiert: Der Referenzkopf ist leicht gedreht, die Front ist dort asymmetrisch.
- Korrektur: drei Profilpunkte auf der Nase selbst, alle `on_midline`, Reichweite 19,2 mm. Der Rücken ging 1,6 mm nach vorn, die Spitze 2,4 mm zurück und nach unten, die Unterseite 2,1 mm nach unten. Keine Warnung.
- Umrissfehler in mm, Front / Profil / Schräg: 1,652 / **0,747** / 0,826, vorher 1,652 / 1,291 / 0,826.
- Änderung außerhalb der Region 0,0015 mm. 0 Punkte wurden gegen Faltung festgehalten.
- Lippen und Lider des linken Auges bleiben geschützt, Rest unter 0,00001 mm.
- Profilumriss, x bei den Zeilen 0,52 / 0,60 / 0,625 / 0,655 / 0,664:

  | Stand | 0,52 | 0,60 | 0,625 | 0,655 | 0,664 |
  |---|---|---|---|---|---|
  | Referenz | 0,137 | 0,082 | 0,078 | 0,090 | 0,105 |
  | R3 | 0,141 | 0,084 | 0,072 | 0,092 | 0,148 |
  | R5 | 0,135 | 0,086 | 0,078 | 0,084 | 0,094 |

- Urteile:
  - **Referenztreue: APPROVE.** Spitze und Unterseite liegen im Profil auf der Referenz. Front und Schrägansicht sind unverändert. Rest: Der Rücken ist etwas gerader als der leicht konkave der Referenz.
  - **Material: APPROVE.** Der Schatten unter der Spitze ist in der Front weicher und geht in die Nasenflügel über. Keine neuen Artefakte. Das Glanzlicht der Spitze und der Schlagschatten auf die Oberlippe sind schwächer als in der Referenz und unverändert.
  - **Plausibilität: APPROVE.** Die Nasenlöcher sind symmetrisch und frei von der Lippe. Die Lippen aus R3 sind unverändert sauber.
- Unsicher: In der Front ist die Wirkung kaum sichtbar, etwa 0,005 tiefer. Bei 0,655–0,664 steht die untere Spitze jetzt etwa 0,006–0,011 vor der Referenz.

## Stand nach Runde 5
- **Ausgeliefert: R5 `arbeit/portrait-nose/portrait.blend`** (sha256 `84244698…41c973873`). Diese Revision haben alle drei Prüfer angenommen. Sie enthält die Oberlippe aus R3.
- Archiviert: R1 `portrait-ears`, R2 `portrait-lip`, R2b `portrait-lip2`, R4 `portrait-brow`. R3 `portrait-lip3` ist die angenommene Vorstufe.
- Offen:
  - Die Ohrform braucht Handarbeit und danach `face-correction`.
  - Kiefer und Bart liegen außerhalb der Vorlage.
  - Der Brauen-Widerspruch aus R4 ist ungeklärt.
  - Die Breite der Nasenflügel in der Front ist wegen der Kopfdrehung unsicher.
  - Die Neigungswarnung von 11° ist nicht geklärt.
