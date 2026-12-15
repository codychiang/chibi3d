/* 塗色的純函式（不碰畫面，Node 也能直接測）：Bambu / Orca 的三角形塗色編碼，以及把塗色寫回模型檔。 */
const PaintCore=(()=>{
 /* 耗材槽位 (0 起算) -> paint_color 編碼 (TriangleSelector，未細分的三角形)。
    耗材 1 = "4"、2 = "8"、3 以上 = C 開頭，(耗材-3) 每滿 15 放一個 F，餘數最後放；字串是反著寫的，
    所以耗材 46 = "DFFC"。file3mf.js 的 pstate() 是反過來解碼。 */
 function code(slot){const e=slot+1;if(e<3)return (e<<2).toString(16).toUpperCase();const n=e-3;return (n%15).toString(16).toUpperCase()+'F'.repeat(Math.floor(n/15))+'C'}
 /* 把 edits 套到模型檔 xml 裡 id=objId 的 <object>：edits 是 Map(第幾個三角形 -> 槽位，或 null = 清除塗色)。
    只改那個物件的 <triangle> 標籤，其他內容一字不動。回傳新的 xml；找不到物件會丟錯。
    opt.generic = 一般 3MF (材質表 basematerials)：同時寫標準的 p1 (材質編號，0 起算)；原本有
    slic3rpe:mmu_segmentation (PrusaSlicer) 的也一起改，三種記法才不會對不上。清除 = 三個都拿掉 (回到物件的預設材質)。 */
 function patchObject(xml,objId,edits,opt={}){
  const id=String(objId).replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
  const re=new RegExp(`(<object\\b[^>]*\\bid="${id}"[^>]*>)([\\s\\S]*?)(</object>)`);
  let hit=false;
  const out=xml.replace(re,(m,a,body,c)=>{hit=true;let i=-1;
   body=body.replace(/<triangle\b[^>]*?\/?>/g,tag=>{i++;if(!edits.has(i))return tag;
    const s=edits.get(i),mmu=/\sslic3rpe:mmu_segmentation="/.test(tag);
    let t=tag.replace(/\s+paint_color="[^"]*"/,'');
    if(opt.generic)t=t.replace(/\s+p1="[^"]*"/,'').replace(/\s+slic3rpe:mmu_segmentation="[^"]*"/,'');
    if(s==null)return t;
    const k=code(s),add=(opt.generic?` p1="${s}"`:'')+` paint_color="${k}"`+(opt.generic&&mmu?` slic3rpe:mmu_segmentation="${k}"`:'');
    return t.replace(/\s*\/?>$/,end=>add+end)});
   return a+body+c});
  if(!hit)throw new Error('模型檔裡找不到物件 '+objId);
  return out}
 /* 支撐繪製：把 edits (Map 第幾個三角形 -> 0 無 / 1 強制 / 2 禁止) 寫進 id=objId 物件的 <triangle paint_supports>。
    Bambu 的編碼跟 paint_color 一樣 (TriangleSelector)：強制 = 狀態 1 = "4"、禁止 = 狀態 2 = "8"；0 = 拿掉屬性。只改那個物件的 <triangle>。 */
 function patchSupports(xml,objId,edits){
  const id=String(objId).replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
  const re=new RegExp(`(<object\\b[^>]*\\bid="${id}"[^>]*>)([\\s\\S]*?)(</object>)`);
  let hit=false;
  const out=xml.replace(re,(m,a,body,c)=>{hit=true;let i=-1;
   body=body.replace(/<triangle\b[^>]*?\/?>/g,tag=>{i++;if(!edits.has(i))return tag;
    const v=edits.get(i),t=tag.replace(/\s+paint_supports="[^"]*"/,'');
    if(v!==1&&v!==2)return t;
    return t.replace(/\s*\/?>$/,end=>` paint_supports="${v===1?'4':'8'}"`+end)});
   return a+body+c});
  if(!hit)throw new Error('模型檔裡找不到物件 '+objId);
  return out}
 /* ---------- 空間格子：大模型時，射線和筆刷只看附近的三角形，不用每次掃全部 ----------
    pos = 每個三角形 9 個數 (三個頂點)，n = 三角形數。把空間切成小格，記下每格有哪些三角形 (看三角形的外框)。
    ray(o,d)：沿著射線一格一格往前 (3D DDA)，找最近的正面三角形，找到就停。回傳 {i,t} 或 null。
    near(p,r,f)：中心點在半徑 r 內的三角形，每個呼叫 f(i) 一次。cent = 三角形中心點 (3 個數一組)。 */
 function grid(pos,n,cent){
  let lo=[1e30,1e30,1e30],hi=[-1e30,-1e30,-1e30];
  for(let j=0;j<n*9;j+=3)for(let k=0;k<3;k++){const v=pos[j+k];if(v<lo[k])lo[k]=v;if(v>hi[k])hi[k]=v}
  const ext=[0,1,2].map(k=>Math.max(hi[k]-lo[k],1e-6)),vol=ext[0]*ext[1]*ext[2];
  const cs=Math.max(Math.cbrt(vol/Math.max(n,1)*2),Math.max(...ext)/256);  /* 約每格 2 個三角形，每軸最多 256 格 */
  const dim=ext.map(e=>Math.max(1,Math.min(256,Math.ceil(e/cs)))),nc=dim[0]*dim[1]*dim[2];
  const cell=(v,k)=>Math.max(0,Math.min(dim[k]-1,Math.floor((v-lo[k])/cs)));
  const start=new Int32Array(nc+1),box=new Int32Array(n*6);
  for(let i=0;i<n;i++){const j=i*9;
   for(let k=0;k<3;k++){const a=pos[j+k],b=pos[j+3+k],c=pos[j+6+k];box[i*6+k]=cell(Math.min(a,b,c),k);box[i*6+3+k]=cell(Math.max(a,b,c),k)}
   for(let z=box[i*6+2];z<=box[i*6+5];z++)for(let y=box[i*6+1];y<=box[i*6+4];y++)for(let x=box[i*6];x<=box[i*6+3];x++)start[(z*dim[1]+y)*dim[0]+x+1]++}
  for(let c=0;c<nc;c++)start[c+1]+=start[c];
  const tris=new Int32Array(start[nc]),fill=start.slice(0,nc);
  for(let i=0;i<n;i++)for(let z=box[i*6+2];z<=box[i*6+5];z++)for(let y=box[i*6+1];y<=box[i*6+4];y++)for(let x=box[i*6];x<=box[i*6+3];x++)tris[fill[(z*dim[1]+y)*dim[0]+x]++]=i;
  const stamp=new Int32Array(n);let mark=0;
  function hitTri(i,o,d){const p=pos,j=i*9,ax=p[j],ay=p[j+1],az=p[j+2],e1x=p[j+3]-ax,e1y=p[j+4]-ay,e1z=p[j+5]-az,e2x=p[j+6]-ax,e2y=p[j+7]-ay,e2z=p[j+8]-az;
   const px=d.y*e2z-d.z*e2y,py=d.z*e2x-d.x*e2z,pz=d.x*e2y-d.y*e2x,det=e1x*px+e1y*py+e1z*pz;if(det<=1e-12)return Infinity;
   const inv=1/det,tx=o.x-ax,ty=o.y-ay,tz=o.z-az,u=(tx*px+ty*py+tz*pz)*inv;if(u<0||u>1)return Infinity;
   const qx=ty*e1z-tz*e1y,qy=tz*e1x-tx*e1z,qz=tx*e1y-ty*e1x,v=(d.x*qx+d.y*qy+d.z*qz)*inv;if(v<0||u+v>1)return Infinity;
   const t=(e2x*qx+e2y*qy+e2z*qz)*inv;return t>0?t:Infinity}
  function ray(o,d,skip){mark++;  /* skip(i) 回傳 true 的三角形當作不存在 (例如隱藏的零件) */const O=[o.x,o.y,o.z],D=[d.x,d.y,d.z];
   /* 射線跟整個外框的交點範圍 [t0,t1] */
   let t0=0,t1=Infinity;
   for(let k=0;k<3;k++){if(Math.abs(D[k])<1e-15){if(O[k]<lo[k]||O[k]>lo[k]+dim[k]*cs)return null;continue}
    let a=(lo[k]-O[k])/D[k],b=(lo[k]+dim[k]*cs-O[k])/D[k];if(a>b)[a,b]=[b,a];if(a>t0)t0=a;if(b<t1)t1=b;if(t0>t1)return null}
   const c=[0,1,2].map(k=>cell(O[k]+D[k]*(t0+1e-9),k)),step=D.map(v=>v>0?1:v<0?-1:0);
   const tMax=[0,1,2].map(k=>step[k]===0?Infinity:(lo[k]+(c[k]+(step[k]>0?1:0))*cs-O[k])/D[k]);
   const tDelta=D.map(v=>v===0?Infinity:cs/Math.abs(v));
   let best=Infinity,bi=-1;
   for(;;){const ci=(c[2]*dim[1]+c[1])*dim[0]+c[0];
    for(let j=start[ci];j<start[ci+1];j++){const i=tris[j];if(stamp[i]===mark)continue;stamp[i]=mark;if(skip&&skip(i))continue;const t=hitTri(i,o,d);if(t<best){best=t;bi=i}}
    const k=tMax[0]<tMax[1]?(tMax[0]<tMax[2]?0:2):(tMax[1]<tMax[2]?1:2);
    if(best<=tMax[k])break;  /* 最近的交點在這一格裡面，後面的格子不可能更近 */
    c[k]+=step[k];if(c[k]<0||c[k]>=dim[k])break;tMax[k]+=tDelta[k]}
   return bi<0?null:{i:bi,t:best}}
  function near(p,r,f){mark++;const a=[p.x-r,p.y-r,p.z-r].map((v,k)=>cell(v,k)),b=[p.x+r,p.y+r,p.z+r].map((v,k)=>cell(v,k)),r2=r*r;
   for(let z=a[2];z<=b[2];z++)for(let y=a[1];y<=b[1];y++)for(let x=a[0];x<=b[0];x++){const ci=(z*dim[1]+y)*dim[0]+x;
    for(let j=start[ci];j<start[ci+1];j++){const i=tris[j];if(stamp[i]===mark)continue;stamp[i]=mark;
     const dx=cent[i*3]-p.x,dy=cent[i*3+1]-p.y,dz=cent[i*3+2]-p.z;if(dx*dx+dy*dy+dz*dz<=r2)f(i)}}}
  return {ray,near,dim,cells:nc,refs:start[nc]}}
 /* ---------- 共用頂點的編號：位置相同 (量化到 0.001 mm) 的頂點給同一個編號。
    用開放定址的數字雜湊表，不產生字串 (200 萬個三角形約 0.3 秒，字串版要 2 秒)。回傳 {id: 每個頂點的編號, nu: 不同位置的數量} */
 function vertexIds(pos,n){const nv=n*3,id=new Int32Array(nv);let cap=1;while(cap<nv*2)cap<<=1;const mask=cap-1;
  const slot=new Int32Array(cap).fill(-1),qx=new Int32Array(nv),qy=new Int32Array(nv),qz=new Int32Array(nv);let nu=0;
  for(let i=0;i<nv;i++){const j=i*3,x=Math.round(pos[j]*1e3),y=Math.round(pos[j+1]*1e3),z=Math.round(pos[j+2]*1e3);
   let h=(Math.imul(x,73856093)^Math.imul(y,19349663)^Math.imul(z,83492791))&mask;
   for(;;){const s=slot[h];if(s<0){slot[h]=nu;qx[nu]=x;qy[nu]=y;qz[nu]=z;id[i]=nu++;break}
    if(qx[s]===x&&qy[s]===y&&qz[s]===z){id[i]=s;break}h=(h+1)&mask}}
  return {id,nu}}
 /* 換料估計：照層高切片，每層看用到哪些實體耗材 (mask[槽位] = 這個槽位用到的實體耗材位元；混色耗材 = 它的成分)。
    同一層 k 種耗材 = 換 k-1 次；跟上一層沒有共同的耗材 = 再多換 1 次 (有共同的就從那一種開始)。
    三角形看最低到最高的頂點，碰到的每一層都算。回傳 {swaps, layers, multi: 多色的層數, max: 一層最多幾種} */
 function swaps(pos,n,tri,h,mask){let z0=Infinity,z1=-Infinity;for(let i=2;i<n*9;i+=3){const z=pos[i];if(z<z0)z0=z;if(z>z1)z1=z}
  if(!(h>0)||!n)return {swaps:0,layers:0,multi:0,max:0};const E=1e-4,L=Math.max(1,Math.min(20000,Math.ceil((z1-z0)/h-E))),m=new Uint32Array(L);
  for(let i=0,j=0;i<n;i++,j+=9){const a=pos[j+2],b=pos[j+5],c=pos[j+8],lo=a<b?(a<c?a:c):(b<c?b:c),hi=a>b?(a>c?a:c):(b>c?b:c);
   const l0=Math.min(L-1,Math.floor((lo-z0)/h+E)),l1=Math.min(L-1,Math.max(l0,Math.ceil((hi-z0)/h-E)-1)),  /* 頂端剛好在層的分界上不算下一層 */
   bits=mask[tri[i]]|0;for(let l=l0;l<=l1;l++)m[l]|=bits}
  const pc=x=>{x-=(x>>>1)&0x55555555;x=(x&0x33333333)+((x>>>2)&0x33333333);return (((x+(x>>>4))&0x0F0F0F0F)*0x01010101)>>>24};
  let s=0,prev=0,multi=0,max=0;const per=new Uint8Array(L);for(let l=0;l<L;l++){const v=m[l];if(!v)continue;const k=pc(v);per[l]=k;if(k>1)multi++;if(k>max)max=k;s+=k-1;if(prev&&!(prev&v))s++;prev=v}
  return {swaps:s,layers:L,multi,max,per,z0,h}}  /* per[l] = 第 l 層用到幾種耗材 */
 return {code,patchObject,patchSupports,grid,vertexIds,swaps}})();
if(typeof module!=='undefined')module.exports=PaintCore;
