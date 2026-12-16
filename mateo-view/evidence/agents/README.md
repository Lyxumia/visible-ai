# Agenten-Beiträge und Evidenz

Diese Dateien dokumentieren die Beiträge der spezialisierten Subagenten und die
daraus abgeleitete finale Integration. Temporäre Arbeitsdateien der Agenten lagen
unter `mateo-view/work/` (gitignoriert) und wurden nach der Integration entfernt;
die reproduzierbaren Ergebnisse stehen in `blender/`, `assets/mpfb_textures/`,
`evidence/` und `tests/`.

## Ordner

- `face_recon/` – Lizenz- und Machbarkeitsprüfung DECA/3DDFA_V2, lokale 3DDFA-
  Formanalyse (nur Messwerte, keine BFM-Geometrie/Gewichte), Apple-Vision-
  Proportionen der Referenz und des finalen Modells.
- `modeling/` – finaler MPFB-Targetsatz (`targets.json`), Zusammenfassung der
  Morph-Modellierung und spätere Nutzer-Feinschliffe (`findings.md`).
- `texturing/` – Kontaktbogen der finalen 12 Texturen (`preview_sheet.png`) und
  Beschreibung der Ableitung (`README.md`).
- `rigging/` – unabhängige Rig-/Action-Analyse des Rigging-Agenten (`report.md`,
  `contact_rig.png`, `preview_wave_a.png`); die finalen Actions in
  `blender/mpfb_animations.py` nutzen dieselben Zielwinkel/Supination, mit
  angepasster Idle-Key-Struktur und auf 4 Einflüsse begrenzten Gewichten.
- `hair/` – Dokumentation der verworf­enen Haar-Zwischenstände (MPFB-Kappe,
  Alpha-Cards, dünne Strang-Kandidaten) und der finalen opaken 3D-Lockengeometrie.

Die unabhängige visuelle Qualitätskontrolle des finalen Stands steht in
`evidence/reports/visual_review.md`; der direkte Master-Vergleich in
`evidence/reports/face_compare_master_vs_model.png`.
