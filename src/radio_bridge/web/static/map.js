/* M1 map layer. Real Leaflet/OSM basemap with synthetic station positions,
   geodesic links (distance/bearing computed by the backend), GPS reports and
   clearly labelled demo coverage rings. Falls back to a local schematic SVG
   when Leaflet or the tile server is unavailable. Same RadioMapPreview
   contract as the old static preview: render(state) returns HTML, setLayer
   toggles a layer. Never sends coordinates anywhere except the map tile
   server's requested area; positions are synthetic sample data by default. */
(function(){
  const appearance=window.RadioMapAppearance;
  const LAYERS={stations:true,links:true,rx:true,tx:false,gps:true,trail:true,estimate:true};
  const LAYER_ITEMS=[["stations","Stations"],["links","IP links"],["rx","RX estimate"],["tx","TX estimate"],["gps","GPS reports"],["trail","GPS trail"],["estimate","Inferred area"]];
  let lastState=null,attachScheduled=false;
  let map=null,container=null,stationLayer=null,linkLayer=null,ringLayer=null,gpsLayer=null,fallbackEl=null;
  let fitted=false,lastW=0,lastH=0,resizeObserver=null;
  let draftStation="local",draftLat="",draftLon="",draftsInit=false;
  let newNameDraft="",newLatDraft="",newLonDraft="",newFakeDraft=false;
  let autoKey="",autoTimer=null,probing=false,lastAutoFix=null;
  const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const fmt=(n,d)=>n==null||!Number.isFinite(n)?"—":Number(n).toFixed(d);
  const fmtAccuracy=m=>m==null||!Number.isFinite(m)?"unknown accuracy":(m>=1000?"±"+(m/1000).toFixed(1)+" km":"±"+Math.round(m)+" m");
  const stationById=(state,id)=>(state.stations||[]).find(s=>s.id===id);
  const activity=new Map(),linkViews=new Map(),geometryCache=new WeakMap();
  const PULSE_MS=900,FLASH_MS=3200,MAX_PULSES=16,PER_DIRECTION=2,MIN_SPACING=180,pulses=[];
  let pulseFrame=null;
  const clock=()=>window.performance?.now?.()??Date.now();
  const routeKey=(from,to)=>JSON.stringify([from,to]);
  function pulseProgress(elapsed){return Math.max(0,Math.min(1,elapsed/PULSE_MS));}
  function directedLink(state,from,to){
    if(!state||!from||!to||from===to)return null;
    const link=(state.links||[]).find(l=>((l.from===from&&l.to===to)||(l.from===to&&l.to===from))&&Array.isArray(l.path)&&l.path.length>1);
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
    const zoom=map.getZoom(),origin=map.getPixelOrigin(),key=zoom+"|"+origin.x+"|"+origin.y;
    const cached=geometryCache.get(link);if(cached?.key===key)return cached.geometry;
    const points=link.path.map(x=>{const q=map.project(x,zoom);return [q.x-origin.x,q.y-origin.y];});
    const geometry=buildGeometry(points);geometryCache.set(link,{key,geometry});return geometry;
  }
  function paintMessagePulses(){
    pulseFrame=null;const now=clock();prunePulses(now);
    for(const p of pulses){
      const route=directedLink(lastState,p.from,p.to);
      if(!LAYERS.links||!LAYERS.stations||!route){removePulse(p);continue;}
      const age=now-p.start,fraction=route.reverse?1-pulseProgress(age):pulseProgress(age);
      let parent=null,sample=null;
      if(map&&container?.isConnected){
        const line=linkViews.get(routeKey(route.link.from,route.link.to)),el=line?.getElement?.();
        parent=el?.parentNode;
        if(parent){const geometry=projectedGeometry(route.link);sample=t=>sampleGeometry(geometry,t);}
      }else if(fallbackEl?.isConnected){
        const path=[...fallbackEl.querySelectorAll("[data-rb-link-from]")].find(el=>el.dataset.rbLinkFrom===route.link.from&&el.dataset.rbLinkTo===route.link.to);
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
  function animateMessageLink(from,to){
    if(!from||!to||from===to||!LAYERS.links||!LAYERS.stations||document.hidden||!window.requestAnimationFrame||window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches)return false;
    const now=clock();prunePulses(now);
    // Coalesce busy directions rather than replaying a backlog or evicting
    // an animation already travelling in the opposite direction.
    if(!canAdmit(pulses,from,to,now))return false;
    pulses.push({from,to,start:now,svg:null});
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
    if(typeof id!=="string"||!id||document.hidden)return false;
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

  function linkReadouts(state){
    return '<div class="map-link-readout">'+
      ((state.links||[]).map(l=>{const to=stationById(state,l.to);
        return '<div class="map-link-line">'+esc(to?to.name:l.to)+' · '+fmt(l.distance_km,1)+' km · '+fmt(l.bearing_deg,1)+'°</div>';}).join("")
      ||'<small>No links computed.</small>')+'</div>';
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
    const rows=(state.stations||[]).map(s=>{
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
      '</div><small>Fake stations are clearly-labelled test entries; real stations are the ones you add or that announce themselves. Nothing is shared over any network.</small>';
  }

  function formHtml(state){
    const auto=autoLocation(state);
    const stations=state.stations||[];
    const full=[["local","Local station"]]
      .concat(stations.filter(s=>s.id!==(state.station&&state.station.id))
        .map(s=>[s.id,s.name]));
    const sel=full.map(([v,t])=>'<option value="'+v+'" '+(draftStation===v?"selected":"")+'>'+esc(t)+'</option>').join("");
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
      '<small>Positions are stored locally only; nothing is shared, transmitted or committed to source control.</small>'+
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

  function render(state){
    lastState=state;
    if(!draftsInit&&state.stations&&state.stations.length){
      const local=stationById(state,state.station&&state.station.id)||state.stations[0];
      draftLat=String(local.latitude);draftLon=String(local.longitude);draftsInit=true;
    }
    syncAutoProbe(autoLocation(state));
    scheduleAttach();
    return '<div class="map-label">Stored station positions — no live network</div>'+
      '<div data-map-mount></div>'+
      '<div class="map-layers">'+LAYER_ITEMS.map(([id,title])=>
        '<label><input type="checkbox" data-map-layer="'+id+'" '+(LAYERS[id]?"checked":"")+'> '+title+'</label>').join("")+'</div>'+
      linkReadouts(state)+
      '<small>Links are geodesic distance/bearing between stored positions, not RF coverage or internet routes. Station position editing lives in Settings.</small>';
  }

  function scheduleAttach(){
    if(attachScheduled)return;
    attachScheduled=true;
    requestAnimationFrame(()=>{attachScheduled=false;attach();});
  }

  function attach(){
    const mount=document.querySelector("[data-map-mount]");
    if(!mount||!lastState)return;
    if(typeof window.L==="undefined"){
      if(container&&container.parentNode)container.remove();
      if(!fallbackEl){fallbackEl=document.createElement("div");fallbackEl.className="map-fallback";}
      fallbackEl.innerHTML=fallbackSvg(lastState);
      if(fallbackEl.parentNode!==mount)mount.appendChild(fallbackEl);
      syncMessageFlashes();return;
    }
    if(fallbackEl&&fallbackEl.parentNode)fallbackEl.remove();
    if(!container){container=document.createElement("div");container.id="rb-map";if(typeof ResizeObserver!=="undefined"){resizeObserver=new ResizeObserver(()=>{if(map&&container.clientWidth>0&&container.clientHeight>0)map.invalidateSize({pan:false});});resizeObserver.observe(container);}}
    if(container.parentNode!==mount)mount.appendChild(container);
    if(!map)initLeaflet();
    updateLayers(lastState);syncMessageFlashes();
    const w=container.clientWidth,h=container.clientHeight;
    if(w>0&&h>0&&(Math.abs(w-lastW)>1||Math.abs(h-lastH)>1)){
      map.invalidateSize();lastW=w;lastH=h;
    }
  }

  function initLeaflet(){
    map=L.map(container,{minZoom:2,maxZoom:18});
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",{
      maxZoom:19,
      attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
    }).addTo(map);
    stationLayer=L.layerGroup().addTo(map);
    linkLayer=L.layerGroup().addTo(map);
    ringLayer=L.layerGroup().addTo(map);
    gpsLayer=L.layerGroup().addTo(map);
    requestAnimationFrame(()=>{if(map)map.invalidateSize();});
  }

  function updateLayers(state){
    if(!map)return;
    for(const rule of appearance.labelStyle().split(";")){const [name,value]=rule.split(":");container.style.setProperty(name,value);}
    stationLayer.clearLayers();linkLayer.clearLayers();ringLayer.clearLayers();gpsLayer.clearLayers();linkViews.clear();
    const stations=(state.stations||[]).filter(s=>typeof s.latitude==="number"&&typeof s.longitude==="number");
    const links=state.links||[],positions=state.positions||[];
    if(LAYERS.stations)stations.forEach(s=>{
      if(s.source==="shared")return;  // shared stations are drawn as an area, never a point
      const isFake=s.source==="fake";
      const tooltip=esc(s.name)+" · "+fmt(s.latitude,4)+", "+fmt(s.longitude,4)+
        " ("+esc(isFake?"fake test station":s.source)+(s.accuracy_m!=null?" · "+fmtAccuracy(s.accuracy_m):"")+
        (s.updated_at?" · "+esc(s.updated_at.replace("T"," ").slice(0,19)):"")+")";
      const isLocal=s.id===(state.station&&state.station.id);
      const role=isFake?"fake":isLocal?"local":"configured";
      const title=s.name+(isFake?" [TEST]":isLocal?" [LOCAL]":"");
      const style=appearance.get(role),size=style.size;
      const icon=L.divIcon({className:"rb-station-icon rb-station-"+role,
        html:'<span class="rb-station-dot" data-rb-message-station="'+esc(s.id)+'" style="'+appearance.markerStyle(role)+'" aria-hidden="true"></span>',
        iconSize:[size,size],iconAnchor:[size/2,size/2]});
      const marker=L.marker([s.latitude,s.longitude],{icon,title:tooltip.replace(/&(?:amp|lt|gt|quot|#39);/g,c=>({"&amp;":"&","&lt;":"<","&gt;":">","&quot;":'"',"&#39;":"'"}[c])),
        alt:title,keyboard:true,zIndexOffset:isLocal?1000:500});
      const labels=appearance.get("labels");
      marker.bindTooltip(esc(title),{permanent:labels.visible,direction:"top",offset:[0,-size/2-2],
        className:"rb-station-label rb-label-"+role,opacity:labels.opacity/100});
      marker.bindPopup(tooltip);
      stationLayer.addLayer(marker);
    });
    if(LAYERS.links)links.forEach(l=>{
      if(!Array.isArray(l.path)||l.path.length<2)return;
      const line=L.polyline(l.path,appearance.path("links"));linkLayer.addLayer(line);linkViews.set(routeKey(l.from,l.to),line);
    });
    if(LAYERS.stations)stations.forEach(s=>{
      if(s.accuracy_m==null||!(s.accuracy_m>0))return;
      const radius=Number(s.accuracy_m);
      const label=radius>=1000?(radius/1000).toFixed(1)+" km":Math.round(radius)+" m";
      if(s.source==="shared"){
        const dLat=radius/111320,dLon=dLat/Math.max(0.05,Math.cos(s.latitude*Math.PI/180));
        ringLayer.addLayer(L.rectangle([[s.latitude-dLat,s.longitude-dLon],[s.latitude+dLat,s.longitude+dLon]],
          {color:"#7fa6c8",weight:1,opacity:0.5,fillColor:"#7fa6c8",fillOpacity:0.10})
          .bindTooltip(esc(s.name)+" — shared area ±"+label,"",{sticky:true}));
      }else{
        ringLayer.addLayer(L.circle([s.latitude,s.longitude],{radius,color:"#7fa6c8",weight:1,opacity:0.45,fillColor:"#7fa6c8",fillOpacity:0.07})
          .bindTooltip("Accuracy ±"+label));
      }
    });
    if(LAYERS.rx||LAYERS.tx)stations.forEach(s=>{
      if(LAYERS.rx)ringLayer.addLayer(L.circle([s.latitude,s.longitude],{radius:30000,...appearance.path("rx")}));
      if(LAYERS.tx)ringLayer.addLayer(L.circle([s.latitude,s.longitude],{radius:15000,...appearance.path("tx")}));
    });
    if(LAYERS.estimate)stations.forEach((s,i)=>{
      ringLayer.addLayer(L.circle([s.latitude,s.longitude],{radius:7000,...appearance.path("estimate")})
        .bindTooltip("Example uncertainty area — not a computed estimate"));
    });
    if(LAYERS.gps)positions.forEach(p=>{
      if(typeof p.latitude!=="number"||typeof p.longitude!=="number")return;
      const size=appearance.get("gps").size;
      gpsLayer.addLayer(L.marker([p.latitude,p.longitude],{icon:L.divIcon({className:"rb-station-icon",html:'<span class="rb-gps-dot" style="'+appearance.markerStyle("gps")+'"></span>',iconSize:[size,size],iconAnchor:[size/2,size/2]}),keyboard:true,zIndexOffset:-500})
        .bindTooltip(esc(p.radio)+" · "+esc(p.time)+" (synthetic)"));
    });
    if(LAYERS.gps&&LAYERS.trail){
      const pts=positions.slice().reverse().filter(p=>typeof p.latitude==="number"&&typeof p.longitude==="number");
      if(pts.length>1)gpsLayer.addLayer(L.polyline(pts.map(p=>[p.latitude,p.longitude]),appearance.path("trail")));
    }
    if(!fitted){
      const bounds=stations.map(s=>[s.latitude,s.longitude]);
      if(bounds.length){map.fitBounds(bounds,{padding:[24,24],maxZoom:10});fitted=true;}
      else map.setView([0,0],2);
    }
  }

  function setLayer(id,value){
    if(Object.prototype.hasOwnProperty.call(LAYERS,id))LAYERS[id]=Boolean(value);
    if(!LAYERS.links||!LAYERS.stations)clearMessagePulses();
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
        fitted=false;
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

  /* Offline schematic fallback: projects stored coordinates onto a small SVG.
     Clearly labelled; distances/rings are illustrative only. */
  function fallbackSvg(state){
    const pts=(state.stations||[]).filter(s=>typeof s.latitude==="number")
      .map(s=>({id:s.id,lat:s.latitude,lon:s.longitude,name:s.name,fake:s.source==="fake",local:s.id===(state.station&&state.station.id)}));
    const trail=(state.positions||[]).slice().reverse()
      .filter(p=>typeof p.latitude==="number").map(p=>({lat:p.latitude,lon:p.longitude}));
    if(!pts.length&&!trail.length){
      return '<div class="map-label">Offline schematic — map tiles unavailable</div>'+
        '<svg class="network-map" viewBox="0 0 480 150" role="img" aria-label="No stations configured">'+
        '<rect width="480" height="150" fill="#e3e8d9"/>'+
        '<text x="240" y="72" text-anchor="middle" font-size="13" fill="#55554f">No stations configured</text>'+
        '<text x="240" y="92" text-anchor="middle" font-size="11" fill="#76531f">Add positions in Settings</text></svg>'+
        '<small>Positions are stored locally only; nothing is committed to source control.</small>';
    }
    let minLat=90,maxLat=-90,minLon=180,maxLon=-180;
    pts.concat(trail).forEach(p=>{minLat=Math.min(minLat,p.lat);maxLat=Math.max(maxLat,p.lat);minLon=Math.min(minLon,p.lon);maxLon=Math.max(maxLon,p.lon);});
    if(!pts.length){minLat=49;maxLat=54;minLon=-3;maxLon=5;}
    const dLat=Math.max(maxLat-minLat,0.1),dLon=Math.max(maxLon-minLon,0.1);
    minLat-=dLat*0.15;maxLat+=dLat*0.15;minLon-=dLon*0.15;maxLon+=dLon*0.15;
    const X=lon=>20+(lon-minLon)/(maxLon-minLon)*440;
    const Y=lat=>250-(lat-minLat)/(maxLat-minLat)*230;
    const grid=Array.from({length:11},(_,i)=>'<path d="M'+(20+i*44)+' 20 V250"/>').join("")+
      Array.from({length:7},(_,i)=>'<path d="M20 '+(20+i*38)+' H460"/>').join("");
    const rings=pts.map((p,i)=>((LAYERS.rx?'<circle cx="'+X(p.lon)+'" cy="'+Y(p.lat)+'" r="'+(38+i*4)+'" '+appearance.svgPath("rx")+'/>':"")+
      (LAYERS.tx?'<circle cx="'+X(p.lon)+'" cy="'+Y(p.lat)+'" r="'+(22+i*3)+'" '+appearance.svgPath("tx")+'/>':""))).join("");
    const local=pts.find(p=>p.local);
    const links=LAYERS.links&&local?pts.filter(p=>p!==local).map(p=>'<path data-rb-link-from="'+esc(local.id)+'" data-rb-link-to="'+esc(p.id)+'" d="M'+X(local.lon)+' '+Y(local.lat)+' Q'+((X(local.lon)+X(p.lon))/2)+' '+((Y(local.lat)+Y(p.lat))/2-30)+' '+X(p.lon)+' '+Y(p.lat)+'" '+appearance.svgPath("links")+'/>').join(""):"";
    const gps=LAYERS.gps?trail.map(p=>appearance.svgPoint("gps",X(p.lon),Y(p.lat),0.8)).join(""):"";
    const gpsLine=LAYERS.gps&&LAYERS.trail&&trail.length>1?'<polyline points="'+trail.map(p=>X(p.lon)+","+Y(p.lat)).join(" ")+'" '+appearance.svgPath("trail")+'/>':"";
    const labels=appearance.get("labels");
    const markers=LAYERS.stations?pts.map(p=>{
      const x=X(p.lon),y=Y(p.lat),role=p.fake?"fake":p.local?"local":"configured",size=appearance.get(role).size;
      return appearance.svgPoint(role,x,y,0.8)+'<circle class="rb-message-flash-ring" data-rb-message-station="'+esc(p.id)+'" cx="'+x+'" cy="'+y+'" r="'+(size/2+7)+'" fill="none" aria-hidden="true"/>'+(labels.visible?'<text x="'+x+'" y="'+(y-size/2-4)+'" font-size="'+labels.size+'" font-weight="bold" text-anchor="middle" fill="'+labels.color+'" stroke="'+labels.background+'" stroke-width="3" paint-order="stroke" opacity="'+labels.opacity/100+'">'+esc(p.name)+(p.fake?" [TEST]":p.local?" [LOCAL]":"")+'</text>':"");
    }).join(""):"";
    return '<div class="map-label">Offline schematic — map tiles unavailable</div>'+
      '<svg class="network-map" viewBox="0 0 480 270" role="img" aria-label="Offline schematic network map with synthetic station and coverage layers">'+
      '<rect width="480" height="270" fill="#e3e8d9"/><g stroke="#c7cebf" stroke-width=".6">'+grid+'</g>'+links+rings+
      (LAYERS.estimate&&local?'<ellipse cx="'+X(local.lon)+'" cy="'+Y(local.lat)+'" rx="18" ry="12" '+appearance.svgPath("estimate")+'/>':"")+
      gpsLine+gps+markers+'</svg>'+
      '<small>Sample rings and links are illustrative; distances shown above are computed from stored coordinates.</small>';
  }

  document.addEventListener("input",e=>{
    if(e.target&&e.target.id==="map-lat")draftLat=e.target.value;
    else if(e.target&&e.target.id==="map-lon")draftLon=e.target.value;
    else if(e.target&&e.target.id==="map-new-name")newNameDraft=e.target.value;
    else if(e.target&&e.target.id==="map-new-lat")newLatDraft=e.target.value;
    else if(e.target&&e.target.id==="map-new-lon")newLonDraft=e.target.value;
  });
  document.addEventListener("change",e=>{
    if(e.target&&e.target.id==="map-station"&&lastState){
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
        draftLat=String(lat);draftLon=String(lon);fitted=false;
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
        const added=updated.stations[updated.stations.length-1];
        if(added&&added.id!=="local"){draftStation=added.id;draftLat=String(added.latitude);draftLon=String(added.longitude);}
        fitted=false;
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
          fitted=false;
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
        .then(()=>{if(draftStation===stationId){draftStation="local";draftLat="";draftLon="";}fitted=false;})
        .catch(err=>alert(err.message));
    }
  });

  window.RadioMapPreview={render,setLayer,positionForm:formHtml,flashMessageStation,clearMessageFlashes,flashPhase,animateMessageLink,clearMessagePulses,pulseProgress,directedLink,pointAlong,lanePoint,canAdmit,pulseOpacity,refreshAppearance(){if(lastState)scheduleAttach();}};
})();
