# Drittanbieter-Hinweise – MATEO VIEW (MPFB2-Ausgabe)

Dieses Verzeichnis enthält **keine** kopierten Fremdprogramme oder Asset-Packs. Die folgenden freien Komponenten werden lokal über Blender bzw. `tools/install_mpfb.sh` installiert und zur Laufzeit der Pipeline verwendet. Die abgeleiteten Texturen und das daraus erzeugte Modell dürfen nach Maßgabe der jeweiligen Lizenzen genutzt werden; die Original-Assets bleiben in ihren Quellen.

## Werkzeuge (nicht mitgeliefert)

| Komponente | Version | Lizenz | Quelle |
|---|---|---|---|
| **MPFB2** (MakeHuman Plugin For Blender 2) | 2.0.18 | GPL-3.0-or-later | https://extensions.blender.org/add-ons/mpfb/ · https://github.com/makehumancommunity/mpfb2 |
| Blender | 5.3.0 | GPL | lokal installiert |
| Godot Engine | 4.7.2 | MIT | lokal installiert |

MPFB2 wird als Blender-Extension im Benutzerprofil installiert (`bl_ext.user_default.mpfb`), nicht in dieses Repository kopiert. Der Quellcode des Add-ons steht unter GPL-3.0-or-later; die mit MPFB erzeugten Charaktere/Assets sind davon nicht betroffen (siehe MPFB-FAQ).

## Installierte Asset-Packs (nur lokal im MPFB-Benutzerprofil)

| Pack | Inhalt / verwendete Assets | Autor(en) | Lizenz | Quelle |
|---|---|---|---|---|
| **makehuman_system_assets** | `young_caucasian_male` (Haut), `short02` (Haar), `eyebrow001`, `brown_eye`, `low-poly` Augen, Rig-/Basis-Assets | MakeHuman Community | CC0 | https://static.makehumancommunity.org/assets/assetpacks/makehuman_system_assets.html |
| **shirts03** | `elvs_male_athletic_tank1` (Basis für das weiße Tanktop, Textur `wb_tex3.png`/`wb_normals.png`) | Elvaerwyn | CC-BY | https://static.makehumancommunity.org/assets/assetpacks/shirts03.html |
| **pants03** | `elvs_male_swim_shorts1` (Basismesh für die gekürzte, umgefärbte cremefarbene Shorts) | Elvaerwyn | CC-BY | https://static.makehumancommunity.org/assets/assetpacks/pants03.html |

CC-BY-Attribution: Die ursprünglichen Tanktop- und Shorts-Meshes/Texturen stammen von **Elvaerwyn** (MakeHuman-Community, Asset-Packs `shirts03` bzw. `pants03`, CC-BY). Für MATEO VIEW wurden sie lokal umgeformt (Shorts gekürzt/verbreitert), neu eingefärbt (Tanktop warmweiß mit Rippstruktur, Shorts creme) und über eigene, vereinfachte PBR-Materialien eingebunden.

Die installierten Packs enthalten zusätzlich weitere Assets (Skins, Augen, Schuhe, weitere Shirts/Hosen), die von MATEO VIEW **nicht** verwendet werden; die Packs werden als Ganzes aus den offiziellen Archiven installiert. Nicht benötigte Zusatzpacks (Beards, zusätzliche Haar-Packs) wurden nicht installiert bzw. entfernt.

## Projektinterne Eigenleistungen

- `blender/mpfb_targets.json`: in 7 Iterationen entwickelte MPFB-Morph-Ziele (Makro + Detail + Expression-Units) für Gesicht/Körper, erstellt mit dem Modellierungs-Subagenten.
- `tools/prepare_mpfb_textures.py` + `tools/beard_uv_polys.json`: prozedurale Ableitung der finalen Texturen (Teint, Körperhaar, gebackener 3-Tage-Bart/Schnurrbart, dunklere Haare, kräftigere Brauen, dunkelbraune Iris, warmweißes Tanktop, cremefarbene Shorts, Normal Maps) aus den oben genannten Quellen. Die freigegebenen Referenzbilder (`assets/avatar/mateo_v2/face_master.png`, `assets/avatar/mateo_v2/base_standing.jpg`) dienen nur als Farb-/Proportionsvorlage; es werden **keine** Referenz-Pixel als Fotomaske in das Modell übernommen.
- `blender/build_mpfb_mateo.py`, `blender/mpfb_animations.py`: Aufbau, Rigging-Vorbereitung, Materialvereinfachung, Idle-/Wave-Aktionen und GLB-Export.
- `godot/`: Godot-Testszene, Laufzeit-Materialabstimmung, Eingabelogik und Test-Hooks.

## Nicht im Repository / nicht weitergegeben

- MPFB2-Erweiterung und Asset-Packs (nur lokale Installation),
- Blender-/Godot-Binaries, Android-SDK, Exportvorlagen,
- produktive Mateo-Daten (`data/`, `assets/avatar/`-Rohdaten, Gespräche, Secrets).
