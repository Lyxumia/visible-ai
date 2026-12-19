# MATEO SERVER – Windows-Migration und 24/7-Betrieb

Stand: 16.12.2026 (Nachtrag V5.5/Emotionen, v22, Tailscale-Hostname-Übernahme) · Branch `opencode/dev` · Ausgangs-Commit der Windows-Optimierung: `9c95cfb`
(aufbauend auf `c76ed35` und `43184e6`). Der lokale Mac-Dienst ist deaktiviert; der Mac dient nur noch als Admin-App.

> **Wichtiger Hinweis vom 16.12.2026:** Der Windows-Node hat per `tailscale set --hostname=macbook-air-von-marco` den früheren MagicDNS-Namen des Mac-Nodes übernommen; der Mac-Node heißt jetzt `macbook-air-von-marco-mac`. Grund: Die bestehende iPhone-PWA war auf die Mac-Origin `https://macbook-air-von-marco.tail3f381d.ts.net:8443/` installiert. Nach Abschaltung des lokalen Mac-Dienstes lief diese Origin ins Leere (Tailscale Serve auf dem Mac lieferte 502). Mit der Namensübernahme erreicht die unveränderte PWA-Origin jetzt direkt den Windows-Server; Pairing-Cookie und Geräte-Token-Hash bleiben gültig, eine Neuinstallation/Neukopplung ist nicht nötig. Der frühere Windows-Name `win-v6vfs34g5f3.tail3f381d.ts.net` ist nicht mehr aktiv – bitte überall die neue Adresse verwenden. Details: `docs/TESTBERICHT.md` Abschnitt 23.

## 1. Zugang

| Zugang | Adresse / Befehl |
|---|---|
| **Primär-URL (iPhone/iPad/Tailscale, vertrauenswürdiges HTTPS)** | `https://macbook-air-von-marco.tail3f381d.ts.net:8443/` |
| **Admin-Konsole** | `https://macbook-air-von-marco.tail3f381d.ts.net:8443/admin` (Admin-Token: `C:\Program Files\VisibleAI\data\secrets.json` → `admin_token`, geheim) |
| **CA-Zertifikat (nur für LAN/Direktzugriff nötig)** | `https://macbook-air-von-marco.tail3f381d.ts.net:8443/ca.crt` (dieselbe Visible-AI-CA wie auf dem Mac) |
| **LAN (nur im Heimnetz, CA nötig)** | `https://192.168.2.250:8443/` (Serverzertifikat der Visible-AI-CA; SAN enthält LAN-IP, `127.0.0.1`, Tailscale-IP/IPv6 und lokale Hostnamen) |
| **Tailscale-IP** | `100.69.82.56` – Port 8443 auf der Tailscale-IP wird von **Tailscale Serve** belegt (vertrauenswürdiges Zertifikat nur mit SNI `macbook-air-von-marco.tail3f381d.ts.net`, daher immer die Primär-URL verwenden) |
| **SSH vom Entwicklungs-Mac** | `ssh -i ~/.ssh/mateo_server -o IdentitiesOnly=yes -o BatchMode=yes marco@100.69.82.56` |
| **Dienste / Logs** | `C:\ProgramData\VisibleAI\Logs\` (`WinSW.out.log`, `WinSW.err.log`, `Watchdog.log`, `Backup.log`) und `C:\Program Files\VisibleAI\data\logs\` |

**HTTPS über Tailscale:** `tailscale serve --bg --https=8443 https+insecure://127.0.0.1:8443` stellt die Mateo-App
tailnet-only unter dem MagicDNS-Namen mit einem von Tailscale ausgestellten, öffentlich vertrauenswürdigen
Zertifikat bereit (kein Funnel, Port 443 bleibt unberührt). Auf dem iPhone/iPad genügt daher die installierte
Tailscale-App – **keine CA-Installation nötig**. Die App richtet Serve beim Start selbst ein und prüft den Status.

**iPhone/iPad koppeln:** Primär-URL in Safari öffnen → in der Admin-Konsole unter „Übersicht“ einen frischen
Pairing-Code/QR erzeugen (15 min gültig, einmalig) → QR scannen oder `…:8443/#p=<CODE>` öffnen → „Zum
Home-Bildschirm“. Die bestehende iPhone-PWA auf der früheren Mac-Tailscale-Origin bleibt durch die Namensübernahme
an den Windows-Server gekoppelt (gleicher Origin, migrierter Device-Token-Hash); nur neue Geräte oder ein Wechsel
auf eine andere Origin benötigen eine Neukopplung.

## 2. Hardware und Ist-Stand

| Merkmal | Wert |
|---|---|
| Hostname | `WIN-V6VFS34G5F3` (Windows 11 Pro, Build 26300) |
| CPU | Intel Celeron N5105, 4 Kerne / 4 Threads, 2,0 GHz (Tremont, **kein AVX/AVX2, nur SSE4.2**) |
| RAM | 16 GB DDR4-2667, **ein Modul (Single-Channel, Kanal B)**, 15,8 GiB nutzbar |
| GPU | Intel UHD Graphics Gen11 (Jasper Lake, 24 EU, Treiber 31.0.101.2140) – Vulkan vorhanden, aber für LLM langsamer als CPU |
| Systemplatte | 512 GB SSD (C:), ~355–390 GB frei |
| Datenplatte | Seagate Expansion Desk 6 TB (D:), ~5 TB frei |
| Netzwerk | WLAN Realtek 8821CE (433 Mbit/s), LAN-IP 192.168.2.250; Tailscale 100.69.82.56; MagicDNS `macbook-air-von-marco.tail3f381d.ts.net` (Windows-Node, ehemaliger Mac-Name; Mac-Node `macbook-air-von-marco-mac`) |
| Bestehende Anwendungen | Jellyfin (8096), Spooky2/SMB-Freigabe/Mosquitto/Chrome Remote Desktop u. a. **unangetastet**; Defender aktiv |

**Wichtige Umgebungslast:** Auf dem PC laufen weiterhin bestehende Anwendungen. Der vorhandene
Spooky2-Wächter startet jede Minute kurz einen `node.exe`-Prozess (Spitzen ~94 % eines Kerns, teils ~1 Kern
dauerhaft), Chrome Remote Desktop und Defender erzeugen weitere Last. Das reduziert die für LLM/ASR/TTS
verfügbaren Kerne deutlich; die Werte wurden daher sowohl isoliert (ruhender Server) als auch unter dieser
realen Last erhoben.

## 3. Windows-Konfiguration

- **Energie:** Schema „Höchstleistung“; Standby und Ruhezustand im Netzbetrieb `0` (nie); Monitor-Aus nach
  **10 Minuten** erlaubt; Festplatten-Timeout `0`; Prozessor min/max `100 %`; WLAN-/Ethernet-Energiesparen per
  `PnPCapabilities=24` und WMI (`MSPower_DeviceEnable=False` für WLAN) deaktiviert. Kein Standby-Risiko.
- **Autostart ohne Anmeldung:** Dienste `VisibleAI`, `OllamaMateo`, `Tailscale` und `sshd` stehen auf
  `Automatic`. Tailscale wurde mit `tailscale set --unattended` auf `ForceDaemon=true` gesetzt (läuft auch
  nach Abmeldung weiter). Der Server startet nach einem Neustart ohne angemeldeten Benutzer.
- **SSH-Härtung:** nur Public-Key (`PasswordAuthentication no`, `KbdInteractiveAuthentication no`,
  `PermitRootLogin no`, `AllowUsers marco`, `MaxAuthTries 3`, kein Agent-/TCP-/X11-Forwarding, kein Tunnel).
  `C:\ProgramData\ssh\administrators_authorized_keys` wurde von eingefügten PowerShell-Zeilen bereinigt und
  enthält nur den Schlüssel `MATEO SERVER`. Firewall: neue Regel **`VisibleAI SSH (nur Entwicklungs-Mac)`**
  erlaubt TCP 22 ausschließlich von `100.125.113.87` (Tailscale-IPv4 des Macs); die breite Standardregel
  `OpenSSH SSH Server Preview (sshd)` ist deaktiviert. Passwort-Login wurde praktisch als abgewiesen getestet.
- **Firewall:** `Visible AI (Mateo) HTTPS 8443` (TCP 8443 eingehend, Profile Privat/Domain, öffentlich nicht
  freigegeben); keine Portweiterleitung ins Internet.
- **Dienste:**
  - `VisibleAI` (WinSW 2.15.0, LocalSystem, Automatic, Recovery 5/10/30 s): startet
    `C:\Program Files\VisibleAI\.venv\Scripts\python.exe -m app.main`; Env u. a. `VISIBLE_DATA`,
    `VISIBLE_ASR_BACKEND=faster-whisper`, `VISIBLE_FW_MODEL=tiny`, `VISIBLE_FW_THREADS=4`,
    `VISIBLE_FW_PROMPT=…`, `HF_HOME=C:\ProgramData\VisibleAI\hf-cache`.
  - `OllamaMateo` (WinSW, LocalSystem, Automatic): `C:\Program Files\Ollama\ollama.exe serve` (Ollama
    0.40.22), `OLLAMA_HOST=127.0.0.1:11434`, `OLLAMA_MODELS=C:\ProgramData\Ollama\models`,
    `OLLAMA_KEEP_ALIVE=-1`, `OLLAMA_NUM_PARALLEL=1`, `OLLAMA_MAX_LOADED_MODELS=1`,
    `OLLAMA_CONTEXT_LENGTH=4096`, `OLLAMA_FLASH_ATTENTION=1`.
  - Aufgaben `\VisibleAI\Watchdog` (alle 5 min, SYSTEM) und `\VisibleAI\Backup` (täglich 03:30, SYSTEM,
    14 Tage Aufbewahrung, Kopie auf D: falls erkannt).
- **Laufzeiten:** Python 3.11.9 (`C:\Python311`, eigenes venv unter `C:\Program Files\VisibleAI\.venv`),
  FFmpeg 9.1 essentials (`C:\Program Files\VisibleAI\bin`, Encoder `h264_qsv`, `h264_nvenc`, `h264_amf`,
  `libx264`), Ollama 0.40.22 (`C:\Program Files\Ollama`), Tailscale, OpenSSH.

## 4. Datenmigration und Erhalt

Aus dem Mac-Datenstand (`data/`) wurden per SQLite-Backup und Kopie übernommen:
`visible.db` (2 Profile Marco/Niels, 47 Nachrichten, 88 Vokabeln, Lernfortschritt, 7 Altgeräte,
0 Erinnerungen/0 Gedächtniseinträge zum Migrationszeitpunkt), `secrets.json` (Admin-Token, Media-Secret,
Pairing-Salt unverändert) und die bestehende CA (`ca.crt`/`ca.key`). Das Serverzertifikat wurde mit derselben
CA für die neuen SANs neu ausgestellt (`win-v6vfs34g5f3.tail3f381d.ts.net`, `100.69.82.56`, `192.168.2.250`,
`127.0.0.1`, `WIN-V6VFS34G5F3.local`, `localhost`, `visible-ai.local`, IPv6-Tailscale). Die bereits auf dem
iPhone vertrauenswürdige Visible-AI-CA bleibt damit gültig.

Konfiguration (`data\config.json`) wurde aus dem Mac-Stand übernommen (Persönlichkeit/Systemprompt,
Stilregeln, Begrüßung, Garderobe, Spanisch-Lehrer, Profile, Anzeige, Wake, Client-Defaults) und nur für
Windows angepasst: `server.host=0.0.0.0`, `llm.provider=ollama`, `llm.base_url=http://127.0.0.1:11434/v1`,
`llm.model=qwen2.5:1.5b-instruct-q8_0`, `temperature=0.7`, `presence/frequency_penalty=0.3/0.2`,
`max_tokens=220`, `timeout=180`, `auto_start_lmstudio=false`, `personality.voice=piper:de_DE-thorsten-medium`,
`voice_es=piper:es_ES-davefx-medium`, `voice_qwen=false`, `memory.llm_extract=false` (schont die CPU;
explizites „Merke dir …“ bleibt aktiv), `tailscale_serve_url` gesetzt.

**Gesicht, Stimme, Animationen:** Die kompletten Web-Assets (Rig-Atlanten aller 11 Perspektiven/Looks,
Gesicht, Outfits, Icons, Admin/PWA) wurden unverändert übernommen; auf dem iPhone rendert weiterhin das
Client-Rig (Canvas/WebAudio) mit derselben Optik, Lippensynchronisation und Gestik wie auf dem Mac.
Server-Video bleibt als Option verfügbar (QSV/libx264 getestet).

## 5. KI-Backends: Auswahl, MLX-Ersatz und praktischer Vergleich

MLX ist macOS/Apple-Silicon-only und wurde durch lokale, kostenlose Windows-Backends ersetzt:

| Aufgabe | Mac (unverändert) | MATEO SERVER (Windows) |
|---|---|---|
| LLM | LM Studio / Nemotron MLX | **Ollama (llama.cpp CPU SSE4.2)**, `qwen2.5:1.5b-instruct-q8_0` |
| ASR | MLX Whisper small | **faster-whisper / CTranslate2 int8**, `tiny`, 4 Threads, deutscher Initial-Prompt |
| TTS | Qwen3-TTS 1.7B MLX (Clone) | **Piper ONNX**, `de_DE-thorsten-medium` + `es_ES-davefx-medium` |
| Wake | VAD + Whisper | VAD + faster-whisper (deutscher Prompt), gecachte Begrüßungen |
| Vision | Qwen3-VL MLX (deaktiviert) | nicht portiert, deaktiviert (ehrliche Meldung) |

### 5.1 LLM-Vergleich (Ollama 0.40.22, CPU 4 Threads, 4096 Kontext, Systemprompt ~690 Tokens)

Gemessen auf dem N5105 ohne AVX2; „kalt“ = kompletter Systemprompt-Prefill, „warm“ = Prefix-Cache + neue
Frage (ca. 40 Ausgabe-Tokens). Q4_K_M ist auf SSE4.2 deutlich langsamer als Q8_0 (teure Dequantisierung).

| Modell | Größe | Prefill kalt | Decode | Warm: 1. Satz / 40 Tok. | Bewertung |
|---|---|---|---|---|---|
| `qwen3.5:4b-q4_K_M` | 3,3 GB | 2,4 tok/s | – | – | unbrauchbar (Kaltprefill > 4 min) |
| `qwen3.5:2b-q4_K_M` | 1,9 GB | 6,0 tok/s | 2,9 tok/s | – | zu langsam |
| `qwen3.5:2b-q8_0` | 2,7 GB | 11,7 tok/s | 4,0 tok/s | – | zu langsam |
| `qwen3.5:0.8b-q8_0` (`think=false`) | 1,0 GB | **28,4 tok/s** | **7,5 tok/s** | **3,4 s / 8,5 s** | schnellster Kandidat, aber Qualität schwach (Emojis, wirre Sätze) |
| `gemma3:1b-it-q8_0` | 1,1 GB | 23,1 tok/s | 6,7 tok/s | 3,0–3,5 s / 7,7 s | schnell, antwortet aber überwiegend Spanisch |
| `gemma3:1b-it-q4_K_M` | 0,8 GB | 6,5 tok/s | 3,7 tok/s | – | Q4-Bremse |
| **`qwen2.5:1.5b-instruct-q8_0`** | 1,6 GB | 12,6 tok/s | 4,3 tok/s | **4,4 s / 12,4–13,3 s** | **gewählt**: bestes Deutsch/Charakter-Verhältnis, brauchbare Latenz |
| `qwen2.5:3b-instruct-q8_0` | 3,3 GB | 5,9 tok/s | 2,2 tok/s | 8,0 s / 25 s | zu langsam |
| `qwen3:1.7b-q8_0` (`think=false`) | 2,2 GB | 8,4 tok/s | 3,0 tok/s | 15,9 s / 19,5 s | Denkmodus/Trägheit |
| `llama3.2:3b-instruct-q8_0` | 3,4 GB | 5,9 tok/s | 2,0 tok/s | 23 s (1. Satz) | zu langsam |
| `llama3.2:1b-instruct-q8_0` | 1,3 GB | 17,6 tok/s | 5,0 tok/s | – | Spanisch/Qualität |

**Verworfene Alternativen (praktisch gemessen):**
- **Intel-iGPU per Vulkan** (`OLLAMA_IGPU_ENABLE=1`): `gemma3:1b` 1,2 tok/s Prefill / 3,1 tok/s Decode –
  deutlich langsamer als CPU, wieder verworfen.
- **OpenVINO 2026.5.1 / `Qwen2.5-1.5B-Instruct-int4-ov`:** CPU-Plugin scheitert (brgemm/PagedAttention auf
  Tremont), GPU-Plugin liefert 688+40 Tokens in 30,8 s (~30 tok/s Prefill, ~5 tok/s Decode), antwortete auf
  Englisch und bringt gegenüber Ollama + Prefix-Cache keinen Decode-Vorteil. Kein neuer Stack integriert.

**Nachtrag V5.3 (16.12.2026, reproduzierbare Backend-/Modellrunde auf demselben Host):**
- **Ollama (CPU, ggml-cpu-sse42) vs. llama.cpp direkt (Build 12977, geladene `ggml-cpu-sse42.dll`, identischem `qwen2.5:1.5b-instruct-q8_0`-GGUF):** bei identischem 1671-Zeichen-Prompt und 4 DE/ES-Turns (3 DE, 1 ES) Median-TTFT **2.310 ms vs. 2.219 ms**, Decode **5,28 vs. 5,46 tok/s**, WorkingSet **1.783 vs. 1.802 MB**, CPU **92 % vs. 95 %** der 4 Kerne. Der direkte llama.cpp-Pfad ist nur ~4 % schneller und bleibt wegen des doppelten Stacks nicht integriert.
- **Weitere kleine Modelle mit derselben Methodik:** `qwen3.5:0.8b-q8_0` (Median-TTFT 2,82 s, ~10 tok/s, WorkingSet ~1,18 GB) und `qwen3:0.6b-q8_0` (Median-TTFT 3,73 s, ~7,1 tok/s, ~1,14 GB) sind zwar teils schneller im Decode, liefern aber Emojis, wirre Sätze und falsche Sprache; `qwen2.5:1.5b-q4_K_M` ist auf SSE4.2 mit 3,96 s TTFT / 3,89 tok/s sogar langsamer als Q8_0. **Entscheidung unverändert:** `qwen2.5:1.5b-instruct-q8_0` über Ollama/CPU-SSE4.2. Vollständige Rohwerte/Antworten: `docs/model_backend_bench_v53.json`, Skripte `tools/bench_windows_llm.py`, `tools/bench_windows_sampler.ps1`, `tools/bench_windows_backend.ps1`.

**Umgesetzte Latenzmaßnahmen für den CPU-Betrieb:**
1. Statischer Systemprompt byte-identisch, volatiler Kontext nur in der letzten User-Nachricht (war bereits so);
   `build_static_system_prompt()` herausgelöst.
2. **Prompt-Prefix-Cache-Warmup beim Dienststart** (`llm.warmup_cache`): lädt das Modell und befüllt den
   Systemprompt-Prefix im Hintergrund (erster Lauf nach Neustart ~114 s bei kaltem Ollama-Modell, danach
   1–2 s, wenn Modell/Cache bereits warm sind). Ein echter Turn bricht diesen Warmup nicht mehr ab, sondern
   reiht sich dahinter ein und nutzt den gecachten Prefix.
3. Keep-Warm-Ping nach Antworten sendet jetzt den Systemprompt mit (nur noch für lokale Provider inkl.
   Ollama); bei LM Studio unverändert.
4. Kontext-Header gekürzt („Letzte Antwort nicht wiederholen“ 140 → 80 Zeichen ≈ 15 Tokens ≈ 1–2 s pro Turn).
5. `OLLAMA_KEEP_ALIVE=-1` (Modell bleibt geladen), `NUM_PARALLEL=1` (keine Konkurrenz um RAM/Kerne).
6. `OLLAMA_FLASH_ATTENTION=1`, 4096 Kontext.
7. Antwortlänge `max_tokens=220`; erste sprechbare Klausel wird wie bisher früh geschnitten.

### 5.2 ASR-Vergleich (faster-whisper, int8, 4 Threads, 8 deutsche/spanische Testclips 3–4 s)

| Modell | Median | Genauigkeit | Bewertung |
|---|---|---|---|
| `small` | 14,6 s | sehr gut | auf N5105 unbrauchbar |
| `base` | 4,55 s | gut (kleine Fehler) | zu langsam |
| **`tiny` + Prompt** | **2,2 s** (fixe Sprache), ~4,2 s bei Auto-Erkennung | mit Prompt alle deutschen Sätze korrekt | **gewählt** (`VISIBLE_FW_MODEL=tiny`) |
| Vosk small de | 1,17 s | klein, keine Interpunktion | nur Wake-Alternative, nicht für Dialog |

`VISIBLE_FW_PROMPT="Mateo. Hey, wie geht es dir heute? Spanisch."` behebt typische tiny-Fehler
(„Helge“→„Hey“, „Spannisch“→„Spanisch“), auch bei automatischer Spracherkennung (Spanisch wird weiter als
`es` erkannt). `VISIBLE_FW_THREADS=4`, VAD-Filter aktiv. Die Sprachumschaltung `auto` kostet auf der CPU
zusätzlich ~2 s (zweiter Encoder-Durchlauf); bei fest `de` sind ~2,2 s realistisch.

### 5.3 TTS-Vergleich (Piper ONNX, CPU)

| Stimme | Synthese 3,8–4,2 s Audio | RTF | Bewertung |
|---|---|---|---|
| `de_DE-thorsten-high` | 7,7–9,6 s | 1,8–2,5 | auf N5105 unbrauchbar |
| **`de_DE-thorsten-medium`** | **0,96 s** | **0,24** | **gewählt** (gleiche Thorsten-Stimme, gut verständlich) |
| `de_DE-karlsson-low` | 0,84 s | 0,19 | schneller, aber 16 kHz/geringere Qualität |
| **`es_ES-davefx-medium`** | **0,83 s** | **0,24** | **gewählt** |

`_piper_model("de")` bevorzugt auf Nicht-macOS jetzt `thorsten-medium` vor `thorsten-high` (Mac unverändert);
Override per `VISIBLE_PIPER_DE_MODEL`.

### 5.4 Server-Video

FFmpeg-Encoder `h264_qsv` (Intel Quick Sync) funktioniert praktisch (2-s-Testclip 1024×1024: QSV 1,27 s inkl.
Initialisierung, `libx264 -preset veryfast` 0,72 s). Standard auf iPhone/iPad bleibt der Client-Rig-Modus
(`auto`), Server-Video ist optional.

## 6. Latenz-, Funktions- und Ressourcenmessungen (MATEO SERVER)

Alle Messungen am 15.12.2026 auf dem MATEO SERVER (Celeron N5105, 16 GB, Windows 11) mit der
produktiven Konfiguration (`qwen2.5:1.5b-instruct-q8_0`, faster-whisper `tiny`, Piper `thorsten-medium` /
`davefx-medium`) und aktiven Bestandsanwendungen im Hintergrund.

### 6.1 Funktionstest (isolierte Instanz, Port 9443, frischer Datenstand)

`tests/acceptance_suite.py` (Windows-venv, `VISIBLE_ACCEPTANCE_DATA=C:\Temp\mateo-acc\data`,
`VISIBLE_ACCEPTANCE_RESTART_CMD` auf die isolierte Instanz): **43/43 bestanden, 0 fehlgeschlagen,
0 übersprungen** (Log: `docs/acceptance-windows.txt`). Enthalten u. a.:
HTTPS/TLS, Admin-Auth, Pairing/Einmaligkeit, Geräte-WS, Client-Antwort mit Timeline/Emotion/Audio,
signierte Medien, Barge-in, Bildpfad-Hinweis, Spanischlehrer + Piper `es_ES-davefx`, Spaced Repetition,
Einkaufsliste, Aufgabe, Timer-Push + Sprachansage, Wetter, Internetrecherche, Szenen-/Darstellungswechsel,
Profilwechsel, Gedächtnistrennung, Privatmodus, **Wake Word „Hola Mateo“** (lokal, Erkennung 2,4 s nach
Audioende auf der CPU), **Server-Video** (`h264_qsv`, 8,5 s Render für 0,78-s-Clip, gültiges H.264/AAC-MP4
1024×1024@25), simuliertes Wake, Reconnect, Widerruf, Admin-Endpunkte, Dienst-Neustart mit Erhalt von
Gedächtnis und Lernfortschritt. (Zwei anfangs fehlgeschlagene Checks waren reine Test-Timing-Probleme auf
langsamer CPU bzw. ein durch die Vorgeschichte aufgeblähter Prompt; Test entsprechend robust gemacht –
der Wake-Check wartet auf die verspätete Verifikation, der Server-Video-Check nutzt eine leere
Privatsitzung.)

### 6.2 Latenz `tools/bench_latency.py` (8 DE/ES-Clips, 2 Warmups, Client-Modus)

Isolierte Windows-Instanz, frische Daten, 480 ms VAD + 70 ms Client-Dekodierung, Ergebnis
`docs/latency_windows.json`:

| Kennzahl | Median | p95 | Min | Max | Mittel |
|---|---|---|---|---|---|
| **Ende Sprache → erster hörbarer Ton** | **25,95 s** | **45,00 s** | 23,52 s | 45,00 s | 31,12 s |
| Ende Sprache → erster Chunk | 25,88 s | 44,93 s | 23,45 s | 44,93 s | 31,05 s |
| Server Text gesendet → erster Chunk (LLM+TTS) | 20,49 s | 39,84 s | 18,03 s | 39,84 s | 25,77 s |
| ASR (`/api/transcribe`, language=auto) | 4,81 s | 4,93 s | 4,61 s | 4,93 s | 4,80 s |
| davon ASR-Worker | 4,68 s | 4,78 s | 4,46 s | 4,78 s | 4,65 s |

Die ersten TTS-Chunks benötigten 1,75–3,97 s (Piper medium unter CPU-Konkurrenz durch das parallel
dekodierende LLM). Zwei Ausreißer (Server 38,4 s / 39,8 s) entstehen, wenn der Kontext nach mehreren
Turns größer wird bzw. Bestandsanwendungen Kerne belegen; die besten Turns lagen bei 18,0–18,3 s
Serverzeit. Der ASR-Anteil von ~4,8 s enthält die automatische Spracherkennung (zweiter Encoder-Durchlauf);
mit fester Sprache `de` wurden im Einzeltest 2,2 s gemessen.

### 6.3 Remote-Pfad über Tailscale Serve (Produktion, vom Mac)

`tmp/remote_smoke.py` gegen `https://win-v6vfs34g5f3.tail3f381d.ts.net:8443` (vertrauenswürdiges TLS,
Pairing, Privatmodus, WebSocket, `/api/transcribe` mit echtem deutschem Clip):

- Privatmodus-Kommando (direkte Antwort): erster Chunk 1,6 s.
- Text-Turn: erster Chunk **16,5 s**, gesamt 20,0 s (3 Chunks, Piper DE, Audio inline).
- Sprach-Turn: `/api/transcribe` 4,58 s (HTTP 4,87 s), Transkript korrekt („Kannst du mir ein paar Wörter
  auf Spanisch beibringen?“), erster Chunk **15,4 s**, gesamt 60,7 s (5 Chunks / 129 Tokens; lange Antwort
  bei ~2,8 Tokens/s Decode).
- Folgefrage ohne erneutes Wake: erster Chunk **16,7 s**, gesamt 27,0 s.
- Spanisch-Turn: Piper `es` + `de` Spans, Audio/Basis64 vorhanden; ein früherer Lauf zeigte auch die
  Spanisch-Begrüßung mit `es`-Stimme.
- **Warmzustand:** Nach einem Dienststart mit bereits geladenem Modell/Cache war das Prompt-Priming in
  1,1–3,0 s fertig; bei kaltem Ollama-Modell (Modell entladen) dauert das Priming **114–122 s**.
- **Netzwerk:** Tailscale-Ping Mac↔Server ~20–40 ms (über WLAN/Direct), HTTP-Antworten über Serve im
  gleichen Bereich; die Latenz wird von CPU dominiert, nicht vom Netz.

**Ehrliche Einordnung:** Auf dem Celeron N5105 (kein AVX2, Single-Channel-RAM) ist das ursprüngliche
Latenzziel (erster Ton 1–2 s, Antwortstart 2–3 s) nicht erreichbar. Realistisch sind mit dem gewählten
1,5B-Q8-Modell **15–21 s bis zum ersten hörbaren Ton** im warmen Cache (Ausreißer bis ~40 s unter Last;
kalter Start ~2 min). Die Hauptursachen: Prompt-Prefill ~100 neuer Tokens pro Turn bei 9–10 Tokens/s,
Decode 2,7–4,3 Tokens/s, ASR 4,8 s (auto) bzw. 2,2 s (de fix), TTS ~1–4 s unter Last sowie
CPU-Konkurrenz durch bestehende Anwendungen (Spooky2-Wächter startet jede Minute einen Node-Prozess mit
~94 % eines Kerns, Chrome Remote Desktop, Defender). Schnellere Alternativmodelle (`gemma3:1b-q8`,
`qwen3.5:0.8b-q8`) sind ~2× schneller, aber qualitativ schlechter (siehe 5.1) und wären nur eine
`config.json`-Änderung.

### 6.4 Ressourcenverbrauch (Produktion, im Leerlauf, Modell geladen)

- **RAM:** 7,65 GB von 15,8 GB belegt (47,2 %) inkl. Windows, Defender, Jellyfin, Spooky2, Remote Desktop
  und MATEO-Stack. Davon MATEO/Ollama: `llama-server` 2,06 GB WorkingSet (2,14 GB privat), ASR-Worker
  0,17 GB (0,89 GB privat), Piper-Worker 0,28 GB (0,48 GB privat), App-Prozess 0,08 GB, `ollama.exe`
  0,03 GB – zusammen ~2,6 GB WorkingSet / ~3,7 GB privat.
- **CPU im Leerlauf:** MATEO-Prozesse ~0–1 %; Systemgesamtlast ~122 % von 400 % (4 Kerne), dominiert von
  einem periodischen `node.exe` des bestehenden Spooky2-Wächters (~97 % eines Kerns), Defender (~7 %),
  Chrome Remote Desktop (~8 %), System.
- **Modell:** `qwen2.5:1.5b-instruct-q8_0`, 1,83 GB, 4096 Kontext, 0 B VRAM (CPU), `OLLAMA_KEEP_ALIVE=-1`.
- **Speicher:** C: 381 GB frei von 512 GB; D: 5,44 TB frei von 6,0 TB.
- **Dienste:** `VisibleAI`, `OllamaMateo`, `Tailscale`, `sshd` laufen (Automatic); Watchdog-Task
  erfolgreich getestet; **Backup-Task** getestet: ZIP (28 KB, SQLite-`quick_check=ok`, Config/Secrets/CA)
  lokal unter `C:\ProgramData\VisibleAI\Backups\visible-ai-20261215-213156.zip` und auf
  `D:\VISIBLE_AI\Backups\` erstellt. Dabei wurde ein Windows-PowerShell-5.1-Bug in `Backup.ps1`
  (`Compress-Archive` lehnt `.part`-Endung ab) gefunden und behoben (temporäre Datei `.part.zip`).

## 7. Abnahme, Grenzen und offene Punkte

- **Technisch nachgewiesen:** Dienststart, HTTPS über Tailscale Serve, Admin-API, Profile/DB-Migration,
  Tailscale-Serve-Persistenz, SSH-Härtung, Watchdog/Backup (inkl. behobenem PowerShell-5.1-Bug in `Backup.ps1`),
  Ollama/ASR/TTS-Funktion, WebSocket-Dialoge über die Tailscale-Adresse (Text, Sprache via `/api/transcribe`,
  Folgefrage, Spanisch), isolierte Akzeptanz **43/43** und Latenzmessung, s. Abschnitt 6.
- **Hardwarebedingte Grenzen:** kein AVX2, 4 schwache Kerne, Single-Channel-RAM. Ergebnis: nur kleine Modelle
  in Q8 laufen akzeptabel; das ursprüngliche Latenzziel „erster Ton 1–2 s / Antwortstart 2–3 s“ ist auf dieser
  Hardware nicht erreichbar. Kalter LLM-Prefill dauert ~1–2 min; deshalb ist der Start-Warmup wichtig.
  Konkurrierende Bestandsanwendungen (Spooky2-Wächter/Node, Chrome Remote Desktop, Defender) verschlechtern
  die Latenz zusätzlich und wurden auftragsgemäß nicht verändert.
- **Modellqualität:** 1,5B-Modell ist deutlich schwächer als das Mac-Nemotron/Qwen; gelegentlich spanische
  Einlagen, Emojis oder unbeholfene Formulierungen. `qwen3.5:0.8b-q8` / `gemma3:1b-q8` sind schneller, aber
  qualitativ schlechter (siehe Tabelle); Wechsel wäre eine reine `config.json`-Änderung (`llm.model`).
- **Vision:** auf Windows nicht verfügbar (MLX-Modell nicht portiert); Admin kann optional ein lokales
  OpenAI-kompatibles Vision-Modell eintragen.
- **Kaltstart-Neustarttest:** Wegen parallel laufender Entwicklungsarbeit auf demselben Server wurde kein Reboot
  erzwungen. Dienste (`VisibleAI`, `OllamaMateo`, `Tailscale`, `sshd`) sind auf Automatic gesetzt, Tailscale
  steht auf `ForceDaemon=true`; der Autostart ohne Benutzeranmeldung ist damit konfiguriert, aber nicht durch
  einen realen Neustart mit abgemeldetem Benutzer bestätigt.
- **Echtes iPhone 13 über Mobilfunk bei ausgeschaltetem Mac:** In dieser Umgebung nicht fernsteuerbar. Die
  Tailscale-Peers `iphone-13`/`iphone181` sind im Tailnet online; die Tailscale-Serve-URL ist auch aus dem
  Mobilfunknetz erreichbar, sobald Tailscale auf dem iPhone aktiv ist. Die Geräteabnahme (Pairing,
  Mikrofonfreigabe, Audioausgabe, Echo/Barge-in, tatsächliche Latenz auf dem iPhone) muss einmalig am echten
  iPhone erfolgen – sie wird hier nicht als erledigt beansprucht. Der Mac-Dienst bleibt bis dahin unverändert
  in Betrieb.
- **Keine Cloud, keine Kosten:** Alle Backends, Modelle und Dienste sind lokal und kostenlos (Ollama,
  faster-whisper, Piper, Tailscale Serve ohne Funnel).

## 8. Nachtrag V5.4 (16.12.2026): Sprachpipeline, Keep-Alive, Produktionsstand v21

- **Ausgangslage (v20, 30 Runden, isolierte Testinstanz, frisches `VISIBLE_DATA`, echtes Chromium 390×844, synthetischer MediaStream mit 30 Piper-Fragen DE/ES):** EOS → erster geplanter Audiopuffer Median **10.571,5 ms** (p95 14.726 / Max 24.913); Breakdown EOS→RecStop 521 ms, ASR 1.848 ms, User-Text→Chunk 7.164,5 ms, Chunk→Audio 1.007 ms (1,0 s Pre-Roll); 1 geplanter Audio-Gap (251 ms), 1 Rig-Gap, Drift 0 ms. Piper-WAV-Audit: 62 Chunks, Lead-Stille 244,8 ms, Trail-Stille 208 ms, 32 Chunk-Grenzen mit 13,24 s toter Luft (Median 429 ms, Max 544 ms).
- **Änderungen (Runtime-Commit `c105ea6`):** `_trim_edge_silence_wav` (20 ms Lead/30 ms Trail/5 ms Fade), `tts_tempo=1.75` (ruhigere Sprechweise, gleiche Stimme/Tonhöhe, konfigurierbar), ausgewogene Piper-Chunks (32–42 / Folge 28–44 mit `prev_len`, keine Wortzerschneidung bei Streaming-Teilstücken), minimaler dynamischer Prompt-Header/adaptive Sprachdirektive, Wake-Greeting aus LLM-History gefiltert, `keep_alive`-Feld bei `-1`/`-1`-String ausgelassen, ASR-Degenerationsschutz mit Auto-Retry/Cap, Client-Pre-Roll **0,65 s** (statt 1,0 s), Cache/Service Worker **v21** (`?v=21`, `mateo-v21`). Vollständige Details/Alternativen: `docs/TESTBERICHT.md` Abschnitt 19, `docs/voice_pipeline_v54.json`.
- **Nachher (finaler Build, 30 Runden, gleiche Fragen/Host):** **30/30 OK; 0 geplante Audio-Gaps, 0 Rig-Gaps, 0 ms Audio-Rig-Drift, 0 Listen-Timeouts.** EOS → erster geplanter Puffer Median **10.044,5 ms** (Mean 10.281 / p95 13.036 / Max 17.555), EOS → hörbar Median **10.064,5 ms** (Baseline hörbar aus 244,8 ms Lead-Stille abgeleitet ca. 10.816 ms → ca. −0,75 s / −6,9 %). Breakdown: RecStop 493,5 ms, ASR 1.922,5 ms, User-Text→Chunk 6.928 ms, Chunk→hörbar 676 ms. Piper-WAV-Audit: 89 Chunks, Lead 20,0 ms, Trail 30,0 ms, 59 Grenzen × ~50 ms = 2,91 s gewollte Schutzmarge (Max 50 ms), **tote Luft 13,24 s → 2,91 s, keine Unterläufe**. 104/104 Unit-Tests grün (frisches `VISIBLE_DATA`).
- **Ehrliche Einordnung:** Der Gewinn liegt v. a. in lückenloser, synchroner Wiedergabe und ~0,5–0,8 s weniger Ersttonlatenz; `tts_tempo=1,75` verlängert Antwort-Audio (Median 8,0 s vs. 4,6 s; Antworten Ø 100,8 vs. 75,4 Zeichen) und Turn-Done (10,3 s vs. 9,3 s). Ohne LLM liegen RecStop+ASR+TTS bereits bei ~3,8 s; für 1–2 s Erstton/2–3 s Antwortstart wären ca. 3–5× Rechenleistung (moderne CPU mit AVX2/AVX-512 oder GPU) plus schnellere ASR/TTS nötig. Kleinere Modelle/llama.cpp direkt/Speculative/Vosk brachten keinen gangbaren Qualitäts-/Latenzpfad. Spanisch im aktiven Modus bleibt mit festem `de`-Hinweis eingeschränkt (Retry fängt nur Wiederholungsschleifen ab). Echte iPhone-13-Abnahme bleibt offen.
- **Produktionsrollout v21:** Backup `C:\Temp\backup-voice-v54-vor-v21` (app, web, config). 10 Dateien (app/config,llm,main,orchestrator,tts; web/app.js,static/app.js,index.html,static/index.html,sw.js) nach `C:\Program Files\VisibleAI` kopiert; SHA-256 identisch mit Commit `c105ea6`. `data/config.json` nur `llm.keep_alive="30m"→"-1"` und `personality.tts_tempo=1.75` gesetzt. Dienst `VisibleAI` neu gestartet; `VisibleAI`, `OllamaMateo`, `Tailscale` Running/Automatic. Verifikation: `/api/health` ok; `/`/`sw.js` liefern v21/`mateo-v21`; `app.js` enthält `return 0.65;`; `ollama ps` zeigt `qwen2.5:1.5b-instruct-q8_0`, Kontext 2048, **UNTIL Forever**; `/api/transcribe`-Smoke HTTP 200 („Wie geht es dir heute?“, 2,27 s, `de`).
- **Keep-Alive-Betriebshinweis:** `keep_alive=-1`/Weglassen des Request-Felds wirkt erst beim nächsten Modell-Load; ein bereits geladenes Modell behält zunächst seine alte Ablaufzeit. Nach dem Rollout wurde das Modell einmal neu geladen (Warmup 41,8 s kalt), danach Kontext 2048/`UNTIL Forever`. Bei künftigen Änderungen ggf. `OllamaMateo` neu starten oder einen Modell-Reload abwarten.
- **Aufräumen:** Testserver gestoppt (0 Listener 9443), Firewall-Regel `Mateo Isolated Test 9443` entfernt, Testdaten `C:\Temp\mateo_bench_data`/`mateo_night_code` gelöscht; Produktionsdaten/Secrets nicht exportiert/versioniert; Backup für Rollback belassen.

## 9. Nachtrag V5.5 (16.12.2026): Gesprächsqualität, MATEO SMART/Provider & Emotionssteuerung, Produktionsstand v22

- **Umfang:** Kompakter lokaler Prompt (**1.695 Zeichen**, Budget <1700; Beispiele + Anti-Schmeichel-/Authentizitätsregeln + Zuneigungs-Band) und reicher Prompt für externe/SMART-Modelle; History-Rollover/Headroom, Zeitkontext nur bei Zeitfragen, Sprachwechsel-Cue nach Englisch/ASR-Fragmenten, Memory-Prefix-Matching, ASR-Degenerationsschutz. Externe OpenAI-kompatible Provider (inkl. IONOS) und MATEO SMART (GroqCloud) sind fail-closed an Freigabe + Endpunktbindung gebunden; Schlüssel liegen nur in `secrets.json`, Endpunkt fest, lokaler Fallback bleibt erhalten.
- **Emotionssteuerung pro Profil (Marco/Niels getrennt):** Im Admin „Emotionen & Spanisch“ sind 9 Emotionskarten anklickbar; dazu Modus **Automatisch / Bevorzugt / Manuell**, Zuneigungsregler 0–100 und Aktiv-Toggle. Persistenz in `profile_data` (`emotion_settings`), API `GET/PUT /api/admin/emotions?profile=…`, Live-Broadcast `emotion_settings_updated` und Live-Update laufender Sitzungen (`emotion_settings`). `manual` ist absolut, `preferred` ist Basis (starke automatische Signale dürfen einmal überlagern), `auto` reagiert kontextuell, `enabled=false` → `calm`. Wirkt auf Systemprompt, Stimme/TTS und Avatar-Motion – lokal und im SMART/Groq-Pfad (gemeinsamer `_build_messages`-Pfad).
- **Testnachweis (isoliert, frisches `VISIBLE_DATA`):** 150/150 Unit-Tests grün (`tests/test_emotions_control.py` mit 15 Tests für Persistenz/Isolation, Modi, Affection-Bänder, Prompt-Unterschiede, Admin-Endpunkte, Live-State, Groq-Wiring, UI-Verdrahtung; `tests/test_conversation_quality.py`, `tests/test_groq_cloud.py`). Lokales Browser-E2E (Admin-UI, Persistenz, Reload, Profiltrennung, Live-WS). Windows-Testinstanz (Port 9443, frischer Datenstand, echter Ollama + Piper): Marco manuell „Frech“/70 → Antwort mit Emotion `sassy`, Motion-Profil „Frech“, echtes Piper-WAV 2,77 s; Niels bevorzugt „Anteilnehmend“/20 → Emotion `concerned`, Motion-Profil „Anteilnehmend“, echtes Piper-WAV 3,34 s. MATEO-SMART-Pfad mit lokalem Mock-Endpunkt (keine externen/kostenpflichtigen Aufrufe): Request-Capture bestätigt reichen Prompt (5.650/5.658 Zeichen), „Zuneigung 70/100“ bzw. „20/100“, „Stimmung: Frech (sassy)“ bzw. „Anteilnehmend (concerned)“, Anti-Schmeichel-Regeln; gestreamte Antwort + echtes TTS-Audio. Details/Beispiele und offene qualitative Feinschliffpunkte (lokales 1,5B-Modell): `docs/TESTBERICHT.md` Abschnitte 20–21, `docs/conversation_quality_v55.json`.
- **Produktionsrollout v22:** Backup vor Rollout `C:\Temp\backup-quality-v55-groq-emotions-vor-v23` (app, admin-web, `data/config.json`; früheres Backup `C:\Temp\backup-quality-v55-vor-v22` belassen). Kopierte Dateien (14, SHA-256 identisch mit Commit `3fb9966`): `app/config.py`, `app/emotions.py`, `app/llm.py`, `app/main.py`, `app/orchestrator.py`, `app/db.py`, `app/memory.py`, `app/tts.py` sowie `web/admin.html|js|css` + `web/static/admin.html|js|css`; Web-Cache/Service Worker bereits v22. Produktions-`data/config.json` und Secrets von diesem Rollout nicht verändert; die bestehende MATEO-SMART/Groq-Konfiguration (Betriebsmodus `smart`) bleibt erhalten; keine per-Profil-`emotion_settings` vorgegeben (Fallback `auto`, Zuneigung 35). Dienst `VisibleAI` neu gestartet; `/api/health` ok, `/api/admin/emotions?profile=marco|niels` liefert 9 Karten, 3 Modi und Defaults; Admin-UI im echten Browser (Mac-Playwright über Tailscale-URL) mit 9 Karten, Modus Automatik und Slider 35 geladen, keine JS-Fehler; Prompt-Cache beim Neustart kalt in 39,0 s, nach finalem Dienststart warm in 10,7 s primed; `ollama ps`: Kontext 2048, `UNTIL Forever`. Echte iPhone-13-Abnahme bleibt offen; unsere Tests nutzten keine externen/kostenpflichtigen Aufrufe (SMART-Pfad nur gegen lokalen Mock).
- **Aufräumen:** Windows-Testdienste (geplante Aufgaben/Testprozesse) beendet, unsere Testinstanz gestoppt (kein eigener Listener), Testdaten `C:\Temp\mateo_e2e_data`/`mateo_e2e_smart` und temporäre Deploy-/Analyse-Dateien entfernt, Firewall-Testregel `Mateo E2E 9443` entfernt; Produktionsdienst abschließend neu gestartet und verifiziert. Keine Produktions-`data/`-Inhalte, Gespräche oder Secrets exportiert/versioniert. Rollback-Backup bleibt erhalten; parallele Agentenarbeit (MATEO SMART/Groq) wurde nicht beeinträchtigt.
- **Nachtrag Live-GroqCloud/MATEO SMART (16.12.2026, nach dem Rollout):** Der Groq-Schlüssel wurde über die maskierte Admin-Konsole sicher in `data/secrets.json` gespeichert, Freigabe/Endpunktbindung aktiviert und MATEO SMART auf der Produktion aktiviert. Live verfügbar: `openai/gpt-oss-120b` und `whisper-large-v3-turbo` (11 Modelle); Testantwort „Bereit“ (1.294 ms). Free-Tier-Header: 100 Requests, 8.000 TPM (verbleibend zuletzt ~74/100; lokale Zähler nach Abnahme zurückgesetzt). Isolierte Windows-Testinstanz, frisches `VISIBLE_DATA`, 10 Runden (7 DE, 3 ES): 10/10 OK, EOS→erster hörbarer Ton Median 3.931,2 ms (ohne R10-Ausreißer 3.800,8 ms; R10 16,56 s bei TPM-Drosselung), User-Text→hörbar Median 2.424,7 ms, ASR Median 845 ms, 0 Audio-/Rig-Lücken, 0 ms Sync-Drift, Audio Median 9,9 s (Tempo 1,0). Live-Fallback mit ungültigem Schlüssel: ASR 401→lokal 2,29 s, Chat 401→lokal 33,6 s. Fixes in `03eddbc`: Satzgrenzen ohne Wortreste, Unicode-Leerzeichen, ASR-Auto-DE/ES, Verbrauchszählung bei vorzeitigem Stream-Ende, `test_connection max_tokens=64`. 153/153 Unit-Tests grün. Produktion 16:27 neu gestartet (`VisibleAI`/`OllamaMateo`/`Tailscale`/`sshd`/`WinDefend` Running), Key nicht in Config/Logs/Git; temporäre Testinstanz/Firewallregel/Temp-Dateien entfernt. Details/Evidenz: `docs/GROQCLOUD_SMART.md`, `docs/groq_smart_v55.json`.

## 10. Nachtrag 16.12.2026: Native Mac-Admin-App verwaltet Windows-Produktion direkt

- Die native App `/Applications/Visible AI.app` (Version 1.1.0) verbindet sich direkt über die bestehende Tailscale-HTTPS-Adresse (`https://<host>.ts.net:8443`) mit der Windows-Produktion; kein lokaler Mac-Server, kein lokaler Launcher und kein lokaler Proxy mehr erforderlich. Zertifikatsprüfung über System-PKI (Tailscale-Zertifikat), Origin-Allowlist nur `https://<host>.ts.net:8443`, Admin-Schlüssel im macOS-Schlüsselbund, API und `wss://…/ws` direkt gegen Windows.
- `tools/install_mac.sh` deaktiviert die früheren lokalen Mac-LaunchAgents (`de.visibleai.server`, `de.visibleai.lanproxy`; Plists nach `data/legacy-launchagents/` verschoben, lokale Daten/Logs/Zertifikate erhalten) und installiert die Admin-App mit `VISIBLE_SERVER_URL`.
- Verifiziert an der produktiven Windows-Instanz: native App bediente Emotionskarten/Modi/Zuneigungsregler für Marco/Niels direkt in der Windows-SQLite; Werte blieben nach App-Neustart erhalten; Live-WebSocket aktualisierte die App ohne Reload. Ein temporäres `iphone-ios`-Gerät an der Windows-Produktion erhielt die Emotions-/Zuneigungsänderung sofort per `emotion_settings` und die nächste Antwort (MATEO SMART/Groq + Piper) mit passender Emotion/Motion/Audio. Testgerät/Pairing aufgeräumt, Ausgangswerte wiederhergestellt. Details: `docs/TESTBERICHT.md` Abschnitt 22.

## 11. Nachtrag 16.12.2026: iPhone-PWA-Verbindungsfehler behoben (Tailscale-Hostname auf Windows übertragen)

- **Symptom:** Die bestehende MATEO-PWA auf dem echten iPhone 13 verband sich nach den Updates nicht mehr; der Windows-Dienst `VisibleAI` war jedoch gesund (`/api/health` 200, Tailscale Serve auf `win-v6vfs34g5f3…` aktiv, Groq/Emotionen/DB intakt).
- **Tatsächliche Ursache:** Die iPhone-PWA war auf die **Mac-Tailscale-Origin** `https://macbook-air-von-marco.tail3f381d.ts.net:8443/` installiert/gekoppelt (`pairing_final.json` 13:27; Mac-Logs zeigen das echte Gerät `dev_b91afbee27bf491f`/„iPhone“ noch 16:24–16:28 am Mac-Server). `tools/install_mac.sh` hatte am 16.12. um 16:31 die lokalen Mac-LaunchAgents (`de.visibleai.server`/`de.visibleai.lanproxy`) deaktiviert und die Mac-Server-Prozesse beendet; der Tailscale-Serve-Eintrag auf dem Mac blieb zunächst bestehen und lieferte für die alte Origin **HTTP 502**, während der Windows-Server unter seinem eigenen Namen erreichbar war. Die bestehende PWA hatte den Windows-Namen nie verwendet; ein Groq-/Emotions-/Admin-Update oder ein Service-Worker-/Cache-Fehler lag nicht vor (Service Worker v22 cached nur Same-Origin-Shell/Assets, API/WS werden nie gecacht; `wsUrl()` nutzt `location.host`; Windows liefert v22 unverändert).
- **Fix ohne erneutes Pairing/Neuinstallation und ohne lokalen Mac-Server:** Tailscale-MagicDNS-Namen getauscht – Mac-Node auf `macbook-air-von-marco-mac` umbenannt (`tailscale set --hostname=…`, Tailscale Serve auf dem Mac zurückgesetzt; lokaler Mac-Dienst bleibt aus), Windows-Node auf `macbook-air-von-marco` umbenannt, Tailscale Serve auf Windows neu für Port 8443 eingerichtet (`https://macbook-air-von-marco.tail3f381d.ts.net:8443 → https+insecure://127.0.0.1:8443`). Damit zeigt die bisherige PWA-Origin direkt auf den Windows-Server (Tailscale-IP unverändert `100.69.82.56`); das öffentliche Tailscale-Zertifikat ist gültig. Der Geräte-Token-Hash des iPhones (`dev_b91afbee27bf491f`) stimmt zwischen Mac- und Windows-`visible.db` überein, das Origin-Cookie bleibt also gültig. `server.tailscale_serve_url` wurde auf die neue URL gesetzt; die native Mac-Admin-App 1.1.0 wurde mit `VISIBLE_SERVER_URL=https://macbook-air-von-marco.tail3f381d.ts.net:8443` neu gebaut/installiert (Info.plist geprüft, gleiche Bundle-ID/Keychain).
- **Verifikation (16.12.2026, ~18:17–18:20):** `curl https://macbook-air-von-marco.tail3f381d.ts.net:8443/api/health` vom Mac → **HTTP 200, TLS verifiziert (`ssl_verify_result=0`), Remote-IP `100.69.82.56`**, `platform=Windows`; `/sw.js`/`/` liefern v22; Admin-Übersicht 200, `primary_url` = neue URL, `tailscale.serve_url` gesetzt; **WebSocket `wss://macbook-air-von-marco.tail3f381d.ts.net:8443/ws` mit System-TLS und Admin-Token → `admin_ready`**; `VisibleAI` Running, Port 8443 lauscht; `VisibleAI`-Neustart 18:17:06. Datenintegrität geprüft: 7 Geräte, 2 Gespräche/50 Nachrichten, Groq `MATEO SMART` aktiv/`api_key_set=true`, Emotionen Marco `preferred/sassy/35` und Niels `auto/playful/35` unverändert. Auf dem Mac weiterhin **kein Listener auf 8443, keine `app.main`-Prozesse, keine `de.visibleai.*`-LaunchAgents, `tailscale serve status` = „No serve config“**.
- **Grenze:** Das physische iPhone konnte in dieser Umgebung nicht per Fernzugriff bedient werden; die serverseitige Origin-/TLS-/WS-/Cookie-Grundlage ist vollständig wiederhergestellt. Beim nächsten Öffnen der bestehenden PWA (ggf. Tailscale-App kurz aktivieren/Seite neu laden) verbindet sie sich ohne neues Pairing mit dem Windows-Server; der alte Windows-Name `win-v6vfs34g5f3…` ist nicht mehr gültig.

## 12. Nachtrag 16.12.2026: Sprachkonsistenz & natürliche spanische Stimme (MATEO SMART)

- **Ursache:** Alter `personality.system_prompt`/`style_rules` empfahl spanische Wörter/Kosenamen in deutschen Antworten; spanische Wake-Begrüßungen wirkten in die Historie; `_is_spanish`/ASR-Fehlklassifikation („Já, kýp.“/Icelandic) schalteten auf Spanisch; `es_ES-davefx-medium` war zu hoch/quietschig (F0 p90 215 Hz) und wurde trotz `voice_es` fest gewählt; kurze Endchunks spanischer Antworten konnten die Stimme wechseln.
- **Fix:** Alte Standardtexte/Begrüßung/`voice_es` werden beim Laden migriert (Produktions-Config gespeichert, Backup `C:\Temp\backup-lang-v55\config.json`); monolinguale Prompt-Regeln (kompakt 1673 Zeichen), Zielsprachen-Directive pro reichem Turn, Wake-Kontextfilter, zustandsbasierte Sprachwahl (nur ausdrücklich/eindeutig, unklare ASR hält Sprache, Übungen bleiben zweisprachig), rein deutsche Begrüßungen + separate spanische für „Hola“, Groq-ASR-Retry einmal mit Hinweis bei Nicht-DE/ES-Erkennung, `es_ES-sharvard-medium` + Rate 0,90 + 120-ms-Sprachwechselpause, `force_language` für alle Chunks reiner spanischer Antworten.
- **Nachweise:** 161/161 Unit-Tests grün (frisches `VISIBLE_DATA`); Produktions-WAVs via `/api/admin/voice/test`: Deutsch Thorsten (F0 Mittel 123,2 / p90 161,5 Hz / Zentroid 1711), Spanisch Sharvard (Mittel 132,8 / p90 165,8 / Zentroid 1711), bilingual 4 Spans (Mittel 122,8 / p90 155,3); isolierte Windows-Live-Pipeline 7/7 Turns: DE nur Deutsch/Thorsten, ES nur Spanisch/Sharvard (inkl. 0,66-s-Schlusschunk), expliziter Rückwechsel korrekt, Übung/Übersetzung erhalten, Erst-Chunks typisch 1,40–1,89 s, 0 Fehler/Fallbacks; ASR DE/ES live korrekt. Details: `docs/LANGUAGE_CONSISTENCY.md`, `docs/language_consistency_v55.json`, `docs/TESTBERICHT.md` Abschnitt 24. iPhone-Verbindung/Origin, Groq SMART, Emotionen/Profile/Gedächtnis unverändert; Mac-Dienst bleibt aus; Testinstanz/Temp-WAVs aufgeräumt.

## 13. Nachtrag 16.12.2026: V5.6 Natürlichere Augen (opake Lidstufen, v23)

- **Rollout:** Backup `C:\Temp\backup-eyes-v56-vor-v23` (app/video.py, web/rig.js, web/static/rig.js, web/sw.js, web/index.html, web/static/index.html, `assets/rig`, `web/static/rig`; Produktions-`data/` unberührt). 174 Laufzeitdateien aus Commit `26d9234` nach `C:\Program Files\VisibleAI` entpackt; SHA-256-Manifest aller Dateien stimmte überein. Dienst `VisibleAI` gestoppt/neu gestartet; `VisibleAI`, `OllamaMateo`, `Tailscale` Running/Automatic; `/api/health` ok und `MATEO SMART` (Groq) weiter aktiv.
- **Verifikation:** Über die bestehende Tailscale-Adresse liefern `/sw.js` = `mateo-v23`, `/` = `rig.js?v=23`, `/static/rig.js`, `/static/rig/blink_30.webp` und `/static/rig/gaze_left.webp` byte-identisch mit dem lokalen Stand; `/static/rig/atlas.json` meldet `eye_motion` v3 (`gaze_dx=2.4`, Stufen `blink_30/blink_55/blink_80/blink`). Keine Änderung an `data/config.json`, `secrets.json`, Profilen, Emotionen, Gesprächen oder Tailscale/Origin; keine parallele Testinstanz. Staging `C:\Temp\eyes-v56-stage` entfernt, Backup bleibt für Rollback. Details/Befunde: `docs/TESTBERICHT.md` Abschnitt 25, `docs/eyes_v56.json`.
