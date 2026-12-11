/* 啟動：建立範例來源、還原上次的編輯、畫出第一個畫面。最後載入。 */
for(const id of ['cmykw','hedgehog']){const S=SAMPLES[id],d={name:S.name,key:S.key,sample:id,slots:clone(S.slots),orig:clone(S.slots),usage:S.usage,fil:S.fil,info:S.info};
 const prev=readSaved(S.key);if(prev&&prev.slots&&prev.slots.length===d.slots.length)d.slots=prev.slots;
 let s=S.sel;try{const v=localStorage.getItem(KEY+'sel:'+id);if(v!==null&&+v>=0&&+v<d.slots.length)s=+v}catch(e){}
 srcs[id]={doc:d,hist:[],fut:[],sel:s,zip:null,cfgPath:'',cfgObj:null,cfgNL:'\n',cfgTail:''}}
({doc,hist,fut,sel,zip,cfgPath,cfgObj,cfgNL,cfgTail}=srcs.hedgehog);cur='hedgehog';
afterLoad();
setTimeout(()=>show3D(true),0);
if(window.claude)$('#online').hidden=true;
/* 「上傳到 claude.ai」：只有用 main.py 開的本機網頁才有，main.py 會透過已登入的 Claude Code 上傳 */
let UP=null;
if(!window.claude&&/^https?:$/.test(location.protocol))fetch('/api/info',{headers:{'X-Mix3mf':'1'}}).then(r=>r.ok?r.json():null).then(i=>{if(i&&i.upload){UP=i;$('#upload').hidden=false}}).catch(()=>{});
$('#upload').onclick=async()=>{if(!UP)return;
 let res;try{const r=await fetch('/api/upload',{method:'POST',headers:{'X-Mix3mf':'1'}});res=await r.json()}catch(e){res={ok:false,message:'開不了上傳 app：連不到 main.py，請確認它還開著'}}
 toast(res.message,res.ok?'打開網頁':null,()=>open(res.url||UP.url,'_blank','noopener'))};
/* 「下載專案（zip）」：整個專案（網頁、本機上傳 app、start.bat、設計手冊），在瀏覽器裡用 JSZip 壓成一個 zip。
   檔案清單在 js/project_files.js；網頁以外的檔案是 project/ 底下的文字副本（app/upload_claude_ai.py 自動產生）。按了才載入。 */
function loadProjectList(){return window.PROJECT_FILES?Promise.resolve(window.PROJECT_FILES):new Promise((ok,no)=>{
 const s=document.createElement('script');s.src='js/project_files.js';
 s.onload=()=>window.PROJECT_FILES?ok(window.PROJECT_FILES):no(new Error('檔案清單是空的'));s.onerror=()=>no(new Error('找不到檔案清單 js/project_files.js'));document.head.append(s)})}
async function buildProjectZip(){
 if(!window.JSZip)throw new Error('壓縮工具還沒載入，請確認有網路後重新整理');
 const L=await loadProjectList(),z=new JSZip(),top=L.top||'';
 z.file(top+'請先閱讀.txt','﻿'+L.readme.replace(/\n/g,'\r\n'));
 for(let i=0;i<L.files.length;i++){const f=L.files[i];busy('準備專案檔…',.1+.7*i/L.files.length);
  const r=await fetch(f.url);if(!r.ok)throw new Error('抓不到 '+f.url+'（'+r.status+'）');z.file(top+f.zip,await r.arrayBuffer())}
 return {name:L.name,blob:await z.generateAsync({type:'blob',compression:'DEFLATE',compressionOptions:{level:9}},m=>busy('壓縮中…',.8+.2*m.percent/100))}}
async function saveFile(blob,name,okMsg){/* 通用下載：claude.ai 裡走 downloads，其他直接下載 */
 const wait=IN_FRAME?20000:4000;if(dlP&&IN_FRAME)busy('準備下載…',.5);
 const dl=dlP?await Promise.race([dlP,new Promise(r=>setTimeout(()=>r(null),wait))]):null;busy(false);
 if(dl){try{await dl.save({filename:name,data:blob});toast(okMsg)}catch(err){toast(DL_MSG[err&&err.code]||'這裡無法下載檔案，請改用瀏覽器開啟這個頁面')}}
 else if(IN_FRAME)toast('這個檢視不能下載檔案，請改用瀏覽器開啟這個頁面');
 else{const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(a.href),60000);toast(okMsg)}}
$('#dlproj').onclick=async()=>{busy('準備專案檔…',.05);
 try{const P=await buildProjectZip();
  await saveFile(P.blob,P.name,`已下載 ${P.name}（${(P.blob.size/1024).toFixed(0)} KB）：解壓縮後先看「請先閱讀.txt」`)}
 catch(e){busy(false);toast('無法下載專案：'+(e.message||e))}};
if(IN_FRAME)$('#expNote').textContent='在 claude.ai 上匯出時，檔案會存成 .3mf.zip（平台不允許 .3mf 副檔名），下載後把 .zip 刪掉就好。';
