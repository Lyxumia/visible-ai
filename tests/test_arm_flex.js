'use strict';
const assert = require('node:assert/strict');
const THREE = require('../web/static/vendor/three.min.js');
require('../web/static/avatar3d.js');

const client = Object.create(global.Avatar3DClient.prototype);
client._updateArmFlex(); // Old GLBs have no corrective targets.
const joint = (x, y) => ({matrixWorld: new THREE.Matrix4().makeTranslation(x, y, 0)});
const weights = [0, 0, 0.3];
Object.assign(client, {
  _armA: new THREE.Vector3(), _armB: new THREE.Vector3(), _armC: new THREE.Vector3(),
  armTargets: [0, 1].map(index => ({
    index, values: weights, shoulder: joint(0, 0), elbow: joint(1, 0), wrist: joint(2, 0)
  }))
});
for (const index of [0, 1]) {
  let prev = -1;
  for (let step=0; step<=120; step++) {
    const angle = step*Math.PI/180;
    client.armTargets[index].wrist = joint(1 + Math.cos(angle), Math.sin(angle));
    client._updateArmFlex();
    assert.ok(weights[index] >= prev && weights[index] <= 1);
    assert.equal(weights[1-index], 0);
    assert.equal(weights[2], 0.3);
    prev = weights[index];
  }
  assert.equal(weights[index], 1);
  client.armTargets[index].wrist = joint(2, 0);
  client._updateArmFlex();
  assert.equal(weights[index], 0);
}
console.log('Independent arm flexion and extension OK');
