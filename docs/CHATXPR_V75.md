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
