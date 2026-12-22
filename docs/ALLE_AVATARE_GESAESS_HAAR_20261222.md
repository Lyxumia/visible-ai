# Alle Avatare: natürliches Gesäß, Gesäßbehaarung, Hand- und Fußrücken (22.12.2026)

Branch `opencode/dev` · Basis `f3f96e4` (`mateo-v75`) · Feature-Commit `ab872ba` · Build bleibt `mateo-v75`

## 1. Ausgangslage

Die vorige Jannik-Korrektur (`e8086e4`) hatte gezeigt, dass die Gesäßkontur aus der Seite bei den übrigen Sims-Avataren dasselbe Grundproblem hatte: flache, senkrechte Gesäßfläche mit abrupter unterer Kante bzw. oberem Übergang. Zusätzlich fehlte bei allen anderen Avataren ein Gesäßhaarfeld, die Hand-/Fußrückenhöhe war auf Jannik/Johnny beschränkt und das Handfeld prüfte nur die falsche Normalkomponente (`nz` statt `ny`). Auf den Fußrücken von Mark und Ian lagen außerdem harte helle Polygonflächen aus der alten Bein-Aufhellung (Mark-LUT-/Beinmaske bzw. Ian-`lift_leg_skin`-Maske), die beim neuen Dorsalhaar besonders sichtbar gewesen wären.

## 2. Umsetzung

### 2.1 Gesäßgeometrie für alle acht Avatare (`Avatare/Skripte/avatar_jannik_glute.py`, generalisiert)

- Das bestehende reproduzierbare v2-Verfahren wurde auf alle acht Avatare erweitert (`--avatar all` oder `--avatar NAME`, Standard `all`). Jannik behält sein spezifisches `v2`-Profil (`jannik_butt_fix = v2`); die übrigen sieben erhalten `glute_fix = v2_natural`.
- Gemeinsames normalisiertes Zielprofil (weiche Infraglutealfalte bei z≈0,84 m, Maximum z≈0,98 m, Lendenübergang z≈1,10 m, Rima ani) wird pro Avatar auf die eigene gemessene Gesäßprojektion skaliert (geglätteter Wangen-Peak × 1,045; Spaltentiefe 0,75–1,20 × 14 mm). Damit bekommen kleinere/flachere Körper (Anton, Ian) keine künstlich aufgeblasene Jannik-Form, während kräftigere Körper (Johnny, Colten) ihre Proportion behalten.
- Angewendet auf Basis, Nude, Alltag und Sport. Hautvarianten snappen nur die äußere Rückenfläche; Kleidungsvarianten verschieben alle Rücken-Layer positionsgleich, ohne den oberen Bundbereich (z>1,0 m) zu bewegen, und ohne zusätzliche Spaltkerbe in der Kleidung (verhindert Durchscheinen von Haut am Hosenbund). Shape Keys werden mitgeführt; Topologie, UVs und Gewichte bleiben unverändert.
- Parameter je Avatar:

| Avatar | Ziel-Peak y (m) | Skalierung | Spaltentiefe (m) |
|---|---:|---:|---:|
| Mark Phillips | 0,1240 | 0,939 | 0,0132 |
| Colten DeRozen | 0,1363 | 1,032 | 0,0145 |
| Anton Drieger | 0,1068 | 0,809 | 0,0113 |
| Jannik Schumann | 0,1320 | 1,000 | 0,0140 |
| Ian Francis | 0,1115 | 0,844 | 0,0118 |
| Johnny Schwarz | 0,1448 | 1,097 | 0,0154 |
| Mateo Busch | 0,1289 | 0,976 | 0,0137 |
| Matthias Schweighöfer | 0,1344 | 1,018 | 0,0143 |

- Idempotenz: zweiter Lauf über alle acht Master meldet für alle `GLUTE_SKIP` (Jannik `jannik v2`, übrige `v2_natural`). `py_compile` OK.

### 2.2 Behaarung für alle acht Avatare (`Avatare/Skripte/avatar_hair_v66.py`, `avatar_matthias_skin.py`)

- **Gesäßhaar:** `_glute_field` gilt jetzt für alle acht Avatare; Dichte und Farbe folgen dem jeweiligen Profil (Haarfarbe unverändert aus `PROFILES[avatar]["rgb"]`), Fluss abwärts/leicht auswärts, im Spalt ausgedünnt.
- **Hand- und Fußrücken:** `DORSAL_AVATARS` umfasst alle acht Avatare; Handfeld nutzt korrekt die A-Pose-Rückennormale (+Y), Fußrückenfeld deckt beide Spannflächen bis zu den Zehengrundgelenken ab (Sohlen/Zehenspitzen bleiben frei). Schuhe/Kleidung bleiben über die Haut-/Nude-Referenzmaske ausgespart.
- **Profilwerte (Striche/m²):**

| Avatar | Gesäß | Handrücken | Fußrücken |
|---|---:|---:|---:|
| Mark Phillips | 52.000 | 31.000 | 43.000 |
| Colten DeRozen | 62.000 | 37.000 | 51.000 |
| Anton Drieger | 48.000 | 29.000 | 40.000 |
| Jannik Schumann | 68.000 | 40.000 | 56.000 |
| Ian Francis | 26.000 | 18.000 | 22.000 |
| Johnny Schwarz | 62.000 | 38.000 | 52.000 |
| Mateo Busch | 59.000 | 35.000 | 49.000 |
| Matthias Schweighöfer | 76.000 | 45.000 | 63.000 |

- **Hauttonung/Highlight-Flecken:** `warm_skin` nutzt eine optionale Relaxed-Highlight-Maske; auf Alltag/Sport ist sie über die rohe Nude-Referenz (max. 30 RGB-Stufen) auf exponierte Haut begrenzt, sodass beige/bunte Kleidung unverändert bleibt. Helle Hautwashes auf Gesäß/Fußrücken werden dadurch konsistent mitgetönt (z. B. Jannik-Alltag, Johnny-Fußrücken).
- **Mark-Fußrücken:** Die Bein-Aufhellung in `_mark_legacy_grade` blendet jetzt weich über den Knöchel (z 0,045–0,135 m, oberer Übergang 0,90–0,97 m) statt hart bei z 0,042 m abzuschneiden; die helle Polygonfläche auf dem Fußrücken verschwindet.
- **Ian-Fußrücken:** `leg_region_mask` schließt den Fuß (z < 0,125 m) aus, `lift_leg_skin` glättet die Maskenkante (GaussianBlur 7 px) und blendet die Aufhellung weich; der helle polygonale Fleck auf dem Spann verschwindet, Füße bleiben natürlich.

### 2.3 Export/Assets

- Alle acht kanonischen Build-Master (`Avatare/Master/*.blend`, Mark unter `Avatare/Mark_Phillips/Modell/`) mit neuer Geometrie und neuen v66+Atlanten gespeichert. Alle **32 Avatar-GLBs** (`basis`, `alltag`, `sport`, `nude` je Avatar) neu exportiert; Geometriezahlen: 1.618.651 Vertices (+5 durch Export-Seam-Aufteilung nach der Kleidungs-/Gesäßformung, Dreiecke unverändert 2.708.509), Gesamtgröße 323.190.008 B (+0,37 % für die zusätzliche Haarausstattung; Testbudget in `tests/test_v66_body_hair.py` auf 324.000.000 B fortgeschrieben). Animationen/Packs unverändert.

## 3. Nachweise (echte Renderings und Tests)

- **Renderings:** 800×800 EEVEE, identische Kamera/Licht; alle acht Avatare × vier Looks (`basis`, `nude`, `alltag`, `sport`) mit Seiten-/Rück-/3/4-Ansicht, Gesäß-Nahansicht, Handrücken- und Fußrücken-Nahansicht gesichtet (Rohbilder lokal unter `$TMPDIR/opencode/all_avatars_work/`, nicht versioniert). Ergebnis: runde, natürliche Gesäßkontur ohne Plattenkante bei allen acht, sichtbare feine Gesäßbehaarung in der jeweiligen Haarfarbe (Ian bewusst leichter), deutliche feine Dorsalbehaarung an Hand- und Fußrücken, keine Haare auf Schuhen/Kleidung, keine neuen Falten oder Bund-Artefakte; Mark-/Ian-Fußrücken ohne helle Polygonflächen.
- **Tests:** `VISIBLE_DATA` isoliert, `PYTHONPATH=tests`: `tests.test_v66_body_hair`, `test_v65_basis_finish`, `test_v60_textures`, `test_jannik_live`, `test_private_downloads_import`, `test_perspective_rig`, `test_lip_sync`, `test_tailscale_tls`, `test_wake_v4`, `test_v5_features` → **61/61 OK**; `py_compile` OK. Erwartete Atlas-Hashes (v60/v65) und Gesamtgeometrie-Budget (v66) auf den neuen Stand fortgeschrieben.
- **Offener vorbestehender Test:** `tests.test_avatar_catalog.ActivityCatalogTests.test_catalog_covers_all_animation_packages_without_duplicates` schlägt unabhängig von dieser Änderung fehl (`activities_archive_v62.json` enthält die 40 privaten Clips aus `536ab28` nicht: 603 statt 643). Nicht im Auftrag geändert.

## 4. Deployment Spooky (22.12.2026)

- **Feature-Commit:** `ab872ba` (Branch `opencode/dev`, lokal; kein Git-Remote/`gh`-Login).
- **Rollout:** 32 Avatar-GLBs als tar (308 MiB) plus SHA-256-Manifest nach `C:\Temp\all_avatars_v2_stage_20261222` gestaged, alle 32 Stage-Hashes geprüft, alte 32 GLBs nach `C:\Temp\backup-all-avatars-v2-20261222` gesichert, Dienst `VisibleAI` gestoppt, Dateien nach `C:\Program Files\VisibleAI\assets\avatar3d` kopiert, Dienst gestartet → **Running / Automatic**; **`VERIFY total=32 ok=32 bad=0`**, temporäre Stage-Dateien entfernt, Backup belassen. Keine `data/`, Secrets, Zertifikate oder `app/`-Dateien im Paket.
- **Produktionsprüfung:** `/api/health` `status=ok`, `web_build=mateo-v75`, `platform=Windows`, `tls=true`; Modell-Endpunkt mit Admin-Token für **alle 32 GLBs HTTP 200** und byte-/hashidentisch zum Manifest; ohne Anmeldung `jannik_schumann/nude` und `mark_phillips/basis` **HTTP 401**. Modell-Endpunkt liefert `Cache-Control: private, no-store`, daher kein Build-/SW-Wechsel nötig; Build bleibt `mateo-v75`. Vollständige 32er-Hashliste: `docs/avatars_glute_hair_v2_verify.json`.
- **Push:** nicht ausgeführt/blockiert, da im lokalen Repository kein Remote konfiguriert und `gh` nicht angemeldet ist (`fatal: No configured push destination`). Die Commits liegen lokal auf `opencode/dev`.

## 5. Grenzen

- Keine physische iPhone-/Windows-Bildschirmabnahme; Prüfung über echte lokale Blender-Renderings, GLB-/Hash-/API-Tests und SSH-Serverprüfung.
- Gesäßformen sind anatomisch plausible, symmetrische Nachbildungen auf Basis der vorhandenen Topologie; keine fotogrammetrische Individualrekonstruktion. Rima ani und Falte sind weich modelliert.
- Kleidungsvarianten wurden in Seiten-/Rück-/3/4-Ansicht geprüft, nicht Frame für Frame in allen Animationen; Topologie, Gewichte und Shape Keys blieben unverändert.
- Die vorbestehenden Textur-/Quellenahtstellen einiger Outfits (z. B. Mark-Alltag-Waistband) bleiben unverändert; sie stammen aus den Quelltexturen, nicht aus dieser Bearbeitung.
