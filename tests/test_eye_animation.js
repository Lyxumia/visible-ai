"use strict";
const assert=require('assert'); const vm=require('vm'); const fs=require('fs');
const random=Math.random; let fakeTime=0;
const calls=[]; const ctx={globalAlpha:1,setTransform(){},save(){},restore(){},translate(){},rotate(){},scale(){},drawImage(img){calls.push({id:img.id,alpha:this.globalAlpha});}};
const win={performance:{now:()=>fakeTime*1000},document:{hidden:false},requestAnimationFrame(){return 1;}};
vm.runInNewContext(fs.readFileSync(process.argv[2],'utf8'),{window:win,Math,Date,Promise,Image:function(){}});
const rig=new win.AvatarRig({width:1024,height:1024,getContext:()=>ctx});
rig.base={id:'base'}; rig.loaded=true;
const spr=id=>({img:{id},x:0,y:0,w:1,h:1});
rig.sprites={blink:spr('blink'),blink_30:spr('blink_30'),blink_55:spr('blink_55'),blink_80:spr('blink_80'),gaze_left:spr('left'),gaze_right:spr('right')};
rig.gaze.dir=0; rig.gaze.nextAt=0; rig.gaze.lastBlink=null; rig.gaze.awayUntil=0; rig.gaze.returnAt=0; rig.gaze.lastSide=0;
rig.blink.start=1; rig.blink.dur=.2; rig.blink.secondAt=0; rig.blink.nextAt=100; rig.brow.nextAt=100;rig.att.nextAt=100; rig.thinkGlance=false;
Math.random=()=>0; // gezielter Blick nach links, ruhige Timings
function frame(t){fakeTime=t;calls.length=0;rig.drawFrame(t,.016,true);return calls.slice();}
function assertOpaqueBlink(calls){calls.filter(x=>x.id.indexOf('blink')===0).forEach(x=>assert.equal(x.alpha,1,'Lidstufe '+x.id+' muss deckend sein'));}
let f=frame(1.02); assert.equal(rig.gaze.dir,0,'offenes Auge darf nicht wechseln'); assert(f.some(x=>x.id==='blink_30'),'frühe Lidstufe'); assertOpaqueBlink(f);
f=frame(1.04); assert.equal(rig.gaze.dir,0,'offenes Auge darf nicht wechseln'); assert(f.some(x=>x.id==='blink_80'),'späte Lidstufe'); assertOpaqueBlink(f);
f=frame(1.06); assert.equal(rig.gaze.dir,-1,'Wechsel bei geschlossenem Auge'); assert.equal(f.find(x=>x.id==='left').alpha,1,'Blicksprite muss deckend sein'); assert.equal(f.find(x=>x.id==='blink').alpha,1,'Wechsel muss vollständig verdeckt sein'); assertOpaqueBlink(f);
rig.gaze.nextAt=0; Math.random=()=>.99; f=frame(1.08); assert.equal(rig.gaze.dir,-1,'nur ein Wechsel pro Blink'); assertOpaqueBlink(f);
f=frame(1.25); assert(!f.some(x=>x.id.indexOf('blink')===0),'Lid offen nach Blink'); assert.equal(f.find(x=>x.id==='left').alpha,1,'keine Doppeliris durch Teiltransparenz');
// Fallback ohne Stufen: Wechsel nur bei vollständigem Schluss (alpha 1)
rig.sprites={blink:spr('blink'),gaze_left:spr('left'),gaze_right:spr('right')}; rig.gaze.dir=0;rig.gaze.nextAt=0;rig.gaze.lastBlink=null;rig.gaze.lastSide=0;rig.blink.start=2;rig.blink.dur=.2;rig.blink.secondAt=0;Math.random=()=>0;
f=frame(2.04); assert.equal(rig.gaze.dir,0,'ohne volle Deckung kein Wechsel'); f=frame(2.06); assert.equal(rig.gaze.dir,-1,'Wechsel bei vollem Schluss');
rig.sprites={blink:spr('blink'),gaze_left:spr('left'),gaze_right:spr('right')}; rig.gaze.dir=0;rig.gaze.nextAt=0;rig.gaze.lastBlink=null;rig.blink.start=2.5;rig.blink.dur=.2;rig.blink.secondAt=0;delete rig.sprites.blink;Math.random=()=>0;frame(2.56);assert.equal(rig.gaze.dir,0,'ohne Blinksprite kein Wechsel');
// Kein abruptes Blickwechseln bei Phasen-/Wake-Wechsel
rig.sprites={blink:spr('blink'),blink_30:spr('blink_30'),blink_55:spr('blink_55'),blink_80:spr('blink_80'),gaze_left:spr('left'),gaze_right:spr('right')};
rig.gaze.dir=-1;rig.gaze.nextAt=99;fakeTime=3;rig.setActivity('speaking');assert.equal(rig.gaze.dir,-1,'Phasenwechsel nicht abrupt');rig.wakeReaction();assert.equal(rig.gaze.dir,-1,'Wake-Reaktion nicht abrupt');
// Semantische Blickführung: idle lange Fixation, sprechen/zuhören Kontakt, denken einmal kurz abgewandt
function resetGaze(){rig.gaze={start:-10,dir:0,nextAt:0,lastBlink:null,awayUntil:0,returnAt:0,lastSide:0};rig.thinkGlance=false;rig.blink.nextAt=1e9;rig.activity='idle';}
Math.random=()=>0;
resetGaze(); rig._updateGazeOnBlink(10,'idle',0,rig.motion); assert.equal(rig.gaze.dir,-1); assert(rig.gaze.awayUntil-10>=2.6,'Idle-Fixation länger'); rig._updateGazeOnBlink(11,'idle',0,rig.motion); assert.equal(rig.gaze.dir,-1,'Fixation hält'); rig._updateGazeOnBlink(rig.gaze.awayUntil+0.1,'idle',0,rig.motion); assert.equal(rig.gaze.dir,0,'Rückkehr nach Fixation');
rig.gaze.dir=-1; rig._updateGazeOnBlink(20,'speaking',0,rig.motion); assert.equal(rig.gaze.dir,0,'Sprechen: Blickkontakt');
resetGaze(); rig._updateGazeOnBlink(30,'thinking',0,rig.motion); assert.equal(rig.gaze.dir,-1,'Denken: einmal kurz abgewandt'); const hold=rig.gaze.awayUntil-30; assert(hold>=1.35&&hold<=2.05,'Denk-Blick kurz'); rig._updateGazeOnBlink(30+hold+0.1,'thinking',0,rig.motion); assert.equal(rig.gaze.dir,0,'Denken: zurück zur Mitte'); rig._updateGazeOnBlink(35,'thinking',0,rig.motion); assert.equal(rig.gaze.dir,0,'kein Dauer-Wegschauen beim Denken');
resetGaze(); Math.random=()=>.5; rig._updateGazeOnBlink(40,'listening',0,rig.motion); assert.equal(rig.gaze.dir,0,'Zuhören meist direkter Kontakt'); Math.random=()=>0; resetGaze(); rig._updateGazeOnBlink(50,'listening',0,rig.motion); assert.equal(rig.gaze.dir,-1,'Zuhören seltene kurze Abweichung');
// Ruhigere Timer
Math.random=()=>.5; rig.resetTimers(100); assert(rig.blink.nextAt-100>=1.8,'erster Blink nicht hektisch'); assert(rig.gaze.nextAt-100>=4.5,'längere erste Fixation');
Math.random=random; console.log('OK: Lidstufen deckend, Blickwechsel verdeckt, ruhige Fixationen und semantische Blickführung');
