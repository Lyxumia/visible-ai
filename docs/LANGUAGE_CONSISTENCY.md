# MATEO SMART – Sprachkonsistenz, Spracherkennung und Stimmqualität (16.12.2026)

- **Branch:** `opencode/dev`
- **Änderungen:** `app/config.py`, `app/tts.py`, `app/orchestrator.py`, `app/wake.py`, `app/main.py`, Tests `tests/test_language_consistency.py`, `tests/test_groq_cloud.py`
- **Evidenz:** `docs/language_consistency_v55.json` (synthetische Testfälle/Messwerte, keine Nutzerdaten/Secrets)
- **Ziel:** Deutsche Gespräche vollständig Deutsch, spanische Gespräche vollständig Spanisch, Sprachwechsel nur ausdrücklich oder bei eindeutigem Sprachwechsel, keine ungefragten spanischen Einwürfe; einheitliche männliche Stimme ohne Sprünge; Spanischunterricht und bewusste zweisprachige Übungen erhalten; Geschwindigkeit, Emotionen, Profile und iPhone-Verbindung erhalten.

## 1. Tatsächliche Ursachen (aus Produktionslogs, DB, Prompt/Code und Audioanalyse)

1. **Prompt/Charakterbeschreibung ermutigte aktiv zum Spanisch-Mischen:** Das alte `personality.system_prompt` enthielt „…und gelegentlich einem spanischen Wort oder einem lockeren «¡Vamos!», «cariño» oder «guapo»“; `style_rules` nannte spanische Kosenamen als Stilmittel. Der reiche MATEO-SMART-Prompt setzte zwar später „Sprache: … ausschließlich Deutsch“, die frühere positive Anweisung wirkte jedoch stärker (real beobachtet: „Klar, guapo!“, „Irma, cariño“).
2. **Spanische Wake-Begrüßungen und Kontext-Priming:** `wake.GREETING_OPTIONS` und die Standardbegrüßung starteten mit „¡Hola!“, „¡Buenos días!“, „¡Buenas noches!“, „¡Hola! Der Abend gehört uns.“ usw. Diese Begrüßungen wurden als Assistant-Nachrichten gespeichert und landeten über „Letzte Antwort nicht wiederholen: …“ bzw. die Historie als spanisches Priming in deutschen Antworten („¡Hola! Der Abend gehört uns.“).
3. **Sprachumschaltung zu naiv / ASR-Fehlklassifikation:** `_is_spanish()` gab einzelnen Akzentbuchstaben +1,1 Punkte; dadurch galt ein kurzer ASR-Fehloutput wie „Já, kýp.“ sofort als Spanisch. Zudem lieferte Groq Whisper Auto bei kurzen deutschen Äußerungen gelegentlich eine andere Sprache (im Log „Icelandic“, Text „Já, kýp.“) und diese ging ungeprüft ins LLM; die Antwort wurde dann spanisch. Es gab keinen Gesprächszustand, der bei unklaren Kurzäußerungen die etablierte Gesprächssprache hält.
4. **TTS-Stimme und -Tempo:** `_piper_model("es")` ignorierte `personality.voice_es` und wählte fest `es_ES-davefx-medium`. Messung auf den Windows-Produktionsassets: DaveFX hat deutlich höhere Tonhöhenspitzen/Auslenkung (F0 Mittel **146,0 Hz**, p90 **215,2 Hz**, Zentroid **2124**) als die deutsche Stimme Thorsten (Mittel **126,6 Hz**, p90 **163,3 Hz**, Zentroid **1744**) – daher der „quietschige“ Eindruck. Zusätzlich war die spanische `length_scale`-Basis (0,95) gegenüber Deutsch (0,98) leicht anders und kurze letzte Chunks einer spanischen Antwort wurden ohne Sprachkontext nur per Heuristik zugeordnet (Gefahr eines deutschen Stimmenwechsels am Satzende).

## 2. Umgesetzte Änderungen

### Prompt, Begrüßung und Sprachpolitik
- **Prompt-Migration (`app/config.py`):** Exakte alte Standardtexte werden beim Laden sicher migriert (echte Custom-Prompts bleiben sonst unangetastet): positive Spanisch-Misch-Anweisung entfernt, Stilregel 5 auf „nur in spanischen Antworten/Übungen“ umgestellt, Begrüßung deutsch (`Hallo! Da bist du ja. Ich hab dich schon vermisst – wie geht's dir heute?`), `voice_es` auf `piper:es_ES-sharvard-medium`. Die Produktions-`data/config.json` wurde mit Backup (`C:\Temp\backup-lang-v55\config.json`) migriert/gespeichert.
- **Strikte monolinguale Regeln:** Kompakter lokaler Prompt (**1673 Zeichen**, Budget <1700 erhalten) und reicher Prompt verbieten in deutschen Antworten ausdrücklich jedes spanische Wort, Kosenamen, Ausrufe und Begrüßungen; spanische Wörter nur als klar gekennzeichnetes Beispiel auf ausdrückliche Frage/Übersetzung/Übung. Umgekehrt in spanischen Antworten kein Deutsch. Die dynamische Kontextvorgabe im reichen Prompt nennt die Zielsprache jetzt bei jedem Turn explizit.
- **Kontextsäuberung:** „Letzte Antwort nicht wiederholen“ überspringt Wake-/Greeting-Nachrichten und zitiert nur Antworten in der Zielsprache; die letzten 6 Fremdsprachen-Cues ignorieren ebenfalls Wake-Begrüßungen.
- **Zustandsbasierte Sprachwahl (`app/orchestrator.py`):** `_resolve_turn_language()` startet standardmäßig Deutsch, wechselt nur bei ausdrücklichem Wunsch (z. B. „Bitte sprich jetzt Spanisch“, „Antworte wieder auf Deutsch“) oder eindeutiger Spracheingabe; kurze/unklare ASR-Fragmente („Já, kýp.“, „Okay.“) halten die aktuelle Gesprächssprache. Übersetzungs-/Wortfragen („Was heißt das auf Deutsch?“, „Wie sagt man Danke auf Spanisch?“) wechseln nicht die Gesprächssprache. Spanisch-Übungen bleiben bewusst zweisprachig (deutsche Erklärung + spanische Beispiele über `spanish.lesson_prompt`/`lesson_reply`).
- **Begrüßungen (`app/wake.py`):** Alle deutschen Wake-Begrüßungen sind rein deutsch; separate rein spanische Begrüßungen `GREETING_OPTIONS_ES` werden nur bei „Hola“-Wake oder spanischem Gesprächszustand verwendet (spanische Begrüßungen werden erst bei Bedarf synthetisiert, kein zusätzlicher Startaufwand für deutsche Nutzung).
- **ASR (`app/main.py`):** Groq Whisper Auto bleibt für DE/ES-Erkennung aktiv. Erkennt Auto eine andere Sprache als Deutsch/Spanisch (oder leeren Text) und der Client-Hinweis ist `de`/`es`, wird **einmal** mit diesem Sprachhinweis wiederholt (nur bei Fehlklassifikation, spart Kontingent). Das verhindert „Já, kýp.“ als LLM-Eingabe; normale DE/ES-Clips bleiben bei einem Aufruf.

### Stimmen, Tempo und Audio
- **Spanische Stimme:** Bevorzugt `es_ES-sharvard-medium` (natürliche männliche Stimme), konfigurierbar über `personality.voice_es` (`piper:`-Modell wird respektiert, `VISIBLE_PIPER_ES_MODEL` als Override); DaveFX bleibt nur Fallback/Opt-in. Deutsche Stimme unverändert `de_DE-thorsten-medium`, Emotion/Tempo-Einstellungen und `tts_tempo=1.0` (SMART) unverändert.
- **Tonhöhe/Timbre-Messung (Windows-Assets):** Sharvard Kontrollprobe F0 Mittel **128,1 Hz**, p90 **158,6 Hz**, Zentroid **1686** vs. Thorsten Mittel **126,6 Hz**, p90 **163,3 Hz**, Zentroid **1744**; DaveFX zuvor Mittel 146,0 / p90 215,2 / Zentroid 2124. Damit liegen beide aktiven Stimmen im gleichen natürlichen männlichen Bereich ohne hohe Quietsch-Ausreißer.
- **Sprechgeschwindigkeit angeglichen:** Spanische Piper-Basis `0,90` statt `0,95` (deutsch 0,98); Messung aktive Sprache: Thorsten 3,82 Wörter/s bei 0,98, Sharvard 3,59 Wörter/s bei 0,95 → mit 0,90 beide ~3,8 Wörter/s. Beide nutzen denselben `piper_tempo`-Multiplikator.
- **Keine abrupten Wechsel:** Reine spanische Antworten erhalten über `force_language="es"` für **alle** Chunks (auch kurze letzte) die spanische Stimme; bei bewussten zweisprachigen Übungen trennt `split_language_spans` weiter Deutsch/Spanisch, setzt aber einen natürlichen 120-ms-Segmentabstand (statt 70 ms nur bei Sprachwechsel) und behält Satzzeichen/Timeline bei. Keine künstliche Tonhöhenverzerrung.

## 3. Verifikation auf dem produktiven Windows-Server

### Unit-/Regressionstests
- Kompletter Lauf mit frischem `VISIBLE_DATA`: **161/161 grün** (`unittest discover -s tests -p 'test_*.py'`), inkl. neuer `tests/test_language_consistency.py` (Sprachwahl, Prompt-Migration, monolinguale Begrüßungen, Wake-Kontextfilter, Voice-Auswahl, Rate/Gap-Parameter) und ASR-Retry-Test in `tests/test_groq_cloud.py`. Bestehende Prompt-, Wake-, Voice-, Lip-Sync-, Emotions- und Groq-Tests unverändert grün.

### Produktive Audio-Erzeugung (`/api/admin/voice/test` auf Windows-Produktion)
- **Deutsch:** ein Span `de_DE-thorsten-medium`, 3,192 s, TTS 1106 ms, F0 Median 115,7 Hz / Mittel 123,2 / p90 161,5 / Zentroid 1711.
- **Spanisch:** ein Span `es_ES-sharvard-medium`, 2,403 s, TTS 1788 ms (erste Modellladung), F0 Median 133,6 / Mittel 132,8 / p90 165,8 / Zentroid 1711.
- **Bilinguale Übung:** vier alternierende Spans (`de_DE-thorsten-medium` + `es_ES-sharvard-medium`, 120 ms Übergang), 5,936 s, TTS 1942 ms, F0 Median 120,5 / Mittel 122,8 / p90 155,3 / Zentroid 1999 – beide Stimmen bleiben im gleichen männlichen Spektrum. Test-WAVs wurden nach der Messung aus der Produktion entfernt.

### Echte MATEO-SMART-Gesprächsrunden (isolierte Windows-Instanz, frischer Datenstand, Produktionscode + Groq-Key)
7 synthetische Text-/Sprachpipeline-Turns (Audio jeweils auf Windows mit Piper erzeugt, WAVs analysiert; 6 Groq-Chat-Aufrufe, Turn 6 deterministische Übungsantwort):

| Turn | Eingabe (Auszug) | Erwartet | Antwort (Auszug) | Stimmen | Erst-Chunk / Turn-Done | Spanish-Mix? |
|---|---|---|---|---|---|---|
| 1 | Wie geht es dir heute? | de | „Mir geht's gut, danke! Der Himmel über Barcelona … Und bei dir?“ | nur Thorsten | 1.885 / 4.146 ms | keiner |
| 2 | Und was machst du heute Abend? | de | „Ich habe vor, ein bisschen Gitarre zu zupfen … Rezept für Paella …“ | nur Thorsten | 1.739 / 4.438 ms | keiner (Paella = Gerichtname) |
| 3 | Hola, ¿qué tal tu día? | es | „¡Hola! Mi día ha sido bastante tranquilo …“ | nur Sharvard | 3.589 / 5.092 ms | kein Deutsch |
| 4 | Cuéntame algo bonito de tu día. | es | „Hoy, mientras caminaba por el paseo marítimo …“ | nur Sharvard (alle 8 Chunks inkl. 0,66 s letzter) | 1.403 / 5.102 ms | kein Deutsch |
| 5 | Antworte wieder auf Deutsch. Was kochst du heute Abend? | de | „Ich probiere ein einfaches, aber aromatisches Paella-Rezept …“ | nur Thorsten | 1.657 / 5.258 ms | keiner |
| 6 | Lass uns eine kurze Spanisch-Übung machen … | de/bilingual | „Auf Spanisch sagt man ‚¡Hola!‘ – das heißt ‚Hallo!‘ …“ | Thorsten + Sharvard (5 Spans) | 2.650 / 2.650 ms | bewusste Übung |
| 7 | Wie sagt man Danke auf Spanisch? | de + Beispiel | „Man sagt einfach ‚gracias‘. Das ist das gängige Wort für ‚Danke‘ …“ | Thorsten + Sharvard nur für „gracias“ | 1.554 / 2.228 ms | nur gekennzeichnetes Beispiel |

- **Audio-Messwerte live:** Deutsche Chunks F0-Median ~112–150 Hz, Mittel ~114–147 Hz; spanische Chunks F0-Median ~111–136 Hz, Mittel ~118–135 Hz, p90 ~138–185 Hz – keine DaveFX-Ausreißer (p90 215 Hz) mehr, alle WAVs 22.050 Hz Mono. Turn 4 letzter Kurz-Chunk (0,662 s) wurde korrekt von Sharvard gesprochen.
- **Latenz:** Typische erste Chunks 1,40–1,89 s (erste spanische Stimmladung Turn 3 einmalig 3,59 s, direkte Übungsantwort Turn 6 2,65 s); normale Turn-Done 2,2–5,3 s. Verbrauch der 7 Turns: 6 Chats / 13.399 Tokens, 0 Fehler/Fallbacks; Header danach 71/100 Requests, 5.233 TPM-Rest (Free-Tier). Keine Geschwindigkeitsregression durch die Sprachregeln im normalen SMART-Pfad.

### ASR-Livetest (isolierte Windows-Instanz, Groq Whisper Auto + Hinweis de)
- „Ja, okay.“ → Text „Ja, okay.“, `de`, 709 ms.
- „Wie geht es dir heute?“ → Text korrekt, `de`, 901 ms.
- „Hola, ¿qué tal tu día?“ → Text korrekt, **`es`**, 775 ms.
- Fehlklassifikations-Retry (Icelandic → de) ist per Mock-Test abgedeckt; er greift nur bei Nicht-DE/ES-Erkennung.

### Produktion, Erhalt und Aufräumen
- **Deployment:** `app/config.py`, `app/tts.py`, `app/orchestrator.py`, `app/wake.py`, `app/main.py` nach `C:\Program Files\VisibleAI` (SHA-256 geprüft), Config-Migration gespeichert, `VisibleAI` neu gestartet. `/api/health` 200 ok, `/api/admin/overview` 200, `MATEO SMART` aktiv, `api_key_set=true`, Endpunkt unverändert `https://api.groq.com/openai/v1`, Schlüssel nicht in Config/Logs.
- **Erhalten:** Tailscale-/iPhone-Origin unverändert (`https://<WINDOWS-TAILNET-HOST>:8443`), `VisibleAI`/`OllamaMateo`/`Tailscale`/`sshd`/`WinDefend` laufen, Profile/Emotionen/Gedächtnis/Gespräche nicht zurückgesetzt; keine Änderungen an `mateo-view`/Rig-Assets durch diese Aufgabe; lokaler Mac-Dienst bleibt aus (kein Listener 8443).
- **Aufgeräumt:** isolierte Testinstanz Port 9443 gestoppt, temporäre Firewallregel `Mateo Lang Test 9443` und `C:\Temp\mateo_lang_data`/Hilfsskripte entfernt; Produktions-Test-WAVs gelöscht; Backup `C:\Temp\backup-lang-v55\config.json` ohne Secrets bleibt für Rollback.

## 4. Grenzen / offen
- Piper ist einsprachig; Deutsch (Thorsten) und Spanisch (Sharvard) bleiben technisch zwei männliche Sprecher. Tonhöhenverteilung, Klangfarbe und Sprechtempo wurden messbar angeglichen; ein identischer Sprecher in beiden Sprachen ist mit den lokalen Piper-Modellen nicht möglich (keine Cloud-/kostenpflichtigen Dienste). Keine menschliche Hörprobe in dieser Umgebung; die Bewertung stützt sich auf echte WAV-Analyse (F0, Zentroid, Dauer, RMS) und den Nutzer-Praxistest.
- Die erste spanische Sprachausgabe nach einem Neustart lädt das Sharvard-Modell einmalig (~1–2 s); danach ist es im Worker warm.
- TPM-Drosselung des Free-Tiers bei sehr schnellen Folgegesprächen bleibt eine externe Grenze; die Sprachregeln erhöhen den Prompt nur geringfügig (~0,1k Zeichen) und die gemessenen Erst-Chunks blieben im normalen Bereich.
- Physische iPhone-Akustikprüfung (Klang der neuen spanischen Stimme im Lautsprecher) bleibt dem Nutzer vorbehalten; Server-/Audio-/Pipeline-seitig ist der Fehler behoben und verifiziert.
