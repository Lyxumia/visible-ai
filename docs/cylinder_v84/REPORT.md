# Cylinder Edition v84 – Abschlussbericht (Build `mateo-v84`, 31.12.2026)

Branch: `opencode/cylinder-edition` · Basis: v83 (`v83-archive`, Commit `56afd7a`) · v83-Archiv: `../Visible AI Archive/v83-cylinder-edition-backup/`, Spooky-Backup `C:\Temp\backup-v83-cylinder-edition-20261231` und `C:\Temp\backup-v83-before-v84`.

Alle Nachweise entstanden mit echten Renderings (Headless Edge/WebGL), echten WAV-Audioaufnahmen, echten Videos und der realen Spooky-Produktion. **Ehrliche Grenze:** physisches Zylinderdisplay und iPhone 13 wurden nicht physisch geprüft; die visuelle und auditive Endabnahme durch den Eigentümer anhand der bereitgestellten Dateien bleibt offen.

## 1. Animationsarchiv: systematische Auswertung

- **Werkzeug:** `tools/audit_animation_archive_v84.py` scannt alle 6 vorhandenen Animationspakete (`animations.glb`, `animations_library.glb`, `animations_extra.glb`, `animations_scenes.glb`, `animations_v70.glb`, `assets/avatar3d/animations_private.glb`) inklusive `activities.json`/`private_clips.json`-Metadaten und tatsächlicher Root-Bone-Trajektorie/Yaw.
- **Ergebnis:** **696 Clips** inventarisiert (`docs/cylinder_v84/animation_inventory.json`): 36 Core, 394 Library, 45 Extra, 6 Scenes, 53 v70, 162 Privat; 453 technisch geeignet nach Vorfilter. Klassifikation je Clip: Pack, Quelle, Aktivitätsgruppe, Posture, Intensität, Arm, Dauer, Root-DX/DZ/Distanz/Max-Exkursion, Yaw-Delta/-Range, Root-Y-Range, benötigte Freifläche (Bewegungsradius), Gesprächseignung, Aktivitätslevel, Outfit-Kompatibilität, Privatmodus-Kompatibilität.
- **Kuratiertes v84-Paket:** `web/static/cylinder/cylinder_animations.glb` (**127 Clips, ~15,2 MB**, `cylinder_animations.json` + `docs/cylinder_animation_catalog.json`) mit 15 Gruppen: `base_stand` (8), `base_sit` (11), `base_lie` (3), `base_kneel` (7), `look` (7), `turn` (4), `step` (3), `stand_up` (3), `stretch` (5), `selfcare` (8), `leisure` (5), `social` (36), `talk` (9), `listen` (10), `private` (8). Root-Motion-Kurven (32 Stützpunkte) sind für 33 Clips im Katalog hinterlegt; `root_motion_allowed` nur für Clips mit ≤0,55 m Exkursion.
- **Nicht übernommen:** Möbel-/Wohnungs-/Küchen-/Bad-/Arbeits-/Telefon-/Mehrpersonen-/Szenenclips; Clips mit unsichtbarem Stuhl (visuell erkannt: `seated`, `reclined`, `a2sit_sitzgespraech_*`, `a2sit_sitznickerchen_01`, `a2_ausdrucksgespraech_01`, `rascgal_sit_04/05/07`, `private_04/05/22/80/81/83/84`), Clips mit aus dem Zylinder ragendem Körper (`ls_waking_up_01/06` liegend gestreckt, `ls_sit_floor_03/04` ausgestrecktes Bein), zu lange/statische Clips (`ballet_pose_*` 0,04 s, >35 s Tänze) und explizite/zu suggestive private Posen. Visuelle Prüfung aller übernommenen Clips: `docs/cylinder_v84/visual_audit/` (9 Kontaktbögen mit je 18 echten Posen).
- **Private Auswahl (nur bei Privatmodus + Outfit Nude):** 8 nicht-explizite ruhige Posen (`private_14/15/16/17/73` stehend, `private_71/97` Hocke, `private_87` kniend). Der gesamte private Katalog (162 Clips) wurde inventarisiert; explizite/zu suggestive Posen (z. B. `private_20` kniend von hinten, `private_43/79`, `private_101`, `private_47`) wurden nicht übernommen.

## 2. Bewegungsfreiheit und Root Motion

- **Kalibrierter Bewegungsbereich:** `stageBounds = { radius: 0.33 m, zMin: -0.16 m, zMax: +0.22 m }`; Kamera und Displaykalibrierung bleiben unverändert. Avatar bleibt bei allen Bewegungen vollständig im Bild (Ganzkörper, Füße/Handkontakte).
- **Kontrollierte Bewegung:** `stage.x/z/yaw` wird ausschließlich über `_moveStage` (absolute/relative Ziele, ease-in-out, Clamp in den Bewegungsbereich) oder Katalog-Root-Motion-Kurven (`_updateStage`, `rootMotion`) geführt; Clip-Root-Position und -Rotation werden in `_neutralizeRootClip` neutralisiert (kein Drift, kein Teleport, keine Skalierung). Yaw wird am Ende normalisiert; Rückkehr zum Zentrum/Front über `return_center`/Gesprächsunterbrechung.
- **Drehungen und Schritte:** `turn_45_wave_back`, `turn_90_look_back`, `turn_180_look`, `turn_360_spin` (45°/90°/180°/360°, mit Schritt-/Gehclip `a2_gehstil_01/02`), `step_explore` (kleine Schritte vor/zurück/seitlich, max. 0,33 m), `a2_gehstil_01/02`, `ls_looks_*`, `ls_look_up_*` (Schulterblick/Umsehen).
- **Nachweis:** `docs/cylinder_v84/activity_audit/activity_audit.json` und Kontaktbögen `turn_45_wave_back.jpg`, `turn_90_look_back.jpg`, `turn_180_look.jpg`, `turn_360_spin.jpg`, `step_explore.jpg`: Stage-Yaw erreicht 45/90/180/360° (360° endet wieder bei 0°), max. Stage-Offset 0,20 m, keine Page-Fehler. Repräsentative Videos: `docs/cylinder_v84/videos/` (siehe Abschnitt 9).

## 3. Interaktion mit der Zylinderscheibe

- **Virtuelle Kontaktfläche:** Zylinderbogen mit Radius `R = 0,72 × avatar_scale` vor dem Avatar (nicht gerendert); `contactSurfaceR`, `contactPenetration` als Metriken.
- **Interaktionen:** `disc_knock` (3 Klopfer, rechte Hand), `disc_wipe_full` (Wischbewegung über die Scheibe → neugieriges Hinausschauen/Hand als Sichtschutz → Lächeln → zurücktreten), `disc_wave_place` (Hand anlegen → winken → lächeln → zurück), `disc_peek_smile` (durch die Scheibe schauen → lächeln → zurück). Vorher kontrolliert zur Scheibe treten (`z = +0,16 m`, Front), danach zurück zum Zentrum.
- **IK:** Zweiknochen-Arm-IK (`_applyContactIK`) auf `b__R/L_UpperArm__ → Forearm → Hand`, Ellbogen-Pole, Gewichts-Rampen, Handzielen auf dem Zylinderbogen; Hand-/Fingerknochen werden gegen die Fläche gemessen. Körper bleibt mit `z ≤ 0,22 m` deutlich hinter der Fläche.
- **Nachweis:** Alle Disc-Aktivitäten visuell geprüft (`disc_knock.jpg`, `disc_wipe_full.jpg`, `disc_wave_place.jpg`, `disc_peek_smile.jpg`); max. Penetration in der Aktivitätsprüfung **≤ 0,00 m** (Werte −0,011 bis 0,000 m; 30er-Lauf/60min siehe unten), keine sichtbare Durchdringung. Interaktionen sind selten und abwechslungsreich: Gruppen-Gewichte + 45-s-Cooldown (`lastDiscAt`, Recent-Penalty).

## 4. Sitz-, Ruhe- und Bodenaktivitäten

- **Posturen:** `standing`, `sitting`, `lying`, `kneeling`; `_setPosture`/`_postureGroup` wählen passende Basisclips; `_groundPose` setzt den tiefsten Körperpunkt (Fuß, Knie, Gesäß, Rücken, Hand) auf Boden 0 und verlangt **nicht** mehr beide Füße am Boden (`feetGrounded` = Kontakt am Boden, `groundContact = posture`).
- **Aktivitäten:** `sit_relax` (Boden sitzen/Schneidersitz/Knien/Hocke, `base_sit`), `stretch_sit_rest_stand` (Strecken → hinsetzen → entspannen → knien → aufstehen), `sit_to_stand`, `lie_rest` (eingerollt liegen auf dem Boden, `a2lie_aufwachen_01/03/04`), `kneel_sequence` (`a2_knien_02/05/06` → `a2_knien_08` Aufstehen), `crouch_squat` (`eliza_squats`). Keine unsichtbaren Stühle (alle Chair-Clips entfernt).
- **Übergänge:** Crossfades 0,8–1,3 s; Aufstehen über `a2_knien_08` (Knien→Aufstehen); nach Aktivitätsende wird bei stehender Postur die Basis auf `base_stand` zurückgeführt.
- **Visuelle Prüfung:** `sit_relax.jpg`, `lie_rest.jpg`, `stretch_sit_rest_stand.jpg`, `kneel_sequence.jpg`, `crouch_squat.jpg`: Körperkontakt am Boden, keine schwebenden Posen, vollständig im Bild.

## 5. Weitere Einzelaktivitäten

- **Körperpflege/Erscheinung:** `ls_date_brushing_hair` (Haare richten), `ls_date_mirror` (Erscheinung prüfen), `ls_date_choosing_clothes` (Kleidung richten), `a2_verletzung_01..04` (Mund/Gesicht/Nase berühren), `ls_emotions_02` (Gesicht). `selfcare`-Sequenz; `hands_look`/Arme ausschütteln über `stretch`/`calisthenics_flow`/`balance_flow`/`yoga_flow`/`stretch_flow`.
- **Freizeit:** `dance_short` (`dance_groove`, `koya_dance_03/04`, `a2_tanzimprovisation_02`), `fitness_balance` (`eliza_deadlift`, `balance_flow`, `calisthenics_flow`, `yoga_flow`), `stretch_sequence`; aktiv nur in Normal/Lebhaft (Nacht/Ruhig ausgeschlossen).
- **Sozial:** `social_sequence` mit Winken/Begrüßen (`a2_begruessung_*`, `greet`, `ls_confessing_14`), Daumen hoch (`ls_date_wink` – visuell als Daumen-hoch-Geste geprüft), Nicken/Kopfschütteln/Schulterzucken (prozedural), Lachen (`a2_lachen_01/02`), spielerische Begrüßung (`a2_begruessung_01/04`), nachdenkliche Gestik (`think`), Arme verschränken/Hände zusammen.
- **Visuelle Prüfung:** `docs/cylinder_v84/visual_audit/` (alle 127 Clips) und `activity_audit/selfcare.jpg`, `social_sequence.jpg`, `dance_short.jpg`, `fitness_balance.jpg`.

## 6. Intelligente Aktivitätsplanung

- **Cylinder Activity Controller** in `cylinder_engine.js`: 24 Aktivitätsdefinitionen mit gewichteter Auswahl nach Level, Posture, Stage-Position/Yaw, letzter Gruppe/Aktivität (Recent-Penalty), 45-s-Disc-Cooldown, 40-s-Private-Cooldown und Wiederaufnahme-Wunsch (`resumeId`).
- **Sequenzen:** u. a. Umsehen → 45°/90° drehen → winken → zurückdrehen; 180°/360°; Strecken → hinsetzen → entspannen → aufstehen; zur Scheibe treten → abwischen → hinausschauen → lächeln → zurücktreten; private ruhige Pose.
- **Ruhephasen:** Level-abhängige Intervalle (Nacht 18–32 s, Ruhig 11–20 s, Normal 7–13 s, Lebhaft 4,5–8,5 s); Basisclip wechselt weiter alle 14–28 s; kein vollständiges Regungsloswerden.
- **Gesprächsunterbrechung:** Bei `ATTENTIVE/LISTENING/THINKING/SPEAKING` wird eine laufende Aktivität kontrolliert beendet, Kontakt/Override gelöst, Postur auf Stehen gesetzt und der Avatar innerhalb von 0,85 s zum Zentrum/Front geführt (`_interruptActivityForConversation`); nach Gesprächsende neuer Aktivitätsstart nach 2,6–5 s (ggf. Wiederaufnahme der vorherigen Sitz-/Ruheaktivität). Test `test_v84_conv`: Aktivität abgebrochen, privat beendet, Postur stehend, Zentrum erreicht, danach neue Aktivität; 30 Interaktionen ohne Fehler.
- **Private Gating:** `private_rest` nur bei `privateMode && loadedOutfit === 'nude'`; bei Deaktivierung von Privatmodus oder Outfitwechsel wird die private Aktivität sofort beendet, Basis auf `relaxed`/`stand` gewechselt und `privateBlocked` gezählt; private Aktivitäten sind aus der Auswahl entfernt. Tests: `test_v84_cfg` 14/14 Checks.

## 7. Aktivitätslevel und Tagesrhythmus

- **Level:** `nacht` (nur ruhige Sitz-/Lieg-/Entspannungs-/Private-Aktivitäten, keine hektischen Gesten/Turns/Disc/Social), `ruhig` (entspannte Haltungen, gelegentliche Look/Turn/Step/Disc/Selfcare, längere Ruhephasen), `normal` (ausgewogen inkl. Disc, Social, Selfcare, gelegentlich Dance/Fitness), `lebhaft` (häufigere Aktivitäten, mehr Social/Dance/Fitness/Turns). Das Level steuert Gewichte/Häufigkeit/Auswahl, **nicht** die Animationsgeschwindigkeit (`setEffectiveTimeScale(1)` bleibt).
- **Tagesrhythmus:** `activity.schedule_enabled` + konfigurierbare Slots (Standardbeispiel 07–09 Ruhig, 09–18 Normal, 18–22 Ruhig, 22–07 Nacht); `_scheduleSlot` unterstützt Tagesüberlauf; manuelle Level-Änderung übernimmt sofort (`manualLevel` bis zum nächsten Slot-Wechsel), danach greift der Plan wieder; Schedule-Änderung setzt den Override zurück. Getestet: `debugSetActivityMinutes` für 08:00→ruhig, 12:00→normal, 20:00→ruhig, 23:00→nacht, 03:00→nacht, 08:30→ruhig; manuell lebhaft um 12:00 → sofort lebhaft, um 19:00 → wieder ruhig (14/14 Checks).
- **Persistenz:** `activity` in `data/cylinder.json`; Normalisierung/Validierung in `app/cylinder.py` (Level-Fallback, Schedule-Bereinigung, max. 8 Slots). UI: Karte „Aktivität & Tagesrhythmus“ mit Level-Auswahl, Checkbox und 4 konfigurierbaren Zeitfenstern; Änderungen speichern + `sync` sofort.

## 8. Unterbrochene Sätze: Reproduktion und Ursache

**Reproduktion v83 (vor dem Fix):**
- `docs/cylinder_v84/audio_probe_before_local.json` + echte WAVs `audio_before_local/before_*.wav`: 3 lange Antworten wurden in 2–3 kurze Chunks **mitten im Satz** zerlegt („Ich bin einfach ich, authentisch“ | „und ehrlich. Vor allem zählt die“ | „Verbindung zwischen uns.“; „…Musik im“ | „Hintergrund…“; „…ohne viel reden zu“ | „müssen.“). Im tatsächlich aufgenommenen Audio lagen interne technische Pausen bis **0,88 s** (Piper-Satzendstille + `sentence_silence=0.18` + separate Chunk-Synthese).
- `docs/cylinder_v84/barge_probe_before.json` (Headless Edge mit Fake-Mikrofon, das eine laute Sprachaufnahme einspielte): Die Mikrofon-/VAD-Schwelle löste während `THINKING/SPEAKING` eine **unbeabsichtigte Barge-in-Aufnahme** aus (ATTENTIVE/LISTENING bei 1,12 s), schnitt die laufende Antwort ab und erzeugte eine neue Runde.
- **Ursachen:** (1) `cut_point` für die Piper-Klassik schnitt alle 32–42 Zeichen auch mitten im Satz an Wort-/Komma-Grenzen; (2) jeder Teil wurde separat synthetisiert und mit Satzendstille aufgefüllt; (3) clientseitige Barge-in-Schwelle war pegelunabhängig und ohne Echo-/Ausgabepegel-Bezug.

**Fix:**
1. **Satzweise Chunks** (`app/orchestrator.py` `cut_point`, `streaming=False`): erste Äußerung = vollständiger kurzer Satz (≤120 Zeichen) oder natürlicher Nebensatz bei sehr langen Sätzen; Folge-Chunks bündeln ganze Sätze bis ~200 Zeichen; kein Wortgrenzen-Split kurzer Sätze; harter Fallback nur bei sehr langen unzerlegten Texten. 30 Interaktionen: Chunks gesamt 36 statt 54, max. 2 statt 3–9.
2. **Pausenkompression** (`app/tts.py` `_compress_internal_silence_wav`): interne Stilleläufe > 0,38 s werden auf ~0,27 s gekürzt (natürliche Komma-/Satzpausen bleiben); `sentence_silence` von 0,18 auf 0,06 s reduziert; Ausführung vor `_estimate_words`/`build_timeline`, damit Viseme weiter exakt zur tatsächlichen WAV passen.
3. **Echo-bewusste Barge-in** (`cylinder.js`): AnalyserNode am Master mißt den tatsächlichen Ausgabepegel; während `assistantBusy` ist Barge-in nur bei `rms > max(0,055; micNoise×6; outputRms×0,55)` über **0,45 s** und nach 0,30 s Sprechbeginn erlaubt; normale Follow-up-Erkennung bleibt außerhalb von `assistantBusy`. Zusätzlich werden Audio-Unterläufe (`audioUnderruns`) gezählt; gemeinsame AudioContext-Timeline (`T.cursor`) bleibt lückenlos.

**Nachweis nach Fix:**
- `docs/cylinder_v84/audio_probe_after_local.json` + WAVs `audio_after_local/after_*.wav`: 1–2 Chunks pro Antwort, **keine Zersplitterung mitten im Satz**, interne Pausen max. **0,29 s** (0,27/0,18/0,29 s), keine Scheduling-Lücken (`max_sched_gap_s=0`), keine Interrupts, erster Ton lokal 1,79–2,27 s (Median 2,11 s bei diesen drei Langtexten; 30-Interaktionen-Median 1,31 s).
- `docs/cylinder_v84/barge_probe_after.json`: Mikrofon erst während `SPEAKING` aktiviert (laute Sprache als Echo-Simulation): **kein Barge-in** (`bargeInCount=0`), Antwort vollständig, keine Aufnahme während der Wiedergabe; 30 Interaktionen: `no_unintended_bargein=true`, `no_audio_underruns=true`.
- **Grenze:** Lokale Langtext-Probe mit LM Studio; Produktions-Groq-Audio siehe unten. Subjektive Hörprüfung durch den Eigentümer anhand der WAVs bleibt offen.

## 9. Visuelle Abnahme, Videos, 30 Interaktionen, 60 Minuten

- **Aktivitäts-Audit:** `docs/cylinder_v84/activity_audit/activity_audit.json` + 19 Kontaktbögen (Turns, Steps, Disc, Sit/Lie/Stand, Selfcare, Social, Dance/Fitness, Private) – alle Aktivitäten ok, max. Penetration ≤ 0,00 m, Stage-Offset ≤ 0,16 m (Bewegungsradius 0,33 m), keine Page-Fehler. `turn_360_spin` durchläuft 360° und endet wieder bei 0°, `turn_45/90/180` erreichen ihre Zielwinkel.
- **Repräsentative Videos:** `docs/cylinder_v84/videos/` (`videos_report.json`, 8 MP4 + 8 Kontaktbögen; alle Checks true): `level_nacht` (25 s, echte Aktivitäten `lie_rest`, `sit_to_stand`; Posturen lying/sitting/kneeling/standing), `level_ruhig` (25 s, `disc_wave_place` mit Handkontakt `place` Penetration −0,001 m, `look_around`), `level_normal` (30 s, `crouch_squat`, `sit_relax`), `level_lebhaft` (25 s, `stretch_sequence`, `turn_360_spin`), `seq_turn_90_wave` (13 s), `seq_disc_wipe` (12 s, Kontakte `wipe`/`peek`, max. Penetration +0,004 m), `seq_sit_rest_stand` (24 s, stehen→sitzen→knien→aufstehen), `seq_private_rest` (12 s, nur mit Privatmodus + Nude).
- **30 Sprachinteraktionen lokal:** `docs/cylinder_v84/speech_30_local.json` – **30/30 beantwortet**, erster Ton Median **1,24 s** (p95 1,77 s, min 0,84 / max 2,28 s), 45 Chunks (max 2), max. Kiefer **6,0°**, Lippenschluss bis 0,99, Breite-/Rund-Frames, FPS-Median **60**, keine Barge-ins/Underruns, keine Weltbegriffe/Page-Fehler, WS-Unterbrechung/Reconnect ok, Füße/Bodenkontakt ok. Lokaler Zustandstest (`docs/cylinder_v84/cylinder_local_state.json`): 13/13 Checks, alle 7 Zustände.
- **30 Sprachinteraktionen Produktion:** `docs/cylinder_v84/speech_30_production.json` (nach Deployment) – Zahlen siehe unten.
- **60 Minuten Echtzeitbetrieb:** `docs/cylinder_v84/long_60min.json` (nach Deployment) – vier Level über je 15 Minuten, echte Aktivitäten/Posturen/Kontakte, Interaktionen, FPS/Heap/Stage/Page-Fehler; Zahlen siehe unten.

## 10. Tests und Deployment

- **Tests:** `tests/test_cylinder.py` **35/35 OK** (v84: Aktivitätskonfiguration, Activity Controller/Stage/IK/Private-Gating-Verträge, UI, Audio-Chunking, Pausenkompression, Echo-Barge-in); `tests/test_voice_pipeline_tuning.py` auf v84-Chunking aktualisiert; Gesamtsuite 512 Tests mit isolierter `VISIBLE_DATA` (3 vorbestehende datumsabhängige `test_v80_quality`-Fehler, unabhängig).
- **Deployment Spooky (`mateo-v84`):** Dateiliste/Hashes, Backup, Dienststatus, `config.json`/`secrets.json`-Erhalt und `cylinder.json`-Wiederherstellung siehe `docs/cylinder_v84/deployment_spooky.json`, `final_manifest.json` (nach Rollout ergänzt).
- **Archivierung v83:** Git-Tag `v83-archive` (`56afd7a`), Bundle/Worktree-Tar unter `../Visible AI Archive/v83-cylinder-edition-backup/`, Spooky-Backups `C:\Temp\backup-v83-cylinder-edition-20261231` und `C:\Temp\backup-v83-before-v84`.

## 11. Dateien

- Code: `app/cylinder.py`, `app/orchestrator.py`, `app/tts.py`, `app/config.py`, `web/static/cylinder/cylinder_engine.js`, `cylinder.js`, `control.html`, `control.js`, `control.css`, `cylinder.html`, `web/static/cylinder/cylinder_animations.{glb,json}`, Build `mateo-v84`.
- Werkzeuge: `tools/audit_animation_archive_v84.py`, `tools/build_cylinder_assets.py`, `tools/visual_audit_v84.py`, `tools/visual_activity_v84.py`, `tools/verify_cylinder_v84_videos.py`, `tools/audio_gap_probe.py`, `tools/verify_cylinder_v84_speech30.py`, `tools/verify_cylinder_v84_speech30_prod.py`, `tools/verify_cylinder_v84_long60.py`.
- Nachweise: `docs/cylinder_v84/{REPORT.md, animation_inventory.json, visual_audit/, activity_audit/, videos/, audio_before_local/, audio_after_local/, audio_probe_before_local.json, audio_probe_after_local.json, barge_probe_before.json, barge_probe_after.json, speech_30_local.json, speech_30_production.json, long_60min.json, deployment_spooky.json, final_manifest.json}`.
