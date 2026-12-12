/* 記住上次開的檔案：每次成功開檔，把檔案本身存進瀏覽器的 IndexedDB (網頁不能自己去讀電腦裡的檔案)；
   下次打開網頁就問「要載入上次的檔案嗎？」並顯示檔名、大小、時間；倒數 3 秒自動載入 (點一下或按任何鍵就停止倒數)。
   瀏覽器不讓存 (例如某些嵌入環境) 就安靜略過。
   需要 app.js、file3mf.js 的 load()。 */
const Recent=(()=>{
 const DB='mix3mf',ST='recent',KEYN='last',MAX=300*1024*1024;  /* 超過 300 MB 的檔案不存 */
 function open(){return new Promise((ok,no)=>{let r;try{r=indexedDB.open(DB,1)}catch(e){return no(e)}
  r.onupgradeneeded=()=>r.result.createObjectStore(ST);r.onsuccess=()=>ok(r.result);r.onerror=()=>no(r.error)})}
 async function tx(mode,fn){const db=await open();return new Promise((ok,no)=>{const t=db.transaction(ST,mode),s=t.objectStore(ST),req=fn(s);
  t.oncomplete=()=>{db.close();ok(req&&req.result)};t.onerror=t.onabort=()=>{db.close();no(t.error)}})}
 const put=v=>tx('readwrite',s=>s.put(v,KEYN)),get=()=>tx('readonly',s=>s.get(KEYN)),del=()=>tx('readwrite',s=>s.delete(KEYN));
 async function remember(file){if(!file||!file.size||file.size>MAX)return false;
  try{const old=await get();
   /* 同一個檔案 (檔名、大小都一樣) 就不再存一次：重存大檔案很慢，存到一半關掉頁面還可能把記錄弄壞；只更新時間 */
   if(old&&old.blob&&old.name===file.name&&old.size===file.size){old.time=Date.now();await put(old);return true}
   await put({name:file.name,size:file.size,time:Date.now(),blob:file});return true}catch(e){return false}}
 const AUTO=3;  /* 幾秒後自動載入 */
 let tick=0;
 const stopCount=()=>{if(tick){clearInterval(tick);tick=0}const y=$('#recentYes'),h=$('#recentAuto');if(y)y.textContent='載入';if(h)h.textContent=''};
 const kb=n=>n>=1048576?(n/1048576).toFixed(1)+' MB':Math.max(1,Math.round(n/1024))+' KB';
 async function offer(){let r;try{r=await get()}catch(e){return}
  if(!r||!r.blob)return;
  if(typeof cur!=='undefined'&&cur==='file')return;  /* 查詢還沒回來，使用者就已經開了檔案：不要再問 */
  const d=$('#recentDlg'),when=new Date(r.time);
  $('#recentName').textContent=r.name;
  $('#recentInfo').textContent=`${kb(r.size)} · 上次開啟：${when.toLocaleDateString()} ${when.toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})}`;
  $('#recentYes').onclick=async()=>{d.close();await load(new File([r.blob],r.name,{type:r.blob.type||''}))};
  $('#recentNo').onclick=()=>d.close();
  $('#recentForget').onclick=async()=>{d.close();try{await del()}catch(e){}toast('已忘記上次的檔案')};
  try{d.showModal()}catch(e){return}
  /* 倒數：按鈕顯示「載入（3）」，時間到自動載入；使用者點一下或按任何鍵就停止倒數，自己選 */
  let n=AUTO;const y=$('#recentYes'),h=$('#recentAuto'),show=()=>{y.textContent=`載入（${n}）`;h.textContent=`${n} 秒後自動載入（點一下或按任何鍵就停止倒數）`};
  stopCount();show();
  tick=setInterval(()=>{if(!d.open){stopCount();return}n--;if(n<=0){stopCount();y.click()}else show()},1000);
  const halt=e=>{if(e.type==='keydown'&&e.key==='Enter'&&document.activeElement===y)return;stopCount()};  /* 直接按 Enter 載入就不用停 */
  d.addEventListener('pointerdown',halt,{once:true,capture:true});d.addEventListener('keydown',halt,{once:true,capture:true});
  d.addEventListener('close',stopCount,{once:true})}
 /* 開檔成功才記住 (load 後 doc.name 是這個檔名) */
 {const l0=load;load=async function(file,opts){{const d=$('#recentDlg');if(d&&d.open)d.close()}  /* 詢問框開著時又開了別的檔案：關掉詢問 */const r=await l0.apply(this,arguments);
  if(file&&doc&&doc.name===file.name&&!doc.sample)remember(file);return r}}
 return {offer,remember,get,del}})();
