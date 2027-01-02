/* .blend 轉換對話框與 Bambu Lab P3C 3MF 產生器。需要 JSZip、color.js、colormatch.js、blend.js、tpl_p3c.js、app.js。 */
const Blend2MF=(()=>{
 const CMYKW_KEY=KEY+'cmywk.p3c';  /* 順序 C M Y W K */
 const xmlEsc=s=>String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
 const uuid=()=>{
  const h=n=>Math.floor(Math.random()*0x100000000).toString(16).padStart(8,'0');
  const a=h(),b=h(),c=h(),d=h();
  return `${a}-${b.slice(0,4)}-4${b.slice(5,8)}-${((parseInt(c[0],16)&3)|8).toString(16)}${c.slice(1,4)}-${c.slice(4,8)}${d}`;
 };

 function loadPhys(){
  try{
   let s=JSON.parse(localStorage.getItem(CMYKW_KEY)||'null');
   if(!s){s=JSON.parse(localStorage.getItem(KEY+'cmykw.p3c')||'null');if(Array.isArray(s)&&s.length===5)s=[s[0],s[1],s[2],s[4],s[3]]}  /* 舊設定的順序是 C M Y K W */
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
     (p.mats||[p.mat]).forEach((m,k)=>{  /* mats：一個零件好幾個顏色 (GLB / OBJ) */
      const hex=m.hex,tc=p.mats?p.counts[k]:p.tris.length/3;
      let e=byHex.get(hex);
      if(!e){e={hex,name:m.name,triCount:0,names:new Set()};byHex.set(hex,e)}
      e.triCount+=tc;e.names.add(m.name);
     });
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

 /* Bambu PLA Lite @BBL P3C 跟 Palette 範本不同的線材參數 (Bambu Studio 2.09.02.65 存的值，從使用者的專案檔取) */
 const LITE_P3C={"additional_cooling_fan_speed":["55"],"filament_cost":["18.99"],"filament_density":["1.4"],"filament_flow_ratio":["1","1"],"filament_max_volumetric_speed":["20","30"],"filament_retraction_length":["0.6","0.6"],"filament_scarf_height":["5%"],"impact_strength_z":["6.6"],"min_temperature_when_ec":["80"],"nozzle_temperature_range_high":["240"],"optional_cooling_fan_speed":["55"],"slow_down_layer_time":["6"]};
 /* 列印選項 (轉成混色、匯出共用)。只有勾的才改，不勾就保持原本的值：
    support：開支撐；supSlot (1 起算) = 支撐面用的線材 (透明的支撐槽)。saving：換料清洗量用「省料」。
    跟系統預設不同的列印設定要記在 different_settings_to_system[0]，Bambu 才會顯示成「已修改」 */
 /* Bambu PETG Basic @BBL P3C 跟 PLA 範本不同的線材參數 (取自 Bambu Studio 內建的線材設定)。支撐槽用 (白色)：PLA 模型的支撐面用 PETG，兩種材料黏不牢，比較好拆 */
 const PETG_P3C={"additional_cooling_fan_speed":["10"],"close_additional_fan_first_x_layers":["3"],"close_fan_the_first_x_layers":["3"],"close_optional_fan_first_x_layers":["3"],"cool_plate_temp":["0"],"cool_plate_temp_initial_layer":["0"],"effect_plate_temp":["70"],"effect_plate_temp_initial_layer":["70"],"eng_plate_temp":["70"],"eng_plate_temp_initial_layer":["70"],"fan_cooling_layer_time":["30"],"fan_max_speed":["60"],"fan_min_speed":["20"],"filament_adhesiveness_category":["300"],"filament_change_length":["5"],"filament_density":["1.25"],"filament_dev_ams_drying_heat_distortion_temperature":["75","75","70","70"],"filament_dev_ams_drying_temperature":["65","65","55","55","65","65","65","65"],"filament_dev_chamber_drying_bed_temperature":["80"],"filament_dev_drying_cooling_temperature":["55"],"filament_dev_drying_softening_temperature":["60","60","75","75"],"filament_flow_ratio":["0.95","0.95"],"filament_long_retractions_when_cut":["0","0"],"filament_max_volumetric_speed":["18","21"],"filament_metal_stickiness":["High"],"filament_pre_cooling_temperature":["230","230"],"filament_retraction_distances_when_cut":["10","10"],"filament_type":["PETG"],"filament_wipe_distance":["2","2"],"fins_extrude_safe_temp":["71"],"hot_plate_temp":["70"],"hot_plate_temp_initial_layer":["70"],"impact_strength_z":["13.6"],"min_temperature_when_ec":["80"],"nozzle_temperature":["255","255"],"nozzle_temperature_initial_layer":["245","245"],"nozzle_temperature_range_high":["270"],"nozzle_temperature_range_low":["230"],"optional_cooling_fan_speed":["10"],"overhang_fan_speed":["90"],"overhang_fan_threshold":["10%"],"slow_down_layer_time":["12"],"slow_down_min_speed":["10","10"],"supertack_plate_temp":["60"],"supertack_plate_temp_initial_layer":["60"],"temperature_vitrification":["55"],"textured_plate_temp":["70"],"textured_plate_temp_initial_layer":["70"]};
 /* 線材型號 → 設定名稱、線材代碼、跟範本不同的參數。palette = 範本本身 */
 const FILS={basic:{id:'Bambu PLA Basic @BBL P3C',code:'GFA00',p:{}},lite:{id:'Bambu PLA Lite @BBL P3C',code:'GFA18',p:LITE_P3C},petg:{id:'Bambu PETG Basic @BBL P3C',code:'GFG00',p:PETG_P3C}};
 function applyPrintOpts(cfg,o){if(!o)return cfg;const dif=Array.isArray(cfg.different_settings_to_system)?cfg.different_settings_to_system:null;
  let keys=dif&&typeof dif[0]==='string'?dif[0].split(';').filter(Boolean):[];const mark=k=>{if(!keys.includes(k))keys.push(k)};
  if(o.support){cfg.enable_support='1';mark('enable_support');if(o.stype){const t=/^normal/.test(cfg.support_type||'')?'normal':'tree';cfg.support_type=`${t}(${o.stype==='manual'?'manual':'auto'})`;mark('support_type')}if(o.supSlot){cfg.support_interface_filament=String(o.supSlot);mark('support_interface_filament');
   /* 支撐面用另一種材料 (PETG) 時，介面跟模型之間不留縫、介面密實 (照使用者 Axolotl_CMYK 的設定)：兩種材料本來就黏不牢，留縫反而表面粗 */
   Object.assign(cfg,{support_top_z_distance:'0',support_interface_spacing:'0',support_interface_pattern:'rectilinear_interlaced',independent_support_layer_height:'0'});['support_top_z_distance','support_interface_spacing','support_interface_pattern','independent_support_layer_height'].forEach(mark)}}
  if(o.saving)cfg.prime_volume_mode='Saving';
  if(dif&&dif.length)dif[0]=keys.join(';');return cfg}
 function buildProjectSettings(slots,printOpts,towers){
  const cfg=clone(TPL_P3C.cfg),n=slots.length;
  for(const [k,mult] of Object.entries(TPL_P3C.per)){
   if(k==='filament_self_index'){
    const arr=[];
    for(let i=0;i<n;i++)for(let m=0;m<mult;m++)arr.push(String(i+1));
    cfg[k]=arr;
   }else{
    const unit=cfg[k],arr=[];
    for(let i=0;i<n;i++){const o=slots[i]&&FILS[slots[i].fil]&&FILS[slots[i].fil].p[k];for(let m=0;m<mult;m++)arr.push(o?o[m]:unit[m])}  /* PLA Lite、PETG Basic 的槽位用自己的參數 */
    cfg[k]=arr;
   }
  }
  for(const k of TPL_P3C.sq){
   const arr=[];
   for(let i=0;i<n;i++)for(let j=0;j<n;j++)arr.push(i===j?'0':'280');
   cfg[k]=arr;
  }
  cfg.different_settings_to_system=Array(n+2).fill('');
  cfg.filament_colour=slots.map(s=>s.hex+(s.alpha||''));  /* 有透明度就寫 8 碼 */
  cfg.filament_multi_colour=cfg.filament_colour.slice();
  /* 線材型號：Bambu PLA Basic (CMYW 舊組合、自訂) 或範本的 Bambu PLA Palette (CMYWK 新組合)。Bambu 依型號決定混色預測方式 */
  if(Array.isArray(cfg.filament_settings_id)&&cfg.filament_settings_id.length===n)cfg.filament_settings_id=slots.map((s,i)=>FILS[s.fil]?FILS[s.fil].id:cfg.filament_settings_id[i]);
  if(Array.isArray(cfg.filament_ids)&&cfg.filament_ids.length===n)cfg.filament_ids=slots.map((s,i)=>FILS[s.fil]?FILS[s.fil].code:cfg.filament_ids[i]);
  cfg.filament_is_mixed=slots.map(s=>s.mixed?'1':'0');
  cfg.filament_mixed_components=slots.map(s=>s.mixed?s.comps.map(c=>c+1).join(','):'');
  cfg.filament_mixed_sublayer_ratios=slots.map(s=>s.mixed?s.ratios.map(v=>v.toFixed(4)).join(','):'');
  cfg.filament_volume_map=slots.map(()=>'0');
  cfg.filament_map=slots.map(()=>'1');
  cfg.filament_nozzle_map=slots.map(()=>'0');
  if(towers){cfg.wipe_tower_x=towers.map(t=>String(+t[0].toFixed(3)));cfg.wipe_tower_y=towers.map(t=>String(+t[1].toFixed(3)))}  /* 每一盤一個 */
  applyPrintOpts(cfg,printOpts);
  return JSON.stringify(cfg,null,4)+'\n';
 }

 /* 把零件排進 256×256 的列印板。照順序試：
    1. 原本就在板子上 (atBed = 座標是列印板座標，從 3mf 來的)：位置完全不動，換料塔也沿用原檔的 (tower)
    2. 相對位置放得下：整組移到板子中間
    3. 一排一排排，排滿就開下一盤；每一盤左下角留給換料塔
    以前第 3 種是不管板子大小排成一長排，零件會超出列印板 */
 const BED=256,TW=62;  /* Bambu Studio 內建的 P3C：256×256×260，沒有禁印區 */
 function layout(infos,all,tower){
  const rects=[],hit=(x,y)=>rects.some(r=>x<r[2]+3&&x+TW>r[0]-3&&y<r[3]+3&&y+TW>r[1]-3);
  const freeTower=()=>{for(const [x,y] of [[26,165],[15,15],[180,15],[180,180],[15,180]])if(!hit(x,y))return [x,y];
   for(let y=8;y<=BED-TW-8;y+=8)for(let x=8;x<=BED-TW-8;x+=8)if(!hit(x,y))return [x,y];return [26,165]};  /* 沒空位：放預設位置，Bambu Studio 會提醒 */
  const one=ps=>{infos.forEach((c,i)=>rects.push([ps[i].tx-c.w/2,ps[i].ty-c.d/2,ps[i].tx+c.w/2,ps[i].ty+c.d/2]));return {placements:ps,plates:1,towers:[freeTower()]}};
  const E=.01,onBed=all.min[0]>=-E&&all.min[1]>=-E&&all.max[0]<=BED+E&&all.max[1]<=BED+E;
  if(onBed&&infos.every(c=>c.col.atBed)){const r=one(infos.map(c=>({tx:c.cx,ty:c.cy,tz:0,plate:0})));if(tower)r.towers=[tower];return r}
  if(infos.length===1||(all.size[0]<=BED-2&&all.size[1]<=BED-2)){const gx=(all.min[0]+all.max[0])/2,gy=(all.min[1]+all.max[1])/2;
   return one(infos.map(c=>({tx:BED/2+(c.cx-gx),ty:BED/2+(c.cy-gy),tz:0,plate:0})))}
  const M=6,G=8,ps=Array(infos.length);let plate=0,x,y,rowD;const start=()=>{x=M+TW+G;y=M;rowD=TW};start();
  for(const i of infos.map((_,i)=>i).sort((p,q)=>infos[q].d-infos[p].d||p-q)){const c=infos[i];let fresh=x===M+TW+G&&y===M;
   if(x+c.w>BED-M&&!(x===M)){x=M;y+=rowD+G;rowD=0}  /* 這一排放不下：換下一排 */
   if(y+c.d>BED-M&&!fresh){plate++;start();fresh=true;if(x+c.w>BED-M){x=M;y+=rowD+G;rowD=0}}  /* 這一盤放不下：換下一盤 */
   if(y+c.d>BED-M||x+c.w>BED-M){const far=v=>v<=BED-2*M?BED-M-v/2:BED/2;ps[i]={tx:far(c.w),ty:far(c.d),tz:0,plate};plate++;start();continue}  /* 很大的零件：自己一盤，靠右上角讓開換料塔；比板子還大就放中間 */
   ps[i]={tx:x+c.w/2,ty:y+c.d/2,tz:0,plate};x+=c.w+G;rowD=Math.max(rowD,c.d)}
  const plates=Math.max(...ps.map(p=>p.plate))+1,q=Math.sqrt(plates),r=Math.round(q),cols=q>r?r+1:r,step=BED*1.2;  /* 跟 Bambu Studio 排多盤的格子一樣 */
  for(const p of ps){p.tx+=(p.plate%cols)*step;p.ty-=Math.floor(p.plate/cols)*step}
  return {placements:ps,plates,towers:Array.from({length:plates},()=>[M+3,M+3])}}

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

  // 擺放: 每個零件在哪一盤、哪裡 (tx, ty = 零件中心)，和每一盤換料塔的位置
  const {placements,plates,towers}=layout(colInfos,calcBounds(parsed.collections),plan.tower);

  // Generate object files
  const rootObjs=[],buildItems=[],modelRels=[],msObjs=[],plateInsts=Array.from({length:plates},()=>[]),asmItems=[];
  let nextObjId=1;
  for(let ci=0;ci<colInfos.length;ci++){
   const info=colInfos[ci],pl=placements[ci];
   const filePath=`3D/Objects/object_${ci+1}.model`;
   const relPath=`/${filePath}`;
   modelRels.push(` <Relationship Target="${relPath}" Id="rel-${ci+1}" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>`);

   const partXmls=[],compXmls=[],msParts=[];
   let first=true,objFaces=0,firstExt=1;
   for(const ob of info.col.objects){
    for(const pt of ob.parts){
     const ext=pt.ext||hexToSlot.get(pt.mat.hex)||1,cs=pt.ci&&pt.mats.map(m=>(hexToSlot.get(m.hex)||1)-1),ts=cs?Int16Array.from(pt.ci,k=>cs[k]):pt.slots,sp=pt.sup;  /* sp：每個三角形的支撐標記 (1 強制、2 禁止) */  /* ts：每個三角形的槽位 (0 起算)，跟 part 不同的寫 paint_color */
     if(first){firstExt=ext;first=false}
     const pid=nextObjId++,pu=uuid();  /* 編號整個檔案不能重複：每個零件檔都從 1 編的話，兩個以上的零件 Bambu Studio 會讀錯、說超出列印板 */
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
      const s=ts?ts[i/3]:-1,pc=s>=0&&s+1!==ext?` paint_color="${PaintCore.code(s)}"`:'',sv=sp?sp[i/3]:0,ps=sv===1?' paint_supports="4"':sv===2?' paint_supports="8"':'';
      tLines.push(`     <triangle v1="${used[tris[i]]}" v2="${used[tris[i+1]]}" v3="${used[tris[i+2]]}"${pc}${ps}/>`);
      if(ts&&i%300000===0){if(onProg)onProg(.15+.45*(ci+i/tris.length)/colInfos.length);await tick()}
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

   const parentId=nextObjId++,ou=uuid();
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
   plateInsts[pl.plate].push(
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
   plateInsts.map((L,k)=>
   `  <plate>\n`+
   `    <metadata key="plater_id" value="${k+1}"/>\n`+
   `    <metadata key="plater_name" value=""/>\n`+
   `    <metadata key="locked" value="false"/>\n`+
   `    <metadata key="filament_map_mode" value="Auto For Match"/>\n`+
   `    <metadata key="filament_maps" value="${plan.slots.map(()=>'1').join(' ')}"/>\n`+
   `    <metadata key="filament_volume_maps" value="${plan.slots.map(()=>'0').join(' ')}"/>\n`+
   `${L.join('\n')}\n`+
   `  </plate>\n`).join('')+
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
  z.file('Metadata/project_settings.config',buildProjectSettings(plan.slots,plan.printOpts,towers));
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
  const mesh=!!st.raw;
  if(mesh)st.parsed=MeshIn.build(st.raw,st.opt);
  $('#cvtT').textContent=mesh?`轉換 .${st.parsed.version.toLowerCase()} 成 3mf`:'轉換 .blend 成 3mf';
  $('#cvtLead').textContent=(mesh?'.'+st.parsed.version.toLowerCase():'.blend')+' 會先在瀏覽器裡轉成 Bambu Lab P3C 的 3mf 專案檔，再用混色調色盤開啟。所有編輯和匯出都是針對轉換後的 3mf，不會動到原檔。';
  $('#cvtH1').textContent=mesh?'1. 大小、方向和顏色數量':'1. 要轉換的集合';
  $('#cvtMesh').hidden=!mesh;$('#cvtCols').hidden=mesh;
  if(mesh){const h=$('#cvtHt');if(h!==MX.root.activeElement)h.value=st.opt.height;$('#cvtUp').value=st.opt.up;$('#cvtN').value=st.opt.colors;$('#cvtNL').hidden=st.raw.distinct<=4}
  const b=calcBounds(st.parsed.collections);
  const mats=collectMaterials(st.parsed.collections);
  const plan=mats.length?ColorMatch.planPalette(mats,st.phys,{autoSpot:st.autoSpot,maxNozzles:7}):{slots:[],matches:[],spotsAdded:[]};
  st.plan=plan;

  $('#cvtSub').textContent=`${st.file.name}（${st.raw?st.parsed.version:'Blender '+st.parsed.version}）· 目標機型：Bambu Lab P3C（7 噴頭 · 0.08mm）`;
  $('#cvtStat').textContent=b.objs?`${mesh?'':`已選 ${b.objs} 個物件、`}${b.tris.toLocaleString()} 個三角形 · 尺寸 ${b.size.map(v=>v.toFixed(1)).join(' × ')} mm`:'請至少勾選一個集合';
  $('#cvtGo').disabled=$('#cvtGoB').disabled=!b.objs;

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
  /* GLB / OBJ 的大小、方向、顏色數量 */
  $('#cvtHt').addEventListener('change',e=>{
   if(!curState||!curState.raw)return;const v=+e.target.value;
   if(v>=1&&v<=2000)curState.opt.height=v;else toast('高度請填 1～2000 mm');
   e.target.value=curState.opt.height;renderDialog();
  });
  $('#cvtUp').addEventListener('change',e=>{
   if(!curState||!curState.raw)return;const o=curState.opt,k=o.height/MeshIn.defHeight(curState.raw,o.up);  /* 換方向時模型大小不變，只有高度的數字換 */
   o.up=e.target.value;o.height=Math.round(MeshIn.defHeight(curState.raw,o.up)*k*10)/10;renderDialog();
  });
  $('#cvtN').addEventListener('change',e=>{if(curState&&curState.raw){curState.opt.colors=+e.target.value;renderDialog()}});
  $('#cvtResetPhys').onclick=()=>{
   if(!curState)return;
   curState.phys=CMYKW_P3C.map(d=>({...d}));
   savePhys(curState.phys);
   renderDialog();
  };
  const cancel=()=>{const st=curState;if(st&&!st.going){curState=null;st.done()}};
  $('#cvtNo').onclick=()=>{dlg.close();cancel()};
  dlg.addEventListener('close',cancel);  /* 取消或 Esc */
  $('#cvtGoB').onclick=()=>{if(curState){curState.toBambu=true;$('#cvtGo').onclick()}};
  $('#cvtGo').onclick=async()=>{
   const st=curState;if(!st||!st.plan||!st.plan.slots.length)return;
   st.going=true;dlg.close();curState=null;const toBambu=st.toBambu;
   busy('正在轉換成 P3C 3mf…',.08);
   try{
    const base=st.file.name.replace(/\.(blend|glb|obj)$/i,'');
    const blob=await build3mf(st.parsed,st.plan,base,p=>busy('正在轉換成 P3C 3mf…',p));
    const mfFile=new File([blob],base+'.3mf',{type:'application/vnd.ms-package.3dmanufacturing-3dmodel+xml'});
    busy(false);
    await load(mfFile,{convertedFrom:st.file.name,convertedBlob:blob,convertedBase:base});
    if(toBambu)await MX.saveToBambu(blob,base);
   }catch(err){
    busy(false);
    toast('轉換失敗：'+(err.message||err));
   }finally{st.done()}
  };
 }

 /* .blend / .glb / .obj → 對話框。對話框關掉 (取消) 或轉換完才算結束 */
 async function convertBlend(file){
  const mesh=MeshIn.is(file),kind=mesh?'.'+file.name.split('.').pop().toLowerCase():'.blend';
  if(!window.JSZip)return toast('讀檔工具還沒載入，請確認有網路後重新整理');
  wireDialog();
  busy('正在解析 '+kind+' 檔案…',.1);
  try{
   let parsed=null,raw=null,opt=null;
   if(mesh){
    await tick();
    raw=await MeshIn.read(file,p=>busy('正在讀取網格與顏色…',p));
    opt={up:'y',height:MeshIn.defHeight(raw,'y'),colors:8};
   }else{
    const ab=await file.arrayBuffer();
    busy('正在讀取網格與材質…',.45);
    await tick();
    parsed=await parseBlend(ab);
   }
   busy(false);
   let done;const fin=new Promise(r=>done=r);
   curState={file,parsed,raw,opt,done,phys:loadPhys(),autoSpot:$('#cvtSpot').value==='auto',plan:null};
   renderDialog();
   $('#cvt').showModal();
   await fin;
  }catch(err){
   busy(false);
   curState=null;
   toast('無法讀取 '+kind+'：'+(/memory|allocation/i.test(err.message||'')?'檔案太大，記憶體不夠。請先簡化模型再試一次':err.message||err));
  }
 }

 return {convertBlend,build3mf,collectMaterials,calcBounds,buildProjectSettings,loadPhys,applyPrintOpts,LITE_P3C,PETG_P3C};
})();
