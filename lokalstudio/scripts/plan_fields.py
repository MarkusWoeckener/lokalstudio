"""Read English and legacy plan fields without discarding conflicting settings."""


def rename_fields(data, names):
    result = dict(data)
    for old, new in names.items():
        if old in result and old != new:
            value = result.pop(old)
            if new in result and result[new] != value:
                raise ValueError(f"Conflicting values for {old} and {new}.")
            result[new] = value
    return result


# Field aliases apply only at declared paths. A star traverses user-named entries.
SCHEMAS = {
    "film": {
        "": {
            "titel": "title", "gestaltung": "design", "einstellungen": "shots", "dauer_s": "duration_s",
        },
        "gestaltung": {
            "ziel": "goal", "referenz": "reference", "material_und_licht": "materials_and_lighting",
            "prueffrage": "review_question",
        },
        "einstellungen": {
            "kamera": "camera", "motiv": "subject", "brennweite_mm": "focal_length_mm",
            "bewegung": "movement", "anschluss": "continuity", "dauer_s": "duration_s",
            "quellstart": "source_start",
        },
    },
    "goals": {
        "": {
            "ziele": "goals",
        },
        "ziele": {
            "frage": "question", "gewicht": "weight", "merkmal": "metric",
        },
    },
    "lighting": {
        "": {
            "skala": "scale", "varianten": "variants", "halbieren": "bisect", "tiefe": "depth",
        },
        "varianten": {
            "aus": "disable", "brechung": "refraction", "volumen_bis_m": "volume_end_m",
        },
    },
    "cache": {
        "": {
            "grob": "coarse_ratio", "objekte": "objects", "quelle_aus": "hide_sources",
            "einstellungen": "settings", "positionen": "positions",
        },
    },
    "world": {
        "": {
            "wellenlaenge_m": "wavelength_m", "stationsradius_m": "station_radius_m",
            "massstab": "scale_marker",
        },
    },
    "look": {
        "": {
            "motiv": "subject", "basis": "base", "licht": "light", "fuellung": "fill",
            "lichtort": "light_position", "fahrt": "camera_move", "brennweite_mm": "focal_length_mm",
        },
    },
    "mechanism": {
        "": {
            "schale": "shell", "getriebe": "gear_train",
        },
        "schale": {
            "wand_m": "wall_m", "oeffnung_grad": "opening_degrees", "konturfehler_m": "contour_error_m",
            "segmente": "segments", "ringe": "rings",
        },
        "getriebe": {
            "zaehne": "teeth", "modul_m": "module_m", "breite_m": "width_m",
            "bohrung_radius_m": "bore_radius_m",
        },
    },
    "motion": {
        "": {
            "von": "start", "bis": "end", "schnitte": "cuts", "objekte": "objects", "regeln": "rules",
        },
        "regeln.*": {
            "im_bild": "in_frame", "min_weg_m": "min_travel_m",
            "min_drehung_grad": "min_rotation_degrees", "max_schritt_m": "max_step_m",
            "max_drehung_grad": "max_rotation_degrees", "max_bildschritt_px": "max_image_step_px",
        },
    },
    "model_plan": {
        "": {
            "ziel": "goal", "quellen": "sources", "schritte": "steps", "szene": "scene",
            "szene_sha256": "scene_sha256", "masspruefung_bestanden": "dimensions_passed",
            "cm_je_blendereinheit": "cm_per_blender_unit",
        },
        "quellen.*": {
            "datei": "file", "fundstelle": "location",
        },
        "schritte": {
            "arbeit": "work", "nach": "after", "quellen": "sources", "annahme": "assumption",
            "sichtfrage": "visual_question", "masse": "measurements", "befunde": "findings",
        },
        "schritte.masse": {
            "soll_cm": "target_cm", "toleranz_cm": "tolerance_cm", "objekte": "objects",
            "massquelle": "measurement_source", "ist_cm": "measured_cm", "abweichung_cm": "error_cm",
            "bestanden": "passed",
            "richtung": "direction", "belege_cm": "source_values_cm", "quellenvorrang": "source_priority",
        },
        "schritte.befunde.*": {
            "aussagen": "observations", "quellenvorrang": "source_priority",
            "massgebliche_quelle": "governing_source", "arbeitsvorgabe": "requirement",
        },
    },
    "build_record": {
        "": {"eingaben": "inputs", "zwischenansichten": "intermediate_views"},
        "eingaben": {"szene": "scene"},
        "eingaben.*": {"datei": "file"},
    },
    "rueckimport": {"": {"objekte": "objects", "toleranz": "tolerance"}},
    "querschnitte": {
        "": {
            "teile": "parts", "fase": "bevel", "topologie": "topology", "atlasgroesse": "atlas_size",
            "texeldichte": "texel_density",
        },
        "teile": {
            "ringe": "rings", "kontur": "contour",
        },
        "teile.ringe": {
            "kontur": "contour", "faktor": "scale", "versatz": "offset",
        },
        "topologie": {
            "mass_m": "dimension_m", "oberflaeche_m": "surface_m",
        },
    },
    "profilkante": {
        "": {
            "kontur_mm": "outline_mm", "hoehe_mm": "height_mm", "absatzhoehe_mm": "ledge_height_mm",
            "absatzbreite_mm": "ledge_width_mm", "stuetzabstand_mm": "support_spacing_mm",
            "kantenfalte": "edge_crease", "toleranz_mm": "tolerance_mm",
        },
    },
    "profilpfad": {
        "": {
            "pfad_mm": "path_mm", "profil_mm": "profile_mm", "zier": "trim",
            "toleranz_mm": "tolerance_mm",
        },
        "zier": {
            "anzahl": "count", "bereich": "range", "objekt": "object", "dicke_mm": "thickness_mm",
        },
    },
    "griff": {
        "": {
            "handanker": "hand_anchor", "objekte": "objects", "ursprung": "origin", "vorne": "forward",
            "oben": "up", "versatz": "offset", "ankervorne": "anchor_forward", "ankeroben": "anchor_up",
        },
    },
    "falten": {
        "": {
            "objekt": "object", "gruppe": "group", "verlauf": "travel_direction",
            "hub": "displacement_direction", "wellenlaenge_m": "wavelength_m",
            "phase_grad": "phase_degrees", "ursprung": "origin", "pruefframes": "test_frames",
            "atlasgroesse": "atlas_size", "texeldichte": "texel_density", "vorderseite": "front_side",
        },
    },
    "camera": {
        "": {"orthografisch_px": "orthographic_px", "brennweite_px": "focal_length_px", "bildgroesse": "image_size"},
    },
    "fit": {
        "": {
            "modus": "mode", "objekte": "objects", "kameras": "cameras", "marken": "landmarks",
            "min_winkel_grad": "min_angle_degrees", "max_ansicht_px": "max_view_px",
            "kleidung": "garment", "koerper": "body", "abstand": "clearance",
            "nachbarschaft": "neighborhood", "passpunkte": "alignment_points",
        },
        "marken": {
            "objekt": "object", "rolle": "role", "bildanker": "image_anchor",
            "max_ansicht_px": "max_view_px", "xyz_suche": "search_xyz",
            "suchtoleranz": "search_tolerance",
        },
        "marken.bildanker": {
            "kamera": "camera", "max_abstand_px": "max_distance_px",
        },
        "kleidung": {
            "datei": "file", "objekt": "object",
        },
        "passpunkte": {
            "stoff": "cloth", "koerper": "body", "versatz": "offset",
        },
        "passpunkte.stoff": {
            "xyz_suche": "search_xyz", "suchtoleranz": "search_tolerance",
        },
        "passpunkte.koerper": {
            "xyz_suche": "search_xyz", "suchtoleranz": "search_tolerance",
        },
    },
    "capture": {
        "": {
            "bilder": "images", "regeln": "rules",
        },
        "bilder.*": {
            "datei": "file",
        },
        "regeln": {
            "messung": "measurement", "bild": "image", "vergleich": "comparison", "punkt_xy": "point_xy",
            "min_pixel": "min_pixels", "bereich": "range", "kanalschwelle": "channel_threshold",
        },
    },
    "material": {
        "": {
            "objekt": "object",
        },
    },
    "panel": {
        "": {
            "panelregeln": "panel_rules", "rollenprofile": "role_profiles", "filmframes": "film_frames",
            "filmregion": "film_region",
        },
        "panelregeln.*": {
            "region_vorlage": "reference_region", "schweregrad": "severity", "filmgrenzen": "film_limits",
            "filmwertung": "film_scoring",
        },
        "panelregeln.*.filmgrenzen": {
            "merkmal": "metric", "bereich": "range",
        },
    },
    "indicators": {
        "": {
            "regeln": "rules", "quelle_sha256": "source_sha256",
        },
        "regeln": {
            "indiz": "indicator", "ersatz": "replacement", "von": "start", "bis": "end",
        },
        "regeln.indiz": {
            "messungen": "measurements", "frage": "question",
        },
        "regeln.ersatz": {
            "messungen": "measurements", "frage": "question",
        },
        "regeln.indiz.messungen": {
            "merkmal": "metric", "bereich": "range", "versatz_px": "offset_px",
        },
        "regeln.ersatz.messungen": {
            "merkmal": "metric", "bereich": "range", "versatz_px": "offset_px",
        },
    },
    "rounds": {
        "kalibrierung.soll": {},
        "": {
            "runden": "rounds", "kalibrierung": "calibration", "obergrenzen": "upper_limits",
            "aenderungstoleranz": "change_tolerance",
        },
        "runden": {
            "bericht": "report", "bericht_sha256": "report_sha256", "kandidat": "candidate",
        },
        "kalibrierung": {
            "bericht": "report", "bericht_sha256": "report_sha256", "kandidat": "candidate", "soll": "expected",
        },
    },
    "contour": {
        "": {
            "abnahme": "acceptance",
        },
        "abnahme": {
            "min_anteil": "min_fraction", "masken": "masks",
        },
    },
    "variants": {
        "": {
            "bild": "image", "renderbericht": "render_report", "erledigt": "completed_notes",
        },
    },
    # Reports read back by later tools. Readers normalize them with english=True.
    "panel_report": {
        "": {
            "quellen": "sources", "filmproben": "film_samples", "rollenprofile": "role_profiles",
            "panelregeln": "panel_rules", "kandidaten": "candidates", "modell": "model", "quelle": "source",
            "reine_messkriterien": "measurement_only_criteria",
        },
        "criteria": {},
        "criteria.observations": {
            "bewertungen": "ratings", "referenzbeschreibung": "reference_description",
        },
        "criteria.observations.bewertungen.*": {"wert": "score", "beleg": "evidence"},
        "quellen.*": {"datei": "file"},
        "filmproben.*": {"zeitmarken": "timestamps"},
        "filmproben.*.zeitmarken": {"zeit_s": "time_s", "grauwert": "grayscale", "rgb_aenderung": "rgb_change"},
        "panelregeln.*": {
            "region_vorlage": "reference_region", "schweregrad": "severity", "filmgrenzen": "film_limits",
            "filmwertung": "film_scoring",
        },
        "panelregeln.*.filmgrenzen": {"merkmal": "metric", "bereich": "range"},
        "kandidaten.*": {"kriterien": "criteria"},
        "kandidaten.*.kriterien.*": {"werte": "scores"},
    },
    # A reviewer's completed form (verdict.json, formerly urteil.json).
    "verdict": {
        "": {},
        "observations": {
            "einzelbewertungen": "ratings", "referenzbeschreibung": "reference_description",
        },
        "observations.einzelbewertungen": {"wert": "score", "beleg": "evidence"},
    },
    "journal_round": {
        "": {
            "frage": "question", "variante": "variant", "befund": "finding", "entscheidung": "decision",
            "offen": "open", "belege": "evidence",
        },
        "belege": {"datei": "file"},
    },
}


# Only schema-owned enum values are translated. Object, material and reviewer names are literal.
INDICATOR_METRICS = {"helligkeit": "brightness", "kontrast": "contrast", "hellclip_anteil": "light_clipping",
                     "dunkelclip_anteil": "dark_clipping", "kantenmittel": "mean_edge", "periodenabweichung": "period_error"}
# Shared report vocabulary: legacy German value -> English value.
STATUS = {"erfüllt": "passed", "verfehlt": "failed", "Nachprüfung": "recheck"}
SEVERITIES = {"gering": "minor", "erheblich": "significant", "kritisch": "critical"}
CHOICES = {"gleichwertig": "equivalent", "unentscheidbar": "undecidable"}
ENUMS = {
    ("rounds", ("kalibrierung", "soll"), "*"): {"erfüllt": "met", "verfehlt": "missed"},
    ("fit", (), "modus"): {"figur": "character", "kleidung": "garment"},
    ("fit", ("marken",), "rolle"): {"fest": "fixed", "kontrolle": "check"},
    ("querschnitte", ("teile",), "operation"): {"vereinigen": "union", "abziehen": "subtract"},
    ("goals", ("ziele",), "merkmal"): {"helligkeit": "brightness", "kontrast": "contrast", "kanten": "edges",
        "waerme": "warmth", "hell_clipping": "light_clipping", "dunkel_clipping": "dark_clipping"},
    ("capture", ("regeln",), "messung"): {"helligkeit": "brightness", "farbanteil": "color_fraction",
        "aenderungsanteil": "changed_fraction", "bewegung_x": "motion_x", "bewegung_y": "motion_y"},
    ("panel", ("panelregeln", "*"), "schweregrad"): {"gering": "minor", "erheblich": "significant", "kritisch": "critical"},
    ("panel", ("panelregeln", "*"), "filmwertung"): {"messung": "measurement"},
    ("panel", ("panelregeln", "*", "filmgrenzen"), "merkmal"): {"grauwert": "grayscale", "rgb_aenderung": "rgb_change"},
    ("indicators", ("regeln", "indiz", "messungen"), "merkmal"): INDICATOR_METRICS,
    ("indicators", ("regeln", "ersatz", "messungen"), "merkmal"): INDICATOR_METRICS,
    ("panel_report", (), "quelle"): {"Pixelmessung": "pixel_measurement"},
    ("panel_report", ("criteria",), "state"): {"Konsens": "consensus", "Nachprüfung": "recheck"},
    ("panel_report", ("criteria", "observations"), "severity"): SEVERITIES,
    ("panel_report", ("criteria", "observations"), "preferred"): CHOICES,
    ("panel_report", ("panelregeln", "*"), "schweregrad"): SEVERITIES,
    ("panel_report", ("panelregeln", "*"), "filmwertung"): {"messung": "measurement"},
    ("panel_report", ("panelregeln", "*", "filmgrenzen"), "merkmal"): {"grauwert": "grayscale", "rgb_aenderung": "rgb_change"},
    ("panel_report", ("kandidaten", "*"), "status"): STATUS,
    ("panel_report", ("kandidaten", "*", "kriterien", "*"), "status"): STATUS,
    ("verdict", ("observations",), "severity"): SEVERITIES,
    ("verdict", ("observations",), "preferred"): CHOICES,
}


def plan_fields(data, schema, *, english=False):
    """Normalize schema keys at the plan boundary, preserving IDs and project text."""
    if schema not in SCHEMAS:
        return data

    paths = {}
    for name, aliases in SCHEMAS[schema].items():
        path = tuple(name.split(".")) if name else ()
        for length in range(len(path)):
            paths.setdefault(path[:length], {})
        paths[path] = aliases

    def visit(value, path):
        if isinstance(value, list):
            return [visit(item, path) for item in value]
        if not isinstance(value, dict):
            return value
        aliases = paths[path]
        legacy = {public: old for old, public in aliases.items()}
        result = {}
        for key, item in value.items():
            old = legacy.get(key, key)
            target = aliases.get(old, old) if english else old
            wildcard = (*path, "*")
            child = wildcard if wildcard in paths else (*path, old)
            if child in paths:
                item = visit(item, child)
            elif isinstance(item, str):
                choices = ENUMS.get((schema, path, old), ENUMS.get((schema, path, "*"), {}))
                if not english:
                    choices = {public: legacy for legacy, public in choices.items()}
                item = choices.get(item, item)
            if target in result and result[target] != item:
                raise ValueError(f"Conflicting values for {old} and {aliases.get(old, key)}.")
            result[target] = item
        return result

    return visit(data, ())
