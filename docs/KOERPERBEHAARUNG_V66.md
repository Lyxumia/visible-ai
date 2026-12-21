# Körperbehaarung – Qualitätskorrektur v66 (Build `mateo-v66`)

Stand: 21.12.2026 · Branch `opencode/v62-fix` · Ausgangsstand `9320f41` (`mateo-v65`)

## 1. Ausgangslage und tatsächliche Ursachen

Der Screenshot von Matthias im Sport-Look zeigte dichte dunkle Punkte/Striche auf Beinen und Armen, ein grobkörniges „Pfeffer“-Muster im Ganzkörperbild und sichtbares Flimmern in Bewegung. Die Analyse der gesamten Pipeline ergab vier konkrete Ursachen:

1. **Zu grobe, hart gezeichnete Texturstriche:** Die Beinhaare wurden mit 46.000–90.000 (Beine) bzw. 46.000 (Arme) Einzelstrichen/m² direkt in die 2048×4096-Diffusatlanten gezeichnet. Strichbreiten von 1–2 px entsprechen ca. 0,7–1,4 mm auf der Haut; dunkle Haarfarben mit Alpha bis 196/255 und ohne Supersampling erzeugten hohen Kontrast. Bei Ganzkörperdarstellung werden diese Striche um Faktor 2–4 verkleinert und zerfallen in unruhige dunkle Punkte.
2. **3D-Beinhaar als subpixel-dünne, aber millimeterdicke Röhren:** Zusätzlich lagen pro Look ca. 35.000–66.000 Vertexe aus 4-Ring-×-3-Seiten-Röhren (12 Vertexe/18 Dreiecke je Haar, Radius ca. 0,48–0,88 mm je nach Profil, also 1–2 mm Durchmesser, opak dunkelbraun) auf den Beinen. Bei normaler Entfernung sind diese Röhren deutlich schmaler als ein Pixel, werden aber ohne Mipmap-/LOD-Ersatz gerastert: daraus entstanden die dunklen Einzelpunkte und das zeitliche Flimmern bei Animation und Kamerabewegung. Gleichzeitig banden sie viele Vertexe, Draw-Calls und Materialien.
3. **Fehlende Filtersteuerung im Client:** Die Diffus-Atlanten nutzten zwar eine Mipmap-Kette, aber keine Anisotropie-Einstellung; bei schrägen Bein-/Armflächen und Kamerabewegung wurde die feine Struktur unnötig unscharf bzw. flackerte. Die 3D-Haarmaterialien waren zudem doppelseitig (`doubleSided`) und wurden zusätzlich zum Texturgroom gerendert.
4. **Redundante/inkonsistente Haarstufen:** Textur-Striche, 3D-Beinhaar-Materialien (drei Töne je Look) und 3D-Achselhaar-Materialien verwendeten getrennte Farb-/Dichtepfade; die Übergänge an Knien, Knöcheln, Füßen und Stoffkanten waren nicht aufeinander abgestimmt (u. a. sichtbare Zäsur am Knie bei Mark durch die alte z-binäre Beintonung).

## 2. Durchgeführte Korrekturen

### 2.1 Einheitlicher, feiner Textur-Groom

Neues reproduzierbares Skript: `Avatare/Skripte/avatar_hair_v66.py` (`--build`, `--apply`).

- **Saubere Hautbasis:** Alle 32 Atlanten werden aus den ursprünglichen Quelltexturen neu aufgebaut; die freigegebenen Hautton-/Warm-Grades sowie die dokumentierten v60–v65-Bereinigungen (Genitalinsel, Eichel, Leisten-Schatten, Mark-Waistband) werden deterministisch wieder angewendet. Alte Haarstriche werden dadurch vollständig ersetzt statt übermalt.
- **2× Supersampling + Lanczos-Downsample:** Die Haare werden als drei Tonwert-Ebenen (dunkel/mittel/hell) bei 4096×8192 gezeichnet und auf 2048×4096 heruntergerechnet. Die Deckkraft liegt je Strich bei ca. 0,16–0,42; Strichbreiten entsprechen ca. 0,5–1,0 px im finalen Atlas. Dadurch bleibt die Textur auch in der Mipmap-Kette weich und mittelt sich zu einer natürlichen Behaarung statt zu dunklen Punkten.
- **Anatomische Felder:** Eigene 3D-Felder für Oberschenkel/Knie/Schiene/Wade/Knöchel/Fuß, Arme, Brust/Bauch (dezent, individuell) sowie Hand-/Fußrücken (Jannik Schumann und Johnny Schwarz). Jede Locke folgt dem echten Meshtangentenrahmen mit individueller Länge, Biegung, Welle und Dichte; Knie und Knöchel sind weich ausgedünnt, Ober-/Unterschenkel leicht unterschiedlich, Übergänge zu Stoff/Genitalbereich maskiert.
- **Masken:** Strichwurzeln und Endpunkte werden auf strikt als Haut erkannte Texel begrenzt (bei Alltag/Sport zusätzlich Abgleich mit dem Nude-Referenzatlas, Toleranz 26 RGB-Stufen); die Alpha-Ebene wird nach dem Downsample erneut mit der Hautmaske multipliziert. Kleidung erhält keine neue Haarfarbe und keine Ränder.
- **Individuelle Profile:** Acht unterschiedliche Profile (Farbe, Bein-/Armdichte, Länge, Breite, Deckkraft, Kräuselung); Ian bleibt bewusst heller und dünner, Matthias am dichtesten, Mark mit der freigegebenen v52-Hauttonung (LUT) und einer **gleichmäßigen** Beintonung ohne Knieseam.
- **Jannik/Johnny Dorsalhaar:** feine, maskierte Hand-/Fußrückenstriche in allen Varianten mit sichtbarer Haut (Basis, Nude, Alltag/Sport je nach Kleidung).

### 2.2 3D-Beinhaar entfernt, Achselgroom erhalten und angepasst

- Die 3D-`LegHair_*`-Objekte und `Beinhaar 3D`-Materialien wurden aus allen acht Mastern entfernt; alle 32 GLBs enthalten keine solchen Meshes/Materialien mehr.
- Der bestehende 3D-Achselgroom (`AxillaHair`, 31/32 GLBs; bei Matthias Alltag vom T-Shirt bedeckt) bleibt vollständig erhalten: Geometrie, Vertex-Gewichte und Knochenzuordnung sind unverändert. Die Locken wurden jedoch auf 72 % ihres Querschnitts verdünnt (ohne Vertexänderung), die Materialien einseitig (`use_backface_culling`), matter (Roughness 0,88 / Specular 0,18) und heller (×1,85 linear) eingestellt, sodass sie zum feinen Texturgroom passen.
- Alle 32 GLBs verwenden dieselbe matte Haut-/Outfit-PBR-Basis (`roughnessFactor 0.8`, `metallicFactor 0`, keine Legacy-Roughness-Map). Die redundanten 3D-Beinhaar-Materialien entfallen.

### 2.3 Filterung im WebGL-Client

`web/static/avatar3d.js` setzt für alle Avatar-Diffus-Atlanten (und damit alle Outfits sowie Companion-Modelle):

- `anisotropy = min(4, getMaxAnisotropy())` (auf iPhone/Safari sicher geklemmt, keine ungeprüfte hohe Stufe),
- `minFilter = LinearMipmapLinearFilter`, `magFilter = LinearFilter`,
- `generateMipmaps = true` und einmaliges `needsUpdate`.

Die Texturen bleiben 2048×4096 (Diffus), 1024×2048 (Normal/Specular) – keine Erhöhung des Texturspeichers. Der Build wurde auf `mateo-v66` angehoben (`app/config.py`, `web/app.js`, `web/static/app.js`, `web/index.html`, `web/static/index.html`, `web/sw.js`; Query-Versionen `app.js?v=67`, `avatar3d.js?v=33`).

## 3. Vorher-/Nachher-Vergleiche und Messwerte

Alle Vergleichsbilder wurden mit identischer Kamera, identischem Studio-Licht und derselben Edge/Chromium+SwiftShader-Instanz erzeugt. Die vollständigen Serien (8 Avatare × 4 Outfits × Ganzkörper/Beinnah, zusätzlich Arm/Brust/Achsel/Dorsal) liegen lokal unter `$TMPDIR/hair_v66/` (`before/`, `after2/`, `closeups/`, `motion_before/`, `motion_after_final/`, `webkit_before/`, `webkit_final/`); die Kontaktbögen `sheets/*_before_after.jpg` zeigen jeweils Spalten `full before`, `full after`, `legs before`, `legs after` pro Outfit.

Tatsächlich gemessene Werte (Details: `docs/body_hair_v66_metrics.json`):

| Kennzahl (Rendering-Messung, headless Chromium/SwiftShader) | Vorher v65 | Nachher v66 |
|---|---:|---:|
| Dunkle Speckles (`dark>20`-Anteil auf Beinhaut, 4 Fälle) | 0,145–0,168 | 0,006–0,035 |
| Mittlere dunkle Abweichung (`hf_dark`, 0–255) | 15,2–17,3 | 5,0–7,8 |
| Kamera-Orbit ±2°: mittlere Frame-Differenz (Leg-ROI) | 23,9–30,3 | 11,4–18,4 |
| Steh-/Atembewegung: mittlere Frame-Differenz (Leg-ROI) | 5,27–7,74 | 1,87–2,78 |
| Gesamtdateigröße 32 GLBs | 408.558.248 B | 321.596.708 B (−21,4 %) |
| Meshes gesamt | 95 | 63 |
| Vertexe gesamt | 3.254.198 | 1.618.646 (−50,3 %) |
| Dreiecke gesamt | 5.161.837 | 2.708.509 (−47,5 %) |
| Materialien gesamt | 223 | 127 |
| Texturbilder | 98 | 98 (unverändert) |

Die Speckle-/Flickerwerte sind relative lokale Messungen an denselben festen ROIs, keine Leuchtdichtenorm; die Frame-Differenz enthält auch die globale Pixelverschiebung durch die Kamerabewegung. Die klare Reduktion bestätigt das Entfernen der subpixel-flimmernden 3D-Röhren und der harten Kontraststriche.

### 3.1 Ergebnisse je Avatar (Sichtprüfung, alle vier Looks)

| Avatar | Profil (Beindichte, sichtbare Charakteristik) | Ergebnis |
|---|---|---|
| Mark Phillips | 105.000/m², mittelbraun; v52-Hauttonung erhalten, gleichmäßige Beintonung ohne Knieseam | Beine/Arme fein und gleichmäßig, Alltag-Waistband intakt, keine Ränder |
| Colten DeRozen | 122.000/m², dunkelbraun, dicht | dichte, feine dunkle Behaarung; Knie-/Knöchelübergänge weich |
| Anton Drieger | 100.000/m², warmbraun | gleichmäßig mittelstark, keine Flecken |
| Jannik Schumann | 132.000/m², dunkelbraun, dicht; Hand-/Fußrücken | dichte feine Beine, sichtbares Dorsalhaar an Hand/Fuß (Basis/Nude/Sport), Alltag-Schuhe sauber |
| Ian Francis | 58.000/m², heller/transparenter (Opazität 0,70) | bewusst lichter, aber klar vorhanden; Beinhaut weiter torsoangeglichen |
| Johnny Schwarz | 122.000/m², wärmeres Braun; Hand-/Fußrücken | feine dichte Behaarung, Dorsalhaar Hand/Fuß, Schuhe/Sport sauber |
| Mateo Busch | 118.000/m², dunkelbraun | feine gleichmäßige Behaarung; ursprüngliche Brust-/Bauchbehaarung erhalten |
| Matthias Schweighöfer | 145.000/m², dicht; Brust-/Bauch 16.500/m² | dichteste feine Beinbehaarung, dezente Brust/Bauchbehaarung, keine schwarzen Punkte; Achselgroom in Sport/Nude/Basis, Alltag T-Shirt |

Zusätzlich geprüft: Ganzkörper und Nahaufnahmen aller 8 × 4 Looks, Arm-/Brust-/Achsel-/Bein-3/4-Nahaufnahmen, Rückansicht, Hand-/Fußrücken Jannik/Johnny, verschiedene Szenen/Beleuchtungen (`studio`, `living`, `fitness` im Living-Lauf) sowie aktive Animationen.

### 3.2 Mobile-/Safari-nahe Prüfung

Playwright WebKit 27.2, Viewport 390×844 CSS-Pixel, Device-Scale-Factor 3 (Canvas 576×864 durch das bestehende Pixel-Ratio-Limit), 6 Fälle:

- **WebKit-FPS** (Headless, lokaler Server): vorher 40–63, nachher 37–63 – innerhalb der normalen Streuung; kein Einbruch, tendenziell etwas weniger Geometrie. Keine Page-/Konsolenfehler, alle 6 Fälle luden den korrekten Avatar/Outfit.
- **Langer Living-Mode-Lauf** (Chromium/SwiftShader, 150 s, isolierter Testserver): 7 verschiedene Clips/Phasen (`stand`, `yoga_flow`, `calisthenics_flow`, `balance_flow`, `stretch_flow`, `a2_laufstil_01`, `eliza_squats`), 0 Fehler, 21–27 FPS unter Software-Rasterisierung im Fitness-Layout, Outfits/Szenen konsistent.
- Mobile Screenshots (WebKit) von Matthias Sport, Jannik Nude, Mark Alltag, Ian Nude, Colten Sport, Johnny Sport: natürliche feine Behaarung, keine schwarzen Punkte, 0 Page-Errors.

### 3.3 Tests

- Komplette Python-Suite mit isoliertem `VISIBLE_DATA`: **311/311 OK** (neu: `tests/test_v66_body_hair.py`; aktualisiert: `test_v60_textures.py`, `test_v65_basis_finish.py`, `test_avatar_catalog.py`, `test_mark_corrections.py`, `test_v54_corrections.py`, `test_night_improvements.py`, Build-Versionstests).
- Node-Tests (`test_arm_flex.js`, `test_avatar_cache.js`, `test_furniture_penetration.js`, `test_jannik_director.js`, `test_mouth_patch.js`, `test_eye_animation.js`) und `node --check` aller geänderten Web-Dateien OK.
- Reproduzierbarkeit: Ein kompletter Neu-Lauf von `avatar_hair_v66.py --build` gegen die gesicherten v65-Referenzatlanten erzeugte alle 32 Atlanten byteidentisch zu den ausgelieferten GLB-Texturen.

## 4. Deployment Spooky (21.12.2026, Build `mateo-v66`)

- **Freigabe:** „installiere das fertige Ergebnis auf dem Spooky-PC und prüfe den Produktivbetrieb … Danach Deploy.“
- **Commit/Staging:** Code- und Doku-Commit `cc4ed53`; **43 Dateien** per SHA-256-Manifest (`C:\Temp\v66_manifest.json`): 32 Avatar-GLBs, `app/config.py`, `web/index.html`, `web/sw.js`, `web/app.js`, `web/static/index.html`, `web/static/app.js`, `web/static/avatar3d.js`, `Avatare/Skripte/avatar_hair_v66.py`, `docs/KOERPERBEHAARUNG_V66.md`, `docs/body_hair_v66_metrics.json`, `docs/TESTBERICHT.md`; Tar `v66_stage.tar` 323.082.240 Bytes. `data/`, Secrets, Zertifikate und Pairing-Dateien waren nicht Teil des Stagings.
- **Rollout:** 40 bereits vorhandene Dateien wurden nach `C:\Temp\backup-v66-vor-rollout` gesichert, 3 neue kamen hinzu; Dienst `VisibleAI` gestoppt, Tar nach `C:\Program Files\VisibleAI` entpackt, `app/__pycache__` vor dem Start entfernt (verhindert den v65-Beobachtungsfall mit veraltetem `config.pyc`), Dienst gestartet → **Running**; **`VERIFY total=43 ok=43 bad=0`**.
- **Produktionsprüfung (`remote_verify_v66.py`):** `/api/health` `status=ok`, `web_build=mateo-v66`, `platform=Windows`, `tls=true`; `/`, `/sw.js`, `/static/app.js?v=67`, `/static/avatar3d.js?v=33` byteidentisch zu Manifest und Deployment; `styles.css?v=45`, `activities.json`, `private_clips.json`, `pair_animations.json` byteidentisch zu Deployment; **24/24 öffentliche/Basis-Modelle** (`alltag`, `sport`, `basis` aller acht Avatare) byteidentisch zu den ausgerollten GLBs; `animations_private.glb` unverändert 24.563.156 Bytes / SHA-256 identisch, ohne Anmeldung **401**; `mark_phillips/nude` ohne Anmeldung **401**, mit Admin-Token **200** (Privatmodus-Schranke funktioniert); `/api/client/living` `ok=true`, `pair_count=212`, `mode=living`.
- **Zustand vor/nach:** 13 Geräte (Hash `eb955c17cce8c13d`), 10 Gespräche, 174 Nachrichten, `active_avatar=jannik`, `living.mode=living`, Musik aus, Companion leer, `config.json`-SHA-256 `ebc9bbd8…` unverändert – keine Nutzerdaten verändert.
- **Aufräumen:** Temporäre Stage-Dateien und Remote-Skripte auf dem Server entfernt, Rollback-Backup `C:\Temp\backup-v66-vor-rollout` belassen.
- **Grenze:** Die Produktionsprüfung erfolgte über HTTPS-API, Byte-/Manifest-Vergleich und die zuvor lokal visuell geprüften, byteidentischen Modelle/Assets; eine physische iPhone-13-/Windows-Bildschirmabnahme steht aus.

## 5. Ehrliche Grenzen

- Keine physische iPhone-13- oder Windows-Bildschirm-/Mikrofonabnahme; WebKit-Emulation und Headless-Browser ersetzen keine Geräteabnahme. Die FPS-/Flickerwerte sind lokale Headless-Messungen (SwiftShader), keine mobilen GPU-Benchmarks.
- Die ursprüngliche, bereits in den Quelltexturen vorhandene Brust-/Bauchbehaarung einiger Avatare (z. B. Ian, Johnny, Mateo) blieb als Individualmerkmal erhalten; der neue feine Groom ergänzt sie, ersetzt sie aber nicht durch eine Neuzeichnung.
- Der 3D-Achselgroom bleibt als selektive Geometrie erhalten (31/32 GLBs); er wurde verdünnt und materiell angepasst, nicht durch Textur ersetzt.
- Die Auflösung der Hautatlanten bleibt 2048×4096; die Haarfeinheit ist dadurch physikalisch begrenzt, wird aber durch die weiche 2×-Abtastung und Mipmap-Filterung stabil dargestellt.
