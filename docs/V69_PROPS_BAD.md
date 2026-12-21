# v69: Wiederverwendbare Requisiten, Smartphone-Aktivitäten, nutzbares Badezimmer und Living-Sitzungen (Build `mateo-v69`)

Stand: 21.12.2026 · Branch `opencode/v62-fix` · Basis `mateo-v68` (Commit `eaee682`) · **kein Push auf `main`**

v69 erweitert den bestehenden v68-Stand um ein eigenständiges, wiederverwendbares 3D-Requisitensystem (Smartphone, Haarbürste), realistische Badezimmer-Geometrie mit animationsspezifischen Ankern, längere Living-Mode-Sitzungen mit Variantenwechsel innerhalb einer Aktivität sowie sichtbare Requisiten-Metadaten in der Bibliothek. Alle 603 Animationen (481 öffentlich, 122 privat), die 20 Clips in „Nicht zugeordnete Animationen“, die 60 Paare, die NUDE-Bindung, die Outfit-Persistenz, die Privatsphären-Schranken und die Identität/Körperbehaarung bleiben erhalten. Keine neuen Modelle, keine Cloud-/Bezahldienste, keine echten Telefonate.

Maschinenlesbare Nachweise: `docs/v69_library_report.json`, `docs/v69_prop_report.json`, `docs/v69_visual_verification.json`, `docs/v69_performance.json`, `docs/v69_acceptance.json`, `docs/v69_production_verify.json`. Lokale Screenshots/Kontaktbögen (gitignored): `docs/media/v69/`.

---

## 1. Wiederverwendbares Requisitensystem

- **Modul:** `web/static/avatar3d_props.js` (48.346 B, keine Fremdassets, keine externen URLs, kein Netzwerk-/Telefonzugriff) + Manifest `web/static/avatar3d/prop_bindings.json` (31.854 B). Geladen nach `avatar3d.js` und vor `avatar3d_companion.js`, damit Hauptavatar und Companion denselben Generator nutzen.
- **Fabrik & Wiederverwendung:** Prozedurale Geometrien/Materialien werden pro Client einmal gebaut (`_getPropShared`: Smartphone-Korpus, Rahmen, Kamera-Insel, Linsen, Seitentasten, Screen-Fläche, Bürstengeometrien/-materialien). Jeder Akteur besitzt genau einen Rig je Requisitentyp; Aktivitätswechsel ändern nur Sichtbarkeit/Transform, kein Neuladen, kein Nachwachsen von GPU-Ressourcen. Die Screens sind wiederverwendbare Canvas-Texturen (kein Bild-Download).
- **Binding-Funktionen:** Position/Rotation/Skalierung aus Knochen-Weltmatrizen, Palmen-/Finger-Frame (`handFrame` aus Hand-, Mittel-/Index-/Kleinfinger-Knochen), Handseite L/R, Griff-Offsets, Screen-Modus, Blickziel, zeitgesteuerte Erscheinen-Skalierung (0,20 s), Hand↔Fläche-Transfer (Drop/Pickup mit Flächen-Snapshot und Übergang), Aktivitäts-Sichtbarkeit (nur bei passender Bindung und sichtbarem Akteur), Multi-Avatar-Nutzung (getrennte Rigs `primary:*`/`companion:*`, gemeinsame Geometrie).
- **Geräteabhängige Qualität:** `_propLow` bei iPhone/iPod/Android oder `deviceMemory ≤ 4`: weniger Segmente, kein Mipmap-Zwang auf Screens, 192×412-Canvas statt 256×550, Screen-Redraw alle 0,26 s statt 0,13 s. Der vorhandene Modell-Cache bleibt unverändert (Desktop 12 / iPhone 4).
- **Debug/Messung:** `getPropMetrics()` (Typ, Aktivität, Modus, Screen, Hand, sichtbar, Transferstatus, Handabstand, Screen-Normalen/`screenFacingCamera`, Position, Rig-Details) und `getBathFitMetrics()` (Wand-/Bodenkontakt, Rima-Kontakt, Anker) über `window.__mateoDebugProps()` / `window.__mateoDebugBathFit()`.

## 2. Smartphone: Bindung, Inhalt und Verhalten

- **Umfang: 42 Smartphone-gebundene öffentliche Clips** (alle 38 `telefon`-Clips, `a2lie_handy_im_bett_01/02`, `bad_bathtub_phone`, `ls_random_01`). `ls_random_01` behält bewusst den Bereich `unassigned`.
- **Modi:** `call` 15 (Hand am Ohr, Screen zum Kopf, Rückseite/Kamera-Insel sichtbar), `look` 21, `text` 3 (Mitte zwischen beiden Händen), `show` 1 (`ls_phone_talk1_12`, Screen zum Companion/Kamera), `hand` 2 (Handy locker in der Hand). Hände aus der realen Skelettanalyse: 38× rechts, 4× links (`a2_anruf_annehmen_01`, `a2_handynutzung_02/03`, `a2_handygespraech_01`).
- **Screens (prozedural, simuliert):** `social` 11 (Feed mit Storys, Karten, Scrollbewegung), `chat` 4 (Chatblasen, Tipp-Indikator), `call` 17 (ausdrücklich „SIMULIERTER ANRUF“, Timer, Wellenform, End-Taste), `reader` 4 (Leseseite mit Fortschritt), `camera` 4 (Sucher, Raster, Auslöser, Foto-Symbol), `video` 2 (Player mit Fortschritt). Kein echter Anruf, keine externe Verbindung.
- **Gaze:** Bei `look`/`text` folgen Augen und Kopf additiv dem Handy (Override in `_applyFace`/`_applyCompanionFace`), bei `call` bleibt der Blick neutral; das Handy bleibt am Ohr außerhalb des Kopfmeshes (Mindestabstand 0,102 m).
- **Transfer:** `a2lie_handy_im_bett_02` legt das Handy bei 76 % des Clips über 0,10 s auf der Bettkante (`surfaces.bed_side`, y = 0,578 m) ab; danach ruht es sichtbar mit leuchtendem Screen auf der Matratze. Beim nächsten Loop erscheint es wieder in der Hand.
- **Haarbürste:** `bad_hair` (`ls_date_brushing_hair`) nutzt die Haarbürste am Waschtisch. Der Effekt wurde von `hair` (Dusche) auf `brush` (Badezimmer, kein Duschoverlay) getrennt; der bisherige Duschbefehl „Haare waschen“ startet weiterhin die Dusche über `set3DShower('hair')`. Die Bürste ist am Handgelenk fixiert und sichtbar (Holzgriff, helle Borsten).
- **Prüfung:** Alle 42 Clips per echtem UI-Klick gestartet und gerendert; über 8 Avatare hinweg war das Smartphone stets sichtbar, der maximale Handabstand lag bei 0,116 m (Text-Modus zwischen zwei Händen), `screenFacingCamera` bei `look`/`text` ≥ 0,84. Zusätzlich wurden zwei Avatare gleichzeitig mit Smartphone getestet (Hauptavatar `ls_phone_talk1_02`, Companion `a2lie_handy_im_bett_01`): beide Rigs gleichzeitig sichtbar.

## 3. Badezimmer & Bad-Anker

- **Szene (`_buildScenes`/`bathroom`):** Mosaikboden (Radius 1,36 m) mit Messingring, geflieste Rückwand (2,86 × 2,18 m) mit Messingprofilen, freistehende ovale **Doppel-Badewanne** (Außen 1,76 × 1,14 m, Innen 1,60 × 1,00 m, nahezu senkrechte Wandung, Randhöhe ca. 0,60 m) mit Unterwasserkissen (Auflage y = 0,110 m), Wasseroberfläche (y = 0,415 m), Schauminseln, Ripples, Blasen, Dampf, Rückenlehnenkissen, Standventil mit Auslauf und Mischbatterie, Ablage-Handtuch/Shampoo, Waschtisch mit Becken/Faucet/Spiegel (gebakene Reflexion) und zwei warmen Wandleuchten, Badhocker, Badematte, Handtuchhalter mit zwei Tüchern, Pflanze. Die bestehende separate Duschkabine (`_buildShower`) wurde an den Duschanker (-0,88 / 0,46) verschoben und zeigt weiterhin Glas, Wanne, Regenkopf, Brause, Wasserpartikel und Dampf nur bei aktivem Duschmodus.
- **Wasser:** Keine echte Simulation; animiert werden Wasserhöhe (±2–4 mm), Transparenz (0,58/0,70 je Modus, mit 0,035 Schimmer), drei elliptische Ripples (Skalierung/Opacity), Blasenaufstieg (8–12 Kugeln) und Dampf-Punkte (46–72). Geräteabhängig weniger Segmente/Partikel.
- **14 Bad-Anker** (Tabelle `prop_bindings.json`): `tub` 3 (`bad_bath`, `bad_bathtub_relax`, `bad_bathtub_phone`; Becken bei x=0,43, z=-0,23, Fokus x=0,16, Wasser 0,415, Rückenlehne), `sink` 8 (`bad_care`, `bad_hair`, `bad_shave`, `bad_shave_talk`, `bad_stubble_check_01/02`, `bad_shaving`, `ls_date_mirror`; x=-0,72, z=0,20–0,22), `shower` 1 (`bad_shower`; x=-0,88, z=0,46), `stool` 1 (`bad_leg_waxing`; x=-0,22, z=0,58, Sitzfläche 0,50 m), `clothes` 1 (`bad_choosing_clothes`; x=0,30, z=0,54). Kamera folgt dem Anker (Fokus-X/Z), bei Wannenclips zusätzlich +0,50 m Kamera-Hub für den Einblick.
- **Spatial-Messung:** Für alle 8 Avatare × 14 Bad-Clips × 3 Zeitpunkte (0,15/0,50/0,85) wurden Körper-Samplepunkte gegen Wannenwand (unterhalb Rand), Boden und Rand geprüft: **0 Wanddurchdringungen, 0 Bodenpenetration, 0 Schweben** (minY = Soll-Boden; Bad 0,0155 m, Wanne 0,110 m, Dusche 0,070 m). Hände/Unterarme dürfen am Rand aufliegen (`rimContact` separat gezählt); die Kernkörper-/Beinpunkte bleiben in der Wanne. Ein ``getBathFitMetrics``-Lauf über Matteo sowie die 8-Avatar-Matrix bestätigt dies. Details: `docs/v69_visual_verification.json`.
- **Privatsphäre/Outfit:** Im Bad bleibt die bestehende Basismodell-Pflicht (`basis`) unverändert; keine neue Ausnahme.

## 4. Bibliothek: Erweiterung ohne Löschen/Verstecken

- **Bestand unverändert:** 603 aktive Clips (481 öffentlich + 122 privat), 6 Bereiche (`alltag`, `sport`, `unterhaltung`, `ruhe`, `unassigned`, `private`), 15 Kategorien, 20 nicht zugeordnete Clips, 0 technisch inkompatible. Kein Clip gelöscht, versteckt, neu erzeugt oder in den Privatbereich verschoben; 122 private Clips behalten `category: nude`, `required_outfit: nude`, `outfits:["nude"]`.
- **Neue Metadaten:** `prop_binding`, `environment_binding`, `activity_tags` an den passenden öffentlichen Einträgen; `jannik.py` validiert sie (Typ, Listen, Dict-Inhalte) und liefert sie über `/api/client`/`gallery_config`. Neuer Effekt `brush → bathroom`.
- **Kartendarstellung:** Aktivitätskarten zeigen zusätzlich kompakte Requisiten-/Umgebungsbadges (📱 Handy-Modus, 🛁 Bad-Slot), die Suche findet Requisiten, Umgebungen und Tags (z. B. „Handy“, „Badewanne“, „Spiegel“). Mobile 390×844 ohne Overflow.
- **Ehrliche Bestandsaufnahme:** Die lokalen Animationsordner/Manifeste enthalten **keine** belegten Koch-/Ess-/Trink-, TV-/Fernbedienungs-, Buch-/Schreibtisch- oder Kopfhörer-Clips. Diese Kategorien wurden nicht künstlich mit Requisiten versehen; Lesen/Tippen wird über den Smartphone-Screen (`reader`/`chat`) abgebildet, Sport bleibt bei der vorhandenen Fitnessszene (Geräte/Matte). Die 14 Ouija-/Fantasie- und 6 Spontanclips bleiben vollständig in „Nicht zugeordnete Animationen“ (davon `ls_random_01` mit Smartphone-Tag, weiterhin `unassigned`).

## 5. Living Mode: längere Sitzungen und natürliche Varianten

- **Tagesplan:** 13 Blöcke unverändert; der Abend-Entspannungsblock (21:00–22:00, Chronotyp-verschoben) ist jetzt dem Badezimmer zugeordnet und heißt „Abendbad & Entspannung“; der 13:00-/17:00-Entspannungsblock bleibt auf dem Sofa. Morgen-Hygiene enthält alle 14 Bad-Clips, Freizeit enthält Handy-/Geh-/Gesprächs-/Tanzclips, Sport die Fitness-/Geräteclips, `wind_down` die Bett-Handyclips.
- **Sitzungsdauern:** `_hold_seconds` liefert für Solo-Aktivitäten ca. 55–118 s (Bad/Requisit/Fitness +8 s, max. 118 s), Paare 52–90 s (vorher 22–42 s), Musik 24–60 s, Schlaf ≥ 60 s. Kurze Clips werden innerhalb einer langen Sitzung wiederholt; kein 20-Sekunden-Wechsel mehr.
- **Varianten:** `variant_payloads()` fasst öffentliche Clips nach Requisiten-/Themen-Session (z. B. `phone_call` 18 Clips, `phone_sit` 6, `phone_lie` 10, `phone_walk` 4, `phone_bed` 2, `bath_bathe` 2, `bath_groom` 5, `bath_shave` 3, `fitness_equipment` 5, `fitness_mat` 11, `sofa_quiet` 65) zusammen; der Client wechselt am Clip-Loop-Ende crossfadend zur nächsten kompatiblen Variante derselben Sitzung (max. 6, Bad max. 4). Kein Wechsel bei Paaren, Musik, manueller Aktion, Turn/Busy oder kurz vor Sitzungsende.
- **Browser-Nachweis:** Telefon-Sitzung (`phone_call`, 6 Varianten) wechselte nach einem Clip-Loop von `ls_phone_talk1_01` zu `ls_phone_talk1_03` (`livingVariantSwitches=1`), Bettszene blieb thematisch; Bad-Sitzung (`bad_bath`/`bad_bathtub_relax`) wechselte zu `ls_date_bathtub_listen` bei unverändertem `sceneEffect=bath` und Anker `tub`; mit Companion im Bad blieb der zweite Avatar sichtbar (`relaxed`, Szene `bathroom`, Abstand 0,93 m) und der Bad-Variantenwechsel funktionierte. Varianten-/Companion-/Sitzungsmetadaten sind in `living_action`, `living_state` und `__mateoDebug()` sichtbar.
- **Optionale Sprachinteraktion:** Es gibt keine echten Anrufe und keine neue Telefonie-API. Der Anruf-Screen ist als simuliert markiert; die normale bestehende Sprachsteuerung (Wake/Chat/TTS) bleibt während Smartphone-/Bad-Aktivitäten unverändert nutzbar.

## 6. Visuelle und technische Prüfung

- **Echte UI-Scans:** 55 eindeutige neu zugeordnete Clips (42 Smartphone inkl. Bad-Telefonat, 14 Bad minus Doppelzählung) wurden über die echte Aktivitätenliste gestartet, Szenen-/Effekt-/Outfit-/Requisitenzustand erhoben und als Einzelbild gesichtet: **55/55 OK, 0 Page-Errors, 0 Clip-/Szenenfehler**; Smartphone in allen 42 Fällen sichtbar, Bad-Outfit `basis`, Handy-/Bad-Varianten. Kontaktbögen: `docs/media/v69/smartphone_clips_sheet_0.jpg`, `bath_and_lying_clips_sheet_1.jpg`.
- **Alle 8 Avatare:** Für jeden Avatar wurden 42 Smartphone-Bindings und 14 Bad-Clips × 3 Phasen über `debugPose`/`getPropMetrics`/`getBathFitMetrics` geprüft: 0 fehlerhafte Props, 0 Wandtreffer, 0 Bodenpenetration; 64 Beispiel-Renderings in `docs/media/v69/all_avatars_sheet.jpg` (8 Avatare × 8 Schlüsselmotive) gesichtet. Avatar-spezifische Proportionsunterschiede werden über Knochen-Weltmatrizen und den gemessenen Handabstand berücksichtigt; Bad-Outfit bleibt für alle `basis`.
- **Mobile WebKit (390×844, iPhone-13-Emulation, kein physisches Gerät):** Build `mateo-v69`, 481/122/15, kein horizontaler Overflow, Aktivitäten-Sheet mit Requisitenbadges, Telefon-/Bad-/Bad-Telefonat-/Haarbürsten-Clip gestartet und gesichtet, `lowQuality=true`, 0 Page-Errors. Screenshots: `docs/media/v69/mobile_*.png`.
- **Bekannter Sofa-Hinweis:** Die bekannten gelegentlichen Sitzfehler auf dem Sofa (Restüberlappungen/Übergangsposen aus v57–v68) wurden in v69 **nicht** umfassend neu bearbeitet und bleiben als offene Aufgabe dokumentiert; v69 ändert weder Sofa-Geometrie noch Sitz-Resolver.

## 7. Performancevergleich v68 → v69

Methode: lokale isolierte Server (v68 = Worktree `eaee682` auf Port 51147, v69 auf Port 51146) mit identischer Datenkopie/Avatar; Edge/Chromium headless 1440×900 (Desktop) und WebKit 390×844 (iPhone-Emulation); 6 Aufwärm- + 22 Messproben je Phase. Werte sind Headless-Emulationswerte, keine Geräteabnahme.

| Kennzahl | v68 | v69 |
|---|---:|---:|
| FPS Desktop (Leerlauf / Handy / Bad) | 60 / 60 / 60 | 60 / 60 / 60 |
| FPS WebKit mobil (Handy / Bad) | 60 / 60 | 60 / 60 |
| Draw Calls Wohnzimmer-Leerlauf | 7 | 7 |
| Draw Calls Handy-Aktivität | 25 | 33 (+8 für Handy-Rig) |
| Dreiecke Handy-Aktivität | 68.585 | 68.591 |
| Draw Calls Bad-Aktivität (Desktop / WebKit mobil) | 92 / 92 | 90 (−2) / 86 (−6) |
| Dreiecke Bad-Aktivität (Desktop / WebKit mobil) | 143.329 / 143.329 | 141.719 (−1,1 %) / 140.363 (−2,1 %) |
| Zusätzliche statische Ladebytes (props.js + prop_bindings.json) | – | 48.647 B (Transfer) |
| Neue Modell-/Textur-Downloads | – | 0 |
| Modell-Cache-Limit Desktop / iPhone | 12 / 4 | 12 / 4 |
| Low-Memory-Emulation (4 GB/iPhone-UA) | – | `lowQuality=true`, Canvas 192×412, 33 Calls, 60 FPS |

Fazit: keine messbare FPS-/Cache-Regression; die Bad-Szene ist durch die kompaktere Geometrie sogar etwas günstiger, das Handy kostet 8 zusätzliche Draw Calls und vernachlässigbare Dreiecke. Details: `docs/v69_performance.json`.

## 8. Tests

- **Python-Unit-Tests:** **351/351 OK** mit frischem isoliertem `VISIBLE_DATA` (340 bestehende + 11 neue in `tests/test_v69_props.py`: Bibliotheksintegrität, Bindings/Screens/Transfer, Bad-Anker/Geometrie, lokale/wiederverwendbare Requisite, JS-Syntax/Katalogvalidierung, UI-Badges/Copy-Sync, Living-Pools/Varianten/Sitzungsdauern, Companion im Bad, Build-Versionen).
- **Node/Syntax:** `node --check` für alle geänderten Webdateien, `tests/test_avatar_cache.js`, `tests/test_v68_cache.js` OK; Webkopien `web/app.js ↔ web/static/app.js`, `web/index.html ↔ web/static/index.html`, `web/styles.css ↔ web/static/styles.css` byteidentisch.
- **Akzeptanzsuite:** `tests/run_acceptance.py` isoliert: **28/29 bestanden**, der einzige Fehlschlag ist der bekannte WebSocket-Keepalive-Timeout (1011) in der lokalen Whisper-Wake-Stufe; kein fachlicher Prüfpunkt schlug fehl (`docs/v69_acceptance.json`).

## 9. Deployment auf Spooky (Produktion)

- **Stand:** Branch `opencode/v62-fix`, Feature-Commit `20d0b05`; vorherige Produktion `mateo-v68`. Rollout am 21.12.2026 auf dem Windows-Host Spooky per scp/`C:\Temp`-Stage, SHA-256-Manifest und Remote-Python-Skript; `docs/v69_production_verify.json`.
- **Rollout:** 28 Dateien (App `config.py`/`jannik.py`/`living.py`, Web/PWA inkl. neuem `avatar3d_props.js` und `prop_bindings.json`, Kataloge, Doku, Generator-/Testdateien) als Tar (2.744.320 B) gestaged; 18 vorhandene Zieldateien nach `C:\Temp\backup-v69-vor-rollout` gesichert; Dienst `VisibleAI` gestoppt, Tar entpackt, `app\__pycache__` entfernt, Dienst gestartet → **Running**; **`VERIFY total=28 ok=28 bad=0`**. `data/` (Secrets, Geräte, DB, Pairing) war nicht im Paket. Temporäre Stage-/Skripte danach entfernt, Backup belassen.
- **Produktionsprüfung (`docs/v69_production_verify.json`):** `/api/health` `status=ok`, `web_build=mateo-v69`, `platform=Windows`, `tls=true`. 13/13 statische URLs (`/`, `/sw.js`, `app.js?v=70`, `jannik.js?v=14`, `avatar3d.js?v=36`, `avatar3d_props.js?v=1`, `avatar3d_companion.js?v=13`, `styles.css?v=47`, Aktivitätskatalog, `prop_bindings.json`, Paar-/Private-/Curated-Manifeste) Status 200 und SHA-256-identisch zu lokal/Deployment. Katalog **481 öffentlich / 122 privat / 15 Kategorien / 6 Bereiche**, 43 Requisiten-Bindings (42 Smartphone + 1 Haarbürste), 14 Bad-Anker, 20 unassigned, 9 Effekte inkl. `brush`. `/api/client/living` `pair_version=v69`. 24/24 öffentliche/Basis-Modelle byteidentisch; `animations_private.glb` unverändert (24.563.156 B, SHA identisch, unauth 401/Admin 200); Mark-Nude Admin 200/unauth 401.
- **Zustand vor/nach:** 13 Geräte (Hash `a51d8b629cd952d4`), 10 Gespräche, 176 Nachrichten, 0 Erinnerungen, `active_avatar=johnny_schwarz`, Living `mode=manual`, `music=false`, Companion `jannik_schumann`, Pairing-Dateien vorhanden, `secrets.json` unverändert, `config.json`-SHA-256 `08eb6321…` vor/nach identisch; `data/` wurde nicht verändert.
- **Grenzen:** Produktionsprüfung per HTTPS/API/Admin/SHA-Manifest und SSH auf dem Server, keine physische iPhone-/Windows-Bedienabnahme.

## 10. Ehrliche Grenzen und offene Punkte

- Keine physische iPhone-13-/Windows-Interaktions-/Audioabnahme; alle Browser-/Sichtprüfungen fanden auf dem lokalen Mac mit Headless-Edge/Chromium bzw. WebKit-Emulation statt.
- Die Handy-Griffe sind geometrisch am Handgelenk/Palm-Frame ausgerichtet; keine vollständige Finger-IK um das Gehäuse. Die Screens sind erkennbar simulierte UI-Inhalte, keine echten Apps/Anrufe.
- Die Badewanne ist eine großzügige ovale Doppelwanne (1,76 × 1,14 m), damit alle acht unterschiedlich proportionierten Avatare ohne Wandkontakt hineinpassen; kein fotorealistisches Asset, sondern prozedurale, performante Geometrie.
- Der Bad-Companion nutzt im Living Mode bewusst einen sicheren Standplatz mit allgemeinen Steh-/Atemclips statt Badewannen-/Duschclips, damit sich beide Avatare nicht im Becken oder in der Dusche überlagern.
- Buchlesen, Essen/Trinken, TV/Fernbedienung, Schreibtisch/Laptop und Kopfhörer-Musik sind im lokalen Bestand nicht als passende Clips belegt und wurden daher nicht künstlich zugeordnet. Die 20 nicht zugeordneten Clips bleiben unverändert erhalten.
- Bekannte gelegentliche Sofa-Sitzfehler bleiben als offene Aufgabe bestehen (kein Sofa-Rework in v69).
- Kein neuer realer 15-Minuten-Wall-Clock-Living-Lauf; die langen Sitzungen/Varianten wurden im Browser über mehrere Clip-Loops und in der Controller-Simulation geprüft (nicht jede der 122 privaten NUDE-Animationen einzeln gesichtet; Private-Bibliothek bleibt unverändert gegated).
