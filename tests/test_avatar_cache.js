'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const build = fs.readFileSync('web/index.html','utf8').match(/name="mateo-build" content="([^"]+)"/)[1];
global.document = {querySelector: () => ({content: build})};
require('../web/static/avatar3d.js');
const client = Object.create(global.Avatar3DClient.prototype);
Object.assign(client, {modelCache:{}, modelCacheOrder:[], privateOn:true, options:{}});
const calls = [];
global.fetch = async (url, opts) => {
  assert.equal(opts.cache, 'no-store');
  assert.ok(url.endsWith('?v='+build));
  calls.push(url);
  return {ok:true, arrayBuffer:async () => new ArrayBuffer(16)};
};
(async () => {
  client._preloadOutfits('a');
  client.privateOn = false;
  await new Promise(setImmediate);
  assert.equal(calls.length, 4);
  assert.equal(Object.keys(client.modelCache).length, 2);
  assert.ok(!Object.keys(client.modelCache).some(url=>/basis|nude/.test(url)));
  for (let i=0;i<15;i++) client._cacheBuffer('/api/avatar/3d/model/a/look'+i, new ArrayBuffer(1));
  assert.equal(Object.keys(client.modelCache).length, 12);
  console.log('Version, cache policy, private-mode race and eviction OK');
})().catch(err=>{console.error(err);process.exitCode=1;});
