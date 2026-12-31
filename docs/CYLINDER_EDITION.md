# MATEO VIEW – CYLINDER EDITION (Build `mateo-v82`, 31.12.2026)

Eigenständiger Zylindermodus für einen einzelnen, dauerhaft lebendigen Avatar auf dem zylindrischen Display. Die bisherige Wohnungs-/Mehrbewohner-Engine wird nicht weiterentwickelt und vom Zylindermodus **nicht geladen**; der v81-Stand bleibt als Rückfalloption vollständig erhalten.

## 1. Archivierung v81 und Rollen

- **Archivstand:** Git-Tag `v81-archive` auf `a80498a` (enthält v81 `65dc866`), Branch `opencode/dev`.
- **Archivdateien (außerhalb des Repositorys):** `../Visible AI Archive/v81-cylinder-edition-backup/` mit `v81-opencode-dev.bundle`, `v81-worktree-a80498a.tar.gz` und `RESTORE.md`.
- **Spooky-Sicherung vor dem Rollout:** `C:\Temp\backup-v81-cylinder-edition-20261231\` (vollständige `app/` und `web/` des v81-Produktionsstands).
- **Arbeitsbranch:** `opencode/cylinder-edition`.
- **Erhalten:** Sämtliche Avatar-GLB-Modelle, Texturen, Animationspakete, Stimmen, Persönlichkeitsprofile, klassische Oberfläche (`/`, `/admin`) und `data/`-Bestände. Die bestehende Persönlichkeit/Konfiguration auf Spooky (aktiver Avatar `jannik`, globale Emotionseinstellungen) blieb unverändert; der Zylindermodus verwendet die Persona des gewählten Avatars **sitzungsbezogen** und schreibt den globalen aktiven Avatar nicht um. Die Stimmauswahl der Zylinder-Steuerung wird sitzungsbezogen in `data/cylinder.json` gespeichert und überschreibt die klassische Persona-Konfiguration nicht.

## 2. Eigenständiger Zylindermodus

| Punkt | Umsetzung |
|---|---|
| Einstieg | `GET /cylinder` (reine Vollbild-Anzeige) · `GET /cylinder/control` (getrennte Bedienoberfläche) · PWA `start_url` = `/cylinder` · Link in der Administration |
| Engine | `web/static/cylinder/cylinder_engine.js` lädt ausschließlich `three.min.js`, `GLTFLoader.js`, `cylinder_rig.json` und das kuratierte `cylinder_animations.glb`; **keine** Abhängigkeit von `avatar3d.js`, `avatar3d_apartment.js`, `avatar3d_props.js`, `avatar3d_companion.js`, `apartment.json`, Möbeln, Wegfindung oder Mehrbewohnern |
| Avatar | Genau ein ausgewähltes vollständiges Original-GLB (`/api/avatar/3d/model/{avatar}/{outfit}`) aller 8 vorhandenen Avatare; kein Proxy, keine Ersatzfigur, kein Namensschild |
| Darstellung | Schwarzer/neutraler Hintergrund, feste ruhige Kamera, Ganzkörper inkl. Füße, keine Kamerafahrten, keine Debug-/UI-Elemente im Regelbetrieb (Untertitel und Kalibrierhilfe nur opt-in) |
| Modellwechsel | Nur im Leerlauf (nicht während Gespräch/Sprache), sequenziell mit vollständiger GPU-/Bitmap-Freigabe (Skelett-Bone-Texturen, ImageBitmaps, Geometrien, Materialien); wiederholte Wechsel ohne Speicherleck (12 Wechsel geprüft) |
| Kalibrierung | Persistiert in `data/cylinder.json`: Auflösung, Avatargröße, Position X/Y, Kamera-Blickwinkel, Kamerahöhe/-abstand, Zylinder-Zoom, Sicherheitsränder oben/unten, Hintergrund, Projektionsmodus; Anzeige übernimmt automatisch; optionaler Sicherheitsrahmen |

### Startmodi
- `/cylinder` – eigenständige Anzeige (Vollbild, ohne Bedienelemente außer einmaligem Browser-Ton-Start, falls Autoplay blockiert).
- `/cylinder/control` – reduzierte Steuerung: Avatar, Zylinder starten, Live-Modus, Mikrofon, einmaliges Sprechen, Unterbrechen, spontane Ansprache, Stimme, Kalibrierung. Keine Wohnungs-, Raum-, Möbel- oder Mitbewohnerfunktionen.

## 3. Animationscontroller (5 Ebenen)

`CylinderEngine` läuft in einem eigenen `requestAnimationFrame`-Takt und ist unabhängig von LLM, Netzwerk und Benutzerinteraktion. Der Avatar beginnt unmittelbar nach dem Ladepunkt mit prozeduraler Atmung/Körpermikrobewegung; sobald die Clip-Map bereit ist, startet die Grundanimation ohne Wartezeit auf Sprache oder Server. Bei Verbindungsverlust bleibt der Controller aktiv.

1. **Grundanimation:** Loop-Clips `breath`/`stand`/`relaxed`/`weight_shift` mit weichem Crossfade (zeitlich variierend), plus additive Atmung.
2. **Mikrobewegungen:** unregelmäßiges Blinzeln (2,1–5,2 s, Doppelblinzeln), Blicksakkaden, Augen-/Kopfdriften, Gewichtsverlagerung/Schulteratmung (prozedural additiv).
3. **Emotionen:** 13 Zustände (neutral/entspannt, freundlich, fröhlich, interessiert, aufmerksam, nachdenklich, überrascht, verlegen, traurig, genervt, verärgert, müde, Zuneigung) mit Gesichtsausdruck (Brauen, Lider, Wangen, Mundwinkel, Kiefer), Kopf-/Körperhaltung und geglätteter Interpolation (τ ≈ 0,55 s). Server-Emotionen werden semantisch zugeordnet.
4. **Gesten:** Clip-Gesten mit Crossfade (Hände in die Hüften, Strecken, Winken/Begrüßen/Verabschieden, Hände zusammenführen, Arme verschränken, Nachdenken, Lachen, Ausdrucksgesten, Zuhören/Sprechen) und prozedurale Overlays (Nicken, Kopfschütteln, Schulterzucken). Explizite Gesten ersetzen laufende Gesten weich; spontane Gesten wiederholen sich nicht direkt und respektieren laufende Sprache.
5. **Sprache:** Lippensynchronisation aus der **tatsächlich geplanten Audiowiedergabe** (Server-Visem-Timeline, AudioContext-Startzeit), sprechbegleitende Gestik passend zur Emotion, Sprechpausen schließen den Mund.

**Konfliktvermeidung:** Prozedurale Ebenen besitzen ausschließlich definierte Gesichts-/Kopf-/Wirbelsäulen-/Schlüsselbeinknochen. Vor jedem `AnimationMixer.update` werden diese Knochen auf ihre Ruhepose zurückgesetzt; der Mixer überschreibt sie nur mit tatsächlich animierten Tracks, anschließend werden die additiven Ebenen genau einmal angewandt. Dadurch gibt es kein Aufschaukeln/Knochenflackern (die bei der Entwicklung gefundene Quaternion-Akkumulation bei konstanten Tracks ist behoben und durch den Vertragstest `_resetProceduralBones` abgesichert).

**Root Motion & Füße:** `_neutralizeRootClip` sperrt die horizontale Weltposition der Root-Knochen in allen Clips; `_groundPose` setzt den tiefsten Fuß-/Körperpunkt jedes Frames auf Bodenhöhe 0 und misst zusätzlich linken/rechten Fuß separat. Geprüft: Root-Drift 0,000 m in allen 44 Clips; Bodenfehler 0,000 m; maximale einseitige Fußentlastung 0,018 m bei einzelnen Stand-Gesten (natürliche Fersenentlastung), sonst 0,000 m (`docs/cylinder_clip_audit.json`). `a2_flirtgruss_01` (Fußhub 0,21 m), `arms_behind_head` (sitzend) und `a2_emotion_01` wurden aus dem Katalog entfernt.

## 4. Animationskatalog (44 Clips, ca. 5,0 MB)

`tools/build_cylinder_assets.py` extrahiert ausschließlich kuratierte stehende Clips aus den vorhandenen Paketen in `web/static/cylinder/cylinder_animations.glb` und erzeugt `cylinder_animations.json` (Katalog) sowie `cylinder_rig.json` (Retarget-Ruhepose). Kriterien: stehend, keine Fortbewegung, keine Möbel-/Sitz-/Laufanimation, keine Root-Reise; tatsächliche Eignung zusätzlich numerisch (Fuß-/Root-Audit) und visuell geprüft. Wohnungs-, Raum-, Sitz-, Tanz-, Küchen-/Bad-/Arbeits- und Paaranimationen werden nicht geladen. Details: `docs/cylinder_animation_catalog.json`.

## 5. Gesprächszustandsmaschine

Verbindliche Zustände: `IDLE`, `ATTENTIVE`, `LISTENING`, `THINKING`, `SPEAKING`, `REACTING`, `RESTING`.

- **Sofortige Reaktion:** Spracheinsatz/Wake/`triggerAttentive` → `ATTENTIVE` innerhalb eines Frames; nach ca. 240 ms Aufnahme → `LISTENING`.
- **Unabhängig vom LLM:** Animation läuft in jedem Zustand weiter; `THINKING` wartet nicht auf eine abgeschlossene Antwort.
- **Sprechen:** erster `speak_chunk` → `SPEAKING` + Lippensynchronisation aus der Audio-Timeline.
- **Emotionale Reaktion:** Emotionswechsel im Turn → nach Ende der Wiedergabe `REACTING` (ca. 1,8 s) → `IDLE`; Emotionswechsel im Leerlauf → direkt `REACTING`.
- **Ruhemodus:** konfigurierbare Inaktivität (`rest_after_s`, Standard 300 s) → `RESTING` mit ruhigerer Atmung/Blinzeln; jede Interaktion weckt sofort.
- **Barge-in:** Sprache während Wiedergabe stoppt lokale Audioquellen, sendet `interrupt`, leert die Timeline und startet die Aufnahme.
- **Verbindungsverlust:** WS-Abbruch stoppt keine Animation; nach Reconnect werden Kontext/Modus neu gesendet.

## 6. Spontanes Verhalten

- Zeitlich variierende Grundhaltungen (13–26 s), gelegentliche Gesten (8–18 s) passend zur Emotion, ohne Wiederholung der letzten Geste.
- Begrüßung bei Sitzungsbeginn (konfigurierbar; nutzt die vorhandene Wake-Begrüßung mit passender Avatar-Persona).
- Seltene spontane Ansprache (standardmäßig **aus**, in der Steuerung aktivierbar, Mindestabstand 60–3600 s; nutzt die bestehende Proactive-Pipeline mit zylinderbezogenem Prompt ohne Wohnungskontext).
- Optionaler Ruhemodus nach Inaktivität.

## 7. Sprachkommunikation und Latenz

- **Entkopplung:** Rendering/Animation im Browser unabhängig von WS/LLM; Audio-Dekodierung und Pufferung getrennt; Gesprächszustand über die bestehende WS-Session.
- **Kontextbereinigung:** Für Zylinder-Sessions werden Weltzustand, Wohnungs-/Bewohnerblock, situationsbezogene Wohnungsantworten und die autonome Living-/Social-/Duo-Simulation vollständig übersprungen (`client_context.cylinder=true`). Der kompakte Persona-Prompt, relevante Erinnerungen und die bisherige Sprachpipeline bleiben erhalten. Die Persona des **gewählten Avatars** (Name, Stimme, Charakter) wird sitzungsbezogen verwendet, ohne den globalen aktiven Avatar zu ändern.
- **Streaming/Satz-Chunking:** bestehende Server-Pipeline; der Zylinder-Client startet den ersten dekodierten Chunk mit 60 ms Vorlauf und plant Folgechunks lückenlos in AudioContext-Zeit; Turn-Abschluss mit Watchdog gegen Chunk-Zähler-Differenzen.
- **Stimmenvergleich auf Spooky (Celeron N5105, Piper, identischer Satz, 3 Läufe):** siehe `docs/cylinder_tts_bench_spooky.json`:
  - `de_DE-thorsten-medium`: 3,72 s (kalt) / **1,74 s** / 1,74 s (Audio 7,9–8,4 s) → RTF ≈ 0,21–0,47
  - `de_DE-thorsten-high`: **11,59–13,18 s** (RTF 1,47–1,66) → ungeeignet für Latenz
  - `de_DE-karlsson-low`: 3,00 / 1,70 / 1,60 s (RTF 0,17–0,32)
  - **Entscheidung:** Zylinder-Standardstimme Deutsch = `piper:de_DE-thorsten-medium` (deutlich schneller als high bei vergleichbarer Qualität; low bleibt wählbar).
- **Messung 30 Sprachinteraktionen (Produktion Spooky, Groq Smart + Piper medium):** siehe Abschnitt 11 / `docs/cylinder_speech_30.json`.

## 8. Performance

- Nur ein Avatar-GLB + 5,0 MB Animationspaket + 2 JSONs; keine Wohnungsgeometrien, keine Möbel, keine zusätzlichen Texturen.
- Typisch 4 Draw Calls, 59k–127k Dreiecke, 6 Texturen, ~60 FPS (Headless Edge/WebGL, 800×1280).
- Kein Szenen-Neuladen während Gesprächen; Avatarwechsel nur im Leerlauf; Modell-/Texturspeicher wird vollständig freigegeben (Skelett-Bone-Texturen + ImageBitmaps geschlossen), JS-Heap bleibt über 12 Wechsel stabil (~50–100 MB).
- Vorher/Nachher: v81-Wohnung lud mehrere Animationspakete (animations.glb + library 23 MB + extra 8 MB + v70 5 MB + scenes 1,4 MB = ~38 MB) und Wohnungs-/Prop-/Mehrbewohnerlogik; Cylinder Edition lädt 5,0 MB + 2 kleine JSONs und einen Avatar. Produktions-Kaltstart (Headless Edge über Tailscale) 5,9 s bis Modell + Clip-Map (Netzwerk/Modell-Decode; Animation beginnt sofort nach Modellinstallation prozedural).

## 9. Bedienoberfläche

- `/cylinder/control`: Avatar, Outfit, Live-Modus pausieren/aktivieren, Mikrofon ein/aus, einmaliges Sprechen, Unterbrechen, spontane Ansprache (aktiv, Gesten, Begrüßung, seltene Ansprache, Abstände, Ruhemodus), Stimme DE/ES, Kalibrierung inkl. Zurücksetzen und Sicherheitsrahmen, Live-Status der Anzeige (Zustand, Emotion, FPS, Clip, Bewegung, Fußkontakt, Standortabweichung, Mikrofon).
- `/cylinder`: ausschließlich Darstellung. Status über `POST /api/cylinder/heartbeat` und `GET /api/cylinder/status` (nur im Speicher, keine Secrets/Inhalte).
- Administration verlinkt auf `/cylinder/control`; `/` und `/admin` (klassischer v81-Fallback) bleiben funktionsfähig.

## 10. Server-API (privates Netz, ohne Schlüssel/Anmeldemaske)

- `GET /cylinder`, `GET /cylinder/control`
- `GET/PUT /api/cylinder/config`
- `POST /api/cylinder/command` (`live`, `mic`, `listen_once`, `interrupt`, `gesture`, `greet`, `spontaneous`, `emotion`, `calibrate`, `fullscreen`, `reload`, `say`, `sync`)
- `POST /api/cylinder/heartbeat`, `GET /api/cylinder/status`
- Neue WS-Nachrichten: `cylinder_greeting`, `cylinder_spontaneous`
- Alle Endpunkte nutzen `require_device_or_admin` (privates Netz Loopback/LAN/Tailscale); öffentliche Clients werden weiter mit 403/4403 abgewiesen. Keine zusätzlichen Schlüsselabfragen.

## 11. Abnahme und Nachweise

Siehe `docs/cylinder_acceptance.md` (laufend aktualisiert): lokale Tests, Produktions-Visualprüfung, Avatarwechsel, Gesten-/Fußaudit, 30 Sprachinteraktionen, Verbindungsunterbrechung, 60-Minuten-Echtzeitlauf, Messwerte und ehrliche Grenzen (kein physisches Zylinderdisplay/iPhone in diesem Lauf).
