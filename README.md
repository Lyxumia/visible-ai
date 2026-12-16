# VISIBLE AI – Mateo

Lokaler, sichtbarer KI-Companion nach dem funktionalen Vorbild von **Napster Visible AI / Napster View** – mit fotorealistischem Avatar, natürlicher deutscher Sprachinteraktion, europäischem Spanischunterricht, Langzeitgedächtnis, lokaler Wake-Word-Erkennung und installierbarer PWA für iPhone, iPad und Android.

> **Kurzstatus:** Mateo läuft weiterhin als Mac-Dienst **und** seit 15.12.2026 als eigenständiger 24/7-Dienst auf dem **MATEO SERVER** (Windows 11, Celeron N5105, 16 GB, Ollama + faster-whisper + Piper). Zugang: `https://win-v6vfs34g5f3.tail3f381d.ts.net:8443/` (Tailscale Serve, vertrauenswürdiges HTTPS). Auf dem Server wurden **43/43 technische Prüfungen** bestanden; Latenz, Ressourcen, Grenzen und die offene echte iPhone-Abnahme stehen in [MATEO SERVER](docs/WINDOWS_SERVER.md). Siehe auch [Testbericht](docs/TESTBERICHT.md) und [Windows-Deployment](docs/WINDOWS_SPOOKY.md).

---

## 1. Sofort starten (Mac, aktueller Entwicklungs-/Administrationsstand)

| Was | Wo |
|---|---|
| **Admin-App** | `/Applications/Visible AI.app` · Desktop-Verknüpfung `~/Desktop/Visible AI.app` |
| **Admin im Browser** | `https://127.0.0.1:8443/admin` (Admin-Schlüssel in `data/secrets.json` → `admin_token`) |
| **Mateo-Anzeige (mobil)** | `https://<MAC-LAN-IP>:8443/` – Pairing-Code + QR in der Admin-Oberfläche unter „Übersicht“ |
| **CA-Zertifikat** | `https://<MAC-LAN-IP>:8443/ca.crt` (auf iPhone/iPad/Android installieren und vertrauen) |
| **Dienststeuerung** | `tools/visible-ai-server status|start|stop|restart|logs|urls` |
| **Autostart/Watchdog** | LaunchAgent `~/Library/LaunchAgents/de.visibleai.server.plist` (`KeepAlive`, `RunAtLoad`) |
| **Aktueller Pairing-Stand** | `data/pairing_final.json`, QR: `data/qr_final.png` (Codes sind 15 Minuten gültig und einmalig – in der Admin-App jederzeit neu erzeugbar) |

### iPhone 13 verbinden (Safari → PWA)

1. Im WLAN `<LAN-SUBNETZ>` sein (oder Tailscale nutzen, siehe unten).
2. `https://<MAC-LAN-IP>:8443/ca.crt` in Safari öffnen → Profil installieren (Einstellungen → Allgemein → VPN & Geräteverwaltung) → **Einstellungen → Allgemein → Info → Zertifikatsvertrauen → Visible AI Local CA aktivieren**.
3. In der Admin-App unter **Übersicht** den QR-Code scannen bzw. `https://<MAC-LAN-IP>:8443/#p=<CODE>` öffnen.
4. In Safari **Teilen → Zum Home-Bildschirm** (öffnet Mateo im Vollbild). Beim ersten Tippen Audio freigeben; Mikrofon/Kamera nur nach ausdrücklicher Freigabe.
5. Optional in der App unter Einstellungen: **Lokal** (Canvas-Rig, WebAudio) oder **Server-Video** (H.264 hardwarebeschleunigt via VideoToolbox) wählen. „Auto“ nutzt auf allen Geräten inklusive iPhone das **lokale Client-Rig** mit progressiven WAV-Chunks, damit die Antwort ohne Video-Render-Wartezeit sofort hörbar ist; Server-Video bleibt als explizite Option verfügbar.

**Sicherheit:** Alle Verbindungen sind TLS-verschlüsselt (eigene lokale CA, SANs für LAN-IP, Hostname, localhost). Admin-API nutzt Bearer-Token, Geräte werden über Einmal-Pairing-Codes gekoppelt und können einzeln widerrufen werden; Medienlinks sind zeitlich signiert; CSP, HSTS, Permissions-Policy und Security-Header sind aktiv. Keine Cloud, keine kostenpflichtigen Dienste.

---

## 2. Funktionen im Überblick

### Avatar & Darstellung
- **Fotorealistische Mateo-Identität** (23, spanische Wurzeln, dunkle kurze Locken, sichtbare Gesichtsbehaarung, sonnengebräunte Haut mit realistischer Struktur, schlanker sportlicher Körper mit dicht sichtbarer natürlicher Arm-, Bein- und Achselbehaarung, weißes Muskelshirt, leicht transparente enge kurze Sommershorts mit dezenter natürlicher Kontur) – einheitlich in **allen** Ansichten. Posen: Gesicht, Oberkörper (Arm hinter dem Kopf, Achsel- und Brusthaar), Sitzend (Hand an der Hüfte, offene Beinhaltung), Stehend (Hand in der Tasche), **Lässig** (Beine gekreuzt) und **Seitlich** (Dreiviertel-Pose, Hand am Bund). Die Bilder wurden lokal und kostenlos mit FLUX.2 klein 4B (mflux/MLX) erzeugt, mit Apple Vision freigestellt und über separat generierte Umgebungsebenen mit Schattenwirkung komponiert.
- **Vollbild-Atlanten je Perspektive** (`face` 1024×1024, `upper`/`seated`/`standing`/`leaning`/`side` 1024×1536): Gesicht = Porträtbasis + neuronale Viseme; Szenen = getrennte Umgebungs- und Charakterebene + Visem-/Blinzel-/Blick-/Brauen-Sprites, in Vollbild-Koordinaten zurückprojiziert. Die gewählte Hauptansicht selbst spricht, hört zu und bewegt sich (Atmung, Schwanken, Nicken, Blinzeln, Blick, dezentes Heben der Augenbrauen) – **kein PiP-Sprechfenster**. In Ganzkörper-Ansichten bleibt die Figur in Hoch- und Querformat oberhalb von Untertiteln und Steuerleiste vollständig sichtbar; Füße werden weder angeschnitten noch durch den Verlauf abgedunkelt.
- **Viseme & Animation**: A, E, I, O, U, M, F, L, S, SCH, W, K, N, D + Blinzeln + Blick links/rechts + Brauenimpuls, neuronal gerendert (Ampixa TalkingHead offline, CoreML). **Mundanimation (V5.2 Nacht/V5.3)**: `M` nutzt ein in allen Perspektiven aus den Innenlippen-Landmarks synthetisiertes, echt geschlossenes Lippen-Sprite (keine sichtbaren Zähne); `F` und `W` bleiben geöffnete Sprites. Offen→offen blendet kurz (22 ms) über die deckende vorherige Mundform (max. 2 Ebenen), offen↔geschlossen wechselt diskret als opakes Einzelsprite ohne Doppelkonturen; kurze Wortlücken halten die Form, Pausen/Leerlauf schließen über `M` (kein amplitudengesteuertes Alpha-0-Wegblenden auf die zahnzeigende Basisläche), an Streaming-Chunk-Grenzen wird die letzte Mundform fortgeführt; Lead 18 ms. Blinzeln/Gaze/Brauen wurden in der Nachtprüfung mit echten Renderings bestätigt. Blickwechsel erfolgen nur bei vollständig geschlossenem Blink-Frame mit deckendem Blicksprite (keine Doppelpupillen); alle 11 Blink-Sprites der V5-Looks wurden in V5.1 mit natürlichen hauttonpassenden Lidern neu erzeugt (der neue Look `relaxed` erhielt denselben nativen Blink beim V5.2-Build). Wortzeiten werden über die erkannten Sprechpausen im Audio verankert (ca. 80 ms Genauigkeit). Kopfbewegung über leicht überdämpfte Federn (langsame Drift, Atmung, betonungsgetriebene Nicker statt Silben-Oszillation), Blick als Kamera-Fixation mit seltenen 40/55-ms-Sakkaden und Denk-Blick, variable Blinzelintervalle (1,6–8,5 s, 150–220 ms, Doppel-/Langblinzeln), betonungsgeführte Brauen und Gesprächsphasen (`idle`/`listening`/`thinking`/`speaking`). Client und Server-Video nutzen dasselbe Modell und dieselbe Timeline.
- **Darstellungsmodi**: Gesicht, Oberkörper, Sitzend, Stehend, Lässig, Seitlich; der Auto-Modus wechselt zwischen den identitätsgleichen Perspektiven (`avatar.auto_scene_views`). Die Stehend-Pose wurde in V5 mit deutlich dichterem, natürlichem Beinbehaarung neu gebaut.
- **Virtueller Kleiderschrank (Garderobe)**: Sieben frei wählbare Looks als eigene animierte Vollbild-Atlanten – **Standard** (weißes Muskelshirt & Sommershorts, identisch mit „Ganzkörper stehend“), **Oberkörperfrei** (ohne Shirt, Sommershorts), **Boxershorts** (schwarze kurze Hose, V5.2-Bild von ChatXPR), **Badehose** (helle/weiße Badehose, V5.2-Bild von ChatXPR), **Schlafbekleidung** (lockeres Leinen-Nachthemd & graue Pyjamahose), **Aktstudie** (ästhetische Aktdarstellung, Intimbereich vollständig mit Leinentuch verdeckt) und **Entspannt** (V5.2: sitzend auf dem Holzstuhl, nackter Oberkörper, beide Arme hinter dem Kopf verschränkt, beide Achseln mit natürlichem Achselhaar sichtbar, cremeweiße Shorts; eigenes animiertes Vollbild-Atlas `relaxed`). Alle Looks teilen das freigegebene Gesicht, dunkle Locken, sonnengebräunten Hautton, natürliche Körperbehaarung und die volle Animation/Lippensynchronisation. Wählbar in den Einstellungen (Garderobe-Raster) und per Sprachbefehl („Zieh die Badehose an“, „Zeig mir die entspannte Sitzpose“, „Zeig mir die Aktstudie“, „Wechsle zum Standard-Look“ …). **Freizügige Looks (Oberkörperfrei, Entspannt, Boxershorts, Badehose, Aktstudie) werden nur im ausdrücklich aktivierten Privatmodus angezeigt und ausgeführt**; ohne Privatmodus werden sie in UI und Sprachsteuerung abgelehnt, aus dem Speicher wiederhergestellte private Looks werden verworfen und beim Ausschalten des Privatmodus wird automatisch auf den Standard-Look zurückgewechselt. Bestehende `data/config.json`-Dateien werden beim Laden um fehlende neue Standard-Looks/Avatar-URLs ergänzt (`_merge_wardrobe_and_avatar_defaults`), ohne Anpassungen zu überschreiben. „Entspannt“ wird seit V5.2 in Portrait und Querformat deutlich größer und bildschirmfüllender dargestellt (reines CSS-Layout, Basisbild/Atlas unverändert).
- **Virtuelle Umgebung**: CSS-Atmosphären für Wohnzimmer, Sofa-Ecke, Balkon, Küche; Tages-/Abendstimmung; OLED-freundliche dunkle Flächen.
- **Verbindung & Geräteanmeldung (V5.2/V5.3)**: Nicht-blockierender System-Snapshot für `/api/health`/Pairing (keine Tailscale-Subprozesse auf dem Event-Loop), paralleler Modell-Preload (ASR/TTS/LLM) beim Start, Service Worker `mateo-v21` mit cache-first App-Shell und versionierten Assets (`?v=21`), schlanker Erststart ohne 12-Fache-Basisbild-Probing, **HttpOnly/Secure/SameSite=Lax-Geräte-Cookie** (365 Tage, gleitend erneuert) mit stillem Session-Restore ohne erneute Token-Eingabe, Cookie-Fallback für WebSocket/REST, schneller WS-Backoff (250–2000 ms) und 6-s-Verbindungs-Timeout. Messungen: `docs/connection_before_after_v52.json`, `docs/TESTBERICHT.md` Abschnitt 15.
- **Flüssige Wiedergabe & „Entspannt“-Layout (V5.2)**: Client-Jitter-Puffer (1,5 s Startvorlauf, 0,8 s Rebuffer) plant Audio und Rig-Timeline gemeinsam in AudioContext-Zeit und blendet nur nach echten Lücken kurz ein; Auto-Wiedergabe nutzt auf allen Geräten inklusive iOS das lokale Canvas-Rig (Server-Video bleibt explizit), Hintergrund-Prefetch pausiert während aktiver Turns. Qwen-Streaming bündelt Folgesätze zu wenigen langen Strömen und trennt Sprachwechsel vor der Synthese; der klassische Piper-Pfad schneidet ganze Sätze statt mitten im Satz. Der Look „Entspannt“ (`relaxed`) nutzt ein per CSS deutlich vergrößertes, bildschirmfüllenderes Portrait-/Landscape-Layout mit weichem Bildrand, ohne neues Bild und ohne Beschnitt von Kopf, Armen oder Füßen; Untertitel bleiben freigestellt. Messungen/Belege: `docs/playback_layout_v52.json`, `docs/TESTBERICHT.md` Abschnitt 16.
- **Windows-/Celeron-Optimierung (V5.2–V5.4, v21)**: Kompakter, byte-stabiler Persona-Prompt (1.671 Zeichen) mit minimalem dynamischem Header (nur bei Nicht-Default-Emotionen `Ton: …`, Spanisch-Direktive, adaptive Deutsch-Direktive nach spanischer History), native Ollama-Optionen (`num_ctx=2048`, `num_thread=4`, `num_batch=512`, `temp=0.35`, `max_tokens=120`) und `keep_alive=-1` (Request lässt das Feld weg, `OLLAMA_KEEP_ALIVE=-1` im OllamaMateo-Dienst; Modell bleibt nach Reload „Forever“ geladen), Prompt-Cache-Warmup und History-Reset bei 1400 Zeichen; Antworten werden nach zwei Sätzen (drei nur auf Wunsch) bzw. 210 Zeichen an einer Chunk-Grenze beendet und gegen Wiederholungsschleifen gesichert. ASR nutzt festen Sprach-Hinweis (`de`/`es`) statt `auto`, `without_timestamps=True, temperature=0.0`, sowie einen Degenerationsschutz mit einmaligem Auto-Retry und 1200-Zeichen-Cap; Piper nutzt 2 Threads und Prozesspriorität HIGH. **V5.4 Sprachpipeline:** Piper-Randstille wird auf 20/30 ms getrimmt, ausgewogene 32–42-Zeichen-Chunks, ruhigeres `tts_tempo=1.75` (gleiche Stimme; auf schnellerer Hardware Richtung 1.0), Client-Pre-Roll 0,65 s statt 1,0 s; im 30-Runden-Benchmark **0 geplante Audio-/Rig-Lücken, 0 ms Audio-Rig-Drift**, tote Luft 13,24 s → 2,91 s gewollte Schutzmarge, EOS→hörbarer Ton Median 10,06 s (Baseline ~10,82 s; Hardwaregrenze Celeron bleibt, ~3–5× Rechenleistung für 1–2 s nötig). Messungen/Belege: `docs/voice_pipeline_v54.json`, `docs/TESTBERICHT.md` Abschnitt 19; frühere Nachtwerte `docs/night_perf_v52.json` (Abschnitt 17).
- **Freihändige Gesprächsführung & Laufzeitdiagnostik (V5.3/V5.4, v21)**: Wake-Erkennung löst nur auf finalen ASR-Segmenten aus und extrahiert eine direkt mitgesprochene Frage („Mateo, wie geht es dir?“) als `command_text`; der Client spielt die Begrüßung mit 0,10 s Startverzögerung und sendet die Restfrage automatisch nach der Begrüßung (Watchdog gegen ausbleibende Begrüßung). VAD nutzt kombinierte Processor-/Analyser-RMS mit 25-%-Perzentil-NoiseFloor (0,010–0,062) und EOS-Stille 340/460 ms; `AudioContext`/Mikrofon-Recovery, Track-`mute`/`ended`-Behandlung, ehrliche Statusanzeige („Mikrofon nicht bereit/stumm“, „Ton pausiert“), iOS `audioSession` und sichtbare Timeout-Meldungen verhindern stille Rückfälle. Diagnose-Ringpuffer (`window.__mateoDiag`) wird als `client_diag` an den Server gemeldet und in `/api/admin/overview` (`last_diag`) sowie Logs sichtbar; LLM-Read-Timeout 45 s nach Warmstart und ASR-Timeout 20 s mit HTTP 504/503 verhindern Endlos-Warten. Browser-Nachweis (kein iPhone-Ersatz): `docs/handsfree_fix_v53.json`, `docs/TESTBERICHT.md` Abschnitt 18; Windows-Abnahme 43/43: `docs/evidence_windows_acceptance/`.
- **Stimme**: **Qwen3-TTS 1.7B Voice-Clone (MLX, 4-Bit, lokal)** für Deutsch und europäisches Spanisch mit konsistenter junger männlicher Stimme (warm, mittlere bis tiefe Lage, natürliche Prosodie) und Code-Switching pro Satz/Abschnitt; Referenzstimmen wurden offline per VoiceDesign erzeugt (keine reale Person geklont). Fallback auf macOS AVSpeech/Piper (z. B. Windows). Emotionale Prosodie (Tempo/Tonhöhe). Unterbrechbar (Barge-in).
- **Antwortgeschwindigkeit (V5.1)**: **Streaming-TTS für alle geeigneten Äußerungen und direkten Tool-/Bildantworten** (Qwen3-TTS `stream=True`, 0,20-s-Audiochunks; der Server schneidet an natürlichen Energiepausen Teile ab 0,36 s heraus und liefert sie sofort als eigene `speak_chunk`-Parts mit Inline-PCM und proportionaler Visem-Timeline; mehrsprachige Chunks laufen klassisch weiter; Worker hält ohne `out` kein Duplikat-WAV im Speicher). **Audio-Knackschutz:** statischer Soft-Limiter (transparent < 0,89, kein PCM16-Wraparound) in Worker/TTS/Piper, Fades nur an echtem Phrasenanfang/-ende, Schnitte auf Nulldurchgang im leisesten Frame, 5-ms-Client-Einblendung nur bei Pufferlücken. Messwerte in `docs/TESTBERICHT.md` Abschnitt 11, `docs/latency_v5_audiofix_mac.json`, `docs/audio_clicks_qwen.json` / `audio_clicks_browser_v5.json`. Dazu adaptive VAD-Stille (480/640 ms) mit 0,90-s-Pre-Roll nur im echten Leerlauf (kein TTS-Echo im Folgenutzer-Audio), vorab synthetisierte Wake-Begrüßungen (~15 ms), statischer LLM-Systemprompt + Kontext-Header im letzten User-Text (Prompt-Cache, append-only Verlauf), Keep-Warm-Ping nach Antworten, automatischer Client-Rig-Modus ohne MP4-Render-Wartezeit, Qwen-Worker bleibt bei Barge-in warm. Messwerte in `docs/TESTBERICHT.md` Abschnitten 10–11 und `docs/latency_v5_audiofix_mac.json` / `docs/audio_clicks_*.json`.

### Interaktion
- **Wake Word lokal**: „Mateo“, „Hey Mateo“, „Hola Mateo“ + frei konfigurierbare Wörter (Admin → Wake Word). Auf dem Mac-Pfad läuft eine zweistufige lokale Erkennung: energiebasierte VAD segmentiert 16-kHz-PCM vom Client (nur im Passivmodus, 300 ms Pre-Roll, 300 ms Stille-Ende, Mid-Speech-Kandidaten ab 1 s), der persistente `whisper-small-mlx`-Worker verifiziert den Kandidaten; ein phonetischer Matcher akzeptiert gängige Schreibweisen (Matteo/Matthew/Matiu/Matio …), schließt Verwechslungen wie „Mathe/Meteo/Marco“ aus und unterstützt freie Custom-Wörter. Optionales MFCC-Stimmprofil bleibt. Arbeitsmodus deaktiviert die Erkennung vollständig.
- **Aktive Gespräche / Follow-up**: Nach Wake oder manuellem Start bleibt Mateo im aktiven Zuhörmodus (Standard 25 s). Jede Aktivität (Aufnahme, Transkription, Denken, Sprechen, Wiedergabeende) setzt das Gesprächsfenster neu; während laufender Turns läuft es nicht ab. VAD erkennt Gesprächsende adaptiv (480/640 ms) und schneidet dank Pre-Roll den Wortanfang nicht ab; Pre-Roll wird während Mateos Wiedergabe nicht gefüllt, damit kein TTS-Echo in Folgefragen landet. Fehler/Timeouts schließen Turns sauber ab, sodass sofort wieder zugehört wird. Barge-in per Sprache oder Stopp-Taste.
- **Mikrofon & Kamera**: transparente Berechtigungsdialoge, beides einzeln abschaltbar, Kamera-PiP nur nach Freigabe, Snapshot-Versand nur auf ausdrücklichen Knopfdruck; Vision ist standardmäßig deaktiviert (Modell `qwen3-vl-4b-instruct-mlx` wäre lokal vorhanden).
- **Textchat & Untertitel**: synchronisierter Verlauf, Live-Untertitel, Profilwahl Marco/Niels, Privatmodus (nichts wird gespeichert).
- **Benachrichtigungen**: Timer/Erinnerungen als In-App-Banner + Web Notification (nur mit erteilter Erlaubnis) und gesprochene Ansage.

### Persönlichkeit, Emotionen & Gedächtnis
- **9 Zustände**: Sweet, Sassy, Playful, Calm, Intellectual, Curious, Sleepy, Excited, Concerned – kontextuell gewählt mit Kontinuitätsbonus (keine willkürlichen Wechsel), wirksam auf Wortwahl (Systemprompt), Stimme (Tempo/Tonhöhe) und Avatar-Bewegung (Neigen, Nicken, Blinzeln, Blick, Energie).
- **Langzeitgedächtnis** in SQLite (WAL), **strikt getrennt pro Profil Marco/Niels**; explizite Regeln („Merke dir …“, Name, Wohnort, Beruf, Vorlieben, Allergien, Haustiere, Projekte …) plus optionale LLM-Extraktion; im Admin bearbeitbar, löschbar, exportier-/importierbar; Injektion relevanter Fakten in den Prompt; überlebt Neustarts (getestet).
- **Privatmodus**: keine Speicherung von Nachrichten/Erinnerungen, keine Memory-Injektion, keine Spanisch-Fortschreibung.

### Spanischlehrer (europäisches Spanisch)
- 44 kuratierte Wendungen (Begrüßung, Alltag, Kochen, Einkaufen, Reisen, Gefühle) für A1–B1; personalisierbares Vokabelheft pro Profil; adaptive Wiederholungsintervalle (1 → 3 → 7 → 16 → 35 → 75 Tage; Fehler → 10 Minuten); Lernstatistik; Häufigkeit (aus/rare/balanced/intensiv), Niveau und Akzent-Toggle im Admin; Ausspracheübung per Mikrofon (Whisper erkennt Deutsch/Spanisch automatisch); Rollenspiel-/Alltagsaufträge über den Systemprompt.
- **Ehrliche Einschränkung:** Der spanische Einschlag im Deutschen entsteht über die Stimmsynthese-Referenz der deutschen Stimme; spanische Sätze werden muttersprachlich mit derselben Stimme gesprochen.

### Alltagsassistent (`app/tools.py`, erweiterbar über `@tool`)
- Timer, Erinnerungen, Aufgaben, Einkaufslisten (mit Dedupe), lokaler Kalender/Termine, Datum/Uhrzeit.
- Wetter über Open-Meteo (kostenlos, kein Schlüssel) – nur echte Daten, sonst ehrliche Fehlermeldung.
- Internetrecherche über Google-News-RSS, Wikipedia (de) und DuckDuckGo Instant Answer mit Quellenanzeige; keine erfundenen Ergebnisse.
- Esslingen-Live: konfigurierbare JSON-URL im Admin (ohne URL ehrliche Meldung; bestehende Abfahrtsanzeige wird nicht verändert).
- Home Assistant: standardmäßig **nur lesend**; Steuerung erst nach Admin-Freigabe (`allow_control`) und nur für passende Entitäten; jede Aktion wird protokolliert.
- Szenen-/Darstellungs-/Outfit-Befehle per Sprache (sendet `set_client` an die PWA).
- **Grenzen:** Kochunterstützung, Quiz/Sprachspiele und Empfehlungen laufen über den LLM-Prompt (nicht als harte Tools); die Garderobe enthält seit V5.2 sieben echte, animierte Looks (Standard, Oberkörperfrei, Boxershorts, Badehose, Schlafbekleidung, Aktstudie, Entspannt; freizügige Looks nur im Privatmodus), siehe Abschnitte 10–12 des Testberichts. Echte Hintergrund-Web-Push (VAPID) ist nicht implementiert; Benachrichtigungen kommen bei verbundener App an.

### Geräte & Betrieb
- **Mac**: LaunchAgent mit `KeepAlive`/`RunAtLoad`, Watchdog-Loop im Server, Admin-App (WKWebView, Zertifikats-Pinning), Desktop-Verknüpfung; `tools/reset_state.sh` für sauberen Neustart.
- **Windows (Spooky-PC)**: `deploy/windows/` enthält Installer (PowerShell, UAC), WinSW-Dienst, Watchdog- und Backup-Task (täglich, 14 Tage, optional Seagate), Restore-Skript, Uninstaller, Firewall-Regel nur privat/Domain, Konfiguration für Ollama + faster-whisper + Piper + Vosk, Hardware-Protokollierung. Staging kopiert inzwischen die kompletten Laufzeit-Atlanten `assets/rig/` (alle Perspektiven/Looks) sowie Web-/App-Code mit Audio-, Augen-, Mund- und Latenz-Korrekturen. Paket liegt unter `\\<SPOOKY-LAN-IP>\Seagate\VISIBLE_AI\SpookyPC`; Installation auf Spooky weiterhin offen.
- **MATEO SERVER (Windows 11, seit 15.12.2026)**: eigenständiger 24/7-Server `WIN-V6VFS34G5F3` (Tailscale `100.69.82.56`), Dienste `VisibleAI` und `OllamaMateo` (WinSW, Automatic, LocalSystem), Watchdog-/Backup-Tasks, SSH nur vom Entwicklungs-Mac, Tailscale unattended, Standby deaktiviert, Monitor-Aus nach 10 min erlaubt, vertrauenswürdiges HTTPS über Tailscale Serve. Backends: Ollama `qwen2.5:1.5b-instruct-q8_0`, faster-whisper `tiny`, Piper `de_DE-thorsten-medium` + `es_ES-davefx-medium`. Vollständige Doku, Messwerte und Grenzen: [docs/WINDOWS_SERVER.md](docs/WINDOWS_SERVER.md).
- **Plattformportierung**: TLS-Erzeugung jetzt reines Python (`cryptography`), ASR wählt MLX (macOS arm64) oder faster-whisper (Windows/Linux), Video erkennt VideoToolbox/NVENC/QSV/AMF und fällt auf libx264 zurück, TTS nutzt AVSpeech (macOS) oder Piper (überall).
- **Grenzen:** Der Windows-Laufzeitbetrieb (Dienst, Watchdog, Hardware-Encoder, Ollama, faster-whisper auf dem Spooky-PC) ist **nicht praktisch getestet**, da kein Admin-/Remote-Zugang zum Spooky-PC besteht. Einmalige Installation durch Admin auf dem Spooky-PC (z. B. per Chrome Remote Desktop) nötig.

---

## 3. Architektur

```
iPhone/iPad/Android (PWA, Safari-kompatibel ES2017, Canvas-Rig + WebAudio)
        │  HTTPS/WSS (TLS 1.2/1.3, CA, Token, signierte Medien)
        ▼
FastAPI-Server (app/main.py) ── Session-Orchestrator (app/orchestrator.py)
   ├─ LLM: LM Studio (OpenAI-kompatibel) / Ollama / optional extern (nur mit Freigabe)
   ├─ TTS: Qwen3-TTS 1.7B Voice-Clone (MLX, DE+ES) → WAV → Visem-Timeline (app/rig.py), optionaler Streaming-Modus für die erste Äußerung; Fallback AVSpeech/Piper
   ├─ ASR: MLX Whisper (macOS) / faster-whisper (Windows) – persistente Worker
   ├─ Wake: VAD (16 kHz) + Whisper-small-Verifikation (lokal), optionales MFCC-Stimmprofil
   ├─ Spanisch: app/spanish.py (SRS) · Emotionen: app/emotions.py · Tools: app/tools.py
   ├─ Gedächtnis: SQLite (app/db.py), Profile marco/niels via ContextVar
   ├─ Server-Video: app/video.py (Vollbild-Atlas der Perspektive, Ebenen-Compositing → ffmpeg Hardware-H.264)
   └─ Admin-API + /admin (Vanilla JS, 11 Sektionen) + / (PWA)
```

Verzeichnisse: `app/` Server, `web/` PWA + Admin (Kopien für `/static/` in `web/static/`), `assets/` Avatar/Rig/Voices, `tools/` Build-/Wartungsskripte + TTS-Helfer, `deploy/windows/`, `tests/`, `docs/`, `macapp/`.

### Modelle & Ressourcen (Mac M3, 16 GB)
- LLM: LM Studio `nvidia-nemotron-3.5-bolt-e4b-mlx` (ca. 4,2 GB, schnell, gute Deutsche Qualität; Alternativen: Gemma 4 12B, Ministral 14B, Qwen3.5 4B via Ollama).
- ASR: MLX `whisper-small-mlx` (lokal gecacht), warm ≈ 0,45 s; unter GPU-Konkurrenz auf 16 GB bis ≈ 1,5–2,5 s.
- Wake: VAD + `whisper-small-mlx`-Verifikation (lokal); im Test 11/11 positive, 0/8 falsch-positive Äußerungen; Latenz ≈ 0,3–1,3 s nach Äußerungsende (lastabhängig).
- Rig: 6 Posen-Atlanten (`face`, `upper`, `seated`, `standing`, `leaning`, `side`) + 6 Garderoben-Atlanten (`shirtless`, `relaxed`, `boxers`, `swim`, `sleep`, `artistic`), je 18 WebP-Sprites, 60 fps beim Sprechen / 22–30 fps idle, pausiert im Hintergrund.
- Server-Video: 1024×1024, 25 fps, H.264 Main/AAC, ~0,4–1,2 s Render+Encode pro kurzem Chunk auf M3 (VideoToolbox).

---

## 4. Betrieb & Wartung

- **Logs**: `data/logs/visible.log`, `data/logs/server.out`, `data/logs/tts-*.log`, `data/logs/asr.log`.
- **Pairing neu**: Admin-App → Übersicht → „Neuer Code“; oder `POST /api/admin/pairing/new`.
- **Gedächtnis**: Admin → Gedächtnis (profilgetrennt, Export/Import/Löschen).
- **Zurücksetzen**: `tools/reset_state.sh` (löscht Gespräche, Erinnerungen, Geräte, Lernfortschritt, Medien; behält Zertifikate/Admin-Token/Konfiguration).
- **Admin-App neu bauen**: `tools/build_mac_app.sh`; **Autostart neu installieren**: `tools/install_mac.sh`.
- **Backup (Mac)**: `data/` sichern (v. a. `visible.db`, `config.json`, `secrets.json`, `certs/`).
- **Windows**: siehe `docs/WINDOWS_SPOOKY.md` und `deploy/windows/README.txt`.

## 5. Dokumentation
- `docs/TESTBERICHT.md` – durchgeführte Tests, Messwerte, visuelle Prüfung, offene Punkte
- `docs/acceptance-results.json` – maschinenlesbares Ergebnis der 43 Akzeptanzprüfungen
- `docs/screenshots/` – tatsächliche Screenshots (iPhone-13-WebKit-Emulation, Edge-Admin, Hoch-/Querformat)
- `docs/WINDOWS_SPOOKY.md` – Windows-Deployment, Hardware, Dienste, Watchdog, Backup/Restore
- `docs/ARCHITEKTUR.md` – Komponenten- und Protokolldetails
- `THIRD_PARTY_NOTICES.md` – Lizenzen und Quellen
