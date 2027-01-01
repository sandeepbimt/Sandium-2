"""Actual exact #2140 legacy+held terminal JS on controlled localhost only."""
import json,os,sys,hashlib,platform,importlib.metadata
from pathlib import Path
from playwright.sync_api import sync_playwright
D=Path(__file__).resolve().parent
OUT=Path('spc-integrated-terminal-report');OUT.mkdir(exist_ok=True)
ORIGIN='http://127.0.0.1:8765';NONCE='0123456789abcdef0123456789abcdef'
LEGACY=(D/'master_engine.js').read_text();CSS=(D/'master_engine.css').read_text();CAND=(D/'master_engine_combined_candidate.js').read_text()
R={'schema':'spc-integrated-terminal-owned-v1','scope':'controlled localhost only; no native/APK/real-site claims','browser':None,'checks':[],'errors':[],'external_requests':0,'sha':{k:hashlib.sha256(v.encode()).hexdigest() for k,v in {'legacy':LEGACY,'css':CSS,'candidate':CAND}.items()}}
PARA='This is genuine article reading text, with enough words for an ordinary article paragraph. The reading position and the neighboring controls must remain available to the reader.'
STYLE='body{margin:0;font:16px sans-serif}main{width:90%;margin:auto}p{line-height:1.5}.ad-slot,.ad-wrapper{min-height:280px;background:#eee}.short{min-height:70px}.notad{height:240px}.withpseudo:before{content:"genuine label"}.off{display:none}button{min-height:34px}html{scroll-behavior:auto}'
HEAD=f'<!doctype html><html><head><meta charset="utf-8"><script>window.__fixtureShareCount=0;window.__fixturePurchaseCount=0;</script><style>{STYLE}</style></head><body><main><article><h1 id="title">Owned article fixture</h1><button id="realButton" onclick="window.__fixtureShareCount++">Share article</button>'
END='</article></main></body></html>'
def para(i):return f'<p id="read{i}">{PARA}</p>'
PURCHASE='<button id="purchase" onclick="window.__fixturePurchaseCount++">Actual product control</button>'
VISIBLE=HEAD+para(1)+'<div id="clear1" class="ad-slot short" data-ad-status="unfilled"></div>'+para(2)+PURCHASE+para(3)+para(4)+'<div style="height:800px"></div>'+END
BELOW=HEAD+para(1)+para(2)+PURCHASE+'<div style="height:1200px"></div><div id="clear1" class="ad-slot short" data-ad-status="unfilled"></div>'+para(3)+'<div id="late" class="ad-slot" data-ad-status="unfilled"></div>'+para(4)+'<div id="unknown" class="notad"></div><div id="pending" class="ad-slot" data-loading="true"></div><div id="filled" class="ad-slot" data-ad-status="filled"></div><div id="mixed" class="ad-slot"><button>Actual mixed control</button></div><div id="media" class="ad-slot"><video controls></video></div><div id="pseudo" class="ad-slot withpseudo"></div><div id="live" class="ad-slot">'+para(5)+'</div>'+para(6)+END
ABOVE=HEAD+'<div id="clear1" class="ad-slot" data-ad-status="unfilled"></div>'+''.join(para(i) for i in range(1,5))+PURCHASE+''.join(para(i) for i in range(5,9))+'<div style="height:800px"></div>'+END
OPT=ABOVE.replace('html{scroll-behavior:auto}','html{scroll-behavior:auto;overflow-anchor:none}')
CASES={'visible':VISIBLE,'below':BELOW,'above-default':ABOVE,'above-optout':OPT}
def check(n,v,**d):R['checks'].append({'name':n,'pass':bool(v),**d})
def snap(p,ids):
 return p.evaluate("""ids=>Object.fromEntries(ids.map(id=>{const e=document.getElementById(id),b=e.getBoundingClientRect(),s=getComputedStyle(e),l=Math.max(0,b.left),r=Math.min(innerWidth,b.right),t=Math.max(0,b.top),d=Math.min(innerHeight,b.bottom),hit=r-l>=1&&d-t>=1&&e.contains(document.elementFromPoint((l+r)/2,(t+d)/2));return [id,{x:b.x,y:b.y,w:b.width,h:b.height,hit,display:s.display,style:e.getAttribute('style'),text:e.textContent,visible:b.bottom>0&&b.top<innerHeight&&b.width>0&&b.height>0}]}))""",ids)
def geom(b,a,ids):
 return all(all(abs(b[i][k]-a[i][k])<=1 for k in ['x','y','w','h']) and all(b[i][k]==a[i][k] for k in ['hit','text','display']) for i in ids)
def preserved(b,a,ids):
 return all(all(b[i][k]==a[i][k] for k in ['w','h','text','display']) for i in ids)
def settle(p):p.evaluate('()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')
def open_page(br,w,h,html):
 ctx=br.new_context(viewport={'width':w,'height':h},service_workers='block')
 def route(rt):
  if rt.request.url==ORIGIN+'/fixture':rt.fulfill(status=200,content_type='text/html',body=html)
  else:
   if not rt.request.url.startswith(ORIGIN+'/'):R['external_requests']+=1
   rt.abort()
 ctx.route('**/*',route);p=ctx.new_page();p.on('pageerror',lambda e:R['errors'].append(str(e)));p.goto(ORIGIN+'/fixture',wait_until='load')
 p.wait_for_function("document.readyState==='complete'&&performance.getEntriesByType('paint').some(x=>x.name==='first-contentful-paint')");return ctx,p
INSTR="""()=>{window.__forced=[];window.__terminalQueries=0;window.__naturalScroll=0;for(const n of ['scroll','scrollBy','scrollTo']){const f=window[n];window[n]=function(...x){__forced.push(n);return f.apply(this,x)}}const f=Element.prototype.scrollIntoView;Element.prototype.scrollIntoView=function(...x){__forced.push('scrollIntoView');return f.apply(this,x)};const q=Document.prototype.querySelectorAll;Document.prototype.querySelectorAll=function(s){if(s==='[data-ad-status="unfilled"],ins.adsbygoogle,[id^="div-gpt-ad-"],[id^="gpt-ad-"],[data-ad-slot],.ad-slot,.ad-wrapper')__terminalQueries++;return q.call(this,s)};document.addEventListener('scroll',ev=>{if(ev.isTrusted)__naturalScroll++},{capture:true,passive:true});}"""
def physical(p,label,n,c):
 p.locator('#'+n).scroll_into_view_if_needed();settle(p)
 b=p.evaluate("""([id,c])=>{const e=document.getElementById(id),r=e.getBoundingClientRect(),x=(r.left+r.right)/2,y=(r.top+r.bottom)/2;return {x,y,count:window[c],hit:e.contains(document.elementFromPoint(x,y))}}""",[n,c])
 if b['hit']:p.mouse.click(b['x'],b['y'])
 after=p.evaluate(c);check(label+'/physical-'+n,b['hit'] and type(b['count']) is int and after==b['count']+1,before=b,after=after)
def case(br,w,h,name):
 label=f'{w}x{h}/{name}'
 results={}
 for k,src in [('legacy',LEGACY),('candidate',CAND)]:
  ctx,p=open_page(br,w,h,CASES[name])
  try:
   if name.startswith('above'):p.locator('#read4').evaluate("e=>e.scrollIntoView({block:'start',inline:'nearest'})");settle(p)
   ids=p.evaluate("[...document.querySelectorAll('main [id]')].map(x=>x.id)")
   before=snap(p,ids);r=before['clear1'];y0=p.evaluate('scrollY')
   visible=[i for i in ids if (i.startswith('read') or i in ('title','purchase','realButton')) and before[i]['visible']]
   expected=r['y']+r['h']<0 if name.startswith('above') else r['y']>=h+20 if name=='below' else r['y']<h and r['y']+r['h']>0
   check(label+'/'+k+'/geometry-precondition',bool(visible) and expected,y=r['y'],h=r['h'],visible=visible)
   p.evaluate(INSTR);p.add_style_tag(content=CSS);p.evaluate(src+f'("{NONCE}",510)')
   # Sample at candidate completion and after independent rendering settles.
   p.wait_for_timeout(1950);immediate=snap(p,ids);settle(p);p.wait_for_timeout(150);after=snap(p,ids)
   stat=p.evaluate('({forced:__forced,terminalQueries:__terminalQueries,naturalScroll:__naturalScroll,scrollY})');results[k]=after
   if k=='legacy':continue
   check(label+'/candidate/reading-anchor',geom(before,immediate,visible) and geom(before,after,visible),scroll_before=y0,scroll_after=stat['scrollY'])
   check(label+'/candidate/no-forced-or-recursive-scroll',not stat['forced'] and stat['terminalQueries']==1,stats=stat)
   if name=='below':
    check(label+'/candidate/both-below',after['clear1']['h']==after['late']['h']==0,heights=[after[i]['h'] for i in ('clear1','late')])
    check(label+'/candidate/protected',preserved(before,after,['unknown','pending','filled','mixed','media','pseudo','live']))
    p.evaluate("document.querySelector('#late').appendChild(document.createTextNode('New genuine content'))");p.wait_for_timeout(60);mut=snap(p,ids);check(label+'/candidate/hydration',mut['late']['h']==before['late']['h'] and mut['late']['display']!='none' and mut['clear1']['h']==0)
   elif name=='above-default':
    check(label+'/candidate/above-default-conditional',after['clear1']['h'] in (0,before['clear1']['h']) and geom(before,after,visible),collapsed=after['clear1']['h']==0)
    if after['clear1']['h']==0:
     # Ordinary owned wrapper hydration invokes the actual mutation rollback.
     # Ensure same visible reading/control geometry immediately after observer
     # delivery and independently after two rendering frames.
     p.evaluate("document.querySelector('#clear1').appendChild(document.createTextNode('Real content loaded'))")
     p.wait_for_timeout(20);rest1=snap(p,ids);settle(p);rest2=snap(p,ids)
     check(label+'/candidate/above-mutation-restore',rest2['clear1']['h']==before['clear1']['h'] and geom(after,rest1,visible) and geom(after,rest2,visible))
     check(label+'/candidate/restore-no-forced-scroll',p.evaluate('__forced.length===0'))
   else:
    check(label+'/candidate/safe-veto',after['clear1']['h']==before['clear1']['h'] and stat['scrollY']==y0)
   check(label+'/candidate/restore-no-reentry',p.evaluate('__terminalQueries===1 && __forced.length===0'))
   physical(p,label,'realButton','__fixtureShareCount');physical(p,label,'purchase','__fixturePurchaseCount')
   # Lens off reconstructs document; no candidate JS is re-injected.
   p.reload(wait_until='load');settle(p)
   restored=snap(p,ids);check(label+'/candidate/reload-restore',restored['clear1']['h']==before['clear1']['h'] and restored['clear1']['style']==before['clear1']['style'] and ('late' not in ids or restored['late']['h']==before['late']['h']))
  finally:ctx.close()
 if name=='below':check(label+'/candidate/improvement-over-2140',sum(results['candidate'][i]['h']==0 for i in ('clear1','late'))>sum(results['legacy'][i]['h']==0 for i in ('clear1','late')))
try:
 assert importlib.metadata.version('playwright')=='1.62.0' and platform.machine()=='x86_64'
 with sync_playwright() as pw:
  assert Path(pw.chromium.executable_path).is_file();b=pw.chromium.launch(headless=True,args=['--disable-background-networking','--disable-component-update','--disable-sync','--no-first-run','--disable-dev-shm-usage']);R['browser']=b.version
  for w,h in [(390,800),(900,900)]:
   for n in CASES:
    try:case(b,w,h,n)
    except Exception as e:R['errors'].append(f'{w}x{h}/{n}: {type(e).__name__}: {e}')
  b.close()
except Exception as e:R['errors'].append(type(e).__name__)
finally:
 check('no-public-request',R['external_requests']==0)
 R['pass']=bool(R['browser']) and not R['errors'] and all(x['pass'] for x in R['checks'])
 (OUT/'result.json').write_text(json.dumps(R,sort_keys=True,indent=2)+'\n');print(json.dumps({'browser':R['browser'],'checks':len(R['checks']),'failures':[x for x in R['checks'] if not x['pass']],'errors':R['errors'],'pass':R['pass']},indent=2))
sys.exit(0 if R['pass'] else 1)
