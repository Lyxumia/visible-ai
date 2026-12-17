# Unabhängige visuelle Prüfung – Zusammenfassung (MPFB2-Ausgabe)

Agent: `mateo-visual` (projektdefinierter Reviewer, keine Änderungen durchgeführt)  
Datum: 2026-12-16  
Geprüfte Bilder: echte Godot-Laufzeit- und Godot-Face-QC-Screenshots, Blender-EEVEE-Stills, genehmigte Referenzen.

## Historie: früherer prozeduraler Mannequin-Prototyp (ersetzt)
Der erste, vollständig prozedurale Entwurf (zusammengesteckte Körperteile,
projizierte Fotomaske, schlauchige Locken) wurde in zwei Runden als „nicht
fotorealistisch, nur technischer Pipeline-Platzhalter“ bzw. „technischer
Prototyp mit Stilisierungsgrenzen“ bewertet und anschließend vollständig durch
MPFB2 ersetzt. Die alten Dateien sind nicht mehr Teil des Projekts.

## MPFB2-Runde 1 (erster MPFB-Stand mit Karten-Bart, Wimpern, Helmfrisur, Glocken-Shorts)
Geprüft: `godot_idle_full.png`, `godot_wave_a.png`, `godot_wave_peak.png`,
`godot_bust_idle.png`, Blender-Renderings, Referenzen.  
**Urteil:** technisch ein klarer Durchbruch gegenüber dem Mannequin, als MATEO
visuell noch nicht vorzeigbar (schnurrbartloser Karten-Kinnbart, „Mascara“-
Wimpern, helmartige Frisur, glockenförmige Shorts, spitzer Ellbogen, seitlich
abgekippte Hand).

## MPFB2-Runde 2 (nach den ersten Abhilfen)
Karten-Bart und obere Wimpern entfernt, Bart in die Hauttextur gebacken, Winken
mit weniger spitzem Ellbogen und Unterarmsupination, Shorts-Saum verjüngt,
Körper unter der Hose leicht verschmälert, Körperhaar abgeschwächt, Haarmesh
aufgelockert.  
**Urteil:** „Ja, mit dieser ehrlichen Einordnung vertretbar“ als MPFB-3D-
Prototyp; verbleibende Mängel: Bart-UV-Platzierung (Oberlippe/Hals) und
flache/gezackte Stirnkante des Haarmeshes.

## Individuelle Überarbeitung (finaler Stand)
Umgesetzt: individueller Identitäts-Sculpt (`identity_mateo`) mit Almond-Augen,
Brauenbogen, Jochbögen, Wangenhöhlen, Kieferwinkel/Kinn; überarbeitete MPFB-
Targets (Nase schmaler/länger, Wangen schlanker, Lippen weniger voluminös,
athletischer Körper); eigene dunkelbraune Iris; prozedurale Alpha-Cutout-Brauen;
Bartmasken auf Kinn/Kiefer/Front begrenzt (kein Hals-/Ohrfleck); neun Mimik-
Shape-Keys + verborgener Mundinnenraum (`Mateo_Mouth`); rein geometrische,
opake 3D-Lockenfrisur aus 166 Locken/876 Strangröhren (keine Alpha-Karten);
getrennte neutrale Face-QC-Szene mit 15 Aufnahmen und direktem Master-Vergleich.

### Erste finale Prüfrunde (Godot-Bilder inkl. Master-Vergleich, Mimikbogen)
- **Identität:** Hellerer warmer Hautton, braune Iris, dunkle Brauen, Stoppelbart
  und dunkles strukturiertes Deckhaar greifen das Farb-/Typprofil des Masters
  auf; gegenüber dem generischen MPFB-Stand sichtbar individueller.
- **Abweichungen:** Wangen wirken stark konturiert/eingefallen, Lippen breit und
  vorgeschoben, Augen starr; Frisur sitzt im Nahbild wie eine Kappe mit dunklem
  Stirnrand, Schläfen/Seiten kahl; Bart wirkte teils flächig mit isolierten
  Flecken an Hals/Ohr.
- **Mimik:** Blinzeln, Zwinkern, Lächeln, Brauen hoch, `mouth_wide`/`mouth_round`
  funktionierten klar unterscheidbar; **Showstopper:** `jaw_open` riss unterhalb
  der Unterlippe auf (Maske saß nach der letzten Lippenanpassung 7–8 mm zu tief).
- **Spielszene:** schwarzer Hintergrund, 800×1280, Idle/Wave, Handfläche zum
  Betrachter, Kleidung ohne grobe Durchdringungen – konsistent und tragfähig.
- **Urteil:** „Nein – Showstopper-Artefakt `jaw_open` vor Übergabe beheben.“

### Nachprüfung nach der Korrektur
Korrigiert: `jaw_open`-Maske auf die tatsächliche Lippenspalte (z ≈ 1,6645)
verschoben, Mundinnenraum auf diesen Bereich neu aufgebaut, Bartmasken auf
Kinn/Kiefer/Front begrenzt, Kopfhautschale leicht aufgehellt.  
**Nachprüfungs-Urteil des Agenten:**
1. **Mundöffnung: Ja.** Ober- und Unterlippe trennen sich sauber entlang der
   Lippenspalte; Unterlippe bewegt sich geschlossen mit, Mundhöhle, obere
   Zahnreihe und Zunge liegen korrekt im Mundinnenraum; der Riss unterhalb der
   Unterlippe ist vollständig verschwunden.
2. **Hals-/Ohrfleck/Artefakte: überwiegend ja.** Großer dunkler Halsfleck im
   Profil beseitigt, keine offenen Geometrierisse/schwarzen Dreiecke mehr;
   minimal läuft die Koteletten-Textur am unteren Ohrläppchen hinein, und die
   Kopfhautschale wirkt an der Stirn weiterhin wie ein dunkler Stirnband-Rand.
3. **Übergabe:** **Ja** – der funktionale Showstopper ist gelöst, alle
   Mimik-Keys arbeiten anatomisch nachvollziehbar; der Stand ist als
   **individuell überarbeiteter MPFB2-3D-Prototyp** vertretbar, sofern die
   verbleibenden visuellen Grenzen (Kappen-/Stirnband-Wirkung der Frisur mit
   kahlen Seiten im Closeup, kantig-wulstige Stilisierung gegenüber dem
   fotorealistischen Master) offen dokumentiert bleiben.

## Fazit
Der finale Stand ist ein ehrlicher, individuell überarbeiteter MPFB2-3D-Prototyp
mit funktionierender Godot-Simulation, Mimik-Shape-Keys (inkl. korrigierter
Mundöffnung) und dokumentierten Grenzen bei Identität, Haar-Nahbild und
Zielgerät. Maßgebliche Laufzeitreferenz sind die Godot-Bilder unter
`evidence/godot/`; `evidence/reports/face_compare_master_vs_model.png` zeigt den
direkten Vergleich zum Master, `evidence/godot/face_expression_sheet.png` den
Mimikbogen.

---

## Runde 2 – Unabhängige visuelle Prüfung nach der zweiten Überarbeitung (finaler Prototyp-Stand)

Agent: `mateo-visual` (unabhängige Sichtprüfung, keine Änderungen)  
Datum: 2026-12-16  
Geprüfte Bilder: `face_compare_master_vs_model.png`, `character_compare_fullbody.png`, `face_expression_sheet.png`, `godot_idle_full.png`, `godot_wave_a.png`, `godot_wave_b.png`, `godot_wave_peak.png`, `godot_bust_idle.png`, `body_front.png`, `body_threequarter.png`, `body_side.png`, `body_back.png`, `blender_closeup.png`, `blender_wave_a.png`, `blender_wave_b.png`, `contact_blender.png` sowie die Master-Referenzen `face_master.png` und `base_standing.jpg`.

### Ergebnis der zweiten Runde
- **Technischer Prototyp-Status:** **Übergabefähig als ehrlicher, funktionaler MPFB2-3D-Prototyp ohne technische Showstopper.** Keine offenen Geometrie-Risse, keine kaputten Animationen, keine groben Kleidungs-Durchdringungen mehr. Alle 12 Mimik-Blendshapes, die Idle-Pose und das einarmige Winken (nur der linke Charakterarm hebt sich; Handfläche vorn; Hand voll im 800×1280-Bild; rechter Arm ruhig) funktionieren reproduzierbar in Blender und Godot.
- **Visuelle Abnahme:** **Keine visuelle Endabnahme und kein Fotorealismus.** Gegenüber den genehmigten Master-Referenzen bleiben deutliche Identitäts-, Textur- und Shading-Abweichungen eines prozeduralen MPFB2-Prototyps.

### Verbleibende sichtbare Mängel (ehrlich)
1. **Gesichtsidentität & Ausdruck:** Nase wirkt im Vergleich zum Master zu lang/breit/knollig und im Profil leicht hängend; Augen wirken klein, eng stehend und starr; Brauen sind flache dunkle Balken ohne feine Härchenstruktur; im Neutral hängen die Mundwinkel nach unten, die Lippen wirken wulstig und zu hellrosa; `mouth wide` wirkt überbreit. Deutlicher Uncanny-Effekt, aber keine offenen Risse.
2. **Bart- & Körperhaartextur:** Bart erscheint als fleckige dunkelgrau-braune Texturschattierung mit harten Wangenkanten statt feiner Stoppeln; Arm-/Bein-/Rückenbehaarung wirkt auf Distanz wie grobe braune Flecken mit harten Kanten an Handgelenken und Schulterblättern/Achseln.
3. **Frisur:** Der frühere harte Stirnband-/Kappenrand ist durch Pony- und Haaransatz-Strähnen abgemildert, in tiefen Lücken schimmert die dunkle Trägerschicht aber leicht durch. Statt weicher Locken dominieren kurze, flache, spitz zulaufende Polygonsträhnen („Strohdach“); hinten sitzt die Kappe zu hoch mit kahl wirkendem Nacken, am Hinterkopf sind Lücken zwischen den Strähnen sichtbar.
4. **Mimik:** Alle 12 Blendshapes funktionieren sauber und unterscheidbar; bei `jaw_open`/`jaw_open + smile` ist die obere Zahnreihe sichtbar (etwas flach schattiert, korrekt platziert). `mouth wide` ist zu breit; `neutral` wirkt grimmig/traurig.
5. **Kleidung:** Tanktop ohne starkes Haut-Clipping, aber im Brustbereich mit beulenartiger/kantiger Vorwölbung und horizontaler Knickfalte statt glattem Rippstoff; Trägerkanten leicht polygon-zackig. Shorts stehen steif/glockenförmig ab, ohne Bund/Taschen/Nahtdetails.
6. **Wink-Animation:** Ein Arm, Ellbogen ~90–110°, Handfläche vorn, Hand im Bild; leichtes Mesh-Pinching am Ellbogen und an der vorderen Achsel; Auslenkung zwischen `wave_a`, `wave_b` und `wave_peak` sehr klein (eher leichtes Kippen als weites Winken). Idle stabil.
7. **Haut & Shading:** Kein extremer Orange-Stich mehr, aber fahler gelblich-graubrauner, matt-wachsartiger/flacher Eindruck in Godot (kein SSS/Hautglanz); überlagerte Bart-/Körperhaartextur verstärkt den fleckigen Eindruck.
8. **Zielgerät:** Weiterhin kein RK3566-/Android-13-Lauf und kein APK; Desktop-FPS sind keine Geräteabnahme.

---

## Runde 3 – Abschlussprüfung nach drei lokalen KI-Iterationen (finaler Stand)

Datum: 2026-12-16  
Grundlage: echte finale Godot-Renderings (`evidence/godot/face_*.png`, `body_*.png`, `godot_idle_full.png`, `godot_wave_a/b/peak.png`, `face_expression_sheet.png`, `contact_godot.png`), Blender-Stills (`evidence/renders/`), direkte Master-Vergleiche (`face_compare_master_vs_model.png`, `character_compare_fullbody.png`) sowie die lokalen Bilddiagnosen (`local-image-analysis`) und echte lokale Godot-/Blender-Prüfläufe (`local-godot`: Autotest passed; `local-blender`: Blend-Inspektion 59.194 Dreiecke / 33.016 Vertices).

### Erkennbare Verbesserungen gegenüber Runde 2
- **Gesicht:** Augen etwas offener und wacher durch wärmere Amber-Iris, feine gemalte Lichtpunkte und glänzenderes Augenmaterial; Brauen tiefer, weicher, heller und weniger harte schwarze Balken; Nase kürzer/gerader und weniger hängend; Lippen weniger rosa/flächig, Mundwinkel natürlicher; wärmerer mediterraner Teint; Bart an den Wangen entlastet, einzelne Stoppel sichtbarer.
- **Haare:** Mehr und dünnere Locken (267 Locken / 1.029 Strangröhren), feinere texturierte Trägerschicht ohne grobes Schuppenmuster, tiefere Nackenlinie und dichtere Haaransatz-Locken; die frühere glatte „Stirnband-/Badekappen“-Wirkung ist deutlich reduziert.
- **Körper/Kleidung:** Kräftigere Arme/Schultern/Rumpf, deutlich ausgeprägtere sichtbare Arm-/Bein-/Achselbehaarung mit weicheren Übergängen, glatteres faltenfreies Tanktop ohne Durchdringungen, geradere und weniger glockige Shorts.
- **Animation:** Korrigierter einarmiger Wave-Solver beibehalten; Amplitude auf 28° Hand-Sweep / 7° Unterarm-Swing erhöht, Hand bleibt im 800×1280-Bild.

### Weiterhin bestehende sichtbare Grenzen (ehrlich)
- **Keine fotorealistische Identität:** Nase im Profil weiterhin prominent, Brauen bleiben grafische Bänder, Neutralausdruck etwas ernst, Lächeln zurückhaltend; kein SSS/Hautporen-Detail.
- **Haare:** Weiterhin geometrische, teils stachelige 3D-Strähnen; in Nahaufnahme/Lücken kann die Trägerschicht durchscheinen; keine weichen fotorealistischen Locken.
- **Bart/Körperhaar:** Einzelhaare sichtbar, auf Distanz aber körnig/dicht und nicht wie echtes Haar-Shading.
- **Kleidung:** Tanktop im Brustbereich leicht beulig/flächig, Shorts schlicht ohne Bund/Nahtdetails; keine Cloth-Simulation.
- **Zielgerät/APK:** Kein RK3566-/Android-13-Test, kein APK; Desktop-Benchmark 239,4 fps (p95 5,61 ms) belegt nur Desktop-Reserve.
- **Urteil:** Bester tatsächlich ausführbarer, dokumentierter MPFB2-3D-Prototyp dieser Sitzung; funktional ohne Showstopper, aber **keine visuelle Master-Endabnahme und kein Fotorealismus**.

---

## Runde 4 – Unabhängige visuelle Prüfung der 3D-Überarbeitung (Gesicht, Körper, Texturen, Haare, Shorts)

Agent: `mateo-visual` (unabhängige Sichtprüfung, keine Änderungen; zwei Durchläufe: Erstprüfung und Nachprüfung nach Shorts-/Gesichts-/Haar-Korrektur)  
Datum: 2026-12-16  
Grundlage: echte neue Godot-/Blender-Renderings und direkte Master-Vergleiche (`face_compare_master_vs_model.png`, `character_compare_fullbody.png`, `face_front_smile.png`, `face_front_neutral.png`, `face_tq_smile.png`, `face_profile_neutral.png`, `face_expression_sheet.png`, `body_front.png`, `body_side.png`, `body_back.png`, `godot_idle_full.png`) sowie die Referenzen `face_master.png` und `base_standing.jpg`.

### Erstprüfung (Runde 4b)
- **Verbesserungen:** Gesichtsproportionen (Nase, Augen, Lippen, Kiefer) gegenüber Runde 3 sichtbar verbessert; Bart/Körperhaar klar als Textur erkennbar; 12 Expression-Shapes sauber getrennt und ohne grobe Mesh-Fehler.
- **Kritik:** Shorts wurden an beiden Oberschenkelaußenseiten von Haut durchbrochen (Clipping); Tanktop-Träger standen an den Schultern leicht ab; Haare wirkten wie eine kompakte Topf-/Fransenkappe mit Undercut; Brauen dünner/flacher/kürzer als Referenz; Schnurrbart mittig fleckig; Shorts-Silhouette insgesamt zu eng/ballonartig; Kopfhaut schimmerte an Nacken/Hinterkopf durch Haar-Lücken; Mundinnenraum bei `jaw_open` dunkel.
- **Urteil:** **Bestanden mit Einschränkungen** (ehrlicher MPFB2-3D-Prototyp, keine fotorealistische Endabnahme); vor höherer Freigabe insbesondere Shorts-Clipping und Tanktop-Träger nachbessern.

### Nachprüfung (Runde 4c nach Korrektur)
- **Behoben:** **Shorts-Clipping an den Oberschenkeln vollständig beseitigt** (`body_front.png`, `body_side.png`, `body_back.png`, `character_compare_fullbody.png`); Shorts-Oberfläche geschlossen. Stirn/Pony sitzt höher (mehr freie Stirn), Brauen kräftiger und etwas länger; alle 12 Blendshapes bleiben stabil.
- **Weiterhin bestehende Mängel:** Shorts wölben sich an den äußeren Oberschenkeln noch ballon-/reithosenartig und liegen im Schritt eng an; Tanktop-Träger stehen an den Schultern leicht ab, feine helle Nahtlinie am hinteren Armausschnitt; Haare im Profil/Hinterkopf weiter kompakte Kappe mit hartem Undercut und kleinen Kopfhaut-Blinkern; Schnurrbart heller/dünner als Referenz; harte diagonale Wangenkante beim Lächeln; Mundinnenraum bei `jaw_open` dunkel.
- **Urteil Nachprüfung:** **Bestanden mit Einschränkungen** – sauberer, clippingfreier MPFB2-3D-Prototyp; **keine fotorealistische Endabnahme**. Die verbleibenden Punkte sind ehrlich als offene Grenzen dokumentiert und nicht als visuelle Endabnahme zu werten.

---

## Runde 5 – Referenzprojektion, mehr Bein-/Achselhaare, lockigere Frisur

Agenten: `local-image-analysis` (LM Studio, read-only; lief nach Start des lokalen Servers, Ergebnis nur eingeschränkt verwertbar und teils widersprüchlich) und `mateo-visual` (unabhängige Prüfung, keine Dateiänderungen; Erstprüfung und kurze Nachprüfung nach finaler Haar-/Bein-Tonung).  
Datum: 2026-12-17  
Grundlage: neue echte Godot-/Blender-Renderings (`face_compare_master_vs_model.png`, `character_compare_fullbody.png`, `face_front_smile.png`, `face_front_neutral.png`, `face_profile_neutral.png`, `body_front.png`, `body_side.png`, `body_back.png`, `face_expression_sheet.png`) gegen `face_master.png` und `base_standing.jpg`.

### Umsetzung Runde 5
- Genehmigtes Referenz-Gesichtsfoto nur lesend als beleuchtungsnormalisierte, abgeleitete Hauttextur auf die Front-UV-Insel projiziert (exakte Polygon-Eckzuordnung über erweitertes `head_uv_polys.json`); kein Rohbild im GLB. `Mateo_Brows` liegt als unsichtbarer Platzhalter im Kopf; sichtbare Brauen kommen aus der projizierten Textur.
- Körperbehaarung: final 90.515 Striche aus 32.000 Seeds (zunächst 52.180/26.000, danach auf Wunsch sichtbarere Bein-/Achselhaare sowie Brust-, Bauchlinien- und Schamregion bis zum Bauchnabel mit Dichte-Boost und 2–4-Haar-Büscheln), Schultern/Oberarme entlastet; Brusthaar im V-Ausschnitt sichtbar, Bauchlinie/Schamregion liegen in der Standardkleidung unter Tanktop/Shorts (in der Hauttextur enthalten).
- Frisur: 461 Locken / 1.759 Strangröhren (42.957 Dreiecke), dunkle matte Wurzelschicht statt gemalter Kappe, mehr Volumen/Lockenwellen/Glanzvariation, irregulärere Haarlinie; Hauttextur 2048².

### Unabhängige Prüfung (mateo-visual, zwei Durchläufe)
- **Positiv:** Gesicht wirkt deutlich detaillierter/näher an der Fotoreferenz (Augen, Brauen, Nase, Lippen, Bart); Schultern/Oberarme weniger flächig behaart, Achseln und Unterarme klarer; Beinbehaarung dunkel vorhanden; mehr Lockenbewegung und Glanzvariation.
- **Kritik:** Gebackener vertikaler Schattenstreifen/harte UV-Projektionskanten in Gesicht/Profil, blasse Textur-Brauen und starre Augen; gebackenes Lächeln im Neutralbild und doppelter Mundwinkel bei Smile; Beinbehaarung wirkt durch dichtes Bake-Muster teils wie fleckige Hautfärbung statt einzelner Haare; Frisur durch dunkle Kopfkappe, harten Undercut-Rand über dem Ohr und ein Loch am Hinterkopf weiterhin leicht perückenartig; Achselpartie in `body_side.png` teils flächig.
- **Urteil Nachprüfung:** **Bestanden mit Einschränkungen** als technischer MPFB2-3D-Prototyp; **keine fotorealistische oder Geräte-Endabnahme**. Verbleibende Punkte sind offen dokumentiert.

---

## Runde 6 – Shirtless-Modell, Arme hinter dem Kopf, mehr Beinhaare

Agent: `mateo-visual` (unabhängige Sichtprüfung, keine Dateiänderungen; Prüfung der ersten Pose-Version)  
Datum: 2026-12-17  
Grundlage: `evidence/godot/shirtless_idle_front.png`, `shirtless_arms_behind_head_front.png`, `shirtless_arms_behind_head_upper.png`, `shirtless_arms_behind_head_tq.png`, `shirtless_arms_behind_head_side.png`, `contact_shirtless.png`.

### Ergebnis der unabhängigen Prüfung
- **Oberkörper/Tanktop:** Oberkörper vollständig nackt, Tanktop im Shirtless-GLB restlos entfernt. **Bestanden.**
- **Pose/Achseln:** Pose „Arme hinter dem Kopf“ anatomisch nachvollziehbar; Achselhaare in der Achselhöhle deutlich als dunkle Textur erkennbar. **Bestanden.**
- **Körperhaar:** Brust-, Bauchlinien-/Happy-Trail-, Arm- und Beinbehaarung sichtbar.
- **Kritik:** In der ersten geprüften Pose schwebten die Hände mit Abstand hinter dem Hinterkopf; leichte Mesh-Einschnürung am Deltoid-Übergang bei gehobenen Armen; Körperbehaarung wirkt flach/fleckig (scharfe Kante am Fußgelenk); Shorts steif/glatt. **Urteil: Bestanden mit Einschränkungen** (technischer MPFB2-Prototyp, keine fotorealistische Endabnahme).
- **Nachbesserung:** Die Arm-/Handzielrichtungen wurden anschließend so angepasst, dass die Hände näher an den Hinterkopf heranreichen (neue `shirtless_arms_behind_head_*`-Renderings); eine erneute unabhängige Prüfung dieser finalen Pose steht aus. Die verbleibenden Punkte (flache Haartextur, Deltoid-Einschnürung, Shorts) bleiben offen dokumentiert.
