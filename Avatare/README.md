# Avatare – eigenständige Charakter-Basismodelle

Zentraler Ort und Register für eigenständige Sims-4-/3D-Avatare im Visible-AI-Projekt. Jeder
Avatar wird **nicht** aus Mateo oder anderen Avataren umgebaut. Die Quell-Dateien bleiben
unverändert; es werden keine redundanten Modell- oder Texturkopien angelegt. Avatar-Ordner liegen
standardmäßig unter `Avatare/<Name>/`; ein Avatar kann stattdessen auch direkt in einem bereits
bestehenden Quellordner registriert werden (siehe Colten DeRozen, Anton Drieger, Jannik Schumann,
Ian Francis und Johnny Schwarz).

## Konvention pro Avatar

```
Avatare/<Name>/
  Modell/      dauerhaftes, geriggtes Blender-Basismodell (z. B. <name>_basis.blend)
  Quellen/     unveränderte Originaldateien (z. B. DAE/FBX + Beleg)
  Texturen/    unveränderte Original-Texturen (Diffuse, Normal, Specular, …)
  Outfits/     optionaler Quellenablageplatz; aktive Varianten liegen im selben Master
  Vorschauen/  finale Porträt- und Ganzkörpervorschauen
  Skripte/     reproduzierbarer Import-/Render-Workflow
  README.md    Herkunft, Aufbau, Grenzen, Reproduktion
```

## Bestehende Avatare

- **Mark Phillips** – `Avatare/Mark_Phillips/` (Sims-4-Basisavatar `MarkPhillips_base.dae`,
  unverändert inkl. drei Texturen, 185-Joint-Skelett und 98 Skin-Joints; Basismodell
  `Modell/mark_phillips_basis.blend`; Vorschauen `Vorschauen/mark_phillips_portrait.png` und
  `mark_phillips_fullbody.png`). Details: `Mark_Phillips/README.md`.
- **Colten DeRozen** – eigenständiger Sims-4-Basisavatar, unverändert importiert inklusive aller
  drei Original-Texturen, 185-Joint-Skelett und 98 Skin-Joints (27.107 Vertices, 46.804 Dreiecke,
  A-Pose). Registrierter Speicherort ist der bestehende Quellordner
  `Dokumente/Electronic Arts/Die Sims 4/Avatare/ColtenDeRozen/` (keine Kopie in `Avatare/`):
  - Basismodell: `ColtenDeRozen_basis.blend` (Texturen gepackt)
  - Vorschauen: `ColtenDeRozen_portrait.png` (1400 × 1600) und `ColtenDeRozen_fullbody.png`
    (1200 × 1800), Cycles 112 Samples
  - Unveränderte Quellen: `ColtenDeRozen.dae`, `ColtenDeRozen_diffuse.png`,
    `ColtenDeRozen_normalmap.png`, `ColtenDeRozen_specular.png`
- **Anton Drieger** – eigenständiger Sims-4-Basisavatar, unverändert importiert inklusive aller
  drei Original-Texturen, 185-Joint-Skelett und 109 Skin-Joints (15.389 Vertices, 25.368 Dreiecke,
  A-Pose). Registrierter Speicherort ist der bestehende Quellordner
  `Dokumente/Electronic Arts/Die Sims 4/Avatare/Anton Drieger/` (keine Kopie in `Avatare/`):
  - Basismodell: `AntonDrieger_basis.blend` (Texturen gepackt)
  - Vorschauen: `AntonDrieger_portrait.png` (1400 × 1600) und `AntonDrieger_fullbody.png`
    (1200 × 1800), Cycles 112 Samples
  - Unveränderte Quellen: `AntonDrieger.dae`, `AntonDrieger_diffuse.png`,
    `AntonDrieger_normalmap.png`, `AntonDrieger_specular.png`
- **Jannik Schumann** – eigenständiger Sims-4-Basisavatar, unverändert importiert inklusive aller
  drei Original-Texturen, 185-Joint-Skelett und 98 Skin-Joints (25.838 Vertices, 44.143 Dreiecke,
  A-Pose). Registrierter Speicherort ist der bestehende Quellordner
  `Dokumente/Electronic Arts/Die Sims 4/Avatare/Jannik Schümann/` (keine Kopie in `Avatare/`):
  - Basismodell: `JannikSchumann_basis.blend` (Texturen gepackt)
  - Vorschauen: `JannikSchumann_portrait.png` (1400 × 1600) und `JannikSchumann_fullbody.png`
    (1200 × 1800), Cycles 112 Samples
  - Unveränderte Quellen: `JannikSchumann.dae`, `JannikSchumann_diffuse.png`,
    `JannikSchumann_normalmap.png`, `JannikSchumann_specular.png`
- **Ian Francis** – eigenständiger Sims-4-Basisavatar, unverändert importiert inklusive aller
  drei Original-Texturen, 185-Joint-Skelett und 109 Skin-Joints (12.764 Vertices, 18.173 Dreiecke,
  A-Pose). Registrierter Speicherort ist der bestehende Quellordner
  `Dokumente/Electronic Arts/Die Sims 4/Avatare/Ian Francis/` (keine Kopie in `Avatare/`):
  - Basismodell: `IanFrancis_basis.blend` (Texturen gepackt)
  - Vorschauen: `IanFrancis_portrait.png` (1400 × 1600) und `IanFrancis_fullbody.png`
    (1200 × 1800), Cycles 112 Samples
  - Unveränderte Quellen: `IanFrancis.dae`, `IanFrancis_diffuse.png`,
    `IanFrancis_normalmap.png`, `IanFrancis_specular.png`
- **Johnny Schwarz** – sechster eigenständiger Sims-4-Basisavatar mit 63.068 Vertices,
  109.963 Dreiecken, 185 Skelettknochen und 102 Skin-Joints in der ursprünglichen A-Pose.
  Registrierter Speicherort ist der bestehende Quellordner
  `Dokumente/Electronic Arts/Die Sims 4/Avatare/Johnny Schwarz/` (keine Kopie in `Avatare/`):
  - Basismodell: `JohnnySchwarz_basis.blend` (alle drei Originaltexturen gepackt)
  - Vorschauen: `JohnnySchwarz_portrait.png` (1400 × 1600) und
    `JohnnySchwarz_fullbody.png` (1200 × 1800), Cycles 112 Samples
  - Unveränderte Quellen: `JohnnySchwarz.dae`, `JohnnySchwarz_diffuse.png`,
    `JohnnySchwarz_normalmap.png`, `JohnnySchwarz_specular.png`
  - Die beim Erstimport sichtbare kantige Schattierung am äußeren Augenwinkel wurde im Master
    lokal entschärft (siehe Bereinigungsstand).
- **Matthias Schweighöfer** – bestehender 3D-Avatar, Quellordner
  `Dokumente/Electronic Arts/Die Sims 4/Avatare/Matthias Schweighöfer/` (keine Kopie in `Avatare/`):
  6.016 Vertices, 9.268 Dreiecke, 165 Skelett-Joints, 98 Skin-Joints, ursprüngliche A-Pose;
  Basismodell `MatthiasSchweighofer_basis.blend` mit gepackten Originaltexturen. Drei
  Outfitvarianten in `Alltag/`, `Sport/`, `Nude/` (Alltag T-Shirt + Denim-Shorts, Sport
  originale Badehose, Nude ohne Badehose mit natürlicher Körperbehaarung und Intim-Detail
  nach technischer Jannik-Referenz; Nude nur im geschützten Privatmodus). Skripte:
  [`Matthias_Schweighoefer/Skripte/`](Matthias_Schweighoefer/Skripte/); Details und
  Grenzen: [`Matthias_Schweighoefer/README.md`](Matthias_Schweighoefer/README.md).
  GLBs: `assets/avatar3d/matthias_schweighoefer_{alltag,sport,nude}.glb`.

- **Sun Jian Qi, Lorenz Walter, Mateo Mateo (v91)** – drei zusätzliche eigenständige Sims-4-Avatare aus den
  unveränderten Quellordnern `Dokumente/Electronic Arts/Die Sims 4/Avatare/{Sun Jian Qi,Lorenz Walter,Mateo Mateo}/`.
  Jeder besitzt einen eigenen geriggten Master `Avatare/Master/<id>.blend` (185 Skelettknochen, 98–109 Skin-Joints,
  gepackte Originaltexturen) mit den vier Outfits `Alltag`, `Sport`, `Basis` und `Nude`. Die GLBs unter
  `assets/avatar3d/` enthalten die Originalgeometrie und die ursprünglichen Texturen als Basis (Gesicht, Frisur, originale
  Körperbehaarung und Details bleiben erhalten). Mit **v92** wurden ausschließlich diese drei Avatare optisch nachbearbeitet:
  moderater, wärmerer Hautton nur auf den Hauttexeln aller vier Outfits (Kleidung/Augen/Lippen unverändert, 0 geänderte Pixel
  außerhalb der Hautmaske) sowie echte, geskinnte **3D-Achselhaare** mit individuellen Profilen (je Achsel 3D-Locken, keine
  flächigen Haartexturen, keine v86-Overlays; Alltag bedeckt die Achseln → 0 Haare, Sport/Basis/Nude sichtbar).
  Import: [`Skripte/import_sims_avatar.py`](Skripte/import_sims_avatar.py) und
  [`Skripte/avatar_import_outfits.py`](Skripte/avatar_import_outfits.py) (mit `--source-dir`), Ton/Haare:
  [`Skripte/avatar_new_skin_v92.py`](Skripte/avatar_new_skin_v92.py), [`Skripte/avatar_new_finish_v92.py`](Skripte/avatar_new_finish_v92.py),
  [`Skripte/avatar_axilla_hair3d.py`](Skripte/avatar_axilla_hair3d.py), Export:
  [`Skripte/export_avatar3d_glb.py`](Skripte/export_avatar3d_glb.py). Details/Nachweise: `docs/cylinder_v92/REPORT.md` (v91: `docs/cylinder_v91/REPORT.md`).
  **Mateo Busch** wurde mit v91 aus MATEO VIEW entfernt; die Originalquelle im Sims-Ordner blieb unangetastet.

## Bereinigungsstand der bestehenden 3D-Avatare

| Avatar | Korrektur im Blender-Master |
|---|---|
| Mark Phillips | Kantiges Shading am Halsansatz und äußeren Augenwinkel lokal geglättet; Glanz auf der Kopfhaut reduziert. |
| Colten DeRozen | Harte Haarreflexe über den Alphakanal des Glanz-Atlas reduziert; Wangen-Shading lokal geglättet. |
| Anton Drieger | Harte Glanzstreifen in den Haarsträhnen über den Alphakanal des Glanz-Atlas reduziert. |
| Jannik Schumann | Kantige Schattierung am inneren und äußeren Augenwinkel sowie am Halsansatz lokal geglättet; harte Haarreflexe reduziert. |
| Ian Francis | Dunkle Striche am Halsansatz durch Erhöhung der Cycles-Transparenzdurchgänge von 8 auf 24 entfernt; Normale an Augenwinkel und Wange lokal korrigiert. |
| Johnny Schwarz | Kantiges Shading am äußeren Augenwinkel lokal geglättet und harte Haarreflexe reduziert. |

Jeweils eine Masterdatei und zwei neu gerenderte Vorschauen an den bestehenden Speicherorten.
Vorher/Nachher in Blender 5.3 geprüft: Vertexpositionen, Topologie, beide UV-Sätze, A-Pose,
Rig-Hierarchie und Skin-Gewichte stimmen überein; alle 28 Quelldateien blieben jeweils byteidentisch.
Die Sichtprüfung umfasste Porträt und Ganzkörper. Andere Beleuchtungen, das Spiel und Animationen wurden nicht abgenommen.
Die separate 2D-Mateo-Installation blieb unverändert.

## Phase 2: gemeinsame Posen- und Animationsbibliothek

Die [Blender-Studie](Skripte/avatar_blender_player.py) nutzt für alle sieben Avatare
dieselben [24 Clips](Skripte/avatar_motion.py). Sie decken Stehen, Gewichtsverlagerung,
Sitzen, Schneidersitz, Zurücklehnen, Hände hinter dem Kopf bzw. an der Hüfte, Strecken,
zwei BPM-abhängige Tänze, Begrüßung und Abschied, Sprechen, Zuhören, Lachen und
Nachdenken sowie Atem-, Lid- und Blickbewegungen ab. Hinzu kommen vier geschlossene
Übungsabläufe (Yoga, Gymnastik/Mobility, Dehnung, Gleichgewicht), die jeweils in der
Grundhaltung beginnen und enden und über die bestehenden Crossfades der
Übergangsplanung weich mit anderen Standclips verbunden werden. Beim Öffnen in der Studie werden
die Bewegungen aus Gelenkpositionen und den individuellen Ruhematrizen des Sims-Rigs
berechnet; `.blend`-Master werden dabei weder gespeichert noch dupliziert.

**Lokal starten** (aus dem Repository):

```bash
/Applications/Blender.app/Contents/MacOS/Blender --factory-startup \
  --python Avatare/Skripte/avatar_blender_player.py
```

In der 3D-Ansicht `N` → **Avatare**. Die Abdeckung startet **an** und blendet die
Vorschau aus, ohne den Zeitstand zurückzusetzen. **Abdeckung aus** gibt in der
Standardstudie nur das lokale Rig frei. Transkripte wie `Privatmodus an` und
`Wechsle zu Jannik Schümann` wirken auf dieselbe Sitzung. Für Aufnahmen kann der Player
ein vorhandenes lokales `whisper-cli`-Modell verwenden; Live-Mikrofon und echte
Spracherkennung sind nicht abgenommen. Outfit-Tags beeinflussen die Animation nicht
und lösen keine Anzeige ungeprüfter Kleidung aus. Echte Outfits werden direkt im jeweiligen
Blender-Master gewählt (siehe unten); die Standardstudie bleibt eine reine Skelettansicht.

### Kategorie „Privat“: lokale Sims-4-Clips

Im selben Blender-Player **Privatmodus (Nude)** aktivieren. Das Menü **Privat**
erscheint nur bei `visible_outfit = 3` und verfügbaren Clips. Dort einen nummerierten
Clip wählen und die Blender-Zeitleiste abspielen. Ist die Bibliothek leer oder
fehlerhaft, bleibt das Outfit gewählt und die normale Animation läuft weiter.
Beim Ausschalten oder beim Wechsel auf einen anderen Slot wird die private
Knochenpose sofort verworfen und die zuletzt gewählte normale Animation wieder übernommen.
Beim Avatarwechsel wird der Privatmodus nicht übertragen. Aus Sicherheitsgründen startet
der Player weiterhin mit Abdeckung und ohne aktivierten Privatmodus.

Standardmäßig zeigt die Studie nur das Rig. Wer das vorhandene Nude-Mesh ausschließlich
im lokalen Viewport überprüfen will, startet die leere Blender-Studie ausdrücklich so:

```bash
/Applications/Blender.app/Contents/MacOS/Blender --factory-startup --disable-autoexec \
  --python Avatare/Skripte/avatar_blender_player.py -- --private-preview
```

In dieser Vorschau erscheint das Mesh nur bei aktivem Nude-Privatmodus **und** ausgeschalteter
Abdeckung; es bleibt vom Blender-Render ausgeschlossen. Die separate Visible-AI-Webansicht
kennt diese Kategorie nicht. Die 41 kompatiblen Clips werden zentral aus der vorhandenen
`.package` in `Avatare/Animations/` gelesen (Pfad relativ zum Sims-Quellordner).
Es werden weder Clips exportiert noch Aktionen in die sieben Master geschrieben.
Sechs Ressourcen passen nicht zum humanoiden Rig; ein weiterer Clip enthält Keys
jenseits seiner deklarierten Dauer und bleibt gesperrt. Es werden nur Knochenbewegungen,
keine Requisiten, Ereignisse oder Spiel-IK ausgeführt. Mehrpersonen-Clips erscheinen als
einzelne Rollen. Rollenabstände und Körperkontakte sind nicht visuell abgenommen.

Der Ein-Clip-Pilot auf Jannik prüft 140 Frames und 111 animierte Knochen sowie die
tatsächlich verformte Nude-Oberfläche. Größte rechnerische Positionsabweichung am
Blender-Rig: 0,0025 mm; keine Sicht- oder Kollisionsabnahme. Reproduktion mit Blender 5.3:

```bash
B=/Applications/Blender.app/Contents/MacOS/Blender
"$B" -b --factory-startup --disable-autoexec --python-exit-code 1 \
  --python Avatare/Skripte/avatar_private_audit.py
"$B" -b --factory-startup --disable-autoexec --python-exit-code 1 \
  --python Avatare/Skripte/avatar_private_player_audit.py
```

### Outfitwechsel in den sieben Mastern (18.12.2026)

In Blender das Rig auswählen und **Objekteigenschaften → Benutzerdefinierte Eigenschaften →
`visible_outfit`** ändern. Die gleichen stabilen IDs nutzt [`avatar_outfits.py`](Skripte/avatar_outfits.py):

| Wert | Zustand |
|---:|---|
| `0` | Basis – bisheriges optimiertes Mesh, Standard beim Öffnen |
| `1` | Alltag |
| `2` | Sport |
| `3` | Nude – unveränderter Geometrieimport der lokalen Quelle, nur im lokalen Master |

Alle sieben Master enthalten Alltag, Sport und Nude. Janniks zunächst fehlende
Alltagsvariante wurde aus dem nachgereichten Export ins bestehende Mastermodell
integriert (13.738 Vertices, 20.349 Dreiecke).
Der lokale Quellimport erstellt keine weiteren Master, Verzeichnisse oder Rigs. Der
Schalter blendet jeweils genau ein Mesh im Viewport und beim Rendern ein. Laufende
Knochenanimationen bleiben am selben Rig und starten beim Umschalten nicht neu.
`select_outfit(armature, "sport")` erlaubt denselben Wechsel in Blender-Skripten.

Die importierten Varianten verwenden ihre eigenen Originaltexturen und Hautgewichte.
Die bisher optimierten Basismeshes, Texturen, Korrektur-Modifier und Shape-Keys
bleiben in **Basis**; topologiegebundene Korrekturen wurden nicht ungeprüft auf
anders aufgebaute Varianten übertragen. Der Nude-Import übernimmt alle Quellvertices
und Dreiecke einschließlich Genitalgeometrie, ohne Verschmelzung oder Retopologie.
Keine Variante wird an Visible-AI-Webclients ausgeliefert.

[`avatar_import_outfits.py`](Skripte/avatar_import_outfits.py) prüft in Blender 5.3
Quellgeometrie, gemeinsame Bindung und exklusive Sichtbarkeit. Der Kontrolllauf
nach erneutem Öffnen prüfte zunächst 20 Varianten und sieben Basen technisch an jeweils
24 Clip-Stichproben (648 Kombinationen). 129 erfasste Quellen und vorhandene
Vorschaudateien im Sims-Ordner blieben byteidentisch. Beim Nachimport wurde Janniks
Master erneut geöffnet, mit allen vier Zuständen an allen 24 Clips geprüft und
das neue Alltagsoutfit im gerenderten Standbild gesichtet. Die 41 erfassten
Jannik-Quellen und Vorschauen blieben byteidentisch. Keine durchgehende visuelle
Kollisionsprüfung. Die sieben bestehenden `.blend` sind bewusst aktualisiert;
es wurden keine `.blend1` erzeugt. Zum Nachimport einer fehlenden Quelle erst ohne
`--write`, anschließend mit `--write` ausführen:

```bash
B=/Applications/Blender.app/Contents/MacOS/Blender
"$B" -b --factory-startup --disable-autoexec --python-exit-code 1 \
  --python Avatare/Skripte/avatar_import_outfits.py -- --avatar jannik_schumann
```

### 3D-Avatare in Visible AI (optional, Standard bleibt 2D-Mateo)

Den Visible-AI-Server mit `VISIBLE_AVATARS_3D=1` starten (die bisherige
Variable `VISIBLE_JANNIK=1` bleibt für das alte Porträt gültig). Blender muss
lokal verfügbar sein (`VISIBLE_BLENDER` kann den absoluten Programmpfad
vorgeben). Auf dem gekoppelten Client öffnet der Schnellschalter oben links
**Avatar & Privatmodus** die Auswahl; dieselben Einstellungen stehen unter
**Einstellungen → Darstellung**. Zur Wahl stehen die sieben registrierten
Mastermodelle (`avatar_registry.py`) und weiterhin **Mateo · 2D**.

- **Outfit:** im Web sind ausschließlich `alltag` und `sport` wählbar; Basis
  und Nude werden serverseitig abgelehnt (422). Der Blender-Player bleibt für
  alle vier Zustände einschließlich der privaten Clips zuständig.
- **Ansicht:** Ganzkörper (384×576) oder Porträt (384×384). Die Kamera folgt
  im Ganzkörperbild der Wurzelbewegung anteilig mit.
- **Animation:** Ruhe, Gewicht verlagern, Winken, Strecken, Tanzen,
  Seitwärtsschritte, Yoga, Gymnastik, Dehnung und Gleichgewicht; im Leerlauf
  wechselt die Figur selbstständig zwischen Standvarianten. Beim Sprechen
  tritt der Sprech-Clip hinzu, beim Denken der Nachdenk-Clip und beim Zuhören
  der Zuhör-Clip. Kopfführung und Blinzeln laufen kontinuierlich weiter.
- **Lippensynchronisation:** Die Mundstellung wird wie beim 2D-Rig ausschließlich
  aus der AudioContext-Uhr und der bestehenden Visem-Timeline abgeleitet und
  als `jaw_open`, `lip_width`, `lip_round` an das Blender-Rig übergeben.
- **Sprachbefehl:** `Wechsle zu Jannik Schümann`, `Avatar Mateo Busch`,
  `Wechsle zu 2D Mateo`, `Outfit Sport`, `Ansicht Porträt`,
  `Animation Yoga`, `Privatmodus an/aus`. Unbekannte oder normale Gesprächssätze
  gehen unverändert an Mateo. Avatar-, Privat- und Steuerbefehle verlassen
  den Server für den Sprachmodellpfad nicht.
- **Privatmodus:** Der Schalter nutzt die bestehende Sitzungsfunktion
  (`set_private`) und zeigt weiter den bestehenden Privat-Badge; die privaten
  Nude-/Sims-Clips sind nicht Teil des Webangebots.
- **Rückfall:** Im Servervideo-Modus, bei fehlendem 3D-Renderer oder einem
  Renderfehler bleibt Mateos Ansicht aktiv; 2D-Mateo ist jederzeit wählbar.
- **Datenschutz:** Der Blender-Lauf ist rein lesend; im Speicher werden keine
  Master gespeichert und keine Dateien an den Client gegeben, nur JPEG-Bilder
  ohne Blender-Pfad-Kommentare. Der Renderer läuft als ein Kindprozess mit
  höchstens einem Frame gleichzeitig und beendet sich nach 30 s Leerlauf.

Gemessen auf dem **MacBook Air M3 (Apple M3, 16 GB)**, einzelner Worker,
384×576, ein Kindprozess: erster kalter Frame 3,96 s (Master laden),
warm 40 Stichproben Median **182,7 ms**, p95 **208,6 ms**, Median-Min/Max
153,6/239,7 ms (ca. 5,5 fps) inklusive Pipeline/JPEG. Die direkte
Blender-Messung ohne IPC lag bei 1 Sample/Frame-Pixel bei 79,6 ms Median
(384×576) bzw. 93,7 ms mit 2 Samples. Das ist kein 60-fps-Versprechen: die
Wiedergabe wird durch den letzten empfangenen Frame geglättet, die
Kopfbewegung läuft in der sichtbaren Frequenz. Keine Messung mit
gleichzeitigem LLM-/TTS-Betrieb oder auf dem iPhone. Reproduktion mit
`tools/bench_avatar_3d.py [--view full|portrait] [--frames N]`.

Der Browser erhält je nach Betrieb nur die authentifizierten Bildframes;
anonyme Anfragen liefern HTTP 401. Der Servervideo-Modus bleibt Mateos
bisheriger H.264-Pfad.

**Bewegte Vorschauen reproduzieren** (lokal, mit Pillow und `ffmpeg`):

```bash
OUT="${TMPDIR%/}/opencode"
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
  --python-exit-code 1 --python Avatare/Skripte/avatar_preview_export.py -- \
  --audit-all --out "$OUT/avatar_phase2.json"
.venv/bin/python Avatare/Skripte/avatar_preview_video.py \
  "$OUT/avatar_phase2.json" "$OUT/MATEO-VIEW_Phase2_Koerper.mp4"
.venv/bin/python Avatare/Skripte/avatar_preview_video.py \
  "$OUT/avatar_phase2.json" "$OUT/MATEO-VIEW_Phase2_Interaktion.mp4" --communication
```

Die zwei ersten MP4s zeigen neutrale Figuren aus den tatsächlich bewegten Rigs: **800 × 1280,
30 fps, opak schwarz** wie für den FYD-09-MATEO-VIEW-Zylinder vorgesehen. Die Tanzstudie
verwendet einen synthetischen Takt bei 110 BPM; sie ist keine automatische Musikerkennung.
24 Clips wurden an jedem der sieben Rigs technisch geprüft (`--audit-all`). In den
2.121 exportierten Vorschaubildern der beiden Phase-2-Videos (weiterhin die bisherigen
20 Clips) lag kein geprüftes Gelenk außerhalb der eingeplanten Randreserve.
Die Vorschauen sind **keine** Abnahme von Mesh-Verformung, Haut, Haaren, Lippensynchronisation,
vollständigen Hand- oder Sitzkontakten und optischer Kalibrierung auf echter Hardware.
Der aktive Godot-/Zylinder-Client und die 2D-Mateo-Installation wurden nicht verändert.

### Texturierte Phase-2-Studie mit Jannik

Janniks Videos werden mit gepackten Originaltexturen in Eevee bei **800 × 1280, 30 fps**
gerendert. Die [Jannik-Posen](Skripte/avatar_jannik_pose.py) führen Knie, Fußflächen,
Hände und Finger separat. Der Schneidersitz orientiert sich an der [Sukhasana-Variante
mit Unterstützung unter den Sitzbeinhöckern](https://pmc.ncbi.nlm.nih.gov/articles/PMC3639444/#T2):
Becken leicht erhöht, Hüften geöffnet, ein Fuß vorn und einer eingeschlagen. Im Stuhlshot
laufen die Arme leicht zeitversetzt zum Hinterkopf. Die
[Schulterkorrektur](Skripte/avatar_jannik_shoulder.py) verteilt die Armgewichte über
benachbarte Hautpunkte und glättet die Achselfalte abhängig von der Armhebung.
Die mitgeführte Schlüsselbeinhebung orientiert sich am [Zusammenspiel des
Schultergürtels](https://pmc.ncbi.nlm.nih.gov/articles/PMC2657311/), ohne ein
medizinisches Schultermodell zu beanspruchen. Weiches
Front-, Seiten- und Tiefenlicht macht die Haare und Konturen sichtbar, ohne den Hintergrund aufzuhellen.
Bei den Mocap-Clips folgen die Studiolichter und die Kamera der aufgenommenen
Ortsbewegung anteilig, damit die Figur beim Gehen nicht aus dem Licht läuft.

Der [3D-Groom](Skripte/avatar_jannik_hair.py) ergänzt Achsel-, Arm- und Beinhaare mit
regionaler Dichte, Wuchsrichtung und auslaufender Stärke. Die Wurzeln folgen den
verformten Hautdreiecken, ohne dass Hautdehnung die Fasern proportional verlängert.
Der aktuelle Master erzeugt in der Videofassung **33.120 Fasern** (5.976 Arm, 24.969
Bein, 2.040 Achsel [989 links / 1.051 rechts], 135 Fußrücken) und in der
Standbildfassung mit ausgeglichener Achselverteilung **33.020 Fasern** (je 970 Achsel,
zusammen 1.940; die übrigen 31.080 Fasern bleiben unverändert).
Gesicht, Proportionen, gepackte Originaltexturen, Quell-.dae/.png-Dateien und andere
Avatare bleiben unverändert. Die freigegebenen Farb- und Achselanpassungen sind seit
dem 18.12.2026 dauerhaft in Janniks bestehendem Master gebacken (siehe unten); der
3D-Groom wird weiterhin nur für die Vorschauszene im Speicher erzeugt. Diese
Phase-2-Videos entstanden vor dem Outfitimport.

**Mocap:** Die neue [Übertragung](Skripte/avatar_jannik_mocap.py) behält Janniks
Knochenlängen, wertet die 120-Hz-Aufnahmen auf ihrer ursprünglichen Zeitachse aus, korrigiert Fußkontakte
und überspringt die ergänzte T-Kalibrierpose. Einzelne Finger und Mimik sind nicht
optisch erfasst. Die getanzte Fassung hat bewusst keine künstlich synchronisierte Musik.
Für die Tanzvorschau ist ein Teil der ruhigen Ausgangspose gekürzt; der Bewegungsablauf
selbst wird nicht beschleunigt.

| CMU-Clip | Aufnahme |
|---|---|
| `05_02` | Moderner Tanz mit Drehung |
| `07_01` | Normales Gehen |
| `79_70` | Lachen, Körperbewegung |

The data used in this project was obtained from [mocap.cs.cmu.edu](https://mocap.cs.cmu.edu/).
The database was created with funding from NSF EIA-0196217. Die [CMU-Bedingungen](https://mocap.cs.cmu.edu/faqs.php)
erlauben die Verwendung; kein direkter Weiterverkauf der Motion-Dateien. Verwendet wird
Bruce Hahnes MotionBuilder-BVH-Konvertierung. Die folgenden Downloads holen nur die drei
benötigten Dateien, fest an eine Revision des BVH-Spiegels gebunden:

```bash
OUT="$(mktemp -d "${TMPDIR%/}/opencode/jannik.XXXXXX")"
B=/Applications/Blender.app/Contents/MacOS/Blender
SRC=https://raw.githubusercontent.com/una-dinosauria/cmu-mocap/09a07f54f3bbb58797325f009282d0b2048a2871/data
curl -fLSs "$SRC/005/05_02.bvh" -o "$OUT/05_02.bvh"
curl -fLSs "$SRC/007/07_01.bvh" -o "$OUT/07_01.bvh"
curl -fLSs "$SRC/079/79_70.bvh" -o "$OUT/79_70.bvh"
"$B" -b --factory-startup --disable-autoexec --python-exit-code 1 \
  --python Avatare/Skripte/avatar_textured_preview.py -- \
  --clip sitzstudie --out "$OUT/Sitzposen_Rohschnitt.mp4"
ffmpeg -v error -i "$OUT/Sitzposen_Rohschnitt.mp4" \
  -vf 'scale=780:1248:flags=lanczos,pad=800:1280:10:16' \
  -c:v libx264 -crf 16 -preset fast -movflags +faststart "$OUT/Jannik_Phase2_Sitzposen.mp4"
"$B" -b --factory-startup --disable-autoexec --python-exit-code 1 \
  --python Avatare/Skripte/avatar_textured_preview.py -- \
  --clip dance --mocap "$OUT/05_02.bvh" --mocap-start 1.65 \
  --out "$OUT/Jannik_Phase2_Entspannung_und_Tanz.mp4"
"$B" -b --factory-startup --disable-autoexec --python-exit-code 1 \
  --python Avatare/Skripte/avatar_textured_preview.py -- \
  --clip alltag --mocap "$OUT/07_01.bvh" --mocap "$OUT/79_70.bvh" \
  --out "$OUT/Jannik_Phase2_Alltag.mp4"
.venv/bin/python Avatare/Skripte/avatar_video_audit.py --max-blank 12 "$OUT"/Jannik*.mp4
"$B" -b --factory-startup --disable-autoexec --python-exit-code 1 \
  --python Avatare/Skripte/avatar_jannik_audit.py -- \
  "$OUT/05_02.bvh" "$OUT/07_01.bvh" "$OUT/79_70.bvh"
```

Die fertigen Videos liegen lokal neben Janniks registrierter Basisdatei
(`Dokumente/Electronic Arts/Die Sims 4/Avatare/Jannik Schümann/`), damit sie
einen Neustart überstehen. Sitz- und Tanzvideo behalten ihre bisherigen Dateinamen.
Der Kontakt-Audit prüft ausgewählte Oberflächenpaare aller Frames aus `sitzstudie`;
er ist keine globale Selbstkollisions- oder Geräteabnahme.
Für Mocap misst er zusätzlich die Unterkante der Fußsohlen sowie die größte
Bewegung von Hand- und Fußgelenken zwischen zwei Vorschauframes.
Im lokalen Blender-5.3-Audit hatten die ausgewählten Sitz-Kontaktpaare in 340
Frames keine Dreiecksschnitte. In den Mocap-Clips lag die tiefste geprüfte Sohle
beim Tanz vereinzelt bis zu **4,5 mm** unter der Referenzebene; beim Gehen und
Lachen waren es **0,2 mm** bzw. **0,6 mm**. Die Abweichung der gemessenen Arm-
und Beinknochenlängen blieb unter **0,001 mm**. Das ist keine globale Kollisionsabnahme.

### Übungssequenz mit CMU-Mocap (18.12.2026)

Zusätzlich zu den vier synchronisierten Übungsclips der gemeinsamen Bibliothek
(`yoga_flow`, `calisthenics_flow`, `stretch_flow`, `balance_flow`) wurde eine
bewegte Jannik-Vorschau aus echten CMU-Mocap-Aufnahmen umgesetzt. Vier
Aufnahmefenster werden in der Reihenfolge Yoga, Gymnastik, Dehnung,
Gleichgewicht mit jeweils **1,2 s** überblendet (lokale Pose-Interpolation:
Translation linear, Rotation per Slerp über die bereits retargeteten
Knochenmatrizen). Jede Aufnahme behält innerhalb ihres Fensters ihre
ursprüngliche Zeitachse bei; die Frame-0-T-Kalibrierpose ist ausgeschlossen.
Weil CMU-Aufnahmen unterschiedliche Root-Richtungen haben, dreht
`CMUMotion(face_camera=True)` die gesamte Performance um die Hochachse vor die
Kamera, ohne Haltung oder Tempo zu verändern. Die bestehenden `--clip dance`
und `--clip alltag`-Pfade bleiben unverändert (`face_camera=False`).

| Übung | CMU-Clip | CMU-Katalog | Quellfenster |
|---|---|---|---|
| Yoga | `113_29` | Yoga (Baum-/Einbeinpose mit seitlich ausgestreckten Armen) | 4,50–8,00 s |
| Gymnastik | `14_06` | Kniebeugen/Drehungen/Dehnen (zwei vollständige Kniebeugen) | 8,80–13,30 s |
| Dehnung | `111_32` | Strecken und Gähnen (Überkopf-Dehnung) | 0,02–5,20 s |
| Gleichgewicht | `49_18` | Einbeinstand mit ausgestreckten Armen | 4,00–8,80 s |

Die Auswahl beruht auf einer reinen Skelettanalyse der 16 geladenen BVH-Dateien
(Ruhe-/Aktivitätsphasen, Fußkontakt, Root-Sprünge, Frame-0-T-Pose) und ist keine
visuelle Geräteabnahme. Die 16 Quell-Hashes, die gepinnte Revision
`09a07f54f3bbb58797325f009282d0b2048a2871` und `fetch_cmu(name, verzeichnis)`
stehen in [`avatar_jannik_mocap.py`](Skripte/avatar_jannik_mocap.py). Downloads
gehören nicht ins Repository (temporäres Verzeichnis):

```bash
OUT="$(mktemp -d "${TMPDIR%/}/opencode/jannik.XXXXXX")"
B=/Applications/Blender.app/Contents/MacOS/Blender
SRC=https://raw.githubusercontent.com/una-dinosauria/cmu-mocap/09a07f54f3bbb58797325f009282d0b2048a2871/data
for spec in 113/113_29 014/14_06 111/111_32 049/49_18; do
  curl -fLSs "$SRC/$spec.bvh" -o "$OUT/$(basename "$spec").bvh"
done
"$B" -b --factory-startup --disable-autoexec --python-exit-code 1 \
  --python Avatare/Skripte/avatar_textured_preview.py -- \
  --clip exercise \
  --mocap "$OUT/113_29.bvh" --mocap "$OUT/14_06.bvh" \
  --mocap "$OUT/111_32.bvh" --mocap "$OUT/49_18.bvh" \
  --mocap-trim 4.5:8.0 --mocap-trim 8.8:13.3 \
  --mocap-trim 0.02:5.2 --mocap-trim 4.0:8.8 \
  --mocap-crossfade 1.2 --out "$OUT/Jannik_Uebungen_Mocap_2026-12-18.mp4"
"$B" -b --factory-startup --disable-autoexec --python-exit-code 1 \
  --python Avatare/Skripte/avatar_jannik_audit.py -- --exercises "$OUT"
```

Die Übergänge überblenden nicht nur die Gelenkwinkel, sondern heben die
gesamte Pose bei Bedarf minimal an, damit die Fußsohlen nicht in den Boden
einsinken (rechnerische Sohlenprüfung aus der verschobenen Knochenpose vor
dem Veröffentlichen). Der Audit über alle 431 Frames der 14,37-s-Sequenz maß
eine tiefste Sohle von **−0,1 mm** (Median **0,0 mm**, Maximum **20,8 mm** am
angehobenen Fuß), eine größte Bewegung von Hand- oder Fußgelenk zwischen zwei
30-fps-Frames von **94,2 mm** und eine Abweichung der Arm-/Beinlängen von
höchstens **0,00072 mm**. Die vier reinen Aufnahmefenster ohne Überblendung
hatten eine tiefste Sohle zwischen −0,1 mm und 0,0 mm. Das ist eine technische
Skelett-/Kontaktprüfung, keine globale Selbstkollisions- oder visuelle Abnahme.

Als bewegte Vorschau entstand die lokale Datei

`Jannik_Uebungen_Mocap_2026-12-18.mp4` (800 × 1280, 30 fps, EEVEE, H.264,
431 Frames, 14,37 s, SHA-256 `c334662e…`). Sie liegt neben dem Master im
Jannik-Ordner (`Dokumente/Electronic Arts/Die Sims 4/Avatare/Jannik Schümann/`);
die drei bisherigen Phase-2-Videos blieben byteidentisch. Die Aufnahme ist
**keine** Geräte-/Audioabnahme und ersetzt keine menschliche Sichtprüfung;
Kamera und Licht folgen der Wurzelbewegung wie bei den bestehenden
Mocap-Vorschauen. Eine lokale Bildprüfung des Kontaktbogens und vier
Standbildern (Yoga, Gymnastik, Dehnung, Gleichgewicht) fand keine sichtbaren
Mesh-, Haar- oder Bodenartefakte; Bewegung, Übergänge und Geräteausgabe
wurden dabei nicht beurteilt.

### Dauerhafter Master-Bake (18.12.2026)

Die freigegebenen Farb- und Achselanpassungen sind mit
[`avatar_jannik_master.py`](Skripte/avatar_jannik_master.py) in die bestehende Datei
`JannikSchumann_basis.blend` gebacken (`jannik_master_bake = "2026-12-18-achsel-und-optik"`).
Es wurde keine zweite Modelldatei angelegt; ein erneuter Lauf erkennt den Bake und ändert
die Datei nicht. Die Original-`.dae` sowie Diffuse-/Normal-/Specular-Atlas und die drei
bestehenden Phase-2-Videos blieben byteidentisch. Der Master enthält nun dauerhaft die
neuen Skin-Gewichte, den Modifier `Jannik – Achselfläche über UV-Nähte entspannen`, den
Shape-Key `Jannik – Beckenauflage`, die Achsel-Attribute und das markierte Farbmaterial
`… – colour preview` mit den gepackten Masken `Jannik – diffuse grading mask` und
`Jannik – baked axilla edge mask`. Beim Laden prüft `JannikRig.soften_skin()` den Bake
und verwendet die vorhandenen Daten, statt Gewichte oder Modifier doppelt anzulegen;
`apply_colour()` erkennt das markierte Material und liefert es unverändert zurück.
Der vorherige Masterstand ist unter `tmp/jannik_master_bake/` gesichert (nicht
versioniert; SHA-256 `290be76a…`), der gebackene Stand **vor dem Outfitimport**
hatte SHA-256 `79ff1217…`.

Nach dem Bake geprüfte Messwerte: Der Achsel-Audit (`--dense`) meldete bei 3,9 s links
und rechts **0/213** Kanten über 65° und **0,00°** Split-Normalabweichung; bei 2,2 s
blieben rechts **3/213** Kanten (Maximum 88,50°). Im Intervall 2,2–5,6 s schnitten sich
die geprüften nicht benachbarten Dreiecke nicht; `axilla_mesh_roundtrip_ok` bestätigte
unveränderte Topologie und Knochenposen. Die 27 Avatar-Unit-Tests (inklusive neuer Tests für Übungsabläufe, Übergänge
und Mocap-Quellen; die drei Mocap-Modultests werden mit Blender-Python
ausgeführt) sowie der
Jannik-Kontakt-Audit (`--still-finish`, inklusive 1.940 Achselfasern) liefen auf dem
gebackenen Master erneut fehlerfrei.

#### Standbildfassung – getrennt von den Videos

Im Schneidersitz ist der linke Vorfuß unter den rechten Unterschenkel gerückt.
Ein Teil der axialen Drehung liegt im linken Unterschenkel statt im Sprunggelenk.
Im Blender-5.3-Audit mit `--still-finish` lag der tiefste Punkt des linken Fußes
1,0 mm über der Matte; die drei geprüften Flächenpaare schnitten sich in keinem
der 117 Sitzframes. Das ist keine globale Kollisionsprüfung.
Die Achselfasern sitzen auf Dreiecken der verformten Haut und richten sich mit
den interpolierten Hautnormalen aus. Am Rand werden die Fasern kürzer und feiner.
Für die Armlift-Standbilder wird die Verteilung pro anatomischer Teilzone
zwischen den Seiten abgeglichen, ohne einzelne Strähnen zu spiegeln. An
sieben Zeitpunkten hatte keine der 1.940 Wurzeln (970 pro Achsel) mehr als
0,00013 mm gemessenen Abstand zu ihrem Ankerpunkt. Die 5.976 Arm-, 24.969
Bein- und 135 Fußrückenfasern bleiben unverändert.
Die [Farbkorrektur](Skripte/avatar_jannik_colour.py) ist als Material-Overlay mit
gepackten Masken dauerhaft in Janniks Master gebacken und wird beim Laden idempotent
wiederverwendet. Separate Atlasmasken erzeugen einen stärker gebräunten Teint und
stimmen Kopfhaar, Brauen und gemalte Körperhaare auf warmes Dunkelbraun ab; die
3D-Fasern verwenden dieselbe Farbrichtung. Eine separate Iris-Maske vertieft das Blau,
ohne Pupillen, Augenweiß oder aufgemalte Lichtreflexe umzufärben. Alpha, Normal- und
Original-Diffusatlas bleiben unverändert. Gesichtsform, Frisur und Videovorschauen
bleiben unverändert.

Standbilder lassen sich mit `avatar_textured_preview.py` reproduzieren:

| Prüfansicht | Argumente nach `--` |
|---|---|
| Schneidersitz | `--clip crossleg --still 1.7 --detail schneidersitz` |
| Linker Fuß, Nahaufnahme | `--clip crossleg --still 1.7 --detail fusskontakt` |
| Achseln und Oberarme | `--clip arms --still 3.9 --detail achseln` |
| Achselform ohne Achselfasern | `--clip arms --still 3.9 --detail achseln --no-axilla-hair` |
| Beine und Fußrücken | `--clip dance --still .6 --detail haare` |
| Porträt | `--clip dance --still .6 --detail portrait` |
| Iris, Nahaufnahme | `--clip dance --still .6 --detail iris` |

Jeweils `--out <neue-datei>.png` ergänzen. `--original-colour` zeigt zum Vergleich
die unveränderten Atlasfarben unter identischem Licht. Ohne `--still` bleibt der
bisherige Videopfad aktiv; die drei bisherigen Phase-2-Videos wurden nicht neu
gerendert.

Für die Armlift-Standbilder werden die Skin-Gewichte rund um die Achselfalte
lokal neu verteilt. Eine zweite, vom Armwinkel gesteuerte Glättung entspannt
die Faltenspitze. Die Normalen an deckungsgleichen UV-Duplikaten und die
Hautfarbe werden an der Naht aus der Nachbarschaft interpoliert; nur direkt
in der Falte werden Normalmap und Glanz geglättet. Der gepackte Atlas,
Flächenindizes und Knochenposen bleiben unverändert.

Die verformte Haut lässt sich unabhängig von Material und Groom prüfen:

```bash
B=/Applications/Blender.app/Contents/MacOS/Blender
"$B" -b --factory-startup --disable-autoexec --python-exit-code 1 \
  --python Avatare/Skripte/avatar_jannik_axilla_audit.py -- --compare --dense
```

In Blender 5.3 wurden alle 223 Frames des Armlifts verglichen. Bei 2,5 s und
3,9 s blieben in der geprüften Achselzone alle Kantenwinkel unter 65°; bei
2,2 s blieben in der tieferen rechten Falte drei größere Winkel. Die
Normalen an den geprüften UV-Duplikaten stimmten in allen drei Prüfposen
überein. Im Intervall 2,2–5,6 s schnitten sich die geprüften nicht
benachbarten Dreiecke nicht. Vorbestehende Schnitte in der geschlossenen Falte
bei gesenkten Armen sind nicht Gegenstand der Korrektur. Das ersetzt keine
globale Selbstkollisions- oder Animationsabnahme.

Für die Prüfung der unveränderten gemeinsamen Rig-Studie:

```bash
B=/Applications/Blender.app/Contents/MacOS/Blender
"$B" -b --factory-startup --disable-autoexec --python-exit-code 1 \
  --python Avatare/Skripte/avatar_textured_audit.py
```

Für den früheren, gemeinsamen Stand wurden drei Ablaufstudien auf den ausgewerteten Meshes aller sieben Avatare
mit 15 Stichproben pro Sekunde geprüft (2.380 Stichproben insgesamt). Kein Mesh wurde
im geplanten Bildausschnitt angeschnitten; die Master blieben byteidentisch. Ein Schneidersitz-Standbild wurde
für jeden Avatar gesichtet. Die Messung ersetzt keine visuelle Abnahme jedes Clips:
In tiefen Sitzstellungen bleibt lokale
Hautdehnung sichtbar, stärker bei Johnny. Vollständiger Hand- und Sitzkontakt,
Gerätebild und Performance auf dem echten FYD-09 bleiben offen.

## Weitere Avatare vorbereiten

`Avatare/_Vorlage/` enthält die leere Ordnerstruktur (`Modell/`, `Quellen/`, `Texturen/`,
`Outfits/`, `Vorschauen/`, `Skripte/`) mit `.gitkeep`-Platzhaltern. Für einen neuen Avatar den
Ordner `_Vorlage` nach `Avatare/<Name>/` kopieren (ohne `_Vorlage` selbst zu verändern), Quellen
unverändert ablegen und im Avatar-README dokumentieren.

## Abgrenzung

- Der bisherige funktionierende 2D-Mateo (`mateo-view/`, Godot/Web/App) bleibt unabhängig und
  unverändert erhalten.
- Verworfene 3D-Versuche (Kiven, PMX, Beautiful Man) wurden entfernt; es gibt keine gemeinsamen
  Modell- oder Textur-Duplikate.

## WebGL-GLB-Export und Retargeting (19.12.2026)

- [`export_avatar3d_glb.py`](Skripte/export_avatar3d_glb.py) exportiert die vorhandenen Master-Outfits
  (`alltag`, `sport`, `nude`) headless als `assets/avatar3d/<avatar>_<outfit>.glb`, ohne Master zu
  speichern oder zu kopieren. Getestet: `blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python Avatare/Skripte/export_avatar3d_glb.py -- --avatar mark_phillips --slot alltag --out-dir <tmp>` → 6,6 MB GLB. Neue Sims-4-DAE-Varianten werden zuerst mit [`avatar_import_outfits.py`](Skripte/avatar_import_outfits.py) in den Master importiert (`Outfits/<Slot>/`) und danach mit `--slot` und optional `--outfit-id` exportiert; der Client-Katalog (`outfits_by_avatar`) erkennt neue GLBs automatisch, der Privatmodus schützt weiterhin `nude`.
- Die sieben Avatare teilen Bonennamen, aber nicht überall die Ruheorientierungen der Knochen (z. B. Johnny/Mateo Busch). `web/static/avatar3d.js` enthält deshalb die Jannik-Ruhedaten und retargetet die gebackenen Animationen beim Laden pro Avatar (Welt-Rest-Delta für Rotationen, targetspezifische Translationen); Skalen-/Quelltranslationen werden nicht blind übernommen. Die animierten GLBs selbst und alle Master bleiben unverändert.

## Stand v44 (19.12.2026): 3D-Achselhaare, Original-Look, Jannik-Gesäß, Matthias

- **Achselhaare:** Alle acht Master enthalten je Outfit eigene skinned 3D-Achselhaare
  (`avatar_axilla_hair3d.py`, 32 Vertices/56 Dreiecke je Locke, drei matte Brauntöne). Locken gesamt
  je GLB: Mark Phillips 960, Colten DeRozen 920, Anton Drieger 840, Jannik Schumann 940,
  Ian Francis 980, Johnny Schwarz 800, Mateo Busch 880, Matthias Schweighöfer 760. **23/24**
  Avatar-GLBs (Alltag/Sport/Nude) tragen die Haare; bei Matthias’ Alltag bedeckt das T-Shirt die
  Achsel vollständig (0 Locken). `avatar_body_hair.py` färbt die bemalten Armhaare passend zu den
  Profilen. Sichtprüfung: 8 Avatare × 3 Outfits × 3 Armhaltungen × Front/links/rechts im produktiven
  WebGL-Client (siehe `docs/TESTBERICHT.md`).
- **Original-Basismodell:** Acht zusätzliche `<avatar>_basis.glb` wurden aus dem vorhandenen
  versteckten Basis-Mesh exportiert (keine neuen Master/Modellkopien). Der Look heißt in der UI
  **„Original“**, ist `private_only` und wird nur im Privatmodus ausgeliefert (ohne: HTTP 403; nach
  Ausschalten sofort Rückfall auf Alltag). Jannik nutzt das originale `JannikSchumann_Material_001`,
  Matthias die ungekleidete Textur ohne gemalte schwarze Badehosen.
- **Jannik Schumann:** `avatar_jannik_glute.py` überträgt Gesäßgewichte weich auf `b__Pelvis__`,
  formt/glättet die Gesäßgeometrie in allen drei Varianten und retuschiert die Nude-Textur
  (`jannik_butt_fix=v1`). Geprüft in `stand`, `private_13`/`private_20` über mehrere Zeitpunkte.
- **Matthias Schweighöfer:** `avatar_matthias_skin.py` korrigiert die überbelichtete Nude-Haut
  (nur Hauttexel) und ergänzt natürliche Brust-/Beinbehaarung; `avatar_matthias_penis.py` bindet
  Janniks Anatomie-Mesh mit 8 Hilfsknochen (Rig 165 → 173), Gewichten, eigener Textur und Material
  nahtlos an (Nude/Private; Basis bleibt unverändert original).
- **Vorschauen:** Die 17 veralteten Porträt-/Ganzkörper-/Sport-Vorschauen wurden durch neue, im
  produktiven WebGL-Client gerenderte PNGs ersetzt (1200×1800 bzw. 1400×1600). Je Avatar kam eine
  öffentliche Übersicht `<name>_axilla.png` (1080×1728, Sport, drei Armhaltungen × Front/links/rechts)
  hinzu – bei Mark Phillips und Matthias Schweighöfer unter `Avatare/.../Vorschauen/`, bei den
  übrigen sechs lokal in ihren bestehenden Quellordnern. Keine Nude-/Privatbilder in Vorschauen.

## Korrektur v45 (19.12.2026): anatomische Achseln, Beinbehaarung, Basis-Penis

- **Achselhaare anatomisch:** Das Wachstumsfeld von `avatar_axilla_hair3d.py` nutzt jetzt das
  Schultergelenk `S` als Anker (`z_cap = S.z − 0,023`, Zentrum `cy = S.y − 0,040`, `cz = S.z − 0,075`);
  alle Lockenwurzeln liegen unterhalb des Schultergelenks in der lateralen Torsowand/Achselhöhle.
  Bei gesenkten Armen keine Büschel auf der Schulter, bei erhobenen Armen mittig in der Achselhöhle
  (8 Avatare × 3 Outfits × 3 Armhaltungen × Front/links/rechts = 216 Aufnahmen lokal und produktiv
  gesichtet, 0 Page-Errors/Modell-Mismatches). Johnny Schwarz’ Sport-Mesh erreicht wieder 800 Locken;
  alle übrigen Lockenzahlen und 23/24 Haar-GLBs bleiben unverändert.
- **Dichtere Beinbehaarung für Jannik Schümann und Matthias Schweighöfer:**
  `avatar_matthias_skin.py` projiziert feine, leicht gekrümmte Beinhaare (4–15 mm, Farbvariation um
  die avatareigene Haarfarbe) gleichmäßig über Oberschenkel, Knie, Schienbeine und Waden – in allen
  Outfit-Atlanten und über die finale Nude-Textur auch im Basis-Look. Strenge Hautmaske + Abgleich
  mit dem Nude-Referenzatlas verhindern Haare auf Kleidung (auch khaki/beige Shorts); geprüft im
  Stehen, Sitzen, in Bewegung und in Front-/Rück-/Seiten-Closeups.
- **Matthias-Basis mit Penis:** Der versteckte Basiskörper erhält dasselbe Jannik-Mesh samt Gewichten
  und Material `MatthiasSchweighofer_penis` wie Nude (`avatar_matthias_penis.py`, 2.310 Vertices/
  4.348 Dreiecke, 173 Knochen). `jannik_schumann_basis.glb` nutzt weiter das originale Material, aber
  die fertige Nude-Hauttextur (inkl. Beinhaar-Verdichtung). Basis-Geometrien bleiben sonst unverändert.
- **Vorschauen:** Alle 17 Porträt-/Ganzkörper-/Sport-Vorschauen sowie die 8 `<name>_axilla.png`-Sheets
  wurden erneut aus dem produktiven WebGL-Client (Build `mateo-v45`) ersetzt; gleiche Ablage, keine
  Nude-/Privatbilder in Vorschauen/Staging.

## Korrektur v46 (19.12.2026): Falzgrund-Achselflaum, weicher Bein-Auslauf, QC-PASS

- **Achselflaum (`avatar_axilla_hair3d.py`):** Das Wachstumsoval wird direkt aus den nach innen/unten
  gerichteten konkaven Hautknoten der Achselfalte bestimmt (`node_normals[:, 2] < -0,45`,
  Mischgewicht 0,28–0,68, Spine-Anteil < 0,28); vordere Oberarmfläche und Spine-dominierte
  Brustwandknoten sind ausgeschlossen. Kontinuierliche Auswertung auf Dreiecken, Radien
  0,020/0,018/0,018 m, weicher Rand, kürzere/lateral gekräuselte Locken (24 Vertices/40 Dreiecke).
  Finale Locken je GLB: Mark 1.240, Colten 1.160, Anton 1.080, Jannik 1.200, Ian 1.240
  (Alltag 992), Johnny 1.040 (Sport 1.030), Mateo 1.160, Matthias 1.040 (Alltag 0). 23/24 GLBs.
- **Beine (`avatar_matthias_skin.py`, `avatar_leg_hair3d.py`):** breiter oberer Dichte-Fade
  `smooth(0.760, 0.895, z)` und neu erzeugte Textur-/3D-Stammhaare; finale 3D-Vertices:
  Jannik 28.680 (Basis)/15.528 (Alltag)/27.480 (Sport)/29.148 (Nude), Matthias 30.324/17.496/
  29.472/30.324. Harte obere Oberschenkelkante beseitigt, Kleidung sauber.
- **Unabhängige visuelle QC:** Zwischenstand FAIL (Achseln auf Oberarm, Matthias-Kante) →
  Nacharbeit → finale Prüfung **PASS** für Achseln gesenkt/erhoben und Beine beider Avatare.
- **Build/Deployment:** `mateo-v46` (`app.js?v=45`, übrige Query-Versionen unverändert), 49 Dateien
  per SHA-256-Manifest auf Spooky ausgerollt (Backup `C:\Temp\backup-v46-vor-rollout`), Dienst
  **Running**, 216 produktive WebGL-Aufnahmen (0 Fehler), SW-Caches `mateo-v46`, Privatmodus-Gate
  und 10 bestehende Geräte unverändert. Details in `docs/TESTBERICHT.md`.
- **Vorschauen:** 17 Porträt-/Ganzkörper-/Sport-Bilder und 8 Axilla-Übersichten aus dem
  produktiven v46-Client ersetzt; keine Nude-/Privatbilder in Vorschauen/Staging.

## Szenen-Assets v47: Fitnessstudio & Badezimmer (19.12.2026)

- `Skripte/avatar_scene_assets.py` erzeugt lokal `web/static/avatar3d/animations_scenes.glb`
  (6 Clips: 3 aus `[RASCGAL] WORKOUT Animation Pack`, 3 kompatible aus
  `DS_GETREADYANIMATIONPACK`) und `web/static/avatar3d/scenes/` (8 Original-Texturen aus
  `SYB_Crossfit_reborn`/`SYB_Mozaic_Set`, inkl. `manifest.json` mit Paket-Hashes und Diagnosen).
- **Fehlende Inhalte:** Im Paket `SYB_Crossfit_reborn` gibt es **kein Crosstrainer-Paket**
  (vorhanden: Treadmill, Rower, Bike_Erg, Benchpress_rack, Pullup_bar, Hanteln, Kettlebells,
  Medball, Box_jump u. a.); Crosstrainer-Geometrie/-Animation/-Mechanik fehlen vollständig und
  werden nicht erfunden. Vom `DS_GETREADYANIMATIONPACK` sind 6 CLIP-Ressourcen enthalten, davon
  werden **3** wegen `CLIP passt nicht zum humanoiden Rig` abgelehnt (in `manifest.json` unter
  `diagnostics.getready_rejected` gelistet).
- **Rasierer:** `iyaS_TS4RazorAcc_BraceletRightUNI` enthält 4 GEOM-/4 RLES-Texturen (keine DDS);
  die WebGL-Szene koppelt einen kompakten prozeduralen Rasierer an die rechte Hand, ohne
  Avatar-Master, Basis-GLB oder Körperbehaarung zu ändern.
- **Wasser/Dampf/Audio:** nicht in den Quellpaketen enthalten; prozedural im Client
  (`web/static/avatar3d.js`: Partikel, Dampf, Schaum, Wellen, WebAudio-Duschrauschen).
- **Reproduktion:** `.venv/bin/python Avatare/Skripte/avatar_scene_assets.py` (benötigt die
  freigegebenen lokalen Sims-4-Pakete unter dem lokalen Electronic-Arts-Ordner; schreibt nur die
  genannten Laufzeitdateien, keine Pakete/Master/GLBs).

## Armkorrektur v48-arms (19.12.2026)

`Skripte/avatar_arm_finish.py` formt die Armkonturen an den individuellen Rigs und speichert beidseitige Beugekorrekturen (`ArmFlex_L`/`ArmFlex_R`); Details und Reproduktion in `docs/CHATXPR_ARMANATOMIE.md`. `avatar_body_hair.py` erhält zusätzlich die Oberarm-Texturen/Retention (`docs/CHATXPR_AVATAR_V47.md`), `export_avatar3d_glb.py` exportiert die 32 GLBs mit Morphzielen und die 8 lokalen Master liegen unter `Avatare/Master` bzw. `Mark_Phillips/Modell` (nicht versioniert).

## Nachtauftrag v50 (19.12.2026)

Alle acht Avatare erhalten in `avatar_matthias_skin.py` einen warmen, gebräunten Hautton (nur Hauttexel) und 80.000–90.000 Bein-Striche/m²; `avatar_leg_hair3d.py` erzeugt individuelle skinned 3D-Beinhaare (8.600–9.900 Dichte, eigene Farbe/Flow je Avatar) in allen vier Looks (32/32 GLBs, 35.376–66.108 Vertices). Ältere Angaben oben zu nur Jannik/Matthias bzw. alten Dichten sind damit überholt. `avatar_animation_library.py` importiert 188 neue Clips als eigene `animations_library.glb`; Katalog 316 Aktivitäten (275 öffentlich/41 privat). Badezimmer/Dusche nutzt für alle Avatare ausschließlich `basis` (Client/Server, Restore beim Verlassen). Matthias Basispenis verwendet Janniks Basis-Insel (2186 Vertices, 100 % Becken). Details in `docs/TESTBERICHT.md`.

## Korrektur v51 (20.12.2026): Übernahme in alle Looks/Szenen und neue Szenen

- **Basis-Look optimiert:** `export_avatar3d_glb.py` verwendet für alle acht Avatare auf dem Basis-Körper denselben fertigen Nude-Hautatlas (warme Hauttönung, Arm-/Brust-/Achselhaare, verdichtete Beinbehaarung); die 3D-Achsel-/Bein-Haarmeshes bleiben erhalten. Geprüft: alle 8 `*_basis.glb` sind im Basistextur-Bytebild identisch zu `*_nude.glb`; 31/32 GLBs haben 3D-Achselhaare (Matthias Alltag ist ein T-Shirt-Look, die Achsel ist vollständig bedeckt). Alle 32 GLBs enthalten 3D-Beinhaare und matte Hautmaterialien.
- **Neue Szenen/Effekte automatisch:** `web/static/avatar3d/activities.json` enthält die autoritativen Listen `scenes` und `effects`; `app/jannik.py`, `app/orchestrator.py` und `web/static/app.js` lesen sie dynamisch (keine hartkodierte Szenen-Whitelist mehr im Client/Server). Neue Szenenclips werden über `web/static/avatar3d/scenes/manifest.json` (mit Dauer) in `jannik.scene_clips()` erkannt; `avatar_scene_assets.py` schreibt die Dauer mit. Eine neu importierte Szene wird registriert, indem sie in `scenes`/`effects` und im Client (`_buildScenes`/`addGroup`) ergänzt wird – Server, UI-Karten und Kontextprüfung ziehen automatisch nach.
- **Neue Outfits automatisch:** `export_avatar3d_glb.py --slot all` exportiert alle im Master vorhandenen Varianten; `avatar_universal_finish.py`, `avatar_axilla_hair3d.py`, `avatar_leg_hair3d.py`, `avatar_body_hair.py` und `avatar_matthias_skin.py` entdecken vorhandene Outfit-Slots/GLBs dynamisch und wenden Haut-/Haar-/Gewichtsoptimierungen auch auf neu importierte Varianten an.

## Mark-Korrektur v52 (20.12.2026)

Marks Eichel-/Penisbereich ist in der Nude-Textur und in den 3D-Beinhaaren frei von Haarsträhnen (Genital-Ausschluss in `avatar_matthias_skin.py`/`avatar_leg_hair3d.py`); die Beinhaut wurde an den Oberkörper angeglichen (Profil Mark-Beinhaare `(97, 72, 52)`, 3D-Material linear ×3), der Alltag-Short besitzt eine geschwungene, gerippte Waistband-Kante mit Kontaktschatten. Basis nutzt den bereinigten Nude-Atlas; alle vier Mark-GLBs neu exportiert. Tests: `tests/test_mark_corrections.py`. Deployment auf Spooky mit Build `mateo-v52` nach Freigabe von Marco am 20.12.2026 erfolgt.
