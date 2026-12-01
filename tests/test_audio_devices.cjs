/* Mocked device permission, exact input, output routing and persistence. */
async function run(source){
 let n=0;const check=(ok,m)=>{if(!ok)throw Error(m);n++;};
 function boot(saved,supported=true){
   let data=saved,captured=0,stopped=0;
   const events={},devices=[{kind:"audioinput",deviceId:"mic-1",label:"USB mic"},{kind:"audiooutput",deviceId:"speaker-1",label:"Headphones"}];
   const document={getElementById:()=>null,addEventListener:(k,f)=>events[k]=f};
   const navigator={mediaDevices:{enumerateDevices:async()=>devices,getUserMedia:async()=>{captured++;return {getTracks:()=>[{stop:()=>stopped++}]};}}};
   const localStorage={getItem:()=>data,setItem:(_,v)=>data=v};
   const window={};
   class AudioContext{}
   if(supported)AudioContext.prototype.setSinkId=async()=>{};
   new Function("window","document","navigator","location","localStorage","AudioContext",source)(window,document,navigator,{protocol:"file:"},localStorage,AudioContext);
   return {api:window.RadioAudioDevices,change:(id,value)=>events.change({target:{id,value}}),data:()=>data,captured:()=>captured,stopped:()=>stopped,window};
 }
 const a=boot(null);
 check(!a.api.inputConstraints().audio.deviceId,"default microphone");
 await a.api.refresh();check(a.captured()===0,"enumeration does not capture");
 await a.api.refresh(true);check(a.captured()===1&&a.stopped()===1,"permission stream stopped");
 a.window.RadioVoiceActive=()=>true;await a.api.refresh(true);check(a.captured()===1,"no permission capture during voice");
 a.change("rb-audio-input","mic-1");a.change("rb-audio-output","speaker-1");
 check(a.api.inputConstraints().audio.deviceId.exact==="mic-1","selected input exact constraint");
 let sink;
 await a.api.applyOutput({setSinkId:async id=>{sink=id}});check(sink==="speaker-1","selected sink applied");
 const b=boot(a.data());check(b.api.inputConstraints().audio.deviceId.exact==="mic-1","input persists");
 await b.api.applyOutput({setSinkId:async id=>{sink=id}});check(sink==="speaker-1","output persists");
 let failed=false;try{await b.api.applyOutput({})}catch{failed=true}check(failed,"unsupported output fails explicitly");
 b.change("rb-audio-output","");await b.api.applyOutput({setSinkId:async id=>{sink=id}});check(sink==="","default output restored");
 await b.api.applyOutput({});check(true,"default output works without sink API");
 const c=boot("{bad");check(!c.api.inputConstraints().audio.deviceId,"corrupt preferences safely ignored");
 return n;
}
if(typeof module!=="undefined"){module.exports=run;if(require.main===module){const fs=require("node:fs"),path=require("node:path");run(fs.readFileSync(path.join(__dirname,"../src/radio_bridge/web/static/audio-devices.js"),"utf8")).then(n=>console.log(n+" audio device assertions passed")).catch(e=>{console.error(e);process.exitCode=1;});}}
