/* 狀態、畫面、編輯、復原/重做、提示訊息。需要 color.js、samples.js。 */
const $=s=>MX.root.querySelector(s);
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
// 手機版表格：把欄位名稱放到每格前面
new MutationObserver(()=>{for(const c of MX.root.querySelectorAll('table.stack td:not([data-l])')){let i=0,p=c;while(p=p.previousElementSibling)i+=p.colSpan;c.dataset.l=c.closest('table').rows[0].cells[i]?.textContent||''}}).observe(document,{childList:true,subtree:true})

/* ---------- state ---------- */
const KEY='mix3mf.v1:';
let doc=null,zip=null,cfgPath='',cfgObj=null,cfgNL='\n',cfgTail='',sel=0,hist=[],fut=[],dragSnap=false,cur='hedgehog';
const srcs={};
const clone=o=>JSON.parse(JSON.stringify(o));
const pred=s=>mixOf(doc.slots,s);
/* 透明的實體線材 (8 碼顏色、透明度 < 128) = 支撐：有在用 (支撐面)，只是不參與混色 */
/* 支撐線材：透明 (舊檔)，或 PLA 專案裡的 PETG／Support 線材 (看線材型號) */
const isSup=s=>{if(!s||s.mixed)return false;if(s.alpha&&parseInt(s.alpha,16)<128)return true;const F=doc&&doc.fil,k=F?doc.slots.indexOf(s):-1;
 return k>=0&&/PETG|Support/i.test(F[k]||'')&&doc.slots.some((t,i)=>!t.mixed&&/PLA/i.test(F[i]||'')&&!/Support/i.test(F[i]||''))};
const nameOf=i=>{const s=doc.slots[i],o=doc.orig[i];if(isSup(s)){const f=(doc.fil&&doc.fil[i])||'';if(!s.alpha)return '支撐面（'+(/Support/i.test(f)?f.replace(/^Bambu /,''):'PETG '+hname(s.hex))+'）';const m=/PETG[A-Za-z ]*/i.exec(f);return m?'透明支撐面（'+m[0].trim()+'）':'透明支撐面'}if(s.hex==='#ECC3B2')return '膚色';  /* Bambu PLA Lite 膚色 */return s.nm&&o&&o.hex===s.hex?s.nm:hname(s.hex)};  /* 8 碼顏色透明度低 = 透明線材 (支撐預留槽也是) */
const modified=i=>JSON.stringify(doc.slots[i])!==JSON.stringify(doc.orig[i]);
function readSaved(k){try{return JSON.parse(localStorage.getItem(KEY+k)||'null')}catch(e){return null}}
function save(){try{localStorage.setItem(KEY+(doc.sample?doc.key:doc.name),JSON.stringify(doc.sample?{slots:doc.slots}:{slots:doc.slots,orig:doc.orig}));localStorage.setItem(KEY+'sel:'+cur,sel)}catch(e){}}
function snap(){hist.push(JSON.stringify(doc.slots));if(hist.length>100)hist.shift();fut=[]}
function commit(){render();save()}
function stash(){srcs[cur]={doc,hist,fut,sel,zip,cfgPath,cfgObj,cfgNL,cfgTail}}
function useSrc(id){if(!srcs[id])return;stash();({doc,hist,fut,sel,zip,cfgPath,cfgObj,cfgNL,cfgTail}=srcs[id]);cur=id;afterLoad();show3D(true)}

/* ---------- rendering ---------- */
function tileBg(s){let p=0;const st=s.comps.map((c,j)=>{const a=p;p+=s.ratios[j]*20;return `${doc.slots[c].hex} ${a.toFixed(2)}px ${p.toFixed(2)}px`});
 return `repeating-linear-gradient(0deg,${st.join(',')})`}
function seq(r,n){const acc=r.map(()=>0),out=[];for(let k=0;k<n;k++){r.forEach((v,i)=>acc[i]+=v);let b=0;acc.forEach((v,i)=>{if(v>acc[b])b=i});acc[b]-=1;out.push(b)}return out}
function usageEff(){const u=doc.usage;if(!u)return null;const e=doc.slots.map(()=>0);
 doc.slots.forEach((s,i)=>{if(!s.mixed)e[i]+=u[i]||0;else s.comps.forEach((c,j)=>e[c]+=(u[i]||0)*s.ratios[j])});const t=e.reduce((a,b)=>a+b,0)||1;return e.map(v=>v/t)}
const pct=v=>(v*100).toFixed(1)+'%';

function render(){
 const S=doc.slots,s=S[sel],p=pred(s),ut=doc.usage?doc.usage.reduce((a,b)=>a+b,0):0,eff=usageEff();
 $('#strip').innerHTML=S.map((t,i)=>`<button class="tile" aria-pressed="${i===sel}" data-i="${i}"><div class="sw" style="background:${t.mixed?tileBg(t):swBg(t.hex,t.alpha)}">${t.mixed?`<div class="bl" style="background:${t.hex}"></div>`:''}</div><div class="t"><b>${i+1} · ${esc(nameOf(i))}</b><span class="tag"${isSup(t)?' title="支撐面用，不參與混色"':''}>${t.mixed?'混色':isSup(t)?'支撐面':'實體'}</span></div></button>`).join('');
 $('#pTitle').textContent=`${sel+1} · ${nameOf(sel)}`;
 $('#pKind').textContent=kindText(s);
 const order=s.mixed?seq(s.ratios,30).map(k=>S[s.comps[k]].hex):Array(30).fill(s.hex);
 $('#stack').innerHTML=order.map(c=>`<i style="background:${c}"></i>`).join('')+`<div class="fade" style="background:linear-gradient(90deg,transparent 18%,${s.mixed?p:s.hex} 82%)"></div>${s.mixed?'<span class="lab l1">近看：子層</span><span class="lab l2">遠看</span>':''}`;
 $('#sPred').style.background=p;$('#tPred').textContent=p;$('#sDisp').style.background=s.hex;$('#tDisp').textContent=s.hex;
 $('#pNote').hidden=!s.mixed;$('.res').style.display=s.mixed?'':'none';
 renderCtl(s,p,eff,ut);
 $('#tb').innerHTML=S.map((t,i)=>`<tr class="row" data-i="${i}"><td class="n" style="text-align:left">${i+1}</td><td><span class="dot" style="background:${t.hex}"></span>${esc(nameOf(i))} <span class="mono">${t.hex}</span></td><td>${t.mixed?'混色':'實體'}</td><td>${t.mixed?t.comps.map((c,j)=>`<span class="dot" style="background:${S[c].hex};width:12px;height:12px;margin-right:3px"></span>${esc(nameOf(c))} ${(t.ratios[j]*100).toFixed(0)}%`).join('　'):''}</td><td class="n">${ut?pct((doc.usage[i]||0)/ut):''}</td><td class="n">${eff&&!t.mixed?pct(eff[i]):''}</td></tr>`).join('');
 renderObjs();
 renderLegend();
 $('#undo').disabled=!hist.length;$('#redo').disabled=!fut.length;
 upd3D();
}
/* 物件與元件表：每個物件的底色耗材、塗上的顏色、沒被塗到的比例 */
function renderObjs(){const card=$('#objCard'),O=doc.objs;card.hidden=!O||!O.length;if(card.hidden)return;
 const S=doc.slots,fil=e=>`<span class="dot" style="background:${S[e-1].hex}"></span>${e} · ${esc(nameOf(e-1))}`,
  dots=p=>p.map((v,i)=>v?`<span class="pd" style="background:${S[i].hex}" title="${i+1} · ${esc(nameOf(i))}"></span>`:'').join('')||'<span class="inh">沒有塗色</span>',
  sum=a=>a.reduce((x,y)=>x+y,0),share=(b,p)=>{const t=b+sum(p);return t?pct(b/t):''},
  row=(cls,name,e,extra,base,paint,title)=>`<tr class="row ${cls}" data-i="${e-1}" title="${esc(title)}"><td>${esc(name)}</td><td>${fil(e)}${extra}</td><td>${dots(paint)}</td><td class="n">${share(base,paint)}</td></tr>`;
 $('#ob').innerHTML=O.map(o=>{
  const P=o.parts,base=sum(P.map(p=>p.base)),paint=S.map((_,i)=>sum(P.map(p=>p.paint[i])));
  if(P.length===1){const p=P[0];return row('obj',o.name,p.e,'',p.base,p.paint,o.name)}
  return row('obj',o.name,o.e,'',base,paint,o.name)+P.map(p=>row('sub',p.name,p.e,p.own?'':' <span class="inh">（沿用物件）</span>',p.base,p.paint,o.name+' / '+p.name)).join('')}).join('')}
const kindText=s=>s.mixed?'混色 · '+s.comps.map((c,j)=>nameOf(c)+' '+Math.round(s.ratios[j]*100)+'%').join(' + '):'實體線材'+(doc.fil[sel]?' · '+doc.fil[sel]:'');
function renderLegend(){const S=doc.slots;let any=false;
 $('#leg').innerHTML=S.map((t,i)=>{const m=modified(i);any=any||m;const c=t.mixed&&V.mode==='pred'?pred(t):t.hex;
  return `<button class="lg${m?' mod':''}" data-i="${i}" aria-pressed="${i===sel}" title="${esc(nameOf(i))}${m?'（已修改）':''}"><span class="d" style="background:${t.mixed?c:swBg(c,t.alpha)}"></span>${i+1}</button>`}).join('');
 $('#legnote').hidden=!any}
function darkWarn(s){const k=s.comps.filter(c=>isDark(doc.slots[c].hex));if(!k.length)return '';
 const share=k.reduce((a,c)=>a+s.ratios[s.comps.indexOf(c)],0);
 return `<p class="warn">黑色線材是半透明的，少量就會明顯變暗，建議控制在 10–20% 以內。${share>.2?`目前黑色占 ${Math.round(share*100)}%。`:''}</p>`}
function renderCtl(s,p,eff,ut){
 const S=doc.slots,el=$('#ctl'),phys=S.map((t,i)=>i).filter(i=>!S[i].mixed);
 let h='';
 if(s.mixed){
  h+=`<div><h3>要混哪些實體線材</h3><div class="chips">${phys.map(i=>{const on=s.comps.includes(i),lock=on&&s.comps.length<=2;if(isSup(S[i])&&!on)return `<button class="cc" type="button" disabled title="支撐面，不參與混色"><span class="d" style="background:${swBg(S[i].hex,S[i].alpha)}"></span>${i+1} · ${esc(nameOf(i))}（不參與混色）</button>`;return `<button class="cc" data-comp="${i}" aria-pressed="${on}" ${lock?'aria-disabled="true" title="混色至少要 2 種線材"':''}><span class="d" style="background:${S[i].hex}"></span>${i+1} · ${esc(nameOf(i))}</button>`}).join('')}</div></div>`;
  h+=`<div><h3>子層比例</h3>${s.comps.map((c,j)=>`<div class="rw"><span class="d" style="background:${S[c].hex}"></span><div><div class="nm">${esc(nameOf(c))}</div><input type="range" min="1" max="99" step="1" value="${Math.round(s.ratios[j]*100)}" data-r="${j}" style="--trk:linear-gradient(90deg,${S[c].hex} ${s.ratios[j]*100}%,var(--line) 0)" aria-label="${esc(nameOf(c))} 比例"></div><input class="num" type="number" min="1" max="99" step="0.01" value="${(s.ratios[j]*100).toFixed(2)}" data-n="${j}" aria-label="${esc(nameOf(c))} 百分比"></div>`).join('')}<p class="hint">存進檔案的格式：<span class="mono" id="rfmt">${s.ratios.map(v=>v.toFixed(4)).join(',')}</span></p><div id="dwarn">${darkWarn(s)}</div></div>`;
  h+=`<div><h3>檔案顯示色</h3><div class="colr"><input type="color" value="${s.hex.toLowerCase()}" data-c="1" aria-label="顯示色"><input class="hex" value="${s.hex}" data-h="1" maxlength="7" aria-label="顯示色 hex"><button class="btn" id="usePred" ${p===s.hex?'disabled':''}>套用估算色 <span class="dot" style="background:${p};margin:0"></span></button></div><p class="hint">這是 Bambu Studio 畫面上顯示的顏色，不影響實際列印。建議設成接近混色結果的顏色。</p></div>`;
 }else{
  const used=S.map((t,i)=>i).filter(i=>S[i].mixed&&S[i].comps.includes(sel));
  h+=`<div><h3>線材顏色</h3><div class="colr"><input type="color" value="${s.hex.toLowerCase()}" data-c="1" data-alpha-ok="1" aria-label="線材顏色"><input class="hex" value="${s.hex}" data-h="1" maxlength="7" aria-label="線材顏色 hex"></div><p class="hint">請設成你實際裝的線材顏色，混色估算會跟著更新。</p>${isDark(s.hex)?'<p class="warn">黑色線材是半透明的，混色時少量就會明顯變暗。這裡的顏色只是近似值，可以照實際線材調整。</p>':''}</div>`;
  h+=`<div><h3>用在這些混色</h3>${used.length?`<div class="chips">${used.map(i=>`<button class="cc" data-go="${i}"><span class="d" style="background:${S[i].hex}"></span>${i+1} · ${esc(nameOf(i))} ${Math.round(S[i].ratios[S[i].comps.indexOf(sel)]*100)}%</button>`).join('')}</div>`:'<p class="hint">沒有混色用到這卷線材。</p>'}</div>`;
  if(eff)h+=`<div><h3>實際用量估計</h3><div class="bar"><span style="width:${eff[sel]*100}%;background:${s.hex}"></span></div><p class="hint">約占全部線材的 ${pct(eff[sel])}（直接塗色 ${pct((doc.usage[sel]||0)/ut)}，其餘來自混色）</p></div>`;
 }
 if(doc.fil[sel]||doc.info.printer)h+=`<dl class="kv">${doc.fil[sel]?`<dt>線材設定</dt><dd>${esc(doc.fil[sel])}</dd>`:''}${doc.info.printer?`<dt>機型</dt><dd>${esc(doc.info.printer)}</dd>`:''}${doc.info.layer?`<dt>層高</dt><dd>${esc(doc.info.layer)} mm</dd>`:''}</dl>`;
 el.innerHTML=h;
}

/* ---------- editing ---------- */
function setRatio(s,j,v){const n=s.ratios.length,min=.01;v=Math.min(1-min*(n-1),Math.max(min,v));const rest=s.ratios.reduce((a,x,k)=>k===j?a:a+x,0);
 s.ratios=s.ratios.map((x,k)=>k===j?v:(rest>0?x/rest*(1-v):(1-v)/(n-1)));
 s.ratios=s.ratios.map(x=>Math.max(min,x));const t=s.ratios.reduce((a,b)=>a+b,0);s.ratios=s.ratios.map(x=>x/t)}
function toggleComp(s,i){const k=s.comps.indexOf(i);
 if(k>=0){if(s.comps.length<=2)return;s.comps.splice(k,1);s.ratios.splice(k,1);const t=s.ratios.reduce((a,b)=>a+b,0);s.ratios=s.ratios.map(x=>x/t)}
 else{const n=s.comps.length+1;s.ratios=s.ratios.map(x=>x*(1-1/n));s.comps.push(i);s.ratios.push(1/n);const o=s.comps.map((c,j)=>[c,s.ratios[j]]).sort((a,b)=>a[0]-b[0]);s.comps=o.map(x=>x[0]);s.ratios=o.map(x=>x[1])}}
const validHex=v=>/^#?[0-9a-f]{6}$/i.test(v.trim());
const normHex=v=>('#'+v.trim().replace('#','')).toUpperCase();
const pick=i=>{sel=i;render();save()};

$('#strip').addEventListener('click',e=>{const b=e.target.closest('[data-i]');if(b)pick(+b.dataset.i)});
$('#leg').addEventListener('click',e=>{const b=e.target.closest('[data-i]');if(b)pick(+b.dataset.i)});
$('#tb').addEventListener('click',e=>{const r=e.target.closest('[data-i]');if(r){pick(+r.dataset.i);$('.ed').scrollIntoView({behavior:'smooth',block:'start'})}});
$('#ob').addEventListener('click',e=>{const r=e.target.closest('[data-i]');if(r){pick(+r.dataset.i);$('.ed').scrollIntoView({behavior:'smooth',block:'start'})}});
$('#seg').addEventListener('click',e=>{const b=e.target.closest('[data-src]');if(b&&b.dataset.src!==cur)useSrc(b.dataset.src)});
$('#ctl').addEventListener('click',e=>{const s=doc.slots[sel];
 const c=e.target.closest('[data-comp]');if(c){if(c.getAttribute('aria-disabled')==='true')return toast('混色至少要 2 種線材，先勾選另一種再取消這個');snap();toggleComp(s,+c.dataset.comp);commit();return}
 const g=e.target.closest('[data-go]');if(g){pick(+g.dataset.go);return}
 if(e.target.closest('#usePred')){snap();s.hex=pred(s);commit()}});
$('#ctl').addEventListener('input',e=>{const t=e.target,s=doc.slots[sel];
 if(t.dataset.r!==undefined){if(!dragSnap){snap();dragSnap=true}setRatio(s,+t.dataset.r,t.value/100);liveRatios(s)}
 else if(t.dataset.c){if(!dragSnap){snap();dragSnap=true}s.hex=t.value.toUpperCase();if(t.dataset.alphaOk){if(t.dataset.alpha)s.alpha=t.dataset.alpha;else delete s.alpha}liveColor()}  /* 選色面板選了透明 → data-alpha */});
$('#ctl').addEventListener('change',e=>{const t=e.target,s=doc.slots[sel];
 if(t.dataset.n!==undefined){const v=parseFloat(t.value);if(!isNaN(v)){snap();setRatio(s,+t.dataset.n,v/100)}commit()}
 else if(t.dataset.h){if(validHex(t.value)){snap();s.hex=normHex(t.value)}commit()}
 else if(t.dataset.r!==undefined||t.dataset.c){dragSnap=false;commit()}});
$('#ctl').addEventListener('keydown',e=>{if(e.key==='Enter'&&(e.target.dataset.h||e.target.dataset.n!==undefined))e.target.blur()});
// light updates while dragging so the slider keeps focus; the 3D view follows every frame
function liveRatios(s){const p=pred(s);MX.root.querySelectorAll('#ctl [data-r]').forEach(r=>{const j=+r.dataset.r;if(r!==MX.root.activeElement)r.value=Math.round(s.ratios[j]*100);r.style.setProperty('--trk',`linear-gradient(90deg,${doc.slots[s.comps[j]].hex} ${s.ratios[j]*100}%,var(--line) 0)`)});
 MX.root.querySelectorAll('#ctl [data-n]').forEach(n=>n.value=(s.ratios[+n.dataset.n]*100).toFixed(2));
 const order=seq(s.ratios,30).map(k=>doc.slots[s.comps[k]].hex);MX.root.querySelectorAll('#stack i').forEach((el,k)=>el.style.background=order[k]);
 $('#stack .fade').style.background=`linear-gradient(90deg,transparent 18%,${p} 82%)`;$('#sPred').style.background=p;$('#tPred').textContent=p;
 $('#pKind').textContent=kindText(s);$('#rfmt').textContent=s.ratios.map(v=>v.toFixed(4)).join(',');$('#dwarn').innerHTML=darkWarn(s);
 const lg=$(`#leg [data-i="${sel}"]`);if(lg){lg.classList.add('mod');lg.firstChild.style.background=V.mode==='pred'?p:s.hex;$('#legnote').hidden=false}
 upd3D()}
function liveColor(){const s=doc.slots[sel],h=$('#ctl [data-h]');if(h)h.value=s.hex;$('#sDisp').style.background=s.hex;$('#tDisp').textContent=s.hex;
 if(!s.mixed){MX.root.querySelectorAll('#stack i').forEach(el=>el.style.background=s.hex);$('#stack .fade').style.background=`linear-gradient(90deg,transparent 18%,${s.hex} 82%)`}
 const lg=$(`#leg [data-i="${sel}"]`);if(lg&&(!s.mixed||V.mode==='disp')){lg.firstChild.style.background=s.hex;lg.classList.add('mod');$('#legnote').hidden=false}
 upd3D()}

function undo(){if(!hist.length)return;fut.push(JSON.stringify(doc.slots));doc.slots=JSON.parse(hist.pop());commit()}
function redo(){if(!fut.length)return;hist.push(JSON.stringify(doc.slots));doc.slots=JSON.parse(fut.pop());commit()}
$('#undo').onclick=undo;$('#redo').onclick=redo;
MX.won('keydown',e=>{if(!(e.ctrlKey||e.metaKey)||(e.target&&e.target.matches&&e.target.matches('input[type=number],input[type=text],textarea,.hex')))return;const k=e.key.toLowerCase();  /* 在文字框裡按 Ctrl+Z 是復原打的字，不是復原設定 */
 if(k==='s'&&!e.shiftKey&&!e.altKey){e.preventDefault();const b=$('#export');if(b&&!b.disabled)b.click();else toast('先開一個 3mf 檔，才能匯出');return}  /* Ctrl+S = 匯出 (不要跳出瀏覽器的「另存網頁」) */
 if(k==='z'&&!e.shiftKey){e.preventDefault();undo()}else if(k==='y'||(k==='z'&&e.shiftKey)){e.preventDefault();redo()}});
$('#reset').onclick=()=>{if(JSON.stringify(doc.slots)===JSON.stringify(doc.orig))return toast('目前已經是原始設定');snap();doc.slots=clone(doc.orig);commit();toast('已重設回原始設定，可以按復原')};

/* ---------- toast / busy ---------- */
let tT;function toast(msg,btn,fn){$('#toastT').textContent=msg;const b=$('#toastB');b.hidden=!btn;if(btn){b.textContent=btn;b.onclick=()=>{fn();$('#toast').classList.remove('on')}}
 $('#toast').classList.add('on');clearTimeout(tT);tT=setTimeout(()=>$('#toast').classList.remove('on'),Math.max(btn?9000:3800,String(msg).length*110))}  /* 字多的訊息停留久一點，讀得完 */
const busy=(t,p)=>{$('#busy').classList.toggle('on',t!==false);if(t)$('#busyT').textContent=t;$('#busyB').style.width=((p||0)*100)+'%'};
const tick=()=>new Promise(r=>setTimeout(r));
