(function(){
 const provider=window.RadioProvider, main=document.querySelector("#main"),nav=document.querySelector("#nav");
 let state,filter="All",draft=null,messageDraft="",recipient="",sections={};
 const windows=window.RadioWindows;
 const cleared={events:new Set(),messages:new Set(),positions:new Set()};
 const recordKey=r=>JSON.stringify([r.id,r.time,r.kind,r.from,r.radio,r.text,r.latitude,r.longitude]);
 const visible=category=>(state[category]||[]).filter(r=>!cleared[category].has(recordKey(r)));
 const clearControls=category=>'<button type="button" class="panel-clear" data-clear-view="'+category+'" title="Clear panel only; saved history retained" '+(visible(category).length?"":"disabled")+'>Clear</button>'+
   (cleared[category].size?'<button type="button" class="panel-clear" data-restore-view="'+category+'" title="Show retained history again">Restore</button>':"");
 const splitter=(id,axis,label)=>'<div class="rb-splitter rb-split-'+axis+'" data-split="'+id+'" tabindex="0" role="separator" aria-orientation="'+(axis==="x"?"vertical":"horizontal")+'" aria-label="'+label+'"></div>';
 const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
 // Compact UTC display for ISO timestamps; preserve original value on hover.
 const compactTime=value=>{
   const raw=String(value??"");
   if(!/^\d{4}-\d{2}-\d{2}T.*(?:Z|[+-]\d{2}:\d{2})$/.test(raw))return raw;
   const date=new Date(raw);if(!Number.isFinite(date.getTime()))return raw;
   const iso=date.toISOString();
   return iso.slice(8,10)+"/"+iso.slice(5,7)+" "+iso.slice(11,19)+"Z";
 };
 const displayTime=value=>'<time title="'+esc(value)+'">'+esc(compactTime(value))+'</time>';
 const btn=(action,label)=>'<button data-action="'+action+'">'+label+'</button>';
 const panel=(title,body,cls="",category="")=>'<section class="panel '+cls+'"><h2 class="panel-heading"><span>'+title+'</span>'+(category?'<span class="panel-actions">'+clearControls(category)+'</span>':"")+'</h2>'+body+'</section>';
 const row=(k,v)=>'<div class="row"><span class="muted">'+esc(k)+'</span><span>'+esc(v)+'</span></div>';
 const details=(id,title,body)=>{sections[id]={title,get body(){return typeof body==="function"?body():body;}};return "";};
 const eventList=()=>'<div class="event-table log-scroll"><div class="event-head"><span>Time</span><span>Type</span><span>Description</span></div>'+ (visible("events").filter(e=>filter==="All"||e.kind===filter).map(e=>'<div class="event">'+displayTime(e.time)+'<span class="pill">'+esc(e.kind)+'</span><span>'+esc(e.text)+'</span></div>').join("")||'<div class="empty">No matching events.</div>')+'</div>';
 function render(){
  const previous=main.querySelector(".log-scroll"),scroll=previous?previous.scrollTop:0;
  const active=document.activeElement, focusId=active&&main.contains(active)?active.id:null, action=active&&main.contains(active)?active.dataset.action:null;
  const selection=active&&typeof active.selectionStart==="number"?[active.selectionStart,active.selectionEnd]:null;
  const rx=state.receiver.state, receiving=rx.includes("Receiving"),fault=rx.includes("Fault");
  nav.innerHTML='<span class="toolbar-name">'+esc(state.station.name)+' · '+esc(state.station.id)+'</span><span class="toolbar-spacer"></span><button data-open="tools">Tools</button><button data-open="messages">Messages</button><button data-open="commands">Commands</button><button data-open="settings">Settings</button>';
  const indicators='<div class="indicators"><span><i class="led '+(fault?"amber":"green")+'"></i>System: '+(fault?"Mock fault":"Ready")+'</span><span><i class="led '+(receiving?"green":"")+'"></i>RX: '+esc(rx)+'</span><span><i class="led"></i>TX: Disabled</span><span><i class="led"></i>Network: Offline</span></div>';
  const radio=panel("Receiver",row("Device",state.receiver.backend)+row("Decoder","DSD-neo candidate")+row("Mode","DMR / FM")+row("Status",rx)+'<small>Signal indication (simulated)</small><div class="meter" aria-label="'+(receiving?"Simulated signal active":"No signal")+'">'+Array.from({length:20},(_,i)=>'<span class="'+(receiving&&i<13?"lit":"")+'"></span>').join("")+'</div><div class="actions">'+btn(receiving?"end_rx":"simulate_rx",receiving?"End demo RX":"Test RX")+btn("reset_rx","Reset")+'</div>');
  const tx=panel("Transmitter",row("Mode","Analogue FM")+row("Output","Disabled")+row("PTT","Not implemented")+'<div class="actions"><button disabled>Push to talk</button></div><small>RF output unavailable in simulation.</small>');
  const network=panel("Station network",row("Remote stations",String(state.network.peers.length))+row("Transport","Offline")+row("Latency","Not measured")+'<small>Voice networking not implemented.</small>');
  const msg=panel("Messages ("+visible("messages").length+")",'<div class="mini-list">'+(visible("messages").slice(0,4).map(m=>'<div class="mini-item"><small>'+esc(m.from)+' · '+displayTime(m.time)+'</small>'+esc(m.text)+'</div>').join("")||'<small>No messages in view.</small>')+'</div>',"","messages");
  const gps=panel("GPS reports ("+visible("positions").length+")",'<div class="mini-list">'+(visible("positions").slice(0,3).map(p=>'<div class="mini-item"><small>'+esc(p.radio)+' · '+displayTime(p.time)+'</small>'+esc(p.latitude)+', '+esc(p.longitude)+' (synthetic)</div>').join("")||'<small>No position reports in view.</small>')+'</div>',"","positions");
  const map=panel("Network map",window.RadioMapPreview.render(state),"map-panel");
  const log=panel("Event log",'<div class="log-toolbar"><label for="filter">Show:</label><select id="filter">'+["All","RX","SMS","MESSAGE","GPS","MAP","FAULT","SYSTEM","SETTINGS"].map(v=>'<option '+(filter===v?"selected":"")+'>'+v+'</option>').join("")+'</select><span class="muted">'+visible("events").length+' events</span></div>'+eventList(),"activity-panel","events");
  const recips=(state.stations||[]).filter(s=>s.id!==state.station.id);
  const curRecipient=recips.some(s=>s.id===recipient)?recipient:(recips[0]?recips[0].id:"");
  details("messages","Message centre — inbox / outbox",'<form id="compose"><label for="recipient">To station</label><select id="recipient" name="recipient">'+(recips.length?recips.map(s=>'<option value="'+esc(s.id)+'" '+(curRecipient===s.id?"selected":"")+'>'+esc(s.name)+(s.source==="fake"?" (fake)":"")+'</option>').join(""):'<option value="">No stations configured</option>')+'</select><label for="message-body">Message</label><textarea id="message-body" name="body" maxlength="500" required rows="3">'+esc(messageDraft)+'</textarea><div class="actions"><button type="submit">Save test message</button><button type="button" disabled>Send over IP</button><button type="button" disabled>Read out over FM</button><button type="button" disabled>Send DMR SMS</button></div><small>Local preview only. No live connection or RF output.</small></form><h3>Inbox</h3><div class="mini-list">'+(state.messages.map(m=>'<div class="mini-item"><small>'+esc(m.from)+' · '+displayTime(m.time)+'</small>'+esc(m.text)+'</div>').join("")||'<small>Empty</small>')+'</div><h3>Outbox</h3><div class="mini-list">'+((state.outbox||[]).map(m=>'<div class="mini-item"><small>To '+esc(m.to_name||m.to)+' · '+displayTime(m.time)+' · '+esc(m.status)+'</small>'+esc(m.text)+'</div>').join("")||'<small>Empty</small>')+'</div>');
  details("tools","Tools",'<div class="actions">'+btn("simulate_sms","Test SMS")+btn("simulate_gps","Test GPS")+btn("simulate_fault","Test fault")+'</div><small>These actions do not send RF.</small>')+details("commands","Commands",row("!test","Radio check")+row("!weather","Weather information")+row("!status","Gateway status")+'<small>Planned only. No commands execute.</small>')+details("settings","Settings",()=>window.RadioUISettings.html()+'<form id="rename"><label for="name">Station name</label><input id="name" name="name" maxlength="32" required value="'+esc(draft??state.station.name)+'"><div class="actions"><button type="submit">Apply</button></div><small>Saved locally by backend; standalone preview resets on reload.</small></form><h3>Station position</h3>'+(window.RadioMapPreview&&window.RadioMapPreview.positionForm?window.RadioMapPreview.positionForm(state):"")+'<small>Positions are stored locally and never shared or transmitted.</small>'+window.RadioMapAppearance.html());
  main.innerHTML=indicators+'<div class="workspace"><div class="radio-column">'+radio+tx+network+'</div>'+splitter("radio","x","Resize radio column")+'<div class="activity-column" id="activity">'+map+splitter("map","y","Resize map and activity")+'<div class="lower-grid">'+log+splitter("log","x","Resize event log and reports")+'<div class="data-grid">'+msg+splitter("reports","y","Resize messages and GPS reports")+gps+'</div></div></div></div>';
  windows.refreshAll(sections);
  const next=main.querySelector(".log-scroll");if(next)next.scrollTop=scroll;
  const target=focusId?document.getElementById(focusId):action?Array.from(main.querySelectorAll("[data-action]")).find(b=>b.dataset.action===action):null;
  if(target&&main.contains(target)){target.focus({preventScroll:true});if(selection&&typeof target.setSelectionRange==="function"){try{target.setSelectionRange(...selection)}catch{}}}
 }
 nav.addEventListener("click",e=>{
   const b=e.target.closest("[data-open]");if(!b||!sections[b.dataset.open])return;
   windows.open(b.dataset.open,sections[b.dataset.open]);
 });
 async function handleClick(e){
   const c=e.target.closest("[data-clear-view],[data-restore-view]");
   if(c){const category=c.dataset.clearView||c.dataset.restoreView;if(!Object.hasOwn(cleared,category))return;
     if(c.dataset.clearView){for(const r of state[category]||[])cleared[category].add(recordKey(r));}
     else cleared[category].clear();
     render();return;}
   const b=e.target.closest("[data-action]");if(b){try{await provider.dispatch(b.dataset.action)}catch(err){alert(err.message)}}}
 function handleChange(e){if(e.target.id==="recipient"){recipient=e.target.value}else if(e.target.dataset.mapLayer){window.RadioMapPreview.setLayer(e.target.dataset.mapLayer,e.target.checked);render()}else if(e.target.id==="filter"){filter=e.target.value;render()}}
 function handleInput(e){if(e.target.id==="name")draft=e.target.value;else if(e.target.id==="message-body")messageDraft=e.target.value}
 async function handleSubmit(e){
   if(e.target.id==="compose"){e.preventDefault();const body=e.target.elements.body.value;const to=e.target.elements.recipient.value;messageDraft="";try{await provider.dispatch("compose_message",{to,body})}catch(err){messageDraft=body;render();alert(err.message)}}
   else if(e.target.id==="rename"){e.preventDefault();const name=new FormData(e.target).get("name");draft=null;try{await provider.dispatch("rename",{name})}catch(err){draft=name;render();alert(err.message)}}
 }
 for(const root of [main,windows.host]){root.addEventListener("click",handleClick);root.addEventListener("change",handleChange);root.addEventListener("input",handleInput);root.addEventListener("submit",handleSubmit);}
 function pruneCleared(){for(const category of Object.keys(cleared)){const retained=new Set((state[category]||[]).map(recordKey));for(const key of cleared[category])if(!retained.has(key))cleared[category].delete(key);}}
 const splitDefs={radio:["--rb-radio-pct","x",15,45],map:["--rb-map-pct","y",35,82],log:["--rb-log-pct","x",35,80],reports:["--rb-msg-pct","y",25,75]};
 let activeSplit=null;
 function setSplit(id,value){const [prop,,min,max]=splitDefs[id];main.style.setProperty(prop,Math.max(min,Math.min(max,value))+"%");}
 function saveSplit(id){const prop=splitDefs[id][0];window.RadioUISettings.setSplit(id,parseFloat(main.style.getPropertyValue(prop)));}
 for(const id of Object.keys(splitDefs)){const v=window.RadioUISettings.split(id);if(v!==undefined)setSplit(id,v);}
 document.addEventListener("rb-layout-reset",()=>{for(const [prop] of Object.values(splitDefs))main.style.removeProperty(prop);});
 function splitValue(id,box,clientX,clientY){const axis=splitDefs[id][1];return axis==="x"?(clientX-box.left)/Math.max(1,box.width)*100:(clientY-box.top)/Math.max(1,box.height)*100;}
 main.addEventListener("pointerdown",e=>{const handle=e.target.closest("[data-split]");if(!handle||e.button!==0)return;e.preventDefault();activeSplit={id:handle.dataset.split,pointer:e.pointerId,box:handle.parentElement.getBoundingClientRect()};main.setPointerCapture(e.pointerId);});
 main.addEventListener("pointermove",e=>{if(activeSplit&&activeSplit.pointer===e.pointerId)setSplit(activeSplit.id,splitValue(activeSplit.id,activeSplit.box,e.clientX,e.clientY));});
 for(const name of ["pointerup","pointercancel","lostpointercapture"])main.addEventListener(name,e=>{if(activeSplit&&activeSplit.pointer===e.pointerId){saveSplit(activeSplit.id);activeSplit=null;}});
 main.addEventListener("keydown",e=>{const h=e.target.closest("[data-split]");if(!h||!["ArrowLeft","ArrowRight","ArrowUp","ArrowDown"].includes(e.key))return;e.preventDefault();const r=h.getBoundingClientRect(),box=h.parentElement.getBoundingClientRect();setSplit(h.dataset.split,splitValue(h.dataset.split,box,r.left+r.width/2,r.top+r.height/2)+(["ArrowRight","ArrowDown"].includes(e.key)?3:-3));saveSplit(h.dataset.split);});
 provider.subscribe(s=>{state=s;pruneCleared();render()});provider.getState().then(s=>{state=s;render()}).catch(()=>{main.textContent="Waiting for local backend. Start Radio Bridge V2 to connect.";});
})();