/* Visible AI – Mateo PWA Service Worker
 * v36: network-first app shell, automatic update for existing clients, versioned asset cache.
 * - API, WebSocket, /media/* und alles Nicht-GET wird NIE gecacht.
 * - Navigationen laden die App-Shell zuerst aus dem Netz (no-store) und fallen nur bei Offline/Timeout auf den
 *   lokalen Cache zurück; so kann kein veraltetes v21/v28-HTML mehr hängenbleiben.
 * - Statische, versionierte Assets werden cache-first gehalten; ein Versionssprung leert alte Caches.
 * - Beim Upgrade werden bereits offene Fenster/PWAs über postMessage + navigate auf die neue Shell umgestellt.
 */
'use strict';

var VERSION = 'mateo-v90';
var CACHE_STATIC = 'mateo-static-' + VERSION;
var CACHE_PAGES = 'mateo-pages-' + VERSION;

var CORE = [
  '/static/app.js?v=89',
  '/static/jannik.js?v=16',
  '/static/vendor/three.min.js',
  '/static/vendor/GLTFLoader.js',
  '/static/avatar3d_layout.js?v=7',
  '/static/avatar3d.js?v=50',
  '/static/avatar3d_props.js?v=8',
  '/static/avatar3d_companion.js?v=20',
  '/static/avatar3d_apartment.js?v=12',
  '/static/avatar3d/pair_animations.json',
  '/static/avatar3d/prop_bindings.json?v=78',
  '/static/avatar3d/kitchen_computer_manifest.json',
  '/static/avatar3d/apartment.json',
  '/static/avatar3d/animations_v70.glb',
  '/static/rig.js?v=24',
  '/static/styles.css?v=55',
  '/manifest.webmanifest',
  '/static/rig/atlas.json',
  '/static/avatar/mateo.jpg',
  '/static/avatar/mateo-poster.jpg',
  '/static/cylinder/cylinder.css?v=1',
  '/static/cylinder/cylinder_engine.js?v=10',
  '/static/cylinder/cylinder.js?v=14',
  '/static/cylinder/control.js?v=9',
  '/static/cylinder/control.css?v=9',
  '/static/cylinder/cylinder_animations.glb?v=mateo-v90',
  '/static/cylinder/cylinder_animations.json?v=mateo-v90',
  '/static/cylinder/cylinder_rig.json',
  '/static/icons/apple-touch-icon-180.png',
  '/static/icons/icon-192.png',
  '/static/icons/icon-512.png',
  '/static/icons/icon-maskable-512.png'
];

var OPTIONAL = [
  '/static/avatar/mateo-upper.jpg', '/static/avatar/mateo-seated.jpg', '/static/avatar/mateo-standing.jpg', '/static/avatar/mateo-leaning.jpg', '/static/avatar/mateo-side.jpg', '/static/avatar/mateo-shirtless.jpg', '/static/avatar/mateo-relaxed.jpg', '/static/avatar/mateo-boxers.jpg', '/static/avatar/mateo-swim.jpg', '/static/avatar/mateo-sleep.jpg', '/static/avatar/mateo-artistic.jpg',
  '/static/avatar/outfits/freizeit.jpg', '/static/avatar/outfits/shirtless.jpg', '/static/avatar/outfits/relaxed.jpg', '/static/avatar/outfits/boxers.jpg', '/static/avatar/outfits/swim.jpg', '/static/avatar/outfits/sleep.jpg', '/static/avatar/outfits/artistic.jpg'
];

function cacheOne(cache, url, noStore) {
  return fetch(url, { credentials: 'same-origin', cache: noStore ? 'no-store' : 'default' }).then(function (res) {
    if (res && res.ok && res.type === 'basic') {
      return cache.put(url, res.clone()).then(function () { return true; }).catch(function () { return false; });
    }
    return false;
  }).catch(function () { return false; });
}

function precache(cache, list) {
  return Promise.all(list.map(function (url) { return cacheOne(cache, url, false); }));
}

self.addEventListener('install', function (event) {
  event.waitUntil(
    caches.open(CACHE_STATIC).then(function (cache) {
      return precache(cache, CORE);
    }).then(function () {
      return caches.open(CACHE_PAGES);
    }).then(function (pcache) {
      return fetch('/', { credentials: 'same-origin', cache: 'no-store' }).then(function (res) {
        if (res && res.ok && res.type === 'basic') return pcache.put('/', res.clone()).catch(function () {});
        return null;
      }).catch(function () { return null; });
    }).catch(function () { return null; }).then(function () { return self.skipWaiting(); })
  );
});

self.addEventListener('activate', function (event) {
  event.waitUntil(
    caches.keys().then(function (keys) {
      var hadOld = keys.some(function (key) {
        return key !== CACHE_STATIC && key !== CACHE_PAGES;
      });
      return Promise.all(keys.map(function (key) {
        if (key !== CACHE_STATIC && key !== CACHE_PAGES) return caches.delete(key);
        return null;
      })).then(function () { return hadOld; });
    }).then(function (hadOld) {
      return self.clients.claim().then(function () {
        if (!hadOld) return null;
        // Upgrade von einer alten Shell (z. B. v21/v28/v35): offene PWAs/Fenster automatisch neu laden.
        return self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(function (clients) {
          // Sanierung v62: never force-navigate an open tab from the service worker
          // (that interrupted running animations/turns). Clients switch once, calmly,
          // when their build differs and no turn is active.
          return Promise.all(clients.map(function (client) {
            try { client.postMessage({ type: 'sw-activated', version: VERSION }); } catch (e) {}
            return null;
          }));
        });
      });
    }).catch(function () {})
  );
});

/* Pfade, die niemals in den Cache dürfen. */
function isUncacheable(url) {
  var p = url.pathname;
  if (url.origin !== self.location.origin) return true;
  if (p.indexOf('/api/') === 0 || p === '/api') return true;
  if (p.indexOf('/media/') === 0 || p === '/media') return true;
  if (p === '/ws' || p.indexOf('/ws/') === 0) return true;
  if (p === '/sw.js') return true;
  return false;
}

function isNavigation(request, url) {
  if (request.mode === 'navigate') return true;
  var accept = request.headers.get('accept') || '';
  return accept.indexOf('text/html') !== -1 && (url.pathname === '/' || url.pathname.indexOf('/static/') !== 0);
}

function offlineResponse() {
  return new Response('<h1>Mateo ist gerade offline</h1><p>Bitte verbinde dich mit dem WLAN und versuche es erneut.</p>', {
    status: 503, headers: { 'Content-Type': 'text/html; charset=utf-8' }
  });
}

function cachedShell() {
  return caches.open(CACHE_PAGES).then(function (cache) {
    return cache.match('/cylinder').then(function (hit) { return hit || cache.match('/'); }).then(function (hit) { return hit || null; });
  }).catch(function () { return null; });
}

/* Netz zuerst; frische Shell wird sofort ausgeliefert und für offline gespeichert.
 * Nur wenn das Netz nicht innerhalb von 2,5 s antwortet oder offline ist, dient der Cache als Rückfall. */
function handleNavigation(request) {
  var network = fetch(request, { credentials: 'same-origin', cache: 'no-store' }).then(function (res) {
    if (res && res.ok && res.type === 'basic') {
      try {
        var reqUrl = new URL(request.url);
        if (reqUrl.pathname === '/' || reqUrl.pathname === '/cylinder') {
          var copy = res.clone();
          caches.open(CACHE_PAGES).then(function (cache) { return cache.put(reqUrl.pathname, copy); }).catch(function () {});
        }
      } catch (e) {}
    }
    return res;
  });
  return new Promise(function (resolve) {
    var settled = false;
    var finish = function (res) { if (!settled && res) { settled = true; resolve(res); } };
    var timer = setTimeout(function () {
      cachedShell().then(function (hit) { if (hit) finish(hit); });
    }, 2500);
    network.then(function (res) {
      clearTimeout(timer);
      if (!settled) { settled = true; resolve(res); }
    }).catch(function () {
      clearTimeout(timer);
      cachedShell().then(function (hit) {
        if (!settled) { settled = true; resolve(hit || offlineResponse()); }
      });
    });
  });
}

/* Cache-first für Bilder, Atlanten und versionierte Skripte; Cache-Miss lädt aus dem Netz. */
function handleAsset(request) {
  return caches.open(CACHE_STATIC).then(function (cache) {
    return cache.match(request, { ignoreSearch: false }).then(function (cached) {
      if (cached) return cached;
      return fetch(request).then(function (res) {
        if (res && res.ok && res.type === 'basic') {
          var copy = res.clone();
          cache.put(request, copy).catch(function () {});
        }
        return res;
      }).catch(function () {
        return caches.match(request, { ignoreSearch: true }).then(function (alt) {
          return alt || new Response('', { status: 504, statusText: 'Offline' });
        });
      });
    });
  });
}

self.addEventListener('fetch', function (event) {
  var request = event.request;
  if (request.method !== 'GET') return;
  var url;
  try { url = new URL(request.url); } catch (e) { return; }
  if (url.protocol !== 'http:' && url.protocol !== 'https:') return;
  if (isUncacheable(url)) return; // Netzwerk direkt, niemals Cache
  if (request.headers.has('range')) return;
  if (isNavigation(request, url)) {
    event.respondWith(handleNavigation(request));
    return;
  }
  // v88: Cylinder-Skripte/Katalog/Animationspaket immer zuerst aus dem Netz holen
  // (Server liefert no-cache/ETag); Cache nur als Offline-Rückfall.
  if (url.pathname.indexOf('/static/cylinder/') === 0) {
    event.respondWith(fetch(request, { cache: 'no-store' }).then(function (res) {
      if (res && res.ok && res.type === 'basic') {
        var copy = res.clone();
        caches.open(CACHE_STATIC).then(function (cache) { cache.put(request, copy).catch(function () {}); }).catch(function () {});
      }
      return res;
    }).catch(function () {
      return caches.match(request, { ignoreSearch: true }).then(function (alt) {
        return alt || new Response('', { status: 504, statusText: 'Offline' });
      });
    }));
    return;
  }
  event.respondWith(handleAsset(request));
});

self.addEventListener('message', function (event) {
  if (event.data && event.data.type === 'skipWaiting') {
    self.skipWaiting();
  }
});
