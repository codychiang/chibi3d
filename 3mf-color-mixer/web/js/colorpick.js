/* 選色面板：點任何 <input type="color"> 先跳出這個面板 (常用色、淺膚色、透明、100 個大色塊、最近用過)，真的找不到才開系統調色盤。
   先選、再確認：點色塊只是選取 (加框)，右邊一欄顯示選到的顏色、色碼、名稱、材料，按「確認」才套用 (雙擊色塊或按 Enter 也是確認)。
   套用時設定 input 的值並送出 input / change 事件，原本的程式照常處理。
   input 有 data-alpha-ok="1" 時才顯示「透明」；選透明 = value #ffffff + data-alpha="00" (處理的程式自己讀 dataset.alpha)。
   input 有 data-fil-ok="1" 時 (轉成混色的線材) 右邊多「材料」(PLA Palette／Basic／Lite／PETG Translucent)，確認時寫 data-fil；
   常用色自己帶材料 (名稱下面寫出來)：CMYKW → PLA Palette、淺膚色 → PLA Lite、透明 → PETG Translucent (支撐)。
   需要 color.js (hname、hx)、app.js ($、esc、KEY、validHex、normHex、toast)。 */
const ColorPick=(()=>{
 const RK=KEY+'recentColors';
 /* Bambu PLA Basic 常用色 (官方色號的近似值) */
 const BASIC=[['#FFFFFF','象牙白'],['#F7E6DE','米色'],['#D1D3D5','淺灰'],['#A6A9AA','銀色'],['#8E9089','灰色'],['#545454','深灰'],['#000000','黑色'],['#5B6579','藍灰'],
  ['#F4EE2A','黃色'],['#FEC600','向日葵黃'],['#E4BD68','金色'],['#FF8E16','南瓜橘'],['#FF6A13','橘色'],['#F55A74','粉紅'],['#F5547C','桃紅'],['#EC008C','洋紅'],
  ['#C12E1F','紅色'],['#9D2235','酒紅'],['#9D432C','棕色'],['#6F5034','可可棕'],['#847D48','古銅'],['#BECF00','亮綠'],['#00AE42','Bambu 綠'],['#3F8E43','槲寄生綠'],
  ['#00B1B7','土耳其藍'],['#0086D6','青色'],['#0056B8','鈷藍'],['#0A2989','藍色'],['#5E43B7','紫色'],['#482960','靛紫']];
 /* 常用：[色碼, 名稱, 說明, 材料] */
 const QUICK=[['#0090DA','青 C','青（PLA Palette）','palette'],['#E24585','洋紅 M','洋紅（PLA Palette）','palette'],['#FCE300','黃 Y','黃（PLA Palette）','palette'],['#000000','黑 K','黑（PLA Palette）','palette'],['#FFFFFF','白 W','白（PLA Palette）','palette'],['#ECC3B2','淺膚色','淺膚色（Bambu PLA Lite）','lite']];
 const FILS=[['palette','PLA Palette'],['basic','PLA Basic'],['lite','PLA Lite'],['petg','PETG Translucent']],FILLAB=Object.fromEntries(FILS);
 /* 系統色票：12 種色相 × 5 種深淺 (每排一種深淺、每欄一種色相) + 12 階灰 */
 const hsl=(h,s,l)=>{s/=100;l/=100;const k=n=>(n+h/30)%12,a=s*Math.min(l,1-l),f=n=>l-a*Math.max(-1,Math.min(k(n)-3,9-k(n),1));return '#'+[f(0),f(8),f(4)].map(v=>Math.round(v*255).toString(16).padStart(2,'0')).join('').toUpperCase()};
 const GRID=[];for(const L of [85,70,55,40,25])for(let i=0;i<12;i++)GRID.push(hsl(i*30,L>80?70:L<30?60:85,L));
 for(let i=0;i<12;i++){const v=Math.round(255*(1-i/11));GRID.push('#'+[v,v,v].map(x=>x.toString(16).padStart(2,'0')).join('').toUpperCase())}
 let el=null,cur=null,bypass=false,selHex='#808080',selFil='basic',selName='';
 const recent=()=>{try{const r=JSON.parse(localStorage.getItem(RK)||'[]');return Array.isArray(r)?r.filter(x=>/^#[0-9A-F]{6}([0-9A-F]{2})?$/.test(x)).slice(0,12):[]}catch(e){return []}};
 const remember=h=>{try{localStorage.setItem(RK,JSON.stringify([h,...recent().filter(x=>x!==h)].slice(0,12)))}catch(e){}};
 const nmOf=h=>{if(h.length>7)return '透明';const q=QUICK.find(x=>x[0]===h)||BASIC.find(x=>x[0]===h);return q?q[1]:hname(h)};  /* 常用色、Bambu 色名優先 */
 const sw=(h,nm,big,f)=>{const a=h.length>7;return `<button type="button" class="cpsw${big?' big':''}${a?' clear':''}" data-hex="${h}" data-nm="${esc(nm||'')}"${f?` data-qfil="${f}"`:''} title="${esc((nm||nmOf(h))+' · '+h)}" aria-label="${esc(nm||nmOf(h))}" style="${a?'':'background:'+h}"></button>`};
 /* 常用色：名稱下面寫材料 */
 const qk=(h,lab,nm,f,showFil)=>`<span class="cpq">${sw(h,lab,true,f)}<small>${esc(lab)}${f&&showFil?`<i>${FILLAB[f]}</i>`:''}</small></span>`;
 function close(){if(el){el.remove();el=null}cur=null}
 /* 確認：設定 input、送出事件 */
 function apply(){const inp=cur;if(!inp)return;const h=selHex,a=h.length>7?h.slice(7):'';inp.value=h.slice(0,7).toLowerCase();if(a)inp.dataset.alpha=a;else delete inp.dataset.alpha;
  if(inp.dataset.filOk==='1')inp.dataset.fil=selFil;
  remember(h.toUpperCase());close();inp.dispatchEvent(new Event('input',{bubbles:true}));inp.dispatchEvent(new Event('change',{bubbles:true}))}
 /* 選取 (還沒套用)：右邊預覽更新 */
 function select(h,f,nm){selHex=h.toUpperCase();if(f)selFil=f;selName=nm||'';if(!el)return;
  el.querySelectorAll('.cpsw.on').forEach(b=>b.classList.remove('on'));el.querySelectorAll(`.cpsw[data-hex="${selHex}"]`).forEach(b=>b.classList.add('on'));
  const a=selHex.length>7,pv=el.querySelector('.cpprev');pv.className='cpprev'+(a?' clear':'');pv.style.background=a?'':selHex;
  el.querySelector('.cpcode').textContent=selHex;el.querySelector('.cpname').textContent=selName||nmOf(selHex);
  el.querySelector('.hex').value=selHex.slice(0,7);
  el.querySelectorAll('.cpfil [data-fil]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.fil===selFil))}
 function open(inp){close();cur=inp;const alphaOk=inp.dataset.alphaOk==='1',filOk=inp.dataset.filOk==='1',v=(inp.value||'#808080').toUpperCase()+(inp.dataset.alpha&&alphaOk?inp.dataset.alpha:''),R=recent().filter(h=>alphaOk||h.length===7);
  selFil=FILS.some(f=>f[0]===inp.dataset.fil)?inp.dataset.fil:'basic';
  el=document.createElement('div');el.className='cpick';el.setAttribute('role','dialog');el.setAttribute('aria-label','選顏色');
  el.innerHTML=`<div class="cphd"><b>選顏色</b><span class="hint" style="margin:0">點色塊選取，按右邊「確認」套用（雙擊色塊或按 Enter 也可以）</span><button type="button" class="btn sm" data-x="1" aria-label="關閉">✕</button></div>
   <div class="cpbody"><div class="cpmain">
   <div class="cpsec"><h5>常用${filOk?'（自己帶材料）':''}</h5><div class="cprow">${QUICK.map(([h,l,n,f])=>qk(h,l,n,filOk?f:'',filOk)).join('')}${alphaOk?qk('#FFFFFF00','透明',filOk?'透明 PETG Translucent（支撐介面用，不參與混色）':'透明（支撐、透明線材用）',filOk?'petg':'',filOk):''}</div></div>
   ${R.length?`<div class="cpsec"><h5>最近用過</h5><div class="cprow">${R.map(h=>sw(h,'',false)).join('')}</div></div>`:''}
   <div class="cpsec"><h5>Bambu PLA Basic 常用色</h5><div class="cpgrid">${BASIC.map(([h,n])=>sw(h,n,false)).join('')}</div></div>
   <div class="cpsec"><h5>色票</h5><div class="cpgrid g12">${GRID.map(h=>sw(h,'',false)).join('')}</div></div>
   </div><div class="cpside">
    <div class="cpprev"></div><code class="cpcode"></code><span class="cpname"></span>
    ${filOk?`<h5>材料</h5><div class="cpfil" role="group" aria-label="材料">${FILS.map(([k,n])=>`<button type="button" class="btn sm" data-fil="${k}">${n}</button>`).join('')}</div>`:''}
    <h5>色碼</h5><input class="hex" maxlength="7" placeholder="#RRGGBB" aria-label="輸入色碼">
    <button type="button" class="btn pri" data-ok="1">確認</button>
    <button type="button" class="btn sm" data-more="1">更多顏色（調色盤）</button>
   </div></div>`;
  (inp.closest('dialog')||document.body).append(el);  /* 在對話框裡要放進對話框，不然會被擋在後面 */
  select(v,null,'');
  const r=(inp.offsetParent?inp:(inp.closest('.cvt-ph')||inp.parentElement||inp)).getBoundingClientRect(),w=el.offsetWidth,h=el.offsetHeight;  /* input 藏起來時對齊它的卡片 */
  let x=Math.min(innerWidth-w-8,Math.max(8,r.left)),y=r.bottom+6;if(y+h>innerHeight-8)y=Math.max(8,r.top-h-6);el.style.left=x+'px';el.style.top=y+'px';
  el.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;
   if(b.dataset.fil){selFil=b.dataset.fil;select(selHex,null,selName);return}
   if(b.dataset.hex){select(b.dataset.hex,b.dataset.qfil,b.dataset.nm);return}
   if(b.dataset.x){close();return}
   if(b.dataset.ok){apply();return}
   if(b.dataset.more){const i=cur;if(i.dataset.filOk==='1')i.dataset.fil=selFil;delete i.dataset.alpha;close();bypass=true;try{if(i.showPicker)i.showPicker();else i.click()}catch(err){i.click()}setTimeout(()=>bypass=false,300)}});
  el.addEventListener('dblclick',e=>{const b=e.target.closest('.cpsw');if(b){select(b.dataset.hex,b.dataset.qfil,b.dataset.nm);apply()}});
  const hx=el.querySelector('.hex');
  hx.addEventListener('input',()=>{const t=hx.value.trim();if(validHex(t))select(normHex(t),null,'')});
  el.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();if(e.target===hx&&!validHex(hx.value.trim())){toast('色碼要是 #RRGGBB 的格式');return}apply()}});
  const on=el.querySelector('.cpsw.on')||el.querySelector('.cpsw');if(on)on.focus()}
 /* 攔住所有 color input 的點擊 (滑鼠、鍵盤都會觸發 click) */
 document.addEventListener('click',e=>{const t=e.target;if(t instanceof HTMLInputElement&&t.type==='color'&&!bypass){e.preventDefault();open(t);return}
  if(el&&!el.contains(t))close()},true);
 document.addEventListener('keydown',e=>{if(el&&e.key==='Escape'){e.preventDefault();e.stopImmediatePropagation();const i=cur;close();if(i)i.focus()}},true);  /* Esc 只關面板，不關對話框 */
 return {open,close,select,apply,BASIC,GRID,QUICK,isOpen:()=>!!el};
})();
