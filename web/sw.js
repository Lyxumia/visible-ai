/* Visible AI – Mateo PWA Service Worker
 * - API, WebSocket, /media/* und alles Nicht-GET wird NIE gecacht.
 * - HTML: network-first mit Cache-Fallback (funktioniert auch offline).
 * - Statische Assets: stale-while-revalidate.
 * - Versionierten Cache-Namen bei jedem Deployment erhöhen.
 */
'use strict';

var VERSION = 'mateo-v15';
var CACHE_STATIC = 'mateo-static-' + VERSION;
var CACHE_PAGES = 'mateo-pages-' + VERSION;

/* Kern-Assets: müssen für die App funktionieren (einzeln, damit ein fehlendes Asset den Rest nicht blockiert). */
var CORE = [
  '/',
  '/static/app.js?v=15',
  '/static/rig.js?v=15',
  '/static/styles.css?v=15',
  '/manifest.webmanifest',
  '/static/rig/atlas.json',
  '/static/avatar/mateo.jpg',
  '/static/avatar/mateo-poster.jpg',
  '/static/icons/apple-touch-icon-180.png',
  '/static/icons/icon-192.png',
  '/static/icons/icon-512.png',
  '/static/icons/icon-maskable-512.png'
];

/* Rig-Sprites & optionale Bilder: best effort (dürfen fehlen, z.B. wenn mateo-*.jpg noch nicht existieren). */
var OPTIONAL = [
  '/static/rig/viseme_A.webp', '/static/rig/viseme_E.webp', '/static/rig/viseme_I.webp', '/static/rig/viseme_O.webp',
  '/static/rig/viseme_U.webp', '/static/rig/viseme_M.webp', '/static/rig/viseme_F.webp', '/static/rig/viseme_L.webp',
  '/static/rig/viseme_S.webp', '/static/rig/viseme_SCH.webp', '/static/rig/viseme_W.webp', '/static/rig/viseme_K.webp',
  '/static/rig/viseme_N.webp', '/static/rig/viseme_D.webp', '/static/rig/blink.webp', '/static/rig/gaze_left.webp',
  '/static/rig/gaze_right.webp',
  '/static/avatar/mateo.jpg', '/static/avatar/mateo-upper.jpg', '/static/avatar/mateo-seated.jpg', '/static/avatar/mateo-standing.jpg', '/static/avatar/mateo-leaning.jpg', '/static/avatar/mateo-side.jpg', '/static/avatar/mateo-shirtless.jpg', '/static/avatar/mateo-relaxed.jpg', '/static/avatar/mateo-boxers.jpg', '/static/avatar/mateo-swim.jpg', '/static/avatar/mateo-sleep.jpg', '/static/avatar/mateo-artistic.jpg',
  '/static/avatar/outfits/freizeit.jpg', '/static/avatar/outfits/shirtless.jpg', '/static/avatar/outfits/relaxed.jpg', '/static/avatar/outfits/boxers.jpg', '/static/avatar/outfits/swim.jpg', '/static/avatar/outfits/sleep.jpg', '/static/avatar/outfits/artistic.jpg'
];

function cacheOne(cache, url) {
  return fetch(url, { credentials: 'same-origin' }).then(function (res) {
    if (res && res.ok && res.type === 'basic') {
      return cache.put(url, res.clone()).then(function () { return true; });
    }
    return false;
  }).catch(function () { return false; });
}

function precache(cache, list) {
  return Promise.all(list.map(function (url) { return cacheOne(cache, url); }));
}

self.addEventListener('install', function (event) {
  event.waitUntil(
    caches.open(CACHE_STATIC).then(function (cache) {
      return precache(cache, CORE).then(function () { return precache(cache, OPTIONAL); });
    }).then(function () { return self.skipWaiting(); })
  );
});

self.addEventListener('activate', function (event) {
  event.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.map(function (key) {
        if (key !== CACHE_STATIC && key !== CACHE_PAGES) return caches.delete(key);
        return null;
      }));
    }).then(function () { return self.clients.claim(); })
  );
});

/* Pfade, die niemals in den Cache dürfen. */
function isUncacheable(url) {
  var p = url.pathname;
  if (url.origin !== self.location.origin) return true;
  if (p.indexOf('/api/') === 0 || p === '/api') return true;
  if (p.indexOf('/media/') === 0 || p === '/media') return true;
  if (p === '/ws' || p.indexOf('/ws/') === 0) return true;
  return false;
}

function isNavigation(request, url) {
  if (request.mode === 'navigate') return true;
  var accept = request.headers.get('accept') || '';
  return accept.indexOf('text/html') !== -1 && (url.pathname === '/' || url.pathname.indexOf('/static/') !== 0);
}

/* Network-first für HTML/Navigation; bei Offline/Fehler aus dem Cache. */
function handleNavigation(request) {
  return fetch(request).then(function (res) {
    if (res && res.ok && res.type === 'basic') {
      var copy = res.clone();
      caches.open(CACHE_PAGES).then(function (cache) {
        cache.put('/', copy).catch(function () {});
      }).catch(function () {});
      return res;
    }
    return fallbackPage(res);
  }).catch(function () {
    return caches.match('/').then(function (cached) {
      return cached || new Response('<h1>Mateo ist gerade offline</h1><p>Bitte verbinde dich mit dem WLAN und versuche es erneut.</p>', {
        status: 503, headers: { 'Content-Type': 'text/html; charset=utf-8' }
      });
    });
  });
}

function fallbackPage(res) {
  return caches.match('/').then(function (cached) { return cached || res; });
}

/* Stale-while-revalidate für statische Assets. */
function handleAsset(request) {
  var update = fetch(request).then(function (res) {
    if (res && res.ok && res.type === 'basic') {
      var copy = res.clone();
      caches.open(CACHE_STATIC).then(function (cache) { cache.put(request, copy).catch(function () {}); }).catch(function () {});
    }
    return res;
  });
  return caches.open(CACHE_STATIC).then(function (cache) {
    return cache.match(request, { ignoreSearch: false }).then(function (cached) {
      if (cached) {
        // Hintergrund-Update; Fehler ignorieren
        update.catch(function () {});
        return cached;
      }
      return update.catch(function () {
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
  if (request.headers.has('range')) return; // Range-Requests (z.B. Video-Seeking) nicht abfangen
  if (isNavigation(request, url)) {
    event.respondWith(handleNavigation(request));
    return;
  }
  // Statische Dateien, Manifest, Icons, dynamische Bilder: stale-while-revalidate
  event.respondWith(handleAsset(request));
});

/* Optional: Aufräumen alter Caches, wenn der SW eine Nachricht erhält. */
self.addEventListener('message', function (event) {
  if (event.data && event.data.type === 'skipWaiting') {
    self.skipWaiting();
  }
});
