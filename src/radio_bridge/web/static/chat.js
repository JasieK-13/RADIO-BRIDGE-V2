/* Presentation only. Existing provider is the only sender. No broadcast fan-out. */
(function(){
 "use strict";
 const ALL="all",LOCAL="local",UNKNOWN="unknown";
 const station=id=>"station:"+id, configured=id=>"peer:"+id;
 const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
 const isIncoming=m=>m.transport==="peer (test)"||m.transport==="peer relay (test)";
 const isOutgoing=m=>String(m.status||"").startsWith("Queued to peer link");
 const stamp=m=>{const d=new Date(m.time);return Number.isFinite(d.getTime())?d.toLocaleString(undefined,{month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"}):String(m.time||"");};
 const msgKey=(m,dir)=>JSON.stringify([dir,m.id,m.time,m.from_id,m.to,m.text]);
 function model(s){
   const groups=new Map(),net=s.network||{},peers=net.peers||[],connected=peers.filter(p=>p.status==="connected"),byPeer=new Map();
   function ensure(key,name){if(!groups.has(key))groups.set(key,{key,name,route:null,records:[],online:false});return groups.get(key);}
   ensure(ALL,"All stations");ensure(LOCAL,"Local / simulated");ensure(UNKNOWN,"Unassigned history");
   for(const p of peers){
     const key=p.remote_id?station(p.remote_id):configured(p.id),g=ensure(key,p.name||p.remote_name||p.id);
     byPeer.set(p.id,key);
     if(p.status==="connected"){g.online=true;g.route={peer_id:p.id};}
   }
   for(const v of net.via||[]){
     if(!v.id||v.id===s.station?.id)continue;
     const g=ensure(station(v.id),v.name||v.id);
     // Current API advertises a flattened via list. Only a single connected
     // link makes the relay choice unambiguous. Never guess among hubs.
     if(!g.route&&connected.length===1){g.online=true;g.route={peer_id:connected[0].id,to:v.id};}
   }
   for(const m of s.messages||[]){
     const live=isIncoming(m),key=live?(m.from_id?station(m.from_id):UNKNOWN):LOCAL;
     ensure(key,m.from||m.from_id||"Unknown sender").records.push({...m,dir:"rx",key:msgKey(m,"rx")});
   }
   for(const m of s.outbox||[]){
     const live=isOutgoing(m),key=live?(byPeer.get(m.to)||(groups.has(station(m.to))?station(m.to):UNKNOWN)):LOCAL;
     ensure(key,m.to_name||m.to||"Unknown recipient").records.push({...m,dir:"tx",key:msgKey(m,"tx")});
   }
   for(const g of groups.values())g.records.sort((a,b)=>String(a.time||"").localeCompare(String(b.time||"")));
   return groups;
 }
 const drafts=new Map(),seen=new Set(),unread=new Map(),pending=new Set();
 let previewHidden=new Set();
 const previewKey=r=>JSON.stringify([r.id,r.time,r.kind,r.from,r.radio,r.text,r.latitude,r.longitude]);
 let state=null,groups=new Map(),selected=ALL,quick=ALL,search="",initialized=false,error="";
 function syncRelay(){const original=document.getElementById("voice-relay"),proxy=document.getElementById("voice-relay-proxy");if(original&&proxy){proxy.checked=original.checked;proxy.disabled=original.disabled;}}
 const get=k=>groups.get(k)||{key:k,name:"Unavailable station",records:[],route:null,online:false};
 function update(s){
   state=s;groups=model(s);
   const opened=!!document.getElementById("rb-chat-mount");
   for(const [key,g] of groups){
     for(const m of g.records){if(!seen.has(m.key)&&initialized&&m.dir==="rx"&&key!==LOCAL&&!(opened&&selected===key))unread.set(key,(unread.get(key)||0)+1);seen.add(m.key);}
   }
   // History is bounded by the backend. Keep seen state bounded as well.
   if(seen.size>4000){seen.clear();for(const g of groups.values())for(const m of g.records)seen.add(m.key);}
   initialized=true;
   if(!groups.has(selected))selected=ALL;
   if(!groups.has(quick))quick=ALL;
   paint();
 }
 function unreadTotal(){return [...unread.values()].reduce((a,b)=>a+b,0);}
 function select(k){if(!groups.has(k))return;selected=k;unread.delete(k);error="";paint(true);}
 function sidebar(){
   const values=[...groups.values()].filter(g=>g.key!==LOCAL&&g.key!==UNKNOWN&&g.key!==ALL)
      .sort((a,b)=>Number(b.online)-Number(a.online)||a.name.localeCompare(b.name));
   const special=[get(ALL),...values.filter(g=>g.name.toLowerCase().includes(search.toLowerCase())),get(LOCAL)];
   if(get(UNKNOWN).records.length)special.push(get(UNKNOWN));
   return special.map(g=>{const last=g.records[g.records.length-1],n=unread.get(g.key)||0;
     return '<button type="button" class="chat-station" data-chat-select="'+esc(g.key)+'" aria-pressed="'+(selected===g.key)+'"><span class="chat-station-top"><i class="led '+(g.online?"green":"")+'"></i><strong>'+esc(g.name)+'</strong>'+(n?'<b class="chat-unread">'+n+'</b>':'')+'</span><small>'+esc(g.key===ALL?"Network-wide — pending":last?last.text:g.online?"Connected":"No recent messages")+'</small></button>';}).join("");
 }
 function history(g){
   if(g.key===ALL)return '<div class="chat-empty"><strong>Network-wide chat</strong><p>Not available in this networking version. Private conversations are available below.</p></div>';
   if(!g.records.length)return '<div class="chat-empty">No messages in the available history.</div>';
   return g.records.map(m=>'<div class="chat-record '+(m.dir==="tx"?"outgoing":"incoming")+'"><div class="chat-meta">'+esc(m.dir==="tx"?(g.key===UNKNOWN||g.key===LOCAL?"You → "+(m.to_name||m.to||"Unknown"):"You"):m.from||g.name)+' · '+esc(stamp(m))+'</div><div class="chat-bubble">'+esc(m.text)+'</div><small>'+esc(m.dir==="tx"?m.status||"Local record":m.transport||"Local / simulated")+'</small></div>').join("");
 }
 function shell(root){
   root.innerHTML='<div class="chat-sidebar"><div class="chat-sidebar-head"><strong>Conversations</strong><input id="chat-search" placeholder="Find station…" aria-label="Find station"></div><div class="chat-stations"></div></div><div class="chat-conversation"><div class="chat-header"></div><div class="chat-history" role="log" aria-label="Conversation history"></div><form class="chat-compose" data-chat-form="full"><textarea rows="2" maxlength="500" name="body" placeholder="Write a message…" aria-label="Message"></textarea><div class="chat-compose-row"><small class="chat-count"></small><small class="chat-note"></small><button type="submit">Send</button></div></form></div>';
   root.classList.add("rb-chat");
 }
 function quickHistory(records,g,key,hidden){
   const rows=records.filter(m=>m.dir!=="rx"||!hidden.has(previewKey(m))).slice(-12);
   const context=key===ALL?'<small class="quick-context">Recent private activity · not a group chat</small>':"";
   return context+(rows.length?rows.map(m=>'<div class="quick-line '+(m.dir==="tx"?"outgoing":"incoming")+'"><small>'+esc(m.dir==="tx"?"You → "+(m.conversation||g.name):m.from||g.name)+' · '+esc(stamp(m))+'</small><span>'+esc(m.text)+'</span></div>').join(""):'<div class="quick-empty">No messages in this view.</div>');
 }
 function quickShell(root){
   root.innerHTML='<form data-chat-form="quick" class="quick-chat"><select name="station" aria-label="Quick message destination"></select><div class="quick-preview" role="log" aria-label="Recent messages"></div><div class="quick-compose"><input name="body" maxlength="500" placeholder="Quick message…" aria-label="Quick message"><button type="submit">Send</button></div><small class="chat-note"></small></form>';
 }
 function syncComposer(form,g,key,force){
   const field=form.elements.body,btn=form.querySelector('button[type="submit"]');
   const val=drafts.get(key)||"";
   if(force||document.activeElement!==field)field.value=val;
   field.disabled=!g.route;
   btn.disabled=!g.route||pending.has(key)||!val.trim();
   const count=form.querySelector(".chat-count");if(count)count.textContent=val.length+"/500";
   const note=form.querySelector(".chat-note");if(note)note.textContent=key===ALL?"Broadcast pending":key===LOCAL||key===UNKNOWN?"History only":!g.route?"Offline or route unavailable":pending.has(key)?"Queuing…":"No delivery receipt";
 }
 function paint(force=false){
   syncRelay();if(!state)return;
   const root=document.getElementById("rb-chat-mount");
   if(root){
     const fresh=!root.querySelector(".chat-sidebar");if(fresh)shell(root);
     const searchBox=root.querySelector("#chat-search");if(document.activeElement!==searchBox)searchBox.value=search;
     const list=root.querySelector(".chat-stations"),sidebarHtml=sidebar();
     if(list.dataset.html!==sidebarHtml){const pos=list.scrollTop;list.innerHTML=sidebarHtml;list.dataset.html=sidebarHtml;list.scrollTop=pos;}
     const g=get(selected),header=root.querySelector(".chat-header");
     header.innerHTML='<strong>'+esc(g.name)+'</strong><small>'+esc(selected===ALL?"Network-wide routing pending":selected===LOCAL?"Simulation and local drafts":selected===UNKNOWN?"No reliable station identifier":g.route?(g.route.to?"Connected via existing relay":"Connected · Private IP"):"Offline / route unavailable")+'</small>';
     const h=root.querySelector(".chat-history"),html=history(g),near=h.scrollHeight-h.scrollTop-h.clientHeight<50;
     if(h.dataset.key!==selected||h.dataset.html!==html){const old=h.scrollTop,changed=h.dataset.key!==selected;h.innerHTML=html;h.dataset.key=selected;h.dataset.html=html;h.scrollTop=fresh||changed||near?h.scrollHeight:old;}
     const form=root.querySelector("form");syncComposer(form,g,selected,fresh||force);
     if(error)form.querySelector(".chat-note").textContent=error;
   }
   const q=document.getElementById("rb-quick-chat");
   if(q){
     const fresh=!q.querySelector("form");if(fresh)quickShell(q);
     const form=q.querySelector("form"),sel=form.elements.station;
     const html=[get(ALL),...[...groups.values()].filter(g=>g.key!==ALL&&g.key!==LOCAL&&g.key!==UNKNOWN)].map(g=>'<option value="'+esc(g.key)+'">'+esc(g.key===ALL?"All stations — pending":g.name+(g.route?"":" (offline)"))+'</option>').join("");
     if(sel.dataset.html!==html&&document.activeElement!==sel){sel.innerHTML=html;sel.dataset.html=html;}
     sel.value=quick;
     const g=get(quick),records=quick===ALL?[...groups.values()].filter(g=>g.key!==LOCAL&&g.key!==UNKNOWN&&g.key!==ALL).flatMap(g=>g.records.map(m=>({...m,conversation:g.name}))).sort((a,b)=>String(a.time).localeCompare(String(b.time))):g.records;
     const preview=q.querySelector(".quick-preview"),content=quickHistory(records,g,quick,previewHidden);
     if(preview.dataset.key!==quick||preview.dataset.html!==content){
       const old=preview.scrollTop,changed=preview.dataset.key!==quick,near=preview.scrollHeight-preview.clientHeight-old<48;
       preview.innerHTML=content;preview.dataset.key=quick;preview.dataset.html=content;
       preview.scrollTop=fresh||changed||near?preview.scrollHeight:old;
     }
     syncComposer(form,g,quick,fresh||force);
     if(error)form.querySelector(".chat-note").textContent=error;
   }
   const button=document.querySelector('#nav [data-open="messages"]');if(button)button.textContent="Messages"+(unreadTotal()?" ("+unreadTotal()+")":"");
 }
 async function send(form){
   const key=form.dataset.chatForm==="quick"?quick:selected,g=get(key),body=String(form.elements.body.value).trim();
   if(!g.route||!body||body.length>500||pending.has(key))return;
   const original=drafts.get(key)||"";
   pending.add(key);error="";paint();
   try{await window.RadioProvider.dispatch("send_peer_message",{...g.route,body});if(drafts.get(key)===original)drafts.delete(key);}
   catch(e){error=e.message||"Message could not be queued.";}
   finally{pending.delete(key);paint(true);}
 }
 document.addEventListener("click",e=>{const b=e.target.closest?.("[data-chat-select]");if(b)select(b.dataset.chatSelect);});
 document.addEventListener("input",e=>{if(e.target.id==="chat-search"){search=e.target.value;paint();return;}
   const f=e.target.closest?.("[data-chat-form]");if(f&&e.target.name==="body"){drafts.set(f.dataset.chatForm==="quick"?quick:selected,e.target.value);paint();}});
 document.addEventListener("change",e=>{if(e.target.id==="voice-relay-proxy"){const original=document.getElementById("voice-relay");if(original&&!original.disabled&&original.checked!==e.target.checked)original.click();syncRelay();return;}if(e.target.closest?.('[data-chat-form="quick"]')&&e.target.name==="station"){quick=e.target.value;error="";paint(true);}});
 document.addEventListener("submit",e=>{if(e.target.matches?.("[data-chat-form]")){e.preventDefault();send(e.target);}});
 document.addEventListener("keydown",e=>{if(e.target.matches?.('[data-chat-form] textarea')&&e.key==="Enter"&&!e.shiftKey&&!e.isComposing){e.preventDefault();e.target.form.requestSubmit();}});
 document.addEventListener("rb-window-content",()=>{if(document.getElementById("rb-chat-mount"))unread.delete(selected);paint();});
 window.RadioChat={model,quickHistory,update,paint,select,syncRelay,setPreviewHidden(value){previewHidden=value;}};
})();
