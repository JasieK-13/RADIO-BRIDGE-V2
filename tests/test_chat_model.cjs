/* Pure presentation tests against the existing status contract. */
function run(source){
 const window={},document={addEventListener(){}};
 new Function("window","document",source)(window,document);
 const model=window.RadioChat.model;
 let n=0;const check=(ok,msg)=>{if(!ok)throw Error(msg);n++;};
 const state={station:{id:"LOCAL"},network:{peers:[{id:"p1",remote_id:"A",name:"Same",status:"connected"},{id:"p2",remote_id:"B",name:"Same",status:"offline"}],via:[{id:"C",name:"Relay target"}]},messages:[{from:"Same",from_id:"A",transport:"peer (test)",text:"A1",time:"2026-12-01T10:00:00Z"},{from:"Same",from_id:"B",transport:"peer (test)",text:"B1"},{from:"Old",transport:"peer (test)",text:"legacy"},{from:"TEST",text:"simulated"},{from:"C",from_id:"C",transport:"peer relay (test)",text:"relay"}],outbox:[{to:"p1",to_name:"Same",status:"Queued to peer link (test; no receipt)",text:"A2",time:"2026-12-01T10:01:00Z"},{to:"C",status:"Queued to peer link (test; no receipt)",text:"C2"},{to:"unknown",status:"Queued to peer link (test; no receipt)",text:"orphan"},{to:"A",status:"Local draft — not sent",text:"draft"}]};
 let g=model(state);
 check(!g.get("all").route&&g.get("all").records.length===0,"no invented broadcast route or history");
 check(g.get("station:A").records.map(m=>m.text).join(",")==="A1,A2","incoming and outgoing direct conversation");
 check(g.get("station:B").records.length===1&&!g.get("station:B").route,"offline conversation preserved");
 check(g.get("station:A").route.peer_id==="p1"&&!g.get("station:A").route.to,"unchanged direct payload");
 check(g.get("station:C").route.peer_id==="p1"&&g.get("station:C").route.to==="C","existing single-link relay payload");
 check(g.get("station:C").records.length===2,"relay conversation history");
 check(g.get("local").records.length===2,"simulation and local draft separated");
 check(g.get("unknown").records.length===2,"unassigned records not guessed by label");
 state.network.peers[1].status="connected";g=model(state);
 check(!g.get("station:C").route,"ambiguous relay not guessed");
 check(g.get("station:B").route.peer_id==="p2","private route independent");
 const recent=Array.from({length:15},(_,i)=>({dir:i%2?"tx":"rx",text:"Message "+i+" <test>\nsecond line",time:"2026-12-01T10:00:00Z",from:"A"}));
 const html=window.RadioChat.quickHistory(recent,{name:"A"},"all",new Set());
 check((html.match(/class="quick-line /g)||[]).length===12,"twelve recent messages");
 check(html.includes("&lt;test&gt;")&&!html.includes("<test>"),"escape message body");
 check(html.includes("second line")&&html.includes("outgoing")&&html.includes("incoming"),"full text and directions");
 check(html.includes("not a group chat"),"no misleading broadcast");
 check(window.RadioChat.quickHistory([],{name:"A"},"station:A",new Set()).includes("No messages"),"empty state");
 return n;
}
if(typeof module!=="undefined"){module.exports=run;if(require.main===module){const fs=require("node:fs"),path=require("node:path");console.log(run(fs.readFileSync(path.join(__dirname,"../src/radio_bridge/web/static/chat.js"),"utf8"))+" chat model assertions passed");}}
