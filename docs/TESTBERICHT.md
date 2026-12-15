# Testbericht VISIBLE AI – Mateo (Stand: 15.12.2026)

## Projektübernahme: neue Prüfergebnisse

- **Isolation:** Der neue Mac-Abnahmelauf meldet 43/43 bestandene Prüfungen,
  einschließlich Wake Word, Profiltrennung Marco/Niels, Spanisch-Lernfortschritt,
  Unterbrechung und Neustart. Er nutzte einen separaten HTTPS-Server mit
  Testdaten und lokalem Sprachmodell (`tests/run_acceptance.py`).
- **Sprache und Rendering:** Piper-Wortmarken liegen nun im gemessenen
  Sprachintervall statt durch überhöhte Schätzung hinter dem Audioende.
  Spanische Textabschnitte nutzen eigene Mundformen. Der zweisprachige
  [Testclip](../tmp/takeover-render/mateo.mp4) wurde mit beiden lokalen
  Piper-Stimmen gerendert (720×720, 25 Bilder/s, H.264/AAC; FFprobe geprüft).
  Das [Kontaktblatt](../tmp/takeover-render/contact.jpg) zeigt wechselnde
  Mundformen, aber keine phonetische Einzelbildabnahme.
- **Unabhängige Sichtprüfung:** Nahaufnahme und Ganzkörperbild zeigen
  unterschiedliche Personen. In der Nahaufnahme ist die animierte Mundpartie
  sichtbar weicher; im Ganzkörperbild sind Gesicht und Finger verzerrt.
  Die automatischen Wechsel in diese Standbilder sind deshalb standardmäßig
  gesperrt. Manuell sind sie klar als Vorschau gekennzeichnet.
- **Tailscale:** Ein synthetischer Tailnet-Test bestätigt neue SANs für
  MagicDNS, IPv4 und IPv6 bei unveränderter CA. Es war kein echtes Tailnet
  verfügbar. Der Seagate-Share ist erreichbar; Spooky antwortete auf dem
  Mateo-Port nicht. Windows-Dienst und iPhone-Zugriff bleiben unabgenommen.

Die folgenden Abschnitte dokumentieren den vorherigen Mac-Prüfstand.

Alle hier genannten Prüfungen wurden auf dem **MacBook Air M3, 16 GB, macOS 27.2.1** tatsächlich ausgeführt. Nicht ausgeführte Prüfungen sind ausdrücklich als **offen** markiert. Die Systemlast war während der Messungen hoch (fremde Hintergrundprozesse, Load Average 8–15), daher sind Latenzen eher Obergrenzen.

## 1. Automatisierte Akzeptanzprüfung (Backend, HTTPS, WebSocket, Persistenz)

`tests/acceptance_suite.py` gegen den laufenden LaunchAgent-Dienst: **43/43 bestanden** (Ergebnis: `docs/acceptance-results.json`).

| Bereich | Geprüft | Ergebnis |
|---|---|---|
| TLS/Auth | Health über HTTPS mit CA-Verifikation, HTTP abgewiesen, Admin ohne Token 401, falscher Pairing-Code 403, Code einmalig, ungültiges Geräte-Token abgewiesen | bestanden |
| Gerät | Pairing mit QR, Ready-Payload (Profil, Emotion, Wake, Display, Modus), Ping/Pong, Reconnect mit Token, Revoke wirkt sofort | bestanden |
| Client-Modus | Antwort mit 4 Chunks, Timeline-Visemen, Emotion, Audio-WAV (118 KB), signierte URL, manipulierte Signatur 403 | bestanden |
| Barge-in | Laufende Ausgabe per `interrupt` unterbrochen, Folgegespräch funktioniert | bestanden |
| Kamera-Pfad | Bildnachricht bei deaktivierter Vision → ehrliche Antwort („Bildanalyse ist momentan deaktiviert“) | bestanden |
| Spanisch | Übungsmodus, Lektion `¡Buenos días!`, Piper-es-Spanisch-Span, Wiederholung wird per SRS erfasst (`strength=1.0`, `due_at` +1 Tag) | bestanden |
| Tools | Einkaufsliste (hinzufügen/vorlesen), Aufgabe anlegen/abhaken, Timer (Push + gesprochene Erinnerung), Wetter Open-Meteo, Internetrecherche mit 2 Quellen, „Setz dich“ → `set_client seated`, „Geh auf den Balkon“ → Szene `balcony` | bestanden |
| Profile | Wechsel zu Niels; Marco hat Flamenco-Erinnerung, Niels nicht; Niels hat Jazz, Marco nicht | bestanden |
| Privatmodus | Geheimcode 9988 wird nicht gespeichert | bestanden |
| Wake Word | Negativsatz („Guten Morgen, wie spät ist es?“) löst nicht aus; „Hola Mateo, ¿qué tal?“ löst `wake_detected` + gesprochene Begrüßung aus | bestanden |
| Server-Video | `admin_test` im Server-Modus: Video-URL, Encoder `h264_videotoolbox`, MP4 mit H.264 Main 1024×1024 25 fps + AAC, Render ca. 1,05 s für 0,84 s Audio | bestanden |
| Simulation | `simulate_wake` aus dem Teststudio | bestanden |
| Admin-API | Config, Spanisch, Gespräche, Events | bestanden |
| Neustart | `launchctl kickstart -k` → Dienst wieder healthy; Erinnerungen, Profile und Spanisch-Fortschritt erhalten | bestanden |

### Weitere technische Einzeltests
- **ASR (MLX Whisper, Auto-Sprache):** Deutsch → „Hallo, ich bin Matteo. Schön, dass du da bist. Wie geht es dir heute?“ (2,1 s); Spanisch → „Hola, ¿qué tal? Hoy cocinamos juntos. Me encanta la cocina española.“ (2,2 s). Exakt korrekt bis auf phonetisch gleiche Schreibweise „Matteo/Mateo“.
- **TTS-Code-Switching:** Gemischter Satz → Spans `es:piper`, `de:av`, `es:piper`, `de:av`; Spanisch-Synthese 0,35 s für 2,74 s Audio (warm), Deutsch (AVSpeech) 1,7 s für 4,8 s Audio (warm), Piper Deutsch 2,4 s (warm).
- **Wake Word (Vosk DE+ES):** Offline-Streaming-Test: „Hey Mateo …“, „Hola Mateo …“, „Mateo, kannst du mir helfen?“ erkannt; Negativsatz nicht. WS-Test: Erkennung nach ca. 1,0 s, Begrüßung „¡Buenas noches! Noch nicht müde? Ich bin da – erzähl.“; nach Reset kein Doppel-Trigger. Freies Wort „Computer“ im Unit-Test erkannt.
- **Gedächtnis:** Explizite Regeln + LLM-Extraktion; Fakten in SQLite WAL; Trennung über ContextVar/Profilspalte; Export/Import/Edit/Delete-Endpunkte vorhanden.
- **TLS:** Pure-Python-Erzeugung (CA RSA 3072/10 Jahre, Server RSA 2048/397 Tage, SANs für `localhost`, `visible-ai.local`, Hostname, LAN-IPs) mit `ssl.create_default_context(cafile=ca.crt)` verifiziert.
- **Server-Video-Visual:** `tmp/acceptance_server.mp4` per ffprobe geprüft; zusätzlich im WebKit-iPhone-Emulator während der Wiedergabe als Screenshot geprüft.

## 2. Visuelle Kontrollen (tatsächliche Screenshots)

Screenshots in `docs/screenshots/`:

| Datei | Inhalt / Erkenntnis |
|---|---|
| `01_mobile_pairing.png` | iPhone-13-WebKit (390×844, DPR 3): Pairing mit Icon, Serverstatus, Code; keine Konsolenfehler |
| `02_mobile_face_clean.png` | Mateo fotorealistisch, Gesicht & Schultern, UI ruhig; Zoom nach Korrektur (vorher zu stark beschnitten) |
| `03_mobile_server_video_speaking.png` | Server-Video im iPhone-Emulator während Sprache: Mundöffnung sichtbar, Untertitel „¡Hola!“, Status „Mateo spricht“; `video.readyState=4`, `currentTime` läuft, kein Autoplay-Fehler |
| `04_mobile_upper.png` | Oberkörper-Szene (KI-generiertes Artwork, weißes Muskelshirt) |
| `05_mobile_seated.png` | Sitzende Ganzkörper-Szene (Sommershorts, Holzstuhl) |
| `06_mobile_standing.png` | Stehende Szene |
| `07_mobile_settings.png` | Einstellungen: Wiedergabemodus, Darstellung, Wake Word, Bildschirm wach halten |
| `08_mobile_chat.png` | Text-Chat mit Verlauf, Spanisch-Üben-Button |
| `09_mobile_landscape.png` | Querformat 844×390 mit rechter Steuerleiste |
| `10_admin_overview.png` | Admin-App (Edge, 1440×960): Status, QR, Pairing, Geräte, TLS |
| `mobile_speaking_viseme.png` / `mobile_speaking_closed.png` | Client-Modus (Canvas-Rig + WebAudio): Mund offen (Visem) vs. geschlossen bei „Der Sommer hatte diese leichte Freiheit“ – Lippensynchronisation sichtbar |
| `admin_overview_early.png` | früher Admin-Stand (gleiches Layout) |

**Dabei gefundene und behobene Mängel:**
1. Avatar in Portrait viel zu stark gezoomt (nur Augen/Nase sichtbar) → CSS-Breite für `face`/`upper` korrigiert; Oberkörper als Szene mit PiP ergänzt.
2. Gebrochenes Icon im Pairing (Icons lagen unter `/icons` statt `/static/icons`) → kopiert.
3. Admin-JS-Syntaxfehler (`]` statt `)`) und fehlende Funktionsdefinition während der Entwicklung → behoben, final mit JavaScriptCore und Edge ohne Fehler geprüft.
4. `RigRenderer._blink_alpha()`-Aufruffehler und fehlende `probe_encoders`-Definition im Server-Video → behoben, Hardware-Encoding verifiziert.
5. Server-Video-Fallback bei Fehler sauber auf Client-Rig.
6. Dunkler/zu kalter Teint → mediterranes Farb-Grading auf Basis + alle Sprites angewandt (siehe `tools/apply_mateo_grade.py`).

**Bekannte visuelle Einschränkungen (ehrlich):**
- Das **fotorealistische Rig-Gesicht** (aus synthetischem StyleGAN-Foto, farbgegradet) und die **KI-generierten Szenen-Artworks** (Oberkörper/sitzend/stehend, Pollinations/Sana) zeigen eine verwandte, aber **nicht identische Person**. Innerhalb der Szenen sind die drei Artworks konsistent; beim Sprechen wird auf das fotorealistische Rig als PiP gewechselt. Eine durchgängig identische 3D-/Neural-Identität über alle Perspektiven wurde nicht erreicht.
- Die Szenen-Artworks wirken teils illustrativ statt streng fotografisch; das Gesicht im Client-Modus ist fotorealistisch.
- Der Avatar entspricht nicht in jedem Detail der Vorgabe (Alter 23, sehr dunkle kurze Locken, definierte Bauchmuskulatur, sichtbare Arm-/Beinbehaarung): Gesicht wirkt eher Ende 20, Haare dunkelbraun statt schwarz, Körperartworks schlank-athletisch ohne explizite Betonung von Körperbehaarung; die Hose zeigt keine explizit betonte Kontur. Keine expliziten Darstellungen.
- **Wardrobe (Stand V1–V4, durch V5 überholt):** Ursprünglich nur der Standard-Look als echtes Artwork; die alten Outfit-Bilder waren Platzhalter. **V5-Stand:** sechs echte, animierte Looks mit Privatmodus-Schranke, siehe Abschnitt 10.
- Mimik: Emotionen wirken überwiegend auf Körperhaltung/Bewegung, Blick, Blinzeln, Tempo/Tonhöhe und Wortwahl; keine gelernten Gesichtsausdrucks-Blendshapes (außer Lächeln der Basis, Blinzeln, Blick). Traurigkeit/Überraschung werden nicht als eigene Gesichtsmuskelsprites gezeigt.

## 3. Latenz- und Ressourcenmessungen (Mac M3, unter Fremdlast)

| Messung | Wert |
|---|---|
| LLM (Nemotron 3.5 Bolt E4B, warm, kurze Antwort) | TTFT 0,3–1,3 s, gesamt 1,4–3,8 s |
| Erste Sprachausgabe Client-Modus (Textfrage → erster `speak_chunk`) | ca. 2,5–10 s (stark lastabhängig; Beispiel „Hallo Mateo …“ 10,2 s für 4 Chunks, andere Läufe 2,5–4,8 s) |
| Tool-Antwort (z. B. Einkaufsliste, Timer) ohne LLM | 0,7–0,9 s bis Chunk |
| Spanisch-Sprachübung (3 Chunks) | 3,7–3,9 s bis letzter Chunk |
| Server-Video | Render+Encode 0,42–1,05 s pro kurzem Chunk (VideoToolbox), Gesamtantwort durch LLM dominiert (4,6–17,6 s in Messläufen) |
| ASR | ca. 2,0–2,2 s pro kurzer Äußerung unter Last (MLX Whisper turbo) |
| Speicher | Prozess-RSS ca. 50–200 MB + Modelle (LM Studio ~4,2 GB, Vosk ~150 MB, MLX Whisper ~1–2 GB) |
| Netzwerk | WSS über LAN; WS-Ping 20 s, Heartbeat-Timeout 45 s, Reconnect-Backoff 0,8–8 s + Jitter; online/offline/visibility-Events |

## 4. iOS-/Safari-spezifische Prüfung

- **In WebKit (Playwright) mit iPhone-13-Profil (390×844, DPR 3) getestet:** Onboarding/Pairing, Audio-Unlock-Overlay, Server-Video-Wiedergabe mit Ton (`video.play()` nach Tap), Chat, Einstellungen, alle Darstellungsmodi, Hoch-/Querformat, keine JS-Fehler/Konsolenfehler, PWA-Manifest/Icons/Service-Worker-Route vorhanden. Headless-WebKit verweigert Mikrofon (wie erwartet) – die Fehlermeldung ist verständlich.
- **Nicht auf echtem iPhone 13 getestet (offen):** echtes Mikrofon, Berechtigungsdialoge, Audio-Unterbrechung durch Klingeln/Stummschalter, ScriptProcessor-Latenz, VAD/Barge-in-Schwellen mit Echounterdrückung, Wake-Streaming im Dauerbetrieb, echte PWA-Installation/Zertifikatsvertrauen, Standby/Wake-Lock, Wärme-/Akkuverhalten, Tailscale-Fernzugriff.
- **Bewertung native App:** Eine native iOS-App würde für Wake Word im Hintergrund (Always-on-Mikrofon) und zuverlässiges Hintergrund-Audio Vorteile bieten, erfordert aber App Store/Apple-Developer-Programm (kostenpflichtig) und Signierung. Ohne Genehmigung/Abo wurde keine native App gebaut; die PWA deckt die geforderten Funktionen im Vordergrund ab. iOS pausiert Wake-Erkennung bei gesperrtem Bildschirm/App im Hintergrund – im UI transparent kommuniziert.

## 5. Windows / Spooky-PC

- **Ermittelbar ohne Zugang:** Hostname `<SPOOKY-HOSTNAME>`, Windows 11 / Server 2025 Build 26100, IP <SPOOKY-LAN-IP>; offene Ports 445 (SMB) und 8096 (Jellyfin 12.4.0); SMB-Share `Seagate` beschreibbar; SMB-Login `<SMB-BENUTZER>` erfolgreich, aber **kein Admin** (C$/D$/ADMIN$ Zugriff verweigert, SCM/RPC-Zugriff verweigert); kein SSH/WinRM/RDP. CPU/GPU/RAM konnten daher nicht ausgelesen werden – der Installer protokolliert sie beim Lauf (`hardware.json`).
- **Vorbereitet und geprüft:** Installer-/Watchdog-/Backup-/Restore-Skripte syntaktisch mit PowerShell-Parser/PSScriptAnalyzer geprüft, Backup/Restore unter pwsh mit Testdaten durchgespielt, WinSW v2.15.0 SHA256-geprüft; Paket (557 MB) auf `/Volumes/Seagate/VISIBLE_AI/SpookyPC` gestaged, keine Secrets/data enthalten. Windows-Port im Code: pure-Python-TLS, faster-whisper-Worker, Piper DE/ES, Vosk, Video-Encoder NVENC/QSV/AMF/libx264, ffmpeg-Pfad, Konfiguration Ollama.
- **NICHT ausgeführt (offen):** Installation und Start auf dem Spooky-PC, Dienst-/Watchdog-/Backup-Task-Lauf, Hardware-Encoder auf dessen GPU, Ollama-Modellabruf, faster-whisper-Laufzeit, Hardware-/Energie-Messung. Nötig: Einmalig `\\<SPOOKY-LAN-IP>\Seagate\VISIBLE_AI\SpookyPC\deploy\windows\Install-Spooky.cmd` als Administrator auf dem Spooky-PC ausführen (z. B. über die bestehende Chrome-Remote-Desktop-Verbindung). Danach können Health-Status, Logs und `hardware.json` geprüft und der Mac-Dienst abgelöst werden.

## 6. Weitere offene Punkte / nicht umgesetzte Anforderungen

- Physisches Android-Gerät und physisches iPhone 13: nicht verfügbar, daher nur Emulation/WebKit/Edge.
- Home Assistant: Integration implementiert (lesend + optionale Steuerung), aber **nicht gegen eine echte Home-Assistant-Instanz getestet** (kein erreichbarer Dienst/Token).
- Esslingen-Live: Tool vorhanden, aber ohne konfigurierte URL keine echten Abfahrtsdaten; bestehende Abfahrtsanzeige wurde nicht verändert.
- Vision: Standardmäßig deaktiviert; Aktivierung mit lokalem `qwen3-vl-4b-instruct-mlx` ist konfiguriert, aber nicht Ende-zu-Ende getestet (Modellwechsel würde aktives LLM verdrängen).
- Optional Personenerkennung: keine Gesichtserkennung; nur optionale, einfache Stimmerähnlichkeitsprüfung (MFCC, kein biometrischer Schutz), standardmäßig aus.
- Wardrobe, echte Hintergrund-Push, echte Tailscale-Integration auf dem Mac, natives iOS-Background-Wake, Rechts-/Datenschutzprüfung (z. B. DSGVO, Patientendaten-Sperre nur als Prompt-Hinweis/Privatmodus) sind nicht abschließend umgesetzt.
- Der Systemprompt verbietet die Verarbeitung von Patientendaten; es gibt keine technische Inhaltsklassifizierung, die solche Eingaben erzwingt.
- Kosten: Es wurden keine kostenpflichtigen Dienste, Abos oder API-Schlüssel aktiviert. Genutzt: lokale Modelle, Open-Meteo, Wikipedia, Google-News-RSS, DuckDuckGo Instant Answer, Pollinations (kostenlose Bildgenerierung, Rate-Limit), StyleGAN-Beispielbild (thispersondoesnotexist.com).

## 7. Qualitätsnachbesserung v2 (15.12.2026)

### Avatar & Rendering
- **Neue fotorealistische Identität:** FLUX.2 klein 4B (lokal via mflux, kostenlos) erzeugte Face-, Oberkörper-, Sitzend- und Stehend-Fotos derselben 23-jährigen spanischen Mateo-Figur (Locken, Stoppeln, sonnengebräunte Haut mit Poren, weißes Ripp-Muskelshirt, enge Sommershorts, sichtbare Arm-/Bein-/Achselbehaarung). Alte Pollinations-Bilder ersetzt.
- **Ebenentrennung:** Apple Vision Subject Lifting erzeugt RGBA-Charakter-Cutouts; separat generierte Umgebungen (Wohnzimmer, Fensterlicht-Wand) werden mit weichem Umgebungs-/Kontakt-/Schattenwurf komponiert. Getrennte Ebenen liegen als `env.webp` + `char.webp` im Atlas.
- **Kein PiP mehr:** Jede Perspektive (`face` 1024×1024, `upper`/`seated`/`standing` 1024×1536) ist ein eigenes Vollbild-Atlas mit 14 neuronalen Visemen, Blinzeln und Blick; Client zeichnet Umgebung statisch und Charakter mit Atmung/Schwanken/Nicken (Canvas-Transformation), Server-Video rendert dieselben Ebenen (682×1024 bzw. 1024×1024) mit Hardware-H.264. Die Hauptansicht selbst spricht in allen Perspektiven.
- **Nachbesserungen aus visueller Abnahme:** Stehende Figur kleiner komponiert (Kopf nicht mehr unter der Status-Pille), Hand-/Hocker-Artefakt im Sitzbild retuschiert, Visem-Patches nachgeschärft, Querformat mit weich auslaufender Bühne und vollständiger Figur, Button-Label „Einstellungen“ wieder vollständig.
- **Geprüft:** `tmp/rig_v2/*_atlas_debug.jpg` (Visem-Alignments), `docs/screenshots/v2_*.png` (Idle + Sprechen in allen Ansichten, Querformat, Server-Video sitzend), `docs/media/mateo_v2_*.mp4` + Kontaktbögen, unabhängige visuelle Prüfung durch `mateo-visual`.

### Stimme
- **Qwen3-TTS 1.7B Voice-Clone (MLX, lokal)** ersetzt AVSpeech/Piper als Hauptstimme (Deutsch + europäisches Spanisch, Code-Switching pro Satz). Referenzstimmen offline per VoiceDesign aus Stimmbeschreibung erzeugt (keine reale Person geklont), `assets/voices/mateo_v2/`.
- **Latenz (M3, warm):** kurze Äußerungen 3,2–4,5 s (RTF ≈ 1,6–2,5). 0.6B-Variante getestet, brachte unter Last keinen klaren Vorteil → 1.7B bleibt.
- **Proben:** `docs/audio/mateo_v2_de.wav`, `_es.wav`, `_gemischt.wav`, `voice_samples_v2.json` (F0-Median 118–138 Hz, lebendige Variation; Whisper-Transkripte korrekt). Akustische Feinkontrolle mit menschlichen Ohren auf dem iPhone steht aus.
- Fallback auf AVSpeech/Piper bleibt (Windows/ohne MLX; per `VISIBLE_TTS_QWEN=0` für Tests).

### Gespräch
- Neue `style_rules` (Reaktion auf Gefühl zuerst, keine Wiederholungen/Floskeln/Emojis, europäisches Spanisch ohne „contame/platicar“, keine erfundenen Erinnerungen), Anti-Wiederholungs-Hinweis mit letzter Antwort, `presence_penalty 0.35` / `frequency_penalty 0.25`; Testantworten deutlich persönlicher und lebendiger.

### Mobiler Zugriff (iPhone 13)
- **Tatsächliche LAN-IP:** `<MAC-LAN-IP>` (en0). `<ALTE-LAN-IP>` war veraltet. Health/Admin/QR live ermittelt; Zertifikat enthält `<MAC-LAN-IP>`; Server bindet `0.0.0.0:8443`, macOS-Firewall aus; LAN-Zugriff mit CA verifiziert (HTTP 200), Pairing über LAN-IP getestet.
- **QR & Ein-Scan-Kopplung:** Pairing-QR wird automatisch mit aktueller URL erzeugt (`data/qr_final.png`, `pairing_final.json`); Scan mit `#p=CODE` koppelt automatisch (ohne Code-Eingabe) und zeigt danach den „Zum Home-Bildschirm“-Hinweis. Einmalcode bleibt Einmalcode (Wiederverwendung → 403).
- **Tailscale-Integration implementiert:** CLI-Erkennung (inkl. App-Bundle), `tailscale serve --bg --https=8443 https+insecure://127.0.0.1:8443` (Port 443 bleibt unberührt, kein Funnel), `primary_base_url` bevorzugt dann `https://<mac>.<tailnet>.ts.net:8443` (öffentlich vertrauenswürdiges Zertifikat → keine CA-Installation). Admin-UI zeigt Status, URL, QR und „Netzwerk & Tailscale prüfen“; Einrichtungsskript `tools/setup_tailscale.sh`.
- **Offen (einmalige Nutzeraktion):** Tailscale ist auf diesem Mac nicht installiert; Installation/Anmeldung erfordert das Tailscale-Konto (Admin-Passwort/Login) und konnte nicht autonom abgeschlossen werden. Danach automatisiert Mateo Serve + QR; LAN-Fallback mit CA bleibt bis dahin.
- Tests: `tests/test_tailscale_tls.py` (5 Tests grün), `tests/test_perspective_rig.py` (2 grün), `tests/test_lip_sync.py` (6 grün), isolierte Abnahme 43/43 grün.


## 8. Feinschliff v3 (15.12.2026)

### Körper, Posen & Ausstrahlung
- **Neue Posen mit FLUX.2 klein 4B** (Referenz `face_master`): Stehend (Hand in der Tasche, Gewicht auf einem Bein, leicht verschmitztes Lächeln), Sitzend (Hand an der Hüfte, offene Beinhaltung), Oberkörper (Arm hinter dem Kopf, Achselhaare sichtbar), neu **Lässig** (Beine gekreuzt, Hand in der Tasche) als fünfte Perspektive (`leaning`) in UI, Atlas, Server-Video und Auto-Rotation integriert.
- **Körperbehaarung** deutlich sichtbar auf Unterarmen, Unterschenkeln und Achseln (promptgesteuert, separat visuell geprüft). Shorts-Front dezent natürlich geformt. Schmier-/Tattoo-Artefakt am Unterarm der Lässig-Pose per Inpainting entfernt und Atlas neu gebaut.
- **Darstellung**: Status-Pille überdeckt im Stehen nicht mehr den Kopf; Querformat mit weich maskierter Bühne; Button-Label vollständig.

### Gesichtsanimation & Lippensynchronisation
- **Brauen-Sprite** (`brow_up`) für alle Atlanten aus den Gesichts-Landmarken synthetisiert und im Client/Server-Video mit Sprech-Envelope + gelegentlichen Impulsen eingeblendet (dezente Mimik).
- **Weichere Lippen**: Co-Articulation-Crossfade 40 ms (Cosinus), Attack 40 ms / Release 72 ms, amplitudengeführte Lippenöffnung, max. 2 Ebenen zur Vermeidung von Ghosting; Server-Smoothing τ = 34 ms.
- **Präzisere Wortzeiten ohne Zusatzmodell**: `_estimate_words` verankert Satzzeichen-/Phrasengrenzen per DP-Zuordnung an tatsächlich detektierte Sprechpausen (≥ 140 ms) im RMS-Envelope. Mittlerer Wortstart-Fehler gegenüber Qwen3-ForcedAligner: **Deutsch 0,076 s (vorher 0,36 s), Spanisch 0,091 s (vorher 0,17 s)**; Forced Aligner (1,3 GB, +0,5–1,3 s/Chunk) ist optional (`VISIBLE_QWEN_ALIGNER=1`), standardmäßig aus.

### Antwortgeschwindigkeit (Analyse & Optimierung)
- **TTS**: Wechsel auf `Qwen3-TTS-12Hz-1.7B-Base-4bit` (gleiche Stimme/Referenzen, RTF sauber 0,73–1,09 statt 1,69–3,86; 0,8 GB weniger RAM) + Speed-Mapping (lebhafter, kürzere Audios). Warmup erzeugt beim Start einmal „Hallo.“ (Kompilierung), damit die erste echte Antwort schnell ist.
- **ASR**: `whisper-small-mlx` (0,33–0,43 s statt 1,0 s; Worker 0,6 GB statt 2,3 GB), MLX-Cache wird nach jeder Anfrage geleert.
- **Server-Video**: OpenCV-Warping in uint8 (≈ 8–9 ms/Frame statt ≈ 48 ms; 5,6-s-Clip in 1,2–1,8 s statt 7–8 s), Pillow-Fallback erhalten; 5,6-s-Szene 682×1024, Gesicht 1024×1024, H.264 VideoToolbox.
- **Pipeline**: erster Chunk bewusst kurz (Satzende, frühe Klausel oder wenige Wörter), VAD-Stille 700 ms (vorher 900 ms), `memory.context_messages` 8, LM Studio mit 4096 Kontext / 1 Slot (≈ 0,3 GB weniger, stabilere GPU-Power), LLM-Gedächtnisextraktion nur noch bei möglichen persönlichen Fakten und nie während eines aktiven Turns (vorher zusätzlicher LLM-Aufruf nach jeder Antwort → 5–10 s Verzögerung der Folgerunde).
- **Gemessen (isolierte Instanz, teils hohe macOS-Hintergrundlast):** warme TTS-Chunks 1,5–3,5 s, ASR 0,55 s, Server-Render 0,3–1,5 s; erster Audio-/Video-Chunk in der Regel ≈ 4–7 s nach Texteingang (zuvor 12–30 s). Systemlast durch `mediaanalysisd`/Spotlight verursacht Streuung; auf dem iPhone nicht erneut gemessen.

### Beibehalten & geprüft
- Bestehende UI, Stimme (gleiche Referenzen/Modellfamilie), iPhone-Konnektivität (LAN-Proxy + Tailscale Serve HTTPS) unverändert funktionsfähig: Health über `127.0.0.1:8443`, `<MAC-LAN-IP>:8443` und `https://<mac>.<tailnet>.ts.net:8443` mit HTTP 200 geprüft.
- Tests: `tests/test_perspective_rig.py` (5 Perspektiven inkl. `leaning`, `brow_up`, Client/Server-Renderer), `test_lip_sync.py` 6/6, `test_tailscale_tls.py` 5/5; isolierte Abnahme 43/43 grün.
- Nachweise: `docs/screenshots/v3_*.png`, `docs/screenshots/v3_face_speaking_open.png`, `docs/audio/mateo_v3_*.wav` + `voice_samples_v3.json`, `docs/media/mateo_v3_*.mp4` + Kontaktbögen.
- **Offen:** praktische Hör-/Sehprüfung auf dem echten iPhone (Mikrofon, Latenz, Lippensynchronisation im Server-Modus) durch den Nutzer.

## 9. Qualitäts- und Latenzrunde v4 (15.12.2026)

### Optik, Posen & Füße
- **Neue FLUX.2-klein-4B-Bilder** (lokal via mflux, 4 Steps, 832×1248, Referenz `face_master.png` unverändert): Stehend, Sitzend, Oberkörper, Lässig sowie neu **Seitlich** (`side`: Dreiviertel-Pose, Hand am Bund, offene Beine). Dichteres, natürliches Körperhaar an Unterarmen, Unterschenkeln, Achseln und Brustansatz; leicht transparente cremeweiße Sommershorts mit dezenter, anatomisch natürlicher Kontur; alle Füße vollständig, scharf und mit definierten Zehen.
- **Pose „Seitlich“** als sechste Perspektive in Client (`SCENE_PERSPECTIVES`/`DISPLAY_MODES`), UI-Einstellungen, Admin-Galerie, Server-Video, Persistenz, Service Worker (`mateo-v9`) und Build-Pipeline (`tools/build_perspective_rig.py`) integriert.
- **Atlanten neu gebaut** (`standing`, `seated`, `leaning`, `upper`, `side`; 14 Viseme, Blink, Gaze, Brow, getrennte `env`/`char`-Ebenen; `face`-Atlas unverändert). Laufzeit-Assets synchron in `assets/rig/`, `web/static/rig/`, `assets/avatar/mateo_v2/` und Poster in `web/static/avatar/`.
- **Füße & UI-Framing behoben:** Ganzkörper-Ansichten werden in Portrait und Querformat als 2:3-Bühne oberhalb von Untertiteln/Steuerleiste verankert (weiche Randmaske in den Ambient-Hintergrund), der dunkle untere Verlauf wurde deutlich reduziert. Damit sind Kopf, Beine und Füße in allen Ganzkörper-Screenshots vollständig und unverdunkelt sichtbar (Gegenprobe mit Sprach-Untertiteln: `docs/screenshots/v4_mobile_*_speaking.png`, `v4_landscape_standing_speaking.png`, `v4_desktop_*`).
- **Unabhängige visuelle Prüfung (`mateo-visual`)** der Rohbilder, UI-Screenshots und Kontaktbögen: Identität konsistent, Shorts-Kontur dezent, Füße frei & scharf. Zwei Befunde wurden direkt behoben: (1) „Tigerstreifen“-Armhaar am Oberarm der Oberkörper-Pose → gezielter FLUX-Edit `raw_upper_v4b.png` (weiches natürliches Hautbild am Oberarm, feines Unterarmhaar, Achsel-/Brusthaar erhalten), neuer Cutout/Compose/Atlas; (2) fehlende Mundöffnung/Ghosting in den Vorgänger-Kontaktbögen → Visem-Gewichte und Alpha-Blending korrigiert (siehe unten), Kontaktbögen neu erzeugt.
- **Verbleibende kosmetische Mängel:** In der Sitzpose sind kleine Holzstummel der Hockerstrebe an der Wadeninnenseite sichtbar und der Kontaktschatten wirkt weich (Figur wirkt leicht schwebend); die Oberkörper-Pose hat einen weichen hellen Lichtsaum hinter dem erhobenen Arm. Nicht blockierend, nicht vollständig retuschiert.

### Animation & Lippensynchronisation
- **Client (`web/rig.js`)**: Kopfbewegung über leicht überdämpfte Federn (langsame Drift, Atmung, Aufmerksamkeits-Shifts, betonungsgetriebene Nicker mit Hysterese statt 2–3-Hz-Silbenoszillation), realistische Blinzelintervalle (1,6–8,5 s, 150–220 ms, 12 % Langblinzeln, 18 % Doppelblinzeln), Blick als Kamera-Fixation mit seltenen 40/55-ms-Sakkaden plus Denk-Blick, betonungsgeführte Brauen, Gesprächsphasen `idle`/`listening`/`thinking`/`speaking` über `setActivity()`.
- **Viseme**: Kräftige, normalisierte Gewichte (dominant ~0,9; max. 2 Ebenen, Übergangs-Layer 0,55), Co-Articulation-Crossfade 34 ms, Attack 28 ms / Release 42 ms; zwischen Wörtern schließen die Lippen über Timeline-Lücken. Server-Video nutzt dasselbe Modell (`app/rig.py weights_track`, `app/video.py`), Alpha-Formel korrigiert (zuvor quadratische Abschwächung), Blinzel-/Blick-/Brauen-Pläne erneuert.
- **Nachweis:** 6 servergerenderte 5,6-s-Clips (`docs/media/mateo_v4_{face,upper,seated,standing,leaning,side}.mp4`, 682×1024 bzw. 1024×1024, H.264 VideoToolbox, 0,72–1,52 s Render+Encode pro Clip) + Kontaktbögen; Client-Sprechframes in `docs/screenshots/v4_*_speaking.png`. Die finalen Kontaktbögen zeigen sichtbare Mundöffnung mit Zähnen (z. B. `mateo_v4_face_contact.jpg`, Frame 3; Client `v4_mobile_standing_speaking.png`).

### Hands-free-Sprachsteuerung
- **Wake-Pipeline (Mac) auf VAD + Whisper umgestellt:** `WakeStream` segmentiert 16-kHz-PCM (20-ms-Frames, 300 ms Pre-Roll, Start ab 40 ms, Mid-Speech-Kandidaten ab 1,0 s alle 0,5 s bis 2 s, Segmentende nach 300 ms Stille, max. 3,2 s); Kandidaten werden seriell über den persistenten `whisper-small-mlx`-Worker verifiziert. `match_spoken_wake()` akzeptiert phonetische Schreibweisen (mateo/matteo/mathew/matiu/matio/heimatio …), schließt Verwechslungen (mathe/meteo/matte/marco …) aus, prüft den Namen nur in den ersten vier Tokens und unterstützt Custom-Wörter ohne Namens-Fallback. Vosk wird auf dem Mac-Pfad nicht mehr benötigt (Windows-Deployment unverändert).
- **Client:** Adaptive End-of-Speech-Stille 480 ms (sehr ruhiger Ausklang) bzw. 640 ms, **0,62 s Pre-Roll** vor VAD-Aufnahmen (behebt abgeschnittenen Wortanfang: vorher transkribierte Whisper „Das ist die Heute.“, danach exakt „Wie geht es dir heute?“), Barge-in mit 320-ms-Schonzeit, 300-ms-Anhaltung, erhöhter Schwelle und 300-ms-Nachhall-Sperre; Passiv-Wake-Streaming nur bei idle/passiv (kein Echo/Selbstauslösen). Bei Video-Fallback wird Inline-PCM nachgereicht.
- **Sofortige Begrüßung:** 6 situative Begrüßungen werden beim Start mit Qwen vorab synthetisiert und mit Voice-Signatur gecacht; die Wake-Begrüßung kommt als `speak_chunk` mit `tts_ms=0` und Inline-PCM in ~13–15 ms beim Client an.
- **Wake-Testevaluierung** (11 Positiv-Äußerungen „Mateo/Hey Mateo/Hola Mateo“ mit 4 Stimmen, 8 negative Sätze, `tmp/wake_eval.py`): **11/11 erkannt, 0/8 Fehlauslösungen**, Erkennung 0,27–1,27 s nach Äußerungsende unter Last. Neue Unit-Tests `tests/test_wake_v4.py` (7 Tests, grün).
- **Echter Hands-free-E2E-Nachweis** (Desktop-Chromium/Edge mit synthetischem Mikrofon-WAV, `docs/handsfree_v4.json`, `docs/screenshots/v4_handsfree_{greeting,end}.png`): Nach einmaligem Klick auf „Audio freigeben“ löst „Hey Mateo“ (erkannt als „Hey, Matthew!“) die gecachte Begrüßung aus; danach automatisch VAD-Aufnahme von „Wie geht es dir heute?“ (ASR exakt, 0,627 s) → Antwort mit Audio; anschließend Follow-up „Was machst du heute noch?“ **ohne erneutes Wake und ohne Klick** (ASR exakter Text, 1,418 s) → Antwort. Insgesamt 1 Wake, 2 `user_text`-Sendungen, 7 `speak_chunk`s, 0 Fehlauslösungen. Einschränkung: synthetisches Mikrofon im Desktop-Browser, kein reales akustisches Echo/kein echtes iPhone.

### Latenz (Analyse, Maßnahmen, ehrliche Bilanz)
- **Umgesetzte Maßnahmen:** LLM-Prompt-Cache (statischer Systemprompt inkl. stabiler Top-Memories, dynamischer Kontext-Header im letzten User-Text, `meta.model_text` in SQLite, append-only Verlauf mit Batch-Trim statt Slide-Fenster), Keep-Warm-Ping nach Antworten (nur bei Bedarf statt Dauerfeuer), Inline-PCM im WS (spart HTTPS-Roundtrip), `auto`→Client-Rig auf allen Geräten inkl. iPhone (kein MP4-Render-Warten), gecachte Wake-Begrüßungen, adaptive VAD-Stille + Pre-Roll, Qwen-Worker bleibt bei Barge-in-Cancel warm (Stale-ID-Skip statt Prozess-Kill), LLM-TTL 24 h.
- **Benchmark `tools/bench_latency.py`** (8 realistische DE/ES-Sprachfragen, 2 Warmups, Client-Modus, Ende-der-Sprache→erster hörbarer Ton inkl. 490 ms VAD + 70 ms Client-Dekodierung; `docs/latency_v4.json`, Lauf 15:21–15:24, Lastavg. 2,3–4,0): **Ende Sprache → erster hörbarer Ton Median 5,60 s, p95 6,78 s** (Min 5,17 / Max 6,78; erster Chunk Median 5,52 s / p95 6,71 s); **ASR Median 1,71 s, p95 1,95 s** (Worker 1,57/1,83 s); **Server (Text gesendet → erster Chunk, LLM + TTS) Median 3,40 s, p95 4,71 s**.
- **Zielbewertung:** Die Vorgaben „erster hörbarer Ton 1–2 s, Antwortstart 2–3 s“ wurden auf diesem 16-GB-MacBook Air M3 unter realer Hintergrundlast **nicht erreicht** (Faktor ~2). Ursachen: (1) LM Studio (4,2 GB Modell, ~5,4 GB RSS), Qwen-TTS-Worker (~2,5 GB) und Whisper-Worker (~0,6 GB) können auf 16 GB Unified Memory nicht gleichzeitig im GPU-Arbeitssatz bleiben; jeder Wechsel LLM↔TTS/ASR kostet 1–4 s Page-in (Hot-Cache-Einzelmessung LLM 0,30–0,50 s TTFT vs. 2–6 s nach TTS/ASR; TTS kurz warm 1,36 s, ASR warm 0,45 s vs. 1,5–2,6 s kalt); (2) macOS-Hintergrunddienste (`StorageManagementService`, `mediaanalysisd`, Spotlight, Edge) erzeugen Lastspitzen mit 2–5× Streuung; (3) kurze Qwen-Chunks kosten auch warm ≈ 1,35 s + Overhead; (4) Streaming-TTS (erster Audio-Chunk ~0,5 s) wurde in V4 nicht eingeführt, um Stimmqualität, Wortzeitsynchronisation und Stabilität nicht zu gefährden – **in V5 nachgeholt und auf alle geeigneten Chunks erweitert (Abschnitt 10)**. Ohne GPU-Wechselkosten wären nach Einzelmessungen ~2,7–3,0 s realistisch; verbleibende Hebel sind Streaming-TTS, ein gemeinsamer MLX-Prozess/kleineres Modell oder mehr Unified Memory – nicht durch Stimmqualitätsverlust erkauft. V3-Vergleich: zuvor erster Chunk 4–7 s (Text→Chunk, ohne VAD/ASR) bzw. 12–30 s in V2 unter Last; V4 erreicht jetzt Ende-Sprache→Ton 5,2–6,8 s inklusive VAD/ASR unter Last, mit gecachter Begrüßung ~15 ms nach Wake.
- **Hinweis:** Mit `VISIBLE_TTS_QWEN=0` (schneller Funktionstest) besteht der historische Abnahmetest „Spanische Stimme (Piper es_ES)“ weiter; im Qwen-Produktivmodus nutzt Spanisch erwartungsgemäß die Qwen-Stimme (`spans.es.engine=qwen3`).

### Tests, Nachweise & Grenzen
- **Akzeptanz:** Isolierte Abnahme mit `VISIBLE_TTS_QWEN=0` **43/43 grün** (`docs/acceptance-results.json`, Lauf 15:20); ein erster Lauf mit Qwen hatte den Piper-Engine-Check sowie einen transienten externen Recherche-Check (0 Quellen) und einen durch fehlendes `onnxruntime` (während einer Experiment-Installation entfernt, danach wiederhergestellt) bedingten Piper-Fehler; nach Wiederherstellung 43/43.
- **Unit-Tests:** `test_perspective_rig`, `test_lip_sync`, `test_tailscale_tls`, `test_wake_v4` → **20/20 grün**.
- **Nachweise:** `docs/screenshots/v4_*.png` (19 Screenshots: Mobile Portrait alle Ansichten idle + Ganzkörper sprechend, Landscape, Desktop, Handsfree), `docs/handsfree_v4.json`, `docs/visual_v4.json`, `docs/latency_v4.json`, `docs/media/mateo_v4_*.mp4` + Kontaktbögen, `docs/acceptance-results.json`.
- **Offen:** Praktische Abnahme auf dem echten iPhone 13 über Tailscale (Mikrofon-Berechtigung, Echo/Barge-in im Lautsprecherbetrieb, Latenz, PWA-Installation), echtes akustisches Echo, Langzeit-/Akkuverhalten; kosmetische Retusche der Sitzpose (Hockerstummel/Kontaktschatten) und des Upper-Lichtsaums; optionales Streaming-TTS. Keine kostenpflichtigen Dienste, keine Änderung an `face_master.png`, Stimme (Qwen-Referenzen) oder Pairing-/Tailscale-Konfiguration.

## 10. Qualitäts-, Garderoben- und Latenzrunde v5 (15.12.2026)

### Garderobe, Looks & Stehend-Pose
- **Sechs echte Looks als eigene animierte Vollbild-Atlanten** (FLUX.2-klein-4B-Edits auf Basis `raw_standing_v4.png`/`face_master.png`, Cutout → Compose auf die gemeinsame Wohnzimmer-Szene → 18-Sprite-Atlas je Look):
  - `freizeit` = Standard (weißes Muskelshirt + Sommershorts, identisch mit Perspektive `standing`), `shirtless` (Oberkörperfrei), `boxers` (körperbetonte graue Boxershorts, klar ausgeprägte Kontur), `swim` (körperbetonte dunkelblaue Badehose, klar ausgeprägte Kontur), `sleep` (offenes Leinenhemd + graue Lounge-Hose), `artistic` (Aktstudie mit Leinentuch, das den Intimbereich in allen Frames vollständig verdeckt).
  - Finale Rohbilder: `assets/avatar/mateo_v2/raw_standing_v5.png` (dichtere, natürliche Beinbehaarung auf Ober-/Unterschenkeln; gegenüber `raw_standing_v4.png` sichtbar dichter – verschiedene Dateien/Hashes), `raw_shirtless_v5.png`, `raw_boxers_v5.png` (Retry `boxers2`), `raw_swim_v5.png` (Retry `swim3`), `raw_sleep_v5.png`, `raw_artistic_v5.png` (Retry `artistic2`; das erste Artistic-Bild wurde verworfen).
  - Sechs Atlanten gebaut (`standing`, `shirtless`, `boxers`, `swim`, `sleep`, `artistic`; je 21 Dateien/18 Viseme + Blink/Gaze/Brow, 245–258 s pro Atlas in zwei 3er-Batches); Poster `web/static/avatar/mateo-<look>.jpg` und Outfit-Thumbnails `web/static/avatar/outfits/<id>.jpg` synchronisiert; `.gitignore` whitelistet die sechs benötigten Thumbnails; Service Worker `mateo-v11` nimmt die Look-Bilder in den Precache auf.
- **Privatmodus-Schranke doppelt:** Sprachbefehle (`app/tools.py::handle_scene_outfit`) prüfen `session.private_mode`, der Client (`applyWardrobeOutfit`/Klick-Handler) prüft `State.isPrivate`. Private Looks (`shirtless`, `boxers`, `swim`, `artistic`) werden nie aus `localStorage` wiederhergestellt (`settingsForStorage()` entfernt sie beim Speichern, `sanitizeSettings()` beim Laden); innerhalb einer laufenden Privatmodus-Sitzung bleiben sie als Laufzeit-Look erhalten (nicht durch `saveSettings()`/Asset-Probe zurückgesetzt). Beim Ausschalten des Privatmodus wird automatisch auf Standard (`freizeit`/`standing`) zurückgefallen; Privatmodus gilt bewusst nur pro Sitzung (nach Reconnect aus).
- **Nachweise:** `docs/wardrobe_voice_v5.json` (WebSocket-Sprachtests: 6/6 Prüfungen – Badehose außerhalb Privat blockiert, in Privat erlaubt; Aktstudie in Privat erlaubt; Standard-Look und Schlafanzug öffentlich erlaubt; Boxershorts nach Privatmodus aus blockiert), `docs/wardrobe_ui_v5.json` + `docs/screenshots/v5_wardrobe_{locked,private_unlocked,freizeit,shirtless,boxers,swim,sleep,artistic,after_private_off}.png` (6 Kacheln, 4 gesperrt vor Privatmodus, 0 gesperrt in Privat, Klick auf gesperrte Badehose abgelehnt, alle 6 Looks angewandt, Rückfall auf `standing` nach Privatmodus aus, 0 Page-Errors). Manuelle Look-Auswahl zeigt keinen Toast mehr über dem Gesicht; doppelte Privatmodus-Toasts wurden entfernt.
- **Unabhängige visuelle Prüfung (`mateo-visual`):** Alle sechs Looks **bestanden** (Identität, Locken, Hautton, Körper-/Beinbehaarung, Szene, Füße, Boxershorts/Badehose mit klarer, realistischer, nicht expliziter Kontur; Aktstudie verdeckt). Nach Korrektur der Screenshot-Aufnahme (Scrollposition) und Toast-Unterdrückung auch **App-/Garderoben-UI bestanden** (2:3-Kacheln vollständig, Privat-Badges sichtbar, kein Gesicht verdeckt). Verbleibende Kleinigkeiten: weicher, leicht unscharfer Saum der Schlafanzughose unterhalb der Knie, leicht grafisch nachgedunkelte Beinbehaarung an Oberschenkel-Außenkanten/Knöcheln, weicher Compositing-Bodenschatten.

### Mundanimation & Lippensynchronisation
- **Opaker Lippen-Morph** in Client (`web/rig.js`) und Server-Video (`app/rig.py::viseme_track`, `app/video.py`): vorherige Mundform bleibt deckend darunter, nächste blendet cosinusförmig darüber (32 ms bei M/F/W, 50 ms bei Vokalen, 22 ms Vorlauf, 60 ms Ausklingen). Kein Durchscheinen der Basisläche, keine harten Patch-Kanten.
- **Geschlossenes Bilabial-`M`:** Die TalkingHead-`M`-Sprites zeigten einen schmalen Zahnstreifen. Für alle 11 Atlanten (Client `web/static/rig/` + Server `assets/rig/`; Backup `tmp/backup_viseme_M/`) wurde das `M`-Sprite durch einen geschlossenen Mund-Patch aus dem freigegebenen Basisbild mit der bisherigen weichen Sprite-Alpha-Maske ersetzt. Damit ist der Lippenverschluss bei `M` vollständig.
- **Unabhängige Prüfung (`mateo-visual`, 2 Runden):** Erst „mit Einschränkungen bestanden“ (M ohne Verschluss, Geisterzähne bei A↔M, statische äußere Kinnkontur), nach der `M`-Korrektur **„Bestanden“**. Belege: `docs/media/mateo_v5_mouth_sequence.jpg`, `mateo_v5_mouth_detail_1.jpg` (50 fps 1.24–1.92 s), `mateo_v5_mouth_detail_2.jpg` (2.52–2.80 s), `mateo_v5_mouth_detail_3_AM.jpg` (fokussiert A→M→I), Face-/Look-Server-Videos `docs/media/mateo_v5_*.mp4` + Kontaktbögen.
- **Verbleibende Mängel (niedrig–mittel):** systembedingt je ein 20-ms-Übergangsbild bei A↔M mit halbtransparenter Zahn-/Lippenüberlagerung (kein geometrisches Lippen-Warping); äußere Kinnkontur senkt sich bei weitem `A` kaum ab; Beurteilung im laufenden 50-fps-Video mit Ton steht beim Nutzer aus.

### Freihändige Folgegespräche
- **Ursachenbehandlung im Client (`web/app.js`):** Pre-Roll (0,90 s) nur im echten Leerlauf (nicht während TTS/Wiedergabe, keine 300-ms-Nachhallphase), wird bei Turn-Start/Wiedergabe geleert; aktives Fenster (25 s) wird durch jede Aktivität verlängert und läuft während laufender Turns nicht ab; adaptive VAD-Stille 480/640 ms; Barge-in-Schwelle `max(2·th, 0,055)` mit 280 ms Schonzeit/260 ms Anhaltung; Fehler-/Idle-Pfade schließen Turns sauber ab; `/api/transcribe` mit 25-s-Abort-Timeout; Recovery bei unerwartet beendetem Mikrofontrack (`track.onended` → Neuaufnahme).
- **Streaming-TTS (`app/workers/qwen_tts_worker.py`, `app/tts.py`, `app/orchestrator.py`):** Qwen3-TTS `stream=True` (0,20-s-Chunks); alle geeigneten Chunks (Client-Modus, Qwen aktiv, ≥ 14 Zeichen und ≥ 3 Wörter, einsprachig) werden gestreamt. Erster Teil an erster Energiepause ab 0,46 s (max 1,0 s), Folgeteile ab 0,62 s, Inline-PCM + proportionale Visem-Timeline je Teil, lückenlose Wire-Indizes; kurze/mehrsprachige Chunks fallen klassisch zurück; Reststücke < 85 ms werden verworfen; `cmd=stream` schreibt Protokollzeilen am Modell-Stdout-Redirect vorbei. Im Browser gemessen sind die Wiedergabelücken nach dem ersten Teil klein (0–215 ms, ein Chunk-Grenzen-Ausreißer 501 ms) statt 2–3,4 s.
- **E2E-Nachweis (`docs/handsfree_v5.json`, Screenshots `docs/screenshots/v5_handsfree_followup{1,2}.png`, `v5_handsfree_end.png`):** Desktop-Edge mit synthetischem Mikrofon; 1× Wake „Hey Mateo“ → gecachte Begrüßung → **4 von 4 Folgefragen ohne Button und ohne erneutes Wake** beantwortet (Deutsch x3, Spanisch x1; ASR u. a. „Hey, wie geht es dir heute?“, „Erzähl mir kurz, was du heute schönes erlebt hast.“, „Was kochst du heute Abend?“, „¿Qué tal tu día?“ – im letzten Lauf fehlte „Hola“ im Transkript, Antwort kam trotzdem). EOS→erster hörbarer Ton im warmen Lauf: 7,83 / 6,32 / 3,28 / 3,64 s (Median 4,98 s), alle Antwortteile gestreamt. Ein Lauf direkt nach Serverstart zeigte 13,9 s bei Frage 1 (Konkurrenz mit Begrüßungs-Cache/Qwen-Worker); ein früherer Lauf mit synthetischem Mikrofon verlor einmal die Aufnahme, weil der Test-Harness nach `releaseCapture` denselben beendeten Track zurücklieferte – behoben durch frisches `MediaStreamDestination` im Harness und Track-Recovery im Client. Harness zählt Chunks/Antworttext jetzt erst nach `turn_done` (vorher nur erster Teil).
- **Grenzen:** synthetisches Mikrofon im Desktop-Browser, kein echtes akustisches Echo, kein echtes iPhone; Barge-in während laufender TTS lässt den Qwen-Worker die aktuelle Generierung noch beenden (nächster Turn wartet ggf. kurz); ein Stream-Fehler nach dem ersten Teil bricht den Rest des Satzes still ab (kein Retry).

### Antwortgeschwindigkeit (ehrliche Bilanz)
- **Benchmark `tools/bench_latency.py`** (8 DE/ES-Fragen, 2 Warmups, Client-Modus, 480 ms VAD + 70 ms Client-Dekodierung, isolierte V5-Instanz mit Qwen + LM Studio 4096/1 Slot, `VISIBLE_TIMING=1`; finaler Lauf 17:10–17:13 in `docs/latency_v5.json`): **Ende Sprache → erster hörbarer Ton Median 3,77 s, p95 10,75 s (Min 3,22 / Max 10,75 / Mittel 5,10); erster Chunk Median 3,70 s; ASR Median 0,60 s (p95 1,76 s); Server Text→erster Chunk Median 2,55 s (Min 1,85 / Max 8,87)**. Sechs von acht Turns lagen bei 3,2–4,8 s; zwei Ausreißer (7,47 s und 10,75 s) entstanden durch LLM-TTFT-Spitzen (ca. 6,3 bzw. 8,9 s).
- **Vergleich V4 → V5:** Median 5,60 s → 3,77 s (ca. −1,8 s), bester Turn 5,17 s → 3,22 s. **p95 ist wegen der Ausreißer schlechter** (6,78 s → 10,75 s); frühere V5-Läufe streuten stark (Median 5,09 s bzw. 6,66 s, p95 10,04 s bzw. 13,3 s). Die Streuung ist größer als der Streaming-Gewinn.
- **Ursachen & unabhängige Alternativenbewertung (`mateo-alternatives`):** 16 GB Unified Memory; LM Studio (~5,4 GB), Qwen-TTS-Worker (~2,5 GB) und Whisper (~0,6 GB) werden komprimiert/pagen (Swap ~3 GB); warme Prompt-Cache-Treffer kosten 0,55–0,95 s TTFT, ohne abgeschlossenen Keep-Warm-Ping 1,36–8,94 s; Keep-Warm-Pings dauern 2,4–7,2 s und können bei 1 Slot einen folgenden echten Request überholen/blockieren; TTS-Erster-Teil 1,0–4,0 s (kalt > 3 s). Die erste Frage nach frischem Serverstart ist kalt (17–20 s beobachtet).
- **Zielbewertung:** Das Ziel „erster hörbarer Ton 1–2 s“ wird auf diesem M3/16 GB mit den aktuellen Modellen **nicht erreicht**. Typischer warmer Pfad ist ca. 3–4 s; selbst mit LLM/ASR bei 0 bleiben VAD 0,48 s + TTS-Erster-Teil ~1,0 s + Client 0,07 s ≈ 1,6 s. Realistische nächste Hebel (nicht mehr umgesetzt): Warm-up von ASR/LLM bei Sprechbeginn und nach Boot/Wake, Keep-Warm-Timing/A-B-Schalter, ggf. anderer Erst-Chunk-Schnitt; Modell-/Stimmwechsel wären eine Nutzerentscheidung. Keine kostenpflichtigen Dienste, keine Änderung an `face_master.png`, Stimme oder Pairing/Tailscale.

### Tests, Nachweise & Grenzen
- **Unit-Tests:** `tests.test_perspective_rig` (11 Perspektiven inkl. 5 Looks), `tests.test_lip_sync` (6), `tests.test_tailscale_tls` (5), `tests.test_wake_v4` (7), `tests.test_v5_features` (7: Garderoben-Konfiguration/Sprachrouting/Privatmodus, opaker Visem-Track, Streaming-Slice/Cut) → **27/27 grün** (`PYTHONPATH=. .venv/bin/python -m unittest ...`, 17:13).
- **Isolierte Abnahme:** `VISIBLE_TTS_QWEN=0 .venv/bin/python tests/run_acceptance.py` → **43/43 grün, 0 fehlgeschlagen, 0 übersprungen** (`docs/acceptance-results.json`, 2026-12-15 17:20:09 für den finalen Code; V4-Ergebnis unter `docs/acceptance-results-v4.json`; ein vorheriger Lauf mit zwischenzeitlichem Stand hatte 42/43 wegen des bekannten transienten externen Recherche-Checks mit 0 Quellen). Der Lauf nutzt `VISIBLE_TTS_QWEN=0` (Piper-Spanisch-Check); Produktivmodus nutzt Qwen.
- **Unabhängiger Code-Review (`mateo-review`):** bestätigte doppelte Privatmodus-Schranke, keine localStorage-Wiederherstellung, lückenlose Wire-Indizes, Worker-Stale-Skip und Warmbleiben, Pre-Roll nur im Leerlauf. Behobene Befunde: Pausen nach erstem Teil (→ Streamen aller Chunks), hängende Transkription (→ Timeout), fehlende Track-Recovery (→ `onended`), private Looks wurden durch `saveSettings()` zurückgesetzt (→ `runtimePrivate`/`settingsForStorage`), doppelte Toasts, Outfit-Thumbnails ignoriert/ohne Precache, Harness-Metriken. Offen dokumentiert: Barge-in-Worker-Verzögerung, stiller Teile-Abbruch bei Stream-Fehler, lokaler Privatmodus pro Sitzung, `devices.private` in Admin-Liste bleibt 0 (Altbefund), kein Commit/Push im Arbeitsstand.
- **Produktion:** `de.visibleai.server` per launchd sauber neu gestartet (ein Prozess, `runs=1`, keine isolierten Testserver/Worker mehr aktiv); `/api/health` = HTTP 200 über `127.0.0.1:8443`, `<LAN-IP>:8443` und `https://<mac>.<tailnet>.ts.net:8443`; Tailscale Serve aktiv; LM Studio mit `nvidia-nemotron-3.5-bolt-e4b-mlx` (4096 Kontext / 1 Slot / TTL 24 h) geladen; Qwen-TTS-Worker beim Start warm.
- **Offen (Nutzerabnahme):** echtes iPhone 13 über Tailscale (Mikrofon, Echo/Barge-in, Latenz, PWA), echtes akustisches Echo, Latenz auf dem iPhone; Hörprüfung der gestreamten Sprache (Rhythmus/Übergänge zwischen Teilen); evtl. Retusche Schlafanzugsaum.
