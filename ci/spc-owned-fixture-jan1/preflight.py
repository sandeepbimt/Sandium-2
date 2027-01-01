import hashlib,os,sys,json,subprocess
from pathlib import Path
D=Path(__file__).resolve().parent;R=D.parent.parent;out=R/'spc-owned-fixture-report';out.mkdir(exist_ok=True)
def git(*a):return subprocess.check_output(['git','-C',str(R),*a],text=True,timeout=20).strip()
parent='15236fd9a4298337bfb72bdd3d3a86f2830afbc3';branch='experiment/sandium-spc-owned-fixture-jan1'
assert git('rev-parse',parent+'^{tree}')=='bc19dabd45124d3d76d93167bb6bb5d6dd60aa94'
head=git('rev-parse','HEAD');assert head==os.environ['CIRCLE_SHA1'] and git('rev-list','--parents','-n','1',head).split()==[head,parent] and os.environ['CIRCLE_BRANCH']==branch
m=json.loads((D/'inputs.json').read_bytes());assert set(m)=={x.name for x in D.iterdir() if x.is_file()}-{'inputs.json','preflight.py'}
for n,h in m.items():assert hashlib.sha256((D/n).read_bytes()).hexdigest()==h,n
expected={'M\tci/spc-owned-fixture-jan1/'+n for n in ('README.md','inputs.json','preflight.py','run_fixture.py','terminal.js')}
assert git('rev-parse','HEAD:.circleci/config.yml')=='3d8b59d4161cbd764ae4d424bcc28b1547f2d538'
assert m['terminal.js']=='930769e667921807528134715601d1ce7123aa9d49aeac2b636d3dd7d73c31ef'
actual=set(git('diff','--name-status',parent,head).splitlines());assert actual==expected,(actual-expected,expected-actual)
assert m['master_engine.js']=='d78aecfbfa8afac17916dbcef7994a0d21523ca8dfe68e5a6405086fbf0db0a1' and m['master_engine.css']=='812e1e208b653e98b4c7232213db98c3545dbc18556b7a1671f29f190dda2291'
(out/'preflight.json').write_text(json.dumps({'schema':'sandium-owned-fixture-preflight-v1','head':head,'parent':parent,'branch':branch,'inputs':m,'delta':sorted(actual),'native_or_apk_build':False,'signing':False,'public_site_test':False},sort_keys=True,indent=2)+'\n')
