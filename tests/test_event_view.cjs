/* Existing event/position records combined for display only. */
function run(source){
 const window={};new Function("window",source)(window);
 const state={mode:"simulation",events:[{id:3,kind:"GPS",time:"2026-12-01T11:00:01Z",text:"Synthetic report received"},{id:1,kind:"NETWORK",time:"2026-12-01T10:00:00Z",text:"Connected"}],positions:[{id:2,radio:"TEST-100",latitude:1.25,longitude:2.5,time:"2026-12-01T11:00:00Z",synthetic:true}]};
 const original=JSON.stringify(state),rows=window.RadioEventView.rows(state);
 let n=0;const check=(ok,m)=>{if(!ok)throw Error(m);n++;};
 check(rows.length===3,"retain events and detailed GPS reports");
 check(rows.map(r=>r.kind).join(",")==="GPS,GPS,NETWORK","chronological merged log");
 check(rows[1].text.includes("TEST-100")&&rows[1].text.includes("1.25, 2.5")&&rows[1].text.includes("synthetic"),"GPS details and simulation label");
 check(rows[1].id==="gps-report:2","distinct report identity");
 check(JSON.stringify(state)===original,"source state unchanged");
 check(window.RadioEventView.rows({}).length===0,"empty state");
 return n;
}
if(typeof module!=="undefined"){module.exports=run;if(require.main===module){const fs=require("node:fs"),path=require("node:path");console.log(run(fs.readFileSync(path.join(__dirname,"../src/radio_bridge/web/static/event-view.js"),"utf8"))+" event view assertions passed");}}
