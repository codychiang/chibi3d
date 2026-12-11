/* 載入 3mf（設定、模型、塗色）和匯出。需要 JSZip、app.js、viewer3d.js。 */
/* ---------- loading a 3mf ---------- */
$('#open').onclick=()=>$('#file').click();
$('#file').onchange=e=>{const f=e.target.files[0];if(f)load(f);e.target.value=''};
let dc=0;addEventListener('dragenter',e=>{if([...e.dataTransfer.types].includes('Files')){dc++;$('#drop').classList.add('on')}});
addEventListener('dragleave',()=>{if(--dc<=0){dc=0;$('#drop').classList.remove('on')}});
addEventListener('dragover',e=>e.preventDefault());
addEventListener('drop',e=>{e.preventDefault();dc=0;$('#drop').classList.remove('on');const f=e.dataTransfer.files[0];if(f)load(f)});

async function isBlend(file){
 if(/\.blend$/i.test(file.name))return true;
 try{const u=new Uint8Array(await file.slice(0,7).arrayBuffer());return String.fromCharCode(...u)==='BLENDER'}catch(e){return false}
}
async function load(file,opts){
 if(!opts?.convertedFrom&&typeof Blend2MF!=='undefined'&&await isBlend(file))return Blend2MF.convertBlend(file);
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
    return {hex:validHex(c||'')?normHex(c):'#808080',mixed,comps,ratios}});
   info={printer:cfg.printer_model||'',layer:cfg.layer_height||''};
  }else{/* 一般 3MF（例如 img2print 產生的）：耗材在模型檔的 <basematerials> */
   const mp=mainModel(z);if(!mp)throw new Error('找不到 3D/3dmodel.model，這可能不是 3mf 檔');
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
   toast(`已把 ${opts.convertedFrom} 轉成 ${doc.name} 並開啟`,'下載 3mf',()=>saveBlob(opts.convertedBlob,opts.convertedBase));
  else if(prev&&JSON.stringify(prev.orig)===JSON.stringify(doc.orig)&&JSON.stringify(prev.slots)!==JSON.stringify(doc.orig))
   toast(`已載入 ${n} 個耗材。這個檔案有上次沒匯出的編輯`,'套用上次編輯',()=>{snap();doc.slots=prev.slots;commit()});
  else toast(gen?`已載入 ${n} 個耗材（一般 3MF，不是 Bambu 專案檔，所以沒有混色，只能調整顏色）`:mixedN?`已載入 ${n} 個耗材，其中 ${mixedN} 個是混色`:`已載入 ${n} 個耗材。這個檔案沒有混色耗材，只能調整顏色`);
 }catch(err){toast('無法讀取：'+(err.message||err))}
 busy(false);
}
const at=(a,k)=>{const i=a.indexOf(' '+k+'="');if(i<0)return null;const j=i+k.length+3;return a.slice(j,a.indexOf('"',j))};
function pstate(v){for(let i=v.length-1;i>=0;i--){const x=parseInt(v[i],16);if(x&3)continue;let st=x>>2;if(st===3)st=(parseInt(v[i-1],16)||0)+3;return st}return 0}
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
  while((om=or.exec(txt))){const id=at(om[1],'id'),body=om[2],key=fp+'#'+id,o={nm:unx(at(om[1],'name'))};
   /* 一般 3MF：物件的 pid 指到材質表時，三角形的 p1（沒有就用物件的 pindex）是材質編號（0 起算） */
   const useBM=bmId!=null&&at(om[1],'pid')===bmId,opi=useBM?at(om[1],'pindex'):null;
   if(body.includes('<mesh')){const vs=[],ts=[],ss=[];const vr=/<vertex\b([^>]*)>/g,tr=/<triangle\b([^>]*)>/g;let m;
    while((m=vr.exec(body)))vs.push(+at(m[1],'x'),+at(m[1],'y'),+at(m[1],'z'));
    while((m=tr.exec(body))){const a=m[1],pc=at(a,'paint_color');let st=pc?pstate(pc):0;
     if(!st&&useBM){const p=at(a,'p1')??opi;if(p!=null&&!isNaN(+p))st=+p+1}ts.push(+at(a,'v1'),+at(a,'v2'),+at(a,'v3'));ss.push(st<1?DEF:Math.min(st,n)-1);any=true;
     if(++k%60000===0){busy('分析模型…',.15+.75*(f+.5+.5*tr.lastIndex/body.length)/files.length);await tick()}}
    o.v=Float32Array.from(vs);o.t=Uint32Array.from(ts);o.s=Uint8Array.from(ss)}
   if(body.includes('<component')){o.c=[];const cr=/<component\b([^>]*)>/g;let m;while((m=cr.exec(body))){const p=(at(m[1],'p:path')||fp).replace(/^\//,''),cid=at(m[1],'objectid');o.c.push({key:p+'#'+cid,id:cid,t:tf(at(m[1],'transform'))})}}
   objs[key]=o}
 }
 if(!any)return {usage:null,mesh:null};
 /* 耗材編號：零件自己的 > 物件的 > 1；0 代表沿用上一層 */
 /* 修改器、負體積、支撐阻斷器這類元件不會印出來，不畫也不列 */
 const ok=e=>e>=1&&e<=n,parts=[],info={},
  head=(top,e)=>info[top]||(info[top]={name:(ext.obj[top]||{}).name||objs[main+'#'+top]?.nm||'物件 '+top,e,parts:{}}),
  slot=(top,pid,o,e,own)=>{const h=info[top],k=pid??'_';return h.parts[k]||(h.parts[k]={name:((ext.part[top]||{})[pid]||{}).name||o.nm||(pid?'元件 '+pid:h.name),e,own,base:0,paint:Array(n).fill(0)})},
  emit=(key,M,depth,def,top,pid,own)=>{const o=objs[key];if(!o||depth>8)return;if(o.t)parts.push([o,M,def,slot(top,pid,o,def,own)]);
  if(o.c)o.c.forEach(c=>{const pp=(ext.part[top]||{})[c.id]||{};if(pp.sub&&pp.sub!=='normal_part')return;const e=pp.e|0;emit(c.key,tmul(c.t,M),depth+1,ok(e)?e:def,top,depth?pid:c.id,depth?own:ok(e))})};
 if(items.length)items.forEach(it=>{const e=(ext.obj[it.id]||{}).e|0,d=ok(e)?e:1;head(it.id,d);emit(main+'#'+it.id,it.t,0,d,it.id,null,false)});
 if(!parts.length)for(const k in objs)if(objs[k].t){const id=k.split('#').pop(),e=(ext.obj[id]||{}).e|0,d=ok(e)?e:1;head(id,d);parts.push([objs[k],tf(),d,slot(id,null,objs[k],d,false)])}
 const count=parts.reduce((a,[o])=>a+o.s.length,0),pos=new Float32Array(count*9),tri=new Uint8Array(count);let q=0,r=0;
 for(const [o,M,def,ps] of parts){const v=o.v,t=o.t;
  for(let i=0;i<o.s.length;i++){const raw=o.s[i],s=raw===DEF?def-1:raw;if(raw===DEF)ps.base++;else ps.paint[s]++;tri[r++]=s;cnt[s]++;for(let c=0;c<3;c++){const b=t[i*3+c]*3,x=v[b],y=v[b+1],zz=v[b+2];
   pos[q++]=x*M[0]+y*M[3]+zz*M[6]+M[9];pos[q++]=x*M[1]+y*M[4]+zz*M[7]+M[10];pos[q++]=x*M[2]+y*M[5]+zz*M[8]+M[11]}}}
 const objList=Object.values(info).map(h=>({name:h.name,e:h.e,parts:Object.values(h.parts)})).filter(h=>h.parts.length);
 return {usage:cnt,mesh:{pos,tri,count,big:count>2e6},objs:objList};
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
 filament_colour:S.map(s=>s.hex),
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
async function saveBlob(blob,base){
 // 框架內 claude.use 可能要等比較久才回應；本機直接開啟則不必等。
 const wait=IN_FRAME?20000:4000;
 if(dlP&&IN_FRAME)busy('準備下載…',.5);
 const dl=dlP?await Promise.race([dlP,new Promise(r=>setTimeout(()=>r(null),wait))]):null;
 busy(false);
 if(dl){
  try{await dl.save({filename:base+'.3mf.zip',data:blob});toast('已儲存。下載後把檔名最後的 .zip 刪掉，變回 .3mf 就能用 Bambu Studio 打開')}
  catch(err){const c=err&&err.code;toast(DL_MSG[c]||'這裡無法下載檔案，可以改用「複製設定」把顏色貼回 Bambu Studio')}
 }else if(IN_FRAME){
  toast('這個檢視不能下載檔案，可以改用「複製設定」把顏色貼回 Bambu Studio');
 }else{
  const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=base+'.3mf';document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(a.href),60000);toast('已匯出 '+base+'.3mf');
 }
}
$('#export').onclick=async()=>{
 if(!zip)return;
 busy('產生 3mf…',.02);
 try{
  if(doc.gen)await patchBaseMaterials(doc.gen);
  else{
   const cfg=clone(cfgObj),f=fields();cfg.filament_colour=f.filament_colour;
   if(Array.isArray(cfg.filament_multi_colour)&&cfg.filament_multi_colour.length===f.filament_colour.length)cfg.filament_multi_colour=f.filament_colour.slice();
   if('filament_mixed_components' in cfg)cfg.filament_mixed_components=f.filament_mixed_components;
   if('filament_mixed_sublayer_ratios' in cfg)cfg.filament_mixed_sublayer_ratios=f.filament_mixed_sublayer_ratios;
   let txt=JSON.stringify(cfg,null,4);if(cfgNL!=='\n')txt=txt.replace(/\n/g,cfgNL);txt+=cfgTail;
   zip.file(cfgPath,txt,{createFolders:false});
  }
  const blob=await zip.generateAsync({type:'blob',compression:'DEFLATE',compressionOptions:{level:6},mimeType:'application/vnd.ms-package.3dmanufacturing-3dmodel+xml'},m=>busy('產生 3mf…',m.percent/100));
  const base=doc.name.replace(/\.3mf$/i,'')+'-edited';
  busy(false);
  await saveBlob(blob,base);
 }catch(err){busy(false);toast('匯出失敗：'+(err.message||err))}
};
$('#copy').onclick=()=>{const f=fields(),t=JSON.stringify(f,null,4);$('#dlgT').value=t.slice(1,-1).replace(/^\n|\n$/g,'');$('#dlg').showModal()};
$('#dlgX').onclick=()=>$('#dlg').close();
$('#dlgC').onclick=async()=>{try{await navigator.clipboard.writeText($('#dlgT').value);toast('已複製')}catch(e){$('#dlgT').select();toast('請按 Ctrl+C 複製選取的文字')}};
