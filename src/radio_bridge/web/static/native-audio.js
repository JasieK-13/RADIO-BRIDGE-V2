/* Station-native audio. Browser PC voice preferences remain independent. */
(function(){
  const api="/api/v1/native-audio", panel="[data-native-gateway]";
  const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const formatKey=d=>JSON.stringify([d.backend,d.identifier??d.name,d.rate,d.channels]);
  const formatText=d=>d.backend+" · "+d.rate+" Hz · "+d.channels+" ch";
  const label=d=>d?d.name+" · "+formatText(d):"No device saved";
  const states={idle:"Disabled",stopped:"Disabled",monitoring:"Monitoring",receiving:"Receiving",
    forwarding:"Forwarding",busy:"Busy",fault:"Fault",tone:"Playing test tone",send:"Manual send",listen:"Manual listen"};
  const gateFields=[
    ["threshold_dbfs","Open threshold (dBFS)",-42,-85,-3],
    ["hysteresis_db","Hysteresis (dB)",4,1,24],
    ["activation_ms","Activation delay (ms)",120,20,2000],
    ["hang_ms","Hang time (ms)",450,80,5000],
    ["maximum_seconds","Maximum burst (s)",30,1,45]
  ];
  const draft={input:{},output:{}};
  const expanded=new Set();
  let snapshot={settings:{},peers:[],session:{state:"idle"}}, devices={}, feedback="", loaded=false, busy=false;
  let peer="", mode="receive", routeHTML="";
  const button=(action,title)=>'<button type="button" data-native-action="'+action+'">'+title+'</button>';
  const meter=()=>'<meter min="-85" max="0" value="-85" aria-label="Software audio level in dBFS" data-native-meter></meter>';
  const details=(id,title,body)=>'<details data-native-details="'+id+'" '+(expanded.has(id)?"open":"")+
    '><summary>'+title+'</summary>'+body+'</details>';
  const formatMenu=(slot,group)=>{
    const rows=group?.formats||[], saved=snapshot.settings[slot], chosen=draft[slot].format;
    const match=rows.find(d=>formatKey(d)===chosen) ||
      rows.find(d=>saved && draft[slot].group===undefined && formatKey(d)===formatKey(saved)) || group?.recommended;
    return rows.map(d=>'<option value="'+esc(formatKey(d))+'" '+(d===match?"selected":"")+'>'+
      esc(formatText(d))+'</option>').join("");
  };
  const groupIndex=(slot, groups)=>{
    if(draft[slot].group!==undefined)return draft[slot].group;
    const saved=snapshot.settings[slot];
    return saved?groups.findIndex(g=>g.formats.some(f=>formatKey(f)===formatKey(saved))):-1;
  };
  function content(){
    const slots=[["input","Capture"],["output","Playback"]];
    const chosen=slots.map(([slot,title])=>{
      const groups=devices[slot]||[], index=groupIndex(slot,groups);
      return '<label>'+title+' device <select data-native-device="'+slot+'"><option value="-1">Select a device</option>'+
        groups.map((g,i)=>{
          const d=g.recommended;
          const suffix=groups.some(other=>other!==g&&other.name===g.name)?
            " · "+d.backend+(d.identifier?" · "+d.identifier:""):"";
          return '<option value="'+i+'" '+(index===i?"selected":"")+'>'+esc(g.name+suffix)+'</option>';
        }).join("")+
        '</select></label><small>Saved · '+esc(label(snapshot.settings[slot]))+'</small>'+button("save-"+slot,"Save "+title.toLowerCase());
    }).join("");
    const formats=slots.map(([slot,title])=>{
      const groups=devices[slot]||[], selection=groups[groupIndex(slot,groups)];
      const low=(draft[slot].latency??snapshot.settings[slot]?.latency)==="low";
      return '<label>'+title+' backend / format <select data-native-format="'+slot+'">'+formatMenu(slot,selection)+'</select></label>'+
        '<label>'+title+' latency <select data-native-latency="'+slot+'"><option value="default">Driver default</option>'+
        '<option value="low" '+(low?"selected":"")+'>Low</option></select></label>';
    }).join("");
    const gate=gateFields.map(([id,title,fallback,min,max])=>'<label>'+title+' <input type="number" data-native-gate="'+id+
      '" min="'+min+'" max="'+max+'" value="'+esc(snapshot.settings.gate?.[id]??fallback)+'"></label>').join("");
    return '<h3>Background radio gateway audio</h3>'+button("refresh","Refresh audio devices")+chosen+
      details("advanced","Advanced audio options",formats)+
      '<p>'+button("probe","Test saved devices")+button("meter","Check input level")+button("tone","Play local tone")+'</p>'+
      '<small>Input check runs for 15 s. Tone plays to the saved output. Choose physical speakers or headphones.</small>'+
      '<div>'+meter()+' <output data-native-level>—</output></div>'+
      '<small data-native-audio-feedback role="status"></small>'+
      details("gate","Software squelch",gate+button("save-gate","Save squelch")+
      '<small>Set the threshold above the idle audio level. dBFS measures PCM amplitude.</small>')+
      details("manual","Manual sessions and diagnostics",'<small>Select a verified peer in the Gateway strip.</small>'+
      '<div class="actions">'+button("listen","Listen for 30 s")+button("send","Send IP audio for 30 s")+
      button("stop","Stop")+'</div><small data-native-diagnostics role="status"></small>');
  }
  function diagnostics(){
    const s=snapshot.session;
    const q=s.queue_admitted==null?"":"Queue "+s.queue_depth+" (peak "+s.queue_peak+
      "), admitted "+s.queue_admitted+", evicted "+s.queue_evicted+", stale "+s.queue_stale+
      ", stop cleanup "+s.queue_shutdown_cleared;
    const age=s.playout_age_ms==null?"":"Estimated local playout age "+s.playout_age_ms+" ms";
    return [feedback,s.error,states[s.state],
      s.captured==null?"":"Captured "+s.captured+", played "+s.played+", stale "+s.stale+
      ", underruns "+s.underruns+", overruns "+s.overruns,q,age].filter(Boolean).join(" · ");
  }
  function status(){
    const s=snapshot.session, strip=document.querySelector("#gateway-console");
    if(strip){
      const peers='<option value="">Choose verified peer</option>'+snapshot.peers.map(r=>
        '<option value="'+esc(r.id)+'">'+esc(r.name)+'</option>').join("");
      const route=strip.querySelector("[data-native-peer]");
      const modes=strip.querySelector("[data-native-mode]");
      if(peers!==routeHTML){route.innerHTML=peers;routeHTML=peers;}
      const armed=s.active&&["forward","receive"].includes(s.mode);
      route.value=armed?s.peer:peer;
      modes.value=armed?s.mode:mode;
      route.disabled=modes.disabled=busy||s.active;
      strip.querySelector("[data-native-action=arm]").disabled=busy||s.active||!snapshot.peers.some(r=>r.id===peer);
      strip.querySelector("[data-native-action=stop]").disabled=busy||!s.active;
    }
    const input=["forward","send","meter"].includes(s.mode)&&s.active;
    const playback=["receive","listen"].includes(s.mode)&&s.active;
    const level=s.level_live&&s.rms_dbfs!=null?s.rms_dbfs.toFixed(1)+" dBFS":"—";
    const text=(states[s.state]||"Disabled")+(s.error?" · "+s.error:feedback?" · "+feedback:"");
    for(const el of document.querySelectorAll("[data-native-strip-status]"))el.textContent=text;
    for(const el of document.querySelectorAll("[data-native-diagnostics]"))el.textContent=diagnostics();
    for(const el of document.querySelectorAll("[data-native-audio-feedback]"))el.textContent=s.error||feedback;
    for(const el of document.querySelectorAll("[data-native-meter]"))el.value=input&&s.level_live?(s.rms_dbfs??-85):-85;
    for(const el of document.querySelectorAll("[data-native-level]"))el.textContent=input?level:"—";
    for(const el of document.querySelectorAll("[data-native-receiver]"))el.textContent=input?"Native capture · "+text:"Native capture disabled";
    for(const el of document.querySelectorAll("[data-native-transmitter]"))el.textContent=playback?
      (s.level_live?"Playing IP audio · "+level:"IP playback · "+text):
      s.active&&s.mode==="tone"?"Local tone test":"IP playback disabled";
  }
  function refreshPanels(){
    for(const p of document.querySelectorAll(panel))p.innerHTML=content();
    status();
  }
  async function request(action,payload){
    const init=action?{method:"POST",headers:{"Content-Type":"application/json","X-Radio-Bridge":"local-ui"},
      body:JSON.stringify({action,payload})}:{};
    const response=await fetch(api+(payload?.refresh?"?refresh=true":""),{...init,signal:AbortSignal.timeout(8000)});
    const value=await response.json();
    if(!response.ok)throw Error(typeof value.detail==="string"?value.detail:"Native audio request failed");
    return value;
  }
  document.addEventListener("toggle",e=>{
    const id=e.target.dataset?.nativeDetails;
    if(id){if(e.target.open)expanded.add(id);else expanded.delete(id);}
  },true);
  document.addEventListener("rb-window-content",status);
  document.addEventListener("change",e=>{
    const el=e.target, {nativeDevice,nativeFormat,nativeLatency,nativePeer,nativeMode}=el.dataset;
    if(nativePeer!==undefined){peer=el.value;status();}
    if(nativeMode!==undefined)mode=el.value;
    if(nativeDevice){
      draft[nativeDevice]={group:Number(el.value)};
      const group=devices[nativeDevice]?.[Number(el.value)];
      const advancedMenu=el.closest(panel).querySelector('[data-native-format="'+nativeDevice+'"]');
      advancedMenu.innerHTML=formatMenu(nativeDevice,group);
    }
    if(nativeFormat)draft[nativeFormat].format=el.value;
    if(nativeLatency)draft[nativeLatency].latency=el.value;
  });
  document.addEventListener("click",async event=>{
    const control=event.target.closest("[data-native-action]");
    if(!control||busy)return;
    const operation=control.dataset.nativeAction;
    const root=control.closest(panel);
    busy=true;
    feedback="";
    status();
    try{
      if(operation==="refresh"){
        snapshot=await request(null,{refresh:true});
        devices=snapshot.devices||{};
        draft.input={};draft.output={};
        feedback=snapshot.device_error||(!devices.input?.length&&!devices.output?.length?
          "No compatible, unambiguous device formats found.":"");
      }else if(operation==="save-gate"){
        const settings={};
        for(const el of root.querySelectorAll("[data-native-gate]"))settings[el.dataset.nativeGate]=Number(el.value);
        snapshot=await request("save_gate",{settings});
        feedback="Software squelch saved";
      }else if(operation.startsWith("save-")){
        const direction=operation.slice(5);
        const slot=Number(root.querySelector('[data-native-device="'+direction+'"]').value);
        const selected=root.querySelector('[data-native-format="'+direction+'"]').value;
        const device=devices[direction]?.[slot]?.formats.find(d=>formatKey(d)===selected);
        if(!device)throw Error("Choose an available device");
        const latency=root.querySelector('[data-native-latency="'+direction+'"]').value;
        snapshot=await request("save",{direction,device:{...device,latency}});
        draft[direction]={};
        feedback="Device saved";
      }else if(operation==="probe"){
        snapshot=await request("probe",{});
        feedback=Object.entries(snapshot.device_test).map(([key,value])=>
          (key==="input"?"Capture":"Playback")+" · "+value).join(" · ");
      }else if(operation==="meter"||operation==="tone"){
        if(operation==="tone"&&!window.confirm("Play a local tone through the saved speakers or headphones?"))return;
        snapshot=await request("preview",{direction:operation});
      }else if(operation==="stop"){
        snapshot=await request("stop",{});
      }else{
        if((operation==="send"||(operation==="arm"&&mode==="forward"))&&
           !window.confirm("Send selected capture audio only to this verified peer over IP? Keep capture isolated from the receiving speaker or playback cable."))return;
        snapshot=await request(operation==="arm"?"arm":"start",{direction:operation==="arm"?mode:operation,peer});
      }
      loaded=true;
      refreshPanels();
    }catch(error){feedback=error.message;}
    finally{busy=false;status();}
  });
  async function poll(){
    if(!busy){
      try{
        const response=await request();
        if(!busy){
          snapshot=response;
          if(!loaded){loaded=true;refreshPanels();}
          status();
        }
      }catch(error){feedback=error.message;status();}
    }
    setTimeout(poll,700);
  }
  window.RadioNativeAudio={
    html:()=>'<div data-native-gateway>'+content()+'</div>',
    receiver:()=>'<small data-native-receiver>Native capture disabled</small><div>'+meter()+
      ' <output data-native-level>—</output></div>',
    transmitter:()=>'<small data-native-transmitter>IP playback disabled</small>',
    update:status
  };
  if(location.protocol==="http:"||location.protocol==="https:")setTimeout(poll,400);
})();
