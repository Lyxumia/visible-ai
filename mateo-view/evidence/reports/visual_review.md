# Unabhängige visuelle Prüfung – Zusammenfassung

Agent: `mateo-visual` (projektdefinierter Reviewer, keine Änderungen durchgeführt)  
Datum: 2026-12-16  
Geprüfte Bilder: echte Renderings/Screenshots unter `evidence/renders/` und `evidence/godot/`.

## Runde 1 – Zwischenstand vor der Überarbeitung
Geprüfte Dateien: `godot_idle_full.png`, `godot_wave_a.png`, `godot_wave_peak.png`, `godot_bust_idle.png`, `blender_idle_front.png`, `blender_closeup.png`, `blender_wave_a.png`, `blender_idle_threequarter.png`, `blender_idle_back.png` (ältere Fassung) sowie die Referenzen `face_master.png`, `base_standing.jpg`.

**Urteil:** „Für den Anspruch ‚möglichst fotorealistisch‘ aktuell nicht abnahmefähig (nur als rein technischer Pipeline-/Rigging-Platzhalter tauglich).“

Hauptbefunde:
1. Gliederpuppen-Anatomie mit sichtbaren Kugelgelenken an Schultern, Handgelenken, Knöcheln.
2. Frisur aus dicken Schlauchringen statt natürlicher Locken.
3. Flache 2D-Gesichtsmaske mit harter Kinnkante und eingebranntem Schlagschatten.
4. Korsettartiges Tanktop, steife Shorts, aufgesetzte Nähte.
5. Unnatürliche Armdeformation/steife Hand beim Winken, UV-Naht am Arm.

## Runde 2 – Nachprüfung nach der Überarbeitung
Zwischenstand geprüft: `godot_idle_full.png`, `godot_wave_peak.png`, `godot_bust_idle.png`, `blender_idle_threequarter.png`, `contact_godot.png` (Fassung mit verschmolzenem Körper, 242 feineren Locken, höherem U-Ausschnitt, vereinigten Shorts).

**Urteil:** „Ja, mit dieser ehrlichen Einschränkung vertretbar. Als technischer 3D-Laufzeit-Prototyp (Blender-zu-Godot-Pipeline, Kameraführung, Idle-/Wink-Interaktion) ist der Stand funktionsfähig, solange er ausdrücklich nicht als fotorealistisch, sondern als prozeduraler Platzhalter mit klaren Stilisierungsgrenzen deklariert wird.“

Behoben/verbessert laut Nachprüfung:
- Schulter-/Hals-Übergang durch Voxel-Union verschmolzen (keine Kugelgelenke mehr); Handgelenk-/Knöchelübergänge bleiben sichtbar.
- U-Ausschnitt runder; Locken feiner, wirken aber weiterhin wie ein Kranz aus Schläuchen.
- Gesicht bleibt eine projizierte Fotomaske mit harter Kinnkante (nicht behoben).

Verbleibende Top-3-Mängel laut Nachprüfung:
1. Collage-Bruch am Kopf (2D-Fotomaske + Schlauch-Haarkranz).
2. Achsel-Dehnung („Webbing“) beim Winken.
3. Sichtbare UV-Nähte/Schnitte an Armen und Knöcheln.

## Danach umgesetzte Maßnahmen (Finaler Stand)
Auf die Nachprüfung hin wurden zwei weitere Punkte behoben:
- **Achsel-Dehnung:** Der Winkarm wird nur noch ca. 49° abduziert (statt ca. 56°), wodurch die Achselpartie deutlich weniger gedehnt wird; Gewichte wurden über zwei Iterationen geglättet. Finale Aufnahmen: `evidence/godot/godot_wave_peak.png`, `evidence/renders/blender_wave_a.png`.
- **UV-Nähte/Streifen an den Armen:** Der verschmolzene Körper nutzt jetzt eine nahtlose periodische Box-UV-Projektion (36-cm-Kachel) statt übertragener Quell-UVs. Die streifigen/gestreckten Haar-Texturbänder in der Arm-Nahaufnahme sind in `evidence/godot/godot_bust_idle.png` nicht mehr sichtbar.

**Nicht behoben (ehrlich offen):** Die grundsätzliche Stilisierung von Gesicht (projizierte Fotomaske mit Texturgrenze zum Hals), Haarlocken, Händen/Füßen und der Kleidung sowie die fehlenden Handgelenk-/Knöchelübergänge. Der finale Stand wurde nach diesen letzten Maßnahmen nicht erneut durch `mateo-visual` geprüft; die abschließende Sichtprüfung erfolgte im Rahmen der Evidenzerstellung (Screenshots/Renderings) und der automatisierten Tests. Eine echte fotorealistische Produktionsfreigabe würde ein organisches Humanoid-Base-Mesh mit Hair-Cards, geblendeten Texturübergängen und aufwendigerem Rig/Weighting erfordern.
