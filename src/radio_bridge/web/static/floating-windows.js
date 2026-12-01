/* Independent, modeless, movable utility windows. No external dependencies. */
(function(){
  "use strict";
  const host=document.getElementById("floating-windows");
  const windows=new Map();
  let depth=1100;
  const lastTabs=new Map();
  const standardSize=id=>({settings:{w:700,h:500},peers:{w:700,h:480},messages:{w:640,h:420}}[id]||{w:420,h:220});
  const compact=id=>id==="peers"||id==="messages";
  function maxSize(id){const w=Math.max(1,window.innerWidth),h=Math.max(1,window.innerHeight-12);return {w:compact(id)?Math.min(w,Math.max(Math.min(250,w),Math.floor(w*.94))):w,h:compact(id)?Math.min(h,Math.max(Math.min(140,h),Math.floor(window.innerHeight*.80)),id==="peers"?540:480):h};}
  function syncButtons(){for(const b of document.querySelectorAll('[data-open]')){const active=windows.has(b.dataset.open);b.setAttribute('aria-expanded',String(active));b.classList.toggle('rb-window-open',active);}}
  function closeWindow(id,focus=true){const item=windows.get(id);if(!item)return;windows.delete(id);item.win.remove();syncButtons();if(focus)document.querySelector('#nav [data-open="'+id+'"]')?.focus({preventScroll:true});}
  function activateTab(id,item,index,restore=true){
    const buttons=[...item.body.querySelectorAll('[data-window-tab]')],pages=[...item.body.querySelectorAll('[data-window-page]')];
    if(!buttons.length)return;
    index=buttons.some(b=>b.dataset.windowTab===String(index))?String(index):'0';
    const content=item.body.querySelector('.rb-tab-content');
    if(restore&&content&&item.tab!==undefined)item.scrolls.set(item.tab,content.scrollTop);
    item.tab=index;lastTabs.set(id,index);
    for(const b of buttons)b.setAttribute('aria-pressed',String(b.dataset.windowTab===index));
    for(const p of pages)p.hidden=p.dataset.windowPage!==index;
    if(content)content.scrollTop=item.scrolls.get(index)||0;
  }
  function raise(win){win.style.zIndex=String(++depth);}
  function clamp(win,x,y){
    const maxX=Math.max(0,window.innerWidth-win.offsetWidth);
    const maxY=Math.max(0,window.innerHeight-win.offsetHeight);
    win.style.left=Math.max(0,Math.min(maxX,x))+"px";
    win.style.top=Math.max(0,Math.min(maxY,y))+"px";
  }
  function saveRect(id,win){const r=win.getBoundingClientRect();window.RadioUISettings.setWindow(id,{x:r.left,y:r.top,w:r.width,h:r.height});}
  function fit(id,win,rect){
    const max=maxSize(id);
    win.style.width=Math.min(max.w,Math.max(Math.min(250,max.w),rect.w))+"px";
    win.style.height=Math.min(max.h,Math.max(Math.min(140,max.h),rect.h))+"px";
    clamp(win,rect.x,rect.y);
  }
  function defaultPosition(id,win,offset=0){const size=standardSize(id),max=maxSize(id),w=Math.min(size.w,max.w),h=Math.min(size.h,max.h);fit(id,win,{w,h,x:Math.max(0,(window.innerWidth-w)/2)+offset,y:Math.max(0,(window.innerHeight-h)/2)+offset});}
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
    const focusedTab=active&&item.body.contains(active)?active.dataset.windowTab:undefined;
    const scroll=item.body.scrollTop,content=item.body.querySelector(".rb-tab-content");
    if(content&&item.tab!==undefined)item.scrolls.set(item.tab,content.scrollTop);
    item.body.innerHTML=html;item.html=html;item.pending=null;
    activateTab(id,item,item.tab,false);
    if(focusedTab!==undefined)item.body.querySelector('[data-window-tab="'+focusedTab+'"]')?.focus({preventScroll:true});
    item.body.scrollTop=scroll;
    document.dispatchEvent(new Event("rb-window-content"));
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
    const item={win,title,body,html:body.innerHTML,pending:null,scrolls:new Map()};windows.set(id,item);
    activateTab(id,item,lastTabs.get(id),false);syncButtons();
    document.dispatchEvent(new Event("rb-window-content"));
    body.addEventListener("click",e=>{const button=e.target.closest("[data-window-tab]");if(button){activateTab(id,item,button.dataset.windowTab);return;}});
    raise(win);const saved=window.RadioUISettings.windowRect(id);if(saved)fit(id,win,saved);else defaultPosition(id,win,(windows.size-1)*24);
    close.addEventListener("click",()=>closeWindow(id));
    win.addEventListener("pointerdown",()=>raise(win));
    win.addEventListener("focusin",()=>raise(win));
    body.addEventListener("focusout",()=>queueMicrotask(()=>{
      if(item.pending&&(!body.contains(document.activeElement)||!document.activeElement?.matches("input,textarea,select")))refresh(id,item.pending);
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
      const max=maxSize(id),maxW=Math.min(max.w,Math.max(1,window.innerWidth-r.left)),maxH=Math.min(max.h,Math.max(1,window.innerHeight-r.top));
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
  function toggle(id,section){if(windows.has(id))closeWindow(id);else open(id,section);}
  function refreshAll(sections){for(const id of windows.keys())refresh(id,sections[id]);syncButtons();}
  window.addEventListener("resize",()=>{for(const [id,{win}] of windows){const r=win.getBoundingClientRect();fit(id,win,{x:r.left,y:r.top,w:r.width,h:r.height});}});
  document.addEventListener("rb-layout-reset",()=>{let i=0;for(const [id,{win}] of windows)defaultPosition(id,win,(i++)*24);});
  window.RadioWindows={open,toggle,close:closeWindow,refreshAll,host,standardSize};
})();
