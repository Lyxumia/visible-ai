# Texturierung – finale Ableitung

Der finale Textursatz wird deterministisch von `tools/prepare_mpfb_textures.py`
aus den lokal installierten MPFB-/MakeHuman-Assets (CC0) sowie eigenen
Prozeduren erzeugt. Die freigegebenen Referenzbilder dienen nur als Farb-/
Proportionsvorlage; es werden keine Referenzpixel als Fotomaske übernommen.

| Datei | Größe/Modus | Inhalt |
|---|---|---|
| `skin_tan.png` | 2048² RGB | sauberer, warm-mediterraner Haut-Basiston (aus `young_lightskinned_male_diffuse.png`) |
| `skin_tan_hairy.png` | 1024² RGB | finale Haut: gebackener 3-Tage-Bart/Schnurrbart, Lippen-/Lidzonen, dezente Körperhaare (11.500 Striche) |
| `skin_roughness.png` | 1024² RGB | Roughness-Datenmap (0,44–0,70) für leicht mattere Haut; kein gebackenes Licht |
| `skin_hair_mask.png` | 2048² L | Körperhaar-Zonenmaske aus dem MPFB-UV-Layout |
| `eyebrow_dark.png` | 512×128 RGBA | prozedurale Brauensträhnen (Alpha-Cutout, keine Fotomaske) |
| `eyes_brown.png` | 1024² RGBA | eigene dunkelbraune Iris mit Pupille/Limbalring auf MPFB-Sklera |
| `hair_strands.png` | 512² RGB | dunkles Espresso-Haar mit warmen Strähnen-Highlights (opak) |
| `mouth_interior.png` | 512×256 RGB | Mundinnenraum (Zähne, Zunge, dunkler Rachen) für `Mateo_Mouth` |
| `tank_white.png` + `tank_normal.png` | 1024² RGBA | warmweißes geripptes Tanktop + Original-Normalmap (Elvaerwyn, CC-BY) |
| `shorts_cream.png` + `shorts_normal.png` | 1024² | cremefarbene Twill-Shorts + prozedurale Normalmap |

Hinweis: Eine zunächst getestete Haut-Normalmap wurde im Godot-Compatibility-
Renderer zusammen mit den Morph-Targets als dunkle Dreiecks-/Punktartefakte an
UV-Nähten sichtbar und daher verworfen; die Roughness-Map bleibt als reine
Daten-Textur erhalten (siehe `README.md`, Abschnitt Materialien).
