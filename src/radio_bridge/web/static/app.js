(function(){
 const provider=window.RadioProvider, main=document.querySelector("#main"),nav=document.querySelector("#nav");
 let state,filter="All",opened=new Set(),draft=null;
 const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
 const btn=(action,label)=>'<button data-action="'+action+'">'+label+'</button>';
 const panel=(title,body,cls="")=>'<section class="panel '+cls+'"><h2>'+title+'</h2>'+body+'</section>';
 const row=(k,v)=>'<div class="row"><span class="muted">'+esc(k)+'</span><span>'+esc(v)+'</span></div>';
 const details=(id,title,body)=>'<details id="'+id+'" '+(opened.has(id)?"open":"")+'><summary>'+title+'</summary><div class="detail-body">'+body+'</div></details>';
 const eventList=()=>'<div class="event-table log-scroll"><div class="event-head"><span>Time</span><span>Type</span><span>Description</span></div>'+ (state.events.filter(e=>filter==="All"||e.kind===filter).map(e=>'<div class="event"><time>'+esc(e.time)+'</time><span class="pill">'+esc(e.kind)+'</span><span>'+esc(e.text)+'</span></div>').join("")||'<div class="empty">No matching events.</div>')+'</div>';
 function render(){
  const previous=main.querySelector(".log-scroll"),scroll=previous?previous.scrollTop:0;
  const active=document.activeElement, focusId=active&&main.contains(active)?active.id:null, action=active&&main.contains(active)?active.dataset.action:null;
  const rx=state.receiver.state, receiving=rx.includes("Receiving"),fault=rx.includes("Fault");
  nav.innerHTML='<span class="toolbar-name">'+esc(state.station.name)+' · '+esc(state.station.id)+'</span><span class="toolbar-spacer"></span><a href="#activity">Activity</a><a href="#extras">Tools &amp; settings</a>';
  const indicators='<div class="indicators"><span><i class="led '+(fault?"amber":"green")+'"></i>System: '+(fault?"Mock fault":"Ready")+'</span><span><i class="led '+(receiving?"green":"")+'"></i>RX: '+esc(rx)+'</span><span><i class="led"></i>TX: Disabled</span><span><i class="led"></i>Network: Offline</span></div>';
  const radio=panel("Receiver",row("Device",state.receiver.backend)+row("Decoder","DSD-neo candidate")+row("Mode","DMR / FM")+row("Status",rx)+'<small>Signal indication (simulated)</small><div class="meter" aria-label="'+(receiving?"Simulated signal active":"No signal")+'">'+Array.from({length:20},(_,i)=>'<span class="'+(receiving&&i<13?"lit":"")+'"></span>').join("")+'</div><div class="actions">'+btn(receiving?"end_rx":"simulate_rx",receiving?"End demo RX":"Test RX")+btn("reset_rx","Reset")+'</div>');
  const tx=panel("Transmitter",row("Mode","Analogue FM")+row("Output","Disabled")+row("PTT","Not implemented")+'<div class="actions"><button disabled>Push to talk</button></div><small>RF output unavailable in simulation.</small>');
  const network=panel("Station network",row("Local station",state.station.name)+row("Remote stations",String(state.network.peers.length))+row("Transport","Offline")+row("Latency","Not measured")+'<small>Voice networking not implemented.</small>');
  const msg=panel("DMR messages ("+state.messages.length+")",'<div class="mini-list">'+(state.messages.slice(0,4).map(m=>'<div class="mini-item"><small>'+esc(m.from)+' · '+esc(m.time)+'</small>'+esc(m.text)+'</div>').join("")||'<small>No messages received.</small>')+'</div>');
  const gps=panel("GPS reports ("+state.positions.length+")",'<div class="mini-list">'+(state.positions.slice(0,3).map(p=>'<div class="mini-item"><small>'+esc(p.radio)+' · '+esc(p.time)+'</small>'+esc(p.latitude)+', '+esc(p.longitude)+' (synthetic)</div>').join("")||'<small>No position reports.</small>')+'</div>');
  const map=panel("Network map",window.RadioMapPreview.render(state),"map-panel");
  const log=panel("Event log",'<div class="log-toolbar"><label for="filter">Show:</label><select id="filter">'+["All","RX","SMS","GPS","FAULT","SYSTEM","SETTINGS"].map(v=>'<option '+(filter===v?"selected":"")+'>'+v+'</option>').join("")+'</select><span class="muted">'+state.events.length+' events</span></div>'+eventList(),"activity-panel");
  const extras=details("tools","Simulation tools",'<div class="actions">'+btn("simulate_sms","Test SMS")+btn("simulate_gps","Test GPS")+btn("simulate_fault","Test fault")+'</div><small>These actions do not send RF.</small>')+details("map","Map / coverage",'<div class="empty">Map integration pending. GPS reports above are synthetic.</div>')+details("commands","Commands",row("!test","Radio check")+row("!weather","Weather information")+row("!status","Gateway status")+'<small>Planned only. No commands execute.</small>')+details("settings","Settings",'<form id="rename"><label for="name">Demo station name</label><input id="name" name="name" maxlength="32" required value="'+esc(draft??state.station.name)+'"><div class="actions"><button type="submit">Apply</button></div><small>Changes reset on reload.</small></form>');
  main.innerHTML=indicators+'<div class="workspace"><div class="radio-column">'+radio+tx+network+'</div><div class="activity-column" id="activity">'+map+'<div class="data-grid">'+msg+gps+'</div></div></div><div class="full-log">'+log+'</div><div id="extras" class="extras">'+extras+'</div>';
  main.querySelectorAll("details").forEach(el=>el.addEventListener("toggle",()=>{if(el.open)opened.add(el.id);else opened.delete(el.id)}));
  const next=main.querySelector(".log-scroll");if(next)next.scrollTop=scroll;
  const target=focusId?document.getElementById(focusId):action?Array.from(main.querySelectorAll("[data-action]")).find(b=>b.dataset.action===action):null;if(target)target.focus({preventScroll:true});
 }
 main.addEventListener("click",async e=>{const b=e.target.closest("[data-action]");if(b)await provider.dispatch(b.dataset.action)});
 main.addEventListener("change",e=>{if(e.target.dataset.mapLayer){window.RadioMapPreview.setLayer(e.target.dataset.mapLayer,e.target.checked);render()}else if(e.target.id==="filter"){filter=e.target.value;render()}});
 main.addEventListener("input",e=>{if(e.target.id==="name")draft=e.target.value});
 main.addEventListener("submit",async e=>{if(e.target.id==="rename"){e.preventDefault();try{const name=new FormData(e.target).get("name");await provider.dispatch("rename",{name});draft=null}catch(err){alert(err.message)}}});
 provider.subscribe(s=>{state=s;render()});provider.getState().then(s=>{state=s;render()});
})();