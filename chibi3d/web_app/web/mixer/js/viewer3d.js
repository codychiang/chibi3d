/* 3D 預覽（three.js 0.147，第一次需要時才從 CDN 載入）。需要 app.js。 */
/* ---------- 3D preview ---------- */
const V={ready:null,r:null,scene:null,cam:null,ctl:null,obj:null,mode:'pred',cmp:false,hl:false,raf:0,dirty:false,cache:new WeakMap(),err:''};
const loadScript=u=>new Promise((res,rej)=>{const s=document.createElement('script');s.src=u;s.onload=res;s.onerror=()=>rej(new Error('無法載入 3D 元件，請確認有網路'));document.head.append(s)});
function vmsg(t){const m=$('#vmsg');m.hidden=!t;m.textContent=t||''}
function init3D(){
 if(V.ready)return V.ready;
 V.ready=(async()=>{
  if(!window.THREE){await loadScript(MX.base+'vendor/three.min.js');await loadScript(MX.base+'vendor/OrbitControls.js')}
  const T=THREE,fig=$('#vfig');let r;
  try{r=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true})}catch(e){throw new Error('這個瀏覽器無法顯示 3D（WebGL 無法使用），其他功能照常')}
  r.setPixelRatio(Math.min(2,devicePixelRatio||1));fig.prepend(r.domElement);
  const scene=new T.Scene(),cam=new T.PerspectiveCamera(35,1,.1,1e5);scene.add(cam);
  /* 兩盞燈加起來約 1：正面受光處等於耗材的顏色 (超過 1 會過亮、變色) */
  scene.add(new T.HemisphereLight(0xffffff,0x969696,.68));const d=new T.DirectionalLight(0xffffff,.38);d.position.set(1.2,2,3);cam.add(d);
  const ctl=new T.OrbitControls(cam,r.domElement);ctl.enablePan=true;ctl.addEventListener('change',req);
  Object.assign(V,{r,scene,cam,ctl});
  const size=()=>{const w=fig.clientWidth,h=fig.clientHeight;if(!w||!h)return;r.setSize(w,h,false);cam.aspect=w/h;cam.updateProjectionMatrix();req()};
  V.ro=new ResizeObserver(size);V.ro.observe(fig);size();
  const bg=()=>{r.setClearColor(new T.Color(getComputedStyle(fig).backgroundColor));req()};bg();
  V.mo=new MutationObserver(bg);V.mo.observe(MX.host,{attributes:true,attributeFilter:['data-theme','class','style']});
  try{matchMedia('(prefers-color-scheme: dark)').addEventListener('change',bg)}catch(e){}
  return true})();
 V.ready.catch(e=>{V.err=e.message;vmsg(e.message)});
 return V.ready;
}
function req(){if(V.r&&!V.raf)V.raf=requestAnimationFrame(()=>{V.raf=0;if(V.dirty){V.dirty=false;recolor()}V.r.render(V.scene,V.cam)})}
function upd3D(){V.dirty=true;req()}
async function show3D(fit){
 try{await init3D()}catch(e){return}
 const T=THREE,d=doc;
 /* 800 萬個三角形以上可能讓瀏覽器記憶體不夠：不自動顯示，使用者按「載入 3D 預覽」才建 */
 if(d.mesh&&d.mesh.count>8e6&&!d.mesh.go){if(V.obj){V.scene.remove(V.obj.o);V.obj=null}
  vmsg('');const m=$('#vmsg');m.hidden=false;
  m.innerHTML=`<div>這個模型有 ${d.mesh.count.toLocaleString()} 個三角形，非常大，顯示時瀏覽器可能變慢或記憶體不夠，所以沒有自動顯示。<br>要看 3D 預覽請按下面的按鈕（不看也可以照常調顏色、匯出）。<br><br><button class="btn pri" id="vgo">載入 3D 預覽</button></div>`;
  $('#vgo').onclick=()=>{d.mesh.go=true;show3D(true)};req();return}
 let o=V.cache.get(d),big=false;
 /* 30 萬個三角形以上：顯示「載入 3D 預覽」對話框和進度，分段建模型 (每段之後讓畫面更新進度條) */
 if(!o&&d.mesh&&d.mesh.count>3e5){big=true;if(V.obj){V.scene.remove(V.obj.o);V.obj=null}vmsg('');
  const lab=`載入 3D 預覽…（${d.mesh.count.toLocaleString()} 個三角形）`;
  if(!d.mesh.bp)d.mesh.bp=buildMeshAsync(T,d.mesh,p=>busy(lab,.02+.86*p));  /* 同一份模型只建一次 (建的時候又呼叫 show3D 就等同一個) */
  try{o=await d.mesh.bp}catch(e){busy(false);vmsg('3D 預覽載入失敗：'+(e.message||e));return}
  if(doc!==d){return}V.cache.set(d,o);busy('顯示 3D 預覽…',.92);await paintTick()}
 if(!o){o=d.mesh?buildMesh(T,d.mesh):buildTower(T,d);V.cache.set(d,o)}
 if(V.obj!==o){if(V.obj)V.scene.remove(V.obj.o);V.scene.add(o.o);V.obj=o;fit=true}
 vmsg('');$('#vcap').textContent=d.mesh?`${d.mesh.count.toLocaleString()} 個三角形 · 拖曳旋轉、滾輪縮放、雙擊拉近（雙擊空白處看全部）`:'範例色卡塔 · 拖曳旋轉、滾輪縮放';
 if(fit)fit3D();V.dirty=true;req();
 if(big){recolor();V.r.render(V.scene,V.cam);busy(false)}  /* 第一次畫 (資料送到顯示卡) 也算在載入裡，畫完才關對話框 */
}
function fit3D(){if(!V.obj)return;const T=THREE,box=new T.Box3().setFromObject(V.obj.o),sp=box.getBoundingSphere(new T.Sphere());
 const dist=sp.radius/Math.sin(V.cam.fov*Math.PI/360)*1.08,dir=new T.Vector3(.55,.42,1).normalize();
 V.cam.position.copy(sp.center).addScaledVector(dir,dist);V.cam.near=dist/200;V.cam.far=dist*50;V.cam.updateProjectionMatrix();
 V.ctl.target.copy(sp.center);V.ctl.minDistance=sp.radius*.3;V.ctl.maxDistance=dist*6;V.ctl.update();req()}
function slotColors(){const S=V.cmp?doc.orig:doc.slots,n=S.length,lit=new Set([sel]);
 if(!S[sel].mixed)S.forEach((s,i)=>{if(s.mixed&&s.comps.includes(sel))lit.add(i)});
 const bg=hx(toHex([...(V.r?V.r.getClearColor(new THREE.Color()).toArray().map(v=>v*255):[200,200,200])]));
 return S.map((s,i)=>{let c=hx(s.mixed&&V.mode==='pred'?mixOf(S,s):s.hex);if(V.hl&&!lit.has(i))c=c.map((v,k)=>v*.22+bg[k]*.78);return c.map(v=>v/255)})}
function recolor(){if(!V.obj)return;const C=slotColors();
 if(V.obj.kind==='mesh'){const a=V.obj.col.array,t=V.obj.tri,n=C.length;
  for(let i=0,j=0;i<t.length;i++){const c=C[t[i]<n?t[i]:0];a[j]=a[j+3]=a[j+6]=c[0];a[j+1]=a[j+4]=a[j+7]=c[1];a[j+2]=a[j+5]=a[j+8]=c[2];j+=9}
  V.obj.col.needsUpdate=true}
 else V.obj.upd(C)}
function buildMesh(T,m){const g=new T.BufferGeometry();g.setAttribute('position',new T.BufferAttribute(m.pos,3));
 const col=new T.BufferAttribute(new Float32Array(m.pos.length),3);g.setAttribute('color',col);g.computeVertexNormals();
 const mesh=new T.Mesh(g,new T.MeshStandardMaterial({vertexColors:true,roughness:.62,metalness:0}));mesh.rotation.x=-Math.PI/2;
 return {kind:'mesh',o:mesh,col,tri:m.tri}}
/* 大模型分段建：法向量自己算 (跟 computeVertexNormals 對非索引幾何的結果一樣：每個面一個法向量)，每 15 萬個三角形回報一次進度、讓畫面更新 */
const paintTick=()=>new Promise(r=>requestAnimationFrame(()=>setTimeout(r)));
async function buildMeshAsync(T,m,prog){const p=m.pos,n=m.count,nr=new Float32Array(p.length),C=150000;prog(0);await paintTick();
 for(let s=0;s<n;s+=C){const e=Math.min(n,s+C);
  for(let i=s;i<e;i++){const j=i*9,ux=p[j+3]-p[j],uy=p[j+4]-p[j+1],uz=p[j+5]-p[j+2],wx=p[j+6]-p[j],wy=p[j+7]-p[j+1],wz=p[j+8]-p[j+2];
   let x=uy*wz-uz*wy,y=uz*wx-ux*wz,z=ux*wy-uy*wx;const l=Math.hypot(x,y,z);if(l>0){x/=l;y/=l;z/=l}
   nr[j]=nr[j+3]=nr[j+6]=x;nr[j+1]=nr[j+4]=nr[j+7]=y;nr[j+2]=nr[j+5]=nr[j+8]=z}
  prog(e/n);await paintTick()}
 const g=new T.BufferGeometry();g.setAttribute('position',new T.BufferAttribute(p,3));g.setAttribute('normal',new T.BufferAttribute(nr,3));
 const col=new T.BufferAttribute(new Float32Array(p.length),3);g.setAttribute('color',col);
 const mesh=new T.Mesh(g,new T.MeshStandardMaterial({vertexColors:true,roughness:.62,metalness:0}));mesh.rotation.x=-Math.PI/2;
 return {kind:'mesh',o:mesh,col,tri:m.tri}}
function buildTower(T,d){const grp=new T.Group(),n=d.slots.length,parts=[];
 for(let i=0;i<n;i++){const cv=document.createElement('canvas');cv.width=8;cv.height=96;const tex=new T.CanvasTexture(cv);tex.magFilter=T.NearestFilter;
  const side=new T.MeshStandardMaterial({map:tex,roughness:.6,transparent:true}),top=new T.MeshStandardMaterial({roughness:.5,transparent:true});
  const m=new T.Mesh(new T.CylinderGeometry(1.6,1.6,.3,64,1),[side,top,top]);m.position.y=i*.36;grp.add(m);parts.push({cv,tex,side,top})}
 return {kind:'tower',o:grp,upd(C){const S=V.cmp?doc.orig:doc.slots,lit=new Set([sel]);if(!S[sel].mixed)S.forEach((s,i)=>{if(s.mixed&&s.comps.includes(sel))lit.add(i)});
  parts.forEach((p,i)=>{const s=S[i];if(!s)return;const x=p.cv.getContext('2d'),f=c=>toHex(c.map(v=>v*255));
   if(s.mixed){const q=seq(s.ratios,24);q.forEach((k,r)=>{x.fillStyle=S[s.comps[k]].hex;x.fillRect(0,r*4,8,4)})}else{x.fillStyle=s.hex;x.fillRect(0,0,8,96)}
   p.tex.needsUpdate=true;p.top.color.set(f(C[i]));const op=V.hl&&!lit.has(i)?.18:1;p.side.opacity=p.top.opacity=op})}}}
$('#vmode').addEventListener('click',e=>{const b=e.target.closest('[data-m]');if(!b)return;V.mode=b.dataset.m;MX.root.querySelectorAll('#vmode [data-m]').forEach(x=>x.setAttribute('aria-pressed',x===b));renderLegend();upd3D()});
$('#vhl').onclick=()=>{V.hl=!V.hl;$('#vhl').setAttribute('aria-pressed',V.hl);upd3D()};
$('#vfit').onclick=fit3D;
const cmpOn=v=>{if(V.cmp===v)return;V.cmp=v;$('#vfig').classList.toggle('cmp',v);upd3D()};
/* 沒改過耗材時, 原始和現在一樣, 按了看不出變化: 直接說明, 不要讓人以為壞掉 */
const cmpSame=()=>{if(!doc||JSON.stringify(doc.slots)!==JSON.stringify(doc.orig))return false;toast('目前的耗材顏色和比例跟開啟檔案時一樣，沒有差別可以比較。改過顏色或比例後再按住看看（塗色不列入比較）');return true};
$('#vcmp').addEventListener('pointerdown',e=>{e.preventDefault();if(!cmpSame())cmpOn(true)});
['pointerup','pointerleave','pointercancel','blur'].forEach(t=>$('#vcmp').addEventListener(t,()=>cmpOn(false)));
$('#vcmp').addEventListener('keydown',e=>{if(e.key===' '||e.key==='Enter'){e.preventDefault();if(!e.repeat&&!cmpSame())cmpOn(true)}});
$('#vcmp').addEventListener('keyup',()=>cmpOn(false));
$('#vcmp').addEventListener('contextmenu',e=>e.preventDefault());
