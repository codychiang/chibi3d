/* 瀏覽器內 .blend 解析器（讀取 SDNA、集合、物件、網格與材質）。不依賴其他檔案。 */
const parseBlend=(()=>{
 const td=new TextDecoder('utf-8');
 const str=(u8,o,max)=>{let e=o;const end=Math.min(u8.length,o+max);while(e<end&&u8[e]!==0)e++;return td.decode(u8.subarray(o,e))};
 const al4=x=>(x+3)&~3;
 const lin2srgb=x=>{x=Math.max(0,Math.min(1,x));return x<=.0031308?x*12.92:1.055*x**(1/2.4)-.055};
 const rgbHex=(r,g,b)=>'#'+[r,g,b].map(v=>Math.round(Math.min(255,Math.max(0,lin2srgb(v)*255))).toString(16).padStart(2,'0')).join('').toUpperCase();

 // 4x4 column-major matrix helpers
 const m4id=()=>new Float64Array([1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1]);
 function m4mul(A,B){
  const R=new Float64Array(16);
  for(let c=0;c<4;c++)for(let r=0;r<4;r++)
   R[c*4+r]=A[r]*B[c*4]+A[4+r]*B[c*4+1]+A[8+r]*B[c*4+2]+A[12+r]*B[c*4+3];
  return R;
 }
 function m4det3(M){
  return M[0]*(M[5]*M[10]-M[9]*M[6])-M[4]*(M[1]*M[10]-M[9]*M[2])+M[8]*(M[1]*M[6]-M[5]*M[2]);
 }
 function rotAxisMat(ax,ang){
  const x=ax[0],y=ax[1],z=ax[2],l=Math.hypot(x,y,z)||1,ux=x/l,uy=y/l,uz=z/l,c=Math.cos(ang),s=Math.sin(ang),t=1-c;
  return new Float64Array([
   t*ux*ux+c, t*ux*uy+s*uz, t*ux*uz-s*uy, 0,
   t*ux*uy-s*uz, t*uy*uy+c, t*uy*uz+s*ux, 0,
   t*ux*uz+s*uy, t*uy*uz-s*ux, t*uz*uz+c, 0,
   0,0,0,1]);
 }
 function quatMat(w,x,y,z){
  const l=Math.hypot(w,x,y,z)||1;w/=l;x/=l;y/=l;z/=l;
  return new Float64Array([
   1-2*(y*y+z*z), 2*(x*y+w*z), 2*(x*z-w*y), 0,
   2*(x*y-w*z), 1-2*(x*x+z*z), 2*(y*z+w*x), 0,
   2*(x*z+w*y), 2*(y*z-w*x), 1-2*(x*x+y*y), 0,
   0,0,0,1]);
 }
 function eulerMat(rx,ry,rz,mode){
  const cx=Math.cos(rx),sx=Math.sin(rx),cy=Math.cos(ry),sy=Math.sin(ry),cz=Math.cos(rz),sz=Math.sin(rz);
  const Rx=new Float64Array([1,0,0,0, 0,cx,sx,0, 0,-sx,cx,0, 0,0,0,1]);
  const Ry=new Float64Array([cy,0,-sy,0, 0,1,0,0, sy,0,cy,0, 0,0,0,1]);
  const Rz=new Float64Array([cz,sz,0,0, -sz,cz,0,0, 0,0,1,0, 0,0,0,1]);
  // Blender rotmode: 1=XYZ, 2=XZY, 3=YXZ, 4=YZX, 5=ZXY, 6=ZYX
  const ord={1:[Rz,Ry,Rx],2:[Ry,Rz,Rx],3:[Rz,Rx,Ry],4:[Rx,Rz,Ry],5:[Ry,Rx,Rz],6:[Rx,Ry,Rz]}[mode]||[Rz,Ry,Rx];
  return m4mul(m4mul(ord[0],ord[1]),ord[2]);
 }

 async function maybeDecompress(ab){
  const u8=new Uint8Array(ab);
  if(u8.length<12)throw new Error('檔案太小，不是有效的 .blend 檔案');
  if(u8[0]===0x28&&u8[1]===0xB5&&u8[2]===0x2F&&u8[3]===0xFD)
   throw new Error('這個 .blend 檔案使用了 Zstd 壓縮，瀏覽器無法直接解壓。請在 Blender 裡取消勾選 File › Save As › Compress 後重新存檔。');
  if(u8[0]===0x1F&&u8[1]===0x8B){
   if(typeof DecompressionStream==='undefined')throw new Error('這個瀏覽器不支援解壓 gzip 壓縮的 .blend 檔案');
   const ds=new Blob([ab]).stream().pipeThrough(new DecompressionStream('gzip'));
   return new Response(ds).arrayBuffer();
  }
  return ab;
 }

 async function parseBlend(rawAb){
  const ab=await maybeDecompress(rawAb);
  const u8=new Uint8Array(ab),dv=new DataView(ab);
  if(str(u8,0,7)!=='BLENDER')throw new Error('這不是有效的 .blend 檔案');

  let psz=8,le=true,ver='',off=12,large=false;
  if(u8[7]===45||u8[7]===95){ // '-' or '_' (Blender 2.x - 4.x)
   psz=u8[7]===45?8:4;
   le=u8[8]===118; // 'v'
   const v=str(u8,9,3);ver=`${parseInt(v[0],10)}.${parseInt(v.slice(1),10)}`;
   off=12;
  }else if(u8[7]>=48&&u8[7]<=57){ // Blender 5.0+ large header
   const hlen=parseInt(str(u8,7,2),10)||17;
   psz=u8[9]===45?8:4;
   le=u8[12]===118;
   const v=str(u8,13,4);ver=`${parseInt(v.slice(0,2),10)}.${parseInt(v.slice(2),10)}`;
   off=hlen;large=true;
  }else throw new Error('無法辨識的 .blend 檔頭格式');

  const rdPtr=p=>psz===8?dv.getBigUint64(p,le):BigInt(dv.getUint32(p,le));
  const blocks=[],byOld=new Map();
  let dnaBlock=null;
  while(off+16<=u8.length){
   const code=str(u8,off,4);
   let len,old,sdna,nr,pos;
   if(large){
    sdna=dv.getInt32(off+4,le);
    old=dv.getBigUint64(off+8,le);
    len=Number(dv.getBigInt64(off+16,le));
    nr=Number(dv.getBigInt64(off+24,le));
    pos=off+32;
   }else{
    len=dv.getInt32(off+4,le);
    old=rdPtr(off+8);
    sdna=dv.getInt32(off+8+psz,le);
    nr=dv.getInt32(off+12+psz,le);
    pos=off+16+psz;
   }
   if(len<0||pos+len>u8.length)break;
   const b={code,len,old,sdna,nr,pos};
   blocks.push(b);
   if(old!==0n)byOld.set(old,b);
   if(code==='DNA1')dnaBlock=b;
   off=pos+len;
   if(code==='ENDB')break;
  }
  if(!dnaBlock)throw new Error('找不到 SDNA 結構表（DNA1），檔案可能已損毀');

  // Parse SDNA
  let p=dnaBlock.pos;
  const base=p;  /* 對齊從 DNA1 區塊開頭算：Blender 5 的檔頭是 17 位元組，不能用整個檔案的位置 */
  if(str(u8,p,8)!=='SDNANAME')throw new Error('SDNA 格式無效');
  p+=8;
  const nNames=dv.getInt32(p,le);p+=4;
  const names=[];
  for(let i=0;i<nNames;i++){const s=str(u8,p,256);names.push(s);p+=s.length+1}
  p=base+al4(p-base)+4; // TYPE
  const nTypes=dv.getInt32(p,le);p+=4;
  const types=[];
  for(let i=0;i<nTypes;i++){const s=str(u8,p,256);types.push(s);p+=s.length+1}
  p=base+al4(p-base)+4; // TLEN
  const tlen=new Int16Array(nTypes);
  for(let i=0;i<nTypes;i++){tlen[i]=dv.getInt16(p,le);p+=2}
  p=base+al4(p-base)+4; // STRC
  const nStrc=dv.getInt32(p,le);p+=4;
  const structs=[],sidx=new Map(),tidx=new Map();
  types.forEach((t,i)=>tidx.set(t,i));
  for(let i=0;i<nStrc;i++){
   const ti=dv.getInt16(p,le),nf=dv.getInt16(p+2,le);p+=4;
   const fs=[];
   for(let j=0;j<nf;j++){fs.push([types[dv.getInt16(p,le)],names[dv.getInt16(p+2,le)]]);p+=4}
   sidx.set(types[ti],i);
   structs.push({name:types[ti],size:tlen[ti],fs});
  }

  const layCache=new Map();
  function lay(sn){
   let L=layCache.get(sn);if(L)return L;
   const st=structs[sidx.get(sn)];if(!st)return null;
   L=Object.create(null);let o=0;
   for(const [t,nm] of st.fs){
    let arr=1;
    const ms=nm.match(/\[(\d+)\]/g);
    if(ms)for(const m of ms)arr*=parseInt(m.slice(1,-1),10);
    const isPtr=nm[0]==='*'||nm.startsWith('(*');
    let base=nm.replace(/\[.*/,'');
    if(isPtr)base=base.replace(/^\*+/,'').replace(/^\(\*+/,'').replace(/\).*/,'');
    const sz=isPtr?psz:(tlen[tidx.get(t)]||0);
    L[base]={o,t,sz,arr,isPtr};
    o+=sz*arr;
   }
   layCache.set(sn,L);return L;
  }
  const hasF=(sn,f)=>{const L=lay(sn);return !!(L&&L[f])};
  const fld=(pos,sn,f)=>pos+lay(sn)[f].o;
  const rdI32=(pos,sn,f)=>dv.getInt32(fld(pos,sn,f),le);
  const rdI16=(pos,sn,f)=>dv.getInt16(fld(pos,sn,f),le);
  const rdU8=(pos,sn,f)=>u8[fld(pos,sn,f)];
  const rdF32=(pos,sn,f)=>dv.getFloat32(fld(pos,sn,f),le);
  const rdF32n=(pos,sn,f,n)=>{const o=fld(pos,sn,f),a=[];for(let i=0;i<n;i++)a.push(dv.getFloat32(o+i*4,le));return a};
  const rdP=(pos,sn,f)=>rdPtr(fld(pos,sn,f));
  const idName=pos=>str(u8,fld(pos,'ID','name'),66);
  const walkLB=firstPtr=>{
   const out=[],seen=new Set();let cur=firstPtr;
   while(cur&&!seen.has(cur)){seen.add(cur);const b=byOld.get(cur);if(!b)break;out.push(b);cur=rdPtr(b.pos)}
   return out;
  };

  const warnings=[];
  const warnSet=new Set();
  const addWarn=w=>{if(!warnSet.has(w)){warnSet.add(w);warnings.push(w)}};

  // Materials
  const matMap=new Map(); // old -> {name, hex}
  for(const b of blocks){
   if(b.code!=='MA')continue;
   const q=b.pos,name=idName(q).replace(/^MA/,'')||'Material';
   let rgb=[rdF32(q,'Material','r'),rdF32(q,'Material','g'),rdF32(q,'Material','b')];
   let gotNode=false;
   if(hasF('Material','use_nodes')&&rdU8(q,'Material','use_nodes')&&hasF('Material','nodetree')){
    const nt=byOld.get(rdP(q,'Material','nodetree'));
    if(nt){
     const nodes=walkLB(rdP(nt.pos,'bNodeTree','nodes'));
     // Prefer Principled BSDF, fallback to Diffuse/Emission
     const prio=['ShaderNodeBsdfPrincipled','ShaderNodeBsdfDiffuse','ShaderNodeEmission'];
     for(const want of prio){
      if(gotNode)break;
      for(const nb of nodes){
       const idn=str(u8,fld(nb.pos,'bNode','idname'),64);
       if(idn!==want)continue;
       for(const sb of walkLB(rdP(nb.pos,'bNode','inputs'))){
        const snm=str(u8,fld(sb.pos,'bNodeSocket','name'),64);
        if(snm!=='Base Color'&&snm!=='Color')continue;
        if(hasF('bNodeSocket','link')&&rdP(sb.pos,'bNodeSocket','link'))
         addWarn(`材質「${name}」的顏色有連接貼圖或節點，會改用預設底色`);
        const dvp=byOld.get(rdP(sb.pos,'bNodeSocket','default_value'));
        if(dvp&&dvp.len>=12){
         rgb=[dv.getFloat32(dvp.pos,le),dv.getFloat32(dvp.pos+4,le),dv.getFloat32(dvp.pos+8,le)];
         gotNode=true;
        }
        break;
       }
       if(gotNode)break;
      }
     }
    }
   }
   matMap.set(b.old,{name,hex:rgbHex(rgb[0],rgb[1],rgb[2])});
  }

  /* 指標只在同一個 ID (網格) 後面的 DATA 區塊裡才保證不重複：Blender 5 寫檔時會重複使用位址，兩個網格會拿到同一份資料 */
  let scope=new Map();
  const at=ptr=>scope.get(ptr)||byOld.get(ptr);
  // CustomData layers helper
  const cdLayerSize=structs[sidx.get('CustomDataLayer')]?.size||128;
  function cdLayers(cdPos){
   const lp=rdP(cdPos,'CustomData','layers'),tot=rdI32(cdPos,'CustomData','totlayer');
   if(!lp||tot<=0)return [];
   const lb=at(lp);if(!lb)return [];
   const out=[];
   for(let i=0;i<tot;i++){
    const q=lb.pos+i*cdLayerSize;
    out.push({
     type:rdI32(q,'CustomDataLayer','type'),
     name:str(u8,fld(q,'CustomDataLayer','name'),68),
     data:rdP(q,'CustomDataLayer','data')
    });
   }
   return out;
  }

  /* Blender 5：頂點位置、面的頂點、材質編號改存在 Mesh.attribute_storage。回傳 {pos, one}，one = 整個網格共用一個值；沒有就 null */
  function attr5(m,want){
   if(!hasF('Mesh','attribute_storage')||!hasF('AttributeStorage','dna_attributes'))return null;
   const s=fld(m,'Mesh','attribute_storage'),n=rdI32(s,'AttributeStorage','dna_attributes_num'),ab=at(rdP(s,'AttributeStorage','dna_attributes')),asz=tlen[tidx.get('Attribute')];
   if(!ab)return null;
   for(let i=0;i<n;i++){
    const q=ab.pos+i*asz,nb=at(rdP(q,'Attribute','name'));
    if(!nb||str(u8,nb.pos,Math.min(nb.len,256))!==want)continue;
    const db=at(rdP(q,'Attribute','data'));if(!db)return null;
    const one=rdU8(q,'Attribute','storage_type')===1,sn=one?'AttributeSingle':'AttributeArray',b=at(rdP(db.pos,sn,'data'));
    return b?{pos:b.pos,one:one||(hasF(sn,'is_single')&&!!rdU8(db.pos,sn,'is_single'))}:null;
   }
   return null;
  }

  // Parse Mesh block (cached by old ptr)
  const meshCache=new Map();
  let ngonWarned=false,keyWarned=false;
  function getMesh(meshPtr){
   if(meshCache.has(meshPtr))return meshCache.get(meshPtr);
   const mb=byOld.get(meshPtr);
   if(!mb||mb.code!=='ME')return null;
   scope=new Map();
   for(let k=blocks.indexOf(mb)+1;k<blocks.length&&blocks[k].code==='DATA';k++)scope.set(blocks[k].old,blocks[k]);
   const m=mb.pos;
   const tv=rdI32(m,'Mesh','totvert'),tp=rdI32(m,'Mesh','totpoly'),tl=rdI32(m,'Mesh','totloop');
   if(hasF('Mesh','key')&&rdP(m,'Mesh','key')&&!keyWarned){keyWarned=true;addWarn('部分網格含有 Shape Keys（形態鍵），轉換時只會使用基礎形狀')}
   if(tv<=0||tp<=0){meshCache.set(meshPtr,null);return null}

   // Mesh materials
   const tc=hasF('Mesh','totcol')?rdI16(m,'Mesh','totcol'):0;
   const mats=[];
   const mp=hasF('Mesh','mat')?at(rdP(m,'Mesh','mat')):null;
   if(mp&&tc>0){for(let i=0;i<tc;i++)mats.push(rdPtr(mp.pos+i*psz))}

   // Vertices
   let verts=null;
   const vlayers=hasF('Mesh','vdata')?cdLayers(fld(m,'Mesh','vdata')):[];
   const pos5=attr5(m,'position');
   const posLayer=vlayers.find(l=>l.name==='position'&&l.type===48);
   if((pos5&&!pos5.one)||(posLayer&&at(posLayer.data))){
    const b=pos5&&!pos5.one?pos5:at(posLayer.data);
    verts=new Float32Array(tv*3);
    for(let i=0;i<tv*3;i++)verts[i]=dv.getFloat32(b.pos+i*4,le);
   }else if(hasF('Mesh','mvert')&&rdP(m,'Mesh','mvert')){
    const b=at(rdP(m,'Mesh','mvert')),msz=structs[sidx.get('MVert')]?.size||20,coO=lay('MVert').co.o;
    if(b){
     verts=new Float32Array(tv*3);
     for(let i=0;i<tv;i++){const o=b.pos+i*msz+coO;verts[i*3]=dv.getFloat32(o,le);verts[i*3+1]=dv.getFloat32(o+4,le);verts[i*3+2]=dv.getFloat32(o+8,le)}
    }
   }
   if(!verts){meshCache.set(meshPtr,null);return null}

   // Loops & Polygons -> triangles + per-tri material slot index
   const triIdx=[],triMat=[];
   const llayers=hasF('Mesh','ldata')?cdLayers(fld(m,'Mesh','ldata')):[];
   const players=hasF('Mesh','pdata')?cdLayers(fld(m,'Mesh','pdata')):[];
   const cvLayer=llayers.find(l=>l.name==='.corner_vert'&&l.type===11);
   const poiPtr=hasF('Mesh','poly_offset_indices')?rdP(m,'Mesh','poly_offset_indices'):0n;
   const miLayer=players.find(l=>l.name==='material_index'&&l.type===11);
   const mi5=attr5(m,'material_index'),cv5=attr5(m,'.corner_vert'),cvB0=cv5&&!cv5.one?cv5:cvLayer&&at(cvLayer.data);
   const miBlock=mi5||(miLayer?at(miLayer.data):null),miStep=mi5&&mi5.one?0:4;

   if(cvB0&&poiPtr&&at(poiPtr)){
    // Blender 4.x、5.x format
    const cvB=cvB0,poiB=at(poiPtr);
    for(let i=0;i<tp;i++){
     const s=dv.getInt32(poiB.pos+i*4,le),e=dv.getInt32(poiB.pos+(i+1)*4,le),cnt=e-s;
     if(cnt<3)continue;
     if(cnt>4&&!ngonWarned){ngonWarned=true;addWarn('部分模型含有五邊形以上的多邊形，採用扇形三角化（凹多邊形可能有誤差）')}
     const mi=miBlock?dv.getInt32(miBlock.pos+i*miStep,le):0;
     const v0=dv.getInt32(cvB.pos+s*4,le);
     for(let k=1;k<cnt-1;k++){
      const v1=dv.getInt32(cvB.pos+(s+k)*4,le),v2=dv.getInt32(cvB.pos+(s+k+1)*4,le);
      if(v0<0||v1<0||v2<0||v0>=tv||v1>=tv||v2>=tv)continue;
      triIdx.push(v0,v1,v2);triMat.push(mi);
     }
    }
   }else if(hasF('Mesh','mpoly')&&rdP(m,'Mesh','mpoly')&&hasF('Mesh','mloop')&&rdP(m,'Mesh','mloop')){
    // Blender 3.x fallback
    const mpB=at(rdP(m,'Mesh','mpoly')),mlB=at(rdP(m,'Mesh','mloop'));
    const mpSz=structs[sidx.get('MPoly')]?.size||12,mlSz=structs[sidx.get('MLoop')]?.size||8;
    const lsO=lay('MPoly').loopstart.o,tlO=lay('MPoly').totloop.o,mnO=lay('MPoly').mat_nr?.o;
    const lvO=lay('MLoop').v.o;
    if(mpB&&mlB){
     for(let i=0;i<tp;i++){
      const o=mpB.pos+i*mpSz,s=dv.getInt32(o+lsO,le),cnt=dv.getInt32(o+tlO,le);
      if(cnt<3)continue;
      if(cnt>4&&!ngonWarned){ngonWarned=true;addWarn('部分模型含有五邊形以上的多邊形，採用扇形三角化（凹多邊形可能有誤差）')}
      const mi=miBlock?dv.getInt32(miBlock.pos+i*4,le):(mnO!==undefined?dv.getInt16(o+mnO,le):0);
      const v0=dv.getInt32(mlB.pos+s*mlSz+lvO,le);
      for(let k=1;k<cnt-1;k++){
       const v1=dv.getInt32(mlB.pos+(s+k)*mlSz+lvO,le),v2=dv.getInt32(mlB.pos+(s+k+1)*mlSz+lvO,le);
       if(v0<0||v1<0||v2<0||v0>=tv||v1>=tv||v2>=tv)continue;
       triIdx.push(v0,v1,v2);triMat.push(mi);
      }
     }
    }
   }
   const res={verts,triIdx:Uint32Array.from(triIdx),triMat:Int16Array.from(triMat),mats};
   meshCache.set(meshPtr,res);return res;
  }

  // World matrix for Object
  const worldCache=new Map();
  function worldMat(obPtr,depth=0){
   if(worldCache.has(obPtr))return worldCache.get(obPtr);
   const ob=byOld.get(obPtr);
   if(!ob||depth>16)return m4id();
   const q=ob.pos;
   const loc=rdF32n(q,'Object','loc',3),sz=rdF32n(q,'Object','size',3);
   const rm=hasF('Object','rotmode')?rdI16(q,'Object','rotmode'):1;
   let R;
   if(rm===0&&hasF('Object','quat')){const qt=rdF32n(q,'Object','quat',4);R=quatMat(qt[0],qt[1],qt[2],qt[3])}
   else if(rm===-1&&hasF('Object','rotAxis')){R=rotAxisMat(rdF32n(q,'Object','rotAxis',3),rdF32(q,'Object','rotAngle'))}
   else{const rt=rdF32n(q,'Object','rot',3);R=eulerMat(rt[0],rt[1],rt[2],rm)}
   const S=new Float64Array([sz[0],0,0,0, 0,sz[1],0,0, 0,0,sz[2],0, 0,0,0,1]);
   const T=m4mul(R,S);
   T[12]=loc[0];T[13]=loc[1];T[14]=loc[2];
   let W=T;
   const par=hasF('Object','parent')?rdP(q,'Object','parent'):0n;
   if(par&&byOld.get(par)){
    let pi=m4id();
    if(hasF('Object','parentinv')){
     const o=fld(q,'Object','parentinv');
     for(let i=0;i<16;i++)pi[i]=dv.getFloat32(o+i*4,le);
    }
    W=m4mul(m4mul(worldMat(par,depth+1),pi),T);
   }
   worldCache.set(obPtr,W);return W;
  }

  // Build parsed mesh objects
  const objMap=new Map(); // obPtr -> parsed object
  let modWarned=false;
  for(const b of blocks){
   if(b.code!=='OB')continue;
   const q=b.pos;
   if(rdI16(q,'Object','type')!==1)continue; // OB_MESH = 1
   const dataPtr=rdP(q,'Object','data');
   const mesh=getMesh(dataPtr);
   if(!mesh||!mesh.triIdx.length)continue;
   const name=idName(q).replace(/^OB/,'')||'Object';
   if(hasF('Object','modifiers')&&rdP(q,'Object','modifiers')&&!modWarned){
    modWarned=true;addWarn('部分物件含有修改器（Modifier），瀏覽器不會套用修改器，只會讀取原始網格');
   }
   // Resolve materials (Object slot overrides Mesh slot if matbits[i] & 1)
   const obTc=hasF('Object','totcol')?rdI32(q,'Object','totcol'):0;
   const obMatB=hasF('Object','mat')?byOld.get(rdP(q,'Object','mat')):null;
   const obBitsB=hasF('Object','matbits')?byOld.get(rdP(q,'Object','matbits')):null;
   const maxSlots=Math.max(mesh.mats.length,obTc);
   const slotMats=[];
   for(let i=0;i<maxSlots;i++){
    let mp=i<mesh.mats.length?mesh.mats[i]:0n;
    if(obMatB&&i<obTc&&obBitsB&&i<obBitsB.len&&(u8[obBitsB.pos+i]&1))mp=rdPtr(obMatB.pos+i*psz);
    else if(!mp&&obMatB&&i<obTc)mp=rdPtr(obMatB.pos+i*psz);
    slotMats.push(matMap.get(mp)||{name:'預設',hex:'#CCCCCC'});
   }
   if(!slotMats.length)slotMats.push({name:'預設',hex:'#CCCCCC'});

   // Transform vertices to world space
   const M=worldMat(b.old),flip=m4det3(M)<0;
   const nv=mesh.verts.length/3,wv=new Float32Array(mesh.verts.length);
   let minX=Infinity,minY=Infinity,minZ=Infinity,maxX=-Infinity,maxY=-Infinity,maxZ=-Infinity;
   for(let i=0;i<nv;i++){
    const x=mesh.verts[i*3],y=mesh.verts[i*3+1],z=mesh.verts[i*3+2];
    const wx=M[0]*x+M[4]*y+M[8]*z+M[12],wy=M[1]*x+M[5]*y+M[9]*z+M[13],wz=M[2]*x+M[6]*y+M[10]*z+M[14];
    wv[i*3]=wx;wv[i*3+1]=wy;wv[i*3+2]=wz;
    if(wx<minX)minX=wx;if(wx>maxX)maxX=wx;
    if(wy<minY)minY=wy;if(wy>maxY)maxY=wy;
    if(wz<minZ)minZ=wz;if(wz>maxZ)maxZ=wz;
   }
   // Split triangles by material slot (most objects have 1 slot, multi-material splits cleanly into parts)
   const bySlot=new Map();
   const nt=mesh.triMat.length;
   for(let i=0;i<nt;i++){
    const si=Math.max(0,Math.min(slotMats.length-1,mesh.triMat[i]));
    let a=bySlot.get(si);if(!a){a=[];bySlot.set(si,a)}
    const v0=mesh.triIdx[i*3],v1=mesh.triIdx[i*3+1],v2=mesh.triIdx[i*3+2];
    if(flip)a.push(v0,v2,v1);else a.push(v0,v1,v2);
   }
   const restrict=hasF('Object','restrictflag')?rdI16(q,'Object','restrictflag'):0;
   const hiddenOb=!!(restrict&(1|4)); // OB_HIDE_VIEWPORT (1<<0) or OB_HIDE_RENDER (1<<2)
   const flat=(maxZ-minZ)<0.05&&Math.max(maxX-minX,maxY-minY)>20;
   const parts=[];
   /* 多種材質：維持一整塊封閉的實體，每個三角形記顏色 (ci → mats)。照材質拆成好幾塊的話，每塊都沒封口，切片會有空層 */
   const by=[...bySlot].sort((p,q)=>q[1].length-p[1].length),all=new Uint32Array(nt*3),ci=new Uint16Array(nt);let at0=0;
   by.forEach(([,tris],k)=>{ci.fill(k,at0/3,(at0+tris.length)/3);for(const v of tris)all[at0++]=v});
   parts.push({name,verts:wv,tris:all,mat:slotMats[by[0][0]],...(by.length>1?{mats:by.map(x=>slotMats[x[0]]),ci,counts:by.map(x=>x[1].length/3)}:{})});
   objMap.set(b.old,{
    ptr:b.old,name,parts,triCount:nt,hidden:hiddenOb,flat,
    bbox:{min:[minX,minY,minZ],max:[maxX,maxY,maxZ]}
   });
  }

  // Collections from Scene
  const studioRe=/^(studio|lights?|lighting|cameras?|backdrop|environment|floor|stage|ground)$/i;
  const collections=[];
  const scBlock=blocks.find(b=>b.code==='SC');
  const assigned=new Set();

  // Check LayerCollection exclude/hide flags from first ViewLayer
  const lcHidden=new Set();
  if(scBlock&&hasF('Scene','view_layers')){
   const vls=walkLB(rdP(scBlock.pos,'Scene','view_layers'));
   if(vls.length){
    const walkLC=first=>{
     for(const l of walkLB(first)){
      const cp=rdP(l.pos,'LayerCollection','collection');
      const fl=rdI16(l.pos,'LayerCollection','flag');
      if(fl&(1|16))lcHidden.add(cp); // LAYER_COLLECTION_EXCLUDE(1) | HIDE_VIEWPORT(16)
      walkLC(rdP(l.pos,'LayerCollection','layer_collections'));
     }
    };
    walkLC(rdP(vls[0].pos,'ViewLayer','layer_collections'));
   }
  }

  if(scBlock&&hasF('Scene','master_collection')){
   const mcPtr=rdP(scBlock.pos,'Scene','master_collection');
   const mcB=byOld.get(mcPtr);
   function collectObjs(cPtr,out,seen){
    if(seen.has(cPtr))return;seen.add(cPtr);
    const cb=byOld.get(cPtr);if(!cb)return;
    for(const co of walkLB(rdP(cb.pos,'Collection','gobject'))){
     const op=rdP(co.pos,'CollectionObject','ob'),o=objMap.get(op);
     if(o&&!out.includes(o)){out.push(o);assigned.add(op)}
    }
    for(const cc of walkLB(rdP(cb.pos,'Collection','children'))){
     collectObjs(rdP(cc.pos,'CollectionChild','collection'),out,seen);
    }
   }
   if(mcB){
    // Top-level child collections each become a group
    for(const cc of walkLB(rdP(mcB.pos,'Collection','children'))){
     const cp=rdP(cc.pos,'CollectionChild','collection'),cb=byOld.get(cp);
     if(!cb)continue;
     const cname=idName(cb.pos).replace(/^GR/,'')||'Collection';
     const cflag=hasF('Collection','flag')?rdU8(cb.pos,'Collection','flag'):0;
     const all=[];
     collectObjs(cp,all,new Set());
     const shown=all.filter(o=>!o.hidden),objs=shown.length?shown:all;  /* 隱藏的物件不轉；整個集合都隱藏就列出來但不勾 */
     const hidden=!!(cflag&(1|8))||lcHidden.has(cp)||!shown.length;
     if(!objs.length)continue;
     const allFlat=objs.every(o=>o.flat);
     const studioLike=studioRe.test(cname)||allFlat;
     collections.push({
      id:collections.length,name:cname,hidden,studioLike,
      checked:!hidden&&!studioLike,
      objects:objs,
      triCount:objs.reduce((a,o)=>a+o.triCount,0)
     });
    }
    // Objects directly in Scene Collection
    const rootObjs=[];
    for(const co of walkLB(rdP(mcB.pos,'Collection','gobject'))){
     const op=rdP(co.pos,'CollectionObject','ob'),o=objMap.get(op);
     if(o&&!assigned.has(op)){rootObjs.push(o);assigned.add(op)}
    }
    if(rootObjs.length){
     const visible=rootObjs.filter(o=>!o.flat&&!o.hidden);
     const use=visible.length?visible:rootObjs;
     collections.push({
      id:collections.length,name:'Scene Collection',hidden:false,studioLike:false,checked:true,
      objects:use,triCount:use.reduce((a,o)=>a+o.triCount,0)
     });
    }
   }
  }

  // Fallback if no Scene/collections found
  if(!collections.length&&objMap.size){
   const objs=[...objMap.values()].filter(o=>!o.hidden&&!o.flat);
   if(objs.length)collections.push({id:0,name:'All Objects',hidden:false,studioLike:false,checked:true,objects:objs,triCount:objs.reduce((a,o)=>a+o.triCount,0)});
  }
  if(!collections.length)throw new Error('這個 .blend 檔案裡找不到任何網格物件');

  // Ensure at least one collection is checked by default
  if(!collections.some(c=>c.checked)){
   const first=collections.find(c=>!c.studioLike)||collections[0];
   if(first)first.checked=true;
  }

  return {version:ver,collections,warnings};
 }

 return parseBlend;
})();
