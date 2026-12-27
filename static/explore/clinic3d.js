/* Explore GAMSA (/explore): the clinic as a small 3D model (three.js r160, MIT licence: ./three/three-lib.min.js holds just the parts used here, made by explore/make_three.mjs).
   Cap the capsule guide, a spot for every group of pages, wall boards and things to tap, all from this build's own
   data (/explore/site.js, written by explore.py). The page (explore.js) owns the words, the panel and the buttons;
   this file only draws the model, moves the camera and the guide, and keeps the buttons over their rooms.
   Nothing here is sent anywhere. */
import * as THREE from './three/three-lib.min.js';
import {OrbitControls,RoundedBoxGeometry,RoomEnvironment,mergeGeometries} from './three/three-lib.min.js';

/* floor plan, same as the drawing: x 0..12, y 0..10, corridor y 4.3..5.7, entrance on the right (x 12) */
const RM=[{x0:8,x1:12,y0:5.7,y1:10,cx:10,f:1},{x0:3,x1:6.5,y0:0,y1:4.3,cx:4.75,f:0},{x0:6.5,x1:9.5,y0:0,y1:4.3,cx:8,f:0},{x0:9.5,x1:12,y0:0,y1:4.3,cx:10.75,f:0},{x0:4,x1:8,y0:5.7,y1:10,cx:6,f:1},{x0:0,x1:4,y0:5.7,y1:10,cx:2,f:1},{x0:0,x1:3,y0:0,y1:4.3,cx:1.5,f:0}];
/* where each room's button sits (plan x, plan y, height); back-row buttons are staggered */
const ANCHOR=[[10.2,9.7,1.2],[4.75,.05,2.62],[8,3.0,1.05],[10.75,.05,2.62],[6,9.4,.9],[2,9.4,.9],[1.5,3.0,1.05]];
const F=.15,FT=.16,AZ=.56,POL=.93;
const V=(x,y,h=0)=>new THREE.Vector3(x-6,h,y-5);
const inRoomP=(x,y)=>RM.findIndex(r=>x>r.x0&&x<r.x1&&y>r.y0&&y<r.y1);

/* palette: warm cream, light wood, muted brand tones */
const WALL='#F4EDE1',WCAP='#DCCDB5',RAIL='#DDBB90',BASE='#E4D8C6',CORR='#F7F2E8',WOOD='#D8B285',WOODD='#B98C60',WOODL='#E6CCA6',
  WHITE='#FBF9F4',DARK='#34444D',SCREEN='#CDEBF4',STEEL='#A3B5BF',CARD='#D8B07A',CARD2='#E4C291',POT='#CF8E68',POTD='#B9774F',
  LEAF='#78AD66',LEAF2='#8FC07A',LEAF3='#6A9E5A',GRASS='#9CC47C',SOIL='#B88F69',SOIL2='#A47E5C',ROCK='#8E7259',GLASS='#BFDDE8';
const tc=new THREE.Color(),tc2=new THREE.Color();
const mix=(a,b,t)=>'#'+tc.set(a).lerp(tc2.set(b),t).getHexString();
function rng(a){return()=>{a|=0;a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}
const rnd=rng(11);

/* the same rounded box size comes up again and again: build each size once and copy it after that (quicker start, above all on phones) */
const RB=new Map();
function rbox(w,h,d,r,seg){r=Math.min(r,w/2-.002,h/2-.002,d/2-.002);if(r<=.004)return new THREE.BoxGeometry(w,h,d);
  const k=w+','+h+','+d+','+r+','+seg;let g=RB.get(k);if(!g)RB.set(k,g=new RoundedBoxGeometry(w,h,d,seg,r));return new THREE.BufferGeometry().copy(g)}

/* a "kit" gathers many small parts and merges them into one mesh per material (vertex colours) */
class Kit{
  constructor(){this.p={}}
  put(g,color,m='matte'){
    if(g.index)g=g.toNonIndexed();
    if(g.attributes.uv)g.deleteAttribute('uv');
    const n=g.attributes.position.count,a=new Float32Array(n*3);tc.set(color);
    for(let i=0;i<n;i++){a[i*3]=tc.r;a[i*3+1]=tc.g;a[i*3+2]=tc.b}
    g.setAttribute('color',new THREE.BufferAttribute(a,3));
    (this.p[m]||(this.p[m]=[])).push(g);return g}
  place(g,x,y,z,o){if(o.rx)g.rotateX(o.rx);if(o.rz)g.rotateZ(o.rz);if(o.ry)g.rotateY(o.ry);g.translate(x-6,z,y-5);return g}
  box(x,y,w,d,z0,z1,color,o={}){const h=z1-z0,r=o.r??Math.min(.05,w*.2,d*.2,h*.25);
    return this.put(this.place(rbox(w,h,d,r,o.seg||1),x+w/2,y+d/2,(z0+z1)/2,o),color,o.m)}
  cyl(x,y,r,z0,z1,color,o={}){const g=new THREE.CylinderGeometry(o.rt??r,r,z1-z0,o.s||24,1);if(o.sc)g.scale(o.sc[0],1,o.sc[1]);
    return this.put(this.place(g,x,y,(z0+z1)/2,o),color,o.m)}
  ball(x,y,z,r,color,o={}){const g=new THREE.SphereGeometry(r,o.s||18,o.s?Math.ceil(o.s*.7):12);if(o.sc)g.scale(o.sc[0],o.sc[1],o.sc[2]);
    return this.put(this.place(g,x,y,z,o),color,o.m)}
  mesh(M,cast=true){const g=new THREE.Group();
    for(const k in this.p){const m=new THREE.Mesh(mergeGeometries(this.p[k]),M[k]);m.castShadow=cast&&k!=='glass';m.receiveShadow=true;g.add(m)}
    this.p={};return g}
}

/* canvas texture for the GAMSA sign */
function textTex(){
  const c=document.createElement('canvas');c.width=512;c.height=192;const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;t.anisotropy=4;
  const draw=()=>{const x=c.getContext('2d');x.fillStyle='#FFFFFF';x.fillRect(0,0,512,192);x.fillStyle='#0B5D7A';
    x.font='800 118px "Plus Jakarta Sans", Arial, sans-serif';x.textAlign='center';x.textBaseline='middle';x.fillText('GAMSA',256,102);t.needsUpdate=true};
  draw();if(document.fonts)document.fonts.load('800 118px "Plus Jakarta Sans"').then(draw).catch(()=>{});
  return t}
function shadowTex(){
  const c=document.createElement('canvas');c.width=c.height=128;const x=c.getContext('2d');
  const g=x.createRadialGradient(64,64,4,64,64,64);g.addColorStop(0,'rgba(34,49,58,.55)');g.addColorStop(.55,'rgba(34,49,58,.22)');g.addColorStop(1,'rgba(34,49,58,0)');
  x.fillStyle=g;x.fillRect(0,0,128,128);const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;return t}

/* floor textures: near-white patterns, tinted by each room's colour */
function floorTex(kind){
  const c=document.createElement('canvas');c.width=c.height=512;const x=c.getContext('2d'),r=rng(kind==='wood'?5:9);
  x.fillStyle='#fff';x.fillRect(0,0,512,512);
  if(kind==='wood'){for(let row=0;row<8;row++){let px=-r()*200;while(px<512){const L=170+r()*190,v=232+r()*20|0;
        x.fillStyle=`rgb(${v},${v-3},${v-8})`;x.fillRect(px,row*64,L,64);
        x.strokeStyle='rgba(150,115,80,.10)';x.lineWidth=1;for(let g=0;g<3;g++){const gy=row*64+8+r()*48;x.beginPath();x.moveTo(px+6,gy);x.bezierCurveTo(px+L*.3,gy+r()*6-3,px+L*.7,gy+r()*6-3,px+L-6,gy);x.stroke()}
        x.fillStyle='rgba(120,88,58,.30)';x.fillRect(px,row*64,2,64);px+=L}
      x.fillStyle='rgba(120,88,58,.28)';x.fillRect(0,row*64,512,2)}}
  else{const n=kind==='big'?2:4,sz=512/n;for(let i=0;i<n;i++)for(let j=0;j<n;j++){const v=240+r()*12|0;x.fillStyle=`rgb(${v},${v},${v-2})`;x.fillRect(i*sz,j*sz,sz,sz)}
    x.fillStyle='rgba(105,98,90,.26)';for(let i=0;i<=n;i++){x.fillRect(i*sz-1.5,0,3,512);x.fillRect(0,i*sz-1.5,512,3)}}
  const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;t.wrapS=t.wrapT=THREE.RepeatWrapping;t.anisotropy=8;return t}
function glowTex(star){const c=document.createElement('canvas');c.width=c.height=128;const x=c.getContext('2d');
  if(star){x.translate(64,64);const g=x.createRadialGradient(0,0,0,0,0,64);g.addColorStop(0,'rgba(255,255,255,1)');g.addColorStop(.25,'rgba(255,240,200,.8)');g.addColorStop(1,'rgba(255,220,150,0)');
    x.fillStyle=g;for(let k=0;k<2;k++){x.beginPath();x.ellipse(0,0,62,7,k*Math.PI/2,0,Math.PI*2);x.fill()}x.beginPath();x.arc(0,0,16,0,Math.PI*2);x.fill()}
  else{const g=x.createRadialGradient(64,64,0,64,64,64);g.addColorStop(0,'rgba(255,255,255,1)');g.addColorStop(.35,'rgba(255,255,255,.45)');g.addColorStop(1,'rgba(255,255,255,0)');x.fillStyle=g;x.fillRect(0,0,128,128)}
  const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;return t}
function softRect(){const c=document.createElement('canvas');c.width=c.height=128;const x=c.getContext('2d');
  for(let k=0;k<16;k++){x.fillStyle='rgba(255,255,255,.07)';const m=k*3;x.beginPath();x.roundRect(m,m,128-2*m,128-2*m,18);x.fill()}
  const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;return t}

/* hand the page back between building steps, so a tap or scroll never waits for the whole map (it takes over a second on an ordinary phone) */
const rest=()=>globalThis.scheduler&&scheduler.yield?scheduler.yield():new Promise(r=>setTimeout(r));

export async function init(GX,world,cv,gl){
  const renderer=new THREE.WebGLRenderer({canvas:cv,context:gl,antialias:true,alpha:true});
  renderer.setClearColor(0x000000,0);
  renderer.outputColorSpace=THREE.SRGBColorSpace;
  renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=.9;
  renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFSoftShadowMap;renderer.shadowMap.autoUpdate=false;
  const scene=new THREE.Scene();
  const pm=new THREE.PMREMGenerator(renderer);scene.environment=pm.fromScene(new RoomEnvironment(renderer),.04).texture;pm.dispose();
  await rest();if(GX.dead)return null;
  const camera=new THREE.PerspectiveCamera(26,1,.6,160);

  const std=o=>new THREE.MeshStandardMaterial(Object.assign({vertexColors:true,roughness:.86,metalness:0,envMapIntensity:.3},o));
  const M={matte:std({}),satin:std({roughness:.42,envMapIntensity:.8}),glass:std({roughness:.1,envMapIntensity:1.4,emissive:0x9CCFE0,emissiveIntensity:.22}),
    glow:std({roughness:.6,emissive:0xFFDE9A,emissiveIntensity:.6}),screen:std({roughness:.28,emissive:0x9AD6EA,emissiveIntensity:.5}),cloud:std({roughness:1,envMapIntensity:.9,emissive:0xFFFFFF,emissiveIntensity:.16})};

  /* lights: soft sky fill + one warm sun with soft shadows */
  scene.add(new THREE.HemisphereLight(0xE3EEFF,0xC9B28C,.7));
  const sun=new THREE.DirectionalLight(0xFFE0B5,3.0);sun.position.set(-6.5,13,9.5);sun.target.position.set(0,0,0);scene.add(sun,sun.target);
  sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);
  Object.assign(sun.shadow.camera,{left:-11.5,right:11.5,top:10,bottom:-10,near:4,far:36});sun.shadow.camera.updateProjectionMatrix();
  sun.shadow.bias=-.0005;sun.shadow.normalBias=.03;

  const SW=[];/* swaying foliage */
  function sway(grp,L,p){const g=L.mesh(M);g.children.forEach(m=>m.geometry.translate(-p.x,-p.y,-p.z));g.position.copy(p);g.userData.ph=rnd()*6.28;grp.add(g);SW.push(g);return g}
  function plant(K,grp,x,y,s=1){
    K.cyl(x,y,.16*s,F,F+.34*s,POT,{rt:.2*s});K.cyl(x,y,.215*s,F+.3*s,F+.37*s,POTD);K.cyl(x,y,.18*s,F+.3*s,F+.375*s,'#6E5643');
    const L=new Kit(),z=F+.37*s;L.ball(x,y,z+.34*s,.27*s,LEAF);L.ball(x-.15*s,y+.09*s,z+.2*s,.2*s,LEAF2);L.ball(x+.14*s,y-.07*s,z+.24*s,.21*s,LEAF3);L.ball(x+.04*s,y+.12*s,z+.5*s,.16*s,LEAF2);
    sway(grp,L,V(x,y,z))}
  function chair(K,x,y,w,d,col,face,leg=DARK){
    K.box(x,y,w,d,F+.36,F+.46,col,{r:.04});
    for(const[a,b]of[[x+.04,y+.04],[x+w-.08,y+.04],[x+.04,y+d-.08],[x+w-.08,y+d-.08]])K.box(a,b,.04,.04,F,F+.37,leg,{r:.01});
    if(face==='x+')K.box(x,y,.08,d,F+.42,F+.95,col,{r:.035});
    else if(face==='y-')K.box(x,y+d-.08,w,.08,F+.42,F+.95,col,{r:.035});
    else K.box(x,y,w,.08,F+.42,F+.95,col,{r:.035})}
  function shelfUnit(K,x,y,w,d,h,col,levels){
    K.box(x,y,.06,d,F,F+h,col,{r:.015});K.box(x+w-.06,y,.06,d,F,F+h,col,{r:.015});K.box(x,y,w,.04,F,F+h,col,{r:.01});
    K.box(x,y,w,d,F+h-.05,F+h,col,{r:.015});K.box(x,y,w,d,F,F+.08,col,{r:.015});
    for(const z of levels)K.box(x+.05,y,w-.1,d,F+z,F+z+.04,col,{r:.01})}

  await rest();if(GX.dead)return null;
  /* ---------- island ---------- */
  const S=new Kit();
  S.put(rbox(15.8,.5,13.8,.34,3).translate(0,-.25,0),GRASS);
  S.put(rbox(15.3,1.2,13.3,.42,2).translate(0,-.92,0),SOIL);
  S.put(rbox(14.2,1,12.2,.45,2).translate(0,-1.85,0),SOIL2);
  S.put(rbox(12,.9,10,.42,2).translate(0,-2.65,0),ROCK);
  const under=new THREE.Mesh(new THREE.PlaneGeometry(18,16),new THREE.MeshBasicMaterial({map:shadowTex(),transparent:true,depthWrite:false,opacity:.45}));
  under.rotation.x=-Math.PI/2;under.position.y=-3.55;scene.add(under);

  /* building base, corridor and runner */
  S.box(-.18,-.18,12.36,10.36,-.04,F-.02,BASE,{r:.05});
  S.box(.06,4.36,11.94,1.28,F-.03,FT-.012,CORR,{r:.02});
  {const t=floorTex('tile');t.repeat.set(11.94/1.4,1.28/1.4);const m=new THREE.Mesh(new THREE.PlaneGeometry(11.94,1.28),new THREE.MeshStandardMaterial({color:CORR,map:t,roughness:.8,envMapIntensity:.5}));
    m.rotation.x=-Math.PI/2;m.position.copy(V(6.03,5,FT-.006));m.receiveShadow=true;scene.add(m)}
  S.box(.3,4.86,11.86,.28,F-.01,FT+.006,mix('#0B5D7A',CORR,.38),{r:.03});

  /* tall back walls (x=0 and y=0) with a cap, low inner walls with a light wood rail */
  const WH=2.6;
  S.box(-.18,-.18,.18,10.36,0,WH,WALL,{r:.03});S.box(-.21,-.21,.24,10.42,WH,WH+.07,WCAP,{r:.02});
  S.box(0,-.18,12.18,.18,0,WH,WALL,{r:.03});S.box(.03,-.21,12.18,.24,WH+.002,WH+.072,WCAP,{r:.02});
  function spans(a,b,gaps){let iv=[[a,b]];for(const[g0,g1]of gaps)iv=iv.flatMap(([s,e])=>g1<=s||g0>=e?[[s,e]]:[[s,g0],[g1,e]].filter(([u,v])=>v-u>.01));return iv}
  function wallY(Y,a,b,h,gaps=[]){for(const[u,v]of spans(a,b,gaps)){S.box(u,Y-.06,v-u,.12,F-.03,F+h,WALL,{r:.02});S.box(u-.015,Y-.085,v-u+.03,.17,F+h,F+h+.05,RAIL,{r:.02})}}
  function wallX(X,a,b,h,gaps=[]){for(const[u,v]of spans(a,b,gaps)){S.box(X-.06,u,.12,v-u,F-.03,F+h,WALL,{r:.02});S.box(X-.085,u-.015,.17,v-u+.03,F+h+.004,F+h+.054,RAIL,{r:.02})}}
  const door=r=>[r.cx-.55,r.cx+.55];
  wallX(3,0,4.24,.55);wallX(6.5,0,4.24,.55);wallX(9.5,0,4.24,.55);wallX(4,5.76,10,.55);wallX(8,5.76,10,.55);
  wallY(4.3,0,12.06,.55,RM.filter(r=>!r.f).map(door));
  wallY(5.7,0,12.06,.55,RM.filter(r=>r.f).map(door));
  wallY(10,0,12.06,.35);wallX(12,0,10.06,.35,[[4.24,5.76]]);
  S.box(0,0,12,.025,F-.02,.86,'#EDE3D3',{r:.008});S.box(0,0,12,.05,.84,.9,WCAP,{r:.015});
  S.box(0,0,.025,10,F-.02,.86,'#EDE3D3',{r:.008});S.box(0,0,.05,10,.844,.904,WCAP,{r:.015});
  /* windows on the left wall */
  for(const[y0,y1]of[[.7,1.7],[2.2,3.2],[6.4,7.4],[8.4,9.4]]){
    S.box(0,y0,.035,y1-y0,1.08,1.98,GLASS,{m:'glass',r:.005});
    S.box(0,y0-.07,.08,.07,1.0,2.06,WHITE,{r:.015});S.box(0,y1,.08,.07,1.0,2.06,WHITE,{r:.015});
    S.box(0,y0-.07,.08,y1-y0+.14,1.98,2.06,WHITE,{r:.015});S.box(0,y0-.07,.08,y1-y0+.14,1.0,1.08,WHITE,{r:.015});
    S.box(0,(y0+y1)/2-.02,.06,.04,1.06,2.0,WHITE,{r:.008});S.box(0,y0,.06,y1-y0,1.51,1.55,WHITE,{r:.008});
    S.box(0,y0-.12,.17,y1-y0+.24,.94,1.0,WOODL,{r:.015})}
  /* entrance: frame, open glass doors, mat, path */
  const FR=mix('#0B5D7A','#FFFFFF',.15);
  S.box(11.92,4.16,.16,.12,F,F+1.95,FR,{r:.02});S.box(11.92,5.72,.16,.12,F,F+1.95,FR,{r:.02});S.box(11.9,4.12,.2,1.76,F+1.86,F+2.04,FR,{r:.03});
  S.box(11.94,4.28,.06,.42,F+.02,F+1.84,GLASS,{m:'glass',r:.01});S.box(11.94,5.3,.06,.42,F+.02,F+1.84,GLASS,{m:'glass',r:.01});
  S.box(12.25,4.5,.55,1,-.02,.025,mix('#0B5D7A','#8A9AA3',.5),{r:.02});
  for(const[x,y,r]of[[13.0,5.0,.3],[13.55,4.82,.26]])S.cyl(x,y,r,-.03,.035,'#E9DEC9',{s:20});
  S.box(13.1,7.5,.42,1.3,.36,.42,WOOD,{r:.03});S.box(13.47,7.5,.08,1.3,.42,.8,WOOD,{r:.03});
  for(const y of[7.6,8.65])S.box(13.15,y,.36,.07,0,.37,DARK,{r:.01});
  S.cyl(13.25,6.3,.035,0,1.8,DARK,{s:10});S.cyl(13.25,6.3,.1,0,.06,DARK,{s:16});S.ball(13.25,6.3,1.88,.13,'#FFF1C9',{m:'glow'});

  /* trees, bushes, flowers */
  const G=new THREE.Group();scene.add(G);
  function roundTree(x,y,s){S.cyl(x,y,.09*s,0,1.1*s,'#8A6A4C',{rt:.07*s,s:10});const L=new Kit();
    L.ball(x,y,1.45*s,.62*s,LEAF);L.ball(x+.38*s,y+.2*s,1.2*s,.42*s,LEAF2);L.ball(x-.35*s,y-.1*s,1.25*s,.44*s,LEAF3);L.ball(x+.05*s,y+.1*s,1.85*s,.38*s,LEAF2);
    sway(G,L,V(x,y,1.0*s))}
  function pine(x,y,s){S.cyl(x,y,.08*s,0,.5*s,'#8A6A4C',{s:10});const L=new Kit();
    L.cyl(x,y,.62*s,.35*s,1.15*s,'#6E9F61',{rt:.0,s:20});L.cyl(x,y,.5*s,.85*s,1.6*s,'#7DAE6B',{rt:0,s:20});L.cyl(x,y,.36*s,1.3*s,2.0*s,'#8DBB79',{rt:0,s:20});
    sway(G,L,V(x,y,.4*s))}
  roundTree(-1.05,11.0,1.05);roundTree(13.15,10.95,.95);pine(13.15,-1.0,1.1);pine(-1.1,-1.05,1.2);pine(12.95,1.4,.8);roundTree(-1.1,4.6,.8);
  for(const[x,y,s]of[[2.1,11.0,1],[4.9,11.15,.8],[9.1,11.05,1],[13.25,9.2,.75],[13.3,3.2,.85],[7.0,11.25,.6]]){
    S.ball(x,y,.22*s,.36*s,LEAF,{sc:[1,.8,1]});S.ball(x+.3*s,y+.12*s,.17*s,.26*s,LEAF2,{sc:[1,.8,1]});S.ball(x-.28*s,y+.08*s,.16*s,.24*s,LEAF3,{sc:[1,.8,1]})}
  const FL=['#F29BB0','#F7D35C','#FFFFFF','#F4B183'];
  for(let k=0;k<46;k++){let x,y;do{x=-1.6+rnd()*15.2;y=-1.6+rnd()*13.2}while(x>-.5&&x<12.6&&y>-.5&&y<10.6||Math.abs(y-5)<.8&&x>12);
    S.cyl(x,y,.012,0,.16,'#6E9F61',{s:5});S.ball(x,y,.17,.055,FL[k%4],{s:8})}
  const GT=['#86B86E','#93C47A','#7AAE63','#A3CC86'];
  for(let k=0;k<170;k++){let x,y;do{x=-1.75+rnd()*15.5;y=-1.75+rnd()*13.5}while(x>-.4&&x<12.5&&y>-.4&&y<10.5||Math.abs(y-5)<.7&&x>12);
    for(let b=0;b<3;b++)S.cyl(x+(rnd()-.5)*.09,y+(rnd()-.5)*.09,.022,-.01,.07+rnd()*.07,GT[(k+b)%4],{rt:0,s:4,rz:(rnd()-.5)*.5,rx:(rnd()-.5)*.5})}

  /* furniture per room (plan coordinates; heights from the floor) */
  const sink=.004;
  const FURN=[
  (K,grp,acc)=>{/* front desk: desk near the front so the guide stays in view at the door */
    K.box(9.2,8.6,2.3,.6,F,F+.95,WHITE,{seg:2});K.box(9.15,8.55,2.4,.7,F+.95,F+1.02,WOODL,{r:.025});K.box(9.3,8.58,2.1,.03,F+.45,F+.63,acc,{r:.01});
    K.box(11.0,8.92,.1,.1,F+1.02,F+1.13,DARK,{r:.01});K.box(10.7,8.98,.7,.06,F+1.1,F+1.5,DARK,{r:.02});K.box(10.73,9.04,.64,.012,F+1.13,F+1.47,SCREEN,{m:'screen',r:0});
    K.box(10.85,8.72,.45,.14,F+1.02,F+1.045,'#DCE2E5',{r:.01});K.cyl(9.5,8.85,.07,F+1.02,F+1.12,POT,{s:12});K.ball(9.5,8.85,F+1.19,.1,LEAF,{s:12});
    K.box(9.85,8.75,.3,.22,F+1.02-sink,F+1.04,'#FFFFFF',{r:.005,ry:-.15});
    chair(K,10.75,9.3,.55,.55,mix(acc,DARK,.25),'y-');
    for(const y of[6.85,7.5,8.15])chair(K,8.12,y,.55,.55,acc,'x+');
    K.box(8.15,8.8,.5,.45,F,F+.45,WOOD,{r:.03});K.box(8.22,8.87,.3,.22,F+.45-sink,F+.47,'#E9806E',{r:.005});K.box(8.25,8.91,.27,.2,F+.47-sink,F+.49,'#F3D27A',{r:.005,ry:.2});
    K.box(8.27,6.07,.36,.36,F,F+.82,WHITE,{r:.05,seg:2});K.box(8.41,6.42,.08,.05,F+.58,F+.64,'#5E9FB8',{r:.01});
    K.cyl(8.45,6.25,.14,F+.82,F+1.18,GLASS,{m:'glass',s:20});K.cyl(8.45,6.25,.08,F+1.18,F+1.22,'#8EC3D6',{s:16});
    plant(K,grp,8.45,9.62,.8);plant(K,grp,11.55,6.25,.8)},
  (K,grp,acc)=>{/* pharmacy counter */
    shelfUnit(K,3.15,.04,3.2,.5,1.6,WHITE,[.52,1.04]);
    const PH=['#8EC3D6','#F0A58F','#A9CF95','#F3D27A','#C9A3D6','#5E9FB8','#E9EEF1'];
    /* (the shelves are filled with one box per medicine on the site: see 'things from the site' below) */
    K.box(3.45,2.35,2.6,.6,F,F+.95,WHITE,{seg:2});K.box(3.4,2.3,2.7,.7,F+.95,F+1.02,WOODL,{r:.025});K.box(3.55,2.94,2.4,.03,F+.42,F+.6,acc,{r:.01});
    K.box(3.75,2.4,.5,.05,F+1.08,F+1.38,DARK,{r:.02});K.box(3.95,2.42,.1,.1,F+1.02,F+1.1,DARK,{r:.01});
    K.box(4.5,2.45,.42,.3,F+1.02,F+1.12,WOOD,{r:.02});K.box(4.55,2.5,.14,.2,F+1.1,F+1.2,PH[0],{r:.01});K.box(4.72,2.5,.14,.2,F+1.1,F+1.18,PH[1],{r:.01});
    K.cyl(4.6,1.55,.18,F+.55,F+.62,acc,{s:20});K.cyl(4.6,1.55,.035,F,F+.56,DARK,{s:8});K.cyl(4.6,1.55,.16,F,F+.03,DARK,{s:16});
    plant(K,grp,6.12,3.9,.72)},
  (K,grp,acc)=>{/* stock room */
    for(const x0 of[6.66,8.08]){const w=1.24,d=.62;
      for(const[a,b]of[[x0,.08],[x0+w-.05,.08],[x0,.08+d-.05],[x0+w-.05,.08+d-.05]])K.box(a,b,.05,.05,F,F+1.6,STEEL,{r:.01});
      for(const z of[.1,.66,1.22])K.box(x0,.08,w,d,F+z,F+z+.04,mix(STEEL,'#FFFFFF',.35),{r:.01});
      for(const z of[.14,1.26]){let x=x0+.07;/* the middle shelf holds the shortage boxes */while(x<x0+w-.32){const bw=.27+rnd()*.11,bh=.2+rnd()*.13;
        K.box(x,.14,bw,.46,F+z-sink,F+z+bh,rnd()<.5?CARD:CARD2,{r:.015});K.box(x+bw/2-.03,.14,.06,.46,F+z+bh-.006,F+z+bh+.004,'#EFE2C8',{r:0});x+=bw+.05}}}
    K.box(6.8,2.3,.62,.55,F,F+.5,CARD,{r:.02});K.box(7.08,2.3,.06,.55,F+.494,F+.504,'#EFE2C8',{r:0});
    K.box(6.86,2.36,.5,.45,F+.5-sink,F+.86,CARD2,{r:.02});K.box(7.08,2.36,.06,.45,F+.854,F+.864,'#EFE2C8',{r:0});
    K.box(8.75,1.25,.55,.55,F,F+.45,CARD,{r:.02});
    K.box(8.45,2.9,.85,.55,F+.12,F+.18,acc,{r:.02});
    for(const[a,b]of[[8.52,2.97],[9.23,2.97],[8.52,3.38],[9.23,3.38]])K.ball(a,b,F+.06,.06,DARK,{s:10});
    K.box(9.22,2.92,.04,.04,F+.18,F+.9,DARK,{r:.01});K.box(9.22,3.39,.04,.04,F+.18,F+.9,DARK,{r:.01});K.box(9.2,2.9,.08,.55,F+.86,F+.92,DARK,{r:.02});
    K.box(8.55,2.97,.45,.42,F+.18-sink,F+.52,CARD2,{r:.02})},
  (K,grp,acc)=>{/* payments desk */
    K.box(10.0,1.35,1.65,.75,F+.8,F+.87,WOOD,{r:.025});K.box(10.05,1.4,.07,.65,F,F+.8,WOODD,{r:.015});K.box(11.53,1.4,.07,.65,F,F+.8,WOODD,{r:.015});
    K.box(10.12,1.98,1.41,.04,F+.3,F+.8,WOODD,{r:.01});
    K.box(10.6,1.82,.17,.26,F+.87-sink,F+.94,DARK,{r:.025});K.box(10.625,1.85,.12,.1,F+.935,F+.946,SCREEN,{m:'screen',r:0});
    K.box(11.05,1.55,.32,.24,F+.87-sink,F+.9,WHITE,{r:.01});
    chair(K,10.6,2.55,.55,.55,acc,'y-');chair(K,10.55,.62,.55,.55,mix(acc,DARK,.3),'y+');
    plant(K,grp,11.55,.5,.9)},
  (K,grp,acc,p)=>{/* family lounge */
    const SOFA=mix(p.col,'#FFFFFF',.32),SOFA2=mix(p.col,'#FFFFFF',.45);
    K.cyl(6.05,8.1,1,F-.005,F+.024,mix(p.col,'#FFFFFF',.72),{sc:[1.35,1.05],s:48});
    K.box(4.1,6.85,.85,2.3,F,F+.3,SOFA,{seg:2,r:.06});K.box(4.32,6.98,.6,1.02,F+.3,F+.46,SOFA2,{r:.07,seg:2});K.box(4.32,8.0,.6,1.02,F+.3,F+.46,SOFA2,{r:.07,seg:2});
    K.box(4.1,6.85,.24,2.3,F+.3,F+.86,SOFA,{r:.08,seg:2});K.box(4.1,6.85,.85,.2,F+.3,F+.64,SOFA,{r:.07,seg:2});K.box(4.1,8.95,.85,.2,F+.3,F+.64,SOFA,{r:.07,seg:2});
    K.box(4.33,7.15,.15,.46,F+.44,F+.8,'#F3D27A',{r:.06,ry:.1});K.box(4.33,8.5,.15,.42,F+.44,F+.78,'#A9CF95',{r:.06,ry:-.12});
    K.box(5.55,7.75,1.0,.62,F+.38,F+.44,WOOD,{r:.03});for(const[a,b]of[[5.6,7.8],[6.48,7.8],[5.6,8.29],[6.48,8.29]])K.box(a,b,.05,.05,F,F+.38,WOODD,{r:.01});
    K.cyl(5.82,8.02,.05,F+.44,F+.55,WHITE,{s:14});
    K.box(6.85,8.85,.18,.18,F,F+.18,'#E9806E',{r:.025});K.box(7.07,8.85,.18,.18,F,F+.18,'#F3D27A',{r:.025});K.box(6.95,8.86,.18,.18,F+.18-sink,F+.36,'#5E9FB8',{r:.025,ry:.3});
    K.box(7.2,9.15,.18,.18,F,F+.18,'#A9CF95',{r:.025,ry:.5});K.ball(6.7,9.35,F+.12,.12,'#F0A58F',{s:16});
    K.cyl(7.1,7.2,.26,F,F+.36,mix('#D5B64D','#FFFFFF',.25),{s:24});
    plant(K,grp,7.55,6.25,.85)},
  (K,grp,acc,p)=>{/* consulting room */
    K.box(.28,7.25,.92,2.15,F,F+.5,WHITE,{seg:2});K.box(.3,7.28,.88,2.08,F+.5,F+.66,mix(p.col,'#FFFFFF',.55),{r:.06,seg:2});
    K.box(.36,7.34,.76,.42,F+.66-sink,F+.77,WHITE,{r:.05});K.box(.5,7.85,.48,1.4,F+.655,F+.672,'#FFFFFF',{r:0});
    K.box(1.28,8.1,.36,.5,F,F+.24,WOOD,{r:.03});
    K.box(2.7,5.82,1.2,.62,F+.72,F+.78,WOOD,{r:.025});K.box(2.74,5.85,.06,.55,F,F+.72,WOODD,{r:.015});K.box(3.8,5.85,.06,.55,F,F+.72,WOODD,{r:.015});
    K.box(3.25,5.92,.1,.1,F+.78,F+.88,DARK,{r:.01});K.box(3.0,5.9,.6,.05,F+.86,F+1.2,DARK,{r:.02});K.box(3.03,5.95,.54,.012,F+.89,F+1.17,SCREEN,{m:'screen',r:0});
    K.box(3.1,6.1,.42,.14,F+.78,F+.8,'#DCE2E5',{r:.01});
    chair(K,3.05,6.65,.55,.55,acc,'y-');
    K.box(2.6,9.4,1.25,.5,F,F+.85,WHITE,{seg:2});K.box(2.85,9.38,.22,.03,F+.62,F+.65,DARK,{r:.005});K.box(3.38,9.38,.22,.03,F+.62,F+.65,DARK,{r:.005});
    K.cyl(3.45,9.65,.07,F+.85,F+1.0,GLASS,{m:'glass',s:16});K.box(2.78,9.5,.3,.18,F+.85-sink,F+.97,'#BFE3EF',{r:.015});
    plant(K,grp,1.75,9.55,.85)},
  (K,grp,acc,p)=>{/* reading corner */
    shelfUnit(K,.16,.04,2.7,.48,1.6,WOOD,[.52,1.04]);
    const BK=['#5D589D','#884983','#D5B64D','#2E6B5E','#34667F','#E08E79','#7FA7C9','#E9DDC8'];
    for(const z of[.08,1.08]){let x=.26;while(x<2.72){const w=.06+rnd()*.05,h=.24+rnd()*.14;
      if(rnd()<.08){x+=.12;continue}K.box(x,.1,w,.36,F+z-sink,F+z+h,BK[(rnd()*8)|0],{r:.008});x+=w+.008}}
    K.cyl(1.35,2.75,.95,F-.005,F+.024,mix(p.col,'#FFFFFF',.72),{s:48});
    const CH=mix(p.col,'#FFFFFF',.38),CH2=mix(p.col,'#FFFFFF',.5);
    K.box(.35,2.2,.85,1.0,F,F+.42,CH,{seg:2,r:.08});K.box(.35,2.2,.26,1.0,F+.3,F+1.05,CH,{r:.09,seg:2});
    K.box(.35,2.2,.85,.2,F+.3,F+.68,CH,{r:.08,seg:2});K.box(.35,3.0,.85,.2,F+.3,F+.68,CH,{r:.08,seg:2});K.box(.6,2.4,.58,.6,F+.42-sink,F+.52,CH2,{r:.06});
    K.cyl(1.55,1.5,.22,F+.5,F+.55,WOOD,{s:24});K.cyl(1.55,1.5,.04,F,F+.5,WOODD,{s:8});K.cyl(1.55,1.5,.15,F,F+.03,WOODD,{s:16});
    K.box(1.45,1.42,.22,.16,F+.55-sink,F+.6,'#E08E79',{r:.006,ry:.3});K.cyl(1.68,1.58,.045,F+.55,F+.64,WHITE,{s:12});
    K.cyl(.45,1.6,.16,F,F+.04,DARK,{s:16});K.cyl(.45,1.6,.022,F,F+1.35,DARK,{s:8});K.cyl(.45,1.6,.26,F+1.28,F+1.58,'#F6DB94',{rt:.17,m:'glow',s:24});
    K.ball(2.35,3.45,F+.2,.34,'#E7A07F',{sc:[1,.62,1]});
    K.box(2.35,1.05,.36,.26,F,F+.06,'#7FA7C9',{r:.008});K.box(2.38,1.08,.3,.22,F+.06-sink,F+.12,'#E08E79',{r:.008,ry:.2})}
  ];

  /* soft contact shadow along the foot of each wall (fades from the wall inwards) */
  function aoStrips(E,h){const pos=[],col=[],W0=.06,W1=.38,A='#4A3726';tc.set(A);
    for(const[x0,y0,x1,y1,nx,ny]of E){const a=[x0+nx*W0,y0+ny*W0],b=[x1+nx*W0,y1+ny*W0],c=[x1+nx*W1,y1+ny*W1],d=[x0+nx*W1,y0+ny*W1];
      const P=[a,b,c,a,c,d],AL=[.3,.3,0,.3,0,0];P.forEach(([x,y],k)=>{pos.push(x-6,h,y-5);col.push(tc.r,tc.g,tc.b,AL[k])})}
    const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));g.setAttribute('color',new THREE.Float32BufferAttribute(col,4));
    const m=new THREE.Mesh(g,new THREE.MeshBasicMaterial({vertexColors:true,transparent:true,depthWrite:false,side:THREE.DoubleSide}));m.renderOrder=1;return m}
  function selRing(r,col){const g=[],w=.06,m=.14,h=FT+.006,x0=r.x0+m,x1=r.x1-m,y0=r.y0+m,y1=r.y1-m;
    for(const[a,b,c,d]of[[x0,y0,x1,y0+w],[x0,y1-w,x1,y1],[x0,y0,x0+w,y1],[x1-w,y0,x1,y1]]){const q=new THREE.PlaneGeometry(c-a,d-b);q.rotateX(-Math.PI/2);q.translate((a+c)/2-6,h,(b+d)/2-5);g.push(q)}
    const ms=new THREE.Mesh(mergeGeometries(g),new THREE.MeshBasicMaterial({color:mix(col,'#FFFFFF',.25),transparent:true,opacity:0,depthWrite:false}));ms.visible=false;ms.renderOrder=2;return ms}

  await rest();if(GX.dead)return null;
  /* ---------- rooms ---------- */
  const rooms=[],floors=[],picks=[];
  const pickMat=new THREE.MeshBasicMaterial();
  for(const[i,r]of RM.entries()){
    const p=GX.P[i],grp=new THREE.Group(),K=new Kit(),acc=mix(p.col,'#FFFFFF',.18),soft=mix(p.col,CORR,.3);
    const kind=['tile','tile','big','wood','wood','tile','wood'][i],ft=floorTex(kind),sc=kind==='wood'?1.28:kind==='big'?1.6:1.8;ft.repeat.set((r.x1-r.x0)/sc,(r.y1-r.y0)/sc);
    const fm=new THREE.MeshStandardMaterial({color:mix(soft,'#FFFFFF',kind==='wood'?.0:.12),map:ft,roughness:kind==='wood'?.62:.8,envMapIntensity:.55,emissive:new THREE.Color(p.col),emissiveIntensity:0});
    const fl=new THREE.Mesh(rbox(r.x1-r.x0-.1,.05,r.y1-r.y0-.1,.02,1),fm);fl.position.copy(V((r.x0+r.x1)/2,(r.y0+r.y1)/2,FT-.025));fl.receiveShadow=true;grp.add(fl);
    const pk=new THREE.Mesh(new THREE.BoxGeometry(r.x1-r.x0,r.f?1.3:1.8,r.y1-r.y0),pickMat);pk.visible=false;pk.position.copy(V((r.x0+r.x1)/2,(r.y0+r.y1)/2,(r.f?1.3:1.8)/2));pk.userData.i=i;grp.add(pk);picks.push(pk);
    FURN[i](K,grp,acc,p);
    grp.add(K.mesh(M));grp.add(aoStrips([[r.x0,r.y0,r.x1,r.y0,0,1],[r.x0,r.y1,r.x1,r.y1,0,-1],[r.x0,r.y0,r.x0,r.y1,1,0],[r.x1,r.y0,r.x1,r.y1,-1,0]],FT+.002));
    const ring=selRing(r,p.col);grp.add(ring);
    scene.add(grp);rooms.push({grp,fm,lift:0,glow:0,ring});floors.push(fl);
    await rest();if(GX.dead)return null}
  scene.add(aoStrips([[0,4.3,12,4.3,0,1],[0,5.7,12,5.7,0,-1]],FT-.004));

  function signs(){
    S.box(0,4.36,.06,1.28,1.32,2.18,WHITE,{r:.03});
    const t=new THREE.Mesh(new THREE.PlaneGeometry(1.14,.43),new THREE.MeshStandardMaterial({map:textTex(),roughness:.6,envMapIntensity:.4}));
    t.rotation.y=Math.PI/2;t.position.copy(V(.065,5,1.75));scene.add(t)}
  signs();
  /* wall boards: facts from the site (site/pages.js), drawn on the back walls */
  const LV=(window.SITE&&window.SITE.live)||{};
  function board(x0,x1,z0,z1,col,title,line){
    const w=x1-x0,h=z1-z0,c=document.createElement('canvas');c.width=1024;c.height=Math.round(1024*h/w);
    const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;t.anisotropy=4;
    const draw=()=>{const x=c.getContext('2d'),H=c.height,r=34;x.clearRect(0,0,1024,H);
      x.fillStyle='#FFFFFF';x.beginPath();x.roundRect(4,4,1016,H-8,r);x.fill();
      x.fillStyle=col;x.beginPath();x.roundRect(4,4,1016,H*.46,[r,r,0,0]);x.fill();
      x.fillStyle='#FFFFFF';x.textAlign='center';x.textBaseline='middle';
      x.font=`800 ${Math.round(H*.25)}px "Plus Jakarta Sans", Arial, sans-serif`;x.fillText(title,512,H*.25,960);
      x.fillStyle='#22313A';x.font=`700 ${Math.round(H*.19)}px "Public Sans", Arial, sans-serif`;x.fillText(line,512,H*.72,960);t.needsUpdate=true};
    draw();if(document.fonts)document.fonts.ready.then(draw);
    const m=new THREE.Mesh(new THREE.PlaneGeometry(w,h),new THREE.MeshStandardMaterial({map:t,roughness:.7,envMapIntensity:.3,transparent:true}));
    m.position.copy(V((x0+x1)/2,.012,(z0+z1)/2));m.material.emissive=new THREE.Color('#000');return m}
  const nP=i=>GX.P[i].pages?GX.P[i].pages.length:0;
  [[3.3,6.2,GX.P[1].col,'Medicines A to Z',`${LV.meds||''} medicines, a page for each`,1],
   [6.65,9.35,'#A8871E',LV.short!=null?`Supply today: ${LV.short} short`:'Supply today',LV.checked?`Checked against the TGA, ${LV.checked}`:'Checked daily',2],
   [9.65,11.85,'#8C6E22','Costs and the PBS',`${nP(3)} pages on what you pay`,3],
   [.3,2.75,GX.P[6].col,'Latest changes',LV.changed||'',6]].forEach(([a,b,col,t,l,i])=>{const m=board(a,b,1.9,2.47,col,t,l);
     m.userData.board=`Board: ${t}`;m.userData.bi=i;m.userData.bu=['','/medicines','/supply','/costs','','','/changes'][i];rooms[i].grp.add(m)});
  scene.add(S.mesh(M));

  await rest();if(GX.dead)return null;
  /* ---------- things from the site that you can tap (each opens its page or a panel) ---------- */
  const OBJ=[],objMeshes=[];
  function addObj(g,i,label,act,o={}){const id=OBJ.length;g.traverse(m=>{if(m.isMesh){m.userData.obj=id;objMeshes.push(m)}});
    const mats=[];g.traverse(m=>{if(m.isMesh&&m.material&&m.material.emissive&&!mats.includes(m.material))mats.push(m.material)});
    OBJ.push({g,i,label,act,mats,onlySel:!!o.onlySel,noSpark:!!o.noSpark});return g}
  const sm=(c,r=.6,o={})=>new THREE.MeshStandardMaterial(Object.assign({color:c,roughness:r,envMapIntensity:.5},o));
  const CATC={'Oestrogen':'#E8806A','Testosterone':'#4FA3C7','Blocker':'#9C78C2','Progestogen':'#E3B23C','Puberty blocker':'#62AD5F','Used alongside':'#AEBCC5'};
  const STC={'Short supply':'#D64545','Limited supply':'#E9A23B','Funding change':'#E9A23B','Discontinued':'#9A7B2C'};
  /* pharmacy shelves: one box per medicine in the A-Z, coloured by kind, with a red or amber band when supply is a problem */
  {const L=LV.medlist||[],rows=[L.slice(0,9),L.slice(9,17),L.slice(17)];
    rows.forEach((row,r)=>{const z=[.08,.56,1.08][r],n=row.length,w=.215,gap=(2.81-n*w)/(n+1);
      row.forEach((m,j)=>{const h=.2+((m.n.length*7)%9)/100,x=3.27+gap+j*(w+gap),g=new THREE.Group();
        const b=new THREE.Mesh(rbox(w,h,.28,.018,2),sm(CATC[m.c]||'#E3EAEE',.55));b.position.y=h/2;b.castShadow=true;g.add(b);
        if(STC[m.st]){const band=new THREE.Mesh(rbox(w+.006,.06,.286,.01,1),sm(STC[m.st],.5));band.position.y=h*.62;g.add(band)}
        const lab=new THREE.Mesh(rbox(w*.7,h*.26,.006,.004,1),sm('#FFFDF7',.5));lab.position.set(0,h*.26,.142);g.add(lab);
        g.position.copy(V(x+w/2,.27,F+z-sink));rooms[1].grp.add(g);
        addObj(g,1,`${m.n}: ${m.st||'see page'}`,()=>GX.medCard?GX.medCard(m.u):GX.openUrl(m.u),{noSpark:true})})})}
  /* stock room: a labelled box for each medicine under a shortage notice */
  {const L=(LV.shortlist||[]).slice(0,6);L.forEach((m,j)=>{const rack=j<3?6.66:8.08,x=rack+.08+(j%3)*.385,g=new THREE.Group(),h=.3;
      const b=new THREE.Mesh(rbox(.34,h,.46,.02,2),sm(CARD2,.8));b.position.y=h/2;b.castShadow=true;g.add(b);
      const tag=new THREE.Mesh(rbox(.24,.12,.01,.01,1),sm(STC[m.st]||'#9A7B2C',.5));tag.position.set(0,h*.55,.232);g.add(tag);
      const tp=new THREE.Mesh(rbox(.06,.006,.46,0,1),sm('#EFE2C8',.8));tp.position.y=h+.003;g.add(tp);
      g.position.copy(V(x+.17,.37,F+.7));rooms[2].grp.add(g);
      const med=(LV.medlist||[]).find(q=>q.u===m.u);addObj(g,2,`${med?med.n:m.n}: ${m.st}${m.some?' (not every brand or strength)':''}`,()=>GX.openUrl(m.u),{noSpark:true})})}
  /* payments desk: a standing sign with the co-payment, from the costs page; tap for the four questions */
  function signTex(lines,w,h,col){const c=document.createElement('canvas');c.width=512;c.height=Math.round(512*h/w);const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;t.anisotropy=4;
    const draw=()=>{const x=c.getContext('2d'),H=c.height;x.fillStyle='#FFFFFF';x.fillRect(0,0,512,H);x.fillStyle=col;x.fillRect(0,0,512,H*.3);
      x.textAlign='center';x.textBaseline='middle';x.fillStyle='#FFFFFF';x.font=`800 ${Math.round(H*.15)}px "Plus Jakarta Sans", Arial, sans-serif`;x.fillText(lines[0],256,H*.15,480);
      x.fillStyle='#22313A';x.font=`800 ${Math.round(H*.16)}px "Plus Jakarta Sans", Arial, sans-serif`;x.fillText(lines[1],256,H*.47,480);
      x.font=`600 ${Math.round(H*.1)}px "Public Sans", Arial, sans-serif`;x.fillStyle='#4A5866';x.fillText(lines[2],256,H*.66,480);
      x.fillStyle=col;x.font=`700 ${Math.round(H*.1)}px "Public Sans", Arial, sans-serif`;x.fillText(lines[3],256,H*.85,480);t.needsUpdate=true};
    draw();if(document.fonts)document.fonts.ready.then(draw);return t}
  {const q=(LV.quiz||[])[1],gen=q?(q.a.find(a=>a[0]==='No')||['',''])[1].match(/\$[\d.]+/):null,con=q?(q.a.find(a=>a[0]==='Yes')||['',''])[1].match(/\$[\d.]+/):null;
    const g=new THREE.Group(),w=.62,h=.46,tx=signTex(['What will I pay?',`${gen?gen[0]:''}  ·  ${con?con[0]:''}`,'a script: general · concession','Tap for 4 questions'],w,h,'#8C6E22');
    const face=new THREE.Mesh(new THREE.PlaneGeometry(w,h),new THREE.MeshStandardMaterial({map:tx,roughness:.7,envMapIntensity:.3,emissive:new THREE.Color('#000'),side:THREE.DoubleSide}));
    face.position.y=h/2+.06;face.rotation.x=-.12;g.add(face);
    const back=new THREE.Mesh(rbox(w+.04,h+.04,.02,.01,1),sm(WOODD,.6));back.position.set(0,h/2+.06,-.02);back.rotation.x=-.12;g.add(back);
    const foot=new THREE.Mesh(rbox(.3,.04,.16,.01,1),sm(WOODD,.6));foot.position.y=.02;g.add(foot);
    g.position.copy(V(11.05,1.55,F+.87));g.rotation.y=-.35;g.traverse(m=>m.castShadow=true);rooms[3].grp.add(g);
    addObj(g,3,'What will I pay? Tap for the four questions',()=>GX.till())}
  /* posters: the site's own diagrams, each a framed card with the diagram's title from this build; tap to open its page */
  function posterTex(f,col,w,h){const c=document.createElement('canvas');c.width=512;c.height=Math.round(512*h/w);const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;t.anisotropy=4;
    const draw=()=>{const x=c.getContext('2d'),H=c.height;x.fillStyle='#FFFDF7';x.fillRect(0,0,512,H);x.fillStyle=col;x.fillRect(0,0,512,H*.12);
      x.fillStyle='#FFFFFF';x.font=`800 ${Math.round(H*.055)}px "Plus Jakarta Sans", Arial, sans-serif`;x.textAlign='left';x.textBaseline='middle';x.fillText('DIAGRAM',32,H*.06);
      x.fillStyle='#22313A';x.font=`800 ${Math.round(H*.085)}px "Plus Jakarta Sans", Arial, sans-serif`;x.textBaseline='alphabetic';
      const words=String(f.t).split(/\s+/),lines=[];let ln='';for(const wd of words){const tt=ln?ln+' '+wd:wd;if(x.measureText(tt).width>448&&ln){lines.push(ln);ln=wd}else ln=tt}if(ln)lines.push(ln);
      lines.slice(0,4).forEach((l,k)=>x.fillText(l,32,H*.25+k*H*.1));
      x.strokeStyle=col;x.globalAlpha=.35;x.lineWidth=10;x.lineCap='round';for(let k=0;k<3;k++){x.beginPath();x.moveTo(32,H*(.68+k*.08));x.lineTo(32+(380-k*90),H*(.68+k*.08));x.stroke()}x.globalAlpha=1;
      x.fillStyle=col;x.font=`700 ${Math.round(H*.05)}px "Public Sans", Arial, sans-serif`;x.fillText('Tap to open the page',32,H*.94);t.needsUpdate=true};
    draw();if(document.fonts)document.fonts.ready.then(draw);return t}
  function poster(id,i,x,y,z,hgt,ry,easel){const f=(LV.figs||[]).find(q=>q.id===id);if(!f)return;
    const w=hgt*.76,g=new THREE.Group(),t=posterTex(f,GX.P[i].ink,w,hgt);
    const face=new THREE.Mesh(new THREE.PlaneGeometry(w,hgt),new THREE.MeshStandardMaterial({map:t,roughness:.75,envMapIntensity:.25,emissive:new THREE.Color('#000')}));face.position.z=.016;g.add(face);
    const fr=new THREE.Mesh(rbox(w+.06,hgt+.06,.024,.012,1),sm(WOODL,.6));g.add(fr);
    if(easel){for(const s of[-1,1]){const leg=new THREE.Mesh(new THREE.CylinderGeometry(.018,.018,z+hgt*.2,8),sm(WOODD,.6));leg.position.set(s*w*.38,-(z+hgt*.2)/2+hgt*.1,-.03);leg.rotation.x=.06;g.add(leg)}
      const back=new THREE.Mesh(new THREE.CylinderGeometry(.016,.016,z+hgt*.4,8),sm(WOODD,.6));back.position.set(0,-(z+hgt*.4)/2+hgt*.3,-.2);back.rotation.x=-.3;g.add(back)}
    g.position.copy(V(x,y,z+hgt/2));g.rotation.y=ry;g.traverse(m=>{if(m.isMesh)m.castShadow=true});rooms[i].grp.add(g);
    addObj(g,i,`Diagram: ${f.t}`,()=>GX.openUrl(f.u,id))}
  poster('counter-price',3,10.15,.03,1.0,.8,0);poster('safety-net',3,11.2,.03,1.0,.8,0);
  poster('review-rhythm',5,.03,7.9,1.1,.78,Math.PI/2);poster('stays-current',6,.03,3.78,1.15,.7,Math.PI/2);
  poster('changes-when',0,11.35,7.3,.55,.8,.45,true);poster('four-things',4,6.3,9.45,.5,.7,.3,true);poster('patch-sites',1,3.55,3.75,.45,.85,.35,true);
  /* leaflet stand on the reading table: the guides to print */
  {const g=new THREE.Group(),cols=['#5D589D','#E08E79','#7FA7C9','#D5B64D','#2E6B5E'];
    const base=new THREE.Mesh(rbox(.36,.05,.16,.012,1),sm(WOODD,.6));base.position.y=.025;g.add(base);
    cols.forEach((c,j)=>{const l=new THREE.Mesh(rbox(.11,.17,.012,.004,1),sm(c,.6));l.position.set(-.13+j*.065,.12,.02-j*.012);l.rotation.x=-.18;g.add(l)});
    g.position.copy(V(1.55,1.45,F+.55));g.rotation.y=.3;g.traverse(m=>{if(m.isMesh)m.castShadow=true});rooms[6].grp.add(g);
    addObj(g,6,'Leaflet stand: guides to print',()=>GX.leaflets?GX.leaflets():GX.openUrl('/downloads'))}
  await rest();if(GX.dead)return null;
  /* ---------- more of the site in the rooms (v5, 14 Dec 2026) ---------- */
  const pageT=u=>{for(const p of GX.P)for(const g of(p.pages||[]))if(g.u===u)return g.t;return ''};
  function canvasTex(w,h,draw,px=512){const c=document.createElement('canvas');c.width=px;c.height=Math.round(px*h/w);const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;t.anisotropy=4;
    const run=()=>{const x=c.getContext('2d');x.clearRect(0,0,c.width,c.height);draw(x,c.width,c.height);t.needsUpdate=true;try{invalidate()}catch(e){}};
    run();if(document.fonts)document.fonts.ready.then(run);t.redraw=run;return t}
  function wrap(x,text,maxW,maxL){const out=[];let ln='';for(const wd of String(text).split(/\s+/)){const tt=ln?ln+' '+wd:wd;if(x.measureText(tt).width>maxW&&ln){out.push(ln);ln=wd;if(out.length===maxL)break}else ln=tt}
    if(out.length<maxL&&ln)out.push(ln);else if(out.length===maxL&&ln&&out[maxL-1]!==ln){let l=out[maxL-1];while(l&&x.measureText(l+'…').width>maxW)l=l.slice(0,-1);out[maxL-1]=l.replace(/[\s,;:]+$/,'')+'…'}return out}
  const FH=(wt,px)=>`${wt} ${Math.round(px)}px "Plus Jakarta Sans", Arial, sans-serif`,FB=(wt,px)=>`${wt} ${Math.round(px)}px "Public Sans", Arial, sans-serif`;
  function plane3(w,h,tex,o={}){return new THREE.Mesh(new THREE.PlaneGeometry(w,h),new THREE.MeshStandardMaterial({map:tex,roughness:o.r??.7,envMapIntensity:.25,emissive:new THREE.Color('#000'),transparent:!!o.tr,side:o.ds?THREE.DoubleSide:THREE.FrontSide}))}
  function standBoard(i,x,y,z0,w,h,tex,label,act,o={}){const g=new THREE.Group(),f=plane3(w,h,tex);f.position.set(0,z0+h/2,.018);g.add(f);
    const fr=new THREE.Mesh(rbox(w+.05,h+.05,.026,.012,1),sm(o.frame||WOODL,.6));fr.position.y=z0+h/2;g.add(fr);
    for(const sx of[-1,1]){const leg=new THREE.Mesh(new THREE.CylinderGeometry(.016,.016,z0+h*.3,8),sm(o.leg||DARK,.5));leg.position.set(sx*w*.4,(z0+h*.3)/2,-.01);g.add(leg)}
    g.position.copy(V(x,y,F));g.rotation.y=o.ry||0;g.traverse(m=>{if(m.isMesh)m.castShadow=true});rooms[i].grp.add(g);addObj(g,i,label,act);return g}
  /* front desk: a notice board with the latest changes from the site */
  {const N=(LV.news||[]).slice(0,3),w=.66,h=.6,t=canvasTex(w,h,(x,W,H)=>{x.fillStyle='#D8B07E';x.fillRect(0,0,W,H);
      x.fillStyle='rgba(120,80,40,.18)';for(let k=0;k<260;k++)x.fillRect((k*97)%W,(k*61)%H,3,3);
      x.fillStyle='#22313A';x.font=FH(800,H*.085);x.textAlign='left';x.textBaseline='middle';x.fillText('Notice board',W*.05,H*.08);
      const cols=['#FFFFFF','#FFF3C4','#E5F3FA'];N.forEach((c,k)=>{const cx=W*(.04+k*.32),cy=H*.17,cw=W*.3,ch=H*.74;x.save();x.translate(cx+cw/2,cy+ch/2);x.rotate([-.03,.02,-.015][k]);
        x.fillStyle='rgba(0,0,0,.18)';x.fillRect(-cw/2+4,-ch/2+6,cw,ch);x.fillStyle=cols[k];x.fillRect(-cw/2,-ch/2,cw,ch);x.fillStyle=['#D64545','#2E6B5E','#5D589D'][k];x.beginPath();x.arc(0,-ch/2+10,7,0,7);x.fill();
        x.fillStyle=GX.P[0].ink;x.font=FB(800,H*.05);x.fillText(c.d,-cw/2+10,-ch/2+34);x.fillStyle='#22313A';x.font=FB(600,H*.045);
        wrap(x,c.t,cw-20,8).forEach((l,j)=>x.fillText(l,-cw/2+10,-ch/2+62+j*H*.062));x.restore()});
      if(!N.length){x.font=FB(700,H*.06);x.fillText('See what has changed',W*.05,H*.5)}});
    standBoard(0,11.0,5.86,.5,w,h,t,'Notice board: the latest changes',()=>GX.openX?GX.openX(0,'news','The latest changes to the site, newest first.'):GX.openUrl('/changes'),{frame:WOODD})}
  /* health check corner: a tube rack, one tube for each blood test page */
  {const cab=new THREE.Group(),c1=new THREE.Mesh(rbox(.46,.74,.36,.03,2),sm(WHITE,.55));c1.position.y=.37;cab.add(c1);
    const st=new THREE.Mesh(rbox(.47,.025,.37,.01,1),sm(WOODL,.6));st.position.y=.75;cab.add(st);
    const rk=new THREE.Mesh(rbox(.4,.05,.12,.012,1),sm(WOOD,.6));rk.position.set(0,.79,0);cab.add(rk);
    cab.position.copy(V(9.05,6.02,F));cab.traverse(m=>{if(m.isMesh)m.castShadow=true});rooms[0].grp.add(cab);
    [['/monitoring/estradiol','#E8806A'],['/monitoring/blockers-and-progesterone','#9C78C2'],['/monitoring/testosterone','#4FA3C7'],['/monitoring/other-medicines','#62AD5F']].forEach(([u,col],k)=>{
      const t=pageT(u);if(!t)return;const g=new THREE.Group();
      const gl=new THREE.Mesh(new THREE.CylinderGeometry(.034,.034,.2,16),new THREE.MeshPhysicalMaterial({color:'#FFFFFF',roughness:.1,transmission:.6,transparent:true,opacity:.55,envMapIntensity:.8,emissive:new THREE.Color('#000')}));gl.position.y=.1;g.add(gl);
      const lq=new THREE.Mesh(new THREE.CylinderGeometry(.028,.028,.11,14),sm(col,.4));lq.position.y=.06;g.add(lq);
      const cp=new THREE.Mesh(new THREE.CylinderGeometry(.038,.038,.045,14),sm(col,.45));cp.position.y=.22;g.add(cp);
      g.position.copy(V(8.92+k*.09,6.02,F+.79));g.traverse(m=>{if(m.isMesh)m.castShadow=true});rooms[0].grp.add(g);
      addObj(g,0,`Blood test tube: ${t}`,()=>GX.openUrl(u))})}
  /* pharmacy counter: a demo tray, one thing for each "how to use" page */
  {const tray=new THREE.Mesh(rbox(1.0,.025,.4,.012,1),sm('#E9EEF1',.5));tray.position.copy(V(5.52,2.64,F+1.033));tray.castShadow=true;rooms[1].grp.add(tray);
    const T=F+1.045,mk=(u,x,build)=>{const t=pageT(u);if(!t)return;const g=new THREE.Group();build(g);g.position.copy(V(x,2.64,T));g.traverse(m=>{if(m.isMesh)m.castShadow=true});rooms[1].grp.add(g);addObj(g,1,`How to use: ${t}`,()=>GX.openUrl(u))};
    const M=(geo,col,r=.5)=>new THREE.Mesh(geo,sm(col,r));
    mk('/using/patches',5.12,g=>{const a=M(rbox(.13,.008,.13,.02,1),'#F3E3CC',.6);a.position.y=.004;a.rotation.y=.3;g.add(a);const b=M(rbox(.09,.009,.09,.015,1),'#E8806A',.6);b.position.y=.006;b.rotation.y=.3;g.add(b)});
    mk('/using/gel',5.32,g=>{const a=M(new THREE.CylinderGeometry(.042,.046,.15,18),'#FFFFFF',.35);a.position.y=.075;g.add(a);const b=M(new THREE.CylinderGeometry(.02,.02,.04,10),'#F0A58F');b.position.y=.17;g.add(b);
      const c=M(rbox(.06,.015,.02,.006,1),'#F0A58F');c.position.set(.02,.19,0);g.add(c);const l=M(new THREE.CylinderGeometry(.0465,.0465,.05,18),'#F0A58F',.6);l.position.y=.07;g.add(l)});
    mk('/using/clinic-injection',5.52,g=>{const a=new THREE.Mesh(new THREE.CylinderGeometry(.03,.03,.08,16),new THREE.MeshPhysicalMaterial({color:'#FFF3D6',roughness:.1,transmission:.5,transparent:true,opacity:.8,emissive:new THREE.Color('#000')}));a.position.y=.04;g.add(a);
      const b=M(new THREE.CylinderGeometry(.032,.032,.025,16),'#5E9FB8',.4);b.position.y=.092;g.add(b)});
    mk('/using/injecting-at-home',5.73,g=>{const b=M(new THREE.CylinderGeometry(.017,.017,.17,12),'#FFFFFF',.3);b.rotation.z=Math.PI/2;b.position.y=.02;g.add(b);
      const p=M(new THREE.CylinderGeometry(.008,.008,.07,8),'#4FA3C7');p.rotation.z=Math.PI/2;p.position.set(-.115,.02,0);g.add(p);const q=M(new THREE.CylinderGeometry(.02,.02,.008,12),'#4FA3C7');q.rotation.z=Math.PI/2;q.position.set(-.15,.02,0);g.add(q);
      const n=M(new THREE.CylinderGeometry(.002,.004,.06,6),'#AEBCC5',.2);n.rotation.z=Math.PI/2;n.position.set(.115,.02,0);g.add(n);g.rotation.y=-.35});
    mk('/using/tablets-and-implants',5.93,g=>{const a=M(new THREE.CylinderGeometry(.045,.045,.11,18),'#E9A23B',.35);a.position.y=.055;g.add(a);const b=M(new THREE.CylinderGeometry(.048,.048,.03,18),'#FFFFFF',.5);b.position.y=.125;g.add(b);
      const l=M(new THREE.CylinderGeometry(.0455,.0455,.05,18),'#FFFFFF',.6);l.position.y=.05;g.add(l)})}
  /* stock room: a clipboard with the latest stock reports from the site (the same lists as /sightings and /pharmacy-reports) */
  {const SL={in_stock:'In stock',limited_qty:'Low stock',out_of_stock:'None available',low:'Low stock',order:'Can order',none:'None'};
    const w=.3,h=.4,t=canvasTex(w,h,(x,W,H)=>{x.fillStyle='#A9784E';x.beginPath();x.roundRect(0,0,W,H,18);x.fill();x.fillStyle='#FFFFFF';x.fillRect(W*.06,H*.07,W*.88,H*.9);
      x.fillStyle='#8C99A3';x.beginPath();x.roundRect(W*.32,0,W*.36,H*.08,8);x.fill();
      x.fillStyle=GX.P[2].ink;x.font=FH(800,H*.07);x.textAlign='left';x.textBaseline='middle';x.fillText('Stock reports',W*.11,H*.15);
      x.fillStyle='#4A5866';x.font=FB(600,H*.04);x.fillText('Last 14 days',W*.11,H*.21);
      const L=GX.seen;x.font=FB(700,H*.045);
      if(!L)x.fillText('Checking…',W*.11,H*.32);else if(!L.length){x.fillStyle='#22313A';wrap(x,'No reports in the last 14 days. Seen it in stock? Tell us on the site.',W*.78,5).forEach((l,j)=>x.fillText(l,W*.11,H*(.32+j*.065)))}
      else L.slice(0,5).forEach((r,j)=>{const y=H*(.31+j*.13);x.fillStyle='#22313A';x.font=FB(700,H*.045);x.fillText(wrap(x,r.m,W*.78,1)[0],W*.11,y);
        x.fillStyle=/None/.test(r.s)?'#C23B3B':/Low|order/i.test(r.s)?'#A8731E':'#2E7D4F';x.font=FB(800,H*.04);x.fillText(r.s,W*.11,y+H*.052)});
      x.fillStyle=GX.P[2].ink;x.font=FB(700,H*.038);x.fillText('Tap to see more',W*.11,H*.93)});
    const g=new THREE.Group(),f=plane3(w,h,t);g.add(f);g.position.copy(V(8.78,3.12,F+.52+h*.42));g.rotation.x=-.55;f.castShadow=true;rooms[2].grp.add(g);
    addObj(g,2,'Clipboard: stock reports from the last 14 days',()=>GX.seen&&GX.seen.length&&GX.openX?GX.openX(2,'seen',`${GX.seen.length} stock reports in the last 14 days.`):GX.openUrl('/sightings'));
    Promise.all(['/api/reports','/api/pharmacy'].map(u=>fetch(u,{cache:'no-store'}).then(r=>r.ok?r.json():{}).catch(()=>({})))).then(([a,b])=>{
      GX.seen=[...(a.reports||[]).map(r=>({m:r.medicine,s:SL[r.status]||'',w:(r.region?r.region+', ':'')+'community report, unverified',t:r.createdAt})),
               ...(b.reports||[]).map(r=>({m:r.medicine,s:SL[r.status]||'',w:(r.suburb?r.suburb+', ':'')+'pharmacist report',t:r.created}))].filter(r=>r.m&&r.s).sort((p,q)=>String(q.t).localeCompare(String(p.t)));
      t.redraw()})}
  /* payments desk: the Safety Net jar */
  {const g=new THREE.Group(),SN=LV.sn||{};
    const gl=new THREE.Mesh(new THREE.CylinderGeometry(.095,.09,.22,24,1,true),new THREE.MeshPhysicalMaterial({color:'#FFFFFF',roughness:.08,transmission:.7,transparent:true,opacity:.45,side:THREE.DoubleSide,envMapIntensity:.9,emissive:new THREE.Color('#000')}));gl.position.y=.11;g.add(gl);
    const co=new THREE.Mesh(new THREE.CylinderGeometry(.085,.08,.12,24),sm('#E6C36A',.35,{metalness:.3}));co.position.y=.06;g.add(co);
    for(let k=0;k<5;k++){const c=new THREE.Mesh(new THREE.CylinderGeometry(.03,.03,.008,16),sm('#D9B24E',.35,{metalness:.3}));c.position.set(Math.cos(k*1.3)*.04,.125+k*.004,Math.sin(k*1.3)*.04);c.rotation.set(.3*Math.sin(k),0,.3*Math.cos(k));g.add(c)}
    const lid=new THREE.Mesh(new THREE.CylinderGeometry(.1,.1,.025,24),sm('#2E6B5E',.5));lid.position.y=.232;g.add(lid);
    const tt=canvasTex(.17,.09,(x,W,H)=>{x.fillStyle='#FFFDF7';x.beginPath();x.roundRect(0,0,W,H,14);x.fill();x.fillStyle='#8C6E22';x.textAlign='center';x.textBaseline='middle';
      x.font=FH(800,H*.3);x.fillText('SAFETY NET',W/2,H*.32,W*.9);x.fillStyle='#22313A';x.font=FB(700,H*.24);x.fillText(SN.g?'$'+SN.g:'',W/2,H*.72,W*.9)},256);
    const tag=plane3(.17,.09,tt);tag.position.set(0,.1,.097);g.add(tag);
    g.position.copy(V(10.3,1.66,F+.87));g.traverse(m=>{if(m.isMesh)m.castShadow=true});rooms[3].grp.add(g);
    addObj(g,3,`Safety Net jar: $${SN.g||''} this year`,()=>GX.openX?GX.openX(3,'',`The PBS Safety Net: $${SN.g} this year, or $${SN.c} with a concession card. The link in the panel shows how it builds up.`):GX.openUrl('/costs/paying-less'))}
  /* consulting room: the monitoring schedule on a whiteboard */
  {const w=.95,h=.6,t=canvasTex(w,h,(x,W,H)=>{x.fillStyle='#FFFFFF';x.fillRect(0,0,W,H);x.strokeStyle='#E2E6E3';x.lineWidth=4;x.strokeRect(2,2,W-4,H-4);
      x.fillStyle='#2A4E8A';x.font=FH(800,H*.1);x.textAlign='left';x.textBaseline='middle';x.fillText('Monitoring schedule',W*.05,H*.12);
      const C=['Baseline','First year','Ongoing'];x.strokeStyle='#2A4E8A';x.lineWidth=5;x.lineCap='round';
      C.forEach((c,k)=>{const cx=W*(.08+k*.31);x.fillStyle='#C23B3B';x.font=FB(800,H*.07);x.fillText(c,cx,H*.3);
        for(let j=0;j<3;j++){const y=H*(.43+j*.13);x.strokeStyle='#2A4E8A';x.beginPath();x.moveTo(cx,y);x.lineTo(cx+W*(.2-(j+k)%3*.04),y);x.stroke();
          x.strokeStyle='#2E7D4F';x.beginPath();x.moveTo(cx-W*.035,y);x.lineTo(cx-W*.025,y+8);x.lineTo(cx-W*.012,y-10);x.stroke()}});
      x.fillStyle='#4A5866';x.font=FB(700,H*.06);x.fillText('In the clinician reference: tap to open',W*.05,H*.9)});
    standBoard(5,.78,5.86,.55,w,h,t,'Whiteboard: monitoring schedule (clinician reference)',()=>GX.openUrl('/clinician-guide#monitoring-schedule'),{frame:'#C9D2D8',leg:'#8C99A3'})}
  /* Easy Read: books face out on the reading corner shelf, and picture cards for helpers on the family lounge table */
  const ICO=LV.icons||{};
  function drawIcon(x,name,cx,cy,size,ink,acc,bg){const ops=ICO[name];if(!ops)return;const k=size/120;
    for(const o of ops){x.save();x.translate(cx-size/2,cy-size/2);x.scale(k,k);x.transform(...o.m);const col=v=>v==='p'?acc:v==='k'?bg:ink;
      const P2=new Path2D();if(o.t==='c')P2.arc(o.a[0],o.a[1],o.a[2],0,Math.PI*2);else if(o.t==='r'){if(P2.roundRect)P2.roundRect(o.a[0],o.a[1],o.a[2],o.a[3],o.a[4]);else P2.rect(o.a[0],o.a[1],o.a[2],o.a[3])}else if(o.t==='p'){try{P2.addPath(new Path2D(o.d))}catch(e){}}
      if(o.f){x.fillStyle=col(o.f);x.fill(P2)}if(o.s&&o.w){x.strokeStyle=col(o.s);x.lineWidth=o.w;x.lineJoin='round';x.lineCap=o.j||'butt';x.stroke(P2)}x.restore()}}
  const ERC=['#5D589D','#2E6B5E','#34667F','#884983','#A8731E','#C2563F','#2A7A96','#62AD5F'];
  function coverTex(e,k,w,h){return canvasTex(w,h,(x,W,H)=>{const col=ERC[k%ERC.length];x.fillStyle=col;x.beginPath();x.roundRect(0,0,W,H,W*.06);x.fill();
      x.fillStyle='rgba(255,255,255,.16)';x.fillRect(0,0,W*.07,H);x.fillStyle='#FFFFFF';x.beginPath();x.arc(W/2,H*.38,W*.3,0,Math.PI*2);x.fill();
      drawIcon(x,e.ic,W/2,H*.38,W*.44,'#22313A','#F7B6C3','#FFFFFF');
      x.fillStyle='#FFFFFF';x.textAlign='center';x.textBaseline='middle';x.font=FH(800,H*.075);wrap(x,e.t,W*.86,2).forEach((l,j)=>x.fillText(l,W/2,H*(.76+j*.09)));
      x.font=FB(800,H*.05);x.globalAlpha=.85;x.fillText('EASY READ',W/2,H*.08);x.globalAlpha=1},256)}
  {const books=(LV.easy||[]).filter(e=>{for(const g of(GX.P[6].pages||[]))if(g.u===e.u)return true;return false}),n=books.length,w=Math.min(.19,2.52/Math.max(n,1)-.02),h=w*1.32;
    books.forEach((e,k)=>{const g=new THREE.Group(),f=plane3(w,h,coverTex(e,k,w,h));f.position.set(0,h/2,.012);g.add(f);const b=new THREE.Mesh(rbox(w,h,.022,.006,1),sm(ERC[k%ERC.length],.6));b.position.y=h/2;g.add(b);
      g.position.copy(V(.3+w/2+k*(w+.02),.36,F+.56));g.rotation.x=-.1;g.traverse(m=>{if(m.isMesh)m.castShadow=true});rooms[6].grp.add(g);addObj(g,6,`Easy Read book: ${e.t}`,()=>GX.openUrl(e.u),{noSpark:k%3!==0})})}
  {const cards=(LV.easy||[]).filter(e=>{for(const g of(GX.P[4].pages||[]))if(g.u===e.u)return true;return false}),w=.15,h=.2;
    const at=[[5.98,7.98,.3],[6.16,8.12,-.15],[6.34,7.95,.12],[6.48,8.17,-.3],[6.2,7.85,.5]];
    cards.slice(0,5).forEach((e,k)=>{const f=plane3(w,h,coverTex(e,k+3,w,h));f.rotation.x=-Math.PI/2;f.rotation.z=at[k][2];const g=new THREE.Group();g.add(f);
      g.position.copy(V(at[k][0],at[k][1],F+.445+k*.0015));rooms[4].grp.add(g);addObj(g,4,`Easy Read card: ${e.t}`,()=>GX.openUrl(e.u),{noSpark:k>0})})}
  /* reading corner: a leaflet rack with the guides to print */
  {const g=new THREE.Group(),back=new THREE.Mesh(rbox(.44,1.0,.04,.015,1),sm(WOODL,.6));back.position.y=.55;g.add(back);
    const base=new THREE.Mesh(rbox(.48,.05,.22,.015,1),sm(WOODD,.6));base.position.y=.025;g.add(base);
    const LC=['#5D589D','#E08E79','#7FA7C9','#D5B64D','#2E6B5E','#C2563F','#34667F','#E9A23B','#884983'];
    for(let r=0;r<3;r++){const lip=new THREE.Mesh(rbox(.42,.05,.03,.008,1),sm('#FFFFFF',.4,{transparent:true,opacity:.7}));lip.position.set(0,.2+r*.3,.05);g.add(lip);
      for(let c=0;c<3;c++){const l=new THREE.Mesh(rbox(.11,.19,.01,.004,1),sm(LC[(r*3+c)%LC.length],.6));l.position.set(-.13+c*.13,.27+r*.3,.035);l.rotation.x=-.12;g.add(l)}}
    g.position.copy(V(2.62,2.02,F));g.rotation.y=-.35;g.traverse(m=>{if(m.isMesh)m.castShadow=true});rooms[6].grp.add(g);
    addObj(g,6,`Leaflet rack: ${(LV.pdfs||[]).length} guides to print`,()=>GX.leaflets?GX.leaflets():GX.openUrl('/downloads'))}
  /* the wall boards open their pages too */
  rooms[1].grp.children.concat(rooms[2].grp.children,rooms[3].grp.children,rooms[6].grp.children).filter(m=>m.userData.board).forEach(m=>addObj(m,m.userData.bi,m.userData.board,()=>GX.openUrl(m.userData.bu),{noSpark:true}));

  await rest();if(GX.dead)return null;
  /* ---------- the guide: Cap, a capsule in the GAMSA logo colours ---------- */
  const guide=new THREE.Group(),gbody=new THREE.Group();guide.add(gbody);scene.add(guide);
  const mm=(c,r=.6,o={})=>new THREE.MeshStandardMaterial(Object.assign({color:c,roughness:r,envMapIntensity:.6},o));const mm0=c=>mm(c,.7);
  const blueM=mm('#7FD0F0',.35),pinkM=mm('#F5B3C2',.4),bandM=mm('#FFFFFF',.35),limbM=mm('#22313A',.5),capM=mm('#0B5D7A',.55),cap2M=mm('#2A7A96',.55),
    inkM=mm('#22313A',.3),cheekM=mm('#F7A991',.7),whiteM=mm('#FFFFFF',.3);
  const add=(geo,mat,x,y,z,par=gbody)=>{const m=new THREE.Mesh(geo,mat);m.position.set(x,y,z);m.castShadow=true;par.add(m);return m};
  const CR=.19;
  add(new THREE.CapsuleGeometry(CR,.2,10,32),blueM,0,.46,0);
  add(new THREE.CylinderGeometry(CR*1.012,CR*1.012,.2,32),pinkM,0,.36,0);
  add(new THREE.SphereGeometry(CR*1.012,32,16,0,Math.PI*2,Math.PI/2,Math.PI/2),pinkM,0,.26,0);
  add(new THREE.CylinderGeometry(CR*1.03,CR*1.03,.035,32),bandM,0,.46,0);
  const feet=[-1,1].map(s=>{const g=new THREE.Group();g.position.set(0,0,.0);guide.add(g);
    add(new THREE.CylinderGeometry(.016,.016,.12,8),limbM,s*.075,.1,0,g);add(new THREE.SphereGeometry(.05,14,10),limbM,s*.08,.035,.025,g).scale.set(1,.6,1.4);return g});
  const arms=[-1,1].map(s=>{const g=new THREE.Group();g.position.set(s*.19,.38,0);gbody.add(g);
    add(new THREE.CapsuleGeometry(.015,.1,4,8),limbM,s*.03,-.04,0,g).rotation.z=s*.6;add(new THREE.SphereGeometry(.03,12,8),limbM,s*.065,-.1,0,g);g.userData.s=s;return g});
  const eyes=[];for(const s of[-1,1]){eyes.push(add(new THREE.SphereGeometry(.032,12,10),inkM,s*.07,.6,.172),add(new THREE.SphereGeometry(.011,8,6),whiteM,s*.07+.012,.612,.197));
    add(new THREE.SphereGeometry(.034,12,8),cheekM,s*.123,.54,.15).scale.set(1,.6,.5)}
  add(new THREE.TorusGeometry(.032,.008,6,16,Math.PI),inkM,0,.555,.187).rotation.z=Math.PI;
  const sprout=new THREE.Group();sprout.position.set(0,.76,0);gbody.add(sprout);/* (empty since Cap lost the hat: kept so the idle code stays the same) */
  /* Cap's look (Ted's pick, 14 Dec 2026): a name badge, round glasses, and a clipboard in the left hand (no coat: Ted took it off) */
  {add(new THREE.BoxGeometry(.07,.04,.008),capM,.08,.4,CR*1.02);add(new THREE.BoxGeometry(.05,.008,.009),whiteM,.08,.405,CR*1.025);
    for(const s of[-1,1])add(new THREE.TorusGeometry(.045,.007,8,24),inkM,s*.07,.6,.19);
    add(new THREE.BoxGeometry(.05,.008,.008),inkM,0,.61,.2);
    const cb=new THREE.Group();cb.position.set(-.08,-.08,.06);cb.rotation.set(-.2,.4,.15);arms[0].add(cb);
    add(new THREE.BoxGeometry(.11,.15,.01),mm('#A9784E',.6),0,0,0,cb);add(new THREE.BoxGeometry(.09,.12,.004),whiteM,0,-.005,.007,cb);
    add(new THREE.BoxGeometry(.04,.015,.012),mm('#8C99A3',.4),0,.07,.006,cb);for(let k=0;k<3;k++)add(new THREE.BoxGeometry(.06-k*.01,.006,.002),mm('#7FA7C9',.5),-.005,.03-k*.025,.01,cb)}
  guide.scale.setScalar(1.6);
  const HEAD=1.62;/* bubble height above the guide's feet */

  /* ---------- camera and controls ---------- */
  /* zoom: buttons, pinch, Ctrl/Cmd + scroll (a Mac trackpad pinch arrives as Ctrl + scroll); a plain scroll still moves the page */
  const controls=new OrbitControls(camera,cv);
  cv.style.touchAction='pan-y';/* one finger up/down scrolls the page; two fingers pinch and move the map */
  Object.assign(controls,{enablePan:true,enableZoom:true,zoomToCursor:true,enableDamping:!GX.still,dampingFactor:.085,rotateSpeed:.55,zoomSpeed:1.1,panSpeed:.9,
    minAzimuthAngle:AZ-.66,maxAzimuthAngle:AZ+.66,minPolarAngle:.62,maxPolarAngle:1.16,minDistance:5,maxDistance:80,maxTargetRadius:7.5});
  controls.touches={ONE:THREE.TOUCH.ROTATE,TWO:THREE.TOUCH.DOLLY_PAN};
  const zhint=document.createElement('p');zhint.className='zhint';zhint.setAttribute('aria-hidden','true');
  zhint.textContent=/Mac|iP/.test(navigator.platform)?'Pinch, or hold ⌘ and scroll, to zoom':'Hold Ctrl and scroll to zoom';world.appendChild(zhint);let zt=0;
  world.addEventListener('wheel',e=>{const mod=e.ctrlKey||e.metaKey;
    if(!mod){if(e.target===cv){e.stopPropagation();zhint.classList.add('on');clearTimeout(zt);zt=setTimeout(()=>zhint.classList.remove('on'),1400)}return}
    zhint.classList.remove('on');controls.zoomSpeed=Math.abs(e.deltaY)<30?3:1.1;/* trackpad pinches send many small steps */
    if(e.target!==cv){e.preventDefault();e.stopPropagation();cv.dispatchEvent(new WheelEvent('wheel',{deltaY:e.deltaY,deltaMode:e.deltaMode,clientX:e.clientX,clientY:e.clientY,ctrlKey:true,cancelable:true}))}},{capture:true,passive:false});

  const OVR=[];/* points the overview must show */
  for(const x of[-1.9,13.9])for(const y of[-1.9,11.9]){OVR.push(V(x,y,0));OVR.push(V(x,y,-.9))}
  for(const x of[1,11])for(const y of[1,9])OVR.push(V(x,y,-1.6));
  for(const x of[-.2,12.2])OVR.push(V(x,-.2,WH+.1));OVR.push(V(-.2,10.2,WH+.1));
  /* phones: the building and a strip of grass round it (not the whole island), so the rooms are bigger and the name pills less crowded,
     plus room above the back wall for those pills */
  const OVRP=[V(2,-.2,WH+4.5),V(10,-.2,WH+4.5)];for(const x of[-.7,12.7])for(const y of[-.7,10.7])OVRP.push(V(x,y,0));
  for(const x of[-.2,12.2])OVRP.push(V(x,-.2,WH+.1));OVRP.push(V(-.2,10.2,WH+.1));
  const roomPts=i=>{const r=RM[i],m=W<640?1.2:.8,o=[];for(const x of[r.x0-m,r.x1+m])for(const y of[r.y0-m,r.y1+(r.f?m*.35:m)])for(const z of[0,r.f?1.8:WH])o.push(V(x,y,z));return o};
  const tmp=new THREE.PerspectiveCamera(),pv=new THREE.Vector3(),rt=new THREE.Vector3(),up=new THREE.Vector3(),dir=new THREE.Vector3();
  function fit(pts,az,pol,margin){
    tmp.fov=camera.fov;tmp.aspect=camera.aspect;tmp.near=1;tmp.far=300;tmp.updateProjectionMatrix();
    const t=new THREE.Vector3();pts.forEach(p=>t.add(p));t.multiplyScalar(1/pts.length);
    dir.setFromSphericalCoords(1,pol,az);let d=40;
    for(let k=0;k<8;k++){
      tmp.position.copy(t).addScaledVector(dir,d);tmp.lookAt(t);tmp.updateMatrixWorld();
      let x0=1e9,x1=-1e9,y0=1e9,y1=-1e9;for(const p of pts){pv.copy(p).project(tmp);x0=Math.min(x0,pv.x);x1=Math.max(x1,pv.x);y0=Math.min(y0,pv.y);y1=Math.max(y1,pv.y)}
      const hh=d*Math.tan(THREE.MathUtils.degToRad(tmp.fov/2)),hw=hh*tmp.aspect;
      rt.setFromMatrixColumn(tmp.matrixWorld,0);up.setFromMatrixColumn(tmp.matrixWorld,1);
      t.addScaledVector(rt,(x0+x1)/2*hw).addScaledVector(up,(y0+y1)/2*hh);
      d*=Math.max((x1-x0)/2/margin[0],(y1-y0)/2/margin[1])}
    return{t,d}}

  let mode='all',sel=GX.cur,hov=-1,tw=null,W=1,H=1,intro=null;
  const easeOut=k=>1-Math.pow(1-k,4);
  function fly(v,instant){
    const az=controls.getAzimuthalAngle(),pol=controls.getPolarAngle();
    if(instant||GX.still){tw=null;controls.enabled=true;controls.target.copy(v.t);camera.position.copy(v.t).addScaledVector(dir.setFromSphericalCoords(1,pol,az),v.d);controls.update();invalidate();return}
    tw={t0:performance.now(),dur:1150,ft:controls.target.clone(),tt:v.t,fd:camera.position.distanceTo(controls.target),td:v.d};controls.enabled=false;invalidate()}
  const overView=()=>{const ph=W<640||H<420;/* phones, and phones turned sideways (short map): keep room above the back wall for the name pills */return fit(ph?OVRP:OVR,controls.getAzimuthalAngle(),controls.getPolarAngle(),ph?[.95,.96]:[.93,.88])};
  const roomView=i=>fit(roomPts(i),controls.getAzimuthalAngle(),controls.getPolarAngle(),[.95,.9]);

  /* ---------- the guide's walk (same route rules as the drawing) ---------- */
  let hx=12.6,hy=5,walkQ=[],phase=0,face=-Math.PI/2,faceT=face;
  const inRoom=inRoomP;
  function route(k){const r=RM[k],p=[],c=inRoom(hx,hy);
    if(c===k&&!walkQ.length)return[];
    if(c>=0){const q=RM[c];p.push({x:q.cx,y:q.f?6.3:3.7},{x:q.cx,y:q.f?5.7:4.3},{x:q.cx,y:5})}
    else if(hx>12)p.push({x:12.4,y:5});else p.push({x:hx,y:5});
    p.push({x:r.cx,y:5},{x:r.cx,y:r.f?5.7:4.3},{x:r.cx,y:r.f?6.55:3.65});return p}
  function walkTo(k,instant){const p=route(k);if(!p.length)return;
    if(instant||GX.still){const d=p[p.length-1];hx=d.x;hy=d.y;walkQ=[];faceCam(true);needShadow=true;placeGuide(0);return}
    walkQ=p;invalidate()}
  function faceCam(now){faceT=Math.atan2(camera.position.x-(hx-6),camera.position.z-(hy-5));if(now)face=faceT}
  function placeGuide(t){const ri=inRoom(hx,hy),lift=ri>=0?rooms[ri].lift:0;guide.position.copy(V(hx,hy,FT+lift));guide.rotation.y=face}
  function stepWalk(dt){
    phase+=dt;let dist=2.7*dt;
    while(dist>0&&walkQ.length){const w=walkQ[0],dx=w.x-hx,dy=w.y-hy,l=Math.hypot(dx,dy);
      if(l>1e-4)faceT=Math.atan2(dx,dy);
      if(l<=dist){hx=w.x;hy=w.y;dist-=l;walkQ.shift()}else{hx+=dx/l*dist;hy+=dy/l*dist;dist=0}}
    const b=Math.abs(Math.sin(phase*9));gbody.position.y=b*.07;gbody.rotation.z=Math.sin(phase*9)*.07;
    feet[0].position.z=Math.sin(phase*9)*.07;feet[1].position.z=-Math.sin(phase*9)*.07;arms.forEach((g,i)=>g.rotation.x=(i?1:-1)*Math.sin(phase*9)*.5);
    if(!walkQ.length){gbody.position.y=0;gbody.rotation.z=0;feet[0].position.z=feet[1].position.z=0;arms.forEach(g=>g.rotation.x=0);faceCam(false)}}
  function turn(dt){let d=faceT-face;d=Math.atan2(Math.sin(d),Math.cos(d));if(Math.abs(d)<.002){face=faceT;return false}face+=d*(1-Math.exp(-dt*10));return true}

  /* ---------- labels over the canvas ---------- */
  const pins=[...world.querySelectorAll('.labels .pin')],size=pins.map(()=>({w:0,h:0})),last=pins.map(()=>'');
  const anchors=ANCHOR.map(([x,y,z])=>V(x,y,z));
  function measure(){pins.forEach((b,i)=>{const n=b.firstElementChild;size[i]={w:n.offsetWidth,h:n.offsetHeight+6}})}
  function placeLabels(){
    const L=pins.map((b,i)=>{pv.copy(anchors[i]);pv.y+=rooms[i].lift;pv.project(camera);const w=size[i].w,x=(pv.x+1)/2*W;return{i,x:Math.min(Math.max(x,w/2+4),W-w/2-4),y:(1-pv.y)/2*H,w,h:size[i].h,back:pv.z>1||x<0||x>W}});/* keep a pill inside the map while its room point is on screen */
    const ob=['whole','motion','zoom'].map(id=>document.getElementById(id)).filter(e=>e&&!e.hidden&&e.parentNode===world).map(e=>({x:e.offsetLeft+e.offsetWidth/2,y:e.offsetTop+e.offsetHeight,w:e.offsetWidth,h:e.offsetHeight}));/* a pill under a corner button is hidden */
    const order=[...L].sort((a,b)=>b.y-a.y),done=[];
    for(const a of order){for(let n=0;n<6;n++){let moved=false;
        for(const b of done){if(Math.abs(a.x-b.x)<(a.w+b.w)/2+4&&a.y>b.y-b.h-4&&a.y-a.h<b.y+4){a.y=b.y-b.h-4-a.h<4&&!a.dn?b.y+a.h+4:b.y-b.h-4;if(a.y>b.y)a.dn=1;moved=true}}
        if(!moved)break}
      done.push(a)}
    pinRects=[];for(const a of L){const off=a.back||a.x-a.w/2<4||a.x+a.w/2>W-4||a.y-a.h<4||a.y>H-2||ob.some(b=>Math.abs(a.x-b.x)<(a.w+b.w)/2+2&&a.y>b.y-b.h-2&&a.y-a.h<b.y+2);
      const s=`translate(${a.x.toFixed(1)}px,${a.y.toFixed(1)}px) translate(-50%,-100%)`+(off?'|off':'');
      if(!off)pinRects.push(a);if(s!==last[a.i]){last[a.i]=s;pins[a.i].style.transform=s.split('|')[0];pins[a.i].classList.toggle('off',off)}}}
  let pinRects=[];

  /* ---------- spots (one button per group of pages, shown in the open room) and the speech bubble ---------- */
  const labelsEl=world.querySelector('.labels'),escH=t=>String(t).replace(/&/g,'&amp;').replace(/</g,'&lt;');
  const spots=[];GX.P.forEach((p,i)=>(p.spots||[]).forEach((s,k)=>{const b=document.createElement('button');b.type='button';b.className='spot';b.hidden=true;
    b.dataset.i=i;b.dataset.s=k;b.style.setProperty('--pc',p.ink);b.innerHTML=`<span>${escH(s.name)}</span><em>${s.pages.length}</em>`;
    b.setAttribute('aria-label',`${s.name}, ${s.pages.length} page${s.pages.length>1?'s':''}: ${s.sub}`);labelsEl.appendChild(b);
    spots.push({b,i,k,a:V(s.at[0],s.at[1],s.at[2]),w:0,h:0,last:''})}));
  const spotMat=new THREE.MeshBasicMaterial();
  spots.forEach(o=>{const s=GX.P[o.i].spots[o.k],z=Math.max(.6,s.at[2]),b=new THREE.Mesh(new THREE.BoxGeometry(1.1,z,1.1),spotMat);b.visible=false;
    b.position.copy(V(s.at[0],s.at[1],z/2));rooms[o.i].grp.add(b);addObj(b,o.i,`${s.name}: ${s.pages.length} page${s.pages.length>1?'s':''}`,()=>GX.spot(o.i,o.k,false),{onlySel:true})});
  const bub=document.createElement('p');bub.className='bubble';bub.setAttribute('aria-hidden','true');labelsEl.appendChild(bub);let bubLast='';
  function showSpots(){spots.forEach(o=>{const on=mode==='room'&&o.i===sel;if(o.b.hidden===on){o.b.hidden=!on;o.last=''}});if(typeof sparkSet==='function')sparkSet();invalidate()}
  function placeSpots(){
    const placed=[];const pr=pinRects.map(r=>({x:r.x,y:r.y,w:r.w,h:r.h}));
    for(const o of spots){if(o.b.hidden)continue;if(!o.w){o.w=o.b.offsetWidth;o.h=o.b.offsetHeight}
      pv.copy(o.a);pv.y+=rooms[o.i].lift;pv.project(camera);const x=(pv.x+1)/2*W;let y=(1-pv.y)/2*H-6;
      for(let n=0;n<5;n++){const q=placed.concat(pr).find(b=>Math.abs(x-b.x)<(o.w+b.w)/2+4&&Math.abs(y-b.y)<(o.h+b.h)/2+4);if(!q)break;y=q.y-q.h-6}
      const off=pv.z>1||x<o.w/2||x>W-o.w/2||y<o.h||y>H;if(!off)placed.push({x,y,w:o.w,h:o.h});
      const t=`translate(${x.toFixed(1)}px,${y.toFixed(1)}px) translate(-50%,-100%)`+(off?'|off':'');
      if(t!==o.last){o.last=t;o.b.style.transform=t.split('|')[0];o.b.style.visibility=off?'hidden':''}}
    if(bub.textContent){pv.copy(guide.position);pv.y+=HEAD;pv.project(camera);const x=(pv.x+1)/2*W,yT=(1-pv.y)/2*H,bw=bub.offsetWidth,bh=bub.offsetHeight;
      pv.copy(guide.position);pv.project(camera);const yF=(1-pv.y)/2*H+bh+10;
      const zr=document.getElementById('zoom');
      const hit=(l,y)=>{let a=0;for(const r of placed.concat(pinRects)){const ox=Math.min(l+bw,r.x+r.w/2)-Math.max(l,r.x-r.w/2),oy=Math.min(y,r.y)-Math.max(y-bh,r.y-r.h);if(ox>0&&oy>0)a+=ox*oy}
        if(y-bh<12||y>H-50)a+=bw*bh;return a};
      let best=null;for(const[l,f,y]of[[x-14,0,yT],[x-bw+14,1,yT],[x-bw/2,0,yT],[x-14,2,yF],[x-bw+14,3,yF]]){
        const zw=zr&&y>zr.offsetTop-10&&y-bh<zr.offsetTop+zr.offsetHeight+10?zr.offsetWidth+22:6,c=Math.min(Math.max(l,6),W-bw-zw),sc=hit(c,y);if(!best||sc<best.sc-1)best={c,f,y,sc}}
      const cx=best.c,y=best.y,off=pv.z>1||y<bh+6||y>H;
      const t=`translate(${cx.toFixed(1)}px,${y.toFixed(1)}px) translate(0,-100%)`+(off?'|off':'')+'|'+best.f;
      if(t!==bubLast){bubLast=t;bub.style.transform=t.split('|')[0];bub.classList.toggle('off',off);bub.classList.toggle('flip',best.f===1||best.f===3);bub.classList.toggle('below',best.f>1)}}}
  function standAt(i,k){const s=GX.P[i].spots[k],r=RM[i],cx=(r.x0+r.x1)/2,cy=(r.y0+r.y1)/2;let dx=cx-s.at[0],dy=cy-s.at[1];const l=Math.hypot(dx,dy)||1;
    return{x:Math.min(Math.max(s.at[0]+dx/l*.8,r.x0+.45),r.x1-.45),y:Math.min(Math.max(s.at[1]+dy/l*.8,r.y0+.5),r.y1-.5)}}

  /* ---------- hover and pick ---------- */
  const ray=new THREE.Raycaster(),nd=new THREE.Vector2();
  function pick(e){const r=cv.getBoundingClientRect();nd.set((e.clientX-r.left)/r.width*2-1,-(e.clientY-r.top)/r.height*2+1);ray.setFromCamera(nd,camera);
    const h=ray.intersectObjects(picks,false)[0];return h?h.object.userData.i:-1}
  function setHover(i){if(i===hov)return;hov=i;pins.forEach((b,k)=>b.classList.toggle('hov',k===i));world.classList.toggle('hot',i>=0);invalidate()}
  let down=null;
  cv.addEventListener('pointerdown',e=>{down={x:e.clientX,y:e.clientY,t:performance.now()}});
  /* tappable things: a real object wins over a spot box; spot boxes only count in the open room */
  function pickObj(){const hs=ray.intersectObjects(objMeshes,false);let spotHit=null;
    for(const h of hs){const o=OBJ[h.object.userData.obj];if(!o.onlySel)return o;if(!spotHit&&mode==='room'&&o.i===sel)spotHit=o}return spotHit}
  const otip=document.createElement('p');otip.className='otip';otip.setAttribute('aria-hidden','true');labelsEl.appendChild(otip);
  let hovObj=null;
  function setObjHover(o,e){if(o!==hovObj){if(hovObj)hovObj.mats.forEach(m=>{m.emissive.set('#000');m.emissiveIntensity=1});hovObj=o;
      if(o){o.mats.forEach(m=>{m.emissive.set('#FFC56E');m.emissiveIntensity=.28});otip.textContent=o.label}else otip.textContent='';invalidate()}
    if(o&&e){const r=world.getBoundingClientRect();otip.style.transform=`translate(${Math.min(e.clientX-r.left+14,W-otip.offsetWidth-6)}px,${Math.max(e.clientY-r.top-38,4)}px)`}}
  cv.addEventListener('pointerup',e=>{if(!down)return;const m=Math.hypot(e.clientX-down.x,e.clientY-down.y),q=performance.now()-down.t;down=null;
    if(m<7&&q<700){const i=pick(e),o=pickObj();if(o){o.act();return}if(i>=0)GX.show(i,false)}});
  cv.addEventListener('pointermove',e=>{if(e.pointerType==='mouse'&&!e.buttons){const i=pick(e),o=pickObj();setObjHover(o,e);setHover(o?-1:i);world.classList.toggle('hot',!!o||i>=0)}});
  cv.addEventListener('pointerleave',()=>{setHover(-1);setObjHover(null)});

  /* ---------- render on demand ---------- */
  let raf=0,lastT=0,onscreen=true,shown=!document.hidden,needShadow=true,ready=false,warm=true;
  function invalidate(){if(!raf&&!GX.dead&&!warm)raf=requestAnimationFrame(frame)}
  function lifts(dt){let busy=false;const k=GX.still?1:1-Math.exp(-dt*12);
    rooms.forEach((r,i)=>{const tl=(i===sel?.04:0)+(i===hov?.05:0),tg=i===sel?.55:i===hov?.2:0;
      r.lift+=(tl-r.lift)*k;r.glow+=(tg-r.glow)*k;if(Math.abs(tl-r.lift)<1e-4)r.lift=tl;else busy=true;if(Math.abs(tg-r.glow)<1e-3)r.glow=tg;else busy=true;
      r.grp.position.y=r.lift;r.fm.emissiveIntensity=r.glow;r.ring.visible=r.glow>.01;r.ring.material.opacity=Math.min(1,r.glow*1.5)*ringPulse});return busy}
  let hop=0,ringPulse=1;const FX=[];
  function ambient(t,dt){
    for(const c of clouds){c.position.x+=dt*c.userData.v;if(c.position.x>17)c.position.x=-17}
    for(const g of SW){g.rotation.z=Math.sin(t*1.3+g.userData.ph)*.045;g.rotation.x=Math.cos(t*1.1+g.userData.ph)*.03}
    if(!walkQ.length&&hop){const k=(performance.now()-hop)/900;if(k<1)gbody.position.y=Math.abs(Math.sin(k*Math.PI*3))*.09*(1-k);else{hop=0;gbody.position.y=0}}
    if(!walkQ.length){gbody.scale.y=1+Math.sin(t*2.4)*.018;sprout.rotation.z=Math.sin(t*1.3)*.06;arms.forEach((g,i)=>g.rotation.z=g.userData.s*(Math.sin(t*2.2+i*1.6)*.12))}
    const bl=(t%4.3)<.13;eyes.forEach(e=>e.scale.y=bl?.12:1);
    ringPulse=.75+.25*Math.sin(t*3);rooms.forEach(r=>{if(r.ring.visible)r.ring.material.opacity=Math.min(1,r.glow*1.5)*ringPulse});
    for(const f of FX)f(t,dt)}
  function frame(now){raf=0;if(GX.dead)return;
    const dt=lastT?Math.min(.5,(now-lastT)/1000):1/60;/* time-based, so slow devices still finish the walk on time */lastT=now;let busy=false;
    if(tw){const k=Math.min(1,(now-tw.t0)/tw.dur),e=easeOut(k);dir.copy(camera.position).sub(controls.target).normalize();
      controls.target.lerpVectors(tw.ft,tw.tt,e);camera.position.copy(controls.target).addScaledVector(dir,tw.fd+(tw.td-tw.fd)*e);
      if(k>=1){tw=null;controls.enabled=true}busy=true}
    if(intro){const k=Math.max(0,Math.min(1,(now-intro.t0)/intro.dur)),e=k<.5?4*k*k*k:1-Math.pow(-2*k+2,3)/2,v=intro.to;
      controls.target.copy(v.t);camera.position.copy(v.t).addScaledVector(dir.setFromSphericalCoords(1,intro.p0+(intro.p1-intro.p0)*e,intro.a0+(intro.a1-intro.a0)*e),v.d*(intro.k0+(1-intro.k0)*e));camera.lookAt(v.t);
      if(k>=1){intro=null;controls.enabled=true;controls.update()}busy=true}
    else if(controls.update())busy=true;
    if(walkQ.length){stepWalk(dt);busy=true;needShadow=true}
    if(turn(dt))busy=true;
    if(lifts(dt)){busy=true;needShadow=true}
    placeGuide();
    if(!GX.still&&onscreen&&shown){ambient(now/1000,dt);busy=true}
    if(needShadow){renderer.shadowMap.needsUpdate=true;needShadow=false}
    renderer.render(scene,camera);placeLabels();placeSpots();
    if(!ready){ready=true;world.classList.add('ready');if(intro)intro.t0=performance.now()+150}/* the swoop starts once the map is on screen, so it never jumps */
    if(busy){if(!raf)raf=requestAnimationFrame(frame)}else lastT=0}/* the controls' change event may already have asked for the next frame: never ask twice, or frames double each tick */

  /* clouds */
  const clouds=[];
  for(const[x,y,z,s,v]of[[-9,2.4,-8.3,1.1,.32],[2,3.1,-9.6,.9,.22],[11,2.0,-7.9,.75,.4]]){const K=new Kit();
    for(const[a,b,c,r]of[[0,0,0,.9],[.95,-.15,.1,.68],[-.9,-.2,.05,.62],[.3,.45,-.1,.62],[-.35,.3,.15,.5]])K.ball(6+a,5+c,b,r,'#FFFFFF',{m:'cloud',sc:[1,.82,1]});
    const c=K.mesh(M,false);c.children.forEach(m=>m.receiveShadow=false);c.position.set(x,y,z);c.scale.setScalar(s);c.userData.v=v;scene.add(c);clouds.push(c)}

  /* ---------- light and life: sunbeams, lamp glow, dust, butterflies, birds, the clinic cat, sparkles, far islands ---------- */
  const add2=(o,par=scene)=>{par.add(o);return o};
  /* sunbeams through the left windows (fake light: soft sheets plus a warm patch on the floor) */
  {const pos=[],col=[],D=[.62,.3];tc.set('#FFE6B0');
    const land=(y,h)=>[h*D[0],y+h*D[1]];
    for(const[y0,y1]of[[.7,1.7],[2.2,3.2],[6.4,7.4],[8.4,9.4]]){const hT=1.98-FT,hB=1.08-FT;
      for(const h of[hT,hB]){const a=[0,y0,h+FT],b=[0,y1,h+FT],l0=land(y0,h),l1=land(y1,h),c=[l1[0],l1[1],FT+.01],d=[l0[0],l0[1],FT+.01];
        [[a,.34],[b,.34],[c,0],[a,.34],[c,0],[d,0]].forEach(([q,al])=>{pos.push(q[0]-6,q[2],q[1]-5);col.push(tc.r,tc.g,tc.b,al)})}}
    const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));g.setAttribute('color',new THREE.Float32BufferAttribute(col,4));
    add2(new THREE.Mesh(g,new THREE.MeshBasicMaterial({vertexColors:true,transparent:true,depthWrite:false,blending:THREE.AdditiveBlending,side:THREE.DoubleSide})));
    const st=softRect();
    for(const[y0,y1]of[[.7,1.7],[2.2,3.2],[6.4,7.4],[8.4,9.4]]){const hT=1.98-FT,hB=1.08-FT,P=[land(y0,hB),land(y1,hB),land(y1,hT),land(y0,hT)];
      const q=new THREE.BufferGeometry(),v=[];for(const k of[0,1,2,0,2,3])v.push(P[k][0]-6,FT+.008,P[k][1]-5);
      q.setAttribute('position',new THREE.Float32BufferAttribute(v,3));q.setAttribute('uv',new THREE.Float32BufferAttribute([0,0,1,0,1,1,0,0,1,1,0,1],2));
      const ri=inRoomP((P[0][0]+P[2][0])/2,(P[0][1]+P[2][1])/2),m=new THREE.Mesh(q,new THREE.MeshBasicMaterial({map:st,color:'#FFD796',transparent:true,opacity:.55,depthWrite:false,blending:THREE.AdditiveBlending,side:THREE.DoubleSide}));
      m.renderOrder=3;(ri>=0?rooms[ri].grp:scene).add(m)}}
  /* warm glow around lamps */
  const gtex=glowTex(false),stex=glowTex(true);
  const halos=[[.45,1.6,F+1.43,.9,'#FFD68A',6],[13.25,6.3,1.88,.9,'#FFE2A0',-1],[10.03,9.05,F+1.3,.55,'#BFEFFF',0],[3.3,5.97,F+1.05,.5,'#BFEFFF',5]].map(([x,y,z,sz,c,ri])=>{
    const sp=new THREE.Sprite(new THREE.SpriteMaterial({map:gtex,color:c,transparent:true,opacity:.55,depthWrite:false,blending:THREE.AdditiveBlending}));sp.scale.setScalar(sz);sp.position.copy(V(x,y,z));add2(sp,ri>=0?rooms[ri].grp:scene);sp.userData.ph=rnd()*6;return sp});
  FX.push(t=>halos.forEach(h=>h.material.opacity=.45+.1*Math.sin(t*1.7+h.userData.ph)));
  /* dust in the sunlight indoors, pollen over the grass outside */
  {const N=150,base=new Float32Array(N*3),pos=new Float32Array(N*3),ph=new Float32Array(N);
    for(let k=0;k<N;k++){let x,y,z;if(k<100){x=.3+rnd()*11.4;y=.3+rnd()*9.4;z=.45+rnd()*1.9}else{do{x=-1.6+rnd()*15.2;y=-1.6+rnd()*13.2}while(x>-.3&&x<12.3&&y>-.3&&y<10.3);z=.15+rnd()*.9}
      base.set([x-6,z,y-5],k*3);ph[k]=rnd()*6.28}
    pos.set(base);const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.BufferAttribute(pos,3));
    const pts=add2(new THREE.Points(g,new THREE.PointsMaterial({map:gtex,color:'#FFF1CC',size:.07,sizeAttenuation:true,transparent:true,opacity:.75,depthWrite:false,blending:THREE.AdditiveBlending})));
    FX.push(t=>{for(let k=0;k<N;k++){const q=ph[k];pos[k*3]=base[k*3]+Math.sin(t*.31+q)*.22;pos[k*3+1]=base[k*3+1]+Math.sin(t*.23+q*2)*.14;pos[k*3+2]=base[k*3+2]+Math.cos(t*.27+q)*.22}g.attributes.position.needsUpdate=true})}
  /* butterflies over the flowers */
  {const wingG=new THREE.CircleGeometry(.055,10);wingG.scale(1,1.25,1);
    [[-1.2,7.6,'#F29BB0'],[13.2,1.9,'#F7D35C'],[4.6,11.3,'#9FD8F2']].forEach(([cx,cy,c],n)=>{const b=new THREE.Group(),wm=new THREE.MeshStandardMaterial({color:c,roughness:.6,side:THREE.DoubleSide});
      const w=[-1,1].map(sd=>{const piv=new THREE.Group(),m=new THREE.Mesh(wingG,wm);m.position.x=sd*.05;m.rotation.x=-Math.PI/2;piv.add(m);b.add(piv);return piv});
      const body=new THREE.Mesh(new THREE.CapsuleGeometry(.01,.06,3,6),mm0('#4A3A30'));body.rotation.x=Math.PI/2;b.add(body);add2(b);
      FX.push(t=>{const a=t*.55+n*2.1,x=cx+Math.cos(a)*.75+Math.sin(a*2.3)*.2,y=cy+Math.sin(a*1.3)*.55,h=.45+Math.sin(t*1.9+n)*.18;
        b.position.copy(V(x,y,h));b.rotation.y=-a+Math.PI/2;const f=.35+1.0*Math.abs(Math.sin(t*15+n));w[0].rotation.z=f;w[1].rotation.z=-f})})}
  /* birds gliding high above */
  {const bg=new THREE.BufferGeometry();bg.setAttribute('position',new THREE.Float32BufferAttribute([0,0,-.06,-.22,.03,.05,0,0,.04, 0,0,-.06,0,0,.04,.22,.03,.05],3));bg.computeVertexNormals();
    const bm=new THREE.MeshBasicMaterial({color:'#3E5663',side:THREE.DoubleSide});
    [[0,-15,5.6,.9],[.35,-16.5,6.1,.9],[.7,-15.6,6.6,.9]].forEach(([p0,z,h,v],n)=>{const b=add2(new THREE.Mesh(bg,bm));b.scale.setScalar(1.4);
      FX.push(t=>{const k=((t*v*.05+p0*.1)%1+1)%1,x=-22+k*44;b.position.set(x+n*.5,h+Math.sin(t*.7+n)*.25,z);b.rotation.y=-Math.PI/2;b.scale.y=1.4*(1+Math.sin(t*6+n*1.7)*.6)})})}
  /* the clinic cat, asleep on the family sofa */
  {const cat=new THREE.Group(),fur=mm0('#E9A35F'),fur2=mm0('#F6D7AE'),ink=mm0('#3B2B22'),bd=new THREE.Group();cat.add(bd);
    const m=(geo,mat,x,y,z,par=bd)=>{const o=new THREE.Mesh(geo,mat);o.position.set(x,y,z);o.castShadow=true;par.add(o);return o};
    m(new THREE.SphereGeometry(.16,20,14),fur,0,.07,0).scale.set(1.25,.55,1);
    m(new THREE.SphereGeometry(.1,18,12),fur,-.17,.09,.06).scale.set(1,.85,1);
    m(new THREE.SphereGeometry(.055,12,8),fur2,-.22,.07,.1).scale.set(1,.7,.8);
    for(const sd of[-1,1]){m(new THREE.ConeGeometry(.035,.07,8),fur,-.17+sd*.05,.18,.04).rotation.z=sd*.3;
      m(new THREE.TorusGeometry(.016,.005,4,8,Math.PI),ink,-.21+sd*.035,.1,.135).rotation.z=Math.PI}
    const tail=m(new THREE.TorusGeometry(.17,.03,8,20,Math.PI*1.1),fur,.02,.04,0);tail.rotation.x=Math.PI/2;tail.rotation.z=.3;
    for(const k of[0,1,2])m(new THREE.BoxGeometry(.02,.01,.18),mm0('#D88A47'),.05+k*.06,.135-.012*k,0).rotation.y=.1;
    cat.position.copy(V(4.62,8.45,F+.46));cat.rotation.y=-.5;rooms[4].grp.add(cat);
    FX.push(t=>{bd.scale.y=1+Math.sin(t*1.6)*.035;bd.scale.x=1+Math.sin(t*1.6)*.012});
    addObj(cat,4,'The cat, fast asleep',()=>{if(sel!==4)GX.show(4,false);setTimeout(()=>api.say('Shh. The cat is asleep. Everything else in this room is for families and carers.'),GX.still?0:50)})}
  /* sparkles over the things you can tap in the open room */
  const sparks=[];
  {const mkS=(i,x,y,z)=>{const sp=new THREE.Sprite(new THREE.SpriteMaterial({map:stex,color:'#FFE7A3',transparent:true,opacity:.9,depthWrite:false,blending:THREE.AdditiveBlending}));
      sp.scale.setScalar(.32);sp.position.copy(V(x,y,z));sp.visible=false;sp.userData={i,ph:rnd()*6.28};rooms[i].grp.add(sp);sparks.push(sp)};
    const bx=new THREE.Box3(),c=new THREE.Vector3();
    OBJ.forEach(o=>{if(o.onlySel||o.noSpark)return;bx.setFromObject(o.g);if(bx.isEmpty())return;bx.getCenter(c);
      mkS(o.i,c.x+6,c.z+5,bx.max.y+.12-rooms[o.i].grp.position.y)});
    mkS(1,4.75,.3,F+1.82);mkS(2,7.3,.4,F+1.72);mkS(2,8.7,.4,F+1.72)}
  FX.push(t=>sparks.forEach(sp=>{if(!sp.visible)return;const k=(Math.sin(t*2.2+sp.userData.ph)+1)/2;sp.material.opacity=.35+.6*k;sp.scale.setScalar(.2+.16*k);sp.material.rotation=t*.6+sp.userData.ph}));
  function sparkSet(){sparks.forEach(sp=>sp.visible=mode==='room'&&sp.userData.i===sel)}
  /* far floating islands and clouds below, so the clinic floats in the sky */
  {for(const[x,y,z,sc]of[[-13.5,-3.4,-9.5,.8],[12.5,-4.2,-11,.62],[-15.5,-5.2,5,.55],[16,-4.6,-1,.5]]){const K=new Kit();
      K.put(rbox(2.4,.3,2,.18,2).translate(6,-.15,5),GRASS);K.put(rbox(2.2,.55,1.8,.2,2).translate(6,-.55,5),SOIL);
      K.put(new THREE.ConeGeometry(1,1.5,7).rotateX(Math.PI).translate(6,-1.5,5),ROCK);
      K.cyl(6.3,4.8,.06,0,.55,'#8A6A4C',{s:8});K.ball(6.3,4.8,.85,.42,LEAF);K.ball(6.6,4.95,.7,.28,LEAF2);K.ball(5.4,5.4,.18,.25,LEAF3,{sc:[1,.8,1]});
      const g=K.mesh(M,false);g.position.set(x,y,z);g.scale.setScalar(sc);g.userData={y,ph:rnd()*6};add2(g);
      FX.push(t=>g.position.y=g.userData.y+Math.sin(t*.5+g.userData.ph)*.12)}
    for(const[x,y,z,s,v]of[[-11,-3.6,7,1.4,.12],[10,-4.2,9,1.6,.09],[0,-4.8,11,1.3,.15],[-6,-3.9,-11,1.2,.1]]){const K=new Kit();
      for(const[a,b,c,r]of[[0,0,0,.9],[.95,-.15,.1,.68],[-.9,-.2,.05,.62],[.3,.45,-.1,.62]])K.ball(6+a,5+c,b,r,'#FFFFFF',{m:'cloud',sc:[1,.7,1]});
      const c=K.mesh(M,false);c.children.forEach(m=>m.receiveShadow=false);c.position.set(x,y,z);c.scale.setScalar(s);c.userData.v=v;scene.add(c);clouds.push(c)}}

  /* sizes, visibility */
  function resize(){const r=world.getBoundingClientRect();W=Math.max(1,Math.round(r.width));H=Math.max(1,Math.round(r.height));
    renderer.setPixelRatio(Math.min(devicePixelRatio||1,W<700?1.5:2));renderer.setSize(W,H,false);camera.aspect=W/H;camera.updateProjectionMatrix();
    const o=overView();controls.maxDistance=o.d*1.15;measure();last.fill('');
    const v=mode==='room'&&sel>=0?roomView(sel):o;if(intro)intro.to=v;else fly(v,true)}
  new ResizeObserver(()=>resize()).observe(world);
  new IntersectionObserver(es=>{onscreen=es[es.length-1].isIntersecting;if(onscreen)invalidate()}).observe(world);
  document.addEventListener('visibilitychange',()=>{shown=!document.hidden;if(shown)invalidate()});
  if(document.fonts)document.fonts.ready.then(()=>{measure();last.fill('');invalidate()});
  controls.addEventListener('change',invalidate);
  controls.addEventListener('start',()=>{if(tw){tw=null;controls.enabled=true}if(intro){intro=null}invalidate()});
  function away(){if(mode!=='all')return;const o=overView(),d=camera.position.distanceTo(controls.target);GX.mode(Math.abs(d-o.d)/o.d>.1||controls.target.distanceTo(o.t)>.6?'free':'all')}
  controls.addEventListener('end',()=>setTimeout(away,350));
  function zoomBy(f){const d=camera.position.distanceTo(controls.target),nd=Math.min(controls.maxDistance,Math.max(controls.minDistance,d*f));
    if(Math.abs(nd-d)<.01)return;fly({t:controls.target.clone(),d:nd},false);setTimeout(away,GX.still?0:1200)}

  camera.position.copy(new THREE.Vector3().setFromSphericalCoords(40,world.getBoundingClientRect().width<640?.74:POL,AZ));/* phones look from higher up, so the plan fills the tall frame */controls.target.set(0,0,0);controls.update();
  resize();
  faceCam(true);placeGuide();
  if(sel>=0){mode='room';walkTo(sel,true);fly(roomView(sel),true);GX.mode('room');showSpots()}
  else if(!GX.still){const o=overView();intro={t0:performance.now()+150,dur:1000,to:o,a0:AZ+.62,a1:controls.getAzimuthalAngle(),p0:.64,p1:controls.getPolarAngle(),k0:1.75};controls.enabled=false}
  bub.classList.toggle('warn',GX.lastKind==='warn');bub.textContent=GX.lastSay||'';/* no opening line: the welcome box beside the map already says it */
  /* get every shader ready before the first picture. Browsers that can (such as Chrome and Edge) build them side by side in the background,
     which is quicker and keeps the page responsive; other browsers draw at once, as before. After 4 seconds the map draws anyway, in case a browser never says it is done. */
  {const go=()=>{if(!warm)return;warm=false;RB.clear();invalidate()};setTimeout(go,4000);
    if(renderer.extensions.has('KHR_parallel_shader_compile'))try{renderer.compileAsync(scene,camera).then(go,go)}catch(e){go()}else go()}

  const api={
    select(i,instant){if(intro){intro=null;controls.enabled=true}sel=i;mode='room';GX.mode('room');fly(roomView(i),instant);walkTo(i,instant);showSpots();invalidate()},
    overview(instant){if(intro){intro=null;controls.enabled=true}mode='all';GX.mode('all');fly(overView(),instant);showSpots()},
    spot(i,k){const p=standAt(i,k);if(GX.still){hx=p.x;hy=p.y;walkQ=[];faceCam(true);needShadow=true}else if(inRoom(hx,hy)===i&&!walkQ.length)walkQ=[p];else walkQ.push(p);invalidate()},
    say(t,kind){bub.textContent=t;bub.classList.toggle('warn',kind==='warn');bubLast='';if(kind==='warn'){hop=performance.now()}invalidate()},
    hover(i){setHover(i)},
    setStill(v){controls.enableDamping=!v;if(v){if(walkQ.length){const d=walkQ[walkQ.length-1];hx=d.x;hy=d.y;walkQ=[];faceCam(true);needShadow=true}
        if(tw){controls.target.copy(tw.tt);camera.position.copy(tw.tt).addScaledVector(dir.copy(camera.position).sub(tw.ft).normalize(),tw.td);tw=null;controls.enabled=true}
        gbody.position.y=0;gbody.rotation.z=0;gbody.scale.y=1}
      invalidate()},
    zoom(f){if(intro){intro=null;controls.enabled=true}zoomBy(f)},
    idle(){return ready&&!tw&&!walkQ.length&&!intro}
  };
  return api;
}
