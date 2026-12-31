# Cylinder Edition v83 – Abschlussbericht (Build `mateo-v83`, 31.12.2026)

Branch: `opencode/cylinder-edition` · Commit: `1402226` · Basis: v82 (`v82-archive`, Commit `d79611b`) · Archiv/Bundle: `../Visible AI Archive/v82-cylinder-edition-backup/`, Spooky-Backup `C:\Temp\backup-v82-cylinder-edition-20261231` und `C:\Temp\backup-v82-before-v83`.

Alle Nachweise entstanden mit echten, lokal erzeugten Audio-/Video-Dateien, echtem Browser-Rendering (Headless Edge/WebGL) und der realen Spooky-Produktion. **Ehrliche Grenze:** physisches Zylinderdisplay und iPhone 13 wurden nicht physisch geprüft; die auditive Endabnahme der Stimmen durch den Eigentümer steht aus (objektive Messwerte + ASR-Transkripte + echte WAVs liegen vor).

## 1. Lippensynchronisation und Kiefer (Viseme-Controller)

- **Rig-Analyse aller 8 Avatare** (`tools/analyze_avatar_face_rig.py`, `docs/cylinder_v83/face_rig_analysis.json`): keine Lip-Morph-Targets (nur `ArmFlex_L/R`), aber vollständig gewichtetes Gesichts-Skelett mit 44 (Matthias 41) Gesichtsknochen: `b__Jaw__`, `b__CAS_UpperMouthArea__`, `b__CAS_LowerMouthArea__`, `b__CAS_Chin__`, `b__UpLip__/b__LoLip__`, `b__L/R_UpLip__`, `b__L/R_LoLip__`, `b__L/R_Mouth__`, Wangen, Lider, Brauen.
- **Neuer Viseme-Controller** in `web/static/cylinder/cylinder_engine.js`: 14 Viseme (A, E, I, O, U, M, F, L, S, SCH, W, K, N, D) als normalisierte Artikulationsdimensionen (Kiefer, Unter-/Obermundbereich, Ober-/Unterlippe, Breite, Rundung, Lippenschluss). Die Lippen tragen die Mundöffnung, der Kiefer bleibt anatomisch begrenzt (max. ~7,2°, `jawAngleDeg` in den Metriken).
- **Bilabialer Verschluss M/B/P:** `M` schließt die Lippen (`close=1`, Kiefer 0, Lippen zusammen), Lippenöffnung wird dabei auf ~4 % reduziert.
- **Vokalformen & Co-Artikulation:** A/E/I/O/U mit unterschiedlicher Öffnung/Breite/Rundung; Übergänge 40 ms zum nächsten Viseme, 28 ms Träger-Einfluss des vorherigen Visemes; zeitliche Glättung (Angriff 28 ms, Ablösen 68 ms, Verschluss 18 ms). Pausen/geringe Amplitude schließen den Mund entspannt.
- **Audio-Timeline:** Speisung ausschließlich aus der tatsächlich geplanten Audiowiedergabe (AudioContext-Startzeit + Server-Visem-Timeline), unverändert zur bestehenden Chunk-/Barge-in-Pipeline.
- **Emotion + Sprache:** Mundwinkel-/Wangen-/Brauen-/Lider-Ebene bleibt additiv aktiv; Ausdrücke sind während des Sprechens sichtbar.
- **Debug/QA:** `debugSetMouth()` friert Viseme für Prüfzwecke; Heartbeat liefert `mouthState`, `jawAngleDeg`, `lipClosure`, `speechMouthActive`.

### Nachweis: echte Videos, Audio und Kontaktbögen (`docs/cylinder_v83/lipsync/`)

`tools/verify_cylinder_v83_lipsync.py` synthetisiert über den echten Server-Endpunkt `/api/cylinder/voice/preview` WAV + Timeline, spielt sie in der echten `/cylinder`-Seite ab und zeichnet Canvas + dasselbe Audio per MediaRecorder auf (danach ffmpeg → MP4). Vier echte Aufnahmen (Deutsch Begrüßung, Deutsch emotional, Deutsch langer Text, Spanisch) mit Audio- und Videospur:

| Aufnahme | Audio | Video | max. Kiefer | max. Lippenschluss | Breite-Frames | Rund-Frames | Ausdruck |
|---|---|---|---|---|---|---|---|
| `de_greeting` | 4,3 s | 5,3 s MP4/WebM | 4,8° | 0,93 | 36 | 15 | freundlich |
| `de_emotional` | 4,1 s | 5,8 s | 4,8° | 0,77 | 57 | 15 | fröhlich |
| `de_long` | 14,0 s | 13,9 s | 4,6° | 0,98 | 174 | 38 | freundlich |
| `es_sentence` | 5,6 s | 7,1 s | 5,1° | 0,86 | 56 | 44 | fröhlich |

- Dateien: `*.mp4`, `*.webm`, `*.wav`, `*_contact.jpg`, `lipsync_report.json`; alle Checks `true` (Video+Audio vorhanden, Kiefer ≤ 7,5°, Lippenschluss beobachtet, Breite/Rundung beobachtet, Ausdruck sichtbar, keine Page-Fehler).
- **Sichtprüfung der Kontaktbögen:** Mundöffnung, Lippenrundung (O/U), Breite (E/I), Lippenschluss und Lächeln sind in den echten Frames erkennbar; keine Verzerrungen, kein übermäßiger Kiefer (v82 lag mit bis zu ~0,36 rad ≈ 20° deutlich höher). Die Lippenbewegung ist im Ganzkörperbild bewusst natürlich/dezent statt übertrieben.
- **30 Interaktionen:** max. Kiefer 6,0° (lokal und Produktion), Lippenschluss bis 1,0/0,93, Breite-/Rund-Frames in allen Läufen, `jaw_bounded: true`.

## 2. Stimmenvergleich, Prosodie und Hörprobe

Verglichen wurden 5 echte lokale Konfigurationen über die Produktions-TTS-Kette (`tools/bench_voice_v83.py` lokal, `tools/bench_voice_v83_prod.py` gegen Spooky) mit 5 Kategorien (Begrüßung, Gespräch, emotionale Antwort, langer deutscher Text, spanischer Satz), echten WAVs und lokalem MLX-Whisper-ASR als Verständlichkeitsmaß (WER; orthografische Mateo/Matteo-Abweichung zählt als Fehler).

### Lokal (Mac, `docs/cylinder_v83/voice_benchmark.json`, WAVs in `voice_samples/`)

| Konfiguration | Median TTS | Max TTS | Median RTF | Median ASR-WER |
|---|---|---|---|---|
| **A: Thorsten medium (v83-Standard, Prosodie 0,75/0,95/0,18) + Sharvard** | 375 ms | 499 ms | 23,1× | **0,000** |
| B: Thorsten high + Sharvard | 893 ms | 2594 ms | 5,2× | 0,000 |
| C: Karlsson low + Sharvard | 203 ms | 378 ms | 29,6× | 0,000 |
| D: Karlsson low + DaveFX | 184 ms | 401 ms | 31,4× | 0,029 |
| E: Thorsten medium klassisch (alte Prosodie 0,667/0,82/0,14) | 196 ms | 428 ms | 24,5× | 0,111 |

### Spooky-Produktion (Celeron N5105, `docs/cylinder_v83/voice_benchmark_spooky.json`, WAVs in `voice_samples_spooky/`)

| Konfiguration | Median TTS | Max TTS | Deutsch Median/Max | Median ASR-WER |
|---|---|---|---|---|
| **A: Thorsten medium v83-Standard + Sharvard** | **1343 ms** | 3124 ms | 1239 / 3124 ms | 0,059 |
| B: Thorsten high + Sharvard | 8053 ms | 24901 ms | 8195 / 24901 ms | 0,000 |
| C: Karlsson low + Sharvard | 1062 ms | 3060 ms | 999 / 3060 ms | 0,000 |
| D: Karlsson low + DaveFX | 1070 ms | 3071 ms | 997 / 2935 ms | 0,071 |
| E: Thorsten medium + DaveFX | 1266 ms | 3205 ms | 1223 / 3205 ms | 0,059 |

- **Entscheidung:** Standard bleibt `piper:de_DE-thorsten-medium` + `es_ES-sharvard-medium`; `thorsten-high` ist auf Spooky mit 8–25 s ungeeignet, `karlsson-low` bleibt schnellere Alternative. Die v83-Prosodie (mehr Satzpausen, lebendigere Betonung) senkte den Median-ASR-WER lokal von 0,111 auf 0,000 (der einzelne lange Text schwankt: 0,147 Standard vs. 0,118 klassisch, in einem früheren Lauf 0,029; ASR ist nur eine Stichprobe) und bleibt auf Spooky mit ~1,2 s Median schnell.
- **Aussprache:** kleines Lexikon `_pronunciation_for_tts` (Deutsch: `Mateo` → `Matteo` nur für die Synthese, Anzeige/Timeline behalten `Mateo`) verbessert die Erkennbarkeit des Namens; Zahlen werden von Piper korrekt gesprochen.
- **Erhalten:** bestehende Stimmprofile pro Avatar (`avatar_personas` in `data/config.json`) bleiben unverändert; die Zylinder-Stimmwahl ist sitzungsbezogen in `data/cylinder.json`; Streaming, Chunking und Barge-in unverändert.
- **Direkte Hörprobe:** neuer Endpunkt `POST /api/cylinder/voice/preview` (lokal, ohne Cloud, mit Lock gegen Parallel-Synthese) liefert WAV-URL + Dauer + Timeline + `tts_ms`; in `/cylinder/control` Kategorie-Auswahl (5 Kategorien), „Hörprobe abspielen“, Stopp und Audio-Player, Anzeige von Text/Dauer/Synthesezeit/Stimme. Lokal und Produktion geprüft (`production_verify.json`: DE 1012 ms / ES 1347 ms, Audio abgespielt).
- **Grenze:** Subjektive Klangbeurteilung („natürlichste Stimme“) muss der Eigentümer anhand der bereitgestellten WAVs vornehmen; die Automatik belegt Verständlichkeit, Latenz, Pegel (kein Clipping), Pausenanteil und Sprechfluss.

## 3. Privatmodus und Outfits

- **Konfiguration (`app/cylinder.py`):** `private_mode` (persistiert), `outfits_by_avatar` (Auswahl pro Avatar persistiert), `outfit` als effektives Outfit. Vier Outfits: **Alltag, Sport, Basis, Nude** (alle 8 Avatare haben alle 4 GLBs; `outfits_by_avatar` listet Verfügbarkeit).
- **Zugangsregel:** Basis/Nude nur bei `private_mode=true`; bei ausgeschaltetem Privatmodus wird auf Alltag zurückgefallen, die gespeicherte private Auswahl bleibt erhalten und wird beim erneuten Einschalten wieder angewandt. `/api/avatar/3d/model/{avatar}/{outfit}?cylinder=1` liefert für Basis/Nude ohne Privatmodus 403 (getestet lokal: 403 aus, 200 an; klassischer Apartment-Pfad unverändert). Keine neue Schlüssel-/Passwortmaske; bestehende Privatnetz-Autorisierung.
- **Sitzungssynchronisation:** `cylinder.js` sendet bei Konfigurationsänderung/Verbindungsaufbau `set_private` an die bestehende WS-Session (Gesprächssitzung privat, keine Speicherung), verarbeitet `private`-Echo; `syncPrivate` im lokalen und Produktionstest als gesendetes WS-Frame belegt.
- **UI:** neue Karte „Privatmodus“ mit Schalter und klarem Status („An · Gesprächssitzung privat, Basis und Nude freigeschaltet.“ / „Aus · Basis und Nude sind gesperrt.“); Outfit-Auswahl deaktiviert Basis/Nude bei ausgeschaltetem Privatmodus sichtbar („(Privatmodus)“). `/cylinder` bleibt bedienelementfrei (nur versteckter Audio-Unlock-Button).
- **Sofortiger Outfit-Wechsel:** Avatar-Wechsel weiterhin nur im Leerlauf; **Outfit-Wechsel desselben Avatars lädt sofort** (auch während SPEAKING). Nachweis lokal (`tools/verify_cylinder_v83_lipsync.py`/Ad-hoc-Live-Test) und Produktion (`production_verify.json`): gleiches Engine-Objekt, Kamera unverändert, Zustand bleibt `SPEAKING`, Segmente/Turn bleiben erhalten, Turn läuft vollständig zu Ende; Wechsel ~173 ms. Avatarwechsel liefert konsistent das gespeicherte Outfit des Zielavatars.
- **Produktionstest:** 24/24 Checks in `docs/cylinder_v83/production_verify.json` (Routen, 4 Outfits, Preview DE/ES, Privatmodus aus/an, Basis/Nude live, Avatarwechsel, Persistenz, gespeicherte Map, Fallback, Wiederherstellung der Originalkonfiguration).
- **Persistenz über Neustart:** lokaler Server mit isolierter `VISIBLE_DATA` neu gestartet → `avatar=mateo_busch, outfit=nude, private_mode=true, outfits_by_avatar={mateo_busch:nude, mark_phillips:sport}, voice=karlsson-low, voice_es=davefx-medium` unverändert erhalten.

## 4. Oberfläche

Bestehende minimale Steuerung bleibt: Avatar, Outfit, **Privatmodus**, Live-Modus, Mikrofon, **Stimme mit Hörprobe**, Spontane Ansprache, Displaykalibrierung (plus „Jetzt sprechen“, „Unterbrechen“, „Begrüßen“). Keine Wohnungs-/Raum-/Möbel-/Bewohner-Elemente. `/cylinder` bleibt reine Anzeige.

## 5. Tests, Interaktionen, Performance

- **Unit/Vertragstests:** `tests/test_cylinder.py` **29/29 OK** (21 v82 + 8 neue v83-Tests: Privatmodus-Gating, Outfit-Persistenz pro Avatar, 4 Outfits, Viseme/Kiefer/Co-Artikulation, sofortiger Outfit-Tausch + `cylinder=1`-Gate, `set_private`-Sync + UI, Voice-Preview + 5 Kategorien, Piper-Tuning/Prosodie-Parameter).
- **Gesamtsuite** mit isolierter `VISIBLE_DATA`: **506 Tests**, 3 Fehlschläge — dieselben vorbestehenden datumsabhängigen `test_v80_quality`-Tests (fester 23.12.2026-Zeitstempel vs. 12-h-Ablauf, unabhängig von Zylinder).
- **Lokaler Zustandstest** (`tools/test_cylinder_local.py`, `docs/cylinder_v83/cylinder_local_state.json`): 13/13 Checks, alle 7 Zustände, Mikrofon/Fake-Device, Ruhemodus, Aufwachen, Füße am Boden, keine Page-Fehler.
- **30 Sprachinteraktionen lokal** (`docs/cylinder_v83/speech_30_local.json`, isolierter Server, LM Studio lokal, Piper medium): **30/30 beantwortet**, erster Ton Median **1,30 s** (p95 1,70 s, min 0,92 / max 2,61 s), 4 REACTING-Turns, max. Kiefer 6,0°, Lippenschluss bis 1,0, Breite-/Rund-Frames, **FPS-Median 60,0**, 4 Draw Calls / 66.099 Dreiecke, WS-Unterbrechung: Animation lief weiter, Reconnect ok, keine Weltbegriffe, keine Page-Fehler.
- **30 Sprachinteraktionen Produktion Spooky** (`docs/cylinder_v83/speech_30_production.json`, echte Groq-Smart-LLM + Piper): **29/30 direkt beantwortet**, der eine Fehlschlag (#3 „Wie geht es dir heute?“) war ein transienter 24-s-Timeout ohne Antwort; **Wiederholung** (`production_retry_3.json`) erfolgreich mit 1,73 s erstem Ton → effektiv 30/30. Median erster Ton **1,67 s**, p95 **2,48 s** (min 1,50 / max 12,54 s im Ausreißer-Turn #4), 6 REACTING-Turns, 6 Emotionswechsel, max. Kiefer 6,0°, Lippenschluss 0,93, Breite-/Rund-Frames, **FPS-Median 60,0**, 4 Draw Calls / 66.099 Dreiecke, WS-Unterbrechung/Reconnect ok, Füße am Boden, keine Weltbegriffe/Page-Fehler.
- **Performance gegenüber v82:** keine Regression messbar (weiterhin 60 FPS Median, 4 Draw Calls, 66k Dreiecke, 6 Texturen; zusätzliche Viseme-Berechnung ist reine Arithmetik ohne neue Texturen/Modelle). Der v82-60-Minuten-Lauf und die 30er-Werte bleiben Referenz.

## 6. Deployment und Datenerhalt

- **Spooky:** 16 geänderte Laufzeitdateien per ZIP ausgerollt, **16/16 SHA-256 verifiziert** (`docs/cylinder_v83/final_manifest.json`, `docs/cylinder_v83/deployment_spooky.json`); Dienst `VisibleAI` Running; `/api/health` `ok` + `mateo-v83`; `/cylinder` und `/cylinder/control` 200.
- **Erhalt:** `data/config.json` byteidentisch `51D0B21E…` (nach Rollout aus `C:\Temp\restore-v81-cfg\config.json` wiederhergestellt, da der Start nur `server.tailscale_serve_url` automatisch nachtragen wollte), `data/secrets.json` `8029FB15…`, `data/cylinder.json` auf den byteidentischen v82-Backupstand zurückgesetzt (Avatar `jannik_schumann`, Alltag, medium/sharvard, live/mic an); v83 normalisiert `private_mode`/`outfits_by_avatar` im Speicher.
- **Archiv:** Git-Tag `v82-archive` (`d79611b`) gepusht; Bundle/Worktree-Tar unter `../Visible AI Archive/v82-cylinder-edition-backup/`; Spooky-Backups vorhanden.

## 7. Dateien (Auswahl)

- Code: `app/cylinder.py`, `app/main.py`, `app/tts.py`, `app/workers/piper_worker.py`, `web/static/cylinder/cylinder_engine.js`, `cylinder.js`, `control.html`, `control.js`, `control.css`, `cylinder.html`, Build `mateo-v83`.
- Werkzeuge: `tools/analyze_avatar_face_rig.py`, `tools/bench_voice_v83.py`, `tools/bench_voice_v83_prod.py`, `tools/verify_cylinder_v83_lipsync.py`, `tools/verify_cylinder_v83_speech30.py`, `tools/verify_cylinder_v83_speech30_prod.py`, `tools/verify_cylinder_v83_prod.py`.
- Nachweise: `docs/cylinder_v83/{REPORT.md, face_rig_analysis.json, voice_benchmark.json, voice_benchmark_spooky.json, lipsync/, voice_samples/, voice_samples_spooky/, speech_30_local.json, speech_30_production.json, production_retry_3.json, cylinder_local_state.json, production_verify.json, production_control.png, deployment_spooky.json, final_manifest.json}`.
