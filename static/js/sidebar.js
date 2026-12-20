(function(){
  const root=document.documentElement, sidebar=document.getElementById("gr-sidebar"), toggle=sidebar?.querySelector(".sidebar-toggle"), mobileToggle=document.querySelector(".mobile-menu"), backdrop=document.querySelector(".drawer-backdrop");
  if(!sidebar)return;
  const tooltip=document.createElement("div");
  tooltip.className="sidebar-tooltip";
  tooltip.setAttribute("role","tooltip");
  document.body.append(tooltip);
  let tooltipTarget=null;
  function hideTooltip(){tooltip.classList.remove("visible");tooltipTarget=null}
  function showTooltip(target){
    if(!sidebar.classList.contains("collapsed")||window.matchMedia("(max-width:991px)").matches)return hideTooltip();
    const text=target.dataset.tip;
    if(!text)return hideTooltip();
    tooltipTarget=target;
    tooltip.textContent=text;
    const rect=target.getBoundingClientRect();
    tooltip.style.left=Math.min(rect.right+12,window.innerWidth-tooltip.offsetWidth-12)+"px";
    tooltip.style.top=Math.max(8,Math.min(rect.top+(rect.height-tooltip.offsetHeight)/2,window.innerHeight-tooltip.offsetHeight-8))+"px";
    tooltip.classList.add("visible");
  }
  sidebar.addEventListener("pointerover",event=>{
    const target=event.target.closest("[data-tip]");
    if(target&&sidebar.contains(target))showTooltip(target);
  });
  sidebar.addEventListener("pointerout",event=>{
    if(tooltipTarget&&event.target.closest("[data-tip]")===tooltipTarget&&!tooltipTarget.contains(event.relatedTarget))hideTooltip();
  });
  sidebar.addEventListener("focusin",event=>{
    const target=event.target.closest("[data-tip]");
    if(target)showTooltip(target);
  });
  sidebar.addEventListener("focusout",event=>{
    if(event.target.closest("[data-tip]"))hideTooltip();
  });
  window.addEventListener("resize",hideTooltip);
  let large=window.matchMedia("(min-width:1200px)").matches, saved=localStorage.getItem("gr-sidebar");
  function setCollapsed(collapsed){sidebar.classList.toggle("collapsed",collapsed);const style=getComputedStyle(root);root.style.setProperty("--sidebar-w",collapsed?style.getPropertyValue("--sidebar-collapsed-width").trim()||"72px":style.getPropertyValue("--sidebar-width").trim()||"270px");toggle?.setAttribute("aria-expanded",String(!collapsed));toggle?.setAttribute("aria-label",collapsed?"Expand sidebar":"Collapse sidebar");localStorage.setItem("gr-sidebar",collapsed?"collapsed":"expanded");hideTooltip()}
  if(saved){setCollapsed(saved==="collapsed")}else{setCollapsed(!large)}
  toggle?.addEventListener("click",()=>setCollapsed(!sidebar.classList.contains("collapsed")));
  const initialTheme=localStorage.getItem("gr-theme")||(window.matchMedia("(prefers-color-scheme:light)").matches?"light":"dark");root.dataset.theme=initialTheme;
  document.querySelector(".theme-row")?.addEventListener("click",()=>{const theme=root.dataset.theme==="dark"?"light":"dark";root.dataset.theme=theme;localStorage.setItem("gr-theme",theme)});
  sidebar.querySelectorAll(".shop-toggle").forEach(button=>button.addEventListener("click",function(){const open=this.getAttribute("aria-expanded")!=="true";this.setAttribute("aria-expanded",String(open));this.setAttribute("aria-label",open?this.dataset.labelClose:this.dataset.labelOpen);this.setAttribute("title",open?this.dataset.labelClose:this.dataset.labelOpen);this.closest(".shop-nav-entry")?.nextElementSibling?.classList.toggle("open",open)}));
  document.querySelector(".account-menu-toggle")?.addEventListener("click",function(){const open=this.getAttribute("aria-expanded")!=="true";this.setAttribute("aria-expanded",String(open));sidebar.querySelector(".account-popup")?.classList.toggle("open",open)});
  function openMobile(open){sidebar.classList.toggle("mobile-open",open);backdrop.hidden=!open;mobileToggle?.setAttribute("aria-expanded",String(open));if(open){sidebar.querySelector("a,button")?.focus()}else{mobileToggle?.focus()}}
  mobileToggle?.addEventListener("click",()=>openMobile(!sidebar.classList.contains("mobile-open")));
  backdrop?.addEventListener("click",()=>openMobile(false));
  document.addEventListener("keydown",(event)=>{
    if(event.key==="Escape"&&sidebar.classList.contains("mobile-open"))openMobile(false);
    if((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==="k"){event.preventDefault();sidebar.querySelector(".sidebar-search input")?.focus()}
    if(event.key==="Tab"&&sidebar.classList.contains("mobile-open")){
      const focusable=[...sidebar.querySelectorAll("a,button,input")].filter(el=>el.offsetParent!==null);
      if(!focusable.length)return;
      if(event.shiftKey&&document.activeElement===focusable[0]){event.preventDefault();focusable.at(-1).focus()}
      else if(!event.shiftKey&&document.activeElement===focusable.at(-1)){event.preventDefault();focusable[0].focus()}
    }
  });
})();
