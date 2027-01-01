import hashlib,json,os,pathlib,subprocess
D=pathlib.Path(__file__).resolve().parent
assert os.environ.get('CIRCLE_BRANCH')=='experiment/sandium-spc-semantic-master-picker-owned-jan1'
assert os.environ.get('CIRCLE_JOB')=='spc-owned-semantic-master-picker-only'
assert subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()==os.environ['CIRCLE_SHA1']
pins=json.loads((D/'inputs.json').read_text())
assert set(pins)=={'picker-extracted.js','post-master-renderer-js.js','run_picker.py','prior-master-engine.js','master_engine.css','requirements.txt'}
for n,h in pins.items():
 p=D/n;assert p.is_file() and not p.is_symlink() and hashlib.sha256(p.read_bytes()).hexdigest()==h,n
head=os.environ['CIRCLE_SHA1'];parent='335e1017027a6ec32aab3e1d8b6fdaba2c88d4c3'
def git(*a):return subprocess.check_output(['git',*a],text=True,timeout=20).strip()
assert git('rev-list','--parents','-n','1',head).split()==[head,parent]
assert git('rev-parse',parent+'^{tree}')=='c5555ead81cb54d52dd9562a1e786b625cf6ddaf' and git('rev-parse','HEAD:.circleci/config.yml')=='ae386ab66808980b263d3b1b823d7c084117f0b4'
assert set(git('diff','--name-status',parent,head).splitlines())=={'M\tci/spc-semantic-master-jan1/'+n for n in ('inputs.json','preflight.py','post-master-renderer-js.js','run_picker.py')}
report=pathlib.Path('spc-semantic-master-report');report.mkdir(exist_ok=True)
(report/'preflight.json').write_text(json.dumps({'head':head,'parent':parent,'inputs':pins,'scope':'owned local diagnostic only'},sort_keys=True,indent=2)+'\n')
print('PASS exact owned semantic-picker fixture inputs; no product build/signing')
