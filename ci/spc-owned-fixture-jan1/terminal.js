/* Standalone owned-fixture proof only: confirmed empty dedicated ad reservations. */
function createOwnedTerminalPrototype(doc=document) {
  const selectors='[data-ad-status="unfilled"],ins.adsbygoogle,[id^="div-gpt-ad-"],[id^="gpt-ad-"],[data-ad-slot],.ad-slot,.ad-wrapper';
  const reserved=new Map(), trace=[];
  const blocked='header,nav,footer,form,fieldset,dialog,button,a[href],input,textarea,select,[contenteditable],[role="dialog"],[aria-live],[aria-busy="true"],[tabindex],video,audio,iframe,object,embed,img,svg,canvas';
  const pending='[data-src],[data-lazy-src],[data-loading],[data-placeholder],[data-skeleton],[data-ad-status="filled"],[data-ad-status="loading"],.skeleton,.loading,.placeholder';
  const exactTag=e=>e.matches('div,section,aside,ins');
  const dedicated=e=>e.matches(selectors);
  const g=e=>getComputedStyle(e);
  const r=e=>e.getBoundingClientRect();
  function painted(e){const s=g(e);for(const p of ['::before','::after']) {const q=getComputedStyle(e,p);if(!['none','normal'].includes(q.content)||q.backgroundImage!=='none')return true;}return s.backgroundImage!=='none'||s.boxShadow!=='none';}
  function emptyTree(e, depth=0){if(depth>4||!exactTag(e)||e.shadowRoot||e.matches(blocked+','+pending)||painted(e))return false;
    if([...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim()||n.nodeType===1&&(!exactTag(n)||!emptyTree(n,depth+1))||![1,3,8].includes(n.nodeType)))return false;
    return !e.childElementCount||e.childElementCount===1;
  }
  function qualify(e){if(!e.isConnected||!dedicated(e)||!exactTag(e)||e.closest(blocked)||e.querySelector(blocked+','+pending)||!emptyTree(e))return 'protected-or-not-empty';
    const s=g(e),b=r(e);if(s.display==='none'||s.visibility!=='visible'||!['static','relative'].includes(s.position)||b.width<100||b.height<48||b.height>400)return 'geometry';
    if(doc.readyState!=='complete')return 'pending-document';return 'qualified';}
  function hit(e,b){const left=Math.max(0,b.left),right=Math.min(innerWidth,b.right),top=Math.max(0,b.top),bottom=Math.min(innerHeight,b.bottom);if(right-left<1||bottom-top<1)return false;const q=doc.elementFromPoint((left+right)/2,(top+bottom)/2);return !!q&&e.contains(q);}
  function readingWitness(){const all=doc.querySelectorAll('main p,article p,main h1,article h1,h2,h3,table,button,a[href],input,select,textarea,[role=button]');if(all.length>800)return null;const out=[];for(const e of all){const b=r(e);if(b.width<=0||b.height<=0||b.bottom<=0||b.top>=innerHeight||b.right<=0||b.left>=innerWidth||g(e).visibility!=='visible')continue;if(out.length>=48)return null;out.push({e,x:b.x,y:b.y,width:b.width,height:b.height,hit:hit(e,b)});}return out;}
  function stable(before){return before.every(w=>{if(!w.e.isConnected)return false;const b=r(w.e);return ['x','y','width','height'].every(k=>Math.abs(b[k]-w[k])<=1)&&hit(w.e,b)===w.hit;});}
  function revert(e,old){if(old.display)e.style.setProperty('display',old.display,old.priority);else e.style.removeProperty('display');if(!old.hadStyle&&!e.getAttribute('style'))e.removeAttribute('style');}
  function restore(e){const old=reserved.get(e);if(!old)return;reserved.delete(e);old.observer.disconnect();if(e.style.getPropertyValue('display')==='none'&&e.style.getPropertyPriority('display')==='important') {
      if(old.display)e.style.setProperty('display',old.display,old.priority);else e.style.removeProperty('display');if(!old.hadStyle&&!e.getAttribute('style'))e.removeAttribute('style');}trace.push({phase:'restore',reason:'mutation-or-disable'});}
  function apply(e){if(qualify(e)!=='qualified')return false;
    const before=readingWitness(),box=r(e),old={display:e.style.getPropertyValue('display'),priority:e.style.getPropertyPriority('display'),hadStyle:e.hasAttribute('style'),observer:null};
    if(!before||!before.length){trace.push({phase:'qualify',reason:'reading-witness-budget-or-none'});return false;}
    // This prototype runs after load. Never collapse an in-viewport owner
    // ahead of visible genuine reading/control content. A future prepaint
    // lane requires independent renderer phase evidence, not a timing guess.
    if(box.top<innerHeight&&box.bottom>0&&before.some(w=>!e.contains(w.e)&&(e.compareDocumentPosition(w.e)&Node.DOCUMENT_POSITION_FOLLOWING))){trace.push({phase:'qualify',reason:'visible-anchor-veto',heightBefore:box.height});return false;}
    e.style.setProperty('display','none','important');
    if(r(e).height!==0||!stable(before)){revert(e,old);trace.push({phase:'commit',reason:'geometry-or-hit-veto',heightBefore:box.height});return false;}
    old.observer=new MutationObserver(()=>restore(e));old.observer.observe(e,{subtree:true,childList:true,characterData:true,attributes:true});reserved.set(e,old);
    trace.push({phase:'commit',reason:'confirmed-empty',heightBefore:box.height,heightAfter:r(e).height,visibleReading:before.map(w=>({topBefore:w.y,topAfter:r(w.e).top,hitBefore:w.hit,hitAfter:hit(w.e,r(w.e))}))});return true;
  }
  async function scan({delay=250}={}){const first=[...doc.querySelectorAll(selectors)].slice(0,64).filter(e=>qualify(e)==='qualified').map(e=>({e,h:r(e).height,w:r(e).width}));await new Promise(resolve=>setTimeout(resolve,delay));let committed=0;for(const {e,h,w} of first){if(qualify(e)==='qualified'&&Math.abs(r(e).height-h)<1&&Math.abs(r(e).width-w)<1){if(apply(e))committed++;}}return {discovered:first.length,committed,trace};}
  return {scan,stop(){for(const e of [...reserved.keys()])restore(e);return trace;},qualify,trace};
}
