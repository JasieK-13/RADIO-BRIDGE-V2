/* Station-native gateway controls. Browser PC voice keeps its own settings. */
(function(){
  const rootSelector="[data-native-gateway]";
  const url="/api/v1/native-audio";
  const escape=value=>String(value??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const key=device=>JSON.stringify([device.backend,device.identifier??device.name,device.rate,device.channels]);
  const description=device=>device?device.name+" · "+device.backend+" · "+device.rate+" Hz · "+device.channels+" ch":"No device saved";
  let snapshot={settings:{},peers:[],session:{state:"idle"}}, formats={}, feedback="", busy=false;
  const selected={input:"",output:"",peer:""};
  const choose=(direction,label)=>{
    const rows=formats[direction]||[];
    const saved=snapshot.settings[direction];
    const id=selected[direction];
    return '<label>'+label+' <select data-native-choice="'+direction+'"><option value="">Choose a format</option>'+
      rows.map((device,i)=>'<option value="'+i+'" '+(key(device)===(id||(saved?key(saved):""))?"selected":"")+'>'+
        escape(description(device))+'</option>').join("")+'</select></label>'+
      '<button type="button" data-native-action="save-'+direction+'">Save '+label.toLowerCase()+'</button>'+
      '<small>Saved · '+escape(description(saved))+'</small>';
  };
  function content(){
    return '<p>Manual IP audio using station devices. Browser PC voice has separate controls.</p>'+
      '<button type="button" data-native-action="refresh">Refresh devices and peers</button>'+
      choose("input","Capture")+choose("output","Playback")+
      '<label>Verified peer <select data-native-choice="peer"><option value="">Choose a peer</option>'+
      snapshot.peers.map(peer=>'<option value="'+escape(peer.id)+'" '+(selected.peer===peer.id?"selected":"")+'>'+
        escape(peer.name)+'</option>').join("")+'</select></label>'+
      '<div class="actions"><button type="button" data-native-action="listen">Listen for 30 s</button>'+
      '<button type="button" data-native-action="send">Send IP audio for 30 s</button>'+
      '<button type="button" data-native-action="stop">Stop</button></div>'+
      '<small data-native-status role="status">'+escape(statusText())+'</small>';
  }
  function statusText(){
    const s=snapshot.session;
    const level=s.rms_dbfs==null?"":", RMS "+s.rms_dbfs.toFixed(1)+" dBFS, peak "+s.peak;
    return [feedback,s.error,s.state+(s.captured==null?"":", captured "+s.captured+", played "+s.played+
      ", dropped "+s.dropped+", stale "+s.stale+", underruns "+s.underruns+", overruns "+s.overruns+level)]
      .filter(Boolean).join(" · ");
  }
  function updateStatus(){
    for(const node of document.querySelectorAll("[data-native-status]")){
      const text=statusText();
      if(node.textContent!==text)node.textContent=text;
    }
  }
  async function request(action,payload){
    const init=action?{method:"POST",headers:{"Content-Type":"application/json","X-Radio-Bridge":"local-ui"},
      body:JSON.stringify({action,payload})}:{};
    const response=await fetch(url+(payload?.refresh?"?refresh=true":""),{...init,signal:AbortSignal.timeout(8000)});
    const value=await response.json();
    if(!response.ok)throw Error(typeof value.detail==="string"?value.detail:"Native audio request failed");
    return value;
  }
  document.addEventListener("change",event=>{
    const choice=event.target.dataset.nativeChoice;
    if(!choice)return;
    const value=event.target.value;
    selected[choice]=choice==="peer"?value:(value===""?"":key(formats[choice][Number(value)]));
  });
  document.addEventListener("click",async event=>{
    const button=event.target.closest("[data-native-action]");
    if(!button||(busy&&button.dataset.nativeAction!=="stop"))return;
    const operation=button.dataset.nativeAction;
    const root=button.closest(rootSelector);
    busy=true;
    feedback="";
    try{
      if(operation==="refresh"){
        snapshot=await request(null,{refresh:true});
        formats=snapshot.formats||{};
        feedback=snapshot.device_error||(!formats.input?.length&&!formats.output?.length?
          "No compatible, unambiguous device formats found.":"");
      }else if(operation.startsWith("save-")){
        const direction=operation.slice(5);
        const picked=root.querySelector('[data-native-choice="'+direction+'"]').value;
        if(picked==="")throw Error("Choose an available format");
        snapshot=await request("save",{direction,device:formats[direction][Number(picked)]});
      }else if(operation==="stop"){
        snapshot=await request("stop",{});
      }else{
        if(operation==="send"&&!window.confirm("Send selected capture audio to this verified peer over IP?"))return;
        snapshot=await request("start",{direction:operation,peer:selected.peer});
      }
      for(const panel of document.querySelectorAll(rootSelector))panel.innerHTML=content();
    }catch(error){feedback=error.message;updateStatus();}
    finally{busy=false;}
  });
  async function poll(){
    const panel=document.querySelector(rootSelector);
    if(panel?.getClientRects().length&&!busy){
      try{
        const status=await request();
        if(!busy){
          snapshot.session=status.session;
          if(!snapshot.loaded){
            snapshot={...status,loaded:true};
            panel.innerHTML=content();
          }
          updateStatus();
        }
      }catch(error){feedback=error.message;updateStatus();}
    }
    setTimeout(poll,700);
  }
  window.RadioNativeAudio={html:()=>'<div data-native-gateway>'+content()+'</div>'};
  setTimeout(poll,700);
})();
