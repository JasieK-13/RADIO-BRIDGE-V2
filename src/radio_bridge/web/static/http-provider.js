/* Same provider contract; backend owns all state. Never falls back silently. */
(function(){
 if(location.protocol==="file:")return;
 let last="",listeners=new Set(),connectionListeners=new Set(),pending=false,connected=false,epoch=0,actions=Promise.resolve();
 const status=message=>{const el=document.getElementById("connection-status");if(el)el.textContent=message;};
 function publish(data){const restored=!connected;connected=true;const key=JSON.stringify(data);if(key!==last){last=key;listeners.forEach(fn=>fn(data))}if(restored)connectionListeners.forEach(fn=>fn(true));status("Backend connected · Simulation mode · RF disabled");}
 async function request(path,options={}){const response=await fetch("/api/v1/"+path,{cache:"no-store",...options});if(!response.ok){let message="HTTP "+response.status;try{const data=await response.json();if(typeof data.detail==="string")message=data.detail}catch{}throw Error(message)}return response.json();}
 async function refresh(){
  const revision=epoch, controller=new AbortController();
  const timeout=setTimeout(()=>controller.abort(),5000);
  try{
   const data=await request("status",{signal:controller.signal});
   if(revision===epoch)publish(data);
   return data;
  }finally{clearTimeout(timeout);}
 }
 async function poll(){
  if(pending)return;
  pending=true;
  const revision=epoch;
  try{await refresh();}
  catch{
   if(revision!==epoch)return;
   if(connected){connected=false;connectionListeners.forEach(fn=>fn(false));}
   status("Backend disconnected — retrying. Displayed data may be stale.");
  }finally{pending=false;}
 }
 window.RadioProvider={getState:refresh,subscribe(fn){listeners.add(fn);return()=>listeners.delete(fn)},
 isConnected:()=>connected,subscribeConnection(fn){connectionListeners.add(fn);return()=>connectionListeners.delete(fn)},dispatch(action,payload={}){
 const task=actions.then(async()=>{if(!connected)throw Error("Backend not connected.");epoch++;try{const data=await request("actions",{method:"POST",headers:{"Content-Type":"application/json","X-Radio-Bridge":"local-ui"},body:JSON.stringify({action,payload})});epoch++;publish(data);return data}catch(e){epoch++;throw e}});
 actions=task.catch(()=>{});return task;
 }};
 setInterval(poll,1000);
})();
