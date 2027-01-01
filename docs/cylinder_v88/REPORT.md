# Cylinder Edition v88 – Nachbesserung: tatsächlich funktionierende Wiedergabe, eindeutige Betriebsmodi, vereinfachte Oberfläche und vervollständigte Posen (Build `mateo-v88`, 01.01.2027)

Branch: `opencode/cylinder-edition` · Basis: v87 (`7eb2f2d`) · Keine Änderungen an Haut, Körperbehaarung oder Avatar-Modellen (v86-Assets unverändert), keine neue Haarüberarbeitung, keine Nebenprojekte. Alle Nachweise entstanden mit echten Headless-Edge/WebGL-Renderings, echtem Video, realer Bedienoberfläche und — nach Rollout — realer Spooky-Produktion. **Ehrliche Grenze:** kein physisches Zylinderdisplay und kein echtes iPhone; die visuelle/gerätebezogene Endabnahme anhand der bereitgestellten Dateien bleibt beim Eigentümer.

## 1. Tatsächlich funktionierende Wiedergabe – reproduzierte Fehler und Ursachen

Der Fehler „ausgewählte Animationen werden nicht ausgeführt“ sowie widersprüchliche Zustände zwischen Wiedergabeliste, Live-Modus und Verbindung wurden an der realen Benutzeroberfläche (Playwright/Edge gegen lokalen Server, echte Checkbox-Klicks) reproduziert und ursachenbezogen behoben:

| Reproduzierter Fehler (vor v88) | Tatsächliche Ursache | v88-Behebung |
|---|---|---|
| „Wiedergabe starten“ ohne verbundene Anzeige blieb wirkungslos; nach Öffnen der Anzeige blieb alles im Live-Modus | Steuerung ignorierte `delivered: 0` der Serverantwort vollständig; kein Wiederholversuch, kein sichtbarer Wartezustand; Hinweis landete in einem alten, nicht sichtbaren Element | Befehl wird als sichtbarer, abbrechbarer Wartezustand neben dem Startknopf geführt (25 s ohne Anzeige, bis 90 s bei bereits verbundener, noch ladender Anzeige) und nach Verbindung/​Bereitschaft **einmal** mit frischer `commandId` gesendet; kein unkontrolliertes Nachspielen alter Befehle (Abbruch/Zeitablauf verwerfen ihn) |
| Wiedergabe während des Ladens von Modell/Clips wurde still verworfen | `_manualEntryAllowed` verlangte bereits den fertigen `clipMap`; `_manualStartIndex` filterte die gesamte Warteschlange leer und stoppte; die Steuerung zeigte danach wieder „Live“ | Engine hält den expliziten Start als `pendingPayload` bis der Clip-Map fertig ist und startet dann automatisch; Steuerung meldet ehrlich „Anzeige lädt – Wiedergabe wird vorbereitet …“, niemals „läuft“ vor bestätigtem Start |
| Anzeige spielte tatsächlich (Engine `count=13`), Serverstatus blieb aber auf altem Stand (`count=12`, alter ACK), Steuerung hing auf „Befehl gesendet …“, Buttons deaktiviert, Verbindung galt als getrennt | Der Heartbeat nutzte `fetch(..., {keepalive: true})`; in Chromium schlug dieser nach mehreren schnellen Befehlen/Intervallen reproduzierbar mit `TypeError: Failed to fetch` fehl, sodass weder Status noch ACK die Steuerung erreichten | Heartbeat nutzt normales Same-Origin-`fetch` (1 s) mit `sendBeacon` nur als Fallback; unmittelbarer Heartbeat nach jedem Befehl; ACK-ID (`lastAckId`) und Bestätigung werden erst nach tatsächlichem Engine-Zustand akzeptiert |
| Zwei Anzeige-Sitzungen (z. B. alter/verdeckter Tab + neue Anzeige) überschrieben sich gegenseitig im Status; Steuerung zeigte fremde Wiedergabeliste/Modus | Server hielt nur einen globalen `_RUNTIME`-Datensatz; jeder Heartbeat überschrieb ihn | Heartbeats werden pro `clientId` gespeichert (`_RUNTIMES`); primäre Sitzung ist die sichtbare, online verbundene, neueste Sitzung; Befehle werden gezielt an deren `clientId` gesendet; geschlossene Sitzung fällt ehrlich auf die verbleibende zurück |
| „Stopp“ sprang nach 2 s automatisch zurück in den Live-Modus; Aktivitäten/Spontanes konnten manuelle Wiedergabe stören; Tagesrhythmus-/Leveländerung brach manuelle Aktivitäten ab | `manualStop` setzte `activity.nextAt` neu; kein getrennter Betriebsmodus; `_recomputeActivityLevel` rief `_cancelActivity` auch im manuellen Modus | Strikter Betriebsmodus `live`/`manual`; Stopp bleibt im manuellen Modus mit Ruhehaltung; nur „Zurück zu Live“ aktiviert die Automatik wieder; Aktivitäts-/Spontan-/State-/Sprach-Gesten sind im manuellen Modus gesperrt; Level-/Zeitplanänderungen fassen manuelle Wiedergabe nicht an |
| Veraltete Clients/Caches konnten alte Skripte/Kataloge ausliefern | `/static/cylinder/*` hatte keine `Cache-Control`-Header; Service Worker war cache-first; Engine nutzte `fetch(..., {cache:'force-cache'})` | Server sendet für `/static/cylinder/*` `no-cache, must-revalidate` und für `/api/cylinder/*` `no-store`; Service Worker v88 ist für `/static/cylinder/*` network-first und löscht alte Caches; Engine lädt Katalog/GLB mit `?v=mateo-v88` und `no-store`; Build-Mismatch löst kontrolliertes Neuladen aus |
| Widersprüchliche Statusanzeigen (oben „Zylinder aktiv“, Mitte „Live“, Liste markiert etwas anderes) | `online` bedeutete nur „Heartbeat alt < 8 s“ unabhängig von WS/Bereitschaft; mehrere doppelte Statuszeilen; alte Live-Pause zusätzlich | Eine Statusleiste (Verbindung, Betriebsmodus, aktuelle Aktivität + Fortschritt), eine ACK-Zeile direkt an der Startfunktion; `online`, `wsConnected`, `ready` (Modell + Clips + WS) und `mode` kommen aus einer Quelle; keine Erfolgsmeldung ohne Engine-Bestätigung |

**Aktueller Funktionsnachweis (echte Oberfläche):** `docs/cylinder_v88/ui_test.json` **44/44 Checks** (Tabs, Checkbox-Fluss, Kategorien, Alle/Reset, Reorder/Entfernen, 11-Clip-Liste, Speichern/Laden/Löschen, Start/Pause/Resume/Next/Prev, Auswahländerung während Wiedergabe, Konfigurationsänderung/Geste/Gespräch unterbrechen den manuellen Modus nicht, Stopp bleibt Ruhehaltung ohne Live, Zurück zu Live, Privat-Gating, Offline-/Cancel-Fluss, Mobil-Layout ohne horizontalen Überlauf). `docs/cylinder_v88/sync_test.json` **12/12 Checks** (Offline-Start wartet/sichtbar/abbrechbar, startet nach Verbindung bestätigt, kein veralteter Start nach Abbruch, zwei Sitzungen isoliert und gezielt angesteuert, ehrlicher Fallback nach Schließen, Laden-Start bleibt pending und startet nach Bereitschaft bestätigt).

## 2. Eindeutige Betriebsmodi Live / Manuell

- **Live:** automatische Aktivitäten nach Aktivitätslevel und Tagesrhythmus; Standard beim Laden.
- **Manuell:** Einzelanimationen und Wiedergabelisten. Beim Start wird die Live-Aktivitätsplanung automatisch beendet (`operatingMode='manual'`, `activity.nextAt=Infinity`), die übergebene Wiedergabeliste übernommen, die erste Animation gestartet und erst nach tatsächlicher Engine-Bestätigung (Heartbeat mit `lastAckId`, `manual.active`, `currentClip`, laufend) als „Bestätigt · läuft“ angezeigt. Fortschritt (`elapsed/duration/progress`) und aktuelle Animation stehen in der Statusleiste und in der markierten Wiedergabelistenzeile.
- **Konfliktfreiheit:** `_playOverride` blockiert im manuellen Modus alle Nicht-Manuell-Overrides (Aktivitätscontroller, Spontan-, State-/Sprach-Gesten); `playGesture` ist im manuellen Modus deaktiviert; `_changeBaseClip`, `_ensureActivity`, `_recomputeActivityLevel` und Spontansprache respektieren den Modus. Gespräche (Zuhören/Denken/Sprechen) pausieren eine laufende manuelle Wiedergabe und setzen sie danach am selben Clip fort, ohne den Modus zu verlassen; Lippensynchronisation bleibt prozedural aktiv. Getestet in UI-Test (Konversation pausiert → fortsetzen, Gestenbefehl ohne Wirkung auf Clip, Leveländerung ohne Reset).
- **Stopp:** beendet die Wiedergabe per Crossfade zu ruhiger Grundhaltung, bleibt im Modus **Manuell** („Manuell · natürliche Ruhehaltung“), Live startet nicht. Erst „Zurück zu Live“ sendet `manual_auto`, setzt `operatingMode='live'`, plant die nächste Live-Aktivität und zeigt „Bereit · Zylinderanzeige verbunden · Live-Modus“. Nachgewiesen im 12-Clip-Abnahmelauf (4,5 s Ruheprüfung ohne Live-Aktivität, danach Rückkehr Live und automatischer Live-Start).

## 3. Verbindungsprobleme automatisch behandeln

- Anzeige reconnectet ihren WebSocket automatisch (`scheduleReconnect` 300–3500 ms), sendet bei `online`/`offline`/Sichtbarkeitswechsel sofort Heartbeat und synchronisiert Konfiguration; die Steuerung pollt Status 1 s und Konfiguration 5 s.
- Status direkt an der Startfunktion (`#manualAckText` + Ampel) und global (`#globalStatus`): „nicht verbunden – keine Wiedergabe aktiv“, „Anzeige-Sitzung getrennt – Verbindung wird wiederhergestellt“, „Anzeige lädt noch“, „Startbefehl gesendet – warte auf Bestätigung“, „Bestätigt · läuft/pausiert/Übergang/Ruhehaltung“, „Anzeige hat den Start nicht bestätigt“.
- **Button „Zylinderanzeige öffnen“** im Kopf und im Verbindungsbanner (öffnet `/cylinder` in neuem Tab; Fallback-Hinweis bei Popup-Blocker).
- Fehlende Verbindung: Der Startbefehl bleibt sichtbar als Wartezustand mit „Abbrechen“; nach Verbindung/Bereitschaft wird genau einmal gestartet und per ACK bestätigt. Nach Abbruch oder Zeitablauf wird kein alter Befehl ausgeführt. Getestet offline→ready, Cancel→Reopen, Laden mit gedrosselter Anzeige (CDP 350 KB/s, echte UI: „lädt noch“, pending, kein „läuft“, nach Freigabe bestätigter Start).
- Lokal (HTTP) und Tailscale (HTTPS/WSS) nutzen denselben Pfad; Tailscale-Nachweis nach Deployment (Abschnitt 8/9).

## 4. Grundlegend vereinfachte, responsive Oberfläche

Die lange Administrationsseite wurde durch vier klare Bereiche mit fester, kompakter Tab-Navigation ersetzt (eine Statusleiste bleibt immer sichtbar, keine doppelten Start-/Pause- oder Statusfunktionen):

- **Übersicht:** Avatar, Outfit, Erklärung der Betriebsmodi Live/Manuell, direkter Wechsel zu Animationen.
- **Animationen:** Kategorieauswahl (inkl. **Posen & Entspannung** und bedingter Privatkategorie), Kontrollkästchenliste (Aktivieren = sofort hinzufügen, Deaktivieren = entfernen, Auswahl bleibt beim Kategoriewechsel erhalten, „Alle in dieser Kategorie“, „Auswahl zurücksetzen“, keine Duplikate), aktuelle Wiedergabeliste mit ↑/↓/✕ und Markierung ▶/⏸/↔, gespeicherte Wiedergabelisten (Speichern/Laden/Löschen), Wiedergabesteuerung mit Start, Stopp, Zurück zu Live, Pause, Fortsetzen, Vorherige, Nächste, Loop-Optionen und ACK-Zeile. Schaltflächen sind entsprechend dem bestätigten Zustand aktiviert/deaktiviert; der Startknopf ist nie „erfolgreich“, bevor die Anzeige bestätigt hat.
- **Sprache:** Mikrofon, einmaliges Sprechen, Unterbrechen, Stimmen DE/ES, Hörproben, Testtext/Begrüßen, spontane Ansprache.
- **Einstellungen:** Privatmodus, Aktivitätslevel & Tagesrhythmus (Zeitplan einklappbar), Zylinderkalibrierung (einklappbar), erweiterte technische Einstellungen (Build, Sitzungen, ACK, Diagnose, Admin-Link).
- Mobil (390×844): einspaltig, kompakte Statusleiste, scrollbare Checkbox-/Listenbereiche mit fester Höhe, Touch-Ziele ≥ 38 px, kein horizontaler Überlauf (`scrollWidth 390 = innerWidth 390`). Screenshots: `docs/cylinder_v88/control_ui_desktop.png`, `control_ui_mobile.png`, `overview_mobile.png`, `animations_mobile.png`.

## 5. Animationsbibliothek vervollständigt – Kategorie „Posen & Entspannung“

Der **gesamte ursprüngliche Archivbestand** wurde über die vorhandene Inventarisierung `docs/cylinder_v84/animation_inventory.json` (746 Clips aus Core, Library, Extra, Scenes, v70, Privat; 453 technisch geeignet) erneut nach fehlenden Körperhaltungen durchsucht, nicht nur der kuratierte 134er-Bestand. Geprüft wurden alle Liege-, Sitz-, Kopf-/Arm-, Dehn-, Präsentations- und Flirt-Kandidaten sowie Privatposen visuell auf einem bekleideten Avatar (für die Privatposen wurde bewusst kein Nacktmodell für Screenshots verwendet); alle Kandidaten mit Rahmenüberschreitung wurden verworfen.

**Katalog v88: 146 Clips** (v86: 134): +12 öffentliche Posen, +3 Ballett, +3 Ausdrucksgesten, Privatkategorie von 18 überwiegend identischen Stehposen auf 12 vielfältige Posen umgestellt (−6).

- **Neue Kategorie `poses` – „Posen & Entspannung“ (12):**
  - `arms_behind_head` – Arme hinter dem Kopf · Sitzen
  - `a2lie_aufwachen_05` – Liegen & entspannen (Rückenlage, Knie angezogen, Arm erhoben)
  - `a2lie_unruhiger_schlaf_01` – Liegen & dehnen
  - `a2sit_sofaruhe_01` – Entspannt sitzen
  - `rascgal_sit_02` – Lässig sitzen · aufgestützt
  - `flether_soft_tease_01` – Lässige Pose · Arm hinter dem Kopf
  - `ls_seductive_03` – Selbstbewusste Pose · Hand an der Hüfte
  - `ls_seductive_05` – Selbstbewusste Pose · Arme erhoben
  - `ls_date_wink` – Spielerische Geste · Zwinkern
  - `ds_smirk_02` – Lässige Pose · Hände seitlich
  - `ds_smirk_05` – Lässige Pose · Hand in der Tasche
  - `a2_begruessung_05` – Lässige Begrüßung
- **Ballett (5):** zusätzlich `ballet_pose_01` (Bodenstreckung), `ballet_pose_03` (Kniestreckung, einseitig Arm erhoben), `ballet_pose_11` (Arm über Kopf).
- **Gestik (55):** zusätzlich aus dem Archiv `a2_ausdrucksgeste_01`, `_09`, `_10`.
- **Privat (12, nur Privatmodus + Outfit Nude, `auto_allowed=false`):** `private_14` (Ruhige Stehpose), `private_27` (Stehende Pose · Hand hinter dem Kopf), `private_71` (Sitzende Pose · Hand hinter dem Kopf), `private_87` (Sitzende Ruhepose · Hände am Körper), `private_02` (Liegende Ruhepose · entspannt), `private_03` (Liegende Pose · Arme hinter dem Kopf), `private_48` (Seitliche Liegepose · aufgestützt), `private_94` (Aufgestützte Ruhepose), `private_105` (Liegende Pose · Arme hinter dem Kopf 2), `private_108` (Entspannte Sitzpose auf dem Boden), `private_116` (Seitliche Ruhepose · Hand am Kopf), `private_120` (Liegende Pose · einseitig Arm erhoben). Nur noch 2 stehende Clips statt 17 nahezu identischer „Arme tief“-Varianten.
- **Verworfen nach Rahmenprüfung:** `ls_sit_floor_03/04`, `ballet_flow`, `ballet_pose_06/07` (überschritten den kalibrierten Rahmen), `private_82`, `private_111` (links angeschnitten), weitere ähnliche Liegevarianten. Nicht wieder aufgenommen wurden Möbel-/Szenenclips (`seated`, `reclined`, Sitzmöbel, Küche/Bad/Bett-Szenen).
- Die 134 v86-Clips bleiben erhalten; das Gliederungs-/Auto-Flags-Format ist unverändert.

## 6. Outfitabhängige Live-Aktivitäten

- Neue Live-Aktionsdefinitionen: `poses_stand`, `poses_presentation` (bevorzugt selbstbewusste/lässige/spielerische Posen), `poses_sit`, `poses_lie` (mit natürlichem Ab-/Aufstehen über `a2_knien_02`/`a2_knien_08`) sowie erweiterte `private_rest` (alle 12 Privatposen mit natürlichen Übergängen, wenn liegend/sitzend).
- **Sport, Basis, Nude:** Posen-Aktivitäten werden im Aktivitätscontroller gewichtet verstärkt; zusätzlich sorgt eine faire Rotation dafür, dass bei diesen Outfits spätestens jede dritte gestartete Aktivität eine Pose bzw. bei Nude eine private Ruhepose ist (wenn nicht bereits in den letzten drei enthalten). Bei Nude wird innerhalb dieses Rhythmus bevorzugt `private_rest` gewählt. Bestehende Zugriffsregeln bleiben: private Aktivitäten/Clips nur bei `private_mode` + Outfit Nude; Basis erhält die öffentlichen Posen. `lie_rest`, `sit_relax`, `stretch_sit_rest_stand` und `private_rest` nutzen nun Knien-Übergänge statt direktem Haltungswechsel.
- Alle Aktivitäten bleiben auf das effektive Level gefiltert (`nacht` ohne aktive/tanzende/sportliche Gruppen, `lebhaft` ohne ruhige Liegepose); Wiederholungen werden durch starke Abwertung kürzlicher IDs plus Filter der letzten drei Starts vermieden.
- **Live-Abnahme über die echte Oberfläche** (`docs/cylinder_v88/outfit_activities.json`, Level Lebhaft über die Einstellungen, je 70 s, echte Modell-/Outfitwechsel, 13.150 überwachte Frames): **18/18 Checks**. Beobachtete automatische Starts:
  - **Sport:** `poses_stand` → `stretch_sequence` → `fitness_balance` → `yoga_sequence`
  - **Basis (Privatmodus):** `poses_presentation` → `turn_90_look_back` → `look_around` → `dance_short` → `poses_sit`
  - **Nude (Privatmodus):** `poses_stand` → `social_sequence` → `fitness_balance` → `step_explore` → `private_rest`
  - Alle gestarteten Aktivitäten passten zum Level, private nur bei Nude, keine Wiederholung innerhalb der letzten drei Starts, 0 schwarze/NaN-Frames (min. 391 helle Pixel/Frames), keine Page-Fehler. Visuelle Sichtprüfung von Sport-Posen (`docs/cylinder_v88/acceptance/live_sport_poses_presentation.png`) und öffentlichen Posen (Kontaktbögen); für Basis/Nude wurden aus Datenschutz-/Anstandsgründen keine Nackt-Screenshots versioniert, Zustand und Rendering wurden über die Frame-/Statusprüfung verifiziert.

## 7. Anatomie und Darstellung

- v87-Mixer-/Crossfade-Fixes bleiben unverändert erhalten (`_v87AlwaysApply`, vollständiger Knochen-/Positions-Reset vor dem Mixer, `_sanitizePose`, `_retireAction`).
- Natürliche Haltungsübergänge: Stehen→Sitzen/Liegen über `a2_knien_02`, Aufstehen über `a2_knien_08`; zwischen Sitzen und Liegen längerer weicher Crossfade (1,35 s), nach Knien-Übergang 1,25 s; kein Kamera-/Positionssprung (Kamera fix, Stage-Rückkehr zur Mitte); Bodenkontakt über `_groundPose` (alle Kontaktpunkte).
- **Rahmen-/Sichtbarkeitsaudit aller 146 Clips:** `docs/cylinder_v88/clip_frame_audit.json` – 428 echte Renderings (20/50/80 % bzw. statische Pose) bei 480×768; **0 Clips außerhalb des kalibrierten Sicherheitsbereichs** (min. Ränder links/rechts 14 px = 3 %, oben 23 px > 3 %, unten 30 px > 4 %), **0 nicht erreichte Clips**, **0 NaN-Kopfbones**, **0 leere/dunkle Frames**. Kontaktbögen der neuen/geänderten Clips: `docs/cylinder_v88/visual_audit/clips_v88_sheet_*.jpg`.
- **12-Clip-Abnahme (125,6 s, echte UI, Video):** 7.804 überwachte Engine-Frames: min. 288 helle Pixel (von 5.400), min. mittlere Helligkeit 5,38, **0 schwarze/fehlende Frames**, 0 NaN, 0 Sichtbarkeitsverluste; unabhängige OpenCV-Analyse des Videos (3.163 Frames @ 25 fps): min. 1.622 helle Pixel, min. mittlere Helligkeit 5,61, **0 schwarze/fehlende Frames**. Enthalten: `stand` (Stehen) → `crossleg`/`ls_sit_floor_05` (Sitzen) → `a2lie_aufwachen_05` (Liegen) → `arms_behind_head` (Arme hinter dem Kopf, Sitzen) → `yoga_flow` → `ballet_pose_03` → `calisthenics_flow` → `ls_seductive_03` (selbstbewusste Pose) → `ls_date_wink` (spielerische Geste) → `dance_groove` → `disc_knock` (Zylinderinteraktion) → `stand` (Loop-Wrap). Pause 1,4 s eingefroren (Action-Zeit/Progress unverändert) und fortgesetzt; Auswahl während `yoga_flow` erweitert (13) und entfernt (12) ohne Unterbrechung; Nächste/Vorherige zwischen `ls_seductive_03` und `ls_date_wink`; LoopAll am Listenende → Sprung Index 11→0; Stopp → Manuell-Ruhehaltung 4,5 s ohne Live; Zurück zu Live → Live-Aktivität gestartet. **18/18 Checks** (`docs/cylinder_v88/acceptance_playlist.json`), Video `docs/cylinder_v88/videos/playlist_12_poses_categories.mp4` (3,35 MB), Kontaktbogen `docs/cylinder_v88/acceptance/playlist_transition_sheet.jpg`.
- Keine Änderungen an Haut, Körperbehaarung oder Avatar-Modellen; v86-Hair-Routing (`hair=0` Original vs. v86) in der Produktionsprüfung bestätigt.

## 8. Tests und Nachweise

- **Cylinder-Unit-Tests:** `tests/test_cylinder.py` **54/54 OK** (inkl. `CylinderV88Tests`: Betriebsmodi/Pending/ACK/Ruhehaltung, Posen-/Outfit-Rotation/Übergänge, Tab-/Ack-/Reconnect-/Cache-Verträge, Server-Zielsteuerung, Multi-Session-Runtime).
- **Gesamtsuite isolierte `VISIBLE_DATA`:** **531 Tests**, **528 bestanden**, ausschließlich die **3 vorbekannten datumsabhängigen `test_v80_quality`-Altfehler** (unverändert, nicht durch v88 verursacht).
- **UI-Test lokal:** 44/44 (`docs/cylinder_v88/ui_test.json`).
- **Sync-/Reconnect-Test lokal:** 12/12 (`docs/cylinder_v88/sync_test.json`).
- **Lokale Produktionsprüfung:** `tools/verify_cylinder_v88_prod.py --base http://127.0.0.1:19460` **66/66 Checks** (Tabs/Checkbox-/ACK-Fluss, Start/Pause/Resume/Stop/Next/Prev, Auswahländerung, Playlist speichern/laden/abspielen/löschen, Stopp-Ruhehaltung, Rückkehr Live, Privatmodus/Outfit-Gating, Aktivitätslevel/Zeitplan, v86-Hair-Routing, Hörproben, Avatar-/Outfitwechsel, Wiederherstellung der Ausgangskonfiguration).
- **Abnahmelisten/JSONs:** `acceptance_playlist.json`, `ui_test.json`, `sync_test.json`, `outfit_activities.json`, `clip_frame_audit.json`, `visual_audit/`.

## 9. Deployment Spooky (`mateo-v88`)

_wird nach Rollout, Produktionsprüfung und Tailscale-Test ergänzt (`production_verify.json`, `tailscale_access.json`, `deployment_spooky.json`, `final_manifest.json`)._

## 10. Grenzen und offene Punkte

- Kein physisches Zylinderdisplay und kein echtes iPhone; alle Nachweise mit Headless-Edge/WebGL auf dem Mac gegen den lokalen Server und die reale Spooky-Produktion über HTTPS/WSS/Tailscale.
- Die Video-/Frameanalyse belegt Sichtbarkeit, keine schwarzen Frames, Rahmenlage und Ablauf; die subjektive ästhetische Bewertung einzelner Posen/Übergänge anhand von Video/Kontaktbogen bleibt beim Eigentümer.
- Private Basis-/Nude-Posen wurden ohne versionierte Nackt-Screenshots über Zustand/Rahmen/Frames geprüft; die visuelle Endkontrolle dieser Outfits erfolgt durch den Eigentümer in der App.
- Die 146-Clip-Prüfung samplet drei Zeitpunkte pro Clip; der vollständige Playlist-Lauf prüft alle 7.804 Frames der 12-Clip-Abnahme plus 13.150 Live-Frames der Outfit-Szenarien.
