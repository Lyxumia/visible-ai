# v72: Individuelle Persönlichkeiten, geschichtetes Gedächtnis, Sozialleben, Sprache, Home Assistant und MATEO VIEW

Build `mateo-v72` · Branch `opencode/v62-fix` · Basis v71 (`3eae822`) · lokale, kostenlose Komponenten; keine Cloud-APIs, keine kostenpflichtigen Dienste.

> Die visuellen Qualitätskorrekturen (Kamera, Proportionen, Sofa, Sauna, Jannik, Matrix) stehen in [`V72_QUALITAET.md`](V72_QUALITAET.md).

## 1. Persönlichkeiten aller 8 Avatare

- `app/config.py` erweitert alle bestehenden `avatar_personas` über `PERSONA_EXTENSIONS` um Humor, Hobbys, Interessen, soziale Gewohnheiten, Tagesrhythmus, Lieblingsaktivitäten und emotionale Reaktionen. Mateos Identität, Charakter, Stimme (Deutsch/Spanisch), Begrüßung und Mastermodell bleiben unverändert.
- Neues Hilfsmodul `app/personas.py`: `behavior_profile`, `prompt_block`, `compact_line` (bleibt im 1.700-Zeichen-Promptbudget), `rhythm_energy`, `activity_affinity`, `reaction`, `fallback_line` (deterministische, unterschiedliche Sätze ohne LLM), `all_profiles`, `signature`.
- `app/living.py`, `app/duo.py`, `app/social.py` und `app/orchestrator.py` nutzen die Profile für Aktivitätsbewertung, Tagesrhythmus, Gesprächsziele, Fallbacks, Paarbeziehungen und proaktive Ansprache.

## 2. Geschichtetes, persistentes Gedächtnis

- SQLite-Schema in `app/db.py` erweitert um `memory_type`, `actor`, `confidence`, `source_ref`, `event_at`, `superseded`, `last_recalled_at`, `subject_key` (Migration bestehender DBs).
- Ebenen: Kurzzeitgespräch, Langzeitfakten, persönliche Avatar-Erinnerungen, gemeinsame Erlebnisse, wiederkehrende Gewohnheiten, gelernte Nutzerpräferenzen.
- Widersprüche mit gleichem `subject_key` setzen alte Einträge auf `superseded=1`, statt zu überschreiben oder zu vermischen. Exakte Dubletten aktualisieren nur die Wichtigkeit.
- Tatsachenbasierte Ereignisse: `memory.record_personal_event`, `record_shared_event`, `note_living_action`, `context_for_turn` (situative, selektive Auswahl mit Zeichenbudget; nie die gesamte Historie). LLM-Extraktion nur aus tatsächlichen Nutzeraussagen, mit Konfidenz/Präferenz-Tagging.
- Nutzerverwaltung: `/api/client/memories` (GET/POST/PATCH/DELETE) und bestehende Admin-Erinnerungskarten (inkl. neuer Typ-/Aktor-Badges). Privatmodus schreibt keine Erinnerungen.

## 3. Autonomes Sozialleben und Beziehungen

- `duo.py` führt pro Paar `friendship`, `trust`, `humor_sync`, `teases`, `disagreements`, `supports`, `appointments` und gemeinsame Erinnerungen; Änderungen entstehen nur aus realen Gesprächs-/Aktivitätsinteraktionen.
- Situative Gesprächsziele (Small Talk, Planen, Aufmuntern, Neckerei, Streit klären, gemeinsame Erinnerung) berücksichtigen Interessen, Beziehung und Tagesrhythmus; kein forcierter Dauerstreit und keine Endlosschleifen.
- Nutzerintentionen `quiet` (Ruhe erbitten) und `observe` (still beobachten) unterdrücken autonome Ansprachen und Gespräche vorübergehend; `present`/direkte Anrede bleibt aktiv. Helfer in `social.classify_user_message`; Zustände in `Session.user_quiet_until`/`user_observe_until`.
- Sprach-/Sprechreihenfolge, Blick, Gesten, Mimik und Lippenbewegungen laufen über die bestehenden Duo-/Companion-Pfade (keine zweite Engine).

## 4. Sprachpipeline, Wake Word und Reconnect

- **1011-Keepalive-Timeout:** Uvicorn-WebSocket-Keepalive auf `ws_ping_interval=30, ws_ping_timeout=90` erhöht; Wake-Test aktiviert nun reale `client_context`-Flags (`handsFree/wakeAuto/micEnabled`) und `wake_state` vor `wake_audio`.
- Lokaler Whisper-Cache auf dem Test-Mac ergänzt; die Akzeptanzsuite erreicht **43/43** (`docs/v72_acceptance.json`), inklusive Wake Word, Barge-in, Reconnect, Persistenz und Spanisch.
- Bestehende lokale TTS-/ASR-Pfade (Piper, MLX/Whisper, lokales LLM) und Stimmen der 8 Avatare bleiben erhalten. Leistung/Latenz: siehe `V72_QUALITAET.md` Abschnitt 6.

## 5. Optionales Home Assistant (standardmäßig aus)

- `app/homeassistant.py` streng allowlist-basiert: nur `light.*` steuerbar, nur `turn_on`/`turn_off`; lesbar nur freigegebene Entitäten sicherer Domänen. Sicherheitskritische Domänen (`lock`, `alarm_control_panel`, `camera`, `cover`, `siren`, `valve`, `water_heater`, `vacuum`, u. a.) werden in Konfiguration und Laufzeit abgelehnt.
- Admin-UI (`web/admin.html`/`admin.js`): Freigabe-Liste, Wetter-Entität, lesbare Freigaben/Badges; Server validiert erneut.
- Gefilterte Zustände und Kontextzusammenfassungen; Geheimnisse/Tokens werden nie an das LLM gesendet (deterministische deutsche Kommandobehandlung für freigegebene Lichter, `app/tools.py` routed durch die sichere HA-Schicht).
- Home-Assistant-Testumgebung mit Mock: Allowlist/Verbot, Lesezugriff, Kommandos, Ablehnung nicht freigegebener Entitäten/Aktionen und deaktivierter Default. Kein Homematic.

## 6. MATEO VIEW (hardwareunabhängiger Präsentationsmodus)

- Portrait-Vollbilddarstellung mit zentriertem Ganzkörper, ruhiger automatischer Kamera, reduzierten Bedienelementen, optionalem schwarzen oder weichen Hintergrund; nutzt vorhandenen Server-/Living-Zustand, Raum, Möbel und Requisiten.
- URL-Parameter `?mateoView=1` bzw. `?view=mateo-view`, Hintergrund `?mateoViewBg=black|soft`; Einstellungen und Exit-Button (`#mateoViewExit`); CSS `body.mateo-view` in `web/styles.css` und Static-Kopie.
- Kamera nutzt seit v72 denselben dynamischen Bounds-Fit inklusive Verdeckungssuche (getestet in Wohnzimmer und Küche). Screenshots: `docs/v72_visual/mateo_view_portrait.png`, `mateo_view_jannik_portrait.png`.

## 7. Tests und Dokumentation

- `tests/test_v72_intelligence.py` (14 Tests): Persönlichkeiten, Erhalt von Mateos Identität, Gedächtnisschichten/Widersprüche/Edit/Delete, Beziehungsdimensionen, Ruhe/Beobachten, HA-Allowlist und MATEO-VIEW-Verträge.
- `tests/test_v72_quality.py` (10 Tests): Kamera-/Verdeckungsfit, Anker, Sofa/Boden, Companion, Overlay-Pruning, Sauna-PBR, Paare, Matrix und Leistungsdaten.
- `tests/test_v72_intelligence.py`, `tests/test_v72_quality.py` sowie die bestehende Suite laufen isoliert mit `VISIBLE_DATA` auf Temporärverzeichnis; Gesamtzahl siehe `docs/TESTBERICHT.md`.
- Qualitätsbericht: [`V72_QUALITAET.md`](V72_QUALITAET.md); Aktivitätsmatrix: `docs/v72_activity_matrix.json`/`.csv`; visuelle Auditdaten: `docs/v72_visual_audit.json`.
