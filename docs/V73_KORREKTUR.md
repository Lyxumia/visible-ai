# v73 Technische Korrektur: Proportionen, Kamera, Möbelkollisionen, Anker und Bedienoberfläche

Branch `opencode/v62-fix` · Basis v72 (`0559283`) · Build `mateo-v73` · kurze gezielte lokale Tests (keine Langzeittests, keine neuen Funktionen).

## 1. Korrekturen

- **Avatarproportionen / Canvas:** `web/static/avatar3d.js` gleicht die WebGL-Zeichenfläche erstmals an die tatsächliche CSS-Größe und das Seitenverhältnis an (`_syncCanvasSize`). Vorher blieb der Puffer bei 384×576, während die Kamera mit dem Viewport-Seitenverhältnis rechnete; dadurch wurden Avatare horizontal gestaucht/verzerrt. Resize, Orientation und `visualViewport` aktualisieren Puffer, Pixelverhältnis und `camera.aspect`; Desktop- und Mobilprüfung: `canvas.width/height == clientWidth/clientHeight == camera.aspect` (z. B. 1216×782 bzw. 390×740, Abweichung < 0,001).
- **Kameraführung:** `web/static/avatar3d_apartment.js` nutzt feste, geprüfte Raum-/Aktivitäts-Presets (`roomViewSpec`) statt der fehleranfälligen generischen Sucher: Küchengang (`kitchen:aisle`), Kücheninsel, Esstisch, Frühstücksecke, Tee; Sauna-Bank unten/oben, Liegen, Aufguss, Ruhebereich; Badewanne, Dusche, Waschtisch, Hocker, Waschen; Arbeitszimmer Schreibtisch/PC-Hilfe; Wohnzimmer/Sofa/Schlafzimmer; Fitness. Die Brennweite wird nur bei Bedarf an die reale animierte Körperhülle angepasst (`measureActorsFov`, max. 78°), Kameras werden in Räumen begrenzt und dürfen nur durch echte Türöffnungen in den Flur zurückweichen. Paare erhalten eigene gemeinsame Ansichten. MATEO VIEW nutzt einen ruhigen Ganzkörper-Fit auf schwarzem Hintergrund.
- **Möbelkollisionen / Navigation:** `app/apartment.py` und `web/static/avatar3d_apartment.js` teilen ein 0,06-m-Raster mit 0,18 m Körperabstand, echten Türverbindungen und Hindernisprüfung. Behoben wurde ein Rundungsfehler an der Wohnzimmertür, bei dem die validierte Route nach dem Runden um 3 Dezimalstellen minimal an die aufgeweitete Wand grenzte (Route Fitness → Wohnzimmer). Türmitten haben jetzt 0,02 m Zusatzabstand; gerundete Punkte werden vor der Endprüfung quantisiert. Küchenanchors und Hindernisse wurden an die tatsächliche Geometrie angepasst (Insel, Hocker, Tisch, Stühle, Frühstücksecke, Pflanze), inklusive sicherer Annäherungspunkte (`approach`) für Sitz-/Liege-/Wannenaktivitäten. Sauna-Glasfront: schmales Glasfenster links, breite barrierefreie Türöffnung rechts daneben; Kollisionsboxen entsprechend getrennt.
- **Räumliche Positionsanker:** Standardanker für Wohnzimmer, Küche, Arbeitszimmer, Sauna und Bad liegen auf freier begehbarer Fläche statt in Möbeln/der Wanne. Küchen-/Arbeitszimmer-/Sauna-Anker, Badanker (Wanne, Dusche, Waschtisch, Hocker) und Sauna-Liegen wurden neu gesetzt; alle 42 gerichteten Raumrouten sowie 69 Aktivitätsanker/Annäherungspunkte sind kontinuierlich kollisionsfrei (Python- und JS-Prüfung).
- **Wellness-Szenen:** Sauna-Bank-/Liegen-/Aufguss-/Ruheanker korrigiert, Liegen-Ausrichtung und Kamera beruhigt, Barrierefreiheit der Kabinentür hergestellt, Bad-Dusche/Waschtisch/Hocker neu positioniert. `app/living.py` mischt bei Varianten keine Aktivitäten aus anderem Szenen-Slot oder mit abweichender Outfit-Regel mehr (keine Bett-Clips in der Sauna o. ä.).
- **Bedienoberfläche:** Die Hauptansicht zeigt direkt eine flache Steuerleiste (`#quickBar`) mit Avatar, Companion, Bekleidung, Aktivität, Raum, Kamera und Living-Schalter; die Aktivitätsauswahl ist ein einstufiges Such-/Filter-Dialogfeld (`#quickActivityModal`) ohne verschachtelte Menüs. Alte technische Chips und das Mehrfach-Menü sind ausgeblendet, die Detailkonfiguration bleibt über das Einstellungs-Sheet erreichbar. Mobil 390×844: 4-spaltiges Raster, kein horizontaler Overflow, alle Schaltflächen im Viewport; Aktivitätslabel mit Ellipsis.
- **Build/Cache:** `mateo-v73`, Service-Worker-Version und Asset-Abfrageversionen angehoben, damit bestehende PWAs die korrigierten Skripte laden.

## 2. Kurze Prüfungen (isoliert, lokale synthetische Daten)

- **Python:** bestehende Suite **407/407 OK** (isolierter `VISIBLE_DATA`, u. a. v69–v72-Verträge, Navigation, Wellness); neue gezielte `tests/test_v73_korrektur.py` **4/4 OK** (Raumrouten, Küchen-/Wellness-/Bad-Annäherungen, Canvas/Kamera/UI-Verträge, korrigierte Geometrie).
- **Node:** `node --check` für geänderte Skripte; bestehende JS-Tests (`test_furniture_penetration.js`, `test_arm_flex.js`, `test_avatar_cache.js`, `test_jannik_director.js`, `test_mouth_patch.js`, `test_v68_cache.js`, `test_eye_animation.js`) OK. Webkopien `app.js`, `index.html`, `styles.css` byteidentisch.
- **Browser (Headless Edge/Chromium, lokaler isolierter Server, synthetische Daten):**
  - Desktop 1280×850: `mateo-v73`, Canvas-Puffer 1216×782, Kamera-Seitenverhältnis 1,555 identisch; `#quickBar` sichtbar, altes Menü ausgeblendet, kein Overflow.
  - Kurzer funktionaler Lauf über die neue Leiste: Wohnzimmer → Küche (13,3 s, 107 Bewegungsproben, 0 nicht begehbare Punkte) → „Kochen am Herd · ruhig“ (`k70_cook_idle`, Kamera `kitchen:aisle`) → Sauna (12,0 s, 96 Proben, 0 nicht begehbare Punkte, Outfit `basis`) → „Saunabank · ruhig sitzen“ (`seated`, Kamera `sauna:bench_lower`). 0 Page-Errors, 0 fehlgeschlagene Requests.
  - Gezielte Renderings gesichtet: Küche (Spülen, Kochen, Rühren, Insel, Esstisch, Frühstücksecke, Tee), Sauna (untere/obere Bank, Liegen, Aufguss, Ruhebereich), Bad (Wanne, Dusche, Waschtisch, Hocker), Arbeitszimmer (Laptop, PC-Hilfe), Schlafzimmer (Bettkante), Wohnzimmer; Proportionen unverzerrt, Körper jeweils vollständig sichtbar, keine sichtbaren Möbeldurchdringungen in den geprüften Ansichten.
  - Mobil 390×844: Canvas 390×740, Seitenverhältnis 0,527 identisch, kein horizontaler Overflow, alle 7 Schnellsteuerungen im Viewport, Live-Rendering geprüft.
- **Keine Langzeittests** (kein 30-/60-Minuten-Living-Lauf, keine Akzeptanz-/Latenz-Vollmessung in diesem Korrekturlauf).

## 3. Grenzen

- Keine physische iPhone-13-/Windows-GPU-/Tailscale-Abnahme; alle Browserprüfungen sind Headless-Emulation auf dem Mac.
- Kurze Sichtprüfung ausgewählter Schlüsselposen, kein erneuter Kontaktbogen aller 669 Aktivitäten.
- Die private Bibliothek und die 65 Paare wurden nicht neu bebildert; ihre Kataloge/Regeln blieben unverändert.
- Kamerafahrten zwischen Presets sind weich und können bei sofortigem Screenshot während der Übergangszeit mitten im Raum liegen; nach ~1,5 s ist die geprüfte Zielansicht erreicht.

## 4. Deployment Spooky

Wird nach dem Rollout mit Dateiliste, Hashes, Backup, Dienststatus und Produktionsprüfung ergänzt (`docs/v73_production_verify.json`).
