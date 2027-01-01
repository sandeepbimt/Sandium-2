import {strict as a} from 'node:assert';import {qualifyOwner,Reason} from './qualification.mjs';
// Abstract decision contract, inspired by recorded real structural witnesses. NOT DOM evidence or actual coverage.
const core={visible:true,ownerRendered:true,ownerRect:{width:330,height:48},independentOptionalOwner:true,explicitOptionalCopy:true,purpose:'publisher-channel',actions:[{purpose:'publisher-channel',destination:'verified-publisher-channel',identityConfirmed:true}],genuinePublicContent:true,readingAnchorCanBeMeasured:true,completeOwnerFlow:true,position:'static'};
const cases=[
 ['one optional channel row',{},true,Reason.ALLOW],
 ['actual unrelated adjacent utility child',{hasGenuineControl:true},false,Reason.PROTECTED],
 ['genuine reading mixed into owner',{hasGenuineReadingChild:true},false,Reason.PROTECTED],
 ['header bare app-like CTA',{headerOrNav:true},false,Reason.PRIMARY],
 ['actual primary product action',{primaryService:true},false,Reason.PROTECTED],
 ['not visible',{visible:false},false,Reason.NO_RENDER],
 ['pending owner',{ownerUnsettled:true},false,Reason.PENDING],
 ['focus inside',{focusWithin:true},false,Reason.TOUCHED],
 ['two different purposes',{actions:[...core.actions,{purpose:'app-install',destination:'official-store',identityConfirmed:true}]},false,Reason.MIXED],
 ['known label unknown destination',{actions:[{purpose:'publisher-channel',destination:'other',identityConfirmed:false}]},false,Reason.UNTRUSTED],
 ['fixed promo over actual text',{position:'fixed',actualReadingObstruction:true,hitRestorationCanBeMeasured:true},true,Reason.ALLOW],
 ['fixed ordinary non-obstructing',{position:'fixed',actualReadingObstruction:false},false,Reason.POSITION],
 ['missing complete owner',{completeOwnerFlow:false},false,Reason.POSITION],
 ['unverified optional owner',{independentOptionalOwner:false},false,Reason.NO_PURPOSE],
 ['standalone app row transparent inline shell',{purpose:'app-install',actions:[{purpose:'app-install',destination:'official-store',identityConfirmed:true}]},true,Reason.ALLOW],
 ['standalone preferred-source paragraph',{purpose:'publisher-source',actions:[{purpose:'publisher-source',destination:'verified-publisher-source',identityConfirmed:true}]},true,Reason.ALLOW],
 ['fixed newsletter with form',{purpose:'newsletter',actions:[{purpose:'newsletter',destination:'explicit-newsletter-route',identityConfirmed:true}],hasRealForm:true},false,Reason.PROTECTED],
 ['separate explicit top campaign',{headerOrNav:true,explicitSeparateCampaign:true,independentUtilityControls:true},true,Reason.ALLOW],
 ['actual media inside owner',{hasActualMedia:true},false,Reason.PROTECTED],
 ['actual gated page',{actualAccessContext:true},false,Reason.PROTECTED],
];
for(const [desc,delta,eligible,reason] of cases){const out=qualifyOwner({...core,...delta});a.equal(out.eligible,eligible,desc);a.equal(out.reason,reason,desc);}
console.log(JSON.stringify({contractCases:cases.length,pass:true,scope:'pure metadata stage only; no DOM or real-page score'}));
