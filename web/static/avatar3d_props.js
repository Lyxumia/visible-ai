/* v69: reusable animation-bound 3D props (smartphone, hairbrush), bath anchors
 * and bathtub/shower geometry constants.  Loaded after avatar3d.js, before
 * avatar3d_companion.js so both the primary avatar and the companion reuse the
 * same prop factory and manifest.  No external models, images or network calls. */
(function (root) {
  'use strict';
  var A = root.Avatar3DClient;
  if (!A) return;
  var T = function () { return root.THREE; };
  function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }

  var BATH_GEOMETRY = {
    floorY: 0.0155,
    tub: { cx: 0.10, cz: -0.23, outerRx: 0.88, outerRz: 0.57, innerRx: 0.80, innerRz: 0.50,
           rimY: 0.58, bottomY: 0.05, waterY: 0.415, backrestX: 0.72, backrestY: 0.51, backrestZ: -0.23 },
    shower: { x: -0.88, z: 0.46, radius: 0.58, floorY: 0.07, headY: 1.88 },
    sink: { x: -1.03, z: -0.06, topY: 0.82, mirrorY: 1.48, mirrorZ: -0.752 },
    stool: { x: -0.22, z: 0.58, topY: 0.50 },
    wc: { x: 1.00, z: 0.80, yaw: -Math.PI / 2, seatY: 0.44, tankX: 1.29, width: 0.50, backX: 1.38 }
  };
  var BATH_ANCHORS = {
  "bad_bath": {
    "slot": "tub",
    "x": 0.43,
    "z": -0.23,
    "yaw": 0.0,
    "focusX": 0.16,
    "focusZ": -0.23,
    "waterY": 0.415,
    "backrest": true,
    "approach": {
      "x": 0.43,
      "z": 0.78
    }
  },
  "bad_bathtub_relax": {
    "slot": "tub",
    "x": 0.43,
    "z": -0.23,
    "yaw": 0.0,
    "focusX": 0.16,
    "focusZ": -0.23,
    "waterY": 0.415,
    "backrest": true,
    "approach": {
      "x": 0.43,
      "z": 0.78
    }
  },
  "bad_bathtub_phone": {
    "slot": "tub",
    "x": 0.43,
    "z": -0.23,
    "yaw": 0.0,
    "focusX": 0.16,
    "focusZ": -0.23,
    "waterY": 0.415,
    "backrest": true,
    "floorY": 0.116,
    "approach": {
      "x": 0.43,
      "z": 0.78
    }
  },
  "bad_shower": {
    "slot": "shower",
    "x": -0.92,
    "z": 0.62,
    "yaw": 3.2216,
    "focusX": -0.86,
    "focusZ": 0.36,
    "approach": {
      "x": -0.92,
      "z": 0.62
    }
  },
  "bad_hair": {
    "slot": "sink",
    "x": -1.0,
    "z": 0.44,
    "yaw": 3.0216,
    "focusX": -1.0,
    "focusZ": 0.1
  },
  "bad_care": {
    "slot": "sink",
    "x": -1.0,
    "z": 0.44,
    "yaw": 3.0216,
    "focusX": -1.0,
    "focusZ": 0.1
  },
  "bad_shave": {
    "slot": "sink",
    "x": -1.0,
    "z": 0.44,
    "yaw": 3.0216,
    "focusX": -1.0,
    "focusZ": 0.1
  },
  "bad_shave_talk": {
    "slot": "sink",
    "x": -1.0,
    "z": 0.44,
    "yaw": 3.0216,
    "focusX": -1.0,
    "focusZ": 0.1
  },
  "bad_stubble_check_01": {
    "slot": "sink",
    "x": -1.0,
    "z": 0.44,
    "yaw": 3.0216,
    "focusX": -1.0,
    "focusZ": 0.1
  },
  "bad_stubble_check_02": {
    "slot": "sink",
    "x": -1.0,
    "z": 0.44,
    "yaw": 3.0216,
    "focusX": -1.0,
    "focusZ": 0.1
  },
  "bad_shaving": {
    "slot": "sink",
    "x": -1.0,
    "z": 0.44,
    "yaw": 3.0216,
    "focusX": -1.0,
    "focusZ": 0.1
  },
  "ls_date_mirror": {
    "slot": "sink",
    "x": -1.0,
    "z": 0.44,
    "yaw": 3.0216,
    "focusX": -1.0,
    "focusZ": 0.1
  },
  "bad_leg_waxing": {
    "slot": "stool",
    "x": -0.22,
    "z": 0.58,
    "yaw": 0.15,
    "focusX": -0.24,
    "focusZ": 0.36,
    "seatTopY": 0.5,
    "approach": {
      "x": -0.22,
      "z": 1.04
    }
  },
  "bad_choosing_clothes": {
    "slot": "clothes",
    "x": 0.35,
    "z": 0.75,
    "yaw": 0.1,
    "focusX": 0.2,
    "focusZ": 0.3
  },
  "k70_clean_bathtub": {
    "slot": "tub_clean",
    "x": 0.75,
    "z": 0.42,
    "yaw": 0.40,
    "focusX": 0.65,
    "focusZ": 0.30,
    "floorY": 0.0155
  },
  "w70_cool_down": {
    "slot": "shower",
    "x": -0.92,
    "z": 0.62,
    "yaw": 3.2216,
    "focusX": -0.86,
    "focusZ": 0.36,
    "approach": {
      "x": -0.92,
      "z": 0.62
    }
  },
  "k70_clean_toilet": {
    "slot": "bathroom_front",
    "x": 0.42,
    "z": 0.88,
    "yaw": -1.72,
    "focusX": 1.0,
    "focusZ": 0.8,
    "approach": {
      "x": 0.42,
      "z": 0.88
    },
    "floorY": 0.0155
  },
  "wc_use": {
    "slot": "wc",
    "x": 1.0,
    "z": 0.8,
    "yaw": -1.5707963267948966,
    "seatTop": 0.44,
    "focusX": 0.48,
    "focusZ": 0.8,
    "approach": {
      "x": 0.4,
      "z": 0.8
    },
    "floorY": 0.0155
  }
};
  var BATH_FALLBACK = { slot: 'front', x: -0.10, z: 0.95, yaw: 0, focusX: 0.0, focusZ: 0.55 };
  var BATH_CLIP_IDS = {
    ds_getready_shower: 'bad_shower', ls_date_bathtub_talk: 'bad_bath', ls_date_bathtub_listen: 'bad_bathtub_relax',
    ls_date_bathtub_text: 'bad_bathtub_phone', ls_date_brushing_hair: 'bad_hair', ds_getready_01: 'bad_care',
    ds_getready_02: 'bad_shave', ds_getready_03: 'bad_shave_talk', ds_getready_need_shave_01: 'bad_stubble_check_01',
    ds_getready_need_shave_02: 'bad_stubble_check_02', ls_date_shaving: 'bad_shaving',
    ls_date_mirror: 'ls_date_mirror', ls_date_leg_waxing: 'bad_leg_waxing', ls_date_choosing_clothes: 'bad_choosing_clothes',
    k70_clean_bathtub: 'k70_clean_bathtub', k70_clean_toilet: 'k70_clean_toilet',
    seated: 'wc_use'
  };
  var COMPANION_SPOTS = {
    tub: { x: 0.02, z: 0.62, yaw: 0.14 }, tub_clean: { x: 0.28, z: 0.62, yaw: -0.08 },
    sink: { x: 0.36, z: 0.46, yaw: -0.10 },
    stool: { x: 0.64, z: 0.46, yaw: -0.16 }, clothes: { x: -0.62, z: 0.46, yaw: 0.12 },
    shower: { x: 0.46, z: 0.56, yaw: -0.12 }, front: { x: -0.40, z: 0.56, yaw: 0.10 },
    wc: { x: 0.02, z: 0.96, yaw: 0.10 }
  };
  root.__MATEO_BATH_CONST = { geometry: BATH_GEOMETRY, anchors: BATH_ANCHORS, fallback: BATH_FALLBACK, clipIds: BATH_CLIP_IDS };
  root.Avatar3DBath = root.__MATEO_BATH_CONST;

  // v70 scene constants (kept in sync with prop_bindings.json via build_v70_kitchen.py).
  var KITCHEN_GEOMETRY = {
    floorY: 0.0155,
    room: { x0: -2.75, x1: 4.05, z0: -1.78, z1: 1.45 },
    island: { x: -0.80, z: 0.03, w: 2.85, d: 0.78, topY: 0.995 },
    counterRun: { x: -0.80, z: -1.45, w: 3.0, d: 0.62, topY: 0.995 },
    fridge: { x: 0.86, z: -1.405, w: 0.72, d: 0.67, h: 1.95 },
    sink: { x: -1.85, z: -0.225, topY: 0.995 }, cooktop: { x: -0.05, z: -0.225, topY: 0.995 },
    prep: { x: -0.56, z: -0.20, topY: 0.995 }, mixStation: { x: 0.36, z: -0.18, topY: 0.995 },
    wipeStation: { x: -1.05, z: -0.20, topY: 0.995 }, islandStool: { x: 0.35, z: 1.15, seatY: 0.528 },
    dining: { x: 2.02, z: 0.38, w: 1.04, d: 0.80, topY: 0.757, thick: 0.034 },
    chairs: [{ x: 1.72, z: -0.50, seatY: 0.48, yaw: 0 }, { x: 2.32, z: -0.50, seatY: 0.48, yaw: 0 }],
    nook: { x: 3.24, z: -0.52, cushionTop: 0.040 },
    nookSeats: [{ x: 2.76, z: -0.52 }, { x: 3.70, z: -0.52 }, { x: 3.24, z: -0.52 }]
  };
  var STUDY_GEOMETRY = {
    floorY: 0.0155,
    room: { x0: -2.35, x1: 2.35, z0: -1.78, z1: 1.45 },
    desk: { x: 0.0, z: -0.55, w: 2.05, d: 0.75, topY: 0.722, thick: 0.020 },
    chair: { x: 0.0, z: 0.02, seatY: 0.44 },
    monitor: { x: 0.08, z: -0.56, y: 0.722, yaw: 0.10 },
    laptop: { x: 0.0, z: -0.33, y: 0.722 },
    bookshelf: { x: 1.48, z: -1.60, w: 0.95, h: 2.08 }
  };
  var SAUNA_GEOMETRY = {
    floorY: 0.0155,
    room: { x0: -2.35, x1: 2.38, z0: -1.72, z1: 1.32 },
    cabin: { x0: -2.22, x1: -0.08, z0: -1.66, z1: 0.38, h: 2.22, glassZ: 0.39, glassX0: -2.22, glassX1: -1.60, doorX0: -1.56, doorX1: -0.16 },
    lowerBench: { x: -1.16, z: -0.79, w: 1.78, d: 0.78, topY: 0.38 },
    upperBench: { x: -1.16, z: -1.27, w: 1.78, d: 0.48, topY: 0.745 },
    seats: {
      lowerA: { x: -1.55, z: -0.59, anchorZ: -0.47, topY: 0.38, floorY: 0.0155, tier: 'lower' },
      lowerB: { x: -0.77, z: -0.59, anchorZ: -0.47, topY: 0.38, floorY: 0.0155, tier: 'lower' },
      upperA: { x: -1.55, z: -1.17, anchorZ: -1.08, topY: 0.745, floorY: 0.41, tier: 'upper' },
      upperB: { x: -0.77, z: -1.17, anchorZ: -1.08, topY: 0.745, floorY: 0.41, tier: 'upper' }
    },
    stove: { x: -0.34, z: -0.26, radius: 0.19, topY: 0.74 },
    bucket: { x: -0.68, z: 0.02, y: 0.02 },
    loungers: [
      { id: 'loungerA', x: 0.64, z: 0.08, w: 0.86, len: 2.12, topY: 0.50 },
      { id: 'loungerB', x: 1.64, z: 0.08, w: 0.86, len: 2.12, topY: 0.50 }
    ],
    sideTable: { x: 2.24, z: -0.62, y: 0.54, r: 0.14 }
  };
  var SCENE_DEFAULTS = {
    kitchen: {
      primary: { x: -0.90, z: 0.95, yaw: 0.0, focusX: -0.90, focusZ: 0.55 },
      companion: { x: -1.50, z: 0.95, yaw: 0.0, focusX: -1.50, focusZ: 0.55 }
    },
    study: {
      primary: { x: 0.85, z: 0.95, yaw: 0.0, focusX: 0.50, focusZ: 0.20, camYaw: 0.0 },
      companion: { x: -0.75, z: 0.85, yaw: 0.0, focusX: 0.05, focusZ: 0.20, camYaw: 0.0 }
    },
    sauna: {
      primary: { x: -1.05, z: -0.05, yaw: 0.0, focusX: -1.05, focusZ: 0.10, camYaw: 0.0, camLift: 0.0 },
      companion: { x: -1.55, z: -0.05, yaw: 0.0, focusX: -1.55, focusZ: 0.10, camYaw: 0.0, camLift: 0.0 }
    }
  };
  var PAIR_STATION_CLIPS = {
    k70_wash_talk_girl: 1, k70_wash_talk_guy: 1, k70_pc_help_a: 1, k70_pc_help_b: 1,
    k70_apple_01: 1, k70_apple_02: 1, k70_apple_03: 1, k70_apple_04: 1,
    a2sit_sitzgespraech_01: 1, a2sit_sitzgespraech_02: 1
  };
  root.__MATEO_SCENE_CONST = {
    kitchen: { geometry: KITCHEN_GEOMETRY, defaults: SCENE_DEFAULTS.kitchen },
    study: { geometry: STUDY_GEOMETRY, defaults: SCENE_DEFAULTS.study },
    sauna: { geometry: SAUNA_GEOMETRY, defaults: SCENE_DEFAULTS.sauna }
  };
  root.Avatar3DScenes = root.__MATEO_SCENE_CONST;

  var MANIFEST_URL = '/static/avatar3d/prop_bindings.json?v=78';
  var _manifestCache = null;
  function loadManifest() {
    if (root.__MATEO_PROP_MANIFEST__) return Promise.resolve(root.__MATEO_PROP_MANIFEST__);
    if (_manifestCache) return _manifestCache;
    _manifestCache = fetch(MANIFEST_URL, { credentials: 'same-origin', cache: 'force-cache' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (d) { root.__MATEO_PROP_MANIFEST__ = d; return d; })
      .catch(function () { _manifestCache = null; return null; });
    return _manifestCache;
  }
  A.prototype._loadPropManifest = function () {
    var self = this;
    if (this._propManifest) return Promise.resolve(this._propManifest);
    return loadManifest().then(function (doc) {
      if (!doc) return null;
      self._propManifest = doc;
      if (doc.bath_geometry) {
        self._bathGeometry = doc.bath_geometry;
      }
      self._sceneGeometry = Object.assign({ kitchen: KITCHEN_GEOMETRY, study: STUDY_GEOMETRY, sauna: SAUNA_GEOMETRY }, doc.scene_geometry || {});
      self._sceneAnchorsManifest = doc.scene_anchors || {};
      self._sceneDefaultsManifest = Object.assign({}, SCENE_DEFAULTS, doc.scene_defaults || {});
      self._bathClipIds = Object.assign({}, BATH_CLIP_IDS, doc.bath_clip_index || {});
      return doc;
    });
  };
  A.prototype._initPropSystem = function () {
    this._propManifest = null;
    this._propRigs = {};
    this._propShared = null;
    this._propDebug = { primary: null, companion: null };
    this._propState = { primary: {}, companion: {} };
    this._propGaze = { primary: null, companion: null };
    this._bathGeometry = BATH_GEOMETRY;
    this._bathClipIds = BATH_CLIP_IDS;
    this._bathAnchorCurrent = null;
    this._sceneAnchorCurrent = null;
    this._sceneGeometry = { kitchen: KITCHEN_GEOMETRY, study: STUDY_GEOMETRY, sauna: SAUNA_GEOMETRY };
    this._sceneAnchorsManifest = {};
    this._sceneDefaultsManifest = SCENE_DEFAULTS;
    this._viewFocusX = 0; this._viewFocusZ = 0; this._viewCamLift = 0; this._viewCamYaw = 0;
    var ua = (typeof navigator !== 'undefined' && navigator.userAgent) ? String(navigator.userAgent) : '';
    var mem = (typeof navigator !== 'undefined' && Number(navigator.deviceMemory)) || 0;
    this._propLow = /iPhone|iPod|Android/i.test(ua) || (mem > 0 && mem <= 4);
    this._loadPropManifest();
  };
  A.prototype._bathAnchorFor = function (clip, effect) {
    if (this.sceneName !== 'bathroom' || this.virtualCylinder) return null;
    if (this.showerOn) {
      return { slot: 'shower', x: BATH_GEOMETRY.shower.x, z: BATH_GEOMETRY.shower.z, yaw: 0.08,
               focusX: -0.80, focusZ: 0.24 };
    }
    var doc = this._propManifest;
    var aid = this._bathClipIds && this._bathClipIds[clip] ? this._bathClipIds[clip] : '';
    if (doc && doc.bath_clip_index && doc.bath_clip_index[clip]) aid = doc.bath_clip_index[clip];
    var map = (doc && doc.bath_anchors) || BATH_ANCHORS;
    return (aid && map[aid]) ? map[aid] : BATH_FALLBACK;
  };
  A.prototype._bathCompanionSpot = function () {
    var prim = this._bathAnchorCurrent;
    var slot = prim && prim.slot ? prim.slot : 'front';
    return COMPANION_SPOTS[slot] || COMPANION_SPOTS.front;
  };
  function _sceneAnchorObj(a, key) {
    if (!a) return null;
    return { key: key || '_default', x: Number(a.x) || 0, z: Number(a.z) || 0,
             yaw: Number(a.yaw) || 0, focusX: Number(a.focusX != null ? a.focusX : a.x) || 0,
             focusZ: Number(a.focusZ != null ? a.focusZ : a.z) || 0,
             camYaw: Number(a.camYaw) || 0, camLift: Number(a.camLift) || 0,
             camElev: Number(a.camElev) || 0, focusY: a.focusY != null ? Number(a.focusY) : null,
             floorY: a.floorY != null ? Number(a.floorY) : null,
             seatTop: a.seatTop != null ? Number(a.seatTop) : null,
             seatSlot: a.seatSlot || null };
  }
  A.prototype._sceneAnchorFor = function (clip, actorKey) {
    var scene = this.sceneName;
    if (scene !== 'kitchen' && scene !== 'study' && scene !== 'sauna') return null;
    var anchors = (this._sceneAnchorsManifest && this._sceneAnchorsManifest[scene]) || {};
    var defaults = (this._sceneDefaultsManifest && this._sceneDefaultsManifest[scene]) || SCENE_DEFAULTS[scene] || {};
    if (actorKey === 'companion') {
      if (!(PAIR_STATION_CLIPS[clip] && anchors[clip])) {
        var own = anchors[clip];
        if (own && own.companion) return _sceneAnchorObj(own.companion, clip);
        // A seated role must never use a free-standing fallback.
        if (own && (own.seatTop != null || clip === 'k70_island_sit' || own.seatSlot || own.floorY != null))
          return _sceneAnchorObj(own, clip);
        var cd = defaults.companion || defaults.primary || null;
        return cd ? _sceneAnchorObj(cd, '_companion') : null;
      }
    }
    var a = anchors[clip] || defaults.primary || null;
    if (!a) return null;
    return _sceneAnchorObj(a, clip in anchors ? clip : '_default');
  };
  A.prototype._propBindingFor = function (clip, activityId) {
    var doc = this._propManifest;
    if (!doc || !doc.bindings) return null;
    var aid = activityId && doc.bindings[activityId] ? activityId : '';
    if (!aid) {
      var bm = doc.bindings;
      if (activityId && doc.clip_index && doc.clip_index[activityId] && bm[doc.clip_index[activityId]]) {
        aid = doc.clip_index[activityId];
      } else if (clip) {
        var map = doc.clip_index || {};
        if (map[clip] && bm[map[clip]]) aid = map[clip];
        else if (bm[clip]) aid = clip;
      }
    }
    if (!aid) return null;
    return { key: aid, binding: doc.bindings[aid] };
  };

  /* ------------------------------------------------------------------ shared
   * low-poly procedural prop geometry; built once per client and reused by
   * both actors (primary + companion) and across every activity. */
  A.prototype._getPropShared = function () {
    if (this._propShared) return this._propShared;
    var T = root.THREE, low = !!this._propLow, seg = low ? 3 : 5;
    function roundedRect(w, h, r) {
      var s = new T.Shape(), x = -w / 2, y = -h / 2;
      s.moveTo(x + r, y);
      s.lineTo(x + w - r, y); s.quadraticCurveTo(x + w, y, x + w, y + r);
      s.lineTo(x + w, y + h - r); s.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
      s.lineTo(x + r, y + h); s.quadraticCurveTo(x, y + h, x, y + h - r);
      s.lineTo(x, y + r); s.quadraticCurveTo(x, y, x + r, y);
      return s;
    }
    var bodyGeo = new T.ExtrudeGeometry(roundedRect(0.072, 0.151, 0.011), {
      depth: 0.005, steps: 1, bevelEnabled: true, bevelThickness: 0.0009,
      bevelSize: 0.0008, bevelSegments: 1, curveSegments: seg
    });
    bodyGeo.translate(0, 0, -0.0034);
    var screenGeo = new T.PlaneGeometry(0.0655, 0.1415);
    var frameMat = new T.MeshStandardMaterial({ color: new T.Color(0x4b5764).convertSRGBToLinear(),
      metalness: 0.52, roughness: 0.30, emissive: new T.Color(0x1b2530).convertSRGBToLinear(),
      emissiveIntensity: 0.42 });
    var screenGeoSmall = new T.PlaneGeometry(0.0645, 0.1405);
    var cameraMat = new T.MeshStandardMaterial({ color: new T.Color(0x0b0e12).convertSRGBToLinear(),
      metalness: 0.45, roughness: 0.18 });
    var lensMat = new T.MeshStandardMaterial({ color: new T.Color(0x182431).convertSRGBToLinear(),
      metalness: 0.7, roughness: 0.12 });
    this._propShared = {
      bodyGeo: bodyGeo, screenGeo: screenGeo, screenGeoSmall: screenGeoSmall,
      frameMat: frameMat, cameraMat: cameraMat, lensMat: lensMat, low: low
    };
    return this._propShared;
  };
  A.prototype._createPhoneRig = function (actorKey) {
    var T = root.THREE, sh = this._getPropShared();
    var g = new T.Group(); g.visible = false;
    var body = new T.Mesh(sh.bodyGeo, sh.frameMat); g.add(body);
    // punch-hole front camera + tiny speaker slit
    var cam = new T.Mesh(new T.CircleGeometry(0.0036, sh.low ? 8 : 12), sh.cameraMat);
    cam.position.set(0, 0.0625, 0.0044); g.add(cam);
    // rear camera island (visible during calls / when the phone faces away)
    var island = new T.Mesh(new T.BoxGeometry(0.031, 0.036, 0.003), sh.frameMat);
    island.position.set(-0.021, 0.054, -0.0043); g.add(island);
    [[-0.026, 0.060], [-0.016, 0.060], [-0.026, 0.047]].forEach(function (p) {
      var l = new T.Mesh(new T.CylinderGeometry(0.0042, 0.0042, 0.0016, 10), sh.lensMat);
      l.rotation.x = Math.PI / 2; l.position.set(p[0], p[1], -0.0061); g.add(l);
    });
    // side buttons
    [0.028, -0.005].forEach(function (y) {
      var b = new T.Mesh(new T.BoxGeometry(0.0014, 0.017, 0.0032), sh.frameMat);
      b.position.set(0.0364, y, 0); g.add(b);
    });
    // per-actor screen canvas + texture (reused for every activity)
    var cw = sh.low ? 192 : 256, ch = sh.low ? 412 : 550;
    var c = document.createElement('canvas'); c.width = cw; c.height = ch;
    var ctx = c.getContext('2d');
    var tex = new T.CanvasTexture(c);
    if (T.sRGBEncoding !== undefined) tex.encoding = T.sRGBEncoding;
    tex.minFilter = T.LinearFilter; tex.magFilter = T.LinearFilter; tex.generateMipmaps = false;
    var sm = new T.MeshBasicMaterial({ map: tex, toneMapped: false, depthWrite: true });
    var screen = new T.Mesh(sh.screenGeo, sm); screen.position.z = 0.0051; g.add(screen);
    this.scene.add(g);
    return { group: g, screen: screen, screenMat: sm, canvas: c, ctx: ctx, tex: tex,
             cw: cw, ch: ch, lastDraw: -999, drawType: '', actor: actorKey };
  };
  A.prototype._createBrushRig = function (actorKey) {
    var T = root.THREE, sh = this._getPropShared();
    if (!sh.brushHandle) {
      sh.brushHandle = new T.CylinderGeometry(0.008, 0.011, 0.12, 10);
      sh.brushHandleMat = new T.MeshStandardMaterial({ color: new T.Color(0x6b3f24).convertSRGBToLinear(), roughness: 0.48 });
      sh.brushPadGeo = new T.BoxGeometry(0.062, 0.09, 0.015);
      sh.brushPadMat = new T.MeshStandardMaterial({ color: new T.Color(0x1b272d).convertSRGBToLinear(), roughness: 0.45 });
      sh.brushBristleGeo = new T.CylinderGeometry(0.0018, 0.0024, 0.016, 5);
      sh.brushBristleMat = new T.MeshStandardMaterial({ color: new T.Color(0xf2f0e8).convertSRGBToLinear(), roughness: 0.65 });
    }
    var g = new T.Group(); g.visible = false;
    var handle = new T.Mesh(sh.brushHandle, sh.brushHandleMat); handle.position.y = -0.065; g.add(handle);
    var pad = new T.Mesh(sh.brushPadGeo, sh.brushPadMat); pad.position.y = 0.040; g.add(pad);
    // low-poly bristle grid (3 rows x 6 columns)
    for (var r = 0; r < 3; r++) for (var c = 0; c < 6; c++) {
      var b = new T.Mesh(sh.brushBristleGeo, sh.brushBristleMat);
      b.position.set(-0.023 + c * 0.0092, 0.006 + r * 0.027, 0.013); b.rotation.x = Math.PI / 2; g.add(b);
    }
    this.scene.add(g);
    return { group: g, actor: actorKey };
  };
  A.prototype._propRigFor = function (actorKey, type) {
    var key = actorKey + ':' + type;
    if (!this._propRigs[key]) {
      if (!this._propShared) this._getPropShared();
      this._propRigs[key] = type === 'smartphone' ? this._createPhoneRig(actorKey) : this._createBrushRig(actorKey);
    }
    return this._propRigs[key];
  };
  A.prototype._hideActorProp = function (actorKey) {
    var keys = Object.keys(this._propRigs || {});
    for (var i = 0; i < keys.length; i++) {
      if (keys[i].indexOf(actorKey + ':') === 0 && this._propRigs[keys[i]].group) this._propRigs[keys[i]].group.visible = false;
    }
    if (this._propGaze) this._propGaze[actorKey] = null;
    if (this._propDebug) this._propDebug[actorKey] = null;
  };

  /* ------------------------------------------------------- simulated screens */
  var UI = {
    social: { title: 'Für dich', sub: 'Abend · 20:41', nav: ['Start', 'Suche', 'Plus', 'Inbox', 'Profil'] },
    video: { title: 'Abendlichter', sub: 'Folge 4 · 12:48' },
    reader: { title: 'Meer & Zeit', sub: 'Reise · 4 Min.' },
  };
  function rr(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y); ctx.lineTo(x + w - r, y); ctx.quadraticCurveTo(x + w, y, x + w, y + r);
    ctx.lineTo(x + w, y + h - r); ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
    ctx.lineTo(x + r, y + h); ctx.quadraticCurveTo(x, y + h, x, y + h - r);
    ctx.lineTo(x, y + r); ctx.quadraticCurveTo(x, y, x + r, y); ctx.closePath();
  }
  function drawStatus(ctx, w, h, tilt, dark) {
    ctx.fillStyle = dark ? 'rgba(255,255,255,.9)' : 'rgba(15,20,26,.85)';
    ctx.font = '600 ' + Math.round(w * 0.048) + 'px -apple-system, "Helvetica Neue", Arial, sans-serif';
    ctx.textBaseline = 'middle';
    ctx.fillText('20:41', w * 0.08, h * 0.028);
    // signal bars + battery
    for (var i = 0; i < 4; i++) {
      var bh = h * (0.008 + i * 0.004);
      ctx.fillRect(w * (0.74 + i * 0.024), h * 0.037 - bh, w * 0.016, bh);
    }
    ctx.strokeStyle = ctx.fillStyle; ctx.lineWidth = Math.max(1, w * 0.008);
    rr(ctx, w * 0.86, h * 0.017, w * 0.075, h * 0.024, w * 0.012); ctx.stroke();
    ctx.fillRect(w * 0.867, h * 0.021, w * 0.05, h * 0.016);
  }
  function drawSocial(ctx, w, h, t) {
    var g = ctx.createLinearGradient(0, 0, w, h);
    g.addColorStop(0, '#2e3f78'); g.addColorStop(0.55, '#44548f'); g.addColorStop(1, '#1d2748');
    ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
    drawStatus(ctx, w, h, 0, true);
    ctx.fillStyle = '#ffffff'; ctx.font = '700 ' + Math.round(w * 0.078) + 'px -apple-system, Arial, sans-serif';
    ctx.fillText('Für dich', w * 0.07, h * 0.095);
    ctx.fillStyle = '#ffb27d'; ctx.beginPath(); ctx.arc(w * 0.88, h * 0.085, w * 0.036, 0, Math.PI * 2); ctx.fill();
    var sc = ['#ffb27d', '#7bd0d8', '#c4a5f5', '#f2cf7e', '#8fe0b0'];
    for (var s = 0; s < 5; s++) {
      var sx = w * (0.13 + s * 0.185);
      ctx.fillStyle = sc[s]; ctx.beginPath(); ctx.arc(sx, h * 0.16, w * 0.058, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = 'rgba(255,255,255,.8)'; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(sx, h * 0.16, w * 0.070, 0, Math.PI * 2); ctx.stroke();
    }
    var scroll = (t * 0.024) % 1;
    var baseY = h * 0.225 - scroll * h * 0.13;
    for (var k = 0; k < 3; k++) {
      var y = baseY + k * h * 0.30;
      if (y > h * 0.94 || y < h * 0.13) continue;
      ctx.fillStyle = '#f6f3ee'; rr(ctx, w * 0.055, y, w * 0.89, h * 0.275, w * 0.048); ctx.fill();
      var im = ctx.createLinearGradient(w * 0.07, y + h * 0.025, w * 0.93, y + h * 0.16);
      if (k % 2 === 0) { im.addColorStop(0, '#ff9864'); im.addColorStop(0.55, '#e96f7d'); im.addColorStop(1, '#3c5c9c'); }
      else { im.addColorStop(0, '#4fc0c8'); im.addColorStop(0.55, '#3d8f95'); im.addColorStop(1, '#1d4356'); }
      ctx.fillStyle = im; rr(ctx, w * 0.075, y + h * 0.026, w * 0.85, h * 0.155, w * 0.034); ctx.fill();
      ctx.fillStyle = 'rgba(255,255,255,.32)'; ctx.beginPath(); ctx.arc(w * 0.68, y + h * 0.075, w * 0.040, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = '#202b3e'; ctx.font = '700 ' + Math.round(w * 0.048) + 'px -apple-system, Arial, sans-serif';
      ctx.fillText(k === 0 ? 'Sofia M.' : (k === 1 ? 'Javi R.' : 'Gruppe Finde'), w * 0.08, y + h * 0.205);
      ctx.fillStyle = '#5d6878'; ctx.font = '500 ' + Math.round(w * 0.041) + 'px -apple-system, Arial, sans-serif';
      ctx.fillText(k === 0 ? 'Sonnenuntergang am Meer' : (k === 1 ? 'Neue Route entdeckt' : 'Wer ist dabei?'), w * 0.08, y + h * 0.238);
      ctx.fillStyle = '#e6655e'; ctx.beginPath(); ctx.arc(w * 0.84, y + h * 0.215, w * 0.024, 0, Math.PI * 2); ctx.fill();
    }
    ctx.fillStyle = 'rgba(10,14,26,.86)'; ctx.fillRect(0, h * 0.945, w, h * 0.055);
    for (var n = 0; n < 5; n++) {
      ctx.fillStyle = n === 0 ? '#ffffff' : 'rgba(255,255,255,.38)';
      ctx.beginPath(); ctx.arc(w * (0.14 + n * 0.18), h * 0.972, w * 0.019, 0, Math.PI * 2); ctx.fill();
    }
  }
  function drawChat(ctx, w, h, t) {
    var g = ctx.createLinearGradient(0, 0, 0, h);
    g.addColorStop(0, '#dfeaf5'); g.addColorStop(1, '#c8d9eb'); ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
    drawStatus(ctx, w, h, 0, false);
    ctx.fillStyle = '#1f2a38'; ctx.font = '700 ' + Math.round(w * 0.060) + 'px -apple-system, Arial, sans-serif';
    ctx.fillText('Sofia', w * 0.34, h * 0.086);
    ctx.fillStyle = '#5c6b7b'; ctx.font = '500 ' + Math.round(w * 0.040) + 'px -apple-system, Arial, sans-serif';
    ctx.fillText('online · Chat simuliert', w * 0.25, h * 0.116);
    ctx.fillStyle = '#ff9a6c'; ctx.beginPath(); ctx.arc(w * 0.12, h * 0.092, w * 0.050, 0, Math.PI * 2); ctx.fill();
    var msgs = [
      ['in', 'Bist du schon wach?'], ['out', 'Klar – Kaffee läuft ☕'], ['in', 'Perfekt, bis gleich!'],
      ['out', 'Ich bring dir einen mit.'], ['in', 'Haha, gerne 😊']
    ];
    var start = h * 0.18, step = h * 0.108;
    for (var i = 0; i < msgs.length; i++) {
      var y = start + i * step;
      if (y > h * 0.80) break;
      var out = msgs[i][0] === 'out';
      var text = msgs[i][1];
      ctx.font = '600 ' + Math.round(w * 0.043) + 'px -apple-system, Arial, sans-serif';
      var tw = Math.min(w * 0.68, ctx.measureText(text).width + w * 0.075);
      var x = out ? w * 0.92 - tw : w * 0.08;
      ctx.fillStyle = out ? '#3f9f88' : '#ffffff';
      rr(ctx, x, y, tw, h * 0.062, w * 0.04); ctx.fill();
      ctx.fillStyle = out ? '#ffffff' : '#1f2a38'; ctx.textBaseline = 'middle';
      ctx.fillText(text, x + w * 0.036, y + h * 0.032);
    }
    var dots = Math.floor((t * 2.2) % 4);
    ctx.fillStyle = '#ffffff'; rr(ctx, w * 0.08, h * 0.825, w * 0.175, h * 0.05, w * 0.03); ctx.fill();
    for (var d = 0; d < 3; d++) { ctx.fillStyle = d < dots ? '#5b6b7c' : '#c5d1dd'; ctx.beginPath(); ctx.arc(w * (0.115 + d * 0.036), h * 0.85, w * 0.012, 0, Math.PI * 2); ctx.fill(); }
    ctx.fillStyle = '#ffffff'; rr(ctx, w * 0.08, h * 0.90, w * 0.72, h * 0.055, w * 0.04); ctx.fill();
    ctx.fillStyle = '#7a8897'; ctx.font = '500 ' + Math.round(w * 0.04) + 'px -apple-system, Arial, sans-serif'; ctx.textBaseline = 'middle';
    ctx.fillText('Nachricht …', w * 0.12, h * 0.928);
    ctx.fillStyle = '#3f9f88'; ctx.beginPath(); ctx.arc(w * 0.87, h * 0.928, w * 0.045, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.moveTo(w * 0.855, h * 0.928); ctx.lineTo(w * 0.888, h * 0.928); ctx.lineTo(w * 0.875, h * 0.915); ctx.closePath(); ctx.fill();
  }
  function drawCall(ctx, w, h, t) {
    var g = ctx.createLinearGradient(0, 0, 0, h);
    g.addColorStop(0, '#1b3b3a'); g.addColorStop(0.55, '#142a2b'); g.addColorStop(1, '#0a1315');
    ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
    drawStatus(ctx, w, h, 0, true);
    ctx.fillStyle = 'rgba(255,255,255,.55)'; ctx.font = '600 ' + Math.round(w * 0.042) + 'px -apple-system, Arial, sans-serif';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText('SIMULIERTER ANRUF', w / 2, h * 0.15);
    ctx.fillStyle = '#d98c5f'; ctx.beginPath(); ctx.arc(w / 2, h * 0.33, w * 0.16, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#fff'; ctx.font = '700 ' + Math.round(w * 0.16) + 'px -apple-system, Arial, sans-serif'; ctx.fillText('S', w / 2, h * 0.335);
    ctx.fillStyle = '#f3efe7'; ctx.font = '700 ' + Math.round(w * 0.085) + 'px -apple-system, Arial, sans-serif'; ctx.fillText('Sofia', w / 2, h * 0.55);
    var sec = Math.floor(t % 600) + 74; var mm = Math.floor(sec / 60), ss = sec % 60;
    ctx.fillStyle = 'rgba(255,255,255,.65)'; ctx.font = '400 ' + Math.round(w * 0.055) + 'px -apple-system, Arial, sans-serif';
    ctx.fillText('Sprachmitte · ' + (mm < 10 ? '0' : '') + mm + ':' + (ss < 10 ? '0' : '') + ss, w / 2, h * 0.61);
    // audio waveform
    ctx.strokeStyle = 'rgba(255,255,255,.35)'; ctx.lineWidth = 3;
    var by = h * 0.69, bw = w * 0.55, sx = w * 0.225;
    for (var i = 0; i <= 16; i++) {
      var a = Math.abs(Math.sin(t * 5 + i * 0.7)) * h * 0.022 + 2;
      ctx.beginPath(); ctx.moveTo(sx + bw * i / 16, by - a); ctx.lineTo(sx + bw * i / 16, by + a); ctx.stroke();
    }
    // accept / end buttons
    ctx.fillStyle = '#d95d4d'; ctx.beginPath(); ctx.arc(w / 2, h * 0.86, w * 0.10, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#fff'; ctx.save(); ctx.translate(w / 2, h * 0.86); ctx.rotate(-Math.PI / 4);
    rr(ctx, -w * 0.055, -w * 0.022, w * 0.11, w * 0.044, w * 0.02); ctx.fill(); ctx.restore();
    ctx.fillStyle = 'rgba(255,255,255,.12)'; ctx.beginPath(); ctx.arc(w * 0.24, h * 0.86, w * 0.068, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.arc(w * 0.76, h * 0.86, w * 0.068, 0, Math.PI * 2); ctx.fill();
    ctx.textAlign = 'left';
  }
  function drawReader(ctx, w, h, t) {
    ctx.fillStyle = '#f4efe4'; ctx.fillRect(0, 0, w, h);
    drawStatus(ctx, w, h, 0, false);
    ctx.fillStyle = '#1a222b'; ctx.font = '700 ' + Math.round(w * 0.075) + 'px Georgia, serif';
    ctx.textBaseline = 'middle'; ctx.fillText('Meer & Zeit', w * 0.08, h * 0.10);
    ctx.fillStyle = '#b06a43'; ctx.font = '600 ' + Math.round(w * 0.04) + 'px -apple-system, Arial, sans-serif';
    ctx.fillText('REISE · 4 MIN LESEN', w * 0.08, h * 0.145);
    ctx.fillStyle = '#d8c7ae'; rr(ctx, w * 0.08, h * 0.18, w * 0.84, h * 0.18, w * 0.03); ctx.fill();
    ctx.fillStyle = '#5a8b93'; ctx.beginPath(); ctx.arc(w * 0.72, h * 0.245, w * 0.045, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#d0a56c'; ctx.fillRect(0, h * 0.30, w, h * 0.06);
    var prog = (t * 0.042) % 1;
    var paras = 9;
    for (var p = 0; p < paras; p++) {
      var y = h * 0.40 + p * h * 0.055;
      var frac = (p < 2) ? 0.92 : ((p === 7) ? 0.55 : 0.86);
      ctx.fillStyle = 'rgba(38,44,52,' + (p < 2 ? 0.36 : 0.22) + ')';
      rr(ctx, w * 0.08, y, w * 0.84 * frac, h * 0.017, h * 0.008); ctx.fill();
      if (p < 2) { rr(ctx, w * 0.08, y + h * 0.024, w * 0.78 * frac, h * 0.015, h * 0.007); ctx.fill(); }
    }
    ctx.fillStyle = 'rgba(20,26,32,.12)'; ctx.fillRect(w * 0.08, h * 0.90, w * 0.84, h * 0.012);
    ctx.fillStyle = '#b06a43'; ctx.fillRect(w * 0.08, h * 0.90, w * 0.84 * prog, h * 0.012);
    ctx.fillStyle = 'rgba(26,34,43,.6)'; ctx.font = '500 ' + Math.round(w * 0.04) + 'px -apple-system, Arial, sans-serif';
    ctx.fillText('Seite ' + (Math.floor(prog * 8) + 1) + ' / 8', w * 0.08, h * 0.94);
  }
  function drawCamera(ctx, w, h, t) {
    var g = ctx.createLinearGradient(0, 0, 0, h);
    g.addColorStop(0, '#2a2e3c'); g.addColorStop(0.45, '#d18464'); g.addColorStop(0.62, '#e8b47f'); g.addColorStop(0.63, '#2d4d5c'); g.addColorStop(1, '#15242b');
    ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
    // stylised horizon/beach silhouette in the viewfinder
    ctx.fillStyle = 'rgba(14,22,28,.72)'; ctx.beginPath(); ctx.moveTo(0, h * 0.63);
    ctx.quadraticCurveTo(w * 0.35, h * 0.56, w * 0.58, h * 0.61); ctx.quadraticCurveTo(w * 0.8, h * 0.66, w, h * 0.60);
    ctx.lineTo(w, h); ctx.lineTo(0, h); ctx.closePath(); ctx.fill();
    ctx.fillStyle = 'rgba(255,235,200,.66)'; ctx.beginPath(); ctx.arc(w * 0.70, h * 0.34, w * 0.07, 0, Math.PI * 2); ctx.fill();
    // grid
    ctx.strokeStyle = 'rgba(255,255,255,.18)'; ctx.lineWidth = 1;
    for (var i = 1; i < 3; i++) { ctx.beginPath(); ctx.moveTo(w * i / 3, 0); ctx.lineTo(w * i / 3, h * 0.83); ctx.stroke(); ctx.beginPath(); ctx.moveTo(0, h * 0.83 * i / 3); ctx.lineTo(w, h * 0.83 * i / 3); ctx.stroke(); }
    drawStatus(ctx, w, h, 0, true);
    ctx.fillStyle = '#f5f1e8'; ctx.font = '600 ' + Math.round(w * 0.045) + 'px -apple-system, Arial, sans-serif'; ctx.textAlign = 'center';
    ctx.fillText('FOTO', w / 2, h * 0.09); ctx.textAlign = 'left';
    ctx.fillStyle = 'rgba(8,12,16,.85)'; ctx.fillRect(0, h * 0.83, w, h * 0.17);
    ctx.fillStyle = '#f5f1e8'; ctx.beginPath(); ctx.arc(w / 2, h * 0.915, w * 0.082, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = '#f5f1e8'; ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(w / 2, h * 0.915, w * 0.105, 0, Math.PI * 2); ctx.stroke();
    ctx.fillStyle = '#d18464'; rr(ctx, w * 0.10, h * 0.875, w * 0.12, h * 0.08, w * 0.03); ctx.fill();
    ctx.fillStyle = 'rgba(255,255,255,.25)'; ctx.beginPath(); ctx.arc(w * 0.84, h * 0.915, w * 0.035, 0, Math.PI * 2); ctx.fill();
  }
  function drawVideo(ctx, w, h, t) {
    ctx.fillStyle = '#0d1118'; ctx.fillRect(0, 0, w, h);
    var g = ctx.createRadialGradient(w * 0.62, h * 0.33, w * 0.04, w * 0.56, h * 0.38, w * 0.72);
    g.addColorStop(0, '#f0a36b'); g.addColorStop(0.36, '#b35e52'); g.addColorStop(0.75, '#282a3f'); g.addColorStop(1, '#10131d');
    ctx.fillStyle = g; ctx.fillRect(0, 0, w, h * 0.64);
    ctx.fillStyle = '#0d1118'; ctx.beginPath(); ctx.moveTo(0, h * 0.53); ctx.quadraticCurveTo(w * 0.45, h * 0.48, w, h * 0.57); ctx.lineTo(w, h * 0.64); ctx.lineTo(0, h * 0.64); ctx.fill();
    drawStatus(ctx, w, h, 0, true);
    ctx.fillStyle = 'rgba(8,10,14,.72)'; ctx.fillRect(0, h * 0.64, w, h * 0.36);
    ctx.fillStyle = '#f3efe7'; ctx.font = '700 ' + Math.round(w * 0.065) + 'px -apple-system, Arial, sans-serif';
    ctx.fillText('Abendlichter', w * 0.08, h * 0.72);
    ctx.fillStyle = 'rgba(255,255,255,.55)'; ctx.font = '400 ' + Math.round(w * 0.043) + 'px -apple-system, Arial, sans-serif';
    ctx.fillText('Folge 4 · Ruhige Küste', w * 0.08, h * 0.77);
    var prog = (t * 0.055) % 1;
    ctx.fillStyle = 'rgba(255,255,255,.18)'; rr(ctx, w * 0.08, h * 0.86, w * 0.84, h * 0.012, h * 0.006); ctx.fill();
    ctx.fillStyle = '#e99662'; rr(ctx, w * 0.08, h * 0.86, Math.max(w * 0.03, w * 0.84 * prog), h * 0.012, h * 0.006); ctx.fill();
    ctx.fillStyle = 'rgba(255,255,255,.85)'; ctx.beginPath(); ctx.arc(w * 0.5, h * 0.925, w * 0.045, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#0d1118'; ctx.beginPath(); ctx.moveTo(w * 0.485, h * 0.908); ctx.lineTo(w * 0.485, h * 0.942); ctx.lineTo(w * 0.525, h * 0.925); ctx.closePath(); ctx.fill();
  }
  function drawMusic(ctx, w, h, t) {
    var g = ctx.createLinearGradient(0, 0, w, h);
    g.addColorStop(0, '#2a1c35'); g.addColorStop(0.55, '#4a2f48'); g.addColorStop(1, '#181824'); ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
    drawStatus(ctx, w, h, 0, true);
    ctx.fillStyle = '#f3efe7'; ctx.font = '600 ' + Math.round(w * 0.042) + 'px -apple-system, Arial, sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText('JETZT LÄUFT · SIMULIERT', w / 2, h * 0.12);
    var ag = ctx.createLinearGradient(w * 0.2, h * 0.2, w * 0.8, h * 0.5);
    ag.addColorStop(0, '#e49564'); ag.addColorStop(0.5, '#a15a7e'); ag.addColorStop(1, '#3c426c');
    ctx.fillStyle = ag; rr(ctx, w * 0.16, h * 0.19, w * 0.68, w * 0.68, w * 0.08); ctx.fill();
    ctx.fillStyle = 'rgba(255,255,255,.22)'; ctx.beginPath(); ctx.arc(w * 0.5, h * 0.19 + w * 0.34, w * 0.10, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#f3efe7'; ctx.font = '700 ' + Math.round(w * 0.07) + 'px -apple-system, Arial, sans-serif';
    ctx.fillText('Brisa', w / 2, h * 0.60);
    ctx.fillStyle = 'rgba(255,255,255,.55)'; ctx.font = '400 ' + Math.round(w * 0.043) + 'px -apple-system, Arial, sans-serif';
    ctx.fillText('Mateo Sounds', w / 2, h * 0.645);
    var by = h * 0.72, bw = w * 0.62, sx = w * 0.19;
    for (var i = 0; i < 22; i++) {
      var amp = (0.25 + 0.75 * Math.abs(Math.sin(t * 3.1 + i * 0.52))) * h * 0.035;
      ctx.fillStyle = i < 12 ? '#f0b07d' : 'rgba(255,255,255,.25)';
      rr(ctx, sx + bw * i / 22, by - amp, bw / 30, amp * 2, 2); ctx.fill();
    }
    var prog = (t * 0.02) % 1;
    ctx.fillStyle = 'rgba(255,255,255,.2)'; rr(ctx, w * 0.12, h * 0.80, w * 0.76, h * 0.009, 4); ctx.fill();
    ctx.fillStyle = '#f0b07d'; rr(ctx, w * 0.12, h * 0.80, w * 0.76 * prog, h * 0.009, 4); ctx.fill();
    ctx.fillStyle = '#f3efe7'; ctx.beginPath(); ctx.arc(w * 0.34, h * 0.88, w * 0.045, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.arc(w * 0.50, h * 0.88, w * 0.075, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#2a1c35'; ctx.beginPath(); ctx.moveTo(w * 0.482, h * 0.857); ctx.lineTo(w * 0.482, h * 0.903); ctx.lineTo(w * 0.525, h * 0.88); ctx.closePath(); ctx.fill();
    ctx.fillStyle = '#f3efe7'; ctx.beginPath(); ctx.arc(w * 0.66, h * 0.88, w * 0.045, 0, Math.PI * 2); ctx.fill();
    ctx.textAlign = 'left';
  }
  var SCREEN_DRAWERS = { social: drawSocial, chat: drawChat, call: drawCall, reader: drawReader,
                         camera: drawCamera, video: drawVideo, music: drawMusic };
  A.prototype._drawPhoneScreen = function (rig, type, t) {
    var fn = SCREEN_DRAWERS[type] || drawSocial;
    var ctx = rig.ctx, w = rig.cw, h = rig.ch;
    ctx.save();
    ctx.clearRect(0, 0, w, h);
    // rounded screen mask so no content leaks into the corner bezel
    rr(ctx, 0, 0, w, h, w * 0.105); ctx.clip();
    fn(ctx, w, h, t || 0);
    // subtle glass reflection
    var gl = ctx.createLinearGradient(0, 0, w, h * 0.6);
    gl.addColorStop(0, 'rgba(255,255,255,.10)'); gl.addColorStop(0.35, 'rgba(255,255,255,0)');
    ctx.fillStyle = gl; ctx.fillRect(0, 0, w, h);
    ctx.restore();
    rig.tex.needsUpdate = true;
    rig.drawType = type;
  };

  function wp(bone) {
    var v = new (T().Vector3)();
    if (bone) bone.getWorldPosition(v);
    return v;
  }
  function handFrame(actor, side) {
    var T = root.THREE, bones = actor && actor.bones;
    if (!bones) return null;
    var hand = bones['b__' + side + '_Hand__'];
    if (!hand) return null;
    var mid = bones['b__' + side + '_Mid0__'] || bones['b__' + side + '_Mid1__'] || bones['b__' + side + '_Index0__'];
    var idx = bones['b__' + side + '_Index0__'] || mid;
    var pinky = bones['b__' + side + '_Pinky0__'] || mid;
    var wrist = wp(hand), mpos = wp(mid), ipos = wp(idx), ppos = wp(pinky);
    var fwd = mpos.clone().sub(wrist);
    if (fwd.lengthSq() < 1e-6) fwd.set(0, -1, 0).applyQuaternion(hand.getWorldQuaternion(new T.Quaternion()));
    fwd.normalize();
    var across = ipos.clone().sub(ppos);
    if (across.lengthSq() < 1e-6) across.crossVectors(fwd, new T.Vector3(0, 0, 1));
    across.addScaledVector(fwd, -across.dot(fwd));
    if (across.lengthSq() < 1e-6) across.set(1, 0, 0).applyQuaternion(hand.getWorldQuaternion(new T.Quaternion()));
    across.normalize();
    var palmN = new T.Vector3().crossVectors(fwd, across);
    if (palmN.lengthSq() < 1e-6) palmN.set(0, 0, 1);
    palmN.normalize();
    // orient palm normal toward the head/body (same for both hands)
    var head = wp(bones['b__Head__']);
    if (palmN.dot(head.clone().sub(wrist)) < 0) palmN.negate();
    var palm = wrist.clone().addScaledVector(fwd, 0.048).addScaledVector(palmN, 0.006);
    return { wrist: wrist, palm: palm, fwd: fwd, across: across, palmN: palmN, handQuat: hand.getWorldQuaternion(new T.Quaternion()) };
  }
  function orthoQuat(normal, topHint) {
    var T = root.THREE, z = normal.clone();
    if (z.lengthSq() < 1e-8) z.set(0, 0, 1);
    z.normalize();
    var y = topHint ? topHint.clone() : new T.Vector3(0, 1, 0);
    y.addScaledVector(z, -y.dot(z));
    if (y.lengthSq() < 1e-6) {
      y.set(0, 0, 1); y.addScaledVector(z, -y.dot(z));
      if (y.lengthSq() < 1e-6) { y.set(1, 0, 0); y.addScaledVector(z, -y.dot(z)); }
    }
    y.normalize();
    var x = new T.Vector3().crossVectors(y, z).normalize();
    var m = new T.Matrix4().makeBasis(x, y, z);
    return new T.Quaternion().setFromRotationMatrix(m);
  }
  function smooth(u) { u = clamp(u, 0, 1); return u * u * (3 - 2 * u); }

  A.prototype._updateActorProp = function (actorKey, clip, activityId, ctx) {
    ctx = ctx || {};
    if (this._studyKeyboard) {
      this._studyKeyboard.visible = ![this, this.companion].some(function (a) {
        return a && a.root && a.root.visible && a.currentClip === 'k70_laptop_desk';
      });
    }
    if (this._syncStationSeats) this._syncStationSeats();
    if (this.virtualCylinder || this.showerCompanionHidden) {
      this._hideActorProp(actorKey); return;
    }
    var isComp = actorKey === 'companion';
    var actor = isComp ? this.companion : this;
    var act = isComp ? this.compAction : (this.director && this.director.action ? this.director.action : null);
    var rootObj = isComp ? (this.companion && this.companion.root) : this.root;
    var action = isComp ? (this.companion && this.companion.action) : this.action;
    if (!actor || !rootObj || !rootObj.visible) { this._hideActorProp(actorKey); return; }
    if (!isComp && this.showerOn) { this._hideActorProp('primary'); return; }
    if (isComp && !this.duo.active) { this._hideActorProp('companion'); return; }
    var ref = this._propBindingFor(clip, activityId || (act && act.activityId) || (act && act.id) || '');
    var st = this._propState[actorKey] || (this._propState[actorKey] = {});
    if (!ref) { this._hideActorProp(actorKey); st.clip = ''; return; }
    var b = ref.binding, type = b.type;
    if (b.hand_props || type === 'laptop' || GENERIC_PROP_TYPES[type]) {
      return this._updateGenericProps(actorKey, actor, ref, ctx);
    }
    if (type !== 'smartphone' && type !== 'hairbrush') { this._hideActorProp(actorKey); return; }
    if (type === 'hairbrush' && this.sceneName !== 'bathroom') { this._hideActorProp(actorKey); return; }
    var rig = this._propRigFor(actorKey, type);
    var T = root.THREE, key = ref.key + ':' + clip;
    if (st.key !== key) {
      st.key = key; st.age = 0; st.surface = null; st.clip = clip; st.lastTime = -1;
    }
    if (action && action.time != null) {
      var tt = Number(action.time || 0), dur = Math.max(0.1, Number((action.getClip && action.getClip().duration) || 1));
      if (st.lastTime > tt + 0.25) { st.surface = null; st.age = 0; } // clip looped
      st.lastTime = tt; st.clipTime = tt % dur; st.clipDur = dur;
    } else { st.clipTime = 0; st.clipDur = 1; }
    var now = ctx.now != null ? ctx.now : (performance.now() / 1000);
    var dt = ctx.dt != null ? ctx.dt : 0.016;
    st.age = (st.age || 0) + dt;

    // hide every other prop rig of this actor
    var rigs = this._propRigs;
    Object.keys(rigs).forEach(function (k) {
      if (k.indexOf(actorKey + ':') === 0 && rigs[k] !== rig) rigs[k].group.visible = false;
    });

    var side = b.hand === 'L' ? 'L' : 'R';
    var bones = actor.bones;
    var head = wp(bones && bones['b__Head__']);
    var neck = wp(bones && bones['b__Neck__']);
    var headUp = head.clone().sub(neck);
    if (headUp.lengthSq() < 1e-6) headUp.set(0, 1, 0);
    headUp.normalize();
    var rootQ = rootObj.getWorldQuaternion(new T.Quaternion());
    var rootUp = new T.Vector3(0, 1, 0);
    var rootFwd = new T.Vector3(0, 0, 1).applyQuaternion(rootQ);
    var camPos = this.camera ? this.camera.position : new T.Vector3(0, 1, 4);
    var hf = handFrame(actor, side);
    if (!hf) { this._hideActorProp(actorKey); return; }
    var bGrip = b.grip || {};
    var gOff = Array.isArray(bGrip.offset) ? bGrip.offset : [0, 0, 0];

    var pos, quat, target, screenType = b.screen || '';
    if (type === 'hairbrush') {
      // handle in the palm, padded head toward the hair; orient the flat bristle
      // face toward the camera/head so the wooden handle and bristles stay readable.
      var toCB = camPos.clone().sub(hf.palm);
      if (toCB.lengthSq() < 1e-6) toCB.set(0, 0, 1); toCB.normalize();
      pos = hf.palm.clone().addScaledVector(hf.palmN, 0.022).addScaledVector(hf.fwd, 0.012)
        .addScaledVector(toCB, 0.042).addScaledVector(rootUp, 0.012);
      var nBrush = hf.palmN.clone().multiplyScalar(0.36).addScaledVector(toCB, 0.74).addScaledVector(rootUp, 0.10);
      quat = orthoQuat(nBrush, rootUp.clone().multiplyScalar(0.78).addScaledVector(headUp, 0.22));
    } else {
      var mode = b.mode || 'look';
      var targetCam = camPos.clone();
      var toCam = function (p) { return targetCam.clone().sub(p); };
      var toHead = function (p) { return head.clone().addScaledVector(headUp, 0.06).sub(p); };
      if (mode === 'text' && b.secondary) {
        var hf2 = handFrame(actor, b.secondary === 'L' ? 'L' : 'R');
        if (hf2) {
          hf.palm.lerp(hf2.palm, 0.48);
          hf.fwd.add(hf2.fwd).normalize();
          hf.palmN.add(hf2.palmN).normalize();
        }
      }
      // start from the palm centre plus per-binding grip offset (metres in palm basis)
      pos = hf.palm.clone().addScaledVector(hf.across, gOff[0] || 0)
        .addScaledVector(hf.fwd, gOff[1] || 0).addScaledVector(hf.palmN, gOff[2] || 0);
      if (mode === 'call') {
        var dirHead = head.clone().sub(pos);
        if (dirHead.lengthSq() > 1e-6) dirHead.normalize();
        var outward = hf.wrist.clone().sub(head);
        if (outward.lengthSq() > 1e-6) outward.normalize(); else outward.set(0, 0, 0);
        var toC = toCam(pos); var tcLen = toC.length();
        if (tcLen > 1e-6) toC.divideScalar(tcLen); else toC.set(0, 0, 1);
        // keep the handset at the ear but on the outer cheek side so its body is visible from the front camera
        pos.addScaledVector(dirHead, 0.004).addScaledVector(outward, 0.042).addScaledVector(toC, 0.010);
        quat = orthoQuat(dirHead, headUp.clone().addScaledVector(hf.fwd, 0.18));
        screenType = b.screen || 'call';
        target = head.clone();
      } else if (mode === 'show') {
        var showTarget = targetCam.clone();
        if (isComp && this.root) showTarget.copy(wp(this.bones && this.bones['b__Head__']));
        else if (!isComp && this.companion && this.companion.root && this.companion.root.visible && this.duo.active) {
          showTarget.copy(wp(this.companion.bones && this.companion.bones['b__Head__']));
        }
        pos.addScaledVector(hf.palmN, 0.022).addScaledVector(hf.fwd, 0.018);
        var nShow = showTarget.clone().sub(pos); nShow.normalize();
        quat = orthoQuat(nShow, rootUp.clone().addScaledVector(hf.fwd, 0.35));
        target = showTarget.clone();
      } else if (mode === 'hand') {
        pos.addScaledVector(hf.palmN, 0.014).addScaledVector(hf.fwd, 0.010);
        var nHand = hf.palmN.clone().multiplyScalar(0.62).addScaledVector(toCam(pos).normalize(), 0.45);
        quat = orthoQuat(nHand, headUp.clone().addScaledVector(rootUp, 0.35));
        target = head.clone();
      } else {
        // A reading screen faces its owner, independent of spectator camera motion.
        pos.addScaledVector(hf.palmN, .014).addScaledVector(hf.fwd, .014);
        var nLook = toHead(pos).normalize().addScaledVector(rootUp, .05);
        quat = orthoQuat(nLook, rootUp.clone().addScaledVector(hf.fwd, 0.22));
        target = head.clone();
      }
      // keep the handset outside the head mesh (ear contact ~0.095 m, look ~0.13 m)
      var hvec = head.clone().sub(pos), hd = hvec.length();
      var minHead = mode === 'call' ? 0.102 : 0.135;
      if (hd > 1e-5 && hd < minHead) pos.addScaledVector(hvec.normalize(), -(minHead - hd));
      // hands/forearms: if the palm offset pushed the phone into the chest, lift slightly
      var chest = wp(bones && (bones['b__Spine2__'] || bones['b__Spine1__']));
      if (chest && mode !== 'call') {
        var cv = pos.clone().sub(chest), cd = cv.length();
        if (cd < 0.13) pos.addScaledVector(cv.normalize(), 0.13 - cd);
      }
    }

    // timed hand <-> surface transfer (drop on mattress / rim etc.)
    var transfer = b.transfer || null;
    st.transferFlag = '';
    if (transfer && st.clipDur > 0) {
      var atT = clamp(Number(transfer.at) || 0.5, 0, 1) * st.clipDur;
      var overT = Math.max(0.12, (Number(transfer.over) || 0.08) * st.clipDur);
      var slot = (this._propManifest && this._propManifest.surfaces && this._propManifest.surfaces[transfer.slot]) || { y: 0.58 };
      var surfY = Number(slot.y) || 0.012;
      var station = slot.space === 'scene' && this.sceneGroups[slot.scene];
      var anchor = station && station.localToWorld(new T.Vector3(slot.x, surfY, slot.z));
      var restQ = orthoQuat(new T.Vector3(0, 1, 0), rootFwd.clone().setY(0).normalize());
      if (transfer.type === 'drop') {
        if (st.clipTime >= atT - 0.06 && !st.surface) {
          st.surface = { x: anchor ? anchor.x : pos.x, y: surfY + 0.006, z: anchor ? anchor.z : pos.z, q: restQ.clone() };
        }
        if (st.clipTime >= atT && st.surface) {
          var u = smooth((st.clipTime - atT) / overT);
          var surfPos = new T.Vector3(st.surface.x, st.surface.y, st.surface.z);
          pos.lerp(surfPos, u);
          quat.slerp(st.surface.q, u);
          if (u >= 0.999) { pos.copy(surfPos); quat.copy(st.surface.q); st.transferFlag = 'surface'; }
          else st.transferFlag = 'dropping';
        }
      } else if (transfer.type === 'pickup') {
        if (!st.surface) {
          var hNow = handFrame(actor, side);
          var base = hNow ? hNow.palm : pos;
          st.surface = { x: anchor ? anchor.x : base.x + (gOff[0] || 0), y: surfY + 0.006, z: anchor ? anchor.z : base.z + 0.04, q: restQ.clone() };
        }
        var u2 = smooth((st.clipTime - atT) / overT);
        var surfPos2 = new T.Vector3(st.surface.x, st.surface.y, st.surface.z);
        if (u2 <= 0) { pos.copy(surfPos2); quat.copy(st.surface.q); st.transferFlag = 'surface'; }
        else if (u2 < 1) { pos.lerpVectors(surfPos2, pos, u2); quat.slerp(st.surface.q, 1 - u2); st.transferFlag = 'picking'; }
      }
    }

    // appear scale (timed appear; stays visible for the whole activity)
    var sc = smooth(Math.min(1, (st.age || 0) / 0.20));
    if (sc < 0.05) sc = 0.05;
    var baseScale = type === 'smartphone' ? 1.10 : 1.35;
    rig.group.position.copy(pos);
    rig.group.quaternion.copy(quat);
    rig.group.scale.setScalar(baseScale * sc);
    rig.group.visible = true;
    rig.group.updateMatrixWorld(true);

    // screen content refreshed at a throttled rate (device-dependent)
    if (type === 'smartphone' && screenType) {
      var interval = this._propLow ? 0.26 : 0.13;
      if (rig.drawType !== screenType || (now - rig.lastDraw) >= interval) {
        this._drawPhoneScreen(rig, screenType, st.age || 0);
        rig.lastDraw = now;
      }
    }

    // phone gaze: stored for the next face pass (head/eyes follow the handset)
    var gaze = null;
    var onSurface = st.transferFlag === 'surface';
    if (type === 'smartphone' && !onSurface && (b.mode === 'look' || b.mode === 'text')) {
      var g0 = b.gaze || {};
      var defaultPitch = 0.24, defaultYaw = side === 'L' ? 0.05 : -0.05;
      gaze = { pitch: g0.pitch != null ? Number(g0.pitch) : defaultPitch,
               yaw: g0.yaw != null ? Number(g0.yaw) : defaultYaw, mode: b.mode };
    }
    this._propGaze[actorKey] = gaze;
    var camN = new T.Vector3(0, 0, 1).applyQuaternion(quat);
    this._propDebug[actorKey] = {
      type: type, activity: ref.key, clip: clip, mode: b.mode || '', screen: screenType || '',
      hand: side, label: b.label || '', visible: true, transfer: st.transferFlag || (transfer ? transfer.type : ''),
      position: [Math.round(pos.x * 1000) / 1000, Math.round(pos.y * 1000) / 1000, Math.round(pos.z * 1000) / 1000],
      handDistance: Math.round(pos.distanceTo(hf.wrist) * 1000) / 1000,
      screenNormal: [Math.round(camN.x * 100) / 100, Math.round(camN.y * 100) / 100, Math.round(camN.z * 100) / 100],
      screenFacingCamera: Math.round(camN.dot(toCamFor(pos)) * 100) / 100,
      surfaceResting: onSurface, age: Math.round((st.age || 0) * 100) / 100
    };
    function toCamFor(p) { var v = camPos.clone().sub(p); if (v.lengthSq() < 1e-8) return new T.Vector3(0, 0, 1); return v.normalize(); }
  };

  /* ---------------------------------------------------------- v70 prop kit
   * Reusable hand/station props for kitchen, dining and study clips.  All
   * geometries and materials are created once and shared between actors. */
  var GENERIC_PROP_TYPES = {
    sponge: 1, dishcloth: 1, plate: 1, knife: 1, ladle: 1, spoon: 1, bowl: 1,
    teacup: 1, teapot: 1, apple: 1, food: 1, laptop: 1,
    towel: 1, glass: 1, sauna_bucket: 1, sauna_ladle: 1
  };
  function _quatBasisZ(zdir, yhint) {
    var T = root.THREE, z = zdir.clone();
    if (z.lengthSq() < 1e-8) z.set(0, 0, 1);
    z.normalize();
    var y = yhint.clone();
    y.addScaledVector(z, -y.dot(z));
    if (y.lengthSq() < 1e-6) {
      y.set(0, 1, 0); y.addScaledVector(z, -y.dot(z));
      if (y.lengthSq() < 1e-6) { y.set(1, 0, 0); y.addScaledVector(z, -y.dot(z)); }
    }
    y.normalize();
    var x = new T.Vector3().crossVectors(y, z).normalize();
    return new T.Quaternion().setFromRotationMatrix(new T.Matrix4().makeBasis(x, y, z));
  }
  function _screenDraw(ctx, w, h, kind, t, title) {
    ctx.save();
    if (kind === 'movie') {
      var g = ctx.createLinearGradient(0, 0, w, h);
      g.addColorStop(0, '#13202e'); g.addColorStop(.55, '#b4564d'); g.addColorStop(.72, '#e4a16f'); g.addColorStop(1, '#10131c');
      ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
      ctx.fillStyle = 'rgba(10,13,18,.55)'; ctx.fillRect(0, 0, w, h * .13);
      ctx.fillStyle = '#f2eee6'; ctx.font = '700 ' + Math.round(w * .055) + 'px -apple-system, Arial, sans-serif';
      ctx.fillText(title || 'Abendfilm · simuliert', w * .06, h * .09);
      ctx.fillStyle = 'rgba(12,17,24,.72)'; ctx.fillRect(0, h * .78, w, h * .22);
      var prog = (t * .06) % 1;
      ctx.fillStyle = 'rgba(255,255,255,.22)'; ctx.fillRect(w * .06, h * .9, w * .88, h * .025);
      ctx.fillStyle = '#e99662'; ctx.fillRect(w * .06, h * .9, w * .88 * prog, h * .025);
      ctx.fillStyle = 'rgba(255,255,255,.86)'; ctx.beginPath(); ctx.arc(w * .5, h * .855, w * .036, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = '#141a22'; ctx.beginPath(); ctx.moveTo(w * .49, h * .842); ctx.lineTo(w * .49, h * .868); ctx.lineTo(w * .515, h * .855); ctx.fill();
    } else {
      ctx.fillStyle = '#111922'; ctx.fillRect(0, 0, w, h);
      ctx.fillStyle = '#1b2633'; ctx.fillRect(0, 0, w, h * .12);
      ctx.fillStyle = '#8fd3e8'; ctx.font = '700 ' + Math.round(w * .05) + 'px -apple-system, Arial, sans-serif';
      ctx.fillText(title || (kind === 'help' ? 'Hilfe · Team-Editor (simuliert)' : 'Notizen · simuliert'), w * .05, h * .082);
      ctx.fillStyle = '#243244'; ctx.fillRect(w * .05, h * .16, w * .36, h * .72);
      var ln = Math.floor(h * .72 / 26);
      for (var i = 0; i < ln; i++) {
        var y = h * .20 + i * 26;
        ctx.fillStyle = i === 0 ? '#e7c27d' : (i % 5 === 0 ? '#82b8cf' : '#4b627a');
        ctx.fillRect(w * .075, y, (i % 3 === 0 ? .23 : (i % 3 === 1 ? .18 : .27)) * w, 6);
        if (i < 3 || i % 4 === 0) { ctx.fillStyle = '#8fd3a4'; ctx.fillRect(w * .30, y, .055 * w, 6); }
      }
      ctx.fillStyle = '#182230'; ctx.fillRect(w * .44, h * .16, w * .51, h * .72);
      for (var j = 0; j < 8; j++) {
        ctx.fillStyle = j % 3 === 0 ? '#f0b07d' : '#587089';
        ctx.fillRect(w * .47 + (j % 2) * w * .12, h * .21 + j * 22, w * (.16 + (j % 3) * .07), 6);
      }
      var blink = Math.floor(t * 1.7) % 2 === 0;
      ctx.fillStyle = blink ? '#e7f4ff' : '#30506a';
      ctx.fillRect(w * .075 + w * .09, h * .20 + 3 * 26, 4, 12);
      ctx.fillStyle = '#6dd6a0'; ctx.fillRect(w * .06, h * .92, w * .30, 5);
      ctx.fillStyle = '#7f8da0'; ctx.font = '500 ' + Math.round(w * .035) + 'px -apple-system, Arial, sans-serif';
      ctx.fillText(kind === 'help' ? 'Schritt erklärt · keine echte Verbindung' : 'Autosave · lokal simuliert', w * .06, h * .955);
    }
    ctx.restore();
  }
  A.prototype._ensurePropTemplate = function (type) {
    var sh = this._getPropShared();
    if (!sh.templates) sh.templates = {};
    if (sh.templates[type]) return sh.templates[type];
    if (!sh.propMats) sh.propMats = {};
    var T = root.THREE, mats = sh.propMats, g = new T.Group(); g.visible = false;
    function M(hex, opts) {
      var key = hex + '|' + JSON.stringify(opts || {});
      if (!mats[key]) mats[key] = new T.MeshStandardMaterial(Object.assign({
        color: new T.Color(hex).convertSRGBToLinear(), roughness: .55, metalness: .06 }, opts || {}));
      return mats[key];
    }
    function add(geo, mat, x, y, z, rx, ry, rz, sx, sy, sz) {
      var m = new T.Mesh(geo, mat); m.position.set(x || 0, y || 0, z || 0);
      if (rx || ry || rz) m.rotation.set(rx || 0, ry || 0, rz || 0);
      if (sx != null) m.scale.set(sx, sy, sz);
      g.add(m); return m;
    }
    function localBetween(ax, ay, az, bx, by, bz, r1, r2, mat, seg) {
      var A = new T.Vector3(ax, ay, az), B = new T.Vector3(bx, by, bz), d = B.clone().sub(A), len = d.length();
      var geo = new T.CylinderGeometry(r2 == null ? r1 : r2, r1, len, seg || 10);
      var m = new T.Mesh(geo, mat); m.position.copy(A).add(B).multiplyScalar(.5);
      m.quaternion.setFromUnitVectors(new T.Vector3(0, 1, 0), d.normalize()); g.add(m); return m;
    }
    if (type === 'sponge') {
      add(new T.BoxGeometry(.086, .036, .032), M(0xf0c968, { roughness: .92 }), 0, 0, 0);
      add(new T.BoxGeometry(.086, .012, .032), M(0x4d8055, { roughness: .96 }), 0, .022, 0);
    } else if (type === 'dishcloth') {
      add(new T.BoxGeometry(.125, .020, .105), M(0x6fa6a0, { roughness: .95 }), 0, 0, 0);
      add(new T.BoxGeometry(.125, .007, .032), M(0xc8d9d3, { roughness: .95 }), 0, .012, .016);
      add(new T.BoxGeometry(.125, .007, .022), M(0x4b7f7b, { roughness: .95 }), 0, .012, -.022);
    } else if (type === 'plate') {
      add(new T.CylinderGeometry(.105, .085, .012, 22), M(0xf4f0e7, { roughness: .30 }), 0, 0, 0);
      add(new T.CylinderGeometry(.073, .073, .004, 18), M(0xdfd8cb, { roughness: .38 }), 0, .006, 0);
      add(new T.TorusGeometry(.100, .005, 5, 22), M(0xd2c8b7, { roughness: .35 }), 0, .006, 0, Math.PI / 2, 0, 0);
    } else if (type === 'knife') {
      add(new T.BoxGeometry(.026, .032, .115), M(0x4d3627, { roughness: .55 }), 0, 0, -.015);
      add(new T.BoxGeometry(.031, .038, .016), M(0xb9c3c9, { roughness: .28, metalness: .78 }), 0, 0, .048);
      add(new T.BoxGeometry(.008, .040, .17), M(0xd2dae0, { roughness: .22, metalness: .84 }), 0, 0, .138);
      add(new T.BoxGeometry(.009, .008, .16), M(0xeef3f6, { roughness: .18, metalness: .88 }), 0, -.020, .136);
    } else if (type === 'ladle' || type === 'spoon') {
      var big = type === 'ladle';
      add(new T.CylinderGeometry(big ? .009 : .007, big ? .010 : .008, big ? .23 : .18, 9), M(0xb7c2c9, { roughness: .26, metalness: .78 }), 0, 0, big ? .065 : .045, Math.PI / 2, 0, 0);
      add(new T.BoxGeometry(big ? .024 : .020, big ? .024 : .020, .055), M(0x4f3a2d, { roughness: .6 }), 0, 0, big ? -.045 : -.04);
      add(new T.SphereGeometry(big ? .043 : .031, 10, 8), M(0xcfd7dc, { roughness: .24, metalness: .8 }), 0, 0, big ? .205 : .155, 0, 0, 0, 1, big ? .58 : .55, big ? 1.25 : 1.25);
    } else if (type === 'bowl') {
      add(new T.CylinderGeometry(.112, .070, .078, 20, 1, true), M(0xeee8dc, { roughness: .32, side: T.DoubleSide }), 0, 0, 0);
      add(new T.CylinderGeometry(.070, .070, .003, 20), M(0xeee8dc), 0, -.038, 0);
      add(new T.TorusGeometry(.110, .007, 6, 22), M(0xe3dccf, { roughness: .30 }), 0, .039, 0, Math.PI / 2, 0, 0);
      add(new T.CylinderGeometry(.094, .094, .006, 18), M(0xd4a24e, { roughness: .62 }), 0, .034, 0);
    } else if (type === 'teacup') {
      add(new T.CylinderGeometry(.041, .031, .062, 16), M(0xf2ede3, { roughness: .30 }), 0, 0, 0);
      add(new T.CylinderGeometry(.035, .035, .004, 14), M(0x8d5a2c, { roughness: .35 }), 0, .030, 0);
      add(new T.TorusGeometry(.026, .006, 6, 12), M(0xf2ede3, { roughness: .30 }), .052, 0, 0);
      add(new T.CylinderGeometry(.043, .043, .005, 16), M(0xd8cfc0, { roughness: .35 }), 0, -.032, 0);
    } else if (type === 'teapot') {
      add(new T.SphereGeometry(.092, 18, 12), M(0xf0ebe0, { roughness: .28 }), 0, .005, 0, 0, 0, 0, 1, .88, 1.03);
      add(new T.CylinderGeometry(.044, .038, .016, 16), M(0xe3dbcd, { roughness: .32 }), 0, .086, 0);
      add(new T.SphereGeometry(.016, 10, 8), M(0xc7a06a, { roughness: .4, metalness: .3 }), 0, .101, 0);
      add(new T.CylinderGeometry(.010, .024, .10, 10), M(0xeee8dc, { roughness: .3 }), 0, .042, .105, .86, 0, 0);
      add(new T.CylinderGeometry(.006, .011, .045, 8), M(0xeee8dc, { roughness: .3 }), 0, .078, .168, 1.1, 0, 0);
      add(new T.TorusGeometry(.056, .012, 7, 18), M(0xeee8dc, { roughness: .3 }), -.086, .038, 0, 0, Math.PI / 2, 0);
      add(new T.CylinderGeometry(.093, .093, .018, 18), M(0x4f7a75, { roughness: .35 }), 0, .020, 0);
    } else if (type === 'apple' || type === 'food') {
      var col = type === 'apple' ? 0xb64c3e : 0xcb6e3e;
      add(new T.SphereGeometry(.045, 14, 10), M(col, { roughness: .5 }), 0, 0, 0, 0, 0, 0, 1, .92, 1);
      add(new T.CylinderGeometry(.003, .004, .028, 6), M(0x5b3d27, { roughness: .7 }), 0, .048, 0);
      add(new T.BoxGeometry(.026, .005, .014), M(0x4f7f4a, { roughness: .8 }), .016, .049, 0, 0, .5, .3);
    } else if (type === 'towel') {
      // folded soft sauna towel with a woven sage stripe (reusable in both hands)
      add(new T.BoxGeometry(.205, .042, .135), M(0xe9e1d2, { roughness: .96 }), 0, 0, 0);
      add(new T.BoxGeometry(.185, .018, .120), M(0xf1eadf, { roughness: .96 }), 0, .028, .004);
      add(new T.BoxGeometry(.186, .007, .028), M(0x6f8f86, { roughness: .93 }), 0, .040, .030);
      add(new T.BoxGeometry(.186, .007, .028), M(0x6f8f86, { roughness: .93 }), 0, .040, -.030);
    } else if (type === 'glass') {
      // modern drinking glass with water (transparent shell + tinted water)
      add(new T.CylinderGeometry(.032, .026, .102, 16), M(0xd8eef1, { roughness: .08, metalness: .02, transparent: true, opacity: .34, depthWrite: false }), 0, 0, 0);
      add(new T.CylinderGeometry(.027, .027, .008, 14), M(0xc3d8dc, { roughness: .12, transparent: true, opacity: .62 }), 0, -.047, 0);
      add(new T.CylinderGeometry(.026, .023, .062, 14), M(0x8ecbd4, { roughness: .10, transparent: true, opacity: .58, depthWrite: false }), 0, -.012, 0);
      add(new T.TorusGeometry(.030, .0035, 5, 16), M(0xe6f4f6, { roughness: .10, transparent: true, opacity: .62 }), 0, .050, 0, Math.PI / 2, 0, 0);
    } else if (type === 'sauna_bucket') {
      // wooden sauna bucket (origin at the top handle, body hangs below for hand carry)
      add(new T.CylinderGeometry(.108, .092, .170, 18, 1, true), M(0x9b6d43, { roughness: .62, side: T.DoubleSide }), 0, -.118, 0);
      add(new T.CylinderGeometry(.092, .092, .012, 18), M(0x7a5435, { roughness: .68 }), 0, -.201, 0);
      add(new T.CylinderGeometry(.096, .096, .004, 18), M(0x6c9ba4, { roughness: .12, transparent: true, opacity: .55, depthWrite: false }), 0, -.032, 0);
      add(new T.TorusGeometry(.101, .0075, 6, 22), M(0x8e979e, { roughness: .3, metalness: .72 }), 0, -.068, 0, Math.PI / 2, 0, 0);
      add(new T.TorusGeometry(.097, .0075, 6, 22), M(0x8e979e, { roughness: .3, metalness: .72 }), 0, -.155, 0, Math.PI / 2, 0, 0);
      add(new T.TorusGeometry(.070, .006, 6, 18, Math.PI), M(0x8e979e, { roughness: .32, metalness: .7 }), 0, -.028, 0, 0, 0, 0);
      add(new T.CylinderGeometry(.010, .012, .13, 8), M(0xb7c2c9, { roughness: .26, metalness: .75 }), 0, -.045, 0, 1.35, 0, 0);
    } else if (type === 'sauna_ladle') {
      // wooden-handled Aufgusskelle with stainless scoop; +Z points to the scoop
      add(new T.CylinderGeometry(.011, .014, .32, 10), M(0x7b5335, { roughness: .58 }), 0, 0, 0, Math.PI / 2, 0, 0);
      add(new T.CylinderGeometry(.015, .013, .055, 10), M(0x4f3827, { roughness: .62 }), 0, 0, -.135, Math.PI / 2, 0, 0);
      add(new T.CylinderGeometry(.014, .016, .045, 10), M(0x9eabb3, { roughness: .28, metalness: .78 }), 0, 0, .145, Math.PI / 2, 0, 0);
      add(new T.SphereGeometry(.052, 14, 10), M(0xcbd5dc, { roughness: .22, metalness: .82 }), 0, -.006, .205, 0, 0, 0, 1, .62, 1.22);
      add(new T.CylinderGeometry(.038, .028, .026, 12), M(0xb8c4cc, { roughness: .24, metalness: .8 }), 0, -.004, .200, Math.PI / 2, 0, 0);
    } else {
      return null;
    }
    sh.templates[type] = g;
    return g;
  };
  A.prototype._templateRigFor = function (actorKey, type) {
    var key = actorKey + ':' + type;
    if (!this._propRigs[key]) {
      var tpl = this._ensurePropTemplate(type);
      var g = tpl.clone(true); g.visible = false;
      this.scene.add(g);
      this._propRigs[key] = { group: g, actor: actorKey, type: type };
    }
    return this._propRigs[key];
  };
  A.prototype._laptopRigFor = function (actorKey) {
    var key = actorKey + ':laptop';
    if (this._propRigs[key]) return this._propRigs[key];
    var T = root.THREE, sh = this._getPropShared(), low = !!this._propLow;
    if (!sh.laptopMats) {
      sh.laptopMats = {
        body: new T.MeshStandardMaterial({ color: new T.Color(0x3a4249).convertSRGBToLinear(), roughness: .34, metalness: .55 }),
        base: new T.MeshStandardMaterial({ color: new T.Color(0x22282d).convertSRGBToLinear(), roughness: .45, metalness: .35 }),
        keys: new T.MeshStandardMaterial({ color: new T.Color(0x11161a).convertSRGBToLinear(), roughness: .72 }),
        touch: new T.MeshStandardMaterial({ color: new T.Color(0x454f57).convertSRGBToLinear(), roughness: .4, metalness: .25 })
      };
    }
    if (!sh.laptopGeos) {
      sh.laptopGeos = {
        base: new T.BoxGeometry(.345, .018, .235),
        keys: new T.BoxGeometry(.295, .002, .115),
        touch: new T.BoxGeometry(.085, .003, .052),
        hinge: new T.CylinderGeometry(.009, .009, .30, 10),
        lid: new T.BoxGeometry(.345, .215, .010),
        screen: new T.PlaneGeometry(.315, .185)
      };
    }
    var mg = sh.laptopMats, mgs = sh.laptopGeos, g = new T.Group(); g.visible = false;
    var base = new T.Mesh(mgs.base, mg.body); g.add(base);
    var keys = new T.Mesh(mgs.keys, mg.keys); keys.position.set(0, .010, .030); g.add(keys);
    // Shallow keycaps leave room for the trackpad and the hinge.
    var caps = new T.InstancedMesh(new T.BoxGeometry(.017,.002,.014), mg.touch, 60);
    for (var row = 0; row < 4; row++) {
      for (var col = 0; col < 15; col++) {
        caps.setMatrixAt(row*15+col, new T.Matrix4().makeTranslation((col-7)*.019, .012, -.018+row*.019));
      }
    }
    g.add(caps);
    var touch = new T.Mesh(mgs.touch, mg.touch); touch.position.set(0, .0105, .086); g.add(touch);
    var hinge = new T.Mesh(mgs.hinge, mg.body); hinge.rotation.z = Math.PI / 2; hinge.position.set(0, .010, -.106); g.add(hinge);
    var lid = new T.Group(); lid.position.set(0, .012, -.106); lid.rotation.x = -.30; g.add(lid);
    var lidMesh = new T.Mesh(mgs.lid, mg.body); lidMesh.position.set(0, .105, -.006); lid.add(lidMesh);
    var cw = low ? 192 : 320, ch = low ? 120 : 200;
    var c = document.createElement('canvas'); c.width = cw; c.height = ch;
    var ctx = c.getContext('2d');
    var tex = new T.CanvasTexture(c);
    if (T.sRGBEncoding !== undefined) tex.encoding = T.sRGBEncoding;
    tex.minFilter = T.LinearFilter; tex.magFilter = T.LinearFilter; tex.generateMipmaps = false;
    var sm = new T.MeshBasicMaterial({ map: tex, toneMapped: false });
    var scr = new T.Mesh(mgs.screen, sm); scr.position.set(0, .105, .0005); lid.add(scr);
    this.scene.add(g);
    var rig = { group: g, actor: actorKey, type: 'laptop', lid: lid, canvas: c, ctx: ctx, tex: tex,
      screenMat: sm, cw: cw, ch: ch, drawKind: '', lastDraw: -999, lastBlink: -1 };
    this._propRigs[key] = rig;
    return rig;
  };
  A.prototype._updateLaptopScreen = function (rig, kind, t) {
    var nowMs = (typeof performance !== 'undefined' ? performance.now() : Date.now());
    if (rig.drawKind === kind && nowMs - rig.lastDraw < (this._propLow ? 620 : 420)) return;
    rig.drawKind = kind; rig.lastDraw = nowMs;
    _screenDraw(rig.ctx, rig.cw, rig.ch, kind, t || 0, rig.title || '');
    rig.tex.needsUpdate = true;
  };
  // Correct the animated palm, never translate the prop independently to a distant target.
  function reachGrip(client, actor, side, goal, range, taskPose) {
    var frame = handFrame(actor, side);
    if (!frame || !client._pairRotateBoneToward) return frame;
    var limit = goal.clone().sub(frame.palm).clampLength(0, range || .145).add(frame.palm);
    var upper = actor.bones['b__' + side + '_UpperArm__'];
    var fore = actor.bones['b__' + side + '_Forearm__'];
    if (!upper || !fore) return frame;
    // Keep the elbow on the animated side of the shoulder-to-palm axis.
    var shoulder = wp(upper), elbow = wp(fore), axis = limit.clone().sub(shoulder);
    var a = shoulder.distanceTo(elbow), b = elbow.distanceTo(frame.palm);
    var d = clamp(axis.length(), Math.abs(a - b) + .002, a + b - .002);
    if (a < .05 || b < .05 || axis.lengthSq() < 1e-6) return frame;
    axis.normalize();
    var pole = elbow.clone().sub(shoulder);
    pole.addScaledVector(axis, -pole.dot(axis));
    var along = (a*a - b*b + d*d) / (2*d);
    if (pole.lengthSq() > 1e-6) {
      var direction = axis.multiplyScalar(along).addScaledVector(pole.normalize(), Math.sqrt(Math.max(0, a*a - along*along)));
      client._pairRotateBoneToward(upper, shoulder, elbow.clone().sub(shoulder), direction, taskPose ? .84 : range >= .30 ? .46 : .27);
      frame = handFrame(actor, side);
      elbow = wp(fore);
      client._pairRotateBoneToward(fore, elbow, frame.palm.clone().sub(elbow), limit.clone().sub(elbow), taskPose ? 1.05 : range >= .30 ? .56 : .36);
      frame = handFrame(actor, side);
    }
    var chain = ['Forearm', 'UpperArm'];
    for (var pass = 0; pass < 2; pass++) {
      for (var j = 0; j < chain.length; j++) {
        if (frame.palm.distanceTo(limit) < .003) return frame;
        var bone = actor.bones['b__' + side + '_' + chain[j] + '__'];
        if (!bone) continue;
        var pivot = wp(bone);
        client._pairRotateBoneToward(bone, pivot, frame.palm.clone().sub(pivot),
          limit.clone().sub(pivot), j ? .035 : .055);
        frame = handFrame(actor, side);
      }
    }
    return frame;
  }
  // Cache only distal skin vertices on this particular body. Joint centres
  // alone miss the fingertip extending beyond the last phalanx.
  var fingertipSets = new WeakMap();
  function keyClearance(actor, side, surface, inverse) {
    var mesh = actor.bodyMesh, T = root.THREE;
    if (!mesh || !mesh.skeleton || !mesh.boneTransform) return Infinity;
    var sets = fingertipSets.get(mesh);
    if (!sets) {
      sets = {L: [], R: []};
      var digits = mesh.skeleton.bones.map(function (bone) {
        var match = /^b__([LR])_(Index|Mid|Ring|Pinky|Thumb)[12]__/.exec(bone.name);
        return match && match[1];
      });
      var attr = mesh.geometry.attributes;
      for (var v = 0; v < attr.position.count; v++) {
        for (var j = 0; j < 4; j++) {
          var k = v*4+j, hand = digits[attr.skinIndex.array[k]];
          if (hand && attr.skinWeight.array[k] > .2) { sets[hand].push(v); break; }
        }
      }
      fingertipSets.set(mesh, sets);
    }
    var point = new T.Vector3(), gap = Infinity, ids = sets[side];
    for (var i = 0; i < ids.length; i++) {
      mesh.boneTransform(ids[i], point);
      point.applyMatrix4(mesh.matrixWorld).sub(surface).applyQuaternion(inverse);
      if (Math.abs(point.x) <= .145 && point.z >= -.027 && point.z <= .048)
        gap = Math.min(gap, point.y - .013);
    }
    return gap;
  }
  function lipPoint(actor) {
    var b = actor.bones;
    if (b.b__mouth_slot) return wp(b.b__mouth_slot);
    if (b.b__UpLip__ && b.b__LoLip__) return wp(b.b__UpLip__).lerp(wp(b.b__LoLip__), .5);
    return null;
  }

  A.prototype._updateGenericProps = function (actorKey, actor, ref, ctx) {
    ctx = ctx || {};
    var T = root.THREE, b = ref.binding, clip = ctx.clip || (actor && actor.currentClip) || this.currentClip || '';
    if (!actor || !actor.root || !actor.root.visible) { this._hideActorProp(actorKey); return; }
    var rootObj = actor.root;
    var stKey = actorKey + ':' + ref.key + ':' + clip;
    var st = this._propState[actorKey] || (this._propState[actorKey] = {});
    if (st.key !== stKey) { st.key = stKey; st.age = 0; st.surface = null; st.clip = clip; }
    var now = ctx.now != null ? ctx.now : (typeof performance !== 'undefined' ? performance.now() / 1000 : Date.now() / 1000);
    var dt = ctx.dt != null ? ctx.dt : 0.016;
    st.age = (st.age || 0) + dt;
    var action = actorKey === 'companion' ? (actor.action || null) : this.action;
    if (action && action.time != null) {
      var dur = Math.max(.1, Number((action.getClip && action.getClip().duration) || 1));
      st.clipTime = Number(action.time || 0) % dur; st.clipDur = dur;
    } else { st.clipTime = 0; st.clipDur = Math.max(.1, Number(clipDurationFallback(ref)) || 1); }
    // hide all generic rigs of this actor; only active specs are shown below
    var rigs = this._propRigs || {};
    Object.keys(rigs).forEach(function (k) { if (k.indexOf(actorKey + ':') === 0 && rigs[k].group) rigs[k].group.visible = false; });
    var specs = (b.hand_props && b.hand_props.length) ? b.hand_props :
      (b.type === 'laptop' ? [{ type: 'laptop', mode: b.mode || 'desk', screen: b.screen || 'work', label: b.label || 'Laptop' }] : []);
    if (!specs.length) { this._hideActorProp(actorKey); return; }
    if (this.showerOn && actorKey === 'primary') { this._hideActorProp(actorKey); return; }
    var worldUp = new T.Vector3(0, 1, 0);
    var camPos = this.camera ? this.camera.position.clone() : new T.Vector3(0, 1.4, 4.2);
    var rootQ = rootObj.getWorldQuaternion(new T.Quaternion());
    var rootFwd = new T.Vector3(0, 0, 1).applyQuaternion(rootQ); rootFwd.y = 0;
    if (rootFwd.lengthSq() < 1e-6) rootFwd.set(0, 0, 1); rootFwd.normalize();
    var rootRight = new T.Vector3().crossVectors(rootFwd, worldUp).normalize();
    var firstDebug = null, items = [];
    var self = this, sc = smooth(Math.min(1, (st.age || 0) / 0.20));
    if (sc < 0.05) sc = 0.05;
    var bowl = null, plate = null;
    var kitchenGroup = this.sceneGroups && this.sceneGroups.kitchen;
    var kitchen = kitchenGroup && this._sceneGeometry.kitchen;
    var kitchenQ = kitchen && kitchenGroup.getWorldQuaternion(new T.Quaternion());
    function local(x, y, z) {
      return kitchenGroup.localToWorld(new T.Vector3(x, y, z));
    }
    // Resolve the supporting vessel before its utensil regardless of manifest order.
    if (b.station === 'sink' || b.station === 'prep_mix') {
      specs = specs.slice().sort(function (a, b) {
        return Number(/^(plate|bowl)$/.test(b.type)) - Number(/^(plate|bowl)$/.test(a.type));
      });
    }
    specs.forEach(function (spec, idx) {
      var tip = null, contact = null, stage = spec.mode;
      var type = spec.type;
      if (!GENERIC_PROP_TYPES[type]) return;
      var pos = new T.Vector3(), quat = new T.Quaternion(), handDist = null, facing = null, rig = null;
      var kind = spec.screen || 'work', lbl = spec.label || type;
      if (type === 'laptop') {
        rig = self._laptopRigFor(actorKey);
        if (spec.mode === 'desk') {
          var lap = (self._sceneGeometry && self._sceneGeometry.study && self._sceneGeometry.study.laptop) || { x: 0, z: -0.33, y: .735 };
          var deskTop = (self._sceneGeometry && self._sceneGeometry.study && self._sceneGeometry.study.desk && self._sceneGeometry.study.desk.topY) || .735;
          pos.set(lap.x || 0, deskTop + .016, lap.z != null ? lap.z : -0.33);
          var study = self.sceneGroups.study;
          if (!study) return;
          study.localToWorld(pos);
          study.getWorldQuaternion(quat);
          // Keep the original typing rhythm within the laptop key bed.
          ['L', 'R'].forEach(function (side) {
            var hand = handFrame(actor, side);
            if (!hand) return;
            var point = hand.palm.clone().sub(pos).applyQuaternion(quat.clone().invert());
            var beat = 4*Math.PI*Math.max(1, Math.round(st.clipDur*.56))*st.clipTime/st.clipDur + (side === 'R' ? Math.PI : 0);
            point.x = (side === 'R' ? .060 : -.060) + .008*Math.sin(beat*.5);
            point.z = .124 + .008*Math.cos(beat*.5);
            point.y = .048 + .006*Math.cos(beat);
            var grip = reachGrip(self, actor, side, point.applyQuaternion(quat).add(pos), .42, true);
            if (!self._pairRotateBoneToward || !grip) return;
            // Direct both wrists towards their own keyboard half. Adjust pitch
            // against the keycaps using the deformed fingertips.
            var wrist = actor.bones['b__' + side + '_Hand__'];
            var aim = new T.Vector3(side === 'R' ? -.18 : .18, -.19, -1).normalize().applyQuaternion(quat);
            self._pairRotateBoneToward(wrist, grip.wrist, grip.fwd, aim, .95);
            var normal = new T.Vector3(0,1,0).applyQuaternion(quat);
            var inverse = quat.clone().invert();
            var lift = .00095 + .003*(1 + Math.cos(beat));
            for (var pass = 0; pass < 5; pass++) {
              var gap = keyClearance(actor, side, pos, inverse);
              if (!isFinite(gap) || Math.abs(gap-lift) < .0006) break;
              var forward = handFrame(actor, side).fwd;
              self._pairRotateBoneToward(wrist, grip.wrist, forward,
                forward.clone().addScaledVector(normal, (lift-gap)/.16), .21);
            }
            handDist = Math.max(handDist || 0, handFrame(actor, side).palm.distanceTo(point));
          });
        } else {
          // on the lap / bed: follow hands and chest, screen tilted up toward face & camera
          var hl = wp(actor.bones && actor.bones['b__L_Hand__']), hr = wp(actor.bones && actor.bones['b__R_Hand__']);
          var pv = wp(actor.bones && actor.bones['b__Pelvis__']);
          var sp = wp(actor.bones && (actor.bones['b__Spine2__'] || actor.bones['b__Spine1__'])) || pv;
          var hd = wp(actor.bones && actor.bones['b__Head__']);
          if (!hl || !hr || !pv) return;
          var mid = hl.clone().add(hr).multiplyScalar(.5);
          var toCam = camPos.clone().sub(mid); toCam.y = 0; if (toCam.lengthSq() < 1e-5) toCam.set(0, 0, 1); toCam.normalize();
          var basePos = mid.clone().lerp(sp, .10);
          pos.copy(basePos).addScaledVector(worldUp, .010).addScaledVector(toCam, -.020);
          quat = _quatBasisZ(toCam, worldUp);
          handDist = Math.round(pos.distanceTo(mid) * 1000) / 1000;
          self._laptopTitle = kind === 'movie' ? 'Abendfilm · simuliert' : 'Notizen · simuliert';
        }
        rig.group.position.copy(pos); rig.group.quaternion.copy(quat);
        rig.group.scale.setScalar((spec.mode === 'desk' ? 1.06 : 1.0) * sc);
        rig.group.visible = true; rig.group.updateMatrixWorld(true);
        rig.title = kind === 'movie' ? 'Abendfilm · simuliert' : (spec.mode === 'desk' ? 'Notizen · Editor · simuliert' : 'Notizen · simuliert');
        self._updateLaptopScreen(rig, kind, st.age || 0);
        var nrm = new T.Vector3(0, 0, 1).applyQuaternion(quat);
        facing = Math.round(nrm.dot(camPos.clone().sub(pos).normalize()) * 100) / 100;
      } else {
        rig = self._templateRigFor(actorKey, type);
        var handSpec = spec.hand || 'R';
        var hf = null, hfL = null, hfR = null, midPalm = null;
        if (handSpec === 'both') {
          hfL = handFrame(actor, 'L'); hfR = handFrame(actor, 'R');
          if (!hfL || !hfR) return;
          midPalm = hfL.palm.clone().add(hfR.palm).multiplyScalar(.5);
          handDist = Math.round(Math.min(midPalm.distanceTo(hfL.wrist), midPalm.distanceTo(hfR.wrist)) * 1000) / 1000;
          if (type === 'teapot') {
            pos.copy(midPalm).addScaledVector(worldUp, .042).addScaledVector(rootFwd, .012);
            quat = _quatBasisZ(rootFwd, worldUp);
            if (spec.mode === 'pour') quat.multiply(new T.Quaternion().setFromAxisAngle(new T.Vector3(1, 0, 0), .30));
          } else if (type === 'bowl') {
            pos.copy(midPalm).addScaledVector(worldUp, .015).addScaledVector(rootFwd, .030);
            quat = _quatBasisZ(rootFwd, worldUp);
            if (spec.mode === 'drink') quat.multiply(new T.Quaternion().setFromAxisAngle(new T.Vector3(1, 0, 0), -.42));
          } else {
            pos.copy(midPalm).addScaledVector(worldUp, .03).addScaledVector(rootFwd, .015);
            quat = _quatBasisZ(rootFwd, worldUp);
          }
        } else {
          hf = handFrame(actor, handSpec === 'L' ? 'L' : 'R');
          if (!hf) return;
          handDist = Math.round(hf.palm.distanceTo(hf.wrist) * 1000) / 1000;
          var fwd = hf.fwd, palmN = hf.palmN, palm = hf.palm, up = worldUp;
          var lips = lipPoint(actor);
          var phase = 2 * Math.PI * st.clipTime / st.clipDur;
          if (type === 'sponge' && ref.key === 'k70_clean_toilet' && self.sceneGroups.bathroom) {
            var wc = self._bathGeometry.wc;
            var angle = .5 * Math.PI + .60 * Math.cos(2 * phase);
            var surface = self.sceneGroups.bathroom.localToWorld(new T.Vector3(
              wc.x + .01 + .165 * Math.cos(angle), wc.seatY + .042, wc.z + .198 * Math.sin(angle)));
            hf = reachGrip(self, actor, handSpec, surface.clone().addScaledVector(up, .052));
            palm = hf.palm;
            pos.copy(palm).addScaledVector(up, -.024);
            pos.y = Math.max(pos.y, surface.y + .028);
            quat.setFromAxisAngle(up, angle - Math.PI / 2);
            quat.multiply(new T.Quaternion().setFromAxisAngle(new T.Vector3(1,0,0), Math.PI));
            contact = surface; tip = pos.clone().addScaledVector(up, -.028); stage = 'wipe';
          } else if (kitchen && b.station === 'prep_cut' && (type === 'knife' || type === 'food')) {
            var board = kitchen.prep;
            var cut = .031 * (1 - Math.cos(phase * 5));
            var isKnife = type === 'knife';
            var cutTarget = local(board.x + (isKnife ? -.047 : .04),
              board.topY + (isKnife ? .049 + cut : .063), board.z + (isKnife ? -.116 : .016));
            var support = cutTarget.clone().addScaledVector(up, isKnife ? 0 : .046);
            hf = reachGrip(self, actor, handSpec, support);
            palm = hf.palm;
            pos.copy(cutTarget).add(palm.clone().sub(support).clampLength(0, .012));
            pos.y = Math.max(pos.y, cutTarget.y);
            quat.copy(kitchenQ);
            stage = isKnife ? 'chop' : 'steady';
            contact = cutTarget; tip = pos.clone();
          } else if (kitchen && type === 'bowl' && b.station === 'prep_mix') {
            var mix = kitchen.mixStation;
            var mixCenter = local(mix.x - .041, mix.topY + .257, mix.z - .074);
            hf = reachGrip(self, actor, handSpec, mixCenter.clone().addScaledVector(up, -.04), .42, true);
            palm = hf.palm;
            pos.copy(palm).addScaledVector(up, .04);
            quat.copy(kitchenQ);
          } else if (kitchen && spec.mode === 'stir' && (type === 'ladle' || (type === 'spoon' && bowl))) {
            var pot = kitchen.cooktop;
            var stirring = type === 'ladle';
            var center = stirring ? local(pot.x, pot.topY + .166, pot.z) : bowl.clone().addScaledVector(up, .054);
            var arc = phase * 3;
            var radiusStir = stirring ? .055 : .042;
            contact = center.add(new T.Vector3(Math.cos(arc) * radiusStir, 0,
              Math.sin(arc) * radiusStir).applyQuaternion(kitchenQ));
            var shaft = stirring ? .205 : .184;
            var dir = new T.Vector3(.65, -.73, .21).normalize().applyQuaternion(kitchenQ);
            hf = reachGrip(self, actor, handSpec, contact.clone().addScaledVector(dir, -shaft), .42, true);
            palm = hf.palm; pos.copy(palm);
            dir.copy(contact).sub(pos).normalize();
            pos.addScaledVector(dir, clamp(pos.distanceTo(contact) - shaft, -.022, .022));
            quat = _quatBasisZ(dir, up);
            tip = pos.clone().addScaledVector(dir, shaft);
            stage = 'stir';
          } else if (kitchen && type === 'plate' && b.station === 'sink') {
            var sink = kitchen.sink;
            var plateGoal = local(sink.x + .042, sink.topY + .065, sink.z - .018);
            var edge = new T.Vector3(.069, -.022, 0).applyQuaternion(kitchenQ);
            hf = reachGrip(self, actor, handSpec, plateGoal.clone().add(edge));
            palm = hf.palm; pos.copy(palm).sub(edge);
            pos.y = Math.max(pos.y, sink.topY + .032);
            quat.copy(kitchenQ); plate = pos.clone();
          } else if (kitchen && b.station === 'counter' && type === 'sponge' && handSpec === 'L') {
            // The spare sponge stays in the supporting hand while the towel wipes.
            pos.copy(palm).addScaledVector(up, -.018);
            pos.y = Math.max(pos.y, local(0, kitchen.wipeStation.topY, 0).y + .028);
            quat.copy(kitchenQ);
            stage = 'hold';
          } else if (kitchen && (type === 'sponge' || type === 'dishcloth') && (plate || b.station === 'counter')) {
            var pad = type === 'sponge' ? .028 : .010;
            var stroke = Math.sin(phase * 3);
            var wipe = kitchen.wipeStation;
            contact = plate ? plate.clone().add(new T.Vector3(-.03 + stroke * .029, .012,
              .022 * Math.cos(phase * 3)).applyQuaternion(kitchenQ)) :
              local(wipe.x - .16 + stroke * .025, wipe.topY, -.232 + .023 * Math.cos(phase * 3));
            hf = reachGrip(self, actor, handSpec, contact.clone().addScaledVector(up, pad + .024), .36);
            palm = hf.palm; pos.copy(palm).addScaledVector(up, -.024);
            pos.y = Math.max(pos.y, contact.y + pad);
            quat.copy(kitchenQ);
            if (type === 'sponge') quat.multiply(new T.Quaternion().setFromAxisAngle(new T.Vector3(1,0,0), Math.PI));
            tip = pos.clone().addScaledVector(up, -pad); stage = 'wipe';
          } else if (type === 'spoon' && bowl && lips && spec.mode === 'eat') {
            var food = bowl.clone().addScaledVector(up, .053);
            var lift = smooth((palm.y - food.y - .035) / Math.max(.12, lips.y - food.y - .15));
            var bite = lips.clone().addScaledVector(rootFwd, .027);
            var aim = food.clone().lerp(bite, lift);
            aim.y += .035 * Math.sin(Math.PI * lift);
            var spoonDir = rootRight.clone().negate().addScaledVector(rootFwd, -.42 * lift)
              .addScaledVector(up, -.42 + .77 * lift).normalize();
            var reach = .112;
            var grip = aim.clone().addScaledVector(spoonDir, -reach);
            hf = reachGrip(self, actor, handSpec, grip);
            palm = hf.palm; pos.copy(palm);
            spoonDir.copy(aim).sub(pos).normalize();
            // Slide the grip along a rigid handle by at most 18 mm.
            var length = reach;
            pos.addScaledVector(spoonDir, clamp(pos.distanceTo(aim) - reach, -.018, .018));
            if (lift < .45) spoonDir.y = Math.max(spoonDir.y, (food.y - pos.y) / length);
            quat = _quatBasisZ(spoonDir, up);
            contact = aim; tip = pos.clone().addScaledVector(spoonDir.normalize(), length);
            stage = lift < .05 ? 'scoop' : lift > .95 ? 'bite' : 'transfer';
          } else if ((type === 'glass' || type === 'teacup') && spec.mode === 'sip' && lips) {
            var cup = type === 'teacup', height = cup ? .032 : .051, radius = cup ? .041 : .032;
            var sip = smooth((palm.y - lips.y + .225) / .135);
            var sideDir = rootRight.clone().multiplyScalar(handSpec === 'L' ? -1 : 1);
            var handle = sideDir.multiplyScalar(cup ? .052 : .029);
            var tilt = -.53 * sip;
            quat = _quatBasisZ(rootFwd, up);
            quat.multiply(new T.Quaternion().setFromAxisAngle(new T.Vector3(1,0,0), tilt));
            var rim = new T.Vector3(0, height, -radius).applyQuaternion(quat);
            var lip = lips.clone().addScaledVector(rootFwd, .008);
            var goal = lip.clone().sub(rim).add(handle);
            hf = reachGrip(self, actor, handSpec, palm.clone().lerp(goal, sip));
            palm = hf.palm; pos.copy(palm).sub(handle);
            pos.add(lip.clone().sub(rim).sub(pos).clampLength(0, .012).multiplyScalar(sip));
            if (handSpec === 'R') quat.multiply(new T.Quaternion().setFromAxisAngle(up, Math.PI));
            tip = pos.clone().add(rim); contact = lip;
            stage = sip > .9 && tip.distanceTo(lip) < .02 ? 'sip' : 'hold';
            if (cup && kitchen && b.station === 'dining' && sip === 0) {
              var table = kitchen.dining;
              var seat = self._sceneAnchorsManifest.kitchen[clip];
              var rest = seat && local(seat.x + .16, table.topY + .0345, table.z - .323);
              if (rest && rest.distanceTo(pos) < .22) {
                var place = smooth((rest.y + .115 - pos.y) / .094);
                var held = pos.clone().lerp(rest, place);
                hf = reachGrip(self, actor, handSpec, held.clone().add(handle));
                palm = hf.palm;
                pos.copy(palm).sub(handle).lerp(held, place);
                pos.y = Math.max(rest.y, pos.y);
                stage = place >= .999 ? 'rest' : st.clipTime < st.clipDur / 2 ? 'lift' : 'lower';
                tip = pos.clone(); contact = rest;
              }
            }
          } else if (type === 'sponge') {

            pos.copy(palm).addScaledVector(palmN, .024).addScaledVector(fwd, .008);
            quat = _quatBasisZ(fwd, palmN);
          } else if (type === 'dishcloth') {
            pos.copy(palm).addScaledVector(palmN, .020).addScaledVector(fwd, .024);
            quat = _quatBasisZ(fwd, palmN);
          } else if (type === 'plate') {
            pos.copy(palm).addScaledVector(palmN, .032).addScaledVector(fwd, .024);
            quat = _quatBasisZ(fwd, palmN);
          } else if (type === 'knife') {
            var zd = fwd.clone().addScaledVector(up, -.34).normalize();
            pos.copy(palm).addScaledVector(fwd, .032).addScaledVector(palmN, .012).addScaledVector(up, -.008);
            quat = _quatBasisZ(zd, up);
          } else if (type === 'ladle' || type === 'spoon') {
            var zdl = fwd.clone().addScaledVector(up, -.70).normalize();
            pos.copy(palm).addScaledVector(fwd, .022).addScaledVector(palmN, .012).addScaledVector(up, -.012);
            quat = _quatBasisZ(zdl, palmN);
          } else if (type === 'bowl') {
            pos.copy(palm).addScaledVector(up, .032).addScaledVector(palmN, .020).addScaledVector(fwd, .012);
            quat = _quatBasisZ(rootFwd, up);
          } else if (type === 'teacup') {
            pos.copy(palm).addScaledVector(up, .034).addScaledVector(palmN, .012).addScaledVector(fwd, .006);
            quat = _quatBasisZ(rootFwd, up);
            if (spec.mode === 'sip') quat.multiply(new T.Quaternion().setFromAxisAngle(new T.Vector3(1, 0, 0), -.18));
          } else if (type === 'apple' || type === 'food') {
            pos.copy(palm).addScaledVector(palmN, .046).addScaledVector(fwd, .012).addScaledVector(up, .012);
            quat = _quatBasisZ(rootFwd, up);
          } else if (type === 'towel') {
            pos.copy(palm).addScaledVector(palmN, .026).addScaledVector(fwd, .014).addScaledVector(up, .016);
            quat = _quatBasisZ(fwd, up);
            if (spec.mode === 'hold') quat.multiply(new T.Quaternion().setFromAxisAngle(new T.Vector3(1, 0, 0), .12));
          } else if (type === 'glass') {
            pos.copy(palm).addScaledVector(up, .036).addScaledVector(palmN, .012).addScaledVector(fwd, .006);
            quat = _quatBasisZ(rootFwd, up);
            if (spec.mode === 'sip') quat.multiply(new T.Quaternion().setFromAxisAngle(new T.Vector3(1, 0, 0), -.20));
          } else if (type === 'sauna_bucket') {
            pos.copy(palm).addScaledVector(palmN, .018).addScaledVector(up, -.006).addScaledVector(fwd, .010);
            quat = _quatBasisZ(rootFwd, up);
          } else if (type === 'sauna_ladle') {
            var zla = fwd.clone().addScaledVector(up, -.52).normalize();
            pos.copy(palm).addScaledVector(fwd, .026).addScaledVector(palmN, .012).addScaledVector(up, .006);
            quat = _quatBasisZ(zla, palmN);
          } else {
            pos.copy(palm);
          }
          // palm distance is the actual grip lever; report palm distance for verification
          handDist = Math.round(pos.distanceTo(palm) * 1000) / 1000;
        }
        rig.group.position.copy(pos); rig.group.quaternion.copy(quat);
        if (type === 'bowl') bowl = pos.clone();
        rig.group.scale.setScalar(1);
        if (type === 'spoon' && tip) rig.group.scale.z = (spec.mode === 'eat' ? length : shaft) / .155;
        rig.group.visible = true; rig.group.updateMatrixWorld(true);
        var nrm2 = new T.Vector3(0, 0, 1).applyQuaternion(quat);
        facing = Math.round(nrm2.dot(camPos.clone().sub(pos).normalize()) * 100) / 100;
      }
      var dbg = {
        type: type, activity: ref.key, clip: clip, mode: spec.mode || b.mode || '', screen: kind,
        hand: spec.hand || '', label: lbl, visible: true, handPropCount: specs.length,
        station: b.station || '', position: [Math.round(pos.x * 1000) / 1000, Math.round(pos.y * 1000) / 1000, Math.round(pos.z * 1000) / 1000],
        phase: stage, contactError: tip && contact ? tip.distanceTo(contact) : null,
        handDistance: handDist, screenFacingCamera: facing, age: Math.round((st.age || 0) * 100) / 100
      };
      items.push(dbg); if (!firstDebug) firstDebug = dbg;
    });
    this._propGaze[actorKey] = null;
    this._propDebug[actorKey] = firstDebug ? Object.assign({}, firstDebug, { items: items }) : null;
  };
  function clipDurationFallback(ref) {
    var d = ref && ref.binding && ref.binding.duration;
    return d || 8.0;
  }
  A.prototype._actorSeatContact = function (actor) {
    var body = actor && actor.bodyMesh;
    if (!body || !body.geometry || !actor.seatIndices || !actor.seatIndices.length) return null;
    var T = root.THREE, v = new T.Vector3(), pos = body.geometry.attributes.position, best = Infinity;
    for (var j = 0; j < actor.seatIndices.length; j++) {
      var vi = actor.seatIndices[j], ry = pos.getY(vi);
      if (ry < 0.78 || ry > 1.12) continue;
      body.boneTransform(vi, v); v.applyMatrix4(body.matrixWorld);
      if (v.y < best) best = v.y;
    }
    return isFinite(best) ? best : null;
  };
  A.prototype._syncStationSeats = function () {
    var chairs = this._kitchenChairSeats || [];
    if (chairs.length) {
      chairs.forEach(function (c) { c.parts.forEach(function (p) { p.m.position.y = p.y; }); });
      if (this.sceneName === 'kitchen') {
        var comp = this.companion;
        var actors = [['primary', this], ['companion', comp]];
        for (var ai = 0; ai < actors.length; ai++) {
          var act = actors[ai][1];
          if (!act || !act.bones) continue;
          var clip = ai === 0 ? this.currentClip : (act.currentClip || (this.compAction && this.compAction.clip) || '');
          var anch = this._sceneAnchorsManifest && this._sceneAnchorsManifest.kitchen && this._sceneAnchorsManifest.kitchen[clip];
          if (ai === 1 && !(this.duo && this.duo.active)) continue;
          if (!anch || anch.seatTop == null) continue;
          var contact = this._actorSeatContact(act);
          if (contact == null) continue;
          var best = null, bd = 9;
          chairs.forEach(function (c) { var d = Math.abs((Number(c.x) || 0) - (Number(anch.x) || 0)); if (d < bd) { bd = d; best = c; } });
          if (best) {
            var shift = contact - 0.51;
            best.parts.forEach(function (p) { p.m.position.y = p.y + shift; });
          }
        }
      }
    }
    var sd = this._studyChairSeat;
    if (sd) {
      sd.parts.forEach(function (p) { p.m.position.y = p.y; });
      if (this.sceneName === 'study') {
        var sel = null;
        var anchorsS = (this._sceneAnchorsManifest && this._sceneAnchorsManifest.study) || {};
        var pc = this.currentClip || '';
        if (anchorsS[pc] && anchorsS[pc].seatTop != null) sel = this;
        else if (this.companion && this.duo && this.duo.active) {
          var cc = this.companion.currentClip || (this.compAction && this.compAction.clip) || '';
          if (anchorsS[cc] && anchorsS[cc].seatTop != null) sel = this.companion;
        }
        if (sel) {
          var c2 = this._actorSeatContact(sel);
          if (c2 != null) {
            var d2 = c2 - 0.4535;
            sd.parts.forEach(function (p) { p.m.position.y = p.y + d2; });
          }
        }
      }
    }
    // v70 sauna: thin towel/seat pads follow the actual buttock contact of
    // each avatar on the two-tier wooden benches (wood structure stays fixed).
    var sauna = this._saunaSeats;
    if (sauna) {
      Object.keys(sauna).forEach(function (k) { var pad = sauna[k]; if (pad && pad.mesh) { pad.mesh.position.y = pad.baseY; pad.mesh.scale.y = pad.baseThick || .03; } });
      if (this.sceneName === 'sauna') {
        var anchorsSa = (this._sceneAnchorsManifest && this._sceneAnchorsManifest.sauna) || {};
        var actorsSa = [['primary', this], ['companion', this.companion]];
        for (var si = 0; si < actorsSa.length; si++) {
          var actSa = actorsSa[si][1];
          if (!actSa || !actSa.bones) continue;
          if (si === 1 && !(this.duo && this.duo.active)) continue;
          var clipSa = si === 0 ? this.currentClip : (actSa.currentClip || (this.compAction && this.compAction.clip) || '');
          if (!clipSa) continue;
          var ownSa = anchorsSa[clipSa];
          if (!ownSa) continue;
          var anchSa = ownSa;
          if (si === 1 && !PAIR_STATION_CLIPS[clipSa] && ownSa.companion) anchSa = ownSa.companion;
          var slotSa = anchSa && anchSa.seatSlot;
          var padSa = slotSa && sauna[slotSa];
          if (!padSa) continue;
          var contactSa = this._actorSeatContact(actSa);
          if (contactSa == null) continue;
          var benchTopSa = padSa.benchTop != null ? padSa.benchTop : padSa.baseY;
          var thickSa = Math.max(0.015, Math.min(0.13, contactSa - benchTopSa));
          padSa.mesh.scale.y = thickSa;
          padSa.mesh.position.y = benchTopSa + thickSa / 2;
        }
      }
    }
  };
  A.prototype._stepStationProps = function (dt) {
    var now = (typeof performance !== 'undefined' ? performance.now() : Date.now()) / 1000;
    var fx = this._kitchenFx, kg = this.sceneGroups && this.sceneGroups.kitchen;
    if (fx && kg && kg.visible) {
      var active = this.sceneEffect === 'cook';
      if (fx.group.visible !== active) fx.group.visible = active;
      if (active) {
        var arr = fx.steam.geometry.attributes.position.array;
        for (var i = 0; i < arr.length; i += 3) {
          arr[i + 1] += dt * (0.11 + ((i / 3) % 5) * .012);
          arr[i] += Math.sin((now + i) * .8) * dt * .012;
          if (arr[i + 1] > fx.topY) { arr[i + 1] = fx.baseY; arr[i] = -0.05 + (Math.random() - .5) * .18; arr[i + 2] = -0.225 + (Math.random() - .5) * .16; }
        }
        fx.steam.geometry.attributes.position.needsUpdate = true;
        fx.steam.material.opacity = .24 + Math.sin(now * 1.4) * .04;
      }
    }
    var sd = this._studyDesk, sg = this.sceneGroups && this.sceneGroups.study;
    if (sd && sd.monitorCtx && sg && sg.visible) {
      var clip = this.currentClip || '';
      var kind = /k70_pc_help/.test(clip) ? 'help' : (/k70_laptop_desk/.test(clip) ? 'work' : 'idle');
      if (this._monitorKind !== kind || !this._monitorDrawAt || now - this._monitorDrawAt >= .55) {
        this._monitorKind = kind; this._monitorDrawAt = now;
        _screenDraw(sd.monitorCtx, sd.monitorCanvas.width, sd.monitorCanvas.height, kind === 'help' ? 'help' : 'work', now,
          kind === 'help' ? 'Team-Editor · Hilfe (simuliert)' : (kind === 'idle' ? 'Arbeitszimmer · Monitor (simuliert)' : 'Editor · Notizen (simuliert)'));
        sd.monitorTex.needsUpdate = true;
      }
    }
  };

  A.prototype.getBathFitMetrics = function (actorKey) {
    if (this.sceneName !== 'bathroom') return null;
    var isComp = actorKey === 'companion';
    var actor = isComp ? this.companion : this;
    var rootObj = isComp ? (this.companion && this.companion.root) : this.root;
    var body = actor && actor.bodyMesh;
    if (!body || !rootObj || !rootObj.visible) return null;
    var anchor = isComp ? null : this._bathAnchorCurrent;
    var slot = isComp ? 'companion' : (anchor && anchor.slot) || 'front';
    var T = root.THREE, v = new T.Vector3(), pos = body.geometry.attributes.position;
    var idx = (actor.groundIndices && actor.groundIndices.length) ? actor.groundIndices : null;
    if (!idx) return null;
    var GEO = (this._propManifest && this._propManifest.bath_geometry) || BATH_GEOMETRY;
    var floor = this._groundY();
    if (this.showerOn) floor = 0.07;
    else if (slot === 'tub') floor = 0.110;
    if (anchor && anchor.floorY != null) floor = Number(anchor.floorY);
    var tub = GEO.tub || BATH_GEOMETRY.tub;
    var tx = tub.cx, tz = tub.cz, iRx = tub.innerRx, iRz = tub.innerRz, oRx = tub.outerRx, oRz = tub.outerRz;
    var bottomY = 0.055, topY = 0.57;
    var minY = Infinity, maxY = -Infinity, floorDepth = 0, floorPts = 0;
    var wallHits = 0, maxWall = 0, outside = 0, farOutside = 0, checked = 0;
    var worst = null, outerHits = 0;
    var obsBoxes = [];
    try {
      var wcG = GEO.wc || { x: 1.0, z: 0.8, seatY: 0.44 };
      var wcxO = Number(wcG.x) || 1.0, wczO = Number(wcG.z) || 0.8, tankX = Number(wcG.tankX) || 1.29;
      obsBoxes.push({ name: 'wc_bowl', x0: wcxO - 0.17, x1: wcxO + 0.18, y0: 0.03, y1: 0.50, z0: wczO - 0.22, z1: wczO + 0.22 });
      obsBoxes.push({ name: 'wc_tank', x0: tankX - 0.09, x1: tankX + 0.09, y0: 0.42, y1: 0.86, z0: wczO - 0.23, z1: wczO + 0.23 });
      var stG = GEO.stool || { x: -0.22, z: 0.58, topY: 0.50 };
      obsBoxes.push({ name: 'stool', x0: (Number(stG.x) || -0.22) - 0.255, x1: (Number(stG.x) || -0.22) + 0.255,
        y0: 0.015, y1: Number(stG.topY) || 0.50, z0: (Number(stG.z) || 0.58) - 0.255, z1: (Number(stG.z) || 0.58) + 0.255 });
      var skG = GEO.sink || { x: -1.03, z: -0.06, topY: 0.82 };
      obsBoxes.push({ name: 'sink', x0: (Number(skG.x) || -1.03) - 0.23, x1: (Number(skG.x) || -1.03) + 0.23,
        y0: 0.015, y1: Number(skG.topY) || 0.82, z0: (Number(skG.z) || -0.06) - 0.20, z1: (Number(skG.z) || -0.06) + 0.20 });
    } catch (eObs) {}
    var obsHits = {}, obsMax = 0, obsWorst = null;
    for (var i = 0; i < idx.length; i++) {
      var vi = idx[i];
      body.boneTransform(vi, v); v.applyMatrix4(body.matrixWorld);
      if (v.y < minY) minY = v.y;
      if (v.y > maxY) maxY = v.y;
      if (v.y < floor - 0.02) { floorPts++; floorDepth = Math.max(floorDepth, floor - v.y); }
      if (slot !== 'tub' && slot !== 'tub_clean') continue;
      // test actual body surface against the hollow oval shell (below rim)
      if (v.y < 0.045 || v.y > topY + 0.025) continue;
      checked++;
      var yy = Math.max(bottomY, Math.min(topY, v.y));
      var f = 0.94 + 0.06 * ((yy - bottomY) / (topY - bottomY));
      var rIn = Math.sqrt(((v.x - tx) / (iRx * f)) ** 2 + ((v.z - tz) / (iRz * f)) ** 2);
      var rOut = Math.sqrt(((v.x - tx) / (oRx * f)) ** 2 + ((v.z - tz) / (oRz * f)) ** 2);
      if (rIn > 1.015 && rOut < 0.995 && v.y < 0.532) {
        // body surface is inside the solid wall band between inner and outer shell below the rim
        wallHits++;
        var w = Math.min(rIn - 1.0, 1.0 - rOut);
        if (w > maxWall) {
          maxWall = w;
          var wbone = '';
          try {
            var siW = body.geometry.attributes.skinIndex, swW = body.geometry.attributes.skinWeight, skW = body.skeleton && body.skeleton.bones || [];
            if (siW && swW) { var bwW = -1, bjW = 0; for (var wwi = 0; wwi < 4; wwi++) { var wwv = swW.getComponent ? swW.getComponent(vi, wwi) : swW.array[vi * 4 + wwi]; if (wwv > bwW) { bwW = wwv; bjW = siW.getComponent ? siW.getComponent(vi, wwi) : siW.array[vi * 4 + wwi]; } } wbone = (skW[bjW] && skW[bjW].name) || ''; }
          } catch (eWB) {}
          worst = { x: Math.round(v.x * 1000) / 1000, y: Math.round(v.y * 1000) / 1000, z: Math.round(v.z * 1000) / 1000, restY: Math.round(pos.getY(vi) * 1000) / 1000, rIn: Math.round(rIn * 1000) / 1000, rOut: Math.round(rOut * 1000) / 1000, bone: wbone };
        }
      } else if (rOut >= 0.995 && v.y < 0.54) {
        outside++;
        if (rOut > 1.10) farOutside++;
      } else if (v.y >= 0.532 && v.y <= topY + 0.035 && rIn > 1.0 && rOut <= 1.04) {
        // forearm/hand resting on the padded rim (allowed hand-on-rim contact)
        outerHits++;
      }
    }
    for (var oi = 0; oi < obsBoxes.length; oi++) {
      var ob = obsBoxes[oi];
      for (var oj = 0; oj < idx.length; oj++) {
        var vj = idx[oj];
        body.boneTransform(vj, v); v.applyMatrix4(body.matrixWorld);
        if (v.x > ob.x0 + .006 && v.x < ob.x1 - .006 && v.y > ob.y0 + .006 && v.y < ob.y1 - .006 && v.z > ob.z0 + .006 && v.z < ob.z1 - .006) {
          var od = Math.min(v.x - ob.x0, ob.x1 - v.x, v.y - ob.y0, ob.y1 - v.y, v.z - ob.z0, ob.z1 - v.z);
          if (!obsHits[ob.name] || od > obsHits[ob.name].depth) {
            var obone = '';
            try {
              var siO = body.geometry.attributes.skinIndex, swO = body.geometry.attributes.skinWeight, skO = body.skeleton && body.skeleton.bones || [];
              if (siO && swO) { var bwO = -1, bjO = 0; for (var woi = 0; woi < 4; woi++) { var wov = swO.getComponent ? swO.getComponent(vj, woi) : swO.array[vj * 4 + woi]; if (wov > bwO) { bwO = wov; bjO = siO.getComponent ? siO.getComponent(vj, woi) : siO.array[vj * 4 + woi]; } } obone = (skO[bjO] && skO[bjO].name) || ''; }
            } catch (eOB) {}
            obsHits[ob.name] = { depth: Math.round(od * 1000) / 1000, bone: obone,
              point: [Math.round(v.x * 1000) / 1000, Math.round(v.y * 1000) / 1000, Math.round(v.z * 1000) / 1000] };
          }
          if (od > obsMax) { obsMax = od; obsWorst = { name: ob.name, depth: Math.round(od * 1000) / 1000, bone: obone }; }
        }
      }
    }
    return {
      actor: isComp ? 'companion' : 'primary', scene: 'bathroom', slot: slot, anchor: anchor ? { x: anchor.x, z: anchor.z, yaw: anchor.yaw } : null,
      points: idx.length, checked: checked, minY: Math.round(minY * 1000) / 1000, floor: floor, floorDepth: Math.round(floorDepth * 1000) / 1000,
      floorPoints: floorPts, wallHits: wallHits, maxWall: Math.round(maxWall * 10000) / 10000, worstWall: worst,
      outsideBelowRim: outside, farOutsideBelowRim: farOutside, rimContact: outerHits,
      furnitureHits: obsHits, furnitureMax: Math.round(obsMax * 1000) / 1000, worstFurniture: obsWorst,
      bounds: actor._lastBounds || null
    };
  };

  A.prototype.getSceneFitMetrics = function (actorKey) {
    var scene = this.sceneName;
    if (scene !== 'kitchen' && scene !== 'study' && scene !== 'sauna') return null;
    var isComp = actorKey === 'companion';
    var actor = isComp ? this.companion : this;
    var rootObj = isComp ? (actor && actor.root) : this.root;
    if (!actor || !actor.bodyMesh || !rootObj || !rootObj.visible) return null;
    var body = actor.bodyMesh, idx = actor.groundIndices;
    if (!body || !body.skeleton || !idx) return null;
    var T = root.THREE, v = new T.Vector3(), pos = body.geometry.attributes.position;
    var floor = this._groundY();
    var anchor = isComp ? this._sceneAnchorCurrentComp : this._sceneAnchorCurrent;
    if (anchor && anchor.floorY != null) floor = Number(anchor.floorY);
    var geo = this._sceneGeometry || {};
    var boxes = [], FY = 0.0155, TOP = 1.035, DT = 0.76, DZ = 0.26, DTOP = 0.76, DS = null;
    if (scene === 'kitchen') {
      var K = geo.kitchen || KITCHEN_GEOMETRY;
      FY = K.floorY || 0.0155;
      var IS = K.island || { x: -0.8, z: 0.03, w: 2.85, d: 0.78, topY: 0.995 };
      TOP = IS.topY || 1.035;
      var DD = K.dining || { x: 2.02, z: 0.38, w: 1.04, d: 0.80, topY: 0.757, thick: 0.034 };
      DT = DD.topY || 0.76; DZ = DD.z != null ? DD.z : 0.26;
      boxes.push({ name: 'island_body', x0: IS.x - IS.w / 2, x1: IS.x + IS.w / 2, y0: FY, y1: TOP - .045, z0: IS.z - IS.d / 2, z1: IS.z + IS.d / 2 });
      boxes.push({ name: 'island_top', x0: IS.x - IS.w / 2 - .05, x1: IS.x + IS.w / 2 + .05, y0: TOP - .05, y1: TOP, z0: IS.z - IS.d / 2 - .02, z1: IS.z + IS.d / 2 + .02 });
      boxes.push({ name: 'back_run', x0: -2.40, x1: 0.65, y0: FY, y1: TOP, z0: -1.78, z1: -1.13 });
      boxes.push({ name: 'fridge', x0: 0.50, x1: 1.23, y0: FY, y1: 1.98, z0: -1.78, z1: -1.06 });
      boxes.push({ name: 'dining_top', x0: DD.x - DD.w / 2 + .04, x1: DD.x + DD.w / 2 - .04, y0: DT - (DD.thick || .034), y1: DT + .006, z0: DZ - DD.d / 2 + .04, z1: DZ + DD.d / 2 - .04 });
    } else if (scene === 'sauna') {
      var SN = geo.sauna || SAUNA_GEOMETRY;
      FY = SN.floorY || 0.0155;
      var CB = SN.cabin || { x0: -2.22, x1: -0.08, z0: -1.66, z1: 0.26, h: 2.22, glassZ: 0.27 };
      var LB = SN.lowerBench || { x: -1.16, z: -0.93, w: 1.78, d: 0.48, topY: 0.455 };
      var UB = SN.upperBench || { x: -1.16, z: -1.24, w: 1.78, d: 0.38, topY: 0.865 };
      var STV = SN.stove || { x: -0.42, z: -0.28, radius: 0.23 };
      boxes.push({ name: 'sauna_rest_wall', x0: -2.35, x1: 2.38, y0: FY, y1: 2.60, z0: -1.80, z1: -1.64 });
      boxes.push({ name: 'sauna_cabin_back', x0: CB.x0, x1: CB.x1, y0: FY, y1: CB.h, z0: CB.z0 - .06, z1: CB.z0 + .04 });
      boxes.push({ name: 'sauna_cabin_left', x0: CB.x0 - .08, x1: CB.x0 + .04, y0: FY, y1: CB.h, z0: CB.z0, z1: CB.z1 });
      boxes.push({ name: 'sauna_cabin_right', x0: CB.x1 - .04, x1: CB.x1 + .08, y0: FY, y1: CB.h, z0: CB.z0, z1: CB.z1 });
      boxes.push({ name: 'sauna_glass_front', x0: CB.glassX0 != null ? CB.glassX0 : CB.x0, x1: CB.glassX1 != null ? CB.glassX1 : CB.x1, y0: FY, y1: CB.h, z0: CB.glassZ - .025, z1: CB.glassZ + .03 });
      boxes.push({ name: 'sauna_stove', x0: STV.x - STV.radius, x1: STV.x + STV.radius, y0: FY, y1: 0.76,
                   z0: STV.z - STV.radius, z1: STV.z + STV.radius });
      boxes.push({ name: 'sauna_lower_bench', x0: LB.x - LB.w / 2, x1: LB.x + LB.w / 2, y0: FY, y1: LB.topY - .015,
                   z0: LB.z - LB.d / 2, z1: LB.z + LB.d / 2 });
      boxes.push({ name: 'sauna_upper_bench', x0: UB.x - UB.w / 2, x1: UB.x + UB.w / 2, y0: FY, y1: UB.topY - .015,
                   z0: UB.z - UB.d / 2, z1: UB.z + UB.d / 2 });
      (SN.loungers || []).forEach(function (lg) {
        boxes.push({ name: 'wellness_' + (lg.id || 'lounger'), x0: lg.x - lg.w / 2, x1: lg.x + lg.w / 2,
                     y0: FY, y1: (Number(lg.topY) || .50) - .008, z0: lg.z - lg.len / 2, z1: lg.z + lg.len / 2 });
      });
      var STB = SN.sideTable;
      if (STB) boxes.push({ name: 'wellness_side_table', x0: STB.x - STB.r, x1: STB.x + STB.r,
                            y0: FY, y1: (Number(STB.y) || .54) - .01, z0: STB.z - STB.r, z1: STB.z + STB.r });
    } else {
      var S = geo.study || STUDY_GEOMETRY;
      FY = S.floorY || 0.0155;
      DS = S.desk || { x: 0, z: -0.55, w: 2.05, d: 0.75, topY: 0.722, thick: 0.020 };
      DTOP = DS.topY || 0.76;
      boxes.push({ name: 'desk_top', x0: DS.x - DS.w / 2 + .03, x1: DS.x + DS.w / 2 - .03, y0: DTOP - (DS.thick || .028), y1: DTOP, z0: DS.z - DS.d / 2 + .03, z1: DS.z + DS.d / 2 - .03 });
      boxes.push({ name: 'bookshelf', x0: 0.93, x1: 1.97, y0: FY, y1: 2.12, z0: -1.80, z1: -1.37 });
    }
    var minY = Infinity, maxY = -Infinity, minX = Infinity, maxX = -Infinity, minZ = Infinity, maxZ = -Infinity;
    var floorHits = 0, floorWorst = 0;
    var hits = {};
    var extraIdx = actor._furnitureIdx || (actor === this && this._furnitureIdx) || null;
    function scanIndex(vi) {
      body.boneTransform(vi, v); v.applyMatrix4(body.matrixWorld);
      if (v.y < minY) minY = v.y; if (v.y > maxY) maxY = v.y;
      if (v.x < minX) minX = v.x; if (v.x > maxX) maxX = v.x;
      if (v.z < minZ) minZ = v.z; if (v.z > maxZ) maxZ = v.z;
      if (v.y < floor - 0.010) { floorHits++; if (floor - v.y > floorWorst) floorWorst = floor - v.y; }
      for (var bi = 0; bi < boxes.length; bi++) {
        var b = boxes[bi], m = 0.006;
        // recessed sink cutout in the island top is free space above the basin
        if ((b.name === 'island_top' || b.name === 'island_body') && v.x > -2.16 && v.x < -1.54 && v.z > -0.42 && v.z < -0.03 && v.y > 0.90) continue;
        if (v.x > b.x0 + m && v.x < b.x1 - m && v.z > b.z0 + m && v.z < b.z1 - m && v.y > b.y0 + m && v.y < b.y1 - m) {
          var depth = Math.min(v.x - b.x0, b.x1 - v.x, v.z - b.z0, b.z1 - v.z, v.y - b.y0, b.y1 - v.y);
          var cur = hits[b.name];
          if (!cur || depth > cur.depth) {
            var boneName = '';
            try {
              var siA = body.geometry.attributes.skinIndex, swA = body.geometry.attributes.skinWeight, skB = body.skeleton && body.skeleton.bones || [];
              if (siA && swA) {
                var bwv = -1, bjv = 0;
                for (var wi = 0; wi < 4; wi++) {
                  var wv = swA.getComponent ? swA.getComponent(vi, wi) : swA.array[vi * 4 + wi];
                  if (wv > bwv) { bwv = wv; bjv = siA.getComponent ? siA.getComponent(vi, wi) : siA.array[vi * 4 + wi]; }
                }
                boneName = (skB[bjv] && skB[bjv].name) || '';
              }
            } catch (eBone) {}
            hits[b.name] = { depth: Math.round(depth * 1000) / 1000,
              point: [Math.round(v.x * 1000) / 1000, Math.round(v.y * 1000) / 1000, Math.round(v.z * 1000) / 1000],
              restY: Math.round(pos.getY(vi) * 1000) / 1000, bone: boneName };
          }
        }
      }
    }
    for (var i = 0; i < idx.length; i++) scanIndex(idx[i]);
    if (extraIdx && extraIdx.length) for (var ei = 0; ei < extraIdx.length; ei++) scanIndex(extraIdx[ei]);
    // seat contact (butt + thighs) with the same definition as getPoseMetrics
    var seatContact = Infinity;
    var sIdx = actor.seatIndices && actor.seatIndices.length ? actor.seatIndices : idx;
    for (var j = 0; j < sIdx.length; j++) {
      var si = sIdx[j], ry = pos.getY(si);
      if (ry < 0.78 || ry > 1.12) continue;
      body.boneTransform(si, v); v.applyMatrix4(body.matrixWorld);
      if (v.y < seatContact) seatContact = v.y;
    }
    var pv = new T.Vector3();
    if (actor.bones && actor.bones['b__Pelvis__']) actor.bones['b__Pelvis__'].getWorldPosition(pv);
    var actualSeatTop = null;
    if (anchor && anchor.seatTop != null) {
      if (scene === 'kitchen' && this._kitchenChairSeats && this._kitchenChairSeats.length) {
        var bc = null, bcd = 9;
        this._kitchenChairSeats.forEach(function (c) { var dd = Math.abs((Number(c.x) || 0) - (Number(anchor.x) || 0)); if (dd < bcd) { bcd = dd; bc = c; } });
        if (bc) actualSeatTop = bc.parts[1].m.position.y + 0.015;
      } else if (scene === 'study' && this._studyChairSeat) {
        actualSeatTop = this._studyChairSeat.parts[1].m.position.y + 0.0175;
      } else if (scene === 'sauna') {
        if (this._saunaSeats && this._saunaSeats[anchor.seatSlot]) {
          var spad = this._saunaSeats[anchor.seatSlot];
          actualSeatTop = spad.mesh.position.y + (spad.mesh.scale.y || 0.03) * 0.5;
        } else if (/^lounger/.test(String(anchor.seatSlot || ''))) {
          var SNG = geo.sauna || SAUNA_GEOMETRY;
          var lgs = SNG.loungers || [];
          for (var li = 0; li < lgs.length; li++) if (lgs[li].id === anchor.seatSlot) actualSeatTop = Number(lgs[li].topY) || 0.50;
        }
      }
    }
    var seatGapActualVal = (actualSeatTop != null && isFinite(seatContact)) ? (seatContact - actualSeatTop) : null;
    // Side-lying lounger clips rest on the lowest body surface, not the buttock set.
    if (anchor && /^lounger/.test(String(anchor.seatSlot || '')) && actualSeatTop != null && isFinite(minY)) {
      seatGapActualVal = minY - actualSeatTop;
    }
    return {
      scene: scene, actor: isComp ? 'companion' : 'primary', clip: (isComp && actor.currentClip) || this.currentClip || '',
      anchor: anchor ? { key: anchor.key || '', x: anchor.x, z: anchor.z, yaw: anchor.yaw, seatTop: anchor.seatTop != null ? anchor.seatTop : null } : null,
      floor: Math.round(floor * 10000) / 10000, baseFloor: Math.round(FY * 10000) / 10000,
      minY: Math.round(minY * 10000) / 10000, maxY: Math.round(maxY * 10000) / 10000,
      minX: Math.round(minX * 1000) / 1000, maxX: Math.round(maxX * 1000) / 1000,
      minZ: Math.round(minZ * 1000) / 1000, maxZ: Math.round(maxZ * 1000) / 1000,
      floorMinGap: Math.round((minY - floor) * 10000) / 10000, floorHits: floorHits,
      floorMaxDepth: Math.round(floorWorst * 1000) / 1000,
      seatContactY: isFinite(seatContact) ? Math.round(seatContact * 1000) / 1000 : null,
      seatTarget: anchor && anchor.seatTop != null ? Number(anchor.seatTop) : null,
      seatGap: (isFinite(seatContact) && anchor && anchor.seatTop != null) ? Math.round((seatContact - Number(anchor.seatTop)) * 1000) / 1000 : null,
      seatActualTop: actualSeatTop != null ? Math.round(actualSeatTop * 1000) / 1000 : null,
      seatGapActual: seatGapActualVal != null ? Math.round(seatGapActualVal * 1000) / 1000 : null,
      pelvis: [Math.round(pv.x * 1000) / 1000, Math.round(pv.y * 1000) / 1000, Math.round(pv.z * 1000) / 1000],
      collisions: hits, collisionCount: Object.keys(hits).length,
      topY: scene === 'kitchen' ? TOP : DTOP
    };
  };

  A.prototype.getPropMetrics = function () {
    var d = this._propDebug || {};
    function pack(m) {
      if (!m) return null;
      return Object.assign({}, m);
    }
    var rigsObj = this._propRigs || {};
    return {
      primary: pack(d.primary), companion: pack(d.companion),
      sharedGeometries: this._propShared ? 9 : 0,
      rigs: Object.keys(rigsObj).length,
      rigDetails: Object.keys(rigsObj).map(function (k) {
        var r = rigsObj[k] || {};
        return { key: k, canvas: [r.cw || 0, r.ch || 0], screenType: r.drawType || '', visible: !!(r.group && r.group.visible) };
      }),
      lowQuality: !!this._propLow,
      bathAnchor: this._bathAnchorCurrent ? { slot: this._bathAnchorCurrent.slot,
        x: this._bathAnchorCurrent.x, z: this._bathAnchorCurrent.z } : null,
      scene: this.sceneName
    };
  };
})(typeof window !== 'undefined' ? window : globalThis);
