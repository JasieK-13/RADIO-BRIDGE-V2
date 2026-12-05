/* Run: node tests/test_ui_settings.cjs */
function runTests(source){
 let count=0;
 function check(ok,label){if(!ok)throw Error(label);count++;}
 function boot(saved,{dark=false,fail=false}={}){
   const listeners={},mediaListeners={};
   let data=saved;
   const document={documentElement:{dataset:{}},getElementById:()=>null,
     addEventListener:(n,f)=>{listeners[n]=f;},dispatchEvent:e=>{if(listeners[e.type])listeners[e.type](e);}};
   const media={matches:dark,addEventListener:(n,f)=>{mediaListeners[n]=f;}};
   const window={matchMedia:()=>media};
   const storage={getItem:()=>{if(fail)throw Error("blocked");return data;},
      setItem:(_,v)=>{if(fail)throw Error("blocked");data=v;}};
   new Function("window","document","localStorage","Event",source)(window,document,storage,function(type){this.type=type;});
   return {api:window.RadioUISettings,document,media,data:()=>data,changeSystem:v=>{media.matches=v;mediaListeners.change();},change:v=>listeners.change({target:{id:"rb-theme",value:v}})};
 }
 let a=boot(null);
 check(a.document.documentElement.dataset.theme==="light","default light");
 check(a.api.html().includes("Reset window and dashboard layout"),"settings present");
 a.change("dark");
 check(a.document.documentElement.dataset.theme==="dark","dark selected");
 a.api.setWindow("settings",{x:80,y:100,w:650,h:420});
 a.api.setWindow("tools",{x:10,y:20,w:300,h:250});
 a.api.setSplit("radio",32);
 a.api.setSplit("map",999);
 check(a.api.split("map")===90,"map split clamps to 90 percent");
 let b=boot(a.data());
 check(b.document.documentElement.dataset.theme==="dark","theme persisted");
 check(b.api.windowRect("settings").w===650&&b.api.windowRect("settings").x===80,"settings geometry persisted");
 check(b.api.windowRect("tools").y===20&&b.api.windowRect("tools").h===250,"independent geometry");
 check(b.api.split("radio")===32,"split persisted");
 check(b.api.split("map")===90,"90 percent map split persists");
 b.api.setTheme("system");
 check(b.document.documentElement.dataset.theme==="light","system light");
 b.changeSystem(true);
 check(b.document.documentElement.dataset.theme==="dark","system follows OS");
 b.api.resetLayout();
 check(b.api.windowRect("settings")===null&&b.api.split("radio")===undefined,"layout reset");
 check(b.document.documentElement.dataset.theme==="dark","layout reset preserves theme");
 const c=boot(JSON.stringify({theme:"invalid",windows:{settings:{x:"bad",y:0,w:100,h:100}},splits:{log:0}}));
 check(c.document.documentElement.dataset.theme==="light"&&c.api.windowRect("settings")===null&&c.api.split("log")===35,"invalid preferences normalized");
 const d=boot(null,{fail:true});
 d.api.setTheme("dark");
 check(d.document.documentElement.dataset.theme==="dark"&&d.api.html().includes("session only"),"storage failure fallback");
 check(boot("{broken").document.documentElement.dataset.theme==="light","corrupt JSON fallback");
 return count;
}
if(typeof module!=="undefined"){module.exports=runTests;if(require.main===module){const fs=require("node:fs");const path=require("node:path");console.log(runTests(fs.readFileSync(path.join(__dirname,"../src/radio_bridge/web/static/ui-settings.js"),"utf8"))+" UI preference assertions passed");}}
