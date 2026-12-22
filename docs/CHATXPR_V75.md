# Gehsteuerung am 22.12.2026

Ausgangspunkt ist opencode/v62-fix bei 5f6e4111dcac83a4c323dfd8eab4434b838d5986. Lokale Arbeit auf codex/v75-review. Kein origin konfiguriert.

Die Bodenanpassung wird auch außerhalb der Render-Schleife aufgerufen. Bisher verbrauchte jeder Aufruf mindestens eine Millisekunde Wegzeit, unabhängig vom Fortschritt des Mixers. Auch eine laufende Essbewegung hätte die Prüfung bestanden. Der alte Test verlangte den Stampfclip als Ersatz per Textvergleich.

Beide Rollen verwenden jetzt dieselbe Clipauswahl und die jeweils verstrichene Mixerzeit. Pro Schritt gilt ein gemeinsames Drehbudget über Wegpunkte hinweg. Bei abgewandtem Körper wartet der Wegfortschritt. Die letzte Strecke wird nicht mehr um bis zu sechs Zentimeter übersprungen.

Lokaler Test mit Python 3.11.18 und Three.js r128 aus dem Repository

```sh
export VISIBLE_DATA="$(mktemp -d)"
node tests/test_walk_mixer.js
python -m unittest tests.test_v75_korrektur tests.test_v71_apartment
```

25 Tests bestanden. Synthetische Clips ohne Skelettspuren prüfen die Steuerung. Bei fehlenden Gehclips bleibt die Figur stehen. Die Gehzeitprognose des Servers berücksichtigt zusätzliche Drehzeit nicht. Standardclip und Faktor 1,65 bleiben bis zur Sichtprüfung unverändert. Fußkontakt, Proportionen aller acht Figuren, Kameraführung, Interaktionen, Wohnung, Living Mode, Bedienung und echte Geräte bleiben offen. Keine visuelle Abnahme oder Installation.

## Nachtrag zur Sichtprüfung am selben Tag

Der zunächst beibehaltene Standard wurde nach der Bildprüfung geändert. Lokales Edge mit Three.js r128, Alltag-GLBs und animations_library.glb aus dem v75-Arbeitsbereich. Bei Johnny wurden die vier Bewegung-, drei Gehstil- und drei Gehvariante-Clips in jeweils acht Phasen von vorn und seitlich verglichen. Das ist eine Vorauswahl aus der Bibliothek. Für Anton, Colten, Ian, Jannik, Johnny, Mark, Mateo Busch und Matthias wurden alter und neuer Gang in beiden Ansichten verglichen. Der bisherige Gang hält die Unterarme auffällig hoch. Gehstil 03 führt die Hände tiefer und die Füße weniger über Kreuz. Die Ellenbogen bleiben recht gerade. Die Abspielrate 0,9 ist eine Gestaltungsentscheidung. Die Kataloggeschwindigkeit 1,357 m/s ergibt damit 1,2213 m/s. Keine Garantie für rutschfreien Bodenkontakt.

Die Studiobilder und der lokale Johnny-Vergleich (7 s, 24 Bilder/s, geradlinige Translation auf Raster) sind getrennt von der Wohnungsprüfung. Lokale Rohmedien bleiben unversioniert.

Die Wohnungsprüfung simuliert 24 Schritte pro Sekunde, rendert jedes zwanzigste Bild und protokolliert Kameraverschiebungen über 0,4 m je Schritt. Edge auf macOS mit Metal, Python 3.11 und Playwright. Nur Johnny, Wohnzimmer bis Küchenmitte. Der Prüfaufbau lädt ausschließlich die beiden lokalen GLBs und die Rendering-Skripte. Zusatztexturen und Live-Dienste fehlen.

```sh
export VISIBLE_DATA="$(mktemp -d)"
python tools/check_walk_view.py "<Projektwurzel mit lokalen GLBs>"
python -m unittest tests.test_v71_apartment tests.test_v72_intelligence tests.test_v74_korrektur tests.test_v75_korrektur
```

52 Tests bestanden. Vor der Kameraänderung verdeckte eine Wand im Hochformat den ganzen Körper. Der Zwischenstand der Kamerafahrt wird nun auf Verdeckung geprüft. Verdeckende Meshes können kurz ausgeblendet werden. Sichtbare Türpfosten, leere Flurflächen, der Schnitt bei der Ankunft und die Kosten zusätzlicher Sichtstrahlen auf Mobilgeräten bleiben zu prüfen. Die drei Bildgrößen sind keine Geräteabnahme.

## Prüfung der Überarbeitung am 22.12.2026

Laufzeitstand `ea1c8e0690a3266db21ba040d2d56e182d8a65a0` auf `codex/v75-review`.

Beim Wechsel vom Gehen zur Raumpose wurde die Verschiebung der Küche zweimal berücksichtigt. Der Zielpunkt lag dadurch bei der Ankunft rund zehn Meter neben der Figur. Vor der lokalen Bodenanpassung werden X und Z zurückgesetzt. Die Körpergrenzen folgen der Überblendung. Der Prüfweg lädt nun auch die Requisiten und prüft bei jedem Schritt den Abstand zwischen Kameraziel und Figur. Im Bild bei Ankunft ist Johnny in allen drei Formaten sichtbar. Ein Schnitt bleibt. Breitere Öffnungen und ein eingerichteter Flur verbinden die bestehenden Räume. Die Raumpositionen blieben erhalten.

Für WC, Arbeitsplatte, Herd, Spüle, Schneidbrett, Schüssel, Tasse und Arbeitsplatz gibt es phasenabhängige Ziele und begrenzte Armkorrekturen. Geprüft wurden lokale Bildfolgen mit Johnny in Alltagskleidung. Die linke Hand hält beim Wischen den Ersatzschwamm. In 50 Stichproben pro Küchenclip blieb beim Rühren in der Schüssel ein Zielabstand bis rund 47 mm. Beim Tippen sind zeitweise Handabstände zur Tastatur sichtbar. Zielabstände sind keine vollständige Kollisionsprüfung. Die Diagnosekamera beim Schneiden wurde hinter die Figur verlegt, weil die erste Perspektive verdeckt war.

Der Tagesplan berücksichtigt Folgehandlungen und Verfügbarkeit. Die Schnellauswahl trennt Hauptfigur, Companion und gemeinsame Aktivitäten. WebKit mit 390 × 844 und Edge wurden mit einem isoliert gestarteten Server geprüft. 422 Einträge für die Hauptfigur, Nachladen auf 120 Zeilen, ein Suchtreffer für die WC-Reinigung und 60 zunächst sichtbare Paarangebote. In Edge schloss sich die Auswahl beim Start eines Paareintrags. Eine vollständige Prüfung aller Einstellungen, Kombinationen, Sitz- und Liegeübergänge sowie realer Mobilgeräte steht aus.

Lokale Nachweise unter macOS mit Python 3.11 und den vorhandenen Projektmodellen. Die erste Ende-zu-Ende-Prüfung scheiterte ohne deutsche Sprachressourcen. Nach Bereitstellung der vorhandenen lokalen Sprachwerkzeuge und Modelle im Prüfbereich waren 43 Prüfungen erfolgreich. Nach der letzten Änderung der Cache-URL bestanden die 39 gezielt wiederholten Tests. Die vollständige Suite wurde davor ausgeführt.

```sh
export VISIBLE_DATA="$(mktemp -d)"
python -m unittest tests.test_daily_sequences tests.test_living_mode tests.test_v67_library tests.test_v68_corrections tests.test_v69_props tests.test_v70_wellness tests.test_v71_apartment tests.test_v72_intelligence tests.test_v73_korrektur tests.test_v74_korrektur tests.test_v75_korrektur
node tests/test_avatar_cache.js
node tests/test_v68_cache.js
python tests/run_acceptance.py --python "$(command -v python)"
python -m unittest tests.test_v69_props tests.test_v70_wellness tests.test_v74_korrektur
```

122 Python-Tests und beide Node-Prüfungen bestanden. Die Messung des Gehwegs nutzt die obige separate Anleitung. Lokale Bildfolgen, Videos und temporäre Prüfprotokolle verbleiben außerhalb von Git.

## Installation am 22.12.2026

Auf dem Windows-Ziel wurde der oben genannte Laufzeitstand aus 18 freigegebenen Quell- und Webdateien installiert. Die Ausgangsdateien entsprachen dem Basiscommit. Ein erster fehlgeschlagener Abruf von app.js löste die Rücksicherung aus. Alle 18 Ausgangsdateien waren danach wieder nachweisbar. Beim zweiten Durchlauf mit längerer Abruffrist wurden alle 18 installierten Dateien und alle zwölf über lokales HTTPS ausgelieferten statischen Dateien per SHA-256 abgeglichen. Der lokale HTTPS-Test prüfte den Inhalt ohne Zertifikatsvalidierung. Der Gesundheitsendpunkt antwortete mit HTTP 200. VisibleAI, OllamaMateo und Tailscale liefen. Nur VisibleAI wurde neu gestartet. Keine Übertragung von Modellen, Gesprächen, Pairing-Daten, Zertifikaten oder Konfigurationen. Sicherung und Manifest liegen getrennt vom Programm auf dem Ziel. Kein Test über ein echtes iPhone.

## Nachprüfung von Sitzpositionen und Kontakten am 22.12.2026

Laufzeitstand `ed948b255962289fb6751a80b124ba464ca86034`, Branch `codex/v75-review`, Basis auf Windows `ea1c8e0690a3266db21ba040d2d56e182d8a65a0`.

* Bei Sofaplausch und Sitzdialog verwenden beide Rollen die ungekreuzten Beinbewegungen aus Sofaplausch 2 auf dem jeweiligen Skelett. Oberkörper und Gesprächsgesten bleiben clipspezifisch. Johnny und Jannik wurden einzeln und zusammen aus mehreren Winkeln geprüft. Die stark gekreuzte Haltung entfällt. Bekleidete Seitenansichten ersetzen keine Prüfung jeder Haut- und Kleidungsfalte.
* Beim Companion konnte der allgemeine Stehplatz den vorgesehenen Sitzplatz ersetzen. Sitzanker werden jetzt auch für Einzelrollen verwendet. Hocker, Blickrichtung, Hindernis und seitlicher Zugang an der Kücheninsel wurden gemeinsam korrigiert.
* Die Schreibtischpose vermeidet die große Ausholbewegung der Arme. Die Fingeroberfläche bestimmt die Handgelenkneigung. Auf der Tastatur bleiben die Hände getrennt. Das Rühren nutzt einen erweiterten, begrenzten Bewegungsbereich. Die mathematische Löffelspitze traf den Zielpunkt in den Stichproben auf 0,1 mm gerundet. Das ist keine Garantie für Kontakt jeder sichtbaren Fläche.
* Automatische Sitzplatzwechsel innerhalb einer Aktivität, Computerhilfe ohne Partner, Apfelszenen mit zu engem Beinkontakt und Verschlucken beim Frühstück wurden eingeschränkt. Die Planung bevorzugt einen neuen Tätigkeitszweck und fasst ähnliche Gesprächspaare zusammen. Bei knapper Auswahl, geplanten Abläufen oder manuellen Vorgaben können Wiederholungen bleiben.
* Beim Raumwechsel wird die Kamera vom letzten angezeigten Stand um die Figur geführt. Beim Prüfweg mit Johnny gab es in allen drei Formaten einschließlich vier Sekunden nach Ankunft keinen Kameraschritt über 0,4 m bei 24 Hz. Möbel können während der Bewegung kurz ausgeblendet werden.

Reproduktion mit lokalem Edge, Three.js r128, Python 3.11 und den vorhandenen Projekt-GLBs. Die Kontaktprüfung verwendet pro Figur neun Clips mit je 50 Zeitpunkten und fünf gerenderten Bildern pro Clip. Die geringsten Abstände zur Tastenkappenebene pro Hand lagen über alle Messpunkte zwischen 0,4 und 7,1 mm. Die vorherige Prüfung allein anhand der Fingergelenke hatte Durchdringungen übersehen. Es werden weder einzelne Tastendrücke simuliert noch alle Kombinationen der gesamten Bibliothek auf Kollisionen geprüft.

```sh
export VISIBLE_DATA="$(mktemp -d)"
python tools/check_walk_view.py . --contacts
python tools/check_walk_view.py .
```

Die oben aufgeführten elf Python-Testmodule umfassen jetzt 125 bestandene Tests. Beide Node-Cacheprüfungen bestanden. Die 43 Ende-zu-Ende-Prüfungen des früheren Stands wurden für diese Korrektur nicht wiederholt.

Installation auf Spooky am 22.12.2026 abgeschlossen. Zehn Dateien vor dem Austausch gesichert und alle zehn installierten SHA-256-Werte unabhängig bestätigt. Ein HTTPS-Abruf lief beim Start in ein Zeitlimit. Nach Wiederholung stimmten alle sieben statisch ausgelieferten Dateien mit dem Commit überein. Lokaler Gesundheitsendpunkt HTTP 200, VisibleAI, OllamaMateo und Tailscale aktiv. Kein Test über ein physisches Mobilgerät.
