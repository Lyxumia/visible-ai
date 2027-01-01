# Cylinder Edition v87 – Funktionskorrektur Wiedergabe, Bildausfälle und Animationsmenü (Build `mateo-v87`, 01.01.2027)

Branch: `opencode/cylinder-edition` · Basis: v86 (`7eb2f2d`) · Änderungen ausschließlich an Animationswiedergabe, Wiedergabelisten-Zustandsverwaltung, Steuerungsoberfläche und Synchronisation. Keine neuen Animationen, keine Änderungen an Avatar-Modellen, Körperbehaarung, Kataloginhalten oder Privat-/Outfit-Regeln.

Alle Nachweise entstanden mit echten Headless-Edge/WebGL-Renderings, echtem Video und realer Spooky-Produktion. **Ehrliche Grenze:** kein physisches Zylinderdisplay/iPhone; die visuelle Endabnahme anhand der bereitgestellten Dateien bleibt beim Eigentümer.

## 1. Bildausfälle zwischen Animationen – Ursache und vollständige Behebung

### Tatsächliche Ursache (reproduziert und belegt)

- Ein Frame-Diagnosemonitor (Canvas-Pixel + Knochen-/Root-Endlichkeit + Sichtbarkeit) über eine echte Playlist reproduzierte die Ausfälle eindeutig: Bei `ls_sit_floor_05` (332 aufeinanderfolgende Frames) und `ls_looks_03` (403 Frames) sowie an Crossfade-Grenzen wurde der gesamte Avatar schwarz/unsichtbar; `headWorld` und Knochen waren **NaN**.
- **Ursprung:** Der in v86 eingeführte `_forceMixerWrite()` schrieb **NaN** in die Vergleichs-Slots der three.js-r128-`PropertyMixer`-Puffer. Clips mit unvollständigem Track-Satz (z. B. `ls_sit_floor_05` 94 statt 185 Knochen-Tracks, `ls_looks_03` 86) sowie Phasen mit Gewicht 0 nutzen `PropertyMixer.apply()` mit `cumulativeWeight < 1`; die Slerp-Mischung aus NaN-Slot und Originalwert erzeugte NaN-Knochen → WebGL zeichnete nichts (schwarze Zwischenbilder). Die bisherigen Standbild-Audits hatten das nicht erfasst, weil sie einzelne Posen ohne echten Crossfade/Teil-Track-Wechsel prüften.
- **Behobene Nebenursachen/ Risiken:**
  - Mehrfaches `_endOverride` vor jedem Clipwechsel kerbte die Crossfade-Kette (Basis statt vorheriger Clip als Ausgangspunkt) → jetzt direkter Crossfade von der aktuell dominierenden Aktion zur nächsten; alte Aktionen werden erst nach abgeschlossenem Fade über `_retireAction` gestoppt.
  - Teil-Clips erbten zuvor nicht animierte Knochen aus dem vorherigen Clip → jetzt werden vor jedem Mixer-Update **alle** Knochen (Quaternion + Position) auf die saubere Ruhepose gesetzt und vom Mixer (inkl. Konstant-/Halte-Tracks) neu beschrieben.
  - Kein Modell-/Mixer-Neuladen bei Animationswechseln (nur bei Avatar-/Outfitwechsel); der gesamte Clip-Katalog liegt bereits beim Laden als GLB vor, Übergänge starten erst mit verfügbaren Clips; `_playOverride` prüft die Verfügbarkeit und fällt sonst auf die laufende/gültige Basis zurück.
  - `_sanitizePose()` prüft jeden Frame alle Knochen, Root-Position/-Rotation/-Skalierung auf endliche Werte und setzt ungültige Werte auf Ruhepose/kalibrierte Werte zurück (`poseSanitized`-Metrik); `_groundPose()` fängt nicht-endliche Bodenwerte ab. Die Rendering-Schleife bleibt durchgehend aktiv, Fehler werden abgefangen.
  - `_forceMixerWrite()` ersetzt `PropertyMixer.apply()` einmalig durch eine äquivalente Always-Write-Implementierung (ohne NaN in Puffern), sodass konstante/gehaltene Tracks und Rest-Fallbacks zuverlässig jeden Frame geschrieben werden.

### Nachweise

- **Vorher/Nachher-Diagnose:** Vorher 735 schwarze/ungültige Frames in 1933 Frames (identischer 33-s-Testlauf mit `stretch → ls_sit_floor_05 → ls_looks_03`), `headWorld=[NaN,NaN,NaN]`; nachher **0** ungültige Frames, 0 NaN, durchgehend sichtbar.
- **Gezielte Playlist-Abnahme (11 Clips, 108 s):** In-Page-Monitor über **6.759 Frames**: min. 397 helle Pixel (von 5.400), min. mittlere Helligkeit 9,63, **0** schwarze/fehlende Frames, **0** NaN, **0** Sichtbarkeitsverluste. Unabhängige Videoanalyse (OpenCV, 2.726 Frames @ 25 fps) der bereinigten Aufnahme: min. 2.464 helle Pixel, min. mittlere Helligkeit 9,92, **0** schwarze/fehlende Frames.
- **Alle 116 öffentlichen Clips im Live-Wechsel:** `all_clips_live_sweep.json` – 116 Clips nacheinander live gestartet (je ~0,5 s, inkl. Haltungswechsel/Crossfades), 3.704 Frames: **0** schwarze/ungültige Frames, **0** NaN, **0** Sichtbarkeitsverluste, alle Clips aktiv, alle Kopfbone endlich.
- **Video:** `docs/cylinder_v87/videos/playlist_11_categories.mp4` (108 s, 600×900, 25 fps, 3,3 MB) + Kontaktbogen `docs/cylinder_v87/acceptance/playlist_transition_sheet.jpg` und Einzelbilder `docs/cylinder_v87/acceptance/clip_*.png`.

## 2. Wiedergabeliste – eindeutige Zustandsverwaltung und zuverlässige Wiedergabe

- **Engine-Zustandsmaschine:** `manual.active` (Manuell-/Playlist-Modus) mit `playing/paused/transition/currentEntry/index/entries/loopAll/loopClip`; `manualSetQueue` aktualisiert die Liste auch während laufender Wiedergabe, ohne den aktuellen Eintrag zu unterbrechen (Identität über Eintrags-Schlüssel, Index wird auf neue Position gezogen). Wird der laufende Eintrag entfernt, wechselt die Engine sauber zum nächsten verbleibenden Eintrag oder beendet zu Live, wenn die Liste leer ist. Einträge werden dedupliziert (Schlüssel `clip:<name>` / `activity:<id>`).
- **Manuelle Aktivitäten in der Playlist** (Zylinderinteraktionen) werden als `activity`-Einträge geführt; `_manualCancelActivity(now, true)` beendet nur den Activity-Zustand, während `_playOverride` direkt vom vorherigen Clip/Activity-Override zur nächsten Aktion blendet.
- **Vorrang vor Live:** `_playOverride` ignoriert Aktivitäts-/Spontan-/Sprach-Overrides, solange manuelle Wiedergabe aktiv ist (außer Phasen einer manuellen Playlist-Aktivität); `_changeBaseClip` pausiert im Manuellmodus; der Activity Controller startet keine neue Aktivität. Gesprächsbeginn pausiert die Playlist und setzt sie danach fort (bestehendes Verhalten).
- **Stopp/Zurück zu Live:** beendet die manuelle Aktion per Crossfade zur weiterlaufenden Basis (Basis bleibt darunter aktiv), setzt die Haltung auf Stehen und startet den Live-Controller nach 2–2,6 s; keine schwarzen Zwischenbilder, keine Modell-Neuladung.
- **Playlists speichern/laden/löschen:** bestehende Serverfunktionen (`data/cylinder.json`, max. 20×60) bleiben erhalten; Laden übernimmt Einträge + `loop_all` in die Checkbox-Auswahl und sendet die Liste an die Anzeige; „Wiedergabe starten“ spielt sie ab.
- **Automatischer Übergang:** nach Clip-Ende (`duration` bzw. `hold_s` bei statischen Posen) rückt die Engine zum nächsten Eintrag vor (mit Haltungsübergängen `a2_knien_02`/`a2_knien_08`), `loopAll` springt am Listenende zum ersten Eintrag; ohne Loop endet die Liste kontrolliert im Live-Modus.

## 3. Vereinfachte, einheitliche Animationsoberfläche

Die Karte **„Animationen & Wiedergabe“** ist jetzt eine einzige übersichtliche Oberfläche mit vier klar nummerierten Schritten; die alten getrennten Select-/„Hinzufügen“-/„Sofort abspielen“-Menüs und die separate Queue-Select-Liste wurden entfernt (keine doppelten Menüs/Bedienelemente):

1. **Kategorie** (`manualCategory`): alle bisherigen Kategorien inkl. bedingter Privatkategorie (Alltag, Gestik und Emotionen, Zylinderinteraktionen, Entspannung, Yoga, Ballett, Gymnastik, Tanz, Privat).
2. **Animationen auswählen** (`manualCheckList`): jede verfügbare Animation hat ein eigenes Kontrollkästchen; Aktivieren fügt sie **sofort** zur Wiedergabeliste hinzu, Deaktivieren entfernt sie. Auswahl bleibt beim Kategorienwechsel erhalten, Mehrfachauswahl über Kategorien, „Alle in dieser Kategorie“ (`manualCatAll`, mit Teilauswahl-Zustand), „Auswahl zurücksetzen“ (`manualQueueClearBtn`), keine Duplikate. Private Kategorie zeigt ohne Privatmodus+Nude einen Hinweis und keine Auswahl; bei Entzug werden private Einträge automatisch entfernt.
3. **Aktuelle Wiedergabeliste** (`manualQueueList`): nummerierte Einträge mit Inline-Schaltflächen ↑/↓/✕ für Reihenfolge und Entfernen, Zähler, laufende Animation deutlich mit **▶ läuft / ⏸ pausiert / ↔ Übergang** markiert; darunter Speichern/Laden/Löschen vorhandener Playlists.
4. **Wiedergabesteuerung:** „▶ Wiedergabe starten“, Pause, Fortsetzen, Stopp, Vorherige, Nächste, „Zurück zu Live“, Wiederholung der gesamten Liste (`manualLoopAll`) und der aktuellen Animation (`manualLoopClip`), großer Status mit Clip/Fortschritt/Modus.

Layout responsiv (Desktop zweispaltig, Smartphone einspaltig, große Touch-Ziele); Screenshots `docs/cylinder_v87/control_ui_desktop.png`, `control_ui_mobile.png`.

## 4. Synchronisation Steuerung ↔ Anzeige (lokal, Tailscale, Smartphone, Reconnect)

- **Echtzeit-Befehle:** Alle Steuerbefehle laufen sofort über `/api/cylinder/command` → WebSocket an die Anzeige; die Anzeige sendet nach jedem Befehl unmittelbar einen Heartbeat (`sendHeartbeat()` am Ende des Command-Handlers, zusätzlich alle 2 s). Die Steuerung pollt Status unmittelbar nach Befehlen (120/420/1100 ms) und danach alle 1,5 s.
- **Ehrlicher Status:** `runtime_status()` liefert `online` (Heartbeat jünger als 8 s). Die Steuerung zeigt „Aktuell: … läuft“ **nur** wenn `online && manual.active`; bei fehlender/veralteter Anzeige zeigt sie „Zylinderanzeige nicht verbunden – keine Wiedergabe aktiv“ und keine laufende Markierung; im Live-Modus „Automatischer Live-Modus“.
- **Kein Überschreiben durch alte Heartbeats:** Die Steuerung merkt sich die zuletzt gesendete Listen-/Loop-Konfiguration (`manualPendingKey`, 3,5 s Schutzfenster) und ignoriert währenddessen veraltete Runtime-Snapshots; danach synchronisiert sie die tatsächlich auf der Anzeige laufende Liste (nur bei aktiver Wiedergabe) inkl. Index/Status. Laufende Auswahl wird beim Reconnect einer frisch gestarteten Anzeige (Live-Modus) nicht gelöscht.
- **Nachweise:** Lokaler UI-Test **38/38 Checks** (`/tmp/test_v87_ui.py`, nicht versioniert) inkl. Checkbox-/Kategorie-/Playlist-/Private-/Statusfluss; Offline-/Reconnect-Test **5/5** (`/tmp/test_v87_offline.py`: kein Fehl-„läuft“ ohne Anzeige, korrekter Live-Status nach Reconnect, Start nach Reconnect spielt wirklich, Offline-Erkennung nach Schließen, Wiederöffnen ehrlich Live). Tailscale/HTTPS/WSS-Sync inkl. manueller Befehle siehe Abschnitt 6/7.

## 5. Gezielte Abnahme: 11-Clip-Wiedergabeliste über Kategorien

- **Playlist (11 unterschiedliche Animationen, 8 Kategorien):** `stand` (Alltag) → `crossleg` (Yoga) → `yoga_flow` (Yoga) → `ballet_pose_04` (Ballett) → `ballet_pose_02` (Ballett) → `calisthenics_flow` (Gymnastik) → `eliza_squats` (Gymnastik) → `ls_sit_floor_05` (Entspannung) → `a2_ausdrucksgeste_12` (Gestik) → `dance_groove` (Tanz) → `disc_knock` (Zylinderinteraktion).
- **Tatsächlich beobachteter Ablauf (`acceptance_playlist.json`, 108 s):** alle 11 Ziele gespielt; Haltungsübergänge `a2_knien_02` (Stehen→Sitzen) und `a2_knien_08` (Sitzen→Stehen) mehrfach; Yoga→Ballett, Gymnastik→Entspannung; Pause 1,4 s + Fortsetzen; Auswahl während laufender Wiedergabe erweitert (12) und wieder entfernt (11), laufender Clip `yoga_flow` ohne Unterbrechung; Nächste/Vorherige um die Ballett-Posen (Index 3↔4) inkl. Rückkehr; `manualLoopAll` am Listenende gesetzt → automatischer Sprung von `disc_knock` (Index 10) zurück zu `stand` (Index 0); „Zurück zu Live“ beendet die Wiedergabe und Status wechselt tatsächlich zu „Automatischer Live-Modus“.
- **Checks:** 15/15 wahr (Playlist 11, alle Zielclips gesehen, Disk-Aktivität, beide Haltungsübergänge, Yoga→Ballett, Gymnastik→Entspannung, Pause/Resume, Auswahländerung während Wiedergabe, Next/Prev, Loop-Wrap, Rückkehr Live, 0 schwarze Frames Engine, 0 schwarze Frames Video, 0 Page-Fehler).
- **Video:** `docs/cylinder_v87/videos/playlist_11_categories.mp4` (nur Wiedergabeabschnitt, 108 s), Kontaktbogen `docs/cylinder_v87/acceptance/playlist_transition_sheet.jpg`, 22 Clip-/Übergangs-Screenshots.

## 6. Tests und Integration

- **Cylinder-Tests:** `tests/test_cylinder.py` **49/49 OK** (neu `CylinderV87Tests`: Always-Write-Mixer ohne NaN, alle Knochen-Reset, `_sanitizePose`, Retire-Crossfades, Manual-Queue-Zustandsmaschine/Controller-Isolation, Checkbox-UI/Online-Status-Verträge).
- **Gesamtsuite isolierte `VISIBLE_DATA`:** **526 Tests**, 523 bestanden, nur die **3 vorbestehenden datumsabhängigen `test_v80_quality`-Fehler** (unverändert).
- **Lokaler Produktionsprüfungslauf:** `verify_cylinder_v87_prod.py --base http://127.0.0.1:19460` → **61/61 Checks** (Checkbox-UI, Start/Pause/Resume/Stop/Next/Prev, Auswahländerung während Wiedergabe, Playlist speichern/laden/abspielen/löschen, Rückkehr Live, Private-Gating, Idle-Basis, Haar-Routing, Hörprobe).
- **Erhalten:** Alle v85/v86-Funktionen (Animationsbibliothek 134 Clips, Aktivitätslevel/Tagesrhythmus, Outfit-/Privatmodus, Sprache/Lippensync, Emotionen, Kalibrierung, Körperbehaarung v86, Tailscale) bleiben unverändert.

## 7. Deployment Spooky (`mateo-v87`)

- **Dateien:** 16 geänderte App/Web-Dateien (`app/config.py`, `app/cylinder.py`, `app/main.py`, `web/sw.js`, `web/index.html`, `web/static/index.html`, `web/app.js`, `web/static/app.js`, `web/static/cylinder/{cylinder.html,cylinder.js,cylinder_engine.js,cylinder_animations.glb,cylinder_animations.json,control.html,control.css,control.js}`) per Update-Zip `C:\Temp\v87-update.zip` (6,6 MB) übertragen; die 32 unveränderten v86-Hair-GLBs in `assets/avatar3d_v86/` blieben unangetastet. **48/48 Dateien SHA-256-verifiziert** (16 neu + 32 bestehende Assets). Backup `C:\Temp\backup-v86-before-v87` (app, web, data/config.json, data/secrets.json, data/cylinder.json).
- **Daten:** `config.json` `4F8460FA…`, `secrets.json` `8029FB15…`, `cylinder.json` `3E95D1A9…` byteidentisch erhalten (nach Tests aus Backup zurückgespielt).
- **Dienst:** `VisibleAI` Running, `/api/health` `status=ok`, `web_build=mateo-v87`, `/cylinder` und `/cylinder/control` 200; Produktions-Steuerungsbild `production_control.png`.
- **Produktionsprüfung:** `docs/cylinder_v87/production_verify.json` **61/61 Checks** (Build `mateo-v87`, Einzeloberfläche mit Checkbox-Liste/Queue/Play-Buttons, Checkbox-Auswahl ohne Autostart, Kategorieerhalt, Alle-auswählen/Reset, Start/Pause/Resume/Stop/Next/Prev, Status-Markierung, Auswahländerung während Wiedergabe, Playlist speichern/laden/abspielen/löschen, Rückkehr Live, Idle-Basis ohne Geh-Clips, Private-Gating, v86-Hair-Routing `hair=0` vs. v86, Hörprobe DE/ES, Outfit-/Avatarwechsel, keine Page-Fehler, Originalzustand wiederhergestellt).
- **Tailscale/HTTPS/WSS:** `docs/cylinder_v87/tailscale_access.json` **19/19 Checks** (HTTPS-Anzeige/Steuerung mit neuem Checkbox-UI/Katalog, Health `mateo-v87`, manuelle Wiedergabe/Pause/Resume/Stopp über HTTPS-Befehl synchron mit Anzeige-Client über WSS, Settings-Sync, WSS-Turn mit deterministischer Zeitfrage + Audio über HTTPS, Secure Context; Serve-Port 8443 tailnet-only, Ports 8444–8446 erhalten, kein Funnel, keine Schlüssel).

## 8. Grenzen

- Kein physisches Zylinderdisplay/iPhone/Smartphone; Headless-Edge/WebGL gegen lokale und Spooky-Produktion.
- Videoanalyse prüft Pixel/Helligkeit/Frameanzahl und in-Page Sichtbarkeit/NaN; eine subjektive ästhetische Bewertung jedes Übergangs bleibt beim Eigentümer (Kontaktbogen/Video liegen vor).
- Der 116-Clip-Live-Sweep prüft Sichtbarkeit/NaN über kurze Anspielzeit je Clip; die vollständige Wiedergabe/Übergänge wurden im 11-Clip-Abnahmelauf (108 s) und in den UI-/Offline-Tests geprüft.
- Vollständige visuelle/auditive Endabnahme durch den Eigentümer bleibt offen.
