# MATEO VIEW – anatomisch realistischer MPFB2-3D-Prototyp für den FYD-09-Zylinder

Zentraler Projektordner: `~/Visible AI/mateo-view/`  
Stand: 2026-12-16 · Branch `opencode/dev`  
Zielhardware: Android 13, RK3566, Mali-G52, 4 GB RAM, Porträt 800 × 1280, schwarzer Hintergrund.  
Die produktive Mateo-Installation, `data/`, `app/`, `web/` und die freigegebenen Referenzen wurden **nicht** verändert; die Referenzbilder dienen nur lesend als Vorlage.

> **Kurzstatus:** Der frühere prozedurale Mannequin-Körper wurde vollständig durch ein **MPFB2-/MakeHuman-Modell** ersetzt (53-Bone-`game_engine`-Rig, 6 Meshes, 37.028 Dreiecke, 1,843 m). Gesicht, Bart, Frisur, Teint und Körper wurden anhand der Referenzen modelliert und texturiert – **ohne Fotomaske**. Die Godot-4.7-Szene läuft weiterhin mit 800 × 1280, schwarzem Hintergrund, Tastatur-/Touch-Auslösung und nachweislich funktionierendem `Idle`/`Wave` (einschließlich Handfläche zum Betrachter). Ein echter Lauf auf dem RK3566-/Android-13-Zielgerät und ein APK-Build stehen weiter aus (keine Exportvorlagen/Android-SDK/adb auf diesem Mac).

---

## 1. Ergebnis auf einen Blick

| Bereich | Umsetzung |
|---|---|
| Menschmodell | **MPFB2 2.0.18** (MakeHuman für Blender) mit `game_engine`-Rig (53 Bones), 6 skinned Meshes, 6 Materialien, **37.028 Dreiecke**, 19.476 Vertices, 1,843 m Körpergröße |
| Gesicht | MPFB-Morph-Targets: 47 Detail-Targets + 2 Expression-Units (`mouth-corner-puller`, `mouth-elevation`) für freundliches Lächeln, kräftige Kiefer, definierte Jochbögen, mittelbreite Nase – **keine Fotomaske**, keine projizierten Referenzpixel |
| Teint & Bart | Abgeleitete 1024²-Hauttextur mit warmem mediterranem/olivem Tan, dezentem Körperhaar und **in die Haut gebackenem 3-Tage-Bart inkl. Schnurrbart** (kein Alpha-Karten-Bart) |
| Frisur | MPFB-`short02`-Haar (CC0), dunkelbraun/Espresso eingefärbt, leicht aufgelockert/volumiger; keine prozeduralen „Nudel“-Locken mehr |
| Augen/Brauen | Niedrigpoly-Augen mit dunkelbrauner Iris, kräftige dunkelbraune Brauen (keine künstlichen Wimpernkarten) |
| Körper | Anatomisch zusammenhängendes MPFB-Mesh mit Händen, Fingern, Zehen, natürlicher Muskulatur und Körperbehaarung; athletisch-schlanker V-Taper; barfuß |
| Kleidung | Weißes geripptes Tanktop (MPFB-`elvs_male_athletic_tank1`, CC-BY Elvaerwyn, auf 5.600 Dreiecke reduziert, warmweiß); cremefarbene kurze Hose (MPFB-`elvs_male_swim_shorts1`, CC-BY Elvaerwyn, auf Mid-Thigh gekürzt, glockenfrei verjüngt, umgefärbt) |
| Animation | `Idle` 8,0 s Loop (Atmung, Gewichtsverlagerung, Kopf/Arme), `Wave` 3,4 s (48° Abduktion, Ellbogen gebeugt, 3 Wellen mit 1,75 Hz, Unterarm-Supination ~55° → Handfläche zum Betrachter); 30 fps gebacken |
| Godot-Szene | `godot/main.tscn`, Godot 4.7.2, GL Compatibility, 800 × 1280, schwarz, 30-fps-Limit, 4 schattenlose Directional-Lights, Laufzeit-Alpha-Optimierung (Alpha Scissor für Haar/Brauen) |
| Steuerung | `LEERTASTE`, `ENTER`, `W`, Linksklick/Touch → `Wave`; danach Crossfade zurück zu `Idle` |
| Messung (Desktop) | 356,1 fps Durchsatz, 2,81 ms Ø, p95 6,37 ms, max. 11,86 ms, **7 Draw Calls**, 36.978 Primitives, ca. 46 MB Textur- / 55 MB Videospeicher (`evidence/godot/benchmark.json`, Apple M3 – kein Zielgerät) |
| Tests | Godot-Autotest (echte Space-/Enter-Events, 800 × 1280, Rückkehr zu Idle) + 12 `unittest`-Prüfungen + Blender-/GLB-Inspektion – alle grün |

---

## 2. MPFB2-Installation und Assets

Alle Komponenten sind kostenlos/open source und wurden lokal in Blenders Benutzerprofil installiert – **nicht** in dieses Repository kopiert:

| Komponente | Version | Ort | Lizenz |
|---|---|---|---|
| MPFB2 (Blender-Extension `bl_ext.user_default.mpfb`) | 2.0.18 (SHA-256 `c075b3e9…a2dad`) | `~/Library/Application Support/Blender/5.3/extensions/user_default/mpfb` | GPL-3.0-or-later |
| MakeHuman system assets | 2024 | `…/extensions/.user/user_default/mpfb/data/` | CC0 |
| shirts03 (Tanktop-Basis) | 2024 | ebd. | CC-BY (Elvaerwyn) |
| pants03 (Shorts-Basis) | 2024 | ebd. | CC-BY (Elvaerwyn) |

- Reproduzierbare Installation: `./tools/install_mpfb.sh` (lädt MPFB 2.0.18 von extensions.blender.org, prüft SHA-256, installiert die Extension und entpackt die drei benötigten Asset-Packs in das MPFB-Benutzerverzeichnis).
- **Keine unnötigen Installationen:** Zusätzlich geladene Test-Packs (hair01, bodyparts05/06) wurden nicht benötigt und wieder entfernt; installiert bleiben nur `makehuman_system_assets`, `shirts03`, `pants03`. Innerhalb der Packs werden nur die oben genannten Assets verwendet.
- Details und Attribution: `THIRD_PARTY_NOTICES.md`.

### Schnellstart

```bash
cd ~/Visible\ AI/mateo-view
./tools/run_demo.sh            # interaktive Godot-Simulation (800 × 1280, 30-fps-Limit)
./tools/run_tests.sh           # Import, Autotest, Bust-Capture, Benchmark, Inspektionen, 12 unittest
./tools/rebuild_all.sh         # Texturen -> MPFB-Modell/GLB -> Blender-Renders -> Tests
```

Voraussetzungen: installiertes MPFB2 samt Asset-Packs (s. o.), Godot 4.7.2, Blender 5.3, Python-Umgebung mit `numpy`, `Pillow`, `opencv-python` (vorhandene `.venv`).

---

## 3. Projektstruktur (ein zentraler Ordner)

```
mateo-view/
├── README.md · THIRD_PARTY_NOTICES.md
├── assets/mpfb_textures/            # 10 finale, abgeleitete Texturen (Haut, Haare, Augen, Brauen, Stoff + Normal Maps, Haar-Maske)
├── blender/
│   ├── build_mpfb_mateo.py          # MPFB2-Pipeline: Mensch, Targets, game_engine-Rig, Assets, Gewichte, Materialien, Studio, GLB
│   ├── mpfb_animations.py           # Idle-/Wave-Solver (kumulative Weltrotationen, Arm-Solver, Supination)
│   ├── mpfb_targets.json            # 47 Detail-Targets + Expression-Units + Makro-Parameter
│   ├── render_stills.py             # EEVEE-Verifikationsrenderings (11 Stills)
│   └── mateo_view.blend             # bearbeitbares MPFB-Modell (7,6 MB, gepackte Texturen, Actions, Studio)
├── godot/
│   ├── project.godot · main.tscn · export_presets.cfg
│   ├── scripts/main.gd              # Bühne, Material-Feintuning, Input, Crossfades, Test-Hooks
│   └── assets/mateo_view.glb        # 8,3 MB, 53 Joints, Idle + Wave, 8 eingebettete Texturen
├── tools/
│   ├── install_mpfb.sh              # MPFB2 + Asset-Packs in Blender-Benutzerprofil installieren
│   ├── prepare_mpfb_textures.py     # leitet alle Texturen aus MPFB-Assets ab (Teint, Bart, Haare, Stoffe, Augen)
│   ├── beard_uv_polys.json          # aus dem MPFB-Kopf exportierte UV-Inseln für den gebackenen Bart
│   ├── verify_blend.py · verify_glb.py · run_tests.sh · rebuild_all.sh · run_demo.sh
│   └── make_contact_sheets.py
├── tests/test_project.py            # 12 unittest-Prüfungen
├── evidence/
│   ├── godot/                       # Laufzeit-Screenshots, autotest.json, benchmark.json, capture_bust.json, Kontaktbogen
│   ├── renders/                     # 11 Blender-EEVEE-Stills + Kontaktbogen
│   ├── reports/                     # build_meta.json, blend_inspection.json, glb_inspection.json, test_output.txt, visual_review.md
│   └── agents/                      # Beiträge der spezialisierten Subagenten (Modellierung, Texturierung, Rigging)
└── work/                            # temporäre Logs/Downloads (per .gitignore ausgeschlossen)
```

---

## 4. Modell im Detail

### 4.1 Gesicht und Körper – MPFB2 statt Mannequin
- **MPFB2** erzeugt aus Makro-Parametern (`gender 1.0`, `age 0.46`, `muscle 0.56`, `weight 0.32`, `height 0.62`, `proportions 0.12`, `race`: 87 % caucasian / 10 % african / 3 % asian) einen erwachsenen, athletisch-schlanken Mann (1,843 m). `proportions 0.12` liefert lange Beine, `torso-vshape-incr`/`measure-shoulder-dist-incr` einen V-Taper von 1,635 (Referenz 1,632).
- **47 Detail-Targets** (u. a. `chin-prominent`, `cheek-bones-incr`, `cheek-volume-decr`, `nose-greek`, `nose-width2/3`, `mouth-scale-horiz`, Lippenvolumen, `mouth-angles-up`, `eye-height`-Reduktion, `eyebrow`-/`neck`-/`arm`-Targets) plus die Expression-Units `mouth-corner-puller` (0,20) und `mouth-elevation` (0,10) formen Kiefer, Jochbögen, Nase, Mund und freundliches Lächeln. Alle Targets werden vor dem Riggen gebacken (`apply_pose_as_rest_pose`), das finale Modell enthält keine Shape-Keys.
- **Keine Fotomaske:** Der alte Face-Projektionspfad (`face_master_head`, `FACE_SCALE`) ist vollständig entfernt; der Test `test_mpfb_used_and_no_photo_mask` prüft, dass `build_mpfb_mateo.py` keine Referenzbilder lädt und das GLB keine Master-Face-Textur enthält.
- **Gemessene Annäherung (MacOS-Vision-Landmarks/Pose, skaleninvariant):** Nasenbreite 0,539 vs. 0,539, Mundbreite 0,931 vs. 0,931, Gesichtshöhe −0,6 %, Jochbeine +0,9 %, Kieferbreite +3,7 %, V-Taper +0,2 %, Körpergröße 1,843 m. Details: `evidence/agents/modeling/findings.md`.

### 4.2 Rig, Gewichte und Game-Ready-Aufbereitung
- **Rig:** MPFB `game_engine` (53 Bones: `Root`, `pelvis`, `spine_01..03`, `neck_01`, `head`, `clavicle_l/r`, `upperarm_l/r`, `lowerarm_l/r`, `hand_l/r`, je 15 Finger-Bones, `thigh_l/r`, `calf_l/r`, `foot_l/r`, `ball_l/r`). Die A-Pose wird über eine Arm-Solver-Pose in eine natürliche Arme-hängen-Position überführt und als neue Ruhepose gebacken; anschließend werden alle Assets daran angepasst und geriggt.
- **Gewichte:** Helper-/Joint-Gruppen entfernt, auf maximal 4 Einflüsse pro Vertex begrenzt und auf Summe 1,0 normalisiert; 0 ungewichtete Vertices, 0 ungültige Gruppen.
- **Mesh-Reduktion:** Das Tanktop-Mesh (112.004 Dreiecke) wird per Decimate auf 5.600 Dreiecke reduziert; das Body-Mesh bleibt mit 26.756 Dreiecken unangetastet (Gesichtstopologie). Gesamt: **37.028 Dreiecke**.

| Mesh | Vertices | Dreiecke | Material |
|---|---:|---:|---|
| `Mateo_Body` | 13.380 | 26.756 | `M_Body_Skin` |
| `Mateo_Eyes` (Low-poly) | 96 | 172 | `M_Eyes` |
| `Mateo_Brows` | 124 | 192 | `M_Eyebrows` |
| `Mateo_Hair` | 1.755 | 3.344 | `M_Hair` |
| `Mateo_TankTop` | 3.604 | 5.600 | `M_TankTop` |
| `Mateo_Shorts` | 517 | 964 | `M_Shorts` |
| **Gesamt** | **19.476** | **37.028** | **6 Materialien** |

### 4.3 Texturen (alle lokal aus MPFB-Assets abgeleitet)
`tools/prepare_mpfb_textures.py` erzeugt aus den installierten Quellassets (keine kostenpflichtigen Dienste, keine Fotomaske):

| Datei | Quelle | Ableitung |
|---|---|---|
| `skin_tan.png` (2048²) | `young_caucasian_male` (CC0) | HSV-Recolor auf warmen mediterranen Tan (H≈30°, S≈0,44, V≈0,64) |
| `skin_tan_hairy.png` (1024²) | davor + `skin_hair_mask.png` + `beard_uv_polys.json` | gebackener 3-Tage-Bart/Schnurrbart (UV-Inseln aus dem MPFB-Kopf, Stipple + feine Barthaare, Lippen ausgespart), 4.200 dezente Körperhaar-Striche auf Armen/Beinen/Torso, anschließend 1024² für Mobile-Speicher |
| `hair_dark.png` (1024² RGBA) | `short02` (CC0) | Espresso-Braun (Highlights erhalten, Alpha exakt erhalten) |
| `eyebrow_dark.png` (512² RGBA) | `eyebrow001` (CC0) | dunkelbraun, Alpha leicht verdichtet/verdickt für kräftige Brauen |
| `eyes_brown.png` (1024² RGBA) | `brown_eye` (CC0) | Iris auf dunkles Braun/Hasel umgefärbt, Sklera leicht beruhigt |
| `tank_white.png` (1024² RGBA) + `tank_normal.png` | `elvs_male_athletic_tank1` (CC-BY Elvaerwyn) | warmweißes Baumwolltank mit feiner Rippstruktur, Falten verstärkt, Original-Normalmap |
| `shorts_cream.png` (1024²) + `shorts_normal.png` | eigene Stoffprozedur (statt Mustertextur) | warmes Creme mit weichem Faltenwurf, Twill-Mikrostruktur und sanfter Normalmap – kein buntes Muster |

### 4.4 Kleidung und Fitzkorrekturen
- **Tanktop:** MPFB-Asset `Elvs male athletic tank1` (Decimate 112k → 5.600 Dreiecke), weiße Ripptextur; Träger und U-Ausschnitt sitzen sauber, keine Löcher.
- **Shorts:** MPFB-Asset `Elvs male swim shorts1` (964 Dreiecke), auf Mid-Thigh gekürzt (`length_scale 0,74`), Saum leicht verjüngt, dezente Ease + Normal-Offset; die verdeckte Oberschenkel-/Beckenpartie des Körpers unter der Hose wird weich um 13 % verschmälert, damit nichts durchsticht. Der Modus bleibt eine weiche, gerade geschnittene cremefarbene Shorts.
- **Bart:** kein Alpha-Karten-Bart mehr; Schnurrbart und Kinn-/Kieferstoppeln sind direkt in die Hauttextur gebacken (Lippen ausgespart, Halsansatz reduziert).
- **Haare:** `short02` mit +4,5 % Volumen und leichter Wellung (Vertex-Displacement an der Oberfläche), dunkelbraun; die Stirnkante bleibt die des MPFB-Haarmeshes.

### 4.5 Animationen
- **`Idle` (8,0 s Loop, 240 Frames @ 30 fps):** zwei Atemzüge (Spine 02/03, Claviculae), langsame 8-s-Gewichtsverlagerung/Torsoneigung (ohne Beckenrotation → Füße bleiben stehen), dezentes Kopf-Nicken/-Neigen, leichtes Armschwingen; Frame 0 == Frame 240.
- **`Wave` (3,4 s, 102 Frames @ 30 fps):** Oberarm hebt sich in 0,6 s auf 48° Abduktion (mit leichtem Vorwärtsanteil), Ellbogen beugt nach oben, Unterarm und Hand schwingen mit drei Wellen (~1,75 Hz) seitlich, Handgelenk mit 0,55 rad Phasenversatz. Der Unterarm wird um ~55° supiniert, sodass die Handfläche zum Betrachter zeigt; Oberkörper/Kopf neigen sich mit, Clavicula hebt sich; Rückkehr in die neutrale Ruhepose. Die Supinations-Referenz und die Clip-Länge wurden vom Rigging-Subagenten unabhängig hergeleitet/geprüft (`evidence/agents/rigging/report.md`).
- Beide Actions sind im `.blend` und als GLB-Animationen enthalten (Idle/Wave je 159 Kanäle).

---

## 5. Godot-Simulation und FYD-09-Optimierung

- **Auflösung/Framing:** 800 × 1280, `stretch/mode="canvas_items"`, `aspect="keep"`, feste Fenstergröße 800 × 1280. Kamera 31° FOV bei z = 4,16 m; Figur ca. 82 % der Höhe, Hinweis unter den Füßen.
- **Renderer:** `gl_compatibility` für Mali-G52/RK3566, MSAA/FXAA aus, keine Schatten, keine Reflexionen, kein Postprocessing außer AgX-Tonemapping.
- **Licht:** 4 schattenlose Directional-Lights (Key links vorn warm, Fill kühl, zwei Rim-Lights) + Ambient.
- **Materialien zur Laufzeit:** `M_Body_Skin` (leicht warmer Tint, Roughness 0,60), `M_Eyes` (opak, Roughness 0,24), `M_Eyebrows` (Alpha-Scissor 0,12), `M_Hair` (Alpha-Scissor 0,06, doppelseitig), `M_TankTop`/`M_Shorts` (doppelseitig, Normal-Scale 0,45). Dadurch werden teure Alpha-Blends vermieden; der Benchmark misst 7 Draw Calls inkl. UI/Setup.
- **Speicher/Geometrie:** 8 eingebettete Texturen (max. 2048², Haut/Haare für die Laufzeit auf 1024² reduziert), GLB 8,3 MB, BLEND 7,6 MB, 37.028 Dreiecke, 36.978 Primitives, 53 Bones.
- **Android-Preset:** `godot/export_presets.cfg` (Paket `ai.visible.mateoview`, `arm64-v8a`, minSdk 33 = Android 13, targetSdk 35, Porträt, immersiv, keine Netzwerkberechtigungen).

### Desktop-Benchmark (kein Zielgerät)
`evidence/godot/benchmark.json` – Godot 4.7.2, GL Compatibility, 800 × 1280, Vsync aus, `Engine.max_fps=0`, 6,0 s inkl. laufendem Wave, Apple M3 (macOS):

| Kennzahl | Wert |
|---|---:|
| Frames / Dauer | 2.137 / 6,001 s |
| Durchsatz | **356,1 fps** |
| Frame-Zeit Ø | 2,81 ms |
| Median / p95 / p99 | 2,05 / **6,37** / 9,63 ms |
| Minimum / Maximum | 1,73 / 11,86 ms |
| Draw Calls / Primitives | 7 / 36.978 |
| Texturspeicher / Videospeicher | 44,1 / 52,1 MiB |

**Einordnung:** Das zeigt sehr viel Reserve auf dem Desktop, belegt aber **nicht** 30 fps auf RK3566/Mali-G52. Der Zielgerätetest steht aus.

---

## 6. Tests, Agenten und visuelle Qualitätskontrolle

### 6.1 Spezialisierte Agenten
- **Modellierung (`mateo-implementation`):** 7 Iterationen MPFB-Targets; quantitative Landmark-/Pose-Analyse gegen die Referenzen; Ergebnis `blender/mpfb_targets.json` + `evidence/agents/modeling/` (Porträts, Befund). Ehrlicher Hinweis des Agenten: keine Bildsicht, daher Landmark-basierter Proxy – die echte Sichtprüfung erfolgte durch `mateo-visual` und die Evidenzbilder.
- **Texturierung (`mateo-implementation`):** Ableitungspipeline (`texture_pipeline.py`) und Vorher/Nachher-Sheet (`evidence/agents/texturing/`); die finalen Texturen wurden im Projekt-Skript `tools/prepare_mpfb_textures.py` übernommen und nachgeschärft (Hautton, Bart-Alpha, Shorts ohne Muster, dunklere Haare, Iris, Brauen, Körperhaar-Reduktion).
- **Rigging (`mateo-implementation`):** unabhängiger `Rig`-Solver, `Idle`/`Wave`-Aktionen, Kontinuitäts-/Seam-/Hand-im-Bild-Prüfungen, GLB-Validierung (`evidence/agents/rigging/`); die Supinations-/Zielwinkel flossen in `blender/mpfb_animations.py` ein.
- **Visuelle Qualitätskontrolle (`mateo-visual`):** zwei Prüfrunden auf dem MPFB-Modell (`evidence/reports/visual_review.md`). Runde 1: „Körper-Mesh ein klarer Durchbruch, als MATEO visuell noch nicht vorzeigbar“ (Karten-Bart ohne Schnurrbart, Mascara-Wimpern, Helmfrisur, Glocken-Shorts, spitzer Ellbogen). Nach den Korrekturen (Bart in Haut gebacken, Wimpern/Karten-Bart entfernt, Handfläche zum Betrachter, Shorts verjüngt, Körperhaar abgeschwächt) Runde 2: **„Ja, mit dieser ehrlichen Einordnung vertretbar“** als MPFB-3D-Prototyp mit dokumentierten Asset-Grenzen. Die letzte Bart-Platzierungs-Korrektur (Schnurrbartzone, weniger Hals) wurde danach eingearbeitet und ist in den finalen Bildern sichtbar, aber nicht erneut vom Agenten geprüft.

### 6.2 Godot-Autotest (`evidence/godot/autotest.json`)
- Character + `AnimationPlayer` mit `Idle` (8,0 s) und `Wave` (3,4 s), 6 Materialien gefunden.
- Echte Tastaturereignisse (`LEERTASTE` → Wave, Zähler 1; `ENTER` → Wave, Zähler 2) über `Input.parse_input_event` → `_unhandled_input`.
- Screenshots `godot_idle_full.png`, `godot_wave_a.png`, `godot_wave_b.png`, `godot_wave_peak.png`, `godot_idle_after.png`, `godot_bust_idle.png`: alle 800 × 1280, Ecken schwarz; `animation_finished("Wave")` → Crossfade zu `Idle`; `passed: true`.

### 6.3 Weitere Nachweise
- `evidence/reports/blend_inspection.json`: 53 Bones, Actions `Idle`/`Wave`, 6 Meshes, 0 Gewichtsfehler, max. 4 Einflüsse, alle Texturen gepackt; `passed: true`.
- `evidence/reports/glb_inspection.json`: 6 Meshes, 6 Materialien, 8 eingebettete PNGs, 53 Joints, 37.028 Dreiecke, 2 Animationen, keine externen URIs; `passed: true`.
- `tests/test_project.py`: 12 Tests (Dateien, MPFB-Nutzung/keine Fotomaske, Texturset, Projektkonfiguration, Input-Code, Inspektionen, Autotest, Screenshots, Bust, Benchmark, Blender-Renders). `evidence/reports/test_output.txt`: **12 Tests OK**.
- Android-Exportversuch: weiterhin keine Exportvorlagen/Android-SDK/adb vorhanden → kein APK (`evidence/reports/android_export_attempt.txt`).

---

## 7. Offene Punkte und Grenzen (ehrlich)

1. **Kein Zielgerätetest / kein APK:** RK3566/Android 13 (FYD-09), Touch und reale 30 fps sind ungemessen; Desktop-Benchmark (Apple M3) ist kein Ersatz. Exportvorlagen/Android-SDK/adb fehlen lokal.
2. **Identität:** Die MPFB-Rekonstruktion trifft Teint, Barttyp, Lächeln, Grobproportionen und Outfit, ist aber **nicht** gesichtsidentisch mit dem Master: Nase und Augenbrauenpartie weichen ab, die Frisur ist ein dunkelbrauner, kurz gewellter MPFB-Haarschnitt (`short02`) statt der dichten Locke aus `face_master.png`; die Stirnkante ist die des Haarmeshes. Das ist eine Asset-Grenze des freien Haares, kein fotorealistisches Scan-Ergebnis.
3. **Gesichtsanimation:** Keine Blinzel-/Visem-/Mimiksteuerung; das Lächeln ist als Target eingebacken.
4. **Kleidung:** Keine Cloth-Simulation; das Tanktop hat eine sichtbare horizontale Falte auf Bauchnabelhöhe (Asset). Die Shorts sind ein gekürztes, verjüngtes und umgefärbtes MPFB-Bademode-Asset – im Schnitt einfacher als eine maßgeschneiderte Chino, aber ohne Durchdringungen und ohne Glockenform.
5. **Shading:** Godot-Compatibility ohne Schatten/SSAO wirkt flacher als ein Offline-Render; die Körperbehaarung ist eine Textur, kein Haar-Rendering.
6. **Blender- vs. Godot-Darstellung:** EEVEE dithert feine Alpha-Karten (Brauen, Haarspitzen) anders als Godots Alpha-Scissor; die Godot-Laufzeitbilder sind die maßgebliche Referenz.
7. **Git:** Die Änderungen liegen auf `opencode/dev` (Basis-Commit `ec33520`); der MPFB-Umbau wird als eigener lokaler Commit geführt, nicht gepusht, kein PR.

---

## 8. Herkunft und Reproduzierbarkeit

- **Referenzen (nur lesend):** `assets/avatar/mateo_v2/face_master.png`, `assets/avatar/mateo_v2/base_standing.jpg` – keine Pixelübernahme ins Modell.
- **Software:** Blender 5.3.0, Godot 4.7.2.stable, MPFB 2.0.18, Python 3.11 (`numpy`, `Pillow`, `opencv-python` in `.venv`).
- **Kosten:** Ausschließlich lokale, kostenlose/open-source Werkzeuge und CC0-/CC-BY-Assets; keine Cloud-APIs, Abos oder kostenpflichtigen Assets.
- **Reproduktion:** `tools/install_mpfb.sh` → `tools/rebuild_all.sh`; feste Seeds in der Textur-Ableitung; MPFB-Targets und Texturquellen deterministisch.
- **Datum/Stand:** 2026-12-16.
