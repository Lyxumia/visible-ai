# Visible AI (Mateo) – Windows-Deployment auf dem Spooky-PC

Technische Dokumentation für den dauerhaften Serverbetrieb von Visible AI auf dem
vorhandenen Spooky-PC. Stand: Dezember 2026.

- **Paket/Quelle:** Projektordner `Visible AI` (Mac), Staging über `deploy/windows/stage-to-spooky.sh`
- **Ziel:** Windows 11, Hostname `<SPOOKY-HOSTNAME>`, LAN-IP `<SPOOKY-LAN-IP>`
- **Installationsordner:** `C:\Program Files\VisibleAI`
- **Zustandsordner:** `C:\ProgramData\VisibleAI` (Logs, Backups, Hardwarebericht, HF-Cache)
- **Datenordner:** `C:\Program Files\VisibleAI\data` (über `VISIBLE_DATA`)
- **Dienst:** Windows-Dienst `VisibleAI` (WinSW 2.15.0), Starttyp Automatisch
- **URLs:** `https://127.0.0.1:8443` (lokal), `https://<SPOOKY-LAN-IP>:8443` (LAN), Admin-Konsole `/admin`

> **Hinweis zur Ausführung:** Auf dem Spooky-PC wurde nichts ausgeführt – es besteht
> kein Remote-Adminzugang. Die Skripte wurden auf dem Mac syntaktisch geprüft
> (PowerShell-Parser), konnten aber nicht gegen ein echtes Windows ausgeführt werden.
> Die einmalige Admin-Ausführung erfolgt auf dem Spooky-PC (siehe Abschnitt 16).

---

## 1. Bekannter Ist-Stand des Spooky-PCs

Was ohne Zugriff auf das Gerät bekannt ist:

| Merkmal | Bekannter Wert | Quelle |
|---|---|---|
| Betriebssystem | Windows 11, Build 26100 (24H2) | Vorgabe |
| Hostname | `<SPOOKY-HOSTNAME>` | Vorgabe |
| LAN-IPv4 | `<SPOOKY-LAN-IP>` | Vorgabe |
| Jellyfin | 12.4.0 (vorhandener Dienst, bleibt unangetastet) | Vorgabe |
| SMB-Freigabe | `Seagate` unter `\\<SPOOKY-LAN-IP>\Seagate` | Vorgabe |
| Ollama | vorhanden, erreichbar unter `http://127.0.0.1:11434` (OpenAI-kompatibel `/v1`) | Vorgabe |
| Home Assistant | Home Assistant OS extern (nicht auf diesem PC) | Vorgabe |
| Tailscale | ggf. vorhanden | Vorgabe |
| Benutzer | `<SMB-BENUTZER>` ist **kein** Administrator; Elevation über separates Admin-Konto/UAC erforderlich | Vorgabe |

**Noch unbekannt (muss auf dem Gerät selbst erfasst werden):**
CPU-Modell und Kernzahl, RAM-Größe, GPU-Modell und VRAM, freier Speicher auf `C:`,
genaue Windows-Edition, aktuelle LAN-/Tailscale-IPs, vorhandene Python-/FFmpeg-/
Ollama-Installationen, Laufwerksbuchstabe und Volume-Label des Seagate-Laufwerks
sowie die vorhandenen Energieeinstellungen. Ein Remote-Adminzugang bestand nicht;
deshalb kann die Hardware hier nicht vorab ermittelt werden.

Der Installer erfasst diese Daten beim ersten Lauf automatisch:

- CPU: `Win32_Processor` (Name, Cores, LogicalProcessors, MaxClockSpeed)
- RAM: `Win32_ComputerSystem.TotalPhysicalMemory`
- GPU: `Win32_VideoController` (Name, AdapterRAM, DriverVersion)
- OS: `Win32_OperatingSystem` (Caption, Version, BuildNumber)
- Freier Speicher: `System.IO.DriveInfo` für `%SystemDrive%`
- IPv4-Adressen: `Get-NetIPAddress -AddressFamily IPv4`

Ergebnis: Zeilen im `C:\ProgramData\VisibleAI\Logs\Install.log` und strukturiert in
`C:\ProgramData\VisibleAI\hardware.json`.

Aus der Hardware leitet der Installer nur Folgendes ab:

- **FFmpeg-Encoder**: `ffmpeg -encoders` wird geprüft und protokolliert
  (`h264_nvenc`, `h264_qsv`, `h264_amf`, `libx264`). Die App wählt den Encoder selbst
  (Hardware bevorzugt, `libx264` als Fallback).
- **Warnung bei < 5 GB freiem Speicher** auf dem Systemlaufwerk.
- **GPU-Hinweise** für optionale Pakete (siehe Abschnitt 10), es werden aber keine
  GPU-Pakete automatisch installiert.

---

## 2. Architektur und Voraussetzungen an den App-Code

```
 iPhone / Tablet / PC (LAN, Tailscale)
        │  HTTPS :8443  (CA: Visible AI Local CA, in data\certs\ca.crt)
        ▼
 Windows-Firewall: "Visible AI (Mateo) HTTPS 8443" (Private, Domain)
        │
        ▼
 Windows-Dienst "VisibleAI" (WinSW.exe, LocalSystem, Autostart)
   └─ C:\Program Files\VisibleAI\.venv\Scripts\python.exe -m app.main
        cwd  = C:\Program Files\VisibleAI
        env  = VISIBLE_DATA=C:\Program Files\VisibleAI\data
               VISIBLE_ASR_BACKEND=faster-whisper
               PYTHONUNBUFFERED=1, PYTHONUTF8=1
               HF_HOME=C:\ProgramData\VisibleAI\hf-cache
               PATH=C:\Program Files\VisibleAI\bin;<Machine-PATH>
        │
        ├─ FastAPI/uvicorn mit TLS auf 0.0.0.0:8443 (Health: /api/health)
        ├─ LLM: Ollama  http://127.0.0.1:11434/v1  (Modell qwen3.5:4b-q4_K_M)
        ├─ ASR: faster-whisper/ctranslate2 (CPU; optional CUDA-Pakete)
        ├─ TTS: Piper-Stimmen aus assets\voices\de und assets\voices\es (Worker: app\workers\piper_worker.py)
        ├─ Wake Word: Vosk-Modelle aus assets\voices\vosk (vosk-model-small-de-0.15, vosk-model-small-es-0.42)
        ├─ FFmpeg: C:\Program Files\VisibleAI\bin\ffmpeg.exe (+ ffprobe.exe)
        ├─ Assets: web\static, web\icons, assets\avatar, assets\rig\atlas
        └─ Daten: data\config.json, data\secrets.json, data\visible.db, data\certs, data\logs, data\media
```

**Erwartungen des Deployments an den App-Code** (müssen vor produktivem Einsatz erfüllt sein):

1. `python -m app.main` startet aus dem Projektwurzelverzeichnis den uvicorn-Server
   (`app.main:app`) mit TLS. Standardbindung `0.0.0.0:8443`, Port/Host aus
   `data/config.json` (`server.host`, `server.port`).
2. `GET https://127.0.0.1:8443/api/health` liefert HTTP 200 (ohne gültiges Token).
3. TLS-Zertifikate werden beim Start in `data/certs` erzeugt/erneuert (`ca.crt`,
   `ca.key`, `server.crt`, `server.key`) und enthalten alle aktuellen LAN- und
   Tailscale-IPs sowie Hostnamen als SANs. Dafür muss `openssl.exe` vorhanden sein
   (im PATH oder mitgeliefert); der Installer prüft OpenSSL nicht separat.
4. ASR: Backend `faster-whisper` wird über die Umgebungsvariable
   `VISIBLE_ASR_BACKEND=faster-whisper` gewählt (gesetzt im Dienst-XML).
5. TTS: Piper-Modelle `*.onnx` + `*.onnx.json` unter `assets/voices/de` (Deutsch)
   und `assets/voices/es` (Spanisch). Die App wählt unter `assets/voices/de` bevorzugt
   `thorsten-high`, dann `thorsten-medium`; die generierte `config.json` setzt
   `personality.voice = "piper:de_DE-thorsten-medium"` (auf Windows wird die Stimme
   von Piper anhand der Modelldateien gewählt, nicht anhand des macOS-Voicenamens)
   und `voice_es = "piper:es_ES-davefx-medium"`.
6. LLM: OpenAI-kompatibler Endpunkt `http://127.0.0.1:11434/v1` (Ollama).
7. Video: `ffmpeg` wird über `PATH` gefunden (der Installer stellt
   `C:\Program Files\VisibleAI\bin` im Dienst-PATH voran) und nutzt
   `h264_nvenc`/`h264_qsv`/`h264_amf` bevorzugt, `libx264` als Fallback.
8. Wake Word: Vosk-Modelle unter `assets/voices/vosk/vosk-model-*` (die App lädt sie
   beim Start; der Deployer kopiert `assets/voices` komplett, also inklusive `vosk/`).
   Die App importiert `vosk` (in `requirements-windows.txt` enthalten). Fehlen die
   Modelle, bleibt nur die Wake-Word-Erkennung deaktiviert.

> **Wichtiger Befund zum App-Code beim Erstellen dieses Pakets:** `app/main.py`
> (FastAPI/uvicorn mit TLS, `/api/health`, `/admin`) und `web/` waren zuletzt
> vorhanden. Mehrere Module waren beim Prüfstand jedoch noch macOS-spezifisch:
> `app/config.py` (`ipconfig`/`scutil` in `get_lan_ips`/`get_local_hostnames`),
> `app/security.py` (`/opt/homebrew/bin/openssl`-Fallback), `app/video.py`
> (`h264_videotoolbox`), `app/asr.py`/`app/workers/asr_worker.py` (MLX-Worker mit
> `mlx_whisper`; `VISIBLE_ASR_BACKEND=faster-whisper` wurde noch nicht ausgewertet).
> Das Deployment-Paket ist für die im Auftrag beschriebene Windows-fähige
> App-Version gebaut (faster-whisper, Piper, Ollama, Windows-Encoder, OpenSSL/
> Windows-Netzwerk). Vor der Installation auf Spooky muss der Windows-fähige
> App-Stand gestaged und auf dem PC verifiziert werden (siehe Abschnitt 14); sonst
> bricht der Installer mit **Exitcode 4** ab (wenn `app/main.py` fehlt) oder der
> Health-Check schlägt mit **Exitcode 16** fehl (z.B. weil `get_lan_ips`/
> `_openssl` unter Windows nicht funktionieren).

---

## 3. Paketstruktur und Staging

### 3.1 Dateien im Projekt

```
requirements-windows.txt              Windows-Paketliste (Python 3.11)
docs/WINDOWS_SPOOKY.md                diese Dokumentation
deploy/windows/
  Install.cmd                         Doppelklick-Starter (lokal)
  Install-Spooky.cmd                  Starter für Share-Installation (lokales Staging + UAC)
  Install-VisibleAI.ps1               Haupt-Installer (idempotent)
  Uninstall-VisibleAI.ps1             Deinstallation
  Watchdog.ps1                        Watchdog (Task \VisibleAI\Watchdog)
  Backup.ps1                          Backup (Task \VisibleAI\Backup)
  Restore-Backup.ps1                  Restore eines Backup-ZIPs
  visible-ai-service.xml              WinSW-Template mit {{...}}-Platzhaltern
  bin/WinSW-x64.exe                   WinSW v2.15.0 x64 (SHA256 224bc2a2...f99a)
  bin/WinSW-LICENSE.txt               MIT-Lizenz
  README.txt                          Laienanleitung
  README-DEPLOY.md                    Übertragungs-/Deployment-Anleitung
  stage-to-spooky.sh                  rsync-Staging auf /Volumes/Seagate/VISIBLE_AI/SpookyPC
```

### 3.2 Staging auf den Seagate-Share

```bash
cd "$HOME/Visible AI"
deploy/windows/stage-to-spooky.sh
# Ziel: /Volumes/Seagate/VISIBLE_AI/SpookyPC
```



> **Stand 15.12.2026 (V5-Nachzug):** Das Staging enthält jetzt die ChatXPR-Korrekturen für Audio-Knacken, Augen- und Mundanimation sowie Latenz (u. a. `app/tts.py`, `app/workers/qwen_tts_worker.py`, `app/orchestrator.py`, `app/rig.py`, `app/video.py`, `web/rig.js`, `web/app.js`, `web/sw.js` mit Cache `mateo-v12`) und die vollständigen Laufzeit-Atlanten unter `assets/rig/` (auch für den Server-Video-Pfad). Auf dem Spooky-PC selbst wurde weiterhin nichts installiert oder ausgeführt; die reale Windows-Inbetriebnahme steht aus.
Kopiert werden `app/`, `web/`, `assets/avatar/`, `assets/rig/` (komplette Laufzeit-Atlanten aller Perspektiven inkl. Garderoben-Looks für Client und Server-Video; nicht der 460-MB-Arbeitsordner `assets/rig_mateo/`),
`assets/voices/` (inkl. `de/`, `es/` und `vosk/` mit den Wake-Word-Modellen),
`tools/*.py`, `tools/*.swift`, `tools/rig_spec.json`,
`requirements-windows.txt`, `deploy/windows/` und `docs/WINDOWS_SPOOKY.md`.

Ausgeschlossen: `data/`, `.venv/`, `tmp/`, `tools/talkinghead-src/`, `__pycache__/`,
`*.pyc`, `.DS_Store`, `._*`. Damit gelangen **keine Secrets** (`data/secrets.json`,
`data/visible.db`, `data/certs/*`) auf den Share. Vorhandene `data`-Ordner im Ziel
werden nicht angefasst, aber am Ende gemeldet.

### 3.3 Installation auf Spooky

- **Empfohlen:** `\\<SPOOKY-LAN-IP>\Seagate\VISIBLE_AI\SpookyPC\deploy\windows\Install-Spooky.cmd`
  doppelklicken. Es kopiert das Paket lokal nach `%LOCALAPPDATA%\VisibleAI\Staging`
  (robocopy `/MIR`, ohne `.venv`, `data`, `tmp`, `talkinghead-src`) und startet dort
  `Install-VisibleAI.ps1 -Source "%LOCALAPPDATA%\VisibleAI\Staging"`.
  Vorteil: Der erhöhte Prozess braucht keinen SMB-Zugriff; UNC-Arbeitsverzeichnisse
  und UAC-Credential-Wechsel sind kein Problem.
- **Fallback:** Paket manuell nach `C:\Temp\SpookyPC` kopieren, dort `Install.cmd` oder
  `Install-Spooky.cmd` starten.
- **Lokaler Projektordner:** `deploy\windows\Install.cmd` (Standard-`-Source` =
  `Skriptordner\..\..`).

Die Skripte sind rein ASCII geschrieben (Windows PowerShell 5.1, keine
Umlaut-/Codepage-Probleme); `.cmd`-Dateien sind ASCII mit CRLF.

---

## 4. Installationspfade und Dateien auf dem Zielsystem

| Pfad | Inhalt |
|---|---|
| `C:\Program Files\VisibleAI\` | Anwendung (`app`, `web`, `assets`, `tools`, `deploy`, `docs`, `requirements-windows.txt`) |
| `C:\Program Files\VisibleAI\.venv\` | Python-3.11-venv mit Paketen aus `requirements-windows.txt` |
| `C:\Program Files\VisibleAI\bin\` | `ffmpeg.exe`, `ffprobe.exe` (Kopie der gefundenen Binaries) |
| `C:\Program Files\VisibleAI\scripts\` | `Watchdog.ps1`, `Backup.ps1`, `Restore-Backup.ps1` |
| `C:\Program Files\VisibleAI\WinSW.exe` | WinSW 2.15.0 x64 |
| `C:\Program Files\VisibleAI\visible-ai-service.xml` | kanonische Dienstkonfiguration (vom Installer generiert) |
| `C:\Program Files\VisibleAI\WinSW.xml` | Hardlink (Fallback: Kopie) auf `visible-ai-service.xml`; WinSW findet die Konfiguration nur unter dem Exe-Namen |
| `C:\Program Files\VisibleAI\deploy-config.json` | Pfade/Port/Modell für Watchdog, Backup, Restore |
| `C:\Program Files\VisibleAI\data\` | `VISIBLE_DATA`: `config.json`, `secrets.json`, `visible.db` (+ `-wal`/`-shm`), `certs\`, `logs\`, `media\`, `tmp\` |
| `C:\ProgramData\VisibleAI\Logs\` | `Install.log`, `WinSW.out.log`, `WinSW.err.log`, `Watchdog.log`, `Backup.log`, `Restore.log`, `Uninstall.log` |
| `C:\ProgramData\VisibleAI\Backups\` | `visible-ai-YYYYMMDD-HHMMSS.zip` |
| `C:\ProgramData\VisibleAI\hf-cache\` | HuggingFace-Cache (`HF_HOME`) für faster-whisper-Modelle (LocalSystem) |
| `C:\ProgramData\VisibleAI\hardware.json` | zuletzt ermittelte Hardware |
| `C:\Users\Public\Desktop\Mateo Admin.url` | Desktop-Verknüpfung auf `https://127.0.0.1:8443/admin` |
| `%LOCALAPPDATA%\VisibleAI\Staging\` | lokale Paketkopie von `Install-Spooky.cmd` (kann gelöscht werden) |

`C:\Program Files\VisibleAI\data` ist bewusst NICHT unter `C:\ProgramData`, weil die
Vorgabe die Desktop-Verknüpfung mit Hinweis auf
`C:\Program Files\VisibleAI\data\secrets.json` vorsieht. Der Dienst läuft als
LocalSystem und darf dort schreiben; Administratoren können die Dateien lesen.

---

## 5. Installer `Install-VisibleAI.ps1`

### 5.1 Parameter

| Parameter | Standard | Bedeutung |
|---|---|---|
| `-Source` | `$PSScriptRoot\..\..` | Quellordner mit `app\main.py`, `requirements-windows.txt`, `assets`, `web` |
| `-InstallDir` | `C:\Program Files\VisibleAI` | Programmordner |
| `-DataDir` | `<InstallDir>\data` | Datenordner (`VISIBLE_DATA`) |
| `-LogDir` | `C:\ProgramData\VisibleAI\Logs` | Logordner |
| `-BackupDir` | `C:\ProgramData\VisibleAI\Backups` | Backupziel |
| `-Port` | `8443` | Port für neue `config.json`, Firewall, Health-Check; bei vorhandener `config.json` wird deren `server.port` übernommen, sofern `-Port` nicht explizit gesetzt wurde |
| `-Model` | `qwen3.5:4b-q4_K_M` | Ollama-Modell für neue `config.json` und `ollama pull` |
| `-OllamaBaseUrl` | `http://127.0.0.1:11434/v1` | OpenAI-kompatible Basis-URL |
| `-SkipOllamaPull` | aus | überspringt `ollama pull` |

### 5.2 Selbst-Elevation

Ohne Adminrechte startet das Skript `powershell.exe -NoProfile -ExecutionPolicy Bypass
-File "<Skript>" <Parameter>` mit `Start-Process -Verb RunAs`, wartet auf das Kind und
gibt dessen Exitcode weiter. Bricht der UAC-Dialog ab, endet das Skript mit Code 2.
`Install.cmd` bleibt offen (`pause`), `Install-Spooky.cmd` zeigt den Exitcode an.

### 5.3 Ablauf (idempotent)

1. **Logging**: `Start-Transcript` nach `Install.log` (Append; Rotation > 20 MB nach
   `Install.log.1`). Jede Zeile mit Zeitstempel und Level.
2. **Quellprüfung**: `app\main.py` und `requirements-windows.txt` müssen existieren
   (sonst Exitcode 4). Warnungen bei fehlendem `web\static` oder Rig-Atlas.
3. **Hardware** (siehe Abschnitt 1) → Log + `hardware.json`.
4. **Ordner** anlegen: `InstallDir`, `DataDir`, `LogDir`, `BackupDir`, `BinDir`,
   `ScriptsDir`, `HfHome`.
5. **Python 3.11**: `py -3.11`, Standardpfade, `python.exe`/`python3.exe` (nicht
   WindowsApps-Stub), sonst `winget install --id Python.Python.3.11 --exact --silent
   --scope machine` (Fallback ohne Scope), sonst Download des offiziellen
   `python-3.11.9-amd64.exe` und stille Installation (`/quiet InstallAllUsers=1
   Include_launcher=1 Include_test=0 SimpleInstall=1`). Version wird auf `3.11` geprüft.
6. **Alter Dienst** wird gestoppt und entfernt (`WinSW.exe uninstall`, Fallback
   `sc.exe delete`, Warten bis der Dienst verschwunden ist), damit Dateien
   überschrieben werden können.
7. **venv** `C:\Program Files\VisibleAI\.venv`: wird wiederverwendet, wenn sie
   funktioniert (Python 3.11), sonst neu erstellt. Danach
   `pip install --upgrade pip` (Fehler toleriert) und
   `pip install -r requirements-windows.txt --no-input --progress-bar off`. Importtest:
   `fastapi, uvicorn, cryptography, multipart, httpx, PIL, numpy, qrcode, psutil,
   soundfile, faster_whisper`. Fehler → Exitcode 11.
8. **App-Kopie** per `robocopy <Source> <InstallDir> /E /R:2 /W:2 /XD .venv data tmp
   __pycache__ .git talkinghead-src .pytest_cache .mypy_cache /XF *.pyc .DS_Store
   Thumbs.db`. Kein `/MIR`, kein `/PURGE` → `data` und andere Zieldateien bleiben
   erhalten; Exitcodes 0–7 gelten als Erfolg, ≥ 8 → Exitcode 12. Prüft danach, dass
   `app\main.py` im Ziel existiert.
9. **FFmpeg**: Suche in `PATH`, `%LOCALAPPDATA%\Microsoft\WinGet\Links`,
   Chocolatey, `C:\ffmpeg\bin`, `<InstallDir>\bin`, WinGet-Packages (rekursiv). Fehlt
   es: `winget install --id Gyan.FFmpeg --exact --silent ...`, danach erneute Suche.
   `ffmpeg.exe` und `ffprobe.exe` werden nach `<InstallDir>\bin` kopiert (damit der
   SYSTEM-Dienst sie unabhängig vom Benutzer-PATH findet). `ffmpeg -encoders` wird
   geprüft und die Encoder geloggt. Fehlt FFmpeg → Exitcode 13.
10. **Ollama**: `GET http://127.0.0.1:11434/api/tags` mit 4 s Timeout. Falls nicht
    erreichbar und ein Windows-Dienst `Ollama` existiert (nicht Running), wird dieser
    gestartet und bis 20 s erneut geprüft. Ist Ollama erreichbar, aber das Modell
    fehlt (Vergleich `name`/`model` exakt oder Präfix), wird `ollama.exe pull <Modell>`
    ausgeführt (sofern `ollama.exe` gefunden wurde und kein `-SkipOllamaPull`).
    Jeder Fehler hier ist eine Warnung, kein Abbruch.
11. **Konfiguration**: `data\config.json` wird nur geschrieben, wenn sie nicht
    existiert (UTF-8 **ohne BOM**, damit `json.loads` in Python sie liest):

    ```json
    {
      "server": { "host": "0.0.0.0", "port": 8443, "public_base": "" },
      "llm": {
        "provider": "ollama",
        "base_url": "http://127.0.0.1:11434/v1",
        "model": "qwen3.5:4b-q4_K_M",
        "api_key": "",
        "auto_start_lmstudio": false,
        "external_consent": false,
        "temperature": 0.7,
        "max_tokens": 260,
        "timeout": 120
      },
      "personality": {
        "voice": "piper:de_DE-thorsten-medium",
        "voice_es": "piper:es_ES-davefx-medium"
      }
    }
    ```

    Die App merged diese Werte über ihre `DEFAULT_CONFIG`. Vorhandene `config.json`
    wird nie überschrieben; nur der Port wird (falls `-Port` nicht gesetzt) für
    Firewall/Health/Shortcut übernommen.
12. **WinSW**: lokale `bin\WinSW-x64.exe` mit erwarteter SHA256
    `224bc2a25e9a7897cd465fa77e1e042d8fe317e48ab45c6f8ae1f15452f8f99a`; sonst Download
    von `https://github.com/winsw/winsw/releases/download/v2.15.0/WinSW-x64.exe` mit
    SHA256-Prüfung. Schlägt beides fehl → Exitcode 14 mit Anleitung
    (`WinSW-x64.exe` nach `deploy\windows\bin\` legen).
13. **Dienst-XML**: Template `visible-ai-service.xml` aus dem Skriptordner; Platzhalter
    `{{VENV_PYTHON}}`, `{{INSTALL_DIR}}`, `{{DATA_DIR}}`, `{{LOG_DIR}}`, `{{HF_HOME}}`,
    `{{PATH_WITH_BIN}}` werden XML-escaped eingesetzt. `{{PATH_WITH_BIN}}` =
    `<InstallDir>\bin;<Maschinen-PATH>`. Ergebnis nach
    `C:\Program Files\VisibleAI\visible-ai-service.xml`, `WinSW.xml` als Hardlink
    (Fallback Kopie). XML wird validiert. Ein noch vorhandener Platzhalter → Exitcode 15.
14. **Dienst**: `WinSW.exe install` im Installationsordner; `sc.exe config VisibleAI
    start= auto`; `sc.exe failure VisibleAI reset= 86400 actions=
    restart/5000/restart/10000/restart/30000`; `sc.exe failureflag VisibleAI 1`.
15. **Watchdog/Backup**: Skripte nach `<InstallDir>\scripts`, `deploy-config.json`
    schreiben, Aufgaben registrieren (Abschnitt 7/8). Fehler → Exitcode 17.
16. **Firewall**: nur die eigene Regel `Visible AI (Mateo) HTTPS <Port>` wird entfernt
    und neu angelegt: `New-NetFirewallRule -Direction Inbound -Action Allow -Protocol
    TCP -LocalPort <Port> -Profile Private,Domain -Enabled True`. Andere Regeln werden
    nicht verändert. Fehler → Warnung (Installation läuft weiter).
17. **Energie**: nur `powercfg /getactivescheme` lesen und loggen.
18. **Desktop-Verknüpfung**: `C:\Users\Public\Desktop\Mateo Admin.url` (ASCII-`.url`,
    URL `https://127.0.0.1:<Port>/admin`).
19. **Start + Health**: `Start-Service VisibleAI`; `curl.exe -k -s -o NUL -w
    "%{http_code}" --max-time 6 https://127.0.0.1:<Port>/api/health` alle 3 s, max.
    180 s. Bei Fehlschlag letzte 25 Zeilen aus `WinSW.out.log`/`WinSW.err.log` ins Log
    und Exitcode 16.
20. **Stimmen-Check**: `assets\voices\de` und `assets\voices\es` auf `*.onnx` ≥ 1 MB
    mit gleichnamiger `.onnx.json` prüfen; sonst Warnung mit Handlungsanleitung.
21. **Zusammenfassung**: Admin-URL, App-URL, LAN-IPs, ggf. Tailscale-IPs (via
    `tailscale ip -4` oder CGNAT-IP 100.64.0.0/10), Pairing-Hinweis, CA-Pfad,
    Dienst, Modell, Watchdog/Backup-Pfade, Logs, Desktop-Verknüpfung, Hinweise,
    Exitcode.

### 5.4 Exitcodes

`0` Erfolg · `1` unerwarteter Fehler · `2` UAC abgebrochen · `4` Quelle unvollständig ·
`10` Python 3.11 fehlgeschlagen · `11` venv/pip fehlgeschlagen · `12` Kopie
fehlgeschlagen · `13` FFmpeg fehlgeschlagen · `14` WinSW fehlgeschlagen · `15` Dienst-
Registrierung fehlgeschlagen · `16` Health-Check fehlgeschlagen · `17` Aufgaben-
Registrierung fehlgeschlagen.

---

## 6. Dienstkonfiguration (`visible-ai-service.xml`, WinSW 2.15.0)

Template (`deploy/windows/visible-ai-service.xml`) mit Platzhaltern; der Installer
erzeugt daraus `C:\Program Files\VisibleAI\visible-ai-service.xml`:

| Element | Wert |
|---|---|
| `<id>` | `VisibleAI` |
| `<name>` | `VisibleAI` |
| `<description>` | Visible AI (Mateo) – lokaler Companion-Server (FastAPI/HTTPS) |
| `<executable>` | `C:\Program Files\VisibleAI\.venv\Scripts\python.exe` |
| `<arguments>` | `-m app.main` |
| `<workingdirectory>` | `C:\Program Files\VisibleAI` |
| `<startmode>` | `Automatic` |
| `<stoptimeout>` | `15 sec` |
| `<env>` | `VISIBLE_DATA=<InstallDir>\data`, `VISIBLE_ASR_BACKEND=faster-whisper`, `PYTHONUNBUFFERED=1`, `PYTHONUTF8=1`, `HF_HOME=C:\ProgramData\VisibleAI\hf-cache`, `PATH=<InstallDir>\bin;<Maschinen-PATH>` |
| `<onfailure>` | `action="restart" delay="5 sec"` (wiederholt sich bei jedem Absturz) |
| `<resetfailure>` | `1 hour` |
| `<logpath>` | `C:\ProgramData\VisibleAI\Logs` |
| `<log mode="roll-by-size">` | `sizeThreshold=10240` KB (10 MB), `keepFiles=5` |

Ergänzend setzt der Installer die Windows-Dienstrecovery per `sc.exe failure`
(`restart` nach 5 s, 10 s, 30 s; Reset nach 86400 s) und `failureflag 1`.

**Wichtige Hinweise zu WinSW 2.x:**

- WinSW sucht seine XML-Konfiguration unter dem Namen der Executable. Deshalb liegt
  neben `WinSW.exe` die Datei `WinSW.xml`, die als Hardlink auf
  `visible-ai-service.xml` zeigt (Fallback: Kopie). Wer `visible-ai-service.xml`
  ändert, sollte den Installer erneut ausführen (der die Verknüpfung neu herstellt)
  oder `WinSW.xml` synchron halten und den Dienst neu starten. Der Installer ist die
  empfohlene Quelle für Konfigurationsänderungen.
- Ein Element `<autoRefresh>` existiert in WinSW 2.15.0 nicht (unbekannte Elemente
  werden nicht als Funktion unterstützt). „Auto-Refresh“ im Sinne von automatischer
  Wiederherstellung/Neustart wird durch `<onfailure>`, die `sc.exe`-Recovery und den
  Watchdog abgedeckt; Konfigurationsänderungen werden beim Dienstneustart geladen.
- Logdateien: `WinSW.out.log` (stdout) und `WinSW.err.log` (stderr) im `logpath`,
  Rotation bei 10 MB, 5 Dateien.
- Der Dienst läuft als `LocalSystem` (kein `<serviceaccount>` gesetzt), damit er
  ohne Anmeldung startet und Schreibrechte auf `C:\Program Files\VisibleAI\data` und
  `C:\ProgramData\VisibleAI` hat.

---

## 7. Watchdog

- **Aufgabe:** `\VisibleAI\Watchdog`, Trigger: einmalig ab jetzt + 1 Minute, Wiederholung
  alle 5 Minuten für 3650 Tage (praktisch dauerhaft; Task Scheduler), Konto `SYSTEM`,
  RunLevel Highest, „Ausführen, auch ohne Anmeldung“, `MultipleInstances IgnoreNew`,
  Zeitlimit 4 Minuten, Start bei Batteriebetrieb erlaubt, `StartWhenAvailable`.
- **Aktion:** `powershell.exe -NoProfile -NonInteractive -WindowStyle Hidden
  -ExecutionPolicy Bypass -File "C:\Program Files\VisibleAI\scripts\Watchdog.ps1"`.
- **Konfiguration:** liest `C:\Program Files\VisibleAI\deploy-config.json`
  (`ServiceName`, `Port`, `LogDir`, `VenvPython`, `WinSW`, `InstallDir`).
- **Ablauf pro Lauf:**
  1. Health-Check `https://127.0.0.1:<Port>/api/health` per `curl.exe -k` (HTTP 200).
  2. Dienst fehlt → Versuch, ihn mit `WinSW.exe install` + `sc config` + `sc failure`
     neu zu registrieren.
  3. Dienst nicht `Running` → `Start-Service`, 8 s warten, Health prüfen.
  4. Immer noch kein Health und Dienst läuft: Uptime des WinSW-Prozesses über
     `Win32_Service.ProcessId` ermitteln. < 120 s → nur Warnung (kein Neustartloop
     während langsamen Starts). Sonst `Restart-Service -Force`, 12 s warten, Health
     erneut prüfen. Fehlschlag → Exitcode 1.
  5. Prozessmetriken: alle `python.exe`-Prozesse, deren `ExecutablePath` der
     venv-Python ist (inkl. ASR-Worker usw.), werden mit PID, WorkingSet MB,
     Private MB und CPU-Zeit (Sekunden) geloggt.
- **Log:** `C:\ProgramData\VisibleAI\Logs\Watchdog.log`, Rotation bei 5 MB, max. 3 alte
  Dateien (`Watchdog.log.1` … `.3`).

---

## 8. Backup und Restore

### 8.1 Backup (`Backup.ps1`, Aufgabe `\VisibleAI\Backup`)

- **Aufgabe:** täglich 03:30 Uhr, Konto `SYSTEM`, RunLevel Highest, ohne Anmeldung,
  `StartWhenAvailable` (holt verpasste Läufe nach), `MultipleInstances IgnoreNew`,
  Zeitlimit 2 Stunden.
- **Ziel:** `C:\ProgramData\VisibleAI\Backups\visible-ai-YYYYMMDD-HHMMSS.zip`
  (lokal via `\\?\C:\...`-Pfad abgelegt, um MAX_PATH-Probleme zu vermeiden; Fallback
  normaler Pfad).
- **Inhalt des ZIPs (Wurzel):**
  - `config.json`, `secrets.json`
  - `certs\` (CA + Serverzertifikat und Schlüssel; vollständiger Ordner)
  - `visible.db` – konsistent über die SQLite-Backup-API (`sqlite3.Connection.backup`)
    mit der venv-Python, inklusive Inhalt der WAL-Datei; das Ziel wird danach auf
    `journal_mode=DELETE` gesetzt und `PRAGMA quick_check` geloggt. Fallback bei
    Fehler: Dateikopie von `visible.db` + `visible.db-wal` + `visible.db-shm`.
  - `memory-export.json` – optionaler Export über `app.db.export_memories()`
    (Fehler werden toleriert und geloggt).
  - Hinweis: `data\media`, `data\logs`, `data\tmp` sind nicht im Backup.
- **Seagate-Kopie:** Es werden feste Laufwerke (`Win32_LogicalDisk`, DriveType=3)
  geprüft. Ein Laufwerk gilt als Seagate-Ziel, wenn sein Volume-Label „Seagate“
  enthält (Ziel `<Laufwerk>:\VISIBLE_AI\Backups`) oder wenn es nicht das
  Systemlaufwerk ist und `<Laufwerk>\VISIBLE_AI` existiert. Jeder Fehler dort wird
  nur geloggt (nie kritisch). Existiert kein solches Laufwerk, wird die Kopie
  übersprungen.
- **Aufbewahrung:** 14 Tage, sowohl lokal als auch auf dem Seagate-Laufwerk
  (`visible-ai-*.zip` mit `LastWriteTime` älter als 14 Tage werden gelöscht; das
  frisch erstellte Backup bleibt ausgenommen). Alte `_staging-*`-Reste werden
  aufgeräumt.
- **Log:** `C:\ProgramData\VisibleAI\Logs\Backup.log` (Rotation 5 MB, 3 alte Dateien).
  Existiert eine lokale Backupdatei nicht, Exitcode 1.

### 8.2 Restore

**Skript** (`C:\Program Files\VisibleAI\scripts\Restore-Backup.ps1`):

```powershell
powershell -ExecutionPolicy Bypass -File "C:\Program Files\VisibleAI\scripts\Restore-Backup.ps1" `
  -BackupPath "C:\ProgramData\VisibleAI\Backups\visible-ai-20261214-033000.zip" [-Force] [-SkipSafetyBackup]
```

Ablauf: optionales Sicherheitsbackup des aktuellen Stands (`Backup.ps1`) → ZIP nach
`%TEMP%\visible-ai-restore-<guid>` entpacken und auf bekannte Inhalte prüfen →
Dienst stoppen → `config.json`, `secrets.json` kopieren, `data\certs` ersetzen,
`visible.db-wal`/`-shm` löschen und `visible.db` ersetzen → Dienst starten →
Health-Check bis 150 s (Erfolg Exitcode 0, sonst 16). Protokoll: `Restore.log`.

**Manuell:** Dienst stoppen (`Stop-Service VisibleAI`), ZIP entpacken, `config.json`,
`secrets.json`, `certs\` und `visible.db` nach `C:\Program Files\VisibleAI\data`
kopieren, vorhandene `visible.db-wal`/`-shm` löschen, `Start-Service VisibleAI`.

Backups enthalten `secrets.json` und private Zertifikatsschlüssel → entsprechend
geschützt aufbewahren.

---

## 9. Sicherheit, TLS, Pairing, Tailscale

- **TLS:** Die App erzeugt in `data\certs` eine lokale CA (`ca.crt`, `ca.key`) und ein
  Serverzertifikat (`server.crt`, `server.key`) mit SANs für `127.0.0.1`, alle
  LAN-IPs, Tailscale-IPs und Hostnamen (`localhost`, `visible-ai.local`, Rechnername).
  Der Installer erzeugt keine Zertifikate selbst; er prüft nur den Health-Endpunkt mit
  `curl.exe -k`.
- **iOS/iPhone:** `ca.crt` (NUR `ca.crt`, niemals `ca.key`/`server.key`) aufs iPhone
  bringen. Die App stellt das CA-Zertifikat öffentlich unter `GET /ca.crt` bereit
  (`https://<SPOOKY-LAN-IP>:8443/ca.crt` in Safari öffnen, Zertifikatswarnung einmal
  akzeptieren, Profil öffnen/installieren); alternativ `ca.crt` auf den Share
  kopieren und in der Dateien-App öffnen. Danach Profil installieren
  (Einstellungen → Allgemein → VPN & Geräteverwaltung) und unter Einstellungen →
  Allgemein → Info → Zertifikatsvertrauen aktivieren. Anschließend
  `https://<SPOOKY-LAN-IP>:8443` in Safari öffnen und über Teilen → Zum Home-Bildschirm
  als PWA ablegen.
- **Windows-Browser:** Für `https://127.0.0.1:8443/admin` einmalig die
  Zertifikatswarnung akzeptieren oder `ca.crt` optional in den Benutzer-Root-Store
  importieren: `certutil -user -addstore Root "C:\Program Files\VisibleAI\data\certs\ca.crt"`.
- **Admin-Token:** `data\secrets.json` (Feld `admin_token`), wird von der App beim
  ersten Start erzeugt (ebenso `media_secret`, `pairing_salt`). Nicht weitergeben.
- **Pairing:** In der Admin-Konsole `/admin` Geräte koppeln (Pairing-Code/QR); der
  Server unterstützt Pairing-Codes mit TTL 15 Minuten (App-Logik).
- **Firewall:** einzige neue Regel `Visible AI (Mateo) HTTPS <Port>`, eingehend TCP,
  Profile `Private,Domain`, nicht `Public`. Andere Regeln werden nicht geändert.
  Tailscale-Interfaces werden von Windows typischerweise als privat eingestuft; der
  Installer ändert daran nichts.
- **Tailscale-Vorbereitung:** Server lauscht auf `0.0.0.0:8443`. Beim Dienststart
  liest Mateo `tailscale status --json` und übernimmt aus `Self` die bestätigten
  Tailscale-Adressen (IPv4/IPv6) und den `*.ts.net`-Namen in das TLS-Zertifikat.
  Nach dem Tailnet-Beitritt den Dienst als Admin neu starten
  (`Restart-Service VisibleAI`); der Installer muss dafür nicht erneut laufen.
  Die CA bleibt dabei
  normalerweise bestehen, sodass auf dem iPhone kein neues Profil nötig ist. Bei
  geänderter CA (z. B. CA abgelaufen/neu erzeugt) muss `ca.crt` erneut installiert
  werden. Zugriff dann über `https://<Tailscale-IP>:8443` bzw. den MagicDNS-Namen.
  Diagnose: `tailscale status --json` muss `BackendState: Running` anzeigen;
  Firefox/Safari müssen der Visible-AI-CA vertrauen. Vom iPhone zuerst Safari
  über Mobilfunk mit aktivem Tailscale testen, dann koppeln und Audio/Mikrofon
  ausprobieren. Keine öffentliche Portweiterleitung einrichten.

---

## 10. LLM, ASR, TTS, FFmpeg

### 10.1 LLM (Ollama)

- Endpunkt `http://127.0.0.1:11434/v1` (OpenAI-kompatibel), Modell
  `qwen3.5:4b-q4_K_M`. Prüfung über `GET /api/tags` (Namen `name`/`model`).
- Fehlt das Modell und ist `ollama.exe` vorhanden (PATH,
  `%LOCALAPPDATA%\Programs\Ollama`, `C:\Program Files\Ollama`), führt der Installer
  `ollama pull qwen3.5:4b-q4_K_M` aus. Das kann je nach Leitung dauern.
- Ist Ollama nicht erreichbar, startet der Installer – falls ein Windows-Dienst
  `Ollama` existiert – diesen und wartet bis 20 s. Sonst Warnung; Visible AI startet
  trotzdem, LLM-Anfragen schlagen fehl, bis Ollama läuft. Der Installer installiert
  Ollama nicht neu und ändert keine Ollama-Konfiguration.
- Prüfung im Betrieb: `curl.exe http://127.0.0.1:11434/api/tags` bzw. Admin-Konsole.

### 10.2 ASR (faster-whisper)

- `VISIBLE_ASR_BACKEND=faster-whisper` ist im Dienst-XML gesetzt.
- Pakete: `faster-whisper==1.2.1` (zieht `ctranslate2`, `av`, `tokenizers`,
  `huggingface-hub`, `onnxruntime`). Kein `mlx-whisper` (nur macOS/Apple Silicon).
- Modellgewichte lädt faster-whisper beim ersten Gebrauch von HuggingFace; als
  LocalSystem landet der Cache unter `HF_HOME=C:\ProgramData\VisibleAI\hf-cache`.
  Voraussetzung: Internetzugang beim ersten Start (oder Modell vorab in den Cache
  legen). Modellwahl über `VISIBLE_ASR_MODEL` (App-Default; nicht vom Installer
  gesetzt).
- GPU optional: `nvidia-cublas-cu12` + `nvidia-cudnn-cu12` (CUDA 12 + cuDNN 9,
  aktueller NVIDIA-Treiber); die DLL-Verzeichnisse müssen erreichbar sein (z. B. nach
  `<InstallDir>\bin` kopieren). Ohne diese Pakete läuft faster-whisper auf der CPU.

### 10.3 TTS (Piper)

- `piper-tts==1.9.1` (inkl. `onnxruntime` CPU).
- Stimmen liegen unter `assets\voices\de` und `assets\voices\es` und werden von der
  App (nicht vom Installer) geladen.
- Der Installer prüft auf echte Modelldateien (`*.onnx` ≥ 1 MB mit `.onnx.json`).
  Aktueller Projektstand (beim Staging geprüft): In `assets/voices/de` liegen echte
  Modelle (`de_DE-thorsten-high`, `de_DE-thorsten-medium`, `de_DE-karlsson-low`, je
  ~63–114 MB), in `assets/voices/es` `es_ES-davefx-medium` und
  `es_ES-sharvard-medium`. Frühere 15-Byte-Platzhalter wurden ersetzt. Fehlen echte
  Dateien, warnt der Installer und die jeweilige Sprachausgabe bleibt ohne Funktion,
  bis die Modelle ergänzt und der Installer erneut ausgeführt wurde.
- Die App wählt unter `assets/voices/de` bevorzugt `thorsten-high`, dann
  `thorsten-medium`; die `personality.voice`-Angabe in `config.json` ist auf Windows
  nur für die macOS-Sprachausgabe relevant.
- Piper läuft über `app/workers/piper_worker.py` (`piper`-Python-Paket, Alias
  `python -m piper` bzw. `piper.exe` in der venv).
- GPU optional: `onnxruntime-gpu<2` **anstelle** von `onnxruntime` (nicht parallel).

### 10.4 FFmpeg

- Installation über `winget install Gyan.FFmpeg` falls nicht vorhanden; die Binaries
  werden nach `C:\Program Files\VisibleAI\bin` kopiert, damit der Dienst sie über
  `PATH` findet.
- Encoder-Prüfung: `h264_nvenc` (NVIDIA), `h264_qsv` (Intel Quick Sync), `h264_amf`
  (AMD), `libx264` (Software-Fallback). Das Ergebnis steht im `Install.log`; die App
  erkennt und bevorzugt Hardware-Encoder selbst (`server_video.prefer_hardware` in
  `config.json`).
- Hinweis: Ein vorhandenes FFmpeg auf dem PC wird wiederverwendet (Kopie), nicht
  deinstalliert oder verändert.

### 10.5 Wake Word (Vosk)

- `app/wake.py` nutzt das Paket `vosk==0.3.45` (wheel `vosk-0.3.45-py3-none-win_amd64.whl`)
  und lokale Modelle unter `assets/voices/vosk/vosk-model-*`
  (`vosk-model-small-de-0.15`, `vosk-model-small-es-0.42`; im Projekt vorhanden,
  ~149 MB). Das Staging kopiert `assets/voices` komplett, also inklusive `vosk/`.
- Der Installer prüft die Vosk-Modelle und warnt, falls sie fehlen (dann ist nur die
  Wake-Word-Erkennung deaktiviert). Es werden keine Cloud-Dienste verwendet.
- Die App importiert `vosk` beim Start von `app.main` (Importtest im Installer
  enthält `vosk` und `piper`).

### 10.6 `requirements-windows.txt`

Gepinnte Pakete (Python 3.11, 64-bit Windows-Wheels vorhanden):
`fastapi 0.168.1`, `uvicorn[standard] 0.57.0`, `python-multipart 0.0.34`,
`httpx 0.29.0`, `cryptography 51.0.1`, `pillow 13.0.0`, `numpy 2.4.6`, `qrcode 8.2`,
`psutil 7.2.2`, `soundfile 0.14.0`, `piper-tts 1.9.1`, `faster-whisper 1.2.1`,
`vosk 0.3.45`.
Bewusst nicht enthalten: `mlx-whisper`, `torch`, `ffmpeg-python` (die App ruft die
FFmpeg-CLI direkt auf). Optionale GPU-Pakete sind auskommentiert dokumentiert.
Hinweis: pip löst Abhängigkeiten (z. B. `ctranslate2`, `onnxruntime`, `av`) passend
zur Python-3.11-Windows-Umgebung auf. Der Importtest des Installers prüft:
`fastapi, uvicorn, cryptography, multipart, httpx, PIL, numpy, qrcode, psutil,
soundfile, faster_whisper, piper, vosk`.

---

## 11. Energieeinstellungen

Der Installer verändert **keine** Energieeinstellungen; er protokolliert nur das
aktive Schema (`powercfg /getactivescheme`). Monitor-Aus ist unkritisch; Standby oder
Ruhezustand würden den Server-Dienst unterbrechen. Windows Update wird ebenfalls nicht
verändert (Windows kann nach Updates neu starten; der Dienst ist auf Automatisch und
startet nach dem Boot wieder, der Watchdog prüft alle 5 Minuten).

Optionen für den Admin auf dem Spooky-PC (bewusst manuell, nicht automatisch):

1. **Empfohlen – Windows-Einstellungen anpassen** (Netzbetrieb):
   Einstellungen → System → Energie und Akku → Bildschirm, Standby und Ruhezustand:
   Standby/Ruhezustand auf „Nie“ (Monitor-Aus z. B. 10–15 Minuten erlauben).
   Alternativ per Admin-CMD:
   ```bat
   powercfg /change monitor-timeout-ac 15
   powercfg /change standby-timeout-ac 0
   powercfg /change hibernate-timeout-ac 0
   ```
   Rückgängig machen: Werte wieder auf die vorherigen Zeiten setzen (vorher mit
   `powercfg /query` bzw. in den Einstellungen ablesen).
2. **`powercfg /requestsoverride`** – gezielter Umgang mit Schlaf-Anforderungen:
   Mit `powercfg /requestsoverride` kann man Power-Requests eines Prozesses/Dienstes
   ignorieren, damit z. B. alte/verwaiste Anforderungen den Standby nicht dauerhaft
   blockieren, oder (je nach Ziel) Anforderungen gezielt steuern. Beispiele:
   ```bat
   powercfg /requestsoverride SERVICE VisibleAI System
   powercfg /requestsoverride PROCESS python.exe System
   powercfg /requestsoverride            :: aktuelle Overrides anzeigen
   powercfg /requestsoverride PROCESS python.exe      :: Override entfernen (leerer Request)
   ```
   Ein Override ist **kein** generelles „PC bleibt wach“-Mittel, sondern greift nur in
   die Schlaf-Logik ein; falsche Overrides können Schlaf verhindern oder ermöglichen.
   Der Installer und der Watchdog setzen keine Overrides – die App verhindert Standby
   nicht und hält auch keine Sperre. Wer `requestsoverride` nutzen will, sollte die
   Wirkung mit `powercfg /requests` und `powercfg /requestsoverride` überprüfen.
3. **Dienst-Ansatz:** Soll der PC trotz Energiesparplan wach bleiben, kann eine
   separate, bewusst eingerichtete Aufgabe/ein Tool `SetThreadExecutionState`
   (ES_SYSTEM_REQUIRED) halten, solange der Health-Check OK ist – nicht Bestandteil
   dieses Pakets. Die sauberste Lösung bleibt Option 1.

---

## 12. Upgrade, Update, Uninstall

- **Update:** neues Staging auf den Share → auf Spooky `Install-Spooky.cmd` erneut
  ausführen. Der Installer stoppt/entfernt den Dienst, aktualisiert App-Dateien
  (robocopy ohne `data`), pip-Pakete, WinSW, XML, Aufgaben und Firewall-Regel und
  startet den Dienst neu. `data\` bleibt unverändert.
- **Deinstallation** (`Uninstall-VisibleAI.ps1`, self-elevating, Log
  `C:\ProgramData\VisibleAI\Logs\Uninstall.log`):
  - stoppt/entfernt Dienst `VisibleAI` (WinSW uninstall / `sc delete`)
  - entfernt `\VisibleAI\Watchdog` und `\VisibleAI\Backup` (und leeren Ordner
    `\VisibleAI`)
  - entfernt nur Firewall-Regeln mit DisplayName `Visible AI (Mateo) HTTPS *`
  - entfernt `Mateo Admin.url`
  - löscht Programdateien unter `C:\Program Files\VisibleAI`, **behält** aber
    `data\` sowie `C:\ProgramData\VisibleAI` (Logs, Backups)
  - `-PurgeData`: löscht zusätzlich `data\`, `C:\ProgramData\VisibleAI` und den
    Staging-Cache; Programmordner komplett
  - Jellyfin, SMB/Seagate, Ollama, Home Assistant, Tailscale, Windows Update und
    fremde Firewall-Regeln werden nicht angefasst
  - Exitcodes: 0 Erfolg, 1 Fehler, 2 UAC abgebrochen, 15 Dienst nicht entfernbar.

---

## 13. Diagnose und Troubleshooting

```powershell
# Dienststatus und letzte Fehler
Get-Service VisibleAI | Format-List Name, Status, StartType
Get-Content C:\ProgramData\VisibleAI\Logs\WinSW.err.log -Tail 60
Get-Content C:\ProgramData\VisibleAI\Logs\WinSW.out.log -Tail 60

# Health-Endpunkt (Zertifikat selbstsigniert)
curl.exe -k -i https://127.0.0.1:8443/api/health

# Aufgaben
Get-ScheduledTask -TaskPath "\VisibleAI\" | Format-Table TaskName, State
Start-ScheduledTask -TaskPath "\VisibleAI\" -TaskName "Watchdog"
Start-ScheduledTask -TaskPath "\VisibleAI\" -TaskName "Backup"

# Firewall (nur eigene Regel)
Get-NetFirewallRule -DisplayName "Visible AI (Mateo) HTTPS *" | Format-List DisplayName, Enabled, Profile, Direction, Action, PortFilter

# Watchdog-/Backup-Logs
Get-Content C:\ProgramData\VisibleAI\Logs\Watchdog.log -Tail 30
Get-Content C:\ProgramData\VisibleAI\Logs\Backup.log -Tail 30

# Dienstkonfiguration / Effektivwerte
Get-Content "C:\Program Files\VisibleAI\visible-ai-service.xml"
& "C:\Program Files\VisibleAI\bin\ffmpeg.exe" -hide_banner -encoders | Select-String "h264_(nvenc|qsv|amf)|libx264"
curl.exe -s http://127.0.0.1:11434/api/tags

# Admin-Token (geheim halten)
(Get-Content "C:\Program Files\VisibleAI\data\secrets.json" -Raw | ConvertFrom-Json).admin_token
```

| Symptom | Wahrscheinliche Ursache | Maßnahme |
|---|---|---|
| Exitcode 4 | `app\main.py` fehlt im Paket | Windows-fähigen App-Stand stagen, Installer erneut ausführen |
| Exitcode 16 | Dienst startet nicht oder `/api/health` antwortet nicht | `WinSW.err.log`, `data\logs\`, Port in `config.json`, `app.main` prüfen |
| Exitcode 11 | pip/Netzwerk/Proxy | Netzwerk prüfen, `Install.log` lesen, erneut ausführen |
| Exitcode 13 | FFmpeg | `winget install --id Gyan.FFmpeg -e` oder `ffmpeg.exe`/`ffprobe.exe` nach `bin\` kopieren |
| Exitcode 14 | WinSW-Download/-Hash | `WinSW-x64.exe` (v2.15.0) nach `deploy\windows\bin\` legen |
| Exitcode 15 | Dienst hängt/Dateien gesperrt | `sc.exe delete VisibleAI`, ggf. Neustart, Installer erneut |
| iPhone: Zertifikat nicht vertrauenswürdig | Profil nicht aktiviert oder IP nicht im SAN | Zertifikatsvertrauen aktivieren; Dienst neu starten/Installer erneut; `ca.crt` neu installieren |
| Tailscale-Zugriff scheitert | Tailscale-IP nicht im Serverzertifikat oder Netzprofil öffentlich | Dienst neu starten (Zertifikat), Tailscale-Netz auf „Privat“ prüfen |
| Keine deutsche Stimme | `assets\voices\de` leer/Platzhalter | echte Piper-Modelle ergänzen, Installer erneut ausführen |
| LLM antwortet nicht | Ollama nicht gestartet/Modell fehlt | `Get-Service Ollama`, `ollama list`, `ollama pull qwen3.5:4b-q4_K_M` |
| Backup fehlt | Aufgabe noch nicht gelaufen / Fehler | `Backup.log`, manuell `Start-ScheduledTask`, Pfade in `deploy-config.json` prüfen |

---

## 14. Transfer-Checkliste (Mac → Spooky)

1. **Stimmen/Wake-Modelle prüfen**: echte `de_DE-*.onnx` + `.onnx.json` (> 1 MB) in
   `assets/voices/de` sowie `assets/voices/vosk/vosk-model-*` (im aktuellen
   Projektstand vorhanden; das Staging-Skript prüft die deutsche Stimme und warnt
   bei Platzhaltern).
2. **Windows-fähigen App-Stand sicherstellen**: `app/main.py` vorhanden, Windows-Pfade
   für TLS (OpenSSL), LAN-IPs (`get_lan_ips`/`get_local_hostnames`),
   faster-whisper (`VISIBLE_ASR_BACKEND`), Piper, Ollama, Video-Encoder
   (`nvenc`/`qsv`/`amf`/`libx264`).
3. **Staging**:
   ```bash
   cd "$HOME/Visible AI"
   deploy/windows/stage-to-spooky.sh
   ```
   Kopiert `app/`, `web/`, `assets/avatar/`, `assets/rig/`,
   `assets/voices/` (inkl. `vosk/`), `tools/*.py|*.swift|rig_spec.json`,
   `requirements-windows.txt`, `deploy/windows/`, `docs/WINDOWS_SPOOKY.md`; prüft
   `app/main.py`, Stimmen und dass keine Secrets im Ziel liegen.
4. **Auf Spooky (einmalig, als Admin)**: `\\<SPOOKY-LAN-IP>\Seagate\VISIBLE_AI\SpookyPC\deploy\windows\Install-Spooky.cmd`
   doppelklicken, UAC bestätigen, Exitcode 0 abwarten.
5. **Verifizieren**: Health-Endpunkt, Dienst, Aufgaben, Firewall-Regel, Logs
   (Abschnitt 13), Watchdog- und Backup-Task einmal manuell starten.
6. **iPhone**: `ca.crt` installieren/vertrauen, PWA hinzufügen, Pairing über
   Admin-Konsole.
7. **Optional**: Tailscale installieren, Dienst neu starten, Tailscale-URL testen;
   Energieeinstellungen manuell auf „Nie“ (Netzbetrieb) setzen.

---

## 15. Grenzen dieses Pakets (ehrliche Einordnung)

- **Kein Remote-Zugang, nichts auf Spooky ausgeführt:** Hardware (CPU, GPU, RAM,
  freier Speicher), vorhandene Python-/FFmpeg-/Ollama-Installationen und die
  tatsächliche Windows-Umgebung sind unbekannt und werden erst beim Installer-Lauf
  erfasst. Die Skripte wurden auf dem Mac nur mit dem PowerShell-Parser auf Syntax
  geprüft (kein echtes Windows-Testlauf), logische Fehler beim ersten Einsatz auf
  Spooky sind daher nicht vollständig auszuschließen; `Install.log` und Exitcodes
  unterstützen die Diagnose.
- **App-Code im Projektstand:** `app/main.py` und `web/` sind vorhanden; mehrere
  Module waren beim Prüfstand aber noch macOS-spezifisch (siehe Abschnitt 2:
  `config.py` LAN-IPs/Hostnames, `security.py` OpenSSL-Pfad, `video.py`
  VideoToolbox, `asr.py`/`asr_worker.py` MLX). Ohne vollständigen Windows-Port
  bricht der Installer mit Exitcode 4 ab (fehlendes `app/main.py`) oder der
  Health-Check schlägt mit Exitcode 16 fehl. Das Deployment-Paket kann den
  App-Code nicht ersetzen.
- **Stimmen/Wake-Modelle:** Deutsche und spanische Piper-Modelle sowie die
  Vosk-Modelle waren beim Staging als echte Dateien vorhanden (Gesamtgröße
  `assets/voices` ~523 MB). Fehlen sie künftig, warnt der Installer; TTS bzw.
  Wake Word sind dann entsprechend eingeschränkt.
- **Vosk:** `vosk==0.3.45` ist in `requirements-windows.txt` ergänzt; die
  Wake-Word-Modelle werden über `assets/voices/vosk` mitgestaged.
- **WinSW `autoRefresh`:** In WinSW 2.15.0 nicht vorhanden; Wiederherstellung läuft
  über `<onfailure>`, `sc.exe failure` und den Watchdog.
- **Zertifikatserzeugung:** erfolgt durch die App (nicht durch den Installer);
  Voraussetzung ist ein funktionierendes `openssl.exe` auf dem Spooky-PC und eine
  Windows-fähige `security.py`.
- **Watchdog-Zeitfenster:** Die Aufgabe ist auf 3650 Tage ab Installation terminiert
  (praktisch dauerhaft); nach Jahrzehnten oder bei Aufgaben-Reset genügt ein erneuter
  Installer-Lauf.
- **Backup-Seagate-Kopie:** hängt von der Laufwerkserkennung (Volume-Label „Seagate“
  oder `<Laufwerk>:\VISIBLE_AI` auf einem Nicht-Systemlaufwerk) ab. Wird das Laufwerk
  nicht erkannt, bleibt das lokale Backup unter `C:\ProgramData\VisibleAI\Backups`
  voll funktionsfähig; die Erkennung kann in `Backup.ps1` angepasst werden.
- **`C:\Program Files\VisibleAI\data`:** Daten liegen bewusst im Programmordner
  (Vorgabe), nicht unter `ProgramData`. Ein `-PurgeData` in der Deinstallation löscht
  sie; ohne diesen Schalter bleiben sie erhalten.

---

## 16. Nächste Schritte für die einmalige Admin-Ausführung auf Spooky

1. Auf dem Mac: deutsche Piper-Stimme in `assets/voices/de` ablegen und den
   Windows-fähigen App-Stand (inkl. `app/main.py`) sicherstellen.
2. Staging erneut ausführen:
   `deploy/windows/stage-to-spooky.sh` → Ziel `/Volumes/Seagate/VISIBLE_AI/SpookyPC`.
3. Auf dem Spooky-PC als Admin (UAC): Explorer →
   `\\<SPOOKY-LAN-IP>\Seagate\VISIBLE_AI\SpookyPC\deploy\windows\Install-Spooky.cmd`
   doppelklicken, UAC bestätigen, auf „Exitcode: 0“ warten.
4. Bei Warnungen/Fehlern: `C:\ProgramData\VisibleAI\Logs\Install.log` prüfen; Ursache
   beheben; `Install-Spooky.cmd` erneut starten (idempotent).
5. Danach: `hardware.json` und `Install.log` ansehen (dokumentiert die erstmals
   erfasste Hardware), Watchdog-/Backup-Task einmal manuell starten, iPhone-CA
   installieren, PWA hinzufügen, Pairing in der Admin-Konsole durchführen.
6. Optional: Tailscale installieren + Dienst neu starten; Energieeinstellungen
   manuell auf „Nie“ (Netzbetrieb) setzen.

---

## NACHTRAG (15.12.2026) – Windows-Port im App-Code umgesetzt, Laufzeit auf Spooky weiterhin offen

Der zuvor in Abschnitt 2/15 dokumentierte Zwischenstand („App-Code noch nicht Windows-fähig“) ist überholt:

- **TLS (`app/security.py`)**: CA-/Server-Zertifikate werden jetzt vollständig in reinem Python mit `cryptography` erzeugt (RSA 3072/2048, SHA-256, SANs inkl. LAN-IPs, 397 Tage Serverzertifikat). Kein OpenSSL-CLI, kein `scutil`/`ipconfig` nötig. Auf dem Mac verifiziert.
- **ASR (`app/asr.py`, `app/workers/asr_worker_fw.py`)**: `VISIBLE_ASR_BACKEND=faster-whisper` wird ausgewertet; auf Windows/Linux startet der faster-whisper-Worker (CPU int8 oder CUDA automatisch, Modell `VISIBLE_FW_MODEL`, Default `small`). MLX bleibt der macOS-arm64-Default.
- **Video (`app/video.py`)**: erkennt `h264_videotoolbox`, `h264_nvenc`, `h264_qsv`, `h264_amf` und fällt automatisch auf `libx264` zurück; `ffmpeg` wird in `PATH` oder `<InstallDir>\bin\ffmpeg.exe` gesucht. Auf dem Mac weiterhin mit VideoToolbox verifiziert; NVENC/QSV/AMF sind **nicht auf Windows-Hardware getestet**.
- **TTS**: Auf Windows greift automatisch Piper (`de_DE-thorsten-high` + `es_ES-davefx-medium`, Worker `app/workers/piper_worker.py`); AVSpeech wird nur auf macOS verwendet.
- **Wake Word**: Vosk-Modelle DE/ES sind im Paket (`assets/voices/vosk`), `requirements-windows.txt` enthält `vosk`.
- **Netzwerk**: UDP-Socket-Route liefert die LAN-IP auch unter Windows; `ipconfig`/`scutil` werden nur auf macOS aufgerufen und scheitern unter Windows still.
- **Paket erneut gestaget** nach `/Volumes/Seagate/VISIBLE_AI/SpookyPC` (inkl. Web-PWA/Admin, Szenen-Artworks, Icons, Outfits-Platzhalter, Stimmen). Keine `data/`, Secrets oder Keys im Paket.

**Weiterhin NICHT ausgeführt:** Installation/Start auf dem Spooky-PC (kein Admin-/Remote-Zugang vom Mac; `<SMB-BENUTZER>` ist kein Administrator, SCM/RPC und Admin-Shares verweigert). Einmalig auf dem Spooky-PC als Administrator ausführen (z. B. per Chrome Remote Desktop):

```text
\\<SPOOKY-LAN-IP>\Seagate\VISIBLE_AI\SpookyPC\deploy\windows\Install-Spooky.cmd
```

Danach prüfen: `C:\ProgramData\VisibleAI\Logs\Install.log`, `hardware.json`, `https://127.0.0.1:8443/api/health`, Dienst `VisibleAI`, Tasks `\VisibleAI\Watchdog` und `\VisibleAI\Backup`, erster Ollama-Modellabruf und faster-whisper-Modell-Download. Erst danach kann der Mac-Dienst abgeschaltet und der Spooky-PC als Primärserver freigegeben werden. Die alten Abschnitte 2 und 15 sind insoweit historisch zu lesen.
