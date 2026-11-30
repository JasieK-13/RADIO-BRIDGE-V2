/* Fictional local-coordinate schematic, no real location or RF calculations. */
(function(){
 const layers={stations:true,links:true,rx:true,tx:false,gps:true,trail:true,estimate:true};
 const items=[["stations","Stations"],["links","IP links"],["rx","RX estimate"],["tx","TX estimate"],["gps","GPS reports"],["trail","GPS trail"],["estimate","Inferred area"]];
 const points=[[160,115,"BASE-01"],[326,85,"DEMO-02"],[395,209,"DEMO-03"]];
 const grid=Array.from({length:11},(_,i)=>'<path d="M'+i*48+' 0 V270"/>').join("")+Array.from({length:7},(_,i)=>'<path d="M0 '+i*45+' H480"/>').join("");
 function render(state){
 const count=state.positions.length, receiving=state.receiver.state.includes("Receiving");
 const trail=[[185,226],[203,207],[223,190],[244,169],[262,151]].slice(0,Math.min(count,5));
 const ring=(p,i,r,c,d)=>'<circle cx="'+p[0]+'" cy="'+p[1]+'" r="'+(r+i*5)+'" fill="'+c+'" fill-opacity=".07" stroke="'+c+'" stroke-dasharray="'+d+'"/>';
 return '<div class="map-label">DEMONSTRATION — fictional geometry; no real station locations or coverage</div><svg class="network-map" viewBox="0 0 480 270" role="img" aria-label="Illustrative network map with synthetic station and coverage layers"><rect width="480" height="270" fill="#e3e8d9"/><g stroke="#c7cebf" stroke-width=".6">'+grid+'</g><path d="M0 40 Q160 150 280 70 T480 95 M40 270 L210 120 L290 0 M0 220 Q190 140 480 210" fill="none" stroke="#fffdf3" stroke-width="5"/><path d="M0 115 Q140 55 240 160 T480 235" stroke="#8ab9cf" stroke-width="7" fill="none"/>'+
 (layers.rx?points.map((p,i)=>ring(p,i,78,"#377bb1","5 3")).join(""):"")+
 (layers.tx?points.map((p,i)=>ring(p,i,52,"#53894b","2 3")).join(""):"")+
 (layers.links?'<path d="M160 115 Q235 65 326 85 Q395 120 395 209 M160 115 Q255 240 395 209" fill="none" stroke="'+(receiving?"#287c3a":"#315b89")+'" stroke-width="2" stroke-dasharray="6 4"/>':"")+
 (layers.estimate?'<ellipse cx="256" cy="123" rx="30" ry="19" fill="#d1a258" fill-opacity=".2" stroke="#9d7431" stroke-dasharray="3 3"/><text x="256" y="100" text-anchor="middle" fill="#76531f" font-size="9">Example uncertainty area</text>':"")+
 (layers.gps&&layers.trail&&trail.length>1?'<polyline points="'+trail.map(p=>p.join(",")).join(" ")+'" fill="none" stroke="#7946a0" stroke-width="2"/>':"")+
 (layers.gps&&trail.length?trail.map(p=>'<circle cx="'+p[0]+'" cy="'+p[1]+'" r="3" fill="#7946a0" stroke="white"/>').join(""):"")+
 (layers.stations?points.map((p,i)=>'<rect x="'+(p[0]-4)+'" y="'+(p[1]-4)+'" width="8" height="8" fill="#315b89" stroke="white"/><text x="'+p[0]+'" y="'+(p[1]+16)+'" font-size="10" text-anchor="middle" fill="#222">'+(i===0?"LOCAL (demo)":p[2])+'</text>').join(""):"")+
 '</svg><div class="map-layers">'+items.map(([id,title])=>'<label><input type="checkbox" data-map-layer="'+id+'" '+(layers[id]?"checked":"")+'> '+title+'</label>').join("")+'</div><small>Sample rings and links are not computed estimates. GPS trail illustrates the display only; no actual movement is inferred.</small>';
 }
 window.RadioMapPreview={render,setLayer(id,value){if(Object.hasOwn(layers,id))layers[id]=Boolean(value)}};
})();