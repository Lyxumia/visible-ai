/* Cylinder Edition client: standalone page, independent from the apartment engine.
 * Renders one avatar continuously, connects the existing Mateo WebSocket protocol
 * for conversation state / speech / emotions and supports mic + wake word.
 * The animation controller never waits for the LLM or the network. */
(function () {
  'use strict';
  var Q = new URLSearchParams(location.search);
  var OPT_CAPTIONS = Q.get('captions') === '1';

  var state = {
    config: null,
    engine: null,
    ws: null, wsReady: false, wsRetry: 0, wsTimer: 0, lastMsgAt: 0, pingTimer: 0,
    serverState: 'idle', sessionReady: false,
    emotion: 'neutral', dbEmotion: 'calm',
    turn: null, turnTimer: 0,
    audioCtx: null, master: null, unlocked: false,
    livePaused: false, micEnabled: false, micDesired: false, micStream: null, micSource: null, micProcessor: null, micSink: null,
    micNoise: 0.012, micLevel: 0, micErr: '',
    recording: null, recTimer: 0, preRoll: [], preRollSamples: 0,
    wakePassiveSent: 0, followUpUntil: 0, speechOnsetAt: 0, speakingSince: 0,
    pendingCommand: '', wakeTurnId: null, greetingSent: false,
    heartbeatTimer: 0, configTimer: 0,
    lastError: '', commandLog: [], serverPrivate: null, bargeOnsetAt: 0, bargeInCount: 0, audioUnderruns: 0, outputLevel: 0,
    lastReplyText: '', lastSpeakerName: '', lastChunkCount: 0,
    clientId: 'cyl-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 8),
    sessionStart: Date.now(), lastAck: null, updatePending: false,
    desiredMode: 'live', desiredModeRevision: 0
  };

  var els = {};
  function $(id) { return document.getElementById(id); }
  function nowSec() { return performance.now() / 1000; }
  function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }

  function toast(text, ms) {
    if (!els.toast) return;
    var show = OPT_CAPTIONS || Q.get('debug') === '1';
    els.toast.textContent = show ? String(text || '') : '';
    els.toast.hidden = !(show && text);
    if (els.toastTimer) clearTimeout(els.toastTimer);
    if (text) els.toastTimer = setTimeout(function () { els.toast.hidden = true; }, ms || 2600);
  }
  function sr(text) { if (els.sr) els.sr.textContent = String(text || ''); }
  function setCaption(text) {
    if (!els.captions) return;
    if (!OPT_CAPTIONS) { els.captions.hidden = true; return; }
    els.captions.textContent = String(text || '');
    els.captions.hidden = !text;
  }
  function mapEmotion(id) {
    var raw = String(id || '').trim().toLowerCase();
    if (window.CylinderEmotions && window.CylinderEmotions.indexOf(raw) >= 0) return raw;
    var aliases = window.CylinderEmotionAliases || {};
    return aliases[raw] || 'neutral';
  }

  /* ---------------------------- Knock sound (subtle, optional) ---------------------------- */
  function playKnockSound(index) {
    try {
      var ctx = state.audioCtx;
      if (!ctx || ctx.state !== 'running' || !state.unlocked) return;
      var t0 = ctx.currentTime + 0.005 + (Number(index) || 0) * 0.0;
      var out = ctx.createGain();
      out.gain.setValueAtTime(0.0001, t0);
      out.gain.exponentialRampToValueAtTime(0.075, t0 + 0.006);
      out.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.12);
      out.connect(ctx.destination);
      // short filtered noise burst (knuckle on glass)
      var len = Math.max(1, Math.floor(ctx.sampleRate * 0.09));
      var buf = ctx.createBuffer(1, len, ctx.sampleRate);
      var data = buf.getChannelData(0);
      for (var i = 0; i < len; i++) data[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, 4);
      var src = ctx.createBufferSource(); src.buffer = buf;
      var bp = ctx.createBiquadFilter(); bp.type = 'bandpass'; bp.frequency.setValueAtTime(1250, t0); bp.Q.setValueAtTime(1.4, t0);
      src.connect(bp); bp.connect(out); src.start(t0);
      // soft low thump for body
      var osc = ctx.createOscillator(); osc.type = 'sine'; osc.frequency.setValueAtTime(165, t0); osc.frequency.exponentialRampToValueAtTime(80, t0 + 0.09);
      var og = ctx.createGain(); og.gain.setValueAtTime(0.045, t0); og.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.11);
      osc.connect(og); og.connect(ctx.destination); osc.start(t0); osc.stop(t0 + 0.13);
    } catch (e) {}
  }

  /* ---------------------------- Engine ---------------------------- */
  function initEngine() {
    state.engine = new window.CylinderEngine(els.canvas, {
      avatar: 'mateo_busch', outfit: 'alltag', autoLoad: false,
      onLoaded: function (avatar, outfit) {
        sr('Avatar geladen: ' + avatar);
        sendHeartbeat();
      },
      onClipsReady: function (clips) {
        sr('Animationen bereit: ' + clips.length);
        sendHeartbeat();
      },
      onError: function (e) {
        state.lastError = String((e && e.message) || e || '');
      },
      onState: function (s, prev) {
        sr('Zustand: ' + s);
      },
      onEmotion: function (emo) {
        sr('Emotion: ' + emo);
      },
      onGesture: function (name) {
        state.lastGesture = name;
      },
      onBackground: function (bg) {
        if (els.stage) els.stage.style.background = bg;
      },
      onSpontaneousSpeech: function () {
        if (!state.wsReady || state.livePaused || !state.config || !state.config.spontaneous || !state.config.spontaneous.speech) return;
        if (state.turn || state.recording) return;
        wsSend({ type: 'cylinder_spontaneous' });
      },
      onKnock: function (index) { playKnockSound(index); }
    });
    window.__cylinderEngine = state.engine;
  }

  /* ---------------------------- Config ---------------------------- */
  function applyConfig(cfg) {
    if (!cfg || typeof cfg !== 'object') return;
    var prev = state.config || {};
    state.config = cfg;
    // v88: Live/Manuell are explicit operating modes in the engine. The legacy
    // "live" config flag no longer silently pauses microphone/greeting; manual
    // mode itself pauses automatic activities.
    state.livePaused = false;
    state.micDesired = cfg.mic_enabled !== false;
    if (state.engine) {
      state.engine.setConfig(cfg);
      state.engine.setSpontaneous(cfg.spontaneous || {});
    }
    if (cfg.desired_mode) applyDesiredMode(cfg.desired_mode, cfg.desired_mode_revision);
    updateCalibrationGuide(cfg.calibration || {});
    syncMicDesired();
    syncPrivate(false);
    sendClientContext();
    if (state.wsReady) maybeGreet();
  }
  function syncPrivate(force) {
    if (!state.wsReady || !state.config) return;
    var want = !!state.config.private_mode;
    if (!force && state.serverPrivate === want) return;
    state.serverPrivate = want;
    wsSend({ type: 'set_private', enabled: want });
  }
  function applyDesiredMode(mode, rev) {
    if (!mode || !state.engine) return;
    mode = mode === 'manual' ? 'manual' : 'live';
    var rv = Number(rev);
    if (isFinite(rv) && rv > 0) {
      if (rv < Number(state.desiredModeRevision || 0)) return;
      state.desiredModeRevision = rv;
    }
    state.desiredMode = mode;
    var e = state.engine;
    var m = e.getManualState ? e.getManualState() : { active: false, pending: false };
    if (mode === 'live') {
      if (e.operatingMode !== 'live' || m.active || m.pending || m.paused) {
        try { e.manualAuto(); } catch (err) {}
        sendHeartbeat();
      }
    } else {
      if (e.operatingMode === 'live') {
        try { e.manualEnterRest(); } catch (err) {}
        sendHeartbeat();
      }
    }
  }
  function loadConfig() {
    return fetch('/api/cylinder/config', { credentials: 'same-origin', cache: 'no-store' })
      .then(function (r) { return r.json(); })
      .then(function (j) {
        if (j && j.config) {
          if (j.desired_mode !== undefined) { j.config.desired_mode = j.desired_mode; j.config.desired_mode_revision = j.desired_mode_revision; }
          applyConfig(j.config);
        }
        return j;
      })
      .catch(function () {});
  }
  function updateCalibrationGuide(cal) {
    if (!els.guide) return;
    var show = Q.get('calibrate') === '1' || Q.get('calibration') === '1' || state.forceGuide;
    els.guide.hidden = !show;
    if (!show) return;
    var top = Math.round((Number(cal.safe_top) || 0) * 1000) / 10;
    var bottom = Math.round((Number(cal.safe_bottom) || 0) * 1000) / 10;
    if (els.safe) { els.safe.style.top = top + '%'; els.safe.style.bottom = bottom + '%'; }
  }

  /* ---------------------------- WebSocket ---------------------------- */
  function wsUrl() { return (location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws'; }
  function wsSend(obj) {
    if (!state.ws || state.ws.readyState !== 1) return false;
    try { state.ws.send(JSON.stringify(obj)); return true; } catch (e) { return false; }
  }
  function connectWs() {
    if (state.ws && (state.ws.readyState === 0 || state.ws.readyState === 1)) return;
    if (state.wsTimer) { clearTimeout(state.wsTimer); state.wsTimer = 0; }
    var sock;
    try { sock = new WebSocket(wsUrl()); } catch (e) { scheduleReconnect(); return; }
    state.ws = sock;
    sock.onopen = function () {
      if (state.ws !== sock) return;
      state.wsRetry = 0;
      state.lastMsgAt = Date.now();
      wsSend({ type: 'auth', role: 'device', clientId: state.clientId, hello: {
        name: 'Zylinder', platform: 'Cylinder Edition', mode: 'client', clientId: state.clientId,
        caps: { prefer_server: false, low_power: false, cylinder: true }
      }});
      startPing();
    };
    sock.onmessage = function (ev) {
      if (state.ws !== sock) return;
      state.lastMsgAt = Date.now();
      var msg;
      try { msg = JSON.parse(ev.data); } catch (e) { return; }
      if (msg && msg.type) handleMessage(msg);
    };
    sock.onclose = function () {
      if (state.ws !== sock) return;
      state.ws = null; state.wsReady = false; state.sessionReady = false;
      stopPing();
      onWsDown();
      scheduleReconnect();
    };
    sock.onerror = function () {};
  }
  function scheduleReconnect() {
    if (state.wsTimer) return;
    var delays = [300, 700, 1200, 2000, 3500];
    var delay = delays[Math.min(state.wsRetry, delays.length - 1)] + Math.round(Math.random() * 200);
    state.wsRetry++;
    state.wsTimer = setTimeout(function () { state.wsTimer = 0; connectWs(); }, delay);
  }
  function startPing() {
    stopPing();
    state.pingTimer = setInterval(function () {
      if (!state.ws || state.ws.readyState !== 1) return;
      if (Date.now() - state.lastMsgAt > 45000) { try { state.ws.close(); } catch (e) {} return; }
      wsSend({ type: 'ping', ts: Date.now() });
    }, 20000);
  }
  function stopPing() { if (state.pingTimer) { clearInterval(state.pingTimer); state.pingTimer = 0; } }
  function onWsDown() {
    // The animation controller keeps running uninterrupted; only the conversation
    // state falls back to a calm idle state.
    if (state.engine) state.engine.setConversationState('IDLE', { force: true });
    setCaption('');
    sendHeartbeat();
  }
  function sendClientContext() {
    if (!state.wsReady || !state.config) return;
    wsSend({ type: 'client_context', scene: 'studio', shower: '', handsFree: !!state.micEnabled, wakeAuto: true,
      micEnabled: !!state.micEnabled, workMode: false, avatar: state.config.avatar || '', cylinder: true,
      cylinder_live: !state.livePaused, spontaneous: !!(state.config.spontaneous && state.config.spontaneous.speech) });
  }
  function sendWakeState(passive, listening, reason) {
    wsSend({ type: 'wake_state', passive: !!passive, listening: !!listening, reason: reason || 'cylinder',
      handsFree: !!state.micEnabled, wakeAuto: true, micEnabled: !!state.micEnabled, workMode: false });
  }

  function handleMessage(msg) {
    switch (msg.type) {
      case 'ready': onReady(msg); break;
      case 'state': onServerState(msg); break;
      case 'speak_chunk': onSpeakChunk(msg); break;
      case 'turn_done': onTurnDone(msg); break;
      case 'interrupted': onInterrupted(msg); break;
      case 'wake_detected': onWakeDetected(msg); break;
      case 'proactive': setCaption(msg.text || ''); sr(msg.text || ''); break;
      case 'notification': if (msg.body) { setCaption(msg.title ? msg.title + ': ' + msg.body : msg.body); } break;
      case 'error': state.lastError = msg.message || msg.code || 'error'; if (msg.code !== 'living_invalid') { engineStateSafe('IDLE'); } break;
      case 'cylinder_command': onCommand(msg); break;
      case 'private':
        state.serverPrivate = !!msg.enabled;
        if (state.config && !!state.config.private_mode !== state.serverPrivate) {
          state.config.private_mode = state.serverPrivate;
        }
        break;
      case 'auth_error': state.wsReady = false; break;
      case 'pong': break;
      default: break;
    }
  }
  function engineStateSafe(s) {
    if (state.engine) state.engine.setConversationState(s, { force: true });
  }
  function onReady(msg) {
    state.wsReady = true;
    state.sessionReady = true;
    state.serverState = msg.state || 'idle';
    if (msg.emotion && msg.emotion.id) { state.dbEmotion = msg.emotion.id; state.engine.setEmotion(mapEmotion(msg.emotion.id)); }
    wsSend({ type: 'set_mode', mode: 'client' });
    wsSend({ type: 'set_language', language: 'de' });
    state.serverPrivate = null;
    syncPrivate(true);
    sendClientContext();
    if (state.micEnabled) sendWakeState(true, false, 'cylinder_ready');
    if (state.livePaused) engineStateSafe('IDLE');
    else if (msg.state === 'idle') engineStateSafe('IDLE');
    maybeGreet();
    flushPendingCommand();
    sendHeartbeat();
  }
  function onServerState(msg) {
    if (msg.emotion && msg.emotion.id) {
      var prev = state.dbEmotion;
      state.dbEmotion = msg.emotion.id;
      var mapped = mapEmotion(msg.emotion.id);
      if (mapped !== state.engine.emotion) {
        state.engine.setEmotion(mapped);
        if (prev !== state.dbEmotion && !state.turn && state.engine.state !== 'SPEAKING' && state.engine.state !== 'THINKING') {
          state.engine.setConversationState('REACTING', { emotion: mapped, duration: 1.7 });
        }
      }
    }
    var st = msg.state;
    state.serverState = st;
    if (st === 'thinking') {
      if (state.engine.state !== 'SPEAKING' || !state.engine.segments.length) state.engine.setConversationState('THINKING');
    } else if (st === 'speaking') {
      if (!state.engine.speaking) state.engine.setConversationState('SPEAKING');
    } else if (st === 'idle') {
      if (!state.turn || !state.turn.active) {
        if (state.engine.state !== 'SPEAKING' || !state.engine.segments.length) {
          if (state.engine.state !== 'IDLE' && state.engine.state !== 'RESTING' && state.engine.state !== 'REACTING') state.engine.setConversationState('IDLE', { force: true });
        }
      } else {
        state.turn.serverIdle = true;
        tryFinishTurn();
      }
    }
  }

  /* ---------------------------- Wake / greeting ---------------------------- */
  function maybeGreet() {
    if (state.greetingSent || !state.wsReady || state.livePaused) return;
    if (!state.config || !state.config.spontaneous || !state.config.spontaneous.greeting) return;
    if (!state.unlocked) return;
    state.greetingSent = true;
    state.engine.sessionGreeting();
    wsSend({ type: 'cylinder_greeting' });
    state.followUpUntil = nowSec() + 16;
  }
  function onWakeDetected(msg) {
    state.engine.triggerAttentive();
    state.engine.setEmotion(mapEmotion(msg.emotion && msg.emotion.id) || 'freundlich');
    state.engine.setConversationState('LISTENING');
    state.wakeTurnId = msg.turn_id;
    state.pendingCommand = String(msg.command_text || '').trim();
    state.greetingSent = true;
    state.followUpUntil = nowSec() + 18;
    if (state.recording) cancelRecording();
  }
  function flushPendingCommand() {
    if (!state.pendingCommand || !state.wsReady) return;
    var cmd = state.pendingCommand; state.pendingCommand = '';
    setTimeout(function () {
      if (!state.wsReady) { state.pendingCommand = cmd; return; }
      sendUserText(cmd, 'wake');
    }, 120);
  }
  function sendUserText(text, source) {
    text = String(text || '').trim();
    if (!text || !state.wsReady) return false;
    state.lastReplyText = ''; state.lastChunkCount = 0;
    state.turnEmotionStart = state.engine ? state.engine.emotion : state.dbEmotion;
    state.engine.notifyInteraction();
    state.engine.setConversationState('THINKING');
    setCaption(text);
    return wsSend({ type: 'user_text', text: text, source: source || 'text' });
  }

  /* ---------------------------- Audio playback ---------------------------- */
  function ensureAudio() {
    if (state.audioCtx) return state.audioCtx;
    var AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return null;
    try {
      state.audioCtx = new AC();
      state.master = state.audioCtx.createGain();
      state.master.gain.value = 1.0;
      state.master.connect(state.audioCtx.destination);
      try {
        state.analyser = state.audioCtx.createAnalyser();
        state.analyser.fftSize = 1024;
        state.analyser.smoothingTimeConstant = 0.25;
        state.analyserBuf = new Float32Array(1024);
        state.master.connect(state.analyser);
      } catch (e) { state.analyser = null; }
    } catch (e) { state.audioCtx = null; }
    return state.audioCtx;
  }
  function tryUnlockAudio() {
    var ctx = ensureAudio();
    if (!ctx) return Promise.resolve(false);
    if (ctx.state === 'running') { state.unlocked = true; hideUnlock(); maybeGreet(); return Promise.resolve(true); }
    return ctx.resume().then(function () {
      if (ctx.state === 'running') { state.unlocked = true; hideUnlock(); maybeGreet(); syncMicDesired(); return true; }
      showUnlock(); return false;
    }).catch(function () { showUnlock(); return false; });
  }
  function showUnlock() {
    if (!els.unlock) return;
    els.unlock.hidden = false;
    if (els.unlockBtn) els.unlockBtn.textContent = (state.micDesired || (state.config && state.config.mic_enabled !== false)) ? 'Ton & Mikrofon aktivieren' : 'Ton aktivieren';
  }
  function hideUnlock() { if (els.unlock) els.unlock.hidden = true; }
  function b64ToBuf(b64) {
    var bin = atob(b64), len = bin.length, bytes = new Uint8Array(len);
    for (var i = 0; i < len; i++) bytes[i] = bin.charCodeAt(i);
    return bytes.buffer;
  }
  function decodeAudio(buf) {
    return new Promise(function (resolve, reject) {
      var ctx = ensureAudio(); if (!ctx) { reject(new Error('no audio')); return; }
      var done = false;
      var ok = function (b) { if (!done) { done = true; resolve(b); } };
      var fail = function (e) { if (!done) { done = true; reject(e || new Error('decode')); } };
      try { var p = ctx.decodeAudioData(buf, ok, fail); if (p && p.then) p.then(ok, fail); } catch (e) { fail(e); }
    });
  }
  function stopTurnAudio() {
    var t = state.turn;
    if (t && t.sources) {
      t.sources.forEach(function (src) { try { src.onended = null; src.stop(0); } catch (e) {} try { src.disconnect(); } catch (e) {} });
      t.sources = [];
    }
    if (state.turnTimer) { clearTimeout(state.turnTimer); state.turnTimer = 0; }
  }
  function resetTurn() {
    stopTurnAudio();
    state.turn = null;
  }
  function ensureTurn(tid) {
    if (state.turn && state.turn.id === tid) return state.turn;
    if (state.turn) resetTurn();
    state.lastReplyText = ''; state.lastChunkCount = 0;
    state.turn = { id: tid, received: 0, scheduled: 0, expected: null, done: false, seen: {}, sources: [], cursor: 0, chain: Promise.resolve(), active: true, finished: false, serverIdle: false, lastText: '', emotionChanged: false, emotionStart: state.turnEmotionStart || state.dbEmotion };
    return state.turn;
  }
  function onSpeakChunk(msg) {
    if (msg.turn_id === undefined || msg.turn_id === null) return;
    var T = ensureTurn(msg.turn_id);
    var key = String(msg.index) + ':' + String(msg.part === undefined ? '' : msg.part);
    if (T.seen[key]) return;
    T.seen[key] = true;
    T.received++;
    if (msg.text) { T.lastText = (T.lastText ? T.lastText + ' ' : '') + String(msg.text); state.lastReplyText = T.lastText; setCaption(msg.text); }
    state.lastChunkCount++;
    if (msg.speaker_name) state.lastSpeakerName = String(msg.speaker_name);
    if (msg.emotion && msg.emotion.id) { var mappedEmo = mapEmotion(msg.emotion.id); if (T.emotionStart && mappedEmo !== T.emotionStart) T.emotionChanged = true; state.dbEmotion = msg.emotion.id; state.engine.setEmotion(mappedEmo); }
    if (state.engine.state !== 'SPEAKING') state.engine.setConversationState('SPEAKING');
    if (state.pendingCommand && state.turn && state.turn.id !== msg.turn_id) { /* keep until turn end */ }
    state.speakingSince = nowSec();
    T.active = true;
    T.pending = (T.pending || 0) + 1;
    T.chain = T.chain.then(function () {
      if (state.turn !== T || T.finished) return null;
      var decode;
      if (msg.audio_b64) {
        try { decode = decodeAudio(b64ToBuf(msg.audio_b64)); } catch (e) { decode = null; }
        if (decode) decode = decode.catch(function () { return msg.audio ? fetchDecode(msg.audio) : null; });
      } else if (msg.audio) decode = fetchDecode(msg.audio);
      else decode = Promise.resolve(null);
      return decode.then(function (buffer) {
        if (state.turn !== T || T.finished) return null;
        var dur = (buffer && buffer.duration && isFinite(buffer.duration)) ? buffer.duration : (Number(msg.duration) || 1);
        var ctx = ensureAudio();
        if (!ctx) return null;
        if (ctx.state === 'suspended') { showUnlock(); }
        var startAt = Math.max(ctx.currentTime + 0.08, T.cursor || 0);
        if (T.cursor && startAt > T.cursor + 0.12) {
          state.audioUnderruns = (state.audioUnderruns || 0) + 1;
        }
        T.cursor = startAt + dur;
        var engineStart = state.engine.now() + Math.max(0, startAt - ctx.currentTime);
        state.engine.addTimeline(msg.timeline || null, engineStart, dur);
        if (buffer) {
          var src = ctx.createBufferSource();
          src.buffer = buffer;
          src.connect(state.master || ctx.destination);
          T.sources.push(src);
          src.onended = function () {
            var i = T.sources.indexOf(src); if (i >= 0) T.sources.splice(i, 1);
            try { src.disconnect(); } catch (e) {}
            tryFinishTurn();
          };
          try { src.start(startAt); } catch (e) { try { src.start(0); } catch (e2) {} }
        }
        T.scheduled++;
        tryFinishTurn();
        return null;
      }).catch(function () {
        // Even without decodable audio, keep the visual timeline so the avatar does not freeze.
        var dur = Math.max(0.3, Number(msg.duration) || 1);
        state.engine.addTimeline(msg.timeline || null, state.engine.now() + 0.05, dur);
        T.scheduled++;
        tryFinishTurn();
        return null;
      });
    }).then(function () {
      T.pending = Math.max(0, (T.pending || 0) - 1);
      tryFinishTurn();
      return null;
    });
  }
  function fetchDecode(url) {
    return fetch(url, { credentials: 'same-origin', cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('http ' + r.status); return r.arrayBuffer(); })
      .then(decodeAudio).catch(function () { return null; });
  }
  function onTurnDone(msg) {
    var T = state.turn;
    if (!T || (msg.turn_id !== undefined && msg.turn_id !== null && T.id !== msg.turn_id)) {
      if (msg.turn_id !== undefined && msg.turn_id !== null) wsSend({ type: 'playback_done', turn_id: msg.turn_id });
      if (!T) engineStateSafe('IDLE');
      return;
    }
    T.done = true;
    T.expected = typeof msg.chunks === 'number' ? msg.chunks : T.received;
    tryFinishTurn();
  }
  function tryFinishTurn() {
    var T = state.turn;
    if (!T || T.finished) return;
    var ctx = state.audioCtx;
    var remaining = T.cursor - (ctx ? ctx.currentTime : 0);
    // When the server signalled turn_done and all decoded audio has finished playing,
    // the turn is complete even if a chunk/part counter differs (robust watchdog).
    var allAudioDone = T.done && T.pending === 0 && T.sources.length === 0 && remaining <= 0.04;
    if (allAudioDone || (T.done && T.expected != null && T.scheduled >= T.expected && remaining <= 0.04)) {
      finishTurn(T);
      return;
    }
    if (T.done && T.expected != null && T.scheduled >= T.expected && remaining > 0.04) {
      if (state.turnTimer) clearTimeout(state.turnTimer);
      state.turnTimer = setTimeout(tryFinishTurn, Math.min(220, Math.max(30, remaining * 1000)));
      return;
    }
    if (T.done && T.forceAt && Date.now() >= T.forceAt) { finishTurn(T); return; }
    if (T.done && !T.forceAt) T.forceAt = Date.now() + 2500;
    if (state.turnTimer) clearTimeout(state.turnTimer);
    state.turnTimer = setTimeout(tryFinishTurn, 350);
  }
  function finishTurn(T) {
    if (!T || T.finished || state.turn !== T) return;
    T.finished = true;
    T.active = false;
    if (state.turnTimer) { clearTimeout(state.turnTimer); state.turnTimer = 0; }
    wsSend({ type: 'playback_done', turn_id: T.id });
    state.turn = null;
    if (state.followUpUntil && nowSec() > state.followUpUntil) state.followUpUntil = nowSec() + 14;
    var reacted = !!(T.emotionChanged && state.engine && state.engine.emotion && state.engine.emotion !== 'neutral');
    state.engine.clearSpeech();
    if (reacted) {
      state.engine.setConversationState('REACTING', { duration: 1.8 });
    } else if (state.engine.state !== 'IDLE') {
      state.engine.setConversationState('IDLE', { force: true });
    }
    if (state.pendingCommand) flushPendingCommand();
  }
  function onInterrupted() {
    resetTurn();
    state.pendingCommand = '';
    if (state.engine) { state.engine.clearSpeech(); state.engine.setConversationState('IDLE', { force: true }); }
  }

  /* ---------------------------- Microphone / Wake VAD ---------------------------- */
  function syncMicDesired() {
    var want = !!(state.config && state.config.live !== false && state.config.mic_enabled !== false && state.unlocked && !state.livePaused);
    var has = !!state.micStream;
    if (want && !has) enableMic(true);
    else if (!want && has) enableMic(false);
  }
  function enableMic(on) {
    if (!on) {
      cancelRecording();
      if (state.micProcessor) { try { state.micProcessor.onaudioprocess = null; state.micProcessor.disconnect(); } catch (e) {} }
      if (state.micSource) { try { state.micSource.disconnect(); } catch (e) {} }
      if (state.micSink) { try { state.micSink.disconnect(); } catch (e) {} }
      if (state.micStream) { try { state.micStream.getTracks().forEach(function (t) { t.stop(); }); } catch (e) {} }
      state.micStream = null; state.micSource = null; state.micProcessor = null; state.micSink = null;
      state.micEnabled = false;
      sendClientContext();
      return Promise.resolve(false);
    }
    if (state.micStream) { state.micEnabled = true; return Promise.resolve(true); }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      state.micErr = 'Mikrofon nicht verfügbar'; toast('Mikrofon nicht verfügbar'); return Promise.resolve(false);
    }
    var ctx = ensureAudio();
    if (!ctx) return Promise.resolve(false);
    return navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } })
      .then(function (stream) {
        state.micStream = stream;
        state.micSource = ctx.createMediaStreamSource(stream);
        var proc = ctx.createScriptProcessor(4096, 1, 1);
        state.micProcessor = proc;
        state.micSink = ctx.createGain(); state.micSink.gain.value = 0;
        proc.onaudioprocess = onMicProcess;
        state.micSource.connect(proc);
        proc.connect(state.micSink);
        state.micSink.connect(ctx.destination);
        state.micEnabled = true;
        state.micErr = '';
        state.micNoise = 0.012;
        sendClientContext();
        sendWakeState(true, false, 'cylinder_mic_on');
        return true;
      }).catch(function (e) {
        state.micEnabled = false;
        state.micErr = String((e && e.name) || e || 'Mikrofon');
        toast('Mikrofon nicht erlaubt');
        return false;
      });
  }
  function downsampleInt16(input, inRate) {
    var ratio = inRate / 16000, outLen = Math.max(1, Math.floor(input.length / ratio));
    var out = new Int16Array(outLen);
    for (var i = 0; i < outLen; i++) {
      var a = Math.floor(i * ratio), b = Math.min(input.length, Math.floor((i + 1) * ratio)); if (b <= a) b = a + 1;
      var sum = 0; for (var j = a; j < b; j++) sum += input[j];
      var s = clamp(sum / (b - a), -1, 1);
      out[i] = s < 0 ? Math.round(s * 32768) : Math.round(s * 32767);
    }
    return out;
  }
  function int16ToB64(int16) {
    var bytes = new Uint8Array(int16.buffer, int16.byteOffset, int16.byteLength), chunks = [], step = 0x6000;
    for (var i = 0; i < bytes.length; i += step) chunks.push(String.fromCharCode.apply(null, bytes.subarray(i, Math.min(bytes.length, i + step))));
    return btoa(chunks.join(''));
  }
  function onMicProcess(ev) {
    var input = ev && ev.inputBuffer ? ev.inputBuffer.getChannelData(0) : null;
    if (!input || !input.length) return;
    var ctx = state.audioCtx;
    var now = nowSec();
    var sum = 0, cnt = 0;
    for (var i = 0; i < input.length; i += 8) { sum += input[i] * input[i]; cnt++; }
    var rms = Math.sqrt(sum / Math.max(1, cnt));
    state.micLevel = rms;
    if (!state.micEnabled || state.livePaused) return;
    // adaptive noise floor while nobody speaks
    if (state.recording && state.recording.speechStarted) { /* hold floor */ }
    else state.micNoise = state.micNoise * 0.985 + rms * 0.015;
    var threshold = Math.max(0.016, state.micNoise * 3.1);
    var speakingNow = rms > threshold;
    var assistantBusy = !!(state.turn && state.turn.active && !state.turn.finished) || (state.engine && state.engine.state === 'SPEAKING');
    // pre-roll rolling buffer only while not speaking playback
    if (!state.recording && !assistantBusy) {
      state.preRoll.push(new Float32Array(input));
      state.preRollSamples = (state.preRollSamples || 0) + input.length;
      var maxPre = Math.round((ctx ? ctx.sampleRate : 48000) * 0.75);
      while (state.preRoll.length > 1 && state.preRollSamples - state.preRoll[0].length >= maxPre) state.preRollSamples -= state.preRoll.shift().length;
    }
    if (state.recording) {
      var rec = state.recording;
      rec.chunks.push(new Float32Array(input)); rec.samples += input.length;
      if (speakingNow) { rec.lastVoiceAt = now; if (!rec.speechStarted) { rec.speechStarted = true; rec.speechAt = now; } }
      var dur = (now - rec.startedAt);
      var silence = rec.speechStarted ? (now - rec.lastVoiceAt) : (now - rec.startedAt);
      if (rec.kind === 'auto' || rec.kind === 'follow') {
        if (rec.speechStarted && silence > 0.62) { stopRecording(true); return; }
        if (!rec.speechStarted && dur > 2.2) { cancelRecording(); return; }
      } else if (rec.kind === 'ptt') {
        if (rec.speechStarted && silence > 0.70) { stopRecording(true); return; }
        if (!rec.speechStarted && dur > 8.0) { cancelRecording(); return; }
      }
      if (dur > 15.0) { stopRecording(true); return; }
      return;
    }
    // Echo-aware barge-in: while the assistant is thinking/speaking, own speaker output must
    // never be mistaken for a user interruption. Measure the actual output level and require
    // clearly louder, sustained speech (0.45 s) above the echo estimate.
    var outRms = 0;
    if (state.analyser && state.analyserBuf) {
      try {
        state.analyser.getFloatTimeDomainData(state.analyserBuf);
        var os = 0, oc = 0;
        for (var oi = 0; oi < state.analyserBuf.length; oi += 4) { os += state.analyserBuf[oi] * state.analyserBuf[oi]; oc++; }
        outRms = Math.sqrt(os / Math.max(1, oc));
      } catch (e) { outRms = 0; }
    }
    state.outputLevel = outRms;
    if (assistantBusy) {
      var bargeGate = Math.max(0.055, state.micNoise * 6.0, outRms * 0.55);
      var bargeNow = rms > bargeGate && (now - (state.speakingSince || 0) > 0.30);
      if (bargeNow) {
        if (!state.bargeOnsetAt) state.bargeOnsetAt = now;
        if (now - state.bargeOnsetAt >= 0.45) {
          state.bargeOnsetAt = 0;
          state.bargeInCount = (state.bargeInCount || 0) + 1;
          resetTurn();
          wsSend({ type: 'interrupt' });
          state.engine.clearSpeech();
          startRecording('auto');
          return;
        }
      } else {
        state.bargeOnsetAt = 0;
      }
      state.speechOnsetAt = 0;
      return;
    }
    state.bargeOnsetAt = 0;
    // Speech onset (follow-up / attentive reaction) while the assistant is not busy.
    if (speakingNow) {
      if (!state.speechOnsetAt) state.speechOnsetAt = now;
      var onsetDur = now - state.speechOnsetAt;
      if (onsetDur >= 0.22) {
        state.speechOnsetAt = 0;
        var inFollow = now < state.followUpUntil || state.serverState === 'idle';
        if (inFollow) {
          state.engine.triggerAttentive();
          startRecording('auto');
          return;
        }
      }
    } else {
      state.speechOnsetAt = 0;
    }
    // Wake word streaming to the server (only while idle & not recording).
    if (!assistantBusy && state.serverState === 'idle' && state.wsReady) {
      if (now - (state.wakePassiveSent || 0) > 4.0) {
        state.wakePassiveSent = now;
        sendWakeState(true, false, 'cylinder_passive');
      }
      if (now - (state.wakeLastSend || 0) >= 0.12) {
        state.wakeLastSend = now;
        var pcm = downsampleInt16(input, ctx ? ctx.sampleRate : 48000);
        wsSend({ type: 'wake_audio', pcm: int16ToB64(pcm) });
      }
    }
  }
  function startRecording(kind) {
    if (state.recording) return false;
    if (!state.micProcessor || !state.audioCtx) return false;
    if (state.audioCtx.state !== 'running') { try { state.audioCtx.resume(); } catch (e) {} }
    var pre = [];
    if (kind !== 'ptt' && state.preRoll && state.preRoll.length) pre = state.preRoll.slice();
    state.preRoll = []; state.preRollSamples = 0;
    var now = nowSec();
    state.recording = { kind: kind || 'auto', chunks: pre, samples: pre.reduce(function (a, c) { return a + c.length; }, 0),
      sampleRate: state.audioCtx.sampleRate || 48000, startedAt: now, lastVoiceAt: now, speechStarted: false, speechAt: 0 };
    state.engine.notifyInteraction();
    state.engine.triggerAttentive();
    if (kind === 'ptt') {
      state.engine.setConversationState('ATTENTIVE');
    } else {
      state.engine.setConversationState('ATTENTIVE');
    }
    if (state.recTimer) clearTimeout(state.recTimer);
    state.recTimer = setTimeout(function () {
      if (state.recording && state.engine && state.engine.state === 'ATTENTIVE') {
        state.engine.setConversationState('LISTENING');
      }
    }, 240);
    return true;
  }
  function cancelRecording() {
    state.recording = null;
    if (state.recTimer) { clearTimeout(state.recTimer); state.recTimer = 0; }
    if (state.engine && (state.engine.state === 'LISTENING' || state.engine.state === 'ATTENTIVE')) state.engine.setConversationState('IDLE', { force: true });
  }
  function buildWav(chunks, inRate) {
    var total = 0, i;
    for (i = 0; i < chunks.length; i++) total += chunks[i].length;
    var all = new Float32Array(total), off = 0;
    for (i = 0; i < chunks.length; i++) { all.set(chunks[i], off); off += chunks[i].length; }
    var ratio = inRate / 16000, outLen = Math.max(1, Math.floor(total / ratio));
    var pcm = new Int16Array(outLen);
    for (i = 0; i < outLen; i++) {
      var a = Math.floor(i * ratio), b = Math.min(total, Math.floor((i + 1) * ratio)); if (b <= a) b = a + 1;
      var sum = 0; for (var j = a; j < b; j++) sum += all[j];
      var s = clamp(sum / (b - a), -1, 1);
      pcm[i] = s < 0 ? Math.round(s * 32768) : Math.round(s * 32767);
    }
    var dataBytes = pcm.length * 2, ab = new ArrayBuffer(44 + dataBytes), dv = new DataView(ab);
    function wr(o, str) { for (var n = 0; n < str.length; n++) dv.setUint8(o + n, str.charCodeAt(n)); }
    wr(0, 'RIFF'); dv.setUint32(4, 36 + dataBytes, true); wr(8, 'WAVE'); wr(12, 'fmt ');
    dv.setUint32(16, 16, true); dv.setUint16(20, 1, true); dv.setUint16(22, 1, true);
    dv.setUint32(24, 16000, true); dv.setUint32(28, 32000, true); dv.setUint16(32, 2, true); dv.setUint16(34, 16, true);
    wr(36, 'data'); dv.setUint32(40, dataBytes, true);
    new Int16Array(ab, 44, pcm.length).set(pcm);
    return new Blob([ab], { type: 'audio/wav' });
  }
  function stopRecording(send) {
    var rec = state.recording;
    if (!rec) return;
    state.recording = null;
    if (state.recTimer) { clearTimeout(state.recTimer); state.recTimer = 0; }
    var dur = rec.samples / (rec.sampleRate || 48000);
    if (!send || dur < 0.25) {
      if (state.engine && state.engine.state !== 'SPEAKING') state.engine.setConversationState('IDLE', { force: true });
      return;
    }
    var blob;
    try { blob = buildWav(rec.chunks, rec.sampleRate || 48000); } catch (e) { blob = null; }
    if (!blob) { engineStateSafe('IDLE'); return; }
    state.engine.setConversationState('THINKING');
    var fd = new FormData();
    fd.append('audio', blob, 'audio.wav');
    fd.append('language', 'de');
    fetch('/api/transcribe', { method: 'POST', credentials: 'same-origin', headers: { 'Accept': 'application/json' }, body: fd })
      .then(function (r) { if (!r.ok) throw new Error('asr ' + r.status); return r.json(); })
      .then(function (j) {
        var text = String((j && j.text) || '').trim();
        if (!text) { if (state.engine && state.engine.state === 'THINKING') state.engine.setConversationState('IDLE', { force: true }); return; }
        state.followUpUntil = nowSec() + 16;
        sendUserText(text, 'voice');
      }).catch(function (e) {
        state.lastError = String(e && e.message || e);
        if (state.engine && state.engine.state === 'THINKING') state.engine.setConversationState('IDLE', { force: true });
      });
  }

  /* ---------------------------- Commands / control surface ---------------------------- */
  function onCommand(msg) {
    var action = String(msg.action || '');
    var cid = String(msg.commandId || '');
    var applied = true;
    state.commandLog.push({ action: action, commandId: cid, ts: Date.now() });
    if (state.commandLog.length > 30) state.commandLog.shift();
    try {
    switch (action) {
      case 'live':
        var live = msg.value === undefined ? !state.livePaused : !!msg.value;
        state.livePaused = !live;
        if (state.livePaused) {
          cancelRecording(); resetTurn();
          if (state.engine) state.engine.setConversationState('IDLE', { force: true });
        } else {
          if (state.engine) state.engine.notifyInteraction();
          maybeGreet();
        }
        syncMicDesired(); sendClientContext();
        break;
      case 'mic':
        var on = msg.value === undefined ? !state.micDesired : !!msg.value;
        state.micDesired = on;
        if (on) { tryUnlockAudio(); enableMic(true).then(function () { syncMicDesired(); }); }
        else enableMic(false);
        sendClientContext();
        break;
      case 'listen_once':
        tryUnlockAudio().then(function () {
          if (!state.micEnabled) { state.micDesired = true; return enableMic(true); }
          return true;
        }).then(function () {
          if (state.micProcessor) { startRecording('ptt'); }
        });
        break;
      case 'interrupt':
        resetTurn(); state.pendingCommand = '';
        wsSend({ type: 'interrupt' });
        if (state.engine) { state.engine.clearSpeech(); state.engine.setConversationState('IDLE', { force: true }); }
        break;
      case 'gesture':
        if (state.engine) { state.engine.notifyInteraction(); state.engine.playGesture(String(msg.name || msg.gesture || 'nod')); }
        break;
      case 'greet':
        state.greetingSent = false;
        state.engine.notifyInteraction();
        if (state.wsReady) { state.greetingSent = true; state.engine.sessionGreeting(); wsSend({ type: 'cylinder_greeting' }); }
        break;
      case 'spontaneous':
        if (state.wsReady && !state.turn) wsSend({ type: 'cylinder_spontaneous' });
        break;
      case 'emotion':
        if (state.engine) state.engine.setEmotion(msg.value || 'neutral');
        break;
      case 'calibrate':
        state.forceGuide = msg.value === undefined ? !state.forceGuide : !!msg.value;
        if (state.config) updateCalibrationGuide(state.config.calibration || {});
        break;
      case 'fullscreen':
        requestFullscreen();
        break;
      case 'reload':
        location.reload();
        break;
      case 'say':
        if (msg.text) sendUserText(String(msg.text), 'text');
        break;
      case 'sync':
        loadConfig();
        sendClientContext();
        break;
      case 'manual_play':
        if (state.engine) applied = state.engine.manualPlay({ entries: msg.entries, index: msg.index, loopAll: msg.loopAll, loopClip: msg.loopClip, clip: msg.clip, activity: msg.activity, name: msg.name }) !== false;
        else applied = false;
        break;
      case 'manual_set_queue':
        if (state.engine) applied = state.engine.manualSetQueue({ entries: msg.entries, index: msg.index, loopAll: msg.loopAll, loopClip: msg.loopClip }) !== false;
        else applied = false;
        break;
      case 'manual_pause': applied = !!(state.engine && state.engine.manualPause() !== false); break;
      case 'manual_resume': applied = !!(state.engine && state.engine.manualResume() !== false); break;
      case 'manual_stop': applied = !!(state.engine && state.engine.manualStop() !== false); break;
      case 'manual_next': applied = !!(state.engine && state.engine.manualNext() !== false); break;
      case 'manual_prev': applied = !!(state.engine && state.engine.manualPrev() !== false); break;
      case 'manual_auto': applied = !!(state.engine && state.engine.manualAuto() !== false); break;
      case 'manual_loop': if (state.engine) applied = state.engine.manualSetLoop({ loopAll: msg.loopAll, loopClip: msg.loopClip }) !== false; else applied = false; break;
      default: break;
    }
    } catch (e) { applied = false; state.lastError = String((e && e.message) || e); }
    if (cid) {
      state.lastAck = { id: cid, action: action, ok: !!applied, ts: Date.now() };
    }
    sendHeartbeat();
  }
  function requestFullscreen() {
    var el = document.documentElement;
    if (!document.fullscreenElement && el.requestFullscreen) {
      el.requestFullscreen().catch(function () {});
    }
  }

  /* ---------------------------- Heartbeat / status ---------------------------- */
  function sendHeartbeat() {
    if (!state.engine) return;
    var m = state.engine.getMetrics();
    var payload = {
      connected: !!state.wsReady, hidden: !!document.hidden,
      clientId: state.clientId, sessionStart: state.sessionStart,
      build: (document.querySelector('meta[name="mateo-build"]') || {}).content || '',
      lastAckId: state.lastAck ? state.lastAck.id : '', lastAckAction: state.lastAck ? state.lastAck.action : '',
      lastAckOk: state.lastAck ? !!state.lastAck.ok : null, lastAckTs: state.lastAck ? state.lastAck.ts : 0,
      mode: m.mode || (m.manual && m.manual.mode) || 'live',
      state: m.state, emotion: m.emotion, avatar: m.avatar, outfit: m.outfit,
      privateMode: !!(state.config && state.config.private_mode), baseClip: m.baseClip, overrideClip: m.overrideClip,
      fps: m.fps, frameMsAvg: m.frameMsAvg, frameMsP95: m.frameMsP95, clips: m.clips,
      footY: m.footY, rootDrift: m.rootDrift, feetGrounded: m.feetGrounded, motionPerSec: m.motionPerSec,
      blinkCount: m.blinkCount || 0, gestureCount: m.gestureCount || 0, rendered: m.rendered || 0,
      micEnabled: !!state.micEnabled, livePaused: !!state.livePaused, speaking: m.speechActive,
      mouthState: m.mouthState || null, jawAngleDeg: m.jawAngleDeg || 0, lipClosure: m.lipClosure || 0,
      speechMouthActive: !!m.speechMouthActive,
      activityLevel: m.activityLevel || '', activityId: m.activityId || '', activityGroup: m.activityGroup || '',
      activityPhase: m.activityPhase || 0, activityScheduled: !!m.activityScheduled,
      posture: m.posture || 'standing', groundContact: m.groundContact || '',
      stageX: m.stageX || 0, stageZ: m.stageZ || 0, stageYawDeg: m.stageYawDeg || 0,
      contactActive: !!m.contactActive, contactKind: m.contactKind || '', contactWeight: m.contactWeight || 0,
      contactPenetration: m.contactPenetration, privateBlocked: m.privateBlocked || 0,
      manual: m.manual || null, manualActive: !!(m.manual && m.manual.active), manualPlaying: !!(m.manual && m.manual.playing),
      manualPaused: !!(m.manual && m.manual.paused), manualClip: (m.manual && m.manual.currentClip) || '',
      manualLabel: (m.manual && m.manual.currentLabel) || '', manualIndex: (m.manual && m.manual.index) || 0,
      manualCount: (m.manual && m.manual.count) || 0, manualLoopAll: !!(m.manual && m.manual.loopAll),
      manualLoopClip: !!(m.manual && m.manual.loopClip), manualPending: !!(m.manual && m.manual.pending),
      manualStopped: !!(m.manual && m.manual.stopped), manualProgress: (m.manual && m.manual.progress) || 0,
      manualElapsed: (m.manual && m.manual.elapsed) || 0, manualDuration: (m.manual && m.manual.duration) || 0,
      manualError: (m.manual && m.manual.error) || '',
      manualPauseOnSpeech: !!(m.manual && m.manual.pauseOnSpeech),
      manualPausedByConv: !!(m.manual && m.manual.pausedByConv),
      manualPauseTrigger: (m.manual && m.manual.lastPauseTrigger) || '',
      manualPauseCount: (m.manual && m.manual.pauseCount) || 0,
      contactClothVisible: !!m.contactClothVisible, contactClothGap: m.contactClothGap,
      contactClothPenetration: m.contactClothPenetration,
      contactKnuckleGap: m.contactKnuckleGap, contactEyeClearance: m.contactEyeClearance,
      contactEyesFree: !!m.contactEyesFree, contactWipeVariant: m.contactWipeVariant,
      bargeInCount: state.bargeInCount || 0, audioUnderruns: state.audioUnderruns || 0,
      outputLevel: Math.round((state.outputLevel || 0) * 1000) / 1000,
      modelReady: !!m.modelReady, modelLoading: !!m.modelLoading, animationsReady: !!m.animationsReady,
      lastError: state.lastError || '', width: state.engine._cssW || 0, height: state.engine._cssH || 0,
      viewport: [window.innerWidth, window.innerHeight], userAgent: navigator.userAgent.slice(0, 120)
    };
    var body = JSON.stringify(payload);
    try {
      // v88/v89: normal same-origin fetch (no keepalive quota/poisoning issues in Chromium);
      // heartbeat response carries server-authoritative desired_mode for reconnect/reload.
      fetch('/api/cylinder/heartbeat', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: body })
        .then(function (r) { if (!r.ok) throw new Error('hb'); return r.json(); })
        .then(function (j) { if (j && j.desired_mode) applyDesiredMode(j.desired_mode, j.desired_mode_revision); })
        .catch(function () { try { if (navigator.sendBeacon) navigator.sendBeacon('/api/cylinder/heartbeat', new Blob([body], { type: 'application/json' })); } catch (e2) {} });
    } catch (e) {
      try { if (navigator.sendBeacon) navigator.sendBeacon('/api/cylinder/heartbeat', new Blob([body], { type: 'application/json' })); } catch (e2) {}
    }
  }

  /* ---------------------------- Boot ---------------------------- */
  function init() {
    els.canvas = $('cylinderCanvas');
    els.stage = $('cylinderStage');
    els.guide = $('calibrationGuide');
    els.safe = $('calibrationSafe');
    els.captions = $('captions');
    els.unlock = $('audioUnlock');
    els.unlockBtn = $('audioUnlockBtn');
    els.toast = $('cylinderToast');
    els.sr = $('srStatus');
    if (OPT_CAPTIONS && els.captions) els.captions.hidden = true;
    initEngine();
    window.__cylinder = { state: state, engine: state.engine, send: wsSend, loadConfig: loadConfig };
    if (els.unlockBtn) els.unlockBtn.addEventListener('click', function () {
      // iOS Safari requires AudioContext.resume() and getUserMedia() inside the user gesture.
      tryUnlockAudio();
      if (state.config && state.config.mic_enabled !== false && !state.livePaused) {
        enableMic(true).then(function () { syncMicDesired(); });
      }
    });
    tryUnlockAudio();
    loadConfig().then(function (j) {
      if (!j) { state.engine.setConfig({ avatar: 'mateo_busch', outfit: 'alltag' }); }
    });
    connectWs();
    state.configTimer = setInterval(function () { loadConfig(); }, 1500);
    state.heartbeatTimer = setInterval(function () { sendHeartbeat(); }, 1000);
    function resumeConnection() {
      if (state.audioCtx && state.audioCtx.state === 'suspended' && state.unlocked) { try { state.audioCtx.resume(); } catch (e) {} }
      if (!state.wsReady) {
        if (state.wsTimer) { clearTimeout(state.wsTimer); state.wsTimer = 0; }
        state.wsRetry = 0;
        connectWs();
      }
      loadConfig();
      sendHeartbeat();
    }
    document.addEventListener('visibilitychange', function () {
      if (!document.hidden) resumeConnection();
      else sendHeartbeat();
    });
    window.addEventListener('focus', resumeConnection);
    window.addEventListener('pageshow', resumeConnection);
    window.addEventListener('error', function (e) { state.lastError = String((e && e.message) || e); });
    try {
      if ('serviceWorker' in navigator) navigator.serviceWorker.addEventListener('message', function (ev) {
        if (!ev.data || ev.data.type !== 'sw-activated') return;
        var cur = (document.querySelector('meta[name="mateo-build"]') || {}).content || '';
        if (!ev.data.version || !cur || ev.data.version === cur) return;
        state.updatePending = true;
      });
    } catch (e) {}
    window.__v88MaybeReload = function () {
      if (!state.updatePending) return false;
      var m = state.engine && state.engine.getMetrics ? state.engine.getMetrics() : null;
      var manual = m && m.manual;
      if (state.turn || state.engine && (state.engine.speaking || state.engine.state === 'SPEAKING' || state.engine.state === 'THINKING' || state.engine.state === 'LISTENING')) return false;
      if (manual && (manual.active || manual.pending)) return false;
      state.updatePending = false;
      try { location.reload(); } catch (e) {}
      return true;
    };
    setInterval(function () { try { window.__v88MaybeReload(); } catch (e) {} }, 4000);
    // Network switch / reconnect: re-open the WSS session and resync settings immediately.
    window.addEventListener('online', resumeConnection);
    window.addEventListener('offline', function () { sendHeartbeat(); });
    sendHeartbeat();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
