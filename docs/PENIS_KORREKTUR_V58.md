# Penis-Textur-Korrektur v58 – Haare am Penis (und Schatten bei Mateo/Colten) entfernt (Build `mateo-v58`)

## 1. Auftrag

- Bei **Mateo Busch, Matthias Schweighöfer, Johnny Schwarz, Ian Francis, Jannik Schümann und Colten DeRozen** sollten im **Basismodell** die Haare am Penis entfernt werden.
- Bei **Mateo** und **Colten** zusätzlich der dunkle Schatten links am Penis.
- Mark Phillips und Anton Drieger waren nicht Teil des Auftrags und blieben unverändert.

## 2. Befund

- Die Basismodelle (`*_basis.glb`) verwenden – wie im Exportskript `export_avatar3d_glb.py` festgelegt – das Nude-Diffusatlas des jeweiligen Avatars für alle nicht-penilen Materialslots; Matthias nutzt zusätzlich das separate Penis-Material (`MatthiasSchweighofer_penis`, Textur `matthias_penis_diffuse`).
- Auf den Nude-Atlanten (2048×4096) waren bei Mateo, Johnny, Jannik und Colten dunkle Haar-Striche direkt auf der penilen UV-Insel (ca. x 1028–1518, y 3209–3705) gemalt; bei Matthias und Ian war die Penis-Insel selbst sauber, aber der Körperatlas enthielt einen dichten Haarring um die Peniswurzel.
- Bei Mateo und Colten lag zusätzlich ein breiter dunkler Schatten links neben dem Penis auf dem Körperatlas (Bereich ca. x 212–292, y 3020–3245).
- Johnny verwendet im Master zwei UV-Layouts für den Genitalbereich (x≈775 und x≈292); beide Bereiche mussten bereinigt werden.

## 3. Umsetzung

- **Reproduzierbares Skript `Avatare/Skripte/avatar_basis_penis_clean.py`** mit drei Stufen:
  1. `--extract`: extrahiert die gepackten Nude-Diffusbilder aus den kanonischen Build-Mastern `Avatare/Master/<avatar>.blend` (nicht aus den alten Sims-Fallback-Mastern).
  2. `--texture`: bereinigt die Atlanten mit Pillow/OpenCV/NumPy:
     - **Penile UV-Insel:** Haar-Striche werden per Black-Hat-/Dunkelmaske erkannt und mit `cv2.inpaint` (NS) plus feiner Hautkörnung ersetzt (nicht bei Matthias, dessen Penis-Insel separat liegt).
     - **Körperatlas um die Peniswurzel:** Die Haar-/Schattenbereiche werden durch eine aus sauberen Hautpixeln robust gefittete Polynom-Hautfläche (Grad 3) mit Hautstruktur aus einem sauberen Donor-Fenster desselben Atlasses ersetzt; weiche Feathered-Maske (σ 5 px).
     - **Schatten links am Penis (nur Mateo/Colten):** zusätzlicher rechteckiger, weich geblendeter Bereich links der Peniswurzel wird mit derselben Hautfläche ersetzt.
  3. `--apply`: ersetzt das gepackte Bild im Master, speichert den Master und exportiert `basis` und `nude` GLB über die bestehende `export_avatar3d_glb.export_one`-Pipeline. Andere Outfits (Alltag/Sport) und andere Avatare bleiben unberührt.
- **Ergebnis:** 12 GLBs neu exportiert (`assets/avatar3d/<avatar>_basis.glb` und `_nude.glb` für die sechs Avatare). Die eingebetteten Diffus-Atlanten sind pixelgenau identisch mit den bereinigten PNGs; außerhalb der bereinigten Bereiche sind sie pixelgleich mit den vorherigen Atlanten. Mesh-/Materialstruktur (3 Meshes, 7–8 Materialien, Bilder) blieb unverändert.

## 4. Tests und Prüfungen

- **Python:** Kompletter Lauf **270/270 OK**, inklusive neuem `tests/test_v58_penis_clean.py` (Skriptvertrag, Pixel-Hashes der bereinigten Atlanten in Basis- und Nude-GLBs, unveränderte Mesh-/Materialstruktur, Build-Versionen) sowie aller v54–v57-Tests.
- **Node:** Syntaxprüfung und alle JS-Tests OK.
- **Textur-/Render-Sichtprüfung:** EEVEE-Renderings der Nude-/Basis-Atlaszuordnung (Front + 3/4 links) für alle sechs Avatare: keine Haare mehr auf Penisschaft/-wurzel, bei Mateo und Colten kein dunkler Schatten links; umliegende Scham-/Beinhaare und Haut außerhalb der bereinigten Zone unverändert.
- **Browser (Edge/Chromium + SwiftShader, lokaler Testserver):** Alle sechs Avatare laden im Privatmodus jeweils `basis` und `nude` fehlerfrei (0 Page-Errors, `loadedOutfit` korrekt, keine Szenenfehler).
- **Grenzen:** Die bereinigte Stelle ist eine glatte, rasierte Hautfläche um die Peniswurzel; die umgebenden Schamhaare oberhalb/außerhalb bleiben stehen. Basis und Nude teilen sich denselben bereinigten Atlas, daher ist die Korrektur in beiden Looks sichtbar. Die Bearbeitung erfolgte an den lokalen Build-Mastern (`Avatare/Master`, gitignoriert); die alten Sims-Fallback-Master wurden nicht verändert. Keine physische Geräteabnahme.

## 5. Deployment

Build `mateo-v58` wurde auf Spooky ausgerollt (35 Dateien inkl. 12 neuer Basis-/Nude-GLBs, `VERIFY total=35 ok=35 bad=0`, Dienst Running, `/api/health` `web_build=mateo-v58`). Die 24 öffentlichen/Basis-Modelle sind byteidentisch mit den lokalen Dateien (inkl. der sechs bereinigten Basis-GLBs), Mark-Nude bleibt 403; die produktive UI lud Build `mateo-v58` mit Companion `jannik_schumann` und 0 Page-Errors. Temporäres Prüfgerät und Pairing wurden entfernt, Pairing-Dateien wiederhergestellt; Produktionszustand (12 Geräte, aktiver Avatar Mark, 10 Gespräche/167 Nachrichten, Living Mode mit Companion Jannik) blieb erhalten.

> **Hinweis v60 (Build `mateo-v60`):** Die v58-Atlasbereinigung mit großen runden Hautflächen um die Peniswurzel wurde in v60 durch `Avatare/Skripte/avatar_basis_texture_v60.py` ersetzt. v60 stellt die ursprüngliche Schambehaarung wieder her, entfernt die verbliebenen 3D-Haarkarten an Penis/Hoden, beseitigt den Leisten-Schatten bei Mateo/Colten und ergänzt bei Jannik Handrücken-/Fußrückenbehaarung; die in diesem Dokument genannten Pixel-Hashes/Tests `tests/test_v58_penis_clean.py` sind historisch und durch `tests/test_v60_textures.py` ersetzt. Siehe `docs/TEXTUREN_V60.md`.
