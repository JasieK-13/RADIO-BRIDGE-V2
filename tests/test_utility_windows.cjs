/* Run with node tests/test_utility_windows.cjs */
function run(source){
 let count=0;const check=(x,m)=>{if(!x)throw Error(m);count++;};
 const listeners={},saved={},hostChildren=[],toolbar=[];
 const winEvents={};
 function el(tag){
   const e={tag,style:{},dataset:{},attrs:{},children:[],listeners:{},scrollTop:0,
     classList:{toggle(){}},setAttribute(k,v){this.attrs[k]=v;},
     append(...nodes){this.children.push(...nodes);for(const n of nodes)n.parent=this;},
     remove(){if(this.parent)this.parent.children=this.parent.children.filter(n=>n!==this);},
     addEventListener(k,fn){this.listeners[k]=fn;},focus(){document.activeElement=this;},
     contains(node){return this===node||this.children.some(c=>c.contains(node));},
     matches(){return ["input","textarea","select"].includes(tag);},
     querySelectorAll(q){return q==="[data-window-tab]"?this.tabs||[]:q==="[data-window-page]"?this.pages||[]:[];},
     querySelector(q){if(q===".rb-tab-content")return this.content||null;return null;},
     get offsetWidth(){return parseFloat(this.style.width)||570;},get offsetHeight(){return parseFloat(this.style.height)||300;},
     getBoundingClientRect(){return {left:parseFloat(this.style.left)||0,top:parseFloat(this.style.top)||0,width:this.offsetWidth,height:this.offsetHeight};}
   };
   Object.defineProperty(e,"innerHTML",{get(){return this.html||"";},set(v){this.html=v;this.tabs=[...v.matchAll(/data-window-tab="(\d+)"/g)].map(m=>{const b=el("button");b.dataset.windowTab=m[1];b.closest=()=>b;return b;});this.pages=[...v.matchAll(/data-window-page="(\d+)"/g)].map(m=>{const p=el("section");p.dataset.windowPage=m[1];return p;});this.content=this.tabs.length?el("div"):null;}});
   return e;
 }
 const host=el("div");
 const button=el("button");button.dataset.open="settings";toolbar.push(button);
 const document={activeElement:null,getElementById:()=>host,createElement:el,querySelectorAll:()=>toolbar,querySelector:()=>button,addEventListener:(n,f)=>listeners[n]=f,dispatchEvent:e=>listeners[e.type]?.(e)};
 const window={innerWidth:1200,innerHeight:800,addEventListener:(n,f)=>winEvents[n]=f,RadioUISettings:{windowRect:id=>saved[id]||null,setWindow:(id,r)=>saved[id]=r}};
 new Function("window","document","Event",source)(window,document,function(type){this.type=type;});
 const w=window.RadioWindows,section={title:"Settings",body:'<button data-window-tab="0"></button><button data-window-tab="1"></button><section data-window-page="0"></section><section data-window-page="1"></section>'};
 w.toggle("settings",section);
 check(host.children.length===1,"window opened");
 let box=host.children[0],body=box.children[1];
 check(box.offsetWidth===700&&box.offsetHeight===500,"standard dimensions");
 check(box.style.left==="250px"&&box.style.top==="150px","centered");
 check(button.attrs["aria-expanded"]==="true","toolbar active");
 check(body.pages[0].hidden===false&&body.pages[1].hidden===true,"initial page");
 body.content.scrollTop=33;
 body.listeners.click({target:body.tabs[1]});
 check(body.pages[0].hidden&& !body.pages[1].hidden,"switch tab");
 body.content.scrollTop=17;
 w.refreshAll({settings:{...section,body:section.body+"changed"}});
 check(!body.pages[1].hidden&&body.content.scrollTop===17,"refresh retains page and scroll");
 body.listeners.click({target:body.tabs[0]});
 check(body.content.scrollTop===33,"per-tab scroll");
 w.toggle("settings",section);
 check(host.children.length===0&&button.attrs["aria-expanded"]==="false","toggle closes");
 saved.settings={x:999,y:999,w:800,h:700};
 w.toggle("settings",section);box=host.children[0];
 check(box.offsetWidth===800&&box.offsetHeight===700&&box.style.left==="400px"&&box.style.top==="100px","saved rectangle clamped");
 window.innerWidth=360;window.innerHeight=300;winEvents.resize();
 check(box.offsetWidth<=360&&box.offsetHeight<=288,"small screen fit");
 listeners["rb-layout-reset"]();
 check(box.offsetWidth<=360&&box.offsetHeight<=288,"reset respects viewport");
 w.close("settings");
 check(host.children.length===0,"explicit close");
 window.innerWidth=1200;window.innerHeight=800;
 saved.peers={x:0,y:0,w:1100,h:790};
 w.open("peers",section);box=host.children[0];
 check(box.offsetHeight===540,"oversized saved peer window capped");
 w.close("peers");w.open("messages",section);box=host.children[0];
 check(box.offsetWidth===640&&box.offsetHeight===420,"smaller messages default");
 w.close("messages");saved.messages={x:0,y:0,w:1100,h:790};w.open("messages",section);box=host.children[0];
 check(box.offsetHeight===480,"oversized saved message window capped");
 window.innerHeight=400;winEvents.resize();
 check(box.offsetHeight<=320,"compact windows cap at 80 percent of screen");
 return count;
}
if(typeof module!=="undefined"){module.exports=run;if(require.main===module){const fs=require("node:fs"),path=require("node:path");console.log(run(fs.readFileSync(path.join(__dirname,"../src/radio_bridge/web/static/floating-windows.js"),"utf8"))+" utility window assertions passed");}}
