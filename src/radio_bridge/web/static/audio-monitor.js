(function(){
"use strict";
const el=id=>document.getElementById(id);
const req=async(path,body)=>{
 const opts=body===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json","X-Radio-Bridge":"local-ui"},body:JSON.stringify(body)};
 const r=await fetch("/api/v1/audio/"+path,{cache:"no-store",...opts});
 const data=await r.json();
 if(!r.ok)throw Error(typeof data.detail==="string"?data.detail:"Audio request failed ("+r.status+")");
 return data;
};
function fill(id,items){
 const sel=el(id);const old=sel.value;sel.replaceChildren();
 const blank=new Option("Select a device","");sel.add(blank);
 for(const item of items)sel.add(new Option(item.label,item.id));
 if(items.some(item=>String(item.id)===old))sel.value=old;
}
let busy=false,active=false;
function buttons(){el("start").disabled=busy||active;el("stop").disabled=busy||!active;}
function show(s){
 el("state").textContent=s.state;active=["starting","running","stopping"].includes(s.state);buttons();
 el("stats").textContent=Object.entries(s.stats||{}).map(([k,v])=>k.replaceAll("_"," ")+": "+v).join(" | ")||"No audio counters yet.";
 if(s.error)el("error").textContent=s.error;
}
async function refresh(){
 try{const d=await req("devices");fill("input",d.inputs);fill("output",d.outputs);}
 catch(e){el("error").textContent=e.message;}
}
async function poll(){if(busy)return;try{show(await req("status"));}catch(e){el("state").textContent="Disconnected";el("error").textContent=e.message;el("start").disabled=true;}}
el("config").addEventListener("submit",async e=>{
 e.preventDefault();if(busy||active)return;
 busy=true;buttons();el("error").textContent="";
 try{show(await req("start",{input_id:Number(el("input").value),output_id:Number(el("output").value),seconds:Number(el("seconds").value),confirmed:el("confirm").checked}));}
 catch(e){el("error").textContent=e.message;}
 finally{el("confirm").checked=false;busy=false;buttons();}
});
el("stop").addEventListener("click",async()=>{
 if(busy)return;busy=true;buttons();
 try{show(await req("stop",{}));}catch(e){el("error").textContent=e.message;}
 finally{busy=false;buttons();}
});
el("refresh").addEventListener("click",refresh);
buttons();refresh();poll();setInterval(poll,1000);
})();