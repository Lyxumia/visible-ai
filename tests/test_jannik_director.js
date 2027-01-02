// node tests/test_jannik_director.js
// or: jsc tests/test_jannik_director.js
var api;
if (typeof require === 'function') {
  api = require('../web/static/jannik.js');
} else {
  globalThis.module = { exports: {} };
  load('web/static/jannik.js');
  api = module.exports;
}
function assert(value, message) { if (!value) throw new Error(message); }

var d = new api.Director();
assert(d.frame(1, 'listening', [0, 0, 0], true).clip === 'listen', 'actual listening');
assert(d.frame(1.2, 'speaking', [5, 0, 1], false).clip === 'listen', 'ongoing fade is continuous');
var talk = d.frame(1.6, 'speaking', [5, 0, 1], false);
assert(talk.clip === 'talk' && talk.previous.clip === 'listen' && talk.mouth[0] === 5, 'audio keeps its timing');
d.request('Zeig Yoga.', 2);
assert(d.frame(2.4, 'thinking', [0, 0, 0], false).clip === 'think', 'do not start the activity during the response');
assert(d.frame(3, 'idle', [0, 0, 0], false).clip === 'yoga_flow', 'recognized activity');
assert(d.frame(4, 'listening', [0, 0, 0], true).clip === 'listen', 'recording interrupts activity');
assert(api.requestedActivity('Was ist Yoga?') === null, 'topics do not start an activity');
assert(api.requestedActivity('Zeig bitte kein Yoga.') === null, 'negation does not start an activity');
var chunks = [{ start: 5, duration: 1, timeline: { visemes: [
  { v: 'A', t0: .1, t1: .3 }, { v: 'M', t0: .3, t1: .4 }, { v: 'U', t0: .4, t1: .62 }
] } }];
assert(api.mouthAt(chunks, 5.2)[0] > 10, 'A shape after scheduled audio onset');
assert(api.mouthAt(chunks, 5.35)[0] === 0, 'M closes the jaw');
assert(api.mouthAt(chunks, 5.5)[2] === 1, 'U rounds the mouth');
assert(api.mouthAt(chunks, 6)[0] === 0, 'closed at audio end');
var gallery = [{ id: 'jannik_schumann', name: 'Jannik Schumann' }, { id: 'mateo_mateo', name: 'Mateo Mateo' }, { id: 'sun_jian_qi', name: 'Sun Jian Qi' }, { id: 'lorenz_walter', name: 'Lorenz Walter' }];
var movements = [{ id: 'yoga_flow', name: 'Yoga', duration: 12 }];
assert(api.galleryCommand('Wechsle zu Jannik Schümann.', gallery, movements).value === 'jannik_schumann', 'ASR name spelling');
assert(api.galleryCommand('Avatar Mateo Mateo', gallery, movements).value === 'mateo_mateo', '3D Mateo distinctly named');
assert(api.galleryCommand('Wechsle zu Sun Jian Qi.', gallery, movements).value === 'sun_jian_qi', 'Sun Jian Qi voice command');
assert(api.galleryCommand('Zeig Avatar Lorenz Walter', gallery, movements).value === 'lorenz_walter', 'Lorenz Walter voice command');
assert(api.galleryCommand('Wechsle zu Sun.', gallery, movements).value === 'sun_jian_qi', 'Sun short alias');
assert(api.galleryCommand('Wechsle zu 2D Mateo', gallery, movements).value === 'mateo', 'always return to 2D');
assert(api.galleryCommand('Outfit Sport', gallery, movements).value === 'sport', 'outfit voice command');
assert(api.galleryCommand('Animation Yoga', gallery, movements).value === 'yoga_flow', 'clip voice command');
assert(api.galleryCommand('Privatmodus aus', gallery, movements).value === false, 'privacy voice command');
assert(api.galleryCommand('Erzähl mir etwas über Sport', gallery, movements) === null, 'conversation is not consumed');
assert(api.galleryCommand('Outfit Nude', gallery, movements) === null, 'no private web outfit command');

// Dynamic catalog: unique German activation commands + natural alternatives, private gating.
var catalog = [
  { id: 'koya_dance_02', name: 'KOYA Tanz 2', duration: 17.4, command: 'Koya Tanz 2', alternatives: ['Koya 2', 'Koya Choreografie 2'], private: false },
  { id: 'stand', name: 'Ruhig stehen', duration: 8, command: 'Steh ruhig', alternatives: ['Bleib stehen'], private: false },
  { id: 'yoga_flow', name: 'Yoga', duration: 12, command: 'Zeig Yoga', alternatives: ['Yoga'], private: false },
  { id: 'crossleg', clip: 'rascgal_sit_10', name: 'Schneidersitz', duration: 3.03, command: 'Setz dich in den Schneidersitz', alternatives: ['Schneidersitz', 'Schneidersitz einnehmen', 'Sitz im Schneidersitz'], private: false },
  { id: 'rascgal_sit_10', name: 'RASCGAL Sitzen 10', duration: 3.03, command: 'Rascgal Sitzen 10', alternatives: ['Rascgal 10', 'Rascgal Sitz 10', 'Rascgal Sitzpose 10'], private: false },
  { id: 'private_01', name: 'Privatclip 1', duration: 6, command: 'Privatclip 1', alternatives: ['Privat 1'], private: true },
  { id: 'bad_shower', clip: 'ds_getready_02', name: 'Duschen', duration: 24, command: 'Nimm eine Dusche', alternatives: ['Duschen', 'Dusche starten'], private: false, scene: 'bathroom', effect: 'run' },
  { id: 'bad_shave', clip: 'think', name: 'Rasieren', duration: 5.6, command: 'Rasier dich', alternatives: ['Rasieren', 'Rasur'], private: false, scene: 'bathroom', effect: 'shave' },
  { id: 'fitness_kettlebell', clip: 'rascgal_workout_01', name: 'Kettlebell-Training', duration: 4.7, command: 'Zeig Kettlebell Training', alternatives: ['Kettlebell Training', 'Kettlebell'], private: false, scene: 'fitness', effect: 'workout' }
];
var allMoves = catalog.map(function (c) { return { id: c.id, clip: c.clip, name: c.name, command: c.command, alternatives: c.alternatives, duration: c.duration, private: c.private, scene: c.scene, effect: c.effect }; });
assert(api.requestedActivity('Zeig mir bitte Koya Tanz zwei.', catalog, false).id === 'koya_dance_02', 'number words + polite trigger');
assert(api.requestedActivity('Koya Choreografie 2', catalog, false).id === 'koya_dance_02', 'natural alternative');
assert(api.requestedActivity('Steh ruhig', catalog, false).id === 'stand', 'direct activation command');
assert(api.requestedActivity('Was ist Yoga?', catalog, false) === null, 'questions do not activate');
assert(api.requestedActivity('Zeig bitte kein Yoga.', catalog, false) === null, 'negation does not activate');
assert(api.requestedActivity('Privatclip eins', catalog, false) === null, 'private clip blocked outside private mode');
assert(api.requestedActivity('Privatclip eins', catalog, true).id === 'private_01', 'private clip works in private mode');
assert(api.galleryCommand('Steh ruhig', gallery, allMoves, catalog, false).value === 'stand', 'direct voice command in cylinder/gallery path');
assert(api.galleryCommand('Koya Tanz 2', gallery, allMoves, catalog, false).value === 'koya_dance_02', 'catalog command consumed');
assert(api.galleryCommand('Privat 1', gallery, allMoves, catalog, false) === null, 'private command blocked');
assert(api.galleryCommand('Privat 1', gallery, allMoves, catalog, true).value === 'private_01', 'private command allowed');
assert(api.galleryCommand('Outfit Nude', gallery, allMoves, catalog, false) === null, 'nude outfit blocked without private');
assert(api.galleryCommand('Outfit Nude', gallery, allMoves, catalog, true).value === 'nude', 'nude outfit in private mode');
assert(api.galleryCommand('Outfit Original', gallery, allMoves, catalog, false) === null, 'original base outfit blocked without private');
assert(api.galleryCommand('Outfit Original', gallery, allMoves, catalog, true).value === 'basis', 'original base outfit in private mode');
assert(api.galleryCommand('Outfit Basis', gallery, allMoves, catalog, true).value === 'basis', 'basis alias for original base outfit');
var d2 = new api.Director();
d2.request('Koya Tanz 2', 1, allMoves, false);
assert(d2.frame(3, 'idle', [0, 0, 0], false).clip === 'koya_dance_02', 'director uses dynamic catalog');
var privateMoves = allMoves.concat([]);
assert(api.galleryCommand('Wechsle zu Matthias Schweighofer.', [{ id: 'matthias_schweighoefer', name: 'Matthias Schweighöfer' }], allMoves, catalog, false).value === 'matthias_schweighoefer', 'Matthias voice alias');
// Schneidersitz keeps its id/name/commands but plays RASCGAL Sitzen 10 on every avatar.
var crossHit = api.requestedActivity('Schneidersitz', catalog, false);
assert(crossHit && crossHit.id === 'crossleg' && crossHit.clip === 'rascgal_sit_10' && crossHit.name === 'Schneidersitz', 'Schneidersitz maps to RASCGAL Sitzen 10');
assert(api.requestedActivity('Setz dich in den Schneidersitz', catalog, false).clip === 'rascgal_sit_10', 'Schneidersitz command keeps replacement clip');
assert(api.requestedActivity('RASCGAL Sitzen 10', catalog, false).id === 'rascgal_sit_10', 'RASCGAL Sitzen 10 remains its own activity');
assert(api.galleryCommand('Schneidersitz', gallery, allMoves, catalog, false).value === 'crossleg', 'voice command selects Schneidersitz');
var dCross = new api.Director();
dCross.request('Schneidersitz', 1, catalog, false);
assert(dCross.frame(2, 'idle', [0, 0, 0], false).clip === 'rascgal_sit_10', 'director plays replacement clip for Schneidersitz');
var dPlay = new api.Director();
dPlay.play(allMoves.find(function (m) { return m.id === 'crossleg'; }), 1);
assert(dPlay.frame(2, 'idle', [0, 0, 0], false).clip === 'rascgal_sit_10', 'manual play uses mapped clip');
assert(api.requestedActivity('Yoga', catalog, false).clip === 'yoga_flow', 'other clips unchanged');
// Scene/VFX metadata travels with voice requests and the director action for playlist/schedule reuse.
var showerHit = api.requestedActivity('Nimm eine Dusche', catalog, false);
assert(showerHit && showerHit.id === 'bad_shower' && showerHit.clip === 'ds_getready_02' && showerHit.scene === 'bathroom' && showerHit.effect === 'run', 'shower voice metadata');
assert(api.requestedActivity('Duschen', catalog, false).effect === 'run', 'shower alternative metadata');
assert(api.galleryCommand('Nimm eine Dusche', gallery, allMoves, catalog, false).value === 'bad_shower', 'shower voice command');
assert(api.galleryCommand('Rasier dich', gallery, allMoves, catalog, false).value === 'bad_shave', 'shave voice command');
assert(api.galleryCommand('Zeig Kettlebell Training', gallery, allMoves, catalog, false).value === 'fitness_kettlebell', 'workout voice command');
assert(api.requestedActivity('Was ist Duschen?', catalog, false) === null, 'shower question does not activate');
var dScene = new api.Director();
dScene.request('Zeig Kettlebell Training', 1, catalog, false);
var sceneFrame = dScene.frame(2, 'idle', [0, 0, 0], false);
assert(sceneFrame.clip === 'rascgal_workout_01' && dScene.action.scene === 'fitness' && dScene.action.effect === 'workout', 'director carries workout scene/effect');
var dShave = new api.Director();
dShave.request('Rasier dich', 1, catalog, false);
assert(dShave.frame(2, 'idle', [0, 0, 0], false).clip === 'think' && dShave.action.scene === 'bathroom' && dShave.action.effect === 'shave', 'director maps default shave clip + effect');
var dPlayScene = new api.Director();
dPlayScene.play(allMoves.find(function (m) { return m.id === 'bad_shower'; }), 1);
assert(dPlayScene.frame(2, 'idle', [0, 0, 0], false).clip === 'ds_getready_02' && dPlayScene.action.effect === 'run', 'manual play carries effect');

// Manual play starts immediately even while assistant is thinking/speaking and can be stopped for room changes.
var dManual = new api.Director();
dManual.play({ id: 'fitness_squats', clip: 'eliza_squats', duration: 2, scene: 'fitness', effect: 'workout' }, 10);
assert(dManual.frame(10.1, 'thinking', [0, 0, 0], false).clip === 'eliza_squats', 'manual play immediate during thinking');
assert(dManual.frame(10.2, 'speaking', [4, 0, 0], false).clip === 'eliza_squats', 'manual play immediate during speaking');
assert(dManual.action && dManual.action.effect === 'workout', 'manual play carries scene effect');
dManual.stop();
dManual.frame(10.3, 'idle', [0, 0, 0], false);
assert(dManual.frame(11.0, 'idle', [0, 0, 0], false).clip !== 'eliza_squats', 'stop clears manual activity');
if (typeof print === 'function') print('Jannik director checks passed');
