# Jannik-Korrektur: natürliches Gesäß, Gesäßbehaarung, Hand- und Fußrücken (22.12.2026)

Branch `opencode/dev` · Basis `f3f96e4` (`mateo-v75`) · Feature-Commit `e8086e4` · Build bleibt `mateo-v75`

## 1. Befunde

- **Gesäßgeometrie:** Der v1-Fix (`avatar_jannik_glute.py`) hatte die Gesäßfläche in der Seitenansicht als flache, senkrechte Platte mit abrupter unterer Kante und flachem oberen Übergang hinterlassen. Messung an der Nude-Geometrie (Rückenkontur in 2-cm-Schritten): Sprung von y 0,076 m bei z 0,88 m über 0,101 m bei z 0,92 m auf 0,125 m bei z 1,02 m (max. zweite Differenz 0,0196 m). Besonders in der Nahansicht wirkte die Kontur wie eine „Schublade“ statt zweier runder Gesäßhälften.
- **Hauttonung:** `warm_skin` verwendete die strenge Kleidungsabwehr-Maske; helle, weniger gesättigte Hauthighlights auf dem Gesäß fielen dadurch aus der Tonung und erschienen als zwei helle ovale Flecken (in den v66-Atlanten sichtbar).
- **Dorsalhaar Hand/Fuß:** Das v66-Handfeld prüfte die falsche Normalkomponente (`nz` statt `ny`). In der A-Pose zeigt der Handrücken nach +Y, daher erhielt nur ein schmaler Randstreifen Striche; der Handrücken selbst blieb fast haarfrei. Fußrücken und Handrücken waren zudem zu dicht an der Untergrenze dimensioniert.
- **Gesäßbehaarung:** Es existierte kein Rücken-/Gesäßfeld; die Beinhaare endeten oberhalb des Gesäßes, die Gesäßhälften waren komplett glatt.

## 2. Änderungen

### 2.1 Gesäßgeometrie (`Avatare/Skripte/avatar_jannik_glute.py`, `jannik_butt_fix = v2`)

- Neues reproduzierbares v2-Verfahren mit geglätteter, symmetrischer Rückenkontur aus dem Basismesh und anatomischem Zielprofil am Wangenzentrum (`x = 0,07 m`):
  - weiche Infraglutealfalte bei z ≈ 0,84 m,
  - konvexe untere Gesäßhälfte bis zum Maximum bei z ≈ 0,98 m (y ≈ 0,132 m),
  - konkaver Übergang in den Lendenbereich bis z ≈ 1,10 m,
  - natürliche, ca. 1,4 cm tiefe und nach oben schmaler werdende Rima ani (`CLEFT_DEPTH`), ohne die untere Beinlücke zu verändern.
- Angewendet auf **alle vier Varianten** (Basis, Nude, Alltag, Sport). Hautvarianten snappen nur die äußere Rückenfläche weich auf das Ziel; die dünnbesetzten Kleidungsvarianten (Shirt/Saum + Shorts/Waistband, Briefs) werden mit einem positionsgleichen Feld verschoben, damit Hemdsaum und Bund nicht auseinanderlaufen oder durchscheinen.
- Shape Keys (`Basis`, `Beckenauflage`, `ArmFlex_L/R`) werden mit demselben Delta fortgeschrieben; Vertexzahlen, Topologie, UVs und Gewichte bleiben unverändert. Idempotent über `jannik_butt_fix=v2`; Reproduktion auf einer Master-Kopie erzeugte identische Koordinaten für alle vier Varianten (max. Differenz 0,0 m), zweiter Lauf meldet `JANNIK_GLUTE_SKIP already v2`.

### 2.2 Behaarung (`Avatare/Skripte/avatar_hair_v66.py`, `avatar_matthias_skin.py`)

- **Handrücken:** Feld auf die tatsächliche A-Pose-Oberfläche umgestellt (`ny > 0,10`, Rückenfläche +Y, Handrücken-/Fingerbereich x 0,545–0,742 m, z 0,94–1,155 m, y-Fallback), Dichte Jannik 40.000/m², Länge 3,4–8,4 mm. Handrücken und proximale Fingerflächen erhalten feine braune Härchen in Janniks Haarfarbe (70, 50, 33).
- **Fußrücken:** Feld auf beide Fußrücken (x 0,04–0,175 m, Spann oben, Aussparung Zehenspitzen/Ankle-Übergang) erweitert, Dichte 56.000/m², Länge 3,2–8,0 mm; keine Striche auf Sohlen, Zehenspitzen oder Schuhen.
- **Gesäß:** Neues Jannik-Feld `_glute_field` für die hintere Beckenfläche (Filet/oberer Spalt/Übergang zur Falte) mit Dichte 68.000/m², Länge 4,6–11,5 mm, Haarfluss abwärts/leicht auswärts, im Spalt natürlich ausgedünnt; gleiche Farbe und Tonwertstufen wie die übrige Körperbehaarung. `alltag` bleibt an den Shorts texelgenau maskiert (0 neue Haare auf Kleidung).
- **Hauttonung:** `warm_skin(..., relaxed_highlights=True)` für Jannik Basis/Nude/Sport ergänzt helle warme Hauthighlights (nicht für Alltag, dort würden beige Shorts getroffen); die ovalen Flecken auf dem Gesäß verschwinden, die Hauttonung bleibt außen um Kleidung/Genitalbereich unverändert maskiert.
- Die Kontrollmasken/Skin-Ref-Gates bleiben aktiv; keine neuen 3D-Röhren, keine zusätzlichen Mesh- oder Materialobjekte.

### 2.3 Export/Assets

- `Avatare/Master/jannik_schumann.blend` (Build-Master) mit v2-Geometrie und neu gebauten v66+Atlanten gespeichert; 4 GLBs (`basis`, `alltag`, `sport`, `nude`) über `export_avatar3d_glb.py --avatar jannik_schumann --slot all --master-dir Avatare/Master` exportiert. Alle anderen Avatare und alle Animationen blieben unverändert.

## 3. Nachweise (echte Renderings und Messungen)

- **Renderings:** 800×800 EEVEE, identische Kamera/Licht für Vorher/Nachher; geprüft wurden Seitenansicht rechts/links, Rückansicht, 3/4-Rückansicht, Gesäß-Nahansichten, Handrücken, Fußrücken und Handrücken in Alltag für Nude, Sport, Basis und Alltag. Vorher: flache Gesäßplatte mit abrupter unterer Kante, helle ovale Hautflecken, glatte Handrücken/Fußrücken. Nachher: runde, seitlich humana Kontur mit weicher Falte und oberem Übergang, keine ovalen Flecken, feine Gesäßbehaarung in Haarfarbe, deutlich sichtbarer feiner Haarflaum auf Hand- und Fußrücken; Shorts-Silhouette und Bund sauber. Rohbilder lokal unter `$TMPDIR/opencode/jannik_glute_work/final2_*` bzw. `render_baseline*` (nicht versioniert, kein Bestandteil des Deployments).
- **Kontur Nude:** maximale zweite Differenz der Rückenkontur (2-cm-Raster) von 0,0196 m auf 0,0100 m reduziert; Rückenkontur nachher stetig: z 0,84 → 0,093 m, z 0,88 → 0,108 m, z 0,92 → 0,123 m, z 0,96 → 0,134 m, z 1,00 → 0,135 m, z 1,04 → 0,128 m.
- **Haarstriche (Build-Report):** Nude Gesäß 5.183, Handrücken 1.110, Fußrücken 1.755; Basis 5.060 / 1.084 / 1.779; Sport 3.870 / 1.104 / 1.408; Alltag Handrücken 1.092, Fußrücken 37 (Schuhe), Gesäß 0 (Shorts). Grobe Dunkelstrich-Messung in den Atlas-ROIs: Handrücken +9–13 %, Fußrücken +12–14 %, Gesäß +13–30 % (Basis/Nude/Sport) gegenüber v66; Alltag-Gesäß unverändert.
- **Tests:** `VISIBLE_DATA` isoliert; `.venv/bin/python -m unittest tests.test_v66_body_hair tests.test_v65_basis_finish tests.test_v60_textures tests.test_jannik_live tests.test_private_downloads_import tests.test_perspective_rig tests.test_lip_sync tests.test_tailscale_tls tests.test_wake_v4 tests.test_v5_features` mit `PYTHONPATH=tests`: **61/61 OK**; `py_compile` der drei geänderten Skripte OK. Die erwarteten Jannik-Atlas-Hashes in `tests/test_v60_textures.py`/`tests/test_v65_basis_finish.py` wurden auf den neuen, reproduzierbaren Stand fortgeschrieben.
- **Offener vorbestehender Test:** `tests.test_avatar_catalog.ActivityCatalogTests.test_catalog_covers_all_animation_packages_without_duplicates` schlägt unabhängig von dieser Änderung fehl, weil `web/static/avatar3d/activities_archive_v62.json` die 40 neuen privaten Clips aus `536ab28` nicht enthält (Archiv 603 statt 643 Clips). Nicht im Auftrag geändert; in `docs/TESTBERICHT.md` offen dokumentiert.

## 4. Deployment Spooky (22.12.2026)

- **Feature-Commit:** `e8086e4` (Branch `opencode/dev`, lokal; kein Git-Remote/`gh`-Login, daher kein Push möglich).
- **Rollout:** 4 Jannik-GLBs per SHA-256-Manifest nach `C:\Temp\jannik_v2_stage_20261222` gestaged, vorher nach `C:\Temp\backup-jannik-v2-20261222` gesichert, Dienst `VisibleAI` gestoppt, Dateien nach `C:\Program Files\VisibleAI\assets\avatar3d` kopiert, Dienst gestartet → **Running / Automatic**; temporäre Stage-Dateien entfernt, Backup belassen. Keine `data/`, Secrets, Zertifikate oder `app/`-Dateien im Paket.
- **Dateihashes (Produktion = Manifest):**
  - `jannik_schumann_basis.glb` — 10.842.040 B, SHA-256 `7becb693c83c1129f4c6b37e9a4716dd810c3af74ac46171f79301a02832ff72`
  - `jannik_schumann_alltag.glb` — 9.719.192 B, SHA-256 `341947658984eb8003d11247562f650028ac816d3f73b3c6eaae7beecb071a67`
  - `jannik_schumann_sport.glb` — 9.388.048 B, SHA-256 `6ac381dc6f1b035f4c9a473c38d8c7dc48c4486c92c517f01d3976ec4948a3eb`
  - `jannik_schumann_nude.glb` — 10.845.396 B, SHA-256 `265e64b43c319b975e17a00476168a16f4545ed084173e3f64a97bb9b27e4ec8`
- **Produktionsprüfung:** `/api/health` `status=ok`, `web_build=mateo-v75`, `platform=Windows`, `tls=true`; Modell-Endpunkt mit Admin-Token für alle vier Looks **HTTP 200** und byte-/hashidentisch zum Manifest; ohne Anmeldung für Nude und Basis **HTTP 401** (Privatmodus-Schranke intakt). `data/` unangetastet.
- **Cache:** Modell-Endpunkt liefert `Cache-Control: private, no-store`, daher kein Service-Worker-/Build-Wechsel nötig; Build bleibt `mateo-v75`.

## 5. Grenzen

- Kein physisches iPhone-/Windows-Bildschirmtest; die Prüfung erfolgte mit echten lokalen Blender-Renderings, GLB-/Hash-/API-Tests und SSH-Serverprüfung.
- Die Gesäßform ist eine anatomisch plausible, symmetrische Nachbildung auf Basis der vorhandenen Topologie; keine individuelle fotogrammetrische Rekonstruktion. Rima ani und Infraglutealfalte sind bewusst weich modelliert.
- Die Kleidungsvarianten wurden an Shirt-/Shorts-Silhouette und Bund geprüft, nicht Frame für Frame in allen Animationen; Geometrie, Gewichte, Topologie und Shape Keys blieben unverändert.
