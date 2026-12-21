# Sanierung v62/v63 (Build `mateo-v63`, lokaler Arbeitsstand)

Stand: 21.12.2026 · Branch `opencode/v62-fix` · lokaler Arbeits-Worktree
**Nicht auf Spooky deployt.** Die Produktion bleibt unverändert auf dem zuletzt ausgerollten Stand (`mateo-v61`); eine Veröffentlichung erfolgt ausschließlich nach ausdrücklicher Freigabe.

## 1. Behobene Restmängel aus v61

- **Eichel-/Penis-Haare (Colten, Jannik, Mateo, Matthias):** Ursache waren 3D-Haarkarten im `LegHair`-Mesh, die auf Becken/Oberschenkel gewichtet sind und den langen Basis-Penis überlagerten. `Avatare/Skripte/avatar_glans_fix_v62.py` entfernt in allen `LegHair_*`-Varianten aller acht Avatare jede Hair-Card-Komponente, die penis-/hoden-gewichtet ist oder weniger als 10 mm von der Penis-/Eichelgeometrie (Basis + Nude) entfernt liegt. Zusätzlich wurden die Nude-Inseln von Jannik und Anton von gemalten Resthaaren befreit. Die erhaltenen Schamhaar-Karten auf dem Schamberg bleiben unangetastet. Alle betroffenen GLBs (18) wurden neu exportiert; WebGL-Nahaufnahmen und EEVEE-Kontaktbögen zeigen keine Haare mehr an Eichel oder Schaft.
- **Penisform Colten/Mateo:** Die Basis-Geometrie war unverändert wie in der ersten Version; die Deformation entstand durch die überlagernden Haar-Karten und die v51–v61 fehlerhafte Basis-Atlaszuweisung. Nach dem Trim und dem korrekten Basis-Atlas entspricht die Darstellung wieder der ersten Version.
- **TINISIMS Geste 2:** Beide Oberarme werden nun gespiegelt um ±28° um die Vorwärtsachse im Parent-Frame korrigiert (`b__R_UpperArm__` −28°, `b__L_UpperArm__` +28°). Die Ray-Cast-Metrik (`_debugArmTorsoRay`, nur mit `opts.armRay`) zeigt bei allen acht Avataren 0 innenliegende Armvertices (Matthias: 1 unkritischer Schultergelenk-Vertex); Kontaktbögen über 24 Frames zeigen die Arme vor dem Bauch.
- **Matthias-Hose im Basismodell:** Der ursprüngliche Basis-Atlas enthält gemalte schwarze Shorts. Für Matthias’ `basis`-Export verwendet der nicht-penile Body-Materialslot jetzt wieder den bereinigten Nude-Atlas; der separate Penis-Materialslot bleibt `matthias_penis_v60`. `assets/avatar3d/matthias_schweighoefer_basis.glb` wurde neu exportiert; die WebGL-Prüfung zeigt keine Hose, keine Eichel-Haare und eine unveränderte Penisform.
- **Modusauswahl sprang zurück:** Die Clienteingabe wird nun optimistisch gehalten (`modeWanted`/`modeHoldUntil` in `web/app.js`), bis der Server denselben Modus bestätigt; veraltete `living_state`-/`mode`-Nachrichten überschreiben eine frische Auswahl nicht mehr. Das gilt für Living Mode (Manuell/Living/Pausiert) und den Wiedergabemodus (Auto/Lokal/Server-Video). Ein Verbindungs-Reset sendet den gewählten Modus erneut. Browserprüfung mit schnellen Wechseln (Living→Pausiert→Manuell→Living innerhalb von 40-ms-Schritten) hält den letzten Modus stabil.

## 2. Grundlegende Sanierung

### 2.1 Animationen: kuratierte Auswahl statt 481 Varianten

- **Bestand archiviert:** Der vollständige v53-Katalog (481 öffentliche + 41 private Aktivitäten) bleibt in `web/static/avatar3d/activities_archive_v62.json` erhalten. Nichts wurde unwiederbringlich gelöscht.
- **Aktives Angebot:** `web/static/avatar3d/activities.json` enthält jetzt **91 öffentliche + 41 private = 132 Aktivitäten** in 14 Kategorien. `web/static/avatar3d/curated_manifest.json` dokumentiert die 91 aktiven und 390 archivierten öffentlichen IDs; `tools/curate_activities_v62.py` reproduziert die Auswahl.
- **Entfernte Problemfälle (Beispiele):** T-Pose-artige Clips (`fitness_dumbbell`, `bad_shave`, `bad_shave_talk`, `bad_care`), verrenkte Pose (`ballet_pose_04`), stehend auf dem Sofa (`stormi_idle_01`), unpassende Sitz-/Telefonposen (`ls_sit_chair_04`, `a2sit_sitznickerchen_01`, `ls_phone2_04/05/07`), seitliche Bettposen (`a2lie_aufwachen_04`), geknickte Ouija-Posen (`a2_ouija_01/02`) sowie redundante Library-Varianten. Die übrigen 91 öffentlichen Clips decken Grundhaltungen, Sitzen/Ruhe, Gesten, Gespräch, Beziehung, Emotionen, Telefon, Gehen, Alltag/Schlaf, Fitness, Tanz, Ballett und Bad ab.
- **Sichtprüfung:** Alle 91 aktiven öffentlichen Clips wurden im echten WebGL-Renderer (Edge/Chromium + SwiftShader, lokaler Testserver) als Kontaktbögen mit drei Zeitpunkten gerendert und gesichtet. Zusätzlich wurden alle 91 Aktivitäten per echtem DOM-Klick gestartet (Jannik: 91/91 OK, 0 Fehler, 0 Page-Errors), für alle acht Avatare sechs repräsentative Clips je Avatar (48/48 OK) und die 41 privaten Clips per `debugPose` geladen (41/41 vorhanden). In einem früheren Zwischenstand wurden zudem 105 Clips × 8 Avatare = 840 Kombinationen geprüft (0 fehlende Clips); die finalen 91 sind eine Teilmenge davon.
- **Übergänge:** Im Living Mode werden Posenfamilien nicht mehr hart abgeschnitten (`mixer.stopAllAction` entfällt dort); der Crossfade beträgt 0,70 s (manuell 0,32 s). Das Lade-Overlay erscheint erst nach 280 ms, damit gecachte Outfit-Wechsel nicht flackern.

### 2.2 Szenen und Szenenzuordnung

- Jede öffentliche Aktivität hat eine feste Szene; `startGalleryActivity` schaltet die Szene automatisch passend zur Aktivität. Fitness-Clips laufen nur im Fitnessstudio mit Workout-Effekt, Bad-Clips nur im Badezimmer, Bett-Clips nur im Schlafzimmer.
- **Schlafzimmer:** `reclined` war fälschlich als `bed_edge` (Sitzen auf der Bettkante) gemappt und wurde auf `bed_flat` (Liegen auf dem Bett) korrigiert. Alle aktiven Bett-Clips sind Liege-/Aufwachposen (`a2lie_*`, `ls_waking_up_*`, `reclined`); keine stehenden oder tanzenden Clips im Schlafzimmer.
- **Living-Mode-Pools:** `PHASE_POOLS`, `SHARED_POOLS`, `DEFAULT_MUSIC_PLAYLIST` und der Paar-Katalog (`pair_animations.json`, 171 Paare) referenzieren ausschließlich aktive Aktivitäten. Der Paar-Katalog wird über `Avatare/Skripte/avatar_pair_catalog.py` reproduzierbar erzeugt; Paare mit archivierten Aktivitäten werden nicht mehr angeboten.
- Die vorhandenen 3D-Szenen (Wohnbereich, Sofa, Schlafzimmer, Fitnessstudio, Badezimmer, Studio) wurden in den Kontaktbögen und Screenshots mitgeprüft; es wurden keine neuen 3D-Möbelmodelle erstellt.

### 2.3 Live Mode

- **Stabiler Modus:** Optimistischer Modus-Hold verhindert Rückspringen bei eintreffenden Statusnachrichten; `interaction_resume_s` wurde von 25 s auf 8 s verkürzt.
- **Unterbrechung/Fortsetzung:** Nach einem Gespräch beendet `resumeLivingAfterTurn()` die Unterbrechung und setzt die laufende Aktivität fort (Restdauer aus `ends_at`, sonst 6 s), ohne den Avatar neu zu laden. `livingNoteInteraction()` hält die Aktivität im Speicher, statt sie zu verwerfen.
- **Keine erzwungenen Reloads:** Der Service Worker navigiert offene Tabs bei einem Update nicht mehr selbst (`client.navigate` entfernt); er sendet nur noch `sw-activated`, der Client wechselt einmalig und gedrosselt.
- **Browserprüfung:** Rapid-Mode-Wechsel enden im zuletzt gewählten Modus; Living-Aktion lief über 5 s stabil (`actionRunning=true`), 0 Flips des Lade-Overlays, 0 Page-Errors; Manuell stoppt den Living-Client sofort.

### 2.4 Benutzeroberfläche (iPhone-first)

- **Aufgeräumte Hauptansicht:** Avatar im Zentrum, schlanke Topbar (technische Chips auf schmalen Geräten ausgeblendet), eine Dock-Leiste mit Chat, großem Mikrofon, Menü, Privatmodus und Einstellungen.
- **Steuerung:** Living-Mode-Leiste (Manuell/Living/Pausiert) ist auf jedem Tab sichtbar; Aktivitäten als kompakte Karten (Titel + Dauer, Sprachbefehl/Editor nur auf Wunsch über „⋯“), Kategorien als horizontal scrollbare Chips. Die Living-Unterfunktionen (Sozialleben, Home Assistant, Playlists, Companion, Tagesplan, Paare) liegen unter „Erweiterte Living-Einstellungen“.
- **Einstellungen:** Nur Gespräch, Wake Word und Profil/Privatsphäre sind direkt sichtbar; Gerät, Wiedergabe, Darstellung, Persönlichkeit, spontanes Verhalten, Garderobe und Status liegen unter „Erweitert“.
- **Sichtprüfung:** Screenshots bei 390×844 (Portrait, Touch, DPR 2), 844×390 (Landscape) und 1280×800 (Desktop): kein horizontaler/vertikaler Overflow, alle Dock-Schaltflächen im Viewport, Sheets vollständig sichtbar, 0 Page-Errors.

### 2.5 Interaktion, Sprache und Privatmodus

- Chatbefehl „Zeig mir Yoga“ startete über denselben Zustandsweg `yoga_flow` in der Fitness-Szene (Lokal-Modus, `running=true`).
- Alle 91 öffentlichen Aktivitäten wurden per UI-Klick gestartet; Szenenwechsel (Studio→Fitness→Sofa→Badezimmer→Studio), Effekte und Rückkehr zum Alltagsoutfit funktionierten ohne Fehler.
- Privatmodus: Nude/Basis sind vor Aktivierung gesperrt; nach Aktivierung ist Basis wählbar; nach Deaktivierung wird sofort auf Alltag zurückgeschaltet und das geschützte Modell verworfen. Die 41 privaten Clips laden im Privatmodus vollständig.
- Mikrofon-/Freisprech-Gating bleibt unverändert abgesichert (Tests und Statusanzeige „Mikrofon aus“).

## 3. Tests

- **Python (isoliertes `VISIBLE_DATA`):** `299/299 OK` inkl. neuem `tests/test_sanierung_v62.py` (Katalog-/Archivzahlen, Szenengating, Pools/Paare, `reclined`-Fix, TINISIMS ±28°, UI-Verträge, Modus-Hold, Resume-Hook, Service-Worker-Vertrag). Bestehende v60/v61-Tests wurden auf die beabsichtigten v62-Änderungen aktualisiert (neue Atlas-Hashes für Jannik/Anton/Matthias, Hair-Card-Zähler, ±28°, v63-Build/Cache-Parameter).
- **Node:** `test_arm_flex.js`, `test_avatar_cache.js`, `test_eye_animation.js web/static/rig.js`, `test_furniture_penetration.js`, `test_jannik_director.js`, `test_mouth_patch.js` OK; `node --check` für `app.js`, `static/app.js`, `avatar3d.js`, `avatar3d_companion.js`, `sw.js`, `jannik.js`, `rig.js` OK.
- **Webkopien:** `web/app.js` == `web/static/app.js`, `web/index.html` == `web/static/index.html`, `web/styles.css` == `web/static/styles.css`.

## 4. Ehrliche Grenzen

- **Kein Deployment:** Der Spooky-PC wurde in diesem Schritt weder verändert noch deployt; die Produktion läuft weiter auf `mateo-v61`. Ein Rollout muss ausdrücklich freigegeben werden.
- **Kein echtes iPhone/Windows:** Geprüft wurde mit Headless-Edge/Chromium + SwiftShader, Touch-Emulation und iPhone-Viewport (390×844 sowie 844×390). Das ersetzt keine physische iPhone-13-Abnahme über Tailscale und keine Windows-Geräteabnahme.
- **Animationen:** Die 91 öffentlichen Clips wurden als Kontaktbögen (drei Zeitpunkte) und per UI-Start geprüft; keine vollständige Motion-Capture- oder Physikvalidierung. Die 41 privaten Clips wurden in diesem Lauf nur auf Laden/Ausführbarkeit geprüft, nicht jeder einzeln visuell neu bewertet. Paar-/Dialog-Clips bleiben Solo-Hälften; einzelne Clips mit Requisiten (Telefon) sind Gestik ohne 3D-Requisit.
- **Szenen:** Vorhandene Szenen wurden gesichtet, aber nicht neu modelliert; Möbel bleiben geometrische Näherungen. Die im v59-Bericht dokumentierten weichen Sofa-Polsterüberlappungen einzelner Posen bestehen weiter.
- **Stimme/Latenz:** Keine neue Stimm-/Latenzmessung und keine Audio-Abnahme in diesem Lauf; bestehende Stimmen, Charakter, Erinnerungen und Privatmodus-Schutz blieben unverändert. Keine kostenpflichtigen Dienste/Cloud-APIs verwendet.
