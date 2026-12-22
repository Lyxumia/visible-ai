'use strict';
const assert = require('node:assert/strict');
const THREE = require('../web/static/vendor/three.min.js');
class Actor {
  constructor() {
    this.root = new THREE.Object3D();
    this.mixer = new THREE.AnimationMixer(this.root);
    this.clipMap = {};
    this.apartmentMode = true;
  }
  play(name) {
    this.currentClip = name;
    this.action = this.mixer.clipAction(this.clipMap[name]).play();
  }
  _play(name) { this.play(name); }
  _playCompanion(name) { this.companion.play(name); }
}
global.Avatar3DClient = Actor;
global.__MATEO_APARTMENT_LAYOUT = require('../web/static/avatar3d/apartment.json');
require('../web/static/avatar3d_apartment.js');
for (const key of ['primary', 'companion']) {
  const client = new Actor();
  client._aptVisibility = () => {};
  const secondary = key === 'companion';
  const actor = secondary ? (client.companion = new Actor()) : client;
  for (const name of ['stand', 'eat', 'k70_stomp_walk']) {
    actor.clipMap[name] = new THREE.AnimationClip(name, 1, []);
  }
  actor.play('eat');
  let arrivals = 0;
  client.apartmentStartWalk(key, {route:[[0, 0.15]], speed:1, standUpS:0,
    toRoom:'living', onArrive:()=>arrivals++});
  const state = secondary ? client.compWalkState : client.walkState;
  function tick(dt) {
    actor.mixer.update(dt);
    client._aptStepWalks();
  }
  tick(0.1);
  assert.equal(state.z, 0);
  const play = () => secondary ? client._playCompanion() : client._play();
  play();
  assert.equal(actor.currentClip, 'stand');
  tick(0.1);
  assert.equal(state.z, 0);
  actor.clipMap.a2_bewegung_02 = new THREE.AnimationClip('a2_bewegung_02', 1, []);
  play();
  actor.action.paused = true;
  tick(0.1);
  assert.equal(state.z, 0);
  actor.action.paused = false;
  state.yaw = Math.PI;
  tick(0.1);
  assert.equal(state.z, 0);
  state.yaw = 0;
  tick(0.1);
  for (let i=0; i<10; i++) client._aptStepWalks();
  assert.ok(Math.abs(state.z - 0.1) < 1e-8);
  assert.equal(arrivals, 0);
  tick(0.05);
  tick(0.05);
  assert.equal(arrivals, 1);
  assert.equal(state.z, 0.15);
}
