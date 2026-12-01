# Lokalstudio

[English](#english) · [Deutsch](#deutsch)

## English

Lokalstudio is a toolkit for local 3D production. Compare a model with a reference photograph, study a material under two lighting setups, or turn a Blender scene into a film with sound. Use it as a Codex skill or run the tools directly with Python.

This README is available in English and German. The detailed guides and parts of the tools are still in German. [Track the English translation](https://github.com/MarkusWoeckener/lokalstudio/labels/translation).

### Get started on Windows

1. Open [Releases](https://github.com/MarkusWoeckener/lokalstudio/releases), choose the most recent Nightly and extract `Lokalstudio-Windows.zip`.
2. From the extracted folder, run `py -3.11 installieren.py`. The installer verifies the files and prints the skill folder. Use Python 3.11 or later with Pillow. The example below also needs Blender. Alternatively, open the extracted folder in Codex and use the [installation prompt](INSTALLATIONSPROMPT.txt). [Installation guide](INSTALLATION.md)
3. Open your project folder in a new Codex chat and ask: “Use $lokalstudio to create the example arch scene and render the first frame in the background. Give me the path to the PNG.” The [user guide](ANLEITUNG.md) shows the equivalent terminal commands.

### Choose a workflow

- **Model and photograph.** Mark corresponding points in both, align the camera, then measure the visible outline in pixels. [Model planning](lokalstudio/references/modellplanung.md) · [Photo alignment](lokalstudio/references/filmwerkstatt.md)
- **Material comparison.** Keep the camera and lighting fixed while you vary the surface. [Material studio](lokalstudio/references/materialstudio.md)
- **Image sequence and sound.** Set the frame rate, shots and audio tracks in an edit plan, then export an MP4 with FFmpeg. [Film production](lokalstudio/references/produktion.md)
- **Interactive model.** Explore a GLB with the keyboard-accessible camera controls in the included web viewer. [Web 3D](lokalstudio/references/web-engine.md)

For more tasks, examples and optional dependencies, see the [tool guide](WERKZEUGE.md) and [runtime requirements](lokalstudio/references/laufzeiten.md).

### For AI agents

Start in the user's project folder. Use the [skill index](lokalstudio/SKILL.md) to select the guide for the requested task. Commands in those guides start in the skill folder. Pass explicit project paths and write results to a new project subfolder. Verify the requested output, for example by reading the PNG or comparing the measured dimensions with the target. Get the desktop user's consent before opening interactive windows or running input tests.

### Development and releases

The installable skill lives in `lokalstudio/`. Changes to `main` trigger a Nightly prerelease with a ZIP and a changelog. Each build identifies its source commit and includes SHA-256 checksums for the skill files. To build from the repository root, run `python tools/paket.py --ausgabe dist/Lokalstudio-Windows.zip`. The builder packages Git-tracked files. Extract the ZIP before running its installer.

Original code and documentation are covered by the [MIT license](lokalstudio/LICENSE.txt). Bundled third-party components retain their own license notices.

## Deutsch

Lokalstudio ist ein Werkzeugkasten für lokale 3D-Produktion. Du kannst ein Modell mit einem Referenzfoto vergleichen, eine Oberfläche unter zwei Beleuchtungen beurteilen oder aus einer Blender-Szene einen Film mit Ton erstellen. Nutze den Codex-Skill oder führe die Werkzeuge direkt mit Python aus.

Diese README ist auf Deutsch und Englisch verfügbar. Die Übersetzung der Fachanleitungen und Werkzeuge läuft. [Stand der englischen Übersetzung](https://github.com/MarkusWoeckener/lokalstudio/labels/translation).

### Einstieg unter Windows

1. Öffne die [Releases](https://github.com/MarkusWoeckener/lokalstudio/releases), wähle den jüngsten Nightly und entpacke `Lokalstudio-Windows.zip`.
2. Führe im entpackten Ordner `py -3.11 installieren.py` aus. Der Installer prüft die Dateien und gibt den Skillordner aus. Verwende Python ab 3.11 mit Pillow. Für das folgende Beispiel brauchst du auch Blender. Alternativ kannst du den entpackten Ordner in Codex öffnen und den [Installationsprompt](INSTALLATIONSPROMPT.txt) verwenden. [Installationsanleitung](INSTALLATION.md)
3. Öffne deinen Projektordner in einem neuen Codex-Chat und gib den Auftrag: „Nutze $lokalstudio. Erzeuge die Bogen-Beispielszene und rendere das erste Bild im Hintergrund. Nenne mir den Pfad zum PNG.“ Die [Bedienungsanleitung](ANLEITUNG.md) zeigt die entsprechenden Konsolenbefehle.

### Vom Ausgangsmaterial zum Werkzeug

- **Modell und Foto.** Markiere übereinstimmende Punkte, richte die Kamera aus und miss dann die sichtbare Kontur in Pixeln. [Modellplanung](lokalstudio/references/modellplanung.md) · [Fotoausrichtung](lokalstudio/references/filmwerkstatt.md)
- **Materialvergleich.** Behalte Kamera und Beleuchtung bei, während du die Oberfläche wechselst. [Materialstudio](lokalstudio/references/materialstudio.md)
- **Bildfolge und Ton.** Lege Bildrate, Einstellungen und Tonspuren in einem Schnittplan fest. FFmpeg erzeugt daraus die MP4-Datei. [Filmproduktion](lokalstudio/references/produktion.md)
- **Interaktives Modell.** Erkunde ein GLB im mitgelieferten Web-Viewer. Die Kamera lässt sich per Tastatur bedienen. [Web-3D](lokalstudio/references/web-engine.md)

Weitere Aufgaben, Beispielaufträge und optionale Abhängigkeiten findest du in der [Werkzeugübersicht](WERKZEUGE.md) und den [Laufzeithinweisen](lokalstudio/references/laufzeiten.md).

### Für KI-Agenten

Beginne im Projektordner des Auftrags. Wähle im [Skillverzeichnis](lokalstudio/SKILL.md) die passende Fachanleitung. Ihre Beispielbefehle starten im Skillordner. Übergib eindeutige Projektpfade und schreibe Ergebnisse in einen neuen Projektunterordner. Prüfe die angeforderte Ausgabe, etwa durch Lesen des PNG oder Abgleich der gemessenen Abmessungen mit den Sollmaßen. Hole vor interaktiven Fenstern oder Eingabetests die Zustimmung der Person am Rechner ein.

### Entwicklung und Releases

Der installierbare Skill liegt in `lokalstudio/`. Änderungen an `main` erzeugen einen Nightly-Vorabrelease mit ZIP und Changelog. Jeder Build nennt seinen Quellcommit und enthält SHA-256-Prüfsummen der Skilldateien. Für einen lokalen Paketbau führe ab Repositorywurzel `python tools/paket.py --ausgabe dist/Lokalstudio-Windows.zip` aus. Der Paketbau übernimmt die von Git erfassten Dateien. Entpacke die ZIP vor dem Start des Installers.

Für den eigenen Code und die Dokumentation gilt die [MIT-Lizenz](lokalstudio/LICENSE.txt). Mitgelieferte Fremdkomponenten behalten ihre jeweiligen Lizenzhinweise.
