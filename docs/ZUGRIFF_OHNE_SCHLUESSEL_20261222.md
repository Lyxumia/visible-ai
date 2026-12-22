# Zugriff ohne Schlüssel für den Eigentümer – Abschlussbericht (22.12.2026)

Branch: `opencode/dev` · Datum: 22.12.2026 · Umgebung: MacBook (Admin/Client) und Windows-Server „Spooky“ (Produktion). Adressen sind aus Datenschutzgründen mit Platzhaltern notiert; tatsächlich getestet wurden die jeweils eigene Tailscale-/LAN-/Loopback-Adresse.

## Verbindliche Regel

Die Zugriffsregel „Die Einführung verpflichtender Admin-Schlüssel, zusätzlicher manueller Schlüsselabfragen, Token-Eingaben, Passwort-/Anmeldemasken oder eigenmächtiger Zugangssperren für den Eigentümer ist untersagt“ ist in `AGENTS.md` dieses Repositories sowie in den AGENTS.md-Dateien der geprüften Anwendungen und Arbeitsstände hinterlegt. Innerhalb von Loopback, LAN und Tailscale ist der Eigentümer direkt berechtigt; öffentliche Internetclients werden von eigenen Anwendungen abgewiesen. Drittanbieter-Zugangsdaten werden nur im Hintergrund verwaltet.

## 1. VISIBLE AI / Mateo

- **Ursache:** Admin-API, `/admin`, WebSocket und Geräte-Pairing verlangten einen Admin- bzw. Geräte-Token; die Admin-UI enthielt Login-/Pairing-Masken und zusätzliche API-Key-/Token-Felder; die Mac-App speicherte und erfragte einen Admin-Schlüssel im Schlüsselbund.
- **Entfernte Beschränkungen:** Admin-Token-/Device-Token-Zwang, Pairing-Overlay, Login-Maske, Token-Eingabefelder und manuelle API-Key-/Home-Assistant-Token-Felder in der Oberfläche; Keychain- und Token-Prompts der Mac-App.
- **Korrekturen:**
  - `app/security.py` / `app/main.py`: Eigentümerfreigabe anhand privater Client-IP (Loopback, RFC1918, Link-Local, Tailscale `100.64.0.0/10`, IPv6 ULA/Link-Local, lokale Testclients); öffentliche Clients erhalten HTTP 403, WebSocket-Clients 4403. `/api/health` meldet `pairing_required=false` und `local_network_only=true`; `/api/auth/session` liefert für private Clients die direkte Session `local-owner`; bestehende Geräte-Cookies/-Token bleiben kompatibel.
  - `web/admin.html`, `web/admin.js`, `web/index.html`, `web/app.js` (jeweils inkl. `web/static/`-Kopien): Login-/Pairing-/Schlüsselmasken entfernt bzw. neutralisiert; Admin-Oberfläche startet direkt.
  - `macapp/VisibleAIApp.swift`, `tools/build_mac_app.sh`: Mac-App lädt `/admin` direkt ohne Keychain-Token/Prompt; neu gebaut und nach `/Applications/Visible AI.app` installiert, laufende alte Instanz neu gestartet.
  - Cache-/Build-Kennung auf `mateo-v76` (App-Query `app.js?v=79`, Service-Worker `VERSION`) erhöht; Tests angepasst; neuer Test `tests/test_owner_access.py` für private Freigabe, öffentliche Ablehnung, WebSocket ohne Token und fehlende Masken.
- **Erreichbare Adressen:** `https://<WINDOWS-TAILNET-HOST>:8443/` (PWA), `.../admin` (Admin), `https://<WINDOWS-LAN-IP>:8443/` (LAN), Loopback auf dem Server.
- **Tatsächliche Testresultate:**
  - Deployment auf Spooky: 12 Dateien per SHA-256-Manifest geprüft, Backup unter `C:\Temp\backup-owner-access-20261222`, Dienst `VisibleAI` gestoppt/kopiert/gestartet → **Running**.
  - Live über Tailscale und LAN ohne Token/Header: `/api/health`, `/`, `/admin`, `/api/auth/session`, `/api/client/config` jeweils **200**; `/api/admin/overview?profile=marco`, `/api/admin/config`, `/api/admin/conversations`, `/api/admin/events`, `/api/admin/memories`, `/api/admin/spanish`, `/api/admin/groq/status`, `/api/admin/emotions`, `/api/admin/llm/models` jeweils **200**; nur echte POST-Endpunkte antworten erwartungsgemäß mit 405 auf GET.
  - Ausgelieferte Oberfläche: `web_build=mateo-v76`; keine `type="password"`, `login-token`, `login-screen`, `smart-api-key`- oder `ha-token`-Felder; keine Pairing-Overlay-Aufrufe in `app.js`.
  - Öffentliche Ablehnung: Unit-/TestClient-Nachweis mit öffentlicher Client-IP `203.0.113.9`: `/`, `/admin`, `/api/health`, `/api/auth/session`, `/api/admin/overview` und `/api/client/config` jeweils **403**; WebSocket-Gate im Code mit 4403. Da der Dienst nur im Tailnet/LAN erreichbar ist, gibt es keine öffentliche Live-URL zum Gegentest.
  - `test_owner_access` und `test_groq_cloud`: **17/17 OK** mit isoliertem `VISIBLE_DATA`. Gesamte Python-Suite: **447 Tests, 442 OK, 5 vorbestehende Fehlschläge** (`test_avatar_catalog`: Archivdeckung 603 vs. 643 Clips; 4× `test_voice_pipeline_tuning`: Prompt-Header) – nicht durch die Zugriffsänderungen verursacht.
  - Mac-App-Prozess `VisibleAIAdmin` nach Neustart aktiv; Binary enthält keine alten Token-Prompt-Symbole.
- **Grenzen:** Keine physische iPhone-13-Abnahme (Tailscale-URL und WebKit-Emulation ersetzen kein echtes Gerät); kein Neustart des gesamten Windows-Betriebssystems, nur Dienstneustart; kein visueller Screenshot-Nachweis der Mac-App in diesem Lauf.

## 2. VISIBLE FINANCE AI

- **Ursache/Prüfung:** Keine anwendungseigene Passwort-, Token- oder API-Key-Abfrage in Oberfläche/API gefunden.
- **Entfernte Beschränkungen:** Keine erforderlich.
- **Korrekturen:** Nur die projektübergreifende Eigentümerregel als `AGENTS.md` ergänzt.
- **Erreichbare Adresse:** `https://<WINDOWS-TAILNET-HOST>:8444/` (Dienst läuft auf Spooky, Tailscale Serve).
- **Tatsächliches Testresultat:** `/api/health` **200** (`ok=true`, `engine_running=true`, `db=ok`), `/` **200** – ohne Anmeldung/Schlüssel. Kein Eingriff in die laufende Finanz-Konfiguration.
- **Grenzen:** Keine vollständige Bedienprüfung aller Finanzfunktionen in diesem Lauf.

## 3. Marco Music Studio

- **Ursache/Prüfung:** Lokaler Webdienst ohne Anwendungsschlüssel/-logik; der Zugriff war bereits direkt.
- **Entfernte Beschränkungen:** Keine erforderlich.
- **Korrekturen:** Eigentümerregel in `AGENTS.md` ergänzt.
- **Erreichbare Adresse:** `http://127.0.0.1:8765/` (Mac, LaunchAgent `com.marco.musicstudio.web`).
- **Tatsächliches Testresultat:** `/` **200**, `/api/state` **200** (Studio- und Projektzustand ausgeliefert) – ohne Token/Anmeldung.
- **Grenzen:** Keine Aufnahme-/Wiedergabefunktion im Detail geprüft.

## 4. CineRestore AI

- **Ursache/Prüfung:** Native macOS-App; in der Quellprüfung keine App-Login-/Token-/API-Key-Maske gefunden.
- **Entfernte Beschränkungen:** Keine erforderlich.
- **Korrekturen:** Eigentümerregel als `AGENTS.md` angelegt.
- **Erreichbare Adresse:** `/Applications/CineRestore AI.app` (lokale App, kein Web-Login).
- **Tatsächliches Testresultat:** App installiert vorgefunden; keine Schlüsselabfrage im Quellcode. Kein vollständiger Funktionslauf/keine Medienverarbeitung in diesem Lauf geprüft.
- **Grenzen:** Keine echte Video-Restaurierungsabnahme.

## 5. TRANSCOM AI

- **Ursache:** Die Einstellungen enthielten ein manuelles Feld „Token (falls vom Begleiter verlangt)“ für den Spooky2-Begleiter; der lokale Status-Bridge-Dienst verlangte `X-Transcom-Token` bzw. `--token`/`TRANSCOM_SPOOKY2_TOKEN` für `/api/devices` und `/api/status`.
- **Entfernte Beschränkungen:** Token-Feld in `SettingsView.swift`, Token-Speicherung in `AppSettings.swift`, `X-Transcom-Token`-Header in `Spooky2Client.swift`, Token-Parameter im Status-Bridge (`spooky2_status_bridge.py`). Benutzer-/App-seitige Anmeldung ist nicht mehr erforderlich.
- **Korrekturen:** Client-/Bridge-Aufrufe ohne Token umgestellt; Hinweise/Doku im Bridge-Skript angepasst; `AGENTS.md` mit Eigentümerregel angelegt; App mit `./build.sh`/`./install.sh` neu gebaut und nach `/Applications/TRANSCOM AI.app` installiert.
- **Erreichbare Adresse:** `/Applications/TRANSCOM AI.app`; Spooky2-Bridge standardmäßig `http://127.0.0.1:8791/api/...` (privates Netz).
- **Tatsächliches Testresultat:** Simulierte Bridge auf Port 8792 ohne Token: `/api/health` **200**, `/api/devices` **200** mit Geräte-/Prozessliste; Build und Installation erfolgreich, Signaturprüfung und Helfer `transcom-analyzer 2.0.0` OK.
- **Grenzen:** Kein Test gegen echte Spooky2-Hardware und kein vollständiger UI-Lauf der neu installierten App.

## 6. Infopathy / Home Assistant

- **Ursache:** Die Lovelace-Karte `infopathy-account-card.js` zeigte eine E-Mail-/Passwort-Anmeldemaske und meldete sich direkt aus dem Browser bei der externen Infopathy-API an; das Add-on akzeptierte außerdem `login`-/`import`-Kommandos mit Zugangsdaten/Tokens über MQTT.
- **Entfernte Beschränkungen:** E-Mail-/Passwort-Felder, Anmelde-Button, browser-/kartenseitige Infopathy-API-Anmeldung und Token-/Passwort-Transport in der Karte; MQTT-Annahme von Zugangsdaten in `login`/`import` wird abgelehnt.
- **Korrekturen:** Karte zeigt nur noch Status, Statistik und Synchronisationsauslöser. `InfopathySession.background_login()` meldet sich serverseitig mit `INFOPATHY_EMAIL`/`INFOPATHY_PASSWORD` oder `/data/infopathy_credentials.json` (`0600`) im Hintergrund an; `MqttService.run_forever()` ruft dies beim Verbindungsaufbau auf. Test `tests/test_account_background.py` (keine Passwort-/E-Mail-Felder, Hintergrund-Login) ergänzt; Doku `docs/V004.1_ACCOUNT.md` aktualisiert; Add-on-Paket `v004.5` neu gebaut. `AGENTS.md` um Eigentümerregel ergänzt.
- **Erreichbare Adressen:** Home Assistant `http://<HA-IP>:8123/`, Dashboard-Route `/dashboard-infopathy/infopathy`; die alten Karten-URLs `/local/infopathy/infopathy-account-card.js` sind erreichbar (HTTP 200).
- **Tatsächliches Testresultat:** `tests.test_account_background` + `tests.test_addon_config`: **12 Tests OK** (1 Skip wegen fehlendem PyYAML); JS-Syntax und Paketierung OK. HA-Shell und alte Karten-URL antworten mit HTTP 200; `/api/` liefert erwartungsgemäß 401 (Home-Assistant-System, kein Eigentümer-Schlüssel).
- **Grenzen/offen (ursprünglicher Lauf):** Beim ersten Lauf war kein Zugang zu Home Assistant OS vorhanden: kein eigener SSH-Schlüssel, kein HA-Token unter `~/.config/infopathy`, und der SMB-Share `config` verweigerte die anonyme Authentifizierung. Die damals ausgelieferte Karte war noch die alte Version. Die Hintergrund-Anmeldung benötigt auf HA hinterlegte Dienst-Zugangsdaten (Umgebungsvariablen oder `/data/infopathy_credentials.json`); es wurden keine Zugangsdaten ausgelesen oder erfunden. Home-Assistant-eigene Anmeldung ist ein Drittsystem und wurde nicht verändert.
- **Nachabnahme 22.12.2026:** Das Live-Deployment auf Home Assistant OS wurde über den vorhandenen HA-Adminzugang und das laufende SSH-Add-on nachgeholt (Details Abschnitt 10).

## 7. Seagate / SMB-Speicher

- **Ursache/Prüfung:** Keine Anwendungsschlüsselabfrage; `/Volumes/Seagate` ist gemountet und lesbar, SeagateKeeper meldet gesunden Status, SMB-Keychain-Dienste für die bestehenden Freigaben vorhanden.
- **Entfernte Beschränkungen:** Keine erforderlich.
- **Korrekturen:** Keine Eingriffe in SMB-/Keychain-Bestand.
- **Erreichbare Adresse:** `/Volumes/Seagate` (Mount), SMB-Freigabe `Seagate`.
- **Tatsächliches Testresultat:** Mount lesbar; `smbutil view -N //<SEAGATE-HOST>` liefert Freigaben inklusive `Seagate`; kein manueller Login-Dialog beim Zugriff auf den Mount in diesem Lauf.
- **Grenzen:** Kein Neustart-Test des Macs und keine erneute Eingabe-/SMB-Authentifizierungsprüfung nach Neustart.

## 8. Weitere geprüfte Anwendungen und Richtlinien

- `GMX-SpamGuard-AI`, `Abfahrtsanzeige`, `Stadtbahn-Lokal`, `hair-fit`, `Visible-AI-review`, `Visible AI-v62`, `Marco Music Studio`: Eigentümerregel in vorhandene bzw. neue `AGENTS.md` eingetragen; keine Zugriffsmaske als Eigentümer-Schlüssel gefunden (bzw. keine laufende Web-App mit App-Login).
- Lokale `AGENTS.md`-Bestände wurden per Suche geprüft und um die Regel ergänzt.

## 9. Ehrliche Gesamtgrenzen

- Keine physische iPhone-13-/Safari-PWA-Abnahme; GPU-/Hardware-Abnahme ausstehend. Der Windows-Server-Neustart wurde in Abschnitt 10 nachgeholt.
- Öffentliche Erreichbarkeit wurde per Server-Logik/TestClient mit öffentlicher Client-IP geprüft; der Produktionsdienst ist nur über Loopback/LAN/Tailscale gebunden und wurde nicht öffentlich exponiert.
- Home-Assistant-/Infopathy-Live-Deployment ist in Abschnitt 10 nachgeholt und verifiziert; die Hintergrund-Zugangsdaten des externen Kontos bleiben dort verwaltet. CineRestore-/TRANSCOM-Live-Funktionsabnahme über den Start/Quell-/Simulationstest hinaus bleibt offen.

## 10. Übernahme und Nachabnahme durch OpenCode (22.12.2026)

- **Übernommener Stand:** `opencode/dev` enthielt den Zugriffs-Commit `809fe44` sowie die laufende Avatar-Korrektur `63d1fd0` (`mateo-v77`); `origin/opencode/dev` stimmte nach dem Push mit `63d1fd0` überein. Keine Rollbacks; die laufende v77-Arbeit wurde abgeschlossen, geprüft und auf Spooky belassen.
- **Dienstneustart:** Der v77-Rollout startete `VisibleAI` um 23:35 Uhr neu; unmittelbar danach waren alle geprüften Oberflächen-/Admin-Endpunkte ohne Token **200**.
- **Vollständiger Windows-Server-Neustart:** Spooky wurde um 23:45 Uhr kontrolliert neu gestartet. Nach dem Hochfahren waren `VisibleAI`, `OllamaMateo` und `Tailscale` **Running/Automatic**, die Aufgabe `VisibleFinanceAI` **Running** und Tailscale Serve für 8443/8444 wieder **tailnet only** aktiv (kein Funnel). `VisibleAI` lief anschließend mit `mateo-v77`.
- **Nachweise ohne Schlüssel/Token nach dem Neustart (Tailscale HTTPS):** `/api/health`, `/admin`, `/api/auth/session`, `/api/client/config`, `/api/admin/overview?profile=marco`, `/api/admin/config`, `/api/admin/emotions?profile=marco`, `/api/admin/spanish?profile=marco`, `/api/admin/groq/status`, `/api/admin/llm/models` jeweils **HTTP 200**; `pairing_required=false`, `local_network_only=true`. LAN-`/api/health` und Loopback-`/api/health` ebenfalls **200**. WebSocket `wss://…/ws`: `role=admin` mit leerem Token → `admin_ready`, `role=device` mit leerem Token → `ready` (`local-owner`). Zustand erhalten: 13 Geräte, `active_profile=marco`, kein aktives Pairing.
- **Browser-Abnahme:** Headless Edge/Chromium (1280×900) und WebKit mobil (390×844) öffneten `/admin` und `/` direkt ohne Schlüsselabfrage: `/admin` lud 11 Navigationspunkte, kein `login-screen`/`login-token`/Passwortfeld, keine sichtbaren Schlüssel-/Token-Prompts, keine Dialoge; `/` lud `mateo-v77` mit verstecktem Pairing-Overlay, ohne `pairForm`/`pairCode`, ohne Passwortfelder, mit 2 Canvas-Elementen und ohne Page-Errors. Physisches iPhone 13 weiterhin nicht angeschlossen/getestet.
- **Weitere Anwendungen nach dem Neustart:** VISIBLE FINANCE AI `/api/health` und `/` über Tailscale **200** (erster Abruf direkt nach Boot verzögert, danach 3/3 **200**); Marco Music Studio LaunchAgent **running**, `/` und `/api/state` **200**; TRANSCOM AI installiert, Binary ohne Token-Strings, Bridge-Simulation `/api/health`, `/api/devices`, `/api/status` **200** ohne Header/Token; CineRestore AI installiert und quellseitig ohne Anmeldefelder; `/Volumes/Seagate` lesbar, `smbutil view -N //<SEAGATE-HOST>` listet `Seagate`; alle 13 gefundenen `AGENTS.md` enthalten die Eigentümerregel. Inaktive Git-Worktrees anderer Branches wurden nicht verändert und sind nicht deployt.
- **Home Assistant/Infopathy nachgeholt:** Über den vorhandenen HA-Adminzugang und das laufende SSH-Add-on wurden Add-on-Code und Karte live aktualisiert (Backup unter `/share/infopathy/backup-owner-access-20261222/`):
  - Add-on-Staging `/share/infopathy/app` (rev `96c51d869e61ceb6`) und `/addons/infopathy_control_center` auf den neuen v004.5-Code gebracht (Hashes `infopathy_cloud.py` `60743d26…`, `mqtt/service.py` `be585a8a…`); Add-on neu gestartet → **started**, MQTT verbunden, 75 Topics/52 Discovery-Entitäten veröffentlicht, Bibliothek mit 4002 abspielbaren Programmen; HA-Sensoren `Konto=angemeldet`, `MQTT=verbunden`, `Abo=Uneingeschränkt`. Die bestehende HA-Sitzung bleibt erhalten; Hintergrund-Login-Code ist aktiv.
  - Karte `/config/www/infopathy/infopathy-account-card.js` und `/share/infopathy/lovelace/infopathy-account-card.js` auf 8011 B (`sha256 b5e3677f3898…`) aktualisiert; Lovelace-Ressource von `?v=0.4.5-44c2ae4f79bf` auf `?v=0.4.5-b5e3677f3898` umgestellt, Dashboard-Konfiguration unverändert gültig. HTTP-Abruf der Live-Karte **200**, keine E-Mail-/Passwortfelder, kein `/api/v1/login`, keine Eingabe-Aufforderung; JS-Syntax OK.
- **Restgrenzen:** Physisches iPhone 13 nicht angeschlossen/getestet (WebKit-390×844-Emulation und Tailscale-Netzabruf ersetzt keine Geräteabnahme); CineRestore-/TRANSCOM-GUI-/Hardware-Funktionsabnahme nicht vollständig; Mac-Neustart nicht geprüft. Home-Assistant-eigene Anmeldung (Drittsystem) blieb unverändert.
