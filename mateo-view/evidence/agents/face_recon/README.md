# Gesichtsrekonstruktion / Formreferenz – Befund und Grenzen

Datum: 2026-12-16 · Arbeitsstand Branch `opencode/dev` (Ergebnisse dieses
Agenten wurden in die finale Modellversion integriert).

## 1. Lizenzprüfung (offizielle Quellen, keine Rechtsberatung)

### DECA (`yfeng95/DECA`) – nicht ausgeführt
- Code und Modell stehen unter der **nicht-kommerziellen Single-User-Lizenz**
  der Max-Planck-Gesellschaft („non-commercial scientific research, non-commercial
  education, or non-commercial artistic projects“; Weitergabe an Dritte und
  kommerzielle Nutzung ohne Genehmigung untersagt).
- Benötigt **FLAME 2020**, das nur nach Registrierung/Login bei
  `flame.is.tue.mpg.de` und Annahme der akademischen FLAME-2020-Lizenz
  herunterladbar ist (die spätere CC-BY-4.0-„FLAME 2023 Open“ gilt ausdrücklich
  nicht für FLAME 2020).
- Die alte Abhängigkeitskette (`chumpy`, `torch==1.6`, `pytorch3d`,
  `face-alignment`, Python 3.7) ist mit der vorhandenen Python-3.11-Umgebung
  nicht ohne Anpassungen lauffähig.
- **Ergebnis:** Kein Account angelegt, DECA nicht ausgeführt. Für eine rein
  lokale, nicht-kommerzielle Forschung/Kunst könnte die Lizenz theoretisch
  greifen; jede Weitergabe oder kommerzielle Nutzung wäre ohne Zusatzlizenz
  ausgeschlossen.

### 3DDFA_V2 (`cleardusk/3DDFA_V2`, Commit `1b6c676…`) – lokal getestet
- Code: **MIT-Lizenz**; Repo-Weights `mb1_120x120.pth` stehen unter der
  Top-Level-MIT-Lizenz.
- Das genutzte Face-Modell `configs/bfm_noneck_v3.pkl` (modifiziertes BFM2009)
  ist laut `bfm/readme.md` **„only for academic use“**; die BFM-2019-Lizenz der
  Universität Basel erlaubt nur interne, nicht-kommerzielle Forschung/Lehre/
  Evaluierung, keine Weitergabe und keine kommerzielle Nutzung (kommerzielle
  Lizenz über Unitectra).
- **Ergebnis:** 3DDFA_V2 wurde ausschließlich lokal/nicht-kommerziell im
  ignorierten `work/`-Ordner auf `face_master.png` ausgeführt (Laufzeit ca.
  3,3 s auf CPU; 68 3D-Landmarks, Tiefenkarten, neutrales 38k-Mesh). **Keine**
  BFM-Gewichte, kein BFM-/OBJ-Mesh, keine Tiefenkarten und keine Referenzpixel
  wurden ins Repository oder Modell übernommen. Im Projekt verbleiben nur
  numerische Messwerte/Formziele. Eine Veröffentlichung/kommerzielle Nutzung
  würde eine Klärung der BFM-Lizenz erfordern.

## 2. Vorgehen und Messwerte

1. **Apple Vision** (`VNDetectFaceLandmarksRequest`, on-device) auf
   `assets/avatar/mateo_v2/face_master.png` und auf den finalen Godot-QC-Bildern
   `evidence/godot/face_front_neutral.png` / `face_front_smile.png`.
   Die Referenz ist ein Lächeln; das finale Modell wurde neutral und lächelnd
   gemessen. Normierung: Interpupillardistanz (IPD).
2. **3DDFA_V2** (CPU, lokale isolierte Ausführung, `mb1_120x120.pth` +
   `bfm_noneck_v3.pkl`): Pose-Schätzung yaw +0,07°, pitch +7,73°, roll +0,43°;
   FaceBoxes-Bbox `[335,36, 162,28, 723,03, 692,37]`. 3D-Maße (neutral,
   IPD-Proxy 178,65 px): Nasenspitzen-Projektion vor Augenebene 0,4889 IPD,
   Brücke–Spitze 0,6232 IPD, Augenöffnung 0,1090 IPD, Mundbreite neutral 0,8221
   bzw. mit Expression 0,9709 IPD, Kinnwinkel 137,93°, Kieferkonturwinkel
   140,46°. Fit-Check 3DDFA-Projektion vs. Vision-2D: RMS 10,54 px, max 16,38 px
   (größte Abweichung Nasenflügel/Kinn) → nur als **Tiefen-/Relativform** nutzbar,
   exakte sichtbare Proportionen kommen aus Apple Vision.
3. **Übernahme ins Modell:** ausschließlich als quantitative Formziele und
   Proportionen (Augenöffnung, Nasenlänge/-breite, Wangen-/Kieferform,
   Lippen/Mundbreite); keine 3DDFA/BFM-Geometrie, keine Fototextur.

## 3. Proportionsvergleich (IPD-normiert)

| Merkmal | Referenz (Vision) | Modell neutral | Modell Lächeln |
|---|---:|---:|---:|
| Gesichtsbreite | 2,0781 | 2,0446 | 2,0283 |
| Gesichtshöhe (Glabella–Kinn) | 1,8784 | 1,8703 | 1,8724 |
| Unterkiefer/Kinnbreite (6–10) | 1,0352 | 1,0503 | 1,0374 |
| Augenbreite | 0,4308 | 0,4229 | 0,4225 |
| Augenöffnung max. | 0,1054 | 0,1268 | 0,1179 |
| Nasenbreite | 0,5394 | 0,5213 | 0,5380 |
| Nasenlänge Brücke–Spitze | 0,4591 | 0,4168 | 0,4207 |
| Mundbreite | 0,9309 | 0,8834 | 0,9465 |
| Lippenhöhe/Mundbreite | 0,2818 | 0,3944 | 0,3758 |
| Lächeln-Winkelhebung | 0,0656 | −0,0142 | 0,0303 |
| Brauen–Auge-Abstand | 0,0765 | 0,0644 | 0,0892 |

**Ehrliche Einordnung:** Die finale Fassung passt bei Gesichtshöhe (−0,4 %),
Kinnbreite (+0,2 % im Lächeln), Augenbreite (−1,9 %), Nasenbreite (−0,3 % im
Lächeln) und Mundbreite (+1,7 % im Lächeln) gut. Deutliche Abweichungen bleiben:
Die Augenöffnung ist (neutral +20 %, im Lächeln +12 %) größer als in der
Referenz, die Nase ist ca. 8–9 % kürzer, die Lippen sind vertikal ca. 33–40 %
voller, die Lächeln-Hebung ist deutlich geringer (0,03 statt 0,066 IPD) und die
Gesichtsbreite ca. 1,6–2,4 % schmaler. Diese Zahlen sind ein technischer
Vergleich, **keine** Identitäts- oder visuelle Abnahme; der direkte Bildvergleich
steht in `evidence/reports/face_compare_master_vs_model.png`.

## 4. Dateien / Reproduktion

- `vision_proportions_reference.json` (Referenz), `vision_proportions_model_neutral.json`,
  `vision_proportions_model_smile.json` (finale QC-Renders, Apple Vision).
- `3ddafa_measurements.json` (numerische 3DDFA-Messwerte, keine Geometrie).
- Reproduktion der Vision-Messung (Binary/Swift lagen nur temporär unter
  `mateo-view/work/face_recon/`, nicht im Repo): `VNDetectFaceLandmarksRequest`
  auf dem jeweiligen PNG; 3DDFA-Test mit vendored Checkout in `work/` (162 MB,
  entfernt). Temporäre Downloads/Modelle sind nicht Teil des Repositories.
