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
  function renderConfig() {
    var c = (data && data.config) || {};
    fillSelect('avatarSelect', data.avatars || [], c.avatar);
    fillSelect('outfitSelect', data.outfits || [], c.outfit);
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
    var liveBtn = $('liveBtn'); if (liveBtn) liveBtn.textContent = c.live === false ? 'Live-Modus aktivieren' : 'Live-Modus pausieren';
    var micBtn = $('micBtn'); if (micBtn) micBtn.textContent = c.mic_enabled === false ? 'Mikrofon einschalten' : 'Mikrofon ausschalten';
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
          fillSelect('outfitSelect', j.outfits || [], c.outfit);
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
      if (meta) meta.textContent = online ? ((r.avatar || '–') + ' · ' + (r.emotion || '–') + ' · ' + (r.fps || 0) + ' FPS') : '';
      if (detail) {
        if (!online) detail.textContent = 'Öffne die Zylinderansicht auf dem Anzeigegerät oder im Browser (/cylinder).';
        else detail.textContent = 'Clip: ' + (r.overrideClip || r.baseClip || '–') + ' · Bewegung: ' + (r.motionPerSec || 0) + ' m/s · Füße am Boden: ' + (r.feetGrounded ? 'ja' : 'nein') + ' (' + (r.footY || 0) + ' m) · Standortabweichung: ' + (r.rootDrift || 0) + ' m · Mikrofon: ' + (r.micEnabled ? 'an' : 'aus') + (r.lastError ? ' · Fehler: ' + r.lastError : '');
      }
    }).catch(function () {});
  }

  function bind() {
    $('avatarSelect').addEventListener('change', function (e) { saveConfig({ avatar: e.target.value }); });
    $('outfitSelect').addEventListener('change', function (e) { saveConfig({ outfit: e.target.value }); });
    $('voiceDe').addEventListener('change', function (e) { saveConfig({ voice: e.target.value }); });
    $('voiceEs').addEventListener('change', function (e) { saveConfig({ voice_es: e.target.value }); });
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
