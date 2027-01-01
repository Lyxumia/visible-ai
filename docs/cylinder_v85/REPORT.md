# Cylinder Edition v85 – Abschlussbericht (Build `mateo-v85`, 31.12.2026)

> **Hinweis (v86, 01.01.2027):** Die in diesem Bericht beschriebene v85-Körperbehaarung wurde vom Eigentümer als künstlich/flächendeckend abgelehnt. Sie wurde vollständig aus dem Produktivpfad entfernt; die ursprünglichen Hautmaterialien sind wiederhergestellt, und v86 ersetzt sie durch ein deutlich subtileres, anatomisch geführtes Verfahren. Dieser v85-Bericht bleibt als historischer Nachweis erhalten.


Branch: `opencode/cylinder-edition` · Code-Commit: `bbb0db1` · Basis: v84 (`v84-archive`, Commit `ecb73e6`) · v84-Archiv: `../Visible AI Archive/v84-cylinder-edition-backup/` (`v84-opencode-dev.bundle`, `v84-worktree-ecb73e6.tar.gz`), Spooky-Backups `C:\Temp\backup-v84-cylinder-edition-20261231` und `C:\Temp\backup-v84-before-v85`.

Alle Nachweise entstanden mit echten Renderings (Headless Edge/WebGL), echten Videos und der realen Spooky-Produktion. **Ehrliche Grenze:** physisches Zylinderdisplay und iPhone 13 wurden nicht physisch geprüft; die visuelle und auditive Endabnahme durch den Eigentümer anhand der bereitgestellten Dateien bleibt offen.

## 1. Animationspaket v85 und manuelle Bibliothek

- **Kuratiertes Paket:** `web/static/cylinder/cylinder_animations.glb` (**149 Clips, 19,6 MB**) + `cylinder_animations.json` + `docs/cylinder_animation_catalog.json`. Gruppen: `base_stand` 8, `base_sit` 11, `base_lie` 3, `base_kneel` 7, `look` 7, `turn` 4, `step` 3, `stand_up` 3, `stretch` 5, `selfcare` 8, `leisure` 5, `social` 36, `talk` 9, `listen` 10, **`ballet` 10**, **`private` 20**; 33 Clips mit Root-Motion-Kurven.
- **Manuelle Kategorien:** Alltag (31), Gestik & Emotionen (55), Zylinderinteraktionen (Disc-Aktivitäten als manuelle Einträge), Entspannung (19), Yoga (5), Ballett (10), Gymnastik (4), Tanz (5), Privat (20). 10 Ballett-Posen sind statische Posen (`static_pose`, `hold_s = 3 s`), die über die Engine-Haltezeit wiedergegeben werden.
- **Private Auswahl:** auf **20 nicht-explizite Clips** erweitert (`private_14..17, 21, 23, 24, 26, 30, 40, 71, 73, 87, 89, 97, 104, 107, 109, 124, 132`); ausschließlich bei **Privatmodus aktiv + Outfit Nude**. Server- und clientseitige Prüfung; laufende private Clips werden bei Entzug von Privatmodus oder Nude sofort gestoppt und aus Warteschlange/Playlist entfernt; Originalanimationen bleiben unverändert.
- **Steuerung `/cylinder/control`:** Karte „Animationen & Wiedergabe“ mit Kategorie-/Clip-Liste (Auswahl + „Sofort abspielen“), Warteschlange (hinzufügen, nach oben/unten, entfernen, leeren, abspielen), Pause/Fortsetzen/Stopp/Zurück/Weiter, Zurück zu Auto/Live, Wiederholung einzelner Clips oder der gesamten Liste, Playlists speichern/laden/löschen (max. 20 Listen × 60 Einträge, serverseitig normalisiert in `data/cylinder.json`), Statusanzeige mit Clip/Fortschritt/Modus. Manuelle Wiedergabe hat Vorrang vor dem automatischen Activity Controller; bei Gesprächsbeginn wird sie pausiert und danach fortgesetzt.
- **Übergänge:** Haltungswechsel werden über `a2_knien_02` (Stehen→Knien/Sitzen) und `a2_knien_08` (Knien→Stehen, 5,4 s) geblendet; z. B. Schneidersitz → Ballett-Pose → Gymnastik. Video `playlist_transitions.mp4` zeigt den kompletten Ablauf (Stehen→Knien→Schneidersitz→Aufstehen→Ballett→Gymnastik).
- **UI-Nachweis lokal:** Playwright-Test mit getrenntem Anzeige- und Steuerungs-Tab: **24/24 Checks** (Kategorien, Sofortstart Yoga/Ballett, Queue aufbauen/umsortieren/abspielen, Pause/Fortsetzen, Weiter/Zurück, Playlist speichern/laden/löschen, Privat ausblenden/freigeben/widerrufen); 0 Page-Fehler. Lokaler API-/Runtime-Test: **11/11 Checks** (Play, Pause/Resume, Übergang, Ballett-Pose erreicht, Private-Gating, Entzug stoppt, Auto, Playlist). Produktions-UI: `production_verify.json` **49/49 Checks**.

## 2. Yoga, Ballett und Gymnastik

- **Yoga (5):** `breath`, `crossleg`, `stretch_flow`, `balance_flow`, `yoga_flow`; neue Aktivitäten `yoga_sequence`, `yoga_meditation`.
- **Ballett (10):** `ballet_pose_01, 02, 03, 04, 05, 06, 08, 09, 10, 11`; `ballet_pose_02/03/07` wurden auf sitzende Postur korrigiert, `ballet_flow` und `ballet_pose_07` wurden wegen anatomischer Auffälligkeiten aus dem Paket entfernt; neue Aktivität `ballet_sequence`.
- **Gymnastik (4):** `eliza_squats`, `stretch`, `calisthenics_flow`, `eliza_deadlift`; neue Aktivität `gymnastics_sequence`.
- **Visuelle Prüfung:** `docs/cylinder_v85/visual_audit/new_v85_clips.jpg` (alle neuen Clips: passend, nicht explizit); **Videos** `docs/cylinder_v85/videos/` (`yoga_flow.mp4` 9 s, `ballet_pose_04.mp4` 8 s, `gymnastics_calisthenics.mp4` 9 s, `playlist_transitions.mp4` 24 s; `videos.json` mit Zustandsverlauf). Alle Clips sind unabhängig vom Privatmodus in allen Outfits verfügbar.

## 3. Anatomie, Gelenkgrenzen und Kollisionen

- **Werkzeug:** `tools/audit_anatomy_v85.py` prüft alle 149 Clips über 8 Zeitpunkte mit echten Engine-Posen (`debugPlayPose`/`debugPoseMetrics`) auf Self-Penetration (Arm-/Hand-Kapseln gegen Torso/Becken/Oberschenkel), Gelenk-/Handgelenksabweichung, Spine-Twist (rest-relativ), Ellenbogen-/Knie-Faltung, Bodenpenetration und NDC-Bildgrenzen.
- **Korrekturen in der Engine:** großzügige Swing-Twist-Gelenkgrenzen (`_clampJointLimits`), Arm-Kollisionskapseln mit Kapselradien-Reduktion (`_computeSelfPenetration`), Zwei-Knochen-Arm-IK mit Reach-Clamp (`_solveArmIK`), `_applyAnatomy` pro Frame, Bodenkontakt über `_groundPose`.
- **Ergebnis (`docs/cylinder_v85/anatomy_audit.json`):** vorher 7 Clips mit Penetration > 1,5 cm (max **0,054 m**), nachher 5 (max **0,040 m**), **5 Clips korrigiert**. **120 von 149 Clips** sind automatisch zugelassen (`auto_allowed`), **29 ausgeschlossen**: 9 nicht-private Clips mit auffälligem Spine-Twist/Handgelenk/Self-Penetration (`ls_looks_01/03/04`, `ls_random_04`, `koya_dance_03/04`, `ds_smirk_05`, `ballet_pose_03/06`) sowie alle 20 privaten Clips (nur manuell mit Privatmodus + Nude). Fehlerhafte Clips sind aus der automatischen Auswahl entfernt; Katalog und Audit sind synchronisiert.
- **Grenze:** Das Audit ist eine numerische/metrische Prüfung, keine vollständige visuelle Einzelabnahme jedes Frames; verbleibende maximale Penetration 0,040 m bei `ds_smirk_05` (nicht automatisch zugelassen) und 0,03 m in Einzelposen sind dokumentiert.

## 4. Körperbehaarung aller 8 Avatare

- **Werkzeug:** `tools/enhance_avatar_hair_v85.py` erzeugt separate v85-GLBs unter `assets/avatar3d_v85/` (32 Dateien, 161 MB); die Originale in `assets/avatar3d/` bleiben unangetastet. Pro Outfit wird dessen eigenes Body-Mesh (UV-Layout, Skin-Weights, Positionen) verwendet, da die UV-Atlanten je Outfit verschieden sind.
- **Verfahren:** UV-basiertes Malen einzelner Haarsträhnen (2-fach supersampled, antialiased, verjüngt) mit 3D-Wuchsrichtung über Triangle-Jacobians; Hautmaskierung filtert Kleidungsinseln (Tanktop, Shorts) anhand warmer Hautfarbe, Strähnen werden auf die UV-Inseln der Zielregionen geclippt. Regionen: Brust, Bauch, Oberarme, Unterarme, Achseln, Hände, Oberschenkel, Unterschenkel, Fußrücken, Zehen. Bestehende 3D-Achselhaar-Meshes bleiben erhalten; nur die BaseColor-Textur wird als WebP (mit Alpha) im GLB ersetzt.
- **Haarfarben individuell pro Avatar** (aus den eigenen Achselhaar-Materialfaktoren): mateo_busch (64,47,34), mark_phillips (62,47,34), colten_derozen (49,38,31), anton_drieger (84,62,43), jannik_schumann (68,50,35), ian_francis (41,34,28), johnny_schwarz (108,78,50), matthias_schweighoefer (76,55,38).
- **Umfang:** 19.595–41.030 einzelne Strähnen pro GLB (`docs/cylinder_v85/hair_generation_stats.json`), keine flächigen Aufhellungen/Durchdringungen; Vorher-Nachher- und Detailaufnahmen (Brust, Unterarm, Achsel, Unterschenkel, Fußrücken) für alle 8 Avatare in `docs/cylinder_v85/hair_visual/` (8 Nude-Kontaktbögen, 8 Alltag-Vorher/Nachher, 112 Detail-JPGs).
- **Server-Routing:** `/api/avatar/3d/model/{avatar}/{outfit}?cylinder=1` liefert die v85-Variante, `&hair=0` die Original-Variante (Vorher-Vergleich); klassische Ansichten nutzen weiter die Originale. `app/main.py` prüft die Existenz der v85-Datei und fällt sonst auf das Original zurück.
- **Grenze:** Die Verbesserung ist texturbasiert (wie die vorhandene Körperbehaarung); es entstehen keine neuen 3D-Haarmeshes außer den bestehenden Achselhaaren. In extremer Nahaufnahme wirken die Strähnen stilisiert; die vollständige visuelle Abnahme durch den Eigentümer bleibt offen.

## 5. Tests

- **Cylinder-Tests:** `tests/test_cylinder.py` **42/42 OK** (neu `CylinderV85Tests`: Katalog/Private/`auto_allowed`-Synchronität, Engine-Manual-/Playlist-/Private-/Anatomie-Verträge, Server-Commands/Playlists/Hair-Routing, Control-UI, Tailscale-Sync-Verträge, Hair-Assets, Generator-Tool).
- **Gesamtsuite mit isolierter `VISIBLE_DATA`:** **519 Tests**, 516 bestanden, **3 vorbestehende datumsabhängige `test_v80_quality`-Fehler** (unverändert, unabhängig von v85). Build-/Cache-Versionstests auf `mateo-v85`/`app.js?v=85` aktualisiert; `web/app.js` und `web/static/app.js` synchron.
- **Produktionsprüfung Spooky:** `docs/cylinder_v85/production_verify.json` **49/49 Checks** (Build `mateo-v85`, Katalog/Private, Hair-Routing `hair=0` vs. v85, Hörprobe DE/ES, Privatmodus/Outfits, Live-Outfitwechsel, Avatarwechsel, Aktivität/Tagesrhythmus, manuelle Bibliothek/Queue/Playlist/Private-Gating, keine Page-Fehler, Originalzustand wiederhergestellt).
- **Tailscale/HTTPS/WSS:** `docs/cylinder_v85/tailscale_access.json` **18/18 Checks**: MagicDNS-HTTPS-Anzeige/Steuerung/Health 200 mit gültigem Zertifikat (ohne `-k`), Katalog, manuelle Wiedergabe/Pause/Resume/Stopp über HTTPS-Befehl synchron mit echtem Anzeige-Client über WSS, Settings-Sync, WSS-Turn mit deterministischer Zeitfrage + Audio über HTTPS, Secure Context für Safari-Mikrofon. Bestehende Serve-Konfiguration (Port 8443 tailnet only, Ports 8444–8446 erhalten, kein Funnel) unverändert; keine zusätzlichen Schlüssel/Passwörter.

## 6. Deployment Spooky (`mateo-v85`)

- **Dateien:** 48 Laufzeitdateien (16 App/Web + 32 v85-Hair-GLBs), **48/48 SHA-256-verifiziert**; `C:\Temp\v85-update.zip` 108,8 MB; Backup `C:\Temp\backup-v84-before-v85` (app, web, data/config.json, data/secrets.json, data/cylinder.json). Details: `docs/cylinder_v85/deployment_spooky.json`, `final_manifest.json`.
- **Datenerhalt:** Aktueller Produktionsstand vor Rollout gesichert und nach Dienststart/Tests byteidentisch wiederhergestellt: `config.json` `4F8460FA…` (unverändert, aktiver Avatar `jannik_schumann`/Nude/Privatmodus), `secrets.json` `8029FB15…` (unverändert), `cylinder.json` `3E95D1A9…` (nach Tests aus Backup zurückgespielt). Keine Schlüssel-/Anmeldemaske; bestehende `/`- und `/admin`-Anwendungen unangetastet.
- **Dienst:** `VisibleAI` Running, `/api/health` `status=ok`, `web_build=mateo-v85`, `/cylinder` und `/cylinder/control` 200.

## 7. 60-Minuten-Echtzeitlauf Produktion

- **Nachweis:** `docs/cylinder_v85/long_60min.json` (Screenshots `docs/cylinder_v85/long60/`), reale Spooky-Produktion `mateo-v85` über MagicDNS-HTTPS, Headless Edge/WebGL 800×1280, echte Wanduhrzeit.
- **Dauer/Stabilität:** **3594,0 s** (59:54 min, Abbruch bei 3600-s-Ziel minus 5 s Karenz), **357 Proben**, FPS-Median/p95 **60** (Min 58, Max 62), durchgehend Bewegung (Median 0,0142 m/s, Min 0,0021 m/s), 4 Draw Calls / 68.667 Dreiecke / 6 Texturen, JS-Heap 141 MB Start → 33 MB Ende (Max 141 MB), **0 Page-Fehler**, **0 Barge-ins**, **0 Audio-Underruns**.
- **Automatik:** alle **vier Level** (normal→lebhaft→ruhig→nacht, je 15 min), **18 Aktivitäten** aus **12 Gruppen** (u. a. `yoga_sequence`, `ballet_sequence`, `disc_knock`, `disc_wipe_full`, `turn_180_look`, `social_sequence`, `dance_short`, `lie_rest`, `kneel_sequence`), **4 Posturen** (standing/sitting/kneeling/lying), Kontakte `knock`/`peek`/`wipe`, max. Stage-Offset **0,16 m**, max. Kontaktpenetration **0,00 m**, `footY=0`, alle Kontakte geerdet, **788 Blinks**, Zustände IDLE/REACTING/RESTING.
- **Manuelle Wiedergabe im 60-min-Lauf:** 3 manuelle Phasen über HTTPS-`/api/cylinder/command` (Playlist 4 Einträge `crossleg`→`ballet_pose_04`→`calisthenics_flow`→`yoga_flow` mit LoopAll; Playlist 3 Einträge mit LoopAll; Einzelclip `yoga_flow` mit LoopClip), **56 Proben** mit aktiver manueller Wiedergabe, beobachtete Clips `crossleg`, `ballet_pose_04`, `calisthenics_flow`, `yoga_flow` sowie Übergänge `a2_knien_02`/`a2_knien_08`; Pause/Fortsetzen, zwei `Weiter`-Befehle (Indexwechsel in den Proben bestätigt), zwei `Zurück`-Befehle, Auto-Rückkehr nach jeder Phase (3/3) und Wiederholung (LoopAll + LoopClip) belegt. **Ehrliche Präzisierung:** Die `Zurück`-Wirkung wurde im 10-s-Probenraster durch die 3-s-Haltezeit der Ballett-Pose und Auto-Advance überholt; `Weiter`/`Zurück` wurden direkt im Produktions-UI-Test (`production_verify.json` 49/49, `manual_next_to_ballet`/`manual_prev_back`) und im lokalen UI-Test (24/24) bestätigt.
- **Interaktionen:** zwei echte deterministische Zeitfragen über die Produktion: „Wie spät ist es?“ → **1,19 s** erster Ton, „Es ist 18:25 Uhr.“; „Wie viel Uhr ist es?“ nach 15 min → **1,85 s**, „Es ist 18:39 Uhr.“ (ohne LLM-Kontingent).

## 8. Grenzen

- Kein physisches Zylinderdisplay und kein physisches iPhone 13; alle Browser-/Produktionsnachweise mit Headless Edge/WebGL auf dem Mac gegen die reale Spooky-Produktion.
- Groq-Smart-Tageskontingent war am 31.12.2026 nahezu erschöpft (`requests_remaining 2`); kein neuer 30er-Produktions-Sprachlauf in v85 (Sprachpipeline/Piper unverändert aus v84, lokale 30/30- und Produktionsnachweise aus v84 gelten weiter). Deterministische Zeitfragen im Tailscale-/60-Minuten-Test belegen die Produktions-Sprachkette ohne LLM-Kontingent.
- Anatomie-Audit und Haarprüfung sind metrische bzw. stichprobenartige visuelle Nachweise; die vollständige visuelle/auditive Endabnahme durch den Eigentümer bleibt offen.

## 9. Dateien

- Code: `app/cylinder.py`, `app/main.py`, `app/config.py`, `web/static/cylinder/cylinder_engine.js`, `cylinder.js`, `control.html`, `control.js`, `control.css`, `cylinder.html`, `web/static/cylinder/cylinder_animations.{glb,json}`, Build `mateo-v85`.
- Werkzeuge: `tools/build_cylinder_assets.py`, `tools/audit_anatomy_v85.py`, `tools/enhance_avatar_hair_v85.py`, `tools/verify_cylinder_v85_prod.py`, `tools/verify_cylinder_v85_tailscale.py`, `tools/verify_cylinder_v85_long60.py`.
- Nachweise: `docs/cylinder_v85/{REPORT.md, anatomy_audit.json, hair_generation_stats.json, hair_visual/, visual_audit/, videos/, videos.json, production_verify.json, production_control.png, tailscale_access.json, long_60min.json, long60/, deployment_spooky.json, final_manifest.json}`.
