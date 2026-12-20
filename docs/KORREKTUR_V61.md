# Korrektur v61 (Build `mateo-v61`): Basis-Penisse, Eichel-Haare, TINISIMS Geste 2

## 1. Befund

- **Weiterhin Haare an der Eichel (Colten, Jannik, Mateo, Matthias) und deformierte Penisse (Colten, Mateo):** Ursache war nicht die Nude-Textur, sondern der **Basis-Export**. `export_avatar3d_glb.py` überschrieb beim Slot `basis` den Original-Basisatlas des Basis-Körpers (`*_Body`) mit dem Nude-Atlas. Der Basis-Körper hat jedoch ein anderes peniles UV-Layout als die Nude-Variante (erste Version: langer, unbeschnittener Basis-Penis; Nude: separate Penis-Insel). Dadurch wurde der Nude-Atlas auf falsche UV-Koordinaten gemappt: Der Basis-Penis wirkte deformiert (Mateo/Colten mit schwarzem Spalt/verzogener Form) und an der Eichel landeten Haarbereiche aus dem Nude-Atlas (Colten, Jannik, Mateo, Matthias).
- **Mateo:** Zusätzlich waren in der Nude-Variante noch 10 3D-Haarkarten auf Penis/Hoden gewichtet sowie Reste der gemalten Haare im Eichel-/Schaftbereich des Nude-Atlas vorhanden.
- **Johnny/Mateo Basis-Atlas:** Johnny hatte auf der ersten Basis-Penis-Insel zwei gemalte Haarflächen; Mateo einen kleinen Haar-Kritzel. Beide Basis-Atlanten trugen außerdem (Mateo/Colten) den gemalten Leisten-Schatten.
- **TINISIMS Geste 2:** Der rechte Arm wird im Clip eng über den Bauch geführt. Nach dem Retargeting auf die acht Avatare sanken Unterarm/Hand bei 20–24 von 24 Zeitpunkten in den Torso ein (Messung bis 8,3 cm bei Colten, 7,6 cm bei Mateo, 7,3 cm bei Mark, 7,5 cm bei Matthias, 8,0 cm bei Jannik).

## 2. Umsetzung

### 2.1 Basis-Modelle (erste Version)

- **`export_avatar3d_glb.py`:** Beim Slot `basis` wird der Nude-Atlas nicht mehr auf den Basis-Körper aufgebracht. Der Basis-Körper nutzt wieder seinen ursprünglichen Basisatlas (erste Version) mit passendem UV-Layout. Janniks Material-Sonderfall bleibt erhalten; Matthias' separates Penis-Material bleibt unverändert.
- **Alle 8 Basis-GLBs neu exportiert** (`mark_phillips_basis.glb` und `anton_drieger_basis.glb` eingeschlossen).
- **Basis-Atlas-Bereinigung in `avatar_basis_texture_v60.py`:**
  - Johnny: die gemalten Haarflächen auf der Basis-Penis-Insel werden durch die bereits bereinigte Nude-Insel ersetzt (identisches UV-Layout, IoU 1,0).
  - Mateo: kleiner Haar-Kritzel auf der Basis-Penis-Insel per Inpainting entfernt.
  - Mateo und Colten: gemalter Leisten-Schatten auch im Basis-Atlas per Frequency-Separation entfernt (erste Version bleibt sonst erhalten).
- **Nude-Atlas Mateo:** Reste der gemalten Haare im Eichel-/Schaftbereich mit weicher Hautfläche + Donor-Struktur ersetzt; die letzten 10 penisgewichteten 3D-Haarkarten im `LegHair`-Mesh entfernt. Damit haben Jannik, Ian, Matthias, Colten, Johnny und Mateo **0** penis-/hodengewichtete 3D-Haarkarten in Basis/Nude.

### 2.2 TINISIMS Geste 2

- In `web/static/avatar3d.js` werden die retargeteten Clips über `_applyClipArmFixes(name, clip)` nachbearbeitet. Für `tinisims_gesture_02` wird der rechte Oberarm (`b__R_UpperArm__`) um **−22° um die Vorwärtsachse des Charakters** gedreht. Die Achse wird in den Parent-lokalen Raum des Oberarms umgerechnet, sodass die Korrektur der Rumpfneigung folgt und für Primär- und Companion-Skelett (gleiche Retarget-Pipeline) gilt.
- Diagnose `_debugArmTorso` misst die Näherung Penis-/Torso-Eindringtiefe der rechten Armvertices. Nach der Korrektur: **0,000 m / 0 innenliegende Armvertices** über alle 24 geprüften Zeitpunkte bei allen 8 Avataren (vorher 0,055–0,083 m Maximaltiefe, 20–24 betroffene Zeitpunkte).

## 3. Tests und Sichtprüfung

- **Python:** Kompletter Lauf **292/292 OK** (inkl. aktualisiertem `tests/test_v60_textures.py`: Basis- und Nude-Atlas-Hashes getrennt, Basis nutzt Originalatlas, Mateo-Basis/Nude-Bereinigung, 0 penisgewichtete 3D-Haarkarten für die sechs Avatare, TINISIMS-Armfix-Vertrag; `tests/test_ui_control_contract.py`: Basis ≠ Nude, Basis nutzt Basisatlas; Mark-/v54-Tests an die wiederhergestellte Basis angepasst).
- **Node/Syntax:** `node --check` für Web-Dateien und bestehende Node-Tests OK; Web-Kopien identisch.
- **WebGL-Sichtprüfung (Edge/Chromium+SwiftShader, lokaler Testserver):**
  - Basis-Nahaufnahmen aller acht Avatare: Basis-Penisse entsprechen wieder der ersten Version (kein schwarzer Spalt, keine Verzerrung), keine Haare auf der Eichel; Mateo/Colten ohne Leisten-Schatten; Johnny Basis-Insel haarfrei.
  - Nude-Nahaufnahmen Mateo/Colten/Jannik/Matthias (Front/links/rechts/unten): keine Haare an Eichel/Penis, keine 3D-Haare auf Hoden/Penis; Mateo-Eichel geglättet.
  - TINISIMS Geste 2 (Mark, Mateo, alle acht Avatare metrisch): rechter Arm liegt sichtbar vor dem Bauch statt im Torso; 0 Page-Errors.

## 4. Deployment

Wird nach dem Rollout ergänzt.
