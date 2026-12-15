/* .blend 轉換對話框與 Bambu Lab P3C 3MF 產生器。需要 JSZip、color.js、colormatch.js、blend.js、tpl_p3c.js、app.js。 */
const Blend2MF=(()=>{
 const CMYKW_KEY=KEY+'cmykw.p3c';
 const xmlEsc=s=>String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
 const uuid=()=>{
  const h=n=>Math.floor(Math.random()*0x100000000).toString(16).padStart(8,'0');
  const a=h(),b=h(),c=h(),d=h();
  return `${a}-${b.slice(0,4)}-4${b.slice(5,8)}-${((parseInt(c[0],16)&3)|8).toString(16)}${c.slice(1,4)}-${c.slice(4,8)}${d}`;
 };

 function loadPhys(){
  try{
   const s=JSON.parse(localStorage.getItem(CMYKW_KEY)||'null');
   if(Array.isArray(s)&&s.length===CMYKW_P3C.length)
    return CMYKW_P3C.map((d,i)=>({...d,hex:validHex(s[i])?normHex(s[i]):d.hex}));
  }catch(e){}
  return CMYKW_P3C.map(d=>({...d}));
 }
 function savePhys(phys){
  try{localStorage.setItem(CMYKW_KEY,JSON.stringify(phys.map(p=>p.hex)))}catch(e){}
 }

 // Collect deduplicated materials from checked collections (sorted by triangle count desc)
 function collectMaterials(cols){
  const byHex=new Map();
  for(const c of cols){
   if(!c.checked)continue;
   for(const o of c.objects){
    for(const p of o.parts){
     const hex=p.mat.hex,tc=p.tris.length/3;
     let e=byHex.get(hex);
     if(!e){e={hex,name:p.mat.name,triCount:0,names:new Set()};byHex.set(hex,e)}
     e.triCount+=tc;e.names.add(p.mat.name);
    }
   }
  }
  return [...byHex.values()].sort((a,b)=>b.triCount-a.triCount);
 }

 // Compute combined bounding box of checked collections
 function calcBounds(cols){
  let mnX=Infinity,mnY=Infinity,mnZ=Infinity,mxX=-Infinity,mxY=-Infinity,mxZ=-Infinity,objs=0,tris=0;
  for(const c of cols){
   if(!c.checked)continue;
   for(const o of c.objects){
    objs++;tris+=o.triCount;
    const b=o.bbox;
    if(b.min[0]<mnX)mnX=b.min[0];if(b.max[0]>mxX)mxX=b.max[0];
    if(b.min[1]<mnY)mnY=b.min[1];if(b.max[1]>mxY)mxY=b.max[1];
    if(b.min[2]<mnZ)mnZ=b.min[2];if(b.max[2]>mxZ)mxZ=b.max[2];
   }
  }
  if(!objs)return {objs:0,tris:0,size:[0,0,0],min:[0,0,0],max:[0,0,0]};
  return {objs,tris,size:[mxX-mnX,mxY-mnY,mxZ-mnZ],min:[mnX,mnY,mnZ],max:[mxX,mxY,mxZ]};
 }

 function buildProjectSettings(slots){
  const cfg=clone(TPL_P3C.cfg),n=slots.length;
  for(const [k,mult] of Object.entries(TPL_P3C.per)){
   if(k==='filament_self_index'){
    const arr=[];
    for(let i=0;i<n;i++)for(let m=0;m<mult;m++)arr.push(String(i+1));
    cfg[k]=arr;
   }else{
    const unit=cfg[k],arr=[];
    for(let i=0;i<n;i++)for(let m=0;m<mult;m++)arr.push(unit[m]);
    cfg[k]=arr;
   }
  }
  for(const k of TPL_P3C.sq){
   const arr=[];
   for(let i=0;i<n;i++)for(let j=0;j<n;j++)arr.push(i===j?'0':'280');
   cfg[k]=arr;
  }
  cfg.different_settings_to_system=Array(n+2).fill('');
  cfg.filament_colour=slots.map(s=>s.hex);
  cfg.filament_multi_colour=slots.map(s=>s.hex);
  cfg.filament_is_mixed=slots.map(s=>s.mixed?'1':'0');
  cfg.filament_mixed_components=slots.map(s=>s.mixed?s.comps.map(c=>c+1).join(','):'');
  cfg.filament_mixed_sublayer_ratios=slots.map(s=>s.mixed?s.ratios.map(v=>v.toFixed(4)).join(','):'');
  cfg.filament_volume_map=slots.map(()=>'0');
  cfg.filament_map=slots.map(()=>'1');
  cfg.filament_nozzle_map=slots.map(()=>'0');
  return JSON.stringify(cfg,null,4)+'\n';
 }

 // Build Bambu Studio P3C .3mf Blob
 async function build3mf(parsed,plan,baseName,onProg){
  const z=new JSZip();
  const checkedCols=parsed.collections.filter(c=>c.checked);
  const hexToSlot=new Map();
  plan.matches.forEach(m=>hexToSlot.set(m.targetHex,m.slotIndex+1)); // 1-based extruder

  // Compute each collection's bbox and placement on 256x256 bed (center 128,128)
  const colInfos=checkedCols.map(c=>{
   let mnX=Infinity,mnY=Infinity,mnZ=Infinity,mxX=-Infinity,mxY=-Infinity,mxZ=-Infinity;
   for(const o of c.objects){
    const b=o.bbox;
    if(b.min[0]<mnX)mnX=b.min[0];if(b.max[0]>mxX)mxX=b.max[0];
    if(b.min[1]<mnY)mnY=b.min[1];if(b.max[1]>mxY)mxY=b.max[1];
    if(b.min[2]<mnZ)mnZ=b.min[2];if(b.max[2]>mxZ)mxZ=b.max[2];
   }
   return {col:c,min:[mnX,mnY,mnZ],max:[mxX,mxY,mxZ],cx:(mnX+mxX)/2,cy:(mnY+mxY)/2,w:mxX-mnX,d:mxY-mnY,h:mxZ-mnZ};
  });

  // Preserve relative XY if all fit within 240x240, otherwise arrange side-by-side
  const allB=calcBounds(parsed.collections);
  const keepRel=colInfos.length===1||(allB.size[0]<=240&&allB.size[1]<=240);
  const gCx=(allB.min[0]+allB.max[0])/2,gCy=(allB.min[1]+allB.max[1])/2;
  const placements=[];
  if(keepRel){
   for(const ci of colInfos){
    placements.push({tx:128+(ci.cx-gCx),ty:128+(ci.cy-gCy),tz:0});
   }
  }else{
   const gap=8;
   const totW=colInfos.reduce((a,c)=>a+c.w,0)+gap*(colInfos.length-1);
   let curX=128-totW/2;
   for(const ci of colInfos){
    placements.push({tx:curX+ci.w/2,ty:128,tz:0});
    curX+=ci.w+gap;
   }
  }

  // Generate object files
  const rootObjs=[],buildItems=[],modelRels=[],msObjs=[],plateInsts=[],asmItems=[];
  let nextObjId=1;
  for(let ci=0;ci<colInfos.length;ci++){
   const info=colInfos[ci],pl=placements[ci];
   const parentId=nextObjId++;
   const filePath=`3D/Objects/object_${parentId}.model`;
   const relPath=`/${filePath}`;
   modelRels.push(` <Relationship Target="${relPath}" Id="rel-${ci+1}" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>`);

   const partXmls=[],compXmls=[],msParts=[];
   let partId=1,objFaces=0,firstExt=1;
   for(const ob of info.col.objects){
    for(const pt of ob.parts){
     const ext=hexToSlot.get(pt.mat.hex)||1;
     if(partId===1)firstExt=ext;
     const pid=partId++,pu=uuid();
     const tris=pt.tris,verts=pt.verts,nf=tris.length/3;
     objFaces+=nf;
     // Compact vertices used by this part (handles multi-material split without unused verts)
     const used=new Int32Array(verts.length/3).fill(-1);
     const vLines=[],tLines=[];
     let nv=0;
     for(let i=0;i<tris.length;i++){
      const vi=tris[i];
      if(used[vi]<0){
       used[vi]=nv++;
       const x=(verts[vi*3]-info.cx).toFixed(4);
       const y=(verts[vi*3+1]-info.cy).toFixed(4);
       const z0=(verts[vi*3+2]-info.min[2]).toFixed(4);
       vLines.push(`     <vertex x="${x}" y="${y}" z="${z0}"/>`);
      }
     }
     for(let i=0;i<tris.length;i+=3){
      tLines.push(`     <triangle v1="${used[tris[i]]}" v2="${used[tris[i+1]]}" v3="${used[tris[i+2]]}"/>`);
     }
     partXmls.push(
      `  <object id="${pid}" p:UUID="${pu}" type="model">\n   <mesh>\n    <vertices>\n${vLines.join('\n')}\n    </vertices>\n    <triangles>\n${tLines.join('\n')}\n    </triangles>\n   </mesh>\n  </object>`
     );
     compXmls.push(`    <component p:path="${relPath}" objectid="${pid}" p:UUID="${uuid()}" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>`);
     msParts.push(
      `    <part id="${pid}" subtype="normal_part" uuid="${pu}">\n`+
      `      <metadata key="name" value="${xmlEsc(pt.name)}"/>\n`+
      `      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>\n`+
      `      <metadata key="extruder" value="${ext}"/>\n`+
      `      <mesh_stat face_count="${nf}" edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" backwards_edges="0"/>\n`+
      `    </part>`
     );
    }
   }
   const objFileXml=
    `<?xml version="1.0" encoding="UTF-8"?>\n`+
    `<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">\n`+
    ` <metadata name="BambuStudio:3mfVersion">1</metadata>\n`+
    ` <resources>\n${partXmls.join('\n')}\n </resources>\n</model>\n`;
   z.file(filePath,objFileXml);

   const ou=uuid();
   rootObjs.push(`  <object id="${parentId}" p:UUID="${ou}" type="model">\n   <components>\n${compXmls.join('\n')}\n   </components>\n  </object>`);
   const tfStr=`1 0 0 0 1 0 0 0 1 ${pl.tx.toFixed(4)} ${pl.ty.toFixed(4)} ${pl.tz.toFixed(4)}`;
   buildItems.push(`  <item objectid="${parentId}" p:UUID="${uuid()}" transform="${tfStr}" printable="1"/>`);
   msObjs.push(
    `  <object id="${parentId}">\n`+
    `    <metadata key="name" value="${xmlEsc(info.col.name)}"/>\n`+
    `    <metadata key="extruder" value="${firstExt}"/>\n`+
    `    <metadata face_count="${objFaces}"/>\n`+
    `${msParts.join('\n')}\n`+
    `  </object>`
   );
   plateInsts.push(
    `    <model_instance>\n`+
    `      <metadata key="object_id" value="${parentId}"/>\n`+
    `      <metadata key="instance_id" value="0"/>\n`+
    `      <metadata key="identify_id" value="${100+ci}"/>\n`+
    `    </model_instance>`
   );
   asmItems.push(`   <assemble_item object_id="${parentId}" instance_id="0" transform="${tfStr}" offset="0 0 0"/>`);
   if(onProg)onProg(.15+.45*(ci+1)/colInfos.length);
   await tick();
  }

  const now=new Date().toISOString().slice(0,10);
  const mainModel=
   `<?xml version="1.0" encoding="UTF-8"?>\n`+
   `<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">\n`+
   ` <metadata name="Application">BambuStudio-02.09.02.65</metadata>\n`+
   ` <metadata name="BambuStudio:3mfVersion">1</metadata>\n`+
   ` <metadata name="CreationDate">${now}</metadata>\n`+
   ` <metadata name="ModificationDate">${now}</metadata>\n`+
   ` <metadata name="Title">${xmlEsc(baseName)}</metadata>\n`+
   ` <resources>\n${rootObjs.join('\n')}\n </resources>\n`+
   ` <build>\n${buildItems.join('\n')}\n </build>\n</model>\n`;

  const modelSettings=
   `<?xml version="1.0" encoding="UTF-8"?>\n<config>\n${msObjs.join('\n')}\n`+
   `  <plate>\n`+
   `    <metadata key="plater_id" value="1"/>\n`+
   `    <metadata key="plater_name" value=""/>\n`+
   `    <metadata key="locked" value="false"/>\n`+
   `    <metadata key="filament_map_mode" value="Auto For Match"/>\n`+
   `    <metadata key="filament_maps" value="${plan.slots.map(()=>'1').join(' ')}"/>\n`+
   `    <metadata key="filament_volume_maps" value="${plan.slots.map(()=>'0').join(' ')}"/>\n`+
   `${plateInsts.join('\n')}\n`+
   `  </plate>\n`+
   `  <assemble>\n${asmItems.join('\n')}\n  </assemble>\n</config>\n`;

  z.file('[Content_Types].xml',
   `<?xml version="1.0" encoding="UTF-8"?>\n`+
   `<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n`+
   ` <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n`+
   ` <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n`+
   ` <Default Extension="png" ContentType="image/png"/>\n`+
   ` <Default Extension="gcode" ContentType="text/x.gcode"/>\n`+
   `</Types>\n`);
  z.file('_rels/.rels',
   `<?xml version="1.0" encoding="UTF-8"?>\n`+
   `<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n`+
   ` <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n`+
   `</Relationships>\n`);
  z.file('3D/_rels/3dmodel.model.rels',
   `<?xml version="1.0" encoding="UTF-8"?>\n`+
   `<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n`+
   `${modelRels.join('\n')}\n`+
   `</Relationships>\n`);
  z.file('3D/3dmodel.model',mainModel);
  z.file('Metadata/model_settings.config',modelSettings);
  z.file('Metadata/project_settings.config',buildProjectSettings(plan.slots));
  z.file('Metadata/slice_info.config','<?xml version="1.0" encoding="UTF-8"?>\n<config></config>\n');

  return z.generateAsync(
   {type:'blob',compression:'DEFLATE',compressionOptions:{level:6},mimeType:'application/vnd.ms-package.3dmanufacturing-3dmodel+xml'},
   m=>{if(onProg)onProg(.6+.4*m.percent/100)}
  );
 }

 // Dialog state
 let curState=null;

 function renderDialog(){
  const st=curState;if(!st)return;
  const b=calcBounds(st.parsed.collections);
  const mats=collectMaterials(st.parsed.collections);
  const plan=mats.length?ColorMatch.planPalette(mats,st.phys,{autoSpot:st.autoSpot,maxNozzles:7}):{slots:[],matches:[],spotsAdded:[]};
  st.plan=plan;

  $('#cvtSub').textContent=`${st.file.name}（Blender ${st.parsed.version}）· 目標機型：Bambu Lab P3C（7 噴頭 · 0.08mm）`;
  $('#cvtStat').textContent=b.objs?`已選 ${b.objs} 個物件、${b.tris.toLocaleString()} 個三角形 · 尺寸 ${b.size.map(v=>v.toFixed(1)).join(' × ')} mm`:'請至少勾選一個集合';
  $('#cvtGo').disabled=!b.objs;

  // Collections list
  $('#cvtCols').innerHTML=st.parsed.collections.map((c,i)=>{
   const badges=[];
   if(c.hidden)badges.push('已隱藏');
   if(c.studioLike)badges.push('場景/地板');
   return `<label class="cvt-col"><input type="checkbox" data-ci="${i}" ${c.checked?'checked':''}><span><b>${esc(c.name)}</b> <small>${c.objects.length} 物件 · ${c.triCount.toLocaleString()} 三角形${badges.length?' · '+badges.join('、'):''}</small></span></label>`;
  }).join('');

  // Physical filaments
  $('#cvtPhys').innerHTML=st.phys.map((p,i)=>
   `<div class="cvt-ph"><input type="color" data-pi="${i}" value="${p.hex.toLowerCase()}" aria-label="${esc(p.nm)}"><div><b>${esc(p.nm)}</b><small>${esc(p.code)} · ${p.hex}</small></div></div>`
  ).join('')+plan.spotsAdded.map(sp=>
   `<div class="cvt-ph spot"><span class="dot" style="background:${sp.hex};width:26px;height:26px;margin:0"></span><div><b>${esc(sp.nm)}</b><small>建議專色 · ${sp.hex}</small></div></div>`
  ).join('');

  // Material matching table
  const slotLabel=idx=>{const s=plan.slots[idx];return s?(s.nm||hname(s.hex)):`#${idx+1}`};
  $('#cvtMats').innerHTML=plan.matches.length?plan.matches.map(m=>{
   const de=m.dE.toFixed(1),cls=m.dE<3?'ok':m.dE<6?'mid':'hi';
   const formula=m.mixed
    ?m.comps.map((c,j)=>`<span class="dot" style="background:${plan.slots[c].hex};width:11px;height:11px;margin-right:3px"></span>${esc(slotLabel(c))} ${Math.round(m.ratios[j]*100)}%`).join(' + ')
    :`直接用 ${esc(slotLabel(m.comps[0]))}`;
   return `<tr><td>${esc(m.matName)}</td><td><span class="dot" style="background:${m.targetHex}"></span><span class="mono">${m.targetHex}</span></td><td><span class="dot" style="background:${m.hex}"></span><span class="mono">${m.hex}</span></td><td><span class="de-b ${cls}">ΔE ${de}</span></td><td>${formula}</td></tr>`;
  }).join(''):'<tr><td colspan="5" style="color:var(--mut)">沒有選取任何材質</td></tr>';

  // Warnings
  const wBox=$('#cvtWarn');
  if(st.parsed.warnings.length){wBox.hidden=false;wBox.innerHTML=st.parsed.warnings.map(w=>`<p class="warn">${esc(w)}</p>`).join('')}
  else{wBox.hidden=true;wBox.innerHTML=''}
 }

 function wireDialog(){
  const dlg=$('#cvt');
  if(dlg.dataset.wired)return;
  dlg.dataset.wired='1';
  $('#cvtCols').addEventListener('change',e=>{
   const i=e.target.dataset.ci;if(i===undefined||!curState)return;
   curState.parsed.collections[+i].checked=e.target.checked;
   renderDialog();
  });
  $('#cvtPhys').addEventListener('input',e=>{
   const i=e.target.dataset.pi;if(i===undefined||!curState)return;
   curState.phys[+i].hex=e.target.value.toUpperCase();
   savePhys(curState.phys);
   renderDialog();
  });
  $('#cvtSpot').addEventListener('change',e=>{
   if(!curState)return;
   curState.autoSpot=e.target.value==='auto';
   renderDialog();
  });
  $('#cvtResetPhys').onclick=()=>{
   if(!curState)return;
   curState.phys=CMYKW_P3C.map(d=>({...d}));
   savePhys(curState.phys);
   renderDialog();
  };
  $('#cvtNo').onclick=()=>{dlg.close();curState=null};
  $('#cvtGo').onclick=async()=>{
   const st=curState;if(!st||!st.plan||!st.plan.slots.length)return;
   dlg.close();curState=null;
   busy('正在轉換成 P3C 3mf…',.08);
   try{
    const base=st.file.name.replace(/\.blend$/i,'');
    const blob=await build3mf(st.parsed,st.plan,base,p=>busy('正在轉換成 P3C 3mf…',p));
    const mfFile=new File([blob],base+'.3mf',{type:'application/vnd.ms-package.3dmanufacturing-3dmodel+xml'});
    busy(false);
    await load(mfFile,{convertedFrom:st.file.name,convertedBlob:blob,convertedBase:base});
   }catch(err){
    busy(false);
    toast('轉換失敗：'+(err.message||err));
   }
  };
 }

 async function convertBlend(file){
  if(!window.JSZip)return toast('讀檔工具還沒載入，請確認有網路後重新整理');
  wireDialog();
  busy('正在解析 .blend 檔案…',.1);
  try{
   const ab=await file.arrayBuffer();
   busy('正在讀取網格與材質…',.45);
   await tick();
   const parsed=await parseBlend(ab);
   busy(false);
   curState={file,parsed,phys:loadPhys(),autoSpot:$('#cvtSpot').value==='auto',plan:null};
   renderDialog();
   $('#cvt').showModal();
  }catch(err){
   busy(false);
   toast('無法讀取 .blend：'+(err.message||err));
  }
 }

 return {convertBlend,build3mf,collectMaterials,calcBounds,buildProjectSettings};
})();
