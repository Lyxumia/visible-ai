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


## Zweite Überarbeitungsrunde (2026-12-16)

Die Agentenbeiträge dieser Runde lagen ausschließlich in gitignorierten
Arbeitsordnern unter `mateo-view/work/` und wurden nach der Prüfung integriert
bzw. verworfen:

- **Anatomie:** Vorschlags-Targets für kräftigere Schultern/Arme/Beine/Rumpf
  wurden übernommen; die vorgeschlagene Tank-/Shorts-Umformung war in der
  Vorschau zerrissen (Löcher/Hautlücken) und wurde verworfen. Stattdessen
  implementierte der Hauptagent ein radiales Tank-Band-Fit.
- **Gesicht v2:** Neues Identitäts-Sculpting (gehoodete Augen, Nase, Lippen,
  Wangen/Kiefer) und Shape-Key-Lächeln wurden übernommen; die Brauen wurden
  anschließend tiefer/gerader/kräftiger nachjustiert. Die Apple-Vision-
  Messwerte der Agentenprüfung sind im README Abschnitt 5.1 zusammengefasst.
- **Texturen:** Mediterraner Hautton, Stoppelbart-Striche, richtungsgebundene
  Körperhaarmaske (neu: `export_body_hair_map.py`/`body_hair_map.json`) und
  abgeschwächte Stoffkontraste wurden übernommen.
- **Animation:** Der Weltorientierungs-Solver für `Wave` wurde übernommen und
  vom Hauptagenten korrigiert, weil der rechte Arm initial mit nach oben
  gerissen wurde; finaler Stand: nur linker Arm winkt, Handfläche vorn, drei
  Wellen, Hand im Bild.
- **Haare:** Die gelieferten v2-/v3-Zwischenstände (spärliche Strähnen bzw.
  freiliegende Kappen) wurden visuell verworfen. Der Hauptagent erweiterte das
  bestehende Modul um eine texturierte Trägerschicht, wellige Haarlinie und
  kurze Haaransatz-Locken (240 Locken/934 Strähnen, 23.814 Dreiecke).
- **Unabhängige visuelle Prüfung:** `evidence/reports/visual_review.md`
  (Runde 2) dokumentiert Übergabefähigkeit als Prototyp ohne Showstopper sowie
  die verbleibenden Identitäts-/Textur-/Shading-Grenzen.

## Dritte Runde – lokale Qwen3.5-9B-Agenten (LM Studio)

Die lokalen Agenten wurden über `subagent` eingesetzt; die vollständige Zählung
steht in `evidence/reports/ai_usage_stats.md`. Kurzfassung: 9 Sitzungen / 12
Aufrufe; `local-image-analysis` lieferte zwei verwertbare Bilddiagnosen,
`local-godot` bestätigte den echten Godot-Autotest (`passed: true`) und
`local-blender` die Blend-Inspektion (`BLEND_INSPECTION_OK`, 59.194 Dreiecke).
Drei `local-programming`-Läufe änderten keine Dateien (einer blockierte ~2 h
20 min). Die drei Integrationszyklen und alle resultierenden Dateiänderungen
erfolgten daher extern durch DeepSeek/OpenCode; die Verbesserungen wurden an
echten neuen Godot-/Blender-Renderings geprüft.
