/* Local operational map, position editor and existing message animations. */
(function(){
  const appearance=window.RadioMapAppearance;
  const network=window.RadioNetworkMap, renderers=window.RadioMapRenderers;
  const preferenceKey="radio-bridge.network-map.v1";
  let preferences;
  try{preferences=network.preferences(JSON.parse(window.localStorage.getItem(preferenceKey)));}catch{preferences=network.preferences();}
  const LAYERS=preferences.layers;
  const LAYER_ITEMS=[["stations","Stations"],["links","Direct IP links"],["reference","Reference lines"],
    ["rx","RX demo"],["tx","TX demo"],["estimate","Inferred demo"],["gps","GPS reports"],
    ["trail","GPS trail"],["activity","Message activity"]];
  const tracker=network.activityTracker();
  let lastState=null, model=null, attachScheduled=false, recent=[], fresh=true, resync=false;
  let container=null, leaf=null, fallback=null, fallbackEl=null, tileFailure=false, observer=null;
  let search="", activityFilter="all", selected=null, appearanceRevision=0;
  let paths=new Map(), expiryDeadline=Infinity, expiryTimer=null;
  let draftStation="local",draftLat="",draftLon="",draftsInit=false;
  let newNameDraft="",newLatDraft="",newLonDraft="",newFakeDraft=false;
  let autoKey="",autoTimer=null,probing=false,lastAutoFix=null;
  const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const fmt=(n,d)=>n==null||!Number.isFinite(n)?"—":Number(n).toFixed(d);
  const fmtAccuracy=m=>m==null||!Number.isFinite(m)?"unknown accuracy":(m>=1000?"±"+(m/1000).toFixed(1)+" km":"±"+Math.round(m)+" m");
  const stationById=(state,id)=>(state.stations||[]).find(s=>s.id===id);
  const activity=new Map(),geometryCache=new WeakMap();
  const PULSE_MS=900,FLASH_MS=3200,MAX_PULSES=16,PER_DIRECTION=2,MIN_SPACING=180,pulses=[];
  let pulseFrame=null;
  const clock=()=>window.performance?.now?.()??Date.now();
  const routeKey=(from,to)=>JSON.stringify([from,to]);
  function pulseProgress(elapsed){return Math.max(0,Math.min(1,elapsed/PULSE_MS));}
  function directedLink(state,from,to){
    if(!state||!from||!to||from===to)return null;
    const link=state instanceof Map?state.get(routeKey(from,to))||state.get(routeKey(to,from)):
      (state.links||[]).find(l=>((l.from===from&&l.to===to)||(l.from===to&&l.to===from))&&Array.isArray(l.path)&&l.path.length>1);
    return link?{link,reverse:link.from!==from}:null;
  }
  // Precompute cumulative lengths; use fractional SVG coordinates rather than
  // Leaflet's rounded marker positions on every frame.
  function buildGeometry(points){
    const lengths=[0];let total=0;
    for(let i=1;i<points.length;i++){total+=Math.hypot(points[i][0]-points[i-1][0],points[i][1]-points[i-1][1]);lengths.push(total);}
    return {points,lengths,total};
  }
  function sampleGeometry(g,fraction){
    if(!g.points.length)return null;
    if(!g.total)return g.points[0];
    const distance=Math.max(0,Math.min(1,fraction))*g.total;
    let lo=1,hi=g.points.length-1;while(lo<hi){const mid=(lo+hi)>>1;if(g.lengths[mid]<distance)lo=mid+1;else hi=mid;}
    const a=g.points[lo-1],b=g.points[lo],len=g.lengths[lo]-g.lengths[lo-1],t=len?(distance-g.lengths[lo-1])/len:0;
    return [a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t];
  }
  function pointAlong(points,fraction){return sampleGeometry(buildGeometry(points),fraction);}
  function lanePoint(sample,fraction,reverse,offset=3){
    const p=sample(fraction);if(!p)return null;
    const a=sample(Math.max(0,fraction-.015)),b=sample(Math.min(1,fraction+.015));
    const dx=b[0]-a[0],dy=b[1]-a[1],len=Math.hypot(dx,dy);
    if(!len)return p;
    // Opposite directions use opposite sides of the same displayed link.
    // Taper the offset at the endpoints to meet the station markers.
    const side=(reverse?-1:1)*offset*Math.min(1,fraction*20,(1-fraction)*20);
    return [p[0]-dy/len*side,p[1]+dx/len*side];
  }
  function pulseOpacity(age){return Math.max(0,Math.min(1,age/65,(PULSE_MS-age)/100));}
  function canAdmit(list,from,to,now){
    const active=list.filter(p=>now-p.start<PULSE_MS);
    const same=active.filter(p=>p.from===from&&p.to===to);
    return active.length<MAX_PULSES&&same.length<PER_DIRECTION&&!same.some(p=>now-p.start<MIN_SPACING);
  }
  function removePulse(p){p.svg?.remove();p.svg=null;}
  function clearMessagePulses(){
    if(pulseFrame!==null)window.cancelAnimationFrame?.(pulseFrame);
    pulseFrame=null;for(const p of pulses)removePulse(p);pulses.length=0;
  }
  function prunePulses(now){
    for(let i=pulses.length-1;i>=0;i--)if(now-pulses[i].start>=PULSE_MS){removePulse(pulses[i]);pulses.splice(i,1);}
  }
  function makeCircle(parent){
    const el=document.createElementNS("http://www.w3.org/2000/svg","circle");
    el.setAttribute("class","rb-message-travel");el.setAttribute("r","3.8");el.setAttribute("aria-hidden","true");parent.appendChild(el);return el;
  }
  function projectedGeometry(link){
    const map=leaf.map;
    const zoom=map.getZoom(),origin=map.getPixelOrigin(),key=zoom+"|"+origin.x+"|"+origin.y;
    const cached=geometryCache.get(link);if(cached?.key===key)return cached.geometry;
    const points=link.path.map(x=>{const q=map.project(x,zoom);return [q.x-origin.x,q.y-origin.y];});
    const geometry=buildGeometry(points);geometryCache.set(link,{key,geometry});return geometry;
  }
  function paintMessagePulses(){
    pulseFrame=null;const now=clock();prunePulses(now);
    for(const p of pulses){
      const route=directedLink(paths,p.from,p.to);
      if(!LAYERS.activity||!LAYERS.stations||!route||(p.kind&&p.kind!==route.link.kind)){removePulse(p);continue;}
      const age=now-p.start,fraction=route.reverse?1-pulseProgress(age):pulseProgress(age);
      let parent=null,sample=null;
      if(leaf&&container?.isConnected){
        const el=leaf.line(route.link.id);
        parent=el?.parentNode;
        if(parent){const geometry=projectedGeometry(route.link);sample=t=>sampleGeometry(geometry,t);}
      }else if(fallbackEl?.isConnected){
        const path=fallback.line(route.link.id);
        if(path?.getTotalLength){
          parent=path.ownerSVGElement;
          if(p.cachedPath!==path){p.cachedPath=path;p.cachedLength=path.getTotalLength();}
          sample=t=>{const q=path.getPointAtLength(p.cachedLength*t);return [q.x,q.y];};
        }
      }
      if(!parent||!sample){removePulse(p);continue;}
      const xy=lanePoint(sample,fraction,route.reverse);if(!xy||!xy.every(Number.isFinite)){removePulse(p);continue;}
      if(!p.svg||p.svg.parentNode!==parent){removePulse(p);p.svg=makeCircle(parent);}
      p.svg.setAttribute("cx",xy[0].toFixed(3));p.svg.setAttribute("cy",xy[1].toFixed(3));p.svg.setAttribute("opacity",String(pulseOpacity(age)));
    }
    if(pulses.length)pulseFrame=window.requestAnimationFrame(paintMessagePulses);
  }
  function animateMessageLink(from,to,kind){
    if(resync||!from||!to||from===to||(!LAYERS.links&&!LAYERS.reference)||!LAYERS.activity||!LAYERS.stations||document.hidden||!window.requestAnimationFrame||window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches)return false;
    const now=clock();prunePulses(now);
    // Coalesce busy directions rather than replaying a backlog or evicting
    // an animation already travelling in the opposite direction.
    if(!canAdmit(pulses,from,to,now))return false;
    pulses.push({from,to,kind,start:now,svg:null});
    if(pulseFrame===null)pulseFrame=window.requestAnimationFrame(paintMessagePulses);
    return true;
  }
  function flashPhase(elapsed){return elapsed>=0&&elapsed<FLASH_MS&&Math.floor(elapsed/400)%2===0;}
  function syncMessageFlashes(){
    const now=clock();
    for(const el of document.querySelectorAll("[data-rb-message-station]")){
      const t=activity.get(el.dataset.rbMessageStation);
      el.classList.toggle("rb-message-flashing",!!t&&flashPhase(now-t.start));
    }
  }
  function clearMessageFlashes(){
    for(const t of activity.values())window.clearTimeout(t.timer);
    activity.clear();syncMessageFlashes();
  }
  function flashMessageStation(id){
    if(resync||typeof id!=="string"||!id||!LAYERS.activity||document.hidden)return false;
    const now=clock(),old=activity.get(id);
    // Messages arriving during an active four-flash burst share that burst.
    // Do not reset its phase or keep the marker illuminated indefinitely.
    if(old&&now-old.start<FLASH_MS)return false;
    if(old)window.clearTimeout(old.timer);
    const t={start:now,timer:null};activity.set(id,t);
    function tick(){
      if(activity.get(id)!==t)return;
      const elapsed=clock()-t.start;
      if(elapsed>=FLASH_MS){activity.delete(id);syncMessageFlashes();return;}
      syncMessageFlashes();t.timer=window.setTimeout(tick,Math.max(1,400-elapsed%400));
    }
    tick();return true;
  }
  document.addEventListener("visibilitychange",()=>{if(document.hidden){clearMessagePulses();clearMessageFlashes();}});
  function distanceM(lat1,lon1,lat2,lon2){
    const r=6371000,dLat=(lat2-lat1)*Math.PI/180,dLon=(lon2-lon1)*Math.PI/180;
    const x=dLon*Math.cos((lat1+lat2)*Math.PI/360),y=dLat;
    return Math.sqrt(x*x+y*y)*r;
  }

  function autoLocation(state){
    return state.settings&&state.settings.autoLocation?state.settings.autoLocation:{enabled:false,interval_minutes:5};
  }

  function deviceNote(state){
    const st=stationById(state,state.station&&state.station.id);
    const auto=autoLocation(state);
    let line="";
    if(st&&st.source==="device"){
      line='Device estimate applied · '+fmtAccuracy(st.accuracy_m)+
        (st.updated_at?" · "+esc(st.updated_at.replace("T"," ").slice(0,19)):"");
    }
    if(auto.enabled){
      line+=(line?" · ":"")+"Auto probe every "+auto.interval_minutes+" min";
    }
    return line?'<small>'+line+'</small>':"";
  }

  function stationList(state){
    const local=state.station;
    const rows=(state.stations||[]).filter(s=>s.source!=="shared").map(s=>{
      const isLocal=s.id===local.id;
      const coords=(typeof s.latitude==="number")?fmt(s.latitude,4)+", "+fmt(s.longitude,4):"no position";
      const badge=s.source==="fake"?'<span class="fake-badge">FAKE</span>':"";
      return '<div class="mini-item station-row">'+esc(s.name)+badge+
        (isLocal?' <small class="muted">(local station)</small>':'')+
        '<small>'+coords+' · '+esc(s.source==="fake"?"fake test station":s.source)+'</small>'+
        (isLocal?'':'<button type="button" data-remove-id="'+esc(s.id)+'">Remove</button>')+
        '</div>';
    });
    return '<h3>Stations</h3><div class="mini-list station-list">'+
      (rows.join("")||'<small>No stations configured. Add one above or use device location for the local station.</small>')+
      '</div><small>Manual and test entries stay local. View verified peers in Network Monitor.</small>';
  }

  function formHtml(state){
    const auto=autoLocation(state);
    const stations=state.stations||[];
    const full=[["local","Local station"]]
      .concat(stations.filter(s=>s.id!==(state.station&&state.station.id)&&s.source!=="shared")
        .map(s=>[s.id,s.name]));
    const sel=full.map(([v,t])=>'<option value="'+esc(v)+'" '+(draftStation===v?"selected":"")+'>'+esc(t)+'</option>').join("");
    return '<form id="map-position-form" class="map-form">'+
      '<label for="map-station">Station</label>'+
      '<select id="map-station" name="station_id">'+sel+'</select>'+
      '<label for="map-lat">Latitude (−90…90)</label>'+
      '<input id="map-lat" name="latitude" type="number" step="any" min="-90" max="90" value="'+esc(draftLat)+'">'+
      '<label for="map-lon">Longitude (−180…180)</label>'+
      '<input id="map-lon" name="longitude" type="number" step="any" min="-180" max="180" value="'+esc(draftLon)+'">'+
      '<div class="actions"><button type="submit">Apply position</button><button type="button" id="map-use-device">Use device location</button></div>'+
      '<label class="auto-row"><input type="checkbox" id="map-auto-location" '+(auto.enabled?"checked":"")+'> Automatically probe device location</label>'+
      '<label for="map-auto-interval">Probe interval (minutes, 1–60)</label>'+
      '<input id="map-auto-interval" name="interval" type="number" min="1" max="60" step="1" value="'+auto.interval_minutes+'">'+
      deviceNote(state)+
      '<small>The local station position can be shared using the existing per-peer controls.</small>'+
      '</form>'+
      '<form id="map-add-station-form" class="map-form">'+
      '<h3>Add station</h3>'+
      '<label for="map-new-name">Name</label>'+
      '<input id="map-new-name" name="name" maxlength="32" value="'+esc(newNameDraft)+'">'+
      '<label for="map-new-lat">Latitude (−90…90)</label>'+
      '<input id="map-new-lat" name="latitude" type="number" step="any" min="-90" max="90" value="'+esc(newLatDraft)+'">'+
      '<label for="map-new-lon">Longitude (−180…180)</label>'+
      '<input id="map-new-lon" name="longitude" type="number" step="any" min="-180" max="180" value="'+esc(newLonDraft)+'">'+
      '<label class="auto-row"><input type="checkbox" id="map-new-fake" name="fake" '+(newFakeDraft?"checked":"")+'> Fake test station (labelled FAKE on the map)</label>'+
      '<div class="actions"><button type="submit">Add station</button></div>'+
      '<small>Stations are entries in your local station list only — no network delivery yet.</small>'+
      '</form>'+
      stationList(state);
  }

  function savePreferences(){
    try{window.localStorage.setItem(preferenceKey,JSON.stringify(preferences));}catch{/* session only */}
  }

  function setState(state, connected=true){
    resync=!fresh&&connected;
    if(fresh&&!connected){clearMessagePulses();clearMessageFlashes();}
    lastState=state;
    fresh=connected;
    model=network.project(state,{fresh});
    recent=tracker.update(state,model);
    const deadline=Math.min(...recent.map(r=>r.expiresAt),
      ...[...model.nodes.values()].map(n=>n.location?.expiresAt ?? Infinity));
    if(deadline!==expiryDeadline){
      if(expiryTimer!==null)window.clearTimeout(expiryTimer);
      expiryDeadline=deadline;
      expiryTimer=Number.isFinite(deadline)?window.setTimeout(()=>{
        expiryDeadline=Infinity;expiryTimer=null;setState(lastState,fresh);
      },Math.max(1,deadline-Date.now())):null;
    }
    if(!draftsInit&&state.stations?.length){
      const local=stationById(state,state.station?.id)||state.stations[0];
      draftLat=String(local.latitude??"");draftLon=String(local.longitude??"");draftsInit=true;
    }
    syncAutoProbe(autoLocation(state));
    scheduleAttach();
  }

  function render(state){
    if(lastState!==state)setState(state,window.RadioProvider?.isConnected?.()??true);
    return '<div class="map-toolbar"><span class="map-label" data-map-status></span>'+
      '<button type="button" data-open="monitor">Network Monitor</button></div>'+
      '<div data-map-mount></div>'+
      '<div class="map-layers">'+LAYER_ITEMS.map(([id,title])=>
        '<label><input type="checkbox" data-map-layer="'+id+'" '+(LAYERS[id]?"checked":"")+'> '+title+'</label>').join("")+'</div>'+
      '<div class="map-link-readout" data-map-links></div>'+
      '<small>Direct IP links show local connections. Dashed reference lines show stored positions. Coverage layers are demonstrations.</small>';
  }

  const stationFields=[
    ["name","Station"],["id","Station ID"],["status","Status"],["location","Position"],
    ["received","Location received"],["latency","Latency"],["since","Connected since"],["lastSeen","Last disconnected"]
  ];
  const stationSection={title:"Station information",body:'<dl class="rb-station-details" data-station-details>'+
    stationFields.map(([id,title])=>'<dt>'+title+'</dt><dd data-field="'+id+'"></dd>').join("")+'</dl>'};
  const filterNames={all:"All stations",connected:"Connected peers",unavailable:"Unavailable peers",manual:"Manual stations",test:"Test stations"};
  const monitorSection={title:"Network Monitor",body:
    '<div class="rb-monitor-controls"><label>Find stations <input id="rb-station-search" type="search" maxlength="64"></label>'+
    '<label>Station filter <select id="rb-station-filter">'+Object.entries(filterNames).map(([key,label])=>
      '<option value="'+key+'">'+label+'</option>').join("")+'</select></label></div>'+
    '<p data-monitor-status></p><ul class="rb-network-stations" aria-label="Stations" data-monitor-stations></ul>'+
    '<div class="rb-monitor-controls"><strong>Local activity</strong><label>Activity filter <select id="rb-activity-filter">'+
    '<option value="all">All activity</option><option value="connection">Connections</option>'+
    '<option value="message">Messages</option></select></label></div>'+
    '<ul class="rb-network-activity" aria-label="Recent local activity" data-monitor-activity></ul>'};

  function setText(el,text){
    if(el && el.textContent!==text)el.textContent=text;
  }

  function selectStation(id){
    if(!model?.nodes.has(id))return;
    selected=id;
    window.RadioWindows.open("station-info",stationSection);
    updateWindows();
  }

  function updateWindows(){
    const details=document.querySelector("[data-station-details]");
    if(details){
      const node=model.nodes.get(selected), loc=node?.location;
      const data=node?{
        name:node.name,id:node.stationId||node.id,status:node.kind==="peer"?"Verified peer · "+node.status:node.status,
        location:loc?.kind==="area"?"Shared area "+fmtAccuracy(loc.accuracy_m):
          loc?fmt(loc.latitude,4)+", "+fmt(loc.longitude,4)+" · "+(loc.source||"manual"):"Position unavailable",
        received:loc?.kind==="area"?loc.updated_at:"—",latency:Number.isFinite(node.latency)?node.latency+" ms":"—",
        since:node.status==="connected"?(node.since||"—"):"—",lastSeen:node.lastSeen||"—"
      }:{name:"Station no longer visible",id:selected};
      for(const [id] of stationFields)setText(details.querySelector('[data-field="'+id+'"]'),data[id]||"—");
    }
    const list=document.querySelector("[data-monitor-stations]");
    if(!list)return;
    const field=document.getElementById("rb-station-search");
    if(document.activeElement!==field && field.value!==search)field.value=search;
    document.getElementById("rb-station-filter").value=preferences.filter;
    document.getElementById("rb-activity-filter").value=activityFilter;
    setText(document.querySelector("[data-monitor-status]"),model.fresh?
      model.links.length+" verified direct "+(model.links.length===1?"connection":"connections"):
      "Backend disconnected · live information unavailable");
    const remaining=new Map([...list.children].map(li=>[li.dataset.stationId,li]));
    for(const node of model.nodes.values()){
      if(!network.matches(node,search.trim().toLowerCase(),preferences.filter))continue;
      let li=remaining.get(node.id);
      if(!li){
        li=document.createElement("li");li.dataset.stationId=node.id;
        const button=document.createElement("button");button.type="button";
        button.addEventListener("click",()=>selectStation(li.dataset.stationId));
        li.append(button,document.createElement("small"));list.append(li);
      }
      remaining.delete(node.id);
      setText(li.firstElementChild,node.name);
      setText(li.lastElementChild,(node.stationId||node.id)+" · "+node.status+(node.location?"":" · position unavailable"));
    }
    for(const li of remaining.values())li.remove();
    const feed=document.querySelector("[data-monitor-activity]");
    const rows=recent.filter(r=>activityFilter==="all"||r.kind===activityFilter);
    const version=rows.map(r=>r.id).join(",");
    if(feed.dataset.version!==version){
      feed.dataset.version=version;
      feed.innerHTML=rows.map(r=>'<li><time>'+esc(String(r.time||"").slice(11,19))+
        '</time> '+esc(r.text)+'</li>').join("")||'<li>No recent activity</li>';
    }
  }

  function scheduleAttach(){
    if(attachScheduled)return;
    attachScheduled=true;
    window.requestAnimationFrame(()=>{attachScheduled=false;attach();});
  }

  function attach(){
    const mount=document.querySelector("[data-map-mount]");
    if(!mount||!model)return;
    const data=renderers.scene(lastState,model,LAYERS,search.trim().toLowerCase(),preferences.filter);
    paths=new Map(data.links.map(link=>{
      const old=paths.get(link.id), signature=JSON.stringify([link.kind,link.path]);
      return [link.id,old?.signature===signature?old:{...link,signature}];
    }));
    if(!window.L||tileFailure){
      if(leaf){
        observer?.disconnect();
        leaf.map.remove();
        leaf=null;observer=null;
      }
      if(container?.parentNode)container.remove();
      if(!fallbackEl){
        fallbackEl=document.createElement("div");fallbackEl.className="map-fallback";
        fallback=renderers.svg(fallbackEl,appearance,selectStation);
      }
      if(fallbackEl.parentNode!==mount)mount.append(fallbackEl);
      fallback.update(data,appearanceRevision);
    }else{
      if(fallbackEl?.parentNode)fallbackEl.remove();
      if(!container){container=document.createElement("div");container.id="rb-map";}
      if(container.parentNode!==mount)mount.append(container);
      if(!leaf){
        leaf=renderers.leaflet(container,appearance,selectStation,()=>{
          tileFailure=true;scheduleAttach();
        });
        if(typeof ResizeObserver!=="undefined"){
          observer=new ResizeObserver(()=>{if(container.isConnected)leaf.map.invalidateSize({pan:false});});
          observer.observe(container);
        }
      }
      leaf.update(data,appearanceRevision);
    }
    setText(document.querySelector("[data-map-status]"),model.fresh?
      "Verified direct peers · "+model.links.length+" connected":"Backend disconnected · live links hidden");
    const readout=document.querySelector("[data-map-links]");
    const shown=new Set(data.links.filter(l=>l.kind==="direct").map(l=>l.to));
    const localPosition=model.nodes.get(lastState.station?.id)?.location;
    const names=model.links.map(l=>model.nodes.get(l.to))
      .filter(node=>network.matches(node,search.trim().toLowerCase(),preferences.filter))
      .map(node=>esc(node.name)+(shown.has(node.id)?" · direct":node.location&&localPosition?
        " · direct, line hidden":" · direct, position unavailable"));
    const refs=data.links.filter(l=>l.kind==="reference"&&Number.isFinite(l.distance_km)).map(l=>
      esc(model.nodes.get(l.to).name)+" · reference · "+fmt(l.distance_km,1)+" km · "+fmt(l.bearing_deg,1)+"°");
    const html=names.concat(refs).map(line=>'<div class="map-link-line">'+line+'</div>').join("");
    if(readout.dataset.content!==html){readout.dataset.content=html;readout.innerHTML=html;}
    syncMessageFlashes();updateWindows();
  }

  function setLayer(id,value){
    if(!Object.hasOwn(LAYERS,id))return;
    LAYERS[id]=Boolean(value);savePreferences();
    if((!LAYERS.links&&!LAYERS.reference)||!LAYERS.stations||!LAYERS.activity)clearMessagePulses();
    if(!LAYERS.activity)clearMessageFlashes();
    scheduleAttach();
  }

  /* Automatic device-location probing. Opt-in only: the checkbox click carries
     the user gesture for the browser permission prompt. Denial disables the
     setting (fail-closed). Unchanged fixes (under ~15 m) are not re-applied. */
  function probe(){
    if(probing||!navigator.geolocation)return;
    probing=true;
    navigator.geolocation.getCurrentPosition(async pos=>{
      probing=false;
      const latitude=pos.coords.latitude,longitude=pos.coords.longitude;
      if(lastAutoFix&&distanceM(lastAutoFix.lat,lastAutoFix.lon,latitude,longitude)<15)return;
      lastAutoFix={lat:latitude,lon:longitude};
      if(!window.RadioProvider)return;
      try{
        draftStation="local";draftLat=String(latitude);draftLon=String(longitude);
        await window.RadioProvider.dispatch("set_station_position",
          {station_id:"local",latitude,longitude,source:"device",accuracy_m:pos.coords.accuracy});
        leaf?.resetFit();scheduleAttach();
      }catch(err){/* next poll shows backend state; avoid alert spam */}
    },err=>{
      probing=false;
      if(err.code===1){
        const auto=autoLocation(lastState);
        if(window.RadioProvider){
          window.RadioProvider.dispatch("set_auto_location",
            {enabled:false,interval_minutes:auto.interval_minutes}).catch(()=>{});
        }
        alert("Location permission denied — automatic probing disabled. If no permission prompt appeared, check Chrome site settings (Location → Ask) and Windows location services.");
      }
    },{enableHighAccuracy:false,timeout:10000,maximumAge:60000});
  }

  function syncAutoProbe(auto){
    const key=auto.enabled+"|"+auto.interval_minutes;
    if(key===autoKey)return;
    autoKey=key;
    if(autoTimer){clearInterval(autoTimer);autoTimer=null;}
    if(auto.enabled&&navigator.geolocation){
      autoTimer=setInterval(probe,Math.max(1,auto.interval_minutes)*60000);
      probe(); // refresh once on enable/reload (works when permission is already granted)
    }
  }

  document.addEventListener("input",e=>{
    if(e.target?.id==="rb-station-search"){search=e.target.value.slice(0,64);scheduleAttach();}
    else if(e.target&&e.target.id==="map-lat")draftLat=e.target.value;
    else if(e.target&&e.target.id==="map-lon")draftLon=e.target.value;
    else if(e.target&&e.target.id==="map-new-name")newNameDraft=e.target.value;
    else if(e.target&&e.target.id==="map-new-lat")newLatDraft=e.target.value;
    else if(e.target&&e.target.id==="map-new-lon")newLonDraft=e.target.value;
  });
  document.addEventListener("change",e=>{
    if(e.target?.id==="rb-station-filter"&&Object.hasOwn(filterNames,e.target.value)){
      preferences.filter=e.target.value;savePreferences();scheduleAttach();
    }else if(e.target?.id==="rb-activity-filter"){
      activityFilter=e.target.value;scheduleAttach();
    }else if(e.target&&e.target.id==="map-station"&&lastState){
      draftStation=e.target.value;
      const st=stationById(lastState,e.target.value==="local"?(lastState.station&&lastState.station.id):e.target.value);
      if(st){draftLat=String(st.latitude??"");draftLon=String(st.longitude??"");}else{draftLat="";draftLon="";}
      const lat=document.getElementById("map-lat"),lon=document.getElementById("map-lon");if(lat)lat.value=draftLat;if(lon)lon.value=draftLon;
    }else if(e.target&&e.target.id==="map-new-fake"){
      newFakeDraft=e.target.checked;
    }else if(e.target&&e.target.id==="map-auto-location"){
      const enabled=e.target.checked;
      const intervalEl=document.getElementById("map-auto-interval");
      const interval=parseInt(intervalEl&&intervalEl.value,10)||5;
      if(!window.RadioProvider)return;
      window.RadioProvider.dispatch("set_auto_location",{enabled,interval_minutes:interval})
        .then(()=>{if(enabled){draftStation="local";probe();}})
        .catch(err=>alert(err.message));
    }else if(e.target&&e.target.id==="map-auto-interval"){
      const interval=parseInt(e.target.value,10)||5;
      const box=document.getElementById("map-auto-location");
      const enabled=!!(box&&box.checked);
      if(!window.RadioProvider)return;
      window.RadioProvider.dispatch("set_auto_location",{enabled,interval_minutes:interval})
        .catch(err=>alert(err.message));
    }
  });
  document.addEventListener("submit",async e=>{
    const form=e.target;
    if(!form||!window.RadioProvider)return;
    if(form.id==="map-position-form"){
      e.preventDefault();
      const data=new FormData(form);
      const lat=parseFloat(data.get("latitude")),lon=parseFloat(data.get("longitude"));
      if(!Number.isFinite(lat)||!Number.isFinite(lon)){alert("Enter valid coordinates.");return;}
      try{
        await window.RadioProvider.dispatch("set_station_position",
          {station_id:data.get("station_id"),latitude:lat,longitude:lon});
        draftLat=String(lat);draftLon=String(lon);leaf?.resetFit();scheduleAttach();
      }catch(err){alert(err.message);}
    }else if(form.id==="map-add-station-form"){
      e.preventDefault();
      const data=new FormData(form);
      const lat=parseFloat(data.get("latitude")),lon=parseFloat(data.get("longitude"));
      if(!Number.isFinite(lat)||!Number.isFinite(lon)){alert("Enter valid coordinates.");return;}
      const fake=form.elements.fake&&form.elements.fake.checked;
      try{
        const updated=await window.RadioProvider.dispatch("add_station",
          {name:data.get("name"),latitude:lat,longitude:lon,source:fake?"fake":"manual"});
        newNameDraft="";newLatDraft="";newLonDraft="";newFakeDraft=false;
        const added=updated.stations.findLast(s=>s.id!==updated.station.id&&s.source!=="shared");
        if(added&&added.id!=="local"){draftStation=added.id;draftLat=String(added.latitude);draftLon=String(added.longitude);}
        leaf?.resetFit();scheduleAttach();
      }catch(err){alert(err.message);}
    }
  });

  document.addEventListener("click",e=>{
    const btn=e.target&&e.target.closest?e.target.closest("#map-use-device"):null;
    if(btn){
      e.preventDefault();
      if(!navigator.geolocation){alert("This device or browser does not expose a location.");return;}
      if(!window.RadioProvider)return;
      btn.disabled=true;
      navigator.geolocation.getCurrentPosition(async pos=>{
        try{
          const latitude=pos.coords.latitude,longitude=pos.coords.longitude;
          const accuracy=pos.coords.accuracy;
          draftStation="local";draftLat=String(latitude);draftLon=String(longitude);
          await window.RadioProvider.dispatch("set_station_position",
            {station_id:"local",latitude,longitude,source:"device",accuracy_m:accuracy});
          leaf?.resetFit();scheduleAttach();
        }catch(err){alert(err.message);}
        btn.disabled=false;
      },err=>{
        btn.disabled=false;
        const reasons={1:"Location permission was denied. If no permission prompt appeared, check Chrome site settings (Location → Ask) and Windows location services.",
                      2:"Position unavailable. The device could not determine a location; check that location services are enabled.",
                      3:"Location request timed out."};
        alert("Could not get a device location: "+(reasons[err.code]||err.message));
      },{enableHighAccuracy:false,timeout:10000,maximumAge:60000});
      return;
    }
    const remove=e.target&&e.target.closest?e.target.closest("[data-remove-id]"):null;
    if(remove){
      e.preventDefault();
      if(!window.RadioProvider)return;
      const stationId=remove.getAttribute("data-remove-id");
      window.RadioProvider.dispatch("remove_station",{station_id:stationId})
        .then(()=>{if(draftStation===stationId){draftStation="local";draftLat="";draftLon="";}leaf?.resetFit();scheduleAttach();})
        .catch(err=>alert(err.message));
    }
  });

  document.addEventListener("rb-window-content",()=>{if(model)updateWindows();});
  window.RadioMapPreview={render,setState,setLayer,monitorSection,positionForm:formHtml,
    flashMessageStation,clearMessageFlashes,flashPhase,animateMessageLink,clearMessagePulses,
    pulseProgress,directedLink,pointAlong,lanePoint,canAdmit,pulseOpacity,
    refreshAppearance(){appearanceRevision++;if(lastState)scheduleAttach();}};
})();
