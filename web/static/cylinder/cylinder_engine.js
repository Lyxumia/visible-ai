/* MATEO VIEW – Cylinder Edition engine.
 * Standalone renderer + animation controller for exactly one full-body avatar on a
 * fixed, calm camera.  It never loads the apartment engine, furniture, multi-resident
 * logic, navigation or scene packs.  Only the selected avatar GLB and the curated
 * cylinder animation pack are loaded.
 *
 * Layers (never overwrite each other uncontrolled):
 *   1 base     – always running postures/breathing (mixer clip + additive breath)
 *   2 micro    – blink, gaze saccades, head/neck drift, posture sway (procedural additive)
 *   3 emotion  – blended face + posture offsets (procedural additive, smooth)
 *   4 gesture  – one-shot clips (crossfade) + procedural nod/shake/shrug
 *   5 speech   – visemes from the actually played audio timeline + speech gestures
 * Face bones belong exclusively to layer 2/3/5; limbs/body are crossfaded in the mixer.
 */
(function (root) {
  'use strict';
  var T = function () { return root.THREE; };

  var EMOTION_DEFS = {
    neutral:      { label: 'Neutral',     brow_up: 0.02, brow_angry: 0.00, brow_sad: 0.00, eye_open: 1.00, smile: 0.10, frown: 0.00, jaw_drop: 0.00, cheek: 0.05, head_pitch: 0.000, head_tilt: 0.000, shoulder_drop: 0.00, energy: 0.55, gaze_x: 0.00, gaze_y: 0.00 },
    freundlich:   { label: 'Freundlich',  brow_up: 0.14, brow_angry: 0.00, brow_sad: 0.00, eye_open: 1.00, smile: 0.48, frown: 0.00, jaw_drop: 0.03, cheek: 0.22, head_pitch: -0.005, head_tilt: 0.030, shoulder_drop: 0.00, energy: 0.62, gaze_x: 0.00, gaze_y: 0.00 },
    froehlich:    { label: 'Fröhlich',    brow_up: 0.24, brow_angry: 0.00, brow_sad: 0.00, eye_open: 1.00, smile: 0.85, frown: 0.00, jaw_drop: 0.14, cheek: 0.52, head_pitch: -0.015, head_tilt: 0.045, shoulder_drop: 0.00, energy: 0.86, gaze_x: 0.00, gaze_y: 0.00 },
    interessiert: { label: 'Interessiert', brow_up: 0.28, brow_angry: 0.00, brow_sad: 0.00, eye_open: 1.10, smile: 0.22, frown: 0.00, jaw_drop: 0.02, cheek: 0.10, head_pitch: -0.020, head_tilt: -0.055, shoulder_drop: 0.00, energy: 0.70, gaze_x: 0.02, gaze_y: -0.02 },
    aufmerksam:   { label: 'Aufmerksam',  brow_up: 0.16, brow_angry: 0.00, brow_sad: 0.00, eye_open: 1.08, smile: 0.08, frown: 0.00, jaw_drop: 0.00, cheek: 0.05, head_pitch: -0.015, head_tilt: 0.000, shoulder_drop: 0.00, energy: 0.72, gaze_x: 0.00, gaze_y: 0.00 },
    nachdenklich: { label: 'Nachdenklich', brow_up: 0.10, brow_angry: 0.05, brow_sad: 0.08, eye_open: 0.94, smile: 0.00, frown: 0.08, jaw_drop: 0.00, cheek: 0.00, head_pitch: 0.030, head_tilt: 0.075, shoulder_drop: 0.02, energy: 0.42, gaze_x: 0.10, gaze_y: -0.14 },
    ueberrascht:  { label: 'Überrascht',  brow_up: 0.78, brow_angry: 0.00, brow_sad: 0.00, eye_open: 1.30, smile: 0.05, frown: 0.00, jaw_drop: 0.52, cheek: 0.00, head_pitch: -0.030, head_tilt: 0.000, shoulder_drop: 0.00, energy: 0.82, gaze_x: 0.00, gaze_y: 0.00 },
    verlegen:     { label: 'Verlegen',    brow_up: 0.16, brow_angry: 0.00, brow_sad: 0.14, eye_open: 0.82, smile: 0.32, frown: 0.00, jaw_drop: 0.04, cheek: 0.35, head_pitch: 0.090, head_tilt: 0.095, shoulder_drop: 0.03, energy: 0.38, gaze_x: -0.12, gaze_y: 0.10 },
    traurig:      { label: 'Traurig',     brow_up: 0.00, brow_angry: 0.00, brow_sad: 0.48, eye_open: 0.80, smile: -0.02, frown: 0.55, jaw_drop: 0.02, cheek: 0.00, head_pitch: 0.130, head_tilt: 0.020, shoulder_drop: 0.05, energy: 0.25, gaze_x: 0.00, gaze_y: 0.12 },
    genervt:      { label: 'Genervt',     brow_up: 0.00, brow_angry: 0.45, brow_sad: 0.00, eye_open: 0.82, smile: 0.00, frown: 0.34, jaw_drop: 0.02, cheek: 0.00, head_pitch: 0.015, head_tilt: -0.065, shoulder_drop: 0.01, energy: 0.48, gaze_x: 0.08, gaze_y: 0.02 },
    veraergert:   { label: 'Verärgert',   brow_up: 0.00, brow_angry: 0.82, brow_sad: 0.00, eye_open: 0.84, smile: 0.00, frown: 0.55, jaw_drop: 0.10, cheek: 0.00, head_pitch: 0.020, head_tilt: -0.030, shoulder_drop: 0.00, energy: 0.78, gaze_x: 0.00, gaze_y: 0.00 },
    muede:        { label: 'Müde',        brow_up: 0.02, brow_angry: 0.00, brow_sad: 0.08, eye_open: 0.46, smile: 0.02, frown: 0.04, jaw_drop: 0.16, cheek: 0.00, head_pitch: 0.100, head_tilt: 0.035, shoulder_drop: 0.055, energy: 0.18, gaze_x: 0.00, gaze_y: 0.06 },
    zuneigung:    { label: 'Zuneigung',   brow_up: 0.16, brow_angry: 0.00, brow_sad: 0.00, eye_open: 0.90, smile: 0.66, frown: 0.00, jaw_drop: 0.05, cheek: 0.40, head_pitch: -0.010, head_tilt: 0.090, shoulder_drop: 0.00, energy: 0.52, gaze_x: 0.00, gaze_y: 0.00 }
  };
  var EMOTION_ALIASES = {
    calm: 'neutral', entspannt: 'neutral', relax: 'neutral', frohlich: 'froehlich', 'fröhlich': 'froehlich', uberrascht: 'ueberrascht', verargert: 'veraergert', zufrieden: 'freundlich', mude: 'muede', muedigkeit: 'muede', traurigkeit: 'traurig', wut: 'veraergert', angst: 'verlegen',
    sweet: 'zuneigung', affection: 'zuneigung', liebevoll: 'zuneigung', flirty: 'zuneigung',
    playful: 'froehlich', happy: 'froehlich', excited: 'ueberrascht', froh: 'froehlich', 'fröhlich': 'froehlich',
    sassy: 'genervt', annoyed: 'genervt', bored: 'genervt',
    intellectual: 'nachdenklich', thoughtful: 'nachdenklich', curious: 'interessiert',
    attentive: 'aufmerksam', listening: 'aufmerksam',
    sleepy: 'muede', tired: 'muede', 'müde': 'muede',
    concerned: 'traurig', sad: 'traurig',
    shy: 'verlegen', surprised: 'ueberrascht', 'überrascht': 'ueberrascht',
    angry: 'veraergert', 'verärgert': 'veraergert', freundlich: 'freundlich', friendly: 'freundlich',
    interessiert: 'interessiert', aufmerksam: 'aufmerksam', nachdenklich: 'nachdenklich',
    traurig: 'traurig', genervt: 'genervt', zuneigung: 'zuneigung'
  };
  var EMOTION_KEYS = ['brow_up', 'brow_angry', 'brow_sad', 'eye_open', 'smile', 'frown', 'jaw_drop', 'cheek', 'head_pitch', 'head_tilt', 'shoulder_drop', 'energy', 'gaze_x', 'gaze_y'];

  // Gesture catalog (semantic -> preferred clip / procedural overlay).
  var GESTURES = {
    nod: { proc: 'nod', dur: 1.05 },
    shake: { proc: 'shake', dur: 1.15 },
    shrug: { proc: 'shrug', dur: 1.25 },
    wave: { clip: 'greet', max: 4.0 },
    greet: { clip: 'a2_begruessung_02', max: 5.2 },
    greet_short: { clip: 'a2_begruessung_03', max: 4.2 },
    greet_wave: { clip: 'a2_begruessung_06', max: 4.2 },
    farewell: { clip: 'farewell', max: 4.0 },
    hands_hips: { clip: 'hands_hips', max: 6.5 },
    stretch: { clip: 'stretch', max: 5.5 },
    hands_together: { clip: 'ds_smirk_04', max: 6.5 },
    arms_crossed: { clip: 'ds_smirk_01', max: 7.0 },
    think: { clip: 'think', max: 5.0 },
    laugh: { clip: 'a2_lachen_01', max: 3.6 },
    laugh_big: { clip: 'a2_lachen_02', max: 4.6 },
    listen: { clip: 'listen', max: 6.0 },
    talk: { clip: 'ls_talk2_02', max: 4.6 },
    expressive_1: { clip: 'a2_ausdrucksgeste_04', max: 3.2 },
    expressive_2: { clip: 'a2_ausdrucksgeste_05', max: 3.2 },
    expressive_3: { clip: 'a2_ausdrucksgeste_06', max: 3.2 },
    expressive_4: { clip: 'a2_ausdrucksgeste_11', max: 3.0 },
    sad: { clip: 'a2_emotion_06', max: 6.0 },
    annoyed: { clip: 'a2_emotion_03', max: 4.0 },
    angry: { clip: 'ls_talk2_05', max: 4.8 },
    surprised: { clip: 'a2_emotion_05', max: 4.2 },
    warm_wave: { clip: 'ls_confessing_14', max: 4.6 }
  };

  // ---- Viseme model (v83) -------------------------------------------------
  // Real rig analysis (docs/cylinder_v83/face_rig_analysis.json): all avatars have no lip
  // morph targets, but a fully weighted facial bone rig (Jaw, CAS_UpperMouthArea,
  // CAS_LowerMouthArea, UpLip/LoLip, L/R_UpLip/LoLip, L/R_Mouth, cheeks/lids/brows).
  // Shapes are normalised 0..1 per articulation dimension; the bone layer maps them
  // with anatomically bounded angles (jaw max ~7 degrees, lips carry the opening).
  function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }
  function ease(t) { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); }
  function mix(a, b, w) { return a.map(function (v, i) { return v + (b[i] - v) * w; }); }
  function qMulStore(a, ai, b, bi, out, oi) {
    var ax = a[ai], ay = a[ai + 1], az = a[ai + 2], aw = a[ai + 3];
    var bx = b[bi], by = b[bi + 1], bz = b[bi + 2], bw = b[bi + 3];
    out[oi] = ax * bw + aw * bx + ay * bz - az * by;
    out[oi + 1] = ay * bw + aw * by + az * bx - ax * bz;
    out[oi + 2] = az * bw + aw * bz + ax * by - ay * bx;
    out[oi + 3] = aw * bw - ax * bx - ay * by - az * bz;
  }
  function qInvCopy(a, ai, out, oi) { out[oi] = -a[ai]; out[oi + 1] = -a[ai + 1]; out[oi + 2] = -a[ai + 2]; out[oi + 3] = a[ai + 3]; }
  function qRotVec(q, qi, vx, vy, vz, out, oi) {
    var qx = q[qi], qy = q[qi + 1], qz = q[qi + 2], qw = q[qi + 3];
    var tx = 2 * (qy * vz - qz * vy), ty = 2 * (qz * vx - qx * vz), tz = 2 * (qx * vy - qy * vx);
    out[oi] = vx + qw * tx + (qy * tz - qz * ty);
    out[oi + 1] = vy + qw * ty + (qz * tx - qx * tz);
    out[oi + 2] = vz + qw * tz + (qx * ty - qy * tx);
  }
  function qNormInto(x, y, z, w, out, oi) {
    var l = Math.sqrt(x * x + y * y + z * z + w * w) || 1;
    out[oi] = x / l; out[oi + 1] = y / l; out[oi + 2] = z / l; out[oi + 3] = w / l;
  }
  var NEUTRAL_SHAPE = { jaw: 0, lower: 0, upper: 0, upperLip: 0, lowerLip: 0, width: 0, round: 0, close: 0, amp: 0 };
  var VISEME_SHAPES = {
    A:   { jaw: 0.82, lower: 0.80, upper: 0.65, upperLip: 0.35, lowerLip: 0.65, width: 0.35, round: 0.00, close: 0.00 },
    E:   { jaw: 0.45, lower: 0.42, upper: 0.30, upperLip: 0.30, lowerLip: 0.38, width: 0.72, round: 0.00, close: 0.00 },
    I:   { jaw: 0.24, lower: 0.18, upper: 0.20, upperLip: 0.35, lowerLip: 0.22, width: 0.95, round: 0.00, close: 0.00 },
    O:   { jaw: 0.55, lower: 0.55, upper: 0.42, upperLip: 0.45, lowerLip: 0.55, width: -0.25, round: 0.82, close: 0.00 },
    U:   { jaw: 0.30, lower: 0.32, upper: 0.24, upperLip: 0.55, lowerLip: 0.50, width: -0.55, round: 1.00, close: 0.00 },
    M:   { jaw: 0.00, lower: 0.00, upper: 0.00, upperLip: -0.35, lowerLip: -0.45, width: 0.00, round: 0.10, close: 1.00 },
    F:   { jaw: 0.10, lower: 0.10, upper: 0.10, upperLip: 0.55, lowerLip: -0.25, width: 0.25, round: 0.00, close: 0.30 },
    L:   { jaw: 0.24, lower: 0.25, upper: 0.15, upperLip: 0.20, lowerLip: 0.35, width: 0.35, round: 0.05, close: 0.00 },
    S:   { jaw: 0.12, lower: 0.12, upper: 0.10, upperLip: 0.25, lowerLip: 0.25, width: 0.55, round: 0.00, close: 0.25 },
    SCH: { jaw: 0.18, lower: 0.18, upper: 0.12, upperLip: 0.40, lowerLip: 0.30, width: -0.35, round: 0.65, close: 0.10 },
    W:   { jaw: 0.14, lower: 0.14, upper: 0.12, upperLip: 0.45, lowerLip: 0.35, width: -0.45, round: 0.85, close: 0.00 },
    K:   { jaw: 0.22, lower: 0.22, upper: 0.12, upperLip: 0.10, lowerLip: 0.25, width: 0.10, round: 0.05, close: 0.00 },
    N:   { jaw: 0.16, lower: 0.16, upper: 0.10, upperLip: 0.10, lowerLip: 0.20, width: 0.15, round: 0.00, close: 0.00 },
    D:   { jaw: 0.18, lower: 0.18, upper: 0.12, upperLip: 0.15, lowerLip: 0.22, width: 0.20, round: 0.00, close: 0.00 }
  };
  var SHAPE_KEYS = ['jaw', 'lower', 'upper', 'upperLip', 'lowerLip', 'width', 'round', 'close'];
  function easeSmooth(t) { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); }
  function mixShape(a, b, w) {
    var out = {};
    for (var i = 0; i < SHAPE_KEYS.length; i++) { var k = SHAPE_KEYS[i]; out[k] = (Number(a[k]) || 0) + ((Number(b[k]) || 0) - (Number(a[k]) || 0)) * w; }
    out.amp = (Number(a.amp) || 0) + ((Number(b.amp) || 0) - (Number(a.amp) || 0)) * w;
    return out;
  }
  function neutralShape(active, amp) {
    var o = {}; for (var i = 0; i < SHAPE_KEYS.length; i++) o[SHAPE_KEYS[i]] = 0;
    o.amp = amp || 0; o.active = !!active; return o;
  }
  function mouthAt(segments, now) {
    // Returns the continuous articulation target at the actually played audio time.
    // Co-articulation blends the last 40 ms of a viseme into the next and carries
    // the previous shape 28 ms into the new one; temporal smoothing happens in the engine.
    if (!segments || !segments.length) return neutralShape(false, 0);
    for (var i = 0; i < segments.length; i++) {
      var chunk = segments[i];
      var t = now - chunk.start;
      if (t < 0 || t >= chunk.duration) continue;
      var timeline = chunk.timeline || {};
      var visemes = timeline.visemes || [];
      var amp = (timeline.amp || [])[Math.floor(t * (timeline.fps || 50))];
      if (amp !== undefined && amp < 0.04) return neutralShape(true, 0);
      for (var j = 0; j < visemes.length; j++) {
        var seg = visemes[j];
        if (t < seg.t0 || t >= seg.t1) continue;
        var base = VISEME_SHAPES[seg.v] || NEUTRAL_SHAPE;
        var shape = {};
        for (var k = 0; k < SHAPE_KEYS.length; k++) shape[SHAPE_KEYS[k]] = Number(base[SHAPE_KEYS[k]]) || 0;
        var next = visemes[j + 1], prev = visemes[j - 1];
        if (next && next.t0 - seg.t1 < 0.02) {
          var remain = seg.t1 - t;
          if (remain < 0.040) {
            var wN = easeSmooth(1 - remain / 0.040) * 0.55;
            shape = mixShape(shape, VISEME_SHAPES[next.v] || NEUTRAL_SHAPE, wN);
          }
        }
        if (prev && seg.t0 - prev.t1 < 0.02) {
          var elapsed = t - seg.t0;
          if (elapsed < 0.028) {
            var wP = easeSmooth(1 - elapsed / 0.028) * 0.45;
            shape = mixShape(shape, VISEME_SHAPES[prev.v] || NEUTRAL_SHAPE, wP);
          }
        }
        shape.amp = amp === undefined ? 0.85 : amp;
        shape.active = true;
        return shape;
      }
      return neutralShape(true, amp === undefined ? 0 : amp);
    }
    return neutralShape(false, 0);
  }

  function CylinderEngine(canvas, options) {
    this.canvas = canvas;
    this.options = options || {};
    this.config = {};
    this.requestedAvatar = String(this.options.avatar || 'mateo_mateo');
    this.requestedOutfit = String(this.options.outfit || 'alltag');
    this.avatar = '';
    this.outfit = '';
    this.loadedAvatar = '';
    this.loadedOutfit = '';
    this.modelLoading = false;
    this.modelToken = 0;
    this.animationsLoading = false;
    this.animationsReady = false;
    this.rig = null;
    this.catalog = [];
    this.rawClips = {};
    this.clipMap = {};
    this.clipMaps = {};
    this.clipMapOrder = [];
    this.bones = {};
    this.rest = {};
    this.restPos = {};
    this._retarget = null;
    this._retargetClips = {};
    this._retargetAvatar = '';
    this.root = null;
    this.bodyMesh = null;
    this.mixer = null;
    this.baseAction = null;
    this.baseClip = '';
    this.baseIndex = 0;
    this.override = null;
    this.overrideChain = null;
    this._overrideStopAt = 0;
    this._mixerTime = 0;
    this._groundIndices = null;
    this._groundVec = null;
    this._bodyAllIndices = null;
    this._feetSamples = null;
    this._modelBaseX = 0;
    this._modelBaseZ = 0;
    this.clockStart = performance.now() / 1000;
    this.perfNow = typeof performance !== 'undefined' ? function () { return performance.now(); } : Date.now;
    this.lastT = 0;
    this.raf = 0;
    this.running = false;
    this.broken = false;
    this._glLost = false;
    this.epoch = this.options.clock ? this.options.clock() : this.clockStart;
    this._lastNow = 0;
    this._lastTickMs = 0;

    // Conversation / behaviour state machine
    this.state = 'IDLE';
    this.stateSince = this.epoch;
    this.lastInteraction = this.epoch;
    this.reactUntil = 0;
    this.emotion = 'neutral';
    this._emotionCur = {};
    this._emotionTarget = EMOTION_DEFS.neutral;
    for (var k in EMOTION_DEFS.neutral) if (k !== 'label') this._emotionCur[k] = EMOTION_DEFS.neutral[k];
    this.gaze = { x: 0, y: 0, tx: 0, ty: 0, next: 0 };
    this.blink = { t: 0, next: 2.3, amt: 0, doubleNext: false, count: 0 };
    this.procOverlay = null;
    this.spontaneous = { enabled: true, gestures: true, speech: false, greeting: true, rest_after_s: 300, speech_min_gap_s: 420 };
    // v84: stage movement area, posture, activity controller, contact surface, private gating
    this.privateMode = false;
    this.posture = 'standing';
    this.stage = { x: 0, z: 0, yaw: 0 };
    this.stageMove = null;
    this.stageBounds = { radius: 0.33, zMin: -0.16, zMax: 0.22 };
    this.contact = { active: false, kind: '', side: 'R', start: 0, dur: 0, weight: 0, surfaceR: 0.72, target: null };
    this.contactPeek = 0;
    this.activityConfig = { level: 'normal', schedule_enabled: false, schedule: [
      { start: '07:00', end: '09:00', level: 'ruhig' }, { start: '09:00', end: '18:00', level: 'normal' },
      { start: '18:00', end: '22:00', level: 'ruhig' }, { start: '22:00', end: '07:00', level: 'nacht' } ] };
    this.activity = { active: false, id: '', group: '', phase: 0, phaseStart: 0, seq: [], nextAt: 0, recent: [], lastClip: '', lastGroup: '',
      posture: 'standing', resumePosture: 'standing', privateActive: false, manualLevel: '', manualSlot: '', effectiveLevel: 'normal',
      conversationPaused: false, lastContactAt: 0, lastPrivateAt: 0, lastTurnAt: 0, lastDiscAt: 0, seqCount: 0 };
    this._debugActivityMinutes = null;
    this.anatomy = { enabled: false, limits: false, debugNoCorrect: false, corrections: 0 };
    this.operatingMode = 'live';
    this.manual = { active: false, playing: false, paused: false, pausedByConv: false, entries: [], index: -1, loopAll: false, loopClip: false,
      current: null, currentEntry: null, currentClip: '', currentLabel: '', transition: null, pausedAt: 0, autoReturnAt: 0,
      pending: false, pendingPayload: null, pendingSince: 0, lastError: '', elapsed: 0, duration: 0, progress: 0,
      pauseOnSpeech: false, pausedByConvAt: 0, pauseLog: [], lastPauseTrigger: '', pauseCount: 0, returning: null };
    this.nextGestureAt = 0;
    this.nextBaseChangeAt = 0;
    this.nextSpeechAt = 0;
    this.lastGestureAt = 0;
    this.lastGestureName = '';
    this.gestureCount = 0;
    this.segments = [];
    this.speaking = false;
    this._mouth = neutralShape(false, 0);
    this._debugMouth = null;
    this.speechUntil = 0;
    this.speechGestureAt = 0;
    this.metrics = { frames: 0, fps: 0, frameMsAvg: 0, frameMsP95: 0, frameTimes: [], headTravel: 0, lastHeadPos: null, lastHeadAt: 0, motionPerSec: 0, footY: 0, rootDrift: 0, feetGrounded: true };
    this.calibration = {
      width: 800, height: 1280, avatar_scale: 1, offset_x: 0, offset_y: 0, camera_fov: 30,
      camera_height: 1, camera_distance: 1, safe_top: 0.03, safe_bottom: 0.04,
      background: '#000000', projection: 'cylinder', wrap_zoom: 1, fullscreen: true
    };
    this._tmpQ = null;
    this._init();
  }

  CylinderEngine.prototype._init = function () {
    var self = this;
    if (!root.THREE || !root.THREE.GLTFLoader) { this.broken = true; return; }
    try {
      var T3 = root.THREE;
      this.renderer = new T3.WebGLRenderer({ canvas: this.canvas, antialias: true, alpha: false, powerPreference: 'high-performance' });
      this.renderer.setPixelRatio(Math.min(2, (typeof window !== 'undefined' && window.devicePixelRatio) || 1));
      this.renderer.setClearColor(0x000000, 1);
      if (T3.sRGBEncoding !== undefined) this.renderer.outputEncoding = T3.sRGBEncoding;
      if (T3.ACESFilmicToneMapping !== undefined) { this.renderer.toneMapping = T3.ACESFilmicToneMapping; this.renderer.toneMappingExposure = 1.08; }
      if (this.canvas && this.canvas.addEventListener) {
        this.canvas.addEventListener('webglcontextlost', function (ev) { try { ev.preventDefault(); } catch (e) {} self._glLost = true; }, false);
        this.canvas.addEventListener('webglcontextrestored', function () { self._glLost = false; self.lastT = 0; self._resize(true); }, false);
      }
    } catch (e) { this.broken = true; this._err(e); return; }
    var T3 = root.THREE;
    this.scene = new T3.Scene();
    this.scene.background = new T3.Color(0x000000);
    this.camera = new T3.PerspectiveCamera(30, 0.625, 0.05, 40);
    this.hemi = new T3.HemisphereLight(0xfff7ef, 0x4a5260, 0.95); this.scene.add(this.hemi);
    this.keyLight = new T3.DirectionalLight(0xfff3e4, 1.28); this.keyLight.position.set(-1.6, 2.8, 2.9); this.scene.add(this.keyLight);
    this.fillLight = new T3.DirectionalLight(0xdbe9ff, 0.70); this.fillLight.position.set(1.9, 1.5, 2.2); this.scene.add(this.fillLight);
    this.rimLight = new T3.DirectionalLight(0xffffff, 0.52); this.rimLight.position.set(0.6, 2.1, -2.6); this.scene.add(this.rimLight);
    this.avatarFill = new T3.PointLight(0xfff5ea, 0.30, 0, 0); this.scene.add(this.avatarFill);
    this.loader = new T3.GLTFLoader();
    this._tmpQ = new T3.Quaternion();
    this._resize(true);
    this._loadAssets();
    this._bindResize();
    this.start();
  };
  CylinderEngine.prototype._err = function (e) {
    if (this.options.onError) { try { this.options.onError(e); } catch (_) {} }
    if (typeof console !== 'undefined' && console.warn) console.warn('[cylinder]', e);
  };
  CylinderEngine.prototype.now = function () {
    return this.options.clock ? this.options.clock() : (this.perfNow() / 1000);
  };
  CylinderEngine.prototype._loadAssets = function () {
    var self = this, T3 = root.THREE;
    this._rigPromise = fetch('/static/cylinder/cylinder_rig.json' + (this._assetVer || ''), { cache: 'no-store' }).then(function (r) { return r.json(); }).then(function (j) { self.rig = j; return j; }).catch(function (e) { self._err(e); });
    var assetVer = '';
    try { var mb = document.querySelector('meta[name="mateo-build"]'); if (mb) assetVer = '?v=' + encodeURIComponent(mb.content || ''); } catch (e) {}
    this._assetVer = assetVer;
    this._catalogPromise = fetch('/static/cylinder/cylinder_animations.json' + assetVer, { cache: 'no-store' }).then(function (r) { return r.json(); }).then(function (j) { self.catalog = (j && j.clips) || []; self.clipInfo = {}; self.catalog.forEach(function (c) { self.clipInfo[c.clip] = c; }); return j; }).catch(function (e) { self._err(e); });
    this.animationsLoading = true;
    this._animPromise = Promise.all([this._rigPromise, this._catalogPromise]).then(function () {
      return fetch('/static/cylinder/cylinder_animations.glb' + (self._assetVer || ''), { cache: 'no-store' });
    }).then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.arrayBuffer(); }).then(function (buf) {
      return new Promise(function (resolve, reject) { self.loader.parse(buf, '', function (gltf) { resolve(gltf); }, reject); });
    }).then(function (gltf) {
      self.animations = gltf.animations || [];
      self.rawClips = {};
      self.animations.forEach(function (c) { self.rawClips[c.name] = c; });
      self.animationsReady = true;
      self.animationsLoading = false;
      if (self.loadedAvatar) self._buildClipMapFor(self.loadedAvatar);
      return self.animations;
    }).catch(function (e) {
      self.animationsLoading = false;
      self._err(e);
      self._animRetryAt = self.now() + 3;
      return [];
    });
  };
  CylinderEngine.prototype._bindResize = function () {
    var self = this;
    if (this._resizeBound || typeof window === 'undefined' || !window.addEventListener) return;
    this._resizeBound = true;
    var fn = function () { if (self._resize(true)) self._applyCamera(); };
    window.addEventListener('resize', fn, { passive: true });
    window.addEventListener('orientationchange', fn, { passive: true });
    if (typeof ResizeObserver !== 'undefined' && this.canvas) {
      try { new ResizeObserver(fn).observe(this.canvas); } catch (e) {}
    }
    if (this.canvas && this.canvas.addEventListener) {
      var touch = function (ev) {
        if (!self.canvas || !self.canvas.getBoundingClientRect) return;
        var r = self.canvas.getBoundingClientRect();
        self.pointerX = clamp(((ev.clientX - r.left) / Math.max(1, r.width) - .5) * 2, -1, 1);
        self.pointerY = clamp(((ev.clientY - r.top) / Math.max(1, r.height) - .5) * 2, -1, 1);
      };
      this.canvas.addEventListener('pointermove', touch, { passive: true });
    }
  };
  CylinderEngine.prototype._resize = function (force) {
    if (!this.canvas || !this.renderer) return false;
    var c = this.canvas, cw = Number(c.clientWidth) || 0, ch = Number(c.clientHeight) || 0;
    if (cw < 2 || ch < 2) {
      var p = c.parentElement;
      if (p && p.getBoundingClientRect) { var pr = p.getBoundingClientRect(); if (pr.width > 2 && pr.height > 2) { cw = pr.width; ch = pr.height; } }
    }
    if (cw < 2 || ch < 2) { cw = Number(this.calibration.width) || 800; ch = Number(this.calibration.height) || 1280; }
    cw = Math.round(cw); ch = Math.round(ch);
    var dpr = (typeof window !== 'undefined' && Number(window.devicePixelRatio)) || 1;
    var pr = Math.max(0.8, Math.min(2, Math.min(dpr, 1.5)));
    var changed = !!(force || cw !== this._cssW || ch !== this._cssH || c.width !== Math.floor(cw * pr) || c.height !== Math.floor(ch * pr));
    if (!changed) return false;
    this._cssW = cw; this._cssH = ch;
    this.renderer.setPixelRatio(pr);
    this.renderer.setSize(cw, ch, false);
    if (this.camera) {
      this.camera.aspect = Math.max(0.2, cw / Math.max(1, ch));
      this.camera.updateProjectionMatrix();
    }
    return true;
  };
  CylinderEngine.prototype.setConfig = function (cfg) {
    if (!cfg || typeof cfg !== 'object') return;
    this.config = cfg;
    if (cfg.calibration) this.setCalibration(cfg.calibration);
    if (cfg.spontaneous) this.setSpontaneous(cfg.spontaneous);
    if (cfg.manual_pause_on_speech !== undefined) this.manual.pauseOnSpeech = !!cfg.manual_pause_on_speech;
    if (cfg.activity) this.setActivityConfig(cfg.activity);
    if (cfg.private_mode !== undefined) this.privateMode = !!cfg.private_mode;
    if (cfg.avatar || cfg.outfit) {
      var av = String(cfg.avatar || this.requestedAvatar || 'mateo_mateo');
      var of = String(cfg.outfit || this.requestedOutfit || 'alltag');
      if (of !== 'alltag' && of !== 'sport' && of !== 'basis' && of !== 'nude') of = 'alltag';
      this.requestedAvatar = av; this.requestedOutfit = of;
      if (this.loadedOutfit && this.loadedOutfit !== 'nude') this._validatePrivateAccess();
      var need = (this.loadedAvatar !== av || this.loadedOutfit !== of);
      if (need && !this.modelLoading) {
        // Outfit swaps on the same avatar apply immediately, even while speaking:
        // the engine keeps camera, position, conversation state and lip sync.
        var outfitOnly = (this.loadedAvatar === av && this.loadedOutfit !== of);
        if (outfitOnly || !this.modelReady || this._canSwitchAvatarNow()) this._requestModel(av, of);
      }
    }
  };
  CylinderEngine.prototype._canSwitchAvatarNow = function () {
    // Never visibly reload a model in the middle of an active conversation.
    return !this.speaking && this.state !== 'SPEAKING' && this.state !== 'THINKING' && this.state !== 'LISTENING' && this.override === null;
  };
  CylinderEngine.prototype.setCalibration = function (cal) {
    if (!cal || typeof cal !== 'object') return;
    var c = this.calibration, oldBg = c.background;
    ['width', 'height', 'avatar_scale', 'offset_x', 'offset_y', 'camera_fov', 'camera_height', 'camera_distance', 'safe_top', 'safe_bottom', 'background', 'projection', 'wrap_zoom', 'fullscreen'].forEach(function (k) {
      if (cal[k] !== undefined && cal[k] !== null) c[k] = cal[k];
    });
    c.avatar_scale = clamp(Number(c.avatar_scale) || 1, 0.5, 1.8);
    c.offset_x = clamp(Number(c.offset_x) || 0, -1, 1);
    c.offset_y = clamp(Number(c.offset_y) || 0, -1, 1);
    c.camera_fov = clamp(Number(c.camera_fov) || 30, 12, 60);
    c.camera_height = clamp(Number(c.camera_height) || 1, 0.4, 1.6);
    c.wrap_zoom = clamp(Number(c.wrap_zoom) || 1, 0.75, 1.35);
    c.camera_distance = clamp(Number(c.camera_distance) || 1, 0.6, 2.0);
    c.safe_top = clamp(Number(c.safe_top) || 0, 0, 0.25);
    c.safe_bottom = clamp(Number(c.safe_bottom) || 0, 0, 0.25);
    if (!/^#[0-9a-fA-F]{6}$/.test(String(c.background || ''))) c.background = '#000000';
    if (this.scene) this.scene.background = new root.THREE.Color(c.background);
    if (this.renderer) this.renderer.setClearColor(new root.THREE.Color(c.background), 1);
    if (this.root) this.root.scale.setScalar(c.avatar_scale);
    if (oldBg !== c.background && this.options.onBackground) this.options.onBackground(c.background);
    this._applyCamera();
  };
  CylinderEngine.prototype.setSpontaneous = function (sp) {
    if (!sp || typeof sp !== 'object') return;
    var s = this.spontaneous;
    ['enabled', 'gestures', 'speech', 'greeting'].forEach(function (k) { if (sp[k] !== undefined) s[k] = !!sp[k]; });
    if (sp.rest_after_s !== undefined) s.rest_after_s = clamp(Number(sp.rest_after_s) || 300, 45, 3600);
    if (sp.speech_min_gap_s !== undefined) s.speech_min_gap_s = clamp(Number(sp.speech_min_gap_s) || 420, 60, 3600);
    if (!s.enabled) { this.nextGestureAt = 0; this.nextSpeechAt = 0; }
  };
  CylinderEngine.prototype.setEmotion = function (id) {
    var raw = String(id || 'neutral').trim().toLowerCase();
    var canon = EMOTION_DEFS[raw] ? raw : (EMOTION_ALIASES[raw] || 'neutral');
    if (canon === this.emotion) return canon;
    this.emotion = canon;
    this._emotionTarget = EMOTION_DEFS[canon];
    this._emotionChangedAt = this.now();
    this.metrics.emotionChanges = (this.metrics.emotionChanges || 0) + 1;
    if (this.options.onEmotion) { try { this.options.onEmotion(canon); } catch (e) {} }
    return canon;
  };
  CylinderEngine.prototype.setConversationState = function (state, opts) {
    var s = String(state || 'IDLE').trim().toUpperCase();
    if (s === 'IDLE' || s === 'ATTENTIVE' || s === 'LISTENING' || s === 'THINKING' || s === 'SPEAKING' || s === 'REACTING' || s === 'RESTING') { /* allowed */ }
    else if (s === 'TALKING') s = 'SPEAKING';
    else if (s === 'SILENT') s = 'IDLE';
    else return this.state;
    var now = this.now();
    opts = opts || {};
    if (s === 'IDLE' && this.speaking && !opts.force) {
      // Keep SPEAKING while audio is actually playing; page sets IDLE when finished.
    }
    if (s !== 'RESTING' || opts.force) this.lastInteraction = now;
    if (s === this.state) return s;
    var prev = this.state;
    this.state = s;
    this.stateSince = now;
    if (s === 'REACTING') this.reactUntil = now + (Number(opts.duration) || 1.9);
    if (s === 'SPEAKING') {
      this.speaking = true;
      this.lastInteraction = now;
      if (opts.emotion) this.setEmotion(opts.emotion);
    } else if (s === 'IDLE' || s === 'RESTING') {
      this.speaking = false;
      this.segments = [];
    } else if (s === 'ATTENTIVE') {
      this.lastInteraction = now;
    } else if (s === 'LISTENING') {
      this.lastInteraction = now;
      if (this.emotion === 'neutral') this.setEmotion('aufmerksam');
    } else if (s === 'THINKING') {
      this.lastInteraction = now;
      if (this.emotion === 'neutral') this.setEmotion('nachdenklich');
    }
    if (s === 'SPEAKING' || s === 'LISTENING' || s === 'THINKING') {
      this._stateOverride(prev, s);
    } else if (s === 'IDLE' || s === 'RESTING') {
      if (this.override && (this.override.layer === 'state' || this.override.layer === 'speech')) this._endOverride(0.55);
    }
    if (this.options.onState) { try { this.options.onState(s, prev); } catch (e) {} }
    this.metrics.stateChanges = (this.metrics.stateChanges || 0) + 1;
    return s;
  };
  CylinderEngine.prototype._stateOverride = function (prev, next) {
    var now = this.now();
    if (next === 'LISTENING') {
      if (!this.override || this.override.layer !== 'state') this._playOverride('listen', { layer: 'state', fadeIn: 0.65, loop: true });
    } else if (next === 'THINKING') {
      if (!this.override || this.override.layer !== 'state') this._playOverride('think', { layer: 'state', fadeIn: 0.55, loop: true });
    } else if (next === 'SPEAKING') {
      if (!this.override || (this.override.layer !== 'speech' && this.override.layer !== 'gesture')) {
        this._playSpeechGesture(now);
      }
    }
  };
  CylinderEngine.prototype.notifyInteraction = function () {
    var now = this.now();
    this.lastInteraction = now;
    if (this.state === 'RESTING') this.setConversationState('IDLE', { force: true });
  };
  CylinderEngine.prototype.triggerAttentive = function () {
    var now = this.now();
    this.lastInteraction = now;
    if (this.state === 'IDLE' || this.state === 'RESTING') {
      this.setConversationState('ATTENTIVE');
      this._queueProc('nod', 0.18, 0.8);
    }
  };
  CylinderEngine.prototype.sessionGreeting = function () {
    var now = this.now();
    this.lastInteraction = now;
    this.setEmotion('freundlich');
    this.playGesture(this.spontaneous.greeting ? 'greet_wave' : 'nod');
    this.nextGestureAt = now + 9 + Math.random() * 7;
  };
  CylinderEngine.prototype.playGesture = function (type, opts) {
    var now = this.now();
    opts = opts || {};
    // v88: conversation/spontaneous gestures must never reset manual playback or rest.
    if (this.operatingMode === 'manual') return false;
    if (!this.modelReady && false) return false;
    var name = String(type || '').trim();
    // Accept direct clip names from the curated catalog as well.
    var def = GESTURES[name];
    if (!def && this.clipInfo && this.clipInfo[name]) def = { clip: name, max: Math.min(7, Number(this.clipInfo[name].duration) || 5) };
    if (!def) return false;
    if (!opts.spontaneous) this.lastInteraction = now;
    if (def.proc) {
      this._queueProc(def.proc, 1, def.dur);
      this.gestureCount++;
      this.metrics.gestureCount = this.gestureCount;
      this.lastGestureAt = now; this.lastGestureName = name;
      if (this.options.onGesture) { try { this.options.onGesture(name); } catch (e) {} }
      return true;
    }
    if (!this.clipMap || !this.clipMap[def.clip]) return false;
    var gInfo = this.clipInfo && this.clipInfo[def.clip];
    if (this.posture !== 'standing' && gInfo && gInfo.posture === 'stehend') {
      this.activity.active = false; this.activity.seq = []; this.activity.privateActive = false;
      this._endContact();
      this.posture = 'standing';
      this._moveStage({ dx: 0, dz: 0, dur: 0.7, front: true });
      if (this.clipMap.stand || this.clipMap.relaxed) this._playBase(this.clipMap.stand ? 'stand' : 'relaxed', 0.5);
    }
    this._playOverride(def.clip, { layer: 'gesture', fadeIn: 0.42, max: def.max });
    this.gestureCount++;
    this.metrics.gestureCount = this.gestureCount;
    this.lastGestureAt = now; this.lastGestureName = name;
    if (this.options.onGesture) { try { this.options.onGesture(name); } catch (e) {} }
    return true;
  };
  CylinderEngine.prototype._queueProc = function (type, amp, dur) {
    var now = this.now();
    this.procOverlay = { type: type, amp: amp === undefined ? 1 : amp, dur: dur || 1.0, start: now };
  };
  CylinderEngine.prototype._playSpeechGesture = function (now) {
    var pool = ['talk', 'ls_talk2_02', 'ls_talk2_03', 'a2_stehgespraech_01', 'a2_stehgespraech_03', 'expressive_1', 'expressive_2'];
    if (this.emotion === 'froehlich') pool = ['a2_stehgespraech_01', 'ls_talk2_03', 'expressive_2', 'talk'];
    else if (this.emotion === 'veraergert' || this.emotion === 'genervt') pool = ['ls_talk2_05', 'a2_stehgespraech_03'];
    else if (this.emotion === 'traurig') pool = ['ls_talk2_07', 'a2_stehgespraech_01'];
    else if (this.emotion === 'nachdenklich') pool = ['talk', 'a2_stehgespraech_01'];
    pool = pool.filter(function (n) { return !!(this.clipMap && this.clipMap[n]); }, this);
    if (!pool.length) return;
    var pick = pool[Math.floor(Math.random() * pool.length)];
    this._playOverride(pick, { layer: 'speech', fadeIn: 0.55, loop: true, max: 4.4 + Math.random() * 1.6 });
    this.speechGestureAt = now + 3.8 + Math.random() * 1.8;
  };
  CylinderEngine.prototype.addTimeline = function (timeline, visualStart, duration) {
    if (!timeline && !(duration > 0)) return;
    this.segments.push({ timeline: timeline || null, start: Number(visualStart) || this.now(), duration: Math.max(0.05, Number(duration) || 0.5) });
    if (this.segments.length > 40) this.segments.shift();
    this.speaking = true;
    this.lastInteraction = this.now();
    this.speechUntil = Math.max(this.speechUntil || 0, (Number(visualStart) || this.now()) + Math.max(0.05, Number(duration) || 0.5));
    if (this.state !== 'SPEAKING') this.setConversationState('SPEAKING');
  };
  CylinderEngine.prototype.clearSpeech = function () {
    this.segments = [];
    this.speaking = false;
    this.speechUntil = 0;
    if (this.state === 'SPEAKING') this.setConversationState('IDLE', { force: true });
  };
  CylinderEngine.prototype._playOverride = function (clipName, opts) {
    this._ensureMixerActions();
    if (!this.mixer || !this.clipMap || !this.clipMap[clipName]) return false;
    var T3 = root.THREE;
    opts = opts || {};
    var layer = opts.layer || 'gesture';
    // v88: manual mode is a distinct operating mode. Only manual playback (or the
    // phases of a manual playlist activity) may take over while manual mode is active;
    // Activity Controller, spontaneous gestures, state/speech gestures must never
    // overwrite or reset manual playback/rest. Lip sync stays procedural and works.
    if (this.operatingMode === 'manual' && layer !== 'manual' && layer !== 'manual_transition' &&
        !(this.activity && this.activity.manualMode)) return false;
    var now = this.now();
    var clip = this.clipMap[clipName];
    var fadeIn = Number(opts.fadeIn) || 0.45;
    var maxDur = Number(opts.max) || Math.min(clip.duration || 5, 7);
    var loop = !!opts.loop;
    var old = this.override;
    var act = this.mixer.clipAction(clip);
    var same = !!(old && old.action === act);
    if (!same) act.stop();
    act.reset();
    act.enabled = true;
    act.setEffectiveTimeScale(1);
    act.setEffectiveWeight(1);
    act.clampWhenFinished = !loop;
    act.setLoop(loop ? T3.LoopRepeat : T3.LoopOnce, loop ? Infinity : 1);
    if (opts.offset) { try { act.time = Math.max(0, Number(opts.offset) || 0); } catch (e) {} }
    var fadeUsed = 0;
    if (old && old.action && !same) {
      // Direct crossfade from the previous clip/override so the avatar never becomes invisible.
      var maxFade = (layer === 'manual' || layer === 'manual_transition') ? 1.45 : 0.55;
      fadeUsed = Math.min(maxFade, fadeIn);
      act.play();
      if (old.action.isRunning()) act.crossFadeFrom(old.action, fadeUsed, false);
      else if (this.baseAction && this.baseAction.isRunning()) act.crossFadeFrom(this.baseAction, fadeIn, false);
      this._retireAction(old.action, now + fadeUsed + 0.2);
    } else if (same) {
      act.play();
    } else if (this.baseAction) {
      act.play();
      if (this.baseAction.isRunning()) act.crossFadeFrom(this.baseAction, fadeIn, false);
    } else {
      act.play();
    }
    var info = this.clipInfo && this.clipInfo[clipName];
    var rootMotion = null;
    if (opts.rootMotion && info && info.root_motion && !loop) {
      var rm = info.root_motion, maxExc = 0;
      for (var ri = 0; ri < rm.dx.length; ri++) maxExc = Math.max(maxExc, Math.sqrt(rm.dx[ri] * rm.dx[ri] + rm.dz[ri] * rm.dz[ri]));
      rootMotion = { curve: rm, scale: Math.min(1, (this.stageBounds.radius * 0.98) / Math.max(0.001, maxExc)), baseX: this.stage.x, baseZ: this.stage.z, baseYaw: this.stage.yaw, start: now, dur: Math.max(0.3, Math.min(maxDur, clip.duration || maxDur)) };
      this.stageMove = null;
    }
    this.override = { action: act, name: clipName, layer: opts.layer || 'gesture', start: now, until: now + Math.max(0.2, Math.min(maxDur, loop ? maxDur : Math.min(maxDur, clip.duration || maxDur))), fadeIn: fadeIn, loop: loop, grace: now + fadeIn + (clip.duration || maxDur) + 0.3, rootMotion: rootMotion };
    this.currentOverride = clipName;
    this.metrics.gesturePlays = (this.metrics.gesturePlays || 0) + 1;
    return true;
  };
  CylinderEngine.prototype._endOverride = function (fadeOut) {
    var ov = this.override;
    if (!ov) return;
    var fo = fadeOut === undefined ? 0.55 : fadeOut;
    var base = this.baseAction;
    if (base && this.mixer) {
      base.enabled = true;
      base.setEffectiveWeight(1);
      if (!base.isRunning()) base.play();
      if (ov.action && ov.action.isRunning()) base.crossFadeFrom(ov.action, fo, false);
      else base.setEffectiveWeight(1);
      // Ensure base timing continues naturally.
    }
    this._overrideStopAt = this.now() + fo + 0.12;
    this._stoppingOverride = ov;
    if (ov.rootMotion) { this.stage.yaw = this._normYaw(this.stage.yaw); this._clampStage(); }
    this.override = null;
    this.currentOverride = '';
  };
  CylinderEngine.prototype._retireAction = function (action, at) {
    if (!action) return;
    if (!this._retiringActions) this._retiringActions = [];
    if (this._retiringActions.indexOf(action) < 0) this._retiringActions.push({ action: action, at: at });
  };
  CylinderEngine.prototype._ensureMixerActions = function () {
    if (!this.mixer || !this.root) return;
    if (!this.baseAction && this.baseClip && this.clipMap && this.clipMap[this.baseClip]) {
      var T3 = root.THREE;
      var clip = this.clipMap[this.baseClip];
      var act = this.mixer.clipAction(clip);
      act.reset(); act.setLoop(T3.LoopRepeat, Infinity); act.enabled = true; act.setEffectiveWeight(1); act.play();
      this.baseAction = act;
    }
  };
  CylinderEngine.prototype._playBase = function (clipName, fade) {
    if (!this.mixer || !this.clipMap || !this.clipMap[clipName]) return false;
    if (this.baseClip === clipName && this.baseAction && this.baseAction.isRunning()) return true;
    var T3 = root.THREE;
    var clip = this.clipMap[clipName];
    var old = this.baseAction;
    var act = this.mixer.clipAction(clip);
    act.stop(); act.reset(); act.enabled = true; act.setEffectiveWeight(1); act.setEffectiveTimeScale(1);
    act.setLoop(T3.LoopRepeat, Infinity);
    act.play();
    if (old && old !== act && old.isRunning() && !this.override) act.crossFadeFrom(old, fade === undefined ? 1.0 : fade, false);
    else if (old && old !== act && this.override) act.setEffectiveWeight(0);
    this.baseAction = act;
    this.baseClip = clipName;
    // When returning from an override, keep the base action available for the crossfade.
    return true;
  };
  CylinderEngine.prototype._changeBaseClip = function (now) {
    if (!this.clipMap || !Object.keys(this.clipMap).length) return;
    var self = this, group = this._postureGroup(this.posture);
    var baseExclude = { a2_gehstil_01: 1, a2_gehstil_02: 1, dance_step_touch: 1, a2_gespraech_winken_02: 1, a2_gespraech_winken_03: 1 };
    var pool = (this.catalog || []).filter(function (c) {
      return c.group === group && self.clipMap[c.clip] && !c.private && c.clip !== self.baseClip && !baseExclude[c.clip];
    }).map(function (c) { return c.clip; });
    if (!pool.length) pool = ['breath', 'stand', 'relaxed', 'weight_shift'].filter(function (n) { return !!self.clipMap[n] && n !== self.baseClip; });
    if (this.state === 'RESTING') pool = pool.filter(function (n) { return n === 'breath' || n === 'relaxed' || (self.clipInfo[n] && self.clipInfo[n].group === group); });
    if (!pool.length) return;
    var pick = pool[Math.floor(Math.random() * pool.length)];
    if (!this.override) this._playBase(pick, 1.5);
    else this._pendingBase = pick;
    this.baseIndex++;
    this.nextBaseChangeAt = now + 14 + Math.random() * 14;
  };
  CylinderEngine.prototype._buildClipMapFor = function (avatar) {
    var self = this, T3 = root.THREE;
    if (!this.rig || !this.animationsReady || !this.loadedAvatar || this.loadedAvatar !== avatar) return;
    if (this._retarget && this._retargetAvatar !== avatar) this._retarget = null;
    if (!this._retarget) this._prepareRetarget(avatar);
    var map = {};
    var raw = this.rawClips;
    this._retargetClips = {};
    for (var name in raw) {
      try {
        var cached = this._retarget.identical ? raw[name] : this._retargetClip(raw[name]);
        cached = this._neutralizeRootClip(cached);
        this._retargetClips[name] = cached;
        map[name] = cached;
      } catch (e) { this._err(e); }
    }
    this.clipMap = map; this.clipMapReady = true;
    this.override = null; this.currentOverride = ''; this._stoppingOverride = null;
    if (this.mixer) { try { this.mixer.stopAllAction(); } catch (e) {} }
    this.mixer = new T3.AnimationMixer(this.root);
    this.baseAction = null; this.baseClip = '';
    // Base layer starts immediately with the first available breathing/standing clip.
    var start = map.breath ? 'breath' : (map.stand ? 'stand' : Object.keys(map)[0]);
    if (this.posture && this.posture !== 'standing') {
      var pg = this._postureGroup(this.posture);
      var pc = (this.catalog || []).filter(function (c) { return c.group === pg && map[c.clip] && !c.private; });
      if (pc.length) start = pc[Math.floor(Math.random() * pc.length)].clip;
    }
    if (start) this._playBase(start, 0);
    this._resetClipsChanged = false;
    if (this.operatingMode === 'manual') {
      try { this._manualOnClipsReady(); } catch (e) { this._err(e); }
    }
    if (this.options.onClipsReady) { try { this.options.onClipsReady(Object.keys(map)); } catch (e) {} }
  };
  CylinderEngine.prototype._captureRootFrames = function () {
    var T3 = root.THREE;
    this._rootFrames = {};
    if (!this.bones || !this.root) return;
    this.root.updateMatrixWorld(true);
    for (var i = 0; i < 2; i++) {
      var name = i ? 'b__ROOT_bind__' : 'b__ROOT__';
      var bone = this.bones[name];
      if (!bone || !bone.parent) continue;
      var pq = new T3.Quaternion(), pp = new T3.Vector3();
      bone.parent.getWorldQuaternion(pq); bone.parent.getWorldPosition(pp);
      var rp = (this.restPos && this.restPos[name]) || bone.position;
      var w = new T3.Vector3(rp.x, rp.y, rp.z).applyQuaternion(pq).add(pp);
      this._rootFrames[name] = { pq: pq, ipq: new T3.Quaternion(-pq.x, -pq.y, -pq.z, pq.w), pp: pp, w: w };
    }
  };
  CylinderEngine.prototype._neutralizeRootClip = function (clip) {
    if (!clip) return clip;
    var T3 = root.THREE, tracks = clip.tracks || [], outTracks = null;
    var v = new T3.Vector3();
    for (var i = 0; i < tracks.length; i++) {
      var tr = tracks[i], name = tr.name || '';
      // Root translation and rotation are driven by the controlled stage/root-motion
      // curve from the catalog (never by uncontrolled clip drift or a snap-back).
      if (name === 'b__ROOT_bind__.position' || name === 'b__ROOT__.position') {
        var boneName = name.slice(0, -9);
        var fr = this._rootFrames ? this._rootFrames[boneName] : null;
        if (!fr || !tr.values) continue;
        var n = tr.times ? tr.times.length : 0;
        var vals = new Float32Array(tr.values), dirty = false;
        for (var k = 0; k < n; k++) {
          v.set(vals[k * 3], vals[k * 3 + 1], vals[k * 3 + 2]);
          v.applyQuaternion(fr.pq).add(fr.pp);
          if (Math.abs(v.x - fr.w.x) > 1e-6 || Math.abs(v.z - fr.w.z) > 1e-6) {
            dirty = true;
            v.x = fr.w.x; v.z = fr.w.z;
            v.sub(fr.pp).applyQuaternion(fr.ipq);
            vals[k * 3] = v.x; vals[k * 3 + 1] = v.y; vals[k * 3 + 2] = v.z;
          }
        }
        if (dirty) {
          if (!outTracks) outTracks = tracks.slice();
          outTracks[i] = new T3.VectorKeyframeTrack(name, tr.times, vals);
        }
      } else if (name === 'b__ROOT_bind__.quaternion' || name === 'b__ROOT__.quaternion') {
        if (!tr.values || tr.values.length < 4) continue;
        if (!outTracks) outTracks = tracks.slice();
        var dur = Math.max(0.05, clip.duration || 0.05);
        var qv = new Float32Array(8);
        var qx = tr.values[0], qy = tr.values[1], qz = tr.values[2], qw = tr.values[3];
        var ql = Math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw) || 1;
        qx /= ql; qy /= ql; qz /= ql; qw /= ql;
        qv[0] = qx; qv[1] = qy; qv[2] = qz; qv[3] = qw;
        qv[4] = qx; qv[5] = qy; qv[6] = qz; qv[7] = qw;
        outTracks[i] = new T3.QuaternionKeyframeTrack(name, new Float32Array([0, dur]), qv);
      }
    }
    if (!outTracks) return clip;
    return new T3.AnimationClip(clip.name, clip.duration, outTracks);
  };
  CylinderEngine.prototype._prepareRetarget = function (avatar) {
    var sk = { avatar: avatar, names: [], nameToIdx: {}, parentIdx: [], order: [], identical: true };
    var bones = this.bones || {};
    var sourceRot = this.rig.rot, sourcePos = this.rig.pos;
    var name, bone;
    for (name in bones) {
      if (name.indexOf('b__') !== 0 || !sourceRot[name]) continue;
      sk.nameToIdx[name] = sk.names.length;
      sk.names.push(name);
    }
    var n = sk.names.length;
    var srcRest = new Float32Array(n * 4), tgtRest = new Float32Array(n * 4);
    var srcRestPos = new Float32Array(n * 3), tgtRestPos = new Float32Array(n * 3);
    for (var i = 0; i < n; i++) {
      name = sk.names[i];
      var sr = sourceRot[name], tr = this.rest[name];
      srcRest[i * 4] = sr[0]; srcRest[i * 4 + 1] = sr[1]; srcRest[i * 4 + 2] = sr[2]; srcRest[i * 4 + 3] = sr[3];
      if (tr) {
        tgtRest[i * 4] = tr.x; tgtRest[i * 4 + 1] = tr.y; tgtRest[i * 4 + 2] = tr.z; tgtRest[i * 4 + 3] = tr.w;
        if (Math.abs(sr[0] - tr.x) > 1e-4 || Math.abs(sr[1] - tr.y) > 1e-4 || Math.abs(sr[2] - tr.z) > 1e-4 || Math.abs(sr[3] - tr.w) > 1e-4) sk.identical = false;
      } else { tgtRest[i * 4] = sr[0]; tgtRest[i * 4 + 1] = sr[1]; tgtRest[i * 4 + 2] = sr[2]; tgtRest[i * 4 + 3] = sr[3]; sk.identical = false; }
      var sp = sourcePos[name] || [0, 0, 0], tp = this.restPos[name];
      srcRestPos[i * 3] = sp[0]; srcRestPos[i * 3 + 1] = sp[1]; srcRestPos[i * 3 + 2] = sp[2];
      if (tp) {
        tgtRestPos[i * 3] = tp.x; tgtRestPos[i * 3 + 1] = tp.y; tgtRestPos[i * 3 + 2] = tp.z;
        if (Math.abs(sp[0] - tp.x) > 1e-4 || Math.abs(sp[1] - tp.y) > 1e-4 || Math.abs(sp[2] - tp.z) > 1e-4) sk.identical = false;
      } else { tgtRestPos[i * 3] = sp[0]; tgtRestPos[i * 3 + 1] = sp[1]; tgtRestPos[i * 3 + 2] = sp[2]; sk.identical = false; }
    }
    sk.parentIdx = new Int32Array(n);
    for (i = 0; i < n; i++) {
      bone = bones[sk.names[i]];
      var pname = bone && bone.parent && bone.parent.name;
      sk.parentIdx[i] = (pname && sk.nameToIdx[pname] !== undefined) ? sk.nameToIdx[pname] : -1;
    }
    var visited = new Uint8Array(n), order = [];
    function visit(idx) { if (visited[idx]) return; var pidx = sk.parentIdx[idx]; if (pidx >= 0) visit(pidx); visited[idx] = 1; order.push(idx); }
    for (i = 0; i < n; i++) visit(i);
    sk.order = order;
    sk.srcW0 = new Float32Array(n * 4); sk.tgtW0 = new Float32Array(n * 4); sk.invSrcW0 = new Float32Array(n * 4);
    for (var oi = 0; oi < order.length; oi++) {
      i = order[oi]; var pi = sk.parentIdx[i];
      if (pi >= 0) {
        qMulStore(sk.srcW0, pi * 4, srcRest, i * 4, sk.srcW0, i * 4);
        qMulStore(sk.tgtW0, pi * 4, tgtRest, i * 4, sk.tgtW0, i * 4);
      } else {
        sk.srcW0[i * 4] = srcRest[i * 4]; sk.srcW0[i * 4 + 1] = srcRest[i * 4 + 1]; sk.srcW0[i * 4 + 2] = srcRest[i * 4 + 2]; sk.srcW0[i * 4 + 3] = srcRest[i * 4 + 3];
        sk.tgtW0[i * 4] = tgtRest[i * 4]; sk.tgtW0[i * 4 + 1] = tgtRest[i * 4 + 1]; sk.tgtW0[i * 4 + 2] = tgtRest[i * 4 + 2]; sk.tgtW0[i * 4 + 3] = tgtRest[i * 4 + 3];
      }
      qInvCopy(sk.srcW0, i * 4, sk.invSrcW0, i * 4);
    }
    sk.srcRest = srcRest; sk.tgtRest = tgtRest; sk.srcRestPos = srcRestPos; sk.tgtRestPos = tgtRestPos;
    this._retarget = sk; this._retargetAvatar = avatar; this._retargetClips = {};
  };
  CylinderEngine.prototype._retargetClip = function (rawClip) {
    var T3 = root.THREE, sk = this._retarget, n = sk.names.length;
    var rTracks = new Array(n), pTracks = new Array(n);
    for (var ti = 0; ti < rawClip.tracks.length; ti++) {
      var tr = rawClip.tracks[ti], tname = tr.name || '';
      if (tname.slice(-11) === '.quaternion') {
        var bidx = sk.nameToIdx[tname.slice(0, -11)];
        if (bidx !== undefined) rTracks[bidx] = tr;
      } else if (tname.slice(-9) === '.position') {
        var pidx = sk.nameToIdx[tname.slice(0, -9)];
        if (pidx !== undefined) pTracks[pidx] = tr;
      }
    }
    var master = null;
    for (var i = 0; i < n; i++) {
      var t1 = rTracks[i], t2 = pTracks[i];
      if (t1 && (!master || t1.times.length > master.length)) master = t1.times;
      if (t2 && (!master || t2.times.length > master.length)) master = t2.times;
    }
    if (!master || !master.length) return rawClip;
    var K = master.length, times = new Float32Array(K);
    for (var k = 0; k < K; k++) times[k] = master[k];
    var dur = rawClip.duration || (K > 1 ? times[K - 1] : 1);
    var rConst = new Uint8Array(n), pConst = new Uint8Array(n);
    function isConst(tr, comps) {
      if (!tr) return true;
      var keys = tr.times.length; if (keys <= 1) return true;
      var v = tr.values;
      for (var kk = 1; kk < keys; kk++) for (var c = 0; c < comps; c++) if (Math.abs(v[kk * comps + c] - v[c]) > 2e-4) return false;
      return true;
    }
    for (i = 0; i < n; i++) { if (rTracks[i]) rConst[i] = isConst(rTracks[i], 4) ? 1 : 0; if (pTracks[i]) pConst[i] = isConst(pTracks[i], 3) ? 1 : 0; }
    var rCur = new Int32Array(n), pCur = new Int32Array(n);
    var sq = new Float32Array(n * 4), sp = new Float32Array(n * 3), sw = new Float32Array(n * 4), tw = new Float32Array(n * 4);
    var tqOut = new Float32Array(n * K * 4), tpOut = new Float32Array(n * K * 3);
    var tmpQ = new Float32Array(4), tmpQ2 = new Float32Array(4), tmpV = new Float32Array(3), tmpV2 = new Float32Array(3);
    function sampleQuat(idx, t, out, off) {
      var tr = rTracks[idx];
      if (!tr) { out[off] = sk.srcRest[idx * 4]; out[off + 1] = sk.srcRest[idx * 4 + 1]; out[off + 2] = sk.srcRest[idx * 4 + 2]; out[off + 3] = sk.srcRest[idx * 4 + 3]; return; }
      var vals = tr.values, nk = tr.times.length;
      if (rConst[idx] || nk <= 1) { out[off] = vals[0]; out[off + 1] = vals[1]; out[off + 2] = vals[2]; out[off + 3] = vals[3]; return; }
      var tt = tr.times, ci = rCur[idx];
      if (ci > nk - 2) ci = nk - 2;
      while (ci < nk - 2 && t > tt[ci + 1] + 1e-6) ci++;
      while (ci > 0 && t < tt[ci] - 1e-6) ci--;
      rCur[idx] = ci;
      if (t <= tt[0] + 1e-6) { out[off] = vals[0]; out[off + 1] = vals[1]; out[off + 2] = vals[2]; out[off + 3] = vals[3]; return; }
      if (t >= tt[nk - 1] - 1e-6) { var e = (nk - 1) * 4; out[off] = vals[e]; out[off + 1] = vals[e + 1]; out[off + 2] = vals[e + 2]; out[off + 3] = vals[e + 3]; return; }
      var t0 = tt[ci], t1 = tt[ci + 1], a = (t - t0) / Math.max(1e-9, t1 - t0), b = 1 - a;
      qNormInto(vals[ci * 4] * b + vals[(ci + 1) * 4] * a, vals[ci * 4 + 1] * b + vals[(ci + 1) * 4 + 1] * a, vals[ci * 4 + 2] * b + vals[(ci + 1) * 4 + 2] * a, vals[ci * 4 + 3] * b + vals[(ci + 1) * 4 + 3] * a, out, off);
    }
    function samplePos(idx, t, out, off) {
      var tr = pTracks[idx];
      if (!tr) { out[off] = sk.srcRestPos[idx * 3]; out[off + 1] = sk.srcRestPos[idx * 3 + 1]; out[off + 2] = sk.srcRestPos[idx * 3 + 2]; return; }
      var vals = tr.values, nk = tr.times.length;
      if (pConst[idx] || nk <= 1) { out[off] = vals[0]; out[off + 1] = vals[1]; out[off + 2] = vals[2]; return; }
      var tt = tr.times, ci = pCur[idx];
      if (ci > nk - 2) ci = nk - 2;
      while (ci < nk - 2 && t > tt[ci + 1] + 1e-6) ci++;
      while (ci > 0 && t < tt[ci] - 1e-6) ci--;
      pCur[idx] = ci;
      if (t <= tt[0] + 1e-6) { out[off] = vals[0]; out[off + 1] = vals[1]; out[off + 2] = vals[2]; return; }
      if (t >= tt[nk - 1] - 1e-6) { var e = (nk - 1) * 3; out[off] = vals[e]; out[off + 1] = vals[e + 1]; out[off + 2] = vals[e + 2]; return; }
      var t0 = tt[ci], t1 = tt[ci + 1], a = (t - t0) / Math.max(1e-9, t1 - t0), b = 1 - a;
      out[off] = vals[ci * 3] * b + vals[(ci + 1) * 3] * a; out[off + 1] = vals[ci * 3 + 1] * b + vals[(ci + 1) * 3 + 1] * a; out[off + 2] = vals[ci * 3 + 2] * b + vals[(ci + 1) * 3 + 2] * a;
    }
    for (k = 0; k < K; k++) {
      var t = times[k];
      for (i = 0; i < n; i++) { sampleQuat(i, t, sq, i * 4); if (pTracks[i]) samplePos(i, t, sp, i * 3); }
      for (var oi = 0; oi < sk.order.length; oi++) {
        i = sk.order[oi]; var pi = sk.parentIdx[i];
        if (pi >= 0) qMulStore(sw, pi * 4, sq, i * 4, sw, i * 4); else { sw[i * 4] = sq[i * 4]; sw[i * 4 + 1] = sq[i * 4 + 1]; sw[i * 4 + 2] = sq[i * 4 + 2]; sw[i * 4 + 3] = sq[i * 4 + 3]; }
        qMulStore(sw, i * 4, sk.invSrcW0, i * 4, tmpQ, 0);
        qMulStore(tmpQ, 0, sk.tgtW0, i * 4, tw, i * 4);
        if (pi >= 0) { qInvCopy(tw, pi * 4, tmpQ2, 0); qMulStore(tmpQ2, 0, tw, i * 4, tqOut, (i * K + k) * 4); }
        else { tqOut[(i * K + k) * 4] = tw[i * 4]; tqOut[(i * K + k) * 4 + 1] = tw[i * 4 + 1]; tqOut[(i * K + k) * 4 + 2] = tw[i * 4 + 2]; tqOut[(i * K + k) * 4 + 3] = tw[i * 4 + 3]; }
        if (pTracks[i]) {
          var dx = sp[i * 3] - sk.srcRestPos[i * 3], dy = sp[i * 3 + 1] - sk.srcRestPos[i * 3 + 1], dz = sp[i * 3 + 2] - sk.srcRestPos[i * 3 + 2];
          if (pi >= 0) {
            qRotVec(sw, pi * 4, dx, dy, dz, tmpV, 0);
            qInvCopy(tw, pi * 4, tmpQ2, 0);
            qRotVec(tmpQ2, 0, tmpV[0], tmpV[1], tmpV[2], tmpV2, 0);
          } else { tmpV2[0] = dx; tmpV2[1] = dy; tmpV2[2] = dz; }
          tpOut[(i * K + k) * 3] = sk.tgtRestPos[i * 3] + tmpV2[0];
          tpOut[(i * K + k) * 3 + 1] = sk.tgtRestPos[i * 3 + 1] + tmpV2[1];
          tpOut[(i * K + k) * 3 + 2] = sk.tgtRestPos[i * 3 + 2] + tmpV2[2];
        }
      }
    }
    var outTracks = [];
    var eqTime = new Float32Array([0, Math.max(dur, 1 / 30)]);
    for (i = 0; i < n; i++) {
      var bname = sk.names[i];
      if (rTracks[i]) {
        if (rConst[i]) {
          var qv = new Float32Array(8); var off0 = i * K * 4;
          qv[0] = tqOut[off0]; qv[1] = tqOut[off0 + 1]; qv[2] = tqOut[off0 + 2]; qv[3] = tqOut[off0 + 3];
          qv[4] = qv[0]; qv[5] = qv[1]; qv[6] = qv[2]; qv[7] = qv[3];
          outTracks.push(new T3.QuaternionKeyframeTrack(bname + '.quaternion', eqTime, qv));
        } else {
          var rv = new Float32Array(K * 4);
          for (k = 0; k < K; k++) { var so = (i * K + k) * 4; rv[k * 4] = tqOut[so]; rv[k * 4 + 1] = tqOut[so + 1]; rv[k * 4 + 2] = tqOut[so + 2]; rv[k * 4 + 3] = tqOut[so + 3]; }
          outTracks.push(new T3.QuaternionKeyframeTrack(bname + '.quaternion', times, rv));
        }
      }
      if (pTracks[i]) {
        if (pConst[i]) {
          var pv = new Float32Array(6); var po0 = i * K * 3;
          var x0 = tpOut[po0], y0 = tpOut[po0 + 1], z0 = tpOut[po0 + 2];
          if (Math.abs(x0 - sk.tgtRestPos[i * 3]) < 2e-4 && Math.abs(y0 - sk.tgtRestPos[i * 3 + 1]) < 2e-4 && Math.abs(z0 - sk.tgtRestPos[i * 3 + 2]) < 2e-4) continue;
          pv[0] = x0; pv[1] = y0; pv[2] = z0; pv[3] = x0; pv[4] = y0; pv[5] = z0;
          outTracks.push(new T3.VectorKeyframeTrack(bname + '.position', eqTime, pv));
        } else {
          var pv2 = new Float32Array(K * 3);
          for (k = 0; k < K; k++) { var so2 = (i * K + k) * 3; pv2[k * 3] = tpOut[so2]; pv2[k * 3 + 1] = tpOut[so2 + 1]; pv2[k * 3 + 2] = tpOut[so2 + 2]; }
          outTracks.push(new T3.VectorKeyframeTrack(bname + '.position', times, pv2));
        }
      }
    }
    return new T3.AnimationClip(rawClip.name, dur, outTracks);
  };
  CylinderEngine.prototype._requestModel = function (avatar, outfit) {
    var self = this, token = ++this.modelToken;
    this.modelLoading = true;
    var ver = '';
    try { var meta = document.querySelector('meta[name="mateo-build"]'); if (meta) ver = '?v=' + encodeURIComponent(meta.content || ''); } catch (e) {}
    var noHair = '';
    try { if (typeof location !== 'undefined' && /[?&]hair=0(?:&|$)/.test(location.search || '')) noHair = '&hair=0'; } catch (e) {}
    var url = '/api/avatar/3d/model/' + encodeURIComponent(avatar) + '/' + encodeURIComponent(outfit) + (ver ? ver + '&cylinder=1' : '?cylinder=1') + noHair;
    fetch(url, { credentials: 'same-origin', cache: 'force-cache' }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.arrayBuffer();
    }).then(function (buf) {
      if (token !== self.modelToken) return;
      self._installBuffer(buf, avatar, outfit, token);
    }).catch(function (e) {
      if (token !== self.modelToken) return;
      self.modelLoading = false;
      self._err(e);
      self._modelRetryAt = self.now() + 2.5;
    });
  };
  CylinderEngine.prototype._installBuffer = function (buf, avatar, outfit, token) {
    var self = this;
    new Promise(function (resolve, reject) { self.loader.parse(buf, '', function (gltf) { resolve(gltf); }, reject); }).then(function (gltf) {
      if (token !== self.modelToken) return;
      self._installModel(gltf, avatar, outfit);
    }).catch(function (e) { if (token === self.modelToken) { self.modelLoading = false; self._err(e); self._modelRetryAt = self.now() + 2.5; } });
  };
  CylinderEngine.prototype._installModel = function (gltf, avatar, outfit) {
    var T3 = root.THREE, self = this;
    var prevAvatar = this.loadedAvatar;
    if (this.root) { this._disposeRoot(this.root); this.root = null; }
    this.bones = {}; this.rest = {}; this.restPos = {}; this.bodyMesh = null;
    this.root = gltf.scene || gltf.scenes[0];
    this.root.scale.setScalar(this.calibration.avatar_scale);
    this.root.position.set(0, 0, 0);
    this.root.traverse(function (o) {
      if (o.isMesh) {
        o.frustumCulled = false;
        var mats = Array.isArray(o.material) ? o.material : [o.material];
        mats.forEach(function (m) {
          if (!m) return;
          m.side = T3.FrontSide;
          if (m.map) {
            m.transparent = false; m.alphaTest = 0.4; m.depthWrite = true;
            try {
              var maxAniso = (self.renderer && self.renderer.capabilities && self.renderer.capabilities.getMaxAnisotropy) ? self.renderer.capabilities.getMaxAnisotropy() : 1;
              m.map.anisotropy = Math.min(4, Math.max(1, Number(maxAniso) || 1));
              if (T3.LinearMipmapLinearFilter !== undefined) m.map.minFilter = T3.LinearMipmapLinearFilter;
              if (T3.LinearFilter !== undefined) m.map.magFilter = T3.LinearFilter;
              m.map.generateMipmaps = true; m.map.needsUpdate = true;
            } catch (e) {}
          }
          if (m.roughnessMap) m.roughnessMap = null;
          if (m.metalnessMap) m.metalnessMap = null;
          if (m.aoMap && !m.map) m.aoMap = null;
          if (m.roughness !== undefined) m.roughness = 0.8;
          if (m.metalness !== undefined) m.metalness = 0;
          if (m.envMapIntensity !== undefined) m.envMapIntensity = 0.3;
          if (m.specularIntensity !== undefined) m.specularIntensity = 0.3;
          m.needsUpdate = true;
        });
      }
      if (o.isBone || (o.name && o.name.indexOf('b__') === 0)) {
        self.bones[o.name] = o;
        self.rest[o.name] = o.quaternion.clone();
        self.restPos[o.name] = o.position.clone();
      }
    });
    this._restWorld = {};
    var restWorld = function (name) {
      if (self._restWorld[name]) return self._restWorld[name];
      var q = self.rest[name]; if (!q) return null;
      var out = q.clone(); var bone = self.bones[name];
      var pname = bone && bone.parent ? bone.parent.name : '';
      if (pname && self.rest[pname]) { var pq = restWorld(pname); if (pq) out.premultiply(pq); }
      self._restWorld[name] = out; return out;
    };
    Object.keys(this.rest).forEach(restWorld);
    this.scene.add(this.root);
    this.root.updateMatrixWorld(true);
    this._captureRootFrames();
    // Body mesh: highest-vertex skinned mesh with texture.
    var mesh = null, best = -1;
    this.root.traverse(function (o) {
      if (!o.isSkinnedMesh || !o.geometry || !o.geometry.attributes || !o.geometry.attributes.skinIndex) return;
      var mat = Array.isArray(o.material) ? o.material[0] : o.material;
      var count = o.geometry.attributes.position ? o.geometry.attributes.position.count : 0;
      var score = (mat && mat.map ? 1e7 : 0) + count;
      if (score > best) { best = score; mesh = o; }
    });
    this.bodyMesh = mesh;
    this._prepareGround(mesh);
    this.loadedAvatar = avatar; this.loadedOutfit = outfit;
    this.avatar = avatar; this.outfit = outfit;
    if (prevAvatar && prevAvatar !== avatar) { this.stage = { x: 0, z: 0, yaw: 0 }; this.posture = 'standing'; }
    this.stageMove = null;
    this._endContact();
    this.activity.active = false; this.activity.seq = []; this.activity.phase = 0;
    this.activity.nextAt = this.now() + 1.6;
    this._validatePrivateAccess();
    this.modelReady = true; this.modelLoading = false;
    this.loadedAt = this.now();
    // Reset animation state; procedural base starts immediately in the next frame even
    // before the clip map (retargeting) is ready.
    this.mixer = null; this.baseAction = null; this.baseClip = ''; this.override = null;
    this.clipMap = {}; this.clipMapReady = false; this._pendingBase = ''; this._retarget = null;
    this._wasReadyAt = this.now();
    if (this.options.onLoaded) { try { this.options.onLoaded(avatar, outfit); } catch (e) {} }
    var tokenAvatar = avatar;
    // Build clips shortly after first live frames so the avatar is immediately animated.
    setTimeout(function () {
      if (self.loadedAvatar === tokenAvatar && self.animationsReady && self.rig) {
        try { self._buildClipMapFor(tokenAvatar); } catch (e) { self._err(e); }
      }
    }, 0);
  };
  CylinderEngine.prototype._prepareGround = function (mesh) {
    if (!mesh) { this._groundIndices = []; return; }
    var pos = mesh.geometry.attributes.position, n = pos.count;
    var idx = [], stride = Math.max(1, Math.floor(n / 420));
    var used = new Uint8Array(n);
    for (var i = 0; i < n; i += stride) { used[i] = 1; idx.push(i); }
    for (var j = 0; j < n; j++) {
      if (pos.getY(j) < 0.24 && !used[j]) { used[j] = 1; idx.push(j); }
    }
    this._groundIndices = idx;
    // Foot contact sets (rest pose): every foot vertex below the ankle, split left/right.
    var left = [], right = [];
    for (var k = 0; k < n; k++) {
      var y = pos.getY(k);
      if (y < 0.13) {
        if (pos.getX(k) >= 0) left.push(k); else right.push(k);
      }
    }
    this._footLeft = left;
    this._footRight = right;
    this._groundVec = new root.THREE.Vector3();
  };
  CylinderEngine.prototype._disposeRoot = function (rootObj) {
    if (!rootObj) return;
    var selfDispose = this;
    try { this.scene.remove(rootObj); } catch (e) {}
    try { if (rootObj.parent) rootObj.parent.remove(rootObj); } catch (e) {}
    try {
      var seenSkeletons = [];
      rootObj.traverse(function (o) {
        if (o.skeleton && seenSkeletons.indexOf(o.skeleton) < 0) {
          seenSkeletons.push(o.skeleton);
          try { if (o.skeleton.boneTexture) o.skeleton.boneTexture.dispose(); } catch (e) {}
          try { if (o.skeleton.dispose) o.skeleton.dispose(); } catch (e) {}
        }
        if (o.isMesh || o.isSkinnedMesh) {
          if (o.geometry) o.geometry.dispose();
          var mats = Array.isArray(o.material) ? o.material : [o.material];
          mats.forEach(function (m) {
            if (!m) return;
            for (var k in m) {
              var v = m[k];
              if (v && v.isTexture) {
                try { if (v.image && typeof v.image.close === 'function') { v.image.close(); selfDispose._disposedBitmaps = (selfDispose._disposedBitmaps || 0) + 1; } } catch (e) {}
                try { if (v.dispose) v.dispose(); } catch (e) {}
              }
            }
            if (m.dispose) { try { m.dispose(); } catch (e) {} }
          });
        }
      });
    } catch (e) {}
    try { if (rootObj.children) rootObj.children.length = 0; } catch (e) {}
  };
  CylinderEngine.prototype._restAxisInParent = function (name, axis) {
    var T3 = root.THREE, b = this.bones && this.bones[name];
    var parentName = b && b.parent ? b.parent.name : '';
    var pq = parentName && this._restWorld ? this._restWorld[parentName] : null;
    var out = axis.clone();
    if (pq) out.applyQuaternion(pq.clone().conjugate());
    return out;
  };
  CylinderEngine.prototype._restGlobalDeltaInParent = function (name, globalQ) {
    var T3 = root.THREE, b = this.bones && this.bones[name];
    var parentName = b && b.parent ? b.parent.name : '';
    var pq = parentName && this._restWorld ? this._restWorld[parentName] : null;
    if (!pq) return globalQ.clone();
    return pq.clone().conjugate().multiply(globalQ).multiply(pq);
  };
  CylinderEngine.prototype._applyCamera = function () {
    if (!this.camera) return;
    var c = this.calibration;
    var aspect = this.camera.aspect || 0.625;
    var fov = clamp(Number(c.camera_fov) || 30, 12, 60);
    this.camera.fov = fov;
    var vFov = fov * Math.PI / 180;
    var hFov = 2 * Math.atan(Math.tan(vFov / 2) * aspect);
    var scale = Number(c.avatar_scale) || 1;
    // Generous, fixed full-body framing: standing height incl. raised arms and feet,
    // plus lateral room for waving/stretching gestures inside the cylinder safe area.
    var bodyHeight = 2.10 * scale;
    var bodyWidth = 1.72 * scale;
    var flat = c.projection === 'flat';
    var safeV = Math.max(0.5, 1 - c.safe_top - c.safe_bottom);
    // Cylinder projection keeps a tighter horizontal wrap zone for the physical
    // cylindrical display; flat uses a neutral wider side margin and no wrap zoom.
    var safeH = Math.max(0.6, 1 - (flat ? 0.16 : 0.06));
    var distV = (bodyHeight / 2) / Math.tan(vFov / 2) / safeV;
    var distH = (bodyWidth / 2) / Math.tan(hFov / 2) / safeH;
    var zoom = flat ? 1.0 : clamp(Number(c.wrap_zoom) || 1, 0.75, 1.35);
    var dist = Math.max(distV, distH) * clamp(Number(c.camera_distance) || 1, 0.6, 2.0) / zoom;
    dist = Math.max(1.2, Math.min(12, dist));
    var centerY = 0.98 * scale * clamp(Number(c.camera_height) || 1, 0.4, 1.6);
    var visibleH = 2 * Math.tan(vFov / 2) * dist;
    var visibleW = 2 * Math.tan(hFov / 2) * dist;
    // Positive offset_x shifts the avatar to the right, positive offset_y upwards.
    var panX = -(Number(c.offset_x) || 0) * visibleW * 0.5;
    var panY = (Number(c.offset_y) || 0) * visibleH * 0.5;
    this.camera.position.set(panX, centerY + panY, dist);
    this.camera.lookAt(panX, centerY + panY, 0);
    this.camera.updateProjectionMatrix();
    if (this.avatarFill) this.avatarFill.position.copy(this.camera.position);
    this._cameraFixed = true;
  };
  CylinderEngine.prototype.start = function () {
    if (this.running || this.broken) return;
    this.running = true;
    if (!this.raf) this._loop();
    if (this.options.autoLoad !== false && this.requestedAvatar) this._requestModel(this.requestedAvatar, this.requestedOutfit);
  };
  CylinderEngine.prototype.stop = function () {
    this.running = false;
    if (this.raf && typeof cancelAnimationFrame === 'function') cancelAnimationFrame(this.raf);
    this.raf = 0;
  };
  CylinderEngine.prototype._loop = function () {
    var self = this;
    function tick() {
      if (!self.running) { self.raf = 0; return; }
      self.raf = requestAnimationFrame(tick);
      var t0 = self.perfNow();
      try { self._step(); } catch (e) { self._err(e); }
      var dtMs = self.perfNow() - t0;
      self._lastTickMs = dtMs;
      var m = self.metrics;
      m.frames++;
      m.frameTimes.push(dtMs);
      if (m.frameTimes.length > 180) m.frameTimes.shift();
      if (!self._frameSince) self._frameSince = self.perfNow();
      if (self.perfNow() - self._frameSince >= 1000) {
        self._frameSince = self.perfNow();
        var arr = m.frameTimes.slice().sort(function (a, b) { return a - b; });
        if (arr.length) {
          m.frameMsAvg = Math.round(arr.reduce(function (a, b) { return a + b; }, 0) / arr.length * 100) / 100;
          m.frameMsP95 = Math.round(arr[Math.min(arr.length - 1, Math.floor(arr.length * 0.95))] * 100) / 100;
        }
      }
    }
    this.raf = requestAnimationFrame(tick);
    var countFrame = function () { self.metrics.rendered = (self.metrics.rendered || 0) + 1; };
    this._countFrame = countFrame;
    var fpsTimer = setInterval(function () {
      if (!self.running) return;
      var now = self.perfNow();
      if (!self._fpsLast) { self._fpsLast = now; self._fpsLastFrames = self.metrics.rendered || 0; return; }
      var dt = (now - self._fpsLast) / 1000;
      var frames = (self.metrics.rendered || 0) - (self._fpsLastFrames || 0);
      if (dt > 0.25) {
        self.metrics.fps = Math.round(frames / dt) || 0;
        self._fpsLast = now; self._fpsLastFrames = self.metrics.rendered || 0;
      }
    }, 500);
    this._fpsTimer = fpsTimer;
  };
  CylinderEngine.prototype._step = function () {
    if (this.broken || this._glLost) return;
    var now = this.now();
    if (!this.lastT) this.lastT = now;
    var dt = Math.min(0.1, Math.max(0.001, now - this.lastT));
    this.lastT = now;
    this._resize(false);
    // Late retries (animations/model) without interrupting any running animation.
    if (!this.animationsReady && !this.animationsLoading && this._animRetryAt && now >= this._animRetryAt) {
      this._animRetryAt = 0; this._loadAssets();
    }
    if (this.modelReady && !this.clipMapReady && this.animationsReady && this.rig && this.loadedAvatar && !this._clipBuildScheduled && now - (this._wasReadyAt || 0) > 0.03) {
      this._clipBuildScheduled = true;
      var self = this;
      setTimeout(function () { self._clipBuildScheduled = false; if (self.loadedAvatar && self.animationsReady && !Object.keys(self.clipMap || {}).length) { try { self._buildClipMapFor(self.loadedAvatar); } catch (e) { self._err(e); } } }, 0);
    }
    if (now >= (this._modelRetryAt || 0) && !this.modelLoading && (!this.modelReady || (this.requestedAvatar && (this.requestedAvatar !== this.loadedAvatar || this.requestedOutfit !== this.loadedOutfit)))) {
      var outfitOnly = (this.loadedAvatar === this.requestedAvatar && this.loadedOutfit !== this.requestedOutfit);
      if (!this.modelReady || outfitOnly || this._canSwitchAvatarNow()) this._requestModel(this.requestedAvatar, this.requestedOutfit);
    }
    this._updateController(now, dt);
    this._updateStage(now, dt);
    this._updateManual(now, dt);
    if (this.modelReady && this.override && this.override.layer !== 'manual' && this.override.layer !== 'manual_transition' && now >= this.override.until && now >= this.override.grace - 0.2) {
      // one-shot finished or max duration reached
      this._endOverride(this.override.layer === 'state' ? 0.5 : 0.55);
    }
    if (this.override && this.override.layer !== 'manual' && this.override.layer !== 'manual_transition' && !this.override.loop && this.override.action && !this.override.action.isRunning() && now > this.override.start + 0.5) {
      this._endOverride(0.55);
    }
    if (this._stoppingOverride && now >= (this._overrideStopAt || 0)) {
      try { this._stoppingOverride.action.stop(); } catch (e) {}
      this._stoppingOverride = null;
    }
    if (this._retiringActions && this._retiringActions.length) {
      for (var rq = this._retiringActions.length - 1; rq >= 0; rq--) {
        var ret = this._retiringActions[rq];
        if (now >= ret.at) {
          try { if (ret.action !== (this.override && this.override.action) && ret.action !== this.baseAction) ret.action.stop(); } catch (e) {}
          this._retiringActions.splice(rq, 1);
        }
      }
    }
    if (this._pendingBase && !this.override) {
      var pb = this._pendingBase; this._pendingBase = '';
      this._playBase(pb, 1.2);
    }
    // v87: clean rest pose for ALL bones/positions before the mixer; the patched
    // always-write mixer then applies every tracked channel (constant + varying),
    // partial clips fall back cleanly to rest and crossfades never leave NaN/stale
    // transforms.  Sanitize guards ensure invalid values can never blank the render.
    this._resetProceduralBones();
    if (this.mixer) {
      try { this._forceMixerWrite(); this.mixer.update(dt); } catch (e) { this._err(e); }
    }
    this._applyProcedural(now, dt);
    this._applyAnatomy(now, dt);
    this._sanitizePose();
    this._groundPose();
    if (this.root) this.root.updateMatrixWorld(true);
    this._applyContactIK(now, dt);
    this._sanitizePose();
    if (this.root) this.root.updateMatrixWorld(true);
    this._trackMotion(now, dt);
    try {
      this.renderer.render(this.scene, this.camera);
      if (this._countFrame) this._countFrame();
    } catch (e) { this._err(e); }
    // speech may finish naturally on timeline end when page does not send idle
    if (this.state === 'SPEAKING' && this.speechUntil && now > this.speechUntil + 0.15 && !this.segments.some(function (s) { return now < s.start + s.duration + 0.2; })) {
      if (this.options.onSpeechEnded) { try { this.options.onSpeechEnded(); } catch (e) {} }
      // Do not force IDLE here if the server still streams chunks; page controls state.
      if (!this.segments.length) { this.speaking = false; this.speechUntil = 0; }
    }
  };
  // ====================================================================== v84
  // Controlled stage movement, postures, cylinder contact IK, activity controller
  // ======================================================================
  CylinderEngine.prototype._normYaw = function (a) {
    a = Number(a) || 0;
    while (a > Math.PI) a -= Math.PI * 2;
    while (a < -Math.PI) a += Math.PI * 2;
    return a;
  };
  CylinderEngine.prototype._clampStage = function () {
    var b = this.stageBounds, x = this.stage.x, z = this.stage.z;
    var r = Math.sqrt(x * x + z * z);
    if (r > b.radius && r > 1e-6) { x *= b.radius / r; z *= b.radius / r; }
    if (z < b.zMin) z = b.zMin;
    if (z > b.zMax) z = b.zMax;
    this.stage.x = x; this.stage.z = z;
  };
  CylinderEngine.prototype._moveStage = function (opts) {
    var now = this.now();
    opts = opts || {};
    var fromX = this.stage.x, fromZ = this.stage.z, fromYaw = this.stage.yaw;
    var toX = opts.absolute ? (opts.x === undefined ? fromX : Number(opts.x)) : fromX + (Number(opts.dx) || 0);
    var toZ = opts.absolute ? (opts.z === undefined ? fromZ : Number(opts.z)) : fromZ + (Number(opts.dz) || 0);
    var dyaw = opts.absolute ? (opts.yaw === undefined ? fromYaw : Number(opts.yaw) - fromYaw) : (Number(opts.dyaw) || 0);
    if (opts.front) { toX = 0; toZ = 0; dyaw = this._normYaw(0 - fromYaw); }
    // clamp target inside the movement area
    var b = this.stageBounds, r = Math.sqrt(toX * toX + toZ * toZ);
    if (r > b.radius && r > 1e-6) { toX *= b.radius / r; toZ *= b.radius / r; }
    toZ = Math.max(b.zMin, Math.min(b.zMax, toZ));
    this.stageMove = { fromX: fromX, fromZ: fromZ, fromYaw: fromYaw, toX: toX, toZ: toZ, toYaw: fromYaw + dyaw, start: now, dur: Math.max(0.2, Number(opts.dur) || 1.5) };
    this.activity.lastMoveAt = now;
  };
  CylinderEngine.prototype._updateStage = function (now, dt) {
    if (this.stageMove) {
      var m = this.stageMove, t = clamp((now - m.start) / m.dur, 0, 1), e = ease(t);
      this.stage.x = m.fromX + (m.toX - m.fromX) * e;
      this.stage.z = m.fromZ + (m.toZ - m.fromZ) * e;
      this.stage.yaw = m.fromYaw + (m.toYaw - m.fromYaw) * e;
      if (t >= 1) {
        this.stage.x = m.toX; this.stage.z = m.toZ; this.stage.yaw = this._normYaw(m.toYaw);
        this.stageMove = null;
      }
      this._clampStage();
    }
    var ov = this.override;
    if (ov && ov.rootMotion) {
      var rm = ov.rootMotion, tt = clamp((now - rm.start) / rm.dur, 0, 1);
      var n = rm.curve.dx.length, fi = tt * (n - 1), i0 = Math.floor(fi), i1 = Math.min(n - 1, i0 + 1), f = fi - i0;
      var dx = rm.curve.dx[i0] + (rm.curve.dx[i1] - rm.curve.dx[i0]) * f;
      var dz = rm.curve.dz[i0] + (rm.curve.dz[i1] - rm.curve.dz[i0]) * f;
      var yw = rm.curve.yaw[i0] + (rm.curve.yaw[i1] - rm.curve.yaw[i0]) * f;
      this.stage.x = rm.baseX + dx * rm.scale;
      this.stage.z = rm.baseZ + dz * rm.scale;
      this.stage.yaw = rm.baseYaw + yw * Math.PI / 180;
      this._clampStage();
    }
  };
  CylinderEngine.prototype._setPosture = function (posture) {
    var p = String(posture || 'standing');
    if (p === 'sitzend') p = 'sitting';
    if (p === 'liegend') p = 'lying';
    if (p === 'stehend') p = 'standing';
    if (p === 'kniend') p = 'kneeling';
    if (p === 'hockend') p = 'kneeling';
    if (p === 'standing' || p === 'sitting' || p === 'lying' || p === 'kneeling') this.posture = p;
    return this.posture;
  };
  CylinderEngine.prototype._postureGroup = function (posture) {
    if (posture === 'sitting') return 'base_sit';
    if (posture === 'lying') return 'base_lie';
    if (posture === 'kneeling') return 'base_kneel';
    return 'base_stand';
  };
  CylinderEngine.prototype._validatePrivateAccess = function () {
    var allowed = !!(this.privateMode && this.loadedOutfit === 'nude');
    if (allowed) return;
    var info = this.clipInfo && this.clipInfo[this.baseClip];
    if ((this.activity && this.activity.privateActive) || (info && info.private) || (this.contact && this.contact.kind && this.activity && this.activity.privateActive)) {
      if (this.activity && this.activity.active) {
        this.activity.active = false; this.activity.seq = []; this.activity.phase = 0; this.activity.privateActive = false;
        this._endOverride(0.5);
      }
      if (info && info.private) {
        this._endOverride(0.45);
        this.posture = 'standing';
        this._playBase(this.clipMap && this.clipMap.relaxed ? 'relaxed' : 'stand', 0.8);
      }
      this._endContact();
      this.activity.privateActive = false;
      this.activity.nextAt = this.now() + 2.0;
      this.metrics.activityId = ''; this.metrics.activityGroup = ''; this.metrics.activityPhase = 0;
      this.metrics.privateBlocked = (this.metrics.privateBlocked || 0) + 1;
    }
    if (this.manual) {
      var mNow = this.now();
      var curEntry = this.manual.currentEntry, curPriv = this._manualEntryIsPrivate(curEntry);
      var wasActive = !!(this.manual.active || this.manual.pending);
      var filtered = this._filterManualQueue();
      if (this.manual.pending && this.manual.pendingPayload) {
        this.manual.pendingPayload.entries = this.manual.entries.slice();
        this.manual.pendingPayload.index = Math.max(0, Math.min(Math.max(0, this.manual.entries.length - 1), this.manual.index));
      }
      if (filtered && wasActive && (curPriv || !curEntry || !this.manual.entries.length)) {
        if (this.manual.entries.length) this._manualStartIndex(Math.max(0, Math.min(this.manual.entries.length - 1, this.manual.index)), mNow);
        else this._manualStop(mNow, { private: true });
      }
    }
  };
  CylinderEngine.prototype._activityMinutes = function () {
    if (this._debugActivityMinutes !== null && this._debugActivityMinutes !== undefined) return Number(this._debugActivityMinutes);
    var d = new Date();
    return d.getHours() * 60 + d.getMinutes();
  };
  CylinderEngine.prototype._parseHHMM = function (s, def) {
    var m = /^(\d{1,2}):(\d{2})$/.exec(String(s || '').trim());
    if (!m) return def;
    var h = Math.max(0, Math.min(23, parseInt(m[1], 10))), mi = Math.max(0, Math.min(59, parseInt(m[2], 10)));
    return h * 60 + mi;
  };
  CylinderEngine.prototype._scheduleSlot = function (minutes) {
    var sch = (this.activityConfig && this.activityConfig.schedule) || [];
    for (var i = 0; i < sch.length; i++) {
      var s = sch[i], a = this._parseHHMM(s.start, 0), b = this._parseHHMM(s.end, 0);
      var inside = a <= b ? (minutes >= a && minutes < b) : (minutes >= a || minutes < b);
      if (inside) return { start: s.start, end: s.end, level: s.level, key: s.start + '-' + s.end + '-' + s.level };
    }
    return null;
  };
  CylinderEngine.prototype._recomputeActivityLevel = function (now) {
    var a = this.activityConfig || {}, minutes = this._activityMinutes();
    var slot = this._scheduleSlot(minutes);
    var eff = a.level || 'normal';
    if (a.schedule_enabled && slot) {
      if (this.activity.manualLevel && this.activity.manualSlot && this.activity.manualSlot === slot.key) eff = this.activity.manualLevel;
      else { eff = slot.level; this.activity.manualLevel = ''; this.activity.manualSlot = ''; }
    } else {
      this.activity.manualLevel = ''; this.activity.manualSlot = '';
    }
    if (['nacht', 'ruhig', 'normal', 'lebhaft'].indexOf(eff) < 0) eff = 'normal';
    if (eff !== this.activity.effectiveLevel) {
      this.activity.effectiveLevel = eff;
      // v88: schedule/level changes must never reset or cancel manual playback/rest.
      if (this.activity.active && this.operatingMode !== 'manual') this._cancelActivity(now, { reason: 'level' });
    }
    this.metrics.activityLevel = eff;
    this.metrics.activityScheduled = !!(a.schedule_enabled && slot);
    this.metrics.activitySlot = slot ? slot.key : '';
    return eff;
  };
  CylinderEngine.prototype.setActivityConfig = function (activity) {
    var now = this.now();
    if (!activity || typeof activity !== 'object') return;
    var prev = this.activityConfig || {};
    var lvl = String(activity.level || prev.level || 'normal').toLowerCase();
    if (['nacht', 'ruhig', 'normal', 'lebhaft'].indexOf(lvl) < 0) lvl = 'normal';
    var sch = [];
    if (Array.isArray(activity.schedule)) {
      activity.schedule.slice(0, 8).forEach(function (s) {
        if (!s || typeof s !== 'object') return;
        var sl = String(s.level || 'normal').toLowerCase();
        if (['nacht', 'ruhig', 'normal', 'lebhaft'].indexOf(sl) < 0) sl = 'normal';
        var st = /^\d{1,2}:\d{2}$/.test(String(s.start || '')) ? String(s.start) : '00:00';
        var en = /^\d{1,2}:\d{2}$/.test(String(s.end || '')) ? String(s.end) : '23:59';
        sch.push({ start: st, end: en, level: sl });
      });
    }
    var schedOn = !!activity.schedule_enabled;
    var sig = JSON.stringify(sch);
    var prevSig = JSON.stringify((prev && prev.schedule) || []);
    var changedLevel = !!(this._activityConfigInit && lvl !== prev.level);
    var changedSchedule = !!(this._activityConfigInit && (schedOn !== !!prev.schedule_enabled || sig !== prevSig));
    this.activityConfig = { level: lvl, schedule_enabled: schedOn, schedule: sch.length ? sch : (prev.schedule || []) };
    if (changedLevel && schedOn) {
      var slot = this._scheduleSlot(this._activityMinutes());
      this.activity.manualLevel = lvl; this.activity.manualSlot = slot ? slot.key : '';
    } else if (changedSchedule || !schedOn) {
      this.activity.manualLevel = ''; this.activity.manualSlot = '';
    }
    this._activityConfigInit = true;
    this._recomputeActivityLevel(now);
  };
  CylinderEngine.prototype._pickFromClipList = function (clips) {
    var self = this, allowed = this.privateMode && this.loadedOutfit === 'nude';
    var recent = (this.activity.recentClips || []).slice(-7);
    var pool = (clips || []).filter(function (name) {
      var info = self.clipInfo && self.clipInfo[name];
      return !!(info && self.clipMap && self.clipMap[name] && info.auto_allowed !== false && (!info.private || allowed));
    });
    if (!pool.length) return '';
    var fresh = pool.filter(function (n) { return recent.indexOf(n) < 0 && n !== self.activity.lastClip; });
    if (fresh.length) pool = fresh;
    return pool[Math.floor(Math.random() * pool.length)];
  };
  CylinderEngine.prototype._pickActivityClip = function (group, opts) {
    opts = opts || {};
    var self = this, cat = this.catalog || [], allowed = this.privateMode && this.loadedOutfit === 'nude';
    var recent = (this.activity.recentClips || []).slice(-7);
    var pool = cat.filter(function (c) {
      if (c.group !== group || !self.clipMap || !self.clipMap[c.clip]) return false;
      if (c.auto_allowed === false) return false;
      if (c.private && !allowed) return false;
      if (opts.tags && opts.tags.length) { var ok = false; for (var i = 0; i < opts.tags.length; i++) if ((c.tags || []).indexOf(opts.tags[i]) >= 0) ok = true; if (!ok) return false; }
      if (opts.posture && !/^base_/.test(group)) {
        var wantP = opts.posture === 'sitting' ? 'sitzend' : opts.posture === 'lying' ? 'liegend' : opts.posture === 'standing' ? 'stehend' : opts.posture === 'kneeling' ? 'sitzend' : opts.posture;
        if (c.posture !== wantP) return false;
      }
      if (opts.maxDur && (c.duration || 99) > opts.maxDur) return false;
      return true;
    });
    if (!pool.length && opts.tags && opts.tags.length) {
      pool = cat.filter(function (c) {
        if (c.group !== group || !self.clipMap || !self.clipMap[c.clip]) return false;
        if (c.private && !allowed) return false;
        if (opts.maxDur && (c.duration || 99) > opts.maxDur) return false;
        return true;
      });
    }
    if (!pool.length) return '';
    var fresh = pool.filter(function (c) { return recent.indexOf(c.clip) < 0 && c.clip !== self.activity.lastClip; });
    if (fresh.length) pool = fresh;
    if (opts.prefer) {
      var prefHits = [];
      for (var pi = 0; pi < opts.prefer.length; pi++) {
        var hit = pool.filter(function (c) { return c.clip === opts.prefer[pi]; });
        if (hit.length) prefHits.push(hit[0].clip);
      }
      if (prefHits.length) return prefHits[Math.floor(Math.random() * prefHits.length)];
    }
    return pool[Math.floor(Math.random() * pool.length)].clip;
  };
  CylinderEngine.prototype._makeActivityDefs = function () {
    var self = this;
    function ph(p) { return p; }
    function movePhase(dx, dz, dyaw, dur, clipGroup, clipPrefer, opts) {
      opts = opts || {};
      return { move: { dx: dx, dz: dz, dyaw: dyaw, dur: dur, absolute: !!opts.absolute, x: opts.x, z: opts.z, yaw: opts.yaw, front: !!opts.front },
        pickGroup: clipGroup, prefer: clipPrefer, dur: dur, loop: true, fade: opts.fade || 0.6, rootMotion: false };
    }
    function frontMove(dur, back) {
      return back ? movePhase(0, 0, 0, dur, 'step', ['a2_gehstil_02', 'a2_gehstil_01'], { absolute: true, x: 0, z: 0, yaw: 0, fade: 0.5 })
                  : movePhase(0, 0, 0, dur, 'step', ['a2_gehstil_01', 'a2_gehstil_02'], { absolute: true, x: 0, z: 0.26, yaw: 0, fade: 0.5 });
    }
    var defs = [
      { id: 'relax_breathe', group: 'relax', levels: ['nacht', 'ruhig', 'normal', 'lebhaft'], weights: { nacht: 5.0, ruhig: 2.0, normal: 0.8, lebhaft: 0.35 },
        build: function () { return [ph({ pickGroup: 'base_stand', prefer: ['breath', 'relaxed', 'stand'], base: true, posture: 'standing', dur: 16 + Math.random() * 8, fade: 1.0 })]; } },
      { id: 'look_around', group: 'look', levels: ['ruhig', 'normal', 'lebhaft'], weights: { ruhig: 1.6, normal: 1.6, lebhaft: 1.2 },
        build: function () { return [ph({ pickGroup: 'look', dur: 4.0 + Math.random() * 1.8, loop: true, fade: 0.6 }), ph({ proc: 'nod', dur: 0.9, amp: 0.12 })]; } },
      { id: 'turn_45_wave_back', group: 'turn', levels: ['ruhig', 'normal', 'lebhaft'], weights: { ruhig: 0.7, normal: 1.1, lebhaft: 1.2 },
        build: function () {
          var dir = Math.random() < 0.5 ? 1 : -1, a = Math.PI / 4;
          return [ph({ pickGroup: 'look', dur: 2.2, loop: true, fade: 0.5 }),
            movePhase(0, 0, dir * a, 2.2, 'step', ['a2_gehstil_01', 'a2_gehstil_02'], { fade: 0.45 }),
            ph({ pickGroup: 'social', prefer: ['a2_begruessung_06', 'greet', 'ls_confessing_14'], dur: 3.2, loop: false, fade: 0.4 }),
            movePhase(0, 0, -dir * a, 2.0, 'step', ['a2_gehstil_02', 'a2_gehstil_01'], { fade: 0.45 })];
        } },
      { id: 'turn_90_look_back', group: 'turn', levels: ['ruhig', 'normal', 'lebhaft'], weights: { ruhig: 0.6, normal: 1.1, lebhaft: 1.2 },
        build: function () {
          var dir = Math.random() < 0.5 ? 1 : -1, a = Math.PI / 2;
          return [ph({ pickGroup: 'look', dur: 1.8, loop: true, fade: 0.5 }),
            movePhase(0, 0, dir * a, 2.8, 'step', ['a2_gehstil_01', 'a2_gehstil_02'], { fade: 0.45 }),
            ph({ pickGroup: 'look', prefer: ['ls_looks_03', 'ls_looks_04', 'ls_looks_06'], dur: 2.8, loop: true, fade: 0.5 }),
            movePhase(0, 0, -dir * a, 2.5, 'step', ['a2_gehstil_02', 'a2_gehstil_01'], { fade: 0.45 })];
        } },
      { id: 'turn_180_look', group: 'turn', levels: ['normal', 'lebhaft'], weights: { normal: 0.75, lebhaft: 0.9 },
        build: function () {
          return [movePhase(0, 0, Math.PI, 4.0, 'step', ['a2_gehstil_01', 'a2_gehstil_02'], { fade: 0.45 }),
            ph({ pickGroup: 'look', prefer: ['ls_looks_03', 'ls_looks_04', 'ls_looks_06'], dur: 2.6, loop: true, fade: 0.5 }),
            movePhase(0, 0, -Math.PI, 3.8, 'step', ['a2_gehstil_02', 'a2_gehstil_01'], { fade: 0.45 })];
        } },
      { id: 'turn_360_spin', group: 'turn', levels: ['normal', 'lebhaft'], weights: { normal: 0.45, lebhaft: 0.75 },
        build: function () {
          return [movePhase(0, 0, Math.PI * 2, 8.5, 'step', ['a2_gehstil_01', 'a2_gehstil_02'], { fade: 0.55 }),
            ph({ pickGroup: 'social', prefer: ['hands_hips', 'a2_ausdrucksgeste_03'], dur: 2.2, loop: false, fade: 0.4 })];
        } },
      { id: 'step_explore', group: 'step', levels: ['normal', 'lebhaft'], weights: { normal: 0.8, lebhaft: 1.1 },
        build: function () {
          var dx = (Math.random() < 0.5 ? -1 : 1) * (0.12 + Math.random() * 0.07);
          var dz = Math.random() < 0.5 ? -0.08 : 0.10;
          return [movePhase(dx, dz, 0, 1.9, 'step', ['a2_gehstil_01', 'a2_gehstil_02', 'dance_step_touch'], { fade: 0.45 }),
            ph({ pickGroup: 'look', dur: 2.8, loop: true, fade: 0.5 }),
            movePhase(-dx, -dz, 0, 1.8, 'step', ['a2_gehstil_02', 'a2_gehstil_01'], { fade: 0.45 })];
        } },
      { id: 'disc_knock', group: 'disc', levels: ['ruhig', 'normal', 'lebhaft'], weights: { ruhig: 0.35, normal: 1.0, lebhaft: 1.2 },
        build: function () {
          return [ph({ pickGroup: 'look', prefer: ['ls_looks_03', 'ls_looks_04', 'ls_looks_06'], dur: 1.2, loop: true, fade: 0.5 }),
            frontMove(1.25, false), ph({ contact: 'knock', side: 'R', dur: 7.2, pickGroup: 'base_stand', prefer: ['breath', 'relaxed', 'stand'], base: true, posture: 'standing', fade: 0.35 }),
            ph({ emotion: 'freundlich', dur: 0.5 }), frontMove(1.15, true)];
        } },
      { id: 'disc_wipe_full', group: 'disc', levels: ['normal', 'lebhaft'], weights: { normal: 0.85, lebhaft: 1.0 },
        build: function () {
          return [ph({ pickGroup: 'look', prefer: ['ls_looks_03', 'ls_looks_04', 'ls_looks_06'], dur: 1.2, loop: true, fade: 0.5 }),
            frontMove(1.25, false), ph({ contact: 'wipe', side: 'R', dur: 8.2, pickGroup: 'base_stand', prefer: ['breath', 'relaxed', 'stand'], base: true, posture: 'standing', fade: 0.35 }),
            ph({ emotion: 'freundlich', dur: 0.7 }), frontMove(1.15, true)];
        } },
      { id: 'disc_wave_place', group: 'disc', levels: ['ruhig', 'normal', 'lebhaft'], weights: { ruhig: 0.4, normal: 0.9, lebhaft: 1.0 },
        build: function () {
          return [frontMove(1.25, false), ph({ contact: 'place', side: 'R', dur: 2.2, pickGroup: 'base_stand', prefer: ['breath', 'relaxed', 'stand'], base: true, posture: 'standing', fade: 0.35 }),
            ph({ pickGroup: 'social', prefer: ['a2_begruessung_06', 'greet', 'ls_confessing_14'], dur: 3.0, loop: false, fade: 0.45 }),
            ph({ emotion: 'freundlich', dur: 0.5 }), frontMove(1.15, true)];
        } },
      { id: 'disc_peek_smile', group: 'disc', levels: ['ruhig', 'normal', 'lebhaft'], weights: { ruhig: 0.5, normal: 0.8, lebhaft: 0.7 },
        build: function () {
          return [frontMove(1.25, false), ph({ contact: 'peek', side: 'R', dur: 5.4, pickGroup: 'base_stand', prefer: ['breath', 'relaxed', 'stand'], base: true, posture: 'standing', fade: 0.35 }), ph({ emotion: 'freundlich', dur: 0.8 }), frontMove(1.15, true)];
        } },
      { id: 'stretch_sit_rest_stand', group: 'sit', levels: ['ruhig', 'normal'], weights: { ruhig: 0.9, normal: 0.9 },
        build: function () {
          var seq = [ph({ pickGroup: 'stretch', dur: 4.6, loop: false, fade: 0.5 })];
          if (self.posture === 'standing') seq.push(ph({ clip: 'a2_knien_02', dur: 1.8, loop: false, fade: 0.65, posture: 'kneeling' }));
          seq.push(ph({ pickGroup: 'base_sit', base: true, posture: 'sitting', dur: 8.0 + Math.random() * 5.0, fade: 1.0 }));
          seq.push(ph({ clip: 'a2_knien_08', dur: 5.8, loop: false, fade: 0.7, posture: 'standing' }));
          seq.push(ph({ pickGroup: 'base_stand', prefer: ['breath', 'relaxed', 'stand'], base: true, posture: 'standing', dur: 2.5, fade: 1.0 }));
          return seq;
        } },
      { id: 'sit_relax', group: 'sit', levels: ['nacht', 'ruhig', 'normal', 'lebhaft'], weights: { nacht: 3.2, ruhig: 1.6, normal: 1.0, lebhaft: 0.7 },
        build: function () {
          var seq = [];
          if (self.posture === 'standing') seq.push(ph({ clip: 'a2_knien_02', dur: 1.8, loop: false, fade: 0.65, posture: 'kneeling' }));
          seq.push(ph({ pickGroup: 'base_sit', base: true, posture: 'sitting', dur: 14 + Math.random() * 10, fade: 1.1 }));
          seq.push(ph({ proc: 'nod', dur: 0.9, amp: 0.1 }));
          return seq;
        } },
      { id: 'sit_to_stand', group: 'sit', levels: ['nacht', 'ruhig', 'normal', 'lebhaft'], weights: { nacht: 1.6, ruhig: 1.2, normal: 1.0, lebhaft: 0.8 },
        build: function () {
          return [ph({ pickGroup: 'base_sit', base: true, posture: 'sitting', dur: 7 + Math.random() * 5, fade: 1.1 }),
            ph({ pickGroup: 'base_kneel', base: true, posture: 'kneeling', dur: 2.4, fade: 0.9 }),
            ph({ clip: 'a2_knien_08', dur: 5.8, loop: false, fade: 0.7, posture: 'standing' }),
            ph({ pickGroup: 'base_stand', prefer: ['breath', 'relaxed', 'stand'], base: true, posture: 'standing', dur: 2.2, fade: 1.0 })];
        } },
      { id: 'lie_rest', group: 'lie', levels: ['nacht', 'ruhig', 'normal'], weights: { nacht: 2.8, ruhig: 1.0, normal: 0.5 },
        build: function () {
          return [ph({ clip: 'a2_knien_02', dur: 1.8, loop: false, fade: 0.7, posture: 'kneeling' }),
            ph({ pickGroup: 'base_lie', posture: 'lying', dur: 18 + Math.random() * 12, loop: true, fade: 1.25 }),
            ph({ clip: 'a2_knien_02', dur: 1.8, loop: false, fade: 0.95, posture: 'kneeling' }),
            ph({ clip: 'a2_knien_08', dur: 5.8, loop: false, fade: 0.7, posture: 'standing' }),
            ph({ pickGroup: 'base_stand', prefer: ['breath', 'relaxed', 'stand'], base: true, posture: 'standing', dur: 2.2, fade: 1.0 })];
        } },
      { id: 'kneel_sequence', group: 'kneel', levels: ['ruhig', 'normal', 'lebhaft'], weights: { ruhig: 0.8, normal: 1.0, lebhaft: 1.0 },
        build: function () {
          return [ph({ pickGroup: 'base_kneel', base: true, posture: 'kneeling', dur: 5.0, fade: 0.9 }),
            ph({ pickGroup: 'base_kneel', prefer: ['a2_knien_02', 'a2_knien_05', 'a2_knien_06'], base: true, posture: 'kneeling', dur: 4.0, fade: 0.8 }),
            ph({ clip: 'a2_knien_08', dur: 5.8, loop: false, fade: 0.7, posture: 'standing' })];
        } },
      { id: 'crouch_squat', group: 'kneel', levels: ['ruhig', 'normal', 'lebhaft'], weights: { ruhig: 0.4, normal: 0.7, lebhaft: 0.8 },
        build: function () {
          return [ph({ clip: 'eliza_squats', dur: 4.8, loop: true, fade: 0.5, posture: 'kneeling' }), ph({ pickGroup: 'base_stand', prefer: ['breath', 'relaxed', 'stand'], base: true, posture: 'standing', dur: 1.8, fade: 0.9 })];
        } },
      { id: 'stretch_sequence', group: 'stretch', levels: ['ruhig', 'normal', 'lebhaft'], weights: { ruhig: 1.2, normal: 1.0, lebhaft: 1.0 },
        build: function () {
          return [ph({ pickGroup: 'stretch', prefer: ['stretch', 'stretch_flow', 'balance_flow'], dur: 5.0 + Math.random() * 2.5, loop: true, fade: 0.55 }),
            ph({ pickGroup: 'base_stand', prefer: ['breath', 'relaxed', 'stand'], base: true, posture: 'standing', dur: 2.0, fade: 1.0 })];
        } },
      { id: 'selfcare', group: 'selfcare', levels: ['ruhig', 'normal', 'lebhaft'], weights: { ruhig: 1.0, normal: 1.0, lebhaft: 0.8 },
        build: function () {
          return [ph({ pickGroup: 'selfcare', dur: 4.2 + Math.random() * 1.6, loop: true, fade: 0.5 }), ph({ pickGroup: 'base_stand', prefer: ['breath', 'relaxed', 'stand'], base: true, posture: 'standing', dur: 2.0, fade: 1.0 })];
        } },
      { id: 'dance_short', group: 'leisure', levels: ['normal', 'lebhaft'], weights: { normal: 0.35, lebhaft: 1.4 },
        build: function () {
          return [ph({ pickGroup: 'leisure', prefer: ['dance_groove', 'a2_tanzimprovisation_02'], dur: 5.5 + Math.random() * 2.5, loop: true, fade: 0.55 }),
            ph({ pickGroup: 'base_stand', prefer: ['breath', 'relaxed', 'stand'], base: true, posture: 'standing', dur: 2.0, fade: 1.1 })];
        } },
      { id: 'fitness_balance', group: 'leisure', levels: ['normal', 'lebhaft'], weights: { normal: 0.35, lebhaft: 0.9 },
        build: function () {
          return [ph({ pickGroup: 'leisure', prefer: ['eliza_deadlift', 'eliza_squats'], dur: 4.0, loop: true, fade: 0.5 }),
            ph({ pickGroup: 'stretch', prefer: ['balance_flow', 'calisthenics_flow', 'yoga_flow'], dur: 5.0, loop: true, fade: 0.5 }),
            ph({ pickGroup: 'base_stand', prefer: ['breath', 'relaxed', 'stand'], base: true, posture: 'standing', dur: 2.0, fade: 1.0 })];
        } },
      { id: 'social_sequence', group: 'social', levels: ['ruhig', 'normal', 'lebhaft'], weights: { ruhig: 0.9, normal: 1.1, lebhaft: 1.3 },
        build: function () {
          var seq = [ph({ pickGroup: 'social', dur: 3.0 + Math.random() * 1.5, loop: false, fade: 0.4 })];
          if (Math.random() < 0.45) seq.push(ph({ proc: ['nod', 'shake', 'shrug'][Math.floor(Math.random() * 3)], dur: 1.0, amp: 0.8 }));
          seq.push(ph({ pickGroup: 'base_stand', prefer: ['breath', 'relaxed', 'stand'], base: true, posture: 'standing', dur: 2.2, fade: 1.0 }));
          return seq;
        } },
      { id: 'yoga_sequence', group: 'yoga', levels: ['ruhig', 'normal', 'lebhaft'], weights: { ruhig: 1.1, normal: 1.0, lebhaft: 0.9 },
        build: function () {
          return [ph({ pickClips: ['yoga_flow', 'stretch_flow', 'balance_flow'], dur: 8.0 + Math.random() * 3.0, loop: true, fade: 0.6, posture: 'standing' }),
            ph({ pickGroup: 'base_stand', prefer: ['breath', 'relaxed', 'stand'], base: true, posture: 'standing', dur: 2.2, fade: 1.0 })];
        } },
      { id: 'yoga_meditation', group: 'yoga', levels: ['ruhig', 'normal'], weights: { ruhig: 1.0, normal: 0.6 },
        build: function () {
          return [ph({ pickGroup: 'base_sit', prefer: ['crossleg', 'ls_sit_floor_05', 'ls_sit_floor_06'], base: true, posture: 'sitting', dur: 12 + Math.random() * 8, fade: 1.1 }),
            ph({ proc: 'nod', dur: 1.0, amp: 0.08 })];
        } },
      { id: 'ballet_sequence', group: 'ballet', levels: ['ruhig', 'normal', 'lebhaft'], weights: { ruhig: 0.5, normal: 1.0, lebhaft: 1.2 },
        build: function () {
          var clip = self._pickActivityClip('ballet', { posture: 'standing' });
          if (!clip) clip = 'ballet_pose_04';
          return [ph({ clip: clip, dur: 5.5 + Math.random() * 2.5, loop: true, fade: 0.7, posture: 'standing' }),
            ph({ pickGroup: 'base_stand', prefer: ['breath', 'relaxed', 'stand'], base: true, posture: 'standing', dur: 2.2, fade: 1.0 })];
        } },
      { id: 'gymnastics_sequence', group: 'gymnastics', levels: ['ruhig', 'normal', 'lebhaft'], weights: { ruhig: 0.7, normal: 1.0, lebhaft: 1.1 },
        build: function () {
          return [ph({ pickClips: ['calisthenics_flow', 'stretch', 'eliza_deadlift', 'balance_flow'], dur: 5.0 + Math.random() * 2.5, loop: true, fade: 0.55, posture: 'standing' }),
            ph({ pickGroup: 'base_stand', prefer: ['breath', 'relaxed', 'stand'], base: true, posture: 'standing', dur: 2.2, fade: 1.0 })];
        } },
      { id: 'private_rest', group: 'private', private: true, levels: ['nacht', 'ruhig', 'normal', 'lebhaft'], weights: { nacht: 3.0, ruhig: 1.6, normal: 0.9, lebhaft: 0.45 },
        build: function () {
          var clip = self._pickActivityClip('private', {});
          var info = self.clipInfo && self.clipInfo[clip];
          var posture = info ? info.posture : 'standing';
          if (posture === 'sitzend') posture = 'sitting'; else if (posture === 'liegend') posture = 'lying'; else if (posture === 'stehend') posture = 'standing'; else posture = 'kneeling';
          var floor = (posture === 'lying' || posture === 'sitting' || posture === 'kneeling');
          var seq = [];
          if (floor) seq.push(ph({ clip: 'a2_knien_02', dur: 1.8, loop: false, fade: 0.7, posture: 'kneeling' }));
          seq.push(ph({ clip: clip, posture: posture, dur: 14 + Math.random() * 12, loop: true, fade: posture === 'lying' ? 1.25 : 0.95 }));
          if (posture === 'lying') seq.push(ph({ clip: 'a2_knien_02', dur: 1.8, loop: false, fade: 0.95, posture: 'kneeling' }));
          if (floor) seq.push(ph({ clip: 'a2_knien_08', dur: 5.8, loop: false, fade: 0.7, posture: 'standing' }));
          seq.push(ph({ pickGroup: 'base_stand', prefer: ['breath', 'relaxed', 'stand'], base: true, posture: 'standing', dur: 2.0, fade: 1.0 }));
          return seq;
        } },
      { id: 'poses_stand', group: 'poses', levels: ['ruhig', 'normal', 'lebhaft'], weights: { ruhig: 0.7, normal: 0.8, lebhaft: 0.9 },
        build: function () {
          return [ph({ pickGroup: 'poses', posture: 'standing', dur: 6.5 + Math.random() * 4.0, loop: true, fade: 0.75 }),
            ph({ proc: 'nod', dur: 0.8, amp: 0.10 }),
            ph({ pickGroup: 'base_stand', prefer: ['breath', 'relaxed', 'stand'], base: true, posture: 'standing', dur: 2.0, fade: 1.0 })];
        } },
      { id: 'poses_presentation', group: 'poses', levels: ['ruhig', 'normal', 'lebhaft'], weights: { ruhig: 0.45, normal: 0.55, lebhaft: 0.65 },
        build: function () {
          return [ph({ pickGroup: 'poses', posture: 'standing', prefer: ['ls_seductive_03', 'ls_seductive_05', 'ls_date_wink', 'ds_smirk_02', 'ds_smirk_05', 'a2_begruessung_05'], dur: 5.5 + Math.random() * 3.5, loop: true, fade: 0.75 }),
            ph({ pickGroup: 'base_stand', prefer: ['breath', 'relaxed', 'stand'], base: true, posture: 'standing', dur: 2.0, fade: 1.0 })];
        } },
      { id: 'poses_sit', group: 'poses', levels: ['nacht', 'ruhig', 'normal', 'lebhaft'], weights: { nacht: 1.5, ruhig: 0.9, normal: 0.75, lebhaft: 0.5 },
        build: function () {
          return [ph({ clip: 'a2_knien_02', dur: 1.8, loop: false, fade: 0.65, posture: 'kneeling' }),
            ph({ pickGroup: 'poses', posture: 'sitting', dur: 8.0 + Math.random() * 5.0, loop: true, fade: 1.0 }),
            ph({ clip: 'a2_knien_08', dur: 5.8, loop: false, fade: 0.7, posture: 'standing' }),
            ph({ pickGroup: 'base_stand', prefer: ['breath', 'relaxed', 'stand'], base: true, posture: 'standing', dur: 2.0, fade: 1.0 })];
        } },
      { id: 'poses_lie', group: 'poses', levels: ['nacht', 'ruhig', 'normal'], weights: { nacht: 2.4, ruhig: 0.85, normal: 0.45 },
        build: function () {
          return [ph({ clip: 'a2_knien_02', dur: 1.8, loop: false, fade: 0.75, posture: 'kneeling' }),
            ph({ pickGroup: 'poses', posture: 'lying', dur: 12.0 + Math.random() * 8.0, loop: true, fade: 1.25 }),
            ph({ clip: 'a2_knien_02', dur: 1.8, loop: false, fade: 0.95, posture: 'kneeling' }),
            ph({ clip: 'a2_knien_08', dur: 5.8, loop: false, fade: 0.7, posture: 'standing' }),
            ph({ pickGroup: 'base_stand', prefer: ['breath', 'relaxed', 'stand'], base: true, posture: 'standing', dur: 2.0, fade: 1.0 })];
        } },
      { id: 'return_center', group: 'center', levels: ['ruhig', 'normal', 'lebhaft'], weights: { ruhig: 1.0, normal: 1.0, lebhaft: 1.0 },
        build: function () {
          return [movePhase(0, 0, 0, 1.5, 'step', ['a2_gehstil_01', 'a2_gehstil_02'], { absolute: true, x: 0, z: 0, yaw: 0, front: true, fade: 0.5 }),
            ph({ pickGroup: 'base_stand', prefer: ['breath', 'relaxed', 'stand'], base: true, posture: 'standing', dur: 2.0, fade: 1.0 })];
        } }
    ];
    return defs;
  };
  CylinderEngine.prototype._beginPhase = function (now, phase) {
    var a = this.activity;
    if (phase.posture) this._setPosture(phase.posture);
    if (phase.emotion) this.setEmotion(phase.emotion);
    if (phase.proc) { var pr = Array.isArray(phase.proc) ? phase.proc : [phase.proc]; this._queueProc(pr[Math.floor(Math.random() * pr.length)], phase.amp === undefined ? 0.8 : phase.amp, phase.dur || 1.0); }
    if (phase.contact) { this._beginContact(phase.contact, phase.side || 'R', phase.dur || 2.5, now); this.activity.lastContactAt = now; }
    if (phase.move) {
      var mv = phase.move;
      this._moveStage({ dx: mv.dx, dz: mv.dz, dyaw: mv.dyaw, dur: mv.dur, absolute: !!mv.absolute, x: mv.x, z: mv.z, yaw: mv.yaw, front: !!mv.front });
    }
    var clip = phase.clip || '';
    if (!clip && phase.pickClips) clip = this._pickFromClipList(phase.pickClips);
    if (!clip && phase.pickGroup) clip = this._pickActivityClip(phase.pickGroup, phase);
    if (clip && this.clipMap && this.clipMap[clip]) {
      a.currentClip = clip; a.lastClip = clip;
      if (phase.base) {
        if (this.override) this._endOverride(0.5);
        this._playBase(clip, phase.fade === undefined ? 1.0 : phase.fade);
      } else {
        var dur = Number(phase.dur) || Math.min(5, (this.clipInfo[clip] && this.clipInfo[clip].duration) || 4);
        this._playOverride(clip, { layer: 'activity', fadeIn: phase.fade === undefined ? 0.5 : phase.fade, max: dur, loop: !!phase.loop, rootMotion: !!phase.rootMotion, offset: phase.offset || 0 });
      }
      this._pushRecentClip(clip);
    } else if (!phase.move && !phase.contact && !phase.proc && !phase.emotion && !phase.pickGroup && !phase.base) {
      // pure wait phase: keep current base/override
    }
    if (phase.contact && phase.contact === 'peek') this.contactPeek = 1;
  };
  CylinderEngine.prototype._pushRecentClip = function (clip) {
    if (!clip) return;
    var r = this.activity.recentClips || (this.activity.recentClips = []);
    if (r[r.length - 1] !== clip) r.push(clip);
    while (r.length > 10) r.shift();
  };
  CylinderEngine.prototype._startActivity = function (def, now) {
    var a = this.activity;
    var phases = def.build ? def.build() : [];
    if (!phases || !phases.length) return false;
    a.active = true; a.id = def.id; a.group = def.group; a.def = def; a.seq = phases; a.phase = 0; a.phaseStart = now; a.start = now;
    a.privateActive = !!def.private;
    a.manualMode = !!this.manual.active;
    if (def.group === 'disc') a.lastDiscAt = now;
    if (def.private) a.lastPrivateAt = now;
    a.currentClip = '';
    var rid = a.recentIds || (a.recentIds = []);
    rid.push(def.id); while (rid.length > 6) rid.shift();
    a.lastGroup = def.group;
    this.metrics.activityId = def.id; this.metrics.activityGroup = def.group; this.metrics.activityPhase = 0;
    this._beginPhase(now, phases[0]);
    return true;
  };
  CylinderEngine.prototype._finishActivity = function (now) {
    var a = this.activity;
    var wasManual = !!a.manualMode;
    a.manualMode = false;
    if (a.overrideLayer === 'activity') { /* noop */ }
    if (this.override && this.override.layer === 'activity') this._endOverride(0.6);
    if (this.posture === 'standing' && this.clipMap) {
      var bi = this.clipInfo && this.clipInfo[this.baseClip];
      if (!bi || bi.group !== 'base_stand') this._playBase(this.clipMap.breath ? 'breath' : (this.clipMap.stand ? 'stand' : 'relaxed'), 0.8);
    }
    a.active = false; a.seq = []; a.phase = 0; a.privateActive = false; a.def = null;
    a.nextAt = now + this._activityInterval();
    this.metrics.activityId = ''; this.metrics.activityGroup = ''; this.metrics.activityPhase = 0;
    this.activity.seqCount = (this.activity.seqCount || 0) + 1;
    if (wasManual && this.operatingMode === 'manual' && this.manual.active) this._manualAdvance(now);
  };
  CylinderEngine.prototype._activityInterval = function () {
    var lvl = this.activity.effectiveLevel || 'normal';
    var base = lvl === 'nacht' ? 18 : lvl === 'ruhig' ? 11 : lvl === 'normal' ? 7 : 4.5;
    var jitter = lvl === 'nacht' ? 14 : lvl === 'ruhig' ? 9 : lvl === 'normal' ? 6 : 4;
    return base + Math.random() * jitter;
  };
  CylinderEngine.prototype._cancelActivity = function (now, opts) {
    var a = this.activity;
    opts = opts || {};
    this._endContact();
    this.contactPeek = 0;
    if (this.override && (this.override.layer === 'activity' || opts.hard)) this._endOverride(opts.hard ? 0.35 : 0.5);
    a.active = false; a.seq = []; a.phase = 0; a.privateActive = false; a.def = null;
    this.metrics.activityId = ''; this.metrics.activityGroup = ''; this.metrics.activityPhase = 0;
    if (opts.reason === 'conversation') {
      this.posture = 'standing';
      this.stageMove = null;
      if (Math.abs(this.stage.x) > 0.01 || Math.abs(this.stage.z) > 0.01 || Math.abs(this._normYaw(this.stage.yaw)) > 0.02) {
        this._moveStage({ dx: 0, dz: 0, dur: 0.9, front: true });
      }
      if (!this.override) this._playBase(this.clipMap && this.clipMap.stand ? 'stand' : 'relaxed', 0.55);
      a.nextAt = now + 3.5;
    } else {
      a.nextAt = now + 2.5;
    }
  };
  CylinderEngine.prototype._interruptActivityForConversation = function (now) {
    var a = this.activity;
    if (a.conversationPaused) return;
    a.conversationPaused = true;
    var info = this.clipInfo && this.clipInfo[this.baseClip];
    var hadPrivate = !!(a.privateActive || (info && info.private));
    if (a.active || this.posture !== 'standing' || this.contact.active || this.stageMove || Math.abs(this.stage.x) > 0.015 || Math.abs(this.stage.z) > 0.015 || Math.abs(this._normYaw(this.stage.yaw)) > 0.03 || (this.override && this.override.layer === 'activity')) {
      if (!hadPrivate && a.id && ['sit', 'lie', 'private'].indexOf(a.group) >= 0 && !a.privateActive) a.resumeId = a.id;
      else a.resumeId = '';
      this._cancelActivity(now, { reason: 'conversation', hard: true });
      this._moveStage({ dx: 0, dz: 0, dur: 0.85, front: true });
      this.posture = 'standing';
      this._playBase(this.clipMap && this.clipMap.stand ? 'stand' : 'relaxed', 0.5);
    }
  };
  CylinderEngine.prototype._chooseActivity = function (now) {
    var a = this.activity, lvl = a.effectiveLevel || 'normal';
    if (this.operatingMode !== 'live') return null;
    if (!this._activityDefs || !this._activityDefs.length) this._activityDefs = this._makeActivityDefs();
    var privateOk = !!(this.privateMode && this.loadedOutfit === 'nude');
    var outfit = this.loadedOutfit || 'alltag';
    var outfitPrivate = !!(this.privateMode && (outfit === 'basis' || outfit === 'nude'));
    var candidates = [];
    var self = this;
    var needsStand = this.posture !== 'standing';
    var offset = Math.sqrt(this.stage.x * this.stage.x + this.stage.z * this.stage.z);
    var yawAbs = Math.abs(this._normYaw(this.stage.yaw));
    this._activityDefs.forEach(function (def) {
      if (def.private && !privateOk) return;
      if (def.levels.indexOf(lvl) < 0) return;
      if (def.id === 'return_center') {
        if (needsStand || (offset < 0.10 && yawAbs < 0.25)) return;
      } else if (needsStand) {
        if (def.group !== 'sit' && def.group !== 'lie' && def.group !== 'private' && def.id !== 'sit_to_stand' && def.id !== 'kneel_sequence') return;
        if (def.id === 'sit_relax' && self.posture === 'sitting') { /* allow staying seated */ }
      }
      var w = (def.weights && def.weights[lvl] !== undefined) ? def.weights[lvl] : 1.0;
      // v88: outfit-dependent emphasis on expressive, confident and natural poses
      // (existing private/outfit access rules unchanged).
      if (outfit === 'sport') {
        if (['poses_stand', 'poses_presentation', 'poses_sit', 'poses_lie', 'stretch_sequence', 'fitness_balance', 'ballet_sequence', 'gymnastics_sequence', 'yoga_sequence', 'dance_short'].indexOf(def.id) >= 0) w *= 1.8;
      } else if (outfitPrivate) {
        if (['poses_stand', 'poses_presentation', 'poses_sit', 'poses_lie'].indexOf(def.id) >= 0) w *= 1.9;
        if (def.private) w *= 1.6;
        if (['yoga_sequence', 'stretch_sequence', 'ballet_sequence'].indexOf(def.id) >= 0) w *= 1.25;
      }
      // Avoid conspicuous repetition: suppress recently used activities strongly.
      if (a.recentIds && a.recentIds.indexOf(def.id) >= 0) w *= 0.04;
      if (a.lastGroup === def.group && def.group !== 'relax') w *= (def.group === 'disc' ? 0.18 : 0.42);
      if (def.group === 'disc' && a.lastDiscAt && now - a.lastDiscAt < 45) w *= 0.15;
      if (def.private && a.lastPrivateAt && now - a.lastPrivateAt < 40) w *= 0.4;
      if (a.resumeId && def.id === a.resumeId) w *= 2.2;
      if (needsStand && (def.id === 'sit_to_stand' || def.id === 'kneel_sequence')) w *= 2.0;
      if (lvl === 'nacht') {
        if (def.group === 'disc' || def.group === 'turn' || def.group === 'step' || def.group === 'leisure' || def.group === 'social' || def.group === 'look' || def.group === 'stretch' || def.group === 'selfcare' || def.group === 'yoga' || def.group === 'ballet' || def.group === 'gymnastics') return;
      }
      if (self.state === 'RESTING' && ['relax', 'sit', 'lie', 'private', 'kneel', 'poses'].indexOf(def.group) < 0) return;
      if (lvl === 'ruhig' && def.group === 'leisure') return;
      if (lvl === 'lebhaft' && def.id === 'poses_lie') return;
      if (w > 0.001) candidates.push({ def: def, w: w });
    });
    // v88: for sport, basis and nude (private mode) integrate expressive, confident and
    // natural poses into the automatic live selection reliably: at least every third
    // activity is a pose / private rest pose unless one of the last three already was.
    if (outfit === 'sport' || outfitPrivate) {
      var rid = a.recentIds || [];
      var poseDefs = candidates.filter(function (c) {
        return c.def.group === 'poses' || (outfit === 'nude' && privateOk && c.def.private);
      });
      if (poseDefs.length) {
        var recentHasPose = false;
        for (var rp = Math.max(0, rid.length - 3); rp < rid.length; rp++) {
          if (poseDefs.some(function (c) { return c.def.id === rid[rp]; })) { recentHasPose = true; break; }
        }
        if (!recentHasPose) {
          var pref = poseDefs;
          if (outfit === 'nude' && privateOk) {
            var privDefs = poseDefs.filter(function (c) { return c.def.private; });
            if (privDefs.length) pref = privDefs;
          }
          candidates = pref;
        }
      }
    }
    if (candidates.length > 1) {
      var rid2 = a.recentIds || [];
      var fresh = candidates.filter(function (c) { return rid2.slice(-3).indexOf(c.def.id) < 0; });
      if (fresh.length) candidates = fresh;
    }
    if (!candidates.length) return null;
    var total = 0; candidates.forEach(function (c) { total += c.w; });
    var r = Math.random() * total;
    for (var i = 0; i < candidates.length; i++) { r -= candidates[i].w; if (r <= 0) return candidates[i].def; }
    return candidates[candidates.length - 1].def;
  };
  CylinderEngine.prototype._updateActivity = function (now, dt) {
    var a = this.activity;
    if (this.manual && this.manual.returning) return;
    if (!this.modelReady || !this.clipMap || !Object.keys(this.clipMap).length || !this.catalog || !this.catalog.length) return;
    if (!this._activityConfigInit) this.setActivityConfig(this.activityConfig);
    if (!this._activityDefs) this._activityDefs = this._makeActivityDefs();
    this._validatePrivateAccess();
    if (this.operatingMode === 'manual') {
      if (!a.manualMode) return;
      if (this.manual.paused) return;
      if (!a.active || !a.seq || !a.seq.length) return;
      var mphase = a.seq[a.phase];
      if (!mphase) { this._finishActivity(now); return; }
      var melapsed = now - a.phaseStart, mdur = Number(mphase.dur) || (mphase.move ? mphase.move.dur : 1.0);
      if (melapsed >= mdur) {
        if (mphase.contact) this._endContact();
        a.phase++;
        if (a.phase >= a.seq.length) { this._finishActivity(now); return; }
        a.phaseStart = now; this.metrics.activityPhase = a.phase; this._beginPhase(now, a.seq[a.phase]);
      }
      return;
    }
    var busy = (this.state === 'ATTENTIVE' || this.state === 'LISTENING' || this.state === 'THINKING' || this.state === 'SPEAKING');
    if (busy) { this._interruptActivityForConversation(now); return; }
    if (a.conversationPaused) {
      a.conversationPaused = false;
      a.nextAt = now + 2.6 + Math.random() * 2.4;
    }
    if (this.state !== 'IDLE' && this.state !== 'RESTING') return;
    this._recomputeActivityLevel(now);
    if (!a.nextAt) a.nextAt = now + 4 + Math.random() * 4;
    if (!a.active && now >= a.nextAt) {
      var def = this._chooseActivity(now);
      a.resumeId = '';
      if (def) this._startActivity(def, now);
      else a.nextAt = now + 4;
    }
    if (a.active) {
      var phase = a.seq[a.phase];
      if (!phase) { this._finishActivity(now); return; }
      var elapsed = now - a.phaseStart;
      var dur = Number(phase.dur) || (phase.move ? phase.move.dur : 1.0);
      if (elapsed >= dur) {
        if (phase.contact) this._endContact();
        a.phase++;
        if (a.phase >= a.seq.length) { this._finishActivity(now); return; }
        a.phaseStart = now;
        this.metrics.activityPhase = a.phase;
        this._beginPhase(now, a.seq[a.phase]);
      }
    }
  };
  CylinderEngine.prototype._beginContact = function (kind, side, dur, now) {
    this.contact.active = true; this.contact.kind = String(kind || 'place'); this.contact.side = side === 'L' ? 'L' : 'R';
    this.contact.start = now; this.contact.dur = Math.max(0.5, Number(dur) || 2.5); this.contact.weight = 0;
    this.contact.target = null;
    this.contact.variant = Math.floor(Math.random() * 4);
    this.contact._tapMask = 0; this.contact._peekPhase = Math.random() * 6.28;
    this.metrics.contactCount = (this.metrics.contactCount || 0) + 1;
    this.metrics.contactKind = this.contact.kind;
    this.metrics.contactWipeVariant = this.contact.kind === 'wipe' ? this.contact.variant : null;
  };
  CylinderEngine.prototype._endContact = function () {
    this.contact.active = false; this.contact.kind = ''; this.contact.weight = 0; this.contactPeek = 0;
    this.metrics.contactActive = false; this.metrics.contactKind = '';
    this.metrics.contactKnuckleGap = null; this.metrics.contactEyeClearance = null; this.metrics.contactEyesFree = null;
    this._hideCloth();
  };
  // ====================================================================== v90 disc interaction helpers
  CylinderEngine.prototype._hideCloth = function () {
    if (this._clothGroup) this._clothGroup.visible = false;
    this.metrics.contactClothVisible = false;
    this.metrics.contactClothGap = null;
    this.metrics.contactClothPenetration = null;
  };
  CylinderEngine.prototype._clothTexture = function (T3) {
    if (this._clothTex) return this._clothTex;
    var canvas = document.createElement('canvas');
    canvas.width = 192; canvas.height = 176;
    var g = canvas.getContext('2d');
    var w = canvas.width, h = canvas.height, r = 14;
    g.clearRect(0, 0, w, h);
    // rounded cloth body (transparent cut corners via alphaTest)
    g.beginPath();
    g.moveTo(r, 1); g.lineTo(w - r, 1); g.quadraticCurveTo(w - 1, 1, w - 1, r);
    g.lineTo(w - 1, h - r); g.quadraticCurveTo(w - 1, h - 1, w - r, h - 1);
    g.lineTo(r, h - 1); g.quadraticCurveTo(1, h - 1, 1, h - r);
    g.lineTo(1, r); g.quadraticCurveTo(1, 1, r, 1);
    g.closePath();
    var baseGrad = g.createLinearGradient(0, 0, w, h);
    baseGrad.addColorStop(0, '#2b6088'); baseGrad.addColorStop(0.55, '#1f4f73'); baseGrad.addColorStop(1, '#173f5f');
    g.fillStyle = baseGrad;
    g.fill();
    g.save(); g.clip();
    // microfiber pile / weave: visible cross-hatching and soft terry texture
    for (var i = 0; i < 520; i++) {
      var x = Math.random() * w, y = Math.random() * h, l = 3 + Math.random() * 5;
      g.strokeStyle = (i % 3 === 0) ? 'rgba(196,224,244,0.14)' : 'rgba(10,34,54,0.18)';
      g.lineWidth = 1.1;
      g.beginPath();
      if (i % 2) { g.moveTo(x, y); g.lineTo(x + l, y + 0.8); }
      else { g.moveTo(x, y); g.lineTo(x + 0.8, y + l); }
      g.stroke();
    }
    // woven border seams
    g.strokeStyle = 'rgba(190,218,236,0.55)'; g.lineWidth = 3;
    g.strokeRect(8, 8, w - 16, h - 16);
    g.strokeStyle = 'rgba(12,42,66,0.5)'; g.lineWidth = 1.4;
    g.strokeRect(13, 13, w - 26, h - 26);
    // diagonal fold shading + crease
    var grd = g.createLinearGradient(0, 0, w, h);
    grd.addColorStop(0, 'rgba(255,255,255,0.10)'); grd.addColorStop(0.5, 'rgba(0,0,0,0.0)'); grd.addColorStop(1, 'rgba(4,20,34,0.34)');
    g.fillStyle = grd; g.fillRect(0, 0, w, h);
    g.strokeStyle = 'rgba(8,28,46,0.35)'; g.lineWidth = 2.5;
    g.beginPath(); g.moveTo(16, h - 20); g.lineTo(w - 26, 22); g.stroke();
    g.strokeStyle = 'rgba(200,226,242,0.22)'; g.lineWidth = 1.5;
    g.beginPath(); g.moveTo(19, h - 16); g.lineTo(w - 23, 26); g.stroke();
    g.restore();
    var tex = new T3.CanvasTexture(canvas);
    tex.anisotropy = 4;
    this._clothTex = tex;
    return tex;
  };
  CylinderEngine.prototype._ensureCloth = function () {
    if (this._clothGroup) return this._clothGroup;
    var T3 = root.THREE;
    if (!T3 || !this.scene) return null;
    var grp = new T3.Group();
    grp.visible = false;
    grp.frustumCulled = false;
    var self = this;
    function layer(w, h, offZ, mat) {
      var geo = new T3.PlaneGeometry(w, h, 12, 12);
      var pos = geo.attributes.position;
      for (var i = 0; i < pos.count; i++) {
        var x = pos.getX(i), y = pos.getY(i);
        var wave = 0.0034 * Math.sin(x * 34 + 1.1) + 0.0026 * Math.sin(y * 29 + 0.4) + 0.0030 * Math.cos(x * 17) * Math.cos(y * 13);
        var crease = 0.0055 * Math.exp(-Math.pow((x * 0.7 + y * 0.55 - 0.012) / 0.026, 2));
        var edge = 1 - 0.35 * Math.pow(Math.abs(x) / (w / 2), 6);
        // conform softly to the cylinder curvature so the cloth lies on the curved pane
        var curve = -0.68 * x * x;
        pos.setZ(i, offZ + curve + wave * edge + crease * (offZ > -0.003 ? 1 : 0.4));
        pos.setX(i, x * (1 + 0.012 * Math.cos(y * 26)));
      }
      geo.computeVertexNormals();
      var m = new T3.Mesh(geo, mat);
      m.frustumCulled = false;
      return m;
    }
    var tex = this._clothTexture(T3);
    var mainMat = new T3.MeshStandardMaterial({ map: tex, color: 0xa9c1d2, roughness: 0.98, metalness: 0.0, side: T3.DoubleSide, alphaTest: 0.35, transparent: false });
    var backMat = new T3.MeshStandardMaterial({ map: tex, color: 0x6f8799, roughness: 0.99, metalness: 0.0, side: T3.DoubleSide, alphaTest: 0.35, transparent: false });
    var hemMat = new T3.MeshStandardMaterial({ color: 0x173b57, roughness: 0.97, metalness: 0.0, side: T3.DoubleSide });
    var main = layer(0.176, 0.164, 0.0, mainMat);
    var back = layer(0.179, 0.167, -0.0042, backMat);
    var hem = layer(0.168, 0.026, 0.0026, hemMat);
    hem.position.set(0, 0.064, 0);
    // small folded lower corner as visible second fabric layer
    var fold = layer(0.088, 0.070, 0.0022, hemMat);
    fold.position.set(0.040, -0.043, 0.001);
    fold.rotation.z = 0.06;
    grp.add(back); grp.add(main); grp.add(hem); grp.add(fold);
    this.scene.add(grp);
    this._clothGroup = grp;
    this._clothMain = main;
    return grp;
  };
  CylinderEngine.prototype._updateCloth = function (side, nRef, lift, scale, visible) {
    var grp = this._ensureCloth();
    if (!grp) return;
    if (!visible) { this._hideCloth(); return; }
    var T3 = root.THREE, b = this.bones;
    var hand = b['b__' + side + '_Hand__'], mid = b['b__' + side + '_Mid0__'], idx = b['b__' + side + '_Index0__'], pink = b['b__' + side + '_Pinky0__'];
    if (!hand || !mid || !idx || !pink) { this._hideCloth(); return; }
    this.root.updateMatrixWorld(true);
    var pW = new T3.Vector3(), pM = new T3.Vector3(), pI = new T3.Vector3(), pP = new T3.Vector3();
    hand.getWorldPosition(pW); mid.getWorldPosition(pM); idx.getWorldPosition(pI); pink.getWorldPosition(pP);
    var v = pM.clone().sub(pW); if (v.lengthSq() < 1e-8) return; v.normalize();
    var u = pI.clone().sub(pP); u.sub(v.clone().multiplyScalar(u.dot(v)));
    if (u.lengthSq() < 1e-8) u.set(1, 0, 0); u.normalize();
    var n = new T3.Vector3().crossVectors(u, v).normalize();
    if (nRef && n.dot(nRef) < 0) { n.negate(); u.crossVectors(v, n).normalize(); }
    // cloth rests over palm and fingers, centered along the hand, just in front of the palm
    var center = pW.clone().add(v.clone().multiplyScalar(0.074)).add(n.clone().multiplyScalar(0.033 + (lift || 0)));
    grp.position.copy(center);
    grp.quaternion.setFromRotationMatrix(new T3.Matrix4().makeBasis(u, v, n));
    grp.scale.setScalar(scale || 1);
    grp.visible = true;
    grp.updateMatrixWorld(true);
    this.metrics.contactClothVisible = true;
    // gap / penetration of cloth outer surface against curved disc
    var R = (this.contact.surfaceR || 0.72) * (scale || 1);
    var maxOut = -Infinity;
    var corners = [[-0.086, -0.080], [0.086, -0.080], [-0.086, 0.080], [0.086, 0.080], [0, 0], [0, 0.07], [0, -0.07], [0.05, 0], [-0.05, 0]];
    for (var ci = 0; ci < corners.length; ci++) {
      var cw = center.clone().add(u.clone().multiplyScalar(corners[ci][0])).add(v.clone().multiplyScalar(corners[ci][1])).add(n.clone().multiplyScalar(0.0085));
      var sx = Math.min(R * 0.94, Math.abs(cw.x));
      var surfZ = Math.sqrt(Math.max(0.02, R * R - sx * sx));
      maxOut = Math.max(maxOut, cw.z - surfZ);
    }
    this.metrics.contactClothGap = Math.round((-maxOut) * 1000) / 1000;
    this.metrics.contactClothPenetration = Math.round(maxOut * 1000) / 1000;
  };
  CylinderEngine.prototype._applyWorldDelta = function (bone, qDelta, weight) {
    if (!bone || !bone.parent || !weight) return;
    var T3 = root.THREE;
    var pq = new T3.Quaternion(), qUse = new T3.Quaternion();
    bone.parent.getWorldQuaternion(pq);
    qUse.slerpQuaternions(new T3.Quaternion(), qDelta, weight);
    var deltaLocal = pq.clone().invert().multiply(qUse).multiply(pq);
    bone.quaternion.premultiply(deltaLocal);
    bone.updateMatrixWorld(true);
  };
  CylinderEngine.prototype._rotateRestAxis = function (name, ax, ay, az, angle, weight) {
    var b = this.bones && this.bones[name], T3 = root.THREE;
    if (!b || !this.rest[name] || !angle || !weight) return;
    var axis = this._restAxisInParent(name, new T3.Vector3(ax, ay, az));
    if (!axis || axis.lengthSq() < 1e-8) return;
    axis.normalize();
    var q = new T3.Quaternion().setFromAxisAngle(axis, angle * weight);
    b.quaternion.premultiply(q);
  };
  CylinderEngine.prototype._contactBody = function (lean, knee, headYaw, headPitch, bodyRoll, weight) {
    if (!weight) return;
    var l = (lean || 0) * weight, k = (knee || 0) * weight, hr = (headYaw || 0) * weight, hp = (headPitch || 0) * weight, roll = (bodyRoll || 0) * weight;
    // slight forward torso lean distributed through the spine, head follows
    this._rotateRestAxis('b__Spine0__', 1, 0, 0, l * 0.42, 1);
    this._rotateRestAxis('b__Spine1__', 1, 0, 0, l * 0.48, 1);
    this._rotateRestAxis('b__Spine2__', 1, 0, 0, l * 0.36, 1);
    this._rotateRestAxis('b__Neck__', 1, 0, 0, -l * 0.22 + hp * 0.35, 1);
    this._rotateRestAxis('b__Head__', 1, 0, 0, -l * 0.16 + hp * 0.65, 1);
    // look left/right and weight shift
    this._rotateRestAxis('b__Neck__', 0, 1, 0, hr * 0.34, 1);
    this._rotateRestAxis('b__Head__', 0, 1, 0, hr * 0.66, 1);
    this._rotateRestAxis('b__Pelvis__', 0, 0, 1, roll * 0.45, 1);
    this._rotateRestAxis('b__Spine0__', 0, 0, 1, -roll * 0.25, 1);
    this._rotateRestAxis('b__Spine2__', 0, 0, 1, -roll * 0.20, 1);
    this._rotateRestAxis('b__Head__', 0, 0, 1, roll * 0.20, 1);
    // lightly bent knees and ankles to keep feet flat (grounded below)
    if (k) {
      this._rotateRestAxis('b__L_Thigh__', 1, 0, 0, -k * 0.62, 1);
      this._rotateRestAxis('b__R_Thigh__', 1, 0, 0, -k * 0.62, 1);
      this._rotateRestAxis('b__L_Calf__', 1, 0, 0, k * 1.28, 1);
      this._rotateRestAxis('b__R_Calf__', 1, 0, 0, k * 1.28, 1);
      this._rotateRestAxis('b__L_Foot__', 1, 0, 0, -k * 0.66, 1);
      this._rotateRestAxis('b__R_Foot__', 1, 0, 0, -k * 0.66, 1);
    }
    this.root.updateMatrixWorld(true);
  };
  CylinderEngine.prototype._solveArmToTarget = function (side, target, weight, poleVec) {
    var T3 = root.THREE, b = this.bones;
    var upper = b['b__' + side + '_UpperArm__'], fore = b['b__' + side + '_Forearm__'], hand = b['b__' + side + '_Hand__'];
    if (!upper || !fore || !hand || weight <= 0.001) return;
    this.root.updateMatrixWorld(true);
    var upPos = new T3.Vector3(), foPos = new T3.Vector3(), haPos = new T3.Vector3();
    upper.getWorldPosition(upPos); fore.getWorldPosition(foPos); hand.getWorldPosition(haPos);
    var L1 = upPos.distanceTo(foPos), L2 = foPos.distanceTo(haPos);
    var toT = target.clone().sub(upPos), dist = toT.length();
    if (dist < 1e-4) return;
    var dir = toT.clone().multiplyScalar(1 / dist);
    var d = clamp(dist, Math.abs(L1 - L2) + 0.02, L1 + L2 - 0.012);
    var d1 = (L1 * L1 - L2 * L2 + d * d) / (2 * d);
    var h = Math.sqrt(Math.max(0, L1 * L1 - d1 * d1));
    var pole = poleVec ? poleVec.clone() : new T3.Vector3((side === 'L' ? 1 : -1) * 0.45, -0.85, -0.25);
    pole.sub(dir.clone().multiplyScalar(pole.dot(dir)));
    if (pole.lengthSq() < 1e-5) pole.set((side === 'L' ? 1 : -1) * 0.4, -0.8, -0.2);
    pole.normalize();
    var elbow = upPos.clone().add(dir.clone().multiplyScalar(d1)).add(pole.multiplyScalar(h));
    var curDir = foPos.clone().sub(upPos).normalize();
    var desDir = elbow.clone().sub(upPos).normalize();
    var q1 = new T3.Quaternion().setFromUnitVectors(curDir, desDir);
    this._applyWorldDelta(upper, q1, weight);
    this.root.updateMatrixWorld(true);
    fore.getWorldPosition(foPos); hand.getWorldPosition(haPos);
    var cur2 = haPos.clone().sub(foPos).normalize();
    var des2 = target.clone().sub(foPos).normalize();
    var q2 = new T3.Quaternion().setFromUnitVectors(cur2, des2);
    this._applyWorldDelta(fore, q2, weight);
    this.root.updateMatrixWorld(true);
  };
  CylinderEngine.prototype._orientHandBasis = function (side, vDes, nDes, weight) {
    var T3 = root.THREE, b = this.bones;
    var hand = b['b__' + side + '_Hand__'], hIdx = b['b__' + side + '_Index0__'], hPink = b['b__' + side + '_Pinky0__'], hMid = b['b__' + side + '_Mid0__'];
    if (!hand || !hIdx || !hPink || !hMid || weight <= 0.001) return;
    var sign = side === 'L' ? 1 : -1;
    this.root.updateMatrixWorld(true);
    var pW = new T3.Vector3(), pI = new T3.Vector3(), pP = new T3.Vector3(), pM = new T3.Vector3();
    hand.getWorldPosition(pW); hIdx.getWorldPosition(pI); hPink.getWorldPosition(pP); hMid.getWorldPosition(pM);
    var vCur = pM.clone().sub(pW); if (vCur.lengthSq() < 1e-8) return;
    vCur.normalize();
    var uRaw = pI.clone().sub(pP), uCur = uRaw.sub(vCur.clone().multiplyScalar(uRaw.dot(vCur)));
    if (uCur.lengthSq() < 1e-8) return;
    uCur.normalize();
    var nCur = new T3.Vector3().crossVectors(uCur, vCur).normalize();
    var medial = new T3.Vector3(-sign, 0, 0);
    if (nCur.dot(medial) < 0) { nCur.negate(); uCur.crossVectors(vCur, nCur).normalize(); }
    var vd = vDes.clone().normalize();
    var nd = nDes.clone().addScaledVector(vd, -nDes.dot(vd));
    if (nd.lengthSq() < 1e-8) nd.set(0, -1, 0); nd.normalize();
    var ud = new T3.Vector3().crossVectors(vd, nd).normalize();
    // keep handedness consistent with current hand (do not mirror the hand)
    var qCur = new T3.Quaternion().setFromRotationMatrix(new T3.Matrix4().makeBasis(uCur, vCur, nCur));
    var qDes = new T3.Quaternion().setFromRotationMatrix(new T3.Matrix4().makeBasis(ud, vd, nd));
    var qHand = qDes.multiply(qCur.clone().invert());
    this._applyWorldDelta(hand, qHand, weight);
    this.root.updateMatrixWorld(true);
  };
  CylinderEngine.prototype._aimBoneDir = function (boneName, childName, desiredDir, weight) {
    var T3 = root.THREE, b = this.bones;
    var bone = b[boneName], child = b[childName];
    if (!bone || !child || weight <= 0.001) return;
    var p0 = new T3.Vector3(), p1 = new T3.Vector3();
    bone.getWorldPosition(p0); child.getWorldPosition(p1);
    var cur = p1.clone().sub(p0);
    if (cur.lengthSq() < 1e-9) return;
    cur.normalize();
    var d = desiredDir.clone();
    if (d.lengthSq() < 1e-9) return;
    d.normalize();
    var q = new T3.Quaternion().setFromUnitVectors(cur, d);
    this._applyWorldDelta(bone, q, weight);
  };
  CylinderEngine.prototype._curlHand = function (side, vDes, nDes, curl, thumbCurl, weight) {
    if (weight <= 0.001) return;
    var T3 = root.THREE, b = this.bones;
    var vd = vDes.clone().normalize();
    var nd = nDes.clone().addScaledVector(vd, -nDes.dot(vd));
    if (nd.lengthSq() < 1e-8) nd.set(0, -1, 0); nd.normalize();
    var ud = new T3.Vector3().crossVectors(vd, nd).normalize();
    var chains = [['Index', 1.0], ['Mid', 1.0], ['Ring', 1.0], ['Pinky', 0.95]];
    for (var ci = 0; ci < chains.length; ci++) {
      var fn = chains[ci][0], cf = chains[ci][1] * curl;
      var a0 = 1.10 * cf, a1 = 2.02 * cf, a2 = 2.34 * cf;
      var dirs = [
        vd.clone().multiplyScalar(Math.cos(a0)).add(nd.clone().multiplyScalar(Math.sin(a0))),
        vd.clone().multiplyScalar(Math.cos(a1)).add(nd.clone().multiplyScalar(Math.sin(a1))),
        vd.clone().multiplyScalar(Math.cos(a2)).add(nd.clone().multiplyScalar(Math.sin(a2)))
      ];
      this._aimBoneDir('b__' + side + '_' + fn + '0__', 'b__' + side + '_' + fn + '1__', dirs[0], weight);
      this._aimBoneDir('b__' + side + '_' + fn + '1__', 'b__' + side + '_' + fn + '2__', dirs[1], weight);
      // distal orientation: use child2 direction via third bone or same as mid
      var b2 = b['b__' + side + '_' + fn + '2__'], b1 = b['b__' + side + '_' + fn + '1__'];
      if (b2 && b1) {
        var p0 = new T3.Vector3(), p1 = new T3.Vector3();
        b1.getWorldPosition(p1);
        var tip = new T3.Vector3(); b2.getWorldPosition(tip);
        // approximate distal direction using bone2 local length along its parent; aim bone2 via its own matrix? use helper with child2 impossible (no child); rotate around same axis via quaternion based on current transform orientation
        // use small local rotation around palm normal axis for natural tip curl
        var axisWorld = ud.clone();
        var q = new T3.Quaternion().setFromAxisAngle(axisWorld, 0);
        // rotate bone2 in world around axis roughly perpendicular to finger (u) by extra curl delta
        var extra = Math.max(0, (2.34 - 2.02) * cf);
        var segAxis = new T3.Vector3().crossVectors(vd, nd).normalize(); // ~u
        var signCurl = 1;
        // rotate around u axis toward palm normal
        var qTip = new T3.Quaternion().setFromAxisAngle(segAxis, -extra * 1.0 * (side === 'L' ? -1 : 1) * 0 + 0); // fallback below
      }
    }
    // Thumb: fold loosely across the curled fingers / palm
    var tc = (thumbCurl === undefined ? curl * 0.75 : thumbCurl);
    var tDirs = [
      vd.clone().multiplyScalar(0.35).add(nd.clone().multiplyScalar(0.45 * tc)).add(ud.clone().multiplyScalar(-0.55 * tc)).normalize(),
      vd.clone().multiplyScalar(0.15).add(nd.clone().multiplyScalar(0.65 * tc)).add(ud.clone().multiplyScalar(0.15 * tc)).normalize(),
      vd.clone().multiplyScalar(0.05).add(nd.clone().multiplyScalar(0.72 * tc)).add(ud.clone().multiplyScalar(0.20 * tc)).normalize()
    ];
    this._aimBoneDir('b__' + side + '_Thumb0__', 'b__' + side + '_Thumb1__', tDirs[0], weight);
    this._aimBoneDir('b__' + side + '_Thumb1__', 'b__' + side + '_Thumb2__', tDirs[1], weight * tc);
  };

  CylinderEngine.prototype._contactEnvelope = function (c, elapsed, dt, rampIn, rampOut) {
    var rampI = rampIn || 0.45, rampO = rampOut || 0.55;
    var t = c.active ? Math.min(clamp(elapsed / rampI, 0, 1), clamp((c.dur - elapsed) / rampO, 0, 1)) : 0;
    c.weight += (t - c.weight) * (1 - Math.exp(-dt / 0.075));
    return clamp(c.weight, 0, 1);
  };
  CylinderEngine.prototype._stepSmooth = function (x) { x = clamp(x, 0, 1); return x * x * (3 - 2 * x); };
  CylinderEngine.prototype._applyDiscKnock = function (now, dt, c) {
    var T3 = root.THREE, b = this.bones, side = c.side, sign = side === 'L' ? 1 : -1;
    if (!b['b__R_UpperArm__']) return;
    var scale = Number(this.calibration.avatar_scale) || 1;
    var R = c.surfaceR * scale;
    var elapsed = c.active ? clamp(now - c.start, 0, c.dur) : c.dur;
    var dur = Math.max(4.5, c.dur || 7.2);
    var w = this._contactEnvelope(c, elapsed, dt, 0.55, 0.8);
    this.metrics.contactWeight = Math.round(w * 100) / 100;
    this.metrics.contactPeek = 0;
    this._hideCloth();
    if (w <= 0.006) { if (!c.active) { c.kind = ''; this.metrics.contactActive = false; } return; }
    var smooth = this._stepSmooth;
    var raise = smooth(elapsed / 1.05);
    var peekStart = 2.48, peekEnd = 4.15;
    var peekOn = clamp((elapsed - peekStart) / 0.45, 0, 1) * clamp((peekEnd - elapsed) / 0.55, 0, 1);
    peekOn = smooth(peekOn);
    var lowerStart = 4.25;
    var lower = smooth((elapsed - lowerStart) / Math.max(0.8, dur - lowerStart - 0.35));
    var tap = 0, tapIndex = -1;
    var knockStarts = [1.30, 1.72, 2.14], knockW = 0.17;
    for (var ki = 0; ki < knockStarts.length; ki++) {
      var dtk = elapsed - knockStarts[ki];
      if (dtk >= 0 && !(c._tapMask & (1 << ki))) {
        c._tapMask |= (1 << ki);
        if (this.options && this.options.onKnock) { try { this.options.onKnock(ki); } catch (e) {} }
      }
      if (dtk >= 0 && dtk < knockW && tapIndex < 0) { tap = Math.sin(Math.PI * dtk / knockW); tapIndex = ki; }
    }
    // full-body participation: lean and look curiously after knocking
    var lean = 0.055 + 0.13 * peekOn;
    var knee = 0.045 + 0.075 * peekOn;
    var headYaw = Math.sin((elapsed - peekStart) * 2.1 + (c._peekPhase || 0)) * 0.30 * peekOn;
    var headPitch = 0.02 * peekOn;
    var bodyRoll = Math.sin((elapsed - peekStart) * 1.5) * 0.025 * peekOn;
    this._contactBody(lean * raise * (1 - lower), knee * raise * (1 - lower), headYaw, headPitch, bodyRoll, w);
    this.root.updateMatrixWorld(true);
    try { this._groundPose(); } catch (e) {}
    this.root.updateMatrixWorld(true);
    // resting wrist and knocking target on curved disc surface
    var rest = new T3.Vector3(sign * 0.22, 1.04, 0.11);
    var cx = sign * 0.135;
    var cy = 1.36 + 0.010 * Math.sin(elapsed * 1.6) - 0.035 * peekOn;
    var zSurf = Math.sqrt(Math.max(0.05, R * R - cx * cx));
    var contactZ = zSurf - 0.126 + 0.030 * tap - 0.012 * peekOn;
    var contact = new T3.Vector3(cx, cy, contactZ);
    var target = rest.clone().lerp(contact, raise).lerp(rest, lower);
    c.target = [Math.round(target.x * 1000) / 1000, Math.round(target.y * 1000) / 1000, Math.round(target.z * 1000) / 1000];
    // solve arm toward disc; elbow down/out; hand turns into a loose fist pointing knuckles to disc (palm down)
    this._solveArmToTarget(side, target, w, new T3.Vector3(sign * 0.55, -0.78, -0.30));
    var curlAmt = (0.96 * raise * (1 - lower * 0.85)) + 0.12;
    var vDes = new T3.Vector3(0, 0, 1); // wrist -> knuckles toward disc
    var nDes = new T3.Vector3(0, -1, 0); // palm down
    if (tap > 0) { vDes.add(new T3.Vector3(0, 0.03 * tap, 0)); }
    this._orientHandBasis(side, vDes, nDes, w * 0.98);
    this._curlHand(side, vDes, nDes, curlAmt, Math.min(1, curlAmt * 0.8), w);
    this.root.updateMatrixWorld(true);
    // penetration / knuckle contact diagnostics against curved surface
    var maxZ = -Infinity, knuckleMax = -Infinity;
    var names = ['b__' + side + '_Hand__', 'b__' + side + '_Index0__', 'b__' + side + '_Index1__', 'b__' + side + '_Index2__',
      'b__' + side + '_Mid0__', 'b__' + side + '_Mid1__', 'b__' + side + '_Mid2__', 'b__' + side + '_Ring1__', 'b__' + side + '_Ring2__',
      'b__' + side + '_Pinky1__', 'b__' + side + '_Thumb1__', 'b__' + side + '_Thumb2__'];
    var v = new T3.Vector3();
    for (var hi = 0; hi < names.length; hi++) {
      var hb = b[names[hi]]; if (!hb) continue; hb.getWorldPosition(v);
      var sx = Math.min(R * 0.94, Math.abs(v.x));
      var surfZ = Math.sqrt(Math.max(0.02, R * R - sx * sx));
      maxZ = Math.max(maxZ, v.z - surfZ);
      if (names[hi].indexOf('1__') >= 0 || names[hi].indexOf('2__') >= 0) knuckleMax = Math.max(knuckleMax, v.z - surfZ);
    }
    this.metrics.contactPenetration = Math.round(maxZ * 1000) / 1000;
    this.metrics.contactKnuckleGap = Math.round((-knuckleMax) * 1000) / 1000;
    this.metrics.contactSurfaceR = Math.round(R * 1000) / 1000;
    this.metrics.contactClothVisible = false;
  };
  CylinderEngine.prototype._applyDiscPeek = function (now, dt, c) {
    var T3 = root.THREE, b = this.bones, side = c.side, sign = side === 'L' ? 1 : -1;
    if (!b['b__R_UpperArm__']) return;
    var scale = Number(this.calibration.avatar_scale) || 1;
    var elapsed = c.active ? clamp(now - c.start, 0, c.dur) : c.dur;
    var dur = Math.max(3.6, c.dur || 5.4);
    var w = this._contactEnvelope(c, elapsed, dt, 0.65, 0.8);
    this.metrics.contactWeight = Math.round(w * 100) / 100;
    this._hideCloth();
    if (w <= 0.006) { if (!c.active) { c.kind = ''; this.metrics.contactActive = false; this.contactPeek = 0; } return; }
    var smooth = this._stepSmooth;
    var raise = smooth(elapsed / 0.95);
    var lower = smooth((elapsed - (dur - 1.15)) / 1.0);
    var lookEnv = clamp((elapsed - 0.7) / 0.6, 0, 1) * clamp((dur - 0.8 - elapsed) / 0.7, 0, 1);
    lookEnv = smooth(lookEnv);
    var phase = c._peekPhase || 0;
    var headYaw = Math.sin((elapsed - 0.7) * 1.75 + phase) * 0.34 * lookEnv;
    var glance = Math.sin((elapsed - 0.7) * 3.4) * 0.06 * lookEnv;
    var headPitch = 0.025 * lookEnv;
    var bodyRoll = Math.sin((elapsed - 0.7) * 0.85) * 0.035 * lookEnv;
    var leanAmt = 0.18;
    var kneeAmt = 0.13;
    var env = raise * (1 - lower);
    this._contactBody(leanAmt * env, kneeAmt * env, headYaw, headPitch, bodyRoll, w);
    // slight weight shift of whole body
    if (bodyRoll) { try { this.root.position.x += bodyRoll * 0.16 * scale; } catch (e) {} }
    this.root.updateMatrixWorld(true);
    try { this._groundPose(); } catch (e) {}
    if (bodyRoll) { try { this.root.position.x += bodyRoll * 0.12 * scale; } catch (e) {} }
    this.root.updateMatrixWorld(true);
    // compute hand target above the eyebrows based on actual eye/head world positions (after lean)
    var eL = b['b__L_Eye__'], eR = b['b__R_Eye__'], hd = b['b__Head__'];
    var eyeMid = new T3.Vector3();
    if (eL && eR) { var vl = new T3.Vector3(), vr = new T3.Vector3(); eL.getWorldPosition(vl); eR.getWorldPosition(vr); eyeMid.copy(vl).add(vr).multiplyScalar(0.5); }
    else if (hd) { hd.getWorldPosition(eyeMid); eyeMid.y += 0.07; }
    // forehead shade: hand above brows, in front of forehead, fingers pointing inward across brow, palm down
    var px = eyeMid.x + sign * 0.095;
    var py = eyeMid.y + 0.090;
    var pz = eyeMid.z + 0.045;
    var rest = new T3.Vector3(sign * 0.22, 1.04, 0.11);
    var shade = new T3.Vector3(px, py, pz);
    var target = rest.clone().lerp(shade, env);
    // lead the hand up/down along the side of the face until it clears the eye line,
    // so raising/lowering never crosses in front of the eyes.
    var sideNeed = clamp((eyeMid.y + 0.088 - target.y) / 0.07, 0, 1);
    target.x += sign * 0.185 * sideNeed;
    // subtle scanning movement of hand with head
    target.x += headYaw * 0.025;
    target.y += glance * 0.10;
    c.target = [Math.round(target.x * 1000) / 1000, Math.round(target.y * 1000) / 1000, Math.round(target.z * 1000) / 1000];
    this._solveArmToTarget(side, target, w, new T3.Vector3(sign * 0.95, -0.28, -0.42));
    var vDes = new T3.Vector3(-sign * 0.92, 0.10, 0.32).normalize();
    var nDes = new T3.Vector3(0, -1, 0); // palm down shading above the eyes
    this._orientHandBasis(side, vDes, nDes, w * 0.96);
    this._curlHand(side, vDes, nDes, 0.12, 0.16, w);
    // natural look: add slight eye turn toward scan direction
    try {
      ['b__L_Eye__', 'b__R_Eye__'].forEach(function (en) {
        var eb = b[en]; if (!eb) return;
        var axis = new T3.Vector3(0, 1, 0);
        var q = new T3.Quaternion().setFromAxisAngle(axis, (headYaw * 0.35 + glance) * 0.5);
        eb.quaternion.premultiply(q);
      });
    } catch (e) {}
    this.root.updateMatrixWorld(true);
    // metrics: both eyes remain unobstructed by hand/fingers in front of the face;
    // vertical clearance reports the shading hand position relative to the eye line.
    var minClear = Infinity, eyeFree = true;
    try {
      var handP = new T3.Vector3(); b['b__' + side + '_Hand__'].getWorldPosition(handP);
      if (eL && eR) {
        var vl2 = new T3.Vector3(), vr2 = new T3.Vector3(); eL.getWorldPosition(vl2); eR.getWorldPosition(vr2);
        var lowY = Math.min(vl2.y, vr2.y), highY = Math.max(vl2.y, vr2.y);
        var midX = (vl2.x + vr2.x) * 0.5, midZ = (vl2.z + vr2.z) * 0.5;
        minClear = handP.y - highY;
        var checkNames = ['Hand', 'Index1', 'Index2', 'Mid1', 'Mid2', 'Ring1', 'Ring2', 'Pinky1', 'Pinky2', 'Thumb1', 'Thumb2'];
        for (var ci2 = 0; ci2 < checkNames.length; ci2++) {
          var fb = b['b__' + side + '_' + checkNames[ci2] + '__']; if (!fb) continue;
          var fp = new T3.Vector3(); fb.getWorldPosition(fp);
          if (fp.y > lowY - 0.018 && fp.y < highY + 0.025 &&
              Math.abs(fp.x - midX) < 0.085 && fp.z > midZ - 0.010) eyeFree = false;
        }
      }
    } catch (e) {}
    this.metrics.contactPenetration = 0;
    this.metrics.contactEyeClearance = Math.round((minClear === Infinity ? 0 : minClear) * 1000) / 1000;
    this.metrics.contactEyesFree = !!eyeFree;
    this.metrics.contactPeek = w;
    this.contactPeek = w;
    this.metrics.contactSurfaceR = Math.round((c.surfaceR || 0.72) * scale * 1000) / 1000;
    this.metrics.contactClothVisible = false;
  };
  CylinderEngine.prototype._applyDiscWipe = function (now, dt, c) {
    var T3 = root.THREE, b = this.bones, side = c.side, sign = side === 'L' ? 1 : -1;
    if (!b['b__R_UpperArm__']) return;
    var scale = Number(this.calibration.avatar_scale) || 1;
    var R = c.surfaceR * scale;
    var elapsed = c.active ? clamp(now - c.start, 0, c.dur) : c.dur;
    var dur = Math.max(6.5, c.dur || 8.2);
    var w = this._contactEnvelope(c, elapsed, dt, 0.55, 0.7);
    this.metrics.contactWeight = Math.round(w * 100) / 100;
    this.metrics.contactPeek = 0;
    if (w <= 0.006) { this._hideCloth(); if (!c.active) { c.kind = ''; this.metrics.contactActive = false; } return; }
    var smooth = this._stepSmooth;
    var raise = smooth(elapsed / 1.05);
    var lower = smooth((elapsed - (dur - 1.45)) / 1.35);
    var wipeEnv = clamp((elapsed - 0.85) / 0.5, 0, 1) * clamp((5.30 - elapsed) / 0.45, 0, 1);
    wipeEnv = smooth(wipeEnv);
    var inspectEnv = smooth(clamp((elapsed - 5.35) / 0.35, 0, 1) * clamp((dur - 0.9 - elapsed) / 0.55, 0, 1));
    var variant = (c.variant === undefined ? 0 : c.variant) % 4;
    var phase = Math.min(elapsed, 5.30) - 0.85;
    var px = sign * 0.14, py = 1.36;
    if (variant === 0) { // horizontal strokes, slight arc
      px = sign * (0.05 + 0.20 * Math.sin(phase * 2.35));
      py = 1.33 + 0.048 * Math.sin(phase * 1.05);
    } else if (variant === 1) { // vertical strokes
      px = sign * (0.16 + 0.040 * Math.sin(phase * 1.25));
      py = 1.36 + 0.165 * Math.sin(phase * 2.15);
    } else if (variant === 2) { // circular polishing
      px = sign * (0.16 + 0.110 * Math.cos(phase * 2.0));
      py = 1.36 + 0.130 * Math.sin(phase * 2.0);
    } else { // gentle zig-zag / diagonal
      px = sign * (0.14 + 0.140 * Math.sin(phase * 2.65));
      py = 1.35 + 0.090 * Math.sin(phase * 5.2 + 0.4);
    }
    // keep within calibrated cylinder width/height and comfortable arm reach
    px = clamp(px, -0.34, 0.34);
    py = clamp(py, 1.18, 1.54);
    // body leans and shifts with wiping; looks at wiped area during inspection
    var lean = 0.07 * wipeEnv + 0.11 * inspectEnv;
    var knee = 0.055 * wipeEnv + 0.075 * inspectEnv;
    var roll = (px / Math.max(0.1, R)) * 0.42 + Math.sin(phase * 1.1) * 0.03 * wipeEnv;
    var lookX = px / Math.max(0.25, R);
    var headYaw = (lookX * 0.42 + (variant === 2 ? Math.sin(phase * 1.0) * 0.10 : 0.04 * Math.sin(phase * 0.85))) * wipeEnv +
      lookX * 0.62 * inspectEnv;
    var headPitch = clamp((1.42 - py) * 0.9, -0.08, 0.22) * wipeEnv + 0.07 * inspectEnv;
    var env = raise * (1 - lower);
    this._contactBody(lean * env, knee * env, headYaw, headPitch, roll, w);
    this.root.updateMatrixWorld(true);
    try { this._groundPose(); } catch (e) {}
    this.root.updateMatrixWorld(true);
    // surface point and radial normal following the calibrated cylinder curvature
    var zSurf = Math.sqrt(Math.max(0.05, R * R - px * px));
    var nSurf = new T3.Vector3(px / Math.max(0.05, R), 0, zSurf / Math.max(0.05, R)).normalize();
    var vDes = new T3.Vector3(0, 1, 0); // fingers upward, palm flat on cloth
    var surfacePoint = new T3.Vector3(px, py, zSurf);
    // wrist sits behind palm/cloth so cloth outer surface touches the disc without penetration
    var wipeWrist = surfacePoint.clone().addScaledVector(vDes, -0.076).addScaledVector(nSurf, -0.046);
    // inspect: pull hand slightly away and look at the cleaned area
    wipeWrist.addScaledVector(nSurf, -0.105 * inspectEnv);
    wipeWrist.y += 0.015 * inspectEnv;
    var rest = new T3.Vector3(sign * 0.22, 1.04, 0.11);
    var target = rest.clone().lerp(wipeWrist, raise).lerp(rest, lower);
    c.target = [Math.round(target.x * 1000) / 1000, Math.round(target.y * 1000) / 1000, Math.round(target.z * 1000) / 1000];
    this._solveArmToTarget(side, target, w, new T3.Vector3(sign * 0.58, -0.78, -0.28));
    // orient palm flat to curved surface; fingers naturally up; cloth held under fingers/palm
    this._orientHandBasis(side, vDes, nSurf, w);
    this._curlHand(side, vDes, nSurf, 0.14, 0.18, w);
    this.root.updateMatrixWorld(true);
    // cloth visible only during this active wipe interaction; hidden when lowered/ended
    var clothVisible = !!(c.active && w > 0.04 && elapsed > 0.35 && elapsed < dur - 0.12);
    this._updateCloth(side, nSurf, 0.0, scale, clothVisible);
    // penetration diagnostics: hand/finger bones and cloth against curved disc
    var maxZ = -Infinity;
    var names = ['b__' + side + '_Hand__', 'b__' + side + '_Index0__', 'b__' + side + '_Index1__', 'b__' + side + '_Index2__',
      'b__' + side + '_Mid0__', 'b__' + side + '_Mid1__', 'b__' + side + '_Mid2__', 'b__' + side + '_Ring2__',
      'b__' + side + '_Pinky2__', 'b__' + side + '_Thumb1__', 'b__' + side + '_Thumb2__'];
    var v = new T3.Vector3();
    for (var hi = 0; hi < names.length; hi++) {
      var hb = b[names[hi]]; if (!hb) continue; hb.getWorldPosition(v);
      var sx2 = Math.min(R * 0.94, Math.abs(v.x));
      var sz = Math.sqrt(Math.max(0.02, R * R - sx2 * sx2));
      maxZ = Math.max(maxZ, v.z - sz);
    }
    if (this.metrics.contactClothPenetration !== null && this.metrics.contactClothPenetration !== undefined) maxZ = Math.max(maxZ, this.metrics.contactClothPenetration);
    this.metrics.contactPenetration = Math.round(maxZ * 1000) / 1000;
    this.metrics.contactSurfaceR = Math.round(R * 1000) / 1000;
    this.metrics.contactWipeVariant = variant;
  };
  CylinderEngine.prototype._applyContactIK = function (now, dt) {
    var c = this.contact, b = this.bones;
    this.metrics.contactActive = !!(c.active || c.weight > 0.02);
    this.metrics.contactKind = c.kind || '';
    if (!c.active && c.weight <= 0.02) {
      this.metrics.contactWeight = 0; this.metrics.contactPenetration = null;
      this._hideCloth();
      if (this.contactPeek > 0.001) this.contactPeek = Math.max(0, this.contactPeek - dt * 2.5);
      return;
    }
    if (!b || !b['b__R_UpperArm__'] || !b['b__R_Forearm__'] || !b['b__R_Hand__']) return;
    if (this.manual && this.manual.paused && this.manual.pausedAt) now = this.manual.pausedAt;
    if (c.kind === 'knock') return this._applyDiscKnock(now, dt, c);
    if (c.kind === 'peek') return this._applyDiscPeek(now, dt, c);
    if (c.kind === 'wipe') return this._applyDiscWipe(now, dt, c);
    this._hideCloth();
    var T3 = root.THREE, side = c.side === 'L' ? 'L' : 'R', sign = side === 'L' ? 1 : -1;
    var upper = b['b__' + side + '_UpperArm__'], fore = b['b__' + side + '_Forearm__'], hand = b['b__' + side + '_Hand__'];
    if (!upper || !fore || !hand) return;
    var elapsed = c.active ? clamp(now - c.start, 0, c.dur) : c.dur;
    var rampIn = c.active ? clamp(elapsed / 0.35, 0, 1) : 0;
    var rampOut = c.active ? clamp((c.dur - elapsed) / 0.35, 0, 1) : 0;
    var targetW = c.active ? Math.min(rampIn, rampOut) : 0;
    c.weight += (targetW - c.weight) * (1 - Math.exp(-dt / 0.06));
    var w = clamp(c.weight, 0, 1);
    this.metrics.contactWeight = Math.round(w * 100) / 100;
    if (w <= 0.005) { if (!c.active) { c.kind = ''; this.metrics.contactActive = false; } return; }
    var scale = Number(this.calibration.avatar_scale) || 1;
    var R = c.surfaceR * scale;
    var t = elapsed;
    var x = sign * 0.15, y = 1.32, zSurf, wristZ, tap = 0;
    if (c.kind === 'peek') {
      // Curious look through the disc: hand shades the eyes, body leans slightly forward.
      x = sign * 0.115; y = 1.68; wristZ = 0.32;
    } else {
      if (c.kind === 'knock') {
        var cyc = (t * 1.55) % 1; tap = cyc < 0.55 ? Math.sin(Math.PI * cyc / 0.55) : 0;
        x = sign * 0.16; y = 1.34; zSurf = Math.sqrt(Math.max(0.05, R * R - x * x));
        wristZ = zSurf - 0.050 + 0.022 * tap;
      } else if (c.kind === 'wipe') {
        x = sign * (0.04 + 0.24 * Math.sin(t * 2.1));
        y = 1.30 + 0.03 * Math.sin(t * 1.6);
        zSurf = Math.sqrt(Math.max(0.05, R * R - x * x));
        wristZ = zSurf - 0.042;
      } else {
        x = sign * 0.15; y = 1.29 + 0.015 * Math.sin(t * 1.8);
        zSurf = Math.sqrt(Math.max(0.05, R * R - x * x));
        wristZ = zSurf - 0.042;
      }
    }
    var target = new T3.Vector3(x, y, wristZ);
    // Ensure target stays inside the fixed movement/contact bounds (no body penetration).
    c.target = [Math.round(target.x * 1000) / 1000, Math.round(target.y * 1000) / 1000, Math.round(target.z * 1000) / 1000];
    this.root.updateMatrixWorld(true);
    var upPos = new T3.Vector3(), foPos = new T3.Vector3(), haPos = new T3.Vector3();
    upper.getWorldPosition(upPos); fore.getWorldPosition(foPos); hand.getWorldPosition(haPos);
    var L1 = upPos.distanceTo(foPos), L2 = foPos.distanceTo(haPos);
    var toT = target.clone().sub(upPos), dist = toT.length();
    if (dist < 1e-4) return;
    var dir = toT.clone().multiplyScalar(1 / dist);
    var d = clamp(dist, Math.abs(L1 - L2) + 0.02, L1 + L2 - 0.012);
    var aim = upPos.clone().add(dir.clone().multiplyScalar(d));
    var d1 = (L1 * L1 - L2 * L2 + d * d) / (2 * d);
    var h = Math.sqrt(Math.max(0, L1 * L1 - d1 * d1));
    // elbow pole: down, slightly outwards and back
    var pole = new T3.Vector3(sign * 0.45, -0.85, -0.25);
    pole.sub(dir.clone().multiplyScalar(pole.dot(dir)));
    if (pole.lengthSq() < 1e-5) pole.set(sign * 0.4, -0.8, -0.2);
    pole.normalize();
    var elbow = upPos.clone().add(dir.clone().multiplyScalar(d1)).add(pole.multiplyScalar(h));
    function applyWorldDelta(bone, qDelta, weight) {
      if (!bone.parent) return;
      var pq = new T3.Quaternion(), pp = new T3.Vector3();
      bone.parent.getWorldQuaternion(pq); bone.parent.getWorldPosition(pp);
      var qUse = new T3.Quaternion(); qUse.slerpQuaternions(new T3.Quaternion(), qDelta, weight);
      var pqInv = pq.clone().invert();
      var deltaLocal = pqInv.multiply(qUse).multiply(pq);
      bone.quaternion.premultiply(deltaLocal);
      bone.updateMatrixWorld(true);
    }
    // upper arm
    var curDir = foPos.clone().sub(upPos).normalize();
    var desDir = elbow.clone().sub(upPos).normalize();
    var q1 = new T3.Quaternion().setFromUnitVectors(curDir, desDir);
    applyWorldDelta(upper, q1, w);
    // recompute forearm and align to target
    this.root.updateMatrixWorld(true);
    fore.getWorldPosition(foPos); hand.getWorldPosition(haPos);
    var cur2 = haPos.clone().sub(foPos).normalize();
    var des2 = target.clone().sub(foPos).normalize();
    var q2 = new T3.Quaternion().setFromUnitVectors(cur2, des2);
    applyWorldDelta(fore, q2, w);
    // Orient the hand anatomically: palm toward the cylinder surface with fingers up
    // (knock/wipe/place) or shading the brow (peek). Prevents cross-body/twisted wrists.
    this.root.updateMatrixWorld(true);
    try {
      var hIdx = b['b__' + side + '_Index0__'], hPink = b['b__' + side + '_Pinky0__'], hMid = b['b__' + side + '_Mid0__'], hMid2 = b['b__' + side + '_Mid2__'];
      if (hIdx && hPink && hMid) {
        var pW = new T3.Vector3(), pI = new T3.Vector3(), pP = new T3.Vector3(), pM = new T3.Vector3(), pM2 = new T3.Vector3();
        hand.getWorldPosition(pW); hIdx.getWorldPosition(pI); hPink.getWorldPosition(pP); hMid.getWorldPosition(pM);
        if (hMid2) hMid2.getWorldPosition(pM2); else pM2.copy(pM);
        var vCur = pM.clone().sub(pW);
        if (vCur.lengthSq() < 1e-6) vCur.copy(pM2).sub(pW);
        if (vCur.lengthSq() > 1e-8) {
          vCur.normalize();
          var uRaw = pI.clone().sub(pP);
          var uCur = uRaw.sub(vCur.clone().multiplyScalar(uRaw.dot(vCur)));
          if (uCur.lengthSq() > 1e-8) {
            uCur.normalize();
            var nCur = new T3.Vector3().crossVectors(uCur, vCur).normalize();
            // choose the palm side (faces medially in a relaxed arm)
            var medial = new T3.Vector3(-sign, 0, 0);
            if (nCur.dot(medial) < 0) { nCur.negate(); uCur.crossVectors(vCur, nCur).normalize(); }
            var vDes, nDes;
            if (c.kind === 'peek') {
              vDes = new T3.Vector3(-sign * 0.85, 0.22, 0.05).normalize();
              nDes = new T3.Vector3(0, -0.92, -0.38).normalize();
            } else {
              vDes = new T3.Vector3(sign * 0.07, 0.99, 0.09).normalize();
              nDes = new T3.Vector3(0, -0.04, 1.0).normalize();
            }
            nDes.addScaledVector(vDes, -nDes.dot(vDes));
            if (nDes.lengthSq() > 1e-8) {
              nDes.normalize();
              var uDes = new T3.Vector3().crossVectors(vDes, nDes).normalize();
              var mCur = new T3.Matrix4().makeBasis(uCur, vCur, nCur);
              var mDes = new T3.Matrix4().makeBasis(uDes, vDes, nDes);
              var qCur = new T3.Quaternion().setFromRotationMatrix(mCur);
              var qDes = new T3.Quaternion().setFromRotationMatrix(mDes);
              var qHand = qDes.multiply(qCur.clone().invert());
              applyWorldDelta(hand, qHand, w);
            }
          }
        }
      }
    } catch (e) {}
    this.root.updateMatrixWorld(true);
    // penetration metric: all hand/finger bones relative to the curved contact surface
    var maxZ = -Infinity, handBones = ['b__' + side + '_Hand__', 'b__' + side + '_Index2__', 'b__' + side + '_Mid2__', 'b__' + side + '_Ring2__', 'b__' + side + '_Pinky2__', 'b__' + side + '_Thumb2__'];
    var v = new T3.Vector3();
    for (var hi = 0; hi < handBones.length; hi++) {
      var hb = b[handBones[hi]]; if (!hb) continue;
      hb.getWorldPosition(v);
      var surfZ = Math.sqrt(Math.max(0.02, R * R - Math.min(R * 0.95, Math.abs(v.x)) * Math.min(R * 0.95, Math.abs(v.x))));
      if (c.kind === 'peek') { maxZ = Math.max(maxZ, 0); }
      else maxZ = Math.max(maxZ, v.z - surfZ);
    }
    this.metrics.contactPenetration = c.kind === 'peek' ? 0 : Math.round(maxZ * 1000) / 1000;
    this.metrics.contactSurfaceR = Math.round(R * 1000) / 1000;
    if (c.kind === 'peek') {
      this.contactPeek = w;
      // gentle forward lean while peeking through the disc
      var sp = b['b__Spine2__'], hd = b['b__Head__'];
      if (sp) { var qs = new T3.Quaternion().setFromAxisAngle(new T3.Vector3(1, 0, 0), 0.10 * w); sp.quaternion.premultiply(qs); }
      if (hd) { var qh = new T3.Quaternion().setFromAxisAngle(new T3.Vector3(1, 0, 0), 0.06 * w); hd.quaternion.premultiply(qh); }
      this.root.updateMatrixWorld(true);
    } else this.contactPeek = 0;
  };

  CylinderEngine.prototype._updateController = function (now, dt) {
    var c = this.spontaneous;
    // RESTING after configured inactivity while IDLE.
    if (c.enabled && this.state === 'IDLE' && now - this.lastInteraction > c.rest_after_s && this.override === null) {
      this.setConversationState('RESTING', { force: true });
    }
    if (this.state === 'REACTING' && now >= this.reactUntil) {
      this.setConversationState('IDLE', { force: true });
    }
    if (this.state === 'SPEAKING' && this.speaking && now >= this.speechGestureAt && !this.override) {
      this._playSpeechGesture(now);
    }
    // v84: intelligent activity controller (levels, schedule, postures, disc, private gating).
    this._updateActivity(now, dt);
    // Keep the base clip alive in long rest phases without repeating the same posture clip.
    if (this.modelReady && this.clipMap && Object.keys(this.clipMap).length) {
      if (!this.nextBaseChangeAt) this.nextBaseChangeAt = now + 10 + Math.random() * 8;
      if (now >= this.nextBaseChangeAt && (this.state === 'IDLE' || this.state === 'RESTING') && !this.activity.active && !this.override && !this.manual.active && !this.manual.returning && this.operatingMode === 'live') {
        this._changeBaseClip(now);
      }
    }
    // Optional rare spontaneous speech (not during manual mode).
    if (c.enabled && c.speech && this.operatingMode === 'live' && this.modelReady && this.state === 'IDLE' && !this.override && !this.manual.returning && this.options.onSpontaneousSpeech) {
      if (!this.nextSpeechAt) this.nextSpeechAt = now + Math.min(c.speech_min_gap_s, 180) + Math.random() * 40;
      if (now >= this.nextSpeechAt) {
        this.nextSpeechAt = now + c.speech_min_gap_s * (0.85 + Math.random() * 0.45);
        try { this.options.onSpontaneousSpeech(); } catch (e) {}
      }
    }
    // Emotion interpolation toward target (gradual natural transitions).
    var tgt = this._emotionTarget, cur = this._emotionCur;
    var k = 1 - Math.exp(-dt / 0.55);
    for (var i = 0; i < EMOTION_KEYS.length; i++) {
      var key = EMOTION_KEYS[i];
      cur[key] += ((Number(tgt[key]) || 0) - cur[key]) * k;
    }
  };
  CylinderEngine.prototype._spontaneousGesture = function (now) {
    var emo = this.emotion, pool;
    if (emo === 'muede') pool = ['stretch', 'hands_together', 'nod'];
    else if (emo === 'veraergert' || emo === 'genervt') pool = ['arms_crossed', 'expressive_4', 'shrug'];
    else if (emo === 'verlegen') pool = ['hands_together', 'expressive_1'];
    else if (emo === 'traurig') pool = ['hands_together', 'nod', 'expressive_1'];
    else if (emo === 'froehlich') pool = ['hands_hips', 'laugh', 'expressive_2'];
    else if (emo === 'nachdenklich') pool = ['arms_crossed', 'think', 'hands_together'];
    else if (emo === 'zuneigung') pool = ['hands_together', 'warm_wave', 'expressive_1'];
    else if (emo === 'aufmerksam' || emo === 'interessiert') pool = ['hands_hips', 'expressive_3', 'nod'];
    else pool = ['weight_shift', 'expressive_2', 'hands_hips', 'hands_together', 'stretch', 'nod', 'expressive_1', 'shrug'];
    pool = pool.filter(function (n) { return n !== this.lastGestureName && (!GESTURES[n] || !GESTURES[n].clip || !!this.clipMap[GESTURES[n].clip]); }, this);
    if (!pool.length) return;
    var pick = pool[Math.floor(Math.random() * pool.length)];
    if (pick === 'weight_shift') {
      if (this.clipMap && this.clipMap.weight_shift && !this.override) this._playBase('weight_shift', 1.1);
      this.lastGestureAt = now; this.lastGestureName = pick;
      return;
    }
    if (this.playGesture(pick, { spontaneous: true })) this.lastGestureAt = now;
  };
  CylinderEngine.prototype._forceMixerWrite = function () {
    // v87: three.js r128 PropertyMixer.apply() only writes when the accumulated value
    // differs from the previous slot.  We replace apply() once per binding with an
    // equivalent implementation that ALWAYS writes the accumulated value (including
    // constant/held tracks and rest fallbacks), without ever storing NaN in slots.
    var m = this.mixer, bs = m && m._bindings;
    if (!bs) return;
    for (var i = 0; i < bs.length; i++) {
      var bm = bs[i];
      if (!bm || bm._v87AlwaysApply) continue;
      bm._v87AlwaysApply = true;
      bm.apply = function (accuIndex) {
        var e = this.valueSize, b = this.buffer, idx = accuIndex * e + e;
        var r = this.cumulativeWeight, s = this.cumulativeWeightAdditive, a = this.binding;
        this.cumulativeWeight = 0; this.cumulativeWeightAdditive = 0;
        if (r < 1) { var orig = e * this._origIndex; this._mixBufferRegion(b, idx, orig, 1 - r, e); }
        if (s > 0) this._mixBufferRegionAdditive(b, idx, this._addIndex * e, 1, e);
        a.setValue(b, idx);
      };
    }
  };
  CylinderEngine.prototype._resetProceduralBones = function () {
    // v87: reset ALL bones/positions to the clean rest pose before the mixer update.
    // Partial clips (not all 185 bones tracked) and crossfades must never inherit stale
    // transforms from a previous clip; the always-write mixer re-applies every tracked
    // channel afterwards, untracked channels stay cleanly at rest.
    var b = this.bones, r = this.rest, rp = this.restPos;
    if (!b || !r) return;
    for (var n in r) {
      if (b[n] && r[n]) b[n].quaternion.copy(r[n]);
    }
    if (rp) {
      for (var pn in rp) {
        if (b[pn] && rp[pn]) b[pn].position.copy(rp[pn]);
      }
    }
  };
  CylinderEngine.prototype._sanitizePose = function () {
    // v87 safety: no NaN/Infinity bone or root transform may ever reach WebGL.
    var b = this.bones, r = this.rest, rp = this.restPos;
    if (!b || !r) return 0;
    var fixed = 0;
    for (var n in r) {
      var bn = b[n];
      if (!bn) continue;
      var q = bn.quaternion;
      if (!isFinite(q.x) || !isFinite(q.y) || !isFinite(q.z) || !isFinite(q.w)) {
        q.copy(r[n]); fixed++;
      }
      if (rp && rp[n]) {
        var p = bn.position;
        if (!isFinite(p.x) || !isFinite(p.y) || !isFinite(p.z)) {
          p.copy(rp[n]); fixed++;
        }
      }
    }
    if (this.root) {
      var pos = this.root.position, rot = this.root.rotation, sc = this.root.scale;
      if (!isFinite(pos.x) || !isFinite(pos.y) || !isFinite(pos.z)) { pos.set(this.stage.x || 0, 0, this.stage.z || 0); fixed++; }
      if (!isFinite(rot.x) || !isFinite(rot.y) || !isFinite(rot.z)) { rot.set(0, this.stage.yaw || 0, 0); fixed++; }
      if (!isFinite(sc.x) || !isFinite(sc.y) || !isFinite(sc.z) || sc.x <= 0) { var s = Number(this.calibration.avatar_scale) || 1; sc.set(s, s, s); fixed++; }
    }
    if (fixed) { this.metrics.poseSanitized = (this.metrics.poseSanitized || 0) + fixed; }
    return fixed;
  };
  CylinderEngine.prototype._applyProcedural = function (now, dt) {
    var T3 = root.THREE, b = this.bones, r = this.rest;
    if (!b || !r) return;
    var t = now - this.epoch;
    var expr = this._emotionCur;
    var st = this.state;
    var speaking = false;
    var jawOpen = 0;
    var q = this._tmpQ;
    var self = this;
    function premulLocal(name, ax, ay, az, ang) {
      var bone = b[name]; if (!bone || !r[name] || !ang) return;
      q.setFromAxisAngle(new T3.Vector3(ax, ay, az), ang);
      bone.quaternion.multiply(q);
    }
    function premulParent(name, ax, ay, az, ang) {
      var bone = b[name]; if (!bone || !r[name] || !ang) return;
      var axis = self._restAxisInParent(name, new T3.Vector3(ax, ay, az));
      q.setFromAxisAngle(axis, ang);
      bone.quaternion.premultiply(q);
    }
    function premulWorld(name, ax, ay, az, ang) {
      var bone = b[name]; if (!bone || !r[name] || !ang) return;
      var dq = new T3.Quaternion().setFromAxisAngle(new T3.Vector3(ax, ay, az), ang);
      bone.quaternion.premultiply(self._restGlobalDeltaInParent(name, dq));
    }
    // ---- Layer 2: micro blink schedule ----
    var bl = this.blink;
    bl.t += dt;
    if (bl.t >= bl.next) {
      bl.t = 0;
      bl.next = bl.doubleNext ? 5.5 : (2.1 + Math.random() * 3.1);
      bl.doubleNext = !bl.doubleNext;
      bl.count++;
      this.metrics.blinkCount = bl.count;
    }
    var bp = bl.t / 0.16;
    var blink = bp < 1 ? Math.sin(Math.PI * clamp(bp, 0, 1)) : 0;
    if (bl.doubleNext && bp >= 1.05 && bp < 1.75) blink = Math.sin(Math.PI * clamp((bp - 1.05) / 0.7, 0, 1));
    if (st === 'RESTING') blink = Math.max(blink, 0.35 + Math.sin(t * 0.35) * 0.12);
    bl.amt = blink;

    // ---- Gaze: state/emotion bias + irregular micro-saccades ----
    var g = this.gaze;
    if (now >= g.next) {
      g.next = now + 1.4 + Math.random() * 2.8;
      g.tx = (Math.random() * 2 - 1) * (st === 'THINKING' ? 0.24 : 0.12) + (Number(expr.gaze_x) || 0);
      g.ty = (Math.random() * 2 - 1) * (st === 'THINKING' ? 0.18 : 0.07) + (Number(expr.gaze_y) || 0);
      if (st === 'LISTENING' || st === 'ATTENTIVE' || st === 'SPEAKING') { g.tx *= 0.45; g.ty *= 0.45; }
    }
    var gk = 1 - Math.exp(-dt / 0.22);
    g.x += (g.tx - g.x) * gk;
    g.y += (g.ty - g.y) * gk;
    var gazeX = g.x + Math.sin(t * 0.31) * 0.012 + (this.pointerX || 0) * 0.04;
    var gazeY = g.y + Math.sin(t * 0.27 + 1.3) * 0.010 + (this.pointerY || 0) * 0.025;
    ['b__L_Eye__', 'b__R_Eye__'].forEach(function (n) {
      if (!b[n] || !r[n]) return;
      var ex = self._restAxisInParent(n, new T3.Vector3(1, 0, 0));
      var ey = self._restAxisInParent(n, new T3.Vector3(0, 0, 1));
      var dq = new T3.Quaternion().setFromAxisAngle(ey, gazeX).multiply(new T3.Quaternion().setFromAxisAngle(ex, gazeY));
      b[n].quaternion.premultiply(dq);
    });
    // ---- Layer 3 (emotion) + Layer 5 (speech): viseme-driven lips with bounded jaw ----
    // Target is sampled from the actually played audio timeline; smooth attack/release
    // gives co-articulation and a relaxed closed mouth during pauses.
    var speechTarget = this._debugMouth ? Object.assign({}, this._debugMouth, { active: true }) : mouthAt(this.segments, now);
    var ms = this._mouth;
    for (var mi = 0; mi < SHAPE_KEYS.length; mi++) {
      var mk = SHAPE_KEYS[mi];
      var curV = Number(ms[mk]) || 0;
      var tgtV = Number(speechTarget[mk]) || 0;
      var tau = mk === 'close' ? (tgtV > curV ? 0.018 : 0.045) : (tgtV < curV ? 0.068 : 0.028);
      ms[mk] = curV + (tgtV - curV) * (1 - Math.exp(-dt / tau));
    }
    ms.amp = Number(speechTarget.amp) || 0;
    var mouthActive = !!(speechTarget.active || Math.abs(ms.jaw) + Math.abs(ms.lower) + Math.abs(ms.close) > 0.02);
    var speakingMouth = mouthActive && !!(this.speaking || this.state === 'SPEAKING' || (this.speechUntil && now < this.speechUntil + 0.15));
    speaking = speakingMouth;
    jawOpen = clamp(Number(ms.jaw) || 0, 0, 1);
    var closeAmt = clamp(Number(ms.close) || 0, 0, 1);
    var openScale = 1 - closeAmt * 0.96;
    var energyLip = 0.92 + 0.08 * clamp(Number(ms.amp) || 0, 0, 1);
    var jawExpr = clamp(Number(expr.jaw_drop) || 0, 0, 0.6);
    var jawSpeech = 0.100 * clamp(Number(ms.jaw) || 0, 0, 1) * openScale;
    var jawExprAngle = jawExpr * (speakingMouth ? 0.055 : 0.16);
    var jawAngle = clamp(jawSpeech + jawExprAngle, 0, 0.125); // anatomical limit ~7.2 deg
    var lowerAngle = clamp(-0.185 * clamp(Number(ms.lower) || 0, 0, 1) * openScale + 0.050 * closeAmt - jawExpr * (speakingMouth ? 0.02 : 0.12), -0.22, 0.075);
    var upperAngle = clamp(0.095 * clamp(Number(ms.upper) || 0, 0, 1) * openScale - 0.045 * closeAmt + jawExpr * (speakingMouth ? 0.01 : 0.035), -0.07, 0.12);
    var upLipAngle = clamp((0.190 * (Number(ms.upperLip) || 0) * openScale * energyLip) - 0.075 * closeAmt, -0.12, 0.13);
    var loLipAngle = clamp((-0.190 * (Number(ms.lowerLip) || 0) * openScale * energyLip) + 0.075 * closeAmt, -0.13, 0.12);
    if (b['b__Jaw__'] && r['b__Jaw__'] && jawAngle) premulWorld('b__Jaw__', 1, 0, 0, -jawAngle);
    if (b['b__CAS_LowerMouthArea__'] && r['b__CAS_LowerMouthArea__'] && lowerAngle) premulWorld('b__CAS_LowerMouthArea__', 1, 0, 0, lowerAngle);
    if (b['b__CAS_UpperMouthArea__'] && r['b__CAS_UpperMouthArea__'] && upperAngle) premulWorld('b__CAS_UpperMouthArea__', 1, 0, 0, upperAngle);
    if (b['b__UpLip__'] && r['b__UpLip__'] && upLipAngle) premulWorld('b__UpLip__', 1, 0, 0, upLipAngle);
    if (b['b__LoLip__'] && r['b__LoLip__'] && loLipAngle) premulWorld('b__LoLip__', 1, 0, 0, loLipAngle);
    if (b['b__L_UpLip__'] && r['b__L_UpLip__'] && upLipAngle) premulWorld('b__L_UpLip__', 1, 0, 0, upLipAngle * 0.55);
    if (b['b__R_UpLip__'] && r['b__R_UpLip__'] && upLipAngle) premulWorld('b__R_UpLip__', 1, 0, 0, upLipAngle * 0.55);
    if (b['b__L_LoLip__'] && r['b__L_LoLip__'] && loLipAngle) premulWorld('b__L_LoLip__', 1, 0, 0, loLipAngle * 0.55);
    if (b['b__R_LoLip__'] && r['b__R_LoLip__'] && loLipAngle) premulWorld('b__R_LoLip__', 1, 0, 0, loLipAngle * 0.55);
    // Lip width/rounding: opposite rotations of the mouth corners around the vertical axis.
    var wideAmt = clamp(Number(ms.width) || 0, 0, 1);
    var roundAmt = clamp((Number(ms.round) || 0) + Math.max(0, -(Number(ms.width) || 0)) * 0.5, 0, 1);
    var cornerShape = 0.300 * wideAmt - 0.300 * roundAmt;
    if (cornerShape) {
      premulWorld('b__L_Mouth__', 0, 1, 0, -cornerShape);
      premulWorld('b__R_Mouth__', 0, 1, 0, cornerShape);
    }
    // Mouth-corner lift (expression) is added after shaping so emotions remain visible while speaking.
    // Mouth corners: smile/frown (expression layer).  L/R corner bones rotate vertically.
    var corner = clamp(Number(expr.smile) || 0, -0.3, 1) * 0.62 - clamp(Number(expr.frown) || 0, 0, 1) * 0.58;
    if (corner) {
      // Lift/lower both mouth corners symmetrically around the viewing axis.
      premulWorld('b__L_Mouth__', 0, 0, 1, corner);
      premulWorld('b__R_Mouth__', 0, 0, 1, -corner);
    }
    // Cheeks/squint: gentle lift on smile, squint on strong negative emotion.
    var cheek = clamp(Number(expr.cheek) || 0, 0, 1);
    var squint = cheek * 0.45 + clamp(Number(expr.brow_angry) || 0, 0, 1) * 0.42;
    if (cheek) {
      premulWorld('b__L_Cheek__', 0, 0, 1, cheek * 0.22);
      premulWorld('b__R_Cheek__', 0, 0, 1, -cheek * 0.22);
    }
    if (squint) {
      premulLocal('b__L_Squint__', 1, 0, 0, squint * 0.42);
      premulLocal('b__R_Squint__', 1, 0, 0, squint * 0.42);
    }
    // Brows: raise + sad inner raise + angry inner depression.
    var browUp = clamp(Number(expr.brow_up) || 0, 0, 1) + (speaking ? jawOpen * 0.08 : 0);
    var browSad = clamp(Number(expr.brow_sad) || 0, 0, 1);
    var browAngry = clamp(Number(expr.brow_angry) || 0, 0, 1);
    ['b__L_InBrow__', 'b__L_MidBrow__', 'b__L_OutBrow__', 'b__R_InBrow__', 'b__R_MidBrow__', 'b__R_OutBrow__'].forEach(function (n) {
      if (!b[n] || !r[n]) return;
      var isIn = n.indexOf('InBrow') >= 0;
      var ang = -browUp * 0.32 - browSad * 0.14 + browAngry * 0.16 + (isIn ? (-browSad * 0.38 + browAngry * 0.46) : 0);
      b[n].quaternion.multiply(new T3.Quaternion().setFromAxisAngle(new T3.Vector3(1, 0, 0), ang));
    });
    // Eyelids: blink + expression eye openness.
    var eyeOpen = clamp(Number(expr.eye_open) || 1, 0.4, 1.4);
    var closeBase = clamp(1 - eyeOpen, -0.4, 0.6);
    var lidUp = blink * 0.38 + closeBase * 0.36;
    var lidLo = -blink * 0.09 - Math.max(0, closeBase) * 0.10;
    ['b__L_UpLid__', 'b__R_UpLid__'].forEach(function (n) {
      if (b[n] && r[n]) b[n].quaternion.multiply(new T3.Quaternion().setFromAxisAngle(new T3.Vector3(1, 0, 0), lidUp));
    });
    ['b__L_LoLid__', 'b__R_LoLid__'].forEach(function (n) {
      if (b[n] && r[n]) b[n].quaternion.multiply(new T3.Quaternion().setFromAxisAngle(new T3.Vector3(1, 0, 0), lidLo));
    });

    // ---- Layer 1 (base) / Layer 2 (micro) / Layer 3 (emotion) / Layer 4 (gesture): additive body/head motion ----
    var energy = clamp(Number(expr.energy) || 0.5, 0.15, 1.1);
    var breath = Math.sin(t * (2 * Math.PI / 4.4));
    var breathAmt = (this.mixer && this.baseClip ? 0.012 : 0.035) * (0.75 + energy * 0.35) * (st === 'RESTING' ? 1.25 : 1);
    // chest/shoulder breathing (spine + clavicles)
    premulParent('b__Spine2__', 1, 0, 0, breath * breathAmt);
    premulParent('b__Spine1__', 1, 0, 0, breath * breathAmt * 0.45);
    premulParent('b__L_Clavicle__', 0, 0, 1, breath * breathAmt * 0.45);
    premulParent('b__R_Clavicle__', 0, 0, 1, -breath * breathAmt * 0.45);
    // weight sway (subtle pelvis/spine) — time-varying, never zero for long
    var swayPhase = t * 0.42;
    premulParent('b__Spine0__', 0, 0, 1, Math.sin(swayPhase) * 0.012 * energy);
    premulParent('b__Spine1__', 0, 0, 1, Math.sin(swayPhase + 0.4) * 0.008 * energy);
    // shoulders drop for sad/tired
    var drop = clamp(Number(expr.shoulder_drop) || 0, 0, 0.2);
    if (drop) {
      premulParent('b__L_Clavicle__', 0, 0, 1, -drop);
      premulParent('b__R_Clavicle__', 0, 0, 1, drop);
    }
    // head/neck micro + emotion pose
    var headYaw = Math.sin(t * 0.29 + 0.4) * (0.026 + energy * 0.016) + Math.sin(t * 0.83 + 1.7) * 0.007 + (this.pointerX || 0) * 0.07;
    var headPitch = Math.sin(t * 0.23 + 1.1) * 0.018 + (Number(expr.head_pitch) || 0) + (this.pointerY || 0) * -0.045;
    var headRoll = Math.sin(t * 0.17 + 2.0) * 0.017 + (Number(expr.head_tilt) || 0);
    // state head orientation
    if (st === 'LISTENING') { headRoll += 0.025; headPitch -= 0.01; }
    else if (st === 'THINKING') { headRoll += 0.04; headPitch -= 0.03; headYaw += 0.05; }
    else if (st === 'ATTENTIVE') { headPitch -= 0.02; }
    else if (st === 'RESTING') { headPitch += 0.035; }
    // procedural overlay (nod / shake / shrug)
    var ov = this.procOverlay;
    if (ov) {
      var p = (now - ov.start) / Math.max(0.1, ov.dur);
      if (p >= 1) {
        this.procOverlay = null;
      } else {
        var env = Math.sin(Math.PI * clamp(p, 0, 1)) * ov.amp;
        if (ov.type === 'nod') headPitch += Math.sin(p * Math.PI * 2) * 0.085 * env;
        else if (ov.type === 'shake') headYaw += Math.sin(p * Math.PI * 3) * 0.15 * env;
        else if (ov.type === 'shrug') {
          headRoll += 0.05 * env; headPitch -= 0.015 * env;
          premulParent('b__L_Clavicle__', 0, 0, 1, 0.10 * env);
          premulParent('b__R_Clavicle__', 0, 0, 1, -0.10 * env);
          premulLocal('b__L_InBrow__', 1, 0, 0, -0.12 * env);
          premulLocal('b__R_InBrow__', 1, 0, 0, -0.12 * env);
        }
      }
    }
    var hq = new T3.Quaternion().setFromEuler(new T3.Euler(headPitch, headYaw, headRoll, 'YXZ'));
    if (b['b__Head__'] && r['b__Head__']) {
      b['b__Head__'].quaternion.premultiply(this._restGlobalDeltaInParent('b__Head__', hq));
    }
    if (b['b__Neck__'] && r['b__Neck__']) {
      var nq = new T3.Quaternion().setFromEuler(new T3.Euler(headPitch * 0.32, headYaw * 0.32, headRoll * 0.32, 'YXZ'));
      b['b__Neck__'].quaternion.premultiply(this._restGlobalDeltaInParent('b__Neck__', nq));
    }
    this.metrics.blink = Math.round(blink * 100) / 100;
    this.metrics.breath = Math.round(breath * 1000) / 1000;
    this.metrics.mouth = [Math.round(clamp(ms.jaw, 0, 1) * 12 * 100) / 100, Math.round(clamp(ms.width, 0, 1) * 100) / 100, Math.round(clamp(ms.round, 0, 1) * 100) / 100];
    this.metrics.mouthState = { jaw: Math.round(ms.jaw * 1000) / 1000, lower: Math.round(ms.lower * 1000) / 1000, upper: Math.round(ms.upper * 1000) / 1000, upperLip: Math.round(ms.upperLip * 1000) / 1000, lowerLip: Math.round(ms.lowerLip * 1000) / 1000, width: Math.round(ms.width * 1000) / 1000, round: Math.round(ms.round * 1000) / 1000, close: Math.round(ms.close * 1000) / 1000, active: mouthActive };
    this.metrics.jawAngleDeg = Math.round(jawAngle * 180 / Math.PI * 10) / 10;
    this.metrics.lipClosure = Math.round(closeAmt * 100) / 100;
    this.metrics.speechMouthActive = speakingMouth;
    this.metrics.expression = this.emotion;
    // v86: natural relaxed standing base posture for all avatars (faded in only on
    // standing idle base clips; never overrides gestures, activities, manual clips or contact IK).
    this._applyNaturalIdle(now, dt);
  };
  CylinderEngine.prototype._applyNaturalIdle = function (now, dt) {
    var T3 = root.THREE, b = this.bones, r = this.rest;
    if (!b || !r) return;
    var base = this.baseClip || '';
    var idleBase = (base === 'stand' || base === 'breath' || base === 'relaxed' || base === 'weight_shift' || base === 'gaze' || base === 'stormi_idle_01');
    var standingIdle = this.posture === 'standing' && idleBase && !this.contact.active &&
      (!this.override || this.override.layer === 'base' || this.override.layer === 'idle');
    var target = standingIdle ? 1 : 0;
    if (this._idleW === undefined) this._idleW = target;
    var rate = target > this._idleW ? 1.6 : 4.5;
    this._idleW += (target - this._idleW) * (1 - Math.exp(-dt * rate));
    if (this._idleW < 0.01) return;
    var av = this.loadedAvatar || this.requestedAvatar || '';
    if (!this._idleParams || this._idleParams.avatar !== av) {
      var seed = 2166136261;
      for (var i = 0; i < av.length; i++) { seed ^= av.charCodeAt(i); seed = (seed * 16777619) >>> 0; }
      function rnd() { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; }
      var side = rnd() < 0.5 ? 1 : -1;
      this._idleParams = {
        avatar: av, side: side,
        hipRoll: (0.014 + rnd() * 0.007) * side,
        hipYaw: (0.014 + rnd() * 0.014) * (rnd() < 0.5 ? -1 : 1),
        spineRoll: -(0.008 + rnd() * 0.006) * side,
        spineLean: 0.010 + rnd() * 0.008,
        armInL: 0.036 + rnd() * 0.014, armInR: 0.036 + rnd() * 0.014,
        armFwdL: -(0.040 + rnd() * 0.030), armFwdR: -(0.035 + rnd() * 0.030),
        elbowL: -(0.13 + rnd() * 0.055), elbowR: -(0.17 + rnd() * 0.06),
        wristL: 0.025 + rnd() * 0.02, wristR: -(0.025 + rnd() * 0.02),
        clavDrop: 0.011 + rnd() * 0.007,
        headYaw: (rnd() * 2 - 1) * 0.055, headPitch: 0.010 + rnd() * 0.012, headRoll: (rnd() * 2 - 1) * 0.018,
        footOutL: 0.09 + rnd() * 0.035, footOutR: 0.09 + rnd() * 0.035,
        kneeL: 0.025 + rnd() * 0.018, kneeR: 0.025 + rnd() * 0.018,
        relaxLeg: side > 0 ? 'R' : 'L', relaxFwd: 0.035 + rnd() * 0.015, relaxKnee: 0.065 + rnd() * 0.03,
        fingerScale: 0.86 + rnd() * 0.24, thumbScale: 0.85 + rnd() * 0.3, phase: rnd() * 6.28
      };
    }
    var pr = this._idleParams, w = this._idleW, t = now - this.epoch;
    var micro = Math.sin(t * 0.45 + pr.phase), self = this;
    function R(name, ax, ay, az, ang) {
      var bone = b[name]; if (!bone || !r[name] || !ang) return;
      var axis = self._restAxisInParent(name, new T3.Vector3(ax, ay, az));
      bone.quaternion.premultiply(new T3.Quaternion().setFromAxisAngle(axis, ang * w));
    }
    R('b__L_Clavicle__', 0, 0, 1, -pr.clavDrop - micro * 0.002);
    R('b__R_Clavicle__', 0, 0, 1, pr.clavDrop * 0.92 + micro * 0.002);
    R('b__L_Clavicle__', 0, 1, 0, 0.018);
    R('b__R_Clavicle__', 0, 1, 0, -0.022);
    R('b__Spine0__', 1, 0, 0, pr.spineLean * 0.55);
    R('b__Spine1__', 1, 0, 0, pr.spineLean * 0.60);
    R('b__Spine2__', 1, 0, 0, pr.spineLean * 0.45);
    R('b__Spine0__', 0, 0, 1, pr.spineRoll * 0.45);
    R('b__Spine1__', 0, 0, 1, pr.spineRoll * 0.55);
    R('b__Spine2__', 0, 0, 1, pr.spineRoll * 0.40);
    R('b__L_UpperArm__', 0, 0, 1, -pr.armInL);
    R('b__R_UpperArm__', 0, 0, 1, pr.armInR * 0.90);
    R('b__L_UpperArm__', 1, 0, 0, pr.armFwdL + micro * 0.006);
    R('b__R_UpperArm__', 1, 0, 0, pr.armFwdR - micro * 0.006);
    R('b__L_Forearm__', 1, 0, 0, pr.elbowL + Math.sin(t * 0.37 + pr.phase) * 0.012);
    R('b__R_Forearm__', 1, 0, 0, pr.elbowR + Math.sin(t * 0.33 + pr.phase + 1.1) * 0.014);
    R('b__L_Hand__', 0, 0, 1, pr.wristL);
    R('b__R_Hand__', 0, 0, 1, pr.wristR);
    var fcfg = { Index: [0.05, 0.19, 0.24], Mid: [0.06, 0.23, 0.28], Ring: [0.08, 0.27, 0.32], Pinky: [0.09, 0.31, 0.36] };
    for (var si = 0; si < 2; si++) {
      var s = si ? 'R' : 'L', sgn = si ? 1 : -1;
      for (var fn in fcfg) {
        var arr = fcfg[fn], wob = Math.sin(t * 0.41 + pr.phase + arr[0] * 20) * 0.008;
        for (var fi = 0; fi < 3; fi++) R('b__' + s + '_' + fn + fi + '__', 0, 0, 1, sgn * (arr[fi] * pr.fingerScale + wob * (fi ? 1 : 0.4)));
      }
      R('b__' + s + '_Thumb0__', 0, 0, 1, -sgn * 0.10 * pr.thumbScale);
      R('b__' + s + '_Thumb1__', 0, 0, 1, sgn * 0.12 * pr.thumbScale);
      R('b__' + s + '_Thumb2__', 0, 0, 1, sgn * 0.14 * pr.thumbScale);
    }
    R('b__Pelvis__', 0, 0, 1, pr.hipRoll);
    R('b__Pelvis__', 0, 1, 0, pr.hipYaw);
    R('b__L_Thigh__', 0, 1, 0, pr.footOutL * 0.55);
    R('b__R_Thigh__', 0, 1, 0, -pr.footOutR * 0.55);
    R('b__L_Foot__', 0, 1, 0, pr.footOutL * 0.35);
    R('b__R_Foot__', 0, 1, 0, -pr.footOutR * 0.35);
    R('b__L_Calf__', 1, 0, 0, pr.kneeL);
    R('b__R_Calf__', 1, 0, 0, pr.kneeR);
    if (pr.relaxLeg === 'R') {
      R('b__R_Thigh__', 1, 0, 0, -pr.relaxFwd);
      R('b__R_Calf__', 1, 0, 0, pr.relaxKnee);
      R('b__R_Foot__', 1, 0, 0, -pr.relaxKnee * 0.62 + pr.relaxFwd * 0.55);
    } else {
      R('b__L_Thigh__', 1, 0, 0, -pr.relaxFwd);
      R('b__L_Calf__', 1, 0, 0, pr.relaxKnee);
      R('b__L_Foot__', 1, 0, 0, -pr.relaxKnee * 0.62 + pr.relaxFwd * 0.55);
    }
    R('b__Neck__', 0, 1, 0, pr.headYaw * 0.35);
    R('b__Head__', 0, 1, 0, pr.headYaw * 0.65);
    R('b__Head__', 1, 0, 0, pr.headPitch);
    R('b__Head__', 0, 0, 1, pr.headRoll);
  };
  CylinderEngine.prototype._groundPose = function () {
    if (!this.root || !this.bodyMesh || !this._groundIndices) return;
    var T3 = root.THREE;
    var body = this.bodyMesh, v = this._groundVec || (this._groundVec = new T3.Vector3());
    // Controlled stage transform: position within the calibrated movement area, yaw for turns.
    this.root.position.x = this.stage.x; this.root.position.z = this.stage.z;
    this.root.rotation.set(0, this.stage.yaw, 0);
    this.root.updateMatrixWorld(true);
    if (body.skeleton && body.skeleton.update) body.skeleton.update();
    var idx = this._groundIndices, minY = Infinity;
    for (var i = 0; i < idx.length; i++) {
      body.boneTransform(idx[i], v);
      v.applyMatrix4(body.matrixWorld);
      if (v.y < minY) minY = v.y;
    }
    if (!isFinite(minY)) {
      this._sanitizePose();
      this.root.position.y = 0;
      this.root.updateMatrixWorld(true);
      return;
    }
    var floor = 0;
    this.root.position.y += floor - minY;
    this.root.updateMatrixWorld(true);
    if (body.skeleton && body.skeleton.update) body.skeleton.update();
    // Recompute final foot contact for metrics (should be exactly floor).
    var minY2 = Infinity;
    for (var j = 0; j < idx.length; j++) {
      body.boneTransform(idx[j], v); v.applyMatrix4(body.matrixWorld);
      if (v.y < minY2) minY2 = v.y;
    }
    var lY = Infinity, rY = Infinity;
    if (this._footLeft && this._footLeft.length) {
      for (var fi = 0; fi < this._footLeft.length; fi++) {
        body.boneTransform(this._footLeft[fi], v); v.applyMatrix4(body.matrixWorld);
        if (v.y < lY) lY = v.y;
      }
    }
    if (this._footRight && this._footRight.length) {
      for (var ri = 0; ri < this._footRight.length; ri++) {
        body.boneTransform(this._footRight[ri], v); v.applyMatrix4(body.matrixWorld);
        if (v.y < rY) rY = v.y;
      }
    }
    var drift = Math.sqrt(this.stage.x * this.stage.x + this.stage.z * this.stage.z);
    this.metrics.footY = Math.round(minY2 * 10000) / 10000;
    this.metrics.footLeftY = isFinite(lY) ? Math.round(lY * 10000) / 10000 : null;
    this.metrics.footRightY = isFinite(rY) ? Math.round(rY * 10000) / 10000 : null;
    this.metrics.rootDrift = Math.round(drift * 10000) / 10000;
    // Any natural contact point (feet, knees, bottom, back, hand) grounds the body.
    this.metrics.feetGrounded = Math.abs(minY2) < 0.012;
    this.metrics.groundContact = this.posture;
    this.metrics.posture = this.posture;
    this.metrics.stageX = Math.round(this.stage.x * 1000) / 1000;
    this.metrics.stageZ = Math.round(this.stage.z * 1000) / 1000;
    this.metrics.stageYawDeg = Math.round(((this.stage.yaw * 180 / Math.PI) % 360) * 10) / 10;
    this.metrics.rootPos = [Math.round(this.root.position.x * 1000) / 1000, Math.round(this.root.position.y * 1000) / 1000, Math.round(this.root.position.z * 1000) / 1000];
  };
  CylinderEngine.prototype._trackMotion = function (now, dt) {
    // Head world position travel proves continuous live motion even without network/LLM.
    var head = this.bones && this.bones['b__Head__'];
    if (!head) return;
    var v = this._headMetric || (this._headMetric = new root.THREE.Vector3());
    head.getWorldPosition(v);
    var m = this.metrics;
    if (m.lastHeadPos && dt > 0) {
      var dx = v.x - m.lastHeadPos.x, dy = v.y - m.lastHeadPos.y, dz = v.z - m.lastHeadPos.z;
      m.headTravel += Math.sqrt(dx * dx + dy * dy + dz * dz);
      this._motionWindow = this._motionWindow || { t: now, travel: m.headTravel };
      var span = now - this._motionWindow.t;
      if (span >= 1.0) {
        m.motionPerSec = Math.round((m.headTravel - this._motionWindow.travel) / span * 10000) / 10000;
        this._motionWindow = { t: now, travel: m.headTravel };
      }
    }
    m.lastHeadPos = m.lastHeadPos || new root.THREE.Vector3();
    m.lastHeadPos.copy(v);
  };
  CylinderEngine.prototype.getMetrics = function () {
    var m = this.metrics;
    var out = {};
    for (var k in m) if (k !== 'frameTimes' && k !== 'lastHeadPos') out[k] = m[k];
    out.avatar = this.loadedAvatar;
    out.outfit = this.loadedOutfit;
    out.state = this.state;
    out.emotion = this.emotion;
    out.baseClip = this.baseClip;
    out.overrideClip = this.override ? this.override.name : '';
    out.overrideLayer = this.override ? this.override.layer : '';
    out.clips = Object.keys(this.clipMap || {}).length;
    out.animationsReady = this.animationsReady;
    out.modelReady = !!this.modelReady;
    out.modelLoading = this.modelLoading;
    out.mixerTime = this.mixer ? Math.round((this.mixer.time || 0) * 100) / 100 : 0;
    out.calibration = JSON.parse(JSON.stringify(this.calibration));
    out.spontaneous = JSON.parse(JSON.stringify(this.spontaneous));
    out.speechActive = !!(this.speaking || this.state === "SPEAKING");
    out.mode = this.operatingMode || 'live';
    out.manual = this.getManualState();
    out.disposedBitmaps = this._disposedBitmaps || 0;
    out.segments = this.segments.length;
    out.time = Math.round((this.now() - this.epoch) * 100) / 100;
    try {
      var info = this.renderer && this.renderer.info;
      if (info) {
        out.drawCalls = info.render.calls;
        out.triangles = info.render.triangles;
        out.geometries = info.memory.geometries;
        out.textures = info.memory.textures;
      }
    } catch (e) {}
    out.frameMsLast = Math.round((this._lastTickMs || 0) * 100) / 100;
    out.headWorld = null;
    if (this.bones && this.bones['b__Head__']) {
      var v = new root.THREE.Vector3();
      this.bones['b__Head__'].getWorldPosition(v);
      out.headWorld = [Math.round(v.x * 1000) / 1000, Math.round(v.y * 1000) / 1000, Math.round(v.z * 1000) / 1000];
    }
    return out;
  };
  // ====================================================================== v88 operating modes: Live vs Manual + playlists
  CylinderEngine.prototype._manualEntryInfo = function (entry) {
    if (!entry) return null;
    if (typeof entry === 'string') return { type: 'clip', clip: entry };
    if (entry.type === 'activity' || entry.id) return { type: 'activity', id: String(entry.id || entry.activity || ''), name: entry.name || '' };
    return { type: 'clip', clip: String(entry.clip || ''), name: entry.name || '' };
  };
  CylinderEngine.prototype._manualClipIsPrivate = function (clip) {
    var info = this.clipInfo && this.clipInfo[clip];
    if (info) return !!info.private;
    return /^private_/.test(String(clip || ''));
  };
  CylinderEngine.prototype._manualEntryIsPrivate = function (entry) {
    var e = this._manualEntryInfo(entry); if (!e) return false;
    if (e.type === 'activity') {
      if (!this._activityDefs) this._activityDefs = this._makeActivityDefs();
      var def = this._activityDefs.filter(function (d) { return d.id === e.id; })[0];
      return !!(def && def.private);
    }
    return this._manualClipIsPrivate(e.clip);
  };
  CylinderEngine.prototype._manualEntryAllowed = function (entry) {
    var e = this._manualEntryInfo(entry); if (!e) return false;
    var allowed = !!(this.privateMode && this.loadedOutfit === 'nude');
    if (e.type === 'activity') {
      if (!this._activityDefs) this._activityDefs = this._makeActivityDefs();
      var def = this._activityDefs.filter(function (d) { return d.id === e.id; })[0];
      if (!def) return false;
      if (def.private && !allowed) return false;
      return true;
    }
    if (!e.clip) return false;
    // Private/outfit permissions are valid even while the model/clips are still loading.
    // Whether a clip really exists is verified when playback starts (or when the catalog is ready).
    if (this._manualClipIsPrivate(e.clip) && !allowed) return false;
    if (this.clipInfo && Object.keys(this.clipInfo).length) {
      var info = this.clipInfo[e.clip];
      if (!info) return false;
    }
    return true;
  };
  CylinderEngine.prototype._manualEntryKey = function (entry) {
    var e = this._manualEntryInfo(entry); if (!e) return '';
    return e.type === 'activity' ? ('activity:' + e.id) : ('clip:' + e.clip);
  };
  CylinderEngine.prototype._manualReady = function () {
    return !!(this.modelReady && this.clipInfo && Object.keys(this.clipInfo).length &&
      this.clipMap && Object.keys(this.clipMap).length && this.mixer);
  };
  CylinderEngine.prototype._manualNormalizeEntries = function (entries) {
    var out = [], seen = {}, self = this;
    (entries || []).forEach(function (en) {
      var e = self._manualEntryInfo(en); if (!e) return;
      var item;
      if (e.type === 'activity') item = { type: 'activity', id: e.id, name: e.name || e.id };
      else if (e.clip) item = { type: 'clip', clip: e.clip, name: e.name || ((self.clipInfo && self.clipInfo[e.clip] && self.clipInfo[e.clip].name) || e.clip) };
      if (!item) return;
      var key = self._manualEntryKey(item);
      if (!key || seen[key]) return;
      seen[key] = 1; out.push(item);
    });
    return out;
  };
  CylinderEngine.prototype._filterManualQueue = function () {
    var self = this, changed = false;
    var cur = this.manual.currentEntry;
    var filtered = [], newIndex = -1;
    (this.manual.entries || []).forEach(function (en, i) {
      if (self._manualEntryAllowed(en)) {
        if (i === self.manual.index) newIndex = filtered.length;
        filtered.push(en);
      } else changed = true;
    });
    if (changed) {
      this.manual.entries = filtered;
      if (newIndex >= 0) this.manual.index = newIndex;
      else if (this.manual.index >= filtered.length) this.manual.index = filtered.length - 1;
      if (cur && !this._manualEntryAllowed(cur)) this.manual.index = Math.max(-1, newIndex - 1);
    }
    return changed;
  };
  CylinderEngine.prototype._ensureCalmBase = function (fade) {
    if (!this.mixer || !this.clipMap || !Object.keys(this.clipMap).length) return;
    var info = this.clipInfo && this.clipInfo[this.baseClip];
    if (this.baseAction && info && info.group === 'base_stand') return;
    var name = this.clipMap.breath ? 'breath' : (this.clipMap.relaxed ? 'relaxed' : (this.clipMap.stand ? 'stand' : ''));
    if (name) this._playBase(name, fade === undefined ? 0.75 : fade);
  };
  CylinderEngine.prototype._manualCancelLive = function (now) {
    if (this.activity.active || this.activity.manualMode) this._manualCancelActivity(now, true);
    this.activity.active = false; this.activity.seq = []; this.activity.phase = 0; this.activity.manualMode = false; this.activity.privateActive = false; this.activity.def = null;
    this.activity.nextAt = Infinity;
    this._endContact();
    this.contactPeek = 0;
    this.procOverlay = null;
    this.manual.returning = null;
  };
  CylinderEngine.prototype._manualPlay = function (payload, now) {
    payload = payload || {};
    now = now || this.now();
    var entries = payload.entries !== undefined ? payload.entries : (payload.clip ? [{ type: 'clip', clip: payload.clip, name: payload.name }] : (payload.activity ? [{ type: 'activity', id: payload.activity, name: payload.name }] : null));
    if (entries !== null) this.manual.entries = this._manualNormalizeEntries(entries);
    if (payload.loopAll !== undefined) this.manual.loopAll = !!payload.loopAll;
    if (payload.loopClip !== undefined) this.manual.loopClip = !!payload.loopClip;
    var idx = Number.isFinite(Number(payload.index)) ? Math.max(0, Math.min(Math.max(0, this.manual.entries.length - 1), Math.floor(Number(payload.index)))) : 0;
    this.manual.index = idx;
    this.operatingMode = 'manual';
    this.manual.lastError = '';
    this._manualCancelLive(now);
    if (!this.baseAction) this._ensureCalmBase(0.6);
    // Keep the current valid body posture as crossfade source (no forced standing reset).
    if (!this._manualReady()) {
      // Model/clips still loading: keep the explicit request pending and start as soon
      // as the clip map is ready. Never silently drop the command or report running.
      this.manual.pendingPayload = { entries: this.manual.entries.slice(), index: idx, loopAll: this.manual.loopAll, loopClip: this.manual.loopClip };
      this.manual.pending = true; this.manual.pendingSince = now;
      this.manual.active = false; this.manual.playing = false; this.manual.paused = false; this.manual.pausedByConv = false; this.manual.pausedAt = 0;
      this.manual.transition = null; this.manual.current = null; this.manual.currentEntry = null; this.manual.currentClip = ''; this.manual.currentLabel = '';
      this._updateManualMetrics(now);
      return true;
    }
    this.manual.pending = false; this.manual.pendingPayload = null;
    if (!this.manual.entries.length) {
      this.manual.active = false; this.manual.playing = false; this.manual.paused = false;
      this._updateManualMetrics(now);
      return false;
    }
    this.manual.active = true; this.manual.playing = true; this.manual.paused = false; this.manual.pausedByConv = false; this.manual.pausedAt = 0;
    this.manual.returning = null;
    this.manual.transition = null;
    this._manualStartIndex(idx, now);
    this._updateManualMetrics(now);
    return true;
  };
  CylinderEngine.prototype._manualOnClipsReady = function () {
    if (this.operatingMode !== 'manual') return;
    var now = this.now();
    if (this.manual.pendingPayload) {
      var p = this.manual.pendingPayload;
      this.manual.pendingPayload = null; this.manual.pending = false;
      this._manualPlay(p, now);
      return;
    }
    if (this.manual.active && this.manual.currentEntry) this._manualStartIndex(this.manual.index, now);
  };
  CylinderEngine.prototype._manualPostureOfClip = function (clip) {
    var info = this.clipInfo && this.clipInfo[clip];
    if (!info) return 'standing';
    var p = String(info.posture || 'stehend');
    if (p === 'sitzend') return 'sitting';
    if (p === 'liegend') return 'lying';
    if (p === 'kniend') return 'kneeling';
    return 'standing';
  };
  CylinderEngine.prototype._manualFloor = function (p) { return p === 'sitting' || p === 'lying' || p === 'kneeling'; };
  CylinderEngine.prototype._manualRisePhases = function (fromPosture) {
    var phases = [];
    if (fromPosture === 'lying') phases.push({ clip: 'a2_knien_02', offset: 0, dur: 1.5, fade: 1.0, posture: 'kneeling' });
    phases.push({ clip: 'a2_knien_01', offset: 10.3, dur: 3.6, fade: 0.95, posture: 'kneeling' });
    return phases;
  };
  CylinderEngine.prototype._manualTransitionPhases = function (cur, target) {
    var floorP = this._manualFloor;
    if (!this.clipMap || !this.clipMap.a2_knien_01) return [];
    if (cur === 'standing' && floorP(target)) {
      // Original archive clip: lower from standing to kneeling (pelvis -0.46 m at ~5.5 s).
      return [{ clip: 'a2_knien_01', offset: 2.9, dur: 3.15, fade: 1.0, posture: 'kneeling' }];
    }
    if (floorP(cur) && target === 'standing') {
      var phases = [];
      if (cur === 'lying') phases.push({ clip: 'a2_knien_02', offset: 0, dur: 1.5, fade: 1.0, posture: 'kneeling' });
      // Original archive clip: rise from kneeling back to standing (11.1 s -> 13.0 s).
      phases.push({ clip: 'a2_knien_01', offset: 10.3, dur: 3.6, fade: 0.95, posture: 'kneeling' });
      return phases;
    }
    // Sitting <-> lying: bridge over the reclining relaxation clip whose pose blends
    // monotonically from floor-sitting into lying (no upward bump, floor contact kept).
    if (this.clipMap.a2lie_aufwachen_05) {
      if (cur === 'sitting' && target === 'lying') {
        if (this.manual.currentClip === 'a2lie_aufwachen_05') return [];
        return [{ clip: 'a2lie_aufwachen_05', offset: 0, dur: 1.35, fade: 1.35, posture: 'sitting' }];
      }
      if (cur === 'lying' && target === 'sitting') {
        if (this.manual.currentClip === 'a2lie_aufwachen_05') return [];
        return [{ clip: 'a2lie_aufwachen_05', offset: 0, dur: 0.9, fade: 1.0, posture: 'lying' }];
      }
    }
    return [];
  };
  CylinderEngine.prototype._manualStartActivityEntry = function (entry, now) {
    var m = this.manual, e = this._manualEntryInfo(entry);
    if (!e) return false;
    if (!this._activityDefs) this._activityDefs = this._makeActivityDefs();
    var def = this._activityDefs.filter(function (d) { return d.id === e.id; })[0];
    if (!def) { m.lastError = 'Aktivität nicht verfügbar: ' + e.id; return false; }
    if (this.activity.active || this.activity.manualMode) this._manualCancelActivity(now, true);
    this._endContact();
    m.currentEntry = entry; m.transition = null; m.returning = null;
    m.current = { type: 'activity', id: def.id, start: now, dur: Infinity };
    m.currentClip = def.id; m.currentLabel = e.name || def.name || def.id; m.playing = true; m.paused = false; m.lastError = '';
    this._startActivity(def, now);
    this._updateManualMetrics(now);
    return true;
  };
  CylinderEngine.prototype._manualBeginReturn = function (now, returnToLive) {
    var m = this.manual, from = this.posture;
    if (!this._manualFloor(from) || !this.clipMap || !this.clipMap.a2_knien_01) return false;
    var phases = this._manualRisePhases(from);
    if (!phases.length) return false;
    m.returning = { phases: phases, phase: 0, phaseStart: now, returnToLive: !!returnToLive };
    m.current = { type: 'return', clip: phases[0].clip, start: now, dur: phases[0].dur };
    m.currentClip = phases[0].clip; m.currentLabel = 'Aufstehen'; m.currentEntry = null; m.transition = null;
    this._playOverride(phases[0].clip, { layer: 'manual_transition', fadeIn: phases[0].fade || 0.95, max: phases[0].dur, loop: false, rootMotion: false, offset: phases[0].offset || 0 });
    return true;
  };
  CylinderEngine.prototype._manualUpdateReturn = function (now) {
    var m = this.manual, r = m.returning;
    if (!r) return false;
    var ph = r.phases[r.phase];
    if (now - r.phaseStart >= ph.dur) {
      r.phase++;
      if (r.phase >= r.phases.length) return this._manualFinishReturn(now);
      r.phaseStart = now;
      var np = r.phases[r.phase];
      this._setPosture(np.posture);
      m.current = { type: 'return', clip: np.clip, start: now, dur: np.dur };
      m.currentClip = np.clip; m.currentLabel = 'Aufstehen';
      this._playOverride(np.clip, { layer: 'manual_transition', fadeIn: np.fade || 0.95, max: np.dur, loop: false, rootMotion: false, offset: np.offset || 0 });
    }
    return true;
  };
  CylinderEngine.prototype._manualFinishReturn = function (now) {
    var m = this.manual, r = m.returning, toLive = !!(r && r.returnToLive);
    m.returning = null;
    if (this.override && (this.override.layer === 'manual' || this.override.layer === 'manual_transition' || this.override.layer === 'activity')) this._endOverride(0.75);
    this._ensureCalmBase(0.55);
    this.posture = 'standing';
    if (Math.abs(this.stage.x) > 0.01 || Math.abs(this.stage.z) > 0.01 || Math.abs(this._normYaw(this.stage.yaw)) > 0.02) {
      this._moveStage({ dx: 0, dz: 0, dur: 0.9, front: true });
    }
    m.current = null; m.currentClip = ''; m.currentLabel = ''; m.transition = null;
    m.elapsed = 0; m.duration = 0; m.progress = 0;
    if (toLive) {
      this.activity.nextAt = now + 0.35 + Math.random() * 0.45;
      this.nextBaseChangeAt = now + 8 + Math.random() * 6;
      this.nextGestureAt = now + 6 + Math.random() * 6;
      this._pendingBase = '';
    }
    this._updateManualMetrics(now);
    return false;
  };
  CylinderEngine.prototype._manualStartIndex = function (index, now) {
    now = now || this.now();
    var m = this.manual;
    if (this.operatingMode !== 'manual') return false;
    if (!this._manualReady()) {
      m.index = Number.isFinite(Number(index)) ? Math.max(0, Math.floor(Number(index))) : 0;
      m.pendingPayload = { entries: m.entries.slice(), index: m.index, loopAll: m.loopAll, loopClip: m.loopClip };
      m.pending = true; m.pendingSince = now; m.active = false; m.playing = false; m.paused = false;
      this._updateManualMetrics(now); return true;
    }
    if (!m.entries.length) { this._manualStop(now, { auto: true }); return false; }
    var idx = Number.isFinite(Number(index)) ? Math.floor(Number(index)) : 0;
    var guard = 0, maxGuard = Math.max(4, m.entries.length * 2 + 2);
    while (guard++ < maxGuard) {
      if (idx < 0 || idx >= m.entries.length) {
        if (m.loopAll) idx = ((idx % m.entries.length) + m.entries.length) % m.entries.length;
        else { this._manualStop(now, { auto: true }); return false; }
      }
      var entry = m.entries[idx];
      if (!this._manualEntryAllowed(entry)) {
        this._filterManualQueue();
        if (!m.entries.length) { this._manualStop(now, { auto: true }); return false; }
        idx = Math.max(0, Math.min(m.entries.length - 1, idx));
        continue;
      }
      var e = this._manualEntryInfo(entry);
      if (e.type === 'activity') {
        if (!this._activityDefs) this._activityDefs = this._makeActivityDefs();
        var def = this._activityDefs.filter(function (d) { return d.id === e.id; })[0];
        if (!def) { m.lastError = 'Aktivität nicht verfügbar: ' + e.id; idx++; continue; }
        m.index = idx;
        if (this._manualFloor(this.posture) && def.group === 'disc') {
          var risePhases = this._manualRisePhases(this.posture);
          if (risePhases.length) {
            if (this.activity.active || this.activity.manualMode) this._manualCancelActivity(now, true);
            this._endContact();
            m.returning = null; m.currentEntry = entry;
            m.transition = { phases: risePhases, phase: 0, phaseStart: now, targetEntry: entry, targetPosture: 'standing', targetActivity: true };
            m.current = { type: 'transition', clip: risePhases[0].clip, start: now, dur: risePhases[0].dur };
            m.currentClip = risePhases[0].clip; m.currentLabel = 'Übergang'; m.playing = true; m.paused = false; m.lastError = '';
            this._setPosture(risePhases[0].posture);
            this._playOverride(risePhases[0].clip, { layer: 'manual_transition', fadeIn: risePhases[0].fade || 0.95, max: risePhases[0].dur, loop: false, rootMotion: false, offset: risePhases[0].offset || 0 });
            this._updateManualMetrics(now);
            return true;
          }
        }
        return this._manualStartActivityEntry(entry, now);
      }
      var info = this.clipInfo && this.clipInfo[e.clip];
      if (!info || !this.clipMap || !this.clipMap[e.clip]) {
        m.lastError = 'Clip nicht verfügbar: ' + e.clip;
        if (m.entries.length <= 1) { this._manualStop(now, { auto: true }); return false; }
        idx++;
        if (idx >= m.entries.length) { if (m.loopAll) idx = 0; else { this._manualStop(now, { auto: true }); return false; } }
        continue;
      }
      m.index = idx; m.currentEntry = entry; m.transition = null; m.lastError = '';
      var targetPosture = this._manualPostureOfClip(e.clip);
      var curPosture = this.posture;
      var needsTrans = false;
      if (curPosture !== targetPosture) {
        if ((curPosture === 'standing' && this._manualFloor(targetPosture)) ||
            (this._manualFloor(curPosture) && targetPosture === 'standing')) needsTrans = true;
        else if ((curPosture === 'sitting' && targetPosture === 'lying') ||
                 (curPosture === 'lying' && targetPosture === 'sitting')) {
          needsTrans = this._manualTransitionPhases(curPosture, targetPosture).length > 0;
        }
      }
      if (this.activity.active || this.activity.manualMode) this._manualCancelActivity(now, true);
      // Preserve the last valid posture as crossfade source: no detour through the base pose.
      // Standing->standing and sitting/lying->same posture crossfade directly without a
      // transition clip or central return; sitting<->lying keep floor contact (no stand-up).
      if (!needsTrans) {
        if (curPosture === targetPosture) {
          this.manual.transitionFade = targetPosture === 'lying' ? 1.0 : (targetPosture === 'sitting' || targetPosture === 'kneeling' ? 0.9 : 0.7);
        } else {
          this.manual.transitionFade = (targetPosture === 'lying' || curPosture === 'lying') ? 1.35 : 1.0;
        }
      } else {
        this.manual.transitionFade = 0;
      }
      if (needsTrans) this._manualBeginTransition(entry, targetPosture, now);
      else this._manualStartClip(entry, now);
      this._updateManualMetrics(now);
      return true;
    }
    this.manual.lastError = 'Keine gültige Animation in der Wiedergabeliste.';
    this._manualStop(now, { auto: true });
    return false;
  };
  CylinderEngine.prototype._manualStartClip = function (entry, now) {
    var e = this._manualEntryInfo(entry); if (!e || !e.clip) { this._manualStop(now, { auto: true }); return false; }
    var info = this.clipInfo && this.clipInfo[e.clip];
    if (!info || !this.clipMap || !this.clipMap[e.clip]) { this.manual.lastError = 'Clip nicht verfügbar: ' + e.clip; this._manualStop(now, { auto: true }); return false; }
    this._setPosture(this._manualPostureOfClip(e.clip));
    var isStatic = !!info.static_pose || (Number(info.duration) || 0) < 0.5;
    var hold = Number(info.hold_s) || (isStatic ? 3.0 : 0);
    var repeat = !!this.manual.loopClip;
    var dur = repeat ? Infinity : (isStatic ? hold : Math.max(0.4, Number(info.duration) || 3.0));
    var loop = repeat || isStatic;
    this._endContact();
    if (this.activity.active || this.activity.manualMode) this._manualCancelActivity(now, true);
    this._playOverride(e.clip, { layer: 'manual', fadeIn: this.manual.transitionFade || 0.85, max: repeat ? 1e9 : Math.max(0.4, dur), loop: loop, rootMotion: false });
    this.manual.transitionFade = 0;
    this.manual.transition = null;
    this.manual.current = { type: 'clip', clip: e.clip, start: now, dur: dur, hold: hold, isStatic: isStatic, loop: loop };
    this.manual.currentClip = e.clip; this.manual.currentLabel = info.name || e.clip;
    this.manual.playing = true; this.manual.paused = false; this.manual.pausedAt = 0;
    this._pushRecentClip(e.clip);
    this._updateManualMetrics(now);
    return true;
  };
  CylinderEngine.prototype._manualBeginTransition = function (entry, targetPosture, now) {
    var cur = this.posture;
    var phases = this._manualTransitionPhases(cur, targetPosture);
    if (!phases.length) {
      this.manual.transitionFade = (targetPosture === 'lying' || cur === 'lying') ? 1.35 : 0.95;
      this._manualStartClip(entry, now); return;
    }
    this._endContact();
    if (this.activity.active || this.activity.manualMode) this._manualCancelActivity(now, true);
    this.manual.returning = null;
    this.manual.transition = { phases: phases, phase: 0, phaseStart: now, targetEntry: entry, targetPosture: targetPosture };
    this.manual.current = { type: 'transition', clip: phases[0].clip, start: now, dur: phases[0].dur };
    this.manual.currentClip = phases[0].clip; this.manual.currentLabel = 'Übergang'; this.manual.playing = true; this.manual.paused = false;
    this._setPosture(phases[0].posture);
    this._playOverride(phases[0].clip, { layer: 'manual_transition', fadeIn: phases[0].fade || 0.95, max: phases[0].dur, loop: false, rootMotion: false, offset: phases[0].offset || 0 });
  };
  CylinderEngine.prototype._manualAdvance = function (now) {
    now = now || this.now();
    var m = this.manual;
    if (!m.active) return false;
    if (m.loopClip && m.entries.length) return this._manualStartIndex(m.index, now);
    var next = m.index + 1;
    if (next >= m.entries.length) {
      if (m.loopAll) next = 0;
      else { this._manualStop(now, { auto: true }); return false; }
    }
    return this._manualStartIndex(next, now);
  };
  CylinderEngine.prototype._manualPrev = function (now) {
    now = now || this.now();
    var m = this.manual;
    if (!m.active || !m.entries.length) return false;
    var prev = m.index - 1;
    if (prev < 0) prev = m.loopAll ? m.entries.length - 1 : 0;
    return this._manualStartIndex(prev, now);
  };
  CylinderEngine.prototype._manualPause = function (fromConv, now, trigger) {
    now = now || this.now();
    var m = this.manual;
    if (!m.active || !m.playing || m.paused) return false;
    var trig = trigger || (fromConv ? 'conversation' : 'user');
    m.paused = true; m.pausedAt = now;
    m.lastPauseTrigger = trig; m.pauseCount = (m.pauseCount || 0) + 1;
    if (!m.pauseLog) m.pauseLog = [];
    m.pauseLog.push({ at: Math.round(now * 100) / 100, trigger: trig, state: this.state, clip: m.currentClip || '', index: m.index });
    if (m.pauseLog.length > 20) m.pauseLog.shift();
    this.metrics.manualPauseTrigger = trig;
    if (this.override && (this.override.layer === 'manual' || this.override.layer === 'manual_transition' || this.override.layer === 'activity')) {
      try { this.override.action.paused = true; } catch (e) {}
    }
    this._updateManualMetrics(now);
    return true;
  };
  CylinderEngine.prototype._manualResume = function (fromConv, now) {
    now = now || this.now();
    var m = this.manual;
    if (!m.active || !m.paused) return false;
    var dt = m.pausedAt ? Math.max(0, now - m.pausedAt) : 0;
    m.paused = false; m.pausedAt = 0; m.pausedByConv = false; m.pausedByConvAt = 0;
    if (this.override) {
      try { this.override.action.paused = false; } catch (e) {}
      if (this.activity.manualMode || m.transition || (m.current && m.current.type === 'activity')) {
        if (isFinite(this.override.start)) this.override.start += dt;
        if (isFinite(this.override.until)) this.override.until += dt;
        if (isFinite(this.override.grace)) this.override.grace += dt;
      }
    }
    if (this.activity.manualMode) {
      if (isFinite(this.activity.phaseStart)) this.activity.phaseStart += dt;
      if (this.contact && this.contact.active && isFinite(this.contact.start)) this.contact.start += dt;
    }
    if (m.transition) m.transition.phaseStart += dt;
    else if (m.current && (m.current.type === 'clip' || m.current.type === 'activity')) m.current.start += dt;
    this._updateManualMetrics(now);
    return true;
  };
  CylinderEngine.prototype._manualCancelActivity = function (now, keepOverride) {
    var a = this.activity;
    this._endContact();
    if (!keepOverride && this.override && this.override.layer === 'activity') this._endOverride(0.45);
    a.active = false; a.seq = []; a.phase = 0; a.privateActive = false; a.def = null; a.manualMode = false;
    this.metrics.activityId = ''; this.metrics.activityGroup = ''; this.metrics.activityPhase = 0;
  };
  CylinderEngine.prototype._manualStop = function (now, opts) {
    // Stopp beendet die Wiedergabe, bleibt aber im Betriebsmodus "Manuell" mit
    // natürlicher Ruhehaltung. Erst "Zurück zu Live" aktiviert die Automatik wieder.
    now = now || this.now(); opts = opts || {};
    var m = this.manual;
    if (!m) return false;
    var wasActive = !!(m.active || m.pending);
    var wasManualActivity = this.activity.manualMode || this.activity.active;
    var fromFloor = this._manualFloor(this.posture);
    if (wasManualActivity) this._manualCancelActivity(now, true);
    this._endContact(); this.contactPeek = 0;
    if (fromFloor && this._manualBeginReturn(now, false)) {
      // Playback stops immediately, but the body returns via the archive rise transition
      // instead of snapping from floor posture to standing base.
      m.active = false; m.playing = false; m.paused = false; m.pausedByConv = false; m.pausedAt = 0;
      m.pending = false; m.pendingPayload = null; m.pendingSince = 0;
      m.currentEntry = null; m.elapsed = 0; m.duration = 0; m.progress = 0;
      this._updateManualMetrics(now);
      return wasActive;
    }
    this._ensureCalmBase(0.6);
    if (this.override && (this.override.layer === 'manual' || this.override.layer === 'manual_transition' || this.override.layer === 'activity')) this._endOverride(0.75);
    this.posture = 'standing';
    if (opts.returnToCenter || Math.abs(this.stage.x) > 0.01 || Math.abs(this.stage.z) > 0.01 || Math.abs(this._normYaw(this.stage.yaw)) > 0.02) {
      this._moveStage({ dx: 0, dz: 0, dur: 0.9, front: true });
    }
    m.active = false; m.playing = false; m.paused = false; m.pausedByConv = false; m.pausedAt = 0;
    m.transition = null; m.current = null; m.currentEntry = null; m.currentClip = ''; m.currentLabel = '';
    m.pending = false; m.pendingPayload = null; m.pendingSince = 0;
    m.elapsed = 0; m.duration = 0; m.progress = 0;
    this._updateManualMetrics(now);
    return wasActive;
  };
  CylinderEngine.prototype._manualReturnToLive = function () {
    var now = this.now();
    var wasManual = this.operatingMode === 'manual' || this.manual.active || !!this.manual.returning;
    var fromFloor = this._manualFloor(this.posture);
    if (this.activity.manualMode || this.activity.active) this._manualCancelActivity(now, true);
    this._endContact(); this.contactPeek = 0;
    var m = this.manual;
    m.active = false; m.playing = false; m.paused = false; m.pausedByConv = false; m.pausedAt = 0;
    m.transition = null; m.current = null; m.currentEntry = null; m.currentClip = ''; m.currentLabel = '';
    m.pending = false; m.pendingPayload = null; m.pendingSince = 0;
    m.elapsed = 0; m.duration = 0; m.progress = 0; m.lastError = '';
    m.pausedByConvAt = 0;
    this.operatingMode = 'live';
    this.activity.conversationPaused = false;
    if (fromFloor && this._manualBeginReturn(now, true)) {
      // Gentle archive rise transition before live activities resume; no snap to standing.
      this.activity.nextAt = Infinity;
      this._updateManualMetrics(now);
      return wasManual;
    }
    this._ensureCalmBase(0.6);
    if (this.override && (this.override.layer === 'manual' || this.override.layer === 'manual_transition' || this.override.layer === 'activity')) this._endOverride(0.75);
    this.posture = 'standing';
    if (Math.abs(this.stage.x) > 0.01 || Math.abs(this.stage.z) > 0.01 || Math.abs(this._normYaw(this.stage.yaw)) > 0.02) {
      this._moveStage({ dx: 0, dz: 0, dur: 0.9, front: true });
    }
    // v89: resume automatic live activities immediately after returning to live.
    this.activity.nextAt = now + 0.35 + Math.random() * 0.45;
    this.nextBaseChangeAt = now + 8 + Math.random() * 6;
    this.nextGestureAt = now + 6 + Math.random() * 6;
    this._pendingBase = '';
    this.manual.transitionFade = 0;
    this._updateManualMetrics(now);
    return wasManual;
  };
  CylinderEngine.prototype.manualEnterRest = function () {
    // Server desired mode = manual while the display (re)loads or reconnects:
    // stay in manual rest without starting live activities or a stale playlist.
    var now = this.now();
    if (this.activity.manualMode || this.activity.active) this._manualCancelActivity(now, true);
    this._endContact(); this.contactPeek = 0;
    this._ensureCalmBase(0.6);
    if (this.override && (this.override.layer === 'manual' || this.override.layer === 'manual_transition' ||
        this.override.layer === 'activity' || this.override.layer === 'state' || this.override.layer === 'speech')) {
      this._endOverride(0.75);
    }
    this.posture = 'standing';
    if (Math.abs(this.stage.x) > 0.01 || Math.abs(this.stage.z) > 0.01 || Math.abs(this._normYaw(this.stage.yaw)) > 0.02) {
      this._moveStage({ dx: 0, dz: 0, dur: 0.9, front: true });
    }
    var m = this.manual;
    m.active = false; m.playing = false; m.paused = false; m.pausedByConv = false; m.pausedAt = 0;
    m.transition = null; m.current = null; m.currentEntry = null; m.currentClip = ''; m.currentLabel = '';
    m.pending = false; m.pendingPayload = null; m.pendingSince = 0;
    m.elapsed = 0; m.duration = 0; m.progress = 0; m.lastError = '';
    m.returning = null;
    this.operatingMode = 'manual';
    this.activity.nextAt = Infinity;
    this._updateManualMetrics(now);
    return true;
  };
  CylinderEngine.prototype.getDesiredMode = function () { return this.operatingMode === 'manual' ? 'manual' : 'live'; };
  CylinderEngine.prototype._manualSetLoop = function (payload) {
    payload = payload || {};
    if (payload.loopAll !== undefined) this.manual.loopAll = !!payload.loopAll;
    if (payload.loopClip !== undefined) this.manual.loopClip = !!payload.loopClip;
    if (this.manual.pendingPayload) { this.manual.pendingPayload.loopAll = this.manual.loopAll; this.manual.pendingPayload.loopClip = this.manual.loopClip; }
    this._updateManualMetrics(this.now());
    return true;
  };
  CylinderEngine.prototype._updateManualMetrics = function (now) {
    var m = this.manual, out = this.metrics;
    if (now === undefined) now = this.now();
    var elapsed = 0, duration = 0, progress = 0;
    if (m.active && m.current) {
      var tn = m.paused && m.pausedAt ? m.pausedAt : now;
      if (m.transition) {
        var tr = m.transition, ph = tr.phases[tr.phase];
        elapsed = Math.max(0, tn - tr.phaseStart); duration = ph ? ph.dur : 0;
        progress = duration > 0 ? clamp(elapsed / duration, 0, 1) : 0;
      } else if (m.current.type === 'clip') {
        elapsed = Math.max(0, tn - m.current.start);
        duration = m.current.dur === Infinity ? 0 : Math.max(0, m.current.dur || 0);
        progress = duration > 0 ? clamp(elapsed / duration, 0, 1) : 0;
      } else if (m.current.type === 'activity' || m.current.type === 'transition') {
        elapsed = Math.max(0, tn - m.current.start);
        duration = m.current.dur === Infinity ? 0 : Math.max(0, m.current.dur || 0);
      }
    }
    m.elapsed = Math.round(elapsed * 100) / 100; m.duration = Math.round(duration * 100) / 100; m.progress = Math.round(progress * 1000) / 1000;
    out.mode = this.operatingMode;
    out.manualActive = !!m.active; out.manualPlaying = !!m.playing; out.manualPaused = !!m.paused;
    out.manualPending = !!m.pending; out.manualStopped = (this.operatingMode === 'manual' && !m.active && !m.pending);
    out.manualIndex = m.index; out.manualCount = (m.entries || []).length;
    out.manualClip = m.currentClip || ''; out.manualLabel = m.currentLabel || '';
    out.manualLoopAll = !!m.loopAll; out.manualLoopClip = !!m.loopClip;
    out.manualTransition = !!(m.transition);
    out.manualElapsed = m.elapsed; out.manualDuration = m.duration; out.manualProgress = m.progress;
    out.manualError = m.lastError || '';
    out.manualPauseOnSpeech = !!m.pauseOnSpeech; out.manualPauseTrigger = m.lastPauseTrigger || '';
    out.manualPauseCount = m.pauseCount || 0;
  };
  CylinderEngine.prototype._conversationBusy = function (now) {
    if (this.state === 'ATTENTIVE' || this.state === 'LISTENING' || this.state === 'THINKING') return true;
    if (this.state === 'SPEAKING') {
      if (this.segments && this.segments.length) return true;
      if (this.speaking && (!this.speechUntil || now < this.speechUntil + 0.6)) return true;
      return false;
    }
    return false;
  };
  CylinderEngine.prototype._updateManual = function (now, dt) {
    var m = this.manual;
    if (!m) return;
    if (m.returning) {
      if (this._manualUpdateReturn(now)) { this._updateManualMetrics(now); return; }
    }
    if (this.operatingMode !== 'manual') { this._updateManualMetrics(now); return; }
    if (m.pending) {
      // Never report running while waiting for clips/model; expire a stale pending start.
      if (m.pendingSince && now - m.pendingSince > 45) {
        m.lastError = 'Anzeige konnte die Animation nicht rechtzeitig laden.';
        this._manualStop(now, { auto: true });
      }
      this._updateManualMetrics(now); return;
    }
    if (!m.active) { this._updateManualMetrics(now); return; }
    var busy = this._conversationBusy(now);
    if (busy && m.pauseOnSpeech) {
      if (!m.pausedByConv && m.playing) {
        this._manualPause(true, now, 'conversation');
        m.pausedByConv = true; m.pausedByConvAt = now;
        this._queueProc('nod', 0.12, 0.8);
      }
      this._updateManualMetrics(now); return;
    }
    if (m.pausedByConv) {
      // spontaneous/listening state must never pause permanently: resume when chat is
      // finished or after a bounded watchdog even if a stale conversation state lingers.
      if (!busy || !m.pauseOnSpeech || (m.pausedByConvAt && now - m.pausedByConvAt > 45)) {
        this._manualResume(true, now);
      } else {
        this._updateManualMetrics(now); return;
      }
    }
    if (m.paused) { this._updateManualMetrics(now); return; }
    if (m.transition) {
      var tr = m.transition, ph = tr.phases[tr.phase];
      if (now - tr.phaseStart >= ph.dur) {
        tr.phase++;
        if (tr.phase >= tr.phases.length) {
          var te = tr.targetEntry, tgtPost = tr.targetPosture, wasActivityTarget = !!tr.targetActivity;
          m.transition = null;
          if (wasActivityTarget && te && this._manualEntryInfo(te).type === 'activity') {
            m.transitionFade = 0.85;
            this._manualStartActivityEntry(te, now);
          } else {
            if (tgtPost === 'sitting' && this.posture === 'lying') m.transitionFade = 1.35;
            else m.transitionFade = (tgtPost === 'lying' ? 1.2 : (tgtPost === 'sitting' ? 1.05 : 0.85));
            this._manualStartClip(te, now);
          }
        } else {
          tr.phaseStart = now;
          var np = tr.phases[tr.phase];
          this._setPosture(np.posture);
          m.current = { type: 'transition', clip: np.clip, start: now, dur: np.dur };
          m.currentClip = np.clip; m.currentLabel = 'Übergang';
          this._playOverride(np.clip, { layer: 'manual_transition', fadeIn: np.fade || 0.95, max: np.dur, loop: false, rootMotion: false, offset: np.offset || 0 });
        }
      }
      this._updateManualMetrics(now); return;
    }
    if (this.activity.manualMode) { this._updateManualMetrics(now); return; }
    var cur = m.current;
    if (cur && cur.type === 'clip' && cur.dur !== Infinity && now - cur.start >= cur.dur) {
      this._manualAdvance(now);
    }
    this._updateManualMetrics(now);
  };
  CylinderEngine.prototype.manualPlay = function (payload) { return this._manualPlay(payload || {}, this.now()); };
  CylinderEngine.prototype.manualPause = function () { return this._manualPause(false, this.now(), 'user'); };
  CylinderEngine.prototype.manualResume = function () { return this._manualResume(false, this.now()); };
  CylinderEngine.prototype.manualStop = function () { return this._manualStop(this.now(), { auto: false }); };
  CylinderEngine.prototype.manualNext = function () { if (this.operatingMode !== 'manual') return false; this._manualAdvance(this.now()); return true; };
  CylinderEngine.prototype.manualPrev = function () { if (this.operatingMode !== 'manual') return false; this._manualPrev(this.now()); return true; };
  CylinderEngine.prototype.manualAuto = function () { this._manualReturnToLive(); return true; };
  CylinderEngine.prototype.manualSetLoop = function (payload) { return this._manualSetLoop(payload || {}); };
  CylinderEngine.prototype.manualSetQueue = function (payload) {
    payload = payload || {};
    var now = this.now(), m = this.manual;
    var newEntries = this._manualNormalizeEntries(payload.entries || []);
    var oldIndex = m.index, oldEntry = m.currentEntry, oldKey = this._manualEntryKey(oldEntry);
    m.entries = newEntries;
    if (payload.loopAll !== undefined) m.loopAll = !!payload.loopAll;
    if (payload.loopClip !== undefined) m.loopClip = !!payload.loopClip;
    this._filterManualQueue();
    if (m.pending && m.pendingPayload) {
      m.pendingPayload.entries = m.entries.slice();
      m.pendingPayload.loopAll = m.loopAll; m.pendingPayload.loopClip = m.loopClip;
      m.pendingPayload.index = Math.max(0, Math.min(Math.max(0, m.entries.length - 1), Number.isFinite(Number(payload.index)) ? Number(payload.index) : m.index));
      m.index = m.pendingPayload.index;
      this._updateManualMetrics(now); return true;
    }
    if (this.operatingMode !== 'manual' || !m.active) {
      var idx = Number.isFinite(Number(payload.index)) ? Number(payload.index) : 0;
      m.index = Math.max(0, Math.min(Math.max(0, m.entries.length - 1), Math.floor(idx)));
      if (!m.active) { m.currentEntry = null; m.currentClip = ''; m.currentLabel = ''; }
      this._updateManualMetrics(now); return true;
    }
    if (oldKey) {
      var found = -1;
      for (var i = 0; i < m.entries.length; i++) { if (this._manualEntryKey(m.entries[i]) === oldKey) { found = i; break; } }
      if (found >= 0) {
        // Reorder/add/remove other entries without interrupting the current playback.
        m.index = found; m.currentEntry = m.entries[found];
        this._updateManualMetrics(now); return true;
      }
      // Current entry was removed while playing: switch cleanly to the next remaining
      // entry (or stop to manual rest if the playlist became empty).
      if (!m.entries.length) { this._manualStop(now, { auto: true }); return true; }
      var target = Math.max(0, Math.min(m.entries.length - 1, oldIndex));
      return this._manualStartIndex(target, now);
    }
    if (!m.entries.length) { this._manualStop(now, { auto: true }); return true; }
    if (!m.current) { this._manualStartIndex(m.index, now); return true; }
    var idx2 = Number.isFinite(Number(payload.index)) ? Number(payload.index) : 0;
    m.index = Math.max(0, Math.min(m.entries.length - 1, idx2));
    this._updateManualMetrics(now);
    return true;
  };
  CylinderEngine.prototype.getManualState = function () {
    var m = this.manual;
    return { mode: this.operatingMode || 'live', active: !!m.active, playing: !!m.playing, paused: !!m.paused, pausedByConv: !!m.pausedByConv,
      pending: !!m.pending, stopped: (this.operatingMode === 'manual' && !m.active && !m.pending),
      index: m.index, count: (m.entries || []).length, loopAll: !!m.loopAll, loopClip: !!m.loopClip,
      currentClip: m.currentClip || '', currentLabel: m.currentLabel || '', transition: !!m.transition,
      elapsed: m.elapsed || 0, duration: m.duration || 0, progress: m.progress || 0, error: m.lastError || '',
      pauseOnSpeech: !!m.pauseOnSpeech, pausedByConv: !!m.pausedByConv, lastPauseTrigger: m.lastPauseTrigger || '',
      pauseCount: m.pauseCount || 0, pauseLog: (m.pauseLog || []).slice(-8),
      entries: (m.entries || []).map(function (e) { return { type: e.type, clip: e.clip || '', id: e.id || '', name: e.name || '' }; }) };
  };

  // ====================================================================== v85 anatomy correction
  CylinderEngine.prototype._anatomyCapsules = function () {
    var T3 = root.THREE, b = this.bones;
    if (!b) return [];
    var scale = Number(this.calibration.avatar_scale) || 1;
    var caps = [];
    function pos(name) { var v = new T3.Vector3(); if (b[name]) { b[name].getWorldPosition(v); return v; } return null; }
    var pel = pos('b__Pelvis__'), sp1 = pos('b__Spine1__'), sp2 = pos('b__Spine2__'), nk = pos('b__Neck__'), hd = pos('b__Head__');
    if (pel && sp1) caps.push({ a: pel, b: sp1, r: 0.115 * scale, name: 'pelvis' });
    if (sp1 && sp2) caps.push({ a: sp1, b: sp2, r: 0.125 * scale, name: 'torso' });
    if (sp2 && nk) caps.push({ a: sp2, b: nk, r: 0.105 * scale, name: 'chest' });
    if (nk && hd) caps.push({ a: nk, b: hd, r: 0.09 * scale, name: 'head' });
    ['L', 'R'].forEach(function (s) {
      var th = pos('b__' + s + '_Thigh__'), ca = pos('b__' + s + '_Calf__');
      if (th && ca) caps.push({ a: th, b: ca, r: 0.062 * scale, name: 'thigh' + s });
    });
    return caps;
  };
  CylinderEngine.prototype._capsuleClosest = function (p, cap, out) {
    var T3 = root.THREE;
    var ab = cap.b.clone().sub(cap.a), ap = p.clone().sub(cap.a);
    var denom = ab.lengthSq() || 1e-9, t = clamp(ap.dot(ab) / denom, 0, 1);
    var c = cap.a.clone().add(ab.multiplyScalar(t));
    var d = p.clone().sub(c), len = d.length();
    if (out) { out.normal = len > 1e-6 ? d.clone().multiplyScalar(1 / len) : new T3.Vector3(1, 0, 0); out.closest = c; out.dist = len; }
    return len;
  };
  CylinderEngine.prototype._computeSelfPenetration = function () {
    var T3 = root.THREE, b = this.bones;
    if (!b) return { max: 0, side: '', part: '', normal: null };
    this.root.updateMatrixWorld(true);
    var caps = this._anatomyCapsules();
    var out = { max: 0, side: '', part: '', normal: null };
    var tmp = {};
    ['L', 'R'].forEach(function (s) {
      var hand = b['b__' + s + '_Hand__'], fore = b['b__' + s + '_Forearm__'];
      if (!hand || !fore) return;
      var hp = new T3.Vector3(), fp = new T3.Vector3();
      hand.getWorldPosition(hp); fore.getWorldPosition(fp);
      var mid = hp.clone().add(fp).multiplyScalar(0.5);
      var samples = [{ p: hp, part: 'hand' }, { p: mid, part: 'forearm' }];
      var tip = b['b__' + s + '_Index2__'];
      if (tip) { var tp = new T3.Vector3(); tip.getWorldPosition(tp); samples.push({ p: tp, part: 'fingers' }); }
      samples.forEach(function (sm) {
        caps.forEach(function (cap) {
          if (cap.name === 'head') return;
          if (cap.name.indexOf('thigh') === 0) {
            // allow resting hands on own thigh surface; only deep penetration counts
          }
          var d = this._capsuleClosest(sm.p, cap, tmp);
          var pen = cap.r - d;
          if (pen > out.max) { out.max = pen; out.side = s; out.part = sm.part; out.normal = tmp.normal.clone(); out.capsule = cap.name; out.point = sm.p.clone(); }
        }, this);
      }, this);
    }, this);
    out.max = Math.max(0, out.max);
    return out;
  };
  CylinderEngine.prototype._solveArmIK = function (side, target, weight) {
    var T3 = root.THREE, b = this.bones;
    var upper = b['b__' + side + '_UpperArm__'], fore = b['b__' + side + '_Forearm__'], hand = b['b__' + side + '_Hand__'];
    if (!upper || !fore || !hand) return false;
    this.root.updateMatrixWorld(true);
    var upPos = new T3.Vector3(), foPos = new T3.Vector3(), haPos = new T3.Vector3();
    upper.getWorldPosition(upPos); fore.getWorldPosition(foPos); hand.getWorldPosition(haPos);
    var L1 = upPos.distanceTo(foPos), L2 = foPos.distanceTo(haPos);
    var toT = target.clone().sub(upPos), dist = toT.length();
    if (dist < 1e-4) return false;
    var dir = toT.clone().multiplyScalar(1 / dist);
    var d = clamp(dist, Math.abs(L1 - L2) + 0.02, L1 + L2 - 0.012);
    var aim = upPos.clone().add(dir.clone().multiplyScalar(d));
    var d1 = (L1 * L1 - L2 * L2 + d * d) / (2 * d);
    var h = Math.sqrt(Math.max(0, L1 * L1 - d1 * d1));
    var sign = side === 'L' ? 1 : -1;
    var pole = new T3.Vector3(sign * 0.45, -0.85, -0.25);
    pole.sub(dir.clone().multiplyScalar(pole.dot(dir)));
    if (pole.lengthSq() < 1e-5) pole.set(sign * 0.4, -0.8, -0.2);
    pole.normalize();
    var elbow = upPos.clone().add(dir.clone().multiplyScalar(d1)).add(pole.multiplyScalar(h));
    var self = this;
    function applyDelta(bone, qDelta, w) {
      if (!bone.parent) return;
      var pq = new T3.Quaternion(); bone.parent.getWorldQuaternion(pq);
      var qUse = new T3.Quaternion(); qUse.slerpQuaternions(new T3.Quaternion(), qDelta, w);
      var pqInv = pq.clone().invert();
      bone.quaternion.premultiply(pqInv.multiply(qUse).multiply(pq));
      bone.updateMatrixWorld(true);
    }
    var curDir = foPos.clone().sub(upPos).normalize();
    var desDir = elbow.clone().sub(upPos).normalize();
    var q1 = new T3.Quaternion().setFromUnitVectors(curDir, desDir);
    applyDelta(upper, q1, weight);
    this.root.updateMatrixWorld(true);
    fore.getWorldPosition(foPos); hand.getWorldPosition(haPos);
    var cur2 = haPos.clone().sub(foPos).normalize();
    var des2 = target.clone().sub(foPos).normalize();
    var q2 = new T3.Quaternion().setFromUnitVectors(cur2, des2);
    applyDelta(fore, q2, weight);
    this.root.updateMatrixWorld(true);
    return true;
  };
  CylinderEngine.prototype._clampJointLimits = function () {
    var T3 = root.THREE, b = this.bones, r = this.rest;
    if (!b || !r) return 0;
    var limits = {
      'b__L_UpperArm__': 3.12, 'b__R_UpperArm__': 3.12, 'b__L_Forearm__': 2.85, 'b__R_Forearm__': 2.85,
      'b__L_Hand__': 1.5, 'b__R_Hand__': 1.5, 'b__L_Thigh__': 2.6, 'b__R_Thigh__': 2.6,
      'b__L_Calf__': 2.8, 'b__R_Calf__': 2.8, 'b__L_Foot__': 1.1, 'b__R_Foot__': 1.1,
      'b__Spine0__': 0.95, 'b__Spine1__': 0.95, 'b__Spine2__': 0.95, 'b__Neck__': 1.0, 'b__Head__': 1.05
    };
    var fixed = 0, restInv = new T3.Quaternion(), delta = new T3.Quaternion();
    for (var name in limits) {
      var bone = b[name], rq = r[name]; if (!bone || !rq) continue;
      restInv.copy(rq).invert();
      delta.copy(restInv).multiply(bone.quaternion);
      if (delta.w < 0) { delta.x = -delta.x; delta.y = -delta.y; delta.z = -delta.z; delta.w = -delta.w; }
      var ang = 2 * Math.acos(clamp(delta.w, -1, 1));
      var max = limits[name];
      if (ang > max && ang > 1e-5) {
        var s = Math.sin(ang / 2) || 1e-6;
        var ax = delta.x / s, ay = delta.y / s, az = delta.z / s;
        var qc = new T3.Quaternion().setFromAxisAngle(new T3.Vector3(ax, ay, az), max);
        bone.quaternion.copy(rq).multiply(qc);
        fixed++;
      }
    }
    return fixed;
  };
  CylinderEngine.prototype._applyAnatomy = function (now, dt) {
    if (!this.anatomy || !this.anatomy.enabled || !this.bones || !this.root) return;
    if (this.anatomy.debugNoCorrect) { this.metrics.anatomyCorrections = 0; this.metrics.anatomyMaxPenetration = 0; return; }
    var T3 = root.THREE;
    var corrected = 0;
    if (this.anatomy.limits) corrected += this._clampJointLimits();
    this.root.updateMatrixWorld(true);
    var pen = this._computeSelfPenetration();
    for (var it = 0; it < 2 && pen.max > 0.018 && pen.side && pen.normal; it++) {
      if (this.contact && this.contact.active && this.contact.side === pen.side) break;
      var hand = this.bones['b__' + pen.side + '_Hand__'];
      if (!hand) break;
      var hp = new T3.Vector3(); hand.getWorldPosition(hp);
      var push = pen.normal.clone().multiplyScalar(pen.max + 0.025);
      var target = hp.clone().add(push);
      if (this._solveArmIK(pen.side, target, 0.95)) corrected++;
      pen = this._computeSelfPenetration();
    }
    this.metrics.anatomyMaxPenetration = Math.round(pen.max * 1000) / 1000;
    this.metrics.anatomyCollisions = pen.max > 0.018 ? 1 : 0;
    // Prevent overstretched elbows (reach clamp) without limiting natural full extension.
    ['L', 'R'].forEach(function (s) {
      var upper = this.bones['b__' + s + '_UpperArm__'], fore = this.bones['b__' + s + '_Forearm__'], hand = this.bones['b__' + s + '_Hand__'];
      if (!upper || !fore || !hand) return;
      if (this.contact && this.contact.active && this.contact.side === s) return;
      var up = new T3.Vector3(), fo = new T3.Vector3(), ha = new T3.Vector3();
      upper.getWorldPosition(up); fore.getWorldPosition(fo); hand.getWorldPosition(ha);
      var L1 = up.distanceTo(fo), L2 = fo.distanceTo(ha), maxReach = L1 + L2 - 0.015;
      var d = up.distanceTo(ha);
      if (d > maxReach) {
        var target = up.clone().add(ha.clone().sub(up).normalize().multiplyScalar(maxReach - 0.004));
        if (this._solveArmIK(s, target, 0.85)) corrected++;
      }
    }, this);
    if (corrected) { this.metrics.anatomyCorrections = (this.metrics.anatomyCorrections || 0) + 1; this.anatomy.corrections++; }
    this.root.updateMatrixWorld(true);
  };
  CylinderEngine.prototype.debugSetAnatomy = function (enabled, limits) {
    if (!this.anatomy) return;
    if (enabled !== undefined) this.anatomy.enabled = !!enabled;
    if (limits !== undefined) this.anatomy.limits = !!limits;
    this.anatomy.debugNoCorrect = !this.anatomy.enabled;
    return { enabled: this.anatomy.enabled, limits: this.anatomy.limits };
  };
  CylinderEngine.prototype.debugPoseMetrics = function () {
    var T3 = root.THREE, b = this.bones, r = this.rest;
    if (!b || !this.root) return null;
    this.root.updateMatrixWorld(true);
    function wp(name) { var v = new T3.Vector3(); if (b[name]) b[name].getWorldPosition(v); return v; }
    function ang(a, b, c) {
      var v1 = a.clone().sub(b), v2 = c.clone().sub(b);
      if (v1.lengthSq() < 1e-8 || v2.lengthSq() < 1e-8) return 0;
      return Math.acos(clamp(v1.normalize().dot(v2.normalize()), -1, 1)) * 180 / Math.PI;
    }
    var out = { elbow: {}, knee: {}, shoulder: {}, wrist: {}, wristDev: {}, spineTwist: 0, bounds: {}, footY: 0 };
    ['L', 'R'].forEach(function (s) {
      out.elbow[s] = Math.round(ang(wp('b__' + s + '_UpperArm__'), wp('b__' + s + '_Forearm__'), wp('b__' + s + '_Hand__')) * 10) / 10;
      out.knee[s] = Math.round(ang(wp('b__' + s + '_Thigh__'), wp('b__' + s + '_Calf__'), wp('b__' + s + '_Foot__')) * 10) / 10;
      out.shoulder[s] = Math.round(ang(wp('b__' + s + '_Clavicle__'), wp('b__' + s + '_UpperArm__'), wp('b__' + s + '_Forearm__')) * 10) / 10;
      var hb = b['b__' + s + '_Hand__'], hr = r && r['b__' + s + '_Hand__'];
      var wd = 0;
      if (hb && hr) { var hd = hr.clone().invert().multiply(hb.quaternion); wd = 2 * Math.acos(clamp(Math.abs(hd.w), -1, 1)) * 180 / Math.PI; }
      out.wrist[s] = Math.round(wd * 10) / 10;
      out.wristDev[s] = Math.round(wd * 10) / 10;
    });
    function yawOf(name) { var q = new T3.Quaternion(); if (!b[name]) return 0; b[name].getWorldQuaternion(q); var e = new T3.Euler().setFromQuaternion(q, 'YXZ'); return e.y * 180 / Math.PI; }
    function relYaw(name) {
      var q = new T3.Quaternion(); if (!b[name]) return 0; b[name].getWorldQuaternion(q);
      var rq = this._restWorld && this._restWorld[name]; if (!rq) return 0;
      var d = rq.clone().invert().multiply(q); var e = new T3.Euler().setFromQuaternion(d, 'YXZ');
      return e.y * 180 / Math.PI;
    }
    function rightAngle(name) {
      var q = new T3.Quaternion(); if (!b[name]) return 0; b[name].getWorldQuaternion(q);
      var v = new T3.Vector3(1, 0, 0).applyQuaternion(q);
      return Math.atan2(v.z, v.x) * 180 / Math.PI;
    }
    var rwH = this._restWorld && this._restWorld['b__Head__'], rwP = this._restWorld && this._restWorld['b__Pelvis__'];
    var restDiff = 0;
    if (rwH && rwP) {
      var vh = new T3.Vector3(1, 0, 0).applyQuaternion(rwH), vp = new T3.Vector3(1, 0, 0).applyQuaternion(rwP);
      restDiff = Math.atan2(vh.z, vh.x) * 180 / Math.PI - Math.atan2(vp.z, vp.x) * 180 / Math.PI;
    }
    var tw = (rightAngle('b__Head__') - rightAngle('b__Pelvis__')) - restDiff;
    while (tw > 180) tw -= 360; while (tw < -180) tw += 360;
    out.spineTwist = Math.round(tw * 10) / 10;
    var minX = 1e9, maxX = -1e9, minY = 1e9, maxY = -1e9, minZ = 1e9, maxZ = -1e9;
    ['b__Head__', 'b__L_Hand__', 'b__R_Hand__', 'b__L_Foot__', 'b__R_Foot__', 'b__L_Toe__', 'b__R_Toe__', 'b__Pelvis__'].forEach(function (n) {
      var p = wp(n); if (!b[n]) return;
      minX = Math.min(minX, p.x); maxX = Math.max(maxX, p.x); minY = Math.min(minY, p.y); maxY = Math.max(maxY, p.y); minZ = Math.min(minZ, p.z); maxZ = Math.max(maxZ, p.z);
    });
    out.bounds = { minX: Math.round(minX * 100) / 100, maxX: Math.round(maxX * 100) / 100, minY: Math.round(minY * 100) / 100, maxY: Math.round(maxY * 100) / 100, minZ: Math.round(minZ * 100) / 100, maxZ: Math.round(maxZ * 100) / 100 };
    try {
      this.camera.updateMatrixWorld(true);
      var nx = 0, ny = 0, nz = 0;
      ['b__Head__', 'b__L_Hand__', 'b__R_Hand__', 'b__L_Index2__', 'b__R_Index2__', 'b__L_Foot__', 'b__R_Foot__', 'b__L_Toe__', 'b__R_Toe__', 'b__L_Forearm__', 'b__R_Forearm__'].forEach(function (n) {
        if (!b[n]) return;
        var p = wp(n).project(this.camera);
        nx = Math.max(nx, Math.abs(p.x)); ny = Math.max(ny, Math.abs(p.y)); nz = Math.max(nz, Math.abs(p.z));
      }, this);
      out.ndc = { maxX: Math.round(nx * 1000) / 1000, maxY: Math.round(ny * 1000) / 1000, maxZ: Math.round(nz * 1000) / 1000 };
    } catch (e) { out.ndc = { maxX: 0, maxY: 0, maxZ: 0 }; }
    var pen = this._computeSelfPenetration();
    out.penetration = Math.round(pen.max * 1000) / 1000; out.penetrationSide = pen.side; out.penetrationPart = pen.part;
    return out;
  };

  CylinderEngine.prototype.debugActivityIds = function () {
    if (!this._activityDefs) this._activityDefs = this._makeActivityDefs();
    return this._activityDefs.map(function (d) { return d.id; });
  };
  CylinderEngine.prototype.debugStartActivity = function (id) {
    if (!this._activityDefs) this._activityDefs = this._makeActivityDefs();
    var def = this._activityDefs.filter(function (d) { return d.id === id; })[0];
    if (!def) return false;
    if (def.private && !(this.privateMode && this.loadedOutfit === 'nude')) return false;
    this.activity.active = false; this.activity.seq = [];
    this._endContact();
    return this._startActivity(def, this.now());
  };
  CylinderEngine.prototype.debugSetActivityMinutes = function (minutes) {
    this._debugActivityMinutes = minutes;
    this._recomputeActivityLevel(this.now());
    return this.activity.effectiveLevel;
  };
  CylinderEngine.prototype.debugForceContact = function (kind, side, dur) {
    this._beginContact(kind || 'place', side || 'R', dur || 2.5, this.now());
    return true;
  };
  CylinderEngine.prototype.debugSetMouth = function (params) {
    // Test/QA helper: freeze a viseme target (normalised dimensions) or clear it with null.
    this._debugMouth = params ? params : null;
    return true;
  };
  CylinderEngine.prototype.debugPlayPose = function (clipName, time) {
    // Test helper: freeze a pose from the curated catalog (no production use).
    if (!this.mixer || !this.clipMap || !this.clipMap[clipName]) return false;
    this.override = null; this._pendingBase = '';
    this._ensureMixerActions();
    this.mixer.stopAllAction();
    var clip = this.clipMap[clipName];
    var act = this.mixer.clipAction(clip);
    act.reset(); act.setLoop(root.THREE.LoopRepeat, Infinity); act.enabled = true; act.setEffectiveWeight(1); act.play();
    act.time = Math.max(0, Number(time) || 0) % Math.max(0.01, clip.duration);
    this.baseAction = act; this.baseClip = clipName;
    this._forceMixerWrite();
    this.mixer.update(0.0001);
    return true;
  };

  root.CylinderEngine = CylinderEngine;
  root.CylinderEmotions = Object.keys(EMOTION_DEFS);
  root.CylinderEmotionAliases = EMOTION_ALIASES;
  root.CylinderGestures = Object.keys(GESTURES);
})(typeof window !== 'undefined' ? window : globalThis);
