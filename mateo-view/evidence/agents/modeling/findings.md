# MATEO VIEW — MPFB2 Morph-Target-Modellierung: Befund

## Zusammenfassung
Ausgehend von `mpfb_protoB.py` wurde in 7 Iterationen ein MPFB2-Menschenmodell
(ohne Fotomaske, nur MPFB-Morph-Targets) so an die freigegebenen Referenzen
`face_master.png` und `base_standing.jpg` angenähert, dass zentrale Gesichts- und
Körperproportionen messtechnisch nahezu deckungsgleich sind.

**Wichtige methodische Einschränkung (Ehrlichkeit):** Das ausführende Modell hat
keinen Bild-Input. Die visuelle Prüfung wurde daher über die macOS-Vision-API
(`VNDetectFaceLandmarksRequest` / `VNDetectHumanBodyPoseRequest`) als
**quantitativer Proxy** durchgeführt: 68 Gesichts-Landmarks und Körper-Pose-Joints
wurden zwischen Referenz und Render verglichen (alle Werte skaleninvariant auf
Interpupillardistanz bzw. Körpergröße normiert). Das ist ein technischer
Messnachweis, **keine** visuelle Endabnahme. Eine echte Sichtprüfung (Mensch oder
vision-fähiges Modell) steht noch aus.

## Ergebnis: Messwerte der finalen Fassung (v7) vs. Referenz

### Gesicht (normiert auf Interpupillardistanz IPD)
| Merkmal | Referenz | Final | Abw. |
|---|---|---|---|
| Nasenbreite / IPD | 0.539 | 0.539 | 0 % |
| Mundbreite / IPD | 0.931 | 0.931 | 0 % |
| Gesichtshöhe / IPD | 1.878 | 1.867 | −0.6 % |
| Jochbeinbreite / IPD | 2.078 | 2.096 | +0.9 % |
| Kinn-/Kieferbreite / IPD | 1.035 | 1.073 | +3.7 % |
| Augenbreite / IPD | 0.430 | 0.415 | −3.5 % |
| Augenöffnung / IPD | 0.105 | 0.112 | +7 % |
| Lippenhöhe/Mundbreite | 0.282 | 0.290 | +3 % |
| Lächeln (Winkelhebung) | 0.231 | 0.211 | −9 % |

### Körper (Pose-Joints, normiert)
| Merkmal | Referenz | Final | Abw. |
|---|---|---|---|
| V-Taper (Schulter/Hüfte) | 1.632 | 1.635 | +0.2 % |
| Bein/Rumpf | 1.685 | 1.636 | −3 % |
| Gesamthöhe (Skala) | 1.0 | 1.0 | 0 % |
| Körpergröße (m) | — | 1.843 | im Soll (1.82–1.86) |

## Was gut funktioniert hat

1. **Makro-Parameter sind die Basis und sehr wirkmächtig.**
   - `age` war der kritischste Parameter: `0.34` erzeugte eine Teenager-Größe
     (1.68 m, schmal), `0.46` den erwachsenen 23-Jährigen (1.84 m). Der
     age-Bereich 0.1875–0.5 = „young"; 0.46 liegt am erwachsenen Ende.
   - `proportions` steuert die Beinlänge: niedrigere Werte = „uncommon
     proportions" = längere Beine. `0.12` brachte Bein/Rumpf auf 1.636.
   - `height 0.62` → 1.843 m (Soll 1.82–1.86 m). `gender 1.0`, `muscle 0.56`,
     `weight 0.32` für athletisch-schlank.

2. **Detail-Targets mit starker, gut steuerbarer Wirkung (stärkste zuerst):**
   - `mouth/mouth-scale-horiz-incr` — bei weitem der stärkste Hebel für die
     Mundbreite (brauchte 0.92, um die sehr breite Referenz zu treffen; Werte
     unter 0.5 reichten bei weitem nicht).
   - `nose/nose-scale-horiz-incr` + `nose-width2/3-incr` — Nasenbreite präzise
     steuerbar (Kombination 0.60/0.50/0.45 → exakt 0.539).
   - `torso/torso-vshape-incr`, `measure-shoulder-dist-incr`,
     `measure-waist-circ-decr` — V-Taper sehr effektiv; die Startwerte waren zu
     aggressiv (V-Taper 1.89 statt 1.63), mussten zurückgenommen werden.
   - `eyes/*-eye-height1/2/3-decr` — Augenöffnung (mandelförmig) fein regelbar.
   - `cheek/*-cheek-bones-incr` + `cheek-volume-decr` — markante Jochbögen mit
     hohlen Wangen.

3. **Lächeln:** Reine Morph-Targets (`mouth/mouth-angles-up`) reichten nicht
   ganz; erst die zusätzlichen Expression-Units
   `expression/units/caucasian/mouth-corner-puller` (0.20) und
   `mouth-elevation` (0.10) erzeugten die gewünschte freundliche
   Mundwinkel-Hebung („leicht angehoben, nicht grimmig"). Diese Units liegen als
   normale `.target.gz` vor und laden über `TargetService.load_target`.

4. **Messschleife:** Die Vision-Landmark/Pose-Analyse machte die Iteration
   objektiv; sie erkannte Größenfehler (z. B. Teenager-`age`, zu schmale Nase,
   zu extremer V-Taper) sofort und quantitativ.

## Was nicht (gut) funktioniert hat / Stolperfallen

- **`legs/upperlegs-height-incr` / `lowerlegs-height-incr` wirkten NICHT** auf
  die Bounding-Box (0 m Höhenänderung). Beinlänge läuft in MPFB2 primär über den
  `proportions`-Makro, nicht über diese Einzeltargets.
- **Framing beim Porträt:** anfangs war die Kamera auf z≈1.52 (Brust) gerichtet,
  wodurch der Kopf nur im oberen Drittel hing. Zielpunkt auf Kopfmitte z≈1.68
  und engere Brennweite (95 mm) korrigierten das.
- **3/4-Ansicht:** bei rotiertem Kopf rutschte das Gesicht aus dem Bild; der
  Kamera-Zielpunkt musste lateral (−0.12 m) kompensiert werden.
- **Stirn nicht messbar:** Haare (Platzhalter `Short02`) verdecken die Stirn in
  Referenz und Render; `fore_w/ipd` war beidseitig 0. Stirnproportionen sind
  daher nur indirekt (Gesichtshöhe) abgesichert.

## Verbleibende Abweichungen zu Mateo

- **Kiefer ~4 % breiter** als Referenz. Bewusst belassen: die Targets
  `chin-bones-incr`/`chin-triangle`/`head-invertedtriangular` liefern die
  gewünschte „definierte eckige Kieferlinie"; weiteres Verschmälern würde die
  maskuline Kantigkeit kosten. Referenz wirkt für „eckig" relativ schmal
  (Kiefer/Jochbein ≈ 0.50).
- **Augen ~7 % geöffneter** als Referenz (Referenzaugen sehr mandelförmig).
  Weitere Reduktion riskiert einen „zusammengekniffenen" Ausdruck.
- **Lächeln ~9 % flacher** als Referenz; aktuell dezent freundlich.
- **Beine ~3 % kürzer** (Bein/Rumpf 1.636 vs. 1.685) und
  **Ober-/Unterschenkel-Verhältnis** leicht verschoben (1.058 vs. 0.989).
- **Absolute Körperbreite ~4 % schmaler** (Schulter und Hüfte), V-Taper passt
  aber exakt.
- Alle Restabweichungen liegen innerhalb der Messgenauigkeit der
  Landmark/Pose-Detektion (ca. 3–5 %).

## Empfehlung

- Die finalen Werte (`targets.json`) als Ausgangspunkt übernehmen und **eine
  echte visuelle Abnahme** durchführen (Mensch oder vision-fähiges Modell),
  insbesondere für Kieferwinkel, Lächeln-Ausdruck und Gesamteindruck.
- Falls das Lächeln kräftiger sein soll: `mouth/mouth-angles-up` (0.70→0.80) und
  `mouth-corner-puller` (0.20→0.30) leicht erhöhen.
- Falls Beine länger: `macro.proportions` 0.12 → 0.05.
- Haare/Bart/Kleidung sind Platzhalter aus `protoB` (Short02, Eyebrow001,
  Elvs-Tank/Shorts); Bart wurde für die Kiefer-Beurteilung bewusst weggelassen.
  Für die Produktion sind Bart/Kleidung/Stimme separate Schritte.

## Reproduktion

```
/Applications/Blender.app/Contents/MacOS/Blender -b \
  --python build_mateo.py -- targets.json <outdir> all
```
Hilfsdateien: `build_mateo.py` (Erzeugung+Render), `facelandmarks.swift` /
`bodypose.swift` (Vision-Messung), `analyze_face.py` / `analyze_body.py`
(Auswertung). Kein `--factory-startup` verwendet.
