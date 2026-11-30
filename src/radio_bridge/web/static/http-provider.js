/* Same provider contract; backend owns all state. Never falls back silently. */
(function(){
 if(location.protocol==="file:")return;
 let last="",listeners=new Set(),pending=false,connected=false,epoch=0,actions=Promise.resolve();
 const status=message=>{const el=document.getElementById("connection-status");if(el)el.textContent=message;};
 function publish(data){const key=JSON.stringify(data);if(key!==last){last=key;listeners.forEach(fn=>fn(data))}connected=true;status("Backend connected · Simulation mode · RF disabled");}
 async function request(path,options={}){const response=await fetch("/api/v1/"+path,{cache:"no-store",...options});if(!response.ok){let message="HTTP "+response.status;try{const data=await response.json();if(typeof data.detail==="string")message=data.detail}catch{}throw Error(message)}return response.json();}
 async function refresh(){const revision=epoch;const data=await request("status");if(revision===epoch)publish(data);return data;}
 async function poll(){if(pending)return;pending=true;try{await refresh()}catch{connected=false;status("Backend disconnected — retrying. Displayed data may be stale.")}finally{pending=false}}
 window.RadioProvider={getState:refresh,subscribe(fn){listeners.add(fn);return()=>listeners.delete(fn)},dispatch(action,payload={}){
 const task=actions.then(async()=>{if(!connected)throw Error("Backend not connected.");epoch++;try{const data=await request("actions",{method:"POST",headers:{"Content-Type":"application/json","X-Radio-Bridge":"local-ui"},body:JSON.stringify({action,payload})});epoch++;publish(data);return data}catch(e){epoch++;throw e}});
 actions=task.catch(()=>{});return task;
 }};
 setInterval(poll,1000);
})();