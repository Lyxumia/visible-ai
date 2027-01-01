# Cylinder Edition – Abnahmeprotokoll (Build `mateo-v90`, 01.01.2027)

> **Aktueller Stand: v90.** Vollständiger v90-Bericht: **`docs/cylinder_v90/REPORT.md`**. v89-Bericht: `docs/cylinder_v89/REPORT.md`; v88-Bericht: `docs/cylinder_v88/REPORT.md`; v87-Bericht: `docs/cylinder_v87/REPORT.md`; v86-Bericht: `docs/cylinder_v86/REPORT.md`; v85-Bericht bleibt historische Negativreferenz. v84-, v83- und v82-Detailprotokolle bleiben darunter als historische Nachweise erhalten.

## v90 – Kurzübersicht (Build `mateo-v90`)

| Prüfung | Ergebnis | Nachweis |
|---|---|---|
| Wiedergabe ohne unbeabsichtigte Pausen | Automatische Gesprächspause aus `_updateManual` ist jetzt optionale Einstellung „Wiedergabe bei Gesprächen unterbrechen“ (Standard aus); Pausenauslöser-Diagnose (Auslöser, Zeit, Clip/Index, Log, Zähler) in Engine/Heartbeat/Server/UI; automatische Fortsetzung an gleicher Position; Einstellung aus setzt sofort fort; WS-Abbruch und veraltete Pause-Befehle stoppen nicht | `pause_behavior.json` 19/19, `playlist_30min.json` (1831,6 s kontinuierlich, 60 Einträge, 16 Gruppen, 4 Haltungen, 0 unbeabsichtigte Pausen, LoopClip, Mikro an/aus, 2 Loop-Wraps, 0 schwarze Frames), `conversation_during_playback.json` 9/9 (reales Gespräch während Wiedergabe auf Produktion/Tailscale) |
| Scheibeninteraktionen | Klopfen mit lockerer Faust (Knöchelkontakt bis 1 mm Abstand, keine Durchdringung), Hinausschauen (beide Augen in allen Posen-Frames frei, Hand über Augenbrauen, Handfläche unten, Ellenbogen seitlich, Vorbeugen/Knie/Gewicht), Wischen mit separatem 3D-Mikrofasertuch (4 Varianten, nur während Aktivität sichtbar, Kontakt zur gekrümmten Scheibe, keine Durchdringung) | `visual_acceptance.json` 35/35, `videos/disc_interactions.mp4` (46,8 s, 1171 Frames, 0 schwarz), `acceptance/disc_contact_sheet.jpg` |
| Übergänge | Letzte gültige Haltung als Crossfade-Quelle; Stehen→Stehen, Sitzen→Sitzen, Liegen→Liegen direkt; Sitzen↔Liegen über `a2lie_aufwachen_05`; Stehen↔Boden über `a2_knien_01`-Segmente und `a2_knien_02`; sanfte Rückkehr Live vom Boden; keine zentrale Rückkehr, keine abrupte Orientierungsrücksetzung, kein Modell-Reload, Bodenkontakt erhalten | `visual_acceptance.json`, `videos/transitions.mp4` (24,0 s, 601 Frames, 0 schwarz), `acceptance/transitions_contact_sheet.jpg` |
| Oberfläche | Neue Checkbox „Wiedergabe bei Gesprächen unterbrechen“ + Zeile „Pausenauslöser“ in Animationen; Interaktionsnamen (Faust, Hinausschauen, Mikrofasertuch) | `control_ui.png`, `production_control.png` |
| Tests / lokal | `tests/test_cylinder.py` 63/63; Gesamtsuite 540 Tests (537 bestanden, 3 vorbekannte datumsabhängige `test_v80_quality`-Altfehler); visuell 35/35, Pause-Verhalten 19/19, lokale Produktionsprüfung 77/77 | `visual_acceptance.json`, `pause_behavior.json`, `local_prod_verify.json` |
| Spooky/Tailscale | **48/48 Dateien SHA-256-verifiziert** (12 geändert), Dienst Running, Health `mateo-v90`, Backup `C:\Temp\backup-v89-before-v90`; Produktionsprüfung **77/77**, Tailscale/HTTPS/WSS **26/26**, praktische Live↔Manuell-Abnahme über Tailscale **15/15**; Daten `config.json`/`secrets.json`/`cylinder.json` byteidentisch erhalten, `cylinder_mode.json` entfernt | `production_verify.json`, `tailscale_access.json`, `tailscale_live_mode.json`, `deployment_spooky.json` |
| Grenzen | Kein physisches Display/iPhone; Headless-Edge/WebGL; 30,5-min-Playlist lokal isoliert (nicht auf Spooky-Celeron) gefahren; visuelle/gerätebezogene Endabnahme durch Eigentümer offen | `docs/cylinder_v90/REPORT.md` |

---

## v89 – Kurzübersicht (Build `mateo-v89`)

| Prüfung | Ergebnis | Nachweis |
|---|---|---|
| Reproduktion / Ursache | Zurück-zu-Live war offline deaktiviert (Modus nur aus Heartbeat abgeleitet), Wunsch nicht serverseitig gespeichert, 5-s-Timeout/Hidden-Heartbeat und fehlender Revisionsschutz | `docs/cylinder_v89/REPORT.md` |
| Betriebsmodus serverseitig | Persistenter `desired_mode` + Revision (`data/cylinder_mode.json`), unabhängig von Anzeigeverbindung; `manual_auto` speichert Live auch bei `delivered:0`; veraltete manuelle Befehle werden serverseitig verworfen | `live_mode_test.json` 13/13, Tests 58/58 |
| Zurück zu Live | Immer auswählbar; beendet manuelle Wiedergabe/Pause/Pending/Overrides, hebt Activity-Sperre auf, startet automatische Aktivitäten unmittelbar; kein Modell-Reload; Auswahl/Playlists bleiben | `live_mode_test.json` (5× Wechsel, pausiert→live, Playlist-Ende→live, offline vorgemerkt→Reconnect live) |
| Verbindung/Status | Heartbeat ohne Hidden-Sperre, Reconnect bei Sichtbarkeit/Fokus/Pageshow/Online, 12-s-Timeout; klare Zustände Live aktiv / Manuelle Wiedergabe aktiv/pausiert/beendet / Verbindung wird wiederhergestellt / Live vorgemerkt | `live_mode_test.json`, `production_verify.json` 69/69 |
| Spooky/Tailscale | **48/48 Dateien SHA-256-verifiziert** (13 neu + unveränderte v86-Haare/Animationen/Rig), Dienst Running, Health `mateo-v89`, Backup `C:\Temp\backup-v88-before-v89`; Produktionsprüfung **69/69**, Tailscale/HTTPS/WSS **22/22**, praktische Live↔Manuell-Abnahme über Tailscale **13/13**; `config.json`/`secrets.json`/`cylinder.json` byteidentisch erhalten | `production_verify.json`, `tailscale_access.json`, `tailscale_live_mode.json`, `deployment_spooky.json` |
| Grenzen | Kein physisches Display/iPhone; Headless-Edge/WebGL; OS-Suspend pausiert Anzeige weiterhin ehrlich | `docs/cylinder_v89/REPORT.md` |

---

## v88 – Kurzübersicht (Build `mateo-v88`, 01.01.2027)

## v88 – Kurzübersicht (Build `mateo-v88`)

| Prüfung | Ergebnis | Nachweis |
|---|---|---|
| Tatsächliche Wiedergabe / Ursachen | Offline-/Ladefall-Befehl wurde still verworfen, `fetch keepalive`-Heartbeat fiel in Chromium reproduzierbar aus (Status/ACK veraltet, Buttons gesperrt), globale Einzel-Runtime vermischte Anzeige-Sitzungen; behoben durch Pending+ACK, normales Heartbeat-Fetch + Beacon-Fallback, Session-Runtime pro `clientId` + Zielsteuerung, Cache-/SW-Busting | `docs/cylinder_v88/REPORT.md`, `sync_test.json` 12/12 |
| Betriebsmodi | Live/Manuell strikt getrennt; Start pausiert Live automatisch, Engine-Bestätigung vor „läuft“; Stopp bleibt Manuell-Ruhehaltung bis „Zurück zu Live“; Gespräch pausiert/fortsetzt; Level/Rhythmus/Gesten ohne Reset | `ui_test.json` 44/44, `acceptance_playlist.json` 18/18 |
| Oberfläche | Vier Tabs (Übersicht, Animationen, Sprache, Einstellungen), eine Statusleiste + ACK-Zeile, „Zylinderanzeige öffnen“, Checkbox-/Playlist-/Steuerungsfluss, Fortschritt, mobil 390×844 ohne Überlauf | `control_ui_desktop.png`, `control_ui_mobile.png`, `overview_mobile.png` |
| Bibliothek | 146 Clips (+12 Posen, +3 Ballett, +3 Gestik, Privat 18→12 vielfältig); neue Kategorie Posen & Entspannung mit Liegen, Armen hinter dem Kopf, Kopf-/Seitlagen, lässigen/selbstbewussten Präsentations- und spielerischen Gesten | `clip_frame_audit.json`: 146 Clips/428 Renderings, 0 außerhalb Rahmen, 0 NaN, 0 dunkel; `visual_audit/` |
| Outfit-Live | Posen für Sport/Basis/Nude mit fairer Rotation; private nur Nude; Level-Fit; keine Wiederholung auffällig; 18/18 Checks, 13.150 Live-Frames 0 schwarz/NaN | `outfit_activities.json`, `acceptance/live_sport_poses_presentation.png` |
| 12-Clip-Abnahme | 12 Animationen/8 Kategorien, 125,6 s, Stehen↔Sitzen↔Liegen, Arme hinter Kopf, Yoga→Ballett, Gymnastik→Entspannung, Pause/Resume, Auswahländerung, Next/Prev, Loop-Wrap, Stopp-Ruhehaltung, Rückkehr Live + Live-Aktivität; **18/18**, 7.804 Engine-Frames + 3.163 Videoframes 0 schwarz/NaN | `acceptance_playlist.json`, `videos/playlist_12_poses_categories.mp4`, `acceptance/playlist_transition_sheet.jpg` |
| Tests / lokal | `tests/test_cylinder.py` 54/54; Gesamtsuite 531 (528 bestanden, 3 vorbekannte datumsabhängige Altfehler); UI 44/44; Sync 12/12; lokale Produktionsprüfung 66/66 | `ui_test.json`, `sync_test.json` |
| Deployment Spooky | **49/49 Dateien SHA-256-verifiziert** (17 neu + 32 unveränderte v86-Haare), Dienst Running, Health `mateo-v88`, Backup `C:\Temp\backup-v87-before-v88`, Produktionsprüfung **66/66**, Tailscale/HTTPS/WSS **22/22**, `config.json`/`secrets.json`/`cylinder.json` byteidentisch erhalten | `production_verify.json`, `tailscale_access.json`, `deployment_spooky.json` |
| Grenzen | Kein physisches Zylinderdisplay/iPhone; Headless-Edge/WebGL; private Basis-/Nude-Posen ohne versionierte Nackt-Screenshots geprüft; visuelle Endabnahme durch Eigentümer offen | `docs/cylinder_v88/REPORT.md` |

---

## v87 – Kurzübersicht (Build `mateo-v87`, 01.01.2027)

## v87 – Kurzübersicht (Build `mateo-v87`)

| Prüfung | Ergebnis | Nachweis |
|---|---|---|
| Bildausfälle | Ursache reproduziert: NaN in PropertyMixer-Vergleichsslots bei Teil-Track-Clips/Crossfades (ls_sit_floor_05 332, ls_looks_03 403 schwarze Frames, headWorld NaN); Fix Always-Write-Bindings ohne NaN, voller Knochen-/Positions-Reset, `_sanitizePose`, direkte Crossfades, Aktions-Retirement; 116-Clip-Live-Sweep 0 schwarze Frames/0 NaN | `docs/cylinder_v87/REPORT.md`, `all_clips_live_sweep.json` |
| Wiedergabeliste | Eindeutige Zustandsmaschine: Start/Pause/Resume/Stop/Prev/Next/Auto-Advance/Loop/Live; Änderung der Auswahl während Wiedergabe unterbricht nicht; Entfernen des laufenden Eintrags wechselt sauber; Activity Controller überschreibt manuell nicht | `acceptance_playlist.json`, `tests/test_cylinder.py` 49/49 |
| UI mit Kontrollkästchen | Eine Oberfläche: 1 Kategorie · 2 Checkbox-Liste (sofortiges Hinzufügen/Entfernen, Kategorieerhalt, Alle auswählen, Zurücksetzen, keine Duplikate) · 3 Wiedergabeliste (↑/↓/✕, aktuelle Animation markiert) · 4 Steuerung; Screenshots Desktop/Mobil | `control_ui_desktop.png`, `control_ui_mobile.png`, lokaler UI-Test 38/38 |
| Synchronisation | Echtzeit-Heartbeat nach jedem Befehl, `online`-Status (8 s), kein Fehl-„läuft“ ohne Anzeige, Pending-Schutz gegen alte Heartbeats, Reconnect-Test 5/5 | lokaler Offline-Test, `tailscale_access.json` 19/19 |
| 11-Clip-Abnahme | 11 Animationen/8 Kategorien, 108 s: alle Ziele, Stehen↔Sitzen, Yoga→Ballett, Gymnastik→Entspannung, Pause/Resume, Next/Prev, Auswahländerung, Loop-Wrap auf Index 0, Rückkehr Live; **15/15 Checks**, 6.759 Engine-Frames und 2.726 Videoframes **0 schwarz/fehlend**, 0 NaN | `acceptance_playlist.json`, `videos/playlist_11_categories.mp4`, `acceptance/playlist_transition_sheet.jpg` |
| Tests | `tests/test_cylinder.py` **49/49 OK**; Gesamtsuite **526 Tests**, 523 bestanden, 3 vorbestehende datumsabhängige `test_v80_quality`-Fehler | `tests/test_cylinder.py` |
| Deployment Spooky | 48/48 Dateien SHA-256-verifiziert (16 geänderte App/Web + 32 unveränderte v86-Haare), Dienst Running, `/api/health` `mateo-v87`, Produktionsprüfung **61/61**, Tailscale/HTTPS/WSS **19/19**; `config.json` `4F8460FA…`, `secrets.json` `8029FB15…`, `cylinder.json` `3E95D1A9…` byteidentisch erhalten | `production_verify.json`, `tailscale_access.json`, `deployment_spooky.json` |
| Grenzen | Kein physisches Zylinderdisplay/iPhone; Headless-Edge/WebGL; subjektive Übergangsbewertung anhand Video/Kontaktbogen offen | `docs/cylinder_v87/REPORT.md` |

---

## v86 – Kurzübersicht (Build `mateo-v86`, 01.01.2027)

## v86 – Kurzübersicht (Build `mateo-v86`)

| Prüfung | Ergebnis | Nachweis |
|---|---|---|
| Sofort-Wiederherstellung | v85-Hair-Routing sofort entfernt, `assets/avatar3d_v85` aus Produktivpfad nach `C:\Temp\removed-v85-hair-assets`; Originalmodell wieder 8.416.600 Bytes | `deployment_spooky.json`, `app/main.py` |
| Natürliche Behaarung v86 | 32 GLBs (8 Avatare × 4 Outfits) in `assets/avatar3d_v86/`, Originaltexturen erhalten; anatomische Dichtefelder/Wuchsrichtungen, 3.228–5.096 Strähnen (Nude), individuelle Farbe, Schultern/Oberarme sehr sparsam, Achseln ohne Texturbemalung (3D-Haare erhalten), Füße/Zehen dezent; 153 Vorher/Nachher-/Detailbilder | `docs/cylinder_v86/hair_visual/`, `hair_generation_stats.json`, `tools/enhance_avatar_hair_v86.py` |
| Bewegungsanatomie | three.js-Konstant-Track-Verlust behoben (`_forceMixerWrite`), v85-Gelenkclamps/Auto-IK deaktiviert, Kontakt-IK-Seite/Handorientierung korrigiert, natürliche Grundhaltung für alle 8 Avatare, Idle ohne Geh-Clips; Vorher/Nachher unter identischen Bedingungen + Videos | `docs/cylinder_v86/movement_visual/`, `videos/`, `REPORT.md` |
| Bibliotheksprüfung | alle 149 v85-Clips metrisch/visuell geprüft; 15 nicht geeignete entfernt (8 Ballett-Kontorsionen, 2 Tanz, 2 unsichtbare Stühle, 3 Gesten) → **134 Clips** (116 automatisch, 18 privat); Originalarchive unangetastet; Audit max. Penetration 0,028 m | `anatomy_audit.json`, `clip_decisions.json`, `clip_audit/` (23 Sheets) |
| Tests | `tests/test_cylinder.py` **45/45 OK**; Gesamtsuite **522 Tests**, 519 bestanden, 3 vorbestehende datumsabhängige `test_v80_quality`-Fehler; lokaler Live-Integrationstest ok | `tests/test_cylinder.py`, `REPORT.md` |
| Deployment Spooky | **48/48 Dateien SHA-256-verifiziert**, Dienst Running, `/api/health` `mateo-v86`, Produktions-UI **52/52 Checks**, Tailscale/HTTPS/WSS **19/19**; `config.json` `4F8460FA…`, `secrets.json` `8029FB15…`, `cylinder.json` `3E95D1A9…` byteidentisch erhalten | `production_verify.json`, `tailscale_access.json`, `deployment_spooky.json` |
| Grenzen | Kein physisches Zylinderdisplay/iPhone; Headless-Edge/WebGL; Haarergänzung texturbasiert/subtil (plus bestehende 3D-Achselhaare); visuelle/auditive Endabnahme durch Eigentümer offen | `docs/cylinder_v86/REPORT.md` |

---

## v85 – Kurzübersicht (Build `mateo-v85`, 31.12.2026) – historisch, Hautdarstellung in v86 zurückgenommen

## v85 – Kurzübersicht (Build `mateo-v85`)

| Prüfung | Ergebnis | Nachweis |
|---|---|---|
| Archivierung v84 | Git-Tag `v84-archive` (`ecb73e6`), Bundle/Tar unter `../Visible AI Archive/v84-cylinder-edition-backup/`, Spooky-Backup `C:\Temp\backup-v84-before-v85` | `docs/cylinder_v85/deployment_spooky.json` |
| Animationspaket/Manuell | **149 Clips (19,6 MB)**; Kategorien Alltag, Gestik & Emotionen, Zylinderinteraktionen, Entspannung, Yoga (5), Ballett (10), Gymnastik (4), Tanz (5), Privat (20); Warteschlange/Playlists (max. 20×60), Pause/Fortsetzen/Stopp/Zurück/Weiter/Loop/Auto, Übergänge `a2_knien_02/08`; lokale UI **24/24**, API **11/11** | `docs/cylinder_v85/REPORT.md`, `docs/cylinder_v85/videos/` |
| Private Gating | Private Clips nur bei Privatmodus + Nude; server-/clientseitig, laufender Clip stoppt und Einträge werden bei Entzug entfernt; im Normalfall ausgeblendet/gesperrt | `tests/test_cylinder.py`, `production_verify.json` |
| Anatomie | Audit 149 Clips: vorher 7 Clips >1,5 cm (max 0,054 m), nachher 5 (max 0,040 m), 5 korrigiert; **120 automatisch zugelassen, 29 ausgeschlossen** (9 nicht-private + 20 private) | `docs/cylinder_v85/anatomy_audit.json` |
| Körperbehaarung | 8 Avatare × 4 Outfits = **32 v85-GLBs** (161 MB) in `assets/avatar3d_v85/`, Originale unverändert; individuelle Haarfarbe, 19,6k–41k einzelne Strähnen/GLB, Hautmaskierung gegen Kleidung, Regionen Brust/Bauch/Arme/Achseln/Hände/Beine/Füße/Zehen; `?cylinder=1` routet v85, `hair=0` Original; 128 Vorher-Nachher-/Detailbilder | `docs/cylinder_v85/hair_generation_stats.json`, `hair_visual/` |
| Videos/Visuell | 4 echte MP4 (Yoga 9 s, Ballett-Pose 8 s, Gymnastik 9 s, Playlist-Übergänge 24 s) + Zustandsverläufe; Sichtprüfung neuer Clips | `docs/cylinder_v85/videos/`, `visual_audit/` |
| Tests | `tests/test_cylinder.py` **42/42 OK**; Gesamtsuite **519 Tests**, 516 bestanden, 3 vorbestehende datumsabhängige `test_v80_quality`-Fehler | `tests/test_cylinder.py` |
| Deployment Spooky | **48/48 Dateien SHA-256-verifiziert** (16 App/Web + 32 Hair-GLBs), Dienst Running, `/api/health` `mateo-v85`, Produktions-UI **49/49 Checks**; `config.json` `4F8460FA…`, `secrets.json` `8029FB15…`, `cylinder.json` `3E95D1A9…` byteidentisch erhalten | `docs/cylinder_v85/production_verify.json`, `deployment_spooky.json` |
| Tailscale-Sync | **18/18 Checks**: HTTPS Anzeige/Steuerung/Katalog, manuelle Wiedergabe/Pause/Resume/Stopp über HTTPS-Befehl synchron mit Anzeige-Client über WSS, Settings-Sync, WSS-Turn + Audio, Secure Context; Ports 8444–8446/kein Funnel unverändert | `docs/cylinder_v85/tailscale_access.json` |
| 60 Minuten | **3594,0 s**, 357 Proben, FPS 60 (Min 58/Max 62), 4 Level à 15 min, 18 Aktivitäten/12 Gruppen, 4 Posturen, Kontakte knock/peek/wipe, Stage ≤0,16 m, Penetration 0, Fußkontakt 0, 788 Blinks, Heap 33 MB (Max 141), 0 Page-Fehler/Barge-ins/Underruns; 3 manuelle Phasen (56 Proben, Yoga/Ballett/Gymnastik/Crossleg, LoopAll+LoopClip, Pause/Resume, Next-Indexwechsel, Prev-Befehle, Auto-Rückkehr 3/3); 2 echte Zeitfragen 1,19 s/1,85 s | `docs/cylinder_v85/long_60min.json`, `long60/` |
| Grenzen | Kein physisches Zylinderdisplay/iPhone; Headless-Edge/WebGL; Groq-Tageskontingent fast erschöpft (kein neuer 30er-Produktionslauf); Haarverbesserung texturbasiert; visuelle/auditive Endabnahme offen | `docs/cylinder_v85/REPORT.md` |

---

## v84 – Kurzübersicht (Build `mateo-v84`, 31.12.2026)

> Historischer Nachweis. Vollständiger v84-Bericht: **`docs/cylinder_v84/REPORT.md`**.

## v84 – Kurzübersicht (Build `mateo-v84`)

| Prüfung | Ergebnis | Nachweis |
|---|---|---|
| Archivierung v83 | Git-Tag `v83-archive` (`56afd7a`), Bundle/Tar unter `../Visible AI Archive/v83-cylinder-edition-backup/`, Spooky-Backups | `docs/cylinder_v84/deployment_spooky.json` |
| Animationsarchiv | 696 Clips aus 6 Paketen inventarisiert/klassifiziert; 127 kuratierte Clips (15,2 MB, 15 Gruppen) inkl. Sitzen/Liegen/Knien/Hocke, Selfcare, Tanz/Fitness, Social, 8 private ruhige Posen; 9 visuelle Kontaktbögen | `docs/cylinder_v84/animation_inventory.json`, `visual_audit/` |
| Bewegung & Scheibe | Kontrollierter Bereich 0,33 m; Drehungen 45/90/180/360°, kleine Schritte, Umsehen; Bodenkontakt für alle Posturen; Disc-IK (Klopfen/Wischen/Anlegen/Hinausschauen), max. Penetration ≤0,00 m im Audit (Video +0,004 m), Stage ≤0,16 m | `activity_audit/`, `videos/` |
| Activity Controller | 24 Aktivitäten, Sequenzen, Ruhephasen, Gesprächsunterbrechung + Rückkehr, keine Wiederholungsschleifen; Level Nacht/Ruhig/Normal/Lebhaft + Tagesrhythmus (4 Slots, manueller Override), persistent, UI | `tests/test_cylinder.py`, `production_verify.json` 28/28 |
| Private Gating | `private_rest` nur bei Privatmodus + Nude; sofortiger Abbruch bei Privatmodus aus oder Outfitwechsel; im Normalfall gesperrt | `test_v84_cfg`, `production_verify.json` |
| Sprachunterbrechungen | Ursachen reproduziert (Satz-Splits, 0,88 s Pausen, Fake-Mikrofon-Barge-in); satzweise Chunks, Pausenkompression, Echo-Barge-in-Schwelle; danach keine Satz-Splits, interne Pausen max. 0,29 s, kein Fehl-Barge-in | `audio_probe_*`, `barge_probe_*`, `speech_30_local.json` |
| 30 Interaktionen | Lokal **30/30**, Median erster Ton 1,24 s/p95 1,77 s, max. Kiefer 6,0°, 60 FPS, keine Barge-ins/Underruns | `docs/cylinder_v84/speech_30_local.json` |
| Videos | 8 repräsentative MP4 + Kontaktbögen (4 Level + Turn-/Disc-/Sit-Rest-/Private-Sequenz), alle Checks true | `docs/cylinder_v84/videos/videos_report.json` |
| Tests | `tests/test_cylinder.py` **35/35**; Gesamtsuite 512 Tests, 3 vorbestehende datumsabhängige `test_v80_quality`-Fehler | `tests/test_cylinder.py` |
| Deployment Spooky | 17/17 Dateien SHA-256-verifiziert, Dienst Running, `/api/health` `mateo-v84`, Produktions-UI **28/28 Checks**; `config.json`/`secrets.json` byteidentisch, `cylinder.json` Originalstand | `docs/cylinder_v84/production_verify.json`, `deployment_spooky.json` |
| 60 Minuten | **3590,3 s**, 357 Proben, FPS 60 (Min 58/Max 62), 4 Level à 15 min, 19 Aktivitäten/12 Gruppen, 4 Posturen, Kontakte peek/place, Stage ≤0,16 m, Penetration 0, Fußkontakt 0, 784 Blinks, Heap 42 MB, 0 Page-Fehler, 0 Barge-ins, 2 echte Zeitfragen 1,24 s/0,96 s; 1 extern verursachter Underrun bei 57:02 (Level-/Begrüßungsereignis) | `docs/cylinder_v84/long_60min.json` |
| Tailscale-Fernzugriff | Bestehende Serve-Konfiguration 8443 (tailnet only, kein Funnel, Ports 8444–8446 erhalten); HTTPS-Anzeige/Steuerung/Health 200 mit gültigem Zertifikat, WSS-Turn „Es ist 17:05 Uhr.“ + Audio 77 KB, Settings-Sync, keine Schlüssel; Safari-Mikro-Geste/Online-Reconnect ergänzt | `docs/cylinder_v84/tailscale_access.json`, `REPORT.md` Abschnitt 10 |
| Grenzen | Kein physisches Zylinderdisplay/iPhone; Headless-Edge/WebGL; Groq-Smart-Tageskontingent für erneuten 30er-Produktionslauf erschöpft (`production_speech_quota_note.json`), lokaler 30/30-Lauf vollständig; auditive Endabnahme offen | `docs/cylinder_v84/REPORT.md` |

---

## v83 – Detailprotokoll (Build `mateo-v83`, 31.12.2026)

> **Aktueller Stand: v83.** Der vollständige v83-Bericht mit allen Messwerten, Videos, Hörproben und Grenzen steht in **`docs/cylinder_v83/REPORT.md`**. Das v82-Detailprotokoll bleibt darunter als historischer Nachweis erhalten.

## v83 – Kurzübersicht (Build `mateo-v83`)

| Prüfung | Ergebnis | Nachweis |
|---|---|---|
| Archivierung v82 | Git-Tag `v82-archive` (`d79611b`) gepusht; Bundle/Tar unter `../Visible AI Archive/v82-cylinder-edition-backup/`; Spooky-Backups vorhanden | `docs/cylinder_v83/deployment_spooky.json` |
| Lippensynchronisation | Neuer Viseme-Controller (14 Viseme, Lippenöffnung/-schluss/-rundung/-breite, bilabialer Verschluss, Co-Artikulation, Kiefer ≤ 7,2°); 4 echte Videos DE/ES mit Audio + Kontaktbögen; Sichtprüfung ok; 30 Interaktionen max. Kiefer 6,0° | `docs/cylinder_v83/lipsync/`, `docs/cylinder_v83/REPORT.md` |
| Stimmenvergleich | 5 lokale Konfigurationen × 5 Kategorien, echte WAVs + ASR: lokal Median 0,000 WER (Standard) vs. 0,111 klassisch; Spooky Standard 1,34 s Median, high 8–25 s (ungeeignet); Standard `thorsten-medium` (v83-Prosodie) + `sharvard` | `docs/cylinder_v83/voice_benchmark*.json`, `voice_samples*/` |
| Hörprobe in Steuerung | `POST /api/cylinder/voice/preview` + UI-Auswahl (5 Kategorien) + Audio-Player; lokal & Produktion abgespielt | `production_verify.json`, `tests/test_cylinder.py` |
| Privatmodus | Schalter + Status, persistiert, WS `set_private`-Sync, Basis/Nude nur privat, Modell-Endpunkt 403 ohne Privatmodus, bei Avatarwechsel konsistent | `production_verify.json` 24/24 |
| Outfits | Alltag/Sport/Basis/Nude pro Avatar persistiert; Outfitwechsel während SPEAKING sofort (~173 ms), gleiche Engine, Kamera unverändert, Turn läuft zu Ende | `REPORT.md`, `production_verify.json` |
| Persistenz | Privatmodus + Outfits + Stimmen über Neustart erhalten (isolierter lokaler Server) | `REPORT.md` |
| Tests | `tests/test_cylinder.py` **29/29 OK**; Gesamtsuite 506 Tests, 3 vorbestehende datumsabhängige `test_v80_quality`-Fehler; lokaler Zustandstest 13/13 | `tests/test_cylinder.py`, `docs/cylinder_v83/cylinder_local_state.json` |
| 30 Interaktionen | Lokal 30/30 (Median 1,30 s, p95 1,70 s, 60 FPS); Produktion 29/30 + Retry erfolgreich (1,73 s) → 30/30, Median 1,67 s, p95 2,48 s, 60 FPS | `docs/cylinder_v83/speech_30_local.json`, `speech_30_production.json`, `production_retry_3.json` |
| Deployment Spooky | 16/16 Dateien SHA-256-verifiziert, Dienst Running, `/api/health` `mateo-v83`, Routen 200; `data/config.json` `51D0B21E…` und `secrets.json` `8029FB15…` byteidentisch, `cylinder.json` auf Originalstand | `docs/cylinder_v83/deployment_spooky.json`, `final_manifest.json` |
| Grenzen | Kein physisches Zylinderdisplay/iPhone; auditive Endabnahme der Stimmen durch Eigentümer offen; Headless-Edge/WebGL-Emulation | `docs/cylinder_v83/REPORT.md` |

---

## v82 – Detailprotokoll (archiviert, Build `mateo-v82`, 31.12.2026)

Alle Ergebnisse stammen aus tatsächlichen Läufen mit isolierter `VISIBLE_DATA` bzw. ausdrücklich gegen die live deployte Spooky-Produktion. Keine erfundenen Abnahmen; physisches Zylinderdisplay und iPhone 13 wurden in diesem Lauf **nicht** physisch geprüft (Geräteprüfung für den Benutzer vorbereitet, siehe Abschnitt 12).

## 1. Archivierung und Deployment

| Prüfung | Ergebnis | Nachweis |
|---|---|---|
| v81 vollständig archiviert | Git-Tag `v81-archive` (`a80498a`), Bundle + Worktree-Tar außerhalb des Repos, Spooky-Backup `C:\Temp\backup-v81-cylinder-edition-20261231` | `../Visible AI Archive/v81-cylinder-edition-backup/RESTORE.md` |
| Spooky-Rollout | 23 Laufzeitdateien (inkl. Nachträge), final `VERIFY total=23 ok=23 bad=0`, Dienst `VisibleAI` Running | `docs/cylinder_deployment_spooky.json`, `docs/cylinder_final_manifest.json` |
| Bestehende Anwendung erhalten | `/` und `/admin` liefern 200; Originalkonfiguration `data/config.json` (aktiver Avatar `jannik`, Emotionseinstellungen, Avatar-Stimmen, Secrets) blieb unverändert erhalten; keine Änderung an `data/config.json` (SHA-256 byteidentisch `51D0B21E…` zum v81-Backup), Secrets-Hash unverändert `8029FB15…` | Deployment-Protokoll |
| Keine Schlüsselsperren | Alle neuen Endpunkte nutzen die bestehende Privatnetz-Autorisierung (`require_device_or_admin`); keine Token-/Passwortmaske | `tests/test_cylinder.py` |
| Neue Build-Version | `mateo-v82`, SW `mateo-v82`, PWA `start_url=/cylinder`, Admin-Link auf `/cylinder/control` | `/api/health`, `tests/test_cylinder.py` |

## 2. Automatisierte Tests

- **Neue Vertragstests:** `.venv/bin/python -m unittest tests.test_cylinder` → **21/21 OK** (Konfiguration/Kalibrierung/Clamping, 8 echte Avatare, Unabhängigkeit von der Wohnungsengine, 5 Ebenen, Zustandsmaschine, 13 Emotionen, Gesten, Spontanverhalten, Kalibrierung, Mikrofon/Barge-in, keine Debug-Elemente, getrennte Steueroberfläche, Server-Isolation, Katalog, Build/Start).
- **Bestehende Suite mit isolierter `VISIBLE_DATA`:** 497 Tests; nach Anpassung der Build-/Import-Vertragstests blieben 3 zeitabhängige Alt-Tests in `test_v80_quality` rot, weil sie mit festem Datum `2026-12-23` arbeiten und `apartment.load_state()` Zustände älter als 12 h verwirft (am 31.12.2026 also > 8 Tage alt). Diese Fehler stehen nicht mit der Cylinder Edition in Zusammenhang (Wohnungszustand unverändert) und sind als vorbestehende, datumsabhängige Testgrenze dokumentiert.
- **Syntax/Kopien:** `node --check` für alle Cylinder-Skripte, `py_compile` für geänderte Servermodule, Root-/Static-Kopien (`app.js`, `index.html`, `admin.html`) synchron.

## 3. Kaltstart und Animationscontroller

| Prüfung | Ergebnis |
|---|---|
| Grundanimation unmittelbar nach Avatar-Laden | `CylinderEngine` startet prozedurale Atmung/Mikrobewegung sofort mit dem ersten Frame; Clip-Map (`44` Clips) startet ohne Wartezeit auf Netzwerk/LLM. Produktions-Kaltstart bis Modell + Clip-Map: **5,87 s** (Headless Edge über Tailscale, 8,4 MB GLB); danach 60 FPS. |
| Unabhängigkeit von LLM/Netz/Interaktion | Engine enthält keinen WebSocket-/LLM-Code; bei erzwungenem WS-Close liefen Frames/Motion weiter (`rendered` 400→731, `motion` 0,0275 m/s, 60 FPS) und die Verbindung stellte sich automatisch wieder her (`1,8 s` erster Ton nach Reconnect). |
| Kein Einfrieren bei Gesprächspause | 60-Minuten-Lauf siehe Abschnitt 9; durchgehend `motion > 0`, Gesten/Blinzeln/Clipwechsel im Leerlauf. |
| Konfliktfreie Ebenen | Ruhe-Reset der prozeduralen Knochen vor jedem Mixer-Update; Quaternion-Aufschaukeln behoben (früherer Fehlerbild-Screenshot verworfen). |

## 4. Darstellung, Avatare, Fußposition

- **8/8 Avatare** vollständig geladen und sichtbar (Produktion, `docs/cylinder_production_visual.json`, Kontaktbogen `docs/cylinder_production_avatars.jpg`): mateo_busch, mark_phillips, colten_derozen, anton_drieger, jannik_schumann, ian_francis, johnny_schwarz, matthias_schweighoefer. Jeder Wechsel 1,2–1,7 s, 60 FPS, 4 Draw Calls, 6 Texturen; **12 aufeinanderfolgende Wechsel** ohne Speicherleck (Heap ~53–96 MB, Texturen konstant 6, alte ImageBitmaps/Skelett-Texturen freigegeben).
- **Füße/Standort:** alle 8 Avatare `footY = 0`, `rootDrift = 0`, `feetGrounded = true`; Clip-Audit über **44 Clips × 4 Phasen**: Root-Drift **0,000 m**, Bodenfehler **0,000 m**, max. einseitige Fußentlastung **0,018 m** (natürliche Fersenentlastung bei Stand-Gesten), sonst 0,000 m (`docs/cylinder_clip_audit.json`).
- **Kamera/Hintergrund:** fest, keine Fahrten, schwarzer Hintergrund (`#000000`), Ganzkörper inkl. Füße im Bild; keine Debug-/UI-Elemente im Normalbetrieb (Untertitel/Kalibrierrahmen nur opt-in).
- **Kalibrierung:** über `/cylinder/control` geändert (Skalierung 1,15, Offset X 0,1/Y −0,05, FOV 32°), in `data/cylinder.json` persistiert und von der Anzeige automatisch übernommen; Zurücksetzen auf Standard geprüft.

## 5. Gesten, Emotionen, Zustandsmaschine

- **Grundgesten visuell geprüft** (Produktionsscreenshots `docs/cylinder_production_gestures.jpg`): Nicken, Kopfschütteln, Schulterzucken, Hände in die Hüften, Strecken, Winken/Begrüßen, Hände zusammenführen, Arme verschränken, Nachdenken, Lachen, Ausdrucksgesten, traurig/genervt/verärgert/überrascht. Entfernt: `arms_behind_head` (sitzend), `a2_flirtgruss_01` (Fußhub 0,21 m), `a2_emotion_01` (Fußhub > 2 cm).
- **13 Emotionen** implementiert und in Produktion gerendert (`docs/cylinder_production_emotions.jpg`); Übergänge geglättet. Ehrliche Einschränkung: Gesichtsausdrücke sind bei starkem Bart-/Haarbereich teils dezent (besonders Lächeln/Verlegen), während Brauen, Lider, Blick, Kopfhaltung und Gestik deutlich reagieren.
- **Zustandsmaschine:** lokaler Isolationslauf `docs/cylinder_local_state.json` → **OK**, alle sieben Zustände tatsächlich beobachtet: `SPEAKING → REACTING → IDLE → THINKING → SPEAKING → IDLE → ATTENTIVE → LISTENING → IDLE → RESTING → IDLE`; sofortige Reaktion auf Spracheinsatz (`ATTENTIVE` 68 ms, `LISTENING` 258 ms), Ruhemodus nach 45 s Konfiguration (44,5 s nach Interaktion), Aufwachen 63 ms, Füße geerdet, 60 FPS, keine Seitenfehler.
- **Lippensynchronisation:** aus der echten Audio-Timeline (Server-Visem-Timelines, AudioContext-Startzeit); im 30er-Lauf bei allen auswertbaren Turns Mundöffnung > 0,5 nachgewiesen, sichtbare Sprechgestik.

## 6. 30 Sprachinteraktionen (Produktion Spooky)

`docs/cylinder_speech_30.json` (Groq Smart + Piper `thorsten-medium`, echte Produktions-URL, Headless Edge 800×1280):

- **30/30 Antworten** von Sprecher **Mateo** (nicht Jannik), alle Turns abgeschlossen, 0 Seitenfehler, 126 TTS-Chunks (max. 9 bei langer Antwort), Füße/Standort in allen Proben geerdet (`footY 0`, `drift 0`).
- **Erster hörbarer Ton (erster Chunk geplant/gespielt):** Median **1,73 s**, p95 **2,06 s**, Min **1,31 s**, Max **2,65 s** → Ziel „möglichst innerhalb von 2 Sekunden“ im Median/p95 erreicht; zwei Ausreißer über 2 s (2,65 s Spanisch, 2,05 s). (Gemessen ab Steuerbefehl bis erster `SPEAKING`-Chunk; Audio-Dekodierung + 60 ms Startvorlauf bereits enthalten.)
- **Emotionale Reaktionen:** 7 Emotionswechsel im Turn (u. a. interessiert→überrascht, →traurig, →interessiert) und **8 REACTING-Phasen**; Spanisch-Antwort auf spanische Frage korrekt.
- **Weltkontext:** Wohnungs-/Bewohnerblock wird in Zylinder-Sessions nicht in den Prompt aufgenommen; einziger Treffer im automatischen Wortfilter war „Küchentisch“ in einer freien Erzählung (Persona-Vorliebe Kochen, kein Wohnungszustand). Daraufhin wurde eine stabile Zylinder-Kontextregel („keine Wohnung, Räume, Möbel, Mitbewohner erfinden“) ergänzt und in Produktion nachgetestet.
- **Grenze:** kein akustischer Mikrofon-/Lautsprechertest; Spracheingaben waren Text-Kommandos über die Steuerung, Mikrofonpfad separat mit Fake-Gerät geprüft.
- **Wiederholung auf isoliertem Lokalserver mit finalem Client/Server-Stand (`docs/cylinder_speech_30_local.json`, LM Studio lokal + Piper `thorsten-medium`, frische `VISIBLE_DATA`):** **30/30 OK, `ok=true`**, erster Ton Median **1,35 s** / p95 1,71 s (Min 0,98 s, Max 1,82 s; erster kalter Lauf 10,44 s im Vortest), 4 REACTING-Phasen, Lippensync aktiv, Füße geerdet, **0 Weltbegriff-Treffer**, 0 Page-Errors; Sprecher lokal „Mateo Busch“ (Standard-Persona-Name der frischen Konfiguration; auf Spooky „Mateo“).

## 7. Stimmvergleich und Latenzoptimierung (Spooky)

`docs/cylinder_tts_bench_spooky.json` (Piper, identischer Satz, 3 Läufe, Celeron N5105):

| Stimme | Laufzeiten | Audio | RTF | Bewertung |
|---|---|---|---|---|
| `de_DE-thorsten-medium` | 3,72 / **1,74 / 1,74 s** | 7,9–8,4 s | 0,21–0,47 | **gewählt** (schnell, gute Qualität) |
| `de_DE-thorsten-high` | 13,18 / 11,59 / 12,37 s | 7,9–8,2 s | 1,47–1,66 | zu langsam für Konversation |
| `de_DE-karlsson-low` | 3,00 / 1,70 / 1,60 s | 9,3–9,9 s | 0,17–0,32 | schnell, klanglich schwächer |

Durch die Zylinder-Standardstimme `thorsten-medium` sank der erste hörbare Ton von 5–9 s (vorher `thorsten-high`) auf **1,3–2,7 s**. Die klassische Konfiguration bleibt unverändert; die Stimmwahl ist im Zylindermodus sitzungs-/avatarspezifisch.

## 8. Verbindungsunterbrechung/Wiederherstellung

- **Lokal:** siehe Zustands-/Engine-Test; Engine läuft ohne WS weiter.
- **Produktion (`docs/cylinder_production_ws.json`):** erzwungener `WebSocket.close(4000)` im Leerlauf → Animation lief weiter (Frames 400→731, 60 FPS, Bewegung 0,0515→0,0275 m/s), automatische Wiederverbindung, anschließende echte Sprachrunde „Mir geht es heute richtig schlecht, ich bin traurig.“ → **THINKING 0,14 s → SPEAKING 1,80 s (Emotion traurig) → REACTING 9,69 s → IDLE 11,54 s**, Sprecher Mateo, 0 Fehler. (Die 30er-Messung zuvor nutzte Browser-Offline; dort blieb der bereits offene Socket kurz bestehen — deshalb zusätzlich dieser harte WS-Close-Test.)

## 9. 60-Minuten-Echtzeit-Dauertest (Produktion)

**Tatsächlicher Wanduhr-Lauf auf der live deployten Spooky-Produktion (Headless Edge/WebGL, 800×1280, `docs/cylinder_long_60min.json`, Screenshots `docs/cylinder_60min/`): 3595,8 s (59,93 min; Abbruch 4 s vor 3600 s durch Schleifenbedingung), `ok=true`, 356 Proben.**

- **Stabilität:** 0 Page-/JS-Fehler, durchgehend WebSocket verbunden, 356/356 Proben mit `feetGrounded=true`, `footY=0,000 m`, `rootDrift=0,000 m`.
- **Animation:** `motionPerSec` Minimum **0,0017 m/s** (nie eingefroren), Median 0,0067 m/s; **47** automatische Gesten und **789** Blinzelbewegungen; alle vier Grundclips (`breath`, `stand`, `weight_shift`, `relaxed`) automatisch genutzt; nach 327 s Inaktivität → `RESTING`, nach 5 min weiterer Ruhe erneut; Interaktion nach 15 min (917 s) weckte aus `RESTING`.
- **Gespräche:** frühe Interaktion nach 12 s → erster Ton **1,52 s**, Sprecher Mateo; Interaktion nach >15 min (aus `RESTING`) → erster Ton **1,85 s**, Sprecher Mateo, Füße geerdet; beide Antworten ohne Fehler.
- **Performance:** FPS Median **60**, p95 60, Min 58, Max 62; mittlere Framezeit Median 2,265 ms; **4 Draw Calls**, 66.099 Dreiecke, 6 Texturen; JS-Heap 42 MB Start → 19 MB Ende (Max 42 MB, kein Wachstum).
- **Server (Spooky, `docs/cylinder_server_60min.json`, 95 Proben über 47 min des Laufs):** Python-Dienst Working Set **592,8–593,0 MB** (stabil), CPU-Zuwachs 5,5 s über 2820 s = **0,2 % eines Kerns** im Leerlauf mit verbundener Zylinderanzeige (nur 2 kurze LLM/TTS-Interaktionen; keine GPU-Hardwarezähler verfügbar).
- **Grenzen:** Headless Edge/WebGL auf dem Mac, kein physisches Zylinderdisplay; Server-CPU-Sampler deckte 47 der 60 Minuten ab; nur 2 echte LLM-Interaktionen im Dauerlauf (Kontingentschonung), die 30 Interaktionen liefen separat (Abschnitt 6).

## 10. Performance- und Ressourcenvergleich

| Kennzahl | v81 Wohnung (Referenz) | Cylinder Edition |
|---|---|---|
| Geladene Animationsdaten | `animations.glb` 8,2 MB + `animations_library.glb` 29,8 MB + `animations_extra.glb` 23,4 MB + `animations_v70.glb` 4,9 MB + `animations_scenes.glb` 1,4 MB (~67 MB) | **`cylinder_animations.glb` 5,0 MB** + 2 JSONs (~33 KB) |
| Wohnungs-/Prop-/Mehrbewohner-Engine | `avatar3d.js` + `avatar3d_props.js` + `avatar3d_companion.js` + `avatar3d_apartment.js` + Szenen/Assets | **keine** (nur `cylinder_engine.js` + `cylinder.js`, three.min.js/GLTFLoader) |
| Draw Calls / Dreiecke (ein Avatar) | Wohnungsszene mit Möbeln/mehreren Avataren deutlich höher (v80 Langlauf Median 323 Calls / 115k Dreiecke bei 4 Bewohnern) | **4 Calls / 59k–127k Dreiecke**, 6 Texturen |
| FPS (Headless Edge/WebGL, 800×1280) | 60 FPS Median (mit 4 Bewohnern unter Last) | **57–61 FPS**, Framezeit Ø ~1,3–3 ms |
| Heap (Browser) | v80 Langlauf Median 318 MB (max 397 MB) | **42 MB Start → 19 MB Ende** über 60 min (Max 42 MB); ~50–100 MB über 12 Avatarwechsel |
| Kaltstart | Modell + mehrere Animationspakete + Wohnungsszene | 5,9 s bis Modell + Clip-Map (Tailscale, Headless); Animation startet sofort prozedural |
| Server-CPU/RAM Spooky (Leerlauf, Zylinder verbunden) | v80 unter Living-Last deutlich höher | **0,2 % eines Kerns**, Working Set 592,8–593,0 MB stabil (95 Proben/47 min) |

## 11. Offene Punkte / ehrliche Grenzen

1. **Physisches Zylinderdisplay / Android-Gerät:** nicht in diesem Lauf geprüft; die Darstellung wurde in Headless Edge/WebGL (800×1280) visuell geprüft. Geräteprüfung Abschnitt 12.
2. **Physisches iPhone 13 (Safari/PWA, Mikrofon, Audio):** nicht angeschlossen; nicht als abgenommen behauptet.
3. **Spracheingabe:** Mikrofonpfad (Aufnahme, VAD, ATTENTIVE/LISTENING, `/api/transcribe`) mit Chromium-Fake-Gerät und Zustandsprüfung getestet; echte akustische Wake-Word-/Mikrofonprüfung steht auf dem Gerät aus.
4. **Gesichtsausdruck:** Emotionen sind sichtbar, aber bei Bart-/Haarpartie teils dezent; keine fotorealistische FACS-Präzision.
5. **Modell-/Antwortqualität:** Gelegentliche Freitext-Erwähnungen von Küche/Terrasse stammen aus der Koch-/Meer-Persona, nicht aus Wohnungszustand; Zylinder-Prompt verbietet das Erfinden von Wohnung/Räumen zusätzlich.
6. **Vorbestehende datumsabhängige Tests:** 3 v80-Alt-Tests (fixes Datum 23.12.2026 vs. 12-h-Verfall in `apartment.load_state`) schlagen am 31.12.2026 fehl; nicht durch Cylinder Edition verursacht.

## 12. Vorbereitete abschließende Geräteprüfung für den Benutzer

1. Auf dem Zylinderdisplay (oder iPhone 13 im selben Tailnet) `https://<SPOOKY-TAILNET-HOST>:8443/cylinder` öffnen; einmal „Ton aktivieren“ tippen (Browser-Autoplay), Vollbild/PWA starten.
2. Prüfen: Avatar erscheint vollständig inkl. Füße auf schwarzem Grund, beginnt sofort zu atmen/blinzeln, keine Wohnung/Möbel/UI; Kamera ruhig.
3. Steuerung auf Mac/iPhone: `/cylinder/control` öffnen; Avatar wechseln (nacheinander alle 8), „Zylinder starten“, Live-Modus pausieren/aktivieren, Mikrofon ein/aus, „Jetzt sprechen“ (Mikrofon freigeben), Begrüßen, Geste testen, Stimme DE/ES wechseln, Kalibrierung (Größe/Position/Sicherheitsränder) anpassen.
4. 5–10 Minuten ohne Interaktion beobachten: ruhige Atmung, Blinzeln, gelegentliche Gesten/Haltungswechsel, keine Sprünge/Flackern; nach 5 Minuten Ruhemodus (konfiguriert 300 s), dann Ansprache → sofortige Aufmerksamkeit.
5. Mehrere kurze und lange Fragen stellen (Deutsch/Spanisch), Unterbrechen-Button testen, Emotionen beobachten; Netzwerk kurz trennen (WLAN aus/an) → Avatar darf nicht einfrieren, Verbindung kehrt zurück.
6. Kalibrierung am realen Zylinder: Sicherheitsrahmen in `/cylinder?calibrate=1` einblenden, Füße/Kopf innerhalb der Ränder prüfen, ggf. Skalierung/Versatz speichern.
