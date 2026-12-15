/* 貼圖：把一張圖片 (logo、文字、圖案) 從目前的視角投影到模型上。
   圖片先半透明地蓋在 3D 畫面上：拖曳移動、拖右下角或滾輪縮放；按「套用貼圖」後，
   框住的範圍裡看得到的三角形 (跟框選一樣，用 pboxTris) 取三角形中心對到的圖片像素，
   換成顏色最接近的耗材 (ΔE2000，混色耗材用估算出來的顏色)。透明的地方不塗。一次套用 = 一步，可以復原。
   需要 paint3d.js (pboxTris、psrc、pdone、PNT)、colormatch.js (ColorMatch)。 */
const Decal=(()=>{
 const D={on:false,img:null,data:null,W:0,H:0,x:0,y:0,w:0,rot:0,el:null,name:''};
 const host=()=>V.r.domElement.parentElement;
 function open(file){if(!file)return;if(!/^image\//.test(file.type)&&!/\.(png|jpe?g|gif|webp|bmp|svg)$/i.test(file.name))return toast('貼圖要用圖片檔（PNG、JPG、WebP、SVG…）');
  const url=URL.createObjectURL(file),img=new Image();
  img.onload=()=>{const W0=img.naturalWidth||512,H0=img.naturalHeight||512,k=Math.min(1,1024/Math.max(W0,H0)),W=Math.max(1,Math.round(W0*k)),H=Math.max(1,Math.round(H0*k));
   const cv=document.createElement('canvas');cv.width=W;cv.height=H;const g=cv.getContext('2d',{willReadFrequently:true});g.drawImage(img,0,0,W,H);
   let data;try{data=g.getImageData(0,0,W,H).data}catch(e){URL.revokeObjectURL(url);return toast('讀不到這張圖片的像素')}
   Object.assign(D,{img,data,W,H,name:file.name});show(url)};
  img.onerror=()=>{URL.revokeObjectURL(url);toast('這個圖片檔打不開')};img.src=url}
 function show(url){const h=host();if(getComputedStyle(h).position==='static')h.style.position='relative';
  if(!D.el){D.el=document.createElement('div');D.el.className='pdecal';D.el.innerHTML='<img alt="貼圖預覽" draggable="false"><span class="pdh" title="拖曳調整大小"></span>';bind(D.el)}
  const im=D.el.querySelector('img');if(im.src&&im.src.startsWith('blob:'))URL.revokeObjectURL(im.src);im.src=url;h.append(D.el);
  const r=V.r.domElement.getBoundingClientRect(),hr=h.getBoundingClientRect();D.w=Math.min(r.width,r.height)*.5;
  D.x=r.left-hr.left+(r.width-D.w)/2;D.y=r.top-hr.top+(r.height-D.w*D.H/D.W)/2;D.rot=0;D.on=true;D.el.hidden=false;place();
  $('#pdecalBar').hidden=false;$('#pdecalName').textContent=D.name;alpha();pring(null);
  toast('拖曳移動貼圖、拖右下角或滾輪縮放、旋轉模型找好角度，再按「套用貼圖」')}
 function place(){const e=D.el;if(!e)return;e.style.left=D.x+'px';e.style.top=D.y+'px';e.style.width=D.w+'px';e.style.height=(D.w*D.H/D.W)+'px';e.style.transform=D.rot?`rotate(${D.rot}deg)`:'';const o=$('#pdecalRot');if(o)o.textContent=(((D.rot%360)+540)%360-180)+'°'}
 /* 旋轉 (度，順時針)。以中心轉 */
 function rotate(d){D.rot=Math.round(D.rot+d);place()}
 function alpha(){if(D.el)D.el.style.opacity=(+$('#pdecalA').value||60)/100}
 function bind(el){let drag=null;
  el.addEventListener('pointerdown',e=>{if(e.button!==0)return;e.preventDefault();e.stopPropagation();drag={rs:e.target.classList.contains('pdh'),sx:e.clientX,sy:e.clientY,x:D.x,y:D.y,w:D.w};try{el.setPointerCapture(e.pointerId)}catch(_){}});
  el.addEventListener('pointermove',e=>{if(!drag)return;const dx=e.clientX-drag.sx,dy=e.clientY-drag.sy;
   if(drag.rs)D.w=Math.max(16,drag.w+Math.max(dx,dy*D.W/D.H));else{D.x=drag.x+dx;D.y=drag.y+dy}place()});
  const end=()=>{drag=null};el.addEventListener('pointerup',end);el.addEventListener('pointercancel',end);
  el.addEventListener('wheel',e=>{e.preventDefault();e.stopPropagation();if(e.shiftKey){rotate(((e.deltaY||e.deltaX)<0?-5:5));return}  /* Shift+滾輪 = 旋轉 */
   const k=e.deltaY<0?1.1:1/1.1,cx=D.x+D.w/2,cy=D.y+D.w*D.H/D.W/2;D.w=Math.max(16,D.w*k);D.x=cx-D.w/2;D.y=cy-D.w*D.H/D.W/2;place()},{passive:false})}
 function fromFile(f){if(!doc||!doc.mesh)return toast('先開一個 3mf 檔，再把圖片放上去當貼圖');if(!paintable())return toast('這個模型不能塗色，所以不能放貼圖');
  if(!PNT.on){paintMode(true);const w=()=>V.r?open(f):setTimeout(w,50);return w()}open(f)}
 const isImg=f=>!!f&&(/^image\//.test(f.type)||/\.(png|jpe?g|gif|webp|bmp|svg)$/i.test(f.name||''));
 /* Ctrl+V 貼上圖片 = 貼圖 (在文字框裡貼文字不管) */
 addEventListener('paste',e=>{const it=[...(e.clipboardData&&e.clipboardData.items||[])].find(x=>x.kind==='file'&&/^image\//.test(x.type));if(!it)return;
  const f=it.getAsFile();if(!f)return;e.preventDefault();fromFile(new File([f],f.name&&f.name!=='image.png'?f.name:'貼上的圖片.png',{type:f.type}))});
 function close(){D.on=false;if(D.el)D.el.hidden=true;const b=$('#pdecalBar');if(b)b.hidden=true}
 /* 圖片像素 -> 最接近的耗材 (同一個顏色只算一次) */
 function matcher(){const S=doc.slots,labs=S.map(s=>ColorMatch.hex2lab(s.mixed?mixOf(S,s):s.hex)),cache=new Map();
  return (r,g,b)=>{const key=(r>>2)<<12|(g>>2)<<6|(b>>2);let k=cache.get(key);if(k!==undefined)return k;
   const L=ColorMatch.hex2lab(toHex([r,g,b]));let bd=Infinity;k=0;labs.forEach((l,i)=>{const d=ColorMatch.deltaE2000(L,l);if(d<bd){bd=d;k=i}});cache.set(key,k);return k}}
 function apply(){if(!D.on||!doc||!doc.mesh)return;const rc=D.el.getBoundingClientRect(),b={x0:rc.left,y0:rc.top,x1:rc.right,y1:rc.bottom};
  const go=()=>{const list=pboxTris(b);if(!list.length){toast('貼圖範圍裡沒有看得到的模型，移到模型上再套用');return}
   const o3=V.obj.o;o3.updateMatrixWorld();V.cam.updateMatrixWorld();const cr=V.r.domElement.getBoundingClientRect();
   const m=new THREE.Matrix4().multiplyMatrices(V.cam.projectionMatrix,V.cam.matrixWorldInverse).multiply(o3.matrixWorld).elements,c=pcent();
   const near=matcher(),act=[],used=new Map();let skip=0;PNT.C=slotColors();
   const cx=(rc.left+rc.right)/2,cy=(rc.top+rc.bottom)/2,ow=D.el.offsetWidth,oh=D.el.offsetHeight,an=D.rot*Math.PI/180,cs=Math.cos(an),sn=Math.sin(an);
   for(const i of list){const x=c[i*3],y=c[i*3+1],z=c[i*3+2],w=m[3]*x+m[7]*y+m[11]*z+m[15];
    const sx=cr.left+((m[0]*x+m[4]*y+m[8]*z+m[12])/w+1)/2*cr.width,sy=cr.top+(1-(m[1]*x+m[5]*y+m[9]*z+m[13])/w)/2*cr.height;
    const dx=sx-cx,dy=sy-cy,lu=(dx*cs+dy*sn)/ow+.5,lv=(-dx*sn+dy*cs)/oh+.5;if(lu<0||lu>=1||lv<0||lv>=1){skip++;continue}
    const u=Math.min(D.W-1,Math.floor(lu*D.W)),v=Math.min(D.H-1,Math.floor(lv*D.H)),j=(v*D.W+u)*4;
    if(D.data[j+3]<128){skip++;continue}  /* 透明的地方不塗 */
    const k=near(D.data[j],D.data[j+1],D.data[j+2]);used.set(k,(used.get(k)||0)+1);psrc(i,k,act)}
   PNT.op=/^文字「/.test(D.name)?'文字':'貼圖';PNT.opSlot=used.size===1?[...used.keys()][0]:-1;pdone(act);close();
   const parts=[...used].sort((a,b)=>b[1]-a[1]).map(([k,n])=>`${k+1} ${nameOf(k)} ${n.toLocaleString()}`).join('、');
   toast(act.length?`已套用貼圖：改了 ${act.length.toLocaleString()} 個三角形（${parts}）`:'貼圖的顏色跟原本一樣，沒有改到','復原',()=>pundo())};
  if(doc.mesh.count<2e5)return go();busy('套用貼圖…',.5);setTimeout(()=>{try{go()}finally{busy(false)}},30)}
 /* 文字：用目前耗材的顏色 (混色耗材用估算的顏色，套用時才會對回同一個耗材) 把文字畫成透明背景的圖片，再當貼圖放上去 */
 const FONTS={sans:"system-ui,'Microsoft JhengHei','PingFang TC','Noto Sans TC',sans-serif",serif:"'PMingLiU','Songti TC','Noto Serif TC',serif",mono:"Consolas,'Courier New',monospace"};
 function textImage(str,font,bold,hex){const lines=String(str).split(/\r?\n/).map(s=>s.trimEnd()).filter((s,i,a)=>s||a.length===1);
  const px=160,f=(bold?'bold ':'')+px+'px '+(FONTS[font]||FONTS.sans),cv=document.createElement('canvas'),g=cv.getContext('2d');g.font=f;
  const lh=px*1.2,w=Math.ceil(Math.max(1,...lines.map(s=>g.measureText(s).width))),pad=Math.round(px*.15);
  cv.width=Math.min(4096,w+pad*2);cv.height=Math.min(4096,Math.ceil(lh*lines.length)+pad*2);
  g.font=f;g.fillStyle=hex;g.textBaseline='middle';g.textAlign='center';lines.forEach((s,i)=>g.fillText(s,cv.width/2,pad+lh*(i+.5)));
  return new Promise(r=>cv.toBlob(b=>r(b),'image/png'))}
 async function text(){const str=$('#ptextIn').value.trim();if(!str){$('#ptextIn').focus();return toast('先輸入要放上去的文字')}
  if(!doc||!doc.slots[sel])return;const S=doc.slots,s=S[sel],hex=s.mixed?mixOf(S,s):s.hex;
  const b=await textImage(str,$('#ptextFont').value,$('#ptextBold').checked,hex);
  open(new File([b],'文字「'+str.replace(/\s+/g,' ').slice(0,20)+'」.png',{type:'image/png'}))}
 $('#ptextGo').onclick=text;$('#ptextIn').addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();text()}});
 $('#pdecal').onclick=()=>$('#pdecalFile').click();
 $('#pdecalFile').onchange=e=>{const f=e.target.files[0];e.target.value='';if(f)open(f)};
 /* 貼圖開著時 Enter = 套用 (在文字框裡不算) */
 addEventListener('keydown',e=>{if(!D.on||e.key!=='Enter'||e.ctrlKey||e.altKey||(e.target&&e.target.matches&&e.target.matches('input,textarea,select,button')))return;e.preventDefault();apply()});
 $('#pdecalL').onclick=()=>rotate(-15);$('#pdecalR').onclick=()=>rotate(15);$('#pdecalGo').onclick=apply;$('#pdecalX').onclick=close;$('#pdecalA').oninput=alpha;
 return {open,close,apply,text,textImage,rotate,fromFile,isImg,get on(){return D.on},state:D};
})();
/* 關掉塗色時一起關掉貼圖 */
{const pm0=paintMode;paintMode=function(on){if(!on)Decal.close();return pm0.apply(this,arguments)}}
