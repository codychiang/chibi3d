/* 載入 3mf（設定、模型、塗色）和匯出。需要 JSZip、app.js、viewer3d.js。 */
/* ---------- loading a 3mf ---------- */
$('#open').onclick=()=>$('#file').click();
$('#file').onchange=e=>{const f=e.target.files[0];if(f)load(f);e.target.value=''};
let dc=0;MX.won('dragenter',e=>{if([...e.dataTransfer.types].includes('Files')){dc++;$('#drop').classList.add('on')}});
MX.won('dragleave',()=>{if(--dc<=0){dc=0;$('#drop').classList.remove('on')}});
MX.won('dragover',e=>e.preventDefault());
MX.won('drop',e=>{e.preventDefault();dc=0;$('#drop').classList.remove('on');const f=MeshIn.pickMain(e.dataTransfer.files);if(!f)return;if(typeof Decal!=='undefined'&&Decal.isImg(f))return Decal.fromFile(f);load(f)});  /* 圖片 = 貼圖，其他當 3mf 開 */

async function isBlend(file){
 if(/\.blend$/i.test(file.name))return true;
 try{const u=new Uint8Array(await file.slice(0,7).arrayBuffer());return String.fromCharCode(...u)==='BLENDER'}catch(e){return false}
}
async function load(file,opts){
 if(!opts?.convertedFrom&&typeof Blend2MF!=='undefined'&&(MeshIn.is(file)||await isBlend(file)))return Blend2MF.convertBlend(file);
 if(!window.JSZip)return toast('讀檔工具還沒載入，請確認有網路後重新整理');
 busy('讀取檔案…',.05);
 try{
  const z=await JSZip.loadAsync(file);
  const path=Object.keys(z.files).find(p=>/(^|\/)Metadata\/project_settings\.config$/i.test(p));
  let n,slots,fs,cfg=null,raw='',gen=null,info={printer:'',layer:''};const cache={};
  if(path){/* Bambu Studio 專案檔：耗材在 project_settings.config */
   raw=await z.file(path).async('string');cfg=JSON.parse(raw);
   const cols=cfg.filament_colour;if(!Array.isArray(cols)||!cols.length)throw new Error('設定檔裡沒有 filament_colour');
   n=cols.length;const arr=(k,d)=>Array.isArray(cfg[k])&&cfg[k].length>=n?cfg[k]:Array(n).fill(d);
   const isM=arr('filament_is_mixed','0'),mc=arr('filament_mixed_components',''),mr=arr('filament_mixed_sublayer_ratios','');fs=arr('filament_settings_id','');
   slots=cols.map((c,i)=>{const mixed=isM[i]==='1';let comps=[],ratios=[];
    if(mixed){comps=String(mc[i]).split(',').map(x=>parseInt(x,10)-1).filter(x=>x>=0&&x<n);ratios=String(mr[i]).split(',').map(Number);
     if(ratios.length!==comps.length||ratios.some(isNaN))ratios=comps.map(()=>1/comps.length);const t=ratios.reduce((a,b)=>a+b,0)||1;ratios=ratios.map(x=>x/t)}
    const cm=/^#?([0-9a-f]{6})([0-9a-f]{2})?$/i.exec(String(c||'').trim());  /* 8 碼 = 最後兩碼是透明度 (Bambu 的透明線材、支撐槽) */
    return {hex:cm?'#'+cm[1].toUpperCase():'#808080',...(cm&&cm[2]?{alpha:cm[2].toUpperCase()}:{}),mixed,comps,ratios,...(/PLA Palette/i.test(fs[i]||'')?{pal:true}:{})}});
   info={printer:cfg.printer_model||'',layer:cfg.layer_height||''};
  }else{/* 一般 3MF（例如 img2print 產生的）：耗材在模型檔的 <basematerials> */
   const mp=mainModel(z);if(!mp)throw new Error('壓縮檔裡找不到 3D 模型（3D/3dmodel.model），這可能不是 3MF 檔，或檔案已損毀');
   const txt=cache[mp]=await z.file(mp).async('string',m=>busy('讀取模型…',.05+.1*m.percent/100));
   const bm=readBaseMaterials(txt);
   if(!bm)throw new Error('這個 3mf 沒有耗材顏色設定（沒有 Metadata/project_settings.config，模型裡也沒有 basematerials）');
   n=bm.mats.length;slots=bm.mats.map(m=>({hex:m.hex,mixed:false,comps:[],ratios:[]}));fs=bm.mats.map(m=>m.name);
   gen={path:mp,id:bm.id,app:bm.app};info={printer:bm.app?'由 '+bm.app+' 產生':'一般 3MF',layer:''};
  }
  busy('分析模型…',.15);
  const pm=await parseModel(z,n,await readExtruders(z),cache,gen&&gen.id);
  stash();
  zip=z;cfgPath=path||'';cfgObj=cfg;cfgNL=raw.includes('\r\n')?'\r\n':'\n';cfgTail=/\r?\n$/.test(raw)?cfgNL:'';
  doc={name:file.name,slots,orig:clone(slots),usage:pm.usage,mesh:pm.mesh,objs:pm.objs||null,gen,fil:fs.map(x=>String(x).replace(/ @.*$/,'')),info};
  hist=[];fut=[];sel=Math.max(0,slots.findIndex(s=>s.mixed));cur='file';
  afterLoad();show3D(true);
  const mixedN=slots.filter(s=>s.mixed).length,prev=readSaved(doc.name);
  if(opts?.convertedFrom)
   toast(`轉換完成，還沒存檔：${doc.name}`,'存檔',()=>saveBlob(opts.convertedBlob,opts.convertedBase));
  else if(prev&&JSON.stringify(prev.orig)===JSON.stringify(doc.orig)&&JSON.stringify(prev.slots)!==JSON.stringify(doc.orig))
   toast(`已載入 ${n} 個耗材。這個檔案有上次沒匯出的編輯`,'套用上次編輯',()=>{snap();doc.slots=prev.slots;commit()});
  else toast(gen?`已載入 ${n} 個耗材（一般 3MF，不是 Bambu 專案檔，所以沒有混色，只能調整顏色）`:mixedN?`已載入 ${n} 個耗材，其中 ${mixedN} 個是混色`:`已載入 ${n} 個耗材。這個檔案沒有混色耗材，只能調整顏色`);
 }catch(err){toast(await loadErr(err,file))}
 busy(false);
}
/* 開檔失敗時，把技術性的錯誤翻成使用者看得懂、知道下一步怎麼做的說明 */
async function loadErr(err,file){
 const m=String(err&&err.message||err||''),nm=file&&file.name||'這個檔案',ext=(nm.match(/\.([a-z0-9]+)$/i)||[,''])[1].toLowerCase();
 if(/[\u4e00-\u9fff]/.test(m))return '無法讀取 '+nm+'：'+m;  /* 我們自己丟的錯誤，本來就是中文說明 */
 let h='';try{h=String.fromCharCode(...new Uint8Array(await file.slice(0,8).arrayBuffer()))}catch(e){}
 if(file&&file.size===0)return nm+' 是空的（0 位元組），可能下載或複製還沒完成。請重新下載後再開。';
 if(ext==='stl'||/^solid/i.test(h))return nm+' 是 STL 檔，裡面只有形狀、沒有耗材顏色。請先用 Bambu Studio 開啟、設定耗材後另存成 .3mf 再來。';
 if(['gltf','fbx','ply','step','stp','amf','gcode','png','jpg','jpeg'].includes(ext))return nm+' 是 .'+ext+' 檔，這裡只能開 .3mf、.blend、.glb、.obj。請先轉成其中一種再開。';
 if(!h.startsWith('PK'))return nm+' 不是 3MF 檔。3MF 其實是 zip 壓縮檔，但這個檔案不是；可能副檔名被改過，或檔案已經損毀。';
 if(err instanceof SyntaxError)return nm+' 裡的專案設定（Metadata/project_settings.config）壞掉了，無法解析。請用 Bambu Studio 開啟後重新存檔。';
 if(err instanceof RangeError||/memory|allocation/i.test(m))return nm+' 太大，瀏覽器記憶體不夠。請關掉其他分頁後再試一次。';
 if(/zip|central directory|end of data|corrupt|crc|compression|deflate/i.test(m))return nm+' 不完整或已損毀（可能下載中斷）。請重新下載，或從 Bambu Studio 重新匯出一次。';
 return '無法讀取 '+nm+'：'+m;
}
const at=(a,k)=>{const i=a.indexOf(' '+k+'="');if(i<0)return null;const j=i+k.length+3;return a.slice(j,a.indexOf('"',j))};
/* 狀態 3 以上：C 後面每個 F 加 15，最後一個 nibble 再加上去 (Bambu 支援 18 個以上耗材的記法，例如 DFFC = 3+15+15+13 = 46) */
function pstate(v){for(let i=v.length-1;i>=0;i--){const x=parseInt(v[i],16);if(x&3)continue;let st=x>>2;if(st===3){let j=i-1,y=0;while(j>=0&&(y=parseInt(v[j],16))===15){st+=15;j--}if(j>=0)st+=y|0}return st}return 0}
const tf=s=>{const a=(s||'').trim().split(/\s+/).map(Number);return a.length===12&&!a.some(isNaN)?a:[1,0,0,0,1,0,0,0,1,0,0,0]};
const tmul=(A,B)=>{const r=[];for(let i=0;i<4;i++)for(let j=0;j<3;j++)r.push((i<3?A[i*3]*B[j]+A[i*3+1]*B[3+j]+A[i*3+2]*B[6+j]:A[9]*B[j]+A[10]*B[3+j]+A[11]*B[6+j]+B[9+j]));return r};
/* 沒塗色的三角形用物件/零件設定的耗材（model_settings.config 的 extruder），不是一律用耗材 1 */
const unx=s=>s==null?'':s.replace(/&(lt|gt|quot|apos|amp|#\d+|#x[0-9a-f]+);/gi,(m,e)=>({lt:'<',gt:'>',quot:'"',apos:"'",amp:'&'}[e.toLowerCase()]??String.fromCodePoint(e[1]==='x'||e[1]==='X'?parseInt(e.slice(2),16):+e.slice(1))));
async function readExtruders(z){
 /* obj[物件id]={e:耗材,name}，part[物件id][元件id]={e,name,sub} */
 const p=Object.keys(z.files).find(p=>/(^|\/)Metadata\/model_settings\.config$/i.test(p)),obj={},part={};if(!p)return {obj,part};
 const txt=await z.file(p).async('string'),meta=(s,k)=>{const m=new RegExp(`<metadata\\b[^>]*\\bkey="${k}"[^>]*\\bvalue="([^"]*)"`).exec(s);return m?m[1]:null};
 const or=/<object\b([^>]*)>([\s\S]*?)<\/object>/g;let om;
 while((om=or.exec(txt))){const id=at(om[1],'id'),body=om[2];if(!id)continue;const own=body.replace(/<part\b[\s\S]*?<\/part>/g,'');
  obj[id]={e:+meta(own,'extruder')|0,name:unx(meta(own,'name'))};part[id]={};
  const pr=/<part\b([^>]*)>([\s\S]*?)<\/part>/g;let pm;while((pm=pr.exec(body))){const pid=at(pm[1],'id');if(pid)part[id][pid]={e:+meta(pm[2],'extruder')|0,name:unx(meta(pm[2],'name')),sub:at(pm[1],'subtype')||'normal_part'}}}
 return {obj,part};
}
const DEF=255;/* 三角形沒塗色的記號，組裝時換成該零件的耗材 */
const modelFiles=z=>Object.keys(z.files).filter(p=>/^3D\/.*\.model$/i.test(p)&&!z.files[p].dir);
const mainModel=z=>{const f=modelFiles(z);return f.find(p=>/^3D\/3dmodel\.model$/i.test(p))||f[0]};
/* 一般 3MF 的材質表：<basematerials id><base name displaycolor="#RRGGBB(AA)"/>，取第一組 */
function readBaseMaterials(txt){
 const m=/<basematerials\b([^>]*)>([\s\S]*?)<\/basematerials>/.exec(txt);if(!m)return null;
 const mats=[],br=/<base\b([^>]*)\/?>/g;let b;
 while((b=br.exec(m[2]))){const c=at(b[1],'displaycolor')||'';mats.push({name:unx(at(b[1],'name'))||'材質 '+(mats.length+1),hex:/^#[0-9a-f]{6}/i.test(c)?c.slice(0,7).toUpperCase():'#808080'})}
 if(!mats.length)return null;
 const app=/<metadata\s+name="Application"\s*>([^<]*)</.exec(txt.slice(0,4000));
 return {id:at(m[1],'id'),mats,app:app?unx(app[1]).trim():''};
}
async function parseModel(z,n,ext={obj:{},part:{}},cache={},bmId=null){
 const files=modelFiles(z),cnt=Array(n).fill(0),objs={};let any=false,items=[],main=mainModel(z);
 for(let f=0;f<files.length;f++){
  const fp=files[f],txt=cache[fp]??await z.file(fp).async('string',m=>busy('分析模型…',.15+.75*(f+m.percent/200)/files.length));delete cache[fp];
  if(fp===main){const ir=/<item\b([^>]*)>/g;let m;while((m=ir.exec(txt)))items.push({id:at(m[1],'objectid'),t:tf(at(m[1],'transform'))})}
  const or=/<object\b([^>]*)>([\s\S]*?)<\/object>/g;let om,k=0;
  while((om=or.exec(txt))){const id=at(om[1],'id'),body=om[2],key=fp+'#'+id,o={nm:unx(at(om[1],'name')),fp,id};
   /* 一般 3MF：物件的 pid 指到材質表時，三角形的 p1（沒有就用物件的 pindex）是材質編號（0 起算） */
   const useBM=bmId!=null&&at(om[1],'pid')===bmId,opi=useBM?at(om[1],'pindex'):null;
   if(body.includes('<mesh')){const vs=[],ts=[],ss=[],ps=[];let anyP=false;const vr=/<vertex\b([^>]*)>/g,tr=/<triangle\b([^>]*)>/g;let m;
    while((m=vr.exec(body)))vs.push(+at(m[1],'x'),+at(m[1],'y'),+at(m[1],'z'));
    while((m=tr.exec(body))){const a=m[1],pc=at(a,'paint_color'),pp=at(a,'paint_supports');let st=pc?pstate(pc):0;{const v=pp?pstate(pp):0;ps.push(v===1||v===2?v:0);if(v===1||v===2)anyP=true}  /* 支撐繪製：1 強制、2 禁止 */
     if(!st&&useBM){const p=at(a,'p1')??opi;if(p!=null&&!isNaN(+p))st=+p+1}ts.push(+at(a,'v1'),+at(a,'v2'),+at(a,'v3'));ss.push(st<1?DEF:Math.min(st,n)-1);any=true;
     if(++k%60000===0){busy('分析模型…',.15+.75*(f+.5+.5*tr.lastIndex/body.length)/files.length);await tick()}}
    o.v=Float32Array.from(vs);o.t=Uint32Array.from(ts);o.s=Uint8Array.from(ss);if(anyP)o.p=Uint8Array.from(ps)}
   if(body.includes('<component')){o.c=[];const cr=/<component\b([^>]*)>/g;let m;while((m=cr.exec(body))){const p=(at(m[1],'p:path')||fp).replace(/^\//,''),cid=at(m[1],'objectid');o.c.push({key:p+'#'+cid,id:cid,t:tf(at(m[1],'transform'))})}}
   objs[key]=o}
 }
 if(!any)return {usage:null,mesh:null};
 /* 耗材編號：零件自己的 > 物件的 > 1；0 代表沿用上一層 */
 /* 修改器、負體積、支撐阻斷器這類元件不會印出來，不畫也不列 */
 const ok=e=>e>=1&&e<=n,parts=[],info={},
  head=(top,e)=>info[top]||(info[top]={name:(ext.obj[top]||{}).name||objs[main+'#'+top]?.nm||'物件 '+top,e,parts:{}}),
  slot=(top,pid,o,e,own)=>{const h=info[top],k=pid??'_';return h.parts[k]||(h.parts[k]={name:((ext.part[top]||{})[pid]||{}).name||o.nm||(pid?'元件 '+pid:h.name),e,own,base:0,paint:Array(n).fill(0)})},
  emit=(key,M,depth,def,top,pid,own,ii)=>{const o=objs[key];if(!o||depth>8)return;if(o.t)parts.push([o,M,def,slot(top,pid,o,def,own),ii]);
  if(o.c)o.c.forEach(c=>{const pp=(ext.part[top]||{})[c.id]||{};if(pp.sub&&pp.sub!=='normal_part')return;const e=pp.e|0;emit(c.key,tmul(c.t,M),depth+1,ok(e)?e:def,top,depth?pid:c.id,depth?own:ok(e),ii)})};
 if(items.length)items.forEach((it,ii)=>{const e=(ext.obj[it.id]||{}).e|0,d=ok(e)?e:1;head(it.id,d);emit(main+'#'+it.id,it.t,0,d,it.id,null,false,ii)});
 if(!parts.length)for(const k in objs)if(objs[k].t){const id=k.split('#').pop(),e=(ext.obj[id]||{}).e|0,d=ok(e)?e:1;head(id,d);parts.push([objs[k],tf(),d,slot(id,null,objs[k],d,false),parts.length])}
 const count=parts.reduce((a,[o])=>a+o.s.length,0),pos=new Float32Array(count*9),tri=new Uint8Array(count);let q=0,r=0;
 /* 塗色用：每個畫出來的三角形是哪個原始物件的第幾個三角形 (同一個物件可能被放好幾次，都要一起改)、
    沒塗色時用哪個耗材 (base)、原本有沒有塗色 (painted) */
 const area=new Float32Array(count),srcObj=new Int32Array(count),srcIdx=new Uint32Array(count),base=new Uint8Array(count),painted=new Uint8Array(count),sup0=new Uint8Array(count),item=new Int32Array(count),pobjs=[],pidx=new Map();
 for(const [o,M,def,ps,ii] of parts){const v=o.v,t=o.t;
  let oi=pidx.get(o);if(oi===undefined){oi=pobjs.length;pidx.set(o,oi);pobjs.push({fp:o.fp,id:o.id,n:o.s.length,ranges:[],nm:ps.name})}
  pobjs[oi].ranges.push(r);
  for(let i=0;i<o.s.length;i++){const raw=o.s[i],s=raw===DEF?def-1:raw,q0=q;
   srcObj[r]=oi;srcIdx[r]=i;if(o.p)sup0[r]=o.p[i];item[r]=ii|0;base[r]=def-1;painted[r]=raw===DEF?0:1;tri[r]=s;for(let c=0;c<3;c++){const b=t[i*3+c]*3,x=v[b],y=v[b+1],zz=v[b+2];
   pos[q++]=x*M[0]+y*M[3]+zz*M[6]+M[9];pos[q++]=x*M[1]+y*M[4]+zz*M[7]+M[10];pos[q++]=x*M[2]+y*M[5]+zz*M[8]+M[11]}
   /* 用量用表面積算 (三角形大小差很多，數個數會高估細節多的地方)：放到列印座標後的面積 mm² */
   const ux=pos[q0+3]-pos[q0],uy=pos[q0+4]-pos[q0+1],uz=pos[q0+5]-pos[q0+2],wx=pos[q0+6]-pos[q0],wy=pos[q0+7]-pos[q0+1],wz=pos[q0+8]-pos[q0+2];
   const ar=Math.hypot(uy*wz-uz*wy,uz*wx-ux*wz,ux*wy-uy*wx)/2;area[r++]=ar;cnt[s]+=ar;if(raw===DEF)ps.base+=ar;else ps.paint[s]+=ar}}
 const objList=Object.values(info).map(h=>({name:h.name,e:h.e,parts:Object.values(h.parts)})).filter(h=>h.parts.length);
 return {usage:cnt,mesh:{pos,tri,area,count,big:count>2e6,src:{obj:srcObj,idx:srcIdx,base,painted,sup0,item,objs:pobjs}},objs:objList};
}
function afterLoad(){
 const ids=['hedgehog','cmykw'].concat(srcs.file||cur==='file'?['file']:[]);
 $('#seg').innerHTML=ids.map(id=>`<button data-src="${id}" aria-pressed="${id===cur}" title="${id==='file'?esc((cur==='file'?doc:srcs.file.doc).name):''}">${esc(id==='file'?(cur==='file'?doc:srcs.file.doc).name:SAMPLES[id].label)}</button>`).join('');
 const m=[];if(doc.info.printer)m.push(doc.info.printer);m.push(`${doc.slots.filter(s=>!s.mixed).length} 實體 + ${doc.slots.filter(s=>s.mixed).length} 混色`);
 $('#meta').innerHTML=m.map(x=>`<span class="chip">${esc(x)}</span>`).join(' ');
 $('#expT').textContent=zip?'匯出 3mf':'請先載入 3mf';
 $('#export').disabled=!zip;
 render();
}

/* ---------- export ---------- */
function fields(){const S=doc.slots;return{
 filament_colour:S.map(s=>s.hex+(s.alpha||'')),
 filament_mixed_components:S.map(s=>s.mixed?s.comps.map(c=>c+1).join(','):''),
 filament_mixed_sublayer_ratios:S.map(s=>{if(!s.mixed)return '';const r=s.ratios.map(v=>Math.round(v*1e4));r[r.length-1]+=1e4-r.reduce((a,b)=>a+b,0);return r.map(v=>(v/1e4).toFixed(4)).join(',')})}}
/* 一般 3MF 匯出：只改材質表裡每個 <base> 的 displaycolor（保留原本的透明度），模型不動 */
async function patchBaseMaterials(g){
 busy('產生 3mf…',.05);
 const txt=await zip.file(g.path).async('string');let i=0,hit=false;
 const re=new RegExp(`(<basematerials\\b[^>]*\\bid="${g.id}"[^>]*>)([\\s\\S]*?)(</basematerials>)`);
 const out=txt.replace(re,(m,a,b,c)=>{hit=true;return a+b.replace(/<base\b[^>]*\/?>/g,tag=>{const s=doc.slots[i++];if(!s)return tag;
  return /\bdisplaycolor="/.test(tag)?tag.replace(/(\bdisplaycolor=")#[0-9a-f]{6}([0-9a-f]{2})?"/i,(x,p,al)=>p+s.hex+(al||'')+'"'):tag.replace(/\s*\/?>$/,e=>` displaycolor="${s.hex}"`+e)})+c});
 if(!hit)throw new Error('找不到材質表 basematerials');
 zip.file(g.path,out,{createFolders:false});
}
/* 在 claude.ai 的 sandbox iframe 裡，<a download> 會被靜默擋掉，只能走 downloads capability。 */
const IN_FRAME=(()=>{try{return window.self!==window.top}catch(e){return true}})();
let dlP=null;try{if(window.claude&&claude.use)dlP=claude.use('downloads').catch(()=>null)}catch(e){}
const DL_MSG={declined:'已取消下載',rate_limited:'已有下載確認視窗開著，請稍後再試',
 host_unavailable:'這個 App 無法存檔，請改用瀏覽器或電腦開啟這個頁面',too_large:'檔案太大，無法在這裡下載'};
async function saveBlob(blob,base,more){/* more：後面還有一個檔案要存 (Chibi3D 用：先不跳檔案總管) */
 // 框架內 claude.use 可能要等比較久才回應；本機直接開啟則不必等。
 const wait=IN_FRAME?20000:4000;
 if(dlP&&IN_FRAME)busy('準備下載…',.5);
 const dl=dlP?await Promise.race([dlP,new Promise(r=>setTimeout(()=>r(null),wait))]):null;
 busy(false);
 if(dl){
  try{await dl.save({filename:base+'.3mf.zip',data:blob});toast('已儲存。下載後把檔名最後的 .zip 刪掉，變回 .3mf 就能用 Bambu Studio 打開');return true}
  catch(err){const c=err&&err.code;toast(DL_MSG[c]||'這裡無法下載檔案，可以改用「複製設定」把顏色貼回 Bambu Studio');return false}
 }else if(IN_FRAME){
  toast('這個檢視不能下載檔案，可以改用「複製設定」把顏色貼回 Bambu Studio');return false
 }else{
  const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=base+'.3mf';MX.layer.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(a.href),60000);toast('已匯出 '+base+'.3mf');return true
 }
}
/* 匯出時兩種格式都存：開的檔案是其中一種 (一般 / Bambu 專案)，另一種用畫面上的模型 (含塗色) 重新寫一份。
   一般 → 專案：套 P3C 範本，顏色都當實體線材；專案 → 一般：混色槽改成預測的混色結果顏色 */
const outName=s=>doc.name.replace(/\.3mf$/i,'').replace(/-edited(\(\d+\))?$/,'').replace(/-(Bambu專案|一般3MF)(\(\d+\))?$/,'')+s;
async function exportOther(fmt){
 const cols=await ToMix.collections(Uint8Array.from({length:256},(_,i)=>i)),base=outName(fmt==='bambu'?'-Bambu專案':'-一般3MF');
 if(fmt==='bambu')return {base,blob:await Blend2MF.build3mf({collections:cols},
  {slots:doc.slots.map(s=>({...s,fil:s.fil||'basic'})),matches:[],printOpts:ExpOpts.opts()},base,p=>busy('產生 3mf…',p))};
 const hx8=(h,a)=>h.toUpperCase()+(a||'FF'),esc1=s=>String(s).replace(/[&<>"]/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[m]));
 const mats=doc.slots.map((s,i)=>`<base name="${esc1('印材 '+(i+1))}" displaycolor="${hx8(mixOf(doc.slots,s),s.alpha)}"/>`).join('');
 const out=['<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:slic3rpe="http://schemas.slic3r.org/3mf/2017/06">'
  +`<metadata name="Title">${esc1(base)}</metadata><metadata name="Application">Chibi3D</metadata><resources><basematerials id="1">${mats}</basematerials>`];
 const code=doc.slots.map((_,i)=>PaintCore.code(i));
 for(let k=0;k<cols.length;k++){const pt=cols[k].objects[0].parts[0],v=pt.verts,f=pt.tris,s=pt.slots;let b=[];
  const flush=()=>{out.push(b.join(''));b=[]};
  out.push(`<object id="${k+2}" type="model" name="${esc1(cols[k].name)}" pid="1" pindex="${pt.ext-1}"><mesh><vertices>`);
  for(let i=0;i<v.length;i+=3){b.push(`<vertex x="${v[i].toFixed(4)}" y="${v[i+1].toFixed(4)}" z="${v[i+2].toFixed(4)}"/>`);if(b.length>50000)flush()}
  flush();out.push('</vertices><triangles>');
  for(let i=0;i<s.length;i++){const q=s[i],u=pt.sup?pt.sup[i]:0;
   b.push(`<triangle v1="${f[i*3]}" v2="${f[i*3+1]}" v3="${f[i*3+2]}" pid="1" p1="${q}" paint_color="${code[q]}" slic3rpe:mmu_segmentation="${code[q]}"${u===1?' paint_supports="4"':u===2?' paint_supports="8"':''}/>`);
   if(b.length>50000){flush();busy('產生 3mf…',.2+.4*(k+i/s.length)/cols.length);await tick()}}
  flush();out.push('</triangles></mesh></object>')}
 out.push(`</resources><build>${cols.map((_,k)=>`<item objectid="${k+2}"/>`).join('')}</build></model>`);
 const z=new JSZip(),H='<?xml version="1.0" encoding="UTF-8"?>\n';
 z.file('[Content_Types].xml',H+'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>');
 z.file('_rels/.rels',H+'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>',{createFolders:false});
 z.file('3D/3dmodel.model',new Blob(out),{createFolders:false});
 return {base,blob:await z.generateAsync({type:'blob',compression:'DEFLATE',compressionOptions:{level:6},mimeType:'application/vnd.ms-package.3dmanufacturing-3dmodel+xml'},m=>busy('產生 3mf…',.6+.4*m.percent/100))};
}
$('#export').onclick=async()=>{
 if(!zip)return;
 if(typeof paintPreflight==='function'&&await paintPreflight()==='cancel')return;  /* 匯出前檢查 (paint3d.js) */
 busy('產生 3mf…',.02);
 try{
  const painted=typeof paintExport==='function'?await paintExport():0;/* 3D 塗色 (paint3d.js) 寫進模型檔 */
  {const eo=typeof ExpOpts!=='undefined'?ExpOpts.opts():null;if(eo&&!eo.support&&typeof supHas==='function'&&supHas(1))toast('模型上有畫「強制支撐」，但匯出選項沒開支撐：Bambu Studio 可能不會長支撐（匯出旁的 ▾ 可以打開）')}
  if(doc.gen)await patchBaseMaterials(doc.gen);
  else{
   const cfg=clone(cfgObj),f=fields();cfg.filament_colour=f.filament_colour;
   if(typeof ExpOpts!=='undefined')Blend2MF.applyPrintOpts(cfg,ExpOpts.opts());  /* 匯出選項：支撐、省料 */
   if(Array.isArray(cfg.filament_multi_colour)&&cfg.filament_multi_colour.length===f.filament_colour.length)cfg.filament_multi_colour=f.filament_colour.slice();
   if('filament_mixed_components' in cfg)cfg.filament_mixed_components=f.filament_mixed_components;
   if('filament_mixed_sublayer_ratios' in cfg)cfg.filament_mixed_sublayer_ratios=f.filament_mixed_sublayer_ratios;
   let txt=JSON.stringify(cfg,null,4);if(cfgNL!=='\n')txt=txt.replace(/\n/g,cfgNL);txt+=cfgTail;
   zip.file(cfgPath,txt,{createFolders:false});
  }
  const blob=await zip.generateAsync({type:'blob',compression:'DEFLATE',compressionOptions:{level:6},mimeType:'application/vnd.ms-package.3dmanufacturing-3dmodel+xml'},m=>busy('產生 3mf…',m.percent/100));
  /* 兩種格式都存，用途不同：專案檔會帶入印表機、耗材、列印設定；一般 3MF 沿用 Bambu Studio 目前的設定。專案檔最後存 (檔案總管會選取它) */
  const own=doc.gen?'general':'bambu',ownBase=outName(doc.gen?'-一般3MF':'-Bambu專案');let other=null,why='';
  if(doc.mesh&&doc.mesh.count)try{other=await exportOther(doc.gen?'bambu':'general')}catch(e){why=e.message||String(e)}
  busy(false);
  const list=[{base:ownBase,blob}];if(other)list[own==='general'?'push':'unshift'](other);
  let saved=true;for(let i=0;i<list.length&&saved;i++)saved=await saveBlob(list[i].blob,list[i].base,i<list.length-1);
  if(saved)toast(other?'已存兩個檔案：Bambu 專案檔（帶列印設定）和一般 3MF（只有模型和顏色）':`已存成 ${ownBase}.3mf${why?'；另一種格式沒有做成：'+why:''}`);
  if(saved&&typeof pexported==='function')pexported(painted);/* 匯出成功：清掉暫存的塗色、告訴使用者寫了多少 */
 }catch(err){busy(false);toast('匯出失敗：'+(err.message||err))}
};
$('#copy').onclick=()=>{const f=fields(),t=JSON.stringify(f,null,4);$('#dlgT').value=t.slice(1,-1).replace(/^\n|\n$/g,'');$('#dlg').showModal()};
$('#dlgX').onclick=()=>$('#dlg').close();
$('#dlgC').onclick=async()=>{try{await navigator.clipboard.writeText($('#dlgT').value);toast('已複製')}catch(e){$('#dlgT').select();toast('請按 Ctrl+C 複製選取的文字')}};
