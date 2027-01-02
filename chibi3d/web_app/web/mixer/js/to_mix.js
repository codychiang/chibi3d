/* 轉成混色專案：把目前開著的 3MF（包含還沒匯出的 3D 塗色）改成用少數實體線材混出所有顏色，產生 Bambu Lab P3C 的新專案檔再開啟。
   組合 (順序一律 C M Y W K)：CMYWK = Bambu PLA Palette（新組合）、CMYWK+膚色（加 PLA Lite 膚色）、CMYW = Bambu PLA Basic（舊組合）、CMYW+黑（舊組合再加一卷黑，只直接用），預設都含一個白色 PETG Basic 支撐面；
   每個組合都能任意新增、刪除線材 (含支撐)、點色塊選顏色和線材種類，也能存成自訂1、自訂2…。
   每個線材 {id, hex, alpha?, fil}，fil = palette | basic | lite | petg。透明的和 PETG Basic 不參與混色 (Bambu 只混同一種材料)，照樣佔一個實體槽位；
   PLA Basic／Lite 的黑色不透明、混進去會蓋色：只直接用，不進配方 (solo)。第一個 PETG Basic 當支撐面。配方用跟 Bambu 一樣的混色預測 (fmixer.js)，轉出來的檔案寫各自的 Bambu 線材型號。
   可以「保留原色」（直接當實體線材、不混色），可以指定每個實體線材的編號 (預設照字母在名稱裡的順序：C M Y W K)，混色接在後面。
   需要 color.js、colormatch.js、blend2mf.js、paintcore.js、file3mf.js、app.js、colorpick.js。 */
const ToMix=(()=>{
 const SK=KEY+'mixcvt',MAXN=7;
 const NM={C:'青 Cyan',M:'洋紅 Magenta',Y:'黃 Yellow',K:'黑 Key',W:'白 White',S:'膚色 Skin'};
 const PALHEX={C:'#0090DA',M:'#E24585',Y:'#FCE300',K:'#000000',W:'#FFFFFF'},PALCODE={C:'18600',M:'18200',Y:'18400',K:'18101',W:'18100'};
 const BASHEX={C:'#0086D6',M:'#EC008C',Y:'#FEC600',K:'#000000',W:'#FFFFFF'};
 const SUP=()=>({id:'b:SUP',hex:'#FFFFFF',fil:'petg'});  /* 支撐：PETG Basic 白 */
 const pe=L=>({id:'b:'+L,hex:PALHEX[L],fil:'palette',L});
 /* 內建組合 (預設清單)。順序 = 預設編號 */
 const SER={cmykw:{name:'CMYWK',sub:'Bambu PLA Palette・新組合',desc:'Bambu PLA Palette（新組合）',def:()=>[...'CMYWK'].map(pe).concat(SUP())},
  cmykws:{name:'CMYWK+膚色',sub:'Palette + PLA Lite 膚色',desc:'Bambu PLA Palette + 第 6 色 PLA Lite 淺膚色',def:()=>[...'CMYWK'].map(pe).concat({id:'b:S',hex:'#ECC3B2',fil:'lite',L:'S'},SUP())},
  cmyk:{name:'CMYW',sub:'Bambu PLA Basic・舊組合',desc:'Bambu PLA Basic（舊組合）',def:()=>[...'CMYW'].map(L=>({id:'b:'+L,hex:BASHEX[L],fil:'basic',L})).concat(SUP())},
  cmykwb:{name:'CMYW+黑',sub:'Bambu PLA Basic・黑不混色',desc:'Bambu PLA Basic（舊組合）+ 黑（只直接用，不混色）',def:()=>[...'CMYWK'].map(L=>({id:'b:'+L,hex:BASHEX[L],fil:'basic',L})).concat(SUP())}};
 const FILNM={palette:'Bambu PLA Palette',basic:'Bambu PLA Basic',lite:'Bambu PLA Lite',petg:'Bambu PETG Basic'};
 const PALC={};for(const L in PALHEX)PALC[PALHEX[L]]=L;
 const filOf=(h,a)=>a?'petg':PALC[h]?'palette':h==='#ECC3B2'?'lite':'basic';  /* 舊資料沒有種類時，依顏色猜 */
 const isSolo=e=>!e.alpha&&e.fil!=='palette'&&e.fil!=='petg'&&ColorMatch.isBlack(e.hex);  /* 不透明的黑：只直接用 */
 const mixable=e=>!e.alpha&&e.fil!=='petg'&&!isSolo(e);  /* 透明、PETG Basic 不參與混色 */
 const nmOf=e=>e.fil==='petg'?`支撐面（PETG ${hname(e.hex)}）`:e.alpha?'透明':e.L&&NM[e.L]&&(e.hex===PALHEX[e.L]||e.hex===BASHEX[e.L]||e.L==='S'&&e.hex==='#ECC3B2')?NM[e.L]:PALC[e.hex]?NM[PALC[e.hex]]:e.hex==='#ECC3B2'?NM.S:hname(e.hex);
 const rid=()=>'u'+Math.random().toString(36).slice(2,8);
 const clone=o=>JSON.parse(JSON.stringify(o));
 let S=null,st=null;  /* S：記住的設定；st：這次對話框 */
 const preOf=()=>/^p:/.test(S.set)?S.presets.find(p=>'p:'+p.id===S.set):null;  /* 存好的自訂組合 */
 /* P3C 噴頭：S.nozzles[0..6] = 機器 1～7 號噴頭裝的線材 (null = 空噴頭)；專案編號 = 噴頭位置，固定 */
 const isMy=()=>S.set==='my';
 const NOZ0=()=>[pe('C'),pe('M'),pe('Y'),pe('W'),pe('K'),null,SUP()];  /* 預設：1 青、2 洋紅、3 黃、4 白、5 黑、6 空、7 PETG 支撐 */
 const padOn=()=>isMy()||S.pad;  /* P3C 噴頭一定是混色從 8 號開始 */
 const listFor=k=>{if(k==='my')return S.nozzles.filter(Boolean);if(/^p:/.test(k)){const p=S.presets.find(x=>'p:'+x.id===k);return p?p.list:[]}return SER[k]?SER[k].def():[]};
 const listOf=()=>listFor(S.set);  /* 內建組合永遠是預設清單 */
 /* 某個組合目前的 1～7 號排法 (不含保留原色、專色)：照記住的編號，沒記的照清單順序，PETG 支撐放最後一個空號碼 */
 function layoutOf(k){const L0=listFor(k),ids=L0.map(e=>e.id);let L=(S.order[k]||[]).slice(0,MAXN);while(L.length<MAXN)L.push(null);L=L.map(x=>x&&ids.includes(x)?x:null);
  for(const e of L0)if(!L.includes(e.id)){if(e.fil==='petg'){const j=L.lastIndexOf(null);if(j>=0){L[j]=e.id;continue}}L[L.indexOf(null)]=e.id}
  return L.map(id=>id?clone(L0.find(e=>e.id===id)):null)}
 const nextName=()=>{let n=1;while(S.presets.some(p=>p.name==='自訂'+n))n++;return '自訂'+n};
 /* 要修改、刪除、增加線材時呼叫：內建組合不改，自動另存成「自訂N」並切過去 (編號排法一起帶過去)；已經是自訂組合就直接改 */
 function editList(){const p=preOf();if(p)return p.list;const id=Date.now().toString(36)+Math.random().toString(36).slice(2,4),name=nextName(),from=SER[S.set].name;
  S.presets.push({id,name,from:S.set,list:SER[S.set].def()});if(S.order[S.set])S.order['p:'+id]=S.order[S.set].slice();S.set='p:'+id;
  toast(`已另存成「${name}」（從 ${from} 改的；${from} 本身不變）`);return preOf().list}
 const famOf=()=>{if(isMy())return {name:'P3C 噴頭',desc:'P3C 噴頭：1～7 號 = 機器的噴頭位置（固定）'};const p=preOf();return p?{name:p.name,desc:'存好的自訂組合'}:SER[S.set]};
 const maxF=()=>MAXN;
 /* 舊版設定轉成新格式：cols (內建組合改過的顏色)、sup:false (沒有支撐)、custom / presets 的 cols (只有色碼) */
 function conv(h,i){const H=String(h).slice(0,7).toUpperCase(),a=String(h).slice(7).toUpperCase()||undefined;return {id:'u'+i,hex:H,...(a?{alpha:a}:{}),fil:filOf(H,a)}}
 /* 透明 PETG 支撐一律換成白色 (1.46.0 起) */
 const petgW=e=>{if(e.fil==='petg'&&e.alpha){delete e.alpha;e.hex='#FFFFFF'}return e};
 function cleanList(L){return (Array.isArray(L)?L:[]).filter(e=>e&&validHex(String(e.hex||''))).map(e=>({id:String(e.id||rid()),hex:normHex(e.hex),...(e.alpha?{alpha:String(e.alpha).toUpperCase()}:{}),fil:e.fil==='petghf'?'petg':FILNM[e.fil]?e.fil:filOf(normHex(e.hex),e.alpha),...(e.L?{L:e.L}:{})})).map(petgW).slice(0,MAXN)}
 function loadS(){let s=null;try{s=JSON.parse(localStorage.getItem(SK)||'null')}catch(e){}
  s=s&&typeof s==='object'?s:{};const lists={};
  if(s.lists&&typeof s.lists==='object'){for(const k in SER)if(Array.isArray(s.lists[k]))lists[k]=cleanList(s.lists[k])}
  else{for(const k of ['cmykw','cmykws','cmyk']){const c=(s.cols||{})[k];let L=SER[k].def();if(c)L.forEach(e=>{if(e.L&&validHex(c[e.L]||''))e.hex=normHex(c[e.L])});if(s.sup===false)L=L.filter(e=>e.fil!=='petg');
   if(c||s.sup===false)lists[k]=L}}
  const presets=(Array.isArray(s.presets)?s.presets:[]).filter(p=>p&&(Array.isArray(p.list)||Array.isArray(p.cols))).map(p=>({id:String(p.id),name:String(p.name||'自訂'),...(SER[p.from]?{from:p.from}:{}),list:Array.isArray(p.list)?cleanList(p.list):p.cols.filter(h=>/^#?[0-9a-f]{6}([0-9a-f]{2})?$/i.test(h)).map(conv).map(petgW).slice(0,MAXN)})).filter(p=>p.list.length);
  let set=s.set==='my'||SER[s.set]?s.set:/^p:/.test(s.set||'')&&presets.some(p=>'p:'+p.id===s.set)?s.set:s.set==='custom'?'cmykws':'cmykw';
  set='my';  /* 1.43.7 起只有一套 P3C 噴頭；組合按鈕 = 套用到噴頭 */
  const nozzles=Array.isArray(s.nozzles)&&s.nozzles.length===MAXN?s.nozzles.map(e=>e?cleanList([e])[0]||null:null):null;
  for(const k in lists)if(JSON.stringify(lists[k])!==JSON.stringify(SER[k].def())){let n=1;while(presets.some(p=>p.name==='自訂'+n))n++;const id='m'+k;if(presets.some(p=>p.id===id))continue;presets.push({id,name:'自訂'+n,from:k,list:lists[k]});if(set===k)set='p:'+id}  /* 舊版改過的內建組合 → 自訂組合 */
  return {set,myV:1,nozzles:nozzles||NOZ0(),presets,spot:s.spotV===2&&s.spot==='auto'?'auto':'none',spotV:2,pad:s.pad!==false,supOn:s.supOn!==false,saving:s.saving!==false,order:s.order&&typeof s.order==='object'?s.order:{},cur:typeof s.cur==='string'&&presets.some(p=>p.id===s.cur)?s.cur:null,lastNoz:typeof s.lastNoz==='string'?s.lastNoz.replace(/\["#[0-9A-F]{6}","[0-9A-F]{2}","petg"\]/g,'["#FFFFFF","","petg"]'):null}}
 const saveS=()=>{try{localStorage.setItem(SK,JSON.stringify(S))}catch(e){}};
 /* 目前組合的實體線材 */
 function basePhys(){return listOf().map(e=>({hex:e.hex,alpha:e.alpha,nm:nmOf(e),code:e.fil==='palette'&&PALC[e.hex]?PALCODE[PALC[e.hex]]:'',key:e.id,L:e.L,pal:e.fil==='palette',fil:e.fil,solo:isSolo(e),mix:mixable(e)}))}
 /* 原本的顏色：模型裡實際用到的耗材 (三角形數 > 0)，用量用表面積 */
 function materials(){const M=doc.mesh,n=doc.slots.length,cnt=new Float64Array(n),tc=new Uint32Array(n);
  for(let i=0;i<M.count;i++){const s=M.tri[i];if(s<n){tc[s]++;cnt[s]+=M.area?M.area[i]:1}}
  const tot=cnt.reduce((a,b)=>a+b,0)||1,out=[];
  for(let i=0;i<n;i++)if(tc[i])out.push({hex:doc.slots[i].hex,name:`${i+1} · ${nameOf(i)}`,old:i,triCount:tc[i],share:cnt[i]/tot});
  return out}
 /* 保留原色：st.keep 記住使用者勾的 (照勾的順序)，組合放不下的暫時不套用，切回有空位的組合會自動恢復 */
 const effKeep=()=>[...st.keep].slice(0,Math.max(0,maxF()-listOf().length));
 /* 計算配方，再照編號排實體線材 (實體在前、混色在後)。
    st.layout：1～7 號各放哪個實體線材 (id，null = 空)。S.pad = 混色從 8 號開始，空的號碼留空槽；關掉就把實體擠在一起。
    不參與混色的線材 (透明、PETG Basic) 不交給配色，直接放進編號裡 */
 function plan(){const mats=st.mats,keep=effKeep().map(o=>mats.findIndex(m=>m.old===o)).filter(i=>i>=0);
  const M=maxF(),all=basePhys(),clear=all.filter(p=>!p.mix&&!p.solo),mixP=all.filter(p=>p.mix||p.solo);
  const force={};mats.forEach((m,k)=>{const key=st.force.get(m.old);if(key==null)return;const j=mixP.findIndex(p=>p.key===key);if(j>=0)force[k]=j});  /* 直接用某一卷原色 */
  const P=ColorMatch.planPalette(mats,mixP,{autoSpot:S.spot==='auto',maxNozzles:M-clear.length,keep,force,isolate:true,noMerge:true,pal:false});
  const nP=P.slots.filter(s=>!s.mixed).length,keys=[...P.slots.slice(0,nP).map(s=>s.key),...clear.map(p=>p.key)];
  /* 預設編號 = 清單順序 (保留原色、專色接在後面) */
  const order0=[...all.map(p=>p.key),...keys.filter(k=>!all.some(p=>p.key===k))];
  let L=(isMy()?S.nozzles.map(e=>e?e.id:null):(S.order[S.set]||[])).slice(0,M);while(L.length<M)L.push(null);
  L=L.map(k=>k&&keys.includes(k)?k:null);const isPetg=k=>{const p=all.find(x=>x.key===k);return !!p&&p.fil==='petg'};
  for(const k of order0)if(keys.includes(k)&&!L.includes(k)){if(padOn()&&isPetg(k)){const e=L.lastIndexOf(null);if(e>=0){L[e]=k;continue}}L[L.indexOf(null)]=k}  /* 新出現的放進第一個空號碼；PETG 支撐放最後一個空號碼 (預設 7 號) */
  st.layout=L;const lay=padOn()?L:L.filter(k=>k);
  const perm=lay.map(k=>{if(!k)return null;const c=clear.find(p=>p.key===k);return c?{hex:c.hex,alpha:c.alpha,mixed:false,comps:[],ratios:[],nm:c.nm,key:c.key,clear:true,support:c.fil==='petg',fil:c.fil}:keys.indexOf(k)});
  for(let i=nP;i<P.slots.length;i++)perm.push(i);
  const fb={};all.forEach(p=>fb[p.key]=p.fil);
  const R=ColorMatch.reorderPlan(P,perm),f0=(mixP[0]&&mixP[0].fil)||'basic';
  R.over=R.slots.some((s,i)=>!s.mixed&&!s.empty&&i>=MAXN)||R.slots.filter(s=>!s.mixed&&!s.empty).length>MAXN;
  R.slots.forEach(s=>{if(s.clear)return;s.fil=s.mixed?(R.slots[s.comps[0]]&&R.slots[s.comps[0]].fil)||f0:s.empty?f0:s.kept||s.spot?'basic':fb[s.key]||f0});
  return R}
 /* 每卷線的用量 (原本耗材的表面積比例)：dir = 直接用 (某個原本的顏色整個用這卷線印、保留原色)，inm = 在混色裡 (照配方比例拆) */
 function usage(P){const n=P.slots.length,dir=new Float64Array(n),inm=new Float64Array(n),dirW=[...Array(n)].map(()=>[]),mixW=[...Array(n)].map(()=>new Set());
  st.mats.forEach((m,k)=>{const r=P.matches[k];if(!r)return;if(r.mixed){r.comps.forEach((c,j)=>{inm[c]+=m.share*r.ratios[j];mixW[c].add(r.slotIndex)})}else{dir[r.slotIndex]+=m.share;dirW[r.slotIndex].push(m.name)}});
  return {dir,inm,dirW,mixW}}
 /* 轉出來的檔案：只放有用到的原色 (照第 1 區的號碼順序，從 1 號開始) + 開支撐時的支撐線材，混色緊接在後面。
    沒用到的線材不會被任何配方引用，丟掉是安全的 (reorderPlan 只重新編號留下來的)。noz = 它在第 1 區的號碼 */
 function outPlan(P){const U=usage(P),sup=supSlot(P),keep=[],mix=[];
  P.slots.forEach((s,i)=>{if(s.mixed){mix.push(i);return}if(s.empty)return;if(U.dir[i]>=.0005||U.inm[i]>=.0005||S.supOn&&i+1===sup)keep.push(i)});
  const perm=[...keep,...mix],O=ColorMatch.reorderPlan(P,perm);O.slots.forEach((s,j)=>{if(!s.mixed)s.noz=perm[j]+1});return O}
 /* 支撐面用的線材：第一個 PETG Basic，回傳 1 起算的編號 */
 const supSlot=P=>P.slots.findIndex(s=>!s.mixed&&s.fil==='petg')+1;
 const dot=(h,s=14,a)=>`<span class="dot" style="background:${swBg(h,a)};width:${s}px;height:${s}px;margin:0 5px 0 0;vertical-align:-3px"></span>`;
 /* 噴頭一修改就自動存成自訂組合：從內建組合改 → 新增「自訂N」；從自訂組合改 → 直接改那個自訂組合。
    S.cur = 目前對應的自訂組合 id；S.lastNoz = 上次的噴頭內容 (比對有沒有改) */
 const nozKey=()=>JSON.stringify(S.nozzles.map(n=>n?[n.hex,n.alpha||'',n.fil]:null));
 const putPre=p=>{const L=S.nozzles.map(x=>x?{...clone(x),id:rid()}:null);p.list=L.filter(Boolean);S.order['p:'+p.id]=L.map(x=>x?x.id:null)};
 function autoSave(){const k=nozKey();if(S.lastNoz==null){S.lastNoz=k;saveS();return}if(k===S.lastNoz)return;S.lastNoz=k;
  let p=S.presets.find(x=>x.id===S.cur);if(!p&&!S.nozzles.some(Boolean)){saveS();return}
  if(p)putPre(p);else{p={id:Date.now().toString(36),name:nextName(),from:'cmykw'};putPre(p);S.presets.push(p);S.cur=p.id;toast(`已自動存成「${p.name}」（內建組合本身不變）`)}
  saveS()}
 function render(){if(!st)return;
  autoSave();
  const B=basePhys(),F=famOf(),MF=maxF(),pre=preOf();
  /* 套用組合按鈕：噴頭跟某組合一模一樣 (逐號比顏色、透明度、種類) 時那顆亮起 */
  const same=k=>{const L=layoutOf(k);return L.every((x,i)=>{const n=S.nozzles[i];return !x===!n&&(!x||x.hex===n.hex&&(x.alpha||'')===(n.alpha||'')&&x.fil===n.fil)})};
  /* 只亮一顆：正在用的自訂組合優先，再來是內容一樣的內建組合 */
  const cp='p:'+S.cur,on=S.cur&&S.presets.some(p=>p.id===S.cur)&&same(cp)?cp:Object.keys(SER).find(same)||S.presets.map(p=>'p:'+p.id).find(same);
  $('#mxSet').innerHTML=Object.keys(SER).map(k=>`<button type="button" data-set="${k}" aria-pressed="${on===k}"><b>${SER[k].name}</b><small>${SER[k].sub}</small></button>`).join('')
   +S.presets.map(p=>`<button type="button" data-set="p:${esc(p.id)}" aria-pressed="${on==='p:'+p.id}"><b>${esc(p.name)} <span class="mxdelset" data-delset="${esc(p.id)}" role="button" title="刪除這個自訂組合">✕</span></b><small>自訂 · ${p.list.length} 個線材</small></button>`).join('');
  $('#mxSave').hidden=false;
  $('#mxFam').textContent='✎ 換線、✕ 移除（變空噴頭）、空噴頭按 ＋ 放線；保留原色會放進空噴頭。';
  $('#mxSpot').value=S.spot;$('#mxPad').checked=padOn();$('#mxPad').disabled=isMy();$('#mxPad').title=isMy()?'P3C 噴頭一定是混色從 8 號開始（1～7 號 = 噴頭）':'';$('#mxSupOn').checked=S.supOn;$('#mxSaving').checked=S.saving;
  const EK=new Set(effKeep()),nKeep=EK.size,room=MF-B.length-nKeep;
  const nMix=B.filter(p=>p.mix).length;
  const FS={palette:'Palette',basic:'Basic',lite:'Lite',petg:'PETG Basic'};  /* 卡片上的材料簡稱 */
  $('#mxBase').innerHTML=B.map((p,i)=>{const canDel=(isMy()||B.length>1)&&!(p.mix&&nMix<=1);return `<div class="cvt-ph mxc${p.mix||p.solo?'':' mxsup'}" data-key="${esc(p.key)}" title="${esc(p.nm)} · ${esc(FILNM[p.fil]||'')}${esc(p.code?' '+p.code:'')} · ${p.hex}${p.alpha||''}${p.solo?' · 不透明的黑會蓋掉其他顏色：只直接用，不拿去混色':p.mix?'':' · 不參與混色'}${p.fil==='petg'?'（支撐面）':''}">${p.alpha?`<span class="mxclr">${dot(p.hex,22,p.alpha)}</span>`:''}<input type="color" data-bi="${i}" value="${p.hex.toLowerCase()}" data-alpha-ok="1" data-fil-ok="1" data-fil="${p.fil}" aria-label="${esc(p.nm)}：選顏色和線材種類"><div><b>${esc(p.fil==='petg'?'支撐面':p.nm.replace(/ [A-Za-z][A-Za-z ]*$/,''))}</b><small>${FS[p.fil]||''}${p.mix?'':' · 不混色'}</small></div><span class="mxbtns"><button class="btn sm ic" type="button" data-edit="${i}" title="修改顏色和材料" aria-label="修改">✎</button>${canDel?`<button class="btn sm ic" type="button" data-del="${i}" title="刪除這個線材" aria-label="刪除">✕</button>`:''}</span></div>`}).join('');
  const P=st.plan=plan(),nP=P.slots.filter(s=>!s.mixed).length,nM=P.slots.length-nP,nE=P.slots.filter(s=>s.empty).length,nC=P.slots.filter(s=>s.clear).length,nR=nP-nE,sup=supSlot(P);
  /* 保留原色、自動專色也顯示在「1. 線材組合」(虛線框)：勾 / 取消「保留」時同步增減；不會存進組合 */
  const extra=P.slots.map((s,i)=>{if(s.mixed||!(s.kept||s.spot))return '';
   const mi=s.kept&&/^k:/.test(s.key||'')?+s.key.slice(2):-1,old=mi>=0&&st.mats[mi]?st.mats[mi].old:null;
   return `<div class="cvt-ph mxc mxextra" data-key="${esc(s.key)}" title="${esc(s.nm)} · ${s.hex} · ${s.kept?'保留原色：直接用這個顏色印，不混色（不存進組合）':'自動加的專色（不存進組合）'}">${dot(s.hex,22)}<div><b>${esc(s.nm.replace(/^\d+ · /,''))}</b><small>${s.kept?'保留原色':'專色（自動）'}</small></div><span class="mxbtns">${old!=null?`<button class="btn sm ic" type="button" data-unkeep="${old}" title="取消保留" aria-label="取消保留">✕</button>`:s.spot?`<button class="btn sm ic" type="button" data-nospot="1" title="不要自動補專色" aria-label="不要自動補專色">✕</button>`:''}</span></div>`}).join('');
  $('#mxBase').insertAdjacentHTML('beforeend',extra);
  $('#mxExtraNote').hidden=!extra;
  {const nPos1=padOn()?MF:P.slots.filter(s=>!s.mixed&&!s.empty).length;
   MX.root.querySelectorAll('#mxBase .cvt-ph[data-key]').forEach(card=>{const k=card.dataset.key,i=P.slots.findIndex(s=>!s.mixed&&s.key===k);if(i<0)return;
    const o=Array.from({length:nPos1},(_,j)=>`<option value="${j}" ${j===i?'selected':''}>${j+1}${P.slots[j]&&P.slots[j].empty?'（空）':''}</option>`).join('');
    card.dataset.no=i;if(isMy()&&!card.classList.contains('mxextra')){card.insertAdjacentHTML('afterbegin',`<b class="mxemptyn mxfixn" title="${i+1} 號噴頭（固定）">${i+1}</b>`);return}
    card.insertAdjacentHTML('afterbegin',`<select class="mxnum" data-key="${esc(k)}" aria-label="編號" title="編號：選到別的號碼就互換，選空的就搬過去">${o}</select>`)});
   const box=$('#mxBase');if(padOn())P.slots.forEach((s,i)=>{if(!s.mixed&&s.empty)box.insertAdjacentHTML('beforeend',`<div class="cvt-ph mxc mxempty" data-no="${i}" data-fillat="${i}" role="button" tabindex="0" title="${i+1} 號空著：點一下放一卷線（選顏色和材料）"><b class="mxemptyn">${i+1}</b><div><b>空</b><small>${isMy()?'空噴頭':'沒有線材'} · 點一下放線</small></div>${isMy()?`<span class="mxbtns"><button class="btn sm ic" type="button" data-addat="${i}" title="在 ${i+1} 號噴頭放一卷線" aria-label="放線">＋</button></span>`:''}</div>`)});
   [...box.children].sort((a,b)=>(+a.dataset.no||0)-(+b.dataset.no||0)).forEach(c=>box.append(c))}  /* 照編號排 */
  /* 第 2 區：轉出來的檔案 (有用到的原色從 1 號編，混色接續) */
  const O=st.out=outPlan(P),oP=O.slots.filter(s=>!s.mixed).length,oM=O.slots.length-oP;
  const snm=s=>s.fil==='petg'?'支撐面':s.nm.replace(/^\d+ · /,'').replace(/ [A-Za-z][A-Za-z ]*$/,'');
  $('#mxOut').innerHTML='';
  /* 第 2 區表格：照轉出來的檔案排，一列 = 檔案的一個號碼 (1 號起是有用到的原色，接著是混色)。
     「原本的耗材」那格列出用這一號的原本顏色，每個旁邊一個「保留」勾選框 */
  const UO=usage(O),pc=u=>(u<.01?'<1':Math.round(u*100))+'%',byOut=O.slots.map(()=>[]);st.mats.forEach((m,k)=>{const r=O.matches[k];if(r)byOut[r.slotIndex].push(k)});
  /* 每個原本的顏色一個勾選框：勾 = 用這個顏色加一卷線到空噴頭 (不取代原本噴頭的顏色)；沒有空噴頭就不能勾。
     加的這卷只給自己用 (isolate)，其他顏色的配方不變 */
  const chip=k=>{const m=st.mats[k],r=O.matches[k],kept=EK.has(m.old),wait=st.keep.has(m.old)&&!kept,dis=!kept&&!wait&&room<=0;
   if(!r.mixed&&!kept&&!wait)return `<span class="mxmat" title="這個顏色直接用這卷噴頭線，不用混色，也不用再加一卷">${dot(m.hex,12)}${esc(m.name)}<small>${pc(m.share)} · 直接用</small></span>`;  /* 已經直接用現有噴頭的線：不放勾選框 */
   return `<label class="mxmat" title="${kept?'取消勾選 = 不加這卷，改回混色':dis?'沒有空噴頭，不能再加':'勾 = 用這個顏色加一卷線到空噴頭（不取代原本噴頭的顏色）'}"><input type="checkbox" data-keep="${m.old}" ${kept||wait?'checked':''} ${dis?'disabled':''}>${dot(m.hex,12)}${esc(m.name)}<small>${pc(m.share)}</small>${wait?'<small class="mxsug">沒有空噴頭，暫停</small>':!kept&&r.dE>=8?'<small class="mxsug" title="混不準，可以勾選加一卷這個顏色">混不準</small>':''}</label>`};
  /* 列的順序固定：先是第 1 區的原色，再照原本耗材的順序 (勾「用原色取代」時那一列留在原地，只換內容和號碼) */
  /* 第 2 區表格：照轉出來的檔案排，一列 = 檔案的一個號碼 (1 號起是有用到的原色，列出直接用它的顏色；接著是混色) */
  $('#mxMats').innerHTML=O.slots.map((s,i)=>{const ks=byOut[i],de=ks.length?Math.max(...ks.map(k=>O.matches[k].dE)):null,cls=de==null?'':de<3?'ok':de<6?'mid':'hi';
   const what=s.mixed?s.comps.map((c,j)=>[c,s.ratios[j]]).sort((x,y)=>x[0]-y[0]).map(([c,w])=>`<span class="mxrc">${c+1} 號${dot(O.slots[c].hex,12,O.slots[c].alpha)}${Math.round(w*100)}%</span>`).join(' + ')
    :`原色 → <b${s.noz!==i+1?' class="mxmoved" title="檔案號碼跟噴頭不同：發送列印時要對應"':''}>噴頭 ${s.noz}</b>${s.kept?' · 加的這卷':s.spot?' · 專色':s.fil==='petg'?' · 支撐面（不混色）':''}`;
   const use=s.mixed?pc(ks.reduce((a,k)=>a+st.mats[k].share,0)):[UO.dir[i]>=.0005?'直接 '+pc(UO.dir[i]):'',UO.inm[i]>=.0005?'混色 '+pc(UO.inm[i]):''].filter(Boolean).join(' · ')||'—';
   return `<tr class="${s.mixed?'mxrmix':'mxrphys'}"><td class="mxfno">${i+1} 號</td><td>${dot(s.hex,16,s.alpha)}<span class="mono">${s.hex}${s.alpha||''}</span></td><td>${what}</td><td>${ks.map(chip).join('')||'噴頭顏色'}</td><td>${use}</td><td>${de==null?'—':`<span class="de-b ${cls}">ΔE ${de.toFixed(1)}</span>`}</td></tr>`}).join('');
  $('#mxKeepHint').textContent=room<=0?`實體線材已滿（最多 ${MF} 個），要保留更多原色請先取消別的，或刪掉不用的線材`:room<=0?'沒有空噴頭了，不能再加線':'勾 = 用這個顏色加一卷線到空噴頭（不取代原本的噴頭，其他配方不變）';
  /* 實體線材與編號 (不參與混色的也能選編號) */
  const nPos=padOn()?MF:nR;
  const opt=i=>Array.from({length:nPos},(_,j)=>`<option value="${j}" ${j===i?'selected':''}>${j+1}${P.slots[j].empty?'（空）':''}</option>`).join('');
  $('#mxPhys').innerHTML='';void P.slots.slice(0,nP).map((s,i)=>s.empty?'':`<div class="cvt-ph${s.spot?' spot':''}${s.clear?' mxsup':''}"><label class="mxno">編號 ${isMy()&&!s.kept&&!s.spot?`<b class="mxfix">${i+1}</b>`:`<select data-key="${esc(s.key)}" aria-label="${esc(s.nm)} 的編號">${opt(i)}</select>`}</label>${dot(s.hex,26,s.alpha)}<div><b>${esc(s.nm)}</b><small>${s.kept?'保留原色':s.spot?'專色':s.clear?(FILNM[s.fil]||'')+' · 不參與混色'+(i+1===sup?' · 支撐面':''):(FILNM[s.fil]||'基本線材')} · ${s.hex}${s.alpha||''}</small></div></div>`).join('');
  /* 每卷線的用量 (原本耗材的表面積比例)：直接用 (某個原本的顏色整個用這卷線印、保留原色) 和在混色裡 (照配方比例拆出來的) 分開算 */
  {const {dir,inm,dirW}=usage(P),oi=new Map();O.slots.forEach((s,j)=>{if(!s.mixed)oi.set(s.noz-1,j)});const mixW=[...Array(P.slots.length)].map(()=>new Set());O.matches.forEach(r=>{if(r&&r.mixed)r.comps.forEach(c=>{const s=O.slots[c];if(s&&s.noz)mixW[s.noz-1].add(r.slotIndex+1)})});
   const pc=u=>(u<.01?'<1':Math.round(u*100))+'%',used=[];
   MX.root.querySelectorAll('#mxBase .cvt-ph[data-no]').forEach(card=>{const i=+card.dataset.no,s=P.slots[i];if(!s||s.empty||card.classList.contains('mxempty'))return;const sm=card.querySelector('small');if(!sm)return;
    const d=dir[i],x=inm[i],none=d<.0005&&x<.0005;if(!none)used.push(i+1);
    card.classList.toggle('mxunused',none&&s.fil!=='petg');
    if(!(none&&s.fil==='petg'))sm.textContent+=none?' · 沒用到':' · '+[d>=.0005?'直接 '+pc(d):'',x>=.0005?'混色 '+pc(x):''].filter(Boolean).join(' · ');
    card.title+=(none?'\n這張圖沒用到這卷線':'')+(dirW[i].length?`\n直接用：原本的 ${dirW[i].join('、')}`:'')+(mixW[i].size?`\n在混色裡：檔案 ${[...mixW[i]].sort((a,b)=>a-b).join('、')} 號的配方`:'')+(oi.has(i)?`\n轉出來是檔案 ${oi.get(i)+1} 號`:'\n不會放進檔案')});
   st.used=used.sort((a,b)=>a-b)}
  if(sup){const sc=MX.root.querySelector(`#mxBase .cvt-ph[data-no="${sup-1}"] small`);if(sc&&!/支撐面/.test(sc.textContent))sc.textContent+=' · 支撐面'}
  {const os=O.slots.findIndex(s=>!s.mixed&&s.noz===sup);$('#mxSupOnT').textContent=sup?`開啟支撐（支撐面用第 1 區 ${sup} 號${os>=0?`＝檔案 ${os+1} 號`:''}）`:'開啟支撐（沒有 PETG 支撐面線材，用預設線材）'}
  if(0)$('#mxSupOnT').textContent=sup?`開啟支撐（支撐面用 ${sup} 號）`:'開啟支撐（沒有 PETG 支撐面線材，用預設線材）';
  const worst=Math.max(0,...P.matches.map(m=>m.dE));
  $('#mxStat').textContent=`這張圖用到 ${st.used.length} 卷線：${isMy()?'噴頭':'第 1 區'} ${st.used.join('、')||'—'} 號 → 檔案 1～${oP} 號（含支撐面）· 混色 ${oM} 個（檔案 ${oP+1}～${oP+oM} 號）· 實體 ${nR}／${MAXN} · 最大色差 ΔE ${worst.toFixed(1)}`;
  $('#mxGo').disabled=$('#mxGoB').disabled=!P.slots.length||!B.some(p=>p.mix)||!!P.over;if(P.over)$('#mxStat').textContent='實體線材超過 7 個或排到 8 號以後，不能轉換：請刪掉線材或取消保留原色。'}
 /* 編號：選了別人的號碼就兩個互換；選了空的號碼就搬過去 */
 function setNo(key,j){if(isMy()){const L=st.layout.slice(),a=L.indexOf(key),b=j;if(a<0||!(b>=0)||S.nozzles[a]==null)return;  /* P3C 噴頭：搬線到別的噴頭 (互換) */
   [S.nozzles[a],S.nozzles[b]]=[S.nozzles[b],S.nozzles[a]];saveS();render();return}
  const L=st.layout.slice(),a=L.indexOf(key);if(a<0)return;
  const b=S.pad?j:L.indexOf(L.filter(k=>k)[j]);if(b<0)return;[L[a],L[b]]=[L[b],L[a]];S.order[S.set]=L;saveS();render()}
 function wire(){const d=$('#mixcvt');if(d.dataset.wired)return;d.dataset.wired='1';
  /* 套用組合：照它的編號填進 1～7 號噴頭；自訂組合的 ✕ = 刪除 */
  $('#mxSet').addEventListener('click',e=>{const dx=e.target.closest('[data-delset]');if(dx){e.stopPropagation();const p=S.presets.find(x=>x.id===dx.dataset.delset);
    if(p&&confirm('刪除「'+p.name+'」這個自訂組合？')){S.presets=S.presets.filter(x=>x!==p);delete S.order['p:'+p.id];if(S.cur===p.id)S.cur=null;saveS();render()}return}
   const b=e.target.closest('[data-set]');if(!b)return;const k=b.dataset.set,nm=SER[k]?SER[k].name:(S.presets.find(p=>'p:'+p.id===k)||{}).name;if(!nm)return;
   S.nozzles=layoutOf(k).map(x=>x?{...x,id:rid()}:null);S.set='my';S.cur=/^p:/.test(k)?k.slice(2):null;S.lastNoz=nozKey();saveS();render();toast(`P3C 噴頭已套用「${nm}」（照它的編號排）`)});
  /* 選色面板選好：顏色、透明度、種類 */
  $('#mxBase').addEventListener('input',e=>{const i=e.target.dataset.bi;if(i===undefined)return;const o=listOf()[+i];if(!o)return;
   const nh=e.target.value.toUpperCase(),na=(e.target.dataset.alpha||'').toUpperCase(),nf=e.target.dataset.fil;if(o.hex===nh&&(o.alpha||'')===na&&(!nf||o.fil===nf))return;  /* 沒改就不動 */
   const L=isMy()?listOf():editList(),en=L[+i];if(!en)return;
   en.hex=e.target.value.toUpperCase();if(e.target.dataset.alpha)en.alpha=e.target.dataset.alpha.toUpperCase();else delete en.alpha;
   en.fil=FILNM[e.target.dataset.fil]?e.target.dataset.fil:filOf(en.hex,en.alpha);petgW(en);
   if(!L.some(mixable)){toast('至少要留一個參與混色的線材（不是透明、不是 PETG、不是 PLA Basic 的黑色）');en.fil=en.fil==='petg'?'basic':en.fil;delete en.alpha}
   saveS();clearTimeout(st.t);st.t=setTimeout(render,120)});
  $('#mxBase').addEventListener('click',e=>{const uk=e.target.closest('[data-unkeep]');if(uk){st.keep.delete(+uk.dataset.unkeep);render();return}
   if(e.target.closest('[data-nospot]')){S.spot='none';saveS();render();toast('已關掉自動補專色（第 3 區可以再打開）');return}
   const ed=e.target.closest('[data-edit]');if(ed){const inp=ed.closest('.cvt-ph').querySelector('input[type=color]');if(inp&&typeof ColorPick!=='undefined')ColorPick.open(inp);return}
   const b=e.target.closest('[data-del]');if(!b)return;const L0=listOf(),en=L0[+b.dataset.del];
   if(en&&mixable(en)&&L0.filter(mixable).length<=1){toast('至少要留一個參與混色的線材');return}
   if(isMy()){const j=S.nozzles.indexOf(en);if(j>=0)S.nozzles[j]=null;saveS();render();return}
   editList().splice(+b.dataset.del,1);saveS();render()});
  /* 點空卡片 = 在那個號碼放一卷線 */
  const fillAt=j=>{if(isMy()){const b=MX.root.querySelector(`#mxBase [data-addat="${j}"]`);if(b)b.click();return}
   if(listOf().length>=maxF()){toast(`實體線材最多 ${maxF()} 個`);return}const lay=(st.layout||[]).slice(),L=editList(),en={id:rid(),hex:'#808080',fil:'basic'};
   L.push(en);while(lay.length<MAXN)lay.push(null);lay[j]=en.id;S.order[S.set]=lay;saveS();render();
   const inp=MX.root.querySelector(`#mxBase .cvt-ph[data-key="${en.id}"] input[type=color]`);if(inp&&typeof ColorPick!=='undefined')ColorPick.open(inp)};
  $('#mxBase').addEventListener('click',e=>{if(e.target.closest('button'))return;const c=e.target.closest('[data-fillat]');if(c)fillAt(+c.dataset.fillat)});
  $('#mxBase').addEventListener('keydown',e=>{const c=e.target.closest&&e.target.closest('[data-fillat]');if(c&&(e.key==='Enter'||e.key===' ')){e.preventDefault();fillAt(+c.dataset.fillat)}});
  /* P3C 噴頭：空噴頭按 ＋ 放一卷線 */
  $('#mxBase').addEventListener('click',e=>{const a=e.target.closest('[data-addat]');if(!a||!isMy())return;const j=+a.dataset.addat;if(S.nozzles[j])return;
   const en={id:rid(),hex:'#808080',fil:'basic'};S.nozzles[j]=en;saveS();render();const card=MX.root.querySelector(`#mxBase .cvt-ph[data-key="${en.id}"] input[type=color]`);if(card&&typeof ColorPick!=='undefined')ColorPick.open(card)});
  /* 存成自訂組合：自訂1、自訂2… (取第一個沒用過的號碼)，存好就切過去 */
  /* 重設顏色：先算出恢復後的編號 (暫時換成預設清單跑一次 plan)，列在確認框裡，按「確認」才套用 */
  /* 存成自訂組合：把目前 1～7 號存成「自訂N」(記住位置，套用時照原編號放回) */
  $('#mxSave').onclick=()=>{const p={id:Date.now().toString(36),name:nextName(),from:'cmykw'};putPre(p);S.presets.push(p);S.cur=p.id;S.lastNoz=nozKey();saveS();render();toast('已新增「'+p.name+'」：直接改下面的噴頭就會存進去')};
  $('#mxOrderReset').onclick=()=>{delete S.order[S.set];saveS();render()};
  $('#mxSpot').onchange=e=>{S.spot=e.target.value;S.spotV=2;saveS();render()};
  $('#mxMats').addEventListener('change',e=>{const o=e.target.dataset.keep;if(o===undefined)return;const old=+o;st.force.delete(old);if(e.target.checked)st.keep.add(old);else st.keep.delete(old);render()});
  $('#mxPhys').addEventListener('change',e=>{const k=e.target.dataset.key;if(k!==undefined)setNo(k,+e.target.value)});
  $('#mxBase').addEventListener('change',e=>{const k=e.target.dataset.key;if(k!==undefined&&e.target.tagName==='SELECT')setNo(k,+e.target.value)});  /* 第 1 區的編號選單 */
  $('#mxPad').onchange=e=>{S.pad=e.target.checked;saveS();render()};
  $('#mxSupOn').onchange=e=>{S.supOn=e.target.checked;saveS()};$('#mxSaving').onchange=e=>{S.saving=e.target.checked;saveS()};
  $('#mxNo').onclick=()=>{d.close();st=null};
  $('#mxGo').onclick=()=>go();$('#mxGoB').onclick=()=>go(true)}
 function open(){if(!doc||!doc.mesh||!doc.mesh.count){toast('請先載入有模型的 3mf');return}
  wire();S=loadS();st={mats:materials(),keep:new Set(),force:new Map(),plan:null};
  $('#mxSub').textContent=`${doc.name} · ${st.mats.length} 個顏色 · ${doc.mesh.count.toLocaleString()} 個三角形 → Bambu Lab P3C（最多 7 個噴頭）`;
  render();$('#mixcvt').showModal()}
 /* 把 doc.mesh 依物件切開、頂點去重，給 Blend2MF.build3mf 用；三角形順序不變 */
 async function collections(map){const M=doc.mesh,S0=M.src,n=M.count,pos=M.pos,bits=new Uint32Array(pos.buffer,pos.byteOffset,pos.length);
  const by=new Map();for(let t=0;t<n;t++){const k=S0&&S0.item?S0.item[t]:0;let a=by.get(k);if(!a){a=[];by.set(k,a)}a.push(t)}
  const cols=[];let done=0;
  for(const [k,list] of by){let cap=1;while(cap<list.length*6)cap<<=1;const mask=cap-1,hk=new Uint32Array(cap*3),hv=new Int32Array(cap).fill(-1);
   const verts=[],tris=new Uint32Array(list.length*3),slots=new Uint8Array(list.length),sup=new Uint8Array(list.length),cnt=new Uint32Array(256);let nv=0,anyS=false;const sa=typeof supAt==='function'&&S0?supAt:null;
   const mn=[Infinity,Infinity,Infinity],mx=[-Infinity,-Infinity,-Infinity];
   for(let j=0;j<list.length;j++){const t=list[j];
    for(let c=0;c<3;c++){const q=t*9+c*3,a=bits[q],b=bits[q+1],d=bits[q+2];let h=(Math.imul(a,73856093)^Math.imul(b,19349663)^Math.imul(d,83492791))&mask;
     while(hv[h]>=0&&!(hk[h*3]===a&&hk[h*3+1]===b&&hk[h*3+2]===d))h=(h+1)&mask;
     if(hv[h]<0){hv[h]=nv++;hk[h*3]=a;hk[h*3+1]=b;hk[h*3+2]=d;for(let e=0;e<3;e++){const v=pos[q+e];verts.push(v);if(v<mn[e])mn[e]=v;if(v>mx[e])mx[e]=v}}
     tris[j*3+c]=hv[h]}
    const s=map[M.tri[t]];slots[j]=s;cnt[s]++;if(sa){const v=sa(t);if(v){sup[j]=v;anyS=true}}  /* 支撐標記一起帶過去 */
    if(++done%200000===0){busy('整理模型…',.05+.1*done/n);await tick()}}
   let ext=0;for(let s=1;s<256;s++)if(cnt[s]>cnt[ext])ext=s;
   const t0=list[0],nm=(S0&&S0.objs&&S0.objs[S0.obj[t0]]&&S0.objs[S0.obj[t0]].nm)||('物件 '+(cols.length+1));
   cols.push({name:nm,checked:true,atBed:true,objects:[{name:nm,triCount:list.length,bbox:{min:mn,max:mx},parts:[{name:nm,mat:{hex:'#808080',name:nm},verts:Float32Array.from(verts),tris,slots,ext:ext+1,...(anyS?{sup}:{})}]}]})}
  return cols}
 /* 檔名：再轉一次時先拿掉前一次加的字尾，不會變成「-P3C 噴頭-P3C 噴頭」；跟來源同名就加 (2)、(3)… */
 function outBase(name,tag){const src=name.replace(/\.3mf$/i,''),q=x=>x.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
  const core=src.replace(new RegExp(`(-(edited|Bambu專案|一般3MF|P3C 噴頭|${q(tag)})(\\(\\d+\\))?)+$`),'')||src;let b=core+'-'+tag;for(let n=2;b===src;n++)b=`${core}-${tag}(${n})`;return b}
 async function go(toBambu){const P=st.plan;if(!P)return;const d=$('#mixcvt');
  const O=outPlan(P);O.printOpts={support:S.supOn,supSlot:S.supOn?supSlot(O):0,saving:S.saving};  /* 檔案只放有用到的原色；支撐面用第一個 PETG Basic、省料 */
  const map=new Uint8Array(256);st.mats.forEach((m,k)=>map[m.old]=O.matches[k].slotIndex);
  const tag=famOf().name.replace(/[\\/:*?"<>|]/g,''),base=outBase(doc.name,tag),src=doc.name;
  {const c=!doc.gen&&cfgObj,x=c&&parseFloat([].concat(c.wipe_tower_x)[0]),y=c&&parseFloat([].concat(c.wipe_tower_y)[0]);if(x>=0&&y>=0&&x<256&&y<256&&/256x256/.test(String(c.printable_area)))O.tower=[x,y]}  /* 位置沒動時沿用原檔的換料塔 */
  d.close();st=null;busy('整理模型…',.03);
  try{const cols=await collections(map);
   const blob=await Blend2MF.build3mf({collections:cols},O,base,p=>busy('產生 3mf…',p));
   const f=new File([blob],base+'.3mf',{type:'application/vnd.ms-package.3dmanufacturing-3dmodel+xml'});busy(false);
   await load(f,{convertedFrom:src,convertedBlob:blob,convertedBase:base});
   if(toBambu)await MX.saveToBambu(blob,base)}
  catch(err){busy(false);toast('轉換失敗：'+(err.message||err))}}
 $('#tomix').onclick=open;
 {const a0=afterLoad;afterLoad=function(){const r=a0.apply(this,arguments);$('#tomix').disabled=!(doc&&doc.mesh&&doc.mesh.count);return r}}
 return {open,outBase,plan:()=>st&&st.plan,out:()=>st&&st.out,state:()=>st,settings:()=>S,collections};
})();
