"""Run exact full CSS+JS against fresh owned fixtures. No navigation to external sites."""
import argparse,hashlib,json,os,sys,platform,importlib.metadata
from pathlib import Path
from playwright.sync_api import sync_playwright
D=Path(__file__).resolve().parent
F=D/'extension-cases.json'; EXPECTED='b55e144ae8e9355eaf2633620325dc510c9630f2cc68398512c9598a0ed6f5eb'
assert hashlib.sha256(F.read_bytes()).hexdigest()==EXPECTED
M=json.loads(F.read_text())
ORIGIN='http://127.0.0.1:8765'; URL=ORIGIN+'/fixture'
SH=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
p=argparse.ArgumentParser();p.add_argument('--js',type=Path,required=True);p.add_argument('--css',type=Path,required=True);p.add_argument('--old-js',type=Path,required=True);p.add_argument('--candidate-sha256',required=True);p.add_argument('--shard-index',type=int,default=0);p.add_argument('--shard-count',type=int,default=1);p.add_argument('--chromium',type=Path);p.add_argument('--out',type=Path,required=True);p.add_argument('--mask',type=int,default=0);p.add_argument('--settle-ms',type=int,default=4000);p.add_argument('--require-extension',action='store_true');a=p.parse_args()
JS=a.js.read_text();OLD=a.old_js.read_text();CSS=a.css.read_text();NONCE=M['nonce'];assert 0<=a.shard_index<a.shard_count;assert a.mask in (0,510);assert len(a.candidate_sha256)==64 and SH(a.js)==a.candidate_sha256;assert SH(a.old_js)=='65c82f8de2591e7fbcea5a7f66f3b7cce296a789a5eb245f336fd048bed8ecc0';assert SH(a.css)=='812e1e208b653e98b4c7232213db98c3545dbc18556b7a1671f29f190dda2291'
R={'schema':'spc-independent-owned-extension-results-v1','manifest_sha256':EXPECTED,'js_sha256':SH(a.js),'old_js_sha256':SH(a.old_js),'css_sha256':SH(a.css),'mask':a.mask,'shard_index':a.shard_index,'shard_count':a.shard_count,'expected_total':0,'browser':None,'external_requests':0,'pages':[],'errors':[]}
def wait(page,ms=50):page.wait_for_timeout(ms);page.evaluate('()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')
def setup(page,c):
    page.evaluate('()=>scrollTo(0,0)')
    click_ids=list(c['protected']);
    if c['expected']=='keep' and page.locator('#x').evaluate("e=>e.matches('a[href],button,input,select,textarea')") and 'x' not in click_ids:click_ids.append('x')
    page.evaluate("""ids=>{window.__fixtureClicks={}; for(const id of ids){const e=document.getElementById(id);if(!e)continue;e.addEventListener('click',ev=>{window.__fixtureClicks[id]=(window.__fixtureClicks[id]||0)+1;if(e.matches('a[href],button'))ev.preventDefault();});}}""",click_ids)
    # Controlled fixture places optional fixed target over a real reading anchor before scoring.
    # No engine classifier is involved in setup.
    if c['location']=='fixed':
        page.evaluate("""()=>{const e=document.getElementById('x'),p=document.getElementById('r2');let r=p.getBoundingClientRect();scrollTo(0,Math.max(0,scrollY+r.top-160));r=p.getBoundingClientRect();e.style.top=(r.top+r.height/2-e.getBoundingClientRect().height/2)+'px';}""")
    elif c['location']=='footer-obstruct':
        page.evaluate("""()=>{const e=document.getElementById('x'),p=document.getElementById('r8');let r=p.getBoundingClientRect(),h=e.getBoundingClientRect().height;scrollTo(0,Math.max(0,scrollY+r.top+r.height/2-(innerHeight-h/2)));}""")
    wait(page,100)
def snapshot(page,c):
    ids=list(dict.fromkeys(['x','t',c['reading_anchor']]+[f'r{i}' for i in range(1,10)]+c['protected']+c['links_to_preserve']))
    return page.evaluate("""({ids,anchor})=>{let out={};for(const id of ids){const e=document.getElementById(id);if(!e){out[id]=null;continue;}let r=e.getBoundingClientRect(),s=getComputedStyle(e);const l=Math.max(r.left,0),rr=Math.min(r.right,innerWidth),t=Math.max(r.top,0),b=Math.min(r.bottom,innerHeight);let point=null,hit=null,topTarget=false;if(rr-l>1&&b-t>1){point=[(l+rr)/2,(t+b)/2];const q=document.elementFromPoint(...point);hit=e===q||e.contains(q);const x=document.getElementById('x');topTarget=x===q||x.contains(q);}out[id]={tag:e.tagName,x:r.x,y:r.y,w:r.width,h:r.height,display:s.display,visibility:s.visibility,position:s.position,style:e.getAttribute('style'),href:e.getAttribute('href'),text:e.textContent,hit,topTarget,point,marks:[...e.attributes].filter(a=>a.name.includes('sandium')).map(a=>a.name)}}return{nodes:out,scrollY,docH:document.documentElement.scrollHeight,viewport:[innerWidth,innerHeight]};}""",{'ids':ids,'anchor':c['reading_anchor']})
def geom(a,b,keys=('x','y','w','h'),eps=1.1):
    return a is not None and b is not None and all(abs(a[k]-b[k])<=eps for k in keys)
def restore_document_equal(before,restored):
    x=before['nodes']['x'];r=restored['nodes']['x']
    if not x or not r or not geom(x,r,('x','w','h')):return False
    if not all(x[k]==r[k] for k in ['display','visibility','position','style','text','href']) or r['marks']:return False
    if x['position']=='fixed':return abs(x['y']-r['y'])<=1.1
    if x['position']=='sticky' and before['scrollY']!=restored['scrollY']:return False # no unproven geometric credit
    return abs((x['y']+before['scrollY'])-(r['y']+restored['scrollY']))<=1.1
def protected_state(before,after,c):
    B=before['nodes'];A=after['nodes']; bad=[]
    for i in ['t']+[f'r{i}' for i in range(1,10)]+c['protected']:
        x=B[i];y=A[i]
        if x is None or y is None or x['text']!=y['text'] or x['href']!=y['href'] or x['display']!=y['display'] or x['visibility']!=y['visibility'] or not geom(x,y,('w','h')):
            bad.append(i)
        elif x['hit'] is True and y['point'] is not None and y['hit'] is not True:bad.append(i+':hit')
    i=c['reading_anchor']
    if not geom(B[i],A[i]):bad.append('anchor:'+i)
    return bad
def click_controls(page,c):
    results={}
    ids=list(c['protected'])
    if c['expected']=='keep' and page.locator('#x').evaluate("e=>e.matches('a[href],button,input,select,textarea')") and 'x' not in ids:ids.append('x')
    for id in ids:
        e=page.locator('#'+id)
        try:
            if not e.count() or not e.is_visible():results[id]='not-visible';continue
            e.scroll_into_view_if_needed(timeout=1600)
            # Actual physical click; no force, dispatch or JS click.
            start=page.evaluate('i=>window.__fixtureClicks[i]||0',id)
            e.click(timeout=1600)
            end=page.evaluate('i=>window.__fixtureClicks[i]||0',id)
            results[id]='pass' if end==start+1 else 'no-click-event'
        except Exception:results[id]='obscured-or-unavailable'
    return results
def author_change(pg,c):
    # A real page author writes an unrelated authored background, then changes the optional deck
    # into functional navigation with a new action. No direct engine API or synthetic click.
    pg.evaluate("""()=>{const x=document.getElementById('x');x.style.setProperty('background-color','rgb(225, 213, 204)');}""")
    wait(pg,350)
    interim=snapshot(pg,c)
    pg.evaluate("""()=>{const x=document.getElementById('x');x.setAttribute('role','navigation');x.setAttribute('aria-label','Account navigation');const b=document.createElement('button');b.id='new-author-action';b.type='button';b.textContent='Account settings';b.onclick=()=>{window.__fixtureAuthorClicks=(window.__fixtureAuthorClicks||0)+1};x.append(b);}""")
    wait(pg,700)
    s=snapshot(pg,c);style=pg.locator('#x').evaluate("e=>e.style.getPropertyValue('background-color')")
    click='not-tested'
    try:
        loc=pg.locator('#new-author-action');loc.scroll_into_view_if_needed(timeout=1600);loc.click(timeout=1600)
        click='pass' if pg.evaluate('()=>window.__fixtureAuthorClicks===1') else 'no-click-event'
    except Exception:click='obscured-or-unavailable'
    linkclick=click_controls(pg,{**c,'protected':c['links_to_preserve']})
    return {'interim':interim,'after':s,'unrelated_style_retained':style=='rgb(225, 213, 204)','action_click':click,'links_clicks':linkclick}
def run_context(br,c,w,h,script=None,mutation_only=False):
    ctx=br.new_context(viewport={'width':w,'height':h},service_workers='block')
    def route(rt):
        if rt.request.url==URL:rt.fulfill(status=200,content_type='text/html',body=c['html'])
        else:
            if not rt.request.url.startswith(ORIGIN+'/'):R['external_requests']+=1
            rt.abort()
    ctx.route('**/*',route);pg=ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    try:
        assert hashlib.sha256(c['html'].encode()).hexdigest()==c['html_sha256']
        pg.goto(URL,wait_until='load');setup(pg,c);before=snapshot(pg,c)
        if script is not None:
            pg.add_style_tag(content=CSS)
            pg.evaluate(script+f'("{NONCE}",{a.mask})')
            wait(pg,a.settle_ms)
        after=snapshot(pg,c); target=after['nodes']['x']; mutated=None
        if mutation_only and c['mutation'] and c['expected']=='hide' and target['h']==0:
            pg.evaluate("""()=>document.getElementById('x').append(document.createTextNode(' This is new genuine factual reading information added by the publisher.'))""")
            wait(pg,300);mutated=snapshot(pg,c)
        clicks={} if mutation_only else click_controls(pg,c)
        author=None
        if script is not None and c.get('author_mutation') and target['position']=='static':
            author=author_change(pg,c)
        restore=None
        if script is not None and not mutation_only:
            pg.reload(wait_until='load');setup(pg,c);restore=snapshot(pg,c)
        return {'before':before,'after':after,'mutation':mutated,'clicks':clicks,'author_mutation':author,'restored':restore,'page_errors':errs}
    finally:ctx.close()
def judge(c,base,cand):
    B=base['before'];A=cand['after'];x=B['nodes']['x'];y=A['nodes']['x'];checks={}
    checks['nonempty-baseline']=x['w']>0 and x['h']>0 and x['display']!='none'
    checks['candidate-baseline-equal']=geom(x,cand['before']['nodes']['x']) and x['text']==cand['before']['nodes']['x']['text']
    checks['protected-geometry-text-hit']=not protected_state(cand['before'],A,c)
    checks['physical-controls']=all(cand['clicks'].get(k)=='pass' for k,v in base['clicks'].items() if v=='pass')
    # An unreachable baseline control is never credited as a passing click.
    checks['baseline-has-clickable']=any(v=='pass' for v in base['clicks'].values())
    if c['expected']=='hide':
        checks['target-owner-zero']=y['h']==0 and y['w']==0
        if c['location'] in ('fixed','footer-obstruct'):
            z=B['nodes'][c['reading_anchor']];t=A['nodes'][c['reading_anchor']]
            checks['real-obstruction-before']=z['topTarget'] is True and z['hit'] is False
            checks['real-hit-restored']=t['hit'] is True
        if c['mutation']:
            m=cand['mutation'];checks['mutation-owner-restored']=bool(m and m['nodes']['x']['h']>0 and 'new genuine factual reading' in m['nodes']['x']['text'])
    elif c['expected']=='keep':
        checks['protected-target-retained']=geom(x,y) and x['display']==y['display'] and x['visibility']==y['visibility'] and x['position']==y['position'] and x['text']==y['text'] and x['href']==y['href'] and (x['hit'] is not True or y['hit'] is True)
    else:
        checks['target-defloated-only']=y['position']=='static' and y['h']>0 and y['text']==x['text']
        checks['all-deck-links-retained']=all(A['nodes'][i] and A['nodes'][i]['href']==B['nodes'][i]['href'] and A['nodes'][i]['text']==B['nodes'][i]['text'] for i in c['links_to_preserve'])
        z=B['nodes'][c['reading_anchor']];t=A['nodes'][c['reading_anchor']]
        checks['real-obstruction-before']=z['topTarget'] is True and z['hit'] is False
        checks['real-hit-restored']=t['hit'] is True
    if c['location']=='no-overlap':
        z=B['nodes'][c['reading_anchor']]
        checks['actual-no-obstruction-before']=z['point'] is not None and z['hit'] is True and z['topTarget'] is False
    if c['expected']=='defloat':
        checks['all-link-physical-clicks']=all(base['clicks'].get(i)=='pass' and cand['clicks'].get(i)=='pass' for i in c['links_to_preserve'])
        z=cand.get('author_mutation')
        checks['author-mutation-restores-functional-fixed']=bool(z and z['after']['nodes']['x']['position']=='fixed' and z['after']['nodes']['x']['visibility']=='visible' and z['unrelated_style_retained'] and z['action_click']=='pass' and all(v=='pass' for v in z['links_clicks'].values()))
    restored=cand['restored']['nodes']['x']
    checks['normal-reload-restores']=restore_document_equal(B,cand['restored'])
    checks['no-page-errors']=not base['page_errors'] and not cand['page_errors']
    return checks
def persist():
    a.out.parent.mkdir(parents=True,exist_ok=True)
    tmp=a.out.with_suffix('.tmp');tmp.write_text(json.dumps(R,indent=2,ensure_ascii=False)+'\n');tmp.replace(a.out)
def totals():
    req=[x for x in R['pages'] if x['expect']=='keep' or a.require_extension]
    ext=[x for x in R['pages'] if x['expect']!='keep']
    old=[x for x in R['pages'] if x['old_pass']]
    hard=all(not x['protected_failures'] and x['checks']['physical-controls'] and x['checks']['no-page-errors'] and (x['expect']!='keep' or x['checks']['protected-target-retained']) and x['checks']['normal-reload-restores'] and (not x.get('author_mutation') or x['checks'].get('author-mutation-restores-functional-fixed')) for x in R['pages'])
    regression=[x['id']+':'+str(x['viewport']) for x in old if not x['pass']]
    R['counts']={'pages':len(R['pages']),'required_candidate_pass':sum(x['pass'] for x in req),'required_old_pass':sum(x['old_pass'] for x in req),'required_total':len(req),'extension_candidate_pass':sum(x['pass'] for x in ext),'extension_old_pass':sum(x['old_pass'] for x in ext),'extension_total':len(ext),'baseline_physical_clicks':sum(sum(v=='pass' for v in x['baseline_physical_clicks'].values()) for x in R['pages']),'old_physical_clicks':sum(sum(v=='pass' for v in x['old_physical_clicks'].values()) for x in R['pages']),'candidate_physical_clicks':sum(sum(v=='pass' for v in x['candidate_physical_clicks'].values()) for x in R['pages'])}
    R['hard_protection']=hard;R['old_pass_regression']=regression
    R['pass']=not R['errors'] and R['external_requests']==0 and len(R['pages'])==R['expected_total'] and hard and not regression and all(x['pass'] for x in req)
cases=[(w,h,c) for w,h in M['viewports'] for c in M['cases']]
cases=[x for i,x in enumerate(cases) if i%a.shard_count==a.shard_index];R['expected_total']=len(cases)
persist()
try:
    assert importlib.metadata.version('playwright')=='1.62.0' and platform.machine()=='x86_64'
    with sync_playwright() as pw:
        kwargs={'headless':True,'args':['--disable-background-networking','--disable-component-update','--disable-sync','--no-first-run','--disable-dev-shm-usage']}
        if a.chromium:kwargs['executable_path']=str(a.chromium)
        assert Path(kwargs.get('executable_path',pw.chromium.executable_path)).is_file()
        br=pw.chromium.launch(**kwargs);R['browser']=br.version
        for w,h,c in cases:
            try:
                base=run_context(br,c,w,h);old=run_context(br,c,w,h,OLD);cand=run_context(br,c,w,h,JS)
                if c['mutation'] and c['expected']=='hide':
                    for v,script in [(old,OLD),(cand,JS)]:
                        if v['after']['nodes']['x']['h']==0:
                            m=run_context(br,c,w,h,script,True);v['mutation']=m['mutation'];v['page_errors']+=m['page_errors']
                oldchecks=judge(c,base,old);checks=judge(c,base,cand)
                R['pages'].append({'id':c['id'],'name':c['name'],'lane':c['lane'],'gate':c['gate'],'expect':c['expected'],'viewport':[w,h],'checks':checks,'pass':all(checks.values()),'old_checks':oldchecks,'old_pass':all(oldchecks.values()),'protected_failures':protected_state(cand['before'],cand['after'],c),'baseline_physical_clicks':base['clicks'],'old_physical_clicks':old['clicks'],'candidate_physical_clicks':cand['clicks'],'before':cand['before'],'old_after':old['after'],'old_restored':old['restored'],'old_protected_failures':protected_state(old['before'],old['after'],c),'after':cand['after'],'mutation':cand['mutation'],'author_mutation':cand['author_mutation'],'old_author_mutation':old['author_mutation'],'restored':cand['restored']})
            except Exception as e:R['errors'].append({'id':c['id'],'viewport':[w,h],'error':str(e)})
            totals();persist()
        br.close()
except Exception as e:R['errors'].append({'stage':'launch','error':str(e)})
finally:
    totals();persist()
    print(json.dumps({'browser':R['browser'],'counts':R['counts'],'hard_protection':R['hard_protection'],'old_pass_regression':R['old_pass_regression'],'external_requests':R['external_requests'],'errors':R['errors'],'pass':R['pass']},indent=2))
sys.exit(0 if R['pass'] else 1)
