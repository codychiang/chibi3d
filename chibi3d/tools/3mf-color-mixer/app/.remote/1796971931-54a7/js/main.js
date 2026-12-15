/* 啟動：建立範例來源、還原上次的編輯、畫出第一個畫面。最後載入。 */
for(const id of ['cmykw','hedgehog']){const S=SAMPLES[id],d={name:S.name,key:S.key,sample:id,slots:clone(S.slots),orig:clone(S.slots),usage:S.usage,fil:S.fil,info:S.info};
 const prev=readSaved(S.key);if(prev&&prev.slots&&prev.slots.length===d.slots.length)d.slots=prev.slots;
 let s=S.sel;try{const v=localStorage.getItem(KEY+'sel:'+id);if(v!==null&&+v>=0&&+v<d.slots.length)s=+v}catch(e){}
 srcs[id]={doc:d,hist:[],fut:[],sel:s,zip:null,cfgPath:'',cfgObj:null,cfgNL:'\n',cfgTail:''}}
({doc,hist,fut,sel,zip,cfgPath,cfgObj,cfgNL,cfgTail}=srcs.hedgehog);cur='hedgehog';
afterLoad();
setTimeout(()=>show3D(true),0);
if(IN_FRAME)$('#expNote').textContent='在 claude.ai 上匯出時，檔案會存成 .3mf.zip（平台不允許 .3mf 副檔名），下載後把 .zip 刪掉就好。';
