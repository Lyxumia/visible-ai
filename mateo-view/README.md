# MATEO VIEW – MPFB2-3D-Prototyp mit individueller Gesichtsrekonstruktion und Mimik

Zentraler Projektordner: `~/Visible AI/mateo-view/`  
Stand: 2026-12-17 · Branch `opencode/dev` (lokal, nicht gepusht)  
Zielhardware: Android 13, RK3566, Mali-G52, 4 GB RAM, Porträt 800 × 1280, schwarzer Hintergrund.  
Die produktive Mateo-Installation, `data/`, `app/`, `web/` und die freigegebenen Referenzen wurden **nicht** verändert; die Referenzbilder dienen nur lesend als Vorlage. In Runde 5 wurde das genehmigte Gesichtsfoto (`face_master.png`) zusätzlich als beleuchtungsnormalisierte, abgeleitete Hauttextur auf die Front-UV-Insel projiziert (kein Rohbild im GLB).

> **Kurzstatus:** Aufbauend auf dem MPFB2-Modell (53-Bone-`game_engine`-Rig) wurden fünf Überarbeitungsrunden integriert: Gesichtstreue durch projizierte, beleuchtungsnormalisierte Referenz-Gesichtstextur ergänzend zum Identitäts-Sculpt v3, deutlich dichtere Körperbehaarung mit Fokus auf Beine, Achseln, Unterarme, Brust, Bauchlinie bis zum Nabel und Schamregion (Schultern/Oberarme entlastet), eine voluminösere, lockigere 3D-Frisur (Runde 9: 656 Locken/2.401 Stränge mit flacher dunkler Wurzelschicht, dunklerem wärmerem Glanz, tieferer Seiten-/Nackenlinie, weicheren Lockenwellen und sanfterem Ansatz), 2048er-Hauttextur sowie clippingfreie Shorts. **Runde 6–9:** Zusätzlich zum Hauptmodell mit Tanktop gibt es das separate **Shirtless-Modell** `godot/assets/mateo_view_shirtless.glb` (ohne `Mateo_TankTop`), die 4-s-Action **`ArmsBehindHead`** (Arme hinter dem Kopf, Achseln sichtbar) sowie neun Godot-QC-Renderings (`shirtless_idle_*`, `shirtless_arms_behind_head_*`, `contact_shirtless.png`). In Runde 7–9 wurden Körperhaare auf feine, einzelne, variabel gekrümmte Härchen umgestellt (38.096 Striche aus 30.000 Seeds; Schultern und Oberarme komplett haarfrei, weicher Übergang am Ellenbogen, Achselhaare feiner definiert, Brusthaar nach oben sanft ausgedünnt), das Gesicht stärker nach der Referenz modelliert (breitere Wangen/Kiefer, kürzere Kopfform, definiertere Nase, dunklere/klarere Brauen- und Augenpartie), die Frisur weicher/glänzender gestaltet und die Animationen auf **60 fps** sowie einen langsameren, weich gefederten `Wave` (4,0 s) umgestellt. Die Godot-Simulation läuft auf 800 × 1280 mit schwarzem Hintergrund, `Idle`/`Wave` plus `ArmsBehindHead`, Tastatur-/Touch-Auslösung, Laufzeit-Smile und Blinzeln. Zusätzlich zur Face-QC-Szene (`qc_face.tscn`, 800×800) und Ganzkörper-QC (`qc_body.tscn`, 800×1280) gibt es die Shirtless-/Pose-QC (`qc_shirtless.tscn`, 800×1280). **Der Stand bleibt ein ehrlicher, individuell überarbeiteter 3D-Prototyp – keine fotorealistische Identitätsrekonstruktion.** Ein RK3566-/Android-13-Lauf und ein APK stehen weiterhin aus.

---

## 1. Ergebnis auf einen Blick

| Bereich | Umsetzung |
|---|---|
| Modellbasis | **MPFB2 2.0.18** (MakeHuman für Blender), `game_engine`-Rig (53 Bones), **7 Meshes**, **8 Materialien**, **88.391 Dreiecke**, 51.036 Vertices im Blend (1,845 m Körpergröße) |
| Individuelle Gesichtsform | 85 MPFB-Detail-Targets (plus Makro) mit nachgeschärftem Körper-/Gesichtsprofil sowie lokales Vertex-Sculpting v3 (`mpfb_identity.py`): gehoodete Almond-Augenöffnung, schmalere/definiertere Nase mit leicht angehobener Spitze, vollere aber schmalere Lippen mit angehobenen Mundwinkeln, ausgewogenere Wangen, sanft verjüngter Kieferwinkel, Jochbögen, Kinn, Schläfen. **Runde 5:** Genehmigtes Referenz-Gesichtsfoto wird nur lesend als beleuchtungsnormalisierte, abgeleitete Hauttextur auf die Front-UV-Insel projiziert; kein Rohbild im GLB. 5.401 Kopfvertices, max. 3,07 mm Verschiebung |
| Shape-Key-Transfer | Das mitgelieferte Shape-Key-Skript wurde an die echte MPFB-Topologie angepasst (`transfer_identity_shape.py`): prüft Vertex-/Polygon-/Edge-/Loop-Topologie, UV-Layer und Polygon-Indizes, überschreibt keine vorhandenen Keys; erzeugt `identity_mateo` (Standardwert 1,0) aus dem gesculpteten Duplikat `Mateo_Body_EDIT` |
| Mimik-Shape-Keys | `blink_L`, `blink_R`, `smile_L`, `smile_R`, `brow_up_L`, `brow_up_R`, `jaw_open`, `mouth_wide`, `mouth_round` auf `Mateo_Body`; `brow_up_L/R` zusätzlich auf `Mateo_Brows`. Godot nutzt Smile (0,75 im Idle, 0,90 beim Winken) und periodisches Blinzeln; alle 9 Körper-Keys + 2 Brauen-Keys sind im Mimikbogen dokumentiert |
| Mundinnenraum | Verdecktes `Mateo_Mouth`-Panel mit prozedural gemaltem Mundinnenraum (Zähne, Zunge, Rachen) wird erst durch `jaw_open` sichtbar; Lippenspaltenmaske bei z ≈ 1,6645, keine Fotomaske |
| Teint/Bart | `skin_tan_hairy.png` (2048², Runde 5): gold-oliv-mediterraner Hautton, projizierte Referenz-Gesichtsdetails (Augenbrauen, Bart, Stoppeln, Poren, Lippen) mit Beleuchtungsnormalisierung, zusätzlich 38.096 feine, einzeln gekrümmte Körperhaarstriche aus 30.000 Seeds mit variabler Länge/Wuchsrichtung und weichen Übergängen für Beine/Achseln/Unterarme/Brust/Bauchlinie/Schamregion; **Schultern und Oberarme komplett haarfrei mit weichem Unterarm-Start am Ellenbogen**, Achselhaare feiner/kürzer definiert, Brusthaar über den unteren/zentralen Pecs dichter und nach oben zum Schlüsselbein sanft ausgedünnt, Saumfade an Knöcheln/Knien; 1024²-Roughness-Map (keine Haut-Normalmap, s. u.) |
| Augen/Brauen | Eigene prozedurale dunkelbraune Iris auf runden MPFB-Sklera (kein Foto); sichtbare Brauen kommen aus der projizierten Referenz-Hauttextur. Das riggte `Mateo_Brows`-Mesh bleibt für Shape-Key-/API-Kompatibilität unsichtbar im Kopf; die frühere prozedurale `eyebrow_dark.png` bleibt als Fallback/Testtextur erhalten. |
| Frisur | **Opaque 3D-Stranggeometrie** (`mpfb_curly_hair.py`): 656 Locken mit 2.401 dünnen Strangröhren (55.107 Dreiecke inkl. 1.188 Dreiecke Kopfhautschale), dunkle matte Wurzelschicht `M_Hair_Base`, weicherer warmer Strangglanz (`hair_strands.png`), höhere/unregelmäßigere Haarlinie und mehr Ansatzlocken, **keine Alpha-Karten, kein `short02`** |
| Körper/Kleidung | Athletisch-kräftigerer MPFB-Körper (Muskel-Target 0,74, kräftigere Schultern/Arme/Beine/Rumpf-Targets), warmweißes geripptes Tanktop (Elvaerwyn, CC-BY, auf 4.600 Dreiecke reduziert) mit radial angepasstem Torso-Band (8,5 mm Körperabstand, 6,5 mm über der Hose, bis in den oberen Brustbereich geglättet) – die große Bauchnabel-Falte und Durchdringungen sind entfernt, Ausschnitt/Träger bleiben original; cremefarbene, lockerere Mid-Thigh-Shorts (Elvaerwyn, CC-BY, gekürzt/verjüngt/umgefärbt, 964 Dreiecke, clippingfrei über den Oberschenkeln, hem_taper 0,08, slim factor 0,82) |
| Animationen | `Idle` 8,0 s Loop (Atmung, Gewichtsverlagerung, Kopf/Arme), `Wave` 4,0 s (weich gefederter Raise/Hold/Return mit drei seitlichen Wellen, linker Arm ~75° abduziert, Handfläche zum Betrachter, 28° Hand-Sweep / 7° Unterarm-Begleitswing; rechter Arm entspannt), `ArmsBehindHead` 4,0 s Loop (Arme hinter dem Kopf, Ellbogen nach außen, Achseln sichtbar; sanfte Atmung); **60 fps** Animationsabtastung; **keine** zusätzlichen Shape-Animationen im GLB |
| Godot-Szene | `godot/main.tscn`, Godot 4.7.2, GL Compatibility, 800 × 1280, schwarz, 60-fps-Limit, 4 schattenlose Directional-Lights; Laufzeit-Smile/Blinzeln; Alpha-Scissor nur für Brauen |
| QC-Szenen | `godot/qc_face.tscn` (separater warmer neutraler Studio-Hintergrund, 800 × 800, 15 Aufnahmen inkl. 3/4 und Profil) und `godot/qc_body.tscn` (800 × 1280, front/3/4/seite/back); direkte Master-Vergleiche für Gesicht und Ganzkörper |
| Benchmark (Desktop, kein Zielgerät) | Finaler Lauf auf Apple M3: **239,4 fps** Durchsatz, 1.437 Frames in 6,00 s, 4,18 ms Ø, Median 3,86 ms, p95 5,61 ms, p99 6,05 ms, Min/Max 3,41/7,74 ms, **9 Draw Calls**, 59.024 Primitives, ca. 45,4 MB Textur-/ 59,4 MB Videospeicher (`evidence/godot/benchmark.json`). Frühere Läufe unter zwischenzeitlicher Host-Hintergrundlast lagen teils bei 24–75 fps/p95 bis 132 ms. Nur Desktop-Reservehinweis, **keine** Zielgeräte-Aussage |
| Tests | 16 `unittest`-Prüfungen + Godot-Autotest + Face-QC + Body-QC + GLB-/Blend-Inspektion (siehe `evidence/reports/test_output.txt`) |

### Wichtigste ehrliche Grenzen
- **Identität:** In Runde 4 wurden Nase (schmaler, definierter, weniger hängend), Augen (leicht geöffnet, hooded, dunklere braune Iris), Lippen (voller, schmaler, angehobene Mundwinkel), Brauen (kräftiger/länger, natürlicher Bogen), Wangen/Kiefer (ausbalanciert), Haut/Bart/Körperhaar sowie der athletische Körper sichtbar weiter an die Referenzen angenähert. Es bleibt aber **kein fotorealistischer Scan**: Brauen wirken weiter als grafische Bänder, der Blick etwas starr, die Wangenpartie beim Lächeln mit harter diagonaler Schattierungskante, die Haut glatter als die Master-Fotografie; die Silhouette ist kräftiger, aber weiterhin weniger definiert als der Master.
- **Haare:** Die frühere sichtbare „Stirnband“-Kappe ist durch die texturierte Trägerschicht, die höhere/offenere Stirnlinie, tiefere Nackenlinie, mehr Volumen und rundere Locken reduziert; im Profil/Hinterkopf wirkt die Frisur aber weiterhin wie eine kompakte Kappe mit Undercut, es bleiben geometrische Strähnen mit teils sichtbarer Trägerschicht/Kopfhaut-Blinkern in Lücken statt weicher fotorealistischer Locken. Rein opake Geometrie ersetzt keine fotorealistische Haar-Simulation.
- **Bart/Körperhaar:** Einzelne Stoppeln und kräftige, feinere Arm-/Bein-/Achselhaare sind sichtbar und laufen weicher aus; der Schnurrbart bleibt heller/dünner als der volle Schnurrbart der Referenz, und auf Distanz bleibt es Textur ohne echtes Haar-Shading.
- **Mimik:** Funktionierende Shape Keys, aber kein vollständiges FACS-/Visem-System; `jaw_open` ist eine stilisierte Mundöffnung mit sichtbaren oberen Zähnen (Mundinnenraum wirkt dunkel/undifferenziert), keine anatomisch perfekte Kieferrotation.
- **Körper/Kleidung:** Keine Cloth-Simulation; das Tanktop sitzt faltenfrei und clippingfrei, wirkt aber im Brustbereich leicht beulig/flächig und die Träger stehen an den Schultern minimal ab. Die Shorts sind seit Runde 4 lockerer und clippingfrei, wölben sich an den äußeren Oberschenkeln aber noch leicht ballon-/reithosenartig und liegen im Schritt eng an; ohne Bund/Nahtdetails.
- **Zielgerät/APK:** Kein RK3566-/Android-13-Test, keine Exportvorlagen/Android-SDK/adb; Desktop-FPS belegen keine Zielgeräte-FPS. Keine Schatten/SSAO im Spiel (Compatibility, Mobilfokus).
- **Haut-Normalmap:** wurde getestet und verworfen, weil sie in Godot 4.7 Compatibility mit den Morph-Targets dunkle Dreiecks-/Punktartefakte an UV-Nähten erzeugte; die Roughness-Map bleibt als Daten-Textur aktiv.

---

## 2. Installation, Assets und Lizenzen

Lokal in Blenders Benutzerprofil installiert (nicht im Repo): **MPFB2 2.0.18** (`bl_ext.user_default.mpfb`, GPL-3.0-or-later) sowie die Packs **makehuman_system_assets** (CC0), **shirts03** (CC-BY, Elvaerwyn) und **pants03** (CC-BY, Elvaerwyn). Reproduzierbar über `./tools/install_mpfb.sh`. Zusätzlich getestete Haar-Packs (`hair01`/`hair03`) wurden nicht übernommen und aus dem MPFB-Datenverzeichnis entfernt. Details: `THIRD_PARTY_NOTICES.md`.

**Gesichtsrekonstruktion:** DECA wurde wegen nicht-kommerzieller Single-User-Lizenz, fehlender FLAME-2020-Registrierung und inkompatibler Alt-Abhängigkeiten nicht ausgeführt. 3DDFA_V2 (Code MIT, BFM-Modell akademisch/nicht-kommerziell) wurde lokal isoliert als reine 3D-Form-/Tiefenreferenz getestet; **keine** BFM-Gewichte, kein Mesh/OBJ, keine Tiefenkarten und keine Referenzpixel wurden übernommen. Die Apple-Vision-Proportionsanalyse der Referenz und des finalen Modells steht in `evidence/agents/face_recon/`; die zweite Gesichtsrunde ist im dortigen Kontext bzw. in `evidence/agents/README.md` zusammengefasst. Details zu Lizenzen und Grenzen: `THIRD_PARTY_NOTICES.md`, `evidence/agents/face_recon/README.md`.

---

## 3. Schnellstart und Reproduktion

```bash
cd ~/Visible\ AI/mateo-view
./tools/run_demo.sh        # interaktive Godot-Simulation (800×1280, schwarz, 60-fps-Limit)
./tools/run_tests.sh       # Import, Autotest, Bust, Benchmark, Face-QC, Body-QC, Inspektionen, unittests
./tools/rebuild_all.sh     # Texturen -> MPFB2-Modell/Shape Keys/Haare/GLB -> Blender-Stills -> Tests -> Sheets
```

Voraussetzungen: MPFB2 + genannte Packs (s. o.), Godot 4.7.2, Blender 5.3, Python-Umgebung mit `numpy`, `Pillow`, `opencv-python` (vorhandene `.venv`). `head_uv_polys.json` und `body_hair_map.json` werden mit `tools/export_uv_polys.py` bzw. `tools/export_body_hair_map.py` aus dem Blend exportiert (im Repo enthalten, damit die Texturen reproduzierbar bleiben).

---

## 4. Projektstruktur (ein zentraler Ordner)

```
mateo-view/
├── README.md · THIRD_PARTY_NOTICES.md
├── assets/mpfb_textures/            # 12 finale Texturen (Haut, Bart, Körperhaarmaske, Roughness, Augen, Brauen, Haar, Mund, Stoffe)
├── blender/
│   ├── build_mpfb_mateo.py          # MPFB2-Pipeline: Mensch, Targets, Rig, Identität, Shape Keys, Haare, Tankfit, Materialien, GLB
│   ├── mpfb_targets.json            # finaler Morph-Targetsatz (Makro + 85 Detail-Targets)
│   ├── mpfb_identity.py             # Identitäts-Sculpting v3 + prozedurale Brauenbänder
│   ├── transfer_identity_shape.py   # angepasstes, topologiegeprüftes Shape-Key-Transfer-Skript
│   ├── mpfb_face_shapes.py          # 9 Mimik-Keys + verborgener Mundinnenraum
│   ├── mpfb_curly_hair.py           # opake 3D-Stranglocken + texturierte Kopfhautschale (kein Alpha)
│   ├── mpfb_animations.py           # Idle-/Wave-Solver (Weltorientierungen für Wave, korrigierter rechter Arm)
│   ├── render_stills.py             # 11 EEVEE-Verifikationsstills
│   └── mateo_view.blend             # bearbeitbares Modell mit Rig, Shape Keys, Actions, Studio (gepackte Texturen)
├── godot/
│   ├── project.godot · main.tscn · qc_face.tscn · qc_body.tscn · export_presets.cfg
│   ├── scripts/main.gd              # schwarze Spielszene, Materialien, Input, Smile/Blinzeln, Test-Hooks
│   ├── qc_shirtless.tscn · scripts/qc_shirtless.gd  # Shirtless-/ArmsBehindHead-QC (9 Aufnahmen + Report)
│   ├── scripts/qc_face.gd           # separate warme Face-QC-Szene (15 Aufnahmen + Report)
│   ├── scripts/qc_body.gd           # separate Ganzkörper-QC-Szene (front/3/4/seite/back + Report)
│   ├── assets/mateo_view.glb        # ca. 16,8 MB, 53 Joints, 10 Shape-Targets (Body) + 2 (Brows), Idle/Wave/ArmsBehindHead
│   └── assets/mateo_view_shirtless.glb  # ca. 15,6 MB, ohne Mateo_TankTop, gleiche Actions
├── tools/
│   ├── install_mpfb.sh · rebuild_all.sh · run_tests.sh · run_demo.sh
│   ├── prepare_mpfb_textures.py · export_uv_polys.py · head_uv_polys.json
│   ├── export_body_hair_map.py · body_hair_map.json
│   ├── verify_glb.py · verify_blend.py · make_face_compare.py · make_fullbody_compare.py · make_contact_sheets.py
├── tests/test_project.py            # 16 unittest-Prüfungen
├── evidence/
│   ├── godot/                       # Spiel-Screenshots (800×1280 schwarz), Face-QC (800×800), Body-QC (800×1280), JSONs, Sheets
│   ├── renders/                     # 11 Blender-EEVEE-Stills (800×1280) + Kontaktbogen
│   ├── reports/                     # build_meta, Inspektionen, test_output, Master-Vergleiche, visual_review
│   └── agents/                      # face_recon, modeling, texturing, rigging, hair
└── work/                            # temporäre Logs/Arbeitsstände (gitignoriert, nicht Teil der Übergabe)
```

---

## 5. Modell, Identität und Mimik im Detail

### 5.1 Vom MPFB-Grundkörper zur individuellen Form
- Makro: `gender 1.0`, `age 0.46`, `muscle 0.74`, `weight 0.35`, `height 0.62`, `proportions 0.12`, `race` 87 % caucasian / 10 % african / 3 % asian.
- Detail-Targets: 85 MPFB-Ziele; u. a. Kinn/Jochbögen/Wangen, Nase (greek, Breite, Länge, Flaring), Mund/Lippen, Augen, Hals, Schultern, Arme, Beine, Rumpf. In der zweiten Runde wurden Körperziele für Schultern, Arme, Beine und Rumpf sowie Gesichtsziele für Augen, Nase, Lippen, Wangen und Kiefer nachgeschärft; in Runde 4 wurden Nase (weniger breit/voluminös, leicht angehobene Spitze), Augen (0,15 Öffnung, moderater Hood), Lippen (schmaler, voller, Mundwinkel 0,30), Wangen/Kiefer ausbalanciert sowie Schulterabstand 0,60, Oberarm-/Rücken-/Brust-/Beinmuskelziele weiter erhöht; die Kopfproportionen (Höhe/Proportionen) blieben konsistent, damit die Koordinaten der Mimik-/Sculpt-Felder erhalten bleiben.
- **Individuelles Sculpting** (`mpfb_identity.py`, v3: 5.401 Kopfvertices, max. 3,07 mm Verschiebung): gehoodete Almond-Augenöffnung mit moderater Oberlid-Abdeckung, definierte/schmalere Nase mit angehobener Spitze, natürlichere Lippen voller/schmaler mit angehobenen Mundwinkeln, ausgewogenere bukkale Wangen, definierte Jochbögen, sanft verjüngter Gonion mit leichter Bigonial-Erweiterung, Kinn, Schläfen, Brauenwulst. Das geschieht auf einem Duplikat `Mateo_Body_EDIT`; `transfer_identity_shape.py` validiert die Topologie und legt `identity_mateo` (Standard 1,0) auf dem MPFB-Body an.
- **Referenzprojektion (Runde 5):** `prepare_mpfb_textures.py` liest `assets/avatar/mateo_v2/face_master.png` nur lesend und projiziert eine beleuchtungsnormalisierte, abgeleitete Gesichtstextur per exakter Polygon-UV-Zuordnung (`head_uv_polys.json` mit Eck-Weltkoordinaten) auf die Front-UV-Insel. Das Rohfoto wird nicht ins Repo kopiert und nicht ins GLB eingebettet; `build_mpfb_mateo.py` lädt keine Referenzdatei. Projektionskanten und Schattenreste bleiben als visuelle Grenze dokumentiert.
- **Einordnung der Face2-Messung:** Die Apple-Vision-Messung der Godot-Face-QC-Pipeline (IPD-normiert) aus Runde 2 ergab eine Augenöffnung von 0,1268→0,1081 (Master 0,1054), Lippenhöhe/Mundbreite 0,3944→0,2943 (Master 0,2818), Lächeln-Winkelhebung 0,0303→0,0675 (Master 0,0656) und Nase Brücke→Spitze 0,4168→0,4494 (Master 0,4591). In Runde 4 wurden Nase, Augen, Lippen, Brauen, Kiefer, Haut, Bart, Körperhaar, Haare und Shorts erneut verändert; **diese Runde 4 wurde nicht erneut per Apple Vision vermessen** – die Aussagen dazu stützen sich auf echte Godot-/Blender-Renderings, direkte Master-Vergleiche und die unabhängige visuelle Prüfung (`evidence/reports/visual_review.md`).

### 5.2 Shape Keys / Facial Animation
- `Mateo_Body`: `identity_mateo` (1,0) plus `blink_L/R`, `smile_L/R`, `brow_up_L/R`, `jaw_open`, `mouth_wide`, `mouth_round` (Standard 0).
- `Mateo_Brows`: `brow_up_L/R` (folgen der Brauenbewegung des Körpers).
- Alle Mimik-Keys sind relativ zur Basis definiert; mit aktivem `identity_mateo` ergibt sich `Basis + Identitätsdelta + Mimikdelta`.
- **Blinzeln** bewegt das Oberlid über den Augapfel und hebt das Unterlid leicht an; getestet in Godot (`front_blink`, `front_wink_L`, `smile_blink`). **Lächeln** hebt Mundwinkel, Wangen und Unterlider (Winkelhebung 6,5 mm). **`jaw_open`** öffnet den Mund und legt den verborgenen Mundinnenraum mit oberen Zähnen frei; `mouth_wide`/`mouth_round` formen die Lippen für spätere Lippensynchronisation. Der finale Stand ist in `evidence/godot/face_expression_sheet.png` dokumentiert.
- Laufzeit in `main.gd`: Smile startet bei 0,75 (0,85 beim Winken), alle 3–5 s ein kurzer Blinzelimpuls im Idle; `identity_mateo` wird explizit auf 1,0 gesetzt. Der Autotest prüft die Shape-Namen und die Rückkehr zu Idle.

### 5.3 Haare, Augen, Brauen, Bart, Haut
- **Haare:** `mpfb_curly_hair.py` erzeugt deterministisch (Seed 17) eine niedrige dunkle Wurzelschicht (`M_Hair_Base`) und **656 Locken / 2.401 Strangröhren** (55.107 Dreiecke inkl. 1.188 Schalendreiecken). Runde 9/10 senkten die Wurzelschale stark ab (Silhouette kommt aus den Locken, nicht mehr aus einer Kappe), vertieften Seiten-/Nackenlinie, verstärkten Lockenwellen/3D-Wicklung, dickere weichere Strangcluster und dunkleren wärmeren Glanz (`hair_strands.png`); im Nahbild bleiben es geometrische Strähnen statt fotorealistischer Haar-Simulation.
- **Augen:** prozedurale dunkelbraune Iris mit Pupille/Limbalring auf MPFB-Sklera (`eyes_brown.png`), unveränderte runde MPFB-Augäpfel; Laufzeitmaterial glänzend (Roughness 0,12, Specular 0,66).
- **Brauen:** sichtbare Brauen sind Teil der projizierten Referenz-Hauttextur; `Mateo_Brows` bleibt als unsichtbarer, geriggter Platzhalter für Shape-Key-/API-Kompatibilität im Kopf. Die prozedurale `eyebrow_dark.png` (900 Härchenstriche) bleibt als Fallback erhalten.
- **Bart/Haut:** `skin_tan_hairy.png` (2048²) kombiniert Runde-4-Hautton/Stoppelmaske mit der beleuchtungsnormalisierten Referenz-Gesichtsprojektion und 38.096 feinen, einzeln gekrümmten Körperhaarstrichen aus 30.000 Seeds (variabel in Länge, Wuchsrichtung und Kräuselung; Beine/Achseln/Unterarme, Brust, zentrale Bauchlinie bis zum Bauchnabel und Schamregion; Schultern/Oberarme komplett haarfrei mit weichem Ellenbogen-Übergang; Brust oben/außen sanft ausgedünnt; weiche Masken-/Boost-Übergänge). `skin_roughness.png` bleibt als Daten-Textur aktiv; eine Haut-Normalmap wurde wegen Godot-Morph-Artefakten entfernt. Die 2048²-Basis `skin_tan.png` und `skin_hair_mask.png` sind Offline-Zwischenprodukte.
- **Mund:** `Mateo_Mouth` (247 Vertices/432 Dreiecke) liegt hinter den geschlossenen Lippen und nutzt `mouth_interior.png` (Zähne, Zunge, Rachen). Die `jaw_open`-Maske sitzt auf der tatsächlichen Lippenspalte (z ≈ 1,6645) und trennt Ober-/Unterlippe mit sichtbaren oberen Zähnen.

### 5.4 Rig, Gewichte, Kleidung
- `game_engine`-Rig mit 53 Bones; A-Pose in entspannte Arme-hängen-Ruhepose gebacken.
- Gewichte auf maximal 4 Einflüsse begrenzt, auf Summe 1,0 normalisiert; 0 ungewichtete Vertices, 0 ungültige Gruppen (Blend- und GLB-Inspektion).
- Tanktop: MPFB `Elvs male athletic tank1` (Elvaerwyn, CC-BY), per Decimate 112.004 → 4.600 Dreiecke; anschließend radiales Torso-Band-Fit (`fit_tank_torso`, 16 Glättungsiterationen bis z≈1,29): der Bereich zwischen Saum und oberem Brustbereich wird auf eine glatte Hülle mit 8,5 mm Körperabstand (6,5 mm über der Shorts-Waist) projiziert, geglättet und nachgeklemmt; Ausschnitt, Träger und Armausschnitte bleiben unverändert. Dadurch verschwindet die große horizontale Bauchnabel-Falte vollständig, ohne Hautlücken oder Durchdringungen; die Träger stehen an den Schultern weiterhin minimal ab (dokumentierte Grenze).
- Shorts: MPFB `Elvs male swim shorts1` (Elvaerwyn, CC-BY), auf Mid-Thigh gekürzt (`length_scale 0.72`), deutlich weniger radiales Wachstum (`radial_grow 0.005`) und stärkere Saumverjüngung (16 %) für eine geradere, weniger glockige Silhouette, verdeckte Oberschenkel um 13 % verschmälert, eigene Creme-Textur/Normalmap (Kontrast abgeschwächt).

### 5.5 Meshes (Blend)
| Mesh | Vertices | Dreiecke | Material(ien) |
|---|---:|---:|---|
| `Mateo_Body` | 13.380 | 26.756 | `M_Body_Skin` |
| `Mateo_Brows` | 248 | 360 | `M_Eyebrows` |
| `Mateo_Eyes` | 96 | 172 | `M_Eyes` |
| `Mateo_Mouth` | 247 | 432 | `M_Mouth` |
| `Mateo_Hair` | 33.579 | 55.107 | `M_Hair`, `M_Hair_Base` |
| `Mateo_TankTop` | 2.969 | 4.600 | `M_TankTop` |
| `Mateo_Shorts` | 517 | 964 | `M_Shorts` |
| **Gesamt** | **51.036** | **88.391** | **8 Materialien** |

---

## 6. Godot-Simulation, Beleuchtung und FYD-09-Optimierung

- **Spielszene `main.tscn`:** 800 × 1280, schwarzer Hintergrund, 60-fps-Limit, `gl_compatibility`, MSAA/FXAA aus, keine Schatten/Reflexionen/Post-Effekte außer AgX. Vier schattenlose Directional-Lights: starker warmer Key von links vorn/oben (`energy 2,05`, Specular 0,78), weicher kühler Fill (0,26), warmer/kühler Rim (1,35/0,38), Ambient 0,15. Steuerung: `LEERTASTE`, `ENTER`, `W`, Linksklick/Touch → `Wave`; danach Crossfade zu `Idle`.
- **Materialien zur Laufzeit:** `M_Body_Skin` (Roughness-Map, Specular 0,34, warmer Tint), `M_Eyes` (Roughness 0,12, Specular 0,66), `M_Eyebrows` (Alpha-Scissor, im Shirtless-Body unsichtbarer Platzhalter), `M_Hair` opak (Roughness 0,62, Specular 0,22), `M_Hair_Base` opak/matt (dunkle Wurzelschicht), `M_Mouth` opak, `M_TankTop`/`M_Shorts` doppelseitig mit Normalmap (im Shirtless-GLB nur Shorts). Keine transparenten Haarflächen.
- **Varianten/Runde 6:** `mateo_view.glb` enthält weiterhin alle 7 Meshes (mit Tanktop); `mateo_view_shirtless.glb` enthält dieselbe Rig-/Mesh-Basis ohne `Mateo_TankTop` und ohne Tank-Material/-Texturen. Beide enthalten die Actions `Idle`, `Wave`, `ArmsBehindHead`; das Hauptspiel nutzt weiterhin `Idle`/`Wave`. Die `qc_shirtless.tscn` rendert Shirtless-Idle (front/3/4/seite/back) und `ArmsBehindHead` (front/3/4/seite/Upper-Body-Front/Upper-Body-3/4) in `evidence/godot/shirtless_*.png` plus `contact_shirtless.png`.
- **Speicher/Geometrie:** 10 eingebettete Texturen (max. 2048²; Haut auf 2048², Haar 512²), Haupt-GLB ca. 17,3 MB, Shirtless-GLB ca. 16,1 MB, Blend ca. 13,4 MB, 88.391 Dreiecke (Hauptmodell), 53 Bones, 10+2 Morph-Targets, drei Animationen `Idle`/`Wave`/`ArmsBehindHead` (60 fps, 159 Kanäle je Action; Low-Poly-Budgettest auf < 120.000 Dreiecke angehoben, AGENTS-Priorität Identität vor Triangle-Sparsamkeit).
- **Android-Preset:** `godot/export_presets.cfg` (`ai.visible.mateoview`, `arm64-v8a`, minSdk 33/Android 13, targetSdk 35, Porträt, immersiv, keine Netzwerkberechtigungen).
- **Desktop-Benchmark (`evidence/godot/benchmark.json`, Apple M3, Godot 4.7.2, 800×1280, Vsync aus):** Der finale Lauf erreichte **173,8 fps** Durchsatz (1.043 Frames, p95 8,04 ms, 9 Draw Calls, 80.373 Primitives). Frühere Läufe unter Host-Hintergrundlast (Microsoft Edge/OpenCode/Systemdienste) schwankten teils deutlich (bis ~29,5 fps/p95 67 ms); die p95-Schwelle des Desktop-Tests kann unter Hostlast gerissen werden und ist dann als Umgebungs-/Lastgrenze zu dokumentieren. Das belegt Desktop-Reserve, **nicht** 60 fps auf RK3566/Mali-G52 (Zielgerät weiterhin ungemessen; dort ggf. 30-fps-Limit sinnvoll).

---

## 7. Tests, QC und Agenten

- **Autotest (`evidence/godot/autotest.json`):** echte Space-/Enter-Events, 800×1280, schwarze Ecken, beide Wellen beendet → Idle, `passed: true`, 8 Materialien, 10 Face-Shape-Namen erkannt.
- **Face-QC (`godot/qc_face.tscn`):** warme neutrale Studio-Szene (nur für die interne Beurteilung, nicht die Spielszene), 800×800, 15 Aufnahmen; Report `evidence/godot/faceqc_report.json`. `evidence/reports/face_compare_master_vs_model.png` zeigt Master, Modell-Lächeln, Modell-neutral und 3/4 in gleicher Gesichtsgröße; `evidence/godot/face_expression_sheet.png` alle Mimikformen.
- **Body-QC (`godot/qc_body.tscn`):** getrennte neutrale Ganzkörper-Studio-Szene, 800×1280, front/3/4/seite/back; Report `evidence/godot/bodyqc_report.json`. `evidence/reports/character_compare_fullbody.png` stellt Master `base_standing.jpg` und Godot-Idle-Laufzeitbild auf gleiche Körperhöhe; `evidence/godot/body_*.png` zeigen die vier Ansichten.
- **Inspektionen:** `evidence/reports/blend_inspection.json` (7 Meshes, 53 Bones, Shape Keys, 0 Gewichtsfehler, max. 4 Einflüsse, alle Texturen gepackt) und `evidence/reports/glb_inspection.json` (7 Meshes, 8 Materialien, 10 eingebettete Bilder, Morph-Targets/Default-Gewichte, Idle 8 s/Wave 4,0 s/ArmsBehindHead 4,0 s, keine externen URIs) – beide `passed: true`; das Shirtless-GLB wird per Test auf fehlendes `Mateo_TankTop`/`M_TankTop` und alle drei Actions geprüft.
- **Unittests:** 17 Prüfungen in `tests/test_project.py` (Dateien/Stale-Bereinigung, MPFB-Nutzung/genehmigte Referenzprojektion, Shape-Key-Adaption, Textursatz, Projektkonfiguration, Godot-Skripte, Blend-/GLB-Inspektion, Autotest, schwarze Screenshots, Bust, Face-QC/Shape-Differenzen, Body-QC/Vergleich, Shirtless-/ArmsBehindHead-Captures, Benchmark, Blender-Renders, dokumentierte Grenzen).
- **Spezialisierte Agenten:** Gesichtsrekonstruktion/Lizenzprüfung (`evidence/agents/face_recon/`), Modellierung (`modeling/`), Texturierung (`texturing/`), Rigging (`rigging/`), Haar-Zwischenstände (`hair/`) und unabhängige visuelle Qualitätskontrolle (`evidence/reports/visual_review.md`). In der zweiten Runde lieferten spezialisierte Agenten Anatomie-Target-Vorschläge, Face-v2-Sculpt/Shapes, Textur-/Haar-Masken sowie einen Wave-Solver v2; verworfene Vorschläge (u. a. zerrissene Tank-/Shorts-Varianten und ein zu dünner Haar-v3-Zwischenstand) wurden nicht übernommen. In der dritten Runde wurden zusätzlich die lokalen Qwen3.5-9B-Agenten (`local-image-analysis`, `local-blender`, `local-godot`, `local-programming`) über LM Studio eingesetzt; die Bilddiagnose und die Godot-/Blend-Verifikation lieferten verwertbare Beiträge, während die lokalen Programmierläufe keine Dateiänderungen produzierten. In Runde 4 implementierte der externe Hauptagent (DeepSeek V4.1 Flash) die Änderungen an Targets/Sculpt, Texturen, Haaren und Shorts-Fit selbst und ließ drei echte lokale Rebuilds, Renderings, Tests und die unabhängige `mateo-visual`-Prüfung (Erst- und Nachprüfung, Ergebnis „Bestanden mit Einschränkungen“) laufen; Details in `evidence/reports/visual_review.md`, Abschnitt 10 und `evidence/reports/ai_usage_stats.md`.

---

## 8. Offene Punkte und Grenzen (ehrlich)

Nicht umgesetzte oder nicht geprüfte Punkte bleiben hier offen dokumentiert; technische Tests und Desktop-Renderings ersetzen keine visuelle Master-Abnahme oder Geräteprüfung.

1. **Kein Zielgerätetest / kein APK:** RK3566/Android 13, Touch, reale 30 fps, Speicher und Erwärmung sind ungemessen; Exportvorlagen/Android-SDK/adb fehlen lokal (`evidence/reports/android_export_attempt.txt`).
2. **Identität:** Gesichtsform, Augen, Brauen, Lippen, Bart, Hautdetail und Frisur weichen weiterhin sichtbar vom Master ab – in Runde 4 wurden Nase, Augen, Lippen, Brauen, Wangen/Kiefer, Haut, Bart und Körperhaar sowie der athletische Körper deutlich angenähert; die finale Version ist individueller und typnäher als der generische MPFB-Kopf, aber kein fotorealistischer Scan. Die Vision-/3DDFA-Zahlen aus Runde 2 und die neuen direkten Bildvergleiche/Runde-4-Review sind dokumentiert.
3. **Haare:** Rein geometrische 3D-Stränge ohne Alpha – auf Spielbildschirm-Größe als dunkle Lockenmasse mit Fransen lesbar; im Nahbild gröber/kompakter als die weichen Locken des Masters, im Profil weiter als kompakte Kappe mit Undercut empfunden, kurze Seiten wirken wie ein tapering Schnitt, tiefe Lücken können die Trägerschicht/Kopfhaut zeigen. Keine echte Locken-Rekonstruktion.
4. **Mimik/Lippensynchronisation:** Shape Keys für Blinzeln, Lächeln, Brauen, Kiefer und Mundformen sind vorhanden und getestet; sie sind nicht an TTS/Phoneme gekoppelt, und `jaw_open` ist eine vereinfachte Mundöffnung ohne Zahn-Unterkiefer-Animation.
5. **Kleidung/Shading:** Keine Cloth-Simulation; das Tanktop ist faltenfrei angepasst, wirkt aber glatt/flächig und die Träger stehen an den Schultern leicht ab (feine Nahtlinie am hinteren Armausschnitt). Die Shorts sind nach Runde 4 clippingfrei, wölben sich an den äußeren Oberschenkeln aber noch leicht ballonartig und liegen im Schritt eng an. Keine Schatten/SSAO im Spiel (flachere Wirkung als Offline-Render); Haut-Normalmap wegen Godot-Morph-Artefakten entfernt.
6. **Benchmark-Aussage:** Die Desktop-Messung schwankte in dieser Sitzung stark mit der Host-Hintergrundlast (ca. 24–239 fps); der finale Lauf ist dokumentiert, ersetzt aber keine Zielgeräte-Messung.
7. **3DDFA/BFM:** Nur lokale akademische Analyse; eine Veröffentlichung/kommerzielle Nutzung erfordert eine Klärung der BFM-Lizenz. DECA ist nicht integriert.
8. **Git:** Alle Änderungen der Runde 4 sind auf `opencode/dev` lokal committet, **nicht gepusht**, kein PR; `main` bleibt unverändert.

---

## 9. Herkunft und Reproduzierbarkeit

- **Referenzen (nur lesend):** `assets/avatar/mateo_v2/face_master.png`, `assets/avatar/mateo_v2/base_standing.jpg` (sowie weitere genehmigte Referenzen unter `assets/avatar/mateo_v2/`). Seit Runde 5 fließt das genehmigte Gesichtsfoto als beleuchtungsnormalisierte, abgeleitete Textur in die Hauttextur ein; das Rohbild wird nicht ins GLB eingebettet.
- **Software:** Blender 5.3.0, Godot 4.7.2.stable, MPFB 2.0.18, Python 3.11 (`numpy`, `Pillow`, `opencv-python` in `.venv`), Apple Vision für Messungen; lokale Entwicklungsagenten `lmstudio/qwen/qwen3.5-9b` (32k Kontext, Thinking aus, 127.0.0.1:1234, nicht mitgeliefert).
- **Kosten:** Ausschließlich lokale, kostenlose/open-source Werkzeuge und CC0-/CC-BY-Assets; keine Cloud-APIs, Abos oder kostenpflichtigen Assets.
- **Reproduktion:** `tools/install_mpfb.sh` → `tools/rebuild_all.sh`; feste Seeds in Textur-, Haar- und Shape-Erzeugung; MPFB-Targets und Quellassets deterministisch.
- **Datum/Stand:** 2026-12-16.


---

## 10. Lokale KI-Agenten und Nutzungsstatistik dieser Runde

Ausführliche Zählung: `evidence/reports/ai_usage_stats.md`.

- **Lokal (`lmstudio/qwen/qwen3.5-9b`, LM Studio, kostenlos):** 9 Subagenten-Sitzungen / 12 Aufrufe inkl. Follow-ups. Erfolgreich verwertbar: 2 Bilddiagnosen (`local-image-analysis`), 1 Godot-Autotest `passed:true` (`local-godot`), 1 Blend-Inspektionslauf mit 59.194 Dreiecken (`local-blender`). Fehlgeschlagen/ohne Nutzen: 1 generische Bildantwort, 1 stumme Bild-Follow-up, 1 Blender-Audit mit ungültigen Skripten, 3 Programmierläufe mit 0 Dateiänderungen (davon einer ~2 h 20 min blockiert). **Lokale Codeänderungen: 0.**
- **Extern (DeepSeek über OpenCode, Koordination/Implementierung):** 3 vollständige visuelle Iterationszyklen, 3 Texturläufe, 3 Blender-/GLB-Builds, 3 Godot-QC-/Autotest-Runden, finale `run_tests.sh`-Runde mit 16/16 Tests; sämtliche 12 Quell-/Konfigurationsdateien und 6 Texturen wurden nach den fehlgeschlagenen lokalen Programmierversuchen extern angepasst.
- **Tokenzahlen:** Für lokale Läufe und die externe Sitzung liegen keine belastbaren Token-Meterzahlen vor; die Statistik zählt daher Aufrufe, Sitzungen, Ergebnisse, Dateiänderungen und Prüfläufe, keine geschätzten Token.
