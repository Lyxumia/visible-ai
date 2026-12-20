# Sitz- und Liegekorrektur v59 (Build `mateo-v59`)

## 1. Auftrag

Alle Sitz- und Liegeanimationen aller acht Avatare auf Sofa und Bett anatomisch korrekt ausrichten: Gesäß auf der Sitzfläche, kein Schweben/Versinken, natürliche Becken-/Bein-/Fußstellung, Rückenlehnenkontakt bei angelehnten Posen, korrekte Auflage beim Liegen, individuelle Körperproportionen, korrekte Paarpositionierung und natürliche Übergänge. Entscheidend ist die tatsächliche visuelle Qualität im produktiven Web-Renderer, nicht nur eine Kollisionsmetrik.

## 2. Ursachen und Umsetzung

- **Anatomische Kontaktflächen:** In `_prepareGround` werden aus den dominanten Skin-Weights getrennte Indexmengen für Gesäß (`Pelvis`, unterhalb der Taille), Oberschenkel, Rumpf/Rücken (posteriore Seite) und Unterschenkel/Füße gebildet. Hände/Arme werden nicht mehr als Sitzkontakt missverstanden.
- **Sofa (`seat`/`folded`):** Das Becken wird mit der Gesäßunterseite auf `.44 m` (1,2 cm Polstertoleranz) verankert. Der frühere Resolver hob den gesamten Körper an oder schob ihn nach vorn, um Polsterkontakt zu verstecken; das ist entfernt. Oberschenkel werden nur so weit gefaltet, dass die Füße den Boden erreichen. Kompakte Posen (Schneidersitz, Knieumarmung, seitlich ausgestreckte Beine) sitzen nahe der Rückenlehne; stark angelehnte Clips (`rascgal_sit_03/09`, `a2sit_sofaruhe_01/02`) werden mit dem Rücken an die Rückenlehne gesetzt (`torsoBackZ≈-1.555`). Weiches Polster darf an Oberschenkeln/Füßen leicht komprimieren, ohne das Becken anzuheben.
- **Seitliche Clips:** `SEAT_YAW` dreht Solo-Clips anhand ihrer neutralen Skelett-Ausrichtung zur Raummitte (z. B. `a2sit_sofagespraech_01/03`, `ls_confessing_*`, `rascgal_sit_15–17`); Paarrollen überspringen diese Solo-Korrektur, damit die Paar-Tunings ihre relative Orientierung behalten.
- **Bett:** Getrennte Posenfamilien:
  - `bed_edge`: aufrechte Bettkante (Gesäß auf der Matratze, Becken leicht innerhalb der Kante).
  - `bed_hang`: Rumpf/Gesäß auf der Matratze, Beine hängen über das Fußende (inkl. Aufricht-Animationen `a2lie_bettgefuehl_03/04`); Rumpf wird auf der Matratze verankert, hängende Beine werden vor die Fußkante geschoben statt den Rumpf anzuheben.
  - `bed_flat`: flache Liege-/Schlafclips auf der Matratze; `ls_waking_up_01/03/06/07` werden um 90° entlang der Bettlänge gedreht (vorher lagen sie quer).
  - `bed_floor`: Knien/Sitzen auf der Matratze (`ls_waking_up_02/04/05`, `a2lie_bettgespraech_03/04`).
- **Sofa-Liegen:** `sofa_lie` liegt mit Rumpf/Gesäß auf dem Polster; Beine werden über Oberschenkel-Fold auf die Sitzfläche gehoben; `ls_rejection_09` wird als Sitz-/Liegemisch über die normale Sitzplatzierung geführt.
- **Paare/Companion:** `_groundCompanionPose` spiegelt alle Kontakt-, Falt-, Yaw- und Bettlogiken; `_duoB`-Offsets werden vor der Kollisionsprüfung angewandt, die Begleit-Bounds nach dem `_duoA`-Offset aktualisiert. Die 192 Paar-Tunings bleiben unverändert.
- **Übergänge:** Bei Wechsel der Posenfamilie oder des Clips werden Wurzelposition/-drehung über 420 ms weich überblendet (Crossfade der Animation bleibt); Debug-Scans und `debugPose` deaktivieren die Glättung für exakte Messungen.
- **Diagnose:** `debugPose`/`_debugBodyAnalysis` liefern Kontakthöhen (Gesäß, Oberschenkel, Füße, Rumpf, Rücken) für die Sicht- und Messprüfung.

## 3. Prüfung

- **Python:** 286/286 Tests OK, inkl. `tests/test_v59_social.py` (Grounding-Verträge, Yaw/Pair-Verhalten, Bettfamilien, Companion-Parität).
- **Node:** `test_furniture_penetration.js`, `test_arm_flex.js`, `test_jannik_director.js`, `test_avatar_cache.js`, `test_mouth_patch.js`, Syntaxprüfung OK.
- **Sichtprüfung (echte Renderings im produktiven WebGL-Renderer, Edge/Chromium+SwiftShader):**
  - Alle 8 Avatare × 23 Schlüsselclips (Sofa/Bett) als Kontaktbögen geprüft.
  - Mark: alle 148 Sofa-/Bett-Clips als Kontaktbögen geprüft; zusätzlich Seitenansichten der verbleibenden Grenzfälle.
  - Paare: 23 Paar-Szenen (Sitzgespräche, Umarmung/Kuss/Stirnkuss, Tanz, Fitness, Bettpaare, Telefon/Parallel) mit beiden Avataren gesichtet.
- **Messscan (3 Zeitpunkte pro Clip, 148 Clips × 8 Avatare):**
  - Keine schwebenden Gesäße in Sitz-/Bettkantenposen, keine Füße unter dem Boden.
  - Bett: 0 Fälle > 7 cm; Restkontakt max. ca. 2–4 cm an der weichen Matratze.
  - Sofa: 55 Avatar/Clip-Kombinationen mit > 7 cm geometrischer Überlappung (max. ~9 cm), konzentriert auf ~12 Clips (v. a. `ls_rejection_05/09`, `a2sit_sofaunterhaltung_01/02`, `a2sit_sofaruhe_02`, `ls_confessing_17`, `rascgal_sit_03/09`, `a2sit_sofagespraech_01/03`). In den gesichteten Frontal-/Seitenbildern sind diese Kontakte überwiegend verdeckte Fuß-/Unterschenkelkontakte im vorderen Polster oder weiches Komprimieren; das Becken bleibt auf der Sitzfläche.

## 4. Ehrliche Grenzen

- Die Möbelvolumen bleiben quaderförmige Näherungen der gerundeten Polster; keine echte Kissen-Deformation/Physik.
- Einzelne Übergangs- oder verschränkte Posen drücken Fuß/Unterschenkel tiefer in das weiche Sofapolster (Messwerte bis ~9 cm), auch wenn die Sichtprüfung frontseitig keine schwebenden oder sichtbar durchtretenden Körper zeigt. Eine generelle IK-Lösung für beliebige Zusatzclips existiert nicht.
- `ls_confessing_01` bleibt als Solo-Clip seitlich sitzend, weil eine Drehung zur Kamera die Beine in das Sofa führen würde; in Paaren bleibt die kuratierte Ausrichtung.
- Keine physische Geräteabnahme; Headless-SwiftShader-Renderings ersetzen keine Prüfung auf realem iPhone/Windows-Bildschirm.
