/* Display-only combination of retained event and GPS report records. */
(function(){
 "use strict";
 function rows(state){
   const events=(state.events||[]).map(e=>({...e}));
   const reports=(state.positions||[]).map(p=>({
     id:"gps-report:"+(p.id??JSON.stringify([p.radio,p.time,p.latitude,p.longitude])),
     kind:"GPS",time:p.time,
     text:"Position report · "+(p.radio||"Unknown radio")+" · "+p.latitude+", "+p.longitude+(p.synthetic===false?"":p.synthetic===true||state.mode==="simulation"?" (synthetic)":""),
     gpsReport:true
   }));
   return events.concat(reports).sort((a,b)=>{
     const at=Date.parse(a.time),bt=Date.parse(b.time);
     return Number.isFinite(at)&&Number.isFinite(bt)?bt-at:String(b.time||"").localeCompare(String(a.time||""));
   });
 }
 window.RadioEventView={rows};
})();
