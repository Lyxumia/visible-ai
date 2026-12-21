# Privatbibliothek aus dem lokalen Ordner `Avatare/XXX` (v64, Build `mateo-v64`)

Stand: 21.12.2026 · Branch `opencode/v62-fix` · lokaler Arbeitsstand, Produktions-Rollout siehe Abschnitt 5.

## 1. Auftrag und Quellen

Der lokale Sims-4-Ordner `Avatare/XXX` (unter dem lokalen Electronic-Arts-Avatare-Verzeichnis) wurde rekursiv geprüft. Er enthält 16 `.package`-Dateien sowie mehrere Unterordner mit Skyrim-/SKSE-Dateien (`.dll`, `.nif`, `.dds`, `.esp`, Skripte). Die Quellen wurden **nicht** ins Repository kopiert und blieben unverändert; nur die daraus gebackenen privaten Animationen und die Zuordnungsmanifeste wurden übernommen.

- **Animationspakete mit kompatiblen Clips (9 neu + bestehendes `WW_Desireee_Animations.package`):**
  - `Beebavel_WickedWhimsAnimation.package`
  - `Kzero91Femdom_Foot_Animations.package`
  - `MaleSoloSelfSuck.package`
  - `WW_Anonny_Animations.package`
  - `WW_CherryPie_Animation.package`
  - `WW_CherryPie_Animation_CumMesh.package`
  - `WW_KyleWoohoo_NSFW.package`
  - `WW_SexyLunella_Animations.package`
  - `WW_SexyLunella_Rough_Animations.package`
  - `WW_Desireee_Animations.package` (bereits als bestehende `private_01`–`private_41` integriert)
- **Nicht-Animationspakete ohne S3CLIP-Ressourcen (übersprungen):** `BQ_CumInflationHentai.package`, `Ball Gag.package`, `Box XXX.package`, `CherryPie_CumMesh.package`, `Sofa Box XXX.package`, `TheRelaxer.package` (Objekte/Accessoires/Meshes, keine spielbaren Skeleton-Animationen).
- **Unterordner:** `3D CumFX 0.1.x–0.4.0`, `Cum SOS anim LE/SE`, `Cum test batch files for console`, `Cumshot for OStim SA`, `SexLab Cumshot 1.7.3` enthalten ausschließlich Skyrim-Mods (SKSE-Plugins, NIF-Meshes, DDS-Texturen) und keine Sims-4-S3CLIP-Animationen; sie wurden nicht importiert.

## 2. Technische Prüfung

- **Parser-Erweiterung:** `Avatare/Skripte/avatar_private_clips.py` unterstützt jetzt auch den kompakten DBPF-Index v2 (Flags `2`, 8-Byte-Header, 28-Byte-Einträge), den neuere Pakete (`Kzero…`, `WW_SexyLunella…`, `WW_Kyle…`, `MaleSoloSelfSuck…`) verwenden. Das Speicherbudget für entpackte Clips wurde auf 256 MB erhöht (große Pakete mit bis zu 625 Clips).
- **Audit (`Avatare/Skripte/avatar_private_xxx_import.py --audit`):**
  - 16 Pakete gescannt, **1.559 CLIP-Ressourcen**, **1.013** humanoid kompatible Clips geparst, **546** inkompatibel/abgelehnt (andere Rigs/fehlende Pflichtknochen), **7** statisch (≤ 2 Ticks), **1.006** bewegte Clips, davon **992 eindeutig** (Hash-Deduplizierung über alle Pakete).
  - Davon sind **41** die bereits vorhandenen `private_01`–`private_41`; **951** neue eindeutige Clips standen zur Auswahl.
- **Auswahl:** **81 neue Clips** aus allen neun neuen Animationspaketen wurden ausgewählt, im echten WebGL-Renderer als Kontaktbögen mit drei Zeitpunkten gesichtet und auf korrekte Darstellung geprüft (keine fehlenden Clips, keine T-Pose-/NaN-Fälle, keine Duplikate). Die übrigen 870 neuen Clips wurden nicht eingebunden: viele sind stark ähnliche Paar-/Positionsvarianten, und 951 zusätzliche Clips würden die private GLB auf ca. 130 MB und die private Liste auf fast 1.000 Einträge anwachsen lassen (auf dem iPhone nicht vertretbar). Die Quellen bleiben unverändert; eine spätere Erweiterung ist möglich.

| Quellpaket | CLIP-Ressourcen | kompatibel | statisch | bewegt | eindeutig | neu ausgewählt |
|---|---:|---:|---:|---:|---:|---:|
| Beebavel_WickedWhimsAnimation | 375 | 259 | 7 | 252 | 240 | **16** |
| Kzero91Femdom_Foot_Animations | 73 | 47 | 0 | 47 | 45 | **12** |
| MaleSoloSelfSuck | 1 | 1 | 0 | 1 | 1 | **1** |
| WW_Anonny_Animations | 35 | 35 | 0 | 35 | 35 | **15** |
| WW_CherryPie_Animation | 5 | 4 | 0 | 4 | 4 | **4** |
| WW_CherryPie_Animation_CumMesh | 2 | 1 | 0 | 1 | 1 | **1** |
| WW_KyleWoohoo_NSFW | 8 | 6 | 0 | 6 | 6 | **4** |
| WW_SexyLunella_Animations | 625 | 377 | 0 | 377 | 377 | **16** |
| WW_SexyLunella_Rough_Animations | 387 | 242 | 0 | 242 | 242 | **12** |
| **Summe neue Pakete** | **1.511** | **972** | **7** | **965** | **951** | **81** |
| WW_Desireee (Bestand) | 48 | 41 | 0 | 41 | 41 | 0 (41 erhalten) |

## 3. Integration in Visible AI

- **`assets/avatar3d/animations_private.glb`:** 122 Animationen (`private_01`–`private_41` unverändert aus dem Bestand, `private_42`–`private_122` neu angehängt), **24.563.156 Bytes**. Die neuen Clips sind als sparse Tracks (nur animierte Knochen, Translation/Rotation, LINEAR) auf dem kanonischen Jannik-Rig gebacken und werden vom bestehenden Client-Retargeting auf alle acht Avatare übertragen.
- **Private Aktionen:** `web/static/avatar3d/activities.json` enthält **91 öffentliche + 122 private = 213 Aktivitäten** in 14 Kategorien. Die neuen privaten Einträge heißen neutral `Privatclip 42` … `Privatclip 122` (Kategorie `privat`, `private: true`, Sprachbefehl `Privatclip N`, Alternativen `Privat N`, `Clip N`, `Privatvorführung N`). Sie erscheinen ausschließlich im Privatmodus in der Kategorie **„Privat · Nur im Privatmodus“**; außerhalb des Privatmodus werden sie weder angeboten noch ausgeliefert.
- **Manifeste:** `web/static/avatar3d/private_clips.json` (öffentlich sicheres Manifest: ID, Name, Dauer; keine Quell-/NSFW-Paketnamen) und `Avatare/Animations/private_clips.json` (vollständige interne Zuordnung je `private_XX` zu Quellpaket, Low/High-Key, Tick-Anzahl). `app/jannik.py` lädt `PRIVATE_MOVEMENTS` dynamisch aus dem Web-Manifest.
- **Paare:** `pair_animations.json` enthält 212 Paare (darunter 61 private Paare), weiterhin nur im Privatmodus und ausschließlich mit privaten Aktivitäten.
- **Browserprüfung (Edge/Chromium+SwiftShader, lokaler Testserver, `mateo-v64`):**
  - Privatmodus aus: 91 Aktivitäten, 14 Kategorien, keine private Karte.
  - Privatmodus an: 213 Aktivitäten, 15 Kategorien inkl. „Privat · Nur im Privatmodus · 122“; Kategorie `privat` listet 122 Einträge von `private_01` bis `private_122`.
  - Klick auf `private_122`: `lastActivity=private_122`, `playingClip=private_122`, `actionRunning=true`, 0 Page-Errors; Screenshot gesichtet.
  - Alle **122/122 privaten Clips** per `debugPose` geladen: 0 fehlende/fehlerhafte Clips.
  - Privatmodus aus: privater Clip wird beendet, Modell/Aktivität zurückgesetzt; `/api/avatar/3d/animations-private` liefert ohne Anmeldung 401, ohne Privatmodus 403, im Privatmodus 200 (24.563.156 Bytes).
- **Tests:** **303/303 Python OK** (neu: `tests/test_private_xxx_v64.py` mit Manifest-/GLB-Konsistenz, Kanalvalidierung, Gating und privaten Paaren), Node-Tests und `node --check` OK, Webkopien synchron.

## 4. Grenzen

- Die Auswahl umfasst 81 der 951 neuen kompatiblen Clips (bewusste Kuratierung für mobile Größe und Bedienbarkeit). Nicht ausgewählte Clips sind nicht in der App verfügbar, bleiben aber in den lokalen Quellpaketen erhalten.
- Die 81 neuen Clips sind Solo-Darstellungen von teils für Paare/props gedachten Sims-Animationen; Requisiten/Partner sind nicht Teil der App.
- Geprüft wurde mit Headless-Edge/Chromium+SwiftShader und privatem Testgerät; keine physische iPhone-Abnahme des Privatmodus in diesem Lauf.
- Die Quellpakete selbst werden nicht mitversioniert oder deployt (nur die gebackene `animations_private.glb` und die Manifeste).

## 5. Deployment Spooky (21.12.2026)

- **Freigabe:** Explizite Nutzerfreigabe („… und deployen“). Der Rollout enthält deshalb zusätzlich die seit `mateo-v61` lokal entwickelten Builds `mateo-v62`/`mateo-v63` (kuratierte Animationen, UI-Sanierung, Live-Mode-/Modus-Stabilität, Haar-/Matthias-/TINISIMS-Korrekturen) sowie die neue Privatbibliothek `mateo-v64`.
- **Commit/Staging:** `5776b61`; 59 Dateien (App `config.py`/`jannik.py`/`living.py`, Web-Shell/Assets, 33 GLBs inkl. `animations_private.glb` mit 24.563.156 Bytes, Kataloge/Manifeste, Skripte, Doku) per SHA-256-Manifest `C:\Temp\v64_manifest.json` und `v64_stage.tar` (436.254.720 Bytes). `data/` wurde nicht verändert.
- **Rollout:** 50 bestehende Dateien nach `C:\Temp\backup-v64-vor-rollout` gesichert, 9 neue Dateien ergänzt; Dienst `VisibleAI` gestoppt, Tar nach `C:\Program Files\VisibleAI` entpackt, Dienst gestartet (**Running**); **`VERIFY total=59 ok=59 bad=0`**. Temporäre Stage-Dateien/Skripte auf dem Server entfernt, Backup belassen.
- **Produktionsprüfung:** `/api/health` `status=ok`, `web_build=mateo-v64`, `platform=Windows`, `tls=true`; `/`, `/sw.js`, `/static/app.js?v=65`, `/static/styles.css?v=45`, `/static/avatar3d.js?v=32`, `activities.json`, `private_clips.json`, `pair_animations.json` alle byteidentisch zum Manifest; **24/24 öffentliche/Basis-Modelle** byteidentisch zu den ausgerollten Dateien; `animations_private.glb` byteidentisch zum lokalen Stand (24.563.156 Bytes, SHA-256 geprüft), ohne Anmeldung **401**, mit Admin-Token **200**; `/api/client/living` OK (`pair_count=212`, `mode=living`).
- **Zustand:** 13 Geräte (Hash `eb955c17cce8c13d`, vor/nach identisch), 10 Gespräche/171 Nachrichten, Living-Modus `living`, Musik aus, Companion leer, kein Pairing. `active_avatar` wechselte von `jannik` auf `mark_phillips` (bestehender Client-Persona-Sync beim ersten Kontakt); keine Gespräche/Geräte/Erinnerungen verändert.
- **Ehrliche Grenze:** Die Produktionsprüfung erfolgte über lokale HTTPS-/API-Endpunkte und Admin-Token auf dem Server; kein physischer iPhone-Test des neuen Privatmodus.
