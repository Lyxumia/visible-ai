#!/usr/bin/env node
/* Deterministic eye-motion sampling for the client AvatarRig (no browser needed).
 *
 * Usage: node tools/measure_eye_behavior.js <web/rig.js> [seed]
 * Loads rig.js in a VM with a stubbed canvas, runs a 110 s script (idle/listening/thinking/
 * speaking/idle), and prints blink events, median blink gap/duration and gaze changes per phase.
 * Comparison against an older revision: git show <rev>:web/rig.js > /tmp/rig_old.js
 *   node tools/measure_eye_behavior.js /tmp/rig_old.js 123456789
 */
"use strict";
const fs=require('fs'), vm=require('vm');
const jsPath=process.argv[2];
let seed=parseInt(process.argv[3]||"123456789",10)>>>0;
function rnd(){ seed=(1664525*seed+1013904223)>>>0; return seed/4294967296; }
const noop=()=>{};
const ctx={globalAlpha:1,setTransform:noop,save:noop,restore:noop,translate:noop,rotate:noop,scale:noop,drawImage:noop};
let fakeTime=0;
const win={performance:{now:()=>fakeTime*1000},document:{hidden:false},requestAnimationFrame(){return 1;}};
vm.runInNewContext(fs.readFileSync(jsPath,'utf8'),{window:win,Math:Object.assign(Object.create(Math),{random:rnd}),Date,Promise,Image:function(){}});
const rig=new win.AvatarRig({width:1024,height:1024,getContext:()=>ctx});
rig.base={}; rig.loaded=true;
const spr={img:{}};
rig.sprites={blink:spr,blink_30:spr,blink_55:spr,blink_80:spr,gaze_left:spr,gaze_right:spr,brow_up:spr};
rig.resetTimers(0);
const phases=[['idle',0,30],['listening',30,50],['thinking',50,60],['speaking',60,80],['idle',80,110]];
let lastDir=rig.gaze.dir, lastBlinkStart=rig.blink.start, blinks=[], gazeChanges=[], phaseStats={};
for(const [act,a,b] of phases){
  rig.setActivity(act); fakeTime=a; // ensure timers consistent
  let blinks0=0,changes=0;
  for(let ti=Math.round(a*30); ti<Math.round(b*30); ti++){
    const t=ti/30; fakeTime=t;
    // advance via drawFrame simulate (dt ~1/30)
    rig.drawFrame(t,1/30,true);
    if(rig.blink.start!==lastBlinkStart){ blinks.push({t:+t.toFixed(2),dur:+rig.blink.dur.toFixed(3),phase:act}); blinks0++; lastBlinkStart=rig.blink.start; }
    if(rig.gaze.dir!==lastDir){ gazeChanges.push({t:+t.toFixed(2),dir:rig.gaze.dir,phase:act}); changes++; lastDir=rig.gaze.dir; }
  }
  phaseStats[act+(phaseStats[act]?2:'')] = {blinks:blinks0,gazeChanges:changes};
}
const allBlinks=blinks.map(b=>b.t); const gaps=[]; for(let i=1;i<allBlinks.length;i++) gaps.push(+(allBlinks[i]-allBlinks[i-1]).toFixed(2));
const durations=blinks.map(b=>b.dur);
const out={script:jsPath,seed:seed,phaseStats,totalBlinkEvents:blinks.length,blinkGapsMedian:gaps.sort((a,b)=>a-b)[Math.floor(gaps.length/2)],blinkDurMedian:durations.sort((a,b)=>a-b)[Math.floor(durations.length/2)],gazeChanges,blinks};
console.log(JSON.stringify(out,null,1));
