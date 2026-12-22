# Helle Avatar-Beleuchtung zu jeder Tageszeit und sichtbare Fußrückenbehaarung (22.12.2026)

Branch `opencode/dev` · Build `mateo-v77` · auf Spooky deployt · Datum 22.12.2026

## 1. Ursachen

- **Dunkle Avatare:** `app/avatar3d_layout.js` (erzeugt aus `tools/build_v71_apartment.py`) senkte die Avatar-Beleuchtung in der Abend- und Nachtphase massiv ab: Nacht `ambient 0.26`, `key 0.12`, `fill 0.10`, `rim 0.16`, `exposure 0.86` und dunkler bläulicher Key; Abend `key 0.55`, `exposure 0.96`. Der `groundColor` der HemisphereLight war nachts fast schwarz (`0x0c111b`). Die Basislichter in `web/static/avatar3d.js` lagen nur bei `ambient 0.72`, `key 1.05`, `fill 0.46`, `rim 0.42`; es gab kein kameraseitiges Fülllicht.
- **Nicht sichtbare Fußrückenbehaarung:** `_dorsal_foot_field` in `Avatare/Skripte/avatar_hair_v66.py` erfasste nur einen schmalen Streifen des mittleren Spanns (y bis −0,155, z bis 0,15) und blendete Richtung Zehengrundgelenke aus. Die Striche waren mit 0,16–0,42 Alpha und 1-px-Breite so fein, dass sie nach Mipmapping im Vollkörper-/WebGL-Bild in der Haut verschwanden.

## 2. Umsetzung

### 2.1 Beleuchtung

- **Layoutphasen (`tools/build_v71_apartment.py` → `web/static/avatar3d/apartment.json`, `web/static/avatar3d_layout.js`):** Alle Phasen behalten eine helle Studio-Grundausleuchtung; nur Hintergrundfarbe, leichte Tönung und Raumlampen unterscheiden sich noch:

| Phase | ambient | key | keyColor | fill | rim | exposure |
|---|---:|---:|---|---:|---:|---:|
| morning | 0,99 | 1,32 | `#fff3e4` | 0,71 | 0,57 | 1,10 |
| day | 1,04 | 1,38 | `#fff8ee` | 0,76 | 0,60 | 1,12 |
| evening | 0,95 | 1,26 | `#ffe8d0` | 0,68 | 0,54 | 1,08 |
| night | 0,92 | 1,20 | `#f7f4f0` | 0,66 | 0,52 | 1,06 |

- **Harte Untergrenze in `web/static/avatar3d_apartment.js`:** `AVATAR_LIGHT_FLOOR = { ambient: 0.90, key: 1.18, fill: 0.62, rim: 0.48, exposure: 1.04 }`; `setApartmentDayLight()` klemmt jede Phase auf diese Mindestwerte und setzt den Hemisphere-GroundColor auf helle Werte (`0x485060` nachts statt fast schwarz). Eine abgesenkte Konfiguration kann den Avatar damit nicht mehr dunkel machen.
- **Basislichter (`web/static/avatar3d.js`):** Hemisphere `(0xfff7ef, 0x4a5260, 0.98)`, Key `(0xfff3e4, 1.32)`, Fill `(0xdbe9ff, 0.72)`, Rim `(0xffffff, 0.56)`, Exposure `1.10`. Zusätzlich ein kameraseitiges Fülllicht `avatarFill` (`PointLight`, Intensität 0.36, ohne Abfall), das in jedem Frame auf die Kameraposition gesetzt wird – damit sind Gesicht/Front auch in Rück-/Seitenansichten und allen Kameramodi ausgeleuchtet, ohne die Raumstimmung zu verändern.
- **Cache/Build:** `mateo-v77`, `app.js?v=80`, `avatar3d.js?v=46`, `avatar3d_layout.js?v=7`, `avatar3d_apartment.js?v=9`; Root-/Static-Kopien synchron.

### 2.2 Fußrückenbehaarung

- **`_dorsal_foot_field`** deckt jetzt den gesamten Spann vom Knöchel bis zu den Zehengrundgelenken ab (x 0,028–0,178 m, y −0,192–0,082 m, z 0,005–0,168 m, Normale `nz > 0,08`, weicher Verlauf, leicht dünnerer Übergang zur Ferse). Feldfläche pro Avatar: ca. **719–861 cm²** (vorher ca. 461–560 cm²).
- **Sichtbarer Groom für den Fußrücken:** eigener Fußpass mit `density *= 2.85`, `length_m *= 1.85` (ca. 4,8–12 mm), Alpha `0.34–0.64`, Breite `×1.65` und mindestens 2 px (Supersampling 2×), damit die Haare auch nach LANCZOS-Downsampling und GLB-Textur-Mipmapping sichtbar bleiben. Übrige Körperregionen (Beine, Arme, Brust, Handrücken, Gesäß) bleiben unverändert.
- **Neuaufbau:** 31 Atlanten über `avatar_hair_v66.py --build` erzeugt (Matthias Basis nutzt wie bisher den Nude-Atlas), auf alle 8 kanonischen Blender-Master angewendet (`--apply --write`) und **32 GLBs** (`basis`, `alltag`, `sport`, `nude` je Avatar) mit `VISIBLE_AVATAR_DIR="$PWD/Avatare/Master"` neu exportiert. Geometrie unverändert: **1.618.651 Vertices, 2.708.509 Dreiecke**; GLB-Gesamtgröße **325.203.212 B** (Budget in `test_v66_body_hair.py` auf 327.000.000 B angepasst). Lokale Sicherung der vorherigen Master/GLBs unter `$TMPDIR/opencode/hair_v67_test/backup_all/`.

## 3. Nachweise (echte Renderings und Browser)

- **Browser (WebGL, Headless Edge/Chromium 1280×850, isolierter lokaler Server):** Jannik in der Wohnung, Phasen `day`, `evening`, `night` per `setApartmentDayLight(hour, ['living'], phase)` gesetzt; tatsächliche Werte aus dem Client: ambient 1.04/0.95/0.92, key 1.38/1.26/1.20, fill 0.76/0.68/0.66, rim 0.60/0.54/0.52, exposure 1.12/1.08/1.06, `avatarFill=0.36`; 3 Screenshots (`avatar_day.png`, `avatar_evening.png`, `avatar_night.png`) und Seiten-Screenshot (`page_night.png`) lokal unter `$TMPDIR/opencode/lighting_shots/` gesichtet: Avatar in allen drei Phasen gleichmäßig hell, keine dunklen Schatten, 0 Page-/Console-Errors. Keine Screenshots mit echten Inhalten im Repository.
- **Blender (5.3.0, EEVEE, 900×900, echte Master):** Für alle 8 Avatare Fußrücken-Nahansicht und Ganzkörper gerendert (`$TMPDIR/opencode/v77_renders/`), Kontaktbögen `contact_foot.png` und `contact_full.png` gesichtet. Ergebnis: bei allen 8 Avataren ist die feine Behaarung vom Spann bis zu den Zehengrundgelenken deutlich sichtbar (Ian bewusst leichter, aber klar erkennbar), keine Haare auf Schuhen/Kleidung, keine neuen Artefakte; Ganzkörper natürliche Verteilung.
- **Tests:** `test_owner_access`/`test_groq_cloud` unverändert; angepasst/ergänzt: `test_v60_textures.py`, `test_v65_basis_finish.py`, `test_v66_body_hair.py` (Hash-/Budget-/Fußrückenwerte), `test_v71_apartment.py` (Mindestlicht je Phase), neu `tests/test_v77_lighting_hair.py` (Phasen-Floors, Client-Tokens, Fußrückenfeld/-groom, ≥30.000 Haar-Pixel im Fuß-ROI bei allen 8 Avataren in Basis/Nude). Gezielter Lauf `test_v60_textures`, `test_v65_basis_finish`, `test_v66_body_hair`, `test_v71_apartment`: **35/35 OK**; `test_v77_lighting_hair`: **3/3 OK**. Gesamte Python-Suite: **450 Tests, 445 OK, 5 vorbestehende Fehlschläge** (`test_avatar_catalog` 603-vs.-643-Archivdeckung; 4× `test_voice_pipeline_tuning` Prompt-Header) – nicht durch diese Änderung verursacht.
- **Syntax/Kopien:** `node --check` für `avatar3d.js`, `avatar3d_apartment.js`, `avatar3d_layout.js`, `app.js` (Root/Static), `sw.js`; `py_compile`; `web/index.html` = `web/static/index.html`, `web/app.js` = `web/static/app.js`.

## 4. Deployment Spooky (22.12.2026)

- **Staging:** 51 Dateien (App-`config.py`; Web-Root/-Static inkl. `avatar3d/*.js` + `avatar3d/apartment.json`; 32 GLBs; 7 Master + Mark-Master) per SHA-256-Manifest (683.819.543 B) als Tar (565 MiB) nach `C:\Temp` geladen; alle 51 Staging-Hashes geprüft.
- **Rollout:** Bestehende Dateien gesichert nach `C:\Temp\backup-v77-lighting-hair-20261222`; Dienst `VisibleAI` gestoppt, 51 Dateien nach `C:\Program Files\VisibleAI` kopiert, `__pycache__` entfernt, Dienst gestartet → **Running**; Temp-Staging/Tar/Manifest/Skript entfernt, Backup belassen, `data/` unangetastet.
- **Produktionsprüfung (Tailscale, ohne Schlüssel):** `/api/health` **200** mit `web_build=mateo-v77`, `platform=Windows`, `pairing_required=false`, `local_network_only=true`; `/` liefert `mateo-v77` mit `/static/avatar3d.js?v=46`, `/static/avatar3d_layout.js?v=7`, `/static/avatar3d_apartment.js?v=9`, `/static/app.js?v=80`; gelieferte `avatar3d.js` enthält neue Lichter + `avatarFill`, `avatar3d_apartment.js` enthält `AVATAR_LIGHT_FLOOR`, Layout-Nachtphase `ambient 0.92/key 1.20/fill 0.66/rim 0.52/exposure 1.06`. Live-GLB-Hashes für `jannik_schumann/nude`, `mark_phillips/nude`, `ian_francis/nude`, `matthias_schweighoefer/basis` stimmen mit den lokalen Dateien überein.
- **Hinweis Server-Portrait-Renderer:** `/api/avatar/3d/frame` liefert 503 mit `Jannik portrait renderer unavailable (RuntimeError: Expected one clothed render mesh)`; dieselbe Meldung tritt mit dem **Backup-Master vor dieser Änderung** auf (lokal reproduziert), ist also vorbestehend und nicht durch die neuen Master verursacht. Die WebGL-3D-Ansicht nutzt die GLBs und ist davon nicht betroffen.

## 5. Grenzen

- Keine physische iPhone-/Windows-/GPU-Bildschirmabnahme; Browser- und Blender-Nachweise sind lokale echte Renderings/Emulation.
- Fußrückenbehaarung ist eine texturbasierte, prozedurale Nachbildung (kein echtes 3D-Haarmesh); die Dichte bleibt bewusst avatar-individuell (Ian leichter).
- Der vorbestehende `/api/avatar/3d/frame`-Fehler (Galerie-Portrait) bleibt außerhalb dieses Auftrags offen; er wurde nicht stillschweigend behoben oder als erledigt gemeldet.
