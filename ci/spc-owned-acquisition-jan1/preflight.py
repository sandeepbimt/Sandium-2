import hashlib,os,json,subprocess
from pathlib import Path
D=Path(__file__).resolve().parent;R=D.parent.parent;out=R/'spc-owned-acquisition-report';out.mkdir(exist_ok=True)
def git(*a):return subprocess.check_output(['git','-C',str(R),*a],text=True,timeout=20).strip()
parent='7e64bc1b3f0f28f074e3028f671d18c84d6ef53e';branch='experiment/sandium-spc-owned-acquisition-jan1'
assert git('rev-parse',parent+'^{tree}')=='1154b977a9c20f5edc54747bc27bbbec4eee3707'
head=git('rev-parse','HEAD');assert head==os.environ['CIRCLE_SHA1'] and git('rev-list','--parents','-n','1',head).split()==[head,parent] and os.environ['CIRCLE_BRANCH']==branch
m=json.loads((D/'inputs.json').read_bytes());assert set(m)=={x.name for x in D.iterdir() if x.is_file()}-{'inputs.json','preflight.py'}
for n,h in m.items():assert hashlib.sha256((D/n).read_bytes()).hexdigest()==h,n
assert m['discovery.mjs']=='3b6fc88afb887a2e6da77b21a732c8c12424527393581bfe07c8e99507d3c9da'
assert m['owned-transaction.mjs']=='5949c3863a8c2cc2621ecdb4035d4801bf98b19aec325ee356e4bf7b98955df1'
assert m['qualification.mjs']=='97da391657735c392edc42600b21f7f6552640775f20472ebac1c71c13a62e20'
assert m['run_owned_acquisition.py']=='27830f871f090be94066b10362e6ecad7b9a76c46b68e0e2bc65aa13a6cc4797'
expected={'M\t.circleci/config.yml'}|{'A\tci/spc-owned-acquisition-jan1/'+n for n in set(m)|{'inputs.json','preflight.py'}}
actual=set(git('diff','--name-status',parent,head).splitlines());assert actual==expected,(actual-expected,expected-actual)
(out/'preflight.json').write_text(json.dumps({'schema':'sandium-owned-acquisition-preflight-v1','head':head,'parent':parent,'branch':branch,'inputs':m,'delta':sorted(actual),'native_or_apk_build':False,'signing':False,'public_site_test':False},sort_keys=True,indent=2)+'\n')
