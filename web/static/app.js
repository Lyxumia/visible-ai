/* Visible AI – Mateo Mobile PWA (Vanilla JS, ES2017-kompatibel, keine Build-Tools)
 *
 * Aufbau:
 *   1. Helfer, Plattform, Storage
 *   2. Zustand & Einstellungen
 *   3. DOM-Referenzen & UI-Bausteine (Toasts, Overlays, Sheets, Fokus)
 *   4. AudioContext & Unlock
 *   5. WebSocket-Verbindung (Reconnect/Backoff, Ping/Heartbeat, Protokoll-Handler)
 *   6. Wiedergabe: WebAudio-Scheduler (Client-Modus) + Server-Video (sequenziell)
 *   7. Rig, Bühne, Perspektiven, Szenen
 *   8. Spracheingabe: geteilter Mikrofon-Stream (Wake-Streaming + VAD + Aufnahme)
 *   9. Sprachmodi: passiv (Wake) / aktiv (VAD) / Arbeitsmodus
 *  10. Kamera, Wake Lock, Vollbild, Service Worker
 *  11. Profile, Privatmodus, Benachrichtigungen, Settings, Chat
 *  12. Pairing, Config, Logout, Boot
 *
 * Hinweis: Bewusst kein optional chaining, kein nullish coalescing, keine class fields.
 */
(function () {
  'use strict';

  /* =====================================================================
   * 1. Helfer, Plattform, Storage
   * ===================================================================== */
  function $(id) { return document.getElementById(id); }
  function on(el, ev, fn, opt) { if (el) el.addEventListener(ev, fn, opt || false); }
  function hasClass(el, c) { return !!(el && (' ' + el.className + ' ').indexOf(' ' + c + ' ') > -1); }
  function addClass(el, c) { if (el && !hasClass(el, c)) el.className = (el.className ? el.className + ' ' : '') + c; }
  function removeClass(el, c) { if (el) el.className = (' ' + el.className + ' ').replace(' ' + c + ' ', ' ').replace(/^\s+|\s+$/g, ''); }
  function toggleClass(el, c, flag) { if (flag) addClass(el, c); else removeClass(el, c); }
  function setText(el, t) { if (el && el.textContent !== t) el.textContent = t; }
  function setAttr(el, name, val) { if (el && el.getAttribute(name) !== val) el.setAttribute(name, val); }
  function show(el, flag) { if (!el) return; if (flag) el.removeAttribute('hidden'); else el.setAttribute('hidden', ''); }
  function clamp(v, a, b) { return v < a ? a : (v > b ? b : v); }
  function rand(a, b) { return a + Math.random() * (b - a); }
  function nowMs() { return Date.now(); }
  function nowSec() { return Math.floor(Date.now() / 1000); }
  function perfSec() { return (window.performance && window.performance.now) ? window.performance.now() / 1000 : Date.now() / 1000; }
  function logErr(where, err) { try { if (window.console && console.warn) console.warn('[Mateo] ' + where, err || ''); } catch (e) {} }
  // Detaillierte Laufzeitdiagnostik (Ringpuffer + optional an den Server). Fehler dürfen nicht mehr still im
  // Aktivierungsmodus enden: jede Aufnahme-, Audio-, ASR- und Timeout-Abweichung wird mit Kontext protokolliert.
  function diagSnapshot() {
    try {
      var m = State.mic, v = State.vad, o = State.voice;
      return {
        mode: o.mode, session: State.sessionState, ws: State.ws, ready: State.ready, unlocked: State.unlocked,
        hidden: document.hidden, turnActive: isTurnActive(), rec: State.rec ? { kind: State.rec.kind, via: State.rec.via, ms: Math.round(nowMs() - State.rec.startedAt), samples: State.rec.samples } : null,
        transcribing: State.transcribing, audioCtx: audioCtx ? audioCtx.state : 'none',
        captureMode: m.captureMode, procReady: !!m.processor, streamReady: !!m.stream, acquiring: !!m.acquiring,
        procAgeMs: m.procAt ? Math.round(nowMs() - m.procAt) : null, procCount: m.procCount || 0,
        procRms: Math.round((m.procRms || 0) * 10000) / 10000, analyserRms: Math.round(v.lastAnalyserRms * 10000) / 10000,
        noiseFloor: Math.round(v.noiseFloor * 10000) / 10000, threshold: Math.round(vadThreshold() * 10000) / 10000,
        rmsSource: v.rmsSource || '', peakRms: Math.round(v.peakRms * 10000) / 10000,
        track: m.stream && m.stream.getAudioTracks ? m.stream.getAudioTracks().map(function (t) { return t.readyState + ':' + t.enabled + ':' + t.muted; }) : [],
        activeDeadlineLeftMs: Math.round(o.activeDeadline - nowMs()), wakeCooldownLeftMs: Math.round(State.wakeCooldownUntil - nowMs()),
        wakeGreetingWaitMs: o.wakeGreetingAt ? Math.round(nowMs() - o.wakeGreetingAt) : 0,
        wakeTurnId: o.wakeTurnId || null, pendingWakeCommand: !!(o.pendingWakeCommand && o.pendingWakeCommand.text),
        playback: { startedAt: State.playback.startedAt, endedAt: State.playback.endedAt, videoPlaying: State.playback.videoPlaying },
        assistantAudible: assistantAudible(), unlockMode: State.unlockMode, overlayVisible: !!(els && els.unlockOverlay && !els.unlockOverlay.hasAttribute('hidden')),
        attachedAgeMs: m.attachedAt ? Math.round(nowMs() - m.attachedAt) : null, speechSince: v.speechSince, silenceSince: v.silenceSince,
        audioSession: (typeof navigator !== 'undefined' && navigator.audioSession) ? String(navigator.audioSession.type || '') : 'none',
        assetScript: (function(){try{var el=document.querySelector('script[src*="app.js"]');return el?el.getAttribute('src'):'';}catch(e){return '';}})()
      };
    } catch (e) { return { error: String(e) }; }
  }
  var DIAG_REMOTE_MIN_MS = {
    audio_ctx_nonrunning: 10000, audio_ctx_blocked: 5000, capture_attach_error: 5000,
    capture_acquire_failed: 5000, mic_track_ended: 2000, asr_ok: 2000, asr_empty: 3000,
    transcribe_error: 1500, vad_record_failed: 3000, capture_missing_tick: 5000,
    wake_detected: 500, wake_command_deliver: 500
  };
  function diag(type, data, remote) {
    var rec = { t: new Date().toISOString(), ts: Math.round(nowMs()), type: String(type || 'event'), data: data || {} };
    try {
      var ring = State.diag.events;
      ring.push(rec);
      if (ring.length > 180) ring.splice(0, ring.length - 180);
      State.diag.last[rec.type] = rec.ts;
      State.diag.lastDetail[rec.type] = rec.data;
      if (window.console && console.info) console.info('[Mateo:diag] ' + rec.type, JSON.stringify(rec.data));
    } catch (e) {}
    if (remote) {
      try {
        if (typeof wsOpen === 'function' && wsOpen() && State.ready) {
          var now = nowMs();
          var gap = DIAG_REMOTE_MIN_MS[rec.type] || 0;
          if (gap && State.diag.remoteAt[rec.type] && (now - State.diag.remoteAt[rec.type]) < gap) return;
          if (gap) State.diag.remoteAt[rec.type] = now;
          var payload = rec.data;
          try {
            if (JSON.stringify(payload).length > 3500) payload = { truncated: true, type: rec.type };
          } catch (eJ) { payload = { truncated: true, type: rec.type }; }
          sockSend({ type: 'client_diag', event: rec.type, data: payload, client_ts: rec.ts });
        }
      } catch (e2) {}
    }
  }
  function diagThrottled(type, data, minMs, remote) {
    var now = nowMs();
    if (State.diag.last[type] && (now - State.diag.last[type]) < (minMs || 2000)) return false;
    diag(type, data, remote);
    return true;
  }
  function has(o, k) { return Object.prototype.hasOwnProperty.call(o, k); }

  function storeGet(key, fb) {
    try { var v = window.localStorage.getItem(key); return v === null ? fb : v; } catch (e) { return fb; }
  }
  function storeSet(key, val) { try { window.localStorage.setItem(key, String(val)); } catch (e) {} }
  function storeDel(key) { try { window.localStorage.removeItem(key); } catch (e) {} }
  function storeGetJSON(key, fb) {
    try { var raw = window.localStorage.getItem(key); if (!raw) return fb; var val = JSON.parse(raw); return (val && typeof val === 'object') ? val : fb; } catch (e) { return fb; }
  }
  function storeSetJSON(key, val) { try { window.localStorage.setItem(key, JSON.stringify(val)); } catch (e) {} }

  function escapeReg(s) { return String(s).replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }

  var UA = navigator.userAgent || '';
  var IS_IPAD = /iPad/.test(UA) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  var IS_IPHONE = /iPhone|iPod/.test(UA);
  var IS_IOS = IS_IPAD || IS_IPHONE;
  var IS_ANDROID = /Android/i.test(UA);
  var IS_STANDALONE = (navigator.standalone === true) || !!(window.matchMedia && window.matchMedia('(display-mode: standalone)').matches);
  var MEM_GB = (typeof navigator.deviceMemory === 'number') ? navigator.deviceMemory : undefined;
  var LOW_POWER = IS_IOS || (MEM_GB !== undefined && MEM_GB <= 4);
  var PLATFORM_NAME = IS_IPAD ? 'ipad-ios' : (IS_IPHONE ? 'iphone-ios' : (IS_ANDROID ? 'android' : (/Mac/i.test(UA) ? 'macos' : (/Win/i.test(UA) ? 'windows' : 'linux'))));
  var IS_SECURE = (window.isSecureContext !== false);

  var AC = window.AudioContext || window.webkitAudioContext;
  var TOKEN_KEY = 'visible_device_token';
  var NAME_KEY = 'visible_device_name';
  var SETTINGS_KEY = 'visible_settings_v1';
  var PROFILE_KEY = 'visible_profile';
  var CLIENT_VERSION = '1.0.0';
  var CLIENT_BUILD = 'mateo-v81';
  var SW_STATE = { reg: null, hadController: false, lastUpdateAt: 0, reloading: false };

  var OUTPUT_MODES = ['auto', 'client', 'server'];
  var SCENE_PERSPECTIVES = ['upper', 'seated', 'standing', 'leaning', 'side'];
  var LOOK_PERSPECTIVES = ['shirtless', 'relaxed', 'boxers', 'swim', 'sleep', 'artistic'];
  var ALL_PERSPECTIVES = SCENE_PERSPECTIVES.concat(LOOK_PERSPECTIVES);
  var DISPLAY_MODES = ['auto', 'face', 'upper', 'seated', 'standing', 'leaning', 'side'];
  var DEFAULT_WARDROBE = [
    { id: 'freizeit', name: 'Standard', description: 'Weißes Muskelshirt & kurze Sommershorts', image: '/static/avatar/outfits/freizeit.jpg', available: true, private_only: false, display: 'standing' },
    { id: 'shirtless', name: 'Oberkörperfrei', description: 'Ohne Shirt, sommerliche Shorts', image: '/static/avatar/outfits/shirtless.jpg', available: true, private_only: true, display: 'shirtless' },
    { id: 'boxers', name: 'Boxershorts', description: 'Körperbetonte Boxershorts', image: '/static/avatar/outfits/boxers.jpg', available: true, private_only: true, display: 'boxers' },
    { id: 'swim', name: 'Badehose', description: 'Sommerliche Badehose', image: '/static/avatar/outfits/swim.jpg', available: true, private_only: true, display: 'swim' },
    { id: 'sleep', name: 'Schlafbekleidung', description: 'Bequeme Leinen-Schlafkleidung', image: '/static/avatar/outfits/sleep.jpg', available: true, private_only: false, display: 'sleep' },
    { id: 'artistic', name: 'Aktstudie', description: 'Ästhetische Aktdarstellung, Intimbereich verdeckt', image: '/static/avatar/outfits/artistic.jpg', available: true, private_only: true, display: 'artistic' },
    { id: 'relaxed', name: 'Entspannt', description: 'Sitzend, Oberkörper frei, Arme hinter dem Kopf', image: '/static/avatar/outfits/relaxed.jpg', available: true, private_only: true, display: 'relaxed' }
  ];
  var SCENES = ['living', 'sofa', 'balcony', 'kitchen'];
  var MOODS = ['auto', 'day', 'evening'];
  var DEFAULT_SETTINGS = {
    handsFree: false, bargeIn: true, captions: true,
    micEnabled: true, cameraEnabled: false,
    outputMode: 'auto', displayMode: 'auto', autoPerspective: true,
    wakeLock: true, wakeAuto: true, workMode: false,
    scene: 'living', timeMood: 'auto', outfit: '', visualAvatar: 'mateo_busch',
    avatarOutfit: 'alltag', avatarView: 'full', outfitsByAvatar: {}, livingOutfits: {}, avatar3dMigrated: false, scene3dAuto: false,
    apartmentWorld: true, cameraMode: 'auto', ambientSound: true,
    presentationMode: false, presentationBackground: 'black',
    language: 'de', volume: 100
  };
  var DEFAULT_MOTION = { tilt: 0.35, sway: 0.30, nod: 0.25, blink_ms: 4200, gaze: 0.30, energy: 0.35, lean: 0.15, smile: 0.45 };

  function defaultDeviceName() {
    if (IS_IPAD) return 'iPad';
    if (IS_IPHONE) return 'iPhone';
    if (IS_ANDROID) return 'Android-Gerät';
    if (/Mac/i.test(UA)) return 'Mac';
    return 'Browser';
  }

  /* =====================================================================
   * 2. Zustand & Einstellungen
   * ===================================================================== */
  var savedSettings = storeGetJSON(SETTINGS_KEY, null);
  var settings = Object.assign({}, DEFAULT_SETTINGS, savedSettings || {});

  var PRIVATE_LOOK_IDS = ['shirtless', 'relaxed', 'boxers', 'swim', 'artistic'];
  var ALL_OUTFIT_IDS = ['freizeit', 'shirtless', 'relaxed', 'boxers', 'swim', 'sleep', 'artistic'];
  var runtimePrivate = false;
  var activeScene = 'studio', showerMode = '', sceneEffectMode = '';
  var APARTMENT_SCENE_ROOM = { living: 'living', sofa: 'living', studio: 'living', bedroom: 'bedroom', kitchen: 'kitchen', study: 'study', sauna: 'sauna', fitness: 'fitness', bathroom: 'bathroom' };
  var APARTMENT_ROOM_SCENE = { living: 'living', bedroom: 'bedroom', kitchen: 'kitchen', study: 'study', sauna: 'sauna', fitness: 'fitness', bathroom: 'bathroom' };
  function apartmentLayout() { return (State && State.world && State.world.layout) || (typeof window !== 'undefined' && window.__MATEO_APARTMENT_LAYOUT) || null; }
  function roomForScene(scene) { return APARTMENT_SCENE_ROOM[String(scene || 'living')] || 'living'; }
  function sceneForRoom(room) { return APARTMENT_ROOM_SCENE[String(room || 'living')] || 'living'; }
  function apartmentRoomDef(room) { var L = apartmentLayout(); return (L && L.rooms && L.rooms[room]) || null; }
  function apartmentLocalToWorld(room, x, z, yaw) {
    var rd = apartmentRoomDef(room) || { offset: { x: 0, z: 0 }, yaw: 0 };
    var th = Number(rd.yaw) || 0, ox = Number((rd.offset || {}).x) || 0, oz = Number((rd.offset || {}).z) || 0;
    var c = Math.cos(th), sn = Math.sin(th);
    return { x: ox + x * c + z * sn, z: oz - x * sn + z * c, yaw: (Number(yaw) || 0) + th };
  }
  function apartmentWorldEnabled() {
    return !!settings.apartmentWorld && !!jannikPortrait && typeof jannikPortrait.setApartmentMode === 'function';
  }
  function worldActorState(actorKey) { return State.world.actors[actorKey === 'companion' ? 'companion' : 'primary']; }
  function worldDefaultTarget(room, fallbackX, fallbackZ) {
    var rd = apartmentRoomDef(room);
    var t = (rd && rd.default_target_local) || { x: fallbackX || 0, z: fallbackZ || 0 };
    return apartmentLocalToWorld(room, Number(t.x) || 0, Number(t.z) || 0, 0);
  }
  function apartmentLinkRoutePoints(route) {
    var out = [];
    (route || []).forEach(function (p) {
      var x = Number(p && p.x != null ? p.x : (p && p[0] != null ? p[0] : NaN));
      var z = Number(p && p.z != null ? p.z : (p && p[1] != null ? p[1] : NaN));
      if (isFinite(x) && isFinite(z)) out.push({ x: x, z: z });
    });
    return out;
  }

  function normalizeOutfitId(value) {
    if (value === 'nude' || value === 'privat') return 'nude';
    if (value === 'basis' || value === 'original') return 'basis';
    return value === 'sport' ? 'sport' : 'alltag';
  }
  var saunaReturnScene = 'living';
  function isBathroomBaseOnly() {
    return activeScene === 'bathroom' || !!showerMode ||
      ['bath', 'shave', 'care', 'run', 'hair', 'soap', 'rinse', 'brush'].indexOf(sceneEffectMode) >= 0;
  }
  function isSaunaArea() {
    return activeScene === 'sauna' || sceneEffectMode === 'sauna' || sceneEffectMode === 'aufguss';
  }
  function isBaseModelOnlyArea() {
    return isBathroomBaseOnly() || isSaunaArea();
  }
  function isBaseOnlyScene(scene) {
    return scene === 'bathroom' || scene === 'sauna';
  }
  function isApartmentActorInArea(avatarId, saunaOnly) {
    try {
      if (!(settings && settings.apartmentWorld && State && State.world && State.world.actors)) return null;
      var key = (companionAvatar && companionAvatar() && avatarId === companionAvatar()) ? 'companion' : 'primary';
      var a = State.world.actors[key] || {};
      var room = a.room || (key === 'primary' ? roomForScene(activeScene) : 'living');
      if (!room) return null;
      if (saunaOnly) return room === 'sauna';
      return room === 'sauna' || room === 'bathroom';
    } catch (e) { return null; }
  }
  function isApartmentActorSauna(avatarId) {
    var r = isApartmentActorInArea(avatarId, true); return r == null ? isSaunaArea() : !!r;
  }
  function isApartmentActorBaseOnly(avatarId) {
    var r = isApartmentActorInArea(avatarId, false); return r == null ? isBaseModelOnlyArea() : !!r;
  }
  function apartmentActorRoom(avatarId) {
    try {
      if (!(settings && settings.apartmentWorld && State.world && State.world.enabled)) return '';
      var key = (companionAvatar && companionAvatar() && avatarId === companionAvatar()) ? 'companion' : 'primary';
      return (State.world.actors[key] || {}).room || '';
    } catch (e) { return ''; }
  }
  function apartmentActorContext(avatarId, room) {
    if (!(settings && settings.apartmentWorld && State.world && State.world.enabled)) return '';
    room = room || apartmentActorRoom(avatarId);
    if (room === 'sauna') return 'sauna';
    if (room === 'bathroom') return 'bathroom';
    return '';
  }
  function sanitizeSettings() {
    if (typeof settings.visualAvatar !== 'string' || !/^[a-z_]{1,30}$/.test(settings.visualAvatar)) settings.visualAvatar = 'mateo';
    settings.avatarOutfit = normalizeOutfitId(settings.avatarOutfit);
    if (!settings.outfitsByAvatar || typeof settings.outfitsByAvatar !== 'object' || Array.isArray(settings.outfitsByAvatar)) settings.outfitsByAvatar = {};
    if (!settings.livingOutfits || typeof settings.livingOutfits !== 'object' || Array.isArray(settings.livingOutfits)) settings.livingOutfits = {};
    // Explicit per-avatar outfit preferences stay stored even for NUDE/Basis; access
    // is enforced at runtime in outfitForAvatar/outfitOptionsForAvatar via State.isPrivate.
    Object.keys(settings.livingOutfits).forEach(function (aid) {
      var raw = settings.livingOutfits[aid];
      if (raw !== '' && raw !== 'alltag' && raw !== 'sport' && raw !== 'nude' && raw !== 'privat' && raw !== 'basis' && raw !== 'original') { delete settings.livingOutfits[aid]; return; }
      if (!raw) { delete settings.livingOutfits[aid]; return; }
      settings.livingOutfits[aid] = normalizeOutfitId(raw);
    });
    Object.keys(settings.outfitsByAvatar).forEach(function (aid) {
      var raw = settings.outfitsByAvatar[aid];
      if (raw !== 'alltag' && raw !== 'sport' && raw !== 'nude' && raw !== 'privat' && raw !== 'basis' && raw !== 'original') { delete settings.outfitsByAvatar[aid]; return; }
      settings.outfitsByAvatar[aid] = normalizeOutfitId(raw);
    });
    if (settings.avatarView !== 'portrait') settings.avatarView = 'full';
    if (OUTPUT_MODES.indexOf(settings.outputMode) < 0) settings.outputMode = 'auto';
    if (DISPLAY_MODES.indexOf(settings.displayMode) < 0 && LOOK_PERSPECTIVES.indexOf(settings.displayMode) < 0) settings.displayMode = 'auto';
    if (SCENES.indexOf(settings.scene) < 0) settings.scene = 'living';
    if (MOODS.indexOf(settings.timeMood) < 0) settings.timeMood = 'auto';
    ['handsFree', 'bargeIn', 'captions', 'micEnabled', 'cameraEnabled', 'autoPerspective', 'wakeLock', 'wakeAuto', 'workMode', 'avatar3dMigrated', 'scene3dAuto',
       'apartmentWorld', 'ambientSound', 'presentationMode'].forEach(function (k) {
      settings[k] = !!settings[k];
    });
    if (['black', 'soft'].indexOf(settings.presentationBackground) < 0) settings.presentationBackground = 'black';
    if (['auto', 'follow_primary', 'follow_companion', 'fixed_room', 'overview'].indexOf(settings.cameraMode) < 0) settings.cameraMode = 'auto';
    if (typeof settings.outfit !== 'string') settings.outfit = '';
    if (settings.outfit && ALL_OUTFIT_IDS.indexOf(settings.outfit) < 0) settings.outfit = 'freizeit';
    // Freizügige Looks werden nie aus dem Speicher wiederhergestellt – sie erfordern immer den explizit
    // aktivierten Privatmodus der laufenden Sitzung. Innerhalb einer laufenden Privatmodus-Sitzung bleiben
    // sie als aktive Laufzeit-Einstellung erhalten (nur der Speicher-Stand wird bereinigt).
    if (!runtimePrivate) {
      if (PRIVATE_LOOK_IDS.indexOf(settings.displayMode) >= 0) {
        settings.displayMode = 'standing';
        if (PRIVATE_LOOK_IDS.indexOf(settings.outfit) >= 0) settings.outfit = 'freizeit';
      }
      if (PRIVATE_LOOK_IDS.indexOf(settings.outfit) >= 0) settings.outfit = 'freizeit';
    }
  }
  function settingsForStorage() {
    var out = Object.assign({}, settings);
    // v68: remember the last consciously chosen outfit per avatar across reloads
    // (including NUDE/Basis – the private-mode gate still blocks them outside
    // an explicitly active private session). Never store runtime NUDE locks or
    // automatic Living outfits; those are transient. 2D photo looks stay sanitised.
    out.outfitsByAvatar = {};
    Object.keys(settings.outfitsByAvatar || {}).forEach(function (aid) {
      var val = normalizeOutfitId(settings.outfitsByAvatar[aid]);
      if (val === 'alltag' || val === 'sport' || val === 'nude' || val === 'basis') out.outfitsByAvatar[aid] = val;
    });
    out.livingOutfits = {};
    Object.keys(settings.livingOutfits || {}).forEach(function (aid) {
      var val = settings.livingOutfits[aid];
      if (!val) return;
      val = normalizeOutfitId(val);
      if (val === 'alltag' || val === 'sport' || val === 'nude' || val === 'basis') out.livingOutfits[aid] = val;
    });
    if (PRIVATE_LOOK_IDS.indexOf(out.displayMode) >= 0) {
      out.displayMode = 'standing';
      if (PRIVATE_LOOK_IDS.indexOf(out.outfit) >= 0) out.outfit = 'freizeit';
    }
    if (PRIVATE_LOOK_IDS.indexOf(out.outfit) >= 0) out.outfit = 'freizeit';
    return out;
  }
  try {
    var _uq = new URLSearchParams((typeof location !== 'undefined' && location.search) || '');
    if (_uq.get('mateoView') === '1' || _uq.get('view') === 'mateo-view') settings.presentationMode = true;
    else if (_uq.get('mateoView') === '0') settings.presentationMode = false;
    var _ubg = _uq.get('mateoViewBg');
    if (_ubg === 'soft' || _ubg === 'black') settings.presentationBackground = _ubg;
  } catch (e) {}
  sanitizeSettings();

  var State = {
    token: storeGet(TOKEN_KEY, '') || '',
    proactive: { enabled: true, interval_s: 180, min_gap_s: 45 },
    preferences: { likes: '', dislikes: '', notes: '' },
    deviceName: storeGet(NAME_KEY, '') || defaultDeviceName(),
    hadSavedSettings: !!savedSettings,
    paired: false,
    cookieAuth: false,
    authPending: false,
    authChecked: false,
    appStarted: false,
    configLoaded: false,
    ws: 'offline',                 // offline | connecting | online | reconnecting
    ready: false,
    server: { name: 'Mateo', mode: '', modePref: '', state: 'idle', capabilities: {}, smart: null },
    personality: { name: 'Mateo', greeting: '', language: 'Deutsch' },
    sessionState: 'idle',          // idle | thinking | speaking
    emotion: null,
    lesson: null, lessonTimer: 0,
    asrLang: 'de', asrLangUntil: 0,
    wake: { enabled: false, words: ['Mateo'], active_window_s: 25, work_mode: false },
    turn: null,
    messages: [],
    latencyMs: null,
    profile: { id: storeGet(PROFILE_KEY, '') || '', name: '' },
    profiles: [],
    isPrivate: false,
    requiredOutfits: {},
    autoOutfits: {},
    display: { scene: settings.scene, timeMood: settings.timeMood, outfit: settings.outfit },

    voice: { mode: 'off', activeDeadline: 0, lastActivityAt: 0, override: null, overrideUntil: 0, overrideTimer: 0, wakeGreetingAt: 0, wakeGreetingTimer: 0, wakeTimerFiredAt: 0, wakeTurnId: 0, lastFinishedTurnId: null, pendingWakeCommand: null },
    mic: {
      stream: null, source: null, processor: null, analyser: null, sink: null, analyserBuf: null,
      granted: false, blocked: false, error: null, acquiring: null, persist: false,
      captureMode: 'idle', level: 0, smoothLevel: 0,
      procRms: 0, procAt: 0, procCount: 0, lastProc: 0, lastRecoverAt: 0, mutedSince: 0, stallSince: 0, audioKickAt: 0, attachedAt: 0,
      failCount: 0, nextRetryAt: 0
    },
    rec: null,
    transcribing: false,
    vad: { speechSince: 0, silenceSince: 0, bargeSince: 0, noiseFloor: 0.004, timer: 0, hist: [], lastAnalyserRms: 0, lastProcRms: 0, rmsSource: '', peakRms: 0, speechSamples: 0, lastTickAt: 0 },
    diag: { events: [], last: {}, lastDetail: {}, remoteAt: {}, session: Math.random().toString(36).slice(2, 10) },
    wakeCooldownUntil: 0,
    unlocked: false,
    unlockMode: '',
    pendingVideoPlay: null,
    playback: { videoPlaying: false, videoReady: false, startedAt: 0, endedAt: 0 },
    captions: { user: '', assistant: '' },
    ui: { settingsOpen: false, chatOpen: false, controlOpen: false, controlTab: 'avatars', activityCategory: 'all', activityType: 'all', activityQuery: '', activityTarget: 'primary', activityEditMode: false, activityEditing: null, lastActivityId: '', perm: null, returnFocus: null, confirmLogoutUntil: 0 },
    world: {
      enabled: false, layout: (typeof window !== 'undefined' && window.__MATEO_APARTMENT_LAYOUT) || null,
      actors: {
        primary: { avatar: '', room: 'living', x: 1.5, z: 11.17, status: 'idle', activity: '', activity_name: '', target_room: 'living', target_activity: '', outfit: '', mood: '', social: '', path: [], pending: 0 },
        companion: { avatar: '', room: 'living', x: 2.4, z: 10.7, status: 'off', activity: '', activity_name: '', target_room: 'living', target_activity: '', outfit: '', mood: '', social: '', path: [], pending: 0 }
      },
      observeKey: 'primary',
      focusRoom: 'living', cameraMode: 'auto', dayPhase: '', dayHour: -1,
      audio: { ctx: null, source: null, gain: null, playing: false },
      skipTravel: false, travelToken: 0, pendingLiving: null, lastLightAt: 0
    },
    living: {
      mode: 'manual', music: false, phase: '', phaseLabel: '', current: null, next: null,
      plan: [], playlist: [], musicPlaylist: [], companion: '', companions: [], ha: {},
      config: null, profile: {}, updatedAt: 0, manualHoldUntil: 0, bpm: 104,
      naturalTimer: 0, musicTimer: 0, musicCtx: null, musicGain: null,
      lastActionSeq: 0, activeAction: null, loaded: false, modeWanted: '', modeHoldUntil: 0,
      activeVariants: [], variantCurrentId: '', variantLastTime: null, variantSwitches: 0,
      variantSession: '', variantName: '', variantClip: '',
      pairs: [], pairIndex: {}, pairCount: 0, pairLoaded: false, pair: '', companionCurrent: null,
      residentsConfig: [], residentsCurrent: []
    },
    duo: { convId: '', sources: [], log: [], state: null, companionEmotion: null, speaking: '', lastSpeech: null },
    social: { state: null, feed: [] },
    gallery: null,
    wardrobe: DEFAULT_WARDROBE.map(function (x) { return Object.assign({}, x); }),
    assets: { rigBase: '/static/avatar/mateo.jpg', poster: '/static/avatar/mateo.jpg', seated: null, standing: null, upper: null, leaning: null, side: null, shirtless: null, relaxed: null, boxers: null, swim: null, sleep: null, artistic: null, posterSet: false },
    assetUrls: { mateo: '/static/avatar/mateo.jpg', seated: '/static/avatar/mateo-seated.jpg', standing: '/static/avatar/mateo-standing.jpg', upper: '/static/avatar/mateo-upper.jpg', leaning: '/static/avatar/mateo-leaning.jpg', side: '/static/avatar/mateo-side.jpg', shirtless: '/static/avatar/mateo-shirtless.jpg', relaxed: '/static/avatar/mateo-relaxed.jpg', boxers: '/static/avatar/mateo-boxers.jpg', swim: '/static/avatar/mateo-swim.jpg', sleep: '/static/avatar/mateo-sleep.jpg', artistic: '/static/avatar/mateo-artistic.jpg' },
    probeGen: 0, probing: null,
    probeDone: false,
    persp: { current: 'face', timer: 0 },
    camera: { stream: null, active: false, busy: false },
    wakeLock: { sentinel: null, videoOk: false, videoChecked: false, videoChecking: false },
    lastAmbient: null,
    logoutTimer: 0
  };

  function saveSettings() {
    sanitizeSettings();
    State.hadSavedSettings = true;
    storeSetJSON(SETTINGS_KEY, settingsForStorage());
  }

  /* =====================================================================
   * 3. DOM-Referenzen & UI-Bausteine
   * ===================================================================== */
  var els = {};
  function cacheEls() {
    ['stage', 'stageAmbient', 'sceneLayer', 'sceneImg', 'hero', 'rig', 'posterImg', 'serverVideo', 'wakeFlash',
      'brandName', 'statusPill', 'statusText', 'voiceMeter', 'emotionChip', 'emotionEmoji', 'emotionLabel', 'modeChip',
      'privateBadge', 'cameraPip', 'cameraVideo', 'cameraClose', 'snapBtn', 'bottomStack', 'lessonChip', 'lessonText',
      'captions', 'capUser', 'capAssistant', 'controls', 'btnChat', 'btnSpanish', 'btnMic', 'micIconIdle', 'micIconRec',
      'micSpinner', 'btnInterrupt', 'btnSettings', 'btnFullscreen', 'fsIconExpand', 'fsIconCompress', 'srStatus',
      'pairingOverlay', 'pairStatus', 'pairStatusText', 'pairForm', 'pairCode', 'pairName', 'pairError', 'pairSubmit',
      'unlockOverlay', 'unlockTitle', 'unlockNote', 'unlockBtn', 'permSheet', 'permIconUse', 'permTitle', 'permBody',
      'permCancel', 'permOk', 'settingsBackdrop', 'settingsSheet', 'settingsClose', 'profileChips', 'btnNotifPerm',
      'notifStatus', 'modeSeg', 'modeHint', 'displayOpts', 'wardrobeOpts', 'wardrobeHint', 'sceneLabel', 'moodLabel', 'openChatBtn', 'btnFullscreen2',
      'stConn', 'stMode', 'stWake', 'stPersp', 'stEmotion', 'stLatency', 'stEngine', 'stQuota', 'stDevice', 'btnLogout', 'chatBackdrop',
      'engineChip',
      'chatPanel', 'chatTitle', 'chatClose', 'chatLog', 'chatSpanish', 'chatForm', 'chatInput', 'chatSend', 'toast', 'wakeVideo',
      'wakeNotice', 'wakeNoticeDot', 'wakeWords', 'wakeHint',
      'btnControl', 'btnPrivate', 'controlFabs', 'controlBackdrop', 'controlSheet', 'controlClose', 'controlSub', 'avatarCards',
      'outfitAvatarName', 'outfitStatus', 'outfitPrivateHint', 'outfitCards', 'quickPrivate',
      'activityCategories', 'activityList', 'sceneCards', 'showerModes', 'viewModes',
      'toggleCylinder', 'cylH', 'cylD', 'cylLight',
      'livingBar', 'livingStatus', 'livingModeSwitch', 'livingPhase', 'livingMeta', 'livingActivity',
      'livingMusicBadge', 'livingMusicSwitch', 'livingChatterSwitch', 'livingHaSwitch', 'livingHaStatus',
      'livingPlaylist', 'livingMusicPlaylist', 'livingCompanion', 'livingSchedule', 'btnLivingSave',
      'livingSaveStatus', 'livingPlan', 'livingCompanions', 'livingResidents', 'livingResidentsStatus', 'livingOutfitPrimary', 'livingCompanionOutfit',
      'livingPairSelect', 'livingPairPlay', 'livingCompanionPlay', 'livingCompanionActivity',
      'livingDuoChatSwitch', 'livingDuoChatFreq', 'livingDuoStatus', 'livingDuoLog',
      'livingSocialLifeSwitch', 'livingSocialActivity', 'livingSocialIncludeUserSwitch', 'livingSocialStatus', 'livingSocialLog',
      'presentAvatars', 'companionRemove', 'companionOutfitBlock', 'companionOutfitName', 'companionOutfitStatus',
      'companionOutfitCards', 'activitySearch', 'activityTypeFilters', 'sharedActivities', 'activityTarget',
      'activityEditToggle', 'sceneAutoBtn', 'currentSceneName', 'currentSceneMeta', 'livingNowStrip',
      'controlGrab', 'controlHead', 'controlTabs', 'activityCategorySelect',
      'worldOverview', 'cameraModeSeg', 'ambientSoundSwitch', 'apartmentToggleBtn', 'lightStatus',
      'presentationSwitch', 'presentationBgSelect', 'mateoViewExit', 'mateoViewHud'].forEach(function (id) { els[id] = $(id); });
    State.meterBars = els.voiceMeter ? els.voiceMeter.getElementsByTagName('i') : [];
  }

  /* Toasts / freundliche Banner-Cards */
  function showToast(text, opts) {
    if (!text || !els.toast) return;
    opts = opts || {};
    var item = document.createElement('div');
    item.className = 'toast-item' + (opts.kind ? ' toast-' + opts.kind : '');
    if (opts.title) {
      var t = document.createElement('strong');
      t.className = 'toast-title';
      t.textContent = opts.title;
      item.appendChild(t);
    }
    var b = document.createElement('span');
    b.textContent = text;
    item.appendChild(b);
    els.toast.appendChild(item);
    while (els.toast.children.length > 2) els.toast.removeChild(els.toast.firstChild);
    var ms = opts.ms || 3600;
    setTimeout(function () {
      addClass(item, 'is-leaving');
      setTimeout(function () { if (item.parentNode) item.parentNode.removeChild(item); }, 320);
    }, ms);
  }

  function writeSr(text) { if (els.srStatus) els.srStatus.textContent = text; }

  function transientStatus(text, ms, announce) {
    State.voice.override = text;
    State.voice.overrideUntil = nowMs() + (ms || 2200);
    if (State.voice.overrideTimer) clearTimeout(State.voice.overrideTimer);
    State.voice.overrideTimer = setTimeout(function () {
      State.voice.override = null; State.voice.overrideUntil = 0;
      updateStatusPill(); renderSettingsStatus();
    }, (ms || 2200) + 30);
    if (announce) writeSr(text);
    updateStatusPill(); renderSettingsStatus();
  }

  /* Panels (Settings-Sheet, Chat-Slide-over) */
  function openPanel(panel, backdrop, focusEl) {
    if (!panel) return;
    State.ui.returnFocus = document.activeElement;
    if (backdrop) backdrop.removeAttribute('hidden');
    panel.removeAttribute('hidden');
    void panel.offsetWidth;
    addClass(panel, 'is-open');
    if (backdrop) addClass(backdrop, 'is-open');
    if (focusEl) setTimeout(function () { try { focusEl.focus({ preventScroll: true }); } catch (e) { try { focusEl.focus(); } catch (e2) {} } }, 90);
  }
  function closePanel(panel, backdrop) {
    if (!panel) return;
    removeClass(panel, 'is-open');
    if (backdrop) removeClass(backdrop, 'is-open');
    setTimeout(function () {
      if (!hasClass(panel, 'is-open')) {
        panel.setAttribute('hidden', '');
        if (backdrop) backdrop.setAttribute('hidden', '');
      }
    }, 430);
    var rf = State.ui.returnFocus;
    State.ui.returnFocus = null;
    if (rf && rf.focus) { try { rf.focus({ preventScroll: true }); } catch (e) { try { rf.focus(); } catch (e2) {} } }
  }

  function syncPanelClass() {
    toggleClass(document.body, 'panel-open', !!(State.ui.settingsOpen || State.ui.chatOpen || State.ui.controlOpen));
  }
  function openSettings() {
    if (State.ui.settingsOpen) return;
    if (State.ui.controlOpen) closeControl();
    State.ui.settingsOpen = true;
    syncPanelClass();
    renderSettings();
    openPanel(els.settingsSheet, els.settingsBackdrop, els.settingsClose);
  }
  function closeSettings() {
    if (!State.ui.settingsOpen) return;
    State.ui.settingsOpen = false;
    syncPanelClass();
    closePanel(els.settingsSheet, els.settingsBackdrop);
  }
  function openChat() {
    if (State.ui.chatOpen) return;
    if (State.ui.controlOpen) closeControl();
    State.ui.chatOpen = true;
    syncPanelClass();
    renderChat(true);
    openPanel(els.chatPanel, els.chatBackdrop, els.chatInput);
  }
  function closeChat() {
    if (!State.ui.chatOpen) return;
    State.ui.chatOpen = false;
    syncPanelClass();
    closePanel(els.chatPanel, els.chatBackdrop);
  }
  var CONTROL_TABS = ['avatars', 'activities', 'environment', 'mode', 'audio'];
  function normalizeControlTab(tab) {
    var map = { avatar: 'avatars', outfit: 'avatars', living: 'mode', scenes: 'environment', environment: 'environment',
      mode: 'mode', activities: 'activities', avatars: 'avatars', audio: 'audio', voice: 'audio', sprache: 'audio' };
    return map[tab] || '';
  }
  function openControl(tab) {
    var nt = normalizeControlTab(tab);
    if (nt) State.ui.controlTab = nt;
    if (State.ui.settingsOpen) closeSettings();
    if (State.ui.chatOpen) closeChat();
    if (State.ui.controlOpen) { renderControl(); return; }
    State.ui.controlOpen = true;
    syncPanelClass();
    renderControl();
    openPanel(els.controlSheet, els.controlBackdrop, els.controlClose);
  }
  function closeControl() {
    if (!State.ui.controlOpen) return;
    State.ui.controlOpen = false;
    State.ui.activityEditing = null;
    syncPanelClass();
    closePanel(els.controlSheet, els.controlBackdrop);
  }
  function setControlTab(tab) {
    var nt = normalizeControlTab(tab);
    if (!nt) return;
    State.ui.controlTab = nt;
    renderControl();
  }
  function anyOverlayOpen() {
    if (els.pairingOverlay && !els.pairingOverlay.hasAttribute('hidden')) return true;
    if (els.unlockOverlay && !els.unlockOverlay.hasAttribute('hidden')) return true;
    if (els.permSheet && !els.permSheet.hasAttribute('hidden')) return true;
    if (State.ui.settingsOpen || State.ui.chatOpen || State.ui.controlOpen) return true;
    return false;
  }

  /* Eigener transparenter Berechtigungs-Dialog (Mikrofon / Kamera) */
  var PERM_COPY = {
    mic: {
      icon: '#i-mic', title: 'Mikrofon erlauben', ok: 'Mikrofon aktivieren',
      body: 'Mateo hört nur zu, wenn du es möchtest: beim Sprechen, im Freisprechen oder – wenn eingeschaltet – auf seinen Namen „Mateo“. Die Sprache wird ausschließlich an deinen Mateo-Server gesendet und dort in Text umgewandelt. Du kannst das Mikrofon jederzeit in den Einstellungen abschalten.'
    },
    camera: {
      icon: '#i-camera', title: 'Kamera erlauben', ok: 'Kamera aktivieren',
      body: 'Die Kamera bleibt aus, bis du sie einschaltest. Du siehst nur eine kleine Vorschau auf deinem Gerät und entscheidest mit „Foto senden“, ob Mateo ein Bild bekommt. Das Bild wird nur auf deinem Mateo-Server verarbeitet.'
    }
  };
  function askPermission(kind) {
    return new Promise(function (resolve) {
      var copy = PERM_COPY[kind] || PERM_COPY.mic;
      if (State.ui.perm) { try { State.ui.perm.resolve(false); } catch (e) {} State.ui.perm = null; }
      State.ui.perm = { kind: kind, resolve: resolve };
      setAttr(els.permIconUse, 'xlink:href', copy.icon);
      setAttr(els.permIconUse, 'href', copy.icon);
      setText(els.permTitle, copy.title);
      setText(els.permBody, copy.body);
      setText(els.permOk, copy.ok);
      show(els.permSheet, true);
      setTimeout(function () { try { els.permCancel.focus(); } catch (e) {} }, 60);
    });
  }
  function resolvePermission(granted) {
    var p = State.ui.perm;
    if (!p) return;
    State.ui.perm = null;
    show(els.permSheet, false);
    try { p.resolve(!!granted); } catch (e) {}
  }

  /* =====================================================================
   * 4. AudioContext & Unlock
   * ===================================================================== */
  var audioCtx = null;
  var masterGain = null;

  function audioNow() { return audioCtx ? audioCtx.currentTime : 0; }
  function audioOutputLatency() {
    if (!audioCtx) return 0;
    var lat = Number(audioCtx.outputLatency || 0) || Number(audioCtx.baseLatency || 0) || 0;
    return Math.max(0, Math.min(0.25, isFinite(lat) ? lat : 0));
  }
  // v75: 3D animation & walking use a single monotonic visual clock independent of the
  // AudioContext. Audio clocks on iOS Safari can stop/freeze while state still reports
  // "running" (audio interruption, silent switch, PWA backgrounding, suspended output).
  // Previously movement advanced via performance.now() while the mixer advanced from the
  // frozen audio clock: avatars glided across the apartment in a standing pose. Speech
  // timeline start times are converted from audio time into this visual clock domain.
  var _visualClockLastPerf = 0;
  function rigVisualNow() {
    var perf = (typeof performance !== 'undefined' && performance.now) ? performance.now() / 1000 : Date.now() / 1000;
    if (!isFinite(perf)) return _visualClockLastPerf || 0;
    _visualClockLastPerf = perf;
    return perf;
  }
  function avatarClientClock() {
    if (jannikPortrait && typeof jannikPortrait._clientClock === 'function') return jannikPortrait._clientClock();
    return rigVisualNow();
  }
  function avatarDirectorClock() {
    return avatarClientClock() - ((jannikPortrait && jannikPortrait.epoch) || 0);
  }
  // Convert an AudioContext-time timestamp into the visual clock used by timeline segments.
  // Keeps the previous output-latency compensation when audio is actually running.
  function audioStartToVisual(audioT) {
    var t = Number(audioT);
    if (!isFinite(t)) return avatarClientClock();
    var nowA = audioNow();
    var delay = Math.max(0, Math.min(1.5, t - nowA));
    if (audioCtx && audioCtx.state === 'running') delay += audioOutputLatency();
    return avatarClientClock() + delay;
  }

  function speechDiagnostics() {
    var T = State.turn;
    return {
      turnId: T ? T.id : null,
      received: T ? T.received : 0,
      expected: T ? T.expected : null,
      scheduled: T ? T.localChunksScheduled : 0,
      queueDur: T ? +(Number(T.localQueueDur) || 0).toFixed(3) : 0,
      underruns: T ? T.underruns || 0 : 0,
      rebuffers: T ? T.rebuffers || 0 : 0,
      streaming: T ? T.localStreaming : null,
      audioState: audioCtx ? audioCtx.state : 'none',
      audioTime: audioCtx ? +Number(audioCtx.currentTime || 0).toFixed(3) : null,
      startedAt: T ? T.speechStartedAt || 0 : 0,
      localCursor: T ? +(Number(T.localCursor) || 0).toFixed(3) : 0,
      lastEnd: T ? +(Number(T.lastEnd) || 0).toFixed(3) : 0
    };
  }
  try { if (typeof window !== 'undefined') window.__mateoSpeechDiag = speechDiagnostics; } catch (e) {}

  function motionDiagnostics() {
    var c = jannikPortrait;
    var nowV = avatarClientClock();
    var act = c && c.action ? c.action : null;
    var clip = act && act.getClip && act.getClip() ? act.getClip() : null;
    var ws = c && (c.walkState || c.compWalkState) ? (c.walkState || c.compWalkState) : null;
    var bonePose = null;
    try {
      if (c && c.bones && window.THREE) {
        var feet = {};
        ['b__L_Foot__', 'b__R_Foot__', 'b__Pelvis__', 'b__L_Hand__', 'b__R_Hand__'].forEach(function (n) {
          if (c.bones[n]) { var v = new window.THREE.Vector3(); c.bones[n].getWorldPosition(v); feet[n] = [+v.x.toFixed(3), +v.y.toFixed(3), +v.z.toFixed(3)]; }
        });
        bonePose = feet;
      }
    } catch (e) {}
    var comp = c && c.companion ? c.companion : null;
    var cws = c && c.compWalkState ? c.compWalkState : null;
    var cact = comp && comp.action ? comp.action : null;
    return {
      build: CLIENT_BUILD,
      pageBuild: (document.querySelector('meta[name="mateo-build"]') || {}).content || '',
      serviceWorker: (navigator.serviceWorker && navigator.serviceWorker.controller) ? navigator.serviceWorker.controller.scriptURL : '',
      clock: {
        visualNow: +nowV.toFixed(3),
        directorNow: +avatarDirectorClock().toFixed(3),
        epoch: c && c.epoch !== undefined ? +Number(c.epoch).toFixed(3) : null,
        audioState: audioCtx ? audioCtx.state : 'none',
        audioTime: audioCtx ? +Number(audioCtx.currentTime || 0).toFixed(3) : null,
        hidden: !!document.hidden
      },
      client: c ? {
        active: !!c.active, loadedAvatar: c.loadedAvatar || '', loadedOutfit: c.loadedOutfit || '',
        currentClip: c.currentClip || '', fps: c.fps || 0,
        action: act ? {
          clip: clip ? clip.name : (c.currentClip || ''), time: +Number(act.time || 0).toFixed(3),
          duration: clip ? +Number(clip.duration || 0).toFixed(3) : 0,
          timeScale: +Number(act.timeScale || 1).toFixed(3),
          weight: +Number(act.getEffectiveWeight ? act.getEffectiveWeight() : (act.weight || 0)).toFixed(3),
          running: !!(act.isRunning && act.isRunning()), paused: !!act.paused, enabled: act.enabled !== false
        } : null,
        walk: ws ? {
          actor: ws === c.compWalkState ? 'companion' : 'primary', active: !!ws.active, phase: ws.phase || '',
          pos: [+Number(c.root.position.x).toFixed(3), +Number(c.root.position.y).toFixed(3), +Number(c.root.position.z).toFixed(3)],
          wsPos: ws.x != null ? [+Number(ws.x).toFixed(3), +Number(ws.z).toFixed(3)] : null,
          yaw: +Number(ws.yaw || 0).toFixed(3), speed: +Number(ws.speed || 0).toFixed(3),
          fullyWalked: ws.walked != null ? +Number(ws.walked).toFixed(3) : null,
          routeIndex: ws.idx, routeLen: (ws.route || []).length, clip: ws.clip || '', rate: ws.rate || 1
        } : null,
        bones: bonePose
      } : null,
      speech: speechDiagnostics(),
      companion: comp ? {
        active: !!(c.duo && c.duo.active), loadedAvatar: comp.loadedAvatar || '', currentClip: comp.currentClip || '',
        walk: cws ? { active: !!cws.active, phase: cws.phase || '', pos: [+Number(comp.root.position.x).toFixed(3), +Number(comp.root.position.y).toFixed(3), +Number(comp.root.position.z).toFixed(3)], wsPos: [ +Number(cws.x || 0).toFixed(3), +Number(cws.z || 0).toFixed(3) ], speed: +Number(cws.speed || 0).toFixed(3), clip: cws.clip || '' } : null,
        action: cact ? { clip: (cact.getClip && cact.getClip() && cact.getClip().name) || comp.currentClip || '', time: +Number(cact.time || 0).toFixed(3), timeScale: +Number(cact.timeScale || 1).toFixed(3), weight: +Number(cact.getEffectiveWeight ? cact.getEffectiveWeight() : (cact.weight || 0)).toFixed(3), running: !!(cact.isRunning && cact.isRunning()) } : null
      } : null
    };
  }
  try { if (typeof window !== 'undefined') { window.__mateoMotionDiag = motionDiagnostics; window.__mateoWalkDiag = motionDiagnostics; } } catch (e) {}

  function ensureAudioContext() {
    if (audioCtx) return audioCtx;
    if (!AC) return null;
    try { audioCtx = new AC({ latencyHint: 'interactive' }); }
    catch (e) { try { audioCtx = new AC(); } catch (e2) { audioCtx = null; return null; } }
    try {
      masterGain = audioCtx.createGain();
      masterGain.gain.value = Math.max(0, Math.min(1, (Number(settings.volume) || 0) / 100));
      masterGain.connect(audioCtx.destination);
      on(audioCtx, 'statechange', onAudioCtxState);
    } catch (e3) { logErr('audio graph', e3); }
    return audioCtx;
  }

  function silentKick(ctx) {
    try {
      var len = Math.max(1, Math.floor(ctx.sampleRate * 0.03));
      var buf = ctx.createBuffer(1, len, ctx.sampleRate);
      var src = ctx.createBufferSource();
      src.buffer = buf;
      src.connect(ctx.destination);
      src.start(0);
    } catch (e) {}
  }

  function primeAudioOnGesture() {
    var ctx = ensureAudioContext();
    if (!ctx) return null;
    if (ctx.state !== 'running') {
      try { var p = ctx.resume(); if (p && p.catch) p.catch(function () {}); } catch (e) {}
    }
    silentKick(ctx);
    return ctx;
  }

  function unlockAudio() {
    return new Promise(function (resolve) {
      var ctx = ensureAudioContext();
      if (!ctx) { resolve(false); return; }
      var finish = function () {
        silentKick(ctx);
        resolve(ctx.state === 'running');
      };
      if (ctx.state === 'running') { finish(); return; }
      var p = null;
      try { p = ctx.resume(); } catch (e) { p = null; }
      if (p && typeof p.then === 'function') {
        p.then(function () {
          setTimeout(function () {
            if (ctx.state !== 'running') { try { var p2 = ctx.resume(); if (p2 && p2.catch) p2.catch(function () {}); } catch (e) {} }
            setTimeout(finish, 80);
          }, 40);
        }, function () { setTimeout(finish, 120); });
      } else {
        setTimeout(finish, 160);
      }
    });
  }

  function ensureAudioRunning() {
    if (!audioCtx) return;
    if (audioCtx.state !== 'running') {
      try { var p = audioCtx.resume(); if (p && p.catch) p.catch(function () {}); } catch (e) {}
    }
  }

  function configureAudioSession() {
    // Feature-detected iOS 17+ WebKit Audio Session API: request play-and-record only while the mic is
    // enabled (keeps capture consistent while Mateo speaks); otherwise restore automatic audio routing.
    try {
      if (typeof navigator === 'undefined' || !navigator.audioSession) return;
      var want = (typeof settings !== 'undefined' && settings && settings.micEnabled) ? 'play-and-record' : 'auto';
      if (navigator.audioSession.type !== want) {
        navigator.audioSession.type = want;
        diag('audio_session', { type: String(navigator.audioSession.type || '') }, false);
      }
    } catch (e) {}
  }

  function onAudioCtxState() {
    if (!audioCtx) return;
    diag('audio_ctx_state', { state: audioCtx.state, mode: State.voice.mode, session: State.sessionState, hidden: document.hidden }, false);
    if (audioCtx.state === 'running') {
      if (State.unlocked) {
        if (State.unlockMode === 'resume' || State.unlockMode === 'video') hideUnlockOverlay();
        syncVoiceRuntime();
      }
    } else if (State.unlocked && hasAuth() && (State.voice.mode === 'passive' || State.voice.mode === 'active' || isTurnActive() || State.playback.videoPlaying)) {
      ensureAudioRunning();
      syncCaptureMode();
      setTimeout(function () {
        if (audioCtx && audioCtx.state !== 'running' && State.unlocked && hasAuth() && (State.voice.mode === 'passive' || State.voice.mode === 'active')) {
          diag('audio_ctx_blocked', { state: audioCtx.state, mode: State.voice.mode, snapshot: diagSnapshot() }, true);
          showUnlockOverlay('resume');
        }
      }, 650);
      diag('audio_ctx_nonrunning', { state: audioCtx.state, mode: State.voice.mode }, true);
    }
    updateAll();
  }

  function showUnlockOverlay(mode) {
    if (!hasAuth()) return;
    if (els.pairingOverlay && !els.pairingOverlay.hasAttribute('hidden')) return;
    if (State.unlockMode === 'start' && mode !== 'start') return;
    if (State.unlockMode === mode && els.unlockOverlay && !els.unlockOverlay.hasAttribute('hidden')) return;
    State.unlockMode = mode || 'start';
    if (mode === 'resume') {
      setText(els.unlockTitle, 'Tippen zum Fortsetzen');
      setText(els.unlockNote, 'Mateo wartet auf dich. Tippe, um Ton und Mikrofon wieder zu aktivieren.');
      setText(els.unlockBtn, 'Fortsetzen');
    } else if (mode === 'video') {
      setText(els.unlockTitle, 'Tippen, um Mateo zu hören');
      setText(els.unlockNote, 'Die Wiedergabe wartet auf deine Freigabe.');
      setText(els.unlockBtn, 'Weiter');
    } else {
      setText(els.unlockTitle, 'Tippen, um das Gespräch zu starten');
      setText(els.unlockNote, 'Aktiviere Audio & Mikrofon für Mateo. Er hört nur zu, wenn du es möchtest – du kannst alles in den Einstellungen abschalten.');
      setText(els.unlockBtn, 'Gespräch starten');
    }
    show(els.unlockOverlay, true);
  }
  function hideUnlockOverlay() {
    State.unlockMode = '';
    show(els.unlockOverlay, false);
  }

  function onAudioUnlocked() {
    State.unlocked = true;
    hideUnlockOverlay();
    configureAudioSession();
    ensureAudioContext();
    reconcileVoice('unlock');
    applyWakeLock();
    tryPlayWakeVideo();
    if (settings.ambientSound) updateAmbientAudio();
    updateAll();
  }

  function onUnlockTap() {
    // Direkt im Gesten-Kontext: ggf. wartendes Server-Video starten und Context wecken
    if (State.pendingVideoPlay) {
      var f = State.pendingVideoPlay; State.pendingVideoPlay = null;
      try { f(); } catch (e) {}
    }
    setText(els.unlockNote, 'Einen Moment …');
    unlockAudio().then(function (ok) {
      if (ok) onAudioUnlocked();
      else {
        setText(els.unlockNote, 'Audio konnte nicht gestartet werden. Bitte tippe erneut.');
        updateAll();
      }
    });
  }

  /* =====================================================================
   * 5. WebSocket-Verbindung
   * ===================================================================== */
  var WS = {
    sock: null, manual: false, backoffIdx: 0, timer: 0, pingTimer: 0, connectTimer: 0, lastMsgAt: 0,
    sockReady: false, everOpened: false, generation: 0, offlineEvent: false
  };
  var AUTH = { checking: false, retryTimer: 0 };
  var PREFETCH = { started: false };
  var BACKOFF_MS = [250, 500, 800, 1200, 1800, 2000];

  function wsOpen() { return !!(WS.sock && WS.sock.readyState === 1); }
  function wsUrl() { return (location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws'; }
  function hasAuth() { return !!(State.token || State.cookieAuth); }
  function authHeaders(extra) {
    var h = Object.assign({}, extra || {});
    if (State.token) h['Authorization'] = 'Bearer ' + State.token;
    return h;
  }
  function clearConnectTimer() { if (WS.connectTimer) { clearTimeout(WS.connectTimer); WS.connectTimer = 0; } }
  function sockSend(obj) {
    if (!wsOpen()) return false;
    try { WS.sock.send(JSON.stringify(obj)); return true; } catch (e) { logErr('ws send', e); return false; }
  }

  function helloCaps() {
    // Auto output always uses the local Canvas rig + progressive WAV chunks (no MP4 render wait, no video-chunk
    // gaps). Server-rendered video remains available as an explicit output mode (hello.mode = 'server').
    var caps = { prefer_server: false, low_power: LOW_POWER };
    if (MEM_GB !== undefined) caps.memory_gb = MEM_GB;
    return caps;
  }

  function sendAuth() {
    var hello = {
      name: State.deviceName,
      platform: PLATFORM_NAME,
      mode: settings.outputMode,
      caps: helloCaps()
    };
    if (State.profile.id) hello.profile = State.profile.id;
    var authMsg = { type: 'auth', role: 'device', hello: hello };
    if (State.token) authMsg.token = State.token;
    sockSend(authMsg);
  }

  function wsConnect() {
    if (!hasAuth()) { if (State.authPending) tryRestoreSession({}); return; }
    if (WS.sock && (WS.sock.readyState === 0 || WS.sock.readyState === 1)) return;
    if (WS.timer) { clearTimeout(WS.timer); WS.timer = 0; }
    if (WS.offlineEvent) { setConn('offline'); return; }
    WS.manual = false;
    WS.generation++;
    setConn(WS.backoffIdx > 0 ? 'reconnecting' : 'connecting');
    var sock;
    try { sock = new WebSocket(wsUrl()); } catch (e) { wsScheduleReconnect(); return; }
    WS.sock = sock;
    WS.sockReady = false;
    clearConnectTimer();
    // Never leave the UI hanging on a half-open WebSocket (e.g. during server restart or CPU-heavy warmup).
    WS.connectTimer = setTimeout(function () {
      if (WS.sock === sock && !WS.sockReady) { try { sock.close(); } catch (e) {} }
    }, 6000);
    sock.onopen = function () {
      if (WS.sock !== sock) return;
      WS.lastMsgAt = Date.now();
      WS.everOpened = true;
      sendAuth();
      startPing();
    };
    sock.onmessage = function (ev) {
      if (WS.sock !== sock) return;
      WS.lastMsgAt = Date.now();
      handleMessage(ev.data);
    };
    sock.onclose = function (ev) {
      if (WS.sock !== sock) return;
      WS.sock = null;
      stopPing(); clearConnectTimer();
      onSocketClosed(ev || {});
    };
    sock.onerror = function () { /* onclose folgt */ };
  }

  function wsScheduleReconnect() {
    if (WS.manual || !hasAuth() || WS.offlineEvent) return;
    if (State.authPending) { tryRestoreSession({}); return; }
    if (WS.timer) clearTimeout(WS.timer);
    var base = BACKOFF_MS[Math.min(WS.backoffIdx, BACKOFF_MS.length - 1)];
    WS.backoffIdx++;
    var delay = base + Math.round(Math.random() * 350);
    WS.timer = setTimeout(function () { WS.timer = 0; wsConnect(); }, delay);
  }

  function onSocketClosed(ev) {
    var wasReady = WS.sockReady;
    WS.sockReady = false;
    State.ready = false;
    stopPing();
    // Laufende Wiedergabe sauber beenden (Server setzt Turn nach Disconnect zurück)
    if (State.turn || State.playback.videoPlaying) stopPlaybackLocal();
    State.sessionState = 'idle';
    if (WS.manual || !hasAuth()) { if (State.authPending) tryRestoreSession({}); updateAll(); return; }
    // Auth-Fehler erkennen (Session abgelaufen / Token ungültig)
    var code = ev && ev.code;
    if (code === 4401 || code === 4403 || code === 4001 || code === 4003 || (code === 1008 && !wasReady)) {
      handleAuthFailure('Deine Sitzung ist abgelaufen. Bitte koppel das Gerät erneut.');
      return;
    }
    if (WS.offlineEvent) { setConn('offline'); return; }
    setConn('reconnecting');
    wsScheduleReconnect();
  }

  function forceReconnect() {
    var s = WS.sock;
    if (s) {
      WS.sock = null;
      try { s.onopen = null; s.onmessage = null; s.onclose = null; s.onerror = null; s.close(); } catch (e) {}
    }
    WS.sockReady = false;
    State.ready = false;
    stopPing();
    if (State.turn || State.playback.videoPlaying) stopPlaybackLocal();
    State.sessionState = 'idle';
    if (!hasAuth()) { if (State.authPending) tryRestoreSession({}); return; }
    if (WS.manual) return;
    if (WS.offlineEvent) { setConn('offline'); return; }
    setConn('reconnecting');
    if (!WS.timer) { WS.backoffIdx = 0; wsScheduleReconnect(); }
  }

  function startPing() {
    stopPing();
    WS.pingTimer = setInterval(function () {
      if (!wsOpen()) return;
      if (Date.now() - WS.lastMsgAt > 45000) { forceReconnect(); return; }   // Heartbeat-Timeout
      sockSend({ type: 'ping' });
    }, 20000);
  }
  function stopPing() { if (WS.pingTimer) { clearInterval(WS.pingTimer); WS.pingTimer = 0; } }

  function setConn(state) {
    if (State.ws === state) return;
    State.ws = state;
    updateAll();
  }

  /* ---- Protokoll-Handler ---- */
  function handleMessage(raw) {
    var msg;
    try { msg = JSON.parse(raw); } catch (e) { return; }
    if (!msg || typeof msg !== 'object' || !msg.type) return;
    switch (msg.type) {
      case 'ready': onReady(msg); break;
      case 'state': onState(msg); break;
      case 'lesson': onLesson(msg); break;
      case 'speak_chunk': onSpeakChunk(msg); break;
      case 'turn_done': onTurnDone(msg); break;
      case 'interrupted': onInterrupted(msg); break;
      case 'memory_added': break;
      case 'error': onServerError(msg); break;
      case 'mode': onMode(msg); break;
      case 'pong': break;
      case 'wake_detected': onWakeDetected(msg); break;
      case 'wake_state': break;
      case 'wake_rejected': break;
      case 'conversation': break;
      case 'auth_error': handleAuthFailure('Deine Sitzung ist abgelaufen oder das Gerät wurde widerrufen. Bitte koppel das Gerät erneut.'); break;
      case 'notification': onNotification(msg); break;
      case 'profile': onProfile(msg); break;
      case 'private': onPrivate(msg); break;
      case 'set_client': onSetClient(msg); break;
      case 'proactive': if (msg.text && State.captions && !State.captions.assistant) setAssistantCaption(String(msg.text)); break;
      case 'living_state': applyLivingPayload(msg, false); break;
      case 'living_action': onLivingAction(msg); break;
      case 'duo_speech': playDuoSpeech(msg); break;
      case 'duo_cancel': stopDuoAudio(msg && msg.reason || 'cancel'); break;
      case 'duo_state': onDuoState(msg); break;
      case 'social_state': onSocialState(msg); break;
      case 'social_event': onSocialEvent(msg); break;
      default: break;
    }
  }

  function applyServerModePref(pref) {
    if (OUTPUT_MODES.indexOf(pref) < 0) return;
    var now = Date.now();
    if (State.server.modeWanted && pref === State.server.modeWanted) {
      State.server.modePref = pref; State.server.modeWanted = ''; State.server.modeHoldUntil = 0;
      if (settings.outputMode !== pref) { settings.outputMode = pref; saveSettings(); }
      return;
    }
    if (State.server.modeHoldUntil && now < State.server.modeHoldUntil) return;
    State.server.modePref = pref;
    if (settings.outputMode !== pref) { settings.outputMode = pref; saveSettings(); }
  }

  function onReady(msg) {
    if (checkWebBuild(msg.web_build)) return;
    State.ready = true;
    WS.sockReady = true;
    WS.backoffIdx = 0;
    State.authPending = false;
    clearConnectTimer();
    WS.lastMsgAt = Date.now();
    State.ws = 'online';
    if (msg.name) setPersonalityName(msg.name);
    if (msg.greeting) State.personality.greeting = String(msg.greeting);
    if (msg.mode) State.server.mode = msg.mode;
    if (msg.mode_pref) applyServerModePref(msg.mode_pref);
    if (settings.language) sockSend({ type: 'set_language', language: settings.language === 'es' ? 'es' : 'de' });
    if (OUTPUT_MODES.indexOf(settings.outputMode) >= 0 && State.server.modePref !== settings.outputMode) {
      sockSend({ type: 'set_mode', mode: settings.outputMode });
    }
    State.server.capabilities = msg.capabilities || {};
    if (msg.display) State.server.display = msg.display;
    if (msg.avatar) { State.avatarCfg = msg.avatar; applyAvatarConfig(msg.avatar); }
    if (msg.emotion) applyEmotion(msg.emotion);
    if (msg.wake) applyWakeInfo(msg.wake, true);
    if (msg.smart) applySmartInfo(msg.smart);
    if (msg.living) {
      if (msg.living.config) State.living.config = msg.living.config;
      applyLivingPayload(msg.living, true);
      if (State.living.modeWanted && State.living.mode === State.living.modeWanted) {
        sockSend({ type: 'set_living', mode: State.living.modeWanted, avatar: settings.visualAvatar });
      }
    }
    if (msg.duo) { State.duo.state = msg.duo; if (Array.isArray(msg.duo_log)) State.duo.log = msg.duo_log.slice(-12); renderDuoUI(); }
    if (msg.social) { State.social.state = msg.social; if (Array.isArray(msg.social_log)) State.social.feed = msg.social_log.slice(-12); else if (Array.isArray(msg.social.feed)) State.social.feed = msg.social.feed.slice(-12); renderSocialUI(); }
    if (msg.client_defaults) applyServerDefaults(msg.client_defaults, true);
    if (!State.hadSavedSettings && ((msg.wake && msg.wake.work_mode === true) || State.wake.work_mode_default === true)) settings.workMode = true;
    if (typeof msg.private === 'boolean') { State.isPrivate = msg.private; renderPrivate(); }
    if (msg.wardrobe) applyWardrobeInfo(msg.wardrobe);
    if (msg.profiles || msg.profile) applyProfiles(msg.profiles, msg.profile);
    if (msg.recent && msg.recent.length && State.messages.length === 0) loadHistory(msg.recent);
    State.sessionState = msg.state || 'idle';
    if (msg.state === 'idle' && State.turn && State.turn.received === 0) finishTurnQuick(State.turn);
    // Begrüßung dezent als Untertitel, wenn noch kein Verlauf existiert
    if (!State.messages.length && State.personality.greeting && !State.captions.assistant) {
      setAssistantCaption(State.personality.greeting);
    }
    writeSr('Verbunden mit ' + (State.personality.name || 'Mateo') + '.');
    diag('ws_ready', { name: msg.name, wake: msg.wake, client: State.diag.session, platform: PLATFORM_NAME, standalone: IS_STANDALONE, ios: IS_IOS }, false);
    updateAll();
    if (State.token && !State.cookieAuth) syncSessionCookie();
    scheduleAssetPrefetch();
    loadPairCatalog();
    if (State.voice.mode === 'passive' || State.voice.mode === 'active') { syncVoiceRuntime(); sendWakeState('ready'); }
    else reconcileVoice('ready');
    syncClientContext();
  }

  function onState(msg) {
    if (msg.mode) State.server.mode = msg.mode;
    if (msg.emotion) applyEmotion(msg.emotion);
    if (msg.wake) { applyWakeInfo(msg.wake, false); }
    if (typeof msg.private === 'boolean' && msg.private !== State.isPrivate) { State.isPrivate = msg.private; renderPrivate(); }
    var st = msg.state;
    if (st === 'thinking') {
      State.sessionState = 'thinking';
      setRigActivity('thinking');
    } else if (st === 'speaking') {
      State.sessionState = 'speaking';
      setRigActivity('speaking');
    } else if (st === 'idle') {
      var T = State.turn;
      if (T && T.active) {
        // Server ist idle (z. B. nach Fehler, Timeout oder ohne playback_done): Turn sauber abschließen,
        // sobald die noch laufende Wiedergabe vorbei ist – sonst bliebe der Folgemodus blockiert.
        T.done = true;
        if (T.expected == null) T.expected = T.received;
        checkTurnComplete(T);
      } else {
        var wasBusy = State.sessionState !== 'idle';
        State.sessionState = 'idle';
        if (wasBusy) onTurnFinished('state_idle');
      }
    }
    updateAll();
  }

  function applyEmotion(e) {
    if (!e || !e.id) return;
    State.emotion = {
      id: e.id, label: e.label || e.id, emoji: e.emoji || '🙂',
      motion: Object.assign({}, DEFAULT_MOTION, e.motion || {})
    };
    if (rig) rig.setEmotion(State.emotion.motion);
    renderEmotion();
  }

  function onLesson(msg) {
    State.lesson = msg && msg.item ? msg : null;
    if (State.lesson) { State.asrLang = 'es'; State.asrLangUntil = nowMs() + 100000; }
    if (State.lessonTimer) { clearTimeout(State.lessonTimer); State.lessonTimer = 0; }
    if (State.lesson) {
      State.lessonTimer = setTimeout(function () { State.lesson = null; renderLesson(); }, 90000);
    }
    renderLesson();
  }

  function onServerError(msg) {
    var code = String(msg.code || '');
    if (code === 'living_invalid') {
      State.living.pendingSave = '';
      if (els.livingSaveStatus) setText(els.livingSaveStatus, String(msg.message || 'Living-Einstellungen ungültig.'));
    }
    if (code === 'auth' || code === 'unauthorized' || code === 'invalid_token' || code === 'pairing_required' || code === 'forbidden') {
      handleAuthFailure('Deine Sitzung ist abgelaufen. Bitte koppel das Gerät erneut.');
      return;
    }
    showToast(msg.message || 'Bei Mateo ist ein Fehler aufgetreten.');
  }

  function onMode(msg) {
    if (msg.mode) State.server.mode = msg.mode;
    if (msg.mode_pref) applyServerModePref(msg.mode_pref);
    updateAll();
  }

  /* =====================================================================
   * 6. Wiedergabe: Client-Modus (WebAudio) + Server-Video
   * ===================================================================== */
  var videoJobSeq = 0;
  // Client playback jitter buffer: collect a short cushion before starting so TTS streaming jitter / phrase
  // startup / network gaps do not reach the speakers; after a real underrun wait briefly and resume continuously.
  // Adaptive playback jitter buffer: complete (non-streaming) sentence chunks start immediately because the
  // chunk duration itself is the cushion; progressive streamed parts use a rate-based cushion derived from the
  // observed producer speed (audio seconds received per wall second) instead of a fixed large delay.
  var PLAY_START_CUSHION_S = 0.30;
  var PLAY_HOLD_MAX_MS = 900;
  var PLAY_REBUFFER_CUSHION_S = 0.16;
  var PLAY_REBUFFER_HOLD_MS = 180;

  function makeTurn(id) {
    var T = {
      id: (id === undefined) ? null : id,
      synthetic: (id === undefined || id === null),
      active: true, epoch: 0,
      chain: Promise.resolve(), busyChain: 0,
      done: false, expected: null, received: 0,
      lastEnd: 0, sources: [], cancelers: [], texts: [],
      persisted: false, finished: false, createdAt: nowMs(),
      videoJob: null, localScheduled: 0, checkTimer: 0, watchdog: 0,
      localQueue: [], localQueueDur: 0, localStarted: false, localHoldTimer: 0,
      localRebuffer: false, localRebufferStart: 0, localRebufferTimer: 0,
      localCursor: 0, localFadeNext: false, arrivalLog: [], localStreaming: null,
      localChunksScheduled: 0, localPrevDur: 0, localPrevEndedSentence: false,
      seenChunks: {}, underruns: 0, rebuffers: 0, speechStartedAt: 0, speechDiagnosticsAt: 0
    };
    return T;
  }

  function isTurnActive() { return !!(State.turn && State.turn.active); }

  function ensureTurn(turnId) {
    var T = State.turn;
    if (T && T.active && (T.id === turnId || (T.synthetic && T.received === 0))) {
      if (T.synthetic && turnId !== undefined && turnId !== null) { T.id = turnId; T.synthetic = false; }
      return T;
    }
    if (T && T.active) stopPlaybackLocal();
    T = makeTurn(turnId === undefined ? null : turnId);
    State.turn = T;
    if (T.synthetic) {
      T.watchdog = setTimeout(function () {
        if (State.turn === T && T.received === 0 && T.busyChain === 0) { T.done = true; T.expected = 0; checkTurnComplete(T); }
      }, 8000);
    }
    return T;
  }

  function registerCanceler(T, fn) { if (T && fn) T.cancelers.push(fn); }
  function removeCanceler(T, fn) {
    if (!T) return;
    var i = T.cancelers.indexOf(fn);
    if (i >= 0) T.cancelers.splice(i, 1);
  }

  function onSpeakChunk(msg) {
    if (msg.turn_id === undefined || msg.turn_id === null) return;
    var T = ensureTurn(msg.turn_id);
    // WebSocket reconnect/replay must never start the same chunk twice.
    if (msg.index !== undefined && msg.index !== null) {
      var key = String(msg.index) + ':' + String(msg.part === undefined ? '' : msg.part);
      if (T.seenChunks[key]) return;
      T.seenChunks[key] = true;
    }
    T.received++;
    if (State.voice.wakeGreetingTimer) { clearTimeout(State.voice.wakeGreetingTimer); State.voice.wakeGreetingTimer = 0; }
    State.voice.wakeGreetingAt = 0;
    if (msg.speaker === 'companion') {
      State.duo.companionEmotion = msg.emotion || State.duo.companionEmotion;
      if (jannikPortrait && jannikPortrait.setCompanionEmotion) jannikPortrait.setCompanionEmotion(msg.emotion && msg.emotion.id);
    } else if (msg.emotion) applyEmotion(msg.emotion);
    if (msg.text) T.texts.push(String(msg.text));
    var kind = (msg.mode === 'server' && msg.video) ? 'video' : 'local';
    enqueueJob(T, { kind: kind, chunk: msg });
    if (State.sessionState === 'idle') State.sessionState = 'speaking';
    clearPreRoll();
    touchVoiceActivity();
    setRigActivity('speaking');
    updateAll();
  }

  function enqueueJob(T, job) {
    job.epoch = T.epoch;
    T.busyChain++;
    T.chain = T.chain.then(function () {
      if (State.turn !== T || T.epoch !== job.epoch) return null;
      return (job.kind === 'video') ? runVideoJob(T, job) : runLocalJob(T, job);
    }).catch(function (err) {
      logErr('chunk job', err);
      return null;
    }).then(function () {
      T.busyChain = Math.max(0, T.busyChain - 1);
      if (State.turn === T) { pumpLocal(T); checkTurnComplete(T); updateStageView(); updateAll(); }
    });
  }

  /* ---- Audio-Dekodierung mit Callback/Promise-Kompatibilität (altes Safari) ---- */
  function decodeAudioCompat(arrayBuffer) {
    return new Promise(function (resolve, reject) {
      var ctx = ensureAudioContext();
      if (!ctx) { reject(new Error('kein AudioContext')); return; }
      var settled = false;
      var ok = function (buf) { if (settled) return; settled = true; resolve(buf); };
      var fail = function (err) { if (settled) return; settled = true; reject(err || new Error('decode')); };
      var p = null;
      try { p = ctx.decodeAudioData(arrayBuffer, ok, fail); } catch (e) { fail(e); return; }
      if (p && typeof p.then === 'function') p.then(ok, fail);
    });
  }

  function fetchDecodeAudio(url) {
    if (!url) return Promise.resolve(null);
    return fetch(url, { cache: 'no-store' }).then(function (res) {
      if (!res.ok) throw new Error('audio http ' + res.status);
      return res.arrayBuffer();
    }).then(function (ab) {
      return decodeAudioCompat(ab);
    }).catch(function (err) {
      logErr('audio chunk', err);
      showToast('Ein Sprachteil konnte nicht geladen werden.');
      return null;
    });
  }

  function scheduleAtCtx(T, target, fn) {
    var cancelled = false, timer = 0;
    var cancel = function () { cancelled = true; if (timer) { clearTimeout(timer); timer = 0; } removeCanceler(T, cancel); };
    registerCanceler(T, cancel);
    var check = function () {
      timer = 0;
      if (cancelled || State.turn !== T || T.epoch !== 0 && false) return;
      if (!audioCtx || audioCtx.currentTime >= target - 0.012) {
        removeCanceler(T, cancel);
        if (!cancelled && State.turn === T) { try { fn(); } catch (e) { logErr('sched fn', e); } }
        return;
      }
      timer = setTimeout(check, 50);
    };
    timer = setTimeout(check, 12);
  }

  function ctxDelay(T, seconds) {
    return new Promise(function (resolve) {
      if (!(seconds > 0.005) || !audioCtx) { resolve(); return; }
      var target = audioCtx.currentTime + seconds;
      var done = false, timer = 0;
      var finish = function () { if (done) return; done = true; if (timer) clearTimeout(timer); removeCanceler(T, cancel); resolve(); };
      var cancel = function () { finish(); };
      registerCanceler(T, cancel);
      var check = function () {
        if (done) return;
        if (State.turn !== T || !audioCtx || audioCtx.currentTime >= target - 0.01) { finish(); return; }
        timer = setTimeout(check, 60);
      };
      timer = setTimeout(check, 60);
    });
  }

  function base64ToArrayBuffer(b64) {
    var bin = atob(b64), len = bin.length, bytes = new Uint8Array(len);
    for (var i = 0; i < len; i++) bytes[i] = bin.charCodeAt(i);
    return bytes.buffer;
  }

  /* ---- Lokaler Chunk: dekodieren, in den Jitter-Puffer legen; pumpLocal plant lückenlos in AudioContext-Zeit ---- */
  function clearLocalTimers(T) {
    if (!T) return;
    if (T.localHoldTimer) { clearTimeout(T.localHoldTimer); T.localHoldTimer = 0; }
    if (T.localRebufferTimer) { clearTimeout(T.localRebufferTimer); T.localRebufferTimer = 0; }
  }
  function resetLocalPlayback(T) {
    if (!T) return;
    clearLocalTimers(T);
    T.localQueue = []; T.localQueueDur = 0; T.localStarted = false; T.localRebuffer = false; T.localFadeNext = false;
    T.arrivalLog = []; T.localStreaming = null; T.localChunksScheduled = 0; T.localPrevDur = 0; T.localPrevEndedSentence = false;
  }
  function localAllReceived(T) {
    var expected = (T.expected == null) ? T.received : T.expected;
    return !!(T.done && T.busyChain === 0 && T.received >= expected);
  }
  function runLocalJob(T, job) {
    var msg = job.chunk;
    if (!msg.audio && !msg.audio_b64) return Promise.resolve(null);
    var bufPromise;
    if (msg.audio_b64) {
      try { bufPromise = decodeAudioCompat(base64ToArrayBuffer(msg.audio_b64)); }
      catch (e) { logErr('audio inline', e); bufPromise = Promise.resolve(null); }
      bufPromise = bufPromise.catch(function (err) {
        logErr('audio inline decode', err);
        return msg.audio ? fetchDecodeAudio(msg.audio) : null;
      });
    } else {
      bufPromise = fetchDecodeAudio(msg.audio);
    }
    return bufPromise.then(function (buffer) {
      if (!buffer) return null;
      if (State.turn !== T || T.epoch !== job.epoch || !audioCtx) return null;
      var dur = (buffer.duration && isFinite(buffer.duration)) ? buffer.duration : (Number(msg.duration) || 1);
      if (T.localStreaming === null) T.localStreaming = !!msg.streaming;
      T.arrivalLog.push({ t: nowMs() / 1000, d: dur });
      if (T.arrivalLog.length > 10) T.arrivalLog.shift();
      T.localQueue.push({ buffer: buffer, msg: msg, dur: dur });
      T.localQueueDur += dur;
      pumpLocal(T);
      return null;
    });
  }

  function scheduleLocalItem(T, item, startAt) {
    var msg = item.msg, buffer = item.buffer, dur = item.dur;
    var src = audioCtx.createBufferSource();
    src.buffer = buffer;
    var sink = masterGain || audioCtx.destination;
    if (T.localFadeNext) {
      /* Nach einer echten Lücke (Rebuffer/Underrun) 5 ms einblenden; nahtlose Teile bleiben unverändert. */
      try {
        var fadeG = audioCtx.createGain();
        fadeG.gain.setValueAtTime(0, startAt);
        fadeG.gain.linearRampToValueAtTime(1, startAt + 0.005);
        fadeG.connect(sink);
        src.connect(fadeG);
        sink = null;
      } catch (eFade) { sink = masterGain || audioCtx.destination; }
      T.localFadeNext = false;
    }
    if (sink) src.connect(sink);
    T.sources.push(src);
    T.localScheduled++;
    if (!State.playback.startedAt) State.playback.startedAt = nowMs() + Math.max(0, startAt - audioCtx.currentTime) * 1000;
    var visualStart = audioStartToVisual(startAt);
    if (rig) rig.addTimeline(msg.timeline || null, visualStart, dur, rigVisualNow);
    if (jannikPortrait) {
      if (msg.speaker === 'companion' && jannikPortrait.companionTimeline) jannikPortrait.companionTimeline(msg.timeline || null, visualStart, dur);
      else jannikPortrait.timeline(msg.timeline || null, visualStart, dur);
    }
    src.onended = function () {
      var idx = T.sources.indexOf(src);
      if (idx >= 0) T.sources.splice(idx, 1);
      T.localScheduled = Math.max(0, T.localScheduled - 1);
      if (State.turn === T) { updateStageView(); updateAll(); }
    };
    scheduleAtCtx(T, startAt, function () {
      if (State.turn !== T) return;
      T.currentChunk = msg;
      if (msg.text) setAssistantCaption((msg.speaker === 'companion' && msg.speaker_name ? msg.speaker_name + ': ' : '') + msg.text);
      updateStageView(); updateAll();
    });
    try { src.start(startAt); } catch (e) { try { src.start(0); } catch (e2) { logErr('start source', e2); } }
  }

  /* ---- Autonome Avatar-Gespräche: zweiter Audiokanal mit Lippensynchronisation & Gesten ---- */
  function stopDuoAudio(reason) {
    var d = State.duo;
    if (!d) return;
    if (d.gestureTimer) { clearTimeout(d.gestureTimer); d.gestureTimer = 0; }
    var list = (d.sources || []).slice();
    d.sources = [];
    for (var i = 0; i < list.length; i++) {
      var it = list[i];
      try { it.src.onended = null; it.src.stop(0); } catch (e) {}
      try { it.src.disconnect(); } catch (e) {}
      try { it.gain.disconnect(); } catch (e) {}
    }
    d.speaking = '';
    if (d.speakTimer) { clearTimeout(d.speakTimer); d.speakTimer = 0; }
    if (jannikPortrait && jannikPortrait.setDuoSpeaking) jannikPortrait.setDuoSpeaking('');
    if (jannikPortrait && jannikPortrait.clearCompanionSpeech) jannikPortrait.clearCompanionSpeech();
    if (!State.turn && jannikPortrait && jannikPortrait.clear) jannikPortrait.clear();
    if (reason !== 'new') renderDuoUI();
  }
  function playDuoSpeech(msg) {
    if (!msg || !msg.text) return;
    var d = State.duo;
    if (!d.sources) d.sources = [];
    if (msg.conv_id && d.convId && d.convId !== msg.conv_id) stopDuoAudio('new');
    if (msg.conv_id) d.convId = msg.conv_id;
    var ctx = ensureAudioContext();
    if (ctx && ctx.state === 'suspended' && ctx.resume) { try { ctx.resume(); } catch (e) {} }
    var durHint = Math.max(0.2, Number(msg.duration) || 1);
    var gesture = msg.gesture || {};
    if (msg.interrupt) {
      var prevSpeaker = d.speaking || '';
      var oldList = d.sources.slice();
      for (var k = 0; k < oldList.length; k++) {
        var oldRec = oldList[k];
        try { oldRec.gain.gain.cancelScheduledValues(ctx.currentTime); oldRec.gain.gain.setTargetAtTime(0.0, ctx.currentTime, 0.035); } catch (e) {}
        (function (rec) {
          setTimeout(function () {
            try { rec.src.onended = null; rec.src.stop(0); } catch (e) {}
            try { rec.src.disconnect(); rec.gain.disconnect(); } catch (e) {}
            var idx = d.sources.indexOf(rec);
            if (idx >= 0) d.sources.splice(idx, 1);
          }, 180);
        })(oldRec);
      }
      if (prevSpeaker === 'companion') {
        if (jannikPortrait && jannikPortrait.clearCompanionSpeech) jannikPortrait.clearCompanionSpeech();
      } else if (prevSpeaker === 'primary' && jannikPortrait && jannikPortrait.clear) {
        jannikPortrait.clear();
      }
    }
    var entry = { speaker: msg.speaker, speaker_name: msg.speaker_name || msg.speaker,
      text: msg.text, ts: Date.now(), emotion: msg.emotion || null, interrupt: !!msg.interrupt,
      source: msg.source || '', conv_id: msg.conv_id || '' };
    d.log.push(entry);
    if (d.log.length > 14) d.log = d.log.slice(-14);
    d.speaking = msg.speaker || '';
    if (jannikPortrait && jannikPortrait.setDuoSpeaking) jannikPortrait.setDuoSpeaking(msg.speaker || '');
    if (d.speakTimer) clearTimeout(d.speakTimer);
    d.speakTimer = setTimeout(function () {
      d.speakTimer = 0;
      if (!d.sources || !d.sources.length) {
        d.speaking = '';
        if (jannikPortrait && jannikPortrait.setDuoSpeaking) jannikPortrait.setDuoSpeaking('');
        renderDuoUI();
      }
    }, Math.max(1200, (durHint + 1.5) * 1000));
    d.lastSpeech = { speaker: msg.speaker, speaker_name: msg.speaker_name, text: msg.text,
      avatar: msg.speaker_avatar, emotion: msg.emotion && msg.emotion.id, gesture: gesture, ts: Date.now() };
    if (msg.speaker === 'companion') {
      d.companionEmotion = msg.emotion || d.companionEmotion;
      if (jannikPortrait && jannikPortrait.setCompanionEmotion) jannikPortrait.setCompanionEmotion(msg.emotion && msg.emotion.id);
    } else if (msg.emotion) {
      applyEmotion(msg.emotion);
    }
    try { setAssistantCaption((msg.speaker_name ? msg.speaker_name + ': ' : '') + msg.text); renderCaptions(); } catch (e) {}
    try { writeSr((msg.speaker_name || '') + ': ' + msg.text); } catch (e) {}
    if (jannikPortrait && jannikPortrait.playDuoGesture) {
      jannikPortrait.playDuoGesture(msg.speaker || 'primary', gesture.speaker || 'nod',
        Math.max(0.8, Math.min(2.4, durHint * 0.7)));
      if (d.gestureTimer) { clearTimeout(d.gestureTimer); d.gestureTimer = 0; }
      var listenerRole = msg.listener || (msg.speaker === 'companion' ? 'primary' : 'companion');
      var delay = Math.max(80, Number(gesture.listener_delay_ms) || 260);
      var convAt = d.convId;
      d.gestureTimer = setTimeout(function () {
        d.gestureTimer = 0;
        if (!jannikPortrait || !jannikPortrait.playDuoGesture || d.convId !== convAt) return;
        jannikPortrait.playDuoGesture(listenerRole, gesture.listener || 'nod',
          Math.max(0.7, Math.min(2.0, durHint * 0.55)));
      }, delay);
    }
    var timeline = msg.timeline || null;
    var decode = null;
    if (msg.audio_b64) {
      try { decode = decodeAudioCompat(base64ToArrayBuffer(msg.audio_b64)); } catch (e) { decode = null; }
      if (decode) decode = decode.catch(function () { return msg.audio ? fetchDecodeAudio(msg.audio) : null; });
    } else if (msg.audio) {
      decode = fetchDecodeAudio(msg.audio);
    }
    renderDuoUI();
    if (!decode || !ctx) return;
    decode.then(function (buffer) {
      if (!buffer || !audioCtx) return;
      if (msg.conv_id && State.duo.convId && msg.conv_id !== State.duo.convId) return;
      var startAt = audioCtx.currentTime + 0.04;
      var visualStart = audioStartToVisual(startAt);
      var dur = (buffer.duration && isFinite(buffer.duration)) ? buffer.duration : durHint;
      var src = audioCtx.createBufferSource(); src.buffer = buffer;
      var gain = audioCtx.createGain(); gain.gain.value = 1.0;
      var sink = masterGain || audioCtx.destination;
      src.connect(gain); gain.connect(sink);
      var rec = { src: src, gain: gain, speaker: msg.speaker, convId: msg.conv_id || '' };
      State.duo.sources.push(rec);
      src.onended = function () {
        var idx = State.duo.sources.indexOf(rec);
        if (idx >= 0) State.duo.sources.splice(idx, 1);
        try { src.disconnect(); gain.disconnect(); } catch (e) {}
        if (!State.duo.sources.length) { State.duo.speaking = ''; renderDuoUI(); }
      };
      if (jannikPortrait && timeline) {
        if (msg.speaker === 'companion') {
          if (jannikPortrait.companionTimeline) jannikPortrait.companionTimeline(timeline, visualStart, dur);
        } else if (jannikPortrait.timeline) {
          jannikPortrait.timeline(timeline, visualStart, dur);
        }
      }
      try { src.start(startAt); } catch (e) { try { src.start(0); } catch (e2) {} }
    }).catch(function () {});
  }
  function onDuoState(msg) {
    if (!msg || typeof msg !== 'object') return;
    State.duo.state = msg;
    if (Array.isArray(msg.log)) State.duo.log = msg.log.slice(-14);
    if (msg.companion && msg.companion.mood) {
      State.duo.companionEmotion = { id: msg.companion.mood, label: msg.companion.label, emoji: msg.companion.emoji };
      if (jannikPortrait && jannikPortrait.setCompanionEmotion) jannikPortrait.setCompanionEmotion(msg.companion.mood);
    }
    renderDuoUI();
    renderLivingUI();
  }
  function renderDuoUI() {
    var st = State.duo.state || {};
    if (els.livingDuoStatus) {
      var bits = [];
      if (st.primary) bits.push((st.primary.name || 'Avatar') + ': ' + (st.primary.emoji || '') + ' ' + (st.primary.label || st.primary.mood || '–'));
      if (st.companion) bits.push((st.companion.name || 'Companion') + ': ' + (st.companion.emoji || '') + ' ' + (st.companion.label || st.companion.mood || '–'));
      if (st.relationship) {
        var rel = st.relationship;
        bits.push('Sympathie ' + Math.round(Number(rel.affinity) || 0) + '/100');
        bits.push('Vertrautheit ' + Math.round(Number(rel.familiarity) || 0));
        bits.push('Erinnerungen ' + (Number(rel.shared_memories_count) || 0));
        if (Number(rel.tension) > 0.3) bits.push('leichte Spannung');
      }
      if (!st.companion) bits.push('Kein Companion aktiv – autonome Gespräche brauchen einen zweiten Avatar.');
      setText(els.livingDuoStatus, bits.join(' · '));
    }
    if (els.livingDuoLog) {
      var log = State.duo.log || [];
      var sig = log.map(function (x) { return (x.ts || 0) + ':' + (x.speaker || '') + ':' + (x.text || '').slice(0, 30); }).join('|') + '|' + (State.duo.speaking || '');
      if (els.livingDuoLog.dataset.sig !== sig) {
        els.livingDuoLog.dataset.sig = sig;
        els.livingDuoLog.innerHTML = '';
        if (!log.length) {
          els.livingDuoLog.appendChild(makeEl('p', 'hint', 'Noch kein autonomes Gespräch – die Avatare beginnen von selbst, sobald der Living Mode läuft.'));
        } else {
          log.slice(-6).forEach(function (item) {
            var row = makeEl('div', 'living-duo-line' + (item.speaker === 'companion' ? ' is-companion' : ''));
            row.appendChild(makeEl('strong', null, (item.speaker_name || item.speaker || 'Avatar') + ': '));
            row.appendChild(document.createTextNode(String(item.text || '')));
            els.livingDuoLog.appendChild(row);
          });
        }
      }
    }
  }
  function onSocialState(msg) {
    if (!msg || typeof msg !== 'object') return;
    State.social.state = msg;
    if (Array.isArray(msg.feed)) State.social.feed = msg.feed.slice(-12);
    renderSocialUI();
    renderLivingUI();
  }
  function onSocialEvent(msg) {
    if (!msg || typeof msg !== 'object') return;
    if (msg.mode === 'return_greeting' && msg.text) {
      showToast(String(msg.text), { kind: 'ok', ms: 3600 });
    } else if (msg.mode) {
      var label = msg.mode === 'shared' ? 'Gemeinsam' : (msg.mode === 'withdraw' ? 'Rückzug' : (msg.mode === 'rest' ? 'Ruhe' : 'Eigenzeit'));
      if (msg.focus) label += ' · ' + ({relax:'entspannen', talk:'reden', sport:'Sport', dance:'tanzen', couple:'Nähe', bed:'Bett', quiet:'Ruhe'}[msg.focus] || msg.focus);
      if (msg.text) showToast(label + ': ' + msg.text, { ms: 2600 });
    }
  }
  function renderSocialUI() {
    var st = State.social.state || {};
    var cfg = livingConfig();
    var enabled = st.social_life !== undefined ? st.social_life !== false : cfg.social_life !== false;
    var level = st.social_activity || cfg.social_activity || 'balanced';
    var includeUser = st.social_include_user !== undefined ? st.social_include_user !== false : cfg.social_include_user !== false;
    if (els.livingSocialLifeSwitch) {
      setAttr(els.livingSocialLifeSwitch, 'aria-checked', enabled ? 'true' : 'false');
      els.livingSocialLifeSwitch.disabled = !State.living.companion || State.isPrivate;
    }
    if (els.livingSocialActivity) {
      if (['calm', 'balanced', 'lively'].indexOf(level) < 0) level = 'balanced';
      if (els.livingSocialActivity.value !== level) els.livingSocialActivity.value = level;
      els.livingSocialActivity.disabled = !State.living.companion || State.isPrivate || !enabled;
    }
    if (els.livingSocialIncludeUserSwitch) {
      setAttr(els.livingSocialIncludeUserSwitch, 'aria-checked', includeUser ? 'true' : 'false');
      els.livingSocialIncludeUserSwitch.disabled = !State.living.companion || State.isPrivate || !enabled;
    }
    if (els.livingSocialStatus) {
      var bits = [];
      bits.push('Sozialleben: ' + (State.isPrivate ? 'im Privatmodus aus' : (enabled ? 'aktiv' : 'aus')));
      if (!State.living.companion) bits.push('kein Companion gewählt');
      else {
        bits.push('Aktivität: ' + ({calm:'Ruhig', balanced:'Ausgewogen', lively:'Lebhaft'}[level] || 'Ausgewogen'));
        bits.push(includeUser ? 'Nutzer einbeziehen' : 'Nutzer nicht einbeziehen');
      }
      var rel = st.relationship || (State.duo.state && State.duo.state.relationship);
      if (rel && !State.isPrivate) {
        bits.push((rel.bond || 'Beziehung') + ' · Sympathie ' + Math.round(Number(rel.affinity) || 0) + '/100');
        bits.push('Erlebnisse ' + (Number(rel.shared_memories_count) || 0));
      }
      if (st.plan && st.plan.mode) bits.push('letzter Plan: ' + ({shared:'gemeinsam', parallel:'eigenständig', withdraw:'Rückzug', rest:'Ruhe'}[st.plan.mode] || st.plan.mode));
      setText(els.livingSocialStatus, bits.join(' · '));
    }
    if (els.livingSocialLog) {
      var feed = State.social.feed || (st.feed || []);
      var sig = feed.map(function (x) { return (x.ts || 0) + ':' + (x.kind || '') + ':' + String(x.text || x.name || '').slice(0, 24); }).join('|');
      if (els.livingSocialLog.dataset.sig !== sig) {
        els.livingSocialLog.dataset.sig = sig;
        els.livingSocialLog.innerHTML = '';
        if (!feed.length) {
          els.livingSocialLog.appendChild(makeEl('p', 'hint', 'Noch keine gemeinsamen Erlebnisse – die Avatare beginnen im Living Mode von selbst mit Initiativen.'));
        } else {
          feed.slice(-6).forEach(function (item) {
            var cls = 'living-social-line' + (item.kind === 'shared_activity' ? ' is-activity' : (item.kind === 'return_greeting' ? ' is-greeting' : ''));
            var row = makeEl('div', cls);
            var title = item.kind === 'shared_activity' ? ('Gemeinsam: ' + (item.name || item.activity_id || 'Aktivität'))
              : (item.kind === 'return_greeting' ? 'Begrüßung: ' : ((item.speaker_name || 'Avatar') + ': '));
            row.appendChild(makeEl('strong', null, title));
            row.appendChild(document.createTextNode(String(item.text || (item.events && item.events.length ? item.events.join(', ') : ''))));
            els.livingSocialLog.appendChild(row);
          });
        }
      }
    }
  }
  function localProducerRate(T) {
    var log = T.arrivalLog || [];
    if (log.length < 2) return null;
    var first = log[0], last = log[log.length - 1];
    var span = last.t - first.t;
    if (span < 0.08) return null;
    var audio = 0;
    for (var i = 1; i < log.length; i++) audio += log[i].d;
    // audio produced since the previous sample over the elapsed wall time
    return audio / span;
  }
  function localStartDelay(T) {
    // Wake greeting is a single cached chunk: start immediately (no 1 s dead zone for a follow-up question).
    if (T && T.isWakeGreeting) return 0.10;
    // Complete Piper chunks already cover at least one spoken phrase and arrive as trimmed WAV
    // buffers; start 650 ms after decode/scheduling (cushion for a slow next LLM/TTS chunk on the
    // CPU-bound host) instead of adding a full second before every answer.
    return 0.65;
  }
  function localCushionNeeded(T) {
    if (T.localStreaming === false) return 0.05; // complete sentence chunk: start immediately
    var rate = localProducerRate(T);
    if (rate == null) return PLAY_START_CUSHION_S;
    if (rate >= 1.10) return PLAY_START_CUSHION_S;
    // Slower producer: wait proportionally, capped so responsiveness is not sacrificed indefinitely.
    return Math.max(PLAY_START_CUSHION_S, Math.min(1.8, PLAY_START_CUSHION_S + (1.10 - rate) * 1.25));
  }
  function pumpLocal(T) {
    if (!T || State.turn !== T || !audioCtx) return;
    var ctxNow = audioCtx.currentTime;
    if (!T.localStarted) {
      if (!T.localQueue.length) return;
      // Start slightly delayed with a cushion; short answers still start as soon as everything has arrived.
      var startCushion = localCushionNeeded(T);
      if (T.localQueueDur >= startCushion || localAllReceived(T)) {
        if (T.localHoldTimer) { clearTimeout(T.localHoldTimer); T.localHoldTimer = 0; }
        T.localStarted = true; T.localRebuffer = false;
        // Classic Piper chunks arrive complete: start after a short 150 ms
        // decode/scheduling head start instead of the former 650 ms dead zone.
        // Streaming Qwen parts keep the measured localStartDelay cushion.
        T.localCursor = ctxNow + (T.isWakeGreeting ? 0.10 : (T.localStreaming ? localStartDelay(T) : 0.15));
        T.speechStartedAt = nowMs();
        T.localFadeNext = false;
      } else {
        if (!T.localHoldTimer) {
          T.localHoldTimer = setTimeout(function () {
            T.localHoldTimer = 0;
            if (State.turn !== T || T.localStarted || !T.localQueue.length) return;
            T.localStarted = true; T.localRebuffer = false;
            T.localCursor = audioCtx.currentTime + (T.isWakeGreeting ? 0.10 : (T.localStreaming ? localStartDelay(T) : 0.15));
            pumpLocal(T);
          }, PLAY_HOLD_MAX_MS);
        }
        return;
      }
    }
    if (!T.localQueue.length) return;
    if (!T.localRebuffer && T.localCursor < ctxNow + 0.012) {
      // Playback caught up while waiting for TTS/network: mark an underrun and
      // resume as soon as the next complete audio block is decoded (or after a
      // short streaming cushion).  The old fixed 600 ms hold turned every late
      // sentence into an audible extra pause.
      T.localRebuffer = true; T.localRebufferStart = ctxNow; T.underruns++; T.rebuffers++;
      T.localFadeNext = true;
    }
    if (T.localRebuffer) {
      var waitedMs = (ctxNow - T.localRebufferStart) * 1000;
      var completeBlock = T.localStreaming === false;
      var reCushion = completeBlock ? 0.05 : Math.max(PLAY_REBUFFER_CUSHION_S, localCushionNeeded(T));
      var holdMs = completeBlock ? 60 : Math.max(PLAY_REBUFFER_HOLD_MS, reCushion * 1000);
      if (T.localQueueDur >= reCushion || localAllReceived(T) || waitedMs >= holdMs) {
        T.localRebuffer = false;
        if (T.localRebufferTimer) { clearTimeout(T.localRebufferTimer); T.localRebufferTimer = 0; }
        T.localCursor = ctxNow + (completeBlock ? 0.045 : 0.06);
        T.localFadeNext = true;
      } else {
        if (!T.localRebufferTimer) {
          T.localRebufferTimer = setTimeout(function () {
            T.localRebufferTimer = 0;
            if (State.turn === T) pumpLocal(T);
          }, Math.max(20, holdMs - waitedMs));
        }
        return;
      }
    }
    while (T.localQueue.length && T.localCursor >= ctxNow + 0.012) {
      var item = T.localQueue.shift();
      T.localQueueDur = Math.max(0, T.localQueueDur - item.dur);
      // Rate-aware pacing: when the producer (LLM+TTS) is slightly slower than real-time, spread the small
      // deficit into a short natural break between sentence chunks instead of letting the buffer drain into a
      // sudden multi-second underrun. Only applied when the lookahead buffer is low; fast producers stay gapless.
      if (T.localStreaming === false && T.localChunksScheduled > 0 && !T.localFadeNext) {
        var prodRate = localProducerRate(T);
        // Only smooth tiny fast/slightly-slow jitter while the lookahead buffer is
        // healthy.  A genuinely slow producer must never get extra artificial
        // pauses inserted on top of real late arrivals.
        if (prodRate && prodRate < 0.98 && prodRate > 0.72 && T.localQueueDur >= 0.22 && (T.localCursor - ctxNow) > 0.10) {
          var paceCap = T.localPrevEndedSentence ? 0.035 : 0.02;
          var paceExtra = T.localPrevDur * (1 / Math.max(0.5, prodRate) - 1);
          paceExtra = Math.min(paceCap, Math.max(0, paceExtra));
          if (paceExtra > 0.008) T.localCursor += paceExtra;
        }
      }
      scheduleLocalItem(T, item, T.localCursor);
      T.localCursor += item.dur;
      T.localChunksScheduled++;
      T.localPrevDur = item.dur;
      T.localPrevEndedSentence = /[.!?…]["')\]]*$/.test(String((item.msg && item.msg.text) || '').trim());
    }
    T.lastEnd = T.localCursor;
    updateStageView();
  }

  /* ---- Server-Video-Chunk: sequenziell, Audio ist im MP4 ---- */
  function runVideoJob(T, job) {
    var wait = (T.lastEnd || 0) - audioNow();
    var pre = wait > 0.02 ? ctxDelay(T, wait) : Promise.resolve();
    return pre.then(function () {
      if (State.turn !== T || T.epoch !== job.epoch) return null;
      return playVideoChunk(T, job);
    });
  }

  function playVideoChunk(T, job) {
    return new Promise(function (resolve) {
      var msg = job.chunk;
      var el = els.serverVideo;
      var finished = false, safety = 0, jobId = ++videoJobSeq;
      function cleanup() {
        el.removeEventListener('ended', onEnded);
        el.removeEventListener('error', onError);
        if (safety) { clearTimeout(safety); safety = 0; }
        removeCanceler(T, cancel);
      }
      function finish(cancelled) {
        if (finished) return;
        finished = true;
        cleanup();
        if (T.videoJob && T.videoJob.id === jobId) T.videoJob = null;
        if (!cancelled) {
          try { el.pause(); } catch (e) {}
          try { el.removeAttribute('src'); el.load(); } catch (e) {}
        }
        State.playback.videoPlaying = false;
        State.playback.videoReady = false;
        State.playback.startedAt = 0;
        State.playback.endedAt = nowMs();
        if (State.turn === T) { updateStageView(); updateAll(); }
        resolve();
      }
      function onEnded() { finish(false); }
      function onError() {
        if (finished) return;
        showToast('Die Videowiedergabe ist fehlgeschlagen.');
        finish(false);
      }
      function cancel() { try { el.pause(); } catch (e) {} finish(true); }
      T.videoJob = { id: jobId, cancel: cancel };
      registerCanceler(T, cancel);
      el.addEventListener('ended', onEnded);
      el.addEventListener('error', onError);
      State.playback.videoPlaying = true;
      State.playback.videoReady = false;
      State.playback.startedAt = nowMs();
      setAssistantCaption(msg.text || '');
      try { el.muted = false; el.volume = 1; } catch (e) {}
      try { el.setAttribute('playsinline', ''); el.setAttribute('webkit-playsinline', ''); } catch (e) {}
      el.src = msg.video;
      updateStageView();
      updateAll();
      var onPlayBlocked = function () {
        State.pendingVideoPlay = function () { State.pendingVideoPlay = null; tryPlay(true); };
        showUnlockOverlay('video');
      };
      var tryPlay = function (isRetry) {
        if (finished) return;
        var p = null;
        try { p = el.play(); } catch (e) { p = null; if (!isRetry) onPlayBlocked(); }
        if (p && typeof p.then === 'function') {
          p.then(function () {
            if (finished) return;
            State.playback.videoReady = true;
            updateStageView();
          }, function () {
            if (finished) return;
            if (!isRetry) onPlayBlocked();
            else { showToast('Video konnte nicht gestartet werden.'); finish(false); }
          });
        } else if (!p) {
          State.playback.videoReady = true;
          updateStageView();
        }
      };
      tryPlay(false);
      var limit = Math.max(6, (Number(msg.duration) || 3) + 10);
      safety = setTimeout(function () {
        if (finished) return;
        showToast('Wiedergabe dauert zu lange – es geht weiter.');
        finish(false);
      }, limit * 1000);
    });
  }

  function checkTurnComplete(T) {
    if (!T || State.turn !== T || T.finished) return;
    if (!T.done) {
      // Sicherheitsnetz: turn_done fehlt, Audio ist längst vorbei
      if (T.lastEnd > 0 && !T.videoJob && T.busyChain === 0 && audioCtx && audioCtx.currentTime > T.lastEnd + 15) {
        T.done = true; if (T.expected == null) T.expected = T.received;
      } else { return; }
    }
    if (T.expected != null && T.received < T.expected) return;
    if (T.busyChain > 0 || T.videoJob) return;
    var remaining = (T.lastEnd || 0) - audioNow();
    if (remaining > 0.03) {
      if (T.checkTimer) clearTimeout(T.checkTimer);
      T.checkTimer = setTimeout(function () { T.checkTimer = 0; checkTurnComplete(T); }, Math.min(220, Math.max(40, remaining * 1000)));
      return;
    }
    finishTurn(T);
  }

  function finishTurn(T) {
    if (!T || State.turn !== T || T.finished) return;
    T.finished = true;
    if (T.checkTimer) { clearTimeout(T.checkTimer); T.checkTimer = 0; }
    if (T.watchdog) { clearTimeout(T.watchdog); T.watchdog = 0; }
    resetLocalPlayback(T);
    persistAssistant(T);
    State.turn = null;
    if (rig) { rig.clearTimelines(); }
    if (jannikPortrait) { jannikPortrait.clear(); if (jannikPortrait.clearCompanionSpeech) jannikPortrait.clearCompanionSpeech(); }
    State.playback.videoPlaying = false;
    State.playback.videoReady = false;
    State.playback.startedAt = 0;
    State.playback.endedAt = nowMs();
    clearPreRoll();
    touchVoiceActivity();
    if (!T.synthetic && T.id !== null && T.id !== undefined) sockSend({ type: 'playback_done', turn_id: T.id });
    State.sessionState = 'idle';
    State.voice.lastFinishedTurnId = (T.id !== undefined && T.id !== null) ? T.id : State.voice.lastFinishedTurnId;
    diag('playback_finished', { turn_id: T.id, hadAudio: !!(T.localChunksScheduled || T.texts.length), texts: T.texts.length }, false);
    onTurnFinished('turn_done');
    updateStageView();
  }

  function finishTurnQuick(T) {
    if (!T || State.turn !== T) return;
    T.received = 0;
    T.done = true;
    if (T.expected == null) T.expected = 0;
    if (!T.synthetic) sockSend({ type: 'playback_done', turn_id: T.id });
    State.voice.lastFinishedTurnId = (T.id !== undefined && T.id !== null) ? T.id : State.voice.lastFinishedTurnId;
    State.turn = null;
    if (rig) rig.clearTimelines();
    if (jannikPortrait) { jannikPortrait.clear(); if (jannikPortrait.clearCompanionSpeech) jannikPortrait.clearCompanionSpeech(); }
    clearPreRoll();
    State.sessionState = 'idle';
    onTurnFinished('empty_turn');
    updateStageView();
  }

  function persistAssistant(T) {
    if (!T || T.persisted) return;
    T.persisted = true;
    var text = (T.texts || []).join(' ').replace(/\s+/g, ' ').trim();
    if (!text) return;
    pushMessage('assistant', text, nowSec());
    if (!State.captions.assistant) setAssistantCaption(text);
  }

  /** Stoppt die lokale Wiedergabe sofort (Barge-in, interrupt, Disconnect). Sendet selbst kein interrupt. */
  function stopPlaybackLocal() {
    var T = State.turn;
    if (T) {
      T.epoch++;
      T.finished = true;
      if (T.checkTimer) { clearTimeout(T.checkTimer); T.checkTimer = 0; }
      if (T.watchdog) { clearTimeout(T.watchdog); T.watchdog = 0; }
      resetLocalPlayback(T);
      var sources = T.sources.slice();
      T.sources = [];
      for (var i = 0; i < sources.length; i++) {
        try { sources[i].onended = null; sources[i].stop(0); } catch (e) {}
        try { sources[i].disconnect(); } catch (e) {}
      }
      var cancelers = T.cancelers.slice();
      T.cancelers = [];
      for (var j = 0; j < cancelers.length; j++) { try { cancelers[j](); } catch (e) {} }
      if (T.videoJob) { var vj = T.videoJob; T.videoJob = null; try { vj.cancel(); } catch (e) {} }
      persistAssistant(T);
      State.turn = null;
    }
    State.pendingVideoPlay = null;
    var el = els.serverVideo;
    State.playback.videoPlaying = false;
    State.playback.videoReady = false;
    State.playback.startedAt = 0;
    State.playback.endedAt = nowMs();
    if (el) { try { el.pause(); } catch (e) {} try { el.removeAttribute('src'); el.load(); } catch (e) {} }
    if (rig) rig.clearTimelines();
    if (jannikPortrait) { jannikPortrait.clear(); if (jannikPortrait.clearCompanionSpeech) jannikPortrait.clearCompanionSpeech(); }
    clearPreRoll();
    updateStageView();
  }

  function onInterrupted() {
    State.voice.pendingWakeCommand = null;
    stopPlaybackLocal();
    stopDuoAudio('interrupt');
    State.sessionState = 'idle';
    afterInterruptSettled();
    updateAll();
  }

  function afterInterruptSettled() {
    if (State.voice.mode === 'active' && !State.rec && !State.transcribing) {
      if (continuousListening()) resetTurnDeadline();
    } else if (State.voice.mode === 'passive') {
      State.wakeCooldownUntil = nowMs() + 1200;
      setTimeout(function () { syncCaptureMode(); updateAll(); }, 1260);
    }
    State.sessionState = 'idle';
    syncVoiceRuntime();
    updateAll();
  }

  function onTurnDone(msg) {
    var T = State.turn;
    if (!T || T.id !== msg.turn_id) {
      if (T && T.active) {
        // turn_done für einen alten/fremden Turn: quittieren, aktuellen Turn nicht anfassen
        if (!T.synthetic && msg.turn_id !== null && msg.turn_id !== undefined && T.id !== msg.turn_id) {
          sockSend({ type: 'playback_done', turn_id: msg.turn_id });
        }
        return;
      }
      if (msg.turn_id !== null && msg.turn_id !== undefined) sockSend({ type: 'playback_done', turn_id: msg.turn_id });
      State.sessionState = 'idle';
      onTurnFinished('turn_done_empty');
      return;
    }
    T.done = true;
    T.expected = (typeof msg.chunks === 'number') ? msg.chunks : T.received;
    if (typeof msg.latency_ms === 'number') State.latencyMs = msg.latency_ms;
    persistAssistant(T);
    pumpLocal(T);
    checkTurnComplete(T);
    updateAll();
  }

  /* Wird aufgerufen, wenn ein Turn vollständig abgespielt/beendet ist (oder Server idle meldet). */
  function onTurnFinished(reason) {
    State.sessionState = 'idle';
    clearPreRoll();
    touchVoiceActivity();
    if (State.voice.wakeGreetingTimer) { clearTimeout(State.voice.wakeGreetingTimer); State.voice.wakeGreetingTimer = 0; }
    State.voice.wakeGreetingAt = 0;
    setRigActivity(State.voice.mode === 'active' ? 'listening' : 'idle');
    if (State.voice.mode === 'active') {
      if (continuousListening()) {
        State.voice.activeDeadline = nowMs() + activeWindowMs();
      } else {
        State.voice.mode = 'off';
        State.voice.activeDeadline = 0;
        sendWakeState('idle_' + (reason || ''));
      }
    } else if (State.voice.mode === 'passive') {
      State.wakeCooldownUntil = nowMs() + 1200;   // 1,2 s Cooldown vor erneutem Passiv-Wake-Streaming
      setTimeout(function () { syncCaptureMode(); updateAll(); }, 1260);
    }
    // Mikrofon nach jeder Antwort aktiv sicherstellen (nicht nur Modus setzen): iOS kann Track/Context verlieren.
    syncVoiceRuntime();
    diag('turn_finished', { reason: reason || '', mode: State.voice.mode, snapshot: diagSnapshot() }, false);
    deliverPendingWakeCommand();
    updateStageView();
    if (typeof resumeLivingAfterTurn === 'function') resumeLivingAfterTurn();
    updateAll();
  }

  /* =====================================================================
   * 7. Rig, Bühne, Perspektiven, Szenen
   * ===================================================================== */
  var rig = null;
  var rigReady = false;
  var jannikPortrait = null;
  var jannikKind = '';
  var jannikVisible = false;
  var virtualCylinderOn = false, cylinderH = 2.3, cylinderD = 1.24, cylinderLight = 1;
  function applyCylinder() {
    if (!jannikPortrait || !jannikPortrait.setVirtualCylinder) return;
    jannikPortrait.setCylinder(cylinderH, cylinderD);
    jannikPortrait.setLighting(cylinderLight);
    jannikPortrait.setVirtualCylinder(virtualCylinderOn);
  }

  function galleryOptions(key) {
    var options = State.gallery && State.gallery[key];
    return Array.isArray(options) ? options : [];
  }

  function activityOptions() {
    var list = galleryOptions('movements').slice();
    if (State.isPrivate) {
      galleryOptions('private_movements').forEach(function (m) {
        if (m && m.id) list.push(Object.assign({ private: true }, m));
      });
    }
    return list;
  }
  function movementOptions() { return activityOptions(); }

  function activityCategories() {
    var cats = galleryOptions('activity_categories');
    if (!cats.length) {
      cats = [{ id: 'grundhaltungen', name: 'Grundhaltungen' }, { id: 'gesten', name: 'Gesten & Ausdruck' },
        { id: 'sitzen', name: 'Sitzen & Ruhe' }, { id: 'gespraech', name: 'Gespräch & Kommunikation' },
        { id: 'beziehung', name: 'Beziehung & Nähe' }, { id: 'telefon', name: 'Telefon & Handy' },
        { id: 'emotionen', name: 'Emotionen & Reaktionen' }, { id: 'unterwegs', name: 'Gehen & Bewegung' },
        { id: 'alltag', name: 'Alltag & Aufwachen' }, { id: 'fitness', name: 'Fitness & Yoga' },
        { id: 'tanz', name: 'Tanz' }, { id: 'ballett', name: 'Ballett' },
        { id: 'bad', name: 'Bad & Pflege' }, { id: 'fantasie', name: 'Fantasie & Mystik' },
        { id: 'nude', name: 'NUDE · nur Privatmodus', private: true }];
    }
    return cats.filter(function (c) { return c && c.id && !(c.private && !State.isPrivate); });
  }

  function galleryActiveAvatar() {
    return galleryOptions('avatars').find(function (entry) { return entry.id === settings.visualAvatar; });
  }

  function outfitLabelFor(avatarId, outfitId) {
    var opts = outfitOptionsForAvatar(avatarId);
    var found = opts.find(function (o) { return o.id === outfitId; });
    return found ? found.name : (outfitId === 'sport' ? 'Sport' : (outfitId === 'nude' ? 'Nude' : (outfitId === 'basis' ? 'Original' : 'Alltag')));
  }

  function outfitOptionsForAvatar(avatarId) {
    var aptBath = false;
    if (settings && settings.apartmentWorld && State && State.world && State.world.actors) {
      var _k = (companionAvatar && companionAvatar() && avatarId === companionAvatar()) ? 'companion' : 'primary';
      aptBath = ((State.world.actors[_k] || {}).room === 'bathroom');
    }
    if (isBathroomBaseOnly() && !(settings && settings.apartmentWorld && State.world && State.world.enabled) || aptBath) return [{ id: 'basis', name: 'Original (Basis)', private_only: false, bathroom_only: true }];
    var map = State.gallery && State.gallery.outfits_by_avatar;
    var list = map && Array.isArray(map[avatarId]) ? map[avatarId].slice() : null;
    if (!list || !list.length) {
      list = galleryOptions('outfits').slice();
      if (!list.length) list = [{ id: 'alltag', name: 'Alltag' }, { id: 'sport', name: 'Sport' }];
      if (!list.some(function (o) { return normalizeOutfitId(o.id) === 'nude'; })) {
        list.push({ id: 'nude', name: 'Nude', private_only: true });
      }
    }
    var seen = {};
    return list.map(function (o) {
      var id = normalizeOutfitId(o.id);
      return { id: id, name: o.name || (id === 'nude' ? 'Nude' : (id === 'basis' ? 'Original' : (id === 'sport' ? 'Sport' : 'Alltag'))),
        private_only: id === 'nude' || id === 'basis' || !!o.private_only };
    }).filter(function (o) {
      if (seen[o.id]) return false;
      seen[o.id] = true;
      return true;
    });
  }

  function outfitForAvatar(avatarId) {
    if (settings && settings.apartmentWorld && State.world && State.world.enabled) {
      if (isApartmentActorBaseOnly(avatarId)) return 'basis';
    } else if (isBaseModelOnlyArea()) return 'basis';
    var map = settings.outfitsByAvatar || {};
    // Runtime precedence: explicit NUDE-requirement lock > manual choice for
    // this avatar > explicit Living outfit choice > automatic Living outfit >
    // legacy fallback. The fallback never leaks the primary outfit onto the
    // second avatar. Private looks are gated by State.isPrivate at read time.
    var req = State.requiredOutfits && State.requiredOutfits[avatarId];
    var liveChoice = settings.livingOutfits && settings.livingOutfits[avatarId];
    var auto = State.autoOutfits && State.autoOutfits[avatarId];
    var val;
    if (req && req.outfit) val = normalizeOutfitId(req.outfit);
    else if (map[avatarId]) val = normalizeOutfitId(map[avatarId]);
    else if (liveChoice) val = normalizeOutfitId(liveChoice);
    else if (auto) val = normalizeOutfitId(auto);
    else val = normalizeOutfitId((avatarId === settings.visualAvatar) ? (settings.avatarOutfit || 'alltag') : 'alltag');
    if ((val === 'nude' || val === 'basis') && !State.isPrivate) val = 'alltag';
    var available = outfitOptionsForAvatar(avatarId);
    if (available.length && !available.some(function (o) { return o.id === val; })) {
      val = available.some(function (o) { return o.id === 'alltag'; }) ? 'alltag' : available[0].id;
      if ((val === 'nude' || val === 'basis') && !State.isPrivate) val = available.some(function (o) { return o.id === 'sport'; }) ? 'sport' : 'alltag';
    }
    return val;
  }
  function setAvatarOutfit(avatarId, value) {
    if (isBathroomBaseOnly()) return;
    value = normalizeOutfitId(value);
    if ((value === 'nude' || value === 'basis') && !State.isPrivate) return;
    if (!avatarId) return;
    if (avatarId === settings.visualAvatar) settings.avatarOutfit = value;
    if (!settings.outfitsByAvatar || typeof settings.outfitsByAvatar !== 'object') settings.outfitsByAvatar = {};
    settings.outfitsByAvatar[avatarId] = value;
    // A conscious per-avatar choice supersedes the Living override select;
    // keep both stores in sync so the UI shows the actual binding value.
    if (settings.livingOutfits && settings.livingOutfits[avatarId] && settings.livingOutfits[avatarId] !== value) delete settings.livingOutfits[avatarId];
    saveSettings();
  }
  function requiredOutfitForActivity(entry) {
    if (!entry) return '';
    var req = entry.required_outfit || (entry.nude_required || entry.category === 'nude' ? 'nude' : '');
    req = normalizeOutfitId(req);
    if (req !== 'nude' && req !== 'basis') return '';
    if (entry.category === 'nude' || entry.nude_required) return 'nude';
    return req;
  }
  function activityById(id) {
    if (!id) return null;
    var list = activityOptions();
    for (var i = 0; i < list.length; i++) if (list[i].id === id) return list[i];
    return null;
  }
  function requiredOutfitAllowed(avatarId, req, allowBase) {
    if (!req) return true;
    if (!avatarId) return false;
    if (req === 'nude' && !State.isPrivate) return false;
    if (req === 'basis' && !State.isPrivate && !allowBase && !isBaseModelOnlyArea()) return false;
    return outfitOptionsForAvatar(avatarId).some(function (o) { return o.id === req; });
  }
  function clearRequiredOutfits(avatarIds) {
    var ids = avatarIds || Object.keys(State.requiredOutfits || {});
    var changed = false;
    ids.forEach(function (aid) {
      var cur = State.requiredOutfits && State.requiredOutfits[aid];
      if (cur && cur.timer) { clearTimeout(cur.timer); cur.timer = 0; }
      if (cur) { delete State.requiredOutfits[aid]; changed = true; }
    });
    if (changed) { updateStageView(); if (State.ui.controlOpen) renderControl(); renderLivingUI(); }
    return changed;
  }
  function beginRequiredOutfits(map, ms, meta) {
    if (!map) return true;
    var ids = Object.keys(map);
    for (var i = 0; i < ids.length; i++) {
      var aid = ids[i], spec = map[aid];
      if (!spec || !spec.outfit) continue;
      var reqOutfit = normalizeOutfitId(spec.outfit);
      var allowBase = !!(meta && (meta.area === 'sauna' || meta.allowBase));
      if (!requiredOutfitAllowed(aid, reqOutfit, allowBase)) return false;
    }
    clearRequiredOutfits(ids);
    var token = Date.now() + ':' + Math.random();
    ids.forEach(function (aid) {
      var spec = map[aid], reqOutfit = normalizeOutfitId(spec.outfit);
      if (!reqOutfit) return;
      var entry = { outfit: reqOutfit, activityId: spec.activityId || '', pairId: spec.pairId || '',
        area: (meta && meta.area) || spec.area || '', token: token, until: Date.now() + Math.max(500, ms || 8000) };
      entry.timer = setTimeout(function () {
        var cur = State.requiredOutfits && State.requiredOutfits[aid];
        if (!cur || cur.token !== token) return;
        delete State.requiredOutfits[aid];
        updateStageView();
        if (State.ui.controlOpen) renderControl();
        renderLivingUI();
        if (isBaseModelOnlyArea()) showToast('Aktivität beendet – das Basismodell bleibt in der Sauna aktiv.', { kind: 'ok', ms: 2400 });
        else showToast('Modellvoraussetzung beendet – vorheriger Look wiederhergestellt.', { kind: 'ok', ms: 2200 });
      }, Math.max(500, ms || 8000));
      State.requiredOutfits[aid] = entry;
    });
    updateStageView();
    if (State.ui.controlOpen) renderControl();
    renderLivingUI();
    return true;
  }
  function clearSaunaOutfitLocks() {
    var ids = Object.keys(State.requiredOutfits || {}).filter(function (aid) {
      var cur = State.requiredOutfits[aid];
      return cur && (cur.outfit === 'basis' || cur.area === 'sauna');
    });
    if (ids.length) clearRequiredOutfits(ids);
  }
  function requiredOutfitsForRoles(primaryId, companionId, primaryActivity, companionActivity) {
    var out = {};
    var ra = requiredOutfitForActivity(primaryActivity);
    if (ra && primaryId) out[primaryId] = { outfit: ra, activityId: primaryActivity.id || '' };
    var rb = requiredOutfitForActivity(companionActivity);
    if (rb && companionId) out[companionId] = { outfit: rb, activityId: companionActivity.id || '' };
    return out;
  }

  function visualAvatarOptions() {
    var avatars = galleryOptions('avatars');
    return avatars.concat([{ id: 'mateo', name: 'Mateo · 2D' }], State.jannikAvailable ?
      [{ id: 'jannik', name: 'Jannik · Porträt' }] : []);
  }

  function on3DVisible() {
    setAttr(els.stage, 'data-avatar-error', '');
    on3DLoading(false);
    if (jannikVisible) return;
    jannikVisible = true;
    updateStageView();
  }
  var loadingOverlayTimer = 0;
  function on3DLoading(loading, avatarId) {
    var el = document.getElementById('avatarLoading');
    var txt = document.getElementById('avatarLoadingText');
    if (!el) return;
    if (loading) {
      if (loadingOverlayTimer) return;
      loadingOverlayTimer = setTimeout(function () {
        loadingOverlayTimer = 0;
        var entry = visualAvatarOptions().find(function (a) { return a.id === (avatarId || settings.visualAvatar); });
        setText(txt, (entry ? entry.name : 'Avatar') + ' wird geladen …');
        show(el, true);
        setAttr(els.stage, 'data-avatar-loading', '1');
      }, 280);
    } else {
      if (loadingOverlayTimer) { clearTimeout(loadingOverlayTimer); loadingOverlayTimer = 0; }
      show(el, false);
      setAttr(els.stage, 'data-avatar-loading', '0');
    }
  }
  function on3DError(err) {
    // Never rewrite the selected avatar (the old fallback to 2D Mateo lost
    // the user's choice on every transient network/model error). The client
    // keeps its last good frame or retries the selected model automatically.
    setAttr(els.stage, 'data-avatar-error', '1');
    var now = Date.now();
    if (now - (State.ui.last3DErrorToast || 0) < 8000) return;
    State.ui.last3DErrorToast = now;
    showToast('3D-Ansicht wird erneut geladen – dein Avatar bleibt gewählt.', { ms: 3200 });
  }
  function portraitState() {
    var recording = !!State.rec || State.transcribing;
    var phase = State.sessionState;
    if (phase === 'idle' && (recording || State.voice.mode === 'active')) phase = 'listening';
    return { phase: phase, recording: recording };
  }
  function syncJannik() {
    var avatar = visualAvatarOptions().find(function (entry) { return entry.id === settings.visualAvatar; });
    var want = !!avatar && avatar.id !== 'mateo' && State.ready &&
      State.unlocked && !document.hidden && effectiveMode() !== 'server' &&
      !State.playback.videoPlaying && (window.JannikPortrait || window.Avatar3DClient);
    var kind = !avatar ? '' : (avatar.id === 'jannik' ? 'legacy' : (window.Avatar3DClient && window.THREE ? 'webgl' : 'legacy'));
    if (kind !== jannikKind) {
      if (jannikPortrait) { try { jannikPortrait.setActive(false); } catch (e) {} }
      jannikPortrait = null; jannikKind = '';
      on3DLoading(false);
    }
    if (want && kind && !jannikPortrait) {
      if (kind === 'webgl') {
        jannikPortrait = new window.Avatar3DClient(document.getElementById('jannikPortrait'), {
          clock: rigVisualNow,
          state: portraitState,
          authHeaders: authHeaders,
          getPose: function () {
            var aptMode = !!(settings.apartmentWorld && State.world && State.world.enabled);
            var bathOnly = aptMode ? isApartmentActorBaseOnly(settings.visualAvatar) : isBaseModelOnlyArea();
            var outfit = bathOnly ? 'basis' : outfitForAvatar(settings.visualAvatar);
            var pRoom = apartmentActorRoom(settings.visualAvatar);
            return { avatar: settings.visualAvatar, outfit: outfit, view: settings.avatarView, private: !!State.isPrivate, bathroom: bathOnly, room: pRoom, context: apartmentActorContext(settings.visualAvatar, pRoom) };
          },
          getCompanion: function () {
            if (!companionActive()) return null;
            var cid = State.living.companion;
            var aptMode = !!(settings.apartmentWorld && State.world && State.world.enabled);
            var bathOnly = aptMode ? isApartmentActorBaseOnly(cid) : isBaseModelOnlyArea();
            var cout = bathOnly ? 'basis' : outfitForAvatar(cid);
            var cRoom = apartmentActorRoom(cid);
            return { avatar: cid, outfit: cout, private: !!State.isPrivate, active: true, bathroom: bathOnly, room: cRoom, context: apartmentActorContext(cid, cRoom), fallbackOutfit: 'alltag' };
          },
          getResidentActors: residentActorList,
          visible: on3DVisible,
          loading: on3DLoading,
          error: on3DError
        });
      } else if (window.JannikPortrait) {
        jannikPortrait = new window.JannikPortrait(document.getElementById('jannikPortrait'), {
          clock: rigVisualNow,
          state: portraitState,
          request: function (pose) {
            var legacy = settings.visualAvatar === 'jannik';
            if (!legacy) {
              pose.avatar = settings.visualAvatar;
              var legOutfit = outfitForAvatar(settings.visualAvatar);
              pose.outfit = (legOutfit === 'nude' || legOutfit === 'privat' || legOutfit === 'basis') ? 'sport' : legOutfit;
              pose.view = settings.avatarView;
            }
            return fetch(legacy ? '/api/avatar/jannik/frame' : '/api/avatar/3d/frame', {
              method: 'POST', credentials: 'same-origin', cache: 'no-store',
              headers: authHeaders({ 'Content-Type': 'application/json' }), body: JSON.stringify(pose)
            });
          },
          visible: on3DVisible,
          error: on3DError
        });
      }
      if (jannikPortrait) { jannikKind = kind; if (kind === 'webgl') { applyCylinder(); apply3DSceneAndShower(); } }
    }
    if (!want) { jannikVisible = false; on3DLoading(false); }
    if (jannikPortrait) jannikPortrait.setActive(!!want);
    if (want && jannikPortrait && jannikPortrait.root) jannikVisible = true;
    if (jannikPortrait && jannikPortrait.setView && kind === 'webgl') {
      jannikPortrait.setView(settings.avatarView);
      var apRef = State.avatarPersonas && State.avatarPersonas[settings.visualAvatar];
      if (apRef && apRef.favorite_activity && jannikPortrait.setPreferredActivity) jannikPortrait.setPreferredActivity(apRef.favorite_activity);
    }
    setAttr(els.stage, 'data-jannik', jannikVisible ? '1' : '0');
    setAttr(els.stage, 'data-avatar-view', jannikVisible ? (settings.visualAvatar === 'jannik' ? 'portrait' : settings.avatarView) : '');
    setAttr(document.getElementById('jannikPortrait'), 'aria-label', avatar ? avatar.name + ' · 3D' : '3D-Avatar');
    if (jannikVisible && rig) rig.setActive(false);
    if (jannikVisible && kind === 'webgl') { try { maybeResumeStoredApartmentActivities(); } catch (e) {} }
  }

  function endActivityForRequiredOutfit(avatarId, newValue) {
    var req = State.requiredOutfits && State.requiredOutfits[avatarId];
    if (!req) return false;
    var val = normalizeOutfitId(newValue);
    if (val === req.outfit) {
      showToast('NUDE-Vorgabe aktiv – das Modell bleibt bis zum Ende der Animation festgelegt.', { ms: 2800 });
      return true;
    }
    // Manual incompatible choice: end the running activity cleanly first, then
    // release all binding outfit locks; the new outfit becomes active.
    stopDuoAudio('outfit_requirement');
    clearRequiredOutfits(Object.keys(State.requiredOutfits || {}));
    stopCurrentActivity();
    if (jannikPortrait && jannikPortrait.setCompanionAction) jannikPortrait.setCompanionAction(null);
    if (jannikPortrait && jannikPortrait.director && typeof jannikPortrait.director.stop === 'function') jannikPortrait.director.stop();
    State.living.current = null; State.living.pair = ''; State.living.companionCurrent = null;
    State.living.activeAction = null; State.ui.lastActivityId = '';
    renderLivingUI();
    if (State.ui.controlOpen) renderControl();
    showToast('Animation beendet: Sie erfordert das NUDE-Modell. Dein gewählter Look wird jetzt aktiv.', { kind: 'ok', ms: 3600 });
    return false;
  }
  function clearRequiredOnActivityEndFor(avatarIds) {
    var ids = avatarIds || Object.keys(State.requiredOutfits || {});
    if (ids.length) clearRequiredOutfits(ids);
  }
  function endSaunaStayForOutfit(nextOutfit) {
    if (!isSaunaArea()) return false;
    stopDuoAudio('outfit_requirement');
    clearSaunaOutfitLocks();
    stopCurrentActivity();
    if (jannikPortrait && jannikPortrait.setCompanionAction) jannikPortrait.setCompanionAction(null);
    if (jannikPortrait && jannikPortrait.director && typeof jannikPortrait.director.stop === 'function') jannikPortrait.director.stop();
    State.living.current = null; State.living.pair = ''; State.living.companionCurrent = null;
    State.living.activeAction = null; State.ui.lastActivityId = '';
    var back = (saunaReturnScene && saunaReturnScene !== 'sauna' && knownSceneIds().indexOf(saunaReturnScene) >= 0) ? saunaReturnScene : 'living';
    set3DScene(back, false, { silent: true, fromSaunaOutfit: true });
    clearRequiredOutfits(Object.keys(State.requiredOutfits || {}));
    return back;
  }
  function applyLivingOutfitChoice(avatarId, value) {
    if (!avatarId) return false;
    var val = value ? normalizeOutfitId(value) : '';
    var saunaActor = isApartmentActorSauna(avatarId);
    if (saunaActor && val === 'basis') {
      showToast('Sauna-Basismodell ist für den gesamten Sauna- und Wellnessbereich aktiv.', { kind: 'ok', ms: 2200 });
      renderLivingUI(); if (State.ui.controlOpen) renderControl();
      return true;
    }
    var leftSauna = false;
    if (saunaActor && val !== 'basis') {
      if (val && !outfitOptionsForAvatar(avatarId).some(function (o) { return o.id === val; })) {
        showToast('Dieser Look ist für diesen Avatar nicht verfügbar.'); renderLivingUI(); return false;
      }
      if (val === 'nude' && !State.isPrivate) {
        showToast('Nude ist nur im ausdrücklich aktivierten Privatmodus verfügbar.', { ms: 3600 });
        renderLivingUI(); return false;
      }
      endSaunaStayForOutfit(val);
      leftSauna = true;
    }
    if (!val) {
      if (settings.livingOutfits) delete settings.livingOutfits[avatarId];
      if (settings.outfitsByAvatar) delete settings.outfitsByAvatar[avatarId];
      if (State.autoOutfits) delete State.autoOutfits[avatarId];
      if (avatarId === settings.visualAvatar) settings.avatarOutfit = 'alltag';
      saveSettings();
      updateStageView();
      renderLivingUI();
      if (State.ui.controlOpen) renderControl();
      showToast('Outfit · ' + avatarDisplayName(avatarId) + ': Auto (Tagesplan)', { kind: 'ok', ms: 1600 });
      return true;
    }
    if (!outfitOptionsForAvatar(avatarId).some(function (o) { return o.id === val; })) {
      showToast('Dieser Look ist für diesen Avatar nicht verfügbar.'); renderLivingUI(); return false;
    }
    if ((val === 'nude' || val === 'basis') && !State.isPrivate && !(val === 'basis' && isBaseModelOnlyArea())) {
      showToast((val === 'basis' ? 'Das Basismodell' : 'Nude') + ' ist nur im ausdrücklich aktivierten Privatmodus verfügbar.', { ms: 3600 });
      renderLivingUI(); return false;
    }
    if (isBathroomBaseOnly() && val !== 'basis') {
      showToast('Im Badezimmer und unter der Dusche ist nur das Basismodell (Basis) verfügbar.', { ms: 3600 });
      renderLivingUI(); return false;
    }
    if (State.requiredOutfits && State.requiredOutfits[avatarId]) {
      if (endActivityForRequiredOutfit(avatarId, val)) { renderLivingUI(); return false; }
    }
    if (!settings.livingOutfits || typeof settings.livingOutfits !== 'object') settings.livingOutfits = {};
    settings.livingOutfits[avatarId] = val;
    setAvatarOutfit(avatarId, val);
    saveSettings();
    updateStageView();
    renderLivingUI();
    if (State.ui.controlOpen) renderControl();
    showToast((leftSauna ? 'Sauna verlassen · ' : 'Outfit · ') + avatarDisplayName(avatarId) + ': ' + outfitLabelFor(avatarId, val), { kind: 'ok', ms: leftSauna ? 2600 : 1600 });
    return true;
  }
  function selectVisualAvatar(id) {
    if (id !== 'mateo') {
      if (!visualAvatarOptions().some(function (a) { return a.id === id; })) {
        showToast('Dieser Avatar ist nicht verfügbar.'); return;
      }
      if (effectiveMode() === 'server') { showToast('Für 3D bitte Auto oder Lokal als Wiedergabe wählen.'); return; }
    }
    if (id === settings.visualAvatar) return;
    if (Object.keys(State.requiredOutfits || {}).length) {
      clearRequiredOutfits(Object.keys(State.requiredOutfits));
      stopCurrentActivity();
      State.living.current = null; State.living.pair = ''; State.living.companionCurrent = null;
      State.living.activeAction = null; State.ui.lastActivityId = '';
      if (jannikPortrait && jannikPortrait.setCompanionAction) jannikPortrait.setCompanionAction(null);
      showToast('NUDE-Animation beendet – Avatar gewechselt.', { kind: 'ok', ms: 2400 });
    }
    settings.visualAvatar = id;
    if (State.living.companion === id) {
      State.living.companion = '';
      State.living.pair = '';
      State.living.companionCurrent = null;
      if (jannikPortrait && jannikPortrait.setCompanionAction) jannikPortrait.setCompanionAction(null);
      livingSend({ companion: '', avatar: id });
    }
    if (id !== 'mateo' && id !== 'jannik') {
      settings.avatarOutfit = outfitForAvatar(id);
      if (jannikPortrait && jannikPortrait.loadedAvatar === id) {
        // Already cached; the outfit/avatar still syncs on the next frame.
        on3DLoading(false);
      } else {
        on3DLoading(true, id);
      }
    } else {
      on3DLoading(false);
    }
    saveSettings();
    if (hasAuth()) {
      fetch('/api/client/persona/activate', { method: 'POST', headers: authHeaders({ 'Content-Type': 'application/json' }), credentials: 'same-origin', body: JSON.stringify({ avatar: id }) })
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (d) {
          if (!d) return;
          State.activeServerAvatar = d.active_avatar || id;
          if (d.persona) {
            State.persona = d.persona;
            if (!State.avatarPersonas) State.avatarPersonas = {};
            State.avatarPersonas[d.avatar || id] = d.persona;
            renderPersona(d.persona, d.avatar || id);
            if (d.persona.name) setPersonalityName(d.persona.name);
            if (d.persona.greeting) { State.personality.greeting = d.persona.greeting; if (!State.messages.length) { setAssistantCaption(d.persona.greeting); renderCaptions(); } }
          }
          if (Array.isArray(d.wake_words) && d.wake_words.length) { State.wake.words = d.wake_words; renderWakeWords(); renderSettingsStatus(); }
          if (Array.isArray(d.recent)) { State.messages = []; loadHistory(d.recent); renderChat(true); }
          if (State.living.mode === 'living') State.living.manualHoldUntil = Date.now() + livingResumeMs();
          syncClientContext();
          refreshLivingState();
        })
        .catch(function () {});
    }
    updateStageView();
    renderSettings();
    renderLivingUI();
  }

  function galleryAction(key, value) {
    if (key === 'avatar') { selectVisualAvatar(value); return true; }
    if (key === 'private') { setPrivate(value); return true; }
    if (!galleryActiveAvatar()) { showToast('Wähle zuerst einen 3D-Avatar.'); return false; }
    if (key === 'movement') {
      var move = activityOptions().find(function (m) { return m.id === value; });
      if (!move || (move.private && !State.isPrivate)) {
        showToast('Diese Bewegung ist gerade nicht verfügbar.'); return false;
      }
      if (move.incompatible) {
        showToast('Nicht ausführbar: ' + (move.incompatible_reason || 'Clip technisch inkompatibel'), { ms: 3600 }); return false;
      }
      return startGalleryActivity(move, { source: 'manual', toast: true });
    }
    if (key === 'outfit') {
      var outVal = normalizeOutfitId(value);
      var bathOnly = (settings && settings.apartmentWorld && State.world && State.world.enabled) ? ((State.world.actors.primary || {}).room === 'bathroom') : isBathroomBaseOnly();
      var saunaArea = (settings && settings.apartmentWorld && State.world && State.world.enabled) ? ((State.world.actors.primary || {}).room === 'sauna') : isSaunaArea();
      if (saunaArea && outVal === 'basis') {
        showToast('Sauna-Basismodell ist für den gesamten Sauna- und Wellnessbereich aktiv.', { kind: 'ok', ms: 2000 });
        renderControl();
        return true;
      }
      if (bathOnly && outVal !== 'basis') {
        showToast('Im Badezimmer und unter der Dusche ist nur das Basismodell (Basis) verfügbar.', { ms: 3600 });
        return false;
      }
      if ((outVal === 'nude' || outVal === 'basis') && !State.isPrivate && !(outVal === 'basis' && (bathOnly || saunaArea))) {
        showToast((outVal === 'basis' ? 'Das ursprüngliche Basismodell' : 'Nude') + ' ist nur im ausdrücklich aktivierten Privatmodus verfügbar.', { ms: 3600 });
        return false;
      }
      var avId = settings.visualAvatar;
      if (!outfitOptionsForAvatar(avId).some(function (o) { return o.id === outVal; })) {
        showToast('Dieser Look ist für diesen Avatar nicht verfügbar.'); return false;
      }
      var leftSaunaVoice = false;
      if (saunaArea && outVal !== 'basis') { endSaunaStayForOutfit(outVal); leftSaunaVoice = true; }
      if (State.requiredOutfits && State.requiredOutfits[avId]) {
        if (endActivityForRequiredOutfit(avId, outVal)) { renderControl(); return false; }
      }
      if (outfitForAvatar(avId) === outVal && jannikVisible && !leftSaunaVoice) {
        showToast('Outfit: ' + outfitLabelFor(avId, outVal) + ' ist bereits aktiv.', { kind: 'ok', ms: 1500 });
        renderControl();
        return true;
      }
      setAvatarOutfit(avId, outVal);
      livingNoteManual('');
      showToast((leftSaunaVoice ? 'Sauna verlassen · Outfit: ' : 'Outfit: ') + outfitLabelFor(avId, outVal), { kind: 'ok', ms: leftSaunaVoice ? 2400 : 1600 });
    } else if (key === 'view' && (value === 'full' || value === 'portrait')) {
      settings.avatarView = value;
    } else if (key !== 'outfit') {
      return false;
    }
    saveSettings();
    updateStageView();
    renderSettings();
    return true;
  }

  function setRigActivity(a) { if (rig && rig.setActivity) { try { rig.setActivity(a); } catch (e) {} } }

  function atlasUrlFor(p) {
    return (p === 'face') ? '/static/rig/atlas.json' : ('/static/rig/' + p + '/atlas.json');
  }

  function buildRig() {
    if (!window.AvatarRig || !els.rig) return;
    rig = new window.AvatarRig(els.rig, { lowPower: LOW_POWER });
    rig.setEmotion(DEFAULT_MOTION);
    rig.setDetail(1);
    rig.load('/static/rig/atlas.json').then(function (info) {
      rigReady = true;
      if (info && info.baseUrl) State.assets.rigBase = info.baseUrl;
      if (!State.probeDone || !State.assets.posterSet) {
        State.assets.poster = State.assets.posterSet ? State.assets.poster : State.assets.rigBase;
      }
      // Falls beim Start bereits eine Szenen-Perspektive aktiv ist, deren Vollbild-Atlas laden.
      var curPersp = State.persp.current;
      if (curPersp && curPersp !== 'face') rig.setPerspective(curPersp, atlasUrlFor(curPersp));
      // Weitere Perspektiven/Atlanten werden erst nach der ersten Verbindung gedrosselt im Hintergrund
      // geladen und lokal gecacht (scheduleAssetPrefetch) – der Erststart bleibt dadurch schlank.
      applyPoster();
      applyScene();
      updateStageView();
      updateAll();
    }, function (err) {
      logErr('rig load', err);
      rigReady = false;
      rig.failed = true;
      State.assets.posterSet = true;
      applyPoster();
      updateStageView();
    });
    if (els.serverVideo) {
      on(els.serverVideo, 'playing', function () {
        State.playback.videoReady = true; updateStageView();
      });
    }
  }

  function probeImage(url) {
    return new Promise(function (resolve) {
      var img = new Image();
      img.onload = function () { resolve(true); };
      img.onerror = function () { resolve(false); };
      img.src = url;
    });
  }

  /** Avatar-/Szenen-URLs aus ready.avatar bzw. client/config übernehmen (falls der Server sie ändert). */
  function applyAvatarConfig(av) {
    if (!av || typeof av !== 'object') return;
    var autoScenes = av.auto_scene_views === true;
    var autoChanged = State.autoSceneViews !== autoScenes;
    State.autoSceneViews = autoScenes;
    var urls = {
      mateo: av.poster || av.face || '/static/avatar/mateo.jpg',
      seated: av.seated || '/static/avatar/mateo-seated.jpg',
      standing: av.standing || '/static/avatar/mateo-standing.jpg',
      upper: av.upper || '/static/avatar/mateo-upper.jpg',
      leaning: av.leaning || '/static/avatar/mateo-leaning.jpg',
      side: av.side || '/static/avatar/mateo-side.jpg',
      shirtless: av.shirtless || '/static/avatar/mateo-shirtless.jpg',
      relaxed: av.relaxed || '/static/avatar/mateo-relaxed.jpg',
      boxers: av.boxers || '/static/avatar/mateo-boxers.jpg',
      swim: av.swim || '/static/avatar/mateo-swim.jpg',
      sleep: av.sleep || '/static/avatar/mateo-sleep.jpg',
      artistic: av.artistic || '/static/avatar/mateo-artistic.jpg'
    };
    var cur = State.assetUrls;
    if (cur.mateo === urls.mateo && cur.seated === urls.seated && cur.standing === urls.standing && cur.upper === urls.upper && cur.leaning === urls.leaning && cur.side === urls.side && cur.shirtless === urls.shirtless && cur.relaxed === urls.relaxed && cur.boxers === urls.boxers && cur.swim === urls.swim && cur.sleep === urls.sleep && cur.artistic === urls.artistic) {
      if (autoChanged) applyDisplaySettings(false);
      return;
    }
    State.assetUrls = urls;
    State.probeGen = (State.probeGen || 0) + 1;
    State.probing = null;
    probeAssets();
  }

  function probeAssets() {
    // Configured URLs are authoritative. The previous implementation downloaded all 12 base images (~4 MB) on
    // every cold start just to probe availability, delaying connection on mobile/Tailscale links. Assets are now
    // loaded on demand via the versioned client atlas (cache-first through the service worker); if an atlas really
    // fails, applyPerspective reports it visibly and does not silently stick on the face view.
    var urls = State.assetUrls;
    State.probeGen = (State.probeGen || 0) + 1;
    State.probing = null;
    State.probeDone = true;
    var map = ['seated','standing','upper','leaning','side','shirtless','boxers','swim','sleep','artistic','relaxed'];
    for (var i = 0; i < map.length; i++) State.assets[map[i]] = urls[map[i]];
    State.assets.poster = urls.mateo || State.assets.poster || State.assets.rigBase;
    State.assets.posterSet = true;
    applyPoster();
    applyDisplaySettings(false);
    updateStageView();
    renderSettings();
    return Promise.resolve(true);
  }

  function applyPoster() {
    if (!els.posterImg) return;
    var url = State.assets.poster || State.assets.rigBase;
    if (els.posterImg.getAttribute('src') !== url) els.posterImg.setAttribute('src', url);
  }

  function setAmbient(url) {
    if (State.lastAmbient === url) return;
    State.lastAmbient = url;
    if (els.stageAmbient) els.stageAmbient.style.backgroundImage = url ? 'url("' + url + '")' : 'none';
  }

  function isScenePersp(p) { return ALL_PERSPECTIVES.indexOf(p) >= 0; }
  function sceneAvailable(p) { return isScenePersp(p) ? !!State.assets[p] : false; }
  function sceneModeNow() { var p = State.persp.current; return isScenePersp(p) && sceneAvailable(p); }
  function rigHasTimelines() { return !!(rig && rig.hasTimelines()); }

  function effectiveMode() {
    var m = State.server.mode;
    if (m === 'client' || m === 'server') return m;
    var pref = State.server.modePref || settings.outputMode;
    if (pref === 'client' || pref === 'server') return pref;
    return 'client';
  }

  function updateStageView() {
    if (!els.stage) return;
    syncJannik();
    var vid = State.playback.videoPlaying;
    var sceneOn = sceneModeNow();
    // Kein separates Sprechfenster/PiP mehr: Die gewählte Hauptansicht selbst spricht, hört zu und bewegt sich.
    var heroKind;
    if (vid) heroKind = 'video';
    else if (rigReady) heroKind = 'rig';
    else if (sceneOn || effectiveMode() === 'server') heroKind = 'poster';
    else heroKind = 'rig';
    var st = els.stage;
    setAttr(st, 'data-view', heroKind);
    setAttr(st, 'data-hero', 'shown');
    setAttr(st, 'data-pip', '0');
    toggleClass(st, 'video-ready', vid && State.playback.videoReady);
    toggleClass(st, 'rig-pending', !rigReady);

    var amb;
    if (rig && rigReady) amb = rig.baseUrl;
    else if (sceneOn) amb = State.assets[State.persp.current];
    else amb = State.assets.poster || State.assets.rigBase;
    if (!amb) amb = State.assets.poster;
    setAmbient(jannikVisible ? '' : amb);

    if (rig) {
      rig.setClock(audioCtx ? rigVisualNow : null);
      if (rigReady) {
        var persp = State.persp.current || 'face';
        rig.setDetail(persp === 'face' ? 1 : (LOW_POWER ? 0.72 : 0.9));
      }
      var wantLoop = rigReady && State.unlocked && !document.hidden && heroKind === 'rig' && !jannikVisible;
      rig.setPaused(!!document.hidden);
      rig.setActive(wantLoop);
    }
  }

  function applyScene() {
    var scene = SCENES.indexOf(settings.scene) >= 0 ? settings.scene : 'living';
    var pref = MOODS.indexOf(settings.timeMood) >= 0 ? settings.timeMood : 'auto';
    var hour = new Date().getHours();
    var mood = (pref === 'auto') ? ((hour >= 7 && hour < 19) ? 'day' : 'evening') : pref;
    State.display.scene = scene;
    State.display.timeMood = pref;
    State.display.outfit = settings.outfit || '';
    var st = els.stage;
    if (!st) return;
    for (var i = 0; i < SCENES.length; i++) removeClass(st, 'scene-' + SCENES[i]);
    addClass(st, 'scene-' + scene);
    setAttr(st, 'data-scene', scene);
    setAttr(st, 'data-mood', mood);
    setAttr(st, 'data-mood-pref', pref);
    setAttr(st, 'data-outfit', State.display.outfit || '');
    var sceneNames = { living: 'Wohnzimmer', sofa: 'Sofa-Ecke', balcony: 'Balkon', kitchen: 'Küche' };
    var moodNames = { day: 'Tag', evening: 'Abend' };
    setText(els.sceneLabel, sceneNames[scene] + (pref === 'auto' ? ' (' + moodNames[mood] + ')' : ''));
    setText(els.moodLabel, pref === 'auto' ? 'Automatisch' : moodNames[pref]);
  }

  function applyPerspective(p) {
    var resolved = p;
    if (isScenePersp(p) && !sceneAvailable(p)) resolved = 'face';
    // 3D avatars use their own full-frame stage/camera (view setting); a 2D photo
    // perspective must never shrink or shift the WebGL stage.
    if (galleryActiveAvatar() && isScenePersp(resolved)) resolved = 'face';
    if (['face'].concat(ALL_PERSPECTIVES).indexOf(resolved) < 0) resolved = 'face';
    var prev = State.persp.current;
    State.persp.current = resolved;
    setAttr(els.stage, 'data-persp', resolved);
    var isScene = isScenePersp(resolved) && sceneAvailable(resolved);
    toggleClass(els.stage, 'has-scene', isScene);
    if (isScene) {
      var url = State.assets[resolved];
      if (els.sceneImg && els.sceneImg.getAttribute('src') !== url) els.sceneImg.setAttribute('src', url);
    }
    // Poster der Perspektive (Fallback während des Atlas-Ladens)
    if (els.posterImg) {
      var purl = (isScene ? State.assets[resolved] : null) || State.assets.poster || State.assets.rigBase;
      if (purl && els.posterImg.getAttribute('src') !== purl) els.posterImg.setAttribute('src', purl);
    }
    // Die Hauptansicht wechselt direkt in das Vollbild-Atlas dieser Perspektive (kein PiP).
    // Fehlt der Atlas (z. B. veralteter Cache/Offline), nicht still auf dem alten Gesichtsbild stehen bleiben,
    // sondern sichtbar melden; ein erneuter Wechsel versucht den Laden erneut (Fehler werden nicht gecacht).
    if (rig && rigReady) {
      var rigSwap = rig.setPerspective(resolved, atlasUrlFor(resolved));
      if (rigSwap && typeof rigSwap.then === 'function') {
        rigSwap.then(function (state) {
          if (state === null && resolved !== 'face' && State.persp.current === resolved) {
            showToast('Die Darstellung „' + perspLabel(resolved) + '“ konnte nicht geladen werden. Bitte Verbindung prüfen und erneut wählen.', { ms: 4200 });
          }
        }, function () {});
      }
    }
    if (wsOpen() && State.ready) sockSend({ type: 'view', persp: resolved });
    // Sanfte Perspektivwechsel im Auto-Modus nicht bei jeder Kleinigkeit neu starten
    var heroVis = els.hero ? els.hero.offsetWidth > 0 : true;
    if (heroVis && prev !== resolved) {
      // kurzer, dezenter Perspektiv-Blend (CSS-Animation auf der Bühne)
      removeClass(els.stage, 'persp-swap');
      void els.stage.offsetWidth;
      addClass(els.stage, 'persp-swap');
    }
    updateStageView();
    renderSettings();
  }

  function stopPerspTimer() {
    if (State.persp.timer) { clearTimeout(State.persp.timer); State.persp.timer = 0; }
  }
  function scheduleNextPersp() {
    stopPerspTimer();
    State.persp.timer = setTimeout(perspTick, Math.round(rand(25000, 45000)));
  }
  function perspTick() {
    State.persp.timer = 0;
    if (settings.displayMode !== 'auto' || !settings.autoPerspective || State.autoSceneViews !== true) return;
    if (galleryActiveAvatar()) { scheduleNextPersp(); return; }
    if (document.hidden) { scheduleNextPersp(); return; }
    var busy = !!State.rec || State.transcribing || State.sessionState !== 'idle' || isTurnActive() || State.playback.videoPlaying;
    if (busy) { State.persp.timer = setTimeout(perspTick, 9000); return; }
    var cur = State.persp.current;
    var weighted = ['face', 'face'];
    SCENE_PERSPECTIVES.forEach(function (pp) { if (sceneAvailable(pp)) weighted.push(pp); });
    var options = weighted.filter(function (p) { return p !== cur; });
    if (!options.length) { scheduleNextPersp(); return; }
    var next = options[Math.floor(Math.random() * options.length)];
    applyPerspective(next);
    scheduleNextPersp();
  }

  function applyDisplaySettings(announce) {
    stopPerspTimer();
    var mode = settings.displayMode;
    if (mode === 'auto' && settings.autoPerspective && State.autoSceneViews === true) {
      var cur = State.persp.current;
      if (!(cur === 'face' || sceneAvailable(cur))) cur = 'face';
      applyPerspective(cur);
      scheduleNextPersp();
    } else {
      applyPerspective(mode === 'auto' ? 'face' : mode);
    }
    if (announce === true) updateAll();
  }

  /* =====================================================================
   * 8. Spracheingabe: geteilter Mikrofon-Stream (Wake + VAD + Aufnahme)
   * ===================================================================== */
  function micErrorInfo(err) {
    var name = (err && err.name) ? String(err.name) : '';
    var msg = (err && err.message) ? String(err.message) : '';
    if (!IS_SECURE) return { blocked: true, text: 'Mikrofon benötigt eine sichere Verbindung (HTTPS). Bitte öffne Mateo über HTTPS.' };
    if (name === 'NotAllowedError' || name === 'PermissionDeniedError' || name === 'SecurityError' || /denied|permission/i.test(msg)) {
      return { blocked: true, text: 'Mikrofonzugriff wurde abgelehnt. Du kannst ihn in den Browser-Einstellungen (Safari: „Website-Einstellungen“) erlauben.' };
    }
    if (name === 'NotFoundError' || name === 'DevicesNotFoundError') return { blocked: false, text: 'Kein Mikrofon gefunden. Bitte prüfe, ob ein Mikrofon angeschlossen ist.' };
    if (name === 'NotReadableError' || name === 'TrackStartError') return { blocked: false, text: 'Das Mikrofon wird gerade von einer anderen App verwendet.' };
    if (name === 'OverconstrainedError' || name === 'ConstraintNotSatisfiedError') return { blocked: false, text: 'Das Mikrofon unterstützt die benötigten Einstellungen nicht.' };
    if (name === 'TimeoutError') return { blocked: false, text: 'Das Mikrofon hat nicht rechtzeitig geantwortet. Bitte tippe erneut auf das Mikrofon.' };
    if (name === 'unsupported' || msg === 'unsupported') return { blocked: false, text: 'Dieser Browser unterstützt keine Mikrofonaufnahme.' };
    return { blocked: false, text: 'Das Mikrofon konnte nicht gestartet werden. Bitte versuche es erneut.' };
  }

  function cameraErrorInfo(err) {
    var name = (err && err.name) ? String(err.name) : '';
    if (!IS_SECURE) return 'Die Kamera benötigt eine sichere Verbindung (HTTPS).';
    if (name === 'NotAllowedError' || name === 'PermissionDeniedError' || name === 'SecurityError') return 'Kamerazugriff wurde abgelehnt. Du kannst ihn in den Browser-Einstellungen erlauben.';
    if (name === 'NotFoundError' || name === 'DevicesNotFoundError') return 'Keine Kamera gefunden.';
    if (name === 'NotReadableError' || name === 'TrackStartError') return 'Die Kamera wird gerade von einer anderen App verwendet.';
    return 'Die Kamera konnte nicht gestartet werden.';
  }

  function getMicStream() {
    return new Promise(function (resolve, reject) {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        var legacy = navigator.getUserMedia || navigator.webkitGetUserMedia || navigator.mozGetUserMedia;
        if (!legacy) { var e = new Error('unsupported'); e.name = 'unsupported'; reject(e); return; }
        try { legacy.call(navigator, { audio: true, video: false }, resolve, reject); } catch (err) { reject(err); }
        return;
      }
      var constraints = {
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 },
        video: false
      };
      navigator.mediaDevices.getUserMedia(constraints).then(resolve, function (err) {
        // Manche Geräte lehnen einzelne Constraints ab → schlichter erneut versuchen
        if (err && (err.name === 'OverconstrainedError' || err.name === 'TypeError' || err.name === 'ConstraintNotSatisfiedError')) {
          navigator.mediaDevices.getUserMedia({ audio: true, video: false }).then(resolve, reject);
        } else reject(err);
      });
    });
  }

  function shouldHoldMic() {
    if (State.rec) return true;
    if (State.mic.persist) return true;
    if (State.voice.mode !== 'passive' && State.voice.mode !== 'active') return false;
    if (!settings.micEnabled || settings.workMode) return false;
    return true;
  }

  function micTrackStates() {
    var m = State.mic;
    try {
      return m.stream && m.stream.getAudioTracks ? m.stream.getAudioTracks().map(function (t) {
        return { readyState: t.readyState, enabled: t.enabled, muted: !!t.muted, label: String(t.label || '').slice(0, 40) };
      }) : [];
    } catch (e) { return []; }
  }

  function attachCapture(stream) {
    var m = State.mic;
    var ctx = ensureAudioContext();
    if (!ctx) return false;
    try {
      var source = ctx.createMediaStreamSource(stream);
      var proc = ctx.createScriptProcessor ? ctx.createScriptProcessor(4096, 1, 1) : ctx.createJavaScriptNode(4096, 1, 1);
      var analyser = ctx.createAnalyser();
      analyser.fftSize = 1024;
      analyser.smoothingTimeConstant = 0.25;
      var sink = ctx.createGain();
      sink.gain.value = 0;
      source.connect(proc);
      proc.connect(sink);
      // Analyser muss (über den 0-dB-Sink) am Ausgang hängen: iOS/Safari liefert sonst keine Zeitbereichsdaten,
      // obwohl das Mikrofon läuft – die VAD-Schleife blieb dann dauerhaft stumm.
      source.connect(analyser);
      analyser.connect(sink);
      sink.connect(ctx.destination);
      proc.onaudioprocess = onAudioProcess;
      try {
        var tracks = stream.getAudioTracks ? stream.getAudioTracks() : [];
        for (var ti = 0; ti < tracks.length; ti++) {
          tracks[ti].onended = function () {
            if (State.mic.stream !== stream) return;
            diag('mic_track_ended', { tracks: micTrackStates(), mode: State.voice.mode }, true);
            releaseCapture();
            if (voiceWantsCapture()) setTimeout(function () { if (voiceWantsCapture()) syncVoiceRuntime(true); }, 300);
          };
          tracks[ti].onmute = function () {
            if (State.mic.stream !== stream) return;
            State.mic.mutedSince = nowMs();
            diagThrottled('mic_track_muted', { tracks: micTrackStates(), mode: State.voice.mode }, 1500, true);
          };
          tracks[ti].onunmute = function () {
            if (State.mic.stream !== stream) return;
            State.mic.mutedSince = 0;
            diag('mic_track_unmuted', { tracks: micTrackStates(), mode: State.voice.mode }, false);
          };
        }
      } catch (e) {}
      m.stream = stream; m.source = source; m.processor = proc; m.analyser = analyser; m.sink = sink;
      m.analyserBuf = new Uint8Array(analyser.fftSize);
      m.captureMode = 'idle';
      m.level = 0; m.smoothLevel = 0; m.procRms = 0; m.procAt = 0; m.procCount = 0; m.stallSince = 0; m.mutedSince = 0; m.attachedAt = nowMs();
      startVadPolling();
      return true;
    } catch (e) {
      logErr('attach capture', e);
      diag('capture_attach_error', { error: String(e && e.message || e) }, true);
      return false;
    }
  }

  function releaseCapture() {
    var m = State.mic;
    var oldStream = m.stream;
    m.stream = null; // mark intentional release first so track.onended does not schedule recovery
    m.acquiring = null;
    m.acquireGen = (m.acquireGen || 0) + 1;
    stopVadPolling();
    if (State.rec) { State.rec = null; }
    if (m.processor) { try { m.processor.onaudioprocess = null; } catch (e) {} try { m.processor.disconnect(); } catch (e) {} }
    if (m.source) { try { m.source.disconnect(); } catch (e) {} }
    if (m.analyser) { try { m.analyser.disconnect(); } catch (e) {} }
    if (m.sink) { try { m.sink.disconnect(); } catch (e) {} }
    if (oldStream) { try { oldStream.getTracks().forEach(function (t) { try { t.onended = null; t.onmute = null; t.onunmute = null; t.stop(); } catch (e) {} }); } catch (e) {} }
    m.source = null; m.processor = null; m.analyser = null; m.sink = null; m.analyserBuf = null;
    m.captureMode = 'idle'; m.level = 0; m.smoothLevel = 0;
    m.procRms = 0; m.procAt = 0; m.procCount = 0; m.stallSince = 0; m.mutedSince = 0; m.attachedAt = 0;
    m.pre = []; m.preSamples = 0;
    State.vad.speechSince = 0; State.vad.silenceSince = 0; State.vad.bargeSince = 0; State.vad.hist = [];
    updateAll();
  }

  function voiceWantsCapture() { return shouldHoldMic(); }

  function recoverCapture(reason) {
    var m = State.mic;
    if (!State.unlocked || document.hidden || settings.workMode || !settings.micEnabled) return;
    if (!shouldHoldMic()) return;
    if (m.acquiring) return;
    if (State.rec) return;   // laufende Aufnahme nicht still verwerfen
    var now = nowMs();
    if (now - (m.lastRecoverAt || 0) < 3500) return;
    m.lastRecoverAt = now;
    diag('capture_recover', { reason: reason, snapshot: diagSnapshot() }, true);
    if (audioCtx && audioCtx.state !== 'running') ensureAudioRunning();
    releaseCapture();
    setTimeout(function () {
      if (shouldHoldMic() && !document.hidden && State.unlocked) requestCapture();
    }, 180);
  }

  function requestCapture(force) {
    var m = State.mic;
    // Hands-free off: getUserMedia is allowed only for an explicit manual PTT/dictation (persist=true).
    if (!settings.handsFree && !State.mic.persist) return Promise.resolve(false);
    if (m.stream && m.processor) return Promise.resolve(true);
    if (m.acquiring) return m.acquiring;
    if (!force && m.nextRetryAt && nowMs() < m.nextRetryAt) return Promise.resolve(false);
    if (!audioCtx) return Promise.resolve(false);
    if (!IS_SECURE) { onCaptureFailed({ name: 'SecurityError', message: 'insecure' }); return Promise.resolve(false); }
    configureAudioSession();
    var myGen = m.acquireGen = (m.acquireGen || 0) + 1;
    var p = new Promise(function (resolve) {
      var settled = false;
      var timer = setTimeout(function () {
        if (settled) return;
        settled = true;
        if (m.acquireGen === myGen) {
          m.acquiring = null;
          diag('capture_acquire_timeout', { snapshot: diagSnapshot() }, true);
          onCaptureFailed({ name: 'TimeoutError', message: 'getUserMedia timeout' });
        }
        resolve(false);
      }, 8000);
      getMicStream().then(function (stream) {
        clearTimeout(timer);
        if (settled || m.acquireGen !== myGen) {
          settled = true;
          try { stream.getTracks().forEach(function (t) { t.stop(); }); } catch (e) {}
          resolve(false);
          return;
        }
        settled = true; m.acquiring = null;
        if (!voiceWantsCapture()) {
          try { stream.getTracks().forEach(function (t) { t.stop(); }); } catch (e) {}
          resolve(false); return;
        }
        var ok = attachCapture(stream);
        if (!ok) { try { stream.getTracks().forEach(function (t) { t.stop(); }); } catch (e) {} onCaptureFailed(null); resolve(false); return; }
        m.granted = true; m.blocked = false; m.error = null; m.failCount = 0; m.nextRetryAt = 0;
        diag('capture_attached', { tracks: micTrackStates(), ctx: audioCtx ? audioCtx.state : 'none', mode: State.voice.mode }, false);
        syncVoiceRuntime();
        sendWakeState('mic_ready');
        updateAll();
        resolve(true);
      }, function (err) {
        clearTimeout(timer);
        if (settled) return;
        settled = true;
        if (m.acquireGen !== myGen) { resolve(false); return; }
        m.acquiring = null;
        diag('capture_acquire_failed', { error: String(err && err.name || err), message: String(err && err.message || '').slice(0, 120) }, true);
        onCaptureFailed(err);
        resolve(false);
      });
    });
    m.acquiring = p;
    return p;
  }

  function onCaptureFailed(err) {
    var info = micErrorInfo(err);
    var m = State.mic;
    m.failCount = Math.min(8, (m.failCount || 0) + 1);
    m.nextRetryAt = nowMs() + Math.min(30000, 1500 * Math.pow(2, m.failCount - 1));
    m.error = info.text;
    if (info.blocked) {
      m.blocked = true;
      m.persist = false;
      if (State.rec) State.rec = null;
      if (State.voice.mode !== 'work') { State.voice.mode = 'off'; State.voice.activeDeadline = 0; sendWakeState('mic_blocked'); }
      if (settings.micEnabled) { settings.micEnabled = false; saveSettings(); }
      syncCaptureMode();
    } else if (State.rec) {
      State.rec = null;
    }
    showToast(info.text, { ms: 5200 });
    updateAll();
  }

  function syncVoiceRuntime(forceCapture) {
    syncCaptureMode();
    if (!State.unlocked || document.hidden) return;
    if (shouldHoldMic()) {
      if (audioCtx && audioCtx.state !== 'running') {
        ensureAudioRunning();
        diagThrottled('audio_ctx_resume_attempt', { state: audioCtx.state, mode: State.voice.mode }, 2500, false);
      }
      if ((!State.mic.stream || !State.mic.processor) && !State.mic.acquiring && audioCtx) {
        if (forceCapture) { State.mic.lastRecoverAt = 0; State.mic.nextRetryAt = 0; }
        if (nowMs() >= (State.mic.nextRetryAt || 0)) requestCapture();
      }
    } else if (State.mic.stream) {
      releaseCapture();
    }
  }

  function syncCaptureMode() {
    var m = State.mic;
    if (!m.processor) { m.captureMode = 'idle'; return; }
    if (State.rec) m.captureMode = 'record';
    else if (State.voice.mode === 'passive') m.captureMode = 'wake';
    else m.captureMode = 'idle';
  }

  /* ---- geteilter onaudioprocess: Wake-Streaming ODER Aufnahme ---- */
  function onAudioProcess(ev) {
    var m = State.mic;
    var input = ev && ev.inputBuffer ? ev.inputBuffer.getChannelData(0) : null;
    if (!input || !input.length) return;
    var now = nowMs();
    var sum = 0, cnt = 0;
    for (var ri = 0; ri < input.length; ri += 8) { sum += input[ri] * input[ri]; cnt++; }
    var rms = Math.sqrt(sum / Math.max(1, cnt));
    m.procRms = rms;
    m.procAt = now;
    m.procCount = (m.procCount || 0) + 1;
    m.stallSince = 0;
    if (m.captureMode === 'wake' || m.captureMode === 'record') m.level = m.level * 0.55 + rms * 0.45;
    var mode = m.captureMode;
    // Rolling ~0.9 s pre-roll ONLY while truly idle and listening, so VAD-triggered recordings include
    // the word onset without ever prepending Mateo's own TTS echo to a follow-up question.
    if (!State.rec && State.voice.mode === 'active' && State.sessionState === 'idle' && !isTurnActive() && !assistantAudible() && !State.transcribing && !(State.playback.endedAt && (now - State.playback.endedAt) < 170)) {
      var pre = m.pre || (m.pre = []);
      pre.push(new Float32Array(input));
      m.preSamples = (m.preSamples || 0) + input.length;
      var maxPre = Math.round((audioCtx ? audioCtx.sampleRate : 48000) * 0.9);
      while (pre.length > 1 && m.preSamples - pre[0].length >= maxPre) { m.preSamples -= pre.shift().length; }
    }
    if (mode === 'wake') {
      if (!canSendWake()) return;
      var pcm = downsampleToInt16(input, audioCtx.sampleRate);
      if (!pcm.length) return;
      var b64 = int16ToBase64(pcm);
      if (!sockSend({ type: 'wake_audio', pcm: b64 })) return;
      updateVoiceMeter();
    } else if (mode === 'record') {
      var rec = State.rec;
      if (!rec) return;
      rec.chunks.push(new Float32Array(input));
      rec.samples += input.length;
    }
  }

  /* ---- Base64 / Downsampling / WAV ---- */
  function downsampleToInt16(input, inRate) {
    var ratio = inRate / 16000;
    var outLen = Math.floor(input.length / ratio);
    if (outLen <= 0) outLen = 1;
    var out = new Int16Array(outLen);
    for (var i = 0; i < outLen; i++) {
      var a = Math.floor(i * ratio);
      var b = Math.min(input.length, Math.floor((i + 1) * ratio));
      if (b <= a) b = a + 1;
      var sum = 0;
      for (var j = a; j < b; j++) sum += input[j];
      var s = clamp(sum / (b - a), -1, 1);
      out[i] = s < 0 ? Math.round(s * 32768) : Math.round(s * 32767);
    }
    return out;
  }

  function int16ToBase64(int16) {
    var bytes = new Uint8Array(int16.buffer, int16.byteOffset, int16.byteLength);
    var chunks = [];
    var step = 0x6000;
    for (var i = 0; i < bytes.length; i += step) {
      chunks.push(String.fromCharCode.apply(null, bytes.subarray(i, Math.min(bytes.length, i + step))));
    }
    return btoa(chunks.join(''));
  }

  function buildWavFromRecord(chunks, inRate) {
    var total = 0, i;
    for (i = 0; i < chunks.length; i++) total += chunks[i].length;
    var all = new Float32Array(total), off = 0;
    for (i = 0; i < chunks.length; i++) { all.set(chunks[i], off); off += chunks[i].length; }
    // Downsample auf 16 kHz (Box-Filter über alle Samples)
    var ratio = inRate / 16000;
    var outLen = Math.floor(total / ratio);
    if (outLen < 1) outLen = 1;
    var pcm = new Int16Array(outLen);
    for (i = 0; i < outLen; i++) {
      var a = Math.floor(i * ratio);
      var b = Math.min(total, Math.floor((i + 1) * ratio));
      if (b <= a) b = a + 1;
      var sum = 0;
      for (var j = a; j < b; j++) sum += all[j];
      var s = clamp(sum / (b - a), -1, 1);
      pcm[i] = s < 0 ? Math.round(s * 32768) : Math.round(s * 32767);
    }
    var dataBytes = pcm.length * 2;
    var ab = new ArrayBuffer(44 + dataBytes);
    var dv = new DataView(ab);
    function wr(off, str) { for (var n = 0; n < str.length; n++) dv.setUint8(off + n, str.charCodeAt(n)); }
    wr(0, 'RIFF'); dv.setUint32(4, 36 + dataBytes, true); wr(8, 'WAVE'); wr(12, 'fmt ');
    dv.setUint32(16, 16, true); dv.setUint16(20, 1, true); dv.setUint16(22, 1, true);
    dv.setUint32(24, 16000, true); dv.setUint32(28, 32000, true); dv.setUint16(32, 2, true); dv.setUint16(34, 16, true);
    wr(36, 'data'); dv.setUint32(40, dataBytes, true);
    var view = new Int16Array(ab, 44, pcm.length);
    view.set(pcm);
    return new Blob([ab], { type: 'audio/wav' });
  }

  /* ---- Aufnahme (PTT / VAD / Barge-in) ---- */
  function startRecording(kind, via) {
    if (State.rec || State.transcribing) return false;
    var m = State.mic;
    if (!m.processor || !audioCtx) {
      diagThrottled('rec_start_failed', { kind: kind, via: via, snapshot: diagSnapshot() }, 1500, true);
      if (shouldHoldMic() && !document.hidden) syncVoiceRuntime(true);
      return false;
    }
    ensureAudioRunning();
    if (audioCtx.state !== 'running') { diagThrottled('rec_start_ctx', { state: audioCtx.state, kind: kind }, 1500, true); }
    var preChunks = [];
    var preSamples = 0;
    if (kind === 'auto' && m.pre && m.pre.length) {
      preChunks = m.pre.slice();
      preSamples = m.preSamples || 0;
    }
    m.pre = []; m.preSamples = 0;
    State.vad.peakRms = 0;
    State.rec = { kind: kind || 'ptt', via: via || 'button', startedAt: nowMs(), chunks: preChunks, samples: preSamples, sampleRate: audioCtx.sampleRate || 48000 };
    State.vad.speechSince = 0; State.vad.silenceSince = 0; State.vad.bargeSince = 0;
    diag('rec_start', { kind: State.rec.kind, via: State.rec.via, preMs: Math.round(preSamples / (State.rec.sampleRate || 48000) * 1000), ctx: audioCtx.state, rms: Math.round((State.vad.lastProcRms || 0) * 10000) / 10000, analyserRms: Math.round((State.vad.lastAnalyserRms || 0) * 10000) / 10000, noiseFloor: Math.round(State.vad.noiseFloor * 10000) / 10000, threshold: Math.round(vadThreshold() * 10000) / 10000 }, false);
    resetTurnDeadline();
    touchVoiceActivity();
    syncCaptureMode();
    updateStatusPill(); updateMicUI(); renderSettingsStatus(); updateStageMeter();
    return true;
  }

  function stopRecording(send) {
    var rec = State.rec;
    if (!rec) return;
    State.rec = null;
    var durMs = nowMs() - rec.startedAt;
    var minMs = (rec.kind === 'auto' || rec.kind === 'barge') ? 150 : 250;
    var tooShort = durMs < minMs || rec.samples < Math.floor((rec.sampleRate || 48000) * (minMs / 1000));
    var chunks = rec.chunks;
    var rate = rec.sampleRate || 48000;
    diag('rec_stop', { kind: rec.kind, via: rec.via, durationMs: Math.round(durMs), samples: rec.samples, send: !!send, tooShort: tooShort }, false);
    syncCaptureMode();
    resetTurnDeadline();
    if (!send || tooShort) {
      if (send && tooShort) {
        if (rec.kind === 'auto' || rec.kind === 'barge') transientStatus('Das war zu kurz – bitte sprich etwas länger.', 1800, true);
        else if (durMs < 250) showToast('Zu kurz – bitte sprich etwas länger.');
      }
      afterRecordingEnded();
      updateAll();
      return;
    }
    var blob = null;
    try { blob = buildWavFromRecord(chunks, rate); } catch (e) { logErr('wav', e); diag('wav_build_error', { error: String(e) }, true); }
    afterRecordingEnded();
    if (blob) sendUtterance(blob);
    else updateAll();
  }

  function afterRecordingEnded() {
    State.mic.persist = false;
    State.vad.speechSince = 0; State.vad.silenceSince = 0; State.vad.bargeSince = 0;
    if (!settings.handsFree && State.voice.mode !== 'work') {
      State.voice.mode = 'off'; State.voice.activeDeadline = 0;
      sendWakeState('ptt_done');
    }
    syncVoiceRuntime();
    resetTurnDeadline();
    updateAll();
  }

  function asrLanguageHint() {
    // Fast fixed-language ASR saves ~2.4 s per turn vs Whisper auto-detection on the Celeron host.
    // Default German; Spanish practice, Spanish lessons and the Spanish wake word switch to Spanish.
    if (State.asrLangUntil && nowMs() < State.asrLangUntil && State.asrLang) return State.asrLang;
    if (State.lesson && State.lesson.item) return 'es';
    return 'de';
  }

  function sendUtterance(blob) {
    if (!hasAuth()) return;
    if (!wsOpen() || !State.ready) {
      State.transcribing = false;
      diag('asr_skipped_offline', { ws: State.ws, ready: State.ready }, true);
      showToast('Keine Verbindung zu Mateo – bitte warte einen Moment.');
      return;
    }
    State.transcribing = true;
    touchVoiceActivity();
    updateAll();
    var fd = new FormData();
    fd.append('audio', blob, 'audio.wav');
    var asrHint = asrLanguageHint();
    fd.append('language', asrHint);
    var tReq = nowMs();
    diag('asr_start', { bytes: blob.size || 0, language: asrHint, rec: State.rec ? State.rec.kind : null }, false);
    var ac = (typeof AbortController !== 'undefined') ? new AbortController() : null;
    var abortTimer = ac ? setTimeout(function () { try { ac.abort(); } catch (e) {} }, 25000) : 0;
    fetch('/api/transcribe', { method: 'POST', headers: authHeaders(), body: fd, signal: ac ? ac.signal : undefined, credentials: 'same-origin' })
      .then(function (res) {
        if (res.status === 401 || res.status === 403) { handleAuthFailure('Deine Sitzung ist abgelaufen. Bitte koppel das Gerät erneut.'); return null; }
        if (!res.ok) {
          var err = new Error('http ' + res.status);
          err.httpStatus = res.status;
          throw err;
        }
        return res.json();
      })
      .then(function (data) {
        if (!data) return;
        var text = String(data.text || '').trim();
        if (!text) {
          diag('asr_empty', { ms: Math.round(nowMs() - tReq), language: asrHint }, true);
          transientStatus('Ich habe dich nicht verstanden – bitte noch einmal.', 2400, true);
          return;
        }
        diag('asr_ok', { ms: Math.round(nowMs() - tReq), language: data.language || asrHint, detected: data.detected_language || '', chars: text.length }, true);
        sendUserText(text, 'voice');
      })
      .catch(function (err) {
        logErr('transcribe', err);
        var aborted = err && (err.name === 'AbortError' || /abort/i.test(String(err)));
        diag('transcribe_error', { error: String(err && err.name || err), message: String(err && err.message || '').slice(0, 120), aborted: !!aborted, ms: Math.round(nowMs() - tReq), http: err && err.httpStatus || 0 }, true);
        showToast(aborted ? 'Spracheingabe hat zu lange gedauert – bitte versuche es noch einmal.' : 'Sprache konnte nicht übertragen werden. Bitte versuche es noch einmal.', { ms: 4200 });
        resetTurnDeadline();
      })
      .then(function () {
        if (abortTimer) { clearTimeout(abortTimer); abortTimer = 0; }
        State.transcribing = false;
        State.voice.lastActivityAt = nowMs();
        if (State.sessionState === 'idle') resetTurnDeadline();
        if (State.voice.mode === 'active' || State.voice.mode === 'passive') syncVoiceRuntime();
        updateAll();
      });
  }

  /* ---- VAD (AnalyserNode) ---- */
  function startVadPolling() {
    stopVadPolling();
    State.vad.timer = setInterval(vadTick, 50);
  }
  function stopVadPolling() { if (State.vad.timer) { clearInterval(State.vad.timer); State.vad.timer = 0; } }

  function readAnalyserRms() {
    var m = State.mic;
    if (!m.analyser || !m.analyserBuf) return 0;
    try { m.analyser.getByteTimeDomainData(m.analyserBuf); } catch (e) { return 0; }
    var buf = m.analyserBuf, sum = 0, n = buf.length;
    for (var i = 0; i < n; i++) { var v = (buf[i] - 128) / 128; sum += v * v; }
    return Math.sqrt(sum / n);
  }

  function vadThreshold() { return clamp(Math.max(0.010, State.vad.noiseFloor * 2.0 + 0.0025), 0.010, 0.062); }

  function adaptNoiseFloor(rms) {
    if (!isFinite(rms) || rms < 0) return;
    var h = State.vad.hist || (State.vad.hist = []);
    h.push(rms);
    if (h.length > 80) h.shift();
    if (h.length < 20) return;   // ~1 s Ambient-Sampling, dann 25%-Perzentil statt Mitziehen bei Sprache
    var sorted = h.slice().sort(function (a, b) { return a - b; });
    var floor = sorted[Math.floor(sorted.length * 0.25)];
    State.vad.noiseFloor = clamp(Math.min(floor, 0.030), 0.002, 0.030);
  }

  function currentInputRms(now) {
    var m = State.mic;
    var pr = (m.procAt && (now - m.procAt) < 450) ? (m.procRms || 0) : 0;
    var ar = 0;
    try { ar = readAnalyserRms(); } catch (e) { ar = 0; }
    State.vad.lastAnalyserRms = ar;
    State.vad.lastProcRms = pr;
    // Der ScriptProcessor-Pfad ist auf iOS Safari nachweislich aktiv (Wake-Streaming); der Analyser-Pfad kann
    // dort trotz Mikrofon stumm bleiben. Beide Werte werden kombiniert, damit die VAD nie an einem Pfad hängt.
    if (pr > 0 && ar > 0) { State.vad.rmsSource = 'proc+analyser'; return Math.max(pr, ar); }
    if (pr > 0) { State.vad.rmsSource = 'proc'; return pr; }
    if (ar > 0) { State.vad.rmsSource = 'analyser'; return ar; }
    State.vad.rmsSource = (m.procAt ? 'proc' : 'analyser');
    return 0;
  }

  function assistantAudible() {
    if (State.playback.videoPlaying) return true;
    if (State.sessionState === 'speaking') return true;
    var T = State.turn;
    if (T && T.active && (rigHasTimelines() || (T.lastEnd || 0) > audioNow() + 0.01)) return true;
    return false;
  }

  function sessionBusy() {
    return State.sessionState !== 'idle' || isTurnActive() || State.playback.videoPlaying || State.transcribing;
  }

  function flagsListeningNow() {
    var windowOpen = State.voice.activeDeadline > nowMs() || assistantAudible() || sessionBusy();
    return State.voice.mode === 'active' && !!State.mic.processor && !!audioCtx && audioCtx.state === 'running' &&
      !document.hidden && wsOpen() && State.ready && State.unlocked && settings.micEnabled && !settings.workMode &&
      !State.rec && !State.transcribing && windowOpen;
  }
  function vadListeningNow() { return flagsListeningNow(); }

  function vadTick() {
    var m = State.mic;
    if (!m.analyser && !m.processor) return;
    var now = nowMs();
    State.vad.lastTickAt = now;
    if (!audioCtx || audioCtx.state !== 'running' || document.hidden) {
      State.vad.speechSince = 0; State.vad.silenceSince = 0; State.vad.bargeSince = 0;
      if (audioCtx && audioCtx.state !== 'running' && !document.hidden && State.unlocked && (State.voice.mode === 'active' || State.voice.mode === 'passive')) {
        ensureAudioRunning();
        diagThrottled('audio_ctx_not_running', { ctx: audioCtx.state, mode: State.voice.mode, session: State.sessionState }, 2500, true);
      }
      return;
    }
    var rms = currentInputRms(now);
    if (State.voice.mode === 'active' && !State.rec) State.vad.peakRms = Math.max(State.vad.peakRms || 0, rms);
    m.level = m.level * 0.55 + rms * 0.45;
    m.smoothLevel = m.smoothLevel * 0.7 + rms * 0.3;
    updateVoiceMeter();
    var th = vadThreshold();

    // Capture-Gesundheit: hängender Processor, stummgeschalteter oder beendeter Track (iOS Audio-Route/Unterbrechung)
    if (State.voice.mode !== 'off' && State.voice.mode !== 'work' && State.unlocked && !document.hidden) {
      if (m.processor && !State.rec && ((m.procAt && (now - m.procAt) > 1800) || (!m.procAt && m.attachedAt && (now - m.attachedAt) > 2200))) {
        recoverCapture('processor_stalled');
      }
      if (m.stream && m.stream.getAudioTracks) {
        var trs = m.stream.getAudioTracks();
        var ended = false, muted = false;
        for (var ti = 0; ti < trs.length; ti++) {
          if (trs[ti].readyState === 'ended') ended = true;
          if (trs[ti].muted) muted = true;
        }
        if (ended) recoverCapture('track_ended');
        else if (muted) {
          if (!m.mutedSince) m.mutedSince = now;
          else if (now - m.mutedSince > 1500) recoverCapture('track_muted');
        } else m.mutedSince = 0;
      }
    }

    // Aufnahme läuft (VAD-gesteuert): Stille-Erkennung + Maximaldauer
    if (State.rec) {
      if (now - State.rec.startedAt > 60000) { stopRecording(true); return; }
      if (State.rec.kind !== 'ptt') {
        if (rms < th * 0.72) {
          if (!State.vad.silenceSince) State.vad.silenceSince = now;
          else {
            // Adaptive End-of-Speech: klarer Ausklang beendet schneller; max. 460 ms + 85 ms Block + 50 ms Poll < 800 ms
            var needMs = (rms < th * 0.45) ? 340 : 460;
            if (now - State.vad.silenceSince >= needMs) { stopRecording(true); }
          }
        } else {
          State.vad.silenceSince = 0;
        }
      }
      return;
    }
    State.vad.silenceSince = 0;

    if (!vadListeningNow()) {
      State.vad.speechSince = 0; State.vad.bargeSince = 0;
      if (State.voice.mode === 'active' && !sessionBusy() && !assistantAudible()) adaptNoiseFloor(rms);
      return;
    }
    if (assistantAudible()) {
      // Barge-in: erhöhte Schwelle + kurze Einschwing-/Echo-Schonzeit, 300 ms anhaltend
      State.vad.speechSince = 0;
      if (!settings.bargeIn) { State.vad.bargeSince = 0; return; }
      var pStart = State.playback.startedAt || 0;
      if (!pStart || (now - pStart) < 220) { State.vad.bargeSince = 0; return; }
      var bth = Math.max(th * 2.0, 0.055);
      if (rms > bth) {
        if (!State.vad.bargeSince) State.vad.bargeSince = now;
        else if (now - State.vad.bargeSince >= 200) { State.vad.bargeSince = 0; triggerBargeIn(); }
      } else State.vad.bargeSince = 0;
      return;
    }
    State.vad.bargeSince = 0;
    if (sessionBusy()) {
      State.vad.speechSince = 0;
      diagThrottled('vad_gated_busy', { session: State.sessionState, turn: isTurnActive(), transcribing: State.transcribing, rms: Math.round(rms * 10000) / 10000 }, 2000, false);
      return;
    }
    // Nachhall-Schutz: direkt nach dem Ende der Wiedergabe nicht sofort neu aufnehmen
    if (State.playback.endedAt && (now - State.playback.endedAt) < 170) { State.vad.speechSince = 0; return; }
    adaptNoiseFloor(rms);
    if (rms > th) {
      if (!State.vad.speechSince) State.vad.speechSince = now;
      else if (now - State.vad.speechSince >= 160) {
        State.vad.speechSince = 0;
        var started = startRecording('auto', 'vad');
        if (!started) diagThrottled('vad_record_failed', { snapshot: diagSnapshot() }, 1500, true);
      }
    } else {
      State.vad.speechSince = 0;
    }
  }

  function triggerBargeIn() {
    if (State.rec || State.transcribing) return;
    State.voice.pendingWakeCommand = null;
    sockSend({ type: 'interrupt' });
    stopPlaybackLocal();
    State.sessionState = 'idle';
    if (State.voice.mode !== 'active') { State.voice.mode = 'active'; sendWakeState('barge_in'); }
    clearPreRoll();
    resetTurnDeadline();
    startRecording('barge', 'vad');
    updateAll();
  }

  /* =====================================================================
   * 9. Sprachmodi: passiv (Wake) / aktiv (VAD) / Arbeitsmodus
   * ===================================================================== */
  function wakeEligible() {
    // Wake-word detection exists only in hands-free mode; with hands-free off the
    // microphone, wake stream and automatic ASR stay completely inactive.
    return !!settings.handsFree && !!State.wake.enabled && !!settings.wakeAuto && !!settings.micEnabled && !settings.workMode;
  }
  function activeWindowMs() {
    var s = Number(State.wake.active_window_s);
    if (!(s > 3)) s = 25;
    return s * 1000;
  }
  function continuousListening() {
    return !!settings.micEnabled && !settings.workMode && !!settings.handsFree;
  }
  function wakeWordLabel() {
    var w = (State.wake.words && State.wake.words.length) ? String(State.wake.words[0]) : 'Mateo';
    return w.charAt(0).toUpperCase() + w.slice(1);
  }

  /** Zentrale Gate: darf gerade ein Wake-Audio-Chunk an den eigenen Server gesendet werden? */
  function canSendWake() {
    return State.voice.mode === 'passive' && wsOpen() && State.ready && State.unlocked && !!audioCtx && audioCtx.state === 'running' &&
      !document.hidden && !!State.mic.processor && State.mic.captureMode === 'wake' && !State.rec && !State.transcribing &&
      !isTurnActive() && State.sessionState === 'idle' && !State.playback.videoPlaying &&
      nowMs() >= State.wakeCooldownUntil && !!settings.handsFree && !!State.wake.enabled && !!settings.wakeAuto && !!settings.micEnabled && !settings.workMode;
  }

  function sendWakeState(reason) {
    if (!wsOpen() || !State.ready) return;
    var passive = State.voice.mode === 'passive';
    var listening = State.voice.mode === 'active';
    sockSend({ type: 'wake_state', passive: passive, listening: listening, reason: reason || 'sync',
      handsFree: !!settings.handsFree, wakeAuto: !!settings.wakeAuto, micEnabled: !!settings.micEnabled, workMode: !!settings.workMode });
  }

  function setVoiceMode(mode, reason) {
    if (State.voice.mode === mode) { syncVoiceRuntime(); updateAll(); return; }
    diag('voice_mode', { from: State.voice.mode, to: mode, reason: reason || '' }, false);
    State.voice.mode = mode;
    State.vad.hist = []; State.vad.speechSince = 0; State.vad.silenceSince = 0; State.vad.bargeSince = 0; State.vad.peakRms = 0;
    if (mode !== 'active') State.voice.activeDeadline = 0;
    syncVoiceRuntime();
    sendWakeState(reason || mode);
    updateAll();
    renderSettingsStatus();
  }

  /** Nach Unlock / Ready / Settings-Änderungen den passenden Modus herstellen. */
  function reconcileVoice(reason) {
    if (settings.workMode) {
      if (State.voice.mode !== 'work') { State.voice.mode = 'work'; State.voice.activeDeadline = 0; State.mic.persist = false; syncVoiceRuntime(); sendWakeState(reason || 'work'); updateAll(); }
      return;
    }
    if (!settings.micEnabled) {
      if (State.voice.mode !== 'off') { State.voice.mode = 'off'; State.voice.activeDeadline = 0; syncVoiceRuntime(); sendWakeState(reason || 'mic_off'); updateAll(); }
      return;
    }
    if (!settings.handsFree) {
      State.voice.mode = 'off'; State.voice.activeDeadline = 0;
      if (State.rec && State.rec.kind !== 'ptt') stopRecording(false);
      syncVoiceRuntime(); sendWakeState(reason || 'hands_free_off'); updateAll();
      return;
    }
    var cur = State.voice.mode;
    if (cur === 'work') {
      if (wakeEligible()) { State.voice.mode = 'passive'; }
      else if (continuousListening()) { State.voice.mode = 'active'; State.voice.activeDeadline = nowMs() + activeWindowMs(); }
      else { State.voice.mode = 'off'; }
      syncVoiceRuntime(); sendWakeState(reason || 'work_off'); updateAll(); return;
    }
    if (cur === 'off') {
      if (wakeEligible()) { State.voice.mode = 'passive'; State.voice.activeDeadline = 0; syncVoiceRuntime(); sendWakeState(reason || 'passive'); }
      else if (continuousListening()) { State.voice.mode = 'active'; State.voice.activeDeadline = nowMs() + activeWindowMs(); syncVoiceRuntime(); sendWakeState(reason || 'hands_free'); }
      else syncVoiceRuntime();
      updateAll(); return;
    }
    if (cur === 'passive') {
      if (!wakeEligible()) {
        if (continuousListening()) { State.voice.mode = 'active'; State.voice.activeDeadline = nowMs() + activeWindowMs(); }
        else { State.voice.mode = 'off'; State.voice.activeDeadline = 0; }
        syncVoiceRuntime(); sendWakeState(reason || 'reconcile'); updateAll();
      } else syncVoiceRuntime();
      return;
    }
    if (cur === 'active') {
      if (!continuousListening()) {
        State.voice.mode = 'off'; State.voice.activeDeadline = 0;
        syncVoiceRuntime(); sendWakeState(reason || 'reconcile'); updateAll();
        return;
      }
      if (wakeEligible()) {
        State.voice.mode = 'passive'; State.voice.activeDeadline = 0;
        syncVoiceRuntime(); sendWakeState(reason || 'wake_ready'); updateAll();
        return;
      }
      syncVoiceRuntime(); updateAll();
    }
  }

  function clearPreRoll() {
    try { State.mic.pre = []; State.mic.preSamples = 0; } catch (e) {}
  }

  /** Every user/assistant activity inside an active conversation restarts the follow-up window. */
  function touchVoiceActivity() {
    var now = nowMs();
    State.voice.lastActivityAt = now;
    if (State.voice.mode === 'active' && continuousListening()) {
      State.voice.activeDeadline = now + activeWindowMs();
    }
  }

  function resetTurnDeadline() {
    State.voice.lastActivityAt = nowMs();
    if (State.voice.mode === 'active' && continuousListening()) {
      State.voice.activeDeadline = nowMs() + activeWindowMs();
    }
  }

  /** Manuelle Interaktion (Mikrofon-Tap, Text, Foto, Spanisch-Üben, Wake): in den aktiven Modus wechseln. */
  function enterActiveForUser(reason) {
    if (settings.workMode) { updateAll(); return; }
    if (!settings.micEnabled) { updateAll(); return; }
    if (!settings.handsFree) {
      // Hands-free off: no automatic microphone, wake or ASR window from text/UI actions.
      State.voice.lastActivityAt = nowMs();
      if (State.voice.mode !== 'off' && State.voice.mode !== 'work') State.voice.mode = 'off';
      State.voice.activeDeadline = 0;
      updateAll();
      return;
    }
    var modeChanged = State.voice.mode !== 'active';
    if (modeChanged) { State.voice.mode = 'active'; }
    State.voice.lastActivityAt = nowMs();
    State.voice.activeDeadline = continuousListening() ? (nowMs() + activeWindowMs()) : 0;
    syncVoiceRuntime();
    if (modeChanged) sendWakeState(reason || 'active');
    if (!sessionBusy()) setRigActivity('listening');
    updateAll();
  }

  function activeWindowTick() {
    var v = State.voice;
    if (v.mode !== 'active' && v.mode !== 'passive') return;
    if (!settings.micEnabled || settings.workMode || !State.unlocked || document.hidden) return;
    var m = State.mic;
    var now = nowMs();
    // Capture-/Audio-Gesundheit auch im Leerlauf überwachen (iOS Audio-Route/Unterbrechung, hängendes getUserMedia)
    if (shouldHoldMic()) {
      if (audioCtx && audioCtx.state !== 'running') {
        ensureAudioRunning();
        diagThrottled('audio_ctx_tick_resume', { state: audioCtx.state, mode: v.mode }, 2500, false);
      } else if (audioCtx && (!m.stream || !m.processor) && !m.acquiring && now >= (m.nextRetryAt || 0)) {
        diagThrottled('capture_missing_tick', { mode: v.mode, snapshot: diagSnapshot() }, 2500, true);
        syncVoiceRuntime();
      } else if (m.stream && m.stream.getAudioTracks) {
        try {
          var trs = m.stream.getAudioTracks(), ended = false, muted = false;
          for (var i = 0; i < trs.length; i++) { if (trs[i].readyState === 'ended') ended = true; if (trs[i].muted) muted = true; }
          if (ended) recoverCapture('track_ended_tick');
          else if (muted) { if (!m.mutedSince) m.mutedSince = now; else if (now - m.mutedSince > 1500) recoverCapture('track_muted_tick'); }
          else m.mutedSince = 0;
        } catch (eTrack) {}
      }
    }
    if (v.mode !== 'active' || State.rec || State.transcribing || sessionBusy()) return;
    if (v.activeDeadline <= 0 || now < v.activeDeadline) return;
    // Hard safety: the follow-up window restarts after every activity; never time out right after a turn
    var idleFor = now - (v.lastActivityAt || 0);
    if (idleFor < activeWindowMs()) { v.activeDeadline = (v.lastActivityAt || now) + activeWindowMs(); return; }
    var peakNow = State.vad.peakRms || 0;
    var snap = diagSnapshot();
    snap.peakRms = Math.round(peakNow * 10000) / 10000;
    snap.histLen = State.vad.hist ? State.vad.hist.length : 0;
    diag('listen_timeout', { summary: snap, wakeEligible: wakeEligible() }, true);
    if (!continuousListening()) {
      State.voice.mode = 'off'; State.voice.activeDeadline = 0;
      syncVoiceRuntime(); sendWakeState('active_timeout'); updateAll();
      return;
    }
    if (wakeEligible()) {
      // Stille > active_window_s: sichtbarer Hinweis + Diagnose, zurück in den Passivmodus
      State.voice.mode = 'passive';
      State.voice.activeDeadline = 0;
      State.voice.wakeTimerFiredAt = now;
      State.wakeCooldownUntil = now + 1200;
      State.vad.hist = []; State.vad.peakRms = 0;
      transientStatus('Ich habe nichts gehört – sag ' + wakeWordLabel() + ' oder tippe auf das Mikrofon.', 4200, true);
      showToast('Zuhören ohne Sprache beendet. Mikrofon: ' + (State.mic.processor ? 'bereit' : 'nicht bereit') + ', Spitzenpegel ' + (Math.round(peakNow * 10000) / 10000) + ', Schwelle ' + (Math.round(vadThreshold() * 10000) / 10000) + '.', { ms: 3800 });
      syncVoiceRuntime();
      sendWakeState('active_timeout');
      setTimeout(function () { syncCaptureMode(); updateAll(); }, 1260);
      updateAll();
      return;
    }
    // Freisprechen ohne Wake: dauerhaft zuhören
    State.voice.activeDeadline = now + activeWindowMs();
  }

  function deliverPendingWakeCommand() {
    var p = State.voice.pendingWakeCommand;
    if (!p || !p.text) return;
    if (State.sessionState !== 'idle' || State.turn || State.rec || State.transcribing) return;
    if (p.turn_id !== undefined && p.turn_id !== null && State.voice.lastFinishedTurnId !== p.turn_id) return;
    State.voice.pendingWakeCommand = null;
    diag('wake_command_deliver', { chars: String(p.text).length, turn_id: p.turn_id }, true);
    var txt = String(p.text);
    setTimeout(function () {
      if (State.voice.mode === 'active' && State.sessionState === 'idle' && !State.turn) sendUserText(txt, 'voice');
    }, 80);
  }

  function onWakeDetected(msg) {
    if (State.voice.mode === 'work' || !settings.handsFree || settings.workMode || !settings.micEnabled) return;
    configureAudioSession();
    var wakeHeard = String((msg && (msg.heard || msg.word)) || '').toLowerCase();
    if (wakeHeard.indexOf('hola') >= 0) { State.asrLang = 'es'; State.asrLangUntil = nowMs() + 120000; }
    else if (wakeHeard) { State.asrLang = 'de'; State.asrLangUntil = 0; }
    var wakeCmd = msg && msg.command_text ? String(msg.command_text).trim() : '';
    diag('wake_detected', { word: msg && msg.word, heard: msg && msg.heard, turn_id: msg && msg.turn_id, greeting: msg && msg.greeting_text, commandChars: wakeCmd.length, snapshot: diagSnapshot() }, true);
    // Sofortige visuelle Reaktion
    triggerWakeAnimation();
    if (rig) rig.wakeReaction();
    if (jannikPortrait && jannikPortrait.active && jannikPortrait.epoch !== undefined) {
      jannikPortrait.director.wake(avatarDirectorClock());
    }
    transientStatus('Ich bin da', 2600, true);
    stopPlaybackLocal();
    var T = ensureTurn(msg && msg.turn_id !== undefined ? msg.turn_id : null);
    // Falls ensureTurn wegen alter synthetic-ID einen neuen Turn anlegte, ist T der aktuelle
    T.isWakeGreeting = true;
    State.voice.wakeTurnId = (msg && msg.turn_id !== undefined) ? msg.turn_id : T.id;
    State.voice.pendingWakeCommand = wakeCmd ? { text: wakeCmd, turn_id: State.voice.wakeTurnId } : null;
    State.sessionState = 'thinking';
    if (msg && msg.greeting_text) setAssistantCaption(String(msg.greeting_text));
    else if (State.personality.greeting && !State.captions.assistant) setAssistantCaption(State.personality.greeting);
    State.voice.mode = 'active';
    State.voice.lastActivityAt = nowMs();
    State.voice.activeDeadline = nowMs() + activeWindowMs();
    State.voice.wakeGreetingAt = nowMs();
    if (State.voice.wakeGreetingTimer) clearTimeout(State.voice.wakeGreetingTimer);
    State.voice.wakeGreetingTimer = setTimeout(function () {
      State.voice.wakeGreetingTimer = 0;
      if (State.voice.mode === 'active' && State.sessionState !== 'idle' && State.turn && State.turn.active && State.turn.received === 0) {
        diag('wake_greeting_timeout', { waitedMs: Math.round(nowMs() - State.voice.wakeGreetingAt), snapshot: diagSnapshot() }, true);
        try { stopPlaybackLocal(); } catch (e) {}
        State.turn = null; State.sessionState = 'idle';
        State.voice.activeDeadline = nowMs() + activeWindowMs();
        State.voice.lastActivityAt = nowMs();
        State.voice.wakeGreetingAt = 0;
        State.voice.lastFinishedTurnId = State.voice.wakeTurnId;
        transientStatus('Begrüßung ausgeblieben – ich höre trotzdem zu.', 2800, true);
        syncVoiceRuntime(true);
        deliverPendingWakeCommand();
        updateAll();
      }
    }, 8500);
    State.wakeCooldownUntil = 0;
    State.vad.hist = []; State.vad.peakRms = 0; State.vad.speechSince = 0; State.vad.silenceSince = 0;
    setRigActivity('listening');
    syncVoiceRuntime();
    sendWakeState('wake_detected');
    writeSr('Mateo ist da.');
    updateAll();
  }

  function triggerWakeAnimation() {
    if (!els.stage) return;
    removeClass(els.stage, 'wake-pulse');
    void els.stage.offsetWidth;
    addClass(els.stage, 'wake-pulse');
    setTimeout(function () { removeClass(els.stage, 'wake-pulse'); }, 1300);
  }

  /* =====================================================================
   * 10. Kamera, Wake Lock, Vollbild, Service Worker
   * ===================================================================== */
  function startCamera(silent) {
    if (State.camera.active || State.camera.busy) return;
    if (!IS_SECURE || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      if (!silent) showToast(IS_SECURE ? 'Die Kamera wird von diesem Browser nicht unterstützt.' : 'Die Kamera benötigt eine sichere Verbindung (HTTPS).');
      settings.cameraEnabled = false; saveSettings(); renderSettings(); return;
    }
    State.camera.busy = true;
    var constraints = { video: { facingMode: 'user', width: { ideal: 960 }, height: { ideal: 720 } }, audio: false };
    navigator.mediaDevices.getUserMedia(constraints).then(function (stream) {
      State.camera.busy = false;
      State.camera.stream = stream;
      State.camera.active = true;
      settings.cameraEnabled = true; saveSettings();
      var v = els.cameraVideo;
      try { v.srcObject = stream; } catch (e) { try { v.src = (window.URL || window.webkitURL).createObjectURL(stream); } catch (e2) {} }
      try { var p = v.play(); if (p && p.catch) p.catch(function () {}); } catch (e3) {}
      show(els.cameraPip, true);
      if (State.server.capabilities && State.server.capabilities.vision === false) {
        showToast('Hinweis: Die Bildanalyse ist auf dem Server deaktiviert – Mateo sagt dir das, wenn du ein Foto sendest.', { ms: 4600 });
      }
      renderSettings(); updateAll();
    }, function (err) {
      State.camera.busy = false;
      if (err && (err.name === 'OverconstrainedError' || err.name === 'TypeError')) {
        navigator.mediaDevices.getUserMedia({ video: true, audio: false }).then(function (stream2) {
          State.camera.busy = false; State.camera.stream = stream2; State.camera.active = true;
          settings.cameraEnabled = true; saveSettings();
          try { els.cameraVideo.srcObject = stream2; var pp = els.cameraVideo.play(); if (pp && pp.catch) pp.catch(function () {}); } catch (e) {}
          show(els.cameraPip, true); renderSettings(); updateAll();
        }, function (err2) { cameraFailed(err2, silent); });
      } else cameraFailed(err, silent);
    });
  }
  function cameraFailed(err, silent) {
    State.camera.busy = false; State.camera.active = false;
    settings.cameraEnabled = false; saveSettings();
    show(els.cameraPip, false);
    if (!silent) showToast(cameraErrorInfo(err), { ms: 4800 });
    renderSettings(); updateAll();
  }
  function stopCamera(silent) {
    State.camera.busy = false; State.camera.active = false;
    if (State.camera.stream) { try { State.camera.stream.getTracks().forEach(function (t) { try { t.stop(); } catch (e) {} }); } catch (e) {} State.camera.stream = null; }
    var v = els.cameraVideo;
    if (v) { try { v.pause(); } catch (e) {} try { v.srcObject = null; } catch (e) {} }
    show(els.cameraPip, false);
    if (!silent) { settings.cameraEnabled = false; saveSettings(); }
    renderSettings(); updateAll();
  }
  function pauseCamera() {
    if (State.camera.active) stopCamera(true);
  }
  function resumeCameraIfNeeded() {
    if (settings.cameraEnabled && !State.camera.active && !document.hidden) startCamera(true);
  }
  function snapPhoto() {
    var v = els.cameraVideo;
    if (!State.camera.active || !v || !v.videoWidth) { showToast('Die Kamera ist noch nicht bereit.'); return; }
    if (!wsOpen() || !State.ready) { showToast('Keine Verbindung zu Mateo.'); return; }
    var w = v.videoWidth, h = v.videoHeight;
    var scale = Math.min(1, 1024 / Math.max(w, h));
    var cw = Math.max(1, Math.round(w * scale)), ch = Math.max(1, Math.round(h * scale));
    var c = document.createElement('canvas'); c.width = cw; c.height = ch;
    var cx = c.getContext('2d');
    if (!cx) { showToast('Foto konnte nicht erstellt werden.'); return; }
    try { cx.drawImage(v, 0, 0, cw, ch); } catch (e) { showToast('Foto konnte nicht erstellt werden.'); return; }
    var dataUrl = '';
    try { dataUrl = c.toDataURL('image/jpeg', 0.8); } catch (e2) { showToast('Foto konnte nicht erstellt werden.'); return; }
    var b64 = dataUrl.indexOf(',') >= 0 ? dataUrl.split(',')[1] : '';
    if (!b64) { showToast('Foto konnte nicht erstellt werden.'); return; }
    sendUserText('Was siehst du auf diesem Bild?', 'image', b64);
  }

  /* ---- Wake Lock ---- */
  function releaseWakeLock() {
    if (State.wakeLock.sentinel) {
      var s = State.wakeLock.sentinel; State.wakeLock.sentinel = null;
      try { s.release(); } catch (e) {}
    }
  }
  function applyWakeLock() {
    var want = !!settings.wakeLock && !document.hidden && hasAuth() && State.unlocked;
    if (!want) { releaseWakeLock(); pauseWakeVideo(); return; }
    if (navigator.wakeLock && typeof navigator.wakeLock.request === 'function') {
      if (State.wakeLock.sentinel) { tryPlayWakeVideo(); return; }
      try {
        navigator.wakeLock.request('screen').then(function (sentinel) {
          if (!settings.wakeLock || document.hidden) { try { sentinel.release(); } catch (e) {} return; }
          State.wakeLock.sentinel = sentinel;
          try {
            sentinel.addEventListener('release', function () {
              if (State.wakeLock.sentinel === sentinel) State.wakeLock.sentinel = null;
            });
          } catch (e) {}
          pauseWakeVideo();
        }).catch(function () { wakeVideoFallback(); });
      } catch (e) { wakeVideoFallback(); }
    } else {
      wakeVideoFallback();
    }
  }
  function wakeVideoFallback() {
    // iOS Safari: kein Wake Lock API → optionales stummes Loop-Video, falls /static/wakelock.mp4 existiert
    if (!settings.wakeLock || document.hidden) return;
    if (State.wakeLock.videoOk) { tryPlayWakeVideo(); return; }
    if (State.wakeLock.videoChecked || State.wakeLock.videoChecking) return;
    State.wakeLock.videoChecking = true;
    fetch('/static/wakelock.mp4', { method: 'HEAD' }).then(function (res) {
      State.wakeLock.videoChecking = false; State.wakeLock.videoChecked = true;
      if (res && res.ok) {
        State.wakeLock.videoOk = true;
        var v = els.wakeVideo;
        if (v) {
          v.muted = true; v.loop = true; v.setAttribute('playsinline', ''); v.setAttribute('webkit-playsinline', '');
          v.src = '/static/wakelock.mp4';
          tryPlayWakeVideo();
        }
      }
    }).catch(function () { State.wakeLock.videoChecking = false; State.wakeLock.videoChecked = true; });
  }
  function tryPlayWakeVideo() {
    if (!settings.wakeLock || document.hidden) return;
    var v = els.wakeVideo;
    if (!v || !State.wakeLock.videoOk || State.wakeLock.sentinel) return;
    try { v.muted = true; var p = v.play(); if (p && p.catch) p.catch(function () {}); } catch (e) {}
  }
  function pauseWakeVideo() {
    var v = els.wakeVideo;
    if (v) { try { v.pause(); } catch (e) {} }
  }

  /* ---- Vollbild ---- */
  function isFullscreen() { return !!(document.fullscreenElement || document.webkitFullscreenElement); }
  function onFsChange() {
    var fs = isFullscreen();
    show(els.fsIconExpand, !fs);
    show(els.fsIconCompress, fs);
    var b1 = els.btnFullscreen, b2 = els.btnFullscreen2;
    if (b1) { b1.setAttribute('aria-label', fs ? 'Vollbild beenden' : 'Vollbild'); var l = b1.querySelector('.ctl-label'); if (l) l.textContent = fs ? 'Vollbild aus' : 'Vollbild'; }
    if (b2) b2.textContent = fs ? 'Vollbild beenden' : 'Vollbild';
  }
  function toggleFullscreen() {
    var d = document, el = d.documentElement;
    if (isFullscreen()) {
      var exit = d.exitFullscreen || d.webkitExitFullscreen;
      if (exit) { try { var pe = exit.call(d); if (pe && pe.catch) pe.catch(function () {}); } catch (e) {} }
      return;
    }
    var req = el.requestFullscreen || el.webkitRequestFullscreen;
    if (!req) {
      showToast('Vollbild wird auf dem iPhone nicht direkt unterstützt. Tipp: In Safari „Teilen“ → „Zum Home-Bildschirm“ – dann startet Mateo im Vollbild.', { ms: 5200 });
      return;
    }
    try {
      var p = req.call(el);
      if (p && p.catch) p.catch(function () { showToast('Vollbild konnte nicht geöffnet werden.'); });
    } catch (e2) { showToast('Vollbild konnte nicht geöffnet werden.'); }
  }

  /* ---- Service Worker, Build-Prüfung & automatischer Update-Reload ---- */
  function reloadFreshOnce(reason) {
    if (SW_STATE.reloading || window.__mateoReloading) return;
    try {
      var last = Number(sessionStorage.getItem('mateo_last_reload') || '0');
      if (last && Date.now() - last < 8000) return;
      sessionStorage.setItem('mateo_last_reload', String(Date.now()));
    } catch (e) {}
    SW_STATE.reloading = true; window.__mateoReloading = true;
    try {
      var u = new URL(location.href);
      u.searchParams.set('_update', String(Date.now()));
      location.replace(u.toString());
    } catch (e) { location.reload(); }
  }
  function checkWebBuild(remoteBuild) {
    if (remoteBuild && remoteBuild !== CLIENT_BUILD) {
      reloadFreshOnce('server-build');
      return true;
    }
    return false;
  }
  function checkSWUpdate(reg, force) {
    if (!reg) return;
    var now = Date.now();
    if (!force && now - SW_STATE.lastUpdateAt < 45000) return;
    SW_STATE.lastUpdateAt = now;
    try {
      var p = reg.update();
      if (p && p.catch) p.catch(function () {});
    } catch (e) {}
  }
  function registerSW() {
    if (!('serviceWorker' in navigator)) return;
    if (!IS_SECURE) return;
    var doReg = function () {
      try {
        SW_STATE.hadController = !!navigator.serviceWorker.controller;
        try {
          navigator.serviceWorker.addEventListener('controllerchange', function () {
            if (SW_STATE.hadController) reloadFreshOnce('controllerchange');
          });
          navigator.serviceWorker.addEventListener('message', function (ev) {
            var d = ev && ev.data ? ev.data : {};
            if (d.type === 'sw-activated' && d.version && d.version !== CLIENT_BUILD) reloadFreshOnce('sw-activated');
          });
        } catch (e) {}
        var p = navigator.serviceWorker.register('/sw.js', { scope: '/', updateViaCache: 'none' });
        if (p && p.then) p.then(function (reg) {
          SW_STATE.reg = reg;
          checkSWUpdate(reg, true);
          if (reg.waiting) { try { reg.waiting.postMessage({ type: 'skipWaiting' }); } catch (e) {} }
          try {
            reg.addEventListener('updatefound', function () {
              var nw = reg.installing || reg.waiting;
              if (!nw) return;
              nw.addEventListener('statechange', function () {
                if (nw.state === 'installed' && navigator.serviceWorker.controller) {
                  try { nw.postMessage({ type: 'skipWaiting' }); } catch (e) {}
                }
              });
            });
          } catch (e) {}
        }).catch(function (err) { logErr('sw register', err); });
      } catch (e) { logErr('sw register', e); }
    };
    if (document.readyState === 'complete') doReg();
    else on(window, 'load', doReg);
  }
  function migrate3DAvatar(cfg) {
    if (settings.avatar3dMigrated === true) return false;
    var avatars = galleryOptions('avatars').map(function (a) { return a.id; });
    if (!avatars.length) return false;
    var changed = false;
    if (avatars.indexOf(settings.visualAvatar) < 0) {
      var srv = cfg && cfg.active_avatar;
      if (srv && avatars.indexOf(srv) >= 0) settings.visualAvatar = srv;
      else if (avatars.indexOf('mateo_busch') >= 0) settings.visualAvatar = 'mateo_busch';
      else settings.visualAvatar = avatars[0];
      if (settings.avatarOutfit === 'nude' || settings.avatarOutfit === 'privat' || settings.avatarOutfit === 'basis') settings.avatarOutfit = 'alltag';
      settings.avatarView = 'full';
      changed = true;
    }
    if (settings.outputMode === 'server') {
      settings.outputMode = 'client';
      State.server.modePref = 'client';
      State.server.mode = 'client';
      if (wsOpen()) sockSend({ type: 'set_mode', mode: 'client' });
      changed = true;
    }
    settings.avatar3dMigrated = true;
    saveSettings();
    return changed;
  }

  /* =====================================================================
   * 11. Profile, Privatmodus, Benachrichtigungen, set_client, Chat
   * ===================================================================== */
  function applyProfiles(profiles, current) {
    if (profiles && profiles.length) {
      State.profiles = profiles.map(function (p) {
        return { id: String(p.id), name: String(p.name || p.id) };
      });
    }
    if (!State.profiles.length) {
      State.profiles = [{ id: 'marco', name: 'Marco' }, { id: 'niels', name: 'Niels' }];
    }
    if (current && current.id) {
      State.profile = { id: String(current.id), name: String(current.name || current.id) };
      storeSet(PROFILE_KEY, State.profile.id);
    } else if (!State.profile.id) {
      // noch kein Profil bekannt: ersten Eintrag nur anzeigen, nicht speichern
      State.profile = { id: State.profiles[0].id, name: State.profiles[0].name };
    }
    renderProfiles();
    renderSettings();
  }

  function selectProfile(id) {
    id = String(id || '');
    if (!id || id === State.profile.id) return;
    if (!wsOpen() || !State.ready) { showToast('Keine Verbindung zu Mateo – Profil kann gerade nicht gewechselt werden.'); return; }
    sockSend({ type: 'set_profile', profile: id });
  }

  function onProfile(msg) {
    var prev = State.profile.id;
    applyProfiles(msg.profiles, msg.profile);
    if (prev && State.profile.id !== prev) {
      // Verlauf & Untertitel gehören zum alten Profil und werden nicht vermischt
      State.messages = [];
      renderChat();
      setUserCaption('');
      setAssistantCaption('');
      State.lesson = null; renderLesson();
    }
    loadPreferences();
    fetchConfig();
    loadPairCatalog();
    showToast('Profil aktiv: ' + (State.profile.name || State.profile.id), { kind: 'ok' });
  }

  function onPrivate(msg) {
    var enabled = !!msg.enabled;
    var changed = enabled !== State.isPrivate;
    if (enabled) stopDuoAudio('private');
    State.isPrivate = enabled;
    runtimePrivate = enabled;
    var reqEnded = false;
    if (!enabled) {
      if (Object.keys(State.requiredOutfits || {}).length) {
        reqEnded = true;
        clearRequiredOutfits(Object.keys(State.requiredOutfits));
      }
      State.living.pair = '';
      State.living.companionCurrent = null;
      State.living.current = null;
      State.living.activeAction = null;
      if (jannikPortrait && jannikPortrait.setCompanionAction) jannikPortrait.setCompanionAction(null);
      if (jannikPortrait && jannikPortrait.director && typeof jannikPortrait.director.stop === 'function') jannikPortrait.director.stop();
      State.ui.lastActivityId = '';
      // Access restriction: stored manual preferences are kept but the effective
      // outfit falls back to Alltag while private mode is disabled.
      State.autoOutfits = {};
      saveSettings();
    }
    var reverted = false;
    if (!enabled) {
      var act = activeLookId();
      var item = wardrobeById(act);
      if (item && item.private_only) {
        reverted = true;
        settings.outfit = 'freizeit'; settings.displayMode = 'standing'; saveSettings();
        State.display.outfit = 'freizeit';
        stopPerspTimer(); applyPerspective('standing'); applyScene();
        showToast('Privatmodus aus – freizügiger Look wird ausgeblendet, zurück zum Standard-Look.', { kind: 'ok', ms: 3400 });
      }
    }
    updateStageView();
    renderPrivate();
    renderSettings();
    renderLivingUI();
    if (State.ui.controlOpen) renderControl();
    if (reqEnded) showToast('Privatmodus aus – NUDE-Vorgabe beendet, Zugriff auf private Looks gesperrt. Gespräche werden wieder gespeichert.', { kind: 'ok', ms: 3600 });
    else if (changed && !reverted) showToast(enabled ? 'Privatmodus an – nichts wird gespeichert.' : 'Privatmodus aus – Gespräche werden wieder gespeichert.', { kind: enabled ? 'private' : 'ok' });
  }

  function setPrivate(enabled) {
    if (!wsOpen() || !State.ready) { showToast('Keine Verbindung zu Mateo.'); renderSettings(); return; }
    sockSend({ type: 'set_private', enabled: !!enabled });
  }

  function togglePrivate() { setPrivate(!State.isPrivate); }

  function renderPrivate() {
    show(els.privateBadge, !!State.isPrivate);
    var sw = els.settingsSheet ? els.settingsSheet.querySelector('[data-setting="privateMode"]') : null;
    if (sw) sw.setAttribute('aria-checked', State.isPrivate ? 'true' : 'false');
    var quick = els.quickPrivate;
    if (quick) {
      setAttr(quick, 'aria-pressed', State.isPrivate ? 'true' : 'false');
      setText(quick, State.isPrivate ? 'Privatmodus aus' : 'Privatmodus an');
    }
    var fab = els.btnPrivate;
    if (fab) {
      setAttr(fab, 'aria-pressed', State.isPrivate ? 'true' : 'false');
      setAttr(fab, 'aria-label', State.isPrivate ? 'Privatmodus ausschalten' : 'Privatmodus einschalten');
      var label = fab.querySelector('span');
      if (label) setText(label, State.isPrivate ? 'Privat an' : 'Privat');
    }
    addClass(document.body, State.isPrivate ? 'is-private' : 'is-not-private');
    removeClass(document.body, State.isPrivate ? 'is-not-private' : 'is-private');
  }

  function onNotification(msg) {
    var title = msg.title ? String(msg.title) : 'Mateo';
    var body = msg.body ? String(msg.body) : '';
    showToast(body || title, { title: title, ms: 5000, kind: 'notify' });
    writeSr(title + ': ' + body);
    if ('Notification' in window && Notification.permission === 'granted') {
      try {
        var n = new Notification(title, { body: body, icon: '/static/icons/icon-192.png', badge: '/static/icons/icon-192.png', tag: 'mateo-notification' });
        setTimeout(function () { try { n.close(); } catch (e) {} }, 9000);
      } catch (e) { logErr('notification', e); }
    }
  }

  function renderNotifStatus() {
    if (!els.notifStatus) return;
    if (!('Notification' in window)) {
      setText(els.notifStatus, 'Dieser Browser unterstützt keine Benachrichtigungen.');
      show(els.btnNotifPerm, false);
      return;
    }
    show(els.btnNotifPerm, true);
    var p = Notification.permission;
    if (p === 'granted') { setText(els.notifStatus, 'Benachrichtigungen sind erlaubt.'); els.btnNotifPerm.disabled = true; setText(els.btnNotifPerm, 'Erlaubt'); }
    else if (p === 'denied') { setText(els.notifStatus, 'Benachrichtigungen sind blockiert – bitte in den Browser-/Systemeinstellungen erlauben.'); els.btnNotifPerm.disabled = true; setText(els.btnNotifPerm, 'Blockiert'); }
    else { setText(els.notifStatus, 'Für Erinnerungen & Timer von Mateo (nur auf deinen Tap hin).'); els.btnNotifPerm.disabled = false; setText(els.btnNotifPerm, 'Erlauben'); }
  }
  function requestNotifications() {
    if (!('Notification' in window)) { showToast('Dieser Browser unterstützt keine Benachrichtigungen.'); renderNotifStatus(); return; }
    if (Notification.permission === 'granted') { renderNotifStatus(); return; }
    if (Notification.permission === 'denied') { showToast('Benachrichtigungen sind blockiert. Bitte erlaube sie in den Browser-/Systemeinstellungen.'); renderNotifStatus(); return; }
    var done = function (res) {
      renderNotifStatus();
      if (res === 'granted') showToast('Benachrichtigungen sind aktiviert.', { kind: 'ok' });
      else if (res === 'denied') showToast('Benachrichtigungen wurden nicht erlaubt.');
    };
    try {
      var p = Notification.requestPermission(done);
      if (p && typeof p.then === 'function') p.then(done);
    } catch (e) { showToast('Benachrichtigungen konnten nicht angefragt werden.'); }
  }

  /* ---- set_client (Server/KI steuert Darstellung, Szene, Outfit, Lichtstimmung) ----
   * Unterstützt beide Formate:
   *   {type:"set_client", key:"display_mode"|"scene"|"time_mood"|"outfit", value:...}
   *   {type:"set_client", display_mode:"seated", scene:"balcony", time_mood:"evening", outfit:"sommer"}
   */
  var SCENE_NAMES = { living: 'Wohnzimmer', sofa: 'Sofa-Ecke', balcony: 'Balkon', kitchen: 'Küche' };
  var MOOD_NAMES = { day: 'Tag', evening: 'Abend' };
  var OUTFIT_NAMES = { freizeit: 'Standard', shirtless: 'Oberkörperfrei', relaxed: 'Entspannt', boxers: 'Boxershorts', swim: 'Badehose', sleep: 'Schlafbekleidung', artistic: 'Aktstudie' };

  function onSetClient(msg) {
    if (!msg || typeof msg !== 'object') return;
    var pairs = [];
    if (msg.key !== undefined) pairs.push([String(msg.key), msg.value]);
    if (msg.display_mode !== undefined) pairs.push(['display_mode', msg.display_mode]);
    if (msg.scene !== undefined) pairs.push(['scene', msg.scene]);
    if (msg.time_mood !== undefined) pairs.push(['time_mood', msg.time_mood]);
    if (msg.outfit !== undefined) pairs.push(['outfit', msg.outfit]);
    if (!pairs.length) return;

    var displayChanged = false, sceneChanged = false, labels = [];
    for (var i = 0; i < pairs.length; i++) {
      var key = pairs[i][0], val = pairs[i][1];
      if (val === undefined || val === null) continue;
      if (key === 'display_mode' || key === 'displayMode') {
        var dm = String(val);
        if (DISPLAY_MODES.indexOf(dm) >= 0) {
          settings.displayMode = dm;
          if (dm === 'standing') settings.outfit = 'freizeit';
          else if (dm !== 'auto') settings.outfit = 'freizeit';
          State.display.outfit = settings.outfit;
          saveSettings(); displayChanged = true;
          labels.push('Darstellung: ' + perspLabel(dm));
        } else if (LOOK_PERSPECTIVES.indexOf(dm) >= 0) {
          applyWardrobeOutfit(dm, { fromServer: true, silent: true, noToast: true });
          labels.push('Garderobe: ' + perspLabel(dm));
        }
      } else if (key === 'scene') {
        var sc = String(val);
        if (SCENES.indexOf(sc) >= 0) {
          settings.scene = sc; State.display.scene = sc; saveSettings(); sceneChanged = true;
          labels.push('Szene: ' + (SCENE_NAMES[sc] || sc));
        }
      } else if (key === 'time_mood' || key === 'timeMood') {
        var tm = String(val);
        if (MOODS.indexOf(tm) >= 0) {
          settings.timeMood = tm; State.display.timeMood = tm; saveSettings(); sceneChanged = true;
          labels.push('Lichtstimmung: ' + (tm === 'auto' ? 'Automatisch' : (MOOD_NAMES[tm] || tm)));
        }
      } else if (key === 'outfit') {
        var of = String(val);
        if (of.length <= 40) {
          var applied = applyWardrobeOutfit(of, { fromServer: true, silent: true, noToast: true });
          if (applied) labels.push('Garderobe: ' + (OUTFIT_NAMES[of] || of));
        }
      }
    }
    if (displayChanged) { applyDisplaySettings(true); updateStageView(); }
    if (sceneChanged) applyScene();
    if (labels.length) {
      renderSettings(); updateAll();
      showToast('Mateo hat angepasst – ' + labels.join(', ') + '.', { ms: 2800, kind: 'ok' });
    }
  }

  /* ---- Chat / Nachrichten ---- */
  function fmtClock(ts) {
    var d;
    if (!ts) d = new Date();
    else if (ts > 1e12) d = new Date(ts);
    else d = new Date(ts * 1000);
    if (isNaN(d.getTime())) d = new Date();
    var h = d.getHours(), m = d.getMinutes();
    return (h < 10 ? '0' : '') + h + ':' + (m < 10 ? '0' : '') + m;
  }

  function loadHistory(recent) {
    State.messages = [];
    for (var i = 0; i < recent.length; i++) {
      var r = recent[i];
      if (!r || (r.role !== 'user' && r.role !== 'assistant')) continue;
      State.messages.push({ role: r.role, text: String(r.content || ''), ts: r.ts || nowSec() });
    }
    if (State.messages.length > 150) State.messages = State.messages.slice(State.messages.length - 150);
    renderChat();
  }

  function pushMessage(role, text, ts) {
    var m = { role: role, text: String(text || ''), ts: ts || nowSec() };
    State.messages.push(m);
    if (State.messages.length > 200) State.messages.shift();
    appendChatMessage(m);
  }

  function scrollChatToBottom() {
    if (!els.chatLog) return;
    els.chatLog.scrollTop = els.chatLog.scrollHeight;
  }

  function chatBubble(m) {
    var wrap = document.createElement('div');
    wrap.className = 'chat-msg chat-' + m.role;
    var bubble = document.createElement('div');
    bubble.className = 'chat-bubble';
    bubble.textContent = m.text;
    var meta = document.createElement('div');
    meta.className = 'chat-meta';
    meta.textContent = (m.role === 'user' ? 'Du' : State.personality.name || 'Mateo') + ' · ' + fmtClock(m.ts);
    wrap.appendChild(bubble);
    wrap.appendChild(meta);
    return wrap;
  }

  function appendChatMessage(m) {
    if (!els.chatLog) return;
    var empty = els.chatLog.querySelector('.chat-empty');
    if (empty) els.chatLog.removeChild(empty);
    var nearBottom = (els.chatLog.scrollHeight - els.chatLog.scrollTop - els.chatLog.clientHeight) < 160;
    els.chatLog.appendChild(chatBubble(m));
    while (els.chatLog.children.length > 220) els.chatLog.removeChild(els.chatLog.firstChild);
    if (State.ui.chatOpen || nearBottom) scrollChatToBottom();
  }

  function renderChat(forceScroll) {
    if (!els.chatLog) return;
    els.chatLog.innerHTML = '';
    if (!State.messages.length) {
      var e = document.createElement('div');
      e.className = 'chat-empty';
      e.textContent = 'Noch keine Nachrichten. Schreib ' + (State.personality.name || 'Mateo') + ' etwas – er antwortet dir hier und im Gespräch.';
      els.chatLog.appendChild(e);
    } else {
      for (var i = 0; i < State.messages.length; i++) els.chatLog.appendChild(chatBubble(State.messages[i]));
    }
    if (forceScroll) setTimeout(scrollChatToBottom, 30);
    setText(els.chatSub, State.isPrivate ? 'Privatmodus aktiv – nichts wird gespeichert.' : 'Text & Sprache teilen sich denselben Verlauf.');
  }

  /* =====================================================================
   * 12. Pairing, Config, Logout, Benutzereingaben senden
   * ===================================================================== */
  function parseHashCode() {
    var m = /(?:^|[#&])p=([^&]+)/.exec(location.hash || '');
    if (!m) return '';
    try { return decodeURIComponent(m[1]).replace(/\+/g, ' ').trim(); } catch (e) { return m[1].trim(); }
  }
  function clearHash() {
    try {
      if (history.replaceState) history.replaceState(null, '', location.pathname + location.search);
      else location.hash = '';
    } catch (e) { try { location.hash = ''; } catch (e2) {} }
  }

  function pairError(text) {
    if (!els.pairError) return;
    if (text) { setText(els.pairError, text); show(els.pairError, true); }
    else { setText(els.pairError, ''); show(els.pairError, false); }
  }

  function fetchHealth() {
    if (!els.pairStatusText) return;
    setAttr(els.pairStatus, 'data-tone', 'idle');
    setText(els.pairStatusText, 'Server wird geprüft …');
    fetch('/api/health', { cache: 'no-store' }).then(function (res) {
      if (!res.ok) throw new Error('http ' + res.status);
      return res.json();
    }).then(function (info) {
      if (els.pairingOverlay.hasAttribute('hidden')) return;
      setAttr(els.pairStatus, 'data-tone', 'ok');
      var txt = 'Server erreichbar';
      if (info && info.version) txt += ' · Version ' + info.version;
      var lan = (info && info.lan_ips && info.lan_ips.length) ? String(info.lan_ips[0]) : '';
      var tsInfo = (info && info.tailscale) || {};
      if (tsInfo.serve_url) txt += ' · Tailscale HTTPS aktiv';
      else if (lan && /^(localhost|127\.|\[::1\])/.test(location.hostname)) {
        var port = location.port ? ':' + location.port : '';
        txt += ' · im WLAN: https://' + lan + port;
      }
      setText(els.pairStatusText, txt);
    }).catch(function () {
      if (els.pairingOverlay.hasAttribute('hidden')) return;
      setAttr(els.pairStatus, 'data-tone', 'warn');
      setText(els.pairStatusText, 'Server nicht erreichbar – bitte WLAN und Server prüfen.');
    });
  }

  function defaultDeviceName() {
    var ua = navigator.userAgent || '';
    if (/iPhone/i.test(ua)) return 'iPhone';
    if (/iPad/i.test(ua)) return 'iPad';
    if (/Android/i.test(ua)) return 'Android';
    return '';
  }

  function showPairing(message) {
    // Private-network owner access needs no pairing code, token input or login mask.
    // Keep the app shell visible and reconnect quietly if a transient error occurs.
    hideUnlockOverlay();
    closeSettings(); closeChat();
    show(els.permSheet, false);
    if (els.pairingOverlay) show(els.pairingOverlay, false);
    if (message) showToast(String(message), { ms: 4200 });
  }

  function showInstallHintOnce() {
    var key = 'visible_install_hint_shown';
    try {
      if (IS_STANDALONE || storeGet(key, '')) return;
      storeSet(key, '1');
    } catch (e) { return; }
    if (IS_IOS) setTimeout(function () { showToast('Tipp: In Safari auf „Teilen“ → „Zum Home-Bildschirm“ tippen, dann Mateo als App öffnen.'); }, 2600);
  }
  function hidePairing() { show(els.pairingOverlay, false); pairError(''); }

  function setPairBusy(busy) {
    if (!els.pairSubmit) return;
    els.pairSubmit.disabled = !!busy;
    setText(els.pairSubmit, busy ? 'Verbinde …' : 'Verbinden');
  }

  function doPair(ev) {
    if (ev && ev.preventDefault) ev.preventDefault();
    var code = els.pairCode ? String(els.pairCode.value || '').trim() : '';
    var name = els.pairName ? String(els.pairName.value || '').trim() : '';
    if (!code) { pairError('Bitte gib den Kopplungscode ein.'); try { els.pairCode.focus(); } catch (e) {} return; }
    pairError('');
    setPairBusy(true);
    // AudioContext schon im Klick-Kontext anlegen/wecken (iOS-Gestenkontext)
    var primed = primeAudioOnGesture();
    fetch('/api/pair', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, cache: 'no-store',
      body: JSON.stringify({ code: code, name: name || undefined, platform: PLATFORM_NAME })
    }).then(function (res) {
      if (res.status === 401 || res.status === 403) { var e1 = new Error('invalid'); e1.userText = 'Code ungültig oder abgelaufen. Bitte prüfe den Code im Adminbereich.'; throw e1; }
      if (res.status === 429) { var e2 = new Error('rate'); e2.userText = 'Zu viele Versuche – bitte warte einen kurzen Moment.'; throw e2; }
      if (!res.ok) { var e3 = new Error('http ' + res.status); e3.userText = 'Kopplung fehlgeschlagen. Bitte versuche es erneut.'; throw e3; }
      return res.json();
    }).then(function (data) {
      if (!data || !data.token) throw new Error('bad response');
      State.token = String(data.token);
      storeSet(TOKEN_KEY, State.token);
      if (data.name) { State.deviceName = String(data.name); storeSet(NAME_KEY, State.deviceName); }
      else if (name) { State.deviceName = name; storeSet(NAME_KEY, name); }
      if (data.mode_default && OUTPUT_MODES.indexOf(data.mode_default) >= 0) { settings.outputMode = data.mode_default; }
      if (data.profile && data.profile.id) { State.profile = { id: String(data.profile.id), name: String(data.profile.name || data.profile.id) }; storeSet(PROFILE_KEY, State.profile.id); }
      State.paired = true;
      State.cookieAuth = true; State.authPending = false; State.authChecked = true; State.appStarted = true;
      State.messages = [];
      renderChat();
      hidePairing();
      clearHash();
      setPairBusy(false);
      fetchConfig();
      probeAssets();
      wsConnect();
      if (primed && primed.state === 'running') { State.unlocked = true; hideUnlockOverlay(); }
      else { showUnlockOverlay('start'); }
      showInstallHintOnce();
      updateAll();
    }).catch(function (err) {
      setPairBusy(false);
      var text = (err && err.userText) ? err.userText : 'Server nicht erreichbar. Bitte prüfe die Verbindung und versuche es erneut.';
      pairError(text);
      if (err && err.message === 'invalid') fetchHealth();
    });
  }

  /* ---- Virtueller Kleiderschrank (Looks/Outfits) ---- */
  function applyWardrobeInfo(w) {
    var src = (w && Array.isArray(w.outfits) && w.outfits.length) ? w.outfits : DEFAULT_WARDROBE;
    State.wardrobe = src.map(function (x) {
      var id = String(x.id || '');
      return {
        id: id, name: String(x.name || id), description: String(x.description || ''),
        image: String(x.image || '/static/avatar/outfits/' + id + '.jpg'),
        available: x.available !== false, private_only: !!x.private_only,
        display: String(x.display || (id === 'freizeit' ? 'standing' : id))
      };
    }).filter(function (x) { return !!x.id; });
    renderWardrobe();
  }
  function wardrobeById(id) {
    for (var i = 0; i < State.wardrobe.length; i++) if (State.wardrobe[i].id === id) return State.wardrobe[i];
    return null;
  }
  function activeLookId() {
    var cur = State.persp.current || 'face';
    if (LOOK_PERSPECTIVES.indexOf(cur) >= 0) return cur;
    if (cur === 'standing') return 'freizeit';
    return '';
  }
  function applyWardrobeOutfit(id, opts) {
    opts = opts || {};
    var item = wardrobeById(id);
    if (!item) return false;
    if (item.private_only && !State.isPrivate) {
      if (!opts.silent) showToast('„' + item.name + '“ ist nur im ausdrücklich aktivierten Privatmodus verfügbar.', { ms: 4200 });
      return false;
    }
    if (!item.available) {
      if (!opts.silent) showToast('Dieser Look ist noch nicht verfügbar.', { ms: 3200 });
      return false;
    }
    var display = item.display || (id === 'freizeit' ? 'standing' : id);
    var knownDisplay = display === 'auto' || display === 'face' || DISPLAY_MODES.indexOf(display) >= 0 || LOOK_PERSPECTIVES.indexOf(display) >= 0;
    if (!knownDisplay) {
      if (!opts.silent) showToast('Die Darstellung für „' + item.name + '“ wird von dieser App-Version noch nicht unterstützt. Bitte Seite neu laden.', { ms: 4200 });
      return false;
    }
    if (LOOK_PERSPECTIVES.indexOf(display) >= 0 && !sceneAvailable(display)) {
      if (!opts.silent) showToast('Das Bild für „' + item.name + '“ ist noch nicht verfügbar.', { ms: 3600 });
      return false;
    }
    settings.outfit = id; State.display.outfit = id; saveSettings();
    settings.displayMode = display; saveSettings();
    stopPerspTimer();
    applyPerspective(display);
    applyScene();
    updateStageView();
    renderSettings();
    if (!opts.silent && !opts.noToast) showToast((opts.fromServer ? 'Mateo hat angepasst – ' : 'Garderobe: ') + item.name, { kind: 'ok', ms: 2600 });
    return true;
  }
  function renderWardrobe() {
    var host = els.wardrobeOpts;
    if (!host) return;
    var active = activeLookId();
    host.innerHTML = '';
    State.wardrobe.forEach(function (item) {
      var locked = !!item.private_only && !State.isPrivate;
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'wardrobe-opt' + (active === item.id ? ' is-active' : '') + (locked ? ' is-locked' : '') + (item.available ? '' : ' is-missing');
      btn.setAttribute('data-outfit', item.id);
      btn.setAttribute('aria-pressed', active === item.id ? 'true' : 'false');
      btn.setAttribute('aria-label', item.name + (locked ? ' – nur im Privatmodus verfügbar' : '') + (active === item.id ? ' – aktiv' : ''));
      var thumb = document.createElement('span'); thumb.className = 'wo-thumb';
      var img = document.createElement('img'); img.alt = ''; img.loading = 'lazy'; img.decoding = 'async';
      if (State.ui.settingsOpen) img.src = item.image; else img.setAttribute('data-src', item.image);
      thumb.appendChild(img);
      if (locked) {
        var lock = document.createElement('span'); lock.className = 'wo-lock'; lock.textContent = 'Privat';
        thumb.appendChild(lock);
      }
      btn.appendChild(thumb);
      var name = document.createElement('span'); name.className = 'wo-name'; name.textContent = item.name; btn.appendChild(name);
      var sub = document.createElement('span'); sub.className = 'wo-sub'; sub.textContent = locked ? 'Nur im Privatmodus' : item.description; btn.appendChild(sub);
      btn.addEventListener('click', function () {
        if (locked) { showToast('„' + item.name + '“ ist nur im ausgewählten Privatmodus verfügbar – aktiviere oben den privaten Modus.', { ms: 4400 }); return; }
        applyWardrobeOutfit(item.id, { noToast: true });
      });
      host.appendChild(btn);
    });
    if (els.wardrobeHint) {
      els.wardrobeHint.textContent = State.isPrivate
        ? 'Privatmodus aktiv: Alle Looks einschließlich freizügiger Varianten sind wählbar; Gespräche werden nicht gespeichert.'
        : 'Freizügige Looks (Oberkörperfrei, Entspannt, Boxershorts, Badehose, Aktstudie) erscheinen nur im ausdrücklich aktivierten Privatmodus.';
    }
  }

  function fetchConfig() {
    if (!hasAuth()) return Promise.resolve(false);
    return fetch('/api/client/config?build=' + encodeURIComponent(CLIENT_BUILD), { headers: authHeaders(), cache: 'no-store', credentials: 'same-origin' }).then(function (res) {
      if (res.status === 401 || res.status === 403) { handleAuthFailure('Deine Sitzung ist abgelaufen. Bitte koppel das Gerät erneut.'); throw new Error('auth'); }
      if (!res.ok) return null;
      return res.json();
    }).then(function (cfg) {
      if (!cfg) return false;
      if (checkWebBuild(cfg.web_build)) return true;
      State.configLoaded = true;
      State.gallery = cfg.avatars_3d || null;
      State.jannikAvailable = cfg.jannik_available === true;
      var pers = cfg.personality || cfg;   // Server liefert flach {name, greeting, ...} oder verschachtelt {personality:{...}}
      if (pers && pers.name) setPersonalityName(pers.name);
      if (pers && pers.greeting) State.personality.greeting = String(pers.greeting);
      if (pers && pers.language) State.personality.language = String(pers.language);
      if (cfg.persona) renderPersona(cfg.persona);
      if (cfg.display) State.server.display = cfg.display;
      if (cfg.avatar) { State.avatarCfg = cfg.avatar; applyAvatarConfig(cfg.avatar); }
      if (cfg.wardrobe) applyWardrobeInfo(cfg.wardrobe);
      if (cfg.wake) applyWakeInfo(cfg.wake, false);
      if (cfg.smart) applySmartInfo(cfg.smart);
      if (cfg.avatar_personas) State.avatarPersonas = cfg.avatar_personas;
      State.activeServerAvatar = cfg.active_avatar || 'mateo';
      if (cfg.proactive) State.proactive = Object.assign({}, State.proactive, cfg.proactive);
      if (cfg.living) {
        State.living.config = cfg.living;
        if (!State.living.loaded) {
          if (['manual', 'living', 'paused'].indexOf(cfg.living.mode) >= 0) State.living.mode = cfg.living.mode;
          State.living.music = !!cfg.living.music;
          State.living.loaded = true;
        }
        renderLivingUI();
      }
      if (cfg.apartment) applyServerApartmentState(cfg.apartment);
      if (cfg.preferences) State.preferences = Object.assign({}, State.preferences, cfg.preferences);
      if (cfg.active_avatar && cfg.active_avatar !== settings.visualAvatar) {
        if (!State.hadSavedSettings) {
          // Server-Persönlichkeit respektieren, wenn lokal noch nichts gewählt wurde.
          if (visualAvatarOptions().some(function (a) { return a.id === cfg.active_avatar; })) settings.visualAvatar = cfg.active_avatar;
        } else if (hasAuth() && visualAvatarOptions().some(function (a) { return a.id === settings.visualAvatar; })) {
          // Lokal gewählter Avatar ist der Gesprächspartner: Server-Persona daran angleichen.
          fetch('/api/client/persona/activate', { method: 'POST', headers: authHeaders({ 'Content-Type': 'application/json' }), credentials: 'same-origin', body: JSON.stringify({ avatar: settings.visualAvatar }) })
            .then(function (r) { return r.ok ? r.json() : null; })
            .then(function (d) {
              if (!d) return;
              State.activeServerAvatar = d.active_avatar || settings.visualAvatar;
              if (d.persona) { State.persona = d.persona; if (!State.avatarPersonas) State.avatarPersonas = {}; State.avatarPersonas[d.avatar || settings.visualAvatar] = d.persona; renderPersona(d.persona, d.avatar || settings.visualAvatar); if (d.persona.name) setPersonalityName(d.persona.name); }
              if (Array.isArray(d.wake_words) && d.wake_words.length) { State.wake.words = d.wake_words; applyWakeInfo(State.wake, false); }
              if (Array.isArray(d.recent)) { State.messages = []; loadHistory(d.recent); renderChat(true); }
            }).catch(function () {});
        }
      }
      if (cfg.profiles || cfg.profile) applyProfiles(cfg.profiles, cfg.profile);
      if (cfg.client_defaults) applyServerDefaults(cfg.client_defaults, false);
      migrate3DAvatar(cfg);
      applyDisplaySettings(false);
      updateAll();
      updateStageView();
      return true;
    }).catch(function () { return false; });
  }

  function applyServerDefaults(d, fromReady) {
    if (!d || typeof d !== 'object') return;
    if (State.hadSavedSettings) return;
    var map = {
      hands_free: 'handsFree', barge_in: 'bargeIn', captions: 'captions', display_mode: 'displayMode',
      auto_perspective: 'autoPerspective', wake_lock: 'wakeLock', wake_auto: 'wakeAuto', work_mode: 'workMode'
    };
    for (var k in map) {
      if (has(map, k) && d[k] !== undefined) settings[map[k]] = !!d[k];
    }
    if (d.mode && OUTPUT_MODES.indexOf(d.mode) >= 0) settings.outputMode = d.mode;
    if (d.mode && d.mode !== 'auto' && !fromReady) { /* ready.mode_pref hat Vorrang */ }
    sanitizeSettings();
    if (d.scene && SCENES.indexOf(d.scene) >= 0) settings.scene = d.scene;
    if (d.time_mood && MOODS.indexOf(d.time_mood) >= 0) settings.timeMood = d.time_mood;
    if (typeof d.outfit === 'string') settings.outfit = d.outfit;
    applyScene();
    applyDisplaySettings(false);
    renderSettings();
    updateAll();
  }

  function applyWakeInfo(w, fromReady) {
    if (!w || typeof w !== 'object') return;
    if (typeof w.enabled === 'boolean') State.wake.enabled = w.enabled;
    if (w.words && w.words.length) {
      State.wake.words = w.words.map(function (x) { return String(x); }).filter(function (x) { return !!x; });
      if (!State.wake.words.length) State.wake.words = ['Mateo'];
    }
    if (typeof w.active_window_s === 'number' && w.active_window_s > 0) State.wake.active_window_s = w.active_window_s;
    if (typeof w.work_mode === 'boolean') State.wake.work_mode = w.work_mode;
    renderWakeWords();
    renderSettingsStatus();
  }

  function setPersonalityName(name) {
    State.personality.name = String(name || 'Mateo');
    if (els.brandName) {
      setText(els.brandName, State.personality.name);
      // Statuspill & Begrüßungstexte nennen den Namen ebenfalls
    }
    if (els.chatTitle) setText(els.chatTitle, 'Chat mit ' + State.personality.name);
    var chatInput = document.getElementById('chatInput'); if (chatInput) { chatInput.placeholder = 'Schreib ' + State.personality.name + ' …'; chatInput.setAttribute('aria-label', 'Nachricht an ' + State.personality.name); }
    var wakeTitle = document.querySelector('[data-setting="wakeAuto"]');
    if (wakeTitle && wakeTitle.closest) {
      var row = wakeTitle.closest('.row');
      var rt = row ? row.querySelector('.row-title') : null;
      if (rt) setText(rt, 'Auf „' + State.personality.name + '“ hören');
      if (wakeTitle.setAttribute) wakeTitle.setAttribute('aria-label', 'Auf ' + State.personality.name + ' hören');
    }
    var sectionTitles = document.querySelectorAll('.section-title');
    for (var i = 0; i < sectionTitles.length; i++) {
      if (sectionTitles[i].textContent && sectionTitles[i].textContent.indexOf('hören') >= 0) setText(sectionTitles[i], 'Auf „' + State.personality.name + '“ hören');
    }
    // Standard-Untertitel-Anrede im Chat
  }

  /* ---- Abmelden ---- */
  function clearSession() {
    stopPlaybackLocal();
    State.voice.mode = 'off'; State.voice.activeDeadline = 0;
    if (State.rec) State.rec = null;
    State.mic.persist = false;
    releaseCapture();
    stopCamera(true);
    State.camera.active = false;
    State.ready = false; State.unlocked = false; State.unlockMode = '';
    State.sessionState = 'idle'; State.emotion = null; State.lesson = null;
    State.messages = []; State.latencyMs = null; State.isPrivate = false;
    if (State.lessonTimer) { clearTimeout(State.lessonTimer); State.lessonTimer = 0; }
    State.profile = { id: '', name: '' };
    State.profiles = [];
    renderChat(); renderLesson(); renderEmotion(); renderPrivate(); renderProfiles();
  }

  function handleAuthFailure(message) {
    WS.manual = true;
    if (WS.timer) { clearTimeout(WS.timer); WS.timer = 0; }
    if (AUTH.retryTimer) { clearTimeout(AUTH.retryTimer); AUTH.retryTimer = 0; }
    if (WS.sock) { var s = WS.sock; WS.sock = null; try { s.onclose = null; s.onmessage = null; s.close(); } catch (e) {} }
    stopPing(); clearConnectTimer();
    State.token = '';
    storeDel(TOKEN_KEY);
    State.cookieAuth = false; State.authPending = false; State.authChecked = true;
    try { fetch('/api/auth/logout', { method: 'POST', credentials: 'same-origin', cache: 'no-store' }).catch(function () {}); } catch (e) {}
    State.paired = false;
    clearSession();
    State.ws = 'offline';
    updateAll();
    showPairing(message || 'Deine Sitzung ist abgelaufen. Bitte koppel das Gerät erneut.');
  }

  function logout() {
    try { fetch('/api/auth/logout', { method: 'POST', credentials: 'same-origin', cache: 'no-store' }).catch(function () {}); } catch (e) {}
    storeDel(TOKEN_KEY);
    WS.manual = true;
    if (WS.timer) { clearTimeout(WS.timer); WS.timer = 0; }
    if (AUTH.retryTimer) { clearTimeout(AUTH.retryTimer); AUTH.retryTimer = 0; }
    if (WS.sock) { var s = WS.sock; WS.sock = null; try { s.onclose = null; s.onmessage = null; s.close(); } catch (e) {} }
    stopPing(); clearConnectTimer();
    State.token = '';
    State.cookieAuth = false; State.authPending = false; State.authChecked = true;
    State.paired = false;
    clearSession();
    State.ws = 'offline';
    closeSettings(); closeChat();
    updateAll();
    showPairing('Du wurdest abgemeldet.');
  }

  /* ---- Texteingaben / Aktionen senden ---- */
  function setUserCaption(text) {
    State.captions.user = text || '';
    renderCaptions();
  }
  function setAssistantCaption(text) {
    State.captions.assistant = text || '';
    renderCaptions();
  }

  var SCENE_EFFECT_SCENES = { workout: 'fitness', run: 'bathroom', hair: 'bathroom', soap: 'bathroom', rinse: 'bathroom', bath: 'bathroom', shave: 'bathroom', care: 'bathroom', brush: 'bathroom', cook: 'kitchen', sauna: 'sauna', aufguss: 'sauna' };
  var SHOWER_EFFECTS = ['run', 'hair', 'soap', 'rinse'];
  function sceneEffectScenes() {
    var map = {};
    for (var k in SCENE_EFFECT_SCENES) if (has(SCENE_EFFECT_SCENES, k)) map[k] = SCENE_EFFECT_SCENES[k];
    var live = State.gallery && State.gallery.effects;
    if (live && typeof live === 'object') {
      for (var name in live) if (has(live, name) && typeof live[name] === 'string') map[name] = live[name];
    }
    return map;
  }
  function scene3dOptions() {
    var live = galleryOptions('scenes');
    if (live.length) {
      return live.filter(function (sc) { return sc && typeof sc.id === 'string' && sc.id; }).map(function (sc) {
        return { id: sc.id, name: String(sc.name || sc.id), sub: String(sc.sub || '') };
      });
    }
    return SCENE_3D_OPTIONS.map(function (sc) { return { id: sc.id, name: sc.name, sub: sc.sub }; });
  }
  function knownSceneIds() {
    var ids = scene3dOptions().map(function (sc) { return sc.id; });
    if (jannikPortrait && jannikPortrait.sceneGroups) {
      Object.keys(jannikPortrait.sceneGroups).forEach(function (id) { if (ids.indexOf(id) < 0) ids.push(id); });
    }
    return ids;
  }
  function syncClientContext() {
    if (wsOpen() && State.ready) sockSend({ type: 'client_context', scene: activeScene, shower: showerMode, effect: sceneEffectMode,
      handsFree: !!settings.handsFree, wakeAuto: !!settings.wakeAuto, micEnabled: !!settings.micEnabled, workMode: !!settings.workMode,
      avatar: settings.visualAvatar,
      activity: (State.living.current && State.living.current.id) || State.ui.lastActivityId || '' });
  }
  function apply3DSceneAndShower() {
    if (!jannikPortrait) return;
    if (settings.ambientSound && State.unlocked) updateAmbientAudio();
    if (settings.apartmentWorld && typeof jannikPortrait.setApartmentMode === 'function') {
      if (!jannikPortrait.apartmentMode) jannikPortrait.setApartmentMode(true);
      State.world.enabled = true;
      var startRoom = roomForScene(activeScene);
      State.world.actors.primary.avatar = settings.visualAvatar;
      if (!State.world.actors.primary.room) {
        State.world.actors.primary.room = startRoom;
        var dp = worldDefaultTarget(startRoom, 0, 0);
        State.world.actors.primary.x = dp.x; State.world.actors.primary.z = dp.z;
      }
      if (!State.world.actors.primary.target_room) State.world.actors.primary.target_room = State.world.actors.primary.room;
      jannikPortrait.setApartmentActorRoom('primary', State.world.actors.primary.room, activeScene);
      if (companionAvatar()) {
        State.world.actors.companion.avatar = companionAvatar();
        if (!State.world.actors.companion.room) State.world.actors.companion.room = 'living';
        jannikPortrait.setApartmentActorRoom('companion', State.world.actors.companion.room, sceneForRoom(State.world.actors.companion.room));
      }
      if (typeof jannikPortrait.setScene === 'function') jannikPortrait.setScene(activeScene);
      applyWorldCameraMode();
      applyWorldDayLight(true);
    } else {
      if (jannikPortrait.apartmentMode) jannikPortrait.setApartmentMode(false);
      State.world.enabled = false;
      if (typeof jannikPortrait.setScene === 'function') jannikPortrait.setScene(activeScene);
    }
    var fx = sceneEffectMode || showerMode;
    if (typeof jannikPortrait.setSceneEffect === 'function') jannikPortrait.setSceneEffect(fx);
    else if (typeof jannikPortrait.startShower === 'function') {
      if (fx && SHOWER_EFFECTS.indexOf(fx) >= 0) jannikPortrait.startShower(fx);
      else if (jannikPortrait.showerOn) jannikPortrait.stopShower();
    }
    try { applyPresentationMode(); } catch (e) {}
    renderWorldPanel();
  }
  var SHOWER_ACTIVITY_MODES = { run: 'bad_shower', hair: 'bad_hair', soap: 'bad_shower', rinse: 'bad_shower' };
  function stopCurrentActivity() {
    if (jannikPortrait && jannikPortrait.director) {
      if (typeof jannikPortrait.director.stop === 'function') jannikPortrait.director.stop();
      else { jannikPortrait.director.action = null; jannikPortrait.director.pending = null; }
    }
    State.ui.lastActivityId = '';
  }
  /* =====================================================================
   * 12a. v71 Begehbare Wohnung: Navigation, Gehen, Kamera, Tageslicht, Audio
   * ===================================================================== */
  var worldGridCache = null;
  function worldNavReady() {
    var nav = (typeof window !== 'undefined') ? window.__MATEO_NAV : null;
    if (!nav || !nav.ensure) return null;
    if (!nav.ensure()) return null;
    worldGridCache = nav;
    return nav;
  }
  function worldPlanRoute(startX, startZ, tx, tz, opts) {
    var nav = worldNavReady(); if (!nav) return null;
    var route = nav.planRoute(Number(startX) || 0, Number(startZ) || 0, Number(tx) || 0, Number(tz) || 0, opts || {});
    if (!route || !route.route || !route.route.length) return null;
    return route;
  }
  function worldTargetForActivity(room, activityId, clip, scene) {
    var man = (jannikPortrait && jannikPortrait._propManifest) || {};
    var a = null;
    if (room === 'bathroom') {
      a = (man.bath_anchors || {})[activityId] || (man.bath_anchors || {})[clip] || null;
    } else {
      var anchors = (man.scene_anchors || {})[room] || {};
      a = anchors[clip] || anchors[activityId] || null;
    }
    if (a && isFinite(Number(a.x)) && isFinite(Number(a.z))) {
      var tp = apartmentLocalToWorld(room, Number(a.x), Number(a.z), Number(a.yaw) || 0);
      if (a.approach && isFinite(Number(a.approach.x)) && isFinite(Number(a.approach.z))) {
        var apw = apartmentLocalToWorld(room, Number(a.approach.x), Number(a.approach.z), 0);
        tp.approach = { x: apw.x, z: apw.z };
      }
      return tp;
    }
    return worldDefaultTarget(room, 0, 0);
  }
  function worldActorCurrentPos(actorKey) {
    var a = actorKey === 'companion' ? State.world.actors.companion : State.world.actors.primary;
    if (jannikPortrait && typeof jannikPortrait.getApartmentMetrics === 'function') {
      var m = jannikPortrait.getApartmentMetrics();
      if (m && m.active) {
        var arr = actorKey === 'companion' ? m.companionPos : m.primaryPos;
        // Use the live client position even while walking: rapid room changes
        // must plan the new route from where the avatar actually is, never
        // from a stale previous target.
        if (arr && arr.length === 3 && isFinite(Number(arr[0])) && isFinite(Number(arr[2]))) {
          a.x = Number(arr[0]); a.z = Number(arr[2]);
        }
        if (!a.room || a.room === 'living') {
          a.room = actorKey === 'companion' ? (m.companionRoom || a.room) : (m.primaryRoom || a.room);
        }
      }
    }
    return { x: Number(a.x) || 0, z: Number(a.z) || 0, room: a.room || 'living' };
  }
  function worldPlanManual(actorKey, scene, activityId, clip, roomOverride) {
    var room = roomOverride || roomForScene(scene);
    var tp = worldTargetForActivity(room, activityId, clip || activityId, scene);
    var cur = worldActorCurrentPos(actorKey);
    var route = worldPlanRoute(cur.x, cur.z, tp.x, tp.z, { room: room, approach: tp.approach });
    if (!route) return null;
    var actor = actorKey === 'companion' ? State.world.actors.companion : State.world.actors.primary;
    var av = actorKey === 'companion' ? companionAvatar() : settings.visualAvatar;
    var wasActive = actorKey === 'companion'
      ? !!(jannikPortrait && jannikPortrait.compAction && jannikPortrait.compAction.clip)
      : !!(jannikPortrait && jannikPortrait.director && jannikPortrait.director.action);
    return {
      avatar: av, from_room: cur.room, to_room: room, scene: scene, from: [cur.x, cur.z],
      target: route.target, route: route.route, length_m: route.length_m, speed_mps: route.speed_mps, rate: route.rate || 1,
      travel_s: route.travel_s + (wasActive ? Number((apartmentLayout().walk || {}).stand_up_s || 0.55) : 0),
      stand_up_s: wasActive ? Number((apartmentLayout().walk || {}).stand_up_s || 0.55) : 0,
      clip: clip || activityId, activity_id: activityId, activity_name: '', outfit: '', shared: false, pair_id: '', role: actorKey
    };
  }
  function worldMarkActorPlan(actorKey, plan, msg) {
    var st = actorKey === 'companion' ? State.world.actors.companion : State.world.actors.primary;
    if (!st) return;
    st.avatar = plan.avatar || (actorKey === 'companion' ? companionAvatar() : settings.visualAvatar);
    st.from_room = plan.from_room || st.room;
    st.room = plan.to_room || roomForScene(plan.scene);
    st.target_room = st.room;
    st.target_x = plan.target ? plan.target[0] : st.x;
    st.target_z = plan.target ? plan.target[1] : st.z;
    st.target_activity = plan.activity_id || (msg && msg.id) || '';
    st.activity = plan.activity_id || (msg && msg.id) || '';
    st.activity_name = plan.activity_name || (msg && msg.name) || '';
    st.status = 'walking';
    st.path = apartmentLinkRoutePoints(plan.route);
    st.pending = 1;
    st.outfit = plan.outfit || st.outfit;
    st.shared_with = plan.shared ? (actorKey === 'companion' ? settings.visualAvatar : companionAvatar()) : '';
    st.social = plan.pair_id ? 'pair' : (plan.shared ? 'together' : '');
    st.pair_id = plan.pair_id || '';
    if (msg && msg.world) {
      st.mood = (msg.emotion && msg.emotion.id) || '';
      st.seq = msg.world.seq || msg.seq || 0;
    }
    renderWorldPanel();
  }
  function worldTravelActors(plans, msg, done) {
    if (!apartmentWorldEnabled()) { if (done) done(); return false; }
    var token = ++State.world.travelToken;
    var allKeys = Object.keys(plans || {}).filter(function (k) { return plans[k]; });
    var keys = allKeys.filter(function (k) { return !(plans[k] && (plans[k].unchanged || plans[k].skipped)); });
    // Mark unchanged companion/primary actors in place without restarting their clip.
    allKeys.forEach(function (k) {
      var pl = plans[k];
      if (pl && (pl.unchanged || pl.skipped)) {
        var st = k === 'companion' ? State.world.actors.companion : State.world.actors.primary;
        st.avatar = pl.avatar || st.avatar; st.room = pl.to_room || st.room; st.target_room = st.room;
        st.activity = pl.activity_id || st.activity; st.activity_name = pl.activity_name || st.activity_name || st.activity;
        st.status = 'activity';
        if (k === 'companion' && jannikPortrait && jannikPortrait.setApartmentActorRoom) {
          jannikPortrait.setApartmentActorRoom('companion', st.room, pl.scene || sceneForRoom(st.room));
        }
      }
    });
    if (!keys.length) { if (done) done(); return false; }
    var pending = keys.length;
    // Stop the previous primary activity cleanly; companion old action is stopped only if it travels.
    if (plans.primary) {
      stopCurrentActivity();
    }
    if (plans.companion && jannikPortrait && jannikPortrait.setCompanionAction) {
      try { jannikPortrait.setCompanionAction(null); } catch (e) {}
    }
    keys.forEach(function (actorKey) {
      var plan = plans[actorKey];
      worldMarkActorPlan(actorKey, plan, msg);
      var route = apartmentLinkRoutePoints(plan.route);
      var target = plan.target || (route.length ? route[route.length - 1] : null);
      var opts = {
        route: route, target: target,
        toRoom: plan.to_room || roomForScene(plan.scene), scene: plan.scene || sceneForRoom(plan.to_room),
        speed: plan.speed_mps || undefined, rate: plan.rate || 1,
        standUpS: plan.stand_up_s != null ? Number(plan.stand_up_s) : undefined,
        activityId: plan.activity_id || '',
        onArrive: function () {
          if (token !== State.world.travelToken) { return; }
          var st = actorKey === 'companion' ? State.world.actors.companion : State.world.actors.primary;
          st.status = 'activity'; st.room = plan.to_room || roomForScene(plan.scene);
          st.x = target ? target[0] : st.x; st.z = target ? target[1] : st.z;
          st.target_room = st.room; st.pending = 0;
          pending--;
          if (actorKey === 'primary' && jannikPortrait && jannikPortrait.setApartmentActorRoom) {
            try { jannikPortrait.setApartmentActorRoom('primary', st.room, plan.scene || sceneForRoom(st.room), true); } catch (e) {}
            State.world.focusRoom = st.room;
          }
          if (actorKey === 'companion' && jannikPortrait && jannikPortrait.setApartmentActorRoom) {
            try { jannikPortrait.setApartmentActorRoom('companion', st.room, plan.scene || sceneForRoom(st.room), true); } catch (e) {}
          }
          applyWorldDayLight(false);
          renderWorldPanel();
          if (pending <= 0) { if (done) done(); }
        }
      };
      try { jannikPortrait.apartmentStartWalk(actorKey, opts); }
      catch (e) { opts.onArrive(); }
    });
    return true;
  }
  function worldHandleLiving(msg) {
    var w = msg && msg.world;
    if (Array.isArray(msg.residents)) applyServerResidentPlansNow(msg.residents);
    var plans = {};
    if (!msg.primary_unchanged) {
      if (w && w.primary && !w.primary.skipped) plans.primary = w.primary;
      else if (apartmentWorldEnabled()) plans.primary = worldPlanManual('primary', msg.scene || activeScene, msg.id, msg.clip || msg.id);
    }
    var compMeta = msg && msg.companion;
    if (compMeta && typeof compMeta === 'object' && compMeta.id) {
      if (w && w.companion) plans.companion = w.companion;
      else if (apartmentWorldEnabled()) plans.companion = worldPlanManual('companion', compMeta.scene || msg.scene || activeScene, compMeta.id, compMeta.clip || compMeta.id);
    }
    if (!plans.primary && !plans.companion) return false;
    return worldTravelActors(plans, msg, function () {
      if (State.living.mode !== 'living') return;
      State.world.skipTravel = true;
      try { onLivingAction(Object.assign({}, msg, { __worldArrived: true })); }
      finally { State.world.skipTravel = false; }
    });
  }
  function worldPlanManualPair(pair, swap) {
    var room = roomForScene(pair.scene || 'living');
    var pr = swap ? pair.roles.b : pair.roles.a, cr = swap ? pair.roles.a : pair.roles.b;
    var scene = pair.scene || 'living';
    function rolePlan(actorKey, role, av) {
      var tp = worldTargetForActivity(room, role.activity, role.clip || role.activity, room);
      var cur = worldActorCurrentPos(actorKey);
      var route = worldPlanRoute(cur.x, cur.z, tp.x, tp.z, { room: room, approach: tp.approach }); if (!route) return null;
      var st = actorKey === 'companion' ? State.living.companionCurrent : State.living.current;
      return { avatar: av, from_room: cur.room, to_room: room, scene: scene, from: [cur.x, cur.z], target: route.target,
        route: route.route, length_m: route.length_m, speed_mps: route.speed_mps, rate: route.rate || 1,
        travel_s: route.travel_s + (st && st.id ? Number((apartmentLayout().walk || {}).stand_up_s || 0.55) : 0),
        stand_up_s: (st && st.id) ? Number((apartmentLayout().walk || {}).stand_up_s || 0.55) : 0,
        clip: role.clip || role.activity, activity_id: role.activity, activity_name: pair.name || '', outfit: '', shared: true, pair_id: pair.id, role: actorKey };
    }
    var plans = { primary: rolePlan('primary', pr, settings.visualAvatar) };
    if (companionActive()) plans.companion = rolePlan('companion', cr, companionAvatar());
    return plans;
  }
  function currentHourFloat() { var d = new Date(); return d.getHours() + d.getMinutes() / 60 + d.getSeconds() / 3600; }
  function applyWorldCameraMode() {
    if (!jannikPortrait || typeof jannikPortrait.setApartmentCameraMode !== 'function') return;
    var mode = settings.cameraMode || State.world.cameraMode || 'auto';
    if (mode === 'follow_companion' && !companionActive()) mode = 'follow_primary';
    if (mode === 'fixed_room') {
      if (typeof jannikPortrait.setApartmentFocus === 'function') jannikPortrait.setApartmentFocus(State.world.focusRoom || roomForScene(activeScene));
    }
    jannikPortrait.setApartmentCameraMode(mode);
    State.world.cameraMode = settings.cameraMode || 'auto';
  }
  function applyWorldDayLight(force) {
    if (!jannikPortrait || typeof jannikPortrait.setApartmentDayLight !== 'function' || !jannikPortrait.apartmentMode) return;
    var h = currentHourFloat();
    // Optional Home Assistant lighting sync (only when connected and enabled in living config).
    try {
      var _lc = livingConfig();
      if (_lc && _lc.ha_react !== false && State.living.ha && State.living.ha.connected) {
        if (State.living.ha.dark) h = 19.5;
        else if (State.living.ha.light_on && (h >= 21 || h < 6)) h = 12.5;
      }
    } catch (e) {}
    var now = Date.now();
    if (!force && State.world.dayHour >= 0 && Math.abs(h - State.world.dayHour) < 0.01 && (now - (State.world.lastLightAt || 0)) < 55000) return;
    var occ = [];
    if (State.world.actors.primary.room) occ.push(State.world.actors.primary.room);
    if (State.world.actors.companion.avatar && State.world.actors.companion.room) occ.push(State.world.actors.companion.room);
    var res = jannikPortrait.setApartmentDayLight(h, occ);
    State.world.dayHour = h; State.world.lastLightAt = now;
    if (res) {
      State.world.dayPhase = res.phase;
      var labels = { morning: 'Morgendliches Licht', day: 'Tageslicht', evening: 'Abendstimmung', night: 'Nachtbeleuchtung' };
      setText(els.lightStatus, (labels[res.phase] || res.phase) + ' · lokale Uhrzeit ' + String(Math.floor(h)).padStart(2, '0') + ':' + String(Math.floor((h % 1) * 60)).padStart(2, '0'));
    }
  }
  function worldPhaseLabel(phase) {
    return ({ morning: 'Morgendliches Licht', day: 'Tageslicht', evening: 'Abendstimmung', night: 'Nachtbeleuchtung' })[phase] || 'Tageslicht';
  }
  function applyPresentationMode() {
    var on = !!settings.presentationMode;
    var bg = settings.presentationBackground === 'soft' ? 'soft' : 'black';
    toggleClass(document.body, 'mateo-view', on);
    toggleClass(document.body, 'mateo-view-bg-soft', on && bg === 'soft');
    toggleClass(document.body, 'mateo-view-bg-black', on && bg === 'black');
    if (els.mateoViewExit) { if (on) els.mateoViewExit.removeAttribute('hidden'); else els.mateoViewExit.setAttribute('hidden', ''); }
    if (els.mateoViewHud) {
      var nm = (State.personality && State.personality.name) || settings.visualAvatar || 'Mateo';
      setText(els.mateoViewHud, 'MATEO VIEW · ' + nm);
    }
    if (els.presentationSwitch) setAttr(els.presentationSwitch, 'aria-checked', on ? 'true' : 'false');
    if (els.presentationBgSelect) { els.presentationBgSelect.value = bg; els.presentationBgSelect.disabled = !on; }
    if (jannikPortrait && typeof jannikPortrait.setPresentationMode === 'function') {
      if (on && typeof jannikPortrait.setApartmentMode === 'function' && !jannikPortrait.apartmentMode) {
        try { jannikPortrait.setApartmentMode(true); State.world.enabled = true; } catch (e) {}
      }
      jannikPortrait.setPresentationMode(on);
    }
    if (on) {
      try { if (State.ui.controlOpen) closeControl(); if (State.ui.settingsOpen) closeSettings(); if (State.ui.chatOpen) closeChat(); } catch (e) {}
    } else {
      try { applyWorldCameraMode(); } catch (e) {}
    }
    try { applyWorldDayLight(true); } catch (e) {}
  }
  function togglePresentationMode() {
    settings.presentationMode = !settings.presentationMode;
    saveSettings();
    applyPresentationMode();
    showToast(settings.presentationMode ? 'MATEO VIEW – Präsentationsmodus aktiv.' : 'MATEO VIEW beendet.', { ms: 1800 });
  }
  function worldApplyApartmentMode() {
    if (!jannikPortrait || typeof jannikPortrait.setApartmentMode !== 'function') return;
    var on = !!settings.apartmentWorld;
    if (on) {
      jannikPortrait.setApartmentMode(true);
      var room = roomForScene(activeScene);
      State.world.enabled = true;
      State.world.focusRoom = State.world.focusRoom || room;
      State.world.actors.primary.avatar = State.world.actors.primary.avatar || settings.visualAvatar;
      State.world.actors.primary.room = State.world.actors.primary.room || room;
      if (companionAvatar()) {
        State.world.actors.companion.avatar = companionAvatar();
        if (State.world.actors.companion.room === undefined || !State.world.actors.companion.room) State.world.actors.companion.room = 'living';
      }
      jannikPortrait.setApartmentActorRoom('primary', State.world.actors.primary.room || room, activeScene);
      if (companionAvatar() && State.world.actors.companion.room) jannikPortrait.setApartmentActorRoom('companion', State.world.actors.companion.room, sceneForRoom(State.world.actors.companion.room));
      jannikPortrait.setScene(activeScene);
      applyWorldCameraMode();
      applyWorldDayLight(true);
    } else {
      State.world.enabled = false;
      if (jannikPortrait.apartmentMode) jannikPortrait.setApartmentMode(false);
      if (typeof jannikPortrait.setScene === 'function') jannikPortrait.setScene(activeScene);
      var fx = sceneEffectMode || showerMode;
      if (typeof jannikPortrait.setSceneEffect === 'function') jannikPortrait.setSceneEffect(fx);
    }
    try { applyPresentationMode(); } catch (e) {}
    renderWorldPanel();
  }
  function syncWorldClientActorPositions() {
    if (!apartmentWorldEnabled() || !jannikPortrait || typeof jannikPortrait.getApartmentMetrics !== 'function') return;
    var m = jannikPortrait.getApartmentMetrics(); if (!m || !m.active) return;
    var pa = State.world.actors.primary, ca = State.world.actors.companion;
    pa.avatar = settings.visualAvatar; pa.room = m.primaryRoom || pa.room;
    if (m.primaryPos && !m.walking) { pa.x = m.primaryPos[0]; pa.z = m.primaryPos[2]; }
    if (m.stage !== 'walking' && !m.walking && pa.status === 'walking') pa.status = 'activity';
    if (pa.avatar) { try { pa.outfit = outfitForAvatar(pa.avatar); } catch (e) {} }
    ca.avatar = companionAvatar();
    if (ca.avatar) {
      ca.room = m.companionRoom || ca.room || 'living';
      if (m.companionPos && !m.companionWalking) { ca.x = m.companionPos[0]; ca.z = m.companionPos[2]; }
      if (ca.status === 'off') ca.status = (State.living.companionCurrent && State.living.companionCurrent.id) ? 'activity' : 'idle';
      try { ca.outfit = outfitForAvatar(ca.avatar); } catch (e2) {}
    } else { ca.status = 'off'; ca.avatar = ''; ca.room = 'living'; }
  }
  function maybeResumeStoredApartmentActivities() {
    if (!apartmentWorldEnabled() || State.living.mode === 'living' || State.isPrivate) return;
    var ap = State.world.storedApartment; if (!ap || !ap.actors || !ap.updated_at) return;
    if (Date.now() - Number(ap.updated_at) * 1000 > 15 * 60 * 1000) return;
    var p = ap.actors.primary || {}, c = ap.actors.companion || {};
    if (!p.activity && !c.activity) return;
    if (!jannikPortrait || !jannikPortrait.active || jannikPortrait.epoch === undefined) {
      if (!State.world.resumeRetryTimer) {
        State.world.resumeRetryTimer = setTimeout(function () {
          State.world.resumeRetryTimer = 0;
          try { maybeResumeStoredApartmentActivities(); } catch (e) {}
        }, 350);
      }
      return;
    }
    var key = String(p.activity || '') + '|' + String(p.room || '') + '|' + String(c.activity || '') + '|' + String(c.room || '') + '|' + String(ap.updated_at);
    if (State.world.lastResumeKey === key) return;
    var move = p.activity ? activityOptions().find(function (m) { return m.id === p.activity; }) : null;
    var resumed = false;
    if (move && !move.private && !move.incompatible && (State.ui.lastActivityId || '') !== move.id) {
      var r = roomForScene(p.room || p.scene || 'living');
      var resumeScene = move.scene && roomForScene(move.scene) === r ? move.scene : sceneForRoom(r);
      State.world.focusRoom = r; State.world.actors.primary.room = r;
      if (typeof jannikPortrait.setApartmentActorRoom === 'function') jannikPortrait.setApartmentActorRoom('primary', r, resumeScene);
      State.world.skipTravel = true;
      try {
        resumed = !!startGalleryActivity(move, { source: 'manual', __worldArrived: true, noPair: true, toast: false, silent: true, scene: resumeScene });
      } finally { State.world.skipTravel = false; }
    }
    var cmove = c.activity ? activityOptions().find(function (m) { return m.id === c.activity; }) : null;
    if (cmove && companionActive() && !cmove.private && !cmove.incompatible) {
      var cr2 = roomForScene(c.room || c.scene || 'living');
      var compResumeScene = cmove.scene && roomForScene(cmove.scene) === cr2 ? cmove.scene : sceneForRoom(cr2);
      if (typeof jannikPortrait.setApartmentActorRoom === 'function') jannikPortrait.setApartmentActorRoom('companion', cr2, compResumeScene);
      jannikPortrait.playCompanionActivity(cmove, { duration: Math.max(2, Number(cmove.duration) || 8), placement: 'parallel', gaze: true, scene: compResumeScene });
      resumed = true;
    }
    if (resumed) State.world.lastResumeKey = key;
  }
  function applyServerResidentPlans(residents) {
    if (!residents || !Array.isArray(residents)) return;
    var keys = {};
    residents.forEach(function (r) {
      if (!r || !r.avatar) return;
      var key = 'resident_' + r.avatar; keys[key] = 1;
      var dst = State.world.actors[key] || (State.world.actors[key] = { avatar: r.avatar, room: r.room || r.to_room || 'living', x: 0, z: 0, status: 'idle', activity: '', activity_name: '', target_room: r.room || r.to_room || 'living', target_activity: '', outfit: '', mood: '', social: '', path: [], pending: 0 });
      var room = r.room || r.to_room || (r.scene ? roomForScene(r.scene) : dst.room || 'living');
      dst.avatar = r.avatar; dst.room = room; dst.target_room = room;
      var keepPrev = !!(r.changed === false || r.unchanged) && !!(dst.activity || dst.clip);
      dst.clip = keepPrev ? (dst.clip || r.clip || r.id || '') : (r.clip || r.id || dst.clip || '');
      dst.activity = keepPrev ? (dst.activity || r.activity_id || r.id || '') : (r.activity_id || r.id || dst.activity || '');
      dst.activity_name = keepPrev ? (dst.activity_name || r.activity_name || r.name || r.id || '') : (r.activity_name || r.name || dst.activity_name || r.activity_id || r.id || '');
      dst.scene = r.scene || dst.scene || sceneForRoom(room);
      dst.status = r.unchanged ? (dst.status || 'activity') : 'activity';
      dst.outfit = r.outfit || dst.outfit || 'alltag';
      dst.updated_at = r.updated_at || r.started_at || dst.updated_at || 0;
      dst.plan = keepPrev && dst.plan ? dst.plan : r;
      if (r.from && r.target) {
        dst.path = [{ x: r.from[0], z: r.from[1] }].concat(apartmentLinkRoutePoints(r.route || [])).concat([{ x: r.target[0], z: r.target[1] }]);
      }
    });
    Object.keys(State.world.actors).forEach(function (k) {
      if (k.indexOf('resident_') === 0 && !keys[k]) delete State.world.actors[k];
    });
    if (typeof renderWorldPanel === 'function') renderWorldPanel();
  }
  function applyServerApartmentState(ap) {
    if (!ap || !ap.actors) return;
    State.world.storedApartment = ap;
    Object.keys(ap.actors || {}).forEach(function (key) {
      var src = ap.actors[key]; if (!src || !src.avatar) return;
      var dst = State.world.actors[key] || (State.world.actors[key] = { avatar: src.avatar, room: src.room || 'living', x: 0, z: 0, status: 'idle', activity: '', activity_name: '', target_room: src.room || 'living', target_activity: '', outfit: '', mood: '', social: '', path: [], pending: 0 });
      ['avatar', 'room', 'x', 'z', 'status', 'activity', 'activity_name', 'target_room', 'target_activity', 'outfit', 'mood', 'social', 'pair_id', 'used_items', 'arrive_at', 'updated_at'].forEach(function (k) {
        if (src[k] !== undefined) dst[k] = src[k];
      });
      if (src.room) { dst.target_room = src.target_room || src.room; }
    });
    if (ap.encounters) State.world.encounters = ap.encounters.slice(-12);
    if (ap.habits) State.world.habits = ap.habits;
    State.world.day = ap.day || State.world.day;
    if (apartmentWorldEnabled()) {
      if (State.world.actors.primary.room) jannikPortrait.setApartmentActorRoom('primary', State.world.actors.primary.room, activeScene);
      if (companionAvatar() && State.world.actors.companion.room) jannikPortrait.setApartmentActorRoom('companion', State.world.actors.companion.room, sceneForRoom(State.world.actors.companion.room));
    }
    renderWorldPanel();
    try { maybeResumeStoredApartmentActivities(); } catch (e) {}
  }
  var apartmentSyncTimer = 0;
  function syncApartmentServerState() {
    if (!settings.apartmentWorld || !State.world || !State.world.enabled) return;
    try { syncWorldClientActorPositions(); } catch (e) {}
    if (apartmentSyncTimer) return;
    apartmentSyncTimer = setTimeout(function () {
      apartmentSyncTimer = 0;
      if (!hasAuth() || !settings.apartmentWorld) return;
      var p = State.world.actors.primary, c = State.world.actors.companion;
      var bodyActors = { primary: { avatar: p.avatar || settings.visualAvatar, room: p.room || 'living', activity: p.activity || '',
          activity_name: p.activity_name || '', outfit: p.outfit || '', mood: p.mood || '', social: p.social || '', pair_id: p.pair_id || '' },
        companion: { avatar: companionAvatar() || '', room: c.room || 'living', activity: c.activity || '', activity_name: c.activity_name || '',
          outfit: c.outfit || '', mood: c.mood || '', social: c.social || '', pair_id: c.pair_id || '' } };
      Object.keys(State.world.actors).forEach(function (k) {
        if (k.indexOf('resident_') !== 0) return;
        var r = State.world.actors[k]; if (!r || !r.avatar) return;
        bodyActors[k] = { avatar: r.avatar, room: r.room || 'living', activity: r.activity || '', activity_name: r.activity_name || '',
          outfit: r.outfit || '', mood: r.mood || '', scene: r.scene || sceneForRoom(r.room || 'living') };
      });
      var body = { actors: bodyActors };
      fetch('/api/client/apartment', { method: 'POST', headers: authHeaders({ 'Content-Type': 'application/json' }), credentials: 'same-origin',
        body: JSON.stringify(body) }).catch(function () {});
    }, 700);
  }
  function renderWorldPanel() {
    syncWorldClientActorPositions();
    var host = els.worldOverview; if (!host) return;
    var L = apartmentLayout();
    if (!L) { host.innerHTML = ''; return; }
    var p = State.world.actors.primary, c = State.world.actors.companion;
    var canComp = !!companionAvatar();
    function roomName(id) { var rd = L.rooms && L.rooms[id]; return rd ? rd.name : (id || '–'); }
    function actorLine(label, a, key) {
      if (!a || !a.avatar) return '';
      if (key === 'companion' && !canComp && a.status === 'off') return '';
      var act = a.status === 'walking' ? (a.activity_name || a.activity || 'geht') : (a.activity_name || a.activity || 'frei');
      var target = a.status === 'walking' && a.target_room ? ' → ' + roomName(a.target_room) : '';
      var selected = (State.world.observeKey || 'primary') === key;
      return '<button type="button" class="world-actor-line' + (selected ? ' is-primary' : '') + '" data-world-actor="' + escapeHtml(key) +
        '" aria-pressed="' + (selected ? 'true' : 'false') + '"><span class="wa-tag">' + escapeHtml(label) + '</span><strong>' +
        escapeHtml(avatarDisplayName(a.avatar)) + '</strong><span class="wa-room">' + escapeHtml(roomName(a.room) + target) + '</span><span class="wa-act">' +
        escapeHtml(act) + '</span></button>';
    }
    var actorKeys = ['primary', 'companion'].concat(Object.keys(State.world.actors).filter(function (k) { return k.indexOf('resident_') === 0; }));
    var actorsHtml = '<div class="world-actors">';
    actorKeys.forEach(function (key) {
      var a = State.world.actors[key]; if (!a) return;
      actorsHtml += actorLine(key === 'primary' ? 'Hauptavatar' : (key === 'companion' ? 'Companion' : 'Mitbewohner'), a, key);
    });
    actorsHtml += '</div>';
    var roomsHtml = '';
    (L.room_order || []).forEach(function (rid) {
      var rd = L.rooms[rid] || {};
      var occ = [];
      actorKeys.forEach(function (key) {
        var a = State.world.actors[key];
        if (a && a.avatar && a.room === rid) occ.push(key === 'primary' ? 'Haupt' : (key === 'companion' ? 'Companion' : avatarDisplayName(a.avatar)));
      });
      roomsHtml += '<button type="button" class="world-room-card' + (occ.length ? ' is-occupied' : '') + (State.world.focusRoom === rid ? ' is-focus' : '') +
        '" data-world-room="' + rid + '"><span class="wr-name">' + escapeHtml(rd.name || rid) + '</span><span class="wr-sub">' + escapeHtml(rd.sub || '') +
        '</span>' + (occ.length ? '<span class="pc-badge">' + escapeHtml(occ.join(' · ')) + '</span>' : '') + '</button>';
    });
    var phaseTxt = worldPhaseLabel(State.world.dayPhase);
    var camName = (L.camera.modes.find(function (m) { return m.id === (settings.cameraMode || 'auto'); }) || {}).name || 'Auto';
    host.innerHTML = '<div class="world-head"><strong>Wohnung · 7 Räume & Flur</strong><span class="control-meta">' + escapeHtml(phaseTxt) + ' · Kamera: ' + escapeHtml(camName) + '</span></div>' +
      actorsHtml + '<div class="world-room-grid">' + roomsHtml + '</div>';
    Array.prototype.forEach.call(host.querySelectorAll('[data-world-room]'), function (btn) {
      on(btn, 'click', function () {
        var rid = btn.getAttribute('data-world-room');
        State.world.focusRoom = rid;
        if (['auto', 'follow_primary', 'follow_companion'].indexOf(settings.cameraMode || 'auto') >= 0) { settings.cameraMode = 'fixed_room'; saveSettings(); }
        if (typeof jannikPortrait.setApartmentFocus === 'function') jannikPortrait.setApartmentFocus(rid);
        applyWorldCameraMode();
        renderWorldPanel();
      });
    });
    Array.prototype.forEach.call(host.querySelectorAll('[data-world-actor]'), function (btn) {
      on(btn, 'click', function () {
        State.world.observeKey = btn.getAttribute('data-world-actor') || 'primary';
        renderWorldPanel();
      });
    });
  }
  function escapeHtml(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]; }); }
  function renderCameraModes() {
    var host = els.cameraModeSeg; if (!host) return;
    var L = apartmentLayout(); if (!L) return;
    var modes = (L.camera && L.camera.modes) || [];
    var sig = (settings.cameraMode || 'auto') + '|' + modes.map(function (m) { return m.id + ':' + m.name; }).join(',');
    if (host.dataset.sig !== sig) {
      host.dataset.sig = sig; host.innerHTML = '';
      modes.forEach(function (m) {
        var btn = makeEl('button', null, m.name); btn.type = 'button';
        btn.setAttribute('data-camera-mode', m.id);
        btn.setAttribute('aria-pressed', (settings.cameraMode || 'auto') === m.id ? 'true' : 'false');
        on(btn, 'click', function () {
          settings.cameraMode = m.id; saveSettings();
          applyWorldCameraMode(); renderCameraModes(); renderWorldPanel();
          if (m.id === 'overview') showToast('Wohnungsübersicht – alle sieben Räume und der Flur.', { ms: 2200 });
        });
        host.appendChild(btn);
      });
    }
    Array.prototype.forEach.call(host.querySelectorAll('[data-camera-mode]'), function (b) {
      b.setAttribute('aria-pressed', (b.getAttribute('data-camera-mode') === (settings.cameraMode || 'auto')) ? 'true' : 'false');
    });
    if (els.ambientSoundSwitch) setAttr(els.ambientSoundSwitch, 'aria-checked', settings.ambientSound ? 'true' : 'false');
    if (els.presentationSwitch) setAttr(els.presentationSwitch, 'aria-checked', settings.presentationMode ? 'true' : 'false');
    if (els.presentationBgSelect) els.presentationBgSelect.value = settings.presentationBackground === 'soft' ? 'soft' : 'black';
    if (els.apartmentToggleBtn) {
      setAttr(els.apartmentToggleBtn, 'aria-pressed', settings.apartmentWorld ? 'true' : 'false');
      setText(els.apartmentToggleBtn, settings.apartmentWorld ? 'Wohnung aktiv' : 'Einzelraum');
    }
  }
  function renderAudioPanel() {
    var l = document.getElementById('panelLanguage');
    if (l && document.activeElement !== l) l.value = settings.language === 'es' ? 'es' : 'de';
    var v = document.getElementById('panelVolume');
    if (v && document.activeElement !== v) {
      var volNow = Number(settings.volume); if (!isFinite(volNow)) volNow = 100;
      v.value = String([0, 25, 50, 75, 100].reduce(function (a, b) { return Math.abs(b - volNow) < Math.abs(a - volNow) ? b : a; }, 100));
    }
    if (els.livingMusicSwitch) setAttr(els.livingMusicSwitch, 'aria-checked', (State.living.mode === 'living' && State.living.music) ? 'true' : 'false');
    if (els.ambientSoundSwitch) setAttr(els.ambientSoundSwitch, 'aria-checked', settings.ambientSound ? 'true' : 'false');
  }
  function ensureAmbientAudio() {
    var A = State.world.audio;
    if (A.ctx) return A;
    var Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) return A;
    try {
      var ctx = new Ctx();
      var len = Math.floor(ctx.sampleRate * 4.0);
      var buf = ctx.createBuffer(1, len, ctx.sampleRate);
      var data = buf.getChannelData(0), last = 0;
      for (var i = 0; i < len; i++) {
        var w = Math.random() * 2 - 1;
        last = (last + 0.018 * w) / 1.018; // weiches braunes Rauschen
        var roomTone = Math.sin(i / ctx.sampleRate * Math.PI * 2 * 56) * 0.045 + Math.sin(i / ctx.sampleRate * Math.PI * 2 * 84) * 0.022;
        data[i] = (last * 2.8 + roomTone) * 0.55;
      }
      var src = ctx.createBufferSource(); src.buffer = buf; src.loop = true;
      var filt = ctx.createBiquadFilter(); filt.type = 'lowpass'; filt.frequency.value = 380; filt.Q.value = 0.4;
      var gain = ctx.createGain(); gain.gain.value = 0.0001;
      src.connect(filt); filt.connect(gain); gain.connect(ctx.destination);
      src.start(0);
      A.ctx = ctx; A.source = src; A.gain = gain; A.playing = false;
    } catch (e) {}
    return A;
  }
  function applyOutputVolume() {
    var vol = Number(settings.volume); if (!isFinite(vol)) vol = 100;
    vol = Math.max(0, Math.min(100, Math.round(vol)));
    var gain = vol / 100;
    if (masterGain) { try { masterGain.gain.value = gain; } catch (e) {} }
    if (els.serverVideo) { try { els.serverVideo.volume = gain; } catch (e) {} }
    if (jannikPortrait && jannikPortrait._showerAudio && jannikPortrait._showerAudio.gain) {
      try { jannikPortrait._showerAudio.gain.gain.value = 0.038 * gain; } catch (e) {}
    }
    if (settings.ambientSound && State.unlocked) updateAmbientAudio();
  }
  function updateAmbientAudio() {
    var A = State.world.audio;
    var want = !!settings.ambientSound && !!State.unlocked && !document.hidden;
    if (want) {
      A = ensureAmbientAudio();
      if (!A.ctx) return;
      try {
        if (A.ctx.state === 'suspended') A.ctx.resume();
        var volNow = Number(settings.volume); if (!isFinite(volNow)) volNow = 100;
        var target = Number((apartmentLayout() && apartmentLayout().lighting && apartmentLayout().lighting.ambientSound && apartmentLayout().lighting.ambientSound.gain) || 0.018) * Math.max(0, Math.min(100, volNow)) / 100;
        A.gain.gain.cancelScheduledValues(A.ctx.currentTime);
        A.gain.gain.setTargetAtTime(target, A.ctx.currentTime, 0.8);
        A.playing = true;
      } catch (e) {}
    } else if (A.ctx && A.gain) {
      try { A.gain.gain.setTargetAtTime(0.0001, A.ctx.currentTime, 0.4); A.playing = false; } catch (e) {}
    }
  }

  function set3DScene(name, keepActivity, opts) {
    opts = opts || {};
    if (knownSceneIds().indexOf(name) < 0) return;
    var prevScene = activeScene;
    if (prevScene !== 'sauna' && name === 'sauna') {
      saunaReturnScene = (prevScene && prevScene !== 'sauna' && knownSceneIds().indexOf(prevScene) >= 0) ? prevScene : 'living';
    }
    var leavingSauna = prevScene === 'sauna' && name !== 'sauna';
    if (leavingSauna) clearSaunaOutfitLocks();
    activeScene = name;
    if (apartmentWorldEnabled()) {
      State.world.focusRoom = roomForScene(name);
      var wroom = roomForScene(name);
      State.world.actors.primary.room = wroom;
      State.world.actors.primary.target_room = wroom;
      if (typeof jannikPortrait.setApartmentActorRoom === 'function') jannikPortrait.setApartmentActorRoom('primary', wroom, name);
      if (typeof jannikPortrait.setApartmentFocus === 'function') jannikPortrait.setApartmentFocus(wroom);
      applyWorldCameraMode(); applyWorldDayLight(false);
    }
    if (!keepActivity) { stopCurrentActivity(); livingNoteManual(''); }
    var fxMap = sceneEffectScenes();
    if (sceneEffectMode && fxMap[sceneEffectMode] && fxMap[sceneEffectMode] !== name) {
      sceneEffectMode = '';
      showerMode = '';
      if (jannikPortrait && typeof jannikPortrait.setSceneEffect === 'function') jannikPortrait.setSceneEffect('');
      else if (jannikPortrait && jannikPortrait.showerOn && typeof jannikPortrait.stopShower === 'function') jannikPortrait.stopShower();
      var shSel0 = document.getElementById('avatarShowerSelect'); if (shSel0 && shSel0.value !== '') shSel0.value = '';
    }
    if (jannikPortrait && typeof jannikPortrait.setScene === 'function') jannikPortrait.setScene(name);
    var sel = document.getElementById('avatarSceneSelect'); if (sel && sel.value !== name) sel.value = name;
    if (leavingSauna && !opts.silent) {
      showToast('Sauna verlassen – zuvor gewähltes Outfit wiederhergestellt.', { kind: 'ok', ms: 2600 });
    }
    if (typeof updateStageView === 'function') updateStageView();
    if (State.ui && State.ui.controlOpen) renderControl();
    syncClientContext();
  }
  function autoSceneForNow() {
    var h = new Date().getHours();
    if (h >= 22 || h < 6) return 'bedroom';
    if (h >= 18) return 'sofa';
    return 'living';
  }
  function applyAutoScene(force) {
    if (!settings.scene3dAuto) return false;
    // Never interrupt a running or manually triggered activity just to change the room.
    if (!force && State.living.current && State.living.current.id) return false;
    if (!force && jannikPortrait && jannikPortrait.director && jannikPortrait.director.action) {
      var now = performance.now() / 1000 - (jannikPortrait.epoch || 0);
      if (jannikPortrait.director.action.until > now + 0.2) return false;
    }
    var sc = autoSceneForNow();
    if (knownSceneIds().indexOf(sc) < 0 || sc === activeScene) return false;
    set3DScene(sc, false);
    return true;
  }
  function applyActivityEffect(move) {
    var effect = (move && typeof move.effect === 'string') ? move.effect : '';
    var scene = (move && typeof move.scene === 'string') ? move.scene : '';
    var fxScenes = sceneEffectScenes();
    if (scene) set3DScene(scene, true, { silent: true });
    else if (effect && fxScenes[effect]) set3DScene(fxScenes[effect], true, { silent: true });
    sceneEffectMode = effect;
    var showerFx = SHOWER_EFFECTS.indexOf(effect) >= 0;
    showerMode = showerFx ? effect : '';
    if (jannikPortrait) {
      if (typeof jannikPortrait.setSceneEffect === 'function') jannikPortrait.setSceneEffect(effect);
      else if (showerFx && typeof jannikPortrait.startShower === 'function') jannikPortrait.startShower(effect);
      else if (!showerFx && typeof jannikPortrait.stopShower === 'function') jannikPortrait.stopShower();
    }
    var sel = document.getElementById('avatarShowerSelect'); if (sel && sel.value !== showerMode) sel.value = showerMode;
    syncClientContext();
  }
  function set3DShower(mode) {
    if (['', 'run', 'hair', 'soap', 'rinse'].indexOf(mode) < 0) mode = '';
    if (mode) livingNoteManual(SHOWER_ACTIVITY_MODES[mode] || '');
    if (mode && activeScene !== 'bathroom') set3DScene('bathroom', true);
    showerMode = mode; sceneEffectMode = mode;
    if (!mode) {
      var curAct = jannikPortrait && jannikPortrait.director && jannikPortrait.director.action ? jannikPortrait.director.action.clip : '';
      if (!curAct || curAct === 'ds_getready_shower' || curAct === 'ls_date_brushing_hair') stopCurrentActivity();
    }
    if (jannikPortrait) {
      if (typeof jannikPortrait.setSceneEffect === 'function') jannikPortrait.setSceneEffect(mode);
      else if (mode && typeof jannikPortrait.startShower === 'function') jannikPortrait.startShower(mode);
      else if (!mode && typeof jannikPortrait.stopShower === 'function') jannikPortrait.stopShower();
      if (mode && jannikPortrait.director) {
        var aid = SHOWER_ACTIVITY_MODES[mode];
        var act = activityOptions().find(function (a) { return a.id === aid; });
        if (act) {
          jannikPortrait.director.play({ id: act.id, clip: act.clip, duration: act.duration, scene: 'bathroom', effect: mode }, avatarDirectorClock());
          State.ui.lastActivityId = act.id;
        }
      }
    }
    var sel = document.getElementById('avatarShowerSelect'); if (sel && sel.value !== mode) sel.value = mode;
    syncClientContext();
  }
  /* =====================================================================
   * 12b. Living Mode: autonome Tagespläne, Playlists, Musik & Interaktion
   * ===================================================================== */
  function loadPairCatalog() {
    if (State.living.pairLoaded || State.living.pairLoading) return;
    State.living.pairLoading = true;
    fetch('/static/avatar3d/pair_animations.json', { credentials: 'same-origin', cache: 'no-store' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (data) {
        State.living.pairLoading = false;
        if (!data || !Array.isArray(data.pairs)) return;
        State.living.pairs = data.pairs;
        State.living.pairIndex = data.activity_index || {};
        State.living.pairCount = data.count || data.pairs.length;
        State.living.pairLoaded = true;
        if (quickActivityOpen) renderQuickActivityList();
        renderLivingUI();
      }).catch(function () { State.living.pairLoading = false; });
  }
  function companionAvatar() { return (State.living && State.living.companion) || ''; }
  function residentActorList() {
    var out = [];
    var actors = (State.world && State.world.actors) || {};
    var configured = (State.living && Array.isArray(State.living.residentsConfig)) ? State.living.residentsConfig : [];
    var compAv = (typeof companionAvatar === 'function') ? companionAvatar() : '';
    Object.keys(actors).forEach(function (key) {
      if (key.indexOf('resident_') !== 0) return;
      var a = actors[key]; if (!a || !a.avatar) return;
      // Only configured additional residents are visible; persisted old actors
      // remain background world state when the owner removes them from the
      // active companions list (never drawn as stale/primitive figures).
      if (configured.indexOf(a.avatar) < 0 || (compAv && a.avatar === compAv)) return;
      var pl = a.plan || null;
      var route = [];
      if (pl && Array.isArray(pl.route)) route = apartmentLinkRoutePoints(pl.route);
      var room = a.room || (pl && pl.scene ? roomForScene(pl.scene) : 'living');
      out.push({
        key: key, avatar: a.avatar, name: avatarDisplayName(a.avatar), room: room,
        scene: a.scene || sceneForRoom(room), clip: a.clip || '',
        activity: a.activity || (pl && pl.id) || '', activity_name: a.activity_name || a.activity || '',
        outfit: a.outfit || (pl && pl.outfit) || 'alltag',
        status: a.status || 'idle', enter: !!(pl && (pl.changed || pl.enter)) && !(pl && pl.unchanged),
        travel_s: pl && pl.travel_s ? Number(pl.travel_s) : 0,
        route: route, from: pl && pl.from ? { x: Number(pl.from[0]), z: Number(pl.from[1]) } : null,
        target: pl && pl.target ? { x: Number(pl.target[0]), z: Number(pl.target[1]) } : null,
        plan_seq: (pl && (pl.seq || pl.started_at)) || a.updated_at || 0
      });
    });
    return out;
  }
  function applyServerResidentPlansNow(residents) {
    if (!Array.isArray(residents) || !residents.length) return;
    applyServerResidentPlans(residents);
  }
  function companionActive() {
    var cid = companionAvatar();
    return !!cid && cid !== settings.visualAvatar && settings.visualAvatar !== 'mateo' &&
      settings.visualAvatar !== 'jannik' && effectiveMode() !== 'server' && State.unlocked && !document.hidden;
  }
  function setCompanionAvatar(cid) {
    cid = String(cid || '');
    if (cid === settings.visualAvatar) cid = '';
    if (State.living.companion === cid) { renderLivingUI(); return; }
    var oldComp = companionAvatar();
    if (State.living.pair || (oldComp && State.requiredOutfits && State.requiredOutfits[oldComp])) {
      clearRequiredOutfits(Object.keys(State.requiredOutfits || {}));
      if (State.living.pair) stopCurrentActivity();
      State.ui.lastActivityId = '';
    }
    State.living.companion = cid;
    State.living.pair = '';
    State.living.companionCurrent = null;
    if (jannikPortrait && jannikPortrait.setCompanionAction) jannikPortrait.setCompanionAction(null);
    if (State.ui.activityTarget === 'companion' && !cid) State.ui.activityTarget = 'primary';
    renderLivingUI();
    renderPresentAvatars();
    if (State.ui.controlOpen) renderControl();
    livingSend({ companion: cid, avatar: settings.visualAvatar });
  }
  function pairById(id) {
    var list = (State.living && State.living.pairs) || [];
    for (var i = 0; i < list.length; i++) if (list[i].id === id) return list[i];
    return null;
  }
  function pairRoleRequiredOutfit(role) {
    if (!role) return '';
    var act = activityById(role.activity);
    var req = (act && requiredOutfitForActivity(act)) || role.required_outfit || '';
    req = normalizeOutfitId(req);
    return (req === 'nude' || req === 'basis') ? req : '';
  }
  function pairRequiredOutfits(pair, swap) {
    var out = {};
    if (!pair || !pair.roles) return out;
    var pr = swap ? pair.roles.b : pair.roles.a;
    var cr = swap ? pair.roles.a : pair.roles.b;
    var rp = pairRoleRequiredOutfit(pr);
    if (rp && settings.visualAvatar) out[settings.visualAvatar] = { outfit: rp, activityId: pr.activity || '', pairId: pair.id };
    var rc = pairRoleRequiredOutfit(cr);
    if (rc && companionAvatar()) out[companionAvatar()] = { outfit: rc, activityId: cr.activity || '', pairId: pair.id };
    return out;
  }
  function pairRoleIncompatible(role) {
    if (!role) return false;
    var act = activityById(role.activity);
    return !!(act && act.incompatible);
  }
  function pairOutfitsCompatible(pair) {
    if (!pair) return false;
    if (pair.incompatible || pairRoleIncompatible(pair.roles.a) || pairRoleIncompatible(pair.roles.b)) return false;
    var pairBaseScene = isBaseOnlyScene(pair.scene);
    // The whole sauna scene (and the bathroom shower) is base-model-only; basis
    // is therefore permitted for both roles without the private mode.
    function permitted(req) {
      if (!req) return true;
      if (req === 'nude') return !!State.isPrivate;
      if (req === 'basis') return !!State.isPrivate || pairBaseScene || isBaseModelOnlyArea();
      return false;
    }
    if (pair.private) {
      if (!State.isPrivate) return false;
      var allowed = Array.isArray(pair.outfits_detail) ? pair.outfits_detail : ['basis', 'nude'];
      var a = pairRoleRequiredOutfit(pair.roles.a) || outfitForAvatar(settings.visualAvatar);
      var b = pairRoleRequiredOutfit(pair.roles.b) || outfitForAvatar(companionAvatar());
      return allowed.indexOf(a) >= 0 && allowed.indexOf(b) >= 0;
    }
    var list = (pair.outfits === 'all') ? ['alltag', 'sport', 'nude', 'basis'] :
      (Array.isArray(pair.outfits) ? pair.outfits : (pair.outfits_detail || ['alltag', 'sport', 'nude', 'basis']));
    var rpa = pairRoleRequiredOutfit(pair.roles.a), rpb = pairRoleRequiredOutfit(pair.roles.b);
    if ((rpa && !permitted(rpa)) || (rpb && !permitted(rpb))) return false;
    var oa = rpa || (pairBaseScene ? 'basis' : outfitForAvatar(settings.visualAvatar));
    var ob = rpb || (pairBaseScene ? 'basis' : outfitForAvatar(companionAvatar()));
    return list.indexOf(oa) >= 0 && list.indexOf(ob) >= 0;
  }
  function pairCompatible(pair, scene, move) {
    if (!pair || !pairOutfitsCompatible(pair)) return false;
    var sc = scene || activeScene;
    if (pair.scene && sc && pair.scene !== sc && !(move && move.scene === pair.scene)) return false;
    return true;
  }
  function livingDesiredOutfit(avatarId, serverOutfit) {
    if (!avatarId) return 'alltag';
    if (isSaunaArea()) return 'basis';
    var override = settings.livingOutfits && settings.livingOutfits[avatarId];
    if (override) {
      if ((override === 'nude' || override === 'basis') && !State.isPrivate) override = '';
      else if (outfitOptionsForAvatar(avatarId).some(function (o) { return o.id === override; })) return override;
    }
    var so = normalizeOutfitId(serverOutfit || 'alltag');
    if ((so === 'nude' || so === 'basis') && !State.isPrivate) so = 'alltag';
    if (!outfitOptionsForAvatar(avatarId).some(function (o) { return o.id === so; })) so = 'alltag';
    return so;
  }
  function desiredOutfitPreservingCurrent(avatarId, serverOutfit) {
    if (serverOutfit) return livingDesiredOutfit(avatarId, serverOutfit);
    // Manuelle Aktivitäten/Paare dürfen das gewählte Outfit (inkl. Nude/Basis im
    // Privatmodus) nicht grundlos wechseln, solange es kompatibel ist.
    var cur = outfitForAvatar(avatarId);
    var opts = outfitOptionsForAvatar(avatarId);
    if (opts.some(function (o) { return o.id === cur; }) && !((cur === 'nude' || cur === 'basis') && !State.isPrivate)) return cur;
    return livingDesiredOutfit(avatarId, 'alltag');
  }
  function applyLivingOutfits(primaryServer, compServer, sceneHint) {
    // During a sauna stay (and in the bathroom) automatic outfit changes are
    // suppressed completely; the scene keeps both avatars in their base model.
    if (isBathroomBaseOnly() || isSaunaArea() || isBaseOnlyScene(sceneHint)) return;
    // Automatic Living outfits are stored separately and never overwrite an
    // explicit per-avatar choice, an active Living override or a NUDE lock.
    function setAuto(aid, serverOutfit) {
      if (!aid || !serverOutfit) return;
      var so = normalizeOutfitId(serverOutfit);
      if ((so === 'nude' || so === 'basis') && !State.isPrivate) so = 'alltag';
      if (outfitOptionsForAvatar(aid).some(function (o) { return o.id === so; })) State.autoOutfits[aid] = so;
    }
    setAuto(settings.visualAvatar, primaryServer);
    var cid = companionAvatar();
    if (cid) setAuto(cid, compServer);
    updateStageView();
  }
  function availablePairsForUI() {
    var pairs = (State.living && State.living.pairs) || [];
    var out = pairs.filter(function (p) { return pairOutfitsCompatible(p); });
    // Scene-matching pairs first; manual selection may deliberately pick another
    // curated scene, but no random scene switching happens in autonomous mode.
    out.sort(function (a, b) {
      var sa = (a.scene === activeScene ? 0 : 1), sb = (b.scene === activeScene ? 0 : 1);
      return sa - sb || (a.private ? 1 : 0) - (b.private ? 1 : 0) ||
        String(a.name || a.id).localeCompare(String(b.name || b.id));
    });
    return out;
  }
  function playPairActivity(pair, opts) {
    opts = opts || {};
    stopDuoAudio('activity');
    if (!pair || !jannikPortrait || !jannikPortrait.active || jannikPortrait.epoch === undefined) {
      if (!opts.silent) showToast('Das 3D-Livebild ist noch nicht bereit.');
      return false;
    }
    if (!companionActive()) { if (!opts.silent) showToast('Wähle zuerst einen Companion.'); return false; }
    if (pair.incompatible || pairRoleIncompatible(pair.roles.a) || pairRoleIncompatible(pair.roles.b)) {
      if (!opts.silent) showToast('Diese Paaranimation ist technisch nicht ausführbar.', { ms: 3600 });
      return false;
    }
    if (!pairOutfitsCompatible(pair)) {
      if (!opts.silent) showToast(pair.private ? 'Diese Paaranimation ist nur im Privatmodus verfügbar.' : 'Diese Paaranimation ist gerade nicht verfügbar.');
      return false;
    }
    var swap = !!opts.swap;
    var pr = swap ? pair.roles.b : pair.roles.a;
    var cr = swap ? pair.roles.a : pair.roles.b;
    var holdMs = opts.holdMs || Math.max(3000, Math.min(30000, Math.max(Number(pr.duration) || 8, Number(cr.duration) || 8) * 1000));
    var reqMap = pairRequiredOutfits(pair, swap);
    var reqIds = Object.keys(reqMap);
    for (var ri = 0; ri < reqIds.length; ri++) {
      var rspec = reqMap[reqIds[ri]];
      if (!requiredOutfitAllowed(reqIds[ri], rspec.outfit, isBaseOnlyScene(pair.scene))) {
        if (!opts.silent) showToast('Diese Paaranimation benötigt für einen Avatar das NUDE-Modell (nur im Privatmodus verfügbar).', { ms: 3600 });
        return false;
      }
    }
    var source = opts.source || 'manual';
    if (source === 'living') {
      if (State.living.mode !== 'living') return false;
    } else {
      livingNoteManual(pair.id);
    }
    var scene = pair.scene || activeScene;
    if (apartmentWorldEnabled() && !opts.__worldArrived && !State.world.skipTravel) {
      var pairPlans = worldPlanManualPair(pair, swap);
      if (pairPlans && pairPlans.primary) {
        worldTravelActors(pairPlans, pair, function () {
          State.world.skipTravel = true;
          try { playPairActivity(pair, Object.assign({}, opts, { __worldArrived: true })); }
          finally { State.world.skipTravel = false; }
        });
        return true;
      }
    }
    if (knownSceneIds().indexOf(scene) >= 0) set3DScene(scene, true, { silent: true });
    sceneEffectMode = scene === 'fitness' ? 'workout' : '';
    if (apartmentWorldEnabled() && jannikPortrait && typeof jannikPortrait.setApartmentActorRoom === 'function') {
      var pairRoom = roomForScene(scene);
      State.world.focusRoom = pairRoom;
      State.world.actors.primary.room = pairRoom; State.world.actors.primary.target_room = pairRoom;
      State.world.actors.primary.activity = pr.activity; State.world.actors.primary.activity_name = pr.name || pair.name;
      State.world.actors.primary.status = 'activity'; State.world.actors.primary.pair_id = pair.id; State.world.actors.primary.social = 'pair';
      State.world.actors.companion.room = pairRoom; State.world.actors.companion.target_room = pairRoom;
      State.world.actors.companion.activity = cr.activity; State.world.actors.companion.activity_name = cr.name || pair.name;
      State.world.actors.companion.status = 'activity'; State.world.actors.companion.pair_id = pair.id; State.world.actors.companion.social = 'pair';
      jannikPortrait.setApartmentActorRoom('primary', pairRoom, scene);
      jannikPortrait.setApartmentActorRoom('companion', pairRoom, scene);
      renderWorldPanel();
    }
    showerMode = '';
    if (jannikPortrait && jannikPortrait.setSceneEffect) jannikPortrait.setSceneEffect(sceneEffectMode);
    clearRequiredOutfits(Object.keys(State.requiredOutfits || {}));
    applyLivingOutfits(opts.primaryOutfit || '', opts.companionOutfit || '');
    if (!beginRequiredOutfits(reqMap, holdMs, { pairId: pair.id, area: pair.scene === 'sauna' ? 'sauna' : '' })) {
      if (!opts.silent) showToast('NUDE-Modell für diese Paaranimation nicht verfügbar.', { ms: 3600 });
      return false;
    }
    var ok = jannikPortrait.playPair(pair, { holdMs: holdMs, swap: swap, emotion: opts.emotion || '' });
    if (!ok) { clearRequiredOutfits(Object.keys(reqMap)); return false; }
    State.ui.lastActivityId = pr.activity;
    State.living.pair = pair.id;
    State.living.companionCurrent = { avatar: companionAvatar(), id: cr.activity, clip: cr.clip,
      pair_id: pair.id, placement: pair.placement, shared: true, activity_name: cr.name || pair.name,
      role: cr.role || 'act', duration: cr.duration || 8, hold_s: holdMs / 1000 };
    if (source !== 'living') {
      State.living.current = { id: pr.activity, clip: pr.clip, name: pair.name,
        scene: scene, effect: scene === 'fitness' ? 'workout' : '', outfit: outfitForAvatar(settings.visualAvatar),
        phase: State.living.phase || '', phase_label: 'Gemeinsam', shared: true, shared_with: companionAvatar(),
        music: false, source: 'manual', pair_id: pair.id, started_at: Date.now(), ends_at: Date.now() + holdMs };
    }
    if (opts.emotion) applyEmotion(opts.emotion);
    if (source === 'living') {
      State.living.activeAction = { id: pair.id, source: 'living', until: Date.now() + holdMs };
      State.living.manualHoldUntil = 0;
      if (opts.music) livingMusicStart(opts.bpm || State.living.bpm, (State.living.profile || {}).energy);
      else livingMusicStop();
      startLivingNatural();
    } else if (opts.toast !== false) {
      showToast(pair.name + ' · gemeinsam', { kind: 'ok', ms: 1800 });
    }
    renderLivingUI();
    renderControl();
    if (apartmentWorldEnabled()) syncApartmentServerState();
    return true;
  }
  function playCompanionIndividual(activity, opts) {
    opts = opts || {};
    stopDuoAudio('activity');
    if (!activity || !companionActive()) { showToast('Wähle zuerst einen Companion.'); return false; }
    if (!jannikPortrait || !jannikPortrait.active || jannikPortrait.epoch === undefined) { showToast('Das 3D-Livebild ist noch nicht bereit.'); return false; }
    if (activity.private && !State.isPrivate) { showToast('Diese Aktivität ist nur im Privatmodus verfügbar.'); return false; }
    if (activity.incompatible) { showToast('Nicht ausführbar: ' + (activity.incompatible_reason || 'Clip technisch inkompatibel'), { ms: 3600 }); return false; }
    var cid = companionAvatar();
    var dur = Math.max(2, Math.min(30, Number(activity.duration) || 8));
    var req = requiredOutfitForActivity(activity);
    if (req && !requiredOutfitAllowed(cid, req, isBaseOnlyScene(activity.scene) || isBaseOnlyScene(activeScene))) {
      showToast('Diese Aktivität benötigt für den zweiten Avatar das NUDE-Modell (nur im Privatmodus verfügbar).', { ms: 3600 });
      return false;
    }
    if (req) {
      clearRequiredOutfits([cid]);
      if (!beginRequiredOutfits((function () { var m = {}; m[cid] = { outfit: req, activityId: activity.id }; return m; })(), dur * 1000, { area: (activity.scene === 'sauna' || activeScene === 'sauna') ? 'sauna' : '' })) {
        showToast('NUDE-Modell ist für diesen Avatar nicht verfügbar.', { ms: 3600 }); return false;
      }
    }
    var compScene = activity.scene || activeScene;
    if (apartmentWorldEnabled() && !opts.__worldArrived && !State.world.skipTravel) {
      var cplan = worldPlanManual('companion', compScene, activity.id, activity.clip || activity.id);
      if (cplan) {
        worldTravelActors({ companion: cplan }, { id: activity.id, name: activity.name }, function () {
          State.world.skipTravel = true;
          try { playCompanionIndividual(activity, Object.assign({}, opts, { __worldArrived: true })); }
          finally { State.world.skipTravel = false; }
        });
        return true;
      }
    }
    livingNoteManual(activity.id);
    jannikPortrait.playCompanionActivity(activity, { duration: dur, placement: 'parallel', gaze: true, scene: compScene });
    State.living.pair = '';
    State.living.companionCurrent = { avatar: companionAvatar(), id: activity.id, clip: activity.clip || activity.id,
      pair_id: '', placement: 'parallel', shared: false, activity_name: activity.name || activity.id, role: 'act' };
    if (apartmentWorldEnabled() && typeof jannikPortrait.setApartmentActorRoom === 'function') {
      var cr = roomForScene(compScene);
      jannikPortrait.setApartmentActorRoom('companion', cr, compScene);
      State.world.actors.companion.room = cr; State.world.actors.companion.target_room = cr;
      State.world.actors.companion.activity = activity.id; State.world.actors.companion.activity_name = activity.name || activity.id;
      State.world.actors.companion.status = 'activity'; State.world.actors.companion.outfit = outfitForAvatar(companionAvatar());
      renderWorldPanel(); syncApartmentServerState();
    }
    showToast('Companion: ' + activity.name, { ms: 1600 });
    renderLivingUI();
    return true;
  }
  function livingConfig() { return (State.living && State.living.config) || {}; }
  function livingResumeMs() {
    var sec = Number(livingConfig().interaction_resume_s) || 25;
    return Math.max(5000, Math.min(300000, sec * 1000));
  }
  function livingModeText(mode) {
    return mode === 'living' ? 'Living Mode' : (mode === 'paused' ? 'Pausiert' : 'Manuell');
  }
  function livingResolveActivityList(text, musicOnly) {
    var all = activityOptions().filter(function (a) { return !a.private && !a.incompatible; });
    var tokens = String(text || '').split(/[,\n;]+/).map(function (x) { return x.trim(); }).filter(function (x) { return !!x; });
    var out = [];
    tokens.forEach(function (tok) {
      var low = tok.toLowerCase();
      var hit = all.find(function (a) {
        return a.id.toLowerCase() === low || String(a.name || '').toLowerCase() === low ||
          String(a.command || '').toLowerCase() === low;
      });
      var id = hit ? hit.id : tok;
      if (musicOnly && hit && hit.category !== 'tanz') return;
      if (out.indexOf(id) < 0) out.push(id);
    });
    return out;
  }
  function livingSend(payload, opts) {
    opts = opts || {};
    if (wsOpen() && State.ready) {
      if (opts.ok) State.living.pendingSave = opts.ok;
      sockSend(Object.assign({ type: 'set_living' }, payload));
      return true;
    }
    return fetch('/api/client/living', {
      method: 'POST', credentials: 'same-origin', cache: 'no-store',
      headers: authHeaders({ 'Content-Type': 'application/json' }), body: JSON.stringify(payload)
    }).then(function (r) { return r.ok ? r.json() : r.json().then(function (d) { throw new Error((d && d.detail) || ('HTTP ' + r.status)); }); })
      .then(function (d) {
        if (d && d.config) State.living.config = d.config;
        if (d && d.state) applyLivingPayload(Object.assign({ type: 'living_state' }, d.state), false);
        if (opts.ok) setText(els.livingSaveStatus, opts.ok);
        return true;
      }).catch(function (e) {
        showToast('Living Mode: ' + (e && e.message ? e.message : 'Speichern fehlgeschlagen.'), { ms: 3600 });
        if (els.livingSaveStatus) setText(els.livingSaveStatus, 'Speichern fehlgeschlagen.');
        return false;
      });
  }
  function refreshLivingState() {
    if (!hasAuth()) return Promise.resolve(false);
    return fetch('/api/client/living', { headers: authHeaders(), credentials: 'same-origin', cache: 'no-store' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (!d) return false;
        if (d.config) State.living.config = d.config;
        if (d.state) applyLivingPayload(Object.assign({ type: 'living_state' }, d.state), false);
        if (d.social) { State.social.state = d.social; if (Array.isArray(d.social.feed)) State.social.feed = d.social.feed.slice(-12); renderSocialUI(); }
        return true;
      }).catch(function () { return false; });
  }
  function livingSourceLabel(src) {
    src = String(src || '');
    if (src === 'manual') return 'Manuell';
    if (src) return 'Automatisch';
    return '';
  }
  function renderNowIndicators() {
    var host = els.livingNowStrip;
    if (!host) return;
    var comp = companionAvatar();
    var cur = State.living.current;
    var ccur = State.living.companionCurrent;
    var running = cur && cur.id ? (cur.name || cur.id) : '';
    var src = cur && cur.source ? livingSourceLabel(cur.source) : '';
    var bits = [];
    bits.push('Anwesend: ' + avatarDisplayName(settings.visualAvatar) + (comp ? ' + ' + avatarDisplayName(comp) : ' (allein)'));
    bits.push(running ? ('Läuft: ' + running + (src ? ' · ' + src : '')) : 'Läuft: keine Aktivität');
    if (ccur && ccur.activity_name) bits.push('Zweiter Avatar: ' + ccur.activity_name + (ccur.shared === false ? ' · einzeln' : ''));
    var txt = bits.join('  ·  ');
    if (host.dataset.txt !== txt) { host.dataset.txt = txt; host.textContent = txt; }
  }
  function renderLivingBar() {
    if (!els.livingModeSwitch) return;
    var mode = State.living.mode || 'manual';
    var btns = els.livingModeSwitch.querySelectorAll('[data-living-mode]');
    for (var i = 0; i < btns.length; i++) btns[i].setAttribute('aria-pressed', btns[i].getAttribute('data-living-mode') === mode ? 'true' : 'false');
    var txt = livingModeText(mode);
    if (mode === 'living') {
      txt = (State.living.music ? 'Musikmodus' : 'Aktiv') + (State.living.phaseLabel ? ' · ' + State.living.phaseLabel : '');
      if (State.living.current && State.living.current.name) txt += ' · ' + State.living.current.name;
    } else if (mode === 'paused') {
      txt = 'Pausiert' + (State.living.phaseLabel ? ' · ' + State.living.phaseLabel : '');
    } else {
      txt = 'Manuell';
    }
    setText(els.livingStatus, txt);
  }
  function renderLivingUI() {
    renderLivingBar();
    var comp = companionAvatar();
    var mode = State.living.mode || 'manual';
    var cfg = livingConfig();
    var phase = State.living.phaseLabel || State.living.phase || '–';
    setText(els.livingPhase, phase);
    var meta = livingModeText(mode);
    if (mode === 'living' && State.living.music) meta += ' · Musikmodus';
    if (State.living.next && State.living.next.start) meta += ' · danach ' + (State.living.next.label || State.living.next.phase) + ' um ' + State.living.next.start;
    setText(els.livingMeta, meta);
    var cur = State.living.current;
    var curSrc = cur && cur.source ? livingSourceLabel(cur.source) : '';
    var compCur = State.living.companionCurrent;
    var actText = mode === 'manual'
      ? (cur && cur.name ? ('Manuell: ' + cur.name + (curSrc ? ' · ' + curSrc : '') + '. Tippe oben auf „Autonom“, um den Tagesablauf zu starten.')
        : 'Manuell: keine autonomen Aktivitäten. Tippe oben auf „Autonom“, um beide Avatare eigenständig durch den Tag gehen zu lassen.')
      : (cur && cur.name ? (cur.name + (curSrc ? ' · ' + curSrc : '') + (cur.phase_label ? ' · ' + cur.phase_label : '') +
          (cur.shared_with ? ' · gemeinsam mit ' + (((State.living.companions || []).find(function (c) { return c.id === cur.shared_with; }) || {}).name || cur.shared_with) : '')) :
        (mode === 'paused' ? 'Betriebsmodus pausiert – manuelle Steuerung bleibt aktiv.' : 'Autonomer Living Mode bereit – nächste Aktivität wird vorbereitet …'));
    if (cur && cur.variant_id && cur.variant_id !== cur.id && cur.variant_name) {
      actText += ' · Variante: ' + cur.variant_name + ((State.living.activeVariants || []).length > 1 ? ' (' + (State.living.activeVariants.length) + ' Clips in der Sitzung)' : '');
    } else if (cur && Array.isArray(cur.variants) && cur.variants.length > 1) {
      actText += ' · Sitzung mit ' + cur.variants.length + ' Variantenclips';
    }
    if (compCur && compCur.activity_name) {
      actText += ' · Zweiter Avatar: ' + compCur.activity_name + (compCur.shared ? ' (gemeinsam)' : ' (eigene Aktivität)');
    }
    if (comp && !companionActive()) actText += ' · Zweiter Avatar ' + avatarDisplayName(comp) + ' ist ausgewählt, aber noch nicht aktiv.';
    if (State.living.ha && State.living.ha.summary) actText += ' · HA: ' + State.living.ha.summary;
    setText(els.livingActivity, actText);
    show(els.livingMusicBadge, mode === 'living' && !!State.living.music);
    setAttr(els.livingMusicSwitch, 'aria-checked', (mode === 'living' && State.living.music) ? 'true' : 'false');
    setAttr(els.livingChatterSwitch, 'aria-checked', cfg.chatter !== false ? 'true' : 'false');
    if (els.livingDuoChatSwitch) setAttr(els.livingDuoChatSwitch, 'aria-checked', cfg.duo_chat !== false ? 'true' : 'false');
    if (els.livingDuoChatFreq) {
      var freq = cfg.duo_chat_frequency || 'normal';
      if (['rare', 'normal', 'frequent'].indexOf(freq) < 0) freq = 'normal';
      if (els.livingDuoChatFreq.value !== freq) els.livingDuoChatFreq.value = freq;
      els.livingDuoChatFreq.disabled = cfg.duo_chat === false;
    }
    if (els.livingDuoChatSwitch) els.livingDuoChatSwitch.disabled = !State.living.companion || State.isPrivate;
    renderDuoUI();
    renderSocialUI();
    var haCfg = cfg.home_assistant || {};
    setAttr(els.livingHaSwitch, 'aria-checked', haCfg.enabled && cfg.ha_react !== false ? 'true' : 'false');
    setText(els.livingHaStatus, State.living.ha && State.living.ha.summary ? State.living.ha.summary : (haCfg.enabled ? 'Home Assistant aktiv – warte auf Zustand.' : 'Home Assistant nicht aktiv (optional in den Einstellungen/API konfigurierbar).'));
    if (els.livingPlaylist && document.activeElement !== els.livingPlaylist) {
      var pl = State.living.playlist && State.living.playlist.length ? State.living.playlist : (cfg.playlists && cfg.playlists[settings.visualAvatar]) || [];
      els.livingPlaylist.value = pl.join(', ');
    }
    if (els.livingMusicPlaylist && document.activeElement !== els.livingMusicPlaylist) {
      var mpl = State.living.musicPlaylist && State.living.musicPlaylist.length ? State.living.musicPlaylist : ((cfg.playlists && (cfg.playlists[settings.visualAvatar + ':music'] || cfg.playlists.music)) || []);
      els.livingMusicPlaylist.value = mpl.join(', ');
    }
    renderCompanionSelector();
    renderPresentAvatars();
    renderNowIndicators();
    function fillLivingOutfitSelect(sel, avatarId, enabled) {
      if (!sel) return;
      var req = State.requiredOutfits && State.requiredOutfits[avatarId];
      var saunaArea = isSaunaArea(), bathOnly = isBathroomBaseOnly(), baseOnly = saunaArea || bathOnly;
      var cur = req ? req.outfit : ((settings.livingOutfits && settings.livingOutfits[avatarId]) ||
        (settings.outfitsByAvatar && settings.outfitsByAvatar[avatarId]) || '');
      if ((cur === 'nude' || cur === 'basis') && !State.isPrivate) cur = '';
      if (baseOnly) cur = 'basis';
      var opts = [['', 'Auto (Tagesplan)'], ['alltag', 'Alltag'], ['sport', 'Sport'],
        ['basis', baseOnly ? 'Basis (Sauna/Bad)' : 'Basis (Privatmodus)'], ['nude', 'Nude (Privatmodus)']];
      var sig = avatarId + '|' + State.isPrivate + '|' + cur + '|' + enabled + '|' + (req ? req.outfit : '') + '|' + baseOnly;
      if (sel.dataset.sig !== sig) {
        sel.dataset.sig = sig;
        sel.innerHTML = '';
        opts.forEach(function (o) {
          var opt = makeEl('option', null, o[1]); opt.value = o[0];
          if ((o[0] === 'nude' && !State.isPrivate) || (o[0] === 'basis' && !State.isPrivate && !baseOnly)) opt.disabled = true;
          sel.appendChild(opt);
        });
        sel.value = cur;
      }
      sel.disabled = !enabled;
    }
    fillLivingOutfitSelect(els.livingOutfitPrimary, settings.visualAvatar, true);
    fillLivingOutfitSelect(els.livingCompanionOutfit, companionAvatar() || settings.visualAvatar, !!companionAvatar());
    if (els.livingPairSelect) {
      var pairList = availablePairsForUI();
      var pSig = State.isPrivate + '|' + activeScene + '|' + (State.living.pair || '') + '|' + pairList.map(function (p) { return p.id; }).join(',');
      if (els.livingPairSelect.dataset.sig !== pSig) {
        els.livingPairSelect.dataset.sig = pSig;
        els.livingPairSelect.innerHTML = '';
        var p0 = makeEl('option', null, pairList.length ? ('Paaranimation wählen (' + pairList.length + ')') : 'Keine Paaranimationen geladen'); p0.value = '';
        els.livingPairSelect.appendChild(p0);
        pairList.forEach(function (p) {
          var opt = makeEl('option', null, (p.private ? '🔒 ' : '') + p.name + ' · ' + p.scene + ' · ' + p.kind);
          opt.value = p.id; els.livingPairSelect.appendChild(opt);
        });
      }
      var wantPair = State.living.pair && pairList.some(function (p) { return p.id === State.living.pair; }) ? State.living.pair : '';
      if (els.livingPairSelect.value !== wantPair) els.livingPairSelect.value = wantPair;
    }
    if (els.livingCompanionActivity) {
      var acts = activityOptions().filter(function (a) { return !a.incompatible && (State.isPrivate || !a.private); });
      var aSig = State.isPrivate + '|' + activeScene + '|' + acts.length + '|' + (State.ui.lastActivityId || '');
      if (els.livingCompanionActivity.dataset.sig !== aSig) {
        els.livingCompanionActivity.dataset.sig = aSig;
        els.livingCompanionActivity.innerHTML = '';
        var a0 = makeEl('option', null, 'Aktivität wählen …'); a0.value = ''; els.livingCompanionActivity.appendChild(a0);
        acts.slice().sort(function (a, b) {
          var sa = (a.scene === activeScene ? 0 : 1), sb = (b.scene === activeScene ? 0 : 1);
          return sa - sb || String(a.name || a.id).localeCompare(String(b.name || b.id));
        }).forEach(function (a) {
          var opt = makeEl('option', null, (a.private ? '🔒 ' : '') + (a.name || a.id));
          opt.value = a.id; els.livingCompanionActivity.appendChild(opt);
        });
      }
    }
    if (els.livingSchedule && document.activeElement !== els.livingSchedule) {
      var sched = (cfg.schedules && cfg.schedules[settings.visualAvatar]) || [];
      var schedSig = settings.visualAvatar + '|' + JSON.stringify(sched);
      if (els.livingSchedule.dataset.sig !== schedSig) {
        els.livingSchedule.dataset.sig = schedSig;
        els.livingSchedule.value = sched.length ? JSON.stringify(sched.map(function (b) {
          return { start: b.start, end: b.end, phase: b.phase, label: b.label, scene: b.scene, outfit: b.outfit, activities: b.activities };
        }), null, 0) : '';
      }
    }
    if (els.livingPlan) {
      var plan = State.living.plan || [];
      var planSig = settings.visualAvatar + '|' + (State.living.block ? State.living.block.start : '') + '|' + plan.map(function (b) { return [b.start, b.end, b.phase, b.label, b.scene, b.custom ? 1 : 0].join(':'); }).join('|');
      if (els.livingPlan.dataset.sig !== planSig) {
        els.livingPlan.dataset.sig = planSig;
        els.livingPlan.innerHTML = '';
        if (!plan.length) els.livingPlan.appendChild(makeEl('p', 'hint', 'Kein Tagesplan geladen.'));
        else plan.forEach(function (b) {
          var row = makeEl('div', 'living-plan-row' + (State.living.block && b.start === State.living.block.start && b.end === State.living.block.end ? ' is-now' : ''));
          row.setAttribute('data-living-phase', b.phase);
          row.appendChild(makeEl('span', 'living-plan-time', String(b.start || '') + '–' + String(b.end || '')));
          row.appendChild(makeEl('span', 'living-plan-label', String(b.label || b.phase || '')));
          if (b.custom) row.appendChild(makeEl('span', 'living-plan-badge', 'eigener Plan'));
          els.livingPlan.appendChild(row);
        });
      }
    }
    if (els.livingResidents) {
      var chosen = (State.living.residentsConfig || State.living.config && State.living.config.companions || []).slice();
      var resSig = settings.visualAvatar + '|' + chosen.join(',');
      if (els.livingResidents.dataset.sig !== resSig) {
        els.livingResidents.dataset.sig = resSig;
        els.livingResidents.innerHTML = '';
        var avail = galleryOptions('avatars').filter(function (a) { return a.id !== settings.visualAvatar; });
        avail.forEach(function (a) {
          var btn = makeEl('button', 'chip resident-chip' + (chosen.indexOf(a.id) >= 0 ? ' is-active' : ''), a.name || a.id);
          btn.type = 'button'; btn.setAttribute('data-resident-avatar', a.id);
          btn.setAttribute('aria-pressed', chosen.indexOf(a.id) >= 0 ? 'true' : 'false');
          els.livingResidents.appendChild(btn);
        });
      }
      if (els.livingResidentsStatus) {
        setText(els.livingResidentsStatus, chosen.length ? ('Aktiv: ' + (chosen.length + 1) + ' Bewohner · vollständig gerendert werden je nach Gerät bis zu 2, weitere als vereinfachte Präsenz, sofern im Raum.').replace('bis zu 2', 'bis zu 2 (mobil) / 3 (Desktop)') : 'Nur der Hauptavatar ist aktiv.');
      }
    }
    if (els.livingCompanions) {
      var comps = State.living.companions || [];
      var compSig = settings.visualAvatar + '|' + State.living.companion + '|' + comps.map(function (c) { return [c.id, c.phase_label, c.shared ? 1 : 0].join(':'); }).join('|');
      if (els.livingCompanions.dataset.sig !== compSig) {
        els.livingCompanions.dataset.sig = compSig;
        els.livingCompanions.innerHTML = '';
        comps.forEach(function (c) {
          var chip = makeEl('span', 'living-companion' + (c.id === settings.visualAvatar ? ' is-active' : '') + (c.shared ? ' is-shared' : ''));
          chip.setAttribute('data-living-avatar', c.id);
          chip.textContent = (c.name || c.id) + ' · ' + (c.phase_label || c.phase || '');
          els.livingCompanions.appendChild(chip);
        });
      }
    }
    try { renderQuickBar(); } catch (e) {}
  }
  function livingSetMode(mode) {
    if (['manual', 'living', 'paused'].indexOf(mode) < 0) return;
    var prev = State.living.mode;
    State.living.mode = mode;
    State.living.modeWanted = mode;
    State.living.modeHoldUntil = Date.now() + 6000;
    if (mode !== 'living') {
      stopLivingNatural();
      livingMusicStop();
      if (mode === 'manual' && State.living.activeAction && State.living.activeAction.source === 'living') {
        stopCurrentActivity();
        State.living.activeAction = null;
        State.living.current = null;
      }
    } else if (prev !== 'living') {
      State.living.manualHoldUntil = 0;
      startLivingNatural();
    }
    renderLivingUI();
    updateStatusPill();
    var sent = livingSend({ mode: mode, avatar: settings.visualAvatar });
    if (sent && typeof sent.then === 'function') {
      sent.then(function (ok) {
        if (!ok) { State.living.modeWanted = ''; State.living.modeHoldUntil = 0; refreshLivingState(); }
      });
    }
  }
  function livingSetMusic(enabled) {
    var mode = State.living.mode || 'manual';
    if (enabled && mode !== 'living') {
      State.living.mode = 'living';
      State.living.manualHoldUntil = 0;
      renderLivingUI();
      livingSend({ mode: 'living', music: true, avatar: settings.visualAvatar });
    } else {
      State.living.music = !!enabled;
      if (!enabled) livingMusicStop();
      renderLivingUI();
      livingSend({ music: !!enabled, avatar: settings.visualAvatar });
    }
  }
  function livingNoteManual(activity) {
    if (State.living.mode !== 'living') return;
    State.living.manualHoldUntil = Math.max(State.living.manualHoldUntil, Date.now() + livingResumeMs());
    stopLivingNatural();
    livingMusicStop();
    if (wsOpen() && State.ready) sockSend({ type: 'living_manual', activity: activity || '' });
    renderLivingBar();
    if (State.ui.controlOpen && State.ui.controlTab === 'mode') renderLivingUI();
  }
  function livingNoteInteraction() {
    if (State.living.mode !== 'living') return;
    // Keep the current activity in memory; the server pauses autonomous changes
    // briefly and the client resumes the interrupted activity after the turn.
    stopLivingNatural();
    livingMusicStop();
    if (wsOpen() && State.ready) sockSend({ type: 'living_interaction' });
    renderLivingBar();
  }
  function resumeLivingAfterTurn() {
    if (State.living.mode !== 'living' || State.isPrivate || document.hidden) return;
    if (Date.now() < State.living.manualHoldUntil) return;
    if (!jannikPortrait || !jannikPortrait.active || !jannikPortrait.director || jannikPortrait.epoch === undefined) return;
    var cur = State.living.current;
    if (!cur || !cur.id) return;
    var move = activityOptions().find(function (a) { return a.id === cur.id && !a.private; });
    if (!move) return;
    var now = avatarDirectorClock();
    var act = jannikPortrait.director.action;
    if (act && act.until > now) return;
    var remaining = 6;
    if (cur.ends_at) remaining = Math.max(1, Math.min(20, Number(cur.ends_at) - Date.now() / 1000));
    jannikPortrait.director.play({ id: move.id, clip: move.clip || move.id, duration: remaining,
      scene: cur.scene || move.scene, effect: cur.effect || move.effect }, now);
    startLivingNatural();
    renderLivingUI();
  }
  function stopLivingNatural() {
    if (State.living.naturalTimer) { clearTimeout(State.living.naturalTimer); State.living.naturalTimer = 0; }
    if (jannikPortrait && typeof jannikPortrait.setLiving === 'function') jannikPortrait.setLiving(false);
  }
  function livingVariantPick() {
    var vars = State.living.activeVariants || [];
    if (vars.length < 2) return null;
    var curId = State.living.variantCurrentId || (State.living.current && State.living.current.id) || '';
    var idx = -1;
    for (var i = 0; i < vars.length; i++) if (vars[i] && vars[i].id === curId) { idx = i; break; }
    for (var step = 1; step <= vars.length; step++) {
      var cand = vars[(idx + 1 + step + vars.length * 2) % vars.length];
      if (!cand || !cand.id || cand.id === curId) continue;
      var full = activityOptions().find(function (a) { return a.id === cand.id; });
      if (full && (full.private || full.incompatible)) continue;
      return cand;
    }
    return null;
  }
  function maybeAdvanceLivingVariant(now, act) {
    if (State.living.mode !== 'living' || State.living.music) return false;
    if (State.living.pair || !State.living.current || State.living.current.shared) return false;
    if (Date.now() < State.living.manualHoldUntil) return false;
    if (State.sessionState !== 'idle' || isTurnActive()) return false;
    if (!act || !act.until || act.until <= now) return false;
    var curRec = State.living.current || null;
    if (curRec && curRec.ends_at && Date.now() / 1000 > Number(curRec.ends_at) - 0.25) return false;
    var vars = State.living.activeVariants || [];
    if (vars.length < 2) return false;
    var clipObj = jannikPortrait.action && jannikPortrait.action.getClip ? jannikPortrait.action.getClip() : null;
    var clipDur = clipObj && clipObj.duration ? clipObj.duration : 0;
    var time = jannikPortrait.action ? Number(jannikPortrait.action.time || 0) : 0;
    var last = State.living.variantLastTime;
    if (last != null && clipDur > 0 && time + 0.12 < last) {
      var next = livingVariantPick();
      if (next) {
        var cur = State.living.current;
        var effect = next.effect != null && next.effect !== '' ? next.effect : (cur.effect || '');
        if (cur.effect !== effect) {
          cur.effect = effect; sceneEffectMode = effect;
          if (jannikPortrait.setSceneEffect) jannikPortrait.setSceneEffect(effect);
        }
        var remaining = Math.max(2, Math.min(120, (Number(cur.ends_at) || (Date.now() / 1000 + 20)) - Date.now() / 1000));
        jannikPortrait.director.play({
          id: next.id, clip: next.clip || next.id, duration: remaining,
          scene: cur.scene || next.scene || activeScene, effect: effect, pairId: '', placement: '', role: 'act', variant: true
        }, now);
        State.living.variantCurrentId = next.id;
        State.living.variantName = next.name || next.id;
        State.living.variantClip = next.clip || next.id;
        State.living.variantSwitches = (State.living.variantSwitches || 0) + 1;
        cur.variant_id = next.id; cur.variant_name = next.name || next.id; cur.variant_clip = next.clip || next.id;
        State.living.variantLastTime = null;
        diag('living_variant', { session: State.living.variantSession || '', id: next.id, clip: next.clip || next.id,
          from: cur.id, scene: cur.scene, effect: effect, switches: State.living.variantSwitches }, false);
        renderLivingUI();
        return true;
      }
    }
    State.living.variantLastTime = time;
    return false;
  }
  function startLivingNatural() {
    stopLivingNatural();
    if (State.living.mode !== 'living') return;
    if (jannikPortrait && typeof jannikPortrait.setLiving === 'function') {
      var prof = State.living.profile || {};
      jannikPortrait.setLiving(true, { phase: State.living.phase, energy: Number(prof.energy) || 0.6, bpm: State.living.bpm || 104 });
    }
    function schedule() {
      if (State.living.mode !== 'living') { State.living.naturalTimer = 0; return; }
      State.living.naturalTimer = setTimeout(naturalTick, 900 + Math.random() * 700);
    }
    function naturalTick() {
      State.living.naturalTimer = 0;
      if (State.living.mode !== 'living' || document.hidden) { schedule(); return; }
      if (!jannikPortrait || !jannikPortrait.active || !jannikPortrait.director || jannikPortrait.epoch === undefined) { schedule(); return; }
      var now = avatarDirectorClock();
      var act = jannikPortrait.director.action;
      if (act && act.until > now) {
        // Within one long session, cycle to a compatible clip at the loop boundary.
        maybeAdvanceLivingVariant(now, act);
        schedule(); return;
      }
      if (State.living.manualHoldUntil > Date.now()) { schedule(); return; }
      if (Math.random() < 0.55) {
        var phase = State.living.phase || 'leisure';
        var ids = phase === 'wakeup' ? ['stretch', 'gaze', 'blink'] :
          (phase === 'relaxation' || phase === 'sleep' || phase === 'wind_down' ? ['gaze', 'breath', 'think'] :
            (phase === 'leisure' || phase === 'music' ? ['laugh', 'greet', 'stretch', 'gaze'] : ['gaze', 'think', 'stretch']));
        var gid = ids[Math.floor(Math.random() * ids.length)];
        var g = activityOptions().find(function (a) { return a.id === gid && !a.private; });
        if (g) {
          var dur = Math.min(3.2, Math.max(1.2, Number(g.duration) || 2.5));
          jannikPortrait.director.play({ id: g.id, clip: g.clip || g.id, duration: dur, scene: activeScene, effect: sceneEffectMode }, now);
          diag('living_natural', { gesture: g.id, phase: phase }, false);
        }
      }
      schedule();
    }
    schedule();
  }
  function livingMusicStop() {
    if (State.living.musicTimer) { clearInterval(State.living.musicTimer); State.living.musicTimer = 0; }
    try {
      if (State.living.musicGain) { State.living.musicGain.gain.setValueAtTime(0, State.living.musicCtx.currentTime); }
    } catch (e) {}
  }
  function livingMusicStart(bpm, energy) {
    if (State.living.musicTimer) return;
    try {
      var Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return;
      if (!State.living.musicCtx) State.living.musicCtx = new Ctx();
      var ctx = State.living.musicCtx;
      if (ctx.state === 'suspended' && ctx.resume) { try { ctx.resume(); } catch (e) {} }
      if (!State.living.musicGain) {
        State.living.musicGain = ctx.createGain();
        State.living.musicGain.connect(ctx.destination);
      }
      try { State.living.musicGain.gain.cancelScheduledValues(ctx.currentTime); State.living.musicGain.gain.setValueAtTime(0.055, ctx.currentTime); } catch (e) {}
      var beat = 0;
      var tempo = Math.max(60, Math.min(180, Number(bpm) || 104));
      var loud = Math.max(0.3, Math.min(1, Number(energy) || 0.65));
      function hit(freq, start, dur, vol) {
        var osc = ctx.createOscillator();
        var gain = ctx.createGain();
        osc.type = freq < 180 ? 'sine' : 'triangle';
        osc.frequency.setValueAtTime(freq, start);
        if (freq < 180) osc.frequency.exponentialRampToValueAtTime(Math.max(40, freq * 0.45), start + dur);
        gain.gain.setValueAtTime(0.0001, start);
        gain.gain.exponentialRampToValueAtTime(Math.max(0.0002, vol), start + 0.012);
        gain.gain.exponentialRampToValueAtTime(0.0001, start + dur);
        osc.connect(gain); gain.connect(State.living.musicGain);
        osc.start(start); osc.stop(start + dur + 0.03);
      }
      function step() {
        try {
          if (!State.living.musicTimer) return;
          var t = ctx.currentTime + 0.03;
          var stepMs = 60000 / tempo / 2;
          if (beat % 4 === 0) hit(82, t, 0.16, 0.42 * loud);
          if (beat % 4 === 2) hit(62, t, 0.12, 0.28 * loud);
          if (beat % 2 === 1) hit(880, t, 0.035, 0.10 * loud);
          if (beat % 8 === 5) hit(440, t, 0.09, 0.08 * loud);
          beat++;
        } catch (e) {}
      }
      State.living.musicTimer = setInterval(step, Math.max(120, 60000 / tempo / 2));
      step();
    } catch (e) { logErr('living music', e); }
  }
  function applyLivingPayload(msg, fromReady) {
    if (!msg || typeof msg !== 'object') return;
    if (msg.config) {
      State.living.config = msg.config; State.living.loaded = true;
      if (Array.isArray(msg.config.companions)) State.living.residentsConfig = msg.config.companions.slice(0, 6);
      else if (State.living.companion) State.living.residentsConfig = [State.living.companion];
    }
    if (State.living.pendingSave) { if (els.livingSaveStatus) setText(els.livingSaveStatus, State.living.pendingSave); State.living.pendingSave = ''; }
    if (msg.mode && ['manual', 'living', 'paused'].indexOf(msg.mode) >= 0) {
      var nowMode = Date.now();
      if (State.living.modeWanted && msg.mode === State.living.modeWanted) {
        State.living.mode = msg.mode;
        State.living.modeWanted = ''; State.living.modeHoldUntil = 0;
      } else if (!(State.living.modeHoldUntil && nowMode < State.living.modeHoldUntil)) {
        State.living.mode = msg.mode;
      }
    }
    if (typeof msg.music === 'boolean') State.living.music = msg.music;
    if (typeof msg.phase === 'string') State.living.phase = msg.phase;
    if (typeof msg.phase_label === 'string') State.living.phaseLabel = msg.phase_label;
    if (msg.block) State.living.block = msg.block;
    if (msg.next !== undefined) State.living.next = msg.next;
    if (msg.current !== undefined) State.living.current = msg.current;
    if (Array.isArray(msg.plan)) State.living.plan = msg.plan;
    if (Array.isArray(msg.playlist)) State.living.playlist = msg.playlist;
    if (Array.isArray(msg.music_playlist)) State.living.musicPlaylist = msg.music_playlist;
    if (typeof msg.companion === 'string') State.living.companion = msg.companion;
    if (Array.isArray(msg.companions)) State.living.companions = msg.companions;
    if (Array.isArray(msg.residents)) {
      State.living.residentsCurrent = msg.residents;
      applyServerResidentPlans(msg.residents);
    }
    if (msg.ha && typeof msg.ha === 'object') { State.living.ha = msg.ha; try { applyWorldDayLight(true); } catch (e) {} }
    if (msg.profile && typeof msg.profile === 'object') State.living.profile = msg.profile;
    if (typeof msg.updated_at === 'number') State.living.updatedAt = msg.updated_at;
    if (typeof msg.seq === 'number') State.living.lastActionSeq = Math.max(State.living.lastActionSeq, msg.seq);
    if (typeof msg.bpm === 'number') State.living.bpm = msg.bpm;
    if (msg.apartment) applyServerApartmentState(msg.apartment);
    if (State.living.mode !== 'living') {
      stopLivingNatural();
      livingMusicStop();
      if (State.living.mode === 'manual' && State.living.activeAction && State.living.activeAction.source === 'living') {
        stopCurrentActivity();
        State.living.activeAction = null;
        State.living.current = null;
      }
    } else if (State.living.music) {
      livingMusicStart(State.living.bpm, (State.living.profile || {}).energy);
    }
    renderLivingUI();
    updateStatusPill();
  }
  function activityClientReady(clip, allowMissing) {
    var c = jannikPortrait;
    if (!c || !c.active || c.epoch === undefined) return false;
    if (!c.loadedAvatar) return false;
    if (!c.anims) return false;
    if (!c.clipMap) return false;
    if (clip && !c.clipMap[clip]) {
      // Anims may still be building the retargeted clip map right after load;
      // after a short grace period let the normal missing-clip error surface.
      return !!allowMissing;
    }
    return true;
  }
  function schedulePendingFlush() {
    if (State._pendingFlushTimer) return;
    var started = Date.now();
    State._pendingFlushTimer = setInterval(function () {
      var now = Date.now();
      var tooOld = now - started > 16000;
      var allowMissing = now - started > 4000;
      if (State.pendingLivingMsg) {
        var lm = State.pendingLivingMsg;
        if (activityClientReady(lm.clip || lm.id, allowMissing)) {
          State.pendingLivingMsg = null;
          try { onLivingAction(Object.assign({}, lm, { __fromQueue: true })); } catch (e) { logErr('pending living', e); }
        } else if (tooOld) {
          State.pendingLivingMsg = null;
          if (State.living.current && State.living.current.id === lm.id) { State.living.current = null; renderLivingUI(); }
        }
      }
      if (State.pendingManualActivity) {
        var pm = State.pendingManualActivity;
        if (activityClientReady(pm.move.clip || pm.move.id, allowMissing)) {
          State.pendingManualActivity = null;
          try { startGalleryActivity(pm.move, Object.assign({}, pm.opts, { __fromQueue: true })); } catch (e) { logErr('pending manual', e); }
        } else if (tooOld) {
          State.pendingManualActivity = null;
        }
      }
      if (!State.pendingLivingMsg && !State.pendingManualActivity) { clearInterval(State._pendingFlushTimer); State._pendingFlushTimer = 0; }
    }, 200);
  }
  function startGalleryActivity(move, opts) {
    opts = opts || {};
    if (!move || (move.private && !State.isPrivate)) {
      if (!opts.silent) showToast('Diese Bewegung ist gerade nicht verfügbar.');
      return false;
    }
    if (move.incompatible) {
      if (!opts.silent) showToast('Nicht ausführbar: ' + (move.incompatible_reason || 'Clip technisch inkompatibel'), { ms: 3600 });
      return false;
    }
    var targetAvatar = opts.targetAvatar || settings.visualAvatar;
    var targetSceneHint = (typeof opts.scene === 'string' && opts.scene) ? opts.scene : (move.scene || '');
    var requiredOutfit = requiredOutfitForActivity(move);
    if (requiredOutfit && !requiredOutfitAllowed(targetAvatar, requiredOutfit, isBaseOnlyScene(targetSceneHint))) {
      if (!opts.silent) showToast('Diese Aktivität benötigt das NUDE-Modell (nur im Privatmodus verfügbar).', { ms: 3600 });
      return false;
    }
    if (!jannikPortrait || !jannikPortrait.active || jannikPortrait.epoch === undefined || !activityClientReady(move.clip || move.id, false)) {
      if (effectiveMode() === 'server') {
        if (!opts.silent) showToast('Für Aktivitäten bitte Auto oder Lokal als Wiedergabe wählen.');
        return false;
      }
      if (!jannikPortrait || !jannikPortrait.active) {
        if (!opts.silent) showToast('Das 3D-Livebild ist noch nicht bereit.');
        return false;
      }
      // iPhone/Safari: model/animation loading can take several seconds. Keep the
      // requested activity and start it as soon as the clip map is ready instead
      // of dropping it and leaving the avatar standing in idle.
      if (!opts.__fromQueue) {
        State.pendingManualActivity = { move: move, opts: Object.assign({}, opts, { startAt: undefined }), at: Date.now() };
        schedulePendingFlush();
        if (!opts.silent) showToast('Aktivität startet, sobald das 3D-Modell bereit ist …', { ms: 1800 });
        return true;
      }
      return false;
    }
    var source = opts.source || 'manual';
    if (source !== 'living') stopDuoAudio('activity');
    if (source !== 'living' && !opts.noPair && companionActive() && !opts.pairHandled &&
        State.living.pairIndex && State.living.pairIndex[move.id]) {
      var scenePref = move.scene || activeScene;
      var pairCands = State.living.pairIndex[move.id].map(pairById).filter(function (p) {
        if (!p || !pairOutfitsCompatible(p)) return false;
        if (move.private && !p.private) return false;
        if (!move.private && p.private) return false;
        return true;
      }).sort(function (a, b) {
        return (a.scene === scenePref ? 0 : 1) - (b.scene === scenePref ? 0 : 1);
      });
      if (pairCands.length) {
        var chosenPair = pairCands.find(function (p) { return p.roles.a.activity === move.id; }) || pairCands[0];
        var swapPair = chosenPair.roles.a.activity !== move.id;
        return playPairActivity(chosenPair, { swap: swapPair, source: 'manual', emotion: opts.emotion, primaryOutfit: opts.outfit });
      }
    }
    if (source === 'living') {
      if (State.living.mode !== 'living' || move.private) return false;
      if (Date.now() < State.living.manualHoldUntil) return false;
    } else {
      livingNoteManual(move.id);
    }
    if (source === 'living') {
      State.living.activeVariants = Array.isArray(opts.variants) ? opts.variants.slice(0, 8) : [];
      State.living.variantCurrentId = move.id;
      State.living.variantLastTime = null;
      State.living.variantSession = opts.sessionGroup || ((move.prop_binding && move.prop_binding.session_group) || '');
      State.living.variantName = move.name || '';
      State.living.variantClip = move.clip || move.id;
    } else {
      State.living.activeVariants = [];
      State.living.variantCurrentId = '';
      State.living.variantLastTime = null;
      State.living.variantSession = '';
    }
    var scene = typeof opts.scene === 'string' && opts.scene ? opts.scene : (move.scene || '');
    var effect = opts.effect !== undefined ? opts.effect : (move.effect || '');
    if (apartmentWorldEnabled() && !opts.__worldArrived && !State.world.skipTravel && targetAvatar === settings.visualAvatar) {
      var walkScene = scene || sceneForRoom(State.world.actors.primary.room || 'living');
      var walkPlan = worldPlanManual('primary', walkScene, move.id, move.clip || move.id);
      if (walkPlan) {
        worldTravelActors({ primary: walkPlan }, move, function () {
          startGalleryActivity(move, Object.assign({}, opts, { __worldArrived: true }));
        });
        return true;
      }
    }
    if (apartmentWorldEnabled() && opts.__worldArrived) {
      State.world.actors.primary.activity = move.id; State.world.actors.primary.activity_name = move.name || move.id;
      State.world.actors.primary.room = roomForScene(scene || activeScene); State.world.actors.primary.target_room = State.world.actors.primary.room;
      State.world.actors.primary.status = 'activity'; State.world.actors.primary.target_activity = move.id;
      State.world.actors.primary.outfit = outfitForAvatar(settings.visualAvatar);
      State.world.actors.primary.mood = opts.emotion || '';
      State.world.focusRoom = State.world.actors.primary.room;
      renderWorldPanel(); syncApartmentServerState();
    }
    var moveWithScene = Object.assign({}, move, { scene: scene, effect: effect });
    applyActivityEffect(moveWithScene);
    if (opts.outfit && (opts.outfit === 'alltag' || opts.outfit === 'sport') && !isBaseModelOnlyArea() && !isBaseOnlyScene(scene)) {
      // Automatic playback outfit only – never overwrite an explicit manual choice.
      State.autoOutfits[targetAvatar] = opts.outfit;
    }
    var holdMs = opts.holdMs ? Math.max(300, Number(opts.holdMs)) : 0;
    var dur = holdMs ? holdMs / 1000 : Math.max(0.1, Number(move.duration) || 6);
    var reqArea = (scene === 'sauna' || activeScene === 'sauna') ? 'sauna' : '';
    if (!opts.preserveRequired) {
      clearRequiredOutfits([targetAvatar]);
      if (requiredOutfit) {
        var reqSpec = {};
        reqSpec[targetAvatar] = { outfit: requiredOutfit, activityId: move.id };
        if (!beginRequiredOutfits(reqSpec, dur * 1000, { activityId: move.id, area: reqArea })) {
          if (!opts.silent) showToast('NUDE-Modell ist für diesen Avatar nicht verfügbar.', { ms: 3600 });
          return false;
        }
      }
    } else if (requiredOutfit && !(State.requiredOutfits && State.requiredOutfits[targetAvatar])) {
      var reqSpec2 = {};
      reqSpec2[targetAvatar] = { outfit: requiredOutfit, activityId: move.id };
      if (!beginRequiredOutfits(reqSpec2, dur * 1000, { activityId: move.id, area: reqArea })) return false;
    }
    // Wait until a required/changed outfit model is actually visible before the
    // activity starts (e.g. WC/shower base model, sauna basis, NUDE private looks).
    if (opts.waitForOutfit !== false && targetAvatar === settings.visualAvatar && jannikPortrait) {
      var desiredCloth = outfitForAvatar(targetAvatar);
      var clothReady = !jannikPortrait._loadingNow && jannikPortrait.loadedOutfit === desiredCloth && jannikPortrait.outfit === desiredCloth;
      if (!clothReady) {
        opts.__clothWait = (opts.__clothWait || 0) + 1;
        if (opts.__clothWait <= 70) {
          opts.__worldArrived = true;
          setTimeout(function () { try { startGalleryActivity(move, opts); } catch (e) {} }, 180);
          return true;
        }
      }
    }
    var startAt = (opts.startAt !== undefined && opts.startAt !== null) ? Number(opts.startAt) : avatarClientClock();
    var dirStartAt = startAt - ((jannikPortrait.epoch || 0));
    jannikPortrait.director.play({ id: move.id, clip: move.clip || move.id, duration: dur, scene: scene, effect: effect,
      pairId: opts.pairId || '', placement: opts.placement || '', role: 'act' }, dirStartAt);
    if (jannikPortrait.director.action) {
      jannikPortrait.director.action.startedAt = startAt;
      if (opts.pairId) jannikPortrait.director.action.pairId = opts.pairId;
    }
    State.ui.lastActivityId = move.id;
    syncClientContext();
    if (opts.emotion) applyEmotion(opts.emotion);
    if (source === 'living') {
      State.living.activeAction = { id: move.id, source: 'living', until: Date.now() + dur * 1000 };
      State.living.manualHoldUntil = 0;
      if (opts.music) livingMusicStart(opts.bpm || State.living.bpm, (State.living.profile || {}).energy);
      else livingMusicStop();
      startLivingNatural();
    } else {
      if (State.living.mode === 'living') {
        State.living.current = { id: move.id, clip: move.clip || move.id, name: move.name, scene: scene, effect: effect,
          outfit: opts.outfit || '', phase: State.living.phase, phase_label: 'Manuell', shared: false, shared_with: '', music: false, source: 'manual' };
        renderLivingUI();
      }
      if (opts.toast !== false) showToast(move.name, { ms: 1700 });
    }
    renderControl();
    return true;
  }
  function onLivingAction(msg) {
    if (!msg || typeof msg !== 'object' || !msg.id) return;
    // Persistent additional residents are part of every living action, even
    // when the action arrived during startup / before apartment routing or
    // was queued for clip readiness.  Apply them before any early return.
    if (Array.isArray(msg.residents)) applyServerResidentPlansNow(msg.residents);
    if (State.living.mode !== 'living') return;
    if (Date.now() < State.living.manualHoldUntil) return;
    if (State.rec || State.transcribing || isTurnActive() || State.sessionState === 'thinking' || State.sessionState === 'speaking') return;
    if (apartmentWorldEnabled() && !msg.__worldArrived && !State.world.skipTravel) {
      if (worldHandleLiving(msg)) return;
    }
    if (!msg.__fromQueue && !activityClientReady(msg.clip || msg.id, false)) {
      State.pendingLivingMsg = Object.assign({}, msg, { __worldArrived: true });
      schedulePendingFlush();
      return;
    }
    var comp = (msg.companion && typeof msg.companion === 'object') ? msg.companion : null;
    if (msg.primary_unchanged) {
      if (comp && companionActive() && jannikPortrait) {
        var chold = Math.max(0.5, Number(comp.hold_s) || Number(comp.duration) || 8);
        var cStart0 = avatarClientClock();
        var compAct = activityById(comp.id);
        if (compAct && compAct.incompatible) { renderLivingUI(); return; }
        var compReq = (compAct && requiredOutfitForActivity(compAct)) || comp.required_outfit || '';
        if (compReq) {
          var compSceneNow = (comp && comp.scene) || msg.scene || activeScene;
          if (!requiredOutfitAllowed(companionAvatar(), compReq, isBaseOnlyScene(compSceneNow))) return;
          clearRequiredOutfits([companionAvatar()]);
          var compMap = {}; compMap[companionAvatar()] = { outfit: compReq, activityId: comp.id, pairId: comp.pair_id || '' };
          if (!beginRequiredOutfits(compMap, chold * 1000, { area: compSceneNow === 'sauna' ? 'sauna' : '' })) return;
        }
        jannikPortrait.setCompanionAction({
          clip: comp.clip, activityId: comp.id, name: comp.activity_name || comp.name || comp.id,
          role: comp.role || 'act', duration: chold, placement: comp.placement || 'parallel',
          gaze: comp.gaze !== false, pairId: comp.pair_id || '', scene: comp.scene || activeScene,
          emotion: comp.emotion || '', tuning: comp.tuning || null,
          startedAt: (isFinite(cStart0) && cStart0 > 0) ? cStart0 : undefined,
          startAt: (isFinite(cStart0) && cStart0 > 0) ? cStart0 : undefined
        });
        if (apartmentWorldEnabled() && typeof jannikPortrait.setApartmentActorRoom === 'function') {
          var cRoom = roomForScene(comp.scene || activeScene);
          State.world.actors.companion.room = cRoom; State.world.actors.companion.target_room = cRoom;
          State.world.actors.companion.activity = comp.id; State.world.actors.companion.activity_name = comp.activity_name || comp.name || comp.id;
          State.world.actors.companion.status = 'activity'; State.world.actors.companion.outfit = comp.outfit || '';
          State.world.actors.companion.shared_with = comp.shared ? settings.visualAvatar : '';
          jannikPortrait.setApartmentActorRoom('companion', cRoom, comp.scene || sceneForRoom(cRoom));
          renderWorldPanel();
        }
        State.living.companionCurrent = comp;
        State.living.pair = comp.pair_id || '';
        State.living.lastActionSeq = Math.max(State.living.lastActionSeq, Number(msg.seq) || 0);
        if (comp.activity_name) showToast('Companion: ' + comp.activity_name, { ms: 1600 });
        renderLivingUI();
        updateStatusPill();
        if (apartmentWorldEnabled()) syncApartmentServerState();
      }
      return;
    }
    var move = activityOptions().find(function (m) { return m.id === msg.id; });
    if (!move && msg.id === 'wc_use') {
      move = { id: 'wc_use', clip: msg.clip || 'seated', name: msg.name || 'Toilette benutzen',
        duration: Number(msg.duration) || 8, scene: 'bathroom', effect: msg.effect || 'care',
        category: 'bad', private: false, required_outfit: msg.required_outfit || 'basis' };
    }
    if (!move || move.private || move.incompatible) return;
    State.living.current = {
      id: msg.id, clip: msg.clip, name: msg.name || move.name, scene: msg.scene, effect: msg.effect,
      outfit: msg.outfit, phase: msg.phase, phase_label: msg.phase_label, started_at: msg.started_at,
      ends_at: msg.ends_at, shared: !!msg.shared, shared_with: msg.shared_with || '', music: !!msg.music,
      bpm: msg.bpm, source: msg.source || 'living', seq: msg.seq, pair_id: msg.pair_id || '',
      variants: Array.isArray(msg.variants) ? msg.variants.slice(0, 8) : [],
      session_group: msg.session_group || ''
    };
    State.living.variantSwitches = 0;
    State.living.companionCurrent = comp;
    State.living.pair = (comp && comp.pair_id) || msg.pair_id || '';
    State.living.phase = msg.phase || State.living.phase;
    State.living.phaseLabel = msg.phase_label || State.living.phaseLabel;
    State.living.music = !!msg.music;
    if (msg.bpm) State.living.bpm = msg.bpm;
    if (msg.ha && typeof msg.ha === 'object') { State.living.ha = msg.ha; try { applyWorldDayLight(true); } catch (e) {} }
    if (typeof msg.seq === 'number') State.living.lastActionSeq = Math.max(State.living.lastActionSeq, msg.seq);
    var holdSec = Math.max(0.5, Number(msg.hold_s) || Number(msg.duration) || 8);
    var primaryOutfit = livingDesiredOutfit(settings.visualAvatar, msg.outfit);
    var compAct = comp ? activityById(comp.id) : null;
    if (comp && compAct && compAct.incompatible) return;
    var syncLocal = (jannikPortrait && jannikPortrait.epoch !== undefined) ? avatarClientClock() : 0;
    var pairId = (comp && comp.pair_id) || msg.pair_id || '';
    var reqMap = {};
    var pReq = requiredOutfitForActivity(move) || msg.required_outfit || '';
    if (pReq) reqMap[settings.visualAvatar] = { outfit: normalizeOutfitId(pReq), activityId: move.id, pairId: pairId };
    var cReq = comp ? ((compAct && requiredOutfitForActivity(compAct)) || comp.required_outfit || '') : '';
    if (comp && cReq) reqMap[companionAvatar()] = { outfit: normalizeOutfitId(cReq), activityId: comp.id, pairId: pairId };
    var rids = Object.keys(reqMap);
    var actionScene = msg.scene || (msg.effect && sceneEffectScenes()[msg.effect]) || activeScene;
    var actionBaseArea = isBaseOnlyScene(actionScene);
    for (var rq = 0; rq < rids.length; rq++) {
      if (!requiredOutfitAllowed(rids[rq], reqMap[rids[rq]].outfit, actionBaseArea)) {
        renderLivingUI(); return;
      }
    }
    clearRequiredOutfits(Object.keys(State.requiredOutfits || {}));
    if (comp) applyLivingOutfits(msg.outfit, comp.outfit || '', actionScene);
    else applyLivingOutfits(msg.outfit, '', actionScene);
    if (rids.length && !beginRequiredOutfits(reqMap, holdSec * 1000, { pairId: pairId, area: actionScene === 'sauna' ? 'sauna' : '' })) {
      renderLivingUI(); return;
    }
    var ok = startGalleryActivity(move, {
      source: 'living', scene: msg.scene, effect: msg.effect, outfit: primaryOutfit,
      holdMs: holdSec * 1000, emotion: msg.emotion, music: !!msg.music, bpm: msg.bpm,
      silent: true, toast: false, noPair: true, startAt: syncLocal,
      pairId: pairId, placement: (comp && comp.placement) || msg.placement || '', preserveRequired: true,
      variants: msg.variants || [], sessionGroup: msg.session_group || ''
    });
    if (ok && comp && companionActive() && jannikPortrait) {
      if (apartmentWorldEnabled() && typeof jannikPortrait.setApartmentActorRoom === 'function') {
        var cRoom2 = roomForScene(comp.scene || msg.scene || activeScene);
        jannikPortrait.setApartmentActorRoom('companion', cRoom2, comp.scene || msg.scene || activeScene);
        State.world.actors.companion.room = cRoom2; State.world.actors.companion.target_room = cRoom2;
        State.world.actors.companion.activity = comp.id; State.world.actors.companion.activity_name = comp.activity_name || comp.name || comp.id;
        State.world.actors.companion.status = 'activity'; State.world.actors.companion.outfit = comp.outfit || '';
        State.world.actors.companion.shared_with = (comp.shared || pairId) ? settings.visualAvatar : '';
        State.world.actors.companion.pair_id = pairId || '';
      }
      var compHold = Math.max(0.5, Number(comp.hold_s) || holdSec);
      // Server timestamps are Unix time; align the companion to the client clock
      // using the relative offset to the primary start (usually 0 for synced pairs).
      var cStart = syncLocal;
      if (comp.started_at != null && msg.started_at != null) {
        var offC = Number(comp.started_at) - Number(msg.started_at);
        if (isFinite(offC)) cStart = syncLocal + Math.max(-5, Math.min(5, offC));
      }
      jannikPortrait.setCompanionAction({
        clip: comp.clip, activityId: comp.id, name: comp.activity_name || comp.name || comp.id,
        role: comp.role || 'act', duration: compHold, placement: comp.placement || 'parallel',
        gaze: comp.gaze !== false, pairId: pairId, scene: comp.scene || msg.scene || activeScene,
        emotion: comp.emotion || '', tuning: comp.tuning || null,
        startedAt: cStart, startAt: cStart
      });
      if (pairId) {
        jannikPortrait._pairSync = { pairId: pairId, startedAt: syncLocal, companionStartedAt: syncLocal,
          duration: holdSec, primaryClip: move.clip || move.id, companionClip: comp.clip,
          placement: comp.placement || 'parallel', swap: false };
      } else {
        jannikPortrait._pairSync = null;
      }
      if (comp.pair_id) {
        showToast('Gemeinsam mit ' + (comp.name || comp.avatar) + ': ' + (move.name || move.id), { kind: 'ok', ms: 2200 });
      }
      diag('living_action', { id: msg.id, phase: msg.phase, scene: msg.scene, effect: msg.effect,
        shared: !!msg.shared, companion: comp.avatar, companion_clip: comp.clip, pair_id: comp.pair_id || '' }, false);
    } else if (ok && jannikPortrait) {
      jannikPortrait.setCompanionAction(null);
      diag('living_action', { id: msg.id, phase: msg.phase, scene: msg.scene, effect: msg.effect, shared: !!msg.shared }, false);
    }
    renderLivingUI();
    updateStatusPill();
    if (apartmentWorldEnabled()) syncApartmentServerState();
  }
  function livingSaveSettings() {
    var plText = els.livingPlaylist ? els.livingPlaylist.value : '';
    var mplText = els.livingMusicPlaylist ? els.livingMusicPlaylist.value : '';
    var schedText = els.livingSchedule ? String(els.livingSchedule.value || '').trim() : '';
    var payload = {
      avatar: settings.visualAvatar,
      playlist: livingResolveActivityList(plText, false),
      music_playlist: livingResolveActivityList(mplText, true),
      companion: els.livingCompanion ? els.livingCompanion.value : (State.living.companion || ''),
      companions: (function () {
        var picked = [];
        if (els.livingResidents) Array.prototype.forEach.call(els.livingResidents.querySelectorAll('[data-resident-avatar].is-active'), function (b) {
          var a = b.getAttribute('data-resident-avatar'); if (a && picked.indexOf(a) < 0) picked.push(a);
        });
        if (els.livingCompanion && els.livingCompanion.value && picked.indexOf(els.livingCompanion.value) < 0) picked.unshift(els.livingCompanion.value);
        return picked;
      })()
    };
    if (schedText) {
      try {
        var parsed = JSON.parse(schedText);
        if (!Array.isArray(parsed)) throw new Error('Liste erwartet');
        payload.schedule = parsed;
      } catch (e) {
        setText(els.livingSaveStatus, 'Tagesplan ist kein gültiges JSON.');
        showToast('Tagesplan ist kein gültiges JSON.', { ms: 3200 });
        return;
      }
    } else {
      payload.schedule = [];
    }
    if (els.livingSaveStatus) setText(els.livingSaveStatus, 'Speichere …');
    livingSend(payload, { ok: 'Living-Einstellungen gespeichert.' });
  }
  function renderProactive() {
    var sw = document.getElementById('proactiveSwitch');
    if (sw) sw.setAttribute('aria-checked', State.proactive.enabled ? 'true' : 'false');
    var iv = document.getElementById('proactiveInterval');
    if (iv && document.activeElement !== iv) iv.value = State.proactive.interval_s == null ? 180 : State.proactive.interval_s;
    var prefs = State.preferences || {};
    [['prefLikes', 'likes'], ['prefDislikes', 'dislikes'], ['prefNotes', 'notes']].forEach(function (pair) {
      var el = document.getElementById(pair[0]);
      if (el && document.activeElement !== el) el.value = prefs[pair[1]] || '';
    });
    var sc = document.getElementById('avatarSceneSelect'); if (sc && document.activeElement !== sc) sc.value = activeScene;
    var sh = document.getElementById('avatarShowerSelect'); if (sh && document.activeElement !== sh) sh.value = showerMode;
  }
  function apiPost(url, method, payload) {
    return fetch(url, { method: method || 'POST', headers: authHeaders({ 'Content-Type': 'application/json' }), credentials: 'same-origin', body: JSON.stringify(payload || {}) })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); });
  }
  function saveProactive(patch) {
    if (!hasAuth()) return Promise.resolve(false);
    var payload = Object.assign({ enabled: !!State.proactive.enabled, interval_s: Number(State.proactive.interval_s) || 180 }, patch || {});
    return apiPost('/api/client/proactive', 'POST', payload).then(function (d) {
      if (d && d.proactive) State.proactive = Object.assign({}, State.proactive, d.proactive);
      renderProactive();
      setText(document.getElementById('proactiveStatus'), State.proactive.enabled ? ('Aktiv: etwa alle ' + State.proactive.interval_s + ' s im Leerlauf.') : 'Deaktiviert.');
      return true;
    }).catch(function () { setText(document.getElementById('proactiveStatus'), 'Speichern fehlgeschlagen.'); return false; });
  }
  function savePreferences() {
    if (!hasAuth()) return;
    var prefs = {
      likes: (document.getElementById('prefLikes') || {}).value || '',
      dislikes: (document.getElementById('prefDislikes') || {}).value || '',
      notes: (document.getElementById('prefNotes') || {}).value || ''
    };
    apiPost('/api/client/preferences', 'PUT', prefs).then(function (d) {
      if (d && d.preferences) State.preferences = d.preferences;
      renderProactive();
      setText(document.getElementById('proactiveStatus'), 'Vorlieben gespeichert – sie fließen in Antworten und spontane Sätze ein.');
      showToast('Vorlieben gespeichert.', { kind: 'ok' });
    }).catch(function () { setText(document.getElementById('proactiveStatus'), 'Vorlieben konnten nicht gespeichert werden.'); });
  }
  function loadPreferences() {
    if (!hasAuth()) return;
    fetch('/api/client/preferences', { headers: authHeaders(), credentials: 'same-origin', cache: 'no-store' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) { if (d && d.preferences) { State.preferences = d.preferences; renderProactive(); } })
      .catch(function () {});
  }

  function sceneCommand(text) {
    var low = String(text || '').toLowerCase();
    if (!jannikPortrait || typeof jannikPortrait.setScene !== 'function' || !jannikPortrait.active) return false;
    if (/penthouse|wohnzimmer|wohnbereich/.test(low)) { set3DScene('living'); showToast('Wohnbereich'); return true; }
    if (/\bsofa\b|setz dich|entspann dich/.test(low)) { if (galleryAction('movement', 'seated') !== false) { showToast('Sofa'); return true; } return false; }
    if (/schlafzimmer|\bbett\b|schlaf/.test(low)) { if (galleryAction('movement', 'reclined') !== false) { showToast('Schlafzimmer'); return true; } return false; }
    if (/badezimmer|waschraum|\bbad\b|im bad/.test(low)) { set3DScene('bathroom'); showToast('Badezimmer'); return true; }
    if (/fitnessstudio|fitness|training|trainier|workout/.test(low)) { if (galleryAction('movement', 'calisthenics_flow') !== false) { showToast('Fitnessstudio'); return true; } return false; }
    if (/studio|standard/.test(low)) { set3DScene('studio'); showToast('Studio'); return true; }
    if (/virtueller zylinder|zylinder an|zylinder ein/.test(low)) { virtualCylinderOn = true; applyCylinder(); renderGalleryControls(); showToast('Virtueller Zylinder an'); return true; }
    if (/zylinder aus|normale ansicht|zylinder ausblenden/.test(low)) { virtualCylinderOn = false; applyCylinder(); renderGalleryControls(); showToast('Normale Ansicht'); return true; }
    var m = /spontan[^0-9]*([0-9]+)/.exec(low);
    if (m) {
      var sec = Number(m[1]);
      if (typeof jannikPortrait.setAutoFrequency === 'function') jannikPortrait.setAutoFrequency(sec);
      if (sec >= 10) { State.proactive.interval_s = sec; State.proactive.enabled = true; saveProactive({ enabled: true, interval_s: sec }); }
      showToast('Spontane Interaktion alle ' + m[1] + ' s');
      return true;
    }
    if (/eigenst(ä|ae)ndig.*(an)?sprechen|melde dich|sag selbst.*was/.test(low)) {
      State.proactive.enabled = true; saveProactive({ enabled: true });
      showToast('Eigenständiges Ansprechen aktiviert');
      return true;
    }
    return false;
  }

  function showerCommand(text) {
    var low = String(text || '').toLowerCase();
    if (!jannikPortrait || typeof jannikPortrait.startShower !== 'function' || !jannikPortrait.active) return false;
    if (/(geh|gehe|ab in die|unter die) (dusche|duschen)|dusche an|starte.*dusch/.test(low)) { set3DShower('run'); showToast('Dusche an'); return true; }
    if (/haare wasch|wasch.*haare|haare.*waschen/.test(low)) { set3DShower('hair'); showToast('Haare waschen'); return true; }
    if (/einseif/.test(low)) { set3DShower('soap'); showToast('Einseifen'); return true; }
    if (/absp(ü|ue)l|abdusch|abspuel/.test(low)) { set3DShower('rinse'); showToast('Abspülen'); return true; }
    if (/komm aus der dusche|dusche aus|beende.*dusch|dusche beenden/.test(low)) { set3DShower(''); showToast('Dusche aus'); return true; }
    return false;
  }

  function sendUserText(text, source, image) {
    text = String(text || '').trim();
    State.voice.pendingWakeCommand = null;
    if (!text && !image) return false;
    if (!wsOpen() || !State.ready) { showToast('Keine Verbindung zu Mateo – bitte warte einen Moment.'); return false; }
    livingNoteInteraction();
    // Explicit animation/avatar/outfit commands win over scene shortcuts (e.g. "Setz dich in den Schneidersitz").
    if (!image && window.AvatarGalleryCommand) {
      var local = window.AvatarGalleryCommand(text, galleryOptions('avatars'), movementOptions(), activityOptions(), !!State.isPrivate, isBaseModelOnlyArea());
      if (local && (local.key === 'avatar' || local.key === 'private' || local.key === 'movement' || galleryActiveAvatar())) {
        if (galleryAction(local.key, local.value) !== false) return true;
      }
    }
    if (!image && sceneCommand(text)) return true;
    if (!image && showerCommand(text)) { State.sessionState = State.sessionState || 'idle'; return true; }
    if (State.rec) stopRecording(false);
    stopDuoAudio('user');
    if (State.turn && State.turn.active) stopPlaybackLocal();
    State.sessionState = 'thinking';
    State.captions.assistant = '';
    var shown = image ? ('📷 ' + (text || 'Bild gesendet')) : text;
    setUserCaption(shown);
    renderCaptions();
    pushMessage('user', text || '[Bild gesendet]', nowSec());
    var payload = { type: 'user_text', text: text, source: source || 'text', persp: State.persp.current || 'face' };
    if (image) payload.image = image;
    if (jannikPortrait && jannikPortrait.active && jannikPortrait.epoch !== undefined) {
      jannikPortrait.director.request(text, avatarDirectorClock(), activityOptions(), !!State.isPrivate);
    }
    sockSend(payload);
    enterActiveForUser('user_' + (source || 'text'));
    updateAll();
    return true;
  }

  function spanishPractice() {
    if (!wsOpen() || !State.ready) { showToast('Keine Verbindung zu Mateo – bitte warte einen Moment.'); return; }
    if (State.rec) stopRecording(false);
    if (State.turn && State.turn.active) stopPlaybackLocal();
    State.sessionState = 'thinking';
    State.asrLang = 'es'; State.asrLangUntil = nowMs() + 120000;
    sockSend({ type: 'spanish_practice', persp: State.persp.current || 'face' });
    enterActiveForUser('spanish');
    updateAll();
  }

  function interruptNow() {
    if (State.rec) { stopRecording(true); return; }
    sockSend({ type: 'interrupt' });
    stopPlaybackLocal();
    State.sessionState = 'idle';
    transientStatus('Gestoppt', 1400, false);
    afterInterruptSettled();
    updateAll();
  }

  /* =====================================================================
   * 13. Rendering / UI-Aktualisierung
   * ===================================================================== */
  /* VAD lauscht gerade sichtbar (nicht während Mateo denkt/spricht oder eine Aufnahme läuft) */
  function vadIdleListening() {
    return vadListeningNow() && State.sessionState === 'idle' && !isTurnActive() && !assistantAudible() && !State.transcribing && !State.rec;
  }

  function voiceMeterActive() {
    if (State.voice.mode === 'passive') return canSendWake();
    if (State.voice.mode === 'active') return !!State.rec || vadIdleListening();
    return false;
  }

  function computeStatus() {
    if (!hasAuth()) {
      if (State.authPending) return { text: 'Verbinde…', tone: 'warm', meter: false };
      return { text: 'Nicht gekoppelt', tone: 'off', meter: false };
    }
    if (State.ws === 'offline') return { text: 'Offline', tone: 'err', meter: false };
    if (State.ws === 'connecting') return { text: 'Verbinde…', tone: 'warm', meter: false };
    if (State.ws === 'reconnecting') return { text: 'Verbinde…', tone: 'warm', meter: false };
    if (State.ws !== 'online' || !State.ready) return { text: 'Verbinde…', tone: 'warm', meter: false };
    if (State.voice.override && nowMs() < State.voice.overrideUntil) return { text: State.voice.override, tone: 'live', meter: voiceMeterActive() };
    var meter = voiceMeterActive();
    if (State.rec) return { text: 'Ich höre dich', tone: 'rec', meter: true };
    if (State.transcribing) return { text: 'Verstehe …', tone: 'warm', meter: false };
    if (State.sessionState === 'speaking' || State.playback.videoPlaying || assistantAudible()) return { text: (State.personality.name || 'Mateo') + ' spricht', tone: 'warm', meter: false };
    if (State.sessionState === 'thinking' || (State.turn && State.turn.active)) return { text: (State.personality.name || 'Mateo') + ' denkt nach …', tone: 'warm', meter: false };
    var mode = State.voice.mode;
    if (mode === 'work') return { text: 'Arbeitsmodus', tone: 'off', meter: false };
    if (mode === 'passive') return { text: 'Bereit · sag ' + wakeWordLabel(), tone: meter ? 'live' : 'warm', meter: meter };
    if (mode === 'active') {
      if (vadIdleListening()) return { text: 'Ich höre zu', tone: 'live', meter: true };
      if (State.mic.acquiring) return { text: 'Mikrofon wird vorbereitet …', tone: 'warm', meter: false };
      if (!audioCtx || audioCtx.state !== 'running') return { text: 'Ton pausiert – tippen zum Fortsetzen', tone: 'err', meter: false };
      if (!State.mic.processor || !State.mic.stream) return { text: 'Mikrofon nicht bereit – tippen', tone: 'err', meter: false };
      if (State.mic.mutedSince && nowMs() - State.mic.mutedSince > 800) return { text: 'Mikrofon stumm – tippen', tone: 'err', meter: false };
      if (document.hidden) return { text: 'Pausiert', tone: 'idle', meter: false };
      return { text: 'Ich höre zu', tone: 'warm', meter: false };
    }
    if (State.living.mode === 'living') return { text: (State.living.music ? 'Musikmodus' : 'Living Mode') + (State.living.phaseLabel ? ' · ' + State.living.phaseLabel : ''), tone: 'live', meter: false };
    if (State.living.mode === 'paused') return { text: 'Living Mode pausiert', tone: 'idle', meter: false };
    if (!settings.micEnabled) return { text: 'Mikrofon aus', tone: 'off', meter: false };
    if (!settings.handsFree) return { text: 'Freisprechen aus · Mikrofon auf Tippen', tone: 'off', meter: false };
    return { text: 'Tippe zum Sprechen', tone: 'warm', meter: false };
  }

  function updateStatusPill() {
    if (!els.statusPill) return;
    var st = computeStatus();
    setText(els.statusText, st.text);
    setAttr(els.statusPill, 'data-tone', st.tone);
    toggleClass(els.statusPill, 'meter-on', !!st.meter);
    var aria = 'Status: ' + st.text + (st.meter ? ' · Hört zu: ' + (State.personality.name || 'Mateo') : '');
    setAttr(els.statusPill, 'aria-label', aria);
    setAttr(els.statusPill, 'title', aria + ' – tippen für Einstellungen');
  }

  function updateMicUI() {
    if (!els.btnMic) return;
    var rec = !!State.rec;
    show(els.micIconRec, rec);
    show(els.micIconIdle, !rec);
    show(els.micSpinner, !!State.transcribing);
    toggleClass(els.btnMic, 'recording', rec);
    toggleClass(els.btnMic, 'transcribing', !!State.transcribing);
    var wakeArmed = !!settings.handsFree && State.voice.mode === 'passive' && !!State.mic.processor && State.wake.enabled && settings.wakeAuto && !settings.workMode && settings.micEnabled && State.unlocked;
    toggleClass(els.btnMic, 'wake-armed', wakeArmed && !rec);
    toggleClass(els.btnMic, 'listening', State.voice.mode === 'active' && !rec && vadIdleListening());
    setAttr(els.btnMic, 'aria-pressed', rec ? 'true' : 'false');
    var label = rec ? 'Aufnahme beenden und senden' : (State.transcribing ? 'Sprache wird verarbeitet' : (wakeArmed ? 'Mikrofon – aktiv, reagiert auf ' + wakeWordLabel() : 'Mikrofon – zum Sprechen tippen'));
    setAttr(els.btnMic, 'aria-label', label);
    setAttr(els.btnMic, 'title', label);
  }

  function updateVoiceMeter() {
    var bars = State.meterBars;
    if (!bars || !bars.length) return;
    if (!voiceMeterActive() && !State.rec) return;
    var t = perfSec();
    var lvl = clamp(State.mic.level * 7.5, 0.06, 1);
    for (var i = 0; i < bars.length; i++) {
      var wave = 0.55 + 0.45 * Math.abs(Math.sin(t * (5.0 + i * 1.9) + i * 1.4));
      var sc = clamp(0.16 + lvl * wave, 0.12, 1);
      bars[i].style.transform = 'scaleY(' + sc.toFixed(2) + ')';
    }
    if (State.rec) {
      var ring = els.btnMic;
      if (ring) ring.style.setProperty('--lvl', clamp(State.mic.level * 6, 0, 1).toFixed(2));
    }
  }
  function updateStageMeter() { updateVoiceMeter(); }

  function updateControls() {
    if (!els.controls) return;
    var online = wsOpen() && State.ready;
    var busyTurn = isTurnActive() || State.sessionState === 'thinking' || State.sessionState === 'speaking' || State.playback.videoPlaying;
    show(els.btnInterrupt, busyTurn && !State.rec);
    if (els.btnSpanish) els.btnSpanish.disabled = !online;
    if (els.btnChat) els.btnChat.disabled = false;
  }

  function updateCaptionsVisibility() {
    if (!els.captions) return;
    var showCard = !!settings.captions && !!(State.captions.user || State.captions.assistant);
    show(els.captions, showCard);
    var userOn = !!State.captions.user;
    var assistantOn = !!State.captions.assistant;
    setAttr(els.captions, 'data-both', (userOn && assistantOn) ? '1' : '0');
    setAttr(els.captions, 'data-user', userOn ? '1' : '0');
    setAttr(els.captions, 'data-assistant', assistantOn ? '1' : '0');
    var dim = (State.sessionState === 'speaking' || State.playback.videoPlaying || assistantAudible()) ? '1' : '0';
    setAttr(els.captions, 'data-user-dim', dim);
  }

  function renderCaptions() {
    if (!els.captions) return;
    setText(els.capUser, State.captions.user ? ('Du: ' + State.captions.user) : '');
    setText(els.capAssistant, State.captions.assistant || '');
    updateCaptionsVisibility();
  }

  function renderLesson() {
    if (!els.lessonChip) return;
    var L = State.lesson;
    if (!L || !L.item) { show(els.lessonChip, false); return; }
    var it = L.item;
    var text = '';
    if (L.mode === 'practice') {
      text = 'Spanisch üben: ' + (it.german || it.spanish || '');
    } else {
      text = 'Spanisch: ' + (it.spanish || it.german || '');
    }
    if (L.mode === 'practice' && it.german && it.spanish) els.lessonChip.setAttribute('title', 'Gesucht: ' + it.spanish);
    else if (it.example_de) els.lessonChip.setAttribute('title', it.example_de + (it.example_es ? ' · ' + it.example_es : ''));
    setText(els.lessonText, text);
    show(els.lessonChip, true);
  }

  function renderEmotion() {
    if (!els.emotionChip) return;
    var e = State.emotion;
    if (!e) { show(els.emotionChip, false); return; }
    setText(els.emotionEmoji, e.emoji || '');
    setText(els.emotionLabel, e.label || e.id || '');
    show(els.emotionChip, true);
  }

  function modeLabel(m) {
    if (m === 'client') return 'Lokal';
    if (m === 'server') return 'Server-Video';
    return 'Automatisch';
  }
  function modeShort(m) {
    if (m === 'client') return 'Lokal';
    if (m === 'server') return 'Video';
    return 'Auto';
  }
  function perspLabel(p) {
    if (p === 'upper') return 'Oberkörper';
    if (p === 'seated') return 'Sitzend';
    if (p === 'standing') return 'Ganzkörper stehend';
    if (p === 'leaning') return 'Lässig';
    if (p === 'side') return 'Seitlich';
    if (p === 'shirtless') return 'Oberkörperfrei';
    if (p === 'relaxed') return 'Entspannt';
    if (p === 'boxers') return 'Boxershorts';
    if (p === 'swim') return 'Badehose';
    if (p === 'sleep') return 'Schlafbekleidung';
    if (p === 'artistic') return 'Aktstudie';
    if (p === 'face') return 'Gesicht & Schultern';
    return 'Automatisch';
  }

  function applySmartInfo(s) {
    if (!s || typeof s !== 'object') return;
    State.server.smart = s;
    updateEngineChip();
    renderSettingsStatus();
  }

  function updateEngineChip() {
    if (!els.engineChip) return;
    var s = State.server.smart;
    if (!s || !State.ready) { show(els.engineChip, false); return; }
    var configuredSmart = s.mode === 'smart' || s.fallback_reason === 'cooldown' || s.fallback_reason === 'consent_required' || s.fallback_reason === 'api_key_missing' || s.fallback_reason === 'consent_endpoint_mismatch';
    var text = s.active ? 'MATEO SMART' : (s.configured_mode === 'smart' || configuredSmart ? 'SMART → LOKAL' : 'MATEO LOCAL');
    if (s.active) text = 'MATEO SMART';
    setText(els.engineChip, text);
    show(els.engineChip, true);
    var title = s.active
      ? ('MATEO SMART aktiv · GroqCloud · ' + (s.model || 'GPT-OSS') + ' · Anfragen heute: ' + (s.requests_today != null ? s.requests_today : 0) + (s.requests_remaining != null ? ' · Kontingent übrig: ' + s.requests_remaining : ''))
      : ('MATEO LOCAL aktiv (Ollama + lokale Spracherkennung)' + (s.reason_text ? ' · ' + s.reason_text : ''));
    setAttr(els.engineChip, 'title', title);
    setAttr(els.engineChip, 'aria-label', title);
  }

  function updateModeChip() {
    if (!els.modeChip) return;
    var eff = effectiveMode();
    var m = State.server.mode || '';
    var text = modeShort(m || eff);
    if (settings.outputMode === 'auto' && !m) text = 'Auto';
    setText(els.modeChip, text);
    show(els.modeChip, !!State.ready);
    var title = 'Wiedergabe: ' + (m ? modeLabel(m) : 'Auto') + ' · Einstellung: ' + modeLabel(settings.outputMode);
    setAttr(els.modeChip, 'title', title);
    setAttr(els.modeChip, 'aria-label', title);
  }

  function updateBrand() {
    setText(els.brandName, State.personality.name || 'Mateo');
  }

  function updateAll() {
    var wasJannik = jannikVisible;
    syncJannik();
    if (wasJannik && !jannikVisible) updateStageView();
    updateBrand();
    updateStatusPill();
    updateMicUI();
    updateControls();
    updateModeChip();
    updateEngineChip();
    renderNotifStatus();
    renderSettings();
    try { renderQuickBar(); } catch (e) {}
    renderLivingBar();
    if (State.ui.controlOpen && State.ui.controlTab === 'mode') renderLivingUI();
  }

  /* ---- Profile/Wake-Chips im Settings-Sheet ---- */
  function renderProfiles() {
    if (!els.profileChips) return;
    var list = State.profiles.length ? State.profiles : [{ id: 'marco', name: 'Marco' }, { id: 'niels', name: 'Niels' }];
    var sig = list.map(function (p) { return p.id + '=' + p.name; }).join('|');
    if (els.profileChips.getAttribute('data-sig') !== sig) {
      els.profileChips.setAttribute('data-sig', sig);
      els.profileChips.innerHTML = '';
      list.forEach(function (p) {
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'profile-chip';
        b.setAttribute('data-profile', p.id);
        b.setAttribute('aria-pressed', 'false');
        b.textContent = p.name;
        on(b, 'click', function () { selectProfile(p.id); });
        els.profileChips.appendChild(b);
      });
    }
    var btns = els.profileChips.querySelectorAll('.profile-chip');
    for (var i = 0; i < btns.length; i++) {
      var active = btns[i].getAttribute('data-profile') === State.profile.id;
      btns[i].setAttribute('aria-pressed', active ? 'true' : 'false');
      toggleClass(btns[i], 'is-active', active);
    }
  }

  function renderWakeWords() {
    if (!els.wakeWords) return;
    var words = State.wake.words && State.wake.words.length ? State.wake.words : ['Mateo'];
    var sig = words.join('|') + '|' + State.personality.name;
    if (els.wakeWords.getAttribute('data-sig') !== sig) {
      els.wakeWords.setAttribute('data-sig', sig);
      els.wakeWords.innerHTML = '';
      words.forEach(function (w) {
        var s = document.createElement('span');
        s.className = 'word-chip';
        s.textContent = String(w).charAt(0).toUpperCase() + String(w).slice(1);
        els.wakeWords.appendChild(s);
      });
    }
  }

  function renderSettingsStatus() {
    // Status-Liste
    var conn = State.ws === 'online' && State.ready ? 'Online' : (State.ws === 'offline' ? 'Offline' : 'Verbinde …');
    setText(els.stConn, conn + ' · ' + PLATFORM_NAME + (IS_STANDALONE ? ' (App)' : ''));
    var eff = State.server.mode || effectiveMode();
    setText(els.stMode, modeLabel(eff) + (settings.outputMode === 'auto' ? ' (Auto)' : ' (Einstellung: ' + modeLabel(settings.outputMode) + ')'));
    var st = computeStatus();
    setText(els.stWake, st.text);
    setText(els.stPersp, perspLabel(State.persp.current) + (settings.displayMode === 'auto' ? ' (Auto)' : ''));
    setText(els.stEmotion, State.emotion ? ((State.emotion.emoji || '') + ' ' + (State.emotion.label || State.emotion.id)) : '–');
    setText(els.stLatency, (State.latencyMs != null) ? (Math.round(State.latencyMs) + ' ms') : '–');
    var sm = State.server.smart;
    if (els.stEngine) {
      if (!sm) setText(els.stEngine, '–');
      else if (sm.active) setText(els.stEngine, 'MATEO SMART · ' + (sm.model || 'GroqCloud'));
      else setText(els.stEngine, 'MATEO LOCAL' + (sm.configured_mode === 'smart' && sm.reason_text ? ' (Smart pausiert: ' + sm.reason_text + ')' : ''));
    }
    if (els.stQuota) {
      if (!sm) setText(els.stQuota, '–');
      else if (sm.active) {
        var q = [];
        if (sm.requests_today != null) q.push('heute ' + sm.requests_today + ' Anfragen');
        if (sm.requests_remaining != null) q.push('Tageskontingent übrig ' + sm.requests_remaining);
        if (sm.tokens_remaining != null) q.push('Tokens/Min übrig ' + sm.tokens_remaining);
        setText(els.stQuota, q.length ? q.join(' · ') : 'GroqCloud Free-Tier – Live-Werte nach erster Anfrage');
      } else setText(els.stQuota, 'lokal – kein externes Kontingent');
    }
    setText(els.stDevice, State.deviceName + (State.profile.id ? ' · Profil ' + (State.profile.name || State.profile.id) : ''));

    // Aufnahme-Transparenz
    var notice = '', tone = 'off';
    if (settings.workMode) notice = 'Arbeitsmodus – Mikrofon aus, keine Aufnahme.';
    else if (!settings.micEnabled) notice = 'Mikrofon aus – keine Aufnahme.';
    else if (!settings.handsFree) notice = State.rec ? 'Manuelle Aufnahme läuft – Freisprechen aus.' : 'Freisprechen aus – Mikrofon nur bei manueller Aufnahme.';
    else if (!State.wake.enabled) notice = 'Namenserkennung ist auf deinem Server deaktiviert.';
    else if (!State.unlocked) { notice = 'Noch nicht gestartet – tippe auf „Gespräch starten“.'; tone = 'idle'; }
    else if (State.voice.mode === 'passive') {
      if (canSendWake()) { notice = 'Aufnahme aktiv – ' + State.personality.name + ' hört auf seinen Namen.'; tone = 'live'; }
      else if (document.hidden) { notice = 'Pausiert, während die App im Hintergrund ist.'; tone = 'idle'; }
      else if (!wsOpen() || !State.ready) { notice = 'Pausiert – keine Serververbindung.'; tone = 'idle'; }
      else if (State.wakeCooldownUntil > nowMs()) { notice = 'Kurze Pause – Aufnahme startet gleich wieder.'; tone = 'idle'; }
      else if (State.mic.acquiring) { notice = 'Mikrofon wird vorbereitet …'; tone = 'idle'; }
      else if (!State.mic.processor) { notice = 'Mikrofon pausiert – tippe auf „Gespräch starten“ oder ins Mikrofon.'; tone = 'idle'; }
      else { notice = 'Bereit – Aufnahme startet automatisch.'; tone = 'idle'; }
    } else if (State.voice.mode === 'active') {
      if (State.rec) { notice = 'Aufnahme läuft – deine Sprache wird aufgenommen.'; tone = 'live'; }
      else if (vadIdleListening()) { notice = 'Gespräch aktiv – ' + State.personality.name + ' hört zu.'; tone = 'live'; }
      else if (sessionBusy()) { notice = 'Gespräch aktiv – Antwort läuft, danach hört ' + State.personality.name + ' wieder zu.'; tone = 'idle'; }
      else { notice = 'Gespräch aktiv.'; tone = 'idle'; }
    } else { notice = 'Mikrofon bereit – keine Aufnahme.'; tone = 'idle'; }
    setText(els.wakeNotice, notice);
    if (els.wakeNoticeDot) setAttr(els.wakeNoticeDot, 'data-tone', tone);
    setText(els.wakeHint, !settings.handsFree
      ? 'Freisprechen ist aus: keine automatische Mikrofonaufnahme, keine Namenserkennung und keine automatische Spracherkennung. Aufnahme nur über den Mikrofonknopf.'
      : ('Die lokale Namenserkennung läuft auf deinem ' + State.personality.name + '-Server. In Safari muss die Seite aktiv bleiben; bei gesperrtem iPhone pausiert die Erkennung.'));

    // Aufnahme-Transparenz im Chat-Untertitel
    setText(els.chatSub, State.isPrivate ? 'Privatmodus aktiv – nichts wird gespeichert.' : 'Text & Sprache teilen sich denselben Verlauf.');
  }

  var SCENE_3D_OPTIONS = [
    { id: 'studio', name: 'Studio', sub: 'Schlichter Podest' },
    { id: 'living', name: 'Wohnbereich', sub: 'Panoramafenster & Warmlicht' },
    { id: 'sofa', name: 'Sofa', sub: 'Gemütliche Sitzecke' },
    { id: 'bedroom', name: 'Schlafzimmer', sub: 'Bett & Nachtlicht' },
    { id: 'fitness', name: 'Fitnessstudio', sub: 'Hanteln, Geräte & Rubber Floor' },
    { id: 'bathroom', name: 'Badezimmer', sub: 'Mosaik, Dusche & Badewanne' },
    { id: 'kitchen', name: 'Küche & Essbereich', sub: 'Insel, Herd, Spüle & Esstisch' },
    { id: 'study', name: 'Arbeitszimmer', sub: 'Schreibtisch, Monitor & Bücherregal' },
    { id: 'sauna', name: 'Sauna & Wellness', sub: 'Holzsauna, Aufguss & zwei Wellnessliegen' }
  ];
  var SHOWER_MODES_UI = [
    { id: '', name: 'Aus' }, { id: 'run', name: 'Duschen' }, { id: 'hair', name: 'Haare waschen' },
    { id: 'soap', name: 'Einseifen' }, { id: 'rinse', name: 'Abspülen' }
  ];
  var VIEW_MODES_UI = [{ id: 'full', name: 'Ganzkörper' }, { id: 'portrait', name: 'Porträt' }];

  function makeEl(tag, className, text) {
    var e = document.createElement(tag);
    if (className) e.className = className;
    if (text != null) e.textContent = text;
    return e;
  }

  function populateSelect(id, entries, value) {
    var select = document.getElementById(id);
    if (!select) return;
    var signature = JSON.stringify(entries);
    if (select.dataset.options !== signature) {
      select.replaceChildren();
      entries.forEach(function (entry) {
        var option = document.createElement('option');
        option.value = entry.id; option.textContent = entry.name;
        select.appendChild(option);
      });
      select.dataset.options = signature;
    }
    select.value = value;
  }

  function renderGalleryControls() {
    var options = visualAvatarOptions();
    populateSelect('visualAvatar', options, options.some(function (a) { return a.id === settings.visualAvatar; }) ?
      settings.visualAvatar : 'mateo');
    renderControl();
  }

  function avatarDisplayName(avatarId) {
    var found = visualAvatarOptions().find(function (a) { return a.id === avatarId; });
    return found ? found.name : (avatarId || 'Avatar');
  }
  function renderCompanionSelector() {
    if (!els.livingCompanion) return;
    var sel = els.livingCompanion;
    var avatars = galleryOptions('avatars').filter(function (a) { return a.id !== settings.visualAvatar; });
    var helper = createCompanionSelect;
    helper(sel, avatars);
    if (els.companionRemove) show(els.companionRemove, !!companionAvatar());
  }
  function createCompanionSelect(sel, avatars) {
    var sig = settings.visualAvatar + '|' + State.living.companion + '|' + avatars.map(function (a) { return a.id + ':' + a.name; }).join(',');
    if (sel.dataset.sig !== sig) {
      sel.dataset.sig = sig;
      sel.innerHTML = '';
      var none = makeEl('option', null, 'Kein zweiter Avatar'); none.value = ''; sel.appendChild(none);
      avatars.forEach(function (a) {
        var opt = makeEl('option', null, a.name); opt.value = a.id; sel.appendChild(opt);
      });
      sel.value = State.living.companion || '';
    }
  }
  function renderPresentAvatars() {
    var host = els.presentAvatars;
    if (!host) return;
    var comp = companionAvatar();
    var sig = settings.visualAvatar + '|' + comp + '|' + avatarDisplayName(settings.visualAvatar) + '|' + avatarDisplayName(comp);
    if (host.dataset.sig === sig) return;
    host.dataset.sig = sig;
    host.innerHTML = '';
    var main = makeEl('span', 'present-chip is-primary');
    main.setAttribute('data-avatar-role', 'primary');
    main.appendChild(makeEl('span', 'present-role', 'Hauptavatar'));
    main.appendChild(makeEl('strong', null, avatarDisplayName(settings.visualAvatar)));
    host.appendChild(main);
    if (comp) {
      var second = makeEl('span', 'present-chip is-companion');
      second.setAttribute('data-avatar-role', 'companion');
      second.appendChild(makeEl('span', 'present-role', 'Zweiter Avatar'));
      second.appendChild(makeEl('strong', null, avatarDisplayName(comp)));
      host.appendChild(second);
    } else {
      var hint = makeEl('span', 'present-chip is-empty', 'Allein im Raum');
      host.appendChild(hint);
    }
  }
  function renderOutfitHost(avatarId, host, nameEl, statusEl, roleLabel) {
    if (!host) return;
    var is3D = !!galleryActiveAvatar();
    var list = is3D ? outfitOptionsForAvatar(avatarId) : [];
    var current = is3D ? outfitForAvatar(avatarId) : '';
    var reqLock = State.requiredOutfits && State.requiredOutfits[avatarId];
    var bathOnly = isBathroomBaseOnly();
    var saunaArea = isSaunaArea();
    var baseOnly = bathOnly || saunaArea;
    if (nameEl) setText(nameEl, (roleLabel ? roleLabel + ' · ' : '') + avatarDisplayName(avatarId) + ' · Outfit');
    if (statusEl) setText(statusEl, is3D ? ('Aktiv: ' + outfitLabelFor(avatarId, current) +
      (saunaArea ? ' · Sauna-Basismodell (gesamter Bereich)' : (bathOnly ? ' · Badezimmer-Basismodell' : '')) +
      (reqLock ? (reqLock.outfit === 'basis' ? ' · Basismodell aktiv' : ' · NUDE-Pflicht aktiv (gesperrt bis Aktivitätsende)') : '')) : 'Kein 3D-Avatar gewählt');
    var sig = avatarId + '|' + settings.visualAvatar + '|' + State.isPrivate + '|' + current + '|' + is3D + '|' + JSON.stringify(list) + '|' + bathOnly + '|' + saunaArea + '|' + effectiveMode() + '|' + JSON.stringify(reqLock || null);
    if (host.dataset.sig === sig) return;
    host.dataset.sig = sig;
    host.innerHTML = '';
    if (!is3D) {
      host.appendChild(makeEl('div', 'control-empty', 'Für 2D Mateo gibt es keine 3D-Looks. Wähle unter „Hauptavatar“ einen 3D-Avatar, um Alltag, Sport, Nude und das Basismodell (im Privatmodus) zu wählen.'));
      return;
    }
    list.forEach(function (look) {
      var locked = !!look.private_only && !State.isPrivate && !(baseOnly && look.id === 'basis');
      var active = look.id === current;
      var btn = makeEl('button', 'pick-card outfit-card' + (active ? ' is-active' : '') + (locked ? ' is-locked' : ''));
      btn.type = 'button';
      btn.setAttribute('data-outfit-id', look.id);
      btn.setAttribute('data-outfit-avatar', avatarId);
      btn.setAttribute('aria-pressed', active ? 'true' : 'false');
      btn.appendChild(makeEl('span', 'pc-title', look.name));
      btn.appendChild(makeEl('span', 'pc-sub', look.bathroom_only ? 'Badezimmer & Dusche · Basismodell' :
        (saunaArea && look.id === 'basis' ? 'Sauna & Wellness · Basismodell' :
        (saunaArea && !locked ? 'Wechsel beendet den Saunaaufenthalt' :
        (locked ? (look.id === 'basis' ? 'Basismodell · nur im Privatmodus' : 'Nur im Privatmodus verfügbar') :
          (look.id === 'nude' ? 'Geschützter Look · Privatmodus aktiv' : (look.id === 'basis' ? 'Ursprüngliches Basismodell · Privat' : (look.id === 'sport' ? 'Sportlicher Look' : 'Alltagslook'))))))));
      var badges = makeEl('span', 'pc-badges');
      if (look.bathroom_only) badges.appendChild(makeEl('span', 'pc-badge', 'Badezimmer'));
      else if (saunaArea && look.id === 'basis') badges.appendChild(makeEl('span', 'pc-badge', active ? 'Sauna-Basis · aktiv' : 'Sauna-Basis'));
      else if (reqLock) badges.appendChild(makeEl('span', 'pc-badge is-lock', reqLock.outfit === 'basis' ? 'Basismodell · aktiv' : (active ? 'NUDE-Pflicht · aktiv' : 'NUDE-Pflicht · Wechsel beendet Aktivität')));
      else if (locked) badges.appendChild(makeEl('span', 'pc-badge is-lock', 'Gesperrt · Privat'));
      else if (active) badges.appendChild(makeEl('span', 'pc-badge', 'Getragen'));
      if (badges.children.length) btn.appendChild(badges);
      on(btn, 'click', function () {
        if (locked) {
          showToast((look.id === 'basis' ? 'Das ursprüngliche Basismodell' : 'Nude') + ' ist nur im ausdrücklich aktivierten Privatmodus verfügbar – aktiviere oben den Privatmodus.', { ms: 4200 });
          return;
        }
        applyAvatarOutfit(avatarId, look.id);
      });
      host.appendChild(btn);
    });
  }
  function applyAvatarOutfit(avatarId, value) {
    if (!avatarId) return false;
    value = normalizeOutfitId(value);
    if (!outfitOptionsForAvatar(avatarId).some(function (o) { return o.id === value; })) {
      showToast('Dieser Look ist für diesen Avatar nicht verfügbar.'); return false;
    }
    var saunaArea = isSaunaArea();
    if (saunaArea && value === 'basis') {
      showToast('Sauna-Basismodell ist für den gesamten Sauna- und Wellnessbereich aktiv.', { kind: 'ok', ms: 2000 });
      renderControl();
      return true;
    }
    if ((value === 'nude' || value === 'basis') && !State.isPrivate && !(value === 'basis' && (isBathroomBaseOnly() || saunaArea))) {
      showToast((value === 'basis' ? 'Das ursprüngliche Basismodell' : 'Nude') + ' ist nur im ausdrücklich aktivierten Privatmodus verfügbar.', { ms: 3600 });
      return false;
    }
    if (isBathroomBaseOnly() && value !== 'basis') {
      showToast('Im Badezimmer und unter der Dusche ist nur das Basismodell (Basis) verfügbar.', { ms: 3600 });
      return false;
    }
    var leftSauna = false;
    if (saunaArea && value !== 'basis') {
      endSaunaStayForOutfit(value);
      leftSauna = true;
    }
    if (State.requiredOutfits && State.requiredOutfits[avatarId]) {
      if (endActivityForRequiredOutfit(avatarId, value)) { renderControl(); return false; }
    }
    if (outfitForAvatar(avatarId) === value && !leftSauna) { renderControl(); return true; }
    setAvatarOutfit(avatarId, value);
    saveSettings();
    // Outfitwechsel lassen eine laufende Aktivität und den zweiten Avatar unangetastet.
    updateStageView();
    renderControl();
    renderLivingUI();
    showToast((leftSauna ? 'Sauna verlassen · Outfit · ' : 'Outfit · ') + avatarDisplayName(avatarId) + ': ' + outfitLabelFor(avatarId, value), { kind: 'ok', ms: leftSauna ? 2600 : 1600 });
    return true;
  }
  /* =====================================================================
   * v73: Vereinfachte Hauptsteuerung (direkte zentrale Bedienung)
   * ===================================================================== */
  var quickActivityOpen = false, quickTarget = 'primary', quickReturnFocus = null;
  function quickEl(id) { return document.getElementById(id); }
  function quickLayout() { return apartmentLayout() || (window.__MATEO_APARTMENT_LAYOUT || null); }
  function quickRoomCurrent() {
    var p = State.world && State.world.actors && State.world.actors.primary;
    if (p && p.room) return p.room;
    return roomForScene(activeScene);
  }
  function quickTravelRoom(roomId) {
    var L = quickLayout();
    if (!L || !L.rooms || !L.rooms[roomId]) return;
    var scene = sceneForRoom(roomId);
    if (!apartmentWorldEnabled()) { set3DScene(scene, false, { silent: true }); renderQuickBar(); return; }
    var cur = quickRoomCurrent();
    if (cur === roomId) {
      set3DScene(scene, false, { silent: true });
      State.world.focusRoom = roomId;
      renderQuickBar();
      return;
    }
    livingNoteManual('');
    var plan = worldPlanManual('primary', scene, '', '', roomId);
    if (!plan) {
      showToast('Dieser Raum ist gerade nicht erreichbar.', { ms: 2400 });
      return;
    }
    showToast('Unterwegs nach ' + ((L.rooms[roomId] || {}).name || roomId) + ' …', { ms: 1600 });
    worldTravelActors({ primary: plan }, null, function () {
      set3DScene(scene, false, { silent: true });
      State.world.focusRoom = roomId;
      applyWorldCameraMode(); applyWorldDayLight(false);
      renderQuickBar(); renderWorldPanel(); syncClientContext();
    });
    renderQuickBar();
  }
  function quickSetOutfit(value) {
    if (!galleryActiveAvatar()) { showToast('Wähle zuerst einen 3D-Avatar.'); renderQuickBar(); return; }
    galleryAction('outfit', value);
    renderQuickBar();
  }
  function renderQuickBar() {
    var bar = quickEl('quickBar'); if (!bar) return;
    var av = quickEl('quickAvatar');
    if (av) {
      var avs = visualAvatarOptions();
      var sigA = JSON.stringify(avs) + '|' + settings.visualAvatar;
      if (av.dataset.sig !== sigA) {
        av.dataset.sig = sigA; av.innerHTML = '';
        avs.forEach(function (a) { var o = document.createElement('option'); o.value = a.id; o.textContent = a.name; av.appendChild(o); });
      }
      if (document.activeElement !== av) av.value = settings.visualAvatar;
    }
    var comp = quickEl('quickCompanion');
    if (comp) {
      var cands = galleryOptions('avatars').filter(function (a) { return a.id !== settings.visualAvatar; });
      var compVal = State.living.companion || '';
      var sigC = settings.visualAvatar + '|' + cands.map(function (a) { return a.id; }).join(',') + '|' + compVal;
      if (comp.dataset.sig !== sigC) {
        comp.dataset.sig = sigC; comp.innerHTML = '';
        var none = document.createElement('option'); none.value = ''; none.textContent = 'Kein Companion (entfernen)'; comp.appendChild(none);
        cands.forEach(function (a) { var o = document.createElement('option'); o.value = a.id; o.textContent = a.name; comp.appendChild(o); });
      }
      if (document.activeElement !== comp) comp.value = compVal;
    }
    var out = quickEl('quickOutfit');
    if (out) {
      var is3D = !!galleryActiveAvatar();
      var list = is3D ? outfitOptionsForAvatar(settings.visualAvatar) : [];
      var curOut = is3D ? outfitForAvatar(settings.visualAvatar) : '';
      var vis = list.filter(function (o) {
        if (o.id === 'basis' && !State.isPrivate && !(isBaseModelOnlyArea() || isSaunaArea())) return false;
        if (o.id === 'nude' && !State.isPrivate) return false;
        return true;
      });
      if (is3D && curOut && !vis.some(function (o) { return o.id === curOut; })) {
        var found = list.find(function (o) { return o.id === curOut; });
        vis = vis.concat([found || { id: curOut, name: outfitLabelFor(settings.visualAvatar, curOut) }]);
      }
      var sigO = settings.visualAvatar + '|' + State.isPrivate + '|' + curOut + '|' + isBathroomBaseOnly() + '|' + isSaunaArea() + '|' + JSON.stringify(vis);
      if (out.dataset.sig !== sigO) {
        out.dataset.sig = sigO; out.innerHTML = '';
        if (!is3D) { var o0 = document.createElement('option'); o0.value = ''; o0.textContent = '2D-Foto'; out.appendChild(o0); }
        else vis.forEach(function (o) {
          var opt = document.createElement('option'); opt.value = o.id;
          var nm = o.name || o.id;
          if (o.id === 'basis') nm = 'Original (Basis)';
          else if (o.id === 'nude') nm = 'Nude';
          else if (o.id === 'alltag') nm = 'Alltag';
          else if (o.id === 'sport') nm = 'Sport';
          opt.textContent = nm; out.appendChild(opt);
        });
      }
      out.disabled = !is3D;
      if (document.activeElement !== out) out.value = is3D ? curOut : '';
    }
    // Companion outfit (per-avatar outfit selection; hidden without a companion)
    var compOutGroup = quickEl('quickCompanionOutfitGroup');
    var compOut = quickEl('quickCompanionOutfit');
    var compId = companionAvatar ? companionAvatar() : '';
    if (compOutGroup) compOutGroup.hidden = !compId;
    if (compOut) {
      if (!compId) {
        compOut.innerHTML = ''; compOut.dataset.sig = ''; compOut.disabled = true;
      } else {
        var cList = outfitOptionsForAvatar(compId);
        var cCur = settings.livingOutfits && settings.livingOutfits[compId] ? settings.livingOutfits[compId] : '';
        var cVis = cList.filter(function (o) {
          if (o.id === 'basis' && !State.isPrivate && !(isApartmentActorInArea(compId, true) || isSaunaArea())) return false;
          if (o.id === 'nude' && !State.isPrivate) return false;
          return true;
        });
        var sigCO = compId + '|' + State.isPrivate + '|' + cCur + '|' + JSON.stringify(cVis.map(function (o) { return o.id; }));
        if (compOut.dataset.sig !== sigCO) {
          compOut.dataset.sig = sigCO; compOut.innerHTML = '';
          var oa = document.createElement('option'); oa.value = ''; oa.textContent = 'Auto (Tagesplan)'; compOut.appendChild(oa);
          cVis.forEach(function (o) {
            var opt = document.createElement('option'); opt.value = o.id;
            var nm = o.name || o.id;
            if (o.id === 'basis') nm = 'Original (Basis)';
            else if (o.id === 'nude') nm = 'Nude';
            else if (o.id === 'alltag') nm = 'Alltag';
            else if (o.id === 'sport') nm = 'Sport';
            opt.textContent = nm; compOut.appendChild(opt);
          });
        }
        compOut.disabled = false;
        if (document.activeElement !== compOut) compOut.value = cCur;
      }
    }
    var langSel = quickEl('quickLanguage');
    if (langSel && document.activeElement !== langSel) langSel.value = settings.language === 'es' ? 'es' : 'de';
    var volSel = quickEl('quickVolume');
    if (volSel && document.activeElement !== volSel) {
      var volNow = Number(settings.volume); if (!isFinite(volNow)) volNow = 100;
      volSel.value = String([0, 25, 50, 75, 100].reduce(function (a, b) { return Math.abs(b - volNow) < Math.abs(a - volNow) ? b : a; }, 100));
    }
    var roomSel = quickEl('quickRoom');
    if (roomSel) {
      var L = quickLayout();
      var rid = quickRoomCurrent();
      var rooms = (L && L.room_order) ? L.room_order : [];
      var sigR = rooms.join(',') + '|' + ((L && L.rooms) ? rooms.map(function (r) { return (L.rooms[r] || {}).name || r; }).join(',') : '');
      if (roomSel.dataset.sig !== sigR) {
        roomSel.dataset.sig = sigR; roomSel.innerHTML = '';
        rooms.forEach(function (r) {
          var opt = document.createElement('option'); opt.value = r;
          opt.textContent = (L.rooms[r] && L.rooms[r].name) || r; roomSel.appendChild(opt);
        });
      }
      if (document.activeElement !== roomSel) roomSel.value = rid;
    }
    var camSel = quickEl('quickCamera');
    if (camSel) {
      var Lc = quickLayout();
      var modes = (Lc && Lc.camera && Lc.camera.modes) || [];
      var curMode = settings.cameraMode || 'auto';
      var sigM = modes.map(function (m) { return m.id + ':' + m.name; }).join(',');
      if (camSel.dataset.sig !== sigM) {
        camSel.dataset.sig = sigM; camSel.innerHTML = '';
        modes.forEach(function (m) { var opt = document.createElement('option'); opt.value = m.id; opt.textContent = m.name; camSel.appendChild(opt); });
      }
      if (document.activeElement !== camSel) camSel.value = curMode;
    }
    var actLabel = quickEl('quickActivityLabel');
    if (actLabel) {
      var curAct = State.ui.lastActivityId ? activityById(State.ui.lastActivityId) : null;
      actLabel.textContent = curAct ? (curAct.name || curAct.id) : 'Aktivität wählen';
    }
    var livingBtn = quickEl('quickLivingBtn');
    if (livingBtn) {
      var on = State.living.mode === 'living';
      livingBtn.setAttribute('aria-pressed', on ? 'true' : 'false');
      livingBtn.setAttribute('aria-label', on ? 'Living Mode ausschalten' : 'Living Mode einschalten');
      var ll = quickEl('quickLivingLabel');
      if (ll) ll.textContent = on ? 'Living' : (State.living.mode === 'paused' ? 'Pausiert' : 'Manuell');
    }
    var pauseBtn = quickEl('quickLivingPauseBtn');
    if (pauseBtn) {
      var paused = State.living.mode === 'paused';
      pauseBtn.setAttribute('aria-pressed', paused ? 'true' : 'false');
      pauseBtn.textContent = paused ? 'Pausiert' : 'Pause';
    }
  }
  function renderQuickActivityList() {
    var host = quickEl('quickActivityList'); if (!host) return;
    var q = String((quickEl('quickActivitySearch') || {}).value || '').trim().toLowerCase();
    var cat = (quickEl('quickActivityCategory') || {}).value || 'all';
    var all = activityOptions().filter(function (a) {
      if (a.private && !State.isPrivate) return false;
      return true;
    });
    var targets = quickEl('quickActivityTargets'), duo = companionActive();
    if (!duo) quickTarget = 'primary';
    var targetSig = [settings.visualAvatar, companionAvatar(), duo].join('|');
    if (targets.dataset.sig !== targetSig) {
      targets.dataset.sig = targetSig;
      targets.replaceChildren();
      var choices = [['primary', avatarDisplayName(settings.visualAvatar)]];
      if (duo) choices.push(['companion', avatarDisplayName(companionAvatar())], ['shared', 'Gemeinsam']);
      choices.forEach(function (item) {
        var label = String(item[1] || '').split(' ')[0];
        if (item[0] !== 'shared' && duo && avatarDisplayName(companionAvatar()).split(' ')[0] === avatarDisplayName(settings.visualAvatar).split(' ')[0]) label = item[1];
        var button = makeEl('button', 'quick-target', label);
        button.title = item[1]; button.setAttribute('aria-label', item[1]);
        button.type = 'button'; button.dataset.who = item[0];
        button.addEventListener('click', function () {
          quickTarget = item[0];
          if (quickTarget === 'shared') loadPairCatalog();
          renderQuickActivityList();
        });
        targets.appendChild(button);
      });
    }
    Array.from(targets.children).forEach(function (item) {
      item.setAttribute('aria-pressed', String(item.dataset.who === quickTarget));
    });
    var byId = Object.create(null);
    all.forEach(function (entry) { byId[entry.id] = entry; });
    var shared = quickTarget === 'shared';
    var cats = galleryOptions('categories');
    var catSel = quickEl('quickActivityCategory');
    if (catSel && !catSel.dataset.sig) {
      catSel.dataset.sig = '1'; catSel.innerHTML = '';
      var oa = document.createElement('option'); oa.value = 'all'; oa.textContent = 'Alle Bereiche'; catSel.appendChild(oa);
      cats.forEach(function (c) { var o = document.createElement('option'); o.value = c.id; o.textContent = c.name; catSel.appendChild(o); });
    }
    var rows = shared ? availablePairsForUI().filter(function (pair) {
      return pairCategoryMatches(pair, cat, byId) && matchQuery(pairSearchText(pair, byId), q);
    }) : all.filter(function (entry) {
      return (!entry.paired || !duo) && (cat === 'all' || entry.category === cat) &&
        matchQuery(activitySearchText(entry), q);
    });
    quickEl('quickActivityCount').textContent = rows.length + (rows.length === 1 ? ' Aktivität' : ' Aktivitäten');
    host.scrollTop = 0;
    var activeRoom = quickTarget === 'companion' && jannikPortrait ? jannikPortrait.compLogicalScene : activeScene;
    var collator = new Intl.Collator('de', {numeric:true});
    function priority(entry) {
      if (entry.incompatible) return 20;
      var score = entry.scene === activeRoom ? 0 : 4;
      if (entry.positive === false || /ablehnung|streit|sturz|collapse|choke/i.test(entry.name + ' ' + entry.id)) score += 9;
      if (entry.section === 'unassigned') score += 8;
      if (entry.prop_binding || entry.category === 'entspannung') score -= 1;
      return score;
    }
    rows.sort(function (a, b) {
      return (q ? 0 : priority(a) - priority(b)) || collator.compare(a.name || a.id, b.name || b.id);
    });
    host.innerHTML = '';
    if (!rows.length) { var e = document.createElement('div'); e.className = 'quick-activity-empty'; e.textContent = 'Keine passenden Aktivitäten.'; host.appendChild(e); return; }
    var frag = document.createDocumentFragment();
    var offset = 0;
    function appendPage() {
      rows.slice(offset, offset + 60).forEach(function (entry) {
      var btn = document.createElement('button'); btn.type = 'button'; btn.className = 'quick-activity-row' + (entry.private ? ' is-private' : '');
      btn.setAttribute('data-quick-activity', entry.id);
      if (entry.incompatible) { btn.disabled = true; }
      var nm = document.createElement('span'); nm.className = 'qa-name'; nm.textContent = entry.name || entry.id; btn.appendChild(nm);
      var meta = [];
      var catFound = cats.find(function (c) { return c.id === entry.category; });
      if (catFound) meta.push(catFound.name);
      if (entry.scene) { var sc = scene3dOptions().find(function (x) { return x.id === entry.scene; }); meta.push(sc ? sc.name : entry.scene); }
      if (entry.required_outfit === 'basis') meta.push('Basismodell');
      if (shared) meta.push(entry.family || 'Gemeinsam');
      if (entry.incompatible) meta.push('Nicht ausführbar');
      var mt = document.createElement('span'); mt.className = 'qa-meta'; mt.textContent = meta.join(' · '); btn.appendChild(mt);
      btn.addEventListener('click', function () {
        if (entry.incompatible) return;
        if (quickTarget !== 'primary' && !companionActive()) { renderQuickActivityList(); return; }
        var ok = shared ? playPairActivity(entry) : quickTarget === 'companion'
          ? playCompanionIndividual(entry) : startGalleryActivity(entry, {source:'manual', toast:true, noPair:true});
        if (ok !== false) closeQuickActivity();
      });
      frag.appendChild(btn);
      });
      offset += 60;
      if (rows.length > offset) {
        var more = makeEl('button', 'quick-more', 'Weitere anzeigen (' + (rows.length - offset) + ')');
        more.type = 'button';
        more.addEventListener('click', function () {
          more.remove(); var first = host.children.length; appendPage();
          if (host.children[first]) host.children[first].focus({preventScroll:true});
        });
        frag.appendChild(more);
      }
      host.appendChild(frag);
    }
    appendPage();
  }
  function openQuickActivity() {
    var m = quickEl('quickActivityModal'); if (!m) return;
    quickReturnFocus = document.activeElement;
    quickTarget = State.ui.activityTarget === 'companion' && companionActive() ? 'companion' : 'primary';
    quickActivityOpen = true;
    m.removeAttribute('hidden'); m.classList.add('is-open'); m.style.pointerEvents = 'auto';
    document.body.classList.add('quick-activity-open');
    renderQuickActivityList();
    quickEl(window.matchMedia('(pointer:coarse)').matches ? 'quickActivityClose' : 'quickActivitySearch').focus({preventScroll:true});
  }
  function closeQuickActivity() {
    var m = quickEl('quickActivityModal'); if (!m) return;
    quickActivityOpen = false;
    m.setAttribute('hidden', ''); m.classList.remove('is-open'); m.style.pointerEvents = '';
    document.body.classList.remove('quick-activity-open');
    if (quickReturnFocus && quickReturnFocus.isConnected) quickReturnFocus.focus({preventScroll:true});
    quickReturnFocus = null;
  }
  function bindQuickBar() {
    var av = quickEl('quickAvatar');
    if (av) av.addEventListener('change', function () { selectVisualAvatar(av.value); renderQuickBar(); });
    var comp = quickEl('quickCompanion');
    if (comp) comp.addEventListener('change', function () { setCompanionAvatar(comp.value || ''); renderQuickBar(); });
    var out = quickEl('quickOutfit');
    if (out) out.addEventListener('change', function () { if (out.value) quickSetOutfit(out.value); });
    var room = quickEl('quickRoom');
    if (room) room.addEventListener('change', function () { quickTravelRoom(room.value); });
    var cam = quickEl('quickCamera');
    if (cam) cam.addEventListener('change', function () {
      settings.cameraMode = cam.value; saveSettings(); applyWorldCameraMode(); renderCameraModes(); renderWorldPanel(); renderQuickBar();
    });
    var living = quickEl('quickLivingBtn');
    if (living) living.addEventListener('click', function () {
      livingSetMode(State.living.mode === 'living' ? 'manual' : 'living');
      renderQuickBar();
    });
    var compOut = quickEl('quickCompanionOutfit');
    if (compOut) compOut.addEventListener('change', function () {
      var cid = companionAvatar ? companionAvatar() : '';
      if (!cid) return;
      applyLivingOutfitChoice(cid, compOut.value || '');
      renderQuickBar();
    });
    var langSel = quickEl('quickLanguage');
    if (langSel) langSel.addEventListener('change', function () {
      var lang = langSel.value === 'es' ? 'es' : 'de';
      settings.language = lang; saveSettings();
      if (wsOpen()) sockSend({ type: 'set_language', language: lang });
      showToast(lang === 'es' ? 'Gesprächssprache: Español' : 'Gesprächssprache: Deutsch', { ms: 1800 });
      renderQuickBar(); renderAudioPanel();
    });
    var volSel = quickEl('quickVolume');
    if (volSel) volSel.addEventListener('change', function () {
      var v = Math.max(0, Math.min(100, Number(volSel.value) || 0));
      settings.volume = v; saveSettings(); applyOutputVolume();
      showToast(v <= 0 ? 'Ton aus (Stumm).' : 'Lautstärke: ' + v + ' %', { ms: 1400 });
      renderQuickBar(); renderAudioPanel();
    });
    var pauseBtn = quickEl('quickLivingPauseBtn');
    if (pauseBtn) pauseBtn.addEventListener('click', function () {
      livingSetMode(State.living.mode === 'paused' ? 'manual' : 'paused');
      renderQuickBar();
    });
    var memAdd = document.getElementById('btnMemoryAdd');
    if (memAdd) memAdd.addEventListener('click', function () {
      var inp = document.getElementById('memoryNewContent');
      var content = inp ? String(inp.value || '').trim() : '';
      if (content.length < 2) { showToast('Bitte eine kurze Erinnerung eingeben.', { ms: 1800 }); return; }
      fetch('/api/client/memories', { method: 'POST', credentials: 'same-origin', headers: authHeaders({ 'Content-Type': 'application/json' }), body: JSON.stringify({ content: content, memory_type: 'fact', importance: 3 }) })
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (d) { if (d && d.ok) { if (inp) inp.value = ''; showToast('Erinnerung gespeichert.', { kind: 'ok', ms: 1600 }); loadClientMemories(); } else showToast('Speichern fehlgeschlagen.', { ms: 1800 }); });
    });
    var memReload = document.getElementById('btnMemoryReload');
    if (memReload) memReload.addEventListener('click', loadClientMemories);
    var pLang = document.getElementById('panelLanguage');
    if (pLang) pLang.addEventListener('change', function () {
      var lang = pLang.value === 'es' ? 'es' : 'de';
      settings.language = lang; saveSettings();
      if (wsOpen()) sockSend({ type: 'set_language', language: lang });
      showToast(lang === 'es' ? 'Gesprächssprache: Español' : 'Gesprächssprache: Deutsch', { ms: 1800 });
      renderQuickBar(); renderAudioPanel();
    });
    var pVol = document.getElementById('panelVolume');
    if (pVol) pVol.addEventListener('change', function () {
      var v = Math.max(0, Math.min(100, Number(pVol.value) || 0));
      settings.volume = v; saveSettings(); applyOutputVolume();
      showToast(v <= 0 ? 'Ton aus (Stumm).' : 'Lautstärke: ' + v + ' %', { ms: 1400 });
      renderQuickBar(); renderAudioPanel();
    });
    var audioVoice = document.getElementById('audioOpenVoice');
    if (audioVoice) audioVoice.addEventListener('click', function () {
      closeControl();
      openSettings();
      var det = els.settingsSheet ? els.settingsSheet.querySelector('.sheet-details') : null;
      if (det) det.open = true;
      var tgt = document.getElementById('personaVoice');
      if (tgt && tgt.scrollIntoView) { try { tgt.scrollIntoView({ block: 'center' }); } catch (e) {} }
    });
    var ctlBtn = quickEl('quickControlBtn');
    if (ctlBtn) ctlBtn.addEventListener('click', function () { openControl(); });
    var wcBtn = document.getElementById('btnWcUse');
    if (wcBtn) wcBtn.addEventListener('click', function () {
      var wcMove = { id: 'wc_use', clip: 'seated', name: 'Toilette benutzen', duration: 8,
        scene: 'bathroom', effect: 'care', category: 'bad', private: false, required_outfit: 'basis' };
      if (!State.unlocked || effectiveMode() === 'server') { showToast('Für Aktivitäten bitte Auto oder Lokal als Wiedergabe wählen.', { ms: 2600 }); return; }
      startGalleryActivity(wcMove, { source: 'manual', scene: 'bathroom', effect: 'care', outfit: 'basis', holdMs: 30000 });
    });
    var setCtl = quickEl('settingsOpenControl');
    if (setCtl) setCtl.addEventListener('click', function () { closeSettings(); openControl(); });
    var ctlSet = quickEl('controlOpenSettings');
    if (ctlSet) ctlSet.addEventListener('click', function () { closeControl(); openSettings(); });
    var actBtn = quickEl('quickActivityBtn');
    if (actBtn) actBtn.addEventListener('click', openQuickActivity);
    var close = quickEl('quickActivityClose');
    if (close) close.addEventListener('click', closeQuickActivity);
    var modal = quickEl('quickActivityModal');
    if (modal) modal.addEventListener('click', function (ev) { if (ev.target === modal) closeQuickActivity(); });
    var search = quickEl('quickActivitySearch');
    if (search) search.addEventListener('input', renderQuickActivityList);
    var cat = quickEl('quickActivityCategory');
    if (cat) cat.addEventListener('change', renderQuickActivityList);
    document.addEventListener('keydown', function (ev) { if (ev.key === 'Escape' && quickActivityOpen) closeQuickActivity(); });
  }
  function loadClientMemories() {
    var host = document.getElementById('memoryList'); if (!host) return;
    fetch('/api/client/memories?limit=40', { credentials: 'same-origin', headers: authHeaders(), cache: 'no-store' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (!d) return;
        host.innerHTML = '';
        var items = Array.isArray(d.memories) ? d.memories : [];
        var st = document.getElementById('memoryStatus');
        if (st) st.textContent = items.length ? (items.length + ' Erinnerungen im Profil ' + (d.profile || '') + '.') : 'Noch keine gespeicherten Erinnerungen.';
        if (!items.length) return;
        items.slice(0, 24).forEach(function (m) {
          var row = document.createElement('div'); row.className = 'quick-activity-row';
          var nm = document.createElement('span'); nm.className = 'qa-name'; nm.textContent = String(m.content || '').slice(0, 140); row.appendChild(nm);
          var mt = document.createElement('span'); mt.className = 'qa-meta';
          mt.textContent = [m.memory_type || m.category || 'fakt', m.actor || '', '#' + m.id].filter(Boolean).join(' · '); row.appendChild(mt);
          var del = document.createElement('button'); del.type = 'button'; del.className = 'btn btn-ghost btn-small'; del.textContent = 'Löschen';
          del.addEventListener('click', function () {
            fetch('/api/client/memories', { method: 'POST', credentials: 'same-origin', headers: authHeaders({ 'Content-Type': 'application/json' }), body: JSON.stringify({ action: 'delete', id: m.id }) })
              .then(function (r) { return r.ok ? r.json() : null; }).then(function () { loadClientMemories(); });
          });
          row.appendChild(del); host.appendChild(row);
        });
      }).catch(function () {});
  }
  function renderControl() {
    if (!els.controlSheet) return;
    var hasGallery = galleryOptions('avatars').length > 0;
    show(els.btnControl, hasGallery);
    show(els.btnPrivate, hasGallery);
    var tab = normalizeControlTab(State.ui.controlTab) || 'avatars';
    State.ui.controlTab = tab;
    var tabs = els.controlSheet.querySelectorAll('[data-control-tab]');
    for (var i = 0; i < tabs.length; i++) {
      var t = normalizeControlTab(tabs[i].getAttribute('data-control-tab'));
      tabs[i].setAttribute('aria-selected', t === tab ? 'true' : 'false');
    }
    var panelMap = { avatars: 'panelAvatars', mode: 'panelMode', activities: 'panelActivities', environment: 'panelEnvironment', audio: 'panelAudio' };
    Object.keys(panelMap).forEach(function (name) {
      var panel = document.getElementById(panelMap[name]);
      if (!panel) return;
      if (name === tab) panel.removeAttribute('hidden');
      else panel.setAttribute('hidden', '');
    });
    renderLivingBar();
    if (tab === 'avatars') renderAvatarPanel();
    else if (tab === 'mode') { renderLivingUI(); loadClientMemories(); }
    else if (tab === 'activities') renderActivitiesPanel(false);
    else if (tab === 'environment') renderScenesPanel();
    else if (tab === 'audio') renderAudioPanel();
    renderQuickBar();
  }

  function renderAvatarPanel() {
    renderPresentAvatars();
    renderCompanionSelector();
    var host = els.avatarCards;
    if (host) {
      var options = visualAvatarOptions();
      var active3D = !!galleryActiveAvatar();
      var sig = JSON.stringify(options) + '|' + settings.visualAvatar + '|' + (active3D ? '3d' : '2d') + '|' + effectiveMode();
      if (host.dataset.sig !== sig) {
        host.dataset.sig = sig;
        host.innerHTML = '';
        options.forEach(function (entry) {
          var is3d = entry.id !== 'mateo' && entry.id !== 'jannik';
          var active = entry.id === settings.visualAvatar;
          var btn = makeEl('button', 'pick-card' + (active ? ' is-active' : ''));
          btn.type = 'button';
          btn.setAttribute('data-avatar-id', entry.id);
          btn.setAttribute('aria-pressed', active ? 'true' : 'false');
          btn.appendChild(makeEl('span', 'pc-title', entry.name));
          var sub = is3d ? ('3D · ' + outfitOptionsForAvatar(entry.id).length + ' Looks') :
            (entry.id === 'jannik' ? 'Bisheriges Porträt' : '2D · Foto & Rig');
          btn.appendChild(makeEl('span', 'pc-sub', sub));
          if (active) {
            var badges = makeEl('span', 'pc-badges');
            badges.appendChild(makeEl('span', 'pc-badge', is3d ? '3D aktiv' : '2D aktiv'));
            btn.appendChild(badges);
          }
          on(btn, 'click', function () { selectVisualAvatar(entry.id); renderControl(); });
          host.appendChild(btn);
        });
      }
    }
    var privateButton = els.quickPrivate;
    if (privateButton) {
      setAttr(privateButton, 'aria-pressed', State.isPrivate ? 'true' : 'false');
      setText(privateButton, State.isPrivate ? 'Privatmodus aus' : 'Privatmodus an');
    }
    var is3D = !!galleryActiveAvatar();
    if (els.outfitPrivateHint) {
      setText(els.outfitPrivateHint, !is3D
        ? 'Wähle einen 3D-Avatar, um dessen Looks zu wechseln. 2D Mateo nutzt die Foto-Garderobe in den Einstellungen.'
        : (isSaunaArea()
          ? 'Sauna & Wellness: Der gesamte Bereich ist auf das Basismodell (Basis) aller Avatare festgelegt. Die Wahl eines anderen Looks beendet den Saunaaufenthalt und stellt danach das gewählte Outfit wieder her.'
          : (isBathroomBaseOnly()
            ? 'Badezimmer & Dusche: Für beide Avatare ist ausschließlich das Basismodell (Basis) verfügbar.'
            : (State.isPrivate
              ? 'Privatmodus aktiv: Alle Looks einschließlich Nude und Basismodell sind wählbar; Gespräche werden nicht gespeichert.'
              : 'Nude und das Basismodell sind nur im ausdrücklich aktivierten Privatmodus verfügbar. Jeder Avatar trägt sein Outfit separat.'))));
    }
    renderOutfitHost(settings.visualAvatar, els.outfitCards, els.outfitAvatarName, els.outfitStatus, 'Hauptavatar');
    var cid = companionAvatar();
    var cBlock = els.companionOutfitBlock;
    if (cBlock) { if (cid) cBlock.removeAttribute('hidden'); else cBlock.setAttribute('hidden', ''); }
    if (cid) renderOutfitHost(cid, els.companionOutfitCards, els.companionOutfitName, els.companionOutfitStatus, 'Zweiter Avatar');
  }

  function renderScenesPanel() {
    var host = els.sceneCards;
    var scenes = scene3dOptions();
    var curScene = scenes.find(function (sc) { return sc.id === activeScene; });
    if (els.currentSceneName) setText(els.currentSceneName, curScene ? curScene.name : activeScene);
    if (els.currentSceneMeta) setText(els.currentSceneMeta, (settings.scene3dAuto ? 'Automatisch nach Tageszeit' : 'Manuell gewählt') + (curScene && curScene.sub ? ' · ' + curScene.sub : ''));
    if (els.sceneAutoBtn) {
      setAttr(els.sceneAutoBtn, 'aria-pressed', settings.scene3dAuto ? 'true' : 'false');
      setText(els.sceneAutoBtn, settings.scene3dAuto ? 'Automatisch: An' : 'Automatisch: Aus');
    }
    if (host) {
      var sceneSig = activeScene + '|' + settings.visualAvatar + '|' + (settings.scene3dAuto ? 'auto' : 'manual') + '|' + scenes.map(function (sc) { return sc.id + ':' + sc.name + ':' + sc.sub; }).join(',');
      if (host.dataset.sig !== sceneSig) {
        host.dataset.sig = sceneSig;
        host.innerHTML = '';
        scenes.forEach(function (sc) {
          var active = sc.id === activeScene;
          var btn = makeEl('button', 'pick-card scene-card' + (active ? ' is-active' : ''));
          btn.type = 'button';
          btn.setAttribute('data-scene-id', sc.id);
          btn.setAttribute('aria-pressed', active ? 'true' : 'false');
          btn.appendChild(makeEl('span', 'pc-title', sc.name));
          btn.appendChild(makeEl('span', 'pc-sub', sc.sub || ''));
          if (active) btn.appendChild(makeEl('span', 'pc-badge', settings.scene3dAuto ? 'Auto' : 'Aktiv'));
          on(btn, 'click', function () {
            if (settings.scene3dAuto) { settings.scene3dAuto = false; saveSettings(); }
            set3DScene(sc.id); renderControl();
          });
          host.appendChild(btn);
        });
      }
    }
    var showerHost = els.showerModes;
    if (showerHost) {
      var showerSig = showerMode + '|' + settings.visualAvatar;
      if (showerHost.dataset.sig !== showerSig) {
        showerHost.dataset.sig = showerSig;
        showerHost.innerHTML = '';
        SHOWER_MODES_UI.forEach(function (mode) {
          var btn = makeEl('button', null, mode.name);
          btn.type = 'button';
          btn.setAttribute('data-shower', mode.id);
          btn.setAttribute('aria-pressed', mode.id === showerMode ? 'true' : 'false');
          on(btn, 'click', function () { set3DShower(mode.id); renderControl(); });
          showerHost.appendChild(btn);
        });
      }
    }
    var viewHost = els.viewModes;
    if (viewHost) {
      var viewSig = settings.avatarView + '|' + settings.visualAvatar;
      if (viewHost.dataset.sig !== viewSig) {
        viewHost.dataset.sig = viewSig;
        viewHost.innerHTML = '';
        VIEW_MODES_UI.forEach(function (mode) {
          var btn = makeEl('button', null, mode.name);
          btn.type = 'button';
          btn.setAttribute('data-view-mode', mode.id);
          btn.setAttribute('aria-pressed', mode.id === settings.avatarView ? 'true' : 'false');
          on(btn, 'click', function () { galleryAction('view', mode.id); renderControl(); });
          viewHost.appendChild(btn);
        });
      }
    }
    var cylBtn = els.toggleCylinder;
    if (cylBtn) {
      setAttr(cylBtn, 'aria-pressed', virtualCylinderOn ? 'true' : 'false');
      setText(cylBtn, virtualCylinderOn ? 'Virtueller Zylinder aus' : 'Virtueller Zylinder an');
    }
    [['cylH', cylinderH], ['cylD', cylinderD], ['cylLight', cylinderLight]].forEach(function (pair) {
      var el = els[pair[0]];
      if (el && document.activeElement !== el) el.value = pair[1];
    });
    renderCameraModes();
    renderWorldPanel();
  }

  function activityEntrySignature(all) {
    return all.map(function (a) {
      return [a.id, a.name, a.category, a.duration, a.command, (a.alternatives || []).join('~'), a.customized ? '1' : '0',
        a.private ? '1' : '0', a.original_name || '', a.paired ? '1' : '0',
        a.required_outfit || '', a.incompatible ? ('1:' + (a.incompatible_reason || '')) : '0',
        a.unassigned_reason || '', (a.category_tags || []).join(','),
        JSON.stringify(a.prop_binding || null), JSON.stringify(a.environment_binding || null),
        (a.activity_tags || []).join(',')].join('|');
    }).join(';');
  }
  var ACTIVITY_SECTION_FALLBACK = {
    alltag: 'Alltag & Entspannung', sport: 'Sport & Bewegung', unterhaltung: 'Unterhaltung & Gespräche',
    ruhe: 'Ruhe & Schlaf', unassigned: 'Nicht zugeordnete Animationen', private: 'Private Bibliothek'
  };
  var ACTIVITY_SECTION_ORDER = ['alltag', 'sport', 'unterhaltung', 'ruhe', 'unassigned', 'private'];
  var PRIVATE_FAMILY_LABELS = { private_stehend: 'Stehend', private_sitzend: 'Sitzend', private_liegend: 'Liegend' };

  function activitySectionName(id) {
    var sections = galleryOptions('library_sections');
    var found = sections.find(function (x) { return x.id === id; });
    return found ? found.name : (ACTIVITY_SECTION_FALLBACK[id] || 'Bibliothek');
  }
  function activitySceneLabel(scene) {
    if (!scene) return '';
    var sc = scene3dOptions().find(function (x) { return x.id === scene; });
    return sc ? sc.name : scene;
  }
  function activityCategoryName(id) {
    var found = activityCategories().find(function (c) { return c.id === id; });
    return found ? found.name : id;
  }
  function activityFamilyLabel(family, category) {
    if (!family) return activityCategoryName(category);
    if (PRIVATE_FAMILY_LABELS[family]) return PRIVATE_FAMILY_LABELS[family];
    return family;
  }
  function motionSummary(m) {
    if (!m) return '';
    var bits = [];
    var post = { stehend: 'stehend', sitzend: 'sitzend', liegend: 'liegend' }[m.posture] || m.posture;
    if (post) bits.push(post);
    if (m.intensity) bits.push(m.intensity);
    if (m.static_pose) bits.push('Pose'); else if (m.mean_speed != null) bits.push('Bewegung');
    return bits.filter(function (x) { return !!x; }).join(' · ');
  }
  function activityOutfitSummary(entry) {
    var list = Array.isArray(entry.outfits) ? entry.outfits : [];
    if (!list.length || list.length >= 4) return 'Alle Looks';
    return list.join(', ');
  }
  function activityMetaLine(entry) {
    var bits = [];
    if (entry.original_name && entry.original_name !== entry.name) bits.push('Original: ' + entry.original_name);
    if (entry.duration) bits.push((Math.round(Number(entry.duration) * 10) / 10) + ' s');
    if (entry.scene) bits.push(activitySceneLabel(entry.scene));
    bits.push((entry.participants || 1) + (entry.participants === 1 ? ' Avatar' : ' Avatare'));
    bits.push(activityOutfitSummary(entry));
    if (requiredOutfitForActivity(entry)) bits.push(requiredOutfitForActivity(entry) === 'basis' ? 'Basismodell erforderlich' : 'NUDE-Modell erforderlich');
    if (entry.incompatible) bits.push('technisch inkompatibel');
    return bits.join(' · ');
  }
  function activityDetailLine(entry) {
    var bits = [activityCategoryName(entry.category)];
    var motion = motionSummary(entry.motion);
    if (motion) bits.push(motion);
    if (Array.isArray(entry.furniture) && entry.furniture.length) bits.push(entry.furniture.join(', '));
    if (entry.incompatible && entry.incompatible_reason) bits.push('Nicht ausführbar: ' + entry.incompatible_reason);
    else if (entry.unassigned_reason) bits.push(entry.unassigned_reason);
    return bits.join(' · ');
  }
  function activitySearchText(entry) {
    return [entry.id, entry.name, entry.original_name, entry.command, (entry.alternatives || []).join(' '),
      entry.family, entry.category, entry.category ? activityCategoryName(entry.category) : '',
      entry.section, entry.section ? activitySectionName(entry.section) : '',
      entry.scene, entry.scene ? activitySceneLabel(entry.scene) : '',
      entry.private ? 'privat' : 'öffentlich', entry.paired ? 'gemeinsam partner' : 'einzeln',
      entry.required_outfit || '', entry.nude_required ? 'nude nackt' : '', entry.incompatible ? 'inkompatibel nicht ausführbar' : '',
      entry.incompatible_reason || '', entry.unassigned_reason || '', (entry.category_tags || []).join(' '),
      (entry.activity_tags || []).join(' '), JSON.stringify(entry.prop_binding || ''),
      JSON.stringify(entry.environment_binding || '')].join(' ').toLowerCase();
  }
  function matchQuery(text, query) {
    var q = String(query || '').trim().toLowerCase();
    if (!q) return true;
    return q.split(/\s+/).every(function (tok) { return text.indexOf(tok) >= 0; });
  }
  function pairSearchText(pair, allById) {
    var ra = allById[pair.roles.a.activity] || {}, rb = allById[pair.roles.b.activity] || {};
    return [pair.id, pair.name, pair.family, pair.kind, pair.scene, 'gemeinsam partner zwei 2 avatare',
      pair.roles.a.name, pair.roles.b.name, ra.original_name || '', rb.original_name || '',
      pair.positive === false ? 'dramatisch' : 'positiv'].join(' ').toLowerCase();
  }
  function pairCategoryMatches(pair, cat, allById) {
    if (!cat || cat === 'all') return true;
    var ra = allById[pair.roles.a.activity] || {}, rb = allById[pair.roles.b.activity] || {};
    if (ra.category === cat || rb.category === cat) return true;
    if (cat === 'gespraech' && pair.kind === 'dialog') return true;
    if (cat === 'beziehung' && pair.kind === 'couple') return true;
    if (cat === 'emotionen' && pair.kind === 'dialog') return true;
    return false;
  }
  function closeControlIfCompact() {
    if (State.ui.controlOpen && (window.innerWidth || 1200) < 900) closeControl();
  }
  function renderSharedPairs(pairs, allById, query, curCat) {
    var host = els.sharedActivities;
    if (!host) return;
    var list = pairs.filter(function (p) {
      return matchQuery(pairSearchText(p, allById), query) && pairCategoryMatches(p, curCat, allById);
    });
    host.innerHTML = '';
    var head = makeEl('div', 'library-section-head');
    head.appendChild(makeEl('h4', 'library-section-title', 'Gemeinsame Aktivitäten'));
    head.appendChild(makeEl('span', 'library-count', String(list.length)));
    host.appendChild(head);
    host.appendChild(makeEl('p', 'library-note', 'Nur echte komplementäre oder gemeinsame Clips – synchroner Start, gemeinsame Zeitbasis und Abschluss.'));
    if (!companionAvatar()) {
      host.appendChild(makeEl('p', 'shared-hint', 'Zweiten Avatar unter „Avatare“ hinzufügen, um gemeinsam zu starten.'));
    }
    if (!list.length) {
      host.appendChild(makeEl('div', 'control-empty', 'Keine gemeinsame Aktivität passt zu Suche und Filter.'));
      return;
    }
    var families = {};
    var order = [];
    list.forEach(function (p) {
      var key = p.family || p.kind || 'Gemeinsam';
      if (!families[key]) { families[key] = []; order.push(key); }
      families[key].push(p);
    });
    order.forEach(function (key) {
      var fam = makeEl('div', 'library-family');
      var fh = makeEl('div', 'library-family-head');
      fh.appendChild(makeEl('span', 'library-family-title', key));
      fh.appendChild(makeEl('span', 'library-family-count', String(families[key].length)));
      fam.appendChild(fh);
      var grid = makeEl('div', 'pair-grid');
      families[key].forEach(function (pair) {
        var btn = makeEl('button', 'pair-card' + (pair.positive === false ? ' is-dramatic' : ''));
        btn.type = 'button';
        btn.setAttribute('data-pair-id', pair.id);
        btn.setAttribute('aria-label', 'Gemeinsame Aktivität ' + pair.name + ' starten');
        var top = makeEl('span', 'pair-card-top');
        top.appendChild(makeEl('span', 'pair-title', pair.name));
        top.appendChild(makeEl('span', 'pair-go', 'Gemeinsam starten'));
        btn.appendChild(top);
        var dur = Math.max(Number(pair.roles.a.duration) || 8, Number(pair.roles.b.duration) || 8);
        btn.appendChild(makeEl('span', 'pair-meta', '2 Avatare · ' + activitySceneLabel(pair.scene) + ' · ' +
          (Math.round(dur * 10) / 10) + ' s · Alle Looks'));
        btn.appendChild(makeEl('span', 'pair-roles', 'A: ' + pair.roles.a.name + '  →  B: ' + pair.roles.b.name));
        var badges = makeEl('span', 'pair-badges');
        badges.appendChild(makeEl('span', 'pc-badge', pair.kind === 'dialog' ? 'Gespräch' : (pair.kind === 'couple' ? 'Nähe' : (pair.kind === 'bed' ? 'Bett' : pair.kind))));
        if (Array.isArray(pair.furniture) && pair.furniture.length) badges.appendChild(makeEl('span', 'pc-badge is-soft', pair.furniture[0]));
        if (pair.positive === false) badges.appendChild(makeEl('span', 'pc-badge is-warn', 'Dramatisch'));
        btn.appendChild(badges);
        on(btn, 'click', function () {
          if (!companionActive()) {
            showToast('Wähle unter „Avatare“ zuerst einen zweiten Avatar.', { ms: 3200 });
            return;
          }
          if (playPairActivity(pair, { source: 'manual' })) closeControlIfCompact();
        });
        grid.appendChild(btn);
      });
      fam.appendChild(grid);
      host.appendChild(fam);
    });
  }
  function renderActivitiesPanel(force) {
    var host = els.activityList, chips = els.activityCategories;
    if (!host || !chips) return;
    var all = activityOptions();
    if (State.ui.activityEditing && !all.some(function (a) { return a.id === State.ui.activityEditing; })) {
      State.ui.activityEditing = null;
    }
    var focused = document.activeElement;
    if (!force && focused && host.contains(focused) && (focused.tagName === 'INPUT' || focused.tagName === 'TEXTAREA' || focused.tagName === 'SELECT')) return;
    var allById = {};
    all.forEach(function (a) { allById[a.id] = a; });
    var cats = activityCategories();
    var curCat = State.ui.activityCategory || 'all';
    if (curCat !== 'all' && !cats.some(function (c) { return c.id === curCat; })) {
      curCat = 'all'; State.ui.activityCategory = 'all';
    }
    var curType = State.ui.activityType || 'all';
    if (['all', 'shared', 'solo', 'private'].indexOf(curType) < 0) curType = 'all';
    if (curType === 'private' && !State.isPrivate) curType = 'all';
    var query = State.ui.activityQuery || '';
    if (els.activitySearch && document.activeElement !== els.activitySearch && els.activitySearch.value !== query) {
      els.activitySearch.value = query;
    }
    if (els.activityEditToggle) {
      setAttr(els.activityEditToggle, 'aria-pressed', State.ui.activityEditMode ? 'true' : 'false');
      setText(els.activityEditToggle, State.ui.activityEditMode ? 'Befehle fertig' : 'Befehle');
    }
    // Zielavatar (Hauptavatar oder zweiter Avatar) für Einzelaktivitäten.
    var targetHost = els.activityTarget;
    if (targetHost) {
      var cid = companionAvatar();
      var activeCompanion = companionActive();
      if (State.ui.activityTarget === 'companion' && !activeCompanion) State.ui.activityTarget = 'primary';
      var tSig = settings.visualAvatar + '|' + cid + '|' + activeCompanion + '|' + State.ui.activityTarget + '|' + avatarDisplayName(settings.visualAvatar) + '|' + avatarDisplayName(cid);
      if (targetHost.dataset.sig !== tSig) {
        targetHost.dataset.sig = tSig;
        targetHost.innerHTML = '';
        [['primary', avatarDisplayName(settings.visualAvatar)], ['companion', cid ? avatarDisplayName(cid) : 'Zweiter Avatar']].forEach(function (item) {
          if (item[0] === 'companion' && !cid) return;
          var btn = makeEl('button', null, item[1]);
          btn.type = 'button';
          btn.setAttribute('data-activity-target', item[0]);
          btn.setAttribute('aria-pressed', State.ui.activityTarget === item[0] ? 'true' : 'false');
          btn.disabled = item[0] === 'companion' && !activeCompanion;
          on(btn, 'click', function () { State.ui.activityTarget = item[0]; State.ui.activityEditing = null; renderActivitiesPanel(true); });
          targetHost.appendChild(btn);
        });
      }
    }
    var pairs = availablePairsForUI();
    var counts = {
      all: all.filter(function (a) { return !a.paired; }).length,
      shared: pairs.length,
      solo: all.filter(function (a) { return !a.private && !a.paired; }).length,
      private: all.filter(function (a) { return a.private && !a.paired; }).length
    };
    var typeHost = els.activityTypeFilters;
    if (typeHost) {
      var typeSig = curType + '|' + State.isPrivate + '|' + JSON.stringify(counts);
      if (typeHost.dataset.sig !== typeSig) {
        typeHost.dataset.sig = typeSig;
        typeHost.innerHTML = '';
        [['all', 'Alle'], ['shared', 'Gemeinsam'], ['solo', 'Einzel']].concat(State.isPrivate ? [['private', 'Privat']] : []).forEach(function (t) {
          var btn = makeEl('button', 'chip-btn', t[1] + (counts[t[0]] != null ? ' · ' + counts[t[0]] : ''));
          btn.type = 'button';
          btn.setAttribute('data-activity-type', t[0]);
          btn.setAttribute('aria-pressed', curType === t[0] ? 'true' : 'false');
          on(btn, 'click', function () { State.ui.activityType = t[0]; State.ui.activityEditing = null; renderActivitiesPanel(true); });
          typeHost.appendChild(btn);
        });
      }
    }
    var catCounts = {};
    all.forEach(function (a) { catCounts[a.category] = (catCounts[a.category] || 0) + 1; });
    var chipSig = State.isPrivate + '|' + curCat + '|' + JSON.stringify(cats) + '|' + JSON.stringify(catCounts);
    if (chips.dataset.sig !== chipSig) {
      chips.dataset.sig = chipSig;
      chips.innerHTML = '';
      function addChip(id, label) {
        var btn = makeEl('button', 'chip-btn', label);
        btn.type = 'button';
        btn.setAttribute('data-activity-cat', id);
        btn.setAttribute('aria-pressed', id === curCat ? 'true' : 'false');
        on(btn, 'click', function () {
          State.ui.activityCategory = id;
          State.ui.activityEditing = null;
          renderActivitiesPanel(true);
        });
        chips.appendChild(btn);
      }
      addChip('all', 'Alle Bereiche');
      cats.forEach(function (cat) {
        if (catCounts[cat.id]) addChip(cat.id, cat.name + ' · ' + catCounts[cat.id]);
      });
    }
    if (els.activityCategorySelect) {
      var selSig = State.isPrivate + '|' + curCat + '|' + JSON.stringify(cats) + '|' + JSON.stringify(catCounts);
      if (els.activityCategorySelect.dataset.sig !== selSig) {
        els.activityCategorySelect.dataset.sig = selSig;
        els.activityCategorySelect.innerHTML = '';
        var allOpt = makeEl('option', null, 'Alle Bereiche');
        allOpt.value = 'all'; els.activityCategorySelect.appendChild(allOpt);
        cats.forEach(function (cat) {
          if (!catCounts[cat.id]) return;
          var opt = makeEl('option', null, cat.name + ' · ' + catCounts[cat.id]);
          opt.value = cat.id; els.activityCategorySelect.appendChild(opt);
        });
        els.activityCategorySelect.value = curCat;
      }
    }
    // Gemeinsame Aktivitäten zuerst – nur bei passendem Typ/Filter.
    if (els.sharedActivities) {
      if (curType === 'all' || curType === 'shared') renderSharedPairs(pairs, allById, query, curCat);
      else els.sharedActivities.innerHTML = '';
    }
    // Einzelne Aktivitäten (inkl. privater Bibliothek im Privatmodus).
    var filtered = all.filter(function (a) {
      if (a.paired) return false;
      if (curType === 'shared') return false;
      if (curType === 'private' && !a.private) return false;
      if (curType === 'solo' && a.private) return false;
      if (curType === 'all' && a.private && !State.isPrivate) return false;
      if (a.private && !State.isPrivate) return false;
      if (curCat !== 'all' && a.category !== curCat) return false;
      return matchQuery(activitySearchText(a), query);
    });
    var sig = State.isPrivate + '|' + curCat + '|' + curType + '|' + query + '|' + State.ui.activityTarget + '|' +
      (State.ui.activityEditMode ? '1' : '0') + '|' + (State.ui.activityEditing || '') + '|' + activityEntrySignature(all);
    if (!force && host.dataset.sig === sig) return;
    host.dataset.sig = sig;
    host.innerHTML = '';
    if (curType === 'shared') {
      if (!pairs.length) host.appendChild(makeEl('div', 'control-empty', 'Keine gemeinsamen Aktivitäten verfügbar.'));
      return;
    }
    if (!filtered.length) {
      host.appendChild(makeEl('div', 'control-empty', curType === 'private' || !State.isPrivate && curCat === 'privat'
        ? 'Private Bibliothek – nur im ausdrücklich aktivierten Privatmodus sichtbar.'
        : 'Keine Aktivitäten passen zu Suche und Filter.'));
      return;
    }
    var sections = ACTIVITY_SECTION_ORDER.slice();
    var grouped = {};
    filtered.forEach(function (a) {
      var sec = a.section || (a.private ? 'private' : 'alltag');
      if (sections.indexOf(sec) < 0) sections.push(sec);
      if (!grouped[sec]) grouped[sec] = [];
      grouped[sec].push(a);
    });
    sections.forEach(function (sec) {
      var items = grouped[sec];
      if (!items || !items.length) return;
      var secBox = makeEl('section', 'library-section');
      secBox.setAttribute('data-activity-section', sec);
      var head = makeEl('div', 'library-section-head');
      head.appendChild(makeEl('h4', 'library-section-title', activitySectionName(sec)));
      head.appendChild(makeEl('span', 'library-count', String(items.length)));
      secBox.appendChild(head);
      if (sec === 'private') secBox.appendChild(makeEl('p', 'library-note', 'Privatmodus aktiv · private Clips bleiben innerhalb dieser Bibliothek und werden nicht öffentlich zwischengespeichert. NUDE-Kategorie: Modell NUDE ist verbindlich, bis die Animation endet.'));
      if (sec === 'unassigned') secBox.appendChild(makeEl('p', 'library-note', 'Unklare oder nicht eindeutig zugeordnete Clips bleiben vollständig erhalten und einzeln auswählbar. Technisch inkompatible Clips sind mit Ursache gekennzeichnet und nicht startbar.'));
      // Varianten derselben Familie zusammenfassen, aber jede Variante direkt anklickbar halten.
      var famOrder = [], famMap = {};
      items.forEach(function (a) {
        var fam = a.family || a.category || sec;
        if (!famMap[fam]) { famMap[fam] = []; famOrder.push(fam); }
        famMap[fam].push(a);
      });
      famOrder.forEach(function (famKey) {
        var famItems = famMap[famKey];
        var famBox = makeEl('div', 'library-family' + (famItems.length > 1 ? ' is-group' : ''));
        var famHead = makeEl('div', 'library-family-head');
        famHead.appendChild(makeEl('span', 'library-family-title', activityFamilyLabel(famKey, famItems[0].category)));
        famHead.appendChild(makeEl('span', 'library-family-count', String(famItems.length)));
        famBox.appendChild(famHead);
        famItems.forEach(function (entry) { famBox.appendChild(buildActivityItem(entry)); });
        secBox.appendChild(famBox);
      });
      host.appendChild(secBox);
    });
    if (!State.isPrivate) {
      var lockNote = makeEl('div', 'library-locked-note');
      lockNote.appendChild(makeEl('strong', null, 'Private Bibliothek'));
      lockNote.appendChild(makeEl('span', null, ' 122 private Clips sind nur im ausdrücklich aktivierten Privatmodus sichtbar und nutzbar.'));
      host.appendChild(lockNote);
    }
  }

  function buildActivityItem(entry) {
    var editing = State.ui.activityEditing === entry.id;
    var showEdit = State.ui.activityEditMode || editing;
    var reqLook = requiredOutfitForActivity(entry);
    var item = makeEl('div', 'activity-item' + (editing ? ' is-editing' : '') + (entry.private ? ' is-private' : '') +
      (reqLook ? ' is-nude-required' : '') + (entry.incompatible ? ' is-incompatible' : ''));
    item.setAttribute('data-activity-id', entry.id);
    if (reqLook) item.setAttribute('data-required-outfit', reqLook);
    if (entry.incompatible) item.setAttribute('data-incompatible', '1');
    var main = makeEl('button', 'activity-main');
    main.type = 'button';
    if (entry.incompatible) { main.disabled = true; main.setAttribute('aria-disabled', 'true'); }
    main.setAttribute('aria-label', entry.incompatible ? ('Aktivität ' + entry.name + ' technisch nicht ausführbar') : ('Aktivität ' + entry.name + ' starten'));
    main.appendChild(makeEl('span', 'activity-title', entry.name));
    if (reqLook) {
      var reqBadge = makeEl('span', 'pc-badge is-lock', reqLook === 'basis' ? 'Basis · Modellpflicht' : 'NUDE · Modellpflicht');
      main.appendChild(reqBadge);
    }
    if (entry.incompatible) {
      var incBadge = makeEl('span', 'pc-badge is-warn', 'Nicht ausführbar');
      main.appendChild(incBadge);
    }
    var propLabel = entry.prop_binding && entry.prop_binding.label ? String(entry.prop_binding.label) : '';
    var envLabel = entry.environment_binding && entry.environment_binding.label ? String(entry.environment_binding.label) : '';
    if (propLabel || envLabel) {
      var actBadges = makeEl('span', 'activity-badges');
      function propIcon(type) {
        if (type === 'smartphone') return '📱';
        if (type === 'hairbrush') return '🪮';
        if (type === 'sponge' || type === 'dishcloth') return '🧽';
        if (type === 'plate' || type === 'bowl' || type === 'teacup') return '🍽️';
        if (type === 'knife' || type === 'ladle' || type === 'spoon') return '🍴';
        if (type === 'teapot') return '🫖';
        if (type === 'apple' || type === 'food') return '🍎';
        if (type === 'laptop') return '💻';
        if (type === 'towel') return '🧺';
        if (type === 'glass') return '🥛';
        if (type === 'sauna_bucket') return '🪣';
        if (type === 'sauna_ladle') return '🥄';
        return '🧰';
      }
      function envIcon(env, sceneName) {
        var slot = (env && env.slot) || '';
        if (/bath|tub_clean|bathroom/.test(slot) || sceneName === 'bathroom') return '🛁';
        if (/bed/.test(slot) || sceneName === 'bedroom') return '🛏️';
        if (sceneName === 'study' || slot === 'desk') return '💻';
        if (sceneName === 'sauna' || /sauna|stove|lounger|rest_floor|wellness/.test(slot)) return '🧖';
        if (sceneName === 'kitchen' || /sink|stove|prep|island|dining|nook|counter|aisle/.test(slot)) return '🍳';
        return '🏠';
      }
      if (propLabel) {
        var pbText = propLabel + (entry.prop_binding.transfer === 'drop' ? ' · Ablegen' : (entry.prop_binding.mode === 'call' ? ' · Anruf' : ''));
        actBadges.appendChild(makeEl('span', 'pc-badge is-prop', propIcon(entry.prop_binding.type) + ' ' + pbText));
      }
      if (envLabel) actBadges.appendChild(makeEl('span', 'pc-badge is-env', envIcon(entry.environment_binding, entry.scene) + ' ' + envLabel));
      main.appendChild(actBadges);
    }
    var meta = activityMetaLine(entry);
    main.appendChild(makeEl('span', 'activity-meta', meta));
    var detail = activityDetailLine(entry);
    if (detail) main.appendChild(makeEl('span', 'activity-meta activity-detail', detail));
    on(main, 'click', function () {
      if (entry.incompatible) {
        showToast('Nicht ausführbar: ' + (entry.incompatible_reason || 'Clip technisch inkompatibel'), { ms: 3600 });
        return;
      }
      var target = State.ui.activityTarget || 'primary';
      var ok = false;
      if (target === 'companion' && companionActive()) {
        ok = playCompanionIndividual(entry);
      } else {
        ok = galleryAction('movement', entry.id);
      }
      if (ok) closeControlIfCompact();
    });
    item.appendChild(main);
    if (showEdit) {
      var editBtn = makeEl('button', 'activity-edit', editing ? '×' : '⋯');
      editBtn.type = 'button';
      editBtn.setAttribute('aria-label', editing ? 'Bearbeitung schließen' : 'Aktivierungswörter für ' + entry.name + ' bearbeiten');
      on(editBtn, 'click', function (ev) {
        ev.stopPropagation();
        State.ui.activityEditing = editing ? null : entry.id;
        renderActivitiesPanel(true);
        if (!editing) {
          setTimeout(function () {
            var input = document.getElementById('activityCmd_' + entry.id) || document.getElementById('activityCommandInput');
            if (input) { try { input.focus(); } catch (e) {} }
          }, 60);
        }
      });
      item.appendChild(editBtn);
    }
    if (editing || !!(entry.customized && State.ui.activityEditMode)) {
      var cmdLine = makeEl('div', 'activity-command');
      cmdLine.appendChild(makeEl('b', null, 'Befehl: '));
      cmdLine.appendChild(document.createTextNode(entry.command || entry.name));
      if (entry.alternatives && entry.alternatives.length) {
        cmdLine.appendChild(document.createTextNode(' · Alternativen: ' + entry.alternatives.join(', ')));
      }
      if (entry.customized) cmdLine.appendChild(makeEl('span', 'is-custom', '· eigene Wörter'));
      item.appendChild(cmdLine);
    }
    if (editing) {
      var editor = makeEl('div', 'activity-editor');
      var cmdId = 'activityCmd_' + entry.id, altId = 'activityAlt_' + entry.id;
      var l1 = makeEl('label', null, 'Sprachbefehl'); l1.setAttribute('for', cmdId);
      var cmdInput = makeEl('input');
      cmdInput.type = 'text'; cmdInput.id = cmdId; cmdInput.maxLength = 80; cmdInput.autocomplete = 'off';
      cmdInput.spellcheck = false; cmdInput.value = entry.command || '';
      cmdInput.setAttribute('data-role', 'activity-command');
      cmdInput.setAttribute('aria-label', 'Sprachbefehl für ' + entry.name);
      var l2 = makeEl('label', null, 'Alternativen (durch Komma getrennt)'); l2.setAttribute('for', altId);
      var altInput = makeEl('input');
      altInput.type = 'text'; altInput.id = altId; altInput.maxLength = 600; altInput.autocomplete = 'off';
      altInput.spellcheck = false; altInput.value = (entry.alternatives || []).join(', ');
      altInput.setAttribute('data-role', 'activity-alternatives');
      altInput.setAttribute('aria-label', 'Alternativen für ' + entry.name);
      editor.appendChild(l1); editor.appendChild(cmdInput); editor.appendChild(l2); editor.appendChild(altInput);
      editor.appendChild(makeEl('p', 'editor-hint', 'Eindeutig und ohne Doppelbelegung – gespeichert für dein Profil.'));
      var row = makeEl('div', 'editor-actions');
      var saveBtn = makeEl('button', 'btn btn-primary btn-small', 'Speichern');
      saveBtn.type = 'button';
      on(saveBtn, 'click', function () { saveActivityWords(entry.id, false); });
      var cancelBtn = makeEl('button', 'btn btn-ghost btn-small', 'Abbrechen');
      cancelBtn.type = 'button';
      on(cancelBtn, 'click', function () { State.ui.activityEditing = null; renderActivitiesPanel(true); });
      row.appendChild(saveBtn); row.appendChild(cancelBtn);
      if (entry.customized) {
        var resetBtn = makeEl('button', 'btn btn-ghost btn-small btn-danger', 'Standard');
        resetBtn.type = 'button';
        on(resetBtn, 'click', function () { saveActivityWords(entry.id, true); });
        row.appendChild(resetBtn);
      }
      editor.appendChild(row);
      item.appendChild(editor);
    }
    return item;
  }

  function updateActivityEntry(entry) {
    if (!entry || !entry.id || !State.gallery) return;
    ['movements', 'private_movements'].forEach(function (key) {
      var list = State.gallery[key];
      if (!Array.isArray(list)) return;
      for (var i = 0; i < list.length; i++) if (list[i] && list[i].id === entry.id) {
        list[i] = Object.assign({}, list[i], entry);
        return;
      }
    });
  }

  function saveActivityWords(id, reset) {
    if (!hasAuth()) { showToast('Keine Verbindung zu Mateo – bitte warte einen Moment.'); return; }
    var payload = { id: id };
    if (reset) {
      payload.reset = true;
    } else {
      var cmdEl = document.getElementById('activityCmd_' + id);
      var altEl = document.getElementById('activityAlt_' + id);
      payload.command = cmdEl ? String(cmdEl.value || '') : '';
      payload.alternatives = altEl ? String(altEl.value || '').split(/[,;\n]/).map(function (s) { return s.trim(); }).filter(function (s) { return !!s; }) : [];
    }
    fetch('/api/client/activity-commands', {
      method: 'PUT', credentials: 'same-origin', cache: 'no-store',
      headers: authHeaders({ 'Content-Type': 'application/json' }), body: JSON.stringify(payload)
    }).then(function (r) {
      return r.text().then(function (t) {
        var data = {};
        try { data = t ? JSON.parse(t) : {}; } catch (e) {}
        return { ok: r.ok, status: r.status, data: data };
      });
    }).then(function (res) {
      if (!res.ok) {
        showToast((res.data && res.data.detail) || 'Aktivierungswörter konnten nicht gespeichert werden.', { ms: 4400 });
        return;
      }
      updateActivityEntry(res.data.activity);
      State.ui.activityEditing = null;
      renderActivitiesPanel(true);
      renderControl();
      showToast(reset ? 'Standard-Aktivierungswörter wiederhergestellt.' : 'Aktivierungswörter gespeichert.', { kind: 'ok' });
    }).catch(function () {
      showToast('Aktivierungswörter konnten nicht gespeichert werden.', { ms: 3600 });
    });
  }

  function setSelectValue(select, value) {
    if (!select) return;
    var found = false;
    for (var i = 0; i < select.options.length; i++) if (select.options[i].value === value) found = true;
    if (!found && value) { var opt = document.createElement('option'); opt.value = value; opt.textContent = value; select.appendChild(opt); }
    select.value = value || '';
  }

  function renderPersona(persona, targetAvatar) {
    persona = persona || {};
    var av = document.getElementById('personaAvatar');
    var avatarId = targetAvatar || (av && av.value) || settings.visualAvatar || 'mateo';
    if (targetAvatar === undefined) State.persona = persona;
    var setVal = function (id, val) { var el = document.getElementById(id); if (el && document.activeElement !== el) el.value = val == null ? '' : val; };
    setVal('personaName', persona.name);
    setVal('personaGreeting', persona.greeting);
    setVal('personaTraits', persona.traits);
    setVal('personaSpeechStyle', persona.speech_style);
    setVal('personaLikes', persona.likes);
    setVal('personaDislikes', persona.dislikes);
    setVal('personaFlirtStyle', persona.flirt_style);
    setVal('personaFavorite', persona.favorite_activity);
    setSelectValue(document.getElementById('personaVoice'), persona.voice || '');
    setSelectValue(document.getElementById('personaVoiceEs'), persona.voice_es || '');
    setVal('personaTempo', persona.tts_tempo == null ? '' : persona.tts_tempo);
    setVal('personaFlirt', persona.flirt == null ? 35 : persona.flirt);
    if (av && avatarId && av.querySelector('option[value="' + avatarId + '"]')) av.value = avatarId;
    var st = document.getElementById('personaStatus');
    if (st) {
      var activeId = State.activeServerAvatar || settings.visualAvatar || 'mateo';
      st.textContent = avatarId === activeId
        ? 'Aktiv für ' + (persona.name || avatarId) + ' – Änderungen gelten für neue Antworten auf allen Geräten.'
        : 'Eigenständige Persönlichkeit für ' + (persona.name || avatarId) + ' – beim Avatarwechsel sofort aktiv.';
    }
  }

  function renderPersonaForAvatar(avatarId) {
    var personas = State.avatarPersonas || {};
    var persona = personas[avatarId];
    if (!persona && avatarId === (State.activeServerAvatar || settings.visualAvatar)) persona = State.persona;
    renderPersona(persona || {}, avatarId);
  }

  function savePersona() {
    var val = function (id) { return (document.getElementById(id) || {}).value || ''; };
    var avatarId = val('personaAvatar') || settings.visualAvatar || 'mateo';
    var payload = {
      name: val('personaName'), greeting: val('personaGreeting'), traits: val('personaTraits'),
      speech_style: val('personaSpeechStyle'), likes: val('personaLikes'), dislikes: val('personaDislikes'),
      flirt_style: val('personaFlirtStyle'), favorite_activity: val('personaFavorite'),
      voice: val('personaVoice'), voice_es: val('personaVoiceEs'), avatar: avatarId,
      flirt: Number(val('personaFlirt') || 35)
    };
    var tempo = val('personaTempo');
    if (tempo !== '') payload.tts_tempo = Number(tempo);
    fetch('/api/client/persona', { method: 'PUT', headers: authHeaders({ 'Content-Type': 'application/json' }), credentials: 'same-origin', body: JSON.stringify(payload) })
      .then(function (r) { if (!r.ok) return r.text().then(function (t) { throw new Error(t || ('HTTP ' + r.status)); }); return r.json(); })
      .then(function (d) {
        if (!State.avatarPersonas) State.avatarPersonas = {};
        if (d.avatar_persona) State.avatarPersonas[d.avatar] = d.avatar_persona;
        renderPersonaForAvatar(d.avatar || avatarId);
        var activeId = State.activeServerAvatar || settings.visualAvatar;
        if (d.avatar === activeId && d.persona) {
          State.persona = d.persona;
          if (d.persona.name) setPersonalityName(d.persona.name);
          renderPersona(d.persona, d.avatar);
        }
        setText(document.getElementById('personaStatus'), (d.avatar === activeId ? 'Gespeichert – gilt für neue Antworten.' : 'Für ' + (payload.name || d.avatar) + ' gespeichert – wird beim Avatarwechsel aktiv.'));
        showToast('Persönlichkeit & Stimme gespeichert.', { kind: 'ok' });
        renderSettings();
      })
      .catch(function (e) { setText(document.getElementById('personaStatus'), 'Speichern fehlgeschlagen: ' + String(e && e.message || e).slice(0, 120)); });
  }

  function renderSettings() {
    if (!els.settingsSheet) return;
    renderGalleryControls();
    var switches = els.settingsSheet.querySelectorAll('[data-setting]');
    for (var i = 0; i < switches.length; i++) {
      var sw = switches[i];
      var key = sw.getAttribute('data-setting');
      var val;
      if (key === 'privateMode') val = !!State.isPrivate;
      else val = !!settings[key];
      sw.setAttribute('aria-checked', val ? 'true' : 'false');
    }
    if (els.modeSeg) {
      var mb = els.modeSeg.querySelectorAll('button');
      for (var m = 0; m < mb.length; m++) mb[m].setAttribute('aria-pressed', mb[m].getAttribute('data-mode') === settings.outputMode ? 'true' : 'false');
    }
    if (els.displayOpts) {
      var db = els.displayOpts.querySelectorAll('button');
      for (var d = 0; d < db.length; d++) {
        var v = db[d].getAttribute('data-display');
        db[d].setAttribute('aria-pressed', v === settings.displayMode ? 'true' : 'false');
      }
      var flags = els.displayOpts.querySelectorAll('.opt-flag');
      for (var f = 0; f < flags.length; f++) {
        var fp = flags[f].getAttribute('data-flag');
        show(flags[f], State.probeDone && !sceneAvailable(fp));
      }
    }
    var eff = State.server.mode || effectiveMode();
    var hint = '';
    if (eff === 'server') hint = 'Aktiv: Server-Video. Mateo spricht als fertiges Video – schont Akku und eignet sich für iPhone & ältere Geräte.';
    else hint = 'Aktiv: Lokal. Mateo spricht live auf diesem Gerät (WebAudio + Rig) – volle Lippensynchronität ohne Videoladen.';
    if (settings.outputMode === 'auto') hint += ' Im Auto-Modus wählt der Server automatisch (iPhone/iPad & wenig RAM → Server-Video, sonst lokal).';
    setText(els.modeHint, hint);

    // Verbindung / Profil / Privatsphäre
    renderProfiles();
    renderWakeWords();
    renderSettingsStatus();
    renderNotifStatus();
    renderPrivate();
    renderWardrobe();
    renderProactive();
  }

  /* =====================================================================
   * 14. Aktionen: Mikrofon-Tap, PTT, Settings-Toggles, Modus, Darstellung
   * ===================================================================== */
  function acquireMicForPtt() {
    // Mikrofon für einen PTT-Vorgang holen (auch im Arbeitsmodus / bei ausgeschaltetem Mikro)
    State.mic.persist = true;
    return requestCapture(true);
  }

  function beginPttWithInterrupt(interrupting) {
    if (interrupting) {
      sockSend({ type: 'interrupt' });
      stopPlaybackLocal();
      State.sessionState = 'idle';
    }
    if (!settings.handsFree) State.mic.persist = true;
    enterActiveForUser(interrupting ? 'barge_ptt' : 'ptt');
    var ok = startRecording('ptt', 'button');
    if (!ok) { State.mic.persist = false; afterRecordingEnded(); }
    return ok;
  }

  function onMicTap(via) {
    if (State.rec) { stopRecording(true); return; }
    if (State.transcribing) return;
    if (!hasAuth()) return;
    livingNoteInteraction();
    if (!State.unlocked || !audioCtx) { showUnlockOverlay(State.unlocked ? 'resume' : 'start'); return; }
    ensureAudioRunning();
    var interrupting = isTurnActive() || State.playback.videoPlaying || State.sessionState === 'thinking' || State.sessionState === 'speaking';
    if (State.mic.processor) {
      beginPttWithInterrupt(interrupting);
      if (State.rec && via) State.rec.via = via;
      return;
    }
    // Mikrofon noch nicht freigegeben: erst eigener transparenter Dialog, dann Systemabfrage
    var needSheet = !State.mic.granted && !settings.micEnabled || State.mic.blocked || !State.mic.granted;
    if (!needSheet) {
      acquireMicForPtt().then(function (ok) {
        if (ok) { beginPttWithInterrupt(interrupting); if (State.rec && via) State.rec.via = via; }
        else showToast(State.mic.error || 'Mikrofon nicht verfügbar.');
      });
      return;
    }
    askPermission('mic').then(function (granted) {
      if (!granted) return;
      State.mic.blocked = false;
      settings.micEnabled = true; saveSettings(); renderSettings();
      acquireMicForPtt().then(function (ok) {
        if (ok) {
          beginPttWithInterrupt(interrupting);
          if (State.rec && via) State.rec.via = via;
        } else showToast(State.mic.error || 'Mikrofon nicht verfügbar.');
      });
    });
  }

  function enableMicFlow(then) {
    var finish = function (ok) {
      settings.micEnabled = true; State.mic.blocked = false; State.mic.failCount = 0; State.mic.nextRetryAt = 0; saveSettings();
      if (!State.mic.persist) { /* Mikro bleibt für passive/aktive Modi erhalten */ }
      reconcileVoice('mic_on');
      if (ok) requestCapture(true);
      updateAll();
      if (typeof then === 'function') then();
    };
    askPermission('mic').then(function (granted) {
      if (!granted) { settings.micEnabled = false; saveSettings(); renderSettings(); updateAll(); return; }
      // direkt im selben Tick (Gestenkontext) anfordern
      settings.micEnabled = true; State.mic.failCount = 0; State.mic.nextRetryAt = 0; saveSettings();
      reconcileVoice('mic_on');
      requestCapture(true).then(function (ok) { finish(ok); });
    });
  }

  function toggleSetting(key) {
    if (key === 'privateMode') { togglePrivate(); return; }
    if (key === 'bargeIn' || key === 'captions' || key === 'autoPerspective') {
      settings[key] = !settings[key]; saveSettings();
      if (key === 'autoPerspective') applyDisplaySettings(true);
      renderSettings(); updateAll(); renderCaptions();
      return;
    }
    if (key === 'handsFree') {
      var nextHF = !settings.handsFree;
      if (nextHF) {
        if (!settings.micEnabled || !State.mic.granted) {
          enableMicFlow(function () { settings.handsFree = true; saveSettings(); reconcileVoice('hands_free_on'); renderSettings(); updateAll(); });
        } else {
          settings.handsFree = true; saveSettings();
          reconcileVoice('hands_free_on'); renderSettings(); updateAll();
        }
      } else {
        settings.handsFree = false; saveSettings();
        reconcileVoice('hands_free_off'); renderSettings(); updateAll();
      }
      return;
    }
    if (key === 'wakeAuto') {
      var nextWake = !settings.wakeAuto;
      if (nextWake) {
        if (!State.wake.enabled) showToast('Die Namenserkennung ist auf deinem Server deaktiviert. Der Schalter wird trotzdem gespeichert.', { ms: 3800 });
        if (!settings.handsFree) {
          settings.wakeAuto = true; saveSettings(); renderSettings(); updateAll();
        } else if (!settings.micEnabled || !State.mic.granted) {
          enableMicFlow(function () { settings.wakeAuto = true; saveSettings(); reconcileVoice('wake_on'); updateAll(); });
        } else {
          settings.wakeAuto = true; saveSettings();
          State.wakeCooldownUntil = 0;
          reconcileVoice('wake_on'); updateAll();
        }
      } else {
        settings.wakeAuto = false; saveSettings();
        State.wakeCooldownUntil = 0;
        reconcileVoice('wake_off'); updateAll();
      }
      return;
    }
    if (key === 'workMode') {
      var nextWork = !settings.workMode;
      if (nextWork) {
        if (State.rec) stopRecording(false);
        settings.workMode = true; saveSettings();
        State.mic.persist = false;
        State.voice.mode = 'work'; State.voice.activeDeadline = 0;
        syncVoiceRuntime();
        sendWakeState('work');
        transientStatus('Arbeitsmodus · Mikrofon aus', 2400, true);
        updateAll(); renderSettings();
      } else {
        settings.workMode = false; saveSettings();
        State.wakeCooldownUntil = 0;
        if (!settings.micEnabled) { settings.micEnabled = true; saveSettings(); }
        reconcileVoice('work_off');
        if (State.unlocked && settings.handsFree) requestCapture(true);
        updateAll(); renderSettings();
      }
      return;
    }
    if (key === 'micEnabled') {
      var nextMic = !settings.micEnabled;
      if (nextMic) { enableMicFlow(null); return; }
      // Mikro aus: laufende Aufnahme verwerfen, Streams freigeben
      if (State.rec) stopRecording(false);
      settings.micEnabled = false; State.mic.persist = false;
      saveSettings();
      if (State.voice.mode !== 'work') { State.voice.mode = 'off'; State.voice.activeDeadline = 0; sendWakeState('mic_off'); }
      syncVoiceRuntime();
      updateAll(); renderSettings();
      return;
    }
    if (key === 'cameraEnabled') {
      if (settings.cameraEnabled || State.camera.active) { stopCamera(false); return; }
      askPermission('camera').then(function (granted) {
        if (!granted) { settings.cameraEnabled = false; saveSettings(); renderSettings(); return; }
        settings.cameraEnabled = true;
        startCamera(false);
      });
      return;
    }
    if (key === 'wakeLock') {
      settings.wakeLock = !settings.wakeLock; saveSettings();
      applyWakeLock();
      renderSettings(); updateAll();
      return;
    }
  }

  function setOutputMode(mode) {
    if (OUTPUT_MODES.indexOf(mode) < 0) return;
    if (settings.outputMode === mode) return;
    settings.outputMode = mode; saveSettings();
    State.server.modePref = mode;
    State.server.modeWanted = mode;
    State.server.modeHoldUntil = Date.now() + 6000;
    var sent = sockSend({ type: 'set_mode', mode: mode });
    if (!sent) { State.server.modeWanted = ''; State.server.modeHoldUntil = 0; }
    renderSettings(); updateAll();
    if (mode === 'auto') showToast('Wiedergabe: Automatisch – der Server wählt den passenden Modus.', { ms: 2600 });
    else if (mode === 'client') showToast('Wiedergabe: Lokal – Mateo spricht live auf diesem Gerät.', { ms: 2600 });
    else showToast('Wiedergabe: Server-Video – schont Akku, ideal für iPhone.', { ms: 2600 });
    if (!sent) showToast('Gespeichert – wird bei der nächsten Verbindung übernommen.', { ms: 3200 });
    if (!State.ready && sent) return;
  }

  function setDisplayMode(mode) {
    if (DISPLAY_MODES.indexOf(mode) < 0) return;
    var prevLook = activeLookId();
    settings.displayMode = mode;
    if (prevLook && prevLook !== 'freizeit') {
      // Darstellungs-Grid enthält Posen/Ansichten; der Look wechselt dabei auf den Standard zurück.
      settings.outfit = 'freizeit'; State.display.outfit = 'freizeit'; applyScene();
    }
    saveSettings();
    applyDisplaySettings(true);
    if (isScenePersp(mode) && !sceneAvailable(mode)) {
      showToast('Das Foto für „' + perspLabel(mode) + '“ ist noch nicht verfügbar – Mateo zeigt stattdessen sein Gesicht.', { ms: 3600 });
    }
    updateAll();
  }

  function setScene(scene) {
    if (SCENES.indexOf(scene) < 0) return;
    settings.scene = scene; saveSettings(); applyScene(); updateAll();
  }
  function setMood(mood) {
    if (MOODS.indexOf(mood) < 0) return;
    settings.timeMood = mood; saveSettings(); applyScene(); updateAll();
  }

  /* ---- Logout mit Zwei-Tap-Bestätigung ---- */
  function onLogoutTap() {
    var btn = els.btnLogout;
    if (!btn) return;
    if (nowMs() < State.ui.confirmLogoutUntil) {
      State.ui.confirmLogoutUntil = 0;
      if (State.logoutTimer) { clearTimeout(State.logoutTimer); State.logoutTimer = 0; }
      btn.classList.remove('is-confirm');
      setText(btn, 'Abmelden');
      logout();
      return;
    }
    State.ui.confirmLogoutUntil = nowMs() + 3500;
    btn.classList.add('is-confirm');
    setText(btn, 'Wirklich abmelden? Erneut tippen');
    if (State.logoutTimer) clearTimeout(State.logoutTimer);
    State.logoutTimer = setTimeout(function () {
      State.ui.confirmLogoutUntil = 0;
      btn.classList.remove('is-confirm');
      setText(btn, 'Abmelden');
    }, 3600);
  }

  /* ---- Chat senden ---- */
  function sendChatInput() {
    if (!els.chatInput) return;
    var text = String(els.chatInput.value || '').trim();
    if (!text) return;
    if (sendUserText(text, 'text')) els.chatInput.value = '';
  }

  /* =====================================================================
   * 15. Sichtbarkeit / Netzwerk / Timer
   * ===================================================================== */
  function onAppHidden() {
    if (State.rec) stopRecording(false);       // laufende Aufnahme verwerfen (kein Senden im Hintergrund)
    State.mic.persist = false;
    if (State.voice.mode === 'work' || !shouldHoldMic()) {
      // nichts
    }
    // Mikrofon & Wake-Streaming sauber pausieren: Stream freigeben, Modus bleibt erhalten
    releaseCapture();
    pauseCamera();
    releaseWakeLock();
    pauseWakeVideo();
    if (rig) rig.setPaused(true);
    syncCaptureMode();
    updateAll();
  }

  function onAppVisible() {
    if (State.pendingLivingMsg || State.pendingManualActivity) schedulePendingFlush();
    if (SW_STATE.reg) checkSWUpdate(SW_STATE.reg, true);
    if (rig) rig.setPaused(false);
    if (!hasAuth()) { if (State.authPending) tryRestoreSession({}); return; }
    if (audioCtx && audioCtx.state !== 'running') {
      try { var p = audioCtx.resume(); if (p && p.catch) p.catch(function () {}); } catch (e) {}
    }
    if (WS.offlineEvent) { updateAll(); return; }
    if (!WS.sock || Date.now() - WS.lastMsgAt > 20000) {
      WS.backoffIdx = 0;
      forceReconnect();
    } else if (wsOpen()) {
      sockSend({ type: 'ping' });
    }
    resumeCameraIfNeeded();
    applyWakeLock();
    if (State.unlocked) { syncVoiceRuntime(); }
    updateAll();
  }

  function onOnline() {
    WS.offlineEvent = false;
    if (!hasAuth()) {
      if (State.authPending) tryRestoreSession({});
      updateAll();
      return;
    }
    WS.backoffIdx = 0;
    if (WS.timer) { clearTimeout(WS.timer); WS.timer = 0; }
    wsConnect();
    updateAll();
  }
  function onOffline() {
    WS.offlineEvent = true;
    if (WS.timer) { clearTimeout(WS.timer); WS.timer = 0; }
    var s = WS.sock; WS.sock = null; WS.sockReady = false; State.ready = false;
    if (s) { try { s.onclose = null; s.onmessage = null; s.close(); } catch (e) {} }
    stopPing();
    if (State.turn || State.playback.videoPlaying) stopPlaybackLocal();
    State.sessionState = 'idle';
    // Mikrofon im Offline-Zustand freigeben; nach Reconnect wird es automatisch wieder aufgebaut
    if (State.rec) State.rec = null;
    releaseCapture();
    State.ws = 'offline';
    updateAll();
  }

  function bindUI() {
    bindQuickBar();
    [['visualAvatar', 'avatar'], ['quickView', 'view'], ['quickMovement', 'movement']].forEach(function (item) {
      on(document.getElementById(item[0]), 'change', function (ev) {
        if (ev.target.value) galleryAction(item[1], ev.target.value);
        if (item[1] === 'movement') ev.target.value = '';
        if (item[1] === 'avatar') renderGalleryControls();
      });
    });
    if (els.ambientSoundSwitch) on(els.ambientSoundSwitch, 'click', function () {
      settings.ambientSound = !settings.ambientSound; saveSettings();
      updateAmbientAudio(); renderCameraModes();
      showToast(settings.ambientSound ? 'Umgebungsgeräusche eingeschaltet.' : 'Umgebungsgeräusche ausgeschaltet.', { ms: 1800 });
    });
    if (els.presentationSwitch) on(els.presentationSwitch, 'click', togglePresentationMode);
    if (els.presentationBgSelect) on(els.presentationBgSelect, 'change', function () {
      settings.presentationBackground = els.presentationBgSelect.value === 'soft' ? 'soft' : 'black'; saveSettings(); applyPresentationMode();
    });
    if (els.mateoViewExit) on(els.mateoViewExit, 'click', function () { if (settings.presentationMode) togglePresentationMode(); });
    if (els.apartmentToggleBtn) on(els.apartmentToggleBtn, 'click', function () {
      settings.apartmentWorld = !settings.apartmentWorld; saveSettings();
      if (settings.apartmentWorld) { State.world.focusRoom = roomForScene(activeScene); State.world.actors.primary.room = State.world.actors.primary.room || State.world.focusRoom; }
      worldApplyApartmentMode();
      applyWorldCameraMode(); renderCameraModes();
      if (State.ui.controlOpen) renderControl();
      showToast(settings.apartmentWorld ? 'Begehbare Wohnung aktiviert.' : 'Einzelraum-Ansicht aktiviert.', { ms: 1800 });
    });
    on(document.getElementById('quickPrivate'), 'click', togglePrivate);
    on(els.btnPrivate, 'click', togglePrivate);
    on(els.btnControl, 'click', function () { openControl(); });
    on(els.controlBackdrop, 'click', closeControl);
    on(els.controlClose, 'click', closeControl);
    on(els.controlSheet, 'click', function (ev) {
      var t = ev.target;
      while (t && t !== els.controlSheet) {
        if (t.getAttribute && t.getAttribute('data-control-tab')) { setControlTab(t.getAttribute('data-control-tab')); return; }
        t = t.parentNode;
      }
    });
    on(document.getElementById('btnPersonaSave'), 'click', savePersona);
    on(document.getElementById('personaAvatar'), 'change', function (ev) { renderPersonaForAvatar(ev.target.value); });
    on(document.getElementById('avatarSceneSelect'), 'change', function (ev) { set3DScene(ev.target.value); });
    on(document.getElementById('avatarShowerSelect'), 'change', function (ev) { set3DShower(ev.target.value); });
    on(document.getElementById('proactiveSwitch'), 'click', function () {
      State.proactive.enabled = !State.proactive.enabled;
      saveProactive({ enabled: State.proactive.enabled });
    });
    on(document.getElementById('btnProactiveSave'), 'click', function () {
      var iv = document.getElementById('proactiveInterval');
      var val = Number(iv && iv.value) || 180;
      State.proactive.interval_s = Math.max(10, Math.min(1800, Math.round(val)));
      saveProactive({ interval_s: State.proactive.interval_s });
      showToast('Spontane Ansprache gespeichert.', { kind: 'ok' });
    });
    on(document.getElementById('btnPrefsSave'), 'click', savePreferences);
    on(els.livingModeSwitch, 'click', function (ev) {
      var t = ev.target;
      while (t && t !== els.livingModeSwitch) {
        if (t.getAttribute && t.getAttribute('data-living-mode')) { livingSetMode(t.getAttribute('data-living-mode')); return; }
        t = t.parentNode;
      }
    });
    on(els.livingMusicSwitch, 'click', function () { livingSetMusic(!(State.living.mode === 'living' && State.living.music)); });
    on(els.livingChatterSwitch, 'click', function () {
      var cfg = livingConfig(); var next = !(cfg.chatter !== false);
      cfg.chatter = next; renderLivingUI();
      livingSend({ chatter: next, avatar: settings.visualAvatar });
    });
    on(els.livingDuoChatSwitch, 'click', function () {
      if (!State.living.companion || State.isPrivate) { showToast('Autonome Avatar-Gespräche brauchen einen Companion und sind im Privatmodus aus.'); return; }
      var cfg = livingConfig(); var next = !(cfg.duo_chat !== false);
      cfg.duo_chat = next; renderLivingUI();
      livingSend({ duo_chat: next, avatar: settings.visualAvatar });
    });
    on(els.livingDuoChatFreq, 'change', function () {
      var freq = els.livingDuoChatFreq.value || 'normal';
      if (['rare', 'normal', 'frequent'].indexOf(freq) < 0) freq = 'normal';
      var cfg = livingConfig(); cfg.duo_chat_frequency = freq; renderLivingUI();
      livingSend({ duo_chat_frequency: freq, avatar: settings.visualAvatar });
    });
    on(els.livingSocialLifeSwitch, 'click', function () {
      if (!State.living.companion || State.isPrivate) { showToast('Autonomes Sozialleben braucht einen Companion und ist im Privatmodus aus.'); return; }
      var cfg = livingConfig(); var next = !(cfg.social_life !== false);
      cfg.social_life = next; renderLivingUI(); renderSocialUI();
      livingSend({ social_life: next, avatar: settings.visualAvatar });
    });
    on(els.livingSocialActivity, 'change', function () {
      var level = els.livingSocialActivity.value || 'balanced';
      if (['calm', 'balanced', 'lively'].indexOf(level) < 0) level = 'balanced';
      var freq = { calm: 'rare', balanced: 'balanced', lively: 'frequent' }[level] || 'balanced';
      var cfg = livingConfig(); cfg.social_activity = level; cfg.social_frequency = freq; renderLivingUI(); renderSocialUI();
      livingSend({ social_activity: level, social_frequency: freq, avatar: settings.visualAvatar });
    });
    on(els.livingSocialIncludeUserSwitch, 'click', function () {
      if (!State.living.companion || State.isPrivate) { showToast('Nutzer-Einbindung braucht einen Companion und ist im Privatmodus aus.'); return; }
      var cfg = livingConfig(); var next = !(cfg.social_include_user !== false);
      cfg.social_include_user = next; renderLivingUI(); renderSocialUI();
      livingSend({ social_include_user: next, avatar: settings.visualAvatar });
    });
    on(els.livingHaSwitch, 'click', function () {
      var cfg = livingConfig(); var ha = cfg.home_assistant || {}; var next = !(ha.enabled && cfg.ha_react !== false);
      cfg.ha_react = next; cfg.home_assistant = Object.assign({}, ha, { enabled: next });
      renderLivingUI();
      livingSend({ ha_react: next, home_assistant: { enabled: next }, avatar: settings.visualAvatar });
    });
    on(els.livingCompanion, 'change', function () { setCompanionAvatar(els.livingCompanion.value || ''); });
    if (els.livingResidents) on(els.livingResidents, 'click', function (ev) {
      var btn = ev.target && ev.target.closest ? ev.target.closest('[data-resident-avatar]') : null;
      if (!btn) return;
      var id = btn.getAttribute('data-resident-avatar') || '';
      if (!id) return;
      var chosen = (State.living.residentsConfig || []).slice();
      var pos = chosen.indexOf(id);
      if (pos >= 0) chosen.splice(pos, 1);
      else if (chosen.length < 6) chosen.push(id);
      State.living.residentsConfig = chosen;
      if (els.livingResidents) els.livingResidents.dataset.sig = '';
      renderLivingUI();
      livingSend({ companions: chosen, avatar: settings.visualAvatar });
    });
    on(els.livingOutfitPrimary, 'change', function () { applyLivingOutfitChoice(settings.visualAvatar, els.livingOutfitPrimary.value || ''); });
    on(els.livingCompanionOutfit, 'change', function () { if (companionAvatar()) applyLivingOutfitChoice(companionAvatar(), els.livingCompanionOutfit.value || ''); });
    on(els.companionRemove, 'click', function () { setCompanionAvatar(''); });
    on(els.activitySearch, 'input', function () {
      State.ui.activityQuery = els.activitySearch.value || '';
      renderActivitiesPanel(true);
    });
    on(els.activityCategorySelect, 'change', function () {
      State.ui.activityCategory = els.activityCategorySelect.value || 'all';
      State.ui.activityEditing = null;
      renderActivitiesPanel(true);
    });
    on(els.activityEditToggle, 'click', function () {
      State.ui.activityEditMode = !State.ui.activityEditMode;
      if (!State.ui.activityEditMode) State.ui.activityEditing = null;
      renderActivitiesPanel(true);
    });
    on(els.sceneAutoBtn, 'click', function () {
      settings.scene3dAuto = !settings.scene3dAuto;
      saveSettings();
      if (settings.scene3dAuto) applyAutoScene(true);
      renderControl();
    });
    /* Zuverlässiges Verschieben des kompakten Sheets per Handle/Kopf (Touch & Maus) */
    (function bindSheetDrag() {
      var sheet = els.controlSheet;
      var handles = [els.controlGrab, els.controlHead].filter(function (x) { return !!x; });
      if (!sheet || !handles.length) return;
      var drag = null;
      function isCompact() { return (window.innerWidth || 1200) < 900; }
      function start(ev) {
        if (!isCompact()) return;
        var t = ev.touches ? ev.touches[0] : ev;
        drag = { y: t.clientY, dy: 0, id: ev.pointerId };
        try { if (ev.pointerId != null && sheet.setPointerCapture) sheet.setPointerCapture(ev.pointerId); } catch (e) {}
      }
      function move(ev) {
        if (!drag) return;
        var t = ev.touches ? ev.touches[0] : ev;
        drag.dy = Math.max(-70, Math.min(260, t.clientY - drag.y));
        sheet.style.transition = 'none';
        sheet.style.transform = 'translate(-50%, ' + drag.dy + 'px)';
        if (drag.dy > 6 && ev.cancelable) ev.preventDefault();
      }
      function end(ev) {
        if (!drag) return;
        var dy = drag.dy;
        drag = null;
        sheet.style.transition = '';
        sheet.style.transform = '';
        if (dy > 96) closeControl();
      }
      handles.forEach(function (h) {
        h.addEventListener('touchstart', start, { passive: true });
        h.addEventListener('touchmove', move, { passive: false });
        h.addEventListener('touchend', end);
        h.addEventListener('touchcancel', end);
        if (window.PointerEvent) {
          h.addEventListener('pointerdown', start);
          h.addEventListener('pointermove', move);
          h.addEventListener('pointerup', end);
          h.addEventListener('pointercancel', end);
        }
      });
    })();
    on(els.btnLivingSave, 'click', livingSaveSettings);
    on(document.getElementById('toggleCylinder'), 'click', function () { virtualCylinderOn = !virtualCylinderOn; applyCylinder(); renderGalleryControls(); });
    on(document.getElementById('cylH'), 'input', function (ev) { cylinderH = Number(ev.target.value) || 2.3; applyCylinder(); });
    on(document.getElementById('cylD'), 'input', function (ev) { cylinderD = Number(ev.target.value) || 1.24; applyCylinder(); });
    on(document.getElementById('cylLight'), 'input', function (ev) { cylinderLight = Number(ev.target.value) || 1; applyCylinder(); });
    /* Pairing */
    on(els.pairForm, 'submit', doPair);
    on(els.pairCode, 'input', function () { if (!els.pairError.hasAttribute('hidden')) pairError(''); });

    /* Unlock */
    on(els.unlockBtn, 'click', onUnlockTap);

    /* Permission-Sheet */
    on(els.permCancel, 'click', function () { resolvePermission(false); });
    on(els.permOk, 'click', function () { resolvePermission(true); });
    on(els.permSheet, 'click', function (ev) { if (ev.target === els.permSheet) resolvePermission(false); });

    /* Steuerleiste */
    on(els.btnMic, 'click', function () { onMicTap('button'); });
    on(els.btnChat, 'click', function () { openChat(); });
    on(els.btnSpanish, 'click', function () { spanishPractice(); });
    on(els.btnInterrupt, 'click', interruptNow);
    on(els.btnSettings, 'click', openSettings);
    on(els.btnFullscreen, 'click', toggleFullscreen);
    on(els.btnFullscreen2, 'click', toggleFullscreen);
    on(els.statusPill, 'click', openSettings);

    /* Settings-Sheet */
    on(els.settingsBackdrop, 'click', closeSettings);
    on(els.settingsClose, 'click', closeSettings);
    on(els.settingsSheet, 'click', function (ev) {
      var t = ev.target;
      // Schalter
      while (t && t !== els.settingsSheet) {
        if (t.getAttribute && t.getAttribute('data-setting')) { toggleSetting(t.getAttribute('data-setting')); return; }
        if (t.getAttribute && t.getAttribute('data-mode')) { setOutputMode(t.getAttribute('data-mode')); return; }
        if (t.getAttribute && t.getAttribute('data-display')) { setDisplayMode(t.getAttribute('data-display')); return; }
        t = t.parentNode;
      }
    });
    on(els.btnNotifPerm, 'click', requestNotifications);
    on(els.openChatBtn, 'click', function () { closeSettings(); openChat(); });
    on(els.btnLogout, 'click', onLogoutTap);

    /* Chat */
    on(els.chatBackdrop, 'click', closeChat);
    on(els.chatClose, 'click', closeChat);
    on(els.chatForm, 'submit', function (ev) { if (ev && ev.preventDefault) ev.preventDefault(); sendChatInput(); });
    on(els.chatSpanish, 'click', spanishPractice);

    /* Kamera */
    on(els.cameraClose, 'click', function () { stopCamera(false); });
    on(els.snapBtn, 'click', snapPhoto);

    /* Tastatur: Leertaste = Push-to-Talk, Escape schließt Overlays */
    on(document, 'keydown', function (ev) {
      var key = ev.key || '', code = ev.code || '';
      if (key === 'Escape' || key === 'Esc' || code === 'Escape') {
        if (els.permSheet && !els.permSheet.hasAttribute('hidden')) { resolvePermission(false); return; }
        if (State.ui.controlOpen) { closeControl(); return; }
        if (State.ui.settingsOpen) { closeSettings(); return; }
        if (State.ui.chatOpen) { closeChat(); return; }
        return;
      }
      if (code === 'Space' || key === ' ' || key === 'Spacebar') {
        var t = ev.target;
        if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.tagName === 'SELECT' || t.isContentEditable)) return;
        if (anyOverlayOpen()) return;
        ev.preventDefault();
        if (ev.repeat) return;
        if (State.rec) { stopRecording(true); return; }
        onMicTap('space');
      }
    });
    on(document, 'keyup', function (ev) {
      var key = ev.key || '', code = ev.code || '';
      if (code === 'Space' || key === ' ' || key === 'Spacebar') {
        if (State.rec && State.rec.via === 'space') stopRecording(true);
      }
    });

    /* Sichtbarkeit / Netz / Lifecycle */
    on(document, 'visibilitychange', function () {
      if (document.hidden) onAppHidden(); else onAppVisible();
    });
    on(window, 'pageshow', function () { if (!document.hidden) onAppVisible(); });
    on(window, 'pagehide', function () {
      if (State.rec) State.rec = null;
      releaseCapture(); pauseCamera(); releaseWakeLock(); pauseWakeVideo();
    });
    on(window, 'online', onOnline);
    on(window, 'offline', onOffline);
    on(window, 'hashchange', function () {
      if (!hasAuth()) {
        var c = parseHashCode();
        if (c && els.pairCode) { els.pairCode.value = c; showPairing(''); }
      }
    });

    /* Vollbild */
    on(document, 'fullscreenchange', onFsChange);
    on(document, 'webkitfullscreenchange', onFsChange);

    /* Erste Nutzer-Geste: AudioContext wecken, Wake-Lock-Video ggf. starten */
    var gestureHandler = function () {
      if (State.unlocked && audioCtx && audioCtx.state !== 'running') { ensureAudioRunning(); }
      if (State.unlocked) { applyWakeLock(); tryPlayWakeVideo(); if (settings.ambientSound) updateAmbientAudio(); }
    };
    on(document, 'pointerdown', gestureHandler, true);
    on(document, 'touchstart', gestureHandler, true);

    /* Orientierungswechsel: Layout rein per CSS; Auto-Perspektive-Timer bleibt, nur Neuzeichnen anstoßen */
    on(window, 'orientationchange', function () { setTimeout(function () { updateStageView(); }, 220); });
  }

  /* =====================================================================
   * 16. Boot
   * ===================================================================== */
  function boot() {
    cacheEls();
    bindUI();
    renderPrivate();
    applyScene();
    renderEmotion();
    renderLivingUI();
    renderProfiles();
    renderWakeWords();
    buildRig();
    applyDisplaySettings(false);
    applyPoster();
    bindMeterInitial();

    // Timer: active_window-Überwachung + stündliche Lichtstimmungs-Aktualisierung
    setInterval(activeWindowTick, 1000);
    setInterval(function () { if (settings.timeMood === 'auto') applyScene(); }, 600000);
    setInterval(function () { if (settings.scene3dAuto && !document.hidden) applyAutoScene(false); }, 300000);
    setInterval(function () { if (settings.apartmentWorld) applyWorldDayLight(false); }, 60000);
    setInterval(function () { if (settings.apartmentWorld && State.ui.controlOpen && State.ui.controlTab === 'environment') renderWorldPanel(); }, 2500);

    // UI-Zustand periodisch nachziehen (leichte Timer für relative Statusanzeigen)
    setInterval(function () {
      if (!State.token) return;
      updateStatusPill(); renderSettingsStatus(); updateMicUI();
    }, 1500);
    setInterval(function () {
      if (!document.hidden && SW_STATE.reg) checkSWUpdate(SW_STATE.reg, false);
    }, 60000);
    try { document.documentElement.setAttribute('data-build', CLIENT_BUILD); } catch (e) {}

    var hashCode = parseHashCode();
    if (hashCode && els.pairCode) els.pairCode.value = hashCode;

    if (State.token) {
      State.paired = true;
      State.appStarted = true;
      showUnlockOverlay('start');
      probeAssets();
      fetchConfig();
      wsConnect();
      syncSessionCookie();   // upgrade existing paired devices to the durable HttpOnly session cookie
    } else {
      // No localStorage token (new device or iOS storage eviction): try the HttpOnly session cookie.
      // If the server is temporarily unreachable, show the cached UI with "Verbinde…" instead of asking for a token.
      State.authPending = true;
      tryRestoreSession({});
    }
    registerSW();
    updateAll();
    onFsChange();
  }

  function scheduleAssetPrefetch() {
    if (PREFETCH.started) return;
    PREFETCH.started = true;
    if (navigator.onLine === false) { PREFETCH.started = false; return; }
    var conn = navigator.connection || navigator.mozConnection || navigator.webkitConnection;
    if (conn && conn.saveData) return;
    var queue = LOOK_PERSPECTIVES.concat(SCENE_PERSPECTIVES).filter(function (pp) { return pp !== State.persp.current; });
    var run = function () {
      if (!queue.length || !rig || typeof rig.prefetch !== 'function' || !hasAuth() || navigator.onLine === false) return;
      // Never compete with a live spoken turn (network/decode/main-thread jank); only cache at idle.
      if ((State.turn && State.turn.active) || State.sessionState !== 'idle' || State.ws !== 'online') { setTimeout(run, 1500); return; }
      var pp = queue.shift();
      Promise.resolve(rig.prefetch(pp, atlasUrlFor(pp))).catch(function () {}).then(function () { setTimeout(run, 1200); });
    };
    setTimeout(run, 5000);
  }

  function startAuthorizedUI() {
    hidePairing();
    State.paired = true;
    if (!State.appStarted) {
      State.appStarted = true;
      showUnlockOverlay('start');
      probeAssets();
      fetchConfig();
      wsConnect();
      updateAll();
    } else {
      fetchConfig();
      if (!WS.sock || WS.sock.readyState > 1) { WS.backoffIdx = 0; wsConnect(); }
    }
  }

  function scheduleAuthRetry() {
    if (AUTH.retryTimer || !State.authPending) return;
    AUTH.retryTimer = setTimeout(function () {
      AUTH.retryTimer = 0;
      if (!hasAuth() && State.authPending) tryRestoreSession({});
    }, 1200);
  }

  function tryRestoreSession(opts) {
    opts = opts || {};
    if (AUTH.checking) return Promise.resolve(false);
    AUTH.checking = true;
    if (AUTH.retryTimer) { clearTimeout(AUTH.retryTimer); AUTH.retryTimer = 0; }
    var headers = {};
    if (State.token) headers['Authorization'] = 'Bearer ' + State.token;
    return fetch('/api/auth/session', { headers: headers, cache: 'no-store', credentials: 'same-origin' })
      .then(function (res) {
        if (res.status === 401 || res.status === 403) return { authenticated: false };
        if (!res.ok) throw new Error('http ' + res.status);
        return res.json();
      })
      .then(function (data) {
        AUTH.checking = false;
        if (data && data.authenticated && data.role === 'device') {
          State.cookieAuth = true; State.paired = true; State.authPending = false; State.authChecked = true;
          WS.manual = false;
          startAuthorizedUI();
          return true;
        }
        if (data && data.authenticated && data.role === 'admin') return false;
        // The server explicitly answered: no valid token and no valid cookie -> pairing/token overlay is correct.
        State.cookieAuth = false; State.paired = false; State.authPending = false; State.authChecked = true;
        if (State.token) { State.token = ''; storeDel(TOKEN_KEY); }
        clearSession(); State.ws = 'offline'; WS.manual = true;
        updateAll();
        if (!opts.silent) showPairing(opts.message || '');
        return false;
      })
      .catch(function () {
        AUTH.checking = false;
        // Server starting/unreachable: keep cached app shell visible, never ask for a token here; retry quietly.
        State.authPending = true; State.paired = false;
        if (!State.appStarted) probeAssets();
        setConn('reconnecting');
        updateAll();
        scheduleAuthRetry();
        return false;
      });
  }

  function syncSessionCookie() {
    if (!State.token) return;
    fetch('/api/auth/session', { headers: { 'Authorization': 'Bearer ' + State.token }, cache: 'no-store', credentials: 'same-origin' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (data) {
        if (data && data.authenticated === true) { State.cookieAuth = true; return; }
        if (data && data.authenticated === false && !State.cookieAuth) {
          handleAuthFailure('Deine Sitzung ist abgelaufen oder das Gerät wurde widerrufen. Bitte koppel das Gerät erneut.');
        }
      }).catch(function () {});
  }

  function bindMeterInitial() {
    if (!els.voiceMeter) return;
    var bars = els.voiceMeter.getElementsByTagName('i');
    for (var i = 0; i < bars.length; i++) bars[i].style.transform = 'scaleY(0.2)';
  }

  // Read-only diagnostics hook for automated UI tests (no mutation surface).
  try {
    window.__mateoDiag = function () { return State.diag.events.slice(); };
    window.__mateoDebugPose = function (clip, scene, frac, opts) {
      try {
        if (!jannikPortrait || !jannikPortrait.debugPose) return null;
        jannikPortrait.setDebugPaused(true);
        return jannikPortrait.debugPose(clip, scene, frac, opts || {});
      } catch (e) { return { error: String(e && e.message || e) }; }
    };
    window.__mateoDebugResume = function () {
      try { if (jannikPortrait && jannikPortrait.setDebugPaused) jannikPortrait.setDebugPaused(false); return true; } catch (e) { return false; }
    };
    window.__mateoDebugResetCamera = function () {
      try { if (jannikPortrait) jannikPortrait._camDist = 0; return true; } catch (e) { return false; }
    };
    window.__mateoDebugResumeLiving = function () {
      try { resumeLivingAfterTurn(); return true; } catch (e) { return false; }
    };
    window.__mateoDebugClient = function () {
      try { return jannikPortrait || null; } catch (e) { return null; }
    };
    window.__mateoDebugWorld = function () {
      try {
        try { syncWorldClientActorPositions(); } catch (e0) {}
        var m = (jannikPortrait && typeof jannikPortrait.getApartmentMetrics === 'function') ? jannikPortrait.getApartmentMetrics() : { active: false };
        return { enabled: !!(settings.apartmentWorld && jannikPortrait && jannikPortrait.apartmentMode), settings: { apartmentWorld: !!settings.apartmentWorld, cameraMode: settings.cameraMode || 'auto', ambientSound: !!settings.ambientSound },
          state: JSON.parse(JSON.stringify(State.world.actors)), focusRoom: State.world.focusRoom, cameraMode: State.world.cameraMode,
          dayPhase: State.world.dayPhase, dayHour: State.world.dayHour, audioPlaying: !!(State.world.audio && State.world.audio.playing),
          metrics: m, gridReady: !!worldGridCache };
      } catch (e) { return { error: String(e && e.message || e) }; }
    };
    window.__mateoDebugWorldTravel = function (actorKey, roomOrScene) {
      try {
        if (!apartmentWorldEnabled()) return { ok: false, reason: 'apartmentWorld off' };
        var plan = worldPlanManual(actorKey || 'primary', roomOrScene || 'living', '', '');
        if (!plan) return { ok: false, reason: 'no route' };
        var plans = {}; plans[actorKey || 'primary'] = plan;
        worldTravelActors(plans, null, function () { renderWorldPanel(); });
        return { ok: true, plan: plan };
      } catch (e) { return { ok: false, error: String(e && e.message || e) }; }
    };
    window.__mateoDebugProps = function () {
      try { return jannikPortrait && jannikPortrait.getPropMetrics ? jannikPortrait.getPropMetrics() : null; } catch (e) { return null; }
    };
    window.__mateoDebugBathFit = function (actor) {
      try { return jannikPortrait && jannikPortrait.getBathFitMetrics ? jannikPortrait.getBathFitMetrics(actor || 'primary') : null; } catch (e) { return null; }
    };
    window.__mateoDebugSceneFit = function (actor) {
      try { return jannikPortrait && jannikPortrait.getSceneFitMetrics ? jannikPortrait.getSceneFitMetrics(actor || 'primary') : null; } catch (e) { return null; }
    };
    window.__mateoDebugFurnitureScan = function (clips, scene, fracs, actor) {
      try {
        if (!jannikPortrait) return null;
        if (actor === 'companion') return jannikPortrait.scanCompanionFurniture ? jannikPortrait.scanCompanionFurniture(clips, scene, fracs) : null;
        return jannikPortrait.scanFurniture ? jannikPortrait.scanFurniture(clips, scene, fracs) : null;
      } catch (e) { return { error: String(e && e.message || e) }; }
    };
    window.__mateoDebug = function () {
      return {
        build: CLIENT_BUILD, visualAvatar: settings.visualAvatar, avatar3dMigrated: !!settings.avatar3dMigrated, outputMode: settings.outputMode,
        swControlled: !!(navigator.serviceWorker && navigator.serviceWorker.controller),
        voiceMode: State.voice.mode, activeDeadlineLeftMs: Math.round(State.voice.activeDeadline - nowMs()),
        rec: State.rec ? { kind: State.rec.kind, via: State.rec.via, ageMs: Math.round(nowMs() - State.rec.startedAt), samples: State.rec.samples } : null,
        sessionState: State.sessionState, turnActive: isTurnActive(), playback: { startedAt: State.playback.startedAt, endedAt: State.playback.endedAt, videoPlaying: State.playback.videoPlaying },
        vad: { speechSince: State.vad.speechSince, silenceSince: State.vad.silenceSince, bargeSince: State.vad.bargeSince, noiseFloor: State.vad.noiseFloor },
        ws: State.ws, ready: State.ready, cookieAuth: State.cookieAuth, authPending: State.authPending, authChecked: State.authChecked, paired: State.paired,
        persp: State.persp.current, outfit: settings.outfit, displayMode: settings.displayMode, isPrivate: State.isPrivate,
        avatarOutfit: outfitForAvatar(settings.visualAvatar), controlOpen: !!State.ui.controlOpen, controlTab: State.ui.controlTab || 'avatar',
        requiredOutfits: JSON.parse(JSON.stringify(State.requiredOutfits || {})),
        outfitsByAvatar: JSON.parse(JSON.stringify(settings.outfitsByAvatar || {})),
        livingOutfits: JSON.parse(JSON.stringify(settings.livingOutfits || {})),
        autoOutfits: JSON.parse(JSON.stringify(State.autoOutfits || {})),
        companionOutfit: companionAvatar() ? outfitForAvatar(companionAvatar()) : '',
        companionAvatar: companionAvatar(),
        companionLoadedOutfit: jannikPortrait && jannikPortrait.companion && jannikPortrait.companion.loadedOutfit ? jannikPortrait.companion.loadedOutfit : '',
        pairContacts: (jannikPortrait && jannikPortrait.getPairContactMetrics) ? jannikPortrait.getPairContactMetrics() : [],
        gallerySections: galleryOptions('library_sections').map(function (x) { return x.id; }),
        unassignedCount: galleryOptions('movements').filter(function (m) { return m.section === 'unassigned'; }).length,
        scene3d: activeScene, shower: showerMode, cylinder: !!virtualCylinderOn, lastActivity: State.ui.lastActivityId || '',
        apartmentWorld: !!(settings.apartmentWorld && jannikPortrait && jannikPortrait.apartmentMode),
        presentationMode: !!settings.presentationMode, presentationBackground: settings.presentationBackground,
        clientPresentation: !!(jannikPortrait && jannikPortrait.presentationMode),
        world: (function () { try { return window.__mateoDebugWorld ? window.__mateoDebugWorld() : null; } catch (e) { return null; } })(),
        sceneEffect: (jannikPortrait && jannikPortrait.sceneEffect) || sceneEffectMode || '',
        poseMetrics: (jannikPortrait && jannikPortrait.getPoseMetrics) ? jannikPortrait.getPoseMetrics() : null,
        companion: (jannikPortrait && jannikPortrait.getCompanionMetrics) ? jannikPortrait.getCompanionMetrics() : null,
        duo: (jannikPortrait && jannikPortrait.getDuoMetrics) ? jannikPortrait.getDuoMetrics() : null,
        livingCompanionCurrent: State.living.companionCurrent || null,
        livingPair: State.living.pair || '', livingPairCount: State.living.pairCount || 0,
        livingPairsLoaded: !!State.living.pairLoaded,
        duoConversation: { convId: State.duo.convId || '', speaking: State.duo.speaking || '',
          log: (State.duo.log || []).slice(-8), lastSpeech: State.duo.lastSpeech || null,
          companionEmotion: State.duo.companionEmotion || null, activeSources: (State.duo.sources || []).length },
        duoState: State.duo.state || null,
        socialState: State.social.state || null,
        socialFeed: (State.social.feed || []).slice(-8),
        socialPlan: (State.social.state && State.social.state.plan) || null,
        companionLipActive: !!(jannikPortrait && jannikPortrait.companion && jannikPortrait.companion.segments && jannikPortrait.companion.segments.length),
        primaryLipActive: !!(jannikPortrait && jannikPortrait.segments && jannikPortrait.segments.length),
        lastSceneError: (jannikPortrait && jannikPortrait.lastSceneError) || '',
        props: (jannikPortrait && jannikPortrait.getPropMetrics) ? jannikPortrait.getPropMetrics() : null,
        propManifestVersion: (jannikPortrait && jannikPortrait._propManifest && jannikPortrait._propManifest.version) || '',
        propScreenDraws: (jannikPortrait && jannikPortrait._propRigs) ? Object.keys(jannikPortrait._propRigs).length : 0,
        showerOn: !!(jannikPortrait && jannikPortrait.showerOn),
        razorVisible: !!(jannikPortrait && jannikPortrait.razorGroup && jannikPortrait.razorGroup.visible),
        bathFxVisible: !!(jannikPortrait && jannikPortrait.bathFx && jannikPortrait.bathFx.visible),
        sceneNames: jannikPortrait && jannikPortrait.sceneGroups ? Object.keys(jannikPortrait.sceneGroups) : [],
        galleryCounts: { avatars: galleryOptions('avatars').length, movements: galleryOptions('movements').length, privateMovements: galleryOptions('private_movements').length, categories: galleryOptions('activity_categories').length },
        livingMode: State.living.mode, livingMusic: !!State.living.music, livingPhase: State.living.phase || '', livingPhaseLabel: State.living.phaseLabel || '',
        livingActivity: State.living.current && State.living.current.id ? State.living.current.id : '', livingActivityName: State.living.current && State.living.current.name ? State.living.current.name : '',
        livingPlanCount: (State.living.plan || []).length, livingManualHold: State.living.manualHoldUntil > Date.now(),
        livingMusicOn: !!State.living.musicTimer, livingNatural: !!State.living.naturalTimer,
        livingHa: State.living.ha || {}, livingCompanions: (State.living.companions || []).length,
        livingShared: !!(State.living.current && State.living.current.shared), livingCompanion: State.living.companion || '',
        livingPlaylist: (State.living.playlist || []).slice(), livingBpm: State.living.bpm || 0,
        livingVariants: (State.living.activeVariants || []).slice(),
        livingVariantSession: State.living.variantSession || '',
        livingVariantCurrentId: State.living.variantCurrentId || '',
        livingVariantName: State.living.variantName || '',
        livingVariantSwitches: State.living.variantSwitches || 0,
        scene3dAuto: !!settings.scene3dAuto,
        pairSync: jannikPortrait && jannikPortrait.getPairSyncMetrics ? jannikPortrait.getPairSyncMetrics() : null,
        presentAvatars: [settings.visualAvatar].concat(State.living.companion ? [State.living.companion] : []),
        modelCacheCount: jannikPortrait && jannikPortrait.modelCache ? Object.keys(jannikPortrait.modelCache).length : 0,
        rendererMemory: jannikPortrait && jannikPortrait.renderer && jannikPortrait.renderer.info ? {
          geometries: jannikPortrait.renderer.info.memory.geometries, textures: jannikPortrait.renderer.info.memory.textures,
          calls: jannikPortrait.renderer.info.render ? jannikPortrait.renderer.info.render.calls : 0,
          triangles: jannikPortrait.renderer.info.render ? jannikPortrait.renderer.info.render.triangles : 0 } : null,
        jsHeapMB: (window.performance && performance.memory) ? Math.round(performance.memory.usedJSHeapSize / 104857.6) / 10 : null,
        livingClient: !!(jannikPortrait && jannikPortrait.living),
        currentClip: jannikPortrait && jannikPortrait.currentClip ? jannikPortrait.currentClip : (jannikPortrait && jannikPortrait.director ? jannikPortrait.director.clip : ''),
        playingClip: jannikPortrait && jannikPortrait.action && jannikPortrait.action.getClip ? jannikPortrait.action.getClip().name : '',
        actionTime: jannikPortrait && jannikPortrait.action ? Number(jannikPortrait.action.time || 0) : 0,
        actionRunning: !!(jannikPortrait && jannikPortrait.action && jannikPortrait.action.isRunning && jannikPortrait.action.isRunning()),
        missingClip: jannikPortrait && jannikPortrait.missingClip ? jannikPortrait.missingClip : '',
        clipError: jannikPortrait && jannikPortrait.lastClipError ? String(jannikPortrait.lastClipError) : '',
        directorAction: jannikPortrait && jannikPortrait.director && jannikPortrait.director.action ? jannikPortrait.director.action.clip : '',
        directorPending: jannikPortrait && jannikPortrait.director && jannikPortrait.director.pending ? jannikPortrait.director.pending.clip : '',
        jannikActive: !!(jannikPortrait && jannikPortrait.active), jannikFps: jannikPortrait && jannikPortrait.fps ? jannikPortrait.fps : 0,
        loadedAvatar: jannikPortrait && jannikPortrait.loadedAvatar ? jannikPortrait.loadedAvatar : '',
        loadedOutfit: jannikPortrait && jannikPortrait.loadedOutfit ? jannikPortrait.loadedOutfit : '',
        clipCount: jannikPortrait && jannikPortrait.clipMap ? Object.keys(jannikPortrait.clipMap).length : 0,
        actionTime: jannikPortrait && jannikPortrait.action ? (Math.round(jannikPortrait.action.time * 1000) / 1000) : 0,
        poseSignature: (function () { try { if (!jannikPortrait || !jannikPortrait.bones) return 0; var sum = 0; for (var bk in jannikPortrait.bones) { var q = jannikPortrait.bones[bk].quaternion; sum += q.x * 1.1 + q.y * 1.3 + q.z * 1.7 + q.w * 0.9; } return Math.round(sum * 1000) / 1000; } catch (e) { return 0; } })(),
        clientCylinder: !!(jannikPortrait && jannikPortrait.virtualCylinder), clientActive: !!(jannikPortrait && jannikPortrait.active),
        cylH: jannikPortrait && jannikPortrait.cylH ? jannikPortrait.cylH : 0,
        cylD: jannikPortrait && jannikPortrait.cylD ? jannikPortrait.cylD : 0,
        rootScale: jannikPortrait && jannikPortrait.root ? Math.round(jannikPortrait.root.scale.x * 1000) / 1000 : 0,
        cameraPos: jannikPortrait && jannikPortrait.camera ? [Math.round(jannikPortrait.camera.position.x*100)/100, Math.round(jannikPortrait.camera.position.y*100)/100, Math.round(jannikPortrait.camera.position.z*100)/100] : null,
        cameraDist: jannikPortrait && jannikPortrait._camDist != null ? Math.round(jannikPortrait._camDist*100)/100 : 0,
        cameraMinDist: jannikPortrait && jannikPortrait._camMinDist != null ? Math.round(jannikPortrait._camMinDist*100)/100 : 0,
        cameraFocus: jannikPortrait ? [Math.round((jannikPortrait._viewFocusX || 0)*100)/100, Math.round((jannikPortrait._viewFocusZ || 0)*100)/100, Math.round((jannikPortrait._viewCamYaw || 0)*100)/100] : null,
        lastBounds: jannikPortrait && jannikPortrait._lastBounds ? jannikPortrait._lastBounds : null,
        sceneAnchor: jannikPortrait && jannikPortrait._sceneAnchorCurrent ? { key: jannikPortrait._sceneAnchorCurrent.key, x: jannikPortrait._sceneAnchorCurrent.x, z: jannikPortrait._sceneAnchorCurrent.z, yaw: jannikPortrait._sceneAnchorCurrent.yaw } : null,
        cameraAspect: jannikPortrait && jannikPortrait.camera ? Math.round(jannikPortrait.camera.aspect*1000)/1000 : 0,
        view: jannikPortrait && jannikPortrait.view ? jannikPortrait.view : '',
        rigPersp: rig ? rig.persp : null, rigBaseUrl: rig ? rig.baseUrl : null, rigSprites: rig && rig.sprites ? Object.keys(rig.sprites).length : 0, rigLoaded: !!(rig && rig.loaded), rigAtlasUrl: rig ? rig.atlasUrl : null,
        level: State.mic.level, unlocked: State.unlocked, hidden: document.hidden, bargeIn: settings.bargeIn, transcribing: State.transcribing,
        micReady: !!State.mic.processor, noiseFloor: State.vad.noiseFloor, wakeCooldownLeftMs: Math.round(State.wakeCooldownUntil - nowMs()),
        micCtxState: audioCtx ? audioCtx.state : 'none', micMode: State.mic.captureMode, analyserRms: (function(){try{return readAnalyserRms();}catch(e){return -1;}})(), micTracks: State.mic.stream && State.mic.stream.getAudioTracks ? State.mic.stream.getAudioTracks().map(function(t){return t.readyState + ':' + t.enabled + ':' + t.muted;}) : null, micSmooth: State.mic.smoothLevel, wakeEnabled: !!State.wake.enabled, wakeAuto: !!settings.wakeAuto, handsFree: !!settings.handsFree,
        procRms: State.mic.procRms, procAgeMs: State.mic.procAt ? Math.round(nowMs() - State.mic.procAt) : null, procCount: State.mic.procCount || 0, threshold: Math.round(vadThreshold() * 10000) / 10000, rmsSource: State.vad.rmsSource || '', peakRms: State.vad.peakRms || 0, acquiring: !!State.mic.acquiring, diagLast: State.diag.events.slice(-30), pendingWakeCommand: !!(State.voice.pendingWakeCommand && State.voice.pendingWakeCommand.text), wakeGreetingActive: !!State.voice.wakeTurnId, attachedAgeMs: State.mic.attachedAt ? Math.round(nowMs() - State.mic.attachedAt) : null, audioSession: (typeof navigator !== 'undefined' && navigator.audioSession) ? String(navigator.audioSession.type || '') : 'none'

      };
    };
  } catch (e) {}

  if (document.readyState === 'loading') on(document, 'DOMContentLoaded', boot);
  else boot();

})();
