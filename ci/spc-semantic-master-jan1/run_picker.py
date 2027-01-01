from pathlib import Path
from playwright.sync_api import sync_playwright
import json,hashlib,re,os,importlib.metadata
D=Path(__file__).resolve().parent
n='chrome/renderer/raws_element_picker_donor.h'
picker=(D/'picker-extracted.js').read_text()
engine=(D/'post-master-renderer-js.js').read_text()
prior=(D/'prior-master-engine.js').read_text()
css=(D/'master_engine.css').read_text()
ORIGIN='http://127.0.0.1:8765'
external=[]
def owned_page(browser,html):
 context=browser.new_context(viewport={'width':390,'height':780},service_workers='block')
 def route(rt):
  if rt.request.url==ORIGIN+'/fixture':rt.fulfill(status=200,content_type='text/html',body=html)
  else:
   if not rt.request.url.startswith(ORIGIN+'/'):external.append(rt.request.url)
   rt.abort()
 context.route('**/*',route);page=context.new_page();page.goto(ORIGIN+'/fixture',wait_until='load');return page
selector_ie='#fixedMenu > div:nth-child(2) > div:nth-child(2) > a:nth-child(1)'
selector_nd=':root > body:nth-child(2) > footer:nth-child(14) > div:nth-child(1)'
def markup(app=True,share=True,protected=False):
 # Deliberate structural lookalikes only. No claim these are the actual
 # site elements or their real content; the user's screenshot supplied paths.
 a='<a href="https://play.google.com/store/apps/details?id=example" style="display:block;padding:12px;background:#eee">Get App</a>' if app else '<a href="/menu" style="display:block;padding:12px;background:#eee">Read article</a>'
 if protected:a='<a href="https://play.google.com/store/apps/details?id=example" aria-current="page" style="display:block;padding:12px;background:#eee">Get App</a>'
 f='<a href="https://www.facebook.com/sharer/sharer.php?u=https://example.test">Share on Facebook</a> <a href="https://api.whatsapp.com/send?text=example">Share via WhatsApp</a>' if share else '<a href="/about">About us</a> <a href="/contact">Contact</a> Copyright 2027'
 blocks='<div id="fixedMenu" style="position:fixed;top:6px;left:5px;width:210px"><div></div><div><div></div><div>'+a+'</div></div></div>'
 blocks+='<div style="height:15px"></div>'*12
 return '<html><head><meta name=viewport content="width=device-width"></head><body>'+blocks+'<footer style="position:fixed;bottom:6px;left:5px;width:240px"><div style="background:#ddd;padding:23px;min-height:60px">'+f+'</div></footer></body></html>'
def cdp(p):
 s=p.context.new_cdp_session(p);s.send('Page.enable');f=s.send('Page.getFrameTree')['frameTree']['frame']['id'];ctx=s.send('Page.createIsolatedWorld',{'frameId':f,'worldName':'sandium-test','grantUniveralAccess':False})['executionContextId']
 def ev(x):
  r=s.send('Runtime.evaluate',{'expression':x,'contextId':ctx,'returnByValue':True,'awaitPromise':True})
  if 'exceptionDetails' in r:raise RuntimeError(str(r['exceptionDetails']))
  return r['result'].get('value')
 return ev
def click(p,selector,edge=False):
 b=p.locator(selector).bounding_box();assert b,selector
 x=b['x']+(5 if edge else b['width']/2);y=b['y']+(5 if edge else b['height']/2)
 p.mouse.click(x,y)
def read(ev):return ev('globalThis.__rawsReadElementPicker()')
cases=[]
with sync_playwright() as q:
 assert importlib.metadata.version('playwright')=='1.62.0'
 browser=q.chromium.launch(headless=True,args=['--disable-background-networking','--disable-component-update','--disable-sync','--no-first-run','--disable-dev-shm-usage'])
 assert browser.version.startswith('151.'),browser.version
 for app,share,protected in [(True,True,False),(False,False,False),(True,False,True)]:
  p=owned_page(browser,markup(app,share,protected));ev=cdp(p);assert ev(picker) is True
  assert p.locator(selector_ie).count()==p.locator(selector_nd).count()==1
  click(p,selector_ie);click(p,selector_nd,edge=True)
  expected_ie=('!2:' if app and not protected else '')+selector_ie
  expected_nd=('!3:' if share else '')+selector_nd
  got=read(ev);assert got==expected_ie+'\n'+expected_nd,(got,expected_ie,expected_nd)
  state=ev('globalThis.__rawsWatchElementPicker(0)');assert state[1].endswith(got),state
  ev('globalThis.__rawsEditElementPicker(false)');assert read(ev)==got
  ev('globalThis.__rawsEditElementPicker(true)');assert read(ev)==expected_ie
  # Mutating semantic evidence on the same selected identity can only
  # downgrade to site-only. Explicit current site selection remains intact.
  p.locator(selector_ie).evaluate("(e)=>{e.href='https://example.test/menu';e.textContent='Ordinary navigation';}")
  assert read(ev)==selector_ie
  ev('globalThis.__rawsCancelElementPicker()');assert ev('typeof globalThis.__rawsReadElementPicker')=='undefined'
  cases.append({'shape':'IE-like positional anchor, NDTV-like positional footer div','app':app,'share':share,'protected':protected,'wire':got,'preview_undo_cancel_downgrade_verified':True})
  p.context.close()
 # Destination independent ordinary qualification; unknown ID/class dock
 # with two actual distinct share routes. A legitimate footer lookalike
 # must not be hidden by the learned type.
 def dest(share):
  body='<main><article><h1>Public community article</h1>'+('<p>Our independent local reporter explained the plans for the community project and the dates when public services become available.</p>'*15)+'</article></main>'
  links='<a href="https://www.facebook.com/sharer/sharer.php?u=https://example.test">Share on Facebook</a><a href="https://api.whatsapp.com/send?text=example">Share via WhatsApp</a>' if share else '<a href="/about">About us</a><a href="/contact">Contact</a>'
  return '<html><head><meta name=viewport content="width=device-width"><style>body{margin:0;font:16px/1.5 sans-serif}article{padding:10px}p{min-height:70px}aside{position:fixed;right:0;top:170px;width:88px;height:140px;background:#eee;padding:5px;box-sizing:border-box}aside a{display:block;font-size:12px;padding:3px}</style></head><body>'+body+'<aside>'+links+'</aside></body></html>'
 for share,mask,program in [(True,0,prior),(True,0,engine),(True,8,engine),(False,8,engine)]:
  p=owned_page(browser,dest(share));p.add_style_tag(content=css);ev=cdp(p)
  ev('('+program+')("0123456789abcdef0123456789abcdef",'+str(mask)+')')
  p.wait_for_timeout(1700)
  marker=p.locator('aside').get_attribute('data-sandium-page-cleanup-v1')
  expected=share and bool(mask)
  assert bool(marker)==expected,(share,mask,marker)
  hidden=p.locator('aside').evaluate("e=>getComputedStyle(e).display==='none'||getComputedStyle(e).visibility==='hidden'")
  assert hidden==expected,(share,mask,hidden)
  assert p.locator('article p').count()==15
  cases.append({'destination_share':share,'master_mask':mask,'expected_marker':expected,'actual_marker':marker,'actual_hidden':hidden,'protected_articles':15,'prior_2150_baseline':program==prior})
  p.context.close()
 version=browser.version;browser.close()
assert not external,external
report=Path(os.environ.get('SPC_TEST_REPORT',str(D)));report.mkdir(parents=True,exist_ok=True)
(report/'host-picker-receipt.json').write_text(json.dumps({'fixtures':cases,'host_only':True,'browser':version,'actual_site_element_content_unknown':True,'native_browser_commit_not_exercised':True,'external_requests':len(external),'css_origin_surrogate':'author','picker_sha256':hashlib.sha256(picker.encode()).hexdigest(),'engine_sha256':hashlib.sha256(engine.encode()).hexdigest()},indent=2)+'\n')
print('PASS owned real Chromium picker/destination host cases; native browser commit not exercised')
