/* 匯出選項：主畫面「匯出 3mf」時一起設定支撐、省料 (預設都勾，記在 localStorage)。只對 Bambu 專案檔有用 (一般 3MF 沒有列印設定)。
   需要 app.js、file3mf.js (doc、cfgObj、afterLoad)、blend2mf.js (applyPrintOpts)。 */
const ExpOpts=(()=>{
 const K=KEY+'expOpts';let o={support:true,saving:true,stype:'auto'};try{const s=JSON.parse(localStorage.getItem(K)||'null');if(s)o={support:s.support!==false,saving:s.saving!==false,stype:s.stype==='manual'?'manual':'auto'}}catch(e){}
 const save=()=>{try{localStorage.setItem(K,JSON.stringify(o))}catch(e){}};
 /* 支撐槽：透明度 < 128 的實體線材 (8 碼顏色)，或線材型號有 Support，再來是 PLA 專案裡的 PETG (isSup) */
 function supSlot(){if(!doc||!doc.slots)return 0;const ids=cfgObj&&Array.isArray(cfgObj.filament_settings_id)?cfgObj.filament_settings_id:[];
  let i=doc.slots.findIndex(s=>!s.mixed&&s.alpha&&parseInt(s.alpha,16)<128);if(i<0)i=ids.findIndex((x,k)=>/support/i.test(x||'')&&doc.slots[k]&&!doc.slots[k].mixed);if(i<0)i=doc.slots.findIndex(isSup);return i>=0?i+1:0}
 /* 支撐、省料寫在專案設定裡。一般 3MF 開進來時，匯出也會多做一份 Bambu 專案檔，所以一樣有用 */
 const usable=()=>!!(doc&&(doc.gen?doc.mesh&&doc.mesh.count:typeof cfgObj!=='undefined'&&cfgObj));
 function label(){const b=$('#export'),on=[o.support&&'支撐',o.saving&&'省料'].filter(Boolean);if(b)b.title=usable()?(on.length?'匯出 3mf，一起設定：'+on.join('、'):'匯出 3mf（不改支撐、省料設定）'):'匯出 3mf';
  const n=supSlot();$('#eoSupT').textContent=n?`開啟支撐（支撐面用 ${n} 號）`:'開啟支撐（沒有支撐面線材，不改）';
  const u=usable(),nS=doc&&doc.slots?doc.slots.filter(s=>!s.mixed).length:0,nM=doc&&doc.slots?doc.slots.length-nS:0;
  $('#eoWarn').textContent=nM?`有 ${nM} 個混色：一般 3MF 那一份沒有混色設定，會變成單一顏色`:doc&&doc.gen&&nS>7?`有 ${nS} 個顏色，超過 P3C 的 7 個噴頭：要直接列印請先按「轉成混色…」`:'';$('#eoWarn').hidden=!$('#eoWarn').textContent;
  $('#eoSup').disabled=$('#eoSave').disabled=!u;$('#eoSupType').disabled=!u||!o.support;$('#eoNote').textContent=u?'只會寫進 Bambu 專案檔；不勾就保持原本的設定':'這個檔案沒有列印設定，這幾個選項不會用到'}
 function opts(){if(!usable())return null;return {support:o.support,supSlot:o.support?supSlot():0,saving:o.saving,stype:o.stype}}
 const menu=$('#expMenu'),btn=$('#expOpt');
 const close=()=>{menu.hidden=true;btn.setAttribute('aria-expanded','false')};
 btn.onclick=e=>{e.stopPropagation();if(!menu.hidden){close();return}$('#eoSup').checked=o.support;$('#eoSave').checked=o.saving;$('#eoSupType').value=o.stype;label();menu.hidden=false;btn.setAttribute('aria-expanded','true');
  const r=btn.getBoundingClientRect();menu.style.top=(r.bottom+6)+'px';menu.style.left=Math.max(8,Math.min(innerWidth-menu.offsetWidth-8,r.right-menu.offsetWidth))+'px'};
 $('#eoSup').onchange=e=>{o.support=e.target.checked;save();label()};$('#eoSave').onchange=e=>{o.saving=e.target.checked;save();label()};$('#eoSupType').onchange=e=>{o.stype=e.target.value==='manual'?'manual':'auto';save();label();const s=$('#psupmode');if(s)s.value=o.stype;if(typeof spvSoon==='function')spvSoon()};
 MX.don('click',e=>{if(!menu.hidden&&!menu.contains(e.target)&&e.target!==btn)close()});
 MX.don('keydown',e=>{if(e.key==='Escape'&&!menu.hidden){close();btn.focus()}});
 {const a0=afterLoad;afterLoad=function(){const r=a0.apply(this,arguments);btn.disabled=!zip;label();return r}}
 btn.disabled=true;
 const setStype=v=>{o.stype=v==='manual'?'manual':'auto';save();label()};
 return {opts,supSlot,state:()=>o,label,setStype};
})();
