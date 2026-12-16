# Haarentwicklung – verworfene Zwischenstände und finaler Stand

Das Masterbild zeigt dichte, dunkelbraune, voluminöse Locken mit kürzeren Seiten.
Die MPFB-Systemfrisur `short02` (CC0) wirkte im ersten Stand als flache Kappe.
Mehrere Zwischenstände wurden an echten Godot-Renderings verworfen:

1. **MPFB `short02` + Aufhellung/Volumen:** Helmoptik, glatte Stirnkante.
2. **Prozedurale Karten-/Ribbon-Locken (Alpha-Cutout):** im Godot-Nahbild flächige
   „Hair-Card“-Streifen, keine überzeugenden Locken; verworfen.
3. **Dicke 3D-Tube-Büschel:** zu wenige, „Nudel“-/Draht-Optik, Kopfhautschale
   sichtbar; verworfen.
4. **Finaler Stand (`blender/mpfb_curly_hair.py`):** rein opake Geometrie, ein
   Material für die Stränge (`M_Hair`, `hair_strands.png`) plus dunkle matte
   Kopfhautschale (`M_Hair_Base`). 166 Locken gruppieren 876 dünne, gebogene
   3-seitige Strangröhren (24.840 Dreiecke inkl. Schale) über den ganzen Kopf:
   lange Basis-Locken von der Krone zum Haaransatz, kürzere abgehobene
   Ober-/Kronenlocken, Front-/Schläfenlocken und ein Füller-Layer über der Stirn.
   Keine Alpha-Karten, keine Transparenz, kein Short02-Asset.

**Ehrliche Grenzen:** Die finale Frisur liest auf Spielbildschirm-Größe als
dunkle, dichte Lockenmasse mit gewellter Silhouette, erreicht aber im
Gesichts-Nahbild nicht die weichen, großen Locken des Masters. Die Stränge
wirken dort teils drahtig/geometrisch, die Kopfhautschale ist in kleinen
Lücken als dunkle Fläche sichtbar. Das ist eine dokumentierte Asset-Grenze des
prototypischen Verfahrens, keine fotorealistische Haar-Simulation.
