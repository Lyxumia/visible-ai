/* Visible AI – Mateo Avatar-Rig (Canvas 2D, ES2017-kompatibel, keine Abhängigkeiten)
 *
 * Lädt /static/rig/atlas.json, das Basisbild (atlas.base) und die Sprite-Layer (WebP mit Alpha,
 * Fallback PNG/JPEG) und zeichnet eine fotorealistische 1024er-Basis mit:
 *   - Visem-Layern aus der Server-Timeline (schneller Angriff, kurzes Abklingen, max. 2 Layer,
 *     amplitudengeführt: Lippen schließen zwischen Silben/Wörtern)
 *   - Blinzeln (ruhige Intervalle ~3–8 s, asymmetrische 150–190 ms, selten Doppel-/Langblinzeln; opake Lidstufen
 *     statt Alpha-Überblendung, damit nie zwei Pupillen/Irispositionen gleichzeitig sichtbar sind)
 *   - Blickfixation/Sakkaden (längere Fixationen, kleine Sakkaden nur hinter geschlossenen Lidern)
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
  // Mund-/Blend-Parameter (benannte Konstanten statt Magics):
  // nur M ist eine geschlossene Mundform; F und W sind geöffnete Sprites.
  var VIS_CLOSED = { M: 1 };
  var VIS_OPEN_BLEND_S = 0.022;  // offen->offen-Überblendung (vorher 0.044)
  var VIS_ONSET_PIN_S = 0.020;   // Wortanfang weich aus der Basisläche (vorher 0.032)
  var VIS_FADEOUT_S = 0.060;     // weiches Wortende-Fadeout auf Basisläche
  var VIS_GAP_FADE_S = 0.100;    // Wortlücke > 100 ms gilt als echte Pause
  var VIS_QUIET_AMP = 0.08;      // Amplitude darunter: Mund schließen
  var VIS_MICRO_S = 0.030;       // Mikrosegment-Schwelle (28–32 ms)
  var MAX_SEGMENTS = 64;         // großzügiges Timeline-Cap (prune räumt Vergangenes ab)
  var LEAD_FALLBACK_S = 0.022;   // Render-Lead ohne explizites lead_ms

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

  /** Asymmetrischer Blink: zügiges Schließen (30 %), kurzes Halten, etwas langsameres Öffnen.
   *  Das vollständig geschlossene Plateau ist mindestens 60 ms lang, damit auch bei
   *  30/22 fps (33/45 ms Frameabstand) zuverlässig ein geschlossener Frame entsteht und
   *  Blickwechsel hinter den Lidern verborgen bleiben. */
  function blinkPulse(t, start, dur) {
    if (!dur || t < start || t > start + dur) return 0;
    var el = t - start;
    var plateauS = Math.max(0.060, dur * 0.32);
    var remain = dur - plateauS;
    if (remain <= 0) return 1;
    var closeS = remain * 0.44;   // ~30 % der Gesamtdauer, anteilig auf Schließen
    var openS = remain - closeS;
    if (el < closeS) return smooth(el / closeS);
    if (el < closeS + plateauS) return 1;
    var o = (el - closeS - plateauS) / openS;
    if (o >= 1) return 0;
    return 1 - smooth(o);
  }

  // Augen-Sprites sind Fotos, keine Blendshapes. Ein Alpha-Übergang zeigt
  // gleichzeitig zwei Iris-/Pupillenpositionen. Blinzeln nutzt deshalb opake
  // Lidstufen; Blickwechsel passieren nur hinter vollständig geschlossenen Lidern.
  function gazeAlpha(t, g) { return g.dir ? 1 : 0; }

  function blinkFrame(t, blink, useStages) {
    var primary = blinkPulse(t, blink.start, blink.dur);
    var second = blink.secondAt ? blinkPulse(t, blink.secondAt, blink.secondDur || 0.11) : 0;
    var amount = Math.max(primary, second);
    var stage = null;
    if (amount > 0.08) {
      if (useStages) {
        stage = amount < 0.42 ? 'blink_30' : (amount < 0.68 ? 'blink_55' : (amount < 0.92 ? 'blink_80' : 'blink'));
      } else {
        stage = amount >= 0.999 ? 'blink' : null;
      }
    }
    var threshold = useStages ? 0.92 : 0.999;
    var key = null;
    if (primary >= threshold) key = blink.start;
    else if (second >= threshold) key = blink.secondAt;
    return { amount: amount, stage: stage, closed: key !== null, key: key };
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
    this.blink = { start: -10, dur: 0.17, secondAt: 0, secondDur: 0.11, nextAt: 0 };
    this.gaze = { start: -10, dir: 0, holdS: 0.6, nextAt: 0, lastBlink: null, awayUntil: 0, returnAt: 0, lastSide: 0 };
    this.brow = { start: -10, dur: 0.45, nextAt: 0 };
    this.browWeight = 0;
    this.activitySince = 0;
    this.thinkGlance = false;
    this.reactionStart = -10;
    this.reactionUntil = -10;

    // Loop
    this.active = false;
    this.paused = false;
    this.raf = 0;
    this.lastPerf = 0;
    this._drawAcc = 0;         // Zeitakkumulator für die fps-Drossel
    this._drawCount = 0;       // Gesamtzahl gezeichneter Frames (Debug)
    this._fpsCount = 0;        // Frames im aktuellen 1-s-Fenster
    this._fpsWindowStart = 0;  // Startzeit des aktuellen 1-s-Fensters
    this._effectiveFps = 0;    // geglättete tatsächliche Draw-Rate
    this._boundTick = this._tick.bind(this);

    this.resetTimers(perfNow());
  }

  function copyMotion(src) {
    var m = {};
    for (var i = 0; i < MOTION_KEYS.length; i++) { var k = MOTION_KEYS[i]; m[k] = (typeof src[k] === 'number') ? src[k] : DEFAULT_MOTION[k]; }
    return m;
  }

  AvatarRig.prototype.resetTimers = function (t) {
    this.blink.start = -10; this.blink.dur = 0.17; this.blink.secondAt = 0; this.blink.secondDur = 0.11;
    this.blink.nextAt = t + rand(2.2, 4.2);                 // ruhiger erster Blink, kein hektisches Aufblinzeln
    this.gaze.start = -10; this.gaze.dir = 0; this.gaze.lastBlink = null;
    this.gaze.nextAt = t + rand(6.0, 10.0);
    this.gaze.awayUntil = 0; this.gaze.returnAt = 0; this.gaze.lastSide = 0;
    this.brow.start = -10; this.browWeight = 0;
    this.brow.nextAt = t + rand(4.5, 8.5);
    this.att.nextAt = t + rand(4.2, 8.0); this.att.rot = 0; this.att.tx = 0; this.att.ty = 0;
    this.activitySince = t; this.thinkGlance = false;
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
      ['blink', 'blink_30', 'blink_55', 'blink_80', 'gaze_left', 'gaze_right', 'brow_up'].forEach(function (k) { if (atlas[k] && atlas[k].file) defs.push({ name: k, info: atlas[k] }); });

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
    // Bildglättung nur bei Bedarf setzen (Canvas-Resize setzt den Kontextzustand zurück),
    // nicht in jedem Frame – spart einen teuren Property-Write pro Draw.
    this.ctx.imageSmoothingEnabled = true;
    try { this.ctx.imageSmoothingQuality = 'high'; } catch (e) {}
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
    var leadMs = Number(timeline.lead_ms);
    var lead = isFinite(leadMs) ? leadMs / 1000 : null;
    return { start: start, end: start + dur, duration: dur, visemes: vis, amp: amp, lead: lead };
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
    // Frühe Chunks nicht verwerfen: prune() räumt bereits vergangene Segmente ab,
    // der Cap ist nur eine Sicherheitsgrenze und muss 8–10 aktive Timelines vollständig abdecken.
    if (this.segments.length > MAX_SEGMENTS) this.segments = this.segments.slice(this.segments.length - MAX_SEGMENTS);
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
        if (k === 'blink_ms') this.motionTarget[k] = clamp(motion[k], 2800, 8500);
        else this.motionTarget[k] = clamp(motion[k], 0, 1.4);
      }
    }
  };

  /** Grobe Gesprächsphase für Mimik/Haltung: idle | listening | thinking | speaking. */
  AvatarRig.prototype.setActivity = function (activity) {
    if (activity !== 'idle' && activity !== 'listening' && activity !== 'thinking' && activity !== 'speaking') return;
    if (this.activity === activity) return;
    this.activity = activity;
    var t = perfNow();
    this.activitySince = t;
    // Blickrichtung nie bei offenen Augen abrupt ändern; der nächste natürliche Lidschluss
    // übernimmt die neue Blickführung (Denken: einmal kurz abwenden; Zuhören/Sprechen: Kontakt).
    if (activity === 'thinking') {
      this.thinkGlance = this.gaze.dir !== 0;
      if (this.gaze.dir !== 0) this.gaze.awayUntil = Math.min(this.gaze.awayUntil || t, t);
      this.gaze.nextAt = Math.min(this.gaze.nextAt || t, t);
      this.blink.nextAt = Math.min(this.blink.nextAt || t, t + rand(0.85, 1.65));
    } else if (activity === 'speaking' || activity === 'listening') {
      if (this.gaze.dir !== 0) {
        this.gaze.awayUntil = Math.min(this.gaze.awayUntil || t, t);
        this.blink.nextAt = Math.min(this.blink.nextAt || t, t + rand(0.75, 1.45));
      }
      this.gaze.nextAt = Math.max(this.gaze.nextAt || 0, t + rand(6.0, 10.0));
    } else {
      this.gaze.nextAt = Math.max(this.gaze.nextAt || 0, t + rand(5.5, 9.0));
      if (this.gaze.dir !== 0 && t >= (this.gaze.awayUntil || 0)) {
        this.gaze.awayUntil = t;
        this.blink.nextAt = Math.min(this.blink.nextAt || t, t + rand(0.75, 1.55));
      }
    }
    this.kick();
  };

  /** Blickwechsel ausschließlich an einem vollständig geschlossenen Lid ausführen.
   *  Ruhige, actividadabhängige Blickführung: Zuhören/Sprechen = direkter Kontakt,
   *  Denken = einmal kurz leicht abgewandt, Idle = längere Fixationen mit seltener kleiner Seitabweichung. */
  AvatarRig.prototype._updateGazeOnBlink = function (t, activity, reactEnv, motion) {
    var g = this.gaze;
    var cur = g.dir || 0;
    var want = cur;
    var amount = clamp(motion.gaze, 0, 1.4);
    if (reactEnv > 0.01) {
      want = 0;
    } else if (activity === 'speaking') {
      want = 0;                                // beim Sprechen bewusst direkter Blickkontakt
    } else if (activity === 'thinking') {
      if (cur !== 0) {
        want = (t >= (g.awayUntil || 0)) ? 0 : cur;
      } else if (!this.thinkGlance) {
        this.thinkGlance = true;
        if (Math.random() < (0.58 + 0.12 * amount)) {
          want = (Math.random() < 0.5 ? -1 : 1);
          if (want) {
            g.awayUntil = t + rand(1.35, 2.05);
            g.returnAt = g.awayUntil + rand(0.15, 0.34);
            this.blink.nextAt = Math.min(this.blink.nextAt, g.returnAt);
          }
        }
      }
    } else if (activity === 'listening') {
      if (cur !== 0) {
        want = (t >= (g.awayUntil || 0)) ? 0 : cur;
      } else if (t >= (g.nextAt || 0)) {
        if (Math.random() < 0.04) {
          want = (Math.random() < 0.5 ? -1 : 1);
          g.awayUntil = t + rand(1.4, 2.2);
          g.returnAt = g.awayUntil + rand(0.15, 0.38);
          g.nextAt = g.awayUntil + rand(8.0, 12.0);
          this.blink.nextAt = Math.min(this.blink.nextAt, g.returnAt);
        } else {
          g.nextAt = t + rand(6.0, 9.5);
        }
      }
    } else {
      if (cur !== 0) {
        want = (t >= (g.awayUntil || 0)) ? 0 : cur;
      } else if (t >= (g.nextAt || 0)) {
        if (Math.random() < 0.16) {
          var side = Math.random() < 0.5 ? -1 : 1;
          if (g.lastSide && side === g.lastSide) side = -side;
          want = side; g.lastSide = side;
          g.awayUntil = t + rand(2.8, 4.8);
          g.returnAt = g.awayUntil + rand(0.15, 0.40);
          g.nextAt = g.awayUntil + rand(7.0, 11.0);
          this.blink.nextAt = Math.min(this.blink.nextAt, g.returnAt);
        } else {
          g.nextAt = t + rand(5.5, 9.0);
        }
      }
    }
    if (want && !this.sprites[want < 0 ? 'gaze_left' : 'gaze_right']) want = 0;
    if (want !== cur) { g.dir = want; g.start = t; }
  };

  AvatarRig.prototype.setLowPower = function (lp) { this.lowPower = !!lp; };

  /** Aufmerksamkeitsreaktion beim Wake-Word: Blick zentrieren, schnelles Doppelblinzeln, Kopf heben/neigen. */
  AvatarRig.prototype.wakeReaction = function () {
    var t = perfNow();
    this.reactionStart = t;
    this.reactionUntil = t + 1.2;
    // Die Reaktion kehrt beim folgenden vollständigen Lidschluss zum Blick nach vorn zurück.
    this.gaze.nextAt = t;
    this.gaze.awayUntil = 0;
    this.thinkGlance = false;
    this.blink.start = t + 0.04;
    this.blink.dur = 0.17;
    this.blink.secondAt = t + 0.34;
    this.blink.secondDur = 0.11;
    this.blink.nextAt = t + rand(3.6, 5.5);
    this.brow.start = t + 0.02;
    this.brow.dur = 0.95;
    this.brow.nextAt = t + rand(5.0, 8.5);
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
      this.resetIdleTimersIfStale();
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
    if (this.blink.nextAt < t - 1.0) this.blink.nextAt = t + rand(1.0, 2.4);
    if (this.gaze.nextAt < t - 1.0) this.gaze.nextAt = t + rand(3.0, 6.0);
    if (this.brow.nextAt < t - 1.0) this.brow.nextAt = t + rand(4.0, 8.0);
    if (this.att.nextAt < t - 1.0) this.att.nextAt = t + rand(3.8, 7.5);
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
    // fps-Drossel über einen Zeitakkumulator: der rAF-Abstand darf nicht selbst die
    // Draw-Rate bestimmen, sonst zeichnet der Idle-Modus auf 60-Hz-Panels nie und auf
    // 120/144 Hz auch beim Sprechen fast nie. Ziel: 60 fps busy / 30 idle / 22 lowPower.
    var busy = this.segments.length > 0;
    var fps = busy ? 60 : (this.lowPower ? 22 : 30);
    var interval = 1 / fps;
    this._drawAcc += dt;
    if (this._drawAcc >= interval - 0.0025) {
      var drawDt = clamp(this._drawAcc, 0, 0.1);
      this._drawAcc = 0;
      this.drawFrame(t, drawDt, true);
      this._drawCount++;
      this._fpsCount++;
      if (!this._fpsWindowStart) this._fpsWindowStart = t;
      var win = t - this._fpsWindowStart;
      if (win >= 1.0) {
        this._effectiveFps = this._fpsCount / win;
        this._fpsCount = 0;
        this._fpsWindowStart = t;
      }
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
    var seg = null, segIdx = -1, prevSeg = null;
    // Bevorzuge das Segment, dessen Audio gerade wirklich spielt. Das alte
    // +40-ms-Fenster hielt sonst beim Streaming das vorige Mundbild fest.
    for (var si = 0; si < this.segments.length; si++) {
      var s = this.segments[si];
      if (an >= s.start && an < s.end) { seg = s; segIdx = si; break; }
    }
    if (segIdx > 0) {
      var ps = this.segments[segIdx - 1];
      // Direkt anschließender Streaming-Teil: Mund nicht zur Basisläche zufallen lassen (kein Chunk-Flackern).
      if (Math.abs(ps.end - seg.start) < 0.045 && ps.visemes && ps.visemes.length) prevSeg = ps;
    }
    if (!seg) {
      for (var sj = 0; sj < this.segments.length; sj++) {
        var next = this.segments[sj];
        if (an >= next.start - 0.022 && an < next.start) { seg = next; break; }
      }
    }
    var tl = seg ? (an - seg.start) : -1;
    var speaking = !!seg && tl >= -0.02 && tl <= seg.duration + 0.03;

    // Sprach-Envelope früh lesen: steuert Lippenspannung, Mimik und Bewegung natürlicher.
    // Der Zeitindex wird exakt aus der tatsächlichen Amplituden-Länge abgeleitet (kein festes *50).
    var ampEarly = 0;
    if (seg) {
      if (seg.amp && seg.amp.length) {
        var ampT = clamp(tl, 0, seg.duration) * seg.amp.length / Math.max(0.000001, seg.duration);
        var ae = Math.floor(ampT);
        if (ae >= 0 && ae < seg.amp.length) {
          var avE = seg.amp[ae] || 0, bvE = seg.amp[Math.min(seg.amp.length - 1, ae + 1)] || 0;
          ampEarly = clamp(avE + (bvE - avE) * (ampT - ae), 0, 1);
        }
      } else if (seg.visemes.length) {
        ampEarly = 0.55;
      }
    }

    // Mundanimation: höchstens zwei Ebenen und nie eine OFFENE Zahn-/Lippenkontur gegenüber einer
    // geschlossenen Form. Nur M ist eine geschlossene Mundform; F und W sind geöffnete Sprites und blenden
    // deshalb wie die übrigen offenen Viseme. Offene Viseme blenden kurz über die noch deckende vorherige
    // Mundform, damit große Öffnungssprünge weich wirken, ohne Zähne gegen Lippen durchscheinen zu lassen.
    // Mikro-Segmente (unter ~30 ms) werden in die vorherige Form integriert, ein geschlossenes M aber nie
    // verworfen. Wortlücken blenden nur bei echter Pause (leise Amplitude oder Lücke > 100 ms) auf die
    // Basisläche zurück; sonst wird direkt überblendet.
    var leadS = (seg && typeof seg.lead === 'number') ? seg.lead : LEAD_FALLBACK_S;
    var vtl = Math.min(tl + leadS, Math.max(0, seg ? seg.duration - 0.000001 : 0));
    var layers = [];
    if (seg && seg.visemes.length && tl >= -0.025 && vtl <= seg.duration + 0.14) {
      var list = seg.visemes;
      var runs = [];
      for (var ri = 0; ri < list.length; ri++) {
        var rv = list[ri];
        if (!has(this.sprites, rv.v)) continue;
        var r0 = rv.t0, r1 = rv.t1;
        if (r1 <= r0) continue;
        if ((r1 - r0) < VIS_MICRO_S && runs.length && runs[runs.length - 1].v !== rv.v &&
            Math.abs(r0 - runs[runs.length - 1].t1) < 0.012 && !VIS_CLOSED[rv.v]) {
          runs[runs.length - 1].t1 = r1;
        } else {
          runs.push({ v: rv.v, t0: r0, t1: r1 });
        }
      }
      var curRun = null, prevRun = null, nextRun = null;
      for (var k = 0; k < runs.length; k++) {
        var r = runs[k];
        if (vtl >= r.t0 && vtl < r.t1) { curRun = r; nextRun = runs[k + 1] || null; break; }
        if (r.t1 <= vtl) prevRun = r;
      }
      if (!curRun) {
        for (var k2 = 0; k2 < runs.length; k2++) {
          if (runs[k2].t0 > vtl) { nextRun = runs[k2]; break; }
        }
      }
      var transPrev = prevRun;
      if (curRun && !transPrev && prevSeg && curRun === runs[0] && curRun.t0 < 0.02) {
        // Direkt anschließender Streaming-Teil: Mund spricht aus der letzten Mundform des Vorteils weiter.
        var pl = prevSeg.visemes;
        for (var pi = pl.length - 1; pi >= 0; pi--) {
          if (has(this.sprites, pl[pi].v)) { transPrev = { v: pl[pi].v, t0: pl[pi].t0, t1: 0 }; break; }
        }
      }
      if (curRun) {
        var gapToPrev = transPrev ? (curRun.t0 - transPrev.t1) : Infinity;
        var contiguous = !!transPrev && transPrev.v !== curRun.v && gapToPrev <= 0.012;
        var openPair = contiguous && !VIS_CLOSED[transPrev.v] && !VIS_CLOSED[curRun.v];
        // Offen->offen blendet kurz über (22 ms). Geschlossenes M und offene Formen wechseln dagegen
        // diskret als einzelnes opakes Sprite, damit nie Zähne und Lippen doppelt überlagert werden.
        if (openPair) {
          var pOpen = clamp((vtl - curRun.t0) / VIS_OPEN_BLEND_S, 0, 1);
          var psm = pOpen * pOpen * (3 - 2 * pOpen);
          if (psm < 0.985) {
            layers.push({ name: transPrev.v, w: 1, alpha: 1 });
            layers.push({ name: curRun.v, w: psm, alpha: psm });
          } else {
            layers.push({ name: curRun.v, w: 1, alpha: 1 });
          }
        } else if (!transPrev && curRun === runs[0] && tl < VIS_ONSET_PIN_S) {
          // Phrase onset fades in softly from the resting face for the first word only.
          var pIn = clamp((tl + 0.010) / VIS_ONSET_PIN_S, 0, 1);
          var pInS = pIn * pIn * (3 - 2 * pIn);
          if (pInS > 0.02) layers.push({ name: curRun.v, w: pInS, alpha: pInS });
        } else {
          layers.push({ name: curRun.v, w: 1, alpha: 1 });
        }
      } else if (prevRun) {
        var gap = vtl - prevRun.t1;
        var gapToNext = nextRun ? (nextRun.t0 - prevRun.t1) : Infinity;
        if (gapToNext > VIS_GAP_FADE_S) {
          if (nextRun) {
            // Pause innerhalb des Satzes: Lippen natürlich schließen (echtes M-Sprite) statt auf das
            // zahnzeigende Idle-Lächeln zu fallen.
            layers.push({ name: 'M', w: 1, alpha: 1 });
          } else if (gap >= 0 && gap < VIS_FADEOUT_S) {
            // Ende des Segments: auf die Basisläche ausblenden.
            var q = gap / VIS_FADEOUT_S;
            var outA = 1 - q * q * (3 - 2 * q);
            if (outA > 0.02) layers.push({ name: prevRun.v, w: outA, alpha: outA });
          }
        } else {
          // Kurze Wortlücke ohne echte Pause: Mundform halten, nächster Visem wird direkt überblendet.
          layers.push({ name: prevRun.v, w: 1, alpha: 1 });
        }
      }
    }
    // Kein amplitudengesteuertes Wegblenden der Mundform: leise Konsonanten (S, F, Ch) und kurze
    // Verschlusslaute würden sonst die zahnzeigende Basisläche durchblitzen lassen. Geschlossen wird
    // ausschließlich über das echte M-Sprite (Bilabale und Pausen), offen über die Visem-Sprites.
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
      // Blinzeln: ruhigere Intervalle (~3–8 s), 150–190 ms, selten lange/Doppelblinzel
      if (t >= this.blink.nextAt) {
        this.blink.start = t;
        // Emotion liefert die relative Blinkaktivität (2,8–6,5 s); der Faktor 1,25 beruhigt
        // den Rhythmus auf natürliche ~12–16 Blinzel/min, ohne die Emotionsabstufung zu verlieren.
        var baseMs = clamp((motion.blink_ms || 4800) * 1.25, 3600, 10000);
        var longBlink = Math.random() < 0.08;
        this.blink.dur = longBlink ? rand(0.22, 0.28) : rand(0.14, 0.195);
        this.blink.secondAt = (!longBlink && Math.random() < 0.09) ? t + this.blink.dur + rand(0.10, 0.16) : 0;
        this.blink.secondDur = rand(0.10, 0.12);
        this.blink.nextAt = t + clamp(baseMs * Math.exp(rand(-0.28, 0.28)) / 1000, 3.4, 11.0) + (this.blink.secondAt ? 0.7 : 0);
      }
      if (t >= this.brow.nextAt) {
        this.brow.start = t;
        this.brow.dur = rand(0.36, 0.58);
        this.brow.nextAt = t + rand(5.5, 10.0);
      }
      // Aufmerksamkeits-Shifts: ruhigere, seltenere Kopf-/Körperziele (Feder glättet den Übergang)
      if (t >= this.att.nextAt) {
        if (Math.random() < 0.48) { this.att.rot = 0; this.att.tx = 0; this.att.ty = 0; }
        else { this.att.rot = rand(-0.75, 0.75); this.att.tx = rand(-0.75, 0.75); this.att.ty = rand(-0.6, 0.6); }
        this.att.nextAt = t + rand(4.2, 8.5);
      }
    }
    var hasBlinkStages = !!(this.sprites.blink_30 && this.sprites.blink_55 && this.sprites.blink_80);
    var hasBlinkSprite = !!(this.sprites.blink || hasBlinkStages);
    var blinkInfo = blinkFrame(t, this.blink, hasBlinkStages);
    var browA = blinkPulse(t, this.brow.start, this.brow.dur);
    // Nur an einem tatsächlich gezeichneten vollständig geschlossenen Frame umschalten.
    // Ohne Blink-Sprite bleibt der zuletzt sichere Blick bestehen.
    if (simulate && blinkInfo.closed && hasBlinkSprite && this.gaze.lastBlink !== blinkInfo.key) {
      this.gaze.lastBlink = blinkInfo.key;
      this._updateGazeOnBlink(t, activity, reactEnv, motion);
    }
    var gazeA = gazeAlpha(t, this.gaze);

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
    var browTarget = browA * (0.24 + 0.16 * smileAmt);
    // Kein dauerhaftes Teil-Überblenden der Brauen (vermeidet Doppelbrauen); nur seltene kurze
    // Betonungsimpulse beim Sprechen sowie die Wake-Reaktion heben die Brauen dezent.
    if (speaking) browTarget = Math.max(browTarget, clamp(0.05 + 0.34 * this.emphasis.pulse * (0.55 + 0.45 * smileAmt), 0, 0.42));
    if (reactEnv > 0.001) browTarget = Math.max(browTarget, 0.90 * reactEnv);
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
    // Ein Visem-Layer; transparente Atlasränder bleiben unverändert.
    for (var li = 0; li < layers.length; li++) {
      var ly = layers[li];
      var sp = this.sprites[ly.name];
      if (!sp) continue;
      ctx.globalAlpha = clamp(ly.alpha, 0, 1);
      ctx.drawImage(sp.img, sp.x, sp.y, sp.w, sp.h);
    }
    // Blink-Layer zuletzt (Augenpartie liegt über den Visem-Patches): opake Lidstufen, kein Alpha-Ghosting.
    if (blinkInfo.stage) {
      var stageSp = this.sprites[blinkInfo.stage];
      if (stageSp) {
        ctx.globalAlpha = 1;
        ctx.drawImage(stageSp.img, stageSp.x, stageSp.y, stageSp.w, stageSp.h);
      } else if (this.sprites.blink && blinkInfo.amount > 0.004) {
        var bs = this.sprites.blink;
        ctx.globalAlpha = clamp(blinkInfo.amount, 0, 1);
        ctx.drawImage(bs.img, bs.x, bs.y, bs.w, bs.h);
      }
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
      blink: this.blink, blinkStage: blinkFrame(perfNow(), this.blink, !!(this.sprites && this.sprites.blink_30 && this.sprites.blink_55 && this.sprites.blink_80)).stage,
      gazeDir: this.gaze.dir, brow: this.browWeight, active: this.active, paused: this.paused,
      activity: this.activity, drawCount: this._drawCount, effectiveFps: this._effectiveFps
    };
  };

  AvatarRig.VISEMES = VISEMES;
  AvatarRig.DEFAULT_MOTION = DEFAULT_MOTION;
  global.AvatarRig = AvatarRig;
})(window);
