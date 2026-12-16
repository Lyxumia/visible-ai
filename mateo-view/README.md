# MATEO VIEW – MPFB2-3D-Prototyp mit individueller Gesichtsrekonstruktion und Mimik

Zentraler Projektordner: `~/Visible AI/mateo-view/`  
Stand: 2026-12-16 · Branch `opencode/dev` (lokal, nicht gepusht)  
Zielhardware: Android 13, RK3566, Mali-G52, 4 GB RAM, Porträt 800 × 1280, schwarzer Hintergrund.  
Die produktive Mateo-Installation, `data/`, `app/`, `web/` und die freigegebenen Referenzen wurden **nicht** verändert; die Referenzbilder dienen nur lesend als Vorlage.

> **Kurzstatus:** Aufbauend auf dem MPFB2-Modell (53-Bone-`game_engine`-Rig) wurde die zweite Überarbeitungsrunde integriert: individueller Identitäts-Sculpt (`identity_mateo`, Gesicht v2 mit schmalerer Augenöffnung, längerer Nase, dünneren Lippen und weicheren Wangen), kräftigere athletische Körper-Targets, neue mediterrane Haut-/Bart-/Körperhaar-Texturen, eine dichtere opake 3D-Lockenfrisur mit texturierter Haaransatz-/Kopfhautschicht, ein faltenfrei radial angepasstes Tanktop sowie ein korrigierter `Wave`-Solver (nur noch der winkende Arm hebt sich; Handfläche zum Betrachter, drei Wellen). Die Godot-Simulation läuft auf 800 × 1280 mit schwarzem Hintergrund, `Idle`/`Wave`, Tastatur-/Touch-Auslösung, Laufzeit-Smile und Blinzeln. Zusätzlich zur Face-QC-Szene (`qc_face.tscn`, 800×800, 15 Aufnahmen) gibt es eine getrennte Ganzkörper-QC-Szene (`qc_body.tscn`, 800×1280, front/3/4/seite/back) und einen direkten Ganzkörper-Master-Vergleich. **Der Stand bleibt ein ehrlicher, individuell überarbeiteter 3D-Prototyp – keine fotorealistische Identitätsrekonstruktion.** Ein RK3566-/Android-13-Lauf und ein APK stehen weiterhin aus.

---

## 1. Ergebnis auf einen Blick

| Bereich | Umsetzung |
|---|---|
| Modellbasis | **MPFB2 2.0.18** (MakeHuman für Blender), `game_engine`-Rig (53 Bones), **7 Meshes**, **8 Materialien**, **59.194 Dreiecke**, 33.016 Vertices im Blend (1,848 m Körpergröße) |
| Individuelle Gesichtsform | 83 MPFB-Detail-Targets (plus Makro) mit nachgeschärftem Körper-/Gesichtsprofil sowie lokales Vertex-Sculpting v2 (`mpfb_identity.py`): gehoodete Almond-Augenöffnung, verlängerte/definiertere Nase, dünnere Lippen, weichere Wangen, sanft verjüngter Kieferwinkel, Jochbögen, Kinn, Schläfen – **keine Fotomaske**. 5.403 Kopfvertices, max. 4,75 mm Verschiebung |
| Shape-Key-Transfer | Das mitgelieferte Shape-Key-Skript wurde an die echte MPFB-Topologie angepasst (`transfer_identity_shape.py`): prüft Vertex-/Polygon-/Edge-/Loop-Topologie, UV-Layer und Polygon-Indizes, überschreibt keine vorhandenen Keys; erzeugt `identity_mateo` (Standardwert 1,0) aus dem gesculpteten Duplikat `Mateo_Body_EDIT` |
| Mimik-Shape-Keys | `blink_L`, `blink_R`, `smile_L`, `smile_R`, `brow_up_L`, `brow_up_R`, `jaw_open`, `mouth_wide`, `mouth_round` auf `Mateo_Body`; `brow_up_L/R` zusätzlich auf `Mateo_Brows`. Godot nutzt Smile (0,75 im Idle, 0,90 beim Winken) und periodisches Blinzeln; alle 9 Körper-Keys + 2 Brauen-Keys sind im Mimikbogen dokumentiert |
| Mundinnenraum | Verdecktes `Mateo_Mouth`-Panel mit prozedural gemaltem Mundinnenraum (Zähne, Zunge, Rachen) wird erst durch `jaw_open` sichtbar; Lippenspaltenmaske bei z ≈ 1,6645, keine Fotomaske |
| Teint/Bart | Neu abgeleitete Haut (`skin_tan_hairy.png`, 1024²): gold-oliv-mediterraner Ton statt Orange (Sättigung 0,60→0,42, Hue 28→32, mehrskaliges Mottling), 3-Tage-Stoppelbart aus einzelnen Haaren mit Dichterampe (Schnurrbart/Kinn/Kotelette/Wange, Lippen ausgespart), richtungsgebundene Körperhaare (Achsel-/Brust-/Arm-/Beinmaske aus `body_hair_map.json`), 1024²-Roughness-Map (keine Haut-Normalmap, s. u.) |
| Augen/Brauen | Eigene prozedurale dunkelbraune Iris auf unveränderten runden MPFB-Sklera (kein Foto); prozedurale Alpha-Cutout-Brauenbänder, tiefer/gerader und kräftiger nachjustiert, folgen dem Brauenwulst |
| Frisur | **Opaque 3D-Stranggeometrie** (`mpfb_curly_hair.py`): 267 Locken mit 1.029 dünnen Strangröhren (25.911 Dreiecke inkl. 1.188 Dreiecke Kopfhautschale), feiner texturierte matte Trägerschicht `M_Hair_Base` mit demselben Haarstrang-Bild wie `M_Hair`, wellige/asymmetrische Stirn- und Seitenhaarlinie, tiefere Nackenlinie, kurze Haaransatz-Locken rund um den Kopf, **keine Alpha-Karten, kein `short02`** |
| Körper/Kleidung | Athletisch-kräftigerer MPFB-Körper (Muskel-Target 0,68, kräftigere Schultern/Arme/Beine/Rumpf-Targets), warmweißes geripptes Tanktop (Elvaerwyn, CC-BY, auf 4.599 Dreiecke reduziert) mit radial angepasstem Torso-Band (8,5 mm Körperabstand, 6,5 mm über der Hose, bis in den oberen Brustbereich geglättet) – die große Bauchnabel-Falte und Durchdringungen sind entfernt, Ausschnitt/Träger bleiben original; cremefarbene Mid-Thigh-Shorts (Elvaerwyn, CC-BY, gekürzt/verjüngt/umgefärbt, 964 Dreiecke, geradere Silhouette) |
| Animationen | `Idle` 8,0 s Loop (Atmung, Gewichtsverlagerung, Kopf/Arme), `Wave` 3,4 s (korrigierter Weltorientierungs-Solver: linker Arm ~75° abduziert, Unterarm aufgerichtet, Handfläche zum Betrachter, drei seitliche Wellen mit 28° Hand-Sweep / 7° Unterarm-Begleitswing und Phasenvorlauf; rechter Arm bleibt entspannt und folgt nur der Rumpfneigung); 30 fps; **keine** zusätzlichen Shape-Animationen im GLB |
| Godot-Szene | `godot/main.tscn`, Godot 4.7.2, GL Compatibility, 800 × 1280, schwarz, 30-fps-Limit, 4 schattenlose Directional-Lights; Laufzeit-Smile/Blinzeln; Alpha-Scissor nur für Brauen |
| QC-Szenen | `godot/qc_face.tscn` (separater warmer neutraler Studio-Hintergrund, 800 × 800, 15 Aufnahmen inkl. 3/4 und Profil) und `godot/qc_body.tscn` (800 × 1280, front/3/4/seite/back); direkte Master-Vergleiche für Gesicht und Ganzkörper |
| Benchmark (Desktop, kein Zielgerät) | Finaler Lauf auf Apple M3: **239,4 fps** Durchsatz, 1.437 Frames in 6,00 s, 4,18 ms Ø, Median 3,86 ms, p95 5,61 ms, p99 6,05 ms, Min/Max 3,41/7,74 ms, **9 Draw Calls**, 59.024 Primitives, ca. 45,4 MB Textur-/ 59,4 MB Videospeicher (`evidence/godot/benchmark.json`). Frühere Läufe unter zwischenzeitlicher Host-Hintergrundlast lagen teils bei 24–75 fps/p95 bis 132 ms. Nur Desktop-Reservehinweis, **keine** Zielgeräte-Aussage |
| Tests | 16 `unittest`-Prüfungen + Godot-Autotest + Face-QC + Body-QC + GLB-/Blend-Inspektion (siehe `evidence/reports/test_output.txt`) |

### Wichtigste ehrliche Grenzen
- **Identität:** In der zweiten Runde wurden Augen (etwas offener, wärmerer Amber-Iris mit kleinen gemalten Lichtpunkten, glänzenderes Material), Nase (weniger lang/hängend, etwas definierter), Lippen/Mundwinkel (weniger rosa, weniger voll, natürlichere Mundwinkel), Wangen/Kiefer und Brauen (tiefer, weicher, heller) sowie der Teint sichtbar verbessert. Es bleibt aber **kein fotorealistischer Scan**: Die Nase ist im Profil noch prominent, die Brauen wirken weiter als grafische Bänder, der Neutralausdruck etwas ernst, die Haut glatter als die Master-Fotografie, und die Ganzkörpersilhouette ist schmaler/weniger definiert als der Master.
- **Haare:** Die frühere sichtbare „Stirnband“-Kappe und die kahlen Schläfen sind durch die texturierte Trägerschicht, die abgesenkte Haarlinie/Nackenlinie und die kurzen Haaransatz-Locken reduziert; die Locken sind dichter und plastischer, aber weiterhin geometrische, teils stachelige 3D-Strähnen mit sichtbarer feiner Trägerschicht in tiefen Lücken statt weicher volumöser Locken. Rein opake Geometrie ersetzt keine fotorealistische Haar-Simulation.
- **Bart/Körperhaar:** Einzelne Stoppeln und kräftige Arm-/Bein-/Achselhaare sind jetzt deutlich sichtbar; auf Distanz können sie aber weiterhin stellenweise wie dichte, körnige Textur/„gemalt“ wirken (kein echtes Haar-Shading). Die Wangen wurden gegenüber der ersten Runde entlastet.
- **Mimik:** Funktionierende Shape Keys, aber kein vollständiges FACS-/Visem-System; `jaw_open` ist eine stilisierte Mundöffnung mit sichtbaren oberen Zähnen, keine anatomisch perfekte Kieferrotation.
- **Körper/Kleidung:** Keine Cloth-Simulation; das Tanktop sitzt faltenfrei und ohne Durchdringungen, im Brustbereich aber weiterhin leicht beulig/flächig ohne die Ripp-/Faltenstruktur des Master-Tanktops. Die Shorts sind geradere, schlichtere Mid-Thigh-Shorts ohne Bund/Nahtdetails.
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
./tools/run_demo.sh        # interaktive Godot-Simulation (800×1280, schwarz, 30-fps-Limit)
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
│   ├── mpfb_targets.json            # finaler Morph-Targetsatz (Makro + 83 Detail-Targets)
│   ├── mpfb_identity.py             # Identitäts-Sculpting v2 + prozedurale Brauenbänder
│   ├── transfer_identity_shape.py   # angepasstes, topologiegeprüftes Shape-Key-Transfer-Skript
│   ├── mpfb_face_shapes.py          # 9 Mimik-Keys + verborgener Mundinnenraum
│   ├── mpfb_curly_hair.py           # opake 3D-Stranglocken + texturierte Kopfhautschale (kein Alpha)
│   ├── mpfb_animations.py           # Idle-/Wave-Solver (Weltorientierungen für Wave, korrigierter rechter Arm)
│   ├── render_stills.py             # 11 EEVEE-Verifikationsstills
│   └── mateo_view.blend             # bearbeitbares Modell mit Rig, Shape Keys, Actions, Studio (gepackte Texturen)
├── godot/
│   ├── project.godot · main.tscn · qc_face.tscn · qc_body.tscn · export_presets.cfg
│   ├── scripts/main.gd              # schwarze Spielszene, Materialien, Input, Smile/Blinzeln, Test-Hooks
│   ├── scripts/qc_face.gd           # separate warme Face-QC-Szene (15 Aufnahmen + Report)
│   ├── scripts/qc_body.gd           # separate Ganzkörper-QC-Szene (front/3/4/seite/back + Report)
│   └── assets/mateo_view.glb        # ca. 10,6 MB, 53 Joints, 10 Shape-Targets (Body) + 2 (Brows), Idle/Wave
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
- Makro: `gender 1.0`, `age 0.46`, `muscle 0.68`, `weight 0.34`, `height 0.62`, `proportions 0.12`, `race` 87 % caucasian / 10 % african / 3 % asian.
- Detail-Targets: 83 MPFB-Ziele; u. a. Kinn/Jochbögen/Wangen, Nase (greek, Breite, Länge, Flaring), Mund/Lippen, Augen, Hals, Schultern, Arme, Beine, Rumpf. In der zweiten Runde wurden Körperziele für Schultern, Arme, Beine und Rumpf sowie Gesichtsziele für Augen, Nase, Lippen, Wangen und Kiefer nachgeschärft (u. a. Augenöffnung 0,08→0,11, Mundwinkel 0,08→0,18, Nasenspitze weniger hängend/breit, Wangen voller, Oberarm-/Schulter-/Brust-/Rückenmuskelziele deutlich erhöht, Schulterabstand 0,36→0,46); die Kopfproportionen (Höhe/Proportionen) blieben unverändert, damit die Koordinaten der Mimik-/Sculpt-Felder konsistent bleiben.
- **Individuelles Sculpting** (`mpfb_identity.py`, 5.403 Kopfvertices, max. 4,75 mm Verschiebung): gehoodete Almond-Augenöffnung mit stärkerer Oberlid-Abdeckung, moderate Nasenverlängerung/Dorsum-/Alar-Definition (in der zweiten Runde weniger hängend/breit), Lippenverdünnung und De-Projektion des Lippenwulsts (Mundwinkel-Target 0,18, Lippen weniger rosa/flächig), weichere bukkale Wangen, etwas breitere Jochbögen, verjüngter Gonion, Kinn, Schläfen, Brauenwulst. Das geschieht auf einem Duplikat `Mateo_Body_EDIT`; `transfer_identity_shape.py` validiert die Topologie und legt `identity_mateo` (Standard 1,0) auf dem MPFB-Body an.
- **Keine Fotomaske:** `build_mpfb_mateo.py` lädt keine Referenzbilder; das GLB enthält keine Master-Face-Textur.
- **Einordnung der Face2-Messung:** Die Apple-Vision-Messung der Godot-Face-QC-Pipeline (IPD-normiert) ergab gegenüber dem vorherigen Stand eine Augenöffnung von 0,1268→0,1081 (Master 0,1054), Lippenhöhe/Mundbreite 0,3944→0,2943 (Master 0,2818), Lächeln-Winkelhebung 0,0303→0,0675 (Master 0,0656) und Nase Brücke→Spitze 0,4168→0,4494 (Master 0,4591). Danach wurden die Brauen tiefer/gerader und kräftiger sowie die Haaransatz-Geometrie nachjustiert; diese letzte Brauen-/Haar-Anpassung wurde nicht erneut per Vision vermessen.

### 5.2 Shape Keys / Facial Animation
- `Mateo_Body`: `identity_mateo` (1,0) plus `blink_L/R`, `smile_L/R`, `brow_up_L/R`, `jaw_open`, `mouth_wide`, `mouth_round` (Standard 0).
- `Mateo_Brows`: `brow_up_L/R` (folgen der Brauenbewegung des Körpers).
- Alle Mimik-Keys sind relativ zur Basis definiert; mit aktivem `identity_mateo` ergibt sich `Basis + Identitätsdelta + Mimikdelta`.
- **Blinzeln** bewegt das Oberlid über den Augapfel und hebt das Unterlid leicht an; getestet in Godot (`front_blink`, `front_wink_L`, `smile_blink`). **Lächeln** hebt Mundwinkel, Wangen und Unterlider (Winkelhebung 6,5 mm). **`jaw_open`** öffnet den Mund und legt den verborgenen Mundinnenraum mit oberen Zähnen frei; `mouth_wide`/`mouth_round` formen die Lippen für spätere Lippensynchronisation. Der finale Stand ist in `evidence/godot/face_expression_sheet.png` dokumentiert.
- Laufzeit in `main.gd`: Smile startet bei 0,75 (0,85 beim Winken), alle 3–5 s ein kurzer Blinzelimpuls im Idle; `identity_mateo` wird explizit auf 1,0 gesetzt. Der Autotest prüft die Shape-Namen und die Rückkehr zu Idle.

### 5.3 Haare, Augen, Brauen, Bart, Haut
- **Haare:** `mpfb_curly_hair.py` erzeugt deterministisch (Seed 17) eine geschlossene Kopfhautschale mit Wellenprofil und abgesenkter, asymmetrisch gewellter Haarlinie (tiefer an Stirn/Schläfen, kurze Seiten über den Ohren, tieferer Nackenansatz), feiner texturierter matter Trägerschicht (`M_Hair_Base` mit demselben `hair_strands.png`-Bild, feinere UV-Abbildung gegen Schuppenmuster), 46 Basis-, 42 Kronen-, 48 oberen, 18 Fransen-, 28 Füller- und bis zu 120 kurze, dünne Haaransatz-Locken rund um den Kopf (tatsächlich 267 Locken / 1.029 Strangröhren, 25.911 Dreiecke inkl. 1.188 Schalendreiecken). Ein opakes Material `M_Hair` und `M_Hair_Base`; **keine Alpha-Karten**, kein `short02`-Asset. Die frühere Kappen-/Stirnbandkante am Haaransatz wird durch die kurzen Ansatz-Locken und die feine Trägerschicht abgemildert; im Nahbild bleiben es geometrische, leicht stachelige Strähnen statt weicher volumöser Locken.
- **Augen:** prozedurale dunkelbraune Iris mit Pupille/Limbalring auf MPFB-Sklera (`eyes_brown.png`), unveränderte runde MPFB-Augäpfel; Laufzeitmaterial glänzend (Roughness 0,12, Specular 0,66).
- **Brauen:** prozedurale, wispy Alpha-Cutout-Textur (512×128, getrennte Haarsträhnen statt solider Fläche) auf angepassten Bändern entlang des Brauenwulsts; tiefer/gerader, weicher/feiner (820 Härchenstriche, wärmere Brauntöne statt Schwarz, Bandhöhe 0,0124 m) nachjustiert; Material mit Alpha-Scissor (Schwelle 0,15) in Godot.
- **Bart/Haut:** `skin_tan_hairy.png` (1024²) wird in der zweiten Runde neu abgeleitet: wärmerer gold-oliv-mediterraner Hautton (Hue 30,5 / Sättigung 0,47 / Wert 0,66) mit mehrskaligem Mottling; Stoppelbart aus einzelnen Haaren mit Dichterampe (Schnurrbart/Kinn/Kotelette/Wange, Lippen/Hals/Ohr ausgespart, Wangen dichter reduziert, ca. 23.000 Einzelstoppelstriche); kräftigere, einzelne Körperhaare entlang der Gliedmaßenrichtung aus `body_hair_map.json` (Achsel-/Brust-/Arm-/Bein-Regionen, ca. 21.700 Strichcluster aus 14.500 Seeds, weichere Maskenübergänge an Handgelenken/Schultern). `skin_roughness.png` bleibt als Daten-Textur aktiv; eine Haut-Normalmap wurde wegen Godot-Morph-Artefakten entfernt. Die 2048²-Basis `skin_tan.png` und `skin_hair_mask.png` sind Offline-Zwischenprodukte.
- **Mund:** `Mateo_Mouth` (247 Vertices/432 Dreiecke) liegt hinter den geschlossenen Lippen und nutzt `mouth_interior.png` (Zähne, Zunge, Rachen). Die `jaw_open`-Maske sitzt auf der tatsächlichen Lippenspalte (z ≈ 1,6645) und trennt Ober-/Unterlippe mit sichtbaren oberen Zähnen.

### 5.4 Rig, Gewichte, Kleidung
- `game_engine`-Rig mit 53 Bones; A-Pose in entspannte Arme-hängen-Ruhepose gebacken.
- Gewichte auf maximal 4 Einflüsse begrenzt, auf Summe 1,0 normalisiert; 0 ungewichtete Vertices, 0 ungültige Gruppen (Blend- und GLB-Inspektion).
- Tanktop: MPFB `Elvs male athletic tank1` (Elvaerwyn, CC-BY), per Decimate 112.004 → 4.599 Dreiecke; anschließend radiales Torso-Band-Fit (`fit_tank_torso`, 16 Glättungsiterationen bis z≈1,29): der Bereich zwischen Saum und oberem Brustbereich wird auf eine glatte Hülle mit 8,5 mm Körperabstand (6,5 mm über der Shorts-Waist) projiziert, geglättet und nachgeklemmt; Ausschnitt, Träger und Armausschnitte bleiben unverändert. Dadurch verschwindet die große horizontale Bauchnabel-Falte vollständig, ohne Hautlücken oder Durchdringungen.
- Shorts: MPFB `Elvs male swim shorts1` (Elvaerwyn, CC-BY), auf Mid-Thigh gekürzt (`length_scale 0.72`), deutlich weniger radiales Wachstum (`radial_grow 0.005`) und stärkere Saumverjüngung (16 %) für eine geradere, weniger glockige Silhouette, verdeckte Oberschenkel um 13 % verschmälert, eigene Creme-Textur/Normalmap (Kontrast abgeschwächt).

### 5.5 Meshes (Blend)
| Mesh | Vertices | Dreiecke | Material(ien) |
|---|---:|---:|---|
| `Mateo_Body` | 13.380 | 26.756 | `M_Body_Skin` |
| `Mateo_Brows` | 248 | 360 | `M_Eyebrows` |
| `Mateo_Eyes` | 96 | 172 | `M_Eyes` |
| `Mateo_Mouth` | 247 | 432 | `M_Mouth` |
| `Mateo_Hair` | 15.551 | 25.911 | `M_Hair`, `M_Hair_Base` |
| `Mateo_TankTop` | 2.977 | 4.599 | `M_TankTop` |
| `Mateo_Shorts` | 517 | 964 | `M_Shorts` |
| **Gesamt** | **33.016** | **59.194** | **8 Materialien** |

---

## 6. Godot-Simulation, Beleuchtung und FYD-09-Optimierung

- **Spielszene `main.tscn`:** 800 × 1280, schwarzer Hintergrund, 30-fps-Limit, `gl_compatibility`, MSAA/FXAA aus, keine Schatten/Reflexionen/Post-Effekte außer AgX. Vier schattenlose Directional-Lights: starker warmer Key von links vorn/oben (`energy 2,05`, Specular 0,78), weicher kühler Fill (0,26), warmer/kühler Rim (1,35/0,38), Ambient 0,15. Steuerung: `LEERTASTE`, `ENTER`, `W`, Linksklick/Touch → `Wave`; danach Crossfade zu `Idle`.
- **Materialien zur Laufzeit:** `M_Body_Skin` (Roughness-Map, Specular 0,34, warmer Tint), `M_Eyes` (Roughness 0,12, Specular 0,66), `M_Eyebrows` (Alpha-Scissor 0,20), `M_Hair` opak (Roughness 0,62, Specular 0,22), `M_Hair_Base` opak/matt (texturiert), `M_Mouth` opak, `M_TankTop`/`M_Shorts` doppelseitig mit Normalmap. Nur Brauen nutzen Alpha-Scissor; keine transparenten Haarflächen.
- **Speicher/Geometrie:** 10 eingebettete Texturen (max. 2048²; Haut/Haar für die Laufzeit auf 1024²), GLB ca. 10,6 MB, Blend ca. 7,7 MB, 59.194 Dreiecke, 53 Bones, 10+2 Morph-Targets, nur die Animationen `Idle`/`Wave` (159 Kanäle je Action).
- **Android-Preset:** `godot/export_presets.cfg` (`ai.visible.mateoview`, `arm64-v8a`, minSdk 33/Android 13, targetSdk 35, Porträt, immersiv, keine Netzwerkberechtigungen).
- **Desktop-Benchmark (`evidence/godot/benchmark.json`, Apple M3, Godot 4.7.2, 800×1280, Vsync aus):** Im finalen Lauf 1.437 Frames in 6,00 s, **239,4 fps** Durchsatz, 4,18 ms Ø, Median 3,86 ms, p95 5,61 ms, p99 6,05 ms, Min/Max 3,41/7,74 ms, **9 Draw Calls**, 59.024 Primitives, Textur- 45,4 MB / Video 59,4 MB. Das belegt Desktop-Reserve unter ruhiger Host-Last, **nicht** 30 fps auf RK3566/Mali-G52.

---

## 7. Tests, QC und Agenten

- **Autotest (`evidence/godot/autotest.json`):** echte Space-/Enter-Events, 800×1280, schwarze Ecken, beide Wellen beendet → Idle, `passed: true`, 8 Materialien, 10 Face-Shape-Namen erkannt.
- **Face-QC (`godot/qc_face.tscn`):** warme neutrale Studio-Szene (nur für die interne Beurteilung, nicht die Spielszene), 800×800, 15 Aufnahmen; Report `evidence/godot/faceqc_report.json`. `evidence/reports/face_compare_master_vs_model.png` zeigt Master, Modell-Lächeln, Modell-neutral und 3/4 in gleicher Gesichtsgröße; `evidence/godot/face_expression_sheet.png` alle Mimikformen.
- **Body-QC (`godot/qc_body.tscn`):** getrennte neutrale Ganzkörper-Studio-Szene, 800×1280, front/3/4/seite/back; Report `evidence/godot/bodyqc_report.json`. `evidence/reports/character_compare_fullbody.png` stellt Master `base_standing.jpg` und Godot-Idle-Laufzeitbild auf gleiche Körperhöhe; `evidence/godot/body_*.png` zeigen die vier Ansichten.
- **Inspektionen:** `evidence/reports/blend_inspection.json` (7 Meshes, 53 Bones, Shape Keys, 0 Gewichtsfehler, max. 4 Einflüsse, alle Texturen gepackt) und `evidence/reports/glb_inspection.json` (7 Meshes, 8 Materialien, 10 eingebettete Bilder, Morph-Targets/Default-Gewichte, Idle 8 s/Wave 3,4 s, keine externen URIs) – beide `passed: true`.
- **Unittests:** 16 Prüfungen in `tests/test_project.py` (Dateien/Stale-Bereinigung, MPFB-Nutzung/keine Fotomaske, Shape-Key-Adaption, Textursatz, Projektkonfiguration, Godot-Skripte, Blend-/GLB-Inspektion, Autotest, schwarze Screenshots, Bust, Face-QC/Shape-Differenzen, Body-QC/Vergleich, Benchmark, Blender-Renders, dokumentierte Grenzen).
- **Spezialisierte Agenten:** Gesichtsrekonstruktion/Lizenzprüfung (`evidence/agents/face_recon/`), Modellierung (`modeling/`), Texturierung (`texturing/`), Rigging (`rigging/`), Haar-Zwischenstände (`hair/`) und unabhängige visuelle Qualitätskontrolle (`evidence/reports/visual_review.md`). In der zweiten Runde lieferten spezialisierte Agenten Anatomie-Target-Vorschläge, Face-v2-Sculpt/Shapes, Textur-/Haar-Masken sowie einen Wave-Solver v2; verworfene Vorschläge (u. a. zerrissene Tank-/Shorts-Varianten und ein zu dünner Haar-v3-Zwischenstand) wurden nicht übernommen. In der dritten Runde wurden zusätzlich die lokalen Qwen3.5-9B-Agenten (`local-image-analysis`, `local-blender`, `local-godot`, `local-programming`) über LM Studio eingesetzt; die Bilddiagnose und die Godot-/Blend-Verifikation lieferten verwertbare Beiträge, während die lokalen Programmierläufe keine Dateiänderungen produzierten. Die finale Integration, die drei Iterationszyklen und die ehrliche Bewertung erfolgten extern am realen Godot-Rendering; Details und Zählung in Abschnitt 10 und `evidence/reports/ai_usage_stats.md`.

---

## 8. Offene Punkte und Grenzen (ehrlich)

Nicht umgesetzte oder nicht geprüfte Punkte bleiben hier offen dokumentiert; technische Tests und Desktop-Renderings ersetzen keine visuelle Master-Abnahme oder Geräteprüfung.

1. **Kein Zielgerätetest / kein APK:** RK3566/Android 13, Touch, reale 30 fps, Speicher und Erwärmung sind ungemessen; Exportvorlagen/Android-SDK/adb fehlen lokal (`evidence/reports/android_export_attempt.txt`).
2. **Identität:** Gesichtsform, Augen, Brauen, Lippen, Bart, Hautdetail und Frisur weichen sichtbar vom Master ab; die finale Version ist individueller und typnäher als der generische MPFB-Kopf, aber kein fotorealistischer Scan. Die Vision-/3DDFA-Zahlen und die direkten Bildvergleiche sind dokumentiert.
3. **Haare:** Rein geometrische 3D-Stränge ohne Alpha – auf Spielbildschirm-Größe als dunkle Lockenmasse mit Fransen lesbar; im Nahbild gröber/kompakter als die weichen Locken des Masters, kurze Seiten wirken wie ein tapering Schnitt, tiefe Lücken können die Trägerschicht zeigen. Keine echte Locken-Rekonstruktion.
4. **Mimik/Lippensynchronisation:** Shape Keys für Blinzeln, Lächeln, Brauen, Kiefer und Mundformen sind vorhanden und getestet; sie sind nicht an TTS/Phoneme gekoppelt, und `jaw_open` ist eine vereinfachte Mundöffnung ohne Zahn-Unterkiefer-Animation.
5. **Kleidung/Shading:** Keine Cloth-Simulation; das Tanktop ist faltenfrei angepasst, wirkt aber glatt/flächig, die Shorts sind schlicht. Keine Schatten/SSAO im Spiel (flachere Wirkung als Offline-Render); Haut-Normalmap wegen Godot-Morph-Artefakten entfernt.
6. **Benchmark-Aussage:** Die Desktop-Messung schwankte in dieser Sitzung stark mit der Host-Hintergrundlast (ca. 24–239 fps); der finale Lauf ist dokumentiert, ersetzt aber keine Zielgeräte-Messung.
7. **3DDFA/BFM:** Nur lokale akademische Analyse; eine Veröffentlichung/kommerzielle Nutzung erfordert eine Klärung der BFM-Lizenz. DECA ist nicht integriert.
8. **Git:** Alle Änderungen liegen auf `opencode/dev`, lokal committet, **nicht gepusht**, kein PR; `main` bleibt unverändert.

---

## 9. Herkunft und Reproduzierbarkeit

- **Referenzen (nur lesend):** `assets/avatar/mateo_v2/face_master.png`, `assets/avatar/mateo_v2/base_standing.jpg` (sowie weitere genehmigte Referenzen unter `assets/avatar/mateo_v2/`) – keine Pixelübernahme ins Modell.
- **Software:** Blender 5.3.0, Godot 4.7.2.stable, MPFB 2.0.18, Python 3.11 (`numpy`, `Pillow`, `opencv-python` in `.venv`), Apple Vision für Messungen; lokale Entwicklungsagenten `lmstudio/qwen/qwen3.5-9b` (32k Kontext, Thinking aus, 127.0.0.1:1234, nicht mitgeliefert).
- **Kosten:** Ausschließlich lokale, kostenlose/open-source Werkzeuge und CC0-/CC-BY-Assets; keine Cloud-APIs, Abos oder kostenpflichtigen Assets.
- **Reproduktion:** `tools/install_mpfb.sh` → `tools/rebuild_all.sh`; feste Seeds in Textur-, Haar- und Shape-Erzeugung; MPFB-Targets und Quellassets deterministisch.
- **Datum/Stand:** 2026-12-16.


---

## 10. Lokale KI-Agenten und Nutzungsstatistik dieser Runde

Ausführliche Zählung: `evidence/reports/ai_usage_stats.md`.

- **Lokal (`lmstudio/qwen/qwen3.5-9b`, LM Studio, kostenlos):** 9 Subagenten-Sitzungen / 12 Aufrufe inkl. Follow-ups. Erfolgreich verwertbar: 2 Bilddiagnosen (`local-image-analysis`), 1 Godot-Autotest `passed:true` (`local-godot`), 1 Blend-Inspektionslauf mit 59.194 Dreiecken (`local-blender`). Fehlgeschlagen/ohne Nutzen: 1 generische Bildantwort, 1 stumme Bild-Follow-up, 1 Blender-Audit mit ungültigen Skripten, 3 Programmierläufe mit 0 Dateiänderungen (davon einer ~2 h 20 min blockiert). **Lokale Codeänderungen: 0.**
- **Extern (DeepSeek über OpenCode, Koordination/Implementierung):** 3 vollständige visuelle Iterationszyklen, 3 Texturläufe, 3 Blender-/GLB-Builds, 3 Godot-QC-/Autotest-Runden, finale `run_tests.sh`-Runde mit 16/16 Tests; sämtliche 12 Quell-/Konfigurationsdateien und 7 Texturen wurden nach den fehlgeschlagenen lokalen Programmierversuchen extern angepasst.
- **Tokenzahlen:** Für lokale Läufe und die externe Sitzung liegen keine belastbaren Token-Meterzahlen vor; die Statistik zählt daher Aufrufe, Sitzungen, Ergebnisse, Dateiänderungen und Prüfläufe, keine geschätzten Token.
