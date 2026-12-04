/* The same bounded scene drives Leaflet and the offline SVG schematic. */
(function(){
  "use strict";
  const {DEMO, bounds, matches} = window.RadioNetworkMap;
  const groupNames = ["demo", "links", "gps", "stations"];
  const titles = {rx:"RX demonstration", tx:"TX demonstration", estimate:"Inferred area demonstration"};
  const esc = value => String(value ?? "").replace(/[&<>"']/g, c => ({
    "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"
  })[c]);
  const routeKey = (from,to) => JSON.stringify([from,to]);
  const unwrap = (lon, anchor) => anchor + ((lon-anchor+540)%360+360)%360-180;
  const latLon = loc => [loc.latitude,loc.longitude];
  const pair = (lat,lon,anchor) => [lat,unwrap(lon,anchor)];
  const label = node => node.name + (node.kind === "test" ? " [TEST]" : node.kind === "local" ? " [LOCAL]" : "");
  const formatArea = metres => metres >= 1000 ? (metres/1000).toFixed(1)+" km" : Math.round(metres)+" m";
  const shade = {color:"#567b9d",weight:1,opacity:.8,fillColor:"#7fa6c8",fillOpacity:.18};

  function connectionPaint(paint, kind){
    if(kind==="reference")return {...paint,dashArray:paint.dashArray || "4 5",opacity:paint.opacity*.6};
    return {...paint,dashArray:null};
  }

  function lineToArea(start, end, box, geographic){
    const path = geographic?.length > 1
      ? geographic.map(([lat,lon]) => pair(lat,lon,end[1])) : [start,end];
    const inside = point => point.every((n,i) => n >= box[0][i] && n <= box[1][i]);
    const first = path.findIndex(inside);
    if(first <= 0)return [];
    const a = path[first-1], b = path[first];
    const progress = Math.max(...a.map((n,i) => n < box[0][i] ? (box[0][i]-n)/(b[i]-n)
      : n > box[1][i] ? (box[1][i]-n)/(b[i]-n) : 0));
    return [...path.slice(0,first), a.map((n,i) => n + (b[i]-n)*progress)];
  }

  function scene(state, model, layers, query, filter){
    const visible = [...model.nodes.values()].filter(n => matches(n,query,filter));
    const ids = new Set(visible.map(n => n.id));
    const local = model.nodes.get(state.station?.id)?.location;
    const anchor = local?.longitude ?? visible.find(n => n.location)?.location.longitude ?? 0;
    const features = [], links = [];
    const storedPaths = new Map((state.links || []).map(l => [routeKey(l.from,l.to),l.path]));
    const addLine = (link, path) => {
      if(path.length < 2)return;
      const id = routeKey(link.from,link.to);
      links.push({...link,id,path});
      features.push({id,group:"links",type:"link",path,style:link.kind});
    };
    if(layers.links && local){
      const start = pair(...latLon(local),anchor);
      for(const link of model.links){
        const loc = model.nodes.get(link.to).location;
        if(!loc || !ids.has(link.to))continue;
        const end = pair(...latLon(loc),anchor);
        const box = loc.bounds.map(([lat,lon]) => [lat, end[1]+lon-loc.longitude]);
        const stored = storedPaths.get(routeKey(link.from,link.to));
        const last = stored?.at(-1);
        const geometry = last && last[0] === loc.latitude && last[1] === loc.longitude ? stored : null;
        addLine(link,lineToArea(start,end,box,geometry));
      }
    }
    if(layers.reference){
      for(const link of model.reference){
        if(!ids.has(link.from) || !ids.has(link.to))continue;
        const path = (link.path || []).map(([lat,lon]) => pair(lat,lon,anchor));
        addLine({...link,kind:"reference"},path);
      }
    }
    for(const node of visible){
      const loc = node.location;
      if(!loc)continue;
      const point = pair(...latLon(loc),anchor);
      if(loc.kind === "area"){
        if(layers.stations)features.push({id:node.id,group:"stations",type:"area",text:label(node),
          accuracy:loc.accuracy_m,bounds:loc.bounds.map(([lat,lon]) => [lat,point[1]+lon-loc.longitude])});
        continue;
      }
      if(layers.stations){
        features.push({id:node.id,group:"stations",type:"station",point,text:label(node),
          style:node.kind === "test" ? "fake" : node.kind === "local" ? "local" : "configured"});
        if(loc.accuracy_m > 0)features.push({id:node.id+":accuracy",group:"demo",type:"range",point,
          style:"accuracy",radius:loc.accuracy_m,text:"Position accuracy ±"+formatArea(loc.accuracy_m)});
      }
      for(const [type,radius] of Object.entries(DEMO)){
        if(layers[type])features.push({id:JSON.stringify([node.id,type]),group:"demo",type:"range",point,
          style:type,radius,text:titles[type]+" · "+formatArea(radius)});
      }
    }
    const gps = (state.positions || []).filter(p => Number.isFinite(p.latitude) && Number.isFinite(p.longitude));
    if(layers.gps){
      for(const [i,p] of gps.entries())features.push({id:"gps:"+(p.id ?? i),group:"gps",type:"gps",
        point:pair(p.latitude,p.longitude,anchor),text:(p.radio || "GPS")+" · "+(p.time || "")+" (synthetic)"});
      if(layers.trail && gps.length > 1)features.push({id:"trail",group:"gps",type:"trail",
        path:gps.slice().reverse().map(p => pair(p.latitude,p.longitude,anchor))});
    }
    return {features,links};
  }

  function reconcile(cache, features, signature, create, remove){
    const keep = new Set();
    for(const feature of features){
      const key = JSON.stringify([feature.group,feature.id]);
      const version = signature(feature), saved = cache.get(key);
      keep.add(key);
      if(saved?.version === version)continue;
      if(saved)remove(saved.view, saved.feature);
      cache.set(key,{view:create(feature),version,feature});
    }
    for(const [key,saved] of cache){
      if(keep.has(key))continue;
      remove(saved.view,saved.feature);
      cache.delete(key);
    }
  }

  function leaflet(container, appearance, select, fallback){
    const map = L.map(container,{minZoom:2,maxZoom:18});
    map.setView([0,0],2);
    const tiles = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",{
      maxZoom:19, attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
    });
    let loaded = 0, failed = 0;
    tiles.on("loading",()=>{loaded=0;failed=0;});
    tiles.on("tileload",()=>{loaded++;});
    tiles.on("tileerror",()=>{failed++;});
    tiles.on("load",()=>{if(failed && !loaded)fallback();});
    tiles.addTo(map);
    const groups = Object.fromEntries(groupNames.map(name => [name,L.layerGroup().addTo(map)]));
    const cache = new Map();
    let fitted = false, labelStyle;
    function make(feature){
      const f = feature;
      let view;
      if(f.type === "link" || f.type === "trail"){
        const style = f.type === "trail" ? appearance.path("trail") :
          {...connectionPaint(appearance.path("links"),f.style),className:"rb-map-"+f.style};
        view=L.polyline(f.path,style);
      }else if(f.type === "area"){
        view=L.rectangle(f.bounds,{...shade,className:"rb-network-area"});
        view.bindTooltip(esc(f.text)+" · shared area ±"+formatArea(f.accuracy),{sticky:true});
        view.on("add",()=>{
          const element=view.getElement();
          if(element)stationControl(element,f,select,()=>view.openTooltip());
        });
        view.on("click",()=>select(f.id));
      }else if(f.type === "range"){
        view=L.circle(f.point,{radius:f.radius,...(f.style === "accuracy" ? shade : appearance.path(f.style))})
          .bindTooltip(esc(f.text));
      }else{
        const role = f.type === "gps" ? "gps" : f.style;
        const size = appearance.get(role).size;
        const isStation = f.type === "station";
        const html = isStation ? '<span class="rb-station-dot" data-rb-message-station="'+esc(f.id)+
          '" style="'+appearance.markerStyle(role)+'" aria-hidden="true"></span>' :
          '<span class="rb-gps-dot" style="'+appearance.markerStyle(role)+'"></span>';
        const icon=L.divIcon({className:"rb-station-icon rb-station-"+role,html,iconSize:[size,size],iconAnchor:[size/2,size/2]});
        view=L.marker(f.point,{icon,title:f.text,alt:f.text,keyboard:true,zIndexOffset:role==="local"?1000:isStation?500:-500});
        const labels=appearance.get("labels");
        view.bindTooltip(esc(f.text),isStation?{permanent:labels.visible,direction:"top",offset:[0,-size/2-2],
          className:"rb-station-label rb-label-"+role,opacity:labels.opacity/100}:{});
        if(isStation)view.on("click",()=>select(f.id));
      }
      groups[f.group].addLayer(view);
      return view;
    }
    function update(data, revision){
      const style = appearance.labelStyle();
      if(style !== labelStyle){
        for(const rule of style.split(";")){
          const [name,value] = rule.split(":");
          if(name && value)container.style.setProperty(name,value);
        }
        labelStyle = style;
      }
      reconcile(cache,data.features,f=>JSON.stringify([revision,f]),make,(view,f)=>groups[f.group].removeLayer(view));
      if(!fitted){
        const points=data.features.filter(f=>f.type==="station").map(f=>f.point);
        if(points.length){map.fitBounds(points,{padding:[24,24],maxZoom:10});fitted=true;}
      }
    }
    return {map,update,resetFit(){fitted=false;},line(id){return cache.get(JSON.stringify(["links",id]))?.view.getElement();}};
  }

  function stationControl(el, feature, select, focus){
    el.dataset.rbMessageStation = feature.id;
    el.setAttribute("role","button");
    el.setAttribute("tabindex","0");
    el.setAttribute("aria-label",feature.text+" · station information");
    el.addEventListener("keydown",e=>{
      if(e.key !== "Enter" && e.key !== " ")return;
      e.preventDefault();e.stopPropagation();select(feature.id);
    });
    if(focus)el.addEventListener("focus",focus);
  }

  function svg(container, appearance, select){
    container.innerHTML='<div class="map-label">Offline schematic · geometry illustrative</div>'+
      '<svg class="network-map" viewBox="0 0 480 270" role="group" aria-label="Offline operational network map">'+
      '<rect width="480" height="270" fill="#e3e8d9"/>'+groupNames.map(name=>'<g data-layer="'+name+'"></g>').join("")+
      '<text x="240" y="135" text-anchor="middle" data-map-empty>No plotted stations</text></svg>';
    const groups=Object.fromEntries(groupNames.map(name=>[name,container.querySelector('[data-layer="'+name+'"]')]));
    const empty=container.querySelector("[data-map-empty]");
    const cache=new Map();
    function markup(f, x, y){
      if(f.path){
        const points=f.path.map(([lat,lon])=>x(lon)+","+y(lat)).join(" ");
        const paint=f.type==="trail"?appearance.svgPath("trail"):
          'class="rb-map-'+f.style+'" '+appearance.svgPath("links",connectionPaint(appearance.path("links"),f.style));
        return '<path d="M '+points+'" '+paint+'/>';
      }
      if(f.type==="area"){
        const [[loLat,loLon],[hiLat,hiLon]]=f.bounds;
        return '<rect class="rb-network-area" x="'+x(loLon)+'" y="'+y(hiLat)+'" width="'+(x(hiLon)-x(loLon))+'" height="'+
          (y(loLat)-y(hiLat))+'" fill="#7fa6c8" fill-opacity=".28" stroke="#567b9d"/>'+
          '<title>'+esc(f.text+" · shared area ±"+formatArea(f.accuracy))+'</title>';
      }
      const [lat,lon]=f.point, cx=x(lon), cy=y(lat);
      if(f.type==="range"){
        const [[loLat,loLon],[hiLat,hiLon]]=bounds({latitude:lat,longitude:lon},f.radius);
        const style=f.style==="accuracy"?'fill="none" stroke="#7fa6c8"':appearance.svgPath(f.style);
        return '<ellipse cx="'+cx+'" cy="'+cy+'" rx="'+((x(hiLon)-x(loLon))/2)+'" ry="'+((y(loLat)-y(hiLat))/2)+
          '" '+style+'/><title>'+esc(f.text)+'</title>';
      }
      const role=f.type==="gps"?"gps":f.style, size=appearance.get(role).size, labels=appearance.get("labels");
      const text=f.type==="station" && labels.visible ? '<text x="'+cx+'" y="'+(cy-size/2-4)+'" font-size="'+
        labels.size+'" fill="'+labels.color+'" stroke="'+labels.background+'" stroke-width="3" paint-order="stroke" opacity="'+labels.opacity/100+'">'+esc(f.text)+'</text>' : "";
      const flash=f.type==="station" ? '<circle class="rb-message-flash-ring" data-rb-message-station="'+
        esc(f.id)+'" cx="'+cx+'" cy="'+cy+'" r="'+(size/2+7)+'" fill="none" aria-hidden="true"/>' : "";
      return appearance.svgPoint(role,cx,cy,.8)+flash+text+'<title>'+esc(f.text)+'</title>';
    }
    function update(data, revision){
      const points=data.features.flatMap(f=>{
        if(f.type==="range")return bounds({latitude:f.point[0],longitude:f.point[1]},f.radius);
        return f.bounds || (f.point ? [f.point] : []);
      });
      const lat=points.map(p=>p[0]), lon=points.map(p=>p[1]);
      const extent=values=>{
        const low=values.length ? Math.min(...values) : 0, high=values.length ? Math.max(...values) : 0;
        const margin=Math.max(.05,(high-low)*.15);
        return [low-margin,high+margin];
      };
      const [south,north]=extent(lat), [west,east]=extent(lon);
      const x=n=>20+(n-west)/(east-west)*440, y=n=>250-(n-south)/(north-south)*230;
      empty.style.display=points.length?"none":"";
      reconcile(cache,data.features,f=>JSON.stringify([revision,south,north,west,east,f]),f=>{
        const el=document.createElementNS("http://www.w3.org/2000/svg","g");
        el.innerHTML=markup(f,x,y);
        if(f.type==="area" || f.type==="station"){
          stationControl(el,f,select);
          if(f.type==="station")delete el.dataset.rbMessageStation;
          el.addEventListener("click",()=>select(f.id));
        }
        groups[f.group].append(el);
        return el;
      },view=>view.remove());
    }
    return {update,line(id){return cache.get(JSON.stringify(["links",id]))?.view.querySelector("path");}};
  }

  window.RadioMapRenderers={scene,leaflet,svg,routeKey,connectionPaint};
})();
