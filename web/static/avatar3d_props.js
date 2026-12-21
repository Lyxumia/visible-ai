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
    stool: { x: -0.22, z: 0.58, topY: 0.50 }
  };
  var BATH_ANCHORS = {
    bad_bath: { slot: 'tub', x: 0.43, z: -0.23, yaw: 0, focusX: 0.16, focusZ: -0.23, waterY: 0.415, backrest: true },
    bad_bathtub_relax: { slot: 'tub', x: 0.43, z: -0.23, yaw: 0, focusX: 0.16, focusZ: -0.23, waterY: 0.415, backrest: true },
    bad_bathtub_phone: { slot: 'tub', x: 0.43, z: -0.23, yaw: 0, focusX: 0.16, focusZ: -0.23, waterY: 0.415, backrest: true },
    bad_shower: { slot: 'shower', x: -0.88, z: 0.46, yaw: 0.08, focusX: -0.80, focusZ: 0.24 },
    bad_hair: { slot: 'sink', x: -0.72, z: 0.22, yaw: -0.18, focusX: -0.80, focusZ: 0.10 },
    bad_care: { slot: 'sink', x: -0.72, z: 0.20, yaw: -0.12, focusX: -0.80, focusZ: 0.08 },
    bad_shave: { slot: 'sink', x: -0.72, z: 0.20, yaw: -0.12, focusX: -0.80, focusZ: 0.08 },
    bad_shave_talk: { slot: 'sink', x: -0.72, z: 0.20, yaw: -0.12, focusX: -0.80, focusZ: 0.08 },
    bad_stubble_check_01: { slot: 'sink', x: -0.72, z: 0.20, yaw: -0.12, focusX: -0.80, focusZ: 0.08 },
    bad_stubble_check_02: { slot: 'sink', x: -0.72, z: 0.20, yaw: -0.12, focusX: -0.80, focusZ: 0.08 },
    bad_shaving: { slot: 'sink', x: -0.72, z: 0.20, yaw: -0.12, focusX: -0.80, focusZ: 0.08 },
    ls_date_mirror: { slot: 'sink', x: -0.72, z: 0.20, yaw: -0.12, focusX: -0.80, focusZ: 0.08 },
    bad_leg_waxing: { slot: 'stool', x: -0.22, z: 0.58, yaw: 0.15, focusX: -0.24, focusZ: 0.36, seatTopY: 0.50 },
    bad_choosing_clothes: { slot: 'clothes', x: 0.30, z: 0.54, yaw: 0.10, focusX: 0.20, focusZ: 0.30 }
  };
  var BATH_FALLBACK = { slot: 'front', x: 0.12, z: 0.52, yaw: 0, focusX: 0.08, focusZ: 0.24 };
  var BATH_CLIP_IDS = {
    ds_getready_shower: 'bad_shower', ls_date_bathtub_talk: 'bad_bath', ls_date_bathtub_listen: 'bad_bathtub_relax',
    ls_date_bathtub_text: 'bad_bathtub_phone', ls_date_brushing_hair: 'bad_hair', ds_getready_01: 'bad_care',
    ds_getready_02: 'bad_shave', ds_getready_03: 'bad_shave_talk', ds_getready_need_shave_01: 'bad_stubble_check_01',
    ds_getready_need_shave_02: 'bad_stubble_check_02', ls_date_shaving: 'bad_shaving',
    ls_date_mirror: 'ls_date_mirror', ls_date_leg_waxing: 'bad_leg_waxing', ls_date_choosing_clothes: 'bad_choosing_clothes'
  };
  var COMPANION_SPOTS = {
    tub: { x: 0.02, z: 0.62, yaw: 0.14 }, sink: { x: 0.36, z: 0.46, yaw: -0.10 },
    stool: { x: 0.64, z: 0.46, yaw: -0.16 }, clothes: { x: -0.62, z: 0.46, yaw: 0.12 },
    shower: { x: 0.46, z: 0.56, yaw: -0.12 }, front: { x: -0.40, z: 0.56, yaw: 0.10 }
  };
  root.__MATEO_BATH_CONST = { geometry: BATH_GEOMETRY, anchors: BATH_ANCHORS, fallback: BATH_FALLBACK, clipIds: BATH_CLIP_IDS };
  root.Avatar3DBath = root.__MATEO_BATH_CONST;

  var MANIFEST_URL = '/static/avatar3d/prop_bindings.json';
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
    this._viewFocusX = 0; this._viewFocusZ = 0; this._viewCamLift = 0;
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
        // look / text: phone sits in the palm with the lit screen angled toward
        // both the user's face and the viewer (so the UI remains readable).
        var toCn = toCam(pos); toCn.normalize();
        pos.addScaledVector(hf.palmN, 0.013).addScaledVector(hf.fwd, 0.012).addScaledVector(toCn, 0.014);
        var nLook = toHead(pos).normalize().multiplyScalar(0.34)
          .addScaledVector(toCn, 0.74)
          .addScaledVector(rootUp, 0.08);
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
      var slot = (this.propManifest && this.propManifest.surfaces && this.propManifest.surfaces[transfer.slot]) || { y: 0.58 };
      var surfY = Number(slot.y) || 0.012;
      var restQ = orthoQuat(new T.Vector3(0, 1, 0), rootFwd.clone().setY(0).normalize());
      if (transfer.type === 'drop') {
        if (st.clipTime >= atT - 0.06 && !st.surface) {
          st.surface = { x: pos.x, y: surfY + 0.006, z: pos.z, q: restQ.clone() };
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
          st.surface = { x: base.x + (gOff[0] || 0), y: surfY + 0.006, z: base.z + 0.04, q: restQ.clone() };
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
    var tub = GEO.tub || BATH_GEOMETRY.tub;
    var tx = tub.cx, tz = tub.cz, iRx = tub.innerRx, iRz = tub.innerRz, oRx = tub.outerRx, oRz = tub.outerRz;
    var bottomY = 0.055, topY = 0.57;
    var minY = Infinity, maxY = -Infinity, floorDepth = 0, floorPts = 0;
    var wallHits = 0, maxWall = 0, outside = 0, farOutside = 0, checked = 0;
    var worst = null, outerHits = 0;
    for (var i = 0; i < idx.length; i++) {
      var vi = idx[i];
      body.boneTransform(vi, v); v.applyMatrix4(body.matrixWorld);
      if (v.y < minY) minY = v.y;
      if (v.y > maxY) maxY = v.y;
      if (v.y < floor - 0.02) { floorPts++; floorDepth = Math.max(floorDepth, floor - v.y); }
      if (slot !== 'tub') continue;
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
        if (w > maxWall) { maxWall = w; worst = { x: Math.round(v.x * 1000) / 1000, y: Math.round(v.y * 1000) / 1000, z: Math.round(v.z * 1000) / 1000, restY: Math.round(pos.getY(vi) * 1000) / 1000, rIn: Math.round(rIn * 1000) / 1000, rOut: Math.round(rOut * 1000) / 1000 }; }
      } else if (rOut >= 0.995 && v.y < 0.54) {
        outside++;
        if (rOut > 1.10) farOutside++;
      } else if (v.y >= 0.532 && v.y <= topY + 0.035 && rIn > 1.0 && rOut <= 1.04) {
        // forearm/hand resting on the padded rim (allowed hand-on-rim contact)
        outerHits++;
      }
    }
    return {
      actor: isComp ? 'companion' : 'primary', scene: 'bathroom', slot: slot, anchor: anchor ? { x: anchor.x, z: anchor.z, yaw: anchor.yaw } : null,
      points: idx.length, checked: checked, minY: Math.round(minY * 1000) / 1000, floor: floor, floorDepth: Math.round(floorDepth * 1000) / 1000,
      floorPoints: floorPts, wallHits: wallHits, maxWall: Math.round(maxWall * 10000) / 10000, worstWall: worst,
      outsideBelowRim: outside, farOutsideBelowRim: farOutside, rimContact: outerHits,
      bounds: actor._lastBounds || null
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
