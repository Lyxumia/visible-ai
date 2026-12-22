# Avatar-Laden und Avatar-Auswahl beschleunigt und stabilisiert (23.12.2026)

Branch `opencode/dev` · Build `mateo-v78` · auf Spooky deployt · Datum 23.12.2026

## 1. Ursachen

- **Blockierendes Laden:** `Avatar3DClient._loadModel()` (und `_loadCompanionModel()` in `avatar3d_companion.js`) wartete vor dem Installieren des ausgewählten GLBs auf `_loadAnims()`. `_loadAnims()` lud zuerst `animations.glb` (38,6 MB inkl. großer, für Animationen ungenutzter Mesh-/Bilddaten) und danach sequenziell `animations_extra.glb` (23,4 MB), `animations_library.glb` (29,8 MB), `animations_v70.glb` (4,9 MB) und `animations_scenes.glb` (1,4 MB) – zusammen ca. **98 MB**, bevor der Avatar überhaupt sichtbar wurde. Über Tailscale (gemessen ca. 0,7–2,7 MB/s) dauerte der Erstaufbau dadurch **ca. 60 s**; währenddessen blieb „Avatar wird geladen …" stehen und eine Avatar-Auswahl schien nicht zu wirken.
- **Kein nutzbarer Cache:** `/api/client/config` sendete bei **jedem** Aufruf `Clear-Site-Data: "cache"` und löschte damit den HTTP-Cache; der Modell-Endpunkt lieferte für alle Looks `Cache-Control: private, no-store`; `_modelBytes()` erzwang zusätzlich `cache: 'no-store'`. Jeder Seitenaufruf und jeder Avatarwechsel lud die großen Pakete erneut.
- **Vorzeitiges Outfit-Preloading:** `_preloadOutfits()` startete direkt nach dem Modellinstall zusätzliche 8–14-MB-Downloads (Sport/Nude/Basis) und konkurrierte auf langsamen Verbindungen mit Animationen und der nächsten Avatar-Auswahl.

## 2. Umsetzung

### 2.1 Nicht blockierendes Modell-Laden (`web/static/avatar3d.js`, `web/static/avatar3d_companion.js`)

- `_loadModel()` und `_loadCompanionModel()` installieren das geparste GLB **sofort**; Animationen werden parallel/weiter im Hintergrund geladen (`this._loadAnims()`), nicht mehr `await`-et. Sobald Basis-Clips da sind, wird `stand` gestartet; weitere Packs ergänzen Clips progressiv.
- `_loadAnims()` löst auf, sobald `animations.glb` geladen ist; die Zusatzpacks laufen danach sequenziell im Hintergrund (`animations_library.glb` zuerst für Geh-/Interaktionsclips, dann `animations_v70.glb`, `animations_extra.glb`, `animations_scenes.glb`), jeweils mit sofortigem `_rebuildClipMap()` nach jedem Paket und bestehender Retry-Logik.
- `_preloadOutfits()` lädt nur noch `sport` (sowie `nude`/`basis` im Privatmodus) und erst **nach** Abschluss der Animationspacks + 2,2 s Pause, sofern der Avatar nicht gerade wechselt/lädt.
- Avatar-Auswahl während eines laufenden Ladevorgangs bleibt über Token-Cancel wirksam; der zuletzt gewählte Avatar wird zuerst geladen und installiert (auch für den Companion).

### 2.2 Kompaktes Basis-Animationspaket (`tools/compact_animation_glb.py`)

- Neues Hilfsskript entfernt aus reinen Animations-GLBs ungenutzte Mesh-/Bild-/Material-/Skin-Daten und optionale `min`/`max`-Metadaten der Animations-Accessoren, behält aber den vollständigen Node-Baum und alle Animationsspuren bei.
- `web/static/avatar3d/animations.glb`: **38.568.464 → 8.162.048 B (21,2 %)**, unverändert **36 Clips** inkl. `stand`, `talk`, `listen`, `weight_shift`; im Browser mit THREE.GLTFLoader geprüft (alle 534 Clips nach Laden der Packs, Clip-Map vollständig). Originale lokal gesichert unter `$TMPDIR/opencode/anim_compact_20261222/`; die übrigen Packs bleiben unverändert (der Repack-Versuch brachte dort keine Größenersparnis und wurde zurückgerollt).

### 2.3 Cache- und Header-Politik (`app/main.py`, `web/app.js`)

- `Clear-Site-Data: "cache"` wird nur noch gesendet, wenn die vom Client gemeldete Build-Version (`/api/client/config?build=...`, neues `fetchConfig` in `web/app.js`) nicht `config.WEB_BUILD` entspricht (alte Clients ohne Parameter erhalten es weiterhin einmalig). Gleiche Builds behalten versionierte Assets/Animationen im Browser-Cache.
- `GET /api/avatar/3d/model/{avatar}/{alltag|sport}`: `Cache-Control: private, max-age=3600` (öffentliche Alltags-/Sport-Looks, versionierte URL); `nude` und `basis` bleiben strikt `private, no-store`. Client `_modelBytes()` nutzt entsprechend `cache: 'default'` für öffentliche Looks und `cache: 'no-store'` für `nude`/`basis`; In-Memory-LRU und Privatmodus-Bereinigung bleiben unverändert.
- Build/Cache auf **`mateo-v78`** erhöht: `app.js?v=81`, `avatar3d.js?v=47`, `avatar3d_companion.js?v=19`; `web/app.js` = `web/static/app.js`, `web/index.html` = `web/static/index.html`.

## 3. Nachweise

- **Vorher (Live, frischer Browser):** Erstaufbau dauerte ~60 s (`loadedAvatar: null`, `loading: true`), Auswahl während des Ladens wirkte nicht; `animations` erst nach ~30 s, Modell erst ~60 s sichtbar.
- **Lokal isoliert (v78, Edge/Chromium):** Mit blockierten Animationsanfragen lädt der Avatar in **3,1 s** und bleibt auswählbar (0,2 s Wechsel); mit kompaktiertem `animations.glb` und allen Packs vollständig **alle 534 Clips** in der Clip-Map (`hasWalk`, `hasK70`, `hasExtra` = true), keine Page-/Konsolenfehler (außer optionalem `wakelock.mp4`-404).
- **Live Spooky (v78, Tailscale, Headless Edge, frischer Kontext, Service Worker blockiert):** Erstaufbau **6,9 s** (`mark_phillips`, `stand`, `frames=1`), Auswahl **Jannik 3,43 s**, zurück **Mark 0,41 s** (Cache-Treffer), Reload **4,53 s**; `config?build=mateo-v78` ohne `Clear-Site-Data`; `alltag`-Modell `private, max-age=3600`, `nude` `private, no-store`; geliefertes `animations.glb` 8.162.048 B; keine Page-/Konsolenfehler. Nach dem Live-Test ist der aktive Avatar wieder `mark_phillips` (Ausgangszustand).
- **Tests:** `node tests/test_avatar_cache.js` OK; `tests.test_avatar_loading_v78`, `test_avatar_delivery`, `test_owner_access`, `test_animations2`, `test_v75_korrektur`, `test_v77_lighting_hair`, `test_v65_basis_finish` → **28/28 OK**; gesamte Python-Suite **453 Tests / 448 OK**, 5 vorbestehende Fehlschläge (`test_avatar_catalog` Archivdeckung 603 vs. 643, 4× `test_voice_pipeline_tuning`), unabhängig von dieser Änderung. `py_compile`/`node --check`/Kopien-Sync OK.

## 4. Deployment Spooky (23.12.2026)

- **Staging:** 10 Dateien (App `main.py`/`config.py`; Web `index.html`, `app.js`, `sw.js`, `static/index.html`, `static/app.js`, `static/avatar3d.js`, `static/avatar3d_companion.js`; kompaktiertes `static/avatar3d/animations.glb`) per SHA-256-Manifest (9.841.381 B, Tar 3,9 MiB) nach `C:\Temp` geladen und verifiziert.
- **Rollout:** Backup `C:\Temp\backup-v78-loading-20261223`; Dienst `VisibleAI` gestoppt, 10 Dateien kopiert, gestartet → **Running**; `/api/health` **200** mit `web_build=mateo-v78`, `platform=Windows`, `pairing_required=false`, `local_network_only=true`. `sw.js` nach Entfernen eines zusätzlichen, nicht benötigten CORE-Eintrags hashgleich nachgezogen; Temp-Staging/Tar/Manifest/Skript entfernt, Backup belassen, `data/` unangetastet.
- **Live-Endpunkte:** `/api/client/config?build=mateo-v78` **200** ohne Clear-Site-Data; `/api/avatar/3d/model/mark_phillips/alltag` **200** (`private, max-age=3600`), `nude` **200** (`private, no-store`); `/static/avatar3d/animations.glb` **200**, 8.162.048 B; `/sw.js` enthält `mateo-v78`.

## 5. Grenzen

- Keine physische iPhone-/Windows-Bildschirmabnahme; Live-Prüfung mit Headless Edge über die Tailscale-URL und lokalem isoliertem Server.
- Der erstmalige Download eines noch nicht besuchten Avatars bleibt netzabhängig (8–14 MB, öffentliche Looks danach browser-privat gecacht); `nude`/`basis` werden aus Datenschutzgründen bewusst nicht gecacht.
- Die großen Zusatzpacks (`animations_library.glb` 28 MB, `animations_extra.glb` 22 MB) laden weiterhin im Hintergrund; bis sie fertig sind, stehen Basis-Clips (inkl. `stand`, `talk`, `listen` usw.) zur Verfügung. Der vorbestehende `/api/avatar/3d/frame`-Fehler (Portrait-Renderer, `RuntimeError: Expected one clothed render mesh`) bleibt außerhalb dieses Auftrags offen.
