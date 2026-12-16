# MATEO VIEW – Modellierung/Befund (MPFB2-Morphs + individueller Feinschliff)

## Ausgangspunkt (Modellierungs-Subagent, 7 Iterationen)
Der Subagent erzeugte über MPFB2-Makro-Parameter und 47 Detail-Targets ein
erwachsenes, athletisch-schlankes MPFB-Modell (1,843 m, `game_engine`-Rig, 53
Bones). Die Bewertung erfolgte damals ohne Bild-Input über macOS-Vision-Landmarks
und Körper-Pose-Joints (normiert auf IPD bzw. Körpergröße) – ein technischer
Proxy, **keine** visuelle Abnahme. Ergebnisse v7 (Auszug, IPD-normiert):
Nasenbreite 0,539 (Ref. 0,539), Mundbreite 0,931 (Ref. 0,931), Gesichtshöhe
1,867 (Ref. 1,878), V-Taper 1,635 (Ref. 1,632), Körpergröße 1,843 m.

**Ehrliche Einordnung:** Landmark-Matching macht noch kein ähnliches Gesicht.
Die visuelle Prüfung des ersten MPFB-Stands (Runde 1/2 in
`evidence/reports/visual_review.md`) zeigte generische Züge, eine zu flache
Haarkappe und zu runde Wangen.

## Individueller Feinschliff (finaler Stand, v11)
Nach dem ersten visuellen Vergleich mit `face_master.png` wurden Targets und
Geometrie gezielt überarbeitet:

- **Augen:** Makro-Ziele für Öffnung/Neigung entfernt bzw. reduziert; die finale
  Augenöffnung entsteht über ein lokales, glattes Vertex-Feld in
  `blender/mpfb_identity.py` (Almond-Form, leicht positive Lidneigung, kleinere
  Öffnungshöhe) bei unverändert runden Augäpfeln, dazu eigene dunkelbraune Iris.
- **Nase:** schmalere Flügel/Spitze, weniger Flaring, mehr vertikale Länge und
  leicht stärkere Projektion (`nose-greek`, `nose-scale-depth`, `nose-scale-vert`).
- **Wangen/Kiefer:** mehr Jochbogen, weniger Wangenvolumen, höhere Wangen,
  definierterer Kieferwinkel/Kinn, schmalere Schläfen; zusätzlich lokale
  Wangenhöhlen- und Kinnfelder im Identitäts-Sculpt.
- **Lippen/Mund:** vollere Lippen, aber im finalen Schritt wieder etwas reduziert
  (zuvor zu voluminös); Mundbreite und Lächeln kommen aus `smile_L/R`.
- **Körper/Hals:** kräftigerer Hals, mehr Schulter-/Arm-/Brust-/Rückenmuskulatur
  (`muscle 0.62`, `weight 0.34`), V-Taper bleibt erhalten.
- **Zielkonflikt:** Das finale Modell bleibt eine **Annäherung**, kein
  fotorealistisches Identitäts-Scan. Die Gesichtsform ist breiter/runder und die
  Nase kürzer bzw. weicher als im Master; die Haarlocken sind eine geometrische
  Interpretation, keine Rekonstruktion echter Locken.

## Finale Messwerte
Die aktuellen Apple-Vision- und 3DDFA-Werte stehen in
`evidence/agents/face_recon/`. Der finale Targetsatz liegt in `targets.json`
(identisch mit `blender/mpfb_targets.json`).
