import hashlib,os,json,subprocess
from pathlib import Path
D=Path(__file__).resolve().parent;R=D.parent.parent;out=R/'spc-owned-acquisition-report';out.mkdir(exist_ok=True)
def git(*a):return subprocess.check_output(['git','-C',str(R),*a],text=True,timeout=20).strip()
parent='86168a6c43a487e2c4f20d282f3af4d3eae11938';branch='experiment/sandium-spc-owned-acquisition-jan1'
assert git('rev-parse',parent+'^{tree}')=='24fb8f54aa298e885e0984e31359648926a22e5f'
head=git('rev-parse','HEAD');assert head==os.environ['CIRCLE_SHA1'] and git('rev-list','--parents','-n','1',head).split()==[head,parent] and os.environ['CIRCLE_BRANCH']==branch
m=json.loads((D/'inputs.json').read_bytes());assert set(m)=={x.name for x in D.iterdir() if x.is_file()}-{'inputs.json','preflight.py'}
for n,h in m.items():assert hashlib.sha256((D/n).read_bytes()).hexdigest()==h,n
assert m['discovery.mjs']=='3b6fc88afb887a2e6da77b21a732c8c12424527393581bfe07c8e99507d3c9da'
assert m['owned-transaction.mjs']=='0b37bcd0d19d4cec78994d2e9b75cd77aed40eb6dbae7c36ab46de9fb2fcf0fc'
assert m['qualification.mjs']=='97da391657735c392edc42600b21f7f6552640775f20472ebac1c71c13a62e20'
assert m['run_owned_acquisition.py']=='27830f871f090be94066b10362e6ecad7b9a76c46b68e0e2bc65aa13a6cc4797'
expected={'M\tci/spc-owned-acquisition-jan1/'+n for n in ('owned-transaction.mjs','inputs.json','preflight.py')}
assert git('rev-parse','HEAD:.circleci/config.yml')=='a12c9b53eb883e78aa6f66b3e0e2afa8ecf9973e'
actual=set(git('diff','--name-status',parent,head).splitlines());assert actual==expected,(actual-expected,expected-actual)
(out/'preflight.json').write_text(json.dumps({'schema':'sandium-owned-acquisition-preflight-v1','head':head,'parent':parent,'branch':branch,'inputs':m,'delta':sorted(actual),'native_or_apk_build':False,'signing':False,'public_site_test':False},sort_keys=True,indent=2)+'\n')
