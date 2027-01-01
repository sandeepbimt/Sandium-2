import json, hashlib, os, sys, platform, importlib.metadata
from pathlib import Path
from playwright.sync_api import sync_playwright
D=Path(__file__).resolve().parent
OUT=Path('spc-owned-acquisition-report');OUT.mkdir(exist_ok=True)
ORIGIN='http://127.0.0.1:8765'
MODULES=['discovery.mjs','qualification.mjs','owned-transaction.mjs']
R={'schema':'owned-acquisition-transaction-v1','protected_only_owned_fixture':True,'browser':None,'checks':[],'errors':[],'external_requests':0,'hashes':{n:hashlib.sha256((D/n).read_bytes()).hexdigest() for n in MODULES}}
TEXT='This is helpful article reading text with ordinary sentences and meaningful content. The reader should never lose this text or its layout when an optional promotion disappears.'
def p(i):return f'<p id="read{i}">{TEXT}</p>'
START='''<!doctype html><html><head><meta charset="utf-8"><style>body{margin:0;font:16px sans-serif}main{width:90%;margin:auto}p{line-height:1.5}button{min-height:36px}#aboveGap{height:1200px}#fixed{position:fixed;z-index:1000;background:#eee;width:240px;height:56px;display:flex;align-items:center;justify-content:center}a{color:#145}html{scroll-behavior:auto}</style></head><body><header><nav><a id="headerapp" href="https://play.google.com/store/apps/details?id=fixture.example">Get app</a><button id="search" onclick="window.searchCount++">Search</button></nav></header><main><article><h1 id="title">Genuine article</h1><button id="share" onclick="window.shareCount++">Share</button><script>window.searchCount=0;window.shareCount=0;window.formCount=0;</script>'''
END='</article></main></body></html>'
APP='<p id="app"><a href="https://play.google.com/store/apps/details?id=fixture.example">Get our app</a></p>'
CHANNEL='<p id="channel"><a href="https://www.whatsapp.com/channel/fixture">Follow our WhatsApp channel</a></p>'
MIXED='<p id="mixed">Read this important article context before you decide. <a href="https://play.google.com/store/apps/details?id=fixture.example">Get app</a></p>'
FORM='<form id="form"><label>Reader email <input id="email"></label><button id="submit" type="button" onclick="window.formCount++">Submit</button><a href="https://play.google.com/store/apps/details?id=fixture.example">Get app</a></form>'
UNKNOWN='<p id="unknown"><a href="/read-more">Get app</a></p>'
FIXED='<a id="fixed" href="/newsletter/subscribe">Subscribe to our newsletter</a>'
CASES={
 'below':START+p(1)+p(2)+'<div id="aboveGap"></div>'+APP+CHANNEL+MIXED+FORM+UNKNOWN+p(3)+p(4)+END,
 'visible':START+p(1)+APP+p(2)+p(3)+'<div id="aboveGap"></div>'+END,
 'fixed':START+p(1)+p(2)+p(3)+FIXED+'<div id="aboveGap"></div>'+END,
 'nonsemantic-below':(START+p(1)+p(2)+'<div id="aboveGap"></div>'+APP+CHANNEL+MIXED+FORM+UNKNOWN+p(3)+p(4)+END).replace('<main><article>','<article><p>Short unrelated module.</p></article><div id="story" style="width:90%;margin:auto">').replace('</article></main>','</div>')
}
def check(n,v,**d):R['checks'].append({'name':n,'pass':bool(v),**d})
def snap(page,ids):return page.evaluate('''ids=>Object.fromEntries(ids.map(id=>{const e=document.getElementById(id),r=e.getBoundingClientRect(),s=getComputedStyle(e),x=(Math.max(0,r.left)+Math.min(innerWidth,r.right))/2,y=(Math.max(0,r.top)+Math.min(innerHeight,r.bottom))/2,hit=r.bottom>0&&r.top<innerHeight&&e.contains(document.elementFromPoint(x,y));return [id,{x:r.x,y:r.y,w:r.width,h:r.height,display:s.display,style:e.getAttribute('style'),hit,text:e.textContent}]}))''',ids)
def same_geom(a,b,ids):return all(all(abs(a[i][k]-b[i][k])<=1 for k in ['x','y','w','h']) and a[i]['text']==b[i]['text'] and a[i]['display']==b[i]['display'] for i in ids)
def run(br,w,h,name):
 label=f'{w}x{h}/{name}';ctx=br.new_context(viewport={'width':w,'height':h},service_workers='block')
 def route(rt):
  u=rt.request.url
  if u==ORIGIN+'/fixture':rt.fulfill(status=200,content_type='text/html',body=CASES[name])
  elif u in [ORIGIN+'/'+i for i in MODULES]:rt.fulfill(status=200,content_type='text/javascript',body=(D/u.rsplit('/',1)[-1]).read_text())
  else:
   if not u.startswith(ORIGIN+'/'):R['external_requests']+=1
   rt.abort()
 ctx.route('**/*',route);page=ctx.new_page();page.on('pageerror',lambda e:R['errors'].append(str(e)));page.goto(ORIGIN+'/fixture',wait_until='load')
 try:
  if name=='fixed':
   # Controlled fixture positions the optional overlay exactly over a visible reading paragraph.
   page.evaluate("""()=>{const p=document.getElementById('read2').getBoundingClientRect(),e=document.getElementById('fixed');e.style.left=(p.left+p.width/2-120)+'px';e.style.top=(p.top+p.height/2-28)+'px';}""")
  ids=page.evaluate("[...document.querySelectorAll('[id]')].map(x=>x.id)");before=snap(page,ids)
  y0=page.evaluate('scrollY')
  baseline=['title','read1','read2','search','share']
  page.evaluate(f"async()=>{{const m=await import('{ORIGIN}/owned-transaction.mjs');window.__tx=m.createOwnedAcquisitionTransaction(document);}}")
  out=page.evaluate('__tx.scan()');page.wait_for_timeout(60);after=snap(page,ids)
  check(label+'/reading-controls-geometry',same_geom(before,after,baseline) and page.evaluate('scrollY')==y0)
  check(label+'/header-app-preserved',before['headerapp']==after['headerapp'])
  if name in ('below','nonsemantic-below'):
   check(label+'/two-below-collapse',out['committed']==2 and after['app']['h']==0 and after['channel']['h']==0,trace=out)
   check(label+'/protected-mixed-form-unknown',all(before[x]['h']==after[x]['h'] and before[x]['display']==after[x]['display'] and before[x]['text']==after[x]['text'] for x in ['mixed','form','email','submit','unknown']))
   page.evaluate("document.querySelector('#app').appendChild(document.createTextNode(' New real information'))");page.wait_for_timeout(50);mut=snap(page,ids)
   check(label+'/hydration-restore',mut['app']['h']>0 and 'New real information' in mut['app']['text'] and mut['channel']['h']==0)
  elif name=='visible':
   check(label+'/visible-owner-preserve',out['committed']==0 and before['app']==after['app'],trace=out)
  else:
   check(label+'/fixed-reading-hit',before['read2']['hit']==False and after['read2']['hit']==True and out['committed']==1 and after['fixed']['h']==0,trace=out)
  for n,c in [('search','searchCount'),('share','shareCount')]+([('submit','formCount')] if name in ('below','nonsemantic-below') else []):
   page.locator('#'+n).scroll_into_view_if_needed();v=page.evaluate(c);page.locator('#'+n).click(timeout=2000);check(label+'/physical-'+n,page.evaluate(c)==v+1)
  page.evaluate('__tx.stop()');page.wait_for_timeout(50);restored=snap(page,ids)
  owners={'below':['app','channel'],'nonsemantic-below':['app','channel'],'visible':['app'],'fixed':['fixed']}[name]
  check(label+'/stop-restore',all(restored[n]['display']==before[n]['display'] and restored[n]['style']==before[n]['style'] and restored[n]['h']>=before[n]['h'] for n in owners))
 finally:ctx.close()
try:
 assert importlib.metadata.version('playwright')=='1.62.0' and platform.machine()=='x86_64'
 with sync_playwright() as p:
  assert Path(p.chromium.executable_path).is_file()
  b=p.chromium.launch(headless=True,args=['--disable-background-networking','--disable-component-update','--disable-sync','--no-first-run','--disable-dev-shm-usage']);R['browser']=b.version
  for w,h in [(390,800),(900,900)]:
   for n in CASES:
    try:run(b,w,h,n)
    except Exception as e:R['errors'].append(f'{w}x{h}/{n}: {type(e).__name__}: {e}')
  b.close()
except Exception as e:R['errors'].append(type(e).__name__)
finally:
 check('no-external-requests',R['external_requests']==0)
 R['pass']=bool(R['browser']) and not R['errors'] and all(c['pass'] for c in R['checks'])
 (OUT/'result.json').write_text(json.dumps(R,indent=2,sort_keys=True)+'\n')
 print(json.dumps({'browser':R['browser'],'checks':len(R['checks']),'failed':[x for x in R['checks'] if not x['pass']],'errors':R['errors'],'pass':R['pass']},indent=2))
sys.exit(0 if R['pass'] else 1)
