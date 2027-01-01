import json,hashlib,os,sys,time,platform,traceback,importlib.metadata
from pathlib import Path
from playwright.sync_api import sync_playwright
D=Path(__file__).resolve().parent
OUT=Path('spc-owned-fixture-report');OUT.mkdir(exist_ok=True)
ORIGIN='http://127.0.0.1:8765';NONCE='0123456789abcdef0123456789abcdef'
JS=(D/'master_engine.js').read_text();CSS=(D/'master_engine.css').read_text();TERM=(D/'terminal.js').read_text()
PARA='This is genuine article reading text, with enough meaningful words to represent a normal paragraph in a news article. The reading position and the adjacent useful controls must remain available to the reader.'
STYLE='body{margin:0;font:16px sans-serif}main{width:90%;margin:0 auto}p{line-height:1.5}.ad-slot,.ad-wrapper{min-height:280px;background:#eee}.short{min-height:70px}.notad{height:240px}.withpseudo:before{content:"genuine label"}.off{display:none}button{min-height:34px}html{scroll-behavior:auto}'
HEAD=f'<!doctype html><html><head><meta charset="utf-8"><style>{STYLE}</style></head><body><main><article><h1 id="title">Controlled public article fixture</h1><button id="realButton" onclick="window.hitCount=(window.hitCount||0)+1">Share article</button>'
def para(i):return f'<p id="read{i}">{PARA}</p>'
HTML=HEAD+para(1)+'<div id="clear1" class="ad-slot short" data-ad-status="unfilled"></div>'+para(2)+'<div id="clear2" class="ad-wrapper"><div id="div-gpt-ad-inner" class="off"></div></div>'+para(3)+'<div id="clear3" class="ad-slot"></div>'+para(4)+'<div id="unknown" class="notad"></div>'+para(5)+'<div id="pending" class="ad-slot" data-loading="true"></div><div id="filled" class="ad-slot" data-ad-status="filled"></div><div id="mixed" class="ad-slot"><button id="purchase" onclick="window.purchase=(window.purchase||0)+1">Actual product control</button></div><div id="media" class="ad-slot"><video controls></video></div><div id="pseudo" class="ad-slot withpseudo"></div><div id="live" class="ad-slot">'+para(6)+'</div>'+para(7)+'<div id="late" class="ad-slot" data-ad-status="unfilled"></div>'+para(8)+'</article></main></body></html>'
ACQ=HEAD+para(1)+para(2)+'<div id="appowner">Get our app <a id="app" href="https://play.google.com/store/apps/details?id=fixture.example">Download app</a></div><div id="socialowner">Follow our WhatsApp channel <a id="channel" href="https://www.whatsapp.com/channel/fixture">Join channel</a></div><div id="newsletterowner">Subscribe to our newsletter <a href="/newsletter/subscribe">Subscribe to newsletter</a></div><div id="mixedowner">Useful reading links <a href="https://play.google.com/store/apps/details?id=fixture.example">Get app</a><a href="/reading">Article reference</a></div><form><label>Reader email <input id="email"></label><button id="formbutton" type="button" onclick="window.formClicked=true">Submit</button><a href="https://play.google.com/store/apps/details?id=fixture.example">Get app</a></form>'+para(3)+'</article></main></body></html>'
IDS=['clear1','clear2','clear3','unknown','pending','filled','mixed','media','pseudo','live','late']
READ=['title']+[f'read{i}' for i in range(1,9)]
KEEP=['unknown','pending','filled','mixed','media','pseudo','live'];CLEAR=['clear1','clear2','clear3','late']
REPORT={'schema':'sandium-owned-fixture-diagnostic-v1','scope':'synthetic localhost routes only, no device/native/APK/signing/public web pages','reviews':[],'errors':[],'blocked_requests':[],'browser_actual':None,'fixture_sha256':{k:hashlib.sha256(x.encode()).hexdigest() for k,x in {'terminal':HTML,'acquisition':ACQ}.items()},'checks':[],'runtime_verified_on_oppo':False,'candidate_admitted':False}
def check(name,value,**details):
 REPORT['checks'].append({'name':name,'pass':bool(value),**details});return bool(value)
def snap(p,ids):return p.evaluate('''ids=>Object.fromEntries(ids.map(id=>{const e=document.getElementById(id),r=e.getBoundingClientRect(),s=getComputedStyle(e);const cx=(r.left+r.right)/2,cy=(r.top+r.bottom)/2,hit=cy>=0&&cy<innerHeight&&cx>=0&&cx<innerWidth&&e.contains(document.elementFromPoint(cx,cy));return [id,{x:r.x,y:r.y,w:r.width,h:r.height,display:s.display,visibility:s.visibility,hit:!!hit,visible:r.bottom>0&&r.top<innerHeight&&r.width>0&&r.height>0,text:e.textContent,inline:e.getAttribute('style'),mark:e.getAttribute('data-sandium-page-cleanup-v1')}]}))''',ids)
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

def terminal(br,w,h):
 label=f'{w}x{h}';ctx,p=open_page(br,w,h,HTML);before=snap(p,IDS+READ+['realButton','purchase']);ctx.close()
 baseline={}
 for mask in (0,0x1fe):
  ctx,p=open_page(br,w,h,HTML);p.add_style_tag(content=CSS);p.evaluate(JS+f'("{NONCE}",{mask})');p.wait_for_timeout(1800)
  baseline[str(mask)]=snap(p,IDS+READ+['realButton','purchase']);check(label+f'/2140-mask-{mask}/protected',preserved(before,baseline[str(mask)],KEEP+READ+['realButton','purchase']));ctx.close()
 ctx,p=open_page(br,w,h,HTML);p.add_script_tag(content=TERM);p.evaluate('window.prototype=createOwnedTerminalPrototype()');out=p.evaluate('prototype.scan()');after=snap(p,IDS+READ+['realButton','purchase'])
 check(label+'/candidate/terminal-collapse',all(after[x]['h']==0 for x in CLEAR),heights={x:after[x]['h'] for x in CLEAR});check(label+'/candidate/protected',preserved(before,after,KEEP+READ+['realButton','purchase']))
 delta=anchor_deltas(before,after);check(label+'/candidate/visible-reading-anchor',all(abs(v)<=1 for v in delta.values()),deltas=delta)
 # Physical hit and action checks at current viewport; scroll each real control into view.
 for n,count in [('realButton','hitCount'),('purchase','purchase')]:
  p.locator('#'+n).scroll_into_view_if_needed();a=snap(p,[n])[n];p.locator('#'+n).click(timeout=2000);check(label+'/candidate/action/'+n,a['hit'] and p.evaluate('window.'+count+'===1'))
 p.evaluate("document.querySelector('#late').appendChild(document.createTextNode('New real content loaded'))");p.wait_for_timeout(100);mut=snap(p,IDS+READ);check(label+'/candidate/hydration-restore',mut['late']['h']==before['late']['h'] and mut['late']['display']!='none' and 'New real content loaded' in mut['late']['text'])
 p.evaluate('prototype.stop()');restored=snap(p,IDS+READ);check(label+'/candidate/explicit-stop',all(restored[x]['h']==before[x]['h'] and restored[x]['inline']==before[x]['inline'] and restored[x]['mark']==before[x]['mark'] for x in IDS))
 REPORT['reviews'].append({'viewport':[w,h],'lane':'terminal','author':before,'baseline_2140':baseline,'candidate':after,'hydration':mut,'restore':restored,'trace':out});ctx.close()

def acquisition(br,w,h):
 label=f'{w}x{h}';ctx,p=open_page(br,w,h,ACQ,True);ids=['title','read1','read2','read3','realButton','appowner','socialowner','newsletterowner','mixedowner','email','formbutton'];before=snap(p,ids)
 p.evaluate("window.__mutationCount=0;window.__mo=new MutationObserver(rows=>window.__mutationCount+=rows.length);__mo.observe(document,{subtree:true,childList:true,attributes:true,characterData:true});window.__before=document.documentElement.outerHTML")
 out=p.evaluate(f"async()=>{{const m=await import('{ORIGIN}/discovery.mjs');return m.discoverOwners(document,{{maxCandidates:24,maxLinks:96,maxMs:30}})}}")
 after=snap(p,ids);purity=p.evaluate('({same:__before===document.documentElement.outerHTML,mutations:__mutationCount})');check(label+'/acquisition/read-only',before==after and purity['same'] and purity['mutations']==0,**purity)
 p.locator('#formbutton').scroll_into_view_if_needed();hit=snap(p,['formbutton'])['formbutton']['hit'];p.locator('#formbutton').click(timeout=2000);check(label+'/acquisition/form-control',hit and p.evaluate('window.formClicked===true'))
 # Acquisition is only REVIEW diagnostic, not an authorization for mutation.
 REPORT['reviews'].append({'viewport':[w,h],'lane':'acquisition-read-only','records':out,'before':before,'after':after,'purity':purity});ctx.close()

try:
 assert importlib.metadata.version('playwright')=='1.62.0';REPORT['playwright']='1.62.0';REPORT['arch']=platform.machine();assert platform.machine()=='x86_64'
 with sync_playwright() as pw:
  exe=Path(pw.chromium.executable_path);assert exe.is_file() and str(exe).startswith('/ms-playwright/'),str(exe)
  env={k:v for k,v in os.environ.items() if k in ('PATH','HOME','LANG','LC_ALL','LD_LIBRARY_PATH','PLAYWRIGHT_BROWSERS_PATH','TMPDIR','DISPLAY')};br=pw.chromium.launch(headless=True,args=['--disable-background-networking','--disable-component-update','--disable-sync','--no-first-run','--disable-dev-shm-usage'],env=env);REPORT['browser_actual']=br.version
  for w,h in [(390,800),(900,900)]:
   for lane in (terminal,acquisition):
    try:lane(br,w,h)
    except Exception as e:REPORT['errors'].append(f'{lane.__name__} {w}x{h}: {e}');check(f'{lane.__name__}-{w}x{h}/execution',False)
  br.close()
except Exception as e:REPORT['errors'].append(str(e));traceback.print_exc()
finally:
 external=[x for x in REPORT['blocked_requests'] if not x['url'].startswith(ORIGIN+'/')];check('network/no-public-request',not external,external=external)
 REPORT['fixture_gate_passed']=bool(REPORT['browser_actual']) and len(REPORT['reviews'])==4 and bool(REPORT['checks']) and all(x['pass'] for x in REPORT['checks']) and not REPORT['errors']
 (OUT/'result.json').write_text(json.dumps(REPORT,sort_keys=True,indent=2)+'\n');print(json.dumps({'browser':REPORT['browser_actual'],'reviews':len(REPORT['reviews']),'checks':len(REPORT['checks']),'failures':[x for x in REPORT['checks'] if not x['pass']],'errors':REPORT['errors'],'gate':REPORT['fixture_gate_passed']},indent=2))
sys.exit(0 if REPORT['fixture_gate_passed'] else 1)
