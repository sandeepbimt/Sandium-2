"""Ordinary public GET-only, read-only metadata diagnostic; never apply SPC or page modifications."""
import os,re,sys,json,time,hashlib,platform,importlib.metadata,ipaddress
from pathlib import Path
from urllib.parse import urlsplit
from collections import Counter
from playwright.sync_api import sync_playwright,TimeoutError as PWTimeout
D=Path(__file__).resolve().parent
OUT=Path('spc-known-public-report');OUT.mkdir(exist_ok=True)
URLs=json.loads((D/'known-urls.json').read_text());assert len(URLs)==6 and len({x['url'] for x in URLs})==6
qual=(D/'qualification.mjs').read_text();disc=(D/'discovery.mjs').read_text();term=(D/'terminal.js').read_text()
def exact(s,a,b):assert s.count(a)==1;return s.replace(a,b)
q=exact(exact(qual,'export const Reason=','const Reason='),'export function qualifyOwner(','function qualifyOwner(')
a=exact(exact(disc,"import {qualifyOwner,Reason} from './qualification.mjs';\n",''),'export function discoverOwners(','function discoverOwners(')
# This read-only expression includes the exact reviewed classification functions.
# No DOM insertion, no stylesheet, no mutation/scan/apply/stop calls.
ACQ='()=>{'+q+'\n'+a+'\nreturn discoverOwners(document,{maxCandidates:24,maxLinks:96,maxMs:30});}'
TERM='()=>{'+term+'''\nconst start=performance.now(),engine=createOwnedTerminalPrototype(document),selectors='[data-ad-status="unfilled"],ins.adsbygoogle,[id^="div-gpt-ad-"],[id^="gpt-ad-"],[data-ad-slot],.ad-slot,.ad-wrapper';const nodes=document.querySelectorAll(selectors);const records=[];let examined=0;for(const e of nodes){if(++examined>64||performance.now()-start>30)break;const b=e.getBoundingClientRect(),s=getComputedStyle(e);if(!b.width||!b.height||s.visibility!=='visible'||s.display==='none'||e.closest('[hidden],[inert],[aria-hidden="true"]'))continue;const witness=engine.qualify(e);records.push({tag:e.tagName,rect:{left:Math.round(b.left),top:Math.round(b.top),width:Math.round(b.width),height:Math.round(b.height)},inViewport:b.bottom>0&&b.top<innerHeight,position:s.position,reason:witness,qualified:witness==='qualified'});}return {hintCount:nodes.length,examined,records,elapsedMs:Math.round(performance.now()-start),budgetStopped:examined>64||performance.now()-start>30};}'''
# Gate detection returns only booleans/counts; never output page/title text.
GATE='''()=>{const rendered=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>1&&r.height>1&&s.visibility==='visible'&&s.display!=='none'&&!e.closest('[hidden],[inert],[aria-hidden="true"]')};const any=(s)=>Array.from(document.querySelectorAll(s)).slice(0,40).some(rendered);const challenge=/just a moment|attention required|verify you are human|checking your browser|access denied|forbidden|captcha|security check/i.test(document.title)||any('#challenge-form,#cf-challenge-running,#cf-wrapper,.cf-challenge,[data-sitekey],iframe[src*="captcha" i],iframe[src*="turnstile" i]');const access=any('[data-paywall],dialog[open],[aria-modal="true"],[role="alertdialog"],.paywall,.access-gate,[id*="cookie-consent" i],[class*="cookie-consent" i],[id*="consent-modal" i]');const core=document.querySelector('article,main,[role="main"]');let count=0;if(core)for(const p of [...core.querySelectorAll('p')].slice(0,40)){if(rendered(p)&&(p.textContent||'').trim().length>=65)count++;}return {ready:document.readyState,challenge,accessContext:access,renderedHeading:any('h1'),renderedReadingParagraphs:count,paint:performance.getEntriesByType('paint').map(x=>({name:x.name,start:Math.round(x.startTime)})),viewport:[innerWidth,innerHeight],scrollY:Math.round(scrollY)};}'''
REPORT={'schema':'sandium-known-public-readonly-v1','scope':'six previously known public references, browser-only read-only; no product mutation, no uBlock or Android identity, no audit count','source_sha256':{n:hashlib.sha256((D/n).read_bytes()).hexdigest() for n in ['known-urls.json','qualification.mjs','discovery.mjs','terminal.js']},'browser_version':None,'playwright':'1.62.0','new_audit_site_count':0,'candidate_admitted':False,'runtime_verified_on_oppo':False,'results':[],'errors':[],'policy':{'main_document':'only exact six starting URLs, no redirects','resources':'HTTPS GET/HEAD public DNS names only, total max 120 dispatched/site; no media, websocket, download, service workers or subframe document','interactions':'no CTA/click/form/login/consent/challenge; one ordinary 600px wheel only if rendered reading, no observed protocol gate, and no eligible/acquisition or terminal qualifiable owner in viewport at late phase','data':'enum counts rounded geometry, no raw content/cookies/screenshot/headers/resource URLs'}}

def public_host(h):
 if not h or h.lower() in ('localhost','localhost.localdomain') or h.endswith(('.localhost','.local','.internal','.lan','.home','.test','.invalid')):return False
 try:ipaddress.ip_address(h);return False
 except ValueError:return '.' in h and not any(x in h for x in ('@','\\','%'))

def visit(br,entry):
 start=time.monotonic();row={'id':entry['id'],'url':entry['url'],'status':'unscored','phases':[],'request_counts':{},'navigation_status':None,'scroll_performed':False};counts=Counter();dispatched=0;errors=0
 ctx=br.new_context(viewport={'width':390,'height':800},service_workers='block',accept_downloads=False,locale='en-US',timezone_id='UTC');p=ctx.new_page()
 def route(rt):
  nonlocal dispatched
  rq=rt.request;u=urlsplit(rq.url);reason=None
  if rq.method not in ('GET','HEAD'):reason='non-get-blocked'
  elif u.scheme!='https' or u.username or u.password or u.port not in (None,443) or not public_host(u.hostname):reason='non-public-destination-blocked'
  elif rq.resource_type in ('media','websocket','eventsource'):reason='media-stream-blocked'
  elif rq.is_navigation_request() and (rq.frame!=p.main_frame or rq.url!=entry['url']):reason='unapproved-navigation-blocked'
  elif not rq.is_navigation_request() and re.search(r'/(?:login|signin|sign-in|oauth|auth|checkout|captcha|challenge|consent)(?:/|$)',u.path,re.I):reason='sensitive-resource-blocked'
  elif dispatched>=120:reason='resource-budget-blocked'
  if reason:counts[reason]+=1;rt.abort();return
  dispatched+=1;counts['public-get-dispatched']+=1;rt.continue_()
 ctx.route('**/*',route)
 ctx.route_web_socket('**/*',lambda ws:(counts.update(['websocket-blocked']),ws.close()))
 def pageerr(_):
  nonlocal errors;errors+=1
 p.on('pageerror',pageerr)
 p.on('download',lambda dl:(counts.update(['download-cancelled']),dl.cancel()))
 def phase(name):
  if p.url!=entry['url']:return {'phase':name,'status':'unapproved-navigation-unscored'}
  g=p.evaluate(GATE);z={'phase':name,'gate':g,'status':'unscored'}
  if g['challenge'] or g['accessContext']:
   z['status']='challenge-or-access-context';return z
  if not g['renderedHeading'] or g['renderedReadingParagraphs']<2:
   z['status']='article-render-incomplete';return z
  # Qualify only. Never call scan(), apply(), restore(), or modify page.
  acq=p.evaluate(ACQ);res=p.evaluate(TERM)
  # Keep only public metadata enums and rounded boxes; never store text or links.
  z.update(status='observed-public-metadata',acquisition=acq,terminal=res)
  return z
 try:
  resp=p.goto(entry['url'],wait_until='domcontentloaded',timeout=20000);row['navigation_status']=resp.status if resp else None
  if resp is None or resp.status>=400 or p.url!=entry['url']:
   row['status']='challenge-or-http-unavailable' if resp and resp.status in (401,403,429,503) else 'unavailable-or-redirect';return row
  initial=phase('initial');row['phases'].append(initial)
  if initial['status']=='challenge-or-access-context':row['status']='gated-unscored';return row
  p.wait_for_timeout(1800);late=phase('late');row['phases'].append(late)
  if late['status']=='challenge-or-access-context':row['status']='gated-unscored';return row
  if late['status']!='observed-public-metadata':row['status']='render-incomplete-unscored';return row
  # One normal wheel only if no visible qualified owner and no access gate. No clicks.
  def in_view(r):return r['rect']['top']+r['rect']['height']>0 and r['rect']['top']<800
  visible_hit=any(x['eligible'] and in_view(x) for x in late['acquisition']['records']) or any(x['qualified'] and x['inViewport'] for x in late['terminal']['records'])
  if not visible_hit and counts['resource-budget-blocked']==0:
   p.mouse.wheel(0,600);row['scroll_performed']=True;p.wait_for_timeout(650);post=phase('after-ordinary-scroll');row['phases'].append(post)
   if post['status']=='challenge-or-access-context':row['status']='gated-after-scroll-unscored';return row
  row['status']='public-metadata-observed' if counts['resource-budget-blocked']==0 else 'resource-budget-limited-partial'
 except PWTimeout:row['status']='navigation-timeout-unscored'
 except Exception as e:row['status']='browser-probe-error-unscored';row['error_type']=type(e).__name__
 finally:
  row.update(request_counts=dict(counts),page_error_count=errors,elapsedMs=round((time.monotonic()-start)*1000));ctx.close()
 return row
try:
 assert importlib.metadata.version('playwright')=='1.62.0' and platform.machine()=='x86_64'
 with sync_playwright() as pw:
  exe=Path(pw.chromium.executable_path);assert exe.is_file() and str(exe).startswith('/ms-playwright/')
  env={k:v for k,v in os.environ.items() if k in ('PATH','HOME','LANG','LC_ALL','LD_LIBRARY_PATH','PLAYWRIGHT_BROWSERS_PATH','TMPDIR','DISPLAY')}
  br=pw.chromium.launch(headless=True,args=['--disable-background-networking','--disable-component-update','--disable-sync','--no-first-run','--disable-dev-shm-usage'],env=env);REPORT['browser_version']=br.version
  for entry in URLs:
   row=visit(br,entry);REPORT['results'].append(row);print(entry['id'],row['status'],row['navigation_status'],flush=True)
   (OUT/'result.json').write_text(json.dumps(REPORT,sort_keys=True,indent=2)+'\n')
  br.close()
except Exception as e:REPORT['errors'].append(type(e).__name__)
finally:
 REPORT['all_six_attempted']=len(REPORT['results'])==6;REPORT['diagnostic_execution_complete']=bool(REPORT['browser_version']) and REPORT['all_six_attempted'] and not REPORT['errors'];(OUT/'result.json').write_text(json.dumps(REPORT,sort_keys=True,indent=2)+'\n')
 print(json.dumps({'browser':REPORT['browser_version'],'attempted':len(REPORT['results']),'statuses':Counter(x['status'] for x in REPORT['results']),'new_audit_site_count':0,'diagnostic_execution_complete':REPORT['diagnostic_execution_complete']},indent=2))
sys.exit(0 if REPORT['diagnostic_execution_complete'] else 1)
