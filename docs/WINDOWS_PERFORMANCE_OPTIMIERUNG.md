# SPOOKY-PC – Systemweite Performanceanalyse und -optimierung

**Stand:** 16.12.2026 · Host `<SPOOKY-HOSTNAME>` (Windows 11 Pro, 10.0.26300, Build 26300) · Kontext `opencode/dev`
**Scope:** Systemweite Analyse/Optimierung des Windows-Servers für 24/7-KI-Betrieb (MATEO). Keine Änderungen an MATEO-App, -Konfiguration, -Modellen oder -Daten; keine Änderungen an Defender, Firewall, Sicherheitsupdates, Tailscale oder SSH. Bestandsanwendungen und -daten bleiben erhalten; die einzigen Eingriffe in vorhandene Dienste sind die reversiblen Startmodus-/Zustandsänderungen an `HPPrintScanDoctorService` (Manual/Stopped) und `DiagTrack` (Disabled/Stopped) – Abschnitt 3. Keine Deinstallation, keine Datenänderung.

## 1. Vorgehen und Koordination mit der laufenden MATEO-Entwicklung

- Auf dem Server lief parallel eine MATEO-Entwicklungs-/Benchmark-Serie gegen eine isolierte Instanz auf Port **9443** (`C:\Temp\mateo_night_code`, `C:\Temp\mateo_bench_data`). Diese wurde **nicht angefasst, nicht gestoppt und nicht verändert**. Ein lokaler Wächter ließ Vorher/Nachher-Läufe nur in ruhigen Fenstern ohne aktive Entwicklungsbenchmarks/Remote-Kommandos starten, prüfte während des Laufs auf neue/geänderte Top-Level-Dateien im `tmp`-Verzeichnis und zusätzliche SSH-/SCP-Aufrufe zum Server und brach eigene Läufe bei einsetzender Entwicklungsaktivität ab (inkl. Entfernung des eigenen Windows-Testprozesses). Zusätzlich wurde die CPU-Top-Liste jedes Lastfensters auf Fremdlast geprüft. Mehrere verworfene Anläufe (inkl. eines Mikrobenchmarks mit nachweisbarer Fremdlast im Lastfenster) sind nicht in die Wertung eingegangen.
- Für die eigenen Messungen wurde eine **eigene isolierte Testinstanz** verwendet:
  - Code-Snapshot aus `C:\Program Files\VisibleAI` nach `C:\Temp\spooky_perf\mateo_code` (SHA-256-Manifest `mateo_code_snapshot.sha256`, 21 Python-Dateien + Web/Assets).
  - Daten `C:\Temp\spooky_perf\mateo_data`: frische DB, isolierte Test-Secrets/-Zertifikate (aus dem vorhandenen Teststand `C:\Temp\mateo_bench_data`, keine Produktionsdaten/-tokens), Produktions-`config.json` als Template mit `server.port=9643`.
  - Port **9643** (temporäre Firewallregel nur für die Entwicklungs-Mac-IP, am Ende entfernt).
- Produktion (`VisibleAI` 8443, `OllamaMateo`, `Tailscale`, `sshd`) lief durchgehend weiter; Bestandsanwendungen blieben installiert (Dienständerungen nur Abschnitt 3). Vor/nach jeder Änderung wurde die Erreichbarkeit geprüft.
- Reproduzierbare Skripte: `tools/bench_spooky_system.ps1`, `tools/bench_spooky_disk.ps1`, `tools/bench_spooky_decode.py`, `tools/bench_spooky_net.sh`, `tests/voice_conversation_bench.py`; Rohdaten in `docs/spooky_perf_*.json/.txt`.

## 2. Ausgangszustand (Analyse, 16.12.2026 ~11:35–12:00)

### 2.1 Hardware, BIOS, Treiber

| Punkt | Befund |
|---|---|
| CPU | Intel Celeron N5105 (Jasper Lake, Family 6 Model 156 Stepping 0), **4 Kerne / 4 Threads**, 2,00 GHz Basis (kein AVX2, SSE4.2), 6 MB L2, 4 MB L3; Virtualisierung im BIOS aus |
| Mainboard / System | Intel „JSL MRD“ / „Jasper Lake Client Platform“ (Mini-PC, 10 W TDP-Klasse) |
| BIOS | American Megatrends / „ALASKA - 1072009“, SMBIOS-Version **JK08B001**, Datum **18.10.2023**; keine offizielle Herstellerseite/Update-Quelle identifiziert → **kein BIOS-Update durchgeführt** |
| Microcode | Registry `Update Revision` = `1E000024` (Rohbytes aus `HKLM\HARDWARE\DESCRIPTION\System\CentralProcessor\0`; keine weitere microcode-Versionsprüfung) |
| GPU | Intel UHD Graphics, Treiber 31.0.101.2140 (05.11.2025), 1 GB shared; Vulkan vorhanden, für LLM nicht genutzt |
| RAM | **1× 16 GB DDR4-2667** („KINSOTIN16GB2666MHZ“), SODIMM, 1,2 V, in `Controller0-ChannelB`; **2 Slots, max. 32 GB**, Channel A frei → **Single-Channel** |
| Systemplatte | RS512GSSD310, SATA-SSD, 512 GB, Health OK, SMART 47 °C, Wear 0, 0 unkorrigierte Lesefehler, 7739 h, Firmware W1212A0 |
| Datenplatte | Seagate Expansion Desk 6 TB, USB, Health OK, 41 °C, 56980 h, 1174 Start/Stopp-Zyklen; 5,4 TB frei |
| Laufwerke | C: 510,7 GB, **369 GB frei (~72 %)**; D: 6,0 TB; Recovery/System vorhanden |
| Windows | Windows 11 Pro 10.0.26300 Build 26300, letzter Start 04:15:59; Hotfixes u. a. KB5143899 (12.12.), KB5137299 (09.12.), KB5135565 Security (08.12.) |
| Defender | vollständig aktiv: Antivirus, Echtzeit, IOAV, Behavior, Antispyware = True; Signaturen 16.12. 01:53; **keine Ausschlüsse**; Scan 02:00, CPU-Lastfaktor 50 |
| Firewall | Domain/Privat/Öffentlich alle aktiv |

**Belegte Treiberversionen (Auszug):** Intel UHD Graphics 31.0.101.2140 (2025); Intel ME Interface 2406.5.5.0 (2024); Intel ME WMI 2408.5.4.0 (2024); Intel DAL 1.44.2023.710; Intel Serial-IO 30.100.2133.4; Realtek 8821CE WLAN 2024.0.8.108; Realtek Bluetooth 1.5.1012.3; Realtek PCIe GbE 1.0.0.14; Standard SATA AHCI 10.0.26100.10248. Viele Datumsangaben (1968/2006/2011/2017) sind Microsoft-Standarddaten und kein belastbares Hersteller-Release-Datum.

### 2.2 Energie, CPU-Takt, Thermal

- Aktives Schema: **Höchstleistung** (`8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c`).
- Prozessor AC: `PROCTHROTTLEMIN=100 %`, `PROCTHROTTLEMAX=100 %`, `PERFBOOSTMODE=2` (aggressiv), `PERFEPP=0`,
  `CPMINCORES=100 %` (Kernparken aus), `SYSCOOLPOL=1` (aktive Kühlung), `IDLEDISABLE=0`, `PERFAUTONOMOUS=1`,
  `PERFDUTYCYCLING=0`, `LATENCYHINTEPP=100`.
- Weitere AC-Werte: Standby/Ruhezustand = 0 (nie), Disk-Idle = 0, PCIe-ASPM = aus, WLAN-Energiesparmodus = Höchstleistung,
  USB-Selektiv-Suspend = aus, Intel-Grafik = Maximum Performance, Bildschirm aus nach 600 s.
- **Bewertung:** Für 24/7-Dauerlast bereits optimal konfiguriert; **keine Energieeinstellung geändert**.
- **Thermal:** Windows-Thermal-Counter nicht vorhanden. Einzige Quelle ist die ACPI-Thermalzone `TZ00_0` mit konstant **27,9 °C** (auch unter 60 s Volllast unverändert) – das ist **kein CPU-Package-Sensor**; echte Kerntemperaturen sind über WMI nicht verfügbar.
- **Dauerlast-Messung Vorher-Lauf (60 s, 4 Threads, Details 4.1):** 1257,35 MOps/s; `% Processor Performance` Median 139 % (~2,78 GHz), frühe Phase (3–15 s) 139 %, späte Phase (letzte 25 s) 132 % (~2,64 GHz; bei 20-s-Fenster 131 %), Minimum 129 % (~2,58 GHz). Basis 2,0 GHz wurde nie unterschritten; die ACPI-Thermalzone blieb konstant 27,9 °C (kein CPU-Package-Sensor).

### 2.3 RAM-Konfiguration und -Bandbreite

- 2 Slots, 1 belegt (`Controller0-ChannelB`), Channel A frei, max. 32 GB → **Single-Channel**.
- Gemessen mit `tools/bench_spooky_system.ps1` (128-MB-Arrays, deutlich größer als 4 MB L3; 64-Bit-Lese-/Schreibschleifen bzw. `Buffer.BlockCopy`; 4-Thread-Test mit 4×64 MB): **Vorher** Read 7,04 / Write 7,04 / Copy 9,73 (2×N gezählt) / Read 4 Threads 14,00 / Copy 4 Threads 9,41 GB/s (Median; Nachher-Werte und Methodenhinweis in Abschnitt 4.1). Eine erste, kontaminierte Messung mit älterer Byte-Schleife (Read 1,19 / Write 0,85 / Copy 6,78 GB/s) ist verworfen und mit diesen Werten nicht vergleichbar.
- Einordnung: Der Q8_0-LLM-Decode liest pro Token ca. 1,6–1,8 GB Modellgewichte; bei 4,3–5,3 tok/s entspricht das ca. **7–8,6 GB/s** (ältere Dokumentation `docs/WINDOWS_SERVER.md`, `docs/TESTBERICHT.md`). Größe × Decode ist über 0,8b–3,4b-Q8-Modelle nahezu konstant (~6,8–7,5 GB/s), deutet also auf einen erheblichen Bandbreitenanteil hin; der Ausreißer `qwen3.5:2b` (~10,8 GB/s) und der langsamere Q4-Decode zeigen, dass die Rechenleistung ebenfalls limitiert.

### 2.4 SSD, Auslagerungsdatei, Datenträger

- TRIM aktiv (`fsutil behavior query DisableDeleteNotify` = 0), Optimierungs-Task `ScheduledDefrag` vorhanden, SSD 0 Wear / 47 °C / 0 Lesefehler.
- Auslagerungsdatei systemverwaltet: `C:\pagefile.sys`, 1024 MB alloziert, Nutzung 60 MB, Peak 86 MB; ~10,4 GB RAM frei von 16,2 GB → kein Speicherdruck. `PagesPerSec=0`, PageReads/Writes 0/s erst in der Endprüfung (13:33) erfasst, nicht in der Ausgangsanalyse. **Keine Änderung** (systemverwaltet belassen).
- Datenträger-Benchmark (nach Umstellung gemessen, Datenträger nicht Gegenstand der Änderungen): Abschnitt 4.3.
- Bewertung: Kein Engpass; SATA-SSD ausreichend, kein NVMe-/SSD-Kauf geboten. D: USB-HDD nur Backup-/Datenziel, Modelle/Pagefile bleiben auf C:.

### 2.5 Hintergrundprozesse, Autostart, Dienste

**Gemessene Kandidaten (kumulierte CPU-s seit Prozessstart, unterschiedliche Startzeiten; keine Langzeitlast):**

| Prozess / Dienst | Beobachtung | Bewertung / Maßnahme |
|---|---|---|
| Defender (`MsMpEng`, `NisSrv`, `MpDefenderCoreService`) | kumuliert ~1.157 CPU-s (MsMpEng, seit 04:16, ~3,5 % eines Kerns im Schnitt); in den sauberen 60-s-Messläufen 0,2 (vorher) bzw. 0,4 (nachher) CPU-s | Sicherheitsvorgabe, **unverändert** |
| Tailscale (`tailscaled` + Subprozess) | kumuliert 3.572,8 CPU-s (Subprozess bei Endprüfung 13:33; hoher Anteil bei großen Netzwerktransfers/Entwicklungs-Uploads); laut Top-10-Prozessliste der sauberen 60-s-Läufe <0,2 CPU-s; Ursache der kumulierten Last nicht abschließend gemessen | zugangskritisch (SSH/Tailscale Serve), **unverändert** |
| `VisibleAI` / `OllamaMateo` | app.main, ASR- und Piper-Worker, ollama/llama-server; Piper-Worker setzt selbst `High` (`piper_worker.py`), llama-server läuft `AboveNormal`, Haupt-/ASR-Prozesse `Normal` | MATEO-Komponenten, **unverändert**; keine systemweite Prioritätsübersteuerung (würde auch fremde Python-Prozesse/Entwicklungsbenchmarks treffen) |
| Spooky2-Wächter (`\Spooky2 Dienstwaechter`, jeder Minute) | letzter beobachteter Task-Lauf 04:15:20 mit Ergebnis `0xC000026B`; 70-s-Sampling: 0 Node-Prozesse; keine angemeldete interaktive Sitzung; `Spooky2_Waechter_Aktiv.txt` vorhanden | Bestandsanwendung, **unverändert**; bei späterem Login kann periodischer `node.exe` wieder CPU ziehen |
| Chrome Remote Desktop (`chromoting`) | `remoting_host`/`remoting_network` Session 0, kumuliert ~3 CPU-s | Fernwartung, **unverändert** |
| `HPPrintScanDoctorService` | Auto/Running, eigener Prozess (Diagnosehelfer; Drucken läuft über Spooler/Treiber) | **auf Manual gestoppt/gesetzt** (reversibel), siehe Abschnitt 3 |
| `DiagTrack` (Windows-Telemetrie) | Auto/Running, ~10 CPU-s kumuliert | **deaktiviert/gestoppt** (reversibel), siehe Abschnitt 3 |
| Intel-Grafik/DAL, Bluetooth, Spooler, WSearch, SysMain, DoSvc, InventorySvc | Running/Auto, jeweils sehr geringe kumulierte CPU (<0,1–0,2 % eines Kerns im Schnitt); keine Einzel-CPU-Spitzen belegt | keine Deaktivierung (Funktionsrisiko Druck/Suche/Updates/Display ohne belegten Nutzen) |
| Jellyfin, Mosquitto, Node, VNC | zum Messzeitpunkt keine laufenden Prozesse/Dienste beobachtet | Bestandsanwendungen, **unverändert** |
| OneDrive, Google Drive Stream, Jellyfin Tray, Edge Auto-Launch | Autostart-Einträge der Benutzersitzung (HKCU), ohne Login nicht aktiv | Nutzeranwendungen, **unverändert** (optional manuell deaktivierbar) |

**Defender/Firewall/Updates:** vollständig aktiv; keine Ausnahmen, keine Deaktivierung, keine Update-Einstellungen geändert.
**Spooky2-Tasks/-Skripte:** unverändert (Wächter-Fehlercode nur dokumentiert).

### 2.6 BIOS-/Treiber-Optionen (herstellerseitig)

- BIOS JK08B001 (AMI, 18.10.2023) für Generic-OEM-Board „JSL MRD“; kein Hersteller-Support/Update nachweisbar. **Kein BIOS-Flash** (ohne Freigabe/Recovery-Option nicht vertretbar).
- Intel-Grafiktreiber 31.0.101.2140 (2025) aktuell; WLAN/GbE/Intel-Chipset-Treiber teils generische Microsoft-Treiber. Kein Intel-DSA/Herstellertool installiert (würde zusätzlichen Hintergrunddienst/Bloat erzeugen; kein Performance-Nachweis).
- Nur vor Ort im BIOS verfügbare Optionen (nicht per Windows/SSH, nicht angewandt): TDP-/Power-Limit-Profil, Lüfter-/Thermal-Policy, ggf. Memory-Frequenz. Ein BIOS-Eingriff wurde nicht durchgeführt.

### 2.7 Netzwerk

- Aktiv: WLAN Realtek 8821CE, 802.11ac, 5 GHz Kanal 64, **433,3 Mbit/s** Empfang/Senden, WPA2, Signal 100 % / RSSI **−56 dBm**, 0 Paketfehler; IPv4 `<SPOOKY-LAN-IP>`; MTU 1500.
- **Ethernet Realtek PCIe GbE vorhanden, aber nicht verbunden** (0 Mbit/s, APIPA 169.254.x); Interface-Metrik 5 (WLAN 35).
- Tailscale 1.106.6 aktiv (`<SPOOKY-TAILSCALE-IP>`, Tailscale Serve → 8443); TCP: CUBIC, Auto-Tuning normal, RSC/RSS/Timestamps/Fast Open aktiv, ECN aus; Adapter-Energiesparen aus, WLAN-Energiesparmodus Höchstleistung, PCIe-ASPM aus; Ethernet FlowControl/InterruptModeration an, RSC aus.
- Latenz-/Jitter-Messungen: Abschnitt 4.3.

## 3. Durchgeführte Optimierungen (reversibel)

Ausgangswerte und Rollback-Zustand wurden vor der Änderung in `C:\ProgramData\VisibleAI\Performance\system-tuning-before.json` gesichert.
Angewandt wurden ausschließlich folgende sichere, reversible Maßnahmen:

1. **Netzwerk-Drosselung deaktiviert:** `HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile\NetworkThrottlingIndex` von `10` auf `4294967295` (`0xFFFFFFFF`). Zweck: keine generische Paketdrosselung für Nicht-Multimedia-Traffic; keine Firewall-/Sicherheitsänderung.
2. **`HPPrintScanDoctorService`** (HP-Diagnosehelfer, Auto/Running) auf **Manual** gesetzt und gestoppt. Drucken/Scannen über Windows-Spooler und HP-Treiber bleibt möglich; HP-Software bleibt installiert. Kein Deinstallieren, keine Änderung an Treibern/Druckwarteschlange.
3. **`DiagTrack`** (Windows-Telemetrie, Auto/Running) auf **Disabled** gesetzt und gestoppt. Kein Sicherheitsdienst; Defender, Firewall und Windows Update bleiben unverändert aktiv.

**Messung unmittelbar vor/nach der Umstellung (gleicher Lauf, 2 s Abstand):** Prozessanzahl **147 → 145**, verfügbarer RAM **10.576 → 10.602 MB (+26 MB Momentaufnahme)**, HP-Dienst-Working-Set vorher **12 MB**. Danach: `HPPrintScanDoctorService` Stopped/Manual, `DiagTrack` Stopped/Disabled; `VisibleAI`, `OllamaMateo`, `Tailscale`, `sshd`, `WinDefend` unverändert Running/Auto.

**Bewertung:** Die belegte Verbesserung ist die Ressourcenbereinigung (2 Prozesse, 12 MB Dienst-Working-Set, Telemetriedienst deaktiviert). Die Änderung von `NetworkThrottlingIndex` zeigt in den Ping-Reihen keinen belastbaren Unterschied (WLAN-Jitter dominiert; Abschnitt 4.3/2.7). Eine belastbare MATEO-Latenzverbesserung durch die drei Maßnahmen ist **nicht** nachgewiesen (Abschnitt 4.2); sie bleibt als sichere, reversible Standardmaßnahme gesetzt.

**Rollback-Test (End-to-End):** `rollback-system-tuning.ps1` ausgeführt → `NetworkThrottlingIndex=10`, `HPPrintScanDoctorService` und `DiagTrack` wieder Running/Automatic bestätigt; anschließend erneut angewandt → Werte wieder `4294967295` / Manual-Stopped / Disabled-Stopped, Bestätigungslauf: Prozesse 140 → 138, verfügbarer RAM 11.049 → 11.068 MB (+19 MB), HP-Working-Set 12,7 MB. Die Optimierung ist damit nachweislich reversibel und reproduzierbar; der ursprüngliche State-Snapshot blieb unverändert erhalten.

**Bewusst nicht geändert (geprüft, kein belegter Nutzen bzw. Vorgabe):**

- **Energieschema/Prozessor-Energieverwaltung:** bereits Höchstleistung mit 100 % Min/Max, Boost aggressiv, EPP 0, Kernparken aus, aktive Kühlung, Standby/Ruhezustand aus, WLAN-/PCIe-Energiesparen aus → keine Änderung.
- **Defender/Firewall/Sicherheitsupdates:** unangetastet (keine Ausschlüsse, keine Deaktivierung, keine Update-Einstellungen geändert).
- **MATEO/Ollama/Prioritäten:** Piper-Worker setzt selbst `High`, llama-server läuft `AboveNormal`, Haupt-/ASR-Prozesse `Normal`. Eine systemweite Prioritätsübersteuerung (z. B. IFEO für `python.exe`) würde alle Python-Prozesse inkl. laufender Entwicklungsbenchmarks treffen und wurde daher unterlassen; WinSW-Hauptprozess-Priorität allein hätte keine Wirkung auf den ASR-Kindprozess und keinen belegten Nutzen. Keine Änderungen an MATEO-Code/Konfiguration/Workern.
- **Tailscale/SSH/Chrome Remote Desktop/Spooky2/Jellyfin/Google/OneDrive/Intel-Dienste:** unverändert erhalten.
- **Auslagerungsdatei:** systemverwaltet belassen (1024 MB alloziert, Peak 86 MB, 0 Paging/s, ~10 GB RAM frei).
- **SSD/Datenträger:** TRIM aktiv, Health/Wear unauffällig, 369 GB frei → keine Änderung.
- **Autostart der Benutzersitzung (OneDrive, Google Drive, Jellyfin Tray, Edge):** Nutzeranwendungen, nicht eigenmächtig deaktiviert.
- **BIOS/Treiber:** kein BIOS-Flash, keine Treiber-Neuinstallation ohne Herstellerfreigabe/-quelle.
- **Kühlung/Übertaktung:** kein Eingriff, kein Undervolting/Übertakten, keine Hardware gekauft.

## 4. Vorher/Nachher-Benchmarks (identische Bedingungen)

Alle Messungen auf demselben Host mit identischem Skript/Client, identischer isolierter Testinstanz (Port 9643, Code-Snapshot, Config-Snapshot) und ohne aktive MATEO-Entwicklungsbenchmarks (Wächter). Reihenfolge: Vorher-Messungen → Systemänderungen (Abschnitt 3) → Nachher-Messungen.

### 4.1 System-Microbenchmark (`tools/bench_spooky_system.ps1 -StressSeconds 60`)

Saubere Läufe (Wächter: keine aktive Entwicklungsaktivität/Dateiänderung/Remote-Kommandos im Messfenster; zusätzlich Top-CPU-Kontrolle; im 60,7-s-Lastfenster entfielen 237,8 (vorher) bzw. 237,4 (nachher) von ca. 242,8 verfügbaren CPU-s [4 Kerne × 60,7 s] auf den eigenen Benchmark-Prozess, sonst max. ~1,2 CPU-s je Prozess auf Systemprozesse, keine Entwicklungsprozesse). Vorher 13:21:51, Nachher 13:27:01. **Methodenhinweis:** Die Werte stammen aus dem endgültigen Skriptstand mit 64-Bit-Schleifen und 4-Thread-Messung; nachträglich wurde nur der diagnostische `snapshotActive`-Filter verallgemeinert (keine Änderung der Messlogik).

| Metrik | Vorher | Nachher | Änderung |
|---|---|---|---|
| Single-Thread CPU (Median aus 3) | 341,85 MOps/s | 341,90 MOps/s | +0,0 % |
| 4-Thread-Burst (Median aus 3) | 1.314,54 MOps/s | 1.307,98 MOps/s | −0,5 % |
| 4-Thread-Dauerlast 60 s | 1.257,35 MOps/s | 1.261,67 MOps/s | +0,3 % |
| Perf % Median / früh (3–15 s) / spät (letzte 25 s) | 139 / 139 / 132 % | 139 / 139 / 139 % | fensterabhängig* |
| Perf % Minimum / geschätzter Takt Median | 129 % (2,58 GHz) / 2,78 GHz | 129 % (2,58 GHz) / 2,78 GHz | 0 |
| ACPI-Thermalzone min/max | 27,9 / 27,9 °C | 27,9 / 27,9 °C | konstant, kein CPU-Sensor |
| Idle-CPU (8-s-Mittel) | 2,4 % | 2,4 % | 0 |
| RAM Read 1 Thread / Write 1 Thread | 7,04 / 7,04 GB/s | 7,15 / 7,01 GB/s | +1,6 % / −0,4 % |
| RAM Copy 1 Thread (2×N) | 9,73 GB/s | 9,86 GB/s | +1,3 % |
| RAM Read 4 Threads | 14,00 GB/s | 13,84 GB/s | −1,1 % |
| RAM Copy 4 Threads (2×N) | 9,41 GB/s | 8,89 GB/s | −5,5 % (~Rauschen) |

\* Spät-Fenster: Das Skript mittelt die letzte Phase über `t ≥ Dauer−25 s`; mit einem 20-s-Fenster ergeben sich 131 % (vorher) bzw. 132 % (nachher). Beide Läufe zeigen ab ~40 s einen phasenweisen Einbruch auf 129–132 %; der Fenster-Median ist daher fensterabhängig und kein belastbarer Unterschied, zumal der Durchsatz nur +0,3 % variiert.

**Einordnung:** CPU-, Takt- und Speicherwerte sind innerhalb der Lauf-zu-Lauf-Schwankung (±1–2 %, Copy-4T stärker streuend); die Energie-/Prozessor-/Speichereinstellungen wurden nicht verändert, daher war kein Rechen-/Bandbreitengewinn zu erwarten. Rohdaten: `docs/spooky_perf_before_micro.json`, `docs/spooky_perf_after_micro.json`.

### 4.2 Reale MATEO-Gesprächsrunden (`tests/voice_conversation_bench.py`, 5 Runden, Microsoft Edge/Chromium-basiert headless mit synthetischer Audioeinspeisung)

Gleiche isolierte Testinstanz (Port 9643, Code-/Config-Snapshot, Warmzustand), gleiche 5 feste Fragen (Deutsch; `lang=de`), saubere Läufe (Wächter ohne Entwicklungsaktivität). Vorher 13:23:50–13:25:37, Nachher 13:28:42–13:30:52.

| Kennzahl | Vorher | Nachher | Δ |
|---|---|---|---|
| Erfolgreiche Runden | 5/5 | 5/5 | 0 |
| **Ende Sprache → erster hörbarer Ton** Median | **11.150,4 ms** | **10.921,0 ms** | −229,4 ms (−2,1 %) |
| … Mittelwert / p95 / Min / Max | 11.305,2 / 13.979,1 / 9.385,5 / 13.979,1 ms | 10.177,9 / 11.276,4 / 7.184,2 / 11.276,4 ms | Mittel −10,0 %* |
| Ende Sprache → user_text (inkl. ASR) Median | 8.637,4 ms | 8.477,0 ms | −1,9 % |
| ASR-Median | 1.858 ms | 1.935 ms | +4,1 % |
| user_text → erster Chunk (LLM/TTS) Median | 7.368 ms | 7.247 ms | −1,6 % |
| erster Chunk → erste hörbare Audio Median | 1.242,9 ms | 1.230,0 ms | −1,0 % |
| **Gesamt-Turn-Dauer (`turn_done`) Median / p95** | **11.169 / 11.350 ms** | **14.984 / 19.197 ms** | **+34,1 % / +69,1 %** |
| **Antwort-Audiolänge Median** | **6,0 s** | **11,1 s** | **+85 % (längere Antworten)** |
| Audio-Chunks gesamt | 13 | 27 | andere Antworten |
| hörbare Lücken (gesamt / Summe / max) | 8 / 3.206,9 ms / 511,7 ms in 4 Turns | 22 / 8.269,4 ms / 461,8 ms in 5 Turns | mehr/längere Antworten |
| EOS→hörbar je Runde (R1–R5) | 9.385,5 · 11.205,9 · 10.804,9 · 11.150,4 · 13.979,1 ms | 7.184,2 · 10.921,0 · 10.476,5 · 11.031,5 · 11.276,4 ms | – |

\* Der Mittelwert-Unterschied bei EOS→hörbar wird von Runde 1 (−2.201 ms; kürzere Antwort: 1 Chunk vorher vs. 3 Chunks nachher, user_text→Chunk 5.828 vs. 3.496 ms) und Runde 5 (−2.703 ms) getrieben. Die LLM-Antworten sind durch Sampling stochastisch und nachher deutlich länger (13 vs. 27 Chunks, Audiolänge 6,0 → 11,1 s); deshalb ist die Median-Änderung von −2,1 % **kein belegter Systemgewinn**, sondern innerhalb der Erwartungs-/Rauschbreite, während die Gesamt-Turn-Dauer wegen der längeren Antworten um 34 % zunahm. ASR war nachher leicht langsamer (+77 ms). Der konstante Chunk→Audio-Anteil (~1,0 s / 1,23 s bis hörbar) ist ein Client-/Browser-Anteil (Prebuffer/Decode; genaue Ursache nicht weiter untersucht) und wurde durch die Systemmaßnahmen nicht verändert.

**Testumgebungs-Hinweis:** Beide Läufe melden in `page_errors` je einen Eintrag „SSL certificate error occurred when fetching the script“ (isolierte Test-CA/Headless-Browser); die 5/5 Runden liefen dennoch fehlerfrei durch.

**Fazit:** Keine belastbare Latenzverbesserung der MATEO-Gesprächsrunden durch die Systembereinigung; der Ton-Einsatz blieb im Median praktisch gleich (−2,1 %), die Gesamt-Turn-Dauer stieg wegen längerer Antworten (6,0 → 11,1 s Audio) um 34 %. 5/5 Runden liefen vorher und nachher fehlerfrei. Rohdaten: `docs/spooky_perf_before_voice.json`, `docs/spooky_perf_after_voice.json`.

### 4.3 Datenträger- und Netzwerkmessungen

- **Datenträger (nach der Umstellung am 13:31 gemessen; Datenträger war nicht Gegenstand der Änderungen):** `tools/bench_spooky_disk.ps1` schreibt 256 MB sequenziell mit `FileOptions.WriteThrough` (1-MB-Blöcke, 2 Läufe) auf C: → **235,5 und 262,1 MB/s**. `winsat disk -drive c` lieferte nur die Kopfzeile ohne Kennzahlen (Rohausgabe `docs/spooky_perf_disk.txt`). SMART/TRIM/Pagefile: siehe 2.4.
- **Netzwerk (Mac → Server, einzelne Ping-Reihen, alle 0 % Verlust):**
  - Vorher: LAN (30 Pakete) min/avg/max/stddev **5,9/23,8/61,0/19,9 ms**; Tailscale-IP (20 Pakete) **7,8/12,5/22,7/3,4 ms**; `tailscale ping` **43 ms** (`docs/spooky_perf_net_before.txt`).
  - Nachher Lauf 1 (13:31): LAN **4,8/18,2/82,0/22,2 ms**; Tailscale-IP **6,5/11,1/37,0/6,2 ms**; `tailscale ping` **8 ms** (`docs/spooky_perf_net_after_run1.txt`).
  - Nachher Lauf 2 (13:33): LAN **5,1/12,3/76,3/14,2 ms**; Tailscale-IP **6,4/15,8/49,3/10,6 ms**; `tailscale ping` **5 ms** (`docs/spooky_perf_net_after.txt`).
  - Bewertung: Die WLAN-Jitter-Schwankung zwischen den Läufen dominiert; aus den einzelnen Ping-Reihen ist kein belastbarer Latenzgewinn durch `NetworkThrottlingIndex` ableitbar.

## 5. Bewertung günstiger Hardwaremaßnahmen

### 5.1 Dual-Channel-RAM – plausibelster Hardware-Kaufkandidat (Prognose, nicht gemessen)

- **Ist:** 1× 16 GB DDR4-2667 in `Controller0-ChannelB`, Channel A leer; 2 Slots, max. 32 GB.
- **Messbasis:** Read 1 Thread 7,04 GB/s, Write 1 Thread 7,04 GB/s, Copy 1 Thread 9,73 GB/s (2×N), Read 4 Threads **14,00 GB/s** (theoretische Spitze DDR4-2667 Single-Channel 21,3 GB/s, also ~66 %), Copy 4 Threads 9,41 GB/s (Median, vorher; Abschnitt 4.1). Die Gegenüberstellung mit der Decode-Leserate (~12–13,4 GB/s bei 7,43 tok/s) ist nur eine grobe Orientierung unterschiedlicher Lastprofile, kein Bandbreitenbeweis.
- **LLM-Decode ist speicherbandbreiten- und rechenlimitiert:** Pro Q8_0-Token werden ~1,6–1,8 GB Modellgewichte gelesen; bei 4,3–5,3 tok/s sind das ca. **7–8,6 GB/s** (`docs/WINDOWS_SERVER.md`, `docs/TESTBERICHT.md`). Größe × Decode ist über Q8-Modelle nahezu konstant (~6,8–7,5 GB/s), Q4 ist auf SSE4.2 langsamer als Q8 – die Plattform ist also stark bandbreiten-, aber nicht ausschließlich bandbreitengebunden.
- **Prognose (nicht gekauft, nicht gemessen):** Zweiter Kanal könnte den Decode um grob **+30 % bis +50 %** beschleunigen (unsichere Spanne +20 % bis +70 %); Prefill/ASR/TTS profitieren deutlich weniger. Für den ersten hörbaren Ton wären ca. **1,3–2,0 s** weniger zu erwarten (von ~12 s auf ~10–10,7 s); das Projektziel 1–2 s bleibt unerreichbar.
- **Konkrete günstige Maßnahme:** **1× 16 GB DDR4-2667 SO-DIMM** (1,2 V, non-ECC, unbuffered, 64 Bit, gleiche Kapazität; ein 3200er Modul läuft mit dem 2667er zusammen nur mit 2667) in den freien Slot/Channel A → **32 GB Dual-Channel**, vorhandenes Modul bleibt. Kostenklasse ca. **25–60 €** (Schätzung, kein Angebot eingeholt). 2× 8 GB Kit ergäbe nur 16 GB; 2× 16 GB Kit nur bei Mischbestückungsproblemen. Wegen unbekanntem Modulhersteller („KINSOTIN“) mit Rückgaberecht kaufen.
- **Kostenlose Vorabprüfung durchgeführt** (`tools/bench_spooky_decode.py`, nach Systemtuning, `qwen2.5:1.5b-instruct-q8_0` über Ollama, 4 Aufrufe alternierend, **41–48 Decode-Tokens** [41/48/41/41], 52 Prompt-Tokens, `num_ctx=2048`, `num_batch=512`, kurzer Prompt): `num_thread=2` → Decode **5,68 / 5,48 tok/s** (Median 5,58), Prompt-Eval 8,82 / 8,79 tok/s; `num_thread=4` → Decode **7,43 / 7,43 tok/s** (Median 7,43; **+33 %** für 2× Threads), Prompt-Eval 14,63 / 14,31 tok/s (+64 %). Die Rate 7,43 tok/s ist wegen des kürzeren Kontexts/Prompts **nicht direkt** mit den älteren 4,3–5,3 tok/s aus `docs/WINDOWS_SERVER.md` vergleichbar. Nach der Vorabregel (gleich → Bandbreite; ~halb → Rechenleistung) liegt ×1,33 **dazwischen → unsicher**; der Befund deutet auf einen erheblichen Bandbreitenanteil hin, belegt aber keinen Dual-Channel-Gewinn. Der Test ist nur je 2 Läufe und kein Dual-Channel-Praxistest.
- **Kein Kauf durchgeführt.** Nach Einbau prüfen: beide Channels in `Win32_PhysicalMemory`, Speichertest, identischer Vorher/Nachher-Benchmark.

### 5.2 LAN-Kabel statt WLAN – günstig, aber ohne Einfluss auf das CPU-Limit

- Ethernet-Adapter vorhanden, aber **nicht verbunden** (0 Mbit/s, APIPA); aktiv ist WLAN 433,3 Mbit/s, 5 GHz, RSSI −56 dBm, 0 Paketfehler.
- MATEO-Audio/WebSocket braucht deutlich <1 Mbit/s; Durchsatz kein Engpass. Kabel bringt vor allem **Latenz-/Jitter-Stabilität** (kein Funk-Sharing/Retries).
- Kosten: 0 € bei vorhandenem Kabel, sonst ca. 3–10 €. **Nicht per Fernzugriff umsetzbar**, daher nicht getestet. Das iPhone greift weiter über Tailscale/Funk zu; am CPU-dominierten Latenzprofil ändert es voraussichtlich wenig.

### 5.3 Kühlung – kein Kauf nachweislich sinnvoll

- Unter 60 s 4-Thread-Volllast: 1.257,35 MOps/s (vorher) bzw. 1.261,67 MOps/s (nachher), `% Processor Performance` Median 139 % (~2,78 GHz), späte Phase (letzte 25 s) 132 % vorher / 139 % nachher (20-s-Fenster: 131 / 132 %), Minimum 129 % (~2,58 GHz) – leichte Boost-/Leistungsbegrenzung, kein schweres Throttling, Basis 2,0 GHz nicht unterschritten; Ursache (Power- vs. Thermal-Limit) ohne CPU-Tempsensor nicht trennbar.
- Die einzige Temperaturquelle (ACPI-Thermalzone) meldet konstant **27,9 °C** (auch unter Volllast) und ist **kein CPU-Package-Sensor**; echte Kerntemperaturen sind über WMI nicht verfügbar.
- **Urteil:** Kühlungskauf (Lüfter, Paste, Gehäuse) mit diesen Daten nicht begründet. Kostenlos sinnvoll: Staub entfernen, Lüftungsschlitze frei halten, nicht abdecken. Erst bei real messbarer Kerntemperatur nahe Drosselgrenze oder wiederholtem Takt-Einbruch unter Basis wäre ein Kühlungseingriff zu prüfen.

### 5.4 SSD, Pagefile, NVMe – kein Handlungsbedarf

- C: SATA-SSD healthy, Wear 0, 0 unkorrigierte Lesefehler, 47 °C, 7739 h, TRIM aktiv, 369 GB frei; Pagefile systemverwaltet 1024 MB, Peak 86 MB, Paging 0/s.
- MATEO liest das Modell einmal in den RAM; LLM/ASR/TTS arbeiten danach aus RAM. NVMe/größere SSD bringt höchstens kürzere Kaltstarts (nicht gemessen), keinen Latenzgewinn im Warmbetrieb. Kein Kauf empfohlen.
- D: USB-HDD (6 TB, 56980 h, 41 °C, healthy) nur als Backup-/Datenziel belassen; wegen des Alters gelegentlich Restore testen.

### 5.5 Prioritätenrangliste

1. **1× 16 GB DDR4-2667 SO-DIMM** für Dual-Channel/32 GB (plausibelster Kaufkandidat; Prognose +20–70 %, Erwartung +30–50 %, vorher Thread-Skalierungstest; Vorabtest mit +33 % Decode-Skalierung ist uneindeutig).
2. **LAN-Kabel** (0–10 €): Stabilität/Jitter, löst CPU-Limit nicht.
3. **Staub/Luftstrom** (0 €): vorbeugend, kein nachgewiesener Mehrwert.
4. **Kein Kauf** bei SSD/NVMe/Pagefile/Kühlung; keine Hardwarekäufe durchgeführt.

## 6. Grenzen, offene Punkte, Rollback und Bereinigung

- **Grenzen der Messung:** CPU-Package-Temperatur nicht auslesbar (ACPI-Wert konstant 27,9 °C, kein Sensor); Thermal- vs. Power-Limit nicht trennbar. Microcode nur als Registry-Rohwert (`1E000024`) erfasst, nicht gegen Intel-Datenbank geprüft (BIOS JK08B001).
  Dual-Channel-RAM, Kühlung und LAN-Kabel wurden **nicht gekauft/eingebaut/getestet**; alle Mehrwerte dazu sind Prognosen. ASR-/TTS-/LLM-Messungen laufen mit synthetischer Audioeinspeisung über Microsoft Edge (Chromium-basiert, headless; Mac → isolierte Windows-Instanz), nicht mit echtem iPhone/Funkmikrofon; Tailscale-Mobilfunkpfad nicht Teil der Sprachbenchmarks.
- **Konkurrierende Entwicklung:** Die parallele MATEO-Entwicklungsbenchmark (Port 9443) wurde nicht verändert; eigene Läufe fanden nur in ruhigen Fenstern statt und wurden bei aktiver Entwicklung abgebrochen/verworfen. Weder MATEO-App-Code noch -Konfiguration, Modelle, Datenbank oder MATEO-Produktionsdienste wurden durch diese Optimierung geändert.
- **Wächter-Grenzen:** Der lokale Wächter erkannte Entwicklungsaktivität über lokale Prozesse, Top-Level-Änderungen im `tmp`-Verzeichnis, zusätzliche SSH-/SCP-Aufrufe und die CPU-Top-Liste der Lastfenster; Windows-lokale Hintergrundaktivität ohne diese Spuren kann er theoretisch nicht vollständig ausschließen. Ein kontaminierter Mikro-Lauf wurde erkannt und verworfen; die gewerteten Läufe zeigen in der Top-CPU-Liste nur Systemprozesse.
- **Spooky2-Hintergrundlast:** Zum Messzeitpunkt war der Spooky2-Dienstwächter mangels interaktiver Anmeldung nicht aktiv (letzter beobachteter Task-Lauf 04:15:20, Ergebnis `0xC000026B`; 70-s-Sampling 0 Node-Prozesse). Bei späterer Anmeldung kann der periodische `node.exe`-Lauf wieder CPU-Last erzeugen; deshalb wurden keine MATEO-/Spooky2-Konfigurationen geändert. Die gemessenen Latenzen gelten für den aktuellen Zustand ohne Spooky2-Last.
- **Defender/Firewall/Updates:** vollständig aktiv, keine Ausschlüsse/Deaktivierungen; Defender bleibt ein messbarer Hintergrund-CPU-Anteil (~3 % eines Kerns im Langzeitschnitt).
- **Sehr alte USB-HDD (D:, 56980 h):** nur Backup-/Datenziel; Wiederherstellung sollte gelegentlich getestet werden. Kein Modell/Pagefile auf D:.
- **Rollback:** Alle Änderungen sind in `C:\ProgramData\VisibleAI\Performance\system-tuning-before.json` (Originalwerte) und `C:\ProgramData\VisibleAI\Performance\rollback-system-tuning.ps1` gesichert. Das Skript stellt `NetworkThrottlingIndex` auf den Originalwert (10) zurück und setzt `HPPrintScanDoctorService`/`DiagTrack` auf den ursprünglichen Startmodus/zustand zurück. Es wurden keine Dienste deinstalliert, keine Dateien in `Program Files`/`data` verändert und keine Sicherheitseinstellungen angefasst. Der Ablauf Apply → Rollback → Apply wurde praktisch geprüft (Abschnitt 3); nach dem Test wurde der optimierte Endzustand wiederhergestellt und verifiziert.
- **Bereinigung:** `C:\Temp\spooky_perf` vollständig entfernt (Test-Path False), temporäre Firewallregel `SpookyPerf Temp 9643` entfernt, Port 9643 ohne Listener, isolierte Testinstanz beendet, lokale Testdaten `/private/tmp/spooky_bench_data` entfernt. `C:\ProgramData\VisibleAI\Performance` enthält nur `rollback-system-tuning.ps1` und `system-tuning-before.json`. Abschließende Prüfung dokumentiert in `docs/spooky_perf_final_verification.txt` (16.12. 13:44): `/api/health` status ok/TLS, Dienste `VisibleAI`, `OllamaMateo`, `Tailscale`, `sshd`, `WinDefend` Running/Automatic, `NetworkThrottlingIndex=4294967295`, `HPPrintScanDoctorService` Stopped/Manual, `DiagTrack` Stopped/Disabled, Defender-Echtzeit/Antivirus True, Ollama-API HTTP 200, Temp-Ordner entfernt, Firewall-Sonderregel 0, Port-9643-Listener 0; Firewallregeln 8443/SSH unverändert. Die Maßnahmen selbst haben die Produktion nicht neu gestartet.
- **Nachweise/Rohdaten:** `docs/spooky_perf_before_micro.json`, `docs/spooky_perf_after_micro.json`, `docs/spooky_perf_before_voice.json`, `docs/spooky_perf_after_voice.json`, `docs/spooky_perf_disk.txt`, `docs/spooky_perf_net_before.txt`, `docs/spooky_perf_net_after_run1.txt`, `docs/spooky_perf_net_after.txt`, `docs/spooky_perf_final_verification.txt`; Skripte `tools/bench_spooky_system.ps1`, `tools/bench_spooky_disk.ps1`, `tools/bench_spooky_decode.py`, `tools/bench_spooky_net.sh`, `tests/voice_conversation_bench.py` (Voice-Bench aus der laufenden MATEO-Entwicklung, nicht Teil dieser Änderung).
