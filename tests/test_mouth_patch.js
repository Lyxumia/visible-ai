const fs = require('fs'), vm = require('vm'), assert = require('assert');
const calls=[];
const ctx={setTransform(){},save(){},restore(){},translate(){},rotate(){},scale(){},drawImage(img){calls.push({id:img.id, alpha:this.globalAlpha})},globalAlpha:1};
const canvas={width:1024,height:1024,getContext(){return ctx}};
const w={performance:{now:()=>0}};
vm.runInNewContext(fs.readFileSync('web/rig.js','utf8'),{window:w,console,Math,Date,Promise});
const rig=new w.AvatarRig(canvas,{});
rig.base={id:'base'}; rig.loaded=true;
rig.sprites={A:{img:{id:'A'},x:0,y:0,w:1,h:1},O:{img:{id:'O'},x:0,y:0,w:1,h:1},M:{img:{id:'M'},x:0,y:0,w:1,h:1}};
let time=0; rig.setClock(()=>time);
function draw(t){ time=t; calls.length=0; rig.drawFrame(0,0.016,false); return calls.filter(x=>['A','O','M'].includes(x.id)); }
function layers(){ return rig.layers.map(l=>({name:l.name,alpha:l.alpha})); }
rig.setTimeline({duration:.3,visemes:[{v:'A',t0:0,t1:.1},{v:'O',t0:.1,t1:.2},{v:'M',t0:.2,t1:.25}]},0,.3,()=>time);
// Phrase onset fades in from the resting base face using exactly one mouth sprite.
let v=draw(0); assert.equal(v.length,1,'onset: one sprite'); assert.equal(v[0].id,'A'); assert(v[0].alpha>0 && v[0].alpha<1,'onset alpha fades in');
v=draw(.06); assert.equal(v.length,1); assert.equal(v[0].id,'A'); assert.equal(v[0].alpha,1);
// Open-to-open change: previous OPEN shape stays opaque underneath while the next OPEN shape blends briefly.
v=draw(.08); let L=layers(); assert.equal(L.length,2); assert.equal(L[0].name,'A'); assert.equal(L[0].alpha,1); assert.equal(L[1].name,'O'); assert(L[1].alpha>0 && L[1].alpha<1,'open blend in progress');
v=draw(.14); L=layers(); assert.equal(L.length,1); assert.equal(L[0].name,'O'); assert.equal(L[0].alpha,1,'open blend finished within ~44 ms');
// Closed M never double-exposes: discrete single opaque sprite (no ghost teeth against lips).
v=draw(.18); assert.equal(v.length,1); assert.equal(v[0].id,'M'); assert.equal(v[0].alpha,1);
// Phrase end fades out softly into the base face with the same single sprite.
v=draw(.27); assert.equal(v.length,1); assert.equal(v[0].id,'M'); assert(v[0].alpha>0 && v[0].alpha<1,'end alpha fades out');
v=draw(.30); assert.equal(v.length,0,'silent after fade');
// Adjacent streaming timelines: no base-face flash; open shapes blend across the chunk boundary using the last
// viseme of the previous streaming part as the opaque base layer.
time=0; rig.clearTimelines();
rig.addTimeline({lead_ms:0,duration:.2,visemes:[{v:'A',t0:0,t1:.2}]},0,.2,()=>time);
rig.addTimeline({lead_ms:0,duration:.2,visemes:[{v:'O',t0:0,t1:.2}]},.2,.2,()=>time);
v=draw(.199); assert.equal(v.length,1); assert.equal(v[0].id,'A'); assert.equal(v[0].alpha,1);
v=draw(.201); L=layers(); assert.equal(L.length,2,'open blend across streaming boundary'); assert.equal(L[0].name,'A'); assert.equal(L[0].alpha,1); assert.equal(L[1].name,'O'); assert(L[1].alpha>0 && L[1].alpha<1,'no base-face fade gap at chunk seam');
v=draw(.24); L=layers(); assert.equal(L.length,1); assert.equal(L[0].name,'O'); assert.equal(L[0].alpha,1);
// Missing sprites must not throw or leak stale mouth patches.
rig.sprites={}; v=draw(.25); assert.equal(v.length,0);
console.log('Mund-Canvas: Einzelsprites, offene Kurzblends, geschlossene Plosive, weiche Wortränder, Streaming-Naht und fehlendes Sprite bestanden');
