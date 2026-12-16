# Rigging/Actions – unabhängige Agentenanalyse und Integration

Der Rigging-Subagent analysierte die MPFB-`game_engine`-Armatur (53 Bones) und
entwickelte unabhängig einen kumulativen Weltrotations-Solver für Idle und Wave.
Seine Kernaussagen sind in die finale `blender/mpfb_animations.py` eingeflossen:

- **Idle (8,0 s Loop, 30 fps):** ruhige Atmung (Spine 02/03, Claviculae),
  langsame Gewichtsverlagerung/Torsoneigung ohne Beckenrotation (Füße bleiben
  stehen), dezentes Kopf-Nicken/-Neigen, leichtes Armschwingen; Frame 0 == 240.
- **Wave (3,4 s, 30 fps):** linke Schulter (Betrachter rechts) hebt den Arm in
  ~0,6 s auf ca. 48° Abduktion mit leichtem Vorwärtsanteil, Ellbogen beugt nach
  oben, Unterarm/Hand schwingen in 3 Wellen (~1,75 Hz), Handgelenk mit
  Phasenversatz. Eine feste Unterarm-Supination (ca. 55°) dreht die Handfläche
  zum Betrachter. Rückkehr in die Ruhepose; Start/Ende neutral für Crossfades.
- **Stabilität:** Der Solver reproduziert die Arme-hängen-Ruhepose fehlerfrei;
  Loop-Seams und maximale Frameschritte wurden geprüft; die Hand bleibt im
  800×1280-Bild und kollidiert geometrisch nicht mit Kopf/Haar.

**Integration/Abweichungen:** Die finale Version in `blender/mpfb_animations.py`
nutzt dieselben Zielwinkel und die Supination, jedoch mit direkt auf 53 Bones
gekeyten Quaternionen (159 Kanäle/Action), ohne Fingeranimation. Die finale
Gewichtsbegrenzung auf maximal 4 Einflüsse pro Vertex entfernt das im alten
Agentenbericht genannte >4-Influence-Exportproblem. Die unabhängigen
Rohrenderings des Agenten (`contact_rig.png`, `preview_wave_a.png`) zeigen den
Rig-/Posenstand vor dem finalen Gesichts-/Haar-Umbau; maßgeblich sind die finalen
Godot-Bilder (`evidence/godot/godot_wave_*.png`) und `evidence/renders/`.
