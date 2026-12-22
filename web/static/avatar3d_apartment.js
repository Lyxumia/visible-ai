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
  // -----------------------------------------------------------------------
  // Shared navigation mesh (client + server mirror the same rules).
  // Body radius clearance is enforced against every obstacle and every room
  // boundary; real door connectors bridge rooms and corridor.
  // -----------------------------------------------------------------------
  var NAV_CACHE = null;
  function buildNav() {
    var L = layout(); if (!L) return null;
    var key = L.version + '|' + ((L.walk || {}).grid_cell || '') + '|' + ((L.walk || {}).clearance || '') + '|' + (L.obstacles || []).length;
    if (NAV_CACHE && NAV_CACHE.key === key) return NAV_CACHE;
    var walk = L.walk || {}, cell = Number(walk.grid_cell || 0.07), clearance = Number(walk.clearance || 0.20);
    var regions = (L.walkable || []).slice();
    var obstacles = L.obstacles || [];
    var doors = L.doors || [];
    var x0 = Math.min.apply(null, regions.map(function (r) { return r.x0; }));
    var x1 = Math.max.apply(null, regions.map(function (r) { return r.x1; }));
    var z0 = Math.min.apply(null, regions.map(function (r) { return r.z0; }));
    var z1 = Math.max.apply(null, regions.map(function (r) { return r.z1; }));
    var nx = Math.ceil((x1 - x0) / cell) + 1, nz = Math.ceil((z1 - z0) / cell) + 1;
    function center(ix, iz) { return [x0 + (ix + 0.5) * cell, z0 + (iz + 0.5) * cell]; }
    function inExpanded(x, z, r, m) { return x >= r.x0 - m && x <= r.x1 + m && z >= r.z0 - m && z <= r.z1 + m; }
    var connectors = [];
    doors.forEach(function (d) {
      var rr = null;
      for (var i = 0; i < regions.length; i++) if (regions[i].label === d.room) { rr = regions[i]; break; }
      if (!rr || !d.opening) return;
      var o0 = Math.min(d.opening[0], d.opening[1]) + clearance + 0.02, o1 = Math.max(d.opening[0], d.opening[1]) - clearance - 0.02;
      if (o1 <= o0) return;
      var north = d.side !== 'south';
      var bz = north ? rr.z1 : rr.z0;
      connectors.push({ x0: o0, x1: o1, z0: bz - clearance - 0.03, z1: bz + clearance + 0.03, room: d.room, boundaryZ: bz, north: north });
    });
    function blockedRaw(x, z) {
      for (var i = 0; i < obstacles.length; i++) if (inExpanded(x, z, obstacles[i], clearance)) return true;
      return false;
    }
    function inInterior(x, z) {
      for (var i = 0; i < regions.length; i++) {
        var r = regions[i];
        if (x >= r.x0 + clearance && x <= r.x1 - clearance && z >= r.z0 + clearance && z <= r.z1 - clearance) return true;
      }
      return false;
    }
    function inConnector(x, z) {
      for (var i = 0; i < connectors.length; i++) {
        var c = connectors[i];
        if (x >= c.x0 && x <= c.x1 && z >= c.z0 && z <= c.z1) return true;
      }
      return false;
    }
    function walkable(x, z) {
      if (!isFinite(x) || !isFinite(z)) return false;
      if (blockedRaw(x, z)) return false;
      return inInterior(x, z) || inConnector(x, z);
    }
    var cellWalk = new Uint8Array(nx * nz);
    var cellRoom = new Uint8Array(nx * nz);
    var roomNames = {};
    regions.forEach(function (r, i) { if (r.label) roomNames[r.label] = i + 1; });
    var walkCells = [];
    for (var iz = 0; iz < nz; iz++) for (var ix = 0; ix < nx; ix++) {
      var p = center(ix, iz), ok = walkable(p[0], p[1]);
      var id = iz * nx + ix;
      cellWalk[id] = ok ? 1 : 0;
      if (ok) {
        var rid = '';
        for (var ri = 0; ri < regions.length; ri++) {
          var rg = regions[ri];
          if (p[0] >= rg.x0 && p[0] <= rg.x1 && p[1] >= rg.z0 && p[1] <= rg.z1) { rid = rg.label || ''; if (rid !== 'hallway') break; }
        }
        cellRoom[id] = roomNames[rid] || 0;
        walkCells.push([ix, iz, p[0], p[1], roomNames[rid] || 0]);
      }
    }
    function cellOf(x, z) { return [Math.floor((x - x0) / cell), Math.floor((z - z0) / cell)]; }
    function isWalkCell(ix, iz) { return ix >= 0 && iz >= 0 && ix < nx && iz < nz && cellWalk[iz * nx + ix] === 1; }
    function cellAt(x, z) {
      var c = cellOf(x, z), p = center(c[0], c[1]);
      return (isWalkCell(c[0], c[1]) && Math.hypot(p[0] - x, p[1] - z) <= cell * 0.75) ? c : null;
    }
    function nearestWalkable(x, z, preferRoom) {
      var best = null, bestScore = 1e18;
      var prId = preferRoom ? (roomNames[preferRoom] || 0) : 0;
      for (var i = 0; i < walkCells.length; i++) {
        var wc = walkCells[i], dx = wc[2] - x, dz = wc[3] - z, d = dx * dx + dz * dz;
        var score = d + (prId && wc[4] !== prId ? 2.25 : 0);
        if (score < bestScore) { bestScore = score; best = [wc[0], wc[1]]; }
      }
      return best;
    }
    function lineClear(ax, az, bx, bz) {
      var dx = bx - ax, dz = bz - az, len = Math.hypot(dx, dz);
      var n = Math.max(1, Math.ceil(len / 0.035));
      for (var i = 0; i <= n; i++) { var t = i / n; if (!walkable(ax + dx * t, az + dz * t)) return false; }
      return true;
    }
    function simplify(pts) {
      if (pts.length <= 2) return pts;
      var out = [pts[0]], i = 0;
      while (i < pts.length - 1) {
        var j = pts.length - 1;
        while (j > i + 1 && !lineClear(pts[i][0], pts[i][1], pts[j][0], pts[j][1])) j--;
        out.push(pts[j]); i = j;
      }
      return out;
    }
    function astar(start, goal) {
      var sk = start[0] + ',' + start[1], gk = goal[0] + ',' + goal[1], ckey = sk + '>' + gk;
      if (nav.astarCache[ckey]) return nav.astarCache[ckey];
      var open = [[0, start[0], start[1]]], gs = {}, came = {};
      gs[sk] = 0;
      var dirs = [[1,0,1],[-1,0,1],[0,1,1],[0,-1,1],[1,1,1.4142],[1,-1,1.4142],[-1,1,1.4142],[-1,-1,1.4142]];
      var found = false, guard = 0, goalKey = gk;
      function push(ix, iz, f) {
        var arr = open; arr.push([f, ix, iz]);
        var i = arr.length - 1;
        while (i > 0) { var p = (i - 1) >> 1; if (arr[p][0] <= arr[i][0]) break; var t = arr[p]; arr[p] = arr[i]; arr[i] = t; i = p; }
      }
      function pop() {
        var top = open[0], last = open.pop();
        if (open.length) {
          open[0] = last; var i = 0;
          while (true) { var l = i * 2 + 1, r = l + 1, s = i; if (l < open.length && open[l][0] < open[s][0]) s = l; if (r < open.length && open[r][0] < open[s][0]) s = r; if (s === i) break; var t = open[s]; open[s] = open[i]; open[i] = t; i = s; }
        }
        return top;
      }
      while (open.length && guard++ < 120000) {
        var cur = pop(), cx = cur[1], cz = cur[2], ck = cx + ',' + cz;
        if (ck === goalKey) { found = true; break; }
        var base = gs[ck];
        for (var d = 0; d < 8; d++) {
          var nx2 = cx + dirs[d][0], nz2 = cz + dirs[d][1];
          if (!isWalkCell(nx2, nz2)) continue;
          if (dirs[d][0] && dirs[d][1] && (!isWalkCell(cx + dirs[d][0], cz) || !isWalkCell(cx, cz + dirs[d][1]))) continue;
          var nk = nx2 + ',' + nz2, ng = base + dirs[d][2];
          if (ng < (gs[nk] == null ? 1e18 : gs[nk])) {
            gs[nk] = ng; came[nk] = [cx, cz];
            push(nx2, nz2, ng + Math.hypot(nx2 - goal[0], nz2 - goal[1]));
          }
        }
      }
      var path = [];
      if (found) {
        var ck2 = goalKey; path.push([goal[0], goal[1]]);
        while (ck2 !== sk) { var pv = came[ck2]; if (!pv) break; path.push(pv); ck2 = pv[0] + ',' + pv[1]; }
        path.reverse();
      }
      if (Object.keys(nav.astarCache).length > 2500) nav.astarCache = {};
      nav.astarCache[ckey] = path;
      return path;
    }
    function bfsNearestReachable(start, tx, tz, preferRoom) {
      var seen = {}, q = [start], head = 0; seen[start[0] + ',' + start[1]] = 1;
      var best = null, bd = 1e18, prId = preferRoom ? (roomNames[preferRoom] || 0) : 0;
      var dirs = [[1,0],[-1,0],[0,1],[0,-1],[1,1],[1,-1],[-1,1],[-1,-1]];
      while (head < q.length) {
        var cur = q[head++], p = center(cur[0], cur[1]);
        var dd = (p[0] - tx) * (p[0] - tx) + (p[1] - tz) * (p[1] - tz) + (prId && cellRoom[cur[1] * nx + cur[0]] !== prId ? 2.25 : 0);
        if (dd < bd) { bd = dd; best = cur; }
        for (var d = 0; d < 8; d++) {
          var nx2 = cur[0] + dirs[d][0], nz2 = cur[1] + dirs[d][1], k = nx2 + ',' + nz2;
          if (seen[k] || !isWalkCell(nx2, nz2)) continue;
          seen[k] = 1; q.push([nx2, nz2]);
        }
      }
      return best;
    }
    function planRoute(sx, sz, tx, tz, opts) {
      opts = opts || {};
      var preferRoom = opts.room || '';
      var sc = cellAt(sx, sz) || nearestWalkable(sx, sz, preferRoom);
      if (!sc) return null;
      var routeTx = tx, routeTz = tz, usedApproach = false;
      if (opts.approach && isFinite(opts.approach.x) && isFinite(opts.approach.z) && walkable(opts.approach.x, opts.approach.z)) {
        routeTx = Number(opts.approach.x); routeTz = Number(opts.approach.z); usedApproach = true;
      }
      var exactTarget = walkable(routeTx, routeTz);
      var tc = exactTarget ? cellAt(routeTx, routeTz) : null;
      if (!tc) tc = nearestWalkable(routeTx, routeTz, preferRoom);
      if (!tc) return null;
      var cells = astar(sc, tc);
      if (!cells.length) {
        tc = bfsNearestReachable(sc, routeTx, routeTz, preferRoom);
        if (!tc) return null;
        cells = astar(sc, tc);
        if (!cells.length) return null;
        exactTarget = false;
      }
      var pts = cells.map(function (c) { return center(c[0], c[1]); });
      if (walkable(sx, sz) && lineClear(sx, sz, pts[0][0], pts[0][1])) pts.unshift([sx, sz]);
      var endExact = walkable(routeTx, routeTz) && lineClear(pts[pts.length - 1][0], pts[pts.length - 1][1], routeTx, routeTz);
      if (endExact) pts.push([routeTx, routeTz]);
      pts = simplify(pts);
      var clean = [];
      pts.forEach(function (p) {
        var q = [Math.round(p[0] * 1000) / 1000, Math.round(p[1] * 1000) / 1000];
        if (!clean.length || Math.hypot(q[0] - clean[clean.length - 1][0], q[1] - clean[clean.length - 1][1]) > 1e-4) clean.push(q);
      });
      // Final continuous check: never return a route that cuts through walls/furniture.
      for (var i = 0; i < clean.length - 1; i++) if (!lineClear(clean[i][0], clean[i][1], clean[i + 1][0], clean[i + 1][1])) return null;
      var len = 0; for (var j = 1; j < clean.length; j++) len += Math.hypot(clean[j][0] - clean[j - 1][0], clean[j][1] - clean[j - 1][1]);
      var wcfg = walk, wn = wcfg.normal || {};
      var baseSpeed = Number(wcfg.speed || wn.speed || 0.811), rate = Number(wcfg.rate || wn.rate || 1);
      var speed = baseSpeed * rate;
      return { route: clean.map(function (p) { return { x: p[0], z: p[1] }; }), target: [clean[clean.length - 1][0], clean[clean.length - 1][1]],
        activityTarget: [tx, tz], walkedTo: [routeTx, routeTz], usedApproach: usedApproach, length_m: len, speed_mps: speed, rate: rate, travel_s: len / speed };
    }
    var nav = { key: key, cell: cell, clearance: clearance, x0: x0, z0: z0, nx: nx, nz: nz, regions: regions, obstacles: obstacles,
      connectors: connectors, cellWalk: cellWalk, walkCells: walkCells, astarCache: {}, x1: x1, z1: z1,
      walkable: walkable, blocked: blockedRaw, center: center, cellOf: cellOf, cellAt: cellAt, isWalkCell: isWalkCell,
      nearestWalkable: nearestWalkable, lineClear: lineClear, planRoute: planRoute, simplify: simplify, roomNames: roomNames, cellRoom: cellRoom };
    NAV_CACHE = nav;
    return nav;
  }
  root.__MATEO_NAV = {
    ensure: buildNav,
    walkable: function (x, z) { return !!(buildNav() && buildNav().walkable(x, z)); },
    planRoute: function (sx, sz, tx, tz, opts) { var n = buildNav(); return n ? n.planRoute(sx, sz, tx, tz, opts) : null; },
    lineClear: function (ax, az, bx, bz) { var n = buildNav(); return !!(n && n.lineClear(ax, az, bx, bz)); },
    nearest: function (x, z, room) { var n = buildNav(); return n ? n.nearestWalkable(x, z, room) : null; },
    data: buildNav
  };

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

  A.prototype.setApartmentActorRoom = function (actorKey, room, logicalScene, preserveAnchor) {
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
    if ((!preserveAnchor && prevRoom !== newRoom) || !this._aptAnchors[key]) this._aptAnchors[key] = defaultAnchor(newRoom);
    if (this.apartmentMode) this._aptVisibility();
  };

  A.prototype.setPresentationMode = function (on) {
    this.presentationMode = !!on;
    if (this.apartmentMode) {
      this._aptVisibility();
      if (on) { this._aptCamPos = null; this._aptCamTarget = null; }
      this._aptViewCache = null;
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
      // MATEO VIEW: calm full-body presentation on a pure black background.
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
    if (this.presentationMode) {
      if (this._apartmentShell) { this._apartmentShell.group.visible = false; if (this._apartmentShell.overviewPads) this._apartmentShell.overviewPads.visible = false; }
      Object.keys(this.sceneGroups || {}).forEach(function (gid) { var g = this.sceneGroups[gid]; if (g && gid !== 'apartment') g.visible = false; }, this);
      if (this.root) this.root.visible = true;
      if (this.companion && this.companion.root) this.companion.root.visible = false;
      if (this.scene && root.THREE && this.scene.background && this.scene.background.isColor) this.scene.background.set(0x000000);
      return;
    }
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
  // Fit the camera FOV to the actual animated body samples (not the much more
  // conservative AABB corners).  groundIndices samples the whole mesh incl. feet,
  // hands and head; margins keep the silhouette clear of the frame/UI.
  function measureActorsFov(pos, target, actors, marginX, marginY, aspect) {
    var T = root.THREE; if (!T) return 42;
    var d = new T.Vector3(target.x - pos.x, target.y - pos.y, target.z - pos.z);
    var len = d.length();
    if (len < 1e-4) return 42;
    d.multiplyScalar(1 / len);
    var up = new T.Vector3(0, 1, 0);
    var right = new T.Vector3().crossVectors(d, up);
    if (right.lengthSq() < 1e-6) right.set(1, 0, 0);
    right.normalize();
    var up2 = new T.Vector3().crossVectors(right, d).normalize();
    var v = new T.Vector3(), maxX = 0, maxY = 0, any = false;
    for (var ai = 0; ai < actors.length; ai++) {
      var actor = actors[ai];
      if (!actor || !actor.bodyMesh || !actor.groundIndices || !actor.groundIndices.length) continue;
      var body = actor.bodyMesh, idx = actor.groundIndices;
      if (!body.skeleton || !body.boneTransform) continue;
      var stride = Math.max(1, Math.floor(idx.length / 150));
      for (var i = 0; i < idx.length; i += stride) {
        body.boneTransform(idx[i], v); v.applyMatrix4(body.matrixWorld);
        var vx = v.x - pos.x, vy = v.y - pos.y, vz = v.z - pos.z;
        var zc = vx * d.x + vy * d.y + vz * d.z;
        if (zc <= 0.12) continue;
        var ax = Math.abs(vx * right.x + vy * right.y + vz * right.z) / zc;
        var ay = Math.abs(vx * up2.x + vy * up2.y + vz * up2.z) / zc;
        if (ax > maxX) maxX = ax; if (ay > maxY) maxY = ay; any = true;
      }
    }
    if (!any) return 42;
    var span = Math.max(maxY / Math.max(0.2, marginY), maxX / (Math.max(0.2, aspect) * Math.max(0.2, marginX)));
    return 2 * Math.atan(Math.max(0.02, span)) * 180 / Math.PI;
  }
  function localPoint(room, lx, ly, lz) {
    var rd = roomDef(room), th = Number(rd.yaw) || 0;
    var ox = Number((rd.offset || {}).x) || 0, oz = Number((rd.offset || {}).z) || 0;
    var c = Math.cos(th), sn = Math.sin(th);
    return { x: ox + lx * c + lz * sn, y: ly, z: oz - lx * sn + lz * c };
  }
  function poseNameFor(client, clip) {
    try {
      var I = root.Avatar3DInternals;
      if (I && I.poseFor && /^(living|sofa|bedroom)$/.test(client.sceneName || '')) {
        var p = I.poseFor(client, clip); return (p && p.type) || '';
      }
    } catch (e) {}
    return '';
  }
  function clipForActor(self, actorKey) {
    if (actorKey === 'companion') {
      var ca = self.compAction, comp = self.companion;
      return (ca && ca.clip) || (comp && (comp.currentClip || comp.clip)) || '';
    }
    return self.currentClip || (self.director && self.director.action && self.director.action.clip) || '';
  }
  function manualActor(self, actorKey, room, clip) {
    if (actorKey === 'companion') {
      if (self._sceneAnchorCurrentComp) return self._sceneAnchorCurrentComp;
      if (room === 'sauna' || room === 'kitchen' || room === 'study') {
        var as = (self._sceneAnchorsManifest && self._sceneAnchorsManifest[room]) || {};
        var a = as[clip];
        if (a) {
          var own = a.companion || a;
          return { key: clip, x: Number(own.x) || 0, z: Number(own.z) || 0, focusX: own.focusX, focusZ: own.focusZ,
            seatSlot: own.seatSlot || a.seatSlot || null, slot: a.slot || own.slot || null };
        }
      }
      return null;
    }
    if (self._bathAnchorCurrent) return self._bathAnchorCurrent;
    if (self._sceneAnchorCurrent) return self._sceneAnchorCurrent;
    return null;
  }
  function bathAnchorFor(self, clip) {
    var doc = self._propManifest;
    var map = (doc && doc.bath_anchors) || {};
    var ids = self._bathClipIds || {};
    var aid = (doc && doc.bath_clip_index && doc.bath_clip_index[clip]) || ids[clip] || clip;
    return map[aid] ? Object.assign({ key: aid }, map[aid]) : null;
  }
  // Manually verified camera views per room / activity family.  Positions are
  // room-local coordinates; a positive local z points towards the corridor
  // (the open/front side of every room).  No automatic corner search is used.
  function roomViewSpec(self, room, actorKey, rootLocal, boundsCenterLocal, boundsCenterY, clip, pose, anchor) {
    var key = '';
    if (anchor) key = String(anchor.key || '');
    else if (room === 'bathroom') {
      var ba = bathAnchorFor(self, clip);
      if (ba) { anchor = ba; key = String(ba.key || ''); }
    } else if ((room === 'sauna' || room === 'kitchen' || room === 'study') && clip) {
      var as = (self._sceneAnchorsManifest && self._sceneAnchorsManifest[room]) || {};
      var own = as[clip];
      if (own && (actorKey !== 'companion' || own.companion || true)) {
        var sel = actorKey === 'companion' && own.companion ? own.companion : own;
        anchor = { key: clip, x: Number(sel.x) || 0, z: Number(sel.z) || 0, focusX: sel.focusX, focusZ: sel.focusZ,
          seatSlot: sel.seatSlot || own.seatSlot || null, slot: own.slot || sel.slot || null };
        key = clip;
      }
    }
    var rx = rootLocal.x, rz = rootLocal.z;
    var slot = anchor && anchor.seatSlot ? String(anchor.seatSlot) : (anchor && anchor.slot ? String(anchor.slot) : '');
    var fovPreset = 42, spec = null;
    if (room === 'sauna') {
      var k = key || clip || '';
      if (/^a2lie_aufwachen_/.test(k) || /lounger/.test(slot)) {
        var tx = (anchor && anchor.focusX != null) ? Number(anchor.focusX) : rx;
        var tz = (anchor && anchor.focusZ != null) ? Number(anchor.focusZ) : (rz + 0.23);
        spec = { viewKey: 'sauna:lounger:' + k, cam: [tx + 0.18, 1.30, tz + 2.86], target: [tx, 0.68, tz], fov: 40 };
      } else if (k === 'rascgal_sit_04' || slot === 'upperA' || slot === 'upperB') {
        var ux = rx; // approach/seat x; use seat x if companion anchor stored
        spec = { viewKey: 'sauna:bench_upper:' + k, relCam: [0.60, 1.30, 3.30], targetRel: [0, 1.02, 0], absTargetY: 1.02, fov: 44 };
      } else if (k === 'seated' || /tea_sip/.test(k) || /sitzgespraech/.test(k) || slot === 'lowerA' || slot === 'lowerB') {
        spec = { viewKey: 'sauna:bench_lower:' + k, relCam: [1.15, 1.25, 3.00], targetRel: [0, 0.80, 0], absTargetY: 0.80, fov: 46 };
      } else if (/tea_pour/.test(k)) {
        spec = { viewKey: 'sauna:aufguss:' + k, relCam: [0.75, 1.28, 3.00], targetRel: [0, 1.00, 0], absTargetY: 1.00, fov: 44 };
      } else if (k === 'stretch') {
        spec = { viewKey: 'sauna:rest_floor:' + k, relCam: [0.90, 1.30, 2.42], targetRel: [0, 1.10, 0], absTargetY: 1.10, fov: 54 };
      } else {
        spec = { viewKey: 'sauna:stand:' + (k || 'default'), relCam: [0.55, 1.25, 3.00], targetRel: [0, 1.00, 0], absTargetY: 1.00, fov: 44 };
      }
    } else if (room === 'kitchen') {
      var kk = key || clip || '';
      if (!kk || kk === '_default' || /^(stand|weight_shift|idle|walk)/i.test(kk)) {
        spec = { viewKey: 'kitchen:default', cam: [3.25, 1.78, 1.27], target: [rx, 0.97, rz], fov: 48 };
      } else if (/^k70_(apple|bowl)/.test(kk)) {
        spec = { viewKey: 'kitchen:nook:' + kk, relCam: [0.12, 1.02, 1.67], targetRel: [0, 0.46, 0], absTargetY: 0.46, fov: 42 };
      } else if (/tea_sip|cereal/.test(kk)) {
        var dcx = Math.min(3.73, rx + 1.55); spec = { viewKey: 'kitchen:dining:' + kk, cam: [dcx, 1.50, 1.30], target: [rx, 0.86, rz], fov: 46 };
      } else if (/tea_pour/.test(kk)) {
        spec = { viewKey: 'kitchen:tea_pour:' + kk, cam: [0.95, 1.48, 2.55], target: [rx, 1.00, rz], fov: 44 };
      } else if (/island_sit/.test(kk)) {
        spec = { viewKey: 'kitchen:island_sit:' + kk, cam: [2.55, 1.28, 1.25], target: [rx, 0.84, rz], fov: 44 };
      } else if (/^k70_(dishes|wash_talk|counter_clean|island_rested|cut|cook|mix|island_stand)/.test(kk)) {
        var sideX = rx <= -0.8 ? Math.min(1.15, rx + 2.55) : Math.max(-2.30, rx - 2.35);
        spec = { viewKey: 'kitchen:aisle:' + kk, cam: [sideX, 1.30, Math.max(-0.90, rz - 0.06)], target: [rx, 0.98, rz], fov: 46 };
      } else if (/^k70_/.test(kk)) {
        spec = { viewKey: 'kitchen:front:' + kk, relCam: [0.15, 1.35, 1.85], targetRel: [0, 1.0, 0], absTargetY: 1.0, fov: 46 };
      }
    } else if (room === 'study') {
      var ks = key || clip || '';
      if (/k70_(laptop_desk|pc_help_b)/.test(ks)) {
        spec = { viewKey: 'study:desk:' + ks, relCam: [1.85, 1.28, 1.22], targetRel: [0, 0.80, -0.12], absTargetY: 0.80, fov: 48 };
      } else if (/k70_pc_help_a/.test(ks)) {
        spec = { viewKey: 'study:help:' + ks, cam: [0.0, 1.42, 2.52], target: [rx, 0.98, rz], fov: 44 };
      } else {
        spec = { viewKey: 'study:follow', follow: true, offset: [-2.1, 0.35, 0.30], targetHeight: 1.0, fov: 50 };
      }
    } else if (room === 'bathroom') {
      var kb = String(slot || '');
      if (kb === 'tub') {
        spec = { viewKey: 'bathroom:tub', cam: [0.05, 1.38, 2.62], target: [boundsCenterLocal.x, 0.58, boundsCenterLocal.z], fov: 42 };
      } else if (kb === 'stool') {
        spec = { viewKey: 'bathroom:stool', cam: [rx + 0.60, 1.34, 2.78], target: [rx, 0.82, rz], fov: 46 };
      } else if (kb === 'shower' || kb === 'sink') {
        spec = { viewKey: 'bathroom:' + kb, cam: [rx + 0.60, 1.34, 2.75], target: [rx, 0.97, rz], fov: 48 };
      } else if (kb === 'tub_clean' || kb === 'clothes' || kb === 'bathroom_front') {
        spec = { viewKey: 'bathroom:' + kb, cam: [rx - 0.50, 1.34, 2.75], target: [rx, 0.96, rz], fov: 46 };
      } else {
        spec = { viewKey: 'bathroom:follow', follow: true, offset: [0.0, 0.35, 2.4], targetHeight: 1.0, fov: 48 };
      }
    } else if (room === 'fitness') {
      var kf = clip || '';
      var tall = /stretch|yoga|calisthenics|balance|actionsprung|laufstil|sportstunde|dance|tanz|rapbewegung/i.test(kf);
      spec = { viewKey: 'fitness:' + (tall ? 'expressive' : 'default'), follow: true, offset: [0.0, tall ? 0.32 : 0.34, 2.0], targetHeight: tall ? 1.08 : 1.0, fov: tall ? 62 : 56 };
    } else if (room === 'bedroom') {
      if (pose === 'bed_flat' || pose === 'bed_hang' || pose === 'bed_floor') {
        spec = { viewKey: 'bedroom:bed:' + pose, cam: [boundsCenterLocal.x + 2.15, 1.30, boundsCenterLocal.z + 2.45], target: [boundsCenterLocal.x, Math.max(0.64, boundsCenterY), boundsCenterLocal.z], fov: 44 };
      } else if (pose === 'bed_edge') {
        spec = { viewKey: 'bedroom:edge', relCam: [0.55, 1.20, 2.95], targetRel: [0, 0.92, 0], absTargetY: 0.92, fov: 44 };
      } else {
        spec = { viewKey: 'bedroom:follow', follow: true, offset: [0.30, 0.35, 3.0], targetHeight: 1.0, fov: 44 };
      }
    } else if (room === 'living') {
      if (pose === 'sofa_lie') {
        spec = { viewKey: 'living:sofa_lie', relCam: [0.15, 1.08, 2.85], targetRel: [0, 0.64, -0.10], absTargetY: 0.64, fov: 44 };
      } else if (pose === 'seat' || pose === 'folded') {
        spec = { viewKey: 'living:sofa_seat', relCam: [0.15, 1.18, 2.85], targetRel: [0, 0.78, -0.10], absTargetY: 0.78, fov: 42 };
      } else {
        spec = { viewKey: 'living:follow', follow: true, offset: [0.15, 0.35, 3.10], targetHeight: 1.0, fov: 42 };
      }
    }
    if (!spec && !anchor) return null;
    if (!spec) {
      spec = { viewKey: room + ':follow', follow: true, offset: [0.2, 0.62, 3.0], targetHeight: 1.0, fov: 42 };
    }
    if (spec.follow) return spec;
    var camL, tgtL;
    if (spec.cam) camL = spec.cam.slice();
    else camL = [rx + spec.relCam[0], spec.relCam[1], rz + spec.relCam[2]];
    if (spec.target) tgtL = spec.target.slice();
    else {
      var ty = spec.absTargetY != null ? spec.absTargetY : 1.0;
      tgtL = [rx + (spec.targetRel ? spec.targetRel[0] : 0), ty, rz + (spec.targetRel ? spec.targetRel[2] : 0)];
    }
    spec.camLocal = camL; spec.targetLocal = tgtL;
    return spec;
  }
  function overviewDesired(self, aspect) {
    var L = layout(), cam = (L && L.camera) || {};
    var ov = cam.overview || { pos: [-2.8, 34, 34], target: [-2.8, 0.4, 7.2] };
    var q0 = { x: ov.pos[0], y: ov.pos[1], z: ov.pos[2] }, t0 = { x: ov.target[0], y: ov.target[1], z: ov.target[2] };
    var dirx = q0.x - t0.x, diry = q0.y - t0.y, dirz = q0.z - t0.z;
    var baseDist = Math.sqrt(dirx * dirx + diry * diry + dirz * dirz) || 1;
    var vfov = 45 * Math.PI / 180, hfov = 2 * Math.atan(Math.tan(vfov / 2) * aspect);
    var needDist = Math.max(24.5 / (2 * Math.tan(hfov / 2)), 11.8 / (2 * Math.tan(vfov / 2))) * 1.05;
    var k = Math.max(1, needDist / baseDist);
    return { pos: { x: t0.x + dirx * k, y: t0.y + diry * k, z: t0.z + dirz * k }, target: t0, fov: 45,
      far: Math.max(160, needDist * 2.2), mode: 'overview', viewKey: 'overview' };
  }
  function presentationDesired(self, bounds, rootLocal, room) {
    var aspect = (self.camera && self.camera.aspect) || 0.625;
    var fov = 30;
    var h = Math.max(1.2, bounds.maxY - bounds.minY), w = Math.max(0.45, bounds.maxX - bounds.minX), d = Math.max(0.3, bounds.maxZ - bounds.minZ);
    var cl = worldToLocalPoint(room, (bounds.minX + bounds.maxX) / 2, (bounds.minZ + bounds.maxZ) / 2);
    var cy = Math.max(0.55, (bounds.minY + bounds.maxY) / 2);
    var tanV = Math.tan(fov * Math.PI / 360);
    var distV = (h * 0.5 + 0.06) / (tanV * 0.80);
    var distH = (w * 0.5 + 0.06) / (tanV * aspect * 0.82);
    // The lying body can extend toward the lens; include half its depth.
    var dist = Math.max(distV, distH) + d * 0.30;
    var camL = [cl.x, cy + 0.06, cl.z + dist];
    var tgtL = [cl.x, cy, cl.z];
    return { pos: localPoint(room, camL[0], camL[1], camL[2]), target: localPoint(room, tgtL[0], tgtL[1], tgtL[2]),
      fov: fov, far: 80, mode: 'presentation', viewKey: 'presentation' };
  }
  A.prototype._aptDesiredCamera = function () {
    var self = this, L = layout(), camCfg = (L && L.camera) || {};
    var aspect = (this.camera && this.camera.aspect) || 0.75;
    var mode = this.apartmentCameraMode || 'auto';
    var primRoom = this.primaryRoom || roomForScene(this.sceneName);
    var compRoom = this.compRoom || roomForScene(this.sceneName);
    var pa = pointOfActor(this), ca = pointOfActor(this.companion);
    var pBounds = boundsForActor(this, this), cBounds = boundsForActor(this, this.companion);
    if (this.presentationMode) {
      var pb0 = pBounds || { minX: pa.x - .4, maxX: pa.x + .4, minY: 0, maxY: 1.95, minZ: pa.z - .4, maxZ: pa.z + .4 };
      return presentationDesired(this, pb0, worldToLocalPoint(primRoom, this.root ? this.root.position.x : pa.x, this.root ? this.root.position.z : pa.z), primRoom);
    }
    if (mode === 'overview') return overviewDesired(this, aspect);
    var shared = !!(this.duo && (this.duo.pairId || this._pairSync) && this.compAction);
    var actorKey = 'primary', room = primRoom, actor = this, bounds = pBounds;
    if (mode === 'follow_companion' && this.companion && this.companion.root) { actorKey = 'companion'; actor = this.companion; room = compRoom; bounds = cBounds; }
    var fr = this.apartmentFocusRoom || primRoom;
    if (mode === 'fixed_room') {
      var inPrim = this.primaryRoom === fr, inComp = this.compRoom === fr && this.companion && this.companion.root;
      if (inPrim && inComp) { shared = true; room = fr; }
      else if (inComp && !inPrim) { actorKey = 'companion'; actor = this.companion; room = fr; bounds = cBounds; }
      else if (inPrim) { room = fr; }
      mode = 'fixed_room';
    }
    if (shared && this.companion && this.companion.root && (this.primaryRoom === this.compRoom || mode === 'fixed_room')) {
      room = this.primaryRoom || primRoom;
      actorKey = 'primary'; actor = this; bounds = unionBounds(pBounds, cBounds) || pBounds;
    } else shared = false;
    if (!actor || !actor.root) {
      var fb = { pos: { x: pa.x, y: 1.6, z: pa.z + 3 }, target: { x: pa.x, y: 1, z: pa.z }, fov: 42, far: 80, mode: mode, viewKey: 'fallback' };
      return fb;
    }
    var clip = clipForActor(this, actorKey);
    var pose = poseNameFor(this, clip);
    var anchor = manualActor(this, actorKey, room, clip);
    if (!anchor && room === 'bathroom') anchor = bathAnchorFor(this, clip);
    if (!anchor && pose && /^(seat|folded|sofa_lie|bed_edge|bed_flat|bed_hang|bed_floor)$/.test(pose) && (room === 'living' || room === 'bedroom')) anchor = { key: pose };
    var rootW = actor.root.position;
    var rootLocal = worldToLocalPoint(room, rootW.x, rootW.z);
    var bcl = bounds ? worldToLocalPoint(room, (bounds.minX + bounds.maxX) / 2, (bounds.minZ + bounds.maxZ) / 2) : rootLocal;
    var bcy = bounds ? (bounds.minY + bounds.maxY) / 2 : 1.0;
    var walking = (actorKey === 'primary' ? this._aptWalking('primary') : this._aptWalking('companion'));
    if (walking) { anchor = null; pose = ''; }
    var actualRoom = this._aptRoomAtWorld(rootW.x, rootW.z);
    if (mode !== 'overview' && actualRoom && actualRoom !== 'hallway' && actualRoom !== room && (walking || mode !== 'fixed_room')) {
      room = actualRoom;
      rootLocal = worldToLocalPoint(room, rootW.x, rootW.z);
      if (bounds) {
        bcl = worldToLocalPoint(room, (bounds.minX + bounds.maxX) / 2, (bounds.minZ + bounds.maxZ) / 2);
      }
    }
    if (walking && actualRoom === 'hallway') {
      // Corridor follow: keep a full-body distance along the hallway axis and
      // flip to the other side near the ends instead of clamping onto the avatar.
      var far = 80;
      var c0 = L.corridor || { x0: -15.5, x1: 10.1, z0: 4.4, z1: 6.2, hallZ: 5.3 };
      var side = (rootW.x + 3.2 <= c0.x1 - 0.4) ? 1 : -1;
      var hCx = clamp(rootW.x + side * 3.2, c0.x0 + 0.45, c0.x1 - 0.45);
      var hCz = clamp((Number(c0.hallZ) || (c0.z0 + c0.z1) / 2) + 0.25, c0.z0 + 0.30, c0.z1 - 0.30);
      return { pos: { x: hCx, y: 1.85, z: hCz }, target: { x: rootW.x, y: Math.max(0.95, rootW.y + 1.0), z: rootW.z },
        fov: 48, far: far, mode: mode, viewKey: 'hallway', walking: true };
    }
    var view = roomViewSpec(this, room, actorKey, rootLocal, bcl, bcy, clip, pose, anchor);
    if (!view) {
      if (room === 'kitchen') view = { viewKey: 'kitchen:default', camLocal: [3.25, 1.78, 1.27], targetLocal: [rootLocal.x, 0.97, rootLocal.z], fov: 48 };
      else view = { viewKey: room + ':follow', follow: true, offset: [0.15, 0.35, 3.0], targetHeight: 1.0, fov: 44 };
    }
    if (shared) {
      var prW = this.root.position, crW = this.companion && this.companion.root ? this.companion.root.position : prW;
      var prL = worldToLocalPoint(room, prW.x, prW.z), crL = worldToLocalPoint(room, crW.x, crW.z);
      var cxL = (prL.x + crL.x) / 2, czL = (prL.z + crL.z) / 2;
      var sep = Math.hypot(prL.x - crL.x, prL.z - crL.z);
      if (room === 'sauna') view = { viewKey: 'sauna:bench_pair', cam: [cxL + 0.28, 1.28, czL + 3.05], target: [cxL, 0.88, czL], fov: 44 };
      else if (room === 'living') view = { viewKey: 'living:pair', cam: [cxL + 0.15, 1.20, czL + Math.max(3.0, 2.6 + sep * 0.85)], target: [cxL, 0.80, czL], fov: 44 };
      else if (room === 'bedroom') view = { viewKey: 'bedroom:pair', cam: [cxL + 1.95, 1.32, czL + Math.max(2.45, 2.0 + sep * 0.8)], target: [cxL, 0.76, czL], fov: 46 };
      else if (room === 'kitchen') view = { viewKey: 'kitchen:pair', cam: [Math.min(3.6, cxL + 1.0), 1.42, 1.28], target: [cxL, 0.92, czL], fov: 48 };
      else if (room === 'study') view = { viewKey: 'study:pair', cam: [cxL + 1.75, 1.32, czL + 1.28], target: [cxL, 0.88, czL], fov: 48 };
      else if (room === 'fitness') view = { viewKey: 'fitness:pair', cam: [cxL, 1.40, 2.05], target: [cxL, 1.0, czL], fov: 62 };
      else if (room === 'bathroom') view = { viewKey: 'bathroom:pair', cam: [cxL, 1.35, 2.88], target: [cxL, 0.95, czL], fov: 46 };
      else view = { viewKey: room + ':pair', follow: true, offset: [0.15, 0.65, 3.4], targetHeight: 1.0, fov: 44 };
      if (!view.follow) {
        var scW = localPoint(room, view.cam[0], view.cam[1], view.cam[2]);
        var stW = localPoint(room, view.target[0], view.target[1], view.target[2]);
        var reqS = measureActorsFov(scW, stW, [this, this.companion], 0.82, 0.80, aspect);
        var fovS = Math.max(view.fov, Math.min(78, reqS));
        return { pos: scW, target: stW, fov: fovS, far: 120, mode: mode, viewKey: view.viewKey, bounds: bounds };
      }
    }
    if (view.follow) {
      var cw = rootW;
      var th = view.targetHeight != null ? view.targetHeight : 1.0;
      // Use the stable root position rather than per-frame bounds to avoid vertical jitter.
      var tgt = { x: cw.x, y: Math.max(0.4, rootW.y + th), z: cw.z };
      if (room === 'living' || room === 'bedroom' || room === 'fitness' || room === 'bathroom') {
        // target y for bedroom/sofa seated/lying uses body height class
        if (pose === 'seat' || pose === 'folded') tgt.y = rootW.y + 0.76;
        else if (pose === 'bed_edge' || pose === 'bed_flat' || pose === 'bed_hang' || pose === 'bed_floor' || pose === 'sofa_lie') tgt.y = rootW.y + 0.62;
      }
      var off = view.offset;
      var camLocal = [rootLocal.x + off[0], tgt.y + off[1], rootLocal.z + off[2]];
      var camL = [camLocal[0], camLocal[1], camLocal[2]];
      var rdF = roomDef(room), bd = rdF.bounds_local;
      if (bd) {
        var margin = 0.16;
        var yawF = Number(rdF.yaw) || 0;
        var yawAbs = Math.abs(yawF);
        var frontFacing = yawAbs < 0.05 || Math.abs(yawAbs - Math.PI) < 0.05;
        var cx = clamp(camL[0], bd.x0 + margin, bd.x1 - margin);
        var cz = camL[2], wallZ = bd.z1;
        if (frontFacing && cz > wallZ - margin) {
          var doorF = null; (L.doors || []).forEach(function (d) { if (d.room === room) doorF = d; });
          var cor = L.corridor || { z0: 4.4, z1: 6.2 };
          var offZ = Number((rdF.offset || {}).z) || 0;
          var maxCz = (yawAbs < 0.05) ? (cor.z1 - offZ - 0.12) : (offZ - cor.z0 - 0.12);
          var openL = null;
          if (doorF && doorF.opening) {
            var wA = Math.min(doorF.opening[0], doorF.opening[1]);
            var wB = Math.max(doorF.opening[0], doorF.opening[1]);
            var lA = worldToLocalPoint(room, wA, rootW.z).x;
            var lB = worldToLocalPoint(room, wB, rootW.z).x;
            openL = [Math.min(lA, lB), Math.max(lA, lB)];
          }
          var allowZ = Math.min(cz, maxCz), okDoor = false;
          if (openL && wallZ > rootLocal.z + 0.02 && allowZ > wallZ) {
            // Map camera x at the wall plane and clamp it into the real doorway.
            var ff = (wallZ - rootLocal.z) / (allowZ - rootLocal.z);
            var lo = openL[0] + 0.14, hi = openL[1] - 0.14;
            var xw = rootLocal.x + (cx - rootLocal.x) * ff;
            if (ff > 0.03) {
              if (xw < lo) cx = rootLocal.x + (lo - rootLocal.x) / ff;
              else if (xw > hi) cx = rootLocal.x + (hi - rootLocal.x) / ff;
              xw = rootLocal.x + (cx - rootLocal.x) * ff;
              okDoor = xw >= lo - 1e-3 && xw <= hi + 1e-3;
            }
          }
          if (okDoor) cz = allowZ; else cz = wallZ - margin;
          camL[0] = clamp(cx, bd.x0 + margin, bd.x1 - margin);
          camL[2] = Math.max(bd.z0 + margin, Math.min(cz, bd.z1 + 2.2));
        } else {
          camL[0] = clamp(camL[0], bd.x0 + margin, bd.x1 - margin);
          camL[2] = clamp(camL[2], bd.z0 + margin, bd.z1 - margin);
        }
      }
      var camWorld = localPoint(room, camL[0], camL[1], camL[2]);
      var fovF = view.fov || 42;
      var reqF = measureActorsFov(camWorld, tgt, [actor], 0.84, 0.80, aspect);
      if (isFinite(reqF) && reqF > fovF) fovF = Math.min(78, reqF + 1.0);
      return { pos: camWorld, target: tgt, fov: fovF, far: 120, mode: mode, viewKey: view.viewKey, walking: walking };
    }
    // Anchored / fixed room-local camera preset.
    var cacheKey = [room, actorKey, view.viewKey, clip, shared ? 'pair' : 'single'].join('|');
    var cache = this._aptViewCache;
    if (!cache || cache.key !== cacheKey) {
      var camW = localPoint(room, view.camLocal[0], view.camLocal[1], view.camLocal[2]);
      var tgtW = localPoint(room, view.targetLocal[0], view.targetLocal[1], view.targetLocal[2]);
      cache = this._aptViewCache = { key: cacheKey, camLocal: view.camLocal.slice(), targetLocal: view.targetLocal.slice(),
        fov: view.fov || 42, viewKey: view.viewKey };
    }
    var camW2 = localPoint(room, cache.camLocal[0], cache.camLocal[1], cache.camLocal[2]);
    var tgtW2 = localPoint(room, cache.targetLocal[0], cache.targetLocal[1], cache.targetLocal[2]);
    var fovA = cache.fov;
    var fitActors = shared && this.companion ? [this, this.companion] : [actor];
    var reqA = measureActorsFov(camW2, tgtW2, fitActors, 0.84, 0.80, aspect);
    if (isFinite(reqA)) {
      var need = Math.min(70, reqA + 1.0);
      if (need > cache.fov + 0.4) { cache.fov = need; fovA = need; }
    }
    return { pos: camW2, target: tgtW2, fov: fovA, far: 120, mode: mode, viewKey: cache.viewKey, bounds: bounds };
  };

  A.prototype._aptApplyCamera = function (force) {
    if (!this.apartmentMode || !this.camera) return;
    if (this._syncCanvasSize && this._syncCanvasSize(false)) force = true;
    var want = this._aptDesiredCamera();
    var now = nowS();
    var dt = this._aptCamLastT ? clamp(now - this._aptCamLastT, 0.001, 0.25) : 0.016;
    this._aptCamLastT = now;
    var smooth = Number((layout().camera || {}).smoothing || 3.6);
    var snap = !this._aptCamPos || this._aptCamPos.x == null || !this._aptCamTarget ||
      Math.hypot(want.target.x - this._aptCamTarget.x, want.target.y - this._aptCamTarget.y, want.target.z - this._aptCamTarget.z) > 3.5;
    if (snap) {
      this._aptCamPos = { x: want.pos.x, y: want.pos.y, z: want.pos.z };
      this._aptCamTarget = { x: want.target.x, y: want.target.y, z: want.target.z };
      this._aptFov = want.fov;
    } else {
      var rate = Math.max(8.0, smooth * 2.0);
      var k = 1 - Math.exp(-dt * rate);
      var dx = want.pos.x - this._aptCamPos.x, dy = want.pos.y - this._aptCamPos.y, dz = want.pos.z - this._aptCamPos.z;
      var maxMove = 22.0 * dt, dlen = Math.hypot(dx, dy, dz), kp = k;
      if (dlen * k > maxMove && dlen > 1e-4) kp = maxMove / dlen;
      this._aptCamPos.x += dx * kp; this._aptCamPos.y += dy * kp; this._aptCamPos.z += dz * kp;
      var tx = want.target.x - this._aptCamTarget.x, ty = want.target.y - this._aptCamTarget.y, tz = want.target.z - this._aptCamTarget.z;
      var tmax = 20.0 * dt, tlen = Math.hypot(tx, ty, tz), kt = k;
      if (tlen * k > tmax && tlen > 1e-4) kt = tmax / tlen;
      this._aptCamTarget.x += tx * kt; this._aptCamTarget.y += ty * kt; this._aptCamTarget.z += tz * kt;
      var fk = 1 - Math.exp(-dt * 8.0);
      this._aptFov += (want.fov - this._aptFov) * fk;
    }
    this._aptCameraModeEffective = want.mode;
    this._aptCameraViewKey = want.viewKey || '';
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
    if (this.scene.background && this.scene.background.isColor) this.scene.background.set(this.presentationMode ? '#000000' : (p.bg || '#c8d9e6'));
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
