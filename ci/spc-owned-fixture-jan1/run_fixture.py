import json,hashlib,os,sys,time,platform,traceback,importlib.metadata
from pathlib import Path
from playwright.sync_api import sync_playwright
D=Path(__file__).resolve().parent
OUT=Path('spc-owned-fixture-report');OUT.mkdir(exist_ok=True)
ORIGIN='http://127.0.0.1:8765';NONCE='0123456789abcdef0123456789abcdef'
JS=(D/'master_engine.js').read_text();CSS=(D/'master_engine.css').read_text();TERM=(D/'terminal.js').read_text()
PARA='This is genuine article reading text, with enough meaningful words to represent a normal paragraph in a news article. The reading position and the adjacent useful controls must remain available to the reader.'
STYLE='body{margin:0;font:16px sans-serif}main{width:90%;margin:0 auto}p{line-height:1.5}.ad-slot,.ad-wrapper{min-height:280px;background:#eee}.short{min-height:70px}.notad{height:240px}.withpseudo:before{content:"genuine label"}.off{display:none}button{min-height:34px}html{scroll-behavior:auto}'
HEAD=f'<!doctype html><html><head><meta charset="utf-8"><script>window.__fixtureShareCount=0;window.__fixturePurchaseCount=0;window.__fixtureFormCount=0;</script><style>{STYLE}</style></head><body><main><article><h1 id="title">Controlled public article fixture</h1><button id="realButton" onclick="window.__fixtureShareCount+=1">Share article</button>'
def para(i):return f'<p id="read{i}">{PARA}</p>'
HTML=HEAD+para(1)+'<div id="clear1" class="ad-slot short" data-ad-status="unfilled"></div>'+para(2)+'<div id="clear2" class="ad-wrapper"><div id="div-gpt-ad-inner" class="off"></div></div>'+para(3)+'<div id="clear3" class="ad-slot"></div>'+para(4)+'<div id="unknown" class="notad"></div>'+para(5)+'<div id="pending" class="ad-slot" data-loading="true"></div><div id="filled" class="ad-slot" data-ad-status="filled"></div><div id="mixed" class="ad-slot"><button id="purchase" onclick="window.__fixturePurchaseCount+=1">Actual product control</button></div><div id="media" class="ad-slot"><video controls></video></div><div id="pseudo" class="ad-slot withpseudo"></div><div id="live" class="ad-slot">'+para(6)+'</div>'+para(7)+'<div id="late" class="ad-slot" data-ad-status="unfilled"></div>'+para(8)+'</article></main></body></html>'
END='</article></main></body></html>'
PURCHASE='<button id="purchase" onclick="window.__fixturePurchaseCount+=1">Actual product control</button>'
VISIBLE=HEAD+para(1)+'<div id="clear1" class="ad-slot short" data-ad-status="unfilled"></div>'+para(2)+PURCHASE+para(3)+para(4)+'<div style="height:800px"></div>'+END
BELOW=HEAD+para(1)+para(2)+PURCHASE+'<div style="height:1200px"></div><div id="clear1" class="ad-slot short" data-ad-status="unfilled"></div>'+para(3)+'<div id="late" class="ad-slot" data-ad-status="unfilled"></div>'+para(4)+'<div id="unknown" class="notad"></div><div id="pending" class="ad-slot" data-loading="true"></div><div id="filled" class="ad-slot" data-ad-status="filled"></div><div id="mixed" class="ad-slot"><button id="mixedControl">Actual mixed control</button></div><div id="media" class="ad-slot"><video controls></video></div><div id="pseudo" class="ad-slot withpseudo"></div><div id="live" class="ad-slot">'+para(5)+'</div>'+para(6)+END
ABOVE=HEAD+'<div id="clear1" class="ad-slot" data-ad-status="unfilled"></div>'+''.join(para(i) for i in range(1,5))+PURCHASE+''.join(para(i) for i in range(5,9))+'<div style="height:800px"></div>'+END
CASES={'visible-unsafe':VISIBLE,'below-positive':BELOW,'above-transaction':ABOVE}

ACQ=HEAD+para(1)+para(2)+'<div id="appowner">Get our app <a id="app" href="https://play.google.com/store/apps/details?id=fixture.example">Download app</a></div><div id="socialowner">Follow our WhatsApp channel <a id="channel" href="https://www.whatsapp.com/channel/fixture">Join channel</a></div><div id="newsletterowner">Subscribe to our newsletter <a href="/newsletter/subscribe">Subscribe to newsletter</a></div><div id="mixedowner">Useful reading links <a href="https://play.google.com/store/apps/details?id=fixture.example">Get app</a><a href="/reading">Article reference</a></div><form><label>Reader email <input id="email"></label><button id="formbutton" type="button" onclick="window.__fixtureFormCount+=1">Submit</button><a href="https://play.google.com/store/apps/details?id=fixture.example">Get app</a></form>'+para(3)+'</article></main></body></html>'
IDS=['clear1','clear2','clear3','unknown','pending','filled','mixed','media','pseudo','live','late']
READ=['title']+[f'read{i}' for i in range(1,9)]
KEEP=['unknown','pending','filled','mixed','media','pseudo','live'];CLEAR=['clear1','clear2','clear3','late']
REPORT={'schema':'sandium-owned-fixture-diagnostic-v1','scope':'synthetic localhost routes only, no device/native/APK/signing/public web pages','reviews':[],'errors':[],'blocked_requests':[],'browser_actual':None,'fixture_sha256':{k:hashlib.sha256(x.encode()).hexdigest() for k,x in {**CASES,'acquisition':ACQ}.items()},'checks':[],'runtime_verified_on_oppo':False,'candidate_admitted':False,'prepaint_claim':False,'terminal_sha256':hashlib.sha256(TERM.encode()).hexdigest()}
def check(name,value,**details):
 REPORT['checks'].append({'name':name,'pass':bool(value),**details});return bool(value)
def snap(p,ids):return p.evaluate('''ids=>Object.fromEntries(ids.map(id=>{const e=document.getElementById(id),r=e.getBoundingClientRect(),s=getComputedStyle(e);const l=Math.max(0,r.left),rr=Math.min(innerWidth,r.right),t=Math.max(0,r.top),bb=Math.min(innerHeight,r.bottom),cx=(l+rr)/2,cy=(t+bb)/2,hit=rr-l>=1&&bb-t>=1&&e.contains(document.elementFromPoint(cx,cy));return [id,{x:r.x,y:r.y,w:r.width,h:r.height,display:s.display,visibility:s.visibility,hit:!!hit,visible:r.bottom>0&&r.top<innerHeight&&r.width>0&&r.height>0,text:e.textContent,inline:e.getAttribute('style'),mark:e.getAttribute('data-sandium-page-cleanup-v1')}]}))''',ids)
def preserved(a,z,ids):return all(a[x]['h']==z[x]['h'] and a[x]['w']==z[x]['w'] and a[x]['display']==z[x]['display'] and a[x]['visibility']==z[x]['visibility'] and a[x]['text']==z[x]['text'] for x in ids)
def anchor_deltas(a,z):return {k:round(z[k]['y']-a[k]['y'],3) for k in READ if a[k]['visible']}
def open_page(br,w,h,html,acq=False):
 ctx=br.new_context(viewport={'width':w,'height':h},service_workers='block',locale='en-US',timezone_id='UTC')
 def route(rt):
  u=rt.request.url
  if u==ORIGIN+'/fixture':rt.fulfill(status=200,content_type='text/html',body=html)
  elif acq and u in [ORIGIN+'/discovery.mjs',ORIGIN+'/qualification.mjs']:
   rt.fulfill(status=200,content_type='text/javascript',body=(D/u.rsplit('/',1)[-1]).read_text())
  else:
   REPORT['blocked_requests'].append({'method':rt.request.method,'url':u});rt.abort()
 ctx.route('**/*',route);p=ctx.new_page();p.on('pageerror',lambda e:REPORT['errors'].append(str(e)));p.goto(ORIGIN+'/fixture',wait_until='load',timeout=10000);return ctx,p

def phase(p):
 p.wait_for_function("document.readyState==='complete'&&performance.getEntriesByType('paint').some(x=>x.name==='first-contentful-paint')",timeout=4000)
 return p.evaluate("({ready:document.readyState,paint:performance.getEntriesByType('paint').map(x=>({name:x.name,start:x.startTime})),now:performance.now(),scrollY})")
def settle(p):p.evaluate('()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))')
def in_view_snapshot(p,ids):
 a=snap(p,ids);return {k:v for k,v in a.items() if v['visible']}
def stable(a,z):
 return all(k in z and all(abs(z[k][v]-r[v])<=1 for v in ['x','y','w','h']) and all(z[k][v]==r[v] for v in ['hit','text','display','visibility']) for k,r in a.items())
def physical(p,label,n,counter):
 p.locator('#'+n).scroll_into_view_if_needed();settle(p)
 before=p.evaluate("""([id,counter])=>{const e=document.getElementById(id),r=e.getBoundingClientRect(),x=(r.left+r.right)/2,y=(r.top+r.bottom)/2,q=document.elementFromPoint(x,y);return {x,y,hit:x>=0&&x<innerWidth&&y>=0&&y<innerHeight&&!!q&&e.contains(q),hitTag:q?.tagName,count:window[counter]}}""",[n,counter]);
 if before['hit']:p.mouse.click(before['x'],before['y'])
 after=p.evaluate('c=>window[c]',counter)
 return check(label+'/physical/'+n,before['hit'] and type(before['count']) is int and type(after) is int and after==before['count']+1,before=before,after_count=after)
def terminal(br,w,h,case):
 label=f'{w}x{h}/{case}';html=CASES[case];ctx,p=open_page(br,w,h,html);ph=phase(p)
 ids=p.evaluate("[...document.querySelectorAll('main [id]')].map(e=>e.id)");reads=[n for n in ids if n=='title' or n.startswith('read') or n in ['realButton','purchase','mixedControl']]
 if case=='above-transaction':p.locator('#read4').evaluate("e=>e.scrollIntoView({block:'start',inline:'nearest'})");settle(p)
 before=snap(p,ids);visible=in_view_snapshot(p,reads);y0=p.evaluate('scrollY');top=before['clear1']['y'];bottom=top+before['clear1']['h']
 shape=before['clear1']['h']>=48 and bool(visible) and (bottom<0 if case=='above-transaction' else (top>=h+20 and before['late']['y']>=h+20 if case=='below-positive' else top<h and bottom>0 and visible.get('read2',{}).get('visible') is True and before['read2']['y']>=bottom))
 check(label+'/owned-geometry-precondition',shape,slot_top=top,slot_bottom=bottom,visible_ids=list(visible),phase=ph)
 ctx.close();baseline={}
 for mask in (0,0x1fe):
  ctx,p=open_page(br,w,h,html);phase(p)
  if case=='above-transaction':p.locator('#read4').evaluate("e=>e.scrollIntoView({block:'start',inline:'nearest'})");settle(p)
  p.add_style_tag(content=CSS);p.evaluate(JS+f'("{NONCE}",{mask})');p.wait_for_timeout(1800);baseline[str(mask)]=snap(p,ids);ctx.close()
 ctx,p=open_page(br,w,h,html);ph2=phase(p)
 if case=='above-transaction':p.locator('#read4').evaluate("e=>e.scrollIntoView({block:'start',inline:'nearest'})");settle(p)
 own_before=snap(p,ids);own_vis=in_view_snapshot(p,reads);y0=p.evaluate('scrollY');p.evaluate("""()=>{window.__fixtureScrollCalls=[];for(const n of ['scroll','scrollTo','scrollBy']){const old=window[n];window[n]=function(...args){__fixtureScrollCalls.push(n);return old.apply(this,args)}}const old=Element.prototype.scrollIntoView;Element.prototype.scrollIntoView=function(...args){__fixtureScrollCalls.push('scrollIntoView');return old.apply(this,args)}}""")
 p.add_script_tag(content=TERM);p.evaluate('window.prototype=createOwnedTerminalPrototype()');out=p.evaluate('prototype.scan()');settle(p);after=snap(p,ids);y1=p.evaluate('scrollY');calls=p.evaluate('__fixtureScrollCalls.slice()')
 check(label+'/candidate/visible-anchor-and-hit',stable(own_vis,after),deltas={k:{v:round(after[k][v]-r[v],3) for v in ['x','y','w','h']} for k,r in own_vis.items()},scroll_before=y0,scroll_after=y1)
 check(label+'/candidate/no-forced-scroll',not calls,calls=calls)
 if case=='visible-unsafe':check(label+'/candidate/unsafe-visible-veto',after['clear1']['h']==own_before['clear1']['h'] and out['committed']==0 and any(x.get('reason')=='visible-anchor-veto' for x in out['trace']) and abs(y1-y0)<=1,trace=out)
 if case=='below-positive':
  check(label+'/candidate/below-collapse',after['clear1']['h']==after['late']['h']==0 and out['committed']==2 and abs(y1-y0)<=1,heights={k:after[k]['h'] for k in ['clear1','late']})
  check(label+'/candidate/protected',preserved(own_before,after,KEEP+['mixedControl','purchase']))
 if case=='above-transaction':check(label+'/candidate/above-conditional-result',after['clear1']['h'] in (0,own_before['clear1']['h']) and out['committed']==int(after['clear1']['h']==0) and stable(own_vis,after) and (after['clear1']['h']==0 or abs(y1-y0)<=1),collapsed=after['clear1']['h']==0,trace=out)
 # Explicit physical actions, separately measured; never click any external link.
 physical(p,label,'realButton','__fixtureShareCount');physical(p,label,'purchase','__fixturePurchaseCount')
 if case=='below-positive':
  p.evaluate("document.querySelector('#late').appendChild(document.createTextNode('New real content loaded'))");p.wait_for_timeout(100);mut=snap(p,ids);check(label+'/candidate/hydration-restore',mut['late']['h']==own_before['late']['h'] and mut['late']['display']!='none' and 'New real content loaded' in mut['late']['text'] and mut['clear1']['h']==0)
 else:mut=None
 p.evaluate('prototype.stop()');settle(p);restored=snap(p,ids);slots=[k for k in ['clear1','late'] if k in ids];check(label+'/candidate/explicit-stop',all(restored[x]['h']==own_before[x]['h'] and restored[x]['inline']==own_before[x]['inline'] and restored[x]['mark']==own_before[x]['mark'] for x in slots))
 REPORT['reviews'].append({'viewport':[w,h],'lane':'terminal','case':case,'phase':ph2,'author':own_before,'baseline_2140':baseline,'candidate':after,'hydration':mut,'restore':restored,'trace':out,'forced_scroll_calls_during_candidate':calls,'above_collapsed':after['clear1']['h']==0 if case=='above-transaction' else None});ctx.close()

def acquisition(br,w,h):
 label=f'{w}x{h}';ctx,p=open_page(br,w,h,ACQ,True);ids=['title','read1','read2','read3','realButton','appowner','socialowner','newsletterowner','mixedowner','email','formbutton'];before=snap(p,ids)
 p.evaluate("window.__mutationCount=0;window.__mo=new MutationObserver(rows=>window.__mutationCount+=rows.length);__mo.observe(document,{subtree:true,childList:true,attributes:true,characterData:true});window.__before=document.documentElement.outerHTML")
 out=p.evaluate(f"async()=>{{const m=await import('{ORIGIN}/discovery.mjs');return m.discoverOwners(document,{{maxCandidates:24,maxLinks:96,maxMs:30}})}}")
 after=snap(p,ids);purity=p.evaluate('({same:__before===document.documentElement.outerHTML,mutations:__mutationCount})');check(label+'/acquisition/read-only',before==after and purity['same'] and purity['mutations']==0,**purity)
 physical(p,label+'/acquisition','formbutton','__fixtureFormCount')
 eligible=[x['purpose'] for x in out['records'] if x['eligible']];refused=[x['reason'] for x in out['records'] if not x['eligible']];check(label+'/acquisition/owned-roster',sorted(eligible)==['app-install','newsletter','publisher-channel'] and refused==['no-independent-purpose','no-independent-purpose'],eligible=eligible,refused=refused)
 # Acquisition is only REVIEW diagnostic, not an authorization for mutation.
 REPORT['reviews'].append({'viewport':[w,h],'lane':'acquisition-read-only','records':out,'before':before,'after':after,'purity':purity});ctx.close()

try:
 assert importlib.metadata.version('playwright')=='1.62.0';REPORT['playwright']='1.62.0';REPORT['arch']=platform.machine();assert platform.machine()=='x86_64'
 with sync_playwright() as pw:
  exe=Path(pw.chromium.executable_path);assert exe.is_file() and str(exe).startswith('/ms-playwright/'),str(exe)
  env={k:v for k,v in os.environ.items() if k in ('PATH','HOME','LANG','LC_ALL','LD_LIBRARY_PATH','PLAYWRIGHT_BROWSERS_PATH','TMPDIR','DISPLAY')};br=pw.chromium.launch(headless=True,args=['--disable-background-networking','--disable-component-update','--disable-sync','--no-first-run','--disable-dev-shm-usage'],env=env);REPORT['browser_actual']=br.version
  for w,h in [(390,800),(900,900)]:
   for case in CASES:
    try:terminal(br,w,h,case)
    except Exception as e:REPORT['errors'].append(f'terminal/{case} {w}x{h}: {e}');check(f'terminal/{case}-{w}x{h}/execution',False)
   try:acquisition(br,w,h)
   except Exception as e:REPORT['errors'].append(f'acquisition {w}x{h}: {e}');check(f'acquisition-{w}x{h}/execution',False)
  br.close()
except Exception as e:REPORT['errors'].append(str(e));traceback.print_exc()
finally:
 external=[x for x in REPORT['blocked_requests'] if not x['url'].startswith(ORIGIN+'/')];check('network/no-public-request',not external,external=external)
 REPORT['fixture_gate_passed']=bool(REPORT['browser_actual']) and len(REPORT['reviews'])==8 and bool(REPORT['checks']) and all(x['pass'] for x in REPORT['checks']) and not REPORT['errors']
 (OUT/'result.json').write_text(json.dumps(REPORT,sort_keys=True,indent=2)+'\n');print(json.dumps({'browser':REPORT['browser_actual'],'reviews':len(REPORT['reviews']),'checks':len(REPORT['checks']),'failures':[x for x in REPORT['checks'] if not x['pass']],'errors':REPORT['errors'],'gate':REPORT['fixture_gate_passed']},indent=2))
sys.exit(0 if REPORT['fixture_gate_passed'] else 1)
