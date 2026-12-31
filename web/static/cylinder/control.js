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
    pollStatus();
    statusTimer = setInterval(pollStatus, 1500);
    configTimer = setInterval(loadConfig, 3000);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
