"use strict";
const assert=require('assert'); const vm=require('vm'); const fs=require('fs');
const random=Math.random; let fakeTime=0;
const calls=[]; const ctx={globalAlpha:1,setTransform(){},save(){},restore(){},translate(){},rotate(){},scale(){},drawImage(img){calls.push({id:img.id,alpha:this.globalAlpha});}};
const win={performance:{now:()=>fakeTime*1000},document:{hidden:false},requestAnimationFrame(){return 1;}};
vm.runInNewContext(fs.readFileSync(process.argv[2],'utf8'),{window:win,Math,Date,Promise,Image:function(){}});
const rig=new win.AvatarRig({width:1024,height:1024,getContext:()=>ctx});
rig.base={id:'base'}; rig.loaded=true; rig.sprites={blink:{img:{id:'blink'},x:0,y:0,w:1,h:1},gaze_left:{img:{id:'left'},x:0,y:0,w:1,h:1},gaze_right:{img:{id:'right'},x:0,y:0,w:1,h:1}};
rig.gaze.dir=0; rig.gaze.nextAt=0; rig.blink.start=1; rig.blink.dur=.2; rig.blink.secondAt=0; rig.blink.nextAt=100; rig.brow.nextAt=100;rig.att.nextAt=100;
Math.random=()=>0; // gezielter Blick nach links
function frame(t){fakeTime=t;calls.length=0;rig.drawFrame(t,.016,true);return calls.slice();}
let f=frame(1.04); assert.equal(rig.gaze.dir,0,'offenes Auge darf nicht wechseln');
f=frame(1.08); assert.equal(rig.gaze.dir,-1,'Wechsel bei geschlossenem Auge');
assert.equal(f.find(x=>x.id==='left').alpha,1,'Blicksprite muss deckend sein');
assert.equal(f.find(x=>x.id==='blink').alpha,1,'Wechsel muss vollständig verdeckt sein');
const mo={...rig.mo};rig.gaze.nextAt=0; Math.random=()=>.99;f=frame(1.10);assert.equal(rig.gaze.dir,-1,'nur ein Wechsel pro Blink');
f=frame(1.3);assert.equal(f.find(x=>x.id==='left').alpha,1,'keine Doppeliris durch Teiltransparenz');
rig.gaze.dir=0;rig.gaze.nextAt=0;rig.gaze.lastBlink=null;rig.blink.start=2;rig.blink.dur=.2;delete rig.sprites.blink;Math.random=()=>0;frame(2.08);assert.equal(rig.gaze.dir,0,'ohne Blinksprite kein Wechsel');
rig.gaze.dir=-1;rig.gaze.nextAt=99;fakeTime=3;rig.setActivity('speaking');assert.equal(rig.gaze.dir,-1,'Phasenwechsel nicht abrupt');rig.wakeReaction();assert.equal(rig.gaze.dir,-1,'Wake-Reaktion nicht abrupt');
Math.random=random; console.log('OK: Blink-Wechsel, deckender Blick, fehlendes Sprite, Phasen- und Wake-Wechsel');
