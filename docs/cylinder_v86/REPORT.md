# Cylinder Edition v86 – Korrektur der visuellen Regressionen (Build `mateo-v86`, 01.01.2027)

Branch: `opencode/cylinder-edition` · Basis: v85 (`4a47a4e`) · v84-Archiv: Tag `v84-archive` (`ecb73e6`), `../Visible AI Archive/v84-cylinder-edition-backup/`. v85-Haarentscheidung wurde vollständig zurückgenommen; alle funktionierenden v85-Erweiterungen (Animationsbibliothek, Warteschlangen/Playlists, Aktivitätslevel/Tagesrhythmus, Outfit-/Privatmodus, Sprache/Lippensync, Emotionen, Kalibrierung, Tailscale) bleiben erhalten.

**Ehrliche Grenze:** Alle Nachweise sind echte Headless-Edge/WebGL-Renderings und reale Spooky-Produktionsprüfungen; physisches Zylinderdisplay und iPhone 13 wurden nicht physisch geprüft. Die visuelle Endabnahme anhand der bereitgestellten Bilder/Videos bleibt beim Eigentümer.

## 1. Sofortige Wiederherstellung der ursprünglichen Hautdarstellung

- **Produktivpfad sofort bereinigt:** Unmittelbar nach Auftragseingang wurde `app/main.py` auf Spooky aktualisiert (v85-Hair-Routing entfernt, `/api/avatar/3d/model/...` liefert wieder ausschließlich `assets/avatar3d/` Originale) und der Ordner `assets/avatar3d_v85` aus `C:\Program Files\VisibleAI\assets` nach `C:\Temp\removed-v85-hair-assets` verschoben. Verifiziert: `mateo_busch/alltag?cylinder=1` liefert wieder exakt **8.416.600 Bytes** (Originalgröße, identisch mit `assets/avatar3d/mateo_busch_alltag.glb`).
- **Daten/Originale:** `config.json` (`4F8460FA…`), `secrets.json` (`8029FB15…`) und `cylinder.json` (`3E95D1A9…` – aktueller Nutzerstand) blieben beim Hotfix byteidentisch erhalten; die Avatar-Originale in `assets/avatar3d/` wurden nicht verändert.
- **Codebereinigung:** v85-Generator `tools/enhance_avatar_hair_v85.py` und lokale `assets/avatar3d_v85/` wurden entfernt; der v86-Ladepfad nutzt ausschließlich neue, separat erzeugte `assets/avatar3d_v86/`-GLBs (Originale bleiben Basis). Die v85-Berichte bleiben als historische Negativreferenz erhalten; die abgelehnte Haartextur ist weder im Produktivpfad noch im v86-Paket.

## 2. Natürliche Körperbehaarung v86

- **Werkzeug:** `tools/enhance_avatar_hair_v86.py` (deterministische Seeds via `zlib.crc32`, 3-faches Supersampling, WebP-q94). Je Avatar × Outfit (8×4 = **32 GLBs** in `assets/avatar3d_v86/`) wird das outfit-eigene Body-Mesh (UV, Positionen, Normals, Skin-Bones) verwendet.
- **Prinzip:** Die Originaltextur bleibt vollständig erhalten; hinzugefügt werden ausschließlich wenige feine, gebogene, verjüngte Einzelhaare mit **anatomischen Dichtefeldern** und **Wuchsrichtungen** (3D→UV über Triangle-Jacobian). 90 % der Strähnen folgen vorhandenen Haarbereichen der Originaltextur (Distanzfeld, `0.32 + 0.68·exp(-d/2.2)`), nur ein kleiner weicher Anteil ergänzt saubere Haut in anatomischen Zonen. Haarfarbe kommt aus den avatar-eigenen Achselhaar-Materialien bzw. lokal gemessenen Original-Haarpixeln und wird auf sauberer Haut mit dem lokalen Hautton gemischt (keine harten dunklen Striche).
- **Regionale Differenzierung:**
  - **Brust:** weiche, individuelle Pectoral-/Sternumzonen (Masken um ±0.068 m / Sternumband), Dichte aus vorhandener Brustbehaarung je Avatar.
  - **Bauch:** Konzentration entlang der Mittellinie (Gauß-Profil um x=0, verbreitert am Nabel), Flanken nur 5 %.
  - **Schultern/Oberarme:** Schultern bewusst ausgespart (0), Oberarme nur 7–36 Strähnen (sehr sparsam).
  - **Unterarme:** 344–1.153 klar erkennbare Einzelhaare, außenseitig/dorsal dichter, Wuchsrichtung zum Handgelenk.
  - **Achseln:** **keine Texturbemalung**; die vorhandenen 3D-Achselhaar-Meshes (3 Materialstufen je Avatar) bleiben unverändert erhalten (`armpit_raised`-Vergleich).
  - **Beine:** Oberschenkel 1.359–1.871, Unterschenkel 1.084–1.551 Strähnen, Dichte nach unten/außen zunehmend, Innenschenkel und Hüfte reduziert; Wuchsrichtung abwärts.
  - **Fußrücken/Zehen:** nur 21–72 bzw. 23–58 kurze feine Härchen auf der Oberseite, Wuchsrichtung zu den Zehen; keine flächige Verfärbung.
  - **Hände:** praktisch unbehaart (0–1 Strähnen), ursprüngliche Handstruktur bleibt.
- **Umfang (Nude):** 3.228–5.096 Strähnen pro GLB (Matthias 3.228, Mateo 5.096); Outfit-Varianten analog skaliert nach sichtbarer Hautfläche (`docs/cylinder_v86/hair_generation_stats.json`).
- **Nachweise:** `docs/cylinder_v86/hair_visual/` – für alle 8 Avatare je Vorher (Original `?hair=0`) / Nachher (v86) in identischen Kameras: `full`, `chest`, `belly`, `arm`, `forearm`, `armpit_raised`, `legs`, `foot`, `back` (144 Einzelbilder JPG), 8 Kontaktbögen `<avatar>_before_after.jpg` und `overview_all_avatars.jpg`. Sichtprüfung: Hautton/-struktur unverändert, keine Flächen/Flecken, Übergänge weich, Schultern sauber, Achseln mit erhaltener 3D-Haarstruktur, Unterarme/Fußrücken dezent einzeln erkennbar.
- **Grenze:** Die Ergänzung ist texturbasiert (feine Einzelsträhnen) und bewusst subtil; sie ist keine neue 3D-Haargeometrie außer den bestehenden Achselhaaren. In extremer Makro-Nahaufnahme bleibt die Textur-Natur sichtbar; Darstellungsqualität hatte Vorrang vor Strähnenanzahl.

## 3. Bewegungsanatomie – Ursachen und Korrekturen

Die visuelle Prüfung (Kontaktbögen + Vorher/Nachher unter identischen Bedingungen) zeigte drei konkrete technische Ursachen der anhaltend unnatürlichen Bewegungen, die die bisherigen numerischen Audits nicht erkannt hatten:

1. **three.js r128 PropertyMixer überspringt unveränderte Tracks – Engine-Reset löschte konstante Posen (Hauptursache).**
   - Die Engine setzte vor jedem `mixer.update` alle procedural gesteuerten Knochen (`Spine0/1/2`, `Neck`, `Head`, `Clavicles`, Gesicht) auf die Ruhepose zurück. three.js r128 schreibt einen Track aber nur, wenn sich sein Wert gegenüber dem vorherigen Accumulate unterscheidet (`PropertyMixer.apply`). Konstante/gehaltene Tracks (Körperhaltung, Kopf, Schultern, statische Posen, gehaltene Gesten) wurden dadurch **jeden Frame wieder gelöscht**; gleichzeitig konnten additive Procedural-Offsets auf gehaltenen Tracks stehen bleiben.
   - **Sichtbare Folge:** Steife, symmetrische Grundhaltungen; verlorene Rumpf-/Kopf-/Schulterhaltung; bei `ballet_pose_04` wurde der Körper aufrecht/T-Pose-artig verzerrt (Vorher-Bild in `movement_visual/ballet_pose_04_before_after.jpg`), obwohl die Bein-/Arm-Tracks korrekt waren.
   - **Fix:** `_forceMixerWrite()` leert vor jedem `mixer.update` die Compare-Slots der PropertyMixer-Puffer (NaN), sodass der Mixer **alle** Clip-Tracks inklusive Konstant-/Halte-Tracks jeden Frame neu schreibt. Reihenfolge: Reset der procedural besessenen Knochen → Force-Write → `mixer.update` → additive Procedural-Ebenen. `debugPlayPose` nutzt denselben Pfad.
2. **v85-Gelenkgrenzen und Auto-IK waren anatomisch kontraproduktiv.**
   - `_clampJointLimits` begrenzte die lokale Quaternion-Differenz zur Ruhepose; darin ist bei diesem Rig die Unterarm-/Hand-Twist-Rotation enthalten. Schon bei natürlicher gestreckter Haltung lag die Unterarm-Differenz über 163°, weshalb der Clamp Arme künstlich um ~13° beugte und Handgelenke/Rumpf verdrehte. Der automatische Self-Penetration-IK-Push und das Reach-Clamping konnten Arme zusätzlich unvermittelt wegziehen.
   - **Fix:** v86 deaktiviert `_clampJointLimits` und den automatischen Self-Penetration-/Reach-IK im Regelbetrieb (`anatomy = { enabled: false, limits: false }`); die Funktionen bleiben nur als Debug-/Audit-Werkzeuge erhalten. Stattdessen wurden Clips visuell kuratiert und der Kontakt-IK gezielt anatomisch korrigiert.
3. **Kontakt-IK mit falscher Seitensignatur und ohne Handorientierung.**
   - `sign` war für rechts/links invertiert (rechte Hand wurde zur linken Körperhälfte über die Brust gezogen); zusätzlich zeigte die Hand in Verlängerung des Unterarms (Finger durch die virtuelle Scheibe, Penetration bis 6 cm, gekreuzte Arme vor dem Gesicht).
   - **Fix:** korrekte Seite (L=+X, R=−X), Ellenbogen-Pole nach außen/unten, anatomische Handorientierung (Handfläche zur Scheibe, Finger leicht nach oben bei Klopfen/Wischen/Anlegen; Schrägstellung/Schirmung der Stirn bei `peek`), angepasste Handgelenk-Ziele. `movement_visual/disc_wipe_before_after.jpg`/`disc_knock_before_after.jpg`: Arm bleibt auf der richtigen Seite, natürliche Ellenbogenbeugung, Handfläche an der Scheibe; `contactPenetration` im lokalen Lauf zwischen −0,05 und +0,03 m (statt +0,06 m) mit `place/wipe/knock/peek`.
4. **Falsche Idle-Basisauswahl:** `a2_gehstil_01/02` (Geh-Clips) standen in der Gruppe `base_stand` und wurden als zufällige Grundanimation gewählt → Avatar lief im Stand. In v86 sind beide in Gruppe `step` verschoben; `_changeBaseClip` schließt Bewegungsclips zusätzlich defensiv aus. Idle-Basis sind nur `stand`, `breath`, `relaxed`, `weight_shift`, `gaze`, `stormi_idle_01`.

### Natürliche Grundhaltung (`_applyNaturalIdle`)

- Für alle 8 Avatare wird auf stehenden Idle-Basisclips eine weich eingeblendete, **pro Avatar deterministisch variierte** entspannte Haltung addiert: Schultern leicht abgesenkt und asymmetrisch, Oberarme nah am Körper, Ellenbogen leicht (~7–13°) gebeugt, Handgelenke neutral, Finger gestaffelt leicht gekrümmt mit langsamem Mikro-Wobble, Becken leicht seitlich/gedreht (Gewichtsverlagerung), Standbein weich, freies Bein leicht entspannt, Füße leicht ausgedreht, natürliche Kopfneigung/-drehung; Atmung/Sway der bestehenden Ebenen bleiben aktiv.
- Die Haltung blendet bei Gesten, Aktivitäten, manuellen Clips und Kontakt-IK innerhalb ~0,2 s aus (`_idleW`) und kehrt danach weich zurück; keine Konflikte mit Clip-Posen.
- **Nachweis:** `docs/cylinder_v86/movement_visual/idle_stand_before_after.jpg`, `idle_closeups_before_after.jpg` (Hand: vorher offene steife Fläche, nachher entspannt gekrümmte Finger; Schulter/Nacken natürlicher), `idle_all_avatars.jpg` (8 Avatare in Front/Seite/Rückseite/3/4).

## 4. Animationsbibliothek – Prüfung aller 149 Clips und Kuratierung

- **Prüfumfang:** Alle **149** v85-Clips wurden mit dem korrigierten v86-Engine-Pfad geprüft: 12-Phasen-Metrik (Selbstpenetration, Ellenbogen/Knie/Handgelenk, Spine-Twist, Weltgrenzen, kalibrierte NDC, Bodenkontakt) in `docs/cylinder_v86/anatomy_audit.json` **und** visuelle Kontaktbögen (25 Sheets aus dem Audit + vergrößerte Mehrfach-Frame-Sheets für Ballett/Privat/Tanz/Gesten). Die visuelle Prüfung war maßgeblich; Metrik-Flags wurden nur als Screening genutzt (z. B. `wristDev`/`spineTwist` sind bei natürlichen Kopfdrehungen/Körperseitlagen hoch).
- **Global korrigiert (wirken für alle Clips):** Konstant-Track-Fix, natürliche Grundhaltung, Deaktivierung der schädlichen v85-Clamps/Auto-IK, korrigierte Kontakt-IK, Idle-Basis ohne Geh-Clips.
- **Entfernt aus automatischer und manueller Wiedergabe (15 Clips; Originalarchive unangetastet, nicht im GLB/Katalog):**
  - **Ballett (8):** `ballet_pose_01` (Boden-Kontorsion), `ballet_pose_03` (Spagat-Kontorsion), `ballet_pose_05` (schwebende Verschränkung), `ballet_pose_06` (Extrem-Spagat, Handgelenk), `ballet_pose_08` (starke Rückbeuge, 2,09 m), `ballet_pose_09` (Rückwärtsbogen Kopf am Boden), `ballet_pose_10` (2,20 m Höhe, Bein extrem hoch), `ballet_pose_11` (Bein bis z=1,05 m außerhalb der Zylinderfläche). Behalten: `ballet_pose_02` (sitzende Arme-geöffnet-Pose) und `ballet_pose_04` (Stand-Lunge/Dehnung, als `ballet_sequence`-Aktivität).
  - **Tanz (2):** `koya_dance_03`, `koya_dance_04` (lange Sequenzen mit auffälligen Haltungen/Handgelenk bis 168°). Behalten: `dance_groove`, `dance_step_touch`, `a2_tanzimprovisation_02`.
  - **Privat (2):** `private_71`, `private_97` (Sitzen auf unsichtbarem Stuhl – Gesäß ohne Auflage). 18 nicht-explizite private Clips bleiben (nur Privatmodus + Nude).
  - **Gesten (3):** `ls_date_wink` (steife Flugzeug-Doppeldaumen-Geste), `ds_smirk_05` (Finger 5,3 cm in Hüfte), `a2_ausdrucksgeste_10` (Finger 3,8 cm in Torso).
- **Bestehendes Paket:** **134 Clips** (16,7 MB), Gruppen `base_stand` 6, `base_sit` 11, `base_lie` 3, `base_kneel` 7, `look` 7, `turn` 4, `step` 5, `stand_up` 3, `stretch` 5, `selfcare` 8, `leisure` 3, `social` 33, `talk` 9, `listen` 10, `ballet` 2, `private` 18; manuelle Kategorien: Alltag 31, Gestik & Emotionen 52, Yoga 5, Ballett 2, Gymnastik 4, Tanz 3, Entspannung 19, Privat 18 (+ Zylinderinteraktionen als Aktivitäten). **116 automatisch zugelassen**, 18 privat (nie automatisch).
- **Audit-Ergebnis (`anatomy_audit.json`):** max. Selbstpenetration **0,028 m** (kein Clip > 3 cm), max. Handgelenksabweichung 128° (natürliche Hand-zu-Gesicht-Gesten), max. Spine-Twist 114,8° (Kopfdrehungen in `ls_looks_*`, visuell unauffällig); keine Grenz-/Bodenverletzungen. Details/Entscheidungen je Clip: `docs/cylinder_v86/clip_decisions.json`; Kontaktbögen: `docs/cylinder_v86/clip_audit/` (23 Sheets für alle 134 behaltenen Clips).
- **Aktivitäten bereinigt:** `ballet_sequence` nutzt `ballet_pose_04`; `dance_short`/`fitness_balance` verweisen nicht mehr auf entfernte Clips; `private_rest` wählt aus den 18 verbliebenen privaten Clips.

## 5. Visuelle Qualitätsprüfung

- **Körperbehaarung (alle 8 Avatare, identische Kameras):** `docs/cylinder_v86/hair_visual/` mit Gesamtansicht, Brust, Bauch, Arm, Unterarm, Achsel (erhobener Arm), Beine, Fußrücken, Rücken; Vorher = Original (`?hair=0`), Nachher = v86. Kontaktbögen je Avatar + `overview_all_avatars.jpg`.
- **Bewegungsanatomie Vorher/Nachher (identische Seite/Kamera/Clipzeit, v85-Engine per Interception vs. v86):** `docs/cylinder_v86/movement_visual/` – `idle_stand`, `yoga_flow`, `stretch_arms`, `ballet_pose_04`, `crossleg`, `gesture_expression`, `listen` jeweils Front/Seite/Rückseite (`<pose>_before_after.jpg`, `overview_before_after.jpg`) sowie Gelenk-Nahaufnahmen (`idle_closeups_before_after.jpg`: Schulter, Hand, Knie/Fuß). Zusätzlich Kontakt-IK-Vergleich `disc_wipe_before_after.jpg`, `disc_knock_before_after.jpg`.
- **Videos (echte Echtzeit-MP4s, 600×900, `docs/cylinder_v86/videos/`, `videos.json`):** `idle_natural` 9,0 s, `yoga_flow` 10,0 s, `stretch_arms` 9,0 s, `gymnastics_calisthenics` 9,0 s, `ballet_pose_04` 8,0 s, `ballet_pose_02` 8,0 s, `dance_groove` 8,0 s, `playlist_transitions` 24,0 s (Schneidersitz→Aufstehen→Ballett→Gymnastik), `disc_wipe_full` 14,0 s, `disc_knock` 13,0 s; Zustandsverläufe in `videos.json`, 0 Page-Fehler.
- **Sichtprüfung (Stichprobe der Bögen):** Grundhaltung nicht mehr steif/symmetrisch; `ballet_pose_04` vorher verzerrt/Aufrecht-T-Pose, nachher korrekte Lunge mit erhobenem Arm; Gesten/Handhaltung entspannter; Disc-Interaktion nicht mehr über Kreuz; keine Flächen/Fellmuster in der Körperbehaarung; Originalhaut/Schamhaar/Achselhaar erhalten.

## 6. Tests und Integration

- **Cylinder-Tests:** `tests/test_cylinder.py` **45/45 OK** (v86: Konstant-Track-Force-Write, natürliche Idle-Haltung, Anatomie-Defaults, Kontakt-IK-Signatur/Handorientierung, Katalog-/GLB-Kuratierung 134 Clips/15 entfernt, v86-Hair-Routing/Assets/Generator, Playlists/Private/Tailscale-Verträge).
- **Lokaler Live-Integrationstest:** Idle-Basis nur `stand/relaxed` über 18 s (kein Geh-Clip), FPS 60, natürliche Idle-Gewichtung aktiv; 8 manuelle Clips (Yoga, Ballett 2/4, Gymnastik, Schneidersitz, Alltag, Gestik, Tanz) erreicht, Idle-Haltung blendet aus; Privat-Gating (blockiert/allowed/entzogen); 7 Aktivitäten inkl. 4 Disc-Interaktionen gestartet, Kontaktpenetration begrenzt, 0 Page-Fehler (`/tmp/v86_integration.json`, nicht versioniert).
- **Gesamtsuite (isolierte `VISIBLE_DATA`):** **522 Tests**, 519 bestanden, nur die **3 vorbestehenden datumsabhängigen `test_v80_quality`-Fehler** (unverändert, unabhängig von v86). Build-/Cache-Tests auf `mateo-v86`/`app.js?v=86` aktualisiert; `web/app.js` und `web/static/app.js` synchron.
- **Erhaltene Funktionen:** Animationsbibliothek/Warteschlange/Playlists, Aktivitätslevel/Tagesrhythmus, Outfit-/Privatmodus, Sprachkommunikation/Lippensynchronisation (unverändert aus v84/v85), Emotionen, Kalibrierung, Tailscale-Zugriff und bestehende Serverkonfiguration bleiben unangetastet; keine neuen Schlüssel/Anmeldemasken.

## 7. Deployment Spooky (`mateo-v86`)

- **Dateien:** 48 Laufzeitdateien (16 App/Web + 32 v86-Hair-GLBs in `assets/avatar3d_v86/`), **48/48 SHA-256-verifiziert**, `C:\Temp\v86-update.zip` 104,6 MB; Backup `C:\Temp\backup-v85-before-v86` (app, web, data/config.json, data/secrets.json, data/cylinder.json). Details: `docs/cylinder_v86/deployment_spooky.json`, `final_manifest.json`.
- **Daten/Originale:** `config.json` `4F8460FA…`, `secrets.json` `8029FB15…`, `cylinder.json` `3E95D1A9…` byteidentisch erhalten (nach Tests aus Backup zurückgespielt); alter v85-Hair-Ordner liegt außerhalb des Ladepfads in `C:\Temp\removed-v85-hair-assets`.
- **Dienst:** `VisibleAI` Running, `/api/health` `status=ok`, `web_build=mateo-v86`, `/cylinder` und `/cylinder/control` 200; Produktionsbilder `production_display_idle.png` (natürliche Grundhaltung, `idleW=0.97`, 60 FPS, 134 Clips, 0 Fehler), `production_display_activity.png`, `production_control.png`.
- **Produktionsprüfung:** `docs/cylinder_v86/production_verify.json` **52/52 Checks** (Build `mateo-v86`, Katalog 134 Clips/13 entfernte Problemclips/Private nie automatisch, v86-Hair-Routing vs. Original `hair=0`, Hörprobe DE/ES, Privatmodus/Outfits, Live-Outfit-/Avatarwechsel, Aktivität/Tagesrhythmus, manuelle Bibliothek/Queue/Playlist/Private-Gating, Idle-Basis ohne Geh-Clips, keine Page-Fehler, Originalzustand wiederhergestellt).
- **Tailscale/HTTPS/WSS:** `docs/cylinder_v86/tailscale_access.json` **19/19 Checks** (HTTPS-Anzeige/Steuerung/Katalog mit gültigem Zertifikat ohne `-k`, manuelle Wiedergabe/Pause/Resume/Stopp über HTTPS-Befehl synchron mit Anzeige-Client über WSS, Settings-Sync, WSS-Turn mit deterministischer Zeitfrage + Audio über HTTPS, Secure Context; Port 8443 tailnet-only, Ports 8444–8446 erhalten, kein Funnel; keine Schlüssel/Passwörter).

## 8. Grenzen

- Kein physisches Zylinderdisplay/iPhone; Headless-Edge/WebGL auf dem Mac gegen Spooky.
- Körperbehaarung bleibt eine feine, subtile Texturergänzung auf den Originaltexturen (plus vorhandene 3D-Achselhaare); keine neue 3D-Körperbehaarungsgeometrie.
- Visuelle Prüfung aller Clips erfolgte über mehrere Zeitpunkte/Front/Seite/Rückseite + Videos; kein vollständiges 24-fps-Einzelbild-Audit jedes Frames. Die verbleibenden 134 Clips wurden nach der Kuratierung metrisch und visuell geprüft; subjektive Restnuancen bleiben möglich.
- Groq-Smart-Tageskontingent und Produktions-Sprachlauf wurden in v86 nicht neu gemessen (Sprachpfad unverändert); kurze deterministische Sprach-/WSS-Prüfung über Tailscale siehe `tailscale_access.json`.
- Vollständige visuelle/auditive Endabnahme durch den Eigentümer anhand der Bilder/Videos bleibt offen.
