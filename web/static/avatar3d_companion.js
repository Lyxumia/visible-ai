/* Second, independently animated avatar in the same WebGL scene (Living Mode v55).
 * Shares renderer, lights, penthouse/sofa/bed furniture and camera with the primary actor.
 * Loaded only through the same private-mode gate as the primary model. */
(function (root) {
  'use strict';
  var A = root.Avatar3DClient;
  if (!A) return;
  var I = root.Avatar3DInternals || {};
  function T() { return root.THREE; }
  function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }
  var FACE_BONES = ['b__Jaw__', 'b__L_Eye__', 'b__R_Eye__', 'b__L_UpLid__', 'b__R_UpLid__', 'b__L_LoLid__', 'b__R_LoLid__',
    'b__L_InBrow__', 'b__L_MidBrow__', 'b__L_OutBrow__', 'b__R_InBrow__', 'b__R_MidBrow__', 'b__R_OutBrow__',
    'b__L_Mouth__', 'b__R_Mouth__', 'b__L_UpLip__', 'b__R_UpLip__', 'b__UpLip__', 'b__LoLip__', 'b__L_LoLip__', 'b__R_LoLip__',
    'b__Head__', 'b__Neck__'];

  A.prototype._companionInit = function () {
    this.companion = null;
    this.companionToken = 0;
    this.compAction = null;
    this.duo = { active: false, placement: 'parallel', gaze: true, pairId: '', scene: '' };
    this._duoA = { x: 0, z: 0, yaw: 0 };
    this._duoB = { x: 0, z: 0, yaw: 0 };
    this._duoInit = false;
    this.compLoading = false;
    this._compWant = '';
    this._duoGesture = null;
    this.companionEmotion = '';
  };
  A.prototype._clientClock = function () {
    return this.options && this.options.clock ? this.options.clock() : (typeof performance !== 'undefined' ? performance.now() / 1000 : Date.now() / 1000);
  };
  A.prototype._restWorldFor = function (bones, rest) {
    var out = {};
    function walk(name) {
      if (out[name]) return out[name];
      var q = rest && rest[name];
      if (!q) return null;
      var w = q.clone();
      var bone = bones && bones[name];
      var pn = bone && bone.parent ? bone.parent.name : '';
      if (pn && rest[pn]) {
        var pq = walk(pn);
        if (pq) w.premultiply(pq);
      }
      out[name] = w;
      return w;
    }
    Object.keys(rest || {}).forEach(walk);
    return out;
  };
  A.prototype._restAxisInParentFor = function (actor, name, axis) {
    var b = actor.bones && actor.bones[name];
    var pn = b && b.parent ? b.parent.name : '';
    var pq = pn && actor._restWorld ? actor._restWorld[pn] : null;
    var out = axis.clone();
    if (pq) out.applyQuaternion(pq.clone().conjugate());
    return out;
  };
  A.prototype._restGlobalDeltaInParentFor = function (actor, name, globalQ) {
    var b = actor.bones && actor.bones[name];
    var pn = b && b.parent ? b.parent.name : '';
    var pq = pn && actor._restWorld ? actor._restWorld[pn] : null;
    if (!pq) return globalQ.clone();
    return pq.clone().conjugate().multiply(globalQ).multiply(pq);
  };
  A.prototype._poseInfoFor = function (clip) {
    if (I.poseFor) return I.poseFor(this, clip);
    return { type: '' };
  };
  A.prototype._poseTypeFor = function (clip) {
    return this._poseInfoFor(clip).type || '';
  };

  A.prototype._syncCompanion = function () {
    if (!this.root || this.virtualCylinder || this.showerOn) { this._hideCompanion(); return; }
    var spec = this.options && this.options.getCompanion ? this.options.getCompanion() : null;
    if (!spec || !spec.avatar || spec.active === false) {
      if (this.companion) this._disposeCompanion();
      this.duo.active = false;
      return;
    }
    var avatar = String(spec.avatar || '');
    if (!/^[a-z_]+$/.test(avatar)) { this._hideCompanion(); return; }
    var outfit = spec.outfit || 'alltag';
    if (outfit === 'privat') outfit = 'nude';
    if ((outfit === 'nude' || outfit === 'basis') && !this.privateOn && !(outfit === 'basis' && spec.bathroom)) {
      outfit = spec.fallbackOutfit || 'alltag';
    }
    if (!/^(alltag|sport|nude|basis)$/.test(outfit)) outfit = 'alltag';
    // Private-mode exit: never keep a protected companion model in memory/on screen.
    if (this.companion && (this.companion.loadedOutfit === 'nude' || this.companion.loadedOutfit === 'basis')
        && outfit !== 'nude' && outfit !== 'basis') {
      this._disposeCompanion();
    }
    if (!this.companion) {
      var want = avatar + '|' + outfit;
      if (!this.compLoading || this._compWant !== want) this._loadCompanionModel(avatar, outfit);
      this.duo.active = false;
      return;
    }
    if (this.companion.avatar !== avatar || this.companion.outfit !== outfit) {
      var want2 = avatar + '|' + outfit;
      if (!this.compLoading || this._compWant !== want2) this._loadCompanionModel(avatar, outfit);
      if (this.companion && this.companion.root) this.companion.root.visible = false;
      this.duo.active = false;
      return;
    }
    if (this.companion && this.companion.root) {
      this.companion.root.visible = true;
      this.duo.active = true;
    }
  };
  A.prototype._hideCompanion = function () {
    if (this.companion && this.companion.root) this.companion.root.visible = false;
    this.duo.active = false;
  };
  A.prototype._disposeCompanion = function () {
    this.companionToken++;
    if (this.companion && this.companion.root) this._disposeRoot(this.companion.root);
    this.companion = null;
    this.compLoading = false;
    this._compWant = '';
    this.duo.active = false;
    this._duoInit = false;
    this._duoA = { x: 0, z: 0, yaw: 0 };
    this._duoB = { x: 0, z: 0, yaw: 0 };
  };
  A.prototype._loadCompanionModel = function (avatar, outfit) {
    var self = this, token = ++this.companionToken;
    this.compLoading = true;
    this._compWant = avatar + '|' + outfit;
    var file = (outfit === 'nude' || outfit === 'privat') ? 'nude' : outfit;
    var ctx = (outfit === 'basis' && this.basisContext) ? 'bathroom' : '';
    var ver = '';
    if (typeof document !== 'undefined' && document.querySelector) {
      var meta = document.querySelector('meta[name="mateo-build"]');
      if (meta && meta.content) ver = '?v=' + encodeURIComponent(meta.content);
    }
    var url = '/api/avatar/3d/model/' + encodeURIComponent(avatar) + '/' + encodeURIComponent(file) + ver;
    if (ctx) url += (url.indexOf('?') >= 0 ? '&' : '?') + 'context=' + encodeURIComponent(ctx);
    var headers = this.options.authHeaders ? this.options.authHeaders() : {};
    var animPromise = this._loadAnims();
    var got = this.modelCache[url] ? Promise.resolve(this.modelCache[url]) : fetch(url, { credentials: 'same-origin', headers: headers, cache: 'no-store' }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.arrayBuffer();
    }).then(function (buf) {
      if ((outfit === 'nude' || outfit === 'basis') && !self.privateOn && !(outfit === 'basis' && self.basisContext)) return null;
      self._cacheBuffer(url, buf);
      return buf;
    });
    got.then(function (buf) {
      if (token !== self.companionToken || !buf) return null;
      return new Promise(function (resolve, reject) {
        self.loader.parse(buf, '', function (gltf) { resolve(gltf); }, reject);
      });
    }).then(function (gltf) {
      if (!gltf || token !== self.companionToken) return null;
      return animPromise.then(function () {
        if (token !== self.companionToken) return;
        self._installCompanion(gltf, avatar, outfit);
      });
    }).catch(function (e) {
      if (token !== self.companionToken) return;
      self.compLoading = false;
      self._err(e);
    });
  };
  A.prototype._installCompanion = function (gltf, avatar, outfit) {
    var T = root.THREE, self = this;
    if (this.companion && this.companion.root) this._disposeRoot(this.companion.root);
    var comp = {
      root: gltf.scene || gltf.scenes[0], avatar: avatar, outfit: outfit,
      loadedAvatar: avatar, loadedOutfit: outfit,
      bones: {}, rest: {}, restPos: {}, armTargets: [],
      mixer: null, action: null, prevAction: null, currentClip: '', _playingPose: '',
      _legFold: null, _lastBounds: null, _blinkT: 0, _blinkNext: 2.2 + Math.random() * 2.4,
      _blinkAmt: 0, _doubleBlink: false, _lastT: 0, _groundVec: null, _tmpA: null, _tmpB: null,
      missingClip: '', segments: [], gesture: null, emotionId: '', speaking: false
    };
    comp.root.traverse(function (o) {
      if (o.isMesh) {
        o.frustumCulled = false;
        var mats = Array.isArray(o.material) ? o.material : [o.material];
        mats.forEach(function (m) {
          if (!m) return;
          m.side = T.FrontSide;
          if (m.map) { m.transparent = false; m.alphaTest = 0.4; m.depthWrite = true; }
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
        comp.bones[o.name] = o;
        comp.rest[o.name] = o.quaternion.clone();
        comp.restPos[o.name] = o.position.clone();
      }
    });
    comp.root.traverse(function (o) {
      if (!o.isSkinnedMesh || !o.morphTargetDictionary) return;
      ['L', 'R'].forEach(function (side) {
        var index = o.morphTargetDictionary['ArmFlex_' + side];
        var prefix = 'b__' + side + '_';
        var shoulder = comp.bones[prefix + 'UpperArm__'];
        var elbow = comp.bones[prefix + 'Forearm__'];
        var wrist = comp.bones[prefix + 'Hand__'];
        if (index != null && shoulder && elbow && wrist) {
          comp.armTargets.push({ index: index, values: o.morphTargetInfluences, shoulder: shoulder, elbow: elbow, wrist: wrist });
        }
      });
    });
    comp._restWorld = this._restWorldFor(comp.bones, comp.rest);
    this.scene.add(comp.root);
    comp.root.position.set(0, 0, 0); comp.root.rotation.set(0, 0, 0); comp.root.scale.setScalar(1); comp.root.visible = true;
    // Reuse the primary retarget/clip/ground preparation on the companion skeleton.
    var saved = {
      root: this.root, bones: this.bones, rest: this.rest, restPos: this.restPos,
      armTargets: this.armTargets, _armA: this._armA, _armB: this._armB, _armC: this._armC,
      _retarget: this._retarget, _retargetAvatar: this._retargetAvatar, _retargetClips: this._retargetClips,
      _rootFrames: this._rootFrames, clipMap: this.clipMap, bodyMesh: this.bodyMesh,
      groundIndices: this.groundIndices, seatIndices: this.seatIndices, torsoIndices: this.torsoIndices
    };
    try {
      this.root = comp.root; this.bones = comp.bones; this.rest = comp.rest; this.restPos = comp.restPos;
      this.armTargets = comp.armTargets;
      this._armA = new T.Vector3(); this._armB = new T.Vector3(); this._armC = new T.Vector3();
      this._retarget = null; this._retargetAvatar = ''; this._retargetClips = {};
      this._captureRootFrames(); comp._rootFrames = this._rootFrames;
      this._prepareRetarget(avatar);
      comp._retarget = this._retarget; comp._retargetAvatar = avatar; comp._retargetClips = this._retargetClips;
      this._rebuildClipMap(); comp.clipMap = this.clipMap;
      this._prepareGround();
      comp.bodyMesh = this.bodyMesh; comp.groundIndices = this.groundIndices;
      comp.seatIndices = this.seatIndices; comp.torsoIndices = this.torsoIndices;
    } finally {
      this.root = saved.root; this.bones = saved.bones; this.rest = saved.rest; this.restPos = saved.restPos;
      this.armTargets = saved.armTargets; this._armA = saved._armA; this._armB = saved._armB; this._armC = saved._armC;
      this._retarget = saved._retarget; this._retargetAvatar = saved._retargetAvatar; this._retargetClips = saved._retargetClips;
      this._rootFrames = saved._rootFrames; this.clipMap = saved.clipMap; this.bodyMesh = saved.bodyMesh;
      this.groundIndices = saved.groundIndices; this.seatIndices = saved.seatIndices; this.torsoIndices = saved.torsoIndices;
    }
    comp.mixer = new T.AnimationMixer(comp.root);
    comp._groundVec = new T.Vector3(); comp._tmpA = new T.Vector3(); comp._tmpB = new T.Vector3();
    this.companion = comp;
    this.compLoading = false;
    this._duoInit = false;
    this._duoA = { x: 0, z: 0, yaw: 0 };
    this._duoB = { x: 0, z: 0, yaw: 0 };
    this.duo.active = true;
    this._playCompanion(this._idleCompanionClip(), 0, true);
  };
  A.prototype._rebuildCompanionClips = function () {
    var comp = this.companion;
    if (!comp || !comp._retarget) return;
    var saved = {
      root: this.root, bones: this.bones, rest: this.rest, restPos: this.restPos,
      armTargets: this.armTargets, _retarget: this._retarget, _retargetAvatar: this._retargetAvatar,
      _retargetClips: this._retargetClips, _rootFrames: this._rootFrames, clipMap: this.clipMap
    };
    try {
      this.root = comp.root; this.bones = comp.bones; this.rest = comp.rest; this.restPos = comp.restPos;
      this.armTargets = comp.armTargets; this._retarget = comp._retarget; this._retargetAvatar = comp._retargetAvatar;
      this._retargetClips = comp._retargetClips; this._rootFrames = comp._rootFrames;
      this._rebuildClipMap();
      comp.clipMap = this.clipMap; comp._retargetClips = this._retargetClips;
    } finally {
      this.root = saved.root; this.bones = saved.bones; this.rest = saved.rest; this.restPos = saved.restPos;
      this.armTargets = saved.armTargets; this._retarget = saved._retarget; this._retargetAvatar = saved._retargetAvatar;
      this._retargetClips = saved._retargetClips; this._rootFrames = saved._rootFrames; this.clipMap = saved.clipMap;
    }
  };
  A.prototype._idleCompanionClip = function () {
    var comp = this.companion;
    var map = comp && comp.clipMap ? comp.clipMap : {};
    var want = this.sceneName === 'sofa' ? 'seated' : (this.sceneName === 'fitness' ? 'stretch' : 'stand');
    if (map[want]) return want;
    if (map.stand) return 'stand';
    if (map.seated) return 'seated';
    var keys = Object.keys(map);
    return keys.length ? keys[0] : '';
  };
  A.prototype.setCompanionAction = function (desc) {
    var now = this._clientClock();
    if (!desc || !desc.clip) { this.compAction = null; this.duo.pairId = ''; this.duo.tuning = null; return; }
    var dur = Math.max(0.1, Number(desc.duration) || 8);
    this.compAction = {
      clip: String(desc.clip), activityId: desc.activityId || '', name: desc.name || '',
      role: desc.role || 'act', duration: dur,
      startedAt: now, holdUntil: now + dur,
      placement: desc.placement || 'parallel', gaze: desc.gaze !== false,
      pairId: desc.pairId || '', scene: desc.scene || '',
      emotion: desc.emotion || '', tuning: desc.tuning || null,
      startAt: now + Math.max(0, Number((desc.tuning && desc.tuning.timing && desc.tuning.timing.b_delay_s) || 0))
    };
    this.duo.placement = this.compAction.placement;
    this.duo.gaze = this.compAction.gaze;
    this.duo.pairId = this.compAction.pairId;
    this.duo.tuning = this.compAction.tuning;
    if (this.companion) this.duo.active = true;
  };
  A.prototype.companionTimeline = function (timeline, startAt, dur) {
    var comp = this.companion;
    if (!comp || !timeline) return;
    if (!comp.segments) comp.segments = [];
    comp.segments.push({ timeline: timeline, start: startAt, duration: Math.max(0.05, Number(dur) || 1) });
    if (comp.segments.length > 32) comp.segments.shift();
    comp.speaking = true;
  };
  A.prototype.clearCompanionSpeech = function () {
    var comp = this.companion;
    if (!comp) return;
    comp.segments = []; comp.speaking = false;
  };
  A.prototype.playDuoGesture = function (actor, type, duration) {
    var now = this._clientClock();
    var rec = { type: String(type || 'nod'), start: now, until: now + Math.max(0.3, Number(duration) || 1.5) };
    if (actor === 'companion') {
      if (this.companion) this.companion.gesture = rec;
    } else {
      this._duoGesture = rec;
    }
  };
  A.prototype.setCompanionEmotion = function (id) {
    this.companionEmotion = String(id || '');
    if (this.companion) this.companion.emotionId = this.companionEmotion;
  };
  A.prototype._duoGestureOffset = function (forCompanion) {
    var rec = forCompanion ? (this.companion && this.companion.gesture) : this._duoGesture;
    if (!rec) return null;
    var now = this._clientClock();
    if (now >= rec.until) {
      if (forCompanion) { if (this.companion) this.companion.gesture = null; }
      else this._duoGesture = null;
      return null;
    }
    var dur = Math.max(0.3, rec.until - rec.start);
    var t = Math.max(0, now - rec.start);
    var env = Math.sin(Math.PI * Math.max(0, Math.min(1, t / dur)));
    var out = { headYaw: 0, headPitch: 0, headRoll: 0 };
    var typ = rec.type;
    if (typ === 'nod') out.headPitch = Math.sin(t * Math.PI * 4.0) * 0.13 * env;
    else if (typ === 'shake') out.headYaw = Math.sin(t * Math.PI * 5.0) * 0.16 * env;
    else if (typ === 'laugh') { out.headPitch = Math.sin(t * Math.PI * 7.0) * 0.055 * env - 0.03 * env; out.headRoll = Math.sin(t * Math.PI * 3.5) * 0.05 * env; }
    else if (typ === 'tilt') { out.headRoll = 0.13 * env; out.headPitch = -0.025 * env; }
    else if (typ === 'lean') { out.headPitch = 0.075 * env; out.headYaw = 0.03 * env; }
    else if (typ === 'smile') { out.headPitch = -0.035 * env; out.headRoll = 0.03 * env; }
    return out;
  };
  A.prototype.playPair = function (pair, opts) {
    if (!pair || !pair.roles) return false;
    opts = opts || {};
    var now = this._clientClock();
    var ra = pair.roles.a || {}, rb = pair.roles.b || {};
    var tuning = pair.tuning || null;
    if (opts.swap) {
      var tmp = ra; ra = rb; rb = tmp;
      if (tuning && tuning.a && tuning.b) tuning = Object.assign({}, tuning, { a: tuning.b, b: tuning.a });
    }
    var dur = opts.duration ? Number(opts.duration) : (opts.holdMs ? opts.holdMs / 1000 : Math.max(2.0, Math.min(30, Math.max(Number(ra.duration) || 8, Number(rb.duration) || 8))));
    if (this.director && this.director.play) {
      this.director.play({
        id: ra.activity || pair.id, clip: ra.clip || ra.activity, duration: dur,
        scene: pair.scene || '', effect: ''
      }, now - (this.epoch || 0));
    }
    this.setCompanionAction({
      clip: rb.clip || rb.activity, activityId: rb.activity || '', name: pair.name || '',
      role: rb.role || 'act', duration: dur, placement: pair.placement || 'parallel',
      gaze: pair.gaze !== false, pairId: pair.id, scene: pair.scene || '', emotion: opts.emotion || '',
      tuning: tuning
    });
    return true;
  };
  A.prototype.playCompanionActivity = function (activity, opts) {
    if (!activity) return false;
    opts = opts || {};
    this.setCompanionAction({
      clip: activity.clip || activity.id, activityId: activity.id, name: activity.name || activity.id,
      role: 'act', duration: opts.duration || Math.max(2, Number(activity.duration) || 8),
      placement: opts.placement || 'parallel', gaze: opts.gaze !== false,
      pairId: opts.pairId || '', scene: opts.scene || activity.scene || ''
    });
    return true;
  };
  A.prototype._onSceneChange = function (name) {
    if (!this.duo) return;
    this.duo.scene = name;
    if (this.compAction && this.compAction.scene && this.compAction.scene !== name) {
      // Stale action from the previous scene: fall back to a matching idle.
      this.compAction = null; this.duo.pairId = '';
    }
    if (this.companion && this.companion.root) this.companion.root.visible = true;
  };
  A.prototype._playCompanion = function (name, time, forceRestart) {
    var T = root.THREE, comp = this.companion;
    if (!comp || !comp.mixer) return false;
    var map = comp.clipMap || {};
    var clipObj = map[name];
    if (!clipObj) {
      comp.missingClip = name;
      if (name !== 'stand' && map.stand) { name = 'stand'; clipObj = map.stand; }
      else if (name !== 'weight_shift' && map.weight_shift) { name = 'weight_shift'; clipObj = map.weight_shift; }
      else return false;
    }
    comp.missingClip = '';
    var pose = this._poseTypeFor(name);
    if (name !== comp.currentClip || pose !== comp._playingPose || forceRestart) {
      if ((pose || comp._playingPose) && pose !== comp._playingPose) {
        comp.mixer.stopAllAction(); comp.prevAction = comp.action = null;
      }
      comp._playingPose = pose;
      if (comp.action) comp.prevAction = comp.action;
      var act = comp.mixer.clipAction(clipObj);
      act.reset(); act.setLoop(T.LoopRepeat, Infinity); act.enabled = true; act.setEffectiveWeight(1);
      if (comp.prevAction && comp.prevAction !== act) act.crossFadeFrom(comp.prevAction, this.living ? 0.55 : 0.28, false);
      act.play();
      comp.action = act; comp.currentClip = name;
    }
    if ((name.indexOf('ballet_') === 0 || name.indexOf('private_') === 0) && clipObj.duration > 0) {
      comp.action.time = (time || 0) % clipObj.duration;
    }
    return true;
  };
  A.prototype._duoOffsets = function (placement, scene, poseA, poseB, gaze, tuning) {
    var xA, zA = 0, xB, zB = 0, yawA, yawB;
    var lieA = poseA === 'sofa_lie', lieB = poseB === 'sofa_lie';
    if (placement === 'sofa_pair') {
      xA = -0.55; xB = 0.55; yawA = 0.24; yawB = -0.24;
    } else if (placement === 'floor_pair') {
      xA = -0.58; xB = 0.58; yawA = 0.30; yawB = -0.30;
    } else if (placement === 'bed_pair') {
      xA = -0.48; xB = 0.48; yawA = 0; yawB = 0;
    } else if (placement === 'dance_pair') {
      xA = -0.62; xB = 0.62; yawA = 0.06; yawB = -0.06;
    } else if (placement === 'face_pair') {
      xA = -0.50; xB = 0.50; yawA = 0.78; yawB = -0.78;
    } else if (placement === 'studio_pair') {
      xA = -0.58; xB = 0.58; yawA = 0.08; yawB = -0.08;
    } else if (placement === 'fitness_pair') {
      xA = -0.58; xB = 0.58; yawA = 0.06; yawB = -0.06;
    } else if (scene === 'sofa' && (lieA || lieB)) {
      if (lieA) { xA = -0.28; xB = poseB === 'floor' ? 0.62 : 0.82; yawA = 0; yawB = poseB === 'floor' ? -0.28 : 0.0; }
      else { xA = poseA === 'floor' ? -0.62 : -0.82; yawA = poseA === 'floor' ? 0.28 : 0.0; xB = 0.28; yawB = 0; }
    } else if (scene === 'sofa' && (poseA === 'floor' || poseB === 'floor')) {
      xA = -0.58; xB = 0.58; yawA = 0.30; yawB = -0.30;
    } else if (scene === 'sofa') {
      xA = -0.55; xB = 0.55; yawA = 0.24; yawB = -0.24;
    } else if (scene === 'bedroom') {
      xA = -0.48; xB = 0.48; yawA = 0; yawB = 0;
    } else if (scene === 'bathroom') {
      xA = -0.32; xB = 0.32; yawA = 0.15; yawB = -0.15;
    } else {
      xA = -0.55; xB = 0.55; yawA = 0.24; yawB = -0.24;
    }
    // v56: per-pair tuning from the catalog (position, depth, orientation, minimum distance).
    var minSep = 0;
    if (tuning && typeof tuning === 'object') {
      var ta = tuning.a || null, tb = tuning.b || null;
      if (ta) {
        if (isFinite(Number(ta.x))) xA = clamp(Number(ta.x), -1.15, 1.15);
        if (isFinite(Number(ta.z))) zA = clamp(Number(ta.z), -0.35, 0.35);
        if (isFinite(Number(ta.yaw))) yawA = clamp(Number(ta.yaw), -1.0, 1.0);
      }
      if (tb) {
        if (isFinite(Number(tb.x))) xB = clamp(Number(tb.x), -1.15, 1.15);
        if (isFinite(Number(tb.z))) zB = clamp(Number(tb.z), -0.35, 0.35);
        if (isFinite(Number(tb.yaw))) yawB = clamp(Number(tb.yaw), -1.0, 1.0);
      }
      if (isFinite(Number(tuning.min_sep))) minSep = Math.max(0.6, Number(tuning.min_sep));
    }
    if (minSep > 0) {
      var ddx = xB - xA, ddz = zB - zA;
      var sep = Math.sqrt(ddx * ddx + ddz * ddz);
      if (sep > 1e-4 && sep < minSep) {
        var push = (minSep - sep) * 0.5;
        ddx /= sep; ddz /= sep;
        xA -= ddx * push; zA -= ddz * push;
        xB += ddx * push; zB += ddz * push;
      }
    }
    if (gaze === false) { yawA = 0; yawB = 0; }
    return { a: { x: xA, z: zA, yaw: yawA }, b: { x: xB, z: zB, yaw: yawB } };
  };
  A.prototype._applyCompanionLegFold = function (comp, angle, sign) {
    var T = root.THREE, bones = comp.bones;
    if (!bones || !(angle > 1e-4)) return false;
    var lt = bones['b__L_Thigh__'], rt = bones['b__R_Thigh__'];
    if (!lt || !rt) return false;
    var axis = comp._foldAxis || (comp._foldAxis = new T.Vector3());
    var a = comp._foldP1 || (comp._foldP1 = new T.Vector3());
    var b = comp._foldP2 || (comp._foldP2 = new T.Vector3());
    lt.getWorldPosition(a); rt.getWorldPosition(b);
    axis.copy(a).sub(b);
    if (axis.lengthSq() < 1e-8) return false;
    axis.normalize();
    var pq = comp._foldQ1 || (comp._foldQ1 = new T.Quaternion());
    var inv = comp._foldQ2 || (comp._foldQ2 = new T.Quaternion());
    var dq = comp._foldQ3 || (comp._foldQ3 = new T.Quaternion());
    var q = comp._foldQ4 || (comp._foldQ4 = new T.Quaternion());
    var folds = [];
    ['b__L_Thigh__', 'b__R_Thigh__'].forEach(function (n) {
      var bone = bones[n];
      if (!bone || !bone.parent) return;
      var before = bone.quaternion.clone();
      bone.parent.getWorldQuaternion(pq);
      inv.copy(pq).invert();
      dq.setFromAxisAngle(axis, angle * (sign || 1));
      q.copy(inv).multiply(dq).multiply(pq);
      bone.quaternion.premultiply(q);
      folds.push({ bone: bone, before: before, after: bone.quaternion.clone() });
    });
    comp._legFold = folds;
    return folds.length > 0;
  };
  A.prototype._restoreCompanionLegFold = function (comp) {
    var folds = comp._legFold;
    if (!folds || !folds.length) return;
    for (var i = 0; i < folds.length; i++) {
      if (folds[i].bone.quaternion.angleTo(folds[i].after) < 1e-4) folds[i].bone.quaternion.copy(folds[i].before);
    }
    comp._legFold = null;
  };
  A.prototype._updateCompanionArmFlex = function (comp) {
    if (!comp.armTargets || !comp.armTargets.length) return;
    var T = root.THREE;
    var a = comp._armA || (comp._armA = new T.Vector3());
    var b = comp._armB || (comp._armB = new T.Vector3());
    var c = comp._armC || (comp._armC = new T.Vector3());
    for (var i = 0; i < comp.armTargets.length; i++) {
      var t = comp.armTargets[i];
      a.setFromMatrixPosition(t.shoulder.matrixWorld);
      b.setFromMatrixPosition(t.elbow.matrixWorld);
      c.setFromMatrixPosition(t.wrist.matrixWorld);
      var length = a.distanceTo(b) + b.distanceTo(c);
      if (length > 1e-6) {
        var reach = a.distanceTo(c) / length;
        t.values[t.index] = clamp((0.986 - reach) / 0.395, 0, 1);
      }
    }
  };
  A.prototype._groundCompanionPose = function (comp, clip) {
    var T = root.THREE, body = comp.bodyMesh;
    if (!body || !body.skeleton || !comp.groundIndices || !comp.root) return;
    var v = comp._groundVec || (comp._groundVec = new T.Vector3());
    var info = this._poseInfoFor(clip), pose = info.type || '';
    var bed = this.sceneName === 'bedroom';
    var floor = this._groundY();
    if (this.showerOn) floor = 0.07;
    this._restoreCompanionLegFold(comp);
    comp.root.position.set(0, 0, 0);
    var rotX = pose === 'bed_lie' ? -Math.PI / 2 : 0;
    var duoYaw0 = this._duoB.yaw || 0;
    comp.root.rotation.set(rotX, pose === 'bed_lie' ? duoYaw0 : ((info.yaw || 0) + duoYaw0), 0, 'YXZ');
    comp.root.scale.setScalar(1);
    comp.root.updateMatrixWorld(true);
    this._updateCompanionArmFlex(comp);
    if (body.skeleton.update) body.skeleton.update();
    var pos = body.geometry.attributes.position, idx = comp.groundIndices;
    var b = { minX: Infinity, maxX: -Infinity, minY: Infinity, maxY: -Infinity, minZ: Infinity, maxZ: -Infinity };
    function measure() {
      b.minX = b.minY = b.minZ = Infinity; b.maxX = b.maxY = b.maxZ = -Infinity;
      for (var i = 0; i < idx.length; i++) {
        body.boneTransform(idx[i], v); v.applyMatrix4(body.matrixWorld);
        if (v.y < b.minY) b.minY = v.y; if (v.y > b.maxY) b.maxY = v.y;
        if (v.x < b.minX) b.minX = v.x; if (v.x > b.maxX) b.maxX = v.x;
        if (v.z < b.minZ) b.minZ = v.z; if (v.z > b.maxZ) b.maxZ = v.z;
      }
    }
    function regionMin(indices, lo, hi) {
      var list = indices && indices.length ? indices : idx, m = Infinity;
      for (var i = 0; i < list.length; i++) {
        var vi = list[i], ry = pos.getY(vi);
        if (ry < lo || ry > hi) continue;
        body.boneTransform(vi, v); v.applyMatrix4(body.matrixWorld);
        if (v.y < m) m = v.y;
      }
      return isFinite(m) ? m : b.minY;
    }
    measure();
    if (!isFinite(b.minY)) return;
    var pelvis = comp.bones && comp.bones['b__Pelvis__'];
    var pv = comp._pv || (comp._pv = new T.Vector3());
    if (pelvis) pelvis.getWorldPosition(pv); else pv.set(0, 0, 0);
    var head = comp.bones && comp.bones['b__Head__'];
    var hv = comp._hv || (comp._hv = new T.Vector3());
    if (head) head.getWorldPosition(hv); else hv.copy(pv);
    var top = bed ? 0.55 : 0.44;
    var centerZ = bed ? -1.50 : -1.13;
    var edgeZ = bed ? -0.40 : -0.68;
    var focusZ = 0;
    if (pose === 'seat' || pose === 'folded') {
      var sink = 0.015;
      if (!info.feet) {
        var foldAngle = 0, foldSign = 1, foldOk = false;
        for (var pass = 0; pass < 14; pass++) {
          measure();
          var sc = regionMin(comp.seatIndices, 0.78, 1.12);
          var excess = (sc - b.minY) - (top - sink - floor);
          if (excess <= 0.012) break;
          var nextAngle = clamp(foldAngle + excess / 1.35, 0, 0.95);
          if (nextAngle <= 0.004) break;
          if (!foldOk) {
            this._restoreCompanionLegFold(comp);
            if (!this._applyCompanionLegFold(comp, nextAngle, 1)) break;
            comp.root.updateMatrixWorld(true); if (body.skeleton.update) body.skeleton.update();
            measure();
            var exPlus = (regionMin(comp.seatIndices, 0.78, 1.12) - b.minY) - (top - sink - floor);
            if (exPlus > excess - 0.004) {
              this._restoreCompanionLegFold(comp);
              if (!this._applyCompanionLegFold(comp, nextAngle, -1)) break;
              comp.root.updateMatrixWorld(true); if (body.skeleton.update) body.skeleton.update();
              foldSign = -1;
            }
            foldOk = true; foldAngle = nextAngle; continue;
          }
          foldAngle = nextAngle;
          this._restoreCompanionLegFold(comp);
          if (!this._applyCompanionLegFold(comp, foldAngle, foldSign)) break;
          comp.root.updateMatrixWorld(true); if (body.skeleton.update) body.skeleton.update();
        }
        measure();
      }
      var seatY = regionMin(comp.seatIndices, 0.78, 1.12);
      var targetZ = info.z != null ? info.z : -1.00;
      comp.root.position.x = (info.x || 0) - pv.x;
      comp.root.position.y = info.feet ? floor - b.minY : top - sink - seatY;
      comp.root.position.z = targetZ - pv.z;
      focusZ = targetZ + 0.16;
    } else if (pose === 'sofa_lie') {
      var torsoY = regionMin(comp.torsoIndices, 0.78, 1.58);
      comp.root.position.x = (info.x || 0) - (b.minX + b.maxX) / 2;
      comp.root.position.y = top + 0.003 - torsoY;
      comp.root.position.z = centerZ - (b.minZ + b.maxZ) / 2;
      focusZ = centerZ;
    } else if (pose === 'bed_lie') {
      comp.root.position.x = (info.x || 0) - (b.minX + b.maxX) / 2;
      comp.root.position.y = top + 0.003 - b.minY;
      comp.root.position.z = centerZ - (b.minZ + b.maxZ) / 2;
      focusZ = centerZ;
    } else if (pose === 'bed_flat') {
      var torsoYb = regionMin(comp.torsoIndices, 0.78, 1.58);
      var uprightBed = (hv.y - pv.y) > 0.25 && (pv.y - b.minY) > 0.45;
      if (uprightBed) {
        var bedEdgeZ = -0.40;
        var bedSeatY = regionMin(comp.seatIndices, 0.78, 1.12);
        comp.root.position.x = -pv.x;
        comp.root.position.y = Math.max(top - 0.015 - bedSeatY, floor - b.minY);
        comp.root.position.z = bedEdgeZ - pv.z;
        focusZ = bedEdgeZ;
      } else if ((torsoYb - b.minY) > 0.25) {
        comp.root.position.x = (info.x || 0) - (b.minX + b.maxX) / 2;
        comp.root.position.y = top + 0.003 - torsoYb;
        comp.root.position.z = centerZ - (b.minZ + b.maxZ) / 2;
        focusZ = -0.92;
      } else {
        comp.root.position.x = (info.x || 0) - (b.minX + b.maxX) / 2;
        comp.root.position.y = top + 0.003 - b.minY;
        comp.root.position.z = centerZ - (b.minZ + b.maxZ) / 2;
        focusZ = centerZ;
      }
    } else {
      if (!comp._furnitureIdx || comp._furnitureIdxBody !== body) {
        var fp0 = body.geometry.attributes.position, fn0 = fp0.count, fidx0 = [];
        for (var fi0 = 0; fi0 < fn0; fi0++) { if (fp0.getY(fi0) <= 1.08 || fi0 % 6 === 0) fidx0.push(fi0); }
        comp._furnitureIdx = fidx0;
        comp._furnitureIdxBody = body;
      }
      var fv = new T.Vector3();
      b.minX = b.minY = b.minZ = Infinity;
      b.maxX = b.maxY = b.maxZ = -Infinity;
      for (var fk0 = 0; fk0 < comp._furnitureIdx.length; fk0++) {
        body.boneTransform(comp._furnitureIdx[fk0], fv); fv.applyMatrix4(body.matrixWorld);
        if (fv.x < b.minX) b.minX = fv.x; if (fv.x > b.maxX) b.maxX = fv.x;
        if (fv.y < b.minY) b.minY = fv.y; if (fv.y > b.maxY) b.maxY = fv.y;
        if (fv.z < b.minZ) b.minZ = fv.z; if (fv.z > b.maxZ) b.maxZ = fv.z;
      }
      comp.root.position.x = -pv.x;
      comp.root.position.y = floor - b.minY;
      var frontZ = Math.max(0, edgeZ + 0.10 - b.minZ);
      comp.root.position.z = frontZ;
      focusZ = frontZ;
    }
    comp.root.position.x += this._duoB.x;
    comp.root.position.z += this._duoB.z || 0;
    var baseRootZ = comp.root.position.z;
    // v57: same anti-sink resolver as the primary actor (no body/leg penetration into sofa or bed).
    if ((pose === 'seat' || pose === 'folded' || pose === 'sofa_lie' || pose === 'bed_flat' || pose === 'bed_lie') && I.furniturePenetration) {
      if (!comp._furnitureIdx || comp._furnitureIdxBody !== body) {
        var fp = body.geometry.attributes.position, fn = fp.count, fidx = [];
        for (var fi = 0; fi < fn; fi++) { if (fp.getY(fi) <= 1.08 || fi % 6 === 0) fidx.push(fi); }
        comp._furnitureIdx = fidx;
        comp._furnitureIdxBody = body;
      }
      var furScene = bed ? 'bedroom' : 'sofa';
      var guard = 0, boundsDirty = false, lieFoldDone = false, seatShiftTotal = 0, bedShiftTotal = 0;
      comp.root.updateMatrixWorld(true);
      if (body.skeleton.update) body.skeleton.update();
      var pen = I.furniturePenetration(body, comp._furnitureIdx, furScene, floor);
      while (pen && pen.body && pen.body.depth > 0.012 && guard++ < 6) {
        var w = pen.body;
        if (pose === 'seat' || pose === 'folded') {
          if (w.region === 'sofa_back') {
            var fwd = Math.min(0.18, (-1.56) - w.z + 0.015);
            if (fwd > 0.002) comp.root.position.z += fwd;
            else comp.root.position.y += Math.max(0.002, 0.443 - w.y);
          } else if (w.region === 'sofa_arm') {
            var inward = (w.x >= 0 ? -1 : 1) * Math.min(0.12, w.depth + 0.015);
            comp.root.position.x += inward;
            if (guard >= 3) comp.root.position.y += Math.max(0.002, 0.443 - w.y);
          } else if (w.y < 0.32 && w.z > -1.12 && seatShiftTotal < 0.34) {
            var sh = Math.min(0.32, (-0.665) - w.z + 0.012, 0.34 - seatShiftTotal);
            if (sh > 0.002) { comp.root.position.z += sh; seatShiftTotal += sh; }
            else comp.root.position.y += Math.max(0.002, 0.443 - w.y);
          } else {
            comp.root.position.y += Math.max(0.002, 0.443 - w.y);
          }
        } else if (pose === 'sofa_lie') {
          if (w.restY < 0.95 && !lieFoldDone && w.region !== 'sofa_back') {
            var bestA = 0, bestS = 0, bestD = w.depth;
            var fcache = this._sofaFoldCache || (this._sofaFoldCache = {});
            var fkey = clip || '';
            var fc = fcache[fkey];
            if (fc && !fc.fail) {
              this._restoreCompanionLegFold(comp);
              if (this._applyCompanionLegFold(comp, fc.a, fc.s)) {
                comp.root.updateMatrixWorld(true); if (body.skeleton.update) body.skeleton.update();
                var pc = I.furniturePenetration(body, comp._furnitureIdx, 'sofa', floor);
                var dc = pc && pc.body ? pc.body.depth : 0;
                if (dc <= 0.012) { bestA = fc.a; bestS = fc.s; bestD = dc; }
                else this._restoreCompanionLegFold(comp);
              }
            }
            if (!bestS && !(fc && fc.fail)) {
              var cands = [0.3, 0.45, 0.6, 0.75, 0.9, 1.05];
              for (var si = 0; si < 2 && bestD > 0.012; si++) {
                var sgn = si === 0 ? 1 : -1;
                for (var ci = 0; ci < cands.length; ci++) {
                  this._restoreCompanionLegFold(comp);
                  if (!this._applyCompanionLegFold(comp, cands[ci], sgn)) continue;
                  comp.root.updateMatrixWorld(true); if (body.skeleton.update) body.skeleton.update();
                  var p2 = I.furniturePenetration(body, comp._furnitureIdx, 'sofa', floor);
                  var d2 = p2 && p2.body ? p2.body.depth : 0;
                  if (d2 < bestD - 0.006) { bestD = d2; bestA = cands[ci]; bestS = sgn; if (d2 <= 0.012) break; }
                }
              }
              if (bestS) fcache[fkey] = { a: bestA, s: bestS };
              else fcache[fkey] = { fail: true };
            }
            this._restoreCompanionLegFold(comp);
            if (bestS) {
              this._applyCompanionLegFold(comp, bestA, bestS);
              lieFoldDone = true; boundsDirty = true;
            } else {
              comp.root.position.y += Math.max(0.002, 0.443 - w.y);
            }
          } else {
            comp.root.position.y += Math.max(0.002, 0.443 - w.y);
          }
        } else {
          if (w.z > -1.45 && bedShiftTotal < 0.36) {
            var bsh = Math.min(0.32, (-0.355) - w.z + 0.01, 0.36 - bedShiftTotal);
            if (bsh > 0.002) { comp.root.position.z += bsh; bedShiftTotal += bsh; }
            else comp.root.position.y += Math.max(0.002, 0.553 - w.y);
          } else {
            comp.root.position.y += Math.max(0.002, 0.553 - w.y);
          }
        }
        comp.root.updateMatrixWorld(true);
        if (body.skeleton.update) body.skeleton.update();
        pen = I.furniturePenetration(body, comp._furnitureIdx, furScene, floor);
      }
      if (pen && pen.floor && pen.floor.depth > 0.012) {
        comp.root.position.y += pen.floor.depth + 0.002;
        comp.root.updateMatrixWorld(true);
        if (body.skeleton.update) body.skeleton.update();
        pen = I.furniturePenetration(body, comp._furnitureIdx, furScene, floor);
      }
      focusZ += comp.root.position.z - baseRootZ;
      if (boundsDirty) {
        var keepPos = comp.root.position.clone();
        comp.root.position.set(0, 0, 0);
        comp.root.updateMatrixWorld(true); if (body.skeleton.update) body.skeleton.update();
        measure();
        comp.root.position.copy(keepPos);
      }
    }
    comp.root.updateMatrixWorld(true);
    if (body.skeleton.update) body.skeleton.update();
    comp._lastBounds = {
      minX: b.minX + comp.root.position.x, maxX: b.maxX + comp.root.position.x,
      minY: b.minY + comp.root.position.y, maxY: b.maxY + comp.root.position.y,
      minZ: b.minZ + comp.root.position.z, maxZ: b.maxZ + comp.root.position.z
    };
    comp._focusZ = focusZ;
    comp._poseType = pose;
  };
  A.prototype._resetCompanionFace = function (comp) {
    if (!comp || !comp.bones) return;
    for (var i = 0; i < FACE_BONES.length; i++) {
      var n = FACE_BONES[i], bone = comp.bones[n], q = comp.rest && comp.rest[n];
      if (bone && q) bone.quaternion.copy(q);
    }
  };
  A.prototype._partnerGaze = function (forCompanion) {
    var T = root.THREE, comp = this.companion;
    if (!this.duo.active || !this.duo.gaze || !comp || !comp.root || !this.root) return null;
    var ownBones = forCompanion ? comp.bones : this.bones;
    var otherBones = forCompanion ? this.bones : comp.bones;
    var ownRoot = forCompanion ? comp.root : this.root;
    var ownPose = forCompanion ? comp._playingPose : (this._playingPose || '');
    var otherPose = forCompanion ? (this._playingPose || '') : comp._playingPose;
    if (/bed_lie|bed_flat|sofa_lie/.test(ownPose || '') || /bed_lie|bed_flat|sofa_lie/.test(otherPose || '')) return null;
    if (!ownBones || !otherBones) return null;
    var ownHead = ownBones['b__Head__'], otherHead = otherBones['b__Head__'];
    if (!ownHead || !otherHead) return null;
    var a = this._gazeA || (this._gazeA = new T.Vector3());
    var b = this._gazeB || (this._gazeB = new T.Vector3());
    ownHead.getWorldPosition(a); otherHead.getWorldPosition(b);
    var dx = b.x - a.x, dy = b.y - a.y, dz = b.z - a.z;
    var horiz = Math.sqrt(dx * dx + dz * dz);
    if (horiz > 3.0) return null;
    var yaw = Math.atan2(dx, dz);
    // Convert world yaw into the actor's local yaw frame.
    var rq = ownRoot.quaternion;
    var e = this._gazeE || (this._gazeE = new T.Euler(0, 0, 0, 'YXZ'));
    e.setFromQuaternion(rq, 'YXZ');
    var localYaw = yaw - e.y;
    while (localYaw > Math.PI) localYaw -= Math.PI * 2;
    while (localYaw < -Math.PI) localYaw += Math.PI * 2;
    var yawOut = clamp(localYaw, -0.60, 0.60) * 0.82;
    var pitchOut = clamp(-Math.atan2(dy, Math.max(0.2, horiz)), -0.22, 0.22) * 0.72;
    return { yaw: yawOut, pitch: pitchOut };
  };
  A.prototype._applyCompanionFace = function (comp, now, dt, mouth) {
    var T = root.THREE, b = comp.bones, r = comp.rest;
    if (!b || !r) return;
    var t = now || 0;
    var gaze = this._partnerGaze(true);
    var gest = this._duoGestureOffset(true);
    var mouthArr = mouth || [0, 0, 0];
    var openAmt = Math.max(0, Math.min(1, (mouthArr[0] || 0) / 10));
    var talking = !!(mouthArr && (Math.abs(mouthArr[0] || 0) > 0.02 || Math.abs(mouthArr[1] || 0) > 0.02 || Math.abs(mouthArr[2] || 0) > 0.02));
    var role = this.compAction && this.compAction.role;
    var procedural = !talking && role === 'talk' && !(comp.segments && comp.segments.length);
    if (procedural) {
      talking = true;
      openAmt = 0.28 + 0.22 * Math.abs(Math.sin(t * 7.1) * Math.sin(t * 2.3 + 0.7));
    }
    var w = (mouthArr && mouthArr[1]) || 0, rd = (mouthArr && mouthArr[2]) || 0;
    if (talking) {
      if (b['b__Jaw__'] && r['b__Jaw__']) {
        var hinge = this._restAxisInParentFor(comp, 'b__Jaw__', new T.Vector3(1, 0, 0));
        b['b__Jaw__'].quaternion.premultiply(new T.Quaternion().setFromAxisAngle(hinge, -openAmt * 0.25));
      }
      ['b__L_Mouth__', 'b__R_Mouth__'].forEach(function (n, i) {
        if (b[n] && r[n]) {
          var sign = i === 0 ? 1 : -1;
          b[n].quaternion.multiply(new T.Quaternion().setFromAxisAngle(new T.Vector3(0, 1, 0), sign * (w * 0.11 - rd * 0.075)));
        }
      }, this);
      ['b__L_UpLip__', 'b__R_UpLip__'].forEach(function (n) {
        if (b[n] && r[n]) b[n].quaternion.multiply(new T.Quaternion().setFromAxisAngle(new T.Vector3(1, 0, 0), openAmt * (0.035 + rd * 0.03)));
      }, this);
      ['b__L_LoLip__', 'b__R_LoLip__'].forEach(function (n) {
        if (b[n] && r[n]) b[n].quaternion.multiply(new T.Quaternion().setFromAxisAngle(new T.Vector3(1, 0, 0), -openAmt * (0.03 + w * 0.025)));
      }, this);
    }
    var gx = Math.sin(t * 0.31 + 0.5) * 0.035 + (gaze ? gaze.yaw * 0.45 : 0);
    var gy = Math.sin(t * 0.23 + 1.1) * 0.02 + (gaze ? gaze.pitch * 0.45 : 0);
    ['b__L_Eye__', 'b__R_Eye__'].forEach(function (n) {
      if (b[n] && r[n]) {
        var ex = this._restAxisInParentFor(comp, n, new T.Vector3(1, 0, 0));
        var ey = this._restAxisInParentFor(comp, n, new T.Vector3(0, 0, 1));
        var dq = new T.Quaternion().setFromAxisAngle(ey, gx).multiply(new T.Quaternion().setFromAxisAngle(ex, gy));
        b[n].quaternion.premultiply(dq);
      }
    }, this);
    var emo = comp.emotionId || '';
    var browAmt = 0.035 + openAmt * 0.08;
    if (emo === 'happy' || emo === 'flirty' || emo === 'playful') browAmt += 0.025;
    if (emo === 'annoyed' || emo === 'tired' || emo === 'bored') browAmt += 0.02;
    if (emo === 'shy') browAmt -= 0.01;
    ['b__L_InBrow__', 'b__L_MidBrow__', 'b__L_OutBrow__', 'b__R_InBrow__', 'b__R_MidBrow__', 'b__R_OutBrow__'].forEach(function (n) {
      if (b[n] && r[n]) b[n].quaternion.multiply(new T.Quaternion().setFromAxisAngle(new T.Vector3(1, 0, 0), -browAmt));
    });
    var step = (typeof dt === 'number' && dt > 0) ? dt : 0.016;
    comp._blinkT += step;
    if (comp._blinkT >= comp._blinkNext) {
      comp._blinkT = 0;
      comp._blinkNext = comp._doubleBlink ? 5.4 : (2.2 + Math.random() * 3.0);
      comp._doubleBlink = !comp._doubleBlink;
    }
    var bp = comp._blinkT / 0.16;
    var blink = bp < 1 ? Math.sin(Math.PI * Math.min(1, bp)) : 0;
    if (comp._doubleBlink && bp >= 1.05 && bp < 1.75) blink = Math.sin(Math.PI * Math.min(1, (bp - 1.05) / 0.7));
    var bl = clamp(blink, 0, 1);
    if (emo === 'tired') bl = Math.max(bl, 0.18);
    ['b__L_UpLid__', 'b__R_UpLid__'].forEach(function (n) {
      if (b[n] && r[n]) b[n].quaternion.multiply(new T.Quaternion().setFromAxisAngle(new T.Vector3(1, 0, 0), bl * 0.38));
    });
    ['b__L_LoLid__', 'b__R_LoLid__'].forEach(function (n) {
      if (b[n] && r[n]) b[n].quaternion.multiply(new T.Quaternion().setFromAxisAngle(new T.Vector3(1, 0, 0), -bl * 0.09));
    });
    var headYaw = Math.sin(t * 0.27 + 0.9) * 0.03 + (gaze ? gaze.yaw : 0);
    var headPitch = Math.sin(t * 0.21 + 0.3) * 0.02 + (gaze ? gaze.pitch : 0) + (talking ? 0.012 : 0);
    if (role === 'listen') headPitch += Math.sin(t * 1.7) * 0.012;
    var headRoll = Math.sin(t * 0.15 + 1.7) * 0.02;
    if (emo === 'shy') { headPitch += 0.07; headYaw *= 0.6; }
    else if (emo === 'tired' || emo === 'bored') { headPitch += 0.045; headRoll += 0.035; }
    else if (emo === 'flirty') { headRoll += 0.055; headPitch -= 0.015; }
    else if (emo === 'annoyed') { headPitch += 0.02; headYaw *= 1.15; }
    if (gest) { headYaw += gest.headYaw; headPitch += gest.headPitch; headRoll += gest.headRoll; }
    var hq = new T.Quaternion().setFromEuler(new T.Euler(headPitch, headYaw, headRoll, 'YXZ'));
    if (b['b__Head__'] && r['b__Head__']) b['b__Head__'].quaternion.premultiply(this._restGlobalDeltaInParentFor(comp, 'b__Head__', hq));
    if (b['b__Neck__'] && r['b__Neck__']) {
      var nq = new T.Quaternion().setFromEuler(new T.Euler(headPitch * 0.34, headYaw * 0.34, headRoll * 0.34, 'YXZ'));
      b['b__Neck__'].quaternion.premultiply(this._restGlobalDeltaInParentFor(comp, 'b__Neck__', nq));
    }
  };
  A.prototype._stepCompanion = function (now, dt) {
    var comp = this.companion;
    if (!comp || !comp.root || !comp.bodyMesh) return;
    if (this.virtualCylinder || this.showerOn || !this.duo.active) {
      if (comp.root) comp.root.visible = false;
      return;
    }
    comp.root.visible = true;
    var clip = this._idleCompanionClip();
    if (this.compAction && this.compAction.clip && now < this.compAction.holdUntil) {
      if (comp.clipMap && comp.clipMap[this.compAction.clip] && now >= (this.compAction.startAt || 0)) clip = this.compAction.clip;
    } else if (this.compAction && now >= this.compAction.holdUntil) {
      this.compAction = null; this.duo.pairId = ''; this.duo.tuning = null;
    }
    var poseA = this._poseTypeFor(this.currentClip);
    var poseB = this._poseTypeFor(clip);
    var off = this._duoOffsets(this.duo.placement, this.sceneName, poseA, poseB, this.duo.gaze, this.duo.tuning);
    if (!this._duoInit) {
      this._duoA.x = off.a.x; this._duoA.z = off.a.z; this._duoA.yaw = off.a.yaw;
      this._duoB.x = off.b.x; this._duoB.z = off.b.z; this._duoB.yaw = off.b.yaw;
      this._duoInit = true;
    } else {
      var k = 1 - Math.exp(-Math.max(0.001, dt || 0.016) * 3.6);
      this._duoA.x += (off.a.x - this._duoA.x) * k;
      this._duoA.z += (off.a.z - this._duoA.z) * k;
      this._duoA.yaw += (off.a.yaw - this._duoA.yaw) * k;
      this._duoB.x += (off.b.x - this._duoB.x) * k;
      this._duoB.z += (off.b.z - this._duoB.z) * k;
      this._duoB.yaw += (off.b.yaw - this._duoB.yaw) * k;
    }
    if (this.root) {
      this.root.position.x += this._duoA.x;
      this.root.position.z += this._duoA.z;
      if (!poseA) this.root.rotation.y = this._duoA.yaw;
      else this.root.rotation.y += this._duoA.yaw;
      this.root.updateMatrixWorld(true);
      if (this.bodyMesh && this.bodyMesh.skeleton && this.bodyMesh.skeleton.update) this.bodyMesh.skeleton.update();
    }
    this._playCompanion(clip, now, false);
    this._resetCompanionFace(comp);
    if (comp.mixer) comp.mixer.update(dt || 0.016);
    if (comp.segments && comp.segments.length) {
      comp.segments = comp.segments.filter(function (s) { return s.start + s.duration > now - 0.25; });
      if (!comp.segments.length) comp.speaking = false;
    }
    var compMouth = (comp.segments && comp.segments.length && root.JannikMouthAt)
      ? root.JannikMouthAt(comp.segments, now) : [0, 0, 0];
    this._applyCompanionFace(comp, now, dt, compMouth);
    this._groundCompanionPose(comp, clip);
    this._duoCamera();
  };
  A.prototype._duoCamera = function () {
    var comp = this.companion;
    if (!comp || !comp.root || !comp.root.visible || !this.duo.active) return;
    if (!this.camera || !this._lastBounds || !comp._lastBounds) return;
    var T = root.THREE;
    var a = this._lastBounds, b = comp._lastBounds;
    var minX = Math.min(a.minX, b.minX), maxX = Math.max(a.maxX, b.maxX);
    var minY = Math.min(a.minY, b.minY), maxY = Math.max(a.maxY, b.maxY);
    var minZ = Math.min(a.minZ, b.minZ), maxZ = Math.max(a.maxZ, b.maxZ);
    var width = Math.max(0.7, maxX - minX), height = Math.max(0.9, maxY - minY);
    var cx = (minX + maxX) / 2, cz = (minZ + maxZ) / 2, cy = (minY + maxY) / 2;
    var poseA = this._playingPose || '', poseB = comp._playingPose || '';
    var lying = /bed_lie|bed_flat|sofa_lie/.test(poseA) || /bed_lie|bed_flat|sofa_lie/.test(poseB);
    var bed = this.sceneName === 'bedroom';
    var cam = this.camera;
    var target = this._duoCamTarget || (this._duoCamTarget = new T.Vector3());
    var tY = lying ? (bed ? Math.min(0.74, Math.max(0.52, cy)) : Math.min(0.64, Math.max(0.46, cy)))
      : clamp(cy, 0.62, 1.05);
    target.set(cx * 0.35, tY, lying ? cz : cz + 0.04);
    var angle = lying ? (bed ? 0.87 : 0.43) : 0.24;
    var yaw = lying && bed ? 0.28 : (this.sceneName === 'living' ? -0.11 : 0.07);
    var aspect = cam.aspect || 0.75;
    var dist = Math.max(lying ? 3.5 : 3.6, height * 2.32, (width + 0.34) * 2 / aspect * 1.03);
    if (this.view === 'portrait') dist = Math.max(dist, 3.9);
    cam.fov = 34;
    cam.position.set(Math.sin(yaw) * Math.cos(angle), Math.sin(angle), Math.cos(yaw) * Math.cos(angle))
      .multiplyScalar(dist).add(target);
    cam.lookAt(target); cam.updateProjectionMatrix(); cam.updateMatrixWorld(true);
  };
  A.prototype.scanCompanionFurniture = function (clips, scene, fracs) {
    var comp = this.companion;
    if (!comp || !comp.root || !comp.bodyMesh || !comp.mixer || !comp.clipMap || !this.sceneGroups || !this.sceneGroups[scene]) return [];
    fracs = (Array.isArray(fracs) && fracs.length ? fracs : [0.15, 0.4, 0.65, 0.9]);
    var prevScene = this.sceneName, prevClip = comp.currentClip, prevTime = comp.action ? comp.action.time : 0;
    var prevA = { x: this._duoA.x, z: this._duoA.z, yaw: this._duoA.yaw },
      prevB = { x: this._duoB.x, z: this._duoB.z, yaw: this._duoB.yaw };
    this.setScene(scene);
    this._duoA.x = 0; this._duoA.z = 0; this._duoA.yaw = 0;
    this._duoB.x = 0; this._duoB.z = 0; this._duoB.yaw = 0;
    if (!comp._furnitureIdx || comp._furnitureIdxBody !== comp.bodyMesh) {
      var pos = comp.bodyMesh.geometry.attributes.position, n = pos.count, idx = [];
      for (var i = 0; i < n; i++) { if (pos.getY(i) <= 1.08 || i % 6 === 0) idx.push(i); }
      comp._furnitureIdx = idx;
      comp._furnitureIdxBody = comp.bodyMesh;
    }
    var floor = this._groundY(), out = [];
    for (var ci = 0; ci < clips.length; ci++) {
      var name = clips[ci];
      if (!comp.clipMap[name]) { out.push({ clip: name, missing: true }); continue; }
      this._restoreCompanionLegFold(comp);
      comp.mixer.stopAllAction();
      comp.action = null; comp.prevAction = null; comp.currentClip = ''; comp._playingPose = '';
      this._playCompanion(name, 0, true);
      if (!comp.action || comp.currentClip !== name) { out.push({ clip: name, missing: true }); continue; }
      var dur = Math.max(0.05, comp.clipMap[name].duration || 1), bodyMax = null, legsMax = null, floorMax = null, worstAt = null;
      for (var fi = 0; fi < fracs.length; fi++) {
        var frac = fracs[fi];
        this._restoreCompanionLegFold(comp);
        comp.action.time = Math.max(0, Math.min(dur - 0.001, dur * frac));
        comp.mixer.update(0);
        this._groundCompanionPose(comp, name);
        comp.root.updateMatrixWorld(true);
        var m = I.furniturePenetration ? I.furniturePenetration(comp.bodyMesh, comp._furnitureIdx, scene, floor) : null;
        if (!m) continue;
        if (m.body && (!bodyMax || m.body.depth > bodyMax.depth)) { bodyMax = m.body; worstAt = frac; }
        if (m.legs && (!legsMax || m.legs.depth > legsMax.depth)) legsMax = m.legs;
        if (m.floor && (!floorMax || m.floor.depth > floorMax.depth)) floorMax = m.floor;
      }
      var info = this._poseInfoFor(name);
      out.push({ clip: name, pose: info.type || '', dur: Math.round(dur * 1000) / 1000,
        body: bodyMax, legs: legsMax, floor: floorMax, worstAt: worstAt });
    }
    this._restoreCompanionLegFold(comp);
    comp.mixer.stopAllAction();
    comp.action = null; comp.prevAction = null; comp.currentClip = ''; comp._playingPose = '';
    this._duoA.x = prevA.x; this._duoA.z = prevA.z; this._duoA.yaw = prevA.yaw;
    this._duoB.x = prevB.x; this._duoB.z = prevB.z; this._duoB.yaw = prevB.yaw;
    if (prevScene && this.sceneGroups[prevScene]) this.setScene(prevScene);
    if (prevClip && comp.clipMap[prevClip] && comp.mixer) {
      this._playCompanion(prevClip, 0, true);
      if (comp.action) { comp.action.time = Math.max(0, prevTime || 0); comp.mixer.update(0); }
      this._groundCompanionPose(comp, prevClip);
    }
    return out;
  };
  A.prototype.getCompanionMetrics = function () {
    var comp = this.companion;
    if (!comp || !comp.root || !comp.bodyMesh || !comp.bones) return null;
    var T = root.THREE;
    var bounds = comp._lastBounds || null;
    var pv = new T.Vector3(), hv = new T.Vector3();
    if (comp.bones['b__Pelvis__']) comp.bones['b__Pelvis__'].getWorldPosition(pv);
    if (comp.bones['b__Head__']) comp.bones['b__Head__'].getWorldPosition(hv);
    return {
      active: !!this.duo.active, visible: !!comp.root.visible, avatar: comp.avatar, outfit: comp.outfit,
      loadedAvatar: comp.loadedAvatar, loadedOutfit: comp.loadedOutfit,
      clip: comp.currentClip, pose: comp._poseType || '', missingClip: comp.missingClip || '',
      bounds: bounds, pelvis: [pv.x, pv.y, pv.z], head: [hv.x, hv.y, hv.z],
      root: [comp.root.position.x, comp.root.position.y, comp.root.position.z], yaw: comp.root.rotation.y,
      pairId: this.duo.pairId || '', placement: this.duo.placement || '',
      action: this.compAction ? { clip: this.compAction.clip, activity: this.compAction.activityId, role: this.compAction.role, pairId: this.compAction.pairId } : null
    };
  };
  A.prototype.getDuoMetrics = function () {
    var a = this.getPoseMetrics();
    var b = this.getCompanionMetrics();
    if (!a || !b) return { active: false, primary: a, companion: b };
    var dx = (a.pelvis ? a.pelvis[0] : 0) - b.pelvis[0];
    var dz = (a.pelvis ? a.pelvis[2] : 0) - b.pelvis[2];
    var headDx = (a.head ? a.head[0] : 0) - b.head[0];
    var headDy = (a.head ? a.head[1] : 0) - b.head[1];
    var headDz = (a.head ? a.head[2] : 0) - b.head[2];
    return {
      active: !!(this.duo && this.duo.active && b.visible), primary: a, companion: b,
      separation: Math.sqrt(dx * dx + dz * dz),
      headDistance: Math.sqrt(headDx * headDx + headDy * headDy + headDz * headDz),
      pairId: this.duo ? this.duo.pairId : '', placement: this.duo ? this.duo.placement : '',
      tuning: this.duo ? (this.duo.tuning || null) : null
    };
  };
})(typeof window !== 'undefined' ? window : globalThis);
