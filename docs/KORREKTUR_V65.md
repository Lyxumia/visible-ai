# Korrektur v65 (Build `mateo-v65`)

Stand: 21.12.2026 · Branch `opencode/v62-fix`

## 1. Basismodelle: Haare an der Eichel entfernt (nur Jannik, Colten, Mateo, Matthias)

- **Befund:** In den Basis-Atlanten der vier genannten Avatare lag am UV-Bereich der Eichelspitze eine dunkle, ausgefranste Linie mit haarartigen dunklen Strichen/Punkten (Jannik, Colten, Mateo auf dem Basis-Körperatlas; Matthias auf der separaten Basis-Penis-Textur). Die Nude-Varianten waren nicht Teil dieses Auftrags und blieben bei Jannik/Matthias unverändert; die Basis-Atlasbereiche wurden ausschließlich in diesem Eichel-Streifen bereinigt.
- **Umsetzung:** `Avatare/Skripte/avatar_v65_finish.py` ersetzt in einem schmalen vertikalen Streifen innerhalb des Eichel-UV-Bereichs die dunklen Haarstriche durch horizontal interpoliertes Hautbild mit feiner Hautkörnung. Außerhalb dieses Streifens wurden keine Pixel verändert (geänderte Pixel: Jannik 1.917, Colten 1.736, Mateo 1.426, Matthias 2.461; Bounding-Boxen nur im Eichel-Streifen).
- **Matthias Basis getrennt:** Da Basis und Nude sich bisher dasselbe Penis-Material teilten, erhielt nur das Basis-Modell eine separate Materialkopie `MatthiasSchweighofer_penis_basis_v65` mit bereinigter Textur; die Nude-Variante behält unverändert `MatthiasSchweighofer_penis` und `matthias_penis_v60`.
- **Unverändert:** Keine Änderungen an Penisgeometrie, Basis-Körperatlas außerhalb des Eichel-Streifens, Beinhaaren (`LegHair_*`) oder Nude-Texturen.

## 2. Achselbehaarung aus Sport in Basis und Nude (alle acht Avatare)

- Für alle acht Avatare (Mark Phillips, Colten DeRozen, Anton Drieger, Jannik Schumann, Ian Francis, Johnny Schwarz, Mateo Busch, Matthias Schweighöfer) wurde das `AxillaHair_sport`-Mesh inklusive Geometrie, Vertex-Gewichten, Vertex-Gruppen, Materialien und Modifikator auf die Objekte `AxillaHair_basis` und `AxillaHair_nude` kopiert.
- **Prüfung:** Positionen, Gewichte und Joint-Namen der exportierten `AxillaHair`-Primitives sind bei Basis und Nude für alle acht Avatare identisch zu Sport (0 abweichende Gewichte; 8/8 Avatare). Matthias’ Alltag bleibt wie zuvor ohne Achselhaar (T-Shirt).
- Die Basis- und Nude-GLBs aller acht Avatare wurden neu exportiert.

## 3. Dorsale Hand-/Fußrückenbehaarung bei Jannik und Johnny

- **Jannik:** Hand- und Fußrückenbehaarung aus dem Sport-Atlas auf den Basis-Atlas übertragen (Multiplikation mit der haar-spezifischen Abdunklung aus Sport, nur in den Hand-/Fuß-ROIs). Die Nude-Variante hatte die Sport-Behaarung bereits und blieb unverändert.
- **Johnny:** Handrückenbehaarung aus Sport auf Basis übertragen; Fußrückenbehaarung aus Nude auf Basis übertragen, da Johnny Sport Schuhe trägt und keine nackte Fußhaut zeigt. Die Nude-Variante hatte die Behaarung bereits und blieb unverändert.
- **Prüfung:** Haar-Pixelabdeckung in den Hand-/Fuß-ROIs: Jannik Basis Hand 25.401 / Fuß 44.994 (Sport 24.407 / 43.616, Nude 24.806 / 44.334); Johnny Basis Hand 17.353 / Fuß 35.540 (Sport Hand 17.090, Nude Hand 18.273 / Fuß 33.081). WebGL-Aufnahmen von Jannik Basis (Hand) und Johnny Basis (Fuß) zeigen die Behaarung; Sport/Nude unverändert.

## 4. Tests und Sichtprüfung

- **Python (isoliertes `VISIBLE_DATA`):** **307/307 OK**, inkl. neuem `tests/test_v65_basis_finish.py` (Axilla-Identität aller 8 Avatare, Eichel-Streifen ohne dunkle Haarstriche, unveränderte Nude-Texturen, Hand-/Fuß-Haarabdeckung, Materialtrennung Matthias) und angepassten Erwartungswerten in `test_v60_textures.py` / `test_avatar_catalog.py`.
- **Node/Syntax:** bestehende Node-Tests und `node --check` OK; Webkopien synchron.
- **Sichtprüfung (echtes WebGL, Edge/Chromium+SwiftShader):** Eichel-Nahaufnahmen der vier Basis-Modelle vor/nach Bereinigung (keine ausgefranste dunkle Haar-/Strichlinie mehr); Hand-/Fußrücken-Nahaufnahmen Jannik/Johnny Basis/Sport/Nude; 0 Page-Errors. Dateien/Originalpakete blieben unverändert (nur Arbeits-Master und Laufzeit-GLBs).
- **Hinweis:** Bei Matthias zeigt die Basis-Eichel im WebGL noch eine feine geometrische Naht an der Spitze (keine Textur-Haare); Geometrie wurde auftragsgemäß nicht verändert.

## 5. Deployment Spooky (21.12.2026)

- **Freigabe:** Ausdrückliche Nutzerfreigabe („Danach Deploy.“).
- **Commit/Staging:** `ea685a4`; **24 Dateien** (16 geänderte Basis-/Nude-GLBs, `app/config.py`, `web/index.html`, `web/sw.js`, `web/app.js`, `web/static/index.html`, `web/static/app.js`, `Avatare/Skripte/avatar_v65_finish.py`, `docs/KORREKTUR_V65.md`) per SHA-256-Manifest `C:\Temp\v65_manifest.json` und `v65_stage.tar` (211.302.400 Bytes). `data/` wurde nicht verändert.
- **Rollout:** 22 bestehende Dateien nach `C:\Temp\backup-v65-vor-rollout` gesichert, 2 neue ergänzt; Dienst `VisibleAI` gestoppt, Tar nach `C:\Program Files\VisibleAI` entpackt, Dienst gestartet (**Running**); **`VERIFY total=24 ok=24 bad=0`**.
- **Py-Cache-Hinweis:** Der erste Neustart meldete trotz ausgerollter `app/config.py` noch `mateo-v64`, weil das alte `app/__pycache__/config.cpython-311.pyc` (Tar-Zeitstempel 0, identische Dateigröße) als gültig galt. `app/__pycache__` wurde entfernt und der Dienst neu gestartet; danach `web_build=mateo-v65` in `/api/health` und `/api/client/config`.
- **Produktionsprüfung:** `/api/health` `status=ok`, `web_build=mateo-v65`, `platform=Windows`, `tls=true`; `/`, `/sw.js`, `/static/app.js?v=66` byteidentisch zu Manifest/Deployment; `styles.css?v=45`, `avatar3d.js?v=32`, `activities.json`, `private_clips.json`, `pair_animations.json` byteidentisch; **24/24 öffentliche/Basis-Modelle** byteidentisch zu den ausgerollten Dateien; `animations_private.glb` unverändert (24.563.156 Bytes, SHA-256 geprüft); `pair_count=212`, `mode=living`.
- **Zustand:** 13 Geräte (Hash `eb955c17cce8c13d`), 10 Gespräche/172 Nachrichten, `active_avatar=jannik`, `living.mode=living`, Musik aus, Companion leer, `config.json`-Hash `ebc9bbd8…` vor/nach identisch – keine Nutzerdaten verändert.
- **Aufräumen:** temporäre Stage-Dateien/Skripte auf dem Server entfernt, Rollback-Backup `C:\Temp\backup-v65-vor-rollout` belassen.
- **Grenze:** Verifikation der GLBs erfolgte über SHA-256/Struktur derselben getesteten Dateien; die visuelle WebGL-Prüfung erfolgte lokal mit den identischen GLBs, keine physische iPhone-/Windows-Bildschirmabnahme.
