# MATEO VIEW – MPFB2-3D-Prototyp mit individueller Gesichtsrekonstruktion und Mimik

Zentraler Projektordner: `~/Visible AI/mateo-view/`  
Stand: 2026-12-16 · Branch `opencode/dev` (lokal committet, nicht gepusht)  
Zielhardware: Android 13, RK3566, Mali-G52, 4 GB RAM, Porträt 800 × 1280, schwarzer Hintergrund.  
Die produktive Mateo-Installation, `data/`, `app/`, `web/` und die freigegebenen Referenzen wurden **nicht** verändert; die Referenzbilder dienen nur lesend als Vorlage.

> **Kurzstatus:** Aufbauend auf dem anatomisch realistischen MPFB2-Modell (53-Bone-`game_engine`-Rig) wurde das generische Gesicht durch einen individuellen Identitäts-Sculpt (`identity_mateo`), eigene Brauen/Iris/Haut/Bart, neun animierbare Mimik-Shape-Keys (Blinzeln, Lächeln, Brauen, Kiefer/Mund) und eine rein geometrische, opake 3D-Lockenfrisur ersetzt. Die Godot-Simulation läuft unverändert auf 800 × 1280 mit schwarzem Hintergrund, `Idle`/`Wave` und Tastatur-/Touch-Auslösung; im Idle blinzelt die Figur und lächelt freundlich. Ein separater neutraler QC-Studio-Modus rendert 800×800-Vergleiche gegen `face_master.png`. **Der Stand ist ein ehrlicher, individuell überarbeiteter 3D-Prototyp – keine fotorealistische Identitätsrekonstruktion.** Ein RK3566-/Android-13-Lauf und ein APK stehen weiterhin aus.

---

## 1. Ergebnis auf einen Blick

| Bereich | Umsetzung |
|---|---|
| Modellbasis | **MPFB2 2.0.18** (MakeHuman für Blender), `game_engine`-Rig (53 Bones), **7 Meshes**, **8 Materialien**, **59.124 Dreiecke**, 32.720 Vertices im Blend (1,847 m Körpergröße) |
| Individuelle Gesichtsform | 47+ MPFB-Targets (Makro + Details, überarbeitet für Nase/Wangen/Lippen/Hals/Körper) plus lokales Vertex-Sculpting (`mpfb_identity.py`): Almond-Augenöffnung, Brauenbogen, Jochbögen, Wangenhöhlen, Kieferwinkel, Kinn, Schläfen – **keine Fotomaske** |
| Shape-Key-Transfer | Das mitgelieferte Shape-Key-Skript wurde an die echte MPFB-Topologie angepasst (`transfer_identity_shape.py`): prüft Vertex-/Polygon-/Edge-/Loop-Topologie, UV-Layer und Polygon-Indizes, überschreibt keine vorhandenen Keys; erzeugt `identity_mateo` (Standardwert 1,0) aus einem gesculpteten Duplikat `Mateo_Body_EDIT` |
| Mimik-Shape-Keys | `blink_L`, `blink_R`, `smile_L`, `smile_R`, `brow_up_L`, `brow_up_R`, `jaw_open`, `mouth_wide`, `mouth_round` auf `Mateo_Body`; `brow_up_L/R` zusätzlich auf `Mateo_Brows`. Godot nutzt Smile (0,75 im Idle, 0,90 beim Winken) und periodisches Blinzeln zur Laufzeit |
| Mundinnenraum | Verdecktes `Mateo_Mouth`-Panel mit prozedural gemaltem Mundinnenraum (Zähne, Zunge, Rachen) wird erst durch `jaw_open` sichtbar; keine Fotomaske |
| Teint/Bart | 1024²-Haut mit warm-mediterranem Tan, gebackenem 3-Tage-Bart inkl. Schnurrbart, Lid-/Lippenzonen und dezenten Körperhaaren; 1024²-Roughness-Map (keine Haut-Normalmap, s. u.) |
| Augen/Brauen | Eigene prozedurale dunkelbraune Iris auf MPFB-Sklera (kein Foto); prozedurale Alpha-Cutout-Brauenbänder, die dem gesculpteten Brauenbogen folgen |
| Frisur | **Opaque 3D-Stranggeometrie** (`mpfb_curly_hair.py`): 166 Locken mit 876 dünnen, gebogenen Strangröhren (24.840 Dreiecke inkl. dunkler Kopfhautschale), ein opakes Material `M_Hair` + `M_Hair_Base`, **keine Alpha-Karten, kein `short02`** |
| Körper/Kleidung | Athletisch-schlanker MPFB-Körper (mehr Schulter-/Arm-/Brust-/Rückenmuskulatur, kräftigerer Hals), warmweißes geripptes Tanktop (Elvaerwyn, CC-BY, auf 5.600 Dreiecke reduziert), cremefarbene Mid-Thigh-Shorts (Elvaerwyn, CC-BY, gekürzt/verjüngt/umgefärbt) |
| Animationen | `Idle` 8,0 s Loop (Atmung, Gewichtsverlagerung, Kopf/Arme), `Wave` 3,4 s (48° Abduktion, 3 Wellen, Unterarm-Supination → Handfläche zum Betrachter); 30 fps; **keine** zusätzlichen Shape-Animationen im GLB |
| Godot-Szene | `godot/main.tscn`, Godot 4.7.2, GL Compatibility, 800 × 1280, schwarz, 30-fps-Limit, 4 schattenlose Directional-Lights; Laufzeit-Smile/Blinzeln; Alpha-Scissor nur für Brauen |
| QC-Szene | `godot/qc_face.tscn` (separate Szene, neutraler warmer Studio-Hintergrund, 800 × 800): 15 Aufnahmen (neutral, Lächeln, Blinzeln, Zwinkern, Brauen hoch, Kiefer offen, Mund breit/rund, 3/4, Profil) + direkter Master-Vergleich |
| Benchmark (Desktop, kein Zielgerät) | **242,9 fps** Durchsatz, 4,12 ms Ø, p95 5,31 ms, max. 6,35 ms, **9 Draw Calls**, 58.774 Primitives, ca. 45,4 MB Textur-/ 59,4 MB Videospeicher (`evidence/godot/benchmark.json`, Apple M3) |
| Tests | 15 `unittest`-Prüfungen + Godot-Autotest + Face-QC + GLB-/Blend-Inspektion (siehe `evidence/reports/test_output.txt`) |

### Wichtigste ehrliche Grenzen
- **Identität:** Deutlich individueller als der generische MPFB-Kopf, aber **nicht gesichtsidentisch** mit `face_master.png`: Augenöffnung noch zu groß, Nase ca. 10 % kürzer, Lippen voller, Kiefer/Wangen breiter und runder; die Frisur erreicht die großen weichen Locken des Masters nicht (Stränge wirken im Nahbild teils drahtig/geometrisch, Kopfhautschale in Lücken sichtbar).
- **Blinzeln/Mimik:** Funktionierende Shape Keys, aber kein vollständiges FACS-/Visem-System; `jaw_open` ist eine stilisierte Mundöffnung mit sichtbaren oberen Zähnen, keine anatomisch perfekte Kieferrotation.
- **Zielgerät/APK:** Kein RK3566-/Android-13-Test, keine Exportvorlagen/Android-SDK/adb; Desktop-FPS belegen keine Zielgeräte-FPS. Keine Schatten/SSAO im Spiel (Compatibility, Mobilfokus).
- **Haut-Normalmap:** wurde getestet und verworfen, weil sie in Godot 4.7 Compatibility mit den Morph-Targets dunkle Dreiecks-/Punktartefakte an UV-Nähten erzeugte; die Roughness-Map bleibt als Daten-Textur aktiv.

---

## 2. Installation, Assets und Lizenzen

Lokal in Blenders Benutzerprofil installiert (nicht im Repo): **MPFB2 2.0.18** (`bl_ext.user_default.mpfb`, GPL-3.0-or-later) sowie die Packs **makehuman_system_assets** (CC0), **shirts03** (CC-BY, Elvaerwyn) und **pants03** (CC-BY, Elvaerwyn). Reproduzierbar über `./tools/install_mpfb.sh`. Zusätzlich getestete Haar-Packs (`hair01`/`hair03`) wurden nicht übernommen und aus dem MPFB-Datenverzeichnis entfernt. Details: `THIRD_PARTY_NOTICES.md`.

**Gesichtsrekonstruktion:** DECA wurde wegen nicht-kommerzieller Single-User-Lizenz, fehlender FLAME-2020-Registrierung und inkompatibler Alt-Abhängigkeiten nicht ausgeführt. 3DDFA_V2 (Code MIT, BFM-Modell akademisch/nicht-kommerziell) wurde lokal isoliert als reine 3D-Form-/Tiefenreferenz getestet; **keine** BFM-Gewichte, kein Mesh/OBJ, keine Tiefenkarten und keine Referenzpixel wurden übernommen. Die Apple-Vision-Proportionsanalyse der Referenz und des finalen Modells steht in `evidence/agents/face_recon/`. Details zu Lizenzen und Grenzen: `THIRD_PARTY_NOTICES.md`, `evidence/agents/face_recon/README.md`.

---

## 3. Schnellstart und Reproduktion

```bash
cd ~/Visible\ AI/mateo-view
./tools/run_demo.sh        # interaktive Godot-Simulation (800×1280, schwarz, 30-fps-Limit)
./tools/run_tests.sh       # Import, Autotest, Bust, Benchmark, Face-QC, Inspektionen, unittests
./tools/rebuild_all.sh     # Texturen -> MPFB2-Modell/Shape Keys/Haare/GLB -> Blender-Stills -> Tests
```

Voraussetzungen: MPFB2 + genannte Packs (s. o.), Godot 4.7.2, Blender 5.3, Python-Umgebung mit `numpy`, `Pillow`, `opencv-python` (vorhandene `.venv`). `head_uv_polys.json` wird mit `tools/export_uv_polys.py` aus dem Blend exportiert (im Repo enthalten, damit die Texturen reproduzierbar bleiben).

---

## 4. Projektstruktur (ein zentraler Ordner)

```
mateo-view/
├── README.md · THIRD_PARTY_NOTICES.md
├── assets/mpfb_textures/            # 12 finale Texturen (Haut, Bart, Roughness, Augen, Brauen, Haar, Mund, Stoffe)
├── blender/
│   ├── build_mpfb_mateo.py          # MPFB2-Pipeline: Mensch, Targets, Rig, Identität, Shape Keys, Haare, Materialien, GLB
│   ├── mpfb_targets.json            # finaler Morph-Targetsatz (Makro + Details)
│   ├── mpfb_identity.py             # Identitäts-Sculpting + prozedurale Brauenbänder
│   ├── transfer_identity_shape.py   # angepasstes, topologiegeprüftes Shape-Key-Transfer-Skript
│   ├── mpfb_face_shapes.py          # 9 Mimik-Keys + verborgener Mundinnenraum
│   ├── mpfb_curly_hair.py           # opake 3D-Stranglocken + Kopfhautschale (kein Alpha)
│   ├── mpfb_animations.py           # Idle-/Wave-Solver (kumulative Weltrotationen, Supination)
│   ├── render_stills.py             # 11 EEVEE-Verifikationsstills
│   └── mateo_view.blend             # bearbeitbares Modell mit Rig, Shape Keys, Actions, Studio (gepackte Texturen)
├── godot/
│   ├── project.godot · main.tscn · qc_face.tscn · export_presets.cfg
│   ├── scripts/main.gd              # schwarze Spielszene, Materialien, Input, Smile/Blinzeln, Test-Hooks
│   ├── scripts/qc_face.gd           # separate neutrale Face-QC-Szene (15 Aufnahmen + Report)
│   └── assets/mateo_view.glb        # 10,5 MB, 53 Joints, 10 Shape-Targets (Body) + 2 (Brows), Idle/Wave
├── tools/
│   ├── install_mpfb.sh · rebuild_all.sh · run_tests.sh · run_demo.sh
│   ├── prepare_mpfb_textures.py · export_uv_polys.py · head_uv_polys.json
│   ├── verify_glb.py · verify_blend.py · make_face_compare.py · make_contact_sheets.py
├── tests/test_project.py            # 15 unittest-Prüfungen
├── evidence/
│   ├── godot/                       # Spiel-Screenshots (800×1280 schwarz), Face-QC (800×800), JSONs, Sheets
│   ├── renders/                     # 11 Blender-EEVEE-Stills (800×1280) + Kontaktbogen
│   ├── reports/                     # build_meta, Inspektionen, test_output, Master-Vergleich, visual_review
│   └── agents/                      # face_recon, modeling, texturing, rigging, hair
└── work/                            # temporäre Logs/Downloads (gitignoriert, nicht Teil der Übergabe)
```

---

## 5. Modell, Identität und Mimik im Detail

### 5.1 Vom MPFB-Grundkörper zur individuellen Form
- Makro: `gender 1.0`, `age 0.46`, `muscle 0.62`, `weight 0.34`, `height 0.62`, `proportions 0.12`, `race` 87 % caucasian / 10 % african / 3 % asian.
- Detail-Targets: u. a. Kinn/Jochbögen/Wangen, Nase (greek, Breite, Länge, Flaring), Mund/Lippen, Augen, Hals, Schultern, Arme, Beine, Rumpf. Der finale Satz umfasst 77 Targets und wurde nach der ersten visuellen Runde gezielt nachgeschärft (Nase schmaler/länger, Wangen schlanker, Lippen weniger voluminös, Augen weniger weit offen).
- **Individuelles Sculpting** (`mpfb_identity.py`, 5.077 Kopfvertices, max. 7,2 mm Verschiebung): Augenöffnung (Almond-Form, leichte Lidneigung, `eye_scale_x 1.16`, `eye_scale_z 0.72`), Brauenbogen, Jochbögen, Wangenhöhlen, Kieferwinkel, Kinn, Schläfen, Brauenwulst. Das geschieht auf einem Duplikat `Mateo_Body_EDIT`; `transfer_identity_shape.py` validiert die Topologie und legt `identity_mateo` (Standard 1,0) auf dem MPFB-Body an.
- **Keine Fotomaske:** `build_mpfb_mateo.py` lädt keine Referenzbilder; das GLB enthält keine Master-Face-Textur.

### 5.2 Shape Keys / Facial Animation
- `Mateo_Body`: `identity_mateo` (1,0) plus `blink_L/R`, `smile_L/R`, `brow_up_L/R`, `jaw_open`, `mouth_wide`, `mouth_round` (Standard 0).
- `Mateo_Brows`: `brow_up_L/R` (folgen der Brauenbewegung des Körpers).
- Alle Mimik-Keys sind relativ zur Basis definiert; mit aktivem `identity_mateo` ergibt sich `Basis + Identitätsdelta + Mimikdelta`.
- **Blinzeln** bewegt das Oberlid über den Augapfel und hebt das Unterlid leicht an; getestet in Godot (`front_blink`, `front_wink_L`, `smile_blink`). **Lächeln** hebt Mundwinkel, Wangen und Unterlider. **`jaw_open`** öffnet den Mund und legt den verborgenen Mundinnenraum mit oberen Zähnen frei; `mouth_wide`/`mouth_round` formen die Lippen für spätere Lippensynchronisation. Der finale Stand ist in `evidence/godot/face_expression_sheet.png` dokumentiert.
- Laufzeit in `main.gd`: Smile startet bei 0,75 (0,85 beim Winken), alle 3–5 s ein kurzer Blinzelimpuls im Idle; `identity_mateo` wird explizit auf 1,0 gesetzt. Der Autotest prüft die Shape-Namen und die Rückkehr zu Idle.

### 5.3 Haare, Augen, Brauen, Bart, Haut
- **Haare:** `mpfb_curly_hair.py` erzeugt deterministisch (Seed 17) eine geschlossene dunkle Kopfhautschale mit angehobener Krone/Stirnvolumen und kurzen Seiten über den Ohren, darauf 166 Locken mit 876 dünnen Strangröhren (5–6 Stränge je Lock, Basis-, Kronen-, obere, Front- und Füller-Locken). Ein opakes Material `M_Hair` mit `hair_strands.png`, die Schale nutzt dunkles mattes `M_Hair_Base`; **keine Alpha-Karten**, kein `short02`-Asset. Die Zwischenstände (MPFB-Kappe, Alpha-Cards, dicke Tubes) sind in `evidence/agents/hair/README.md` dokumentiert.
- **Augen:** prozedurale dunkelbraune Iris mit Pupille/Limbalring auf MPFB-Sklera (`eyes_brown.png`), unveränderte runde MPFB-Augäpfel; Laufzeitmaterial glänzend (Roughness 0,13, Specular 0,62).
- **Brauen:** prozedurale, wispy Alpha-Cutout-Textur (512×128, getrennte Haarsträhnen statt solider Fläche) auf angepassten Bändern entlang des Brauenwulsts; Material mit Alpha-Scissor (Schwelle 0,20) in Godot.
- **Bart/Haut:** `skin_tan_hairy.png` (1024²) mit gebackenem Bart/Schnurrbart (Lippen ausgespart), Lid-/Lippenzonen, 11.500 dezenten Körperhaarstrichen; Bartmasken sind auf Kinn/Kiefer/Front begrenzt (kein Hals-/Ohrfleck), `skin_roughness.png` als Daten-Textur. Eine Haut-Normalmap wurde wegen Godot-Morph-Artefakten entfernt.
- **Mund:** `Mateo_Mouth` (247 Vertices/432 Dreiecke) liegt hinter den geschlossenen Lippen und nutzt `mouth_interior.png` (Zähne, Zunge, Rachen). Die `jaw_open`-Maske sitzt auf der tatsächlichen Lippenspalte (z ≈ 1,6645) und trennt Ober-/Unterlippe mit sichtbaren oberen Zähnen; ein früherer Riss unterhalb der Unterlippe (nach der letzten Lippenanpassung) wurde behoben und visuell nachgeprüft.

### 5.4 Rig, Gewichte, Kleidung
- `game_engine`-Rig mit 53 Bones; A-Pose in entspannte Arme-hängen-Ruhepose gebacken.
- Gewichte auf maximal 4 Einflüsse begrenzt, auf Summe 1,0 normalisiert; 0 ungewichtete Vertices, 0 ungültige Gruppen (Blend- und GLB-Inspektion).
- Tanktop: MPFB `Elvs male athletic tank1` (Elvaerwyn, CC-BY), per Decimate 112.004 → 5.600 Dreiecke; Shorts: `Elvs male swim shorts1` (Elvaerwyn, CC-BY), auf Mid-Thigh gekürzt (`length_scale 0.74`), Saum verjüngt, verdeckte Oberschenkel um 13 % verschmälert, eigene Creme-Textur/Normalmap.

### 5.5 Meshes (Blend)
| Mesh | Vertices | Dreiecke | Material(ien) |
|---|---:|---:|---|
| `Mateo_Body` | 13.380 | 26.756 | `M_Body_Skin` |
| `Mateo_Brows` | 248 | 360 | `M_Eyebrows` |
| `Mateo_Eyes` | 96 | 172 | `M_Eyes` |
| `Mateo_Mouth` | 247 | 432 | `M_Mouth` |
| `Mateo_Hair` | 14.633 | 24.840 | `M_Hair`, `M_Hair_Base` |
| `Mateo_TankTop` | 3.599 | 5.600 | `M_TankTop` |
| `Mateo_Shorts` | 517 | 964 | `M_Shorts` |
| **Gesamt** | **32.720** | **59.124** | **8 Materialien** |

---

## 6. Godot-Simulation, Beleuchtung und FYD-09-Optimierung

- **Spielszene `main.tscn`:** 800 × 1280, schwarzer Hintergrund, 30-fps-Limit, `gl_compatibility`, MSAA/FXAA aus, keine Schatten/Reflexionen/Post-Effekte außer AgX. Vier schattenlose Directional-Lights: starker warmer Key von links vorn/oben (`energy 2,05`, Specular 0,78), weicher kühler Fill (0,26), warmer/kühler Rim (1,35/0,38), Ambient 0,15. Steuerung: `LEERTASTE`, `ENTER`, `W`, Linksklick/Touch → `Wave`; danach Crossfade zu `Idle`.
- **Materialien zur Laufzeit:** `M_Body_Skin` (Roughness-Map, Specular 0,32, warmer Tint), `M_Eyes` (Roughness 0,13, Specular 0,62), `M_Eyebrows` (Alpha-Scissor 0,20), `M_Hair` opak (Roughness 0,62, Specular 0,22), `M_Hair_Base` opak/matt, `M_Mouth` opak, `M_TankTop`/`M_Shorts` doppelseitig mit Normalmap. Nur Brauen nutzen Alpha-Scissor; keine transparenten Haarflächen.
- **Speicher/Geometrie:** 10 eingebettete Texturen (max. 2048²; Haut/Haar für die Laufzeit auf 1024²), GLB ca. 10,5 MB, Blend ca. 7,8 MB, 59.124 Dreiecke, 53 Bones, 10+2 Morph-Targets, nur die Animationen `Idle`/`Wave` (159 Kanäle je Action).
- **Android-Preset:** `godot/export_presets.cfg` (`ai.visible.mateoview`, `arm64-v8a`, minSdk 33/Android 13, targetSdk 35, Porträt, immersiv, keine Netzwerkberechtigungen).
- **Desktop-Benchmark (`evidence/godot/benchmark.json`, Apple M3, Godot 4.7.2, 800×1280, Vsync aus):** 1.458 Frames in 6,00 s, **242,9 fps** Durchsatz, 4,12 ms Ø, Median 3,78 ms, p95 5,31 ms, p99 5,82 ms, Min/Max 3,25/6,35 ms, **9 Draw Calls**, 58.774 Primitives, Textur- 45,4 MB / Video 59,4 MB. Das belegt Reserve auf dem Desktop, **nicht** 30 fps auf RK3566/Mali-G52.

---

## 7. Tests, QC und Agenten

- **Autotest (`evidence/godot/autotest.json`):** echte Space-/Enter-Events, 800×1280, schwarze Ecken, beide Wellen beendet → Idle, `passed: true`, 8 Materialien, 10 Face-Shape-Namen erkannt.
- **Face-QC (`godot/qc_face.tscn`):** neutrale warme Studio-Szene (nur für die interne Beurteilung, nicht die Spielszene), 800×800, 15 Aufnahmen; Report `evidence/godot/faceqc_report.json`. `evidence/reports/face_compare_master_vs_model.png` zeigt Master, Modell-Lächeln, Modell-neutral und 3/4 in gleicher Gesichtsgröße; `evidence/godot/face_expression_sheet.png` alle Mimikformen.
- **Inspektionen:** `evidence/reports/blend_inspection.json` (7 Meshes, 53 Bones, Shape Keys, 0 Gewichtsfehler, max. 4 Einflüsse, alle Texturen gepackt) und `evidence/reports/glb_inspection.json` (7 Meshes, 8 Materialien, 10 eingebettete Bilder, Morph-Targets/Default-Gewichte, Idle 8 s/Wave 3,4 s, keine externen URIs) – beide `passed: true`.
- **Unittests:** 15 Prüfungen in `tests/test_project.py` (Dateien/Stale-Bereinigung, MPFB-Nutzung/keine Fotomaske, Shape-Key-Adaption, Textursatz, Projektkonfiguration, Godot-Skripte, Blend-/GLB-Inspektion, Autotest, schwarze Screenshots, Bust, Face-QC/Shape-Differenzen, Benchmark, Blender-Renders, dokumentierte Grenzen).
- **Spezialisierte Agenten:** Gesichtsrekonstruktion/Lizenzprüfung (`evidence/agents/face_recon/`), Modellierung (`modeling/`), Texturierung (`texturing/`), Rigging (`rigging/`), Haar-Zwischenstände (`hair/`) und unabhängige visuelle Qualitätskontrolle (`evidence/reports/visual_review.md`). Die Agenten lieferten Beiträge/Analysen; die finale Integration und die ehrliche Bewertung erfolgten am realen Godot-Rendering.

---

## 8. Offene Punkte und Grenzen (ehrlich)

1. **Kein Zielgerätetest / kein APK:** RK3566/Android 13, Touch, reale 30 fps, Speicher und Erwärmung sind ungemessen; Exportvorlagen/Android-SDK/adb fehlen lokal (`evidence/reports/android_export_attempt.txt`).
2. **Identität:** Gesichtsform, Nase, Augenöffnung, Lippenfülle und Frisur weichen sichtbar vom Master ab; die finale Version ist individueller als der generische MPFB-Kopf, aber kein fotorealistischer Scan. Die Vision-/3DDFA-Zahlen und der direkte Bildvergleich sind dokumentiert.
3. **Haare:** Rein geometrische 3D-Stränge ohne Alpha – auf Spielbildschirm-Größe als dunkle Lockenmasse lesbar, im Nahbild teils drahtig/geometrisch; die Kopfhautschale ist in Lücken sichtbar. Keine echte Locken-Rekonstruktion.
4. **Mimik/Lippensynchronisation:** Shape Keys für Blinzeln, Lächeln, Brauen, Kiefer und Mundformen sind vorhanden und getestet; sie sind nicht an TTS/Phoneme gekoppelt, und `jaw_open` ist eine vereinfachte Mundöffnung ohne Zahn-Unterkiefer-Animation.
5. **Kleidung/Shading:** Keine Cloth-Simulation; das Tanktop hat eine sichtbare Asset-Falte auf Bauchnabelhöhe. Keine Schatten/SSAO im Spiel (flachere Wirkung als Offline-Render); Haut-Normalmap wegen Godot-Morph-Artefakten entfernt.
6. **3DDFA/BFM:** Nur lokale akademische Analyse; eine Veröffentlichung/kommerzielle Nutzung erfordert eine Klärung der BFM-Lizenz. DECA ist nicht integriert.
7. **Git:** Alle Änderungen liegen auf `opencode/dev` (Basis `ec33520`, Vorgänger-Commit `9018203`), lokal committet, **nicht gepusht**, kein PR; `main` bleibt unverändert.

---

## 9. Herkunft und Reproduzierbarkeit

- **Referenzen (nur lesend):** `assets/avatar/mateo_v2/face_master.png`, `assets/avatar/mateo_v2/base_standing.jpg` – keine Pixelübernahme ins Modell.
- **Software:** Blender 5.3.0, Godot 4.7.2.stable, MPFB 2.0.18, Python 3.11 (`numpy`, `Pillow`, `opencv-python` in `.venv`), Apple Vision für Messungen.
- **Kosten:** Ausschließlich lokale, kostenlose/open-source Werkzeuge und CC0-/CC-BY-Assets; keine Cloud-APIs, Abos oder kostenpflichtigen Assets.
- **Reproduktion:** `tools/install_mpfb.sh` → `tools/rebuild_all.sh`; feste Seeds in Textur-, Haar- und Shape-Erzeugung; MPFB-Targets und Quellassets deterministisch.
- **Datum/Stand:** 2026-12-16.
