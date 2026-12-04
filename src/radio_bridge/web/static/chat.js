/* Presentation only. Existing provider is the only sender. "All stations"
   fans out over each connected peer's own TLS link; there is no group key. */
(function(){
 "use strict";
 const ALL="all",LOCAL="local",UNKNOWN="unknown",DEMO="demo:incoming";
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
   const allGroup=groups.get(ALL),direct=peers.filter(p=>p.status==="connected"&&p.remote_id);
   if(direct.length){allGroup.online=true;allGroup.route={broadcast:true};allGroup.count=direct.length;}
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
 // Read/unread is deliberately local to the current page session. No receipt or
 // protocol changes; initial retained history never produces new-message alerts.
 // Deliberately separate synthetic test history from real peer records and routes.
 function chooseDemoStation(s){return (s.stations||[]).find(x=>x.source==="fake"&&x.id!==s.station?.id)||null;}
 function demoMessage(sequence,time,fake=null){
   return {id:"demo-incoming-"+sequence,key:"demo-incoming-"+sequence,dir:"rx",from:fake?String(fake.name||fake.id)+" (simulation)":"Test station (simulation)",mapStationId:fake?.id||null,text:"Test incoming message #"+sequence,time,transport:"Local notification test — not received over IP"};
 }
 function withDemo(groups,records){
   if(records.length)groups.set(DEMO,{key:DEMO,name:records[records.length-1].from,route:null,online:false,records:[...records]});
   return groups;
 }
 function notificationTracker(){
   const seen=new Set(),unread=new Map();let initialized=false;
   function update(groups,reading=null,onArrival=null,onSend=null){
     const present=new Set(),fresh=[];
     for(const [key,g] of groups){
       if(key===LOCAL)continue;
       for(const m of g.records){
         if(m.dir!=="rx"){if(m.dir==="tx"){present.add(m.key);if(initialized&&!seen.has(m.key))onSend?.({key,name:g.name,message:m});seen.add(m.key);}continue;}
         present.add(m.key);
         if(initialized&&!seen.has(m.key)){
           const entry={key,name:g.name,message:m};onArrival?.(entry);
           if(key!==reading){unread.set(m.key,key);fresh.push(entry);}
         }
         seen.add(m.key);
       }
     }
     for(const [id,key] of unread)if(!present.has(id)||key===reading)unread.delete(id);
     if(seen.size>4000){seen.clear();for(const id of present)seen.add(id);}
     initialized=true;return fresh;
   }
   function count(key){let n=0;for(const k of unread.values())if(k===key)n++;return n;}
   function read(key){let changed=false;for(const [id,k] of unread)if(k===key){unread.delete(id);changed=true;}return changed;}
   return {update,count,read,total:()=>unread.size};
 }
 const notifications=notificationTracker(),drafts=new Map(),pending=new Set(),toasts=new Map();
 const prefKey="radio-bridge.chat.preferences.v1";
 const options={
   style:[["classic","Classic popup"],["compact","Compact notification"],["banner","Wide banner"],["off","Off (no popup)"]],
   position:[["top-right","Top right"],["top-center","Top centre"],["top-left","Top left"],["center","Centre of screen"],["bottom-right","Bottom right"],["bottom-center","Bottom centre"],["bottom-left","Bottom left"]],
   duration:[["3","3 seconds"],["5","5 seconds"],["8","8 seconds"],["15","15 seconds"],["30","30 seconds"],["0","Until dismissed"]],
   preview:[["full","Sender and message"],["sender","Sender only"],["private","New message only"]],
   sound:[["off","Silent"],["chime","Soft chime"],["beep","Short beep"]],
   badge:[["count","Unread count"],["dot","Unread dot"],["off","Hidden"]],
   sendKey:[["enter","Enter sends; Shift+Enter new line"],["ctrl","Ctrl+Enter sends; Enter new line"]],
   quickLimit:[["6","6 messages"],["12","12 messages"],["20","20 messages"]]
 };
 const windowColours=[["header","Application header"],["tools","Tools"],["messages","Message Centre"],["commands","Commands"],["peers","Server / Peers"],["settings","Settings"]];
 const colourDefaults={popupColor:"#176b67",badgeColor:"#b52d36",mapFlashColor:"#f4ad23",...Object.fromEntries(windowColours.map(([id])=>["colour_"+id,""]))};
 const validColour=v=>typeof v==="string"&&/^#[0-9a-f]{6}$/i.test(v);
 function contrastColour(value){
   const rgb=(validColour(value)?value:"#315b89").slice(1).match(/../g).map(v=>parseInt(v,16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);
   const l=.2126*rgb[0]+.7152*rgb[1]+.0722*rgb[2];return l>.179?"#000000":"#ffffff";
 }
 const defaults=()=>({...colourDefaults,style:"classic",position:"top-right",duration:"8",preview:"full",sound:"off",badge:"count",sendKey:"enter",quickLimit:"12",tabCount:false,mapFlash:true,mapPulse:true,mapLinks:[]});
 function normalizePrefs(raw){
   const p=defaults();
   for(const [key,values] of Object.entries(options))if(values.some(([v])=>v===raw?.[key]))p[key]=raw[key];
   if(typeof raw?.tabCount==="boolean")p.tabCount=raw.tabCount;
   for(const key of Object.keys(colourDefaults))if(validColour(raw?.[key]))p[key]=raw[key].toLowerCase();
   if(typeof raw?.mapFlash==="boolean")p.mapFlash=raw.mapFlash;
   if(typeof raw?.mapPulse==="boolean")p.mapPulse=raw.mapPulse;
   const validId=v=>typeof v==="string"&&v.length>0&&v.length<=128;
   if(Array.isArray(raw?.mapLinks))for(const l of raw.mapLinks.slice(0,50)){
     if(validId(l?.peer)&&validId(l?.marker)&&!p.mapLinks.some(x=>x.peer===l.peer||x.marker===l.marker))p.mapLinks.push({peer:l.peer,marker:l.marker});
   }
   return p;
 }
 let prefs=defaults(),prefSaved=true;
 try{prefs=normalizePrefs(JSON.parse(window.localStorage?.getItem(prefKey)||"null"));}catch{prefSaved=false;}
 function applyColours(){
   const style=document.documentElement?.style;if(!style)return;
   function apply(id,value){if(validColour(value)){style.setProperty("--rb-"+id,value);style.setProperty("--rb-"+id+"-fg",contrastColour(value));}else{style.removeProperty("--rb-"+id);style.removeProperty("--rb-"+id+"-fg");}}
   apply("popup-color",prefs.popupColor);apply("badge-color",prefs.badgeColor);apply("map-flash-color",prefs.mapFlashColor);
   for(const [id] of windowColours)apply("title-"+id,prefs["colour_"+id]);
 }
 applyColours();
 const baseTitle=document.title||"Radio Bridge V2";
 function prefStatus(){return prefSaved?"Saved in this browser.":"Browser storage unavailable — session only.";}
 function savePrefs(){try{if(!window.localStorage)throw Error("No storage");window.localStorage.setItem(prefKey,JSON.stringify(prefs));prefSaved=true;}catch{prefSaved=false;}}
 function preferenceSelect(key,label){
   return '<label for="rb-msg-'+key+'">'+label+'</label><select id="rb-msg-'+key+'" data-chat-pref="'+key+'">'+options[key].map(([v,t])=>'<option value="'+v+'"'+(prefs[key]===v?' selected':'')+'>'+t+'</option>').join("")+'</select>';
 }
 function colourField(key,label){
   const v=prefs[key],fallback=key.startsWith("colour_")?(document.documentElement?.dataset?.theme==="dark"?"#234b75":"#315b89"):colourDefaults[key];
   return '<div class="chat-colour-row"><label for="rb-msg-'+key+'">'+label+'</label><input type="color" id="rb-msg-'+key+'" data-chat-pref="'+key+'" value="'+(v||fallback)+'"><span class="chat-colour-value" data-chat-colour-value="'+key+'">'+(v||"Theme default")+'</span><button type="button" data-chat-reset-colour="'+key+'">Default</button></div>';
 }
 function windowColoursHtml(){
   return '<fieldset id="rb-window-colours" class="ui-preferences"><legend>Window title-bar colours</legend><small>Choose colours independently. Text contrast adjusts automatically. Default follows the selected application theme.</small>'+windowColours.map(([id,label])=>colourField("colour_"+id,label)).join("")+'<div class="actions"><button type="button" data-chat-reset-window-colours>Reset all window colours</button></div><small id="rb-window-colour-status" role="status">'+prefStatus()+'</small></fieldset>';
 }
 function positionedStation(s,id,fake=false){
   if(!id||id===s.station?.id)return null;
   return (s.stations||[]).find(x=>x.id===id&&(fake?x.source==="fake":x.source!=="fake")&&Number.isFinite(x.latitude)&&Number.isFinite(x.longitude))||null;
 }
 function mapSender(s,entry,links=[]){
   if(entry.key===DEMO)return positionedStation(s,entry.message.mapStationId,true)?.id||null;
   const peer=entry.message.from_id;
   if(!peer)return null;
   const exact=positionedStation(s,peer);
   if(exact)return exact.id;
   return positionedStation(s,links.find(x=>x.peer===peer)?.marker)?.id||null;
 }
 function mapMessageEndpoints(s,entry,links=[]){
   const local=s.station?.id;
   const localMarker=(s.stations||[]).find(x=>x.id===local&&Number.isFinite(x.latitude)&&Number.isFinite(x.longitude));
   if(entry.message.dir==="tx"){
     const destination=entry.message.to;
     const peer=(s.network?.peers||[]).find(p=>p.id===destination);
     const id=peer?peer.remote_id:destination;
     const remote=id?mapSender(s,{key:"station:"+id,message:{from_id:id}},links):null;
     return {from:localMarker?.id||null,to:remote};
   }
   return {from:mapSender(s,entry,links),to:localMarker?.id||null};
 }
 function showMapMessage(s,entry){
   // Rendering is best effort, never a dependency of receipt/queue processing.
   try{
     const {from,to}=mapMessageEndpoints(s,entry,prefs.mapLinks),view=window.RadioMapPreview;
     if(from&&prefs.mapFlash)view?.flashMessageStation?.(from);
     const demo=entry.key===DEMO;
     const direct=entry.message.dir==="rx"?entry.message.transport==="peer (test)":
       (s.network?.peers||[]).some(p=>p.id===entry.message.to);
     if(from&&to&&from!==to&&prefs.mapPulse&&(demo||direct))view?.animateMessageLink?.(from,to,demo?"reference":"direct");
   }catch(err){console.warn("Map message activity unavailable",err);}
 }
 function mapLinksHtml(){
   const s=state;if(!s)return '<small>Waiting for station list.</small>';
   const markers=(s.stations||[]).filter(x=>positionedStation(s,x.id)),peers=[...model(s).values()].filter(g=>g.key.startsWith("station:"));
   if(!peers.length)return '<small>No peer identities available to link yet.</small>';
   return peers.map(g=>{const id=g.key.slice(8),exact=positionedStation(s,id),current=prefs.mapLinks.find(x=>x.peer===id)?.marker||"";
     return '<div class="chat-map-link"><label>'+esc(g.name)+' · '+esc(id)+'</label>'+(exact?'<small>Matched station ID automatically</small>':'<select data-chat-map-peer="'+esc(id)+'" aria-label="Map marker for '+esc(g.name)+'"><option value="">No marker linked</option>'+markers.map(x=>'<option value="'+esc(x.id)+'"'+(current===x.id?' selected':'')+'>'+esc(x.name)+' · '+esc(x.id)+'</option>').join("")+'</select>')+'</div>';
   }).join("");
 }
 function settingsHtml(){
   return '<div id="rb-chat-preferences"><fieldset class="ui-preferences chat-pref-grid"><legend>Incoming message notifications</legend>'+preferenceSelect("style","Popup style")+preferenceSelect("position","Popup position")+preferenceSelect("duration","Display duration")+preferenceSelect("preview","Notification privacy")+preferenceSelect("sound","Notification sound")+colourField("popupColor","Popup title colour")+'<small>Future priority colours: normal, high and urgent; not yet active.</small><div class="actions"><button type="button" data-chat-test-sound>Preview sound</button><button type="button" data-chat-test-incoming>Test incoming message (2s delay)</button></div><small>Sounds use the browser audio output after interaction; muted while PC voice is transmitting or receiving. Popups appear for unread messages, not the conversation currently being read.</small></fieldset><fieldset class="ui-preferences chat-pref-grid"><legend>Messages</legend>'+preferenceSelect("badge","Unread indicator")+colourField("badgeColor","Unread indicator colour")+preferenceSelect("quickLimit","Quick Chat history")+preferenceSelect("sendKey","Message Centre send shortcut")+'<label class="auto-row"><input type="checkbox" data-chat-pref="tabCount"'+(prefs.tabCount?' checked':'')+'> Show unread count in browser tab title</label><div class="actions"><button type="button" data-chat-reset-prefs>Reset message settings</button></div><small id="rb-chat-pref-status" role="status">'+prefStatus()+'</small></fieldset><fieldset class="ui-preferences chat-pref-grid"><legend>Map message activity</legend><label class="auto-row"><input type="checkbox" data-chat-pref="mapFlash"'+(prefs.mapFlash?' checked':'')+'> Flash sender marker four times</label><label class="auto-row"><input type="checkbox" data-chat-pref="mapPulse"'+(prefs.mapPulse?' checked':'')+'> Show directional message pulse on link</label>'+colourField("mapFlashColor","Map activity colour")+'<small>Link pulse lasts 0.9 seconds regardless of distance. Fast bursts share visual effects; opposite directions stay separate. Shows queued or received activity, not a delivery receipt.</small>'+'<small>Existing station IDs match automatically. Link manually added map markers below; no new positions are created or shared. Test messages use an existing fake station if available.</small>'+mapLinksHtml()+'</fieldset></div>';
 }
 function syncPrefs(){
   for(const id of ["rb-chat-preferences","rb-window-colours"]){
     const root=document.getElementById(id);if(!root)continue;
     for(const e of root.querySelectorAll("[data-chat-pref]")){
       const key=e.dataset.chatPref,v=prefs[key];
       if(e.type==="checkbox")e.checked=v;
       else if(e.type==="color"){
         const fallback=document.documentElement?.dataset?.theme==="dark"?"#234b75":"#315b89";
         if(document.activeElement!==e&&e.value!==(v||fallback))e.value=v||fallback;
         const label=root.querySelector('[data-chat-colour-value="'+key+'"]');if(label)label.textContent=v||"Theme default";
       }else if(e.value!==v)e.value=v;
     }
     for(const e of root.querySelectorAll("[data-chat-map-peer]")){const value=prefs.mapLinks.find(x=>x.peer===e.dataset.chatMapPeer)?.marker||"";if(e.value!==value)e.value=value;}
     const status=root.querySelector(id==="rb-chat-preferences"?"#rb-chat-pref-status":"#rb-window-colour-status");if(status)status.textContent=prefStatus();
   }
 }
 function setPrefs(raw){
   const previous=prefs;prefs=normalizePrefs(raw);savePrefs();applyColours();
   if(previous.position!==prefs.position){for(const t of toasts.values())delete t.position;}
   if(!prefs.mapFlash)window.RadioMapPreview?.clearMessageFlashes?.();
   if(!prefs.mapPulse)window.RadioMapPreview?.clearMessagePulses?.();
   if(prefs.style==="off"){for(const key of toasts.keys())dropToast(key);}
   else if(previous.duration!==prefs.duration){for(const [key,t] of toasts){if(t.timer!==null)window.clearTimeout(t.timer);t.timer=toastTimer(key);}}
   syncPrefs();paintToasts();paint();
 }
 let soundContext=null;
 function unlockSound(){
   if(prefs.sound==="off")return;
   try{const C=window.AudioContext||window.webkitAudioContext;if(!C)return;
     if(!soundContext)soundContext=new C();
     if(soundContext.state==="suspended")soundContext.resume().catch(()=>{});
   }catch{}
 }
 function playSound(){
   if(prefs.sound==="off"||!soundContext||soundContext.state!=="running"||document.querySelector("#voice-ptt.voice-held, #voice-tx.active, #voice-rx.active"))return;
   try{
     const now=soundContext.currentTime,tones=prefs.sound==="chime"?[660,880]:[740];
     tones.forEach((hz,i)=>{const oscillator=soundContext.createOscillator(),gain=soundContext.createGain(),t=now+i*.13;
       oscillator.type="sine";oscillator.frequency.value=hz;
       gain.gain.setValueAtTime(.0001,t);gain.gain.exponentialRampToValueAtTime(.075,t+.015);gain.gain.exponentialRampToValueAtTime(.0001,t+.11);
       oscillator.connect(gain);gain.connect(soundContext.destination);oscillator.onended=()=>{oscillator.disconnect();gain.disconnect();};oscillator.start(t);oscillator.stop(t+.12);
     });
   }catch{}
 }
 const countLabel=n=>n>99?"99+":String(n);
 const envelope='<svg class="chat-envelope" aria-hidden="true" viewBox="0 0 20 16" fill="none"><rect x="1" y="1" width="18" height="14" rx="1.5" stroke="currentColor" stroke-width="1.5"/><path d="m1.5 2 8.5 6.5L18.5 2" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/></svg>';
 function badgeMarkup(n,mode="count"){if(!n||mode==="off")return "";if(mode==="dot")return '<span class="chat-notify-dot" aria-hidden="true"></span>';return n?'<span class="chat-notify-count" aria-hidden="true">'+countLabel(n)+'</span>':"";}
 function clampToastPosition(x,y,w,h,vw,vh){return {x:Math.round(Math.max(0,Math.min(Math.max(0,vw-w),x))),y:Math.round(Math.max(0,Math.min(Math.max(0,vh-h),y)))};}
 function toastMarkup(entries,privacy="full"){
   return entries.map(({key,name,message,position})=>'<div class="chat-toast'+(position?' chat-toast-moved':'')+'" data-chat-toast-key="'+esc(key)+'"'+(position?' style="left:'+position.x+'px;top:'+position.y+'px"':'')+'><div class="chat-toast-heading" tabindex="0" aria-label="Notification title bar; drag or use arrow keys to move"><span>'+envelope+' New message</span><button type="button" class="chat-toast-dismiss" data-chat-toast-dismiss="'+esc(key)+'" aria-label="Dismiss notification">×</button></div><button type="button" class="chat-toast-open" data-chat-toast-open="'+esc(key)+'"><strong>'+esc(privacy==="private"?"New message":name)+'</strong>'+(privacy==="full"?'<span>'+esc(message.text)+'</span>':"")+'<small>Open conversation</small></button></div>').join("");
 }
 function paintToasts(){
   let host=document.getElementById("rb-message-toasts");
   if(!host&&toasts.size){host=document.createElement("aside");host.id="rb-message-toasts";host.setAttribute("aria-label","Message notifications");host.setAttribute("aria-live","polite");document.body.append(host);}
   if(host){host.setAttribute("data-position",prefs.position);host.setAttribute("data-style",prefs.style);const entries=[...toasts.values()].reverse();host.innerHTML=entries.length?'<div class="chat-toast-stack">'+toastMarkup(entries.filter(t=>!t.position),prefs.preview)+'</div>'+toastMarkup(entries.filter(t=>t.position),prefs.preview):"";}
 }
 function dropToast(key){const t=toasts.get(key);if(!t)return false;if(t.timer!==null)window.clearTimeout(t.timer);toasts.delete(key);if(drag?.key===key)drag=null;return true;}
 function toastTimer(key){return prefs.duration==="0"?null:window.setTimeout(()=>{if(dropToast(key))paintToasts();},Number(prefs.duration)*1000);}
 function showToasts(fresh){
   if(fresh.length)playSound();
   let changed=false;
   for(const key of toasts.keys())if(!notifications.count(key)){dropToast(key);changed=true;}
   // Keep only the latest popup per conversation, at most three on screen.
   const latest=new Map();for(const entry of fresh)latest.set(entry.key,entry);
   for(const entry of prefs.style==="off"?[]:latest.values()){
     const position=toasts.get(entry.key)?.position;dropToast(entry.key);
     while(toasts.size>=3)dropToast(toasts.keys().next().value);
     const timer=toastTimer(entry.key);
     toasts.set(entry.key,{...entry,timer,position});changed=true;
   }
   if(changed)paintToasts();
 }
 let drag=null;
 function toastElement(key){return [...(document.querySelectorAll?.("[data-chat-toast-key]")||[])].find(el=>el.dataset.chatToastKey===key);}
 function moveToast(key,x,y,w,h,render=false){
   const t=toasts.get(key);if(!t)return;
   t.position=clampToastPosition(x,y,w,h,window.innerWidth||document.documentElement?.clientWidth||w,window.innerHeight||document.documentElement?.clientHeight||h);
   if(render)paintToasts();
   else {const el=toastElement(key);if(el){el.style.left=t.position.x+"px";el.style.top=t.position.y+"px";}}
 }
 document.addEventListener("pointerdown",e=>{
   const heading=e.target.closest?.(".chat-toast-heading");if(!heading||e.button!==0||e.target.closest?.("button"))return;
   const el=heading.closest("[data-chat-toast-key]"),key=el?.dataset.chatToastKey,t=toasts.get(key);if(!t)return;
   e.preventDefault();const r=el.getBoundingClientRect();
   const host=document.getElementById("rb-message-toasts");try{host?.setPointerCapture?.(e.pointerId);}catch{}
   if(t.timer!==null)window.clearTimeout(t.timer);t.timer=null;
   drag={key,pointer:e.pointerId,dx:e.clientX-r.left,dy:e.clientY-r.top,w:r.width,h:r.height};
   moveToast(key,r.left,r.top,r.width,r.height,true);
 });
 document.addEventListener("pointermove",e=>{if(drag&&drag.pointer===e.pointerId)moveToast(drag.key,e.clientX-drag.dx,e.clientY-drag.dy,drag.w,drag.h);});
 function endDrag(e){if(!drag||drag.pointer!==e.pointerId)return;const t=toasts.get(drag.key),key=drag.key;drag=null;if(t)t.timer=toastTimer(key);}
 for(const type of ["pointerup","pointercancel","lostpointercapture"])document.addEventListener(type,endDrag);
 document.addEventListener("keydown",e=>{
   if(!e.target.matches?.(".chat-toast-heading")||!["ArrowLeft","ArrowRight","ArrowUp","ArrowDown"].includes(e.key))return;
   const el=e.target.closest("[data-chat-toast-key]"),key=el.dataset.chatToastKey,r=el.getBoundingClientRect();
   e.preventDefault();moveToast(key,r.left+(e.key==="ArrowRight"?20:e.key==="ArrowLeft"?-20:0),r.top+(e.key==="ArrowDown"?20:e.key==="ArrowUp"?-20:0),r.width,r.height,!toasts.get(key)?.position);toastElement(key)?.querySelector(".chat-toast-heading")?.focus({preventScroll:true});
 });
 window.addEventListener?.("resize",()=>{for(const [key,t] of toasts){if(!t.position)continue;const r=toastElement(key)?.getBoundingClientRect();if(r)moveToast(key,t.position.x,t.position.y,r.width,r.height);}});
 function paintBadge(button,label,n,withIcon){
   if(!button)return;
   const value=label+":"+n+":"+prefs.badge;
   if(button.dataset.chatBadge===value)return;
   button.dataset.chatBadge=value;
   button.innerHTML=(withIcon?envelope:"")+'<span>'+label+'</span>'+badgeMarkup(n,prefs.badge);
   button.classList.add("chat-notify-button");
   button.setAttribute("aria-label",label+(n?" · "+n+" unread message"+(n===1?"":"s"):""));
   button.title=n?n+" unread message"+(n===1?"":"s"):label;
 }
 let previewHidden=new Set();
 const previewKey=r=>JSON.stringify([r.id,r.time,r.kind,r.from,r.radio,r.text,r.latitude,r.longitude]);
 let state=null,groups=new Map(),selected=ALL,quick=ALL,search="",error="";
 const demoHistory=[];let demoSequence=0,demoPending=false;
 function scheduleDemo(){
   if(!state||demoPending)return;
   demoPending=true;paint();
   window.setTimeout(()=>{
     demoPending=false;demoHistory.push(demoMessage(++demoSequence,new Date().toISOString(),chooseDemoStation(state)));
     if(demoHistory.length>20)demoHistory.shift();
     update(state);
   },2000);
 }
 function syncRelay(){const original=document.getElementById("voice-relay"),proxy=document.getElementById("voice-relay-proxy");if(original&&proxy){proxy.checked=original.checked;proxy.disabled=original.disabled;}}
 const get=k=>groups.get(k)||{key:k,name:"Unavailable station",records:[],route:null,online:false};
 function readingKey(){
   if(document.hidden||document.hasFocus?.()===false)return null;
   const root=document.getElementById("rb-chat-mount"),win=root?.closest(".rb-floating-window");
   if(!win)return null;
   // A covered floating chat or background tab is not an active conversation.
   if([...document.querySelectorAll(".rb-floating-window")].some(other=>other!==win&&Number(other.style.zIndex)>Number(win.style.zIndex)))return null;
   return selected;
 }
 function read(k){const changed=notifications.read(k);if(dropToast(k))paintToasts();return changed;}
 function readActive(){const k=readingKey();if(k&&read(k))paint();}
 function update(s){
   state=s;groups=withDemo(model(s),demoHistory);
   if(!groups.has(selected))selected=ALL;
   if(!groups.has(quick))quick=ALL;
   showToasts(notifications.update(groups,readingKey(),entry=>showMapMessage(s,entry),entry=>showMapMessage(s,entry)));
   paint();
 }
 function select(k){if(!groups.has(k))return;selected=k;read(k);error="";paint(true);}
 function openConversation(k){
   if(!groups.has(k))return;
   select(k);
   if(document.getElementById("rb-chat-mount"))window.RadioWindows.open("messages");
   else document.querySelector('#nav [data-open="messages"]')?.click();
 }
 function sidebar(){
   const values=[...groups.values()].filter(g=>g.key!==LOCAL&&g.key!==UNKNOWN&&g.key!==ALL)
      .sort((a,b)=>Number(b.online)-Number(a.online)||a.name.localeCompare(b.name));
   const special=[get(ALL),...values.filter(g=>g.name.toLowerCase().includes(search.toLowerCase())),get(LOCAL)];
   if(get(UNKNOWN).records.length)special.push(get(UNKNOWN));
   return special.map(g=>{const last=g.records[g.records.length-1],n=notifications.count(g.key);
     return '<button type="button" class="chat-station" data-chat-select="'+esc(g.key)+'" aria-pressed="'+(selected===g.key)+'"><span class="chat-station-top"><i class="led '+(g.online?"green":"")+'"></i><strong>'+esc(g.name)+'</strong>'+(n&&prefs.badge!=="off"?'<b class="'+(prefs.badge==="dot"?"chat-notify-dot":"chat-unread")+'" aria-label="'+n+' unread messages">'+(prefs.badge==="count"?countLabel(n):"")+'</b>':'')+'</span><small>'+esc(g.key===ALL?"Network-wide — pending":last?last.text:g.online?"Connected":"No recent messages")+'</small></button>';}).join("");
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
 function quickHistory(records,g,key,hidden,limit=12){
   const rows=records.filter(m=>m.dir!=="rx"||!hidden.has(previewKey(m))).slice(-limit);
   const context=key===ALL?'<small class="quick-context">Broadcast view · one message per connected peer, each link encrypted</small>':"";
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
   const note=form.querySelector(".chat-note");if(note)note.textContent=key===ALL?(g.count?"Broadcast to "+g.count+" · encrypted per link":"No connected stations"):key===DEMO?"Simulation only — no IP or RF":key===LOCAL||key===UNKNOWN?"History only":!g.route?"Offline or route unavailable":pending.has(key)?"Queuing…":"No delivery receipt";
 }
 function paint(force=false){
   syncRelay();if(!state)return;
   for(const demoButton of document.querySelectorAll?.("[data-chat-test-incoming]")||[]){demoButton.disabled=demoPending;demoButton.textContent=demoPending?"Test message pending (2s delay)…":"Test incoming message (2s delay)";}
   syncPrefs();
   const root=document.getElementById("rb-chat-mount");
   if(root){
     const fresh=!root.querySelector(".chat-sidebar");if(fresh)shell(root);
     const searchBox=root.querySelector("#chat-search");if(document.activeElement!==searchBox)searchBox.value=search;
     const list=root.querySelector(".chat-stations"),sidebarHtml=sidebar();
     if(list.dataset.html!==sidebarHtml){const pos=list.scrollTop;list.innerHTML=sidebarHtml;list.dataset.html=sidebarHtml;list.scrollTop=pos;}
     const g=get(selected),header=root.querySelector(".chat-header");
     header.innerHTML='<strong>'+esc(g.name)+'</strong><small>'+esc(selected===ALL?(g.count?"Broadcast to "+g.count+" connected station"+(g.count===1?"":"s")+" \u00b7 encrypted per link":"No connected stations to broadcast to"):selected===DEMO?"Local notification test · no IP or RF":selected===LOCAL?"Simulation and local drafts":selected===UNKNOWN?"No reliable station identifier":g.route?(g.route.to?"Connected via existing relay":"Connected · Private IP"):"Offline / route unavailable")+'</small>';
     const h=root.querySelector(".chat-history"),html=history(g),near=h.scrollHeight-h.scrollTop-h.clientHeight<50;
     if(h.dataset.key!==selected||h.dataset.html!==html){const old=h.scrollTop,changed=h.dataset.key!==selected;h.innerHTML=html;h.dataset.key=selected;h.dataset.html=html;h.scrollTop=fresh||changed||near?h.scrollHeight:old;}
     const form=root.querySelector("form");syncComposer(form,g,selected,fresh||force);
     if(error)form.querySelector(".chat-note").textContent=error;
   }
   const q=document.getElementById("rb-quick-chat");
   if(q){
     const fresh=!q.querySelector("form");if(fresh)quickShell(q);
     const form=q.querySelector("form"),sel=form.elements.station;
     const html=[get(ALL),...[...groups.values()].filter(g=>g.key!==ALL&&g.key!==LOCAL&&g.key!==UNKNOWN)].map(g=>'<option value="'+esc(g.key)+'">'+esc(g.key===ALL?(g.count?"All stations ("+g.count+")":"All stations"):g.name+(notifications.count(g.key)&&prefs.badge!=="off"?(prefs.badge==="dot"?" •":" ("+countLabel(notifications.count(g.key))+" unread)"):"")+(g.key===DEMO?"":g.route?"":" (offline)"))+'</option>').join("");
     if(sel.dataset.html!==html&&document.activeElement!==sel){sel.innerHTML=html;sel.dataset.html=html;}
     sel.value=quick;
     const g=get(quick),records=quick===ALL?[...groups.values()].filter(g=>g.key!==LOCAL&&g.key!==UNKNOWN&&g.key!==ALL).flatMap(g=>g.records.map(m=>({...m,conversation:g.name}))).sort((a,b)=>String(a.time).localeCompare(String(b.time))):g.records;
     const preview=q.querySelector(".quick-preview"),content=quickHistory(records,g,quick,previewHidden,Number(prefs.quickLimit));
     if(preview.dataset.key!==quick||preview.dataset.html!==content){
       const old=preview.scrollTop,changed=preview.dataset.key!==quick,near=preview.scrollHeight-preview.clientHeight-old<48;
       preview.innerHTML=content;preview.dataset.key=quick;preview.dataset.html=content;
       preview.scrollTop=fresh||changed||near?preview.scrollHeight:old;
     }
     syncComposer(form,g,quick,fresh||force);
     if(error)form.querySelector(".chat-note").textContent=error;
   }
   const n=notifications.total();
   document.title=prefs.tabCount&&n?"("+countLabel(n)+") "+baseTitle:baseTitle;
   paintBadge(document.querySelector('#nav [data-open="messages"]'),"Messages",n,true);
   paintBadge(document.querySelector('.quick-chat-panel [data-open="messages"]'),"Open",n,false);
 }
 async function send(form){
   const key=form.dataset.chatForm==="quick"?quick:selected,g=get(key),body=String(form.elements.body.value).trim();
   if(!g.route||!body||body.length>500||pending.has(key))return;
   const original=drafts.get(key)||"";
   pending.add(key);error="";paint();
   try{
     if(key===ALL&&g.route&&g.route.broadcast){
       const targets=((state&&state.network&&state.network.peers)||[]).filter(p=>p.status==="connected"&&p.remote_id);
       if(!targets.length)throw new Error("No connected stations to broadcast to.");
       const results=await Promise.allSettled(targets.map(p=>window.RadioProvider.dispatch("send_peer_message",{peer_id:p.id,to:p.remote_id,body})));
       const failed=results.filter(r=>r.status==="rejected");
       if(failed.length)throw new Error("Broadcast reached "+(targets.length-failed.length)+" of "+targets.length+" stations.");
     }else{
       await window.RadioProvider.dispatch("send_peer_message",{...g.route,body});
     }
     if(drafts.get(key)===original)drafts.delete(key);
   }
   catch(e){error=e.message||"Message could not be queued.";}
   finally{pending.delete(key);paint(true);}
 }
 document.addEventListener("click",e=>{
   unlockSound();
   if(e.target.closest?.("[data-chat-reset-prefs]")){setPrefs({...defaults(),...Object.fromEntries(windowColours.map(([id])=>["colour_"+id,prefs["colour_"+id]]))});return;}
   if(e.target.closest?.("[data-chat-reset-window-colours]")){setPrefs({...prefs,...Object.fromEntries(windowColours.map(([id])=>["colour_"+id,""]))});return;}
   const resetColour=e.target.closest?.("[data-chat-reset-colour]");if(resetColour){const key=resetColour.dataset.chatResetColour;if(Object.hasOwn(colourDefaults,key))setPrefs({...prefs,[key]:colourDefaults[key]});return;}
   if(e.target.closest?.("[data-chat-test-sound]")){if(soundContext?.state==="suspended")soundContext.resume().then(playSound).catch(()=>{});else playSound();return;}
   if(e.target.closest?.("[data-chat-test-incoming]")){scheduleDemo();return;}
   const dismiss=e.target.closest?.("[data-chat-toast-dismiss]");if(dismiss){if(dropToast(dismiss.dataset.chatToastDismiss))paintToasts();return;}
   const open=e.target.closest?.("[data-chat-toast-open]");if(open){openConversation(open.dataset.chatToastOpen);return;}
   const b=e.target.closest?.("[data-chat-select]");if(b)select(b.dataset.chatSelect);
 });
 document.addEventListener("input",e=>{if(e.target.id==="chat-search"){search=e.target.value;paint();return;}
   const f=e.target.closest?.("[data-chat-form]");if(f&&e.target.name==="body"){drafts.set(f.dataset.chatForm==="quick"?quick:selected,e.target.value);paint();}});
 document.addEventListener("change",e=>{const peer=e.target.dataset?.chatMapPeer;if(peer&&state){const marker=e.target.value;const links=prefs.mapLinks.filter(x=>x.peer!==peer&&x.marker!==marker);if(positionedStation(state,marker))links.push({peer,marker});setPrefs({...prefs,mapLinks:links});return;}const key=e.target.dataset?.chatPref;if(key&&Object.hasOwn(defaults(),key)){setPrefs({...prefs,[key]:e.target.type==="checkbox"?e.target.checked:e.target.value});unlockSound();return;}if(e.target.id==="voice-relay-proxy"){const original=document.getElementById("voice-relay");if(original&&!original.disabled&&original.checked!==e.target.checked)original.click();syncRelay();return;}if(e.target.closest?.('[data-chat-form="quick"]')&&e.target.name==="station"){quick=e.target.value;error="";paint(true);}});
 document.addEventListener("submit",e=>{if(e.target.matches?.("[data-chat-form]")){e.preventDefault();send(e.target);}});
 document.addEventListener("keydown",e=>{if(e.target.matches?.('[data-chat-form] textarea')&&e.key==="Enter"&&!e.shiftKey&&!e.isComposing&&(prefs.sendKey==="enter"||e.ctrlKey||e.metaKey)){e.preventDefault();e.target.form.requestSubmit();}});
 document.addEventListener("rb-window-content",()=>{const k=readingKey();if(k)read(k);paint();});
 document.addEventListener("visibilitychange",readActive);
 document.addEventListener("focusin",readActive);
 window.addEventListener?.("focus",readActive);
 window.RadioChat={model,quickHistory,notificationTracker,toastMarkup,badgeMarkup,demoMessage,withDemo,settingsHtml,windowColoursHtml,contrastColour,normalizePrefs,setPrefs,clampToastPosition,chooseDemoStation,mapSender,mapMessageEndpoints,update,paint,select,syncRelay,setPreviewHidden(value){previewHidden=value;}};
})();
