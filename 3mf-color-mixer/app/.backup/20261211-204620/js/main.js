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
 if(!confirm(`要把這個網頁上傳到 claude.ai 嗎？\n\n會更新公開網頁：${UP.url}\n所有拿到連結的人都會看到新版本。\n\n按「確定」後會開一個 Claude Code 視窗，到發佈那一步會問你，在那個視窗按「允許」才會真的上傳。`))return;
 let res;try{const r=await fetch('/api/upload',{method:'POST',headers:{'X-Mix3mf':'1'}});res=await r.json()}catch(e){res={ok:false,message:'開不了上傳視窗：連不到 main.py，請確認它還開著'}}
 toast(res.message,res.ok?'打開網頁':null,()=>open(res.url||UP.url,'_blank','noopener'))};
if(location.protocol!=='file:')$('#expNote').textContent='在 claude.ai 上匯出時，檔案會存成 .3mf.zip（平台不允許 .3mf 副檔名），下載後把 .zip 刪掉就好。';
