/* ==========================================================================
   VISIBLE AI · Admin-Oberfläche (Vanilla JS, ES2017, keine Abhängigkeiten)
   ========================================================================== */
(function () {
  'use strict';

  var TOKEN_KEY = 'visible_admin_token';
  var PROFILE_KEY = 'visible_admin_profile';
  var AVATAR_PRIMARY = '/static/avatar/mateo.jpg';
  var AVATAR_FALLBACK = '/static/avatar/mateo.jpg';
  var WAKE_DEFAULT_WORDS = ['Mateo', 'Hey Mateo', 'Hola Mateo'];
  var WAKE_HINT_DEFAULT = 'Kommagetrennt eingeben, z. B. „Mateo, Hey Mateo, Hola Mateo“. Leere Einträge und Duplikate werden ignoriert, maximal 12 Wörter.';

  var VIEW_TITLES = {
    overview: 'Übersicht',
    character: 'Charakter & Stimme',
    emotions: 'Emotionen & Spanisch',
    wake: 'Wake Word',
    memory: 'Gedächtnis',
    conversations: 'Gespräche',
    models: 'KI-Modelle',
    home: 'Home Assistant',
    devices: 'Geräte & Sicherheit',
    studio: 'Teststudio',
    logs: 'Protokolle'
  };

  var DEFAULT_PROFILES = [
    { id: 'marco', name: 'Marco', spanish_level: 'A2' },
    { id: 'niels', name: 'Niels', spanish_level: 'A1' }
  ];

  var EMOTIONS = [
    { id: 'sweet', label: 'Liebevoll', emoji: '💛', desc: 'Warm, liebevoll und aufmerksam – authentisch statt kitschig.' },
    { id: 'sassy', label: 'Frech', emoji: '😏', desc: 'Neckisch, schlagfertig und widerwortfähig – mit Augenzwinkern, nie verletzend.' },
    { id: 'playful', label: 'Verspielt', emoji: '😊', desc: 'Leicht, humorvoll und ein bisschen frech.' },
    { id: 'calm', label: 'Ruhig', emoji: '🌿', desc: 'Entspannt, gelassen und angenehm unaufgeregt.' },
    { id: 'intellectual', label: 'Tiefgründig', emoji: '🧠', desc: 'Nachdenklich, klug und mit eigener Meinung – darf widersprechen.' },
    { id: 'curious', label: 'Neugierig', emoji: '👀', desc: 'Aufmerksam, interessiert und stellt gern eine gute Frage.' },
    { id: 'sleepy', label: 'Verschlafen', emoji: '🌙', desc: 'Müde, sanft und in kurzen Sätzen.' },
    { id: 'excited', label: 'Begeistert', emoji: '✨', desc: 'Lebendig, voller Energie und echter Freude.' },
    { id: 'concerned', label: 'Anteilnehmend', emoji: '🤍', desc: 'Einfühlsam, ernst und einfach da, wenn es zählt.' }
  ];

  var STATUS_META = {
    'new': { label: 'Neu', badge: 'neutral' },
    learning: { label: 'Lernen', badge: 'amber' },
    review: { label: 'Wiederholen', badge: 'info' },
    mastered: { label: 'Gefestigt', badge: 'ok' }
  };

  var MODE_LABELS = { auto: 'Automatisch', client: 'Client', server: 'Server' };
  var STATE_LABELS = { idle: 'Bereit', thinking: 'Denkt nach', speaking: 'Spricht', listening: 'Hört zu', error: 'Fehler' };
  var PROFILE_NOTE_SUFFIX = ' – strikt getrennte Erinnerungen und Gespräche.';

  /* ------------------------------------------------------------------------
     Zustand
     ------------------------------------------------------------------------ */
  var state = {
    token: null,
    authEpoch: 0,
    profile: 'marco',
    profiles: DEFAULT_PROFILES.slice(),
    profileEpoch: 0,
    view: 'overview',
    overview: null,
    overviewLoading: false,
    overviewPromise: null,
    lastOverviewPoll: 0,
    serverOk: true,
    tickTimer: null,

    config: null,
    configLoaded: false,
    configPromise: null,
    charDirty: false,
    assistantDirty: false,
    profileDirty: false,
    modelsDirty: false,
    wakeDirty: false,
    haDirty: false,
    spanishSettingsDirty: false,

    live: { ws: null, status: 'off', reconnectTimer: null, attempts: 0, manualClose: false },
    liveFeed: [],
    feedSeeded: false,

    memory: { items: [], total: 0, query: '', loaded: false, loading: false, req: 0, loadTimer: null },

    conversations: { items: [], loaded: false, loading: false, activeId: null, messages: [], messagesLoading: false, epoch: 0 },

    spanish: { data: null, loaded: false, loading: false, query: '', filter: 'all' },

    emotion: { data: null, loaded: false, loading: false, saving: false, epoch: 0, saveTimer: null, saveChain: Promise.resolve() },

    models: { available: [], groqModels: [], clearLlmKey: false, clearVisionKey: false, clearSmartKey: false, groqStatus: null, groqStatusAt: 0 },

    home: { entities: [], error: null, loaded: false, loading: false, clearToken: false },

    logs: { items: [], loaded: false, loading: false, query: '', kind: '', auto: true, lastAt: 0, req: 0, debounce: null },

    studio: {
      ws: null, status: 'off', reconnectTimer: null, attempts: 0, manualClose: true, gen: 0,
      messages: [], state: 'idle', mode: '', ready: null, lesson: null, lessonPending: false,
      wakeInfo: null, queue: [], playing: false, audio: null, audioBlocked: false, currentChunk: null,
      turnDonePending: null, playbackDoneTurn: null, chunkSeen: {}, streamTurnId: null, lastError: null, historySeeded: false
    },

    modal: null,
    loginBusy: false
  };

  /* ------------------------------------------------------------------------
     DOM- & Formatierungs-Helfer
     ------------------------------------------------------------------------ */
  function byId(id) { return document.getElementById(id); }
  function $(sel, root) { return (root || document).querySelector(sel); }
  function $$(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }

  function clearNode(node) {
    if (!node) return;
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function appendChildren(parent, children) {
    for (var i = 0; i < children.length; i++) {
      var child = children[i];
      if (child === null || child === undefined || child === false) continue;
      if (Array.isArray(child)) {
        appendChildren(parent, child);
      } else if (child instanceof Node) {
        parent.appendChild(child);
      } else {
        parent.appendChild(document.createTextNode(String(child)));
      }
    }
  }

  function h(tag, attrs) {
    var el = document.createElement(tag);
    if (attrs) {
      var keys = Object.keys(attrs);
      for (var i = 0; i < keys.length; i++) {
        var k = keys[i];
        var v = attrs[k];
        if (v === null || v === undefined || v === false) continue;
        if (k === 'class') el.className = v;
        else if (k === 'text') el.textContent = v;
        else if (/^on[a-z]+$/i.test(k) && typeof v === 'function') el.addEventListener(k.slice(2).toLowerCase(), v);
        else if (k === 'dataset') {
          var dk = Object.keys(v);
          for (var j = 0; j < dk.length; j++) el.dataset[dk[j]] = v[dk[j]];
        } else if (k === 'checked' || k === 'disabled' || k === 'selected' || k === 'value' || k === 'readOnly') {
          el[k] = v;
        } else if (v === true) {
          el.setAttribute(k, '');
        } else {
          el.setAttribute(k, String(v));
        }
      }
    }
    if (arguments.length > 2) {
      appendChildren(el, Array.prototype.slice.call(arguments, 2));
    }
    return el;
  }

  function setText(nodeOrId, text) {
    var el = typeof nodeOrId === 'string' ? byId(nodeOrId) : nodeOrId;
    if (el) el.textContent = text === null || text === undefined ? '' : String(text);
  }

  function val(id) {
    var el = byId(id);
    return el ? String(el.value === null || el.value === undefined ? '' : el.value) : '';
  }
  function checked(id) { var el = byId(id); return !!(el && el.checked); }
  function num(v, fallback) { var n = parseFloat(v); return isFinite(n) ? n : fallback; }

  function formatDecimal(n, digits) {
    var x = Number(n);
    if (!isFinite(x)) return '–';
    return x.toFixed(digits).replace('.', ',');
  }

  function parseDate(value, assumeUtc) {
    if (value === null || value === undefined || value === '') return null;
    if (value instanceof Date) return isNaN(value.getTime()) ? null : value;
    if (typeof value === 'number') return new Date(value < 1e12 ? value * 1000 : value);
    var s = String(value).trim();
    if (/^\d+(\.\d+)?$/.test(s)) {
      var n = Number(s);
      return new Date(n < 1e12 ? n * 1000 : n);
    }
    var hasZone = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(s);
    var candidate = s.replace(' ', 'T');
    if (assumeUtc && !hasZone) candidate += 'Z';
    var d = new Date(candidate);
    if (isNaN(d.getTime())) d = new Date(s);
    return isNaN(d.getTime()) ? null : d;
  }

  function pad2(n) { return n < 10 ? '0' + n : String(n); }

  function formatDateTime(value) {
    var d = parseDate(value, false);
    if (!d) return '–';
    return pad2(d.getDate()) + '.' + pad2(d.getMonth() + 1) + '.' + d.getFullYear() + ', ' + pad2(d.getHours()) + ':' + pad2(d.getMinutes());
  }

  function formatDate(value, assumeUtc) {
    var d = parseDate(value, !!assumeUtc);
    if (!d) return '–';
    return pad2(d.getDate()) + '.' + pad2(d.getMonth() + 1) + '.' + d.getFullYear();
  }

  function formatTime(value) {
    var d = parseDate(value, false);
    if (!d) return '–';
    return pad2(d.getHours()) + ':' + pad2(d.getMinutes());
  }

  function formatClock(date) {
    var d = date instanceof Date ? date : new Date();
    return pad2(d.getHours()) + ':' + pad2(d.getMinutes()) + ':' + pad2(d.getSeconds());
  }

  function formatRelative(value) {
    var d = parseDate(value, false);
    if (!d) return '–';
    var diff = (Date.now() - d.getTime()) / 1000;
    if (diff < 0) return formatDateTime(value);
    if (diff < 45) return 'gerade eben';
    if (diff < 90) return 'vor 1 Min.';
    if (diff < 3600) return 'vor ' + Math.floor(diff / 60) + ' Min.';
    if (diff < 86400) return 'vor ' + Math.floor(diff / 3600) + ' Std.';
    if (diff < 172800) return 'gestern';
    if (diff < 604800) return 'vor ' + Math.floor(diff / 86400) + ' Tagen';
    return formatDate(value);
  }

  function formatFuture(value, assumeUtc) {
    var d = parseDate(value, !!assumeUtc);
    if (!d) return '–';
    var diff = (d.getTime() - Date.now()) / 1000;
    if (diff <= 0) return 'jetzt fällig';
    if (diff < 90) return 'in weniger als 2 Min.';
    if (diff < 3600) return 'in ' + Math.round(diff / 60) + ' Min.';
    if (diff < 86400) return 'in ' + Math.round(diff / 3600) + ' Std.';
    if (diff < 172800) return 'morgen';
    if (diff < 604800) return 'in ' + Math.round(diff / 86400) + ' Tagen';
    return 'am ' + formatDate(value, assumeUtc);
  }

  function formatUptime(seconds) {
    var s = Number(seconds);
    if (!isFinite(s) || s < 0) return '–';
    s = Math.floor(s);
    var d = Math.floor(s / 86400);
    var h = Math.floor((s % 86400) / 3600);
    var m = Math.floor((s % 3600) / 60);
    var sec = s % 60;
    if (d > 0) return d + ' T ' + h + ' Std.';
    if (h > 0) return h + ' Std. ' + m + ' Min.';
    if (m > 0) return m + ' Min. ' + sec + ' Sek.';
    return sec + ' Sek.';
  }

  function formatMs(ms) {
    var n = Number(ms);
    if (!isFinite(n) || n < 0) return '–';
    if (n >= 1000) return formatDecimal(n / 1000, 2) + ' s';
    return Math.round(n) + ' ms';
  }

  function formatSeconds(sec) {
    var n = Number(sec);
    if (!isFinite(n) || n < 0) return '–';
    return formatDecimal(n, 2) + ' s';
  }

  function formatCountdown(expiresAt) {
    var exp = Number(expiresAt);
    if (!isFinite(exp)) return 'Abgelaufen';
    var left = Math.ceil(exp - Date.now() / 1000);
    if (left <= 0) return 'Abgelaufen';
    var m = Math.floor(left / 60);
    var s = left % 60;
    if (m >= 60) {
      var hh = Math.floor(m / 60);
      return hh + ' Std. ' + pad2(m % 60) + ' Min.';
    }
    return pad2(m) + ':' + pad2(s);
  }

  function countdownLabel(expiresAt) {
    var s = formatCountdown(expiresAt);
    return s === 'Abgelaufen' ? s : 'Gültig noch ' + s;
  }

  function clamp(n, min, max) { return Math.max(min, Math.min(max, n)); }
  function capitalize(s) { s = String(s || ''); return s ? s.charAt(0).toUpperCase() + s.slice(1) : ''; }
  function humanizeKind(kind) { return capitalize(String(kind || 'ereignis').replace(/_/g, ' ')); }

  function slugify(text) {
    var s = String(text || 'gespraech').toLowerCase();
    try { s = s.normalize('NFD').replace(/[\u0300-\u036f]/g, ''); } catch (e) {}
    s = s.replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
    return s.slice(0, 48) || 'gespraech';
  }

  function dateStamp() {
    var d = new Date();
    return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate());
  }

  function extractError(data, status, fallback) {
    if (data && typeof data === 'object') {
      var d = data.detail !== undefined ? data.detail : (data.error !== undefined ? data.error : data.message);
      if (typeof d === 'string' && d.trim()) return d;
      if (Array.isArray(d) && d.length) {
        return d.map(function (x) {
          if (typeof x === 'string') return x;
          if (x && x.msg) return (x.loc ? x.loc.join('.') + ': ' : '') + x.msg;
          return JSON.stringify(x);
        }).join('; ');
      }
      if (d && typeof d === 'object') return JSON.stringify(d);
    }
    if (typeof data === 'string' && data.trim() && data.length < 300) return data.trim();
    return fallback || ('Anfrage fehlgeschlagen (HTTP ' + status + ').');
  }

  function errMessage(err) {
    if (!err) return 'Unbekannter Fehler.';
    if (typeof err === 'string') return err;
    return err.message || 'Unbekannter Fehler.';
  }

  function setBusy(target, on) {
    var list = target instanceof NodeList || Array.isArray(target) ? Array.prototype.slice.call(target) : [target];
    for (var i = 0; i < list.length; i++) {
      var el = list[i];
      if (!el) continue;
      if (on) el.classList.add('is-busy'); else el.classList.remove('is-busy');
      el.disabled = !!on;
      el.setAttribute('aria-busy', on ? 'true' : 'false');
    }
  }

  function setAttrDisabled(el, disabled) {
    if (!el) return;
    el.disabled = !!disabled;
  }

  function copyText(text, okMessage) {
    var value = String(text || '');
    function fallbackCopy() {
      var ta = h('textarea', { class: 'sr-only', readonly: true });
      ta.value = value;
      document.body.appendChild(ta);
      ta.select();
      var ok = false;
      try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
      document.body.removeChild(ta);
      return ok;
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(value).then(function () { toast(okMessage || 'In die Zwischenablage kopiert.', 'ok'); }, function () {
        if (fallbackCopy()) toast(okMessage || 'In die Zwischenablage kopiert.', 'ok');
        else toast('Kopieren war nicht möglich. Bitte markiere den Text manuell.', 'err');
      });
    } else if (fallbackCopy()) {
      toast(okMessage || 'In die Zwischenablage kopiert.', 'ok');
    } else {
      toast('Kopieren war nicht möglich. Bitte markiere den Text manuell.', 'err');
    }
  }

  function downloadBlob(blob, filename) {
    var url = URL.createObjectURL(blob);
    var a = h('a', { href: url, download: filename });
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () { try { URL.revokeObjectURL(url); } catch (e) {} }, 1500);
  }

  function downloadText(text, filename, mime) {
    downloadBlob(new Blob([text], { type: mime || 'text/plain;charset=utf-8' }), filename);
  }

  function downloadJson(data, filename) {
    downloadText(JSON.stringify(data, null, 2), filename, 'application/json;charset=utf-8');
  }

  function bindAvatar(img, fallbackEl, primary, fallbackSrc, initial) {
    if (!img) return;
    var letter = (initial || 'M').trim().charAt(0).toUpperCase() || 'M';
    if (fallbackEl) fallbackEl.textContent = letter;
    img.classList.remove('hidden');
    if (fallbackEl) fallbackEl.classList.remove('visible');
    if (typeof img.__avatarCleanup === 'function') img.__avatarCleanup();
    var triedFallback = false;
    function onError() {
      if (!triedFallback && fallbackSrc && img.getAttribute('src') !== fallbackSrc) {
        triedFallback = true;
        img.src = fallbackSrc;
        return;
      }
      cleanup();
      img.classList.add('hidden');
      if (fallbackEl) fallbackEl.classList.add('visible');
    }
    function onLoad() {
      cleanup();
      img.classList.remove('hidden');
      if (fallbackEl) fallbackEl.classList.remove('visible');
    }
    function cleanup() {
      img.removeEventListener('error', onError);
      img.removeEventListener('load', onLoad);
      img.__avatarCleanup = null;
    }
    img.__avatarCleanup = cleanup;
    img.addEventListener('error', onError);
    img.addEventListener('load', onLoad);
    if (primary) {
      img.src = primary;
    } else {
      onError();
    }
  }

  async function parseResponse(res) {
    var text = await res.text();
    if (!text) return null;
    try { return JSON.parse(text); } catch (e) { return text; }
  }

  /* ------------------------------------------------------------------------
     API, Authentifizierung & Profile
     ------------------------------------------------------------------------ */
  function loadStoredProfile() {
    var p = '';
    try { p = localStorage.getItem(PROFILE_KEY) || ''; } catch (e) { p = ''; }
    return p || 'marco';
  }

  function saveStoredProfile(id) {
    try { localStorage.setItem(PROFILE_KEY, id); } catch (e) {}
  }

  function readStoredToken() {
    try { return localStorage.getItem(TOKEN_KEY) || ''; } catch (e) { return ''; }
  }

  function saveStoredToken(token) {
    try { localStorage.setItem(TOKEN_KEY, token); } catch (e) {}
  }

  function clearStoredToken() {
    try { localStorage.removeItem(TOKEN_KEY); } catch (e) {}
  }

  function readHashToken() {
    var raw = String(location.hash || '').replace(/^#/, '');
    if (!raw) return '';
    try {
      var params = new URLSearchParams(raw);
      return String(params.get('t') || '').trim();
    } catch (e) {
      var m = raw.match(/(?:^|&)t=([^&]+)/);
      return m ? decodeURIComponent(m[1]).trim() : '';
    }
  }

  function stripHashFromUrl() {
    try {
      if (location.hash) history.replaceState(null, '', location.pathname + location.search);
    } catch (e) {
      try { location.hash = ''; } catch (e2) {}
    }
  }

  function addProfileParam(url, profileId) {
    if (/[?&]profile=/.test(url)) return url;
    var sep = url.indexOf('?') === -1 ? '?' : '&';
    return url + sep + 'profile=' + encodeURIComponent(profileId || state.profile);
  }

  async function api(path, options) {
    options = options || {};
    var token = options.token !== undefined ? options.token : state.token;
    var headers = {};
    if (token) headers.Authorization = 'Bearer ' + token;
    var fetchOpts = { method: options.method || 'GET', headers: headers, cache: 'no-store' };
    if (options.body !== undefined && options.body !== null) {
      if (typeof FormData !== 'undefined' && options.body instanceof FormData) {
        fetchOpts.body = options.body;
      } else if (typeof options.body === 'string') {
        fetchOpts.body = options.body;
        headers['Content-Type'] = 'application/json';
      } else {
        fetchOpts.body = JSON.stringify(options.body);
        headers['Content-Type'] = 'application/json';
      }
    }
    var url = options.profile === false ? path : addProfileParam(path, options.profile);
    var res;
    try {
      res = await fetch(url, fetchOpts);
    } catch (e) {
      var netErr = new Error('Server nicht erreichbar. Läuft VISIBLE AI?');
      netErr.network = true;
      throw netErr;
    }
    var data = await parseResponse(res);
    if (res.status === 401 || res.status === 403) {
      if (!options.suppressAuth) handleUnauthorized();
      var authErr = new Error(res.status === 403 ? 'Zugriff verweigert.' : 'Anmeldung erforderlich.');
      authErr.status = res.status;
      authErr.data = data;
      throw authErr;
    }
    if (!res.ok) {
      var apiErr = new Error(extractError(data, res.status, options.fallbackError));
      apiErr.status = res.status;
      apiErr.data = data;
      throw apiErr;
    }
    return data;
  }

  function normalizeProfileList(list) {
    var out = [];
    if (Array.isArray(list)) {
      for (var i = 0; i < list.length; i++) {
        var p = list[i];
        if (!p || typeof p !== 'object' || !p.id) continue;
        var id = String(p.id);
        var fallback = id.charAt(0).toUpperCase() + id.slice(1);
        out.push({
          id: id,
          name: String(p.name || fallback),
          spanish_level: String(p.spanish_level || 'A2')
        });
      }
    }
    if (!out.length) {
      out = DEFAULT_PROFILES.map(function (p) { return { id: p.id, name: p.name, spanish_level: p.spanish_level }; });
    }
    return out;
  }

  function getProfileName(id) {
    var pid = id || state.profile;
    for (var i = 0; i < state.profiles.length; i++) if (state.profiles[i].id === pid) return state.profiles[i].name;
    for (var j = 0; j < DEFAULT_PROFILES.length; j++) if (DEFAULT_PROFILES[j].id === pid) return DEFAULT_PROFILES[j].name;
    return capitalize(pid);
  }

  function applyProfiles(list, keepLevels) {
    var normalized = normalizeProfileList(list);
    if (keepLevels) {
      var prev = {};
      for (var k = 0; k < state.profiles.length; k++) prev[state.profiles[k].id] = state.profiles[k];
      for (var m = 0; m < normalized.length; m++) {
        if (prev[normalized[m].id] && prev[normalized[m].id].spanish_level) normalized[m].spanish_level = prev[normalized[m].id].spanish_level;
      }
    }
    state.profiles = normalized;
    var exists = false;
    for (var i = 0; i < normalized.length; i++) if (normalized[i].id === state.profile) exists = true;
    if (!exists) {
      state.profile = normalized[0].id;
      saveStoredProfile(state.profile);
    }
    renderProfileSwitchers();
    updateProfileNotes();
  }

  function renderProfileSwitchers() {
    var wrap = byId('profile-switcher');
    if (wrap) {
      clearNode(wrap);
      state.profiles.forEach(function (p) {
        var btn = h('button', {
          type: 'button',
          class: 'profile-btn' + (p.id === state.profile ? ' active' : ''),
          'data-profile': p.id,
          'aria-pressed': p.id === state.profile ? 'true' : 'false',
          title: 'Profil ' + p.name
        }, p.name);
        wrap.appendChild(btn);
      });
    }
    var sel = byId('profile-select-mobile');
    if (sel) {
      clearNode(sel);
      state.profiles.forEach(function (p) {
        sel.appendChild(h('option', { value: p.id, selected: p.id === state.profile }, p.name));
      });
      sel.value = state.profile;
    }
  }

  function updateProfileNotes() {
    var name = getProfileName(state.profile);
    $$('.js-profile-note').forEach(function (el) {
      el.textContent = 'Profil: ' + name + PROFILE_NOTE_SUFFIX;
    });
  }

  async function refreshProfileData() {
    var epoch = state.profileEpoch;
    await refreshOverview(true);
    if (epoch !== state.profileEpoch) return;
    try {
      await loadConfig(true);
    } catch (e) {}
    if (epoch !== state.profileEpoch) return;
    if (state.view === 'memory') {
      renderMemoryView();
      loadMemories(false);
    } else {
      try { await loadMemories(true); } catch (e2) {}
    }
    if (epoch !== state.profileEpoch) return;
    if (state.view === 'conversations') {
      renderConversationsView();
      loadConversations(false);
    } else {
      try { await loadConversations(true); } catch (e3) {}
    }
    if (epoch !== state.profileEpoch) return;
    try { await loadEmotionSettings(true); } catch (e5) {}
    if (epoch !== state.profileEpoch) return;
    if (state.view === 'emotions') {
      renderEmotionView();
      renderSpanishView();
      loadSpanish(false);
    } else {
      try { await loadSpanish(true); } catch (e4) {}
    }
    if (epoch !== state.profileEpoch) return;
    renderLlmStatus();
    renderAsrStatus();
    renderWakeStatus();
    renderHaStatus();
    updateStudioDerived();
    if (state.view === 'home') loadHaEntities(true);
  }

  function resetProfileScopedCaches() {
    state.memory.items = [];
    state.memory.total = 0;
    state.memory.loaded = false;
    state.memory.loading = false;
    state.memory.req++;
    state.conversations.items = [];
    state.conversations.loaded = false;
    state.conversations.loading = false;
    state.conversations.activeId = null;
    state.conversations.messages = [];
    state.conversations.messagesLoading = false;
    state.conversations.epoch++;
    state.spanish.data = null;
    state.spanish.loaded = false;
    state.spanish.loading = false;
    state.spanish.query = '';
    state.spanish.filter = 'all';
    state.emotion.data = null;
    state.emotion.loaded = false;
    state.emotion.loading = false;
    state.emotion.epoch++;
    if (state.emotion.saveTimer) { clearTimeout(state.emotion.saveTimer); state.emotion.saveTimer = null; }
    var mq = byId('memory-search');
    if (mq) mq.value = '';
    var vq = byId('vocab-search');
    if (vq) vq.value = '';
    resetStudioChat();
  }

  async function switchProfile(id) {
    if (!id || id === state.profile) return;
    var found = false;
    for (var i = 0; i < state.profiles.length; i++) if (state.profiles[i].id === id) found = true;
    if (!found) return;
    state.profile = id;
    saveStoredProfile(id);
    state.profileEpoch++;
    resetProfileScopedCaches();
    renderProfileSwitchers();
    updateProfileNotes();
    closeSidebar();
    toast('Profil gewechselt: ' + getProfileName(id), 'info');
    if (state.view === 'studio') {
      renderStudioView();
      connectTestWS();
    } else if (state.view === 'memory') {
      renderMemoryView();
    } else if (state.view === 'conversations') {
      renderConversationsView();
    } else if (state.view === 'emotions') {
      renderEmotionView();
      renderSpanishView();
      loadEmotionSettings(true);
    }
    await refreshProfileData();
  }

  function handleUnauthorized() {
    if (!state.token) return;
    state.token = null;
    state.authEpoch++;
    clearStoredToken();
    teardownLiveWS();
    teardownTestWS();
    stopStudioAudio();
    stopTickTimer();
    if (state.modal) closeModal(true);
    closeSidebar();
    showLogin('Deine Anmeldung ist abgelaufen oder der Admin-Schlüssel ist ungültig. Bitte melde dich erneut an.');
  }

  function showLogin(message) {
    var boot = byId('boot-screen');
    var login = byId('login-screen');
    var app = byId('app');
    closeSidebar();
    if (boot) boot.classList.add('hidden');
    if (app) app.classList.add('hidden');
    if (login) login.classList.remove('hidden');
    var err = byId('login-error');
    if (err) {
      if (message) { err.textContent = message; err.classList.remove('hidden'); }
      else { err.textContent = ''; err.classList.add('hidden'); }
    }
    var input = byId('login-token');
    if (input) { input.value = ''; setTimeout(function () { try { input.focus(); } catch (e) {} }, 40); }
    document.title = 'Anmelden · VISIBLE AI';
  }

  function showAppShell() {
    var boot = byId('boot-screen');
    var login = byId('login-screen');
    var app = byId('app');
    if (boot) boot.classList.add('hidden');
    if (login) login.classList.add('hidden');
    if (app) app.classList.remove('hidden');
  }

  function stopTickTimer() {
    if (state.tickTimer) { clearInterval(state.tickTimer); state.tickTimer = null; }
  }

  async function enterApp(firstOverview) {
    state.overview = firstOverview;
    state.serverOk = true;
    state.configLoaded = false;
    state.config = null;
    state.configPromise = null;
    state.overviewLoading = false;
    state.lastOverviewPoll = Date.now();
    state.liveFeed = [];
    state.feedSeeded = false;
    state.overviewPromise = null;

    teardownLiveWS();
    teardownTestWS();
    stopStudioAudio();
    resetStudioStateForConnect();
    resetStudioRuntime();
    resetStudioChat();

    if (firstOverview && Array.isArray(firstOverview.profiles) && firstOverview.profiles.length) applyProfiles(firstOverview.profiles, false);
    else applyProfiles(state.profiles, true);
    if (firstOverview && firstOverview.active_profile) {
      var valid = false;
      for (var i = 0; i < state.profiles.length; i++) if (state.profiles[i].id === state.profile) valid = true;
      if (!valid) { state.profile = firstOverview.active_profile; saveStoredProfile(state.profile); renderProfileSwitchers(); updateProfileNotes(); }
    }

    showAppShell();
    renderProfileSwitchers();
    updateProfileNotes();
    state.models.available = [];
    state.models.clearLlmKey = false;
    state.models.clearVisionKey = false;
    state.models.clearSmartKey = false;
    state.home.entities = [];
    state.home.error = null;
    state.home.loaded = false;
    state.home.clearToken = false;
    state.logs.items = [];
    state.logs.loaded = false;
    state.logs.query = '';
    state.logs.kind = '';
    var ls = byId('logs-search'); if (ls) ls.value = '';
    var lk = byId('logs-kind'); if (lk) lk.value = '';
    try { await loadConfig(false); } catch (e) { /* Fehler wird bereits gemeldet */ }
    if (!state.token) return;
    renderOverview();
    renderSidebarStatus();
    connectLiveWS();
    if (!state.tickTimer) state.tickTimer = setInterval(tick, 1000);
    navigate('overview');
  }

  async function bootWithToken(token) {
    state.token = token;
    state.authEpoch++;
    try {
      var data = await api('/api/admin/overview', { suppressAuth: true });
      if (!state.token) return;
      await enterApp(data);
    } catch (err) {
      state.token = null;
      if (err && (err.status === 401 || err.status === 403)) {
        clearStoredToken();
        showLogin('Der gespeicherte Admin-Schlüssel ist ungültig. Bitte gib den Schlüssel aus data/secrets.json ein.');
      } else {
        showLogin(errMessage(err));
      }
    }
  }

  function logout() {
    state.token = null;
    state.authEpoch++;
    clearStoredToken();
    teardownLiveWS();
    teardownTestWS();
    stopStudioAudio();
    stopTickTimer();
    if (state.modal) closeModal(true);
    try { location.reload(); } catch (e) { showLogin(''); }
  }

  /* ------------------------------------------------------------------------
     Toasts, Modals & Bestätigungen
     ------------------------------------------------------------------------ */
  function toast(message, type) {
    var root = byId('toast-root');
    if (!root) return;
    var kind = type === 'ok' || type === 'err' || type === 'info' ? type : 'info';
    var icon = kind === 'ok' ? '✓' : (kind === 'err' ? '!' : 'i');
    var toastEl = h('div', { class: 'toast ' + kind, role: kind === 'err' ? 'alert' : 'status' },
      h('span', { class: 'toast-icon', 'aria-hidden': 'true' }, icon),
      h('div', { class: 'toast-copy' }, String(message || '')),
      h('button', { type: 'button', class: 'toast-close', 'aria-label': 'Hinweis schließen' }, '✕')
    );
    var remove = function () {
      if (!toastEl.parentNode) return;
      toastEl.classList.add('out');
      setTimeout(function () { if (toastEl.parentNode) toastEl.parentNode.removeChild(toastEl); }, 220);
    };
    $('.toast-close', toastEl).addEventListener('click', remove);
    while (root.children.length >= 4) root.removeChild(root.firstChild);
    root.appendChild(toastEl);
    setTimeout(remove, kind === 'err' ? 6500 : 4500);
  }

  function formField(labelText, control, hintText, forId) {
    var field = h('div', { class: 'field' },
      h('label', { for: forId || control.id || '' }, labelText),
      control
    );
    if (hintText) field.appendChild(h('p', { class: 'hint' }, hintText));
    return field;
  }

  function closeModal(force) {
    var m = state.modal;
    if (!m) return;
    if (m.busy && !force) return;
    if (m.overlay && m.overlay.parentNode) m.overlay.parentNode.removeChild(m.overlay);
    state.modal = null;
    var prev = m.previousFocus;
    if (prev && typeof prev.focus === 'function') { try { prev.focus(); } catch (e) {} }
    if (typeof m.onClose === 'function') {
      try { m.onClose(); } catch (e) {}
    }
  }

  function openModal(opts) {
    if (state.modal) closeModal(true);
    var previousFocus = document.activeElement;
    var overlay = h('div', { class: 'modal-overlay' });
    var titleId = 'modal-title-' + Date.now();
    var modal = h('div', { class: 'modal' + (opts.wide ? ' modal-wide' : ''), role: 'dialog', 'aria-modal': 'true', 'aria-labelledby': titleId, tabindex: '-1' });
    var head = h('div', { class: 'modal-head' },
      h('div', null,
        h('h2', { class: 'modal-title', id: titleId }, opts.title || ''),
        opts.subtitle ? h('p', { class: 'modal-sub' }, opts.subtitle) : null
      ),
      h('button', { type: 'button', class: 'modal-close', 'aria-label': 'Dialog schließen' }, '✕')
    );
    var body = h('div', { class: 'modal-body' });
    if (opts.body instanceof Node) body.appendChild(opts.body);
    else if (Array.isArray(opts.body)) appendChildren(body, opts.body);
    else if (opts.body) body.appendChild(h('div', null, String(opts.body)));
    var errorBox = h('p', { class: 'form-error modal-error hidden', role: 'alert' });
    var actionsBar = h('div', { class: 'modal-actions' });
    modal.appendChild(head);
    modal.appendChild(body);
    modal.appendChild(errorBox);
    modal.appendChild(actionsBar);

    var handle = {
      overlay: overlay, modal: modal, body: body, busy: false,
      close: function () { closeModal(false); },
      setError: function (msg) {
        if (msg) { errorBox.textContent = msg; errorBox.classList.remove('hidden'); }
        else { errorBox.textContent = ''; errorBox.classList.add('hidden'); }
      },
      setBusy: function (on) {
        handle.busy = !!on;
        $$('button', actionsBar).forEach(function (b) { setBusy(b, !!on); });
        $('.modal-close', head).disabled = !!on;
      }
    };

    var actions = opts.actions || [{ label: 'Schließen', kind: 'ghost' }];
    actions.forEach(function (action) {
      var cls = 'btn' + (action.kind === 'primary' ? ' btn-primary' : action.kind === 'danger' ? ' btn-danger' : action.kind === 'ghost' ? ' btn-ghost' : '');
      var btn = h('button', { type: 'button', class: cls }, action.label);
      btn.addEventListener('click', function () {
        if (handle.busy) return;
        if (typeof action.onClick !== 'function') { closeModal(false); return; }
        handle.setError('');
        handle.setBusy(true);
        var maybe = action.onClick(handle, btn);
        if (maybe && typeof maybe.then === 'function') {
          maybe.then(function () {
            handle.setBusy(false);
            if (action.keepOpen !== true) closeModal(false);
          }, function (err) {
            handle.setBusy(false);
            if (err && err.modalSilent) { /* Fehler bereits angezeigt */ }
            else { handle.setError(errMessage(err)); }
          });
        } else {
          handle.setBusy(false);
          if (action.keepOpen !== true) closeModal(false);
        }
      });
      actionsBar.appendChild(btn);
    });

    var cancel = function () { if (!handle.busy) closeModal(false); };
    $('.modal-close', head).addEventListener('click', cancel);
    overlay.addEventListener('mousedown', function (e) { if (e.target === overlay) cancel(); });
    overlay.appendChild(modal);
    byId('modal-root').appendChild(overlay);

    var m = {
      overlay: overlay, modal: modal, busy: false, previousFocus: previousFocus,
      onClose: opts.onClose, handle: handle
    };
    Object.defineProperty(m, 'busy', { get: function () { return handle.busy; }, set: function (v) { handle.busy = !!v; } });
    state.modal = m;

    setTimeout(function () {
      if (!state.modal || state.modal.handle !== handle) return;
      var first = $('input:not([type="hidden"]):not([disabled]), textarea:not([disabled]), select:not([disabled])', modal);
      if (first) { try { first.focus(); } catch (e) {} }
      else { try { modal.focus(); } catch (e2) {} }
    }, 30);

    if (typeof opts.onMount === 'function') opts.onMount(handle);
    return handle;
  }

  function confirmDialog(opts) {
    opts = opts || {};
    return new Promise(function (resolve) {
      var result = false;
      var icon = opts.danger ? '!' : '?';
      var body = h('div', { class: 'confirm-body' },
        h('div', { class: 'confirm-icon' + (opts.danger ? ' danger' : ''), 'aria-hidden': 'true' }, opts.icon || icon),
        h('div', { class: 'confirm-copy' },
          h('p', null, opts.message || ''),
          opts.detail ? h('p', null, opts.detail) : null
        )
      );
      openModal({
        title: opts.title || 'Bestätigen',
        body: body,
        actions: [
          { label: opts.cancelLabel || 'Abbrechen', kind: 'ghost', onClick: function () { result = false; } },
          { label: opts.confirmLabel || 'Bestätigen', kind: opts.danger ? 'danger' : 'primary', onClick: function () { result = true; } }
        ],
        onClose: function () { resolve(result); }
      });
    });
  }

  /* ------------------------------------------------------------------------
     Ereignis-Aufbereitung
     ------------------------------------------------------------------------ */
  function parseEventData(data) {
    if (!data) return {};
    if (typeof data === 'string') {
      try {
        var parsed = JSON.parse(data);
        return parsed && typeof parsed === 'object' && !Array.isArray(parsed) ? parsed : {};
      } catch (e) { return {}; }
    }
    return typeof data === 'object' && !Array.isArray(data) ? data : {};
  }

  function objectPreview(data) {
    var parts = [];
    var keys = Object.keys(data || {});
    for (var i = 0; i < keys.length && parts.length < 3; i++) {
      var k = keys[i];
      var v = data[k];
      if (v === null || v === undefined || v === '' || typeof v === 'object') continue;
      parts.push(k + ': ' + String(v).slice(0, 70));
    }
    return parts.join(' · ');
  }

  function eventInfo(ev) {
    ev = ev || {};
    var kind = String(ev.kind || 'ereignis');
    var d = parseEventData(ev.data);
    var name = d.name || d.device_name || '';
    var text = d.text || d.message || '';
    var info = { kind: kind, data: d, label: humanizeKind(kind), description: '', sub: '', icon: '•', tone: '' };

    switch (kind) {
      case 'device_paired':
        info.label = 'Gerät gekoppelt'; info.icon = '＋'; info.tone = 'ok';
        info.description = name ? 'Gerät „' + name + '“ wurde erfolgreich gekoppelt.' : 'Ein neues Gerät wurde gekoppelt.';
        info.sub = d.platform || '';
        break;
      case 'device_revoked':
        info.label = 'Gerät widerrufen'; info.icon = '⛔'; info.tone = 'warn';
        info.description = name ? 'Der Zugriff für „' + name + '“ wurde widerrufen.' : 'Ein Gerät wurde widerrufen.';
        break;
      case 'device_deleted':
        info.label = 'Gerät gelöscht'; info.icon = '🗑'; info.tone = 'warn';
        info.description = name ? 'Gerät „' + name + '“ wurde dauerhaft entfernt.' : 'Ein Gerät wurde dauerhaft entfernt.';
        break;
      case 'pairing_created':
        info.label = 'Pairing-Code erzeugt'; info.icon = '🔑'; info.tone = 'info';
        info.description = 'Ein neuer Pairing-Code wurde erstellt.';
        break;
      case 'pairing_revoked':
        info.label = 'Pairing-Code ungültig gemacht'; info.icon = '🔑'; info.tone = 'warn';
        info.description = 'Der aktuelle Pairing-Code wurde deaktiviert.';
        break;
      case 'config_updated':
        info.label = 'Konfiguration gespeichert'; info.icon = '⚙'; info.tone = 'info';
        info.description = 'Einstellungen wurden aktualisiert.';
        var sections = d.sections || d.keys || d.fields;
        if (Array.isArray(sections) && sections.length) info.sub = 'Bereiche: ' + sections.join(', ');
        break;
      case 'memory_added':
        info.label = 'Erinnerung gespeichert'; info.icon = '🧠'; info.tone = 'ok';
        if (d.memory && d.memory.content) info.description = 'Neue Erinnerung: „' + String(d.memory.content).slice(0, 160) + '“';
        else if (d.content) info.description = 'Neue Erinnerung: „' + String(d.content).slice(0, 160) + '“';
        else if (Number(d.count) > 1) info.description = Number(d.count) + ' neue Erinnerungen gespeichert.';
        else info.description = 'Eine neue Erinnerung wurde gespeichert.';
        break;
      case 'memory_imported':
        info.label = 'Erinnerungen importiert'; info.icon = '⬇'; info.tone = 'info';
        info.description = (d.imported !== undefined ? d.imported : (d.count !== undefined ? d.count : 'Mehrere')) + ' Erinnerungen importiert.';
        break;
      case 'memories_cleared':
        info.label = 'Erinnerungen gelöscht'; info.icon = '🗑'; info.tone = 'warn';
        info.description = d.deleted !== undefined ? d.deleted + ' Erinnerungen gelöscht.' : 'Alle Erinnerungen wurden gelöscht.';
        break;
      case 'llm_error':
        info.label = 'LLM-Fehler'; info.icon = '⚠'; info.tone = 'err';
        info.description = text || 'Das Sprachmodell meldete einen Fehler.';
        break;
      case 'tts_failed':
        info.label = 'Sprachausgabe fehlgeschlagen'; info.icon = '🔇'; info.tone = 'err';
        info.description = text || 'Die Sprachausgabe ist fehlgeschlagen.';
        break;
      case 'user_message':
        info.label = 'Nutzer-Nachricht'; info.icon = '💬'; info.tone = 'user';
        info.description = (name ? name + ': ' : '') + (text || 'Sprachnachricht');
        break;
      case 'assistant_message':
        info.label = 'Antwort von Mateo'; info.icon = '🤖'; info.tone = 'assistant';
        info.description = text || 'Antwort wurde erzeugt.';
        break;
      case 'admin_speak_chunk':
        info.label = 'Sprachausgabe'; info.icon = '🔊'; info.tone = 'assistant';
        info.description = (name ? name + ': ' : '') + (text || 'Sprachsegment');
        if (d.tts_ms !== undefined) info.sub = 'TTS ' + formatMs(d.tts_ms) + (d.duration !== undefined ? ' · ' + formatSeconds(d.duration) : '');
        break;
      case 'session_state':
        info.label = 'Sitzungsstatus'; info.icon = '▶'; info.tone = 'info';
        info.description = (name || 'Gerät') + ': ' + (STATE_LABELS[d.state] || humanizeKind(d.state || 'unbekannt'));
        if (d.role === 'device' && d.mode) info.sub = 'Modus: ' + (MODE_LABELS[d.mode] || d.mode);
        break;
      case 'device_connected':
        info.label = 'Gerät verbunden'; info.icon = '🔌'; info.tone = 'ok';
        info.description = name ? '„' + name + '“ ist jetzt verbunden.' : 'Ein Gerät ist jetzt verbunden.';
        break;
      case 'device_disconnected':
        info.label = 'Gerät getrennt'; info.icon = '🔌'; info.tone = 'warn';
        info.description = name ? '„' + name + '“ ist nicht mehr verbunden.' : 'Ein Gerät hat die Verbindung getrennt.';
        break;
      case 'device_mode':
        info.label = 'Gerätemodus geändert'; info.icon = '⚙'; info.tone = 'info';
        info.description = (name || 'Gerät') + ': Modus ' + (MODE_LABELS[d.mode_pref || d.mode] || d.mode || 'geändert');
        break;
      case 'wake_detected':
        info.label = 'Wake Word erkannt'; info.icon = '🎙'; info.tone = 'warn';
        info.description = 'Aktivierungswort „' + (d.word || 'Mateo') + '“ erkannt.';
        if (d.simulated) info.sub = 'Simulation im Teststudio';
        break;
      case 'server_started':
      case 'server_start':
      case 'startup':
        info.label = 'Server gestartet'; info.icon = '▶'; info.tone = 'ok';
        info.description = 'VISIBLE AI wurde gestartet.';
        break;
      case 'server_stopped':
        info.label = 'Server gestoppt'; info.icon = '⏹'; info.tone = 'info';
        info.description = 'VISIBLE AI wurde beendet.';
        break;
      case 'memory_added_admin':
        info.label = 'Erinnerung gespeichert'; info.icon = '🧠'; info.tone = 'ok';
        info.description = 'Eine neue Erinnerung wurde im Adminbereich angelegt.';
        if (d.id !== undefined) info.sub = 'Erinnerung #' + d.id + (d.profile ? ' · Profil ' + getProfileName(d.profile) : '');
        break;
      case 'device_updated':
        info.label = 'Gerät aktualisiert'; info.icon = '✎'; info.tone = 'info';
        info.description = name ? 'Einstellungen von „' + name + '“ wurden geändert.' : 'Geräteeinstellungen wurden geändert.';
        break;
      case 'wake_candidate':
        info.label = 'Wake-Kandidat'; info.icon = '🎙'; info.tone = 'warn';
        info.description = 'Mögliches Aktivierungswort erkannt: „' + (d.heard || d.text || d.word || '…') + '“';
        info.sub = [d.name || '', d.type ? 'Typ: ' + d.type : ''].filter(Boolean).join(' · ');
        break;
      case 'wake_speaker_enrolled':
        info.label = 'Stimmprofil gespeichert'; info.icon = '🔐'; info.tone = 'ok';
        info.description = 'Optionales Stimmprofil für die Sprecherprüfung wurde aktualisiert.';
        break;
      case 'notification_sent':
        info.label = 'Benachrichtigung gesendet'; info.icon = '🔔'; info.tone = 'info';
        info.description = [d.title, d.body].filter(Boolean).join(': ') || 'Eine Benachrichtigung wurde zugestellt.';
        break;
      case 'error':
        info.label = 'Fehler'; info.icon = '⚠'; info.tone = 'err';
        info.description = text || 'Ein Fehler ist aufgetreten.';
        break;
      default:
        info.description = text || (d.content ? String(d.content) : '') || objectPreview(d) || 'Ereignis wurde protokolliert.';
        info.icon = '•';
        info.tone = 'info';
        break;
    }
    return info;
  }

  function eventDataChips(data) {
    var chips = [];
    var keys = Object.keys(data || {});
    for (var i = 0; i < keys.length; i++) {
      var k = keys[i];
      var v = data[k];
      if (v === null || v === undefined || v === '') continue;
      var s;
      if (typeof v === 'string') s = v;
      else if (typeof v === 'number' || typeof v === 'boolean') s = String(v);
      else { try { s = JSON.stringify(v); } catch (e) { s = String(v); } }
      if (s.length > 130) s = s.slice(0, 127) + '…';
      chips.push(k + ': ' + s);
      if (chips.length >= 14) break;
    }
    return chips;
  }

  /* ------------------------------------------------------------------------
     Sidebar-Status & allgemeine Konfigurationshelfer
     ------------------------------------------------------------------------ */
  function companionName() {
    var c = state.config;
    var n = c && c.personality && c.personality.name ? String(c.personality.name).trim() : '';
    return n || 'Mateo';
  }

  function updateBrandSub() {
    var el = byId('brand-sub');
    if (el) el.textContent = companionName() + ' · Admin';
  }

  function renderSidebarStatus() {
    var dot = byId('sidebar-status-dot');
    var topDot = byId('topbar-status-dot');
    var text = byId('sidebar-status-text');
    var version = byId('sidebar-version');
    var ov = state.overview;
    var ok = state.serverOk && !!ov;
    if (dot) dot.className = 'status-dot ' + (ok ? 'ok' : 'err');
    if (topDot) topDot.className = 'status-dot ' + (ok ? 'ok' : 'err');
    if (text) text.textContent = ok ? 'Server online' : 'Server nicht erreichbar';
    if (version) version.textContent = ov && ov.version ? 'Version ' + ov.version : 'VISIBLE AI';
    updateBrandSub();
  }

  function normalizeConfigResponse(res) {
    if (!res || typeof res !== 'object') return null;
    if (res.public_config && typeof res.public_config === 'object') return res.public_config;
    if (res.config && typeof res.config === 'object' && !res.personality) return res.config;
    return res;
  }

  async function loadConfig(silent) {
    var epoch = state.profileEpoch;
    try {
      var data = await api('/api/admin/config');
      if (epoch !== state.profileEpoch) return;
      applyConfig(data, { mode: 'soft' });
    } catch (err) {
      if (!silent) toast('Konfiguration konnte nicht geladen werden: ' + errMessage(err), 'err');
      throw err;
    }
  }

  function ensureConfig() {
    if (state.configLoaded) return Promise.resolve();
    if (state.configPromise) return state.configPromise;
    state.configPromise = new Promise(function (resolve) {
      loadConfig(false).then(function () { state.configPromise = null; resolve(); }, function () { state.configPromise = null; resolve(); });
    });
    return state.configPromise;
  }

  function applyConfig(data, opts) {
    opts = opts || {};
    var cfg = normalizeConfigResponse(data);
    if (!cfg) return;
    var prevProfiles = null;
    if (Array.isArray(cfg.profiles) && cfg.profiles.length) {
      prevProfiles = normalizeProfileList(cfg.profiles);
    }
    state.config = cfg;
    state.configLoaded = true;
    if (prevProfiles) {
      // Namen aus der Konfiguration übernehmen, Spanisch-Niveau bevorzugen.
      state.profiles = prevProfiles;
      renderProfileSwitchers();
      updateProfileNotes();
    }
    renderConfigDerived(opts.mode || 'all');
  }

  function renderConfigDerived(mode) {
    var cfg = state.config;
    if (!cfg) return;
    updateBrandSub();
    renderVoiceInfo();
    renderAvatarGallery();
    renderWardrobe();

    if (mode === 'all') {
      populateCharForm();
      populateAssistantForm();
      populateProfileSettings();
      populateModelsForm();
      populateHaForm();
      populateWakeForm();
      populateSpanishSettingsForm();
    } else {
      if (!state.charDirty) populateCharForm();
      if (!state.assistantDirty) populateAssistantForm();
      if (!state.profileDirty) populateProfileSettings();
      if (!state.modelsDirty) populateModelsForm();
      if (!state.haDirty) populateHaForm();
      if (!state.wakeDirty) populateWakeForm();
      if (!state.spanishSettingsDirty) populateSpanishSettingsForm();
    }
    renderEmotionView();
    renderWakeStatus();
    renderHaStatus();
    if (state.overview) renderOverview();
    updateStudioDerived();
  }

  /* ------------------------------------------------------------------------
     Übersicht
     ------------------------------------------------------------------------ */
  function getEmotion(id) {
    for (var i = 0; i < EMOTIONS.length; i++) if (EMOTIONS[i].id === id) return EMOTIONS[i];
    return EMOTIONS[3];
  }

  function currentEmotion() {
    var id = state.config && state.config.emotions && state.config.emotions.current ? state.config.emotions.current : 'calm';
    return getEmotion(id);
  }

  function makeHeroChip(text, tone) {
    return h('span', { class: 'chip hero-chip' },
      h('span', { class: 'status-dot ' + (tone || '') }),
      h('span', null, text)
    );
  }

  function renderHero(ov) {
    var host = byId('hero-content');
    if (!host) return;
    var cfg = state.config || {};
    var pers = cfg.personality || {};
    var name = companionName();
    var emotion = currentEmotion();
    var emoEnabled = !(cfg.emotions && cfg.emotions.enabled === false);
    var poster = (cfg.avatar && cfg.avatar.poster) || AVATAR_PRIMARY;
    var fallbackSpan = h('span', { class: 'avatar-fallback', 'aria-hidden': 'true' }, name.charAt(0).toUpperCase());
    var img = h('img', { class: 'hero-avatar-img', alt: 'Avatar von ' + name });
    bindAvatar(img, fallbackSpan, poster, AVATAR_FALLBACK, name);
    var avatarWrap = h('div', { class: 'hero-avatar-wrap' },
      h('div', { class: 'hero-avatar-inner' }, img, fallbackSpan)
    );

    var emotionChip = h('span', { class: 'chip hero-chip' },
      h('span', { 'aria-hidden': 'true' }, emotion.emoji),
      h('span', null, 'Emotion: ' + emotion.label),
      !emoEnabled ? h('span', { class: 'badge neutral' }, 'aus') : null
    );
    var heroTop = h('div', { class: 'hero-topline' },
      h('span', { class: 'eyebrow' }, 'Dein Companion'),
      emotionChip
    );
    var greeting = pers.greeting || 'Schön, dass du da bist.';
    var meta = h('div', { class: 'hero-meta' });
    if (pers.role) meta.appendChild(h('span', null, pers.role));
    var ageOrigin = [];
    if (pers.age !== undefined && pers.age !== null && pers.age !== '') ageOrigin.push(pers.age + ' Jahre');
    if (pers.origin) ageOrigin.push(pers.origin);
    if (ageOrigin.length) meta.appendChild(h('span', null, ageOrigin.join(' · ')));
    if (pers.language) meta.appendChild(h('span', null, 'Sprache: ' + pers.language));

    var svc = ov.services || {};
    var llm = svc.llm || {};
    var asr = svc.asr || {};
    var video = svc.video || {};
    var tls = ov.tls || {};
    var wake = svc.wake || {};
    var devices = Array.isArray(ov.devices) ? ov.devices : [];
    var onlineCount = devices.filter(function (d) { return d && d.online && !d.revoked; }).length;
    var tlsDays = Number(tls.days_left);
    var tlsTone = 'neutral';
    var tlsText = 'TLS: Zertifikat fehlt';
    if (isFinite(tlsDays) && tlsDays > 0) {
      tlsTone = tlsDays < 30 ? 'warn' : 'ok';
      tlsText = 'TLS: gültig · ' + (tlsDays >= 1 ? Math.round(tlsDays) + ' Tage' : '< 1 Tag');
    } else if (ov.tls) {
      tlsTone = 'err';
      tlsText = 'TLS: Zertifikat abgelaufen';
    }
    var chips = h('div', { class: 'chip-row hero-chips' },
      makeHeroChip('LLM: ' + (llm.ok ? 'bereit' : 'nicht erreichbar') + (llm.model ? ' · ' + llm.model : ''), llm.ok ? 'ok' : 'err'),
      makeHeroChip('ASR: ' + (asr.ok ? 'bereit' : (asr.loading ? 'lädt …' : 'nicht bereit')), asr.ok ? 'ok' : (asr.loading ? 'warn' : 'err')),
      makeHeroChip('Video: ' + (video.h264_videotoolbox ? 'hardwarebeschleunigt (H.264)' : 'Software-Encoding'), video.h264_videotoolbox ? 'ok' : 'warn'),
      makeHeroChip(tlsText, tlsTone),
      makeHeroChip('Geräte: ' + onlineCount + ' online', onlineCount > 0 ? 'ok' : 'offline'),
      makeHeroChip('Wake Word: ' + (wake.ok ? 'lokal bereit' : 'nicht bereit'), wake.ok ? 'ok' : 'warn')
    );

    var actions = h('div', { class: 'hero-actions' },
      h('button', { type: 'button', class: 'btn btn-primary', onClick: function () { navigate('studio'); } }, 'Teststudio öffnen'),
      h('button', { type: 'button', class: 'btn btn-ghost', onClick: function () { navigate('character'); } }, 'Charakter bearbeiten')
    );

    var copy = h('div', { class: 'hero-copy' },
      heroTop,
      h('h1', { class: 'hero-name' }, name),
      h('p', { class: 'hero-greeting' }, greeting),
      meta,
      chips,
      actions
    );
    var hero = h('section', { class: 'hero', 'aria-label': 'Companion-Übersicht' },
      h('span', { class: 'hero-watermark', 'aria-hidden': 'true' }, name.charAt(0).toUpperCase()),
      avatarWrap,
      copy
    );
    clearNode(host);
    host.appendChild(hero);
  }

  function formatPairingCode(code) {
    var c = String(code || '').toUpperCase().replace(/\s+/g, '');
    return c.replace(/(.{4})(?=.)/g, '$1 ');
  }

  function makeCardHead(title, subtitle, badge, titleId) {
    return h('div', { class: 'card-head' },
      h('div', null,
        h('h2', { id: titleId }, title),
        subtitle ? h('p', { class: 'card-sub' }, subtitle) : null
      ),
      badge || null
    );
  }

  async function refreshNetwork(btn) {
    if (!state.token) return;
    setBusy(btn, true);
    try {
      var res = await api('/api/admin/network/refresh', { method: 'POST' });
      if (res && res.network && state.overview) state.overview.network = res.network;
      var ts = (res && res.network && res.network.tailscale) || {};
      toast(ts.serve_active ? 'Tailscale Serve ist aktiv – QR-Codes nutzen jetzt vertrauenswürdiges HTTPS.' : (ts.message || 'Netzwerk geprüft.'), ts.serve_active ? 'ok' : 'info');
      await refreshOverview(true);
    } catch (err) {
      toast('Netzwerkprüfung fehlgeschlagen: ' + errMessage(err), 'err');
    } finally {
      setBusy(btn, false);
    }
  }

  function renderConnectionCard(ov) {
    var host = byId('ov-connection');
    if (!host) return;
    var urls = ov.urls || {};
    var net = ov.network || {};
    var ts = net.tailscale || {};
    var primary = urls.primary || net.primary_url || location.origin;
    var lanUrl = net.lan_url || urls.lan || '';
    var lanIps = Array.isArray(ov.lan_ips) ? ov.lan_ips : [];
    var isTrusted = /\.ts\.net(:|\/|$)/.test(primary);
    var pairing = ov.pairing || null;
    var qr = pairing && pairing.qr_data_url ? pairing.qr_data_url : '';
    var subParts = [];
    if (isTrusted && lanUrl) subParts.push('LAN-Fallback (gleiches WLAN): ' + lanUrl);
    if (lanIps.length) subParts.push('Aktuelle LAN-IP' + (lanIps.length > 1 ? 's' : '') + ': ' + lanIps.join(', '));
    subParts.push('Live ermittelt – IP-Änderungen erscheinen automatisch.');

    var urlBox = h('div', { class: 'connection-url' },
      h('div', { class: 'connection-url-copy' },
        h('span', { class: 'connection-url-label' }, isTrusted ? 'Tailscale-Adresse · vertrauenswürdiges HTTPS' : 'LAN-Adresse (aktuell)'),
        h('span', { class: 'connection-url-value' }, primary),
        h('span', { class: 'connection-url-sub' }, subParts.join(' · '))
      ),
      h('button', { type: 'button', class: 'btn btn-sm', onClick: function () { copyText(primary, 'Adresse kopiert.'); } }, 'Kopieren')
    );

    var qrBox;
    if (qr) {
      qrBox = h('div', { class: 'qr-box' }, h('img', { src: qr, alt: 'QR-Code für Pairing und Verbindung', width: '148', height: '148' }));
    } else {
      qrBox = h('div', { class: 'qr-box qr-empty-box' }, 'Kein aktiver Pairing-Code');
    }
    var qrInfo = h('div', { class: 'qr-info' },
      qr
        ? h('a', { class: 'btn btn-sm btn-primary', href: qr, download: 'visible-ai-pairing.png' }, 'QR-Code herunterladen')
        : h('button', { type: 'button', class: 'btn btn-sm btn-primary', onClick: function (ev) { createPairing(ev.currentTarget); } }, 'Pairing-Code erzeugen'),
      h('p', { class: 'hint' }, qr
        ? 'Mit der iPhone-Kamera scannen: Safari öffnet Mateo über ' + (isTrusted ? 'vertrauenswürdiges Tailscale-HTTPS' : 'die aktuelle LAN-Adresse') + ' und koppelt das Gerät automatisch – ohne Code eintippen.'
        : 'Für neue Geräte brauchst du einen aktiven Pairing-Code. Der QR-Code wird automatisch mit der aktuell erreichbaren Adresse erzeugt.'),
      h('div', { class: 'chip-row' },
        h('span', { class: 'chip' }, h('strong', null, 'HTTPS'), isTrusted ? ' · öffentlich vertrauenswürdig' : ' · lokales CA-Zertifikat'),
        h('span', { class: 'chip' }, isTrusted ? ['Nur ', h('strong', null, 'eigenes Tailnet'), ' · keine öffentliche Freigabe'] : ['Nur ', h('strong', null, 'lokales WLAN'), ' · keine öffentliche Freigabe'])
      )
    );
    var qrLayout = h('div', { class: 'qr-layout' }, qrBox, qrInfo);

    var trustNote;
    if (isTrusted) {
      trustNote = h('div', { class: 'ca-note', style: 'border-color: rgba(120, 200, 140, .42);' },
        h('span', { class: 'ca-icon', 'aria-hidden': 'true' }, '🔒'),
        h('div', null,
          h('strong', null, 'Tailscale-HTTPS aktiv – keine CA-Installation nötig. '),
          'Die ts.net-Adresse hat ein von Apple & Browsern vertrauenswürdiges Zertifikat. Der Zugriff ist ausschließlich im eigenen Tailnet erreichbar (kein Funnel, keine Portfreigabe).'
        )
      );
    } else {
      trustNote = h('div', { class: 'ca-note' },
        h('span', { class: 'ca-icon', 'aria-hidden': 'true' }, '🛡'),
        h('div', null,
          h('strong', null, 'Noch kein Tailscale-HTTPS aktiv. '),
          ts.installed
            ? (ts.message || 'Tailscale ist installiert, aber noch nicht verbunden.')
            : 'Tailscale ist auf diesem Mac noch nicht eingerichtet. Einmalig „tools/setup_tailscale.sh“ ausführen (kostenlos) – danach nutzt der QR-Code automatisch vertrauenswürdiges HTTPS und die CA-Installation entfällt. ',
          ' Ohne Tailscale bleibt die LAN-Adresse als Fallback: dafür CA-Zertifikat ',
          h('a', { href: '/ca.crt', download: 'visible-ai-ca.crt' }, '/ca.crt'),
          ' auf dem iPhone installieren und unter „Info → Zertifikatssignatur“ vollständig vertrauen.'
        )
      );
    }

    var tsActions = h('div', { class: 'chip-row', style: 'margin-top: 8px;' },
      h('button', { type: 'button', class: 'btn btn-sm', onClick: function (ev) { refreshNetwork(ev.currentTarget); } }, 'Netzwerk & Tailscale prüfen'),
      ts.dns_name ? h('span', { class: 'chip' }, 'Tailscale-Host: ', h('strong', null, ts.dns_name)) : null
    );

    var steps = h('ol', { class: 'setup-steps' },
      h('li', null, h('span', { class: 'step-num' }, '1'), h('span', null, h('strong', null, 'QR-Code scannen: '), 'iPhone-Kamera öffnen und den Code anvisieren – Safari öffnet Mateo und koppelt das Gerät automatisch.')),
      h('li', null, h('span', { class: 'step-num' }, '2'), h('span', null, h('strong', null, 'Zum Home-Bildschirm: '), 'In Safari auf „Teilen“ → „Zum Home-Bildschirm“ → „Hinzufügen“ tippen.')),
      h('li', null, h('span', { class: 'step-num' }, '3'), h('span', null, h('strong', null, 'App öffnen: '), 'Mateo vom Home-Bildschirm starten – die Kopplung bleibt dauerhaft gespeichert.'))
    );

    clearNode(host);
    host.appendChild(makeCardHead('Verbindungsdaten', 'So erreichen iPhone, iPad & Co. deinen Mateo-Server.', h('span', { class: isTrusted ? 'badge ok dot' : 'badge warn dot' }, isTrusted ? 'Tailscale HTTPS' : 'LAN HTTPS'), 'ov-connection-title'));
    host.appendChild(urlBox);
    host.appendChild(qrLayout);
    host.appendChild(trustNote);
    host.appendChild(tsActions);
    host.appendChild(steps);
  }

  function renderPairingOverview(ov) {
    var host = byId('ov-pairing');
    if (!host) return;
    var pairing = ov.pairing || null;
    var active = !!(pairing && pairing.code);
    var badge = active ? h('span', { class: 'badge ok dot' }, 'Aktiv') : h('span', { class: 'badge neutral dot' }, 'Kein Code');
    clearNode(host);
    host.appendChild(makeCardHead('Pairing', 'Neues Gerät in wenigen Sekunden koppeln.', badge, 'ov-pairing-title'));
    var body = h('div', { class: 'pairing-body' });
    if (active) {
      var exp = Number(pairing.expires_at) || 0;
      var row = h('div', { class: 'pairing-code-row' },
        h('div', null,
          h('div', { class: 'pairing-code' }, formatPairingCode(pairing.code)),
          h('div', { class: 'pairing-meta' },
            h('span', { class: 'countdown js-countdown', 'data-expires': String(exp) }, countdownLabel(exp)),
            h('span', { class: 'badge' }, 'Einmalig gültig')
          )
        ),
        pairing.qr_data_url ? h('div', { class: 'pairing-mini-qr' }, h('img', { src: pairing.qr_data_url, alt: 'Pairing-QR-Code' })) : null
      );
      body.appendChild(row);
      body.appendChild(h('p', { class: 'pairing-note' }, 'Gib diesen Code in der Companion-App ein oder scanne den QR-Code. Nach erfolgreicher Kopplung wird der Code sofort ungültig.'));
    } else {
      body.appendChild(h('div', { class: 'pairing-code-row' },
        h('div', null,
          h('div', { class: 'pairing-code muted-code' }, 'Kein aktiver Code'),
          h('div', { class: 'pairing-meta' }, h('span', { class: 'badge neutral' }, 'Bereit für ein neues Gerät'))
        )
      ));
      body.appendChild(h('p', { class: 'pairing-note' }, 'Erzeuge einen Code, um ein iPhone, iPad, Android-Gerät oder einen weiteren Mac zu koppeln. Der Code ist 15 Minuten lang gültig.'));
    }
    var actions = h('div', { class: 'button-row' },
      h('button', { type: 'button', class: 'btn ' + (active ? '' : 'btn-primary'), onClick: function (ev) { createPairing(ev.currentTarget); } }, active ? 'Neuer Code' : 'Neuen Code erzeugen'),
      h('button', { type: 'button', class: 'btn btn-danger', disabled: !active, onClick: function (ev) { revokePairing(ev.currentTarget); } }, 'Code ungültig machen')
    );
    body.appendChild(actions);
    host.appendChild(body);
  }

  async function createPairing(btn) {
    if (!state.token) return;
    setBusy(btn, true);
    try {
      var raw = await api('/api/admin/pairing/new', { method: 'POST' });
      var data = raw && raw.pairing && typeof raw.pairing === 'object' ? raw.pairing : raw;
      if (state.overview) {
        if (raw && raw.network) state.overview.network = raw.network;
        var pairing = Object.assign({}, data || {});
        pairing.expires_at = pairing.expires_at || (Date.now() / 1000 + (pairing.ttl || 900));
        if (!pairing.qr_data_url && state.overview.pairing) pairing.qr_data_url = state.overview.pairing.qr_data_url;
        state.overview.pairing = pairing;
        renderOverview();
        if (state.view === 'devices') renderDevicesView();
      }
      toast('Neuer Pairing-Code wurde erzeugt.', 'ok');
      refreshOverview(true);
    } catch (err) {
      toast('Pairing-Code konnte nicht erzeugt werden: ' + errMessage(err), 'err');
      setBusy(btn, false);
    }
  }

  async function revokePairing(btn) {
    var ok = await confirmDialog({
      title: 'Pairing-Code ungültig machen?',
      message: 'Der aktuelle Pairing-Code kann danach nicht mehr zum Koppeln neuer Geräte verwendet werden.',
      detail: 'Bereits gekoppelte Geräte bleiben verbunden. Du kannst jederzeit einen neuen Code erzeugen.',
      confirmLabel: 'Code ungültig machen',
      danger: true
    });
    if (!ok) return;
    setBusy(btn, true);
    try {
      await api('/api/admin/pairing', { method: 'DELETE' });
      if (state.overview) state.overview.pairing = null;
      renderOverview();
      renderDevicesView();
      toast('Pairing-Code wurde ungültig gemacht.', 'ok');
      refreshOverview(true);
    } catch (err) {
      toast('Pairing-Code konnte nicht ungültig gemacht werden: ' + errMessage(err), 'err');
      setBusy(btn, false);
      renderPairingOverview(state.overview || {});
      renderDevicesView();
    }
  }

  function meterRow(label, valueHtml, percent, cls, valueText) {
    var pct = clamp(isFinite(percent) ? percent : 0, 0, 100);
    var fill = h('div', { class: 'meter-fill ' + (cls || '') });
    fill.style.width = pct + '%';
    var value = h('span', { class: 'meter-value' });
    if (valueHtml instanceof Node) value.appendChild(valueHtml);
    else value.textContent = valueHtml;
    return h('div', { class: 'meter-row' },
      h('div', { class: 'meter-head' }, h('span', { class: 'meter-label' }, label), value),
      h('div', { class: 'meter', role: 'progressbar', 'aria-label': label, 'aria-valuemin': '0', 'aria-valuemax': '100', 'aria-valuenow': String(Math.round(pct)) }, fill)
    );
  }

  function renderSystemCard(ov) {
    var host = byId('ov-system');
    if (!host) return;
    var m = ov.metrics || {};
    var cpu = num(m.cpu_percent, 0);
    var memPct = num(m.memory_percent, 0);
    var memUsed = num(m.memory_used_gb, 0);
    var memTotal = num(m.memory_total_gb, 0);
    var diskFree = num(m.disk_free_gb, 0);
    var diskPct = null;
    var diskLabel = '<strong>' + formatDecimal(diskFree, 1) + ' GB</strong> frei';
    var diskCls = 'ok';
    if (typeof m.disk_percent === 'number' && isFinite(m.disk_percent)) {
      diskPct = num(m.disk_percent, 0);
      diskCls = diskPct >= 90 ? 'err' : (diskPct >= 78 ? 'warn' : 'info');
    } else if (typeof m.disk_used_percent === 'number' && isFinite(m.disk_used_percent)) {
      diskPct = num(m.disk_used_percent, 0);
      diskCls = diskPct >= 90 ? 'err' : (diskPct >= 78 ? 'warn' : 'info');
      diskLabel = '<strong>' + formatDecimal(diskFree, 1) + ' GB</strong> frei · ' + Math.round(diskPct) + ' % belegt';
    } else if (typeof m.disk_total_gb === 'number' && m.disk_total_gb > 0) {
      diskPct = 100 - (diskFree / m.disk_total_gb) * 100;
      diskCls = diskPct >= 90 ? 'err' : (diskPct >= 78 ? 'warn' : 'info');
      diskLabel = '<strong>' + formatDecimal(diskFree, 1) + ' GB</strong> frei von ' + formatDecimal(m.disk_total_gb, 0) + ' GB';
    }
    var diskValue;
    if (diskPct === null) {
      var strong = h('strong', null, formatDecimal(diskFree, 1) + ' GB');
      diskValue = h('span', null, strong, ' frei verfügbar');
    } else {
      diskValue = h('span', null, formatDecimal(diskFree, 1) + ' GB frei');
    }
    var meters = h('div', { class: 'meter-list' },
      meterRow('CPU-Auslastung', h('span', null, h('strong', null, formatDecimal(cpu, 0) + ' %')), cpu, cpu >= 90 ? 'err' : (cpu >= 75 ? 'warn' : 'ok')),
      meterRow('Arbeitsspeicher', h('span', null, h('strong', null, formatDecimal(memPct, 0) + ' %'), ' · ' + formatDecimal(memUsed, 1) + ' / ' + formatDecimal(memTotal, 1) + ' GB'), memPct, memPct >= 90 ? 'err' : (memPct >= 75 ? 'warn' : 'ok')),
      meterRow('Festplatte', diskValue, diskPct === null ? 100 : diskPct, diskCls)
    );
    var load = Array.isArray(m.load_avg) && m.load_avg.length ? m.load_avg.map(function (x) { return formatDecimal(num(x, 0), 2); }).join(' · ') : '–';
    var foot = h('div', { class: 'system-foot' },
      h('span', null, 'Uptime: ', h('strong', null, formatUptime(ov.uptime_s))),
      h('span', null, 'Load Ø: ', h('strong', null, load)),
      ov.platform ? h('span', null, 'System: ', h('strong', null, ov.platform)) : null
    );
    clearNode(host);
    host.appendChild(makeCardHead('System', 'Auslastung des Mateo-Servers in Echtzeit.', null, 'ov-system-title'));
    host.appendChild(meters);
    if (diskPct === null) host.appendChild(h('p', { class: 'hint field-gap' }, 'Festplatte: frei verfügbarer Speicherplatz (Gesamtgröße wird vom Server nicht gemeldet).'));
    host.appendChild(foot);
  }

  function platformIcon(platform) {
    var p = String(platform || '').toLowerCase();
    if (p.indexOf('iphone') !== -1 || p.indexOf('ios') !== -1) return '📱';
    if (p.indexOf('ipad') !== -1) return '📱';
    if (p.indexOf('android') !== -1) return '🤖';
    if (p.indexOf('mac') !== -1 || p.indexOf('darwin') !== -1) return '💻';
    if (p.indexOf('web') !== -1 || p.indexOf('chrome') !== -1 || p.indexOf('safari') !== -1) return '🌐';
    return '🖥';
  }

  function renderLiveDevicesCard(ov) {
    var host = byId('ov-live-devices');
    if (!host) return;
    var devices = Array.isArray(ov.devices) ? ov.devices.slice() : [];
    devices.sort(function (a, b) {
      var ao = a && a.online && !a.revoked ? 0 : 1;
      var bo = b && b.online && !b.revoked ? 0 : 1;
      if (ao !== bo) return ao - bo;
      return (parseDate(b && b.last_seen, false) || 0) - (parseDate(a && a.last_seen, false) || 0);
    });
    var online = devices.filter(function (d) { return d && d.online && !d.revoked; });
    var offline = devices.filter(function (d) { return !(d && d.online && !d.revoked); });
    var badge = h('span', { class: 'badge ' + (online.length ? 'ok dot' : 'neutral dot') }, online.length + ' online');
    clearNode(host);
    host.appendChild(makeCardHead('Live-Geräte', 'Geräte, die gerade mit Mateo verbunden sind.', badge, 'ov-devices-title'));

    function miniRow(d) {
      var stateTxt = d.revoked ? 'Widerrufen' : (STATE_LABELS[d.state] || humanizeKind(d.state || 'idle'));
      var badges = h('span', { class: 'chip-row' },
        h('span', { class: 'badge ' + (d.online && !d.revoked ? 'ok dot' : 'neutral dot') }, d.revoked ? 'Widerrufen' : (d.online ? 'Online' : 'Offline')),
        h('span', { class: 'badge' }, stateTxt)
      );
      var metaParts = [];
      if (d.platform) metaParts.push(d.platform);
      if (d.mode) metaParts.push('Modus: ' + (MODE_LABELS[d.mode] || d.mode));
      if (d.profile) metaParts.push('Profil: ' + getProfileName(d.profile));
      if (d.online && !d.revoked) {
        if (d.wake_listening) metaParts.push('Aktivierung aktiv');
        else if (d.wake_passive) metaParts.push('Passivmodus');
      }
      if (d.connected_at && d.online) metaParts.push('verbunden seit ' + formatRelative(d.connected_at));
      else if (d.last_seen) metaParts.push('zuletzt gesehen ' + formatRelative(d.last_seen));
      return h('div', { class: 'mini-device' },
        h('div', { class: 'mini-device-icon', 'aria-hidden': 'true' }, platformIcon(d.platform)),
        h('div', { class: 'mini-device-info' },
          h('div', { class: 'mini-device-name' }, d.name || 'Unbenanntes Gerät'),
          h('div', { class: 'mini-device-meta' }, metaParts.join(' · ') || 'Keine Details')
        ),
        h('div', { class: 'mini-device-side' }, badges)
      );
    }

    if (!devices.length) {
      host.appendChild(h('div', { class: 'empty-state' },
        h('span', { class: 'empty-icon', 'aria-hidden': 'true' }, '📱'),
        h('strong', null, 'Noch keine Geräte gekoppelt'),
        h('span', null, 'Erzeuge einen Pairing-Code und verbinde dein iPhone, iPad oder einen Mac.'),
        h('button', { type: 'button', class: 'btn btn-sm btn-primary', onClick: function () { navigate('devices'); } }, 'Zu Geräte & Sicherheit')
      ));
      return;
    }
    if (online.length) {
      host.appendChild(h('div', { class: 'mini-list' }, online.map(miniRow)));
    } else {
      host.appendChild(h('p', { class: 'hint' }, 'Gerade ist kein Gerät online.'));
    }
    if (offline.length) {
      host.appendChild(h('div', { class: 'card-head compact field-gap', style: null },
        h('div', null, h('p', { class: 'tls-label' }, 'Zuletzt gesehen'))
      ));
      host.appendChild(h('div', { class: 'mini-list' }, offline.slice(0, 4).map(miniRow)));
      if (offline.length > 4) host.appendChild(h('p', { class: 'hint field-gap' }, '… und ' + (offline.length - 4) + ' weitere Geräte.'));
    }
    host.appendChild(h('div', { class: 'card-foot-link' },
      h('span', { class: 'hint' }, 'Pairing, Modi und Widerruf verwaltest du in Geräte & Sicherheit.'),
      h('button', { type: 'button', class: 'btn btn-sm btn-ghost', onClick: function () { navigate('devices'); } }, 'Geräte verwalten')
    ));
  }

  function renderEventsCard(ov) {
    var host = byId('ov-events');
    if (!host) return;
    var evs = Array.isArray(ov.events) ? ov.events.slice() : [];
    evs.sort(function (a, b) { return (Number(b && b.id) || 0) - (Number(a && a.id) || 0); });
    clearNode(host);
    host.appendChild(h('div', { class: 'card-head row' },
      h('div', null,
        h('h2', { id: 'ov-events-title' }, 'Letzte Ereignisse'),
        h('p', { class: 'card-sub' }, 'Ein kurzer Blick auf das, was zuletzt passiert ist.')
      ),
      h('button', { type: 'button', class: 'btn btn-sm btn-ghost', onClick: function () { navigate('logs'); } }, 'Alle Protokolle')
    ));
    if (!evs.length) {
      host.appendChild(h('div', { class: 'empty-state' },
        h('span', { class: 'empty-icon', 'aria-hidden': 'true' }, '🗒'),
        h('strong', null, 'Noch keine Ereignisse'),
        h('span', null, 'Sobald Geräte gekoppelt werden oder Gespräche stattfinden, erscheinen hier Einträge.')
      ));
      return;
    }
    var list = h('div', { class: 'event-list' });
    evs.slice(0, 8).forEach(function (ev) {
      var info = eventInfo(ev);
      list.appendChild(h('div', { class: 'event-row' },
        h('span', { class: 'event-icon ' + (info.tone || ''), 'aria-hidden': 'true' }, info.icon),
        h('div', { class: 'event-body' },
          h('div', { class: 'event-title' }, h('strong', null, info.label), info.description ? ' – ' + info.description : ''),
          info.sub ? h('div', { class: 'event-sub' }, info.sub) : null
        ),
        h('span', { class: 'event-time', title: formatDateTime(ev.created_at) }, formatRelative(ev.created_at))
      ));
    });
    host.appendChild(list);
  }

  function renderOverview() {
    var ov = state.overview;
    if (!ov) return;
    renderHero(ov);
    renderConnectionCard(ov);
    renderPairingOverview(ov);
    renderSystemCard(ov);
    renderLiveDevicesCard(ov);
    renderEventsCard(ov);
    renderSidebarStatus();
    updateStudioDerived();
  }

  async function refreshOverview(silent) {
    if (!state.token || !state.overview && !silent) return;
    if (!state.token) return;
    if (state.overviewPromise) return state.overviewPromise;
    var epoch = state.profileEpoch;
    state.overviewLoading = true;
    state.lastOverviewPoll = Date.now();
    state.overviewPromise = (async function () {
      try {
        var data = await api('/api/admin/overview');
        if (epoch !== state.profileEpoch) return;
        state.serverOk = true;
        state.overview = data;
        if (Array.isArray(data.profiles) && data.profiles.length) {
          applyProfiles(data.profiles, true);
        }
        renderOverview();
        renderLlmStatus();
        renderSmartStatus(state.overview.services ? state.overview.services.groq : state.models.groqStatus);
        renderAsrStatus();
        renderWakeStatus();
        renderHaStatus();
        updateStudioDerived();
        if (state.view === 'devices') renderDevicesView();
      } catch (err) {
        if (err && (err.status === 401 || err.status === 403)) return;
        state.serverOk = false;
        renderSidebarStatus();
        if (!silent) toast('Übersicht konnte nicht aktualisiert werden: ' + errMessage(err), 'err');
      } finally {
        state.overviewLoading = false;
        state.overviewPromise = null;
        state.lastOverviewPoll = Date.now();
      }
    })();
    return state.overviewPromise;
  }

  function scheduleOverviewRefresh(delay) {
    if (state.overviewDebounce) clearTimeout(state.overviewDebounce);
    state.overviewDebounce = setTimeout(function () {
      state.overviewDebounce = null;
      if (state.token && !document.hidden) refreshOverview(true);
    }, delay || 1200);
  }

  async function refreshConfigQuietly() {
    if (!state.token || !state.configLoaded) return;
    var epoch = state.profileEpoch;
    try {
      var data = await api('/api/admin/config');
      if (epoch !== state.profileEpoch) return;
      applyConfig(data, { mode: 'soft' });
    } catch (e) {}
  }

  function tick() {
    $$('.js-countdown').forEach(function (el) {
      var exp = parseFloat(el.getAttribute('data-expires'));
      if (!isFinite(exp)) return;
      el.textContent = countdownLabel(exp);
      if (exp - Date.now() / 1000 <= 0) el.classList.add('expired'); else el.classList.remove('expired');
    });
    if (document.hidden || !state.token) return;
    if (!byId('app') || byId('app').classList.contains('hidden')) return;
    var now = Date.now();
    if (now - state.lastOverviewPoll >= 10000) refreshOverview(true);
    if (state.view === 'logs' && state.logs.auto && now - state.logs.lastAt >= 10000) loadLogs(true);
  }

  /* ------------------------------------------------------------------------
     Charakter & Stimme
     ------------------------------------------------------------------------ */
  function setInputValue(id, value) {
    var el = byId(id);
    if (el) el.value = value === null || value === undefined ? '' : String(value);
  }

  function setSelectValue(id, value, fallback) {
    var el = byId(id);
    if (!el) return;
    var v = value === null || value === undefined ? '' : String(value);
    var found = false;
    for (var i = 0; i < el.options.length; i++) if (el.options[i].value === v) found = true;
    if (!found && fallback !== undefined) v = String(fallback);
    el.value = v;
  }

  function setCharDirty(v) {
    state.charDirty = !!v;
    var el = byId('char-dirty');
    if (el) el.classList.toggle('hidden', !v);
  }

  function setCardDirty(flagName, formId, v) {
    state[flagName] = !!v;
    var form = formId ? byId(formId) : null;
    if (form) {
      var f = $('.js-dirty-flag', form);
      if (f) f.classList.toggle('hidden', !v);
    }
  }

  function setModelsDirty(v) {
    state.modelsDirty = !!v;
    var el = byId('models-dirty');
    if (el) el.classList.toggle('hidden', !v);
  }

  function setWakeDirty(v) {
    state.wakeDirty = !!v;
    var el = byId('wake-dirty');
    if (el) el.classList.toggle('hidden', !v);
  }

  function updateCharOutputs() {
    var rate = num(val('char-rate'), 0.5);
    var motion = num(val('char-head-motion'), 0.8);
    setText('char-rate-out', formatDecimal(rate, 2));
    setText('char-head-motion-out', formatDecimal(motion, 2));
  }

  function populateCharForm() {
    var cfg = state.config;
    if (!cfg) return;
    var pers = cfg.personality || {};
    var display = cfg.display || {};
    setInputValue('char-name', pers.name !== undefined ? pers.name : 'Mateo');
    setInputValue('char-role', pers.role !== undefined ? pers.role : '');
    setInputValue('char-age', pers.age !== undefined && pers.age !== null ? pers.age : '');
    setInputValue('char-origin', pers.origin !== undefined ? pers.origin : '');
    setInputValue('char-language', pers.language !== undefined ? pers.language : 'Deutsch');
    setInputValue('char-traits', pers.traits !== undefined ? pers.traits : '');
    setInputValue('char-greeting', pers.greeting !== undefined ? pers.greeting : '');
    setInputValue('char-system-prompt', pers.system_prompt !== undefined ? pers.system_prompt : '');
    setInputValue('char-rate', clamp(num(pers.rate, 0.5), 0.35, 0.65));
    setInputValue('char-head-motion', clamp(num(pers.head_motion, 0.8), 0, 1));
    var accent = byId('char-accent-spanish'); if (accent) accent.checked = pers.accent_spanish !== false;
    var autoP = byId('char-auto-perspective'); if (autoP) autoP.checked = display.auto_perspective !== false;
    setSelectValue('char-display-mode', display.default_mode || 'face', 'face');
    setSelectValue('char-scene', display.scene || 'living', 'living');
    setSelectValue('char-time-mood', display.time_mood || 'auto', 'auto');
    updateCharOutputs();
    setCharDirty(false);
  }

  function readCharForm() {
    var name = val('char-name').trim();
    if (!name) throw new Error('Bitte gib einen Namen für deinen Companion an.');
    if (name.length > 60) throw new Error('Der Name darf höchstens 60 Zeichen lang sein.');
    var ageRaw = val('char-age').trim();
    var age = parseInt(ageRaw, 10);
    if (!ageRaw || isNaN(age) || age < 1 || age > 200) throw new Error('Bitte gib ein gültiges Alter zwischen 1 und 200 an.');
    var rate = clamp(num(val('char-rate'), 0.5), 0.35, 0.65);
    var motion = clamp(num(val('char-head-motion'), 0.8), 0, 1);
    var displayMode = val('char-display-mode') || 'face';
    var scene = val('char-scene') || 'living';
    var timeMood = val('char-time-mood') || 'auto';
    var autoPerspective = checked('char-auto-perspective');
    return {
      personality: {
        name: name,
        role: val('char-role').trim(),
        age: age,
        origin: val('char-origin').trim(),
        language: val('char-language').trim() || 'Deutsch',
        traits: val('char-traits').trim(),
        greeting: val('char-greeting').trim(),
        system_prompt: val('char-system-prompt').trim(),
        rate: rate,
        accent_spanish: checked('char-accent-spanish'),
        head_motion: motion
      },
      display: {
        default_mode: displayMode,
        auto_perspective: autoPerspective,
        scene: scene,
        time_mood: timeMood
      },
      client_defaults: {
        display_mode: displayMode,
        auto_perspective: autoPerspective
      }
    };
  }

  async function afterConfigSaved(data) {
    var cfg = normalizeConfigResponse(data);
    if (cfg && cfg.personality) {
      applyConfig(cfg, { mode: 'soft' });
    } else {
      await loadConfig(true);
      renderConfigDerived('soft');
    }
  }

  async function saveChar() {
    var btns = $$('.js-char-save');
    var payload;
    try { payload = readCharForm(); }
    catch (err) { toast(errMessage(err), 'err'); return; }
    setBusy(btns, true);
    try {
      var data = await api('/api/admin/config', { method: 'PUT', body: payload });
      state.charDirty = false;
      setCharDirty(false);
      await afterConfigSaved(data);
      toast('Charakter & Stimme wurden gespeichert.', 'ok');
    } catch (err) {
      toast('Speichern fehlgeschlagen: ' + errMessage(err), 'err');
    } finally {
      setBusy(btns, false);
    }
  }

  function resetCharForm() {
    if (!state.config) return;
    populateCharForm();
    toast('Änderungen an Charakter & Stimme verworfen.', 'info');
  }

  function renderVoiceInfo() {
    var cfg = state.config || {};
    var pers = cfg.personality || {};
    setText('char-voice-de', pers.voice || '–');
    setText('char-voice-es', pers.voice_es || '–');
    var tts = state.overview && state.overview.services ? state.overview.services.tts : null;
    var engine = '–';
    if (tts) {
      var voices = tts.voices || {};
      var langs = [];
      if (voices.de) langs.push('Deutsch');
      if (voices.es) langs.push('Spanisch');
      var engineParts = [];
      if (tts.engine) engineParts.push(tts.engine);
      else {
        if (tts.engine_de) engineParts.push(tts.engine_de);
        if (tts.engine_es) engineParts.push(tts.engine_es);
      }
      engine = (engineParts.join(' · ') || 'Lokal') + (langs.length ? ' · verfügbar: ' + langs.join(' + ') : '');
    }
    setText('char-tts-info', engine);
  }

  function renderAvatarGallery() {
    var host = byId('avatar-gallery');
    if (!host) return;
    var cfg = state.config || {};
    var av = cfg.avatar || {};
    var defs = [
      { key: 'face', label: 'Gesicht', fallback: AVATAR_FALLBACK },
      { key: 'poster', label: 'Poster', fallback: AVATAR_FALLBACK },
      { key: 'upper', label: 'Oberkörper', fallback: AVATAR_FALLBACK },
      { key: 'seated', label: 'Sitzend', fallback: AVATAR_FALLBACK },
      { key: 'standing', label: 'Stehend', fallback: AVATAR_FALLBACK },
      { key: 'leaning', label: 'Lässig', fallback: AVATAR_FALLBACK },
      { key: 'side', label: 'Seitlich', fallback: AVATAR_FALLBACK },
      { key: 'shirtless', label: 'Oberkörperfrei', fallback: AVATAR_FALLBACK },
      { key: 'boxers', label: 'Boxershorts', fallback: AVATAR_FALLBACK },
      { key: 'swim', label: 'Badehose', fallback: AVATAR_FALLBACK },
      { key: 'sleep', label: 'Schlafbekleidung', fallback: AVATAR_FALLBACK },
      { key: 'artistic', label: 'Aktstudie', fallback: AVATAR_FALLBACK },
      { key: 'relaxed', label: 'Entspannt', fallback: AVATAR_FALLBACK }
    ];
    clearNode(host);
    defs.forEach(function (d) {
      var path = av[d.key] || '';
      var img = h('img', { alt: d.label + ' – Avatar-Asset von ' + companionName() });
      var fb = h('span', { class: 'avatar-fallback', 'aria-hidden': 'true' }, d.label.charAt(0));
      bindAvatar(img, fb, path || d.fallback, d.fallback, d.label);
      host.appendChild(h('div', { class: 'avatar-tile' },
        h('div', { class: 'avatar-tile-img' }, img, fb),
        h('div', { class: 'avatar-tile-copy' },
          h('div', { class: 'avatar-tile-label' }, d.label),
          h('div', { class: 'avatar-tile-path', title: path || 'Standard' }, path || 'Standard-Asset')
        )
      ));
    });
  }

  function renderWardrobe() {
    var host = byId('wardrobe-outfits');
    if (!host) return;
    var cfg = state.config || {};
    var w = cfg.wardrobe || {};
    var mode = w.mode || 'auto';
    var modeBadge = byId('wardrobe-mode');
    if (modeBadge) {
      modeBadge.textContent = mode === 'auto' ? 'Automatische Auswahl' : (mode === 'manual' ? 'Manuelle Auswahl' : humanizeKind(mode));
      modeBadge.className = 'badge ' + (mode === 'auto' ? 'ok' : 'info');
    }
    var outfits = Array.isArray(w.outfits) ? w.outfits : [];
    clearNode(host);
    if (!outfits.length) {
      host.appendChild(h('div', { class: 'empty-state' },
        h('span', { class: 'empty-icon', 'aria-hidden': 'true' }, '👕'),
        h('strong', null, 'Keine Outfits hinterlegt'),
        h('span', null, 'Sobald der Server Outfits bereitstellt, erscheinen sie hier als Vorschau.')
      ));
      return;
    }
    outfits.forEach(function (o) {
      if (!o || typeof o !== 'object') return;
      var name = o.name || o.id || 'Outfit';
      var img = h('img', { alt: 'Outfit ' + name });
      var fb = h('span', { class: 'avatar-fallback', 'aria-hidden': 'true' }, name.charAt(0).toUpperCase());
      bindAvatar(img, fb, o.image || AVATAR_FALLBACK, AVATAR_FALLBACK, name);
      host.appendChild(h('div', { class: 'wardrobe-item' + (o.available ? ' available' : '') },
        h('div', { class: 'wardrobe-img' }, img, fb),
        h('div', { class: 'wardrobe-copy' },
          h('div', { class: 'wardrobe-name', title: name }, name),
          h('span', { class: 'badge ' + (o.available ? 'ok dot' : 'neutral dot') }, o.available ? 'Verfügbar' : 'Nicht verfügbar')
        )
      ));
    });
  }

  function populateAssistantForm() {
    var cfg = state.config || {};
    var a = cfg.assistant || {};
    var map = {
      'assistant-timers': 'timers_enabled',
      'assistant-reminders': 'reminders_enabled',
      'assistant-shopping': 'shopping_enabled',
      'assistant-calendar': 'calendar_enabled',
      'assistant-weather': 'weather_enabled',
      'assistant-web-research': 'web_research_enabled'
    };
    Object.keys(map).forEach(function (id) {
      var el = byId(id);
      if (el) el.checked = a[map[id]] !== false;
    });
    setInputValue('assistant-esslingen-url', a.esslingen_live_url || '');
    setInputValue('assistant-web-sources', a.web_sources_max !== undefined && a.web_sources_max !== null ? a.web_sources_max : 3);
    setCardDirty('assistantDirty', 'assistant-form', false);
  }

  function readAssistantForm() {
    var url = val('assistant-esslingen-url').trim();
    if (url && !/^https?:\/\/[^\s]+$/i.test(url)) throw new Error('Bitte gib eine gültige URL für Esslingen-Live an (beginnend mit http:// oder https://) oder lasse das Feld leer.');
    var maxRaw = val('assistant-web-sources').trim();
    var maxSources = parseInt(maxRaw, 10);
    if (!maxRaw || isNaN(maxSources) || maxSources < 1 || maxSources > 10) throw new Error('Max. Web-Quellen muss eine ganze Zahl zwischen 1 und 10 sein.');
    return {
      assistant: {
        timers_enabled: checked('assistant-timers'),
        reminders_enabled: checked('assistant-reminders'),
        shopping_enabled: checked('assistant-shopping'),
        calendar_enabled: checked('assistant-calendar'),
        weather_enabled: checked('assistant-weather'),
        web_research_enabled: checked('assistant-web-research'),
        esslingen_live_url: url,
        web_sources_max: maxSources
      }
    };
  }

  async function saveAssistant() {
    var form = byId('assistant-form');
    var btn = form ? $('button[type="submit"]', form) : null;
    var payload;
    try { payload = readAssistantForm(); }
    catch (err) { toast(errMessage(err), 'err'); return; }
    setBusy(btn, true);
    try {
      var data = await api('/api/admin/config', { method: 'PUT', body: payload });
      state.assistantDirty = false;
      await afterConfigSaved(data);
      toast('Alltagsassistent wurde gespeichert.', 'ok');
    } catch (err) {
      toast('Speichern fehlgeschlagen: ' + errMessage(err), 'err');
    } finally {
      setBusy(btn, false);
    }
  }

  function assistantReset() {
    if (!state.config) return;
    populateAssistantForm();
    toast('Änderungen am Alltagsassistenten verworfen.', 'info');
  }

  function profileConfigList() {
    var cfg = state.config || {};
    var list = Array.isArray(cfg.profiles) && cfg.profiles.length ? cfg.profiles : state.profiles;
    return normalizeProfileList(list);
  }

  function populateProfileSettings() {
    var host = byId('profile-settings');
    if (!host) return;
    var list = profileConfigList();
    clearNode(host);
    list.forEach(function (p) {
      var safeId = p.id.replace(/[^a-zA-Z0-9_-]/g, '');
      var nameInput = h('input', { id: 'profile-name-' + safeId, class: 'input', type: 'text', maxlength: '60', autocomplete: 'off', value: p.name, 'data-field': 'name' });
      var levelSel = h('select', { id: 'profile-level-' + safeId, class: 'input', 'data-field': 'level' });
      ['A1', 'A2', 'B1'].forEach(function (lvl) {
        levelSel.appendChild(h('option', { value: lvl, selected: lvl === p.spanish_level }, lvl + (lvl === 'A1' ? ' – Grundlagen' : lvl === 'A2' ? ' – Aufbau' : ' – Fortgeschritten')));
      });
      host.appendChild(h('div', { class: 'profile-setting-row', 'data-profile-id': p.id },
        h('div', { class: 'profile-setting-id' },
          h('span', { class: 'profile-id-badge' }, p.id),
          h('small', null, 'ID fest')
        ),
        h('div', { class: 'field' }, h('label', { for: nameInput.id }, 'Anzeigename'), nameInput),
        h('div', { class: 'field' }, h('label', { for: levelSel.id }, 'Spanisch-Niveau'), levelSel)
      ));
    });
    setCardDirty('profileDirty', 'profile-form', false);
  }

  function readProfileSettings() {
    var host = byId('profile-settings');
    if (!host) throw new Error('Profil-Einstellungen sind nicht verfügbar.');
    var rows = $$('.profile-setting-row', host);
    var list = [];
    rows.forEach(function (row) {
      var id = row.getAttribute('data-profile-id');
      var nameEl = $('[data-field="name"]', row);
      var levelEl = $('[data-field="level"]', row);
      var name = nameEl ? nameEl.value.trim() : '';
      if (!name) throw new Error('Bitte gib für jedes Profil einen Namen an.');
      if (name.length > 60) throw new Error('Profilnamen dürfen höchstens 60 Zeichen lang sein.');
      list.push({ id: id, name: name, spanish_level: levelEl ? levelEl.value : 'A2' });
    });
    if (!list.length) throw new Error('Keine Profile gefunden.');
    return { profiles: list };
  }

  async function saveProfiles() {
    var form = byId('profile-form');
    var btn = form ? $('button[type="submit"]', form) : null;
    var payload;
    try { payload = readProfileSettings(); }
    catch (err) { toast(errMessage(err), 'err'); return; }
    setBusy(btn, true);
    try {
      var data = await api('/api/admin/config', { method: 'PUT', body: payload });
      state.profileDirty = false;
      await afterConfigSaved(data);
      toast('Profilnamen wurden gespeichert.', 'ok');
      scheduleOverviewRefresh(300);
    } catch (err) {
      toast('Speichern fehlgeschlagen: ' + errMessage(err), 'err');
    } finally {
      setBusy(btn, false);
    }
  }

  function profileReset() {
    if (!state.config) return;
    populateProfileSettings();
    toast('Änderungen an den Profilen verworfen.', 'info');
  }

  function resolveMediaUrl(url) {
    var s = String(url || '');
    if (!s) return '';
    if (/^(https?:|blob:|data:)/i.test(s) || s.charAt(0) === '/') return s;
    return '/' + s;
  }

  async function runVoiceTest(lang, btn) {
    var text = val('voice-test-text').trim();
    if (!text) { toast('Bitte gib zuerst einen Testtext ein.', 'err'); return; }
    var other = byId(lang === 'de' ? 'voice-test-es' : 'voice-test-de');
    setBusy([btn, other], true);
    try {
      var data = await api('/api/admin/voice/test', { method: 'POST', body: { text: text, voice: lang } });
      if (!data || !data.url) throw new Error('Der Server hat keine Audiodatei zurückgegeben.');
      var result = byId('voice-test-result');
      var empty = byId('voice-test-empty');
      var audio = byId('voice-test-audio');
      if (empty) empty.classList.add('hidden');
      if (result) result.classList.remove('hidden');
      var badge = byId('voice-result-lang');
      if (badge) { badge.textContent = lang === 'de' ? 'Deutsch' : 'Spanisch'; }
      var metrics = [];
      if (data.duration !== undefined) metrics.push('Dauer ' + formatSeconds(data.duration));
      if (data.tts_ms !== undefined) metrics.push('TTS ' + formatMs(data.tts_ms));
      if (metrics.length === 0 && data.timeline && data.timeline.duration !== undefined) metrics.push('Dauer ' + formatSeconds(data.timeline.duration));
      setText('voice-result-metrics', metrics.join(' · ') || 'Audio erzeugt');
      setText('voice-result-text', 'Gesprochen: „' + (data.text || text) + '“');
      if (audio) {
        audio.src = resolveMediaUrl(data.url);
        try {
          var p = audio.play();
          if (p && typeof p.catch === 'function') p.catch(function () {});
        } catch (e) {}
      }
      toast('Stimmtest wurde erzeugt.', 'ok');
    } catch (err) {
      toast('Stimmtest fehlgeschlagen: ' + errMessage(err), 'err');
    } finally {
      setBusy([btn, other], false);
    }
  }

  /* ------------------------------------------------------------------------
     Aktivierung & Wake Word
     ------------------------------------------------------------------------ */
  function readWakeConfig() {
    var cfg = state.config || {};
    var w = cfg.wake || {};
    var words = WAKE_DEFAULT_WORDS.slice();
    if (Array.isArray(w.words)) {
      words = w.words.map(function (x) { return String(x || '').trim(); }).filter(function (x) { return !!x; });
    } else if (typeof w.words === 'string') {
      words = parseWakeWords(w.words);
    }
    return {
      enabled: w.enabled !== false,
      words: words,
      active_window_s: w.active_window_s !== undefined && w.active_window_s !== null ? w.active_window_s : 25,
      speaker_check: !!w.speaker_check,
      work_mode_default: !!w.work_mode_default
    };
  }

  function splitRawWakeWords(text) {
    return String(text || '').split(/[,;\n]+/).map(function (w) {
      return w.replace(/\s+/g, ' ').trim();
    }).filter(function (w) { return w.length > 0; });
  }

  function dedupeWakeWords(raw) {
    var seen = {};
    var out = [];
    for (var i = 0; i < raw.length; i++) {
      var w = raw[i];
      var key = w.toLowerCase();
      if (seen[key]) continue;
      seen[key] = true;
      out.push(w);
      if (out.length >= 12) break;
    }
    return out;
  }

  function parseWakeWords(text) {
    return dedupeWakeWords(splitRawWakeWords(text));
  }

  function populateWakeForm() {
    var w = readWakeConfig();
    var en = byId('wake-enabled'); if (en) en.checked = w.enabled;
    setInputValue('wake-words', w.words.join(', '));
    setInputValue('wake-window', w.active_window_s);
    var wm = byId('wake-work-mode'); if (wm) wm.checked = w.work_mode_default;
    var sc = byId('wake-speaker-check'); if (sc) sc.checked = w.speaker_check;
    updateWakeWordsPreview();
    setWakeDirty(false);
  }

  function updateWakeWordsPreview() {
    var preview = byId('wake-words-preview');
    var hint = byId('wake-words-hint');
    if (!preview) return;
    var raw = splitRawWakeWords(val('wake-words'));
    var words = dedupeWakeWords(raw);
    clearNode(preview);
    words.forEach(function (word, idx) {
      var rm = h('button', {
        type: 'button', class: 'wake-chip-remove',
        'aria-label': 'Aktivierungswort „' + word + '“ entfernen', title: 'Entfernen'
      }, '×');
      rm.addEventListener('click', function () {
        var next = words.slice();
        next.splice(idx, 1);
        var inp = byId('wake-words');
        if (inp) inp.value = next.join(', ');
        updateWakeWordsPreview();
        setWakeDirty(true);
      });
      preview.appendChild(h('span', { class: 'wake-chip' }, h('span', null, word), rm));
    });
    if (words.length) preview.appendChild(h('span', { class: 'wake-chip-count' }, words.length + ' / 12'));
    if (hint) {
      if (raw.length > 12) {
        hint.textContent = 'Maximal 12 Aktivierungswörter – die ersten 12 werden verwendet.';
        hint.classList.add('warn-text');
      } else {
        hint.textContent = WAKE_HINT_DEFAULT;
        hint.classList.remove('warn-text');
      }
    }
  }

  function readWakeForm() {
    var enabled = checked('wake-enabled');
    var words = parseWakeWords(val('wake-words'));
    if (enabled && words.length === 0) throw new Error('Bitte gib mindestens ein Aktivierungswort an oder deaktiviere die lokalen Aktivierungswörter.');
    var winRaw = val('wake-window').trim();
    var win = parseInt(winRaw, 10);
    if (!winRaw || isNaN(win) || win < 10 || win > 90) throw new Error('Das Gesprächsfenster muss eine ganze Zahl zwischen 10 und 90 Sekunden sein.');
    return {
      wake: {
        enabled: enabled,
        words: words,
        active_window_s: win,
        speaker_check: checked('wake-speaker-check'),
        work_mode_default: checked('wake-work-mode')
      }
    };
  }

  async function saveWake() {
    var btns = $$('.js-wake-save');
    var payload;
    try { payload = readWakeForm(); }
    catch (err) { toast(errMessage(err), 'err'); return; }
    setBusy(btns, true);
    try {
      var data = await api('/api/admin/config', { method: 'PUT', body: payload });
      state.wakeDirty = false;
      setWakeDirty(false);
      await afterConfigSaved(data);
      toast('Aktivierung & Wake Word wurden gespeichert.', 'ok');
    } catch (err) {
      toast('Speichern fehlgeschlagen: ' + errMessage(err), 'err');
    } finally {
      setBusy(btns, false);
    }
  }

  function wakeReset() {
    if (!state.config) return;
    populateWakeForm();
    toast('Änderungen an der Aktivierung verworfen.', 'info');
  }

  function wakeModelLabels(wake) {
    var raw = [];
    if (wake && Array.isArray(wake.models)) raw = wake.models.slice();
    else if (wake && Array.isArray(wake.last_models)) raw = wake.last_models.slice();
    var out = [];
    raw.forEach(function (m) {
      if (m === null || m === undefined) return;
      if (typeof m === 'string') { out.push(m); return; }
      if (typeof m === 'object') {
        var label = m.label || m.name || m.model || m.id || '';
        var lang = m.lang || m.language || m.locale || '';
        if (label && lang) out.push(lang + ': ' + label);
        else if (label) out.push(String(label));
        else if (lang) out.push(String(lang));
      }
    });
    return out;
  }

  function renderWakeStatus() {
    var box = byId('wake-status-box');
    var chip = byId('wake-page-chip');
    var wake = state.overview && state.overview.services ? state.overview.services.wake : null;
    var badgeClass = 'badge neutral dot';
    var badgeText = 'Status nicht verfügbar';
    var ok = false;
    var errorText = '';
    var models = [];
    if (wake) {
      ok = !!wake.ok;
      errorText = wake.error ? String(wake.error) : '';
      models = wakeModelLabels(wake);
      if (ok) { badgeClass = 'badge ok dot'; badgeText = 'Bereit (Deutsch + Spanisch)'; }
      else if (errorText) { badgeClass = 'badge err dot'; badgeText = 'Fehler'; }
      else { badgeClass = 'badge warn dot'; badgeText = wake.models_ready === false ? 'Modelle fehlen' : 'Nicht bereit'; }
    }
    if (chip) { chip.className = badgeClass; chip.textContent = badgeText; }
    if (!box) return;
    clearNode(box);
    var head = h('div', { class: 'status-head' },
      h('span', { class: 'status-dot ' + (ok ? 'ok' : (errorText ? 'err' : 'warn')) }),
      h('span', null, ok ? 'Lokale Aktivierung ist bereit' : (errorText ? 'Aktivierung meldet einen Fehler' : 'Lokale Aktivierung ist noch nicht bereit'))
    );
    box.appendChild(head);
    if (!wake) {
      box.appendChild(h('p', { class: 'hint' }, 'Der Server liefert derzeit keinen Status für die Wake-Word-Erkennung. Prüfe die Serverversion oder aktualisiere die Übersicht.'));
      return;
    }
    box.appendChild(h('div', { class: 'status-line' },
      h('span', { class: 'status-key' }, 'Engine'),
      h('span', { class: 'status-val' }, wake.engine || 'VAD + Whisper (lokal)')
    ));
    var modelsLine = h('div', { class: 'status-line' },
      h('span', { class: 'status-key' }, 'Modelle'),
      h('div', { class: 'status-val' }, models.length
        ? h('div', { class: 'san-list' }, models.map(function (m) { return h('span', { class: 'san-chip' }, m); }))
        : 'Keine Modelle gemeldet')
    );
    box.appendChild(modelsLine);
    if (wake.models_ready === false && !errorText) {
      box.appendChild(h('div', { class: 'status-line' },
        h('span', { class: 'status-key' }, 'Hinweis'),
        h('span', { class: 'status-val err' }, 'Die lokalen Sprachmodelle sind noch nicht geladen.')
      ));
    }
    if (errorText) {
      box.appendChild(h('div', { class: 'status-line' },
        h('span', { class: 'status-key' }, 'Letzter Fehler'),
        h('span', { class: 'status-val err' }, errorText)
      ));
    }
    if (state.config && state.config.wake) {
      var wc = readWakeConfig();
      box.appendChild(h('div', { class: 'status-line' },
        h('span', { class: 'status-key' }, 'Konfiguration'),
        h('span', { class: 'status-val' }, (wc.enabled ? 'Aktiviert' : 'Deaktiviert') + ' · ' + wc.words.length + ' Aktivierungswort' + (wc.words.length === 1 ? '' : 'er') + ' · ' + wc.active_window_s + ' s')
      ));
    }
  }

  /* ------------------------------------------------------------------------
     Home Assistant (optional, standardmäßig nur lesend)
     ------------------------------------------------------------------------ */
  function setInlineResult(id, kind, title, text, extra) {
    var box = byId(id);
    if (!box) return;
    clearNode(box);
    box.className = 'inline-result' + (kind ? ' ' + kind : '');
    box.classList.remove('hidden');
    if (title) box.appendChild(h('div', { class: 'result-title' }, title));
    if (text instanceof Node) box.appendChild(text);
    else if (text) box.appendChild(h('div', { class: 'result-quote' }, String(text)));
    if (extra) {
      if (extra instanceof Node) box.appendChild(extra);
      else box.appendChild(h('div', { class: 'hint field-gap' }, String(extra)));
    }
  }

  function hideInlineResult(id) {
    var box = byId(id);
    if (!box) return;
    clearNode(box);
    box.classList.add('hidden');
    box.className = 'inline-result hidden';
  }

  function populateHaForm() {
    var cfg = state.config || {};
    var ha = cfg.home_assistant || {};
    var en = byId('ha-enabled'); if (en) en.checked = !!ha.enabled;
    setInputValue('ha-url', ha.url || '');
    var ctrl = byId('ha-allow-control'); if (ctrl) ctrl.checked = !!ha.allow_control;
    var allowed = byId('ha-allowed-entities'); if (allowed) allowed.value = (Array.isArray(ha.allowed_entities) ? ha.allowed_entities : []).join(', ');
    setInputValue('ha-weather-entity', ha.weather_entity || '');
    var tok = byId('ha-token'); if (tok) tok.value = '';
    state.home.clearToken = false;
    updateHaTokenUI();
    updateHaAccessNote();
    setCardDirty('haDirty', 'ha-form', false);
  }

  function updateHaTokenUI() {
    var cfg = state.config || {};
    var ha = cfg.home_assistant || {};
    var isSet = !!ha.token_set;
    var clearing = !!state.home.clearToken;
    var input = byId('ha-token');
    var btn = byId('ha-clear-token-btn');
    var hint = byId('ha-token-state');
    if (input) input.placeholder = clearing ? 'Wird beim Speichern entfernt' : (isSet ? 'gesetzt – leer lassen zum Behalten' : 'Nicht gesetzt');
    if (btn) {
      btn.classList.toggle('hidden', !isSet && !clearing);
      btn.textContent = clearing ? 'Rückgängig' : 'Entfernen';
    }
    if (hint) {
      if (clearing) hint.textContent = 'Der gespeicherte Token wird beim Speichern entfernt. Die Verbindung bleibt ohne Token inaktiv.';
      else if (isSet) hint.textContent = 'Ein Token ist gespeichert. Leer lassen, um ihn zu behalten, oder einen neuen Token eingeben, um ihn zu ersetzen.';
      else hint.textContent = 'Erstelle den Token in Home Assistant unter „Profil → Sicherheit → Long-Lived Access Tokens“.';
    }
  }

  function updateHaAccessNote() {
    var allowed = checked('ha-allow-control');
    var note = byId('ha-access-note');
    var noteText = byId('ha-access-note-text');
    var icon = byId('ha-note-icon');
    var accessMode = byId('ha-access-mode');
    var controlMode = byId('ha-control-mode');
    if (note) note.classList.toggle('allow-control', allowed);
    if (icon) icon.textContent = allowed ? '⚠' : '🛡';
    if (noteText) {
      clearNode(noteText);
      if (allowed) {
        noteText.appendChild(h('strong', null, 'Steuerung erlaubt – Mateo kann nach ausdrücklicher Bestätigung freigegebene Geräte schalten.'));
        noteText.appendChild(document.createTextNode(' Bestehende Automatisierungen werden nicht verändert. Ohne deine ausdrückliche Bestätigung bleibt jede Aktion aus.'));
      } else {
        noteText.appendChild(h('strong', null, 'Nur lesender Zugriff – bestehende Automatisierungen werden nicht verändert.'));
        noteText.appendChild(document.createTextNode(' Diese Oberfläche sendet keine Steuerungsbefehle und schaltet keine Geräte. Mateo fragt Zustände ausschließlich dann ab, wenn sie für ein Gespräch relevant sind.'));
      }
    }
    if (accessMode) accessMode.textContent = allowed ? 'Lesen & Steuerung (mit Bestätigung)' : 'Nur lesend';
    if (controlMode) controlMode.textContent = allowed ? 'Nur nach ausdrücklicher Bestätigung' : 'Nicht Teil dieser Oberfläche';
  }

  function readHaForm() {
    var enabled = checked('ha-enabled');
    var url = val('ha-url').trim().replace(/\/+$/, '');
    var token = val('ha-token').trim();
    var allow = checked('ha-allow-control');
    var clearing = !!state.home.clearToken;
    var cfg = state.config || {};
    var ha = cfg.home_assistant || {};
    var tokenSet = !!ha.token_set;
    if (enabled) {
      if (!url) throw new Error('Bitte gib die URL deiner Home-Assistant-Instanz an.');
      if (!/^https?:\/\/[^\s]+$/i.test(url)) throw new Error('Bitte gib eine gültige Home-Assistant-URL an (beginnend mit http:// oder https://).');
      if (clearing && !token) throw new Error('Bitte gib einen neuen Token ein oder deaktiviere Home Assistant, bevor du den Token entfernst.');
      if (!tokenSet && !token) throw new Error('Bitte gib einen Long-Lived Access Token an.');
    } else if (clearing && token) {
      clearing = false;
    }
    var allowedRaw = val('ha-allowed-entities');
    var allowed = allowedRaw.split(/[\n,;]+/).map(function (x) { return x.trim().toLowerCase(); }).filter(Boolean);
    var forbidden = { lock: 1, alarm_control_panel: 1, camera: 1, cover: 1, siren: 1, valve: 1, water_heater: 1 };
    for (var i = 0; i < allowed.length; i++) {
      var dom = allowed[i].split('.')[0];
      if (forbidden[dom]) throw new Error('Sicherheitskritische Entität nicht erlaubt: ' + allowed[i]);
      if (!/^[a-z0-9_]+\.[a-z0-9_]+$/.test(allowed[i])) throw new Error('Ungültige Entitäts-ID: ' + allowed[i]);
      if (allow && dom !== 'light' && dom !== 'sensor' && dom !== 'binary_sensor' && dom !== 'weather' && dom !== 'climate' && dom !== 'person' && dom !== 'device_tracker' && dom !== 'switch' && dom !== 'sun' && dom !== 'input_boolean' && dom !== 'input_number') throw new Error('Nicht unterstützte Entitätsart: ' + allowed[i]);
    }
    var weather = val('ha-weather-entity').trim().toLowerCase();
    if (weather && !/^weather\.[a-z0-9_]+$/.test(weather)) throw new Error('Wetter-Entität muss mit weather. beginnen.');
    var payload = {
      home_assistant: {
        enabled: enabled,
        url: url,
        allow_control: allow,
        token: token,
        clear_token: clearing,
        allowed_entities: allowed,
        weather_entity: weather
      }
    };
    return payload;
  }

  async function testHa(btn) {
    var url = val('ha-url').trim().replace(/\/+$/, '');
    if (!url) { toast('Bitte gib zuerst die Home-Assistant-URL ein.', 'err'); return; }
    var body = { url: url };
    var token = val('ha-token').trim();
    if (token) body.token = token;
    setBusy(btn, true);
    hideInlineResult('ha-test-result');
    try {
      var data = await api('/api/admin/ha/test', { method: 'POST', body: body });
      if (data && data.ok) {
        setInlineResult('ha-test-result', 'ok', 'Verbindung erfolgreich', data.message ? 'Antwort: ' + data.message : 'Home Assistant ist erreichbar.', data.url ? 'URL: ' + data.url : '');
        toast('Home-Assistant-Verbindung erfolgreich.', 'ok');
      } else {
        var msg = (data && (data.error || data.message)) || 'Home Assistant hat nicht geantwortet.';
        setInlineResult('ha-test-result', 'err', 'Verbindung fehlgeschlagen', msg);
        toast('Home-Assistant-Test fehlgeschlagen: ' + msg, 'err');
      }
    } catch (err) {
      setInlineResult('ha-test-result', 'err', 'Verbindung fehlgeschlagen', errMessage(err));
      toast('Home-Assistant-Test fehlgeschlagen: ' + errMessage(err), 'err');
    } finally {
      setBusy(btn, false);
    }
  }

  async function saveHa() {
    var btn = byId('ha-save-btn');
    var payload;
    try { payload = readHaForm(); }
    catch (err) { toast(errMessage(err), 'err'); return; }
    setBusy(btn, true);
    try {
      var data = await api('/api/admin/config', { method: 'PUT', body: payload });
      state.haDirty = false;
      state.home.clearToken = false;
      await afterConfigSaved(data);
      hideInlineResult('ha-test-result');
      toast('Home-Assistant-Einstellungen wurden gespeichert.', 'ok');
      state.home.loaded = false;
      loadHaEntities(true);
    } catch (err) {
      toast('Speichern fehlgeschlagen: ' + errMessage(err), 'err');
    } finally {
      setBusy(btn, false);
    }
  }

  function resetHaForm() {
    if (!state.config) return;
    populateHaForm();
    hideInlineResult('ha-test-result');
    toast('Änderungen an Home Assistant verworfen.', 'info');
  }

  function renderHaStatus() {
    var ov = state.overview;
    var svc = ov && ov.services ? ov.services.home_assistant : null;
    var cfg = state.config || {};
    var ha = cfg.home_assistant || {};
    var chip = byId('ha-page-chip');
    var box = byId('ha-status-box');
    var enabled = !!(svc && svc.enabled);
    if (chip) {
      if (!svc) { chip.className = 'badge neutral dot'; chip.textContent = 'Status nicht verfügbar'; }
      else if (enabled) { chip.className = 'badge warn dot'; chip.textContent = 'Aktiviert'; }
      else { chip.className = 'badge neutral dot'; chip.textContent = 'Deaktiviert'; }
    }
    if (!box) return;
    clearNode(box);
    if (!svc) {
      box.appendChild(h('div', { class: 'status-head' }, h('span', { class: 'status-dot' }), h('span', null, 'Kein Status verfügbar')));
      box.appendChild(h('p', { class: 'hint' }, 'Der Server liefert derzeit keine Home-Assistant-Informationen.'));
      return;
    }
    var test = svc.test;
    var testTxt = null;
    if (test && typeof test === 'object') {
      if (test.ok === true) testTxt = 'Erfolgreich' + (test.message ? ' – ' + test.message : '');
      else if (test.ok === false) testTxt = 'Fehlgeschlagen' + ((test.error || test.message) ? ' – ' + (test.error || test.message) : '');
    } else if (typeof test === 'boolean') testTxt = test ? 'Erfolgreich' : 'Fehlgeschlagen';
    else if (typeof test === 'string' && test) testTxt = test;
    box.appendChild(h('div', { class: 'status-head' },
      h('span', { class: 'status-dot ' + (enabled ? (ha.allow_control ? 'warn' : 'ok') : 'offline') }),
      h('span', null, enabled ? 'Home Assistant ist aktiviert' : 'Home Assistant ist deaktiviert')
    ));
    box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'Aktivierung'), h('span', { class: 'status-val ' + (enabled ? 'ok' : '') }, enabled ? 'Aktiv' : 'Deaktiviert')));
    box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'URL'), h('span', { class: 'status-val ' + (svc.url_set ? 'ok' : 'err') }, svc.url_set ? 'Gesetzt' : 'Nicht gesetzt')));
    box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'Token'), h('span', { class: 'status-val ' + (ha.token_set ? 'ok' : 'err') }, ha.token_set ? 'Gespeichert' : 'Nicht gesetzt')));
    box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'Zugriff'), h('span', { class: 'status-val ' + (ha.allow_control ? '' : 'ok') }, ha.allow_control ? 'Lesen & Steuerung (mit Bestätigung)' : 'Nur lesend')));
    if (testTxt) box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'Letzter Test'), h('span', { class: 'status-val ' + (testTxt.indexOf('Erfolgreich') === 0 ? 'ok' : 'err') }, testTxt)));
    if (!enabled) box.appendChild(h('p', { class: 'hint' }, 'Aktiviere die Anbindung und speichere, damit Mateo Hauszustände lesen kann. Ohne Aktivierung bleibt die Verbindung aus.'));
    else if (ha.allow_control) box.appendChild(h('p', { class: 'hint' }, 'Steuerung erlaubt – Mateo kann nach ausdrücklicher Bestätigung freigegebene Geräte schalten.'));
    else box.appendChild(h('p', { class: 'hint' }, 'Nur lesender Zugriff – bestehende Automatisierungen werden nicht verändert.'));
  }

  function normalizeHaEntities(raw) {
    var out = [];
    if (!Array.isArray(raw)) return out;
    raw.forEach(function (e) {
      if (!e || typeof e !== 'object') return;
      var attrs = e.attributes && typeof e.attributes === 'object' ? e.attributes : {};
      var id = String(e.entity_id || e.id || '');
      var name = String(e.name || e.friendly_name || attrs.friendly_name || id);
      var domain = String(e.domain || id.split('.')[0] || '');
      var stVal = e.state !== undefined && e.state !== null ? String(e.state) : '';
      var unit = String(e.unit || e.unit_of_measurement || attrs.unit_of_measurement || '');
      out.push({ id: id, name: name, domain: domain, state: stVal, unit: unit });
    });
    out.sort(function (a, b) {
      if (a.domain !== b.domain) return a.domain < b.domain ? -1 : 1;
      return a.name.toLowerCase() < b.name.toLowerCase() ? -1 : (a.name.toLowerCase() > b.name.toLowerCase() ? 1 : 0);
    });
    return out;
  }

  async function loadHaEntities(silent) {
    var cfg = state.config || {};
    var ha = cfg.home_assistant || {};
    var epoch = state.profileEpoch;
    if (!ha.enabled) {
      state.home.entities = [];
      state.home.error = null;
      state.home.loaded = true;
      state.home.loading = false;
      if (state.view === 'home') renderHaEntities();
      return;
    }
    if (state.home.loading) return;
    state.home.loading = true;
    state.home.error = null;
    if (state.view === 'home') renderHaEntities();
    try {
      var data = await api('/api/admin/ha/entities');
      if (epoch !== state.profileEpoch) return;
      var list = data && Array.isArray(data.entities) ? data.entities : [];
      state.home.entities = normalizeHaEntities(list);
      state.home.error = data && data.error ? String(data.error) : null;
      state.home.loaded = true;
    } catch (err) {
      if (err && (err.status === 401 || err.status === 403)) return;
      state.home.entities = [];
      state.home.error = errMessage(err);
      state.home.loaded = true;
      if (!silent) toast('Entitäten konnten nicht geladen werden: ' + errMessage(err), 'err');
    } finally {
      state.home.loading = false;
      if (state.view === 'home' && epoch === state.profileEpoch) renderHaEntities();
    }
  }

  function renderHaEntities() {
    var host = byId('ha-entities');
    if (!host) return;
    var cfg = state.config || {};
    var ha = cfg.home_assistant || {};
    var count = byId('ha-entity-count');
    clearNode(host);
    if (!ha.enabled) {
      if (count) count.textContent = 'Deaktiviert';
      host.appendChild(h('div', { class: 'empty-state' },
        h('span', { class: 'empty-icon', 'aria-hidden': 'true' }, '🏠'),
        h('strong', null, 'Home Assistant ist deaktiviert'),
        h('span', null, 'Aktiviere die Anbindung oben, gib URL und Token an und speichere. Danach erscheinen hier die lesbaren Entitäten.')
      ));
      return;
    }
    if (state.home.loading && !state.home.loaded) {
      if (count) count.textContent = 'Wird geladen …';
      host.appendChild(h('div', { class: 'loading-state' }, h('span', { class: 'spinner' }), 'Entitäten werden geladen …'));
      return;
    }
    if (state.home.error) {
      if (count) count.textContent = 'Nicht verfügbar';
      host.appendChild(h('div', { class: 'empty-state' },
        h('span', { class: 'empty-icon', 'aria-hidden': 'true' }, '⚠'),
        h('strong', null, 'Entitäten konnten nicht geladen werden'),
        h('span', null, state.home.error)
      ));
      return;
    }
    var query = val('ha-entity-search').trim().toLowerCase();
    var all = state.home.entities;
    var filtered = all.filter(function (e) {
      if (!query) return true;
      return (e.name + ' ' + e.id + ' ' + e.domain + ' ' + e.state).toLowerCase().indexOf(query) !== -1;
    });
    if (count) count.textContent = all.length ? (filtered.length + ' von ' + all.length + ' Entitäten' + (query ? ' (gefiltert)' : '') + ' · nur lesend') : 'Keine Entitäten gefunden';
    if (!all.length) {
      host.appendChild(h('div', { class: 'empty-state' },
        h('span', { class: 'empty-icon', 'aria-hidden': 'true' }, '📡'),
        h('strong', null, 'Keine Entitäten gemeldet'),
        h('span', null, 'Home Assistant ist erreichbar, hat aber keine passenden Entitäten zurückgegeben.')
      ));
      return;
    }
    host.appendChild(h('div', { class: 'entity-row entity-head' },
      h('span', null, 'Entität'), h('span', null, 'Bereich'), h('span', null, 'Zustand')
    ));
    if (!filtered.length) {
      host.appendChild(h('div', { class: 'empty-state' }, h('strong', null, 'Keine Treffer'), h('span', null, 'Keine Entität passt zu „' + val('ha-entity-search').trim() + '“.')));
      return;
    }
    filtered.forEach(function (e) {
      host.appendChild(h('div', { class: 'entity-row' },
        h('div', { class: 'entity-main' },
          h('div', { class: 'entity-name', title: e.name }, e.name, e.approved ? h('span', { class: 'badge ok', style: 'margin-left:6px' }, 'freigegeben') : null),
          h('div', { class: 'entity-id', title: e.id }, e.id || '–', e.controllable ? h('span', { class: 'badge', style: 'margin-left:6px' }, 'steuerbar') : null)
        ),
        h('div', { class: 'entity-domain' }, e.domain || '–'),
        h('div', { class: 'entity-state' }, e.state || '–', e.unit ? h('span', { class: 'entity-unit' }, e.unit) : null)
      ));
    });
  }

  /* ------------------------------------------------------------------------
     KI-Modelle: LLM, Vision, Server-Video & ASR
     ------------------------------------------------------------------------ */
  function normalizeModelEntries(raw) {
    var out = [];
    if (!Array.isArray(raw)) return out;
    raw.forEach(function (m) {
      if (m === null || m === undefined) return;
      if (typeof m === 'string') {
        var id = m.trim();
        if (id) out.push({ id: id, label: id });
      } else if (typeof m === 'object') {
        var mid = String(m.id || m.model || m.name || m.key || '').trim();
        if (!mid) return;
        var label = String(m.label || m.display_name || m.title || m.name || mid).trim();
        out.push({ id: mid, label: label || mid });
      }
    });
    return out;
  }

  function mergeModelLists() {
    var a = [];
    var ov = state.overview;
    if (ov && ov.services && ov.services.llm && Array.isArray(ov.services.llm.available)) a = a.concat(normalizeModelEntries(ov.services.llm.available));
    a = a.concat(state.models.available || []);
    var seen = {};
    var out = [];
    a.forEach(function (m) {
      if (seen[m.id]) return;
      seen[m.id] = true;
      out.push(m);
    });
    return out;
  }

  function renderLlmModelOptions() {
    var dl = byId('llm-model-list');
    if (!dl) return;
    clearNode(dl);
    mergeModelLists().forEach(function (m) {
      dl.appendChild(h('option', { value: m.id, label: m.label && m.label !== m.id ? m.label : null }));
    });
  }

  function updateSecretUi(kind) {
    var cfg = state.config || {};
    var isSet = false;
    var clearing = false;
    var input, btn, hint;
    if (kind === 'llm') {
      isSet = !!(cfg.llm && cfg.llm.api_key_set);
      clearing = !!state.models.clearLlmKey;
      input = byId('llm-api-key'); btn = byId('llm-clear-key-btn'); hint = byId('llm-key-state');
      if (input) input.placeholder = clearing ? 'Wird beim Speichern entfernt' : (isSet ? 'gesetzt – leer lassen zum Behalten' : 'Nicht gesetzt');
      if (btn) { btn.classList.toggle('hidden', !isSet && !clearing); btn.textContent = clearing ? 'Rückgängig' : 'Entfernen'; }
      if (hint) {
        if (clearing) hint.textContent = 'Der gespeicherte API-Schlüssel wird beim Speichern entfernt.';
        else if (isSet) hint.textContent = 'Ein API-Schlüssel ist gespeichert. Leer lassen, um ihn zu behalten, oder einen neuen Wert eingeben.';
        else hint.textContent = 'Für lokale Endpunkte ist kein Schlüssel nötig.';
      }
    } else {
      isSet = !!(cfg.vision && cfg.vision.api_key_set);
      clearing = !!state.models.clearVisionKey;
      input = byId('vision-api-key'); btn = byId('vision-clear-key-btn'); hint = byId('vision-key-state');
      if (input) input.placeholder = clearing ? 'Wird beim Speichern entfernt' : (isSet ? 'gesetzt – leer lassen zum Behalten' : 'Nicht gesetzt');
      if (btn) { btn.classList.toggle('hidden', !isSet && !clearing); btn.textContent = clearing ? 'Rückgängig' : 'Entfernen'; }
      if (hint) {
        if (clearing) hint.textContent = 'Der gespeicherte Vision-API-Schlüssel wird beim Speichern entfernt.';
        else if (isSet) hint.textContent = 'Ein Vision-API-Schlüssel ist gespeichert. Leer lassen, um ihn zu behalten.';
        else hint.textContent = 'Meist genügt ein lokales Vision-Modell in LM Studio.';
      }
    }
    if (kind === 'smart') {
      isSet = !!(cfg.smart && cfg.smart.api_key_set);
      clearing = !!state.models.clearSmartKey;
      input = byId('smart-api-key'); btn = byId('smart-clear-key-btn'); hint = byId('smart-key-state');
      if (input) input.placeholder = clearing ? 'Wird beim Speichern entfernt' : (isSet ? 'gesetzt – leer lassen zum Behalten' : 'Nicht gesetzt');
      if (btn) { btn.classList.toggle('hidden', !isSet && !clearing); btn.textContent = clearing ? 'Rückgängig' : 'Entfernen'; }
      if (hint) {
        if (clearing) hint.textContent = 'Der gespeicherte GroqCloud-Schlüssel wird beim Speichern entfernt; MATEO SMART fällt dann auf lokal zurück.';
        else if (isSet) hint.textContent = 'Ein GroqCloud-API-Schlüssel ist geschützt serverseitig gespeichert (maskiert, nie im Client/Log/Git). Leer lassen, um ihn zu behalten, oder einen neuen Wert eingeben.';
        else hint.textContent = 'Der GroqCloud-API-Schlüssel wird ausschließlich geschützt serverseitig gespeichert und maskiert eingegeben.';
      }
    }
  }

  function populateModelsForm() {
    var cfg = state.config || {};
    var llm = cfg.llm || {};
    var vision = cfg.vision || {};
    var sv = cfg.server_video || {};
    var smart = cfg.smart || {};
    setSelectValue('llm-provider', llm.provider || 'lmstudio', 'lmstudio');
    setInputValue('llm-base-url', llm.base_url || '');
    applyLlmProviderPreset();
    setInputValue('llm-model', llm.model || '');
    setInputValue('llm-temperature', llm.temperature !== undefined && llm.temperature !== null ? llm.temperature : 0.7);
    setInputValue('llm-max-tokens', llm.max_tokens !== undefined && llm.max_tokens !== null ? llm.max_tokens : 260);
    var autoStart = byId('llm-auto-start'); if (autoStart) autoStart.checked = llm.auto_start_lmstudio !== false;
    var consent = byId('llm-external-consent'); if (consent) consent.checked = !!llm.external_consent;
    setInputValue('llm-api-key', '');
    state.models.clearLlmKey = false;
    updateSecretUi('llm');

    var ven = byId('vision-enabled'); if (ven) ven.checked = !!vision.enabled;
    setInputValue('vision-base-url', vision.base_url || '');
    setInputValue('vision-model', vision.model || '');
    setInputValue('vision-api-key', '');
    state.models.clearVisionKey = false;
    updateSecretUi('vision');

    var sve = byId('sv-enabled'); if (sve) sve.checked = sv.enabled !== false;
    var svh = byId('sv-prefer-hw'); if (svh) svh.checked = sv.prefer_hardware !== false;

    setSelectValue('smart-mode', smart.mode || 'local', 'local');
    setInputValue('smart-model', smart.model || 'openai/gpt-oss-120b');
    setInputValue('smart-asr-model', smart.asr_model || 'whisper-large-v3-turbo');
    setInputValue('smart-temperature', smart.temperature !== undefined && smart.temperature !== null ? smart.temperature : 0.65);
    setInputValue('smart-max-tokens', smart.max_tokens !== undefined && smart.max_tokens !== null ? smart.max_tokens : 220);
    setSelectValue('smart-reasoning-effort', smart.reasoning_effort || 'low', 'low');
    setInputValue('smart-tts-tempo', smart.tts_tempo !== undefined && smart.tts_tempo !== null ? smart.tts_tempo : 1.0);
    var sconsent = byId('smart-external-consent'); if (sconsent) sconsent.checked = !!smart.external_consent;
    setInputValue('smart-api-key', '');
    state.models.clearSmartKey = false;
    updateSecretUi('smart');
    renderSmartModelOptions();
    hideInlineResult('smart-test-result');
    renderSmartStatus(state.models.groqStatus);

    renderLlmModelOptions();
    hideInlineResult('llm-test-result');
    setModelsDirty(false);
  }

  function renderSmartModelOptions() {
    var dl = byId('smart-model-list');
    if (!dl) return;
    clearNode(dl);
    var seen = {};
    (state.models.groqModels || []).forEach(function (id) {
      if (!id || seen[id]) return;
      seen[id] = true;
      dl.appendChild(h('option', { value: id }));
    });
  }

  function renderSmartStatus(st) {
    var box = byId('groq-status-box');
    var chip = byId('smart-status-chip');
    if (!box) return;
    st = st || (state.overview && state.overview.services ? state.overview.services.groq : null);
    if (!st) {
      if (chip) { chip.className = 'badge neutral dot'; chip.textContent = 'Unbekannt'; }
      clearNode(box);
      box.appendChild(h('div', { class: 'status-head' }, h('span', { class: 'status-dot' }), h('span', null, 'Noch kein GroqCloud-Status geladen')));
      return;
    }
    var configuredSmart = st.configured_mode === 'smart';
    var active = !!st.active;
    var tone = active ? 'ok' : (configuredSmart ? 'warn' : 'neutral');
    if (chip) {
      chip.className = 'badge ' + tone + ' dot';
      chip.textContent = active ? 'MATEO SMART' : (configuredSmart ? 'SMART → LOKAL' : 'MATEO LOCAL');
    }
    clearNode(box);
    var headText = active ? 'MATEO SMART aktiv – GroqCloud (Free-Tier)' : 'MATEO LOCAL aktiv – Ollama / faster-whisper / Piper';
    if (configuredSmart && !active) headText = 'MATEO SMART konfiguriert, aber lokal aktiv' + (st.reason_text ? ': ' + st.reason_text : '');
    box.appendChild(h('div', { class: 'status-head' },
      h('span', { class: 'status-dot ' + (active ? 'ok' : (configuredSmart ? 'warn' : '')) }),
      h('span', null, headText)
    ));
    box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'Betriebsmodus'), h('span', { class: 'status-val ' + (active ? 'ok' : '') }, st.label || (active ? 'MATEO SMART' : 'MATEO LOCAL'))));
    box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'API-Schlüssel'), h('span', { class: 'status-val ' + (st.api_key_set ? 'ok' : 'err') }, st.api_key_set ? 'gespeichert (maskiert, nur serverseitig)' : 'nicht gesetzt')));
    box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'Externe Freigabe'), h('span', { class: 'status-val ' + (st.external_consent ? 'ok' : 'err') }, st.external_consent ? 'erteilt – gebunden an api.groq.com' : 'nicht erteilt – keine externen Aufrufe')));
    var modelAvailable = st.models_cached && st.models_cached.preferred_available;
    var availText = modelAvailable === true ? 'GPT-OSS 120B verfügbar' : (modelAvailable === false ? 'GPT-OSS 120B nicht in Modellliste' : 'noch nicht geprüft');
    box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'Sprachmodell'), h('span', { class: 'status-val' }, (st.selected_model || st.model || '–') + ' · ' + availText)));
    box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'Spracherkennung'), h('span', { class: 'status-val' }, (st.asr_model || 'whisper-large-v3-turbo') + ' · automatische DE/ES-Erkennung')));
    box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'Sprechtempo'), h('span', { class: 'status-val' }, 'Piper natural: ' + (st.tts_tempo !== undefined ? String(st.tts_tempo).replace('.', ',') : '1,0') + ' · lokal: eigene Einstellung')));
    var usage = st.usage || {};
    var day = usage.daily || {};
    var total = usage.total || {};
    var limit = usage.limits || {};
    box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'Heute'), h('span', { class: 'status-val' }, (day.requests || 0) + ' Anfragen (Chat ' + (day.chat_requests || 0) + ' · ASR ' + (day.asr_requests || 0) + ' · Modelle ' + (day.model_requests || 0) + ') · Fehler ' + (day.errors || 0) + ' · Fallback LLM ' + (day.fallbacks_llm || 0) + ' / ASR ' + (day.fallbacks_asr || 0) + ' · Quota-Fehler ' + (day.quota_errors || 0))));
    box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'Tokens'), h('span', { class: 'status-val' }, 'Heute ' + (day.total_tokens || 0) + (usage.tokens_estimated ? ' (geschätzt)' : '') + ' · Gesamt ' + (total.total_tokens || 0) + ' · Anfragen gesamt ' + (total.requests || 0))));
    var quotaParts = [];
    if (limit.remaining_requests !== undefined || limit.limit_requests !== undefined) {
      quotaParts.push('Requests/Tag ' + (limit.remaining_requests !== undefined ? limit.remaining_requests : '–') + ' / ' + (limit.limit_requests !== undefined ? limit.limit_requests : '–') + (limit.reset_requests ? ' (Reset in ' + limit.reset_requests + ')' : ''));
    }
    if (limit.remaining_tokens !== undefined || limit.limit_tokens !== undefined) {
      quotaParts.push('Tokens/Minute ' + (limit.remaining_tokens !== undefined ? limit.remaining_tokens : '–') + ' / ' + (limit.limit_tokens !== undefined ? limit.limit_tokens : '–') + (limit.reset_tokens ? ' (Reset in ' + limit.reset_tokens + ')' : ''));
    }
    if (limit.remaining_audio_seconds !== undefined || limit.limit_audio_seconds !== undefined) {
      quotaParts.push('Audio-Sekunden ' + (limit.remaining_audio_seconds !== undefined ? limit.remaining_audio_seconds : '–') + ' / ' + (limit.limit_audio_seconds !== undefined ? limit.limit_audio_seconds : '–'));
    }
    box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'Kontingent'), h('span', { class: 'status-val' }, quotaParts.length ? quotaParts.join(' · ') : 'Noch keine Live-Header – „GroqCloud-Verbindung testen“ oder Gespräch ausführen.')));
    if (st.cooldown_remaining_s && st.cooldown_remaining_s > 0) {
      box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'Pause'), h('span', { class: 'status-val warn' }, 'GroqCloud pausiert noch ' + Math.ceil(st.cooldown_remaining_s) + ' s (automatischer lokaler Fallback aktiv)')));
    }
    if (usage.last_error) {
      box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'Letzter Fehler'), h('span', { class: 'status-val err' }, String(usage.last_error))));
    }
    if (st.free_tier_hint) box.appendChild(h('p', { class: 'hint' }, st.free_tier_hint));
  }

  async function loadSmartStatus(silent) {
    if (!state.token) return null;
    try {
      var data = await api('/api/admin/groq/status');
      state.models.groqStatus = data;
      state.models.groqStatusAt = Date.now();
      if (data && Array.isArray(data.models)) {
        state.models.groqModels = data.models;
        renderSmartModelOptions();
      }
      renderSmartStatus(data);
      return data;
    } catch (err) {
      if (!silent) toast('GroqCloud-Status konnte nicht geladen werden: ' + errMessage(err), 'err');
      return null;
    }
  }

  async function smartTest(btn) {
    setBusy(btn, true);
    hideInlineResult('smart-test-result');
    try {
      var data = await api('/api/admin/groq/test', { method: 'POST' });
      if (data && data.status) {
        state.models.groqStatus = data.status;
        if (Array.isArray(data.status.models)) state.models.groqModels = data.status.models;
        renderSmartModelOptions();
        renderSmartStatus(data.status);
      }
      if (data && data.ok) {
        var extra = [];
        if (data.model) extra.push('Modell: ' + data.model);
        extra.push('GPT-OSS 120B ' + (data.preferred_available ? 'verfügbar' : 'nicht in Liste / Fallback'));
        extra.push('Whisper Large V3 Turbo ' + (data.asr_available ? 'verfügbar' : 'nicht in Liste'));
        if (data.latency_ms !== undefined) extra.push('Latenz: ' + formatMs(data.latency_ms));
        if (data.reply) extra.push('Antwort: „' + data.reply + '“');
        setInlineResult('smart-test-result', 'ok', 'GroqCloud-Verbindung erfolgreich', extra.join(' · '));
        toast('GroqCloud-Verbindung erfolgreich.', 'ok');
      } else {
        setInlineResult('smart-test-result', 'err', 'GroqCloud-Verbindung fehlgeschlagen', (data && data.error) || 'Keine Antwort erhalten.');
        toast('GroqCloud-Test fehlgeschlagen.', 'err');
      }
    } catch (err) {
      setInlineResult('smart-test-result', 'err', 'GroqCloud-Verbindung fehlgeschlagen', errMessage(err));
      toast('GroqCloud-Test fehlgeschlagen: ' + errMessage(err), 'err');
    } finally {
      setBusy(btn, false);
    }
  }

  async function refreshSmartModels(btn) {
    if (btn) setBusy(btn, true);
    try {
      var data = await api('/api/admin/groq/models', { method: 'POST' });
      if (data && data.status) {
        state.models.groqStatus = data.status;
        if (Array.isArray(data.status.models)) state.models.groqModels = data.status.models;
        renderSmartModelOptions();
        renderSmartStatus(data.status);
      } else if (data && Array.isArray(data.models)) {
        state.models.groqModels = data.models;
        renderSmartModelOptions();
      }
      if (data && data.ok) {
        toast('GroqCloud-Modelle/Kontingent aktualisiert: ' + (data.models || []).length + ' Modelle' + (data.preferred_available ? ' · GPT-OSS 120B verfügbar' : ' · GPT-OSS 120B nicht verfügbar') + '.', data.preferred_available ? 'ok' : 'info');
      } else {
        toast('GroqCloud-Modelle konnten nicht geladen werden: ' + ((data && data.error) || 'unbekannter Fehler'), 'err');
      }
    } catch (err) {
      toast('GroqCloud-Modelle konnten nicht geladen werden: ' + errMessage(err), 'err');
    } finally {
      if (btn) setBusy(btn, false);
    }
  }

  function readModelsForm() {
    var provider = val('llm-provider') || 'lmstudio';
    var baseUrl = val('llm-base-url').trim().replace(/\/+$/, '');
    var model = val('llm-model').trim();
    if (!/^https?:\/\/[^\s]+$/i.test(baseUrl)) throw new Error('Bitte gib eine gültige Base-URL für das Sprachmodell an (beginnend mit http:// oder https://).');
    if (!model) throw new Error('Bitte wähle ein Modell aus oder gib einen Modellnamen ein.');
    var tempRaw = val('llm-temperature').trim();
    var temperature = parseFloat(tempRaw.replace(',', '.'));
    if (!tempRaw || isNaN(temperature) || temperature < 0 || temperature > 1.5) throw new Error('Die Temperatur muss zwischen 0 und 1,5 liegen.');
    var tokRaw = val('llm-max-tokens').trim();
    var maxTokens = parseInt(tokRaw, 10);
    if (!/^\d+$/.test(tokRaw) || isNaN(maxTokens) || maxTokens < 40 || maxTokens > 1200) throw new Error('Max. Tokens muss eine ganze Zahl zwischen 40 und 1200 sein.');
    var keyVal = val('llm-api-key').trim();
    var clearLlm = !!state.models.clearLlmKey && !keyVal;
    var vEnabled = checked('vision-enabled');
    var vUrl = val('vision-base-url').trim().replace(/\/+$/, '');
    var vModel = val('vision-model').trim();
    if (vEnabled) {
      if (!/^https?:\/\/[^\s]+$/i.test(vUrl)) throw new Error('Bitte gib eine gültige Vision-Base-URL an oder deaktiviere das Bildverständnis.');
      if (!vModel) throw new Error('Bitte gib ein Vision-Modell an oder deaktiviere das Bildverständnis.');
    }
    var vKey = val('vision-api-key').trim();
    var clearVision = !!state.models.clearVisionKey && !vKey;
    var sMode = val('smart-mode') || 'local';
    var sConsent = checked('smart-external-consent');
    var sModel = val('smart-model').trim() || 'openai/gpt-oss-120b';
    var sAsr = val('smart-asr-model').trim() || 'whisper-large-v3-turbo';
    var sTempRaw = val('smart-temperature').trim();
    var sTemp = parseFloat(sTempRaw.replace(',', '.'));
    if (!sTempRaw || isNaN(sTemp) || sTemp < 0 || sTemp > 1.5) throw new Error('Smart-Temperatur muss zwischen 0 und 1,5 liegen.');
    var sTokRaw = val('smart-max-tokens').trim();
    var sTok = parseInt(sTokRaw, 10);
    if (!/^\d+$/.test(sTokRaw) || isNaN(sTok) || sTok < 40 || sTok > 1200) throw new Error('Smart Max. Tokens muss eine ganze Zahl zwischen 40 und 1200 sein.');
    var sTempoRaw = val('smart-tts-tempo').trim();
    var sTempo = parseFloat(sTempoRaw.replace(',', '.'));
    if (!sTempoRaw || isNaN(sTempo) || sTempo < 0.85 || sTempo > 1.75) throw new Error('Smart-Sprechgeschwindigkeit muss zwischen 0,85 und 1,75 liegen.');
    var sKey = val('smart-api-key').trim();
    var clearSmart = !!state.models.clearSmartKey && !sKey;
    var storedKey = !!(state.config && state.config.smart && state.config.smart.api_key_set);
    if (sMode === 'smart') {
      if (!sConsent) throw new Error('Bitte die ausdrückliche Freigabe für externe Verarbeitung bei GroqCloud aktivieren, bevor MATEO SMART aktiviert wird.');
      if (!sKey && !(storedKey && !clearSmart)) throw new Error('Bitte einen GroqCloud-API-Schlüssel eingeben oder speichern, bevor MATEO SMART aktiviert wird.');
    }
    var payload = {
      llm: {
        provider: provider,
        base_url: baseUrl,
        model: model,
        api_key: keyVal,
        temperature: Math.round(temperature * 100) / 100,
        max_tokens: maxTokens,
        auto_start_lmstudio: checked('llm-auto-start'),
        external_consent: checked('llm-external-consent')
      },
      vision: {
        enabled: vEnabled,
        base_url: vUrl,
        model: vModel,
        api_key: vKey
      },
      server_video: {
        enabled: checked('sv-enabled'),
        prefer_hardware: checked('sv-prefer-hw')
      },
      smart: {
        mode: sMode,
        api_key: sKey,
        clear_api_key: clearSmart,
        model: sModel,
        asr_model: sAsr,
        temperature: Math.round(sTemp * 100) / 100,
        max_tokens: sTok,
        reasoning_effort: val('smart-reasoning-effort') || 'low',
        tts_tempo: Math.round(sTempo * 100) / 100,
        external_consent: sConsent
      }
    };
    if (clearLlm) payload.llm.clear_api_key = true;
    if (clearVision) payload.vision.clear_api_key = true;
    return payload;
  }

  async function saveModels() {
    var btns = $$('.js-models-save');
    var payload;
    try { payload = readModelsForm(); }
    catch (err) { toast(errMessage(err), 'err'); return; }
    setBusy(btns, true);
    try {
      var data = await api('/api/admin/config', { method: 'PUT', body: payload });
      state.modelsDirty = false;
      state.models.clearLlmKey = false;
      state.models.clearVisionKey = false;
      state.models.clearSmartKey = false;
      setInputValue('smart-api-key', '');
      await afterConfigSaved(data);
      updateSecretUi('smart');
      await loadSmartStatus(true);
      toast('KI-Modelle, Dienste und MATEO-Modus wurden gespeichert.', 'ok');
    } catch (err) {
      toast('Speichern fehlgeschlagen: ' + errMessage(err), 'err');
    } finally {
      setBusy(btns, false);
    }
  }

  function resetModelsForm() {
    if (!state.config) return;
    populateModelsForm();
    toast('Änderungen an den KI-Modellen verworfen.', 'info');
  }

  function llmProviderLabel(p) {
    if (p === 'lmstudio') return 'LM Studio';
    if (p === 'ollama') return 'Ollama';
    if (p === 'openai_compatible') return 'OpenAI-kompatibel';
    if (p === 'ionos') return 'IONOS AI Model Hub';
    return p || '–';
  }

  function applyLlmProviderPreset() {
    var sel = byId('llm-provider');
    var url = byId('llm-base-url');
    if (!sel || !url) return;
    if (sel.value === 'ionos' && (!url.value.trim() || /^(https?:\/\/)?(127\.0\.0\.1|localhost)(:\d+)?(\/|$)/i.test(url.value.trim()))) {
      url.value = 'https://openai.inference.de-txl.ionos.com/v1';
    }
    var model = byId('llm-model');
    if (model) {
      if (sel.value === 'ionos') model.placeholder = 'z. B. meta-llama/Llama-3.3-70B-Instruct (Liste aktualisieren)';
      else model.placeholder = 'Modellname wählen oder eingeben';
    }
  }

  function renderLlmStatus() {
    var chip = byId('llm-status-chip');
    var box = byId('llm-status-box');
    var svc = state.overview && state.overview.services ? state.overview.services.llm : null;
    if (chip) {
      if (!svc) { chip.className = 'badge neutral dot'; chip.textContent = 'Unbekannt'; }
      else if (svc.ok) { chip.className = 'badge ok dot'; chip.textContent = 'Bereit'; }
      else { chip.className = 'badge err dot'; chip.textContent = 'Nicht erreichbar'; }
    }
    if (!box) return;
    clearNode(box);
    if (!svc) {
      box.appendChild(h('div', { class: 'status-head' }, h('span', { class: 'status-dot' }), h('span', null, 'Kein Status verfügbar')));
      box.appendChild(h('p', { class: 'hint' }, 'Der Server liefert derzeit keine Informationen zum Sprachmodell.'));
      return;
    }
    if (svc.error && !(svc.ensure && svc.ensure.last_error)) svc = Object.assign({}, svc, { ensure: Object.assign({}, svc.ensure || {}, { last_error: svc.error }) });
    var ensure = svc.ensure || {};
    box.appendChild(h('div', { class: 'status-head' },
      h('span', { class: 'status-dot ' + (svc.ok ? 'ok' : 'err') }),
      h('span', null, svc.ok ? 'Sprachmodell ist bereit' : 'Sprachmodell ist nicht erreichbar')
    ));
    box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'Erreichbarkeit'), h('span', { class: 'status-val ' + (svc.ok ? 'ok' : 'err') }, svc.ok ? 'Bereit' : (svc.reachable ? 'Endpunkt erreichbar, Modell fehlt evtl.' : 'Nicht erreichbar'))));
    box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'Modell'), h('span', { class: 'status-val' }, svc.model || '–')));
    box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'Provider'), h('span', { class: 'status-val' }, llmProviderLabel(svc.provider))));
    box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'Base-URL'), h('span', { class: 'status-val mono' }, svc.base_url || '–')));
    box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'Betrieb'), h('span', { class: 'status-val' }, svc.is_local ? 'Lokal' : 'Extern')));
    if (ensure.loading) {
      box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'Modell-Load'), h('span', { class: 'status-val' }, 'Wird geladen …')));
      box.appendChild(h('p', { class: 'hint' }, 'Das Modell wird gerade geladen. Das kann je nach Größe einen Moment dauern.'));
    }
    if (ensure.last_error) {
      box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'Letzter Fehler'), h('span', { class: 'status-val err' }, String(ensure.last_error))));
    }
  }

  async function testLlm(btn) {
    setBusy(btn, true);
    hideInlineResult('llm-test-result');
    try {
      var data = await api('/api/admin/llm/test', { method: 'POST' });
      if (data && Array.isArray(data.models) && data.models.length) {
        state.models.available = normalizeModelEntries(data.models);
        renderLlmModelOptions();
      }
      if (data && data.ok) {
        var extra = [];
        if (data.latency_ms !== undefined) extra.push('Latenz: ' + formatMs(data.latency_ms));
        if (data.reply) extra.push('Antwort: „' + data.reply + '“');
        setInlineResult('llm-test-result', 'ok', 'Verbindung erfolgreich', extra.join(' · ') || 'Das Sprachmodell hat geantwortet.');
        toast('LLM-Verbindung erfolgreich.', 'ok');
      } else {
        setInlineResult('llm-test-result', 'err', 'Verbindung fehlgeschlagen', (data && (data.error || data.message)) || 'Das Sprachmodell hat nicht wie erwartet geantwortet.');
        toast('LLM-Test fehlgeschlagen.', 'err');
      }
    } catch (err) {
      setInlineResult('llm-test-result', 'err', 'Verbindung fehlgeschlagen', errMessage(err));
      toast('LLM-Test fehlgeschlagen: ' + errMessage(err), 'err');
    } finally {
      setBusy(btn, false);
      refreshOverview(true);
    }
  }

  async function loadLlmModel(btn) {
    setBusy(btn, true);
    hideInlineResult('llm-test-result');
    try {
      var data = await api('/api/admin/llm/load', { method: 'POST' });
      var ensure = (data && data.ensure) || {};
      if (data && data.ok && !ensure.last_error) {
        if (ensure.loading) {
          setInlineResult('llm-test-result', 'info', 'Modell wird geladen …', 'Der Server lädt das Modell. Der Status aktualisiert sich automatisch.');
          toast('Modell wird geladen …', 'info');
        } else {
          setInlineResult('llm-test-result', 'ok', 'Modell geladen', 'Das Sprachmodell steht für Gespräche zur Verfügung.');
          toast('Modell wurde geladen.', 'ok');
        }
      } else {
        var msg = ensure.last_error || (data && (data.error || data.message)) || 'Das Modell konnte nicht geladen werden.';
        setInlineResult('llm-test-result', 'err', 'Modell laden fehlgeschlagen', msg);
        toast('Modell laden fehlgeschlagen: ' + msg, 'err');
      }
    } catch (err) {
      setInlineResult('llm-test-result', 'err', 'Modell laden fehlgeschlagen', errMessage(err));
      toast('Modell laden fehlgeschlagen: ' + errMessage(err), 'err');
    } finally {
      setBusy(btn, false);
      refreshOverview(true);
    }
  }

  async function fetchLlmModels(btn, silent) {
    if (btn) setBusy(btn, true);
    try {
      var data = await api('/api/admin/llm/models');
      var list = normalizeModelEntries(data && data.models);
      state.models.available = list;
      renderLlmModelOptions();
      if (data && data.ok === false && data.error) {
        if (!silent) toast('Modellliste konnte nicht geladen werden: ' + data.error, 'err');
      } else if (!silent) {
        toast(list.length ? list.length + ' verfügbare Modelle gefunden.' : 'Der Endpunkt hat keine Modelle gemeldet.', list.length ? 'ok' : 'info');
      }
    } catch (err) {
      if (!silent) toast('Modellliste konnte nicht geladen werden: ' + errMessage(err), 'err');
    } finally {
      if (btn) setBusy(btn, false);
    }
  }

  function renderAsrStatus() {
    var chip = byId('asr-chip');
    var box = byId('asr-status');
    var asr = state.overview && state.overview.services ? state.overview.services.asr : null;
    if (chip) {
      if (!asr) { chip.className = 'badge neutral dot'; chip.textContent = 'Unbekannt'; }
      else if (asr.ok) { chip.className = 'badge ok dot'; chip.textContent = 'Bereit'; }
      else if (asr.loading) { chip.className = 'badge warn dot'; chip.textContent = 'Lädt …'; }
      else { chip.className = 'badge err dot'; chip.textContent = 'Nicht bereit'; }
    }
    if (!box) return;
    clearNode(box);
    if (!asr) {
      box.appendChild(h('div', { class: 'status-head' }, h('span', { class: 'status-dot' }), h('span', null, 'Kein Status verfügbar')));
      box.appendChild(h('p', { class: 'hint' }, 'Der Server liefert derzeit keine ASR-Informationen.'));
      return;
    }
    box.appendChild(h('div', { class: 'status-head' },
      h('span', { class: 'status-dot ' + (asr.ok ? 'ok' : (asr.loading ? 'warn' : 'err')) }),
      h('span', null, asr.ok ? 'Spracherkennung ist bereit' : (asr.loading ? 'Whisper-Modell wird geladen …' : 'Spracherkennung ist nicht bereit'))
    ));
    box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'Engine'), h('span', { class: 'status-val' }, asr.engine || 'MLX Whisper (lokal)')));
    box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'Modell'), h('span', { class: 'status-val mono' }, asr.model || '–')));
    box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'Status'), h('span', { class: 'status-val ' + (asr.ok ? 'ok' : (asr.loading ? '' : 'err')) }, asr.ok ? 'Bereit' : (asr.loading ? 'Lädt' : 'Nicht bereit'))));
    if (asr.last_elapsed !== null && asr.last_elapsed !== undefined) {
      box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'Letzte Transkription'), h('span', { class: 'status-val' }, formatSeconds(asr.last_elapsed))));
    }
    if (asr.error) box.appendChild(h('div', { class: 'status-line' }, h('span', { class: 'status-key' }, 'Letzter Fehler'), h('span', { class: 'status-val err' }, String(asr.error))));
    if (asr.loading) box.appendChild(h('p', { class: 'hint' }, 'Das Whisper-Modell wird beim ersten Gebrauch geladen. Das kann einige Sekunden dauern.'));
  }

  async function testAsr() {
    var input = byId('asr-test-file');
    var btn = byId('asr-test-btn');
    var file = input && input.files && input.files[0] ? input.files[0] : null;
    if (!file) { toast('Bitte wähle zuerst eine Audiodatei aus.', 'err'); return; }
    if (file.size > 100 * 1024 * 1024) { toast('Die Audiodatei ist zu groß (maximal 100 MB).', 'err'); return; }
    var fd = new FormData();
    fd.append('audio', file, file.name);
    setBusy(btn, true);
    hideInlineResult('asr-test-result');
    try {
      var data = await api('/api/admin/asr/test', { method: 'POST', body: fd });
      var text = data && data.text ? data.text : '(keine Sprache erkannt)';
      var extra = (data && data.elapsed !== undefined) ? 'Dauer: ' + formatSeconds(data.elapsed) : '';
      setInlineResult('asr-test-result', 'ok', 'Transkription abgeschlossen', '„' + text + '“', extra);
      toast('Audiodatei wurde transkribiert.', 'ok');
      refreshOverview(true);
    } catch (err) {
      setInlineResult('asr-test-result', 'err', 'Transkription fehlgeschlagen', errMessage(err));
      toast('ASR-Test fehlgeschlagen: ' + errMessage(err), 'err');
    } finally {
      setBusy(btn, false);
    }
  }

  /* ------------------------------------------------------------------------
     Emotionen
     ------------------------------------------------------------------------ */
  function emotionSettingsFallback() {
    var cfg = state.config || {};
    var emo = cfg.emotions || {};
    var cur = getEmotion(emo.current || 'calm').id;
    var aff = Number(emo.affection);
    if (!isFinite(aff)) aff = 35;
    return {
      enabled: emo.enabled !== false,
      mode: (emo.mode === 'preferred' || emo.mode === 'manual') ? emo.mode : 'auto',
      preferred: getEmotion(emo.preferred || cur).id,
      manual: getEmotion(emo.manual || cur).id,
      affection: Math.max(0, Math.min(100, Math.round(aff)))
    };
  }

  function emotionSettings() {
    var data = state.emotion && state.emotion.data;
    if (data && data.settings) return data.settings;
    return emotionSettingsFallback();
  }

  function affectionHintText(level) {
    var n = Math.max(0, Math.min(100, Math.round(Number(level) || 0)));
    if (n <= 20) return 'Sehr zurückhaltend: warm und freundschaftlich, aber ohne Kosenamen, Liebesbekundungen oder Komplimente.';
    if (n <= 45) return 'Freundschaftlich warm und authentisch: keine künstlichen Liebesbekundungen oder Schmeicheleien, Kosenamen höchstens selten.';
    if (n <= 70) return 'Herzlich und liebevoll: Komplimente konkret und echt, Kosenamen sparsam und variiert.';
    return 'Sehr liebevoll und zugewandt, aber authentisch: keine übertriebenen Komplimente, Kosenamen nicht häufen.';
  }

  function emotionModeHintText(mode) {
    if (mode === 'preferred') return 'Bevorzugt: Die gewählte Emotion ist die Basis; starke Gefühle im Gespräch dürfen sie kurz überlagern.';
    if (mode === 'manual') return 'Manuell: Die gewählte Emotion bleibt fest – auch bei Wake-Begrüßungen, Erinnerungen und starken Gefühlsäußerungen.';
    return 'Automatisch: Mateo wählt die Emotion aus dem Gespräch. Karten anklicken setzt eine bevorzugte Emotion.';
  }

  function setEmotionSaveState(kind) {
    var badge = byId('emotion-save-state');
    if (!badge) return;
    if (kind === 'saving') { badge.className = 'badge warn dot'; badge.textContent = 'Speichert …'; }
    else if (kind === 'error') { badge.className = 'badge err dot'; badge.textContent = 'Fehler'; }
    else { badge.className = 'badge ok dot'; badge.textContent = 'Gespeichert'; }
  }

  function applyEmotionSettingsToConfig(settings, currentEmotionId) {
    if (!state.config) return;
    if (!state.config.emotions) state.config.emotions = {};
    if (settings) {
      state.config.emotions.enabled = settings.enabled !== false;
      state.config.emotions.mode = settings.mode || 'auto';
      state.config.emotions.preferred = settings.preferred;
      state.config.emotions.manual = settings.manual;
      state.config.emotions.affection = settings.affection;
    }
    if (currentEmotionId) state.config.emotions.current = currentEmotionId;
  }

  async function loadEmotionSettings(silent) {
    if (state.emotion.loading) return;
    state.emotion.loading = true;
    var epoch = state.profileEpoch;
    try {
      var data = await api('/api/admin/emotions');
      if (epoch !== state.profileEpoch) return;
      state.emotion.data = data || { settings: emotionSettingsFallback() };
      state.emotion.loaded = true;
      state.emotion.epoch++;
      applyEmotionSettingsToConfig(state.emotion.data.settings, state.emotion.data.current_emotion);
      setEmotionSaveState('saved');
      if (state.view === 'emotions') renderEmotionView();
      updateStudioDerived();
    } catch (err) {
      if (!silent) toast('Emotionseinstellungen konnten nicht geladen werden: ' + errMessage(err), 'err');
      setEmotionSaveState('error');
    } finally {
      if (state.profileEpoch === epoch) state.emotion.loading = false;
    }
  }

  function renderEmotionView() {
    var cfg = state.config || {};
    var settings = emotionSettings();
    var loaded = !!(state.emotion && state.emotion.loaded);
    var current = currentEmotion();
    var enabled = settings.enabled !== false;
    var interactive = loaded && enabled;
    var mode = settings.mode || 'auto';
    var grid = byId('emotion-grid');
    var badge = byId('emo-current-badge');
    if (badge) badge.textContent = current.emoji + ' ' + current.label + ' · aktuell';
    var toggle = byId('emotions-enabled');
    if (toggle) {
      if (document.activeElement !== toggle) toggle.checked = enabled;
      toggle.disabled = !loaded;
    }
    setText('emotions-status-text', enabled ? 'Aktiv' : 'Aus');
    $$('#emotion-mode-group [data-emotion-mode]').forEach(function (btn) {
      var active = btn.getAttribute('data-emotion-mode') === mode;
      btn.classList.toggle('active', active);
      btn.setAttribute('aria-checked', active ? 'true' : 'false');
      btn.disabled = !interactive;
    });
    var modeHint = byId('emotion-mode-hint');
    if (modeHint) modeHint.textContent = emotionModeHintText(mode);
    var range = byId('emotion-affection');
    if (range) {
      if (document.activeElement !== range) range.value = String(settings.affection);
      range.disabled = !interactive;
    }
    var affVal = byId('emotion-affection-value');
    if (affVal) affVal.textContent = settings.affection + ' / 100';
    var affHint = byId('emotion-affection-hint');
    if (affHint) affHint.textContent = affectionHintText(settings.affection);
    if (!grid) return;
    grid.classList.toggle('emotions-off', !enabled);
    clearNode(grid);
    EMOTIONS.forEach(function (emo) {
      var isCurrent = emo.id === current.id;
      var isPref = mode === 'preferred' && emo.id === settings.preferred;
      var isManual = mode === 'manual' && emo.id === settings.manual;
      var cls = 'emotion-card' + (isCurrent ? ' current' : '') + (isPref ? ' preferred' : '') + (isManual ? ' manual' : '');
      var tags = [];
      if (isCurrent) tags.push(h('span', { class: 'emotion-tag current' }, 'Aktuell'));
      if (isPref) tags.push(h('span', { class: 'emotion-tag preferred' }, 'Bevorzugt'));
      if (isManual) tags.push(h('span', { class: 'emotion-tag manual' }, 'Manuell'));
      grid.appendChild(h('button', {
        type: 'button',
        class: cls,
        'data-emotion-id': emo.id,
        'aria-pressed': (isCurrent || isPref || isManual) ? 'true' : 'false',
        disabled: !interactive,
        title: emo.label + ' auswählen',
        onClick: function () { selectEmotion(emo.id); }
      },
        h('div', { class: 'emotion-card-top' },
          h('div', { class: 'emotion-emoji', 'aria-hidden': 'true' }, emo.emoji),
          h('div', null,
            h('div', { class: 'emotion-id' }, emo.id),
            h('div', { class: 'emotion-name' }, emo.label)
          )
        ),
        h('p', { class: 'emotion-desc' }, emo.desc),
        tags.length ? h('div', { class: 'emotion-tags' }, tags) : null
      ));
    });
  }

  function saveEmotionSettings(patch, okMessage) {
    var pid = state.profile;
    var epoch = state.profileEpoch;
    var prev = state.emotion.saveChain || Promise.resolve();
    state.emotion.saveChain = prev.catch(function () {}).then(function () {
      if (state.profileEpoch !== epoch || state.profile !== pid) {
        if (okMessage) toast('Profil gewechselt – Änderung wurde nicht gespeichert.', 'info');
        return;
      }
      setEmotionSaveState('saving');
      state.emotion.saving = true;
      return api('/api/admin/emotions', { method: 'PUT', body: patch, profile: pid }).then(function (data) {
        if (state.profileEpoch !== epoch || state.profile !== pid) return;
        state.emotion.saving = false;
        if (data && data.settings) {
          state.emotion.data = state.emotion.data || {};
          state.emotion.data.settings = data.settings;
          state.emotion.data.current_emotion = data.current_emotion || state.emotion.data.current_emotion;
          state.emotion.loaded = true;
          applyEmotionSettingsToConfig(data.settings, data.current_emotion);
          if (state.view === 'emotions') renderEmotionView();
          setEmotionSaveState('saved');
          if (okMessage) toast(okMessage, 'ok');
        }
      }).catch(function (err) {
        state.emotion.saving = false;
        if (state.profileEpoch !== epoch) return;
        setEmotionSaveState('error');
        toast('Emotionseinstellung konnte nicht gespeichert werden: ' + errMessage(err), 'err');
        state.emotion.loaded = false;
        loadEmotionSettings(true);
      });
    });
    return state.emotion.saveChain;
  }

  async function onEmotionToggleChange() {
    var toggle = byId('emotions-enabled');
    if (!toggle) return;
    if (!state.emotion.loaded) {
      toggle.checked = emotionSettings().enabled !== false;
      return;
    }
    var value = toggle.checked;
    toggle.disabled = true;
    await saveEmotionSettings({ enabled: value }, value ? 'Emotionssteuerung für ' + getProfileName(state.profile) + ' aktiviert.' : 'Emotionssteuerung für ' + getProfileName(state.profile) + ' deaktiviert.');
    toggle.disabled = !state.emotion.loaded;
  }

  function onEmotionModeSelect(mode) {
    if (!state.emotion.loaded || emotionSettings().enabled === false) return;
    if (mode !== 'auto' && mode !== 'preferred' && mode !== 'manual') return;
    var label = mode === 'manual' ? 'Manuell' : mode === 'preferred' ? 'Bevorzugt' : 'Automatisch';
    var settings = emotionSettings();
    var patch = { mode: mode };
    if (mode === 'preferred' && settings.preferred) patch.preferred = settings.preferred;
    if (mode === 'manual' && settings.manual) patch.manual = settings.manual;
    saveEmotionSettings(patch, 'Emotionsmodus für ' + getProfileName(state.profile) + ': ' + label + '.');
  }

  function selectEmotion(id) {
    if (!state.emotion.loaded) return;
    var emo = getEmotion(id);
    if (emotionSettings().enabled === false) return;
    var settings = emotionSettings();
    var mode = settings.mode || 'auto';
    if (mode === 'manual') {
      saveEmotionSettings({ manual: emo.id }, '„' + emo.label + '“ ist für ' + getProfileName(state.profile) + ' manuell festgelegt.');
    } else if (mode === 'preferred') {
      saveEmotionSettings({ preferred: emo.id }, '„' + emo.label + '“ ist für ' + getProfileName(state.profile) + ' bevorzugt.');
    } else {
      saveEmotionSettings({ mode: 'preferred', preferred: emo.id }, '„' + emo.label + '“ ist für ' + getProfileName(state.profile) + ' bevorzugt (Modus: Bevorzugt).');
    }
  }

  function onAffectionInput() {
    var range = byId('emotion-affection');
    if (!range) return;
    var n = Math.max(0, Math.min(100, Math.round(Number(range.value) || 0)));
    var settings = emotionSettings();
    if (state.emotion.data && state.emotion.data.settings) state.emotion.data.settings.affection = n;
    var affVal = byId('emotion-affection-value');
    if (affVal) affVal.textContent = n + ' / 100';
    var affHint = byId('emotion-affection-hint');
    if (affHint) affHint.textContent = affectionHintText(n);
    if (state.emotion.saveTimer) clearTimeout(state.emotion.saveTimer);
    state.emotion.saveTimer = setTimeout(function () {
      state.emotion.saveTimer = null;
      onAffectionCommit();
    }, 450);
  }

  function onAffectionCommit() {
    if (state.emotion.saveTimer) { clearTimeout(state.emotion.saveTimer); state.emotion.saveTimer = null; }
    if (!state.emotion.loaded || emotionSettings().enabled === false) return;
    var range = byId('emotion-affection');
    if (!range) return;
    var n = Math.max(0, Math.min(100, Math.round(Number(range.value) || 0)));
    saveEmotionSettings({ affection: n }, 'Zuneigung für ' + getProfileName(state.profile) + ': ' + n + ' / 100.');
  }

  /* ------------------------------------------------------------------------
     Spanischlehrer
     ------------------------------------------------------------------------ */
  function spanishSettingsSource() {
    if (state.spanish.data && state.spanish.data.settings) return state.spanish.data.settings;
    if (state.config && state.config.spanish) return state.config.spanish;
    return {};
  }

  function populateSpanishSettingsForm(explicit) {
    var s = explicit || spanishSettingsSource();
    var en = byId('sp-enabled'); if (en) en.checked = s.enabled !== false;
    setSelectValue('sp-frequency', s.frequency || 'balanced', 'balanced');
    setInputValue('sp-interval', s.interval_turns !== undefined && s.interval_turns !== null ? s.interval_turns : 3);
    setSelectValue('sp-level', s.level || 'A2', 'A2');
    var ac = byId('sp-accent'); if (ac) ac.checked = s.accent_spanish !== false;
    state.spanishSettingsDirty = false;
  }

  function readSpanishSettingsForm() {
    var frequency = val('sp-frequency');
    if (['off', 'rare', 'balanced', 'intensive'].indexOf(frequency) === -1) throw new Error('Bitte wähle eine gültige Häufigkeit.');
    var level = val('sp-level');
    if (['A1', 'A2', 'B1'].indexOf(level) === -1) throw new Error('Bitte wähle ein gültiges Niveau (A1, A2 oder B1).');
    var intRaw = val('sp-interval').trim();
    var interval = parseInt(intRaw, 10);
    if (!intRaw || isNaN(interval) || interval < 1 || interval > 30) throw new Error('„Alle … Gesprächsrunden“ muss eine ganze Zahl zwischen 1 und 30 sein.');
    return {
      enabled: checked('sp-enabled'),
      frequency: frequency,
      interval_turns: interval,
      level: level,
      accent_spanish: checked('sp-accent')
    };
  }

  async function saveSpanishSettings(ev) {
    if (ev) ev.preventDefault();
    var btn = byId('sp-settings-save');
    var settings;
    try { settings = readSpanishSettingsForm(); }
    catch (err) { toast(errMessage(err), 'err'); return; }
    setBusy(btn, true);
    try {
      var data = await api('/api/admin/config', { method: 'PUT', body: { spanish: settings } });
      if (state.spanish.data) {
        state.spanish.data.settings = Object.assign({}, spanishSettingsSource(), settings);
      }
      state.spanishSettingsDirty = false;
      await afterConfigSaved(data);
      populateSpanishSettingsForm(settings);
      toast('Spanischlehrer-Einstellungen wurden gespeichert.', 'ok');
    } catch (err) {
      toast('Speichern fehlgeschlagen: ' + errMessage(err), 'err');
    } finally {
      setBusy(btn, false);
    }
  }

  function resetSpanishSettingsForm() {
    populateSpanishSettingsForm();
    toast('Änderungen an den Spanisch-Einstellungen verworfen.', 'info');
  }

  async function loadSpanish(silent) {
    if (!state.token) return;
    var epoch = state.profileEpoch;
    if (state.spanish.loading) return;
    state.spanish.loading = true;
    if (state.view === 'emotions') renderSpanishView();
    try {
      var data = await api('/api/admin/spanish');
      if (epoch !== state.profileEpoch) return;
      state.spanish.data = {
        settings: data && data.settings ? data.settings : {},
        stats: data && data.stats ? data.stats : {}
      };
      state.spanish.loaded = true;
      if (!state.spanishSettingsDirty) populateSpanishSettingsForm(state.spanish.data.settings);
    } catch (err) {
      if (err && (err.status === 401 || err.status === 403)) return;
      if (!silent) toast('Spanischdaten konnten nicht geladen werden: ' + errMessage(err), 'err');
      if (!state.spanish.data) state.spanish.data = { settings: spanishSettingsSource(), stats: null, error: errMessage(err) };
    } finally {
      state.spanish.loading = false;
      if (epoch === state.profileEpoch && state.view === 'emotions') renderSpanishView();
    }
  }

  function renderSpanishStats() {
    var host = byId('spanish-stats');
    var countsHost = byId('spanish-counts');
    if (!host) return;
    var data = state.spanish.data;
    var stats = data && data.stats ? data.stats : null;
    clearNode(host);
    var tiles = [
      { label: 'Gelernt', value: stats ? (stats.learned !== undefined ? stats.learned : Math.max(0, (stats.total || 0) - ((stats.counts && stats.counts['new']) || 0))) : '–' },
      { label: 'Fällig', value: stats ? (stats.due_now !== undefined ? stats.due_now : 0) : '–' },
      { label: 'Genauigkeit', value: stats ? ((stats.accuracy === null || stats.accuracy === undefined) ? '–' : Math.round(Number(stats.accuracy) * 100) + ' %') : '–' },
      { label: 'Reviews', value: stats ? (stats.reviews !== undefined ? stats.reviews : 0) : '–' }
    ];
    tiles.forEach(function (t) {
      host.appendChild(h('div', { class: 'stat-tile' },
        h('div', { class: 'stat-value' }, t.value),
        h('div', { class: 'stat-label' }, t.label)
      ));
    });
    if (countsHost) {
      clearNode(countsHost);
      var counts = stats && stats.counts ? stats.counts : { 'new': 0, learning: 0, review: 0, mastered: 0 };
      [
        { key: 'new', label: 'Neu', cls: 'neutral' },
        { key: 'learning', label: 'Lernen', cls: 'amber' },
        { key: 'review', label: 'Wiederholen', cls: 'info' },
        { key: 'mastered', label: 'Gefestigt', cls: 'ok' }
      ].forEach(function (c) {
        countsHost.appendChild(h('span', { class: 'badge ' + c.cls }, c.label + ': ' + (Number(counts[c.key]) || 0)));
      });
    }
  }

  function statusLabelAndClass(status) {
    var meta = STATUS_META[status] || { label: humanizeKind(status || 'neu'), badge: 'neutral' };
    return meta;
  }

  function renderVocabFilters() {
    var host = byId('vocab-filters');
    if (!host) return;
    var data = state.spanish.data;
    var stats = data && data.stats ? data.stats : null;
    var items = stats && Array.isArray(stats.items) ? stats.items : [];
    var counts = stats && stats.counts ? stats.counts : {};
    var allCount = items.length;
    var defs = [
      { key: 'all', label: 'Alle', count: allCount },
      { key: 'new', label: 'Neu', count: Number(counts['new']) || 0 },
      { key: 'learning', label: 'Lernen', count: Number(counts.learning) || 0 },
      { key: 'review', label: 'Wiederholen', count: Number(counts.review) || 0 },
      { key: 'mastered', label: 'Gefestigt', count: Number(counts.mastered) || 0 }
    ];
    clearNode(host);
    defs.forEach(function (d) {
      var active = state.spanish.filter === d.key;
      var btn = h('button', { type: 'button', class: 'filter-chip' + (active ? ' active' : ''), role: 'tab', 'aria-selected': active ? 'true' : 'false' },
        h('span', null, d.label),
        h('span', { class: 'count' }, d.count)
      );
      btn.addEventListener('click', function () {
        state.spanish.filter = d.key;
        renderVocabFilters();
        renderVocabList();
      });
      host.appendChild(btn);
    });
  }

  function getFilteredVocab() {
    var data = state.spanish.data;
    var stats = data && data.stats ? data.stats : null;
    var items = stats && Array.isArray(stats.items) ? stats.items : [];
    var query = state.spanish.query.trim().toLowerCase();
    return items.filter(function (it) {
      if (!it) return false;
      if (state.spanish.filter !== 'all' && it.status !== state.spanish.filter) return false;
      if (!query) return true;
      var hay = [it.spanish, it.german, it.topic, it.level, it.example_es, it.example_de, it.notes].join(' ').toLowerCase();
      return hay.indexOf(query) !== -1;
    });
  }

  function renderVocabList() {
    var host = byId('vocab-list');
    var countEl = byId('vocab-count');
    if (!host) return;
    clearNode(host);
    if (!state.spanish.data || !state.spanish.data.stats) {
      if (countEl) countEl.textContent = state.spanish.loading ? 'Wird geladen …' : 'Keine Daten';
      if (state.spanish.loading) {
        host.appendChild(h('div', { class: 'loading-state' }, h('span', { class: 'spinner' }), 'Vokabeln werden geladen …'));
      } else {
        var errTxt = state.spanish.data && state.spanish.data.error ? state.spanish.data.error : 'Die Vokabelliste konnte nicht geladen werden.';
        host.appendChild(h('div', { class: 'empty-state' },
          h('span', { class: 'empty-icon', 'aria-hidden': 'true' }, '⚠'),
          h('strong', null, 'Vokabeln nicht verfügbar'),
          h('span', null, errTxt),
          h('button', { type: 'button', class: 'btn btn-sm btn-primary', onClick: function () { loadSpanish(false); } }, 'Erneut versuchen')
        ));
      }
      return;
    }
    var stats = state.spanish.data.stats;
    var all = Array.isArray(stats.items) ? stats.items : [];
    var filtered = getFilteredVocab();
    var filterActive = state.spanish.filter !== 'all' || !!state.spanish.query.trim();
    if (countEl) {
      countEl.textContent = filterActive
        ? filtered.length + ' von ' + all.length + ' Vokabeln · ' + (Number(stats.due_now) || 0) + ' fällig'
        : all.length + ' Vokabeln · ' + (Number(stats.due_now) || 0) + ' fällig';
    }
    if (!all.length) {
      host.appendChild(h('div', { class: 'empty-state' },
        h('span', { class: 'empty-icon', 'aria-hidden': 'true' }, '📚'),
        h('strong', null, 'Noch keine Vokabeln'),
        h('span', null, 'Füge deine erste spanische Vokabel hinzu oder importiere einen Lernstand.'),
        h('button', { type: 'button', class: 'btn btn-sm btn-primary', onClick: function () { openVocabModal(null); } }, 'Vokabel hinzufügen')
      ));
      return;
    }
    if (!filtered.length) {
      host.appendChild(h('div', { class: 'empty-state' },
        h('span', { class: 'empty-icon', 'aria-hidden': 'true' }, '🔎'),
        h('strong', null, 'Keine passenden Vokabeln'),
        h('span', null, 'Passe Suche oder Statusfilter an, um andere Einträge zu sehen.')
      ));
      return;
    }
    filtered.forEach(function (item) {
      host.appendChild(buildVocabItem(item));
    });
  }

  function buildVocabItem(item) {
    var meta = statusLabelAndClass(item.status);
    var strength = clamp(num(item.strength, 0), 0, 6);
    var dueText = 'Noch nicht geplant';
    var dueOverdue = false;
    if (item.status !== 'new' && item.due_at) {
      var dueDate = parseDate(item.due_at, true);
      if (dueDate) {
        if (dueDate.getTime() <= Date.now()) { dueText = 'Jetzt fällig'; dueOverdue = true; }
        else dueText = 'Fällig ' + formatFuture(item.due_at, true);
      }
    } else if (item.due_at) {
      var d2 = parseDate(item.due_at, true);
      if (d2) dueText = 'Fällig ' + formatFuture(item.due_at, true);
    }

    var strengthFill = h('span', { class: 'strength-fill' });
    strengthFill.style.width = Math.round((strength / 6) * 100) + '%';

    var tags = h('div', { class: 'vocab-tags' },
      h('span', { class: 'badge ' + meta.badge }, meta.label),
      item.level ? h('span', { class: 'badge' }, item.level) : null,
      item.topic ? h('span', { class: 'badge' }, item.topic) : null,
      item.pinned ? h('span', { class: 'badge amber' }, '★ Wichtig') : null
    );

    var examples = h('div', { class: 'vocab-examples' });
    if (item.example_es) examples.appendChild(h('div', { class: 'example-line' }, h('strong', null, 'ES'), item.example_es));
    if (item.example_de) examples.appendChild(h('div', { class: 'example-line' }, h('strong', null, 'DE'), item.example_de));
    if (item.notes) examples.appendChild(h('div', { class: 'example-line' }, h('strong', null, 'Notiz'), item.notes));

    var reviewCount = Number(item.reviews) || 0;
    var metaRow = h('div', { class: 'vocab-meta' },
      h('span', null, h('strong', null, dueText)),
      h('span', null, h('strong', null, formatDecimal(strength, 1) + ' / 6'), ' Stärke'),
      reviewCount ? h('span', null, reviewCount + ' Wdh.') : null
    );

    var btnOk = h('button', { type: 'button', class: 'btn btn-review-ok btn-sm js-vocab-review', title: 'Als richtig bewertet – längeres Intervall', 'aria-label': item.spanish + ' als richtig bewerten' }, '✓ Richtig');
    var btnNo = h('button', { type: 'button', class: 'btn btn-review-no btn-sm js-vocab-review', title: 'Als falsch bewertet – in 10 Minuten erneut', 'aria-label': item.spanish + ' als falsch bewerten' }, '✗ Falsch');
    var btnEdit = h('button', { type: 'button', class: 'btn btn-ghost btn-sm', title: 'Vokabel bearbeiten', 'aria-label': item.spanish + ' bearbeiten' }, 'Bearbeiten');
    var btnDel = h('button', { type: 'button', class: 'btn btn-danger btn-sm', title: 'Vokabel löschen', 'aria-label': item.spanish + ' löschen' }, 'Löschen');
    btnOk.addEventListener('click', function () { reviewVocab(item, true); });
    btnNo.addEventListener('click', function () { reviewVocab(item, false); });
    btnEdit.addEventListener('click', function () { openVocabModal(item); });
    btnDel.addEventListener('click', function () { deleteVocab(item); });

    var actions = h('div', { class: 'vocab-actions' }, btnOk, btnNo, btnEdit, btnDel);

    return h('div', { class: 'vocab-item', 'data-vocab-id': item.id },
      h('div', { class: 'vocab-top' },
        h('div', { class: 'vocab-main' },
          h('div', { class: 'vocab-headline' },
            h('span', { class: 'vocab-spanish' }, item.spanish || '–'),
            h('span', { class: 'vocab-german' }, '· ' + (item.german || '–'))
          ),
          tags,
          (item.example_es || item.example_de || item.notes) ? examples : null
        ),
        h('div', { class: 'vocab-side' },
          metaRow,
          h('div', { class: 'strength-bar', title: 'Stärke ' + formatDecimal(strength, 1) + ' von 6' }, strengthFill),
          actions
        )
      )
    );
  }

  async function reviewVocab(item, correct) {
    var row = $('.vocab-item[data-vocab-id="' + String(item.id) + '"]');
    var btns = row ? $$('.js-vocab-review', row) : [];
    setBusy(btns, true);
    try {
      await api('/api/admin/spanish/items/' + encodeURIComponent(item.id) + '/review', { method: 'POST', body: { correct: !!correct } });
      toast(correct ? '„' + item.spanish + '“ als richtig bewertet.' : '„' + item.spanish + '“ als falsch bewertet – kommt in 10 Minuten wieder.', correct ? 'ok' : 'info');
      await loadSpanish(true);
    } catch (err) {
      toast('Bewertung fehlgeschlagen: ' + errMessage(err), 'err');
      setBusy(btns, false);
    }
  }

  async function deleteVocab(item) {
    var ok = await confirmDialog({
      title: 'Vokabel löschen?',
      message: '„' + (item.spanish || '') + '“ – ' + (item.german || '') + ' wird dauerhaft aus der Vokabelliste entfernt.',
      detail: 'Der Lernfortschritt dieser Vokabel geht verloren. Andere Vokabeln bleiben unverändert.',
      confirmLabel: 'Vokabel löschen',
      danger: true
    });
    if (!ok) return;
    try {
      await api('/api/admin/spanish/items/' + encodeURIComponent(item.id), { method: 'DELETE' });
      toast('Vokabel wurde gelöscht.', 'ok');
      await loadSpanish(true);
    } catch (err) {
      toast('Löschen fehlgeschlagen: ' + errMessage(err), 'err');
    }
  }

  function openVocabModal(item) {
    var isEdit = !!item;
    var settings = spanishSettingsSource();
    var spanishInput = h('input', { id: 'vocab-spanish-input', class: 'input', type: 'text', maxlength: '200', autocomplete: 'off', placeholder: 'z. B. La sobremesa', value: isEdit ? (item.spanish || '') : '' });
    var germanInput = h('input', { id: 'vocab-german-input', class: 'input', type: 'text', maxlength: '240', autocomplete: 'off', placeholder: 'z. B. das gemütliche Beisammensein', value: isEdit ? (item.german || '') : '' });
    var exEs = h('textarea', { id: 'vocab-example-es', class: 'input', rows: '2', maxlength: '400', placeholder: 'Beispielsatz auf Spanisch (optional)' });
    exEs.value = isEdit ? (item.example_es || '') : '';
    var exDe = h('textarea', { id: 'vocab-example-de', class: 'input', rows: '2', maxlength: '400', placeholder: 'Deutsche Übersetzung (optional)' });
    exDe.value = isEdit ? (item.example_de || '') : '';
    var topicInput = h('input', { id: 'vocab-topic-input', class: 'input', type: 'text', maxlength: '40', autocomplete: 'off', placeholder: 'z. B. alltag, kochen, reisen', value: isEdit ? (item.topic || 'alltag') : 'alltag' });
    var levelSel = h('select', { id: 'vocab-level-select', class: 'input' });
    ['A1', 'A2', 'B1', 'B2'].forEach(function (lvl) {
      var selected = isEdit ? item.level === lvl : (settings.level || 'A1') === lvl;
      levelSel.appendChild(h('option', { value: lvl, selected: selected }, lvl));
    });
    if (!isEdit && !levelSel.value) levelSel.value = 'A1';
    var notesInput = h('textarea', { id: 'vocab-notes-input', class: 'input', rows: '2', maxlength: '400', placeholder: 'Eigene Notiz, Eselsbrücke oder Aussprachehilfe (optional)' });
    notesInput.value = isEdit ? (item.notes || '') : '';

    var form = h('div', { class: 'modal-form' },
      h('div', { class: 'form-grid two' },
        formField('Spanisch *', spanishInput, null, 'vocab-spanish-input'),
        formField('Deutsch *', germanInput, null, 'vocab-german-input'),
        formField('Beispielsatz (ES)', exEs, null, 'vocab-example-es'),
        formField('Beispielsatz (DE)', exDe, null, 'vocab-example-de'),
        formField('Thema', topicInput, 'Frei wählbar, z. B. alltag, kochen, reisen.', 'vocab-topic-input'),
        formField('Niveau', levelSel, null, 'vocab-level-select')
      ),
      formField('Notizen', notesInput, null, 'vocab-notes-input')
    );

    openModal({
      title: isEdit ? 'Vokabel bearbeiten' : 'Vokabel hinzufügen',
      subtitle: 'Europäisches Spanisch · „' + getProfileName(state.profile) + '“',
      body: form,
      actions: [
        { label: 'Abbrechen', kind: 'ghost' },
        {
          label: isEdit ? 'Änderungen speichern' : 'Vokabel speichern', kind: 'primary',
          onClick: async function () {
            var spanish = spanishInput.value.trim();
            var german = germanInput.value.trim();
            if (!spanish) throw new Error('Bitte gib die spanische Vokabel oder Wendung an.');
            if (!german) throw new Error('Bitte gib die deutsche Bedeutung an.');
            var payload = {
              spanish: spanish,
              german: german,
              example_es: exEs.value.trim(),
              example_de: exDe.value.trim(),
              topic: topicInput.value.trim() || 'alltag',
              level: levelSel.value || 'A1',
              notes: notesInput.value.trim()
            };
            if (isEdit) await api('/api/admin/spanish/items/' + encodeURIComponent(item.id), { method: 'PUT', body: payload });
            else await api('/api/admin/spanish/items', { method: 'POST', body: payload });
            toast(isEdit ? 'Vokabel wurde aktualisiert.' : 'Vokabel wurde hinzugefügt.', 'ok');
            await loadSpanish(true);
          }
        }
      ]
    });
  }

  async function resetSpanishProgress(btn) {
    var ok = await confirmDialog({
      title: 'Lernfortschritt zurücksetzen?',
      message: 'Alle Vokabeln werden auf „Neu“ gesetzt. Bewertungen, Stärke und Fälligkeiten werden gelöscht.',
      detail: 'Die Vokabelliste selbst bleibt vollständig erhalten. Diese Aktion kann nicht rückgängig gemacht werden.',
      confirmLabel: 'Fortschritt zurücksetzen',
      danger: true
    });
    if (!ok) return;
    setBusy(btn, true);
    try {
      await api('/api/admin/spanish/reset', { method: 'POST' });
      toast('Lernfortschritt wurde zurückgesetzt.', 'ok');
      await loadSpanish(true);
    } catch (err) {
      toast('Zurücksetzen fehlgeschlagen: ' + errMessage(err), 'err');
    } finally {
      setBusy(btn, false);
    }
  }

  function renderSpanishView() {
    renderEmotionView();
    if (!state.spanish.data) {
      if (state.config && !state.spanishSettingsDirty) populateSpanishSettingsForm();
    } else if (!state.spanishSettingsDirty) {
      populateSpanishSettingsForm(state.spanish.data.settings);
    }
    renderSpanishStats();
    renderVocabFilters();
    renderVocabList();
  }

  /* ------------------------------------------------------------------------
     Gedächtnis (profilbezogen)
     ------------------------------------------------------------------------ */
  var MEMORY_CATEGORIES = ['fakt', 'person', 'vorliebe', 'beruf', 'projekt', 'gesundheit', 'notiz', 'import', 'wohnort', 'hobby', 'familie', 'termin'];

  function categoryLabel(cat) {
    var map = {
      fakt: 'Fakt', person: 'Person', vorliebe: 'Vorliebe', beruf: 'Beruf', projekt: 'Projekt',
      gesundheit: 'Gesundheit', notiz: 'Notiz', import: 'Import', wohnort: 'Wohnort', hobby: 'Hobby',
      familie: 'Familie', termin: 'Termin'
    };
    var key = String(cat || 'fakt').toLowerCase();
    return map[key] || humanizeKind(key);
  }

  function renderMemoryView() {
    renderMemoryList();
  }

  async function loadMemories(silent) {
    if (!state.token) return;
    var epoch = state.profileEpoch;
    var req = ++state.memory.req;
    state.memory.loading = true;
    var q = state.memory.query.trim();
    if (!state.memory.loaded && state.view === 'memory') renderMemoryList();
    try {
      var data = await api('/api/admin/memories' + (q ? '?q=' + encodeURIComponent(q) : ''));
      if (req !== state.memory.req || epoch !== state.profileEpoch) return;
      var items = data && Array.isArray(data.memories) ? data.memories : [];
      state.memory.items = items;
      state.memory.total = data && data.total !== undefined && data.total !== null ? Number(data.total) : items.length;
      state.memory.loaded = true;
      state.memory.error = null;
      state.memory.loading = false;
      if (state.view === 'memory') renderMemoryList();
    } catch (err) {
      if (req !== state.memory.req || epoch !== state.profileEpoch) return;
      if (err && (err.status === 401 || err.status === 403)) return;
      state.memory.loading = false;
      state.memory.error = errMessage(err);
      if (!silent) toast('Erinnerungen konnten nicht geladen werden: ' + errMessage(err), 'err');
      if (state.view === 'memory') renderMemoryList();
    }
  }

  function onMemorySearchInput() {
    state.memory.query = val('memory-search').trim();
    if (state.memory.loadTimer) clearTimeout(state.memory.loadTimer);
    state.memory.loadTimer = setTimeout(function () {
      state.memory.loadTimer = null;
      loadMemories(true);
    }, 260);
  }

  function buildImportanceDots(importance) {
    var n = clamp(parseInt(importance, 10) || 1, 1, 5);
    var wrap = h('span', { class: 'importance-dots', title: 'Wichtigkeit ' + n + ' von 5', 'aria-label': 'Wichtigkeit ' + n + ' von 5' });
    for (var i = 1; i <= 5; i++) wrap.appendChild(h('span', { class: 'importance-dot' + (i <= n ? ' on' : '') }));
    return wrap;
  }

  function renderMemoryList() {
    var host = byId('memory-list');
    var countEl = byId('memory-count');
    if (!host) return;
    var q = state.memory.query.trim();
    var items = state.memory.items || [];
    clearNode(host);
    if (countEl) {
      if (!state.memory.loaded && state.memory.loading) countEl.textContent = 'Wird geladen …';
      else if (state.memory.error && !state.memory.loaded) countEl.textContent = 'Nicht verfügbar';
      else if (q) countEl.textContent = state.memory.total > items.length ? items.length + ' Treffer · ' + state.memory.total + ' gesamt' : items.length + ' Treffer';
      else countEl.textContent = (state.memory.total !== undefined ? state.memory.total : items.length) + ' Erinnerung' + ((state.memory.total !== undefined ? state.memory.total : items.length) === 1 ? '' : 'en');
    }
    if (state.memory.loading && !state.memory.loaded) {
      host.appendChild(h('div', { class: 'loading-state' }, h('span', { class: 'spinner' }), 'Erinnerungen werden geladen …'));
      return;
    }
    if (state.memory.error && !state.memory.loaded) {
      host.appendChild(h('div', { class: 'empty-state' },
        h('span', { class: 'empty-icon', 'aria-hidden': 'true' }, '⚠'),
        h('strong', null, 'Erinnerungen konnten nicht geladen werden'),
        h('span', null, state.memory.error),
        h('button', { type: 'button', class: 'btn btn-sm btn-primary', onClick: function () { loadMemories(false); } }, 'Erneut versuchen')
      ));
      return;
    }
    if (!items.length) {
      if (q) {
        host.appendChild(h('div', { class: 'empty-state' },
          h('span', { class: 'empty-icon', 'aria-hidden': 'true' }, '🔎'),
          h('strong', null, 'Keine Treffer'),
          h('span', null, 'Keine Erinnerung von Profil ' + getProfileName(state.profile) + ' passt zu „' + q + '“.'),
          h('button', { type: 'button', class: 'btn btn-sm btn-ghost', onClick: function () { var inp = byId('memory-search'); if (inp) inp.value = ''; state.memory.query = ''; loadMemories(true); } }, 'Suche zurücksetzen')
        ));
      } else {
        host.appendChild(h('div', { class: 'empty-state' },
          h('span', { class: 'empty-icon', 'aria-hidden': 'true' }, '🧠'),
          h('strong', null, 'Noch keine Erinnerungen'),
          h('span', null, 'Für Profil ' + getProfileName(state.profile) + ' wurde noch nichts gespeichert. Lege die erste Erinnerung manuell an oder führe ein Gespräch.'),
          h('button', { type: 'button', class: 'btn btn-sm btn-primary', onClick: function () { openMemoryModal(null); } }, 'Erste Erinnerung anlegen')
        ));
      }
      return;
    }
    items.forEach(function (mem) {
      host.appendChild(buildMemoryCard(mem));
    });
  }

  function buildMemoryCard(mem) {
    var pinned = !!mem.pinned;
    var importance = clamp(parseInt(mem.importance, 10) || 3, 1, 5);
    var pinBtn = h('button', {
      type: 'button', class: 'btn btn-sm btn-icon pin-btn' + (pinned ? ' pinned' : ''),
      title: pinned ? 'Pin lösen' : 'Erinnerung anpinnen',
      'aria-label': pinned ? 'Pin lösen' : 'Erinnerung anpinnen',
      'aria-pressed': pinned ? 'true' : 'false'
    }, pinned ? '★' : '☆');
    pinBtn.addEventListener('click', function () { toggleMemoryPin(mem, pinBtn); });

    var editBtn = h('button', { type: 'button', class: 'btn btn-ghost btn-sm' }, 'Bearbeiten');
    editBtn.addEventListener('click', function () { openMemoryModal(mem); });
    var delBtn = h('button', { type: 'button', class: 'btn btn-danger btn-sm' }, 'Löschen');
    delBtn.addEventListener('click', function () { deleteMemory(mem); });

    var updated = mem.updated_at || mem.created_at;
    return h('article', { class: 'memory-card' + (pinned ? ' pinned' : '') },
      h('div', { class: 'memory-top' },
        h('div', { class: 'memory-tags' },
          h('span', { class: 'badge amber' }, categoryLabel(mem.category)),
          mem.memory_type ? h('span', { class: 'badge' }, String(mem.memory_type)) : null,
          mem.actor ? h('span', { class: 'badge' }, 'Avatar: ' + String(mem.actor).split(',').join(', ')) : null,
          h('span', { class: 'badge' }, buildImportanceDots(importance), h('span', null, 'Wichtigkeit ' + importance + '/5')),
          pinned ? h('span', { class: 'badge ok dot' }, 'Gepinnt') : null
        ),
        pinBtn
      ),
      h('p', { class: 'memory-content' }, mem.content || ''),
      h('div', { class: 'memory-foot' },
        h('div', { class: 'memory-meta' },
          h('span', null, 'Quelle: ', h('strong', null, mem.source || 'unbekannt')),
          mem.created_at ? h('span', { title: formatDateTime(mem.created_at) }, 'Erstellt: ', h('strong', null, formatDate(mem.created_at))) : null,
          updated ? h('span', { title: formatDateTime(updated) }, 'Aktualisiert: ', h('strong', null, formatRelative(updated))) : null
        ),
        h('div', { class: 'memory-actions' }, editBtn, delBtn)
      )
    );
  }

  async function toggleMemoryPin(mem, btn) {
    setBusy(btn, true);
    try {
      await api('/api/admin/memories/' + encodeURIComponent(mem.id), { method: 'PUT', body: { pinned: !mem.pinned } });
      toast(!mem.pinned ? 'Erinnerung wurde angepinnt.' : 'Pin wurde gelöst.', 'ok');
      await loadMemories(true);
    } catch (err) {
      toast('Pin konnte nicht geändert werden: ' + errMessage(err), 'err');
      setBusy(btn, false);
    }
  }

  async function deleteMemory(mem) {
    var ok = await confirmDialog({
      title: 'Erinnerung löschen?',
      message: 'Diese Erinnerung von Profil ' + getProfileName(state.profile) + ' wird dauerhaft gelöscht:',
      detail: '„' + (mem.content || '') + '“ – Dieser Vorgang kann nicht rückgängig gemacht werden.',
      confirmLabel: 'Erinnerung löschen',
      danger: true
    });
    if (!ok) return;
    try {
      await api('/api/admin/memories/' + encodeURIComponent(mem.id), { method: 'DELETE' });
      toast('Erinnerung wurde gelöscht.', 'ok');
      await loadMemories(true);
    } catch (err) {
      toast('Löschen fehlgeschlagen: ' + errMessage(err), 'err');
    }
  }

  function openMemoryModal(mem) {
    var isEdit = !!mem;
    var contentInput = h('textarea', { id: 'memory-content-input', class: 'input', rows: '5', maxlength: '600', placeholder: 'Was soll sich Mateo merken? Z. B. „Der Nutzer heißt Marco und wohnt in Esslingen.“' });
    contentInput.value = isEdit ? (mem.content || '') : '';
    var datalist = h('datalist', { id: 'memory-category-list' });
    MEMORY_CATEGORIES.forEach(function (c) { datalist.appendChild(h('option', { value: c })); });
    var categoryInput = h('input', { id: 'memory-category-input', class: 'input', type: 'text', list: 'memory-category-list', maxlength: '30', autocomplete: 'off', placeholder: 'z. B. fakt, person, vorliebe', value: isEdit ? (mem.category || 'fakt') : 'fakt' });
    var importanceInput = h('input', { id: 'memory-importance-input', type: 'range', min: '1', max: '5', step: '1', value: isEdit ? String(clamp(parseInt(mem.importance, 10) || 3, 1, 5)) : '3' });
    var importanceOut = h('output', { id: 'memory-importance-out', class: 'range-value', for: 'memory-importance-input' }, (isEdit ? clamp(parseInt(mem.importance, 10) || 3, 1, 5) : 3) + ' / 5');
    importanceInput.addEventListener('input', function () { importanceOut.textContent = importanceInput.value + ' / 5'; });
    var pinnedInput = h('input', { id: 'memory-pinned-input', type: 'checkbox', checked: isEdit ? !!mem.pinned : false });
    var body = h('div', { class: 'modal-form' },
      formField('Inhalt *', contentInput, 'Kurz, klar und in ganzen Sätzen – maximal 600 Zeichen.', 'memory-content-input'),
      datalist,
      h('div', { class: 'form-grid two' },
        formField('Kategorie', categoryInput, 'Bestehende Kategorie wählen oder eine neue eingeben.', 'memory-category-input'),
        h('div', { class: 'field' },
          h('div', { class: 'range-head' }, h('label', { for: 'memory-importance-input' }, 'Wichtigkeit'), importanceOut),
          importanceInput,
          h('div', { class: 'range-scale' }, h('span', null, '1 – nebenbei'), h('span', null, '5 – sehr wichtig'))
        )
      ),
      h('label', { class: 'toggle-row', for: 'memory-pinned-input' },
        h('span', { class: 'toggle-copy' },
          h('span', { class: 'toggle-title' }, 'Erinnerung anpinnen'),
          h('span', { class: 'hint' }, 'Gepinnte Erinnerungen werden bevorzugt berücksichtigt und stehen in der Liste oben.')
        ),
        h('span', { class: 'switch' }, pinnedInput, h('span', { class: 'switch-track' }))
      )
    );

    openModal({
      title: isEdit ? 'Erinnerung bearbeiten' : 'Neue Erinnerung',
      subtitle: 'Profil: ' + getProfileName(state.profile) + ' – Erinnerungen sind strikt getrennt.',
      body: body,
      actions: [
        { label: 'Abbrechen', kind: 'ghost' },
        {
          label: isEdit ? 'Änderungen speichern' : 'Erinnerung speichern', kind: 'primary',
          onClick: async function () {
            var content = contentInput.value.replace(/\s+/g, ' ').trim();
            if (content.length < 2) throw new Error('Bitte gib einen Inhalt mit mindestens 2 Zeichen an.');
            if (content.length > 600) throw new Error('Der Inhalt darf höchstens 600 Zeichen lang sein.');
            var payload = {
              content: content,
              category: categoryInput.value.trim().toLowerCase() || 'fakt',
              importance: clamp(parseInt(importanceInput.value, 10) || 3, 1, 5),
              pinned: !!pinnedInput.checked
            };
            if (isEdit) await api('/api/admin/memories/' + encodeURIComponent(mem.id), { method: 'PUT', body: payload });
            else await api('/api/admin/memories', { method: 'POST', body: payload });
            toast(isEdit ? 'Erinnerung wurde aktualisiert.' : 'Erinnerung wurde gespeichert.', 'ok');
            await loadMemories(true);
          }
        }
      ]
    });
  }

  async function clearAllMemories(btn) {
    var profileName = getProfileName(state.profile);
    var ok = await confirmDialog({
      title: 'Alle Erinnerungen löschen?',
      message: 'Alle Erinnerungen von Profil ' + profileName + ' werden dauerhaft gelöscht. Andere Profile sind nicht betroffen.',
      detail: 'Diese Aktion kann nicht rückgängig gemacht werden. Exportiere vorher deine Erinnerungen, wenn du sie sichern möchtest.',
      confirmLabel: 'Alles löschen',
      danger: true
    });
    if (!ok) return;
    setBusy(btn, true);
    try {
      var data = await api('/api/admin/memories', { method: 'DELETE' });
      var n = data && data.deleted !== undefined ? data.deleted : 0;
      toast(n + ' Erinnerung' + (n === 1 ? '' : 'en') + ' gelöscht.', 'ok');
      await loadMemories(true);
    } catch (err) {
      toast('Löschen fehlgeschlagen: ' + errMessage(err), 'err');
    } finally {
      setBusy(btn, false);
    }
  }

  async function exportMemories(btn) {
    setBusy(btn, true);
    try {
      var data = await api('/api/admin/memories/export');
      var text;
      if (typeof data === 'string') text = data;
      else text = JSON.stringify(data, null, 2);
      downloadText(text, 'visible-ai-gedaechtnis-' + state.profile + '-' + dateStamp() + '.json', 'application/json;charset=utf-8');
      toast('Erinnerungen wurden exportiert.', 'ok');
    } catch (err) {
      toast('Export fehlgeschlagen: ' + errMessage(err), 'err');
    } finally {
      setBusy(btn, false);
    }
  }

  function openImportModal() {
    var fileInput = h('input', { id: 'memory-import-file', class: 'input file-input', type: 'file', accept: 'application/json,.json,text/plain' });
    var fileHint = h('p', { class: 'hint' }, 'Wähle eine JSON-Exportdatei oder füge den JSON-Inhalt unten ein.');
    var textarea = h('textarea', { id: 'memory-import-json', class: 'input textarea-lg', rows: '9', spellcheck: 'false', placeholder: '{\n  "memories": [\n    { "content": "Der Nutzer heißt Marco.", "category": "person", "importance": 5, "pinned": true }\n  ]\n}' });
    var replaceInput = h('input', { id: 'memory-import-replace', type: 'checkbox' });
    var body = h('div', { class: 'modal-form' },
      formField('Datei auswählen', fileInput, null, 'memory-import-file'),
      fileHint,
      formField('JSON-Inhalt *', textarea, 'Akzeptiert eine Liste von Erinnerungen oder ein Exportobjekt mit dem Feld „memories“.', 'memory-import-json'),
      h('label', { class: 'toggle-row', for: 'memory-import-replace' },
        h('span', { class: 'toggle-copy' },
          h('span', { class: 'toggle-title' }, 'Bestehende Erinnerungen ersetzen'),
          h('span', { class: 'hint' }, 'Achtung: Wenn aktiviert, werden alle bisherigen Erinnerungen von Profil ' + getProfileName(state.profile) + ' vor dem Import gelöscht.')
        ),
        h('span', { class: 'switch' }, replaceInput, h('span', { class: 'switch-track' }))
      )
    );
    fileInput.addEventListener('change', function () {
      var f = fileInput.files && fileInput.files[0] ? fileInput.files[0] : null;
      if (!f) return;
      if (f.size > 5 * 1024 * 1024) {
        fileHint.textContent = 'Die Datei ist zu groß (maximal 5 MB).';
        fileHint.classList.add('warn-text');
        fileInput.value = '';
        return;
      }
      var reader = new FileReader();
      reader.addEventListener('load', function () {
        textarea.value = String(reader.result || '');
        fileHint.textContent = 'Datei geladen: ' + f.name;
        fileHint.classList.remove('warn-text');
      });
      reader.addEventListener('error', function () {
        fileHint.textContent = 'Die Datei konnte nicht gelesen werden.';
        fileHint.classList.add('warn-text');
      });
      reader.readAsText(f);
    });

    openModal({
      title: 'Erinnerungen importieren',
      subtitle: 'Profil: ' + getProfileName(state.profile) + ' – bestehende Einträge bleiben ohne Häkchen erhalten.',
      body: body,
      wide: true,
      actions: [
        { label: 'Abbrechen', kind: 'ghost' },
        {
          label: 'Importieren', kind: 'primary',
          onClick: async function () {
            var raw = textarea.value.trim();
            if (!raw) throw new Error('Bitte wähle eine Datei aus oder füge JSON-Inhalt ein.');
            var parsed;
            try { parsed = JSON.parse(raw); }
            catch (e) { throw new Error('Ungültiges JSON. Bitte prüfe die Datei oder den eingefügten Inhalt.'); }
            var list = null;
            if (Array.isArray(parsed)) list = parsed;
            else if (parsed && Array.isArray(parsed.memories)) list = parsed.memories;
            else if (parsed && Array.isArray(parsed.items)) list = parsed.items;
            if (!list) throw new Error('Das JSON enthält keine gültige Liste von Erinnerungen (Array oder Feld „memories“).');
            if (!list.length) throw new Error('Die Importliste ist leer – es gibt nichts zu importieren.');
            var items = [];
            for (var i = 0; i < list.length; i++) {
              var entry = list[i];
              if (typeof entry === 'string') {
                if (!entry.trim()) throw new Error('Eintrag ' + (i + 1) + ' ist leer.');
                items.push({ content: entry.trim() });
              } else if (entry && typeof entry === 'object') {
                if (typeof entry.content !== 'string' || !entry.content.trim()) throw new Error('Eintrag ' + (i + 1) + ' hat keinen gültigen Inhalt (Feld „content“).');
                items.push(entry);
              } else {
                throw new Error('Eintrag ' + (i + 1) + ' hat ein ungültiges Format.');
              }
            }
            var data = await api('/api/admin/memories/import', { method: 'POST', body: { items: items, replace: !!replaceInput.checked } });
            var n = data && data.imported !== undefined ? data.imported : items.length;
            toast(n + ' Erinnerung' + (n === 1 ? '' : 'en') + ' importiert.', 'ok');
            await loadMemories(true);
          }
        }
      ]
    });
  }

  /* ------------------------------------------------------------------------
     Gespräche (profilbezogen)
     ------------------------------------------------------------------------ */
  function findConversation(id) {
    var items = state.conversations.items || [];
    for (var i = 0; i < items.length; i++) if (String(items[i].id) === String(id)) return items[i];
    return null;
  }

  function renderConversationsView() {
    renderConvList();
    renderConversationDetail();
  }

  function sortConversations(list) {
    return list.slice().sort(function (a, b) {
      var ad = parseDate(a && (a.updated_at || a.created_at), false);
      var bd = parseDate(b && (b.updated_at || b.created_at), false);
      return (bd ? bd.getTime() : 0) - (ad ? ad.getTime() : 0);
    });
  }

  async function loadConversations(silent) {
    if (!state.token) return;
    var epoch = state.profileEpoch;
    if (state.conversations.loading) return;
    state.conversations.loading = true;
    if (state.view === 'conversations' && !state.conversations.loaded) renderConvList();
    try {
      var data = await api('/api/admin/conversations');
      if (epoch !== state.profileEpoch) return;
      var items = data && Array.isArray(data.conversations) ? sortConversations(data.conversations) : [];
      state.conversations.items = items;
      state.conversations.loaded = true;
      state.conversations.loading = false;
      state.conversations.error = null;
      if (state.view === 'conversations') renderConvList();
      var activeId = state.conversations.activeId;
      var exists = activeId !== null && activeId !== undefined && !!findConversation(activeId);
      if (!exists) {
        if (items.length) {
          var pick = null;
          for (var i = 0; i < items.length; i++) if (items[i].active) { pick = items[i]; break; }
          if (!pick) pick = items[0];
          if (state.view === 'conversations') {
            selectConversation(pick.id);
          } else {
            state.conversations.activeId = pick.id;
            state.conversations.messages = [];
          }
        } else {
          state.conversations.activeId = null;
          state.conversations.messages = [];
          if (state.view === 'conversations') renderConversationDetail();
        }
      } else if (state.view === 'conversations' && state.conversations.messagesLoading) {
        renderConversationDetail();
      }
    } catch (err) {
      if (epoch !== state.profileEpoch) return;
      if (err && (err.status === 401 || err.status === 403)) return;
      state.conversations.loading = false;
      state.conversations.error = errMessage(err);
      if (!silent) toast('Gespräche konnten nicht geladen werden: ' + errMessage(err), 'err');
      if (state.view === 'conversations') renderConvList();
    }
  }

  function renderConvList() {
    var host = byId('conv-list');
    var countEl = byId('conv-count');
    if (!host) return;
    clearNode(host);
    var conv = state.conversations;
    if (countEl) {
      if (conv.loading && !conv.loaded) countEl.textContent = 'Wird geladen …';
      else if (conv.error && !conv.loaded) countEl.textContent = 'Nicht verfügbar';
      else {
        var activeCount = (conv.items || []).filter(function (c) { return c && c.active; }).length;
        countEl.textContent = (conv.items || []).length + ' Gespräch' + ((conv.items || []).length === 1 ? '' : 'e') + (activeCount ? ' · ' + activeCount + ' aktiv' : '');
      }
    }
    if (conv.loading && !conv.loaded) {
      host.appendChild(h('div', { class: 'loading-state' }, h('span', { class: 'spinner' }), 'Gespräche werden geladen …'));
      return;
    }
    if (conv.error && !conv.loaded) {
      host.appendChild(h('div', { class: 'empty-state' },
        h('strong', null, 'Gespräche nicht verfügbar'),
        h('span', null, conv.error),
        h('button', { type: 'button', class: 'btn btn-sm btn-primary', onClick: function () { loadConversations(false); } }, 'Erneut versuchen')
      ));
      return;
    }
    var items = conv.items || [];
    if (!items.length) {
      host.appendChild(h('div', { class: 'empty-state' },
        h('span', { class: 'empty-icon', 'aria-hidden': 'true' }, '💬'),
        h('strong', null, 'Noch keine Gespräche'),
        h('span', null, 'Starte ein neues Gespräch für Profil ' + getProfileName(state.profile) + '.')
      ));
      return;
    }
    items.forEach(function (c) {
      var isActive = String(c.id) === String(conv.activeId);
      var btn = h('button', { type: 'button', class: 'conv-item' + (isActive ? ' active' : ''), 'aria-current': isActive ? 'true' : null },
        h('div', { class: 'conv-item-top' },
          h('span', { class: 'conv-item-title' }, c.title || 'Gespräch'),
          h('span', { class: 'conv-item-badges' },
            c.active ? h('span', { class: 'badge ok dot' }, 'Aktiv') : h('span', { class: 'badge neutral' }, 'Archiviert')
          )
        ),
        h('div', { class: 'conv-item-meta' },
          h('span', null, (Number(c.message_count) || 0) + ' Nachricht' + ((Number(c.message_count) || 0) === 1 ? '' : 'en')),
          h('span', { title: formatDateTime(c.updated_at || c.created_at) }, formatRelative(c.updated_at || c.created_at))
        )
      );
      btn.addEventListener('click', function () { selectConversation(c.id); });
      host.appendChild(btn);
    });
  }

  function selectConversation(id) {
    state.conversations.activeId = id;
    renderConvList();
    loadMessages(id);
  }

  async function loadMessages(id) {
    if (!state.token) return;
    var epoch = state.profileEpoch;
    var myEpoch = ++state.conversations.epoch;
    state.conversations.messages = [];
    state.conversations.messagesLoading = true;
    state.conversations.messagesError = null;
    renderConversationDetail();
    try {
      var data = await api('/api/admin/conversations/' + encodeURIComponent(id) + '/messages');
      if (epoch !== state.profileEpoch || myEpoch !== state.conversations.epoch) return;
      state.conversations.messages = data && Array.isArray(data.messages) ? data.messages : [];
      state.conversations.messagesLoading = false;
      if (state.view === 'conversations') renderConversationDetail();
    } catch (err) {
      if (epoch !== state.profileEpoch || myEpoch !== state.conversations.epoch) return;
      if (err && (err.status === 401 || err.status === 403)) return;
      state.conversations.messagesLoading = false;
      state.conversations.messagesError = errMessage(err);
      if (state.view === 'conversations') renderConversationDetail();
      toast('Nachrichten konnten nicht geladen werden: ' + errMessage(err), 'err');
    }
  }

  function messageMetaChips(meta) {
    var m = meta;
    if (typeof m === 'string') { try { m = JSON.parse(m); } catch (e) { m = null; } }
    if (!m || typeof m !== 'object' || Array.isArray(m)) return [];
    var chips = [];
    if (m.latency_ms !== undefined && m.latency_ms !== null) chips.push('Latenz ' + formatMs(m.latency_ms));
    if (m.total_tts_s !== undefined && m.total_tts_s !== null) chips.push('TTS ' + formatSeconds(m.total_tts_s));
    else if (m.tts === true) chips.push('TTS');
    if (m.source) chips.push('Quelle: ' + m.source);
    if (m.chunks !== undefined && m.chunks !== null) chips.push(m.chunks + ' Chunk' + (Number(m.chunks) === 1 ? '' : 's'));
    if (m.turn_id !== undefined && m.turn_id !== null) chips.push('Turn ' + m.turn_id);
    if (m.image === true) chips.push('Bild');
    if (m.mode) chips.push('Modus: ' + (MODE_LABELS[m.mode] || m.mode));
    if (m.error) chips.push('Fehler: ' + String(m.error).slice(0, 80));
    return chips;
  }

  function renderConversationDetail() {
    var head = byId('conv-detail-head');
    var messagesHost = byId('conv-messages');
    if (!head || !messagesHost) return;
    var conv = state.conversations;
    var c = conv.activeId !== null ? findConversation(conv.activeId) : null;
    clearNode(head);
    clearNode(messagesHost);
    if (!c) {
      if (conv.loading || !conv.loaded) {
        messagesHost.appendChild(h('div', { class: 'loading-state' }, h('span', { class: 'spinner' }), 'Gesprächsverlauf wird geladen …'));
      } else {
        messagesHost.appendChild(h('div', { class: 'empty-state' },
          h('span', { class: 'empty-icon', 'aria-hidden': 'true' }, '💬'),
          h('strong', null, 'Kein Gespräch ausgewählt'),
          h('span', null, 'Wähle links ein Gespräch aus oder starte ein neues Gespräch.')
        ));
      }
      return;
    }

    var exportJsonBtn = h('button', { type: 'button', class: 'btn btn-sm btn-ghost' }, 'Export JSON');
    var exportTxtBtn = h('button', { type: 'button', class: 'btn btn-sm btn-ghost' }, 'Export Text');
    var delBtn = h('button', { type: 'button', class: 'btn btn-sm btn-danger' }, 'Löschen');
    exportJsonBtn.addEventListener('click', function () { exportConversation(c, 'json', exportJsonBtn); });
    exportTxtBtn.addEventListener('click', function () { exportConversation(c, 'text', exportTxtBtn); });
    delBtn.addEventListener('click', function () { deleteConversation(c, delBtn); });

    head.appendChild(h('div', null,
      h('p', { class: 'eyebrow' }, c.active ? 'Aktives Gespräch' : 'Archiviertes Gespräch'),
      h('h2', { class: 'conv-detail-title' }, c.title || 'Gespräch'),
      h('div', { class: 'conv-detail-meta' },
        h('span', { class: 'badge ' + (c.active ? 'ok dot' : 'neutral') }, c.active ? 'Aktiv' : 'Archiviert'),
        h('span', { class: 'badge' }, (Number(c.message_count) || (conv.messages ? conv.messages.length : 0)) + ' Nachrichten'),
        h('span', { title: formatDateTime(c.created_at) }, 'Erstellt: ' + formatDateTime(c.created_at)),
        c.updated_at ? h('span', { title: formatDateTime(c.updated_at) }, 'Aktualisiert: ' + formatRelative(c.updated_at)) : null
      )
    ));
    head.appendChild(h('div', { class: 'conv-detail-actions' }, exportJsonBtn, exportTxtBtn, delBtn));

    if (conv.messagesLoading) {
      messagesHost.appendChild(h('div', { class: 'loading-state' }, h('span', { class: 'spinner' }), 'Nachrichten werden geladen …'));
      return;
    }
    if (conv.messagesError) {
      messagesHost.appendChild(h('div', { class: 'empty-state' },
        h('span', { class: 'empty-icon', 'aria-hidden': 'true' }, '⚠'),
        h('strong', null, 'Nachrichten konnten nicht geladen werden'),
        h('span', null, conv.messagesError),
        h('button', { type: 'button', class: 'btn btn-sm btn-primary', onClick: function () { loadMessages(c.id); } }, 'Erneut versuchen')
      ));
      return;
    }
    var msgs = conv.messages || [];
    if (!msgs.length) {
      messagesHost.appendChild(h('div', { class: 'empty-state' },
        h('span', { class: 'empty-icon', 'aria-hidden': 'true' }, '📝'),
        h('strong', null, 'Noch keine Nachrichten'),
        h('span', null, 'In diesem Gespräch wurde bisher nichts gesagt oder geschrieben.')
      ));
      return;
    }
    msgs.forEach(function (m) {
      var role = m.role === 'user' ? 'user' : (m.role === 'assistant' ? 'assistant' : String(m.role || 'system'));
      var roleLabel = role === 'user' ? 'Du' : (role === 'assistant' ? companionName() : humanizeKind(role));
      var chips = messageMetaChips(m.meta);
      var metaRow = h('div', { class: 'msg-meta' });
      chips.forEach(function (chip) { metaRow.appendChild(h('span', { class: 'meta-chip' }, chip)); });
      messagesHost.appendChild(h('div', { class: 'msg ' + role },
        h('div', { class: 'msg-head' },
          h('span', { class: 'msg-role' }, roleLabel),
          h('span', { title: formatDateTime(m.created_at) }, formatDateTime(m.created_at))
        ),
        h('div', { class: 'msg-text' }, m.content || ''),
        chips.length ? metaRow : null
      ));
    });
    setTimeout(function () { try { messagesHost.scrollTop = messagesHost.scrollHeight; } catch (e) {} }, 0);
  }

  function exportConversation(c, format, btn) {
    var msgs = state.conversations.messages || [];
    var baseName = 'gespraech-' + slugify(c.title) + '-' + dateStamp();
    if (format === 'json') {
      downloadJson({
        exported_at: new Date().toISOString(),
        profile: state.profile,
        profile_name: getProfileName(state.profile),
        conversation: c,
        messages: msgs.map(function (m) {
          var copy = Object.assign({}, m);
          return copy;
        })
      }, baseName + '.json');
    } else {
      var lines = [];
      lines.push((c.title || 'Gespräch') + ' – ' + companionName());
      lines.push('Profil: ' + getProfileName(state.profile));
      lines.push('Erstellt: ' + formatDateTime(c.created_at) + (c.updated_at ? ' · Aktualisiert: ' + formatDateTime(c.updated_at) : ''));
      lines.push('Nachrichten: ' + msgs.length);
      lines.push('------------------------------------------------------------');
      lines.push('');
      msgs.forEach(function (m) {
        var roleLabel = m.role === 'user' ? 'Du' : (m.role === 'assistant' ? companionName() : humanizeKind(m.role || 'system'));
        lines.push('[' + formatDateTime(m.created_at) + '] ' + roleLabel + ':');
        lines.push(String(m.content || ''));
        var chips = messageMetaChips(m.meta);
        if (chips.length) lines.push('(' + chips.join(' | ') + ')');
        lines.push('');
      });
      downloadText(lines.join('\n'), baseName + '.txt', 'text/plain;charset=utf-8');
    }
    toast('Gespräch wurde exportiert.', 'ok');
  }

  function openNewConversationModal() {
    var titleInput = h('input', { id: 'conv-title-input', class: 'input', type: 'text', maxlength: '120', autocomplete: 'off', placeholder: 'Gespräch mit ' + companionName() });
    var body = h('div', { class: 'modal-form' },
      formField('Titel (optional)', titleInput, 'Leer lassen für „Gespräch mit ' + companionName() + '“.', 'conv-title-input'),
      h('p', { class: 'hint' }, 'Das bisher aktive Gespräch wird archiviert und bleibt im Verlauf vollständig lesbar. Neue Nachrichten landen im neuen Gespräch.')
    );
    openModal({
      title: 'Neues Gespräch',
      subtitle: 'Profil: ' + getProfileName(state.profile) + ' – ein neues Gespräch beginnt mit leerem Kontext.',
      body: body,
      actions: [
        { label: 'Abbrechen', kind: 'ghost' },
        {
          label: 'Gespräch starten', kind: 'primary',
          onClick: async function () {
            var title = titleInput.value.trim();
            var payload = title ? { title: title } : {};
            var data = await api('/api/admin/conversations/new', { method: 'POST', body: payload });
            var newConv = data && data.conversation ? data.conversation : null;
            if (newConv && newConv.id) {
              state.conversations.activeId = newConv.id;
              state.conversations.messages = [];
              state.conversations.loaded = false;
            }
            toast('Neues Gespräch wurde erstellt.', 'ok');
            await loadConversations(true);
            if (newConv && newConv.id) {
              state.conversations.activeId = newConv.id;
              if (state.view === 'conversations') {
                renderConvList();
                await loadMessages(newConv.id);
              }
            }
            scheduleOverviewRefresh(300);
          }
        }
      ]
    });
  }

  async function deleteConversation(c, btn) {
    var ok = await confirmDialog({
      title: 'Gespräch löschen?',
      message: 'Das Gespräch „' + (c.title || 'Gespräch') + '“ mit ' + (Number(c.message_count) || 0) + ' Nachricht' + ((Number(c.message_count) || 0) === 1 ? '' : 'en') + ' wird dauerhaft gelöscht.',
      detail: c.active ? 'Es ist das aktive Gespräch. Nach dem Löschen wird – falls vorhanden – ein anderes Gespräch ausgewählt.' : 'Dieser Vorgang kann nicht rückgängig gemacht werden.',
      confirmLabel: 'Gespräch löschen',
      danger: true
    });
    if (!ok) return;
    setBusy(btn, true);
    try {
      await api('/api/admin/conversations/' + encodeURIComponent(c.id), { method: 'DELETE' });
      if (String(state.conversations.activeId) === String(c.id)) {
        state.conversations.activeId = null;
        state.conversations.messages = [];
        state.conversations.epoch++;
        state.conversations.messagesLoading = false;
        state.conversations.messagesError = null;
      }
      toast('Gespräch wurde gelöscht.', 'ok');
      await loadConversations(true);
      scheduleOverviewRefresh(300);
    } catch (err) {
      toast('Löschen fehlgeschlagen: ' + errMessage(err), 'err');
      setBusy(btn, false);
    }
  }

  /* ------------------------------------------------------------------------
     Geräte & Sicherheit
     ------------------------------------------------------------------------ */
  function renderDevicesView() {
    renderTlsCards();
    renderDevicePairingCard();
    renderDeviceTable();
  }

  function renderTlsCards() {
    var ov = state.overview || {};
    var tls = ov.tls || {};
    var details = byId('tls-details');
    var ca = byId('tls-ca');
    var days = Number(tls.days_left);
    var validBadge;
    if (isFinite(days) && days > 0) {
      validBadge = h('span', { class: 'badge ' + (days < 30 ? 'warn dot' : 'ok dot') }, days >= 1 ? 'Noch ' + Math.round(days) + ' Tage gültig' : 'Noch unter 1 Tag gültig');
    } else {
      validBadge = h('span', { class: 'badge err dot' }, 'Abgelaufen oder fehlt');
    }

    if (details) {
      clearNode(details);
      details.appendChild(makeCardHead('TLS-Zertifikat', 'Verschlüsselte Verbindungen im lokalen Netz.', validBadge, 'tls-title'));
      var fp = tls.fingerprint || '';
      var fpWrap = h('div', { class: 'tls-block' }, h('span', { class: 'tls-label' }, 'Fingerprint (SHA-256)'));
      if (fp) {
        var fpBtn = h('button', { type: 'button', class: 'copy-mini' }, 'Kopieren');
        fpBtn.addEventListener('click', function () { copyText(fp, 'Server-Fingerprint kopiert.'); });
        fpWrap.appendChild(h('div', { class: 'fingerprint' }, h('code', null, fp), fpBtn));
      } else fpWrap.appendChild(h('p', { class: 'hint' }, 'Kein Server-Fingerprint verfügbar.'));
      details.appendChild(fpWrap);

      var sans = Array.isArray(tls.sans) ? tls.sans : [];
      var sanWrap = h('div', { class: 'tls-block' }, h('span', { class: 'tls-label' }, 'Gültig für (SANs)'));
      if (sans.length) sanWrap.appendChild(h('div', { class: 'san-list' }, sans.map(function (s) { return h('span', { class: 'san-chip' }, s); })));
      else sanWrap.appendChild(h('p', { class: 'hint' }, 'Keine SAN-Einträge gemeldet.'));
      details.appendChild(sanWrap);

      details.appendChild(h('div', { class: 'tls-foot' },
        validBadge,
        h('span', { class: 'hint' }, 'Bei Ablauf oder neuer LAN-IP wird das Zertifikat automatisch erneuert.'),
        h('a', { class: 'btn btn-sm btn-primary', href: '/ca.crt', download: 'visible-ai-ca.crt' }, 'CA-Zertifikat herunterladen')
      ));
    }

    if (ca) {
      clearNode(ca);
      ca.appendChild(makeCardHead('CA-Zertifikat', 'Einmalig auf jedem Gerät installieren und vertrauen.', null, 'tls-ca-title'));
      ca.appendChild(h('p', { class: 'tls-ca-copy' }, 'Alle Geräte im Haushalt vertrauen derselben lokalen Zertifizierungsstelle. Lade das CA-Zertifikat herunter und installiere es auf iPhone, iPad oder Android – danach gibt es keine Zertifikatswarnungen mehr.'));
      var cafp = tls.ca_fingerprint || '';
      var caWrap = h('div', { class: 'tls-block' }, h('span', { class: 'tls-label' }, 'CA-Fingerprint (SHA-256)'));
      if (cafp) {
        var caBtn = h('button', { type: 'button', class: 'copy-mini' }, 'Kopieren');
        caBtn.addEventListener('click', function () { copyText(cafp, 'CA-Fingerprint kopiert.'); });
        caWrap.appendChild(h('div', { class: 'fingerprint' }, h('code', null, cafp), caBtn));
      } else caWrap.appendChild(h('p', { class: 'hint' }, 'Kein CA-Fingerprint verfügbar.'));
      ca.appendChild(caWrap);
      ca.appendChild(h('div', { class: 'button-row' },
        h('a', { class: 'btn btn-sm btn-primary', href: '/ca.crt', download: 'visible-ai-ca.crt' }, 'CA-Zertifikat herunterladen'),
        h('span', { class: 'hint' }, 'Datei: /ca.crt')
      ));
      ca.appendChild(h('p', { class: 'hint field-gap' }, 'Hinweis: Das Zertifikat allein reicht auf iOS nicht – aktiviere zusätzlich unter „Einstellungen → Allgemein → Info → Zertifikatssignatur“ die vollständige Vertrauensstellung.'));
    }
  }

  function renderDevicePairingCard() {
    var host = byId('dev-pairing');
    if (!host) return;
    var pairing = state.overview && state.overview.pairing ? state.overview.pairing : null;
    var active = !!(pairing && pairing.code);
    clearNode(host);
    host.appendChild(makeCardHead('Pairing-QR', 'Neues Gerät sicher mit deinem Mateo-Server verbinden.', active ? h('span', { class: 'badge ok dot' }, 'Aktiv') : h('span', { class: 'badge neutral dot' }, 'Kein Code'), 'dev-pairing-title'));
    if (!active) {
      host.appendChild(h('div', { class: 'empty-state' },
        h('span', { class: 'empty-icon', 'aria-hidden': 'true' }, '📷'),
        h('strong', null, 'Kein aktiver Pairing-Code'),
        h('span', null, 'Erzeuge einen Code, um ein Gerät zu koppeln. Der QR-Code erscheint hier und in der Übersicht.'),
        h('button', { type: 'button', class: 'btn btn-sm btn-primary', onClick: function (ev) { createPairing(ev.currentTarget); } }, 'Neuen Code erzeugen')
      ));
      return;
    }
    var exp = Number(pairing.expires_at) || 0;
    var qrWrap = pairing.qr_data_url
      ? h('div', { class: 'qr-box' }, h('img', { src: pairing.qr_data_url, alt: 'Pairing-QR-Code' }))
      : h('div', { class: 'qr-box qr-empty-box' }, 'QR-Code nicht verfügbar');
    var codeWrap = h('div', { class: 'pairing-body' },
      h('div', { class: 'pairing-meta' },
        h('span', { class: 'countdown js-countdown', 'data-expires': String(exp) }, countdownLabel(exp)),
        h('span', { class: 'badge' }, 'Einmalig gültig')
      ),
      h('p', { class: 'pairing-note' }, 'Scanne den QR-Code mit der Companion-App oder gib den Code manuell ein. Nach erfolgreicher Kopplung ist der Code sofort verbraucht.')
    );
    host.appendChild(h('div', { class: 'qr-layout' }, qrWrap, codeWrap));
    host.appendChild(h('div', { class: 'pairing-code-row field-gap' },
      h('div', { class: 'pairing-code' }, formatPairingCode(pairing.code))
    ));
    host.appendChild(h('div', { class: 'button-row' },
      h('button', { type: 'button', class: 'btn btn-primary btn-sm', onClick: function (ev) { createPairing(ev.currentTarget); } }, 'Neuer Code'),
      h('button', { type: 'button', class: 'btn btn-danger btn-sm', onClick: function (ev) { revokePairing(ev.currentTarget); } }, 'Code ungültig machen'),
      pairing.qr_data_url ? h('a', { class: 'btn btn-ghost btn-sm', href: pairing.qr_data_url, download: 'visible-ai-pairing.png' }, 'QR-Code herunterladen') : null
    ));
  }

  function renderDeviceTable() {
    var body = byId('device-table-body');
    var empty = byId('device-empty');
    var table = byId('device-table');
    var wrap = table ? table.parentNode : null;
    var countEl = byId('device-count');
    if (!body) return;
    clearNode(body);
    var devices = state.overview && Array.isArray(state.overview.devices) ? state.overview.devices.slice() : [];
    devices.sort(function (a, b) {
      var ao = a && a.online && !a.revoked ? 0 : 1;
      var bo = b && b.online && !b.revoked ? 0 : 1;
      if (ao !== bo) return ao - bo;
      return (parseDate(b && b.last_seen, false) || 0) - (parseDate(a && a.last_seen, false) || 0);
    });
    var online = devices.filter(function (d) { return d && d.online && !d.revoked; }).length;
    if (countEl) countEl.textContent = devices.length ? devices.length + ' Gerät' + (devices.length === 1 ? '' : 'e') + ' · ' + online + ' online' : 'Keine Geräte gekoppelt';
    if (!devices.length) {
      if (wrap) wrap.classList.add('hidden');
      if (empty) {
        clearNode(empty);
        empty.classList.remove('hidden');
        empty.appendChild(h('span', { class: 'empty-icon', 'aria-hidden': 'true' }, '📱'));
        empty.appendChild(h('strong', null, 'Noch keine Geräte gekoppelt'));
        empty.appendChild(h('span', null, 'Erzeuge oben einen Pairing-Code und verbinde dein erstes Gerät.'));
      }
      return;
    }
    if (wrap) wrap.classList.remove('hidden');
    if (empty) empty.classList.add('hidden');

    devices.forEach(function (d) {
      var revoked = !!d.revoked;
      var onlineNow = !!d.online && !revoked;
      var stateLabel = STATE_LABELS[d.state] || humanizeKind(d.state || 'idle');
      var nameCell = h('div', { class: 'device-name' },
        h('strong', null, d.name || 'Unbenanntes Gerät'),
        h('span', { class: 'device-id', title: d.id || '' }, d.id || '')
      );
      var modeBits = [MODE_LABELS[d.mode] || d.mode || 'Automatisch'];
      if (d.session_mode && d.session_mode !== d.mode) modeBits.push('Sitzung: ' + (MODE_LABELS[d.session_mode] || d.session_mode));
      var modeCell = h('div', { class: 'device-name' },
        h('span', { class: 'device-mode' }, modeBits[0]),
        d.profile ? h('span', { class: 'device-id' }, 'Profil: ' + getProfileName(d.profile)) : null
      );
      var statusCell = h('div', { class: 'chip-row' },
        revoked
          ? h('span', { class: 'badge neutral dot' }, 'Widerrufen')
          : h('span', { class: 'badge ' + (onlineNow ? 'ok dot' : 'neutral dot') }, onlineNow ? 'Online' : 'Offline'),
        !revoked && onlineNow ? h('span', { class: 'badge' }, stateLabel) : null,
        onlineNow && d.wake_listening ? h('span', { class: 'badge amber dot' }, 'Aktiv') : null,
        onlineNow && !d.wake_listening && d.wake_passive ? h('span', { class: 'badge info dot' }, 'Passiv') : null
      );
      var lastCell = h('div', { class: 'device-lastseen' },
        h('span', null, formatRelative(d.last_seen)),
        h('small', { title: formatDateTime(d.last_seen) }, formatDateTime(d.last_seen))
      );

      var renameBtn = h('button', { type: 'button', class: 'btn btn-ghost btn-sm', disabled: revoked, title: 'Gerät umbenennen' }, 'Umbenennen');
      var modeBtn = h('button', { type: 'button', class: 'btn btn-ghost btn-sm', disabled: revoked, title: 'Modus ändern' }, 'Modus');
      var revokeBtn = h('button', { type: 'button', class: 'btn btn-danger btn-sm', disabled: revoked, title: 'Zugriff widerrufen' }, 'Revoke');
      var deleteBtn = h('button', { type: 'button', class: 'btn btn-danger btn-sm', title: 'Gerät dauerhaft löschen' }, 'Löschen');
      renameBtn.addEventListener('click', function () { openDeviceRenameModal(d); });
      modeBtn.addEventListener('click', function () { openDeviceModeModal(d); });
      revokeBtn.addEventListener('click', function () { revokeDevice(d, revokeBtn); });
      deleteBtn.addEventListener('click', function () { deleteDevice(d, deleteBtn); });

      body.appendChild(h('tr', { class: revoked ? 'revoked' : '' },
        h('td', null, nameCell),
        h('td', null, h('span', { class: 'device-platform' }, d.platform || '–')),
        h('td', null, modeCell),
        h('td', null, statusCell),
        h('td', null, lastCell),
        h('td', null, h('div', { class: 'device-actions' }, renameBtn, modeBtn, revokeBtn, deleteBtn))
      ));
    });
  }

  function openDeviceRenameModal(device) {
    var input = h('input', { id: 'device-name-input', class: 'input', type: 'text', maxlength: '80', autocomplete: 'off', value: device.name || '' });
    openModal({
      title: 'Gerät umbenennen',
      subtitle: device.platform ? 'Plattform: ' + device.platform : '',
      body: h('div', { class: 'modal-form' }, formField('Anzeigename', input, 'Der Name wird in der Übersicht, im Teststudio und in Protokollen verwendet.', 'device-name-input')),
      actions: [
        { label: 'Abbrechen', kind: 'ghost' },
        {
          label: 'Umbenennen', kind: 'primary',
          onClick: async function () {
            var name = input.value.trim();
            if (!name) throw new Error('Bitte gib einen Namen für das Gerät an.');
            await api('/api/admin/devices/' + encodeURIComponent(device.id), { method: 'PATCH', body: { name: name } });
            toast('Gerät wurde umbenannt.', 'ok');
            await refreshOverview(true);
            renderDevicesView();
          }
        }
      ]
    });
  }

  function openDeviceModeModal(device) {
    var select = h('select', { id: 'device-mode-select', class: 'input' });
    [
      { value: 'auto', label: 'Automatisch – Server entscheidet je nach Gerät und Leistung' },
      { value: 'client', label: 'Client – Animation und Audio werden auf dem Gerät gerendert' },
      { value: 'server', label: 'Server – Video wird auf dem Mateo-Server gerendert' }
    ].forEach(function (m) {
      select.appendChild(h('option', { value: m.value, selected: (device.mode || 'auto') === m.value }, m.label));
    });
    openModal({
      title: 'Gerätemodus ändern',
      subtitle: (device.name || 'Gerät') + ' · wird beim nächsten Verbinden wirksam',
      body: h('div', { class: 'modal-form' },
        formField('Modus', select, '„Automatisch“ ist für die meisten Geräte empfohlen. „Client“ eignet sich für leistungsfähige Macs, „Server“ für iPhones, iPads und Geräte mit wenig Speicher.', 'device-mode-select')
      ),
      actions: [
        { label: 'Abbrechen', kind: 'ghost' },
        {
          label: 'Modus speichern', kind: 'primary',
          onClick: async function () {
            var mode = select.value;
            if (['auto', 'client', 'server'].indexOf(mode) === -1) throw new Error('Ungültiger Modus.');
            await api('/api/admin/devices/' + encodeURIComponent(device.id), { method: 'PATCH', body: { mode: mode } });
            toast('Gerätemodus wurde geändert.', 'ok');
            await refreshOverview(true);
            renderDevicesView();
          }
        }
      ]
    });
  }

  async function revokeDevice(device, btn) {
    var ok = await confirmDialog({
      title: 'Gerät widerrufen?',
      message: '„' + (device.name || 'Gerät') + '“ verliert sofort den Zugang zu Mateo und allen profilierten Daten.',
      detail: 'Das Gerät bleibt zunächst in der Liste und kann später dauerhaft gelöscht oder – nach erneutem Pairing – wieder verbunden werden.',
      confirmLabel: 'Zugriff widerrufen',
      danger: true
    });
    if (!ok) return;
    setBusy(btn, true);
    try {
      await api('/api/admin/devices/' + encodeURIComponent(device.id) + '/revoke', { method: 'POST' });
      toast('Zugriff für „' + (device.name || 'Gerät') + '“ wurde widerrufen.', 'ok');
      await refreshOverview(true);
      renderDevicesView();
    } catch (err) {
      toast('Widerrufen fehlgeschlagen: ' + errMessage(err), 'err');
      setBusy(btn, false);
    }
  }

  async function deleteDevice(device, btn) {
    var ok = await confirmDialog({
      title: 'Gerät dauerhaft löschen?',
      message: '„' + (device.name || 'Gerät') + '“ wird mit allen Pairing-Daten dauerhaft entfernt.',
      detail: 'Dieser Vorgang kann nicht rückgängig gemacht werden. Ein bereits widerrufenes Gerät kann danach nicht mehr reaktiviert werden.',
      confirmLabel: 'Gerät löschen',
      danger: true
    });
    if (!ok) return;
    setBusy(btn, true);
    try {
      await api('/api/admin/devices/' + encodeURIComponent(device.id), { method: 'DELETE' });
      toast('Gerät wurde gelöscht.', 'ok');
      await refreshOverview(true);
      renderDevicesView();
    } catch (err) {
      toast('Löschen fehlgeschlagen: ' + errMessage(err), 'err');
      setBusy(btn, false);
    }
  }

  /* ------------------------------------------------------------------------
     WebSocket-Verbindungen & Live-Feed
     ------------------------------------------------------------------------ */
  function wsUrl() {
    return (location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws';
  }

  function parseWsData(raw) {
    try {
      var msg = JSON.parse(raw);
      return msg && typeof msg === 'object' ? msg : null;
    } catch (e) { return null; }
  }

  function renderFeedStatus() {
    var badge = byId('studio-feed-status');
    if (!badge) return;
    var st = state.live.status;
    clearNode(badge);
    if (st === 'on') { badge.className = 'badge ok dot'; badge.appendChild(document.createTextNode('Live')); }
    else if (st === 'connecting') { badge.className = 'badge warn dot'; badge.appendChild(document.createTextNode('Verbinde …')); }
    else { badge.className = 'badge err dot'; badge.appendChild(document.createTextNode('Getrennt')); }
  }

  function teardownLiveWS() {
    var l = state.live;
    l.manualClose = true;
    if (l.reconnectTimer) { clearTimeout(l.reconnectTimer); l.reconnectTimer = null; }
    if (l.ws) {
      var ws = l.ws;
      l.ws = null;
      try { ws.close(); } catch (e) {}
    }
    l.status = 'off';
    renderFeedStatus();
  }

  function scheduleLiveReconnect() {
    var l = state.live;
    if (!state.token || l.manualClose || l.reconnectTimer) return;
    var delay = Math.min(15000, Math.round(1200 * Math.pow(1.7, Math.min(l.attempts, 6))));
    l.attempts++;
    l.reconnectTimer = setTimeout(function () {
      l.reconnectTimer = null;
      if (state.token && !l.manualClose) connectLiveWS();
    }, delay);
  }

  function connectLiveWS() {
    if (!state.token) return;
    var l = state.live;
    if (l.ws && (l.ws.readyState === 0 || l.ws.readyState === 1)) return;
    if (l.reconnectTimer) { clearTimeout(l.reconnectTimer); l.reconnectTimer = null; }
    l.manualClose = false;
    var ws;
    try { ws = new WebSocket(wsUrl()); }
    catch (e) { l.status = 'off'; renderFeedStatus(); scheduleLiveReconnect(); return; }
    l.ws = ws;
    l.status = 'connecting';
    renderFeedStatus();
    ws.addEventListener('open', function () {
      if (state.live.ws !== ws) return;
      l.attempts = 0;
      l.status = 'on';
      renderFeedStatus();
      try { ws.send(JSON.stringify({ type: 'auth', role: 'admin', token: state.token })); } catch (e) {}
    });
    ws.addEventListener('message', function (ev) {
      if (state.live.ws !== ws) return;
      var msg = parseWsData(ev.data);
      if (msg) handleLiveMessage(msg);
    });
    ws.addEventListener('close', function (ev) {
      if (state.live.ws !== ws) return;
      l.ws = null;
      if (l.manualClose) { l.status = 'off'; renderFeedStatus(); return; }
      var code = ev && ev.code;
      if (code === 1008 || code === 4401 || code === 4403) {
        l.status = 'auth-error';
        renderFeedStatus();
        return;
      }
      l.status = 'off';
      renderFeedStatus();
      if (state.token) scheduleLiveReconnect();
    });
    ws.addEventListener('error', function () { /* close folgt */ });
  }

  function ensureLiveWS() {
    if (!state.token) return;
    var st = state.live.status;
    if (st === 'on' || st === 'connecting') return;
    if (state.live.status === 'auth-error') return;
    connectLiveWS();
  }

  function seedLiveFeed() {
    if (state.feedSeeded) return;
    state.feedSeeded = true;
    var ov = state.overview;
    var evs = ov && Array.isArray(ov.events) ? ov.events : [];
    var seeded = [];
    evs.forEach(function (ev, idx) {
      var info = eventInfo(ev);
      var ts = parseDate(ev && ev.created_at, false);
      seeded.push({
        key: 'db-' + (ev && ev.id !== undefined ? ev.id : idx),
        kind: info.kind, label: info.label, description: info.description, sub: info.sub,
        icon: info.icon, tone: info.tone, ts: ts || new Date()
      });
    });
    seeded.sort(function (a, b) { return b.ts.getTime() - a.ts.getTime(); });
    state.liveFeed = seeded.concat(state.liveFeed);
    state.liveFeed.sort(function (a, b) { return (b.ts ? b.ts.getTime() : 0) - (a.ts ? a.ts.getTime() : 0); });
    if (state.liveFeed.length > 60) state.liveFeed.length = 60;
  }

  function pushLiveFeed(msg) {
    var info = eventInfo({ kind: msg.type, data: msg, created_at: msg.created_at || new Date().toISOString() });
    state.liveFeed.unshift({
      key: 'live-' + Date.now() + '-' + Math.random().toString(36).slice(2, 7),
      kind: msg.type, label: info.label, description: info.description, sub: info.sub,
      icon: info.icon, tone: info.tone, ts: new Date()
    });
    if (state.liveFeed.length > 60) state.liveFeed.length = 60;
  }

  function feedDotClass(tone) {
    if (tone === 'user' || tone === 'assistant' || tone === 'ok' || tone === 'warn' || tone === 'err') return tone;
    return '';
  }

  function renderLiveFeed() {
    var host = byId('studio-feed');
    if (!host) return;
    seedLiveFeed();
    clearNode(host);
    var entries = state.liveFeed || [];
    if (!entries.length) {
      host.appendChild(h('div', { class: 'empty-state' },
        h('span', { class: 'empty-icon', 'aria-hidden': 'true' }, '📡'),
        h('strong', null, 'Noch keine Live-Ereignisse'),
        h('span', null, 'Sobald Geräte verbunden sind oder Nachrichten laufen, erscheinen sie hier in Echtzeit.')
      ));
      return;
    }
    entries.slice(0, 45).forEach(function (e) {
      var text = h('div', { class: 'feed-title' }, h('strong', null, e.label), e.description ? ' – ' + e.description : '');
      if (e.sub) text.appendChild(h('div', { class: 'feed-time' }, e.sub));
      host.appendChild(h('div', { class: 'feed-item', title: e.sub || '' },
        h('span', { class: 'feed-dot ' + feedDotClass(e.tone), 'aria-hidden': 'true' }),
        h('div', { class: 'feed-body' }, text, h('div', { class: 'feed-time' }, e.ts ? formatClock(e.ts) : ''))
      ));
    });
  }

  function updateEmotionFromPayload(msg) {
    if (!state.config) return;
    var id = '';
    if (typeof msg.emotion === 'string') id = msg.emotion;
    else if (msg.emotion && typeof msg.emotion === 'object' && msg.emotion.id) id = String(msg.emotion.id);
    else if (typeof msg.emotion_id === 'string') id = msg.emotion_id;
    if (!id) return;
    var valid = false;
    for (var i = 0; i < EMOTIONS.length; i++) if (EMOTIONS[i].id === id) valid = true;
    if (!valid) return;
    if (!state.config.emotions) state.config.emotions = {};
    state.config.emotions.current = id;
    renderEmotionView();
    if (state.overview) renderOverview();
    updateStudioDerived();
  }

  function handleLiveMessage(msg) {
    var type = msg.type;
    if (type === 'auth_error') { handleUnauthorized(); return; }
    if (!type || type === 'ready' || type === 'admin_ready' || type === 'auth_ok' || type === 'pong' || type === 'auth') return;
    var isTest = msg.role === 'admin_test' || (msg.device_id && String(msg.device_id).indexOf('admin_test_') === 0);
    if (isTest) return;

    pushLiveFeed(msg);
    if (state.view === 'studio') renderLiveFeed();

    if (type === 'emotion_settings_updated' && msg.profile === state.profile && msg.settings) {
      state.emotion.data = state.emotion.data || {};
      state.emotion.data.settings = msg.settings;
      state.emotion.loaded = true;
      applyEmotionSettingsToConfig(msg.settings, msg.current_emotion || null);
      if (state.view === 'emotions') renderEmotionView();
      updateStudioDerived();
    }
    if (type === 'emotion_changed' || typeof msg.emotion === 'string' || (msg.emotion && msg.emotion.id)) updateEmotionFromPayload(msg);

    if (type === 'memory_added' && state.view === 'memory' && !state.memory.query.trim()) {
      if (state.memoryLoadTimer) clearTimeout(state.memoryLoadTimer);
      state.memoryLoadTimer = setTimeout(function () { state.memoryLoadTimer = null; if (state.view === 'memory') loadMemories(true); }, 500);
    }
    if (type === 'user_message' || type === 'assistant_message' || type === 'session_state' || type === 'device_disconnected' || type === 'device_connected' || type === 'device_mode' || type === 'memory_added') {
      scheduleOverviewRefresh(1300);
    }
    if (state.view === 'logs' && state.logs.auto) {
      if (state.logs.debounce) clearTimeout(state.logs.debounce);
      state.logs.debounce = setTimeout(function () {
        state.logs.debounce = null;
        if (state.view === 'logs' && state.logs.auto && !document.hidden) loadLogs(true);
      }, 900);
    }
  }

  /* ------------------------------------------------------------------------
     Teststudio: Verbindung & Nachrichten
     ------------------------------------------------------------------------ */
  function studioConnected() {
    var ws = state.studio.ws;
    return !!(ws && ws.readyState === 1);
  }

  function resetStudioStateForConnect() {
    var t = state.studio;
    t.status = 'off';
    t.state = 'idle';
    t.mode = '';
    t.ready = null;
    t.lessonPending = false;
    t.historySeeded = false;
    t.lastError = null;
  }

  function resetStudioRuntime() {
    var t = state.studio;
    t.queue = [];
    t.playing = false;
    t.audioBlocked = false;
    t.currentChunk = null;
    t.turnDonePending = null;
    t.playbackDoneTurn = null;
    t.chunkSeen = {};
    t.streamTurnId = null;
  }

  function resetStudioChat() {
    var t = state.studio;
    t.messages = [];
    t.lesson = null;
    t.lessonPending = false;
    t.wakeInfo = null;
    t.historySeeded = false;
    t.ready = null;
    t.lastError = null;
    t.emotion = null;
    t.state = 'idle';
    t.mode = '';
    if (state.view === 'studio') {
      renderStudioChat();
      renderLessonBanner();
      updateStudioDerived();
    }
  }

  function teardownTestWS() {
    var t = state.studio;
    t.manualClose = true;
    t.gen++;
    if (t.reconnectTimer) { clearTimeout(t.reconnectTimer); t.reconnectTimer = null; }
    if (t.ws) {
      var ws = t.ws;
      t.ws = null;
      try { ws.close(); } catch (e) {}
    }
    t.status = 'off';
    stopStudioAudio();
    resetStudioRuntime();
    updateStudioDerived();
  }

  function disconnectTestWS() {
    teardownTestWS();
  }

  function scheduleTestReconnect() {
    var t = state.studio;
    if (t.manualClose || !state.token || state.view !== 'studio' || t.reconnectTimer) return;
    var delay = Math.min(10000, 1300 + t.attempts * 1200);
    t.attempts++;
    t.reconnectTimer = setTimeout(function () {
      t.reconnectTimer = null;
      if (state.token && !t.manualClose && state.view === 'studio' && !studioConnected()) connectTestWS();
    }, delay);
  }

  function connectTestWS() {
    if (!state.token) return;
    var t = state.studio;
    t.manualClose = true;
    if (t.reconnectTimer) { clearTimeout(t.reconnectTimer); t.reconnectTimer = null; }
    if (t.ws) {
      var old = t.ws;
      t.ws = null;
      try { old.close(); } catch (e) {}
    }
    stopStudioAudio();
    resetStudioRuntime();
    var gen = ++t.gen;
    t.manualClose = false;
    t.attempts = 0;
    t.status = 'connecting';
    t.state = 'idle';
    t.mode = '';
    updateStudioDerived();
    var ws;
    try { ws = new WebSocket(wsUrl()); }
    catch (e) {
      t.status = 'off';
      updateStudioDerived();
      scheduleTestReconnect();
      return;
    }
    t.ws = ws;
    ws.addEventListener('open', function () {
      if (state.studio.ws !== ws || gen !== state.studio.gen) return;
      t.attempts = 0;
      t.status = 'on';
      try {
        ws.send(JSON.stringify({
          type: 'auth', role: 'admin_test', token: state.token, platform: 'admin', mode: 'client',
          profile: state.profile, hello: { mode: 'client', profile: state.profile, platform: 'admin' }
        }));
      } catch (e) {}
      updateStudioDerived();
    });
    ws.addEventListener('message', function (ev) {
      if (state.studio.ws !== ws || gen !== state.studio.gen) return;
      var msg = parseWsData(ev.data);
      if (msg) handleTestMessage(msg);
    });
    ws.addEventListener('close', function (ev) {
      if (state.studio.ws !== ws || gen !== state.studio.gen) return;
      t.ws = null;
      stopStudioAudio();
      resetStudioRuntime();
      if (t.state === 'speaking' || t.state === 'thinking') t.state = 'idle';
      if (t.manualClose) { t.status = 'off'; updateStudioDerived(); return; }
      var code = ev && ev.code;
      if (code === 1008 || code === 4401 || code === 4403) {
        t.status = 'auth-error';
        addStudioSystem('Verbindung abgelehnt. Bitte melde dich neu an.', 'error');
        updateStudioDerived();
        return;
      }
      t.status = 'off';
      addStudioSystem('Verbindung zum Teststudio getrennt. Verbinde neu …');
      updateStudioDerived();
      if (state.token && state.view === 'studio') scheduleTestReconnect();
    });
    ws.addEventListener('error', function () { /* close folgt */ });
  }

  function studioSend(payload, quiet) {
    var ws = state.studio.ws;
    if (!ws || ws.readyState !== 1) {
      if (!quiet) toast('Das Teststudio ist nicht verbunden. Bitte warte einen Moment oder klicke auf „Neu verbinden“.', 'err');
      return false;
    }
    try {
      ws.send(JSON.stringify(payload));
      return true;
    } catch (e) {
      if (!quiet) toast('Nachricht konnte nicht gesendet werden.', 'err');
      return false;
    }
  }

  function isOwnTestBroadcast(msg) {
    if (msg.role === 'admin_test') return true;
    if (msg.device_id && String(msg.device_id).indexOf('admin_test_') === 0) return true;
    return false;
  }

  function addStudioSystem(text, kind) {
    var t = state.studio;
    var msg = { role: 'system', text: String(text || ''), ts: new Date(), error: kind === 'error' };
    t.messages.push(msg);
    if (t.messages.length > 200) t.messages.splice(0, t.messages.length - 200);
    if (state.view === 'studio') renderStudioChat();
  }

  function addStudioMessage(role, text, extra) {
    var t = state.studio;
    var msg = Object.assign({ role: role, text: String(text || ''), ts: new Date(), pending: false, finalized: false }, extra || {});
    t.messages.push(msg);
    if (t.messages.length > 200) t.messages.splice(0, t.messages.length - 200);
    if (state.view === 'studio') renderStudioChat();
    return msg;
  }

  function findAssistantForTurn(turnId) {
    var msgs = state.studio.messages;
    if (turnId !== null && turnId !== undefined) {
      for (var i = msgs.length - 1; i >= 0; i--) {
        var m = msgs[i];
        if (m.role === 'assistant' && m.turnId !== null && m.turnId !== undefined && String(m.turnId) === String(turnId)) return m;
      }
      return null;
    }
    for (var j = msgs.length - 1; j >= 0; j--) {
      var x = msgs[j];
      if (x.role === 'assistant' && (x.turnId === null || x.turnId === undefined)) return x;
      if (x.role === 'user') break;
    }
    return null;
  }

  function finalizePendingAssistant(turnId) {
    var msgs = state.studio.messages;
    for (var i = 0; i < msgs.length; i++) {
      var m = msgs[i];
      if (m.role !== 'assistant' || !m.pending) continue;
      if (turnId === null || turnId === undefined || m.turnId === null || m.turnId === undefined || String(m.turnId) === String(turnId)) m.pending = false;
    }
  }

  function handleTestMessage(msg) {
    var t = state.studio;
    var type = msg.type;
    if (!type) return;

    if (type === 'auth_error') {
      t.status = 'auth-error';
      t.lastError = msg.message || 'Authentifizierung fehlgeschlagen.';
      finalizePendingAssistant(null);
      addStudioSystem('Verbindung abgelehnt: ' + t.lastError, 'error');
      updateStudioDerived();
      return;
    }

    if (type === 'ready') {
      t.ready = msg;
      t.status = 'on';
      t.state = msg.state || 'idle';
      t.mode = msg.mode || t.mode || '';
      t.lastError = null;
      if (!t.historySeeded) {
        t.historySeeded = true;
        var recent = Array.isArray(msg.recent) ? msg.recent : [];
        if (!t.messages.length && recent.length) {
          recent.forEach(function (r) {
            if (!r || (r.role !== 'user' && r.role !== 'assistant')) return;
            var txt = r.content !== undefined ? r.content : (r.text !== undefined ? r.text : '');
            if (!txt) return;
            t.messages.push({ role: r.role, text: String(txt), ts: parseDate(r.ts || r.created_at, false) || new Date(), history: true, pending: false, finalized: true });
          });
        }
        if (!t.messages.length) {
          addStudioSystem('Verbunden. Schreib ' + companionName() + ' eine Nachricht oder starte mit „Spanisch üben“.');
        }
      }
      renderStudioChat();
      updateStudioDerived();
      refreshConfigQuietly();
      scheduleOverviewRefresh(250);
      return;
    }

    if (type === 'state') {
      t.state = msg.state || 'idle';
      if (msg.mode) t.mode = msg.mode;
      if (typeof msg.emotion === 'string' || (msg.emotion && msg.emotion.id)) updateEmotionFromPayload(msg);
      updateStudioDerived();
      return;
    }

    if (type === 'mode') {
      t.mode = msg.mode || t.mode;
      updateStudioDerived();
      return;
    }

    if (type === 'lesson') {
      var les = msg.lesson && typeof msg.lesson === 'object' ? msg.lesson : msg;
      t.lesson = les;
      t.lessonPending = false;
      var it = les && les.item ? les.item : {};
      var esp = it.spanish || les.spanish || '';
      var de = it.german || les.german || '';
      var lvl = it.level || les.level || '';
      if (esp) {
        addStudioSystem('Spanischlehrer: „' + esp + '“' + (de ? ' – ' + de : '') + (lvl ? ' (' + lvl + ')' : ''));
      }
      renderLessonBanner();
      updateStudioDerived();
      return;
    }

    if (type === 'speak_chunk') {
      var turnId = msg.turn_id !== undefined ? msg.turn_id : null;
      var idx = msg.index !== undefined ? msg.index : 0;
      var seenKey = String(turnId) + ':' + String(idx);
      if (t.chunkSeen[seenKey]) return;
      t.chunkSeen[seenKey] = true;
      var chunkText = msg.text ? String(msg.text) : '';
      for (var i = 0; i < t.messages.length; i++) {
        var pm = t.messages[i];
        if (pm.role === 'assistant' && pm.pending && (pm.turnId === null || pm.turnId === undefined || String(pm.turnId) !== String(turnId))) pm.pending = false;
      }
      var am = findAssistantForTurn(turnId);
      if (am && am.finalized) {
        // finaler Text kam bereits per assistant_message an – Audio trotzdem abspielen
      } else if (am) {
        am.pending = true;
        if (chunkText) am.text = am.text ? (am.text + (/[\s\n]$/.test(am.text) ? '' : ' ') + chunkText) : chunkText;
      } else {
        am = addStudioMessage('assistant', chunkText, { turnId: turnId, pending: true });
      }
      t.streamTurnId = turnId;
      t.state = 'speaking';
      renderStudioChat();
      t.queue.push({ turnId: turnId, index: idx, audio: msg.audio, text: chunkText, video: msg.video });
      updateStudioDerived();
      pumpAudioQueue();
      return;
    }

    if (type === 'assistant_message') {
      if (!isOwnTestBroadcast(msg)) return;
      var aTurn = msg.turn_id !== undefined ? msg.turn_id : t.streamTurnId;
      var aText = msg.text ? String(msg.text) : '';
      if (!aText) return;
      var existing = findAssistantForTurn(aTurn);
      if (existing) {
        existing.text = aText;
        existing.pending = false;
        existing.finalized = true;
      } else {
        addStudioMessage('assistant', aText, { turnId: aTurn, pending: false, finalized: true });
        renderStudioChat();
      }
      return;
    }

    if (type === 'turn_done') {
      var doneTurn = msg.turn_id !== undefined ? msg.turn_id : t.streamTurnId;
      finalizePendingAssistant(doneTurn);
      t.turnDonePending = doneTurn !== undefined ? doneTurn : null;
      renderStudioChat();
      updateStudioDerived();
      maybeFinishPlayback();
      refreshConfigQuietly();
      scheduleOverviewRefresh(1500);
      return;
    }

    if (type === 'interrupted') {
      finalizePendingAssistant(null);
      stopStudioAudio();
      resetStudioRuntime();
      t.state = 'idle';
      addStudioSystem(msg.reason === 'barge_in' ? 'Unterbrochen – neue Eingabe.' : 'Unterbrochen.');
      updateStudioDerived();
      return;
    }

    if (type === 'wake_detected') {
      var prevWake = t.wakeInfo;
      var isDupWake = !!(prevWake && prevWake.word === msg.word && t.wakeTs && (Date.now() - t.wakeTs < 2500));
      t.wakeInfo = msg;
      t.wakeTs = Date.now();
      if (msg.emotion) updateEmotionFromPayload(msg);
      if (isDupWake) { updateStudioDerived(); return; }
      var word = msg.word || msg.wake_word || 'Mateo';
      if (msg.detected === false || msg.ok === false) {
        t.state = 'idle';
        var errTxt = msg.error || msg.message || ('Wake Word „' + word + '“ wurde nicht erkannt.');
        t.lastError = errTxt;
        addStudioSystem(errTxt, 'error');
        toast('Wake Word nicht erkannt: ' + errTxt, 'err');
      } else {
        addStudioSystem('Wake Word erkannt: „' + word + '“ – Mateo wacht auf.');
      }
      updateStudioDerived();
      return;
    }

    if (type === 'error') {
      var errMsgText = msg.message || (msg.code ? 'Fehler: ' + msg.code : 'Ein Fehler ist aufgetreten.');
      t.lastError = errMsgText;
      if (msg.code === 'llm_error' || !t.playing) t.state = 'idle';
      finalizePendingAssistant(t.streamTurnId);
      addStudioSystem(errMsgText, 'error');
      toast('Teststudio: ' + errMsgText, 'err');
      updateStudioDerived();
      return;
    }

    if (type === 'llm_error') {
      if (!isOwnTestBroadcast(msg)) return;
      var em = msg.message || 'Das Sprachmodell meldete einen Fehler.';
      t.lastError = em;
      addStudioSystem(em, 'error');
      toast('Teststudio: ' + em, 'err');
      updateStudioDerived();
      return;
    }

    if (type === 'user_message' || type === 'session_state' || type === 'admin_speak_chunk' || type === 'device_mode') {
      // Admin-Broadcasts anderer Geräte – werden über den Live-Feed angezeigt.
      return;
    }
  }

  /* ------------------------------------------------------------------------
     Teststudio: Audio, Eingabe & Darstellung
     ------------------------------------------------------------------------ */
  function updateStudioAudioBar() {
    var bar = byId('studio-audio-bar');
    if (!bar) return;
    var label = byId('studio-audio-label');
    var resume = byId('studio-resume-audio');
    var t = state.studio;
    if (t.playing) {
      bar.classList.remove('hidden');
      if (resume) resume.classList.add('hidden');
      if (label) label.textContent = 'Mateo spricht …';
    } else if (t.audioBlocked) {
      bar.classList.remove('hidden');
      if (resume) resume.classList.remove('hidden');
      if (label) label.textContent = 'Audio blockiert – Wiedergabe konnte nicht automatisch starten.';
    } else if (t.queue && t.queue.length) {
      bar.classList.remove('hidden');
      if (resume) resume.classList.add('hidden');
      if (label) label.textContent = 'Audio wird vorbereitet …';
    } else {
      bar.classList.add('hidden');
      if (resume) resume.classList.add('hidden');
      if (label) label.textContent = 'Mateo spricht …';
    }
  }

  function stopStudioAudio() {
    var t = state.studio;
    if (t.audio) {
      var a = t.audio;
      t.audio = null;
      try { a.pause(); } catch (e) {}
      try { a.removeAttribute('src'); a.load(); } catch (e2) {}
    }
    t.playing = false;
    t.audioBlocked = false;
    t.currentChunk = null;
    t.queue = [];
    updateStudioAudioBar();
  }

  function onAudioBlocked(audio, chunk) {
    var t = state.studio;
    if (t.audio === audio) t.audio = null;
    t.playing = false;
    t.audioBlocked = true;
    t.queue.unshift(chunk);
    try { audio.pause(); } catch (e) {}
    updateStudioAudioBar();
  }

  function finishChunkPlayback(chunk) {
    var t = state.studio;
    if (t.audio) {
      var a = t.audio;
      t.audio = null;
      try { a.pause(); } catch (e) {}
    }
    t.playing = false;
    t.currentChunk = null;
    if (t.queue && t.queue.length) {
      pumpAudioQueue();
      return;
    }
    updateStudioAudioBar();
    maybeFinishPlayback();
  }

  function pumpAudioQueue() {
    var t = state.studio;
    if (t.playing || t.audioBlocked) { updateStudioAudioBar(); return; }
    if (!t.queue || !t.queue.length) { updateStudioAudioBar(); maybeFinishPlayback(); return; }
    var chunk = t.queue.shift();
    t.playing = true;
    t.currentChunk = chunk;
    updateStudioAudioBar();
    var url = chunk && chunk.audio ? resolveMediaUrl(chunk.audio) : '';
    if (!url) { finishChunkPlayback(chunk); return; }
    var audio;
    try { audio = new Audio(); }
    catch (e) { finishChunkPlayback(chunk); return; }
    t.audio = audio;
    audio.preload = 'auto';
    audio.addEventListener('ended', function () {
      if (state.studio.audio !== audio) return;
      finishChunkPlayback(chunk);
    });
    audio.addEventListener('error', function () {
      if (state.studio.audio !== audio) return;
      finishChunkPlayback(chunk);
    });
    audio.src = url;
    var p;
    try { p = audio.play(); }
    catch (e) { onAudioBlocked(audio, chunk); return; }
    if (p && typeof p.then === 'function') {
      p.then(function () {
        if (state.studio.audio === audio) state.studio.audioBlocked = false;
      }, function (err) {
        if (state.studio.audio !== audio) return;
        if (err && err.name === 'NotAllowedError') onAudioBlocked(audio, chunk);
        else if (err && err.name === 'AbortError') { /* durch stop/Interrupt beendet */ }
        else finishChunkPlayback(chunk);
      });
    }
  }

  function maybeFinishPlayback() {
    var t = state.studio;
    if (t.playing || t.audioBlocked || (t.queue && t.queue.length)) return;
    var turnId = t.turnDonePending;
    if (turnId === null || turnId === undefined) return;
    if (t.playbackDoneTurn !== null && t.playbackDoneTurn !== undefined && String(t.playbackDoneTurn) === String(turnId)) {
      t.turnDonePending = null;
      return;
    }
    if (studioSend({ type: 'playback_done', turn_id: turnId }, true)) {
      t.turnDonePending = null;
      t.playbackDoneTurn = turnId;
    }
  }

  function resumeStudioAudio() {
    var t = state.studio;
    if (!t.audioBlocked) return;
    t.audioBlocked = false;
    updateStudioAudioBar();
    pumpAudioQueue();
    updateStudioDerived();
  }

  function autoResizeStudioInput() {
    var input = byId('studio-input');
    if (!input) return;
    try {
      input.style.height = 'auto';
      var hgt = Math.min(160, Math.max(60, input.scrollHeight || 60));
      input.style.height = hgt + 'px';
    } catch (e) {}
  }

  function studioSendText() {
    var input = byId('studio-input');
    if (!input) return;
    var text = input.value.trim();
    if (!text) return;
    if (!studioConnected()) {
      toast('Das Teststudio ist nicht verbunden. Bitte warte einen Moment oder klicke auf „Neu verbinden“.', 'err');
      return;
    }
    finalizePendingAssistant(null);
    stopStudioAudio();
    resetStudioRuntime();
    if (!studioSend({ type: 'user_text', text: text, source: 'text' })) return;
    state.studio.lessonPending = false;
    addStudioMessage('user', text);
    state.studio.state = 'thinking';
    input.value = '';
    autoResizeStudioInput();
    renderStudioChat();
    updateStudioDerived();
    try { input.focus(); } catch (e) {}
  }

  function studioInterrupt() {
    if (!studioConnected()) { toast('Das Teststudio ist nicht verbunden.', 'err'); return; }
    finalizePendingAssistant(null);
    stopStudioAudio();
    resetStudioRuntime();
    if (studioSend({ type: 'interrupt' })) {
      state.studio.state = 'idle';
      updateStudioDerived();
    }
  }

  function studioSpanishPractice() {
    if (!studioConnected()) { toast('Das Teststudio ist nicht verbunden.', 'err'); return; }
    if (state.configLoaded && state.config && state.config.spanish && state.config.spanish.enabled === false) {
      toast('Der Spanischlehrer ist deaktiviert. Aktiviere ihn unter „Emotionen & Spanisch“.', 'info');
      return;
    }
    finalizePendingAssistant(null);
    stopStudioAudio();
    resetStudioRuntime();
    state.studio.lessonPending = true;
    if (!studioSend({ type: 'spanish_practice' })) {
      state.studio.lessonPending = false;
      renderLessonBanner();
      updateStudioDerived();
      return;
    }
    state.studio.state = 'thinking';
    renderLessonBanner();
    updateStudioDerived();
  }

  function studioWakeSimulate() {
    if (!studioConnected()) { toast('Das Teststudio ist nicht verbunden.', 'err'); return; }
    var words = readWakeConfig().words;
    var word = words && words.length ? words[0] : 'Mateo';
    finalizePendingAssistant(null);
    stopStudioAudio();
    resetStudioRuntime();
    if (!studioSend({ type: 'simulate_wake', word: word })) return;
    addStudioSystem('Wake Word „' + word + '“ simuliert – warte auf Erkennung …');
    state.studio.state = 'thinking';
    updateStudioDerived();
  }

  function renderStudioChat() {
    var host = byId('studio-chat');
    if (!host) return;
    var t = state.studio;
    clearNode(host);
    var msgs = t.messages || [];
    if (!msgs.length) {
      var greeting = state.config && state.config.personality && state.config.personality.greeting ? state.config.personality.greeting : '';
      host.appendChild(h('div', { class: 'empty-state' },
        h('span', { class: 'empty-icon', 'aria-hidden': 'true' }, '✨'),
        h('strong', null, 'Noch keine Nachrichten'),
        h('span', null, greeting || ('Schreib ' + companionName() + ' eine Nachricht oder starte mit „Spanisch üben“.'))
      ));
      return;
    }
    msgs.slice(-150).forEach(function (m) {
      if (m.role === 'system') {
        host.appendChild(h('div', { class: 'studio-msg system' + (m.error ? ' error' : '') }, m.text));
      } else {
        var roleLabel = m.role === 'user' ? 'Du' : companionName();
        host.appendChild(h('div', { class: 'studio-msg ' + (m.role === 'user' ? 'user' : 'assistant') + (m.pending ? ' pending' : '') },
          h('div', { class: 'studio-msg-head' },
            h('span', { class: 'studio-msg-role' }, roleLabel),
            h('span', null, m.ts ? formatTime(m.ts) : '')
          ),
          h('div', { class: 'studio-msg-text' }, m.text || '')
        ));
      }
    });
    try { host.scrollTop = host.scrollHeight; } catch (e) {}
    setTimeout(function () { try { if (state.view === 'studio') host.scrollTop = host.scrollHeight; } catch (e2) {} }, 0);
  }

  function renderLessonBanner() {
    var host = byId('studio-lesson-banner');
    if (!host) return;
    var t = state.studio;
    clearNode(host);
    if (t.lesson) {
      var les = t.lesson;
      var it = les.item && typeof les.item === 'object' ? les.item : les;
      var es = it.spanish || les.spanish || '';
      var de = it.german || les.german || '';
      var lvl = it.level || les.level || '';
      var topic = it.topic || les.topic || '';
      host.classList.remove('hidden');
      host.appendChild(h('span', { 'aria-hidden': 'true' }, '🇪🇸'));
      var copy = h('div', null, h('strong', null, 'Spanischlehrer: '));
      if (es) copy.appendChild(h('strong', null, '„' + es + '“'));
      if (de) copy.appendChild(document.createTextNode(' – ' + de));
      var extras = [];
      if (lvl) extras.push('Niveau ' + lvl);
      if (topic) extras.push('Thema ' + topic);
      if (les.mode === 'practice' || les.mode === 'teach') extras.push(les.mode === 'practice' ? 'Sprechübung' : 'Neue Wendung');
      if (extras.length) copy.appendChild(document.createTextNode(' · ' + extras.join(' · ')));
      host.appendChild(copy);
    } else if (t.lessonPending) {
      host.classList.remove('hidden');
      host.appendChild(h('span', { 'aria-hidden': 'true' }, '🇪🇸'));
      host.appendChild(h('div', null, h('strong', null, 'Spanischübung: '), 'Mateo bereitet eine Lektion vor …'));
    } else {
      host.classList.add('hidden');
    }
  }

  function studioChip(dot, text, title) {
    return h('span', { class: 'chip' + (dot === 'offline' ? ' off' : ''), title: title || '' },
      h('span', { class: 'status-dot ' + (dot || '') }),
      h('span', null, text)
    );
  }

  function renderStudioChips() {
    var host = byId('studio-chips');
    if (!host) return;
    var t = state.studio;
    var cfg = state.config || {};
    clearNode(host);

    var wsDot = 'err', wsText = 'Verbindung: Getrennt';
    if (t.status === 'on') { wsDot = 'ok'; wsText = 'Verbindung: Verbunden'; }
    else if (t.status === 'connecting') { wsDot = 'warn'; wsText = 'Verbindung: Verbinde …'; }
    else if (t.status === 'auth-error') { wsDot = 'err'; wsText = 'Verbindung: Abgelehnt'; }
    host.appendChild(studioChip(wsDot, wsText, 'WebSocket-Verbindung des Teststudios'));

    var st = t.state || 'idle';
    var stDot = st === 'idle' ? 'ok' : (st === 'thinking' || st === 'speaking' || st === 'listening' ? 'amber' : (st === 'error' ? 'err' : ''));
    host.appendChild(studioChip(stDot, 'Status: ' + (STATE_LABELS[st] || humanizeKind(st)), 'Aktueller Sitzungszustand'));

    var emo = currentEmotion();
    var emoOff = cfg.emotions && cfg.emotions.enabled === false;
    host.appendChild(studioChip('amber', emo.emoji + ' ' + emo.label + (emoOff ? ' (aus)' : ''), 'Aktueller emotionaler Zustand'));

    var spCfg = cfg.spanish || {};
    var spEnabled = spCfg.enabled !== false;
    var spText = 'Spanisch: ' + (spEnabled ? 'aktiv' : 'aus');
    var spTitle = 'Spanischlehrer';
    if (t.lesson) {
      var it = t.lesson.item && typeof t.lesson.item === 'object' ? t.lesson.item : t.lesson;
      if (it.spanish) spText = 'Spanisch: „' + String(it.spanish).slice(0, 28) + (String(it.spanish).length > 28 ? '…' : '') + '“';
    } else if (t.lessonPending) {
      spText = 'Spanisch: wird vorbereitet …';
    }
    host.appendChild(studioChip(spEnabled ? 'amber' : 'offline', spText, spTitle));

    var wake = state.overview && state.overview.services ? state.overview.services.wake : null;
    var wakeOk = !!(wake && wake.ok);
    host.appendChild(studioChip(wakeOk ? 'ok' : 'warn', 'Wake Word: ' + (wakeOk ? 'lokal bereit' : 'nicht bereit'), 'Status der lokalen Aktivierungswörter'));

    if (t.mode) {
      host.appendChild(studioChip('', 'Modus: ' + (MODE_LABELS[t.mode] || t.mode), 'Wiedergabemodus des Testgeräts'));
    }
    if (t.wakeInfo && t.wakeInfo.word) {
      host.appendChild(studioChip('warn', 'Wake erkannt: „' + t.wakeInfo.word + '“', 'Zuletzt erkanntes Aktivierungswort'));
    }
  }

  function updateStudioControls() {
    var connected = studioConnected();
    var input = byId('studio-input');
    var send = byId('studio-send-btn');
    var text = input ? input.value.trim() : '';
    if (send) {
      send.disabled = !connected || !text;
      send.title = !connected ? 'Teststudio ist nicht verbunden' : (!text ? 'Nachricht eingeben' : 'Nachricht senden');
    }
    [
      { id: 'studio-spanish-btn', title: 'Spanischlehrer um eine Übung bitten' },
      { id: 'studio-wake-btn', title: 'Wake Word im Teststudio simulieren' },
      { id: 'studio-interrupt-btn', title: 'Aktuelle Antwort unterbrechen' }
    ].forEach(function (x) {
      var el = byId(x.id);
      if (el) { el.disabled = !connected; el.title = connected ? x.title : 'Teststudio ist nicht verbunden'; }
    });
  }

  function updateStudioIdentity() {
    var cfg = state.config || {};
    var name = companionName();
    setText('studio-name', name);
    setText('studio-sub', 'Testverbindung als Gerät · Profil ' + getProfileName(state.profile));
    var img = byId('studio-avatar');
    if (!img) return;
    var avatar = cfg.avatar || {};
    var src = avatar.poster || avatar.face || AVATAR_PRIMARY;
    if (state.studio.avatarSrc !== src) {
      state.studio.avatarSrc = src;
      var fb = img.parentNode ? $('.avatar-fallback', img.parentNode) : null;
      bindAvatar(img, fb, src, AVATAR_FALLBACK, name);
    }
  }

  function renderStudioView() {
    ensureLiveFeed();
    updateStudioIdentity();
    renderStudioChips();
    renderLessonBanner();
    renderStudioChat();
    renderLiveFeed();
    renderFeedStatus();
    updateStudioControls();
    updateStudioAudioBar();
  }

  function ensureLiveFeed() {
    if (!state.feedSeeded) seedLiveFeed();
    renderFeedStatus();
  }

  function updateStudioDerived() {
    updateStudioIdentity();
    renderStudioChips();
    renderLessonBanner();
    updateStudioControls();
    renderFeedStatus();
  }

  function reconnectStudio() {
    if (!state.token) return;
    state.studio.manualClose = true;
    addStudioSystem('Verbindung wird neu aufgebaut …');
    connectTestWS();
  }

  /* ------------------------------------------------------------------------
     Protokolle
     ------------------------------------------------------------------------ */
  function populateLogKinds() {
    var sel = byId('logs-kind');
    if (!sel) return;
    var kinds = {};
    (state.logs.items || []).forEach(function (ev) { if (ev && ev.kind) kinds[String(ev.kind)] = true; });
    var list = Object.keys(kinds).sort();
    clearNode(sel);
    sel.appendChild(h('option', { value: '' }, 'Alle Ereignisarten'));
    list.forEach(function (k) {
      sel.appendChild(h('option', { value: k }, humanizeKind(k)));
    });
    if (state.logs.kind && list.indexOf(state.logs.kind) === -1) {
      sel.appendChild(h('option', { value: state.logs.kind }, humanizeKind(state.logs.kind)));
    }
    sel.value = state.logs.kind || '';
  }

  async function loadLogs(silent) {
    if (!state.token) return false;
    if (state.logs.loading) return false;
    var epoch = state.profileEpoch;
    var req = ++state.logs.req;
    state.logs.loading = true;
    state.logs.lastAt = Date.now();
    if (state.view === 'logs' && !state.logs.loaded) renderLogsList();
    try {
      var data = await api('/api/admin/events?limit=150');
      if (req !== state.logs.req) return false;
      var items = data && Array.isArray(data.events) ? data.events.slice() : [];
      items.sort(function (a, b) { return (Number(b && b.id) || 0) - (Number(a && a.id) || 0); });
      state.logs.items = items;
      state.logs.loaded = true;
      state.logs.error = null;
      state.logs.loading = false;
      state.logs.lastAt = Date.now();
      populateLogKinds();
      if (state.view === 'logs') renderLogsList();
      return true;
    } catch (err) {
      if (req !== state.logs.req) return false;
      if (err && (err.status === 401 || err.status === 403)) return false;
      state.logs.loading = false;
      state.logs.error = errMessage(err);
      state.logs.lastAt = Date.now();
      if (!silent) toast('Protokolle konnten nicht geladen werden: ' + errMessage(err), 'err');
      if (state.view === 'logs') renderLogsList();
      return false;
    }
  }

  function badgeClassForTone(tone) {
    if (tone === 'ok') return 'ok';
    if (tone === 'warn' || tone === 'user' || tone === 'amber') return 'amber';
    if (tone === 'err') return 'err';
    if (tone === 'assistant' || tone === 'info') return 'info';
    return 'neutral';
  }

  function renderLogsView() {
    populateLogKinds();
    renderLogsList();
  }

  function renderLogsList() {
    var host = byId('logs-list');
    var metaEl = byId('logs-meta');
    if (!host) return;
    var logs = state.logs;
    clearNode(host);
    if (logs.loading && !logs.loaded) {
      if (metaEl) metaEl.textContent = 'Wird geladen …';
      host.appendChild(h('div', { class: 'loading-state' }, h('span', { class: 'spinner' }), 'Protokolle werden geladen …'));
      return;
    }
    if (logs.error && !logs.loaded) {
      if (metaEl) metaEl.textContent = 'Nicht verfügbar';
      host.appendChild(h('div', { class: 'empty-state' },
        h('span', { class: 'empty-icon', 'aria-hidden': 'true' }, '⚠'),
        h('strong', null, 'Protokolle konnten nicht geladen werden'),
        h('span', null, logs.error),
        h('button', { type: 'button', class: 'btn btn-sm btn-primary', onClick: function () { loadLogs(false); } }, 'Erneut versuchen')
      ));
      return;
    }
    var items = logs.items || [];
    var query = logs.query.trim().toLowerCase();
    var kind = logs.kind || '';
    var filtered = [];
    items.forEach(function (ev) {
      var info = eventInfo(ev);
      if (kind && info.kind !== kind) return;
      var hay = [info.kind, info.label, info.description, info.sub, JSON.stringify(info.data)].join(' ').toLowerCase();
      if (query && hay.indexOf(query) === -1) return;
      filtered.push({ ev: ev, info: info });
    });
    if (metaEl) {
      var txt = filtered.length + ' von ' + items.length + ' Ereignissen';
      if (logs.lastAt) txt += ' · Stand ' + formatClock(new Date(logs.lastAt));
      if (logs.auto) txt += ' · Auto alle 10 s';
      else txt += ' · Auto aus';
      metaEl.textContent = txt;
    }
    if (!items.length) {
      host.appendChild(h('div', { class: 'empty-state' },
        h('span', { class: 'empty-icon', 'aria-hidden': 'true' }, '🗒'),
        h('strong', null, 'Noch keine Ereignisse'),
        h('span', null, 'Sobald Pairing, Geräte oder Gespräche aktiv sind, werden hier Einträge protokolliert.')
      ));
      return;
    }
    if (!filtered.length) {
      host.appendChild(h('div', { class: 'empty-state' },
        h('span', { class: 'empty-icon', 'aria-hidden': 'true' }, '🔎'),
        h('strong', null, 'Keine passenden Ereignisse'),
        h('span', null, 'Passe Suche oder Ereignisart an, um mehr Einträge zu sehen.'),
        h('button', { type: 'button', class: 'btn btn-sm btn-ghost', onClick: resetLogFilters }, 'Filter zurücksetzen')
      ));
      return;
    }
    filtered.forEach(function (row) {
      var ev = row.ev;
      var info = row.info;
      var chips = eventDataChips(info.data);
      var dataRow = h('div', { class: 'log-data' });
      chips.forEach(function (c) { dataRow.appendChild(h('span', { class: 'log-data-chip' }, c)); });
      host.appendChild(h('div', { class: 'log-item' },
        h('div', { class: 'log-time', title: formatDateTime(ev.created_at) }, formatDate(ev.created_at) + '\n' + formatTime(ev.created_at)),
        h('div', { class: 'log-main' },
          h('div', { class: 'log-headline' },
            h('span', { class: 'badge ' + badgeClassForTone(info.tone) }, h('span', { 'aria-hidden': 'true' }, info.icon), info.label),
            h('span', { class: 'hint' }, '#' + (ev.id !== undefined ? ev.id : '–'))
          ),
          h('div', { class: 'log-desc' }, info.description),
          info.sub ? h('div', { class: 'hint' }, info.sub) : null,
          chips.length ? dataRow : null
        )
      ));
    });
    host.appendChild(h('div', { class: 'logs-more-note' }, 'Es werden die letzten ' + items.length + ' Ereignisse angezeigt (maximal 150 pro Abruf).'));
  }

  function resetLogFilters() {
    state.logs.query = '';
    state.logs.kind = '';
    setInputValue('logs-search', '');
    var sel = byId('logs-kind'); if (sel) sel.value = '';
    renderLogsList();
  }

  /* ------------------------------------------------------------------------
     Navigation
     ------------------------------------------------------------------------ */
  function openSidebar() {
    var sb = byId('sidebar'); var bd = byId('sidebar-backdrop'); var btn = byId('menu-toggle');
    if (sb) sb.classList.add('open');
    if (bd) bd.classList.add('open');
    if (btn) btn.setAttribute('aria-expanded', 'true');
  }

  function closeSidebar() {
    var sb = byId('sidebar'); var bd = byId('sidebar-backdrop'); var btn = byId('menu-toggle');
    if (sb) sb.classList.remove('open');
    if (bd) bd.classList.remove('open');
    if (btn) btn.setAttribute('aria-expanded', 'false');
  }

  async function openCharacterView() {
    await ensureConfig();
    renderVoiceInfo();
    renderAvatarGallery();
    renderWardrobe();
    if (!state.charDirty) populateCharForm();
    if (!state.assistantDirty) populateAssistantForm();
    if (!state.profileDirty) populateProfileSettings();
    updateCharOutputs();
  }

  async function openEmotionsView() {
    await ensureConfig();
    renderEmotionView();
    loadEmotionSettings(!state.emotion.loaded);
    if (!state.spanish.data && !state.spanish.loading) {
      renderSpanishView();
      loadSpanish(false);
    } else {
      if (!state.spanishSettingsDirty) populateSpanishSettingsForm();
      renderSpanishView();
      if (!state.spanish.loading) loadSpanish(true);
    }
  }

  async function openWakeView() {
    await ensureConfig();
    if (!state.wakeDirty) populateWakeForm();
    renderWakeStatus();
  }

  function openMemoryView() {
    var first = !state.memory.loaded;
    renderMemoryView();
    loadMemories(!first);
  }

  function openConversationsView() {
    renderConversationsView();
    loadConversations(state.conversations.loaded);
  }

  async function openModelsView() {
    await ensureConfig();
    if (!state.modelsDirty) populateModelsForm();
    renderLlmStatus();
    renderSmartStatus(state.models.groqStatus);
    renderAsrStatus();
    renderLlmModelOptions();
    fetchLlmModels(null, true);
    loadSmartStatus(true);
  }

  async function openHomeView() {
    await ensureConfig();
    if (!state.haDirty) populateHaForm();
    renderHaStatus();
    loadHaEntities(true);
  }

  function openDevicesView() {
    renderDevicesView();
    refreshOverview(true);
  }

  function openStudioView() {
    renderStudioView();
    ensureLiveWS();
    if (!state.studio.ws) connectTestWS();
    else updateStudioDerived();
  }

  function openLogsView() {
    renderLogsView();
    var silent = state.logs.loaded;
    loadLogs(silent);
  }

  function navigate(view) {
    if (!VIEW_TITLES[view]) view = 'overview';
    if (state.view === 'studio' && view !== 'studio') disconnectTestWS();
    state.view = view;
    $$('.view').forEach(function (sec) {
      var active = sec.getAttribute('data-view') === view;
      sec.hidden = !active;
    });
    $$('.nav-item').forEach(function (btn) {
      var active = btn.getAttribute('data-view') === view;
      btn.classList.toggle('active', active);
      if (active) btn.setAttribute('aria-current', 'page'); else btn.removeAttribute('aria-current');
    });
    document.title = VIEW_TITLES[view] + ' · VISIBLE AI';
    closeSidebar();
    try { window.scrollTo(0, 0); } catch (e) {}
    var main = byId('main'); if (main) main.scrollTop = 0;

    if (view === 'overview') {
      if (state.overview) renderOverview();
      if (Date.now() - state.lastOverviewPoll > 7000) refreshOverview(true);
    } else if (view === 'character') {
      openCharacterView();
    } else if (view === 'emotions') {
      openEmotionsView();
    } else if (view === 'wake') {
      openWakeView();
    } else if (view === 'memory') {
      openMemoryView();
    } else if (view === 'conversations') {
      openConversationsView();
    } else if (view === 'models') {
      openModelsView();
    } else if (view === 'home') {
      openHomeView();
    } else if (view === 'devices') {
      openDevicesView();
    } else if (view === 'studio') {
      openStudioView();
    } else if (view === 'logs') {
      openLogsView();
    }
  }

  /* ------------------------------------------------------------------------
     Ereignisbindung & Start
     ------------------------------------------------------------------------ */
  async function onLoginSubmit(ev) {
    if (ev) ev.preventDefault();
    if (state.loginBusy) return;
    var input = byId('login-token');
    var submit = byId('login-submit');
    var errBox = byId('login-error');
    var token = input ? input.value.trim() : '';
    if (!token) {
      if (errBox) { errBox.textContent = 'Bitte gib deinen Admin-Schlüssel ein.'; errBox.classList.remove('hidden'); }
      if (input) { try { input.focus(); } catch (e) {} }
      return;
    }
    state.loginBusy = true;
    setBusy(submit, true);
    if (errBox) { errBox.textContent = ''; errBox.classList.add('hidden'); }
    try {
      var data = await api('/api/admin/overview', { token: token, suppressAuth: true });
      state.token = token;
      state.authEpoch++;
      saveStoredToken(token);
      if (input) input.value = '';
      await enterApp(data);
      toast('Willkommen zurück, ' + getProfileName(state.profile) + '.', 'ok');
    } catch (err) {
      state.token = null;
      var msg = errMessage(err);
      if (err && (err.status === 401 || err.status === 403)) msg = 'Admin-Schlüssel ungültig. Bitte prüfe den Wert admin_token in data/secrets.json.';
      if (errBox) { errBox.textContent = msg; errBox.classList.remove('hidden'); }
    } finally {
      state.loginBusy = false;
      setBusy(submit, false);
    }
  }

  function bindModalKeyboard() {
    document.addEventListener('keydown', function (ev) {
      if (state.modal) {
        if (ev.key === 'Escape') {
          ev.preventDefault();
          if (!state.modal.busy) closeModal(false);
          return;
        }
        if (ev.key === 'Tab') {
          var modal = state.modal.modal;
          var nodes = $$('button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled])', modal).filter(function (el) { return el.offsetParent !== null; });
          if (!nodes.length) { ev.preventDefault(); return; }
          var first = nodes[0];
          var last = nodes[nodes.length - 1];
          var active = document.activeElement;
          if (ev.shiftKey && (active === first || !modal.contains(active))) { ev.preventDefault(); last.focus(); }
          else if (!ev.shiftKey && (active === last || !modal.contains(active))) { ev.preventDefault(); first.focus(); }
        }
        return;
      }
      if (ev.key === 'Escape') {
        var sb = byId('sidebar');
        if (sb && sb.classList.contains('open')) closeSidebar();
      }
    });
  }

  function bindEvents() {
    // Login
    var loginForm = byId('login-form');
    if (loginForm) loginForm.addEventListener('submit', onLoginSubmit);
    var loginToggle = byId('login-toggle');
    if (loginToggle) {
      loginToggle.addEventListener('click', function () {
        var input = byId('login-token');
        if (!input) return;
        var show = input.type === 'password';
        input.type = show ? 'text' : 'password';
        loginToggle.textContent = show ? 'Ausblenden' : 'Anzeigen';
        loginToggle.setAttribute('aria-label', show ? 'Schlüssel verbergen' : 'Schlüssel anzeigen');
        try { input.focus(); } catch (e) {}
      });
    }
    var loginToken = byId('login-token');
    if (loginToken) loginToken.addEventListener('input', function () {
      var err = byId('login-error');
      if (err) err.classList.add('hidden');
    });

    // Sidebar, Navigation, Profil
    var logoutBtn = byId('logout-btn');
    if (logoutBtn) logoutBtn.addEventListener('click', logout);
    var menuBtn = byId('menu-toggle');
    if (menuBtn) menuBtn.addEventListener('click', function () { var sb = byId('sidebar'); if (sb && sb.classList.contains('open')) closeSidebar(); else openSidebar(); });
    var sidebarClose = byId('sidebar-close');
    if (sidebarClose) sidebarClose.addEventListener('click', closeSidebar);
    var backdrop = byId('sidebar-backdrop');
    if (backdrop) backdrop.addEventListener('click', closeSidebar);
    var nav = byId('main-nav');
    if (nav) nav.addEventListener('click', function (ev) {
      var btn = ev.target && ev.target.closest ? ev.target.closest('.nav-item') : null;
      if (!btn) return;
      navigate(btn.getAttribute('data-view'));
    });
    document.addEventListener('click', function (ev) {
      var target = ev.target && ev.target.closest ? ev.target.closest('[data-nav]') : null;
      if (!target) return;
      ev.preventDefault();
      navigate(target.getAttribute('data-nav'));
    });
    var profileWrap = byId('profile-switcher');
    if (profileWrap) profileWrap.addEventListener('click', function (ev) {
      var btn = ev.target && ev.target.closest ? ev.target.closest('.profile-btn') : null;
      if (!btn) return;
      switchProfile(btn.getAttribute('data-profile'));
    });
    var profileMobile = byId('profile-select-mobile');
    if (profileMobile) profileMobile.addEventListener('change', function () { switchProfile(profileMobile.value); });

    // Sichtbarkeit / Fokus
    document.addEventListener('visibilitychange', function () {
      if (document.hidden) return;
      if (!state.token) return;
      var app = byId('app');
      if (!app || app.classList.contains('hidden')) return;
      refreshOverview(true);
      if (state.view === 'logs' && state.logs.auto) loadLogs(true);
      if (state.view === 'studio') ensureLiveWS();
    });
    bindModalKeyboard();

    // Charakter & Stimme
    var charForm = byId('char-form');
    if (charForm) {
      charForm.addEventListener('submit', function (ev) { ev.preventDefault(); saveChar(); });
      charForm.addEventListener('input', function (ev) {
        setCharDirty(true);
        if (ev.target && (ev.target.id === 'char-rate' || ev.target.id === 'char-head-motion')) updateCharOutputs();
      });
      charForm.addEventListener('change', function () { setCharDirty(true); });
    }
    $$('.js-char-save').forEach(function (btn) { btn.addEventListener('click', saveChar); });
    $$('.js-char-reset').forEach(function (btn) { btn.addEventListener('click', resetCharForm); });
    var voiceDe = byId('voice-test-de');
    if (voiceDe) voiceDe.addEventListener('click', function (ev) { runVoiceTest('de', ev.currentTarget); });
    var voiceEs = byId('voice-test-es');
    if (voiceEs) voiceEs.addEventListener('click', function (ev) { runVoiceTest('es', ev.currentTarget); });

    // Alltagsassistent
    var assistantForm = byId('assistant-form');
    if (assistantForm) {
      assistantForm.addEventListener('submit', function (ev) { ev.preventDefault(); saveAssistant(); });
      assistantForm.addEventListener('input', function () { setCardDirty('assistantDirty', 'assistant-form', true); });
      assistantForm.addEventListener('change', function () { setCardDirty('assistantDirty', 'assistant-form', true); });
    }
    $$('.js-assistant-reset').forEach(function (btn) { btn.addEventListener('click', assistantReset); });

    // Profile
    var profileForm = byId('profile-form');
    if (profileForm) {
      profileForm.addEventListener('submit', function (ev) { ev.preventDefault(); saveProfiles(); });
      profileForm.addEventListener('input', function () { setCardDirty('profileDirty', 'profile-form', true); });
      profileForm.addEventListener('change', function () { setCardDirty('profileDirty', 'profile-form', true); });
    }
    $$('.js-profile-reset').forEach(function (btn) { btn.addEventListener('click', profileReset); });

    // Emotionen & Spanisch
    var emoToggle = byId('emotions-enabled');
    if (emoToggle) emoToggle.addEventListener('change', onEmotionToggleChange);
    $$('#emotion-mode-group [data-emotion-mode]').forEach(function (btn) {
      btn.addEventListener('click', function () { onEmotionModeSelect(btn.getAttribute('data-emotion-mode')); });
    });
    var affectionRange = byId('emotion-affection');
    if (affectionRange) {
      affectionRange.addEventListener('input', onAffectionInput);
      affectionRange.addEventListener('change', onAffectionCommit);
    }
    var spanishForm = byId('spanish-settings-form');
    if (spanishForm) {
      spanishForm.addEventListener('submit', saveSpanishSettings);
      spanishForm.addEventListener('input', function () { state.spanishSettingsDirty = true; });
      spanishForm.addEventListener('change', function () { state.spanishSettingsDirty = true; });
    }
    var spReset = byId('sp-settings-reset');
    if (spReset) spReset.addEventListener('click', resetSpanishSettingsForm);
    var spProgressReset = byId('spanish-reset-btn');
    if (spProgressReset) spProgressReset.addEventListener('click', function (ev) { resetSpanishProgress(ev.currentTarget); });
    var vocabSearch = byId('vocab-search');
    if (vocabSearch) vocabSearch.addEventListener('input', function () {
      state.spanish.query = vocabSearch.value;
      renderVocabList();
    });
    var vocabAdd = byId('vocab-add-btn');
    if (vocabAdd) vocabAdd.addEventListener('click', function () { openVocabModal(null); });

    // Wake Word
    var wakeForm = byId('wake-form');
    if (wakeForm) {
      wakeForm.addEventListener('submit', function (ev) { ev.preventDefault(); saveWake(); });
      wakeForm.addEventListener('input', function (ev) {
        setWakeDirty(true);
        if (ev.target && ev.target.id === 'wake-words') updateWakeWordsPreview();
      });
      wakeForm.addEventListener('change', function () { setWakeDirty(true); });
    }
    $$('.js-wake-save').forEach(function (btn) { btn.addEventListener('click', saveWake); });
    $$('.js-wake-reset').forEach(function (btn) { btn.addEventListener('click', wakeReset); });

    // Gedächtnis
    var memNew = byId('memory-new-btn');
    if (memNew) memNew.addEventListener('click', function () { openMemoryModal(null); });
    var memExport = byId('memory-export-btn');
    if (memExport) memExport.addEventListener('click', function (ev) { exportMemories(ev.currentTarget); });
    var memImport = byId('memory-import-btn');
    if (memImport) memImport.addEventListener('click', openImportModal);
    var memClear = byId('memory-clear-btn');
    if (memClear) memClear.addEventListener('click', function (ev) { clearAllMemories(ev.currentTarget); });
    var memSearch = byId('memory-search');
    if (memSearch) memSearch.addEventListener('input', onMemorySearchInput);

    // Gespräche
    var convNew = byId('conv-new-btn');
    if (convNew) convNew.addEventListener('click', openNewConversationModal);

    // KI-Modelle
    var modelsForm = byId('models-form');
    if (modelsForm) {
      modelsForm.addEventListener('submit', function (ev) { ev.preventDefault(); saveModels(); });
      modelsForm.addEventListener('input', function (ev) {
        var id = ev.target ? ev.target.id : '';
        if (id === 'llm-api-key' && ev.target.value.trim() && state.models.clearLlmKey) { state.models.clearLlmKey = false; updateSecretUi('llm'); }
        if (id === 'vision-api-key' && ev.target.value.trim() && state.models.clearVisionKey) { state.models.clearVisionKey = false; updateSecretUi('vision'); }
        if (id === 'smart-api-key' && ev.target.value.trim() && state.models.clearSmartKey) { state.models.clearSmartKey = false; updateSecretUi('smart'); }
        setModelsDirty(true);
      });
      modelsForm.addEventListener('change', function (ev) {
        if (ev.target && ev.target.id === 'llm-provider') applyLlmProviderPreset();
        setModelsDirty(true);
      });
    }
    $$('.js-models-save').forEach(function (btn) { btn.addEventListener('click', saveModels); });
    $$('.js-models-reset').forEach(function (btn) { btn.addEventListener('click', resetModelsForm); });
    var llmTestBtn = byId('llm-test-btn');
    if (llmTestBtn) llmTestBtn.addEventListener('click', function (ev) { testLlm(ev.currentTarget); });
    var llmLoadBtn = byId('llm-load-btn');
    if (llmLoadBtn) llmLoadBtn.addEventListener('click', function (ev) { loadLlmModel(ev.currentTarget); });
    var llmRefresh = byId('llm-models-refresh');
    if (llmRefresh) llmRefresh.addEventListener('click', function (ev) { fetchLlmModels(ev.currentTarget, false); });
    var clearLlm = byId('llm-clear-key-btn');
    if (clearLlm) clearLlm.addEventListener('click', function () {
      state.models.clearLlmKey = !state.models.clearLlmKey;
      if (state.models.clearLlmKey) setInputValue('llm-api-key', '');
      updateSecretUi('llm');
      setModelsDirty(true);
    });
    var clearVision = byId('vision-clear-key-btn');
    if (clearVision) clearVision.addEventListener('click', function () {
      state.models.clearVisionKey = !state.models.clearVisionKey;
      if (state.models.clearVisionKey) setInputValue('vision-api-key', '');
      updateSecretUi('vision');
      setModelsDirty(true);
    });
    var asrBtn = byId('asr-test-btn');
    if (asrBtn) asrBtn.addEventListener('click', testAsr);

    // MATEO SMART / GroqCloud
    var smartClear = byId('smart-clear-key-btn');
    if (smartClear) smartClear.addEventListener('click', function () {
      state.models.clearSmartKey = !state.models.clearSmartKey;
      if (state.models.clearSmartKey) setInputValue('smart-api-key', '');
      updateSecretUi('smart');
      setModelsDirty(true);
    });
    var smartTestBtn = byId('smart-test-btn');
    if (smartTestBtn) smartTestBtn.addEventListener('click', function (ev) { smartTest(ev.currentTarget); });
    var smartModelsRefresh = byId('smart-models-refresh');
    if (smartModelsRefresh) smartModelsRefresh.addEventListener('click', function (ev) { refreshSmartModels(ev.currentTarget); });
    var smartUsageRefresh = byId('smart-usage-refresh-btn');
    if (smartUsageRefresh) smartUsageRefresh.addEventListener('click', async function (ev) {
      var btn = ev.currentTarget;
      setBusy(btn, true);
      var d = await loadSmartStatus(false);
      setBusy(btn, false);
      if (d) toast('MATEO-Modus und Verbrauch wurden aktualisiert.', 'ok');
    });
    var smartUsageReset = byId('smart-usage-reset-btn');
    if (smartUsageReset) smartUsageReset.addEventListener('click', async function (ev) {
      if (!window.confirm('Tages- und Gesamtzähler der GroqCloud-Nutzung wirklich zurücksetzen?')) return;
      var btn = ev.currentTarget;
      setBusy(btn, true);
      try {
        var data = await api('/api/admin/groq/reset-usage', { method: 'POST' });
        if (data && data.status) {
          state.models.groqStatus = data.status;
          renderSmartStatus(data.status);
        }
        toast('Nutzungszähler wurden zurückgesetzt.', 'ok');
      } catch (err) {
        toast('Zurücksetzen fehlgeschlagen: ' + errMessage(err), 'err');
      } finally {
        setBusy(btn, false);
      }
    });

    // Home Assistant
    var haForm = byId('ha-form');
    if (haForm) {
      haForm.addEventListener('submit', function (ev) { ev.preventDefault(); saveHa(); });
      haForm.addEventListener('input', function (ev) {
        if (ev.target && ev.target.id === 'ha-token' && ev.target.value.trim() && state.home.clearToken) {
          state.home.clearToken = false;
          updateHaTokenUI();
        }
        setCardDirty('haDirty', 'ha-form', true);
      });
      haForm.addEventListener('change', function (ev) {
        if (ev.target && ev.target.id === 'ha-allow-control') updateHaAccessNote();
        setCardDirty('haDirty', 'ha-form', true);
      });
    }
    var haClear = byId('ha-clear-token-btn');
    if (haClear) haClear.addEventListener('click', function () {
      state.home.clearToken = !state.home.clearToken;
      if (state.home.clearToken) setInputValue('ha-token', '');
      updateHaTokenUI();
      setCardDirty('haDirty', 'ha-form', true);
    });
    var haTest = byId('ha-test-btn');
    if (haTest) haTest.addEventListener('click', function (ev) { testHa(ev.currentTarget); });
    var haReset = byId('ha-reset-btn');
    if (haReset) haReset.addEventListener('click', resetHaForm);
    var haSearch = byId('ha-entity-search');
    if (haSearch) haSearch.addEventListener('input', renderHaEntities);

    // Geräte & Sicherheit
    var devRefresh = byId('dev-refresh-btn');
    if (devRefresh) devRefresh.addEventListener('click', async function () {
      var btn = devRefresh;
      setBusy(btn, true);
      await refreshOverview(true);
      renderDevicesView();
      setBusy(btn, false);
      toast('Geräte & Sicherheitsstatus aktualisiert.', 'ok');
    });

    // Teststudio
    var studioReconnect = byId('studio-reconnect');
    if (studioReconnect) studioReconnect.addEventListener('click', reconnectStudio);
    var studioSendBtn = byId('studio-send-btn');
    if (studioSendBtn) studioSendBtn.addEventListener('click', studioSendText);
    var studioInput = byId('studio-input');
    if (studioInput) {
      studioInput.addEventListener('input', function () { autoResizeStudioInput(); updateStudioControls(); });
      studioInput.addEventListener('keydown', function (ev) {
        if (ev.key === 'Enter' && !ev.shiftKey && !ev.isComposing) {
          ev.preventDefault();
          studioSendText();
        }
      });
    }
    var studioSpanish = byId('studio-spanish-btn');
    if (studioSpanish) studioSpanish.addEventListener('click', studioSpanishPractice);
    var studioWake = byId('studio-wake-btn');
    if (studioWake) studioWake.addEventListener('click', studioWakeSimulate);
    var studioInterrupt = byId('studio-interrupt-btn');
    if (studioInterrupt) studioInterrupt.addEventListener('click', studioInterrupt);
    var studioResume = byId('studio-resume-audio');
    if (studioResume) studioResume.addEventListener('click', resumeStudioAudio);

    // Protokolle
    var logsAuto = byId('logs-auto');
    if (logsAuto) logsAuto.addEventListener('change', function () {
      state.logs.auto = !!logsAuto.checked;
      if (state.logs.auto) loadLogs(true);
      renderLogsList();
    });
    var logsRefresh = byId('logs-refresh-btn');
    if (logsRefresh) logsRefresh.addEventListener('click', async function () {
      var btn = logsRefresh;
      setBusy(btn, true);
      var ok = await loadLogs(false);
      setBusy(btn, false);
      if (ok) toast('Protokolle wurden aktualisiert.', 'ok');
    });
    var logsSearch = byId('logs-search');
    if (logsSearch) logsSearch.addEventListener('input', function () {
      state.logs.query = logsSearch.value;
      renderLogsList();
    });
    var logsKind = byId('logs-kind');
    if (logsKind) logsKind.addEventListener('change', function () {
      state.logs.kind = logsKind.value;
      renderLogsList();
    });
  }

  function init() {
    state.profile = loadStoredProfile();
    renderProfileSwitchers();
    updateProfileNotes();
    renderFeedStatus();
    bindEvents();
    var hashToken = readHashToken();
    if (hashToken) {
      saveStoredToken(hashToken);
      stripHashFromUrl();
    }
    var token = hashToken || readStoredToken();
    if (token) {
      bootWithToken(token);
    } else {
      showLogin('');
    }
  }

  init();

})();
