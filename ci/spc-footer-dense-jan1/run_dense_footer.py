"""Independent synthetic utility footer proof. Physical browser clicks only, no public requests."""
from pathlib import Path
import argparse,hashlib,json,platform,importlib.metadata,sys
from playwright.sync_api import sync_playwright
D=Path(__file__).resolve().parent
P=argparse.ArgumentParser();P.add_argument('--cases',type=Path,required=True);P.add_argument('--base-js',type=Path,required=True);P.add_argument('--candidate-js',type=Path,required=True);P.add_argument('--candidate-sha256',required=True);P.add_argument('--css',type=Path,required=True);P.add_argument('--mask',type=int,required=True);P.add_argument('--shard-index',type=int,default=0);P.add_argument('--shard-count',type=int,default=1);P.add_argument('--out',type=Path,required=True);a=P.parse_args()
H=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert H(a.cases)=='a6bcb36ce64351780b6f68420696b0db9c2ec0bbed43d700ca08eb22e87e97be'
assert H(a.base_js)=='830a2411c00a41ee308e79688cbecc3dffe77ee01b74d12881d845adf2c6d2a2'
assert H(a.candidate_js)==a.candidate_sha256 and a.mask in (0,510) and 0<=a.shard_index<a.shard_count
assert H(a.css)=='812e1e208b653e98b4c7232213db98c3545dbc18556b7a1671f29f190dda2291'
M=json.loads(a.cases.read_text());CSS=a.css.read_text();BASE=a.base_js.read_text();JS=a.candidate_js.read_text();ORIGIN='http://127.0.0.1:8765';NONCE='0123456789abcdef0123456789abcdef'
R={'schema':'spc-dense-footer-independent-owned-v1','mask':a.mask,'browser':None,'external_requests':0,'errors':[],'pages':[],'candidate_sha256':H(a.candidate_js),'base_sha256':H(a.base_js),'manifest_sha256':H(a.cases),'css_sha256':H(a.css),'shard_index':a.shard_index,'shard_count':a.shard_count}
def snap(p,c):
 return p.evaluate("""({ids})=>{const x=document.getElementById('x'),out={};for(const id of ids){const e=document.getElementById(id);if(!e){out[id]=null;continue;}const b=e.getBoundingClientRect(),s=getComputedStyle(e),l=Math.max(b.left,0),r=Math.min(b.right,innerWidth),t=Math.max(b.top,0),bt=Math.min(b.bottom,innerHeight);let point=null,hit=null,blocked=false;if(r-l>1&&bt-t>1){point=[(l+r)/2,(t+bt)/2];const h=document.elementFromPoint(...point);hit=h===e||e.contains(h);blocked=h===x||x.contains(h);}out[id]={x:b.x,y:b.y,w:b.width,h:b.height,position:s.position,display:s.display,visibility:s.visibility,style:e.getAttribute('style'),text:e.textContent,href:e.getAttribute('href'),hit,blocked,point,role:e.getAttribute('role'),marks:[...e.attributes].filter(a=>a.name.includes('sandium')).map(a=>a.name)}}const w=document.createTreeWalker(x,NodeFilter.SHOW_ALL);let n,total=0,white=0,meaning=0,whiteChars=0,rawChars=0,meaningChars=0;while(n=w.nextNode()){total++;if(n.nodeType===Node.TEXT_NODE){rawChars+=n.nodeValue.length;if(!n.nodeValue.trim()){white++;whiteChars+=n.nodeValue.length;}else{meaning++;meaningChars+=n.nodeValue.trim().length;}}else meaning++;}return {nodes:out,scrollY,route:location.pathname,shape:{total_descendant_nodes:total,whitespace_only:white,meaningful_nodes:meaning,real_links:x.querySelectorAll('a[href]').length,whitespace_codepoints:whiteChars},rawChars,meaningChars,viewport:[innerWidth,innerHeight]};}""",{'ids':['x','t']+[f'r{i}' for i in range(1,10)]+c['protected']+['author-action']})
def settle(p,ms=100):p.wait_for_timeout(ms);p.evaluate('()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')
def setup(p,c):
 p.evaluate("""ids=>{window.__footerClicks={};for(const id of ids){const e=document.getElementById(id);if(!e)continue;e.addEventListener('click',ev=>{window.__footerClicks[id]=(window.__footerClicks[id]||0)+1;if(e.matches('a[href],button'))ev.preventDefault()});}scrollTo(0,0);}""",c['protected'])
 if c['initial_location']=='obstruct':
  p.evaluate("""()=>{const x=document.getElementById('x'),e=document.getElementById('r8');const b=e.getBoundingClientRect();scrollTo(0,Math.max(0,scrollY+b.top+b.height/2-(innerHeight-x.getBoundingClientRect().height/2)));}""")
 settle(p)
def click(p,ids):
 out={}
 for id in ids:
  try:
   e=p.locator('#'+id);e.scroll_into_view_if_needed(timeout=1800);start=p.evaluate('i=>window.__footerClicks[i]||0',id);e.click(timeout=1800);end=p.evaluate('i=>window.__footerClicks[i]||0',id)
   out[id]='pass' if end==start+1 else 'no-event'
   if id=='f1':
    if e.evaluate("e=>e.matches('select')"):e.select_option(label='Hindi');out[id]='pass' if e.input_value()=='Hindi' else 'value-failed'
    elif e.evaluate("e=>e.matches('textarea')"):e.fill('owned fixture revised preference');out[id]='pass' if e.input_value()=='owned fixture revised preference' else 'value-failed'
  except Exception:out[id]='not-reachable'
 return out
def equal_geometry(x,y,keys=('x','y','w','h')):return bool(x and y and all(abs(x[k]-y[k])<=1.1 for k in keys))
def obstruction(s,c):return [i for i in ['t']+[f'r{i}' for i in range(1,10)] if s['nodes'][i] and s['nodes'][i]['point'] is not None and s['nodes'][i]['blocked'] and s['nodes'][i]['hit'] is False]
def protected(b,a,c):
 bad=[];B=b['nodes'];A=a['nodes']
 for i in ['t']+[f'r{i}' for i in range(1,10)]+c['protected']:
  x=B[i];y=A[i]
  if not x or not y or any(x[k]!=y[k] for k in ['text','href','visibility','display']) or not equal_geometry(x,y,('w','h')):
   bad.append(i)
  elif i not in c['all_links_to_preserve'] and x['hit'] is True and y['point'] is not None and y['hit'] is not True:bad.append(i+':hit')
 if not equal_geometry(B[c['reading_anchor']],A[c['reading_anchor']]):bad.append('anchor')
 return bad
def author_lifecycle(p,c):
 p.evaluate("""()=>{let x=document.getElementById('x');x.style.setProperty('background-color','rgb(221, 212, 202)');}""");settle(p,350);interim=snap(p,c)
 p.evaluate("""()=>{const x=document.getElementById('x');function paintAccount(){x.setAttribute('role','navigation');x.setAttribute('aria-label','Account navigation');let b=document.getElementById('author-action');if(!b){b=document.createElement('button');b.id='author-action';b.type='button';b.textContent='Account settings';b.addEventListener('click',()=>window.__footerClicks['author-action']=(window.__footerClicks['author-action']||0)+1);x.append(b);}}function paintArticle(){x.removeAttribute('role');x.removeAttribute('aria-label');document.getElementById('author-action')?.remove();}window.addEventListener('popstate',()=>location.pathname==='/fixture'?paintArticle():paintAccount());history.pushState({account:true},'', '/account/settings');paintAccount();history.replaceState({account:true,updated:true},'', '/account/settings?view=preferences');}""")
 settle(p,650);forward=snap(p,c);fclick=click(p,c['all_links_to_preserve']+['author-action']);color=lambda:p.locator('#x').evaluate("e=>e.style.getPropertyValue('background-color')")
 first=color();p.evaluate('()=>history.back()');p.wait_for_url(ORIGIN+'/fixture',timeout=3000);settle(p,400);back=snap(p,c);bclick=click(p,c['all_links_to_preserve']);second=color()
 p.evaluate('()=>history.forward()');p.wait_for_url(ORIGIN+'/account/settings?view=preferences',timeout=3000);settle(p,400);again=snap(p,c);aclick=click(p,c['all_links_to_preserve']+['author-action']);third=color()
 return {'interim':interim,'account':forward,'back':back,'forward':again,'account_clicks':fclick,'back_clicks':bclick,'forward_clicks':aclick,'color_preserved':all(x=='rgb(221, 212, 202)' for x in (first,second,third))}
def context(browser,c,w,h,script):
 ctx=browser.new_context(viewport={'width':w,'height':h},service_workers='block');url=ORIGIN+c['initial_route'];err=[]
 def route(rt):
  if rt.request.url==url:rt.fulfill(status=200,content_type='text/html',body=c['html'])
  else:
   if not rt.request.url.startswith(ORIGIN+'/'):R['external_requests']+=1
   rt.abort()
 ctx.route('**/*',route);p=ctx.new_page();p.on('pageerror',lambda e:err.append(str(e)))
 try:
  assert hashlib.sha256(c['html'].encode()).hexdigest()==c['html_sha256']
  p.goto(url,wait_until='load');setup(p,c);before=snap(p,c)
  if script:
   p.add_style_tag(content=CSS);p.evaluate(script+f'("{NONCE}",{a.mask})');settle(p,4000)
  after=snap(p,c);clicks=click(p,c['protected']);life=None
  if script and c.get('lifecycle') and after['nodes']['x']['position']=='static':life=author_lifecycle(p,c)
  restored=None
  if script:
   p.goto(url,wait_until='load');setup(p,c);restored=snap(p,c)
  return {'before':before,'after':after,'clicks':clicks,'lifecycle':life,'restored':restored,'page_errors':err}
 finally:ctx.close()
def judge(c,baseline,z):
 b=z['before'];v=z['after'];B=b['nodes']['x'];A=v['nodes']['x'];bs=baseline['before'];expected_obs=c['initial_location']=='obstruct'
 rows=obstruction(b,c);wrong=protected(b,v,c);checks={'owned-shape-exact':b['shape']==c['expected_shape'],'same-baseline-shape':bs['shape']==b['shape'] and equal_geometry(bs['nodes']['x'],B),'initial-obstruction-verified':bool(rows) if expected_obs else not rows and b['nodes'][c['reading_anchor']]['hit'] is True,'all-links-baseline-reachable':all(baseline['clicks'].get(i)=='pass' for i in c['all_links_to_preserve']),'all-links-candidate-reachable':all(z['clicks'].get(i)=='pass' for i in c['all_links_to_preserve']),'all-protected-actions-retained':all(z['clicks'].get(i)=='pass' for i,x in baseline['clicks'].items() if x=='pass'),'ordinary-content-geometry':not wrong,'no-page-error':not z['page_errors'] and not baseline['page_errors']}
 if c['id'] in ('dense01','dense02'):checks['whitespace-budget-witness']=b['rawChars']>2800 and b['meaningChars']<2800
 if c['expected']=='defloat':
  checks['defloat-only']=A['position']=='static' and A['h']>0 and A['w']>0 and A['text']==B['text'] and A['visibility']==B['visibility']
  checks['reading-hit-restored']=bool(rows) and all(v['nodes'][r]['hit'] is True for r in rows)
  life=z.get('lifecycle');checks['author-and-spa-functional-reuse-restored']=bool(life and life['color_preserved'] and all(life[k]['nodes']['x']['position']=='fixed' and life[k]['nodes']['x']['visibility']=='visible' for k in ('account','forward')) and all(all(x=='pass' for x in life[k].values()) for k in ('account_clicks','back_clicks','forward_clicks')))
 else:checks['protected-owner-retained']=equal_geometry(B,A) and all(B[k]==A[k] for k in ('position','display','visibility','text','style','role'))
 restored=z['restored'];r=restored['nodes']['x']
 checks['reload-only-owned-effects-restored']=equal_geometry(B,r) and all(B[k]==r[k] for k in ('position','display','visibility','text','style','role')) and not r['marks']
 return {'checks':checks,'protected_failures':wrong,'obstructed_baseline_rows':rows,'pass':all(checks.values())}
cases=[(w,h,c) for w,h in M['viewports'] for c in M['cases']];cases=[x for i,x in enumerate(cases) if i%a.shard_count==a.shard_index];R['expected_total']=len(cases)
def persist():
 a.out.parent.mkdir(parents=True,exist_ok=True);p=a.out.with_suffix('.tmp');p.write_text(json.dumps(R,indent=2)+'\n');p.replace(a.out)
try:
 assert platform.machine()=='x86_64' and importlib.metadata.version('playwright')=='1.62.0'
 with sync_playwright() as pw:
  br=pw.chromium.launch(headless=True,args=['--disable-background-networking','--disable-component-update','--disable-sync','--no-first-run','--disable-dev-shm-usage']);R['browser']=br.version
  assert R['browser']=='151.0.7922.34'
  for w,h,c in cases:
   try:
    baseline=context(br,c,w,h,None);base=context(br,c,w,h,BASE);cand=context(br,c,w,h,JS)
    R['pages'].append({'id':c['id'],'viewport':[w,h],'expect':c['expected'],'baseline':baseline,'base':base,'candidate':cand,'base_judgment':judge(c,baseline,base),'candidate_judgment':judge(c,baseline,cand)})
   except Exception as e:R['errors'].append({'id':c['id'],'viewport':[w,h],'error':str(e)})
   persist()
  br.close()
except Exception as e:R['errors'].append({'stage':'launch','error':str(e)})
finally:
 R['pass']=not R['errors'] and R['external_requests']==0 and len(R['pages'])==len(cases) and all(x['candidate_judgment']['pass'] for x in R['pages'])
 R['counts']={'baseline_physical':sum(sum(v=='pass' for v in x['baseline']['clicks'].values()) for x in R['pages']),'candidate_physical':sum(sum(v=='pass' for v in x['candidate']['clicks'].values()) for x in R['pages']),'base_physical':sum(sum(v=='pass' for v in x['base']['clicks'].values()) for x in R['pages']),'base_pass':sum(x['base_judgment']['pass'] for x in R['pages']),'candidate_pass':sum(x['candidate_judgment']['pass'] for x in R['pages'])};persist()
 print(json.dumps({'counts':R['counts'],'pass':R['pass'],'errors':R['errors']}))
sys.exit(0 if R['pass'] else 1)
