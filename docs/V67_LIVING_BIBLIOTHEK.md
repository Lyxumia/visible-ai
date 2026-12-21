# v67: Lebendige Bibliothek, gemeinsame Aktivitäten, klare Steuerung (Build `mateo-v67`)

Stand: 21.12.2026 · Branch `opencode/v62-fix` · vorheriger Produktionsstand `mateo-v66` (Commit `6be9903`)

v67 überarbeitet die Aktivitätsbibliothek, den Paar-/Synchronisationskatalog, die Living-Mode-Steuerung und die Oberfläche grundlegend. Identität, Charakter, Stimme, Mastergesicht und die v66-Körperbehaarung (Textur-Groom, Mipmaps/Anisotropie, entfernte 3D-Beinröhren) bleiben unverändert. Alle Zahlen unten stammen aus reproduzierbaren lokalen Läufen; die maschinenlesbaren Nachweise liegen in `docs/v67_library_report.json`, `docs/v67_ui_verification.json` und `docs/v67_performance.json`.

## 1. Bibliothek und Metadaten

Reproduzierbarer Generator: `tools/build_v67_library.py` (liest `activities_archive_v62.json`, den v66-Baseline-Katalog `Avatare/Animations/activities_v66_baseline.json`, `library_manifest.json`, `Avatare/Animations/library_clips.json` und das vollständige private Manifest; führt die GLB-Bewegungsanalyse aus `tools/motion_analyze_v67.py` aus).

| Kennzahl | Wert |
|---|---:|
| Aktive Aktivitäten gesamt | **316** |
| davon öffentlich | **194** |
| davon privat (nur Privatmodus) | **122** |
| Archivbestand unverändert | **603** (481 öffentlich + 122 privat) |
| Neu aus dem Archiv kuratierte öffentliche Clips (echte Gesprächs-/Nähe-Hälften) | **103** |
| Weiterhin archiviert (nicht angeboten) | **287** öffentliche Clips |
| Rekonstruierte Originalnamen (öffentliche aktive Clips, Paketlabel belegt) | **80** |
| Originalnamen im gesamten Library-Manifest (394 Clips) | **178** |
| Verständliche deutsche Anzeigenamen mit separat erhaltenem Originalnamen | **74** |
| Neutral aus der Bewegungsanalyse vergebene Namen insgesamt | **138** (16 öffentliche Pack-Clips + 122 private) |

- **Originalnamen nur mit Beleg:** Übernommen wurden ausschließlich echte Labels aus den Quellpaketen/Manifesten (z. B. `Man 2 (Talking/Serious)`, `He Hug Kiss On The Forehead`, `Deadlift Animation`). Rein numerische oder generische Labels (`1`, `Animation 1`, `Privatclip 7`) werden nicht als Originalname ausgegeben.
- **Neutrale Namen aus Bewegungsanalyse:** Für 16 öffentliche Clips mit Pack-Präfix (RASCGAL, STORMI, TINISIMS, KOYA, KS, Utopya) und alle 122 privaten Clips wurden Gelenkpositionen über die gesamte Clipdauer ausgewertet (Haltung stehend/sitzend/liegend, Intensität ruhig/moderat/aktiv, statische Pose vs. Bewegung, Armhaltung, Reisedistanz). Beispiele: `Sitzsequenz 1 · ruhige sitzende Pose`, `Tanzsequenz 1 · moderate stehende Bewegung`, `Geste 1 · aktive stehende Bewegung`, `Sitzende moderate Bewegung 1 · Arme tief`. Interne Ressourcen-ID (`resource_id`) und ggf. Originalname bleiben erhalten; Originaldateien werden nicht gelöscht.
- **Bibliotheksbereiche:** `Alltag & Entspannung`, `Sport & Bewegung`, `Unterhaltung & Gespräche`, `Ruhe & Schlaf`, `Private Bibliothek`. Jede Aktivität trägt u. a. `section`, `family` (Variantengruppierung), `participants`, `furniture`, `outfits`, `motion`, `original_name`, `source`, `resource_id`.
- **Varianten:** Ähnliche Clips sind über `family` gruppiert (z. B. Tanzsequenzen, Sitzhaltungen, Stuhlsitz-Gespräche, Stirnkuss, Vertraulichkeiten); die UI fasst sie unter einem Familienkopf zusammen, hält aber jede Variante direkt anklickbar.

### Private Bibliothek

- Alle **122** privaten Clips bleiben ausschließlich im Privatmodus sichtbar/nutzbar; das Web-Manifest `web/static/avatar3d/private_clips.json` enthält keine Paket-/Quellnamen und keine privaten Originalnamen (weiterhin geprüft). Das vollständige lokale Manifest `Avatare/Animations/private_clips.json` behält Quellzuordnung, Ressourcen-Keys und – wo belegt – `original_name` (aus `source_clip_name`).
- Kategorisierung aus der Bewegungsanalyse: **55 sitzend, 34 liegend, 33 stehend**; Intensität **86 ruhig, 33 moderat, 3 aktiv**; alle 122 mit eindeutigem neutralem Anzeigenamen.
- **Keine privaten Paare mehr:** Der v56-Katalog enthielt 61 künstlich paarweise aus Einzelclips gebildete „Privat-Paare“. Die private Bibliothek besteht aus Einzelclips; diese werden nicht als „gemeinsam“ angeboten.

## 2. Gemeinsame Aktivitäten und Synchronisation

- **Katalog:** `web/static/avatar3d/pair_animations.json` (v67) enthält **60 kuratierte Paare** in **23 Familien**, ausschließlich öffentlich, **0 private Paare**. 152 der 212 v56-Paare (synthetische Kombinationen, private Scheinpaare, Einzel-Wiederholungen) wurden entfernt.
- **Belegklassen:** 35 Paare über explizite Rollenlabels (`TALK`/`LISTEN`, `He`/`She`, `Talking`/`Listening`) aus derselben Pose-Pack-Reihe, 25 über dieselbe Pose-Pack-Reihe mit aufeinanderfolgenden Set-Nummern/identischer Dauer und komplementären Namen (`Sitzgespräch 1/2`, `Bettgespräch 1/2`, `Ausdrucksgespräch 1/2` usw.).
- **Kompatible Outfits:** Alle 60 öffentlichen Paare sind für **alle vier Looks** (`alltag`, `sport`, `nude`, `basis`; Nude/Basis weiterhin nur im Privatmodus) freigegeben (`outfits: "all"`, `outfits_detail`). Nichtsexuelle gemeinsame Aktivitäten funktionieren damit auch in privaten Outfits; getestet mit Nude/Basis ohne Outfitwechsel.
- **Synchrones Zeitmodell:** Beide Rollen erhalten dieselbe Startzeit, dieselbe Dauer und dasselbe Ende (`startedAt`, `holdUntil`, keine B-Rollen-Verzögerung mehr). Die Client-Uhr ist die gemeinsame Uhr (`_clientClock`); primäre und Companion-Animation werden pro Frame auf die Wanduhr-Phase synchronisiert, sodass auch Modell-/Outfit-Nachladen oder ein kurzzeitig niedriger Frame-Durchsatz keine Zeitdrift erzeugt. `getPairSyncMetrics` meldet Pair-ID, Rollenclips, Phasen und Drift; alle Messungen in Browserläufen ergaben **Drift 0**.
- **Rollen/Positionierung:** Paare definieren Rollen A/B, Szene, Platzierung (`sofa_pair`, `floor_pair`, `bed_pair`, `standing_pair`, `face_pair`), Ausrichtung, Mindestabstand und Kontakt. Die v67-Sichtprüfung korrigierte u. a. die Stirnkuss-/Umarmungspaare: Diese beiden Hälften sind stehende statische Posen (die She-Hälften sind um 180° gedreht); mit gemeinsamer Ausrichtung, engem Kontaktabstand (ca. 0,45–0,52 m) und Szene Wohnbereich bilden sie eine plausible Umarmung/Stirnkuss-Pose. `Ausdrucksgespräche` sind sitzend und wurden auf Sofa/`sofa_pair` korrigiert. Paare mit nicht passenden Rollen (z. B. stehende/sitzende Mischung) wurden entfernt.
- **Abschluss:** Bei Ablauf enden primäre und Companion-Aktion gemeinsam; der Companion bleibt sichtbar und fällt auf seine Idle-Pose zurück. Bei unabhängigen Parallelaktivitäten kann der Companion einzeln neu starten, ohne den Hauptavatar zu unterbrechen (`primary_unchanged`).

## 3. Oberfläche: vier klare Bereiche, Desktop-Dock, kompakte Mobile-Steuerung

- **Vier Bereiche statt fünf verschachtelter Tabs:** `Avatare`, `Betriebsmodus`, `Aktivitäten`, `Umgebung`. Der frühere separate Outfit-Tab ist in `Avatare` aufgegangen (Outfit je Avatar separat); `Szenen` + Zusatzoptionen bilden `Umgebung`; der frühere Living-Tab ist `Betriebsmodus`.
- **Jederzeit sichtbare Statusleiste:** Moduswahl (Manuell/Autonom/Pausiert) plus Live-Zeile mit anwesenden Avataren, laufender Aktivität inkl. Kennzeichnung „Automatisch“/„Manuell“ und Aktivität des zweiten Avatars. Die Living-Aktion trägt ihre Quelle (`source`) und wird in der Statusanzeige geführt.
- **Avatare:** Hauptavatar-Karten, zweiter Avatar per Auswahl hinzufügen/entfernen (`Entfernen`-Button), klare Anwesenheits-Chips (Hauptavatar/zweiter Avatar), separates Outfit-Raster für Haupt- und zweiten Avatar. Outfitwechsel des einen Avatars verändert den anderen nicht mehr und bricht eine laufende Paar-/Einzelaktivität nicht ab.
- **Desktop (≥ 900 px):** Die Steuerung ist ein seitliches Dock rechts neben der Bühne (Breite ca. 340–430 px, `right = Rail + 12 px`, Höhe zwischen Kopfzeile und Fuß), kein zentriertes Bottom-Sheet über dem Avatar. Messung 1440×900: Sheet `x=951`, Breite `389`, Bühnenmitte `676` → Avatar nicht verdeckt; Sheet vollständig im Viewport. Kategorien als direkt anklickbare, umgebrochene Chips (keine horizontale Scrollleiste).
- **Mobile (Portrait, WebKit-Emulation 390×844):** Kompaktes Sheet (max. 66 dVh, gemessen 557 px), Suchfeld 44 px, Tabs 44 px, Bereichsauswahl als 44-px-Select statt langer Chip-Liste, umgebrochene Filter, große direkte Aktivitätskarten. Kein horizontaler Overflow (`scrollWidth == clientWidth` in Dokument und Sheet). Sheet lässt sich über Griff/Kopf per Pointer/Touch nach unten wegziehen (schließt zuverlässig) und schließt nach dem Start einer Aktivität auf schmalen Geräten automatisch.
- **Aktivitäten:** Suche über Anzeigename, Originalname, Befehl, Familie, Bereich und Bewegung; Typfilter (Alle/Gemeinsam/Einzel/Privat), Kategorie-Filter; gemeinsame Aktivitäten zuerst nach Familien gruppiert mit Rollen A→B, Dauer, Szene, Outfit-Badges und direktem „Gemeinsam starten“; darunter Einzelaktivitäten nach Bereichen/Familien mit Metadaten (Originalname, Dauer, Szene, Avatarzahl, Looks, Bewegung, Möbel). Befehls-Editor-Rauschen ist hinter dem Schalter „Befehle“ verborgen.
- **Umgebung:** Karte „Aktuelle Umgebung“ mit Szenenname/Untertitel und Modus (Manuell/Automatisch), Umschalter „Automatisch“ (wählt je nach Tageszeit Wohnbereich/Sofa/Schlafzimmer, ohne laufende Aktivitäten zu unterbrechen), Szenenkarten (manuelle Auswahl schaltet Automatik aus), Dusche, Ansicht und Zylinder-Optionen unter „Erweitert“.
- **Privatmodus:** Weiterhin explizit zu aktivieren; sperrt Nude/Basis außerhalb, zeigt im Privatmodus die private Bibliothek (122 Clips, nach Haltung gruppiert) und blendet sie beim Ausschalten wieder aus (Sperrhinweis). Private Vorschaudaten/Assets werden nicht öffentlich gecacht.

## 4. Autonomer Living Mode mit zwei Avataren

- Der Controller (`app/living.py`) wählt gemeinsame Paare nur noch aus dem echten Paarkatalog und nur in der aktuellen Szene; dadurch keine zufälligen Szenenwechsel durch Paare. Für Schlaf, Hygiene und Sport gibt es keine echten gemeinsamen Clips → beide Avatare agieren parallel und unabhängig im selben Raum, statt ein Paar vorzutäuschen.
- `SHARED_POOLS` wird aus den echten Paar-Rollen abgeleitet. Soziale Pläne (`shared`/`parallel`/`withdraw`/`rest`) funktionieren weiter; wenn für einen Shared-Fokus (z. B. Tanz/Sport) kein echtes Paar existiert, fällt der Controller auf ein passendes Gesprächs-/Nähepaar in derselben Szene zurück bzw. führt beide unabhängig aus.
- Gemeinsame Aktionen tragen identische `hold_s`, `started_at`/`sync_started_at` und `ends_at`; der Client startet primäre und Companion-Rolle auf derselben lokalen Uhr. Der Companion erhält bei Outfit-/Modellwechsel seine laufende Aktion mit korrekter Phase zurück (kein Verschwinden, kein Idle-Neustart).
- **Realer 15+-Minuten-Lauf:** siehe Abschnitt 6 (wird nach Abschluss des finalen Laufs eingetragen).

## 5. Performance und Speicher

- **Modell-Cache:** Der LRU-Puffer-Cache wurde von 4 auf 12 Einträge erweitert, damit zwei Avatare mit mehreren Looks sich nicht gegenseitig verdrängen. Beide Avatare nutzen denselben Client-Cache; nach dem Laden werden die Looks vorab geladen (`_preloadOutfits`, privat nur im Privatmodus).
- **Gemessener Lauf (Edge/Chromium headless, 1440×900, isolierter lokaler Server):**
  - Initial zwei Avatare: 4 Modell-Requests (`matthias_schweighoefer/alltag|sport`, `colten_derozen/alltag|sport`), Cache 3–4 Einträge.
  - **24 Outfit-Wechsel** (abwechselnd Haupt- und zweiter Avatar): nur **1 zusätzlicher** Modell-Request (Nachzügler des Vorladens), danach 0 weitere; Cache bleibt bei 4.
  - Renderer-Ressourcen: Geometrien 8 → 34, Texturen 10 → 88 → 95 nach Paarlauf; keine unbegrenzte Zunahme, kein Renderer-/Kontext-Neustart, keine Page-Errors. JS-Heap im Headless-Lauf 250–421 MB (stark schwankende GC-Messung, kein Device-Benchmark).
  - Paarlauf: 59,8 FPS im Mittel (Minimum 58) headless; Sync-Drift 0.
- **Kataloggrößen:** `pair_animations.json` 200.282 → 74.558 B (weniger, aber echte Paare); `activities.json` 67.638 → 298.041 B und `private_clips.json` 11.472 → 60.576 B (durch Metadaten/Bewegungsprofil; `library_manifest.json` unverändert 218.958 B). Die 32 Avatar-GLBs und `animations_private.glb` bleiben aus v66 unverändert (v66: 321.596.708 B GLB-Gesamtbestand, −21,4 % gegenüber v65).
- **Keine zusätzlichen Renderloops/WebGL-Kontexte:** Paar-Synchronisation und Companion laufen im bestehenden gemeinsamen RAF-Loop; `node --check` und Browserläufe ohne Fehler.

## 6. Abnahme und Nachweise

### Automatisierte Tests
- **328/328 Python-Tests OK** mit isoliertem `VISIBLE_DATA` (311 bestehende, an v67-Kataloge/Build-Version angepasst + 17 neue Tests in `tests/test_v67_library.py`), inkl. Metadaten-/Zugriffs-/Paar-/Living-/UI-Verträgen. `node --check` für alle geänderten Web-Dateien und die Node-Regressionstests (`tests/test_*.js`, inkl. angepasstem Cache-Test für 12 Einträge) OK; Webkopien synchron.
- **Ende-zu-Ende-Akzeptanz (`tests/run_acceptance.py`, isolierte Daten, Build `mateo-v67`, lokaler Server):** **28 von 29 Prüfungen bestanden** (HTTPS/Health, Pairing, Geräte-WS, Audio/Timeline/Barge-in, Medien-Signatur, Spanisch, Listen/Aufgaben/Timer/Wetter/Suche, Sprachsteuerung, Profile, Gedächtnistrennung, Privatmodus). Die Gesamtprüfung wurde durch einen **WebSocket-Keepalive-Timeout (1011)** während der langen lokalen Whisper-Wake-Word-Stufe beendet, bevor die Folgeprüfungen (u. a. Dienst-Neustart-Persistenz) liefen; kein fachlicher Prüfpunkt schlug fehl. Ergebnis unredigiert (aber ohne Secrets) in `docs/v67_acceptance.json`.

### Browser-/Sichtprüfung (echte Renderings, lokal)
- Edge/Chromium 1440×900 und WebKit-Emulation 390×844 (kein physisches iPhone): 0 Page-Errors; Screenshots lokal unter `$TMPDIR/v67_probe/` (nicht versioniert): `final_desktop_avatars.png`, `final_desktop_activities.png`, `final_desktop_pair_sofa.png`, `final_desktop_environment.png`, `final_desktop_mode.png`, `final_desktop_avatars_two.png`, `final_mobile_avatars.png`, `final_mobile_activities.png`, `final_mobile_environment.png`, `final_mobile_mode.png`, `final_mobile_pair_sofa.png`; Paarbeispiele `v2_pair_forehead_kiss_01.png`, `v2_pair_forehead_kiss_04.png`, `v2_pair_expression_01.png`, `pair_pair_sit_floor_03.png`, `pair_pair_bed_talk_01.png`, `pair_pair_standing_01.png`.
- Geprüfte Interaktionen: zweiter Avatar hinzufügen/entfernen; getrennte Outfits (Hauptavatar Sport, Companion bleibt Alltag, danach Companion Sport); direktes Starten von Paaren per Klick/Tap; synchroner Abschluss mit sichtbarem Companion; Umgebung automatisch (Wohnbereich) und manuell (Studio, Automatik aus); Privatmodus-Bibliothek mit 122 Clips und neutrale Namen; Schließen per Drag-Geste; keine horizontale Scrollleiste in der Aktivitätsliste.
- **Sichtbare Paarprüfung:** Sitzgespräch auf dem Sofa, Bodensitz-Gespräch (Schneidersitz), Ausdrucksgespräch, Umarmung/Stirnkuss (stehend), Bettgespräch, Stehgespräch und Begrüßung wurden als echte WebGL-Renderings gesichtet und auf Ausrichtung, Abstand und fehlende offensichtliche Durchdringung geprüft. Nicht jedes der 60 Paare wurde einzeln frame-weise gesichtet; die übrigen Paare beruhen auf denselben belegten Rollen-/Pose-Pack-Regeln.

### Autonomer Living-Mode-Lauf (real, ≥ 15 Minuten)
- **Realer Lauf (finaler Stand, Build `mateo-v67`, lokaler Server + Edge/Chromium 1440×900, zwei Avatare Matthias + Colten, 964,1 s = 16,1 min, 95 Proben à 10 s, keine Eingriffe):**
  - Modus durchgehend `living`, 0 Page-/Konsolenfehler; **0 Zeitdrift** (`|drift| = 0` in allen Paarproben).
  - **28 verschiedene Primäraktivitäten**, **46 Aktivitätswechsel**; **20 gemeinsame Paare** gestartet und **20 vollständig abgeschlossen** (Paar verschwindet nach Ablauf, Companion bleibt sichtbar und wechselt in Idle bzw. neue Aktion); zusätzlich mehrere unabhängige Parallelaktivitäten des zweiten Avatars (z. B. `Sofaruhe 1` + eigene Aktivität) im selben Raum.
  - Sichtbare Abstände 0,745–1,771 m; Szenen während des Fensters konsistent `sofa` (Mittags-/Entspannungsblock, keine Zufallsszenenwechsel).
  - FPS im Headless-Lauf: Median 60, Mittel 59,98, Minimum 58.
  - Screenshots aus dem Lauf: `$TMPDIR/v67_live15_final/live_0030.png`, `live_0210.png`, `live_0390.png`, `live_0571.png`; Rohdaten `$TMPDIR/v67_live15_final/result.json`, kompakte Zusammenfassung `docs/v67_living_15min.json`.

### Grenzen und nicht durchgeführte Prüfungen
- **Keine physische iPhone-/Mobilgerät-Abnahme** und keine physische Windows-/Spooky-Interaktionsprüfung; WebKit-/Chromium-Emulation ersetzt kein echtes iPhone. iOS-Safari-spezifische Touch-/Wake-Lock-Pfade bleiben auf dem Gerät zu bestätigen.
- Die private Bibliothek wurde vollständig technisch geladen/kategorisiert (122/122) und stichprobenartig in der UI geprüft, aber nicht jeder Clip einzeln visuell bewertet. Die Neutralnamen beschreiben nachweislich die gemessene Bewegung, ersetzen aber keine inhaltliche Einzelprüfung.
- Für Tanz, Fitness, Sport und Schlaf existieren in den lokalen Paketen keine belastbar belegten komplementären Mehrpersonenclips; diese Bereiche bleiben daher bewusst parallele Einzelaktivitäten im selben Raum. Es wurden keine neuen „gemeinsamen“ Clips erfunden.
- Originalnamen sind nur dort gesetzt, wo ein Paketlabel belegt ist; für die übrigen Clips wurden neutrale Bewegungstitel vergeben. Die 287 weiterhin archivierten öffentlichen Clips bleiben unangetastet im Archiv.

## 7. Deployment auf Spooky (Produktion)

- **Stand:** Commit `e43ea24` (Branch `opencode/v62-fix`), Build `mateo-v67`; vorherige Produktion `mateo-v66`.
- **Staging/Rollout:** 25 Dateien (App, Web/PWA inkl. Kataloge/Manifeste/Doku/Skripte) per SHA-256-Manifest; 17 bereits vorhandene Dateien nach `C:\Temp\backup-v67-vor-rollout` gesichert, 8 neu ergänzt; `data/`, Secrets, Zertifikate und Pairing-Dateien waren nicht im Paket. Dienst `VisibleAI` gestoppt, Tar entpackt, `app/__pycache__` entfernt, Dienst gestartet → **Running**, **`VERIFY total=25 ok=25 bad=0`**.
- **Produktionsprüfung (`docs/v67_production_verify.json`):** `/api/health` `status=ok`, `web_build=mateo-v67`, `platform=Windows`, `tls=true`; statische Dateien `/`, `/sw.js`, `app.js?v=68`, `avatar3d.js?v=34`, `avatar3d_companion.js?v=11`, `styles.css?v=46`, `activities.json`, `private_clips.json`, `pair_animations.json` status 200 und byteidentisch zu Deployment/Manifest; Galerie **194 öffentlich / 122 privat / 14 Kategorien / 5 Bibliotheksbereiche**, Paare **60**, Probe-Aktivität mit rekonstruiertem Originalnamen (`Sitzgespräch · Mann 2 spricht ernst`), privater Probename neutral (`Sitzende moderate Bewegung 1 · Arme tief`). **24/24** öffentliche/Basis-Modelle byteidentisch; `animations_private.glb` unverändert (24.563.156 B, SHA identisch), unauth 401 / Admin 200; `mark_phillips/nude` mit Admin 200; `pair_count=60` in `/api/client/living`.
- **Zustand vor/nach:** 13 Geräte (Hash `eb955c17cce8c13d`), 10 Gespräche, 175 Nachrichten, `active_avatar=johnny_schwarz`, Living `mode=manual`, Musik aus, Companion `ian_francis` – alle geprüften Nutzerfelder unverändert. Die `config.json` wurde beim Neustart/Client-Reconnect neu geschrieben (gleiche aktive Avatar-/Living-Werte, Hash `cd868918…` → `9215044e…`); keine Gespräche, Geräte oder Erinnerungen verändert. Temporäre Stage-/Remote-Skripte auf dem Server entfernt, Rollback-Backup `C:\Temp\backup-v67-vor-rollout` belassen.
- **Grenzen:** Die Produktionsprüfung erfolgte per HTTPS/API/Admin und SSH auf dem Server, nicht mit physischem iPhone am Gerät; die 15-Minuten-Living-Abnahme und die Sichtprüfung fanden auf dem lokalen Mac-Testserver statt. Kein physischer Windows-UI-/Maus-/Tastaturtest.

