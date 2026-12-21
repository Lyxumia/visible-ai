# v70 (Build `mateo-v70`, 21.12.2026): Küche/Essbereich & Arbeitszimmer, Sauna-/Wellnessbereich, strikte Basismodell-Regel

Branch: `opencode/v62-fix` · Basis: `v69` (`4023099`) · Build: `mateo-v70` · Status: implementiert, lokal geprüft; Spooky-Rollout siehe Abschnitt 9 und `docs/v70_production_verify.json`.

## 1. Auftrag und Ergebnis

v70 erweitert das virtuelle Zuhause um zwei importierte Räume (Küche/Essbereich, Arbeitszimmer) und einen neuen Sauna-/Wellnessbereich mit angrenzendem Ruhebereich. Alle 13 neuen Wellness-Aktivitäten verwenden ausschließlich bestehende Animationsclips; der gesamte Sauna-/Wellnessbereich ist für alle 8 Avatare streng auf das jeweilige Basismodell (`basis`) beschränkt. Die bestehende v69-Bibliothek (603 Aktivitäten), Privatmodus, Bad/Dusche, Körperbehaarung, Smartphone-Requisiten, Cache-/Speichergrenzen, UI und Living-Mode-Funktionen bleiben erhalten.

## 2. Import Küche/Essbereich & Arbeitszimmer

- **Quellordner:** lokaler Ordner `Animation_Kueche_Computer` mit 12 Dateien (11 `.package`, 1 unvollständige `.crdownload` ohne Clip). Quellpakete wurden nur lokal gelesen, nicht verändert und nicht ins Repository kopiert; die Originalnamen/Paket-/Ressourcen-IDs bleiben als Nachweis in den Metadaten erhalten.
- **Audit (`docs/v70_import_report.json`):** 1 `.crdownload` ohne Clips, 66 S3CLIP-Ressourcen, 66 kompatibel geparst, **53 brauchbare Clips importiert**, 7 statische/T-Pose-Stubs übersprungen, 6 Duplikate (intern/Bestand) verworfen, 0 inkompatible abgelehnt.
- **Ergebnis:** `web/static/avatar3d/animations_v70.glb` (53 Clips, 4.879.148 Bytes, SHA-256 `6649dda806e68db4e173294fffe49af591ec75fd674a6f2ef29fb2d27a23b5a8`), Manifest `web/static/avatar3d/kitchen_computer_manifest.json`, lokale Spezifikation `Avatare/Animations/kitchen_computer_clips.json`; Werkzeuge `tools/build_v70_import.py` und `tools/build_v70_kitchen.py` (reproduzierbar aus den v69-Baselines unter `Avatare/Animations/`).
- **Katalog:** 53 neue Aktivitäten `k70_*` (37 Küche, 6 Wohnbereich/Bewegung, 5 Schlafzimmer/Bett, 3 Arbeitszimmer, 2 Bad); Kategorien `kueche` (38), `buero` (7), `unterwegs` (6), `bad` (2); Bereiche `kueche` (33), `buero` (7), `sport` (6), `unassigned` (6), `alltag` (1). 47 sind direkt zugeordnet, 6 bleiben ehrlich als „Nicht zugeordnete Animationen“ erhalten (u. a. fehlende Toilette, fehlender Kind-Avatar, unklare Einzelclips) und sind einzeln startbar.
- **Szenen/Requisiten:** Küche/Essbereich mit Insel, Spüle, Kochfeld, Dunstabzug, Kühlschrank, Esstisch/Stühlen, Frühstücksecke (Nook) sowie Arbeitszimmer mit Schreibtisch, Bürostuhl, Monitor, Laptop und Bücherregal; wiederverwendbare Requisiten (Schwamm, Geschirrtuch, Teller, Messer, Kochlöffel, Schüssel, Teekanne, Tasse, Apfel, Laptop) über das bestehende Requisitensystem (`prop_bindings.json`, 84 Bindings). 5 neue echte Paare: `pair_wash_dishes_talk`, `pair_pc_help`, `pair_apple_snack_01/02` sowie das Sauna-Paar `pair_sauna_bank_talk` (Paarkatalog 65).

## 3. Sauna-/Wellnessbereich

- **Neue Szene `sauna` („Sauna & Wellness“):** Eine zusammenhängende Szene mit Holzsaunakabine und angrenzendem Ruhebereich, vollständig prozedural in `web/static/avatar3d.js` aufgebaut (kein neues Modell/Textur-Asset):
  - Kabine ca. 2,14 × 2,04 × 2,22 m mit Holzlamellen, Rahmen, Glasfront bei `z=0.39`, Türgriff;
  - zweistufige Holzbänke (untere Bank `topY=0.38`, obere Bank `topY=0.745`, Fußauflage), Sitzauflagen/Handtücher dynamisch an den gemessenen Gesäßkontakt angepasst;
  - Saunaofen (`x=-0.34, z=-0.26`) mit Steinbesatz, glühendem Heizkern, Schutzgitter und Wärmelicht; Eimer/Kelle statisch am Ofen;
  - dezente Dampf-/Wärme-Atmosphäre (`effect: sauna`) und zusätzlicher Aufguss-Dampfstoß (`effect: aufguss`) am Ofen, indirekte warme Beleuchtung;
  - angrenzender Ruhebereich mit zwei gepolsterten Wellnessliegen (`loungerA` `x=0.64`, `loungerB` `x=1.64`, je 0,86 × 2,12 m, Polster `topY=0.50`), Beistelltisch mit Karaffe/Gläsern/Kerze, gefalteten Handtüchern, Regal und Pflanze.
- **Aktivitäten (13, alle `section: wellness`, `required_outfit: basis`, `outfits: ["basis"]`):**
  - Saunabank sitzend: `w70_sauna_sit_calm` (`seated`, untere Bank), `w70_sauna_sit_relax` (`rascgal_sit_04`, obere Bank), `w70_sauna_bank_talk_a/b` (`a2sit_sitzgespraech_01/02`, untere Bank, Paarrolle);
  - Wasser/Aufguss: `w70_sauna_water_silent/talk` (`k70_tea_sip_silent/talk`, Trinkglas), `w70_sauna_aufguss_silent/talk` (`k70_tea_pour_silent/talk`, Eimer + Kelle, Effekt `aufguss`);
  - Ruhebereich: `w70_rest_stretch` (`stretch`, Handtuch), `w70_lounge_rest` (`a2lie_aufwachen_03`), `w70_lounge_calm` (`a2lie_aufwachen_01`), `w70_lounge_wrap` (`a2lie_aufwachen_05`) – flache Liegeclips auf den Liegen, erhöhte Kamera für gute Lesbarkeit;
  - Abkühlung: `w70_cool_down` (`ds_getready_shower`, Szene `bathroom`, Effekt `run`, bestehende Dusche).
- **Requisiten:** 7 Wellness-Bindings mit den neuen wiederverwendbaren Typen `towel`, `glass`, `sauna_bucket`, `sauna_ladle` (Handtuch, Trinkglas, Saunakübel, Aufgusskelle) über die bestehende Requisiten-Fabrik; 84 Bindings insgesamt, 17 Bad-Anker (inkl. `k70_clean_bathtub`, `k70_clean_toilet`, `w70_cool_down`).
- **Paare/Anatomie:** Einziges echtes komplementäres Saunapaar ist `pair_sauna_bank_talk` (Rollen `w70_sauna_bank_talk_a/b`, `sauna_bench_pair`, beide `required_outfit: basis`). Für die Liegen gibt es bewusst kein künstliches Paar; beide Avatare ruhen parallel mit Einzelclips. Sitzauflagen und Kissen werden aus der gemessenen Kontaktfläche positioniert; Kollisionen, Bodenkontakt und Sitzlücken wurden über alle 8 Avatare × 13 Aktivitäten × 3 Zeitpunkte geprüft (siehe Abschnitt 6).

## 4. Strikte Basismodell-Regel für den gesamten Sauna-/Wellnessbereich

- **Client (`web/static/app.js`, identisch mit `web/app.js`):**
  - `isSaunaArea()` gilt für Szene `sauna` sowie Effekte `sauna`/`aufguss`; `isBaseModelOnlyArea()` umfasst Bad/Dusche und Sauna; `isBaseOnlyScene()` umfasst `bathroom` und `sauna`.
  - `outfitForAvatar()`/`outfitOptionsForAvatar()` liefern im Sauna-/Basisbereich zwingend `basis`; `applyLivingOutfits()` ist während Sauna/Bad vollständig unterdrückt und schreibt keine automatischen Outfits.
  - **Betreten:** Beim Wechsel in die Szene `sauna` werden Hauptavatar und Companion sofort auf `basis` umgestellt; die vorherige Szene wird als `saunaReturnScene` gemerkt. Gespeicherte Outfits (`outfitsByAvatar`, `livingOutfits`) bleiben unverändert.
  - **Normal verlassen:** Rückkehr in die vorherige Szene stellt die zuvor gespeicherten Looks wieder her (z. B. Hauptavatar `sport`, Companion `alltag`).
  - **Inkompatible Outfitauswahl:** Wählt der Nutzer für einen der Avatare einen Look ungleich `basis`, beendet `endSaunaStayForOutfit()` den Saunaaufenthalt geordnet (Aktivität/Paar stoppen, Locks/Pair-Zustand leeren, Rückkehr zur vorherigen Szene) und wendet den gewählten Look an. Die UI erklärt „Wechsel beendet den Saunaaufenthalt“; Basis-Karten tragen das Sauna-Basis-Badge.
  - Dieselbe Logik gilt für manuelle Aktivitäten, Paare und den autonomen Living Mode; `pairOutfitsCompatible()` erlaubt `basis` in Basisszenen ohne Privatmodus und prüft die Paar-Rollen (`outfits: ["basis"]`).
- **Backend (`app/main.py`):** `_sauna_model_context()` erkennt `scene=sauna` oder `context=sauna`; `/api/avatar/3d/model/{avatar}/{outfit}` liefert in diesem Kontext ausschließlich `basis` (auch Admin/Privatmodus erhalten für `alltag`/`sport`/`nude` **403**). `basis` ist in Sauna ohne Privatmodus erlaubt; die bestehenden Studio-/Bad-/Privatmodus-Regeln bleiben unverändert. `gallery_config` liefert `sauna_outfit: "basis"` und `sauna_required_outfit: "basis"`.

## 5. Living Mode

- **Tagesplan:** 14 Blöcke statt 13; neu ist der Nachmittagsblock `wellness` (16:00–17:00, chronotypverschoben; Szene `sauna`, Outfit `basis`, Label „Sauna, Aufguss, Abkühlung & Ruhe“). `lunch` (13–14) und `household` (14–16) liegen in der Küche, `work` im Arbeitszimmer; beide bisherigen `relaxation`-Blöcke (inkl. Abendbad im Bad) bleiben erhalten.
- **Wellness-Pools:** `WELLNESS_SAUNA_POOL` (6 Aktivitäten), `WELLNESS_COOL_POOL` (`w70_cool_down`), `WELLNESS_REST_POOL` (4 Aktivitäten), `PHASE_POOLS["wellness"]` = 11 Aktivitäten; `SHARED_POOLS["wellness"]` = beide Rollen von `pair_sauna_bank_talk`. Alle sind öffentlich und auf `basis` festgelegt.
- **Sequenz:** Der Controller merkt sich `wellness_step` und wechselt deterministisch `sauna → cooling → rest → sauna → …`. Haltezeiten: Sauna 48–84 s, Abkühlung 22–38 s, Ruhe 52–102 s; Companion bleibt in der Sauna/Ruhe im selben Bereich und ebenfalls `basis`; während der Abkühlung wird kein Paar gestartet, der Companion bleibt mit sicherer Einzelaktivität sichtbar im Bad.
- **Browser-Nachweis:** Mit erzwungenem Wellness-Zeitplan über `/api/client/living` und echtem UI-Lauf: Schritt 1 `sauna` (`w70_sauna_water_silent` + Companion `w70_sauna_aufguss_silent`), Schritt 2 `cooling` (`w70_cool_down`, Bad/Dusche), Schritt 3 `rest` (Liegenclips), Schritt 4 `sauna`; beide Avatare stets `basis`, `autoOutfits {}`, gespeicherter Sport-/Alltag-Look erhalten, 0 Fehler.

## 6. Verifikation (lokal, isoliert)

- **Python-Tests:** **366/366 OK** mit isoliertem `VISIBLE_DATA`; neu `tests/test_v70_wellness.py` (15 Tests zu Import-Audit/GLB/Hash, Katalogzahlen, Basis-Regel, Requisiten/Anker, Paar-Szenenankern, Backend-Gate inkl. Admin-403, Client-Verträgen, Living-Sequenz und Plan). Alle bestehenden Tests wurden auf v70-Zählwerte/Versionen aktualisiert, ohne Verträge zu entfernen; Node-Syntaxprüfung (`node --check`) und Webkopien (`app.js`, `index.html`, `styles.css`) sind synchron.
- **Import-Matrix (echte WebGL-Renderings, Edge/Chromium headless 1440×900):** 8 Avatare × 53 `k70_*` × 3 Zeitpunkte = **1.272 Proben**: 0 Fehler, 0 Kollisionen, 0 Bodenfehler, 0 Requisiten-Handabstand-Verletzungen, 0 Page-Errors.
- **Sauna-Matrix:** 8 Avatare × 13 `w70_*` × 3 Zeitpunkte = **312 Proben**: 0 Fehler, 0 Kollisionen, 0 Bodenfehler, 0 Outfit-Abweichungen (alle `basis`), 168/168 Requisitenproben sichtbar, max. Handabstand 0,044 m; Abkühlung: 0 Wandtreffer, `minY` im erwarteten Bereich; Sitzlücken 0 m an Bänken, 0–0,057 m an Liegen (tiefer aufliegende Schulter-/Beinpartien, kein Schweben).
- **Kontaktbögen:** 104 Einzelrenderings (8 Avatare × 13 Aktivitäten) als 8 Kontaktbögen gesichtet: Basismodell, Requisiten, Bänke, Ofen, Glasfront, Liegen und Bad-Dusche sichtbar; keine sichtbaren Clipping-/Schwebe-Auffälligkeiten.
- **Sauna-Paar (`pair_sauna_bank_talk`) per echtem UI-Klick:** beide Rollen `basis`, Drift 0, Startversatz 0, Sitzlücke 0, Kollisionen 0, Page-Errors 0.
- **Outfit-UI/Backend:** siehe Abschnitt 4; zusätzlich Backend-Curl: `basis` mit `context/scene=sauna` 200, `alltag`/`sport`/`nude` mit Sauna-Kontext 403, `basis` Studio ohne Privatmodus 403, `basis` Bad 200.
- **Mobile (WebKit 390×844, DPR 3, iPhone-13-Emulation, `lowQuality=true`):** Szenenkarte Sauna vorhanden, kein horizontales Overflow, Sauna automatisch `basis`, Aktivität `w70_sauna_sit_calm` startet, 0 Page-Errors (nur WebSocket-Close beim Teardown); FPS im Median 60 (Sauna-Leerlauf avg 58,7,min 52; Sitzen/Aufguss/Liegen 60).
- **Akzeptanzsuite (`tests/run_acceptance.py`, frisches `VISIBLE_DATA`):** **28/29 bestanden**, 1 Fehlschlag = bekannter 1011-Keepalive-Timeout im langen WebSocket-Abschluss (Whisper-Wake-Stufe), kein fachlicher Fehler; Nachweis `docs/v70_acceptance.json`.
- **Grenzen:** keine physische iPhone-13-/Windows-/Tailscale-Geräteabnahme; Headless-SwiftShader-Werte; Requisiten am Palmenframe statt Finger-IK; zwei parallele Einzelclips auf den Liegen statt eines erfundenen Paares; 6 unklare Importclips bleiben `unassigned`.

## 7. Performance (Headless Edge 1440×900 / WebKit 390×844, isolierter Server)

Vollständige Rohwerte und Vergleich: `docs/v70_performance.json`.

- **Desktop Edge:** 60 FPS im Median in allen Fällen; neue Szenen: Küche idle 107 Calls/18.710 Dreiecke, Arbeitszimmer idle 86/17.320, Sauna idle 89/65.238, Bad idle 71/64.548; Aktivitäten: `k70_dishes_01` 106/16.788, `k70_laptop_desk` 90/17.282, `w70_sauna_sit_calm` 51/61.110, `w70_sauna_aufguss_silent` 70/62.930, `w70_lounge_rest` 58/61.236, `w70_cool_down` 93/67.916; `phone` 30/13.660, `bad_bath` 90/66.244.
- **Mobil WebKit (`lowQuality=true`):** 60 FPS im Median in allen Fällen; Sauna idle 66/61.726 (avg 58,7), Sauna sitzen 51/60.678, Aufguss 70/62.498, Liegen 58/60.804, Küche 107/18.710, Arbeitszimmer 90/17.282, Handy 30/13.592, Bad 86/64.888.
- **Schlechtester Avatar in der Sauna:** 54–55 Calls, 61.158–157.521 Dreiecke (Johnny 157.521; alle 8 Avatare `basis`).
- **Transfer/Cache:** frischer ungecachter Transfer 120.112.820 B inkl. bestehender Animations-GLBs und neuem `animations_v70.glb` (4.879.148 B); keine neuen Texturen/Modelle für die Sauna; Modell-Cache unverändert Desktop 12 / iPhone-4 GB 4. Vergleich zu v69: v69-Werte (60 FPS, Handy 33 Calls/68.591 Dreiecke, Bad 90/141.719) stammen aus dem dokumentierten Lauf `docs/v69_performance.json` mit anderem Cache-/Szenenzustand; v70 hält 60 FPS und bleibt bei neuen Szenen deutlich unter den früheren Bad-/Handy-Werten, ein direkter 1:1-Transfervergleich ist wegen unterschiedlicher Zusammensetzung nicht zulässig.

## 8. Dokumentation/Nachweise

`docs/v70_import_report.json`, `docs/v70_library_report.json`, `docs/v70_prop_report.json` (generiert), `docs/v70_wellness_report.json`, `docs/v70_visual_verification.json`, `docs/v70_performance.json`, `docs/v70_acceptance.json`; lokale Skripte/Renderings unter `$TMPDIR/v70_*` (nicht versioniert). Alle nicht umgesetzten oder nicht physisch geprüften Punkte sind oben als Grenzen dokumentiert.

## 9. Deployment Spooky (Produktion)

- **Stand:** Branch `opencode/v62-fix`, Feature-Commit `8cadc84` (vorherige Produktion `mateo-v69`); Rollout am 21.12.2026 auf dem Windows-Host Spooky per scp/`C:\Temp`-Stage, SHA-256-Manifest und Remote-Python-Skript; Nachweis `docs/v70_production_verify.json`.
- **Rollout:** 30 Dateien (App `config.py`/`jannik.py`/`living.py`/`main.py`, Web/PWA inkl. `avatar3d.js`, `avatar3d_props.js`, `avatar3d_companion.js`, Kataloge, neuem `kitchen_computer_manifest.json` und neuem `animations_v70.glb` [4.879.148 B], v70-Doku, Generator-/Testdateien) als Tar (7.936.000 B) gestaged; 17 vorhandene Zieldateien nach `C:\Temp\backup-v70-vor-rollout` gesichert, 13 neu angelegt; Dienst `VisibleAI` gestoppt, Tar entpackt, `app\__pycache__` entfernt, Dienst gestartet → **Running**; **`VERIFY total=30 ok=30 bad=0`**. `data/` (Secrets, Geräte, DB, Pairing) war nicht im Paket; temporäre Stage-/Skripte danach entfernt, Backup belassen.
- **Produktionsprüfung:** `/api/health` `status=ok`, `web_build=mateo-v70`, `platform=Windows`, `tls=true`. 15/15 statische URLs (`/`, `/sw.js`, `app.js?v=72`, `jannik.js?v=16`, `avatar3d.js?v=38`, `avatar3d_props.js?v=3`, `avatar3d_companion.js?v=15`, `styles.css?v=49`, Aktivitätskatalog, `prop_bindings.json`, Paar-/Private-/Curated-Manifeste, `kitchen_computer_manifest.json`, `animations_v70.glb`) Status 200 und SHA-256-identisch zu lokal/Deployment. Galerie **547 öffentlich / 122 privat / 18 Kategorien / 9 Bereiche / 9 Szenen**, 13 `w70_*`-Aktivitäten, 53 `k70_*`-Importe, 84 Requisiten-Bindings, 17 Bad-Anker, 26 unassigned, `sauna_outfit=basis`, `sauna_required_outfit=basis`, 12 Effekte inkl. `sauna`/`aufguss`; `/api/client/living` `pair_count=65`, `pair_version=v70`.
- **Erhalt/Basismodell:** 24/24 öffentliche/Basis-Modelle byteidentisch; `animations_private.glb` unverändert (24.563.156 B, SHA-256 identisch, unauth 401/Admin 200); Mark-Nude Admin 200/unauth 401. Sauna-Gate auf Produktion: `basis` mit `scene=sauna` und `context=sauna` 200 (Hash identisch zum Basismodell), `alltag`/`sport`/`nude` mit `scene=sauna` jeweils **403**.
- **Zustand vor/nach:** 13 Geräte, 10 Gespräche, 176 Nachrichten, 0 Erinnerungen, Pairing-Dateien vorhanden, `active_avatar=johnny_schwarz`, Living `mode=living`, `music=false`, Companion `jannik_schumann`; `config.json`-SHA-256 `e40afe16…` und `secrets.json`-SHA-256 `8029fb15…` vor/nach identisch; `data/` unangetastet.
- **Grenzen:** Produktionsprüfung per HTTPS/API/Admin-Token/SHA-256-Manifest und SSH auf dem Server; keine physische iPhone-13-/Windows-Bedienabnahme.
