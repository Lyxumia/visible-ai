/* Visible AI – Mateo PWA Service Worker
 * - API, WebSocket, /media/* und alles Nicht-GET wird NIE gecacht.
 * - App-Shell (HTML) wird sofort aus dem lokalen Cache geliefert und im Hintergrund aktualisiert
 *   (stale-while-revalidate) – die UI startet damit auch, während der Server noch Modelle vorlädt.
 * - Statische Assets (Bilder, Atlanten, versionierte Skripte) werden cache-first lokal gehalten und
 *   bei Bedarf (Cache-Miss) nachgeladen; ein Versionssprung des SW leert alte Caches.
 */
'use strict';

var VERSION = 'mateo-v21';
var CACHE_STATIC = 'mateo-static-' + VERSION;
var CACHE_PAGES = 'mateo-pages-' + VERSION;

/* Kern-Assets: müssen für die App funktionieren (einzeln, damit ein fehlendes Asset den Rest nicht blockiert). */
var CORE = [
  '/static/app.js?v=21',
  '/static/rig.js?v=21',
  '/static/styles.css?v=21',
  '/manifest.webmanifest',
  '/static/rig/atlas.json',
  '/static/avatar/mateo.jpg',
  '/static/avatar/mateo-poster.jpg',
  '/static/icons/apple-touch-icon-180.png',
  '/static/icons/icon-192.png',
  '/static/icons/icon-512.png',
  '/static/icons/icon-maskable-512.png'
];

/* Weitere Bilder/Atlanten werden bei Bedarf cache-first gespeichert (nicht den Erststart blockieren). */
var OPTIONAL = [
  '/static/avatar/mateo-upper.jpg', '/static/avatar/mateo-seated.jpg', '/static/avatar/mateo-standing.jpg', '/static/avatar/mateo-leaning.jpg', '/static/avatar/mateo-side.jpg', '/static/avatar/mateo-shirtless.jpg', '/static/avatar/mateo-relaxed.jpg', '/static/avatar/mateo-boxers.jpg', '/static/avatar/mateo-swim.jpg', '/static/avatar/mateo-sleep.jpg', '/static/avatar/mateo-artistic.jpg',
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

function offlineResponse() {
  return new Response('<h1>Mateo ist gerade offline</h1><p>Bitte verbinde dich mit dem WLAN und versuche es erneut.</p>', {
    status: 503, headers: { 'Content-Type': 'text/html; charset=utf-8' }
  });
}

/* App-Shell sofort aus dem Cache (stale-while-revalidate); Netzwerk aktualisiert im Hintergrund.
 * Ohne Cache (Erstbesuch): Netzwerk; erst bei Unerreichbarkeit Fehlermeldung. */
function handleNavigation(request) {
  return caches.open(CACHE_PAGES).then(function (cache) {
    return cache.match('/').then(function (cached) {
      var network = fetch(request).then(function (res) {
        if (res && res.ok && res.type === 'basic') {
          var copy = res.clone();
          cache.put('/', copy).catch(function () {});
          return res;
        }
        return cached || res;
      }).catch(function () {
        if (cached) return cached;
        return caches.match('/').then(function (alt) { return alt || offlineResponse(); });
      });
      if (cached) {
        network.catch(function () {});
        return cached;
      }
      return network;
    });
  });
}

/* Cache-first für Bilder, Atlanten und versionierte Skripte; Cache-Miss lädt aus dem Netz und speichert lokal. */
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
  if (request.headers.has('range')) return; // Range-Requests (z.B. Video-Seeking) nicht abfangen
  if (isNavigation(request, url)) {
    event.respondWith(handleNavigation(request));
    return;
  }
  event.respondWith(handleAsset(request));
});

self.addEventListener('message', function (event) {
  if (event.data && event.data.type === 'skipWaiting') {
    self.skipWaiting();
  }
});
