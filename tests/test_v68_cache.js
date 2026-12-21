'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const build = fs.readFileSync('web/index.html', 'utf8').match(/name="mateo-build" content="([^"]+)"/)[1];
global.document = { querySelector: () => ({ content: build }) };
require('../web/static/avatar3d.js');
function make(ua, mem) {
  const client = Object.create(global.Avatar3DClient.prototype);
  Object.assign(client, { modelCache: {}, modelCacheOrder: [], privateOn: true, options: {}, _cacheLimit: undefined });
  Object.defineProperty(globalThis, 'navigator', { value: { userAgent: ua, deviceMemory: mem }, configurable: true });
  return client;
}
const desktop = make('Mozilla/5.0 (Windows NT 10.0; Win64; x64)', 8);
assert.equal(desktop._modelCacheLimit(), 12);
for (let i = 0; i < 15; i++) desktop._cacheBuffer('/api/avatar/3d/model/a/look' + i, new ArrayBuffer(1));
assert.equal(Object.keys(desktop.modelCache).length, 12);
const iphone = make('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148', 0);
assert.equal(iphone._modelCacheLimit(), 4);
for (let i = 0; i < 8; i++) iphone._cacheBuffer('/api/avatar/3d/model/a/look' + i, new ArrayBuffer(1));
assert.equal(Object.keys(iphone.modelCache).length, 4);
assert.ok(iphone.modelCacheOrder.length <= 4);
const lowMem = make('Mozilla/5.0 (Linux; Android 13)', 4);
assert.equal(lowMem._modelCacheLimit(), 4);
console.log('V68 cache limit OK: desktop 12, iPhone/low-memory 4');
