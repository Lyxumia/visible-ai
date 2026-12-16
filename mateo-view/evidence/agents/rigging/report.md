# MATEO VIEW — Rigging/Actions auf MPFB2 (game_engine)

Stand: 2026-12-16 · Commit/Skript: `mateo-view/work/agent_rigging/rig_actions.py`

## 1. Übersicht

`rig_actions.py` öffnet `mpfb_protoB.blend` (Blender 5.3), erzeugt auf dem Rig
**`Human.rig`** zwei Actions und speichert `rigged_with_actions.blend`:

| Action | Dauer | Frames (30 fps) | Loop |
|--------|-------|-----------------|------|
| `Idle` | 8,0 s | 0…240 (241 Samples, Frame 0 == 240) | ja, seam 0,000° |
| `Wave` | 3,4 s | 0…102 (103 Samples, Frame 0 == 102) | Crossfade-kompatibel (Start/Ende neutral) |

Beide Actions sind über Blender-5.3-Action-Slots angebunden:
`anim.action = act; anim.action_slot = act.slots[0]` (Slot `id_type='OBJECT'`).
Beide Actions tragen `use_fake_user`, damit sie beim Speichern nicht verworfen
werden. `Idle` ist im gespeicherten Blend als aktive Action gesetzt.

## 2. Bones (53, game_engine-Rig)

Hierarchie (Auszug):

```
Root
└─ pelvis
   ├─ spine_01 → spine_02 → spine_03
   │   ├─ clavicle_l → upperarm_l → lowerarm_l → hand_l
   │   │   ├─ index_01/02/03_l, middle_01/02/03_l
   │   │   ├─ pinky_01/02/03_l, ring_01/02/03_l
   │   │   └─ thumb_01/02/03_l
   │   ├─ clavicle_r → … (Spiegel)
   │   └─ neck_01 → head
   ├─ thigh_l → calf_l → foot_l → ball_l
   └─ thigh_r → calf_r → foot_r → ball_r
```

Koordinaten (Armature-Space == Welt, Objekttransform = Identität):
+X = Charakter-links = Betrachter-**rechts**, +Y = vorne/zum Betrachter, +Z = oben.

Arm-Keyframing: Idle keyframet 14 Bones (pelvis, spine_01–03, clavicle_l/r,
upperarm_l/r, lowerarm_l/r, hand_l/r, neck_01, head). Wave keyframet 7 Bones
(spine_03, clavicle_l, upperarm_l, lowerarm_l, hand_l, neck_01, head).
Nicht keyframete Bones (Beine/Finger/rechter Arm bei Wave) bleiben in Restpose;
dadurch bleiben die Füße stehen (kein Foot-Sliding).

## 3. Posenkonzept

### Mathematik
- Kumulative Weltrotationen/Quaternionen analog `mpfb_protoB.py` (`align`,
  `basis_for`), angepasst auf game_engine-Bones und Arms-down-Restpose.
- `Rig.world_orient()` berechnet die Armature-Space-Orientierung jedes Bones
  rekursiv: `W = W_parent · R_parentᵀ · R · Q`.
- `Rig.solve_arm()` löst die Armkette (oberarm→unterarm→hand) aus
  Welt-Zielrichtungen, inkl. korrektem `q_parent = W(clavicle) · R(clavicle)ᵀ`.
- Selbsttest beim Build: Solver reproduziert die Restpose mit
  **0,000° Fehler** (Assert).

### Idle (8 s Loop)
- **Atmung** (2 Zyklen/8 s): spine_03 (−3°), spine_02 (−1,6°), Claviculae
  heben/senken (±2,4°, Schultern).
- **Gewichtsverlagerung/Torsoneigung** (8 s): spine_01–03 seitlich (±2,2°),
  pelvis (±1,1°), kleine Vor/Zurück-Neigung (±1,1°).
- **Kopf**: langsames Nicken (±2,2°) + seitliches Neigen (±1,2°), neck_01.
- **Arme**: minimales Mitschwingen (vor/zurück ±2,2°, seitlich ±1,4° atemgekoppelt,
  Ellbogen ±1,1°, Hand ±0,9°). Füße/Beine unangetastet.

### Wave (3,4 s, linker Arm = Betrachter-rechts)
- **Heben** (0…0,6 s, Smoothstep): Oberarm auf **48° Abduktion** (innerhalb
  "etwa 45–50°"), 13° Vorwärtsanteil → Oberarm-Richtung ~(0,75; 0,22; −0,62).
- **Ellbogen** beugt nach oben: Unterarm-Basis (−0,16; 0,30; 0,94) normalisiert
  → Ellbogenwinkel 115–126° (natürlich gebeugt, keine Überstreckung).
- **Winken** (0,6…2,3 s, 3 Wellen ≈ 1,75 Hz): Unterarm (±20°) und Hand (±24°)
  schwingen lateral (Rotation um +Y), Handgelenk mit Phasenversatz 0,55 rad,
  sanft ein-/ausgeblendet (kein Anriss).
- **Handfläche**: feste Referenz-Supination des Unterarms (55,7°, kontinuierlich,
  skaliert mit Blend) → Handflächen-Normale zeigt am Peak ~(0,3; 0,85; −0,45),
  also **deutlich zum Betrachter** (Y≈0,85).
- **Begleitung**: Oberkörper lehnt leicht mit (spine_03, 2,6°), Kopf neigt sich
  (2,2°), Schulter hebt leicht (3°).
- **Rückkehr** (2,3…3,4 s, Smoothstep) in die neutrale Ruhepose.

## 4. Messwerte / Selbstkontrolle

| Größe | Wert |
|-------|------|
| Solver-Rest-Selbsttest | 0,000° Fehler |
| Idle max. Frameschritt | 0,16° (spine_03) |
| Wave max. Frameschritt | 26,1° (lowerarm_l, Peak der schnellen 0,6-s-Hebung, S-Kurve, **kein Sprung**) |
| Loop-Seam (Idle 0↔240 / Wave 0↔102) | 0,000° |
| Hand–Kopf-Abstand (Wave-Peak) | 0,49–0,55 m (keine Überschneidung mit Kopf/Haar) |
| Hand im 800×1280-Bild (Kameraprojektion) | in-frame = True an allen 4 Wave-Samples |

Gelenkpositionen (Welt, Wave-Peak, Frame 38):
Schulter (0,21; −0,02; 1,48) · Ellbogen (0,41; 0,04; 1,30) · Handgelenk
(0,44; 0,12; 1,56) · Handspitze (0,45; 0,14; 1,59) · Kopf (0,02; −0,05; 1,85).

## 5. Beobachtungen Schulter/Achsel/Kleidung

- **Abduktion 48°** ist bewusst unter der Horizontalen gehalten → Schulter/Achsel
  wird nicht in den T-Pose-Bereich verzerrt. Ellbogen deutlich gebeugt.
- Tank ("Elvs male athletic tank1") ist **ärmellos** → der Oberarm bewegt sich
  frei, kein Ärmel-Durchdringen. Shorts/Beinbereich unangetastet.
- **Einschränkung (Ehrlichkeit):** Die Prüfung "keine verdrehten Arme / keine
  Kleidungsdurchdringung / Blickrichtung" erfolgte hier **geometrisch/numerisch**
  (Hand–Kopf-Abstand, Ellbogenwinkel, Handflächen-Normale, Kameraprojektion,
  Kontinuität). Eine **echte visuelle Abnahme am gerenderten Bild** steht noch aus
  (dieser Agent kann keine Bilder ansehen; `mateo-visual`-Agent war hier wegen
  Subagent-Depth-Limit nicht aufrufbar). Die Renderings liegen unter
  `preview_*.png` / `contact_rig.png` zur Sichtprüfung bereit.

## 6. Verbleibende Schwächen

1. **Visuelle Endabnahme offen** (s. o.) — insbesondere Handflächen-/Handgelenk-
   Orientierung und Achsel-/Tank-Kante sind nur geometrisch plausibilisiert.
2. Wave-Hebung ist mit ~26°/Frame (Spitzenwert) zügig, aber stetig; für weichere
   Optik ließe sich `raise_t` auf 0,7 s erhöhen (dann nicht mehr "0,6 s").
3. Finger sind nicht animiert (statisch entspannt) — für einen dezenter wirkenden
   Wink könnte man Daumen/Finger leicht mitführen.
4. GLB-Export meldet ">4 Joint-Einflüsse pro Vertex" (game_engine typisch, die 4
   stärksten werden genutzt) und Texture-Sampler-Warnungen (kosmetisch).
5. Atmung/Idle ist bewusst sehr dezent — ggf. für mehr Lebendigkeit verstärken.

## 7. Integrationshinweise

- **Action-Namen:** `Idle` (8,0 s, Loop), `Wave` (3,4 s). Beide in
  `rigged_with_actions.blend`, mit Fake-User gespeichert.
- **Action-Slots:** Blender 5.3 — `rig.animation_data.action = act` und
  `rig.animation_data.action_slot = act.slots[0]`.
- **Blend-Zeit:** `Idle` Frame 0–240 @ 30 fps = 8,0 s; `Wave` Frame 0–102 @ 30 fps
  = 3,4 s. Beide starten/enden in der neutralen Ruhepose (kompatibel zum
  Crossfade `Idle`↔`Wave`).
- **Loop:** Frame 0 == letzter Frame (identische Pose, Seam 0°). In einer Engine
  Loop über `[start, end)` sampeln (letzten Frame nicht doppelt abspielen).
- **GLB:** `rig_anim_test.glb` (Rig + Meshes, NLA-Tracks `Idle`/`Wave`), validiert:
  `Idle` 8,0 s und `Wave` 3,4 s enthalten.
- **Render-Setup:** EEVEE, dunkler Hintergrund (World schwarz), 800×1280,
  Kamera 42 mm vertikal, `sensor_fit='VERTICAL'`.

## 8. Artefakte

- `rig_actions.py` — Pipeline (Build/Render/Kontaktbogen/GLB/Validate).
- `rigged_with_actions.blend` — Modell + beide Actions angewendet.
- `preview_idle.png`, `preview_idle_30.png`, `preview_wave_raise.png`,
  `preview_wave_a.png`, `preview_wave_b.png`, `preview_wave_return.png`,
  `contact_rig.png` (Kontaktbogen, 3×2).
- `rig_anim_test.glb` — Export mit `Idle` (8,0 s) und `Wave` (3,4 s).
