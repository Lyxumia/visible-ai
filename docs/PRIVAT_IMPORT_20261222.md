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
