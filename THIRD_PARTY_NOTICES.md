# Third-Party Notices & Lizenzen

VISIBLE AI – Mateo ist ein lokales Integrationsprojekt. Es verwendet folgende Open-Source-Komponenten, Modelle und Dienste. Maßgeblich sind stets die Original-Lizenzen der Projekte.

## Server / Python
| Komponente | Version (installiert) | Lizenz | Verwendung |
|---|---|---|---|
| FastAPI | 0.168.1 | MIT | HTTP/WebSocket-API |
| Uvicorn (`uvicorn[standard]`) | 0.57.0 | BSD-3-Clause | ASGI-Server/TLS |
| Starlette | via FastAPI | BSD-3-Clause | ASGI, StaticFiles, Range-Responses |
| httpx | aktuell | BSD-3-Clause | LLM-/Wetter-/Recherche-Client |
| cryptography | aktuell | Apache-2.0 / BSD-3-Clause | X.509/TLS-Erzeugung |
| python-multipart | aktuell | Apache-2.0 | Uploads (Audio, Bild) |
| Pillow | 13.0.0 | MIT-CMU | Bildverarbeitung, Rig-Assets |
| NumPy | 2.4.6 | BSD-3-Clause | Audio/Signalverarbeitung |
| soundfile | aktuell | BSD-3-Clause | WAV-I/O |
| qrcode | aktuell | BSD-3-Clause | Pairing-QR |
| psutil | aktuell | BSD-3-Clause | Systemmonitoring |
| impacket | 0.12.0 | Apache-2.0 | nur Entwicklungs-/Diagnosewerkzeug (nicht Laufzeitabhängigkeit) |

## Spracherkennung
- **MLX Whisper** (`mlx-whisper` 0.4.3, MIT) + **Whisper small** (`mlx-community/whisper-small-mlx`, MIT; Modellgewichte von OpenAI, MIT) als schnelles Standard-ASR auf Apple Silicon; `whisper-large-v3-turbo` bleibt für Vergleichszwecke im Cache.
- **faster-whisper** (MIT) + **CTranslate2** (MIT) – Windows/Linux-ASR-Worker (im Windows-Paket, auf dem Mac nicht installiert).
- **Vosk** (`vosk`, Apache-2.0) + Modelle `vosk-model-small-de-0.15`, `vosk-model-small-es-0.42` (Alpha Cephei; Apache-2.0) – lokale Wake-Word-Erkennung.

## Sprachsynthese
- **Apple AVSpeechSynthesizer** – Systemstimme „Markus (Enhanced)“ (de-DE) auf macOS; Nutzung nur lokal auf dem Mac, keine Weitergabe der Stimme. Kein Open-Source-Bestandteil.
- **Piper TTS** (`piper-tts`, MIT; `rhasspy/piper-voices`, MIT) – Windows/Linux und spanische Sprache:
  - `de_DE-thorsten-high` / `-medium`: Thorsten-Voice, **CC0 1.0** (MODEL_CARD).
  - `de_DE-karlsson-low`: M-AILABS-Dataset, Lizenz im MODEL_CARD nicht explizit; nur Fallback, für kommerzielle Nutzung prüfen.
  - `es_ES-davefx-medium`: Piper-Voice-Repo (MIT), Sprecher-/Dataset-Lizenz im MODEL_CARD der Stimme prüfen (DaveFx / spanische Stimme).
  - `es_ES-sharvard-medium`: Piper-Voice-Repo (MIT), Dataset Sharvard; Lizenzhinweis der Stimme beachten.
  Details: `tmp/voice_test/LICENSES.md`.

## Stimme v2 (Sprachsynthese)
- **Qwen3-TTS** (`Qwen3-TTS-12Hz-1.7B-Base-4bit` als Laufzeitmodell, `Qwen3-TTS-12Hz-1.7B-Base-8bit` und `Qwen3-TTS-12Hz-1.7B-VoiceDesign-4bit` via `mlx-community`, Apache-2.0; Laufzeit `mlx-audio`, MIT) – lokale Sprachsynthese mit Voice-Cloning auf Apple Silicon (MLX).
- Die Referenzstimmen `assets/voices/mateo_v2/ref_de.wav` und `ref_es.wav` wurden lokal per VoiceDesign aus einer Beschreibung erzeugt; es wird keine reale Person geklont.

## Avatar v2 & neuronales Rendering
- **FLUX.2 klein 4B** (`mflux-community/flux2-klein-4b-mflux-q4`, Apache-2.0; Laufzeit `mflux`, Apache-2.0/MIT) – lokale, kostenlose Erzeugung der synthetischen Mateo-Fotos (Gesicht, Oberkörper, sitzend, stehend) und der Umgebungsebenen.
- **Apple Vision** (Systemframework, macOS 14+) – Freistellung der Charakterebene (Subject Lifting), nur lokal.
- **Compositing/Schatten** (`tools/compose_scene.py`) – getrennte Charakter- und Umgebungsebenen als PNG; kein externer Dienst.
- **Ampixa TalkingHead** (Apache-2.0; abgeleitet von Ditto-talkinghead, Apache-2.0; LivePortrait/S2G-MDDiffusion, MIT) – offline zur Erzeugung der Visem-/Trägerclips auf dem M3 verwendet (`tools/talkinghead-src`, `tools/render_rig_clips.py`), Laufzeit-Rig in `app/rig.py`/`web/rig.js`.
- **MediaPipe Face Landmarker** (Apache-2.0) – Landmarken/Blendshapes zur Ausrichtung der Clips.
- **OpenCV** (Apache-2.0) – Rig-Build (Gesichtsmaske, Blinzeln/Blick/Brauen) sowie optional als `opencv-python-headless` im Server für schnelles Frame-Warping im Server-Video (Fallback: Pillow).
- **StyleGAN2 / thispersondoesnotexist.com** („random-person.jpeg“) – synthetisches Basisfoto (keine reale Person beabsichtigt); Farb-Grading durch `tools/apply_mateo_grade.py`. Nutzungsbedingungen der Quelle vor Veröffentlichung prüfen.
- **Pollinations.ai (Sana)** – kostenlose Generierung der Szenen-Artworks (`assets/avatar/mateo/upper2.jpg`, `stand2.jpg`, `sit2.jpg`), keine Bezahlung/API-Key; Ergebnisse KI-generiert, Nutzungsbedingungen beachten. Wasserzeichen wurden lediglich am unteren Rand beschnitten.
- Hinweis: Alle Avatar-Bilder sind KI-generiert/synthetisch; sie stellen keine reale Person dar und dürfen nicht zur Täuschung über die KI-Natur von Mateo verwendet werden.

## Weitere Laufzeit-/Deployment-Komponenten
- **FFmpeg** (LGPL/GPL je nach Build; auf dem Mac via Homebrew) – Audio-Konvertierung und H.264/AAC-Encoding (VideoToolbox). Windows-Installer nutzt winget/Gyan.FFmpeg bzw. kopiert `ffmpeg.exe`.
- **WinSW 2.15.0** (MIT) – Windows-Dienst-Wrapper (`deploy/windows/bin/WinSW-x64.exe`, SHA256 geprüft).
- **Playwright** (Apache-2.0) – nur für Tests/Screenshots (nicht Laufzeit).
- **esprima** (BSD-2-Clause) – nur Syntaxprüfung in der Entwicklung.

## Lokale Modelle (nicht mitgeliefert)
- **LM Studio** mit `nvidia-nemotron-3.5-bolt-e4b-mlx` (NVIDIA Nemotron-Lizenz/Modellkarte beachten), optional `gemma-4-12b-it-mlx` (Gemma Terms of Use), `ministral-3-14b-instruct-2512`, `mimo-v2.6-distill-qwen-9b-optiq`, `qwen3-vl-4b-instruct-mlx` (Apache-2.0).
- **Ollama** mit `qwen3.5:4b-q4_K_M`, `mimo-v2.6:9b-q4_K_M`, `nomic-embed-text` (jeweilige Modelllizenzen).
- **Externe Endpunkte** (OpenAI-kompatibel) sind optional und standardmäßig deaktiviert; kostenpflichtige Dienste wurden nicht aktiviert.

## Externe Datenquellen zur Laufzeit (nur auf Anfrage, kostenlos, kein API-Key)
- Open-Meteo (Wetterdaten; CC BY 4.0, Quellenangabe im UI/Text).
- Wikipedia/Wikimedia REST API (CC BY-SA; Quellenlink in der Antwort).
- Google News RSS (nur persönliche, nicht-kommerzielle Nutzung; Titel/Links als Quellen).
- DuckDuckGo Instant Answer API (Attribution beachten).

## Haftungshinweis
Dieses Projekt ist kein Medizinprodukt und nicht für Patientendaten bestimmt. Die Nutzung erfolgt auf eigenes Risiko; externe Dienste und Modelllizenzen können sich ändern.
