/* 3D 預覽的大小：拖曳下方把手調高度、「寬版」佔滿整個頁面寬度、「全螢幕」。高度和寬版會記住 (localStorage)。
   3D 畫面本身由 viewer3d.js 的 ResizeObserver 跟著容器大小調整。需要 app.js (KEY、toast)。 */
(()=>{
 const fig=$('#vfig'),grip=$('#vgrip'),ed=document.querySelector('.ed'),view=document.querySelector('.card.view');
 const HK=KEY+'view:h',WK=KEY+'view:wide',minH=240,maxH=()=>Math.max(minH,Math.round(innerHeight*1.6));  /* 寬版預設就有視窗高的 97%，上限要比它高才拉得大 */
 const setH=h=>{if(h==null){fig.style.height='';return}fig.style.height=Math.max(minH,Math.min(maxH(),Math.round(h)))+'px'};
 /* 記住的高度 */
 try{const h=+localStorage.getItem(HK);if(h)setH(h)}catch(e){}
 /* 拖曳把手：按住往下拉變高、往上推變矮；雙擊恢復預設 */
 let y0=0,h0=0,dragging=false;
 grip.addEventListener('pointerdown',e=>{if(e.button!==0)return;dragging=true;y0=e.clientY;h0=fig.getBoundingClientRect().height;try{grip.setPointerCapture(e.pointerId)}catch(err){}  /* 拿不到也照樣能拖 */grip.classList.add('on');e.preventDefault()});
 grip.addEventListener('pointermove',e=>{if(dragging)setH(h0+e.clientY-y0)});
 const end=()=>{if(!dragging)return;dragging=false;grip.classList.remove('on');try{localStorage.setItem(HK,parseInt(fig.style.height)||'')}catch(e){}};
 grip.addEventListener('pointerup',end);grip.addEventListener('pointercancel',end);
 grip.addEventListener('dblclick',()=>{setH(null);try{localStorage.removeItem(HK)}catch(e){}});
 /* 鍵盤也能調 (無障礙)：把手可以 Tab 到，上下鍵每次 40px */
 grip.addEventListener('keydown',e=>{if(e.key!=='ArrowUp'&&e.key!=='ArrowDown')return;e.preventDefault();
  setH(fig.getBoundingClientRect().height+(e.key==='ArrowDown'?40:-40));try{localStorage.setItem(HK,parseInt(fig.style.height))}catch(err){}});
 /* 寬版：3D 預覽佔滿整個頁面寬度，耗材設定移到下面 */
 const wide=on=>{ed.classList.toggle('wide',on);$('#vwide').setAttribute('aria-pressed',on);try{localStorage.setItem(WK,on?'1':'0')}catch(e){}};
 /* 預設寬版；使用者關掉過 (記成 '0') 才用窄版 */
 {let w=true;try{w=localStorage.getItem(WK)!=='0'}catch(e){}ed.classList.toggle('wide',w);$('#vwide').setAttribute('aria-pressed',w)}
 $('#vwide').onclick=()=>wide(!ed.classList.contains('wide'));
 /* 全螢幕：連同塗色工具一起；Esc 離開 */
 const fsOK=!!(view.requestFullscreen&&document.fullscreenEnabled);
 if(!fsOK)$('#vfull').hidden=true;
 $('#vfull').onclick=async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await view.requestFullscreen()}catch(e){toast('這裡不能全螢幕，可以改用「寬版」或拖曳下方把手調大')}};
 document.addEventListener('fullscreenchange',()=>{const on=document.fullscreenElement===view;$('#vfull').setAttribute('aria-pressed',on);$('#vfull').title=on?'離開全螢幕（Esc）':'全螢幕'});
})();
/* 視角按鈕：正 / 背 / 左 / 右 / 上 / 下，讓整個模型剛好放進畫面。
   3MF 是 Z 朝上、正面朝 -Y；3D 預覽把模型轉成 Y 朝上，所以正面 = 畫面的 +Z 方向。 */
const VIEWS={front:[0,0,1],back:[0,0,-1],left:[-1,0,0],right:[1,0,0],top:[0,1,1e-4],bottom:[0,-1,1e-4]};
function viewFrom(name){if(!V.obj||!VIEWS[name])return;const T=THREE,box=new T.Box3().setFromObject(V.obj.o),sp=box.getBoundingSphere(new T.Sphere());
 const dist=sp.radius/Math.sin(V.cam.fov*Math.PI/360)*1.08,dir=new T.Vector3(...VIEWS[name]).normalize();
 V.cam.position.copy(sp.center).addScaledVector(dir,dist);V.cam.near=dist/200;V.cam.far=dist*50;V.cam.updateProjectionMatrix();
 V.ctl.target.copy(sp.center);V.ctl.update();req()}
$('#vview').addEventListener('click',e=>{const b=e.target.closest('[data-view]');if(b)viewFrom(b.dataset.view)});
/* 存成圖片：把目前的 3D 畫面存成 PNG (筆刷圈圈先藏起來)。下載用 main.js 的 saveFile (claude.ai 上也能存) */
$('#vshot').onclick=async()=>{if(!V.r||!V.obj){toast('3D 預覽還沒準備好');return}
 const ring=typeof PNT!=='undefined'&&PNT.ring,vis=ring&&ring.visible;if(ring)ring.visible=false;
 V.r.render(V.scene,V.cam);
 const blob=await new Promise(r=>V.r.domElement.toBlob(r,'image/png'));if(ring)ring.visible=vis;req();
 if(!blob){toast('存圖失敗');return}
 const name=(doc&&doc.name?doc.name.replace(/\.3mf$/i,''):'3mf-color-mixer')+'-3D預覽.png';
 await saveFile(blob,name,'已存成 '+name)};
/* 雙擊模型 = 以那一點為旋轉中心並拉近一半 (小零件才看得清楚)；雙擊空白處 = 整個模型放回畫面。
   塗色模式時雙擊會被當成兩次塗色，所以只在不塗色時作用。鏡頭用 0.25 秒平滑移過去。 */
function vfocus(to,dist){const c=V.ctl,cam=V.cam,t0=c.target.clone(),p0=cam.position.clone(),dir=p0.clone().sub(t0).normalize(),p1=to.clone().addScaledVector(dir,dist);
 c.minDistance=Math.min(c.minDistance,dist*.25);const st=performance.now(),D=250;
 const step=()=>{const k=Math.min(1,(performance.now()-st)/D),e=k<.5?2*k*k:1-Math.pow(-2*k+2,2)/2;
  c.target.lerpVectors(t0,to,e);cam.position.lerpVectors(p0,p1,e);c.update();if(V.r)V.r.render(V.scene,V.cam);if(k<1)requestAnimationFrame(step);else req()};step()}
addEventListener('dblclick',e=>{if(!V.r||e.target!==V.r.domElement||!V.obj||(typeof PNT!=='undefined'&&PNT.on))return;
 const h=V.obj.kind==='mesh'&&typeof phit==='function'?phit(e):null;
 if(!h){fit3D();return}e.preventDefault();vfocus(h.w,V.cam.position.distanceTo(V.ctl.target)*.5)});
