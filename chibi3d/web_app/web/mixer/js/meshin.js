/* 讀 .glb / .obj，變成跟 parseBlend() 一樣的資料 (collections → objects → parts)，交給 blend2mf.js 的轉換對話框。
   GLB 用 web/vendor 的 GLTFLoader (頁面要有 three 的 importmap)；OBJ、MTL 自己讀。需要 color.js、colormatch.js、app.js。
   read(file) 只做一次 (讀檔、逐三角形取色、接合頂點)；build(raw,opt) 依「高度、哪一軸朝上、幾個顏色」產生結果，可以一直重算。
   file.side = async 檔名 => Blob|null：OBJ 旁邊的 .mtl 和貼圖 (由 chibi3d.js 或拖放提供)。 */
const MeshIn=(()=>{
 const CAP=600000;       /* 三角形上限：再多，3MF 和 3D 預覽都會很慢 */
 const RE=/\.(glb|obj)$/i;
 const DEF=100;          /* 檔案沒有可靠的尺寸時，最長邊預設幾 mm */
 const s8=x=>Math.max(0,Math.min(255,Math.round(cmp(Math.max(0,x))*255)));  /* 線性 0~1 → sRGB 0~255 */

 /* 讓畫面有機會更新。不用 setTimeout：視窗縮小或被遮住時，瀏覽器會把它降到一秒一次，大檔案就要讀好幾分鐘 */
 const ch=new MessageChannel(),wait=[];ch.port1.onmessage=()=>wait.shift()();const rest=()=>new Promise(r=>{wait.push(r);ch.port2.postMessage(0)});
 /* 會長大的陣列：不先知道三角形數 */
 function grow(T,n){let a=new T(n),len=0;return {push(...v){if(len+v.length>a.length){const b=new T(Math.max(a.length*2,len+v.length));b.set(a);a=b}for(const x of v)a[len++]=x},get len(){return len},done:()=>a.subarray(0,len)}}

 /* 貼圖 → 取色函式 (u,v) => [r,g,b] (sRGB)。v 從上往下 */
 function sampler(img,wrapS,wrapT){
  const w=img.width,h=img.height,k=Math.min(1,4096/Math.max(w,h)),W=Math.max(1,Math.round(w*k)),H=Math.max(1,Math.round(h*k));
  const cv=new OffscreenCanvas(W,H),x=cv.getContext('2d',{willReadFrequently:true});x.drawImage(img,0,0,W,H);
  const d=x.getImageData(0,0,W,H).data,wr=(t,m)=>{if(!isFinite(t))return 0;if(m==='clamp')return Math.min(1,Math.max(0,t));if(m==='mirror'){const q=((t%2)+2)%2;return q>1?2-q:q}return t-Math.floor(t)};
  return (u,v)=>{const i=(Math.min(H-1,Math.floor(wr(v,wrapT)*H))*W+Math.min(W-1,Math.floor(wr(u,wrapS)*W)))*4;return [d[i],d[i+1],d[i+2]]}}

 /* 收集三角形。每個角：位置 (世界座標) + 顏色資料 (貼圖座標或頂點顏色)。
    顏色在三角形裡會變、三角形又太大時先切小，不然貼圖會糊成一塊一塊。要不要切只看邊長，共用邊的兩個三角形切法一樣，不會有裂縫 */
 async function gather(srcs,onP){
  let lo=[1/0,1/0,1/0],hi=[-1/0,-1/0,-1/0],n0=0;
  for(const s of srcs){n0+=s.count;for(let i=0;i<s.pos.length;i+=3)for(let k=0;k<3;k++){const v=s.pos[i+k];if(v<lo[k])lo[k]=v;if(v>hi[k])hi[k]=v}}
  const big=Math.max(hi[0]-lo[0],hi[1]-lo[1],hi[2]-lo[2]);
  if(!n0||!isFinite(big)||!(big>0))throw new Error('檔案裡找不到可以列印的網格（沒有三角形，或座標是壞的）');
  let L=big/160;
  const vary=srcs.filter(s=>s.vary);
  if(vary.length&&n0<CAP*.8){const areas=[];
   for(const s of vary)for(let t=0;t<s.count;t++){const [a,b,c]=s.tri(t),P=s.pos,ux=P[b*3]-P[a*3],uy=P[b*3+1]-P[a*3+1],uz=P[b*3+2]-P[a*3+2],vx=P[c*3]-P[a*3],vy=P[c*3+1]-P[a*3+1],vz=P[c*3+2]-P[a*3+2];
    areas.push(Math.hypot(uy*vz-uz*vy,uz*vx-ux*vz,ux*vy-uy*vx)/2)}
   for(let k=0;k<60;k++){let est=0;for(const a of areas)est+=Math.max(1,a*6/(L*L));if(est<CAP*.8)break;L*=1.12}
  }else L=1/0;
  const L2=L*L,pos=grow(Float32Array,Math.min(n0,4e6)*9),rgb=grow(Uint8Array,Math.min(n0,4e6)*3),mat=grow(Uint16Array,Math.min(n0,4e6));
  const d2=(p,q)=>(p[0]-q[0])**2+(p[1]-q[1])**2+(p[2]-q[2])**2,mid=(p,q)=>p.map((v,i)=>(v+q[i])/2);
  let seen=0;
  for(let si=0;si<srcs.length;si++){const s=srcs[si],P=s.pos,C=s.corner,sz=s.vary?L2:1/0;
   const emit=(a,b,c,dep)=>{
    if(dep<7){const ab=d2(a,b)>sz,bc=d2(b,c)>sz,ca=d2(c,a)>sz,k=ab+bc+ca;
     if(k){const x=ab&&mid(a,b),y=bc&&mid(b,c),z=ca&&mid(c,a),e=dep+1;
      if(k===3){emit(a,x,z,e);emit(x,b,y,e);emit(z,y,c,e);emit(x,y,z,e)}
      else if(k===1){if(ab){emit(a,x,c,e);emit(x,b,c,e)}else if(bc){emit(a,b,y,e);emit(a,y,c,e)}else{emit(a,b,z,e);emit(z,b,c,e)}}
      else if(!ab){emit(z,y,c,e);emit(a,b,y,e);emit(a,y,z,e)}
      else if(!bc){emit(a,x,z,e);emit(x,b,c,e);emit(x,c,z,e)}
      else{emit(x,b,y,e);emit(a,x,y,e);emit(a,y,c,e)}
      return}}
    pos.push(a[0],a[1],a[2],b[0],b[1],b[2],c[0],c[1],c[2]);const q=s.color(a,b,c);rgb.push(q[0],q[1],q[2]);mat.push(si)};
   const at=(i,t,k)=>{const p=[P[i*3],P[i*3+1],P[i*3+2]];return C?p.concat(C(i,t,k)):p};
   for(let t=0;t<s.count;t++){const [a,b,c]=s.tri(t);emit(at(a,t,0),at(b,t,1),at(c,t,2),0);
    if((++seen&65535)===0){if(onP)onP(seen/n0);await rest()}}}
  return {pos:pos.done(),rgb:rgb.done(),mat:mat.done(),lo,hi,big,n0}}

 /* 接合位置相同的頂點 (GLB 在貼圖接縫、硬邊會把頂點拆開，不接起來就不是封閉的實體)；
    cell 給大一點就是簡化：同一格的頂點併成一個 */
 function weld(pos,lo,cell,average){
  const n=pos.length/3;let size=1;while(size<n*2)size*=2;
  const tab=new Int32Array(size).fill(-1),kx=new Int32Array(n),ky=new Int32Array(n),kz=new Int32Array(n),id=new Int32Array(n);
  const sum=new Float64Array(n*3),cnt=new Uint32Array(n);let m=0;
  for(let i=0;i<n;i++){const f=average?Math.floor:Math.round,x=f((pos[i*3]-lo[0])/cell),y=f((pos[i*3+1]-lo[1])/cell),z=f((pos[i*3+2]-lo[2])/cell);
   let h=(Math.imul(x,73856093)^Math.imul(y,19349663)^Math.imul(z,83492791));h=(h^(h>>>15))&(size-1);
   for(;;){const j=tab[h];if(j<0){tab[h]=m;kx[m]=x;ky[m]=y;kz[m]=z;id[i]=m++;break}if(kx[j]===x&&ky[j]===y&&kz[j]===z){id[i]=j;break}h=(h+1)&(size-1)}
   const j=id[i];if(average||!cnt[j]){for(let k=0;k<3;k++)sum[j*3+k]+=pos[i*3+k];cnt[j]++}}
  const verts=new Float32Array(m*3);for(let j=0;j<m;j++)for(let k=0;k<3;k++)verts[j*3+k]=sum[j*3+k]/cnt[j];
  const keep=[];for(let t=0;t<n/3;t++){const a=id[t*3],b=id[t*3+1],c=id[t*3+2];if(a!==b&&b!==c&&c!==a)keep.push(t)}
  const tris=new Uint32Array(keep.length*3);keep.forEach((t,i)=>{tris[i*3]=id[t*3];tris[i*3+1]=id[t*3+1];tris[i*3+2]=id[t*3+2]});
  return {verts,tris,keep}}

 /* ---------- GLB ---------- */
 async function srcGlb(ab,warn){
  const dv=new DataView(ab);
  if(ab.byteLength<20||dv.getUint32(0,true)!==0x46546C67)throw new Error('這不是有效的 GLB 檔（檔頭不對）。如果是從 Mac 壓縮檔解出來、檔名是「._」開頭的，那是系統的附屬檔，請開旁邊同名的檔案');
  if(dv.getUint32(4,true)!==2)throw new Error('只支援 GLB 2.0');
  let js;try{js=JSON.parse(new TextDecoder().decode(new Uint8Array(ab,20,dv.getUint32(12,true))))}catch(e){throw new Error('GLB 檔不完整或已損毀，請重新下載或重新匯出')}
  const ext=[...(js.extensionsRequired||[]),...(js.extensionsUsed||[])];
  if(ext.includes('KHR_draco_mesh_compression')||ext.includes('EXT_meshopt_compression'))throw new Error('這個 GLB 用了網格壓縮（Draco／Meshopt），這裡解不開。請在匯出時關掉壓縮再試一次');
  if(ext.includes('KHR_texture_basisu'))warn.push('這個 GLB 的貼圖是 KTX2 格式，這裡讀不到，顏色可能不對。請匯出成 PNG 或 JPEG 貼圖。');
  const THREE=await import('three'),{GLTFLoader}=await import('three/addons/loaders/GLTFLoader.js');
  let outside=false;const mgr=new THREE.LoadingManager();
  mgr.setURLModifier(u=>{if(/^(blob:|data:)/i.test(u))return u;outside=true;return 'data:,'});  /* 只讀檔案自己帶的資料，不照檔案裡的網址連出去 */
  let g;try{g=await new GLTFLoader(mgr).parseAsync(ab,'')}catch(e){throw new Error(outside?'這個 GLB 的資料放在別的檔案，沒有包在裡面。請匯出成單一檔案的 GLB':'GLB 讀取失敗：'+(e.message||e))}
  if(outside)warn.push('有貼圖放在 GLB 檔外面，沒有讀到，那些地方會是白色。');
  const root=g.scene||g.scenes[0];if(!root)throw new Error('這個 GLB 裡沒有場景');
  root.updateMatrixWorld(true);const out=[],maps=new Map(),v=new THREE.Vector3();
  const wrap=w=>w===THREE.ClampToEdgeWrapping?'clamp':w===THREE.MirroredRepeatWrapping?'mirror':'repeat';
  const list=[];root.traverse(o=>{if(o.isMesh&&o.geometry&&o.geometry.attributes.position)list.push(o)});
  for(const o of list){
   const ge=o.geometry,A=ge.attributes,np=A.position.count,pos=new Float32Array(np*3);
   if(o.isSkinnedMesh)o.skeleton.update();
   for(let i=0;i<np;i++){o.getVertexPosition(i,v);v.applyMatrix4(o.matrixWorld);pos[i*3]=v.x;pos[i*3+1]=v.y;pos[i*3+2]=v.z}
   const ix=ge.index&&ge.index.array,count=Math.floor((ix?ix.length:np)/3),flip=o.matrixWorld.determinant()<0;
   const m=Array.isArray(o.material)?o.material[0]:o.material,f=m&&m.color?[m.color.r,m.color.g,m.color.b]:[1,1,1];
   const map=m&&m.map&&m.map.image&&m.map.image.width?m.map:null,uv=map&&(map.channel?A['uv'+map.channel]:A.uv),vc=m&&m.vertexColors&&A.color;
   let smp=null;if(map&&uv){smp=maps.get(map);if(!smp){map.updateMatrix();smp=sampler(map.image,wrap(map.wrapS),wrap(map.wrapT));maps.set(map,smp)}}
   const white=f.every(x=>x>.999),e=map&&map.matrix.elements,flat=f.map(s8);
   const base=(u,w)=>smp?smp(e[0]*u+e[3]*w+e[6],e[1]*u+e[4]*w+e[7]):null;
   const col=(u,w,r,g2,b)=>{const t=base(u,w);if(t&&white&&!vc)return t;const k=vc?[r,g2,b]:[1,1,1];return [0,1,2].map(i=>s8((t?unc(t[i]/255):1)*f[i]*k[i]))};
   const ui=smp?1:0,ci=vc?1:0;
   out.push({name:(m&&m.name)||o.name||'',pos,count,vary:!!(smp||vc),
    tri:flip?t=>ix?[ix[t*3],ix[t*3+2],ix[t*3+1]]:[t*3,t*3+2,t*3+1]:t=>ix?[ix[t*3],ix[t*3+1],ix[t*3+2]]:[t*3,t*3+1,t*3+2],
    corner:ui||ci?i=>[ui?uv.getX(i):0,ui?uv.getY(i):0,ci?A.color.getX(i):1,ci?A.color.getY(i):1,ci?A.color.getZ(i):1]:null,
    color:ui||ci?(a,b,c)=>mid4(a,b,c,(x)=>col(...x)):()=>flat})}
  return out}
 /* 三角形裡取 4 點，挑跟其他點最接近的那個 (不平均：平均會在兩色交界生出不存在的中間色) */
 function mid4(a,b,c,f){
  const at=(x,y,z)=>f(a.slice(3).map((v,i)=>v*x+b[i+3]*y+c[i+3]*z)),S=[at(1/3,1/3,1/3),at(2/3,1/6,1/6),at(1/6,2/3,1/6),at(1/6,1/6,2/3)];
  let bi=0,bd=1/0;for(let i=0;i<4;i++){let d=0;for(let j=0;j<4;j++)d+=Math.abs(S[i][0]-S[j][0])+Math.abs(S[i][1]-S[j][1])+Math.abs(S[i][2]-S[j][2]);if(d<bd-1e-9){bd=d;bi=i}}return S[bi]}

 /* ---------- OBJ ---------- */
 const leaf=s=>String(s).trim().replace(/^"|"$/g,'').split(/[\\/]/).pop();
 async function srcObj(file,warn,onP){
  if(file.size>400e6)throw new Error('這個 OBJ 超過 400 MB，太大了。請先簡化模型，或匯出成 GLB');
  const txt=(await file.text()).replace(/\\\r?\n/g,' '),V=grow(Float64Array,3e5),VC=grow(Float32Array,3e5),VT=grow(Float32Array,2e5);
  let hasC=false,libs=[],cur='',bad=0,nl=0;const groups=new Map();
  const grp=()=>{let g=groups.get(cur);if(!g){g={v:grow(Int32Array,3e4),t:grow(Int32Array,3e4)};groups.set(cur,g)}return g};let G=null;
  for(let i=0;i<txt.length;){let j=txt.indexOf('\n',i);if(j<0)j=txt.length;const s=txt.slice(i,j).trim();i=j+1;
   if((++nl&131071)===0){if(onP)onP(i/txt.length);await rest()}
   if(!s||s[0]==='#')continue;const p=s.split(/\s+/),k=p[0];
   if(k==='v'){V.push(+p[1],+p[2],+p[3]);if(p.length>=7){hasC=true;VC.push(+p[4],+p[5],+p[6])}else VC.push(-1,-1,-1)}
   else if(k==='vt')VT.push(+p[1],+(p[2]||0));
   else if(k==='f'){G=G||grp();const nv=V.len/3,nt=VT.len/2,q=[];
    for(let m=1;m<p.length;m++){const w=p[m].split('/');let a=parseInt(w[0],10),b=w[1]?parseInt(w[1],10):0;a=a<0?nv+a:a-1;b=b<0?nt+b:b-1;if(!(a>=0&&a<nv)){q.length=0;bad++;break}q.push([a,b>=0&&b<nt?b:-1])}
    for(let m=2;m<q.length;m++){G.v.push(q[0][0],q[m-1][0],q[m][0]);G.t.push(q[0][1],q[m-1][1],q[m][1])}}
   else if(k==='usemtl'){cur=s.slice(6).trim();G=null}
   else if(k==='mtllib')libs.push(s.slice(6).trim())}
  if(!groups.size)throw new Error('這個 OBJ 裡沒有面（f），沒有東西可以列印');
  if(bad)warn.push(`有 ${bad} 個面的頂點編號不對，已略過。`);
  /* 材質：OBJ 本身只有名稱，顏色在旁邊的 .mtl 和貼圖 */
  const side=file.side||(async()=>null),mats=new Map(),miss=new Set();
  for(const l of [...new Set(libs)]){const b=await side(leaf(l));if(!b){miss.add(leaf(l));continue}
   let m=null;for(const raw of (await b.text()).split(/\r?\n/)){const s=raw.trim(),p=s.split(/\s+/),k=(p[0]||'').toLowerCase();
    if(k==='newmtl'){m={kd:null,map:''};mats.set(s.slice(6).trim(),m)}
    else if(m&&k==='kd'&&p.length>=4&&isFinite(+p[1]))m.kd=[1,2,3].map(i=>Math.max(0,Math.min(255,Math.round(+p[i]*255))));
    else if(m&&k==='map_kd')m.map=s.slice(6).trim().replace(/^(-\w+(\s+(-?[\d.]+|on|off))+\s+)+/,'')}}  /* 前面可能有 -s 1 1 1 這種選項 */
  const imgs=new Map();
  const tex=async m=>{if(!m||!m.map)return null;if(imgs.has(m.map))return imgs.get(m.map);
   let r=null;const b=await side(leaf(m.map));
   if(!b)miss.add(leaf(m.map));else try{r=sampler(await createImageBitmap(b),'repeat','repeat')}catch(e){warn.push(`貼圖 ${leaf(m.map)} 讀不出來（支援 PNG、JPEG、WebP、BMP）。`)}
   imgs.set(m.map,r);return r};
  const pos=V.done(),vc=VC.done(),vt=VT.done(),out=[];let plain=0;
  if(hasC){let mx=0;for(const x of vc)if(x>mx)mx=x;if(mx>1.001)for(let i=0;i<vc.length;i++)vc[i]/=255}
  for(const [name,g] of groups){const m=mats.get(name),v=g.v.done(),t=g.t.done(),smp=await tex(m),useC=hasC&&!smp,flat=(m&&m.kd)||[200,200,200];if(!smp&&!useC&&!(m&&m.kd))plain++;
   out.push({name,pos,count:v.length/3,vary:!!(smp||useC),tri:i=>[v[i*3],v[i*3+1],v[i*3+2]],
    corner:smp?(i,f,k)=>{const q=t[f*3+k];return q<0?[0,0]:[vt[q*2],vt[q*2+1]]}:useC?i=>vc[i*3]<0?flat.map(x=>x/255):[vc[i*3],vc[i*3+1],vc[i*3+2]]:null,
    color:smp?(a,b,c)=>mid4(a,b,c,x=>smp(x[0],1-x[1])):useC?(a,b,c)=>mid4(a,b,c,x=>x.map(q=>Math.round(Math.max(0,Math.min(1,q))*255))):()=>flat})}
  if(miss.size)warn.push(`找不到 ${[...miss].join('、')}，所以少了顏色。請把 .obj、.mtl 和貼圖放在同一個資料夾，用「選擇檔案」開啟；或把這些檔案一起拖進來。`);
  else if(plain)warn.push('這個 OBJ 有些地方沒有顏色資料，先用灰色代替，轉換後可以用 3D 塗色上色。');
  return out}

 async function read(file,onP=()=>{}){
  const obj=/\.obj$/i.test(file.name),warnings=[];
  const srcs=obj?await srcObj(file,warnings,p=>onP(.05+.35*p)):await srcGlb(await file.arrayBuffer(),warnings);
  onP(.4);await rest();
  const G=await gather(srcs,p=>onP(.4+.3*p));onP(.72);await rest();
  let W=weld(G.pos,G.lo,G.big*1e-6,false);
  if(W.keep.length>CAP){const n=W.keep.length;let area=0;const P=G.pos;
   for(let i=0;i<P.length;i+=9){const ux=P[i+3]-P[i],uy=P[i+4]-P[i+1],uz=P[i+5]-P[i+2],vx=P[i+6]-P[i],vy=P[i+7]-P[i+1],vz=P[i+8]-P[i+2];area+=Math.hypot(uy*vz-uz*vy,uz*vx-ux*vz,ux*vy-uy*vx)/2}
   let cell=Math.sqrt(2.4*area/CAP);
   for(let k=0;k<12;k++){onP(.75+.02*k);await rest();W=weld(G.pos,G.lo,cell,true);if(W.keep.length<=CAP)break;cell*=1.15}
   warnings.push(`原檔有 ${n.toLocaleString()} 個三角形，太多了，已自動簡化成 ${W.keep.length.toLocaleString()} 個（太小的細節會變平滑）。`)}
  if(!W.keep.length)throw new Error('檔案裡找不到可以列印的網格');
  const nt=W.keep.length,rgb=new Uint8Array(nt*3),mat=new Uint16Array(nt);
  W.keep.forEach((t,i)=>{rgb[i*3]=G.rgb[t*3];rgb[i*3+1]=G.rgb[t*3+1];rgb[i*3+2]=G.rgb[t*3+2];mat[i]=G.mat[t]});
  /* 尺寸：GLB 規定是公尺。換算後大小合理就照用；AI 產生的模型通常縮到 1～2 單位，沒有真實大小，用預設值 */
  const ok=v=>v>=20&&v<=256,unit=!obj&&ok(G.big*1000)?1000:ok(G.big)?1:0;
  const raw={ver:obj?'OBJ':'GLB',name:file.name.replace(RE,''),verts:W.verts,tris:W.tris,rgb,mat,names:srcs.map(s=>s.name),varyM:srcs.map(s=>s.vary),lo:G.lo,hi:G.hi,big:G.big,unit,vary:srcs.some(s=>s.vary),warnings};
  const seen=new Set();for(let i=0;i<nt&&seen.size<=64;i++)seen.add(rgb[i*3]<<16|rgb[i*3+1]<<8|rgb[i*3+2]);raw.distinct=seen.size;
  onP(.95);return raw}

 const heightOf=(raw,up)=>raw.hi[up==='z'?2:1]-raw.lo[up==='z'?2:1];
 const defHeight=(raw,up)=>Math.round((raw.unit||DEF/raw.big)*heightOf(raw,up)*10)/10;

 /* 每個三角形的顏色 → n 色 (Lab 空間 k-means；數量用次方壓低，眼睛這種小面積的顏色才不會被併掉) */
 function reduce(raw,n){
  const nt=raw.tris.length/3,bins=new Map(),bin=new Int32Array(nt),exact=raw.distinct<=n;
  for(let i=0;i<nt;i++){const r=raw.rgb[i*3],g=raw.rgb[i*3+1],b=raw.rgb[i*3+2],k=exact?r<<16|g<<8|b:(r>>3)<<10|(g>>3)<<5|b>>3;
   let e=bins.get(k);if(!e){e={id:bins.size,c:0,r:0,g:0,b:0};bins.set(k,e)}e.c++;e.r+=r;e.g+=g;e.b+=b;bin[i]=e.id}
  const B=[...bins.values()].map(e=>({rgb:[e.r/e.c,e.g/e.c,e.b/e.c],c:e.c}));for(const b of B){b.lab=ColorMatch.hex2lab(toHex(b.rgb));b.w=b.c**.6}
  let lab,own;
  if(exact){lab=B.map(b=>b.lab);own=B.map((_,i)=>i)}
  else{
   /* 起點：最多的顏色，再來每次挑「離已選的最遠、又不是零星雜點」的 */
   const d2=(a,b)=>(a[0]-b[0])**2+(a[1]-b[1])**2+(a[2]-b[2])**2,near=B.map(()=>1/0);let pick=B.reduce((m,b,i)=>b.w>B[m].w?i:m,0);lab=[];
   while(lab.length<Math.min(n,B.length)){lab.push(B[pick].lab.slice());let bs=0,bi=-1;B.forEach((b,i)=>{near[i]=Math.min(near[i],d2(b.lab,B[pick].lab));const s=near[i]*b.w;if(s>bs){bs=s;bi=i}});if(bi<0)break;pick=bi}
   own=new Array(B.length).fill(0);
   for(let it=0;it<24;it++){let ch=0;const S=lab.map(()=>[0,0,0,0]);
    B.forEach((b,i)=>{let bd=1/0,k=0;lab.forEach((l,j)=>{const d=d2(l,b.lab);if(d<bd){bd=d;k=j}});if(own[i]!==k){own[i]=k;ch++}const s=S[k];for(let q=0;q<3;q++)s[q]+=b.lab[q]*b.w;s[3]+=b.w});
    lab=lab.map((l,k)=>S[k][3]?S[k].slice(0,3).map(v=>v/S[k][3]):l);if(!ch&&it)break}}
  const K=lab.length,A=Array.from({length:K},()=>[0,0,0,0]);B.forEach((b,i)=>{const a=A[own[i]];for(let q=0;q<3;q++)a[q]+=b.rgb[q]*b.c;a[3]+=b.c});
  const ci=new Uint8Array(nt);for(let i=0;i<nt;i++)ci[i]=own[bin[i]];
  if(!exact)smooth(raw,ci);
  const cnt=new Uint32Array(K);for(const c of ci)cnt[c]++;
  return {ci,cnt,hex:A.map(a=>a[3]?toHex(a.slice(0,3).map(v=>v/a[3])):'#808080')}}
 /* 去掉零星雜點：三角形的鄰居有兩個以上同一色、跟自己不同，就跟著改 */
 function neighbours(raw){
  if(raw.nb)return raw.nb;const T=raw.tris,n=T.length;let size=1;while(size<n*2)size*=2;
  const tab=new Int32Array(size).fill(-1),nb=new Int32Array(n).fill(-1);
  for(let i=0;i<n;i++){const t=i-i%3,a=T[i],b=T[t+(i+1)%3],lo=Math.min(a,b),hi=Math.max(a,b);let h=Math.imul(lo,73856093)^Math.imul(hi,19349663);h=(h^(h>>>15))&(size-1);
   for(;;){const j=tab[h];if(j<0){tab[h]=i;break}const s=j-j%3,c=T[j],d=T[s+(j+1)%3];if(Math.min(c,d)===lo&&Math.max(c,d)===hi){if(nb[j]<0){nb[j]=t/3;nb[i]=s/3}break}h=(h+1)&(size-1)}}
  return raw.nb=nb}
 function smooth(raw,ci){const nb=neighbours(raw);
  for(let p=0;p<3;p++){const o=ci.slice();for(let t=0;t<ci.length;t++){const g=k=>nb[t*3+k]<0?-1:o[nb[t*3+k]],a=g(0),b=g(1),c=g(2),m=a>=0&&(a===b||a===c)?a:b>=0&&b===c?b:-1;if(m>=0&&m!==o[t])ci[t]=m}}}

 function build(raw,opt){
  if(raw.redN!==opt.colors){raw.red=reduce(raw,opt.colors);raw.redN=opt.colors}
  const {ci,cnt,hex}=raw.red,z=opt.up==='z',k=opt.height/heightOf(raw,opt.up),V=raw.verts,verts=new Float32Array(V.length),min=[1/0,1/0,1/0],max=[-1/0,-1/0,-1/0];
  for(let i=0;i<V.length;i+=3){const q=z?[V[i],V[i+1],V[i+2]]:[V[i],-V[i+2],V[i+1]];for(let j=0;j<3;j++){const v=q[j]*k;verts[i+j]=v;if(v<min[j])min[j]=v;if(v>max[j])max[j]=v}}
  /* 顏色名稱：整塊同一個材質又不是貼圖的，用材質名稱；其他編號 */
  const from=hex.map(()=>-1);for(let i=0;i<ci.length;i++){const c=ci[i];if(from[c]===-1)from[c]=raw.mat[i];else if(from[c]!==raw.mat[i])from[c]=-2}
  const order=hex.map((_,i)=>i).filter(i=>cnt[i]).sort((a,b)=>cnt[b]-cnt[a]),to=new Uint8Array(hex.length);order.forEach((o,i)=>to[o]=i);
  const mats=order.map((o,i)=>({hex:hex[o],name:from[o]>=0&&!raw.varyM[from[o]]&&raw.names[from[o]]||'顏色 '+(i+1)})),slots=ci.map(c=>to[c]);
  const nt=ci.length,o={name:raw.name,parts:[{name:raw.name,verts,tris:raw.tris,mat:mats[0],mats,ci:slots,counts:order.map(o=>cnt[o])}],triCount:nt,hidden:false,flat:false,bbox:{min,max}};
  const warnings=raw.warnings.slice(),big=Math.max(max[0]-min[0],max[1]-min[1]);
  if(big>256||max[2]-min[2]>260)warnings.push('這個大小放不進 P3C 的列印範圍（256 × 256 × 260 mm），請把高度改小。');
  return {version:raw.ver,collections:[{id:0,name:raw.name,hidden:false,studioLike:false,checked:true,objects:[o],triCount:nt}],warnings}}

 /* 一次拖好幾個檔案 (obj + mtl + 貼圖)：挑出主檔，其他的掛在 file.side 給它找 */
 function pickMain(files){const L=[...files],f=L.find(x=>/\.(3mf|blend|glb|obj)$/i.test(x.name))||L[0];
  if(f&&/\.obj$/i.test(f.name))f.side=async n=>L.find(x=>x.name.toLowerCase()===String(n).toLowerCase())||null;return f}
 return {is:f=>RE.test(f.name),RE,read,build,defHeight,pickMain}
})();
