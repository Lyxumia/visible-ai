async () => {
const loader=new THREE.GLTFLoader()
const lib=await loader.loadAsync('animations_library.glb')
const cv=document.body.appendChild(document.createElement('canvas'))
cv.style.cssText='width:100vw;height:100vh'
let time=10;performance.now=()=>time*1000
Avatar3DClient.prototype._loadAnims=()=>{}
const c=new Avatar3DClient(cv,{})
const name=__MATEO_APARTMENT_LAYOUT.walk.normal.clip
c.rawBaseMap[name]=lib.animations.find(a=>a.name===name)
c.rawBaseMap.stand=(await loader.loadAsync("animations.glb")).animations.find(a=>a.name==="stand")
if(!c.rawBaseMap.stand)throw Error("Standclip fehlt")
c._install(await loader.loadAsync('johnny_schwarz_alltag.glb'),'johnny_schwarz','alltag',false)
c.setScene('living');c.setApartmentMode(true);c._groundPose()
const start=c.root.position
const dest=__MATEO_APARTMENT_LAYOUT.rooms.kitchen.offset
const plan=__MATEO_NAV.planRoute(start.x,start.z,dest.x,dest.z)
if (!plan) throw Error('Route fehlt')
c.apartmentStartWalk('primary',{route:plan.route,toRoom:'kitchen',scene:'kitchen',standUpS:0,onArrive:()=>c.setScene('kitchen')})
const sheet=document.createElement('canvas');sheet.width=900;const h=Math.round(150*innerHeight/innerWidth);sheet.height=h*5;const ctx=sheet.getContext('2d')
let after=0,last=0,frame=0; const jumps=[]
for(let i=0;i<540&&after<96;i++){
 if(!c.walkState.active)after++
 time+=1/24;c._play(after?'stand':name,time,1/24,false);c.mixer.update(1/24);c._groundPose()
 if(last&&last.distanceTo(c.camera.position)>.4)jumps.push([i,last.distanceTo(c.camera.position)])
 last=c.camera.position.clone()
 if(Math.hypot(c._aptCamTarget.x-c.root.position.x,c._aptCamTarget.z-c.root.position.z)>2)throw Error("Kameraziel außerhalb des Körpers bei "+i)
 if(after?after%8===0:i%20===0){c.renderer.render(c.scene,c.camera);const n=frame++;ctx.drawImage(cv,(n%6)*150,Math.floor(n/6)*h,150,h)}
}
if (c.walkState.active) throw Error('Ziel nicht erreicht')
return {jumps, image:sheet.toDataURL('image/jpeg',.92).split(',')[1]}
}