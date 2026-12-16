# MATEO SMART / GroqCloud – Integration, Live-Abnahme und Grenzen (16.12.2026)

- **Branch:** `opencode/dev`
- **Code-Commit (Groq-Fixes):** `03eddbc` (Basisintegration `3fb9966`, Doku-Nachtrag `d45d8c8`)
- **Datum der Live-Abnahme:** 16.12.2026, 16:04–16:28 CET
- **Produktionsziel:** Windows-Spooky-PC, `C:\Program Files\VisibleAI`, Dienst `VisibleAI` (Port 8443/TLS). Keine kostenpflichtigen Dienste, Kontingente oder Cloud-APIs gebucht/aktiviert; ausschließlich GroqCloud Free-Tier.

## 1. Umgesetzter Funktionsumfang

- **Betriebsmodi:** `MATEO SMART` (GroqCloud) ↔ `MATEO LOCAL` (Ollama + faster-whisper + Piper) im Admin unter „KI-Modelle → Betriebsmodus“ umschaltbar. Client zeigt den aktiven Modus als Chip `MATEO SMART` / `SMART → LOKAL` / `MATEO LOCAL` und in den Einstellungen `KI-Modus` und `Kontingent`.
- **Sprachmodell:** GroqCloud `openai/gpt-oss-120b` als bevorzugtes Modell (Fallback auf `openai/gpt-oss-20b` nur wenn 120B nicht in der Live-Modellliste ist), echtes SSE-Tokenstreaming in die TTS-Pipeline, `reasoning_effort=low`, `include_reasoning=false`. Versteckte Reasoning-Deltas werden nie vorgelesen, zählen aber als Completion-Tokens (siehe Abschnitt 4).
- **Spracherkennung:** GroqCloud `whisper-large-v3-turbo` mit `verbose_json` und **automatischer DE/ES-Erkennung** (auch wenn der lokale ASR-Hinweis `de` ist); lokaler Fallback nutzt weiterhin faster-whisper mit festem Hinweis.
- **Stimme/Tempo:** bestehende Piper-Stimme unverändert; im SMART-Betrieb natürliches Tempo `smart.tts_tempo=1.0`, im lokalen/gefallenen Betrieb weiterhin `personality.tts_tempo=1.75`.
- **Fallback:** Bei 429/Rate-Limit, 401/Auth, Timeout, Netzwerk-/Serverfehler oder aktivem Cooldown vor dem ersten Token fällt MATEO transparent auf das lokale Modell (Ollama) bzw. lokale ASR zurück. `LLMClient.complete_chat()` bleibt lokal (Gedächtnisextraktion u. ä. werden nicht an GroqCloud gesendet).
- **Admin-UI:** Karte „MATEO SMART / MATEO LOCAL“ mit Moduswahl, maskiertem API-Schlüssel-Feld (`type=password`, `autocomplete=new-password`, nur `api_key_set`), Entfernen-Schalter, ausdrücklicher Freigabe für externe Verarbeitung, Modell-/ASR-Auswahl, Temperatur/Max-Tokens/Reasoning/TTS-Tempo, Status-/Verbrauchs-/Kontingentanzeige, Buttons für Verbindungstest, Modell-/Kontingent-Refresh, Status-Refresh und Zähler-Reset.
- **Sicherheit/Datenschutz:** Schlüssel liegt ausschließlich serverseitig in `C:\Program Files\VisibleAI\data\secrets.json` unter `groq_api_key` – nie in `config.json`, Git, Logs, Admin-Antworten oder Client. Endpunkt fest auf `https://api.groq.com/openai/v1`; Chat, ASR, Modelle und Test sind fail-closed an ausdrückliche Freigabe + Endpunktbindung + Schlüssel gebunden. Admin-Sanitizer entfernt Schlüssel-Felder, setzt `api_key_set` und erzwingt bei fehlender Freigabe/Schlüssel `mode=local`.
- **Verbrauch/Limits:** `data/groq_usage.json` speichert Tages-/Gesamtzähler (Chat, ASR, Modelle, Fehler, Fallbacks, Quota-Fehler, Tokens) sowie die zuletzt von GroqCloud gelieferten `x-ratelimit-*`-Header und Cooldown; auch vorzeitig beendete Streams (Satzbegrenzung) werden seit `03eddbc` korrekt gezählt.

## 2. Live-Verfügbarkeit auf dem Spooky-PC (Free-Tier-Konto)

Am 16.12.2026 über die Admin-Funktionen `/api/admin/groq/models` und `/api/admin/groq/test` live abgefragt (mit maskiert gespeichertem Schlüssel, keine Ausgabe des Schlüssels):

- **Modellliste (11 Modelle):** `openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `openai/gpt-oss-safeguard-20b`, `whisper-large-v3-turbo`, `whisper-large-v3`, `qwen/qwen3.8-27b`, `allam-2-7b`, `canopylabs/orpheus-arabic-saudi`, `canopylabs/orpheus-v1-english`, `meta-llama/llama-prompt-guard-2-22m`, `meta-llama/llama-prompt-guard-2-86m`.
- **Bevorzugtes Modell:** `openai/gpt-oss-120b` **verfügbar** und aktiv.
- **ASR:** `whisper-large-v3-turbo` **verfügbar** und aktiv.
- **Verbindungstest:** `ok=true`, Antwort `Bereit`, Modell `openai/gpt-oss-120b`; Latenz inkl. Modellliste + Chat-Completion 1.294 ms (Produktion) bzw. 1.331 ms (isolierte Instanz). Der Test nutzt seit `03eddbc` `max_tokens=64`; zuvor hatte `max_tokens=12` bei GPT-OSS wegen 12 versteckter Reasoning-Tokens eine leere Antwort geliefert und wurde korrigiert/abgesichert.

## 3. Beobachtete Free-Tier-Limits (Live-Header)

Die App liest die tatsächlichen Limit-Header pro Antwort und zeigt sie im Admin/Client an. Für dieses Free-Tier-Konto wurden am 16.12.2026 beobachtet:

| Header | Beobachteter Wert | Bedeutung |
|---|---|---|
| `x-ratelimit-limit-requests` | **100** | Request-Obergrenze des Kontos (nicht 1.000; die App hartcodiert keine Quote) |
| `x-ratelimit-remaining-requests` | 99 → 74 im Verlauf der Abnahme | nach Abnahme verbleibend ~74/100 laut Header |
| `x-ratelimit-reset-requests` | variabel, z. B. `14m24s` bis `6h14m24s` | Reset-/Rolling-Fenster laut GroqCloud |
| `x-ratelimit-limit-tokens` | **8.000** | Tokens pro Minute (TPM) |
| `x-ratelimit-remaining-tokens` | z. B. 7.887 → 5.222 | momentan verbleibende TPM |
| `x-ratelimit-reset-tokens` | typ. ~1–25 s | TPM-Reset |

Wichtig: Die lokalen Verbrauchszähler der Produktion wurden nach der Abnahme per Admin-Reset auf 0 gesetzt; **das reale GroqCloud-Kontingent wird dadurch nicht zurückgesetzt** (Header zeigte zuletzt ca. 74 von 100 Requests verbleibend). Free-Tier-Limits können sich seitens Groq ändern; die App zeigt stets die live empfangenen Header. Es wurden keine kostenpflichtigen Upgrades oder Zusatzkontingente gebucht.

## 4. Direkte Live-Messungen (GroqCloud-API, minimaler Prompt)

- **Deutsch:** erster Content-Delta nach **151,3 ms**, Gesamtantwort **231,0 ms**, 60 Completion-Tokens inkl. **15 Reasoning-Tokens** (142 Prompt-Tokens).
- **Spanisch:** erster Content-Delta nach **229,5 ms**, Gesamtantwort **311,6 ms**, 61 Completion-Tokens inkl. **14 Reasoning-Tokens** (138 Prompt-Tokens).
- **Nonstream-Test „Bereit“:** **265,7 ms**, 23 Completion-Tokens inkl. 12 Reasoning-Tokens.
- Die Antworten waren in der geforderten Sprache; Reasoning-Deltas wurden nicht an den Client/TTS ausgegeben. Reasoning-Tokens erhöhen den Tokenverbrauch und müssen bei `max_tokens` berücksichtigt werden.

## 5. Echte Sprach-Gesprächsrunden (Windows, isolierte Instanz, frischer Datenstand)

**Aufbau:** isolierte Instanz auf dem Spooky-PC (Port 9443, frisches `VISIBLE_DATA`, produktive App-Version/Modelle, temporärer serverseitiger Schlüssel, keine Produktionsgespräche/-erinnerungen berührt), echter Headless-Edge/Chromium 390×844 auf dem Mac gegen die Windows-Instanz, synthetische Piper-Fragen als MediaStream, **10 Runden = 7 Deutsch + 3 Spanisch** (feste DE/ES-Fragen aus `tests/voice_conversation_bench.py`). Dies ist ein Browser-/Audio-Injektions-Benchmark, **keine** akustische iPhone-/Tailscale-Abnahme und keine menschliche Hörprobe. Evidenz: `docs/groq_smart_v55.json`.

### Ergebnis (finaler Build `03eddbc`, 10/10 Runden OK)

| Kennzahl | Wert |
|---|---|
| Runden OK | **10/10** (7 DE, 3 ES) |
| EOS → erster hörbarer Ton | Median **3.931,2 ms**, Mean 5.115,5 ms, p95 16.559,9 ms, Min 3.460 ms, Max 16.559,9 ms |
| EOS → hörbar ohne R10-Ausreißer (9 Runden) | Median **3.800,8 ms**, Mean 3.843,9 ms, Max 4.369 ms |
| User-Text → erster hörbarer Ton | Median **2.424,7 ms** (typisch 2.109–2.962 ms, Max 11.045,9 ms in R10) |
| EOS → Recorder-Stop | Median 506,5 ms |
| ASR (Groq) | Median **845 ms** (typisch ~0,72–0,98 s; R10 5.051 ms) |
| User-Text → erster TTS-Chunk | Median **1.748,5 ms** (typisch 1.433–2.286 ms; R10 10.372 ms) |
| Erster Chunk → hörender Ton | Median 676,0 ms (Audio geplant 656,0 ms) |
| Turn-Done | Median **4.480 ms**, Mean 6.016,1 ms, Max 16.401 ms |
| Antwort-Audio (Piper, Tempo 1,0) | Median **9,9 s** (Min 5,3 s, Max 11,8 s) |
| Geplante Audio-Lücken (>40 ms) | **0** (0 ms, 0 Runden) |
| Rig-Lücken / Audio-Rig-Drift | **0 / 0 ms** |
| Hörbare Segmentgrenzen (Lead 20 ms + Trail 30 ms) | 42 Grenzen, gesamt 2.067,5 ms, Max 50 ms (gewollte Schutzmarge, keine Unterbrechung) |
| Listen-Timeouts | 0 |

**Vergleich zur lokalen Referenz (V5.4, 30 Runden, gleicher Host, anderer Lauf/Build):** EOS → erster hörbarer Ton Median **10.064,5 ms**, Antwort-Audio Median 8,0 s (Tempo 1,75), Turn-Done Median 10.294,5 ms. Der SMART-Pfad ist damit im Median ca. **6,1 s (~61 %) schneller bis zum ersten hörbaren Ton**; das 1–3-s-Ziel wird ab Ende der Nutzerrede mit ~3,9 s typisch knapp verfehlt, ab Vorliegen des User-Texts mit ~2,4 s Median erreicht.

**R10-Ausreißer (16,56 s EOS → hörbar):** keine Fehlermeldung, kein Fallback; ASR brauchte 3,40 s (Wall 4,04 s) und der Chat-Stream 8,46 s (45 Chunks) bei 2.768 Tokens. Der Turn lag am Ende einer schnellen Folge von 10 Runden mit insgesamt ~21,5k Tokens in ~2,5 Minuten und damit nahe am **8.000-TPM-Limit**; die Verzögerung ist plausibel TPM-Drosselung/Queue bei GroqCloud (nicht durch die App-Fallbacklogik verursacht, da kein 429/Fehler auftrat). Bei Überschreitung/429 greift der lokale Fallback, der deutlich langsamer ist (siehe Abschnitt 6).

**Qualität/Sprache:** Alle 10 Antworten waren in der Zielsprache (DE-Runden Deutsch, ES-Runden Spanisch); ASR erkannte die spanischen Runden trotz lokalem `de`-Hinweis korrekt als `es`. Antworten wirkten persönlicher/kohärenter als das lokale 1,5B-Modell; die Satzbegrenzung (2 Sätze, max. ~210–280 Zeichen) wurde nach `03eddbc` an vollständigen Satzgrenzen beendet (keine abgeschnittenen Wortreste wie zuvor „Was dir“ oder „graci as“). Verbleibende Modellgrenzen: gelegentliche Grammatik-/Wiederholungsfehler (z. B. R06 „Und du hast du ein Lieblingsgericht…“), erfundene Alltagsgeschichten als Rollenspiel-Persona, teils lange Schachtelsätze; keine menschliche Hörprobe.

## 6. Live-Fallback-Test (isolierte Windows-Instanz, absichtlich ungültiger Schlüssel)

In der isolierten Testinstanz wurde der Schlüssel auf einen ungültigen Testwert gesetzt (Produktion unberührt) und jeweils ein echter Aufruf ausgelöst:

- **ASR:** `/api/transcribe` → GroqCloud 401 (`auth`) → automatischer lokaler Fallback mit faster-whisper: HTTP 200, `engine=local-fallback`, `fallback_reason=auth`, Text „Hi, wie geht es dir heute?“, Gesamt **2.294 ms**; Status danach `MATEO LOCAL`, Cooldown 28,3 s, `fallbacks_asr=1`, `errors=1`.
- **Chat:** Nach Cooldown-Reset über die Admin-Konfiguration → WebSocket `user_text` → GroqCloud 401 (`auth`) → automatischer lokaler Ollama-Fallback: Antwort „Hey! Wie geht's dir auch so?“ in **33,6 s** (1 Chunk), `fallbacks_llm=1`, `last_error_kind=auth`, `last_error_status=401`; danach Cooldown abgelaufen. Der lokale Fallback funktioniert, ist auf dem Celeron aber deutlich langsamer und qualitativ schwächer als SMART.
- Unit-/Mock-Tests decken zusätzlich 429-Rate-Limit, Netzwerkfehler und vorzeitiges Stream-Ende ab.

## 7. Tests, Deployment und Aufräumen

- **Tests (frisches `VISIBLE_DATA`):** kompletter Unit-Lauf `unittest discover -s tests -p 'test_*.py'` → **153/153 grün** (16:28). Neue/erweiterte Tests in `tests/test_groq_cloud.py`: Consent-/Key-Fail-closed, Secret-Maskierung, SSE-Streaming + Reasoning-Filter, frühes Stream-Ende zählt Verbrauch, bevorzugtes Modell/Fallback, ASR-Auto-Erkennung + lokaler Fallback, Testprobe `max_tokens≥64`, Satzbegrenzung/Unicode-Leerzeichen, UI-/Static-Sync.
- **Produktion:** Dateien `app/groq_cloud.py` (`03eddbc`-Hash `fea72c803c34…`), `app/main.py` (`b3020c7415c7…`), `app/orchestrator.py` (`54a7c5afeed9…`) nach `C:\Program Files\VisibleAI` übertragen; Dienst `VisibleAI` am 16.12.2026 um **16:27** neu gestartet; `/api/health` 200 ok, `VisibleAI`, `OllamaMateo`, `Tailscale`, `sshd`, `WinDefend` Running; `/api/admin/groq/test` → ok/„Bereit“, `MATEO SMART` aktiv, `api_key_set=true`, Endpunkt `https://api.groq.com/openai/v1`; authentifizierte `/api/client/config` liefert `smart.active=true`; Admin-Konfiguration enthält keinen Schlüssel.
- **Sicherheitsprüfung:** Produktionsschlüssel nicht in `config.json`, Logs oder temporären Dateien; keine `gsk_`-Literale in Logs/Konfiguration; keine Secrets in Git/Doku/Evidenz-JSON (Evidenz-Host auf `<test-host>` anonymisiert).
- **Aufräumen:** isolierte Testinstanz (Port 9443) gestoppt, temporäre Firewallregel `Mateo Groq Test 9443` entfernt, Testdaten `C:\Temp\mateo_groq_data` und temporäre Skripte/Exporte gelöscht, lokale Mac-Testkopien (nur Pairing-Token/CA, kein Groq-Schlüssel) entfernt. Produktions-`data/` sonst unberührt; keine Produktionsgespräche exportiert.
- **Lokale Verbrauchszähler:** nach Abnahme in Produktion zurückgesetzt (Anzeige startet bei 0; reale Groq-Quote bleibt ~74/100 laut letztem Header).

## 8. Offene Punkte / Grenzen

- **Echte iPhone-13-Abnahme** über Tailscale (Mikrofon, Akustik, Echo/Barge-in, tatsächliche Wiedergabelatenz) bleibt offen; Browser-/Audio-Injektion und Windows-Messungen ersetzen das nicht. PWA auf dem iPhone ggf. neu laden (v22).
- **TPM-Drosselung:** Bei sehr schnellen Folgegesprächen mit reichem Prompt (~1,6–2,8k Tokens/Anfrage) kann das 8.000-TPM-Limit die Latenz erhöhen (R10-Ausreißer); bei 429/Fehlern greift der lokale Fallback. Free-Tier-Requestlimit lag live bei 100 (Header), nicht bei den allgemein dokumentierten 1.000.
- **Modellqualität:** GPT-OSS 120B ist deutlich besser als das lokale 1,5B-Modell, aber kein perfekter Gesprächspartner; gelegentliche Grammatik-/Wiederholungsfehler und lange Sätze bleiben möglich. Satzbegrenzung ist bewusst auf 2 (max. 3 auf Wunsch) Sätze begrenzt.
- **IONOS/externe Anbieter:** weiterhin nicht live getestet (keine kostenpflichtigen Aufrufe); GroqCloud ist der einzige live aktivierte externe Pfad.
- **Keine menschliche Hörprobe / keine akustische Bewertung** der Piper-Ausgabe in dieser Abnahme; Audio-/Timeline-Werte sind numerisch und per WAV-/Browser-Harness gemessen.
