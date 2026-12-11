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
  if(!path)throw new Error('找不到 Metadata/project_settings.config，這可能不是 Bambu Studio 的專案檔');
  const raw=await z.file(path).async('string'),cfg=JSON.parse(raw);
  const cols=cfg.filament_colour;if(!Array.isArray(cols)||!cols.length)throw new Error('設定檔裡沒有 filament_colour');
  const n=cols.length,arr=(k,d)=>Array.isArray(cfg[k])&&cfg[k].length>=n?cfg[k]:Array(n).fill(d);
  const isM=arr('filament_is_mixed','0'),mc=arr('filament_mixed_components',''),mr=arr('filament_mixed_sublayer_ratios',''),fs=arr('filament_settings_id','');
  const slots=cols.map((c,i)=>{const mixed=isM[i]==='1';let comps=[],ratios=[];
   if(mixed){comps=String(mc[i]).split(',').map(x=>parseInt(x,10)-1).filter(x=>x>=0&&x<n);ratios=String(mr[i]).split(',').map(Number);
    if(ratios.length!==comps.length||ratios.some(isNaN))ratios=comps.map(()=>1/comps.length);const t=ratios.reduce((a,b)=>a+b,0)||1;ratios=ratios.map(x=>x/t)}
   return {hex:validHex(c||'')?normHex(c):'#808080',mixed,comps,ratios}});
  busy('分析模型…',.15);
  const pm=await parseModel(z,n);
  stash();
  zip=z;cfgPath=path;cfgObj=cfg;cfgNL=raw.includes('\r\n')?'\r\n':'\n';cfgTail=/\r?\n$/.test(raw)?cfgNL:'';
  doc={name:file.name,slots,orig:clone(slots),usage:pm.usage,mesh:pm.mesh,fil:fs.map(x=>String(x).replace(/ @.*$/,'')),info:{printer:cfg.printer_model||'',layer:cfg.layer_height||''}};
  hist=[];fut=[];sel=Math.max(0,slots.findIndex(s=>s.mixed));cur='file';
  afterLoad();show3D(true);
  const mixedN=slots.filter(s=>s.mixed).length,prev=readSaved(doc.name);
  if(opts?.convertedFrom)
   toast(`已把 ${opts.convertedFrom} 轉成 ${doc.name} 並開啟`,'下載 3mf',()=>saveBlob(opts.convertedBlob,opts.convertedBase));
  else if(prev&&JSON.stringify(prev.orig)===JSON.stringify(doc.orig)&&JSON.stringify(prev.slots)!==JSON.stringify(doc.orig))
   toast(`已載入 ${n} 個耗材。這個檔案有上次沒匯出的編輯`,'套用上次編輯',()=>{snap();doc.slots=prev.slots;commit()});
  else toast(mixedN?`已載入 ${n} 個耗材，其中 ${mixedN} 個是混色`:`已載入 ${n} 個耗材。這個檔案沒有混色耗材，只能調整顏色`);
 }catch(err){toast('無法讀取：'+(err.message||err))}
 busy(false);
}
const at=(a,k)=>{const i=a.indexOf(' '+k+'="');if(i<0)return null;const j=i+k.length+3;return a.slice(j,a.indexOf('"',j))};
function pstate(v){for(let i=v.length-1;i>=0;i--){const x=parseInt(v[i],16);if(x&3)continue;let st=x>>2;if(st===3)st=(parseInt(v[i-1],16)||0)+3;return st}return 0}
const tf=s=>{const a=(s||'').trim().split(/\s+/).map(Number);return a.length===12&&!a.some(isNaN)?a:[1,0,0,0,1,0,0,0,1,0,0,0]};
const tmul=(A,B)=>{const r=[];for(let i=0;i<4;i++)for(let j=0;j<3;j++)r.push((i<3?A[i*3]*B[j]+A[i*3+1]*B[3+j]+A[i*3+2]*B[6+j]:A[9]*B[j]+A[10]*B[3+j]+A[11]*B[6+j]+B[9+j]));return r};
async function parseModelSettings(z){
 const p=Object.keys(z.files).find(k=>/(^|\/)Metadata\/model_settings\.config$/i.test(k));
 const objExt={},partExt={};
 if(!p)return {objExt,partExt};
 try{
  const txt=await z.file(p).async('string');
  const or=/<object\b([^>]*)>([\s\S]*?)<\/object>/g;let om;
  while((om=or.exec(txt))){
   const oid=at(om[1],'id'),body=om[2];if(!oid)continue;
   const head=body.split('<part')[0];
   const oe=head.match(/<metadata\b[^>]*\bkey="extruder"[^>]*\bvalue="(\d+)"/);
   if(oe)objExt[oid]=+oe[1];
   const pr=/<part\b([^>]*)>([\s\S]*?)<\/part>/g;let pm;
   while((pm=pr.exec(body))){
    const pid=at(pm[1],'id');if(!pid)continue;
    const pe=pm[2].match(/<metadata\b[^>]*\bkey="extruder"[^>]*\bvalue="(\d+)"/);
    if(pe)partExt[oid+'#'+pid]=+pe[1];
   }
  }
 }catch(e){}
 return {objExt,partExt};
}
async function parseModel(z,n){
 const {objExt,partExt}=await parseModelSettings(z);
 const files=Object.keys(z.files).filter(p=>/^3D\/.*\.model$/i.test(p)&&!z.files[p].dir),cnt=Array(n).fill(0),objs={};let any=false,items=[],main=files.find(p=>/^3D\/3dmodel\.model$/i.test(p))||files[0];
 for(let f=0;f<files.length;f++){
  const fp=files[f],txt=await z.file(fp).async('string',m=>busy('分析模型…',.15+.75*(f+m.percent/200)/files.length));
  if(fp===main){const ir=/<item\b([^>]*)>/g;let m;while((m=ir.exec(txt)))items.push({id:at(m[1],'objectid'),t:tf(at(m[1],'transform'))})}
  const or=/<object\b([^>]*)>([\s\S]*?)<\/object>/g;let om,k=0;
  while((om=or.exec(txt))){const id=at(om[1],'id'),body=om[2],key=fp+'#'+id,o={id};
   if(body.includes('<mesh')){const vs=[],ts=[],ss=[];const vr=/<vertex\b([^>]*)>/g,tr=/<triangle\b([^>]*)>/g;let m;
    while((m=vr.exec(body)))vs.push(+at(m[1],'x'),+at(m[1],'y'),+at(m[1],'z'));
    while((m=tr.exec(body))){const a=m[1],pc=at(a,'paint_color');const st=pc?pstate(pc):0;ts.push(+at(a,'v1'),+at(a,'v2'),+at(a,'v3'));ss.push(st>0?Math.min(st,n):0);any=true;
     if(++k%60000===0){busy('分析模型…',.15+.75*(f+.5+.5*tr.lastIndex/body.length)/files.length);await tick()}}
    o.v=Float32Array.from(vs);o.t=Uint32Array.from(ts);o.s=Uint8Array.from(ss)}
   if(body.includes('<component')){o.c=[];const cr=/<component\b([^>]*)>/g;let m;while((m=cr.exec(body))){const p=(at(m[1],'p:path')||fp).replace(/^\//,'');o.c.push({id:at(m[1],'objectid'),key:p+'#'+at(m[1],'objectid'),t:tf(at(m[1],'transform'))})}}
   objs[key]=o}
 }
 if(!any)return {usage:null,mesh:null};
 const parts=[],emit=(key,M,depth,rootId,defExt)=>{const o=objs[key];if(!o||depth>8)return;
  if(o.t)parts.push([o,M,defExt]);
  if(o.c)o.c.forEach(c=>{const pe=partExt[rootId+'#'+c.id]||defExt;emit(c.key,tmul(c.t,M),depth+1,rootId,pe)})};
 if(items.length)items.forEach(it=>{const oe=objExt[it.id]||1;emit(main+'#'+it.id,it.t,0,it.id,oe)});
 if(!parts.length)for(const k in objs)if(objs[k].t)parts.push([objs[k],tf(),objExt[objs[k].id]||1]);
 const count=parts.reduce((a,[o])=>a+o.s.length,0),pos=new Float32Array(count*9),tri=new Uint8Array(count);let q=0,r=0;
 for(const [o,M,defExt] of parts){const v=o.v,t=o.t,dSlot=Math.min(Math.max(1,defExt),n)-1;
  for(let i=0;i<o.s.length;i++){const si=o.s[i]>0?o.s[i]-1:dSlot;tri[r++]=si;cnt[si]++;for(let c=0;c<3;c++){const b=t[i*3+c]*3,x=v[b],y=v[b+1],zz=v[b+2];
   pos[q++]=x*M[0]+y*M[3]+zz*M[6]+M[9];pos[q++]=x*M[1]+y*M[4]+zz*M[7]+M[10];pos[q++]=x*M[2]+y*M[5]+zz*M[8]+M[11]}}}
 return {usage:cnt,mesh:{pos,tri,count,big:count>2e6}};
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
  const cfg=clone(cfgObj),f=fields();cfg.filament_colour=f.filament_colour;
  if(Array.isArray(cfg.filament_multi_colour)&&cfg.filament_multi_colour.length===f.filament_colour.length)cfg.filament_multi_colour=f.filament_colour.slice();
  if('filament_mixed_components' in cfg)cfg.filament_mixed_components=f.filament_mixed_components;
  if('filament_mixed_sublayer_ratios' in cfg)cfg.filament_mixed_sublayer_ratios=f.filament_mixed_sublayer_ratios;
  let txt=JSON.stringify(cfg,null,4);if(cfgNL!=='\n')txt=txt.replace(/\n/g,cfgNL);txt+=cfgTail;
  zip.file(cfgPath,txt,{createFolders:false});
  const blob=await zip.generateAsync({type:'blob',compression:'DEFLATE',compressionOptions:{level:6},mimeType:'application/vnd.ms-package.3dmanufacturing-3dmodel+xml'},m=>busy('產生 3mf…',m.percent/100));
  const base=doc.name.replace(/\.3mf$/i,'')+'-edited';
  busy(false);
  await saveBlob(blob,base);
 }catch(err){busy(false);toast('匯出失敗：'+(err.message||err))}
};
$('#copy').onclick=()=>{const f=fields(),t=JSON.stringify(f,null,4);$('#dlgT').value=t.slice(1,-1).replace(/^\n|\n$/g,'');$('#dlg').showModal()};
$('#dlgX').onclick=()=>$('#dlg').close();
$('#dlgC').onclick=async()=>{try{await navigator.clipboard.writeText($('#dlgT').value);toast('已複製')}catch(e){$('#dlgT').select();toast('請按 Ctrl+C 複製選取的文字')}};
