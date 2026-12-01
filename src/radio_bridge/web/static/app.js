(function(){
 const provider=window.RadioProvider, main=document.querySelector("#main"),nav=document.querySelector("#nav");
 let state,filter="All",draft=null,messageDraft="",recipient="",sections={};
 let peerDraft={},peerBody="",peerTarget="";
 const windows=window.RadioWindows;
 const cleared={events:new Set(),messages:new Set()};
 const recordKey=r=>JSON.stringify([r.id,r.time,r.kind,r.from,r.radio,r.text,r.latitude,r.longitude]);
 const records=category=>category==="events"?window.RadioEventView.rows(state):(state[category]||[]);
 const visible=category=>records(category).filter(r=>!cleared[category].has(recordKey(r)));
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
 const tabbed=items=>'<div class="rb-window-tabs" role="group" aria-label="Window sections">'+items.map(([label],i)=>'<button type="button" data-window-tab="'+i+'" aria-pressed="'+(i===0)+'">'+esc(label)+'</button>').join("")+'</div><div class="rb-tab-content">'+items.map(([,body],i)=>'<section class="rb-tab-page" data-window-page="'+i+'" '+(i?'hidden':'')+'>'+body+'</section>').join("")+'</div>';
 const details=(id,title,body)=>{sections[id]={title,get body(){return typeof body==="function"?body():body;}};return "";};
 const netSettings=peers=>'<div class="mini-list">'+(peers.map(p=>'<div class="mini-item"><small>'+esc(p.name)+(p.auto?' (auto)':'')+' · '+esc(p.host)+':'+esc(p.port)+' · '+(p.verified?"verified":"unverified")+'</small><span class="pill">'+esc(p.status)+'</span>'+(p.detail?' <small>'+esc(p.detail)+'</small>':'')+'<div class="actions"><button data-action="verify_peer" data-fingerprint="'+esc(p.fingerprint||"")+'" data-peer="'+esc(p.id)+'" '+(p.fingerprint?'':'disabled')+'>'+(p.verified?"Fingerprint verified":"Verify fingerprint")+'</button><button data-action="set_peer_enabled" data-peer="'+esc(p.id)+'" data-enabled="'+(p.enabled?'false':'true')+'">'+(p.enabled?'Disable':'Enable')+'</button><button data-action="remove_peer" data-peer="'+esc(p.id)+'">Remove</button></div></div>').join("")||'<small>No peers configured.</small>')+ '</div>';
 const netAdd=()=>'<form id="net-add"><label for="peer-name">Peer name</label><input id="peer-name" name="name" maxlength="32" required value="'+esc(peerDraft.name||"")+'"><label for="peer-host">Host (loopback or private LAN)</label><input id="peer-host" name="host" required value="'+esc(peerDraft.host||"127.0.0.1")+'"><label for="peer-port">Control port</label><input id="peer-port" name="port" type="text" inputmode="numeric" pattern="[0-9]*" maxlength="5" required value="'+esc(peerDraft.port||"")+'"><label for="peer-fingerprint">Fingerprint (optional, 64 hex)</label><input id="peer-fingerprint" name="fingerprint" pattern="[0-9a-fA-F]{64}" value="'+esc(peerDraft.fingerprint||"")+'"><div class="actions"><button type="submit">Add peer</button></div><small>Both instances need separate data directories and ports. Fingerprints are learned on first connection (TOFU) and shown for verification.</small></form>';
 const peerForm=s=>{const net0=s.network||{},conn=(net0.peers||[]).filter(p=>p.status==="connected"),transport=conn[0]?conn[0].id:"",via=conn.length?(net0.via||[]).filter(v=>!conn.some(p=>p.remote_id===v.id)):[],choices=conn.map(p=>["p:"+p.id,p.name]).concat(via.map(v=>["t:"+transport+":"+v.id,v.name+" (via hub)"])),cur=choices.some(c=>c[0]===peerTarget)?peerTarget:(choices[0]?choices[0][0]:"");return '<form id="peer-msg"><label for="peer-target">Connected peer</label><select id="peer-target" name="peer" '+(conn.length?'':'disabled')+'>'+(choices.length?choices.map(c=>'<option value="'+esc(c[0])+'" '+(cur===c[0]?'selected':'')+'>'+esc(c[1])+'</option>').join(''):'<option value="">No reachable stations</option>')+'</select><label for="peer-body">Message</label><textarea id="peer-body" name="body" maxlength="500" required rows="2" '+(conn.length?'':'disabled')+'>'+esc(peerBody)+'</textarea><div class="actions"><button type="submit" '+(conn.length?'':'disabled')+'>Send over peer link</button></div><small>Test-only (CR-20261130-peer-text-smoke): text rides the authenticated control link. No delivery receipt, retry or offline queue; RF unaffected.</small></form>'};
 const discoveredList=(configured,found)=>{const known=new Set(configured.map(p=>p.host+":"+p.port));const fresh=(found||[]).filter(d=>!known.has(d.host+":"+d.port));return '<div class="mini-list">'+(fresh.map(d=>'<div class="mini-item"><small>'+esc(d.name)+' · '+esc(d.host)+':'+esc(d.port)+' · '+esc(d.station_id)+'</small><span class="pill">auto-add</span></div>').join("")||'<small>No peers discovered yet. Discovery is LAN-only (UDP 8767) and starts when networking is enabled.</small>')+'</div>'};
 const eventList=()=>'<div class="event-table log-scroll"><div class="event-head"><span>Time</span><span>Type</span><span>Description</span></div>'+ (visible("events").filter(e=>filter==="All"||e.kind===filter).map(e=>'<div class="event'+(e.kind==="GPS"?" gps-event":"")+'">'+displayTime(e.time)+'<span class="pill">'+esc(e.kind)+'</span><span>'+esc(e.text)+'</span></div>').join("")||'<div class="empty">No matching events.</div>')+'</div>';
 function render(force){
  const focused=document.activeElement;
  if(!force&&focused&&(focused.tagName==="INPUT"||focused.tagName==="TEXTAREA"||focused.tagName==="SELECT")){return;}
  const previous=main.querySelector(".log-scroll"),scroll=previous?previous.scrollTop:0;
  const active=document.activeElement, focusId=active&&main.contains(active)?active.id:null, action=active&&main.contains(active)?active.dataset.action:null;
  const selection=active&&typeof active.selectionStart==="number"?[active.selectionStart,active.selectionEnd]:null;
  const rx=state.receiver.state, receiving=rx.includes("Receiving"),fault=rx.includes("Fault");
  const net=state.network||{state:"Disabled",port:null,bind:null,peers:[]},netPeers=net.peers||[],netUp=net.state==="Listening",netAddr=(net.bind||"127.0.0.1")+":"+(net.port||"");
  const netConnected=netPeers.some(p=>p.status==="connected");
  nav.innerHTML='<span class="toolbar-name">'+esc(state.station.name)+' · '+esc(state.station.id)+'</span><span class="toolbar-spacer"></span><button data-open="tools">Tools</button><button data-open="messages">Messages</button><button data-open="commands">Commands</button><button data-open="peers">Server / Peers</button><button data-open="settings">Settings</button>';
  const indicators='<div class="indicators"><span><i class="led '+(fault?"amber":"green")+'"></i>System: '+(fault?"Mock fault":"Ready")+'</span><span><i class="led '+(receiving?"green":"")+'"></i>RX: '+esc(rx)+'</span><span><i class="led"></i>TX: Disabled</span><span><i class="led '+(netConnected?"green":(netUp?"amber":""))+'"></i>Network: '+(netUp?(netConnected?"Linked":"Listening"):"Disabled")+'</span></div>';
  const radio=panel("Receiver",row("Device",state.receiver.backend)+row("Decoder","DSD-neo candidate")+row("Mode","DMR / FM")+row("Status",rx)+'<small>Signal indication (simulated)</small><div class="meter" aria-label="'+(receiving?"Simulated signal active":"No signal")+'">'+Array.from({length:20},(_,i)=>'<span class="'+(receiving&&i<13?"lit":"")+'"></span>').join("")+'</div><div class="actions">'+btn(receiving?"end_rx":"simulate_rx",receiving?"End demo RX":"Test RX")+btn("reset_rx","Reset")+'</div>');
  const tx=panel("Transmitter",row("Mode","Analogue FM")+row("Output","Disabled")+row("PTT","Not implemented")+'<div class="actions"><button disabled>Push to talk</button></div><small>RF output unavailable in simulation.</small>');
  const netStatusText=p=>esc(p.status)+(p.observed?" · seen "+esc(p.observed):"")+(p.remote_name?" · "+esc(p.remote_name):"")+(p.remote_id?" · "+esc(p.remote_id):"")+(p.latency_ms!=null?" · "+esc(p.latency_ms)+" ms":"")+(p.detail?" · "+esc(p.detail):"");
  const network=panel("Station network",row("State",netUp?"Listening on "+netAddr:"Disabled (launch with --net-port)")+row("Online",netPeers.filter(p=>p.status==="connected").length+" / "+netPeers.length+" configured")+'<div class="mini-list">'+(netPeers.map(p=>'<div class="mini-item"><small><i class="led '+(p.status==="connected"?"green":"")+'"></i>'+esc(p.name)+'</small>'+netStatusText(p)+'</div>').join("")||'<small>No peers configured.</small>')+'</div><div class="actions"><button data-open="peers">Manage peers</button></div><small>Authenticated TLS control links (loopback or private LAN). RF TX remains disabled.</small>');
  const msg=panel('Quick chat <button type="button" class="panel-clear" data-open="messages">Open</button>','<div id="rb-quick-chat"></div>',"quick-chat-panel","messages");

  const map=panel("Network map",window.RadioMapPreview.render(state),"map-panel");
  const log=panel("Event log",'<div class="log-toolbar"><label for="filter">Show:</label><select id="filter">'+["All","RX","SMS","MESSAGE","GPS","MAP","FAULT","NETWORK","SYSTEM","SETTINGS"].map(v=>'<option '+(filter===v?"selected":"")+'>'+v+'</option>').join("")+'</select><span class="muted">'+visible("events").length+' events</span></div>'+eventList(),"activity-panel","events");
  const recips=(state.stations||[]).filter(s=>s.id!==state.station.id);
  const curRecipient=recips.some(s=>s.id===recipient)?recipient:(recips[0]?recips[0].id:"");
  details("messages","Message Centre",'<div id="rb-chat-mount"></div>');
  details("tools","Tools",'<div class="actions">'+btn("simulate_sms","Test SMS")+btn("simulate_gps","Test GPS")+btn("simulate_fault","Test fault")+'</div><small>These actions do not send RF.</small><h3>Local test draft</h3>'+'<form id="compose"><label for="recipient">To station</label><select id="recipient" name="recipient">'+(recips.length?recips.map(s=>'<option value="'+esc(s.id)+'" '+(curRecipient===s.id?"selected":"")+'>'+esc(s.name)+(s.source==="fake"?" (fake)":"")+'</option>').join(""):'<option value="">No stations configured</option>')+'</select><label for="message-body">Message</label><textarea id="message-body" name="body" maxlength="500" required rows="3">'+esc(messageDraft)+'</textarea><div class="actions"><button type="submit">Save test message</button><button type="button" disabled>Send over IP</button><button type="button" disabled>Read out over FM</button><button type="button" disabled>Send DMR SMS</button></div><small>Local preview only. No live connection or RF output.</small></form>')+details("commands","Commands",row("!test","Radio check")+row("!weather","Weather information")+row("!status","Gateway status")+'<small>Planned only. No commands execute.</small>')+details("peers","Server / Peers",()=>tabbed([["Overview",'<h3>Server</h3>'+row("State",netUp?"Listening on "+netAddr:"Disabled (launch with --net-port)")+row("Station",state.station.name+" · "+state.station.id)+(net.wan_direct&&net.wan_direct.enabled?row("WAN direct",net.wan_direct.mapped?("UPnP mapped — "+(net.wan_direct.external_ip||"?")+":"+net.wan_direct.port):("not mapped — "+(net.wan_direct.error||"unknown"))):"")+(net.observed?row("Seen by hub",net.observed.ip+":"+net.observed.port):"")+(net.stun&&net.stun.enabled?row("STUN",net.stun.error?("error — "+net.stun.error):((net.stun.external_ip||"?")+":"+net.stun.external_port+" — "+net.stun.nat_type)):"")+'<div class="mini-item"><small>Local TLS fingerprint — share with the other operator when pinning</small><span class="fingerprint">'+esc(net.local_fingerprint||"Not generated yet")+'</span>'+(net.local_fingerprint?'<div class="actions"><button data-copy="'+esc(net.local_fingerprint)+'">Copy fingerprint</button></div>':'')+'</div>'+'<small>Public peers are always allowed in these development builds. An inbound peer with no pinned fingerprint is adopted on first contact and listed as unverified</small><h3>Voice relay</h3><label class="auto-row"><input type="checkbox" id="voice-relay-proxy" disabled>Allow voice relay</label><small>Available while PC voice is enabled. Same existing relay setting; no automatic forwarding.</small>'],["Connections",'<h3>Peers</h3>'+netSettings(netPeers)],["Add peer",netAdd()],["Discovery",'<h3>Discovered on LAN</h3><small>Discovered peers are added and challenged automatically. Remove one to stop it for this session.</small>'+discoveredList(netPeers,net.discovered)+'<small>Available: opt-in UPnP mapping (--wan-direct), STUN lookup, public peers, direct endpoints and one-hop relay. Not implemented: ICE/hole punching, directory server.</small>']]))+details("settings","Settings",()=>tabbed([["General",window.RadioUISettings.html()+'<form id="rename"><label for="name">Station name</label><input id="name" name="name" maxlength="32" required value="'+esc(draft??state.station.name)+'"><div class="actions"><button type="submit">Apply</button></div><small>Saved locally by backend; standalone preview resets on reload.</small></form>'],["Position",'<h3>Station position</h3>'+(window.RadioMapPreview&&window.RadioMapPreview.positionForm?window.RadioMapPreview.positionForm(state):"")+'<small>Positions are stored locally and never shared or transmitted.</small>'],["Map appearance",window.RadioMapAppearance.html()],["Audio",window.RadioAudioDevices?window.RadioAudioDevices.html():"Audio device controls unavailable."]]));
  const layout=indicators+'<div class="workspace"><div class="radio-column"><div class="radio-detail">'+radio+tx+network+'</div></div>'+splitter("radio","x","Resize radio column")+'<div class="activity-column" id="activity">'+map+splitter("map","y","Resize map and activity")+'<div class="lower-grid">'+log+splitter("log","x","Resize event log and quick chat")+'<div class="data-grid">'+msg+'</div></div></div></div>';
  const column=main.querySelector(".radio-column");
  if(!column||!main.querySelector(".radio-detail")){
    main.innerHTML=layout;
    // The horizontal PC voice bar stays outside main, in its original position.
  }else{
    // Preserve the live voice element (and its pointer capture) across polling.
    const template=document.createElement("template");template.innerHTML=layout;
    main.querySelector(".indicators").replaceWith(template.content.querySelector(".indicators"));
    column.querySelector(".radio-detail").replaceWith(template.content.querySelector(".radio-detail"));
    const oldActivity=main.querySelector(".activity-column"),nextActivity=template.content.querySelector(".activity-column");
    // Keep the quick chat panel and splitter nodes mounted; replacing the
    // history's ancestor during polling resets its scroll and keyboard focus.
    for(const selector of [".map-panel",".activity-panel"]){
      const before=oldActivity.querySelector(selector),after=nextActivity.querySelector(selector);
      if(before&&after)before.replaceWith(after);
    }
    oldActivity.querySelector(".quick-chat-panel .panel-heading").replaceWith(nextActivity.querySelector(".quick-chat-panel .panel-heading"));
  }
  window.RadioChat?.setPreviewHidden(cleared.messages);
  window.RadioChat?.paint();
  windows.refreshAll(sections);
  const next=main.querySelector(".log-scroll");if(next)next.scrollTop=scroll;
  const target=focusId?document.getElementById(focusId):action?Array.from(main.querySelectorAll("[data-action]")).find(b=>b.dataset.action===action):null;
  if(target&&main.contains(target)){target.focus({preventScroll:true});if(selection&&typeof target.setSelectionRange==="function"){try{target.setSelectionRange(...selection)}catch{}}}
 }
 nav.addEventListener("click",e=>{
   const b=e.target.closest("[data-open]");if(!b||!sections[b.dataset.open])return;
   windows.toggle(b.dataset.open,sections[b.dataset.open]);
 });
 async function handleClick(e){
   const opener=e.target.closest("[data-open]");if(opener&&sections[opener.dataset.open]){windows.toggle(opener.dataset.open,sections[opener.dataset.open]);return;}
   const c=e.target.closest("[data-clear-view],[data-restore-view]");
   if(c){const category=c.dataset.clearView||c.dataset.restoreView;if(!Object.hasOwn(cleared,category))return;
     if(c.dataset.clearView){for(const r of records(category))cleared[category].add(recordKey(r));}
     else cleared[category].clear();
     render();return;}
   const cp=e.target.closest("[data-copy]");if(cp){try{await navigator.clipboard.writeText(cp.dataset.copy);cp.textContent="Copied"}catch(err){alert("Could not copy; select the fingerprint text instead.")}return}
   const b=e.target.closest("[data-action]");if(b){let action=b.dataset.action;let payload=undefined;if(action==="add_discovered"){action="add_peer";payload={name:b.dataset.name,host:b.dataset.host,port:Number(b.dataset.port),fingerprint:b.dataset.fingerprint}}else if(b.dataset.peer){payload={peer_id:b.dataset.peer};if(action==="set_peer_enabled")payload.enabled=b.dataset.enabled==="true";if(action==="verify_peer"){const fp=b.dataset.fingerprint;if(!fp||!window.confirm("Compare this pinned fingerprint with the other operator’s local TLS fingerprint:\n\n"+fp+"\\n\\nDo they match exactly?"))return;}}try{await provider.dispatch(action,payload)}catch(err){alert(err.message)}}}
 function handleChange(e){if(e.target.id==="recipient"){recipient=e.target.value}else if(e.target.id==="peer-target"){peerTarget=e.target.value}else if(e.target.dataset.mapLayer){window.RadioMapPreview.setLayer(e.target.dataset.mapLayer,e.target.checked);render(true)}else if(e.target.id==="filter"){filter=e.target.value;render(true)}}
 function handleInput(e){if(e.target.id==="name")draft=e.target.value;else if(e.target.id==="message-body")messageDraft=e.target.value;else if(e.target.id==="peer-body")peerBody=e.target.value;else if(e.target.id==="peer-name")peerDraft.name=e.target.value;else if(e.target.id==="peer-host")peerDraft.host=e.target.value;else if(e.target.id==="peer-port")peerDraft.port=e.target.value;else if(e.target.id==="peer-fingerprint")peerDraft.fingerprint=e.target.value}
 async function handleSubmit(e){
   if(e.target.id==="compose"){e.preventDefault();const body=e.target.elements.body.value;const to=e.target.elements.recipient.value;messageDraft="";try{await provider.dispatch("compose_message",{to,body})}catch(err){messageDraft=body;render();alert(err.message)}}
   else if(e.target.id==="rename"){e.preventDefault();const name=new FormData(e.target).get("name");draft=null;try{await provider.dispatch("rename",{name})}catch(err){draft=name;render();alert(err.message)}}
    else if(e.target.id==="net-add"){e.preventDefault();const f=new FormData(e.target);const fp=String(f.get("fingerprint")||"").trim();const payload={name:f.get("name"),host:f.get("host"),port:Number(f.get("port"))};if(fp)payload.fingerprint=fp;try{await provider.dispatch("add_peer",payload);peerDraft={};render()}catch(err){alert(err.message)}}
    else if(e.target.id==="peer-msg"){e.preventDefault();const body=peerBody,val=e.target.elements.peer.value,parts=val.split(":"),payload=val.startsWith("t:")?{peer_id:parts[1],to:parts[2],body}:{peer_id:val.slice(2),body};try{await provider.dispatch("send_peer_message",payload);peerBody=""}catch(err){peerBody=e.target.elements.body.value;alert(err.message)}}
 }
 for(const root of [main,windows.host]){root.addEventListener("click",handleClick);root.addEventListener("change",handleChange);root.addEventListener("input",handleInput);root.addEventListener("submit",handleSubmit);}
 function pruneCleared(){for(const category of Object.keys(cleared)){const retained=new Set(records(category).map(recordKey));for(const key of cleared[category])if(!retained.has(key))cleared[category].delete(key);}}
 const splitDefs={radio:["--rb-radio-pct","x",15,45],map:["--rb-map-pct","y",35,90],log:["--rb-log-pct","x",35,80]};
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
 provider.subscribe(s=>{state=s;pruneCleared();window.RadioChat?.update(s);render()});provider.getState().then(s=>{state=s;window.RadioChat?.update(s);render()}).catch(err=>{console.error("state load failed",err);main.textContent="Waiting for local backend. Start Radio Bridge V2 to connect.";});
})();