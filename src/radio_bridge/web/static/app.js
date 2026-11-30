(function(){
 const provider=window.RadioProvider, main=document.querySelector("#main"),nav=document.querySelector("#nav");
 const sections=["Overview","Radio","Network","Messages","Map","Commands","Logs","Settings"];let page="Overview",state;
 const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
 const btn=(action,label)=>'<button data-action="'+action+'">'+label+'</button>';
 const panel=(title,body)=>'<section class="panel"><h2>'+title+'</h2>'+body+'</section>';
 const row=(k,v)=>'<div class="row"><span class="muted">'+esc(k)+'</span><span>'+esc(v)+'</span></div>';
 const eventList=(limit=100)=>'<div class="event-table"><div class="event-head"><span>Time</span><span>Type</span><span>Description</span></div>'+ (state.events.slice(0,limit).map(e=>'<div class="event"><time>'+esc(e.time)+'</time><span class="pill">'+esc(e.kind)+'</span><span>'+esc(e.text)+'</span></div>').join("")||'<div class="empty">No events.</div>')+'</div>';
 function render(){nav.innerHTML=sections.map(s=>'<button data-page="'+s+'" class="'+(page===s?'active':'')+'" '+(page===s?'aria-current="page"':'')+'>'+s+'</button>').join("");
 let body='<h1>'+page+'</h1><p class="muted">'+esc(state.station.name)+' · '+esc(state.station.id)+' · Simulation preview</p>';
 switch(page){
 case "Overview":body+='<div class="grid">'+panel("Receiver",'<div class="value '+(state.receiver.state.includes("Fault")?"warn":"good")+'">'+esc(state.receiver.state)+'</div><small>Mock RTL-SDR</small>')+panel("Transmitter",'<div class="value warn">Disabled</div><small>No RF output</small>')+panel("Network",'<div class="value">Offline</div><small>No real peers connected</small>')+panel("Messages",'<div class="value">'+state.messages.length+'</div><small>Synthetic inbox</small>')+panel("Positions",'<div class="value">'+state.positions.length+'</div><small>Synthetic reports</small>')+panel("Station",'<div class="value">'+esc(state.station.name)+'</div><small>Demo identity</small>')+'</div>'+panel("Test controls",'<div class="actions">'+btn("simulate_rx","Start demo RX")+btn("end_rx","End RX")+btn("simulate_sms","Demo SMS")+btn("simulate_gps","Demo GPS")+btn("simulate_fault","Demo fault")+'<button disabled>PTT disabled</button></div>')+'<br>'+panel("Recent activity",eventList(6));break;
 case "Radio":body+=panel("Receiver",row("Device","Mock RTL-SDR")+row("Decoder","DSD-neo candidate — not connected")+row("State",state.receiver.state)+'<div class="actions">'+btn("simulate_rx","Simulate RX")+btn("end_rx","End RX")+btn("reset_rx","Reset mock")+'</div>')+'<br>'+panel("Transmitter",row("Output","Disabled")+row("PTT","Not implemented")+'<button disabled>Enable RF</button>');break;
 case "Network":body+=panel("Station connections",row("Local ID",state.station.id)+row("Transport","Not connected")+'<div class="empty">Peer configuration and audio transport arrive in a later release.</div>');break;
 case "Messages":body+=panel("DMR inbox",btn("simulate_sms","Generate demo SMS")+state.messages.map(m=>'<div class="event"><small>'+esc(m.from)+' · '+esc(m.time)+'</small>'+esc(m.text)+'</div>').join(""));break;
 case "Map":body+=panel("Reported positions",'<div class="empty">Map integration pending. Only synthetic reports shown; no real GPS tracking.</div><div class="actions">'+btn("simulate_gps","Generate demo GPS")+'</div>'+state.positions.map(p=>'<div class="event"><small>'+esc(p.radio)+' · '+esc(p.time)+'</small>'+esc(p.latitude)+', '+esc(p.longitude)+' (synthetic)</div>').join(""));break;
 case "Commands":body+=panel("Command ideas",row("!test","Radio check")+row("!weather","Weather response")+row("!status","Gateway status")+'<small>Planned only. No commands execute or transmit.</small>');break;
 case "Logs":body+=panel("Event log",eventList());break;
 case "Settings":body+=panel("Station identity",'<form id="rename"><label for="name">Demo station name</label><input id="name" name="name" maxlength="32" required value="'+esc(state.station.name)+'"><div class="actions"><button type="submit">Apply demo name</button></div><small>In-memory only; reload resets changes.</small></form>'+row("Operating mode","Simulation")+row("RF output","Disabled"));break;
 }
 main.innerHTML=body;
 }
 nav.addEventListener("click",e=>{const b=e.target.closest("[data-page]");if(b){page=b.dataset.page;render();main.focus()}});
 main.addEventListener("click",async e=>{const b=e.target.closest("[data-action]");if(b)await provider.dispatch(b.dataset.action)});
 main.addEventListener("submit",async e=>{if(e.target.id==="rename"){e.preventDefault();try{await provider.dispatch("rename",{name:new FormData(e.target).get("name")})}catch(err){alert(err.message)}}});
 provider.subscribe(s=>{state=s;render()});provider.getState().then(s=>{state=s;render()});
})();