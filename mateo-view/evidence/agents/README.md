# Agenten-Beiträge (Evidenz)

Diese Dateien dokumentieren die Beiträge der spezialisierten Subagenten während der MPFB2-Umstellung. Die temporären Arbeitsdateien der Agenten (`.blend`, `.glb`, Zwischenrenderings) lagen unter `mateo-view/work/agent_*` und wurden nach der Integration entfernt – die finalen, reproduzierbaren Artefakte sind:

- `blender/mateo_view.blend`, `godot/assets/mateo_view.glb`
- `assets/mpfb_textures/`
- `blender/mpfb_targets.json`, `tools/prepare_mpfb_textures.py`, `blender/mpfb_animations.py`

## Ordner
- `modeling/` – `findings.md`, `targets.json` (identisch mit `blender/mpfb_targets.json`), `portrait_front.png`, `portrait_threequarter.png`, `body_front.png`. Die dort gezeigten Vorschaubilder nutzen Platzhalter-Texturen/Haare aus dem Explorationsstand; das finale Erscheinungsbild steht unter `evidence/godot/` und `evidence/renders/`.
- `texturing/` – `manifest.json`, `preview_sheet.png`, `render_after_head.png` (erste Ableitungsrunde; die finalen Texturen wurden im Projekt-Skript `tools/prepare_mpfb_textures.py` weiter verfeinert, u. a. Shorts ohne Muster, dunklere Haare, Bart in die Haut gebacken, Körperhaar reduziert).
- `rigging/` – `report.md`, `contact_rig.png`, `preview_wave_a.png` (unabhängige Solver-/Validierungsrunde; die finale Animation in `blender/mpfb_animations.py` nutzt dieselben Zielwinkel und die ~55°-Supination, jedoch mit Idle-kompatibler Key-Struktur).
