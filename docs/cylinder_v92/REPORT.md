# Cylinder Edition v92 – Optische Nachbearbeitung der drei neuen Avatare (Build `mateo-v92`, 02.01.2027)

Branch: `opencode/cylinder-edition` · Basis: v91 (`dde131b`) · Host: Spooky Windows 11, `C:\Program Files\VisibleAI`.

**Ehrliche Grenze:** Alle Nachweise sind echte Blender-/Cycles-Renderings, echte WebGL-Client-Prüfungen (Headless Edge 800×1280) und reale Prüfungen gegen den Spooky-Dienst über Tailscale. Ein physisches Zylinderdisplay oder iPhone 13 wurde nicht physisch geprüft. Die endgültige visuelle Abnahme anhand der Bilder bleibt beim Eigentümer.

## 1. Umfang

Ausschließlich die drei neuen Avatare **Sun Jian Qi, Lorenz Walter, Mateo Mateo** wurden optisch nachbearbeitet. Die ursprünglichen Sims-4-Quelldateien in `Dokumente/Electronic Arts/Die Sims 4/Avatare/...` wurden nicht verändert. Die sieben bisherigen 3D-Avatare, Animationen, Sprachfunktionen und die Zylindersteuerung blieben unverändert (alle 28 bisherigen GLBs auf Spooky vor/nach dem Rollout byteidentisch per SHA-256 geprüft; Mateo Busch bleibt vollständig entfernt).

## 2. Natürliche 3D-Achselbehaarung

- **Technische Grundlage:** bestehendes `Avatare/Skripte/avatar_axilla_hair3d.py` (skinned 3D-Locken aus 6 Ringen × 4 Seiten, 24 Vertices / 40 Dreiecke je Locke, 3 matte Brauntöne je Avatar, Haut-Skinning mit Top-4-Gewichten) um drei individuelle Profile erweitert; bestehende Avatar-Profile unverändert.
- **Individuelle Profile:**
  - **Sun Jian Qi:** dunkles Haar `(38,29,23)`, 620 Ziele je Seite, Länge 1,04×, Locken 1,05×, Radius 1,02×; tatsächlich **910 Locken** (Basis) / **902** (Sport) / **908** (Nude), 6 beteiligte Knochen.
  - **Lorenz Walter:** `(55,40,29)`, 590 Ziele, Länge 0,99×, Locken 1,07×; **1.180 Locken** in Basis/Sport/Nude.
  - **Mateo Mateo:** `(46,33,24)`, 610 Ziele, Länge 1,02×, Locken 1,09×; **1.220 Locken** in Basis/Sport/Nude.
- **Beidseitig/anatomisch:** beide Achseln gleichmäßig (je 12.168–14.640 Vertexe pro Seite aller drei); Wurzeln in der aus dem jeweiligen Mesh erkannten Achselhöhle; Längen 4–17 mm (skaliert), unregelmäßige Wuchsrichtungen/Locken, Einzelhaare an Hautdreiecken verankert und mit den Hautgewichten an das 185-Joint-Skelett gebunden. Keine künstlichen dunklen Flächen oder flächendeckenden Haartexturen; Achselhaare sind ausschließlich echte Geometrie mit eigenen matten Materialien (`… – Achselhaar 3D dunkel/mittel/hell`, ohne Textur).
- **Kleidung/Haut:** Die Hautmasken werden je Outfit aus UV-Komponenten + Pixel-Hauttest erzeugt; dadurch wachsen keine Haare durch Stoff. **Alltag** bedeckt bei allen drei die Achseln vollständig (Hemd) → bewusst **0 Locken** in Alltag, keine Durchdringung. **Sport/Basis/Nude** tragen die 3D-Haare sichtbar; bei Mateo Mateo Sport liegen sie nur in den offenen Armausschnitten des Tanktops, nicht auf dem Stoff.
- **Bewegung:** In angehobenen Armposen (Stretch/Arme hinter dem Kopf) entfalten sich die Haare sichtbar in beiden Achselhöhlen; bei gesenkten Armen liegen sie natürlich in der Falte (kein Schweben; Wurzelverankerung wie in der bestehenden Pipeline).

## 3. Hauttöne (nur Hautmaterialien, alle vier Outfits)

- **Neues reproduzierbares Werkzeug:** `Avatare/Skripte/avatar_new_skin_v92.py` (Masken + Tonwertanpassung) und `Avatare/Skripte/avatar_new_finish_v92.py` (Einbetten in die drei Master). Nur für die drei neuen Avatare freigegeben; bestehende Avatare werden abgelehnt.
- **Präzise Hautmasken:** UV-Komponenten-Klassifikation (damit braune Hosen, beiges Hemd, blaues Tanktop etc. nicht als Haut erkannt werden) plus Pixel-Schutz innerhalb der Hautkomponenten (Augen, Brauen, Lippen, Gesichts-/Körperbehaarung, dunkle Details bleiben unangetastet). Geprüft: **0 veränderte Pixel außerhalb der Hautmaske** in allen 12 Outfits.
- **Moderate, individuelle Abstimmung** (Gamma leicht > 1, RGB-Multiplikatoren < 1; keine Beleuchtungsänderung):
  - **Sun Jian Qi:** Gamma 1,040 · R 0,940 · G 0,900 · B 0,860 → mittlere Haut-Luminanz **164,9 → 148,3** (Alltag), **163,6 → 147,0** (Sport), **159,1 → 142,8** (Basis), **159,3 → 143,0** (Nude); Mittelwert z. B. Sport `(219,145,116) → (205,127,96)`.
  - **Lorenz Walter:** Gamma 1,035 · R 0,940 · G 0,902 · B 0,865 → Luminanz **158,3 → 142,2** (Alltag), **166,1 → 149,5** (Sport), **165,6 → 149,0** (Basis/Nude); Sport `(203,155,129) → (189,137,109)`.
  - **Mateo Mateo:** Gamma 1,025 · R 0,940 · G 0,905 · B 0,870 → Luminanz **123,2 → 111,1** (Alltag), **139,0 → 125,6** (Sport), **133,7 → 120,7** (Basis/Nude); Sport `(180,128,91) → (167,114,77)`.
- **Ergebnis:** sichtbar etwas dunkler und wärmer, natürliche Untertöne erhalten (kein Orange/Over-Tan); Gesicht, Hals, Hände, Füße und Körper verwenden dieselbe konsistente Transformation je Avatar; vorhandene Körperbehaarung und Gesichtsdetails bleiben erhalten; Kleidung, Augen, Lippen und Hintergrund blieben unverändert. Alle vier Outfits wurden konsistent bearbeitet.

## 4. Visuelle Abnahme (echte Renderings)

- **Vorher/Nachher je Avatar:** `docs/cylinder_v92/{before,after}/<avatar>_{full,face,upper,armpits_raised,relaxed_stand,arms_behind_head,stretch}.jpg` und Kontaktbögen `docs/cylinder_v92/<avatar>_before_after.jpg`.
  - Ganzkörper (entspannte Standposition): Sport-Outfit, identische Kamera/Beleuchtung.
  - Gesicht: Porträt.
  - Oberkörper: Brust/Torso.
  - **Beide Achselbereiche bei angehobenen Armen:** Basis-Outfit, Arme über Kopf/vorne angehoben, Brust/Torso im Bild; Vorher ohne Achselhaare, Nachher mit deutlich sichtbaren dunklen 3D-Haarbüscheln beidseitig.
  - Entspannte Standposition (`relaxed`), Arme hinter dem Kopf, Streckbewegung (`stretch`): alle drei Avatare vergleichbar vorher/nachher.
- **Normale Zylinder-Ganzkörperansicht (echter WebGL-Client, 800×1280):** `docs/cylinder_v92/webgl/<avatar>_sport_stretch_fullbody.png` (Sport, Streckbewegung mit erhobenen Armen) zeigen die Achselhaare bei allen drei Avataren deutlich in der normalen Ganzkörperansicht; `docs/cylinder_v92/webgl_stretch_fullbody_contact.jpg` fasst sie zusammen. Zusätzlich alle 12 Outfit-Ganzkörperansichten der Neuen in `docs/cylinder_v92/webgl/` (`webgl_outfits_contact.jpg`): Hautton konsistent, Kleidung unverändert, Bodenkontakt/kein Drift, 60 FPS, 0 Page-Errors. Produktionsaufnahmen liegen unter `docs/cylinder_v92/production_webgl/`.

## 5. Tests

- **Komplettlauf isoliert (`VISIBLE_DATA` temporär):** **549 Tests, 546 bestanden**, 3 vorbestehende datumsabhängige `test_v80_quality`-Fehlschläge (unverändert). Neuer Test `tests/test_v92_optical.py` (5 Tests) prüft Hautton-Konfiguration (nur drei Neue, moderat), Masken-Klassifikation gegen typische Kleidungsfarben, 3D-Haare (Locken-/Vertex-/Dreieckszahlen, beidseitige Verteilung, Gewichte, Knochenindex, matte texturfreie Materialien, Höhen-/Breitenlage, kein Haar in Alltag), unveränderte Körpergeometrie und keine v86-Overlays; `tests/test_v91_avatars.py` auf v92-Hashes/2-Mesh-Struktur aktualisiert.
- `Avatare/Skripte/test_avatar_state.py`: 8/8 OK; JS-Syntaxprüfung + `test_jannik_director.js` OK; `py_compile` OK.
- **Lokale WebGL-Regression:** `tools/verify_cylinder_visual.py` 10/10 Avatare OK (60 FPS, geerdet, 0 Drift, 0 Page-Errors); `tools/verify_cylinder_v91_avatars.py` 22/22 OK (Sprache/Lippensync, Auto-Live, manuelle Aktivitäten, Scheibeninteraktionen, Privatmodus, Stimmen); `tools/verify_cylinder_v92_optical.py` 6/6 OK.

## 6. Deployment Spooky (`mateo-v92`)

- **Backup:** `C:\Temp\backup-v91-before-v92` (721 Dateien, 362.255.010 Bytes: app, web, data-Kerndateien, Avatare/Skripte, drei v91-Master, zwölf v91-Neue-GLBs). Rollback möglich.
- **Paket:** 27 Laufzeitdateien (1 App, 8 Web, 3 Skripte, 3 Master, 12 GLBs), **27/27 SHA-256-verifiziert**, Dienst `VisibleAI` Running.
- **Datenbewahrung:** `config.json` `CB93CBA6…`, `secrets.json` `B5530B37…`, `cylinder.json` `D256652A…`, `cylinder_mode.json` `133DB696…` nach dem Testen byteidentisch aus dem Backup wiederhergestellt.
- **Bestehende Avatare:** alle 28 GLBs der sieben bisherigen 3D-Avatare vor/nach dem Rollout SHA-256-identisch.
- **Produktionsprüfung:** `tools/verify_cylinder_v92_optical.py` gegen `https://macbook-air-von-marco.tail3f381d.ts.net:8443` → **6/6 Checks OK** (`docs/cylinder_v92/optical_verify_production.json`): gelieferte GLBs enthalten die v92-Atlanten und 3D-Haare, alle 12 Outfits rendern in der normalen Zylinder-Ganzkörperansicht, Stretch-Spitzen bei allen drei erfasst, geerdet/kein Drift, 0 Page-Errors.
- **Tailscale/HTTPS/WSS:** `docs/cylinder_v92/tailscale_access.json` **6/6 OK** (vertrauenswürdiges HTTPS, Build `mateo-v92`, 10 Avatare, WSS ready, Ports 8444–8446 erhalten).
- **Health:** `/api/health` `status=ok`, `web_build=mateo-v92`; `/cylinder` und `/cylinder/control` HTTP 200.

## 7. Grenzen

- **Keine physische Abnahme** an Zylinderdisplay/iPhone 13.
- **Alltag ohne Achselhaare:** Die Quell-Alltagskleidung (Hemd) bedeckt die Achselhöhlen vollständig; dort wurden bewusst 0 Haare eingesetzt, damit keine Haare durch Stoff stechen. In Sport/Basis/Nude sind die Haare sichtbar; in der normalen Zylinder-Ganzkörperansicht z. B. mit Sport + erhobenen Armen (Stretch) klar erkennbar.
- **Stilisierte 3D-Locken:** Wie bei den bestehenden Avataren sind es gekrümmte, konische 3D-Locken mit Hautskinning (keine Physik-/Partikelsimulation); Länge/Dichte wurden individuell abgestimmt.
- **Moderate Hauttonänderung:** Bewusst keine starke Bräunung; die mittlere Hautluminanz sinkt um ca. 8–11 %, mit leicht wärmerem Blauanteil. Fehlerschwelle und Masken sind deterministisch reproduzierbar.
- **Drei vorbestehende Testfehler:** `test_v80_quality` (3 datumsabhängige Multi-Resident-/World-State-Fixtures) bleiben unverändert.
