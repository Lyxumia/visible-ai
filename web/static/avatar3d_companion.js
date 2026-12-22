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
    this._compForceRestart = false;
    this._pairSync = null;
    this.duo = { active: false, placement: 'parallel', gaze: true, pairId: '', scene: '', sync: 'start' };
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
    // v71: basis/hallway context is per companion avatar (apartment room), not
    // inherited from the primary scene; isolated mode still passes spec.bathroom.
    var compCtx = String(spec.context || (spec.room === 'sauna' ? 'sauna' : (spec.room === 'bathroom' ? 'bathroom' : '')) || '');
    if (!compCtx && spec.bathroom) compCtx = this.sceneName === 'sauna' ? 'sauna' : 'bathroom';
    var baseArea = !!(spec.bathroom || compCtx === 'sauna' || compCtx === 'bathroom'
      || spec.room === 'sauna' || spec.room === 'bathroom');
    var outfit = spec.outfit || 'alltag';
    if (outfit === 'privat') outfit = 'nude';
    if (baseArea) outfit = 'basis';
    if ((outfit === 'nude' || outfit === 'basis') && !this.privateOn && !(outfit === 'basis' && (spec.bathroom || baseArea))) {
      outfit = spec.fallbackOutfit || 'alltag';
    }
    if (!/^(alltag|sport|nude|basis)$/.test(outfit)) outfit = 'alltag';
    // Private-mode exit: never keep a protected companion model in memory/on screen.
    if (this.companion && (this.companion.loadedOutfit === 'nude' || this.companion.loadedOutfit === 'basis')
        && outfit !== 'nude' && outfit !== 'basis') {
      this._disposeCompanion();
    }
    if (!this.companion) {
      var want = avatar + '|' + outfit + '|' + compCtx;
      if ((!this.compLoading || this._compWant !== want) && this._compCanLoad(want)) this._loadCompanionModel(avatar, outfit, compCtx);
      this.duo.active = false;
      return;
    }
    if (this.companion.avatar !== avatar || this.companion.outfit !== outfit || (this.companion.modelContext || '') !== compCtx) {
      var want2 = avatar + '|' + outfit + '|' + compCtx;
      if ((!this.compLoading || this._compWant !== want2) && this._compCanLoad(want2)) this._loadCompanionModel(avatar, outfit, compCtx);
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
    if (this._hideActorProp) this._hideActorProp('companion');
    this.duo.active = false;
  };
  A.prototype._disposeCompanion = function () {
    this.companionToken++;
    if (this.companion && this.companion.root) this._disposeRoot(this.companion.root);
    this.companion = null;
    this.compLoading = false;
    this._compWant = '';
    this._compFailKey = '';
    this._compRetryAt = 0;
    this._compRetryCount = 0;
    this._compForceRestart = false;
    this._pairSync = null;
    this.duo.active = false;
    this._duoInit = false;
    this._duoA = { x: 0, z: 0, yaw: 0 };
    this._duoB = { x: 0, z: 0, yaw: 0 };
    if (this._hideActorProp) this._hideActorProp('companion');
  };
  A.prototype._compCanLoad = function (want) {
    if (this._compFailKey !== want) return true;
    var now = (typeof performance !== 'undefined' ? performance.now() : Date.now());
    return !this._compRetryAt || now >= this._compRetryAt;
  };
  A.prototype._loadCompanionModel = function (avatar, outfit, compCtx) {
    var self = this, token = ++this.companionToken;
    this.compLoading = true;
    var ctx = String(compCtx || '');
    this._compWant = avatar + '|' + outfit + '|' + ctx;
    var file = (outfit === 'nude' || outfit === 'privat') ? 'nude' : outfit;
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
      var basisOk = ctx === 'sauna' || ctx === 'bathroom' || self.basisContext || self.sceneName === 'sauna';
      if ((outfit === 'nude' || outfit === 'basis') && !self.privateOn && !(outfit === 'basis' && basisOk)) return null;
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
        self._compRetryCount = 0; self._compRetryAt = 0; self._compFailKey = '';
        self._installCompanion(gltf, avatar, outfit);
        if (self.companion) self.companion.modelContext = ctx;
      });
    }).catch(function (e) {
      if (token !== self.companionToken) return;
      self.compLoading = false;
      self._compRetryCount = (self._compRetryCount || 0) + 1;
      var now = (typeof performance !== 'undefined' ? performance.now() : Date.now());
      self._compRetryAt = now + Math.min(5000, 700 * Math.pow(1.8, Math.min(5, self._compRetryCount)));
      self._compFailKey = self._compWant;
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
    if (this._pruneOverlayMeshes) this._pruneOverlayMeshes(comp.root);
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
      groundIndices: this.groundIndices, seatIndices: this.seatIndices, torsoIndices: this.torsoIndices,
      buttIndices: this.buttIndices, thighIndices: this.thighIndices, backIndices: this.backIndices, lowerIndices: this.lowerIndices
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
      comp.buttIndices = this.buttIndices; comp.thighIndices = this.thighIndices;
      comp.backIndices = this.backIndices; comp.lowerIndices = this.lowerIndices;
      comp._seatFoldCache = {}; comp._sofaFoldCache = {}; comp._furnitureFoldCache = {}; comp._furnitureIdx = null; comp._furnitureIdxBody = null;
    } finally {
      this.root = saved.root; this.bones = saved.bones; this.rest = saved.rest; this.restPos = saved.restPos;
      this.armTargets = saved.armTargets; this._armA = saved._armA; this._armB = saved._armB; this._armC = saved._armC;
      this._retarget = saved._retarget; this._retargetAvatar = saved._retargetAvatar; this._retargetClips = saved._retargetClips;
      this._rootFrames = saved._rootFrames; this.clipMap = saved.clipMap; this.bodyMesh = saved.bodyMesh;
      this.groundIndices = saved.groundIndices; this.seatIndices = saved.seatIndices; this.torsoIndices = saved.torsoIndices;
      this.buttIndices = saved.buttIndices; this.thighIndices = saved.thighIndices; this.backIndices = saved.backIndices; this.lowerIndices = saved.lowerIndices;
    }
    comp.mixer = new T.AnimationMixer(comp.root);
    comp._groundVec = new T.Vector3(); comp._tmpA = new T.Vector3(); comp._tmpB = new T.Vector3();
    this.companion = comp;
    this.compLoading = false;
    this._duoInit = false;
    this._duoA = { x: 0, z: 0, yaw: 0 };
    this._duoB = { x: 0, z: 0, yaw: 0 };
    this.duo.active = true;
    this._compForceRestart = false;
    var resume = this.compAction;
    var nowC = this._clientClock();
    if (resume && resume.clip && comp.clipMap && comp.clipMap[resume.clip] && nowC < (resume.holdUntil || resume.endedAt || 0)) {
      // Outfit-/Modellwechsel: laufende Aktion mit korrekter Phase fortsetzen,
      // statt den zweiten Avatar mit einer Idle-Pose neu zu starten.
      var started = resume.startedAt != null ? resume.startedAt : (resume.startAt != null ? resume.startAt : nowC);
      this._playCompanion(resume.clip, Math.max(0, nowC - started), true);
      comp.mixer.update(0);
      this._groundCompanionPose(comp, resume.clip);
      this.duo.active = true;
    } else {
      this._playCompanion(this._idleCompanionClip(), 0, true);
    }
    if (this._preloadOutfits) { try { this._preloadOutfits(avatar); } catch (e) {} }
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
    if (!desc || !desc.clip) {
      this.compAction = null;
      this.duo.pairId = '';
      this.duo.tuning = null;
      this._pairSync = null;
      return;
    }
    var dur = Math.max(0.1, Number(desc.duration) || 8);
    // Gemeinsame Zeitbasis: beide Rollen starten zur selben Zeit und enden zur
    // selben Zeit; Rollen-Verzögerungen aus alten Katalogen werden ignoriert.
    var started = Number(desc.startedAt);
    if (!isFinite(started) || started < now - 60) started = now;
    this.compAction = {
      clip: String(desc.clip), activityId: desc.activityId || '', name: desc.name || '',
      role: desc.role || 'act', duration: dur,
      startedAt: started, holdUntil: started + dur, endedAt: started + dur,
      placement: desc.placement || 'parallel', gaze: desc.gaze !== false,
      pairId: desc.pairId || '', scene: desc.scene || '',
      emotion: desc.emotion || '', tuning: desc.tuning || null,
      startAt: started
    };
    this.duo.placement = this.compAction.placement;
    this.duo.gaze = this.compAction.gaze;
    this.duo.pairId = this.compAction.pairId;
    this.duo.tuning = this.compAction.tuning;
    this.duo.sync = desc.sync || 'start';
    this._compForceRestart = true;
    if (!this.compAction.pairId) this._pairSync = null;
    if (this.companion) this.duo.active = true;
  };
  A.prototype.getPairSyncMetrics = function () {
    var now = this._clientClock();
    var comp = this.companion;
    var act = this.compAction;
    var prim = this.director ? this.director.action : null;
    var pClip = prim ? prim.clip : (this.currentClip || '');
    var pElapsed = 0;
    if (this._pairSync && this._pairSync.startedAt != null) pElapsed = Math.max(0, now - this._pairSync.startedAt);
    else if (prim && prim.startedAt != null) pElapsed = Math.max(0, now - prim.startedAt);
    var cElapsed = act ? Math.max(0, now - (act.startedAt != null ? act.startedAt : now)) : 0;
    return {
      now: now,
      pairId: (this._pairSync && this._pairSync.pairId) || (act && act.pairId) || this.duo.pairId || '',
      startedAt: this._pairSync ? this._pairSync.startedAt : (act ? act.startedAt : 0),
      duration: this._pairSync ? this._pairSync.duration : (act ? act.duration : 0),
      primaryClip: pClip, companionClip: act ? act.clip : (comp ? comp.currentClip : ''),
      primaryActionTime: this.action ? Number(this.action.time || 0) : 0,
      companionActionTime: comp && comp.action ? Number(comp.action.time || 0) : 0,
      primaryElapsed: Math.round(pElapsed * 1000) / 1000,
      companionElapsed: Math.round(cElapsed * 1000) / 1000,
      drift: Math.round((pElapsed - cElapsed) * 1000) / 1000,
      startSkew: this._pairSync ? Math.round((this._pairSync.companionStartedAt - this._pairSync.startedAt) * 1000) / 1000 : 0,
      primaryActive: !!(prim && now < (prim.until || 0)),
      companionActive: !!(act && now < (act.holdUntil || 0)),
      placement: this.duo.placement, companionLoaded: !!(comp && comp.root)
    };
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
  A.prototype.setDuoSpeaking = function (speaker) {
    this._duoSpeaking = String(speaker || '');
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
    // Eine gemeinsame Uhrzeit für beide Rollen; kein separater B-Start-Delay.
    var now = this._clientClock();
    var ra = pair.roles.a || {}, rb = pair.roles.b || {};
    var tuning = pair.tuning || null;
    if (opts.swap) {
      var tmp = ra; ra = rb; rb = tmp;
      if (tuning && tuning.a && tuning.b) tuning = Object.assign({}, tuning, { a: tuning.b, b: tuning.a });
    }
    // Synchronisierte Startzeit und gemeinsame Dauer (mindestens ein voller
    // Durchlauf beider Rollen, damit der Abschluss zusammenfällt).
    var maxDur = Math.max(Number(ra.duration) || 8, Number(rb.duration) || 8);
    var dur = opts.duration ? Number(opts.duration) : (opts.holdMs ? opts.holdMs / 1000 : Math.max(2.0, Math.min(40, maxDur)));
    dur = Math.max(0.5, dur);
    if (tuning && tuning.timing) tuning = Object.assign({}, tuning, { timing: { a_delay_s: 0, b_delay_s: 0 } });
    if (this.director && this.director.play) {
      this.director.play({
        id: ra.activity || pair.id, clip: ra.clip || ra.activity, duration: dur,
        scene: pair.scene || '', effect: '', pairId: pair.id, placement: pair.placement || 'parallel',
        role: ra.role || 'act', syncStart: now
      }, now - (this.epoch || 0));
      if (this.director.action) {
        this.director.action.pairId = pair.id;
        this.director.action.startedAt = now;
        this.director.action.placement = pair.placement || 'parallel';
      }
    }
    this.setCompanionAction({
      clip: rb.clip || rb.activity, activityId: rb.activity || '', name: pair.name || '',
      role: rb.role || 'act', duration: dur, placement: pair.placement || 'parallel',
      gaze: pair.gaze !== false, pairId: pair.id, scene: pair.scene || '', emotion: opts.emotion || '',
      tuning: tuning, startedAt: now, startAt: now, sync: 'start'
    });
    this._pairSync = {
      pairId: pair.id, startedAt: now, companionStartedAt: now, duration: dur,
      primaryClip: ra.clip || ra.activity, companionClip: rb.clip || rb.activity,
      placement: pair.placement || 'parallel', swap: !!opts.swap
    };
    return true;
  };
  A.prototype.playCompanionActivity = function (activity, opts) {
    if (!activity) return false;
    opts = opts || {};
    this._pairSync = null;
    this.setCompanionAction({
      clip: activity.clip || activity.id, activityId: activity.id, name: activity.name || activity.id,
      role: 'act', duration: opts.duration || Math.max(2, Number(activity.duration) || 8),
      placement: opts.placement || 'parallel', gaze: opts.gaze !== false,
      pairId: opts.pairId || '', scene: opts.scene || activity.scene || '',
      startedAt: opts.startedAt != null ? opts.startedAt : this._clientClock()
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
      if (clipObj.duration > 0) comp.action.time = Math.abs(Number(time) || 0) % clipObj.duration;
    } else if (forceRestart && comp.action && clipObj.duration > 0) {
      comp.action.time = Math.abs(Number(time) || 0) % clipObj.duration;
    }
    return true;
  };
  A.prototype._duoOffsets = function (placement, scene, poseA, poseB, gaze, tuning) {
    var xA, zA = 0, xB, zB = 0, yawA, yawB;
    var lieA = poseA === 'sofa_lie', lieB = poseB === 'sofa_lie';
    if (scene === 'kitchen' || scene === 'study' || scene === 'sauna') {
      xA = 0; xB = 0; zA = 0; zB = 0; yawA = 0; yawB = 0;
    } else if (placement === 'sofa_pair') {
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
        if (isFinite(Number(ta.yaw))) yawA = clamp(Number(ta.yaw), -Math.PI, Math.PI);
      }
      if (tb) {
        if (isFinite(Number(tb.x))) xB = clamp(Number(tb.x), -1.15, 1.15);
        if (isFinite(Number(tb.z))) zB = clamp(Number(tb.z), -0.35, 0.35);
        if (isFinite(Number(tb.yaw))) yawB = clamp(Number(tb.yaw), -Math.PI, Math.PI);
      }
      if (isFinite(Number(tuning.min_sep))) minSep = Math.max(0.35, Number(tuning.min_sep));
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
  A.prototype._restoreCompanionLegFold = function (comp, force) {
    var folds = comp._legFold;
    if (!folds || !folds.length) return;
    for (var i = 0; i < folds.length; i++) {
      if (force || folds[i].bone.quaternion.angleTo(folds[i].after) < 1e-4) folds[i].bone.quaternion.copy(folds[i].before);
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
    var body = comp && comp.bodyMesh;
    if (!body || !body.skeleton || !comp.root) return;
    this._pairPoseActive = !!(this.duo && this.duo.pairId);
    var info = this._poseInfoFor(clip), pose = info.type || '';
    var T = root.THREE, bed = this.sceneName === 'bedroom', self = this;
    var v = comp._groundVec || (comp._groundVec = new T.Vector3());
    var floor = this._groundY();
    if (this.showerOn) floor = 0.07;
    this._restoreCompanionLegFold(comp);
    var prevPos = comp.root.position.clone(), prevYaw = comp.root.rotation.y;
    comp.root.position.set(0, 0, 0);
    var yaw = (info.yaw || 0) + ((this._duoB && this._duoB.yaw) || 0);
    var rotY = yaw;
    if (pose === 'bed_flat' && info.rotateY) rotY = yaw + info.rotateY;
    comp.root.rotation.set(0, rotY, 0, 'YXZ');
    comp.root.scale.setScalar(1);
    function upd() {
      comp.root.updateMatrixWorld(true);
      if (body.skeleton.update) body.skeleton.update();
    }
    upd();
    this._updateCompanionArmFlex(comp);
    upd();
    if (!comp._furnitureIdx || comp._furnitureIdxBody !== body) {
      var fp0 = body.geometry.attributes.position, fn0 = fp0.count, fidx0 = [];
      for (var fi0 = 0; fi0 < fn0; fi0++) { if (fp0.getY(fi0) <= 1.08 || fi0 % 6 === 0) fidx0.push(fi0); }
      comp._furnitureIdx = fidx0; comp._furnitureIdxBody = body;
    }
    var idx = comp.groundIndices;
    var butt = comp.buttIndices && comp.buttIndices.length ? comp.buttIndices : idx;
    var thigh = comp.thighIndices && comp.thighIndices.length ? comp.thighIndices : [];
    var torso = comp.torsoIndices && comp.torsoIndices.length ? comp.torsoIndices : idx;
    var back = comp.backIndices && comp.backIndices.length ? comp.backIndices : torso;
    var lower = comp.lowerIndices && comp.lowerIndices.length ? comp.lowerIndices : idx;
    function minYOf(list) {
      var m = Infinity;
      for (var i = 0; i < list.length; i++) {
        body.boneTransform(list[i], v); v.applyMatrix4(body.matrixWorld);
        if (v.y < m) m = v.y;
      }
      return isFinite(m) ? m : null;
    }
    function minZOf(list) {
      var m = Infinity;
      for (var i = 0; i < list.length; i++) {
        body.boneTransform(list[i], v); v.applyMatrix4(body.matrixWorld);
        if (v.z < m) m = v.z;
      }
      return isFinite(m) ? m : null;
    }
    function boundsOf(list) {
      var b = { minX: Infinity, maxX: -Infinity, minY: Infinity, maxY: -Infinity, minZ: Infinity, maxZ: -Infinity };
      for (var i = 0; i < list.length; i++) {
        body.boneTransform(list[i], v); v.applyMatrix4(body.matrixWorld);
        if (v.x < b.minX) b.minX = v.x; if (v.x > b.maxX) b.maxX = v.x;
        if (v.y < b.minY) b.minY = v.y; if (v.y > b.maxY) b.maxY = v.y;
        if (v.z < b.minZ) b.minZ = v.z; if (v.z > b.maxZ) b.maxZ = v.z;
      }
      return b;
    }
    function bonePos(name) {
      var b = comp.bones && comp.bones[name];
      if (!b) return null;
      var o = new T.Vector3(); b.getWorldPosition(o); return o;
    }
    function foldThighsToFloor(list, cacheKey) {
      var low = minYOf(list);
      self._lowDebug = { low: low, floor: floor, key: cacheKey };
      if (low == null || low >= floor - 0.005) return { a: 0, s: 1, applied: false };
      var cache = {};
      var bestSign = 1, bestLift = -Infinity; self._foldTests = [];
      for (var si = 0; si < 2; si++) {
        var sgn = si === 0 ? 1 : -1;
        self._restoreCompanionLegFold(comp, true);
        if (!self._applyCompanionLegFold(comp, 0.25, sgn)) continue;
        upd();
        var ly = minYOf(list);
        var lift = (ly != null ? ly : -Infinity) - low;
        self._foldDebug = { low: low, testSign: sgn, testY: ly, lift: lift };
        self._foldTests.push({ sign: sgn, y: ly, lift: lift });
        if (lift > bestLift) { bestLift = lift; bestSign = sgn; }
      }
      self._restoreCompanionLegFold(comp, true); upd();
      self._foldAfterRestore = minYOf(list);
      var out = { a: 0, s: 1, applied: false };
      if (bestLift > 0.002) {
        var lo = 0, hi = 0.95;
        for (var it = 0; it < 12; it++) {
          var mid = (lo + hi) / 2;
          self._restoreCompanionLegFold(comp, true);
          if (!self._applyCompanionLegFold(comp, mid, bestSign)) break;
          upd();
          var my = minYOf(list);
          if (my != null && my < floor + 0.004) lo = mid; else hi = mid;
        }
        self._restoreCompanionLegFold(comp, true); upd();
        if (hi > 0.008 && self._applyCompanionLegFold(comp, hi, bestSign)) {
          upd();
          var after = minYOf(list);
          if (after != null && after > low + 0.003) out = { a: hi, s: bestSign, applied: true };
          else { self._restoreCompanionLegFold(comp, true); upd(); }
        } else { self._restoreCompanionLegFold(comp, true); upd(); }
      }
      cache[cacheKey] = out; self._foldDebug = { low: low, tests: self._foldTests, bestSign: bestSign, bestLift: bestLift, out: out, afterRestore: self._foldAfterRestore, finalLow: minYOf(list) };
      return out;
    }
    var top = bed ? 0.55 : 0.44;
    var centerZ = bed ? -1.50 : -1.13;
    var edgeZ = bed ? -0.40 : -0.68;
    var focusZ = 0, camPose = pose, camZoom = 1;
    var startPen = null, finalPen = null, guard = 0, foldUsed = false, debugDy = 0, debugDz = 0;

    var sceneAnchor = (!this.virtualCylinder && (this.sceneName === 'kitchen' || this.sceneName === 'study' || this.sceneName === 'sauna') && this._sceneAnchorFor)
      ? this._sceneAnchorFor(clip, 'companion') : null;
    this._sceneAnchorCurrentComp = sceneAnchor;
    if (sceneAnchor) {
      var sFloor = sceneAnchor.floorY != null ? Number(sceneAnchor.floorY) : floor;
      comp.root.rotation.set(0, Number(sceneAnchor.yaw) || 0, 0, 'YXZ');
      comp.root.position.set(0, 0, 0); upd();
      var sb = boundsOf(idx);
      comp.root.position.y = sFloor - sb.minY; upd();
      var spv = bonePos('b__Pelvis__') || new T.Vector3();
      comp.root.position.x = (Number(sceneAnchor.x) || 0) - spv.x;
      comp.root.position.z = (Number(sceneAnchor.z) || 0) - spv.z;
      upd();
      focusZ = Number(sceneAnchor.focusZ != null ? sceneAnchor.focusZ : sceneAnchor.z) || 0;
      comp._poseType = '';
      comp._focusZ = focusZ;
      comp._lastBounds = boundsOf(idx);
      comp._groundKey = 'anchor|' + clip + '|' + this.sceneName; comp._groundPrevValid = true; comp._groundBlend = null;
      this._restoreCompanionLegFold(comp, true);
      return;
    }
    if (pose === 'seat' || pose === 'folded') {
      var sink = 0.012;
      var cContactSet = (comp.seatIndices && comp.seatIndices.length) ? comp.seatIndices : butt.concat(thigh);
      var by = minYOf(cContactSet); if (by == null) by = minYOf(butt); if (by == null) by = minYOf(idx);
      comp.root.position.y = (top - sink) - by;
      upd();
      var pv = bonePos('b__Pelvis__') || new T.Vector3();
      var targetZ = info.z != null ? info.z : -1.02;
      comp.root.position.x = (info.x || 0) - pv.x;
      comp.root.position.z = targetZ - pv.z;
      comp.root.position.x += (this._duoB && this._duoB.x) || 0;
      comp.root.position.z += (this._duoB && this._duoB.z) || 0;
      upd();
      var lowY = minYOf(lower);
      var compact = pose === 'folded' || (lowY != null && lowY > floor + 0.10);
      var hv = bonePos('b__Head__');
      var pv2 = bonePos('b__Pelvis__') || pv;
      var reclined = !!info.back || (hv && (hv.z - pv2.z) < -0.17);
      if (compact || reclined) {
        var desiredBack = reclined ? -1.555 : -1.50;
        var bz = minZOf(back);
        if (bz != null) { comp.root.position.z += desiredBack - bz; upd(); }
      }
      if (!compact) {
        var fkey = (comp.currentClip || '') + '|' + pose + '|' + Math.round((info.yaw || 0) * 100) / 100;
        var fr = foldThighsToFloor(lower, fkey);
        foldUsed = !!fr.applied;
      }
      var fIdx = comp._furnitureIdx;
      upd();
      var pen = I.furniturePenetration(body, fIdx, 'sofa', floor);
      startPen = pen && pen.body ? { depth: pen.body.depth, region: pen.body.region, restY: pen.body.restY, y: pen.body.y, z: pen.body.z } : null;
      var y0 = comp.root.position.y, z0 = comp.root.position.z, seatShift = 0;
      while (pen && pen.body && pen.body.depth > 0.024 && guard++ < 12) {
        var w = pen.body;
        if (w.region === 'sofa_back') {
          var fwd = Math.min(0.14, (-1.56) - w.z + 0.012);
          if (fwd > 0.002) comp.root.position.z += fwd;
          else break;
        } else if (w.region === 'sofa_arm') {
          var inward = (w.x >= 0 ? -1 : 1) * Math.min(0.14, w.depth + 0.015);
          comp.root.position.x += inward;
        } else if (w.region === 'sofa_seat') {
          if (compact && w.restY < 0.68 && w.depth > 0.02 && w.z > -1.16 && seatShift < 0.26) {
            var shc = Math.min(0.10, w.depth + 0.01, 0.26 - seatShift);
            if (shc > 0.002) { comp.root.position.z += shc; seatShift += shc; }
            else if (w.depth > 0.015) comp.root.position.y += Math.min(0.035, w.depth - 0.012);
            else break;
          } else if (w.depth > 0.015) {
            var cLift = Math.min(0.055, w.depth - 0.012);
            if (cLift > 0.001) comp.root.position.y += cLift;
            else break;
          } else break;
        } else {
          if (seatShift < 0.88) {
            var sh2 = Math.min(0.12, w.depth + 0.025, 0.88 - seatShift);
            if (sh2 > 0.002) { comp.root.position.z += sh2; seatShift += sh2; }
            else break;
          } else break;
        }
        upd();
        pen = I.furniturePenetration(body, fIdx, 'sofa', floor);
      }
      if (pen && pen.floor && pen.floor.depth > 0.012) {
        comp.root.position.y += Math.min(0.11, pen.floor.depth + 0.003);
        upd();
        pen = I.furniturePenetration(body, fIdx, 'sofa', floor);
      }
      finalPen = pen;
      debugDy = Math.round((comp.root.position.y - y0) * 1000) / 1000;
      debugDz = Math.round((comp.root.position.z - z0) * 1000) / 1000;
      var fp = bonePos('b__Pelvis__') || pv;
      focusZ = fp.z + 0.16;
    } else if (pose === 'sofa_lie') {
      var b0 = boundsOf(idx);
      comp.root.position.x = (info.x || 0) - (b0.minX + b0.maxX) / 2;
      comp.root.position.z = centerZ + (info.z || 0) - (b0.minZ + b0.maxZ) / 2;
      comp.root.position.x += (this._duoB && this._duoB.x) || 0;
      comp.root.position.z += (this._duoB && this._duoB.z) || 0;
      upd();
      var cy = minYOf(torso); if (cy == null) cy = minYOf(idx);
      comp.root.position.y = (top + 0.003) - cy;
      upd();
      var fIdx2 = comp._furnitureIdx;
      var pen2 = I.furniturePenetration(body, fIdx2, 'sofa', floor);
      startPen = pen2 && pen2.body ? { depth: pen2.body.depth, region: pen2.body.region, restY: pen2.body.restY, y: pen2.body.y, z: pen2.body.z } : null;
      var lieFoldDone = false;
      while (pen2 && pen2.body && pen2.body.depth > 0.024 && guard++ < 8) {
        var w2 = pen2.body;
        if (w2.restY < 0.95 && !lieFoldDone && w2.region !== 'sofa_back') {
          var bestA = 0, bestS = 0, bestD = w2.depth;
          var fcache = comp._sofaFoldCache || (comp._sofaFoldCache = {});
          var fkey2 = (comp.currentClip || '') + '|' + Math.round((info.yaw || 0) * 100) / 100;
          var fc = fcache[fkey2];
          if (fc && !fc.fail) {
            this._restoreCompanionLegFold(comp, true);
            if (this._applyCompanionLegFold(comp, fc.a, fc.s)) {
              upd();
              var pc = I.furniturePenetration(body, fIdx2, 'sofa', floor);
              var dc = pc && pc.body ? pc.body.depth : 0;
              if (dc <= 0.024) { bestA = fc.a; bestS = fc.s; bestD = dc; }
              else this._restoreCompanionLegFold(comp, true);
            }
          }
          if (!bestS && !(fc && fc.fail)) {
            var cands = [0.3, 0.45, 0.6, 0.75, 0.9, 1.05];
            for (var si2 = 0; si2 < 2 && bestD > 0.024; si2++) {
              var sgn2 = si2 === 0 ? 1 : -1;
              for (var ci = 0; ci < cands.length; ci++) {
                this._restoreCompanionLegFold(comp, true);
                if (!this._applyCompanionLegFold(comp, cands[ci], sgn2)) continue;
                upd();
                var p3 = I.furniturePenetration(body, fIdx2, 'sofa', floor);
                var d3 = p3 && p3.body ? p3.body.depth : 0;
                if (d3 < bestD - 0.006) { bestD = d3; bestA = cands[ci]; bestS = sgn2; if (d3 <= 0.024) break; }
              }
            }
            if (bestS) fcache[fkey2] = { a: bestA, s: bestS };
            else fcache[fkey2] = { fail: true };
          }
          this._restoreCompanionLegFold(comp, true);
          if (bestS) { this._applyCompanionLegFold(comp, bestA, bestS); upd(); lieFoldDone = true; foldUsed = true; }
          else { comp.root.position.y += Math.min(0.02, Math.max(0.001, w2.depth - 0.024)); upd(); }
        } else if (w2.region === 'sofa_back') {
          var fwd2 = Math.min(0.12, (-1.56) - w2.z + 0.012);
          if (fwd2 > 0.002) comp.root.position.z += fwd2; else comp.root.position.y += Math.min(0.02, Math.max(0.001, w2.depth - 0.024));
          upd();
        } else {
          comp.root.position.y += Math.min(0.02, Math.max(0.001, w2.depth - 0.024));
          upd();
        }
        pen2 = I.furniturePenetration(body, fIdx2, 'sofa', floor);
      }
      if (pen2 && pen2.floor && pen2.floor.depth > 0.014) {
        comp.root.position.y += Math.min(0.025, pen2.floor.depth + 0.002);
        upd(); pen2 = I.furniturePenetration(body, fIdx2, 'sofa', floor);
      }
      finalPen = pen2;
      var bl = boundsOf(idx);
      focusZ = (bl.minZ + bl.maxZ) / 2;
    } else if (pose === 'bed_edge') {
      var sinkB = 0.012;
      var byB = minYOf(butt); if (byB == null) byB = minYOf(idx);
      comp.root.position.y = (top - sinkB) - byB;
      upd();
      var pvB = bonePos('b__Pelvis__') || new T.Vector3();
      comp.root.position.x = (info.x || 0) - pvB.x;
      comp.root.position.z = (edgeZ + 0.11) - pvB.z;
      comp.root.position.x += (this._duoB && this._duoB.x) || 0;
      comp.root.position.z += (this._duoB && this._duoB.z) || 0;
      upd();
      var frB = foldThighsToFloor(lower, (comp.currentClip || '') + '|bed_edge|' + Math.round((info.yaw || 0) * 100) / 100);
      foldUsed = !!frB.applied;
      var fIdx3 = comp._furnitureIdx;
      upd();
      var pen3 = I.furniturePenetration(body, fIdx3, 'bedroom', floor);
      startPen = pen3 && pen3.body ? { depth: pen3.body.depth, region: pen3.body.region, restY: pen3.body.restY, y: pen3.body.y, z: pen3.body.z } : null;
      var bedShift = 0, y0b = comp.root.position.y, z0b = comp.root.position.z;
      while (pen3 && pen3.body && pen3.body.depth > 0.024 && guard++ < 8) {
        var w3 = pen3.body;
        if (w3.z < edgeZ + 0.06 && bedShift < 0.20) {
          var sh3 = Math.min(0.08, w3.depth + 0.015, 0.20 - bedShift);
          if (sh3 > 0.002) { comp.root.position.z += sh3; bedShift += sh3; }
          else comp.root.position.y += Math.min(0.02, Math.max(0.001, w3.depth - 0.024));
        } else if (w3.z < edgeZ + 0.06) {
          comp.root.position.y += Math.min(0.02, Math.max(0.001, w3.depth - 0.024));
        } else {
          comp.root.position.z += Math.min(0.08, w3.depth + 0.01);
        }
        upd();
        pen3 = I.furniturePenetration(body, fIdx3, 'bedroom', floor);
      }
      if (pen3 && pen3.floor && pen3.floor.depth > 0.014) {
        comp.root.position.y += Math.min(0.025, pen3.floor.depth + 0.002);
        upd(); pen3 = I.furniturePenetration(body, fIdx3, 'bedroom', floor);
      }
      finalPen = pen3;
      debugDy = Math.round((comp.root.position.y - y0b) * 1000) / 1000;
      debugDz = Math.round((comp.root.position.z - z0b) * 1000) / 1000;
      var fpB = bonePos('b__Pelvis__') || pvB;
      focusZ = fpB.z;
      camPose = 'seat';
    } else if (pose === 'bed_hang') {
      var sinkH = 0.012;
      var contactH = torso.concat(butt);
      var byH = minYOf(contactH); if (byH == null) byH = minYOf(butt); if (byH == null) byH = minYOf(idx);
      comp.root.position.y = (top - sinkH) - byH;
      upd();
      var pvH = bonePos('b__Pelvis__') || new T.Vector3();
      comp.root.position.x = (info.x || 0) - pvH.x;
      comp.root.position.z = 0;
      upd();
      var bH = boundsOf(idx);
      comp.root.position.z = centerZ + (info.z || 0) - (bH.minZ + bH.maxZ) / 2;
      comp.root.position.x += (this._duoB && this._duoB.x) || 0;
      comp.root.position.z += (this._duoB && this._duoB.z) || 0;
      upd();
      var fIdx4 = comp._furnitureIdx;
      function lowMinZ4() {
        var m = Infinity;
        for (var ii = 0; ii < fIdx4.length; ii++) {
          body.boneTransform(fIdx4[ii], v); v.applyMatrix4(body.matrixWorld);
          if (v.y < top - 0.12 && v.z < m) m = v.z;
        }
        return m;
      }
      var lm = lowMinZ4();
      if (isFinite(lm) && lm < edgeZ + 0.045) { comp.root.position.z += (edgeZ + 0.045 - lm); upd(); }
      var pen4 = I.furniturePenetration(body, fIdx4, 'bedroom', floor);
      startPen = pen4 && pen4.body ? { depth: pen4.body.depth, region: pen4.body.region, restY: pen4.body.restY, y: pen4.body.y, z: pen4.body.z } : null;
      var hangShift = 0, y0h = comp.root.position.y, z0h = comp.root.position.z;
      while (pen4 && pen4.body && pen4.body.depth > 0.024 && guard++ < 10) {
        var w4 = pen4.body;
        if (w4.y < top - 0.10 && w4.z < edgeZ + 0.045 && hangShift < 0.95) {
          // A leg/foot hanging below the mattress still lies over the bed footprint:
          // slide the whole pose toward the foot edge until the legs hang free.
          var sh4 = Math.min(0.12, (edgeZ + 0.05) - w4.z, 0.95 - hangShift);
          if (sh4 > 0.002) { comp.root.position.z += sh4; hangShift += sh4; }
          else comp.root.position.y += Math.min(0.02, Math.max(0.001, w4.depth - 0.024));
        } else if (w4.y < top - 0.10) {
          comp.root.position.z += Math.min(0.10, w4.depth + 0.01);
        } else if (w4.depth > 0.045) {
          comp.root.position.y += Math.min(0.03, w4.depth - 0.035);
        } else {
          break;
        }
        upd();
        pen4 = I.furniturePenetration(body, fIdx4, 'bedroom', floor);
      }
      if (pen4 && pen4.floor && pen4.floor.depth > 0.016) {
        comp.root.position.y += Math.min(0.02, pen4.floor.depth);
        upd(); pen4 = I.furniturePenetration(body, fIdx4, 'bedroom', floor);
      }
      finalPen = pen4;
      debugDy = Math.round((comp.root.position.y - y0h) * 1000) / 1000;
      debugDz = Math.round((comp.root.position.z - z0h) * 1000) / 1000;
      var bH2 = boundsOf(idx);
      focusZ = (bH2.minZ + bH2.maxZ) / 2;
      camPose = 'bed_flat'; camZoom = 1.22;
    } else if (pose === 'bed_flat' || pose === 'bed_floor') {
      comp.root.position.z = 0; comp.root.position.x = 0; upd();
      var bF = boundsOf(idx);
      comp.root.position.x = (info.x || 0) - (bF.minX + bF.maxX) / 2;
      var pvF = bonePos('b__Pelvis__') || new T.Vector3();
      var targetP = pose === 'bed_floor' ? -1.50 : -1.45;
      comp.root.position.z = targetP - pvF.z;
      comp.root.position.x += (this._duoB && this._duoB.x) || 0;
      comp.root.position.z += (this._duoB && this._duoB.z) || 0;
      upd();
      var bF1 = boundsOf(idx);
      if (bF1.maxZ > -0.43) {
        var dzF = -0.43 - bF1.maxZ;
        if (bF1.minZ + dzF >= -2.56) { comp.root.position.z += dzF; upd(); bF1 = boundsOf(idx); }
      }
      if (bF1.minZ < -2.56) {
        var dzF2 = -2.56 - bF1.minZ;
        if (bF1.maxZ + dzF2 <= -0.43) { comp.root.position.z += dzF2; upd(); bF1 = boundsOf(idx); }
      }
      var byF = minYOf(idx); if (byF == null) byF = minYOf(idx);
      comp.root.position.y = (top + 0.003) - byF;
      upd();
      var fIdx5 = comp._furnitureIdx;
      var pen5 = I.furniturePenetration(body, fIdx5, 'bedroom', floor);
      startPen = pen5 && pen5.body ? { depth: pen5.body.depth, region: pen5.body.region, restY: pen5.body.restY, y: pen5.body.y, z: pen5.body.z } : null;
      var y0f = comp.root.position.y, z0f = comp.root.position.z;
      while (pen5 && pen5.body && pen5.body.depth > 0.024 && guard++ < 6) {
        comp.root.position.y += Math.min(0.04, Math.max(0.001, pen5.body.depth - 0.022));
        upd(); pen5 = I.furniturePenetration(body, fIdx5, 'bedroom', floor);
      }
      if (pen5 && pen5.floor && pen5.floor.depth > 0.014) {
        comp.root.position.y += Math.min(0.03, pen5.floor.depth + 0.002);
        upd(); pen5 = I.furniturePenetration(body, fIdx5, 'bedroom', floor);
      }
      finalPen = pen5;
      debugDy = Math.round((comp.root.position.y - y0f) * 1000) / 1000;
      debugDz = Math.round((comp.root.position.z - z0f) * 1000) / 1000;
      var fpF = bonePos('b__Pelvis__') || pvF;
      focusZ = fpF.z;
      camPose = 'bed_flat';
    } else {
      // Floor pose in sofa/bedroom: measure the full body sample so no foot/hand
      // penetrates the floor and the whole body stays in front of sofa/bed.
      var cFloorIdx = comp._furnitureIdx && comp._furnitureIdx.length ? comp._furnitureIdx : idx;
      var bFloor = boundsOf(cFloorIdx);
      var pvFloor = bonePos('b__Pelvis__') || new T.Vector3();
      comp.root.position.x = -pvFloor.x;
      comp.root.position.y = floor - bFloor.minY;
      var frontZ = Math.max(0, edgeZ + 0.10 - bFloor.minZ);
      comp.root.position.z = frontZ + ((this._duoB && this._duoB.z) || 0);
      comp.root.position.x += (this._duoB && this._duoB.x) || 0;
      upd();
      var bFloor2 = boundsOf(cFloorIdx);
      if (bFloor2.minY < floor - 0.002) comp.root.position.y += floor - bFloor2.minY;
      focusZ = frontZ;
      camPose = 'floor';
          }
    if (this.sceneName === 'bathroom' && !this.virtualCylinder) {
      var spot = this._bathCompanionSpot ? this._bathCompanionSpot() : { x: 0.02, z: 0.62, yaw: 0.14 };
      comp.root.rotation.y = Number(spot.yaw) || 0;
      upd();
      var cPel = bonePos('b__Pelvis__');
      if (cPel) {
        comp.root.position.x += (Number(spot.x) || 0) - cPel.x;
        comp.root.position.z += (Number(spot.z) || 0) - cPel.z;
      }
      focusZ = (Number(spot.z) || 0.62);
      upd();
    }
    var nowMs = (typeof performance !== 'undefined' ? performance.now() : Date.now());
    var gkey = pose + '|' + (clip || '') + '|' + this.sceneName;
    if (!this._debugPaused && !this._debugNoSmooth && comp._groundKey && comp._groundKey !== gkey && comp._groundPrevValid) {
      comp._groundBlend = { fromX: prevPos.x, fromY: prevPos.y, fromZ: prevPos.z, fromYaw: prevYaw,
        start: nowMs, dur: 420 };
    }
    comp._groundKey = gkey; comp._groundPrevValid = true;
    if (!this._debugPaused && !this._debugNoSmooth && comp._groundBlend) {
      var bl = comp._groundBlend, u = Math.max(0, Math.min(1, (nowMs - bl.start) / bl.dur));
      var su = u * u * (3 - 2 * u);
      comp.root.position.x = bl.fromX + (comp.root.position.x - bl.fromX) * su;
      comp.root.position.y = bl.fromY + (comp.root.position.y - bl.fromY) * su;
      comp.root.position.z = bl.fromZ + (comp.root.position.z - bl.fromZ) * su;
      var tyaw = comp.root.rotation.y, dyaw = tyaw - bl.fromYaw;
      while (dyaw > Math.PI) dyaw -= Math.PI * 2; while (dyaw < -Math.PI) dyaw += Math.PI * 2;
      comp.root.rotation.y = bl.fromYaw + dyaw * su;
      if (u >= 1) comp._groundBlend = null;
    } else if (this._debugPaused || this._debugNoSmooth) {
      comp._groundBlend = null;
    }
    upd();
    var fb = boundsOf(idx);
    comp._lastBounds = { minX: fb.minX, maxX: fb.maxX, minY: fb.minY, maxY: fb.maxY, minZ: fb.minZ, maxZ: fb.maxZ };
    comp._focusZ = focusZ;
    comp._poseType = pose;
    comp._lastGroundDebug = { pose: pose, dy: debugDy, dz: debugDz, guard: guard, fold: foldUsed,
      start: startPen, end: finalPen && finalPen.body ? { depth: finalPen.body.depth, region: finalPen.body.region, y: finalPen.body.y } : null };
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
    var tune = this.duo && this.duo.tuning;
    var contactMode = tune ? (tune.head_contact || tune.contact || '') : '';
    var contactTurn = contactMode === 'kiss' || contactMode === 'kiss_side' || contactMode === 'embrace' || contactMode === 'embrace_side' || contactMode === 'hand_face' || contactMode === 'comfort';
    var yawLimit = contactTurn ? 0.78 : 0.60;
    var yawOut = clamp(localYaw, -yawLimit, yawLimit) * (contactTurn ? 0.94 : 0.82);
    var pitchOut = clamp(-Math.atan2(dy, Math.max(0.2, horiz)), -0.22, 0.22) * 0.72;
    if (contactTurn) {
      // v68: forehead kiss / embrace / face contact lean the head gently toward the partner.
      if (contactMode === 'kiss' || contactMode === 'kiss_side') pitchOut += 0.11;
      else if (contactMode === 'embrace' || contactMode === 'embrace_side') pitchOut += 0.055;
      else pitchOut += 0.03;
    }
    return { yaw: yawOut, pitch: pitchOut };
  };
  A.prototype._applyCompanionFace = function (comp, now, dt, mouth) {
    var T = root.THREE, b = comp.bones, r = comp.rest;
    if (!b || !r) return;
    var t = now || 0;
    var gaze = this._partnerGaze(true);
    var propGaze = this._propGaze && this._propGaze.companion;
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
    var gx = Math.sin(t * 0.31 + 0.5) * 0.035 + (gaze ? gaze.yaw * 0.45 : 0) + (propGaze ? propGaze.yaw * 0.50 : 0);
    var gy = Math.sin(t * 0.23 + 1.1) * 0.02 + (gaze ? gaze.pitch * 0.45 : 0) + (propGaze ? propGaze.pitch * 0.45 : 0);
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
    var headYaw = Math.sin(t * 0.27 + 0.9) * 0.03 + (gaze ? gaze.yaw : 0) + (propGaze ? propGaze.yaw * 0.65 : 0);
    var headPitch = Math.sin(t * 0.21 + 0.3) * 0.02 + (gaze ? gaze.pitch : 0) + (propGaze ? propGaze.pitch * 0.65 : 0) + (talking ? 0.012 : 0);
    if (role === 'listen') headPitch += Math.sin(t * 1.7) * 0.012;
    var headRoll = Math.sin(t * 0.15 + 1.7) * 0.02;
    // Natural listening: gentle responsive nods when the partner is speaking.
    if (this._duoSpeaking === 'primary' && !talking) {
      var nod = Math.max(0, Math.sin(t * 2.35 + 0.4));
      headPitch += nod * nod * 0.028;
      headRoll += Math.sin(t * 1.1) * 0.012;
    }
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
  A.prototype._pairRotateBoneToward = function (bone, pivot, fromVec, toVec, maxAngle) {
    if (!bone || !bone.parent || !fromVec || !toVec) return false;
    var T = root.THREE;
    var from = fromVec.clone(), to = toVec.clone();
    var fl = from.length(), tl = to.length();
    if (fl < 1e-6 || tl < 1e-6) return false;
    from.divideScalar(fl); to.divideScalar(tl);
    var delta = new T.Quaternion().setFromUnitVectors(from, to);
    var ang = 2 * Math.acos(Math.max(-1, Math.min(1, delta.w)));
    if (ang < 1e-4) return false;
    if (maxAngle && ang > maxAngle) {
      var axis = new T.Vector3().crossVectors(from, to);
      if (axis.lengthSq() < 1e-10) return false;
      axis.normalize();
      delta.setFromAxisAngle(axis, maxAngle);
    }
    var pq = new T.Quaternion();
    bone.parent.getWorldQuaternion(pq);
    var localDelta = pq.clone().invert().multiply(delta).multiply(pq);
    bone.quaternion.premultiply(localDelta);
    bone.updateMatrixWorld(true);
    return true;
  };
  A.prototype._applyPairContactIK = function (now) {
    var tuning = this.duo && this.duo.tuning;
    var plan = tuning && tuning.contact_plan;
    var comp = this.companion;
    if (!plan || !plan.length || !comp || !comp.root || !this.root) return;
    var T = root.THREE;
    var actors = {
      a: { root: this.root, bones: this.bones, rest: this.rest },
      b: { root: comp.root, bones: comp.bones, rest: comp.rest }
    };
    this.root.updateMatrixWorld(true);
    comp.root.updateMatrixWorld(true);
    var hp = this._ikHand || (this._ikHand = new T.Vector3());
    var sp = this._ikShoulder || (this._ikShoulder = new T.Vector3());
    var ep = this._ikElbow || (this._ikElbow = new T.Vector3());
    var tp = this._ikTarget || (this._ikTarget = new T.Vector3());
    var v0 = this._ikV0 || (this._ikV0 = new T.Vector3());
    var v1 = this._ikV1 || (this._ikV1 = new T.Vector3());
    var off = this._ikOff || (this._ikOff = new T.Vector3());
    var yAxis = this._ikY || (this._ikY = new T.Vector3(0, 1, 0));
    for (var i = 0; i < plan.length; i++) {
      var e = plan[i];
      if (!e || !e.offset_local) continue;
      var src = actors[e.actor === 'b' ? 'b' : 'a'];
      var tgt = actors[e.target_actor === 'b' ? 'b' : 'a'];
      if (!src || !tgt) continue;
      var side = e.hand === 'l' ? 'L' : 'R';
      var hand = src.bones && src.bones['b__' + side + '_Hand__'];
      var upper = src.bones && src.bones['b__' + side + '_UpperArm__'];
      var fore = src.bones && src.bones['b__' + side + '_Forearm__'];
      var tbone = tgt.bones && tgt.bones[e.bone];
      if (!hand || !upper || !fore || !tbone) continue;
      tbone.getWorldPosition(tp);
      off.set(Number(e.offset_local[0]) || 0, Number(e.offset_local[1]) || 0, Number(e.offset_local[2]) || 0);
      off.applyAxisAngle(yAxis, tgt.root.rotation.y || 0);
      tp.add(off);
      var maxA = (Number(e.max_angle_deg) || 55) * Math.PI / 180;
      // Two-bone cyclic coordinate descent (two passes); animation resets each
      // frame, so the correction is recomputed relative to the current pose.
      for (var pass = 0; pass < 2; pass++) {
        hand.getWorldPosition(hp);
        if (hp.distanceTo(tp) < 0.008) break;
        // upper arm: rotate shoulder->hand vector toward shoulder->target
        upper.getWorldPosition(sp);
        v0.copy(hp).sub(sp); v1.copy(tp).sub(sp);
        this._pairRotateBoneToward(upper, sp, v0, v1, maxA * 0.75);
        src.root.updateMatrixWorld(true);
        // forearm: rotate elbow->hand toward elbow->target
        hand.getWorldPosition(hp);
        fore.getWorldPosition(ep);
        v0.copy(hp).sub(ep); v1.copy(tp).sub(ep);
        this._pairRotateBoneToward(fore, ep, v0, v1, maxA);
        src.root.updateMatrixWorld(true);
      }
    }
  };
  A.prototype.getPairContactMetrics = function () {
    var tuning = this.duo && this.duo.tuning;
    var plan = tuning && tuning.contact_plan;
    var comp = this.companion;
    if (!plan || !plan.length || !comp || !comp.root || !this.root) return [];
    var T = root.THREE;
    var actors = { a: { root: this.root, bones: this.bones }, b: { root: comp.root, bones: comp.bones } };
    var out = [], hp = new T.Vector3(), tp = new T.Vector3(), off = new T.Vector3(), yAxis = new T.Vector3(0, 1, 0);
    for (var i = 0; i < plan.length; i++) {
      var e = plan[i], src = actors[e.actor === 'b' ? 'b' : 'a'], tgt = actors[e.target_actor === 'b' ? 'b' : 'a'];
      if (!src || !tgt) continue;
      var side = e.hand === 'l' ? 'L' : 'R';
      var hand = src.bones && src.bones['b__' + side + '_Hand__'], tbone = tgt.bones && tgt.bones[e.bone];
      if (!hand || !tbone) continue;
      hand.getWorldPosition(hp); tbone.getWorldPosition(tp);
      off.set(Number(e.offset_local[0]) || 0, Number(e.offset_local[1]) || 0, Number(e.offset_local[2]) || 0);
      off.applyAxisAngle(yAxis, tgt.root.rotation.y || 0); tp.add(off);
      out.push({ actor: e.actor, hand: e.hand, target: e.bone, region: e.region, distance: Math.round(hp.distanceTo(tp) * 1000) / 1000 });
    }
    return out;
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
    var actNow = this.compAction;
    var playTime = 0;
    var forceComp = this._compForceRestart;
    this._compForceRestart = false;
    if (actNow && actNow.clip && now >= (actNow.holdUntil || actNow.endedAt || 0)) {
      this.compAction = null; this.duo.pairId = ''; this.duo.tuning = null; this._pairSync = null;
      actNow = null;
    } else if (actNow && actNow.clip && comp.clipMap && comp.clipMap[actNow.clip] &&
               now >= (actNow.startAt != null ? actNow.startAt : (actNow.startedAt || 0))) {
      clip = actNow.clip;
      playTime = Math.max(0, now - (actNow.startedAt != null ? actNow.startedAt : now));
    } else if (actNow && actNow.clip) {
      // Angefordert, aber Clip/Start noch nicht verfügbar: Idle bleibt sichtbar.
      playTime = 0;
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
      if (!poseA && !this._sceneAnchorCurrent) this.root.rotation.y = this._duoA.yaw;
      else this.root.rotation.y += this._duoA.yaw;
      this.root.updateMatrixWorld(true);
      if (this.bodyMesh && this.bodyMesh.skeleton && this.bodyMesh.skeleton.update) this.bodyMesh.skeleton.update();
      if (this._lastBounds) {
        this._lastBounds.minX += this._duoA.x; this._lastBounds.maxX += this._duoA.x;
        this._lastBounds.minZ += this._duoA.z; this._lastBounds.maxZ += this._duoA.z;
      }
    }
    this._playCompanion(clip, playTime, forceComp);
    this._resetCompanionFace(comp);
    if (comp.mixer) comp.mixer.update(dt || 0.016);
    if (actNow && actNow.clip && comp.action && comp.currentClip === actNow.clip) {
      var cDur = comp.clipMap && comp.clipMap[comp.currentClip] ? comp.clipMap[comp.currentClip].duration : 0;
      var startBase = actNow.startedAt != null ? actNow.startedAt : (actNow.startAt != null ? actNow.startAt : now);
      if (cDur > 0) comp.action.time = Math.max(0, now - startBase) % cDur;
    }
    if (comp.segments && comp.segments.length) {
      comp.segments = comp.segments.filter(function (s) { return s.start + s.duration > now - 0.25; });
      if (!comp.segments.length) comp.speaking = false;
    }
    var compMouth = (comp.segments && comp.segments.length && root.JannikMouthAt)
      ? root.JannikMouthAt(comp.segments, now) : [0, 0, 0];
    this._applyCompanionFace(comp, now, dt, compMouth);
    this._groundCompanionPose(comp, clip);
    this._applyPairContactIK(now);
    if (this._updateActorProp) this._updateActorProp('companion', comp.currentClip || clip,
      (this.compAction && this.compAction.activityId) || '', { now: now, dt: dt || 0.016 });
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
    var anchoredPair = (this.sceneName === 'kitchen' || this.sceneName === 'study' || this.sceneName === 'sauna');
    if (anchoredPair) target.set(cx, tY, cz + 0.04);
    else target.set(cx * 0.35, tY, lying ? cz : cz + 0.04);
    var angle = lying ? (bed ? 0.87 : 0.43) : (anchoredPair ? 0.20 : 0.24);
    var yaw = lying && bed ? 0.28 : (this.sceneName === 'living' ? -0.11 : (anchoredPair ? 0.0 : 0.07));
    if (this._sceneAnchorCurrent && this._sceneAnchorCurrent.camYaw) yaw = Number(this._sceneAnchorCurrent.camYaw);
    else if (this._sceneAnchorCurrentComp && this._sceneAnchorCurrentComp.camYaw) yaw = Number(this._sceneAnchorCurrentComp.camYaw);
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
    this._debugNoSmooth = true; comp._groundBlend = null;
    this._aptScanLocal = true;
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
      this._restoreCompanionLegFold(comp, true);
      comp._seatFoldCache = {}; comp._sofaFoldCache = {}; comp._furnitureFoldCache = {};
      comp.mixer.stopAllAction();
      comp.action = null; comp.prevAction = null; comp.currentClip = ''; comp._playingPose = '';
      this._playCompanion(name, 0, true);
      if (!comp.action || comp.currentClip !== name) { out.push({ clip: name, missing: true }); continue; }
      var dur = Math.max(0.05, comp.clipMap[name].duration || 1), bodyMax = null, legsMax = null, floorMax = null, worstAt = null;
      for (var fi = 0; fi < fracs.length; fi++) {
        var frac = fracs[fi];
        this._restoreCompanionLegFold(comp, true);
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
    this._debugNoSmooth = false;
    this._aptScanLocal = false;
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
      action: this.compAction ? { clip: this.compAction.clip, activity: this.compAction.activityId, role: this.compAction.role,
        pairId: this.compAction.pairId, startedAt: this.compAction.startedAt, holdUntil: this.compAction.holdUntil,
        actionTime: comp.action ? Number(comp.action.time || 0) : 0, running: !!(comp.action && comp.action.isRunning && comp.action.isRunning()) } : null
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
