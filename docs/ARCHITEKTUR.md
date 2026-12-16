# Architektur & Protokoll

## Komponenten
- **app/main.py** – FastAPI, TLS, Security-Header, Pairing, Admin-API, Medien, WebSocket, Lifespan (LLM/Wake/ASR-Warmup, Notification-Loop, LLM-Monitor).
- **app/orchestrator.py** – `Manager` (Verbindungen/Rollen device, admin, admin_test), `Session` (Zustände idle/thinking/speaking, Turn-Cancellation, Barge-in, Chunking, Wake-Begrüßung, Notifications, Privatmodus, Profilwechsel).
- **app/tts.py** + `tools/visible-tts` (Swift, AVSpeechSynthesizer, `serve`-Modus mit Wortmarken) + `app/workers/piper_worker.py` (Piper DE/ES, Modell-Cache) + `app/workers/qwen_tts_worker.py` (Qwen3-TTS 4-bit, `cmd=stream` für echtes Streaming) – Code-Switching über `split_language_spans()`, Emotionsparameter aus `app/emotions.py`, Timeline aus `app/rig.py`; Streaming-TTS (`synthesize_streaming()`) für alle geeigneten Chunks mit Teilbildung an Energiepausen ab 0,36 s und proportionaler Visem-Timeline; Audio-Knackschutz (`_soft_limit`, `_finish_part_pcm`, `_snap_cut`) auch im Piper-Pfad; Worker streamt PCM ohne Duplikat-WAV, solange kein `out` angefordert wird.
- **app/rig.py** – deutsches Graphem→Visem-Mapping, Wortzeiten + RMS-basierte Wortenden, Timeline-Erzeugung, `viseme_track()` (hybride Mundanimation: geschlossene M/F/W diskret als Einzelsprite, offene Viseme 44 ms über deckender offener Vorform, Mikro-Segmente <38 ms gehalten, weiche Basislächen-Ränder; identisch zu web/rig.js) für Server-Video; `weights_track()` bleibt als Kompatibilitäts-Wrapper.
- **app/asr.py** + `app/workers/asr_worker.py` (MLX) / `asr_worker_fw.py` (faster-whisper) – persistente JSON-Line-Worker, Sprache `auto`.
- **app/wake.py** – VAD-Segmentierung (`WakeStream`, 16 kHz PCM, 300 ms Pre-Roll, Mid-Speech-Kandidaten), `match_spoken_wake()` mit phonetischen Mateo-Varianten/Stop-Wörtern, Custom-Wort-Unterstützung, optionales MFCC-Stimmprofil, situative Begrüßung + `greeting_options()` für vorab synthetisierte Begrüßungen.
- **app/spanish.py** – 44 Wendungen, SRS (`review_item`), Lektionsauswahl (`pick_lesson`), profilabhängiges Niveau, Erkennung von Wiederholungen (`note_user_reply`).
- **app/emotions.py** – 9 Zustände mit Prompt-Hinweis, Voice-Parametern und Motion-Profil; profilbezogene Emotionssteuerung (`emotion_settings` in `profile_data`: `enabled`, Modus `auto|preferred|manual`, `preferred`, `manual`, `affection` 0–100), Anti-Schmeichel-/Authentizitätsregeln und Zuneigungs-Bänder (`affection_instruction`) für kompakten und reichen Systemprompt. `manual` ist absolut, `preferred` bildet die Basis (starke automatische Signale ≥3,2 dürfen einmal überlagern), `auto` reagiert kontextuell, `enabled=false` liefert `calm`.
- **app/tools.py** – Tool-Registry (`@tool`), Timer/Erinnerungen/Aufgaben/Einkauf/Kalender (Tabelle `assistant_items`), Wetter, Recherche, Esslingen-Live, HA-Steuerung, Szene/Outfit/Display; Garderobe mit 7 Looks inkl. `relaxed` (V5.2 „Entspannt“, sitzend, Oberkörper frei, Arme hinter dem Kopf; freizügige Looks serverseitig und clientseitig nur bei aktivem Privatmodus, kein Wiederherstellen aus localStorage).
- **app/video.py (Servervideo: gleiche hybride Visem-Timeline, deckender Gaze-Sprite mit Blickwechsel nur an geschlossenen Blink-Frames, längerem Blink-Plateau)** – Rig-Compositing (Basis + Viseme + Blinzeln + Blick) → ffmpeg (`h264_videotoolbox`/`h264_nvenc`/`h264_qsv`/`h264_amf`, Fallback `libx264`) + AAC, `+faststart`.
- **app/db.py** – SQLite WAL; Tabellen conversations, messages, memories, vocab, learning_state, assistant_items, events, devices, profiles; Profiltrennung via `ContextVar active_profile`.
- **app/security.py** – pure-Python-X.509, Pairing (8 Zeichen, 15 min, einmalig), Token-Hashes, HMAC-signierte Medien-URLs, RateLimiter.
- **web/** – PWA (index.html, app.js, rig.js, styles.css, sw.js, manifest, icons) + Admin (admin.html, admin.js, admin.css); `/static`-Kopien für die von index.html referenzierten Pfade.
- **tools/** – Build-/Test-Skripte, `visible-ai-server`, `reset_state.sh`, `install_mac.sh`, Rig-Pipeline (`render_rig_clips.py`, `analyze_rig_clips.py`, `build_rig_atlas.py`, `make_blink_gaze.py`, `apply_mateo_grade.py`).
- **macapp/** – native WKWebView-Admin-App für die produktive Windows-Installation: verbindet sich über Tailscale HTTPS (`https://<host>.ts.net:8443`), prüft das öffentlich vertrauenswürdige Tailscale-Zertifikat per System-PKI (kein Leaf-Pinning wegen Zertifikatsrotation), speichert den Windows-Admin-Schlüssel im macOS-Schlüsselbund und erlaubt nur die konfigurierte Origin (API relativ, WebSocket `wss://<host>:8443/ws`); kein lokaler Mac-Server/Launcher mehr erforderlich.
- **deploy/windows/** – Installer, WinSW-Dienst, Watchdog, Backup/Restore, Uninstall, Staging.

## WebSocket-Protokoll (`/ws`)
Auth (erste Nachricht):
- `{type:"auth", role:"device", token, hello:{name, platform, mode, caps:{prefer_server, low_power, memory_gb}, profile}}`
- `{type:"auth", role:"admin", token}` → nur Live-Events
- `{type:"auth", role:"admin_test", token, hello:{mode, profile}}` → Teststudio mit vollem Session-Protokoll

Server→Gerät: `ready`, `state{state,mode,emotion,turn_id?,private?}`, `emotion_settings{settings,emotion}`, `lesson{mode,item}`, `spanish_reviewed{item}`, `sources{sources,turn_id}`, `speak_chunk{turn_id,index,text,audio,audio_b64?(Client-Modus),timeline,video?,mode,duration,sample_rate,emotion,lesson,spans,tts_ms,server_video_ms,render_ms,video_encoder}`, `turn_done`, `interrupted`, `memory_added`, `notification{title,body,kind,item_id}`, `wake_detected{word,heard,turn_id,greeting_text,emotion}`, `wake_rejected`, `profile`, `private`, `mode`, `set_client{key,value}`, `error`, `auth_error`, `pong`.

Gerät→Server: `user_text{text,source,image?}`, `interrupt`, `playback_done{turn_id}`, `set_mode{mode}`, `set_profile{profile}`, `set_private{enabled}`, `wake_audio{pcm:base64}`, `wake_state{passive,listening}`, `spanish_practice`, `new_conversation`, `ping`.

Admin-Events: `device_connected/disconnected/updated/revoked/paired`, `device_profile`, `user_message`, `assistant_message`, `admin_speak_chunk`, `session_state`, `wake_detected/candidate/state`, `lesson`, `memory_added`, `spanish_reviewed`, `notification_sent`, `llm_error`, `config_updated`, `emotion_settings_updated{profile,settings,current_emotion}`.

## HTTP-Endpunkte (Auszug)
- Öffentlich: `GET /`, `/admin`, `/manifest.webmanifest`, `/sw.js`, `/app.js`, `/rig.js`, `/styles.css`, `/admin.js`, `/admin.css`, `/ca.crt`, `/setup`, `/api/health`, `POST /api/pair`.
- Gerät: `GET /api/client/config`, `POST /api/transcribe` (Bearer Gerät/Admin), `GET /media/{pfad}?exp&sig`.
- Admin (Bearer): `/api/admin/overview`, `/config` (GET/PUT), `/llm/test|load|models`, `/groq/status|models|test|reset-usage`, `/voice/test`, `/asr/test`, `/pairing/new` bzw. DELETE, `/devices/{id}` (PATCH/DELETE/revoke), `/memories*` (CRUD/export/import), `/conversations*`, `/emotions` (GET/PUT, liefert Einstellungen, aktuelle Emotion, 9 Karten, Modi; persistiert pro Profil), `/spanish*`, `/ha/test|entities`, `/events`, `/wake/enroll` (POST/DELETE). Profilbezogene Endpunkte akzeptieren `?profile=marco|niels`.

## Sicherheitsmodell
- TLS 1.2/1.3 mit eigener CA; Server-Zertifikat 397 Tage, automatische Erneuerung bei IP-/Hostname-Änderung (Neustart nötig).
- Admin-Token (32 Byte URL-safe) in `data/secrets.json` (0600); Geräte-Token nur als SHA-256-Hash in DB; Pairing-Code gehasht + Klartext nur zur Anzeige in secrets; Einmalverwendung; Rate-Limit.
- Medien-URLs: HMAC-SHA256 über Pfad + Ablauf; keine Verzeichnis-Traversal (resolve-Prüfung).
- Keine CORS-Freigabe; CSP ohne Inline-Skripte; Kamera/Mikrofon nur same-origin; externe LLM-Endpunkte nur mit ausdrücklicher, an die Base-URL gebundener Freigabe (`llm.external_consent` + `llm.external_consent_endpoint`, fail-closed in Stream-, Complete-, Listen- und Health-Pfaden; Admin-Freigabe standardmäßig aus). Optionaler OpenAI-kompatibler Provider inkl. IONOS AI Model Hub; lokale und externe Modelle teilen Persona, Gedächtnis, Profile, Stimme und Avatar, erhalten aber modusabhängige Prompts (kompakt lokal, reich extern).
- Keine Secrets in Logs oder im Admin-UI (nur `*_set`-Flags). GroqCloud-Schlüssel liegen ausschließlich in `data/secrets.json`; der Endpunkt ist fest auf `https://api.groq.com/openai/v1` gebunden und jede externe Nutzung (Chat, ASR, Modelle, Test) ist an Freigabe + Endpunktbindung + Schlüssel gebunden (fail-closed, Fallback auf lokal). Lokaler und externer/SMART-Pfad nutzen denselben `_build_messages`-Pfad, damit Profil-Emotion, Zuneigung und Anti-Schmeichel-Regeln in beiden Betriebsarten wirken.
