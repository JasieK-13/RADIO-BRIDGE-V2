/* Voice volume behavior without opening a microphone or real socket. */
async function run(source){
 let count=0;const check=(ok,msg)=>{if(!ok)throw Error(msg);count++;};
 function boot(saved){
   const nodes={};
   function element(id){
     return nodes[id]||(nodes[id]={value:id==="#voice-volume"?"25":"",textContent:"",listeners:{},
       addEventListener(n,f){this.listeners[n]=f},classList:{toggle(){},remove(){},add(){}},setAttribute(){}});
   }
   const root={querySelector:element};
   const document={getElementById:()=>root,addEventListener(){}};
   const window={addEventListener(){}};
   let stored=saved,level;
   const localStorage={getItem:()=>stored,setItem:(_,v)=>{stored=v;}};
   class AudioContext{constructor(){this.sampleRate=16000;this.destination={};this.audioWorklet={addModule:async()=>{}};}
     createGain(){level={value:0};return {gain:level,connect(){}};}
     async resume(){} async close(){}
   }
   class WebSocket{constructor(){this.readyState=0;}}
   new Function("document","window","location","localStorage","AudioContext","WebSocket",source)(document,window,{protocol:"http:",host:"127.0.0.1:8765"},localStorage,AudioContext,WebSocket);
   return {nodes,stored:()=>stored,level:()=>level?.value};
 }
 let a=boot(null),slider=a.nodes["#voice-volume"],out=a.nodes["#voice-volume-value"];
 check(slider.value==="25"&&out.textContent==="25%","default 25 percent");
 await a.nodes["#voice-enable"].listeners.click();
 check(a.level()===.25,"initial gain");
 slider.value="72";slider.listeners.input();
 check(out.textContent==="72%"&&a.level()===.72,"live volume and readout");
 slider.listeners.change();check(a.stored()==="72","persist on change");
 slider.value="0";slider.listeners.input();slider.listeners.change();
 check(a.level()===0&&out.textContent==="0%"&&a.stored()==="0","zero mutes and persists");
 a=boot("72");check(a.nodes["#voice-volume"].value==="72","restored preference");
 a=boot("0");check(a.nodes["#voice-volume-value"].textContent==="0%","restore mute");
 a=boot("nonsense");check(a.nodes["#voice-volume"].value==="25","invalid preference fallback");
 return count;
}
if(typeof module!=="undefined"){module.exports=run;if(require.main===module){const fs=require("node:fs"),path=require("node:path");run(fs.readFileSync(path.join(__dirname,"../src/radio_bridge/web/static/voice.js"),"utf8")).then(n=>console.log(n+" voice volume assertions passed")).catch(e=>{console.error(e);process.exitCode=1;});}}
