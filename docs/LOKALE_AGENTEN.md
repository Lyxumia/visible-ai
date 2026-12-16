# Lokale OpenCode-Agenten über LM Studio

**Stand:** 16.12.2026 · Branch `opencode/dev` · Ziel: externes OpenCode-Tokenkontingent durch lokale, kostenlose Entwicklungsagenten über die vorhandene LM-Studio-Installation reduzieren.
**Hardware:** MacBook Air M3, 8 CPU-Kerne, 10 GPU-Kerne, 16 GB Unified Memory, macOS.
**Nicht geändert:** Mateo-Identität, Stimme, Mastergesicht, Produktionskonfiguration, `data/`-Inhalte, bestehende externe Agenten.

## 1. Ausgangszustand

### 1.1 LM Studio

- LM Studio 0.4.29+2, lokaler Server auf `http://127.0.0.1:1234` (nur Loopback), MLX-Runtime `mlx-llm-mac-arm64-apple-metal-advsimd@1.16.0` als ausgewählte Engine; zusätzlich llama.cpp-Metal-Backends 2.86.1/2.87.0 vorhanden.
- Sieben Modelle, 31,53 GB (davon 6 LLM/VLM + 1 Embedding):

| Modell-ID | Größe | Architektur | Bild | Tool-Use |
|---|---:|---|---|---|
| `gemma-4-12b-it-mlx` | 6,77 GB | gemma4_unified (MLX 4-bit) | ja | ja |
| `ministral-3-14b-instruct-2512` | 8,46 GB | mistral3 (MLX 4-bit) | ja | ja |
| `qwen3-vl-4b-instruct-mlx` | 3,11 GB | qwen3_vl (MLX 4-bit) | ja | ja |
| `mimo-v2.6-distill-qwen-9b-optiq` | 7,12 GB | qwen3_5 (MLX 4-bit) | nein | nein |
| `nvidia-nemotron-3.5-bolt-e4b-mlx` | 4,23 GB | gemma4 (MLX 4-bit) | nein | ja |
| `qwen2.5-coder-3b-instruct-mlx` | 1,75 GB | qwen2 (MLX 4-bit) | nein | nein |
| `text-embedding-nomic-embed-text-v1.5` | 84 MB | nomic-bert (GGUF) | nein | nein |

### 1.2 OpenCode

- Aktive Desktop-Instanz: OpenCode V2.3.2 mit Hintergrunddienst; Projektkonfiguration `opencode.jsonc` nutzt V2-Syntax (`permissions`).
- Der separate CLI-Binary im Pfad ist OpenCode 1.19.6 und lehnt die vorhandene V2-Konfiguration ab (`V2 permissions are not supported by OpenCode V1`). Das war bereits vor dieser Änderung so; V2-Desktop bzw. V2-CLI ist die maßgebliche Umgebung.
- Bestehende Subagenten liefen extern: `mateo-implementation` (`opencode-go/deepseek-v4-pro`), `mateo-routine` (`opencode/deepseek-v4.1-flash-free`), `mateo-visual` (`opencode-go/gemini-4-argon`, edit deny), `mateo-review` (`opencode-go/claude-haiku-5-5`, edit deny), `mateo-alternatives` (`opencode-go/glm-5.4`). Hauptmodell: `openai/gpt-6.2-sol`.
- LM Studio war über die automatische lokale Discovery bereits als Provider `lmstudio/*` sichtbar, wurde aber von keinem Agenten genutzt.
- Fehlerhafte Discovery-Grenzen: OpenCode meldete für die meisten LM-Studio-Modelle 262.144 Kontexttokens und 32.000 Ausgabetokens, obwohl LM Studio vor der Optimierung per JIT tatsächlich mit 8.192 Kontexttokens lud (z. B. `qwen3-vl-4b-instruct-mlx`: Discovery 262.144, geladen 8.192).

### 1.3 Tatsächlich lokal vs. extern verbrauchte Entwicklungsarbeit

OpenCode-Statistik (`stats --all --models`, Stand 16.12.2026, inklusive dieser Sitzung):

| Umfang | Schritte gesamt | lokal (LM Studio + Ollama) | extern |
|---|---:|---:|---:|
| Alle Projekte | 39.847 | 102 (0,26 %) | 39.745 (99,74 %) |
| Projekt „Visible AI“ | 7.095 | 0 | 7.095 |
| Letzte 7 Tage | 16.881 | 0 | 16.881 |

Lokale Läufe waren nur kleine Einzelfälle: LM Studio Nemotron 53 Schritte, Qwen2.5-Coder 2, MiMo 2, Spark 3 (nicht mehr vorhanden); Ollama MiMo 41, Qwen3.5 4B 1. Der weit überwiegende Teil der Entwicklung (DeepSeek V4.1 Flash/Pro, GLM, Claude Haiku, Gemini usw.) verbrauchte externes Kontingent. Die automatische LM-Studio-Anbindung allein hat also noch keine nennenswerte Einsparung erzeugt.

## 2. Entscheidung zu Qwen3.5 9B

### 2.1 Prüfung der vorhandenen Modelle

Sechs vorhandene LLM/VLM-Modelle wurden nacheinander (jeweils genau ein Modell geladen) auf realen Aufgaben aus MATEO VIEW geprüft: Programmierung (`fit_crop` robust machen), Blender-5.3-bpy (Layered Actions/Lineare Keyframes), Godot-4.7-GDScript (Wave/Input), Fehlerbehebung (echtes Android-Export-Log), Tests (`unittest` für `sheet()`), Dokumentation (ehrliche Grenzen) und bei VLMs Bildanalyse (`character_compare_fullbody.png`).

| Vorhandenes Modell | Beobachtung in der Praxisprüfung | Eignung als lokaler Agent |
|---|---|---|
| `nvidia-nemotron-3.5-bolt-e4b-mlx` | Schnell (ca. 18–23 tok/s), Debugging/Doku brauchbar; Programmierung nur teilweise; Blender/Godot-APIs falsch bzw. erfunden; lange Codeantworten abgeschnitten; keine Bildanalyse | Nicht ausreichend für Code-/Blender-/Godot-Agent |
| `qwen3-vl-4b-instruct-mlx` | Bildanalyse, Debugging, Doku gut; Programmierung ok; Blender/Godot/Tests mit falschen APIs bzw. falscher Testimplementierung; langsam bei Bild | Nur für Bildanalyse/Doku/Debugging brauchbar, nicht für Code-Agenten |
| `qwen2.5-coder-3b-instruct-mlx` | Kein Tool-Use; zwei Aufgaben mit „Model unloaded“ abgebrochen; Programmierung oberflächlich, Tests falsch | Nicht ausreichend |
| `gemma-4-12b-it-mlx` | Programmierung, Debugging, Doku gut; Bild/Tool-Use vorhanden; aber nur ca. 5–7 tok/s, Blender mit falschen Feldern (`key_frames`/`frame`), Godot mit ungültiger API und abgeschnitten | Qualität/Speed für agentische Entwicklungsaufgaben nicht ausreichend |
| `ministral-3-14b-instruct-2512` | Sehr langsam (ca. 4–6 tok/s); Programmierung verändert Randfallverhalten (lehnt außerhalb liegende Crops ab statt zu klemmen); Blender/Godot mit falschen APIs (`blend_time`, `is_touch`, falsche Input-Signaturen) | Nicht ausreichend |
| `mimo-v2.6-distill-qwen-9b-optiq` | Laut LM-Studio-Metadaten Text-only ohne Tool-Use; damit nicht für Werkzeug-Subagenten geeignet | Nicht ausreichend |
| `text-embedding-nomic-embed-text-v1.5` | Embedding-Modell | Nicht relevant |

### 2.2 Ergebnis der Qwen3.5-9B-Prüfung

- In LM Studio verfügbar als `qwen/qwen3.5-9b` (MLX-4bit, 9B dense, Architektur `qwen3_5`, 5,98 GB). Metadaten: Bild ja, Tool-Use ja, Kontext max. 262.144; Denkmodus standardmäßig an.
- Da die vorhandenen Modelle die agentischen Code-, Blender- und Godot-Aufgaben nicht ausreichend erfüllten, wurde **Qwen3.5 9B über `lms get qwen/qwen3.5-9b --mlx -y` in LM Studio installiert**.
- Speicher: 5,98 GB zusätzlich (Budget max. 10 GB), Gesamtbestand danach 8 Modelle / 37,51 GB; keine doppelten Downloads oder zusätzliche Runtime.
- Denkmodus: In OpenCode wird `reasoning_effort: "none"` als Request-Body gesetzt; mit Standarddenken verbrauchte das Modell bei einer Kurzantwort das gesamte Tokenbudget nur im Reasoning und lieferte keinen Antworttext. Ohne Denken antwortete es direkt (ca. 0,45 s für „OK“).
- Praxistauglichkeit: In der Einzelaufgabenprüfung ca. 8–15 tok/s (schneller als Gemma/Ministral, langsamer als die kleinen 3–4B-Modelle), Bildanalyse und Doku sehr gut; Code-/Blender-/Godot-Rohantworten enthalten bei komplexen APIs noch Fehler, die der Agent mit Werkzeugzugriff und echten Prüfläufen korrigieren muss (siehe Abschnitt 5).

## 3. Lokale Agenten und gezielte Delegation

### 3.1 Konfigurierte Agenten (`opencode.jsonc`)

Alle sieben lokalen Subagenten nutzen dasselbe Modell `lmstudio/qwen/qwen3.5-9b` mit `context: 32768`, `output: 2048` und `reasoning_effort: "none"`. Sie sind zusätzlich zu den unveränderten externen Agenten definiert.

| Agent-ID | Aufgabe | Modus/Besonderheit |
|---|---|---|
| `local-programming` | Klar abgegrenzte Code-Änderungen, Bugfixes, Refactorings, Skripte | Subagent, 12 Schritte, Edit/Shell erlaubt; Schreibschutz für `data/`, `certs/`, `tmp/`, `assets/`, `.env*` |
| `local-blender` | bpy-/MPFB2-Skripte, Headless-Blender-Prüfungen, .blend-Inspektionen | Subagent, 12 Schritte; verlangt echte Headless-Blender-Prüfung statt API-Raten |
| `local-godot` | GDScript, Szenen, `project.godot`, Godot-4.7.2-Tests | Subagent, 12 Schritte; 800×1280/Mobile-first; keine erfundene Geräteabnahme |
| `local-image-analysis` | Echte Renderings/Screenshots/Kontaktbögen lesen und beurteilen | Subagent, 5 Schritte, **read-only** (Edit, Shell, Subagent verboten) |
| `local-debugging` | Logs/Fehlermeldungen/Bugs diagnostizieren, minimale Korrektur | Subagent, 10 Schritte; erst reproduzieren, dann ändern |
| `local-tests` | unittest/Regressionstests schreiben, lokal ausführen, ehrlich berichten | Subagent, 10 Schritte; standardmäßig nur Testdateien ändern |
| `local-docs` | README/Doku/Docstrings knapp und wahrheitsgemäß aktualisieren | Subagent, 6 Schritte; offene Punkte statt erfundener Abnahmen |

Zusätzliche Leitlinien in `AGENTS.md` (Abschnitt 6) weisen DeepSeek/externe Hauptagenten an, passende Teilaufgaben gezielt per `subagent`-Tool an diese lokalen Agenten zu delegieren, Ergebnisse zu prüfen und keine mehreren verschiedenen lokalen Modelle parallel zu laden. Komplexe Architektur-/Identitätsentscheidungen und die finale visuelle/Geräteabnahme bleiben beim Haupt- bzw. Review-Agenten.

### 3.2 Delegationsweg

- Hauptagent (DeepSeek) ruft das `subagent`-Tool mit einer der oben genannten Agent-IDs auf.
- Der Subagent erhält eine eigene Session, liest die nötigen Projektdateien mit den normalen Tools und nutzt LM Studio lokal (`lmstudio/qwen/qwen3.5-9b`).
- Ergebnisse werden als Bericht an den Hauptagenten zurückgegeben und dort geprüft; lokale Agenten starten keine weiteren Subagenten (`subagent` deny) und ändern keine geschützten Pfade.

## 4. Metal, Kontextgröße und Speicher

- **Metal:** LM Studio nutzt die MLX-Metal-Engine (Survey: Apple M3 Metal, 11,84 GiB VRAM-Budget); keine weitere Runtime installiert. Die MLX-Engine lädt `qwen/qwen3.5-9b` nativ über Metal (Modellgröße 5,98 GB; Ladezeit kalt ca. 7 s).
- **Kontextgröße:** LM Studio `defaultContextLength` wurde von 8.192 über 16.384 auf **32.768 Tokens** erhöht; OpenCode begrenzt die lokalen Modelle konsistent auf `context: 32768`, `output: 2048`.
  - Grund: Ein erster realer Subagent-Test mit 8.192 Tokens schlug fehl. Der OpenCode-V2-Subagent benötigt allein für System-/Tool-/Projektanweisungen ca. 5.840 Eingabetokens; bei 8.192 Kontext und 2.048 Ausgabelimit lief die automatische Kompaktierung sofort an und endete mit `Nothing to compact yet`. Mit 16.384 Tokens liefen kurze Aufgaben, aber der Godot-Agent mit vollem Datei-Read und langem Zwischenstand traf die Kompaktierungsgrenze und scheiterte mit `Compaction summary did not match the required template`. Mit **32.768 Tokens** (ca. 30.720 nutzbare Eingabe) bleibt ausreichend Raum für Projektanweisungen, Tool-Ergebnisse und Antwort.
  - Die Discovery von OpenCode meldet für LM Studio fälschlich bis zu 262.144 Kontexttokens; die expliziten Modell-Overrides in `opencode.jsonc` verhindern Überläufe und falsche Kompaktierung.
- **Speicher/Single-Model:**
  - `developer.unloadPreviousJITModelOnLoad = true` und `chat.unloadPreviousModelOnSelect = true` sind aktiv; LM Studio lädt beim JIT-Wechsel das vorherige Modell automatisch ab (Auto-Evict).
  - `jitModelTTL` wurde von 3.600 s auf **1.800 s (30 min)** reduziert, damit ein ungenutztes lokales Modell schneller aus dem Speicher weicht.
  - Alle sieben lokalen Agenten verwenden dasselbe Modell; im Normalbetrieb ist höchstens eine Qwen-Instanz geladen. `lms ps` zeigte während der Tests jeweils genau ein Modell (final geladen: `qwen/qwen3.5-9b`, MLX, 32.768 Kontext, 4 parallele Standardslots, TTL 30 min).
  - `lms load --estimate-only qwen/qwen3.5-9b --context-length 32768 --parallel 1 --gpu max` schätzt 7,79 GiB; auf dem 16-GB-Mac blieb während der Läufe ausreichend freier Speicher. Für manuelles Vorladen mit nur einem Slot: `lms load qwen/qwen3.5-9b --context-length 32768 --parallel 1 --gpu max --ttl 1800` (JIT nutzt die Standard-Parallelität 4).

## 5. Praxisprüfung

## 5. Praxisprüfung

### 5.1 Delegation aus der DeepSeek-Hauptsession

Alle sieben lokalen Agenten wurden aus der laufenden DeepSeek-V4.1-Flash-Hauptsession über das `subagent`-Tool aufgerufen; jeder Lauf nutzte ausschließlich das lokale `lmstudio/qwen/qwen3.5-9b` und las die genannten Projektdateien mit den normalen Tools. Während der Läufe war jeweils genau eine Qwen-Instanz geladen; nach Abschluss wurde das Modell entladen (JIT lädt bei Bedarf automatisch).

| Agent | Realer Testauftrag | Ergebnis | Ehrliche Grenze |
|---|---|---|---|
| `local-programming` | `make_fullbody_compare.py` lesen, `fit_crop` auf Randfälle prüfen, Korrektur skizzieren | Gelungen: Datei gelesen, per `execute` inspiziert, leere Box/Division durch null/negative Zielhöhe erkannt und Korrektur geliefert | Analyse teils unpräzise; z. B. wurde für `height==0` ein leeres Bild statt `ValueError` vorgeschlagen; Review nötig |
| `local-image-analysis` | `character_compare_fullbody.png` mit `read` analysieren | Gelungen: links echtes Master-Foto, rechts 3D-Godot-Prototyp, drei sichtbare Unterschiede (Gesicht, Frisur, Pose/Kleidung), korrekte Prototyp-Begründung | Keine visuelle Endabnahme; nur beschreibende Prüfung |
| `local-debugging` | `android_export_attempt.txt` analysieren | Gelungen: Ursache und fehlende Komponenten/Pfade korrekt erkannt | Einzelne Behebungsschritte (z. B. `godotexportpresets`) waren nicht verifiziert und teils unklar |
| `local-tests` | `make_contact_sheets.py` lesen, drei unittest-Fälle nennen | Gelungen: Fälle und erwartete Größen `(2*cell_w, cell_h+label_h)` bzw. `(1*cell_w, cell_h+label_h)` korrekt | Test-Skizze enthielt Platzhalter (`TempPath`) und nicht direkt lauffähigen Datei-Open-Code; als Entwurf nutzbar |
| `local-docs` | `mateo-view/README.md` ehrliche Grenzen zusammenfassen | Gelungen: vier korrekte Kernpunkte (Zielgerät/APK, Identität, Haare, Mimik) | Fügte eine nicht belegte Zusatzbehauptung hinzu („keine Apple-Vision-Kompatibilität“); vor Übernahme prüfen |
| `local-godot` | `main.gd` (`trigger_wave`, `_unhandled_input`, `_on_animation_finished`) prüfen | Erst mit 8.192 Kontext: Kompaktierungsfehler. Mit 16.384: versuchte trotz Leseauftrag `edit` (fehlgeschlagen, keine Änderung) und behauptete fälschlich falsche `play`-Signatur. Nach 32.768 + verifizierter Projekt-API im Systemprompt: Kurzantwort „korrekt“, allerdings mit falscher Typbegründung (String statt Float) | Für Godot-API nicht blind vertrauen; Änderungen immer mit echtem Headless-Godot-Test verifizieren |
| `local-blender` | `mpfb_animations.py` (`_set_linear`, `_key_all`) prüfen | Erstlauf behauptete fälschlich, `Action.layers` existiere in Blender 5.3 nicht. Nach Aufnahme der verifizierten Projekt-API in den Systemprompt: Kurzantwort korrekt | Modellwissen ist für Blender 5.3 veraltet; nur mit Projekt-API-Hinweis und echtem Headless-Check einsetzen |

### 5.2 Verifizierte API-Gegenprobe

Die Abweichungen der lokalen Agenten wurden mit echten lokalen Headless-Läufen geprüft (nur lesend, keine Repo-Änderung):

- **Blender 5.3.0** auf `mateo-view/blender/mateo_view.blend`: `Action.layers` vorhanden (`layers=1`), Strip-Typ `KEYFRAME`, `channelbags` vorhanden, `fcurves` mit `keyframe_points` (241 Punkte, Interpolation `LINEAR`, `co=(0.0, 1.0)`). Die bestehende Projekt-Iteration in `mpfb_animations.py` ist damit korrekt; die erste Agentenbehauptung war falsch.
- **Godot 4.7.2** (`ClassDB.class_get_method_list("AnimationPlayer")`): `play` hat die Argumente `name, custom_blend, custom_speed, from_end`. `_anim.play(WAVE_ANIM, WAVE_BLEND_IN)` ist damit korrekt für Blend-In.
- **Denkmodus-Test:** mit standardmäßig aktivem Thinking lief eine kurze Qwen-Anfrage 250,9 s und verbrauchte 1.400 Tokens vollständig im Reasoning ohne Antworttext; deshalb bleibt `reasoning_effort: "none"` gesetzt.

### 5.3 Tatsächliche lokale Tokennutzung und Einsparung

OpenCode-Statistik nach allen Praxistests (inkl. der lokal ausgeführten Test- und Wiederholungsläufe):

| Kennzahl | Wert |
|---|---:|
| Lokal abgewickelte Schritte mit `lmstudio/qwen/qwen3.5-9b` | 23 Schritte |
| Lokal abgewickelte Eingabetokens | 200.876 |
| Lokal abgewickelte Ausgabetokens | 5.314 |
| Reasoning-Tokens lokal | 0 |
| Projekt „Visible AI“ vorher lokal | 0 Schritte |
| Gesamtprojekt nach Tests | 7.807 Schritte, davon 23 lokal (0,29 %) |

Damit wurden die 200.876 Eingabe- und 5.314 Ausgabetokens der sieben Delegationsläufe tatsächlich lokal verarbeitet und fielen nicht als externe Provider-Nutzung an. Die externe Hauptsession trägt weiterhin den Orchestrierungs-Overhead; eine separat gemessene externe Baseline für dieselben Aufgaben oder eine Geldbetragsersparnis wurde nicht erhoben. Wegen der festen Prompt-/Tool-Basis von ca. 5.840 Tokens und der auf dem 16-GB-M3 beobachteten Prompt-Verarbeitung (ca. 60–100 s pro neuer Subagent-Session, 8–15 tok/s Generierung) lohnen sich lokale Agenten vor allem für längere Lese-, Analyse-, Bild-, Log-, Testentwurfs- und Doku-Aufgaben, nicht für triviale Kurzfragen.

### 5.4 Empfehlung für den Einsatz

- Lokale Agenten für klar abgegrenzte, gut prüfbare Entwurfs-/Analysearbeiten und zum Sparen externer Tokens einsetzen; Ergebnisse vor Übernahme prüfen.
- Blender-/Godot-Änderungen nur mit verpflichtendem echtem Headless-Test (Blender/Godot) und bei API-Fragen mit den oben verifizierten Projekt-API-Hinweisen; die lokalen Agenten sind hier Unterstützung, kein Ersatz für Prüfung.
- Keine parallelen Aufrufe verschiedener lokaler Modelle; alle Agenten verwenden dasselbe Qwen-Modell. Bei Speicherknappheit `lms unload --all` oder TTL 30 min wirken lassen.

## 6. Grenzen, offene Punkte und Reproduktion

- Keine reale visuelle oder Geräteabnahme: Die Prüfungen sind technische Text-/Tool-/API-Tests auf dem Mac; sie ersetzen weder Godot-/Blender-Sichtprüfung noch iPhone-/Android-Zielgerätetests.
- Der V1-CLI-Binary `opencode` 1.19.6 bleibt mit der bestehenden V2-Projektkonfiguration inkompatibel; die Konfiguration wurde nicht auf V1 zurückgebaut.
- Lokale Modelle sind kleiner als externe Spitzenmodelle; komplexe Architektur-, Identitäts- und Sicherheitsentscheidungen sowie die finale Abnahme bleiben beim Haupt-/Review-Agenten.
- Die Statistik umfasst auch die aktuelle Sitzung und ist eine OpenCode-interne Zählung, keine Abrechnung.
- Reproduktion (Beispiele, ohne personenbezogene Pfade):
  - `lms ls`, `lms ps`, `lms server status`, `lms runtime ls`
  - `opencode debug config`, `opencode debug agents`, `opencode models`
  - `opencode stats --all --models --json`
  - Einzelnes Modell zum Schutz des Speichers vorladen: `lms unload --all`, danach `lms load <modell-id> --context-length 32768 --parallel 1 --gpu max --ttl 1800`; LM Studio lädt bei API-Aufrufen sonst per JIT mit den Standardwerten (32768 Kontext, 4 Parallel-Slots, 30-min-TTL, Auto-Evict an).

## 7. Zwischenfall 16.12.2026: Lokaler Agent brach mit Kompaktierungsfehler ab

- **Befund aus Logs/DB:** Ein `local-programming`-Subagent las `app/tts.py` mit einem einzigen `read` vollständig (1.195 Zeilen, ca. 60.000 Zeichen Tool-Ergebnis). Dadurch lief sofort die automatische Kompaktierung (18:46:26, 62.234 Eingabetokens, 293 Ausgabetokens, erfolgreich). Nach einer Unterbrechung las der Agent die Datei erneut vollständig (19:54:55–19:55:49, 60.078 Zeichen). Die zweite Auto-Kompaktierung startete 19:55:49 (59.936 Eingabetokens) und brach nach 9 Ausgabetokens ohne gültige Zusammenfassung ab; OpenCode beendete die Session um 20:16:01 mit `Compaction summary did not match the required template` (Idle-Outcome `failed`).
- **Ursächliche Kette:** Zur selben Zeit liefen aus einer parallelen Hauptsitzung drei weitere `local-programming`-Subagenten (Start 18:25) auf derselben Qwen-Instanz; damit waren vier lokale Agenten gleichzeitig aktiv. LM Studio hatte `qwen/qwen3.5-9b` per JIT mit 32.768 Kontext und **4 parallelen Slots** geladen. Im LM-Studio-Log stehen vier fatale MLX-Metal-Abstürze: 18:56:02, 19:10:36, 19:25:47 und 20:00:06/07 mit `RuntimeError: [METAL] Command buffer execution failed: Insufficient Memory (00000008:kIOGPUCommandBufferCallbackErrorOutOfMemory)` und `The model has crashed without additional information (Exit code: null)`; dazu passende Node-Crash-Reports. Die zweite Kompaktierung lief genau in den Absturz um 20:00:06; die unvollständige Antwort (9 Tokens) konnte die geforderte Kompaktierungsvorlage nicht erfüllen. Die Meldung `Compaction summary did not match the required template` ist damit Folge des Backend-Absturzes, kein eigener Template-/Outputlimit-Fehler. `reasoning_effort: "none"` war aktiv; das Ausgabelimit 2.048 wurde weder bei der erfolgreichen noch bei der fehlgeschlagenen Kompaktierung ausgeschöpft. Der vollständige Einzel-Read vergrößerte Kontext und Speicher zusätzlich.
- **Behebung (Konfiguration/Doku, keine Modell-/Installationsänderung):**
  - `opencode.jsonc`: Systemanweisung aller sieben lokalen Agenten verlangt jetzt abschnittsweises Lesen großer Dateien (>200 Zeilen nur mit `offset`/`limit`, max. ~200 Zeilen pro `read`, sonst `grep`/`sed`) und knappe Tool-Ausgaben. Die Subagenten-Beschreibungen weisen ausdrücklich auf Einzel-/Sequenzbetrieb hin. Modell- und Limitwerte bleiben unverändert (`qwen/qwen3.5-9b`, Kontext 32.768, Ausgabe 2.048, `reasoning_effort: "none"`).
  - `AGENTS.md` Abschnitt 6: lokale Subagenten streng sequenziell (höchstens ein `local-*` gleichzeitig, nicht mehrere Qwen-Läufe parallel) und große Dateien nur abschnittsweise lesen.
  - LM Studio weiter unverändert (0.4.29, MLX, Qwen 3.5 9B); für manuelles Vorladen bleibt der Ein-Slot-Befehl `lms load qwen/qwen3.5-9b --context-length 32768 --parallel 1 --gpu max --ttl 1800` die sichere Variante, weil JIT weiterhin 4 Slots anfordert. Keine Modelle neu geladen/installiert.
- **Verifikation:** Nach Abschluss des zuvor laufenden Fremd-Subagenten wurde ein kleiner sequenzieller `local-programming`-Lesetest gestartet (nur `app/tts.py` Zeilen 1–80 per `read` mit `offset: 1, limit: 80`, keine Schreibzugriffe): Laufzeit 20:50:40–20:51:29 (49 s), `read` lieferte 6.348 Zeichen, 19.588 Eingabetokens und 139 Ausgabetokens, keine Kompaktierung, Idle-Outcome `succeeded`. LM Studio meldete für beide Requests `Finished streaming response`; seit dem letzten Absturz um 20:00:07 gab es keinen neuen Fehler oder OOM. Die unabhängigen `mateo-view`-Änderungen einer parallelen Sitzung blieben unangetastet.
