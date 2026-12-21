/* v71: begehbare Wohnung – Raumgruppen auf gemeinsamem Grundriss, natürliche
 * Gehsteuerung (gemessene Clip-Geschwindigkeit), weiche Übergänge, Raum-Culling,
 * Kameramodi und Tageslicht.  Läuft vollständig lokal ohne externe Assets. */
(function (root) {
  'use strict';
  var A = root.Avatar3DClient;
  if (!A) return;
  var origSetScene = A.prototype.setScene;
  var origGround = A.prototype._groundPose;
  var origGroundComp = A.prototype._groundCompanionPose;
  var origPlay = A.prototype._play;
  var origPlayComp = A.prototype._playCompanion;
  var origDuoCamera = A.prototype._duoCamera;
  var origDuoOffsets = A.prototype._duoOffsets;
  var origIdleComp = A.prototype._idleCompanionClip;
  var origUpdateProp = A.prototype._updateActorProp;
  var origAutoStep = A.prototype._autoStep;
  var origBathSpot = A.prototype._bathCompanionSpot;
  var origFrame = A.prototype._frame;
  var origStepComp = A.prototype._stepCompanion;

  function layout() { return root.__MATEO_APARTMENT_LAYOUT || null; }
  var SCENE_ROOM = { living: 'living', sofa: 'living', studio: 'living', bedroom: 'bedroom', kitchen: 'kitchen', study: 'study', sauna: 'sauna', fitness: 'fitness', bathroom: 'bathroom', apartment: 'living' };
  function roomForScene(scene) { return SCENE_ROOM[String(scene || 'living')] || 'living'; }
  function sceneForRoom(room) { return ({ living: 'living', bedroom: 'bedroom', kitchen: 'kitchen', study: 'study', sauna: 'sauna', fitness: 'fitness', bathroom: 'bathroom' })[room] || 'living'; }
  function roomDef(room) { var L = layout(); return (L && L.rooms && L.rooms[room]) || (L && L.rooms && L.rooms.living) || { offset: { x: 0, z: 0 }, yaw: 0 }; }
  function groupRoom(gid) { return ({ living: 'living', sofa: 'living', bedroom: 'bedroom', kitchen: 'kitchen', study: 'study', sauna: 'sauna', fitness: 'fitness', bathroom: 'bathroom' })[gid] || ''; }
  function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }
  function nowS() { return (typeof performance !== 'undefined' ? performance.now() : Date.now()) / 1000; }

  function localToWorld(room, x, z, yaw) {
    var rd = roomDef(room), th = Number(rd.yaw) || 0;
    var ox = Number((rd.offset || {}).x) || 0, oz = Number((rd.offset || {}).z) || 0;
    var c = Math.cos(th), s = Math.sin(th);
    return { x: ox + x * c + z * s, z: oz - x * s + z * c, yaw: (Number(yaw) || 0) + th };
  }
  function transformPointByRoom(room, x, z) {
    var rd = roomDef(room), th = Number(rd.yaw) || 0;
    var ox = Number((rd.offset || {}).x) || 0, oz = Number((rd.offset || {}).z) || 0;
    var c = Math.cos(th), s = Math.sin(th);
    return { x: ox + x * c + z * s, z: oz - x * s + z * c };
  }
  // The v70 grounding code intentionally resets the active scene group to the
  // origin for standalone rooms (sofa/bed furniture poses).  In the apartment
  // the room groups must stay on their shared floorplan transforms instead.
  function placeRoomGroup(gid) {
    var room = groupRoom(gid);
    if (!room) return;
    var rd = roomDef(room);
    var g = this.sceneGroups && this.sceneGroups[gid];
    if (!g) return;
    g.position.set(Number(rd.offset && rd.offset.x) || 0, 0, Number(rd.offset && rd.offset.z) || 0);
    g.rotation.set(0, Number(rd.yaw) || 0, 0);
    g.scale.setScalar(1);
  }
  function placeAllRoomGroups(client) {
    ['living', 'sofa', 'bedroom', 'kitchen', 'study', 'sauna', 'fitness', 'bathroom'].forEach(function (gid) {
      placeRoomGroup.call(client, gid);
    });
  }
  function transformBounds(room, b) {
    if (!b) return b;
    var td = roomDef(room), th = Number(td.yaw) || 0;
    if (Math.abs(th) < 0.001) {
      var ox = Number((td.offset || {}).x) || 0, oz = Number((td.offset || {}).z) || 0;
      return { minX: b.minX + ox, maxX: b.maxX + ox, minY: b.minY, maxY: b.maxY, minZ: b.minZ + oz, maxZ: b.maxZ + oz };
    }
    var xs = [], zs = [];
    [[b.minX, b.minZ], [b.minX, b.maxZ], [b.maxX, b.minZ], [b.maxX, b.maxZ]].forEach(function (p) {
      var q = transformPointByRoom(room, p[0], p[1]); xs.push(q.x); zs.push(q.z);
    });
    return { minX: Math.min.apply(null, xs), maxX: Math.max.apply(null, xs), minY: b.minY, maxY: b.maxY,
      minZ: Math.min.apply(null, zs), maxZ: Math.max.apply(null, zs) };
  }
  function transformActor(actor, room) {
    if (!actor || !actor.root) return;
    var th = Number(roomDef(room).yaw) || 0;
    var p = actor.root.position;
    var q = transformPointByRoom(room, p.x, p.z);
    p.x = q.x; p.z = q.z;
    actor.root.rotation.y = (Number(actor.root.rotation.y) || 0) + th;
    actor.root.updateMatrixWorld(true);
    if (actor._lastBounds) actor._lastBounds = transformBounds(room, actor._lastBounds);
  }
  function pointOfActor(actor) {
    if (!actor || !actor.root) return { x: 0, y: 0.9, z: 0 };
    var p = actor.root.position;
    return { x: p.x, y: p.y + 0.86, z: p.z };
  }

  // Scene switching in apartment mode keeps the shared world visible and only
  // changes the logical scene/focus/culling; isolated mode remains untouched.
  A.prototype.setScene = function (name) {
    if (this.apartmentMode) {
      if (name !== 'apartment' && name !== 'studio' && !roomDef(roomForScene(name))) return false;
      this.sceneName = name === 'apartment' ? 'living' : name;
      this.primaryRoom = roomForScene(this.sceneName);
      this._aptVisibility();
      this._aptApplyCamera(true);
      return true;
    }
    return origSetScene.apply(this, arguments);
  };

  A.prototype.setApartmentMode = function (on) {
    on = !!on;
    if (on === this.apartmentMode) return on;
    var L = layout();
    if (on && !L) { this.lastSceneError = 'apartmentLayoutMissing'; return false; }
    if (on) {
      this.apartmentMode = true;
      this.primaryRoom = roomForScene(this.sceneName);
      this.compRoom = this.compRoom || roomForScene(this.sceneName);
      this.compLogicalScene = this.compLogicalScene || sceneForRoom(this.compRoom);
      this.apartmentCameraMode = this.apartmentCameraMode || 'auto';
      this._aptCamPos = null; this._aptCamTarget = null;
      Object.keys(this.sceneGroups || {}).forEach(function (gid) {
        var g = this.sceneGroups[gid]; if (!g) return;
        var room = groupRoom(gid);
        if (room) {
          var rd = roomDef(room);
          g.position.set(Number(rd.offset && rd.offset.x) || 0, 0, Number(rd.offset && rd.offset.z) || 0);
          g.rotation.set(0, Number(rd.yaw) || 0, 0);
        } else { g.position.set(0, 0, 0); g.rotation.set(0, 0, 0); }
        g.visible = false;
      }, this);
      if (this._apartmentShell) this._apartmentShell.group.position.set(0, 0, 0);
      if (root.THREE) this.scene.background = new root.THREE.Color(0x0b1320);
      this._aptVisibility();
      this._aptApplyCamera(true);
      this.camera.far = Math.max(160, Number((L.camera && L.camera.overview && L.camera.overview.far) || 160));
      this.camera.updateProjectionMatrix();
    } else {
      this.apartmentMode = false;
      this.walkState = null; this.compWalkState = null;
      this._aptBlendPrimary = null; this._aptBlendCompanion = null;
      Object.keys(this.sceneGroups || {}).forEach(function (gid) {
        var g = this.sceneGroups[gid]; if (!g) return;
        g.position.set(0, 0, 0); g.rotation.set(0, 0, 0); g.visible = false;
      }, this);
      if (this._apartmentShell) this._apartmentShell.group.visible = false;
      this.camera.far = 30; this.camera.updateProjectionMatrix();
      if (this.scene.background) this.scene.background = null;
      if (this._aptLightsBase) this._aptRestoreLights();
      if (this.root) this.root.visible = true;
      if (this.companion && this.companion.root) this.companion.root.visible = true;
      origSetScene.call(this, this.sceneName);
    }
    return true;
  };

  A.prototype.setApartmentFocus = function (roomOrScene) {
    if (!roomDef(roomForScene(roomOrScene))) return false;
    var room = roomForScene(roomOrScene);
    this.apartmentFocusRoom = room;
    if (this.apartmentMode) { this._aptVisibility(); this._aptApplyCamera(true); }
    return true;
  };

  A.prototype.setApartmentActorRoom = function (actorKey, room, logicalScene) {
    if (actorKey === 'companion') {
      this.compRoom = room || 'living';
      this.compLogicalScene = logicalScene || sceneForRoom(this.compRoom);
    } else {
      this.primaryRoom = room || 'living';
    }
    if (this.apartmentMode) this._aptVisibility();
  };

  A.prototype.setApartmentCameraMode = function (mode) {
    var L = layout(); var allowed = ((L && L.camera && L.camera.modes) || []).map(function (m) { return m.id; });
    if (allowed.length && allowed.indexOf(mode) < 0) mode = 'auto';
    this.apartmentCameraMode = mode || 'auto';
    if (this.apartmentMode) { this._aptVisibility(); this._aptApplyCamera(true); }
    return this.apartmentCameraMode;
  };

  A.prototype._aptWalking = function (actorKey) {
    if (actorKey === 'companion') return !!(this.compWalkState && this.compWalkState.active);
    return !!(this.walkState && this.walkState.active);
  };

  A.prototype._aptVisibleRooms = function () {
    var mode = this.apartmentCameraMode || 'auto';
    var list = [];
    var add = function (r) { if (r && list.indexOf(r) < 0) list.push(r); };
    var primRoom = this.primaryRoom || roomForScene(this.sceneName);
    var compRoom = this.compRoom || roomForScene(this.sceneName);
    var shared = !!(this.duo && (this.duo.pairId || this._pairSync) && this.compAction);
    if (mode === 'overview') {
      (layout().room_order || []).forEach(add); add('hallway');
    } else if (mode === 'follow_companion') {
      add(compRoom); add('hallway');
    } else if (mode === 'fixed_room') {
      add(this.apartmentFocusRoom || primRoom); add('hallway');
    } else if (mode === 'follow_primary') {
      add(primRoom); add('hallway');
    } else { // auto
      if (shared) { add(primRoom); add(compRoom); add('hallway'); }
      else { add(primRoom); add('hallway'); if (this.compAction && compRoom === primRoom) add(compRoom); }
    }
    // Keep rooms visible while an actor is walking into/out of them (avoid pop-in).
    var ws = this.walkState, cws = this.compWalkState;
    if (ws && ws.active) { add(ws.fromRoom); add(ws.toRoom); add('hallway'); }
    if (cws && cws.active && (mode === 'follow_companion' || mode === 'overview' || mode === 'fixed_room')) { add(cws.fromRoom); add(cws.toRoom); add('hallway'); }
    return list;
  };

  A.prototype._aptVisibility = function () {
    if (!this.apartmentMode) return;
    var vis = this._aptVisibleRooms();
    var primRoom = this.primaryRoom || roomForScene(this.sceneName);
    var compRoom = this.compRoom || roomForScene(this.sceneName);
    var showShell = vis.indexOf('hallway') >= 0;
    var lowOverview = !!(this.apartmentCameraMode === 'overview' && this._propLow);
    if (this._apartmentShell) {
      this._apartmentShell.group.visible = showShell;
      if (this._apartmentShell.overviewPads) this._apartmentShell.overviewPads.visible = !!(showShell && lowOverview);
    }
    this._aptOverviewSimplified = lowOverview;
    Object.keys(this.sceneGroups || {}).forEach(function (gid) {
      var g = this.sceneGroups[gid]; if (!g || gid === 'apartment') return;
      var room = groupRoom(gid);
      var shown = false;
      if (!lowOverview && room && vis.indexOf(room) >= 0) {
        if (room === 'living') shown = (gid === 'living');
        else shown = true;
      }
      g.visible = shown;
    }, this);
    if (this.root) this.root.visible = !!(this.apartmentMode && vis.indexOf(primRoom) >= 0);
    if (this.companion && this.companion.root) {
      this.companion.root.visible = !!(this.apartmentMode && this.duo && this.duo.active && this.compAction !== undefined && vis.indexOf(compRoom) >= 0);
      if (this.duo && !this.duo.active && vis.indexOf(compRoom) >= 0) this.companion.root.visible = false;
    }
  };

  A.prototype._aptBlend = function (who, from, dur) {
    if (!from) return;
    var b = { fromX: from.x, fromY: from.y, fromZ: from.z, fromYaw: from.yaw, start: nowS(), dur: Math.max(0.05, dur || 0.45) };
    if (who === 'companion') this._aptBlendCompanion = b; else this._aptBlendPrimary = b;
  };
  function applyBlend(actor, b, now) {
    if (!actor || !actor.root || !b) return;
    var u = clamp((now - b.start) / b.dur, 0, 1), su = u * u * (3 - 2 * u);
    var p = actor.root.position;
    p.x = b.fromX + (p.x - b.fromX) * su;
    p.y = b.fromY + (p.y - b.fromY) * su;
    p.z = b.fromZ + (p.z - b.fromZ) * su;
    var dy = actor.root.rotation.y - b.fromYaw;
    while (dy > Math.PI) dy -= Math.PI * 2; while (dy < -Math.PI) dy += Math.PI * 2;
    actor.root.rotation.y = b.fromYaw + dy * su;
    actor.root.updateMatrixWorld(true);
    if (u >= 1) b.done = true;
  }

  A.prototype.apartmentStartWalk = function (actorKey, opts) {
    opts = opts || {};
    if (!this.apartmentMode) return false;
    var L = layout(), walkCfg = (L && L.walk) || {};
    var actor = actorKey === 'companion' ? this.companion : this;
    if (!actor || !actor.root) return false;
    var route = Array.isArray(opts.route) && opts.route.length ? opts.route.map(function (p) { return { x: Number(p[0] != null ? p[0] : p.x), z: Number(p[1] != null ? p[1] : p.z) }; }) : [];
    if (opts.target && typeof opts.target === 'object') {
      route.push({ x: Number(opts.target[0] != null ? opts.target[0] : opts.target.x), z: Number(opts.target[1] != null ? opts.target[1] : opts.target.z) });
    }
    var targetRoom = opts.toRoom || roomForScene(opts.scene || (actorKey === 'companion' ? this.compLogicalScene : this.sceneName));
    var fromRoom = actorKey === 'companion' ? (this.compRoom || targetRoom) : (this.primaryRoom || roomForScene(this.sceneName));
    var startX = actor.root.position.x, startZ = actor.root.position.z, startYaw = actor.root.rotation.y;
    if (!route.length) route = [{ x: startX, z: startZ }];
    var now = nowS();
    var curClip = actorKey === 'companion' ? (actor.currentClip || '') : (this.currentClip || '');
    var wasActive = actorKey === 'companion' ? !!(this.compAction && this.compAction.clip) : !!(this.director && this.director.action);
    var standS = opts.standUpS != null ? Math.max(0, Number(opts.standUpS)) : (wasActive ? Number(walkCfg.stand_up_s != null ? walkCfg.stand_up_s : 0.55) : 0);
    var ws = {
      actorKey: actorKey, active: true, route: route, idx: 0,
      x: startX, z: startZ, yaw: startYaw, fromX: startX, fromZ: startZ, fromYaw: startYaw,
      fromRoom: fromRoom, toRoom: targetRoom, targetScene: opts.scene || sceneForRoom(targetRoom),
      speed: Number(opts.speed || ((walkCfg.speed || (walkCfg.normal && walkCfg.normal.speed) || 0.811) * (Number(opts.rate || walkCfg.rate || (walkCfg.normal && walkCfg.normal.rate) || 1)))),
      rate: Number(opts.rate || walkCfg.rate || (walkCfg.normal && walkCfg.normal.rate) || 1),
      clip: opts.walkClip || (walkCfg.normal && walkCfg.normal.clip) || 'a2_bewegung_02',
      standClip: walkCfg.stand_clip || 'stand',
      turnRate: Number(walkCfg.turn_rate_rad_s || 4.2), epsilon: Number(walkCfg.arrive_epsilon || 0.06),
      phase: standS > 0.02 ? 'stand_up' : 'walk', phaseStart: now, phaseEnd: now + standS,
      start: now, clipStart: now, _force: true, onArrive: opts.onArrive || null,
      fromXBeforeBlend: startX, fromZBeforeBlend: startZ, fromYawBeforeBlend: startYaw,
      activityId: opts.activityId || '', room: fromRoom, walked: 0, lastT: now,
    };
    if (actorKey === 'companion') this.compWalkState = ws; else this.walkState = ws;
    // Actor's logical room for grounding changes to the destination only after arrival;
    // while walking, root world position is driven directly.
    this._aptVisibility();
    return true;
  };

  A.prototype.apartmentCancelWalk = function (actorKey) {
    if (actorKey === 'companion') this.compWalkState = null; else this.walkState = null;
  };

  A.prototype._aptStepWalks = function () {
    var now = nowS();
    var self = this;
    ['primary', 'companion'].forEach(function (key) {
      var ws = key === 'companion' ? self.compWalkState : self.walkState;
      if (!ws || !ws.active) return;
      var dt = Math.max(0.001, Math.min(0.12, now - (ws.lastT || now)));
      ws.lastT = now;
      if (ws.phase === 'stand_up') {
        if (now >= ws.phaseEnd) { ws.phase = 'walk'; ws.phaseStart = now; ws.clipStart = now; ws._force = true; }
        return;
      }
      var remain = ws.speed * dt;
      var guard = 0;
      while (remain > 1e-5 && ws.idx < ws.route.length && guard++ < 8) {
        var p = ws.route[ws.idx];
        var dx = p.x - ws.x, dz = p.z - ws.z;
        var d = Math.sqrt(dx * dx + dz * dz);
        if (d < 0.0001) { ws.idx++; continue; }
        var desired = Math.atan2(dx, dz);
        var dyaw = desired - ws.yaw;
        while (dyaw > Math.PI) dyaw -= Math.PI * 2; while (dyaw < -Math.PI) dyaw += Math.PI * 2;
        var maxTurn = ws.turnRate * dt;
        if (Math.abs(dyaw) > maxTurn) {
          ws.yaw += Math.sign(dyaw) * maxTurn;
          // turn in place slightly slower: do not full-speed slide while facing elsewhere
          remain *= 0.35;
        } else ws.yaw = desired;
        while (ws.yaw > Math.PI) ws.yaw -= Math.PI * 2; while (ws.yaw < -Math.PI) ws.yaw += Math.PI * 2;
        if (d <= remain + 0.0001) {
          ws.x = p.x; ws.z = p.z; ws.walked += d; remain -= d; ws.idx++;
        } else {
          ws.x += (dx / d) * remain; ws.z += (dz / d) * remain; ws.walked += remain; remain = 0;
        }
      }
      if (ws.idx >= ws.route.length || (ws.idx === ws.route.length - 1 && Math.hypot(ws.route[ws.idx].x - ws.x, ws.route[ws.idx].z - ws.z) <= ws.epsilon)) {
        var last = ws.route[ws.route.length - 1];
        ws.x = last.x; ws.z = last.z;
        ws.active = false; ws.phase = 'arrived';
        // Update logical room and blend from the final walking position to the activity anchor.
        if (key === 'companion') {
          self.compRoom = ws.toRoom; self.compLogicalScene = ws.targetScene;
        } else {
          self.primaryRoom = ws.toRoom;
        }
        var from = { x: ws.x, y: (self.root ? self.root.position.y : 0), z: ws.z, yaw: ws.yaw };
        if (key === 'companion' && self.companion && self.companion.root) from.y = self.companion.root.position.y;
        self._aptBlend(key, from, Number((layout().walk || {}).arrive_blend_s || 0.48));
        ws.arrivedAt = now;
        var cb = ws.onArrive;
        ws.onArrive = null;
        if (typeof cb === 'function') { try { cb(); } catch (e) {} }
      }
    });
  };

  A.prototype._aptOverrideWalk = function (actorKey) {
    var ws = actorKey === 'companion' ? this.compWalkState : this.walkState;
    var actor = actorKey === 'companion' ? this.companion : this;
    if (!ws || !ws.active || !actor || !actor.root) return false;
    actor.root.position.x = ws.x;
    actor.root.position.z = ws.z;
    actor.root.rotation.y = ws.yaw;
    actor.root.updateMatrixWorld(true);
    if (actor._lastBounds) {
      var w = Math.max(0.45, actor._lastBounds.maxX - actor._lastBounds.minX);
      var d = Math.max(0.45, actor._lastBounds.maxZ - actor._lastBounds.minZ);
      actor._lastBounds = { minX: ws.x - w / 2, maxX: ws.x + w / 2, minY: actor._lastBounds.minY,
        maxY: actor._lastBounds.maxY, minZ: ws.z - d / 2, maxZ: ws.z + d / 2 };
    }
    return true;
  };

  // --- prototype wrappers -------------------------------------------------
  A.prototype._play = function (name, time, dt, forceRestart) {
    if (this.apartmentMode && this.walkState && this.walkState.active) {
      var ws = this.walkState;
      var clip = ws.phase === 'stand_up' ? ws.standClip : ws.clip;
      var t = Math.max(0, nowS() - (ws.phase === 'stand_up' ? ws.phaseStart : ws.clipStart));
      var fr = !!ws._force; ws._force = false;
      if (!this.clipMap || !this.clipMap[clip]) clip = 'stand';
      var ret = origPlay.call(this, clip, t, dt, fr || forceRestart);
      if (this.action) this.action.timeScale = ws.phase === 'walk' ? (Number(ws.rate) || 1) : 1;
      return ret;
    }
    var out = origPlay.apply(this, arguments);
    if (this.apartmentMode && this.action && this.action.timeScale !== 1) this.action.timeScale = 1;
    return out;
  };

  A.prototype._playCompanion = function (name, time, forceRestart) {
    if (this.apartmentMode && this.compWalkState && this.compWalkState.active) {
      var ws = this.compWalkState;
      var clip = ws.phase === 'stand_up' ? ws.standClip : ws.clip;
      var t = Math.max(0, nowS() - (ws.phase === 'stand_up' ? ws.phaseStart : ws.clipStart));
      var fr = !!ws._force; ws._force = false;
      var comp = this.companion;
      if (comp && comp.clipMap && !comp.clipMap[clip]) clip = 'stand';
      var ret = origPlayComp.call(this, clip, t, forceRestart || fr);
      if (comp && comp.action) comp.action.timeScale = ws.phase === 'walk' ? (Number(ws.rate) || 1) : 1;
      return ret;
    }
    var out = origPlayComp.apply(this, arguments);
    if (this.apartmentMode && this.companion && this.companion.action && this.companion.action.timeScale !== 1) this.companion.action.timeScale = 1;
    return out;
  };

  A.prototype._groundPose = function () {
    if (!this.apartmentMode) return origGround.call(this);
    this._aptStepWalks();
    origGround.call(this);
    placeAllRoomGroups(this);
    var room = this.primaryRoom || roomForScene(this.sceneName);
    transformActor(this, room);
    this._aptOverrideWalk('primary');
    var now = nowS();
    if (this._aptBlendPrimary) { applyBlend(this, this._aptBlendPrimary, now); if (this._aptBlendPrimary.done) this._aptBlendPrimary = null; }
    this._aptVisibility();
    this._aptApplyCamera(false);
  };

  A.prototype._groundCompanionPose = function (comp, clip) {
    if (!this.apartmentMode) return origGroundComp.call(this, comp, clip);
    var saved = this.sceneName;
    var croom = this.compRoom || roomForScene(saved);
    var cscene = this.compLogicalScene || sceneForRoom(croom);
    this.sceneName = cscene;
    try { origGroundComp.call(this, comp, clip); } finally { this.sceneName = saved; }
    placeAllRoomGroups(this);
    transformActor(comp, croom);
    // Independent companion: avoid sharing the exact same anchor with the primary
    // when both are in the same room and no synchronized pair is active.
    if (!(this.duo && this.duo.pairId) && !(this.compAction && this.compAction.pairId) && this.root && comp.root) {
      var primRoom = this.primaryRoom || roomForScene(this.sceneName);
      if (primRoom === croom) {
        var dxs = comp.root.position.x - this.root.position.x, dzs = comp.root.position.z - this.root.position.z;
        var dist = Math.hypot(dxs, dzs);
        if (dist < 0.72) {
          var rth = Number(roomDef(croom).yaw) || 0;
          var lx = 0.72, lz = 0.32;
          var wx = lx * Math.cos(rth) + lz * Math.sin(rth);
          var wz = -lx * Math.sin(rth) + lz * Math.cos(rth);
          var push = 0.72 - dist;
          comp.root.position.x += wx * push; comp.root.position.z += wz * push;
          comp.root.updateMatrixWorld(true);
          if (comp._lastBounds) { comp._lastBounds.minX += wx * push; comp._lastBounds.maxX += wx * push; comp._lastBounds.minZ += wz * push; comp._lastBounds.maxZ += wz * push; }
        }
      }
    }
    this._aptOverrideWalk('companion');
    var now = nowS();
    if (this._aptBlendCompanion) { applyBlend(this, this._aptBlendCompanion, now); if (this._aptBlendCompanion.done) this._aptBlendCompanion = null; }
  };

  A.prototype._duoOffsets = function (placement, scene, poseA, poseB, gaze, tuning) {
    if (this.apartmentMode) {
      var sameRoom = (this.primaryRoom || roomForScene(this.sceneName)) === (this.compRoom || roomForScene(this.sceneName));
      var isPair = !!(this.duo && this.duo.pairId) || !!(this.compAction && this.compAction.pairId);
      var room = this.primaryRoom || roomForScene(this.sceneName);
      if (sameRoom && isPair && (room === 'living' || room === 'bedroom')) return origDuoOffsets.apply(this, arguments);
      return { a: { x: 0, z: 0, yaw: 0 }, b: { x: 0, z: 0, yaw: 0 } };
    }
    return origDuoOffsets.apply(this, arguments);
  };
  A.prototype._stepCompanion = function (now, dt) {
    origStepComp.apply(this, arguments);
    if (this.apartmentMode && this.root && this._duoA && this.duo && this.duo.active && this.compAction) {
      var room = this.primaryRoom || roomForScene(this.sceneName);
      var th = Number(roomDef(room).yaw) || 0;
      if (Math.abs(th) > 0.01) {
        var dx = Number(this._duoA.x) || 0, dz = Number(this._duoA.z) || 0;
        var c = Math.cos(th), s = Math.sin(th);
        var rx = dx * c + dz * s, rz = -dx * s + dz * c;
        this.root.position.x += rx - dx; this.root.position.z += rz - dz;
        this.root.updateMatrixWorld(true);
        if (this._lastBounds) { this._lastBounds.minX += rx - dx; this._lastBounds.maxX += rx - dx; this._lastBounds.minZ += rz - dz; this._lastBounds.maxZ += rz - dz; }
      }
    }
  };
  A.prototype._duoCamera = function () {
    if (!this.apartmentMode) return origDuoCamera.apply(this, arguments);
    this._aptVisibility();
    this._aptApplyCamera(true);
  };
  A.prototype._idleCompanionClip = function () {
    if (this.apartmentMode) {
      var map = this.companion && this.companion.clipMap ? this.companion.clipMap : {};
      var want = this.compLogicalScene === 'sofa' ? 'seated' : (this.compLogicalScene === 'fitness' ? 'stretch' : 'stand');
      if (map[want]) return want;
      if (map.stand) return 'stand';
    }
    return origIdleComp.apply(this, arguments);
  };
  A.prototype._updateActorProp = function (actorKey, clip, activityId, ctx) {
    if (this.apartmentMode && this._aptWalking(actorKey)) { this._hideActorProp(actorKey); return; }
    return origUpdateProp.apply(this, arguments);
  };
  A.prototype._autoStep = function (clock, phase) {
    if (this.apartmentMode && (this._aptWalking('primary') || this._aptWalking('companion'))) return;
    return origAutoStep.apply(this, arguments);
  };
  A.prototype._bathCompanionSpot = function () {
    if (this.apartmentMode && this.companion && this.compRoom === 'bathroom') {
      // Safe forward-right spot in the compact bathroom when the companion is there independently.
      return { x: 0.42, z: 0.86, yaw: -0.16 };
    }
    return origBathSpot.apply(this, arguments);
  };

  // --- camera -------------------------------------------------------------
  A.prototype._aptRoomAtWorld = function (x, z) {
    var L = layout(); if (!L) return '';
    var regs = L.walkable || [];
    // Prefer room rectangles over hallway at shared boundaries.
    for (var i = 0; i < regs.length; i++) {
      var r = regs[i]; if (r.label === 'hallway') continue;
      if (x >= r.x0 && x <= r.x1 && z >= r.z0 && z <= r.z1) return r.label;
    }
    for (var j = 0; j < regs.length; j++) {
      var h = regs[j];
      if (x >= h.x0 && x <= h.x1 && z >= h.z0 && z <= h.z1) return h.label === 'hallway' ? 'hallway' : h.label;
    }
    return '';
  };
  A.prototype._aptDesiredCamera = function () {
    var self = this;
    var L = layout(), cam = (L && L.camera) || {};
    var mode = this.apartmentCameraMode || 'auto';
    var aspect = (this.camera && this.camera.aspect) || 0.75;
    var fov = 34, far = 160;
    var primRoom = this.primaryRoom || roomForScene(this.sceneName);
    var compRoom = this.compRoom || roomForScene(this.sceneName);
    var pa = pointOfActor(this), ca = pointOfActor(this.companion);
    var shared = !!(this.duo && (this.duo.pairId || this._pairSync) && this.compAction);
    if (mode === 'auto' && shared) mode = 'auto_shared';
    if (mode === 'auto') mode = 'follow_primary';
    var pos = { x: 0, y: 2, z: 5 }, tgt = { x: 0, y: 0.9, z: 2 };
    function roomRect(room) {
      var reg = null;
      (L.walkable || []).forEach(function (r) { if (r.label === room) reg = r; });
      return reg;
    }
    function roomHasFullOpening(room) {
      var reg = roomRect(room); if (!reg) return false;
      var door = null;
      (L.doors || []).forEach(function (d) { if (d.room === room) door = d; });
      return !!(door && door.opening && (door.opening[1] - door.opening[0]) >= (reg.x1 - reg.x0) * 0.95);
    }
    function clampCamera(p, room, margin) {
      var reg = roomRect(room); if (!reg) return p;
      // Rooms whose hallway opening spans the whole room width (sauna, fitness)
      // are designed to be viewed from the hallway; clamping there would put the
      // camera into a tiny box right behind the avatar.
      if (roomHasFullOpening(room)) return p;
      var m = margin != null ? margin : 0.18;
      p.x = Math.max(reg.x0 + m, Math.min(reg.x1 - m, p.x));
      p.z = Math.max(reg.z0 + m, Math.min(reg.z1 - m, p.z));
      return p;
    }
    function fixedRoomHasFullDoor(room) { return roomHasFullOpening(room); }
    function follow(actorP, room) {
      var actual = self._aptRoomAtWorld(actorP.x, actorP.z);
      if (actual === 'hallway') {
        // Walking through the corridor: follow along the corridor axis inside the hall walls.
        var hc = (L.corridor || {}), hx0 = (hc.x0 != null ? hc.x0 : -15.5) + 0.55, hx1 = (hc.x1 != null ? hc.x1 : 10.1) - 0.55;
        var camXh = Math.max(hx0, Math.min(hx1, actorP.x + 2.45));
        var camZh = Math.max((hc.z0 != null ? hc.z0 : 4.4) + 0.55, Math.min((hc.z1 != null ? hc.z1 : 6.2) - 0.55, actorP.z + 0.14));
        return { pos: { x: camXh, y: 2.38, z: camZh }, tgt: { x: actorP.x, y: 0.94, z: actorP.z } };
      }
      if (actual) room = actual;
      var rd = roomDef(room), rc = rd.camera || {};
      var th = Number(rd.yaw) || 0;
      var yaw = Number(rc.followYaw != null ? rc.followYaw : 0.08);
      var dist = Number(rc.followDist != null ? rc.followDist : 3.1);
      var elev = Number(rc.followElev != null ? rc.followElev : 0.22);
      var ty = Number(rc.followTargetY != null ? rc.followTargetY : 0.86);
      // lower target for clearly lying clips
      var curClip = actorP === pa ? (self.currentClip || '') : ((self.companion && self.companion.currentClip) || '');
      if (/^(reclined|a2lie_|a2sit_.*lie|w70_lounge)/.test(curClip)) ty = Math.min(ty, 0.62);
      var dx0 = Math.sin(yaw) * dist * Math.cos(elev), dz0 = Math.cos(yaw) * dist * Math.cos(elev);
      var c = Math.cos(th), s = Math.sin(th);
      var dx = dx0 * c + dz0 * s, dz = -dx0 * s + dz0 * c;
      var camY = ty + 0.34 + Math.sin(elev) * dist * 0.72;
      var posX = actorP.x + dx, posZ = actorP.z + dz;
      // Keep the follow camera inside the actor's room: the shared room modules
      // face the hallway with different yaw values, so an unclamped offset can
      // place the camera behind the corridor wall (dark/occluded frames).
      var clamped = clampCamera({ x: posX, y: camY, z: posZ }, room, 0.18);
      return { pos: clamped, tgt: { x: actorP.x, y: ty, z: actorP.z } };
    }
    if (mode === 'overview') {
      var ov = cam.overview || { pos: [-2.8, 34, 34], target: [-2.8, 0.4, 7.2] };
      var q0 = { x: ov.pos[0], y: ov.pos[1], z: ov.pos[2] }, t0 = { x: ov.target[0], y: ov.target[1], z: ov.target[2] };
      // Fit the 27.5 m apartment width into the current aspect while keeping direction.
      var dirx = q0.x - t0.x, diry = q0.y - t0.y, dirz = q0.z - t0.z;
      var baseDist = Math.sqrt(dirx * dirx + diry * diry + dirz * dirz) || 1;
      var hfov = 2 * Math.atan(Math.tan((45 * Math.PI / 180) / 2) * aspect);
      var needDist = Math.max(27.2 / (2 * Math.tan(hfov / 2)), 12.5 / (2 * Math.tan((45 * Math.PI / 180) / 2))) * 1.05;
      var k = Math.max(1, needDist / baseDist);
      pos = { x: t0.x + dirx * k, y: t0.y + diry * k, z: t0.z + dirz * k };
      tgt = t0; fov = 45; far = Math.max(160, needDist * 2.2);
    } else if (mode === 'fixed_room') {
      var fr = this.apartmentFocusRoom || primRoom;
      var rdF = roomDef(fr);
      var reg = null;
      (L.walkable || []).forEach(function (r) { if (r.label === fr) reg = r; });
      var x0w, x1w, z0w, z1w;
      if (reg) { x0w = reg.x0; x1w = reg.x1; z0w = reg.z0; z1w = reg.z1; }
      else {
        var bl = rdF.bounds_local || { x0: -2, x1: 2, z0: -2, z1: 2 };
        var q1 = localToWorld(fr, bl.x0, bl.z0, 0), q2 = localToWorld(fr, bl.x1, bl.z1, 0);
        x0w = Math.min(q1.x, q2.x); x1w = Math.max(q1.x, q2.x); z0w = Math.min(q1.z, q2.z); z1w = Math.max(q1.z, q2.z);
      }
      var cxw = (x0w + x1w) / 2, czw = (z0w + z1w) / 2, ww = Math.max(1.5, x1w - x0w), dd = Math.max(1.5, z1w - z0w);
      var fcam = rdF.camera || {};
      if (fixedRoomHasFullDoor(fr) && fcam.pos && fcam.target) {
        // Sauna/fitness have roofs or large door signs that block a steep top-down
        // view; use their front hallway view instead of the fitted overhead camera.
        pos = { x: Number(fcam.pos[0]), y: Number(fcam.pos[1]), z: Number(fcam.pos[2]) };
        tgt = { x: Number(fcam.target[0]), y: Number(fcam.target[1]), z: Number(fcam.target[2]) };
        fov = 45; far = 120;
      } else {
        fov = 45;
        var vfovF = fov * Math.PI / 180, hfovF = 2 * Math.atan(Math.tan(vfovF / 2) * aspect);
        var distF = Math.max((ww * 1.12) / (2 * Math.tan(hfovF / 2)), (dd * 1.12) / (2 * Math.tan(vfovF / 2))) + 0.6;
        var elevF = 1.08, thF = Number(rdF.yaw) || 0;
        var horizF = Math.cos(elevF) * distF;
        var oxF = 0 * Math.cos(thF) + horizF * Math.sin(thF);
        var ozF = -0 * Math.sin(thF) + horizF * Math.cos(thF);
        var tyF = 0.72;
        pos = { x: cxw + oxF, y: tyF + Math.sin(elevF) * distF, z: czw + ozF };
        tgt = { x: cxw, y: tyF, z: czw };
      }
    } else if (mode === 'follow_companion') {
      var f2 = follow(ca, compRoom); pos = f2.pos; tgt = f2.tgt;
    } else if (mode === 'auto_shared') {
      var cx = (pa.x + ca.x) / 2, cz = (pa.z + ca.z) / 2, cy = Math.min(pa.y, ca.y) * 0.72;
      var sep = Math.max(Math.abs(pa.x - ca.x), Math.abs(pa.z - ca.z));
      var rds = roomDef(primRoom), rcs = rds.camera || {};
      var ths = Number(rds.yaw) || 0, yaws = Number(rcs.followYaw != null ? rcs.followYaw : 0.08);
      var distS = Math.max(Number(rcs.followDist || 3.1) + .45, sep * 1.55 + 2.25, 2.5 / Math.max(0.35, aspect) * 0.55);
      var elevS = Number(rcs.followElev || 0.24);
      var dxs0 = Math.sin(yaws) * distS * Math.cos(elevS), dzs0 = Math.cos(yaws) * distS * Math.cos(elevS);
      var cs = Math.cos(ths), ss = Math.sin(ths);
      pos = clampCamera({ x: cx + dxs0 * cs + dzs0 * ss, y: 0.82 + 0.34 + Math.sin(elevS) * distS * 0.72, z: cz - dxs0 * ss + dzs0 * cs }, primRoom, 0.22);
      tgt = { x: cx, y: Math.min(0.80, cy), z: cz };
      fov = 34;
    } else {
      var f1 = follow(pa, primRoom); pos = f1.pos; tgt = f1.tgt;
    }
    return { pos: pos, target: tgt, fov: fov, far: far, mode: mode };
  };

  A.prototype._aptApplyCamera = function (force) {
    if (!this.apartmentMode || !this.camera) return;
    var want = this._aptDesiredCamera();
    var now = nowS();
    var dt = this._aptCamLastT ? clamp(now - this._aptCamLastT, 0.001, 0.12) : 0.016;
    this._aptCamLastT = now;
    var smooth = Number((layout().camera || {}).smoothing || 3.6);
    if (!this._aptCamPos || this._aptCamPos.x == null) {
      this._aptCamPos = { x: want.pos.x, y: want.pos.y, z: want.pos.z };
      this._aptCamTarget = { x: want.target.x, y: want.target.y, z: want.target.z };
      this._aptFov = want.fov;
    } else {
      var k = 1 - Math.exp(-dt * smooth);
      this._aptCamPos.x += (want.pos.x - this._aptCamPos.x) * k;
      this._aptCamPos.y += (want.pos.y - this._aptCamPos.y) * k;
      this._aptCamPos.z += (want.pos.z - this._aptCamPos.z) * k;
      this._aptCamTarget.x += (want.target.x - this._aptCamTarget.x) * k;
      this._aptCamTarget.y += (want.target.y - this._aptCamTarget.y) * k;
      this._aptCamTarget.z += (want.target.z - this._aptCamTarget.z) * k;
      this._aptFov += (want.fov - this._aptFov) * k;
    }
    this._aptCameraModeEffective = want.mode;
    this._aptCameraFar = want.far;
    if (this.camera.far !== Math.max(30, want.far)) { this.camera.far = Math.max(30, want.far); }
    if (Math.abs(this.camera.fov - this._aptFov) > 0.02) this.camera.fov = this._aptFov;
    this.camera.position.set(this._aptCamPos.x, this._aptCamPos.y, this._aptCamPos.z);
    this.camera.lookAt(this._aptCamTarget.x, this._aptCamTarget.y, this._aptCamTarget.z);
    if (this._camMinDist != null) { this._camDist = Math.hypot(this._aptCamPos.x - this._aptCamTarget.x, this._aptCamPos.z - this._aptCamTarget.z); }
    this.camera.updateProjectionMatrix();
  };

  // Keep _frame from overriding the apartment camera on resize/events.
  A.prototype._frame = function () {
    if (this.apartmentMode) { this._aptApplyCamera(true); return; }
    return origFrame.apply(this, arguments);
  };

  // --- day/night lighting ------------------------------------------------
  A.prototype._aptLights = function () {
    if (this._aptLightsBase) return this._aptLightsBase;
    var dirs = [], pointBase = [];
    (this.scene ? this.scene.children : []).forEach(function (o) {
      if (o.isDirectionalLight) dirs.push({ light: o, intensity: o.intensity, color: o.color ? o.color.getHex() : 0xffffff });
    });
    var base = {
      ambient: { intensity: this.ambient ? this.ambient.intensity : 0.72, sky: this.ambient && this.ambient.color ? this.ambient.color.getHex() : 0xfff7ef, ground: this.ambient && this.ambient.groundColor ? this.ambient.groundColor.getHex() : 0x2a2f38 },
      dirs: dirs,
      exposure: this.renderer && this.renderer.toneMappingExposure != null ? this.renderer.toneMappingExposure : 1.04,
    };
    this._aptLightsBase = base;
    return base;
  };

  A.prototype.setApartmentDayLight = function (hour, occupiedRooms, phaseOverride) {
    if (!this.apartmentMode) return null;
    var L = layout(), lightCfg = (L && L.lighting) || {};
    var phases = lightCfg.phases || {};
    var h = ((Number(hour) % 24) + 24) % 24;
    var phaseId = phaseOverride || (h >= 21 || h < 6 ? 'night' : h < 10 ? 'morning' : h < 17 ? 'day' : 'evening');
    var p = phases[phaseId] || phases.day || { ambient: .8, key: 1, fill: .5, rim: .4, bg: '#c8d9e6', exposure: 1.04 };
    var T = root.THREE;
    var base = this._aptLights();
    if (!this._aptColorScratch) this._aptColorScratch = { bg: new T.Color(), key: new T.Color() };
    if (this.scene.background && this.scene.background.isColor) this.scene.background.set(p.bg || '#c8d9e6');
    if (this.ambient) {
      this.ambient.intensity = Number(p.ambient) || .7;
      this.ambient.color.set(p.keyColor || '#fff7ef');
      this.ambient.groundColor.set(phaseId === 'night' ? 0x0c111b : (phaseId === 'evening' ? 0x3b2b2a : 0x2a2f38));
    }
    var dirs = (base && base.dirs) || [];
    var scales = [Number(p.key) || .8, Number(p.fill) || .45, Number(p.rim) || .38, Number(p.rim) || .38];
    dirs.forEach(function (d, i) {
      if (i === 0) { d.light.intensity = d.intensity * scales[0] / Math.max(.01, (base.dirs[0] && base.dirs[0].intensity) || 1) * (base.dirs[0] ? base.dirs[0].intensity : 1); d.light.intensity = Number(p.key) || .8; d.light.color.set(p.keyColor || '#ffffff'); }
      else if (i === 1) { d.light.intensity = Number(p.fill) || .45; d.light.color.set(phaseId === 'night' ? 0x3f4f74 : 0xdbe9ff); }
      else { d.light.intensity = Number(p.rim) || .38; d.light.color.set(phaseId === 'night' ? 0x33415e : 0xffffff); }
    });
    if (this.renderer) this.renderer.toneMappingExposure = Number(p.exposure) || 1.04;
    // dynamic room lamps: warm in evening/night, low in daytime, higher in occupied rooms
    var shell = this._apartmentShell, roomLights = (shell && shell.roomLights) || {};
    var occ = Array.isArray(occupiedRooms) ? occupiedRooms.slice() : [];
    if (this.primaryRoom) occ.push(this.primaryRoom);
    if (this.compRoom && this.duo && this.duo.active) occ.push(this.compRoom);
    var night = phaseId === 'night', eve = phaseId === 'evening', morn = phaseId === 'morning';
    Object.keys(roomLights).forEach(function (rid) {
      var on = rid === 'hallway' || occ.indexOf(rid) >= 0;
      var baseI = rid === 'hallway' ? (night ? .65 : eve ? .8 : morn ? .35 : .18) : (night ? .55 : eve ? .72 : morn ? .22 : .12);
      if (on) baseI *= (phaseId === 'night' ? 1.15 : 1.0);
      roomLights[rid].intensity = baseI;
    });
    this._aptDayPhase = phaseId;
    return { phase: phaseId, hour: h, ambient: this.ambient ? this.ambient.intensity : 0, roomLights: Object.keys(roomLights).length };
  };

  A.prototype._aptRestoreLights = function () {
    var base = this._aptLightsBase;
    if (!base) return;
    if (this.ambient) { this.ambient.intensity = base.ambient.intensity; this.ambient.color.setHex(base.ambient.sky); this.ambient.groundColor.setHex(base.ambient.ground); }
    (base.dirs || []).forEach(function (d) { d.light.intensity = d.intensity; d.light.color.setHex(d.color); });
    if (this.renderer) this.renderer.toneMappingExposure = base.exposure;
    this.scene.background = null;
    if (this._apartmentShell && this._apartmentShell.roomLights) {
      var rl = this._apartmentShell.roomLights; Object.keys(rl).forEach(function (k) { rl[k].intensity = 0; });
    }
  };

  A.prototype.getApartmentMetrics = function () {
    if (!this.apartmentMode) return { active: false };
    var vis = this._aptVisibleRooms();
    var ws = this.walkState, cws = this.compWalkState;
    var p = this.root ? this.root.position : null, c = this.companion && this.companion.root ? this.companion.root.position : null;
    return {
      active: true, version: (layout() && layout().version) || 'v71',
      primaryRoom: this.primaryRoom || roomForScene(this.sceneName), companionRoom: this.compRoom || '',
      primaryScene: this.sceneName, companionScene: this.compLogicalScene || '',
      cameraMode: this.apartmentCameraMode || 'auto', cameraModeEffective: this._aptCameraModeEffective || '',
      cameraPos: this.camera ? [Math.round(this.camera.position.x * 100) / 100, Math.round(this.camera.position.y * 100) / 100, Math.round(this.camera.position.z * 100) / 100] : null,
      cameraFov: this.camera ? Math.round(this.camera.fov * 10) / 10 : 0,
      visibleRooms: vis, visibleGroups: Object.keys(this.sceneGroups || {}).filter(function (id) { return this.sceneGroups[id] && this.sceneGroups[id].visible; }, this),
      shellVisible: !!(this._apartmentShell && this._apartmentShell.group.visible),
      primaryVisible: !!(this.root && this.root.visible), companionVisible: !!(this.companion && this.companion.root && this.companion.root.visible),
      primaryPos: p ? [Math.round(p.x * 1000) / 1000, Math.round(p.y * 1000) / 1000, Math.round(p.z * 1000) / 1000] : null,
      companionPos: c ? [Math.round(c.x * 1000) / 1000, Math.round(c.y * 1000) / 1000, Math.round(c.z * 1000) / 1000] : null,
      walking: !!(ws && ws.active), companionWalking: !!(cws && cws.active),
      walkPhase: ws ? ws.phase : '', companionWalkPhase: cws ? cws.phase : '',
      walkClip: ws ? ws.clip : '', companionWalkClip: cws ? cws.clip : '',
      primaryRoomLogical: this.primaryRoom, dayPhase: this._aptDayPhase || '',
      overviewSimplified: !!this._aptOverviewSimplified,
      calls: (this.renderer && this.renderer.info && this.renderer.info.render) ? this.renderer.info.render.calls : null,
      triangles: (this.renderer && this.renderer.info && this.renderer.info.render) ? this.renderer.info.render.triangles : null,
    };
  };
})(typeof window !== 'undefined' ? window : globalThis);
