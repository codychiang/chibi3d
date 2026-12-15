/* 內建範例調色盤（刺蝟 CMYW、CMYKW）。需要 color.js。 */
const P=(hex,nm)=>({hex,mixed:false,comps:[],ratios:[],nm});
const X=(nm,comps,ratios,hex)=>({hex:hex||'',mixed:true,comps,ratios,nm});

/* ---------- samples ---------- */
const CMYW=[P('#FFFFFF','白'),P('#EC008C','洋紅'),P('#FEC600','黃'),P('#0086D6','青')];
const SAMPLES={
 hedgehog:{label:'刺蝟 CMYW',name:'ColorMixingTestHedgehog.3mf',key:'ColorMixingTestHedgehog.3mf#sample',
  slots:[...CMYW,X('紫',[1,3],[.5,.5],'#746BA8'),X('深橘',[1,2],[.5,.5],'#F95B3B'),X('綠',[2,3],[.5,.5],'#4DBE39'),X('淺橘',[0,1,2],[.17,.26,.57],'#FB993A')],
  usage:[54723,7856,50992,59436,31635,25904,41368,43834],fil:Array(8).fill('Bambu PLA Basic'),info:{printer:'Bambu Lab H3C',layer:'0.16'},sel:6},
 cmykw:{label:'CMYKW 範例',name:'CMYKW',key:'sample-cmykw',
  slots:[...CMYW,P('#2B2B2B','黑'),X('綠',[2,3],[.5,.5]),X('紫',[1,3],[.5,.5]),X('橘紅',[1,2],[.5,.5]),X('深藍',[3,4],[.85,.15]),X('棕',[1,2,4],[.3,.55,.15]),X('灰',[0,4],[.8,.2]),X('膚色',[0,1,2],[.7,.1,.2])],
  usage:null,fil:[],info:{printer:'',layer:''},sel:8}};
for(const k in SAMPLES){const S=SAMPLES[k].slots;S.forEach(s=>{if(s.mixed&&!s.hex)s.hex=mixOf(S,s)})}
