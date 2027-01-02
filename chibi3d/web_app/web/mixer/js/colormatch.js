/* CMYKW 自動配色：ΔE2000 色差、光譜混色反推搜尋、專色噴頭分配。需要 color.js。 */
/* Bambu PLA Palette（CMYWK 新組合） */
const CMYKW_P3C=[
 {hex:'#0090DA',code:'18600',nm:'青 Cyan',pal:true},
 {hex:'#E24585',code:'18200',nm:'洋紅 Magenta',pal:true},
 {hex:'#FCE300',code:'18400',nm:'黃 Yellow',pal:true},
 {hex:'#FFFFFF',code:'18100',nm:'白 White',pal:true},
 {hex:'#000000',code:'18101',nm:'黑 Key',pal:true}
];
/* Bambu PLA Basic（CMYW 舊組合） */
const CMYK_BASIC=[
 {hex:'#0086D6',code:'',nm:'青 Cyan'},
 {hex:'#EC008C',code:'',nm:'洋紅 Magenta'},
 {hex:'#FEC600',code:'',nm:'黃 Yellow'},
 {hex:'#FFFFFF',code:'',nm:'白 White'}
];

const ColorMatch=(()=>{
 // sRGB hex -> CIE Lab (D65)
 function rgb2lab(r,g,b){
  const lr=unc(r/255),lg=unc(g/255),lb=unc(b/255);
  let x=(lr*.4124564+lg*.3575761+lb*.1804375)/.95047;
  let y=(lr*.2126729+lg*.7151522+lb*.0721750)/1.0;
  let z=(lr*.0193339+lg*.1191920+lb*.9503041)/1.08883;
  const f=t=>t>.008856?Math.cbrt(t):7.787*t+16/116;
  x=f(x);y=f(y);z=f(z);
  return [116*y-16,500*(x-y),200*(y-z)];
 }
 const hex2lab=h=>{const [r,g,b]=hx(h);return rgb2lab(r,g,b)};

 // CIEDE2000
 function deltaE2000(lab1,lab2){
  const [L1,a1,b1]=lab1,[L2,a2,b2]=lab2;
  const rad=Math.PI/180,deg=180/Math.PI;
  const C1=Math.hypot(a1,b1),C2=Math.hypot(a2,b2),Cb=(C1+C2)/2;
  const Cb7=Cb**7,G=.5*(1-Math.sqrt(Cb7/(Cb7+6103515625))); // 25^7
  const a1p=(1+G)*a1,a2p=(1+G)*a2;
  const C1p=Math.hypot(a1p,b1),C2p=Math.hypot(a2p,b2);
  let h1p=Math.atan2(b1,a1p)*deg;if(h1p<0)h1p+=360;
  let h2p=Math.atan2(b2,a2p)*deg;if(h2p<0)h2p+=360;
  const dLp=L2-L1,dCp=C2p-C1p;
  let dhp=0;
  if(C1p*C2p!==0){
   dhp=h2p-h1p;
   if(dhp>180)dhp-=360;else if(dhp<-180)dhp+=360;
  }
  const dHp=2*Math.sqrt(C1p*C2p)*Math.sin(dhp*rad/2);
  const Lbp=(L1+L2)/2,Cbp=(C1p+C2p)/2;
  let hbp=h1p+h2p;
  if(C1p*C2p===0)hbp=h1p+h2p;
  else if(Math.abs(h1p-h2p)<=180)hbp/=2;
  else if(h1p+h2p<360)hbp=(h1p+h2p+360)/2;
  else hbp=(h1p+h2p-360)/2;
  const T=1-.17*Math.cos((hbp-30)*rad)+.24*Math.cos(2*hbp*rad)+.32*Math.cos((3*hbp+6)*rad)-.20*Math.cos((4*hbp-63)*rad);
  const dTh=30*Math.exp(-(((hbp-275)/25)**2));
  const Cbp7=Cbp**7,RC=2*Math.sqrt(Cbp7/(Cbp7+6103515625));
  const L50=(Lbp-50)**2,SL=1+(.015*L50)/Math.sqrt(20+L50);
  const SC=1+.045*Cbp,SH=1+.015*Cbp*T;
  const RT=-Math.sin(2*dTh*rad)*RC;
  return Math.hypot(dLp/SL,dCp/SC,dHp/SH)+0&&Math.sqrt((dLp/SL)**2+(dCp/SC)**2+(dHp/SH)**2+RT*(dCp/SC)*(dHp/SH));
 }

 // Fast precomputed physical filament table
 function prepPhys(hexes,pals){
  return hexes.map((h,pi)=>{
   const R=refl(h),KS=new Float64Array(38);
   for(let i=0;i<38;i++)KS[i]=(1-R[i])**2/(2*R[i]);
   const l=dot(R,SP.cY),rgb=hx(h),dark=isDark(h),lab=rgb2lab(rgb[0],rgb[1],rgb[2]);
   return {hex:h,R,KS,l,rgb,dark,lab,pal:!!(pals&&pals[pi])};
  });
 }

 // Fast spectral+sRGB mix with black-floor correction for #000000 (search only; does not alter color.js mix())
 function mixFastRgb(P,idxs,ws){
  const m=idxs.length;
  let cs=0;
  const c=[0,0,0];
  for(let j=0;j<m;j++){
   const pj=P[idxs[j]],w=ws[j];
   // For dark/black filaments whose luminance is near 0, floor spectral weight at w so black darkens realistically
   let cj=pj.l*w*w;
   if(pj.dark&&w>0)cj=Math.max(cj,w);
   c[j]=cj;cs+=cj;
  }
  if(!cs)cs=1;
  for(let j=0;j<m;j++)c[j]/=cs;
  let X=0,Y=0,Z=0;
  for(let i=0;i<38;i++){
   let ks=0;
   for(let j=0;j<m;j++)ks+=c[j]*P[idxs[j]].KS[i];
   const r=1+ks-Math.sqrt(ks*ks+2*ks);
   X+=r*SP.cX[i];Y+=r*SP.cY[i];Z+=r*SP.cZ[i];
  }
  const s0=Math.min(1,Math.max(0,cmp(XR[0]*X+XR[1]*Y+XR[2]*Z)))*255;
  const s1=Math.min(1,Math.max(0,cmp(XR[3]*X+XR[4]*Y+XR[5]*Z)))*255;
  const s2=Math.min(1,Math.max(0,cmp(XR[6]*X+XR[7]*Y+XR[8]*Z)))*255;
  let a0=0,a1=0,a2=0;
  for(let j=0;j<m;j++){const rgb=P[idxs[j]].rgb,w=ws[j];a0+=rgb[0]*w;a1+=rgb[1]*w;a2+=rgb[2]*w}
  return [.6*s0+.4*a0,.6*s1+.4*a1,.6*s2+.4*a2];
 }

 function roundRatios(rs){
  const a=rs.map(v=>Math.max(100,Math.round(v*1e4)));
  const sum=a.reduce((x,y)=>x+y,0);
  a[a.length-1]+=1e4-sum;
  return a.map(v=>v/1e4);
 }

 function matchColor(targetHex,physHexes,opts={}){
  const P=Array.isArray(physHexes)&&physHexes[0]&&physHexes[0].KS?physHexes:prepPhys(physHexes,opts.pals);
  /* 混色顏色：跟 Bambu Studio 一樣的模型 (fmixer.js)；沒有就用舊的快速光譜模型 */
  /* 三色以上的混合：每個成分至少 20% (噴頭的限制，比這少印不出來；Bambu 對 Palette 的預覽也會把它拉到 20%)，搜尋時就不要用 */
  const min3=idxs=>idxs.length>=3?(typeof FMix!=='undefined'?FMix.MIN3:0.2):0;
  const mixP=(idxs,ws)=>typeof FMix!=='undefined'?FMix.mixRgb(idxs.map(i=>P[i].hex),ws,idxs.every(i=>P[i].pal)):mixFastRgb(P,idxs,ws);
  const n=P.length,tLab=hex2lab(targetHex);
  const directThr=opts.directThr??3;
  const maxDark=opts.maxDark??0.20;

  // 1. Check direct physical match
  let bestPhys={i:0,dE:Infinity};
  for(let i=0;i<n;i++){
   const dE=deltaE2000(tLab,P[i].lab);
   if(dE<bestPhys.dE)bestPhys={i,dE};
  }
  // Neutral near-black (e.g. glossy black eyes #212127) should directly use black filament instead of mixing C+M+K
  const tChroma=Math.hypot(tLab[1],tLab[2]);
  if(bestPhys.dE<directThr||(tLab[0]<20&&tChroma<12&&P[bestPhys.i].dark)){
   return {mixed:false,comps:[bestPhys.i],ratios:[1],hex:P[bestPhys.i].hex,dE:bestPhys.dE};
  }

  // Score function: dE + simplicity bias (prefer fewer components within 1 dE) + dark > 20% penalty
  const scoreOf=(idxs,ws)=>{
   const rgb=mixP(idxs,ws);
   const dE=deltaE2000(tLab,rgb2lab(rgb[0],rgb[1],rgb[2]));
   let pen=(idxs.length-2)*0.9;
   let dk=0;
   for(let j=0;j<idxs.length;j++)if(P[idxs[j]].dark)dk+=ws[j];
   if(dk>maxDark)pen+=(dk-maxDark)*30;
   return {score:dE+pen,dE,rgb};
  };

  // Top 3 candidates
  const top=[];
  const pushTop=(idxs,ws,res)=>{
   if(top.length<3||res.score<top[top.length-1].score){
    // Replace if same component set already in top
    const key=idxs.join(',');
    const ex=top.findIndex(x=>x.key===key);
    const item={key,idxs:idxs.slice(),ws:ws.slice(),...res};
    if(ex>=0){if(res.score<top[ex].score)top[ex]=item}
    else top.push(item);
    top.sort((a,b)=>a.score-b.score);
    if(top.length>3)top.length=3;
   }
  };

  // 2. Coarse search: 2-component (step 0.05)
  for(let i=0;i<n;i++){
   for(let j=i+1;j<n;j++){
    const idxs=[i,j],di=P[i].dark,dj=P[j].dark;
    for(let a=5;a<=95;a+=5){
     const w0=a/100,w1=1-w0;
     if((di&&w0>maxDark)||(dj&&w1>maxDark))continue;
     const ws=[w0,w1];
     pushTop(idxs,ws,scoreOf(idxs,ws));
    }
   }
  }

  // 3. Coarse search: 3-component (step 0.05)
  for(let i=0;i<n;i++){
   for(let j=i+1;j<n;j++){
    for(let k=j+1;k<n;k++){
     const idxs=[i,j,k],di=P[i].dark,dj=P[j].dark,dk=P[k].dark;
     const aMax=di?Math.min(90,Math.round(maxDark*100)):90;
     for(let a=5;a<=aMax;a+=5){
      const bMax=dj?Math.min(95-a,Math.round(maxDark*100)):95-a;
      for(let b=5;b<=bMax;b+=5){
       const c=100-a-b;
       if(c<5)continue;
       if(dk&&c>Math.round(maxDark*100))continue;
       const ws=[a/100,b/100,c/100];
       if(min3(idxs)&&Math.min(...ws)<min3(idxs)-1e-9)continue;
       pushTop(idxs,ws,scoreOf(idxs,ws));
      }
     }
    }
   }
  }

  // 4. Fine coordinate descent (step 0.01) on top 3
  let best=null;
  for(const cand of top){
   const idxs=cand.idxs,ws=cand.ws.slice(),m=idxs.length;
   let cur=cand;
   for(let iter=0;iter<20;iter++){
    let improved=false;
    for(let a=0;a<m;a++){
     for(let b=0;b<m;b++){
      if(a===b)continue;
      const nw=ws.slice();
      nw[a]=Math.round((nw[a]+0.01)*100)/100;
      nw[b]=Math.round((nw[b]-0.01)*100)/100;
      if(nw[b]<Math.max(0.01,min3(idxs)-1e-9)||nw[a]>0.99)continue;
      if(P[idxs[a]].dark&&nw[a]>maxDark)continue;
      const r=scoreOf(idxs,nw);
      if(r.score<cur.score-1e-6){ws[a]=nw[a];ws[b]=nw[b];cur={...cur,...r,ws:nw};improved=true}
     }
    }
    if(!improved)break;
   }
   if(!best||cur.score<best.score)best=cur;
  }

  // Compare best mix against direct physical filament (prefer direct if mix isn't clearly better)
  if(!best||bestPhys.dE<=best.dE+0.5){
   return {mixed:false,comps:[bestPhys.i],ratios:[1],hex:P[bestPhys.i].hex,dE:bestPhys.dE};
  }
  const ratios=roundRatios(best.ws);
  const rgb=mixP(best.idxs,ratios);
  const hex=toHex(rgb);
  const dE=deltaE2000(tLab,rgb2lab(rgb[0],rgb[1],rgb[2]));
  return {mixed:true,comps:best.idxs,ratios,hex,dE};
 }

 const isBlack=h=>hex2lab(h)[0]<12;  /* 接近純黑 */
 // Plan full P3C palette for a list of materials [{name, hex, triCount}]
 function planPalette(materials,basePhys,opts={}){
  const maxNozzles=opts.maxNozzles??7;
  const autoSpot=opts.autoSpot??true;
  const spotThr=opts.spotThr??10;

  // Deduplicate input materials by hex for matching
  const phys=basePhys.map(p=>({hex:normHex(p.hex),code:p.code||'',nm:p.nm||hname(p.hex),spot:false,key:p.key,pal:p.pal??!!opts.pal}));
  /* solo：不透明的黑 (不是 PLA Palette) 混進去會蓋掉其他顏色，只能直接用、不進配方 */
  const solo=p=>!p.pal&&isBlack(p.hex);
  /* 保留原色 (opts.keep = 材質 index)：直接當一個實體線材，自己對到自己，其他顏色混色時也能用 */
  for(const k of opts.keep||[]){const m=materials[k];if(m)phys.push({hex:normHex(m.hex),code:'',nm:m.name||hname(m.hex),spot:false,kept:true,key:'k:'+k,pal:false})}
  /* opts.isolate：加一卷的顏色 (保留原色) 只給自己用，不拿去混別的顏色 → 勾了以後其他配方不變 */
  const matchAll=()=>{const use=phys.map((p,i)=>i).filter(i=>!(opts.isolate&&phys[i].kept)&&!solo(phys[i])),so=phys.map((p,i)=>i).filter(i=>solo(phys[i])&&!(opts.isolate&&phys[i].kept)),Pu=prepPhys(use.map(i=>phys[i].hex),use.map(i=>phys[i].pal));
   return materials.map(m=>{const r=use.length||!so.length?matchColor(m.hex,Pu,opts):null;let b=null;
    for(const i of so){const dE=deltaE2000(hex2lab(m.hex),hex2lab(phys[i].hex));if(!b||dE<b.dE)b={mixed:false,comps:[i],ratios:[1],hex:phys[i].hex,dE}}
    if(b&&(!r||b.dE<=r.dE+.5))return b;return {...r,comps:r.comps.map(c=>use[c])}})};
  let res=matchAll();

  const spotsAdded=[];
  if(autoSpot&&phys.length<maxNozzles){
   const spare=maxNozzles-phys.length;
   const cand=materials.map((m,i)=>({i,m,dE:res[i].dE,lab:hex2lab(m.hex)}))
    .filter(x=>x.dE>spotThr)
    .sort((a,b)=>b.dE-a.dE);
   const pickedLabs=[];
   for(const c of cand){
    if(spotsAdded.length>=spare)break;
    if(pickedLabs.some(l=>deltaE2000(l,c.lab)<6))continue;
    pickedLabs.push(c.lab);
    const sp={hex:normHex(c.m.hex),code:'',nm:c.m.name||hname(c.m.hex),spot:true,key:'s:'+normHex(c.m.hex),pal:false};
    phys.push(sp);spotsAdded.push(sp);
   }
   if(spotsAdded.length)res=matchAll();
  }

  // Build final slot list: physical slots first, then unique mixed slots
  const slots=phys.map(p=>({hex:p.hex,mixed:false,comps:[],ratios:[],nm:p.nm,code:p.code,spot:p.spot,kept:!!p.kept,key:p.key,pal:!!p.pal}));
  const mixMap=new Map(); // key -> slotIndex
  const keptAt=new Map();phys.forEach((p,i)=>{if(p.kept)keptAt.set(+p.key.slice(2),i)});
  const matches=res.map((r,idx)=>{
   if(keptAt.has(idx)){const i=keptAt.get(idx);return {mixed:false,comps:[i],ratios:[1],hex:phys[i].hex,dE:0,slotIndex:i,targetHex:materials[idx].hex,matName:materials[idx].name,kept:true}}
   /* opts.force[材質 index] = 實體 index：直接 100% 用那一卷原色，不混色 (不影響別的顏色) */
   const fi=opts.force&&opts.force[idx];if(fi!=null&&phys[fi]){return {mixed:false,comps:[fi],ratios:[1],hex:phys[fi].hex,dE:deltaE2000(hex2lab(materials[idx].hex),hex2lab(phys[fi].hex)),slotIndex:fi,targetHex:materials[idx].hex,matName:materials[idx].name,forced:true}}
   if(!r.mixed){
    return {...r,slotIndex:r.comps[0],targetHex:materials[idx].hex,matName:materials[idx].name};
   }
   const key=(opts.noMerge?idx+'#':'')+r.comps.join(',')+'|'+r.ratios.map(v=>v.toFixed(4)).join(',');  /* noMerge：每個原本的顏色各自一個混色，配方一樣也不共用 */
   let si=mixMap.get(key);
   if(si===undefined){
    si=slots.length;
    mixMap.set(key,si);
    // Display color in Bambu Studio / app uses mixOf() so it's consistent when loaded back
    const dispHex=mixOf(slots,{mixed:true,comps:r.comps,ratios:r.ratios});
    slots.push({hex:r.hex,dispHex,mixed:true,comps:r.comps,ratios:r.ratios,nm:materials[idx].name||hname(r.hex),pal:!!opts.pal});
   }
   return {...r,slotIndex:si,targetHex:materials[idx].hex,matName:materials[idx].name};
  });

  return {slots,matches,spotsAdded};
 }

 /* 重排槽位：perm[新編號] = 舊編號，null = 空槽 (沒有三角形用的實體線材，佔位用)。配方的 comps、每個材質的 slotIndex 一起換成新編號 (不改原本的 plan) */
 function reorderPlan(plan,perm){
  const inv=new Array(plan.slots.length);perm.forEach((o,n)=>{if(o!=null&&o!=='sup'&&typeof o!=='object')inv[o]=n});
  const slots=perm.map(o=>{if(o==null)return {hex:'#808080',mixed:false,comps:[],ratios:[],nm:'空槽',empty:true,key:null};
   if(o&&typeof o==='object')return {...o};  /* 直接給的槽位 (例如透明線材，不參與配色) */
   if(o==='sup')return {hex:'#FFFFFF',mixed:false,comps:[],ratios:[],nm:'支撐面（PETG 白）',support:true,key:null};  /* 留給支撐用 */const s=plan.slots[o];return {...s,comps:s.comps.map(c=>inv[c])}});
  const matches=plan.matches.map(m=>({...m,slotIndex:inv[m.slotIndex],comps:m.comps.map(c=>inv[c])}));
  return {slots,matches,spotsAdded:plan.spotsAdded};
 }

 return {isBlack,deltaE2000,hex2lab,matchColor,planPalette,reorderPlan,prepPhys,roundRatios};
})();
