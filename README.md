# Lokalstudio

[English](#english) · [Deutsch](#deutsch)

## English

Lokalstudio is a toolkit for local 3D production. Compare a model with a reference photograph, study a material under two lighting setups, or turn a Blender scene into a film with sound. Use it with any agent that can read local files and run commands, or run it directly with Python.

The installation instructions, quick start, specialist guides and material galleries are available in English and German. Command help and terminal diagnostics are in English. Use the command names, plan keys and material IDs as documented. [Track the English translation](https://github.com/MarkusWoeckener/lokalstudio/labels/translation).

### Get started on Windows

1. Open [Releases](https://github.com/MarkusWoeckener/lokalstudio/releases?q=draft%3Afalse), choose the most recent Nightly and extract `Lokalstudio-Windows.zip`.
2. Open the extracted folder in your agent and paste the [installation prompt](INSTALL-PROMPT.txt), or run `py -3.11 installieren.py` in PowerShell there. The installer verifies the files and prints the skill folder. The arch example requires Python 3.11 or newer, Pillow and Blender. [Installation guide](INSTALL.md)
3. Open your project folder in the agent and ask it to create the example arch and render frame 1 in the background. The [first-render guide](USER-GUIDE.md) gives the full agent request, equivalent PowerShell commands and the expected 320 × 180 PNG.

### Choose a workflow

- **Build a Blender asset from a drawing.** Turn a dimensioned reference sheet into a hollow, two-handled clay jar. The worked example includes the sheet, a prompt, a finished render and measurements from the saved mesh. [Storage jar tutorial](lokalstudio/references/en/storage-jar/tutorial.md)
- **Model and photograph.** Mark corresponding points in both, align the camera, then measure the visible outline in pixels. [Model planning](lokalstudio/references/en/modellplanung.md) · [Photo alignment](lokalstudio/references/en/filmwerkstatt.md)
- **Material comparison.** Keep the camera and lighting fixed while you vary the surface. [Material studio](lokalstudio/references/en/materialstudio.md)
- **Image sequence and sound.** Set the frame rate, shots and audio tracks in an edit plan, then export an MP4 with FFmpeg. [Film production](lokalstudio/references/en/produktion.md)
- **Interactive model.** Explore a GLB with the keyboard-accessible camera controls in the included web viewer. [Web 3D](lokalstudio/references/en/web-engine.md)

For more tasks, examples and optional dependencies, see the [tool guide](TOOLS.md) and [runtime requirements](lokalstudio/references/en/laufzeiten.md).

### For AI agents

The entry point is `lokalstudio/SKILL.md`. For automatic discovery, install into your agent’s skill directory using `installieren.py --ziel <directory>/lokalstudio`. If your agent loads instructions by path, point it to the installed `SKILL.md`. Start in the user's project folder. Use the [skill index](lokalstudio/SKILL.md) to select the guide for the requested task. Commands in those guides start in the skill folder. Pass explicit project paths and write results to a new project subfolder. Verify the requested output, for example by reading the PNG or comparing the measured dimensions with the target. Get the desktop user's consent before opening interactive windows or running input tests.

### Development and releases

The installable skill lives in `lokalstudio/`. At 03:17 Europe/Berlin each night, the workflow compares `main` with the last published Nightly. A new commit produces one dated prerelease with a ZIP and changelog. An unchanged commit skips the build. Each build identifies its source commit and includes SHA-256 checksums for the skill files. To build from the repository root, run `python tools/paket.py --ausgabe dist/Lokalstudio-Windows.zip`. The builder packages Git-tracked files. Extract the ZIP before running its installer.

Write user-facing release notes in English. Add a `Changelog-en: …` trailer to a commit for a descriptive entry. Without one, the builder summarizes added, updated and removed files in English. The release page and ZIP use the same changelog.

Original code and documentation are covered by the [MIT license](lokalstudio/LICENSE.txt). Bundled third-party components retain their own license notices.

## Deutsch

Lokalstudio ist ein Werkzeugkasten für lokale 3D-Produktion. Du kannst ein Modell mit einem Referenzfoto vergleichen, eine Oberfläche unter zwei Beleuchtungen beurteilen oder aus einer Blender-Szene einen Film mit Ton erstellen. Nutze den Skill mit einem Agenten, der lokale Dateien lesen und Befehle ausführen kann, oder direkt mit Python.

Installationsanleitung, Schnelleinstieg, Fachanleitungen und Materialgalerien sind auf Deutsch und Englisch verfügbar. Kommandohilfe und Terminalmeldungen erscheinen auf Englisch. Befehlsnamen, Planschlüssel und Material-IDs gelten wie dokumentiert. [Stand der englischen Übersetzung](https://github.com/MarkusWoeckener/lokalstudio/labels/translation).

### Einstieg unter Windows

1. Öffne die [Releases](https://github.com/MarkusWoeckener/lokalstudio/releases?q=draft%3Afalse), wähle den jüngsten Nightly und entpacke `Lokalstudio-Windows.zip`.
2. Führe im entpackten Ordner `py -3.11 installieren.py` aus. Der Installer prüft die Dateien und gibt den Skillordner aus. Verwende Python ab 3.11 mit Pillow. Für das folgende Beispiel brauchst du auch Blender. Alternativ kannst du den entpackten Ordner mit deinem Agenten öffnen und den [Installationsprompt](INSTALLATIONSPROMPT.txt) verwenden. [Installationsanleitung](INSTALLATION.md)
3. Öffne deinen Projektordner in deinem Agenten und gib den Auftrag: „Nutze den Skill Lokalstudio. Erzeuge die Bogen-Beispielszene und rendere das erste Bild im Hintergrund. Nenne mir den Pfad zum PNG.“ Die [Bedienungsanleitung](ANLEITUNG.md) zeigt die entsprechenden Konsolenbefehle.

### Vom Ausgangsmaterial zum Werkzeug

- **Modell und Foto.** Markiere übereinstimmende Punkte, richte die Kamera aus und miss dann die sichtbare Kontur in Pixeln. [Modellplanung](lokalstudio/references/modellplanung.md) · [Fotoausrichtung](lokalstudio/references/filmwerkstatt.md)
- **Materialvergleich.** Behalte Kamera und Beleuchtung bei, während du die Oberfläche wechselst. [Materialstudio](lokalstudio/references/materialstudio.md)
- **Bildfolge und Ton.** Lege Bildrate, Einstellungen und Tonspuren in einem Schnittplan fest. FFmpeg erzeugt daraus die MP4-Datei. [Filmproduktion](lokalstudio/references/produktion.md)
- **Interaktives Modell.** Erkunde ein GLB im mitgelieferten Web-Viewer. Die Kamera lässt sich per Tastatur bedienen. [Web-3D](lokalstudio/references/web-engine.md)

Weitere Aufgaben, Beispielaufträge und optionale Abhängigkeiten findest du in der [Werkzeugübersicht](WERKZEUGE.md) und den [Laufzeithinweisen](lokalstudio/references/laufzeiten.md).

### Für KI-Agenten

Der Einstieg ist `lokalstudio/SKILL.md`. Für automatische Erkennung installiere den Skill mit `installieren.py --ziel <Ordner>/lokalstudio` im Skillverzeichnis deines Agenten. Liest dein Agent Anleitungen über einen Pfad, gib ihm die installierte `SKILL.md` an. Beginne im Projektordner des Auftrags. Wähle im [Skillverzeichnis](lokalstudio/SKILL.md) die passende Fachanleitung. Ihre Beispielbefehle starten im Skillordner. Übergib eindeutige Projektpfade und schreibe Ergebnisse in einen neuen Projektunterordner. Prüfe die angeforderte Ausgabe, etwa durch Lesen des PNG oder Abgleich der gemessenen Abmessungen mit den Sollmaßen. Hole vor interaktiven Fenstern oder Eingabetests die Zustimmung der Person am Rechner ein.

### Entwicklung und Releases

Der installierbare Skill liegt in `lokalstudio/`. Jede Nacht um 03:17 Uhr (Europe/Berlin) vergleicht der Workflow `main` mit dem letzten veröffentlichten Nightly. Bei einem neuen Commit entsteht ein datierter Vorabrelease mit ZIP und Changelog. Bei gleichem Stand entfällt der Build. Jeder Build nennt seinen Quellcommit und enthält SHA-256-Prüfsummen der Skilldateien. Für einen lokalen Paketbau führe ab Repositorywurzel `python tools/paket.py --ausgabe dist/Lokalstudio-Windows.zip` aus. Der Paketbau übernimmt die von Git erfassten Dateien. Entpacke die ZIP vor dem Start des Installers.

Verfasse Einträge für das Changelog auf Englisch. Mit einer abschließenden Commit-Zeile `Changelog-en: …` kannst du die Änderung für Anwender beschreiben. Ohne diese Zeile fasst der Paketbau hinzugefügte, geänderte und entfernte Dateien auf Englisch zusammen. Release-Seite und ZIP verwenden dasselbe Changelog.

Für den eigenen Code und die Dokumentation gilt die [MIT-Lizenz](lokalstudio/LICENSE.txt). Mitgelieferte Fremdkomponenten behalten ihre jeweiligen Lizenzhinweise.
