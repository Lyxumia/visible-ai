# MATEO VIEW – funktionsfähiger 3D-Prototyp für den FYD-09-Zylinder

Zentraler Projektordner: `~/Visible AI/mateo-view/`  
Stand: 2026-12-16 · Branch `opencode/dev` · Basis-Commit `9c59e8b` (Projektordner `mateo-view/` lokal committet, nicht gepusht)  
Zielhardware: Android 13, RK3566, Mali-G52, 4 GB RAM, Porträtauflösung 800 × 1280, schwarzer Hintergrund.  
Die produktive Mateo-Installation, `data/`, `app/`, `web/` und die freigegebenen Referenzen wurden **nicht** verändert oder kopiert; die vorhandenen Referenzbilder werden nur lesend verwendet.

> **Kurzstatus:** Bearbeitbares, vollständig geriggtes Blender-Modell (53 Bones, 59.480 Dreiecke) und ausführbare Godot-4.7-Szene mit `Idle`- und `Wave`-Animation sind fertig und lokal getestet. Die Godot-Szene läuft mit 800 × 1280, schwarzem Hintergrund, Tastatur-/Touch-Auslösung und nachweislich funktionierendem Winken. Ein echter Test auf dem RK3566-/Android-13-Zielgerät sowie ein APK-Build stehen noch aus (keine Exportvorlagen/Android-SDK/adb auf diesem Mac; siehe **Offene Punkte**).

---

## 1. Ergebnis auf einen Blick

| Bereich | Umgesetzt |
|---|---|
| 3D-Modell | `blender/mateo_view.blend` (Blender 5.3.0), 7 skinned Meshes, 53 Bones, 7 Materialien, 59.480 Dreiecke, 1,89 m Körpergröße |
| Gesicht | Freigegebenes Mastergesicht `assets/avatar/mateo_v2/face_master.png` als Gesichtsprojektion + 3D-Relief (Nase, Brauen, Lippen, Kinn, Wangen); Kernpixel des Masters bleiben unverändert |
| Frisur | 242 prozedurale Locken-Clumps + Haarkappe, dunkelbraun, lockige Silhouette und Hinterkopf-/Nackenabdeckung |
| Körper | Athletische Proportionen, definierte Arme/Beine, Hände mit 5 Fingern (3 Glieder inkl. Daumen), Füße mit Zehen; Haut mit natürlicher Körperbehaarung (prozedurale Textur) |
| Bekleidung | Weißes geripptes Muskelshirt (Tanktop) mit Hals-/Armausschnitt und Saumbindung; helle, cremefarbene kurze Hose als wasserdichtes Voxel-Union-Mesh mit Zuggummi, Kordeln, Fließ- und Tasennaht |
| Animation | `Idle` 8,0 s Loop (Atmung, Gewichtsverlagerung, Kopf-/Schulterbewegung), `Wave` 3,4 s (Arm heben, 3 Wellenbewegungen mit Handgelenk-Nacheilung, Arm senken); 30 fps gebacken |
| Godot-Szene | `godot/main.tscn`, Godot 4.7.2, GL Compatibility, 800 × 1280, schwarzer Hintergrund, 30-fps-Limit, 4 schattenlose Directional-Lights, 10 Draw Calls |
| Steuerung | `LEERTASTE`, `ENTER`, `W` und Linksklick/Touch lösen `Wave` aus; danach automatisch zurück zu `Idle` |
| Tests | Godot-Autotest (echte Tastaturereignisse über die Input-Pipeline, Screenshots, Rückkehr zu Idle), Desktop-Benchmark, Blender-/GLB-Inspektion, 11 `unittest`-Prüfungen – alle grün |
| Nachweise | `evidence/renders/` (11 Blender-Stills), `evidence/godot/` (Godot-Screenshots + JSON), `evidence/reports/` (Inspektionen, Testausgabe) |

---

## 2. Schnellstart

```bash
# Interaktive Simulation (Fenster 800 × 1280, 30-fps-Limit)
cd ~/Visible\ AI/mateo-view
./tools/run_demo.sh

# Alternativ direkt
godot --path godot --resolution 800x1280

# Kompletter lokaler Testlauf (Import, Autotest, Benchmark, Inspektionen, unittest)
./tools/run_tests.sh

# Alles von Grund auf neu bauen (Texturen -> Blender/GLB -> Renders -> Tests)
./tools/rebuild_all.sh
```

Voraussetzungen: Godot 4.7.2 (`godot` im `PATH`), Blender 5.3 (`/Applications/Blender.app/Contents/MacOS/Blender` oder `BLENDER_BIN`), Python-Umgebung mit `numpy`, `Pillow`, `opencv-python` (vorhandene `.venv`). Keine Netz-, Cloud- oder kostenpflichtigen Dienste.

**Bedienung in Godot:** `LEERTASTE` / `ENTER` / `W` / Linksklick / Touch → Mateo winkt mit der linken Hand (vom Betrachter aus rechts). Während des Winkens werden weitere Auslösungen ignoriert; nach 3,4 s blendet die Szene mit 0,3 s Crossfade zurück in `Idle`. Der Hinweistext unten blendet während des Winkens ab.

---

## 3. Projektstruktur (ein zentraler Ordner)

```
mateo-view/
├── README.md
├── assets/textures/               # 9 Quelltexturen (Gesicht, Haut, Haare, Stoff + Normal Maps)
├── blender/
│   ├── build_mateo.py             # reproduzierbarer Generator: Meshes, Rig, Gewichte, Actions, Studio, GLB
│   ├── render_stills.py           # EEVEE-Verifikationsrenderings
│   └── mateo_view.blend           # bearbeitbares Modell inkl. gepackter Texturen, Studio, Actions
├── godot/
│   ├── project.godot              # 800×1280, gl_compatibility, max_fps=30, Audio/Netz nicht nötig
│   ├── main.tscn                  # Testszene: Character-Instanz + UI-Hinweis, Skript
│   ├── scripts/main.gd            # Bühne, Material-Feintuning, Input, Animation, Test-Hooks
│   ├── assets/mateo_view.glb      # skinned GLB mit Idle/Wave und 9 eingebetteten Texturen
│   └── export_presets.cfg         # Android-Preset (arm64-v8a, minSdk 33, targetSdk 35, Porträt)
├── tools/
│   ├── generate_textures.py       # Texturen aus Mastergesicht + lokaler prozeduraler Erzeugung
│   ├── verify_blend.py            # Blender-Struktur-/Gewichtsprüfung
│   ├── verify_glb.py              # GLB-Inspektion (stdin-frei, nur Standardbibliothek)
│   ├── run_tests.sh, rebuild_all.sh, run_demo.sh
│   └── make_contact_sheets.py
├── tests/test_project.py          # 11 lokale unittest-Prüfungen
├── evidence/
│   ├── renders/                   # Blender-Stills + Kontaktbogen
│   ├── godot/                     # Godot-Screenshots, autotest.json, benchmark.json, capture_bust.json
│   └── reports/                   # blend_inspection.json, glb_inspection.json, test_output.txt
└── work/                          # temporäre Logs/Arbeitsstände (per .gitignore ausgeschlossen)
```

Die einzige Kopie des Projekts liegt in `mateo-view/`. Referenzen außerhalb des Ordners werden nur lesend verwendet:
`assets/avatar/mateo_v2/face_master.png` (Mastergesicht) und `assets/avatar/mateo_v2/base_standing.jpg` (Körper-/Outfit-Referenz).

---

## 4. 3D-Modell im Detail

### 4.1 Gesicht und Identität
- Das freigegebene Mastergesicht wird als **orthogonale Projektion** auf die vordere Kopfhälfte gemappt (`FACE_SCALE = 0,000415 m/px`, Kinn bei z = 1,570 m). Der zentrale Gesichtsbereich (Zeilen 80–620, Spalten 400–630: Augen, Nase, Mund, Bart, Wangen) ist pixelgleich mit `face_master.png`; nur der Studio-Wandrand außerhalb der Kopf-Silhouette wird für die 3D-Kanten mit Haar-/Hautfarbe fortgesetzt.
- Die Kopfgeometrie folgt der Foto-Silhouette (Stirn, Wangen, Kinn, Ohrenansatz) und erhält ein **3D-Relief** für Nase, Nasenbrücke, Brauenwulst, Augenhöhlen, Wangenknochen, Lippen und Kinn. Dadurch bleibt die Identität in Frontalansicht erhalten und gewinnt bei Drehung/Relieflicht an Plastizität.
- Der Hinterkopf ist als Hautschale geschlossen; die Haarkappe und 242 feinere Locken-Clumps (10 Segmente, 6 Seiten, flexibel gebogene Teilspiralen) bedecken Oberkopf, Seiten, Hinterkopf und Nacken.

### 4.2 Körper, Hände, Füße, Behaarung
- Torso, Hals, Arme, Deltoide und Beine werden zunächst als geschlossene Loft-Volumen erzeugt, dann per Voxel-Remesh (5 mm) zu **einem organischen Haut-Mesh** verschmolzen, geglättet und auf 9.792 Dreiecke dezimiert. Die Hautgewichte werden per Data Transfer von den Quellflächen übernommen und über die verschmolzene Topologie geglättet; die Hauttexturen nutzen eine nahtlose, periodische Box-Projektion (36-cm-Kachel), sodass keine UV-Streifen oder Nähte an Armen und Achseln entstehen. Dadurch gibt es keine freiliegenden Kugelgelenke oder Nähte an Schultern, Hals und Achseln. Hände, Füße und die rückwärtige Kopfschale bleiben als eigenes skinned Mesh `Mateo_Extremities` erhalten.
- Natürliche Körperbehaarung entsteht über eine tilebare 1024²-Hauttextur mit 13.000 feinen, leicht gekräuselten Haarstrichen für Arme/Beine, 950 für Torso/Hals und 220 für Hände/Füße.
- Hände besitzen fünf Finger mit je drei Phalanx-Knochen (Daumen ebenfalls 3), Füße fünf Zehen mit Fuß- und Zehenknochen.

### 4.3 Kleidung
- **Tanktop:** parametrische Fläche entlang der Torso-Radien mit rundem U-förmigem Halsausschnitt (Ausschnittstiefe bis z = 1,466 m, Träger bis über die Schulter), Armausschnitten, Saumbindung und Faltenwurf; feine Rippstruktur als Baumwolltextur (Albedo + Normal Map).
- **Shorts:** drei geschlossene Quellvolumina (Hüftschale, zwei Beinröhren, Crotch-Gusset) werden per Voxel-Remesh (5 mm) vereinigt, geglättet und auf 4.284 Dreiecke dezimiert. Dadurch gibt es keine überlappenden Nähte oder durchscheinende Haut. Fließ-, Taschen- und Kordel-Details sind als dünne, auf die Oberfläche projizierte Geometrie (BVH-Raycast) umgesetzt. Die Hose ist über `hips`/`thigh.L`/`thigh.R` gewichtet.

### 4.4 Rig und Gewichte
- `Mateo_Rig`: 53 Bones — `root`, `hips`, `spine`, `spine1`, `chest`, `neck`, `head`; je Seite `shoulder`, `upper_arm`, `forearm`, `hand`; 5 Finger × 3 Bones; `thigh`, `shin`, `foot`, `toe`.
- Alle sieben Meshes sind über einen `ARMATURE`-Modifier an `Mateo_Rig` gebunden. Prüfung: 0 ungewichtete Vertices, 0 ungültige Vertexgruppen, Gewichtssumme überall 1,0, maximal 4 Einflüsse pro Vertex.
- Mesh-Übersicht (aus `evidence/reports/blend_inspection.json`):

| Mesh | Vertices | Dreiecke | Material(ien) |
|---|---:|---:|---|
| `Mateo_Body` (verschmolzener Kern) | 4.898 | 9.792 | `M_Skin_Body`, `M_Skin_Limbs` |
| `Mateo_Extremities` (Hände, Füße, Kopfhinterkopf) | 3.466 | 6.700 | `M_Skin_Body`, `M_Skin_Hands` |
| `Mateo_Face` | 1.404 | 2.660 | `M_Face_Master` |
| `Mateo_Hair` | 15.676 | 30.288 | `M_Hair_Curls` |
| `Mateo_TankTop` | 2.744 | 4.802 | `M_TankTop` |
| `Mateo_Shorts` | 2.144 | 4.284 | `M_Shorts` |
| `Mateo_Drawstrings` | 487 | 954 | `M_Shorts` |
| **Gesamt** | **30.819** | **59.480** | **7 Materialien** |

(Dreieckszahlen im Blender-Mesh; das GLB enthält 38.305 glTF-Vertices und 59.480 Dreiecke.)

### 4.5 Animationen
- **`Idle` (8,0 s Loop, 240 Frames @ 30 fps):** sinusförmige Atmung (Brustkorb-/Schulterhebung, ca. 4 s Periode), langsame Gewichtsverlagerung/Torsoneigung (8 s), dezente Kopf- und Armbewegung, Füße bleiben ruhig stehen.
- **`Wave` (3,4 s, 102 Frames @ 30 fps):** linke Hand (Betrachter rechts) wird innerhalb von 0,62 s seitlich auf Kopfniveau angehoben (ca. 49° Oberarm-Abduktion, schont die Achselpartie), Unterarm und Hand schwingen mit 1,75 Hz (3 Wellen) seitlich, Handgelenk läuft mit Phasenversatz nach; der Oberkörper lehnt sich leicht mit, der Kopf neigt sich mit; Rückkehr in den Ruhezustand. Anfang und Ende sind neutral, damit Crossfades sauber sind.
- Beide Actions sind im `.blend` und als GLB-Animationen enthalten (`Idle` 159 Kanäle/8,0 s, `Wave` 159 Kanäle/3,4 s).

---

## 5. Godot-Simulation und Zielgeräte-Optimierung

- **Auflösung/Framing:** Viewport und Fenster 800 × 1280, `stretch/mode="canvas_items"`, `aspect="keep"`, feste 800 × 1280. Kamera: Perspektive 31° FOV bei z = 4,16 m; Figur füllt ca. 82 % der Höhe, unter den Füßen bleibt Raum für den Hinweis. `--view=bust` ist nur für Nahaufnahmen/Evidence vorgesehen.
- **Renderer:** `gl_compatibility` (OpenGL ES 3 / Desktop OpenGL 3.3), bewusst für Mali-G52/RK3566 statt Vulkan/Forward+; MSAA aus, FXAA aus, keine Schatten, keine Reflexionen, kein Postprocessing außer AgX-Tonemapping.
- **Beleuchtung:** 4 schattenlose Directional-Lichter (warmes Key von links vorn, kühles Fill, zwei Rim-Lichter) + Ambient im WorldEnvironment. Keine dynamischen Schatten, kein SSAO/SSR/Glow.
- **Materialien:** 7 `StandardMaterial3D`, 9 Texturen (max. 1024²), `TEXTURE_FILTER_LINEAR_WITH_MIPMAPS`, kein Alpha-Blending (Tank/Shorts doppelseitig per Cull-Mode). Keine Shader-/Script-Sonderpfade.
- **30-fps-Ziel:** `application/run/max_fps=30`, Vsync an. Auf dem Zielgerät ist das Frame-Budget 33,3 ms; die Szene ist mit 59.526 Primitives, 10 Draw Calls und ca. 44,5 MiB Videospielspeicher sehr leichtgewichtig. Der Desktop-Benchmark (siehe unten) zeigt auf Apple M3 deutlich Reserve, **ersetzt aber keinen RK3566-Test**.
- **Android-Preset:** `godot/export_presets.cfg` ist vorhanden (Paket `ai.visible.mateoview`, `arm64-v8a`, minSdk 33 = Android 13, targetSdk 35, Porträt, immersiv, keine Netzwerk-/Internet-Berechtigungen).

### Messung (Desktop, kein Zielgerät)
`evidence/godot/benchmark.json` — Godot 4.7.2, GL Compatibility, 800 × 1280, Vsync aus, `Engine.max_fps=0`, 6,0 s Laufzeit inkl. laufendem `Wave`:

| Kennzahl | Wert |
|---|---:|
| Frames / Dauer | 1.687 / 6,003 s |
| Durchsatz | **281,0 fps** |
| Frame-Zeit Ø | 3,56 ms |
| Median / p95 / p99 | 3,40 / **4,59** / 5,69 ms |
| Minimum / Maximum | 2,72 / 17,09 ms |
| Draw Calls / Primitives | 10 / 59.526 |
| Texturspeicher / Videospeicher | 35,1 / 44,5 MiB |
| Host | Apple M3 (macOS), Metal/OpenGL-Compatibility-Treiber |

**Einordnung:** Das ist ein Desktop-Nachweis, dass die Szene sehr leicht ist und das 30-fps-Budget um ein Vielfaches unterschreitet. Eine Aussage „30 fps auf RK3566/Mali-G52“ ist damit **nicht** belegt; dafür ist ein Lauf auf dem echten FYD-09-Gerät mit Android 13 nötig (offen).

---

## 6. Tests und Nachweise

### 6.1 Godot-Autotest (`evidence/godot/autotest.json`)
Der Lauf startet die echte Szene im Fenster (800 × 1280) und prüft:
1. Import/Instanziierung: Character vorhanden, `AnimationPlayer` mit `Idle` (8,0 s) und `Wave` (3,4 s), 7 Materialien gefunden.
2. Screenshot `godot_idle_full.png`: 800 × 1280, Ecken schwarz.
3. **Echtes Tastaturereignis** `LEERTASTE` über `Input.parse_input_event` → `_unhandled_input` → Status `wave`, Zähler 1, Animation `Wave`.
4. Screenshots `godot_wave_a.png` (1,05 s), `godot_wave_b.png` (+0,28 s), `godot_wave_peak.png`.
5. `animation_finished("Wave")` → Rückkehr zu `Idle`, Crossfade 0,3 s; Screenshot `godot_idle_after.png`.
6. Zweiter Trigger über `ENTER` → Zähler 2, erneut `Wave`, danach wieder `Idle`.
7. Alle Prüfungen in `checks` sind `true`, `passed: true`.

Zusätzlich: `--capture=... --view=bust` erzeugt `godot_bust_idle.png` (800 × 1280) für die Gesichts-/Materialprüfung.

### 6.2 Blender-Renderings (`evidence/renders/`)
Mit `blender/render_stills.py` (EEVEE, 48 Samples, 800 × 1280, AgX, Belichtung −0,9) erzeugt:
`blender_idle_front.png`, `blender_idle_breath.png`, `blender_wave_raise.png`, `blender_wave_a.png`, `blender_wave_b.png`, `blender_wave_return.png`, `blender_closeup.png`, `blender_closeup_wave.png`, `blender_idle_threequarter.png`, `blender_idle_side.png`, `blender_idle_back.png`.
Die Tests prüfen, dass die Atemframe sich sichtbar von Frame 0 unterscheidet und die Winkelframe im oberen rechten Quadranten eine erhobene Hand zeigt.

### 6.3 Struktur- und Artefaktprüfungen
- `evidence/reports/blend_inspection.json`: 53 Bones, Actions `Idle`/`Wave`, 7 Meshes, 0 Gewichtsfehler, alle Texturen gepackt, Studio vollständig; `passed: true`.
- `evidence/reports/glb_inspection.json`: 7 Meshes, 7 Materialien, 9 eingebettete PNGs, 53 Joints, 59.480 Dreiecke, 2 Animationen, keine externen URIs; `passed: true`.
- `tests/test_project.py`: 11 Tests (Dateien, Texturen/Master-Pixel, Projektkonfiguration, Input-Code, Inspektionen, Autotest-JSON, Screenshotgröße/schwarze Ecken, Bust-Capture, Benchmark-Budget, Blender-Renderings). Ergebnis: `evidence/reports/test_output.txt`.
- Unabhängige visuelle Prüfungen (Zusammenfassung in `evidence/reports/visual_review.md`): Runde 1 bewertete den frühen Zwischenstand als nicht fotorealistisch; Runde 2 nach der Überarbeitung stufte den Stand als vertretbaren technischen 3D-Laufzeit-Prototyp mit klaren Stilisierungsgrenzen ein. Auf die Nachprüfung hin wurden Winkwinkel/Gewichte und die Arm-UVs (Box-Projektion) nochmals verbessert.
- Android-Exportversuch: In dieser Umgebung sind **keine** Godot-Exportvorlagen (`~/Library/Application Support/Godot/export_templates/4.7.2.stable/`) und kein Android-SDK/adb installiert; der Export bricht vor der APK-Erzeugung ab (siehe `evidence/reports/android_export_attempt.txt`). Das Preset selbst wird von Godot erkannt.

---

## 7. Offene Punkte und Grenzen (ehrlich)

1. **Kein Zielgerätetest / kein APK:** Ein Lauf auf dem echten RK3566-Android-13-Gerät (FYD-09) mit 800 × 1280, Touchsteuerung und gemessenen 30 fps steht aus. Der Desktop-Benchmark (Apple M3, 281,0 fps Durchsatz) ist kein Ersatz. Godot-Exportvorlagen und Android-SDK/adb fehlen lokal; das Android-Preset ist vorbereitet, aber nicht als APK gebaut.
2. **Fotorealismus-Grad:** Gesicht und Identität kommen direkt aus dem freigegebenen Mastergesicht und wirken fotorealistisch; Körper, Hände/Füße, Haarlocken und Kleidung sind prozedurale 3D-Geometrie mit generierten Texturen. Das ist ein funktionsfähiger, geriggter 3D-Prototyp, **kein** vollständig fotorealistisches Scan-/Produktions-Asset. Die unabhängige visuelle Prüfung (`mateo-visual`) auf einem früheren Zwischenstand bewertete den Look als „nicht fotorealistisch“; die wichtigsten damals genannten Punkte wurden danach adressiert (verschmolzener organischer Körper statt Kugelgelenke, feinere Locken, höherer U-Ausschnitt, geglättete Gewichte, nahtlose Box-UVs/tilebare Hauttextur, vereinigte Shorts, sanftere Winkarme). Eine Nachprüfung bestätigte die Verbesserungen, bewertet den Stand aber weiterhin nur als technischen/prozeduralen Platzhalter mit Stilisierungsgrenzen, nicht als fotorealistisches Produktions-Asset. Es bleiben sichtbare Grenzen: Haarlocken und Stofffalten wirken stilisiert, Hände/Füße sowie Handgelenk-/Knöchelübergänge sind vereinfacht, der Übergang vom projizierten Gesicht zum Hals ist eine Texturgrenze.
3. **Gesichtsanimation:** Im Prototyp gibt es keine Blinzellippen-/Visem-Steuerung und keine Mimik-Blendshapes; das Gesicht ist ein projiziertes Master-Textur-Relief. Das Masterfoto bringt seine eigene Lichtstimmung mit (Key von links), die im Studio bewusst nachgeführt wird.
4. **Körperproportionen/Anatomie:** Der Körper ist schlank-athletisch modelliert, aber nicht skaliert aus einem 3D-Scan; Schulter-/Deltoid-Übergänge und Knie/Fuß-Übergänge wirken teilweise noch wie ein hochwertiges Mannequin. Seiten-/Rückansicht ist geschlossen, aber weniger detailliert als die Frontalansicht.
5. **Kleidung:** Keine Cloth-Simulation und kein Sculpting; Falten sind mathematisch erzeugt. Die kurze Hose hat einen leichten Crotch-/Gusset-Volumeneffekt, der als Stofffalte lesbar ist, aber noch nicht perfekt natürlich wirkt. Die Nähte sind dünne aufprojizierte Geometrie; das Tanktop bleibt eine eng anliegende parametrische Hülle.
6. **Körperbehaarung:** Als Textur (feine Striche) umgesetzt, kein Hair-Card-/Strand-Rendering; in Nahaufnahme dadurch weniger realistisch als im Vollbild.
7. **Android-Optimierung:** Renderer, Auflösung, Polybudget, Draw Calls, Texturgrößen und fehlende Schatten sind auf Mali-G52 ausgelegt; die tatsächliche GPU-Zeit, Thermik und Dauer-Framerate auf RK3566 sind ungemessen.
8. **Git-Übergabe:** Die Dateien liegen auf `opencode/dev` über Basis-Commit `9c59e8b`; der Ordner `mateo-view/` ist lokal committet, aber nicht gepusht und noch kein PR. Der exakte Commit-Hash steht in der Übergabe. Vor einem Push sind Secret-/Pfadscan und die Projektregeln aus `AGENTS.md` anzuwenden (keine `data/`-Inhalte, keine echten LAN-IPs/Hostnamen in diesem Ordner enthalten).

---

## 8. Herkunft und Reproduzierbarkeit

- **Mastergesicht:** `assets/avatar/mateo_v2/face_master.png` (unverändert gelesen; Kernpixel via Test abgesichert).
- **Körperreferenz:** `assets/avatar/mateo_v2/base_standing.jpg` (nur als Proportionen-/Farb-/Outfit-Referenz; keine Kopie im Projekt).
- **Software:** Blender 5.3.0 (lokal), Godot 4.7.2.stable (lokal), Python 3.11 mit `numpy`, `Pillow`, `opencv-python` (vorhandene `.venv`), `ffmpeg` nicht benötigt.
- **Keine kostenpflichtigen Dienste/Assets:** Alle Texturen werden aus dem lokalen Mastergesicht und prozedural erzeugt; keine Cloud-APIs, keine externen Modelle, keine zusätzlichen Kontingente.
- **Determinismus:** `generate_textures.py` und `build_mateo.py` verwenden feste Seeds; `tools/rebuild_all.sh` baut alles reproduzierbar neu.
- **Datum/Stand:** 2026-12-16. Bei späteren Änderungen bitte `tools/rebuild_all.sh` und `tests/test_project.py` erneut ausführen und die Evidence-Dateien aktualisieren.
