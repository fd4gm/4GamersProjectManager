// Keep the document, audio graph and notification service alive across page changes.
let pmNavigation;
async function navigatePM(target, replace=false) {
  closePMMenu();
  const url=new URL(target,location.href);
  pmNavigation?.abort();const controller=new AbortController();pmNavigation=controller;
  const view=document.querySelector('#app-view');view?.setAttribute('aria-busy','true');
  try {
    const response=await fetch(url,{signal:controller.signal,headers:{'X-PM-Navigation':'1'}});
    if(!response.ok)throw new Error('Página indisponível ('+response.status+').');
    const doc=new DOMParser().parseFromString(await response.text(),'text/html');
    const next=doc.querySelector('#app-view');if(!next)throw new Error('Resposta de navegação inválida.');
    if(controller.signal.aborted)return;
    history[replace?'replaceState':'pushState']({},'',url);
    // Let Alpine's mutation observer destroy old components and initialize new ones once.
    view.replaceWith(next);htmx.process(next);enhancePM(next);
    requestAnimationFrame(()=>{
      const anchor=url.hash&&document.getElementById(decodeURIComponent(url.hash.slice(1)));
      if(anchor)anchor.scrollIntoView({behavior:'smooth',block:'start'});else window.scrollTo(0,0);
      const heading=next.querySelector('h1');if(heading){heading.tabIndex=-1;heading.focus({preventScroll:true});}
    });
  } catch(error) {
    if(error.name!=='AbortError')window.dispatchEvent(new CustomEvent('pm-notify',{detail:{text:error.message,type:'error'}}));
  } finally {if(pmNavigation===controller)document.querySelector('#app-view')?.removeAttribute('aria-busy');}
}
document.addEventListener('click',event=>{
  const link=event.target.closest('a[href]');
  if(!link||event.button!==0||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey||link.target||link.hasAttribute('download'))return;
  const url=new URL(link.href,location.href);
  if(url.origin!==location.origin||/^\/(api|assets|static)\//.test(url.pathname))return;
  event.preventDefault();event.stopImmediatePropagation();sfx.clique(somDoElemento(link),link);
  if(url.pathname===location.pathname&&url.search===location.search&&url.hash){history.pushState({},'',url);document.getElementById(decodeURIComponent(url.hash.slice(1)))?.scrollIntoView({behavior:'smooth'});return;}
  navigatePM(url);
},true);
window.addEventListener('popstate',()=>navigatePM(location.href,true));
let lastHover=0;
document.addEventListener('pointerover',event=>{
  const button=event.target.closest('button,a[href],[role="button"],summary');
  if(!button||button.contains(event.relatedTarget)||button.matches(':disabled')||performance.now()-lastHover<90)return;
  lastHover=performance.now();
  // Hover never interrupts a click/result sound already playing.
  if(!sfx.atual)sfx.tocar('remove');
});
function enhancePM(root=document){
  root.querySelectorAll('.manager-rail img').forEach(img=>{img.style.setProperty('--rail-icon',`url("${img.getAttribute('src')}")`);});
  root.querySelectorAll('.sidebar .nav-link').forEach(a=>{if(a.href===location.href){a.classList.add('active');a.setAttribute('aria-current','page');}});
}
document.addEventListener('DOMContentLoaded',()=>enhancePM());

// Animated select surface. Original select retains its name, model and form semantics.
let pmMenu;
function closePMMenu(){if(!pmMenu)return;const menu=pmMenu;pmMenu=null;menu.animate([{opacity:1,transform:'translateY(0)'},{opacity:0,transform:'translateY(-8px)'}],{duration:130,easing:'ease-in'}).finished.then(()=>menu.remove());}
function openPMSelect(select){
  closePMMenu();const menu=document.createElement('div');menu.className='pm-select-menu';menu.setAttribute('role','listbox');menu.setAttribute('aria-label',select.getAttribute('aria-label')||select.closest('label')?.textContent.trim()||'Opções');
  for(const option of select.options){const button=document.createElement('button');button.type='button';button.textContent=option.textContent;button.disabled=option.disabled;button.setAttribute('role','option');button.setAttribute('aria-selected',String(option.selected));button.addEventListener('click',()=>{select.value=option.value;select.dispatchEvent(new Event('change',{bubbles:true}));select.dispatchEvent(new Event('input',{bubbles:true}));closePMMenu();select.focus();});menu.append(button);}
  const rect=select.getBoundingClientRect();Object.assign(menu.style,{left:Math.min(rect.left,innerWidth-250)+'px',top:Math.min(rect.bottom+6,innerHeight-150)+'px',minWidth:Math.min(rect.width,innerWidth-24)+'px',maxHeight:Math.max(120,Math.min(320,innerHeight-rect.bottom-18))+'px'});document.body.append(menu);pmMenu=menu;
  menu.animate([{opacity:0,transform:'translateY(-8px)'},{opacity:1,transform:'translateY(0)'}],{duration:160,easing:'ease-out'});(menu.querySelector('[aria-selected="true"]')||menu.firstElementChild)?.focus();
  menu.addEventListener('keydown',e=>{const buttons=[...menu.querySelectorAll('button:not(:disabled)')];let index=buttons.indexOf(document.activeElement);if(e.key==='Escape'){e.preventDefault();closePMMenu();select.focus();}else if(['ArrowDown','ArrowUp','Home','End'].includes(e.key)){e.preventDefault();index=e.key==='Home'?0:e.key==='End'?buttons.length-1:(index+(e.key==='ArrowDown'?1:-1)+buttons.length)%buttons.length;buttons[index]?.focus();}else if(e.key==='Tab')closePMMenu();});
}
document.addEventListener('pointerdown',e=>{const select=e.target.closest('select:not([multiple]):not([disabled])');if(select){e.preventDefault();openPMSelect(select);}else if(pmMenu&&!pmMenu.contains(e.target))closePMMenu();});
document.addEventListener('pointerdown',e=>{document.querySelectorAll('.multi-filter[open]').forEach(d=>{if(!d.contains(e.target))d.open=false;});});
document.addEventListener('keydown',e=>{if(e.target.matches('select:not([multiple]):not([disabled])')&&['Enter',' ','ArrowDown','ArrowUp'].includes(e.key)){e.preventDefault();openPMSelect(e.target);}});
window.addEventListener('resize',closePMMenu);window.addEventListener('scroll',()=>{if(pmMenu)closePMMenu();},{passive:true});
