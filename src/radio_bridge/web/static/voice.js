/* Stable voice controls outside the polling dashboard render. PC audio only. */
(function(){
 "use strict";
 const root=document.getElementById("voice-console");
 if(!root||location.protocol==="file:")return;
 const enable=root.querySelector("#voice-enable"),target=root.querySelector("#voice-target"),ptt=root.querySelector("#voice-ptt"),relay=root.querySelector("#voice-relay"),status=root.querySelector("#voice-status"),tx=root.querySelector("#voice-tx"),rx=root.querySelector("#voice-rx"),volume=root.querySelector("#voice-volume");
 let socket=null,ctx=null,gain=null,held=false,stream=null,node=null,source=null,epoch=0,ready=false,active=false,receiving=false,next=0,choiceKey="",sources=new Set(),timer=null;
 const volumeReadout=root.querySelector("#voice-volume-value");
 const volumeKey="radio-bridge.voice.volume.v1";
 function updateVolume(persist=false){const value=Math.max(0,Math.min(100,Math.round(Number(volume.value)||0)));volume.value=String(value);if(volumeReadout)volumeReadout.textContent=value+"%";if(gain)gain.gain.value=value/100;if(persist){try{localStorage.setItem(volumeKey,String(value));}catch{}}}
 try{const saved=localStorage.getItem(volumeKey);if(saved!==null&&saved.trim()!==""&&Number.isFinite(Number(saved)))volume.value=String(Math.max(0,Math.min(100,Number(saved))));}catch{}
 updateVolume();
 window.RadioVoiceActive=()=>!!socket||held||active||enable.disabled;
 function send(obj){if(socket?.readyState===WebSocket.OPEN)socket.send(JSON.stringify(obj));}
 function mute(){
   held=false;active=false;epoch++;clearTimeout(timer);timer=null;
   if(node){node.port.onmessage=null;node.disconnect();node=null;}
   if(source){source.disconnect();source=null;}
   if(stream){for(const track of stream.getTracks())track.stop();stream=null;}
   send({action:"stop"});
   ptt.classList.remove("voice-held");ptt.setAttribute("aria-pressed","false");target.disabled=!ready;
 }
 function clearPlayback(){for(const s of sources){try{s.stop();}catch{}}sources.clear();next=0;}
 function updateControls(s){
   const routes=s.routes||[],blocked=s.blocked||[],key=JSON.stringify([routes,blocked]);
   if(key!==choiceKey){
     choiceKey=key;target.replaceChildren(new Option("Select voice station",""));
     const all=new Option("All stations — pending","");all.disabled=true;target.add(all);
     for(const route of routes){const v=JSON.stringify([route.peer,route.to]);target.add(new Option(route.name,v));}
     for(const peer of blocked){const option=new Option(peer.name+" — "+peer.reason,"blocked:"+peer.peer);option.disabled=true;target.add(option);}
   }
   target.value=s.selected?JSON.stringify(s.selected):"";
   relay.checked=!!s.relay;window.RadioChat?.syncRelay();
   const speaker=root.querySelector("#voice-speaker"),selectedRoute=routes.find(r=>s.selected&&r.peer===s.selected[0]&&r.to===s.selected[1]);
   if(speaker)speaker.textContent="Receiving from: "+(s.rx&&selectedRoute?selectedRoute.name:"—");
   tx.classList.toggle("active",s.tx);rx.classList.toggle("active",s.rx);
   tx.textContent=s.tx?"TX · Sending":"TX · Off";
   rx.textContent=s.rx?"RX · Receiving":"RX · Off";
   if(receiving&&!s.rx)clearPlayback();
   receiving=!!s.rx;
   if(active&&!s.tx)mute();
   target.disabled=!ready||held;
   ptt.disabled=!ready||!s.selected||receiving;
   status.textContent=s.error||(!routes.length?(blocked.length?blocked[0].name+": "+blocked[0].reason:"No connected voice-capable peers"):s.selected?"Ready · PC audio only":"Select a station");
 }
 function play(raw){
   if(!receiving||held||!ctx||ctx.state!=="running"||raw.byteLength!==1280)return;
   if(next-ctx.currentTime>.16)return;
   const b=ctx.createBuffer(1,640,16000),channel=b.getChannelData(0),v=new DataView(raw);
   for(let i=0;i<640;i++)channel[i]=v.getInt16(i*2,true)/32768;
   const s=ctx.createBufferSource();s.buffer=b;s.connect(gain);sources.add(s);s.onended=()=>sources.delete(s);
   next=Math.max(ctx.currentTime+.015,next);s.start(next);next+=.04;
 }
 function disconnected(){
   mute();clearPlayback();ready=false;receiving=false;choiceKey="";target.replaceChildren(new Option("Connect voice first",""));
   ptt.disabled=true;target.disabled=true;relay.disabled=true;relay.checked=false;tx.classList.remove("active");rx.classList.remove("active");tx.textContent="TX · Off";rx.textContent="RX · Off";enable.disabled=false;enable.textContent="Enable voice";status.textContent="Voice disconnected";const speaker=root.querySelector("#voice-speaker");if(speaker)speaker.textContent="Receiving from: —";window.RadioChat?.syncRelay();
 }
 enable.addEventListener("click",async()=>{
   if(socket){const old=socket;socket=null;old.close();disconnected();return;}
   enable.disabled=true;
   try{
     if(!ctx){ctx=new AudioContext({sampleRate:16000});if(ctx.sampleRate!==16000)throw Error("16 kHz audio unavailable");gain=ctx.createGain();updateVolume();gain.connect(ctx.destination);await ctx.audioWorklet.addModule("voice-worklet.js");}
     if(window.RadioAudioDevices)await window.RadioAudioDevices.applyOutput(ctx);
     await ctx.resume();
     const ws=new WebSocket("ws://"+location.host+"/api/v1/voice");socket=ws;ws.binaryType="arraybuffer";
     ws.onopen=()=>{if(socket!==ws)return;ready=true;enable.disabled=false;enable.textContent="Disable voice";relay.disabled=false;window.RadioChat?.syncRelay();status.textContent="Select a verified station";};
     ws.onmessage=e=>{if(socket!==ws)return;if(typeof e.data==="string"){try{const s=JSON.parse(e.data);if(s.type==="status")updateControls(s);}catch{}}else play(e.data);};
     ws.onclose=()=>{if(socket===ws){socket=null;disconnected();}};
     ws.onerror=()=>{status.textContent="Voice connection failed";ws.close();};
   }catch(e){if(ctx){try{await ctx.close();}catch{}ctx=null;gain=null;}enable.disabled=false;status.textContent=e.message||"Audio unavailable";}
 });
 target.addEventListener("change",()=>{mute();clearPlayback();let route=[];try{route=JSON.parse(target.value);}catch{}send({action:"select",peer:route[0]||null,to:route[1]??null});});
 relay.addEventListener("change",()=>send({action:"relay",enabled:relay.checked}));
 volume.addEventListener("input",()=>updateVolume());
 volume.addEventListener("change",()=>updateVolume(true));
 async function press(){
   if(held||ptt.disabled||!ready||receiving)return;
   held=true;const token=++epoch;ptt.classList.add("voice-held");ptt.setAttribute("aria-pressed","true");target.disabled=true;
   try{
     const mic=await navigator.mediaDevices.getUserMedia(window.RadioAudioDevices?window.RadioAudioDevices.inputConstraints():{audio:{channelCount:1,echoCancellation:true,noiseSuppression:true,autoGainControl:true}});
     if(!held||token!==epoch){mic.getTracks().forEach(t=>t.stop());return;}
     stream=mic;
     source=ctx.createMediaStreamSource(stream);node=new AudioWorkletNode(ctx,"rb-ptt",{numberOfInputs:1,numberOfOutputs:1,outputChannelCount:[1]});
     node.port.onmessage=e=>{if(held&&active&&socket?.readyState===WebSocket.OPEN&&socket.bufferedAmount<5120)socket.send(e.data);};
     send({action:"start"});active=true;source.connect(node);node.connect(ctx.destination);
     timer=setTimeout(mute,60000);
   }catch(e){mute();status.textContent=e.message||"Microphone unavailable";}
 }
 ptt.addEventListener("pointerdown",e=>{if(e.button!==0)return;e.preventDefault();ptt.setPointerCapture(e.pointerId);press();});
 for(const n of ["pointerup","pointercancel","lostpointercapture"])ptt.addEventListener(n,mute);
 ptt.addEventListener("keydown",e=>{if(e.key===" "||e.key==="Enter"){e.preventDefault();if(!e.repeat)press();}});
 ptt.addEventListener("keyup",e=>{if(e.key===" "||e.key==="Enter"){e.preventDefault();mute();}});
 ptt.addEventListener("blur",mute);window.addEventListener("blur",mute);window.addEventListener("pagehide",()=>{mute();socket?.close();});document.addEventListener("visibilitychange",()=>{if(document.hidden){mute();clearPlayback();}});
})();
