# Laufzeiten und Bezugsquellen

- **Basis:** Python ab 3.11 mit Pillow für Kommandozeile und Bildvergleich. Für Fotoausrichtung und Filmprüfung ergänze NumPy und SciPy. Für den STOI-Sprachtest ist das pystoi-Wheel mit Lizenz enthalten.
- **Blender:** Die Beispielszene ist mit Blender 5.3 geprüft. Lege Blender auf den Suchpfad oder setze `LOKALSTUDIO_BLENDER` auf die Programmdatei. [Blender](https://www.blender.org/download/)
- **Filmschnitt:** FFmpeg mit PNG-, H.264- und AAC-Unterstützung über PATH oder `LOKALSTUDIO_FFMPEG`. [FFmpeg](https://ffmpeg.org/download.html)
- **Web:** Der Viewer bringt three.js und die benötigten Module mit. Für Bildexporte werden Node.js, Playwright Core und Chromium benötigt. Mit `STUDIO_PLAYWRIGHT` und `STUDIO_CHROMIUM` können eigene Installationen angegeben werden. [Webbetrieb](web-erweiterung.md)
- **Spiel-Engines:** Die Zusatzwege nutzen je nach Aufgabe Godot, Unity mit Windows-Build-Support, Unreal mit Movie Render Queue oder Rojo. Beachte die Plattform und Lizenz des jeweiligen Editors. [Enginevergleich](en/enginevergleich.md) · [Godot und Rojo](en/web-engine.md)
- **Bildkritik:** Der optionale KI-Prüfer lädt seine Windows-Laufzeit und Modellgewichte bei der Einrichtung. `LOKALSTUDIO_VISION` wählt den Ablageort. [Einrichtung](en/regie-werkzeuge.md)
