# KI-Nutzungsstatistik – MATEO VIEW Runde „Visuelles Finetuning mit lokalen Agenten“

Datum: 2026-12-16  
Basis-Commit: `afc8d23` (Branch `opencode/dev`)  
Abschlussstand: finale Änderungen dieser Runde (Commit-Hash siehe Übergabe)

## 1. Lokale Agenten (LM Studio, `lmstudio/qwen/qwen3.5-9b`, 32.768 Kontext, Thinking aus, `127.0.0.1:1234`)

| Agent | Sitzungen | Aufrufe inkl. Follow-ups | Ergebnis | Dateiänderungen |
|---|---:|---:|---|---:|
| `local-image-analysis` | 3 | 4 | 1. Lauf nur allgemeine Master-Beschreibung; Follow-up stumm. 2. Kurzprüfung Gesicht: 5 brauchbare Unterschiede (starre Augen, harte Brauen, pyramidale Nase, glatte Lippen, blockige Frisur). 3. Runde-1-Vergleichsbilder: 3 Prioritäten (Haarstruktur, Bart-/Körperhaar dichter als nötig, Arme/Gesichtsproportionen). | 0 (read-only) |
| `local-programming` | 3 | 5 | Alle drei Implementierungsaufträge (Gesicht/Körper/Kleidung; Texturen; Haare/Godot) endeten ohne Änderung: einer hing ~2 h 20 min, einer schwieg, einer fragte nach Werten. | 0 |
| `local-blender` | 2 | 2 | Audit-Lauf scheiterte (2 ungültige Auditskripte, keine Antwort). Verifikationslauf `verify_blend.py`: **BLEND_INSPECTION_OK**, 59.194 Dreiecke, 33.016 Vertices. | 1 Evidenz-JSON (Verify-Output) |
| `local-godot` | 1 | 1 | Echter Godot-Autotest 800×1280: **`passed: true`**. | 0 (Log unter gitignoriertem `work/`) |
| **Summe lokal** | **9** | **12** | **4 verwertbare Ergebnisse, 5 fehlgeschlagene/leere Läufe** | **1 Evidenz-Output, 0 Codeänderungen** |

## 2. Externe KI (DeepSeek V4.1 Flash über OpenCode – Koordination, Implementierung, Qualitätskontrolle)

- **Runden:** 3 visuelle Verbesserungszyklen (Runde 1: Targets/Sculpt/Texturen/Haar/Kleidung/Materialien; Runde 2: Dichte/Weichheit/Brauen/Körperziele/Wave-Amplitude; Runde 3: Haar-Schale/UV, Lächeln/Nase fein).
- **Läufe:** 3 Texturgenerierungen, 3 Blender-/GLB-Builds, 3 Godot-QC-/Autotest-Serien, 1 vollständige `tools/run_tests.sh`-Runde (Import, Autotest, Bust, Benchmark, Face-QC, Body-QC, GLB-/Blend-Inspektion, Master-Vergleiche, 16/16 Unittests), 1 finaler `render_stills`-Lauf.
- **Dateiänderungen extern:** 12 Quell-/Konfigurationsdateien (7 Blender-Module/-Daten, 3 Godot-Skripte, 1 Texturskript, 1 Testdatei), 6 generierte Texturen, Blend/GLB, Evidenzbilder und Dokumentation.
- **Grund für externen Implementierungsanteil:** Die drei lokalen Programmierläufe lieferten trotz vollständiger, dateibezogener Anweisungen keine Änderungen; die Koordination übernahm danach die Umsetzung und ließ die lokalen Agenten für Bilddiagnose und echte Godot-/Blender-Verifikation laufen.

## 3. Einordnung / Grenzen der Statistik

- Es wurden **keine Token-Meterstände** von LM Studio oder OpenCode exportiert; die Tabelle zählt Sitzungen, Aufrufe, verwertbare Ergebnisse, Dateien und Prüfläufe, keine geschätzten Tokens.
- Lokale Läufe waren kostenlos/lokal; es wurden keine kostenpflichtigen Dienste, Cloud-APIs oder zusätzlichen Kontingente genutzt.
- Die lokalen Agenten waren für kurze, klar begrenzte Bild-/Prüfaufgaben erfolgreich, für mehrdateilige Implementierungen mit den vorhandenen Werkzeugen in dieser Sitzung nicht zuverlässig.

## 4. Nachtrag Runde 4 (3D-Modell, 2026-12-16)

- **Ausführung:** Externer Hauptagent (DeepSeek V4.1 Flash über OpenCode) koordinierte und implementierte die Runde 4 selbst: Targets/Sculpt (`mpfb_targets.json`, `mpfb_identity.py`), Texturen (`prepare_mpfb_textures.py`), Haare (`mpfb_curly_hair.py`), Shorts-Fit (`build_mpfb_mateo.py`), drei komplette lokale Rebuilds (Texturen → Blender/GLB → Godot-QC/Tests → Vergleiche), Benchmark-Wiederholungen sowie Doku-/Testanpassung. **Keine lokalen LM-Studio-Agenten in Runde 4 eingesetzt** (keine parallelen Modellladungen, keine `data/`-/Secret-Zugriffe).
- **Unabhängige visuelle Prüfung:** `mateo-visual` (Subagent, keine Dateiänderungen) prüfte echte Renderings in zwei Durchläufen (Runde 4b und Nachprüfung 4c). Erstprüfung: „Bestanden mit Einschränkungen“ mit Shorts-Clipping; Nachprüfung: Clipping behoben, weiterhin „Bestanden mit Einschränkungen“ (Shorts-Silhouette, Tanktop-Träger, Haar-/Bartgrenzen, Mundinnenraum; keine fotorealistische Endabnahme).
- **Tests/Evidenz:** Die 16 `unittest`-Prüfungen, Godot-Autotest, Face-QC, Body-QC, GLB-/Blend-Inspektion und echte Renderings werden für den Stand mit **59.051 Dreiecken / 32.938 Vertices** ausgeführt; Benchmark-Ergebnisse sind wegen schwankender Host-Hintergrundlast (Microsoft Edge/OpenCode) im Testbericht/README gesondert dokumentiert.

## 5. Nachtrag Runde 5 (Referenzprojektion, Körperhaare, Frisur, 2026-12-17)

- **Ausführung:** Externer Hauptagent (DeepSeek V4.1 Flash über OpenCode) implementierte: erweitertes `head_uv_polys.json` (Eck-Weltkoordinaten), projizierte/beleuchtungsnormalisierte Referenz-Gesichtstextur, versteckter Brow-Platzhalter, 2048er-Hauttextur, final 32.000 Seeds/90.515 Körperhaarstriche mit Beinen/Achseln-/Brust-/Bauchlinien-/Schamfokus (nach Nutzerwunsch weiter erhöht), 461 Locken/1.759 Stränge und dunkle Wurzelkappe; mehrere echte lokale Rebuilds/Renderings/Tests.
- **Lokaler Agent:** `local-image-analysis` (LM Studio `qwen/qwen3.5-9b`, Server nach Start verfügbar, read-only) öffnete Referenz- und Modellbilder; Ergebnis war knapp und teils widersprüchlich (z. B. Beinbehaarung als „spärlich“ bezeichnet), daher nicht als Abnahme übernommen.
- **Unabhängige Prüfung:** `mateo-visual` prüfte Runde 5 und die finale Haar-/Bein-Nachjustierung (`visual_review.md`, Runde 5): **„Bestanden mit Einschränkungen“** als technischer MPFB2-Prototyp, keine fotorealistische Endabnahme. Verbleibende Kritik: Projektions-/Schattenkanten im Gesicht, blasse Textur-Brauen/starre Augen, teils fleckige Beinbehaarung, perückenartiger Haaransatz/Undercut, Loch am Hinterkopf.
- **Stand/Evidenz:** **76.241 Dreiecke / 43.358 Vertices**, 16/16 Unittests OK, echte Godot-/Blender-Renderings und Master-Vergleiche aktualisiert; Low-Poly-Budget auf < 120.000 Dreiecke angepasst (Identität vor Triangle-Sparsamkeit), Desktop-Benchmark 92,5 fps/p95 16,7 ms (9 Draw Calls, 75.891 Primitives).

## 6. Nachtrag Runde 6 (Shirtless-Modell, Arme-hinter-Kopf-Pose, mehr Beinhaare, 2026-12-17)

- **Ausführung:** Externer Hauptagent (DeepSeek V4.1 Flash über OpenCode) implementierte: dritte bestehende Action `ArmsBehindHead` (4,0 s Loop, Weltorientierungs-Solver, beide Arme hinter dem Kopf, Achseln sichtbar) in `mpfb_animations.py`; separaten Shirtless-Export `godot/assets/mateo_view_shirtless.glb` ohne `Mateo_TankTop`/Tank-Material in `build_mpfb_mateo.py`; neue Godot-QC-Szene `qc_shirtless.tscn` + `scripts/qc_shirtless.gd` mit neun echten 800×1280-Renderings (`shirtless_idle_*`, `shirtless_arms_behind_head_*`) und Kontaktbogen `contact_shirtless.png`; Erhöhung der Beinhaare auf 105.533 Striche aus 37.000 Seeds (Bein-/Gesamt-Boost, längere Haare); Tests/Verify auf drei Actions und Shirtless-GLB erweitert (17 Tests).
- **Unabhängige Prüfung:** `mateo-visual` (read-only) prüfte die neuen Shirtless-/ArmsBehindHead-Renderings; Ergebnis und verbleibende Einschränkungen sind in `visual_review.md` (Runde 6) dokumentiert.
- **Stand/Evidenz:** 17/17 Unittests OK, Godot-Autotest/Face-/Body-/Shirtless-QC, GLB-/Blend-Inspektion und echte Renderings aktualisiert.

## 7. Nachtrag Runde 7 (Natürlichkeits-Pass, 60-fps-Animationen, weichere Haare, 2026-12-17)

- **Ausführung:** Externer Hauptagent (DeepSeek V4.1 Flash über OpenCode) setzte um: feinere, einzeln gekrümmte Körperhaare (40.505 Striche aus 30.000 Seeds, weiche variable Länge/Richtung statt großer Patchflächen), weichere Gesichtsprojektion/Augen (Sättigung/Glanz reduziert), 537 Locken/2.001 Stränge mit wärmerem weicherem Haar-Glanz und mehr Ansatzlocken, Animationsabtastung und Projekt-`max_fps` auf **60 fps** erhöht, `Wave` auf 4,0 s mit langsamerem weich gefedertem Raise/Hold/Return (3 Wellen) umgestellt, Render-/Verify-/Tests auf 60 fps/4,0 s/80.543 Dreiecke angepasst.
- **Prüfung:** 17/17 Unittests OK, reale Godot-/Blender-Renderings und Kontaktbögen neu erzeugt; Desktop-Benchmark 185,2 fps/p95 8,20 ms (Hostlast-abhängig, keine Zielgeräte-Aussage). Kein erneuter unabhängiger `mateo-visual`-Lauf in Runde 7; die visuelle Einordnung verbleibt bei „Bestanden mit Einschränkungen“ aus Runde 6.

## 8. Nachtrag Runde 8 (Anatomie-/Gesichtsfeinschliff, 2026-12-17)

- **Ausführung:** Externer Hauptagent (DeepSeek V4.1 Flash über OpenCode): Schultern und Oberarme vollständig von Körperhaaren befreit (Boost 0, unklassifizierte Maskenpixel nicht mehr gesampelt), Achselhaare kürzer/feiner (7–15 px, überwiegend 2-px-Einzelhaare, Dichte 1,65); Gesicht stärker an `face_master.png` modelliert (breitere Wangen/Jawline, kürzere Kopfform, definiertere Nase, leicht schmalere Augen, kräftigere Referenz-Brauen/Augenkontrast, höhere Stirnlinie/Haarlinie), 656 Locken/2.401 Stränge mit stark abgesenkter Wurzelschale (Silhouette aus Locken statt Kappe), tieferer Seiten-/Nackenlinie, weicheren 3D-Lockenwellen und dunklerem wärmerem Glanz; aufgehellter Mundinnenraum für Mimik/Lippensynchronisation; finale 38.096 Körperhaarstriche aus 30.000 Seeds mit weichen Übergängen (Schultern/Oberarme haarfrei, Ellenbogen-Start, Brust nach oben ausgedünnt, feinere Achselhaare), 88.391 Dreiecke / 51.036 Vertices.
- **Evidenz/Prüfung:** 17/17 Unittests OK, echte Godot-/Blender-Renderings und Kontaktbögen neu erzeugt; Desktop-Benchmark 176,5 fps/p95 7,64 ms (9 Draw Calls, 80.400 Primitives). Kein erneuter unabhängiger `mateo-visual`-Lauf in Runde 8 (visuelle Einordnung weiterhin „Bestanden mit Einschränkungen“ aus Runde 6).
