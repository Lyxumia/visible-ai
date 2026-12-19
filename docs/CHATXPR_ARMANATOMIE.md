# Armanatomie · mateo-v48-arms · 19.12.2026

Branch `codex/avatar-korrektur`. Ausgangsstand `0abe338a111ecc9fd96151071869fb922b6ec8db`. Geprüfter Code `e6275823b1aeb35553a9eba82eec6c8f6e84b527`.

## Dauerhafte Master und Export

Die acht bearbeiteten Master liegen im lokalen, von Git ausgeschlossenen Ordner `Avatare/Lokal/mateo-v48-arms/masters`. Jeder enthält die Basis und drei Outfitmeshes. Die ursprünglichen Quelldateien bleiben unverändert. Ohne Angabe des Masterverzeichnisses verwendet der Exporter weiterhin die bestehende Registry. Für einen Folgeexport aus den bearbeiteten Mastern im Projektverzeichnis ausführen:

```sh
export VISIBLE_DATA="$(mktemp -d)"
root=Avatare/Lokal/mateo-v48-arms
blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
  --python Avatare/Skripte/export_avatar3d_glb.py -- \
  --master-dir "$root/masters" --slot all --out-dir "$PWD/tmp/arm-reexport"
ARM_EXPORTS=tmp/arm-reexport ARM_REFERENCE=tmp/arm-final/glb python3 -m unittest tests.test_arm_exports
node tests/test_arm_flex.js
```

Der Referenzordner enthält den vorherigen Armhaarstand. `ARM_REFERENCE` ist optional. Ein frischer Checkout enthält keine lokalen Modelle. Bei einer Sicherung die lokalen Dateien getrennt vom Quellcode aufbewahren. Die Korrektur aus `avatar_arm_finish.py` nur einmal auf unveränderte Kopien des Ausgangsstands anwenden. Ein erneuter GLB-Export benötigt diesen Schritt nicht.

## Ausführung

Der Armverlauf wird an Schulter-, Ellenbogen- und Handknochen gemessen. Die relativen Korrekturen sind pro Avatar unterschiedlich und hängen vom lokalen Querschnitt ab. Lange Kanten werden nur im Armfeld unterteilt. Die verfeinerten Flächen übernehmen die UV-Koordinaten und Gewichte. Die Achselfalte ist ausgespart. Ein globales Neuschreiben der Normalen wurde nach Abweichungen an der Gesichtsschattierung verworfen.

Die zwei Formschlüssel `ArmFlex_L` und `ArmFlex_R` reagieren in Blender auf den Schulter-Hand-Abstand. Der WebGL-Client berechnet nach dem Abspielen der vorhandenen Clips denselben Beugeparameter aus den Gelenkpositionen. Die Blender-Treiber selbst sind kein Bestandteil des glTF-Formats. Andere Viewer benötigen für dieselbe automatische Reaktion eine entsprechende Ansteuerung. Janniks vorhandener Formschlüssel für die Beckenauflage bleibt im Master. Der GLB-Export filtert fremde Schlüssel nur in der geladenen Exportkopie.

## Lokale Prüfung

- Blender 5.3.0 unter macOS arm64. Beide Seiten der acht Rigs mit 0, 0,5, 1, 1,4, 1,9 und erneut 0 rad geprüft. Alle vier Varianten folgen und kehren auf null zurück. Alle 32 GLBs waren beim erneuten Öffnen und Exportieren der gespeicherten Master bytegleich mit dem ersten Export.
- Vergleich der GLBs mit dem vorherigen Stand. Gleich gebliebene Texturbilder, 3D-Haarpuffer, Gelenknamen und inverse Bindematrizen. Die geprüften Gesichtspunkte, UV-Koordinaten und Ausgangsnormalen stimmen überein. Positionen der Beugekorrekturen sind auf den jeweiligen Arm begrenzt.
- Lokales WebKit mit Three.js. Sport in Ruhe und bei `greet` mit 30 Zeitschritten je Modell und vier Bildpaaren aus dem Clip. Zusätzlich alle 32 Varianten in Ruhe und bei `stretch_flow` mit 30 Zeitschritten. Die Vergleichskamera richtet sich am Arm aus. Lokale unabhängige Blender- und Bildprüfung. Bei Mark sind die Unterschiede in der Beugung dezent.
- 56 Python-Tests einschließlich Modellvertrag, Auslieferung, Katalog, Armbehaarung und bestehender Regressionen. JavaScript-Tests für Armbeugung, Cache und Bewegungssteuerung bestanden. Isolierter FastAPI-Testclient mit Testrolle lieferte 32 von 32 GLBs bytegleich aus.
- Die Korrekturen sind gesteuerte Formänderungen, keine Gewebesimulation. Der vorhandene flache Übergang an einzelnen Kleidungskanten und die bereits zuvor sichtbare schmale Naht an Coltens Rumpf wurden außerhalb des Armfelds belassen. Keine Prüfung sämtlicher Extremposen, keine Geräte- oder Leistungsabnahme am iPhone, kein Deployment.
