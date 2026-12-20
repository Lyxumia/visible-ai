# Sitz-/Bett-Korrektur v57 – Körperteile und Beine versinken nicht mehr in Sofa oder Bett (Build `mateo-v57`)

## 1. Auftrag und Abgrenzung

- Vollständige erneute Prüfung aller öffentlichen Animationen in den Szenen **Sofa** und **Schlafzimmer** für alle 8 Avatare (Hauptavatar und Companion): Kein Körperteil – insbesondere keine Beine, Füße, Knie oder Hände – darf im Sofa oder Bett versinken. Zusätzlich wurde Bodenpenetration in denselben Posen geprüft.
- Der zuvor genannte Folgeauftrag („Original“/„Nude“ und Privat-Animationen im Living Mode) wurde auf ausdrückliche Nutzeranweisung **übersprungen**; Privatmodus-Schutz und Katalog blieben unverändert.
- Die v56-Funktionen (autonome Gespräche, Stimmungen, Beziehungen, Paar-Tuning) bleiben erhalten und wurden mit v57 gemeinsam als Build `mateo-v57` deployt.

## 2. Befund vor der Korrektur

Gemessen mit einer neuen volumetrischen Penetrationsmetrik (feste Möbelmaße aus `avatar3d.js`: Sofa Basis/Unterpolster/Sitzpolster/Armlehnen/Rückenlehne, Bett Rahmen/Matratze/Topper) über 480 öffentliche Clips × 2 Szenen × 5 Zeitpunkte:

- **Sofa (Mark, Hauptavatar):** 48 Clips mit > 2 cm Eindringen, bis 9 cm. Ursachen:
  - Füße/Knöchel steckten im Unterpolster oder unter der Sitzvorderkante (z. B. `ls_rejection_05`, `ls_sit_chair_03/05`, `ls_rejection_03/04/11/12`, `a2sit_*`, `ls_confessing_*`, `rascgal_sit_*`).
  - Rückwärts zur Rückenlehne ausgerichtete Clips (Füße hinter dem Becken) liefen mit den Beinen in die Sofarückseite (`ls_rejection_03/04/05/11/12`, `ls_sit_chair_03/05`).
  - `ls_rejection_14` ist ein Stehclip, wurde aber als Sitzpose mitten im Sofa platziert.
  - `sofa_lie`-Clips (`ls_rejection_01/02/06/07/08/10/13`) hatten heruntergebogene Füße/Unterschenkel unter der Sitzfläche.
- **Bett:** 7 Clips mit > 2 cm Eindringen, bis 11,5 cm (`a2lie_bettgespraech_01/02`, `a2lie_bettgefuehl_01–04`, `reclined`): sitzende Bettkanten-Clips steckten mit Gesäß/Schenkeln in der Matratze; liegende Clips mit herabhängenden Beinen steckten am Fußende in Topper/Matratze.
- **Boden:** Einzelne Avatare (Colten, Ian, Mateo, Matthias bei `ls_rejection_05`; Jannik bei Bodenposen wie `ls_phone2_*`, `a2_ouija_*`) hatten Fuß-/Handvertices bis 5 cm unter dem Boden, weil die Bodenmessung nur eine Stichprobe nutzte.

## 3. Umsetzung

- **Gemeinsame Metrik:** `furniturePenetration(body, indices, scene, floor)` in `web/static/avatar3d.js` misst die Eindringtiefe in die Möbelvolumen (Sofa: Sitz `.44 m`, Unterpolster, Basis, Armlehnen `.63 m`, Rückenlehne; Bett: Topper `.55 m`, Matratze, Rahmen) sowie Bodenpenetration; Bein-/Fußvertices werden separat ausgewiesen. Über `Avatar3DInternals` nutzt der Companion exakt dieselbe Metrik. Vertex-Indexcache wird bei Modellwechsel invalidiert.
- **Sitz-/Fold-Posen:** Nach der bestehenden Grundplatzierung löst ein Resolver verbleibende Penetration auf: Füße nahe der Sitzvorderkante schieben den Körper nach vorn (begrenzt auf 0,34 m), tiefere Bein-/Körperteile heben den Körper gerade so weit, dass der tiefste Punkt auf der Sitzfläche (`.443 m`) ruht; Armlehnen/Rückenlehne werden nach innen/vorn korrigiert. Die Oberschenkel-Fold-Schleife wurde auf max. 0,95 rad / 14 Durchläufe erweitert, damit auch schlankere Avatare die Füße auf den Boden bekommen.
- **Rückwärts-Clips:** `SEAT_TUNING` dreht `ls_rejection_03/04/05/11/12` und `ls_sit_chair_03/05` um 180° (`yaw: Math.PI`), sodass sie zur Sitzvorderkante schauen und die Füße vor dem Sofa auf dem Boden stehen. `ls_rejection_14` wurde aus der Sitz-Regex/Tuning entfernt und läuft als Bodenpose vor dem Sofa.
- **Sofa-Liegen:** `sofa_lie`-Clips mit tiefen Beinen erhalten eine Oberschenkelrotation (Grid-Suche mit Cache inkl. Negativ-Cache), die die Beine auf die Sitzfläche hebt, ohne das Becken anzuheben; verbleibende Penetration wird nur minimal angehoben.
- **Bett:** Aufrechte Bettkanten-Clips sitzen jetzt mit dem Gesäß auf der Matratzenoberkante (`.55 m`, 1,5 cm Einsinktoleranz) an der Bettkante (`z = -0.40`), Füße bleiben über dem Boden. Liegende Clips mit herabhängenden Beinen werden so weit nach vorn geschoben (begrenzt auf 0,36 m), bis die Unterschenkel vor dem Fußende frei hängen.
- **Boden:** Bodenposen in Sofa/Schlafzimmer nutzen die vollständige Körperstichprobe für Unterkante und Vorderkante (kein Fuß/Hand im Boden, ganzer Körper vor Sofa/Bett). Ein Floor-Fallback im Resolver hebt verbleibende Bodenpenetration um den gemessenen Betrag an.
- **Companion:** `_groundCompanionPose` spiegelt alle Schritte inklusive `_duoB.yaw`-Konsistenz und gemeinsamem Penetrationsmaß. Der Debug-Scanner (`__mateoDebugFurnitureScan`) stellt Szene und vorherigen Clip nach dem Scan wieder her.

## 4. Tests und Prüfungen (lokal, isoliertes `VISIBLE_DATA`)

- **Python:** Kompletter Lauf **266/266 OK**, inklusive neuem `tests/test_v57_furniture.py` (Vertragstests für Metrik/Resolver/Scanner, SEAT_TUNING-Yaw, Bettkanten, v54-Konstanten, Build-Versionen, Node-Unit-Test-Aufruf), angepasstem `tests/test_v54_corrections.py` (v57-Änderung an `ls_rejection_14`) und `tests/test_v56_duo_chat.py`.
- **Node:** `test_furniture_penetration.js` (Sofa-/Bett-Boxen, Bein-Erkennung, Fußkante, Boden), `test_arm_flex.js`, `test_jannik_director.js`, `test_avatar_cache.js`, `test_mouth_patch.js` sowie `node --check` für alle geänderten JS-Dateien **OK**.
- **Browser-Scan (Edge/Chromium + SwiftShader, lokaler Testserver):** 480 öffentliche Clips × 2 Szenen × 5 Zeitpunkte × 8 Avatare × 2 Akteure (Hauptavatar und Companion) = **76.800 Posenproben**; Ergebnis nach der Korrektur: **0 Fälle > 2 cm** (Möbel- oder Bodenpenetration). Maximale Resttiefe im Sitzpolster ca. 1–1,2 cm (weiches Polster, Toleranz), Bett max. ca. 0,9 cm; Boden 0 cm.
- **Sichtprüfung (echte Renderings):** `ls_rejection_01` (Beine angehoben auf Sitzfläche, Becken auf Polster), `ls_rejection_03/05`, `ls_sit_chair_03`, `a2sit_sofagespraech_01`, `ls_rejection_14` (steht jetzt vor dem Sofa), `a2lie_bettgespraech_01`, `a2lie_bettgefuehl_01/03`, `reclined` sowie Colten/Jannik-Stichproben; keine sichtbare Überlappung mit Sofa/Bett, kein Schweben in den gesichteten Bildern.
- **Unabhängiges Review:** `mateo-review` prüfte die Änderungen read-only; Befunde (Testanpassung, Negativ-Cache, Bett-Shift-Cap, Index-Invalidierung, Boden-Fallback, Scanner-Restore, Companion-Duplizierung, Cache-Busting, Companion-Yaw) wurden vor dem Commit umgesetzt.

## 5. Ehrliche Grenzen

- Die Möbelvolumen sind quaderförmige Näherungen der gerundeten Polster; Kanten können bis ca. 1–2 cm „einsinken“ (gewollte Polstertoleranz).
- Die Prüfung ist eine technische Geometrie-/Sichtprüfung mit Headless-WebGL (SwiftShader), keine physische Geräteabnahme und keine vollständige Kollisionsphysik.
- Die `sofa_lie`-Beinkorrektur dreht die Oberschenkel, um Füße auf die Sitzfläche zu heben; das wurde an den betroffenen Clips gesichtet, ist aber keine generelle IK-Lösung für beliebige Zusatzanimationen.
- Der Floor-Fallback kann in Einzelfällen den ganzen Körper um wenige Zentimeter anheben, statt einzelne Gliedmaßen zu korrigieren.
