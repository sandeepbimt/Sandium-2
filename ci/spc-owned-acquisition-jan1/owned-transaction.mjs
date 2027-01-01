/* Owned document geometry proof. No network, navigation, click, or element removal.
 * A qualified optional campaign must still independently pass exact-content and
 * whole-page reading/control geometry gates. No integration in Sandium yet. */
import {discoverOwners} from './discovery.mjs';
const visible=e=>{let r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.visibility==='visible'&&s.display!=='none'&&!e.closest('[hidden],[inert],[aria-hidden="true"]');};
const box=e=>e.getBoundingClientRect();
const text=e=>(e.textContent||'').normalize('NFC').toLowerCase().replace(/\s+/g,' ').trim();
// Deliberately complete short-copy matches rather than any keyword in a
// reading paragraph; no membership/payment/login or access language allowed.
const exactCopy={
  'app-install':/^(?:get|download|install) (?:our |the )?(?:[\p{L}\p{N}]+ ){0,3}apps?[.!]?$/u,
  'app-watch':/^watch (?:in|on) (?:our |the )?app[.!]?$/u,
  'app-read':/^(?:read|open) (?:in|on) (?:our |the )?apps?[.!]?$/u,
  'publisher-channel':/^(?:follow|join) (?:us |our )?(?:on )?whatsapp channel[.!]?$/,
  'publisher-source':/^(?:(?:add us|follow us) on google news|(?:add us as (?:a |your )?)?(?:preferred|favorite) source)[.!]?$/,
  'newsletter':/^(?:subscribe|sign up) (?:to|for) (?:our |the )?newsletter[.!]?$/
};
function point(e,r){const x=(Math.max(0,r.left)+Math.min(innerWidth,r.right))/2,y=(Math.max(0,r.top)+Math.min(innerHeight,r.bottom))/2;const q=e.ownerDocument.elementFromPoint(x,y);return !!q&&e.contains(q);}
function inView(r){return r.bottom>0&&r.top<innerHeight&&r.right>0&&r.left<innerWidth;}
function same(a,b){return ['x','y','width','height'].every(k=>Math.abs(a[k]-b[k])<=1);}
export function createOwnedAcquisitionTransaction(doc=document){
  const applied=new Map(),trace=[],touched=new WeakSet();
  let stopped=false;
  const fail=(reason)=>{trace.push(reason);return false;};
  const protectedSelector='form,input,button,textarea,select,dialog,[role="dialog"],[role="alertdialog"],[contenteditable],video,audio,iframe,object,embed,[aria-live],[aria-controls],[aria-expanded],[aria-current],[tabindex]';
  const access=/(?:login|sign in|checkout|paywall|access gate|consent|verification|unlock|payment required|continue reading|subscribers only|members only)/i;
  function contextSafe(){
    const root=doc.documentElement,body=doc.body;
    if(stopped||!root||!body||doc.hidden||doc.fullscreenElement)return false;
    for(const e of [root,body]){const s=getComputedStyle(e);if(e.inert||s.overflowY==='hidden'||s.overflowY==='clip'||s.filter!=='none'||access.test([e.id,e.className].join(' ')))return false;}
    return !Array.from(doc.querySelectorAll('dialog[open],[aria-modal="true"],[role="alertdialog"],[data-paywall],.paywall,.access-gate')).some(visible);
  }
  function restore(e){
    const saved=applied.get(e);if(!saved)return;applied.delete(e);saved.observer?.disconnect();
    if(e.style.getPropertyValue('display')==='none'&&e.style.getPropertyPriority('display')==='important'){
      if(saved.value)e.style.setProperty('display',saved.value,saved.priority);else e.style.removeProperty('display');
      if(!saved.hadStyle&&!e.getAttribute('style'))e.removeAttribute('style');
    }
  }
  function witness(owner){
    const all=doc.querySelectorAll('h1,h2,h3,p,li,table,button,a[href],input,select,textarea,[role="button"]');
    if(all.length>800)return null;const out=[];
    for(const e of all){if(e.contains(owner)||owner.contains(e)||!visible(e))continue;const r=box(e);if(!inView(r))continue;if(out.length>=48)return null;out.push({e,r,hit:point(e,r)});}
    return out;
  }
  function valid(owner,meta){
    if(!contextSafe()||!owner.isConnected||!visible(owner)||!meta||applied.has(owner)||touched.has(owner)||owner.contains(doc.activeElement)||owner.shadowRoot||owner.matches(protectedSelector)||owner.closest('header,nav,footer,[role="banner"],[role="navigation"],'+protectedSelector)||owner.querySelector(protectedSelector))return false;
    const phrase=text(owner);return phrase.length<=96&&!access.test(phrase)&&exactCopy[meta.purpose]?.test(phrase);
  }
  function apply(owner,meta){
    if(!valid(owner,meta))return fail('owner-recheck-veto');
    const before=witness(owner),r=box(owner),fixed=['fixed','sticky'].includes(getComputedStyle(owner).position);
    if(!before||!before.length)return fail('witness-budget-or-none');
    // Never disturb visible in-flow reading. A fixed owner can only uncover
    // genuine reading and never remove/access a functional control.
    if(!fixed&&inView(r)&&before.some(w=>owner.compareDocumentPosition(w.e)&Node.DOCUMENT_POSITION_FOLLOWING))return fail('visible-reading-veto');
    const saved={value:owner.style.getPropertyValue('display'),priority:owner.style.getPropertyPriority('display'),hadStyle:owner.hasAttribute('style')};
    applied.set(owner,saved);owner.style.setProperty('display','none','important');
    let gained=false;const stable=before.every(w=>{
      const rr=box(w.e),h=point(w.e,rr);if(!w.e.isConnected||!same(w.r,rr)||w.hit&&!h)return false;
      if(!w.hit&&h&&w.e.matches('p,h1,h2,h3,li,table'))gained=true;return fixed||h===w.hit;
    });
    if(box(owner).height!==0||!stable||fixed&&!gained){restore(owner);return fail('geometry-or-hit-veto');}
    saved.observer=new MutationObserver(()=>restore(owner));saved.observer.observe(owner,{subtree:true,childList:true,characterData:true,attributes:true});
    trace.push('committed-optional-owner');return true;
  }
  function interaction(ev){if(!ev.isTrusted)return;for(let e=ev.target;e instanceof Element;e=e.parentElement){touched.add(e);if(applied.has(e))restore(e);}}
  for(const n of ['pointerdown','focusin'])doc.addEventListener(n,interaction,true);
  const guard=new MutationObserver(()=>{if(!contextSafe())for(const e of applied.keys())restore(e);});
  for(const e of [doc.documentElement,doc.body])if(e)guard.observe(e,{attributes:true,attributeFilter:['class','style','inert','aria-hidden']});
  // An in-flow collapse can legitimately move another below-viewport owner.
  // Never bypass its stability check: requalify only the original eligible
  // nodes, each against a new independent 250ms pair and exact link identity.
  function ownerIdentity(owner,meta){
    const links=owner.matches('a[href]')?[owner]:Array.from(owner.querySelectorAll('a[href]'));
    if(!meta||!Array.isArray(meta.actions)||links.length!==meta.actions.length||!links.length||links.length>4)return null;
    const actions=[];
    for(let i=0;i<links.length;i++){const a=meta.actions[i],node=links[i];if(!a.identityConfirmed||a.purpose!==meta.purpose||!a.destination||!node.href)return null;actions.push({node,href:node.href,purpose:a.purpose,destination:a.destination});}
    return {purpose:meta.purpose,actions};
  }
  function sameIdentity(a,b){return !!a&&!!b&&a.purpose===b.purpose&&a.actions.length===b.actions.length&&a.actions.every((v,i)=>{const w=b.actions[i];return v.node===w.node&&v.href===w.href&&v.purpose===w.purpose&&v.destination===w.destination;});}
  function eligibleSnapshot(){
    const candidates=new Map();discoverOwners(doc,{onEligible:(e,m)=>{const id=ownerIdentity(e,m);if(id)candidates.set(e,{m,id,r:box(e)});}});return candidates;
  }
  async function scan(){
    if(!contextSafe())return {committed:0,attempts:0,trace:trace.slice()};
    const start=performance.now(),initial=eligibleSnapshot();let committed=0,attempts=0,priorInFlowCommit=false;
    for(const [e,original] of initial){
      if(committed>=8||attempts>=8||performance.now()-start+250>2000){trace.push('requalification-budget-stop');break;}
      ++attempts;
      if(!contextSafe()||!e.isConnected||applied.has(e)||touched.has(e)){trace.push('initial-owner-no-longer-applicable');continue;}
      // Every remaining initially eligible owner gets a fresh first snapshot;
      // no previously unqualified or newly discovered owner can enter this scan.
      const fresh=eligibleSnapshot().get(e);
      if(!fresh||!sameIdentity(original.id,fresh.id)){trace.push('fresh-owner-identity-or-eligibility-veto');continue;}
      if(!same(original.r,fresh.r)){
        if(!priorInFlowCommit){trace.push('stale-initial-geometry-veto');continue;}
        trace.push('stale-geometry-fresh-requalification');
      }
      if(performance.now()-start+250>2000){trace.push('requalification-budget-stop');break;}
      await new Promise(r=>setTimeout(r,250));
      if(!contextSafe()||performance.now()-start>2000){trace.push('requalification-context-or-budget-stop');break;}
      const second=eligibleSnapshot().get(e);
      if(!second||!sameIdentity(original.id,second.id)||!sameIdentity(fresh.id,second.id)){trace.push('fresh-pair-identity-or-eligibility-veto');continue;}
      if(!same(fresh.r,second.r)||!same(second.r,box(e))){trace.push('fresh-pair-geometry-veto');continue;}
      if(performance.now()-start>2000){trace.push('requalification-budget-stop');break;}
      const inFlow=!['fixed','sticky'].includes(getComputedStyle(e).position);
      if(apply(e,second.m)){committed++;if(inFlow)priorInFlowCommit=true;}
    }
    return {committed,attempts,trace:trace.slice()};
  }
  return {scan,stop(){stopped=true;guard.disconnect();for(const n of ['pointerdown','focusin'])doc.removeEventListener(n,interaction,true);for(const e of applied.keys())restore(e);return trace.slice();}};
}
