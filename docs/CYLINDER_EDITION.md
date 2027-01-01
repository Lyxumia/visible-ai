# MATEO VIEW – CYLINDER EDITION (Build `mateo-v89`, 01.01.2027)

Eigenständiger Zylindermodus für einen einzelnen, dauerhaft lebendigen Avatar auf dem zylindrischen Display. Die bisherige Wohnungs-/Mehrbewohner-Engine wird nicht weiterentwickelt und vom Zylindermodus **nicht geladen**; der v81-Stand bleibt als Rückfalloption vollständig erhalten.

## 1. Archivierung v81 und Rollen

- **Archivstand v81:** Git-Tag `v81-archive` auf `a80498a` (enthält v81 `65dc866`), Branch `opencode/dev`.
- **Archivstand v82:** Git-Tag `v82-archive` auf `d79611b`, Bundle/Worktree-Tar unter `../Visible AI Archive/v82-cylinder-edition-backup/`, Spooky-Backups `C:\Temp\backup-v82-cylinder-edition-20261231` und `C:\Temp\backup-v82-before-v83`.
- **Archivstand v83:** Git-Tag `v83-archive` auf `56afd7a`, Bundle/Worktree-Tar unter `../Visible AI Archive/v83-cylinder-edition-backup/`, Spooky-Backups `C:\Temp\backup-v83-cylinder-edition-20261231` und `C:\Temp\backup-v83-before-v84`.
- **Archivstand v84:** Git-Tag `v84-archive` auf `ecb73e6`, Bundle/Worktree-Tar unter `../Visible AI Archive/v84-cylinder-edition-backup/`, Spooky-Backups `C:\Temp\backup-v84-cylinder-edition-20261231` und `C:\Temp\backup-v84-before-v85`.
- **v85-Historie:** v85-Code bleibt in der Git-Historie; die v85-Körperbehaarung wurde abgelehnt und in v86 aus dem Produktivpfad entfernt (Backup `C:\Temp\removed-v85-hair-assets`).
- **Archivdateien (außerhalb des Repositorys):** `../Visible AI Archive/v81-cylinder-edition-backup/` mit `v81-opencode-dev.bundle`, `v81-worktree-a80498a.tar.gz` und `RESTORE.md`.
- **Spooky-Sicherung vor dem Rollout:** `C:\Temp\backup-v81-cylinder-edition-20261231\` (vollständige `app/` und `web/` des v81-Produktionsstands).
- **Arbeitsbranch:** `opencode/cylinder-edition`.
- **Erhalten:** Sämtliche Avatar-GLB-Modelle, Texturen, Animationspakete, Stimmen, Persönlichkeitsprofile, klassische Oberfläche (`/`, `/admin`) und `data/`-Bestände. Die bestehende Persönlichkeit/Konfiguration auf Spooky (aktiver Avatar `jannik`, globale Emotionseinstellungen) blieb unverändert; der Zylindermodus verwendet die Persona des gewählten Avatars **sitzungsbezogen** und schreibt den globalen aktiven Avatar nicht um. Die Stimmauswahl der Zylinder-Steuerung wird sitzungsbezogen in `data/cylinder.json` gespeichert und überschreibt die klassische Persona-Konfiguration nicht.

## 2. Eigenständiger Zylindermodus

| Punkt | Umsetzung |
|---|---|
| Einstieg | `GET /cylinder` (reine Vollbild-Anzeige) · `GET /cylinder/control` (getrennte Bedienoberfläche) · PWA `start_url` = `/cylinder` · Link in der Administration |
| Engine | `web/static/cylinder/cylinder_engine.js` lädt ausschließlich `three.min.js`, `GLTFLoader.js`, `cylinder_rig.json` und das kuratierte `cylinder_animations.glb`; **keine** Abhängigkeit von `avatar3d.js`, `avatar3d_apartment.js`, `avatar3d_props.js`, `avatar3d_companion.js`, `apartment.json`, Möbeln, Wegfindung oder Mehrbewohnern |
| Avatar | Genau ein ausgewähltes vollständiges Original-GLB (`/api/avatar/3d/model/{avatar}/{outfit}`) aller 8 vorhandenen Avatare; kein Proxy, keine Ersatzfigur, kein Namensschild |
| Darstellung | Schwarzer/neutraler Hintergrund, feste ruhige Kamera, Ganzkörper inkl. Füße, keine Kamerafahrten, keine Debug-/UI-Elemente im Regelbetrieb (Untertitel und Kalibrierhilfe nur opt-in) |
| Modellwechsel | Avatarwechsel nur im Leerlauf (nicht während Gespräch/Sprache); **Outfitwechsel desselben Avatars sofort** (auch während SPEAKING, ohne Engine-Neustart, Kamera-/Positionsversatz oder Gesprächsunterbrechung); sequenziell mit vollständiger GPU-/Bitmap-Freigabe; wiederholte Wechsel ohne Speicherleck (12 Wechsel geprüft) |
| Natural Life (v84) | 127 kuratierte Clips (15 Gruppen) aus dem gesamten Animationsarchiv; kontrollierter Bewegungsbereich (Radius 0,33 m, z −0,16…+0,22 m), Drehungen 45/90/180/360°, kleine Schritte, Sitzen/Liegen/Knien/Hocke mit Bodenkontakt, Zylinderscheiben-Interaktion mit Zwei-Knochen-Arm-IK, intelligenter Activity Controller mit 24 Aktivitäten, Aktivitätslevel Nacht/Ruhig/Normal/Lebhaft + optionaler Tagesrhythmus, private Ruheaktivitäten nur bei Privatmodus + Nude |
| Erweiterung v85 (Körperbehaarung in v86 zurückgenommen; Basis für Auswahl/Playlists) | **149 Clips (19,6 MB)**: manuelle Animationsbibliothek mit Kategorien (Alltag, Gestik & Emotionen, Zylinderinteraktionen, Entspannung, Yoga 5, Ballett 10, Gymnastik 4, Tanz 5, Privat 20), Warteschlange/Playlists (max. 20×60, speichern/laden/löschen), Pause/Fortsetzen/Stopp/Zurück/Weiter/Wiederholung/Auto, Haltungsübergänge (`a2_knien_02`/`a2_knien_08`), manuelle Wiedergabe mit Vorrang vor Auto; Privat-Gating (nur Privatmodus + Nude, sofortiger Stopp/Entfernung bei Entzug); Anatomie-Korrekturen (Swing-Twist-Grenzen, Arm-Kollisionskapseln, Zwei-Knochen-Arm-IK, Reach-Clamp, Bodenkontakt) mit Audit (`docs/cylinder_v85/anatomy_audit.json`: 120 automatisch zugelassen, 29 ausgeschlossen); Körperbehaarung aller 8 Avatare als separate v85-GLBs (`assets/avatar3d_v85/`, 32 Dateien, individuelle Haarfarbe, einzelne Strähnen, `hair=0` für Vorher-Vergleich) |
| Korrekturen v86 | **Originalhaut wiederhergestellt** (v85-Hair-Routing entfernt, `assets/avatar3d_v85` aus Produktivpfad, Originale unverändert); **natürliche v86-Körperbehaarung** als separate 32 GLBs in `assets/avatar3d_v86/` (anatomische Dichte/Wuchsrichtung, Originaltextur erhalten, Achseln über 3D-Haare, `hair=0` Original); **Bewegungsanatomie:** three.js-Konstant-Track-Fix (`_forceMixerWrite`), v85-Gelenkclamps/Auto-IK deaktiviert, Kontakt-IK-Seite/Handorientierung korrigiert, natürliche entspannte Grundhaltung (`_applyNaturalIdle`) für alle 8 Avatare, Idle-Basis ohne Geh-Clips; **Bibliothek:** alle 149 Clips geprüft, **15 Problemclips entfernt → 134 Clips** (Ballet 2, Privat 18, Tanz 3, Gestik 52, Alltag 31, Entspannung 19, Yoga 5, Gymnastik 4; 116 automatisch, 18 privat), Originalarchive unangetastet; Details `docs/cylinder_v86/REPORT.md` |
| Korrekturen v87 | **Bildausfälle behoben:** v86-NaN-PropertyMixer-Falle ersetzt durch sichere Always-Write-Bindings, vollständiger Knochen-/Positions-Reset vor jedem Mixer-Update, NaN-Schutz (`_sanitizePose`), direkte Crossfades + Aktions-Retirement, keine Modell-/Mixer-Neuladung bei Animationswechseln; **Wiedergabeliste:** eindeutige Zustandsmaschine (`manualSetQueue` erhält laufenden Eintrag, nahtlose Wechsel bei Entfernung, Stop→Live, Activity-Controller darf manuell nicht überschreiben, Auto-Advance/LoopAll); **UI:** eine Oberfläche mit Kategorie → Checkbox-Liste (sofortiges Hinzufügen/Entfernen, Mehrfachkategorie, Alle auswählen, Zurücksetzen, keine Duplikate) → Wiedergabeliste (↑/↓/✕, aktuelle Animation markiert) → Wiedergabesteuerung (Start/Pause/Resume/Stop/Prev/Next/Zurück zu Live, Loop); ehrliche Online-/Offline-Statusanzeige; 11-Clip-Abnahme 15/15, 0 schwarze Frames in 6.759 Engine-Frames und 2.726 Videoframes; Produktion 61/61, Tailscale 19/19 |
| Outfits | Alle 4 vorhandenen Outfits pro Avatar: **Alltag, Sport, Basis, Nude**; Auswahl pro Avatar in `data/cylinder.json` (`outfits_by_avatar`) persistiert; Basis/Nude nur bei aktivem Privatmodus (sonst 403 auf dem Zylinder-Modellpfad und Fallback auf Alltag) |
| Privatmodus | Schalter in `/cylinder/control` mit sichtbarem Status; persistiert in `data/cylinder.json`; synchronisiert die bestehende Gesprächssitzung per WS `set_private`; bei Avatarwechsel konsistent; keine neue Schlüssel-/Passwortmaske; private Aktivitäten nur bei Privatmodus **und** Outfit Nude, sonst sofortiger kontrollierter Abbruch |
| Kalibrierung | Persistiert in `data/cylinder.json`: Auflösung, Avatargröße, Position X/Y, Kamera-Blickwinkel, Kamerahöhe/-abstand, Zylinder-Zoom, Sicherheitsränder oben/unten, Hintergrund, Projektionsmodus; Anzeige übernimmt automatisch; optionaler Sicherheitsrahmen |
| Korrekturen v88 | **Wiedergabe wirklich funktionsfähig:** reale UI-Fehler reproduziert (Offline-/Ladefall-Befehl still verworfen, `fetch keepalive`-Heartbeat-Fehler in Chromium, globale Einzel-Runtime bei Mehrfachanzeigen, Statuswidersprüche); Pending-Start mit ACK-Bestätigung durch die Engine, sichtbarerWartezustand + Abbrechen, „Zylinderanzeige öffnen“, 12/12 Sync-Tests, 44/44 UI-Tests. **Eindeutige Modi:** Live/Manuell getrennt, Stopp→Ruhehaltung bis „Zurück zu Live“, Gespräch pausiert/fortsetzt, Aktivität/Level/Rhythmus ohne Reset, Gesten im manuellen Modus blockiert. **UI:** vier Tabs (Übersicht, Animationen, Sprache, Einstellungen), eine Statusleiste + ACK-Zeile, Checkbox-Liste, Wiedergabeliste, Steuerung, Fortschritt, mobil ohne Überlauf. **Bibliothek 146 Clips:** neue Kategorie „Posen & Entspannung“ (12), Ballett +3, Gestik +3, Privat 12 vielfältige statt 18 Stehvarianten; Rahmen-/Frame-Audit 146 Clips × 3 = 428 Renderings, 0 außerhalb Sicherheitsbereich/NaN/dunkel. **Outfit-Live:** Posen für Sport/Basis/Nude mit garantierter Rotation, private_rest nur Nude, 18/18 Live-Checks (13.150 Frames, 0 schwarz/NaN). **12-Clip-Videoabnahme:** 18/18, 125,6 s, 7.804 Engine-Frames + 3.163 Videoframes 0 schwarz/NaN; Tests 54/54, Gesamtsuite 531 (528 bestanden, 3 vorbekannte Altfehler), lokale Produktionsprüfung 66/66 |
| Korrektur v89 | **Rückkehr zu Live unabhängig von der Anzeigeverbindung:** reproduziert (Zurück-zu-Live deaktiviert bei fehlendem Heartbeat; Wunsch ging offline verloren; 5-s-Timeout/Hintergrund-Heartbeat; kein Revisionsschutz). Serverautoritärer persistenter `desired_mode` mit Revision (`data/cylinder_mode.json`), „Zurück zu Live“ immer auswählbar, verwirft Pending-Befehle, beendet Wiedergabe/Overrides, hebt Activity-Sperre auf, startet Live-Aktivitäten unmittelbar ohne Modell-Reload; offline „Live vorgemerkt“ → nach Reconnect automatisch live; veraltete manuelle Befehle werden abgelehnt; Heartbeat ohne Hidden-Sperre, Reconnect bei Sichtbarkeit/Fokus/Online, 12-s-Timeout; klare Statusbegriffe; lokal 13/13 Live-Modus-, UI-/Sync-/Produktionsprüfung 69/69, Tests 58/58, Gesamtsuite 535 (532 bestanden, 3 vorbekannte Altfehler); Spooky 48/48 Dateien, Produktion 69/69, Tailscale 22/22, Tailscale-Live-Abnahme 13/13, Daten byteidentisch |

### Startmodi
- `/cylinder` – eigenständige Anzeige (Vollbild, ohne Bedienelemente außer einmaligem Browser-Ton-Start, falls Autoplay blockiert).
- `/cylinder/control` – reduzierte Steuerung: Avatar, Outfit, Privatmodus, Zylinder starten, Live-Modus, Mikrofon, einmaliges Sprechen, Unterbrechen, **Aktivität & Tagesrhythmus**, spontane Ansprache, Stimme mit direkter Hörprobe, Kalibrierung. Keine Wohnungs-, Raum-, Möbel- oder Mitbewohnerfunktionen.

## 3. Animationscontroller (5 Ebenen)

`CylinderEngine` läuft in einem eigenen `requestAnimationFrame`-Takt und ist unabhängig von LLM, Netzwerk und Benutzerinteraktion. Der Avatar beginnt unmittelbar nach dem Ladepunkt mit prozeduraler Atmung/Körpermikrobewegung; sobald die Clip-Map bereit ist, startet die Grundanimation ohne Wartezeit auf Sprache oder Server. Bei Verbindungsverlust bleibt der Controller aktiv.

1. **Grundanimation:** Loop-Clips `breath`/`stand`/`relaxed`/`weight_shift` mit weichem Crossfade (zeitlich variierend), plus additive Atmung.
2. **Mikrobewegungen:** unregelmäßiges Blinzeln (2,1–5,2 s, Doppelblinzeln), Blicksakkaden, Augen-/Kopfdriften, Gewichtsverlagerung/Schulteratmung (prozedural additiv).
3. **Emotionen:** 13 Zustände (neutral/entspannt, freundlich, fröhlich, interessiert, aufmerksam, nachdenklich, überrascht, verlegen, traurig, genervt, verärgert, müde, Zuneigung) mit Gesichtsausdruck (Brauen, Lider, Wangen, Mundwinkel, Kiefer), Kopf-/Körperhaltung und geglätteter Interpolation (τ ≈ 0,55 s). Server-Emotionen werden semantisch zugeordnet.
4. **Gesten:** Clip-Gesten mit Crossfade (Hände in die Hüften, Strecken, Winken/Begrüßen/Verabschieden, Hände zusammenführen, Arme verschränken, Nachdenken, Lachen, Ausdrucksgesten, Zuhören/Sprechen) und prozedurale Overlays (Nicken, Kopfschütteln, Schulterzucken). Explizite Gesten ersetzen laufende Gesten weich; spontane Gesten wiederholen sich nicht direkt und respektieren laufende Sprache.
5. **Sprache (v83 Viseme-Controller):** Lippensynchronisation aus der **tatsächlich geplanten Audiowiedergabe** (Server-Visem-Timeline, AudioContext-Startzeit). 14 Viseme (A/E/I/O/U/M/F/L/S/SCH/W/K/N/D) steuern Kiefer (anatomisch auf ~7,2° begrenzt), Ober-/Unterlippe, Mundbereich, Breite/Rundung und bilabialen Verschluss (M/B/P); Co-Artikulation (40 ms Übergang, 28 ms Träger-Einfluss) und Glättung (Angriff 28 ms, Ablösen 68 ms, Verschluss 18 ms); Pausen schließen den Mund entspannt; Emotion bleibt additiv sichtbar. Nachweise/Videos: `docs/cylinder_v83/REPORT.md`.

**Konfliktvermeidung:** Prozedurale Ebenen besitzen ausschließlich definierte Gesichts-/Kopf-/Wirbelsäulen-/Schlüsselbeinknochen. Vor jedem `AnimationMixer.update` werden diese Knochen auf ihre Ruhepose zurückgesetzt; der Mixer überschreibt sie nur mit tatsächlich animierten Tracks, anschließend werden die additiven Ebenen genau einmal angewandt. Dadurch gibt es kein Aufschaukeln/Knochenflackern (die bei der Entwicklung gefundene Quaternion-Akkumulation bei konstanten Tracks ist behoben und durch den Vertragstest `_resetProceduralBones` abgesichert).

**Root Motion & Füße:** `_neutralizeRootClip` sperrt die horizontale Weltposition der Root-Knochen in allen Clips; `_groundPose` setzt den tiefsten Fuß-/Körperpunkt jedes Frames auf Bodenhöhe 0 und misst zusätzlich linken/rechten Fuß separat. Geprüft: Root-Drift 0,000 m in allen 44 Clips; Bodenfehler 0,000 m; maximale einseitige Fußentlastung 0,018 m bei einzelnen Stand-Gesten (natürliche Fersenentlastung), sonst 0,000 m (`docs/cylinder_clip_audit.json`). `a2_flirtgruss_01` (Fußhub 0,21 m), `arms_behind_head` (sitzend) und `a2_emotion_01` wurden aus dem Katalog entfernt.

## 4. Animationskatalog (134 Clips, ca. 16,7 MB)

`tools/build_cylinder_assets.py` extrahiert kuratierte Clips aus den vorhandenen Paketen in `web/static/cylinder/cylinder_animations.glb` und erzeugt `cylinder_animations.json` (Katalog inkl. `manual_category`, `static_pose`, `hold_s`, `auto_allowed`, `anatomy_flags`) sowie `cylinder_rig.json`. v86 enthält 134 kuratierte Clips (Yoga 5, Ballett 2, Gymnastik 4, Tanz 3, Entspannung 19, Alltag 31, Gestik 52, Privat 18); 15 visuell/anatomisch ungeeignete Clips (u. a. Kontorsions-Ballettposen, unsichtbare Stühle, Fingergenetration) wurden aus Wiedergabe/GLB entfernt, bleiben aber in den Originalarchiven. Details: `docs/cylinder_animation_catalog.json`, `docs/cylinder_v86/REPORT.md`.

## 5. Gesprächszustandsmaschine

Verbindliche Zustände: `IDLE`, `ATTENTIVE`, `LISTENING`, `THINKING`, `SPEAKING`, `REACTING`, `RESTING`.

- **Sofortige Reaktion:** Spracheinsatz/Wake/`triggerAttentive` → `ATTENTIVE` innerhalb eines Frames; nach ca. 240 ms Aufnahme → `LISTENING`.
- **Unabhängig vom LLM:** Animation läuft in jedem Zustand weiter; `THINKING` wartet nicht auf eine abgeschlossene Antwort.
- **Sprechen:** erster `speak_chunk` → `SPEAKING` + Lippensynchronisation aus der Audio-Timeline.
- **Emotionale Reaktion:** Emotionswechsel im Turn → nach Ende der Wiedergabe `REACTING` (ca. 1,8 s) → `IDLE`; Emotionswechsel im Leerlauf → direkt `REACTING`.
- **Ruhemodus:** konfigurierbare Inaktivität (`rest_after_s`, Standard 300 s) → `RESTING` mit ruhigerer Atmung/Blinzeln; jede Interaktion weckt sofort.
- **Barge-in:** Sprache während Wiedergabe stoppt lokale Audioquellen, sendet `interrupt`, leert die Timeline und startet die Aufnahme.
- **Verbindungsverlust:** WS-Abbruch stoppt keine Animation; nach Reconnect werden Kontext/Modus neu gesendet.

## 6. Spontanes Verhalten

- Zeitlich variierende Grundhaltungen (13–26 s), gelegentliche Gesten (8–18 s) passend zur Emotion, ohne Wiederholung der letzten Geste.
- Begrüßung bei Sitzungsbeginn (konfigurierbar; nutzt die vorhandene Wake-Begrüßung mit passender Avatar-Persona).
- Seltene spontane Ansprache (standardmäßig **aus**, in der Steuerung aktivierbar, Mindestabstand 60–3600 s; nutzt die bestehende Proactive-Pipeline mit zylinderbezogenem Prompt ohne Wohnungskontext).
- Optionaler Ruhemodus nach Inaktivität.

## 7. Sprachkommunikation und Latenz

- **Entkopplung:** Rendering/Animation im Browser unabhängig von WS/LLM; Audio-Dekodierung und Pufferung getrennt; Gesprächszustand über die bestehende WS-Session.
- **Kontextbereinigung:** Für Zylinder-Sessions werden Weltzustand, Wohnungs-/Bewohnerblock, situationsbezogene Wohnungsantworten und die autonome Living-/Social-/Duo-Simulation vollständig übersprungen (`client_context.cylinder=true`). Der kompakte Persona-Prompt, relevante Erinnerungen und die bisherige Sprachpipeline bleiben erhalten. Die Persona des **gewählten Avatars** (Name, Stimme, Charakter) wird sitzungsbezogen verwendet, ohne den globalen aktiven Avatar zu ändern.
- **Streaming/Satz-Chunking:** bestehende Server-Pipeline; der Zylinder-Client startet den ersten dekodierten Chunk mit 60 ms Vorlauf und plant Folgechunks lückenlos in AudioContext-Zeit; Turn-Abschluss mit Watchdog gegen Chunk-Zähler-Differenzen.
- **Stimmenvergleich v83 (5 Konfigurationen × 5 Kategorien, lokal + Spooky):** siehe `docs/cylinder_v83/REPORT.md`, `docs/cylinder_v83/voice_benchmark.json` und `voice_benchmark_spooky.json`. Standard: `de_DE-thorsten-medium` mit v83-Prosodie (0,75/0,95/0,18) + `es_ES-sharvard-medium`; `thorsten-high` auf Spooky 8–25 s (ungeeignet), `karlsson-low` als schnelle Alternative wählbar. Aussprache-Lexikon für `Mateo` (nur Synthese) verbessert die Erkennbarkeit.
- **Stimmenvergleich v82 (Celeron N5105, Piper, identischer Satz, 3 Läufe):** siehe `docs/cylinder_tts_bench_spooky.json`:
  - `de_DE-thorsten-medium`: 3,72 s (kalt) / **1,74 s** / 1,74 s (Audio 7,9–8,4 s) → RTF ≈ 0,21–0,47
  - `de_DE-thorsten-high`: **11,59–13,18 s** (RTF 1,47–1,66) → ungeeignet für Latenz
  - `de_DE-karlsson-low`: 3,00 / 1,70 / 1,60 s (RTF 0,17–0,32)
  - **Entscheidung:** Zylinder-Standardstimme Deutsch = `piper:de_DE-thorsten-medium` (deutlich schneller als high bei vergleichbarer Qualität; low bleibt wählbar).
- **Messung 30 Sprachinteraktionen v83:** lokal 30/30 (Median erster Ton 1,30 s, p95 1,70 s, 60 FPS) und Produktion 29/30 + erfolgreicher Retry (Median 1,67 s, p95 2,48 s, 60 FPS): `docs/cylinder_v83/REPORT.md`, `docs/cylinder_v83/speech_30_local.json`, `speech_30_production.json`, `production_retry_3.json`; v82-Referenz `docs/cylinder_speech_30.json`.

## 8. Performance

- Nur ein Avatar-GLB + 5,0 MB Animationspaket + 2 JSONs; keine Wohnungsgeometrien, keine Möbel, keine zusätzlichen Texturen.
- Typisch 4 Draw Calls, 59k–127k Dreiecke, 6 Texturen, ~60 FPS (Headless Edge/WebGL, 800×1280).
- Kein Szenen-Neuladen während Gesprächen; Avatarwechsel nur im Leerlauf; Modell-/Texturspeicher wird vollständig freigegeben (Skelett-Bone-Texturen + ImageBitmaps geschlossen), JS-Heap bleibt über 12 Wechsel stabil (~50–100 MB).
- Vorher/Nachher: v81-Wohnung lud mehrere Animationspakete (animations.glb + library 23 MB + extra 8 MB + v70 5 MB + scenes 1,4 MB = ~38 MB) und Wohnungs-/Prop-/Mehrbewohnerlogik; Cylinder Edition lädt 5,0 MB + 2 kleine JSONs und einen Avatar. Produktions-Kaltstart (Headless Edge über Tailscale) 5,9 s bis Modell + Clip-Map (Netzwerk/Modell-Decode; Animation beginnt sofort nach Modellinstallation prozedural).

## 9. Bedienoberfläche

- `/cylinder/control`: Avatar, **Outfit (Alltag/Sport/Basis/Nude, privatmodus-gesteuert)**, **Privatmodus (Schalter + Status)**, **Animationen & Wiedergabe** (Kategorie-/Clip-Liste, Sofort abspielen, Warteschlange hinzufügen/umsortieren/entfernen/leeren/abspielen, Pause/Fortsetzen/Stopp/Zurück/Weiter/Auto, Loop für Clip/Liste, Playlists speichern/laden/löschen, Status), **Aktivität & Tagesrhythmus**, Live-Modus pausieren/aktivieren, Mikrofon ein/aus, einmaliges Sprechen, Unterbrechen, spontane Ansprache, Stimme DE/ES mit **direkter Hörprobe** (5 Kategorien, Audio-Player, Synthesezeit), Kalibrierung inkl. Zurücksetzen und Sicherheitsrahmen, Live-Status der Anzeige.
- `/cylinder`: ausschließlich Darstellung. Status über `POST /api/cylinder/heartbeat` und `GET /api/cylinder/status` (nur im Speicher, keine Secrets/Inhalte).
- Administration verlinkt auf `/cylinder/control`; `/` und `/admin` (klassischer v81-Fallback) bleiben funktionsfähig.

## 10. Server-API (privates Netz, ohne Schlüssel/Anmeldemaske)

- `GET /cylinder`, `GET /cylinder/control`
- `GET/PUT /api/cylinder/config` (inkl. `playlists` und `activity`; `manual*`-Felder im Heartbeat/Status)
- `POST /api/cylinder/command` (`live`, `mic`, `listen_once`, `interrupt`, `gesture`, `greet`, `spontaneous`, `emotion`, `calibrate`, `fullscreen`, `reload`, `say`, `sync`, `manual_play`, `manual_pause`, `manual_resume`, `manual_stop`, `manual_next`, `manual_prev`, `manual_auto`, `manual_loop`, `manual_set_queue`)
- `POST /api/cylinder/heartbeat`, `GET /api/cylinder/status`
- `POST /api/cylinder/voice/preview` (direkte lokale Hörprobe, liefert WAV-URL/Dauer/Timeline/`tts_ms`)
- Neue WS-Nachrichten: `cylinder_greeting`, `cylinder_spontaneous`; nutzt bestehendes `set_private`/`private` für den Privatmodus
- Alle Endpunkte nutzen `require_device_or_admin` (privates Netz Loopback/LAN/Tailscale); öffentliche Clients werden weiter mit 403/4403 abgewiesen. Keine zusätzlichen Schlüsselabfragen.

## 11. Abnahme und Nachweise

Siehe `docs/cylinder_acceptance.md` (laufend aktualisiert), den v87-Bericht `docs/cylinder_v87/REPORT.md`, den v86-Bericht `docs/cylinder_v86/REPORT.md`, den v85-Bericht `docs/cylinder_v85/REPORT.md` (historisch), den v84-Bericht `docs/cylinder_v84/REPORT.md` und den v83-Bericht `docs/cylinder_v83/REPORT.md`: lokale Tests, Produktions-Visualprüfung, Avatarwechsel, Gesten-/Fußaudit, Lippensynchronisations-Videos/Kontaktbögen (Deutsch + Spanisch), Stimmenvergleich (lokal + Spooky), Privatmodus/Outfit-Wechsel, 30 Sprachinteraktionen (lokal + Produktion), Verbindungsunterbrechung, Messwerte und ehrliche Grenzen (kein physisches Zylinderdisplay/iPhone in diesem Lauf).
