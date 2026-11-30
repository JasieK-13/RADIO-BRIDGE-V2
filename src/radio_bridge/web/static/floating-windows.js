/* Independent, modeless, movable utility windows. No external dependencies. */
(function(){
  "use strict";
  const host=document.getElementById("floating-windows");
  const windows=new Map();
  let depth=1100;
  function raise(win){win.style.zIndex=String(++depth);}
  function clamp(win,x,y){
    const maxX=Math.max(0,window.innerWidth-win.offsetWidth);
    const maxY=Math.max(0,window.innerHeight-win.offsetHeight);
    win.style.left=Math.max(0,Math.min(maxX,x))+"px";
    win.style.top=Math.max(0,Math.min(maxY,y))+"px";
  }
  function saveRect(id,win){const r=win.getBoundingClientRect();window.RadioUISettings.setWindow(id,{x:r.left,y:r.top,w:r.width,h:r.height});}
  function fit(win,rect){
    win.style.width=Math.min(window.innerWidth,Math.max(Math.min(250,window.innerWidth),rect.w))+"px";
    win.style.height=Math.min(Math.max(1,window.innerHeight-12),Math.max(Math.min(140,Math.max(1,window.innerHeight-12)),rect.h))+"px";
    clamp(win,rect.x,rect.y);
  }
  function defaultPosition(win,offset=0){win.style.width="";win.style.height="";clamp(win,Math.max(8,(window.innerWidth-win.offsetWidth)/2)+offset,65+offset);}
  function refresh(id,section){
    const item=windows.get(id);if(!item||!section)return;
    item.title.textContent=section.title;
    const html=section.body;
    if(item.html===html){item.pending=null;return;}
    const active=document.activeElement;
    // Do not interrupt a native colour picker, slider drag or editing session.
    if(active&&item.body.contains(active)&&active.matches("input,textarea,select")){
      item.pending=section;return;
    }
    const scroll=item.body.scrollTop;
    item.body.innerHTML=html;item.html=html;item.pending=null;
    item.body.scrollTop=scroll;
  }
  function open(id,section){
    if(windows.has(id)){const item=windows.get(id);raise(item.win);refresh(id,section);return;}
    const win=document.createElement("section");
    win.className="rb-floating-window";win.setAttribute("role","dialog");win.setAttribute("aria-modal","false");
    win.setAttribute("aria-labelledby","rb-window-title-"+id);
    const bar=document.createElement("div");bar.className="rb-window-titlebar";
    const title=document.createElement("strong");title.id="rb-window-title-"+id;title.textContent=section.title;
    const close=document.createElement("button");close.type="button";close.textContent="×";close.setAttribute("aria-label","Close "+section.title);
    const body=document.createElement("div");body.className="rb-window-body";body.innerHTML=section.body;
    const grip=document.createElement("button");grip.type="button";grip.className="rb-window-grip";grip.textContent="◢";grip.setAttribute("aria-label","Resize window; arrow keys change size");
    bar.append(title,close);win.append(bar,body,grip);host.append(win);
    const item={win,title,body,html:section.body,pending:null};windows.set(id,item);
    raise(win);const saved=window.RadioUISettings.windowRect(id);if(saved)fit(win,saved);else defaultPosition(win,(windows.size-1)*24);
    close.addEventListener("click",()=>{
      windows.delete(id);win.remove();
      document.querySelector('#nav [data-open="'+id+'"]')?.focus({preventScroll:true});
    });
    win.addEventListener("pointerdown",()=>raise(win));
    win.addEventListener("focusin",()=>raise(win));
    body.addEventListener("focusout",()=>queueMicrotask(()=>{
      if(item.pending&&!body.contains(document.activeElement))refresh(id,item.pending);
    }));
    let drag=null;
    bar.addEventListener("pointerdown",e=>{
      if(e.button!==0||e.target.closest("button"))return;
      e.preventDefault();const r=win.getBoundingClientRect();
      drag={id:e.pointerId,x:e.clientX-r.left,y:e.clientY-r.top};
      bar.setPointerCapture(e.pointerId);raise(win);
    });
    bar.addEventListener("pointermove",e=>{
      if(drag&&drag.id===e.pointerId)clamp(win,e.clientX-drag.x,e.clientY-drag.y);
    });
    for(const name of ["pointerup","pointercancel","lostpointercapture"]){
      bar.addEventListener(name,e=>{if(drag&&drag.id===e.pointerId){drag=null;saveRect(id,win);}});
    }
    let sizing=null;
    function resizeTo(width,height){
      const r=win.getBoundingClientRect();
      const maxW=Math.max(1,window.innerWidth-r.left),maxH=Math.max(1,window.innerHeight-r.top);
      win.style.width=Math.min(maxW,Math.max(Math.min(250,maxW),width))+"px";
      win.style.height=Math.min(maxH,Math.max(Math.min(140,maxH),height))+"px";
    }
    grip.addEventListener("pointerdown",e=>{
      if(e.button!==0)return;e.preventDefault();raise(win);
      sizing={id:e.pointerId,x:e.clientX,y:e.clientY,w:win.offsetWidth,h:win.offsetHeight};
      grip.setPointerCapture(e.pointerId);
    });
    grip.addEventListener("pointermove",e=>{if(sizing&&sizing.id===e.pointerId)resizeTo(sizing.w+e.clientX-sizing.x,sizing.h+e.clientY-sizing.y);});
    for(const name of ["pointerup","pointercancel","lostpointercapture"])grip.addEventListener(name,e=>{if(sizing&&sizing.id===e.pointerId){sizing=null;saveRect(id,win);}});
    grip.addEventListener("keydown",e=>{
      if(!["ArrowLeft","ArrowRight","ArrowUp","ArrowDown"].includes(e.key))return;e.preventDefault();
      resizeTo(win.offsetWidth+(e.key==="ArrowRight"?20:e.key==="ArrowLeft"?-20:0),win.offsetHeight+(e.key==="ArrowDown"?20:e.key==="ArrowUp"?-20:0));saveRect(id,win);
    });
    // Keyboard alternative to dragging: focus title bar, use arrow keys.
    bar.tabIndex=0;bar.setAttribute("aria-label","Window title; arrow keys move window");
    bar.addEventListener("keydown",e=>{
      if(e.target!==bar||!["ArrowLeft","ArrowRight","ArrowUp","ArrowDown"].includes(e.key))return;
      e.preventDefault();const r=win.getBoundingClientRect();
      clamp(win,r.left+(e.key==="ArrowLeft"?-20:e.key==="ArrowRight"?20:0),r.top+(e.key==="ArrowUp"?-20:e.key==="ArrowDown"?20:0));saveRect(id,win);
    });
    bar.focus({preventScroll:true});
  }
  function refreshAll(sections){for(const id of windows.keys())refresh(id,sections[id]);}
  window.addEventListener("resize",()=>{for(const {win} of windows.values()){const r=win.getBoundingClientRect();fit(win,{x:r.left,y:r.top,w:r.width,h:r.height});}});
  document.addEventListener("rb-layout-reset",()=>{let i=0;for(const {win} of windows.values())defaultPosition(win,(i++)*24);});
  window.RadioWindows={open,refreshAll,host};
})();
