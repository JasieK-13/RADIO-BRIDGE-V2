/* Browser-local audio device choices. Never capture on page load. */
(function(){
 "use strict";
 const key="radio-bridge.audio.devices.v1";
 let prefs={input:"",output:""},devices=[],notice="Refresh devices or allow microphone access to reveal device names.",busy=false;
 try{const p=JSON.parse(localStorage.getItem(key)||"null");for(const k of ["input","output"])if(typeof p?.[k]==="string"&&p[k].length<=1024)prefs[k]=p[k];}catch{}
 const media=()=>navigator.mediaDevices;
 const supportsOutput=()=>typeof AudioContext!=="undefined"&&typeof AudioContext.prototype.setSinkId==="function";
 function save(){try{localStorage.setItem(key,JSON.stringify(prefs));}catch{notice="Preferences applied for this session; storage unavailable.";}}
 function html(){return '<div id="rb-audio-devices"><h3>PC audio devices</h3><label for="rb-audio-input">Microphone / input</label><select id="rb-audio-input"></select><label for="rb-audio-output">Speakers / headphones / output</label><select id="rb-audio-output"></select><div class="actions"><button type="button" id="rb-audio-refresh">Refresh devices</button><button type="button" id="rb-audio-permission">Allow microphone access</button></div><small id="rb-audio-status" role="status"></small><small>Input applies on the next TX hold. Output applies when you disable and re-enable PC voice. Use headphones or speakers only for this trial; disconnect RF transmit hardware.</small></div>';}
 function choices(kind,selected){
   const list=[{id:"",label:"System default"}],seen=new Set(["","default"]);
   for(const d of devices){if(d.kind!==kind||seen.has(d.deviceId)||!d.deviceId)continue;seen.add(d.deviceId);list.push({id:d.deviceId,label:d.label||((kind==="audioinput"?"Microphone ":"Output ")+list.length)});}
   if(selected&&!seen.has(selected))list.push({id:selected,label:"Saved device (not currently listed)"});
   return list;
 }
 function paint(){
   const root=document.getElementById("rb-audio-devices");if(!root)return;
   for(const [k,kind] of [["input","audioinput"],["output","audiooutput"]]){
     const select=root.querySelector("#rb-audio-"+k);if(!select)continue;
     // Do not replace a focused native dropdown during an enumeration refresh.
     if(document.activeElement!==select||!select.options.length){
       select.replaceChildren(...choices(kind,prefs[k]).map(d=>{const option=new Option(d.label,d.id);option.disabled=k==="output"&&!supportsOutput()&&!!d.id;return option;}));select.value=prefs[k];
     }
     select.disabled=busy||!media();
   }
   for(const id of ["rb-audio-refresh","rb-audio-permission"])root.querySelector("#"+id).disabled=busy||!media();
   root.querySelector("#rb-audio-status").textContent=notice+(!supportsOutput()?" This browser uses system-default output; use Chrome or Edge for per-device routing.":"");
 }
 async function refresh(permission=false){
   if(busy)return;busy=true;paint();let stream;
   try{
     if(!media()?.enumerateDevices)throw Error("Audio device access unavailable in this browser.");
     if(permission){if(window.RadioVoiceActive?.())throw Error("Disable PC voice before requesting microphone access.");stream=await media().getUserMedia({audio:true});}
     devices=await media().enumerateDevices();
     notice="Device list updated. Choices are saved in this browser.";
   }catch(e){notice=e.message||"Unable to list audio devices.";}
   finally{if(stream)for(const track of stream.getTracks())track.stop();busy=false;paint();}
 }
 function inputConstraints(){
   const audio={channelCount:1,echoCancellation:true,noiseSuppression:true,autoGainControl:true};
   if(prefs.input)audio.deviceId={exact:prefs.input};
   return {audio};
 }
 async function applyOutput(ctx){
   if(typeof ctx.setSinkId==="function"){await ctx.setSinkId(prefs.output||"");}
   else if(prefs.output)throw Error("Selected output unsupported in this browser. Select System default or use Chrome/Edge.");
 }
 document.addEventListener("change",e=>{
   const k=e.target?.id==="rb-audio-input"?"input":e.target?.id==="rb-audio-output"?"output":null;
   if(!k||typeof e.target.value!=="string"||e.target.value.length>1024)return;
   prefs[k]=e.target.value;notice=k==="input"?"Input saved; applies on next TX.":"Output saved; disable and re-enable PC voice to apply.";save();paint();
 });
 document.addEventListener("click",e=>{if(e.target?.id==="rb-audio-refresh")refresh();else if(e.target?.id==="rb-audio-permission")refresh(true);});
 document.addEventListener("rb-window-content",()=>paint());
 media()?.addEventListener?.("devicechange",()=>refresh());
 window.RadioAudioDevices={html,inputConstraints,applyOutput,refresh,paint};
 // Enumeration is read-only; permissions are requested only via explicit user actions.
 if(location.protocol!=="file:")refresh();
})();
