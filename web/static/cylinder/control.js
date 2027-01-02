(function () {
  'use strict';
  var BUILD = 'mateo-v91';
  var statusTimer = 0, configTimer = 0, hintTimer = 0, queueSyncTimer = 0;
  var data = null, runtime = null;
  var manualCatalog = [], manualCatalogReady = false;
  var manualQueue = [], manualLoopAllState = false, manualLoopClipState = false;
  var manualLastViewKey = '', manualLastConfigSig = '';
  var pendingCmd = null, pendingPlay = null;
  var pendingQueueKey = '', pendingQueueAt = 0, queueDirty = false, lastLocalQueueEdit = 0;
  var cmdSeq = 0, reloading = false, targetClientId = '';
  var desiredMode = 'live', desiredRevision = 0, liveRequestPending = false, liveRequestBaseRev = 0;
  var activeTab = 'animations';
  var DISC_ENTRIES = [
    { type: 'activity', id: 'disc_knock', name: 'An die Scheibe klopfen (Faust)' },
    { type: 'activity', id: 'disc_wipe_full', name: 'Scheibe wischen (Mikrofasertuch)' },
    { type: 'activity', id: 'disc_wave_place', name: 'Hand anlegen & winken' },
    { type: 'activity', id: 'disc_peek_smile', name: 'Hinausschauen (Hand über den Augen)' }
  ];
  var ACTIVITY_LABELS = {
    relax_breathe: 'Ruhig atmen', look_around: 'Umherschauen', turn_45_wave_back: 'Drehung & Winken',
    turn_90_look_back: 'Blick zurück', turn_180_look: 'Drehung & Umsehen', turn_360_spin: 'Ganze Drehung',
    step_explore: 'Schritte', disc_knock: 'An die Scheibe klopfen (Faust)', disc_wipe_full: 'Scheibe wischen (Mikrofasertuch)',
    disc_wave_place: 'Hand anlegen & winken', disc_peek_smile: 'Hinausschauen (Hand über den Augen)',
    stretch_sit_rest_stand: 'Strecken & Sitzen', sit_relax: 'Entspannt sitzen', sit_to_stand: 'Aufstehen',
    lie_rest: 'Liegen & entspannen', kneel_sequence: 'Knien', crouch_squat: 'Kniebeugen',
    stretch_sequence: 'Dehnen', selfcare: 'Pflegen', dance_short: 'Tanzen', fitness_balance: 'Gymnastik & Balance',
    social_sequence: 'Geste', yoga_sequence: 'Yoga', yoga_meditation: 'Yoga-Meditation',
    ballet_sequence: 'Ballett', gymnastics_sequence: 'Gymnastik', private_rest: 'Private Ruhepose',
    poses_stand: 'Posen & Entspannung', poses_presentation: 'Präsentationspose', poses_sit: 'Sitzpose & Entspannung',
    poses_lie: 'Liegepose & Entspannung', return_center: 'Zurück zur Mitte'
  };
  var MANUAL_CAT_LABELS = { everyday: 'Alltag', gesture: 'Gestik und Emotionen', disc: 'Zylinderinteraktionen', relax: 'Entspannung', poses: 'Posen & Entspannung', yoga: 'Yoga', ballet: 'Ballett', gymnastics: 'Gymnastik', dance: 'Tanz', private: 'Privat' };

  function $(id) { return document.getElementById(id); }
  function setVal(id, v) { var e = $(id); if (e && v !== undefined && v !== null) e.value = v; }
  function setCheck(id, v) { var e = $(id); if (e) e.checked = !!v; }
  function getNum(id, def) { var e = $(id); var n = Number(e && e.value); return isFinite(n) ? n : def; }
  function showHint(text) {
    var h = $('controlHint'); if (h) h.textContent = String(text || '');
    if (hintTimer) clearTimeout(hintTimer);
    if (text) hintTimer = setTimeout(function () { if (h && h.textContent === String(text)) h.textContent = ''; }, 7000);
  }
  function api(path, opts) {
    return fetch(path, Object.assign({ credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, cache: 'no-store' }, opts || {}))
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); });
  }
  function saveConfig(patch) {
    return api('/api/cylinder/config', { method: 'PUT', body: JSON.stringify(patch) })
      .then(function (j) { if (j && j.desired_mode) applyModeFromServer(j.desired_mode, j.desired_mode_revision, false); if (j && j.config) { if (!data) data = {}; data.config = j.config; renderConfig(); } return j; })
      .catch(function (e) { showHint('Speichern fehlgeschlagen: ' + e.message); });
  }

  /* --------------------------- Runtime / status helpers --------------------------- */
  function rt() { return runtime || {}; }
  function manual() { return rt().manual || {}; }
  function isOnline() { return !!rt().online; }
  function isConnected() { return isOnline() && !!rt().wsConnected; }
  function isReady() { return isOnline() && !!rt().ready; }
  function currentMode() {
    if (!isOnline()) return 'unknown';
    var m = manual().mode || rt().mode;
    return m === 'manual' ? 'manual' : 'live';
  }
  function isManualActive() { return isReady() && currentMode() === 'manual' && !!manual().active; }
  function isManualStopped() { return currentMode() === 'manual' && !manual().active && !manual().pending; }
  function activityLabel(id) {
    if (!id) return '–';
    if (ACTIVITY_LABELS[id]) return ACTIVITY_LABELS[id];
    var c = manualCatalog.filter(function (x) { return x.clip === id; })[0];
    return c ? (c.name || id) : id;
  }

  function entriesForCategory(cat) {
    if (cat === 'disc') return DISC_ENTRIES.map(function (e) { return Object.assign({}, e); });
    var out = [];
    manualCatalog.forEach(function (c) {
      if ((c.manual_category || 'everyday') !== cat) return;
      if (c.private && !manualPrivateAllowed()) return;
      out.push({ type: 'clip', clip: c.clip, name: c.name || c.clip });
    });
    out.sort(function (a, b) { return String(a.name).localeCompare(String(b.name), 'de'); });
    return out;
  }
  function manualPrivateAllowed() {
    var c = (data && data.config) || {};
    return !!(c.private_mode && c.outfit === 'nude');
  }
  function runtimeEntry(en) {
    if (!en) return null;
    if (en.type === 'activity' || en.id) return { type: 'activity', id: String(en.id || en.clip || ''), name: en.name || '' };
    if (en.clip) return { type: 'clip', clip: String(en.clip), name: en.name || '' };
    return null;
  }
  function entryKey(en) {
    var e = runtimeEntry(en); if (!e) return '';
    return e.type === 'activity' ? ('activity:' + (e.id || '')) : ('clip:' + (e.clip || ''));
  }
  function serializeEntry(en) {
    var e = runtimeEntry(en) || {};
    return e.type === 'activity'
      ? { type: 'activity', id: e.id, name: en.name || manualEntryLabel(e) }
      : { type: 'clip', clip: e.clip, name: en.name || manualEntryLabel(e) };
  }
  function manualEntryLabel(en) {
    var e = runtimeEntry(en); if (!e) return '';
    if (en.name) return en.name;
    if (e.type === 'activity') {
      var a = DISC_ENTRIES.filter(function (x) { return x.id === e.id; })[0];
      return a ? a.name : activityLabel(e.id);
    }
    var c = manualCatalog.filter(function (x) { return x.clip === e.clip; })[0];
    return c ? (c.name || e.clip) : (e.clip || '');
  }
  function manualEntryAllowed(en) {
    var e = runtimeEntry(en); if (!e) return false;
    if (e.type === 'activity') return DISC_ENTRIES.some(function (a) { return a.id === e.id; });
    if (!e.clip) return false;
    if (!manualCatalogReady) return true;
    var c = manualCatalog.filter(function (x) { return x.clip === e.clip; })[0];
    if (!c) return false;
    if (c.private && !manualPrivateAllowed()) return false;
    return true;
  }
  function queueSnapshotKey(entries, loopAll, loopClip) {
    return JSON.stringify({ e: (entries || []).map(function (en) {
      var e = runtimeEntry(en); return e ? (e.type === 'activity' ? 'a:' + e.id : 'c:' + e.clip) : '';
    }).filter(Boolean), la: !!loopAll, lc: !!loopClip });
  }
  function queueKeys() {
    var m = {};
    manualQueue.forEach(function (en) { var k = entryKey(en); if (k) m[k] = 1; });
    return m;
  }
  function filterManualQueueLocal() {
    var changed = false, seen = {}, kept = [];
    manualQueue.forEach(function (en) {
      var e = runtimeEntry(en);
      if (!e) { changed = true; return; }
      var k = entryKey(e);
      if (seen[k]) { changed = true; return; }
      if (!manualEntryAllowed(e)) { changed = true; return; }
      seen[k] = 1; kept.push({ type: e.type, clip: e.clip, id: e.id, name: en.name || manualEntryLabel(e) });
    });
    if (changed) manualQueue = kept;
    return changed;
  }
  function serializeQueue() { return manualQueue.map(serializeEntry); }

  /* --------------------------- Command delivery + ACK --------------------------- */
  function newCmdId() { cmdSeq++; return 'cmd-' + Date.now().toString(36) + '-' + cmdSeq.toString(36); }
  function sendCommand(action, extra, opts) {
    opts = opts || {};
    var id = newCmdId();
    var payload = Object.assign({ action: action, commandId: id }, extra || {});
    if (targetClientId) payload.clientId = targetClientId;
    if (action.indexOf('manual_') === 0 && action !== 'manual_auto') payload.modeRevision = desiredRevision;
    var rec = { id: id, action: action, sentAt: Date.now(), delivered: 0, acked: false, isPlay: action === 'manual_play' };
    pendingCmd = rec;
    return api('/api/cylinder/command', { method: 'POST', body: JSON.stringify(payload) }).then(function (j) {
      rec.delivered = Number((j && j.delivered) || 0);
      rec.response = j || {};
      if (j && j.desired_mode) applyModeFromServer(j.desired_mode, j.desired_mode_revision, false);
      if (j && j.stale) {
        if (pendingCmd === rec) pendingCmd = null;
        updateUi();
        return j;
      }
      if (rec.delivered > 0) {
        setTimeout(pollStatus, 120); setTimeout(pollStatus, 360); setTimeout(pollStatus, 800);
      }
      if (rec.delivered === 0) {
        if (rec.action === 'manual_auto') {
          // server persisted desired live even without a display connection
        } else if (rec.isPlay) {
          pendingPlay = { at: opts.pendingAt || Date.now() };
          showHint('Zylinderanzeige nicht verbunden – Wiedergabe wartet kurz auf Verbindung.');
        } else {
          showHint('Zylinderanzeige nicht verbunden – Befehl wurde nicht zugestellt.');
        }
        if (pendingCmd === rec) pendingCmd = null;
        updateUi();
      }
      return j;
    }).catch(function (e) {
      if (pendingCmd === rec) pendingCmd = null;
      if (rec.isPlay) pendingPlay = null;
      showHint('Befehl fehlgeschlagen: ' + e.message);
      updateUi();
    });
  }
  function markQueuePending() {
    pendingQueueKey = queueSnapshotKey(manualQueue, manualLoopAllState, manualLoopClipState);
    pendingQueueAt = Date.now();
  }
  function scheduleQueueSync() {
    if (queueSyncTimer) { clearTimeout(queueSyncTimer); queueSyncTimer = 0; }
    if (!isConnected()) { queueDirty = true; return; }
    queueSyncTimer = setTimeout(function () {
      queueSyncTimer = 0;
      if (!isConnected() || pendingCmd || pendingPlay) { queueDirty = true; return; }
      if (currentMode() !== 'manual') { queueDirty = false; return; }
      queueDirty = false;
      markQueuePending();
      sendCommand('manual_set_queue', { entries: serializeQueue(), index: 0, loopAll: manualLoopAllState, loopClip: manualLoopClipState }, {});
      updateUi();
    }, 220);
  }
  function sendPlayNow(ttlAt) {
    pendingPlay = null;
    if (queueSyncTimer) { clearTimeout(queueSyncTimer); queueSyncTimer = 0; }
    queueDirty = false;
    markQueuePending();
    sendCommand('manual_play', { entries: serializeQueue(), index: 0, loopAll: manualLoopAllState, loopClip: manualLoopClipState }, { pendingAt: ttlAt, isPlay: true });
    updateUi();
  }
  function requestPlay() {
    filterManualQueueLocal();
    if (!manualQueue.length) { showHint('Bitte zuerst mindestens eine Animation auswählen.'); renderManualList(); return; }
    if (pendingCmd || pendingPlay) return;
    if (isConnected()) { sendPlayNow(null); }
    else {
      pendingPlay = { at: Date.now() };
      showHint('Zylinderanzeige nicht verbunden – Wiedergabe wartet bis 15 s auf Verbindung.');
      updateUi();
    }
  }
  function pendingPlayAlive() {
    if (!pendingPlay) return false;
    var age = Date.now() - pendingPlay.at;
    // A freshly opened display may need time to load model/clips (especially on Spooky);
    // as long as a display session is actually connected we keep the explicit start
    // pending (visible + cancellable) for up to 90 s. Without any display 25 s max.
    if (isOnline() && rt().wsConnected) return age <= 90000;
    return age <= 25000;
  }
  function flushPendingPlay() {
    if (!pendingPlay) return;
    if (!pendingPlayAlive()) {
      pendingPlay = null;
      showHint('Zylinderanzeige nicht verbunden – Wiedergabe wurde nicht gestartet. Bitte Zylinderanzeige öffnen.');
      updateUi(); return;
    }
    if (!isConnected() || !isReady() || pendingCmd) return;
    if (!manualQueue.length) { pendingPlay = null; updateUi(); return; }
    var at = pendingPlay.at;
    sendPlayNow(at);
  }
  function cancelPending() {
    if (!pendingPlay) return;
    pendingPlay = null;
    showHint('Warten auf Verbindung abgebrochen.');
    updateUi();
  }
  function manualAction(action) {
    if (pendingCmd) return;
    if (!isConnected()) { showHint('Zylinderanzeige nicht verbunden – Aktion wurde nicht gesendet.'); updateUi(); return; }
    sendCommand(action, {}, {});
    updateUi();
  }
  function discardPendingManual() {
    pendingPlay = null;
    if (queueSyncTimer) { clearTimeout(queueSyncTimer); queueSyncTimer = 0; }
    queueDirty = false; pendingQueueKey = ''; pendingQueueAt = 0;
    if (pendingCmd && pendingCmd.action !== 'manual_auto') pendingCmd = null;
  }
  function applyModeFromServer(mode, rev, fromRequest) {
    if (!mode) return;
    mode = mode === 'manual' ? 'manual' : 'live';
    var rv = Number(rev);
    if (isFinite(rv) && rv > 0 && rv < desiredRevision) return;
    if (liveRequestPending) {
      if (mode === 'live') {
        liveRequestPending = false; desiredMode = 'live';
        if (isFinite(rv) && rv > 0) desiredRevision = Math.max(desiredRevision, rv);
        discardPendingManual();
      } else if (isFinite(rv) && rv > liveRequestBaseRev) {
        // a newer authoritative manual change from another controller
        liveRequestPending = false; desiredMode = 'manual'; desiredRevision = rv;
      } else {
        return; // stale pre-live response
      }
    } else {
      var changed = mode !== desiredMode;
      desiredMode = mode;
      if (isFinite(rv) && rv > 0) desiredRevision = Math.max(desiredRevision, rv);
      if (mode === 'live' && (changed || fromRequest)) discardPendingManual();
    }
    if (mode === 'live' && fromRequest) discardPendingManual();
  }
  function requestLiveMode() {
    // "Zurück zu Live" is always available, independent of connection/session state.
    // Discard pending manual commands locally, preserve queue and saved playlists,
    // let the server persist desired_mode=live; display applies it immediately or on reconnect.
    liveRequestPending = true; liveRequestBaseRev = desiredRevision;
    discardPendingManual();
    desiredMode = 'live';
    if (hintTimer) { clearTimeout(hintTimer); hintTimer = 0; }
    var h = $('controlHint'); if (h) h.textContent = '';
    updateUi();
    var id = newCmdId();
    var payload = { action: 'manual_auto', commandId: id };
    if (targetClientId) payload.clientId = targetClientId;
    api('/api/cylinder/command', { method: 'POST', body: JSON.stringify(payload) }).then(function (j) {
      if (j && j.desired_mode) applyModeFromServer(j.desired_mode, j.desired_mode_revision, true);
      else liveRequestPending = false;
      setTimeout(pollStatus, 120); setTimeout(pollStatus, 420); setTimeout(pollStatus, 1100);
      updateUi();
    }).catch(function (e) {
      liveRequestPending = false;
      showHint('Zurück zu Live konnte nicht gespeichert werden: ' + e.message);
      setTimeout(pollStatus, 400); updateUi();
    });
  }
  function handleAck(r) {
    if (!pendingCmd) return;
    var c = pendingCmd, m = r.manual || {};
    var ackMatch = !!c.id && r.lastAckId === c.id;
    var elapsed = Date.now() - c.sentAt;
    if (ackMatch) {
      c.acked = true;
      if (r.lastAckOk === false) {
        pendingCmd = null;
        showHint('Anzeige hat den Befehl abgelehnt (' + c.action + ').');
        updateUi(); return;
      }
    }
    if (c.isPlay) {
      if (ackMatch && m.error && !m.pending && !m.active && m.mode === 'manual') {
        pendingCmd = null;
        showHint('Wiedergabe nicht gestartet: ' + m.error);
        updateUi(); return;
      }
      if (r.ready && m.mode === 'manual' && m.active && !m.pending && m.currentClip) {
        pendingCmd = null;
        updateUi(); return;
      }
      var waitLimit = (ackMatch && (m.pending || !r.ready || r.modelLoading)) ? 30000 : 6500;
      if (elapsed > waitLimit) {
        pendingCmd = null;
        showHint('Anzeige hat den Start nicht bestätigt. Bitte Wiedergabe erneut starten.');
        updateUi();
      }
      return;
    }
    if (ackMatch) {
      var okState = true;
      if (c.action === 'manual_pause') okState = (m.mode === 'manual' && (m.paused || !m.active));
      else if (c.action === 'manual_resume') okState = (m.mode === 'manual' && m.active && !m.paused);
      else if (c.action === 'manual_stop') okState = (m.mode === 'manual' && !m.active);
      else if (c.action === 'manual_auto') okState = (m.mode !== 'manual' && !m.active);
      else if (c.action === 'manual_loop' || c.action === 'manual_set_queue' || c.action === 'manual_next' || c.action === 'manual_prev') okState = true;
      if (okState || elapsed > 1400) { pendingCmd = null; }
      else if (elapsed > 4500) { pendingCmd = null; showHint('Anzeige hat den Befehl nicht bestätigt.'); }
      updateUi(); return;
    }
    if (elapsed > 5000) {
      pendingCmd = null;
      showHint('Anzeige hat den Befehl nicht bestätigt. Bitte erneut versuchen.');
      updateUi();
    }
  }

  /* --------------------------- Manual list / queue rendering --------------------------- */
  function visibleCurrentKey() {
    if (!isConnected() || !isReady() || currentMode() !== 'manual') return '';
    var m = manual();
    if (!m.active) return '';
    var entries = m.entries || [];
    var idx = Number(m.index);
    if (!isFinite(idx) || idx < 0 || idx >= entries.length) idx = 0;
    var cur = runtimeEntry(entries[idx]);
    if (cur) return entryKey(cur);
    var local = manualQueue[idx] ? entryKey(manualQueue[idx]) : '';
    return local || (m.currentClip ? 'clip:' + m.currentClip : '');
  }
  function renderManualList() {
    var box = $('manualCheckList'); if (!box) return;
    var cat = ($('manualCategory') && $('manualCategory').value) || 'everyday';
    var entries = entriesForCategory(cat);
    var curKey = visibleCurrentKey();
    var m = manual();
    var keys = queueKeys();
    box.innerHTML = '';
    var hint = $('manualListHint');
    if (!entries.length) {
      var empty = document.createElement('p');
      empty.className = 'hint';
      empty.textContent = cat === 'private' ? 'Nur mit Privatmodus und Outfit Nude verfügbar.' : 'Keine Animationen verfügbar.';
      box.appendChild(empty);
      if (hint) hint.textContent = cat === 'private' ? 'Privatmodus aktivieren und Outfit Nude wählen, um private Animationen auszuwählen.' : '';
    } else {
      entries.forEach(function (en) {
        var key = entryKey(en);
        var isCur = !!curKey && curKey === key;
        var row = document.createElement('label');
        row.className = 'manual-item' + (isCur ? ' is-current' : '');
        row.setAttribute('data-key', key);
        var cb = document.createElement('input');
        cb.type = 'checkbox'; cb.value = key; cb.checked = !!keys[key];
        cb.addEventListener('change', function () { toggleManualEntry(en, cb.checked); });
        var name = document.createElement('span');
        name.className = 'manual-item-name'; name.textContent = manualEntryLabel(en);
        row.appendChild(cb); row.appendChild(name);
        if (isCur) {
          var badge = document.createElement('span');
          badge.className = 'manual-item-badge';
          badge.textContent = m.paused ? '⏸ pausiert' : (m.transition ? '↔ Übergang' : '▶ läuft');
          row.appendChild(badge);
        }
        box.appendChild(row);
      });
      if (hint) hint.textContent = (cat === 'private' ? 'Private Animationen erfordern Privatmodus + Outfit Nude. ' : '') + 'Aktivieren fügt sofort zur Wiedergabeliste hinzu; Auswahl bleibt beim Kategorienwechsel erhalten.';
    }
    var catAll = $('manualCatAll');
    if (catAll) {
      var total = entries.length;
      var selected = entries.filter(function (en) { return !!keys[entryKey(en)]; }).length;
      catAll.disabled = !total;
      catAll.checked = total > 0 && selected === total;
      catAll.indeterminate = selected > 0 && selected < total;
    }
    renderManualQueue();
  }
  function renderManualQueue() {
    var box = $('manualQueueList'); if (!box) return;
    var curKey = visibleCurrentKey();
    var m = manual();
    box.innerHTML = '';
    if (!manualQueue.length) {
      var ph = document.createElement('p'); ph.className = 'hint'; ph.textContent = 'Noch keine Animationen ausgewählt.'; box.appendChild(ph);
    } else {
      manualQueue.forEach(function (en, i) {
        var key = entryKey(en);
        var isCur = !!curKey && curKey === key;
        var row = document.createElement('div');
        row.className = 'manual-queue-item' + (isCur ? ' is-current' : '');
        row.setAttribute('data-key', key);
        var num = document.createElement('span'); num.className = 'q-index'; num.textContent = (i + 1) + '.';
        var lab = document.createElement('span'); lab.className = 'q-label'; lab.textContent = manualEntryLabel(en);
        row.appendChild(num); row.appendChild(lab);
        if (isCur) {
          var badge = document.createElement('span'); badge.className = 'q-badge';
          badge.textContent = m.paused ? '⏸ pausiert' : (m.transition ? '↔ Übergang' : '▶ läuft');
          row.appendChild(badge);
        }
        var actions = document.createElement('span'); actions.className = 'q-actions';
        function mkBtn(txt, title, disabled, fn) {
          var bt = document.createElement('button'); bt.type = 'button'; bt.className = 'btn btn-ghost q-btn';
          bt.textContent = txt; bt.title = title; bt.setAttribute('aria-label', title); bt.disabled = !!disabled;
          bt.addEventListener('click', fn); return bt;
        }
        actions.appendChild(mkBtn('↑', 'Nach oben', i === 0 || !!pendingCmd, function () { moveManualEntry(i, -1); }));
        actions.appendChild(mkBtn('↓', 'Nach unten', i === manualQueue.length - 1 || !!pendingCmd, function () { moveManualEntry(i, 1); }));
        actions.appendChild(mkBtn('✕', 'Entfernen', !!pendingCmd, function () { removeManualEntryByIndex(i); }));
        row.appendChild(actions);
        box.appendChild(row);
      });
    }
    var cnt = $('manualQueueCount');
    if (cnt) cnt.textContent = '(' + manualQueue.length + ' ' + (manualQueue.length === 1 ? 'Animation' : 'Animationen') + ')';
    setCheck('manualLoopAll', manualLoopAllState);
    setCheck('manualLoopClip', manualLoopClipState);
  }
  function queueEdited(sync) {
    filterManualQueueLocal();
    lastLocalQueueEdit = Date.now();
    if (sync !== false) {
      markQueuePending();
      if (isConnected() && currentMode() === 'manual') scheduleQueueSync();
    }
    renderManualList();
    updateUi();
  }
  function toggleManualEntry(en, checked) {
    var e = runtimeEntry(en); if (!e) return;
    var key = entryKey(e);
    if (checked) {
      if (!manualEntryAllowed(e)) { showHint('Diese Animation ist im aktuellen Modus nicht verfügbar.'); renderManualList(); return; }
      if (!manualQueue.some(function (x) { return entryKey(x) === key; })) {
        manualQueue.push({ type: e.type, clip: e.clip, id: e.id, name: en.name || manualEntryLabel(e) });
      }
    } else {
      manualQueue = manualQueue.filter(function (x) { return entryKey(x) !== key; });
    }
    queueEdited(true);
  }
  function removeManualEntryByIndex(i) {
    if (i < 0 || i >= manualQueue.length) return;
    manualQueue.splice(i, 1);
    queueEdited(true);
  }
  function moveManualEntry(i, dir) {
    var j = i + dir;
    if (i < 0 || j < 0 || i >= manualQueue.length || j >= manualQueue.length) return;
    var tmp = manualQueue[i]; manualQueue[i] = manualQueue[j]; manualQueue[j] = tmp;
    queueEdited(true);
  }
  function selectAllCategory(checked) {
    var cat = ($('manualCategory') && $('manualCategory').value) || 'everyday';
    var entries = entriesForCategory(cat);
    if (!entries.length) return;
    if (checked) {
      entries.forEach(function (en) {
        var e = runtimeEntry(en); if (!e || !manualEntryAllowed(e)) return;
        var key = entryKey(e);
        if (!manualQueue.some(function (x) { return entryKey(x) === key; })) {
          manualQueue.push({ type: e.type, clip: e.clip, id: e.id, name: en.name || manualEntryLabel(e) });
        }
      });
    } else {
      var remove = {}; entries.forEach(function (en) { remove[entryKey(en)] = 1; });
      manualQueue = manualQueue.filter(function (x) { return !remove[entryKey(x)]; });
    }
    queueEdited(true);
  }

  /* --------------------------- Status + UI sync --------------------------- */
  function syncRuntime(r, build, desired, desiredRev) {
    runtime = r || {};
    if (desired) applyModeFromServer(desired, desiredRev, false);
    if (runtime.clientId) targetClientId = runtime.clientId;
    handleAck(runtime);
    var m = runtime.manual || {};
    var mode = currentMode();
    // Queue synchronization with the actual display playlist in manual mode.
    if (isConnected() && mode === 'manual') {
      var rtEntries = [];
      (m.entries || []).forEach(function (en) { var e = runtimeEntry(en); if (e) rtEntries.push({ type: e.type, clip: e.clip, id: e.id, name: e.name || '' }); });
      var rtKey = queueSnapshotKey(rtEntries, m.loopAll, m.loopClip);
      var localKey = queueSnapshotKey(manualQueue, manualLoopAllState, manualLoopClipState);
      var pendingQ = pendingQueueKey && (Date.now() - pendingQueueAt < 4000);
      if (pendingQ && rtKey === pendingQueueKey) { pendingQueueKey = ''; pendingQueueAt = 0; pendingQ = false; }
      if (!pendingQ && pendingQueueKey && Date.now() - pendingQueueAt >= 4000) { pendingQueueKey = ''; pendingQueueAt = 0; }
      if (!pendingQ && !pendingCmd && !pendingPlay && rtEntries.length && rtKey && rtKey !== localKey && (Date.now() - lastLocalQueueEdit > 1200)) {
        manualQueue = rtEntries;
        manualLoopAllState = !!m.loopAll; manualLoopClipState = !!m.loopClip;
        filterManualQueueLocal();
      } else if (!pendingQ && !pendingCmd && !pendingPlay && !rtEntries.length && !m.active && (Date.now() - lastLocalQueueEdit > 1200) && m.mode === 'manual') {
        // display has an empty manual queue -> reflect empty selection on fresh control pages
        if (manualQueue.length) { manualQueue = []; }
      }
    }
    if (queueDirty && isConnected() && !pendingCmd && !pendingPlay && mode === 'manual') scheduleQueueSync();
    flushPendingPlay();
    var cur = visibleCurrentKey();
    var viewKey = JSON.stringify({
      a: isOnline(), c: isConnected(), r: isReady(), mode: mode,
      active: !!m.active, paused: !!m.paused, tr: !!m.transition, pending: !!m.pending,
      key: cur, q: queueSnapshotKey(manualQueue, manualLoopAllState, manualLoopClipState),
      cat: ($('manualCategory') && $('manualCategory').value) || 'everyday',
      priv: manualPrivateAllowed(), cr: manualCatalogReady
    });
    if (viewKey !== manualLastViewKey) {
      manualLastViewKey = viewKey;
      renderManualList();
    }
    updateUi();
    if (build && build !== BUILD && !reloading) {
      reloading = true;
      var h = $('controlHint'); if (h) h.textContent = 'Neue Version verfügbar – Seite wird neu geladen …';
      setTimeout(function () { try { location.reload(); } catch (e) {} }, 900);
    }
  }
  function setDot(id, cls) { var e = $(id); if (e) e.className = 'dot ' + cls; }
  function setAck(cls, text, showCancel) {
    var line = $('manualAckText'); var dot = $('manualAckDot'); var cancel = $('manualCancelPendingBtn');
    if (line) line.textContent = text;
    if (dot) dot.className = 'dot ' + (cls === 'ok' ? 'on' : (cls === 'bad' ? 'bad' : 'warn'));
    var wrap = line && line.parentElement;
    if (wrap) wrap.className = 'ack-line ' + cls;
    if (cancel) cancel.hidden = !showCancel;
  }
  function updateUi() {
    var online = isOnline(), conn = isConnected(), ready = isReady();
    var m = manual(), actualMode = currentMode();
    var wantLive = desiredMode === 'live';
    var confirmedLive = ready && actualMode === 'live' && !m.active && !m.pending;
    var dot = $('statusDot'), title = $('statusTitle'), meta = $('statusMeta');
    if (!online) {
      if (dot) dot.className = 'dot ' + (wantLive ? 'warn' : 'bad');
      if (title) title.textContent = wantLive ? 'Live vorgemerkt – wartet auf Anzeigeverbindung' : 'Zylinderanzeige nicht verbunden';
      if (meta) meta.textContent = wantLive ? 'Automatische Wiederverbindung läuft …' : 'Verbindung wird wiederhergestellt – automatische Wiederverbindung läuft …';
    } else if (!conn) {
      if (dot) dot.className = 'dot warn';
      if (title) title.textContent = wantLive ? 'Live vorgemerkt – wartet auf Anzeigeverbindung' : 'Verbindung wird wiederhergestellt …';
      if (meta) meta.textContent = 'Anzeige-Sitzung getrennt – automatische Wiederverbindung läuft …';
    } else if (!ready) {
      if (dot) dot.className = 'dot warn';
      if (title) title.textContent = 'Zylinderanzeige verbunden · lädt noch';
      if (meta) meta.textContent = (rt().modelLoading ? 'Modell wird geladen' : 'Anzeige wird vorbereitet') + ' · ' + (rt().clips || 0) + ' Animationen';
    } else if (wantLive && actualMode !== 'live') {
      if (dot) dot.className = 'dot warn';
      if (title) title.textContent = 'Zylinderanzeige verbunden · Live wird angewendet …';
      if (meta) meta.textContent = (rt().avatar || '–') + ' · ' + (rt().outfit || '–') + ' · ' + (rt().fps || 0) + ' FPS';
    } else {
      if (dot) dot.className = 'dot on';
      if (title) title.textContent = actualMode === 'manual' ? 'Zylinderanzeige verbunden · Manuell' : 'Zylinderanzeige verbunden · Live aktiv';
      if (meta) meta.textContent = (rt().avatar || '–') + ' · ' + (rt().outfit || '–') + ' · ' + (rt().fps || 0) + ' FPS' + (rt().privateMode ? ' · privat' : '');
    }
    var badge = $('modeBadge');
    if (badge) {
      if (!online) {
        badge.textContent = wantLive ? 'Live vorgemerkt' : '–';
        badge.className = 'badge ' + (wantLive ? 'badge-live' : '');
      } else if (!conn) {
        badge.textContent = wantLive ? 'Live vorgemerkt' : 'Verbindung';
        badge.className = 'badge ' + (wantLive ? 'badge-live' : 'badge-manual');
      } else if (wantLive && actualMode !== 'live') {
        badge.textContent = 'Live wird angewendet'; badge.className = 'badge badge-live';
      } else if (wantLive) {
        badge.textContent = 'Live'; badge.className = 'badge badge-live';
      } else {
        badge.textContent = 'Manuell'; badge.className = 'badge badge-manual';
      }
    }
    var actEl = $('currentActivity');
    var progressWrap = $('globalProgressWrap'), progressBar = $('globalProgressBar');
    var showProgress = false, progressPct = 0;
    if (actEl) {
      if (!online) actEl.textContent = wantLive ? 'Live vorgemerkt – wartet auf Anzeigeverbindung' : 'Verbindung wird wiederhergestellt – Manuell';
      else if (!conn) actEl.textContent = wantLive ? 'Live vorgemerkt – wartet auf Anzeigeverbindung' : 'Verbindung wird wiederhergestellt …';
      else if (!ready) actEl.textContent = wantLive ? 'Live vorgemerkt – wartet auf Anzeigebereitschaft' : 'Anzeige lädt …';
      else if (wantLive && actualMode !== 'live') actEl.textContent = 'Live wird angewendet …';
      else if (actualMode === 'live') {
        var liveId = rt().activityId || rt().overrideClip || rt().baseClip || '';
        actEl.textContent = 'Live aktiv · ' + activityLabel(liveId);
      } else {
        if (m.pending || (pendingCmd && pendingCmd.isPlay && pendingCmd.acked && !m.active)) actEl.textContent = 'Manuelle Wiedergabe wird vorbereitet …';
        else if (m.active) {
          var lab = m.currentLabel || '–';
          var idx = (Number(m.index) || 0) + 1 + '/' + Math.max(1, Number(m.count) || manualQueue.length);
          var dur = Number(m.duration) || 0;
          var head;
          if (m.paused) head = 'Manuelle Wiedergabe pausiert · ' + lab;
          else if (m.transition) head = 'Manuelle Wiedergabe aktiv · Übergang';
          else head = 'Manuelle Wiedergabe aktiv · ' + lab;
          if (dur > 0) {
            showProgress = true; progressPct = Math.round((Number(m.progress) || 0) * 100);
            actEl.textContent = head + ' · ' + idx + ' · ' + progressPct + '% (' + (Number(m.elapsed) || 0).toFixed(1) + ' / ' + dur.toFixed(1) + ' s)';
          } else {
            actEl.textContent = head + ' · ' + idx;
          }
        } else if (isManualStopped()) {
          actEl.textContent = 'Manuelle Wiedergabe beendet · Ruhehaltung';
        } else {
          actEl.textContent = 'Manuell';
        }
      }
    }
    if (progressWrap && progressBar) {
      progressWrap.hidden = !showProgress;
      progressBar.style.width = progressPct + '%';
    }
    var banner = $('connectionBanner'), bannerText = $('connectionBannerText');
    if (banner && bannerText) {
      if (!online) {
        bannerText.textContent = wantLive ? 'Live vorgemerkt – wartet auf Anzeigeverbindung. Automatische Wiederverbindung läuft – öffne die Anzeige bei Bedarf.'
          : 'Zylinderanzeige nicht verbunden – Verbindung wird wiederhergestellt. Automatische Wiederverbindung läuft.';
        banner.classList.remove('hidden');
      } else if (!conn) {
        bannerText.textContent = wantLive ? 'Live vorgemerkt – Verbindung zur Anzeige wird wiederhergestellt.'
          : 'Verbindung zur Zylinderanzeige unterbrochen – Wiederverbindung läuft.';
        banner.classList.remove('hidden');
      } else if (!ready) {
        bannerText.textContent = wantLive ? 'Live vorgemerkt – Anzeige lädt noch.'
          : 'Zylinderanzeige verbunden, lädt noch – Wiedergabe wird vorbereitet.';
        banner.classList.remove('hidden');
      } else if (wantLive && actualMode !== 'live') {
        bannerText.textContent = 'Live wird auf der Zylinderanzeige angewendet …'; banner.classList.remove('hidden');
      } else banner.classList.add('hidden');
    }
    // Single honest ACK line next to the start controls with clear state names.
    if (pendingPlay) {
      if (online && conn && !ready) setAck('warn', 'Anzeige lädt – Wiedergabe wird vorbereitet …', true);
      else setAck('warn', 'Wartet auf Verbindung – Start wird nach Verbinden ausgeführt …', true);
    } else if (pendingCmd && pendingCmd.isPlay) {
      if (pendingCmd.acked && (m.pending || !ready || rt().modelLoading)) setAck('warn', 'Anzeige lädt – Wiedergabe wird vorbereitet …', false);
      else setAck('warn', 'Startbefehl gesendet – warte auf Bestätigung der Zylinderanzeige …', false);
    } else if (pendingCmd) {
      setAck('warn', 'Befehl gesendet – warte auf Bestätigung der Zylinderanzeige …', false);
    } else if (wantLive && !confirmedLive) {
      if (!online || !conn) setAck('warn', 'Live vorgemerkt – wartet auf Anzeigeverbindung', false);
      else if (!ready) setAck('warn', 'Live vorgemerkt – wartet auf Anzeigebereitschaft', false);
      else if (actualMode !== 'live') setAck('warn', 'Live wird angewendet …', false);
      else setAck('warn', 'Live vorgemerkt – wartet auf Bestätigung der Zylinderanzeige', false);
    } else if (wantLive) {
      setAck('ok', 'Bestätigt · Live aktiv', false);
    } else if (!online || !conn) {
      setAck('warn', 'Verbindung wird wiederhergestellt – gewünschter Modus: Manuell', false);
    } else if (!ready) {
      setAck('warn', 'Anzeige lädt noch – Wiedergabe wird vorbereitet, sobald bereit', false);
    } else if (m.error && actualMode === 'manual' && !m.active) {
      setAck('bad', 'Fehler: ' + m.error, false);
    } else if (actualMode === 'manual' && isManualStopped()) {
      setAck('ok', 'Bestätigt · Manuelle Wiedergabe beendet · Ruhehaltung', false);
    } else if (actualMode === 'manual' && isManualActive()) {
      if (m.transition) setAck('ok', 'Bestätigt · Übergang', false);
      else if (m.paused) setAck('ok', 'Bestätigt · Manuelle Wiedergabe pausiert · ' + (m.currentLabel || 'Animation'), false);
      else setAck('ok', 'Bestätigt · Manuelle Wiedergabe aktiv · ' + (m.currentLabel || 'Animation'), false);
    } else {
      setAck('warn', 'Manuell wird angewendet …', false);
    }
    // Buttons: "Zurück zu Live" is ALWAYS selectable; no permanent traps.
    var playBtn = $('manualPlayQueueBtn'), pauseBtn = $('manualPauseBtn'), resumeBtn = $('manualResumeBtn');
    var stopBtn = $('manualStopBtn'), prevBtn = $('manualPrevBtn'), nextBtn = $('manualNextBtn'), autoBtn = $('manualAutoBtn');
    var running = isManualActive();
    var paused = !!m.paused;
    if (playBtn) { playBtn.disabled = !manualQueue.length || !!pendingPlay || liveRequestPending || !!(pendingCmd && pendingCmd.isPlay); playBtn.setAttribute('aria-busy', (pendingPlay || (pendingCmd && pendingCmd.isPlay)) ? 'true' : 'false'); }
    if (pauseBtn) pauseBtn.disabled = !running || paused || !!pendingCmd;
    if (resumeBtn) resumeBtn.disabled = !(running && paused) || !!pendingCmd;
    if (stopBtn) stopBtn.disabled = !(running || !!pendingPlay) || !!(pendingCmd && !pendingPlay);
    if (prevBtn) prevBtn.disabled = !running || !!pendingCmd;
    if (nextBtn) nextBtn.disabled = !running || !!pendingCmd;
    if (autoBtn) { autoBtn.disabled = false; autoBtn.setAttribute('aria-disabled', 'false'); }
    var pauseDiag = $('manualPauseDiag');
    if (pauseDiag) {
      var trig = m.lastPauseTrigger || '';
      var trigDe = trig === 'conversation' ? 'Gespräch' : (trig === 'user' ? 'explizite Benutzereingabe' : (trig || 'noch keine Pause erfasst'));
      var speechCfg = !!(rt().manualPauseOnSpeech || (m.manual && m.manual.pauseOnSpeech));
      pauseDiag.textContent = 'Pausenauslöser: ' + trigDe +
        ((m.pauseCount || (m.manual && m.manual.pauseCount)) ? ' · Pausen: ' + (m.pauseCount || (m.manual && m.manual.pauseCount)) : '') +
        ' · Gesprächsunterbrechung: ' + (speechCfg ? 'an' : 'aus');
    }
    var tech = $('techInfo');
    if (tech) tech.textContent = 'Build ' + BUILD + ' · Modus ' + (actualMode === 'unknown' ? '–' : actualMode) +
      ' · gewünscht ' + desiredMode + ' (Rev ' + desiredRevision + ')' +
      ' · Sitzungen ' + ((rt().sessions || []).length || (rt().clientId ? 1 : 0)) +
      ' · online ' + (online ? 'ja' : 'nein') + ' · WS ' + (conn ? 'verbunden' : 'getrennt') + ' · bereit ' + (ready ? 'ja' : 'nein') +
      ' · Modell ' + (rt().modelReady ? 'geladen' : (rt().modelLoading ? 'lädt' : '–')) + ' · Clips ' + (rt().clips || 0) +
      ' · FPS ' + (rt().fps || 0) + (m.lastPauseTrigger ? ' · letzte Pause: ' + (m.lastPauseTrigger === 'conversation' ? 'Gespräch' : (m.lastPauseTrigger === 'user' ? 'Benutzer' : m.lastPauseTrigger)) : '') +
      (rt().lastError ? ' · Fehler: ' + rt().lastError : '');
    setVal('techBuild', BUILD);
    setVal('techSession', rt().clientId || '–');
    setVal('techAck', pendingCmd ? pendingCmd.id : (rt().lastAckId || '–'));
  }
  function pollStatus() {
    api('/api/cylinder/status').then(function (j) {
      if (!j) return;
      syncRuntime((j && j.runtime) || {}, j.build || '', j.desired_mode, j.desired_mode_revision);
    }).catch(function () {
      // Treat transport errors as stale/offline; never show a running state without a fresh heartbeat.
      syncRuntime({ online: false }, '', null, null);
    });
  }

  /* --------------------------- Config --------------------------- */
  function fillSelect(id, items, current) {
    var e = $(id); if (!e) return;
    e.innerHTML = '';
    (items || []).forEach(function (it) {
      var o = document.createElement('option');
      o.value = it.id; o.textContent = it.name || it.id;
      e.appendChild(o);
    });
    if (current !== undefined && current !== null) {
      var found = (items || []).some(function (it) { return it.id === current; });
      if (!found && current) {
        var extra = document.createElement('option'); extra.value = current; extra.textContent = current; e.appendChild(extra);
      }
      e.value = current;
    }
  }
  function renderOutfits(c) {
    var sel = $('outfitSelect'); if (!sel) return;
    var priv = !!c.private_mode;
    var avail = (data && data.outfits_by_avatar && data.outfits_by_avatar[c.avatar]) || ((data && data.outfits) || []).map(function (o) { return o.id; });
    sel.innerHTML = '';
    ((data && data.outfits) || []).forEach(function (o) {
      var opt = document.createElement('option');
      var isPriv = !!o.private;
      var ok = (!isPriv || priv) && avail.indexOf(o.id) >= 0;
      opt.value = o.id;
      opt.textContent = o.name + (isPriv && !priv ? ' (Privatmodus)' : '') + (avail.indexOf(o.id) < 0 ? ' (nicht verfügbar)' : '');
      opt.disabled = !ok;
      sel.appendChild(opt);
    });
    var cur = c.outfit || 'alltag';
    var exists = Array.prototype.some.call(sel.options, function (o) { return o.value === cur && !o.disabled; });
    if (!exists && cur !== 'alltag') {
      var o2 = document.createElement('option'); o2.value = cur; o2.textContent = cur; o2.disabled = true; sel.appendChild(o2);
    }
    sel.value = cur;
    var hint = $('outfitHint');
    if (hint) hint.textContent = priv ? 'Alle verfügbaren Outfits sind freigeschaltet (Auswahl wird pro Avatar gespeichert).' : 'Basis und Nude sind nur im Privatmodus verfügbar.';
  }
  function renderPrivate(c) {
    var on = !!c.private_mode;
    setCheck('privateToggle', on);
    var st = $('privateStatus');
    if (st) {
      st.textContent = on ? 'An · Gesprächssitzung privat, Basis und Nude freigeschaltet.' : 'Aus · Basis und Nude sind gesperrt.';
      st.className = 'private-status ' + (on ? 'on' : 'off');
    }
  }
  function renderActivity(a) {
    setVal('activityLevel', a.level || 'normal');
    setCheck('activityScheduleEnabled', !!a.schedule_enabled);
    var sch = a.schedule || [];
    for (var i = 0; i < 4; i++) {
      var s = sch[i] || { start: ['07:00','09:00','18:00','22:00'][i], end: ['09:00','18:00','22:00','07:00'][i], level: 'normal' };
      setVal('schStart' + i, s.start || '00:00'); setVal('schEnd' + i, s.end || '23:59'); setVal('schLevel' + i, s.level || 'normal');
    }
    var hint = $('activityHint');
    if (hint) hint.textContent = a.schedule_enabled ? 'Tagesrhythmus aktiv – manuelle Auswahl gilt sofort bis zum nächsten geplanten Wechsel. Der manuelle Betriebsmodus bleibt unverändert.' : 'Manuelle Auswahl wird sofort übernommen und gespeichert.';
  }
  function renderPlaylists() {
    var sel = $('playlistSelect'); if (!sel) return;
    var pls = (data && data.config && data.config.playlists) || [];
    sel.innerHTML = '';
    if (!pls.length) {
      var o = document.createElement('option'); o.value = ''; o.textContent = 'Keine gespeicherten Listen'; o.disabled = true; sel.appendChild(o);
      return;
    }
    pls.forEach(function (pl) { var o = document.createElement('option'); o.value = pl.id; o.textContent = pl.name || pl.id; sel.appendChild(o); });
  }
  function renderConfig() {
    var c = (data && data.config) || {};
    manualLastConfigSig = JSON.stringify(c);
    fillSelect('avatarSelect', data.avatars || [], c.avatar);
    renderOutfits(c);
    renderPrivate(c);
    if (filterManualQueueLocal()) { markQueuePending(); if (isConnected() && currentMode() === 'manual') scheduleQueueSync(); }
    renderManualList();
    renderPlaylists();
    var voices = data.voices || {};
    fillSelect('voiceDe', voices.de || [], c.voice || '');
    fillSelect('voiceEs', voices.es || [], c.voice_es || '');
    var sp = c.spontaneous || {};
    setCheck('spEnabled', sp.enabled !== false);
    setCheck('spGestures', sp.gestures !== false);
    setCheck('spGreeting', sp.greeting !== false);
    setCheck('spSpeech', !!sp.speech);
    setCheck('manualPauseOnSpeech', !!c.manual_pause_on_speech);
    setVal('spGap', sp.speech_min_gap_s || 420);
    setVal('spRest', sp.rest_after_s || 300);
    var cal = c.calibration || {};
    var ae = document.activeElement;
    if (!ae || !ae.closest || !ae.closest('.cal-grid')) {
      setVal('calWidth', cal.width || 800);
      setVal('calHeight', cal.height || 1280);
      setVal('calScale', cal.avatar_scale || 1);
      setVal('calOffsetX', cal.offset_x || 0);
      setVal('calOffsetY', cal.offset_y || 0);
      setVal('calFov', cal.camera_fov || 30);
      setVal('calCamH', cal.camera_height || 1);
      setVal('calCamD', cal.camera_distance || 1);
      setVal('calWrap', cal.wrap_zoom || 1);
      setVal('calSafeTop', Math.round((Number(cal.safe_top) || 0) * 1000) / 10);
      setVal('calSafeBottom', Math.round((Number(cal.safe_bottom) || 0) * 1000) / 10);
      setVal('calBg', cal.background || '#000000');
      setVal('calProjection', cal.projection || 'cylinder');
    }
    renderActivity(c.activity || {});
    var micBtn = $('micBtn'); if (micBtn) micBtn.textContent = c.mic_enabled === false ? 'Mikrofon einschalten' : 'Mikrofon ausschalten';
    updateUi();
  }
  function readActivity() {
    var sch = [];
    for (var i = 0; i < 4; i++) {
      var st = ($('schStart' + i) && $('schStart' + i).value) || '00:00';
      var en = ($('schEnd' + i) && $('schEnd' + i).value) || '23:59';
      var lv = ($('schLevel' + i) && $('schLevel' + i).value) || 'normal';
      sch.push({ start: st, end: en, level: lv });
    }
    return { level: ($('activityLevel') && $('activityLevel').value) || 'normal', schedule_enabled: !!($('activityScheduleEnabled') && $('activityScheduleEnabled').checked), schedule: sch };
  }
  function saveActivity() {
    saveConfig({ activity: readActivity() }).then(applyImmediate);
    showHint('Aktivität gespeichert – die Zylinderanzeige übernimmt sie sofort. Der manuelle Betriebsmodus bleibt unverändert.');
  }
  function loadConfig(initial) {
    return api('/api/cylinder/config').then(function (j) {
      data = j;
      if (j && j.config) {
        if (j.config.live === false) { saveConfig({ live: true }).then(applyImmediate); }
        var sig = JSON.stringify(j.config);
        if (initial || sig !== manualLastConfigSig) {
          var ae = document.activeElement;
          if (!ae || !ae.closest || !ae.closest('.cal-grid')) renderConfig();
          else {
            manualLastConfigSig = sig;
            fillSelect('avatarSelect', j.avatars || [], j.config.avatar);
            renderOutfits(j.config);
            renderPrivate(j.config);
            renderPlaylists();
            updateUi();
          }
        }
        syncRuntime((j.runtime) || {}, j.build || '', j.desired_mode, j.desired_mode_revision);
      }
    }).catch(function () {});
  }
  function applyImmediate() { sendCommand('sync', {}, {}); }

  /* --------------------------- Voice preview --------------------------- */
  function previewVoice(useText) {
    var c = (data && data.config) || {};
    var sample = ($('voiceSample') && $('voiceSample').value) || 'greeting';
    var payload = {
      sample: useText ? '' : sample,
      voice: ($('voiceDe') && $('voiceDe').value) || c.voice || '',
      voice_es: ($('voiceEs') && $('voiceEs').value) || c.voice_es || '',
      avatar: ($('avatarSelect') && $('avatarSelect').value) || c.avatar || '',
      emotion: (sample === 'spanish' ? 'fröhlich' : 'freundlich')
    };
    if (useText) {
      var t = (($('sayText') && $('sayText').value) || '').trim();
      if (!t) { showHint('Bitte zuerst einen Text eingeben.'); return; }
      payload.text = t;
    }
    var audio = $('previewAudio'), info = $('previewInfo'), btn = $('previewBtn');
    if (btn) btn.disabled = true;
    if (info) info.textContent = 'Synthetisiere Hörprobe lokal …';
    api('/api/cylinder/voice/preview', { method: 'POST', body: JSON.stringify(payload) }).then(function (j) {
      if (audio) {
        audio.src = j.url;
        try { audio.currentTime = 0; } catch (e) {}
        var p = audio.play(); if (p && p.catch) p.catch(function () {});
      }
      if (info) info.textContent = 'Hörprobe: ' + j.text + ' · ' + Number(j.duration || 0).toFixed(2) + ' s Audio · ' + Math.round(j.tts_ms || 0) + ' ms Synthese · ' + (j.voice || '');
    }).catch(function (e) {
      if (info) info.textContent = 'Hörprobe fehlgeschlagen: ' + e.message;
    }).then(function () { if (btn) btn.disabled = false; });
  }
  function saveSpontaneous() {
    saveConfig({ spontaneous: {
      enabled: $('spEnabled') ? $('spEnabled').checked : true, gestures: $('spGestures').checked,
      greeting: $('spGreeting').checked, speech: $('spSpeech').checked,
      speech_min_gap_s: getNum('spGap', 420), rest_after_s: getNum('spRest', 300)
    }});
  }
  function readCalibration() {
    return {
      width: getNum('calWidth', 800), height: getNum('calHeight', 1280),
      avatar_scale: getNum('calScale', 1), offset_x: getNum('calOffsetX', 0), offset_y: getNum('calOffsetY', 0),
      camera_fov: getNum('calFov', 30), camera_height: getNum('calCamH', 1), camera_distance: getNum('calCamD', 1),
      wrap_zoom: getNum('calWrap', 1), safe_top: getNum('calSafeTop', 3) / 100, safe_bottom: getNum('calSafeBottom', 4) / 100,
      background: ($('calBg') && $('calBg').value) || '#000000', projection: ($('calProjection') && $('calProjection').value) || 'cylinder',
      fullscreen: true
    };
  }

  /* --------------------------- Tabs / navigation --------------------------- */
  function switchTab(name) {
    if (!name || ['overview', 'animations', 'voice', 'settings'].indexOf(name) < 0) name = 'animations';
    activeTab = name;
    var tabs = document.querySelectorAll('.tab');
    for (var i = 0; i < tabs.length; i++) {
      var on = tabs[i].getAttribute('data-tab') === name;
      tabs[i].classList.toggle('active', on);
      tabs[i].setAttribute('aria-selected', on ? 'true' : 'false');
    }
    var panels = document.querySelectorAll('.panel');
    for (var j = 0; j < panels.length; j++) {
      panels[j].hidden = panels[j].getAttribute('data-panel') !== name;
    }
    try { history.replaceState(null, '', '#' + name); } catch (e) {}
  }
  function openDisplay() {
    var w = null;
    try { w = window.open('/cylinder', '_blank'); } catch (e) {}
    if (!w) showHint('Bitte /cylinder in einem neuen Tab öffnen (Popup wurde blockiert).');
  }
  function savePlaylists(pls) {
    return saveConfig({ playlists: pls }).then(function () { if (data && data.config) { data.config.playlists = pls; renderPlaylists(); } });
  }
  function loadManualCatalog() {
    return fetch('/static/cylinder/cylinder_animations.json?v=' + encodeURIComponent(BUILD), { credentials: 'same-origin', cache: 'no-store' })
      .then(function (r) { return r.json(); })
      .then(function (j) {
        manualCatalog = (j && j.clips) || [];
        manualCatalogReady = true;
        if (filterManualQueueLocal()) { markQueuePending(); if (isConnected() && currentMode() === 'manual') scheduleQueueSync(); }
        manualLastViewKey = '';
        renderManualList();
        updateUi();
      })
      .catch(function () {});
  }

  /* --------------------------- Bindings --------------------------- */
  function bind() {
    var tabs = document.querySelectorAll('.tab');
    for (var ti = 0; ti < tabs.length; ti++) {
      (function (btn) { btn.addEventListener('click', function () { switchTab(btn.getAttribute('data-tab')); }); })(tabs[ti]);
    }
    $('overviewToAnimations').addEventListener('click', function () { switchTab('animations'); });
    $('openDisplayBtn').addEventListener('click', openDisplay);
    $('connectionOpenBtn').addEventListener('click', openDisplay);
    $('avatarSelect').addEventListener('change', function (e) { saveConfig({ avatar: e.target.value }).then(applyImmediate); });
    $('outfitSelect').addEventListener('change', function (e) { saveConfig({ outfit: e.target.value }).then(applyImmediate); });
    $('privateToggle').addEventListener('change', function (e) { saveConfig({ private_mode: !!e.target.checked }).then(applyImmediate); });
    $('voiceDe').addEventListener('change', function (e) { saveConfig({ voice: e.target.value }).then(applyImmediate); });
    $('voiceEs').addEventListener('change', function (e) { saveConfig({ voice_es: e.target.value }).then(applyImmediate); });
    $('previewBtn').addEventListener('click', function () { previewVoice(false); });
    $('previewStopBtn').addEventListener('click', function () { var a = $('previewAudio'); if (a) { try { a.pause(); } catch (e) {} } });
    $('sayText').addEventListener('keydown', function (e) {
      if (e.key === 'Enter') { e.preventDefault(); previewVoice(true); }
    });
    ['spEnabled', 'spGestures', 'spGreeting', 'spSpeech', 'spGap', 'spRest'].forEach(function (id) {
      var el = $(id); if (el) el.addEventListener('change', saveSpontaneous);
    });
    $('micBtn').addEventListener('click', function () {
      var c = (data && data.config) || {};
      var on = c.mic_enabled === false;
      saveConfig({ mic_enabled: on }).then(function () { sendCommand('mic', { value: on }, {}); });
    });
    $('listenBtn').addEventListener('click', function () { sendCommand('listen_once', {}, {}); });
    $('interruptBtn').addEventListener('click', function () { sendCommand('interrupt', {}, {}); });
    $('greetBtn').addEventListener('click', function () { sendCommand('greet', {}, {}); });
    $('sayBtn').addEventListener('click', function () {
      var t = ($('sayText') && $('sayText').value || '').trim();
      if (t) sendCommand('say', { text: t }, {});
    });
    $('manualCategory').addEventListener('change', function () { manualLastViewKey = ''; renderManualList(); });
    $('manualCatAll').addEventListener('change', function () { selectAllCategory(!!this.checked); });
    $('manualQueueClearBtn').addEventListener('click', function () {
      if (pendingCmd) return;
      manualQueue = []; queueEdited(true); showHint('Animationsauswahl zurückgesetzt.');
    });
    $('manualPlayQueueBtn').addEventListener('click', requestPlay);
    $('manualPauseBtn').addEventListener('click', function () { manualAction('manual_pause'); });
    $('manualResumeBtn').addEventListener('click', function () { manualAction('manual_resume'); });
    $('manualStopBtn').addEventListener('click', function () {
      if (pendingPlay) { cancelPending(); if (!isConnected()) return; }
      manualAction('manual_stop');
    });
    $('manualPrevBtn').addEventListener('click', function () { manualAction('manual_prev'); });
    $('manualNextBtn').addEventListener('click', function () { manualAction('manual_next'); });
    $('manualAutoBtn').addEventListener('click', requestLiveMode);
    $('manualCancelPendingBtn').addEventListener('click', cancelPending);
    function onLoopChange() {
      manualLoopAllState = !!($('manualLoopAll') && $('manualLoopAll').checked);
      manualLoopClipState = !!($('manualLoopClip') && $('manualLoopClip').checked);
      lastLocalQueueEdit = Date.now();
      markQueuePending();
      if (isConnected() && !pendingCmd && currentMode() === 'manual') scheduleQueueSync();
      renderManualQueue();
      updateUi();
    }
    $('manualLoopAll').addEventListener('change', onLoopChange);
    $('manualLoopClip').addEventListener('change', onLoopChange);
    var pauseOnSpeechEl = $('manualPauseOnSpeech');
    if (pauseOnSpeechEl) pauseOnSpeechEl.addEventListener('change', function () {
      saveConfig({ manual_pause_on_speech: !!pauseOnSpeechEl.checked }).then(applyImmediate);
    });
    $('playlistSaveBtn').addEventListener('click', function () {
      filterManualQueueLocal();
      if (!manualQueue.length) { showHint('Die Wiedergabeliste ist leer.'); return; }
      var name = ($('playlistName') && $('playlistName').value || '').trim() || ('Wiedergabeliste ' + (((data && data.config && data.config.playlists) || []).length + 1));
      var pls = ((data && data.config && data.config.playlists) || []).slice();
      var existing = pls.filter(function (p) { return p.name === name; })[0];
      var entry = { id: existing ? existing.id : ('pl' + Date.now().toString(36)), name: name, loop_all: manualLoopAllState, entries: synchronizeSerialize() };
      if (existing) { pls[pls.indexOf(existing)] = entry; } else { pls.push(entry); }
      savePlaylists(pls).then(function () { showHint('Wiedergabeliste „' + name + '“ gespeichert.'); });
    });
    $('playlistLoadBtn').addEventListener('click', function () {
      var id = ($('playlistSelect') && $('playlistSelect').value) || '';
      var pl = ((data && data.config && data.config.playlists) || []).filter(function (p) { return p.id === id; })[0];
      if (!pl) { showHint('Keine Wiedergabeliste ausgewählt.'); return; }
      manualQueue = (pl.entries || []).map(runtimeEntry).filter(Boolean).map(function (e) { return { type: e.type, clip: e.clip, id: e.id, name: e.name || '' }; });
      manualLoopAllState = !!pl.loop_all;
      manualLoopClipState = false;
      queueEdited(true);
      if ($('playlistName')) $('playlistName').value = pl.name || '';
      showHint('Wiedergabeliste „' + (pl.name || pl.id) + '“ geladen (' + manualQueue.length + ' Einträge) – mit „Wiedergabe starten“ abspielen.');
    });
    $('playlistDeleteBtn').addEventListener('click', function () {
      var id = ($('playlistSelect') && $('playlistSelect').value) || '';
      var pls = ((data && data.config && data.config.playlists) || []).filter(function (p) { return p.id !== id; });
      savePlaylists(pls).then(function () { showHint('Wiedergabeliste gelöscht.'); });
    });
    $('activityLevel').addEventListener('change', saveActivity);
    $('activityScheduleEnabled').addEventListener('change', saveActivity);
    $('activitySaveBtn').addEventListener('click', saveActivity);
    $('calSaveBtn').addEventListener('click', function () {
      saveConfig({ calibration: readCalibration() });
      showHint('Kalibrierung gespeichert – die Zylinderanzeige übernimmt sie automatisch.');
    });
    $('calResetBtn').addEventListener('click', function () {
      saveConfig({ calibration: { width: 800, height: 1280, avatar_scale: 1, offset_x: 0, offset_y: 0, camera_fov: 30, camera_height: 1, camera_distance: 1, safe_top: 0.03, safe_bottom: 0.04, background: '#000000', projection: 'cylinder', wrap_zoom: 1, fullscreen: true } });
      showHint('Kalibrierung zurückgesetzt.');
    });
    $('calGuideBtn').addEventListener('click', function () {
      var on = !window.__guideOn;
      window.__guideOn = on;
      sendCommand('calibrate', { value: on }, {});
      this.classList.toggle('active', on);
    });
    $('fullscreenBtn').addEventListener('click', function () {
      var w = window.open('/cylinder', '_blank');
      if (w) return;
      sendCommand('fullscreen', {}, {});
    });
  }
  function synchronizeSerialize() { return manualQueue.map(serializeEntry); }
  function init() {
    bind();
    var hash = (location.hash || '').replace('#', '');
    switchTab(['overview', 'animations', 'voice', 'settings'].indexOf(hash) >= 0 ? hash : 'animations');
    loadConfig(true);
    loadManualCatalog();
    pollStatus();
    statusTimer = setInterval(pollStatus, 1000);
    configTimer = setInterval(function () { if (!document.hidden) loadConfig(false); }, 5000);
    document.addEventListener('visibilitychange', function () { if (!document.hidden) pollStatus(); });
    window.addEventListener('online', function () { pollStatus(); });
    try {
      if ('serviceWorker' in navigator) navigator.serviceWorker.addEventListener('message', function (ev) {
        if (!ev.data || ev.data.type !== 'sw-activated') return;
        var cur = (document.querySelector('meta[name="mateo-build"]') || {}).content || BUILD;
        if (!ev.data.version || !cur || ev.data.version === cur) return;
        if (!reloading) { reloading = true; setTimeout(function () { try { location.reload(); } catch (e) {} }, 700); }
      });
    } catch (e) {}
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
