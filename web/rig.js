/* Visible AI – Mateo Avatar-Rig (Canvas 2D, ES2017-kompatibel, keine Abhängigkeiten)
 *
 * Lädt /static/rig/atlas.json, das Basisbild (atlas.base) und die Sprite-Layer (WebP mit Alpha,
 * Fallback PNG/JPEG) und zeichnet eine fotorealistische 1024er-Basis mit:
 *   - Visem-Layern aus der Server-Timeline (schneller Angriff, kurzes Abklingen, max. 2 Layer,
 *     amplitudengeführt: Lippen schließen zwischen Silben/Wörtern)
 *   - Blinzeln (variable Intervalle ~2–7 s, asymmetrisch 150–220 ms, gelegentlich Doppel-/Langblinzeln)
 *   - Blickfixation/Sakkaden (Kamera-Fixation, kurze Sakkaden mit 40–55 ms Ein-/Ausblendung)
 *   - Mimik (Brauen heben bei Betonung, Denken, Wake-Reaktion; emotionale Gewichtung)
 *   - Idle-Bewegung über kritisch gedämpfte Federn (langsame Drift, Atmung, Aufmerksamkeits-Shifts,
 *     betonungsgetriebene Nicker statt Silben-Oszillation) – ruhig und anatomisch begrenzt
 *   - wakeReaction(): aufmerksamer Blick, schnelles Doppelblinzeln, Kopf heben/neigen
 *
 * Audio-Sync: addTimeline(timeline, startCtxTime, duration, clockFn) – die Mundbewegung wird
 * ausschließlich aus der AudioContext-Zeit (clockFn) abgeleitet, nie aus Wanduhr-Timern.
 *
 * Performance: requestAnimationFrame läuft nur, wenn die App es über setActive(true) erlaubt;
 * idle ~30 fps (lowPower 22 fps), sobald Timelines aktiv sind 60 fps; Pause bei document.hidden.
 */
(function (global) {
  'use strict';

  var VISEMES = ['A', 'E', 'I', 'O', 'U', 'M', 'F', 'L', 'S', 'SCH', 'W', 'K', 'N', 'D'];
  var SRC_W = 1024;
  var SRC_H = 1024;
  var MOTION_KEYS = ['tilt', 'sway', 'nod', 'blink_ms', 'gaze', 'energy', 'lean', 'smile'];
  var DEFAULT_MOTION = { tilt: 0.35, sway: 0.30, nod: 0.25, blink_ms: 4200, gaze: 0.30, energy: 0.35, lean: 0.15, smile: 0.45 };
  var ATTACK_S = 0.028;
  var RELEASE_S = 0.042;
  var CROSSFADE_S = 0.034;
  var MAX_LAYERS = 2;
  var SPRING_K = 42.0;          // rad/s -> ruhige, Settling ~0.6 s
  var SPRING_ZETA = 0.92;       // leicht überdämpft, kein Überschwingen
  var SCALE_SPRING_K = 26.0;

  function clamp(v, a, b) { return v < a ? a : (v > b ? b : v); }
  function rand(a, b) { return a + Math.random() * (b - a); }
  function smooth(t) { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); }
  function perfNow() { return (global.performance && global.performance.now) ? global.performance.now() / 1000 : Date.now() / 1000; }
  function has(o, k) { return Object.prototype.hasOwnProperty.call(o, k); }
  function normalizeUrl(u) {
    if (!u) return '';
    if (/^(https?:|data:|blob:|\/)/i.test(u)) return u;
    return '/' + u;
  }

  function loadImage(url) {
    return new Promise(function (resolve, reject) {
      var img = new Image();
      img.onload = function () { resolve(img); };
      img.onerror = function () { reject(new Error('Bild konnte nicht geladen werden: ' + url)); };
      img.decoding = 'async';
      img.src = url;
    });
  }

  /** Asymmetrischer Blink: zügiges Schließen (30 %), kurzes Halten, etwas langsameres Öffnen. */
  function blinkPulse(t, start, dur) {
    if (!dur || t < start || t > start + dur) return 0;
    var p = (t - start) / dur;
    if (p < 0.30) return smooth(p / 0.30);
    if (p < 0.44) return 1;
    return 1 - smooth((p - 0.44) / 0.56);
  }

  /** Blick-Sakkade: schneller Sprung (40 ms), Fixation, schnelle Rückkehr (55 ms). */
  function gazeAlpha(t, g) {
    if (!g.dir) return 0;
    var d = t - g.start;
    if (d < 0) return 0;
    var outS = 0.055;
    if (d < 0.040) return smooth(d / 0.040);
    if (d < g.holdS) return 1;
    if (d < g.holdS + outS) return 1 - smooth((d - g.holdS) / outS);
    return 0;
  }

  /* ------------------------------------------------------------------ Konstruktor */
  function AvatarRig(canvas, options) {
    options = options || {};
    this.canvas = canvas || null;
    this.ctx = null;
    if (this.canvas) {
      try { this.ctx = this.canvas.getContext('2d', { alpha: false }); } catch (e) { this.ctx = this.canvas.getContext('2d'); }
    }
    this.lowPower = !!options.lowPower;
    this.onFirstFrame = options.onFirstFrame || null;

    this.srcW = SRC_W;
    this.srcH = SRC_H;
    this.detail = 1;          // interne Renderauflösung (1 = 1024, PiP z.B. 0.62)
    this.ctxScale = 1;

    this.base = null;
    this.baseUrl = '';
    this.atlas = null;
    this.sprites = {};        // name -> { img, x, y, w, h }
    this.loaded = false;
    this.failed = false;
    this.firstFrameDone = false;
    this.outfit = '';         // nur Datenfeld (Server kann Outfit per set_client setzen)
    this.scene = 'living';
    this.persp = 'face';
    this.cache = {};          // Atlas-Cache je Perspektive
    this._perspToken = 0;
    this.envImg = null;       // separate Umgebungsebene (Szenen-Atlas)
    this.charImg = null;      // separater Charakter-Cutout (Szenen-Atlas)
    this.motionProfile = null;

    // Audio-Clock & Timelines
    this.clockFn = null;
    this.segments = [];       // [{ start, end, duration, visemes, amp }]

    // Emotion / Motion
    this.motion = copyMotion(DEFAULT_MOTION);
    this.motionTarget = copyMotion(DEFAULT_MOTION);
    this.activity = 'idle';   // idle | listening | thinking | speaking

    // Gespeicherte Bewegungszustände (kritisch gedämpfte Federn)
    this.mo = { rot: 0, rotV: 0, tx: 0, txV: 0, ty: 0, tyV: 0, sc: 0, scV: 0 };
    this.att = { nextAt: 0, rot: 0, tx: 0, ty: 0 };
    this.emphasis = { env: 0, pulse: 0, lastNod: -10, armed: true };

    // Viseme-Gewichte
    this.weights = {};
    this.targets = {};
    this.layers = [];
    for (var i = 0; i < VISEMES.length; i++) { this.weights[VISEMES[i]] = 0; this.targets[VISEMES[i]] = 0; }
    this.lastWeightAt = 0;

    // Blinzeln / Blick / Brauen / Reaktion
    this.blink = { start: -10, dur: 0.18, secondAt: 0, nextAt: 0 };
    this.gaze = { start: -10, dir: 0, holdS: 0.6, nextAt: 0 };
    this.brow = { start: -10, dur: 0.5, nextAt: 0 };
    this.browWeight = 0;
    this.reactionStart = -10;
    this.reactionUntil = -10;

    // Loop
    this.active = false;
    this.paused = false;
    this.raf = 0;
    this.lastPerf = 0;
    this._boundTick = this._tick.bind(this);

    this.resetTimers(perfNow());
  }

  function copyMotion(src) {
    var m = {};
    for (var i = 0; i < MOTION_KEYS.length; i++) { var k = MOTION_KEYS[i]; m[k] = (typeof src[k] === 'number') ? src[k] : DEFAULT_MOTION[k]; }
    return m;
  }

  AvatarRig.prototype.resetTimers = function (t) {
    this.blink.start = -10; this.blink.secondAt = 0;
    this.blink.nextAt = t + rand(1.0, 2.8);                 // erster Blink etwas früher, dann variabel
    this.gaze.start = -10; this.gaze.dir = 0;
    this.gaze.nextAt = t + rand(2.6, 5.0);
    this.brow.start = -10; this.browWeight = 0;
    this.brow.nextAt = t + rand(3.2, 6.2);
    this.att.nextAt = t + rand(2.8, 5.5); this.att.rot = 0; this.att.tx = 0; this.att.ty = 0;
    this.emphasis.env = 0; this.emphasis.pulse = 0; this.emphasis.lastNod = -10; this.emphasis.armed = true;
  };

  /* ------------------------------------------------------------------ Laden */
  AvatarRig.prototype._fetchAtlas = function (atlasUrl) {
    atlasUrl = atlasUrl || '/static/rig/atlas.json';
    return fetch(atlasUrl, { cache: 'no-cache' }).then(function (res) {
      if (!res.ok) throw new Error('Atlas nicht erreichbar');
      return res.json();
    }).then(function (atlas) {
      atlas = atlas || {};
      var srcW = Number(atlas.width) || SRC_W;
      var srcH = Number(atlas.height) || SRC_H;

      // Basisbild: Atlas-Basis zuerst, danach Fallback auf das Gesichts-Portrait
      var bases = [];
      if (atlas.base) bases.push(normalizeUrl(atlas.base));
      ['/static/avatar/mateo.jpg'].forEach(function (u) { if (bases.indexOf(u) < 0) bases.push(u); });
      var tryBase = function (idx) {
        if (idx >= bases.length) return Promise.reject(new Error('Kein Basisbild verfügbar'));
        return loadImage(bases[idx]).then(function (img) { return { img: img, url: bases[idx] }; }, function () { return tryBase(idx + 1); });
      };

      // Sprites einsammeln: Viseme + blink + gaze_left + gaze_right
      var defs = [];
      var spr = atlas.sprites || {};
      for (var k in spr) { if (has(spr, k) && spr[k] && spr[k].file) defs.push({ name: k, info: spr[k] }); }
      ['blink', 'gaze_left', 'gaze_right'].forEach(function (k) { if (atlas[k] && atlas[k].file) defs.push({ name: k, info: atlas[k] }); });

      var loadSprite = function (def) {
        var file = normalizeUrl(def.info.file);
        var stem = file.replace(/\.(webp|png|jpe?g)$/i, '');
        var candidates = [file];
        if (/\.webp$/i.test(file)) candidates.push(stem + '.png', stem + '.jpg');
        var tryOne = function (idx) {
          if (idx >= candidates.length) return Promise.resolve(null);
          return loadImage(candidates[idx]).then(function (img) {
            var natW = img.naturalWidth || img.width || def.info.w || 0;
            var natH = img.naturalHeight || img.height || def.info.h || 0;
            return {
              name: def.name, img: img,
              x: Number(def.info.x) || 0, y: Number(def.info.y) || 0,
              w: Number(def.info.w) || natW, h: Number(def.info.h) || natH
            };
          }, function () { return tryOne(idx + 1); });
        };
        return tryOne(0);
      };

      // Optionale Ebenen: Umgebung + Charakter-Cutout (Szenen-Atlas)
      var layerLoad = function (u) {
        if (!u) return Promise.resolve(null);
        return loadImage(normalizeUrl(u)).then(function (img) { return img; }, function () { return null; });
      };

      return Promise.all([tryBase(0), Promise.all(defs.map(loadSprite)), layerLoad(atlas.env), layerLoad(atlas.char)]).then(function (results) {
        var sprites = {};
        var loadedSprites = results[1];
        for (var i = 0; i < loadedSprites.length; i++) {
          var s = loadedSprites[i];
          if (s) sprites[s.name] = s;
        }
        return {
          atlas: atlas, atlasUrl: atlasUrl,
          base: results[0].img, baseUrl: results[0].url,
          sprites: sprites,
          envImg: results[2], charImg: results[3],
          srcW: srcW, srcH: srcH,
          motionProfile: (atlas.motion && typeof atlas.motion === 'object') ? atlas.motion : null
        };
      });
    });
  };

  AvatarRig.prototype._applyState = function (state) {
    this.atlas = state.atlas;
    this.atlasUrl = state.atlasUrl;
    this.base = state.base;
    this.baseUrl = state.baseUrl;
    this.sprites = state.sprites;
    this.envImg = state.envImg;
    this.charImg = state.charImg;
    this.srcW = state.srcW;
    this.srcH = state.srcH;
    this.motionProfile = state.motionProfile;
    this.loaded = true;
    this.failed = false;
    this.configureCanvas();
    this.resetTimers(perfNow());
    this.renderStatic(perfNow());
    return { baseUrl: this.baseUrl, sprites: Object.keys(this.sprites), width: this.srcW, height: this.srcH };
  };

  AvatarRig.prototype.load = function (atlasUrl) {
    var self = this;
    atlasUrl = atlasUrl || '/static/rig/atlas.json';
    return this._fetchAtlas(atlasUrl).then(function (state) {
      self.persp = 'face';
      self.cache['face|' + atlasUrl] = state;
      return self._applyState(state);
    }).catch(function (err) {
      self.failed = true;
      throw err;
    });
  };

  /** Perspektive wechseln: lädt (und cacht) das zugehörige Vollbild-Atlas. */
  AvatarRig.prototype.setPerspective = function (persp, atlasUrl) {
    var self = this;
    persp = persp || 'face';
    if (persp === 'face') atlasUrl = atlasUrl || '/static/rig/atlas.json';
    else atlasUrl = atlasUrl || ('/static/rig/' + persp + '/atlas.json');
    var key = persp + '|' + atlasUrl;
    if (this.persp === persp && this.atlasUrl === atlasUrl && this.loaded) {
      return Promise.resolve({ baseUrl: this.baseUrl, sprites: Object.keys(this.sprites), width: this.srcW, height: this.srcH, cached: true });
    }
    if (this.cache[key]) {
      this.persp = persp;
      return Promise.resolve(this._applyState(this.cache[key]));
    }
    var token = ++this._perspToken;
    return this._fetchAtlas(atlasUrl).then(function (state) {
      self.cache[key] = state;
      if (token !== self._perspToken) return null;   // inzwischen andere Perspektive gewählt
      self.persp = persp;
      return self._applyState(state);
    }).catch(function (err) {
      if (persp === 'face') { self.failed = true; throw err; }
      return null;   // Szenen-Atlas fehlt: aktuelle Ansicht bleibt stehen
    });
  };

  AvatarRig.prototype.getPerspective = function () { return this.persp; };

  /** Lädt ein anderes Perspektiv-Atlas unsichtbar in den Cache (für flüssige Wechsel). */
  AvatarRig.prototype.prefetch = function (persp, atlasUrl) {
    var self = this;
    persp = persp || 'face';
    if (persp === 'face') atlasUrl = atlasUrl || '/static/rig/atlas.json';
    else atlasUrl = atlasUrl || ('/static/rig/' + persp + '/atlas.json');
    var key = persp + '|' + atlasUrl;
    if (this.cache[key]) return Promise.resolve(true);
    return this._fetchAtlas(atlasUrl).then(function (state) {
      if (!self.cache[key]) self.cache[key] = state;
      return true;
    }).catch(function () { return false; });
  };

  /* ------------------------------------------------------------------ Canvas / Detail */
  AvatarRig.prototype.setDetail = function (scale) {
    scale = clamp(Number(scale) || 1, 0.35, 1);
    if (Math.abs(scale - this.detail) < 0.01) return;
    this.detail = scale;
    this.configureCanvas();
    for (var i = 0; i < VISEMES.length; i++) { this.weights[VISEMES[i]] = 0; }
    this.lastWeightAt = 0;
    if (this.loaded) this.renderStatic(perfNow());
  };

  AvatarRig.prototype.configureCanvas = function () {
    if (!this.canvas) return;
    var w = Math.max(256, Math.round(this.srcW * this.detail));
    var h = Math.max(256, Math.round(this.srcH * this.detail));
    if (this.canvas.width !== w) this.canvas.width = w;
    if (this.canvas.height !== h) this.canvas.height = h;
    this.ctxScale = w / this.srcW;
  };

  /* ------------------------------------------------------------------ Audio-Clock & Timelines */
  AvatarRig.prototype.setClock = function (fn) { this.clockFn = (typeof fn === 'function') ? fn : null; };

  AvatarRig.prototype.audioNow = function () {
    return this.clockFn ? this.clockFn() : perfNow();
  };

  function prepareSegment(timeline, start, duration) {
    timeline = timeline || {};
    var vis = (timeline.visemes && timeline.visemes.length) ? timeline.visemes : [];
    var amp = (timeline.amp && timeline.amp.length) ? timeline.amp : null;
    var dur = Number(duration) || Number(timeline.duration) || 0;
    return { start: start, end: start + dur, duration: dur, visemes: vis, amp: amp };
  }

  AvatarRig.prototype.prune = function () {
    var an = this.audioNow();
    while (this.segments.length && this.segments[0].end <= an - 0.06) this.segments.shift();
  };

  /** Fügt einen Chunk in die Warteschlange ein (startCtxTime = AudioContext-Zeit). */
  AvatarRig.prototype.addTimeline = function (timeline, startCtxTime, duration, clockFn) {
    if (typeof clockFn === 'function') this.clockFn = clockFn;
    var seg = prepareSegment(timeline, Number(startCtxTime) || 0, duration);
    if (!(seg.duration > 0)) return;
    this.prune();
    // Doppelte Planung am selben Startpunkt ersetzen
    for (var i = this.segments.length - 1; i >= 0; i--) {
      if (Math.abs(this.segments[i].start - seg.start) < 0.03) this.segments.splice(i, 1);
    }
    this.segments.push(seg);
    this.segments.sort(function (a, b) { return a.start - b.start; });
    if (this.segments.length > 6) this.segments = this.segments.slice(this.segments.length - 6);
  };

  /** Einzel-Timeline setzen (ersetzt alle bisherigen). */
  AvatarRig.prototype.setTimeline = function (timeline, startCtxTime, duration, clockFn) {
    this.clearTimelines();
    this.addTimeline(timeline, startCtxTime, duration, clockFn);
  };

  AvatarRig.prototype.clearTimelines = function () {
    this.segments = [];
    this.lastWeightAt = 0;
  };

  AvatarRig.prototype.hasTimelines = function () {
    this.prune();
    return this.segments.length > 0;
  };

  /** 0..1, ob gerade (oder gleich) gesprochen wird – für UI/PiP. */
  AvatarRig.prototype.isTalking = function () {
    this.prune();
    if (!this.segments.length) return false;
    var an = this.audioNow();
    for (var i = 0; i < this.segments.length; i++) {
      var s = this.segments[i];
      if (an >= s.start - 0.05 && an <= s.end + 0.02) return true;
    }
    return false;
  };

  /* ------------------------------------------------------------------ Emotion / Aktivität / Wake */
  AvatarRig.prototype.setEmotion = function (motion) {
    if (!motion) return;
    for (var i = 0; i < MOTION_KEYS.length; i++) {
      var k = MOTION_KEYS[i];
      if (typeof motion[k] === 'number' && isFinite(motion[k])) {
        if (k === 'blink_ms') this.motionTarget[k] = clamp(motion[k], 2200, 7500);
        else this.motionTarget[k] = clamp(motion[k], 0, 1.4);
      }
    }
  };

  /** Grobe Gesprächsphase für Mimik/Haltung: idle | listening | thinking | speaking. */
  AvatarRig.prototype.setActivity = function (activity) {
    if (activity !== 'idle' && activity !== 'listening' && activity !== 'thinking' && activity !== 'speaking') return;
    if (this.activity === activity) return;
    this.activity = activity;
    if (activity === 'thinking') {
      // Blick kurz weg vom Gegenüber, leicht nachdenkliche Haltung – überbrückt Wartezeit natürlich
      var t = perfNow();
      this.gaze.start = t; this.gaze.dir = Math.random() < 0.5 ? -1 : 1; this.gaze.holdS = rand(0.9, 1.6); this.gaze.nextAt = t + this.gaze.holdS + rand(0.4, 1.0);
      this.blink.nextAt = Math.min(this.blink.nextAt, t + rand(0.4, 1.2));
    } else if (activity === 'speaking' || activity === 'listening') {
      // beim Sprechen/Zuhören wieder zur Kamera schauen
      if (this.gaze.dir !== 0 && activity === 'speaking') { this.gaze.holdS = Math.min(this.gaze.holdS, Math.max(0, perfNow() - this.gaze.start + 0.04)); }
    }
    this.kick();
  };

  AvatarRig.prototype.setLowPower = function (lp) { this.lowPower = !!lp; };

  /** Aufmerksamkeitsreaktion beim Wake-Word: Blick zentrieren, schnelles Doppelblinzeln, Kopf heben/neigen. */
  AvatarRig.prototype.wakeReaction = function () {
    var t = perfNow();
    this.reactionStart = t;
    this.reactionUntil = t + 1.2;
    this.gaze.dir = 0;
    this.gaze.start = -10;
    this.gaze.nextAt = t + rand(2.4, 3.8);
    this.blink.start = t + 0.04;
    this.blink.dur = 0.17;
    this.blink.secondAt = t + 0.34;
    this.blink.nextAt = t + rand(3.2, 5.0);
    this.brow.start = t + 0.02;
    this.brow.dur = 0.95;
    this.att.rot = 0; this.att.tx = 0; this.att.ty = 0;
    this.kick();
  };

  /* ------------------------------------------------------------------ Loop-Steuerung */
  AvatarRig.prototype.setActive = function (on) {
    on = !!on;
    if (this.active === on) return;
    this.active = on;
    if (on) {
      this.lastPerf = perfNow();
      this.kick();
    } else if (this.raf) {
      if (global.cancelAnimationFrame) global.cancelAnimationFrame(this.raf);
      this.raf = 0;
    }
  };

  AvatarRig.prototype.setPaused = function (paused) {
    paused = !!paused;
    if (this.paused === paused) return;
    this.paused = paused;
    if (!paused && this.active) {
      this.lastPerf = perfNow();
      this.resetIdleTimersIfStale();
      this.kick();
    } else if (paused && this.raf) {
      if (global.cancelAnimationFrame) global.cancelAnimationFrame(this.raf);
      this.raf = 0;
    }
  };

  AvatarRig.prototype.resetIdleTimersIfStale = function () {
    var t = perfNow();
    // Nach längerer Pause nicht sofort mit einem „aufgestauten“ Blink/Saccade starten
    if (this.blink.nextAt < t - 1.0) this.blink.nextAt = t + rand(0.5, 1.6);
    if (this.gaze.nextAt < t - 1.0) this.gaze.nextAt = t + rand(1.6, 3.4);
    if (this.brow.nextAt < t - 1.0) this.brow.nextAt = t + rand(2.6, 5.0);
    if (this.att.nextAt < t - 1.0) this.att.nextAt = t + rand(2.5, 5.5);
  };

  AvatarRig.prototype.kick = function () {
    if (!this.active || this.paused || this.raf) return;
    if (global.document && global.document.hidden) return;
    this.lastPerf = perfNow();
    this.raf = global.requestAnimationFrame(this._boundTick);
  };

  AvatarRig.prototype._tick = function () {
    this.raf = 0;
    if (!this.active || this.paused) return;
    if (global.document && global.document.hidden) {
      // Im Hintergrund wird nicht gezeichnet; rAF bleibt passiv geplant und läuft beim Zurückkehren weiter.
      this.lastPerf = perfNow();
      this.raf = global.requestAnimationFrame(this._boundTick);
      return;
    }
    var t = perfNow();
    var dt = clamp(t - (this.lastPerf || t), 0, 0.1);
    this.lastPerf = t;
    this.prune();
    // fps-Drossel: 60 fps nur mit aktiven Timelines, sonst 30 (lowPower 22)
    var busy = this.segments.length > 0;
    var fps = busy ? 60 : (this.lowPower ? 22 : 30);
    if (dt >= (1 / fps) - 0.0025) {
      this.drawFrame(t, dt, true);
      this.lastPerf = t;
    }
    this.raf = global.requestAnimationFrame(this._boundTick);
  };

  /* ------------------------------------------------------------------ Zeichnen */
  AvatarRig.prototype.renderStatic = function (t) {
    this.drawFrame(t || perfNow(), 0.016, false);
  };

  AvatarRig.prototype.drawFrame = function (t, dt, simulate) {
    var ctx = this.ctx;
    if (!ctx || !this.base) return;
    var SW = this.srcW, SH = this.srcH;
    var an = this.audioNow();

    // ---- 1. Aktives Audio-Segment suchen
    while (this.segments.length && this.segments[0].end <= an - 0.06) this.segments.shift();
    var seg = null;
    for (var si = 0; si < this.segments.length; si++) {
      var s = this.segments[si];
      if (an >= s.start - 0.03 && an < s.end + 0.04) { seg = s; break; }
    }
    var tl = seg ? (an - seg.start) : -1;
    var speaking = !!seg && tl >= -0.02 && tl <= seg.duration + 0.03;

    // Sprach-Envelope früh lesen: steuert Lippenspannung, Mimik und Bewegung natürlicher.
    var ampEarly = 0;
    if (seg) {
      if (seg.amp && seg.amp.length) {
        var fe = clamp(tl, 0, seg.duration) * 50;
        var ae = Math.floor(fe);
        if (ae < seg.amp.length) {
          var avE = seg.amp[ae] || 0, bvE = seg.amp[Math.min(seg.amp.length - 1, ae + 1)] || 0;
          ampEarly = clamp(avE + (bvE - avE) * (fe - ae), 0, 1);
        }
      } else if (seg.visemes.length) {
        ampEarly = 0.55;
      }
    }

    // ---- 2. Visem-Morph aus der Timeline: opaker Crossfade statt transparenter Doppel-Layer.
    // Die vorherige Mundform bleibt deckend liegen, die nächste blendet weich darüber; so scheint die
    // Basisläche (geschlossenes Lächeln) nie durch beide Patches und es entstehen keine Doppelkonturen.
    var VIS_LEAD_S = 0.022;
    var vtl = tl + VIS_LEAD_S;
    var layers = [];
    if (seg && seg.visemes.length && tl >= -0.025 && vtl <= seg.duration + 0.14) {
      var cur = null, prev = null;
      var list = seg.visemes;
      for (var i = 0; i < list.length; i++) {
        var v = list[i];
        if (vtl >= v.t0 && vtl < v.t1) cur = v;
        else if (v.t1 <= vtl) { if (!prev || v.t1 > prev.t1) prev = v; }
      }
      if (cur && has(this.sprites, cur.v)) {
        var contiguousPrev = prev && prev.v !== cur.v && has(this.sprites, prev.v) && Math.abs(cur.t0 - prev.t1) < 0.012;
        if (contiguousPrev) {
          var closedNext = (cur.v === 'M' || cur.v === 'F' || cur.v === 'W');
          var crossDur = closedNext ? 0.032 : 0.050;
          var p = clamp((vtl - cur.t0) / crossDur, 0, 1);
          var psm = 0.5 - 0.5 * Math.cos(Math.PI * p);
          if (psm < 0.975) layers.push({ name: prev.v, w: 1, alpha: 1 });
          layers.push({ name: cur.v, w: psm, alpha: psm });
        } else {
          // Wortanfang nach einer Pause: weich aus der Basisläche einblenden
          var pin = clamp((vtl - cur.t0) / 0.030, 0, 1);
          var pinS = pin * pin * (3 - 2 * pin);
          layers.push({ name: cur.v, w: pinS, alpha: pinS });
        }
      } else if (prev && has(this.sprites, prev.v)) {
        // Wortende: Mundform kurz weich in die geschlossene Basisläche ausklingen lassen
        var gap = vtl - prev.t1;
        if (gap >= 0 && gap < 0.060) {
          var q = gap / 0.060;
          var outA = 1 - q * q * (3 - 2 * q);
          if (outA > 0.02) layers.push({ name: prev.v, w: outA, alpha: outA });
        }
      }
    }
    this.layers = layers;

    // ---- 4. Emotion-Motion glätten
    var mk = simulate ? (1 - Math.exp(-dt * 2.2)) : 1;
    for (var mi = 0; mi < MOTION_KEYS.length; mi++) {
      var key = MOTION_KEYS[mi];
      this.motion[key] += (this.motionTarget[key] - this.motion[key]) * mk;
    }
    var motion = this.motion;
    var activity = speaking ? 'speaking' : (this.activity || 'idle');

    // ---- 5. Blinzeln / Blick-Sakkaden / Brauen / Aufmerksamkeit planen
    var reactEnv = 0;
    if (t >= this.reactionStart && t <= this.reactionUntil) {
      var ru = clamp((t - this.reactionStart) / (this.reactionUntil - this.reactionStart), 0, 1);
      reactEnv = Math.sin(Math.PI * ru);
    }
    if (simulate) {
      // Blinzeln: variable Intervalle (lognormal-artig), 150–220 ms, 12 % lange Blinzel, 18 % Doppelblinzeln
      if (t >= this.blink.nextAt) {
        this.blink.start = t;
        var baseMs = clamp(motion.blink_ms || 4200, 2200, 7500);
        var longBlink = Math.random() < 0.12;
        this.blink.dur = longBlink ? rand(0.24, 0.32) : rand(0.15, 0.22);
        this.blink.secondAt = (!longBlink && Math.random() < 0.18) ? t + this.blink.dur + rand(0.08, 0.16) : 0;
        this.blink.nextAt = t + clamp(baseMs * Math.exp(rand(-0.42, 0.42)) / 1000, 1.6, 8.5);
      }
      // Blick: überwiegend Kamera-Fixation; gelegentlich kurze Sakkade weg und zurück; beim Denken eher weg
      if (t >= this.gaze.nextAt && reactEnv <= 0.01) {
        var gAmt = clamp(motion.gaze, 0, 1);
        var thinking = activity === 'thinking';
        var awayP = thinking ? 0.85 : (0.16 + 0.34 * gAmt);
        var away = Math.random() < awayP;
        this.gaze.start = t;
        this.gaze.dir = away ? (Math.random() < 0.5 ? -1 : 1) : 0;
        this.gaze.holdS = thinking ? rand(0.9, 1.6) : rand(0.35, 0.85);
        if (away) this.gaze.nextAt = t + this.gaze.holdS + 0.06 + (thinking ? rand(0.5, 1.2) : rand(1.8, 4.6) * (1.25 - 0.35 * gAmt));
        else this.gaze.nextAt = t + rand(2.2, 5.0) * (1.25 - 0.35 * gAmt);
      }
      if (t >= this.brow.nextAt) {
        this.brow.start = t;
        this.brow.dur = rand(0.42, 0.72);
        this.brow.nextAt = t + rand(3.6, 7.4);
      }
      // Aufmerksamkeits-Shifts: neues ruhiges Kopf-/Körperziel alle 3–7 s (Feder glättet den Übergang)
      if (t >= this.att.nextAt) {
        if (Math.random() < 0.40) { this.att.rot = 0; this.att.tx = 0; this.att.ty = 0; }
        else { this.att.rot = rand(-1, 1); this.att.tx = rand(-1, 1); this.att.ty = rand(-0.8, 0.8); }
        this.att.nextAt = t + rand(3.2, 7.0);
      }
    }
    var blinkA = Math.max(blinkPulse(t, this.blink.start, this.blink.dur), this.blink.secondAt ? blinkPulse(t, this.blink.secondAt, 0.13) : 0);
    var browA = blinkPulse(t, this.brow.start, this.brow.dur);
    var gazeA = gazeAlpha(t, this.gaze);
    if (reactEnv > 0.001) gazeA *= (1 - reactEnv);

    // ---- 6. Mimik: Brauen dezent, beim Sprechen betonungsgeführt, beim Denken leicht angehoben
    var smileAmt = clamp(motion.smile, 0, 1);
    if (simulate) {
      var eAtk = 1 - Math.exp(-dt / 0.09), eRel = 1 - Math.exp(-dt / 0.45);
      this.emphasis.env += (ampEarly - this.emphasis.env) * (ampEarly > this.emphasis.env ? eAtk : eRel);
      if (this.emphasis.env < 0.16) this.emphasis.armed = true;
      if (speaking && this.emphasis.armed && this.emphasis.env > 0.34 && (t - this.emphasis.lastNod) > 0.85) {
        this.emphasis.armed = false;
        this.emphasis.lastNod = t;
        this.emphasis.pulse = 1.0;
      }
      this.emphasis.pulse *= Math.exp(-dt / 0.42);
    } else {
      this.emphasis.env = ampEarly; this.emphasis.pulse = 0;
    }
    var speakEnv = clamp(this.emphasis.env, 0, 1);
    var browTarget = browA * (0.30 + 0.26 * smileAmt);
    if (speaking) browTarget = Math.max(browTarget, clamp(0.10 + 0.44 * speakEnv * (0.55 + 0.45 * smileAmt), 0, 0.78));
    if (activity === 'thinking') browTarget = Math.max(browTarget, 0.27 + 0.08 * Math.sin(t * 1.1));
    else if (activity === 'listening') browTarget = Math.max(browTarget, 0.10);
    if (reactEnv > 0.001) browTarget = Math.max(browTarget, 0.95 * reactEnv);
    if (simulate) {
      var bTau = browTarget > this.browWeight ? 0.07 : 0.30;
      this.browWeight += (browTarget - this.browWeight) * (1 - Math.exp(-dt / bTau));
    } else {
      this.browWeight = browTarget;
    }

    // ---- 7. Kopfbewegung: langsame Drift + Atmung + Betonungs-Nicker, geführt über Federn
    var prof = this.motionProfile || {};
    var layered = !!(this.envImg && this.charImg);
    var gain = (typeof prof.gain === 'number') ? clamp(prof.gain, 0.2, 1.4) : 1;
    var bodyBreath = (typeof prof.breath === 'number') ? prof.breath : 0;
    var energy = clamp(motion.energy, 0.1, 1.3);
    var tiltAmt = clamp(motion.tilt, 0, 1.3);
    var swayAmt = clamp(motion.sway, 0, 1.3);
    var nodAmt = clamp(motion.nod, 0, 1.3);
    var leanAmt = clamp(motion.lean, 0, 1);

    var breathing = Math.sin(t * (2 * Math.PI / 4.3)) * (0.9 + 0.1 * Math.sin(t * 0.19));
    var drift = Math.sin(t * 0.21 + 0.7) * 0.62 + Math.sin(t * 0.13 + 2.1) * 0.38;     // langsame, unregelmäßige Drift
    var drift2 = Math.sin(t * 0.17 + 1.3) * 0.6 + Math.sin(t * 0.09 + 0.4) * 0.4;
    var rotT = (drift * 0.42 + this.att.rot * 0.55) * (0.35 + 0.65 * tiltAmt);
    var txT = (drift2 * 1.9 + this.att.tx * 0.9) * (0.30 + 0.70 * swayAmt);
    var tyT = breathing * 1.15 + drift * 0.45 * swayAmt + this.att.ty * 0.5;
    var scT = 1 + 0.0034 * breathing + drift2 * 0.0008 * (0.4 + 0.6 * energy);
    if (activity === 'thinking') { rotT += -0.5 * tiltAmt; tyT += -1.1; txT += 0.7 * Math.sin(t * 0.37); }
    else if (activity === 'listening') { rotT += 0.42 * tiltAmt; tyT += -0.5; }
    if (speaking) {
      var nod = this.emphasis.pulse;                                  // 0..1, klingt nach jedem Nicken ab
      tyT += nod * (1.3 + 2.0 * nodAmt) * (0.82 + 0.18 * smileAmt);
      rotT += nod * (0.22 + 0.40 * tiltAmt) * 0.55 * (0.82 + 0.18 * smileAmt);
      scT += speakEnv * 0.0020 * energy;
    }
    if (reactEnv > 0.001) { tyT += -4.0 * reactEnv; rotT += 0.85 * reactEnv; scT += 0.006 * reactEnv; txT += -0.8 * reactEnv; }
    scT += 0.0025 * leanAmt * (0.5 + 0.5 * Math.sin(t * 0.23 + 0.9));
    if (layered) {
      scT += bodyBreath * breathing * 0.5;
      tyT += bodyBreath * breathing * SH * 0.20;
    }

    var rot, tx, ty, sc;
    if (simulate && dt > 0.0001) {
      // Kritisch (leicht über-)gedämpfte Federn: weiche, ruhige Übergänge, kein Zittern
      var steps = Math.max(1, Math.ceil(dt / 0.025));
      var h = dt / steps;
      var mo = this.mo;
      var dampR = 2 * Math.sqrt(SPRING_K) * SPRING_ZETA;
      var dampS = 2 * Math.sqrt(SCALE_SPRING_K) * SPRING_ZETA;
      for (var st = 0; st < steps; st++) {
        mo.rotV += (SPRING_K * (rotT - mo.rot) - dampR * mo.rotV) * h; mo.rot += mo.rotV * h;
        mo.txV += (SPRING_K * (txT - mo.tx) - dampR * mo.txV) * h; mo.tx += mo.txV * h;
        mo.tyV += (SPRING_K * (tyT - mo.ty) - dampR * mo.tyV) * h; mo.ty += mo.tyV * h;
        mo.scV += (SCALE_SPRING_K * (scT - mo.sc) - dampS * mo.scV) * h; mo.sc += mo.scV * h;
      }
      rot = mo.rot; tx = mo.tx; ty = mo.ty; sc = 1 + mo.sc;
    } else {
      var mo2 = this.mo;
      mo2.rot = rotT; mo2.rotV = 0; mo2.tx = txT; mo2.txV = 0; mo2.ty = tyT; mo2.tyV = 0; mo2.sc = scT - 1; mo2.scV = 0;
      rot = rotT; tx = txT; ty = tyT; sc = scT;
    }
    if (gain !== 1) { rot *= gain; tx *= gain; ty *= gain; sc = 1 + (sc - 1) * gain; }
    if (layered) {
      // Im Vollbild darf die Bewegung nicht über den Bildrand hinauswandern
      rot = clamp(rot, -1.6, 1.6);
      tx = clamp(tx, -8, 8);
      ty = clamp(ty, -10, 8);
      sc = clamp(sc, 0.985, 1.02);
    } else {
      rot = clamp(rot, -3.0, 3.0);
      tx = clamp(tx, -14, 14);
      ty = clamp(ty, -16, 12);
      sc = clamp(sc, 0.965, 1.045);
    }

    // ---- 8. Zeichnen
    var cw = this.canvas.width, ch = this.canvas.height;
    var k = this.ctxScale;
    ctx.setTransform(k, 0, 0, k, 0, 0);
    ctx.globalAlpha = 1;
    ctx.imageSmoothingEnabled = true;
    try { ctx.imageSmoothingQuality = 'high'; } catch (e) {}
    ctx.save();
    var px = SW * (typeof prof.pivot_x === 'number' ? prof.pivot_x : 0.5);
    var py = SH * (typeof prof.pivot_y === 'number' ? prof.pivot_y : 0.585);
    if (layered) {
      // Umgebung bleibt ruhig stehen; Charakter bewegt sich davor (getrennte Ebenen)
      ctx.drawImage(this.envImg, 0, 0, SW, SH);
    }
    ctx.translate(px + tx, py + ty);
    ctx.rotate(rot * Math.PI / 180);
    ctx.scale(sc, sc);
    ctx.translate(-px, -py);
    ctx.drawImage(layered ? this.charImg : this.base, 0, 0, SW, SH);

    // Mimik-Layer: dezentes Heben der Augenbrauen (lebendiger beim Sprechen)
    if (this.browWeight > 0.012) {
      var brs = this.sprites.brow_up;
      if (brs) { ctx.globalAlpha = clamp(this.browWeight, 0, 1); ctx.drawImage(brs.img, brs.x, brs.y, brs.w, brs.h); }
    }

    // Gaze-Layer
    if (gazeA > 0.004) {
      var gName = this.gaze.dir < 0 ? 'gaze_left' : 'gaze_right';
      var gs = this.sprites[gName];
      if (gs) { ctx.globalAlpha = gazeA; ctx.drawImage(gs.img, gs.x, gs.y, gs.w, gs.h); }
    }
    // Visem-Layer (max. 2, stärkster zuletzt)
    for (var li = 0; li < layers.length; li++) {
      var ly = layers[li];
      var sp = this.sprites[ly.name];
      if (!sp) continue;
      ctx.globalAlpha = clamp(ly.alpha, 0, 1);
      ctx.drawImage(sp.img, sp.x, sp.y, sp.w, sp.h);
    }
    // Blink-Layer zuletzt (Augenpartie liegt über den Visem-Patches)
    if (blinkA > 0.004) {
      var bs = this.sprites.blink;
      if (bs) { ctx.globalAlpha = blinkA; ctx.drawImage(bs.img, bs.x, bs.y, bs.w, bs.h); }
    }
    ctx.globalAlpha = 1;
    ctx.restore();

    if (!this.firstFrameDone) {
      this.firstFrameDone = true;
      if (typeof this.onFirstFrame === 'function') { try { this.onFirstFrame(); } catch (e) {} }
    }
  };

  /* Öffentliche Helfer für App/Status */
  AvatarRig.prototype.getDebugState = function () {
    this.prune();
    return {
      loaded: this.loaded, baseUrl: this.baseUrl, detail: this.detail,
      persp: this.persp, layered: !!(this.envImg && this.charImg), width: this.srcW, height: this.srcH,
      segments: this.segments.length, layers: this.layers.map(function (l) { return l.name + ':' + l.w.toFixed(2); }),
      blink: this.blink, gazeDir: this.gaze.dir, brow: this.browWeight, active: this.active, paused: this.paused,
      activity: this.activity
    };
  };

  AvatarRig.VISEMES = VISEMES;
  AvatarRig.DEFAULT_MOTION = DEFAULT_MOTION;
  global.AvatarRig = AvatarRig;
})(window);
