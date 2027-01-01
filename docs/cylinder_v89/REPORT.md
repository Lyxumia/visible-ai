# Cylinder Edition v89 – Funktionskorrektur v88: Rückkehr zu Live unabhängig von der Anzeigeverbindung (Build `mateo-v89`, 01.01.2027)

Branch: `opencode/cylinder-edition` · Basis: v88 (`ce16f6a`) · Ausschließlich Funktionskorrektur der Betriebsmodus-/Verbindungslogik. **Keine Änderungen** an Avatar-Modellen, Körperbehaarung, Animationsbibliothek (146 Clips unverändert), Posen, Menüstruktur oder Gestaltung.

## 1. Reproduzierter Fehler und Ursachen

An der realen Oberfläche reproduziert (Playwright/Edge, echte Checkbox-/Button-Klicks gegen den lokalen Server; Ablauf: manuelle Wiedergabe starten → Anzeige wird getrennt/hintergründig → „Zurück zu Live“):

- **„Zurück zu Live“ war dauerhaft deaktiviert:** In v88 leitete die Steuerung den Betriebsmodus ausschließlich aus dem Live-Heartbeat der Anzeige ab (`currentMode()` lieferte ohne frischen Heartbeat `unknown`) und deaktivierte `manualAutoBtn`, sobald `mode !== 'manual'`. Bei fehlender/veralteter Verbindung (z. B. Hintergrundtab, Heartbeat-Lücke > 5 s, Verbindungsabbruch nach manueller Wiedergabe) war der Button nicht mehr bedienbar – ein dauerhafter Bedien-Trap.
- **Gewünschter Modus war nicht serverseitig gespeichert:** „Zurück zu Live“ wurde nur als WebSocket-Befehl an die aktuell verbundene Sitzung geschickt. War die Anzeige gerade nicht verbunden, ging der Wunsch verloren; nach Reconnect blieb die Anzeige im manuellen Modus bzw. die Steuerung zeigte „nicht verbunden“ ohne Wiederherstellung.
- **Zu kurzer Heartbeat-Timeout / Hintergrundverhalten:** 5 s Online-Timeout und `if (!document.hidden) sendHeartbeat()` markierten eine laufende Anzeige bei Timer-Drosselung/Hintergrund oder kurzer Netz-/Celeron-Verzögerung fälschlich als offline. Bei Sichtbarwerden wurde nur ein Heartbeat gesendet, aber kein sofortiger WebSocket-Reconnect versucht.
- **Kein Revisionsschutz gegen alte manuelle Befehle:** Ein bereits unterwegs befindlicher manueller Befehl (z. B. Play/Pause) konnte nach „Zurück zu Live“ noch zugestellt werden und den manuellen Modus erneut aktivieren.
- **Statusbegriffe vermischt:** Offline/Manuell/beendet waren nicht klar getrennt; „beendet“ und „Live vorgemerkt“ existierten nicht als eigene Zustände.

## 2. Behebung

- **Serverautoritativer Betriebsmodus (`app/cylinder.py`):** Neuer, persistenter Zustand `desired_mode` (`live`/`manual`) in separater Datei `data/cylinder_mode.json` (Revision + Zeitstempel), vollständig unabhängig von Heartbeat, WebSocket, Sitzung und Anzeige. `GET /api/cylinder/config` und `/api/cylinder/status` liefern `desired_mode` + `desired_mode_revision`; Heartbeat-Antworten ebenfalls. `manual_play` (nur bei tatsächlicher Zustellung) setzt `manual`, `manual_auto` setzt immer `live` (auch bei `delivered: 0`) und erhöht die Revision. Manuelle Befehle mit älterer `modeRevision` werden serverseitig als `stale` verworfen.
- **„Zurück zu Live“ jederzeit auswählbar:** `manualAutoBtn` ist nie deaktiviert. `requestLiveMode()` verwirft lokal ausstehende manuelle Befehle (Pending-Play, Pending-ACK, Queue-Sync, Wartetimer), behält Auswahl und gespeicherte Wiedergabelisten unverändert, sendet `manual_auto` (Server speichert `live` auch ohne Anzeige) und zeigt sofort „Live vorgemerkt – wartet auf Anzeigeverbindung“ bzw. „Bestätigt · Live aktiv“.
- **Engine (`cylinder_engine.js`):** `_manualReturnToLive` beendet manuelle Wiedergabe/Pause/Übergang/Pending vollständig, entfernt manuelle/Activity-Overrides per Crossfade, setzt Haltung/Stage zurück, hebt die Activity-Controller-Sperre auf (`operatingMode='live'`) und plant automatische Aktivitäten unmittelbar (`nextAt = now + 0,35–0,8 s`). Neues `manualEnterRest()` hält eine neu geladene/verbundene Anzeige im manuellen Ruhezustand, wenn der Server `manual` vorgemerkt hat. Kein Modell-Reload/keine Reinitialisierung (`_requestModel` wird nicht aufgerufen; im Test blieben Root-Objekt und `modelToken` identisch).
- **Anzeige (`cylinder.js`):** `applyDesiredMode(mode, revision)` wendet den Serverwunsch aus Heartbeat-Antwort und Konfigurationsabruf an (Revisionsschutz gegen veraltetes Config-Polling): `live` → `manualAuto()`, `manual` → `manualEnterRest()`. Heartbeat läuft jetzt ohne `document.hidden`-Sperre; bei `visibilitychange`, `focus`, `pageshow`, `online` werden sofort Heartbeat, Konfiguration und ggf. WebSocket-Reconnect ausgelöst (`resumeConnection`). Online-Timeout von 5 s auf 12 s erhöht (Celeron/Tailscale/Hintergrund-Timer).
- **Steuerung (`control.js`):** Getrennte Zustände `desiredMode`/`desiredRevision` (Server) und tatsächlicher Runtime-Modus. `applyModeFromServer` mit Revisionsschutz und Verwerfen ausstehender manueller Befehle bei Wechsel zu Live; `sendCommand` hängt `modeRevision` an manuelle Befehle und ignoriert `stale`-Antworten. Klare Statusbegriffe: **Live aktiv**, **Manuelle Wiedergabe aktiv**, **Manuelle Wiedergabe pausiert**, **Manuelle Wiedergabe beendet**, **Verbindung wird wiederhergestellt**, **Live vorgemerkt – wartet auf Anzeigeverbindung** (plus „Live wird angewendet …“ für den kurzen Übergang). Keine dauerhaft deaktivierten Schaltflächen: „Zurück zu Live“ immer aktiv; Start bleibt offline als sichtbarer, abbrechbarer Wartezustand; Pause/Resume/Stopp/Prev/Next sind nur bei tatsächlich laufender bestätigter manueller Wiedergabe aktiv.

## 3. Lokale Abnahme (echte Oberfläche)

- **`docs/cylinder_v89/live_mode_test.json` – 13/13 Checks:**
  - Manuelle Wiedergabe → Anzeige getrennt → Steuerung meldet „Verbindung wird wiederhergestellt – gewünschter Modus: Manuell“, **Zurück zu Live weiterhin aktiv**.
  - Offline „Zurück zu Live“ → „Live vorgemerkt – wartet auf Anzeigeverbindung“ (Badge/Status/Ack), Auswahl `ls_date_wink` bleibt erhalten.
  - Anzeige neu verbunden → ohne weiteren Klick „Bestätigt · Live aktiv“; Engine `live`, kein manueller Override, Activity Controller blockiert nicht; automatische Aktivität (`look_around`) läuft tatsächlich.
  - 5× wiederholter Wechsel Live → Manuell → Live: jedes Mal bestätigt, jedes Mal startet danach eine automatische Aktivität; Root-Objekt und `modelToken` unverändert (keine Modell-Neuinitialisierung).
  - Pausierte manuelle Wiedergabe → Zurück zu Live → Live-Aktivität läuft.
  - Wiedergabeliste vollständig abgespielt („Manuelle Wiedergabe beendet · Ruhehaltung“) → Zurück zu Live → Live-Aktivität läuft.
  - WebSocket-Trennung während laufender Anzeige: Reconnect automatisch, Server weiter `online`, keine falsche Offline-Meldung; keine Page-Fehler.
- **Lokale Produktionsprüfung:** `tools/verify_cylinder_v89_prod.py --base http://127.0.0.1:19460` → **69/69 Checks** (inkl. `manual_auto_never_disabled`, `manual_auto_desired_live`).
- **Cylinder-Unit-Tests:** `tests/test_cylinder.py` **58/58 OK** (neu `CylinderV89Tests`: persistierter Modus/Revision, Engine-Rückkehr ohne Modell-Reload, immer bedienbares Zurück-zu-Live und Statusbegriffe, Server-Revisionsschutz/Stale-Verwerfen/Client-Sync).
- **Gesamtsuite isolierte `VISIBLE_DATA`:** **535 Tests**, **532 bestanden**, ausschließlich die **3 vorbekannten datumsabhängigen `test_v80_quality`-Altfehler** (unverändert).

## 4. Produktion / Tailscale

_wird nach Rollout auf Spooky mit Produktionsprüfung, Tailscale-/HTTPS-/WSS-Prüfung und praktischer Live↔Manuell-Abnahme über die Tailscale-Adresse ergänzt._

## 5. Grenzen

- Kein physisches Zylinderdisplay/echtes iPhone; Headless-Edge/WebGL gegen lokalen Server und Spooky über Tailscale.
- Ist die Anzeige vollständig geschlossen oder das Gerät schläft, wird der Live-Wunsch serverseitig gespeichert und beim nächsten Verbinden automatisch angewendet; währenddessen ist keine automatische Aktivität sichtbar (keine Anzeige).
- „Browser-Hintergrundbetrieb“: Heartbeat/Reconnect-Reihenfolge wurde mit Hintergrund-/Sichtbarkeitsereignissen und WS-Trennung geprüft; Betriebssystem-Suspend kann die Anzeige weiterhin pausieren, die Steuerung zeigt dann ehrlich den Verbindungszustand und stellt Live nach dem Aufwachen automatisch her.
