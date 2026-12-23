# MATEO VIEW v81 – Korrektur der Mehrbewohnerdarstellung (Build `mateo-v81`, 23.12.2026, Commit `65dc866` auf `opencode/dev`, auf Spooky deployt)

## 1. Fehlerbild und Ursache

Die v80-Produktion zeigte zusätzliche Bewohner als primitive Kugel-/Zylinderfiguren mit großen Namensschildern. Diese Ersatzproxys (`_aptCreateProxy`, `_aptProxyLabel`, `_aptSyncResidentProxies`) wurden sichtbar in die Wohnung gerendert, konnten echte Avatare überlagern und standen teilweise ineinander. Die zugrunde liegende persistente Mehrbewohner-Zustandsverwaltung (Pläne, Räume, Timer, Weltzustand) war korrekt und sollte erhalten bleiben; nur die sichtbare Darstellung war falsch.

## 2. Sofortkorrektur

- **Sämtliche Proxy-/Debug-/Namensschild-Geometrie entfernt:** keine Kugelköpfe, Zylinderkörper, Puppen, Lichter/Sprites als Ersatzfiguren, keine `resident_proxy`-Objekte, keine 3D-Namensschilder. Die Proxy-Funktionen wurden vollständig aus `web/static/avatar3d_apartment.js` gelöscht (Quellprüfung: kein `_aptCreateProxy`, `_aptProxyLabel`, `_aptResidentRoot`, `proxyTint`, `CapsuleGeometry`, `resident_proxy`).
- **Auch während des Ladens** wird kein Platzhalter erzeugt: der Szenenknoten eines zusätzlichen Bewohners entsteht erst nach erfolgreichem Parsen seines echten Avatar-GLB.
- **Konfigurierte Bewohner:** `residentActorList` zeigt nur Bewohner, die in `living.companions` aktiv konfiguriert und nicht Primary/Companion sind; alte persistierte Weltzustands-Aktoren bleiben unsichtbare Hintergrundsimulation, bis sie wieder aktiviert werden.

## 3. Richtige Mehrbewohnerarchitektur (echte Avatar-GLBs)

- **Gemeinsame Installation:** `_installCompanion` wurde in `_createCompanionActor(gltf, avatar, outfit)` faktorisiert und von Companion sowie zusätzlichen Bewohnern gemeinsam genutzt. Jeder Bewohner erhält ein eigenes echtes Avatar-GLB mit eigenem Skelett, Gesicht, Frisur, Körperbehaarung, Hautmaterialien, Kleidung/Outfit, eigenem `AnimationMixer`, eigener Clip-Map, eigenen Bodendaten und eigenem eindeutigen Szenenknoten `resident_actor_<key>`.
- **Ressourcen:** Modellbytes werden über den bestehenden `_modelBytes`-Cache geladen; beim Eintreffen asynchroner Animationspakete werden die Clip-Maps aller Zusatzbewohner über `_rebuildResidentActorClips` neu aufgebaut. Keine gemeinsame Skelett-/Animationsinstanz zwischen Bewohnern.
- **Animation/Boden:** Zusatzbewohner laufen über `_aptLoadResidentActor`, `_aptGroundResidentActor` (nutzt die bestehende Companion-/Möbel-Grounding-Logik mit isoliertem Kontext) und `_aptPlayResidentClip` mit eigenem Mixer. Aktivitätsclips, Laufclips (`a2_gehstil_03`), Outfit-/Raumkontext (Basis in Bad/Sauna) und Kleiderregeln werden berücksichtigt.
- **Geräteabhängige Qualitätsgrenze:** Desktop rendert bis zu **2 zusätzliche vollständige Avatare** (mit Primary + Companion also 4 vollständige realistische Bewohner), Low-Power/mobil bis zu **1 zusätzlichen** (3 vollständige). Weitere konfigurierte Bewohner bleiben vollständig im Weltzustand simuliert, werden aber nicht gezeichnet – niemals durch primitive Ersatzfiguren ersetzt. `residentActorsCap` wird in den Metriken ausgewiesen.

## 4. Positionen, Kollisionen und Kamera

- Seitliche, pro Bewohner deterministische Anker in jedem Raum statt Raummitte; zusätzliche Bewohner werden erst nach abgeschlossenem Ladevorgang sichtbar platziert.
- **Abstand/Kollision:** Nicht gepaarte Bewohner werden mindestens 1,02 m auseinandergehalten (Primary↔Companion nicht gepaart sowie Extras zu allen sichtbaren Bewohnern); explizite Paar-Choreografien behalten ihre Kontaktabstände. Sitz-/Liegeposen mit Möbelbindung werden nicht seitlich verschoben.
- **Kamera-Verdeckung:** Frei stehende Zusatzbewohner, die zwischen Kamera und aktuellem Blickziel stehen, werden innerhalb ihres Raums auf eine begehbare seitliche Position verschoben; Möbelposen werden ausgenommen.
- **Keine doppelten Instanzen:** Pro `resident_<avatar>`-Schlüssel höchstens ein Szenenknoten; Avatare werden über Primary/Companion/Aktive hinweg dedupliziert; beim Avatar-/Outfitwechsel wird der alte Szenenknoten entsorgt.

## 5. Visuelle und automatisierte Abnahme

**Echter Browserlauf mit tatsächlichen Renderbildern (`tools/test_residents_visual_v81.py`, Edge/WebGL, isolierter Server, `docs/v81_visual/`, `docs/v81_visual_acceptance.json`):** 16/16 Szenarien OK, 16 Screenshots:
1. **01 Ein aktiver Bewohner:** nur Primary, vollständiges GLB, 0 Extras sichtbar, 0 Fehler.
2. **02 Zwei aktiv:** Primary + Companion vollständig, 0 Extras.
3. **03 Drei aktiv:** Primary + Companion + 1 zusätzlicher Bewohner vollständig (GLB, `skinnedMeshes >= 1`), plus gemeinsamer Raum-Screenshot (`03b`).
4. **04 Vier aktiv:** Primary + Companion + 2 zusätzliche reale Avatare (`mark_phillips`, `matthias_schweighoefer`), beide `isAvatar=true`, eigene Szenenknoten, keine primitiven Meshes; zusätzlich Raumwechsel mit bereits anwesenden Bewohnern (`04b`), Wechsel des beobachteten Avatars über echte Weltpanel-Schaltfläche (`04c`), alle vier Kameramodi (`04d`).
5. **05 Neustart/Wiederherstellung Living Mode:** nach Reload beide Zusatzbewohner als vollständige GLBs wiederhergestellt, keine Duplikate/Fehler.
6. **06 Desktop-Grenze:** 3 konfigurierte Extras → nur 2 vollständige GLBs sichtbar (`residentActorsCap=2`), keine Ersatzfiguren.
7. **07 Manueller Modus:** persistierte Aktivitäten: 2 zusätzliche reale Avatare vollständig, keine Proxys.
8. **08 Low-Power/mobil (iPhone-UA, 390×844):** `residentActorsCap=1`, genau 1 zusätzlicher vollständiger Avatar, 0 Proxys, 60 FPS.

**Automatisierte Szenenprüfung in jedem Szenario:** `proxyNames=[]`, `labelSprites=[]`, alle sichtbaren `residentActors` haben `isAvatar=true` und `skinnedMeshes>=1`, keine nicht-skinned Ersatz-Meshes, eindeutige Szenenwurzeln und Avatar-Identitäten, Mindestabstand nicht gepaarter sichtbarer Bewohner ≥0,92 m (gemessen 1,04–1,05 m), 0 Page-Errors; FPS 57–61, Dreiecke 98k–129k bei 3–4 vollständigen Avataren.

**Produktions-Live-Prüfung (`tools/verify_production_residents_v81.py`, `docs/v81_production/`, `docs/v81_production_visual.json`):** Gegen die live deployte v81-URL wurden vorübergehend 4 aktive Bewohner konfiguriert, echte Produktionsscreenshots aufgenommen (`production_four_active.jpg`, `production_shared_room.jpg`), beide Extras als echte Modelle `/api/avatar/3d/model/mark_phillips/alltag` bzw. `/api/avatar/3d/model/matthias_schweighoefer/alltag` geladen (`isAvatar=true`, je 1–2 SkinnedMeshes), `no_proxy_names=true`, `page_errors=[]`, 61 FPS. Anschließend wurde die Living-Konfiguration auf den Ausgangszustand (`mode=manual`, `companions=[]`) zurückgesetzt.

**Weitere automatische Regressionstests:** `tests/test_v81_residents.py` (Quellverträge gegen Proxy-/Label-Geometrie, echte Avatar-Instanziierung, Clip-Rebuild, konfigurierte-Bewohner-Filter, Visual-Report-Vertrag, Build-/Cache-Versionen); `tests/test_v80_quality.py` angepasst; gesamte Python-Suite Ergebnis siehe Abschnitt 8.

## 6. Erhaltene v80-Verbesserungen

Wasser-/Duschsimulation, Sitz-/Liegekontakte (0 Befunde im 34.944-Proben-Scan), Kameraglättung und Navigationskorrekturen, Flackerreduzierung, natürliche Aktivitätsdauern, zentraler Weltzustand/Situationsantworten, Audiopufferung sowie persistente Bewohnerzustände bleiben unverändert erhalten.

## 7. Deployment Spooky (`mateo-v81`)

9 Laufzeitdateien (`app/config.py`, `web/app.js`, `web/index.html`, `web/sw.js`, `web/static/app.js`, `web/static/index.html`, `web/static/avatar3d.js`, `web/static/avatar3d_companion.js`, `web/static/avatar3d_apartment.js`) per SHA-256-Manifest geprüft, bestehende Dateien nach `C:\Temp\backup-v81-real-residents-20261223` gesichert, Dienst `VisibleAI` gestoppt/kopiert/`app\__pycache__` entfernt/gestartet → **Running**, **`VERIFY total=9 ok=9 bad=0`**; `/api/health` **200** mit `status=ok`, `web_build=mateo-v81`, `platform=Windows`, `tls=true`, `pairing_required=false`, `local_network_only=true`. 9/9 Live-URLs byteidentisch, HTML enthält `mateo-v81` und `app.js?v=84`, `avatar3d.js?v=50`, `avatar3d_companion.js?v=20`, `avatar3d_apartment.js?v=12`; ausgeliefertes Apartment-Skript enthält echte Avatar-Actor-Implementierung und keine Proxy-Funktionen. `data/config.json`-SHA `70E82014…` und `data/secrets.json`-SHA `8029FB15…` vor/nach Rollout identisch (`docs/v81_production_verify.json`).

## 8. Tests und Grenzen

- **Tests:** `test_v81_residents` + gezielte v80/v71/v79/Sprach-Suiten OK; gesamte Python-Suite mit isoliertem `VISIBLE_DATA`: **477 Tests / OK** (siehe finaler Testlauf in `docs/TESTBERICHT.md`); Node-Syntax/Kopien (Root/Static) synchron.
- **Grenzen:** Zusätzliche Bewohner oberhalb der Gerätegrenze bleiben absichtlich unsichtbar (Hintergrundsimulation, kein Qualitätsverlust durch Ersatzfiguren); auf Low-Power wird nur ein zusätzlicher vollständiger Avatar gerendert. Keine physische iPhone-13-/GPU-Abnahme; Low-Power wurde per iPhone-UA/mobiler Viewport emuliert. Produktionsscreenshots sind echte Headless-Edge-Renderings der live deployten Anwendung.
