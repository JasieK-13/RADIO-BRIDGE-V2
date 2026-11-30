/* Standalone file preview only; HTTP provider overrides this on application startup. */
(function(){
 let state={station:{id:"DEMO-01",name:"BASE-01"},mode:"simulation",settings:{autoLocation:{enabled:false,interval_minutes:5}},receiver:{state:"Idle",backend:"Mock RTL-SDR"},transmitter:{state:"Disabled",enabled:false},network:{state:"Offline",peers:[]},events:[],messages:[],outbox:[],positions:[],stations:[]};
 const listeners=new Set(); let seq=0;
 const copy=()=>JSON.parse(JSON.stringify(state));
 const now=()=>new Date().toLocaleTimeString();
 const utc=()=>new Date().toISOString();
 function event(kind,text){state.events.unshift({id:++seq,kind,time:now(),text});state.events=state.events.slice(0,100);}
 event("SYSTEM","Simulation started. RF transmitter disabled.");
 if(location.protocol==="file:")document.getElementById("connection-status").textContent="Standalone preview · RF disabled · Data resets on reload";
 const nameOf=id=>{const s=state.stations.find(x=>x.id===id);return s?s.name:id;};
 window.RadioProvider={getState:async()=>copy(),subscribe(fn){listeners.add(fn);return()=>listeners.delete(fn)},async dispatch(action,payload={}){
 switch(action){
 case "simulate_rx":state.receiver.state="Receiving (demo)";event("RX","Synthetic DMR voice call started");break;
 case "end_rx":state.receiver.state="Idle";event("RX","Synthetic call ended");break;
 case "simulate_sms":{const m={from:"TEST-100",text:"!weather",time:now()};state.messages.unshift(m);event("SMS","Synthetic command received: !weather");break;}
 case "simulate_gps":state.positions.unshift({radio:"TEST-100",latitude:0.123456,longitude:0.654321,time:now()});event("GPS","Synthetic location received; no real radio tracked");break;
 case "simulate_fault":state.receiver.state="Fault (demo)";state.transmitter.state="Disabled";event("FAULT","Synthetic decoder failure; TX remains disabled");break;
 case "reset_rx":state.receiver.state="Idle";event("SYSTEM","Mock receiver reset");break;
 case "rename":{const n=String(payload.name||"").trim();if(!n||n.length>32)throw Error("Station name must be 1–32 characters");state.station.name=n;event("SETTINGS","Demo station renamed");break;}
 case "add_station":{
  const name=String(payload.name||"").trim(),lat=Number(payload.latitude),lon=Number(payload.longitude);
  const source=payload.source==="fake"?"fake":"manual";
  if(!name||name.length>32)throw Error("Station name must be 1–32 printable characters.");
  if(!Number.isFinite(lat)||lat<-90||lat>90||!Number.isFinite(lon)||lon<-180||lon>180)throw Error("Invalid position.");
  const id="STN-"+Math.random().toString(16).slice(2,8);
  state.stations.push({id,name,latitude:lat,longitude:lon,source,updated_at:utc()});
  event("MAP","Station added ("+source+"): "+name);break;}
 case "remove_station":{
  const id=payload.station_id;
  if(id==="local"||!state.stations.some(s=>s.id===id))throw Error("Unknown station.");
  state.stations=state.stations.filter(s=>s.id!==id);
  event("MAP","Station removed");break;}
 case "set_station_position":{
  const id=payload.station_id,lat=Number(payload.latitude),lon=Number(payload.longitude);
  const target=id==="local"?{latitude:null,longitude:null}:state.stations.find(s=>s.id===id);
  if(id!=="local"&&!target)throw Error("Unknown station.");
  if(!Number.isFinite(lat)||lat<-90||lat>90||!Number.isFinite(lon)||lon<-180||lon>180)throw Error("Invalid position.");
  if(id==="local"){
   const local=state.stations.find(s=>s.id===state.station.id)||{id:state.station.id,name:state.station.name};
   Object.assign(local,{latitude:lat,longitude:lon,source:payload.source==="device"?"device":"manual",updated_at:utc()});
   if(payload.accuracy_m!=null)local.accuracy_m=Number(payload.accuracy_m);
   if(!state.stations.some(s=>s.id===state.station.id))state.stations.unshift(local);
  }else{Object.assign(target,{latitude:lat,longitude:lon,source:"manual",updated_at:utc()});}
  event("MAP","Station position updated");break;}
 case "set_auto_location":{
  const enabled=payload.enabled,interval=payload.interval_minutes;
  if(typeof enabled!=="boolean")throw Error("Enabled must be true or false.");
  if(!Number.isInteger(interval)||interval<1||interval>60)throw Error("Probe interval must be a whole number of minutes between 1 and 60.");
  state.settings.autoLocation={enabled,interval_minutes:interval};
  event("SETTINGS","Automatic location probing "+(enabled?"enabled":"disabled"));break;}
 case "compose_message":{const to=String(payload.to||"").trim(),body=String(payload.body||"").trim();if(to==="local"||!state.stations.some(s=>s.id===to)||!body||body.length>500)throw Error("Choose a configured station and enter 1–500 characters.");state.outbox.unshift({id:++seq,to,to_name:nameOf(to),text:body,time:now(),status:"Local draft — not sent"});state.outbox=state.outbox.slice(0,100);event("MESSAGE","Test message saved locally for "+nameOf(to)+"; no delivery");break;}
 default:throw Error("Unsupported simulation action");}
 listeners.forEach(fn=>fn(copy()));return copy();
 }};
})();
