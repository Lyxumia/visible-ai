# Animations2-Integration v53 – Bestandsaufnahme, Bewertung, Integration und Prüfung

Stand: 20.12.2026 · Build `mateo-v53` · Branch `opencode/dev`

## 1. Vollständige Bestandsaufnahme

Die lokale Quelle `Animations2` (inkl. aller Unterordner) wurde rekursiv und vollständig inventarisiert. Die Originaldateien blieben unverändert; Archive wurden ausschließlich in ein temporäres Verzeichnis entpackt und nicht ins Repository kopiert.

| Ebene | Anzahl |
|---|---:|
| Dateien gesamt | **237** |
| davon `.package` | **188** |
| davon `.rar` | **35** |
| davon `.zip` | **12** |
| davon `.png` | **2** |
| Archive gesamt (alle erfolgreich entpackt) | **47** |
| Package-Dateien aus Archiven | **137** |
| Package-Dateien gesamt (lose + Archive) | **325** |
| davon inhaltlich identische Package-Dateien (6 = lose, 14 = intern) | **20** |
| eindeutige Package-Inhalte | **305** |
| Packages mit Clip-Ressourcen | **203** |
| CLIP-Ressourcen gesamt | **1.258** |
| erfolgreich geparst | **1.222** |
| inkompatibel/abgelehnt (Rig/Format) | **36** |
| statisch (≤ 2 Ticks) | **24** |
| Duplikate zu bestehendem Animationsbestand | **24** |
| Duplikate innerhalb Animations2 | **18** |
| eindeutige bewegte, neue Clips | **1.156** |

Alle 47 Archive (35 RAR, 12 ZIP) ließen sich fehlerfrei entpacken (`bsdtar`/`zipfile`). Die Pipeline `Avatare/Skripte/avatar_animation_library.py` reproduziert diese Zahlen bei jedem Lauf über `library_manifest.json` → `diagnostics.animations2`; die Archive werden dafür bei Bedarf erneut temporär entpackt.

## 2. Kompatibilität, Qualität und Auswahl

Von den **1.156** eindeutigen bewegten Clips wurden **206 Clips aus 57 Packages** in die öffentliche Bibliothek integriert. Alle 206 sind humanoid kompatibel (Kernrig `b__ROOT_bind__`, `b__Pelvis__`, Hände/Füße vorhanden), haben eine positive Dauer und echte Bewegung. Die übrigen **950** eindeutigen Clips wurden bewusst nicht übernommen:

- **Explizite/erwachsene oder ungeeignete Inhalte:** u. a. Pandora-Dusche-/Kuss-/„Smouts“-/„Everyday“-Pakete, „Squeeze & Tease“, „Tension & Regret“, „Smoking & Drugs“ sowie das Schlafpaket mit expliziter Dreier-Szene. Der Privatmodus und `animations_private.glb` blieben unangetastet; es wurden keine neuen privaten Clips angelegt.
- **Kinder-/Baby-/Trage-Animationen:** Toddler-/Baby-/Kinder-in-Armen-Pakete erfordern zusätzliche Figuren und sind für den Solo-Avatar nicht geeignet.
- **Gegenstände/Fahrzeuge/Möbel ohne Szenenobjekt:** u. a. Auto-Reparatur, Motorradhelm, Rollstuhl, Surfbrett, Fußball/Basketball, Gitarre, Laptop, Spüle/Geschirr, Schultisch, Bank/Schaukel, Klavier, Tür/Fenster/Treppe, Essen/Trinken/Accessoires (Becher, Buch, Zeitung, Popcorn, Nutella, Burger, Wein/Bier), Foto/Uhr/Brille/Lolli, Ring/Bouquet, Kissenschlacht.
- **Gewalt/Horror/Tod und Paar-Choreografien mit fehlendem Partner:** Horror-/Messer-/Angriffs-/Schlag-/Stoß-/Quarantäne-Pakete, Leichen-/Todes-Pakete, Würge-/Paar-Kampf-Clips sowie reine Zweier-Interaktionen, bei denen eine Solo-Hälfte ohne Partner unnatürlich wirken würde (bestehende 45 Beziehung-Clips bleiben erhalten). Einige Dialog-/Talk-Pakete wurden dagegen als Solo-Hälften integriert, weil sie auch allein als Sprechen/Zuhören funktionieren.
- **Qualitäts-/Posenaustausch nach visueller Prüfung:** „Anruf annehmen 2“ (T-Pose-artige Armhaltung), „Bankgespräch 2“ (ausgestreckter Arm zu fehlendem Partner), „Unruhiger Schlaf 2“ (Aufsteh-Transition auf dem Bett), „Sitzdialog“-Aufsteh-Transitionen (Label 1/4) und „Sofa-/Bettgespräch“-Aufsteh-Clips wurden nicht übernommen bzw. durch echte Sitz-/Liebeposen ersetzt.

### Integrierte Clips nach Kategorie

| Kategorie | Neue Clips | Schwerpunkt |
|---|---:|---|
| Gespräch & Kommunikation | 65 | Steh-/Sitz-/Sofagespräche, Zuhören, Dialoge, Gefühlsgespräche |
| Gesten & Ausdruck | 28 | Ausdrucksgesten, Begrüßungen, Knien, Flirtgruß |
| Emotionen & Reaktionen | 27 | Ärger, Enttäuschung, Lachen, Sorge, Mitgefühl, Bettgefühle, Verletzung |
| Gehen & Bewegung | 24 | Gehen, Laufen, Drehungen, gemeinsames Gehen, Laufstrecke |
| Telefon & Handy | 16 | Telefonate, Handynutzung, Anruf annehmen, Gehen mit Handy |
| Fantasie & Mystik (neu) | 14 | Ouija-Zuhören/Sprechen/Erschrecken (Studio) |
| Alltag & Aufwachen | 9 | Schlafschleifen, Aufwachen, unruhiger Schlaf, Handy im Bett |
| Fitness & Yoga | 7 | Laufstile, Sportstunde, Actionsprünge (Fitnessstudio/Workout) |
| Tanz | 6 | Rap-Bewegungen, Tanzimprovisation |
| Beziehung & Nähe | 5 | Trost, traurige Unterstützung (Sofa) |
| Sitzen & Ruhe | 5 | Bankgespräch, Sitznickerchen, Sofaruhe |

**Summe: 206 neue Clips** aus 57 Packages. Die neuen IDs sind mit `a2_`, `a2sit_` (Sofasitzpose) und `a2lie_` (Bettliegepose) präfixiert; `homePose` im 3D-Client erkennt diese Präfixe und richtet Sitz-/Liegepools korrekt auf Sofa/Bett aus.

## 3. Kritischer Pipeline-Fund und Korrektur

Bei der ersten praktischen WebGL-Prüfung fiel auf, dass die bestehende Library-Pipeline (`avatar_animation_library.py`) die Rohspuren zwar einlas, aber wegen veralteter Schlüssel (`lf`/`rf` statt der numerischen S3CLIP-Formen `0x112`/`0x214`) ausschließlich Ruhe-/T-Pose-Tracks in `animations_library.glb` schrieb. Dadurch waren auch die 188 bereits vorhandenen Library-Clips in v50–v52 faktisch ohne Animation.

In v53 wurde die Pipeline korrigiert:

1. Rohspuren werden über die tatsächlichen Formschlüssel gelesen und mit der kanonischen Web-Rig-Konjugation (`rest_local` + `rest_offset` für `jannik_schumann`) in lokale Zieltransformationen umgerechnet; das entspricht der bereits für `animations_extra.glb` genutzten Konvention.
2. Ruhe-/unveränderte Kanäle werden weggelassen; echte Rotations-/Translationsspuren werden mit toleranzbasierter Keyframe-Reduktion (0,006 rad / 0,0015 m) vereinfacht. Dadurch bleibt die Datei trotz 394 voll animierter Clips bei **29.751.048 Bytes** (weniger als die bisherige 42-MB-Datei mit T-Pose-Tracks).
3. Die 188 bestehenden Library-Clips profitieren ebenfalls von der Korrektur (u. a. `ls_waking_up_01`, `stormi_sit_01`, `ls_conversation_sit_01` visuell geprüft).

## 4. Integration in Katalog, Sprache, Szenen und Living Mode

- `Avatare/Animations/library_clips.json`: 188 bestehende + 206 neue Einträge = **394** Clips.
- `web/static/avatar3d/library_manifest.json`: 394 Clips, max. 200 Kanäle/Clip (min. 70), SHA-256 `de3d3adfa186704642504e55d64ef986f845900b4be6ed117e35f4aa37c6d74f`; vollständige Animations2-Diagnose.
- `web/static/avatar3d/activities.json`: **522 Aktivitäten = 481 öffentlich + 41 privat**, **15 Kategorien** (neu: `fantasie` „Fantasie & Mystik“), 6 Szenen, 8 Effekte. Jede neue Aktivität hat eindeutigen deutschen Namen, Sprachbefehl `Zeig …`, Alternative und Szenenzuordnung; alle neuen Clips sind öffentlich und nicht in `PRIVATE_MOVEMENTS`.
- Chat/Sprache: `AvatarGalleryCommand`/`requestedActivity` lösen alle 206 neuen Befehle, Alternativen und Namen eindeutig auf die jeweilige Aktivität auf (Browser-Prüfung).
- Living Mode: 47 der 206 neuen Aktivitäten sind in `PHASE_POOLS`, `SHARED_POOLS` bzw. `DEFAULT_MUSIC_PLAYLIST` eingebunden (Aufwachen, Frühstück, Sport, Freizeit, Entspannung, Abendessen, Zur-Ruhe-Kommen, Schlafen, ruhige Zeit, Musik); alle Pool-IDs sind öffentlich und valide.
- Privatmodus: unverändert; neue Clips ausschließlich öffentlich, `animations_private.glb` nicht verändert.

## 5. Praktische Prüfung

### Automatisierte Tests (lokal, isoliertes `VISIBLE_DATA`)

- **Python:** `219/219 Tests OK` im vollständigen Lauf (`unittest discover -s tests -p 'test_*.py'`), inklusive neuer `tests/test_animations2.py` mit vollständigen Animations2-Diagnosen, Katalog-/Befehls-/Pool-Verträgen und einer Regression gegen reine Ruhe-/T-Pose-Bakes im Library-GLB.
- **Node:** `test_jannik_director.js`, `test_avatar_cache.js`, `test_arm_flex.js`, `test_mouth_patch.js`, `test_eye_animation.js web/static/rig.js` OK; `node --check` für `app.js`/`static/app.js`/`avatar3d.js`/`sw.js`/`jannik.js` OK; `py_compile` OK.

### Echte WebGL-/UI-Prüfung (Edge/Chromium, isolierter Testserver, Build `mateo-v53`)

- **Vollständige Aktivitätsprüfung:** alle **206 neuen Aktivitäten × 8 Avatare = 1.648/1.648** per echtem DOM-Klick gestartet und geprüft (Clip, `lastActivity`, `actionRunning`, Szene, Effekt, kein `missingClip`/`clipError`), **0 Fehlschläge, 0 Page-Errors**.
- **Outfits:** Sport-Outfit mit 8 repräsentativen neuen Clips je Avatar = **64/64 OK**; Privatmodus mit `nude` und `basis` und je 4 repräsentativen Clips (Stehen, Sitzen, Liegen, Fitness) = **128/128 OK**; danach Privatmodus jeweils wieder aus und Alltag wiederhergestellt.
- **Living Mode:** alle **8/8 Avatare** starten im Living Mode eine valide Aktion mit passendem Clip/Scene/Effect; neue Playlist `a2_tanzimprovisation_01/02` und neuer Tagesplan mit `a2sit_sitzdialog_01` (Szene `sofa`) werden ausgeführt; alle 47 neuen Pool-IDs sind öffentlich und valide.
- **Sprach-/Chatbefehle:** `AvatarGalleryCommand` löst alle **618/618** geprüften Phrasen (206 Befehle, Alternativen, Namen) eindeutig auf die richtige Aktivität auf. Dabei wurden zwei anfangs blockierte Formulierungen korrigiert: `Was?` → `Ratlos` (Fragezeichen/W-Frage wird nie als Befehl gewertet) und `Bitte geh nicht 1–4` → `Bleib bei mir 1–4` (Negationswort `nicht` wird nie als Befehl gewertet).
- **Mobile Darstellung (390×844, DPR 2):** 481 öffentliche/41 private Aktivitäten, 15 Kategorien; Kategorie `fantasie` mit 14 Einträgen, `a2_ouija_01` startet in `studio`, kein horizontaler Overflow (`overflow=0`), 0 Page-Errors; Screenshot gesichtet (lesbares Label, saubere Pose, keine abgeschnittenen Bedienelemente).
- **Sichtprüfung:** Kontaktbögen aller Kandidaten (208 Aufnahmen; nach Sichtprüfung zwei ungeeignete Clips entfernt, die 206 finalen Clips sind vollständig enthalten) sowie Vollbild-Stichproben der Kategorien Stehen, Sitzen, Liegen, Knien, Fitness, Telefon, Gehen und Fantasie. Dabei wurden u. a. die Bett-Liegepose (`a2lie_` → neue `flat`-Behandlung ohne Doppeldrehung), Sitz-Transitionslabels (Sitzdialog/Sofaplausch/Bettgespräch) und die zwei entfernten Clips korrigiert. 0 Page-Errors im gesamten Lauf.
- **Hinweis zur Prüfumgebung:** Der erste Auditlauf hatte unter SwiftShader einzelne Timing-Retries bei Szenenwechseln; der Wiederholungslauf mit Polling bis 2 s war vollständig sauber. Für die Living-Mode-Prüfung wurde der lokale Test-Proaktiv-Timer deaktiviert, damit keine automatische Proaktiv-Runde den Testzustand blockiert; die Living-Mode-Funktion selbst blieb unverändert.

## 6. Deployment Spooky

- **Stage/Backup:** 15 Dateien (App `config.py`/`living.py`, Web-Shell/Service-Worker/Assets, `activities.json`, `library_manifest.json`, `animations_library.glb`, `library_clips.json`, Pipeline-Skript und Doku) per SHA-256-Manifest in `C:\Temp\v53-stage` verifiziert (Tar 31.703.040 Bytes, Quellsumme 31.672.430 Bytes); 14 bestehende Dateien nach `C:\Temp\backup-v53-vor-rollout` gesichert (`docs/ANIMATIONS2_BERICHT.md` war neu).
- **Rollout:** Dienst `VisibleAI` gestoppt, Tar nach `C:\Program Files\VisibleAI` entpackt, Dienst gestartet; **`VERIFY total=15 bad=0`**, Dienst **Running**, `/api/health` `status=ok`, `web_build=mateo-v53`, `platform=Windows`, `tls=true`.
- **Produktive Prüfung:** Statische Dateien `/`, `/sw.js`, `/static/app.js?v=54`, `/static/avatar3d.js?v=22`, `activities.json`, `library_manifest.json` und `animations_library.glb` **7/7 byteidentisch** zum lokalen Stand (GLB 29.751.048 Bytes, SHA-256 `de3d3adf…`); Katalog **481 öffentlich / 41 privat / 15 Kategorien**, 6 Szenen, 8 Effekte, alle öffentlichen Aktivitäten mit Szene; Living-API OK (`mode=living`, 13 Tagesplanblöcke); 24/24 öffentliche/Basis-Modellendpunkte bytegleich, Mark-Nude 403.
- **Produktive UI (temporäres Gerät, mobiles 390×844, HTTPS/Tailscale):** Build `mateo-v53`, 8 Avatare, 481/41/15, Mark Alltag geladen; 5 repräsentative neue Clips (`a2_ouija_01` Studio, `a2_stehgespraech_01` Wohnbereich, `a2sit_sitzdialog_01` Sofa, `a2lie_aufwachen_01` Schlafzimmer, `a2_laufstil_01` Fitness/Workout) **5/5 OK**; Privatmodus: `basis` geladen, nach Ausschalten sofort `alltag`; `POST /api/client/persona/activate` im Testclient blockiert (1); 0 Page-Errors. Der produktive Living-Modus war bereits aktiv (`living`, Musik aus, 13 Tagesplanblöcke, aktuelle Aktivität `a2sit_sofaruhe_01`); die tatsächliche Living-Aktionswiedergabe wurde lokal bei allen 8 Avataren geprüft.
- **Zustandswahrung/Aufräumen:** Temporäres Gerät gelöscht, Pairing widerrufen, `data/secrets.json`, `pairing_final.json` und `qr_final.png` aus dem Sicherungsordner wiederhergestellt; Temp-Stage, Temp-Skripte und Pairing-Sicherung auf dem Server entfernt (Rollback-Backup `C:\Temp\backup-v53-vor-rollout` belassen). Pre/Post identisch: **10 Geräte** (Hash `fd15dd7ec7308544`), `active_avatar=johnny_schwarz`, Pairing vorhanden/Code vorhanden, **6 Gespräche / 167 Nachrichten**, `living.mode=living`, `music=false`. Keine echten Chat-/Sprachnachrichten in der Produktion erzeugt.


## Anhang: Integrierte Quellpakete (57 Packages, 206 Clips)

| Quellpaket (relativ zu Animations2) | Clips | Kategorie | Themenpräfix |
|---|---:|---|---|
| `Angelic Cookie - Ouija MEGA Pack Animation.package` | 14 | fantasie | Ouija |
| `[Purpura Sims] Gestures Animations #1.package` | 12 | gesten | Ausdrucksgeste |
| `[RASCGAL] Kneeling Animation Pack.package` | 9 | gesten | Knien und Aufstehen |
| `[E404P] People Conversations.package` | 8 | gespraech | Gesprächs-Idle |
| `hxs emotions.package` | 8 | emotionen | Ärgerlich |
| `[DebugGod] wake up animation pack.package` | 6 | alltag | Schlafschleife |
| `[RASCGAL] GREETING Animation Pack (UPDATED!).package` | 6 | gesten | Begrüßung |
| `[RASCGAL] HURT Animation Pack (UPDATED!).package` | 6 | emotionen | Mund abwischen |
| `{SovaSims} - Animation Pack #20.package` | 6 | gespraech | Entschuldigung |
| `Edward_Ferso_Mocap_Animations_Pack_1.package` | 4 | unterwegs | Laufen |
| `Foxsi animation pack The Sims 4 Free 2021/GD_Animated conversation pack for two.package` | 4 | gespraech | Dialog für zwei |
| `Foxsi animation pack The Sims 4 Free 2021/GD_Animated conversation pack on the couch.package` | 4 | gespraech | Sofagespräch |
| `Foxsi animation pack The Sims 4 Free 2021/Grindana_Animation package on the bed.package` | 4 | gespraech | Bettgespräch |
| `Foxsi animation pack The Sims 4 Free 2021/Grindana_AnimationPack v3.package` | 4 | gespraech | Sitzgespräch |
| `Foxsi animation pack The Sims 4 Free 2021/Grindana_AnimationPack_Standing Talk .package` | 4 | gespraech | Stehgespräch |
| `Foxsi animation pack The Sims 4 Free 2021/Grindana_animated pac on the couch.package` | 4 | gespraech | Sofaplausch |
| `Foxsi animation pack The Sims 4 Free/GD_Animation Pack sitting conversation.package` | 4 | gespraech | Sitzdialog |
| `[E404P] Rappin.package` | 4 | tanz | Rap-Bewegung |
| `{SovaSims} - Animation Pack #42.package` | 4 | emotionen | Bettgefühl |
| `{SovaSims} - Exclusive Animation Pack #23.package` | 4 | emotionen | Bleib bei mir |
| `Foxsi animation pack The Sims 4 Free 2021/GD_Animation Pack#9.package` | 3 | telefon | Handy und Gespräch |
| `Foxsi animation pack The Sims 4 Free 2021/GD_Animation pack walk.package` | 3 | unterwegs | Gehgespräch |
| `Foxsi animation pack The Sims 4 Free 2021/GD_Animations_pack Emotion.package` | 3 | gespraech | Gefühlsgespräch |
| `Foxsi animation pack The Sims 4 Free 2021/Grindan_Animation pack walk together.package` | 3 | unterwegs | Gemeinsam gehen |
| `Foxsi animation pack The Sims 4 Free 2021/Grindan_Animation pack with a phone.package` | 3 | telefon | Handynutzung |
| `Foxsi animation pack The Sims 4 Free 2021/Grindana_Animated pack standing talk#2.package` | 3 | gespraech | Stehgespräch Zwei |
| `Foxsi animation pack The Sims 4 Free 2021/Grindana_AnimationPack_gait with turns.package` | 3 | unterwegs | Gehdrehung |
| `Foxsi animation pack The Sims 4 Free 2021/Grindana_running animation.package` | 3 | fitness | Laufstil |
| `Foxsi animation pack The Sims 4 Free/GD_Animation pack #45.package` | 3 | gespraech | Paargespräch |
| `Foxsi animation pack The Sims 4 Free/GD_Animation pack #50.package` | 3 | gespraech | Gespräch mit Winken |
| `Foxsi animation pack The Sims 4 Free/GD_Animation pack #53.package` | 3 | gespraech | Nahgespräch |
| `Foxsi animation pack The Sims 4 Free/GD_Animation pack #54.package` | 3 | gespraech | Ausdrucksgespräch |
| `Foxsi animation pack The Sims 4 Free/GD_Animation pack Walking_ 10 animations.package` | 3 | unterwegs | Gehvariante |
| `Foxsi animation pack The Sims 4 Free/GD_Animation pack_Speaks standing up.package` | 3 | gespraech | Stehmonolog |
| `Foxsi animation pack The Sims 4 Free/GD_Animation pack_Walking.package` | 3 | unterwegs | Spaziergang |
| `Foxsi animation pack The Sims 4 Free/GD_animated pack talking on the phone.package` | 3 | telefon | Telefonat |
| `Walk Animations Collection.package` | 3 | unterwegs | Gehstil |
| `[RASCGAL] COMFORT Animation Pack.package` | 3 | beziehung | Trost spenden (still) |
| `ARCHIVE:006_Animation_pack__28/GD_Animations pack #28.package` | 2 | alltag | Handy im Bett |
| `Foxsi animation pack The Sims 4 Free 2021/GD_Animation pack on the couch.package` | 2 | sitzen | Sofaruhe |
| `Foxsi animation pack The Sims 4 Free 2021/Grindan_Animation Pack walking with phone.package` | 2 | telefon | Gehen mit Handy |
| `Foxsi animation pack The Sims 4 Free/GD_Animation pack #30.package` | 2 | telefon | Handy und Umsehen |
| `Foxsi animation pack The Sims 4 Free/GD_Animation pack #35.package` | 2 | beziehung | Traurige Unterstützung |
| `Foxsi animation pack The Sims 4 Free/GD_Animation pack #37.package` | 2 | sitzen | Bankgespräch |
| `Foxsi animation pack The Sims 4 Free/GD_Animation pack #42.package` | 2 | telefon | Handygespräch |
| `Foxsi animation pack The Sims 4 Free/GD_Animation pack #47.package` | 2 | unterwegs | Laufstrecke |
| `Foxsi animation pack The Sims 4 Free/GD_Animation pack for a physical education lesson.package` | 2 | fitness | Sportstunde |
| `Foxsi animation pack The Sims 4 Free/GD_dancing 3 animations.package` | 2 | tanz | Tanzimprovisation |
| `SimsBerrry Couple Sofa talk.package` | 2 | gespraech | Sofaunterhaltung |
| `Simsation_EmotionalSupport.package` | 2 | emotionen | Mitgefühl |
| `Steven_Studios_Action_Jumps.package` | 2 | fitness | Actionsprung |
| `[Purpura Sims] Laugh #1 Animation Pack.package` | 2 | emotionen | Kichern |
| `ARCHIVE:046_answers_calls_in_the_reception_area__DOWNLOAD_/GD_Animation pack answers calls in the reception area.package` | 1 | telefon | Anruf annehmen |
| `Foxsi animation pack The Sims 4 Free 2021/Grindan_Animation pack restless sleep.package` | 1 | alltag | Unruhiger Schlaf |
| `Meraki_SeatedNap Override.package` | 1 | sitzen | Sitzendes Nickerchen |
| `[AC] Worry.package` | 1 | emotionen | Sich sorgen |
| `[Purpura Sims] Flirty Greeting (Gift).package` | 1 | gesten | Flirtende Begrüßung |

## 7. Ehrliche Grenzen

- Die Analyse ist eine technische Rig-/Metrik-/Sichtprüfung (WebGL-Stichproben und Kontaktbögen), keine medizinische oder Motion-Capture-Validierung.
- Paar-/Dialog-Clips werden als Solo-Hälften auf einem Avatar dargestellt; ein zweiter synchronisierter Partner ist nicht Teil dieser Integration.
- Für Clips mit Accessoires (Telefon, Buch, Tasse usw.) wurden keine neuen 3D-Requisiten erstellt; telefonierende Clips funktionieren als Gestik/Pantomime, reine Gegenstands-Pakete blieben ausgeschlossen.
- Die Prüfung erfolgte lokal mit isoliertem `VISIBLE_DATA` und headless Edge/Chromium (SwiftShader); keine physische iPhone-/Windows-Geräteabnahme.
- Im produktiven Temporär-Client wurde der bereits laufende Living-Zustand angezeigt, aber keine neue autonome Living-Aktion erzwungen; die Living-Aktionswiedergabe selbst wurde lokal 8/8 Avatare sowie mit neuer Playlist und neuem Tagesplan geprüft.
