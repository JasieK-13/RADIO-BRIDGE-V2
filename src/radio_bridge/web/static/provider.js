/* Standalone file preview only; HTTP provider overrides this on application startup. */
(function(){
 let state={station:{id:"DEMO-01",name:"BASE-01"},mode:"simulation",receiver:{state:"Idle",backend:"Mock RTL-SDR"},transmitter:{state:"Disabled",enabled:false},network:{state:"Offline",peers:[]},events:[],messages:[],outbox:[],positions:[]};
 const listeners=new Set(); let seq=0;
 const copy=()=>JSON.parse(JSON.stringify(state));
 function event(kind,text){state.events.unshift({id:++seq,kind,time:new Date().toLocaleTimeString(),text});state.events=state.events.slice(0,100);}
 event("SYSTEM","Simulation started. RF transmitter disabled.");
 if(location.protocol==="file:")document.getElementById("connection-status").textContent="Standalone preview · RF disabled · Data resets on reload";
 window.RadioProvider={getState:async()=>copy(),subscribe(fn){listeners.add(fn);return()=>listeners.delete(fn)},async dispatch(action,payload={}){
 switch(action){
 case "simulate_rx":state.receiver.state="Receiving (demo)";event("RX","Synthetic DMR voice call started");break;
 case "end_rx":state.receiver.state="Idle";event("RX","Synthetic call ended");break;
 case "simulate_sms":{const m={from:"TEST-100",text:"!weather",time:new Date().toLocaleTimeString()};state.messages.unshift(m);event("SMS","Synthetic command received: !weather");break;}
 case "compose_message":{const to=String(payload.to||"").trim(),body=String(payload.body||"").trim();if(!["DEMO-02","DEMO-03"].includes(to)||!body||body.length>500)throw Error("Choose a test station and enter 1–500 characters.");state.outbox.unshift({id:++seq,to,text:body,time:new Date().toLocaleTimeString(),status:"Local draft — not sent"});state.outbox=state.outbox.slice(0,100);event("MESSAGE","Test message saved locally for "+to+"; no delivery");break;}
 case "simulate_gps":state.positions.unshift({radio:"TEST-100",latitude:0.123456,longitude:0.654321,time:new Date().toLocaleTimeString()});event("GPS","Synthetic location received; no real radio tracked");break;
 case "simulate_fault":state.receiver.state="Fault (demo)";state.transmitter.state="Disabled";event("FAULT","Synthetic decoder failure; TX remains disabled");break;
 case "reset_rx":state.receiver.state="Idle";event("SYSTEM","Mock receiver reset");break;
 case "rename":{const n=String(payload.name||"").trim();if(!n||n.length>32)throw Error("Station name must be 1–32 characters");state.station.name=n;event("SETTINGS","Demo station renamed");break;}
 default:throw Error("Unsupported simulation action");}
 listeners.forEach(fn=>fn(copy()));return copy();
 }};
})();