# Privatimport aus lokalen Download-Packages (22.12.2026, v75-Bibliothek)

## 1. Auftrag und Quellen

Die beiden im lokalen Downloadordner liegenden WickedWhims-Packages wurden in die **bestehende Privatbibliothek** der Produktionslinie `mateo-v75` übernommen (nicht in die öffentliche Bibliothek):

- `WW_CherryPie_Animation_Lunar.package` (1.552.380 Bytes, SHA-256 `fda706958f2ba1442fd8e31984a1e9db42543bd99e7ab4182b8f90c80daf4012`)
- `WW_CherryPie_Bondage_Animation.package` (7.601.037 Bytes, SHA-256 `4f92749ce90587ccf28a9bba111efa9f6879f6205a6eb1fdd44b998ad7ba58be`)

Die Quellpakete wurden nur lesend geöffnet und **nicht** ins Repository kopiert. Im Repository liegen ausschließlich die gebackenen Clips, die neutralen Manifeste/Kataloge und das Importskript.

## 2. Technische Prüfung und Umfang

| Paket | CLIP-Ressourcen | Humanoid kompatibel | Abgelehnt (Objekt/unreferenziert) | importiert |
|---|---:|---:|---:|---:|
| `WW_CherryPie_Animation_Lunar.package` | 15 | 10 | 5 | **10** (`private_123`–`private_132`) |
| `WW_CherryPie_Bondage_Animation.package` | 46 | 30 | 16 | **30** (`private_133`–`private_162`) |
| **Summe** | **61** | **40** | **21** | **40** |

- Alle 40 importierten Clips sind humanoid kompatibel (Kernrig `b__ROOT_bind__`, `b__Pelvis__`, Hände/Füße vorhanden), bewegt und nicht statisch; 175 Knochenkanäle je Quellclip, 30-fps-Zeitbasis.
- Die 21 abgelehnten Clips sind nicht-humanoid (Objekt-/Bett-/Requisitenanimationen oder nicht referenzierte Varianten) und wurden nicht importiert.
- Die Clips sind als sparse Translation-/Rotationsspuren auf das kanonische Jannik-Rig konvertiert (`_conversion_table`/`_convert_clip_tracks` aus `avatar_animation_library.py`), ohne Scale-Spuren. Root-Translation ist null (in-place).
- Die 40 neuen Clips wurden nach dem Baking mit `tools/motion_analyze_v67.py` (reale FK-Analyse des GLB) untersucht und neutral nach Bewegungsprofil benannt (z. B. „Sitzende ruhige Pose 12 · Hände am Körper“); keine expliziten Akt-/Posennamen im Web-Manifest oder Katalog.

## 3. Integration in die bestehende Privatbibliothek (v75)

- **`assets/avatar3d/animations_private.glb`:** 122 → **162 Animationen** (`private_01`–`private_122` unverändert erhalten, `private_123`–`private_162` angehängt); Größe 24.563.156 → **33.551.652 Bytes**. Knoten (186 inkl. `JannikSchumann_Rig`) und bestehende Accessoren bleiben erhalten.
- **`web/static/avatar3d/private_clips.json`:** `count` 122 → **162**, 40 neue Einträge mit Kategorie `nude`, `required_outfit: "nude"`, `section: "private"`, `group: "solo"`, `participants: 1`, `outfits: ["nude"]`, Bewegungsprofil und eindeutigem neutralen Namen; keine Quellpaket-/NSFW-Namen.
- **`Avatare/Animations/private_clips.json`:** internes Vollmanifest 122 → **162** mit Quellpaket, Resource-Keys, Ticks, Bones, Digest und Anzeigename der neuen Clips.
- **`web/static/avatar3d/activities.json`:** **709 Aktivitäten = 547 öffentlich + 162 privat** (zuvor 669 = 547 + 122). Neue private Aktivitäten `private_123`–`private_162`, Kategorie `nude`, `private: true`, ohne Szene/Effekt, Sprachbefehl `Zeig Privatvorführung N`, Alternativen aus dem neutralen Anzeigenamen. Sie sind ausschließlich im Privatmodus sichtbar.
- **`app/jannik.py`:** musste nicht geändert werden; die v75-Laufzeit lädt `PRIVATE_MOVEMENTS` dynamisch aus `private_clips.json`.
- **`Avatare/Skripte/avatar_private_downloads_import.py`:** reproduzierbarer Audit-/Importpfad (`--audit`, `--apply`), idempotent (zweiter Lauf: `added: 0`, GLB-Hash unverändert `21d02533…`).
- **Dokumentationsartefakte:** `docs/v70_library_report.json`, `web/static/avatar3d/curated_manifest.json`, `docs/v72_activity_matrix.json`/`.csv` auf 709/162 fortgeschrieben (historische v69-Werte bleiben als solche gekennzeichnet).
- **Nicht verändert:** bestehende 122 Privatclips, öffentliche Aktivitäten, `pair_animations.json`, Avatar-GLBs/-Master, `data/`, Web-Client-Code. Die neuen Clips sind Einzelclips; eine Paar-Synchronisation/Requisitenbindung wurde nicht ergänzt.

## 4. Prüfung

- **Neu:** `tests/test_private_downloads_import.py` — 3/3 OK (162 nummerierte Clips in GLB/Manifesten/Katalog, 40 neue Clips mit echten nicht-konstanten Tracks, Laufzeiten konsistent, neutrale Namen, eindeutige Befehle, Web-Manifest frei von Quell-/Paketnamen).
- **Angepasste Bestandstests:** `tests/test_private_xxx_v64.py`, `test_v67_library.py`, `test_v68_corrections.py`, `test_sanierung_v62.py`, `test_v69_props.py`, `test_v70_wellness.py`, `test_v71_apartment.py`, `test_v72_quality.py`, `test_v74_korrektur.py`, `test_avatar_catalog.py` auf 162 private / 709 Gesamtaktivitäten fortgeschrieben.
- **Gezielter Lauf:** 113 Tests (Private, Katalog, Berichte, Matrix, Wellness, Apartment, v74) **OK**.
- **JS/Syntax:** `node tests/test_jannik_director.js`, `test_arm_flex.js`, `test_avatar_cache.js`, `test_mouth_patch.js`, `node --check` für `avatar3d.js`/`jannik.js`/`app.js`, `py_compile` OK.
- **Idempotenz:** zweiter `--apply`-Lauf `added: 0`, GLB-SHA-256 `21d025336fddbafa2d492f3a1d461baa8f940a1558bc9ac2b11428233a9eee14` unverändert.

## 5. Grenzen

- Die Quellclips sind für Zwei-Akteur-Szenen und teils Requisiten (Bett/Fesseln) gedacht; in der Privatbibliothek werden sie als Solo-Clips auf einem Avatar dargestellt. Partnerpositionierung, Requisiten und Kollisionskorrektur sind nicht Teil dieses Imports.
- Keine neue visuelle Browser-/Geräteabnahme aller 40 neuen Clips in diesem Lauf; geprüft wurden GLB-Struktur, Trackbewegung, Laufzeiten, Katalog-/Gating-Verträge, Manifestkonsistenz und Idempotenz.
- Die v75-Produktion war zum Zeitpunkt des Imports bereits auf `mateo-v75`; der Import wurde auf diesem Stand integriert und nicht auf den älteren v61-Stand aufgesetzt.

## 6. Deployment Spooky (22.12.2026)

- **Feature-Commit:** `536ab28` (Branch `opencode/dev`, auf `f3f96e4`/v75 aufgesetzt). Kein Push möglich: In diesem lokalen Repository ist **kein Git-Remote** konfiguriert und `gh` ist nicht angemeldet; der Commit liegt lokal vor.
- **Staging:** 3 Laufzeitdateien (Tar 10 MB) nach `C:\Temp\v75_private_import.tar.gz` übertragen, nach `C:\Temp\v75-private-import` entpackt und per SHA-256 geprüft:
  - `assets/avatar3d/animations_private.glb` — 33.551.652 Bytes, SHA-256 `21d025336fddbafa2d492f3a1d461baa8f940a1558bc9ac2b11428233a9eee14`
  - `web/static/avatar3d/private_clips.json` — 91.446 Bytes, SHA-256 `151cf3f11b85681bdb7c23c3fc48f6f09f30f541107491fee909c0a355aee3c7`
  - `web/static/avatar3d/activities.json` — 776.250 Bytes, SHA-256 `97130f56bd444ab1140c3ca55ec86213a5afc66acb847d524852ee75e95ca8de`
- **Backup:** die drei bisherigen Produktionsdateien nach `C:\Temp\backup-v75-private-import-20261222` gesichert (vorher: GLB `32f793a4…`, private_clips `525b16d6…`, activities `473b8a1a…`).
- **Rollout:** Dateien nach `C:\Program Files\VisibleAI` kopiert, `app\__pycache__` entfernt, Dienst `VisibleAI` neu gestartet → **Running/Automatic**; kein `app/`-Code geändert, `data/` unangetastet.
- **Verifikation:** 3/3 Kopien SHA-256-identisch; `/api/health` `status=ok`, `web_build=mateo-v75`, `platform=Windows`, `tls=true`; Katalog **709 Aktivitäten / 162 privat** (letzte `private_162`), `private_clips.json` **count=162**; `/api/avatar/3d/animations-private` ohne Anmeldung **401**, mit Admin-Token **200**, 33.551.652 Bytes, SHA-256 `21d02533…`. Temporäre Stage-/Tar-/Skriptdateien auf Spooky entfernt, Backup belassen.
