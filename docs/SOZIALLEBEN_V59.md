# Autonomes Sozialleben v59 (Build `mateo-v59`)

## 1. Überblick

`app/social.py` erweitert die v56-Duo-Gespräche, Stimmungen und Beziehungen zu einem eigenständigen Sozialleben im Living Mode. Der lokale LLM-Client (Ollama/LM Studio) entscheidet ressourcenschonend (kurze Prompts, Plan-Cache 7–15 min, Fallback ohne LLM) zwischen gemeinsamen Aktivitäten, eigenständiger Beschäftigung, bewusstem Rückzug und Ruhe. Es werden keine kostenpflichtigen Dienste oder Cloud-APIs verwendet; im Privatmodus ist das Sozialleben vollständig aus und nichts wird persistiert.

## 2. Funktionen

- **Eigeninitiative:** Avatare schlagen gemeinsame Aktivitäten vor (entspannen, reden, Sport, tanzen, Nähe, Bett), gehen eigenständig einer Beschäftigung nach, ziehen sich zurück oder machen Ruhe. Die Initiative wird als kurzer Satz mit der jeweiligen Persona-Stimme gesprochen (`duo_speech` mit `initiative`) und startet anschließend über den bestehenden Living-Controller die passende Paar- oder Einzelaktivität (`living_action`).
- **Positivkuratierte Paare:** Autonome Auswahl nutzt nur positive, öffentliche Paare; Ablehnungs-/Konflikt-/Trauer-/Abschiedspaare sind ausgeschlossen. Fokusse: `relax`, `talk`, `sport`, `dance`, `couple`, `bed`, `quiet`.
- **Dynamische Beziehungen:** `duo_rel_<a>__<b>` enthält zusätzlich `shared_activity_log` mit Zeitstempel, Aktivität, Szene und Art. Nur tatsächlich gestartete gemeinsame Paare werden eingetragen; `recall_memories` wählt situativ passende echte Erinnerungen für Gespräche/Initiativen. Sympathie, Vertrautheit und Spannung reagieren auf Aktivitäten und Dialog; hohe Spannung führt zu Abstand statt erzwungenem Streit.
- **Rückkehr-Begrüßung:** Beim Verbinden wird die letzte Anwesenheit gespeichert. Nach ≥ 30 min Abwesenheit begrüßt der Hauptavatar mit einer LLM-Formulierung, die ausschließlich tatsächliche gemeinsame Erlebnisse seit der letzten Anwesenheit nennt; ohne Ereignisse gibt es eine generische Begrüßung ohne erfundene Erlebnisse. Nutzereingaben löschen eine ausstehende Begrüßung (Vorrang).
- **Natürliche Interaktion:** Sprecher/Zuhörer-Gesten mit Mimikry, sanftes Nicken beim Zuhören, Partnerblick; Paar-Tunings (Abstand, Orientierung, Timing) bleiben aktiv.
- **Nutzer-Einbindung:** Bei Anwesenheit und aktivierter Option beziehen Gespräche/Initiativen den Nutzer gelegentlich mit kurzen Fragen/Einladungen ein. Direkte Ansprache per Name/@Erwähnung bleibt erhalten; Nutzereingaben, Wake, Privatmodus und Einstellungswechsel brechen Sozialleben-Initiativen ab.
- **Alltagssteuerung:** Tageszeit, Phase, Persönlichkeit, Stimmung, Beziehung, Aktivitätsverlauf, Home-Assistant-Anwesenheit (nur lesend) und soziale Aktivität fließen in die Planung ein. Ruhephasen (Schlaf), längere Haltezeiten (Sitzungen/Paare mind. 20–24 s, Ruhe 45–120 s, Rückzug 25–90 s) und Szenenpräferenz vermeiden Dauerwechsel und Dauergespräche. Musikmodus bleibt erhalten.
- **Einstellungen im Living-Tab:** `Autonomes Sozialleben` (an/aus), `Soziale Aktivität` (Ruhig/Ausgewogen/Lebhaft), `Nutzer aktiv einbeziehen` (an/aus). Bestehende Einstellungen (`duo_chat`, `duo_chat_frequency`, Companion, Playlists, Tagesplan, Musikmodus, Home Assistant) bleiben erhalten. Ohne Companion oder im Privatmodus sind die Sozialleben-Regler deaktiviert.
- **API/WS:** `social_state`/`social_event`, Ready-Payload `social`/`social_log`, `/api/client/living` mit `social`; Konfigurationsfelder `living.social_life`, `living.social_activity`, `living.social_include_user`.

## 3. Tests und Praxis

- **Python:** 286/286 Tests OK, inkl. 16 neuer Tests in `tests/test_v59_social.py`: Einstellungen/Validierung, Beziehungslog/Recall/Events, Rückkehr-Begrüßung mit/ohne echte Ereignisse, Aktivitätsniveau-/Phasen-/Spannungsabhängigkeit der Planung, Positiv-Paarauswahl, LLM-Plan-Parsing/Cache/Fallback, Initiative mit echter Aktionsverkettung und Persistenz, Privatmodus-Stille, Controller-Planmodi (`shared`/`parallel`/`withdraw`/`rest`), UI-/Client-Verträge.
- **Node/Syntax:** alle JS-Dateien und Node-Tests OK.
- **Browser-Praxis (lokaler Testserver, frisches `VISIBLE_DATA`, echtes LM Studio + Piper-TTS, Edge/Chromium+SwiftShader):**
  - Rückkehr-Begrüßung: Seedierte Abwesenheit + echtes gemeinsames Tanzerlebnis → LLM-Begrüßung „Der gemeinsame Tanz war schön.“, 0 Page-Errors.
  - UI: Schalter/Select änderten `social_activity` auf `calm`, `social_include_user` auf `false`; Privatmodus deaktivierte alle drei Regler; 0 Page-Errors.
  - Autonomer Lauf (`social_activity=lively`, früherer Zwischenstand): nach ~80 s LLM-Plan `shared/dance`, Colten-Initiative „Tanzen wir heute Abend noch ein bisschen wie damals?“ (LLM), Start von `dance_groove`, Eintrag im Beziehungslog/Erinnerungen, Sympathie 68→68,7, Vertrautheit 9,45, 0 Page-Errors.
  - Finaler Lauf mit finalem Stand: nach 35,1 s LLM-Plan `shared/couple` („Utopya Walk and Talk 1“), Mark-Initiative „Ich hätte Lust, dir ein bisschen näher zu sein. Magst du?“ (Fallback), Start von `a2_nahgespraech_01`, gemeinsames Erlebnis persistiert (Sympathie 70,4, Vertrautheit 10,9, Erinnerungen 3), nur 2 Aktionen in 35 s, 0 Page-Errors.
  - Trockenlauf mit echtem LLM: Plan `parallel/relax` und Initiativsatz „Ich lese kurz noch, möchtest du auch dabei sein?“ (LLM), TTS 2,88 s.

## 4. Ehrliche Grenzen

- Keine physische iPhone-/Windows-Abnahme; LLM-/Stimmqualität nur stichprobenartig geprüft.
- Kein TV-Szenen-Asset vorhanden, daher wird „Fernsehen“ nicht als gemeinsame Aktivität angeboten.
- Paar-Tuning bleibt kuratierte Offsets/Bounding-Boxen, keine Physik; einzelne Sofa-Übergangsclips haben verbleibende weiche Polsterkontakte (siehe `docs/SITZ_BETT_KORREKTUR_V59.md`).
- Die Rückkehr-Begrüßung nutzt bei tatsächlichen Ereignissen das lokale LLM; ohne Ereignisse wird bewusst die deterministische generische Begrüßung verwendet, um erfundene Erinnerungen auszuschließen.
- Deployment: v59 wurde nicht separat, sondern gemeinsam mit v60 als Build `mateo-v60` am 20.12.2026 auf Spooky ausgerollt (Details im v60-Abschnitt von `docs/TESTBERICHT.md`).
