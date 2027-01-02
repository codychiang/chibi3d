/* 3D 塗色：在 3D 預覽上用筆刷 / 填色 / 擦除，改「哪個三角形用哪個耗材」；匯出時寫成 Bambu 的 paint_color。
   顏色 = 目前選取的耗材（點色塊、圖例或表格列切換）。需要 viewer3d.js、paintcore.js；匯出由 file3mf.js 呼叫 paintExport()。
   塗色記在原始物件的三角形上：同一個物件在模型裡放了好幾份時，每一份都會一起變。 */
const PNT={on:false,sup:false,supK:1,ovh:false,ovd:30,spvOn:true,spv:null,tool:'brush',v:35,r:0,stroke:null,last:null,ray:null,cent:null,cdoc:null,adj:null,adoc:null,C:null,ring:null,bound:false,raf:0,ev:null};
const pst=d=>d.paint||(d.paint={edits:new Map(),undo:[],tri0:null});
/* ---------- 畫支撐：在模型上標「強制支撐」(1，綠) /「禁止支撐」(2，紅)，匯出時寫成 Bambu 的 paint_supports。
   只是三角形上的標記，模型不變；跟塗色共用工具 (筆刷、擦除、框選、套索、整個零件) 和復原步驟 (一步記 act.sup = true)。
   doc.sup.edits = Map(原始物件 -> Map(第幾個三角形 -> 0/1/2))；檔案原本的標記在 doc.mesh.src.sup0。 */
const sst=d=>d.sup||(d.sup={edits:new Map()});
function supAt(t){const S=doc.mesh.src,em=doc.sup&&doc.sup.edits.get(S.obj[t]);if(em&&em.has(S.idx[t]))return em.get(S.idx[t]);return S.sup0?S.sup0[t]:0}
function scount(){const s=doc&&doc.sup;if(!s)return 0;let n=0;for(const em of s.edits.values())n+=em.size;return n}
function supHas(v){if(!doc||!doc.mesh||!doc.mesh.src)return false;for(let t=0;t<doc.mesh.count;t++)if(supAt(t)===v)return true;return false}
const SUPC={1:[.15,.78,.32],2:[.9,.22,.18]},SUPHEX={1:'#27c24c',2:'#e5392e'},SUPNM={1:'強制支撐',2:'禁止支撐'};
function sover(t){if(!PNT.ovh)return false;return pnorm()[t*3+2]<-Math.cos(PNT.ovd*Math.PI/180)}  /* 懸空：朝下、斜度小於支撐角度 */
function scol(t,v){const a=V.obj.col.array,j=t*9,c=SUPC[v]||(sover(t)?[1,.6,.15]:[.74,.74,.74]);a[j]=a[j+3]=a[j+6]=c[0];a[j+1]=a[j+4]=a[j+7]=c[1];a[j+2]=a[j+5]=a[j+8]=c[2]}
function supPaintAll(){if(!V.obj||V.obj.kind!=='mesh'||!doc||!doc.mesh||!doc.mesh.src)return;const n=doc.mesh.count;for(let t=0;t<n;t++)scol(t,supAt(t));V.obj.col.needsUpdate=true}
function ssrc(t,v,act){const S=doc.mesh.src,oi=S.obj[t],li=S.idx[t],st=sst(doc),o0=S.sup0?S.sup0[t]:0;
 let em=st.edits.get(oi);const prev=em&&em.has(li)?em.get(li):undefined,cur=prev!==undefined?prev:o0;if(cur===v)return;
 if(!em){em=new Map();st.edits.set(oi,em)}act.push([oi,li,prev]);
 if(v===o0)em.delete(li);else em.set(li,v);
 if(PNT.on&&PNT.sup&&V.obj&&V.obj.kind==='mesh')for(const r of S.objs[oi].ranges)scol(r+li,v)}
const pinkHex=()=>PNT.sup?SUPHEX[PNT.supK]:doc.slots[sel].hex;  /* 筆刷圈、框選、套索的顏色 */
function pmodeSet(sup){PNT.sup=sup;MX.root.querySelectorAll('#pmode [data-m]').forEach(b=>b.setAttribute('aria-pressed',String((b.dataset.m==='sup')===sup)));
 $('#psupbar').hidden=!sup;MX.root.querySelectorAll('#pbar .pcolonly').forEach(e=>e.hidden=sup);
 MX.root.querySelectorAll('#ptool [data-t="fill"],#ptool [data-t="swap"],#ptool [data-t="pick"]').forEach(b=>b.disabled=sup);
 if(sup&&(PNT.tool==='fill'||PNT.tool==='swap'||PNT.tool==='pick'))ptool('brush');psupk(PNT.supK,true);{const sm=$('#psupmode');if(sm)sm.value=spvMode()}upd3D();pinfo();spvSoon()}
function psupk(k,keepTool){PNT.supK=k;MX.root.querySelectorAll('#psupk [data-k]').forEach(b=>b.setAttribute('aria-pressed',String(+b.dataset.k===k)));if(!keepTool&&PNT.tool==='erase')ptool('brush');pring(null)}
/* ---------- 支撐即時預覽 (近似)：要長支撐的面 = 強制支撐 + (自動模式) 懸空面，禁止支撐的不算、貼著底板的不算。
   每個面從中心往正下方射一條線，碰到模型 (朝上的面) 就停，沒碰到就到底板；同一小格 (水平 s、高度 1 mm) 只放一根。
   用半透明的長方柱 (InstancedMesh，掛在模型底下，座標跟模型一樣 Z 朝上) 顯示。真正的支撐是樹狀的，以切片為準。 */
let spvT=0;
function spvSoon(){clearTimeout(spvT);spvT=setTimeout(spvBuild,120)}
function spvClear(){const m=PNT.spv;if(!m)return;PNT.spv=null;if(m.parent)m.parent.remove(m);m.geometry.dispose();m.material.dispose();req()}
const spvMode=()=>typeof ExpOpts!=='undefined'&&ExpOpts.state().stype==='manual'?'manual':'auto';
function spvBuild(){spvClear();const el=$('#psupinfo');
 if(!PNT.on||!PNT.sup||!PNT.spvOn||!V.obj||V.obj.kind!=='mesh'||!doc||!doc.mesh||!doc.mesh.src){if(el)el.textContent='';return}
 const T=THREE,n=doc.mesh.count,N=pnorm(),c=pcent(),z0=pzrange()[0],HS=phskip(),manual=spvMode()==='manual',cz=-Math.cos(PNT.ovd*Math.PI/180),
  s=Math.max(.8,Math.min(4,pdiag()/100)),seen=new Set(),cols=[],g=pgrid(),MAX=20000,d={x:0,y:0,z:-1};let cut=false;
 for(let t=0;t<n;t++){if(HS&&HS(t))continue;const v=supAt(t);if(v===2)continue;if(v!==1&&(manual||N[t*3+2]>=cz))continue;
  const x=c[t*3],y=c[t*3+1],z=c[t*3+2];if(z-z0<.3)continue;  /* 貼著底板 */
  const k=Math.round(x/s)+','+Math.round(y/s)+','+Math.round(z);if(seen.has(k))continue;seen.add(k);
  const r=g.ray({x,y,z:z-.05},d,HS),bot=r?z-.05-r.t:z0;if(z-bot<.2)continue;
  cols.push(x,y,bot,z);if(cols.length>=MAX*4){cut=true;break}}
 if(!cols.length){if(el)el.textContent=manual?'預覽：沒有畫強制支撐的地方，不會長支撐':'預覽：沒有需要支撐的地方';return}
 const m=cols.length/4,im=new T.InstancedMesh(new T.BoxGeometry(1,1,1),new T.MeshStandardMaterial({color:0x8fb8ff,transparent:true,opacity:.55,roughness:.85,depthWrite:false}),m),M4=new T.Matrix4(),w=s*.55;
 for(let i=0;i<m;i++){const x=cols[i*4],y=cols[i*4+1],b=cols[i*4+2],tz=cols[i*4+3];M4.makeScale(w,w,tz-b);M4.setPosition(x,y,(tz+b)/2);im.setMatrixAt(i,M4)}
 im.instanceMatrix.needsUpdate=true;im.renderOrder=2;V.obj.o.add(im);PNT.spv=im;req();
 if(el)el.textContent=`預覽：約 ${m.toLocaleString()}${cut?'+':''} 根支撐（近似；實際是樹狀，以切片為準）`}
function psupClear(){if(!doc||!doc.mesh||!doc.mesh.src)return;const n=doc.mesh.count,act=[];act.sup=true;
 for(let t=0;t<n;t++)if(supAt(t))ssrc(t,0,act);if(!act.length){toast('模型上沒有支撐標記');return}
 act.label='清除支撐標記';act.slot=-1;act.n=act.length;pdone(act);toast(`已清除 ${act.length.toLocaleString()} 個三角形的支撐標記（可以復原）`)}
function paintable(){return !!(doc&&doc.mesh&&doc.mesh.src&&zip)}
function paintWhyNot(){return !doc||!zip?'請先載入一個 Bambu Studio 的 3mf 專案檔，才能在模型上塗色（範例調色盤沒有模型）'
 :!doc.mesh?'這個檔案裡沒有可以塗色的模型':'這個模型還不能塗色'}

/* ---------- 尺寸：滑桿 0..100 對應到模型對角線的 0.2% ~ 15%（指數，小筆刷比較好調） */
function pdiag(){const p=doc.mesh.pos;let a=[1e30,1e30,1e30],b=[-1e30,-1e30,-1e30];
 for(let i=0;i<p.length;i+=3)for(let k=0;k<3;k++){const v=p[i+k];if(v<a[k])a[k]=v;if(v>b[k])b[k]=v}
 return Math.hypot(b[0]-a[0],b[1]-a[1],b[2]-a[2])||1}
function psize(){PNT.r=pdiag()*.002*Math.pow(75,PNT.v/100);$('#psizeV').textContent=(PNT.r<10?PNT.r.toFixed(1):Math.round(PNT.r))+' mm';if(PNT.ring)PNT.ring.scale.setScalar(PNT.r)}

/* ---------- 開關與工具 */
function paintMode(on){
 if(on&&!paintable()){toast(paintWhyNot());return}
 PNT.on=on;if(PNT.sup)upd3D();$('#vpaint').setAttribute('aria-pressed',on);$('#pbar').hidden=!on;$('#vfig').classList.toggle('painting',on);
 if(on){init3D().then(()=>{bindPaint();psize();ptool(PNT.tool);pinfo();pwarm();ptour()})}else{pring(null);if(V.ctl)V.ctl.enabled=true}}
/* 大模型：開啟塗色時先把空間格子、朝向、相鄰關係算好，並顯示「準備塗色…」，第一筆才不會卡住、畫面也不會像當機 */
function pwarm(){if(!doc||!doc.mesh||doc.mesh.count<2e5||(PNT.gdoc===doc&&PNT.adoc===doc))return;
 busy('準備塗色（大模型，第一次要算一下）…',.3);
 setTimeout(()=>{try{pgrid();busy('準備塗色…',.6);pnorm();padj()}finally{busy(false)}},30)}
/* 吸色：點模型上某處，改用那裡的耗材，再回到先前的工具 (擦除、隱藏零件用不到顏色，改回筆刷)。模型不變，不算一步 */
function ppickBack(){const p=PNT.prev;ptool(!p||p==='erase'||p==='hide'||p==='pick'?'brush':p)}
function ppickCancel(){ptool(PNT.prev&&PNT.prev!=='pick'?PNT.prev:'brush')}
function ppickAt(t){const s=doc.mesh.tri[t];pick(s);if(PNT.tool==='pick')ppickBack();toast(`吸色：改用 ${s+1} · ${nameOf(s)} 塗色`)}
function ptool(t){if(PNT.sup&&(t==='fill'||t==='swap'||t==='pick')){toast('畫支撐時不能用吸色、填色、取代；用筆刷、框選、套索或整個零件');return}if(t==='pick'&&PNT.tool!=='pick')PNT.prev=PNT.tool;PNT.tool=t;const hb=$('#phidebtn');if(hb)hb.setAttribute('aria-pressed',t==='hide');MX.root.querySelectorAll('#ptool [data-t]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.t===t));
 $('#psizeBox').hidden=t==='pick'||t==='fill'||t==='swap'||t==='box'||t==='part'||t==='lasso';pring(null)}
/* 塗色列上的耗材色塊：點一下就換塗色的耗材 */
/* 每個耗材佔模型表面積的比例 (doc.usage 是面積) */
function pshare(i){const u=doc&&doc.usage;if(!u)return null;let t=0;for(const v of u)t+=v;return t?u[i]/t:null}
const pfmt=f=>f==null?'':f>0&&f<.001?'<0.1%':(f*100).toFixed(f<.1?1:0)+'%';
function pchips(){const box=$('#pchips');if(!box||!doc)return;const key=doc.slots.map((s,i)=>s.hex+(s.alpha||'')+pfmt(pshare(i))).join()+'|'+sel;if(box.dataset.k===key)return;box.dataset.k=key;
 box.innerHTML=doc.slots.map((s,i)=>`<button type="button" class="pchip" data-i="${i}" aria-pressed="${i===sel}" title="${i+1} · ${esc(nameOf(i))}${s.mixed?'（混色）':''}${pshare(i)!=null?' · 佔表面 '+pfmt(pshare(i)):''}" style="--c:${s.mixed?s.hex:swBg(s.hex,s.alpha)}"><span>${i+1}</span></button>`).join('')}
function pcur(){if(!doc)return;pchips();const s=doc.slots[sel];if(!s)return;
 $('#pdot').style.background=s.hex;$('#pname').textContent=`${sel+1} · ${nameOf(sel)}`+(pshare(sel)!=null?`（佔 ${pfmt(pshare(sel))}）`:'');if(PNT.ring)PNT.ring.material.color.set(s.hex)}
/* 游標下是哪個零件、用哪個耗材 (塗色列右邊顯示) */
function phover(h){const el=$('#phover');if(!el)return;let s='',c='transparent';
 if(h&&doc&&doc.mesh&&doc.mesh.src){const S=doc.mesh.src,oi=S.obj[h.t],k=doc.mesh.tri[h.t],ob=S.objs[oi],em=doc.paint&&doc.paint.edits.get(oi),e=em&&em.has(S.idx[h.t])?em.get(S.idx[h.t]):undefined;
  const painted=e!==undefined?e!==null:S.painted[h.t]===1;s=`游標下：${ob.nm||'零件'} · ${k+1} ${nameOf(k)}${painted?'（塗過）':'（零件本身的耗材）'}`;c=doc.slots[k].hex}
 if(el.textContent!==s){el.textContent=s;el.style.setProperty('--c',c)}}
function pcount(){const st=doc&&doc.paint;if(!st)return 0;let n=0;for(const em of st.edits.values())n+=em.size;return n}
function pzhint(){if(!doc||!doc.mesh)return;const [a,b]=pzrange();$('#pzmax').textContent=(b-a).toFixed(1)}
/* 換料估計 (PaintCore.swaps)：每塗完一筆 0.4 秒後重算；原本的 (載入時) 只算一次 */
function pmasks(){return doc.slots.map((s,i)=>s.mixed&&s.comps.length?s.comps.reduce((m,c)=>m|(1<<c),0):1<<i)}
function playerH(){const v=parseFloat(doc&&doc.info&&doc.info.layer);return v>0&&v<5?v:.2}
let pswT=0;function pswapSoon(){clearTimeout(pswT);pswT=setTimeout(pswapInfo,400)}
function pswapInfo(){const el=$('#pswap');if(!el||!doc||!doc.mesh)return;const M=doc.mesh,mk=pmasks(),h=playerH(),key=mk.join()+'|'+h;
 const st=doc.paint,t0=st&&st.tri0||M.tri;if(PNT.swDoc!==doc||PNT.swKey!==key){PNT.swDoc=doc;PNT.swKey=key;PNT.sw0=PaintCore.swaps(M.pos,M.count,t0,h,mk)}
 const now=PaintCore.swaps(M.pos,M.count,M.tri,h,mk),o=PNT.sw0.swaps,d=now.swaps-o;
 el.textContent=`預估換料約 ${now.swaps.toLocaleString()} 次`+(d?`（原本 ${o.toLocaleString()}，${d>0?'+':''}${d.toLocaleString()}）`:'')+(now.max>1?` · 每層最多 ${now.max} 色`:'');
 el.classList.toggle('up',d>0);pswapViz(now);el.title=`照層高 ${h} mm 切成 ${now.layers.toLocaleString()} 層估算：同一層有 k 種耗材就換 k-1 次，跟上一層沒有共同耗材再多 1 次（混色耗材算它的成分）。實際次數由切片軟體決定，這裡用來比較塗色前後的差別。多色的層：${now.multi.toLocaleString()} 層`}
/* 每層換料的小長條圖：x = 高度、長條高 = 那一層要換幾次 (用到的耗材數 - 1)。層很多時合併成最多 60 欄 (取最大值)。
   滑鼠移上去看高度範圍，點一下把那段高度填進「按高度塗」 */
function pswapViz(r){const box=$('#pswapViz');if(!box)return;const L=r.layers,per=r.per;let any=false;for(let l=0;l<L;l++)if(per[l]>1){any=true;break}
 if(!any||!per){box.hidden=true;box.innerHTML='';return}box.hidden=false;
 const C=Math.min(60,L),W=240,H=30,bw=W/C,cols=[];let top=1;
 for(let c=0;c<C;c++){const a=Math.floor(c*L/C),b=Math.max(a+1,Math.floor((c+1)*L/C));let k=0;for(let l=a;l<b;l++)if(per[l]>k)k=per[l];const v=Math.max(0,k-1);cols.push({a,b,v});if(v>top)top=v}
 const zb=pzrange()[0],mm=l=>+(r.z0-zb+l*r.h).toFixed(2);
 box.innerHTML=`<svg viewBox="0 0 ${W} ${H+1}" width="${W}" height="${H+1}" role="img" aria-label="每層換料次數：從底部到頂端，最多一層換 ${top} 次"><line class="base" x1="0" x2="${W}" y1="${H+.5}" y2="${H+.5}"/>`+
  cols.map((c,i)=>{const h=c.v?Math.max(2,c.v/top*(H-2)):0,x=i*bw;return `<g data-i="${i}"><rect class="hit" x="${x}" y="0" width="${bw}" height="${H+1}"/>${h?`<rect class="bar" x="${x+.5}" y="${H-h}" width="${Math.max(1,bw-2)}" height="${h}" rx="1"/>`:''}</g>`}).join('')+'</svg><span class="pswaptip" hidden></span>';
 box._cols=cols;box._mm=mm}
function pswapVizBind(){const box=$('#pswapViz');if(!box||box._b)return;box._b=true;
 const at=e=>{const g=e.target.closest&&e.target.closest('g[data-i]');return g&&box._cols?box._cols[+g.dataset.i]:null};
 box.addEventListener('pointermove',e=>{const c=at(e),tip=box.querySelector('.pswaptip');box.querySelectorAll('g.on').forEach(g=>g.classList.remove('on'));if(!c||!tip){if(tip)tip.hidden=true;return}
  e.target.closest('g').classList.add('on');tip.hidden=false;tip.textContent=`${box._mm(c.a)}～${box._mm(c.b)} mm：每層換 ${c.v} 次 · 點一下填進「按高度塗」`;{const gx=e.target.closest('g').getBoundingClientRect(),bx=box.getBoundingClientRect(),w=tip.offsetWidth,pb=$('#pbar').getBoundingClientRect();tip.style.left=Math.max(pb.left+8-bx.left,Math.min(pb.right-8-bx.left-w,gx.left-bx.left+gx.width/2-w/2))+'px'}  /* 對齊滑鼠下的欄，不超出塗色列 */});
 box.addEventListener('pointerleave',()=>{const tip=box.querySelector('.pswaptip');if(tip)tip.hidden=true;box.querySelectorAll('g.on').forEach(g=>g.classList.remove('on'))});
 box.addEventListener('click',e=>{const c=at(e);if(!c)return;$('#pzlo').value=box._mm(c.a);$('#pzhi').value=box._mm(c.b);$('#pzrep').checked=false;$('#pmore').open=true;
  $('#pzlo').scrollIntoView({block:'nearest'});toast(`已把 ${box._mm(c.a)}～${box._mm(c.b)} mm 填進「按高度塗」，選好耗材按「塗」就能把這段改成同一色`)})}
function pinfo(){pgtoFill();pzhint();pswapSoon();pswapVizBind();const n=pcount();$('#pinfo').textContent=n?`已改 ${n.toLocaleString()} 個三角形，匯出時寫進 3mf`:'左鍵在模型上塗；在空白處拖曳旋轉';
 $('#pundo').disabled=!(doc&&doc.paint&&doc.paint.undo.length);$('#predo').disabled=!(doc&&doc.paint&&doc.paint.redo&&doc.paint.redo.length);pcur()}

/* ---------- 點到模型的哪裡 */
function phit(e){if(!V.obj||V.obj.kind!=='mesh')return null;const T=THREE,rc=V.r.domElement.getBoundingClientRect(),o3=V.obj.o;
 PNT.ray=PNT.ray||new T.Raycaster();PNT.ray.setFromCamera(new T.Vector2((e.clientX-rc.left)/rc.width*2-1,-(e.clientY-rc.top)/rc.height*2+1),V.cam);
 o3.updateMatrixWorld();const inv=new T.Matrix4().copy(o3.matrixWorld).invert(),r=PNT.ray.ray.clone().applyMatrix4(inv);
 const k=pray(r.origin,r.direction.normalize());if(!k)return null;
 const N=pnorm(),nl=new T.Vector3(N[k.i*3],N[k.i*3+1],N[k.i*3+2]),p=r.origin.clone().addScaledVector(r.direction,k.t);
 return {t:k.i,p,w:p.clone().applyMatrix4(o3.matrixWorld),nl,n:nl.clone().transformDirection(o3.matrixWorld)}}
/* 射線找最近的三角形：直接在頂點陣列上做 Möller–Trumbore (比 three.js 的 raycast 快好幾倍，大模型才拖得動)。
   跟畫面一樣只算正面 (背面不畫，也不該點得到)。o、d 是模型座標 (d 為單位向量)。回傳 {i: 第幾個三角形, t: 距離} 或 null */
function pgrid(){if(PNT.gdoc===doc)return PNT.grid;PNT.grid=PaintCore.grid(doc.mesh.pos,doc.mesh.count,pcent());PNT.gdoc=doc;return PNT.grid}
/* 射線找最近的三角形：用空間格子 (paintcore.js) 只看射線經過的格子，大模型也很快。以前的逐一檢查版本留在 prayAll() 給驗證用 */
function pray(o,d){return pgrid().ray(o,d,phskip())}
function prayAll(o,d){const p=doc.mesh.pos,n=doc.mesh.count,ox=o.x,oy=o.y,oz=o.z,dx=d.x,dy=d.y,dz=d.z;let best=Infinity,bi=-1;
 for(let i=0,j=0;i<n;i++,j+=9){const ax=p[j],ay=p[j+1],az=p[j+2],e1x=p[j+3]-ax,e1y=p[j+4]-ay,e1z=p[j+5]-az,e2x=p[j+6]-ax,e2y=p[j+7]-ay,e2z=p[j+8]-az;
  const px=dy*e2z-dz*e2y,py=dz*e2x-dx*e2z,pz=dx*e2y-dy*e2x,det=e1x*px+e1y*py+e1z*pz;if(det<=1e-12)continue;  /* 背面或平行 */
  const inv=1/det,tx=ox-ax,ty=oy-ay,tz=oz-az,u=(tx*px+ty*py+tz*pz)*inv;if(u<0||u>1)continue;
  const qx=ty*e1z-tz*e1y,qy=tz*e1x-tx*e1z,qz=tx*e1y-ty*e1x,v=(dx*qx+dy*qy+dz*qz)*inv;if(v<0||u+v>1)continue;
  const t=(e2x*qx+e2y*qy+e2z*qz)*inv;if(t>0&&t<best){best=t;bi=i}}
 return bi<0?null:{i:bi,t:best}}
/* 每個三角形的朝向 (單位法向量)：筆刷只塗跟點到的那一面同一側的三角形，薄的地方才不會連背面一起塗到 */
function pnorm(){if(PNT.ndoc===doc)return PNT.nrm;const p=doc.mesh.pos,n=doc.mesh.count,o=new Float32Array(n*3);
 for(let i=0,j=0;i<n;i++,j+=9){const ux=p[j+3]-p[j],uy=p[j+4]-p[j+1],uz=p[j+5]-p[j+2],vx=p[j+6]-p[j],vy=p[j+7]-p[j+1],vz=p[j+8]-p[j+2];
  let x=uy*vz-uz*vy,y=uz*vx-ux*vz,z=ux*vy-uy*vx;const l=Math.hypot(x,y,z)||1;o[i*3]=x/l;o[i*3+1]=y/l;o[i*3+2]=z/l}
 PNT.nrm=o;PNT.ndoc=doc;return o}
function pcent(){if(PNT.cdoc===doc)return PNT.cent;const p=doc.mesh.pos,n=doc.mesh.count,c=new Float32Array(n*3);
 for(let i=0,j=0;i<n;i++,j+=9){c[i*3]=(p[j]+p[j+3]+p[j+6])/3;c[i*3+1]=(p[j+1]+p[j+4]+p[j+7])/3;c[i*3+2]=(p[j+2]+p[j+5]+p[j+8])/3}
 PNT.cent=c;PNT.cdoc=doc;return c}

/* ---------- 改一個三角形 (連同同一物件的其他份)；act 收集復原資料 */
function pcol(k,s){const a=V.obj.col.array,c=PNT.C[s<PNT.C.length?s:0],j=k*9;a[j]=a[j+3]=a[j+6]=c[0];a[j+1]=a[j+4]=a[j+7]=c[1];a[j+2]=a[j+5]=a[j+8]=c[2]}
function psrc(t,slot,act){/* slot: 槽位，或 null = 擦除 (回到物件 / 零件自己的耗材) */
 if(PNT.sup)return ssrc(t,slot==null?0:PNT.supK,act);  /* 畫支撐模式：同一套工具改支撐標記 */
 const M=doc.mesh,S=M.src,oi=S.obj[t],li=S.idx[t],st=pst(doc);if(!st.tri0)st.tri0=M.tri.slice();
 let em=st.edits.get(oi);const prev=em&&em.has(li)?em.get(li):undefined;
 const nowPainted=prev!==undefined?prev!==null:S.painted[t]===1,want=slot==null?S.base[t]:slot;
 if(M.tri[t]===want&&nowPainted===(slot!=null))return;
 if(!em){em=new Map();st.edits.set(oi,em)}
 act.push([oi,li,prev]);
 if(slot==null&&!S.painted[t])em.delete(li);else em.set(li,slot);  /* 原本沒塗、擦掉 = 回到原狀，不用寫 */
 for(const r of S.objs[oi].ranges){const k=r+li,d=slot==null?S.base[k]:slot;M.tri[k]=d;pcol(k,d)}}
function pbrush(p,act,nl,noMirror,part){const slot=PNT.tool==='erase'?null:sel,N=nl&&!PNT.thru?pnorm():null,hits=[],O=doc.mesh.src.obj;
 if(PNT.onlyPart&&part==null)part=PNT.part;const HS=phskip();
 pgrid().near(p,PNT.r,i=>hits.push(i));  /* 只看筆刷附近格子裡的三角形 */
 if(!hits.length){  /* 三角形比筆刷大：筆刷圈裡一個中心點都沒有。改塗最近的那一個，點下去才不會沒反應 */
  const c=pcent();for(let rr=PNT.r*2,k=0;k<8&&!hits.length;k++,rr*=2){let bi=-1,bd=Infinity;pgrid().near(p,rr,i=>{if(N&&N[i*3]*nl.x+N[i*3+1]*nl.y+N[i*3+2]*nl.z<0)return;const d=(c[i*3]-p.x)**2+(c[i*3+1]-p.y)**2+(c[i*3+2]-p.z)**2;if(d<bd){bd=d;bi=i}});if(bi>=0)hits.push(bi)}}
 hits.sort((a,b)=>a-b);  /* 照原本的順序處理 (復原資料跟以前一樣) */
 for(const i of hits){if(N&&N[i*3]*nl.x+N[i*3+1]*nl.y+N[i*3+2]*nl.z<0)continue;  /* 背對點到的那一面：不塗 */
  if(PNT.onlyPart&&part!=null&&O[i]!==part)continue;  /* 只塗點到的那個零件 */
  if(HS&&HS(i))continue;  /* 隱藏的零件不塗 */
  psrc(i,slot,act)}
 if(PNT.sym&&!noMirror){const m=pmirror(p),k=PNT.onlyPart?pnear(m):-1;pbrush(m,act,pmirrorN(nl),true,k>=0?O[k]:null)}}

/* 拖曳時從上一個點連到這一個點：滑鼠移動很快時，中間每隔 0.35 個筆刷半徑補一筆，線才不會斷 */
function pstrokeTo(h){const a=PNT.last,b=h.p,d=a.distanceTo(b),steps=Math.max(1,Math.min(400,Math.ceil(d/(PNT.r*.35))));
 for(let s=1;s<=steps;s++){const f=s/steps;pbrush({x:a.x+(b.x-a.x)*f,y:a.y+(b.y-a.y)*f,z:a.z+(b.z-a.z)*f},PNT.stroke,h.nl)}
 PNT.last=b}

/* Shift+點的直線：在螢幕上從上一筆的終點連到這次點的位置，每隔 3 像素找一次模型表面上的點來塗
   (用 3D 直線的話，遠的兩點之間會從模型內部穿過去，碰不到表面) */
function plineTo(e,act){const v=PNT.lastEnd.w.clone().project(V.cam),rc=V.r.domElement.getBoundingClientRect();
 const x0=rc.left+(v.x+1)/2*rc.width,y0=rc.top+(1-v.y)/2*rc.height,x1=e.clientX,y1=e.clientY,steps=Math.max(1,Math.min(2000,Math.ceil(Math.hypot(x1-x0,y1-y0)/3)));
 for(let s=0;s<=steps;s++){const f=s/steps,h=phit({clientX:x0+(x1-x0)*f,clientY:y0+(y1-y0)*f});if(h)pbrush(h.p,act,h.nl)}}

/* ---------- 左右對稱：對模型左右 (X) 的中線鏡射 */
/* 對稱的中線：模型在 X / Y / Z 三個方向的範圍中點。PNT.ax = 對稱軸 ('x' 左右、'y' 前後、'z' 上下) */
/* 盤上放了好幾個物件時，用「點到的那個物件」自己的中線 (PNT.symItem，按下滑鼠時記下)；沒有就用整個模型 */
function pmid(){if(PNT.mdoc!==doc){PNT.mdoc=doc;PNT.mxs=new Map()}const it=doc.mesh.src&&doc.mesh.src.item,key=it&&PNT.symItem!=null?PNT.symItem:-1;
 if(PNT.mxs.has(key))return PNT.mxs.get(key);const p=doc.mesh.pos,a=[1e30,1e30,1e30],b=[-1e30,-1e30,-1e30];
 for(let i=0,n=doc.mesh.count;i<n;i++){if(key>=0&&it[i]!==key)continue;for(let j=i*9;j<i*9+9;j+=3)for(let k=0;k<3;k++){const v=p[j+k];if(v<a[k])a[k]=v;if(v>b[k])b[k]=v}}
 const m={x:(a[0]+b[0])/2,y:(a[1]+b[1])/2,z:(a[2]+b[2])/2};PNT.mxs.set(key,m);return m}
function psymAt(t){PNT.symItem=doc&&doc.mesh.src&&doc.mesh.src.item&&t!=null&&t>=0?doc.mesh.src.item[t]:null}
function pmidx(){return pmid().x}
function pmirror(p){const a=PNT.ax||'x',q={x:p.x,y:p.y,z:p.z};q[a]=2*pmid()[a]-p[a];return q}
function pmirrorN(n){if(!n)return n;const a=PNT.ax||'x',q={x:n.x,y:n.y,z:n.z};q[a]=-n[a];return q}
function pnear(p){/* 離 p 最近的三角形 (看中心點) */const c=pcent(),n=doc.mesh.count;let best=-1,bd=1e30;
 for(let i=0;i<n;i++){const dx=c[i*3]-p.x,dy=c[i*3+1]-p.y,dz=c[i*3+2]-p.z,d=dx*dx+dy*dy+dz*dz;if(d<bd){bd=d;best=i}}return best}

/* ---------- 填色：從點到的三角形往外擴散，相鄰 (共用頂點) 而且目前同一個耗材的整塊 */
function padj(){if(PNT.adoc===doc)return PNT.adj;const n=doc.mesh.count,nv=n*3,{id,nu}=PaintCore.vertexIds(doc.mesh.pos,n);
 const start=new Int32Array(nu+1);for(let i=0;i<nv;i++)start[id[i]+1]++;for(let i=0;i<nu;i++)start[i+1]+=start[i];
 const tris=new Int32Array(nv),fill=start.slice(0,nu);for(let i=0;i<nv;i++)tris[fill[id[i]]++]=(i/3)|0;
 PNT.adj={id,start,tris};PNT.adoc=doc;return PNT.adj}
function pfill(t,act){const A=padj(),tri=doc.mesh.tri,from=tri[t];if(from===sel)return 0;
 const HSf=phskip(),Nn=PNT.crease?pnorm():null,cosA=Math.cos(30*Math.PI/180);  /* 遇到稜角停下：相鄰三角形朝向差超過 30 度就不跨過去 */
 const seen=new Uint8Array(doc.mesh.count),stack=[t],reg=[];seen[t]=1;
 while(stack.length){const f=stack.pop();reg.push(f);for(let c=0;c<3;c++){const v=A.id[f*3+c];for(let j=A.start[v];j<A.start[v+1];j++){const g=A.tris[j];if(!seen[g]&&tri[g]===from&&!(HSf&&HSf(g))){if(Nn&&Nn[f*3]*Nn[g*3]+Nn[f*3+1]*Nn[g*3+1]+Nn[f*3+2]*Nn[g*3+2]<cosA)continue;seen[g]=1;stack.push(g)}}}}
 for(const f of reg)psrc(f,sel,act);return reg.length}

/* ---------- 取代：整個模型裡用 from 這個耗材的三角形，全部換成目前的耗材 */
/* 整個零件：點到的零件 (同一個原始物件；放了好幾份的會一起變) 全部塗成目前的耗材 */
function ppart(oi,act){const O=doc.mesh.src.obj,n=doc.mesh.count,slot=PNT.tool==='erase'?null:sel,a0=act.length;for(let i=0;i<n;i++)if(O[i]===oi)psrc(i,slot,act);return act.length-a0}
function pswap(from,act){if(from===sel)return 0;const tri=doc.mesh.tri,n=doc.mesh.count,list=[];for(let i=0;i<n;i++)if(tri[i]===from)list.push(i);
 for(const i of list)if(tri[i]===from)psrc(i,sel,act);return list.length}

/* ---------- 清除小色塊：相連、同色、少於 minTris 個三角形的色塊，改成周圍最多的顏色 (多色列印時零星小色點很浪費換料) */
function psmall(minTris){const A=padj(),tri=doc.mesh.tri,n=doc.mesh.count,comp=new Int32Array(n).fill(-1),jobs=[];let nc=0;
 for(let s=0;s<n;s++){if(comp[s]>=0)continue;const col=tri[s],list=[s],nb=new Map();comp[s]=nc;
  for(let q=0;q<list.length;q++){const f=list[q];for(let c=0;c<3;c++){const v=A.id[f*3+c];for(let j=A.start[v];j<A.start[v+1];j++){const g=A.tris[j];
   if(tri[g]===col){if(comp[g]<0){comp[g]=nc;list.push(g)}}else nb.set(tri[g],(nb.get(tri[g])||0)+1)}}}
  if(list.length<minTris&&nb.size){let best=-1,bc=-1;for(const [k,v] of nb)if(v>bc){bc=v;best=k}jobs.push([list,best])}
  nc++}
 return jobs}
/* 清除小色塊 = 找出來 (psmall) + 改成周圍最多的顏色 */
function pclean(minTris,act){const jobs=psmall(minTris),tri=doc.mesh.tri;let changed=0;const keep=sel;
 for(const [list,to] of jobs){sel=to;for(const f of list)if(tri[f]!==to){psrc(f,to,act);changed++}}
 sel=keep;return {blobs:jobs.length,tris:changed}}
function pcleanUI(){const m=Math.max(1,Math.round(+$('#pcmin').value||0));PNT.C=slotColors();const act=[],r=pclean(m,act);PNT.op='清除小色塊';PNT.opSlot=-1;pdone(act);upd3D();
 toast(r.blobs?`已清除 ${r.blobs.toLocaleString()} 個小色塊（${r.tris.toLocaleString()} 個三角形），可以按復原取消`:`沒有少於 ${m} 個三角形的小色塊`)}

/* ---------- 擴大 / 縮小一圈：目前耗材的色塊往外長一圈相鄰三角形，或往內縮一圈 (縮掉的改成旁邊最多的顏色) */
function pnbrs(f,A){const s=[];for(let c=0;c<3;c++){const v=A.id[f*3+c];for(let j=A.start[v];j<A.start[v+1];j++){const g=A.tris[j];if(g!==f)s.push(g)}}return s}
function pgrow(slot,act){const A=padj(),tri=doc.mesh.tri,n=doc.mesh.count,list=[];
 for(let f=0;f<n;f++)if(tri[f]!==slot&&pnbrs(f,A).some(g=>tri[g]===slot))list.push(f);
 const keep=sel;sel=slot;for(const f of list)if(tri[f]!==slot)psrc(f,slot,act);sel=keep;return list.length}
function pshrink(slot,act){const A=padj(),tri=doc.mesh.tri,n=doc.mesh.count,jobs=[];
 for(let f=0;f<n;f++){if(tri[f]!==slot)continue;const cnt=new Map();for(const g of pnbrs(f,A))if(tri[g]!==slot)cnt.set(tri[g],(cnt.get(tri[g])||0)+1);
  if(cnt.size){let b=-1,bc=-1;for(const [k,v] of cnt)if(v>bc){bc=v;b=k}jobs.push([f,b])}}
 const keep=sel;for(const [f,to] of jobs){sel=to;psrc(f,to,act)}sel=keep;return jobs.length}
function pgrowUI(grow){PNT.C=slotColors();const act=[],n=grow?pgrow(sel,act):pshrink(sel,act);PNT.op=grow?'擴大一圈':'縮小一圈';pdone(act);upd3D();
 toast(n?`${sel+1} · ${nameOf(sel)} ${grow?'擴大':'縮小'}了一圈（${n.toLocaleString()} 個三角形），可以按復原取消`:`${sel+1} · ${nameOf(sel)} 沒有可以${grow?'擴大':'縮小'}的地方`)}

/* ---------- 按高度塗：從模型最底下算起 lo ~ hi mm 之間 (看三角形中心點的高度 z) 的三角形，全部塗成目前的耗材 */
function pzrange(){if(PNT.zdoc===doc)return PNT.zr;const p=doc.mesh.pos;let a=1e30,b=-1e30;for(let i=2;i<p.length;i+=3){if(p[i]<a)a=p[i];if(p[i]>b)b=p[i]}
 PNT.zr=[a,b];PNT.zdoc=doc;return PNT.zr}
function pband(lo,hi,act){const [z0]=pzrange(),c=pcent(),n=doc.mesh.count,a=z0+Math.min(lo,hi),b=z0+Math.max(lo,hi),list=[];
 for(let i=0;i<n;i++){const z=c[i*3+2];if(z>=a&&z<=b)list.push(i)}
 for(const i of list)psrc(i,sel,act);return list.length}
/* 條紋：同樣寬度的帶子每隔 step mm 重複一次，一直到模型頂端 (一步，可以復原)。回傳 [三角形數, 條數] */
function pstripes(lo,hi,step,act){const [z0,z1]=pzrange(),a=Math.min(lo,hi),w=Math.abs(hi-lo),c=pcent(),n=doc.mesh.count,H=z1-z0;let cnt=0,k=0;
 for(let s=a;s<=H&&k<2000;s+=step,k++){}
 for(let i=0;i<n;i++){const z=c[i*3+2]-z0-a;if(z<0)continue;const r=z-Math.floor(z/step)*step;if(r<=w){psrc(i,sel,act);cnt++}}
 return [cnt,k]}
function pbandUI(){const lo=+$('#pzlo').value,hi=+$('#pzhi').value;if(!isFinite(lo)||!isFinite(hi)){toast('請輸入高度（mm）');return}
 if($('#pzrep')&&$('#pzrep').checked){const step=+$('#pzstep').value,w=Math.abs(hi-lo);
  if(!(step>0)||step<=w){toast(`重複的間隔要比條紋寬（${w} mm）還大`);$('#pzstep').focus();return}
  PNT.C=slotColors();const act=[],[n,k]=pstripes(lo,hi,step,act);PNT.op='條紋';pdone(act);upd3D();
  toast(n?`已塗 ${k} 條 ${w} mm 寬的條紋（每 ${step} mm 一條，共 ${n.toLocaleString()} 個三角形）成 ${sel+1} · ${nameOf(sel)}`:'這個高度範圍沒有三角形');return}
 PNT.C=slotColors();const act=[],n=pband(lo,hi,act);PNT.op='按高度塗';pdone(act);upd3D();
 toast(n?`已把高度 ${Math.min(lo,hi)}～${Math.max(lo,hi)} mm 的 ${n.toLocaleString()} 個三角形塗成 ${sel+1} · ${nameOf(sel)}`:'這個高度範圍沒有三角形')}

/* ---------- 復原、收尾 */
const PLABEL={brush:'筆刷',erase:'擦除',fill:'填色',swap:'取代',part:'零件',box:'框選',lasso:'套索'};
function pdone(act,keepRedo){if(act.length&&PNT.sup&&act.sup!==false&&!act.label){const er=PNT.tool==='erase'||/擦除/.test(PNT.op||'');act.sup=true;act.label=(PNT.op&&!er&&PNT.op!=='塗色'?PNT.op+'・':'')+(er?'擦除支撐標記':SUPNM[PNT.supK]);act.slot=-1;act.n=act.length}
 if(act.length&&!act.label){act.label=PNT.op||PLABEL[PNT.tool]||'塗色';act.slot=PNT.opSlot!==undefined?PNT.opSlot:PNT.tool==='erase'?null:sel;act.n=act.length}PNT.op=null;PNT.opSlot=undefined;
 if(act.length){const st=pst(doc);st.exported=false;st.undo.push(act);if(st.undo.length>60)st.undo.shift();if(!keepRedo)st.redo=[]}psave();  /* 新的塗色會清掉可以重做的步驟 */
 const M=doc.mesh,u=Array(doc.slots.length).fill(0);for(let i=0;i<M.count;i++)if(M.tri[i]<u.length)u[M.tri[i]]+=M.area?M.area[i]:1;doc.usage=u;  /* 用量 = 各耗材的表面積 */
 V.obj.col.needsUpdate=true;if(PNT.mark)upd3D();req();render();pinfo();phist()}
/* 把一步裡記的每個三角形設回指定的狀態 (undefined = 沒有編輯 / null = 擦除 / 槽位)，回傳反過來的一步 (給重做 / 復原用) */
function papply(act){const st=doc.paint,M=doc.mesh,S=M.src,inv=[];inv.label=act.label;inv.slot=act.slot;inv.n=act.n;PNT.C=slotColors();
 if(act.sup){const ss=sst(doc);inv.sup=true;for(let i=act.length-1;i>=0;i--){const [oi,li,val]=act[i];let em=ss.edits.get(oi);if(!em){em=new Map();ss.edits.set(oi,em)}
  inv.push([oi,li,em.has(li)?em.get(li):undefined]);if(val===undefined)em.delete(li);else em.set(li,val)}if(PNT.on&&PNT.sup)upd3D();return inv}  /* 支撐標記的一步 */
 for(let i=act.length-1;i>=0;i--){const [oi,li,val]=act[i];let em=st.edits.get(oi);if(!em){em=new Map();st.edits.set(oi,em)}
  inv.push([oi,li,em.has(li)?em.get(li):undefined]);
  if(val===undefined)em.delete(li);else em.set(li,val);
  for(const r of S.objs[oi].ranges){const k=r+li,d=val===undefined?st.tri0[k]:val===null?S.base[k]:val;M.tri[k]=d;pcol(k,d)}}
 return inv}
function pundo(){const st=doc&&doc.paint,act=st&&st.undo.pop();if(!act){toast('沒有可以復原的塗色');return}
 (st.redo=st.redo||[]).push(papply(act));pdone([])}
function predo(){const st=doc&&doc.paint,act=st&&st.redo&&st.redo.pop();if(!act){toast('沒有可以重做的塗色');return}
 pdone(papply(act),true)}
/* 歷程：每一步的名稱、耗材、幾個三角形；點一下跳到那一步 (中間的步驟一次復原 / 重做) */
function phist(){const box=$('#phistBox');if(!box||box.hidden)return;const st=doc&&doc.paint,U=st?st.undo:[],R=st&&st.redo?st.redo:[];
 const row=(a,i,done)=>{const s=a.slot,dot=s==null?'<span class="hd er" title="擦除"></span>':s<0?'<span class="hd mx" title="各處不同"></span>':`<span class="hd" style="background:${doc.slots[s]?doc.slots[s].hex:'#888'}"></span>`;
  return `<li><button type="button" data-k="${i}" class="${done?'':'fut'}${done&&i===U.length?' cur':''}" title="${done?'回到做完這一步的樣子':'重做到這一步'}">${dot}<b>${i}.</b> ${esc(a.label||'塗色')}${s!=null&&s>=0?' · '+(s+1)+' '+esc(nameOf(s)):''}<i>${(a.n||a.length).toLocaleString()} 個</i></button></li>`};
 const items=[`<li><button type="button" data-k="0" class="${U.length===0?'cur':''}" title="回到還沒塗之前">開始（還沒塗）</button></li>`];
 U.forEach((a,i)=>items.push(row(a,i+1,true)));for(let j=R.length-1,k=U.length+1;j>=0;j--,k++)items.push(row(R[j],k,false));
 box.innerHTML=`<ol>${items.join('')}</ol>`+(U.length>=60?'<p class="hint">最多記 60 步，更早的已經不能復原</p>':'');const c=box.querySelector('.cur');if(c)c.scrollIntoView({block:'nearest'})}
function pjump(k){const st=doc&&doc.paint;if(!st)return;let g=200;while(st.undo.length>k&&g--)pundo();while(st.undo.length<k&&st.redo&&st.redo.length&&g--)predo()}
/* 按朝向塗：法向量跟正上方 (或正下方) 的夾角在 deg 度以內的三角形，全部塗成目前的耗材 (隱藏的零件不塗)。
   模型座標的 Z 就是列印時的上方。回傳塗了幾個 */
function pfacing(up,deg,act){const N=pnorm(),n=doc.mesh.count,c=Math.cos(Math.max(0,Math.min(90,deg))*Math.PI/180)-1e-6,s=up?1:-1,HS=phskip(),a0=act.length;
 for(let i=0;i<n;i++){if(HS&&HS(i))continue;if(s*N[i*3+2]>=c)psrc(i,sel,act)}return act.length-a0}
function pfacingUI(up){const d=+$('#pfdeg').value;if(!(d>=0&&d<=90)){toast('角度請輸入 0～90');$('#pfdeg').focus();return}
 PNT.C=slotColors();const act=[],n=pfacing(up,d,act);PNT.op=up?'朝上的面':'朝下的面';pdone(act);upd3D();
 toast(n?`已把${up?'朝上':'朝下'}（偏 ${d}° 以內）的 ${n.toLocaleString()} 個三角形塗成 ${sel+1} · ${nameOf(sel)}`:`沒有${up?'朝上':'朝下'}偏 ${d}° 以內、還不是這個耗材的面`)}
/* 漸層：高度 lo～hi 之間，從目前的耗材 (下) 慢慢變成 to (上)。每個三角形用固定的雜湊值決定 (同一個模型每次結果一樣)：
   高度比例 t 越大越可能是 to。範圍外不動。回傳塗了幾個 */
function phash(i){let x=Math.imul(i+1,0x9E3779B1)>>>0;x=(x^(x>>>16))>>>0;x=Math.imul(x,0x45d9f3b)>>>0;x=(x^(x>>>16))>>>0;return x/4294967296}  /* >>>0：XOR 的結果是有號整數，要轉回 0～1 */
function pgradient(lo,hi,to,act){const [z0]=pzrange(),c=pcent(),n=doc.mesh.count,a=Math.min(lo,hi),b=Math.max(lo,hi),HS=phskip(),from=sel,a0=act.length,keep=sel;
 for(let i=0;i<n;i++){if(HS&&HS(i))continue;const z=c[i*3+2]-z0;if(z<a||z>b)continue;const t=b>a?(z-a)/(b-a):1;const s=phash(i)<t?to:from;sel=s;psrc(i,s,act)}
 sel=keep;return act.length-a0}
function pgradUI(){const lo=+$('#pzlo').value,hi=+$('#pzhi').value,to=+$('#pgto').value;if(!isFinite(lo)||!isFinite(hi)||lo===hi){toast('請輸入高度範圍（mm），上下不能一樣');return}
 if(to===sel){toast('漸層的上端要選跟目前不同的耗材');$('#pgto').focus();return}
 PNT.C=slotColors();const act=[],n=pgradient(lo,hi,to,act);PNT.op='漸層';PNT.opSlot=-1;pdone(act);upd3D();
 toast(n?`已在 ${Math.min(lo,hi)}～${Math.max(lo,hi)} mm 做漸層：${sel+1} · ${nameOf(sel)} → ${to+1} · ${nameOf(to)}（${n.toLocaleString()} 個三角形）`:'這個高度範圍沒有三角形')}
/* 漸層上端的耗材選單：耗材有變才重畫 */
function pgtoFill(){const s=$('#pgto');if(!s||!doc)return;const k=doc.slots.map((x,i)=>x.hex+nameOf(i)).join();if(s.dataset.k===k)return;s.dataset.k=k;const v=s.value;
 s.innerHTML=doc.slots.map((x,i)=>`<option value="${i}">${i+1} · ${esc(nameOf(i))}</option>`).join('');s.value=v&&+v<doc.slots.length?v:String(Math.min(1,doc.slots.length-1))}
function pclear(){const st=doc&&doc.paint;if(!st||!pcount())return;if(!confirm('清除這次所有的塗色修改？（檔案原本的塗色會保留）'))return;
 const M=doc.mesh;M.tri.set(st.tri0);st.edits.clear();st.undo=[];st.redo=[];upd3D();pdone([])}

/* ---------- 只亮顯改過的地方：這次沒改到的三角形變暗，方便檢查有沒有漏塗、塗錯 */
function pmarkApply(){if(!PNT.mark||!V.obj||V.obj.kind!=='mesh'||!doc||!doc.mesh||!doc.mesh.src)return;
 const st=doc.paint,S=doc.mesh.src,a=V.obj.col.array,n=doc.mesh.count,bg=V.r.getClearColor(new THREE.Color());
 for(let i=0;i<n;i++){const em=st&&st.edits.get(S.obj[i]);if(em&&em.has(S.idx[i]))continue;
  for(let k=0;k<9;k+=3){const j=i*9+k;a[j]=a[j]*.2+bg.r*.8;a[j+1]=a[j+1]*.2+bg.g*.8;a[j+2]=a[j+2]*.2+bg.b*.8}}
 V.obj.col.needsUpdate=true}
{const rc0=recolor;recolor=function(){rc0.apply(this,arguments);if(PNT.on&&PNT.sup)supPaintAll();else pmarkApply()}}  /* 3D 預覽每次重新上色後再套一次 */
/* ---------- 隱藏零件：暫時把擋住視線的零件藏起來，才塗得到後面的地方。只影響畫面，不會改到匯出的檔案。
   畫面用另一份頂點資料 (隱藏零件的三角形縮成一個點)；點擊、筆刷、填色會跳過隱藏的零件。 */
const phid=()=>doc&&doc.paintHidden;
const phskip=()=>{const H=phid();if(!H||!H.size)return null;const O=doc.mesh.src.obj;return i=>H.has(O[i])};
function phideApply(){if(!V.obj||V.obj.kind!=='mesh'||!doc||!doc.mesh||!doc.mesh.src)return;
 const g=V.obj.o.geometry,H=phid(),pos=doc.mesh.pos;
 if(!H||!H.size){if(g.attributes.position.array!==pos){g.setAttribute('position',new THREE.BufferAttribute(pos,3));req()}return}
 const a=pos.slice(),S=doc.mesh.src;
 for(const oi of H)for(const r of S.objs[oi].ranges)for(let li=0;li<S.objs[oi].n;li++){const j=(r+li)*9;for(let k=3;k<9;k+=3){a[j+k]=a[j];a[j+k+1]=a[j+1];a[j+k+2]=a[j+2]}}
 g.setAttribute('position',new THREE.BufferAttribute(a,3));req()}
function phide(oi){(doc.paintHidden=doc.paintHidden||new Set()).add(oi);phideApply();phideInfo()}
function pshowAll(){if(doc&&doc.paintHidden)doc.paintHidden.clear();phideApply();phideInfo()}
function phideInfo(){const n=phid()?phid().size:0,b=$('#pshowall');if(b){b.disabled=!n;b.textContent=n?`全部顯示（藏了 ${n} 個）`:'全部顯示'}}
/* ---------- 筆刷大小的圈圈 */
function pring(h){if(!V.scene)return;const show=!!h&&PNT.on&&PNT.tool!=='pick'&&PNT.tool!=='fill'&&PNT.tool!=='box'&&PNT.tool!=='part'&&PNT.tool!=='lasso'&&!PNT.box&&!PNT.lasso;
 if(show&&!PNT.ring){const T=THREE;PNT.ring=new T.Mesh(new T.RingGeometry(.86,1,48),new T.MeshBasicMaterial({color:0xffffff,transparent:true,opacity:.95,depthTest:false,side:T.DoubleSide}));
  PNT.ring.renderOrder=999;V.scene.add(PNT.ring);PNT.ring.scale.setScalar(PNT.r);pcur()}
 if(PNT.ring){PNT.ring.visible=show;if(show){PNT.ring.position.copy(h.w);PNT.ring.lookAt(h.w.clone().add(h.n));
  PNT.ring.material.color.set(PNT.tool==='erase'?'#ffffff':pinkHex())}req()}}

/* ---------- 觸控手勢 (跟 Procreate 一樣)：兩指點一下 = 復原、三指點一下 = 重做。
   第一根手指落下時可能已經塗了一點 (或填色已經完成)：第二根手指在 250ms 內落下，就把那一下撤掉、不算一步，可以重做的步驟也還原 */
function ptouchCancel(s0){const st=doc&&doc.paint;
 if(PNT.stroke){const a=PNT.stroke;PNT.stroke=null;V.ctl.enabled=true;papply(a)}  /* 筆刷 / 擦除塗到一半 */
 if(PNT.box)pboxEnd(null);if(PNT.lasso)plassoEnd(null);
 if(st&&st.undo.length>s0.u){papply(st.undo.pop());st.redo=s0.redo}  /* 填色、取代、零件：一點就完成了 */
 if(doc&&doc.paint)pdone([],true)}
function ptouchUndo(redo){const st=doc&&doc.paint,L=st?(redo?st.redo:st.undo):null,a=L&&L.length?L[L.length-1]:null;
 if(redo)predo();else pundo();if(a)toast((redo?'↷ 重做：':'↶ 復原：')+(a.label||'塗色'))}
function bindTouch(el){const T=new Map(),P0=new Map();let g=null;  /* T：還按著的手指 (pointer)；P0：觸控事件的起點；g：這一次手勢 */
 /* pointer 事件和 touch 事件兩邊都看：iPad Safari 三指時常常只送兩根手指的 pointer、最後還送 pointercancel，用 touch 事件補手指數 */
 const begin=()=>{const st=doc&&doc.paint;T.clear();P0.clear();g={t:performance.now(),u:st?st.undo.length:0,redo:st&&st.redo?st.redo.slice():[],n:0,moved:false,late:false,multi:false,done:false}};
 const fresh=()=>!g||g.done;
 const more=n=>{if(!g||g.done)return;if(n>g.n)g.n=n;if(n>=2&&!g.multi){g.multi=true;PNT.multi=true;g.late=performance.now()-g.t>=250;if(!g.late)ptouchCancel(g)}};
 const finish=()=>{if(!g||g.done)return;g.done=true;PNT.multi=false;
  if(!g.late&&!g.moved&&g.n>=2&&performance.now()-g.t<700&&PNT.on)ptouchUndo(g.n>=3)};  /* 兩指 = 復原、三指以上 = 重做 */
 const far=(p,x,y)=>p&&Math.hypot(x-p.x,y-p.y)>12;  /* 動了 = 雙指縮放 / 旋轉，不是點一下 */
 el.addEventListener('pointerdown',e=>{if(!PNT.on||e.pointerType!=='touch')return;if(fresh())begin();T.set(e.pointerId,{x:e.clientX,y:e.clientY});more(T.size)},{capture:true});
 el.addEventListener('pointermove',e=>{if(g&&!g.done&&far(T.get(e.pointerId),e.clientX,e.clientY))g.moved=true},{capture:true});
 const up=e=>{if(!T.delete(e.pointerId))return;if(!T.size)finish()};  /* pointercancel 也算放開 (系統搶走手勢時只會送 cancel) */
 el.addEventListener('pointerup',up,{capture:true});el.addEventListener('pointercancel',up,{capture:true});
 el.addEventListener('touchstart',e=>{if(!PNT.on)return;if(fresh())begin();for(const c of e.changedTouches)P0.set(c.identifier,{x:c.clientX,y:c.clientY});more(e.touches.length)},{capture:true,passive:true});
 el.addEventListener('touchmove',e=>{if(!g||g.done)return;for(const c of e.changedTouches)if(far(P0.get(c.identifier),c.clientX,c.clientY))g.moved=true},{capture:true,passive:true});
 const tend=e=>{if(!e.touches.length)finish()};el.addEventListener('touchend',tend,{capture:true,passive:true});el.addEventListener('touchcancel',tend,{capture:true,passive:true})}
/* ---------- 滑鼠：點在模型上 = 塗 (擋掉旋轉)；點在空白處 = 照常旋轉 */
function bindPaint(){if(PNT.bound||!V.r)return;PNT.bound=true;const el=V.r.domElement;bindTouch(el);
 el.addEventListener('pointerdown',e=>{if(!PNT.on||e.button!==0)return;if(PNT.multi&&e.pointerType==='touch')return;  /* 第二、三根手指：不塗，交給縮放 / 手勢 */
  if(!paintable()){paintMode(false);return}
  if(PNT.tool==='lasso'){e.stopImmediatePropagation();e.preventDefault();plassoStart(e);try{el.setPointerCapture(e.pointerId)}catch(_){};return}
  if(PNT.tool==='box'){e.stopImmediatePropagation();e.preventDefault();pboxStart(e);try{el.setPointerCapture(e.pointerId)}catch(_){};return}  /* 框選：空白處也可以開始拉 */
  const h=phit(e);if(!h)return;e.stopImmediatePropagation();e.preventDefault();
  if((PNT.tool==='pick'||e.altKey)&&!PNT.sup){ppickAt(h.t);return}  /* 吸色工具，或任何工具按著 Alt 點：改用點到的耗材 */
  PNT.C=slotColors();const act=[];if(PNT.sup)act.sup=true;
  PNT.part=doc.mesh.src.obj[h.t];psymAt(h.t);
  if(PNT.tool==='hide'){phide(PNT.part);toast('已隱藏這個零件（「全部顯示」可以恢復；只影響畫面，不會改到檔案）');return}
  if(PNT.tool==='part'){const n=ppart(PNT.part,act);pdone(act);const nm=doc.mesh.src.objs[PNT.part].nm||'這個零件';toast(PNT.sup?(n?`已把「${nm}」整個（${n.toLocaleString()} 個三角形）${PNT.tool==='erase'?'擦掉支撐標記':'標成'+SUPNM[PNT.supK]}`:`「${nm}」已經是這樣了`):n?`已把「${nm}」整個（${n.toLocaleString()} 個三角形）塗成 ${sel+1} · ${nameOf(sel)}`:`「${nm}」已經整個是這個耗材了`);return}
  if(PNT.tool==='swap'){const n=pswap(doc.mesh.tri[h.t],act);pdone(act);toast(n?`已把 ${n.toLocaleString()} 個三角形換成 ${sel+1} · ${nameOf(sel)}`:'點到的已經是這個耗材了');return}
  if(e.shiftKey&&PNT.lastEnd&&PNT.lastEnd.doc===doc&&(PNT.tool==='brush'||PNT.tool==='erase')){  /* Shift+點 = 從上一筆的終點畫直線到這裡 */
   plineTo(e,act);PNT.lastEnd={p:h.p,w:h.w.clone(),doc};PNT.op=PNT.tool==='erase'?'擦除直線':'直線';pdone(act);return}
  if(PNT.tool==='fill'){let n=pfill(h.t,act);if(PNT.sym){const c=pcent(),m=pmirror({x:c[h.t*3],y:c[h.t*3+1],z:c[h.t*3+2]}),k=pnear(m);if(k>=0)n+=pfill(k,act)}
   pdone(act);if(!n)toast('這一塊已經是這個顏色了');return}
  pbrush(h.p,act,h.nl);PNT.stroke=act;PNT.last=h.p;PNT.lastW=h.w.clone();V.ctl.enabled=false;el.setPointerCapture(e.pointerId);V.obj.col.needsUpdate=true;req()},{capture:true});
 el.addEventListener('pointermove',e=>{if(!PNT.on)return;if(PNT.box){pboxMove(e);return}if(PNT.lasso){plassoMove(e);return}PNT.ev=e;if(PNT.raf)return;
  PNT.raf=requestAnimationFrame(()=>{PNT.raf=0;const h=phit(PNT.ev);pring(h);phover(h);
   if(PNT.stroke&&h&&h.p.distanceTo(PNT.last)>=PNT.r*.35){pstrokeTo(h);PNT.lastW=h.w.clone();V.obj.col.needsUpdate=true;req()}})});
 const end=e=>{if(PNT.box){pboxEnd(e);return}if(PNT.lasso){plassoEnd(e);return}if(PNT.stroke){const a=PNT.stroke;PNT.stroke=null;V.ctl.enabled=true;PNT.lastEnd={p:PNT.last,w:PNT.lastW,doc};pdone(a)}};
 el.addEventListener('pointerup',end);el.addEventListener('pointercancel',end);el.addEventListener('pointerleave',()=>{pring(null);phover(null)});
 /* Shift+滾輪 = 調筆刷大小 (不縮放畫面)。有些瀏覽器按 Shift 時滾輪變成橫向，所以 deltaX 也算 */
 el.addEventListener('wheel',e=>{if(!PNT.on||!e.shiftKey)return;const d=e.deltaY||e.deltaX;if(!d)return;e.preventDefault();e.stopImmediatePropagation();
  PNT.v=Math.max(0,Math.min(100,PNT.v+(d<0?5:-5)));$('#psize').value=PNT.v;psize()},{capture:true,passive:false})}

/* ---------- 框選：拖出一個長方形，把框裡「看得到」的三角形都塗成目前的耗材。
   看得到 = 正面朝向鏡頭、而且從鏡頭射過去第一個碰到的就是它（被擋住的不塗）。勾「穿透塗色」就連背面、被擋住的一起塗。
   拉的時候按著 Alt = 框裡的擦掉。隱藏的零件不塗。 */
function pboxStart(e){const el=V.r.domElement,host=el.parentElement;if(getComputedStyle(host).position==='static')host.style.position='relative';
 let d=PNT.boxEl;if(!d){d=PNT.boxEl=document.createElement('div');d.className='pboxsel'}host.append(d);
 PNT.box={x0:e.clientX,y0:e.clientY,x1:e.clientX,y1:e.clientY,erase:e.altKey};pboxDraw();d.hidden=false;V.ctl.enabled=false;pring(null)}
function pboxMove(e){const b=PNT.box;b.x1=e.clientX;b.y1=e.clientY;b.erase=b.erase||e.altKey;pboxDraw()}
function pboxDraw(){const b=PNT.box,d=PNT.boxEl,hr=d.parentElement.getBoundingClientRect();
 d.style.left=(Math.min(b.x0,b.x1)-hr.left)+'px';d.style.top=(Math.min(b.y0,b.y1)-hr.top)+'px';d.style.width=Math.abs(b.x1-b.x0)+'px';d.style.height=Math.abs(b.y1-b.y0)+'px';
 d.classList.toggle('erase',b.erase);d.style.setProperty('--c',b.erase?'#ffffff':pinkHex())}
function pboxEnd(e){const b=PNT.box;PNT.box=null;PNT.boxEl.hidden=true;V.ctl.enabled=true;if(!e)return;  /* Esc = 取消 */
 if(e.clientX!=null){b.x1=e.clientX;b.y1=e.clientY;b.erase=b.erase||e.altKey}
 if(Math.abs(b.x1-b.x0)<4||Math.abs(b.y1-b.y0)<4){toast('框選：按住左鍵拖出一個長方形，框裡看得到的地方會塗成目前的耗材');return}
 const go=()=>{const list=pboxTris(b);if(!list.length){toast('框裡沒有看得到的模型');return}
 PNT.C=slotColors();const act=[],slot=b.erase?null:sel;for(const i of list)psrc(i,slot,act);PNT.op=b.erase?'框選擦除':'框選';PNT.opSlot=slot;pdone(act);
 toast(act.length?`框選：${b.erase?'擦掉':'塗了'} ${act.length.toLocaleString()} 個三角形`:'框裡的地方已經是這個顏色了')};
 if(doc.mesh.count<2e5)return go();  /* 大模型要算一秒左右：先顯示「框選中」，畫面才不會像當機 */
 busy('框選中…',.5);setTimeout(()=>{try{go()}finally{busy(false)}},30)}
/* ---------- 套索：按住拖出任意形狀，放開後把圈起來、看得到的地方塗成目前的耗材 (按著 Alt = 擦掉；Esc 取消) */
function plassoStart(e){const host=V.r.domElement.parentElement;if(getComputedStyle(host).position==='static')host.style.position='relative';
 let s=PNT.lassoEl;if(!s){s=PNT.lassoEl=document.createElementNS('http://www.w3.org/2000/svg','svg');s.setAttribute('class','plasso');s.innerHTML='<polygon/>'}host.append(s);
 PNT.lasso={pts:[{x:e.clientX,y:e.clientY}],erase:e.altKey};s.style.display='';plassoDraw();V.ctl.enabled=false;pring(null)}
function plassoMove(e){const L=PNT.lasso,p=L.pts[L.pts.length-1];L.erase=L.erase||e.altKey;if(Math.hypot(e.clientX-p.x,e.clientY-p.y)>=3){L.pts.push({x:e.clientX,y:e.clientY});plassoDraw()}}
function plassoDraw(){const L=PNT.lasso,s=PNT.lassoEl,hr=s.parentElement.getBoundingClientRect();s.setAttribute('width',hr.width);s.setAttribute('height',hr.height);
 s.querySelector('polygon').setAttribute('points',L.pts.map(p=>(p.x-hr.left).toFixed(1)+','+(p.y-hr.top).toFixed(1)).join(' '));s.classList.toggle('erase',L.erase);s.style.setProperty('--c',L.erase?'#ffffff':pinkHex())}
function plassoEnd(e){const L=PNT.lasso;PNT.lasso=null;PNT.lassoEl.style.display='none';V.ctl.enabled=true;if(!e)return;
 if(e.clientX!=null)L.pts.push({x:e.clientX,y:e.clientY});L.erase=L.erase||e.altKey;
 const xs=L.pts.map(p=>p.x),ys=L.pts.map(p=>p.y),b={x0:Math.min(...xs),x1:Math.max(...xs),y0:Math.min(...ys),y1:Math.max(...ys)};
 if(L.pts.length<3||b.x1-b.x0<4||b.y1-b.y0<4){toast('套索：按住左鍵圈出一塊範圍，放開後圈裡看得到的地方會塗成目前的耗材');return}
 const go=()=>{const list=pboxTris(b,L.pts);if(!list.length){toast('圈裡沒有看得到的模型');return}
  PNT.C=slotColors();const act=[],slot=L.erase?null:sel;for(const i of list)psrc(i,slot,act);PNT.op=L.erase?'套索擦除':'套索';PNT.opSlot=slot;pdone(act);
  toast(act.length?`套索：${L.erase?'擦掉':'塗了'} ${act.length.toLocaleString()} 個三角形`:'圈裡的地方已經是這個顏色了')};
 if(doc.mesh.count<2e5)return go();busy('套索中…',.5);setTimeout(()=>{try{go()}finally{busy(false)}},30)}
/* 回傳框裡看得到的三角形 (照順序)。b 是螢幕座標；poly (可省略) = 套索的多邊形 [{x,y}...]，中心點也要在多邊形裡 */
function pboxTris(b,poly){const T=THREE,el=V.r.domElement,rc=el.getBoundingClientRect(),o3=V.obj.o;o3.updateMatrixWorld();V.cam.updateMatrixWorld();
 const nx=x=>(x-rc.left)/rc.width*2-1,ny=y=>-(y-rc.top)/rc.height*2+1;
 const P=poly&&poly.length>2?poly.map(p=>[nx(p.x),ny(p.y)]):null;
 const inPoly=(px,py)=>{let r=false;for(let i=0,j=P.length-1;i<P.length;j=i++){const [xi,yi]=P[i],[xj,yj]=P[j];if((yi>py)!==(yj>py)&&px<(xj-xi)*(py-yi)/(yj-yi)+xi)r=!r}return r};
 const X0=Math.min(nx(b.x0),nx(b.x1)),X1=Math.max(nx(b.x0),nx(b.x1)),Y0=Math.min(ny(b.y0),ny(b.y1)),Y1=Math.max(ny(b.y0),ny(b.y1));
 const M=new T.Matrix4().multiplyMatrices(V.cam.projectionMatrix,V.cam.matrixWorldInverse).multiply(o3.matrixWorld),m=M.elements;
 const eye=V.cam.position.clone().applyMatrix4(new T.Matrix4().copy(o3.matrixWorld).invert()),ex=eye.x,ey=eye.y,ez=eye.z;
 const c=pcent(),N=pnorm(),n=doc.mesh.count,HS=phskip(),thru=PNT.thru,g=thru?null:pgrid(),out=[],d=new T.Vector3(),o={x:ex,y:ey,z:ez};
 for(let i=0;i<n;i++){const x=c[i*3],y=c[i*3+1],z=c[i*3+2],w=m[3]*x+m[7]*y+m[11]*z+m[15];if(w<=0)continue;
  const px=(m[0]*x+m[4]*y+m[8]*z+m[12])/w;if(px<X0||px>X1)continue;const py=(m[1]*x+m[5]*y+m[9]*z+m[13])/w;if(py<Y0||py>Y1)continue;
  if(P&&!inPoly(px,py))continue;
  if(HS&&HS(i))continue;
  if(!thru){const dx=x-ex,dy=y-ey,dz=z-ez;if(N[i*3]*dx+N[i*3+1]*dy+N[i*3+2]*dz>=0)continue;  /* 背對鏡頭 */
   const L=Math.hypot(dx,dy,dz);d.set(dx/L,dy/L,dz/L);const k=g.ray(o,d,HS);if(!k||(k.i!==i&&k.t<L*(1-1e-4)))continue}  /* 被別的擋住 */
  out.push(i)}
 return out}

/* ---------- 暫存在瀏覽器：重新整理或關掉頁面也不會不見；重新開同一個檔案時可以套用。匯出成功後清掉。
   key = 檔名 + 三角形數，避免套到別的模型。格式 {v:1,e:[[模型檔,物件id,[第幾個,槽位(-1=擦除),...]],...]} */
const pkey=d=>KEY+'paint:'+d.name+':'+d.mesh.count;
let psaveT=0;
function psave(){clearTimeout(psaveT);psaveT=setTimeout(()=>{if(!doc||!doc.mesh||!doc.mesh.src||doc.sample)return;
 const st=doc.paint,S=doc.mesh.src,e=[],s=sserial();
 if(st)for(const [oi,em] of st.edits){if(!em.size)continue;const a=[];for(const [li,s] of em)a.push(li,s==null?-1:s);e.push([S.objs[oi].fp,S.objs[oi].id,a])}
 try{if(e.length||s.length)localStorage.setItem(pkey(doc),JSON.stringify({v:1,e,s}));else localStorage.removeItem(pkey(doc))}
 catch(err){if(!PNT.quotaWarned){PNT.quotaWarned=true;toast('塗色太多，瀏覽器存不下；記得先匯出，重新整理會不見')}}},400)}
function psaved(d){try{const o=JSON.parse(localStorage.getItem(pkey(d))||'null');return o&&o.v===1&&Array.isArray(o.e)&&(o.e.length||Array.isArray(o.s)&&o.s.length)?o:null}catch(e){return null}}
/* 支撐標記的暫存格式：[[模型檔,物件id,[第幾個,0/1/2,...]],...] */
function sserial(){const ss=doc.sup,S=doc.mesh.src,s=[];if(ss)for(const [oi,em] of ss.edits){if(!em.size)continue;const a=[];for(const [li,v] of em)a.push(li,v);s.push([S.objs[oi].fp,S.objs[oi].id,a])}return s}
function prestore(o){/* 套用暫存的塗色 (一步，可以復原) */
 const S=doc.mesh.src,idx=new Map(S.objs.map((ob,i)=>[ob.fp+'#'+ob.id,i])),first=new Map();
 S.objs.forEach((ob,i)=>first.set(i,ob.ranges[0]));
 PNT.C=slotColors();const act=[];act.sup=false;let n=0,miss=0;const sm=PNT.sup;PNT.sup=false;  /* 塗色那部分照塗色處理 */
 for(const [fp,id,a] of o.e){const oi=idx.get(fp+'#'+id);if(oi===undefined){miss++;continue}
  for(let j=0;j<a.length;j+=2){const li=a[j],s=a[j+1];if(li>=S.objs[oi].n)continue;psrc(first.get(oi)+li,s<0?null:s,act);n++}}
 PNT.sup=sm;
 if(Array.isArray(o.s)){const a2=[];a2.sup=true;for(const [fp,id,a] of o.s){const oi=idx.get(fp+'#'+id);if(oi===undefined){miss++;continue}
  for(let j=0;j<a.length;j+=2){const li=a[j],v=a[j+1];if(li>=S.objs[oi].n||!(v===0||v===1||v===2))continue;ssrc(first.get(oi)+li,v,a2);n++}}
  if(a2.length){a2.label='讀回支撐標記';a2.slot=-1;a2.n=a2.length;pst(doc).undo.push(a2)}}
 pdone(act);upd3D();return {n,miss}}
/* ---------- 塗色檔 (.json)：把這次的塗色存成小檔案，換電腦、換瀏覽器或備份用；格式跟瀏覽器暫存一樣，另外記檔名、三角形數、耗材顏色 */
function pserial(){const st=doc.paint,S=doc.mesh.src,e=[];
 if(st)for(const [oi,em] of st.edits){if(!em.size)continue;const a=[];for(const [li,s] of em)a.push(li,s==null?-1:s);e.push([S.objs[oi].fp,S.objs[oi].id,a])}
 return {v:1,app:'3mf-color-mixer',name:doc.name,count:doc.mesh.count,slots:doc.slots.map(s=>s.hex),e,s:sserial()}}
async function pfileSave(){if(!doc||!doc.mesh||(!pcount()&&!scount()))return toast('還沒有塗色或支撐標記可以存');const o=pserial(),name=doc.name.replace(/\.3mf$/i,'')+'-塗色.json';
 await saveFile(new Blob([JSON.stringify(o)],{type:'application/json'}),name,`已存成 ${name}（${(pcount()+scount()).toLocaleString()} 個三角形）`)}
async function pfileLoad(f){if(!f||!doc||!doc.mesh||!doc.mesh.src)return;let o;
 try{o=JSON.parse(await f.text())}catch(e){return toast(f.name+' 不是塗色檔（讀不懂內容）')}
 if(!o||o.v!==1||!Array.isArray(o.e))return toast(f.name+' 不是這個工具存的塗色檔');
 if(o.count!==doc.mesh.count&&!confirm(`這個塗色檔是給「${o.name||'別的模型'}」（${(o.count||0).toLocaleString()} 個三角形）的，目前的模型有 ${doc.mesh.count.toLocaleString()} 個三角形。\n\n形狀不同的話塗色會錯位。仍然要套用嗎？`))return;
 const ns=doc.slots.length;let bad=0;const e=o.e.map(([fp,id,a])=>{const b=[];for(let j=0;j<a.length;j+=2){if(a[j+1]>=ns){bad++;continue}b.push(a[j],a[j+1])}return [fp,id,b]});
 PNT.op='讀塗色檔';PNT.opSlot=-1;const r=prestore({v:1,e,s:Array.isArray(o.s)?o.s:[]});
 toast(`已套用塗色檔：${r.n.toLocaleString()} 個三角形`+(r.miss?`；${r.miss} 個物件在這個模型裡找不到`:'')+(bad?`；${bad} 個用到不存在的耗材，略過`:''),'復原',()=>pundo())}
function pofferRestore(){if(!doc||!doc.mesh||!doc.mesh.src)return;const o=psaved(doc);if(!o)return;
 const n=o.e.concat(o.s||[]).reduce((a,x)=>a+x[2].length/2,0);
 setTimeout(()=>{if(psaved(doc)!==null&&!pcount()&&!scount())toast(`這個檔案有上次沒匯出的塗色（${n.toLocaleString()} 個三角形）`,'套用上次塗色',()=>{const r=prestore(o);
  toast(`已套用 ${r.n.toLocaleString()} 個三角形的塗色`+(r.miss?`（${r.miss} 個物件對不上，略過）`:'')+'，可以按復原取消')})},3200)}
function pexported(n){if(doc&&doc.paint)doc.paint.exported=true;try{localStorage.removeItem(pkey(doc))}catch(e){}
 if(n)setTimeout(()=>toast(`匯出的檔案包含 ${n.toLocaleString()} 個三角形的塗色`),2800)}
{const l0=load;load=async function(){const r=await l0.apply(this,arguments);pofferRestore();return r}}

/* ---------- 匯出前檢查：這次有塗色、而且有小色塊時，先問要不要清除 (多色列印時零星小色點每層都要多換一次料)
   回傳 'go' (照常匯出) / 'cancel' (不匯出)。選「清除後匯出」會先清除 (一步，可以復原) 再回傳 'go'。 */
const PRE_MIN=20;
function paintPreflight(){if(!doc||!doc.mesh||!doc.mesh.src||!pcount())return Promise.resolve('go');
 const jobs=psmall(PRE_MIN);if(!jobs.length)return Promise.resolve('go');
 const tris=jobs.reduce((a,j)=>a+j[0].length,0),d=$('#pre');
 $('#preT').textContent=`模型上有 ${jobs.length.toLocaleString()} 個小色塊（少於 ${PRE_MIN} 個三角形，共 ${tris.toLocaleString()} 個三角形）。多色列印時，每個零星小色點每一層都要多換一次耗材，會變慢、多浪費料。`;
 /* 換料估計：目前、原本、清除後 (在複本上模擬，不動模型) */
 try{const M=doc.mesh,mk=pmasks(),h=playerH(),now=PaintCore.swaps(M.pos,M.count,M.tri,h,mk).swaps,o=PaintCore.swaps(M.pos,M.count,doc.paint.tri0||M.tri,h,mk).swaps,sim=M.tri.slice();for(const [l,to] of jobs)for(const f of l)sim[f]=to;
  const after=PaintCore.swaps(M.pos,M.count,sim,h,mk).swaps;$('#preT').textContent+=`預估換料：原本約 ${o.toLocaleString()} 次，現在約 ${now.toLocaleString()} 次，清除後約 ${after.toLocaleString()} 次${now>after?`（少 ${(now-after).toLocaleString()} 次）`:''}。`}catch(e){}
 return new Promise(res=>{const done=v=>{d.close();res(v)};
  $('#preClean').onclick=()=>{PNT.C=slotColors();const act=[],r=pclean(PRE_MIN,act);PNT.op='清除小色塊';PNT.opSlot=-1;pdone(act);upd3D();toast(`已清除 ${r.blobs} 個小色塊，接著匯出（可以按復原取消清除）`);done('go')};
  $('#preGo').onclick=()=>done('go');$('#preNo').onclick=()=>done('cancel');d.oncancel=e=>{e.preventDefault();done('cancel')};d.showModal()})}
/* ---------- 匯出：把塗色寫進各物件的 <triangle paint_color> (file3mf.js 匯出時呼叫) */
async function paintExport(){const st=doc&&doc.paint,ss=doc&&doc.sup;if((!pcount()&&!scount())||!doc.mesh||!doc.mesh.src)return 0;
 const S=doc.mesh.src,byFile=new Map(),g=fp=>{if(!byFile.has(fp))byFile.set(fp,{c:[],s:[]});return byFile.get(fp)};let n=0;
 if(st)for(const [oi,em] of st.edits){if(!em.size)continue;const ob=S.objs[oi];g(ob.fp).c.push([ob.id,em]);n+=em.size}
 if(ss)for(const [oi,em] of ss.edits){if(!em.size)continue;const ob=S.objs[oi];g(ob.fp).s.push([ob.id,em]);n+=em.size}  /* 支撐標記 → paint_supports */
 for(const [fp,L] of byFile){busy('寫入塗色…',.03);let txt=await zip.file(fp).async('string');for(const [id,em] of L.c)txt=PaintCore.patchObject(txt,id,em,{generic:!!doc.gen});for(const [id,em] of L.s)txt=PaintCore.patchSupports(txt,id,em);zip.file(fp,txt,{createFolders:false})}
 return n}

/* ---------- 介面 */
$('#vpaint').onclick=()=>paintMode(!PNT.on);
$('#pmode').addEventListener('click',e=>{const b=e.target.closest('[data-m]');if(b)pmodeSet(b.dataset.m==='sup')});
$('#psupk').addEventListener('click',e=>{const b=e.target.closest('[data-k]');if(b)psupk(+b.dataset.k)});
$('#psupovh').onchange=e=>{PNT.ovh=e.target.checked;upd3D()};
$('#psupdeg').oninput=e=>{const v=+e.target.value;if(v>=0&&v<=90){PNT.ovd=v;if(PNT.ovh)upd3D();spvSoon()}};
$('#psupclr').onclick=psupClear;
$('#psupprev').onchange=e=>{PNT.spvOn=e.target.checked;spvSoon()};
$('#psupmode').onchange=e=>{if(typeof ExpOpts!=='undefined')ExpOpts.setStype(e.target.value);spvSoon()};
{const pd0=pdone;pdone=function(){const r=pd0.apply(this,arguments);if(PNT.sup)spvSoon();return r}}  /* 畫完一筆就更新預覽 */
{const pm0=paintMode;paintMode=function(){const r=pm0.apply(this,arguments);spvSoon();return r}}
{const ph0=phideApply;phideApply=function(){const r=ph0.apply(this,arguments);if(PNT.sup)spvSoon();return r}}
{const pi0=pinfo;pinfo=function(){pi0.apply(this,arguments);const k=scount(),el=$('#pinfo');if(el&&(k||PNT.sup))el.textContent=PNT.sup?(k?`支撐標記改了 ${k.toLocaleString()} 個三角形，匯出時寫進 3mf`:'畫支撐：綠 = 一定要支撐、紅 = 不要支撐；擦除工具可以擦掉'):el.textContent+`；支撐標記 ${k.toLocaleString()} 個`}}
$('#ptool').addEventListener('click',e=>{const b=e.target.closest('[data-t]');if(!b)return;if(b.dataset.t==='pick'&&PNT.tool==='pick')ppickCancel();else ptool(b.dataset.t)});
$('#psize').addEventListener('input',e=>{PNT.v=+e.target.value;psize()});
$('#pundo').onclick=pundo;
$('#predo').onclick=predo;
$('#phidebtn').onclick=()=>ptool(PNT.tool==='hide'?'brush':'hide');
$('#pshowall').onclick=pshowAll;
$('#pmark').onchange=e=>{PNT.mark=e.target.checked;upd3D()};
$('#pchips').addEventListener('click',e=>{const b=e.target.closest('[data-i]');if(b)pick(+b.dataset.i)});
$('#phelp').onclick=()=>{const b=$('#phelpBox'),open=b.hidden;b.hidden=!open;$('#phelp').setAttribute('aria-expanded',open)};
$('#pthru').onchange=e=>{PNT.thru=e.target.checked};
/* 入門說明：第一次開塗色時顯示，按「知道了」記住不再顯示；說明裡可以再叫出來 */
function ptour(force){const t=$('#ptour');if(!t)return;let seen=false;try{seen=localStorage.getItem(KEY+'tour')==='1'}catch(_){}if(force||!seen)t.hidden=false}
$('#ptourOk').onclick=()=>{$('#ptour').hidden=true;try{localStorage.setItem(KEY+'tour','1')}catch(_){}};
$('#ptourAgain').onclick=()=>{$('#phelpBox').hidden=true;$('#phelp').setAttribute('aria-expanded','false');ptour(true)};
$('#pggo').onclick=pgradUI;$('#pjsave').onclick=pfileSave;$('#pjload').onclick=()=>$('#pjfile').click();$('#pjfile').onchange=e=>{const f=e.target.files[0];e.target.value='';pfileLoad(f)};
$('#pfup').onclick=()=>pfacingUI(true);$('#pfdn').onclick=()=>pfacingUI(false);
$('#phistB').onclick=()=>{const b=$('#phistBox'),on=b.hidden;b.hidden=!on;$('#phistB').setAttribute('aria-expanded',on);phist()};
$('#phistBox').addEventListener('click',e=>{const b=e.target.closest('button[data-k]');if(b)pjump(+b.dataset.k)});
$('#psym').onchange=e=>{PNT.sym=e.target.checked};$('#psymax').onchange=e=>{PNT.ax=e.target.value;try{localStorage.setItem(KEY+'symax',PNT.ax)}catch(_){}};
try{const a=localStorage.getItem(KEY+'symax');if(/^[xyz]$/.test(a||'')){PNT.ax=a;$('#psymax').value=a}}catch(_){}
$('#ppart').onchange=e=>{PNT.onlyPart=e.target.checked};
$('#pcrease').onchange=e=>{PNT.crease=e.target.checked};
$('#pzgo').onclick=pbandUI;
$('#pcgo').onclick=pcleanUI;
$('#pgrow').onclick=()=>pgrowUI(true);
$('#pshrink').onclick=()=>pgrowUI(false);
$('#pclear').onclick=pclear;
MX.won('keydown',e=>{if(!PNT.on||(e.target&&e.target.matches&&e.target.matches('input,textarea')))return;
 if((e.ctrlKey||e.metaKey)&&!e.shiftKey&&e.key.toLowerCase()==='z'){e.preventDefault();e.stopImmediatePropagation();pundo()}
 else if((e.ctrlKey||e.metaKey)&&((e.shiftKey&&e.key.toLowerCase()==='z')||e.key.toLowerCase()==='y')){e.preventDefault();e.stopImmediatePropagation();predo()}
 else if(e.key==='['||e.key===']'){PNT.v=Math.max(0,Math.min(100,PNT.v+(e.key===']'?5:-5)));$('#psize').value=PNT.v;psize()}
 else if(e.key==='Escape'){if(PNT.lasso)plassoEnd(null);else if(PNT.box)pboxEnd(null);else if(typeof Decal!=='undefined'&&Decal.on)Decal.close();else if(PNT.tool==='pick')ppickCancel();else paintMode(false)}
 else if(PNT.sup&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&(e.key==='1'||e.key==='2')){e.preventDefault();psupk(+e.key)}  /* 畫支撐：1 強制、2 禁止 */
 else if(!PNT.sup&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&/^[1-9]$/.test(e.key)){const i=+e.key-1;if(i<doc.slots.length){e.preventDefault();pick(i)}}  /* 數字鍵 1~9 = 選耗材 */
 else if(!e.ctrlKey&&!e.metaKey&&!e.altKey){const t={b:'brush',f:'fill',e:'erase',r:'swap',x:'box',p:'part',l:'lasso',i:'pick'}[e.key.toLowerCase()];if(t){e.preventDefault();if(t==='pick'&&PNT.tool==='pick')ppickCancel();else ptool(t)}
  else if(e.key.toLowerCase()==='h'){e.preventDefault();$('#phistB').click()}else if(e.key==='?'){e.preventDefault();$('#phelp').click()}}},{capture:true});
/* 離開前提醒：有塗色還沒匯出就要關掉 / 重新整理分頁時，先問一下 (塗色有暫存在瀏覽器，但還是提醒) */
MX.won('beforeunload',e=>{if(doc&&doc.paint&&(pcount()||scount())&&!doc.paint.exported){e.preventDefault();e.returnValue=''}});
/* 選了別的耗材 / 換了檔案時更新塗色列；換到不能塗色的來源就關掉塗色 */
{const r0=render;render=function(){r0.apply(this,arguments);if(PNT.on){if(!paintable())paintMode(false);else pinfo()}}}

/* ---------- 游標下的色碼：滑鼠移到模型上，3D 預覽右下角顯示那個地方的耗材編號、名稱、色碼 (混色另外顯示配方和估算色)。
   一般模式、塗色模式都有；滑鼠離開模型就藏起來。每個畫面最多算一次 (requestAnimationFrame) */
{let raf=0,ev=null,last='';
 const box=()=>$('#vpick');
 const hide=()=>{const b=box();if(b&&!b.hidden){b.hidden=true;last=''}};
 function show(e){const b=box();if(!b||!doc||!doc.mesh||!V.obj||V.obj.kind!=='mesh'||!V.r||(typeof PNT!=='undefined'&&(PNT.box||PNT.lasso||PNT.stroke))){hide();return}
  const h=phit(e);if(!h){hide();return}
  const k=doc.mesh.tri[h.t],S=V.cmp?doc.orig:doc.slots,s=S[k];if(!s){hide();return}
  const key=k+'|'+s.hex+(s.alpha||'')+(s.mixed?s.comps.join()+s.ratios.join():'')+V.mode;if(key===last&&!b.hidden)return;last=key;
  const p=s.mixed?mixOf(S,s):null,rec=s.mixed?s.comps.map((c,j)=>(c+1)+' 號 '+Math.round(s.ratios[j]*100)+'%').join(' + '):'';
  const shown=s.mixed&&V.mode==='pred'?p:s.hex;
  b.innerHTML=`<span class="sw" style="background:${s.mixed?shown:swBg(s.hex,s.alpha)}"></span><b>${k+1} · ${esc(nameOf(k))}</b><code>${shown}${!s.mixed&&s.alpha?s.alpha:''}</code>`+(s.mixed?`<small>混色 ${rec}${V.mode==='pred'?' · 檔案顯示色 '+s.hex:' · 估算 '+p}</small>`:'');
  b.hidden=false}
 MX.don('pointermove',e=>{if(!V.r||e.target!==V.r.domElement){if(ev)hide();ev=null;return}ev=e;if(raf)return;raf=requestAnimationFrame(()=>{raf=0;if(ev)show(ev)})},{passive:true});
 MX.don('pointerleave',hide);MX.won('blur',hide);
 window.vpickShow=show;}  /* 測試用 */
