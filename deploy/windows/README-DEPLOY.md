# Visible AI (Mateo) – Deployment auf dem Spooky-PC

Technische Übertragungs- und Installationsanleitung für das Windows-Paket.
Die Laien-Anleitung für den PC selbst liegt in [`README.txt`](README.txt); die
vollständige technische Dokumentation in [`docs/WINDOWS_SPOOKY.md`](../../docs/WINDOWS_SPOOKY.md).

- Zielsystem: Spooky-PC, Windows 11 (Build 26100), Hostname `<SPOOKY-HOSTNAME>`, LAN-IP `<SPOOKY-LAN-IP>`
- Installationsordner: `C:\Program Files\VisibleAI`
- Zustands-/Logordner: `C:\ProgramData\VisibleAI`
- URL: `https://127.0.0.1:8443` bzw. `https://<SPOOKY-LAN-IP>:8443` (Admin: `/admin`)
- Staging-Ziel auf dem Seagate-Share: `/Volumes/Seagate/VISIBLE_AI/SpookyPC`
  (Windows-Pfad: `\\<SPOOKY-LAN-IP>\Seagate\VISIBLE_AI\SpookyPC`)

---

## 1. Inhalt dieses Ordners (`deploy/windows/`)

| Datei | Zweck |
|---|---|
| `Install.cmd` | Doppelklick-Installer (startet `Install-VisibleAI.ps1`, UAC-Selbst-Elevation, Fenster bleibt offen) |
| `Install-Spooky.cmd` | Starter für den Spooky-PC: kopiert das Paket vom Share lokal nach `%LOCALAPPDATA%\VisibleAI\Staging` und startet dort den Installer (funktioniert auch, wenn der Admin-Prozess keinen SMB-Zugriff hat) |
| `Install-VisibleAI.ps1` | Idempotenter Haupt-Installer (Hardware, Python 3.11, venv, pip, App-Kopie, FFmpeg, Ollama, Config, WinSW-Dienst, Firewall, Watchdog, Backup, Desktop-Verknüpfung, Health-Check) |
| `Uninstall-VisibleAI.ps1` | Entfernt Dienst, Aufgaben, eigene Firewall-Regel, Verknüpfung und Programmdateien; `-PurgeData` löscht zusätzlich Daten/Logs/Backups |
| `Watchdog.ps1` | Aufgabe `\VisibleAI\Watchdog` (alle 5 Minuten, SYSTEM): Health-Check, Dienststart/-neustart, RAM/CPU-Logging |
| `Backup.ps1` | Aufgabe `\VisibleAI\Backup` (täglich 03:30, SYSTEM): ZIP-Backup inkl. SQLite-Backup-API/WAL, 14 Tage Aufbewahrung, Seagate-Kopie |
| `Restore-Backup.ps1` | Spielt ein Backup-ZIP zurück (Dienst stoppen, Dateien ersetzen, Health-Check) |
| `visible-ai-service.xml` | WinSW-Konfigurations-Template mit `{{...}}`-Platzhaltern; der Installer ersetzt sie und schreibt `C:\Program Files\VisibleAI\visible-ai-service.xml` |
| `bin/WinSW-x64.exe` | WinSW v2.15.0 (MIT), 64-bit, SHA256 `224bc2a25e9a7897cd465fa77e1e042d8fe317e48ab45c6f8ae1f15452f8f99a` |
| `bin/WinSW-LICENSE.txt` | MIT-Lizenz von WinSW |
| `README.txt` | Laienanleitung für den Spooky-PC |
| `README-DEPLOY.md` | Diese Anleitung |
| `stage-to-spooky.sh` | Staging-Skript für den Mac: kopiert das Paket auf `/Volumes/Seagate/VISIBLE_AI/SpookyPC` |

Weitere Dateien im Projekt:

- `requirements-windows.txt` (Projektwurzel): Windows-Pakete für Python 3.11 (ohne `mlx-whisper`, ohne `torch`; enthält u. a. `piper-tts`, `faster-whisper` und `vosk`)
- `docs/WINDOWS_SPOOKY.md`: technische Gesamtdokumentation

---

## 2. Staging auf dem Seagate-Share (auf dem Mac)

Voraussetzungen: Der Share ist gemountet (`/Volumes/Seagate`, z. B. Finder → „Mit Server verbinden“ → `smb://<SPOOKY-LAN-IP>/Seagate`), Schreibzugriff auf `/Volumes/Seagate/VISIBLE_AI` besteht.

```bash
cd "$HOME/Visible AI"
chmod +x deploy/windows/stage-to-spooky.sh
deploy/windows/stage-to-spooky.sh
```

Ziel: `/Volumes/Seagate/VISIBLE_AI/SpookyPC` (alternativ anderes Ziel als 1. Argument oder `SPOOKY_DEST=...`).

Das Skript kopiert per `rsync` **nur**:

- `app/` (ohne `__pycache__`)
- `web/`
- `assets/avatar/`
- `assets/rig/atlas/`
- `assets/voices/` (`de/`, `es/` und `vosk/` mit den Wake-Word-Modellen)
- `tools/*.py`, `tools/*.swift`, `tools/rig_spec.json` (keine Mac-Binärdateien, kein `talkinghead-src`)
- `requirements-windows.txt`
- `deploy/windows/` (komplett, inkl. `bin/WinSW-x64.exe`)
- `docs/WINDOWS_SPOOKY.md`

**Nicht kopiert** (bewusst, Datenschutz/Sicherheit): `data/`, `.venv/`, `tmp/`, `tools/talkinghead-src/`, `data/secrets.json`, `data/visible.db`, `data/certs/` sowie `.DS_Store`/`._*`.

Ergebnisstruktur auf dem Share:

```
\\<SPOOKY-LAN-IP>\Seagate\VISIBLE_AI\SpookyPC\
├── app\
├── web\
├── assets\
│   ├── avatar\
│   ├── rig\atlas\
│   └── voices\de\, voices\es\  und  voices\vosk\ (Wake Word)
├── tools\                         (*.py, *.swift, rig_spec.json)
├── deploy\windows\                (Installer, Skripte, bin\WinSW-x64.exe, READMEs)
├── docs\WINDOWS_SPOOKY.md
└── requirements-windows.txt
```

Das Skript prüft am Ende:

- ob versehentlich `data/secrets.json`, `data/visible.db`, `data/certs`, `.venv`, `tmp` oder `tools/talkinghead-src` im Ziel liegen,
- ob `app/main.py` vorhanden ist (sonst bricht der Installer mit Exitcode 4 ab),
- ob eine gültige deutsche Piper-Stimme (`*.onnx` > 1 MB + `.onnx.json`) in `assets/voices/de` liegt.

**Nach jeder Änderung an App, Assets, Stimmen oder Deploy-Skripten** das Staging erneut ausführen. `rsync --delete` hält die gespiegelten Ordner sauber (in `deploy/windows` und `tools` werden veraltete Dateien entfernt).

> Hinweis: Der deutsche Stimmen-Ordner muss echte Piper-ModellDateien enthalten (z. B. `de_DE-thorsten-medium.onnx` + `.onnx.json`). Platzhalterdateien werden vom Installer erkannt und mit einer Warnung gemeldet; die Installation läuft dann ohne deutsche TTS weiter, bis die Stimme ergänzt und der Installer erneut ausgeführt wurde.

---

## 3. Installation auf dem Spooky-PC (einmalig, als Admin)

### Variante A – direkt vom Share (empfohlen)

1. Auf dem Spooky-PC im Explorer öffnen:
   `\\<SPOOKY-LAN-IP>\Seagate\VISIBLE_AI\SpookyPC\deploy\windows`
2. `Install-Spooky.cmd` doppelklicken.
   - Das Skript kopiert das Paket lokal nach `%LOCALAPPDATA%\VisibleAI\Staging` (robocopy, ohne `.venv`, `data`, `tmp`, `talkinghead-src`).
   - Danach startet es `%LOCALAPPDATA%\VisibleAI\Staging\deploy\windows\Install-VisibleAI.ps1 -Source "%LOCALAPPDATA%\VisibleAI\Staging"`.
   - Der Installer fordert per UAC Administratorrechte an (Dialog bestätigen).
3. Fenster offen lassen, bis „Installation erfolgreich abgeschlossen“ und „Exitcode: 0“ erscheinen.

### Variante B – Paket lokal kopieren (Fallback bei SMB-/Berechtigungsproblemen)

1. Ordner `SpookyPC` vom Share komplett nach z. B. `C:\Temp\SpookyPC` kopieren.
2. `C:\Temp\SpookyPC\deploy\windows\Install-Spooky.cmd` (oder `Install.cmd`) doppelklicken.

### Variante C – aus einem lokalen Projektordner (Entwicklung)

`deploy\windows\Install.cmd` doppelklicken; `-Source` ist standardmäßig `Skriptordner\..\..` (Projektwurzel). `data`, `.venv`, `tmp`, `__pycache__`, `talkinghead-src` werden nicht kopiert.

### Ablauf des Installers (`Install-VisibleAI.ps1`)

1. **Hardware**: CPU, RAM, GPU (`Win32_VideoController`), OS, freier Speicher, IPs → `C:\ProgramData\VisibleAI\Logs\Install.log` und `C:\ProgramData\VisibleAI\hardware.json`.
2. **Python 3.11**: sucht `py -3.11`, `python` 3.11 oder Standardpfade; sonst `winget install Python.Python.3.11` (Fallback: offizieller python.org-Installer 3.11.9).
3. **venv**: `C:\Program Files\VisibleAI\.venv` (wird bei Bedarf neu erstellt), `pip install -r requirements-windows.txt`, Importtest der Pflichtpakete.
4. **App-Kopie**: robocopy von `-Source` nach `C:\Program Files\VisibleAI` (ohne `.venv`, `data`, `tmp`, `__pycache__`, `.git`, `talkinghead-src`); `data` wird bei Upgrades nie angefasst.
5. **FFmpeg**: sucht vorhandenes `ffmpeg.exe` (PATH, WinGet Links, WinGet Packages, Chocolatey, `C:\ffmpeg`), sonst `winget install Gyan.FFmpeg`; kopiert `ffmpeg.exe` + `ffprobe.exe` nach `C:\Program Files\VisibleAI\bin` (damit auch der SYSTEM-Dienst sie findet) und prüft `h264_nvenc`, `h264_qsv`, `h264_amf`, `libx264`.
6. **Ollama**: prüft `http://127.0.0.1:11434/api/tags` (startet ggf. den Dienst `Ollama`), zieht bei Bedarf `ollama pull qwen3.5:4b-q4_K_M`. Nicht erreichbar → Warnung, Installation läuft weiter.
7. **Konfiguration**: falls `C:\Program Files\VisibleAI\data\config.json` fehlt, wird eine UTF-8-Datei (ohne BOM) mit `llm.provider="ollama"`, `base_url="http://127.0.0.1:11434/v1"`, `model="qwen3.5:4b-q4_K_M"`, `auto_start_lmstudio=false`, `external_consent=false`, `server.host="0.0.0.0"`, `port=8443` und Piper-Standardstimmen geschrieben. Vorhandene `config.json` wird nie überschrieben (Port wird daraus übernommen, falls `-Port` nicht explizit gesetzt wurde).
8. **WinSW**: nutzt `deploy\windows\bin\WinSW-x64.exe` (SHA256-geprüft) oder lädt `https://github.com/winsw/winsw/releases/download/v2.15.0/WinSW-x64.exe` (SHA256-geprüft). Kopiert nach `C:\Program Files\VisibleAI\WinSW.exe`, erzeugt `visible-ai-service.xml` (aus Template) und legt `WinSW.xml` als Hardlink/Kopie daneben (WinSW 2.x findet seine Konfiguration über den Exe-Namen). Ein vorhandener Dienst wird gestoppt und neu registriert.
9. **Dienst**: `WinSW.exe install`, `sc config VisibleAI start= auto`, `sc failure VisibleAI reset= 86400 actions= restart/5000/restart/10000/restart/30000`, `sc failureflag VisibleAI 1`.
10. **Watchdog/Backup**: kopiert `Watchdog.ps1`, `Backup.ps1`, `Restore-Backup.ps1` nach `C:\Program Files\VisibleAI\scripts`, schreibt `deploy-config.json`, registriert `\VisibleAI\Watchdog` (alle 5 min, SYSTEM, höchste Rechte) und `\VisibleAI\Backup` (täglich 03:30, SYSTEM).
11. **Firewall**: entfernt nur die eigene Regel `Visible AI (Mateo) HTTPS <Port>` und legt sie neu an: eingehend TCP, Profile `Private,Domain`, nicht `Public`.
12. **Energie**: nur lesende Protokollierung (`powercfg /getactivescheme`), keine Änderung.
13. **Desktop**: `C:\Users\Public\Desktop\Mateo Admin.url` → `https://127.0.0.1:<Port>/admin`.
14. **Start + Health**: startet den Dienst, wartet bis zu 180 s auf HTTP 200 von `https://127.0.0.1:<Port>/api/health` (`curl.exe -k`), zeigt bei Fehler die letzten Zeilen von `WinSW.out.log`/`WinSW.err.log`.
15. **Stimmen-Check** und Zusammenfassung (URLs, Pairing-Hinweis, Logpfade, Warnungen, Exitcode).

### Exitcodes

| Code | Bedeutung |
|---:|---|
| 0 | Erfolg |
| 1 | unerwarteter Fehler (Details in `Install.log`) |
| 2 | UAC abgebrochen / keine Adminrechte |
| 4 | Quellordner unvollständig (`app\main.py`, `requirements-windows.txt` fehlt) |
| 10 | Python 3.11 konnte nicht bereitgestellt werden |
| 11 | venv- oder pip-Installation fehlgeschlagen |
| 12 | Kopieren der Anwendung fehlgeschlagen |
| 13 | FFmpeg fehlt / nicht installierbar |
| 14 | WinSW nicht ladbar/verifizierbar |
| 15 | Dienst nicht installier-/registrierbar |
| 16 | Health-Check nach 180 s fehlgeschlagen |
| 17 | geplante Aufgaben nicht registrierbar |

Der Installer ist idempotent: bei jedem Fehler Ursache beheben und einfach erneut starten. `Install.log` wird bei > 20 MB nach `Install.log.1` rotiert.

---

## 4. Nach der Installation prüfen

Auf dem Spooky-PC (Admin-PowerShell):

```powershell
Get-Service VisibleAI | Format-List Name, Status, StartType
curl.exe -k -i https://127.0.0.1:8443/api/health
Get-ScheduledTask -TaskPath "\VisibleAI\" | Format-Table TaskName, State
Get-NetFirewallRule -DisplayName "Visible AI (Mateo) HTTPS *" | Format-List DisplayName, Enabled, Profile, Direction, Action
Get-Content C:\ProgramData\VisibleAI\Logs\Install.log -Tail 40
Get-Content C:\ProgramData\VisibleAI\Logs\WinSW.err.log -Tail 40
Get-Content C:\ProgramData\VisibleAI\hardware.json
```

- **Watchdog sofort testen**: `Start-ScheduledTask -TaskPath "\VisibleAI\" -TaskName "Watchdog"`, danach `C:\ProgramData\VisibleAI\Logs\Watchdog.log` prüfen (RAM/CPU-Werte, „OK: Health-Check erfolgreich“).
- **Backup sofort testen**: `Start-ScheduledTask -TaskPath "\VisibleAI\" -TaskName "Backup"`, danach `C:\ProgramData\VisibleAI\Backups\visible-ai-*.zip` und `Backup.log` prüfen.
- **iPhone**: `https://<SPOOKY-LAN-IP>:8443` öffnen; CA-Zertifikat `C:\Program Files\VisibleAI\data\certs\ca.crt` installieren (Details in `README.txt`, Abschnitt 4).
- **Pairing**: Admin-Konsole `https://127.0.0.1:8443/admin`, Token aus `C:\Program Files\VisibleAI\data\secrets.json`.
- **Falls der Health-Check fehlschlägt**: `WinSW.err.log` und `data\logs\` prüfen; Ursache im App-Code/Config beheben, dann `Restart-Service VisibleAI` oder Installer erneut ausführen.

---

## 5. Update, Wiederherstellung, Deinstallation

- **Update**: Staging erneut ausführen, auf Spooky `Install-Spooky.cmd` erneut starten. Code/Pakete/Dienst werden aktualisiert, `data\` bleibt erhalten.
- **Backup zurückspielen**:
  ```powershell
  powershell -ExecutionPolicy Bypass -File "C:\Program Files\VisibleAI\scripts\Restore-Backup.ps1" -BackupPath "C:\ProgramData\VisibleAI\Backups\visible-ai-YYYYMMDD-HHMMSS.zip"
  ```
  (mit `-Force` ohne Rückfrage; legt vorher automatisch ein Sicherheitsbackup an, außer `-SkipSafetyBackup`).
- **Deinstallation** (Daten bleiben):
  ```powershell
  powershell -ExecutionPolicy Bypass -File "C:\Program Files\VisibleAI\deploy\windows\Uninstall-VisibleAI.ps1"
  ```
  Mit `-PurgeData` werden zusätzlich `data\`, `C:\ProgramData\VisibleAI` (Logs, Backups, HF-Cache, Hardwarebericht) und der Staging-Cache gelöscht. Jellyfin, SMB, Ollama, Home Assistant, Tailscale und fremde Firewall-Regeln werden nie angefasst.

---

## 6. Sicherheit & Secrets

- Auf dem Share/Staging liegen **keine** Secrets: kein `data/secrets.json`, keine `visible.db`, keine Zertifikate oder privaten Schlüssel.
- `secrets.json` und `data\certs\ca.key` / `server.key` entstehen erst auf dem Spooky-PC beim ersten Dienststart. Backups enthalten sie – Backups entsprechend geschützt behandeln.
- Auf dem iPhone nur `ca.crt` installieren, niemals `ca.key` oder `server.key` kopieren.
- Der Installer lädt nur von `python.org` (Fallback) und GitHub (`winsw/winsw` v2.15.0); WinSW wird per SHA256 geprüft. Der mitgelieferte WinSW (`bin\WinSW-x64.exe`) ist bevorzugt und funktioniert auch ohne Internet.
- Der Installer ändert keine fremden Firewall-Regeln, keine Dienste außer dem eigenen `VisibleAI`, keine Energieeinstellungen und kein Windows Update.

---

## 7. Bekannte Stolpersteine

| Problem | Ursache / Lösung |
|---|---|
| Installer-Exitcode 4 | `app\main.py` fehlt im Paket (Windows-fähige App-Version muss gestaged sein) |
| Exitcode 16 | Dienst startet, aber `/api/health` antwortet nicht → `WinSW.err.log`, `data\logs\`, `config.json`/Port prüfen; auch möglich, wenn der App-Code noch macOS-spezifische Teile enthält (siehe `docs/WINDOWS_SPOOKY.md`, Abschnitt 2) |
| SMB-Zugriff nach UAC weg | `Install-Spooky.cmd` kopiert das Paket vorher lokal; alternativ Variante B |
| `winget` nicht verfügbar | Python-Fallback (python.org) bzw. FFmpeg/WinSW manuell bereitstellen; WinSW liegt bei |
| Kein Ton / keine deutsche Stimme | echte Piper-Modelle in `assets\voices\de` ergänzen, Installer erneut ausführen |
| iOS meldet „Nicht vertrauenswürdig“ | CA-Profil installieren **und** unter „Zertifikatsvertrauen“ aktivieren; IP/Hostname im Zertifikat prüfen |
| Tailscale-URL Zertifikatfehler | Dienst neu starten bzw. Installer erneut ausführen, damit die Tailscale-IP ins Serverzertifikat aufgenommen wird |
| Spooky schläft ein | Energieeinstellungen manuell auf „Nie“ (Netzbetrieb) stellen; Installer ändert sie nicht |
