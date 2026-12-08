'use strict';
const assert=require('node:assert/strict');
const http=require('node:http');
const fs=require('node:fs');
const os=require('node:os');
const path=require('node:path');
const cp=require('node:child_process');
const { once }=require('node:events');
const {createCase,uri}=require('./fixture.cjs');
const wait=ms=>new Promise(r=>setTimeout(r,ms));
async function run(){
  assert.throws(()=>createCase('../not-an-id'));
  const speed='qq-load-test-speed', ads='qq-load-test-admitted', blocked='qq-load-test-blocked';
  const q=new Map([[speed,createCase(speed)],[ads,createCase(ads,{includeAd:true,delayMs:180})],
    [blocked,createCase(blocked,{includeAd:true})]]);
  const server=http.createServer((req,res)=>{
   const u=new URL(req.url,'http://127.0.0.1');if(!q.get(u.searchParams.get('id'))?.handle(req,res))res.writeHead(404).end();
  });
  server.listen(0,'127.0.0.1');await once(server,'listening');
  const origin='http://127.0.0.1:'+server.address().port;
  const fake=await fetch(origin+uri.report+'?id='+ads,{method:'POST',body:JSON.stringify({nonce:speed})});
  assert.equal(fake.status,400);
  q.set(ads,createCase(ads,{includeAd:true,delayMs:180}));
  for(const [id,expected] of [[speed,'speed-control'],[ads,'ad-reached-server-and-executed']]){
    const dir=fs.mkdtempSync(path.join(os.tmpdir(),'sandium-full-load-test-'));
    const c=cp.spawn(process.env.SANDIUM_TEST_CHROMIUM || '/usr/bin/chromium',['--headless','--no-sandbox','--disable-gpu','--no-first-run','--disable-background-networking','--disable-component-update','--disable-sync','--disable-extensions','--user-data-dir='+dir,origin+uri.html+'?id='+id],{stdio:'ignore'});
    try{
      const start=Date.now(), curr=q.get(id);
      while(Date.now()-start<9000&&!curr.snapshot().reports.length){if(c.exitCode!==null)throw Error('Local fixture Chromium exited '+c.exitCode);await wait(55);}
      const v=curr.snapshot();assert.equal(v.verdict,expected,JSON.stringify(v));
      const out=v.reports[0].out;
      for(const f of ['head','body','domContentLoaded','load','fcp','lcp','rafGapWorst','controlAt'])assert.ok(out[f]>0,f);
      assert.ok(out.responseEnd>=out.response, 'response ordering');
      assert.ok(out.body>=out.head&&out.load>=out.domContentLoaded,'DOM ordering');
      assert.equal(v.hits.control,1);
      assert.equal(v.hits.hero,1);
      assert.equal(v.hits.css,1);
      if(id===ads){
        assert.ok(v.events.find(e=>e.kind==='html-sent').at-v.events.find(e=>e.kind==='html').at>=150);
        assert.equal(v.hits.ad,1);
        assert.ok(out.adAt>0);
      }
      console.log(JSON.stringify({verdict:v.verdict,fcp:out.fcp,lcp:out.lcp,hits:v.hits,phaseCount:Object.keys(out).length}));
    } finally {
      if(c.exitCode===null){c.kill();await Promise.race([once(c,'exit'),wait(4000)]);}
      if(dir.startsWith(path.join(os.tmpdir(),'sandium-full-load-test-')))fs.rmSync(dir,{recursive:true,force:true});
    }
  }
  await fetch(origin+uri.html+'?id='+blocked);
  await fetch(origin+uri.control+'?id='+blocked);
  const post=(obj)=>fetch(origin+uri.report+'?id='+blocked,{method:'POST',body:JSON.stringify(obj)});
  const response=await post({nonce:blocked,visible:true,out:{actualControl:1,actualAd:0,fcp:40,private:'discard'},resources:[{kind:'unsupported',name:'discard'}]});
  assert.equal(response.status,204);
  assert.equal(q.get(blocked).snapshot().verdict,'ad-blocked-before-request');
  assert.equal(q.get(blocked).snapshot().reports[0].out.private,undefined);
  assert.equal(q.get(blocked).snapshot().reports[0].resources.length,0);
  await fetch(origin+uri.html+'?id='+blocked);
  assert.equal(q.get(blocked).snapshot().verdict,'multiple-documents-or-reports');
  server.close();
}
run().then(()=>console.log('PASS fixture tested on isolated Chromium and simulated block/reload verdicts')).catch(e=>{console.error(e);process.exit(1);});
