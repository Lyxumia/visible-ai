# MATEO – VISIBLE AI: verbindliche Projekt- und Qualitätsregeln

Gilt für alle Mitwirkenden und Agenten im Repository, insbesondere **OpenCode** und **ChatXPR**. Bei Widersprüchen gilt die konkrete Nutzervorgabe; technische Details und der aktuelle Nachweisstand stehen in `README.md`, `app/config.py`, `docs/TESTBERICHT.md`, `docs/ARCHITEKTUR.md` und `docs/WINDOWS_SPOOKY.md`.

## 1. Projektauftrag und Priorität

- **Charakter:** Maßgeblich ist die Charakterdefinition in `app/config.py` (Mateo, 23, in Spanien aufgewachsen, deutschsprachiger Companion mit europäischem Spanisch). Keine Änderung an Identität, Grundcharakter, Stimme oder freigegebenem Mastergesicht ohne ausdrückliche Nutzerfreigabe.
- **Priorität in dieser Reihenfolge:**
  1. konsistente fotorealistische Identität sowie natürliche Anatomie und Bewegung,
  2. männliche Stimme und Lippensynchronisation,
  3. Gespräch und Wake Word (inkl. freihändiger Folgegespräche),
  4. Spooky-Dauerbetrieb und iPhone-Zugriff über Tailscale,
  5. Profile/Gedächtnis, Spanischunterricht und übrige Funktionen.
- **Kosten und Abhängigkeiten:** Nur lokale, kostenlose Modelle/Werkzeuge und lokale Tests. Keine kostenpflichtigen Dienste, Abos, Cloud-APIs oder zusätzlichen Kontingente buchen/aktivieren.
- **Keine Doppelimplementierungen:** Bestehende Komponenten erweitern statt parallele zweite Pfade anlegen. Keine funktionierende Installation, keinen laufenden Dienst und keine fremde Entwicklungsarbeit beeinträchtigen.
- **Ehrlichkeit:** Ein technischer Test, vorhandenes Asset oder eine Emulation ist **keine** visuelle oder gerätebezogene Abnahme. Nicht umgesetzte oder nicht geprüfte Punkte bleiben offen dokumentiert.

## 2. Zusammenarbeit über GitHub (OpenCode + ChatXPR)

- `main` ist der geschützte, gemeinsam abgestimmte Integrationsstand. **Niemals direkt auf `main` pushen**; Änderungen kommen über Pull Requests aus dem eigenen Branch.
- **OpenCode** arbeitet auf `opencode/*` (entwickelt regulär V5, Implementierung, Betreuung des Mac-Dienstes), **ChatXPR** auf `chatxpr/*` (unabhängige Analyse, Messung, Review und gezielte Patch-Vorschläge zu Latenz, Hands-free, Gesichtsanimation und Windows-Kompatibilität).
- **Getrennte Arbeitsbereiche:** Jeder Agent nutzt einen eigenen Branch bzw. Worktree/Clone. Niemals auf den Branch des anderen Agenten committen oder pushen, fremde Branches zurücksetzen, force-pushen, stashen, rebasen oder Dateien überschreiben.
- **Aktualisieren statt überschreiben:** Vor Arbeitsbeginn und vor jedem Push `git fetch origin` ausführen, den eigenen Branch auf aktuelles `main` rebasen oder `main` mergen. Kleine, thematisch getrennte Commits. Bei Konflikten die betroffene Änderung mit dem jeweiligen Verursacher abgleichen; nichts stillschweigend verwerfen.
- **Pull Requests:** Klein, nachvollziehbar, mit Testnachweis und Risiko/Grenzen. Geteilte Dateien (`AGENTS.md`, `README.md`, `docs/TESTBERICHT.md`, `app/config.py`, `web/app.js`) nur mit klarem Bezug ändern; `web/app.js` und `web/static/app.js` immer gemeinsam ändern.
- **Gemeinsame Regeln:** `AGENTS.md` wird nur über einen PR gegen `main` geändert und gilt für beide Branches. Branch-Schutz für `main` (kein Direkt-Push, PR-Pflicht) auf GitHub aktivieren.
- **Keine stillen Presets:** Messwerte, Benchmarks und Vergleiche an reproduzierbare Befehle und dokumentierte Umgebung binden. Keine künstlich verkürzten Messungen, keine erfundenen Ergebnisse.

## 3. Sicherheit und Datenschutz

- **Niemals versionieren oder hochladen:** `data/` (Secrets, `secrets.json`, Admin-/Geräte-Tokens, Pairing-Codes/QR, CA-/Server-Schlüssel, Zertifikate, `visible.db`, Gespräche, Erinnerungen, Logs, Medien), `tmp/`, `certs/`, Zugangsdaten, private Schlüssel, persönliche Gesprächsverläufe, Stimmprofile/Referenzstimmen, Screenshots mit echten Inhalten, Modelle/Modellgewichte, `.venv`/sonstige virtuelle Umgebungen, Caches, Rohrenderings, `dist/`, Archive und kompilierte Binärdateien.
- **Sanitisierte Dokumente:** Keine echten LAN-IPs, Tailnet-Namen, Hostnamen, Benutzer-/SMB-Logins oder persönlichen Pfade in versionierte Dokumente oder Exporte übernehmen (Platzhalter verwenden).
- **Testisolation:** Tests und Abnahmen ausschließlich mit frischem, isoliertem Zustand (`VISIBLE_DATA` auf Temporärverzeichnis) ausführen. Niemals Produktionsgeräte, echte Pairing-Codes, Produktions-Secrets oder echte Gesprächsdaten als Testdaten verwenden.
- **Staging nach Spooky:** Enthält niemals Datenbank, Geräte-Tokens, TLS-Schlüssel oder `data/`-Inhalte. Vor jedem Push/Export Secret-Scan und Pfadprüfung durchführen; lokale Git-Hooks (`.githooks/pre-commit`) aktivieren.

## 4. Qualitätsprüfung und Nachweise

- **Automatisierte Tests:** Nach Änderungen die passenden Unit-Tests ausführen, z. B.:
  `.venv/bin/python -m unittest tests.test_perspective_rig tests.test_lip_sync tests.test_tailscale_tls tests.test_wake_v4 tests.test_v5_features`
- **Ende-zu-Ende:** `tests/run_acceptance.py` bzw. `tests/acceptance_suite.py` mit frischem, isoliertem `VISIBLE_DATA` (keine Produktionsdaten); 43 technische Prüfungen sind ein technischer Nachweis, keine visuelle/mobile Endabnahme.
- **Sprache und Darstellung:** Änderungen an Stimme, Lippensynchronisation, Animation oder UI mit echten erzeugten Medien prüfen (Audio anhören/messen, reale Bilder/Videos ansehen, Kontaktbögen/Screenshots). Reine Code- oder Emulationsprüfung genügt nicht für visuelle Abnahme.
- **Latenz:** Messungen mit `tools/bench_latency.py` unter dokumentierter Last; Ende-der-Sprache→erster hörbarer Ton inklusive VAD/ASR/Dekodierung messen. Median, p95, Min/Max, Stichprobe und Störlast dokumentieren. Ziele (erster Ton 1–2 s, Antwortstart 2–3 s) nicht schönrechnen.
- **Windows/iPhone:** Windows- und iOS-Emulation ersetzen nicht die reale Abnahme. Den Mac-Dienst verfügbar halten, bis **Windows-Dienst, Ollama und HTTPS auf Spooky** sowie **Pairing, Audio und Mikrofon auf dem echten iPhone 13 über Tailscale** bestätigt sind.
- **Dokumentation:** Offene Punkte, Einschränkungen und Fehlschläge in `docs/TESTBERICHT.md` bzw. den ChatXPR-Dokumenten nachführen. Keine erfundenen Abnahmen, keine Entfernung bestehender offener Punkte ohne Nachweis.

## 5. Rollen und Übergabepunkte

- **OpenCode:** Reguläre V5-Entwicklung, Implementierung, Pflege des Mac-Dienstes, visuelle Prüfung mit echten Bildern, Integration freigegebener Änderungen über `main`/PR.
- **ChatXPR (70-Stunden-Testzugang):** Unabhängige Qualitätskontrolle und Entwicklungsunterstützung. Schwerpunkte: (1) Antwortlatenz reproduzierbar messen und optimieren, (2) freihändige Folgegespräche/Wake-VAD/ASR/Echo untersuchen, (3) Gesichtsanimation/Lippensynchronisation/Identität bewerten, (4) Windows-Kompatibilität und Spooky-Deployment prüfen. Ergebnisse als Befund, Messreihe oder PR auf `chatxpr/*` liefern; keine ungefragten Änderungen an laufender V5- oder Produktionskonfiguration.
- **Versionierung:** Jeder Export und jede Übergabe nennt den exakten Git-Commit (Hash), Branch und Datum. Spätere Änderungen werden auf diesem Stand konfliktfrei integriert; siehe `docs/CHATXPR.md` und `docs/ZUSAMMENARBEIT.md`.

## 6. Projektbezogene OpenCode-Agenten

- Die projektspezifischen OpenCode-Agenten sind in `opencode.jsonc` definiert (Implementierung, Routine, visuelle Prüfung, Review, Alternativenbewertung). Delegiere abgegrenzte Aufgaben bedarfsgerecht; visuelle Prüfung nur mit echten Bildern und konkretem Auftrag, Review ohne Änderungen. Für ChatXPR sind diese OpenCode-Konfigurationen nicht bindend; maßgeblich sind dieses Dokument und die Projektdateien.
- **Lokale LM-Studio-Agenten (kostenlos, ohne externes Kontingent):** Für klar abgegrenzte Teilaufgaben stehen `local-programming`, `local-blender`, `local-godot`, `local-image-analysis` (read-only), `local-debugging`, `local-tests` und `local-docs` als Subagenten bereit. Sie laufen alle über dasselbe lokale Modell (`lmstudio/qwen/qwen3.5-9b`, 32.768 Kontext, Thinking aus) auf `127.0.0.1:1234`.
- **Delegation durch DeepSeek/externe Hauptagenten:** Geeignete Teilaufgaben (bpy-/MPFB2-Skripte, GDScript/Godot-Tests, Log-/Fehlerdiagnose, unittest/Regressionstests, knappe Doku, echte Bildanalyse) gezielt per `subagent`-Tool an den passenden lokalen Agenten delegieren und dessen Ergebnis prüfen. Komplexe Architektur-/Identitätsentscheidungen und die finale visuelle/Geräteabnahme bleiben beim Haupt- bzw. Review-Agenten. Keine mehreren verschiedenen lokalen Modelle parallel laden; keine `data/`-, Secret- oder Produktionsänderungen durch lokale Agenten. Lokale Subagenten immer streng sequenziell starten: höchstens ein `local-*`-Lauf gleichzeitig, vor dem nächsten dessen Abschluss abwarten (auch nicht mehrere Läufe desselben Qwen-Modells parallel). Große Dateien nur abschnittsweise lesen lassen (`offset`/`limit` bzw. `grep`/`sed`), damit 32k-Kontext und Metal-Speicher nicht überlaufen.

## Verbindliche Zugriffsregel des Eigentümers (projektübergreifend)

**Die Einführung verpflichtender Admin-Schlüssel, zusätzlicher manueller Schlüsselabfragen, Token-Eingaben, Passwort-/Anmeldemasken oder eigenmächtiger Zugangssperren für den Eigentümer ist untersagt.**

- Innerhalb des autorisierten privaten Netzwerks (Loopback, LAN, Tailscale) müssen eigene Anwendungen und sämtliche Administrationsfunktionen unmittelbar ohne Schlüssel, Token oder Anmeldemaske erreichbar sein.
- Schlüsselbasierte Zugangssperren innerhalb privater Anwendungen sind zu beseitigen; fehlende oder abgelaufene Schlüssel dürfen den Eigentümer niemals aussperren.
- Keine zusätzlichen Passwortabfragen oder Anmeldemasken als Ersatz einführen und keine versteckten Sperren oder automatischen Reaktivierungen einbauen.
- Technisch notwendige Dienst- und Drittanbieter-Zugangsdaten werden ausschließlich im Hintergrund verwaltet.
- Öffentliche Internetzugriffe auf ungeschützte Administrationsschnittstellen sind zu verhindern; bestehende Tailscale-/LAN-/SMB-Zugriffe bleiben erhalten.
- Änderungen an der Authentifizierungsarchitektur, die den Eigentümerzugriff einschränken, dürfen nicht eigenmächtig vorgenommen werden.
