from pathlib import Path
import runpy,json,hashlib,stat
def need(v,m):
 if not v:raise ValueError(m)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def apply(src,inventory,data,b,exact_patch):
 data=Path(data);ui=data/'combined-full-ui';m=runpy.run_path(str(ui/'combined_ui_admission.py'));old=data/'fast-ui';new=data/'next-ui'
 layers=m['load_ui'](old/'manifest.json',old/'fast-confident-ui.patch',new/'next-ui-source-manifest.json',new/'next-ui.patch')
 need(hashlib.sha256((json.dumps(inventory,sort_keys=True,indent=2)+'\n').encode()).hexdigest()==m['PRE_SPC'],'actual canonical SPC-only source before reviewed UI drift')
 stock=m['j'](new/'next-ui-source-manifest.json')['stock_existing_source'];need(len(stock)==1,'unexpected stock input scope')
 for n,r in stock.items():
  p=b.safe(src,n);need(p.is_file() and not p.is_symlink() and sha(p)==r['pre_sha256'] and stat.S_IMODE(p.stat().st_mode) in r['allowed_worker_modes'] and n not in {q[0] for q in inventory},'wrong actual stock existing Tile.java')
  raw=p.read_bytes();need(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==r['git_blob'],'wrong pinned stock Tile.java Git blob');p.chmod(420);inventory=[*inventory,[n,r['pre_sha256'],420]]
 expected=m['plan_roster'](inventory,layers)
 for changes,patch in zip(layers,[old/'fast-confident-ui.patch',new/'next-ui.patch'],strict=True):
  for n,r in changes.items():
   p=b.safe(src,n);need(p.is_file() and not p.is_symlink() and sha(p)==r['pre_sha256'] and stat.S_IMODE(p.stat().st_mode)==r['mode'],'wrong actual combined UI preimage '+n)
  exact_patch(src,patch)
  for n,r in changes.items():
   p=b.safe(src,n);need(p.is_file() and not p.is_symlink() and sha(p)==r['post_sha256'],'wrong actual combined UI postimage '+n)
   if stat.S_IMODE(p.stat().st_mode)!=r['mode']:p.chmod(r['mode'])
   need(sha(p)==r['post_sha256'] and stat.S_IMODE(p.stat().st_mode)==r['mode'],'wrong exact product source postimage mode '+n)
 for n,h,m0 in expected:
  p=b.safe(src,n);need((p.is_file() and sha(p)==h and stat.S_IMODE(p.stat().st_mode)==m0) if h is not None else not p.exists(),'actual combined full source drift '+n)
 starter=runpy.run_path(str(ui/'native_starter_admission.py'));expected,starter_rows=starter['apply'](src,expected,ui/'starter-input',b,exact_patch)
 need(expected==json.loads((ui/'expected-combined-source-postimages.json').read_bytes()),'actual exact combined starter/UI source expectation drift')
 return expected,{**layers[0],**layers[1],**starter_rows}
