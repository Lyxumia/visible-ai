# Textur- und Körperhaar-Korrektur v60 (Build `mateo-v60`)

## 1. Auftrag und Befund

Der v58-Lauf hatte die penile UV-Insel bereinigt, dabei aber rund um die Peniswurzel großflächig kreisförmige Hautflächen eingesetzt. Dadurch wurde die ursprüngliche Schambehaarung bei Mateo, Matthias, Johnny, Ian, Jannik und Colten gelöscht (bei Johnny zusätzlich ein Haarbereich am Gesäß/Rücken). Zusätzlich blieben bei mehreren Avataren 3D-Haarkarten im `LegHair`-Mesh sichtbar, die auf die Penis-/Hodenknochen gewichtet sind (`b__Penis_*`, `b__Testicle*`). Diese Karten waren nach dem Entfernen der gemalten Haare als einzelne Stränge an Penis/Hoden/Schamberg zu sehen.

Weitere Befunde:

- **Schatten bei Mateo und Colten:** Der dunkle Schatten links neben dem Penis ist keine Beleuchtungs-/Geometriefolge, sondern eine in die Diffuse-Atlanten gemalte Low-Frequency-Verdunklung in der Leistenfalte. Er war in den Nude-/Basis-Atlanten und in den Alltag-/Sport-Atlanten (unter dem Kleidungssaum) vorhanden.
- **Matthias:** Sein separater Penis-Materialatlas (`MatthiasSchweighofer_penis_diffuse.png`) enthält links eine Kopie des Körperatlasses. Die 156 Wurzelpolygone des Penis-Materials nutzen dort den Haarring um die Peniswurzel (x≈44–98, y≈86–170). Dieser Bereich war von v58 nicht bereinigt worden.
- **Ian:** Hat keine auf Penis/Hoden gewichteten 3D-Haarkarten. Die verbliebenen Auffälligkeiten lagen in der wiederhergestellten Schambehaarung bzw. den zwei schamnahen Karten im `LegHair`-Mesh; beides wurde bereinigt.
- **Mark und Anton:** Waren nicht Teil des v58-Auftrags und blieben in ihren Originaltexturen/-haaren erhalten; ihre Basismodelle wurden geprüft.

## 2. Umsetzung

Neues reproduzierbares Skript `Avatare/Skripte/avatar_basis_texture_v60.py` mit den Stufen `--extract`, `--texture`, `--apply` (ersetzt den v58-Workflow; `avatar_basis_penis_clean.py` bleibt historisch liegen):

1. **Originalgetreue Wiederherstellung:** Die Nude-Atlanten der sechs betroffenen Avatare werden aus den Pre-v58-Mastern (Backup der Master) neu aufgebaut. Die ursprüngliche Schambehaarung – individuelle Haarfarbe, Dichte und Wuchsrichtung – wird damit pixelgenau wiederhergestellt; ebenso Johnnys Gesäß-/Rückenhaarbereich.
2. **Penile UV-Insel:** Die bereits in v58 von gemaltem Haar befreite penile UV-Insel wird aus den v58-Atlanten übernommen, damit keine gemalten Haare auf Penis/Eichel zurückkehren. Die übrige Körpertextur kommt vollständig aus dem Original.
3. **Schattenentfernung Mateo/Colten:** Frequency-separierte Korrektur: Die Low-Frequency-Beleuchtung im Schattenband wird durch eine weiche Zielhautfarbe ersetzt, die aus der unverschatteten Haut links/rechts interpoliert wird; die High-Frequency-Details (Haarstriche, Poren) bleiben erhalten. Angewendet auf Nude-/Basis-Atlas sowie – unterhalb des Kleidungssaums – auf die Alltag-/Sport-Atlanten der beiden Avatare.
4. **Matthias’ Peniswurzel:** Der Haarring im linken Körperbereich von `MatthiasSchweighofer_penis_diffuse.png` wird mit einer weich überblendeten Ellipse aus Hautfläche + Donor-Hautstruktur ersetzt; die rechte penile Insel bleibt unverändert.
5. **3D-Haarkarten:** Im Master werden die `LegHair`-Meshes als zusammenhängende 12-Vertex-Karten analysiert. Für Jannik, Ian, Matthias, Colten und Johnny werden die Karten entfernt, die auf Penis-/Hodenknochen gewichtet sind (bei Ian zusätzlich die zwei schamnahen Karten). Die natürlichen Schamhaar-Karten auf dem Schamberg (an ThighTwist/Pelvis gewichtet) bleiben erhalten und ergänzen die wiederhergestellte gemalte Schambehaarung. Mateo, Mark und Anton behalten ihre ursprünglichen Karten.
6. **Jannik – Handrücken und Fußrücken:** In Janniks Nude-/Basis-, Alltag- und Sport-Atlas werden auf den dorsalen UV-Inseln der Hände (Handrücken, nicht Handflächen) und Füße (Fußrücken, nicht Sohlen) feine, leicht gekräuselte Haarflecken in seiner ursprünglichen mittelbraunen Haarfarbe ergänzt. Die Dichte ist bewusst dezent (ca. 560 feine Striche auf beiden Handrücken, ca. 700 auf beiden Fußrücken), nimmt zu den Fingern/Zehen hin ab und geht am Handgelenk in die vorhandene Unterarmbehaarung über. Alltag zeigt nur die Hände (Schuhe bedecken die Füße); Sport zeigt Hände und nackte Füße; Nude/Basis zeigen beides.
7. **Master und Export:** Die korrigierten Atlanten (und bei Matthias die Peniswurzeltextur) werden in die kanonischen Master `Avatare/Master/*.blend` geschrieben; die geänderten 3D-Haarkarten werden in denselben Mastern gespeichert. Neu exportiert wurden **19 GLBs**:
   - Mateo: `basis`, `nude`, `alltag`, `sport`
   - Matthias: `basis`, `nude`
   - Johnny: `basis`, `nude`
   - Ian: `basis`, `nude`, `alltag`
   - Jannik: `basis`, `nude`, `alltag`, `sport`
   - Colten: `basis`, `nude`, `alltag`, `sport`

## 3. Prüfung

- **Python:** Kompletter Lauf **291/291 OK**, inkl. neuem `tests/test_v60_textures.py`: Pixel-Hashes aller acht Nude-/Basis-Atlanten, pixelgenaue Schamhaar-Region aller acht Avatare gegen die Originalmaster, Schattenentfernung bei Mateo/Colten (Nude/Basis/Alltag/Sport), Matthias-Peniswurzel in Basis und Nude, Janniks Handrücken-/Fußrücken-Haare in Basis/Nude/Alltag/Sport, 3D-Haarkarten-Gewichte (0 Penis-/Hoden-gewichtete Vertices bei den fünf genannten Avataren), unveränderte Struktur bei Mark/Anton, Build-Versionen.
- **Node/Syntax:** `node --check` für alle geänderten Web-Dateien und die bestehenden Node-Tests OK.
- **Sichtprüfung:** Kontaktbögen der Groin-/Inselbereiche (Original vs. v60 vs. v58) für alle sechs betroffenen Avatare, Schatten- und Kleidungssaumprüfung bei Mateo/Colten, Matthias-Peniswurzel; WebGL-Nahaufnahmen im produktiven Client (Basis/Nude/Alltag/Sport) für die genannten Avatare inkl. Janniks Handrücken und Fußrücken. Zusätzlich wurden alle acht Basismodelle auf dunkle Flecken, sichtbare Nähte, Materialfehler und anatomische Auffälligkeiten gesichtet.
- **Ehrliche Grenzen:** Die Schambehaarung ist weiterhin eine gemalte 2D-Textur (plus ursprüngliche 3D-Karten auf dem Schamberg); es gibt keine echte Haarsimulation. Die ursprünglichen UV-Nähte/Texturkanten der Sims-4-Master (z. B. an den Innenschenkeln) bleiben als Originalmerkmale bestehen. Keine physische iPhone-/Windows-Abnahme; die WebGL-Prüfung erfolgte lokal mit Edge/Chromium+SwiftShader.

## 4. Deployment

Build `mateo-v60` (Code-Commit `11c894c`, enthält zusätzlich den bisher nicht deployten v59-Stand) wurde am 20.12.2026 auf den Spooky-PC ausgerollt:

- **Staging:** 37 Dateien (App inkl. `app/social.py`, Web-Shell/Assets, 19 neu exportierte GLBs, v60-Skript, Doku) als SHA-256-Manifest `v60_manifest.json` + `v60_stage.tar` (245.667.840 Bytes); `activities.json` und `data/` wurden nicht angefasst.
- **Rollout:** 34 bestehende Dateien nach `C:\Temp\backup-v60-vor-rollout` gesichert, Dienst `VisibleAI` gestoppt, Tar in `C:\Program Files\VisibleAI` entpackt, Dienst gestartet (**Running**), **`VERIFY total=37 ok=37 bad=0`**; Temp-Dateien auf dem Server danach entfernt.
- **Produktionsprüfung:** `/api/health` `status=ok`, `web_build=mateo-v60`, `platform=Windows`, `tls=true`; statische Dateien `/`, `/sw.js`, `/static/app.js?v=61`, `/static/styles.css?v=42`, `/static/avatar3d.js?v=29`, `/static/avatar3d_companion.js?v=7` byteidentisch zum Manifest; **24/24 öffentliche/Basis-Modelle** byteidentisch zu den lokalen GLBs; `/api/client/living` OK (`pair_count=192`, `mode=paused`, `companion=""`, Social-State vorhanden); unauthentifizierter Nude-Abruf 401 (Privatmodus-Schranke unverändert).
- **Erhalt:** 12 Geräte (Hash `497d9960c29909c4`), `active_avatar=mateo_busch`, 10 Gespräche/167 Nachrichten, kein Pairing, `living.mode=paused`, `music=false`, Companion leer – vor und nach dem Deployment identisch. `config.json`-Hash änderte sich beim Dienststart von `a6da5edf…` auf `1727cd82…` (Schlüsselwerte unverändert).
- **Grenzen:** Kein temporäres Produktions-Pairing/keine physische Geräteabnahme in diesem Rollout; die visuelle Prüfung erfolgte lokal im WebGL-Client (Edge/Chromium+SwiftShader) und über Textur-Kontaktbögen.

> **Nachtrag v61 (Build `mateo-v61`):** Der Basis-Export überschreibt den Basis-Körper nicht mehr mit dem Nude-Atlas (unterschiedliches peniles UV-Layout); alle acht Basis-GLBs nutzen wieder ihren ersten Basisatlas, Mateo/Colten ohne Leisten-Schatten, Johnny/Mateo mit bereinigter Basis-Penis-Insel. Zusätzlich wurden Mateos letzte 3D-Haarkarten auf Penis/Hoden und die restlichen gemalten Eichel-/Schaftreste im Nude-Atlas entfernt sowie TINISIMS Geste 2 (rechter Arm) korrigiert. Siehe `docs/KORREKTUR_V61.md`.
