/* Stage-only ownership classifier. It never changes a document. */
export const Reason=Object.freeze({ALLOW:'eligible-owner',NO_RENDER:'no-rendered-owner',NO_PURPOSE:'no-independent-purpose',UNTRUSTED:'insufficient-destination-proof',MIXED:'mixed-purpose-owner',PROTECTED:'protected-context-or-control',PRIMARY:'primary-or-ambiguous-header-action',PENDING:'pending-owner',TOUCHED:'active-user-interaction',POSITION:'needs-geometry-witness'});
const actions=new Set(['app-install','app-read','app-watch','publisher-channel','publisher-source','newsletter','membership-offer']);
const destByPurpose=Object.freeze({'app-install':['official-store','verified-app-distribution'],'app-read':['official-store','verified-app-distribution'],'app-watch':['official-store','verified-app-distribution'],'publisher-channel':['verified-publisher-channel'],'publisher-source':['verified-publisher-source'],'newsletter':['explicit-newsletter-route'],'membership-offer':['explicit-publisher-marketing-route']});
export function qualifyOwner(x){
  const fail=reason=>({eligible:false,reason});
  if(!x||!x.visible||!x.ownerRendered||!x.ownerRect||x.ownerRect.width<1||x.ownerRect.height<1)return fail(Reason.NO_RENDER);
  if(x.activeUserInteraction||x.ownerTouched||x.focusWithin)return fail(Reason.TOUCHED);
  if(x.primaryService||x.actualAccessContext||x.hasRealForm||x.hasActualMedia||x.hasGenuineControl||x.hasGenuineReadingChild)return fail(Reason.PROTECTED);
  if(x.pendingResource||x.ownerUnsettled)return fail(Reason.PENDING);
  if(!x.independentOptionalOwner||!x.explicitOptionalCopy||!actions.has(x.purpose))return fail(Reason.NO_PURPOSE);
  if(x.headerOrNav&&(!x.explicitSeparateCampaign||!x.independentUtilityControls||!x.genuinePublicContent))return fail(Reason.PRIMARY);
  if(!Array.isArray(x.actions)||x.actions.length<1||x.actions.length>4||x.actions.some(a=>a.purpose!==x.purpose))return fail(Reason.MIXED);
  if(x.actions.some(a=>!destByPurpose[x.purpose].includes(a.destination)||!a.identityConfirmed))return fail(Reason.UNTRUSTED);
  if(x.position==='fixed'||x.position==='sticky'){
    if(!x.actualReadingObstruction||!x.hitRestorationCanBeMeasured)return fail(Reason.POSITION);
  }else if(!x.genuinePublicContent||!x.readingAnchorCanBeMeasured||!x.completeOwnerFlow){return fail(Reason.POSITION);}
  return {eligible:true,reason:Reason.ALLOW,action:'review-reversible-complete-owner-collapse',purpose:x.purpose};
}
