"""The bundled material library: English identifiers, legacy German aliases and file locations."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
CATALOG = WEB / "materials.json"
MAPS = WEB / "material-maps"
ASSETS = ROOT / "templates" / "materials"


def catalog():
    return json.loads(CATALOG.read_text("utf8"))


def canonical(name, palette=None):
    """Return the English identifier for name, which may be a legacy German identifier."""
    palette = palette or catalog()
    if name in palette:
        return name
    for key, spec in palette.items():
        if name in spec.get("aliases", ()):
            return key
    raise ValueError("Unknown material: " + str(name))
