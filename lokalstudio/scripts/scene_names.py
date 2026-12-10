"""English names of generated Blender datablocks and the German spellings older scenes still contain."""
import fnmatch
import re

LEGACY = {
    # Objects, cameras and lights
    "Arch move": ("Bogenfahrt",), "Back wall": ("Rückwand",), "Bearing axis": ("Lagerachse",),
    "Body": ("Körper",), "Bounded haze": ("Begrenzter Dunst",), "Cliff": ("Klippe",),
    "Coast view": ("Küstenansicht",), "Conifer crown": ("Nadelkrone",), "Counter bearing": ("Gegenlager",),
    "Distant atmosphere": ("Ferne Atmosphäre",), "Door lintel": ("Türsturz",), "Door post": ("Türpfosten",),
    "Draft camera": ("Entwurfskamera",), "Draft optics": ("Entwurfsoptik",), "Fabric swatch": ("Stoffmuster",),
    "Figure": ("Figur",), "Figure body": ("Figur Körper",), "Figure head": ("Figur Kopf",),
    "Fill": ("Füllung",), "Fill light": ("Aufhellung",), "Film camera": ("Filmkamera",),
    "Fit collision body": ("Passform-Kollisionskörper",), "Fracture shell": ("Bruchschale",),
    "Front sample": ("Vordere Probe",), "Gallery": ("Galerie",), "Garment band": ("Kleidungsband",),
    "Gas domain": ("Gasdomäne",), "Gear": ("Zahnrad",), "Gimbal ring": ("Kardanring",),
    "Grass field": ("Grasfeld",), "Grazing light": ("Streiflicht",), "Ground": ("Boden",),
    "Ground fog · 3.2 units high": ("Bodennebel · 3,2 Einheiten hoch",), "Hand grip": ("Handgriff",),
    "Background": ("Hintergrund",), "Housing left": ("Gehäuse links",), "Housing right": ("Gehäuse rechts",),
    "Inspection camera": ("Prüfkamera",), "Key": ("Führung",), "Key light": ("Hauptlicht",),
    "Label": ("Kennzeichnung",), "Lid": ("Klappe",), "Light strip": ("Leuchtstreifen",),
    "Lightning": ("Blitz",), "Line behind glass": ("Linie hinter Glas",), "Measuring pole": ("Messlatte",),
    "Measuring rod": ("Messstab",), "Open sea": ("Offene See",), "Palm": ("Handfläche",), "Panel": ("Paneel",),
    "Photo camera": ("Fotokamera",), "Pillar": ("Pfeiler",), "Pivot": ("Drehpunkt",),
    "Pleated skirt": ("Faltenrock",), "Reactor core": ("Reaktorkern",), "Rear sample": ("Hintere Probe",),
    "Rim light": ("Konturlicht", "Kontur"), "Sample": ("Probe",), "Rod grip": ("Stabgriff",), "Scale reference stone": ("Größenreferenz Stein",),
    "Service platform": ("Serviceplattform",), "Shelf": ("Ablage",), "Shell segment": ("Schalensegment",),
    "Skylight": ("Himmelslicht",), "Spool": ("Spule",), "Spray crests": ("Gischtkämme",),
    "Table leg": ("Tischbein",), "Test chart": ("Prüftafel",), "Test field": ("Prüffeld",),
    "Test line": ("Prüflinie",), "Trunk": ("Stamm",), "Underskirt": ("Unterrock",),
    "Water surface": ("Wasserfläche",), "Wedge": ("Keil",), "Window mullion": ("Fenstersprosse",),
    "Window projection": ("Fensterprojektion",), "Worktop": ("Arbeitsplatte",), "Wrist": ("Handgelenk",),
    # Collections, view layers and worlds
    "Coarse": ("Grob",), "Fine": ("Fein",), "Lokalstudio · Coast": ("Lokalstudio · Küste",),
    "Lokalstudio motion measurement": ("Lokalstudio Bewegungsmessung",), "Test sample": ("Prüfmuster",),
    "Coast · daytime sky": ("Küste · Tageshimmel",), "Draft environment": ("Entwurfsumgebung",),
    "Inspection light": ("Prüflicht",), "Mask background": ("Maskenhintergrund",), "Sky": ("Himmel",),
    "Studio room": ("Studioraum",),
    # Modifiers
    "Edge bevel": ("Kanten", "Kantenfase"), "Edge radius": ("Kantenradius",),
    "Material thickness": ("Materialstärke",), "Reduction": ("Reduktion",),
    "Weighted normals": ("Flächennormalen", "Gewichtete Flächennormalen"),
}
_GROUPS = {spelling: (english, *old) for english, old in LEGACY.items() for spelling in (english, *old)}
# Words inside generated names, such as "Pillar 1 course 2" or the suffix of a fitted copy "Torso · fit".
PARTS = {" course ": " Lage ", " · fit": " · Passform", " · fitted": " · angepasst", " · mounted": " · montiert"}


def _parts(name, english):
    for new, old in PARTS.items():
        source, target = (old, new) if english else (new, old)
        name = re.sub(re.escape(source) + r"(?![A-Za-zäöüß])", target, name)
    return name


def spellings(name):
    """Return name, then its other known spellings. A numbered or .001 suffix and glob characters stay."""
    stem = max((s for s in _GROUPS if name == s or name.startswith(s) and name[len(s)] in " ._*?[-"),
               key=len, default=None)
    forms = [name] if stem is None else [name, *(s + name[len(stem):] for s in _GROUPS[stem] if s != stem)]
    result = []
    for f in forms:
        for v in (f, _parts(f, True), _parts(f, False)):
            if v not in result:
                result.append(v)
    return result


def resolve(items, name):
    """Return the spelling of name that items contains, or name itself."""
    return next((s for s in spellings(name) if s in items), name)


def find(items, name):
    """Return the datablock called name, or the one with its legacy German or new English name."""
    name = resolve(items, name)
    return items[name] if name in items else None


def matches(name, pattern):
    """Match an object name against a glob pattern in any of the pattern's spellings."""
    return any(fnmatch.fnmatchcase(name, p) for p in spellings(pattern))
