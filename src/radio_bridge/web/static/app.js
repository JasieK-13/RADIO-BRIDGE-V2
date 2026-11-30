(function(){
 const provider=window.RadioProvider, main=document.querySelector("#main"),nav=document.querySelector("#nav");
 let state,filter="All",draft=null,messageDraft="",recipient="",activeSection=null,sections={},returnSection=null;
 const dialog=document.getElementById("section-dialog"),dialogBody=document.getElementById("section-body"),dialogTitle=document.getElementById("section-title");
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
 const panel=(title,body,cls="")=>'<section class="panel '+cls+'"><h2>'+title+'</h2>'+body+'</section>';
 const row=(k,v)=>'<div class="row"><span class="muted">'+esc(k)+'</span><span>'+esc(v)+'</span></div>';
 const details=(id,title,body)=>{sections[id]={title,body};return "";};
 const eventList=()=>'<div class="event-table log-scroll"><div class="event-head"><span>Time</span><span>Type</span><span>Description</span></div>'+ (state.events.filter(e=>filter==="All"||e.kind===filter).map(e=>'<div class="event">'+displayTime(e.time)+'<span class="pill">'+esc(e.kind)+'</span><span>'+esc(e.text)+'</span></div>').join("")||'<div class="empty">No matching events.</div>')+'</div>';
 function render(){
  const previous=main.querySelector(".log-scroll"),scroll=previous?previous.scrollTop:0;
  const active=document.activeElement, focusId=active&&(main.contains(active)||dialogBody.contains(active))?active.id:null, action=active&&main.contains(active)?active.dataset.action:null;
  const selection=active&&typeof active.selectionStart==="number"?[active.selectionStart,active.selectionEnd]:null;
  const rx=state.receiver.state, receiving=rx.includes("Receiving"),fault=rx.includes("Fault");
  nav.innerHTML='<span class="toolbar-name">'+esc(state.station.name)+' · '+esc(state.station.id)+'</span><span class="toolbar-spacer"></span><button data-open="tools">Tools</button><button data-open="messages">Messages</button><button data-open="commands">Commands</button><button data-open="settings">Settings</button>';
  const indicators='<div class="indicators"><span><i class="led '+(fault?"amber":"green")+'"></i>System: '+(fault?"Mock fault":"Ready")+'</span><span><i class="led '+(receiving?"green":"")+'"></i>RX: '+esc(rx)+'</span><span><i class="led"></i>TX: Disabled</span><span><i class="led"></i>Network: Offline</span></div>';
  const radio=panel("Receiver",row("Device",state.receiver.backend)+row("Decoder","DSD-neo candidate")+row("Mode","DMR / FM")+row("Status",rx)+'<small>Signal indication (simulated)</small><div class="meter" aria-label="'+(receiving?"Simulated signal active":"No signal")+'">'+Array.from({length:20},(_,i)=>'<span class="'+(receiving&&i<13?"lit":"")+'"></span>').join("")+'</div><div class="actions">'+btn(receiving?"end_rx":"simulate_rx",receiving?"End demo RX":"Test RX")+btn("reset_rx","Reset")+'</div>');
  const tx=panel("Transmitter",row("Mode","Analogue FM")+row("Output","Disabled")+row("PTT","Not implemented")+'<div class="actions"><button disabled>Push to talk</button></div><small>RF output unavailable in simulation.</small>');
  const network=panel("Station network",row("Remote stations",String(state.network.peers.length))+row("Transport","Offline")+row("Latency","Not measured")+'<small>Voice networking not implemented.</small>');
  const msg=panel("Messages ("+state.messages.length+")",'<div class="mini-list">'+(state.messages.slice(0,4).map(m=>'<div class="mini-item"><small>'+esc(m.from)+' · '+displayTime(m.time)+'</small>'+esc(m.text)+'</div>').join("")||'<small>No messages received.</small>')+'</div>');
  const gps=panel("GPS reports ("+state.positions.length+")",'<div class="mini-list">'+(state.positions.slice(0,3).map(p=>'<div class="mini-item"><small>'+esc(p.radio)+' · '+displayTime(p.time)+'</small>'+esc(p.latitude)+', '+esc(p.longitude)+' (synthetic)</div>').join("")||'<small>No position reports.</small>')+'</div>');
  const map=panel("Network map",window.RadioMapPreview.render(state),"map-panel");
  const log=panel("Event log",'<div class="log-toolbar"><label for="filter">Show:</label><select id="filter">'+["All","RX","SMS","MESSAGE","GPS","MAP","FAULT","SYSTEM","SETTINGS"].map(v=>'<option '+(filter===v?"selected":"")+'>'+v+'</option>').join("")+'</select><span class="muted">'+state.events.length+' events</span></div>'+eventList(),"activity-panel");
  const recips=(state.stations||[]).filter(s=>s.id!==state.station.id);
  const curRecipient=recips.some(s=>s.id===recipient)?recipient:(recips[0]?recips[0].id:"");
  details("messages","Message centre — inbox / outbox",'<form id="compose"><label for="recipient">To station</label><select id="recipient" name="recipient">'+(recips.length?recips.map(s=>'<option value="'+esc(s.id)+'" '+(curRecipient===s.id?"selected":"")+'>'+esc(s.name)+(s.source==="fake"?" (fake)":"")+'</option>').join(""):'<option value="">No stations configured</option>')+'</select><label for="message-body">Message</label><textarea id="message-body" name="body" maxlength="500" required rows="3">'+esc(messageDraft)+'</textarea><div class="actions"><button type="submit">Save test message</button><button type="button" disabled>Send over IP</button><button type="button" disabled>Read out over FM</button><button type="button" disabled>Send DMR SMS</button></div><small>Local preview only. No live connection or RF output.</small></form><h3>Inbox</h3><div class="mini-list">'+(state.messages.map(m=>'<div class="mini-item"><small>'+esc(m.from)+' · '+displayTime(m.time)+'</small>'+esc(m.text)+'</div>').join("")||'<small>Empty</small>')+'</div><h3>Outbox</h3><div class="mini-list">'+((state.outbox||[]).map(m=>'<div class="mini-item"><small>To '+esc(m.to_name||m.to)+' · '+displayTime(m.time)+' · '+esc(m.status)+'</small>'+esc(m.text)+'</div>').join("")||'<small>Empty</small>')+'</div>');
  details("tools","Tools",'<div class="actions">'+btn("simulate_sms","Test SMS")+btn("simulate_gps","Test GPS")+btn("simulate_fault","Test fault")+'</div><small>These actions do not send RF.</small>')+details("commands","Commands",row("!test","Radio check")+row("!weather","Weather information")+row("!status","Gateway status")+'<small>Planned only. No commands execute.</small>')+details("settings","Settings",'<form id="rename"><label for="name">Station name</label><input id="name" name="name" maxlength="32" required value="'+esc(draft??state.station.name)+'"><div class="actions"><button type="submit">Apply</button></div><small>Saved locally by backend; standalone preview resets on reload.</small></form><h3>Station position</h3>'+(window.RadioMapPreview&&window.RadioMapPreview.positionForm?window.RadioMapPreview.positionForm(state):"")+'<small>Positions are stored locally and never shared or transmitted.</small>');
  main.innerHTML=indicators+'<div class="workspace"><div class="radio-column">'+radio+tx+network+'</div><div class="activity-column" id="activity">'+map+'<div class="lower-grid">'+log+'<div class="data-grid">'+msg+gps+'</div></div></div></div>';
  if(activeSection&&dialog.open)refreshDialog();
  const next=main.querySelector(".log-scroll");if(next)next.scrollTop=scroll;
  const target=focusId?document.getElementById(focusId):action&&!dialog.open?Array.from(main.querySelectorAll("[data-action]")).find(b=>b.dataset.action===action):null;
  if(target&&(!dialog.open||dialog.contains(target))){target.focus({preventScroll:true});if(selection&&typeof target.setSelectionRange==="function"){try{target.setSelectionRange(...selection)}catch{}}}
 }
 function refreshDialog(){
   const section=sections[activeSection];if(!section)return;
   const scroll=dialogBody.scrollTop;
   dialogTitle.textContent=section.title;dialogBody.innerHTML=section.body;dialogBody.scrollTop=scroll;
 }
 function openPanel(e){
   const b=e.target.closest("[data-open]");if(!b||!sections[b.dataset.open])return;
   activeSection=b.dataset.open;returnSection=activeSection;refreshDialog();
   if(!dialog.open)dialog.showModal();
   document.getElementById("section-close").focus();
 }
 nav.addEventListener("click",openPanel);
 document.getElementById("section-close").addEventListener("click",()=>dialog.close());
 dialog.addEventListener("close",()=>{activeSection=null;dialogBody.innerHTML="";const button=nav.querySelector('[data-open="'+returnSection+'"]');if(button)button.focus();returnSection=null;});
 async function handleClick(e){const b=e.target.closest("[data-action]");if(b){try{await provider.dispatch(b.dataset.action)}catch(err){alert(err.message)}}}
 function handleChange(e){if(e.target.id==="recipient"){recipient=e.target.value}else if(e.target.dataset.mapLayer){window.RadioMapPreview.setLayer(e.target.dataset.mapLayer,e.target.checked);render()}else if(e.target.id==="filter"){filter=e.target.value;render()}}
 function handleInput(e){if(e.target.id==="name")draft=e.target.value;else if(e.target.id==="message-body")messageDraft=e.target.value}
 async function handleSubmit(e){
   if(e.target.id==="compose"){e.preventDefault();const body=e.target.elements.body.value;const to=e.target.elements.recipient.value;messageDraft="";try{await provider.dispatch("compose_message",{to,body})}catch(err){messageDraft=body;render();alert(err.message)}}
   else if(e.target.id==="rename"){e.preventDefault();const name=new FormData(e.target).get("name");draft=null;try{await provider.dispatch("rename",{name})}catch(err){draft=name;render();alert(err.message)}}
 }
 for(const root of [main,dialogBody]){root.addEventListener("click",handleClick);root.addEventListener("change",handleChange);root.addEventListener("input",handleInput);root.addEventListener("submit",handleSubmit);}
 provider.subscribe(s=>{state=s;render()});provider.getState().then(s=>{state=s;render()}).catch(()=>{main.textContent="Waiting for local backend. Start Radio Bridge V2 to connect.";});
})();