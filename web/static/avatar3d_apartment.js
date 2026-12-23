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
  var origFitCamera = A.prototype._fitCamera;
  var origHomeCamera = A.prototype._homeCamera;

  // Base grounding computes its studio camera every frame.  In apartment mode
  // the apartment camera controller is the only writer; otherwise the studio
  // camera flashing through before _aptApplyCamera caused visible jitter and
  // timing-sensitive camera jumps.
  A.prototype._fitCamera = function () {
    if (this.apartmentMode) return;
    return origFitCamera.apply(this, arguments);
  };
  A.prototype._homeCamera = function () {
    if (this.apartmentMode) return;
    return origHomeCamera.apply(this, arguments);
  };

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
      var open = [[0, start[0], start[1]]], gs = {}, came = {}, closed = {};
      gs[sk] = 0;
      // Orthogonal neighbours only: every adjacent grid-centre segment stays
      // inside the clearance grid; `simplify()` adds clear diagonal shortcuts.
      var dirs = [[1,0,1],[-1,0,1],[0,1,1],[0,-1,1]];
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
      while (open.length && guard++ < 220000) {
        var cur = pop(), cx = cur[1], cz = cur[2], ck = cx + ',' + cz;
        if (closed[ck]) continue;
        closed[ck] = 1;
        if (ck === goalKey) { found = true; break; }
        var base = gs[ck];
        for (var d = 0; d < dirs.length; d++) {
          var nx2 = cx + dirs[d][0], nz2 = cz + dirs[d][1];
          if (!isWalkCell(nx2, nz2)) continue;
          var cp0 = center(cx, cz), cp1 = center(nx2, nz2);
          // Reject a grid step whose connecting segment would clip clearance /
          // furniture.  Without this check some valid cells produced a raw
          // path whose simplified route failed the final safety check and made
          // planRoute() return null for whole bedroom/corridor regions.
          if (!lineClear(cp0[0], cp0[1], cp1[0], cp1[1])) continue;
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
      function packRoute(ptsIn) {
        var sp = simplify(ptsIn), cl = [];
        sp.forEach(function (p) {
          // Keep full precision: rounding boundary-clear cell centres can push
          // a tangent segment outside the clearance radius and falsely fail
          // the final safety check.
          var q = [p[0], p[1]];
          if (!cl.length || Math.hypot(q[0] - cl[cl.length - 1][0], q[1] - cl[cl.length - 1][1]) > 1e-4) cl.push(q);
        });
        for (var ci = 0; ci < cl.length - 1; ci++) {
          if (!lineClear(cl[ci][0], cl[ci][1], cl[ci + 1][0], cl[ci + 1][1])) return null;
        }
        return cl;
      }
      var clean = packRoute(pts);
      if (!clean) {
        // Safety fallback: breadth-first search over the clearance grid with
        // explicit lineClear checks per edge.  Some tight room pockets can make
        // the simplified A* candidate invalid; never drop the whole route.
        var bq = [sc], bprev = {}, bseen = {}, bhead = 0, bfound = false;
        bseen[sc[0] + ',' + sc[1]] = 1;
        var bdirs = [[1, 0], [-1, 0], [0, 1], [0, -1]];
        while (bhead < bq.length && !bfound) {
          var bc = bq[bhead++], bcp = center(bc[0], bc[1]);
          for (var bd = 0; bd < 4; bd++) {
            var bnx = bc[0] + bdirs[bd][0], bnz = bc[1] + bdirs[bd][1], bnk = bnx + ',' + bnz;
            if (bseen[bnk] || !isWalkCell(bnx, bnz)) continue;
            var bnp = center(bnx, bnz);
            if (!lineClear(bcp[0], bcp[1], bnp[0], bnp[1])) continue;
            bseen[bnk] = 1; bprev[bnk] = bc; bq.push([bnx, bnz]);
            if (bnx === tc[0] && bnz === tc[1]) { bfound = true; break; }
          }
        }
        if (bfound) {
          var bcells = [], bck = tc[0] + ',' + tc[1];
          while (bck) { var bparts = bck.split(','); bcells.push([Number(bparts[0]), Number(bparts[1])]);
            if (bck === sc[0] + ',' + sc[1]) break; var bp = bprev[bck]; if (!bp) break; bck = bp[0] + ',' + bp[1]; }
          bcells.reverse();
          var bpts = bcells.map(function (c) { return center(c[0], c[1]); });
          if (walkable(sx, sz) && lineClear(sx, sz, bpts[0][0], bpts[0][1])) bpts.unshift([sx, sz]);
          var bEX = walkable(routeTx, routeTz) && lineClear(bpts[bpts.length - 1][0], bpts[bpts.length - 1][1], routeTx, routeTz);
          if (bEX) bpts.push([routeTx, routeTz]);
          clean = packRoute(bpts);
          if (!clean) return null;
          exactTarget = !!bEX;
        } else return null;
      }
      var len = 0; for (var j = 1; j < clean.length; j++) len += Math.hypot(clean[j][0] - clean[j - 1][0], clean[j][1] - clean[j - 1][1]);
      var wcfg = walk, wn = wcfg.normal || {};
      var baseSpeed = Number(wcfg.speed || wn.speed || 1.357), rate = Number(wcfg.rate || wn.rate || 1);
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
  function placeShowerGroup(client) {
    var g = client.showerGroup; if (!g) return;
    var SX = -0.88, SZ = 0.46;
    if (client.apartmentMode) {
      var rd = roomDef('bathroom'), th = Number(rd.yaw) || 0;
      var ox = Number((rd.offset || {}).x) || 0, oz = Number((rd.offset || {}).z) || 0;
      var wx = SX * Math.cos(th) + SZ * Math.sin(th), wz = -SX * Math.sin(th) + SZ * Math.cos(th);
      g.position.set(ox + wx, 0, oz + wz);
      g.rotation.set(0, th, 0);
    } else {
      g.position.set(SX, 0, SZ);
      g.rotation.set(0, 0, 0);
    }
  }
  function placeAllRoomGroups(client) {
    ['living', 'sofa', 'bedroom', 'kitchen', 'study', 'sauna', 'fitness', 'bathroom'].forEach(function (gid) {
      placeRoomGroup.call(client, gid);
    });
    placeShowerGroup(client);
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

  A.prototype._aptTuneMaterials = function () {
    var T = root.THREE; if (!T) return 0;
    var self = this, tuned = 0;
    function visit(obj) {
      if (!obj) return;
      obj.traverse(function (o) {
        if (!o.isMesh || o.isSkinnedMesh) return;
        var mats = Array.isArray(o.material) ? o.material : [o.material];
        mats.forEach(function (m) {
          if (!m || !m.transparent) return;
          if (m.depthWrite) { m.depthWrite = false; m.needsUpdate = true; tuned++; }
          m.depthTest = true;
          // Stable transparent ordering: opaque pass first, then regular glass/
          // water sorted by depth; explicit effect layers keep their higher order.
          if (!m.renderOrder) { m.renderOrder = 1; }
        });
      });
    }
    Object.keys(this.sceneGroups || {}).forEach(function (gid) {
      if (gid !== 'studio') visit(self.sceneGroups[gid]);
    });
    if (this._apartmentShell && this._apartmentShell.group) visit(this._apartmentShell.group);
    this._aptMaterialsTuned = tuned;
    return tuned;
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
      this._aptCamPos = null; this._aptCamTarget = null; this._aptStableRoom = ''; this._aptCamPath = null; this._aptReady = false; this._aptStableSince = 0;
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
      this._aptTuneMaterials();
      this._aptVisibility();
      this._aptApplyCamera(true);
      this.camera.far = Math.max(160, Number((L.camera && L.camera.overview && L.camera.overview.far) || 160));
      this.camera.updateProjectionMatrix();
    } else {
      this.apartmentMode = false;
      this._aptStableRoom = ''; this._aptCamPath = null; this._aptLastApplyWall = 0; this._aptReady = false; this._aptStableSince = 0;
      this.walkState = null; this.compWalkState = null;
      this._aptBlendPrimary = null; this._aptBlendCompanion = null;
      Object.keys(this.sceneGroups || {}).forEach(function (gid) {
        var g = this.sceneGroups[gid]; if (!g) return;
        g.position.set(0, 0, 0); g.rotation.set(0, 0, 0); g.visible = false;
      }, this);
      if (this._apartmentShell) this._apartmentShell.group.visible = false;
      if (this.showerGroup) { this.showerGroup.position.set(-0.88, 0, 0.46); this.showerGroup.rotation.set(0, 0, 0); }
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

  A.prototype._aptPlaceShower = function () { placeShowerGroup(this); };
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
    var self = this;
    var pActual = (this.root && this._aptRoomAtWorld) ? (this._aptRoomAtWorld(this.root.position.x, this.root.position.z) || primRoom) : primRoom;
    var cActual = (this.companion && this.companion.root && this._aptRoomAtWorld)
      ? (this._aptRoomAtWorld(this.companion.root.position.x, this.companion.root.position.z) || compRoom) : compRoom;
    if (this.presentationMode) {
      // MATEO VIEW: calm full-body presentation on a pure black background.
      return list;
    }
    var shared = !!(this.duo && (this.duo.pairId || this._pairSync) && this.compAction);
    if (mode === 'overview') {
      (layout().room_order || []).forEach(add); add('hallway');
    } else if (mode === 'follow_companion') {
      add(cActual); add('hallway');
    } else if (mode === 'fixed_room') {
      add(this.apartmentFocusRoom || primRoom); add(pActual); add(cActual); add('hallway');
    } else if (mode === 'follow_primary') {
      add(pActual); add('hallway');
      // Keep another resident's actual room loaded so they remain part of the
      // persistent flat instead of disappearing when the camera focuses primary.
      if (this.companion && this.companion.root && cActual && cActual !== 'hallway') add(cActual);
    } else { // auto
      if (shared) { add(pActual); add(cActual); add('hallway'); }
      else {
        add(pActual); add('hallway');
        // Persistent residential world: companion's real room stays rendered
        // (and logically simulated) even while primary is elsewhere.
        if (this.companion && this.companion.root && cActual && cActual !== 'hallway') add(cActual);
        if (this.compAction && cActual === pActual) add(cActual);
      }
    }
    // Keep furnishings visible through the two wide openings during a crossing.
    if (!this._propLow && pActual === 'hallway' && mode !== 'overview') {
      if (this.root.position.x < -5.0) add('kitchen');
      if (this.root.position.x > -5.5) add('living');
    }
    // Additional residents stay loaded/visible in their actual room (simplified
    // proxies on resource-constrained devices; state is kept in the world model).
    try {
      if (this.options && this.options.getResidentActors) {
        var rms = this.options.getResidentActors() || [];
        var rcap = this._propLow ? 1 : 3;
        for (var rmi = 0; rmi < Math.min(rcap, rms.length); rmi++) if (rms[rmi] && rms[rmi].room) add(rms[rmi].room);
      }
    } catch (e0) {}
    // Camera room must always be visible, whichever room it currently occupies.
    var camR = (this._aptCamPos && this._aptRoomAtWorld) ? this._aptRoomAtWorld(this._aptCamPos.x, this._aptCamPos.z) : '';
    if (camR) add(camR);
    // Keep rooms visible while an actor is walking into/out of them (avoid pop-in).
    var ws = this.walkState, cws = this.compWalkState;
    if (ws && ws.active) { add(ws.fromRoom); add(ws.toRoom); add('hallway'); }
    if (cws && cws.active) { add(cws.fromRoom); add(cws.toRoom); add('hallway'); }
    return list;
  };
  function adaptiveAutoWalk(self) { return (self.apartmentCameraMode || 'auto') === 'auto'; }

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
    var pActualRoom = (this.root && this._aptRoomAtWorld) ? (this._aptRoomAtWorld(this.root.position.x, this.root.position.z) || primRoom) : primRoom;
    var cActualRoom = (this.companion && this.companion.root && this._aptRoomAtWorld)
      ? (this._aptRoomAtWorld(this.companion.root.position.x, this.companion.root.position.z) || compRoom) : compRoom;
    if (this.root) this.root.visible = !!(this.apartmentMode && vis.indexOf(pActualRoom) >= 0);
    if (this.companion && this.companion.root) {
      // The companion stays visible in its real room whenever that room is in
      // view; it never disappears merely because the camera follows primary.
      this.companion.root.visible = !!(this.apartmentMode && !this.presentationMode && this.duo && this.duo.active && vis.indexOf(cActualRoom) >= 0);
    }
    // If a room fixture was hidden only to clear the camera view, keep it hidden
    // solely while that camera remains active; room switches/public visibility restore it below.
    if (this._aptConcealed && this._aptConcealed.length) {
      for (var ci = 0; ci < this._aptConcealed.length; ci++) {
        var cm = this._aptConcealed[ci];
        if (!cm) continue;
        if (!aptMeshVisible(cm.parent || cm)) { cm.visible = false; }
      }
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
    var before = p.clone();
    p.x = b.fromX + (p.x - b.fromX) * su;
    p.y = b.fromY + (p.y - b.fromY) * su;
    p.z = b.fromZ + (p.z - b.fromZ) * su;
    // Camera bounds must follow the blended world position, including arrival.
    var box = actor._lastBounds;
    if (box) {
      box.minX += p.x - before.x; box.maxX += p.x - before.x;
      box.minY += p.y - before.y; box.maxY += p.y - before.y;
      box.minZ += p.z - before.z; box.maxZ += p.z - before.z;
    }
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
      speed: Number(opts.speed || ((walkCfg.speed || (walkCfg.normal && walkCfg.normal.speed) || 1.357) * (Number(opts.rate || walkCfg.rate || (walkCfg.normal && walkCfg.normal.rate) || 1)))),
      rate: Number(opts.rate || walkCfg.rate || (walkCfg.normal && walkCfg.normal.rate) || 1),
      clip: opts.walkClip || (walkCfg.normal && walkCfg.normal.clip) || 'a2_gehstil_03',
      standClip: walkCfg.stand_clip || 'stand',
      turnRate: Number(walkCfg.turn_rate_rad_s || 4.2), epsilon: Number(walkCfg.arrive_epsilon || 0.06),
      phase: standS > 0.02 ? 'stand_up' : 'walk', phaseStart: now, phaseEnd: now + standS,
      start: now, clipStart: now, _force: true, onArrive: opts.onArrive || null,
      fromXBeforeBlend: startX, fromZBeforeBlend: startZ, fromYawBeforeBlend: startYaw,
      activityId: opts.activityId || '', room: fromRoom, walked: 0, mixer: actor.mixer, mixerTime: actor.mixer && actor.mixer.time,
      _camSide: 0,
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

  // A walking translation is only allowed while an actual non-static walk clip is
  // playing with visible weight. If the clip/library is still loading or the mixer
  // is paused, the avatar waits instead of gliding in a standing pose.
  function walkClipFor(actor, ws) {
    if (ws.phase === 'stand_up') return ws.standClip;
    var clips = actor && actor.clipMap;
    var choices = [ws.clip, 'a2_gehstil_03'];
    return choices.find(function (name) { return clips && clips[name]; }) || 'stand';
  }
  function aptWalkAnimReady(actor, ws) {
    if (!actor || !actor.action) return false;
    var act = actor.action;
    if (act.paused || act.enabled === false) return false;
    if (!(Number(act.timeScale) > 0)) return false;
    if (act.isRunning && !act.isRunning()) return false;
    var w = act.getEffectiveWeight ? act.getEffectiveWeight() : (act.weight || 0);
    if (!(w > 0.08)) return false;
    var clip = String(actor.currentClip || '');
    if (!clip || clip === 'stand' || clip !== walkClipFor(actor, ws)) return false;
    return true;
  }
  A.prototype._aptStepWalks = function () {
    var now = nowS();
    var self = this;
    ['primary', 'companion'].forEach(function (key) {
      var ws = key === 'companion' ? self.compWalkState : self.walkState;
      if (!ws || !ws.active) return;
      // Grounding can run repeatedly between animation frames.
      var actorNow = key === 'companion' ? self.companion : self;
      var mixer = actorNow && actorNow.mixer;
      var dt = mixer && mixer === ws.mixer ? mixer.time - ws.mixerTime : 0;
      ws.mixer = mixer;
      ws.mixerTime = mixer && mixer.time;
      if (ws.phase === 'stand_up') {
        if (now >= ws.phaseEnd) { ws.phase = 'walk'; ws.phaseStart = now; ws.clipStart = now; ws._force = true; }
        return;
      }
      if (!(dt > 0) || !aptWalkAnimReady(actorNow, ws)) return;
      var remain = ws.speed * dt;
      var turnBudget = ws.turnRate * dt;
      var guard = 0;
      while (remain > 1e-5 && ws.idx < ws.route.length && guard++ < 8) {
        var p = ws.route[ws.idx];
        var dx = p.x - ws.x, dz = p.z - ws.z;
        var d = Math.sqrt(dx * dx + dz * dz);
        if (d < 0.0001) { ws.idx++; continue; }
        var desired = Math.atan2(dx, dz);
        var dyaw = desired - ws.yaw;
        while (dyaw > Math.PI) dyaw -= Math.PI * 2; while (dyaw < -Math.PI) dyaw += Math.PI * 2;
        var turn = clamp(dyaw, -turnBudget, turnBudget);
        ws.yaw += turn;
        turnBudget -= Math.abs(turn);
        // No backward translation while turning towards the next segment.
        remain *= Math.max(0, Math.cos(dyaw - turn));
        while (ws.yaw > Math.PI) ws.yaw -= Math.PI * 2; while (ws.yaw < -Math.PI) ws.yaw += Math.PI * 2;
        if (d <= remain + 0.0001) {
          ws.x = p.x; ws.z = p.z; ws.walked += d; remain -= d; ws.idx++;
        } else {
          ws.x += (dx / d) * remain; ws.z += (dz / d) * remain; ws.walked += remain; remain = 0;
        }
      }
      if (ws.idx >= ws.route.length) {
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
      var clip = walkClipFor(this, ws);
      var t = Math.max(0, nowS() - (ws.phase === 'stand_up' ? ws.phaseStart : ws.clipStart));
      var fr = !!ws._force; ws._force = false;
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
      var clip = walkClipFor(this.companion, ws);
      var t = Math.max(0, nowS() - (ws.phase === 'stand_up' ? ws.phaseStart : ws.clipStart));
      var fr = !!ws._force; ws._force = false;
      var comp = this.companion;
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
      this.root.position.x = this.root.position.z = 0;
      this.root.rotation.y = 0;
      this.root.updateMatrixWorld(true);
    }
    var walking = this._aptWalking('primary') && this.walkState && this.walkState.phase === 'walk';
    var savedScene = this.sceneName;
    if (walking) {
      // Ground the actual walk clip as a neutral free-floor pose so room
      // transformations can never lift or tilt the walking feet.
      this._homeActive = false;
      this._groundYOverride = Number((layout() || {}).floorY != null ? layout().floorY : 0.0155);
      this.sceneName = '__apt_walk__';
      try { origGround.call(this); } finally {
        this.sceneName = savedScene;
        this._groundYOverride = null;
      }
    } else {
      origGround.call(this);
    }
    var freeFloor = !walking && this._homeActive && !this._bathAnchorCurrent && !this._sceneAnchorCurrent
      && poseNameFor(this, this.currentClip) === 'floor';
    if (!walking && this.root && (freeFloor || (!this._homeActive && !this._bathAnchorCurrent && !this._sceneAnchorCurrent))
        && this._aptAnchors && this._aptAnchors.primary) {
      var aptA = freeFloor ? (this._aptAnchors.primary || defaultAnchor(room)) : this._aptAnchors.primary;
      var ax = Number(aptA && aptA.x) || 0, az = Number(aptA && aptA.z) || 0;
      this.root.position.x += ax; this.root.position.z += az;
      if (this._lastBounds) {
        this._lastBounds.minX += ax; this._lastBounds.maxX += ax;
        this._lastBounds.minZ += az; this._lastBounds.maxZ += az;
      }
      if (freeFloor) this._homeActive = false;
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
    var cwalking = this._aptWalking('companion') && this.compWalkState && this.compWalkState.phase === 'walk';
    if (cwalking) {
      this._homeActive = false;
      this._groundYOverride = Number((layout() || {}).floorY != null ? layout().floorY : 0.0155);
      this.sceneName = '__apt_walk__';
      try { origGroundComp.call(this, comp, clip); } finally {
        this.sceneName = saved;
        this._groundYOverride = null;
      }
    } else {
      this.sceneName = cscene;
      try { origGroundComp.call(this, comp, clip); } finally { this.sceneName = saved; }
    }
    // Independent floor/standing companion in living/fitness/bedroom uses the
    // walked local anchor for free-floor clips. Furniture poses keep their
    // dedicated contact placements.
    var compFloor = !cwalking && this._homeActive && !this._sceneAnchorCurrentComp
      && poseNameFor(this, clip || (comp && comp.currentClip) || '') === 'floor';
    var compFree = !cwalking && !this._sceneAnchorCurrentComp && cscene !== 'bathroom'
      && (compFloor || (croom !== 'bathroom' && croom !== 'bedroom' && cscene !== 'sofa' && cscene !== 'bedroom'))
      && this._aptAnchors && this._aptAnchors.companion;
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
      if (compFloor) this._homeActive = false;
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
        if (dist < 1.02) {
          var rth = Number(roomDef(croom).yaw) || 0;
          var lx = 1.02, lz = 0.32;
          var wx = lx * Math.cos(rth) + lz * Math.sin(rth);
          var wz = -lx * Math.sin(rth) + lz * Math.cos(rth);
          var push = 1.02 - dist;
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
      } else if (kb === 'wc') {
        spec = { viewKey: 'bathroom:wc', cam: [0.20, 1.34, 1.20], target: [rx, 0.74, rz], fov: 50 };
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
  // -----------------------------------------------------------------------
  // v74: robust camera selection.  Every destination is derived from the
  // actor's actual world position/bounds; walking uses a trailing camera
  // along the route, settled states use verified room presets with automatic
  // visibility/occlusion fallbacks.  No stale view cache may pin the camera
  // to a previous room or to the corridor.
  // -----------------------------------------------------------------------
  function aptWorldBoundsCenter(b) {
    if (!b) return null;
    return { x: (b.minX + b.maxX) / 2, y: (b.minY + b.maxY) / 2, z: (b.minZ + b.maxZ) / 2 };
  }
  function aptLandmarks(actor, bounds, T) {
    var pts = [];
    if (actor && actor.bones) {
      ['b__Head__', 'b__Spine1__', 'b__Pelvis__', 'b__L_UpperArm__', 'b__R_UpperArm__', 'b__L_Calf__', 'b__R_Calf__', 'b__L_Foot__', 'b__R_Foot__', 'b__L_Hand__', 'b__R_Hand__'].forEach(function (name) {
        var bn = actor.bones[name]; if (!bn) return;
        var v = new T.Vector3(); bn.getWorldPosition(v);
        if (isFinite(v.x) && isFinite(v.y) && isFinite(v.z)) pts.push(v);
      });
    }
    if (!pts.length && bounds) {
      var y0 = bounds.minY, y1 = bounds.maxY, cx = (bounds.minX + bounds.maxX) / 2, cz = (bounds.minZ + bounds.maxZ) / 2;
      [y0, (y0 + y1) / 2, y1].forEach(function (y) { pts.push(new T.Vector3(cx, y, cz)); });
    }
    return pts;
  }
  function aptMeshVisible(obj) {
    var o = obj;
    while (o) { if (o.visible === false) return false; o = o.parent; }
    return true;
  }
  function aptOccluders(self, room) {
    var key = 'v75-all';
    if (self._aptOccluders && self._aptOccluders.key === key) return self._aptOccluders.meshes;
    var T = root.THREE; if (!T) return [];
    var roots = [];
    var gids = ['living', 'sofa', 'bedroom', 'kitchen', 'study', 'sauna', 'fitness', 'bathroom'];
    if (self.sceneGroups) {
      gids.forEach(function (gid) { if (self.sceneGroups[gid]) roots.push(self.sceneGroups[gid]); });
    }
    if (self._apartmentShell && self._apartmentShell.group) roots.push(self._apartmentShell.group);
    var meshes = [];
    roots.forEach(function (r) {
      r.traverse(function (o) {
        if (!o || !o.isMesh || o.isSkinnedMesh) return;
        if (!o.geometry || !o.geometry.attributes || !o.geometry.attributes.position) return;
        var m = Array.isArray(o.material) ? o.material[0] : o.material;
        if (!m || m.visible === false) return;
        if (m.transparent && (m.opacity == null || m.opacity < 0.58)) return;
        // Avatars/props never occlude themselves.
        var q = o.parent, skip = false;
        while (q) { if (q === self.root || (self.companion && q === self.companion.root)) { skip = true; break; } q = q.parent; }
        if (!skip) meshes.push(o);
      });
    });
    self._aptOccluders = { key: key, meshes: meshes };
    return meshes;
  }
  function aptFirstBlocker(T, ray, origin, point, meshes) {
    var dx = point.x - origin.x, dy = point.y - origin.y, dz = point.z - origin.z;
    var dist = Math.sqrt(dx * dx + dy * dy + dz * dz);
    if (dist < 0.18) return null;
    var dir = new T.Vector3(dx / dist, dy / dist, dz / dist);
    ray.set(origin, dir);
    ray.near = 0.07; ray.far = Math.max(0.12, dist - 0.12);
    for (var i = 0; i < meshes.length; i++) {
      var mesh = meshes[i];
      if (!aptMeshVisible(mesh)) continue;
      try {
        var hits = ray.intersectObject(mesh, false);
        for (var h = 0; h < hits.length; h++) {
          var hp = hits[h].point;
          if (!hp) continue;
          if (hp.y < 0.085) continue; // floor contact is not an occlusion
          if (hits[h].distance < dist - 0.10) return mesh;
        }
      } catch (e) { /* ignore non-raycastable decorative object */ }
    }
    return null;
  }
  function aptSegmentBlocked(T, ray, origin, point, meshes) {
    return !!aptFirstBlocker(T, ray, origin, point, meshes);
  }
  function aptCountBlocked(self, camW, actors, boundsList, room) {
    var T = root.THREE; if (!T) return 0;
    var meshes = aptOccluders(self, room);
    if (!meshes.length) return 0;
    var origin = new T.Vector3(camW.x, camW.y, camW.z), ray = new T.Raycaster();
    var blocked = 0;
    for (var ai = 0; ai < actors.length; ai++) {
      var pts = aptLandmarks(actors[ai], boundsList[ai], T);
      for (var pi = 0; pi < pts.length; pi++) {
        if (aptSegmentBlocked(T, ray, origin, pts[pi], meshes)) blocked++;
      }
    }
    return blocked;
  }
  function aptBlockersFor(self, camW, actors, boundsList) {
    var T = root.THREE; if (!T) return [];
    var meshes = aptOccluders(self, '');
    var origin = new T.Vector3(camW.x, camW.y, camW.z), ray = new T.Raycaster();
    var out = [];
    for (var ai = 0; ai < actors.length; ai++) {
      var pts = aptLandmarks(actors[ai], boundsList[ai], T);
      for (var pi = 0; pi < pts.length; pi++) {
        var m = aptFirstBlocker(T, ray, origin, pts[pi], meshes);
        if (m && out.indexOf(m) < 0) out.push(m);
      }
    }
    return out;
  }
  A.prototype._aptRestoreConcealed = function () {
    var arr = this._aptConcealed || [];
    for (var i = 0; i < arr.length; i++) {
      var m = arr[i];
      if (m && m.userData && m.userData.__aptCamHidden) {
        m.visible = true; m.userData.__aptCamHidden = false; m.userData.__aptCamHiddenAt = 0;
      }
    }
    this._aptConcealed = [];
  };
  // Occlusion hiding with hysteresis: never toggle the same wall/furniture on
  // and off every frame. New blockers are hidden immediately; cleared blockers
  // stay hidden for sustainMs so ray/mesh jitter cannot produce pop/flicker.
  A.prototype._aptConcealBlockers = function (blockers, sustainMs, now) {
    sustainMs = Number(sustainMs) || 0;
    now = now == null ? nowS() : now;
    var old = (this._aptConcealed || []).filter(function (m) { return m && m.userData && m.userData.__aptCamHidden; });
    var wanted = [];
    for (var i = 0; i < blockers.length && wanted.length < 30; i++) {
      var m = blockers[i];
      if (!m || m.isSkinnedMesh || wanted.indexOf(m) >= 0) continue;
      var q = m.parent, isActor = false;
      while (q) { if (q === this.root || (this.companion && q === this.companion.root)) { isActor = true; break; } q = q.parent; }
      if (isActor) continue;
      wanted.push(m);
    }
    var out = [];
    for (var j = 0; j < wanted.length; j++) {
      var m2 = wanted[j];
      if (!m2.userData) m2.userData = {};
      if (!m2.userData.__aptCamHidden) {
        m2.visible = false; m2.userData.__aptCamHidden = true; m2.userData.__aptCamHiddenAt = now;
      }
      out.push(m2);
    }
    for (var k = 0; k < old.length; k++) {
      var o = old[k];
      if (out.indexOf(o) >= 0) continue;
      if (sustainMs > 0 && o.userData && now - Number(o.userData.__aptCamHiddenAt || 0) < sustainMs) {
        out.push(o);
      } else {
        o.visible = true; o.userData.__aptCamHidden = false; o.userData.__aptCamHiddenAt = 0;
      }
    }
    this._aptConcealed = out;
    return out.length;
  };
  function aptDoorForRoom(L, room) {
    var door = null;
    ((L && L.doors) || []).forEach(function (d) { if (d.room === room) door = d; });
    return door;
  }
  function aptHallDoorAligned(self, camW, room, L) {
    var c = (L && L.corridor) || { x0: -15.5, x1: 10.1, z0: 4.4, z1: 6.2, hallZ: 5.3 };
    if (camW.z < c.z0 + 0.08 || camW.z > c.z1 - 0.08) return false;
    var door = aptDoorForRoom(L, room);
    if (!door || !door.opening) return false;
    var o0 = Math.min(door.opening[0], door.opening[1]) + 0.08;
    var o1 = Math.max(door.opening[0], door.opening[1]) - 0.08;
    if (o1 < o0) { o0 = o1 = (door.opening[0] + door.opening[1]) / 2; }
    return camW.x >= o0 && camW.x <= o1;
  }
  function aptCompanionBlocks(self, camW, targetW, actors, aspect, fovDeg) {
    var comp = self.companion;
    if (!comp || !comp.root || !comp.root.visible) return false;
    if (!aptMeshVisible(comp.root)) return false;
    for (var i = 0; i < actors.length; i++) if (actors[i] === comp) return false; // shared pair includes both
    if (self.duo && (self.duo.pairId || self._pairSync) && self.compAction) return false;
    var a0 = actors[0] && actors[0].root;
    if (!a0) return false;
    var room = self._aptRoomAtWorld ? self._aptRoomAtWorld(a0.position.x, a0.position.z) : '';
    var croom = self._aptRoomAtWorld ? self._aptRoomAtWorld(comp.root.position.x, comp.root.position.z) : '';
    if (room && croom && room !== croom) return false;
    var cx = comp.root.position.x, cz = comp.root.position.z;
    var vx = targetW.x - camW.x, vz = targetW.z - camW.z;
    var distT = Math.hypot(vx, vz);
    if (distT < 0.2) return false;
    var rx = cx - camW.x, rz = cz - camW.z;
    var distC = Math.hypot(rx, rz);
    if (distC < 0.95) return true; // camera would sit inside the companion
    var dot = rx * vx + rz * vz;
    if (dot <= 0) return false; // behind camera
    var ux = vx / distT, uz = vz / distT;
    var proj = rx * ux + rz * uz;
    var perp = Math.abs(rx * (-uz) + rz * ux);
    // Companion between camera and subject or inside the solo framing cone:
    var between = proj < distT - 0.12 && perp < 0.55 + 0.24 * distC;
    var halfH = Math.atan(Math.tan(((fovDeg || 50) * Math.PI / 360)) * (aspect || 1.3));
    var angDiff = Math.abs(Math.atan2(rx, rz) - Math.atan2(vx, vz));
    while (angDiff > Math.PI) angDiff = Math.abs(angDiff - Math.PI * 2);
    var radC = Math.atan2(0.48, Math.max(0.5, distC));
    var inCone = distC < distT + 1.2 && angDiff < halfH + radC;
    return between || inCone;
  }
  function aptCameraAllowedWalk(self, rooms, camW, targetW) {
    if (!camW || !isFinite(camW.x) || !isFinite(camW.y) || !isFinite(camW.z)) return false;
    if (camW.y < 0.68 || camW.y > 2.45) return false;
    if (Math.hypot(camW.x - targetW.x, camW.z - targetW.z) < 1.55) return false;
    var L = layout(); if (!L) return true;
    var obstacles = L.obstacles || [];
    for (var i = 0; i < obstacles.length; i++) {
      var ob = obstacles[i], m = 0.06;
      if (camW.x >= ob.x0 - m && camW.x <= ob.x1 + m && camW.z >= ob.z0 - m && camW.z <= ob.z1 + m) return false;
    }
    var rr = self._aptRoomAtWorld(camW.x, camW.z);
    if (!rr) return false;
    if (rr === 'hallway') {
      var ar = self._aptRoomAtWorld(targetW.x, targetW.z);
      if (ar && ar !== 'hallway') return aptHallDoorAligned(self, camW, ar, L);
      // Actor also in hallway: camera must stay inside the corridor.
      var c = L.corridor || { z0: 4.4, z1: 6.2 };
      return camW.z >= c.z0 + 0.18 && camW.z <= c.z1 - 0.18;
    }
    for (var j = 0; j < rooms.length; j++) if (rooms[j] && rr === rooms[j]) return true;
    return false;
  }
  function aptCameraAllowed(self, room, camW, targetW) {
    if (!camW || !isFinite(camW.x) || !isFinite(camW.y) || !isFinite(camW.z)) return false;
    if (camW.y < 0.68 || camW.y > 2.45) return false;
    var dx = camW.x - targetW.x, dz = camW.z - targetW.z;
    if (Math.hypot(dx, dz) < 0.82) return false;
    var L = layout(); if (!L) return true;
    var obstacles = L.obstacles || [];
    for (var i = 0; i < obstacles.length; i++) {
      var ob = obstacles[i], m = 0.06;
      if (camW.x >= ob.x0 - m && camW.x <= ob.x1 + m && camW.z >= ob.z0 - m && camW.z <= ob.z1 + m) return false;
    }
    var rr = self._aptRoomAtWorld(camW.x, camW.z);
    if (!rr) return false;
    if (room === 'hallway') return rr === 'hallway';
    if (rr === room) return true;
    if (rr === 'hallway') return aptHallDoorAligned(self, camW, room, L);
    return false;
  }
  function aptMaxNdc(self, camW, targetW, actors, boundsList, fovDeg, aspect) {
    var T = root.THREE; if (!T) return 0;
    var cam = self._aptProjCam;
    if (!cam) { cam = new T.PerspectiveCamera(45, aspect || 1, 0.05, 100); self._aptProjCam = cam; }
    cam.fov = fovDeg; cam.aspect = aspect || 1; cam.near = 0.05; cam.far = 100;
    cam.position.set(camW.x, camW.y, camW.z); cam.up.set(0, 1, 0);
    cam.lookAt(targetW.x, targetW.y, targetW.z);
    cam.updateMatrixWorld(true); cam.updateProjectionMatrix();
    var v = self._aptProjVec || (self._aptProjVec = new T.Vector3());
    var mx = 0;
    function check(pt) {
      v.copy(pt).project(cam);
      if (!isFinite(v.x) || !isFinite(v.y) || !isFinite(v.z) || v.z > 1.1) { mx = 99; return; }
      mx = Math.max(mx, Math.abs(v.x), Math.abs(v.y));
    }
    for (var ai = 0; ai < actors.length; ai++) {
      var pts = aptLandmarks(actors[ai], boundsList[ai], T);
      for (var pi = 0; pi < pts.length; pi++) check(pts[pi]);
      var b = boundsList[ai];
      if (b) {
        for (var xi = 0; xi < 2; xi++) for (var yi = 0; yi < 2; yi++) for (var zi = 0; zi < 2; zi++) {
          check(new T.Vector3(xi ? b.maxX : b.minX, yi ? b.maxY : b.minY, zi ? b.maxZ : b.minZ));
        }
      }
    }
    return mx;
  }
  function aptFitFov(self, camW, targetW, actors, aspect, maxFov) {
    var req = measureActorsFov(camW, targetW, actors, 0.86, 0.82, aspect);
    if (!isFinite(req) || req <= 0) req = 44;
    return Math.max(24, Math.min(maxFov || 84, req + 1.0));
  }
  function aptRotationDir(ws) {
    var yaw = Number(ws && ws.yaw) || 0;
    return { x: Math.sin(yaw), z: Math.cos(yaw) };
  }
  function aptTrailPoint(ws, dist) {
    var px = Number(ws.x) || 0, pz = Number(ws.z) || 0, remain = dist, idx = Math.min((ws.idx || 0) - 1, (ws.route || []).length - 1);
    while (remain > 1e-4 && idx >= 0) {
      var q = ws.route[idx];
      var dx = q.x - px, dz = q.z - pz, len = Math.sqrt(dx * dx + dz * dz);
      if (len < 1e-4) { idx--; continue; }
      if (len >= remain) return { x: px + dx / len * remain, z: pz + dz / len * remain };
      remain -= len; px = q.x; pz = q.z; idx--;
    }
    return { x: px, z: pz };
  }
  function aptWalkingCamera(self, actorKey, actor, bounds, aspect, mode) {
    var ws = actorKey === 'companion' ? self.compWalkState : self.walkState;
    if (!ws || !ws.active || ws.phase !== 'walk') return null;
    var T = root.THREE; if (!T) return null;
    var rootW = actor.root.position;
    var bUse = bounds || boundsForActor(self, actor);
    var center = aptWorldBoundsCenter(bUse) || { x: rootW.x, y: rootW.y + 1.0, z: rootW.z };
    var targetW = { x: center.x, y: Math.max(0.55, Math.min(1.32, center.y + 0.02)), z: center.z };
    var now = nowS();
    var camRoom = self._aptRoomAtWorld(rootW.x, rootW.z) || '';
    var cur = self._aptCamPos || { x: targetW.x, y: 1.6, z: targetW.z + 3.0 };
    var Lcfg = layout() || {}, corridor = Lcfg.corridor || { x0: -15.5, x1: 10.1, z0: 4.4, z1: 6.2, hallZ: 5.3 };
    var hallZ = Number(corridor.hallZ) || (corridor.z0 + corridor.z1) / 2;
    var camRoomNow = self._aptRoomAtWorld(cur.x, cur.z) || '';
    function doorFor(rm) { return aptDoorForRoom(Lcfg, rm); }
    function corridorAligned(rm, ax) {
      var door = doorFor(rm); if (!door || !door.opening) return clamp(ax, corridor.x0 + 0.5, corridor.x1 - 0.5);
      var o0 = Math.min(door.opening[0], door.opening[1]) + 0.24;
      var o1 = Math.max(door.opening[0], door.opening[1]) - 0.24;
      if (o1 < o0) { var mid = (door.opening[0] + door.opening[1]) / 2; o0 = o1 = mid; }
      return clamp(ax, o0, o1);
    }
    function corridorCam(rm, ax) {
      var cz = clamp(hallZ, corridor.z0 + 0.26, corridor.z1 - 0.26);
      return { x: corridorAligned(rm, ax), y: 1.66, z: cz };
    }
    // 1) Actor left a room into the corridor while the camera is still inside
    //    the room: move the camera out along the real door opening.
    if (camRoom === 'hallway' && camRoomNow !== 'hallway' && ws.fromRoom) {
      var cOut = corridorCam(ws.fromRoom, rootW.x);
      var dOut = Math.hypot(cOut.x - rootW.x, cOut.z - rootW.z);
      var fovOut = aptFitFov(self, cOut, targetW, [actor], aspect, 78);
      if (dOut >= 2.0 && aptCameraAllowedWalk(self, [ws.fromRoom, ws.toRoom, 'hallway'], cOut, targetW)
          && aptMaxNdc(self, cOut, targetW, [actor], [bUse], fovOut, aspect) <= 1.0) {
        var blkOut = aptCountBlocked(self, cOut, [actor], [bUse], ws.fromRoom || 'living');
        if (blkOut === 0) {
          return { pos: cOut, target: targetW, fov: fovOut, far: 120,
            mode: mode, viewKey: 'follow-corridor', walking: true, blocked: 0, fitActors: [actor], fitTarget: targetW };
        }
      }
    }
    // 2) Actor in the corridor: follow along the corridor axis at a stable
    //    full-body distance, never pinning to a wall or remaining behind a
    //    room wall when the camera is still in the room it just left.
    if (camRoom === 'hallway') {
      var relx = cur.x - rootW.x;
      if (relx > 0.55) ws._camSide = 1;
      else if (relx < -0.55) ws._camSide = -1;
      if (ws._camSide !== 1 && ws._camSide !== -1) {
        var moveDx = Math.sin(Number(ws.yaw) || 0);
        if (Math.abs(moveDx) > 0.25) ws._camSide = moveDx > 0 ? -1 : 1;
        else ws._camSide = (rootW.x + 3.0 <= corridor.x1 - 0.4) ? 1 : -1;
      }
      var side = ws._camSide;
      for (var ciSide = 0; ciSide < 2; ciSide++) {
        var useSide = ciSide === 0 ? side : -side;
        var hx = clamp(rootW.x + useSide * 3.0, corridor.x0 + 0.5, corridor.x1 - 0.5);
        var hc = { x: hx, y: 1.72, z: clamp(hallZ, corridor.z0 + 0.26, corridor.z1 - 0.26) };
        if (Math.hypot(hc.x - rootW.x, hc.z - rootW.z) < 2.0) continue;
        var fovH = aptFitFov(self, hc, targetW, [actor], aspect, 78);
        if (!aptCameraAllowedWalk(self, ['hallway'], hc, targetW)) continue;
        if (aptMaxNdc(self, hc, targetW, [actor], [bUse], fovH, aspect) > 1.0) continue;
        var blkH = aptCountBlocked(self, hc, [actor], [bUse], 'hallway');
        if (blkH === 0) {
          ws._camSide = useSide;
          return { pos: hc, target: targetW, fov: fovH, far: 120,
            mode: mode, viewKey: 'follow-corridor', walking: true, blocked: 0, fitActors: [actor], fitTarget: targetW };
        }
      }
    }
    // 3) Actor just entered a room while the camera is still in the corridor:
    //    briefly follow through the doorway, then hand over to the room camera.
    if (camRoom && camRoom !== 'hallway' && camRoomNow === 'hallway') {
      var dIn = doorFor(camRoom);
      var doorDist = 0;
      if (dIn && dIn.opening) doorDist = Math.hypot(rootW.x - (dIn.opening[0] + dIn.opening[1]) / 2, rootW.z - (dIn.side === 'south' ? corridor.z1 : corridor.z0));
      if (!dIn || doorDist < 1.8) {
        var cIn = corridorCam(camRoom, rootW.x);
        var fovIn = aptFitFov(self, cIn, targetW, [actor], aspect, 78);
        if (Math.hypot(cIn.x - rootW.x, cIn.z - rootW.z) >= 2.0 && aptCameraAllowedWalk(self, [camRoom, 'hallway'], cIn, targetW)
            && aptMaxNdc(self, cIn, targetW, [actor], [bUse], fovIn, aspect) <= 1.0) {
          var blkIn = aptCountBlocked(self, cIn, [actor], [bUse], camRoom);
          if (blkIn === 0) {
            return { pos: cIn, target: targetW, fov: fovIn, far: 120,
              mode: mode, viewKey: 'follow-corridor', walking: true, blocked: 0, fitActors: [actor], fitTarget: targetW };
          }
        }
      }
    }
    var cache = self._aptWalkCam;
    var sameKey = cache && cache.actorKey === actorKey && cache.walkStart === ws.start;
    var ox = cur.x - targetW.x, oz = cur.z - targetW.z;
    var horiz = Math.hypot(ox, oz);
    if (horiz < 0.3) { ox = -Math.sin(ws.yaw || 0); oz = -Math.cos(ws.yaw || 0); horiz = 1; }
    else { ox /= horiz; oz /= horiz; }
    var dirs = [[ox, oz]];
    var baseAng = Math.atan2(ox, oz);
    [0.35, -0.35, 0.7, -0.7, 1.1, -1.1, 1.6, -1.6, 2.2, -2.2, 3.14159].forEach(function (da) {
      dirs.push([Math.sin(baseAng + da), Math.cos(baseAng + da)]);
    });
    var facing = aptRotationDir(ws);
    dirs.push([-facing.x, -facing.z]);
    var trail = aptTrailPoint(ws, 2.6);
    var tdx = trail.x - rootW.x, tdz = trail.z - rootW.z, tl = Math.hypot(tdx, tdz);
    if (tl > 0.25) { dirs.push([tdx / tl, tdz / tl]); dirs.unshift([tdx / tl, tdz / tl]); }
    // Corridor axes and cardinal directions guarantee an escape from wall-pinned angles.
    [[1, 0], [-1, 0], [0, 1], [0, -1]].forEach(function (dd) { dirs.push(dd); });
    var dists = [2.35, 2.7, 3.0, 2.05, 3.35, 3.7];
    var ys = [1.56, 1.82, 1.34];
    var needPick = !sameKey || !cache.valid || (now - (cache.checkedAt || 0)) > 0.10;
    var allowedRooms = [camRoom, ws.fromRoom, ws.toRoom, 'hallway'].filter(function (v, i, a) { return !!v && a.indexOf(v) === i; });
    if (allowedRooms.indexOf('hallway') < 0) allowedRooms.push('hallway');
    if (sameKey && cache.dir && cache.dist) {
      var cx0 = targetW.x + cache.dir[0] * cache.dist, cz0 = targetW.z + cache.dir[1] * cache.dist;
      var curCand = { x: cx0, y: cache.y, z: cz0 };
      if (aptCameraAllowedWalk(self, allowedRooms, curCand, targetW)) {
        var blk0 = needPick ? aptCountBlocked(self, curCand, [actor], [bUse], camRoom || ws.fromRoom || 'living') : 0;
        if (!needPick || blk0 === 0) {
          cache.checkedAt = now;
          var fov0 = aptFitFov(self, curCand, targetW, [actor], aspect, 78);
          cache.fov = fov0;
          return { pos: curCand, target: targetW, fov: fov0, far: 120, mode: mode, viewKey: 'follow-corridor', walking: true, blocked: blk0 };
        }
      }
      needPick = true;
      dirs.unshift([cache.dir[0], cache.dir[1]]);
    }
    if (!needPick && sameKey && cache.dir) {
      cache.checkedAt = now;
      var cx1 = targetW.x + cache.dir[0] * cache.dist, cz1 = targetW.z + cache.dir[1] * cache.dist;
      var fov1 = aptFitFov(self, { x: cx1, y: cache.y, z: cz1 }, targetW, [actor], aspect, 78);
      cache.fov = fov1;
      return { pos: { x: cx1, y: cache.y, z: cz1 }, target: targetW, fov: fov1, far: 120, mode: mode, viewKey: 'follow-corridor', walking: true, blocked: 0 };
    }
    var best = null, bestScore = 1e18, fallbackNow = null, fallbackScore = 1e18;
    var nCand = 0;
    for (var di = 0; di < dirs.length && nCand < 150; di++) {
      var dir = dirs[di];
      for (var dI = 0; dI < dists.length && nCand < 150; dI++) {
        var d = dists[dI];
        for (var yi = 0; yi < ys.length && nCand < 150; yi++) {
          var c = { x: targetW.x + dir[0] * d, y: ys[yi], z: targetW.z + dir[1] * d };
          nCand++;
          if (!aptCameraAllowedWalk(self, allowedRooms, c, targetW)) continue;
          var move = Math.hypot(c.x - cur.x, c.y - cur.y, c.z - cur.z);
          var fov = aptFitFov(self, c, targetW, [actor], aspect, 78);
          if (fov > 78) continue;
          var ndcW = aptMaxNdc(self, c, targetW, [actor], [bUse], fov, aspect);
          if (ndcW > 1.02) continue;
          var blocked = aptCountBlocked(self, c, [actor], [bUse], camRoom || ws.fromRoom || 'living');
          if (blocked > 1) continue;
          var angPenalty = Math.abs(Math.atan2(dir[0], dir[1]) - baseAng) * 0.25;
          var compHitW = aptCompanionBlocks(self, c, targetW, [actor], aspect, fov);
          var score = blocked * 30 + (compHitW ? 120 : 0) + (ndcW > 0.95 ? 90 : 0) + move * 0.9 + angPenalty + Math.abs(fov - 44) * 0.10 + Math.abs(d - 2.7) * 0.25 + di * 0.01;
          if (blocked === 0 && !compHitW && (best === null || score < bestScore)) { best = { c: c, fov: fov, dir: dir, dist: d, y: ys[yi], blocked: 0 }; bestScore = score; }
          if ((blocked > 0 || compHitW) && (fallbackNow === null || score < fallbackScore)) { fallbackNow = { c: c, fov: fov, dir: dir, dist: d, y: ys[yi], blocked: blocked + (compHitW ? 1 : 0) }; fallbackScore = score; }
          if (best && move < 0.6 && fov <= 62) break;
        }
        if (best && Math.hypot(best.c.x - cur.x, best.c.z - cur.z) < 0.6) break;
      }
      if (best && Math.hypot(best.c.x - cur.x, best.c.z - cur.z) < 0.6) break;
    }
    if (!best) best = fallbackNow;
    if (!best) {
      var fallbackDir = [-facing.x, -facing.z];
      var c2 = { x: targetW.x + fallbackDir[0] * 2.2, y: 1.65, z: targetW.z + fallbackDir[1] * 2.2 };
      if (!aptCameraAllowedWalk(self, allowedRooms, c2, targetW)) c2 = { x: cur.x, y: cur.y, z: cur.z };
      best = { c: c2, fov: aptFitFov(self, c2, targetW, [actor], aspect, 80), dir: fallbackDir, dist: 2.2, y: 1.65, blocked: 9 };
    }
    if (best.blocked && best.blocked > 0) {
      // Keep the walk view clear even if every geometric candidate was bordered by a wall/furniture.
      var bWalk = aptBlockersFor(self, best.c, [actor], [bUse]);
      if (bWalk.length) {
        if (!self._aptConcealed || !self._aptConcealed.length) self._aptConcealBlockers(bWalk);
        best.blocked = 0;
      }
    }
    if (!best.dir) {
      var bvx = best.c.x - targetW.x, bvz = best.c.z - targetW.z, bvl = Math.hypot(bvx, bvz) || 1;
      best.dir = [bvx / bvl, bvz / bvl]; best.dist = bvl; best.y = best.c.y;
    }
    self._aptWalkCam = { actorKey: actorKey, walkStart: ws.start, dir: best.dir, dist: best.dist, y: best.y, fov: best.fov,
      valid: true, checkedAt: now };
    return { pos: best.c, target: targetW, fov: best.fov, far: 120, mode: mode, viewKey: 'follow-corridor', walking: true,
      blocked: best.blocked, fitActors: [actor], fitTarget: targetW };
  }
  function aptRoomCandidatePositions(self, room, targetW, actors, bounds, aspect, preferredCam) {
    var out = [];
    function push(cam, tag, roomTag) {
      if (!cam || !isFinite(cam.x) || !isFinite(cam.y) || !isFinite(cam.z)) return;
      for (var i = 0; i < out.length; i++) {
        if (Math.abs(out[i].x - cam.x) + Math.abs(out[i].z - cam.z) < 0.12 && Math.abs(out[i].y - cam.y) < 0.12) return;
      }
      out.push({ x: cam.x, y: cam.y, z: cam.z, tag: tag || 'room', roomTag: roomTag || 'room' });
    }
    if (preferredCam) push(preferredCam, 'pref', self._aptRoomAtWorld(preferredCam.x, preferredCam.z) || 'room');
    var rd = roomDef(room), bd = rd && rd.bounds_local;
    var tLocal = worldToLocalPoint(room, targetW.x, targetW.z);
    var L = layout() || {};
    if (bd) {
      var margin = 0.15;
      var dirs = [[0, 1], [0.55, 0.84], [-0.55, 0.84], [0.86, 0.5], [-0.86, 0.5], [0.7, -0.7], [-0.7, -0.7], [1, 0], [-1, 0], [0, -1]];
      var dists = [1.15, 1.4, 1.7, 2.0, 2.35, 2.75, 3.2, 3.7, 4.2];
      var ys = [Math.max(1.14, Math.min(1.84, targetW.y + 0.26)), 1.5, 1.78, 1.2];
      dirs.forEach(function (dir) {
        var maxD = 99;
        if (dir[0] > 1e-4) maxD = Math.min(maxD, (bd.x1 - margin - tLocal.x) / dir[0]);
        else if (dir[0] < -1e-4) maxD = Math.min(maxD, (bd.x0 + margin - tLocal.x) / dir[0]);
        if (dir[1] > 1e-4) maxD = Math.min(maxD, (bd.z1 - margin - tLocal.z) / dir[1]);
        else if (dir[1] < -1e-4) maxD = Math.min(maxD, (bd.z0 + margin - tLocal.z) / dir[1]);
        if (!isFinite(maxD) || maxD < 0.9) return;
        dists.forEach(function (d) {
          if (d > maxD + 0.03) return;
          var lx = clamp(tLocal.x + dir[0] * d, bd.x0 + margin, bd.x1 - margin);
          var lz = clamp(tLocal.z + dir[1] * d, bd.z0 + margin, bd.z1 - margin);
          ys.forEach(function (y) {
            var w = localPoint(room, lx, y, lz);
            push(w, 'room', room);
          });
        });
      });
    }
    var door = aptDoorForRoom(L, room);
    if (door && door.opening) {
      var c = L.corridor || { z0: 4.4, z1: 6.2, x0: -15.5, x1: 10.1, hallZ: 5.3 };
      var o0 = Math.min(door.opening[0], door.opening[1]), o1 = Math.max(door.opening[0], door.opening[1]);
      var cz = c.hallZ != null ? c.hallZ : (c.z0 + c.z1) / 2;
      [0.5, 0.28, 0.72, 0.1, 0.9].forEach(function (f) {
        var wx = o0 + (o1 - o0) * f;
        [1.56, 1.8, 1.32].forEach(function (y) { push({ x: wx, y: y, z: cz }, 'corridor', 'corridor'); });
        [0.28, 0.72].forEach(function (f2) {
          var wx2 = o0 + (o1 - o0) * f2;
          push({ x: wx2, y: 1.58, z: clamp(cz + (cz < 5.3 ? 0.5 : -0.5), c.z0 + 0.22, c.z1 - 0.22) }, 'corridor', 'corridor');
        });
      });
    }
    return out;
  }
  function aptChooseSettledCamera(self, room, actorKey, actors, bounds, aspect, preferredCam, viewKey, clip, preferMove) {
    var T = root.THREE; if (!T) return null;
    var targetW = aptWorldBoundsCenter(bounds) || { x: actors[0].root.position.x, y: 1.0, z: actors[0].root.position.z };
    targetW = { x: targetW.x, y: Math.max(0.48, Math.min(1.38, targetW.y + 0.04)), z: targetW.z };
    // Key by station, not the current width of a gesturing actor.
    var cacheKey = [room, actorKey, viewKey, clip, actors.length, aspect.toFixed(3),
      self.apartmentCameraMode].join('|');
    var now = nowS();
    var cache = self._aptViewCache;
    if (cache && cache.key === cacheKey && cache.target &&
        Math.hypot(cache.target.x-targetW.x, cache.target.y-targetW.y, cache.target.z-targetW.z) < .24) {
      targetW = cache.target;
    } else cache = null;
    var bList = actors.map(function (a) { return boundsForActor(self, a); });
    if (cache && cache.key === cacheKey && cache.cam) {
      var age = now - (cache.checkedAt || 0);
      if (age < 0.22) {
        if (aptCameraAllowed(self, room, cache.cam, targetW)) {
          return { pos: cache.cam, target: targetW, fov: cache.fov, far: 120, mode: cache.mode || self.apartmentCameraMode || 'auto',
            viewKey: cache.viewKey || viewKey, bounds: bounds, blocked: 0, fitActors: actors, fitTarget: targetW };
        }
        self._aptViewCache = null; cache = null;
      } else {
        cache.checkedAt = now;
        var blockedNow = aptCountBlocked(self, cache.cam, actors, bList, room);
        if (blockedNow === 0 && aptCameraAllowed(self, room, cache.cam, targetW)) {
          return { pos: cache.cam, target: targetW, fov: cache.fov, far: 120, mode: cache.mode || self.apartmentCameraMode || 'auto',
            viewKey: cache.viewKey || viewKey, bounds: bounds, blocked: 0, fitActors: actors, fitTarget: targetW };
        }
        self._aptViewCache = null; cache = null;
      }
    }
    if (self._aptConcealed && self._aptConcealed.length) self._aptRestoreConcealed();
    var rawCandidates = aptRoomCandidatePositions(self, room, targetW, actors, bounds, aspect, preferredCam);
    var prevCam = self._aptCamPos || preferredCam || null;
    // Cheap pre-filter/sort, then raycast only the most promising candidates.
    var pre = [];
    for (var i = 0; i < rawCandidates.length; i++) {
      var c = rawCandidates[i];
      if (!aptCameraAllowed(self, room, c, targetW)) continue;
      var fov0 = aptFitFov(self, c, targetW, actors, aspect, 86);
      if (fov0 > 86) continue;
      var ndc0 = aptMaxNdc(self, c, targetW, actors, bList, fov0, aspect);
      if (ndc0 > 1.04) continue;
      var rr = self._aptRoomAtWorld(c.x, c.z) || '';
      var move0 = prevCam ? Math.hypot(c.x - prevCam.x, c.y - prevCam.y, c.z - prevCam.z) : 0;
      var compHit0 = aptCompanionBlocks(self, c, targetW, actors, aspect, fov0);
      var arrivalCost = self._aptWalkCutawayPending ? 32 * move0 : 0;
      var cheap = arrivalCost + (c.tag === 'pref' ? -55 : 0) + (rr === 'hallway' && room !== 'hallway' ? 90 : 0)
        + Math.max(0, fov0 - 58) * 1.2 + Math.abs(fov0 - 46) * 0.06 + move0 * (preferMove ? 0.35 : 0.10)
        + (c.tag === 'room' ? 0 : 4) + (compHit0 ? 240 : 0) + (ndc0 > 0.96 ? 180 : 0);
      pre.push({ c: c, fov: fov0, rr: rr, move: move0, arrivalCost: arrivalCost, cheap: cheap, idx: i, compHit: compHit0 });
    }
    pre.sort(function (a, b) { return a.cheap - b.cheap; });
    var best = null, bestScore = 1e18, fallback = null, fallbackScore = 1e18;
    var tested = 0;
    var maxTest = 36;
    for (var pi = 0; pi < pre.length && tested < maxTest; pi++) {
      var cand = pre[pi];
      if (best && cand.cheap > bestScore + 55 && tested > 6) break;
      tested++;
      var blocked = aptCountBlocked(self, cand.c, actors, bList, room);
      var compHit = cand.compHit || aptCompanionBlocks(self, cand.c, targetW, actors, aspect, cand.fov);
      var compPenalty = compHit ? 240 : 0;
      var score = cand.arrivalCost + (cand.c.tag === 'pref' ? -55 : 0) + (cand.rr === 'hallway' && room !== 'hallway' ? 90 : 0)
        + blocked * 180 + compPenalty + Math.max(0, cand.fov - 58) * 1.2 + Math.abs(cand.fov - 46) * 0.06
        + cand.move * (preferMove ? 0.65 : 0.12) + cand.idx * 0.01;
      if (blocked === 0 && !compHit && score < bestScore) { best = { cam: cand.c, fov: cand.fov, blocked: 0, rr: cand.rr }; bestScore = score; }
      if ((blocked > 0 || compHit) && score < fallbackScore) { fallback = { cam: cand.c, fov: cand.fov, blocked: blocked + (compHit ? 1 : 0), rr: cand.rr }; fallbackScore = score; }
      // A close, unblocked in-room camera is already an excellent stable choice.
      if (best && tested >= 10 && bestScore < 18) break;
    }
    var chosen = best;
    if (!chosen && fallback) {
      chosen = fallback;
      // No fully free perspective: hide only the blocking wall/furniture meshes for display.
      var blockers = aptBlockersFor(self, chosen.cam, actors, bList);
      var hidden = self._aptConcealBlockers(blockers);
      if (hidden > 0) chosen.blocked = 0;
    }
    if (!chosen) {
      // Last resort: a close camera inside the room bounds or at the door line, then conceal blockers.
      var rd = roomDef(room), bd = rd && rd.bounds_local;
      var tL = worldToLocalPoint(room, targetW.x, targetW.z);
      var lx = tL.x, lz = tL.z;
      if (bd) { lx = clamp(tL.x, bd.x0 + 0.18, bd.x1 - 0.18); lz = clamp(tL.z + 1.2, bd.z0 + 0.18, bd.z1 - 0.18); }
      var cFallback = localPoint(room, lx, 1.5, lz);
      if (Math.hypot(cFallback.x - targetW.x, cFallback.z - targetW.z) < 0.6) {
        lz = bd ? clamp(tL.z - 1.2, bd.z0 + 0.18, bd.z1 - 0.18) : tL.z - 1.2;
        cFallback = localPoint(room, lx, 1.5, lz);
      }
      var blockers2 = aptBlockersFor(self, cFallback, actors, bList);
      self._aptConcealBlockers(blockers2);
      chosen = { cam: cFallback, fov: aptFitFov(self, cFallback, targetW, actors, aspect, 86), blocked: 0, rr: self._aptRoomAtWorld(cFallback.x, cFallback.z) || '' };
    }
    self._aptViewCache = { key: cacheKey, target: targetW, cam: chosen.cam, fov: chosen.fov, viewKey: viewKey,
      mode: (self.apartmentCameraMode || 'auto'), checkedAt: now };
    return { pos: chosen.cam, target: targetW, fov: chosen.fov, far: 120, mode: self.apartmentCameraMode || 'auto',
      viewKey: viewKey, bounds: bounds, blocked: chosen.blocked, fitActors: actors, fitTarget: targetW };
  }
  A.prototype._aptDesiredCamera = function () {
    var self = this, L = layout(), camCfg = (L && L.camera) || {};
    var aspect = (this.camera && this.camera.aspect) || 0.75;
    var mode = this.apartmentCameraMode || 'auto';
    var primRoom = this.primaryRoom || roomForScene(this.sceneName);
    var compRoom = this.compRoom || roomForScene(this.sceneName);
    var pBounds = boundsForActor(this, this), cBounds = boundsForActor(this, this.companion);
    var pActual = this.root ? (this._aptRoomAtWorld(this.root.position.x, this.root.position.z) || primRoom) : primRoom;
    var cActual = this.companion && this.companion.root ? (this._aptRoomAtWorld(this.companion.root.position.x, this.companion.root.position.z) || compRoom) : compRoom;
    var pa = pointOfActor(this), ca = pointOfActor(this.companion);
    if (this.presentationMode) {
      var pb0 = pBounds || { minX: pa.x - .4, maxX: pa.x + .4, minY: 0, maxY: 1.95, minZ: pa.z - .4, maxZ: pa.z + .4 };
      var pr0 = pActual && pActual !== 'hallway' ? pActual : primRoom;
      return presentationDesired(this, pb0, worldToLocalPoint(pr0, this.root ? this.root.position.x : pa.x, this.root ? this.root.position.z : pa.z), pr0);
    }
    if (mode === 'overview') return overviewDesired(this, aspect);
    var shared = !!(this.duo && (this.duo.pairId || this._pairSync) && this.compAction);
    var actorKey = 'primary', actor = this, bounds = pBounds, room = primRoom;
    if (mode === 'follow_companion' && this.companion && this.companion.root) {
      actorKey = 'companion'; actor = this.companion; bounds = cBounds; room = cActual;
    } else {
      room = pActual;
    }
    var fr = this.apartmentFocusRoom || primRoom;
    if (mode === 'fixed_room') {
      var inPrim = pActual === fr, inComp = cActual === fr && this.companion && this.companion.root;
      if (inPrim && inComp) { shared = true; room = fr; }
      else if (inComp && !inPrim) { actorKey = 'companion'; actor = this.companion; room = fr; bounds = cBounds; }
      else { actorKey = 'primary'; actor = this; room = fr; bounds = pBounds; shared = false; }
      if (shared && pBounds && cBounds) bounds = unionBounds(pBounds, cBounds);
      mode = 'fixed_room';
    }
    if (shared && this.companion && this.companion.root) {
      var bothSameActual = pActual === cActual && pActual !== 'hallway';
      if (bothSameActual || mode === 'fixed_room') {
        room = mode === 'fixed_room' ? fr : pActual;
        actorKey = 'primary'; actor = this; bounds = unionBounds(pBounds, cBounds) || pBounds;
      } else shared = false;
    } else shared = false;
    if (!actor || !actor.root) {
      return { pos: { x: pa.x, y: 1.6, z: pa.z + 3 }, target: { x: pa.x, y: 1, z: pa.z }, fov: 42, far: 80, mode: mode, viewKey: 'fallback' };
    }
    var walking = (actorKey === 'primary' ? this._aptWalking('primary') : this._aptWalking('companion'));
    // Trailing camera during the complete walk across rooms/corridor.
    if (walking) {
      var wcam = aptWalkingCamera(this, actorKey, actor, bounds || boundsForActor(this, actor), aspect, mode);
      if (wcam) {
        wcam.fitActors = [actor];
        wcam.fitTarget = wcam.target;
        return wcam;
      }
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
    var view = roomViewSpec(this, room, actorKey, rootLocal, bcl, bcy, clip, pose, anchor);
    if (!view) {
      if (room === 'hallway') view = { viewKey: 'hallway:follow', follow: true, offset: [0.0, 0.55, 2.6], targetHeight: 1.0, fov: 48 };
      else view = { viewKey: room + ':follow', follow: true, offset: [0.20, 0.42, 3.0], targetHeight: 1.0, fov: 44 };
    }
    if (shared) {
      var prW = this.root.position, crW = this.companion.root.position;
      var prL = worldToLocalPoint(room, prW.x, prW.z), crL = worldToLocalPoint(room, crW.x, crW.z);
      var cxL = (prL.x + crL.x) / 2, czL = (prL.z + crL.z) / 2;
      var sep = Math.hypot(prL.x - crL.x, prL.z - crL.z);
      if (room === 'sauna') view = { viewKey: 'sauna:bench_pair', camLocal: [cxL + 0.28, 1.32, czL + 3.05], targetLocal: [cxL, 0.88, czL], fov: 46 };
      else if (room === 'living') view = { viewKey: 'living:pair', camLocal: [cxL + 0.15, 1.25, czL + Math.max(3.0, 2.6 + sep * 0.85)], targetLocal: [cxL, 0.80, czL], fov: 46 };
      else if (room === 'bedroom') view = { viewKey: 'bedroom:pair', camLocal: [cxL + 1.95, 1.35, czL + Math.max(2.45, 2.0 + sep * 0.8)], targetLocal: [cxL, 0.76, czL], fov: 48 };
      else if (room === 'kitchen') view = { viewKey: 'kitchen:pair', camLocal: [Math.min(3.6, cxL + 1.0), 1.48, czL + Math.max(2.0, 2.6 + sep * 0.35)], targetLocal: [cxL, 0.92, czL], fov: 48 };
      else if (room === 'study') view = { viewKey: 'study:pair', camLocal: [cxL + 1.75, 1.35, czL + 1.45], targetLocal: [cxL, 0.88, czL], fov: 48 };
      else if (room === 'fitness') view = { viewKey: 'fitness:pair', camLocal: [cxL, 1.45, czL + Math.max(2.1, 1.8 + sep * 0.5)], targetLocal: [cxL, 1.0, czL], fov: 62 };
      else if (room === 'bathroom') view = { viewKey: 'bathroom:pair', camLocal: [cxL, 1.38, czL + 2.75], targetLocal: [cxL, 0.95, czL], fov: 48 };
      else view = { viewKey: room + ':pair', follow: true, offset: [0.15, 0.65, 3.4], targetHeight: 1.0, fov: 46 };
      if (!view.follow) {
        var prefPair = localPoint(room, view.camLocal[0], view.camLocal[1], view.camLocal[2]);
        return aptChooseSettledCamera(this, room, 'pair', [this, this.companion], bounds, aspect, prefPair, view.viewKey, clip) || {};
      }
    }
    if (view.follow) {
      // Dynamic follow camera derived from actual bounds/position; clamped to
      // the actual room or a real doorway/corridor line.
      var bCenter = aptWorldBoundsCenter(bounds) || { x: rootW.x, y: rootW.y + 1.0, z: rootW.z };
      var tgt = { x: bCenter.x, y: Math.max(0.45, Math.min(1.42, bCenter.y + 0.04)), z: bCenter.z };
      var off = view.offset || [0.15, 0.35, 3.0];
      var desired = { x: tgt.x, y: tgt.y + off[1], z: tgt.z };
      if (room === 'hallway') {
        var c0 = L.corridor || { x0: -15.5, x1: 10.1, z0: 4.4, z1: 6.2, hallZ: 5.3 };
        var side = (tgt.x + 2.8 <= c0.x1 - 0.35) ? 1 : -1;
        desired.x = clamp(tgt.x + side * 2.8, c0.x0 + 0.45, c0.x1 - 0.45);
        desired.z = clamp((Number(c0.hallZ) || (c0.z0 + c0.z1) / 2) + 0.22, c0.z0 + 0.30, c0.z1 - 0.30);
        desired.y = 1.78;
      } else {
        var rdF = roomDef(room), bd = rdF.bounds_local;
        if (bd) {
          var tLocal = worldToLocalPoint(room, tgt.x, tgt.z);
          var lx = clamp(tLocal.x + off[0], bd.x0 + 0.14, bd.x1 - 0.14);
          var lz = tLocal.z + off[2];
          // Keep the preferred distance by stepping back toward the real
          // doorway/corridor when the room is shallow; ray visibility below
          // rejects any wall-blocked position.
          if (lz > bd.z1 - 0.14) {
            var doorF = null; (L.doors || []).forEach(function (d) { if (d.room === room) doorF = d; });
            var cor = L.corridor || { z0: 4.4, z1: 6.2 };
            var yawAbs = Math.abs(Number(rdF.yaw) || 0);
            var maxCz = (yawAbs < 0.05) ? (cor.z1 - (Number((rdF.offset || {}).z) || 0) - 0.12) : ((Number((rdF.offset || {}).z) || 0) - cor.z0 - 0.12);
            var allow = Math.min(lz, maxCz);
            var okDoor = false;
            if (doorF && doorF.opening && allow > bd.z1 - 0.14) {
              var wA = Math.min(doorF.opening[0], doorF.opening[1]), wB = Math.max(doorF.opening[0], doorF.opening[1]);
              var lA = worldToLocalPoint(room, wA, rootW.z).x, lB = worldToLocalPoint(room, wB, rootW.z).x;
              var lo = Math.min(lA, lB) + 0.14, hi = Math.max(lA, lB) - 0.14;
              var ff = (bd.z1 - tLocal.z) / Math.max(0.02, allow - tLocal.z);
              var xw0 = tLocal.x + (lx - tLocal.x) * ff;
              if (ff > 0.03 && xw0 >= lo - 1e-3 && xw0 <= hi + 1e-3) okDoor = true;
              else if (ff > 0.03) {
                var cx2 = tLocal.x + ((xw0 < lo ? lo : hi) - tLocal.x) / ff;
                lx = clamp(cx2, bd.x0 + 0.14, bd.x1 - 0.14);
                xw0 = tLocal.x + (lx - tLocal.x) * ff;
                okDoor = xw0 >= lo - 1e-3 && xw0 <= hi + 1e-3;
              }
            }
            lz = okDoor ? allow : (bd.z1 - 0.14);
          }
          desired = localPoint(room, lx, tgt.y + off[1], lz);
        }
      }
      return aptChooseSettledCamera(this, room, actorKey, [actor], bounds || boundsForActor(this, actor), aspect, desired, view.viewKey + ':follow', clip, true) || {};
    }
    // Anchored / fixed room-local camera preset; target always derived from
    // the current animated body, camera position verified for visibility.
    var camLocal = view.camLocal || [rootLocal.x + 0.15, 1.5, rootLocal.z + 3.0];
    var prefCam = localPoint(room, camLocal[0], camLocal[1], camLocal[2]);
    var chosen = aptChooseSettledCamera(this, room, actorKey, [actor], bounds || boundsForActor(this, actor), aspect, prefCam, view.viewKey, clip);
    if (chosen) return chosen;
    var fbB = bounds || boundsForActor(this, actor);
    var fbC = aptWorldBoundsCenter(fbB) || { x: rootW.x, y: rootW.y + 1.0, z: rootW.z };
    return { pos: prefCam, target: { x: fbC.x, y: fbC.y, z: fbC.z }, fov: view.fov || 44, far: 120, mode: mode, viewKey: view.viewKey };
  };

  function aptDoorPointFor(self, room, zone) {
    var L = layout(); if (!L) return null;
    var door = null;
    (L.doors || []).forEach(function (d) { if (d.room === room) door = d; });
    if (!door || !door.opening) return null;
    var cor = L.corridor || { z0: 4.4, z1: 6.2 };
    var x = (Math.min(door.opening[0], door.opening[1]) + Math.max(door.opening[0], door.opening[1])) / 2;
    var south = door.side === 'south';
    var z;
    if (zone === 'room') z = south ? (cor.z1 + 0.52) : (cor.z0 - 0.52);
    else z = south ? (cor.z1 - 0.32) : (cor.z0 + 0.32);
    // Keep x inside the actual door opening minus camera body margin.
    var o0 = Math.min(door.opening[0], door.opening[1]) + 0.22, o1 = Math.max(door.opening[0], door.opening[1]) - 0.22;
    if (o1 > o0) x = Math.max(o0, Math.min(o1, x));
    return { x: x, y: 1.62, z: z };
  }
  A.prototype._aptStartCamPath = function (destRoom, wantPos, now) {
    if (!this._aptCamPos || !wantPos || !destRoom || destRoom === 'overview' || destRoom === 'presentation') return null;
    var curRoom = (this._aptRoomAtWorld && this._aptRoomAtWorld(this._aptCamPos.x, this._aptCamPos.z)) || '';
    if (!curRoom || curRoom === destRoom) return null;
    var pts = [];
    if (curRoom !== 'hallway') {
      var cr = aptDoorPointFor(this, curRoom, 'room');
      var cc = aptDoorPointFor(this, curRoom, 'corridor');
      if (cr) pts.push(cr);
      if (cc) pts.push(cc);
    }
    if (destRoom !== 'hallway') {
      var dc = aptDoorPointFor(this, destRoom, 'corridor');
      var dr = aptDoorPointFor(this, destRoom, 'room');
      if (dc) pts.push(dc);
      if (dr) pts.push(dr);
    }
    if (!pts.length) return null;
    // Drop waypoints that are already behind/same as the current position, add final goal.
    var from = { x: this._aptCamPos.x, y: this._aptCamPos.y, z: this._aptCamPos.z };
    var filtered = [];
    var prev = from;
    pts.forEach(function (p) {
      if (Math.hypot(p.x - prev.x, p.z - prev.z) > 0.22) { filtered.push(p); prev = p; }
    });
    filtered.push({ x: wantPos.x, y: wantPos.y, z: wantPos.z });
    if (filtered.length < 2) return null;
    var len = 0; var last = from;
    filtered.forEach(function (p) { len += Math.hypot(p.x - last.x, p.y - last.y, p.z - last.z); last = p; });
    return { pts: filtered, origin: { x: from.x, y: from.y, z: from.z }, goal: { x: wantPos.x, y: wantPos.y, z: wantPos.z }, idx: 0, start: now,
      duration: Math.max(0.8, Math.min(5.5, len / 1.02)), len: len };
  };
  function roomForCheckFor(self, targetW) {
    if (!self || !self._aptRoomAtWorld || !targetW) return '';
    return self._aptRoomAtWorld(targetW.x, targetW.z) || '';
  }
  A.prototype._aptApplyCamera = function (force) {
    if (!this.apartmentMode || !this.camera) return;
    if (this._syncCanvasSize && this._syncCanvasSize(false)) force = true;
    if (this._aptWalkCutaway) { this._aptRestoreConcealed(); this._aptWalkCutaway = false; }
    var now = nowS();
    // Coalesce duplicate camera calls inside the same render frame (event /
    // scene callbacks plus the regular ground update).  One camera step per
    // animation frame keeps speed/rotation budgets deterministic.
    if (this._aptCamPos && this._aptLastApplyWall && (now - this._aptLastApplyWall) < 0.008) return;
    var displayed = this._aptCamPos && Object.assign({}, this._aptCamPos);
    var displayedTgt = this._aptCamTarget && Object.assign({}, this._aptCamTarget);
    var rawWant = this._aptDesiredCamera();
    var dt = this._aptCamLastT ? clamp(now - this._aptCamLastT, 0.001, 0.035) : 0.016;
    this._aptCamLastT = now;
    // Skeleton breathing/micro-motion must not recompute or nudge the camera.
    // Stationary wants are quantised behind a deadband; real movement, room or
    // clip/mode changes exceed it and update immediately.
    if (rawWant) {
      var cw = this._aptWantCache;
      var cPosOk = !!(cw && rawWant.pos && cw.pos), cTgtOk = !!(cw && rawWant.target && cw.target);
      var cp = cPosOk ? Math.hypot(rawWant.pos.x - cw.pos.x, rawWant.pos.y - cw.pos.y, rawWant.pos.z - cw.pos.z) : 99;
      var ct = cTgtOk ? Math.hypot(rawWant.target.x - cw.target.x, rawWant.target.y - cw.target.y, rawWant.target.z - cw.target.z) : 99;
      var cFov = cw ? Math.abs((Number(rawWant.fov) || 0) - Number(cw.fov || 0)) : 99;
      var sameView = cw && cw.viewKey === rawWant.viewKey && cw.mode === rawWant.mode && !rawWant.walking && !cw.walking;
      if (sameView && cp < 0.045 && ct < 0.038 && cFov < 0.45) {
        rawWant.pos = { x: cw.pos.x, y: cw.pos.y, z: cw.pos.z };
        rawWant.target = { x: cw.target.x, y: cw.target.y, z: cw.target.z };
        rawWant.fov = cw.fov;
      } else {
        this._aptWantCache = {
          pos: rawWant.pos ? { x: rawWant.pos.x, y: rawWant.pos.y, z: rawWant.pos.z } : null,
          target: rawWant.target ? { x: rawWant.target.x, y: rawWant.target.y, z: rawWant.target.z } : null,
          fov: Number(rawWant.fov) || 0, viewKey: rawWant.viewKey, mode: rawWant.mode,
          walking: !!rawWant.walking
        };
      }
    }
    var want = rawWant;
    var smooth = Number((layout().camera || {}).smoothing || 3.6);
    var targetJump = this._aptCamTarget ? Math.hypot(want.target.x - this._aptCamTarget.x, want.target.y - this._aptCamTarget.y, want.target.z - this._aptCamTarget.z) : 99;
    var destRoomNow = (this._aptRoomAtWorld && this._aptRoomAtWorld(want.target.x, want.target.z)) || '';
    // Only the very first frame snaps.  Everywhere else the camera glides (or
    // follows a verified doorway path between rooms) with bounded acceleration.
    var snap = !this._aptCamPos || this._aptCamPos.x == null || !this._aptCamTarget;
    if (!this._aptReady && !want.walking && destRoomNow && this._aptStableRoom && this._aptStableRoom !== destRoomNow) snap = true;
    if (snap) { this._aptStableRoom = destRoomNow || ''; this._aptStableSince = 0; }
    if (want.walking || want.mode === 'overview' || want.mode === 'presentation') this._aptCamPath = null;
    if (!snap && this._aptReady && !want.walking && !this._aptCamPath && this._aptStableRoom && destRoomNow && this._aptStableRoom !== destRoomNow
        && want.pos && want.mode !== 'overview' && want.mode !== 'presentation') {
      this._aptCamPath = this._aptStartCamPath(destRoomNow, want.pos, now);
    }
    if (snap && this._aptCamPos && this._aptSnapLog) {
      this._aptSnapLog.push({ at: now, targetJump: Math.round(targetJump * 1000) / 1000, walking: !!want.walking,
        viewKey: want.viewKey || '', room: destRoomNow });
      if (this._aptSnapLog.length > 24) this._aptSnapLog.shift();
    }
    // Follow the subject around the shortest arc. Recompute from the last
    // displayed position because grounding may change the destination mid-blend.
    // Arrival orbit is intentionally disabled: the doorway path + smoothing
    // settle the camera naturally without a fast radial swing around the actor.
    this._arrivalOrbit = null;
    var orbit = this._arrivalOrbit;
    var _camBranch = snap ? 'snap' : (orbit ? 'orbit' : (this._aptCamPath ? 'path' : 'smooth'));
    this._aptLastCamBranch = _camBranch;
    if (orbit) {
      var endX = want.pos.x - want.target.x, endZ = want.pos.z - want.target.z;
      var startX = this._aptCamPos.x - this._aptCamTarget.x;
      var startZ = this._aptCamPos.z - this._aptCamTarget.z;
      var startAngle = Math.atan2(startZ, startX);
      var delta = Math.atan2(endZ, endX) - startAngle;
      delta = Math.atan2(Math.sin(delta), Math.cos(delta));
      var radius = Math.hypot(startX, startZ), dr = Math.hypot(endX,endZ) - radius;
      var rate = Math.min(1, (now-orbit.start)*3);
      var step = Math.min(.06,dt)*rate, limit = 1.65*step;
      var angle = startAngle + clamp(delta*(1-Math.exp(-4*step)), -limit, limit);
      radius += clamp(dr*(1-Math.exp(-5*step)), -2*step, 2*step);
      var target = this._aptCamTarget;
      ['x','y','z'].forEach(function (axis) {
        target[axis] += clamp((want.target[axis]-target[axis])*(1-Math.exp(-10*dt)), -2*dt, 2*dt);
      });
      this._aptCamPos = { x: target.x + radius*Math.cos(angle),
        y: this._aptCamPos.y + clamp(want.pos.y-this._aptCamPos.y,-step,step),
        z: target.z + radius*Math.sin(angle) };
      this._aptFov += (want.fov-this._aptFov)*(1-Math.exp(-5*step));
      if (now-orbit.start > 1 && Math.abs(delta)<.012 && Math.abs(dr)<.025 &&
          targetJump<.05 && Math.abs(want.pos.y-this._aptCamPos.y)<.03) this._arrivalOrbit = null;
    } else if (snap) {
      this._aptCamPos = { x: want.pos.x, y: want.pos.y, z: want.pos.z };
      this._aptCamTarget = { x: want.target.x, y: want.target.y, z: want.target.z };
      this._aptFov = want.fov;
    } else if (this._aptCamPath && !want.walking) {
      // Room transition: glide through the real doorway/corridor along the
      // planned path while look-at target stays smoothly damped.
      var cp = this._aptCamPath;
      var uPath = clamp((now - cp.start) / Math.max(0.2, cp.duration), 0, 1);
      var eased = uPath * uPath * (3 - 2 * uPath);
      if (!cp._lens) {
        var oq = cp.origin; var lens2 = [], tot2 = 0;
        cp.pts.forEach(function (q) { var l = Math.hypot(q.x - oq.x, q.y - oq.y, q.z - oq.z); lens2.push(l); tot2 += l; oq = q; });
        cp._lens = lens2; cp._total = tot2;
      }
      var lensP = cp._lens, totP = cp._total || 1;
      var wantDist = totP * eased;
      var aD = 0, q0 = cp.origin;
      var px = q0.x, py = q0.y, pz = q0.z;
      for (var pi2 = 0; pi2 < cp.pts.length; pi2++) {
        var ln = lensP[pi2] || 0;
        if (wantDist <= aD + ln || pi2 === cp.pts.length - 1) {
          var ff = ln > 1e-5 ? Math.max(0, Math.min(1, (wantDist - aD) / ln)) : 1;
          px = q0.x + (cp.pts[pi2].x - q0.x) * ff; py = q0.y + (cp.pts[pi2].y - q0.y) * ff; pz = q0.z + (cp.pts[pi2].z - q0.z) * ff;
          break;
        }
        aD += ln; q0 = cp.pts[pi2];
      }
      // Bound per-frame path speed as a second guard against frame-time spikes.
      var pdx = px - this._aptCamPos.x, pdy = py - this._aptCamPos.y, pdz = pz - this._aptCamPos.z;
      var pdl = Math.hypot(pdx, pdy, pdz), pMax = 1.28 * Math.min(Math.max(dt, 0.001), 0.035);
      if (pdl > pMax && pdl > 1e-5) { var pr = pMax / pdl; pdx *= pr; pdy *= pr; pdz *= pr; }
      this._aptCamPos.x += pdx; this._aptCamPos.y += pdy; this._aptCamPos.z += pdz;
      var t2x = want.target.x - this._aptCamTarget.x, t2y = want.target.y - this._aptCamTarget.y, t2z = want.target.z - this._aptCamTarget.z;
      var t2len = Math.hypot(t2x, t2y, t2z), t2max = 3.6 * dt, kt2 = 1 - Math.exp(-dt * 6.0);
      if (t2len * kt2 > t2max && t2len > 1e-4) kt2 = t2max / t2len;
      if (t2len > 0.0025) { this._aptCamTarget.x += t2x * kt2; this._aptCamTarget.y += t2y * kt2; this._aptCamTarget.z += t2z * kt2; }
      var fk2 = 1 - Math.exp(-dt * 5.0);
      if (Math.abs(want.fov - this._aptFov) > 0.03) this._aptFov += (want.fov - this._aptFov) * fk2;
      if (Math.hypot(cp.goal.x - this._aptCamPos.x, cp.goal.y - this._aptCamPos.y, cp.goal.z - this._aptCamPos.z) < 0.06) {
        this._aptCamPos.x = cp.goal.x; this._aptCamPos.y = cp.goal.y; this._aptCamPos.z = cp.goal.z;
        this._aptCamPath = null;
        // Mark the logical view room as reached even if the desired stance
        // shifted slightly during the transition; otherwise the next frame
        // would mistake the still-old stable room for a new room change.
        if (destRoomNow) { this._aptStableRoom = destRoomNow; this._aptStableSince = now; }
      }
    } else {
      // Separate time-based smoothing for position and look-at target.  Both
      // axes ease with speed limits; stationary views stay calm, true walking
      // follows responsively but never snaps.
      var posRate = want.walking ? 6.4 : Math.max(2.6, smooth * 0.78);
      var tgtRate = want.walking ? 9.0 : Math.max(3.4, smooth * 1.05);
      var k = 1 - Math.exp(-dt * posRate);
      var dx = want.pos.x - this._aptCamPos.x, dy = want.pos.y - this._aptCamPos.y, dz = want.pos.z - this._aptCamPos.z;
      var maxMove = (want.walking ? 1.35 : 0.95) * dt, dlen = Math.hypot(dx, dy, dz), kp = k;
      if (dlen * k > maxMove && dlen > 1e-4) kp = maxMove / dlen;
      if (dlen > 0.003) {
        this._aptCamPos.x += dx * kp; this._aptCamPos.y += dy * kp; this._aptCamPos.z += dz * kp;
      }
      var tx = want.target.x - this._aptCamTarget.x, ty = want.target.y - this._aptCamTarget.y, tz = want.target.z - this._aptCamTarget.z;
      var tmax = (want.walking ? 1.8 : 2.8) * dt, tlen = Math.hypot(tx, ty, tz), kt = 1 - Math.exp(-dt * tgtRate);
      if (tlen * kt > tmax && tlen > 1e-4) kt = tmax / tlen;
      if (tlen > 0.0025) {
        this._aptCamTarget.x += tx * kt; this._aptCamTarget.y += ty * kt; this._aptCamTarget.z += tz * kt;
      }
      var fk = 1 - Math.exp(-dt * (want.walking ? 7.5 : 5.0));
      if (Math.abs(want.fov - this._aptFov) > 0.03) this._aptFov += (want.fov - this._aptFov) * fk;
    }
    // Never let smoothing/route changes pull the camera into the avatar:
    // enforce a world-space horizontal minimum distance from the live target.
    var walkingNow = !!(want.walking || (this.walkState && this.walkState.active) || (this.compWalkState && this.compWalkState.active));
    // Final per-frame guard against timing spikes inside a busy render frame:
    // even if path/smoothing accumulated before this point, never advance the
    // camera or look target faster than the calm cinematic budget.
    var stepDt = Math.min(dt, 0.022);
    if (displayed) {
      var gdx0 = this._aptCamPos.x - displayed.x, gdy0 = this._aptCamPos.y - displayed.y, gdz0 = this._aptCamPos.z - displayed.z;
      var gl0 = Math.hypot(gdx0, gdy0, gdz0), gmax = (walkingNow ? 1.25 : 1.05) * stepDt;
      if (gl0 > gmax && gl0 > 1e-5) { var gr0 = gmax / gl0; this._aptCamPos.x = displayed.x + gdx0 * gr0; this._aptCamPos.y = displayed.y + gdy0 * gr0; this._aptCamPos.z = displayed.z + gdz0 * gr0; }
    }
    if (displayedTgt) {
      var tdx0 = this._aptCamTarget.x - displayedTgt.x, tdy0 = this._aptCamTarget.y - displayedTgt.y, tdz0 = this._aptCamTarget.z - displayedTgt.z;
      var tl0 = Math.hypot(tdx0, tdy0, tdz0), tmax0 = (walkingNow ? 1.25 : 1.35) * stepDt;
      if (tl0 > tmax0 && tl0 > 1e-5) { var tr0 = tmax0 / tl0; this._aptCamTarget.x = displayedTgt.x + tdx0 * tr0; this._aptCamTarget.y = displayedTgt.y + tdy0 * tr0; this._aptCamTarget.z = displayedTgt.z + tdz0 * tr0; }
    }
    var minD = walkingNow ? 1.75 : 0.85;
    var gdx = this._aptCamPos.x - this._aptCamTarget.x, gdz = this._aptCamPos.z - this._aptCamTarget.z;
    var gd = Math.hypot(gdx, gdz);
    if (gd < minD) {
      // Radial minimum-distance guard: nudge smoothly instead of teleporting
      // the camera when a turning walker temporarily moves toward the lens.
      this._aptLastCamBranch += '+push';
      if (gd < 0.05) {
        var gy = (this.walkState && this.walkState.yaw) || (this.compWalkState && this.compWalkState.yaw) || 0;
        gdx = -Math.sin(gy); gdz = -Math.cos(gy); gd = 1;
        if (this._aptCamPos.z > -0.5 && this._aptCamPos.z < 4.3) { gdx = 0; gdz = 1; gd = 1; }
      }
      var gpush = Math.min(Math.max(0, minD - gd), (walkingNow ? 0.7 : 0.6) * dt);
      this._aptCamPos.x += (gdx / Math.max(1e-4, gd)) * gpush;
      this._aptCamPos.z += (gdz / Math.max(1e-4, gd)) * gpush;
    }
    // Final post-push speed guard: the radial push above must not exceed the
    // same per-frame camera/target budget as smoothing/path movement.
    if (displayed) {
      var pgx = this._aptCamPos.x - displayed.x, pgy = this._aptCamPos.y - displayed.y, pgz = this._aptCamPos.z - displayed.z;
      var pgl = Math.hypot(pgx, pgy, pgz), pgmax = (walkingNow ? 1.35 : 1.05) * stepDt;
      if (pgl > pgmax && pgl > 1e-5) { var pgr = pgmax / pgl; this._aptCamPos.x = displayed.x + pgx * pgr; this._aptCamPos.y = displayed.y + pgy * pgr; this._aptCamPos.z = displayed.z + pgz * pgr; }
    }
    if (displayedTgt) {
      var ptgx = this._aptCamTarget.x - displayedTgt.x, ptgy = this._aptCamTarget.y - displayedTgt.y, ptgz = this._aptCamTarget.z - displayedTgt.z;
      var ptgl = Math.hypot(ptgx, ptgy, ptgz), ptgmax = 1.35 * stepDt;
      if (ptgl > ptgmax && ptgl > 1e-5) { var ptgr = ptgmax / ptgl; this._aptCamTarget.x = displayedTgt.x + ptgx * ptgr; this._aptCamTarget.y = displayedTgt.y + ptgy * ptgr; this._aptCamTarget.z = displayedTgt.z + ptgz * ptgr; }
    }
    if (this._aptCamPos.y < 0.58) this._aptCamPos.y = 0.58;
    // Immediate self-healing: never keep the actual rendered camera outside the
    // allowed room/door corridor or behind a wall/foreground occluder.
    if (!orbit && !want.walking && !this._aptCamPath && want.mode !== 'overview' && want.mode !== 'presentation') {
      var checkRoom = destRoomNow || ((this._aptRoomAtWorld && this._aptRoomAtWorld(want.target.x, want.target.z)) || '');
      var camOk = !checkRoom || aptCameraAllowed(this, checkRoom, this._aptCamPos, want.target);
      var blockedActual = false;
      if (now - (this._aptCamCheckAt || 0) > 0.12 && camOk) {
        this._aptCamCheckAt = now;
        try {
          var fa = want.fitActors || [this];
          var ba = fa.map(function (a) { return boundsForActor(this, a); }, this);
          blockedActual = aptCountBlocked(this, this._aptCamPos, fa, ba, checkRoom) > 0;
        } catch (e) {}
      }
      if (!camOk || blockedActual) {
        if (!this._aptReady) {
          // Initial page/model setup: place the camera directly into the first
          // settled apartment view instead of animating across the whole flat.
          this._aptCamPos = { x: want.pos.x, y: want.pos.y, z: want.pos.z };
          this._aptCamTarget = { x: want.target.x, y: want.target.y, z: want.target.z };
          this._aptFov = want.fov;
          this._aptCamPath = null;
          this._aptCamCheckAt = now;
        } else {
          // Re-route via the real doorway or a calm direct glide instead of teleporting.
          var retryPath = checkRoom ? this._aptStartCamPath(checkRoom, want.pos, now) : null;
          if (!retryPath) {
            var fromP = { x: this._aptCamPos.x, y: this._aptCamPos.y, z: this._aptCamPos.z };
            var lenD = Math.hypot(want.pos.x - fromP.x, want.pos.y - fromP.y, want.pos.z - fromP.z);
            retryPath = { pts: [{ x: want.pos.x, y: want.pos.y, z: want.pos.z }], origin: fromP,
              goal: { x: want.pos.x, y: want.pos.y, z: want.pos.z }, idx: 0, start: now,
              duration: Math.max(0.8, Math.min(4.5, lenD / 1.02)), len: lenD };
          }
          this._aptCamPath = retryPath;
          this._aptCamCheckAt = now;
        }
      }
    }
    // A changed occlusion result must not snap back to the preset in one frame.
    var limited = false;
    if (displayed && !snap && !want.walking && want.fitActors) {
      var prev = displayed;
      var sx = this._aptCamPos.x-prev.x, sy = this._aptCamPos.y-prev.y, sz = this._aptCamPos.z-prev.z;
      var distance = Math.hypot(sx,sy,sz), maxStep = 4.5*Math.min(.06,dt);
      if (distance > maxStep) {
        var ratio = maxStep/distance;
        this._aptCamPos = {x:prev.x+sx*ratio,y:prev.y+sy*ratio,z:prev.z+sz*ratio};
        limited = true;
      }
    }
    // Check the interpolated viewpoint, including frames crossing a doorway.
    if (want.fitActors && (limited || orbit || want.walking || this._aptCamPath || this._aptCameraViewKey !== want.viewKey || snap || this._aptWalkCutawayPending)) {
      this._aptWalkCutawayPending = !!want.walking;
      this._aptWalkCutaway = !!want.walking;
      var cameraBounds = want.fitActors.map(function (actor) { return boundsForActor(this, actor); }, this);
      this._aptRestoreConcealed();
      var hidden = [];
      for (var layer = 0; layer < 3; layer++) {
        var foreground = aptBlockersFor(this, this._aptCamPos, want.fitActors, cameraBounds);
        if (!foreground.length) break;
        hidden = hidden.concat(foreground);
        this._aptConcealBlockers(hidden, 650, now);
      }
    }
    this._aptCameraModeEffective = want.mode;
    this._aptCameraViewKey = want.viewKey || '';
    var farTarget = want.mode === 'overview' ? Math.max(120, Number(want.far) || 120) : 58;
    this._aptCameraFar = farTarget;
    if (Math.abs(this.camera.far - farTarget) > 0.01) { this.camera.far = farTarget; }
    if (Math.abs(this.camera.fov - this._aptFov) > 0.02) this.camera.fov = this._aptFov;
    this.camera.position.set(this._aptCamPos.x, this._aptCamPos.y, this._aptCamPos.z);
    this.camera.up.set(0, 1, 0);
    this.camera.lookAt(this._aptCamTarget.x, this._aptCamTarget.y, this._aptCamTarget.z);
    // Angular-speed guard: a moving target or doorway waypoint may never whip
    // the view faster than a calm human operator (65°/s walking, 42°/s settled).
    var TQ = root.THREE;
    if (TQ) {
      // A camera that did not move this frame must not keep slerping an old
      // roll offset: snap the stored orientation to the exact look-at result.
      var staticCam = !!(displayed && displayedTgt
        && Math.hypot(this._aptCamPos.x - displayed.x, this._aptCamPos.y - displayed.y, this._aptCamPos.z - displayed.z) < 0.0004
        && Math.hypot(this._aptCamTarget.x - displayedTgt.x, this._aptCamTarget.y - displayedTgt.y, this._aptCamTarget.z - displayedTgt.z) < 0.0004);
      if (!this._aptQuat || snap || staticCam) {
        this._aptQuat = this.camera.quaternion.clone();
      } else {
        var qWanted = this.camera.quaternion.clone();
        var maxRad = (walkingNow ? 38 : 27) * Math.PI / 180 * Math.max(0.001, dt);
        var qAng = this._aptQuat.angleTo(qWanted);
        if (isFinite(qAng) && qAng > maxRad) {
          this._aptQuat.slerp(qWanted, maxRad / qAng);
        } else if (isFinite(qAng) && qAng > 0.0022) {
          this._aptQuat.copy(qWanted);
        }
        this.camera.quaternion.copy(this._aptQuat);
      }
    }
    if (want.fitActors && want.fitTarget) {
      try {
        var reqLive = measureActorsFov(this.camera.position, want.fitTarget, want.fitActors, 0.90, 0.86, this.camera.aspect || 1);
        if (isFinite(reqLive) && reqLive + 0.8 > this._aptFov) {
          var needFov = Math.min(88, reqLive + 0.8);
          // Smooth zoom, but immediately protect against cropping body parts.
          var nextFov = this._aptFov + (needFov - this._aptFov) * Math.min(1, dt * 9.0);
          if (reqLive + 0.4 > nextFov) nextFov = needFov;
          this._aptFov = nextFov;
          this.camera.fov = this._aptFov;
        }
      } catch (e) {}
    }
    if (this._camMinDist != null) { this._camDist = Math.hypot(this._aptCamPos.x - this._aptCamTarget.x, this._aptCamPos.z - this._aptCamTarget.z); }
    this.camera.updateProjectionMatrix();
    if (!snap && !want.walking && !this._aptCamPath && want.pos && want.pos.x != null) {
      var nearGoal = Math.hypot(this._aptCamPos.x - want.pos.x, this._aptCamPos.z - want.pos.z) < 0.35;
      if (nearGoal) {
        // Logical view room is the actor's room; a verified door-aligned camera
        // spot in the hallway still belongs to that view and must not trigger
        // another corridor path on the next frame.
        var nearRoom = destRoomNow || (this._aptRoomAtWorld && this._aptRoomAtWorld(want.pos.x, want.pos.z)) || this._aptStableRoom;
        if (this._aptStableRoom !== nearRoom) { this._aptStableRoom = nearRoom; this._aptStableSince = now; }
        if (!this._aptReady) {
          if (!this._aptStableSince) this._aptStableSince = now;
          if (now - this._aptStableSince >= 0.9) this._aptReady = true;
        }
      }
    }
    this._aptLastApplyWall = nowS();
  };

  // -----------------------------------------------------------------------
  // v80.1 additional residents: every visible extra resident is rendered with
  // its real avatar GLB (own skeleton, mixer, clip map and scene node).  No
  // primitive proxies, no labels and no debug geometry are ever added.
  // -----------------------------------------------------------------------
  function residentHashKey(s) {
    var h = 0, str = String(s || '');
    for (var i = 0; i < str.length; i++) h = (h * 31 + str.charCodeAt(i)) & 0x7fffffff;
    return h || 1;
  }
  A.prototype._aptResidentModelUrl = function (avatar, outfit, ctx) {
    var ver = '';
    if (typeof document !== 'undefined' && document.querySelector) {
      var meta = document.querySelector('meta[name="mateo-build"]');
      if (meta && meta.content) ver = '?v=' + encodeURIComponent(meta.content);
    }
    var file = (outfit === 'nude' || outfit === 'privat') ? 'nude' : outfit;
    var url = '/api/avatar/3d/model/' + encodeURIComponent(avatar) + '/' + encodeURIComponent(file) + ver;
    if (ctx) url += (url.indexOf('?') >= 0 ? '&' : '?') + 'context=' + encodeURIComponent(ctx);
    return url;
  };
  A.prototype._aptResidentDesired = function (marker, idx) {
    var room = String((marker && marker.room) || 'living');
    var scene = String((marker && marker.scene) || sceneForRoom(room));
    var baseArea = room === 'sauna' || room === 'bathroom' || scene === 'sauna' || scene === 'bathroom';
    var ctx = (room === 'sauna' || scene === 'sauna') ? 'sauna' : ((room === 'bathroom' || scene === 'bathroom') ? 'bathroom' : '');
    var outfit = String((marker && marker.outfit) || 'alltag');
    if (outfit === 'privat') outfit = 'nude';
    if (baseArea) outfit = 'basis';
    if ((outfit === 'nude' || outfit === 'basis') && !this.privateOn && !(outfit === 'basis' && baseArea)) outfit = 'alltag';
    if (!/^(alltag|sport|nude|basis)$/.test(outfit)) outfit = 'alltag';
    var clip = String((marker && (marker.clip || marker.activity || '')) || '');
    return { room: room, scene: scene, ctx: ctx, outfit: outfit, clip: clip, baseArea: baseArea, idx: idx };
  };
  A.prototype._aptDisposeResidentActor = function (actor) {
    if (!actor) return;
    actor.token = (actor.token || 0) + 1;
    if (actor.root) {
      try { if (this._disposeRoot) this._disposeRoot(actor.root); else if (actor.root.parent) actor.root.parent.remove(actor.root); } catch (e) {}
    }
    if (actor.actor && actor.actor.root && actor.actor.root.parent) {
      try { actor.actor.root.parent.remove(actor.actor.root); } catch (e2) {}
    }
    actor.root = null; actor.actor = null; actor.loadedOutfit = ''; actor.loading = false;
  };
  A.prototype._aptLoadResidentActor = function (actor, want) {
    var self = this;
    actor.token = (actor.token || 0) + 1;
    var token = actor.token;
    actor.loading = true; actor.error = ''; actor.retryAt = 0;
    actor.avatar = actor.avatar || '';
    var url = this._aptResidentModelUrl(actor.avatar, want.outfit, want.ctx);
    var headers = this.options && this.options.authHeaders ? this.options.authHeaders() : {};
    try { if (this._loadAnims) this._loadAnims(); } catch (e0) {}
    this._modelBytes(url, headers).then(function (buf) {
      if (!buf || actor.token !== token || !self._residentActors || self._residentActors[actor.key] !== actor) return null;
      return new Promise(function (resolve, reject) {
        self.loader.parse(buf, '', function (gltf) { resolve(gltf); }, reject);
      });
    }).then(function (gltf) {
      if (!gltf || actor.token !== token || !self._residentActors || self._residentActors[actor.key] !== actor) return;
      if ((want.outfit === 'nude' || want.outfit === 'basis') && !self.privateOn && !(want.outfit === 'basis' && want.baseArea)) return;
      var comp = self._createCompanionActor(gltf, actor.avatar, want.outfit);
      comp.key = actor.key;
      comp.modelContext = want.ctx || '';
      comp.root.name = 'resident_actor_' + actor.key;
      comp.root.visible = false;
      comp.root.position.set(0, 0, 0); comp.root.rotation.set(0, 0, 0);
      self.scene.add(comp.root);
      actor.actor = comp;
      actor.root = comp.root;
      actor.loadedOutfit = want.outfit;
      actor.loadedContext = want.ctx || '';
      actor.loading = false;
      actor.error = '';
      actor.failCount = 0;
      actor.placed = false;
      actor.moving = false;
      actor.clip = '';
      actor.currentPlay = '';
      actor.force = true;
      actor.lastStepAt = 0;
      actor.placementReady = false;
    }).catch(function (err) {
      if (actor.token !== token) return;
      actor.loading = false;
      actor.failCount = (actor.failCount || 0) + 1;
      actor.error = String((err && err.message) || err || 'load failed').slice(0, 180);
      actor.retryAt = nowS() + Math.min(6000, 900 * Math.pow(1.7, Math.min(5, actor.failCount)));
    });
  };
  A.prototype._aptResidentAnchorLocal = function (key, room, idx) {
    var rd = roomDef(room) || {};
    var bounds = rd.bounds_local || null;
    var dl = rd.default_target_local || { x: 0, z: 0 };
    var hash = residentHashKey(key);
    // Prefer side positions instead of the room/camera centre so additional
    // residents do not stand in front of a seated primary or the camera line.
    var side = ((hash + (idx || 0)) % 2) ? 1 : -1;
    var span = bounds ? Math.min(2.1, Math.max(1.25, (bounds.x1 - bounds.x0) * 0.27)) : 1.4;
    var lx = Number(dl.x) + side * span;
    var lz = Number(dl.z) - 0.18 + (((hash >> 2) % 3) - 1) * 0.18;
    if (bounds) {
      lx = clamp(lx, bounds.x0 + 0.34, bounds.x1 - 0.34);
      lz = clamp(lz, bounds.z0 + 0.34, bounds.z1 - 0.34);
    }
    return { x: lx, z: lz };
  };
  A.prototype._aptGroundResidentActor = function (actor, clip) {
    var comp = actor && actor.actor;
    if (!comp || !comp.root) return;
    var room = actor.room || 'living';
    var scene = actor.scene || sceneForRoom(room);
    var anchor = actor.anchorLocal || this._aptResidentAnchorLocal(actor.key, room, actor.index || 0);
    if (!this._aptAnchors) this._aptAnchors = {};
    var saved = {
      compRoom: this.compRoom, compLogicalScene: this.compLogicalScene,
      sceneAnchorComp: this._sceneAnchorCurrentComp, bathAnchorComp: this._bathAnchorCurrentComp,
      homeActive: this._homeActive, duo: this.duo, duoB: this._duoB, compAction: this.compAction,
      compWalkState: this.compWalkState, aptAnchorComp: this._aptAnchors.companion,
      aptBlendComp: this._aptBlendCompanion
    };
    try {
      this.compRoom = room;
      this.compLogicalScene = scene;
      this._sceneAnchorCurrentComp = null;
      this._bathAnchorCurrentComp = null;
      this._aptAnchors.companion = { x: anchor.x, z: anchor.z };
      this._duoB = { x: 0, z: 0, yaw: 0 };
      this.duo = { active: false, pairId: '', placement: 'parallel', gaze: false, tuning: null };
      this.compAction = null;
      this.compWalkState = null;
      this._aptBlendCompanion = null;
      this._groundCompanionPose(comp, clip);
    } finally {
      this.compRoom = saved.compRoom;
      this.compLogicalScene = saved.compLogicalScene;
      this._sceneAnchorCurrentComp = saved.sceneAnchorComp;
      this._bathAnchorCurrentComp = saved.bathAnchorComp;
      this._homeActive = saved.homeActive;
      this.duo = saved.duo;
      this._duoB = saved.duoB;
      this.compAction = saved.compAction;
      this.compWalkState = saved.compWalkState;
      if (this._aptAnchors) this._aptAnchors.companion = saved.aptAnchorComp;
      this._aptBlendCompanion = saved.aptBlendComp;
    }
    comp.root.visible = true;
  };
  A.prototype._aptPlayResidentClip = function (actor, clip, time, dt, force) {
    var comp = actor && actor.actor;
    if (!comp || !comp.root || !comp.mixer) return false;
    var savedComp = this.companion, savedLiving = this.living;
    try {
      this.companion = comp;
      var ok = this._playCompanion(clip, time, !!force || actor.force);
      actor.force = false;
      if (!ok) return false;
      this._resetCompanionFace(comp);
      comp.mixer.update(Math.max(0, Math.min(0.12, Number(dt) || 0)));
      actor.currentPlay = clip;
      return true;
    } finally {
      this.companion = savedComp;
      this.living = savedLiving;
    }
  };
  A.prototype._rebuildResidentActorClips = function () {
    if (!this._residentActors || !this._rebuildClipMap) return;
    var self = this;
    Object.keys(this._residentActors).forEach(function (key) {
      var actor = self._residentActors[key];
      var comp = actor && actor.actor;
      if (!comp || !comp._retarget || !comp.root) return;
      var saved = {
        root: self.root, bones: self.bones, rest: self.rest, restPos: self.restPos,
        armTargets: self.armTargets, _retarget: self._retarget, _retargetAvatar: self._retargetAvatar,
        _retargetClips: self._retargetClips, _rootFrames: self._rootFrames, clipMap: self.clipMap
      };
      try {
        self.root = comp.root; self.bones = comp.bones; self.rest = comp.rest; self.restPos = comp.restPos;
        self.armTargets = comp.armTargets; self._retarget = comp._retarget; self._retargetAvatar = comp._retargetAvatar;
        self._retargetClips = comp._retargetClips; self._rootFrames = comp._rootFrames;
        self._rebuildClipMap();
        comp.clipMap = self.clipMap; comp._retargetClips = self._retargetClips;
      } catch (e) {
      } finally {
        self.root = saved.root; self.bones = saved.bones; self.rest = saved.rest; self.restPos = saved.restPos;
        self.armTargets = saved.armTargets; self._retarget = saved._retarget; self._retargetAvatar = saved._retargetAvatar;
        self._retargetClips = saved._retargetClips; self._rootFrames = saved._rootFrames; self.clipMap = saved.clipMap;
      }
    });
  };
  A.prototype._aptResidentPathFor = function (marker, actor, anchorLocal) {
    var room = actor.room;
    var pts = [];
    function push(x, z) {
      if (!isFinite(x) || !isFinite(z)) return;
      var last = pts[pts.length - 1];
      if (!last || Math.hypot(x - last.x, z - last.z) > 0.025) pts.push({ x: Number(x), z: Number(z) });
    }
    if (marker && marker.enter && marker.from) {
      push(Number(marker.from.x), Number(marker.from.z));
      if (Array.isArray(marker.route)) marker.route.forEach(function (p) { push(Number(p.x), Number(p.z)); });
      if (marker.target) push(Number(marker.target.x), Number(marker.target.z));
      if (pts.length > 1) return pts;
    }
    var wp = transformPointByRoom(room, anchorLocal.x, anchorLocal.z);
    if (actor.root && actor.placed) {
      var cur = { x: actor.root.position.x, z: actor.root.position.z };
      if (Math.hypot(cur.x - wp.x, cur.z - wp.z) > 0.75) { push(cur.x, cur.z); push(wp.x, wp.z); return pts; }
    }
    return [{ x: wp.x, z: wp.z }];
  };
  A.prototype._stepResidentActors = function (nowIn, dtIn) {
    var self = this, now = isFinite(Number(nowIn)) ? Number(nowIn) : nowS();
    var dt = Math.max(0, Math.min(0.12, Number(dtIn) || 0));
    if (!this._residentActors) this._residentActors = {};
    var map = this._residentActors;
    if (!this.apartmentMode || this.presentationMode || !this.scene || !this.options || !this.options.getResidentActors) {
      Object.keys(map).forEach(function (k) { if (map[k].root) map[k].root.visible = false; });
      return;
    }
    var markers = this.options.getResidentActors() || [];
    var primaryAv = String(this.avatar || this.loadedAvatar || '');
    var companionAv = String((this.companion && this.companion.avatar) || '');
    var seenAv = {};
    if (primaryAv) seenAv[primaryAv] = 1;
    if (companionAv) seenAv[companionAv] = 1;
    var filtered = [];
    for (var mi = 0; mi < markers.length; mi++) {
      var mk = markers[mi];
      if (!mk || !mk.avatar || seenAv[mk.avatar]) continue;
      seenAv[mk.avatar] = 1;
      filtered.push(mk);
    }
    // Quality first: fully rendered additional residents are capped per device.
    // Residents above the cap stay fully simulated/persisted in the world state
    // but are not drawn and never replaced with primitive geometry.
    var cap = this._propLow ? 1 : 2;
    var activeMarkers = filtered.slice(0, cap);
    var activeKeys = {};
    var visRooms = this._aptVisibleRooms() || [];
    var placedList = [];
    activeMarkers.forEach(function (m, idx) {
      var key = m.key || ('resident_' + m.avatar);
      var want = self._aptResidentDesired(m, idx);
      var actor = map[key];
      if (!actor) actor = map[key] = { key: key, token: 0, loading: false, failCount: 0, retryAt: 0, index: idx, placed: false };
      actor.index = idx;
      actor.marker = m;
      actor.room = want.room;
      actor.scene = want.scene;
      actor.anchorLocal = self._aptResidentAnchorLocal(key, want.room, idx);
      actor.targetClip = want.clip;
      actor.outfitWant = want.outfit;
      actor.ctxWant = want.ctx;
      activeKeys[key] = 1;
      var avChanged = String(actor.avatar || '') !== String(m.avatar || '');
      if (avChanged) {
        // One scene node/actor per resident key.  Never keep an old actor from a
        // different avatar id visible while loading the replacement.
        self._aptDisposeResidentActor(actor);
        actor.avatar = String(m.avatar || '');
        actor.outfit = ''; actor.loadedOutfit = ''; actor.loadedContext = '';
        actor.sig = ''; actor.placed = false;
      }
      if (!actor.root && !actor.loading) {
        if (!actor.avatar) actor.avatar = String(m.avatar || '');
        if (!actor.retryAt || now >= actor.retryAt) {
          if (actor.outfit !== want.outfit || !actor.loadedOutfit || actor.loadedContext !== want.ctx || actor.error) {
            actor.outfit = want.outfit;
            self._aptLoadResidentActor(actor, want);
          }
        }
      } else if (actor.root && (actor.loadedOutfit !== want.outfit || actor.loadedContext !== want.ctx)) {
        // Outfit/room context change: load the correct real model first and
        // keep the previous full model hidden (never show a placeholder).
        if (!actor.loading) {
          self._aptDisposeResidentActor(actor);
          actor.outfit = want.outfit;
          self._aptLoadResidentActor(actor, want);
        }
      }
      var sig = [want.room, want.scene, want.clip, want.outfit, m.plan_seq || 0, m.enter ? 1 : 0].join('|');
      if (actor.root && (!actor.placed || actor.sig !== sig)) {
        var path = self._aptResidentPathFor(m, actor, actor.anchorLocal);
        actor.path = path;
        var len = 0;
        for (var pi = 1; pi < path.length; pi++) len += Math.hypot(path[pi].x - path[pi - 1].x, path[pi].z - path[pi - 1].z);
        if (!actor.placed) {
          if (len > 0.12) {
            actor.moving = true; actor.moveStart = now;
            actor.moveDur = Math.max(0.45, Math.min(20, Number(m.travel_s) || len / 1.28 || 0.7));
          } else {
            actor.moving = false; actor.root.position.x = path[0].x; actor.root.position.z = path[0].z;
            actor.root.position.y = Number((layout() || {}).floorY) || 0.0155;
            actor.placed = true;
          }
        } else if (len > 0.12) {
          actor.moving = true; actor.moveStart = now;
          actor.moveDur = Math.max(0.45, Math.min(20, Number(m.travel_s) || len / 1.28 || 0.7));
        } else {
          actor.moving = false;
        }
        actor.sig = sig;
        actor.force = true;
        actor.clipStarted = now;
      }
      if (!actor.root) return;
      var comp = actor.actor;
      var roomVisible = visRooms.indexOf(actor.room) >= 0;
      var playingClip = actor.targetClip || 'stand';
      var playTime = 0;
      var forcePlay = !!actor.force;
      if (actor.moving && actor.path && actor.path.length > 1) {
        var u = Math.max(0, Math.min(1, (now - actor.moveStart) / Math.max(0.2, actor.moveDur)));
        var total = 0, segs = [];
        for (var si = 1; si < actor.path.length; si++) {
          var sl = Math.hypot(actor.path[si].x - actor.path[si - 1].x, actor.path[si].z - actor.path[si - 1].z);
          segs.push(sl); total += sl;
        }
        var targetD = total * u, acc = 0, px = actor.path[0].x, pz = actor.path[0].z, yaw = comp.root.rotation.y;
        for (var sj = 0; sj < segs.length; sj++) {
          if (targetD <= acc + segs[sj] || sj === segs.length - 1) {
            var ff = segs[sj] > 1e-5 ? Math.max(0, Math.min(1, (targetD - acc) / segs[sj])) : 1;
            px = actor.path[sj].x + (actor.path[sj + 1].x - actor.path[sj].x) * ff;
            pz = actor.path[sj].z + (actor.path[sj + 1].z - actor.path[sj].z) * ff;
            yaw = Math.atan2(actor.path[sj + 1].x - actor.path[sj].x, actor.path[sj + 1].z - actor.path[sj].z);
            break;
          }
          acc += segs[sj];
        }
        comp.root.position.set(px, Number((layout() || {}).floorY) || 0.0155, pz);
        comp.root.rotation.set(0, yaw, 0, 'YXZ');
        comp.root.visible = roomVisible;
        comp.root.updateMatrixWorld(true);
        if (u >= 1) {
          actor.moving = false; actor.placed = true; actor.force = true; actor.clipStarted = now;
          actor.root.position.x = actor.path[actor.path.length - 1].x;
          actor.root.position.z = actor.path[actor.path.length - 1].z;
        } else {
          playingClip = comp.clipMap && comp.clipMap['a2_gehstil_03'] ? 'a2_gehstil_03' : (comp.clipMap && comp.clipMap['a2_bewegung_02'] ? 'a2_bewegung_02' : (comp.clipMap && comp.clipMap.stand ? 'stand' : ''));
          playTime = now - actor.moveStart;
        }
      }
      if (!actor.moving && actor.placed) {
        if (!comp.clipMap || !comp.clipMap[playingClip]) {
          var fallback = comp.clipMap && comp.clipMap.stand ? 'stand' : '';
          if (actor.scene === 'sofa' && comp.clipMap && comp.clipMap.seated) fallback = 'seated';
          if (!fallback && comp.clipMap) { var ck = Object.keys(comp.clipMap); fallback = ck[0] || ''; }
          playingClip = fallback;
        }
      }
      if (playingClip && comp.mixer) {
        if (actor.currentPlay !== playingClip || forcePlay || actor.force) {
          self._aptPlayResidentClip(actor, playingClip, 0, 0, true);
          actor.clipStarted = now;
          actor.currentPlay = playingClip;
          if (comp.action) comp.action.time = 0;
        } else {
          self._aptPlayResidentClip(actor, playingClip, 0, dt, false);
        }
        if (comp.mixer) comp.mixer.update(dt);
      }
      if (!actor.moving && actor.placed && playingClip) self._aptGroundResidentActor(actor, playingClip);
      comp.root.visible = roomVisible && !!(comp.bodyMesh || comp.root);
      placedList.push(actor);
    });
    // Dispose stale residents not present in the configured marker list at all.
    var markerKeys = {};
    filtered.forEach(function (m, idx) { markerKeys[m.key || ('resident_' + m.avatar)] = 1; });
    Object.keys(map).forEach(function (key) {
      var actor = map[key];
      if (!markerKeys[key] && actor && !actor.loading) {
        self._aptDisposeResidentActor(actor);
        delete map[key];
      } else if (!activeKeys[key] && actor && actor.root) {
        actor.root.visible = false;
      }
    });
    // Separation: keep extra residents clear of primary, companion and each
    // other when they share a room.  Furniture animations already encode their
    // own permitted contacts; this only prevents standing/floor overlaps.
    function roomOfPos(p) { return self._aptRoomAtWorld ? (self._aptRoomAtWorld(p.x, p.z) || '') : ''; }
    var occupied = [];
    if (this.root && this.root.visible) occupied.push({ x: this.root.position.x, z: this.root.position.z, room: roomOfPos(this.root.position) });
    if (this.companion && this.companion.root && this.companion.root.visible) occupied.push({ x: this.companion.root.position.x, z: this.companion.root.position.z, room: roomOfPos(this.companion.root.position) });
    placedList.forEach(function (actor) {
      var comp = actor.actor; if (!comp || !comp.root || !comp.root.visible) return;
      if (actor.moving) return;
      var room = roomOfPos(comp.root.position) || actor.room;
      for (var oi = 0; oi < occupied.length; oi++) {
        var o = occupied[oi];
        if (o.room && room && o.room !== room) continue;
        var dx = comp.root.position.x - o.x, dz = comp.root.position.z - o.z;
        var dist = Math.hypot(dx, dz);
        var minSep = 1.02;
        if (dist < minSep) {
          var hash = residentHashKey(actor.key + '|' + oi);
          var ang = dist > 0.02 ? Math.atan2(dz, dx) : ((hash % 360) * Math.PI / 180);
          var shift = minSep - dist + 0.03;
          var nx = Math.cos(ang), nz = Math.sin(ang);
          comp.root.position.x += nx * shift;
          comp.root.position.z += nz * shift;
          comp.root.updateMatrixWorld(true);
          if (comp._lastBounds) {
            comp._lastBounds.minX += nx * shift; comp._lastBounds.maxX += nx * shift;
            comp._lastBounds.minZ += nz * shift; comp._lastBounds.maxZ += nz * shift;
          }
        }
      }
      occupied.push({ x: comp.root.position.x, z: comp.root.position.z, room: room });
    });
    // Camera-line clearance: a standing/free-floor extra resident must not block
    // the current camera view of the primary/companion (e.g. standing right in
    // front of the lens while the primary sits on the sofa/bed).  Shift the
    // extra resident laterally inside its room to a walkable side position.
    try {
      var cam = this.camera ? this.camera.position : null;
      var camTgt = this._aptCamTarget || (this.root ? this.root.position : null);
      if (cam && camTgt) {
        var lvx = camTgt.x - cam.x, lvz = camTgt.z - cam.z, lvlen = Math.hypot(lvx, lvz);
        if (lvlen > 0.45) {
          var tgtRoom = this._aptRoomAtWorld ? (this._aptRoomAtWorld(camTgt.x, camTgt.z) || '') : '';
          placedList.forEach(function (actor) {
            var comp = actor.actor; if (!comp || !comp.root || !comp.root.visible || actor.moving) return;
            if (tgtRoom && actor.room && actor.room !== tgtRoom) return;
            var ep = self._poseInfoFor ? self._poseInfoFor(comp.currentClip || '') : {};
            if (/seat|lie|bed_|floor/.test(String((ep && ep.type) || ''))) return;
            var px = comp.root.position.x, pz = comp.root.position.z;
            var rx = px - cam.x, rz = pz - cam.z;
            var t = (rx * lvx + rz * lvz) / (lvlen * lvlen);
            if (t <= 0.06 || t >= 1.04) return;
            var lateral = (rx * lvz - rz * lvx) / lvlen;
            var minLat = 0.82;
            if (Math.abs(lateral) >= minLat) return;
            var dir = lateral >= 0 ? 1 : -1;
            var shift = (minLat - Math.abs(lateral)) + 0.24;
            var sx = (-lvz / lvlen) * dir * shift, sz = (lvx / lvlen) * dir * shift;
            var rd = roomDef(actor.room), b = rd && rd.bounds_local;
            var loc = worldToLocalPoint(actor.room, px + sx, pz + sz);
            if (b) {
              loc.x = clamp(loc.x, b.x0 + 0.34, b.x1 - 0.34);
              loc.z = clamp(loc.z, b.z0 + 0.34, b.z1 - 0.34);
            }
            var wp = transformPointByRoom(actor.room, loc.x, loc.z);
            var nav = root.__MATEO_NAV;
            if (nav && nav.walkable && !nav.walkable(wp.x, wp.z)) {
              // Try the opposite side if the first side is outside walkable floor.
              sx = -sx; sz = -sz;
              loc = worldToLocalPoint(actor.room, px + sx, pz + sz);
              if (b) {
                loc.x = clamp(loc.x, b.x0 + 0.34, b.x1 - 0.34);
                loc.z = clamp(loc.z, b.z0 + 0.34, b.z1 - 0.34);
              }
              wp = transformPointByRoom(actor.room, loc.x, loc.z);
              if (nav && nav.walkable && !nav.walkable(wp.x, wp.z)) return;
            }
            var ddx = wp.x - px, ddz = wp.z - pz;
            comp.root.position.x = wp.x; comp.root.position.z = wp.z;
            comp.root.updateMatrixWorld(true);
            if (comp._lastBounds) {
              comp._lastBounds.minX += ddx; comp._lastBounds.maxX += ddx;
              comp._lastBounds.minZ += ddz; comp._lastBounds.maxZ += ddz;
            }
          });
        }
      }
    } catch (eCamLine) {}
    // Keep the apartment camera/render state aware of actor rooms.
    if (this._aptVisibility) this._aptVisibility();
  };
  // Keep _frame from overriding the apartment camera on resize/events.
  A.prototype._frame = function () {
    if (this.apartmentMode) {
      if (this._stepResidentActors) { try { this._stepResidentActors(nowS(), 0); } catch (eRS) {} }
      this._aptApplyCamera(true); return;
    }
    if (this._residentActors) {
      Object.keys(this._residentActors).forEach(function (k) {
        var a = this._residentActors[k]; if (a && a.root) a.root.visible = false;
      }, this);
    }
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

  // Hard lower bound for avatar-facing illumination. Day/night phases may change
  // background colour and room lamps, but the avatar itself must never be dim.
  var AVATAR_LIGHT_FLOOR = { ambient: 0.90, key: 1.18, fill: 0.62, rim: 0.48, exposure: 1.04 };

  A.prototype.setApartmentDayLight = function (hour, occupiedRooms, phaseOverride) {
    if (!this.apartmentMode) return null;
    var L = layout(), lightCfg = (L && L.lighting) || {};
    var phases = lightCfg.phases || {};
    var h = ((Number(hour) % 24) + 24) % 24;
    var phaseId = phaseOverride || (h >= 21 || h < 6 ? 'night' : h < 10 ? 'morning' : h < 17 ? 'day' : 'evening');
    var p = phases[phaseId] || phases.day || { ambient: .95, key: 1.24, fill: .68, rim: .54, bg: '#c8d9e6', exposure: 1.08 };
    var T = root.THREE;
    var base = this._aptLights();
    if (!this._aptColorScratch) this._aptColorScratch = { bg: new T.Color(), key: new T.Color() };
    if (this.scene.background && this.scene.background.isColor) this.scene.background.set(this.presentationMode ? '#000000' : (p.bg || '#c8d9e6'));
    var ambientI = Math.max(AVATAR_LIGHT_FLOOR.ambient, Number(p.ambient) || 0);
    var keyI = Math.max(AVATAR_LIGHT_FLOOR.key, Number(p.key) || 0);
    var fillI = Math.max(AVATAR_LIGHT_FLOOR.fill, Number(p.fill) || 0);
    var rimI = Math.max(AVATAR_LIGHT_FLOOR.rim, Number(p.rim) || 0);
    var exposureI = Math.max(AVATAR_LIGHT_FLOOR.exposure, Number(p.exposure) || 0);
    if (this.ambient) {
      this.ambient.intensity = ambientI;
      this.ambient.color.set(p.keyColor || '#fff7ef');
      this.ambient.groundColor.set(phaseId === 'night' ? 0x485060 : (phaseId === 'evening' ? 0x4e5158 : 0x525a66));
    }
    var dirs = (base && base.dirs) || [];
    dirs.forEach(function (d, i) {
      if (i === 0) { d.light.intensity = keyI; d.light.color.set(p.keyColor || '#ffffff'); }
      else if (i === 1) { d.light.intensity = fillI; d.light.color.set(phaseId === 'night' ? 0xbfd0ee : 0xdbe9ff); }
      else { d.light.intensity = rimI; d.light.color.set(phaseId === 'night' ? 0xdfe6f4 : 0xffffff); }
    });
    if (this.avatarFill) this.avatarFill.intensity = Math.max(0.36, this.avatarFill.intensity || 0);
    if (this.renderer) this.renderer.toneMappingExposure = exposureI;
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
    return { phase: phaseId, hour: h, ambient: this.ambient ? this.ambient.intensity : 0,
      key: keyI, fill: fillI, rim: rimI, exposure: exposureI, roomLights: Object.keys(roomLights).length };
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
      primaryRoomLogical: this.primaryRoom,
      primaryActualRoom: this.root ? (this._aptRoomAtWorld(this.root.position.x, this.root.position.z) || '') : '',
      companionActualRoom: this.companion && this.companion.root ? (this._aptRoomAtWorld(this.companion.root.position.x, this.companion.root.position.z) || '') : '',
      cameraViewKey: this._aptCameraViewKey || '',
      cameraTarget: this._aptCamTarget ? [Math.round(this._aptCamTarget.x * 100) / 100, Math.round(this._aptCamTarget.y * 100) / 100, Math.round(this._aptCamTarget.z * 100) / 100] : null,
      primaryFootY: this.root ? Math.round(this.root.position.y * 1000) / 1000 : null,
      dayPhase: this._aptDayPhase || '',
      overviewSimplified: !!this._aptOverviewSimplified,
      presentationMode: !!this.presentationMode,
      calls: (this.renderer && this.renderer.info && this.renderer.info.render) ? this.renderer.info.render.calls : null,
      triangles: (this.renderer && this.renderer.info && this.renderer.info.render) ? this.renderer.info.render.triangles : null,
      residentActors: this._residentActors ? Object.keys(this._residentActors).map(function (key) {
        var a = this._residentActors[key] || {}, c = a.actor || null, root = a.root || null;
        var skinned = 0, meshes = 0;
        if (root) root.traverse(function (o) { if (o.isSkinnedMesh) skinned++; if (o.isMesh) meshes++; });
        return { key: key, avatar: a.avatar || '', loaded: !!(c && root), isAvatar: !!(c && root && skinned > 0),
          visible: !!(root && root.visible), skinnedMeshes: skinned, meshes: meshes,
          clip: (c && c.currentClip) || '', room: a.room || '', loading: !!a.loading, error: a.error || '',
          moving: !!a.moving, modelUrl: a.avatar ? ('/api/avatar/3d/model/' + a.avatar + '/' + (a.loadedOutfit || '')) : '',
          pos: root ? [Math.round(root.position.x * 1000) / 1000, Math.round(root.position.z * 1000) / 1000] : null };
      }, this) : [],
      residentActorsCap: this._propLow ? 1 : 2,
    };
  };
})(typeof window !== 'undefined' ? window : globalThis);
