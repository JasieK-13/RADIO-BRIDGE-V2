/* Browser-local appearance only. No radio parameters or geographic data. */
(function(){
  "use strict";
  const key="radio-bridge.map-appearance.v1";
  const point=(color,size=24)=>({color,size,opacity:100,shape:"circle",outline:"#ffffff",outlineWidth:3});
  const line=(color,width=2,dash="dashed",opacity=100)=>({color,width,dash,opacity});
  const area=(color,width=1,fill=6,dash="dashed")=>({...line(color,width,dash),fillColor:color,fill});
  const defaults={
    local:point("#214c7c"),configured:point("#804d1b"),fake:point("#555555"),
    labels:{visible:true,size:12,color:"#202020",background:"#ffffff",opacity:100},
    links:line("#315b89"),rx:area("#377bb1"),tx:area("#53894b",1,6,"dotted"),
    estimate:area("#9d7431",1,15,"dotted"),gps:point("#7946a0",8),trail:line("#7946a0",2,"solid")
  };
  const titles={local:"Local station",configured:"Other stations",fake:"Test stations",labels:"Station names",
    links:"Connection lines",rx:"RX coverage",tx:"TX coverage",estimate:"Inferred area",gps:"GPS points",trail:"GPS trails"};
  const fields={
    color:["Colour","color"],outline:["Outline colour","color"],background:["Background colour","color"],
    fillColor:["Fill colour","color"],size:["Size (px)","range",6,40],outlineWidth:["Outline thickness (px)","range",0,6],
    width:["Line thickness (px)","range",1,8],opacity:["Opacity (%)","range",10,100],
    fill:["Fill opacity (%)","range",0,100],shape:["Marker design","select",["circle","square","diamond"]],
    dash:["Line design","select",["solid","dashed","dotted"]],visible:["Show names","checkbox"]
  };
  const spec=(group,name)=>group==="labels"&&name==="size"?["Text size (px)","range",9,20]:fields[name];
  function validate(group,name,value){
    const d=defaults[group]?.[name];if(d===undefined)return undefined;
    const f=spec(group,name);
    if(f[1]==="color")return typeof value==="string"&&/^#[0-9a-f]{6}$/i.test(value)?value:d;
    if(f[1]==="range")return typeof value==="number"&&Number.isFinite(value)?Math.max(f[2],Math.min(f[3],Math.round(value))):d;
    if(f[1]==="select")return f[2].includes(value)?value:d;
    return typeof value==="boolean"?value:d;
  }
  function normalize(raw){
    return Object.fromEntries(Object.entries(defaults).map(([group,values])=>[group,
      Object.fromEntries(Object.keys(values).map(name=>[name,validate(group,name,raw?.[group]?.[name])]))]));
  }
  let settings=normalize(null),selected="local",storageOK=true;
  try{settings=normalize(JSON.parse(localStorage.getItem(key)||"null"));}catch{storageOK=false;}
  function persist(){
    try{localStorage.setItem(key,JSON.stringify(settings));storageOK=true;}catch{storageOK=false;}
    const status=document.getElementById("map-appearance-status");
    if(status)status.textContent=storageOK?"Saved in this browser.":"Applied for this session; browser storage unavailable.";
  }
  function get(group){return {...settings[group]};}
  function dash(value){return value==="dashed"?"6 4":value==="dotted"?"2 4":null;}
  function path(group){
    const p=get(group);
    return {color:p.color,weight:p.width,opacity:p.opacity/100,dashArray:dash(p.dash),
      ...(p.fill===undefined?{}:{fillColor:p.fillColor,fillOpacity:p.fill/100})};
  }
  function svgPath(group,paint=path(group)){
    const p=paint;
    return 'stroke="'+p.color+'" stroke-width="'+p.weight+'" stroke-opacity="'+p.opacity+'"'+
      (p.dashArray?' stroke-dasharray="'+p.dashArray+'"':'')+
      (p.fillColor?' fill="'+p.fillColor+'" fill-opacity="'+p.fillOpacity+'"':' fill="none"');
  }
  function markerStyle(group){
    const p=get(group);
    return 'width:'+p.size+'px;height:'+p.size+'px;background:'+p.color+';border:'+p.outlineWidth+'px solid '+p.outline+
      ';opacity:'+p.opacity/100+';border-radius:'+(p.shape==="circle"?"50%":"2px")+';'+(p.shape==="diamond"?"transform:rotate(45deg);":"");
  }
  function svgPoint(group,x,y,scale=1){
    const p=get(group),r=p.size*scale/2;
    const common=' fill="'+p.color+'" stroke="'+p.outline+'" stroke-width="'+p.outlineWidth*scale+'" opacity="'+p.opacity/100+'"';
    return p.shape==="circle"?'<circle cx="'+x+'" cy="'+y+'" r="'+r+'"'+common+'/>':
      '<rect x="'+(x-r)+'" y="'+(y-r)+'" width="'+2*r+'" height="'+2*r+'"'+common+
      (p.shape==="diamond"?' transform="rotate(45 '+x+' '+y+')"':'')+'/>';
  }
  function labelStyle(){
    const p=get("labels");
    return '--rb-label-color:'+p.color+';--rb-label-bg:'+p.background+';--rb-label-size:'+p.size+'px;--rb-label-opacity:'+p.opacity/100;
  }
  function controls(){
    return Object.entries(settings[selected]).map(([name,v])=>{
      const [label,type,a,b]=spec(selected,name),id="map-appearance-"+name;
      let input;
      if(type==="select")input='<select id="'+id+'" data-appearance-field="'+name+'">'+a.map(opt=>'<option value="'+opt+'" '+(v===opt?"selected":"")+'>'+opt+'</option>').join("")+'</select>';
      else if(type==="checkbox")input='<input id="'+id+'" data-appearance-field="'+name+'" type="checkbox" '+(v?"checked":"")+'>';
      else input='<input id="'+id+'" data-appearance-field="'+name+'" type="'+type+'" value="'+v+'"'+(type==="range"?' min="'+a+'" max="'+b+'" step="1"':'')+'>'+(type==="range"?'<output for="'+id+'">'+v+'</output>':"");
      return '<div class="appearance-row"><label for="'+id+'">'+label+'</label><div>'+input+'</div></div>';
    }).join("");
  }
  function html(){
    return '<fieldset class="map-appearance"><legend>Map appearance</legend><small>Change how map overlays look. This does not change radio range or transmit settings.</small>'+
      '<div class="appearance-picker" role="group" aria-label="Choose map element">'+
      [["Stations",["local","configured","fake","labels"]],["Links and coverage",["links","rx","tx","estimate"]],["GPS",["gps","trail"]]].map(([label,groups])=>'<div class="appearance-category"><strong>'+label+'</strong><div class="appearance-options">'+groups.map(g=>'<button type="button" data-appearance-group="'+g+'" aria-pressed="'+(selected===g)+'">'+titles[g]+'</button>').join("")+'</div></div>').join("")+'</div>'+
      '<h3 id="map-appearance-heading">Editing: '+titles[selected]+'</h3>'+
      '<div id="map-appearance-controls">'+controls()+'</div><div class="appearance-preview" id="map-appearance-preview">'+preview()+'</div>'+
      '<div class="actions"><button type="button" id="map-appearance-reset">Reset this element</button><button type="button" id="map-appearance-reset-all">Reset all appearance</button></div>'+
      '<small id="map-appearance-status" role="status">'+(storageOK?"Saved locally in this browser.":"Browser storage unavailable; session only.")+'</small></fieldset>';
  }
  function preview(){
    const group=selected,p=get(group);
    if(group==="labels")return '<span style="font-size:'+p.size+'px;color:'+p.color+';background:'+p.background+';opacity:'+p.opacity/100+';padding:4px;border:1px solid #555">'+(p.visible?"BASE-01 [LOCAL]":"Names hidden")+'</span>';
    return '<svg viewBox="0 0 180 60" width="180" height="60" aria-label="Appearance preview">'+
      (p.shape?svgPoint(group,90,30):p.fill!==undefined?'<circle cx="90" cy="30" r="23" '+svgPath(group)+'/>' : '<path d="M15 45 Q90 0 165 45" '+svgPath(group)+'/>')+'</svg>';
  }
  function refreshControls(){
    const heading=document.getElementById("map-appearance-heading");if(heading)heading.textContent="Editing: "+titles[selected];
    if(document.querySelectorAll)for(const button of document.querySelectorAll("[data-appearance-group]"))button.setAttribute("aria-pressed",String(button.dataset.appearanceGroup===selected));
    const el=document.getElementById("map-appearance-controls");if(el)el.innerHTML=controls();
    refreshPreview();
  }
  function refreshPreview(){
    const el=document.getElementById("map-appearance-preview");if(el)el.innerHTML=preview();
  }
  function apply(){
    persist();refreshPreview();
    window.RadioMapPreview?.refreshAppearance?.();
  }
  document.addEventListener("change",e=>{
    const t=e.target;if(!t)return;
    if(t.id==="map-appearance-group"&&Object.hasOwn(defaults,t.value)){selected=t.value;refreshControls();return;}
    if(t.dataset?.appearanceGroup&&Object.hasOwn(defaults,t.dataset.appearanceGroup)){selected=t.dataset.appearanceGroup;refreshControls();return;}
    const name=t.dataset?.appearanceField;if(!name)return;
    const v=t.type==="checkbox"?t.checked:t.type==="range"?Number(t.value):t.value;
    const valid=validate(selected,name,v);if(valid===undefined)return;
    settings[selected][name]=valid;apply();
  });
  document.addEventListener("input",e=>{
    const t=e.target,name=t?.dataset?.appearanceField;if(!name)return;
    const v=t.type==="range"?Number(t.value):t.type==="checkbox"?t.checked:t.value;
    const valid=validate(selected,name,v);if(valid===undefined)return;
    settings[selected][name]=valid;
    const output=t.parentElement?.querySelector("output");if(output)output.textContent=valid;
    apply();
  });
  document.addEventListener("click",e=>{
    const group=e.target?.dataset?.appearanceGroup;
    if(group&&Object.hasOwn(defaults,group)){selected=group;refreshControls();return;}
    if(e.target?.id==="map-appearance-reset")settings[selected]={...defaults[selected]};
    else if(e.target?.id==="map-appearance-reset-all")settings=normalize(null);
    else return;
    refreshControls();apply();
  });
  window.RadioMapAppearance={get,path,svgPath,markerStyle,svgPoint,labelStyle,html,normalize};
})();
