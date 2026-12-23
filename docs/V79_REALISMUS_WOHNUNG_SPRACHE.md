# v79 – Realismus, ruhige Kamera, belebte Wohnung, Situationssprache und Sprachstabilität (23.12.2026)

Branch `opencode/dev` · Build `mateo-v79` · auf Spooky deployt · Datum 23.12.2026

## 1. Dusche: Wasser exakt aus dem Duschkopf

- **Ursache:** Die Wasser-Punkte wurden in einem Zylinder um die Gruppenmitte mit Starthöhe ~1,54 m (unter dem Duschkopf bei 1,97 m) und ohne Bezug zur Kopfgeometrie zurückgesetzt; die Sprühkegel-Meshes lagen ebenfalls versetzt und waren nicht an die Kopfposition/-richtung gebunden.
- **Korrektur (`web/static/avatar3d.js`):**
  - `showerHead` wird als tatsächliches Mesh gespeichert; `_showerEmitterLocal()` berechnet Austrittszentrum `(0,-0.022,0)`, Richtung `-Y` und Aperturradius aus `group.matrixWorld⁻¹ × head.matrixWorld` (Weltmatrix des Duschkopfes). Der Kopf zeigt mit `rotation.x = -0.16` in den Duschinnenraum (+Z), nicht zur Wand.
  - `_resetShowerDrop()` spawnt jeden Tropfen ausschließlich innerhalb der elliptischen Kopföffnung; Geschwindigkeit = Strahlrichtung × Geschwindigkeit plus kleiner Konus nach außen (feiner Sprühnebel + schnelle Streifen). Kein Tropfen entsteht in der Luft oder im Avatar.
  - `_fitShowerBeam()` richtet die äußeren/ inneren Sprühkegel-Meshes mit `CylinderGeometry(...,1,...)`-Skalierung exakt vom Austrittszentrum bis zur Ablage (`floorY = 0.072`) aus; der Lichtpunkt sitzt am Duschkopf.
  - `startShower()` seedet alle Partikel am Kopf und positioniert die Kegel; `_showerStep()` bewegt sie mit geclamptem `dt`, resettet am Boden/Tassenrand (`<= 0.072`, radial `> 0.56 m`), aktualisiert Dampf/Beleuchtung; `stopShower()` blendet die gesamte Gruppe aus und stoppt Sound – Wasser ist mit Aktivitätsbeginn/-ende synchron.
- **Browser-Nachweis (lokaler isolierter Server, Headless Edge, echtes WebGL):** Austrittszentrum Welt `[7.82, 1.968, 3.394]` identisch mit Kopf-Unterkante; Strahlrichtung `[0, -0.987, 0.159]`; Aperturradius `0.097 m`; 1.940 Partikel, maximale Senkrecht-Abweichung `0.122 m`; maximale Radialdistanz `0.326 m` (< Tasse `0.60 m`); Sprühkegel-Oberkante exakt am Kopf (`gap = 0.000 m`), Unterkante `y = 0.072 m`; `stopShower()` → `showerOn=false`, `showerGroup.visible=false`. Screenshot `v79_shower.png` lokal gesichtet: Strahl sichtbar aus dem Kopf über dem Avatar, keine Wasserquelle neben dem Kopf; Tropfengröße danach auf feine 2,8/4,4-cm-Punkte reduziert.

## 2. Ruhige Kamera und Objektflackern

- **Ursache:** `_aptDesiredCamera()` wurde pro Frame aus animierten Skelett-Bounds neu berechnet; jede kleine Atembewegung erzeugte neue Kameraziele/FOV und über die schnelle Glättung sichtbares Mikro-Wackeln. Okklusions-Meshes wurden bei jedem Kamerablocker-Wechsel sofort aus- und wieder eingeblendet (Flicker).
- **Korrektur (`web/static/avatar3d_apartment.js`):**
  - **Deadband-Cache:** stationäre Wünsche werden nur übernommen, wenn Position > `0.045 m`, Ziel > `0.038 m` oder FOV > `0.45°` abweichen; sonst bleibt der zuletzt geprüfte Wunsch aktiv. Raum-/Modus-/Clip-Wechsel (`viewKey`) und Gehen umgehen den Cache sofort.
  - **Getrennte zeitbasierte Glättung:** Position und Ziel haben getrennte Raten (stationär 2,6/3,4 · Gehen 10/13), FOV 5/11, jeweils exponentielle Zeitinterpolation mit Move-Limits; Mikrodistanzen < 4 mm/3 mm werden nicht mehr angewendet.
  - **Sichere Übergänge:** Große Ansichtswechsel innerhalb desselben Raums werden weich geglitten, wenn die Verbindungslinie an vier Stützpunkten kamerafrei ist; bei Wand-/Türübergängen bleibt der sofortige Wechsel auf eine geprüfte Position (kein Wandclipping).
  - **Occlusion-Hysterese:** `_aptConcealBlockers(blockers, 650, now)` blendet neue Blocker sofort aus, hält nicht mehr benötigte Blocker 650 ms verdeckt (Zeitstempel `__aptCamHiddenAt`) und stellt sie erst danach wieder her; identische Blockersets werden nie erneut umgeschaltet.
  - **Persistente Mitbewohner:** `_aptVisibleRooms()` hält den tatsächlichen Raum des Companions immer sichtbar (auch bei `follow_primary`/`auto`), `_aptVisibility()` zeigt den Companion in seinem realen Raum unabhängig von der Kamera; Laufzustände des Companions bleiben unabhängig sichtbar.
- **Nachweis:** Headless-Edge-Lauf im Wohnzimmer: 121 Frames über 2 s, Kameraabweichung **0,000 m** (Deadband-Cache aktiv, Modus `auto`); 0 Page-Errors. Bestehende Kollisions-/Okklusions- und Raumwechsel-Tests (`test_v72_quality`, `test_v74_korrektur`, `test_v75_korrektur`, `test_v77_lighting_hair`) bleiben grün; Wand-/Türübergänge schneiden weiterhin bewusst auf die verifizierte Position statt durch Geometrie zu gleiten.

## 3. Zentraler Weltzustand und wahrheitsgemäße Antworten

- **Neu `app/world_state.py`:** bildet aus `apartment.public_state()` (persistenter `apartment_state.json`), `LivingController.snapshot()` und dem öffentlichen Aktivitätskatalog einen verbindlichen Zustand: alle vorhandenen Räume (nur reale 7 Räume + Flur), tatsächlich aktive Bewohner (Primary/Companion) mit Raum, Aktivität, Kategorie, Status, zuletzt Ausgeführtem, Anwesenheit, nächster geplanter Phase; nicht aktive Personen werden separat geführt.
- **Prompt-Injektion (`app/orchestrator.py`, `_build_messages`):** jeder Antwort wird im Systemkontext der kompakte Block `VERBINDLICHER WELTZUSTAND` mit Zeit, eigenem Avatar/Raum/Tätigkeit, Mitbewohnern, allen realen Räumen, Verbot nicht vorhandener Orte (Balkon, Garten, Terrasse, Keller …) und der Pflicht zur Trennung von vergangen/aktuell/geplant mitgegeben. Die volatile kompakte User-Nachricht bleibt im bisherigen Format (bestehende Prompt-/Cache-Verträge bleiben grün).
- **Situative Fragen (`_situational_answer`):** explizite Fragen wie „Was machst du gerade?“, „Wo bist du?“, „Was macht Johnny?“ werden mit dem Weltzustand beantwortet, validiert (`validate_answer`: keine erfundenen Orte, keine falsche Aktivität, keine erfundene Anwesenheit) und bei Widerspruch **einmal kontrolliert neu generiert**; bleibt die Antwort falsch oder scheitert das LLM, greift `factual_answer()` mit deterministischer, wahrheitsgemäßer Formulierung aus dem Zustand (z. B. „Ich bin gerade unter der Dusche. Danach ziehe ich mich an.“).
- **Tests (`tests/test_v79_world_shower.py`):** Weltzustand mit Jannik (Bad/Duschen), Johnny (Küche/Kochen); `Balkon`-Antwort wird abgelehnt, korrekte Duschantwort akzeptiert, negierte Balkon-Erwähnung erlaubt; nicht anwesender Johnny wird nicht erfunden; LLM-Wiederholung/Retry und Fallback geprüft (7/7 OK).

## 4. Sprachausgabe

- **Bestehende Kette:** Satz-Chunking (`split_for_speech`), Header-freie native Piper-Puffer, Streaming-TTS, WebAudio-Jitter-Puffer mit Rebuffer-Kissen, ratebewusster Pacing und Wake-Barge-In bleiben unverändert erhalten.
- **Ergänzungen (`web/app.js`, Root/Static synchron):**
  - Duplikat-Schutz pro Turn/Index/Part (`seenChunks`) verhindert doppelte Wiedergabestarts durch WebSocket-Replay/Reconnect.
  - Explizite **Underrun-/Rebuffer-Erkennung**: jeder echte Pufferauslauf erhöht `T.underruns`/`T.rebuffers`, setzt Fade-in und startet kontrolliert mit Rebuffer-Kissen neu.
  - Diagnose `window.__mateoSpeechDiag()` (Turn, empfangen/erwartet, geplant, Queue-Dauer, Underruns, Rebuffers, Streaming, AudioContext-Zustand/-Zeit, Start-/Cursor-Zeit), zusätzlich in `motionDiagnostics()` unter `speech`.
- **Nachweis:** Headless-Edge: `window.__mateoSpeechDiag` vorhanden, liefert strukturierte Werte (`audioState=running`, `underruns=0` im Leerlauf); Duplikat-Guard und Zähler per Quell-/Funktionstest; kein physischer Audio-Dauermitschnitt über 60 min.

## 5. Aktivitätsplanung, 60-Minuten-Läufe und Möbelkontakte

- **Planer (Bestand v74/v75):** persistenter Verlauf pro Avatar (`living_history.json`), Familien-Cooldowns, Tagesketten (Kochen→Essen→Aufräumen, Training→Dusche→Pflege, Arbeit→Pause), kein identischer Clip unmittelbar, Varianten gleicher Sitzgruppe als eine Familie; Paare/​Gespräche nur bei echtem Companion.
- **60-Minuten-Läufe (beschleunigte virtuelle Zeit, echte `LivingController.tick`-Logik, isolierter Zustand, 1-s-Ticks):**
  - **08:00–09:00, Jannik + Johnny:** 44 Primäraktionen, 24 unterschiedliche Aktivitäten, **0 unmittelbare identische Wiederholungen**, 1 aufeinanderfolgende gleiche Familie, 1 gemeinsames Paarereignis (nur bei anwesendem Companion im selben Raum), Szenen Bad (11) und Küche (33); Endzustand Primary Küche/Apfelpause, Companion Bad/Wanne reinigen.
  - **18:00–19:00, Jannik + Johnny:** 45 Primäraktionen, 17 unterschiedliche Aktivitäten, **0 unmittelbare Wiederholungen**, **0 gleiche Familien direkt hintereinander**, 1 gemeinsames Paarereignis, Szenen Küche (45); Endzustand Primary Küche/Arbeitsplatte, Companion Wohnzimmer/Gespräch.
  - Nachweis `docs/v79_living_60min.json`; reproduzierbar mit `tools/verify_v79_living.py --start-hour 8 --minutes 60`.
- **Möbelkontakte (Bestand v72–v75, erhalten):** Sitz-/Liege-Grounding nutzt Kontakt-Sets (Gesäß/Oberschenkel/Rücken/Beine) mit Kleidungs-/Faltkorrekturen, `seatTop`-Ankern für Küche/Arbeitszimmer/Sauna und Bad-Anker für Wanne/Dusche/Hocker/WC; Basis-/Nude-Modelle nutzen dieselbe Bone-Transform-Logik (`avatar3d.js` `_groundFurniturePose`, `_groundPose`). Bestehende Kontakt-Scans/Tests bleiben grün; keine neue Geometrieänderung in diesem Lauf, kein neuer vollständiger 669-Aktivitäten-Kontaktbogen.
- **Grenzen:** Die 60-Minuten-Läufe sind beschleunigte virtuelle Zeit (3600 Ticks in Sekunden), kein 60-minütiger Echtzeit-Wanduhr-Browserlauf; zwei aktive Bewohner (Primary + Companion) sind das bestehende Weltmodell, beliebig viele gleichzeitig gerenderte Bewohner wurden nicht neu eingeführt. Ein physischer iPhone-13-/Safari-Lauf steht weiter aus; alle Browserprüfungen sind Headless-Edge-Emulation auf dem Mac.

## 6. Build, Tests und Deployment Spooky (23.12.2026)

- **Build/Cache:** `mateo-v79`; `app.js?v=82`, `avatar3d.js?v=48`, `avatar3d_apartment.js?v=10`; `web/app.js` = `web/static/app.js`, `web/index.html` = `web/static/index.html`; `node --check`/`py_compile` OK.
- **Tests:** neue `tests/test_v79_world_shower.py` 7/7 OK; gezielte Suiten grün; gesamte Python-Suite **460 Tests / 455 OK**, 5 vorbestehende Fehlschläge (`test_avatar_catalog` 603-vs.-643-Archivdeckung; 4× `test_voice_pipeline_tuning` Prompt-Header) – nicht durch diese Änderungen verursacht.
- **Rollout:** 10 Laufzeitdateien (`app/config.py`, `app/orchestrator.py`, neu `app/world_state.py`; `web/app.js`, `web/index.html`, `web/sw.js`, `web/static/app.js`, `web/static/avatar3d.js`, `web/static/avatar3d_apartment.js`, `web/static/index.html`) per SHA-256-Manifest (1.784.587 B) nach `C:\Temp` gestaged/geprüft, Backup `C:\Temp\backup-v79-living-20261223`, Dienst `VisibleAI` gestoppt/kopiert/gestartet → **Running**; `/api/health` **200** mit `web_build=mateo-v79`, `platform=Windows`, `pairing_required=false`, `local_network_only=true`; `/` liefert `app.js?v=82`, `avatar3d.js?v=48`, `avatar3d_apartment.js?v=10`; gelieferte Skripte enthalten `_showerEmitterLocal`/`_fitShowerBeam` bzw. `_aptWantCache`/`sustainMs`; Temp-Staging/Tar/Manifest/Skript entfernt, Backup belassen, `data/` unangetastet.
