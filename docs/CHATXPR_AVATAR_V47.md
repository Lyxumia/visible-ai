# Körperbehaarung und Auslieferung · 19.12.2026

Branch `codex/avatar-korrektur` ab `mateo-v46` (`4086b87dfc3f010bb026a939441c1a71d3404452`).
Geprüfter Code `6a59aed0ad6851799a99940b3dd0bd8ef4b28dbe`. Lokaler Build `mateo-v47-hair`.

## Befund

* In v46 hatten 23 von 32 lokalen GLBs Achselhaare. Alle acht Basisdateien fehlten im Generator und im Standardexport. Matthias trägt im Alltag ein geschlossenes T-Shirt. Dieser Bereich bleibt frei.
* Auf der negativen X-Seite war die obere Schranke für die Achselmulde negativ, obwohl der Vergleichswert durch Multiplikation mit dem Seitenvorzeichen positiv war. Das erzwang den Ersatzpunkt. Auch bei vorhandenen Haaren lag der helle Fleck im Sportvergleich zu weit am Oberarm. Der neue Selektor verwendet dieselbe Bezugsrichtung auf beiden Seiten, verankert die Wurzeln an der angrenzenden Falte und verwirft nach innen gerichtete Oberarmflächen. Die vorhandenen Hautatlanten bleiben beim reinen Geometrieaufbau erhalten.
* `app/main.py` liest über `config.ASSETS_DIR` aus `assets/avatar3d/<avatar>_<outfit>.glb`. Die statischen GLBs unter `web/static/avatar3d` enthalten Bewegungen. Die Galerie prüft zusätzlich die registrierten Master. Eine Änderung am Master allein erneuert keine Modellantwort.
* Der Service Worker lässt API-Anfragen durch. v46 erlaubte eine Stunde HTTP-Cache und behielt vorgeladene GLBs im Tab. Der Build-Schlüssel änderte sich bei erneutem Export unter v46 nicht. Die neue Fassung verwendet neue Skript- und Build-URLs, HTTP no-store für Modelle und höchstens vier Modellpuffer im Tab. Ein offener Tab kann bis zum Buildwechsel weiterhin seinen Arbeitsspeicher nutzen. Bei jeder Veröffentlichung neuer Assets den Build gemeinsam mit der Web-Shell aktualisieren.
* Kein Nachweis eines konkreten Cachetreffers oder eines anderen Serverpfades auf den betroffenen Geräten. Keine Produktionsanmeldung, kein Deployment, keine Abnahme am physischen iPhone. Die lokalen Vorher-Dateien sind kein Mitschnitt der produktiven Sitzung.

## Messung

Blender 5.3.0, macOS arm64, Playwright WebKit 27.2. Anzahl skinnbarer 3D-Beinhaare aus der Summe der POSITION-Elemente je LegHair-Mesh geteilt durch zwölf.

| Avatar | Basis | Alltag | Sport | Nude |
|---|---:|---:|---:|---:|
| Jannik | 2390 → 5378 | 1294 → 2910 | 2290 → 5152 | 2429 → 5466 |
| Matthias | 2527 → 5687 | 1458 → 3281 | 2456 → 5509 | 2527 → 5687 |

31 von 32 GLBs enthalten beidseitige Achselhaare. Bei allen 32 sind die Bilddaten und Positionspuffer der übrigen Meshes bytegleich mit v46. Der lokale FastAPI-Testclient lieferte für alle 32 Dateien dieselben Bytes wie der Export. Authentifizierung simuliert, 401 ohne Rolle und 403 für gesperrte private Varianten geprüft. Kein Last- oder FPS-Test auf Mobilgeräten.

## Wiederholung

Nur mit isolierten Kopien der acht Master und den passenden Hautmasken arbeiten. Die Generatoren schreiben bei `--write` die registrierten Master. Mark hat in der Registry einen eigenen relativen Projektpfad. Für diesen Lauf wurden alle acht Registry-Einträge im Blender-Prozess auf Kopien in `tmp/masters` gelegt. Hautmasken aus den Originaltexturen mit `avatar_body_hair.skin_mask`, Beinmasken mit `avatar_matthias_skin.strict_skin_mask` und maximal 24 RGB-Stufen Abweichung zur jeweiligen Hautreferenz. Bestehende Texturen beibehalten, Achselgenerator ohne `--textures-dir`, dann Beingenerator und Export aller vier Slots. Der lokale Ausgabepfad ist `tmp/release`.

Für die Tests die GLBs am erwarteten Assetpfad, die drei Animationsdateien und die Master im isolierten Arbeitsbereich bereitstellen. Modelle und Bilder bleiben außerhalb der Versionsverwaltung.

```sh
export VISIBLE_DATA="$(mktemp -d)"
export VISIBLE_AVATAR_DIR="$PWD/tmp/masters"
python -m unittest tests.test_avatar_delivery tests.test_avatar_catalog tests.test_jannik_live tests.test_v5_features tests.test_lip_sync tests.test_wake_v4 tests.test_tailscale_tls tests.test_perspective_rig
node tests/test_avatar_cache.js
node tests/test_jannik_director.js
python tools/compare_avatar_hair.py tmp/before tmp/release tmp/replay
```

54 Python-Tests und beide Node-Prüfungen bestanden. 64 reproduzierte WebKit-Ausschnitte mit identischen RGB-Werten im zweiten Lauf. Der Vergleich benutzt den lokalen Three.js-Client mit festen Detailkameras, ruhender Ausgangspose und beidseitig um 0,91 rad angehobenen Oberarmen. Keine laufenden Animationen. Acht Sportmodelle, beide Achseln sowie Unterschenkelausschnitte aller acht Beinvarianten. Die unabhängige lokale Bildprüfung sah eine verbesserte Platzierung, aber teilweise ungleichmäßige Konturen. Die stilisierten Locken bleiben in starker Vergrößerung erkennbar. Ein direkter Vergleich aus normaler Bedienentfernung auf dem iPhone steht aus.

Ein separater Compile-Durchlauf über sämtliche Avatar-Hilfsskripte meldete einen bestehenden Syntaxfehler in `avatar_jannik_normals.py`, Zeile 59. Dieses Skript gehört nicht zum ausgeführten Exportpfad und blieb unverändert.

## Feinjustierung der Oberarme · 19.12.2026

Ausgangsstand auf `codex/avatar-korrektur` war `54e41f4bce1e1b8ed481386e046b4962898e8a38`. Die Lage eines Strichs entlang der Schulter-Ellenbogen-Achse steuert seine Ausdünnung. Die Deckkraft steigt am Schulteransatz weich an. Eine separate Zufallsfolge erhält die bisherige Strichverteilung am Unterarm. Der Modus `--preserve-v47` rekonstruiert die alten Striche aus den Originaltexturen und prüft vor jeder Änderung, dass die betreffenden Pixel zum fertigen v47-Atlas passen. Er bricht bei Abweichungen ab.

```sh
python Avatare/Skripte/avatar_body_hair.py --asset-dir tmp/release --preserve-v47 --out-dir tmp/arm-final/textures
# Nur an den isolierten Masterkopien die drei Outfittexturen per
# avatar_universal_finish.replace_diffuse ersetzen und alle Slots exportieren.
python tools/compare_avatar_hair.py tmp/release tmp/arm-final/glb tmp/arm-final/replay --arms
python -m unittest tests.test_arm_retention tests.test_avatar_catalog tests.test_avatar_delivery tests.test_jannik_live
```

Die 24 Outfittexturen ergeben 26 geänderte Modelle, weil die Basis von Jannik und Matthias denselben Hautatlas nutzt. Die sechs weiteren Basisvarianten hatten keine zusätzliche gemalte Oberarmbehaarung und blieben unverändert. Bei allen 32 Exporten stimmten sämtliche GLB-Puffer außer dem jeweiligen Farbtexturbild bytegenau mit v47 überein. Kein geändertes Texel auf den geprüften UV-Dreiecken unterhalb von 1,02 m. Alle 32 lokalen API-Antworten entsprachen dem jeweiligen Export. 21 Tests bestanden. WebKit-Detailansichten beider Arme in allen vier Varianten. Kein Deployment und keine physische Geräteabnahme.

Zweiter WebKit-Durchlauf mit dem versionierten Vergleichswerkzeug ergab 128 pixelgleiche Ausschnitte gegenüber der ersten Bildserie. Beide Seiten der sechs bereits unbehaarten Basisvarianten stimmten auch im Vorher-Nachher-Vergleich überein.
