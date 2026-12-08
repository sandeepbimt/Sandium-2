'use strict';
const { performance } = require('node:perf_hooks');
const uri = Object.freeze({
 html: '/timeline', css: '/timeline-style.css', hero: '/timeline-hero.svg',
 control: '/timeline-control.js', ad: '/timeline.ads.controller.js', report: '/timeline-report',
});
const tag = id => '?id='+id;
const keys = ['html','css','hero','control','ad','report'];
const finite = x => typeof x==='number' && Number.isFinite(x) && x>=0 && x<60000;
const pageMetrics = [
 'head','body','domInteractive','domContentLoaded','load','request','response','responseEnd',
 'workerStart','dnsStart','dnsEnd','connectStart','connectEnd','tlsStart','fp','fcp','lcp',
 'clsNoInputTotal','longTaskCount','longTaskWorst','rafGapWorst','rafSamples','dpr','frameWidth',
 'actualControl','actualAd','controlAt','adAt','emittedAt',
];
const css = 'body{margin:24px;line-height:1.55;font:18px system-ui,sans-serif;background:#f3f5fb;color:#172331}main{max-width:680px;margin:auto}img{display:block;width:100%;height:auto}';
const hero = '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="320" viewBox="0 0 640 320"><rect width="640" height="320" fill="#a8c7fa"/><circle cx="330" cy="145" r="69" fill="#233b68"/></svg>';
function scriptBody(marker, token, observeMs) {
 return `(()=> {
 const out={head:performance.now(),actualControl:0,actualAd:0}; window.qqLoadTimeline=out;
 const allowed={${Object.entries(uri).map(([k,p])=>JSON.stringify(p)+':'+JSON.stringify(k)).join(',')}};
 const periods={clsNoInputTotal:0,longTaskCount:0,longTaskWorst:0,rafGapWorst:0,rafSamples:0};
 const read={}; const supports={}; const watchers=[];
 const add=(name, fn)=>{supports[name]=false; try{
    if(!(PerformanceObserver.supportedEntryTypes||[]).includes(name))return;
    const observer=new PerformanceObserver(l=>fn(l.getEntries()));observer.observe({type:name,buffered:true});
    supports[name]=true;watchers.push([observer,fn]);
 }catch{}};
 add('largest-contentful-paint', list=>{for(const e of list)read.lcp=e.startTime;});
 add('layout-shift', list=>{for(const e of list)if(!e.hadRecentInput)periods.clsNoInputTotal+=e.value;});
 add('longtask', list=>{for(const e of list){periods.longTaskCount++;periods.longTaskWorst=Math.max(periods.longTaskWorst,e.duration);}});
 let last;let observe=true;const frame=t=>{if(!observe)return;if(Number.isFinite(last))periods.rafGapWorst=Math.max(periods.rafGapWorst,t-last);periods.rafSamples++;last=t;requestAnimationFrame(frame);};requestAnimationFrame(frame);
 const scalar=(name,e,k)=>{if(Number.isFinite(e[k]))out[name]=e[k];};
 function finish(){
    observe=false;while(watchers.length){const [w,f]=watchers.pop();f(w.takeRecords());w.disconnect();}
    const nav=performance.getEntriesByType('navigation')[0];if(!nav)return;
    for(const [k,v] of Object.entries({domInteractive:'domInteractive',domContentLoaded:'domContentLoadedEventEnd',load:'loadEventEnd',request:'requestStart',response:'responseStart',responseEnd:'responseEnd',workerStart:'workerStart',dnsStart:'domainLookupStart',dnsEnd:'domainLookupEnd',connectStart:'connectStart',connectEnd:'connectEnd',tlsStart:'secureConnectionStart'}))scalar(k,nav,v);
    for(const p of performance.getEntriesByType('paint'))if(p.name==='first-paint')out.fp=p.startTime;else if(p.name==='first-contentful-paint')out.fcp=p.startTime;
    if(supports['largest-contentful-paint']&&read.lcp!==undefined)out.lcp=read.lcp;
    if(supports['layout-shift'])out.clsNoInputTotal=periods.clsNoInputTotal;
    if(supports.longtask){out.longTaskCount=periods.longTaskCount;out.longTaskWorst=periods.longTaskWorst;}
    if(periods.rafSamples>1)out.rafGapWorst=periods.rafGapWorst;
    out.rafSamples=periods.rafSamples;out.dpr=devicePixelRatio;out.frameWidth=innerWidth;out.emittedAt=performance.now();
    const resources=[];
    for(const e of performance.getEntriesByType('resource')){
      const u=new URL(e.name);
      if(u.origin!==location.origin||u.search!==${JSON.stringify(tag(token))}||!allowed[u.pathname]||allowed[u.pathname]==='report')continue;
      resources.push({kind:allowed[u.pathname],first:e.startTime,request:e.requestStart,response:e.responseStart,end:e.responseEnd,transfer:e.transferSize});
    }
    fetch(${JSON.stringify(uri.report+tag(token))},{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({nonce:${JSON.stringify(token)},visible:document.visibilityState==='visible',out,resources}),keepalive:true}).catch(()=>{});
 }
 performance.mark(${JSON.stringify(marker)});
 addEventListener('load',()=>setTimeout(finish,${observeMs}),{once:true});
 })();`;
}
function createCase(token,{includeAd=false,observeMs=900,delayMs=0,clock=()=>performance.now()}={}){
 if(typeof token!=='string'||!/^[a-zA-Z0-9-]{10,64}$/.test(token)||![900,1600].includes(observeMs)||![0,180,450].includes(delayMs))throw Error('Unexpected controlled case configuration');
 const events=[], reports=[];
 const link=k=>uri[k]+tag(token);
 const page='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'+
 '<script>'+scriptBody('QQLoadCycle-'+token,token,observeMs)+'</script><link rel="stylesheet" href="'+link('css')+'"></head><body><main>'+
 '<script>qqLoadTimeline.body=performance.now();</script><h1>Controlled page loading timeline</h1><p>Everything on this page belongs to the Sandium test. It does not load any outside service.</p>'+
 '<img src="'+link('hero')+'" alt="" width="640" height="320">'+
 (includeAd?'<script src="'+link('ad')+'"></script>':'')+
 '<script src="'+link('control')+'"></script></main></body></html>';
 function handle(req,res){
  const parsed=new URL(req.url,'http://127.0.0.1/');
  if(parsed.search!==tag(token))return false;
  const kind=keys.find(k=>uri[k]===parsed.pathname);
  if(!kind||(kind==='report'?req.method!=='POST':req.method!=='GET')||kind==='ad'&&!includeAd)return false;
  const at=clock(); if(events.length<50)events.push({kind,at});
  res.setHeader('Cache-Control','no-store');
  const send=(content,type)=>{const before=clock();res.setHeader('Content-Type',type);res.end(content);if(events.length<50)events.push({kind:kind+'-sent',at:before});};
  if(kind==='html'){if(delayMs)setTimeout(()=>send(page,'text/html; charset=utf-8'),delayMs);else send(page,'text/html; charset=utf-8');}
  else if(kind==='css')send(css,'text/css; charset=utf-8');
  else if(kind==='hero')send(hero,'image/svg+xml');
  else if(kind==='ad'||kind==='control')send(kind==='ad'?'qqLoadTimeline.actualAd=1;qqLoadTimeline.adAt=performance.now();':'qqLoadTimeline.actualControl=1;qqLoadTimeline.controlAt=performance.now();','application/javascript');
  else {
    let length=0,fragments=[];
    req.on('data',x=>{length+=x.length;if(length<=6500)fragments.push(x);else fragments=[];});
    req.on('end',()=>{
      let m;try{if(length<=6500)m=JSON.parse(Buffer.concat(fragments).toString('utf8'));}catch{}
      if(!m||m.nonce!==token||typeof m.visible!=='boolean'||!m.out||!Array.isArray(m.resources))return res.writeHead(400).end();
      const out=Object.fromEntries(pageMetrics.filter(k=>finite(m.out[k])).map(k=>[k,m.out[k]]));
      const resources=m.resources.filter(x=>x&&['css','hero','ad','control'].includes(x.kind)).slice(0,12).map(x=>[x.kind,...['first','request','response','end','transfer'].map(k=>finite(x[k])?x[k]:null)]);
      if(reports.length<5)reports.push({visible:m.visible,out,resources});
      res.writeHead(204).end();
    });
  }
  return true;
 }
 const snapshot=()=>{
  const hits=Object.fromEntries(keys.map(k=>[k,events.filter(e=>e.kind===k).length]));
  const obs=reports[0];const verdict=!obs?'no-report':!obs.visible?'not-visible':hits.html!==1||hits.report!==1?'multiple-documents-or-reports':
    hits.control!==1||obs.out.actualControl!==1?'control-failed':!includeAd?'speed-control':
    hits.ad===0&&obs.out.actualAd===0?'ad-blocked-before-request':hits.ad===1&&obs.out.actualAd===1?'ad-reached-server-and-executed':'mixed';
  return {token,includeAd,delayMs,clockDomains:{browser:'ms relative to navigationStart',server:'ms relative to host fixture clock, not directly comparable to browser or device'},events,hits,reports,verdict};
 };
 return {handle,snapshot};
}
module.exports={createCase,uri};
