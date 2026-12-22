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
