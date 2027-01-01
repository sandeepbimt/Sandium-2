import hashlib,os,json,subprocess
from pathlib import Path
D=Path(__file__).resolve().parent;R=D.parent.parent;out=R/'spc-integrated-preflight-report';out.mkdir(exist_ok=True)
def git(*a):return subprocess.check_output(['git','-C',str(R),*a],text=True,timeout=20).strip()
parent='7e64bc1b3f0f28f074e3028f671d18c84d6ef53e';branch='experiment/sandium-spc-integrated-geometry-jan1'
assert git('rev-parse',parent+'^{tree}')=='1154b977a9c20f5edc54747bc27bbbec4eee3707'
head=git('rev-parse','HEAD');assert head==os.environ['CIRCLE_SHA1'] and git('rev-list','--parents','-n','1',head).split()==[head,parent] and os.environ['CIRCLE_BRANCH']==branch
m=json.loads((D/'inputs.json').read_bytes());assert set(m)=={x.name for x in D.iterdir() if x.is_file()}-{'inputs.json','preflight.py'}
for n,h in m.items():assert hashlib.sha256((D/n).read_bytes()).hexdigest()==h,n
assert m['master_engine.js']=='d78aecfbfa8afac17916dbcef7994a0d21523ca8dfe68e5a6405086fbf0db0a1' and m['master_engine.css']=='812e1e208b653e98b4c7232213db98c3545dbc18556b7a1671f29f190dda2291'
assert m['master_engine_combined_candidate.js']=='0a2bdc395c9fb4ae26154526349aa813efb5921e54018a29b6cf097c00fe7794'
assert m['run_integrated_combined_terminal.py']=='cfd64b2071e1953cb1c838e5fdf99d2ccad3501e312806b0c416a916c7ceef08'
assert m['run_integrated_combined_acquisition.py']=='1e5d9fcc9eb1eedef1eb42cc00904369f2e524a2db894a2b324faf215b3cace9'
expected={'M\t.circleci/config.yml'}|{'A\tci/spc-integrated-geometry-jan1/'+n for n in set(m)|{'inputs.json','preflight.py'}}
actual=set(git('diff','--name-status',parent,head).splitlines());assert actual==expected,(actual-expected,expected-actual)
(out/'preflight.json').write_text(json.dumps({'schema':'sandium-integrated-owned-geometry-preflight-v1','head':head,'parent':parent,'branch':branch,'inputs':m,'delta':sorted(actual),'native_or_apk_build':False,'signing':False,'public_site_test':False},sort_keys=True,indent=2)+'\n')
