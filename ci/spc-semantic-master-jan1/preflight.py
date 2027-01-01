import hashlib,json,os,pathlib,subprocess
D=pathlib.Path(__file__).resolve().parent
assert os.environ.get('CIRCLE_BRANCH')=='experiment/sandium-spc-semantic-master-picker-owned-jan1'
assert os.environ.get('CIRCLE_JOB')=='spc-owned-semantic-master-picker-only'
assert subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()==os.environ['CIRCLE_SHA1']
pins=json.loads((D/'inputs.json').read_text())
assert set(pins)=={'picker-extracted.js','post-master-renderer-js.js','run_picker.py','prior-master-engine.js','master_engine.css','requirements.txt'}
for n,h in pins.items():
 p=D/n;assert p.is_file() and not p.is_symlink() and hashlib.sha256(p.read_bytes()).hexdigest()==h,n
print('PASS exact owned semantic-picker fixture inputs; no product build/signing')
