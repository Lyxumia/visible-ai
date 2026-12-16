# Unabhängige visuelle Prüfung – Zusammenfassung (MPFB2-Ausgabe)

Agent: `mateo-visual` (projektdefinierter Reviewer, keine Änderungen durchgeführt)  
Datum: 2026-12-16  
Geprüfte Bilder: echte Godot-Laufzeit-Screenshots und Blender-EEVEE-Renderings.

## Historie: früherer prozeduraler Mannequin-Prototyp (ersetzt)
Der erste, vollständig prozedurale Entwurf (zusammengesteckte Körperteile, projizierte Fotomaske, schlauchige Locken) wurde in zwei Runden als „nicht fotorealistisch, nur technischer Pipeline-Platzhalter“ bzw. „technischer Prototyp mit Stilisierungsgrenzen“ bewertet. Er wurde auf Wunsch durch das MPFB2-Modell ersetzt; die alten Dateien sind nicht mehr Teil des Projekts.

## MPFB2-Runde 1 (erster MPFB-Stand mit Karten-Bart, Wimpern, Helmfrisur, Glocken-Shorts)
Geprüft: `godot_idle_full.png`, `godot_wave_a.png`, `godot_wave_peak.png`, `godot_bust_idle.png` (Zwischenstand), Blender-Renderings, Referenzen.

**Urteil:** „Als technischer 3D-Prototyp (Rigging, Körper-Mesh, Godot-Pipeline) ein klarer Durchbruch gegenüber dem Mannequin. Als MATEO visuell noch nicht vorzeigbar“ – wegen schnurrbartlosem Karten-Kinnbart, „Mascara“-Wimpern, helmartiger Frisur, glockenförmiger Shorts, spitzem Ellbogen und seitlich abgekippter Hand.

## MPFB2-Runde 2 (nach den schnellen Abhilfen)
Umgesetzt: Karten-Bart und obere Wimpern entfernt; Bart in die Hauttextur gebacken; Winken mit weniger spitzem Ellbogen und Unterarm-Supination (Handfläche zum Betrachter); Shorts-Saum verjüngt und Körper unter der Hose leicht verschmälert; Körperhaar stark abgeschwächt; Haarmesh leicht aufgelockert.

**Urteil:** „**Ja, mit dieser ehrlichen Einordnung vertretbar.** Körperanatomie, Proportionen, Kleidungssitz und die Wink-Pose funktionieren jetzt als konsistenter, organisch wirkender 3D-Echtzeit-Prototyp in Godot – sofern klar dokumentiert bleibt, dass Gesichtsähnlichkeit und Haar-Assets noch prototypische Grenzen haben.“

Verbleibende Mängel laut Runde 2:
1. Gebackener Bart sparte die Oberlippe aus und wirkte am Hals zu dunkel („Schmutzschatten“).
2. Haarmesh hat weiterhin eine flache/gezackte Stirnkante; Nase/Augenbrauen weichen von `face_master.png` ab.

## Letzte Anpassung nach Runde 2 (nicht erneut vom Agenten geprüft)
- Bart-Maske anatomisch korrigiert: Schnurrbartzone direkt unter der Nase (z ≈ 1,67–1,70), Lippen vollständig ausgespart, Kinn-/Kieferbereich z ≈ 1,59–1,66, Halsansatz nach unten abgesenkt/abgeschwächt. Finale Aufnahme: `evidence/godot/godot_bust_idle.png` (Schnurrbart sichtbar, sauberere Halslinie).
- Haarmesh: +4,5 % Volumen, leichte Wellung; dunkleres Espresso-Braun; weiterhin MPFB-`short02` (keine Lockenperücke).
- Shorts: Saum um 10 % nach innen verjüngt, verdeckte Oberschenkel um 13 % verschmälert → gerade geschnittene, cremefarbene Mid-Thigh-Shorts ohne Durchdringung.
- Körperhaar: 4.200 kurze, helle Härchen (Deckkraft 0,10–0,32) → deutlich dezenter.
- Winken: Handfläche zeigt am Peak zum Betrachter; Zwischenframe `godot_wave_a.png` zeigt die Hand im Seitenprofil (physikalisch beim Wischen normal).

## Fazit
Der finale Stand ist ein **anatomisch realistischer MPFB2-3D-Prototyp** mit dokumentierten Grenzen: Die Körperwirkung, Kleidungssitz und Wink-Animation funktionieren; die Gesichtsähnlichkeit zu Mateo bleibt eine Annäherung (Nase, Brauen, Haarlocke), und das freie Haar-Asset bestimmt die Stirnkante. Die Godot-Laufzeitbilder unter `evidence/godot/` sind die maßgebliche Referenz; EEVEE-Stills unter `evidence/renders/` ergänzen die technische Prüfung, dithern feine Alpha-Karten (Brauen/Haarspitzen) aber anders als Godot.
