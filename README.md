# Lokalstudio

Die englische Version ist in Arbeit. An English version is in progress. [Translation progress](https://github.com/MarkusWoeckener/lokalstudio/labels/translation)

Lokalstudio ist ein Werkzeugkasten für lokale 3D-Produktion. Du kannst ein Modell mit einem Fundfoto vergleichen, dieselbe Oberfläche unter zwei Beleuchtungen beurteilen oder aus einer Blender-Szene einen Film mit Ton erstellen. Du arbeitest über Codex oder direkt mit Python im Terminal.

## Einstieg

1. Lade **Lokalstudio-Windows.zip** aus dem jüngsten [Nightly-Release](https://github.com/MarkusWoeckener/lokalstudio/releases) herunter und entpacke sie.
2. Folge der [Installationsanleitung](INSTALLATION.md) oder öffne den entpackten Ordner in Codex und verwende den [Installationsprompt](INSTALLATIONSPROMPT.txt).
3. Öffne deinen Projektordner. Ein erster Auftrag wäre: „Nutze $lokalstudio. Erzeuge die Bogen-Beispielszene und rendere das erste Bild im Hintergrund. Nenne mir den Pfad zum PNG.“ Die [Bedienungsanleitung](ANLEITUNG.md) enthält denselben Ablauf für die Konsole.

## Vom Ausgangsmaterial zum Werkzeug

- **Modell und Foto** — Zum räumlichen Ausrichten der Kamera brauchst du Punkte, die in beiden erkennbar sind. Dann kannst du die sichtbare Kontur in Pixeln vergleichen. [Modellplanung](lokalstudio/references/modellplanung.md) · [Fotokamera](lokalstudio/references/filmwerkstatt.md)
- **Modell und Materialvarianten** — Halte Kamera und Licht fest, wenn du zwei Oberflächen vergleichst. [Materialstudio](lokalstudio/references/materialstudio.md)
- **Bildfolge und Ton** — Ein Schnittplan legt Bildrate, Einstellungen und Tonspuren für die MP4-Ausgabe fest. [Filmproduktion](lokalstudio/references/produktion.md)
- **Ein GLB zum Erkunden** — Der enthaltene Web-Viewer zeigt das Modell mit bedienbarer Kamera. [Web-3D](lokalstudio/references/web-engine.md)

Die [Werkzeugübersicht](WERKZEUGE.md) führt weitere Aufgaben und Beispielaufträge auf. Die Basis benötigt Python ab 3.11 und Pillow. Blender, FFmpeg und Spiel-Engines kommen je nach Aufgabe hinzu. Der Windows-Installer und die plattformabhängigen Zusatzwerkzeuge sind in den [Laufzeithinweisen](lokalstudio/references/laufzeiten.md) beschrieben.

## Für KI-Agenten

Beginne im Projektordner des Auftrags. Lies [SKILL.md](lokalstudio/SKILL.md), wähle dort den Arbeitsbereich und öffne die verlinkte Fachanleitung. Die Beispielbefehle dort beginnen im Skillordner. Übergib die Projektdateien mit eindeutigen Pfaden und lege Ergebnisse in einem neuen Projektunterordner ab. Prüfe das angeforderte Ergebnis, etwa durch Öffnen des PNG oder Abgleich der Sollmaße. Interaktive Fenster und Eingabetests brauchen die Zustimmung der Person am Rechner.

## Entwicklung und Nightlies

Der Ordner `lokalstudio/` ist die Quelle des installierten Skills. Änderungen an `main` lösen einen GitHub-Actions-Lauf aus. Jeder veröffentlichte Nightly ist ein eigener Vorab-Release mit Commit-Zuordnung, ZIP und Änderungsübersicht seit dem vorherigen Nightly. Die ZIP enthält den Changelog und SHA-256-Prüfsummen der Skilldateien.

Zum lokalen Paketbau ab Repositorywurzel:

```sh
python tools/paket.py --ausgabe dist/Lokalstudio-Windows.zip
```

Der Paketbau verwendet von Git erfasste Dateien. Für den Installer das gebaute ZIP entpacken. Die [Lizenz](lokalstudio/LICENSE.txt) gilt für die eigenen Inhalte. Fremdkomponenten behalten ihre mitgelieferten Lizenzhinweise.
