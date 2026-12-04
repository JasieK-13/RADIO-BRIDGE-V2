/* Browser-local theme and bounded layout preferences. No backend settings. */
(function(){
 "use strict";
 const key="radio-bridge.ui.v1", modes=["light","dark","system"];
 const ids=["tools","messages","commands","settings","server","peers","network","monitor","station-info"];
 const limits={radio:[15,45],map:[35,90],log:[35,80],reports:[25,75]};
 const defaults=()=>({theme:"light",windows:{},splits:{}});
 const finite=(v,min,max)=>typeof v==="number"&&Number.isFinite(v)?Math.max(min,Math.min(max,Math.round(v))):undefined;
 function normalize(raw){
   const p=defaults();
   if(modes.includes(raw?.theme))p.theme=raw.theme;
   for(const id of ids){
     const r=raw?.windows?.[id];if(!r)continue;
     const x=finite(r.x,0,16384),y=finite(r.y,0,16384),w=finite(r.w,1,16384),h=finite(r.h,1,16384);
     if([x,y,w,h].every(v=>v!==undefined))p.windows[id]={x,y,w,h};
   }
   for(const [id,[lo,hi]] of Object.entries(limits)){
     const n=finite(raw?.splits?.[id],lo,hi);if(n!==undefined)p.splits[id]=n;
   }
   return p;
 }
 let state=defaults(),storageOK=true;
 try{state=normalize(JSON.parse(localStorage.getItem(key)||"null"));}catch{storageOK=false;}
 const system=window.matchMedia?.("(prefers-color-scheme: dark)");
 function apply(){document.documentElement.dataset.theme=state.theme==="dark"||(state.theme==="system"&&system?.matches)?"dark":"light";}
 function status(){const e=document.getElementById("ui-pref-status");if(e)e.textContent=storageOK?"Saved in this browser.":"Applied for this session; browser storage unavailable.";}
 function save(){try{localStorage.setItem(key,JSON.stringify(state));storageOK=true;}catch{storageOK=false;}status();}
 function setTheme(mode){if(!modes.includes(mode))return;state.theme=mode;apply();save();}
 function windowRect(id){return state.windows[id]?{...state.windows[id]}:null;}
 function setWindow(id,r){if(!ids.includes(id))return;const n=normalize({windows:{[id]:r}}).windows[id];if(n){state.windows[id]=n;save();}}
 function split(id){return state.splits[id];}
 function setSplit(id,value){if(!Object.hasOwn(limits,id))return;const [lo,hi]=limits[id],n=finite(value,lo,hi);if(n!==undefined){state.splits[id]=n;save();}}
 function resetLayout(){state.windows={};state.splits={};save();document.dispatchEvent(new Event("rb-layout-reset"));}
 function html(){return '<fieldset class="ui-preferences"><legend>Application appearance</legend><label for="rb-theme">Colour theme</label><select id="rb-theme">'+modes.map(m=>'<option value="'+m+'" '+(m===state.theme?'selected':'')+'>'+m[0].toUpperCase()+m.slice(1)+'</option>').join("")+'</select><small>System follows your operating system. Map colours are configured separately.</small><div class="actions"><button type="button" id="rb-reset-layout">Reset window and dashboard layout</button></div><small id="ui-pref-status" role="status">'+(storageOK?"Saved in this browser.":"Browser storage unavailable; session only.")+'</small></fieldset>';}
 document.addEventListener("change",e=>{if(e.target?.id==="rb-theme")setTheme(e.target.value);});
 document.addEventListener("click",e=>{if(e.target?.id==="rb-reset-layout")resetLayout();});
 if(system?.addEventListener)system.addEventListener("change",apply);
 else if(system?.addListener)system.addListener(apply);
 apply();
 window.RadioUISettings={html,windowRect,setWindow,split,setSplit,normalize,setTheme,resetLayout};
})();
