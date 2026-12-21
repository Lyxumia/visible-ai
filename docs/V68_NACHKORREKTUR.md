# v68-Nachkorrektur: vollständige Bibliothek, räumliche Paar-Synchronisation, verbindliche NUDE-Vorgabe und dauerhafte Bekleidung (Build `mateo-v68`)

Stand: 21.12.2026 · Branch `opencode/v62-fix` · vorheriger Produktionsstand `mateo-v67` (Commits `e43ea24`, `9b19032`)

v68 behebt die drei gemeldeten Fehlerbilder der v67-Bibliothek und setzt zusätzlich die verbindliche Bekleidungszuordnung für die Kategorie NUDE um. Identität, Charakter, Stimme, Mastergesicht und die v66-Körperbehaarung bleiben unverändert. Alle Zahlen stammen aus reproduzierbaren lokalen Läufen mit isoliertem `VISIBLE_DATA`; maschinenlesbare Nachweise: `docs/v68_library_report.json`, `docs/v68_pair_spatial_report.json`, `docs/v68_pair_before_after.json`, `docs/v68_pair_visual_verification.json`, `docs/v68_ui_verification.json`, `docs/v68_acceptance.json`.

## 1. Bibliothek: nichts eigenmächtig ausblenden

| Kennzahl | v67 | v68 |
|---|---:|---:|
| Aktive Aktivitäten gesamt | 316 | **603** |
| davon öffentlich | 194 | **481** |
| davon privat (nur Privatmodus) | 122 | **122** |
| Archivbestand (unverändert erhalten) | 603 | **603** |
| Archivierte öffentliche Clips (nicht angeboten) | 287 | **0** |
| Aus dem v67-Archiv wiederhergestellt | – | **287** |
| Bereich „Nicht zugeordnete Animationen“ | – | **20** (14 Ouija/Fantasie + 6 spontane Szenen) |
| Technisch inkompatible Clips | – | **0** (alle 603 GLB-Clips vorhanden und analysierbar, inkl. `animations_scenes.glb`) |
| Rekonstruierte Originalnamen (aktive öffentliche Clips) | 80 | **178** |
| Neutrale, aus der Bewegungsanalyse abgeleitete Namen | 138 | **138** (16 öffentlich + 122 privat) |
| Bibliotheksbereiche | 5 | **6** (`alltag`, `sport`, `unterhaltung`, `ruhe`, `unassigned`, `private`) |
| Eindeutige Sprachbefehle/Alternativen | 316 | **603** (kollisionsgeprüft) |

- **Vollständige Wiederherstellung:** Der Generator (`tools/build_v67_library.py`, auf v68 erweitert; `tools/motion_analyze_v67.py` analysiert jetzt auch `animations_scenes.glb`) aktiviert sämtliche 481 öffentlichen Archivclips. Die 6 Clip-Ressourcen mit fehlender Archivdauer (`rascgal_workout_01/02/03`, `ds_getready_01/02/03`) werden über das Szenenmanifest mit gültiger Dauer versorgt. Das Archiv `activities_archive_v62.json` bleibt unverändert (603 Einträge).
- **Nicht zugeordnete Animationen:** Die 14 Ouija-/Fantasie-Clips und die 6 „Spontane Szene“-Clips liegen vollständig erhalten und einzeln auswählbar im neuen Bereich `Nicht zugeordnete Animationen` (`section: unassigned`), jeweils mit dokumentiertem `unassigned_reason`. Sie erzwingen keine Modellvariante.
- **Gruppierung und Einzelauswahl:** Jeder Clip hat eine `family` (Tanzsequenzen, Sitzhaltungen, Vertraulichkeiten, Ablehnung, Knien, Trost, Gespräche, Gehen, …) und bleibt als eigene Karte anklickbar. Originalnamen (`original_name`, nur mit Paketbeleg) und `resource_id` bleiben erhalten; die UI zeigt Originalname, Dauer, Szene, Bewegung, Möbel und Look-Freigaben.
- **Technische Inkompatibilität:** Das Schema unterstützt `incompatible` + `incompatible_reason`; inkompatible Karten wären sichtbar, mit Ursache markiert und nicht startbar (Client, Sprachbefehle, Playlists und Living-Controller schließen sie aus). Im v68-Bestand ist **kein** Clip inkompatibel: alle 603 Clips wurden gegen die vorhandenen GLB-Assets und die Skelettanalyse geprüft. 6 Clips mit unvollständiger Archivdauer sind über das Szenenmanifest vollständig kompatibel.
- **Private Bibliothek:** Alle 122 privaten Clips bleiben ausschließlich im Privatmodus sichtbar/nutzbar. Das Web-Manifest enthält weiterhin keine Paket-/Quellnamen, keine privaten Originalnamen und keine Secrets. Das vollständige lokale Manifest `Avatare/Animations/private_clips.json` behält die Quellzuordnung.

## 2. Verbindliche Bekleidung bei Kategorie NUDE (Abschnitt 9)

- Alle 122 expliziten privaten Clips sind der Kategorie **NUDE** zugeordnet (`category: "nude"`, `category_tags: ["nude","privat"]`, `required_outfit: "nude"`, `nude_required: true`, `outfits: ["nude"]`). Die Privatsphären-/Zugriffsbeschränkung bleibt unverändert: Kategorie und Clips erscheinen nur im ausdrücklich aktivierten Privatmodus.
- Öffentliche Clips – auch mehrdeutige/suggestive oder nicht zugeordnete – haben **keine** Modellpflicht (`required_outfit` fehlt); sie erzwingen keine Modellvariante.
- **Einzelanimation (Hauptavatar):** Beim Start wird geprüft, ob NUDE erlaubt ist (Privatmodus) und der Avatar das NUDE-Modell besitzt. Danach wird `State.requiredOutfits[avatarId] = {outfit:'nude', activityId, until}` gesetzt; `outfitForAvatar` liefert für genau diesen Avatar NUDE, Modell wird geladen. Der zweite Avatar bleibt unverändert.
- **Einzelanimation (zweiter Avatar):** Über das Ziel „Zweiter Avatar“ wird nur der Companion gesperrt/umgestellt; eine Änderung des Hauptavatars beendet die Companion-NUDE-Aktivität nicht.
- **Gemeinsame Animationen:** Paar-Rollen tragen `required_outfit` je Rolle; die Zuordnung erfolgt pro beteiligtem Avatar getrennt (inkl. `swap`-Rollen). Öffentliche nichtsexuelle Paare haben keine NUDE-Pflicht und erzwingen keine Outfit-Änderung.
- **Während der Wiedergabe:** Die Modellvoraussetzung hat Vorrang vor manueller und automatischer Auswahl. Ein Klick auf dasselbe NUDE-Modell lässt die Animation weiterlaufen; ein Klick auf ein inkompatibles Outfit beendet die laufende Aktivität geordnet (Director/Companion-Aktion gestoppt, Paar-/Aktivitätszustand bereinigt), gibt alle Sperren frei und aktiviert danach den neu gewählten Look mit Toast-Hinweis.
- **Automatische Wiederherstellung:** Endet die NUDE-Animation natürlich (Timer auf Basis der Aktivitätsdauer), wird nur die Sperre entfernt; der zuletzt manuell gewählte Look (`outfitsByAvatar`) bleibt unangetastet und wird wieder aktiv. Es werden keine manuellen Outfits überschrieben.
- **Living Mode:** Automatische Living-Outfits landen nur in `State.autoOutfits` (transient) und überschreiben weder manuelle Outfits noch NUDE-Sperren; manuelle Outfit-Auswahl im Living Mode beendet eine laufende NUDE-Pflichtaktivität geordnet und setzt den neuen Look. Der Living-Controller liefert `required_outfit` in Rollen-/Companion-Payloads mit.
- **Privatmodus aus:** Eine laufende NUDE-Aktivität wird geordnet beendet, Sperren werden gelöscht, die effektive Kleidung fällt auf Alltag zurück (Zugriffsbeschränkung mit Hinweis). Gespeicherte manuelle Präferenzen bleiben erhalten und werden bei erneut aktiviertem Privatmodus wieder wirksam.
- **Automatisierte und Browser-Nachweise:** `tests/test_v68_corrections.py` prüft Datenmodell, Validierung (NUDE-Kategorie ohne Pflicht wird abgelehnt), UI-Verträge und Living-Plumbing. Der reale Browserlauf (`docs/v68_ui_verification.json`) belegt: Start/Modellladung NUDE nur am Ziel-Avatar, manueller Konflikt beendet Aktivität, natürliches Ende stellt Sport wieder her, Companion-Einzel-NUDE unabhängig, nichtsexuelles Paar und Ouija-Clip ohne Zwang, Privatmodus-aus beendet und sperrt, Living-Mode-Sperre bleibt trotz automatischer Outfits stabil.

## 3. Ursache und Behebung des Outfit-Zurückspringens

**Gefundene Ursachen (in `web/app.js` / `web/static/app.js`):**
1. `settingsForStorage()` und `sanitizeSettings()` wandelten `nude`/`basis`/`privat` in `alltag` um. Da `runtimePrivate` beim Start zunächst `false` ist, gingen gespeicherte private Outfits schon vor der Serverantwort verloren; nach Neuladen/Privatmodus-Wechsel erschien Alltag.
2. `applyLivingOutfits()` rief pro Server-Aktion `setAvatarOutfit()` auf und schrieb die vom Tagesplan gelieferte Kleidung (`desiredOutfitPreservingCurrent`) in den manuellen Zustand – dadurch überschrieb jede Living-Aktion (und jedes Paar mit `primaryOutfit`) die letzte manuelle Wahl.
3. `startGalleryActivity()` schrieb `opts.outfit` über `setAvatarOutfit` in den expliziten Zustand.
4. `onPrivate(false)` überschrieb `outfitsByAvatar`/`livingOutfits` mit Alltag bzw. löschte sie.
5. Der Living-Outfit-Select war im Markup nicht mehr vorhanden, aber die Zustandslogik vermischte manuelle und automatische Outfits; es gab keine Trennung zwischen „zuletzt bewusst gewählt“ und „automatisch vorgegeben“.
6. Die Modellladung selbst war bereits token-geschützt (`_loadModel`-Token); späte Ladungen überschreiben keine neuere Auswahl. Die Ursache lag im Zustand, nicht im Modell-Cache.

**Behebung:**
- `outfitsByAvatar` ist die einzige Quelle für bewusste manuelle Outfits je Avatar und wird (inkl. NUDE/Basis) gespeichert; Zugriffsrechte werden erst zur Laufzeit über `State.isPrivate` geprüft.
- Priorität in `outfitForAvatar`: NUDE-Pflicht-Lock > manuelles Outfit dieses Avatars > Living-Override > automatisches Living-Outfit (`State.autoOutfits`) > Fallback. Der Fallback des Hauptavatars gelangt nie auf den Companion.
- `applyLivingOutfits` aktualisiert ausschließlich `State.autoOutfits` und ruft weder `setAvatarOutfit` noch `saveSettings` auf.
- `startGalleryActivity` setzt `opts.outfit` nur noch als automatisches Outfit.
- `onPrivate(false)` löscht keine gespeicherten Vorlieben mehr; es leert nur automatische Outfits und beendet NUDE-Sperren.
- Schnelle Wechsel werden über den Modell-Token und die Zustandspriorität abgesichert; verzögerte Antworten können eine spätere Auswahl nicht zurückdrehen.
- **Browser-Nachweise (Edge 1440×900, isolierter Server):** Sport/Nude blieben über Szenenwechsel, Companion entfernen/hinzufügen, schnelle 4-fach-Wechsel und Neuladen (nach Privatmodus-Wiederherstellung) erhalten. Während eines laufenden nichtsexuellen Paares blieben Aktivität und Companion-Aktion beim Outfitwechsel beider Avatare aktiv, Drift 0, Outfits getrennt. 32/32 Outfitvarianten (8 Avatare × Alltag/Sport/Nude/Basis) luden erfolgreich mit sichtbaren Unterschieden (`$TMPDIR/v68_matrix_sheet.jpg`, lokal); 0 Page-/Konsolenfehler.

## 4. Räumliche und anatomische Paar-Korrektur

- **Bestand:** Weiterhin 60 kuratierte öffentliche Paare (23 Familien, 0 private, 0 synthetische Tanz-/Einzelkombinationen). Kein Tanzpaar wurde erfunden.
- **Methode (`tools/build_v68_pairs.py`):** Für jede Paar-Hälfte werden die echten Skelettpositionen (Kopf, Hände, Schultern, Ellbogen, Torso, Becken, Knie, Füße, Zehen) aus den GLBs über die Clipdauer ausgewertet; Ausrichtung aus Fuß-/Zehenrichtung (bei den seitlich gefüßten Sitzclips `ls_sit_floor_03/04` aus der Schulterlinie), Körpergrößen/Proportionen aus dem tatsächlichen Skelett. Pro Paar werden Position, Tiefe und Yaw je Rolle bestimmt und gegen Kernkörper-Überlappung, Kopf-/Handdurchdringung und Gliedmaßenkollision optimiert.
- **Interaktionsfamilien/-intents:** 44 Dialoge, 3 Umarmungen, 3 Küsse, 2 Hand-am-Gesicht, 2 Trost, 2 Bett, 1 Paargespräch (nah), 3 Begrüßungen. Jede Familie hat eigene Ausrichtung/Spreizung; zusätzlich gibt es clipspezifische Korrekturen (z. B. `Sitzgespräche`: Sitzwinkel nach lokal unterschiedlicher Clip-Ausrichtung; `Stirnkuss`: frontal gegenüber mit 0,35 m Beckenabstand; `Vertraulichkeit · Umarmung/Kuss/Hand am Gesicht`: nebeneinander mit bewusst getauschter A/B-Seite, damit die ausgestreckten Arme zum Partner zeigen; `Trost`: 0,44–0,50 m, Komforter rechts, Hand am Oberarm/Backen).
- **Dynamische Kontaktkorrektur:** 10 Kontaktpaare (4 Stirnkuss, 4 Vertraulichkeiten körperlich, 2 Trost) tragen einen `contact_plan` aus der realen Pose (Hand, Zielpartner, Zielknochen, lokaler Oberflächen-Offset, Radius, Winkelbegrenzung). Der Companion-Client führt nach Mixer/Grounding eine begrenzte Zwei-Knochen-CCD-IK pro Frame aus und hält den Handkontakt über die Bewegungsphase stabil (inkl. Selbstkontakt Hand auf eigener Brust bei Trost). Für Kuss/Umarmung verstärkt `_partnerGaze` zusätzlich Kopfneigung/-drehung zum Partner. Yaw-Grenze im `_duoOffsets` wurde von ±1,0 auf ±π erweitert, damit seitlich/rotiert authorisierte Clips korrekt ausgerichtet werden.
- **Vorher/Nachher (Skelettmetriken, `docs/v68_pair_before_after.json`):**
  - Mittlere Paar-Ausrichtung in Dialog-/Begrüßungs-/Nahpaaren: **0,249 → 0,536** (Stehgespräche einzeln 0,24 → 0,84; Sitzgespräche bewusst moderate Innenwendung).
  - Kontaktpaare: mittlere Kopfabstände **0,80–1,19 m → 0,23–0,59 m**; mittlere Handlücken **0,20–1,07 m → 0,00 bzw. Oberflächenkontakt** (negativ = leichte Kompression/Umarmung).
  - Kernkörper-Durchdringung über alle 60 Paare max. **0,013 m** (nur weiche Kuss-/Sitzkompression, Toleranz 0,02 m); Kopf-Durchdringung 0.
  - Frühere generische Aufstellung (alle Paare ±0,55 m / ±0,24 rad) ließ insbesondere `Vertraulichkeit · Umarmung/Kuss/Hand am Gesicht` und `Trost` mit bis zu 1,07 m Handlücke ins Leere greifen; diese Paare sind jetzt korrigiert.
- **Echte Renderings:** Alle 60 Paare wurden einzeln in 4 Phasen (Beginn, Kontaktphase, Verlauf, Ende) in Edge/Chromium 1440×900 gerendert (240 Screenshots, 0 Fehler) und in 6 Kontaktbögen mit allen 60 Paaren visuell gesichtet. Vier Avatar-Kombinationen decken alle 8 Avatare mit unterschiedlichen Proportionen ab: Mateo Busch + Colten DeRozen (0–14), Matthias Schweighöfer + Ian Francis (15–29), Mark Phillips + Anton Drieger (30–44), Johnny Schwarz + Jannik Schumann (45–59). Alle 60 zeigten synchrone Bewegungen (Drift 0 in allen Kontakt-/Verlaufsproben), plausible Ausrichtung/Abstände, keine sichtbaren Sprünge, kein Greifen ins Leere, kein Schweben; nach Ende blieb der Companion sichtbar und in Idle. Kontakt-IK-Abstände lagen in allen Proben ≤ 0,065 m (überwiegend 0,00–0,03 m). Einzelheiten: `docs/v68_pair_visual_verification.json`; Rohbilder/Kontaktbögen lokal unter `$TMPDIR/v68_pairs_visual` bzw. `$TMPDIR/v68_pair_sheets` (nicht versioniert).

## 5. UI, Tests, Cache und Abnahme

- **UI erhalten/erweitert:** v67-Desktop-Dock und Mobile-Sheet bleiben; Bibliothek zeigt 481 öffentliche Clips in 5 öffentlichen Bereichen inkl. „Nicht zugeordnete Animationen“ (Desktop und WebKit 390×844: kein horizontaler Overflow, 44-px-Select, mobil private 122 Items, NUDE-Kategorie-Chip). NUDE-Karten tragen „NUDE · Modellpflicht“; inkompatible Karten wären deaktiviert mit Ursache. Private Bibliothek weiter nur im Privatmodus.
- **Tests:** **340/340 Python-Tests OK** mit isoliertem `VISIBLE_DATA` (328 bestehende, an v68-Kataloge/Build-Version angepasst + 12 neue in `tests/test_v68_corrections.py`); `node --check` aller geänderten Webdateien, `tests/test_avatar_cache.js` und `tests/test_v68_cache.js` OK; Webkopien `web/app.js` ↔ `web/static/app.js` und `web/index.html` ↔ `web/static/index.html` synchron.
- **Akzeptanzsuite:** `tests/run_acceptance.py` mit isoliertem Datenverzeichnis: **28/29 bestanden**; die Gesamtprüfung endete erneut durch WebSocket-Keepalive-Timeout (1011) während der lokalen Whisper-Wake-Stufe, kein fachlicher Prüfpunkt schlug fehl (`docs/v68_acceptance.json`).
- **Modell-Cache für iPhone 13:** Der LRU-Puffer-Cache ist jetzt geräteabhängig: Desktop/Windows 12 Einträge, iPhone/iPod oder `navigator.deviceMemory ≤ 4` (iPhone 13: 4 GB RAM) nur **4** Einträge (zwei Avatare × Alltag/Sport). Die 32 Avatar-GLBs sind im Mittel ca. 10 MB groß; damit sinkt das rohe Puffer-Budget von ca. 120 MB (12) auf ca. 40 MB (4); zwei Avatare mit Alltag+Sport belegen ca. 34,9 MB. NUDE/Basis werden außerhalb des Privatmodus weiterhin nicht gecacht (`_trimCache`). Test `tests/test_v68_cache.js` belegt Desktop 12 vs. iPhone/4-GB 4.
- **Grenzen / ehrlich offen:** Keine physische iPhone-13-/Windows-Geräteabnahme; alle Browserprüfungen fanden in Edge/Chromium bzw. WebKit-Emulation auf dem Mac statt. Kein neuer realer 15-Minuten-Wall-Clock-Living-Lauf in v68 (der v67-Lauf bleibt historischer Nachweis; v68-Living wurde im Browser inkl. NUDE-Sperre/Outfit-Persistenz sowie in simulierten Controller-Tests geprüft). Die Paar-Sichtprüfung erfolgte über echte Renderings/Kontaktbögen, nicht als Vollvideo-/Bewegungsflussanalyse jedes Einzelclips. Für jede der 122 privaten NUDE-Animationen wurde die Kategorie-/Pflichtzuordnung technisch geprüft, nicht jede einzeln visuell gesichtet; die 60 öffentlichen Paare wurden vollständig gesichtet.

## 6. Deployment auf Spooky (Produktion)

_wird nach dem Rollout ergänzt._
