# Living Mode v55 – Zwei Avatare, Paaranimationen und intelligente Szenensteuerung (Build `mateo-v55`)

## 1. Zweiter Avatar vollständig integriert

- **Gemeinsame 3D-Bühne:** `web/static/avatar3d_companion.js` erweitert den bestehenden `Avatar3DClient` um einen zweiten, unabhängig animierten Akteur in derselben Three.js-Szene (ein Renderer, eine Kamera, gemeinsame Lichter und Möbel). Kein zweites WebGL-Fenster, keine Modellkopien: der Companion lädt denselben GLB-Endpunkt `/api/avatar/3d/model/<avatar>/<outfit>` wie der Hauptavatar.
- **Eigene Persönlichkeit, Stimme, Outfit, Körper:** Jeder Companion nutzt sein eigenes Modell (Körperbau/Gesicht/Haut/Haare/Outfit), sein eigenes Profil/Persona und seine eigene Tagesplanung (`day_plan`, `profile_for`). Avatar-Stimmen und Persona-Einstellungen bleiben unverändert; der aktive Avatar wird weiterhin über den bestehenden Chat/Sprachpfad angesprochen.
- **Unabhängige Animation:** Eigener Skeleton-Retarget, eigener `AnimationMixer`, eigenes Clip-Mapping (`_installCompanion`, `_rebuildCompanionClips`), eigene Blick-/Blink-/Atembewegung, Sprechmund bei `talk`-Rollen und Zuhör-Nicken bei `listen`-Rollen. Beide Avatare laufen mit eigenen Clips, Zeiten und Posen.
- **Sichtbarkeit in allen Szenen:** Studio, Wohnbereich, Sofa, Schlafzimmer, Fitness und Badezimmer geprüft (6/6 Szenen: Companion geladen und sichtbar). Beim aktiven Dusch-Effekt wird der Companion ausgeblendet; die Living-Szenenlogik vermeidet automatische Duschclips, solange ein Companion aktiv ist, damit beide sichtbar bleiben.
- **UI:** Im Living-Tab stehen Companion-Auswahl, Outfit-Auswahl für Hauptavatar und Companion (Auto/Alltag/Sport/Basis/Nude; Basis/Nude nur im Privatmodus), eine Paaranimations-Auswahl mit „Gemeinsam abspielen“ sowie eine eigene Companion-Aktivitätsauswahl mit „Companion-Aktivität“ bereit.

## 2. Intelligente Szenensteuerung

- **Duale Steuerung in `app/living.py`:** `LivingController.tick()` erzeugt bei jedem Aktivitätswechsel ein koordiniertes Paket aus Hauptaktion und Companion-Aktion (`action["companion"]`) mit gemeinsamem Szenenkontext. Der Companion hat einen eigenen Tagesplan/Chronotyp und damit eigene Schlaf-/Wachzeiten.
- **Gemeinsam vs. eigenständig:** Bei kompatiblem Tagesabschnitt werden mit 62 % Wahrscheinlichkeit gemeinsame Paaranimationen gewählt (Dialog, Beziehung/Begrüßung, Tanz, Training, Bett-Paar); sonst erhält der Companion eine eigene, zur Hauptszene passende Aktivität (z. B. Telefonat + eigene Beschäftigung, Sitzen + Stehen). Die Paarauswahl bevorzugt die aktuelle Szene, um unnötige Szenenwechsel zu vermeiden.
- **Schlaf/Wachen versetzt:** Bei Schlafphase wird das Bett-Paar gewählt; der Companion schläft länger (`offset_sleep`, verlängerte Haltezeit) und wacht zeitlich versetzt auf. Unterschiedliche Chronotypen verschieben die Tagespläne zusätzlich. Läuft die Companion-Aktion vor der Hauptaktion ab, liefert der Server ein `primary_unchanged`-Update, ohne die Hauptanimation neu zu starten.
- **Blickkontakt & Reaktion:** Bei nicht-liegenden Posen drehen Haupt- und Companion-Kopf/Nacken/Augen additiv zueinander (`_partnerGaze`), kombiniert mit Mikrosakkaden, Blinzeln und ruhigem Atem-Nicken. Paaranimationen tragen Rollen (`talk`/`listen`/`act`) und Emotionen; der Client setzt Emotionen und zeigt gemeinsame Momente an.
- **Weiche Übergänge:** Crossfade (0,55 s im Living Mode), geglättete laterale/Yaw-Offsets (`_duoA`/`_duoB`, exponentielles Lerp), keine pauschale Teleportation; Szenen- und Aktivitätswechsel erfolgen über dieselbe bestehende `applyActivityEffect`/`director.play`-Pipeline.

## 3. Paaranimationen (192 Paare)

- **Katalog:** `web/static/avatar3d/pair_animations.json` wird reproduzierbar durch `Avatare/Skripte/avatar_pair_catalog.py` aus dem vollständigen Aktivitätskatalog (481 öffentlich + 41 privat) erzeugt. **192 Paare**, **254 Aktivitäten** verknüpft (`activity_index`).
- **Verteilung:** Dialog 60, Parallel (Telefon + eigene Beschäftigung) 57, Beziehung/Begrüßung 26, Privat 20, Tanz 11, Bett 10, Fitness 8. Szenen: living 80, sofa 62, bedroom 22, studio 20, fitness 8.
- **Explizite Paare:** Zusammengehörige Hälften aus dem Bestand, u. a. `ls_conversation_sit_*` (Talk/Listen), `ls_talk2_*`, `ls_sit_chair_*`, `ls_sit_floor_*`, `a2sit_*`-Sitzgespräche, Animations2-Dialoge (`a2_dialog_zwei_*`, `a2_paargespraech_*`, `a2_stehgespraech_*`, `a2_gefuehlsgespraech_*` usw.), `ls_confessing_*` (He/She), `ls_forehead_kiss_*`, `ls_unwanted_hug_*`, `ls_rejection_*`, Begrüßungen (`a2_begruessung_*`, `a2_flirtgruss_01`), Tanzpartner (`dance_groove`/`dance_step_touch`, KOYA/KS, `a2_tanzimprovisation_*`, `a2_rapbewegung_*`), Training (`yoga_flow`, `stretch_flow`, `calisthenics_flow`, `balance_flow`, `a2_sportstunde_01` …), Bett-/Schlafpaare (`a2lie_*`, `ls_waking_up_04/05`) und private Paare (nur mit Privatmodus + Basis/Nude).
- **Kompatible Einzelkombinationen:** Telefon-/Handy-Clips mit eigener Beschäftigung (z. B. Sitzen, Entspannen, Dehnen, Lesen/Reden) in derselben Szene; Kombinationen aus Tanzen, Training, Begrüßung + Reaktion.
- **Platzierung & Synchronität:** Jedes Paar nennt Szene, Typ, Platzierung (`sofa_pair`, `floor_pair`, `standing_pair`, `face_pair`, `dance_pair`, `bed_pair`, `fitness_pair`, `studio_pair`, `parallel`), Rolle A/B mit Clip/Dauer und Blickkontakt-Flag. Beide Clips starten im selben Frame und laufen bis zum Ende der Haltezeit geschleift; bei manuellen Aktivitäten mit passendem Paar wird der Companion automatisch ergänzt (auch bei privaten Aktivitäten im Privatmodus).

## 4. Outfit- und Privatmodus

- **Individuell wählbar:** Alltag, Sport, Basis und Nude sind für Hauptavatar und Companion getrennt wählbar (bestehende Outfit-Karten plus neue Living-Auswahl `livingOutfitPrimary`/`livingCompanionOutfit`, gespeichert pro Avatar in `settings.outfitsByAvatar`/`livingOutfits`).
- **Privatmodus-Schutz:** Basis/Nude werden im Client nur bei `State.isPrivate` geladen; der Companion-Client prüft `privateOn` erneut vor jedem Modellabruf und entfernt geschützte Modelle sofort beim Verlassen des Privatmodus. `onPrivate(false)` setzt beide Avatare auf zulässige Outfits zurück, löscht private Paarauswahl/Companion-Aktion und stoppt laufende private Clips; gespeicherte Einstellungen enthalten nie Nude/Basis. Private Paare erscheinen in der UI nur bei aktivem Privatmodus und passendem Basis/Nude-Outfit. Der autonome Living-Modus wählt weiterhin ausschließlich öffentliche Aktivitäten/Outfits.

## 5. Möbelkontakt und Positionierung mit zwei Avataren

- Beide Avatare nutzen dieselbe feste Möbelplatzierung aus v54 (Sofa y=0,44 m, z=−1,13; Bett y=0,55 m, z=−1,50; Bettkante z=−0,40) mit eigenem Kontakt- und Boden-Alignment inklusive Oberschenkel-Nachführung für zu hohe Sitzclips.
- **Individuelle Offsets ohne Durchdringung:** Stehen ±0,55 m (Gespräch leicht zueinander gedreht), Sofa ±0,55 m, Bodensitz ±0,58 m, Bett ±0,48 m, Tanz ±0,62 m, Studio/Fitness ±0,58 m, Badezimmer ±0,32 m; Sonderfälle (Sofa-Liegen + sitzender/stehender Partner) verschieben den Liegenden auf die Sofaseite. Geprüft: 28/28 Paarungen mit positivem horizontalem Abstand der Körper-Bounding-Boxen (Lücke ca. 0,57–0,59 m beim Stehgespräch) und Abstand der Becken > 0,9 m; Bettpaare mit schmalen Schlafclips (breite Arm-Spread-Clips `ls_waking_up_01/03/06/07` werden nicht doppelt aufs Bett gelegt).
- **Duo-Kamera:** Eine gemeinsame Kamera rahmt beide Akteure je nach Pose (Stehen/Sitzen/Liegen) und Aspect Ratio; auf 390×844 ohne horizontalen Overflow (Scrollbreite 390 px) geprüft.

## 6. Tests und Prüfungen (lokal, isoliertes `VISIBLE_DATA`)

- **Python:** Kompletter Lauf **231/231 OK**, inklusive neuem `tests/test_v55_duo.py` (Paarkatalog-Integrität, 28/28 Avatar-Paarungen im Dual-Controller, Shared/Parallel-Schlaf-Offset, Companion-Only-Update, Privatmodus-Gating, Client-/Markup-Verträge) sowie aller bestehenden Tests (Living Mode, v54, Mark, Katalog, UI-Verträge).
- **Node:** `test_arm_flex.js`, `test_jannik_director.js`, `test_avatar_cache.js`, `test_mouth_patch.js`, Syntaxprüfung `avatar3d.js`/`avatar3d_companion.js`/`app.js` **OK**.
- **Echte Browser-/WebGL-Prüfung (Edge/Chromium + SwiftShader, isolierter Testserver):**
  - **28/28 unterschiedliche Avatar-Paarungen** (alle 8 Avatare) mit UI-Avatarwechsel, Companion-Auswahl, synchronem Paarstart und sichtbarem Companion; alle bestanden, 0 Page-Errors; Kontaktbogen `v55_matrix_sheet.jpg` gesichtet (jeder Avatar mit eigenem Körper/Outfit).
  - **8/8 Avatare** Outfitwechsel Sport für Hauptavatar und Companion (inkl. Companion-Wechsel) bestanden, 0 Page-Errors.
  - **6/6 Szenen** (Studio, Wohnbereich, Sofa, Schlafzimmer, Fitness, Badezimmer): Companion geladen, sichtbar, passender Idle-Clip, Abstand ≥ 0,64 m.
  - **Privatmodus:** Hauptavatar Nude + Companion Basis geladen, 20 private Paare in der UI, privates Paar synchron gespielt; nach Privatmodus aus beide auf Alltag zurückgesetzt, private Paare ausgeblendet, Speicherstand ohne Nude/Basis, 0 Page-Errors.
  - **Autonomer Living Mode:** 7 Zustandswechsel in 34 s beobachtet (Sitzgespräch auf Sofa, Stehgespräch, Companion-Einzelaktivität/Parallel, Szenenwechsel mit Paar), inkl. `primary_unchanged`-fähigem Companion-Timing; 0 Page-Errors.
  - **Manuelle Kombination:** Klick auf `ls_talk2_02` startete automatisch `ls_talk2_04` beim Companion; eigene Companion-Aktivität (`stretch`) ließ die Hauptaktivität weiterlaufen.
  - **Mobile 390×844:** kein Overflow (390/844), beide Avatare sichtbar; Software-FPS im Headless-SwiftShader: 10 FPS mit zwei Avataren vs. 15 FPS mit einem Avatar (CPU-Rendering, keine echte Geräteaussage).
- **Sichtprüfung:** Kontaktbögen und Einzelbilder gesichtet: Stehgespräch (Blickkontakt), Sofa-Gespräch (beide sitzen auf Sofa, Füße auf Boden), Bodensitz, Bett-Paar (beide auf Matratze), Tanz, Privatmodus, Badezimmer, Mobile.

## 7. Ehrliche Grenzen

- Keine physische iPhone-/Windows-/Android-Geräteabnahme; Mobile/Performance wurde headless mit SwiftShader geprüft (Software-FPS niedriger als auf echter GPU).
- Paaranimationen sind kuratierte, synchron startende Hälften/Kombinationen aus dem bestehenden Einzelclip-Bestand; echte zweipersonige Quellclips mit gemeinsamer Choreografie liegen im Bestand nicht vor. Die Interaktion (Blick, Timing, Abstand, Rollen) wird im Client/Server koordiniert.
- Der Companion nutzt seine eigene Persona/Stimme in den Einstellungen, aber autonome Living-Chatter/TTS-Ausgaben laufen weiterhin nur über den aktiven Hauptavatar; Companion-Sprachausgabe ist nicht separat implementiert. Der Sprechmund des Companions ist eine prozedurale Animation für `talk`-Rollen (keine Lippen-Synchronisationsspur).
- Bei aktivem Dusch-Effekt wird der Companion ausgeblendet; die Living-Szenenlogik vermeidet automatische Duschaktivitäten mit Companion, manuelle Dusche bleibt eine Einzelavatar-Szene.
- Badezimmer bietet nur begrenzten Platz; zwei Avatare stehen mit ±0,32 m nebeneinander und können einzelne Requisiten (Badewanne/Waschbecken) visuell überlagern.
- Die Kollisionsvermeidung basiert auf festen szenen-/posenabhängigen Offsets und Bounding-Box-Abständen, nicht auf einer vollständigen physikalischen Kollisionssimulation.
