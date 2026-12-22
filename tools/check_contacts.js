async avatar=>{
const T=THREE,loader=new T.GLTFLoader(),lib=await loader.loadAsync("animations_v70.glb")
Avatar3DClient.prototype._loadAnims=()=>{}
let cv=document.body.appendChild(document.createElement('canvas'));cv.style.cssText='width:480px;height:540px'
const c=new Avatar3DClient(cv,{}),names=['k70_laptop_desk','k70_mix_idle','k70_mix_talk','k70_cook_idle','k70_cook_talk','k70_cook_idle_left','k70_cook_talk_left','k70_cook_idle_right','k70_cook_talk_right']
await c._loadPropManifest()
for(const a of lib.animations)if(names.includes(a.name))c.rawBaseMap[a.name]=a
c._install(await loader.loadAsync(avatar+'_alltag.glb'),avatar,'alltag',false)
const sheet=document.createElement('canvas');sheet.width=1000;sheet.height=2025;const ctx=sheet.getContext('2d'),log=[],stir=[]
for(let j=0;j<names.length;j++){
 const name=names[j],scene=j===0?'study':'kitchen'
 c.setScene(scene);c.mixer.stopAllAction();c.currentClip=name;c.action=c.mixer.clipAction(c.clipMap[name]).play()
 for(let i=0;i<50;i++){
 c.mixer.setTime(c.clipMap[name].duration*i/50);c._groundPose();c._updateActorProp('primary',name,name,{dt:.06,now:i*.06})
 if(!j){
   const mesh=c.bodyMesh, v=new T.Vector3(), low=[Infinity,Infinity]
   mesh.skeleton.update()
   for(let id=0;id<mesh.geometry.attributes.position.count;id++){
     mesh.boneTransform(id,v);v.applyMatrix4(mesh.matrixWorld)
     if(Math.abs(v.x)>.145||v.z<-.357||v.z>-.282||v.y<.72)continue
     const side=v.x<0?0:1
     low[side]=Math.min(low[side],v.y-.789)
   }
   log.push(...low)
 }else{
   const item=c._propDebug.primary.items.find(x=>x.phase==='stir')
   if(!item||item.contactError==null)throw Error(name)
   stir.push(item.contactError)
 }
 const head=c.bones.b__Head__.getWorldPosition(new T.Vector3())
 if(i%10===4){
 const cam=new T.PerspectiveCamera(36,480/540,.02,30),focus=head.clone();if(!j)focus.set(0,.82,-.28);else focus.y-=.32
 cam.position.copy(focus).add(j===0?new T.Vector3(-.21,.56,.07):j>=3?new T.Vector3(.1,.45,2.4):new T.Vector3(1,.38,1.35).applyAxisAngle(new T.Vector3(0,1,0),c.root.rotation.y));cam.lookAt(focus);c.renderer.render(c.scene,cam)
 ctx.drawImage(cv,Math.floor(i/10)*200,j*225,200,225)
 }
 }
}
const mm=x=>Math.round(x*10000)/10
return {image:sheet.toDataURL('image/jpeg',.92).split(',')[1],
 contacts:{minKeyGapMM:mm(Math.min(...log)),maxKeyGapMM:mm(Math.max(...log)),maxStirErrorMM:mm(Math.max(...stir))}}
}
