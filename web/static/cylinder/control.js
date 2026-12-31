(function () {
  'use strict';
  var els = {};
  var data = null;
  var statusTimer = 0, configTimer = 0;

  function $(id) { return document.getElementById(id); }
  function setVal(id, v) { var e = $(id); if (e && v !== undefined && v !== null) e.value = v; }
  function setCheck(id, v) { var e = $(id); if (e) e.checked = !!v; }
  function getNum(id, def) { var e = $(id); var n = Number(e && e.value); return isFinite(n) ? n : def; }

  function api(path, opts) {
    return fetch(path, Object.assign({ credentials: 'same-origin', headers: { 'Content-Type': 'application/json' } }, opts || {}))
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); });
  }
  function saveConfig(patch) {
    return api('/api/cylinder/config', { method: 'PUT', body: JSON.stringify(patch) })
      .then(function (j) { if (j && j.config) { data.config = j.config; renderConfig(); } return j; })
      .catch(function (e) { showHint('Speichern fehlgeschlagen: ' + e.message); });
  }
  function command(action, extra) {
    return api('/api/cylinder/command', { method: 'POST', body: JSON.stringify(Object.assign({ action: action }, extra || {})) })
      .catch(function (e) { showHint('Befehl fehlgeschlagen: ' + e.message); });
  }
  function showHint(text) {
    var h = $('avatarHint'); if (h) h.textContent = text;
  }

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
  var manualCatalog = [];
  var manualCatalogReady = false;
  var manualList = [];
  var manualQueue = [];
  var manualQueueSel = 0;
  var manualLoopAllState = false;
  var manualLoopClipState = false;
  var manualRuntime = null;
  var manualLastRuntimeKey = '';
  var DISC_ENTRIES = [
    { type: 'activity', id: 'disc_knock', name: 'An die Scheibe klopfen' },
    { type: 'activity', id: 'disc_wipe_full', name: 'Scheibe abwischen & hinausschauen' },
    { type: 'activity', id: 'disc_wave_place', name: 'Hand anlegen & winken' },
    { type: 'activity', id: 'disc_peek_smile', name: 'Durch die Scheibe schauen & lächeln' }
  ];
  var MANUAL_CAT_LABELS = { everyday: 'Alltag', gesture: 'Gestik und Emotionen', disc: 'Zylinderinteraktionen', relax: 'Entspannung', yoga: 'Yoga', ballet: 'Ballett', gymnastics: 'Gymnastik', dance: 'Tanz', private: 'Privat' };

  function manualPrivateAllowed() {
    var c = (data && data.config) || {};
    return !!(c.private_mode && c.outfit === 'nude');
  }
  function manualEntryAllowed(en) {
    if (!en) return false;
    if (en.type === 'activity') return true;
    if (!en.clip) return false;
    if (!manualCatalogReady) return true;
    var c = manualCatalog.filter(function (x) { return x.clip === en.clip; })[0];
    if (!c) return false;
    if (c.private && !manualPrivateAllowed()) return false;
    return true;
  }
  function manualEntryLabel(en) {
    if (en.name) return en.name;
    if (en.type === 'activity') { var a = DISC_ENTRIES.filter(function (x) { return x.id === en.id; })[0]; return a ? a.name : en.id; }
    var c = manualCatalog.filter(function (x) { return x.clip === en.clip; })[0];
    return c ? (c.name || en.clip) : (en.clip || '');
  }
  function manualEntriesForCategory(cat) {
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
  function renderManualClips() {
    var cat = ($('manualCategory') && $('manualCategory').value) || 'everyday';
    var sel = $('manualClip'); if (!sel) return;
    manualList = manualEntriesForCategory(cat);
    sel.innerHTML = '';
    if (!manualList.length) {
      var o = document.createElement('option'); o.textContent = cat === 'private' ? 'Nur mit Privatmodus + Outfit Nude verfügbar' : 'Keine Animationen'; o.disabled = true; sel.appendChild(o);
      return;
    }
    manualList.forEach(function (en, i) {
      var o = document.createElement('option'); o.value = String(i); o.textContent = en.name || en.clip || en.id; sel.appendChild(o);
    });
  }
  function renderManualQueue() {
    var sel = $('manualQueueList'); if (!sel) return;
    sel.innerHTML = '';
    if (!manualQueue.length) {
      var o = document.createElement('option'); o.textContent = 'Warteschlange ist leer'; o.disabled = true; sel.appendChild(o);
    } else {
      manualQueue.forEach(function (en, i) {
        var o = document.createElement('option'); o.value = String(i); o.textContent = (i + 1) + '. ' + manualEntryLabel(en); sel.appendChild(o);
      });
      if (manualQueueSel >= manualQueue.length) manualQueueSel = manualQueue.length - 1;
      if (manualQueueSel < 0) manualQueueSel = 0;
      sel.value = String(manualQueueSel);
    }
    setCheck('manualLoopAll', manualLoopAllState);
    setCheck('manualLoopClip', manualLoopClipState);
  }
  function filterManualQueue() {
    var changed = false;
    var kept = [];
    manualQueue.forEach(function (en) { if (manualEntryAllowed(en)) kept.push(en); else changed = true; });
    if (changed) {
      manualQueue = kept;
      if (manualQueueSel >= manualQueue.length) manualQueueSel = Math.max(0, manualQueue.length - 1);
      renderManualQueue();
    }
    return changed;
  }
  function sendManual(action, extra) {
    return command(action, extra).then(function () { setTimeout(pollStatus, 250); });
  }
  function manualQueueChanged(play) {
    filterManualQueue();
    var payload = { entries: manualQueue, index: manualQueueSel, loopAll: manualLoopAllState, loopClip: manualLoopClipState };
    if (play) sendManual('manual_play', payload);
    else sendManual('manual_set_queue', payload);
  }
  function renderManualStatus() {
    var el = $('manualStatus'); if (!el) return;
    var r = manualRuntime;
    if (r && r.active) {
      var st = r.paused ? 'pausiert' : (r.transition ? 'Übergang' : 'läuft');
      el.textContent = 'Aktuell: ' + (r.currentLabel || r.currentClip || '–') + ' · ' + st + ' · ' + ((r.index || 0) + 1) + '/' + (r.count || 1) + (r.loopAll ? ' · Liste wiederholt' : '') + (r.loopClip ? ' · Einzelwiederholung' : '');
      el.className = 'manual-status active';
    } else {
      el.textContent = 'Automatischer Live-Modus';
      el.className = 'manual-status';
    }
  }
  function syncManualRuntime(r) {
    manualRuntime = r || null;
    renderManualStatus();
    if (!r || !r.active) return;
    var key = JSON.stringify({ e: r.entries || [], i: r.index || 0, la: !!r.loopAll, lc: !!r.loopClip });
    if (key !== manualLastRuntimeKey) {
      manualLastRuntimeKey = key;
      manualQueue = (r.entries || []).map(function (en) { return en.type === 'activity' ? { type: 'activity', id: en.id || en.clip, name: en.name || '' } : { type: 'clip', clip: en.clip, name: en.name || '' }; });
      filterManualQueue();
      manualQueueSel = Math.max(0, Math.min(Math.max(0, manualQueue.length - 1), Number(r.index) || 0));
      manualLoopAllState = !!r.loopAll; manualLoopClipState = !!r.loopClip;
      renderManualQueue();
    }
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
  function savePlaylists(pls) {
    return saveConfig({ playlists: pls }).then(function () { if (data && data.config) { data.config.playlists = pls; renderPlaylists(); } });
  }
  function loadManualCatalog() {
    return fetch('/static/cylinder/cylinder_animations.json', { credentials: 'same-origin', cache: 'no-store' })
      .then(function (r) { return r.json(); })
      .then(function (j) { manualCatalog = (j && j.clips) || []; manualCatalogReady = true; if (filterManualQueue()) manualQueueChanged(false); renderManualClips(); renderManualQueue(); })
      .catch(function () {});
  }
  function playManualEntry(en) {
    if (!en || !manualEntryAllowed(en)) { showHint('Diese Animation ist im aktuellen Modus nicht verfügbar.'); return; }
    manualQueue = [en]; manualQueueSel = 0; renderManualQueue();
    sendManual('manual_play', { entries: manualQueue, index: 0, loopAll: manualLoopAllState, loopClip: manualLoopClipState });
  }
  function selectedManualEntry() {
    var sel = $('manualClip'); if (!sel) return null;
    var idx = Number(sel.value);
    return manualList[idx] || null;
  }
  function selectedQueueIndex() {
    var sel = $('manualQueueList'); if (!sel) return manualQueueSel;
    var n = Number(sel.value);
    return isFinite(n) && n >= 0 && n < manualQueue.length ? n : manualQueueSel;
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
  function renderConfig() {
    var c = (data && data.config) || {};
    fillSelect('avatarSelect', data.avatars || [], c.avatar);
    renderOutfits(c);
    renderPrivate(c);
    filterManualQueue();
    renderManualClips();
    renderManualQueue();
    renderPlaylists();
    var voices = data.voices || {};
    fillSelect('voiceDe', voices.de || [], c.voice || '');
    fillSelect('voiceEs', voices.es || [], c.voice_es || '');
    var sp = c.spontaneous || {};
    setCheck('spEnabled', sp.enabled !== false);
    setCheck('spGestures', sp.gestures !== false);
    setCheck('spGreeting', sp.greeting !== false);
    setCheck('spSpeech', !!sp.speech);
    setVal('spGap', sp.speech_min_gap_s || 420);
    setVal('spRest', sp.rest_after_s || 300);
    var cal = c.calibration || {};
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
    renderActivity(c.activity || {});
    var liveBtn = $('liveBtn'); if (liveBtn) liveBtn.textContent = c.live === false ? 'Live-Modus aktivieren' : 'Live-Modus pausieren';
    var micBtn = $('micBtn'); if (micBtn) micBtn.textContent = c.mic_enabled === false ? 'Mikrofon einschalten' : 'Mikrofon ausschalten';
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
    if (hint) hint.textContent = a.schedule_enabled ? 'Tagesrhythmus aktiv – manuelle Auswahl gilt sofort bis zum nächsten geplanten Wechsel.' : 'Manuelle Auswahl wird sofort übernommen und gespeichert.';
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
    showHint('Aktivität gespeichert – die Zylinderanzeige übernimmt sie sofort.');
  }
  function loadConfig() {
    return api('/api/cylinder/config').then(function (j) {
      data = j;
      if (j && j.config) {
        // keep current unsaved calibration edits on background refresh
        if (!document.activeElement || !document.activeElement.closest || !document.activeElement.closest('.cal-grid')) {
          renderConfig();
        } else {
          var c = j.config;
          fillSelect('avatarSelect', j.avatars || [], c.avatar);
          renderOutfits(c);
          renderPrivate(c);
          if (filterManualQueue()) manualQueueChanged(false);
          renderManualClips(); renderManualQueue(); renderPlaylists();
        }
      }
    }).catch(function () {});
  }
  function status() {
    if (!data) return;
    var c = data.config || {};
    var liveBtn = $('liveBtn'), micBtn = $('micBtn');
    if (liveBtn) liveBtn.textContent = c.live === false ? 'Live-Modus aktivieren' : 'Live-Modus pausieren';
    if (micBtn) micBtn.textContent = c.mic_enabled === false ? 'Mikrofon einschalten' : 'Mikrofon ausschalten';
  }
  function pollStatus() {
    api('/api/cylinder/status').then(function (j) {
      var r = (j && j.runtime) || {};
      syncManualRuntime(r.manual || null);
      var online = !!r.online;
      var dot = $('statusDot'), title = $('statusTitle'), meta = $('statusMeta'), detail = $('statusDetail');
      if (dot) dot.className = 'dot ' + (online ? 'on' : 'warn');
      if (title) title.textContent = online ? ('Zylinder aktiv · ' + (r.state || 'IDLE')) : 'Zylinderanzeige nicht verbunden';
      if (meta) meta.textContent = online ? ((r.avatar || '–') + ' · ' + (r.outfit || '–') + ' · ' + (r.emotion || '–') + ' · ' + (r.fps || 0) + ' FPS' + (r.privateMode ? ' · privat' : '')) : '';
      if (detail) {
        if (!online) detail.textContent = 'Öffne die Zylinderansicht auf dem Anzeigegerät oder im Browser (/cylinder).';
        else detail.textContent = 'Clip: ' + (r.overrideClip || r.baseClip || '–') + ' · Aktivität: ' + (r.activityLevel || '–') + (r.activityId ? ' / ' + r.activityId : '') + ' · Haltung: ' + (r.posture || '–') + ' · Bewegung: ' + (r.motionPerSec || 0) + ' m/s · Füße/Kontakt: ' + (r.feetGrounded ? 'ja' : 'nein') + ' (' + (r.footY || 0) + ' m) · Standort: ' + (r.stageX || 0) + '/' + (r.stageZ || 0) + ' m, ' + (r.stageYawDeg || 0) + '°' + (r.contactActive ? ' · Scheibenkontakt: ' + (r.contactKind || 'an') : '') + ' · Mikrofon: ' + (r.micEnabled ? 'an' : 'aus') + (r.lastError ? ' · Fehler: ' + r.lastError : '');
      }
    }).catch(function () {});
  }

  function applyImmediate() {
    command('sync');
  }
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
  function bind() {
    $('avatarSelect').addEventListener('change', function (e) {
      saveConfig({ avatar: e.target.value }).then(applyImmediate);
    });
    $('outfitSelect').addEventListener('change', function (e) {
      saveConfig({ outfit: e.target.value }).then(applyImmediate);
    });
    $('privateToggle').addEventListener('change', function (e) {
      saveConfig({ private_mode: !!e.target.checked }).then(applyImmediate);
    });
    $('voiceDe').addEventListener('change', function (e) { saveConfig({ voice: e.target.value }).then(applyImmediate); });
    $('voiceEs').addEventListener('change', function (e) { saveConfig({ voice_es: e.target.value }).then(applyImmediate); });
    $('previewBtn').addEventListener('click', function () { previewVoice(false); });
    $('previewStopBtn').addEventListener('click', function () {
      var a = $('previewAudio'); if (a) { try { a.pause(); } catch (e) {} }
    });
    $('sayText').addEventListener('keydown', function (e) {
      if (e.key === 'Enter') { e.preventDefault(); previewVoice(true); }
    });
    ['spEnabled', 'spGestures', 'spGreeting', 'spSpeech'].forEach(function (id) {
      $(id).addEventListener('change', saveSpontaneous);
    });
    $('spGap').addEventListener('change', saveSpontaneous);
    $('spRest').addEventListener('change', saveSpontaneous);
    $('liveBtn').addEventListener('click', function () {
      var c = (data && data.config) || {};
      var live = c.live === false;
      saveConfig({ live: live }).then(function () { command('live', { value: live }); });
    });
    $('micBtn').addEventListener('click', function () {
      var c = (data && data.config) || {};
      var on = c.mic_enabled === false;
      saveConfig({ mic_enabled: on }).then(function () { command('mic', { value: on }); });
    });
    $('listenBtn').addEventListener('click', function () { command('listen_once'); });
    $('interruptBtn').addEventListener('click', function () { command('interrupt'); });
    $('greetBtn').addEventListener('click', function () { command('greet'); });
    $('sayBtn').addEventListener('click', function () {
      var t = ($('sayText') && $('sayText').value || '').trim();
      if (t) command('say', { text: t });
    });
    $('manualCategory').addEventListener('change', function () { renderManualClips(); });
    $('manualPlayBtn').addEventListener('click', function () { var en = selectedManualEntry(); if (en) playManualEntry(en); });
    $('manualAddBtn').addEventListener('click', function () {
      var en = selectedManualEntry(); if (!en || !manualEntryAllowed(en)) return;
      manualQueue.push(Object.assign({}, en)); manualQueueSel = manualQueue.length - 1; renderManualQueue();
      manualQueueChanged(false);
    });
    $('manualPauseBtn').addEventListener('click', function () { sendManual('manual_pause'); });
    $('manualResumeBtn').addEventListener('click', function () { sendManual('manual_resume'); });
    $('manualStopBtn').addEventListener('click', function () { sendManual('manual_stop'); });
    $('manualPrevBtn').addEventListener('click', function () { sendManual('manual_prev'); });
    $('manualNextBtn').addEventListener('click', function () { sendManual('manual_next'); });
    $('manualAutoBtn').addEventListener('click', function () { sendManual('manual_auto'); });
    $('manualLoopClip').addEventListener('change', function () { manualLoopClipState = !!this.checked; manualQueueChanged(!!(manualRuntime && manualRuntime.active)); });
    $('manualLoopAll').addEventListener('change', function () { manualLoopAllState = !!this.checked; manualQueueChanged(!!(manualRuntime && manualRuntime.active)); });
    $('manualPlayQueueBtn').addEventListener('click', function () {
      filterManualQueue();
      if (!manualQueue.length) { showHint('Die Warteschlange ist leer.'); return; }
      manualQueueSel = Math.max(0, Math.min(manualQueue.length - 1, selectedQueueIndex()));
      manualQueueChanged(true);
    });
    $('manualQueueList').addEventListener('change', function () { manualQueueSel = selectedQueueIndex(); });
    $('manualQueueUpBtn').addEventListener('click', function () {
      var i = selectedQueueIndex(); if (i <= 0) return;
      var tmp = manualQueue[i - 1]; manualQueue[i - 1] = manualQueue[i]; manualQueue[i] = tmp; manualQueueSel = i - 1; renderManualQueue(); manualQueueChanged(false);
    });
    $('manualQueueDownBtn').addEventListener('click', function () {
      var i = selectedQueueIndex(); if (i >= manualQueue.length - 1) return;
      var tmp = manualQueue[i + 1]; manualQueue[i + 1] = manualQueue[i]; manualQueue[i] = tmp; manualQueueSel = i + 1; renderManualQueue(); manualQueueChanged(false);
    });
    $('manualQueueRemoveBtn').addEventListener('click', function () {
      var i = selectedQueueIndex(); if (i < 0 || i >= manualQueue.length) return;
      manualQueue.splice(i, 1); manualQueueSel = Math.max(0, Math.min(manualQueue.length - 1, i)); renderManualQueue(); manualQueueChanged(false);
    });
    $('manualQueueClearBtn').addEventListener('click', function () {
      manualQueue = []; manualQueueSel = 0; renderManualQueue(); manualQueueChanged(false);
    });
    $('playlistSaveBtn').addEventListener('click', function () {
      filterManualQueue();
      if (!manualQueue.length) { showHint('Die Warteschlange ist leer.'); return; }
      var name = ($('playlistName') && $('playlistName').value || '').trim() || ('Wiedergabeliste ' + (((data && data.config && data.config.playlists) || []).length + 1));
      var pls = ((data && data.config && data.config.playlists) || []).slice();
      var existing = pls.filter(function (p) { return p.name === name; })[0];
      var entry = { id: existing ? existing.id : ('pl' + Date.now().toString(36)), name: name, loop_all: manualLoopAllState, entries: manualQueue.map(function (e) { return e.type === 'activity' ? { type: 'activity', id: e.id, name: e.name || manualEntryLabel(e) } : { type: 'clip', clip: e.clip, name: e.name || manualEntryLabel(e) }; }) };
      if (existing) { pls[pls.indexOf(existing)] = entry; } else pls.push(entry);
      savePlaylists(pls).then(function () { showHint('Wiedergabeliste „' + name + '“ gespeichert.'); });
    });
    $('playlistLoadBtn').addEventListener('click', function () {
      var id = ($('playlistSelect') && $('playlistSelect').value) || '';
      var pl = ((data && data.config && data.config.playlists) || []).filter(function (p) { return p.id === id; })[0];
      if (!pl) { showHint('Keine Wiedergabeliste ausgewählt.'); return; }
      manualQueue = (pl.entries || []).map(function (e) { return e.type === 'activity' ? { type: 'activity', id: e.id || e.clip, name: e.name || '' } : { type: 'clip', clip: e.clip, name: e.name || '' }; });
      filterManualQueue();
      manualQueueSel = 0; manualLoopAllState = !!pl.loop_all; renderManualQueue();
      if ($('playlistName')) $('playlistName').value = pl.name || '';
      manualQueueChanged(false);
      showHint('Wiedergabeliste „' + (pl.name || pl.id) + '“ geladen (' + manualQueue.length + ' Einträge).');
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
      command('calibrate', { value: on });
      this.classList.toggle('active', on);
    });
    $('fullscreenBtn').addEventListener('click', function () {
      var w = window.open('/cylinder', '_blank');
      if (w) return;
      command('fullscreen');
    });
  }
  function saveSpontaneous() {
    saveConfig({ spontaneous: {
      enabled: $('spEnabled').checked, gestures: $('spGestures').checked,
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
  function init() {
    els = {};
    bind();
    loadConfig();
    loadManualCatalog();
    pollStatus();
    statusTimer = setInterval(pollStatus, 1500);
    configTimer = setInterval(loadConfig, 3000);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
