# Lokalstudio installieren

[English](INSTALL.md)

## Mit einem Agenten

Entpacke die ZIP über „Alle extrahieren“. Öffne den entpackten Ordner mit der Datei `installieren.py` als Arbeitsordner in deinem Agenten. Kopiere den Text aus [INSTALLATIONSPROMPT.txt](INSTALLATIONSPROMPT.txt) in den Chat.

## Von Hand unter Windows

1. Entpacke das gesamte ZIP. Für den entpackten Inhalt und die installierte Kopie zusammen sind rund 1,4 GB zusätzlich zur ZIP nötig.
2. Öffne im Ordner mit `installieren.py` ein Terminal. Prüfe mit `py -3.11 --version`, ob Python 3.11 verfügbar ist. Falls Python fehlt, installiere Python 3.11 für dein Benutzerkonto einschließlich Windows-Launcher. Ein vorhandener neuerer Interpreter funktioniert für den Installer ebenfalls. Ersetze dann in den Befehlen `py -3.11` durch deinen Python-Aufruf. [Python für Windows](https://www.python.org/downloads/windows/)
3. Führe `py -3.11 installieren.py` aus. Das Programm prüft alle installierten Paketdateien anhand ihrer SHA-256-Prüfsummen und gibt den vollständigen Skillpfad aus. Das Standardziel ist `%USERPROFILE%\.agents\skills\lokalstudio`. Für einen Agenten mit anderem Skillverzeichnis oder für eine bestehende Installation gib den vollständigen Zielordner über `--ziel` an, etwa `py -3.11 installieren.py --ziel "arbeit\lokalstudio"`.
4. Prüfe mit `py -3.11 -c "from PIL import Image"`, ob Pillow vorhanden ist. Erfolgreich ist der Aufruf, wenn er ohne Fehlermeldung endet. Falls das Modul fehlt, installiere es für denselben Interpreter mit `py -3.11 -m pip install Pillow`. In einer virtuellen Umgebung verwende für Installation und Aufrufe deren `python.exe`.
5. Wechsle in den ausgegebenen Skillordner. Führe `py -3.11 scripts/studio.py --help` aus. Die Hilfe listet unter anderem `example`, `render` und `compare`. Öffne deinen Projektordner im Agenten und fordere den Skill Lokalstudio an. Falls der Agent Skills nicht automatisch erkennt, gib ihm den Pfad zur installierten `SKILL.md`. Der Agent braucht Lesezugriff und für die Ausführung Zugriff auf die lokale Konsole.

## Vorhandene Installation

Ein erneuter Aufruf prüft die vorhandenen Paketdateien. Fehlt eine Datei oder weicht ihr Inhalt ab, nennt der Installer die erste betroffene Datei und beendet sich vor dem Kopieren. Für einen Versionswechsel verschiebe den bisherigen Skillordner zunächst als Sicherung aus dem Skillverzeichnis und starte den Installer erneut. Eigene Änderungen lassen sich anschließend mit der Sicherung vergleichen.

## Programme je nach Aufgabe

- **Modell und Einzelbild:** Installiere Blender. Die zentrale CLI findet Blender auf dem Suchpfad und an mehreren üblichen Windows-Pfaden. Für einen anderen Installationsort setze in PowerShell beispielsweise `$env:LOKALSTUDIO_BLENDER` auf deine tatsächliche Programmdatei. Diese Einstellung gilt für das aktuelle Terminal. [Blender](https://www.blender.org/download/)
- **Schnitt und Ton:** Richte FFmpeg mit H.264- und AAC-Unterstützung ein. Halte `ffmpeg.exe` auf dem Suchpfad oder setze `LOKALSTUDIO_FFMPEG` entsprechend auf die Programmdatei. [FFmpeg](https://ffmpeg.org/download.html)
- **Fotoausrichtung, Messung und Filmprüfung:** Für die entsprechenden Werkzeuge zusätzlich `py -3.11 -m pip install numpy scipy` ausführen.
- **Web, Spiel-Engines und weitere Spezialwerkzeuge:** Die Fachanleitungen nennen die nötigen Programme, lokalen Pfade und mitgelieferten Bibliotheken. Auf einem anderen PC müssen einzelne Spezialabläufe an die örtliche Installation angepasst werden. [Laufzeiten und Bezugsquellen](lokalstudio/references/laufzeiten.md)

Das Kopieren und Prüfen des Skills funktioniert offline. Für fehlende Programme und Python-Pakete brauchst du eine Downloadmöglichkeit oder bereits übertragene Installationsdateien.
