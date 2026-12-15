# ChatXPR – technische Übergabe und offene Aufgaben (V5-Stand)

**Stand:** 15.12.2026 · **Basis:** Git-Tag `chatxpr-export-2026-12-15-v5` (exakter Commit-Hash/Tree siehe `MATEO_Export_Version.txt` im Desktop-Export bzw. `git rev-parse chatxpr-export-2026-12-15-v5^{commit}`) · **Arbeitsbranch ChatXPR:** `chatxpr/dev` · **Arbeitsbranch OpenCode:** `opencode/dev`

Dieses Dokument fasst Architektur, Messwerte, Grenzen und die unabhängig zu untersuchenden Probleme für den ChatXPR-Testzugang auf dem **fertiggestellten V5-Stand** zusammen. Verbindlich sind zusätzlich `AGENTS.md`, `README.md`, `docs/ARCHITEKTUR.md`, `docs/TESTBERICHT.md` (insbesondere Abschnitt 10 zu V5) und `docs/WINDOWS_SPOOKY.md`. Der bereinigte Quellcode-Export liegt auf dem Desktop unter `~/Desktop/MATEO_ChatXPR/` (Referenzbilder inkl. aller sechs Looks und fünf Körperhaltungen separat).

## 1. Kurzarchitektur

```
iPhone/iPad/Android (PWA: index.html, app.js, rig.js, styles.css, sw.js)
        │  HTTPS/WSS (TLS 1.2/1.3, eigene CA, Bearer-Token, signierte Medien-URLs)
        ▼
FastAPI-Server app/main.py ── Session-Orchestrator app/orchestrator.py
   ├─ LLM: LM Studio (OpenAI-kompatibel) / Ollama / optional extern (nur mit Consent)
   ├─ TTS: Qwen3-TTS 1.7B Voice-Clone (MLX, DE+ES, 4-Bit) → WAV + Visem-Timeline
   │        V5: Streaming-TTS (stream=True, 0,20-s-Chunks) für alle geeigneten Chunks
   │        Fallback AVSpeech (macOS) / Piper (Windows)
   ├─ ASR: MLX whisper-small-mlx (macOS) / faster-whisper (Windows) als persistente Worker
   ├─ Wake: VAD-Segmentierung 16 kHz + Whisper-Verifikation, optionales MFCC-Profil
   ├─ Gedächtnis/Profile: SQLite WAL (app/db.py), Profile marco/niels via ContextVar
   ├─ Tools: app/tools.py (Timer, Listen, Wetter, Recherche, HA, Szene/Outfit/Display)
   ├─ Server-Video: app/video.py (Rig-Atlas-Compositing → ffmpeg Hardware-H.264)
   └─ Admin: /admin (Vanilla JS) + /api/admin/* (Bearer)
```

- **Client-Rig (`web/rig.js`):** lädt `/static/rig/atlas.json` bzw. `/static/rig/<perspektive>/atlas.json`; zeichnet `env` + `char` getrennt, darüber Visem-, Blinzel-, Blick- und Brauen-Sprites. **11 Perspektiven/Atlanten:** `face`, fünf Körperhaltungen `upper`, `seated`, `standing`, `leaning`, `side` sowie fünf eigene Garderoben-Looks `shirtless`, `boxers`, `swim`, `sleep`, `artistic` (`freizeit`/Standard entspricht `standing`). Jeder Look hat 18 Sprites (14 Viseme, Blink, Gaze links/rechts, Brow) und eigene Laufzeit-/Server-Assets (`assets/rig/`, `web/static/rig/`, Poster `web/static/avatar/mateo-<look>.jpg`, Outfit-Thumbnails `web/static/avatar/outfits/<id>.jpg`).
- **V5-Lippenanimation:** opaker Lippen-Morph in Client (`web/rig.js`) und Server (`app/rig.py::viseme_track`, `app/video.py`): vorherige Mundform bleibt deckend darunter, nächste blendet cosinusförmig darüber (32 ms bei M/F/W, 50 ms bei Vokalen, 22 ms Vorlauf, 60 ms Ausklingen). Bilabial-`M` wurde in allen 11 Atlanten durch eine geschlossene Mundform aus dem Basisbild ersetzt.
- **V5-Garderobe/Privatmodus:** Sechs echte Looks; freizügige Looks (`shirtless`, `boxers`, `swim`, `artistic`) sind doppelt geschützt (Server `app/tools.py::handle_scene_outfit` prüft `session.private_mode`; Client `applyWardrobeOutfit` prüft `State.isPrivate`), werden nie aus `localStorage` wiederhergestellt und fallen beim Ausschalten des Privatmodus auf `freizeit`/`standing` zurück. Privatmodus gilt bewusst nur pro Sitzung.
- **V5-Streaming-TTS:** `app/workers/qwen_tts_worker.py` (`cmd=stream`), `app/tts.py::synthesize_streaming`, `app/orchestrator.py::_emit_chunk_streaming`: alle geeigneten Chunks im Client-Modus (Qwen aktiv, ≥ 14 Zeichen, ≥ 3 Wörter, einsprachig) werden gestreamt; erster Teil an erster Energiepause ab 0,46 s (max. 1,0 s), Folgeteile ab 0,62 s, Inline-PCM + proportionale Visem-Timeline je Teil, lückenlose Wire-Indizes; kurze/mehrsprachige Chunks fallen klassisch zurück; Reststücke < 85 ms werden verworfen.
- **Client-VAD/Folgegespräch (V5):** 0,90-s-Pre-Roll nur im echten Leerlauf (nicht während TTS/Wiedergabe), wird bei Turn-Start/Wiedergabe geleert; aktives Fenster (25 s) wird durch Aktivität verlängert und läuft während laufender Turns nicht ab; adaptive VAD-Stille 480/640 ms; Barge-in `max(2·th, 0,055)` mit 280 ms Schonzeit/260 ms Anhaltung; `/api/transcribe` mit 25-s-Timeout; Track-Recovery bei `ended`.
- **Weitere Kernmodule:** `app/llm.py` (LM Studio/Ollama), `app/asr.py` + Worker, `app/wake.py` (`WakeStream`, `match_spoken_wake`), `app/db.py`/`memory.py`/`spanish.py`/`emotions.py`, `app/security.py` (pure-Python-TLS, Pairing, Token, HMAC-Medienlinks), `app/config.py` (Charakter/Defaults/Pfade), `macapp/VisibleAIApp.swift`, `deploy/windows/` (Installer, WinSW, Watchdog, Backup/Restore, Uninstall, Staging).

## 2. Repository und Arbeitsweise

- `main` = geschützter Integrationsstand (aktueller V5-Commit). **Niemals direkt auf `main` pushen.**
- ChatXPR arbeitet ausschließlich auf `chatxpr/*` (Start: `chatxpr/dev`), OpenCode auf `opencode/*`. Niemals den anderen Branch beschreiben, force-pushen oder dessen Dateien zurücksetzen.
- Vor Beginn und vor jedem Push: `git fetch origin`, eigenen Branch auf `main` rebasen/mergen, kleine Commits, PR gegen `main`. Details: `AGENTS.md`, `docs/ZUSAMMENARBEIT.md`.
- **Nicht im Repository** (bewusst ausgeschlossen): `data/` (Secrets, Tokens, Pairing, Certs, DB, Gespräche, Logs, Medien), `tmp/`, `dist/`, `assets/avatar/`, `assets/voices/`, `assets/rig_mateo/`, Rohclips/Audio/Frames, `docs/screenshots|media|audio`, `.venv`, `tools/*-venv`, `tools/talkinghead-src`, Modellgewichte, kompilierte Binaries, `deploy/windows/bin/WinSW-x64.exe`, alte Platzhalter-Thumbnails (`abend/arbeit/elegant/sommer/sport`). Die sechs benötigten V5-Outfit-Thumbnails sind über `.gitignore` freigegeben und im Repository. Siehe `assets/README.md`.
- **Sanitisierte Angaben:** In versionierten Dokumenten/Daten stehen Platzhalter bzw. Dokumentations-IPs statt echter LAN-IPs, Tailnet-/Hostnamen, SMB-/Benutzerangaben oder persönlicher Pfade. Keine echten Zugangsdaten oder Produktionsdaten in Issues, PRs, Commits, Tests oder Exporten.
- **Aktueller Quellstand:** V5 abgeschlossen (Garderobe, Streaming-TTS, Lippen-Morph, Handsfree-Fixes, Doku). Der Produktivdienst `de.visibleai.server` läuft; die Windows-Migration ist ein getrennter Arbeitsstrang und darf durch ChatXPR/Export nicht beeinträchtigt werden.

## 3. Test- und Messbefehle (lokal, frischer Zustand)

```bash
cd "$HOME/Visible AI"
# Unit-Tests (ohne kostenpflichtige Dienste; Stand V5: 27/27 grün)
.venv/bin/python -m unittest tests.test_perspective_rig tests.test_lip_sync \
  tests.test_tailscale_tls tests.test_wake_v4 tests.test_v5_features
# Isolierte Akzeptanz (frischer VISIBLE_DATA, nie gegen Produktionsdaten/-dienst)
VISIBLE_TTS_QWEN=0 .venv/bin/python tests/run_acceptance.py
# Latenz (8 DE/ES-Fragen, Client-Modus; schreibt JSON)
.venv/bin/python tools/bench_latency.py --out tmp/latency_<datum>.json
```

- Unit-Tests V5: **27/27 grün** (`test_perspective_rig` 11 Perspektiven inkl. Looks, `test_lip_sync` 6, `test_tailscale_tls` 5, `test_wake_v4` 7, `test_v5_features` 7). Isolierte Akzeptanz mit `VISIBLE_TTS_QWEN=0`: **43/43 grün, 0 fehlgeschlagen, 0 übersprungen** (`docs/acceptance-results.json`, 2026-12-15 17:20:09; V4 unter `docs/acceptance-results-v4.json`). 43/43 ist ein **technischer** Nachweis (Piper-Spanisch-Check), keine visuelle oder iPhone-/Windows-Abnahme.
- Für Sprach-/Animationsänderungen echte Medien erzeugen und ansehen/anhören. `web/app.js` und `web/static/app.js` immer gemeinsam ändern.

## 4. Offene Probleme für ChatXPR (Priorität, V5-Stand)

### A. Antwortlatenz (V5, ehrliche Bilanz)

Quelle: `docs/latency_v5.json`, Abschnitt 10 in `docs/TESTBERICHT.md`, `tools/bench_latency.py`; 8 realistische DE/ES-Fragen, 2 Warmups, Client-Modus, 480 ms VAD + 70 ms Client-Dekodierung, isolierte V5-Instanz mit Qwen + LM Studio 4096/1 Slot, `VISIBLE_TIMING=1`, Lauf 17:10–17:13.

| Kennzahl | Median | p95 | Min–Max |
|---|---|---|---|
| Ende Sprache → erster hörbarer Ton | **3,77 s** | **10,75 s** | 3,22–10,75 s (Mittel 5,10 s) |
| Ende Sprache → erster `speak_chunk` | 3,70 s | 10,68 s | 3,15–10,68 s |
| ASR gesamt | 0,60 s | 1,76 s | 0,53–1,76 s |
| ASR-Worker (`elapsed_ms`) | 0,51 s | 1,63 s | 0,47–1,63 s |
| Server: Text gesendet → erster Chunk | 2,55 s | 8,87 s | 1,85–8,87 s |

- **Verbesserung V4 → V5:** Median 5,60 s → 3,77 s (ca. −1,8 s), bester Turn 5,17 s → 3,22 s; 6 von 8 Turns lagen bei 3,2–4,8 s. **p95 verschlechtert** (6,78 s → 10,75 s) durch zwei Ausreißer (7,47 s und 10,75 s) mit LLM-TTFT-Spitzen (~6,3 bzw. 8,9 s). Frühere V5-Läufe streuten stark (Median 5,09 s bzw. 6,66 s, p95 10,04 s bzw. 13,3 s).
- **Zielvorgabe „erster hörbarer Ton 1–2 s, Antwortstart 2–3 s“ weiterhin nicht erreicht.** Typischer warmer Pfad ca. 3–4 s; selbst mit LLM/ASR-Gratisanteil bleiben VAD 0,48 s + TTS-Erster-Teil ~1,0 s + Client 0,07 s ≈ 1,6 s.
- **Bekannte Ursachen:** 16 GB Unified Memory; LM Studio (~5,4 GB), Qwen-TTS-Worker (~2,5 GB) und Whisper (~0,6 GB) werden komprimiert/gepagt (Swap ~3 GB); warme Prompt-Cache-Treffer 0,55–0,95 s TTFT, ohne abgeschlossenen Keep-Warm-Ping 1,36–8,94 s; Keep-Warm-Pings dauern 2,4–7,2 s und können bei 1 Slot einen folgenden echten Request überholen/blockieren; TTS-Erster-Teil 1,0–4,0 s (kalt > 3 s); erste Frage nach frischem Serverstart kalt (17–20 s beobachtet); macOS-Hintergrundlast/Streuung.
- **Bereits umgesetzt (nicht erneut vorschlagen ohne Mehrwert):** Prompt-Cache/append-only Verlauf/Keep-Warm, Inline-PCM, Client-Rig statt MP4-Warten, gecachte Wake-Begrüßungen, adaptive VAD + Pre-Roll, Qwen-Worker bleibt bei Barge-in warm, Streaming-TTS für alle geeigneten Chunks, Reststück-Filter < 85 ms.
- **Realistische nächste Hebel (nicht umgesetzt, Nutzerentscheidung beachten):** Warm-up von ASR/LLM bei Sprechbeginn und nach Boot/Wake; Keep-Warm-Timing/A-B-Schalter gegen Request-Blockade; ggf. anderer Erst-Chunk-Schnitt; Speicher-/Modellwechsel-Strategie (gemeinsamer MLX-Prozess, kleineres Modell/Stimme nur nach Qualitätsnachweis). Keine kostenpflichtigen Dienste, kein Stimmqualitätsverlust.
- **Akzeptanz:** Reproduzierbare Lastmessung (p50/p95/Min/Max, Stichprobe, Störlast), echte Hörprüfung der gestreamten Sprache (Rhythmus/Übergänge zwischen Teilen), keine geschönten Zahlen.

### B. Freihändige Folgegespräche / Wake Word (V5)

Quellen: `docs/handsfree_v5.json`, `docs/screenshots/v5_handsfree_*.png`, Abschnitt 10 `docs/TESTBERICHT.md`, `tests/test_wake_v4.py`, `web/app.js`, `app/wake.py`.

- **V5-E2E-Nachweis:** Desktop-Edge mit **synthetischem Mikrofon**; 1× Wake „Hey Mateo“ → gecachte Begrüßung → **4 von 4 Folgefragen ohne Button und ohne erneutes Wake** beantwortet (Deutsch ×3, Spanisch ×1; ASR u. a. „Hey, wie geht es dir heute?“, „Erzähl mir kurz, was du heute schönes erlebt hast.“, „Was kochst du heute Abend?“, „¿Qué tal tu día?“ – im letzten Lauf fehlte „Hola“ im Transkript, Antwort kam trotzdem). EOS→erster hörbarer Ton im warmen Lauf: **7,83 / 6,32 / 3,28 / 3,64 s (Median 4,98 s)**; Wiedergabelücken nach erstem Teil 0–215 ms (ein Ausreißer 501 ms) statt 2–3,4 s.
- **V5-Ursachenbehebungen:** Pre-Roll nur im echten Leerlauf, aktives Fenster verlängert sich bei Aktivität, Barge-in-Schwellen/Zeiten angepasst, Fehler-/Idle-Pfade schließen Turns sauber, `/api/transcribe` 25-s-Timeout, Track-Recovery (`track.onended`), Harness mit frischem `MediaStreamDestination`.
- **Offen/Grenzen:** weiterhin **kein echtes iPhone 13 / Tailscale**, kein echtes akustisches Echo/AEC, Lautsprecherbetrieb/Musik/Stimmen im Raum nicht real getestet; synthetisches Mikrofon im Desktop-Browser; Barge-in während laufender TTS lässt den Qwen-Worker die aktuelle Generierung noch beenden (nächster Turn wartet ggf. kurz); ein Stream-Fehler nach dem ersten Teil bricht den Rest des Satzes still ab (kein Retry); direkter Lauf nach Serverstart zeigte 13,9 s bei Frage 1 (Konkurrenz Begrüßungs-Cache/Qwen-Worker); Wake-Fehlauslöserate mit echten Raumgeräuschen/Akzenten offen; 25-s-Folgefenster und leise Sprache prüfen; Mac nutzt VAD+Whisper, Windows Vosk (unterschiedliche Qualität/Latenz); optionale MFCC-Stimmprüfung ist kein biometrischer Schutz; iOS pausiert Wake im Hintergrund (PWA).

### C. Gesichtsanimation, Identität und Lippensynchronisation (V5)

Quellen: `web/rig.js`, `app/rig.py`, `app/video.py`, `tools/build_perspective_rig.py`, `docs/TESTBERICHT.md` Abschnitt 10, `docs/visual_v4.json`, Tests.

- **Aktueller Stand:** 11 Atlanten (Gesicht + 5 Körperhaltungen + 5 zusätzliche Garderoben-Looks; Standard = standing), je 18 Sprites (14 Viseme + Blink/Gaze/Brow), getrennte `env`/`char`-Ebenen. **Opaker Lippen-Morph** (vorherige Form deckend darunter, nächste cosinusförmig darüber; 32/50 ms Crossfade, 22 ms Vorlauf, 60 ms Ausklingen) in Client + Server; **geschlossenes `M`** in allen 11 Atlanten aus dem Basisbild. Wortzeiten per Pausen-DP (DE 0,076 s / ES 0,091 s mittlerer Wortstart-Fehler; optionaler Forced Aligner aus).
- **Visuelle Prüfung V5:** Alle sechs Looks laut Testbericht **bestanden** (Identität, Locken, Hautton, Körper-/Beinbehaarung, Szene, Füße, Boxershorts/Badehose mit klarer, realistischer, nicht expliziter Kontur; Aktstudie verdeckt); Mundanimation nach `M`-Korrektur **„Bestanden“** (vorher „mit Einschränkungen“). Referenzbilder Mastergesicht, fünf Haltungen und alle sechs Looks liegen lesbar im Desktop-Export.
- **Verbleibende Mängel:** systembedingt je ein 20-ms-Übergangsbild bei A↔M mit halbtransparenter Zahn-/Lippenüberlagerung (kein geometrisches Lippen-Warping); äußere Kinnkontur senkt sich bei weitem `A` kaum ab; **Beurteilung im laufenden 50-fps-Video mit Ton/Hörprüfung beim Nutzer steht aus**; Schlafanzughose unterhalb Knie leicht unscharfer Saum; Beinbehaarung an Oberschenkel-Außenkanten/Knöcheln leicht grafisch nachgedunkelt; weicher Compositing-Bodenschatten; Sitzpose (Hockerstummel an Wade, weicher Kontaktschatten) und Oberkörper-Pose (heller Lichtsaum hinter Arm) aus V4 weiter kosmetisch offen; keine gelernten Blendshapes für Emotionen (Traurigkeit/Überraschung nur über Körperhaltung, Blick, Blinzeln, Tempo/Tonhöhe, Wortwahl); echte iPhone-Wiedergabe (Audio-/Video-Latenz, Bluetooth, Lippensync) nicht abgenommen; Streaming-TTS-Teile und Timeline-Sync im laufenden Video nicht auf echtem Gerät geprüft.
- **Lösungsversuche V5:** Opaker Morph statt halbtransparenter Ebenen (kein Durchscheinen/Geisterzähne), `M`-Patch aus Basisbild, Streaming-TTS mit proportionaler Visem-Timeline je Teil; weiterhin kein Forced Aligner (1,3 GB, +0,5–1,3 s/Chunk) und keine neuen Gesichtsmuskel-Blendshapes.

### D. Windows-Kompatibilität (Spooky-PC)

Quellen: `docs/WINDOWS_SPOOKY.md`, `deploy/windows/*`, `app/config.py`, `app/security.py`, `app/asr.py`, `app/tts.py`, `app/video.py`.

- **Vorhanden:** Installer (`Install-VisibleAI.ps1`, `Install-Spooky.cmd`, `Install.cmd`), WinSW-Template, Watchdog, Backup/Restore, Uninstall, Staging (`stage-to-spooky.sh`); Skripte syntaktisch geprüft, Backup/Restore unter `pwsh` mit Testdaten gespielt, WinSW v2.15.0 SHA256 geprüft (`224bc2a25e9a7897cd465fa77e1e042d8fe317e48ab45c6f8ae1f15452f8f99a`, Installer lädt bei Bedarf nach); pure-Python-TLS, faster-whisper-Worker, Piper DE/ES, Vosk, Encoder-Probe NVENC/QSV/AMF + libx264-Fallback, Ollama-Konfiguration; Staging ohne `data/`, DB, Secrets, Certs.
- **Nicht real abgenommen:** Installation/Dienststart/WinSW/Health, Watchdog, Backup-/Restore-Task, Firewall, Hardware-/Energie-Messung, GPU-Encoder, Ollama-Modellabruf, faster-whisper-Laufzeit auf Spooky. **Die laufende Windows-Migration ist ein separater Arbeitsstrang und wurde/wird durch diesen Export nicht beeinflusst.**
- **Zu prüfende Kompatibilitätsfallen:** Pfadannotationen/Leerzeichen/UNC, `pythonw`/Dienstkonto vs. Benutzerprofil, ACLs auf `VISIBLE_DATA`, `sys.platform`-Zweige, Worker-Start/-Ende, ffmpeg-Suche/PATH, Encoder-Fallback ohne GPU, Modell-Downloads/offline, Firewallregeln, PowerShell-Ausführungsrichtlinien, Log-Rotation, Dienst-Neustart nach Update, Tailscale/iPhone-Zugriff auf Windows. Keine Produktionsänderung/Neuinstallation ohne ausdrückliche Freigabe.

### E. Weitere offene Punkte

- **V5 ist abgeschlossen** (nicht mehr WIP): Garderobe/Looks, Streaming-TTS, Lippen-Morph, Handsfree-Fixes, Doku/Testbericht Abschnitt 10. Offene Restpunkte: Hörprüfung gestreamter Sprache, echtes iPhone/Tailscale, echtes akustisches Echo, Windows-Realtest, kosmetische Retuschen.
- **Bekannte Altbefunde:** `devices.private` in Admin-Liste bleibt 0; Barge-in-Worker-Verzögerung; stiller Teile-Abbruch bei Stream-Fehler; Privatmodus nur pro Sitzung; optionales Streaming-Video/Server-Modus weiterhin möglich, Standard `auto` → Client-Rig.
- **Home Assistant** nicht gegen echte Instanz getestet; **Esslingen-Live** ohne konfigurierte URL keine echten Abfahrtsdaten; **Vision** standardmäßig deaktiviert, nicht E2E getestet; echte Hintergrund-Web-Push (VAPID) nicht implementiert; PWA-Installation/CA-Vertrauen/Tailscale auf echtem iPhone offen; Rechts-/Datenschutzprüfung (DSGVO, Patientendaten nur Prompt-Hinweis/Privatmodus) nicht abgeschlossen; native iOS-App nicht gebaut (App Store/Apple-Developer kostenpflichtig).
- **Keine kostenpflichtigen Dienste/Modelle/Kontingente**; keine Änderung an `face_master.png`, Stimmreferenzen oder Pairing-/Tailscale-Konfiguration.

## 5. Übergabe checken

1. `git rev-parse chatxpr-export-2026-12-15-v5^{commit}` mit `MATEO_Export_Version.txt` im Desktop-Export vergleichen.
2. `git status --short` prüfen; lokale Rohassets/`data`/`tmp` bleiben absichtlich untracked/ignoriert.
3. Eigene Untersuchungen auf `chatxpr/dev` beginnen, Ergebnisse als Commit + PR gegen `main` (oder Befundbericht) liefern. Keine Änderungen auf `opencode/dev` oder `main` pushen.
