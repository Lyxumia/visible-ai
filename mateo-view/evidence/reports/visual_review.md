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
