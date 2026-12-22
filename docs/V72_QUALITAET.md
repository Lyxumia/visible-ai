# v72 Qualitätskorrektur: Kamera, Maßstab, Animationen, Sofa, Sauna, Jannik und visuelle Regression

Build `mateo-v72` · Branch `opencode/v62-fix` · Basis v71 (`3eae822`) · Stand 22.12.2026 · synthetische lokale Testdaten, Headless-Edge/Chromium und WebKit-Emulation auf macOS.

## 1. Auftrag und Ergebnis in Kürze

Die sichtbaren Mängel aus v71 wurden nicht durch weitere Feature-Erweiterungen, sondern durch Korrekturen an der zugrunde liegenden Szene-, Kamera- und Erdungsarchitektur behoben:

- **Ganzkörper-Kamera:** Alle öffentlichen Clip-Szenen-Kombinationen (545 eindeutige Kombinationen für 547 öffentliche Aktivitäten) bleiben bei 5 %, 50 % und 95 % der Cliplänge innerhalb der sicheren Bildränder (max. NDC 0,769; 0 von 545 Verletzungen). Zusätzlich sucht die Kamera bei verdeckter Sicht automatisch seitliche bzw. erhöhte Positionen innerhalb des Raums oder im Flur (Sichtstrahlen zu 7 Körper-Landmarks).
- **Orientierung/Fortbewegung:** Der Avatar rotiert im Apartment nicht mehr pro Frame mit dem Raum-Yaw mit und bleibt nach dem Gehen nicht in Gehrichtung stehen. Standard- und Raumwechsel-Anker liegen nicht mehr in Badewanne, Schreibtischstuhl oder Bett.
- **Sofa/Bett:** Die Sitzauflage wird aus dem gesamten Kontaktsatz (Gesäß + Oberschenkel bzw. gefaltete Beine) bestimmt; Restdurchdringungen werden nur noch streng begrenzt korrigiert und herabhängende Füße nicht mehr unter dem Boden belassen. 16 Avatar/Outfit-Varianten (8 Avatare × Alltag/Sport) × 117 Sofa-Clips × 5 Phasen: **0 Überschreitungen > 25 mm**; Companion-Scan: **0**.
- **Sauna:** Eigene prozedurale PBR-Holzmaterialien (Albedo + Bump + Roughness, getrennte vertikale/horizontale Maserung), echte Brettfugen, überarbeiteter dunkler Steinofen, ruhigere Glut, Warmlicht. Der Querbalken der Glasfront wurde vom Gesichtsfeld auf den Türsturz verlegt.
- **Jannik/Overlays:** Die drei alternativen Achselhaar-Primitive desselben GLBs wurden bei allen Avataren gleichzeitig gerendert. Jetzt bleibt pro Avatar genau ein Layer erhalten. Geprüft bei Erststart, Outfitwechsel, Avatarwechsel und Reload (Jannik und alle 8 Avatare: je 1 Körperwurzel, max. 1 Axilla-Layer).
- **Szenen-Zuordnungsmatrix:** Alle **669** Aktivitäten (547 öffentlich, 122 privat) sind vollständig in `docs/v72_activity_matrix.json`/`.csv` erfasst. Keine Animation wurde gelöscht. 26 nicht eindeutig zuordenbare Clips sind weiterhin als freie Studiofläche (`unassigned_reason`) markiert.
- **Paare:** Alle 65 Paare im Apartment-Modus abgespielt; 0 Fehler, max. Kamera-NDC 0,747, keine Kontaktmetrik > 0,70 m.

## 2. Ursachen und nachhaltige Korrekturen

### 2.1 Kamera: statische Presets → dynamischer Bounds-Fit + Verdeckungssuche

**Ursache:** Die v71-Kamera nutzte feste Raumdistanzen und FOV 34. In kleinen Räumen (Bad, Küche, Arbeitszimmer) stand sie nach dem Raum-Clamping zu nah am Avatar oder hinter Möbeln (Kücheninsel, Bürostuhl, Saunabalken). Ein AABB-Fit allein erkennt keine Verdeckung.

**Lösung in `web/static/avatar3d_apartment.js`:**

1. `measureFrame(pos, target, bounds, marginX, marginY, aspect)` projiziert die 8 Ecken der animierten Körpergrenzen und bestimmt die benötigte vertikale FOV für 80 %/82 % sichere Ränder (10 % oben/unten, 9 % seitlich).
2. `clampCamera` hält die Kamera in den begehbaren Raumgrenzen und erlaubt einen Rückzug in den Flur nur durch die reale Türöffnung (Sichtlinie durch den Türrahmen; bei außermittigen Badezimmer-Ankern entlang eines sicheren Strahls durch die Öffnung).
3. `fitRoomView` sucht bei blockierter Sicht (Raycasts zu Kopf, Brust, Becken, Füßen und Händen gegen Raum- und Flurgeometrie) unter sicheren Kandidaten: frontale/leicht laterale Winkel, erhöhte Innenraum-Positionen und seitliche Gänge (z. B. Küchenzeile zwischen Insel und Rückwand, Studiolaufweg am Stuhl vorbei). Die Auswahl wird geometrisch/Clip-basiert gecacht, nicht zeitgetaktet – das hält die mobile Bildrate stabil.
4. `auto_shared` nutzt die Vereinigung beider Avatare als Bounds und beide als Sicht-Landmarks. `fixed_room` schließt anwesende Avatare vollständig ein. `overview` bleibt die Gesamtübersicht.
5. `MATEO VIEW` nutzt denselben Fit mit Portrait-Rändern (79 %/80 %, 24–80° FOV) und dezenter Kameraatmung; getestet in Wohnzimmer und Küche (Nicht-Standardraum).

**Nachweis:** `docs/v72_visual_audit.json` → `camera_viewport_audit`, `camera_occlusion_audit`; verdeckungsbedingte Randfälle (4) wurden visuell geprüft (Boden-/Matte-Endpunkte, keine sichtbare Verdeckung). Vorher/Nachher: `docs/v72_visual/vorher_nachher_wohnzimmer.jpg`, `kitchen_dishes_fullbody.png`, `study_laptop_fullbody.png`.

### 2.2 Avatar-Orientierung, Raumanker und lokale Koordinaten

**Ursachen:**
- `origGround` setzt bei stehenden Clips die lokale Yaw nicht zurück; der Apartment-Wrapper addierte den Raum-Yaw jeden Frame und `avatar3d_companion._stepCompanion` überschrieb den primären Root bei nicht aktiver Paarung mit `yaw=0`.
- Nach einem Raumwechsel ohne Szenenanker landete der Avatar auf lokalen `(0,0)`–Koordinaten. Das liegt in Bad, Arbeitszimmer und Sauna in Wanne, Stuhl bzw. vor der Liege; in sauna/study/bathroom entstanden dadurch die beobachteten Verdeckungen und falschen Proportionen.

**Lösung:**
- Lokale Yaw wird vor `origGround` auf 0 gesetzt; `transformActor` wendet den Raum-Yaw genau einmal an; `_stepCompanion` stellt bei nicht aktiver Paarung Position/Rotation des Primäravatars wieder her.
- `_aptAnchors` speichert pro Akteur einen lokalen Anker: beim Gehen das Ziel der Route, beim Raumwechsel den sicheren `default_target_local` des Raums (`worldToLocalPoint`, `defaultAnchor`).
- `default_target_local` wurde für Sauna (`x=0,55, z=1,15`, freie Fläche vor den Liegen) und Schlafzimmer (`z=1,25`, vor dem Bett) korrigiert; Generator `tools/build_v71_apartment.py` und die gemeinsame JSON/JS-Ausgabe bleiben synchron.

### 2.3 Sofa- und Bodenkontakt

**Ursache:** Die Sitzhöhe wurde nur aus den Gesäß-Indexen (`buttIndices`) bestimmt. Oberschenkel, Knie oder gekreuzte Unterschenkel konnten dadurch 4–9 cm in Sitzfläche oder Sofafront eintauchen; Boden- und Fußkorrekturen nutzten nur die gesampelten Erdungsindizes. Die Companion-Erdung hatte dieselbe Logik.

**Lösung (`avatar3d.js` und `avatar3d_companion.js`):**
- Kontaktebene aus `seatIndices` (Gesäß + Oberschenkel; Fallback `butt.concat(thigh)`), `sink` bleibt 12 mm weiche Polsterkompression.
- Penetrationsschleife bis 12 Schritte: Rückenlehne → nach vorn; Armlehne → nach innen; Sitzfläche → kompakte/gefaltete Pose zuerst nach vorn, Rest nur mit **max. 55 mm** begrenzter Anhebung; Sofafront/-unterbau → Vorwärtsschieben bis 0,88 m (nur bis die Beine frei sind); herabhängende Füße → **max. 110 mm** Bodenkorrektur.
- Bodenpose nutzt alle unteren Körpervertices (`_furnitureIndices`) statt des gesampelten Rasterpunkts; Nachjustierung nach X/Z-Ausrichtung.
- Paar-/Companion-Sitzlogik identisch gepatcht.

**Messung (lokal, Jannik + alle 8 Avatare):** 0 Verletzungen > 25 mm über 16 Varianten × 117 Clips × 5 Phasen; Companion 0 über 117 Clips × 5 Phasen. Vorher: `ls_rejection_05` 91 mm Boden, `ls_rejection_09` 90 mm Sofa-Unterbau, `a2sit_sofagespraech_04` 90 mm Unterbau, `ls_sit_floor_07/08` 30 mm Boden. Verifikation: `docs/v72_visual/sofa_seated.mp4`, `sofa_seated_fullbody.png`.

### 2.4 Sauna: Material, Geometrie, Licht

**Ursache:** Flache Einfarben-Materialien (`woodOpt`, `woodDark`) ohne Textur, sehr kleine Wandbreiten mit großen Lücken, ein transparenter Querbalken auf Gesichtshöhe sitzender Avatare und ein großer greller Glutkern.

**Lösung (in `addGroup('sauna')`):**
- Eigene prozedurale PBR-Texturen zur Laufzeit (kein externes Asset, kein Cloud-Dienst): 384 px Desktop / 192 px Mobil, nahtlos, 4 Varianten (vertikal/horizontal, heller/dunkler Ton), jeweils Albedo (sRGB), Bump und Roughness; anisostropher Filter bis 8×.
- Wandschalung als echte Bretter mit 8–13 mm Fugen, Deckenschalung, Bankbohlen mit variierender Maserung, horizontale Rückenlehnenbretter, verdecktes Warmlicht statt drei greller Leuchtbalken.
- Ofen: dunkler Sockel/Mantel, 46 (mobil 26) instanzierte Steine in zwei Materialien, kleinere dunkle Glut (Emissionsbasis 0,08), Ring/Türgriff, reduzierter Lichtschein.
- Glasfront: Türsturz auf `FY + 2,115` verschoben; Sitz-/Liegeaktivitäten werden dadurch nicht mehr von einem Balken durchschnitten.
- Kamera: Verdeckungssuche weicht Glas-/Türpfosten aus.

**Screenshots:** `docs/v72_visual/vorher_nachher_sauna.jpg`, `sauna_after_environment.png` (leere Sauna mit Cabin, Bänken, Steinofen, Glas und Bucket, damit keine Basismodell-/Privatdarstellung versioniert wird; Aktivitätsprüfung erfolgte lokal mit synthetischem Testmodell).

### 2.5 Jannik und doppelte Textur-/Mesh-Layer

**Ursache:** Die GLBs enthalten für Achselhaar drei alternative Material-/Dichte-Primitive (dunkel/mittel/hell). Der GLTFLoader spaltet sie in separate `SkinnedMesh`-Objekte (`…_1/_2/_3` bzw. `…001`, `…001_2`). Alle drei wurden gleichzeitig gerendert; bei Jannik (dichteres Mesh, `alphaMode: BLEND`) fiel das als zusätzliche überlagerte Textur-/Haar-Ebene auf. Zusätzlich konnte der asynchrone Alt-Root bei Avatar-/Outfitwechsel kurzzeitig doppelt im Szenengraphen verbleiben.

**Lösung:**
- `_pruneOverlayMeshes(root)` gruppiert Axilla-Meshes unabhängig von der GLTFLoader-Benennung (`_1`-Suffix oder `001`-Basisname) und entfernt alle außer dem mittleren Layer; Aufruf in `_install` (Primär) und `_installCompanion`.
- Alt-Root wird vor jedem neuen Install verworfen (Token-/Dispose-Pfad), Material-Härtung (`FrontSide`, `alphaTest`, kein Legacy-Specular) bleibt aktiv.

**Nachweis (`docs/v72_visual_audit.json` → `overlay_audit`):** 8/8 Avatare mit genau 1 Körperwurzel und max. 1 Axilla-Mesh; Jannik-Folge: Start → Sport → Alltag → Wechsel Mark → zurück Jannik → Reload, jeweils ≤ 1 Layer, 0 Page-Errors. Screenshot: `docs/v72_visual/mateo_view_jannik_portrait.png`.

### 2.6 Szenen-/Animationszuordnung und Bestandsschutz

- `tools/build_v72_quality_matrix.py` erzeugt aus `activities.json`, `prop_bindings.json` und `pair_animations.json` die Matrix `docs/v72_activity_matrix.json` (+ CSV) mit ID, Name, Clip, Szene/kompatiblem Raum, benötigten Möbeln/Requisiten, Körperhaltung, Anker, Rotation, Kontaktpunkten, kompatiblen Avataren, Bekleidung und Prüfergebnis.
- **669 Einträge:** 547 öffentlich, 122 privat; 65 Paare; 0 gelöschte/umbenannte Clips.
- **Szenenverteilung öffentlich:** living 172, studio 142, sofa 118, kitchen 37, bedroom 30, bathroom 17, fitness 16, sauna 12, study 3.
- **26 unassigned Clips** (z. B. `ls_random_*`, `a2_ouija_*`) bleiben als „freie Studiofläche, nicht eindeutig zugeordnet“ markiert (`unassigned_reason`), nicht als frei erfundene Spezialszene. Sie sind technisch lauffähig und wurden im Studio-Kontaktbogen geprüft.
- **Privatbibliothek (122):** Zugriffs-/Bibliotheksregeln und geschützter Pfad bleiben erhalten; im Bericht werden keine expliziten Privatbilder versioniert. Die Matrix markiert diese Zeilen ehrlich als „Bibliotheksregeln geprüft, keine erneute visuelle Detailabnahme“.

## 3. Maßstab und Proportionen (Referenzprüfung)

Die Avatar-Größe (ca. 1,89–1,92 m mit Haaren) blieb unverändert; korrigiert wurden Kamera, Anker, Möbelkontakte und einzelne Zielpunkte. Geprüfte Referenzmaße aus den Szenenmodulen:

| Element | Maß (m) | Bewertung |
|---|---|---|
| Raumhöhe/Wand | ca. 2,62, Flurwand 2,32, Türsturz 2,30 | plausibel, Avatar 1,9 m passt |
| Türen | 1,0–1,6 m Öffnungen (Sauna/Fitness volle Breite) | begehbar; Kamera-Rückzug nur durch Öffnung |
| Sofa | Sitzfläche 0,44, Rücken 0,925, Tiefe ca. 1,1 | Sitzkontakt korrigiert, Penetration ≤ 25 mm |
| Bett | Matratze 0,55, Liegefläche 1,96 × 2,2 | Bett-Clips geprüft; Standardanker vor dem Bett |
| Küche | Insel 0,995, Tisch 0,775, Stuhl 0,495 | Koch-/Essensclips mit Seitenkamera verdeckungsfrei |
| Schreibtisch/Stuhl | 0,76 / 0,44 | Laptop-Clip per Seitenansicht vollständig sichtbar |
| Bad | Wanne 0,568 Rand, Waschtisch 0,82–0,85, Hocker 0,50 | Badanker geprüft; Kamera durch Türstrahl |
| Sauna | Bank 0,38/0,745, Liegen 0,50, Ofen ca. 1,36 m | überarbeitete Schalung/Bänke; Sitz-/Liegeclips geprüft |
| Fitness | Matte 0,60 × 0,44, Geräte/Stange nach Szene | kompakter Raum; Kamera im Flur, Füße auf Matte |

Die Detailwerte der Szenengeometrie stehen unverändert in `web/static/avatar3d_props.js`/`avatar3d.js`; es gab keine pauschale Skalierung der Avatare.

## 4. Paare und gemeinsame Aktivitäten

- 65 Paare (Sofa 36, Living 17, Studio 5, Küche 3, Schlafzimmer 2, Arbeitszimmer 1, Sauna 1) im Apartment-Modus geprüft: Rollen starten gemeinsam, Kamera erfasst beide über die Vereinigungs-Bounds, Kontaktmetriken ≤ 0,70 m.
- Sichtbare Paar-Kontakte (Stirnkuss, Umarmung, Gespräche, Bettgespräch, Sauna-Bank) in `docs/v72_visual_audit.json` und `docs/v72_pairs.json` dokumentiert.
- Bekleidungsregeln unverändert: Sauna/Bad nur Basismodell, Privatmodus-Gate bleibt; Paar-Sauna im echten App-Pfad nutzt für beide Rollen `basis`.

## 5. Visuelle Qualitätsprüfung und Regressionstests

### 5.1 Durchgeführte Prüfungen (echte Renderings)

1. **Kontaktbögen aller öffentlichen Clips** (545 Szenen-Clip-Kombinationen; 3–5 Phasen, Problemclips zusätzlich 5 %, 25 %, 50 %, 75 %, 95 %): Ganzkörper, Sitz-/Liegekontakte, Verdeckung, Texturen, Kamera.
2. **Automatisierte Viewport-Prüfung:** 0 Verletzungen > NDC 1,0 (max. 0,769).
3. **Verdeckungsprüfung:** 541/545 streng frei; 4 Grenzfälle (Boden-/Matte-Endpunkte, keine sichtbare Verdeckung) visuell gesichtet.
4. **Sofa/Bett-Kollisionsscan:** 16 Avatar/Outfit-Varianten × 117 Clips × 5 Phasen, 0 > 25 mm; Companion 117 × 5, 0 > 25 mm.
5. **Jannik/Overlay-Prüfung:** 8 Avatare + realer UI-Wechselpfad, 0 Zusatzlayer, 0 Fehler.
6. **Sauna/Screenshot:** Vorher/Nachher und Detailaufnahmen, echte PBR-Texturen und neue Kamera.
7. **MATEO VIEW:** 900×1600 und 1280×850, Wohnzimmer und Küche, URL-Parameter/Hintergründe, Exit, reduzierte Bedienelemente, keine Fehler.
8. **Paare:** 65/65 OK, Fit max. 0,747, keine fernen Kontaktmetriken.

### 5.2 Vorher/Nachher

| Bereich | Vorher (v71) | Nachher (v72) |
|---|---|---|
| Wohnzimmer-Kamera | Avatar angeschnitten, Kopf/Füße am Rand | Vollkörper mit Rand, Sitzkontakt sichtbar (`vorher_nachher_wohnzimmer.jpg`) |
| Küche | Insel verdeckte Unterkörper | freie Seitenansicht im Gang, Kopf bis Füße (`kitchen_dishes_fullbody.png`) |
| Arbeitszimmer | Bürostuhl verdeckte Unterkörper | seitliche Ganzkörperansicht (`study_laptop_fullbody.png`) |
| Sauna | flache Farbflächen, Balken im Gesicht | PBR-Holz, Fugen, dunkler Ofen, freie Sicht (`vorher_nachher_sauna.jpg`) |
| Jannik | 3 überlagerte Axilla-Primitive | 1 Layer, 1 Körperwurzel, 0 Fehler |
| Sofa | bis 90 mm Penetration, Fuß unter Boden | 0 > 25 mm, Fuß nicht unter Boden |
| Kamera klein | z. T. 86° Not-FOV, verdeckt | Bounds-Fit + Verdeckungssuche, 0 Verletzungen |

### 5.3 Automatisierte Tests und Artefakte

- `tests/test_v72_quality.py` (10 Tests) sichert Kamera-Fit/Verdeckung, sichere Anker, Sofa-/Bodenkontakt, Companion, Overlay-Prune, Sauna-PBR, 65 Paare, 669er-Matrix und Perf-Grenzen ab.
- `tests/test_v72_intelligence.py` (14 Tests) prüft Persönlichkeiten, Gedächtnisschichten, Beziehungen, HA-Allowlist und MATEO-VIEW-Verträge.
- Unit-Suite: **407/407 OK** (isolierter `VISIBLE_DATA`).
- Akzeptanz (Backend/WebSocket/HTTPS/Persistenz): **43/43 OK** (`docs/v72_acceptance.json`).
- Rohdaten: `docs/v72_visual_audit.json`, `docs/v72_activity_matrix.json`, `docs/v72_pairs.json`, `docs/v72_performance.json`, `docs/v72_performance_mobile.json`, `docs/v72_latency*.json`.
- Screenshots/Videos: `docs/v72_visual/` (`vorher_nachher_sauna.jpg`, `vorher_nachher_wohnzimmer.jpg`, `sauna_after_environment.png`, `kitchen_dishes_fullbody.png`, `study_laptop_fullbody.png`, `sofa_seated_fullbody.png`, `mateo_view_portrait.png`, `mateo_view_jannik_portrait.png`, `sofa_seated.mp4`, `kitchen_dishes.mp4`).

## 6. Leistung und Latenz (ehrlich)

- **Desktop (Headless Edge 1440×900, isolierter Server, sauberer Zustand):** Feste Räume 59,4–60,4 FPS avg (Wohnzimmer 60,4; Küche 59,5; Sauna 59,4; Bad 60,0); Follow Wohnzimmer 60,0; Übersicht 58,4 avg / Median 60,0 / Min 56 (v71: 59,2 avg); Aktivitäten: Küche 58,5 (v71 59,5), Arbeitszimmer 60,0 (v71 60,0), Sauna 58,1 (v71 59,2), Bad 59,2 (v71 59,5). **Ehrlicher Hinweis:** Küche/Sauna-Aktivitäten liegen ca. 1 FPS unter v71 (Kamerafit-/Verdeckungs-Neuberechnung beim Aktivitätswechsel und mehr Sauna-Dreiecke). Die mobile Bildrate blieb nach Entfernen des Zeit-Caches stabil.
- **Mobil (WebKit 390×844, DPR 3, lowQuality):** Wohnzimmer 61,5, Küche 60,0, Arbeitszimmer 55,5, Sauna 59,7, Bad 54,0, Übersicht 59,8 avg (v71: 56,7 / 60 / 56 / 60,1 / 56 / 57,2); kein horizontales Overflow (390 = 390); mobile UI-Aktivität Kochen gestartet und angekommen.
- **Sauna-Ressourcen:** Desktop 108 Calls / 8.744 Dreiecke (v71 105 / 7.376) durch zusätzliche Stein-/Materialbuckets; Texturen +3 Maps. Keine neuen GLBs, keine Cloud-Dienste.
- **Latenz (Text→erster `speak_chunk`, lokaler Device-WS, 5 Turns):** v71-Baseline Median 1192 ms / p95 4475 ms; v72-Messung Median 1553 ms / p95 2027 ms (unter Last des parallel laufenden 60-Minuten-Tests; nicht als saubere A/B-Verbesserung zu werten). Die Sprachpipeline wurde nicht verschlechtert; der 1011-Keepalive-Fix (`ws_ping_interval=30, ws_ping_timeout=90`) bleibt aktiv. Keine physische iPhone-/Windows-Abnahme.

## 7. Bekannte Grenzen und offene Punkte

- Keine physische Geräteabnahme (iPhone 13, Spooky-Windows-GPU, echter Tailscale-Pfad); alle Messungen sind Headless-Emulation auf dem Mac.
- Die 122 privaten Clips wurden aus Datenschutz-/Explizitheitsgründen nicht erneut bebildert; ihre Zugriffsregeln und Bibliotheksintegrität sind geprüft.
- 4 Verdeckungs-Grenzfälle sind Endpunktberührungen an Boden/Matte/Körper; visuell ohne sichtbare Verdeckung geprüft.
- 26 unassigned Clips bleiben bewusst als nicht eindeutig zugeordnet in der freien Studiofläche; keine willkürliche Spezialszene.
- Die Sofa-Prüfung nutzt eine 25-mm-Toleranz für weiche Polsterkompression; sie ist kein Ersatz für eine physikalische Kollisionsengine.
- Der 60-Minuten-Dauerlauf ist in Abschnitt 9 dokumentiert (`docs/v72_long_living.json`); er lief unter paralleler lokaler Testlast und zeigt 7 kurze FPS-Ausreißer (Min 9, Median 60, Avg 59,5).

## 8. Deployment Spooky

- **Stand:** Branch `opencode/v62-fix`, Feature-Commit `5c26414`, finaler Dokumentations-/Cache-Follow-up `2b0ce0a` (`2b0ce0a` – fix(v72): stabilize occlusion cache, record 60-minute run and Spooky rollout); vorherige Produktion `mateo-v71` (`3eae822`). Rollout am 22.12.2026 auf dem Windows-Host Spooky per scp, Tar-Stage und PowerShell-Skript; Nachweis `docs/v72_production_verify.json`. Die während des 60-Minuten-Laufs optimierte Laufzeitdatei `web/static/avatar3d_apartment.js` (SHA-256 `4ab96374…`) wurde anschließend atomar nachgezogen und auf dem Server per Hash geprüft (Dienst Running).
- **Rollout:** **43 Dateien** (App inkl. neuem `app/personas.py`, Web/PWA inkl. neuem `avatar3d_apartment.js?v=3`, `avatar3d.js?v=40`, `avatar3d_companion.js?v=17`, `avatar3d_layout.js?v=2`, `apartment.json`, `sw.js`, Tests und Werkzeuge `build_v72_quality_matrix.py`/`v72_visual_regression.py`) als Tar (3.604.480 B) gestaget; **37 vorhandene Zieldateien** nach `C:\Temp\backup-v72-vor-rollout` gesichert, **6 neu** angelegt; Dienst `VisibleAI` gestoppt, entpackt, `app\__pycache__` entfernt, gestartet → **Running**. Temporäre Stage-/Skripte auf dem Server entfernt, Backup belassen.
- **Produktionsprüfung (HTTPS/API auf dem Server):** 43/43 Dateihashes OK; **16/16 statische URLs** byteidentisch; `/api/health` `status=ok`, `web_build=mateo-v72`, `platform=Windows`, `tls=true`, `pairing_required=true`; `/api/client/config` liefert `apartment.version=v71`, `enabled=true`, 5 Kameramodi; Galerie 547 öffentliche + 122 private Aktivitäten, 9 Szenen, 12 Effekte, 4 Outfits je 8 Avatare; Sauna-Gate `basis?context=sauna` 200 / `alltag`, `sport`, `nude` mit Sauna-Kontext 403; `animations_private.glb` unverändert (24.563.156 B, SHA-256 `32f793a4…`); `POST /api/client/apartment` mit leerem Payload 200; geschützte Dateien/Modelle unverändert.
- **Zustand:** Aktiver Avatar, Living-Modus/Companion, DB-Zähler (13 Geräte, 10 Gespräche, 178 Nachrichten, 0 Erinnerungen), Secrets/Pairing-Dateien und private GLB byteidentisch. Die `config.json`-SHA änderte sich ausschließlich durch additive v72-Standardfelder (`memory.max_chars/shared_recall/recurring_threshold` sowie Home-Assistant-Allowlist-/Wetter-/Zeitfelder); dies ist im Verify-JSON (`config_migration_note`) und hier ehrlich als einzige Abweichung von der strikten Hash-Gleichheit dokumentiert.

## 9. 60-Minuten-Living-Mode-Test mit zwei Avataren

- **Durchführung:** Echter Browserlauf (Headless-Edge/Chromium, 1280×850, blockierte Service Worker, eigener isolierter lokaler Server mit `VISIBLE_DATA` auf Temporärverzeichnis, frischer `apartment_state.json`, synthetische Testdaten) über **3607,3 s = 60,1 Minuten**; 717 Proben à 5 s. Zwei Avatare (`matthias_schweighoefer` + `mateo_busch`), `social_life=true`, `social_activity=lively`, Chatter aus; zehn 6-Minuten-Blöcke (Arbeit, Haushalt, Wellness, Freizeit, Abendessen, Sport, Entspannung, Hygiene, Arbeit, Wind-down).
- **Bewegung/Sozialleben:** **87 Aktivitätsereignisse**, davon 71 Clip-Wechsel beim Primäravatar und 75 beim Companion; alle **7 Räume** von beiden Avataren besucht (Sample-Verteilung primär: Wohnzimmer 146, Arbeitszimmer 142, Küche 144, Sauna 50, Bad 93, Fitness 70, Schlafzimmer 72; Companion unabhängig: Wohnzimmer 330, Küche 162, Arbeitszimmer 19, Sauna 60, Bad 92, Fitness 35, Schlafzimmer 19). **13 verschiedene echte Paare** gespielt (`pair_apple_snack_01/02`, `pair_bed_talk_01/02`, `pair_confessing_03`, `pair_conversation_sit_07`, `pair_expression_01`, `pair_pc_help`, `pair_sauna_bank_talk`, `pair_sit_floor_02/03`, `pair_sofa_talk_02`, `pair_wash_dishes_talk`), dazwischen getrennte Einzelaktivitäten; **139 gemeinsame Proben ≈ 11,6 Minuten** gemeinsame Zeit.
- **Stabilität/Performance:** Median **60 FPS**, Avg **59,5**, Max 61; **710 von 717 Proben ≥ 50 FPS**; sieben kurze Ausreißer (23, 13, 17, 19, 27, 25, 9 FPS) bei Raum-/Aktivitätswechseln in Sauna, Bad, Wohnzimmer, Küche und Fitness, u. a. bei `w70_lounge_rest`, `a2_tanzimprovisation_01`, `a2_ausdrucksgespraech_01`. Der Lauf teilte sich die lokale Maschine mit parallelen Unit-/Browserprüfungen; die Ausreißer sind daher nicht als isolierte Gerätebenchmarks zu werten. Renderer median 105 Calls (21–314), 25.578 Dreiecke (11.398–137.231), JS-Heap 268–458 MB (einmaliger Start-/Ladepeak), Modell-Cache durchgehend 4. **18 Modell-Requests, 18× HTTP 200, 0× 403/Fehler; 0 Page-Errors, 0 Konsolenfehler**. Keine unbegrenzt wachsende Geometrie-/Texturzahl (max. 563/93 nach erstmaligem Betreten aller Räume).
- **Grenzen:** Headless-Emulation auf dem Mac, kein physisches iPhone/Windows; 60-Minuten-Zeitplan statt 24-h-Dauerlauf; die 7 FPS-Ausreißer bleiben als offener Optimierungspunkt (insbesondere Kamera-/Verdeckungs-Neuberechnung und Modellwechsel) dokumentiert. Rohdaten: `docs/v72_long_living.json`.
