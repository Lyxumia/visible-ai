/* Motion director and audio-clock-driven 3D frames. No model in the browser. */
(function (root) {
  'use strict';
  var MOUTH = {
    A: [13, .2, 0], E: [8, .75, 0], I: [4, .9, 0], O: [10, 0, .8], U: [5, 0, 1],
    M: [0, 0, 0], F: [2, .2, 0], L: [8, .3, 0], S: [3, .7, 0], SCH: [4, 0, .55],
    W: [3, 0, .55], K: [6, .16, 0], N: [4, .23, 0], D: [5, .2, 0]
  };
  var ACTIVITIES = [
    [/koya.*tanz|koya dance/, 'koya_dance_02', 17.4], [/ks.*tanz/, 'ks_dance_02', 33.17],
    [/rascgal/, 'rascgal_sit_01', 3.03], [/stormi.*sitz/, 'stormi_sit_01', 33.37], [/stormi.*(ruhe|idle)/, 'stormi_idle_01', 8.03],
    [/tinisims/, 'tinisims_gesture_01', 6.57], [/sitz(?:en)?/, 'rascgal_sit_01', 3.03], [/ruhe|idle/, 'stormi_idle_01', 8.03],
    [/yoga/, 'yoga_flow', 12], [/gymnastik|mobility|kniebeugen/, 'calisthenics_flow', 12],
    [/gleichgewicht|einbeinstand/, 'balance_flow', 12], [/dehnung|dehn(?:e|en)|stretch/, 'stretch_flow', 12],
    [/ballett/, 'ballet_flow', 25.7],
    [/tanz(?:e|en)?/, 'dance_groove', 6], [/wink(?:e|en)?/, 'greet', 3.1]
  ];
  var NEUTRAL = [0, 0, 0];
  function ease(t) { t = Math.max(0, Math.min(1, t)); return t * t * (3 - 2 * t); }
  function mix(a, b, w) { return a.map(function (v, i) { return v + (b[i] - v) * w; }); }

  var NUMBER_WORDS = {
    eins: '1', zwei: '2', drei: '3', vier: '4', fuenf: '5', sechs: '6', sieben: '7', acht: '8',
    neun: '9', zehn: '10', elf: '11', zwoelf: '12', dreizehn: '13', vierzehn: '14', fuenfzehn: '15',
    sechzehn: '16', siebzehn: '17', achtzehn: '18', neunzehn: '19', zwanzig: '20'
  };
  ['zwanzig', 'dreissig', 'vierzig'].forEach(function (tens, ti) {
    ['ein', 'zwei', 'drei', 'vier', 'fuenf', 'sechs', 'sieben', 'acht', 'neun'].forEach(function (ones, oi) {
      NUMBER_WORDS[ones + 'und' + tens] = String((ti + 2) * 10 + oi + 1);
    });
  });

  function commandKey(value) {
    var text = String(value || '').toLowerCase().replace(/ä/g, 'ae').replace(/ö/g, 'oe')
      .replace(/ü/g, 'ue').replace(/ß/g, 'ss').replace(/[-_\/]/g, ' ')
      .replace(/[^a-z0-9 ]+/g, ' ').trim().replace(/\s+/g, ' ');
    if (!text) return '';
    return text.split(' ').map(function (w) { return NUMBER_WORDS[w] || w; }).join(' ');
  }

  function isBlockedActivityText(lower) {
    // Topics, negations and questions are never performance requests.
    return /\?/.test(lower) || /\b(nicht|kein|keine|keinen|keinem|keiner|keins|warum|wieso|weshalb|was|wer|wie|wann|wo|erkläre|erklaere|erzähl|erzaehl)\b/.test(lower);
  }

  function activityEntries(activities) {
    return (activities || []).filter(function (entry) {
      return entry && typeof entry === 'object' && entry.id && typeof entry.id === 'string';
    });
  }

  function buildActivityPhraseMap(activities, allowPrivate) {
    var map = {};
    activityEntries(activities).forEach(function (entry) {
      if (entry.private && !allowPrivate) return;
      if (entry.incompatible) return;
      var phrases = [entry.command].concat(Array.isArray(entry.alternatives) ? entry.alternatives : [], [entry.name]);
      phrases.forEach(function (phrase) {
        var key = commandKey(phrase);
        if (!key) return;
        // Longest phrase wins if a catalog entry's name equals another entry's phrase.
        if (!map[key] || key.length > map[key].phraseKey.length) map[key] = { entry: entry, phraseKey: key };
      });
    });
    return map;
  }

  function activityCandidates(text) {
    var norm = commandKey(text);
    if (!norm) return [];
    var noFill = norm.split(' ').filter(function (w) {
      return ['bitte', 'mal', 'doch', 'jetzt', 'einmal'].indexOf(w) < 0;
    });
    var lead = {
      hey: 1, hi: 1, hallo: 1, mateo: 1, jannik: 1, zeig: 1, zeige: 1, mach: 1, mache: 1,
      starte: 1, spiele: 1, lass: 1, uns: 1, kannst: 1, du: 1, mir: 1, den: 1, die: 1, das: 1,
      ein: 1, eine: 1, einen: 1, einen: 1, mal: 1, bitte: 1
    };
    var trailing = { zeigen: 1, zeig: 1, machen: 1, mach: 1, tanzen: 1, tanz: 1, vorfuehren: 1, vorführen: 1, bitte: 1, mal: 1 };
    var result = [];
    function add(tokens) {
      var s = tokens.join(' ').trim();
      if (s && result.indexOf(s) < 0) result.push(s);
    }
    add(noFill);
    // Trim trailing action fillers ("zeig mir yoga zeigen").
    var trimmed = noFill.slice();
    while (trimmed.length && trailing[trimmed[trimmed.length - 1]]) {
      trimmed = trimmed.slice(0, -1);
      add(trimmed);
    }
    // Strip lead-in fillers/triggers ("hey mateo zeig mir bitte ..."), adding every suffix.
    for (var i = 0; i < trimmed.length - 1; i++) {
      if (!lead[trimmed[i]]) break;
      add(trimmed.slice(i + 1));
    }
    return result;
  }

  function requestedActivity(text, activities, allowPrivate) {
    var lower = String(text || '').toLowerCase().trim();
    if (isBlockedActivityText(lower)) return null;
    var list = activityEntries(activities);
    if (list.length) {
      var map = buildActivityPhraseMap(list, !!allowPrivate);
      var candidates = activityCandidates(text);
      for (var i = 0; i < candidates.length; i++) {
        var hit = map[candidates[i]];
        if (hit) {
          var e = hit.entry;
          var actionClip = (typeof e.clip === 'string' && e.clip) ? e.clip : e.id;
          return { id: e.id, clip: actionClip, duration: Number(e.duration) || 6, name: e.name, category: e.category, private: !!e.private,
            scene: typeof e.scene === 'string' ? e.scene : '', effect: typeof e.effect === 'string' ? e.effect : '' };
        }
      }
      return null;
    }
    // Offline/standalone fallback for the original compact phrase set.
    var command = lower.replace(/^(?:hey\s+)?jannik[,\s]+/, '').replace(/^bitte\s+/, '');
    if (!/^(zeig(?:e)?|mach(?:e)?|lass uns|kannst du|tanz(?:e)?|wink(?:e)?|dehn(?:e)?)\b/.test(command)) return null;
    var legacy = ACTIVITIES.find(function (item) { return item[0].test(command); });
    return legacy ? { id: legacy[1], clip: legacy[1], duration: legacy[2] } : null;
  }

  function galleryCommand(text, avatars, movements, activities, allowPrivate, allowBasis) {
    var cmd = commandKey(text).replace(/^(?:hey )?mateo[, ]+/, '').replace(/^bitte /, '');
    var m = /^(?:wechsle (?:den avatar )?zu|wechsel zu|avatar|zeig avatar) (.+)$/.exec(cmd);
    if (m) {
      if (/^(?:2d mateo|mateo 2d|mateo|standard)$/.test(m[1])) return { key: 'avatar', value: 'mateo' };
      var found = (avatars || []).find(function (a) {
        return commandKey(a.id) === m[1] || commandKey(a.name) === m[1] ||
          (m[1] === 'jannik' && a.id === 'jannik_schumann') ||
          (m[1] === 'jannik schuemann' && a.id === 'jannik_schumann') ||
          (m[1] === 'colten de rozen' && a.id === 'colten_derozen') ||
          ((m[1] === 'matthias schweighofer' || m[1] === 'matthias schwaighofer') && a.id === 'matthias_schweighoefer') ||
          ((m[1] === 'sun' || m[1] === 'jian qi' || m[1] === 'jianqi' || m[1] === 'sun jianqi') && a.id === 'sun_jian_qi') ||
          ((m[1] === 'lorenz' || m[1] === 'walter') && a.id === 'lorenz_walter') ||
          (m[1] === 'mateo mateo' && a.id === 'mateo_mateo');
      });
      return { key: 'avatar', value: found ? found.id : '' };
    }
    m = /^(?:outfit|kleidung|look|zieh) (alltag|sport|nude|nackt|privat|original|basis)(?: an)?$/.exec(cmd);
    if (m) {
      var outfitValue = (m[1] === 'original' || m[1] === 'basis') ? 'basis' : ((m[1] === 'nude' || m[1] === 'nackt' || m[1] === 'privat') ? 'nude' : m[1]);
      if ((outfitValue === 'nude' || outfitValue === 'basis') && !allowPrivate && !(allowBasis && outfitValue === 'basis')) return null;
      return { key: 'outfit', value: outfitValue };
    }
    m = /^(?:privatmodus|privat) (an|aus)$/.exec(cmd);
    if (m) return { key: 'private', value: m[1] === 'an' };
    m = /^ansicht (ganzkoerper|portraet|portrait)$/.exec(cmd);
    if (m) return { key: 'view', value: m[1] === 'ganzkoerper' ? 'full' : 'portrait' };
    m = /^(?:animation|bewegung) (.+)$/.exec(cmd);
    if (m) {
      var move = (movements || []).find(function (entry) {
        return commandKey(entry.id) === m[1] || commandKey(entry.name) === m[1] ||
          commandKey(entry.command) === m[1] ||
          (entry.alternatives || []).some(function (alt) { return commandKey(alt) === m[1]; });
      });
      return { key: 'movement', value: move ? move.id : '' };
    }
    var list = activityEntries(activities).length ? activities : (movements || []);
    var activity = requestedActivity(text, list, !!allowPrivate);
    if (activity) {
      // Only trigger animations actually offered in the current mode (private clips require private mode).
      var allowed = (movements || []).some(function (entry) { return entry && entry.id === activity.id; });
      if (allowed) return { key: 'movement', value: activity.id };
    }
    return null;
  }

  function mouthAt(segments, now) {
    for (var i = 0; i < segments.length; i++) {
      var chunk = segments[i];
      var t = now - chunk.start;
      if (t < 0 || t >= chunk.duration) continue;
      var timeline = chunk.timeline || {};
      var visemes = timeline.visemes || [];
      var amp = (timeline.amp || [])[Math.floor(t * (timeline.fps || 50))];
      if (amp !== undefined && amp < .05) return NEUTRAL;
      for (var j = 0; j < visemes.length; j++) {
        var s = visemes[j];
        if (t < s.t0 || t >= s.t1 || !MOUTH[s.v]) continue;
        if (s.v === 'M') return NEUTRAL;
        var prev = visemes[j - 1], next = visemes[j + 1];
        var from = prev && s.t0 - prev.t1 < .014 && MOUTH[prev.v] || NEUTRAL;
        var to = next && next.t0 - s.t1 < .014 && MOUTH[next.v] || NEUTRAL;
        var mouth = mix(from, MOUTH[s.v], ease((t - s.t0) / .025));
        if (to === NEUTRAL) mouth = mix(NEUTRAL, mouth, ease((s.t1 - t) / .024));
        return mouth;
      }
      return NEUTRAL;
    }
    return NEUTRAL;
  }

  function Director() {
    this.clip = 'stand';
    this.since = 0;
    this.previous = null;
    this.pending = null;
    this.action = null;
  }
  Director.prototype.request = function (text, now, activities, allowPrivate) {
    this.action = null;
    var entry = requestedActivity(text, activities, allowPrivate);
    this.pending = entry && { clip: entry.clip || entry.id, duration: entry.duration, expires: now + 90,
      scene: entry.scene || '', effect: entry.effect || '' };
  };
  Director.prototype.wake = function (now) {
    if (!this.pending) this.action = { clip: 'greet', until: now + 3.1 };
  };
  Director.prototype.play = function (entry, now) {
    var clip = (entry && typeof entry.clip === 'string' && entry.clip) ? entry.clip : entry.id;
    var duration = Math.max(0.1, Number(entry && entry.duration) || 6);
    // Manual UI/voice activity selections start immediately, never waiting for a
    // pending assistant turn or a silent replacement clip.
    this.pending = null;
    this._forceClip = true;
    if (this.clip === clip) this.since = now;
    this.action = { clip: clip, until: now + duration,
      scene: (entry && entry.scene) || '', effect: (entry && entry.effect) || '' };
  };
  Director.prototype.stop = function () {
    this.pending = null;
    this.action = null;
    this._forceClip = true;
    this.since = -1e9;
  };
  Director.prototype.frame = function (now, phase, mouth, recording) {
    if (recording) this.action = null;
    if (this.pending && this.pending.expires < now) this.pending = null;
    var clip;
    if (this.action && this.action.until <= now) this.action = null;
    if (this.action) clip = this.action.clip;
    else if (phase === 'speaking') clip = 'talk';
    else if (phase === 'thinking') clip = 'think';
    else if (recording) clip = 'listen';
    else {
      if (this.pending) {
        this.action = { clip: this.pending.clip, until: now + this.pending.duration,
          scene: this.pending.scene || '', effect: this.pending.effect || '' };
        this.pending = null;
      }
      if (this.action && this.action.until <= now) this.action = null;
      clip = this.action ? this.action.clip : phase === 'listening' ? 'listen' :
        ['stand', 'weight_shift', 'stand', 'relaxed'][Math.floor(now / 11) % 4];
    }
    if (clip !== this.clip && (this._forceClip || !this.previous || now - this.since >= .55)) {
      this.previous = { clip: this.clip, time: (now - this.since) % 3600 };
      this.clip = clip;
      this.since = now;
    }
    this._forceClip = false;
    var elapsed = now - this.since;
    if (elapsed >= .55) this.previous = null;
    return { clip: this.clip, time: Math.min(elapsed, 3600), previous: this.previous,
      clock: now % 3600, mouth: mouth };
  };

  function Portrait(canvas, options) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d', { alpha: false });
    this.options = options;
    this.director = new Director();
    this.segments = [];
    this.latency = .08;
    this.active = false;
    this.generation = 0;
  }
  Portrait.prototype.timeline = function (timeline, start, duration) {
    this.segments.push({ timeline: timeline, start: start, duration: duration });
    if (this.segments.length > 64) this.segments.shift();
  };
  Portrait.prototype.clear = function () { this.segments = []; };
  Portrait.prototype.setActive = function (active) {
    if (this.active === active) return;
    this.active = active;
    var generation = ++this.generation;
    clearTimeout(this.timer);
    if (active) this.draw(generation);
  };
  Portrait.prototype.draw = async function (generation) {
    var self = this;
    if (!this.active || generation !== this.generation) return;
    // An old generation may be leaving the shared Blender worker; don't overlap requests.
    function schedule(delay) { self.timer = setTimeout(function () { self.draw(generation); }, delay); }
    if (this.inFlight) { schedule(80); return; }
    var started = performance.now() / 1000;
    if (this.epoch === undefined) this.epoch = started;
    var clock = this.options.clock();
    this.segments = this.segments.filter(function (s) { return s.start + s.duration > clock - .2; });
    var predicted = clock + this.latency;
    var playing = this.segments.some(function (s) { return predicted >= s.start && predicted < s.start + s.duration; });
    var state = this.options.state();
    var phase = playing ? 'speaking' : state.phase === 'speaking' ? 'thinking' : state.phase;
    var pose = this.director.frame(started - this.epoch, phase, mouthAt(this.segments, predicted), state.recording);
    this.inFlight = true;
    var delay = 0;
    try {
      var response = await this.options.request(pose);
      if (response.status === 429) { delay = 180; return; }
      if (!response.ok) throw new Error('HTTP ' + response.status);
      var blob = await response.blob();
      var url = URL.createObjectURL(blob);
      try {
        var img = new Image();
        await new Promise(function (resolve, reject) { img.onload = resolve; img.onerror = reject; img.src = url; });
        if (generation !== this.generation || !this.active) return;
        if (this.canvas.width !== img.naturalWidth || this.canvas.height !== img.naturalHeight) {
          this.canvas.width = img.naturalWidth;
          this.canvas.height = img.naturalHeight;
        }
        this.ctx.drawImage(img, 0, 0);
        this.canvas.dataset.clip = pose.clip;
        this.canvas.dataset.jaw = String(pose.mouth[0]);
        var elapsed = performance.now() / 1000 - started;
        if (elapsed < .6) this.latency = Math.min(.25, this.latency * .75 + elapsed * .25);
        this.options.visible(true);
        delay = Math.max(0, (phase === 'speaking' || this.director.action ? 66 : 95) - elapsed * 1000);
      } finally { URL.revokeObjectURL(url); }
    } catch (error) {
      if (generation === this.generation) this.options.error(error);
    } finally {
      this.inFlight = false;
      if (this.active && generation === this.generation) schedule(delay);
    }
  };

  root.JannikPortrait = Portrait;
  root.JannikDirector = Director;
  root.JannikMouthAt = mouthAt;
  root.AvatarGalleryCommand = galleryCommand;
  if (typeof module !== 'undefined') module.exports = { Director: Director, mouthAt: mouthAt,
    requestedActivity: requestedActivity, galleryCommand: galleryCommand, commandKey: commandKey };
})(typeof window !== 'undefined' ? window : globalThis);
