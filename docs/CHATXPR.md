# ChatXPR – technische Übergabe und offene Aufgaben

**Stand:** 15.12.2026 · **Basis:** Git-Tag `chatxpr-export-2026-12-15` (Commit-Hash siehe `MATEO_Export_Version.txt` im Export bzw. `git rev-parse chatxpr-export-2026-12-15`) · **Arbeitsbranch ChatXPR:** `chatxpr/dev` · **Arbeitsbranch OpenCode:** `opencode/dev`

Dieses Dokument fasst Architektur, Grenzen und die unabhängig zu untersuchenden Probleme für den ChatXPR-Testzugang zusammen. Verbindlich sind zusätzlich `AGENTS.md`, `README.md`, `docs/ARCHITEKTUR.md`, `docs/TESTBERICHT.md` und `docs/WINDOWS_SPOOKY.md`. Der Quellcode-Export für ChatXPR liegt auf dem Desktop unter `~/Desktop/MATEO_ChatXPR/`.

## 1. Kurzarchitektur

```
iPhone/iPad/Android (PWA: index.html, app.js, rig.js, styles.css, sw.js)
        │  HTTPS/WSS (TLS 1.2/1.3, eigene CA, Bearer-Token, signierte Medien-URLs)
        ▼
FastAPI-Server app/main.py ── Session-Orchestrator app/orchestrator.py
   ├─ LLM: LM Studio (OpenAI-kompatibel) / Ollama / optional extern (nur mit Consent)
   ├─ TTS: Qwen3-TTS 1.7B Voice-Clone (MLX, DE+ES, 4-Bit) → WAV + Visem-Timeline
   │        Fallback AVSpeech (macOS) / Piper (Windows)
   ├─ ASR: MLX whisper-small-mlx (macOS) / faster-whisper (Windows) als persistente Worker
   ├─ Wake: VAD-Segmentierung 16 kHz + Whisper-Verifikation, optionales MFCC-Profil
   ├─ Gedächtnis/Profile: SQLite WAL (app/db.py), Profile marco/niels via ContextVar
   ├─ Tools: app/tools.py (Timer, Listen, Wetter, Recherche, HA, Szene/Outfit)
   ├─ Server-Video: app/video.py (Rig-Atlas-Compositing → ffmpeg Hardware-H.264)
   └─ Admin: /admin (Vanilla JS) + /api/admin/* (Bearer)
```

- **Client-Rig (`web/rig.js`):** lädt `/static/rig/atlas.json` bzw. `/static/rig/<perspektive>/atlas.json`; zeichnet `env` + `char` getrennt, darüber Visem-, Blinzel-, Blick- und Brauen-Sprites. Perspektiven: `face`, `upper`, `seated`, `standing`, `leaning`, `side`; V5 erweitert die Garderobe (`shirtless`, `boxers`, `swim`, `sleep`, `artistic`, nur teilweise `private_only`) und Streaming-TTS – dieser Stand ist in Arbeit.
- **Server-Video (`app/video.py`):** nutzt dieselben Atlanten unter `assets/rig/` und dieselbe Timeline aus `app/rig.py` (`weights_track`, Crossfade, Blinzeln, Blick, Brauen), encodiert H.264 (`h264_videotoolbox`, `h264_nvenc`, `h264_qsv`, `h264_amf`, Fallback `libx264`).
- **Sprache:** `app/tts.py` (Qwen/Mlx, Piper, AVSpeech), `app/tts.py::_estimate_words` verankert Wortzeiten an Sprechpausen; optionaler Qwen3-ForcedAligner nur mit `VISIBLE_QWEN_ALIGNER=1`; `app/asr.py` + Worker; `app/wake.py` + `WakeStream`.
- **Interaktion:** WebSocket-Nachrichten siehe `docs/ARCHITEKTUR.md`; Barge-in, Turn-Cancel, Inline-PCM, `auto`-Modus nutzt auf allen Geräten das Client-Rig (kein Render-Warten), Server-Video bleibt Option.
- **Windows:** `deploy/windows/` (PowerShell-Installer, WinSW-Dienst, Watchdog, Backup/Restore, Uninstall, Staging); Code-Portierung in `app/` (pure-Python-TLS, faster-whisper, Piper, Vosk, Encoder-Probe).

## 2. Repository und Arbeitsweise

- `main` = geschützter Integrationsstand. **Niemals direkt auf `main` pushen.**
- ChatXPR arbeitet ausschließlich auf `chatxpr/*` (Start: `chatxpr/dev`), OpenCode auf `opencode/*`. Niemals den anderen Branch beschreiben, force-pushen oder dessen Dateien zurücksetzen.
- Vor Beginn und vor jedem Push: `git fetch origin`, eigenen Branch auf `main` rebasen/mergen, kleine Commits, PR gegen `main`. Details: `AGENTS.md`, `docs/ZUSAMMENARBEIT.md`.
- **Nicht im Repository** (bewusst ausgeschlossen): `data/`, `tmp/`, `dist/`, Zertifikate/Schlüssel, Secrets, Pairing-Codes, DB, Logs, Gesprächsmedien, `assets/avatar/`, `assets/voices/`, `assets/rig_mateo/`, Rohclips/Audio/Frames, `docs/screenshots|media|audio`, `.venv`, `tools/*-venv`, `tools/talkinghead-src`, Modellgewichte, kompilierte Binärdateien, `deploy/windows/bin/WinSW-x64.exe`, `web/static/avatar/outfits/`. Diese Dateien bleiben lokal auf dem Entwicklungs-Mac (siehe `assets/README.md`).
- **Sanitnisierte Angaben:** In versionierten Dokumenten stehen Platzhalter für LAN-IPs, Tailnet/Hostnamen, SMB-/Benutzerangaben und persönliche Pfade. Keine echten Zugangsdaten oder Produktionsdaten in Issues, PRs, Commits oder Testfixtures.

## 3. Test- und Messbefehle (lokal, frischer Zustand)

```bash
cd "$HOME/Visible AI"
# Unit-Tests (ohne kostenpflichtige Dienste)
.venv/bin/python -m unittest tests.test_perspective_rig tests.test_lip_sync \
  tests.test_tailscale_tls tests.test_wake_v4 tests.test_v5_features
# Isolierte Akzeptanz (frischer VISIBLE_DATA, nie gegen Produktionsdaten)
.venv/bin/python tests/run_acceptance.py
# Latenz (8 DE/ES-Fragen, Client-Modus; schreibt JSON)
.venv/bin/python tools/bench_latency.py --out tmp/latency_<datum>.json
```

- `tests/run_acceptance.py` startet eine getrennte Instanz mit temporärem Zustand; 43/43 grün ist ein **technischer** Nachweis (Stand 15.12.2026, `docs/acceptance-results.json`), keine visuelle oder iPhone-/Windows-Abnahme.
- Für Sprach-/Animationsänderungen echte Medien erzeugen und ansehen/anhören (`docs/TESTBERICHT.md`). `web/app.js` und `web/static/app.js` immer gemeinsam ändern.

## 4. Offene Probleme für ChatXPR (Priorität)

### A. Antwortlatenz (Messwerte V4, 15.12.2026)

Quelle: `docs/latency_v4.json`, `tools/bench_latency.py`, `docs/TESTBERICHT.md` Abschnitt 9. Umgebung: MacBook Air M3, 16 GB Unified Memory, hohe Fremdlast (Load Average 2,3–4,0), 8 realistische DE/ES-Fragen, Client-Modus, `auto` → Client-Rig.

| Strecke | Median | p95 | Min–Max |
|---|---|---|---|
| Ende der Sprache → erster hörbarer Ton (inkl. 490 ms VAD + 70 ms Client-Dekodierung) | **5,60 s** | **6,78 s** | 5,17–6,78 s |
| Ende der Sprache → erster `speak_chunk` | 5,52 s | 6,71 s | 5,10–6,71 s |
| ASR (gesamt) | 1,71 s | 1,95 s | 1,52–1,95 s |
| ASR-Worker (`elapsed_ms`) | 1,57 s | 1,83 s | 1,36–1,83 s |
| Server: Text gesendet → erster Chunk (LLM + TTS) | 3,40 s | 4,71 s | 2,93–4,71 s |

- **Zielvorgabe verfehlt:** „erster hörbarer Ton 1–2 s, Antwortstart 2–3 s“ wurde auf diesem 16-GB-Mac unter Last um Faktor ~2–3 verfehlt.
- **Vermutete Hauptursachen (zu prüfen):** (1) Modellwechsel/Page-in auf 16 GB – LM Studio (~4,2 GB Modell, ~5,4 GB RSS), Qwen-TTS-Worker (~2,5 GB), Whisper-Worker (~0,6 GB) passen nicht gleichzeitig in den GPU-Arbeitssatz; Warm-Treffer LLM 0,30–0,50 s TTFT vs. 2–6 s nach TTS/ASR; (2) macOS-Hintergrundlast (`mediaanalysisd`, Spotlight, Edge) mit 2–5× Streuung; (3) kurze Qwen-Chunks kosten auch warm ~1,35 s + Overhead; (4) VAD 490 ms + ASR ~1,7 s vor dem LLM; (5) Streaming-TTS ist in V5 in Arbeit (`tts.synthesize_streaming`, `orchestrator._emit_chunk_streaming`) und noch nicht unter Last vermessen/visuell abgenommen.
- **Mögliche Untersuchungen (nicht blind übernehmen):** Streaming-TTS für alle Sätze mit gleichwertiger Stimmqualität und lippensynchroner Timeline; ein gemeinsamer MLX-Prozess bzw. Speicher-/Modellwechsel-Strategie (LLM/TTS/ASR in einem Arbeitssatz); kleineres/optimiertes LLM oder TTS nur nach Qualitätsnachweis; VAD-/ASR-Parallelisierung (z. B. frühe partielle Transkription) ohne Wortanschnitt; Keep-Warm-Verhalten und Request-Scheduling; reproduzierbare Messung ohne Fremdlast als Vergleichsbasis und mit dokumentierter Last.
- **Nicht akzeptabel:** Qualitätsverlust bei Stimme/Identität, erfundene Messwerte, Abschalten von Prüfungen, zusätzliche kostenpflichtige Modelle/Kontingente.

### B. Freihändige Folgegespräche / Wake Word

Nachweise: `docs/handsfree_v4.json`, `docs/TESTBERICHT.md` Abschnitt 9, `tests/test_wake_v4.py`, `app/wake.py`, Client-Logik in `web/app.js` (VAD, Wake-Streaming, Barge-in, Playback).

- **Nur synthetisch geprüft:** Der E2E-Nachweis (1 Wake, 2 `user_text`-Sendungen inkl. Follow-up „Was machst du heute noch?“, 7 `speak_chunk`s, 0 Fehlauslösungen) lief im Desktop-Chromium/Edge mit synthetischem Mikrofon-WAV, **nicht** auf dem echten iPhone 13 über Tailscale.
- **Offen:** echtes Mikrofon und Berechtigungsdialoge auf iOS/Safari; akustisches Echo im Lautsprecherbetrieb (keine echte AEC; Barge-in nur über Schwellen/Cooldown); Verhalten bei Musik/Stimmen im Raum; Fehlauslösungen mit echten Raumgeräuschen; Latenz der Wake-Erkennung (0,27–1,27 s nach Äußerungsende unter Last, 11/11 Positivtipps, 0/8 Negativsätze nur im Testset); Follow-up-Fenster (Standard 25 s) und Gesprächsende-Erkennung bei langen Pausen/leiser Sprache; Verhalten bei App-Wechsel/Hintergrund auf iOS (Wake pausiert bei gesperrtem Bildschirm, transparent kommuniziert); Vosk-Pfad auf Windows vs. VAD+Whisper-Pfad auf Mac.
- **Zu untersuchen:** reale Echo-/Barge-in-Tests (Lautsprecher + Mikrofon), Schwellen/Hysterese, adaptive VAD-Stille (480/640 ms) und 0,62 s Pre-Roll auf echten Aufnahmen, ortsunabhängige Wake-Wort-Erkennung mit Akzenten/Störgeräuschen, reproduzierbare Fehlauslöse-Quote, gegebenenfalls WebAudio-Echo-Referenz oder Half-Duplex-Fallback.

### C. Gesichtsanimation und Lippensynchronisation

Quellen: `app/rig.py`, `app/video.py`, `web/rig.js`, `web/app.js`, `tools/build_perspective_rig.py`, `docs/TESTBERICHT.md` Abschnitte 7–9, `tests/test_lip_sync.py`, `tests/test_perspective_rig.py`, `docs/visual_v4.json`.

- **Aktueller Stand:** 6 Perspektiven (Gesicht + 5 Körperhaltungen) mit 14 Visemen, Blinzeln, Blick links/rechts, Brauen-Sprite; Client und Server-Video nutzen dasselbe Timeline-Modell (`weights_track`: kräftige Gewichte, 34 ms Crossfade, Attack 28 ms/Release 42 ms, max. 2 Ebenen); Wortzeiten über Pausen-DP geschätzt (mittlerer Wortstart-Fehler DE 0,076 s / ES 0,091 s; optionaler Qwen3-ForcedAligner aus, `VISIBLE_QWEN_ALIGNER=1`).
- **Offene Punkte:** keine gelernten Blendshapes für Emotionen (Trauer/Überraschung wirken nur über Körperhaltung, Blick, Blinzeln, Tempo/Tonhöhe, Wortwahl); Lippenwirken im Vergleich zu realem fotorealistischem Gesicht weicher; mögliche Kanten-/Ghosting-Artefakte an Visem-Patches/Mundbereich bei schnellen Wechseln und im Server-Video; Worttiming nur heuristisch statt Forced Alignment; Streaming-TTS-Timeline (V5) muss auf Synchronität und Ruckler geprüft werden; kosmetische Restmängel der Sitzpose (Hockerstummel an der Wade, weicher Kontaktschatten) und Oberkörper-Pose (heller Lichtsaum hinter dem Arm) laut Testbericht; Identität über alle Perspektiven/Outfits (V5 in Arbeit) muss visuell bestätigt werden; echte iPhone-Wiedergabe (Audio-/Video-Latenz, Bluetooth-Verzögerung, Lippensync) nicht abgenommen.
- **Zu untersuchen:** objektive Bild-/Video-Prüfung der Mundöffnung und Timing (Frame-Extraktion, Kontaktbögen, ggf. Metriken), Vergleich Client-Rig vs. Server-Video bei gleicher Timeline, Streaming-TTS-Synchronität, Vorschläge für bessere Wortzeiten/Blendshapes ohne Identitätsverlust, reale Sichtprüfung mit echten Bildern (nur echte Medien zählen).

### D. Windows-Kompatibilität (Spooky-PC)

Quellen: `docs/WINDOWS_SPOOKY.md`, `deploy/windows/*`, `deploy/windows/README*.md/txt`, `docs/TESTBERICHT.md` Abschnitt 5, `app/config.py`, `app/security.py`, `app/asr.py`, `app/tts.py`, `app/video.py`.

- **Nicht praktisch getestet:** Auf dem Spooky-PC bestand kein Admin-/Remote-Zugang. Installation, Dienststart (`WinSW`), Watchdog, Backup-/Restore-Task, Firewallregel, Hardware-/Energie-Messung, echte GPU-Encoder (NVENC/QSV/AMF), Ollama-Modellabruf und faster-whisper-Laufzeit sind **offen**.
- **Vorhandene Vorarbeiten:** Skripte syntaktisch geprüft, Backup/Restore unter `pwsh` mit Testdaten durchgespielt; WinSW v2.15.0 SHA256 geprüft (`224bc2a25e9a7897cd465fa77e1e042d8fe317e48ab45c6f8ae1f15452f8f99a`); pure-Python-TLS, faster-whisper-Worker, Piper DE/ES, Vosk, Encoder-Fallback; Staging nach Spooky enthält keine DB/Keys/Secrets.
- **Zu untersuchen:** Windows-Pfadannotationen (`Path`, ffmpeg-Suche, `sys.platform == "win32"`), Worker-Start unter `pythonw`/Dienstkonto, Rechte/ACL für `VISIBLE_DATA`, Umgang mit Leerzeichen/UNC-Pfaden, Dienst-Neustart/Health, Firewall/Port, Encoder-Erkennung ohne GPU, Modell-Downloads (Ollama/faster-whisper/Piper/Vosk) offline/online, Log-Rotation, langfristiger 24/7-Betrieb, Watchdog/Backup-Restore. Vor echten Änderungen zuerst eine reale Installations-/Mutationsfreigabe durch den Nutzer klären.

### E. Weitere offene Punkte (kurz)

- V5-Entwicklung läuft parallel (Garderobe/private_only-Logik, Streaming-TTS, neue Atlanten; `tests/test_v5_features.py` grün, Veröffentlichung/visuelle Abnahme der neuen Looks noch offen). Nicht unterbrechen, nicht mit ChatXPR-Änderungen überlagern.
- Home Assistant nicht gegen echte Instanz getestet; Esslingen-Live ohne konfigurierte URL; Vision standardmäßig deaktiviert und nicht E2E getestet; echte Hintergrund-Web-Push (VAPID) nicht implementiert; PWA-Installation/CA-Vertrauen auf echtem iPhone und Tailscale-Zugriff offen; Rechts-/Datenschutzprüfung (DSGVO, Patientendaten) nicht abgeschlossen.

## 5. Übergabe checken

1. `git rev-parse HEAD` mit `MATEO_Export_Version.txt` im Desktop-Export vergleichen (erwartet: Commit des Tags `chatxpr-export-2026-12-15`).
2. `git status --short` prüfen; lokale Rohassets/`data`/`tmp` bleiben absichtlich untracked/ignoriert.
3. Eigene Untersuchungen auf `chatxpr/dev` beginnen, Ergebnisse als Commit + PR gegen `main` (oder Befundbericht) liefern. Keine Änderungen auf `opencode/dev` oder `main` pushen.
