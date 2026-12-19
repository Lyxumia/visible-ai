"""Canonical local master paths, shared by Blender and the web gallery."""
import os
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
_SIMS = Path(os.environ.get("VISIBLE_AVATAR_DIR") or (Path.home() / "Documents" / "Electronic Arts" / "Die Sims 4" / "Avatare"))
_REMOTE_DIR = os.environ.get("VISIBLE_AVATAR_DIR")
if _REMOTE_DIR:
    _BASE = Path(_REMOTE_DIR)
    AVATARS = {
        "mark_phillips": ("Mark Phillips", _REPO / "Avatare/Mark_Phillips/Modell/mark_phillips_basis.blend"),
        "colten_derozen": ("Colten DeRozen", _BASE / "colten_derozen.blend"),
        "anton_drieger": ("Anton Drieger", _BASE / "anton_drieger.blend"),
        "jannik_schumann": ("Jannik Schumann", _BASE / "jannik_schumann.blend"),
        "ian_francis": ("Ian Francis", _BASE / "ian_francis.blend"),
        "johnny_schwarz": ("Johnny Schwarz", _BASE / "johnny_schwarz.blend"),
        "mateo_busch": ("Mateo Busch", _BASE / "mateo_busch.blend"),
        "matthias_schweighoefer": ("Matthias Schweighöfer", _BASE / "matthias_schweighoefer.blend"),
    }
else:
    AVATARS = {
        "mark_phillips": ("Mark Phillips", _REPO / "Avatare/Mark_Phillips/Modell/mark_phillips_basis.blend"),
        "colten_derozen": ("Colten DeRozen", _SIMS / "ColtenDeRozen/ColtenDeRozen_basis.blend"),
        "anton_drieger": ("Anton Drieger", _SIMS / "Anton Drieger/AntonDrieger_basis.blend"),
        "jannik_schumann": ("Jannik Schumann", _SIMS / "Jannik Schümann/JannikSchumann_basis.blend"),
        "ian_francis": ("Ian Francis", _SIMS / "Ian Francis/IanFrancis_basis.blend"),
        "johnny_schwarz": ("Johnny Schwarz", _SIMS / "Johnny Schwarz/JohnnySchwarz_basis.blend"),
        "mateo_busch": ("Mateo Busch", _SIMS / "Mateo Busch/MateoBusch_basis.blend"),
        "matthias_schweighoefer": ("Matthias Schweighöfer", _SIMS / "Matthias Schweighöfer/MatthiasSchweighofer_basis.blend"),
    }
