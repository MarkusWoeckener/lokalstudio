"""Run a Lokalstudio workflow by its English tool name."""
import argparse
import runpy
import sys

TOOLS = {
    "audio-workshop": "audio_workshop",
    "cgi-review": "cgipruefung",
    "engine-measure": "engine_messung",
    "film-check": "filmpruefung",
    "film-delivery": "filmabgabe",
    "film-transfer": "filmtransport",
    "film-workshop": "atelier",
    "fit": "passform",
    "image-design": "bildentwurf",
    "image-direction": "bildregie",
    "image-review": "image_review",
    "material-atlas": "materialatlas",
    "material-families": "materialfamilien",
    "model-builder": "modellbau",
    "model-plan": "modellplan",
    "photo-camera": "fotokamera",
    "photo-contour": "photo_contour",
    "photo-mask": "fotomaske",
    "production": "produktion",
    "reference-distance": "referenzabstand",
    "render-estimate": "renderprognose",
    "render-job": "renderauftrag",
    "review-rounds": "kritikfolge",
    "scene-cache": "szenencache",
    "scene-test": "szenentest",
    "scene-tools": "szenenwerkzeug",
    "shape-study": "formstudie",
    "vision-setup": "bildpruefer_setup",
    "volume-map": "volumenkarte",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tool", choices=TOOLS)
    tool = parser.parse_args(sys.argv[1:2]).tool
    sys.argv = ["run_tool.py " + tool, *sys.argv[2:]]
    runpy.run_module(TOOLS[tool], run_name="__main__")


if __name__ == "__main__":
    main()
