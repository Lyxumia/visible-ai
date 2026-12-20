// v57: verify the sofa/bed penetration metric used by grounding and the debug scanner.
const fs = require('fs'), vm = require('vm'), assert = require('assert');
const src = fs.readFileSync('web/static/avatar3d.js', 'utf8');
const start = src.indexOf('function furniturePenetration(body, indices, scene, floor) {');
assert(start >= 0, 'furniturePenetration missing');
let i = src.indexOf('{', start), depth = 0, end = -1;
for (; i < src.length; i++) {
  if (src[i] === '{') depth++;
  else if (src[i] === '}') { depth--; if (depth === 0) { end = i + 1; break; } }
}
assert(end > start, 'furniturePenetration end');
class V { constructor() { this.x = 0; this.y = 0; this.z = 0; } applyMatrix4() { return this; } }
const sandbox = { root: { THREE: { Vector3: V } } };
vm.runInNewContext(src.slice(start, end) + '\nthis.fn = furniturePenetration;', sandbox);
function run(points, scene, floor) {
  const rest = points.map(p => p[3] == null ? 1.0 : p[3]);
  const body = {
    geometry: { attributes: { position: { getY: k => rest[k] } } },
    matrixWorld: {},
    boneTransform(k, v) { v.x = points[k][0]; v.y = points[k][1]; v.z = points[k][2]; }
  };
  return sandbox.fn(body, points.map((_, k) => k), scene, floor == null ? 0.0055 : floor);
}
let r = run([[0, 0.40, -1.0, 0.9]], 'sofa');
assert.equal(r.body.region, 'sofa_seat'); assert(Math.abs(r.body.depth - 0.04) < 1e-4);
assert.equal(r.legs.region, 'sofa_seat'); assert.equal(r.floor, null);
r = run([[0, 0.20, -1.2, 0.2]], 'sofa');
assert.equal(r.body.region, 'sofa_lower'); assert(Math.abs(r.body.depth - 0.085) < 1e-4);
r = run([[1.20, 0.40, -1.2, 0.9]], 'sofa');
assert.equal(r.body.region, 'sofa_arm'); assert(Math.abs(r.body.depth - 0.08) < 1e-4);
r = run([[0, 0.50, -1.65, 1.2]], 'sofa');
assert.equal(r.body.region, 'sofa_back'); assert(Math.abs(r.body.depth - 0.065) < 1e-4);
assert.equal(r.legs, null, 'upper body is not counted as leg');
r = run([[0, 0.50, -1.0, 1.0]], 'bedroom');
assert.equal(r.body.region, 'bed_topper'); assert(Math.abs(r.body.depth - 0.05) < 1e-4);
r = run([[0, 0.20, -1.0, 0.5]], 'bedroom');
assert.equal(r.body.region, 'bed_mattress'); assert(Math.abs(r.body.depth - 0.08) < 1e-4);
r = run([[0, 0.05, -1.0, 0.1]], 'bedroom');
assert.equal(r.body.region, 'bed_frame'); assert(Math.abs(r.body.depth - 0.045) < 1e-4);
r = run([[0, 0.028, -0.412, 0.0]], 'bedroom');
assert.equal(r.body, null, 'feet dangling below the mattress overhang do not count as sinking');
r = run([[0, -0.05, 0.0, 0.0]], 'sofa');
assert.equal(r.body, null); assert(Math.abs(r.floor.depth - 0.0555) < 1e-4);
r = run([[0, 0.443, -1.0, 0.9]], 'sofa');
assert.equal(r.body, null, 'resting on the seat top is allowed');
console.log('Sofa/Bett-Penetrationsmetrik: Boxen, Bein-Erkennung, Fußkante und Boden OK');
