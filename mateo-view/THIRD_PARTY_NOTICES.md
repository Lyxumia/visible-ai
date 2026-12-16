# Drittanbieter-Hinweise – MATEO VIEW (MPFB2-Ausgabe)

Dieses Repository enthält **keine** kopierten Fremdprogramme, Modellgewichte oder
Asset-Packs. Die folgenden Komponenten werden lokal installiert bzw. nur zur
Entwicklung/Prüfung verwendet; die finalen, abgeleiteten Projektdateien liegen
unter `mateo-view/`. Die produktive Mateo-Installation und `data/` bleiben unberührt.

## 1. Werkzeuge (nicht mitgeliefert)

| Komponente | Version | Lizenz | Quelle |
|---|---|---|---|
| **MPFB2** (MakeHuman Plugin For Blender 2) | 2.0.18 | GPL-3.0-or-later | https://extensions.blender.org/add-ons/mpfb/ · https://github.com/makehumancommunity/mpfb2 |
| Blender | 5.3.0 | GPL | lokal installiert |
| Godot Engine | 4.7.2 | MIT | lokal installiert |
| Python-Entwicklungswerkzeuge (`numpy`, `Pillow`, `opencv-python`) | – | BSD/MIT/HPND u. a. | vorhandene `.venv` |

MPFB2 ist als Blender-Extension `bl_ext.user_default.mpfb` im Benutzerprofil
installiert und wird nicht in dieses Repository kopiert. Die mit MPFB/MakeHuman
erzeugten Charaktere und Assets unterliegen den Lizenzen der jeweiligen Assets.

## 2. Installierte freie Asset-Packs (nur im MPFB-Benutzerprofil)

Installiert über `tools/install_mpfb.sh` unter
`~/Library/Application Support/Blender/5.3/extensions/.user/user_default/mpfb/data/`:

| Pack | Verwendete Assets in MATEO VIEW | Autor(en) | Lizenz | Quelle |
|---|---|---|---|---|
| **makehuman_system_assets** | Haut `young_caucasian_male` (`young_lightskinned_male_diffuse.png`), Augen `low-poly` + `brown_eye.png`, Körper-Basismesh/Rig-Ziele | MakeHuman Community | CC0 | https://static.makehumancommunity.org/assets/assetpacks/makehuman_system_assets.html |
| **shirts03** | `elvs_male_athletic_tank1` (Basis-Tanktop, Textur `wb_tex3.png`, Normalmap `wb_normals.png`) | Elvaerwyn | CC-BY | https://static.makehumancommunity.org/assets/assetpacks/shirts03.html |
| **pants03** | `elvs_male_swim_shorts1` (Basis-Shorts, auf Mid-Thigh gekürzt/verjüngt, eigene Creme-Textur) | Elvaerwyn | CC-BY | https://static.makehumancommunity.org/assets/assetpacks/pants03.html |

**CC-BY-Attribution:** Die ursprünglichen Tanktop- und Shorts-Meshes/Texturen
stammen von **Elvaerwyn** (MakeHuman-Community, Packs `shirts03` bzw. `pants03`,
CC-BY). Für MATEO VIEW wurden sie lokal umgeformt (Shorts gekürzt/verjüngt,
Körper unter der Hose leicht verschmälert), neu eingefärbt (warmweißes geripptes
Tanktop, cremefarbene Shorts) und mit eigenen Materialien/Normalmaps eingebunden.

Die Packs enthalten als Ganzes weitere Assets (weitere Shirts/Hosen/Skins), die
von MATEO VIEW **nicht** verwendet werden. Nicht mehr benötigte Zusatz-Packs
(z. B. `hair01`/`hair03`-Testkandidaten, `bodyparts*`) wurden aus dem
MPFB-Benutzerverzeichnis wieder entfernt. `makehuman_system_assets` enthält
weiterhin die ungenutzten System-Haare (u. a. `short02`) und `eyebrow001`; das
finale MATEO-Modell verwendet weder `short02` noch `eyebrow001` (siehe unten).

## 3. Nur zur lokalen Analyse verwendete Forschungswerkzeuge (nicht verteilt)

Im Rahmen der Gesichtsrekonstruktion wurden Nutzungsbedingungen geprüft und
3DDFA_V2 lokal als reine Form-/Tiefenreferenz getestet:

- **3DDFA_V2** (https://github.com/cleardusk/3DDFA_V2, Commit `1b6c676…`):
  Code unter MIT-Lizenz. Die mitgelieferten Gewichte stehen unter der
  Top-Level-MIT-Lizenz; das verwendete Face-Modell `configs/bfm_noneck_v3.pkl`
  ist laut `bfm/readme.md` **nur für akademische Nutzung** bestimmt (BFM-Lizenz
  der Universität Basel, keine Weitergabe, kommerzielle Nutzung nur mit
  Unitectra-Lizenz). 3DDFA_V2 wurde ausschließlich lokal/nicht-kommerziell im
  ignorierten `work/`-Ordner für numerische Messungen ausgeführt. **Keine**
  BFM-Gewichte, kein BFM-Mesh/OBJ, keine Tiefenkarten und keine abgeleiteten
  Geometriedateien sind in dieses Repository übernommen; im Projekt verbleiben
  nur die im Manifest `evidence/agents/face_recon/` dokumentierten Messwerte und
  daraus abgeleitete Formziele.
- **DECA** (https://github.com/yfeng95/DECA): Code/Modell unter einer
  nicht-kommerziellen Single-User-Forschungslizenz der Max-Planck-Gesellschaft;
  benötigt FLAME 2020, das nur nach Registrierung/Login und Annahme der
  akademischen FLAME-Lizenz erhältlich ist. Zusätzlich ist die alte
  Abhängigkeitskette (`chumpy`, `torch==1.6`, `pytorch3d`, `face-alignment`) mit
  der vorhandenen Python-3.11-Umgebung nicht ohne Anpassungen lauffähig. DECA
  wurde daher **nicht ausgeführt** und ist nicht Teil des Projekts.
- Beide Verfahren sind **keine** Laufzeitabhängigkeiten. Für eine
  Veröffentlichung oder kommerzielle Nutzung des Projekts wäre die BFM-/FLAME-
  Lizenzfrage vorab zu klären (keine Rechtsberatung).

## 4. Projektinterne Eigenleistungen (in `mateo-view/` enthalten)

- `blender/mpfb_targets.json`: aus 7 Iterationen hervorgegangene MPFB-Morph-Ziele
  (Makro + Detail-Targets), später für Nasen-/Wangen-/Lippen-/Augen-Feinschliff
  angepasst.
- `blender/mpfb_identity.py`: individuelles Gesichts-Sculpting auf dem MPFB-Mesh
  (Augenöffnung, Brauenbogen, Wangenhöhlen, Jochbögen, Kieferwinkel, Kinn,
  Schläfen) und prozedurale Brauenbänder.
- `blender/transfer_identity_shape.py`: an die tatsächliche MPFB-Topologie
  angepasstes, topologiegeprüftes Shape-Key-Transfer-Skript (Basis + `identity_mateo`).
- `blender/mpfb_face_shapes.py`: 9 Mimik-Shape-Keys (`blink_L/R`, `smile_L/R`,
  `brow_up_L/R`, `jaw_open`, `mouth_wide`, `mouth_round`) sowie der verborgene
  Mundinnenraum (`Mateo_Mouth`).
- `blender/mpfb_curly_hair.py` + `assets/mpfb_textures/hair_strands.png`: rein
  geometrische, opake 3D-Lockenstränge (kein Alpha) über einer dunklen Kopfhautschale.
- `tools/prepare_mpfb_textures.py`, `tools/head_uv_polys.json`,
  `tools/export_uv_polys.py`: prozedurale Ableitung aller finalen Texturen
  (Teint, Körperhaar, gebackener Bart/Schnurrbart, Brauen, Iris, Haar,
  Mundinnenraum, Stoffe, Normal-/Roughness-Maps) aus den oben genannten Quellen.
  Die freigegebenen Referenzen (`assets/avatar/mateo_v2/face_master.png`,
  `base_standing.jpg`) dienen nur als Vorlage für Farben/Proportionen; es werden
  **keine** Referenzpixel als Fotomaske in das Modell übernommen.
- `godot/`: Godot-Szene, Materialabstimmung, Blinzel-/Smile-Laufzeitlogik,
  Test-Hooks sowie die getrennten QC-Szenen `qc_face.tscn` (800×800) und
  `qc_body.tscn` (800×1280, front/3/4/seite/back).
- `tools/export_body_hair_map.py` + `tools/body_hair_map.json`: aus dem eigenen
  finalen MPFB2-Mesh exportierte Regions-/UV-Flussdaten für die prozedurale
  Körperhaarmaske (keine Fremddaten, kein Referenzbild); `tools/make_fullbody_compare.py`
  erzeugt den direkten Ganzkörper-Vergleich zum genehmigten Master (nur lesend).
- Zweite Überarbeitungsrunde: Gesichts-Sculpt/Shapes v2, nachgeschärfte MPFB-
  Targets, überarbeitete Haut-/Bart-/Körperhaar- und Stofftexturen, dichtere
  Lockengeometrie mit texturierter Trägerschicht, radiales Tank-Band-Fit,
  korrigierter Wave-Solver (rechter Arm) und Ganzkörper-QC. Alle Änderungen sind
  projektinterne Eigenleistungen; es wurden keine neuen Fremdprogramme,
  Asset-Packs, Modelle oder kostenpflichtigen Dienste installiert oder verwendet.

## 5. Nicht im Repository

- MPFB2-Extension und Asset-Packs (nur lokale Installation),
- Blender-/Godot-Binaries, Android-SDK, Exportvorlagen, Test-Downloads,
- produktive Mateo-Daten (`data/`, Secrets, Gespräche, Erinnerungen, Medien).
