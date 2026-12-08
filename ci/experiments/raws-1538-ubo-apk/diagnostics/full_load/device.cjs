'use strict';
const fs=require('node:fs'), path=require('node:path'), http=require('node:http');
const crypto=require('node:crypto'), cp=require('node:child_process'), {once}=require('node:events');
const {createCase,uri}=require('./fixture.cjs');
const {config}=require('./perfetto-config.cjs');
const args=process.argv.slice(2);
const [adb,serial,outPath,buildSha,mode,protection='no']=args;
const P={sandium:'io.github.sandeepbimt.raws',brave:'com.brave.browser'};
const port=18984;
if(!adb||!serial||!/^[A-Za-z0-9_-]{6,50}$/.test(serial)||!outPath||!(/^[a-f0-9]{64}$/.test(buildSha))||!['capture','control'].includes(mode)||!['no','ad'].includes(protection))
 throw Error('Usage: node device.cjs adb serial existing-output-directory signed-sandium-sha capture|control [no|ad]');
const root=fs.realpathSync(outPath);
if(!fs.statSync(root).isDirectory())throw Error('Output directory is required');
const token='QQFull-'+crypto.randomBytes(6).toString('hex');
const reportFile=path.join(root,token+'.ndjson');
const cases=new Map();
const ownTabs=new Map();
const nap=t=>new Promise(r=>setTimeout(r,t));
const record=o=>{const line=JSON.stringify(o)+'\n';fs.appendFileSync(reportFile,line,{encoding:'utf-8',mode:0o600});process.stdout.write(line);};
function call(a,{input,timeout=16000,includeError=false}={}){
 return new Promise((ok,no)=>{
 const c=cp.spawn(adb,['-s',serial,...a],{stdio:['pipe','pipe','pipe'],windowsHide:true});
 const timer=setTimeout(()=>{c.kill();no(Error('ADB timeout: '+a[0]));},timeout);
 let output=[], len=0;
 c.on('error',e=>{clearTimeout(timer);no(e);});
 c.stdout.on('data',b=>{len+=b.length;if(len<8e6)output.push(b);});
 c.stderr.on('data',b=>{if(includeError){len+=b.length;if(len<8e6)output.push(b);}});
 c.stdin.on('error',()=>{});
 c.stdin.end(input);
 c.on('close',code=>{clearTimeout(timer);if(code===0&&len<8e6)ok(Buffer.concat(output).toString('utf8').trim());else no(Error('ADB failed: '+a[0]+'/'+code));});
 });
}
const cmd=(...x)=>call(x);
async function checked(){
 if(await cmd('get-state')!=='device')throw Error('ADB device unavailable');
 const s=await cmd('shell','dumpsys','window','policy');
 if(!s.includes('showing=false')||s.includes('showing=true'))throw Error('Oppo locked; no action taken');
}
async function getPid(pkg){return cmd('shell','pidof',pkg).catch(()=> '');}
async function verify(){
 await checked();
 const raw=await cmd('shell','pm','path','--user','0',P.sandium);
 if(!/^package:\/data\/app\/[\w~.+/=-]+\/base\.apk$/.test(raw))throw Error('Ambiguous Sandium base APK path');
 if(!(await cmd('shell','sha256sum',raw.slice(8))).startsWith(buildSha+' '))throw Error('Installed Sandium does not match reviewed APK');
 if(!/^package:\/data\/app\//.test(await cmd('shell','pm','path','--user','0',P.brave)))throw Error('Brave comparator unavailable');
}
const server=http.createServer((q,r)=>{
 const u=new URL(q.url,'http://127.0.0.1');
 if(!cases.get(u.searchParams.get('id'))?.handle(q,r))r.writeHead(404).end();
});
async function saveTrace(trace) {
 const bytes=Number(await cmd('shell','stat','-c','%s',trace.device));
 if(!Number.isSafeInteger(bytes)||bytes<1||bytes>45*1024*1024)throw Error('Missing or unexpected Android trace size');
 await call(['pull',trace.device,trace.host],{timeout:35000});
 if(fs.statSync(trace.host).size!==bytes)throw Error('Truncated trace transfer');
 return {name:path.basename(trace.host),bytes,sha256:crypto.createHash('sha256').update(fs.readFileSync(trace.host)).digest('hex')};
}
async function leg(browser,kind,i){
 await checked();
 const pkg=P[browser], cold=kind==='cold', nonce=token+'-'+browser+'-'+i+'-'+kind;
 const loc='http://127.0.0.1:'+port+uri.html+'?id='+nonce;
 const c=createCase(nonce,{includeAd:protection==='ad',observeMs:1600});
 cases.set(nonce,c); ownTabs.set(loc,pkg);
 if(cold){
  await cmd('shell','am','force-stop','--user','0',pkg);await nap(300);
  if(await getPid(pkg))throw Error('Browser did not cold stop');
 }else{
  const prior=await getPid(pkg);if(!/^\d+$/.test(prior))throw Error('Warm browser PID unavailable');
  await cmd('shell','input','keyevent','KEYCODE_HOME');await nap(230);
  if(await getPid(pkg)!==prior)throw Error('Warm process lost before launch');
 }
 const pidBefore=await getPid(pkg);
 const trace={host:path.join(root,nonce+'.pftrace'),device:'/data/misc/perfetto-traces/'+nonce+'.pftrace'};
 let traceStart, traceResult, failure;
 try {
  if(mode==='capture'){
   if(fs.existsSync(trace.host))throw Error('Exact capture already exists');
   await call(['shell','-T','perfetto','--background-wait','--txt','-c','-','-o',trace.device],{input:config(pkg),timeout:14500});
   traceStart=Date.now();await nap(170);
  }
  await checked();
  await cmd('shell','log','-t','SandiumFullLoad',nonce+'-launch');
  const android=await cmd('shell','am','start','-W','--user','0','-a','android.intent.action.VIEW','-d',loc,'-p',pkg);
  if(!android.includes('Status: ok'))throw Error('Android did not confirm launch');
  const deadline=Date.now()+7200;
  while(Date.now()<deadline&&!c.snapshot().reports.length)await nap(55);
  const after=await getPid(pkg);
  if(!/^\d+$/.test(after)||(!cold&&after!==pidBefore))throw Error('Android process does not match cold/warm condition');
  const shot=c.snapshot();
  record({kind:'page-report',browser,launch:kind,pid:Number(after),traceMode:mode,
    activityTimeMs:Number(android.match(/TotalTime:\s*(\d+)/)?.[1])||null,...shot});
 }catch(e){failure=e;record({kind:'incomplete',nonce,message:e.message});}
 if(traceStart){
  try{
   await nap(Math.max(0,8700-(Date.now()-traceStart)));
   traceResult=await saveTrace(trace);record({kind:'trace',nonce,...traceResult});
  }finally{if(traceResult)await cmd('shell','rm','-f',trace.device).catch(()=>{});}
 }
 if(failure)throw failure;
}
async function cleanup(pkg){
 await checked();
 await cmd('shell','am','start','-W','--user','0','-a','android.intent.action.MAIN','-c','android.intent.category.LAUNCHER','-p',pkg);
 const pid=await getPid(pkg);
 if(!/^\d+$/.test(pid))throw Error('Cleanup browser PID unavailable');
 const socket=pkg===P.brave?'chrome_devtools_remote_'+pid:'chrome_devtools_remote';
 const p=await cmd('forward','tcp:0','localabstract:'+socket);
 if(!/^\d{4,5}$/.test(p))throw Error('No exact debug endpoint for cleanup');
 try{
  const page='http://127.0.0.1:'+p+'/json/';
  const browserTargets=async()=> (await fetch(page+'list',{signal:AbortSignal.timeout(3800)}).then(x=>x.json())).filter(t=>/^[\w-]{1,64}$/.test(t.id)&&t.type==='page'&&ownTabs.get(t.url)===pkg);
  const targets=await browserTargets();
  for(const t of targets){if(!(await fetch(page+'close/'+encodeURIComponent(t.id),{signal:AbortSignal.timeout(3800)})).ok)throw Error('Could not close owned test tab');}
  const remaining=(await browserTargets()).length;
  if(remaining)throw Error('Owned fixture tabs remain');
  record({kind:'tab-cleanup',pkg,closed:targets.length});
 }finally{await cmd('forward','--remove','tcp:'+p);}
}
async function run(){
 await verify();
 if(mode==='capture'&&!(await call(['shell','perfetto','--help'],{includeError:true})).includes('--background-wait'))throw Error('Device capture startup handshake unavailable');
 if((await cmd('reverse','--list')).split(/\n/).some(s=>s.includes('tcp:'+port+' ')))throw Error('Test loopback mapping already in use');
 server.listen(port,'127.0.0.1');await once(server,'listening');
 let mapped=false;
 try{
 await cmd('reverse','tcp:'+port,'tcp:'+port);mapped=true;
 record({kind:'suite',version:1,token,traceMode:mode,protection,buildSha,clockRule:'Match by nonce, PID and window. Android Perfetto, browser nav-relative and fixture host clocks remain distinct.'});
 for(let i=0;i<2;i++){
  for(const browser of i%2?['brave','sandium']:['sandium','brave']){
    await leg(browser,'cold',i);await nap(2600);await leg(browser,'warm',i);
  }
 }
 }finally{
  for(const pkg of [P.brave,P.sandium])if([...ownTabs.values()].includes(pkg))try{await cleanup(pkg);}catch(e){record({kind:'fixture-cleanup-unconfirmed',pkg,message:e.message});}
  if(mapped)await cmd('reverse','--remove','tcp:'+port).catch(()=>{});
  server.closeAllConnections();server.close();
 }
}
run().catch(e=>{console.error(e.message);process.exitCode=1;});
