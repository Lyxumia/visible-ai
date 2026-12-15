# Assets – lokal gehaltene Medien und Modelle

Die Laufzeit-Assets sind aus Sicherheits-, Größen- und Datenschutzgründen **nicht** im Git-Repository, sondern nur lokal auf dem Entwicklungs-Mac vorhanden:

| Pfad | Inhalt | Grund |
|---|---|---|
| `assets/avatar/` | Roh- und Zwischenbilder der Avatar-Generierung, `mateo_v2/face_master.png`, Varianten | Große Binärdateien, teils interne Zwischenstände |
| `assets/voices/` | Piper-Modelle (`*.onnx`), Qwen-Referenzstimmen (`ref_de.wav`, `ref_es.wav`) | Große KI-Modelle und Stimmprofile |
| `assets/rig_mateo/` | Rohclips, Frames, Audio für den Rig-Bau | Große redundante Renderings |
| `assets/rig/<perspektive>/clips`, `audio`, `frames`, `analysis*.json` | Rig-Zwischenstände | Große Render-/Analyseartefakte |
| `web/static/avatar/outfits/` | generierte Outfit-Vorschaubilder | Laufzeit-/V5-Artefakte, nicht Quellcode |

**Im Repository enthalten** sind nur die kleinen Laufzeit-Atlanten (`assets/rig/atlas/`, `assets/rig/{upper,seated,standing,leaning,side}/` mit `atlas.json` und WebP-Sprites), die Web-Quellen unter `web/` inklusive der benötigten Laufzeitkopien unter `web/static/` (ohne `avatar/outfits/`) sowie die fünf freigegebenen Haltungs-Referenzbilder `web/static/avatar/mateo-{standing,seated,upper,leaning,side}.jpg` und das Laufzeitbild `mateo.jpg`.

Die Referenz- und Laufzeitbilder werden nicht neu generiert. Das freigegebene Mastergesicht liegt lokal unter `assets/avatar/mateo_v2/face_master.png`; für den ChatXPR-Export wird es separat als `MATEO_Referenz.png` bereitgestellt.

Hinweis für Windows-Staging: `deploy/windows/stage-to-spooky.sh` erwartet die lokalen Asset- und Modellpfade auf dem Entwicklungs-Mac. Das Windows-Paket wird weiterhin lokal geschnürt; im Repository liegen nur die Skripte. `deploy/windows/bin/WinSW-x64.exe` (v2.15.0, SHA256 `224bc2a25e9a7897cd465fa77e1e042d8fe317e48ab45c6f8ae1f15452f8f99a`) wird vom Installer bei Bedarf vom offiziellen Release nachgeladen und geprüft.
