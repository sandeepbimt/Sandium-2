import hashlib,os,json,subprocess
from pathlib import Path
D=Path(__file__).resolve().parent;R=D.parent.parent;out=R/'spc-known-public-report';out.mkdir(exist_ok=True)
def git(*a):return subprocess.check_output(['git','-C',str(R),*a],text=True,timeout=20).strip()
parent='7e64bc1b3f0f28f074e3028f671d18c84d6ef53e';branch='experiment/sandium-spc-known-public-readonly-jan1'
assert git('rev-parse',parent+'^{tree}')=='1154b977a9c20f5edc54747bc27bbbec4eee3707'
head=git('rev-parse','HEAD');assert head==os.environ['CIRCLE_SHA1'] and git('rev-list','--parents','-n','1',head).split()==[head,parent] and os.environ['CIRCLE_BRANCH']==branch
m=json.loads((D/'inputs.json').read_bytes());assert set(m)=={x.name for x in D.iterdir() if x.is_file()}-{'inputs.json','preflight.py'}
for n,h in m.items():assert hashlib.sha256((D/n).read_bytes()).hexdigest()==h,n
assert m['terminal.js']=='930769e667921807528134715601d1ce7123aa9d49aeac2b636d3dd7d73c31ef' and m['discovery.mjs']=='045c5db1327c5adf3d71cbdbbdb62d804e4f1e60761b3a01ada9bcd590353d16' and m['qualification.mjs']=='97da391657735c392edc42600b21f7f6552640775f20472ebac1c71c13a62e20'
expected={'M\t.circleci/config.yml'}|{'A\tci/spc-known-public-readonly-jan1/'+n for n in set(m)|{'inputs.json','preflight.py'}}
actual=set(git('diff','--name-status',parent,head).splitlines());assert actual==expected,(actual-expected,expected-actual)
(out/'preflight.json').write_text(json.dumps({'schema':'sandium-known-public-readonly-preflight-v1','head':head,'parent':parent,'branch':branch,'inputs':m,'delta':sorted(actual),'native_or_apk_build':False,'signing':False,'read_only_public_known_url_diagnostic':True,'new_audit_count':0},sort_keys=True,indent=2)+'\n')
