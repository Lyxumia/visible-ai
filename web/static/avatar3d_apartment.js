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
  function worldToLocalPoint(room, wx, wz) {
    var rd = roomDef(room), th = Number(rd.yaw) || 0;
    var dx = (Number(wx) || 0) - (Number((rd.offset || {}).x) || 0);
    var dz = (Number(wz) || 0) - (Number((rd.offset || {}).z) || 0);
    var c = Math.cos(th), s = Math.sin(th);
    return { x: dx * c - dz * s, z: dx * s + dz * c };
  }
  function defaultAnchor(room) {
    var t = (roomDef(room) || {}).default_target_local || { x: 0, z: 0 };
    return { x: Number(t.x) || 0, z: Number(t.z) || 0 };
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
      var newPrimaryRoom = roomForScene(this.sceneName);
      if (this.primaryRoom && this.primaryRoom !== newPrimaryRoom) {
        if (!this._aptAnchors) this._aptAnchors = {};
        if (!this._aptScanLocal && !this._aptWalking('primary')) this._aptAnchors.primary = defaultAnchor(newPrimaryRoom);
      }
      this.primaryRoom = newPrimaryRoom;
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
      this._aptAnchors = {
        primary: this._aptAnchors && this._aptAnchors.primary ? this._aptAnchors.primary : defaultAnchor(this.primaryRoom),
        companion: this._aptAnchors && this._aptAnchors.companion ? this._aptAnchors.companion : defaultAnchor(this.compRoom)
      };
      this.apartmentCameraMode = this.apartmentCameraMode || 'auto';
      this.presentationMode = !!this.presentationMode;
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
    var key = actorKey === 'companion' ? 'companion' : 'primary';
    var prevRoom = actorKey === 'companion' ? this.compRoom : this.primaryRoom;
    if (!this._aptAnchors) this._aptAnchors = {};
    if (actorKey === 'companion') {
      this.compRoom = room || 'living';
      this.compLogicalScene = logicalScene || sceneForRoom(this.compRoom);
    } else {
      this.primaryRoom = room || 'living';
    }
    var newRoom = actorKey === 'companion' ? this.compRoom : this.primaryRoom;
    // A room change without an explicit walk (restored state, direct switch)
    // uses the room's safe default standing anchor instead of local (0,0)
    // (which lies inside the bathtub, desk chair or bed for several rooms).
    if (prevRoom !== newRoom || !this._aptAnchors[key]) this._aptAnchors[key] = defaultAnchor(newRoom);
    if (this.apartmentMode) this._aptVisibility();
  };

  A.prototype.setPresentationMode = function (on) {
    this.presentationMode = !!on;
    if (this.apartmentMode) {
      this._aptVisibility();
      if (on) { this._aptCamPos = null; this._aptCamTarget = null; }
      this._aptApplyCamera(!!on);
    }
    return this.presentationMode;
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
    if (this.presentationMode) {
      // MATEO VIEW: only the primary avatar's room (with its furniture and props) is presented.
      add(primRoom);
      return list;
    }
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
      this.companion.root.visible = !!(this.apartmentMode && !this.presentationMode && this.duo && this.duo.active && this.compAction !== undefined && vis.indexOf(compRoom) >= 0);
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
    var endPt = route.length ? route[route.length - 1] : { x: startX, z: startZ };
    var endLocal = worldToLocalPoint(targetRoom, endPt.x, endPt.z);
    if (!this._aptAnchors) this._aptAnchors = {};
    this._aptAnchors[actorKey === 'companion' ? 'companion' : 'primary'] = { x: endLocal.x, z: endLocal.z };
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
    if (this._aptScanLocal) {
      // Verification scan: keep the actor in local room coordinates so the
      // sofa/bed penetration boxes can be evaluated exactly.
      origGround.call(this);
      return;
    }
    this._aptStepWalks();
    var room = this.primaryRoom || roomForScene(this.sceneName);
    // origGround works in local room coordinates.  Reset the local yaw each
    // frame before grounding: standing clips never overwrite it, so a walked
    // direction or the room yaw would otherwise stick or accumulate.  Animated
    // furniture, bath and scene anchors set their own local yaw in origGround.
    if (this.root) {
      this.root.rotation.y = 0;
      this.root.updateMatrixWorld(true);
    }
    origGround.call(this);
    if (this.root && !this._homeActive && !this._bathAnchorCurrent && !this._sceneAnchorCurrent && !this._aptWalking('primary')
        && this._aptAnchors && this._aptAnchors.primary) {
      var aptA = this._aptAnchors.primary;
      this.root.position.x += aptA.x; this.root.position.z += aptA.z;
      if (this._lastBounds) {
        this._lastBounds.minX += aptA.x; this._lastBounds.maxX += aptA.x;
        this._lastBounds.minZ += aptA.z; this._lastBounds.maxZ += aptA.z;
      }
      this.root.updateMatrixWorld(true);
    }
    placeAllRoomGroups(this);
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
    if (this._aptScanLocal) {
      this.sceneName = cscene;
      try { origGroundComp.call(this, comp, clip); } finally { this.sceneName = saved; }
      return;
    }
    if (comp && comp.root) {
      comp.root.rotation.y = 0;
      comp.root.updateMatrixWorld(true);
    }
    this.sceneName = cscene;
    try { origGroundComp.call(this, comp, clip); } finally { this.sceneName = saved; }
    // Independent floor/standing companion in living/fitness uses the walked
    // local anchor. Furniture rooms (sofa/bed) and bath anchors keep their
    // dedicated contact placements.
    var compFree = croom !== 'bathroom' && croom !== 'bedroom' && cscene !== 'sofa' && cscene !== 'bedroom'
      && !this._sceneAnchorCurrentComp && this._aptAnchors && this._aptAnchors.companion;
    if (compFree && comp && comp.root) {
      var aptC = this._aptAnchors.companion;
      var oldCX = comp.root.position.x, oldCZ = comp.root.position.z;
      comp.root.position.x = aptC.x + ((this._duoB && this._duoB.x) || 0);
      comp.root.position.z = aptC.z + ((this._duoB && this._duoB.z) || 0);
      var shiftCX = comp.root.position.x - oldCX, shiftCZ = comp.root.position.z - oldCZ;
      if (comp._lastBounds) {
        comp._lastBounds.minX += shiftCX; comp._lastBounds.maxX += shiftCX;
        comp._lastBounds.minZ += shiftCZ; comp._lastBounds.maxZ += shiftCZ;
      }
      comp.root.rotation.y = (this._duoB && this._duoB.yaw) || 0;
      comp.root.updateMatrixWorld(true);
    }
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
    if (!this.apartmentMode) { origStepComp.apply(this, arguments); return; }
    var prePos = this.root ? { x: this.root.position.x, y: this.root.position.y, z: this.root.position.z } : null;
    var preRot = this.root ? this.root.rotation.y : 0;
    var pairActive = !!(this.duo && (this.duo.pairId || this._pairSync) && this.compAction && this.root);
    origStepComp.apply(this, arguments);
    if (!this.root) return;
    var room = this.primaryRoom || roomForScene(this.sceneName);
    var th = Number(roomDef(room).yaw) || 0;
    if (!pairActive) {
      // _stepCompanion also runs when the companion is merely present.  Its
      // legacy duo code resets the primary root yaw/position in that case;
      // restore the apartment world transform after the companion update.
      if (prePos) this.root.position.set(prePos.x, prePos.y, prePos.z);
      this.root.rotation.y = preRot;
      this.root.updateMatrixWorld(true);
      return;
    }
    if (this._duoA && this.compAction) {
      var dx = Number(this._duoA.x) || 0, dz = Number(this._duoA.z) || 0;
      var c = Math.cos(th), s = Math.sin(th);
      var rx = dx * c + dz * s, rz = -dx * s + dz * c;
      this.root.position.x += rx - dx; this.root.position.z += rz - dz;
      // Legacy _stepCompanion overwrote the local yaw with the duo offset;
      // keep the room's world yaw and add the pair-facing yaw once.
      this.root.rotation.y = preRot + (Number(this._duoA.yaw) || 0);
      this.root.updateMatrixWorld(true);
      if (this._lastBounds) { this._lastBounds.minX += rx - dx; this._lastBounds.maxX += rx - dx; this._lastBounds.minZ += rz - dz; this._lastBounds.maxZ += rz - dz; }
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
  function boundsForActor(client, actor) {
    if (!actor || !actor.root) return null;
    var b = actor._lastBounds, p = actor.root.position;
    if (b && isFinite(b.minX) && isFinite(b.maxX) && isFinite(b.minY) && isFinite(b.maxY)
        && isFinite(b.minZ) && isFinite(b.maxZ)) {
      return { minX: b.minX - 0.10, maxX: b.maxX + 0.10, minY: b.minY - 0.02, maxY: b.maxY + 0.08,
        minZ: b.minZ - 0.10, maxZ: b.maxZ + 0.10 };
    }
    return { minX: p.x - 0.38, maxX: p.x + 0.38, minY: p.y, maxY: p.y + 1.95, minZ: p.z - 0.38, maxZ: p.z + 0.38 };
  }
  function unionBounds(a, b) {
    if (!a) return b || null;
    if (!b) return a;
    return { minX: Math.min(a.minX, b.minX), maxX: Math.max(a.maxX, b.maxX),
      minY: Math.min(a.minY, b.minY), maxY: Math.max(a.maxY, b.maxY),
      minZ: Math.min(a.minZ, b.minZ), maxZ: Math.max(a.maxZ, b.maxZ) };
  }
  function boundsCenter(b) {
    return { x: (b.minX + b.maxX) / 2, y: (b.minY + b.maxY) / 2, z: (b.minZ + b.maxZ) / 2 };
  }
  // Required vertical FOV for the current camera position so that every corner
  // of the animated body envelope remains inside the safe UI margins.
  function measureFrame(pos, target, b, marginX, marginY, aspect) {
    var T = root.THREE; if (!T) return { fov: 46, maxX: 0, maxY: 0, clipped: false };
    var d = new T.Vector3(target.x - pos.x, target.y - pos.y, target.z - pos.z);
    var len = d.length();
    if (len < 1e-4) return { fov: 88, maxX: 99, maxY: 99, clipped: true };
    d.multiplyScalar(1 / len);
    var up = new T.Vector3(0, 1, 0);
    var right = new T.Vector3().crossVectors(d, up);
    if (right.lengthSq() < 1e-6) right.set(1, 0, 0);
    right.normalize();
    var up2 = new T.Vector3().crossVectors(right, d).normalize();
    var v = new T.Vector3(), maxX = 0, maxY = 0, clipped = false;
    for (var xi = 0; xi < 2; xi++) for (var yi = 0; yi < 2; yi++) for (var zi = 0; zi < 2; zi++) {
      v.set(xi ? b.maxX : b.minX, yi ? b.maxY : b.minY, zi ? b.maxZ : b.minZ).sub(new T.Vector3(pos.x, pos.y, pos.z));
      var zc = v.dot(d);
      if (zc <= 0.08) { clipped = true; continue; }
      var ax = Math.abs(v.dot(right)) / zc, ay = Math.abs(v.dot(up2)) / zc;
      if (ax > maxX) maxX = ax; if (ay > maxY) maxY = ay;
    }
    var span = Math.max(maxY / Math.max(0.2, marginY), maxX / (Math.max(0.2, aspect) * Math.max(0.2, marginX)));
    var fov = 2 * Math.atan(Math.max(0.015, span)) * 180 / Math.PI;
    return { fov: fov, maxX: maxX, maxY: maxY, clipped: clipped, reqTan: span };
  }
  A.prototype._aptDesiredCamera = function () {
    var self = this;
    var L = layout(), cam = (L && L.camera) || {};
    var mode = this.apartmentCameraMode || 'auto';
    var aspect = (this.camera && this.camera.aspect) || 0.75;
    var far = 160;
    var primRoom = this.primaryRoom || roomForScene(this.sceneName);
    var compRoom = this.compRoom || roomForScene(this.sceneName);
    var pa = pointOfActor(this), ca = pointOfActor(this.companion);
    var pBounds = boundsForActor(this, this);
    var cBounds = boundsForActor(this, this.companion);
    var corridor = (L && L.corridor) || { x0: -15.5, x1: 10.1, z0: 4.4, z1: 6.2, hallZ: 5.3 };
    function roomRect(room) {
      var reg = null;
      (L.walkable || []).forEach(function (r) { if (r.label === room) reg = r; });
      return reg;
    }
    function doorFor(room) {
      var d = null;
      (L.doors || []).forEach(function (x) { if (x.room === room) d = x; });
      return d;
    }
    function roomHasFullOpening(room) {
      var reg = roomRect(room); if (!reg) return false;
      var door = doorFor(room);
      return !!(door && door.opening && (door.opening[1] - door.opening[0]) >= (reg.x1 - reg.x0) * 0.95);
    }
    function fixedRoomHasFullDoor(room) { return roomHasFullOpening(room); }
    // Clamp a camera position to the walkable room volume; regular rooms may
    // step back through their real door opening into the corridor (never behind
    // a wall or closed room front).
    function clampCamera(p, room, margin, target) {
      var reg = roomRect(room); if (!reg) return p;
      var m = margin != null ? margin : 0.22;
      var door = doorFor(room);
      var side = (door && door.side === 'south') ? 'south' : 'north';
      var full = roomHasFullOpening(room);
      var north = side !== 'south';
      var inFront = north ? (p.z > reg.z1) : (p.z < reg.z0);
      if (inFront && full) {
        p.x = Math.max(reg.x0 + m, Math.min(reg.x1 - m, p.x));
        p.z = north ? Math.max(reg.z1 + 0.06, Math.min(corridor.z1 - m, p.z))
                    : Math.max(corridor.z0 + m, Math.min(reg.z0 - 0.06, p.z));
        return p;
      }
      if (inFront && door && target) {
        var o = door.opening || []; var o0 = Math.min(o[0], o[1]), o1 = Math.max(o[0], o[1]);
        var ox0 = o0 + Math.min(m, 0.22), ox1 = o1 - Math.min(m, 0.22);
        var wallZ = north ? reg.z1 : reg.z0;
        var cz3 = north ? Math.max(reg.z1 + 0.06, Math.min(corridor.z1 - m, p.z))
                        : Math.max(corridor.z0 + m, Math.min(reg.z0 - 0.06, p.z));
        var cx3 = Math.max(ox0, Math.min(ox1, p.x));
        function crossingOk(cx, cz) {
          var dz = cz - target.z, okc = Math.abs(dz) > 0.05;
          if (!okc) return false;
          var ff = (wallZ - target.z) / dz;
          if (ff <= 0 || ff >= 1) return false;
          var xw = target.x + (cx - target.x) * ff;
          return xw >= o0 + 0.08 && xw <= o1 - 0.08;
        }
        if (crossingOk(cx3, cz3)) { p.x = cx3; p.z = cz3; return p; }
        // Off-axis actor (e.g. shower/sink left of the bathroom door): place the
        // camera on the ray from the actor through a safe point of the door
        // opening and then out into the corridor.  This keeps the sight line
        // clear and gives enough distance for a true full-body frame.
        var doorX = Math.max(ox0 + 0.10, Math.min(ox1 - 0.10, target.x));
        if (target.x < ox0) doorX = ox0 + 0.10;
        else if (target.x > ox1) doorX = ox1 - 0.10;
        var ratio = Math.abs(cz3 - target.z) / Math.max(0.12, Math.abs(wallZ - target.z));
        var rayX = target.x + (doorX - target.x) * ratio;
        var rxLim = Math.max(corridor.x0 + 0.55, Math.min(corridor.x1 - 0.55, rayX));
        if (crossingOk(rxLim, cz3)) { p.x = rxLim; p.z = cz3; return p; }
      }
      p.x = Math.max(reg.x0 + m, Math.min(reg.x1 - m, p.x));
      p.z = Math.max(reg.z0 + m, Math.min(reg.z1 - m, p.z));
      return p;
    }
    if (this.presentationMode) {
      var pb = pBounds || { minX: pa.x - .4, maxX: pa.x + .4, minY: 0, maxY: 1.95, minZ: pa.z - .4, maxZ: pa.z + .4 };
      var pRes = fitRoomView(primRoom, pb, { mode: 'presentation', dist: 3.15, elev: 0.10,
        marginX: 0.79, marginY: 0.80, minFov: 24, maxFov: 80, actors: ['primary'] });
      // Calm automatic breathing only after fitting; the 10% margin absorbs it.
      var nowP = nowS();
      var thP = Number(roomDef(primRoom).yaw) || 0;
      var swayP = Math.sin(nowP * 0.32) * 0.025, driftP = Math.cos(nowP * 0.21) * 0.012;
      pRes.pos.x += Math.cos(thP) * swayP; pRes.pos.z -= Math.sin(thP) * swayP;
      pRes.pos.y += driftP;
      pRes.fov = Math.max(24, Math.min(80, pRes.fov));
      pRes.far = 80; pRes.mode = 'presentation';
      return pRes;
    }
    var shared = !!(this.duo && (this.duo.pairId || this._pairSync) && this.compAction);
    if (mode === 'auto' && shared) mode = 'auto_shared';
    if (mode === 'auto') mode = 'follow_primary';
    if (mode === 'overview') {
      var ov = cam.overview || { pos: [-2.8, 34, 34], target: [-2.8, 0.4, 7.2] };
      var q0 = { x: ov.pos[0], y: ov.pos[1], z: ov.pos[2] }, t0 = { x: ov.target[0], y: ov.target[1], z: ov.target[2] };
      var dirx = q0.x - t0.x, diry = q0.y - t0.y, dirz = q0.z - t0.z;
      var baseDist = Math.sqrt(dirx * dirx + diry * diry + dirz * dirz) || 1;
      var hfov = 2 * Math.atan(Math.tan((45 * Math.PI / 180) / 2) * aspect);
      var needDist = Math.max(27.2 / (2 * Math.tan(hfov / 2)), 12.5 / (2 * Math.tan((45 * Math.PI / 180) / 2))) * 1.05;
      var k = Math.max(1, needDist / baseDist);
      return { pos: { x: t0.x + dirx * k, y: t0.y + diry * k, z: t0.z + dirz * k }, target: t0, fov: 45,
        far: Math.max(160, needDist * 2.2), mode: mode };
    }
    function frontDirection(room) {
      var rd = roomDef(room), th = Number(rd.yaw) || 0, rc = rd.camera || {};
      var fy = Number(rc.followYaw != null ? rc.followYaw : 0.08);
      fy = Math.max(-0.22, Math.min(0.22, fy));
      return { x: Math.sin(th + fy), z: Math.cos(th + fy) };
    }
    function fitRoomView(room, bounds, opts) {
      opts = opts || {};
      var rd = roomDef(room), rc = rd.camera || {};
      var target = boundsCenter(bounds);
      var dir = frontDirection(room);
      var dist = opts.dist != null ? opts.dist : Number(rc.followDist != null ? rc.followDist : 3.1);
      var elev = opts.elev != null ? opts.elev : Math.max(0.14, Math.min(0.28, Number(rc.followElev != null ? rc.followElev : 0.22)));
      var minY = opts.minCamY != null ? opts.minCamY : 1.12;
      var marginX = opts.marginX != null ? opts.marginX : 0.80;
      var marginY = opts.marginY != null ? opts.marginY : 0.82;
      var minFov = opts.minFov != null ? opts.minFov : 28;
      var maxFov = opts.maxFov != null ? opts.maxFov : 86;
      var camMargin = opts.camMargin != null ? opts.camMargin : 0.24;
      var actorKeys = opts.actors && opts.actors.length ? opts.actors : ['primary'];
      function candidate(d, useYaw, useElev) {
        var fy = useYaw != null ? useYaw : Math.atan2(dir.x, dir.z);
        var el = useElev != null ? useElev : elev;
        var posX = target.x + Math.sin(fy) * d * Math.cos(el);
        var posZ = target.z + Math.cos(fy) * d * Math.cos(el);
        var camY = Math.max(minY, target.y + Math.sin(el) * d);
        return clampCamera({ x: posX, y: camY, z: posZ }, room, camMargin, target);
      }
      var pos = candidate(dist);
      var fit = measureFrame(pos, target, bounds, marginX, marginY, aspect);
      // If the current perspective clips the silhouette, recede further along
      // the safe room/corridor axis before widening the lens.
      if (fit.fov > maxFov || fit.clipped) {
        var bestPos = pos, bestFit = fit;
        for (var extra = 0.25; extra <= 3.5; extra += 0.25) {
          var pc = candidate(dist + extra);
          var fc = measureFrame(pc, target, bounds, marginX, marginY, aspect);
          if (fc.fov < bestFit.fov - 0.1 || (bestFit.clipped && !fc.clipped)) { bestPos = pc; bestFit = fc; }
          if (!bestFit.clipped && bestFit.fov <= maxFov) break;
        }
        pos = bestPos; fit = bestFit;
      }
      // ---- Occlusion-aware camera selection --------------------------------
      // A fitted AABB does not guarantee visibility when an island, desk chair
      // or sauna beam sits between lens and body.  Test rays to real animated
      // landmarks and, only when the default view is blocked, search safe
      // alternative angles / inside-room front positions.
      var T = root.THREE;
      var occKey = '';
      var plan = null;
      try {
        var gid = room === 'living' ? 'living' : room;
        var occObjs = [];
        if (self.sceneGroups && self.sceneGroups[gid]) occObjs.push(self.sceneGroups[gid]);
        if (self._apartmentShell && self._apartmentShell.group) occObjs.push(self._apartmentShell.group);
        var pts = [];
        (function () {
          function addActor(actor) {
            if (!actor || !actor.bones) return;
            ['b__Head__', 'b__Spine1__', 'b__Pelvis__', 'b__L_Foot__', 'b__R_Foot__', 'b__L_Hand__', 'b__R_Hand__'].forEach(function (bn) {
              var b = actor.bones[bn]; if (!b) return;
              var v = new T.Vector3(); b.getWorldPosition(v);
              if (isFinite(v.x) && isFinite(v.y) && isFinite(v.z)) pts.push([v.x, v.y, v.z]);
            });
          }
          actorKeys.forEach(function (k) { addActor(k === 'companion' ? self.companion : self); });
        })();
        // Cache key is purely geometric/clip based (no timer): idle scenes do
        // not re-run raycasts every few hundred milliseconds, keeping mobile
        // frame pacing stable; a new clip or moved body re-evaluates the view.
        // Cache key stays stable during a clip: recompute only on clip, room,
        // mode or a >0.5 m move of the body centre (no per-frame raycast thrash).
        function qb(v) { return Math.round(Number(v || 0) * 2); }
        occKey = [opts.mode || mode, room, actorKeys.join(','), self.currentClip || '',
          (self.companion && self.companion.currentClip) || '', qb(target.x), qb(target.y), qb(target.z)].join('|');
        var cached = self._aptOccPlan && self._aptOccPlan.key === occKey ? self._aptOccPlan.plan : null;
        if (cached) {
          plan = cached;
        } else if (pts.length && occObjs.length && T && T.Raycaster) {
          var ray = new T.Raycaster();
          ray.camera = self.camera;
          var rayOrigin = new T.Vector3(), rayDir = new T.Vector3(), hitPt = new T.Vector3();
          function solidHit(h) {
            var o = h.object; if (!o || o.isSprite || o.isPoints || o.isLine) return false;
            var par = o, vis = true;
            while (par) { if (par.visible === false) { vis = false; break; } par = par.parent; }
            if (!vis) return false;
            var m = Array.isArray(o.material) ? o.material[0] : o.material;
            if (!m) return false;
            if (m.transparent && (m.opacity == null || m.opacity < 0.6)) return false;
            return true;
          }
          function blockedAt(cp, stopAtFirst) {
            var blocked = 0;
            var origin = new T.Vector3(cp.x, cp.y, cp.z);
            for (var pi = 0; pi < pts.length; pi++) {
              hitPt.set(pts[pi][0], pts[pi][1], pts[pi][2]);
              rayDir.copy(hitPt).sub(origin);
              var d = rayDir.length(); if (d < 0.18) continue;
              rayDir.multiplyScalar(1 / d);
              ray.set(origin, rayDir);
              ray.near = 0.10; ray.far = Math.max(0.2, d - 0.07);
              var hits = ray.intersectObjects(occObjs, true);
              var isBlocked = false;
              for (var hi = 0; hi < hits.length; hi++) {
                if (hits[hi].distance < d - 0.06 && solidHit(hits[hi])) { isBlocked = true; break; }
              }
              if (isBlocked) { blocked++; if (stopAtFirst) return blocked; }
            }
            return blocked;
          }
          var defaultBlocked = blockedAt(pos);
          if (defaultBlocked === 0) {
            plan = { kind: 'default' };
          } else {
            var reg = roomRect(room), door = doorFor(room);
            var north = !(door && door.side === 'south');
            var baseYaw = Math.atan2(dir.x, dir.z);
            var candList = [];
            function addCand(cp, meta) {
              if (!cp || !isFinite(cp.x) || !isFinite(cp.y) || !isFinite(cp.z)) return;
              cp = { x: Math.max(reg.x0 + 0.18, Math.min(reg.x1 - 0.18, cp.x)),
                y: Math.max(0.75, Math.min(2.48, cp.y)),
                z: Math.max(reg.z0 + 0.18, Math.min(reg.z1 - 0.18, cp.z)) };
              var dx = cp.x - target.x, dz = cp.z - target.z, horiz = Math.hypot(dx, dz);
              if (horiz < 0.85) return;
              var cf = measureFrame(cp, target, bounds, marginX, marginY, aspect);
              var distToTarget = Math.hypot(dx, dz, cp.y - target.y);
              var cost = Math.max(0, cf.fov - 82) * 2.2 + (cf.clipped ? 400 : 0)
                + Math.max(0, 2.3 - horiz) * 5 + Math.abs(distToTarget - dist) * 0.12;
              if (meta.yawOff != null) cost += Math.abs(meta.yawOff) * 1.3 + Math.max(0, cp.y - 1.9) * 0.8;
              if (meta.inside) cost += 0.35 + Math.max(0, cp.y - 1.95) * 0.35 + Math.abs(cp.x - target.x) * 0.06;
              if (meta.side) cost += 0.25 + Math.abs(cp.y - 1.55) * 0.25;
              candList.push({ pos: cp, fit: cf, meta: meta, preCost: cost });
            }
            // Side views along the actor's own z-lane first: in kitchens this
            // looks down the aisle past the island; in the study it looks past
            // the office chair.  These are the cleanest full-body angles when
            // the room front is blocked by furniture.
            [-1, 1].forEach(function (sd) {
              [1.5, 2.1, 2.8, 3.6].forEach(function (off) {
                [1.32, 1.58, 1.92, 2.25].forEach(function (yy) {
                  [-0.18, 0, 0.18].forEach(function (dz) {
                    addCand({ x: target.x + sd * off, y: yy, z: target.z + dz }, { side: true });
                  });
                });
              });
            });
            // Inside-room front / corner positions for compact rooms where the
            // doorway corridor is off-axis or low foreground objects block.
            var frontZ = north ? reg.z1 - 0.32 : reg.z0 + 0.32;
            var xs = [target.x, reg.x0 + 0.38, reg.x1 - 0.38, reg.x0 + 0.65, reg.x1 - 0.65];
            [1.52, 1.92, 2.30, 2.44].forEach(function (yy) {
              xs.forEach(function (xx) {
                addCand({ x: xx, y: Math.max(yy, target.y + 0.15), z: frontZ }, { inside: true });
              });
            });
            // Polar alternatives through room front or open door.
            [-0.32, 0.32, -0.62, 0.62, -0.95, 0.95].forEach(function (yo) {
              [0.16, 0.32, 0.52].forEach(function (el) {
                [dist, dist + 0.9, Math.max(2.0, dist - 0.7)].forEach(function (dd) {
                  addCand(candidate(dd, baseYaw + yo, el), { yawOff: yo });
                });
              });
            });
            candList.sort(function (a, b) { return a.preCost - b.preCost; });
            var bestC = null;
            for (var ci = 0; ci < candList.length; ci++) {
              var cc = candList[ci];
              if (cc.fit.fov > 90 || cc.fit.clipped) continue;
              if (blockedAt(cc.pos, true) === 0) { bestC = { pos: cc.pos, fit: cc.fit, blocked: 0 }; break; }
            }
            if (bestC) {
              plan = { kind: 'best', pos: bestC.pos, blocked: bestC.blocked };
            } else {
              plan = { kind: 'default' };
            }
          }
          self._aptOccPlan = { key: occKey, plan: plan };
        } else {
          plan = { kind: 'default' };
        }
        if (plan && plan.kind === 'best' && plan.pos) {
          // Fixed chosen viewpoint; refit each frame to animated bounds.
          pos = { x: plan.pos.x, y: plan.pos.y, z: plan.pos.z };
          fit = measureFrame(pos, target, bounds, marginX, marginY, aspect);
          var bestExt = fit;
          pos = pos;
          return { pos: pos, target: target, fov: Math.max(minFov, Math.min(Math.max(maxFov, 88), fit.fov)),
            far: opts.far || far, mode: opts.mode || mode, bounds: bounds, fit: fit, occlusionChoices: occKey };
        }
      } catch (e) { /* camera fitting stays functional if raycast is unavailable */ }
      return { pos: pos, target: target, fov: Math.max(minFov, Math.min(maxFov, fit.fov)),
        far: opts.far || far, mode: opts.mode || mode, bounds: bounds, fit: fit };
    }
    function fitHallView(actorPoint, bounds) {
      var target = boundsCenter(bounds);
      var cx = Math.max(corridor.x0 + 0.55, Math.min(corridor.x1 - 0.55, target.x + 2.35));
      var cz = Math.max(corridor.z0 + 0.28, Math.min(corridor.z1 - 0.28, target.z + 0.10));
      var pos = { x: cx, y: Math.max(1.35, target.y + 0.42), z: cz };
      var fit = measureFrame(pos, target, bounds, 0.80, 0.82, aspect);
      return { pos: pos, target: target, fov: Math.max(28, Math.min(86, fit.fov)), far: far, mode: 'hallway', bounds: bounds, fit: fit };
    }
    function followActor(actorPoint, actorRoom, bounds, actorKeys) {
      var actual = self._aptRoomAtWorld(actorPoint.x, actorPoint.z);
      if (actual === 'hallway') return fitHallView(actorPoint, bounds);
      if (actual) actorRoom = actual;
      return fitRoomView(actorRoom, bounds, { mode: mode, actors: actorKeys || ['primary'] });
    }
    if (mode === 'fixed_room') {
      var fr = this.apartmentFocusRoom || primRoom;
      var reg = roomRect(fr);
      var frBounds = null;
      if (this.primaryRoom === fr && pBounds) frBounds = pBounds;
      if (this.compRoom === fr && cBounds) frBounds = unionBounds(frBounds, cBounds);
      var frActors = [];
      if (this.primaryRoom === fr && pBounds) frActors.push('primary');
      if (this.compRoom === fr && cBounds) frActors.push('companion');
      if (frBounds) return fitRoomView(fr, frBounds, { mode: 'fixed_room', actors: frActors.length ? frActors : ['primary'] });
      var rdF = roomDef(fr), fcam = rdF.camera || {};
      if (fixedRoomHasFullDoor(fr) && fcam.pos && fcam.target) {
        return { pos: { x: Number(fcam.pos[0]), y: Number(fcam.pos[1]), z: Number(fcam.pos[2]) },
          target: { x: Number(fcam.target[0]), y: Number(fcam.target[1]), z: Number(fcam.target[2]) },
          fov: 45, far: 120, mode: 'fixed_room' };
      }
      var regF = reg || { x0: -2, x1: 2, z0: -2, z1: 2 };
      var cxw = (regF.x0 + regF.x1) / 2, czw = (regF.z0 + regF.z1) / 2;
      var ww = Math.max(1.5, regF.x1 - regF.x0), dd = Math.max(1.5, regF.z1 - regF.z0);
      var fovF = 45, vf = fovF * Math.PI / 180, hf = 2 * Math.atan(Math.tan(vf / 2) * aspect);
      var distF = Math.max((ww * 1.12) / (2 * Math.tan(hf / 2)), (dd * 1.12) / (2 * Math.tan(vf / 2))) + 0.6;
      var elevF = 1.08, thF = Number(rdF.yaw) || 0, horizF = Math.cos(elevF) * distF;
      return { pos: { x: cxw + horizF * Math.sin(thF), y: 0.72 + Math.sin(elevF) * distF, z: czw + horizF * Math.cos(thF) },
        target: { x: cxw, y: 0.72, z: czw }, fov: 45, far: 120, mode: 'fixed_room' };
    }
    if (mode === 'follow_companion') {
      var cb = cBounds || pBounds;
      if (cb) return followActor(ca, compRoom, cb, ['companion']);
    }
    if (mode === 'auto_shared') {
      var sb = unionBounds(pBounds, cBounds) || pBounds;
      if (sb) {
        var sep = Math.max(Math.abs(pa.x - ca.x), Math.abs(pa.z - ca.z));
        return fitRoomView(primRoom, sb, { dist: Math.max(3.2, sep * 0.85 + 2.2), marginX: 0.79, marginY: 0.80, mode: 'auto_shared', actors: ['primary', 'companion'] });
      }
    }
    if (pBounds) return followActor(pa, primRoom, pBounds, ['primary']);
    // Fallback before the avatar model finished loading.
    return fitRoomView(primRoom, { minX: pa.x - 0.4, maxX: pa.x + 0.4, minY: 0, maxY: 1.9, minZ: pa.z - 0.4, maxZ: pa.z + 0.4 }, { mode: mode });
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
      presentationMode: !!this.presentationMode,
      calls: (this.renderer && this.renderer.info && this.renderer.info.render) ? this.renderer.info.render.calls : null,
      triangles: (this.renderer && this.renderer.info && this.renderer.info.render) ? this.renderer.info.render.triangles : null,
    };
  };
})(typeof window !== 'undefined' ? window : globalThis);
