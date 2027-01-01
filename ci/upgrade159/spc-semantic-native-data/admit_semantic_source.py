"""Exact current #2150 source projection; no guessed full renderer digest."""
import argparse, hashlib, json, re, stat, subprocess
from pathlib import Path
D=Path(__file__).resolve().parent
RENDERER='chrome/renderer/chrome_render_frame_observer.cc'
EXPECTED_PRE='aabbaf1ccb770ec1dcbe94daa2ed629980cddb027b2e24f3087f26bf86f58fcb'
OLD_JS='0a2bdc395c9fb4ae26154526349aa813efb5921e54018a29b6cf097c00fe7794'
NEW_JS='30023210957a6d2d77dbae7c37072d6221e75e0bef455ca21d03578381cde365'
CSS='812e1e208b653e98b4c7232213db98c3545dbc18556b7a1671f29f190dda2291'
PRE_INVENTORY='67e280fdccf665e9825fa226b7755b7ed5d6c0acdcd9a016a8029a564722611f'
PATCH='6b6af25a2056ba282a9ef1e7ccc1fbeb4c4c01600cc92ac37be3f0604c076a50'
ROSTER='dd10e21d4e27efb7246a6cd7f83690a4a35cacb0d9fc0690a9b2498e88bdadfa'
def require(ok,msg):
 if not ok:raise ValueError(msg)
def sha(x):return hashlib.sha256(x).hexdigest()
def file_sha(p):return sha(p.read_bytes())
def mode(p):return stat.S_IMODE(p.stat().st_mode)
def transform(raw,new):
 require(sha(raw)==EXPECTED_PRE,'exact prior full renderer SHA')
 require(sha(new)==NEW_JS,'exact corrected raw JS SHA')
 pat=rb'R"SANDIUMCLEANJS\((.*?)\)SANDIUMCLEANJS"'; js=list(re.finditer(pat,raw,re.S))
 require(len(js)==1 and sha(js[0][1])==OLD_JS,'exact prior raw literal')
 cs=list(re.finditer(rb'  static constexpr char kCleanupCss([0-9]+)\[\] = R"SANDIUMCLEANCSS\((.*?)\)SANDIUMCLEANCSS";\n',raw,re.S))
 require([int(m[1]) for m in cs]==list(range(11)) and sha(b'0123456789abcdef0123456789abcdef'.join(m[2] for m in cs))==CSS,'exact prior unchanged eleven CSS fragments')
 require(b')SANDIUMCLEANJS"' not in new and b'R"SANDIUMCLEANJS(' not in new,'unsafe raw literal delimiter')
 a,z=js[0].span(1);post=raw[:a]+new+raw[z:];matches=list(re.finditer(pat,post,re.S))
 require(len(matches)==1 and matches[0][1]==new,'exact corrected raw literal')
 a,z=matches[0].span(1);require(post[:a]+js[0][1]+post[z:]==raw,'exact inverse')
 return post

def inventory(src,rows):
 for n,h,m in rows:
  p=src/n;require(not p.is_symlink() and p.resolve().is_relative_to(src.resolve()),'unsafe actual path '+n)
  if h is None:
   require(m is None and not p.exists(),'admitted absent source unexpectedly exists '+n);continue
  require(p.is_file(),'missing actual source '+n)
  require(file_sha(p)==h and mode(p)==m,'actual source identity mismatch '+n)

def apply(src,data,report):
 src=src.resolve();data=data.resolve();report=report.resolve()
 p=data/'actual-2150-source-postimages.json';require(file_sha(p)==PRE_INVENTORY,'exact #2150 pre-About inventory receipt')
 rows=json.loads(p.read_text());require(len(rows)==2572 and len({r[0] for r in rows})==2572,'exact source count and unique rows');require([r for r in rows if r[1] is None]==[['chrome/android/java/src/org/chromium/chrome/browser/undo_tab_close_snackbar/UndoBarController.java',None,None]],'wrong exact absent source row')
 require(file_sha(data/'header-roster.json')==ROSTER and file_sha(data/'semantic-picker.patch')==PATCH,'exact reviewed header patch/roster')
 roster=json.loads((data/'header-roster.json').read_text()); require(len(roster)==3 and RENDERER not in roster,'exact three header scope')
 lookup={n:(h,m) for n,h,m in rows};require(lookup[RENDERER]==(EXPECTED_PRE,384),'renderer source identity')
 require(all(lookup[n]==(r['pre_sha256'],r['mode']) for n,r in roster.items()),'header preimage roster mismatch')
 inventory(src,rows)
 native=src/RENDERER;updated=transform(native.read_bytes(),(data/'post-master-renderer-js.js').read_bytes())
 patch=data/'semantic-picker.patch';subprocess.run(['git','apply','--check',str(patch)],cwd=src,check=True);subprocess.run(['git','apply',str(patch)],cwd=src,check=True)
 for n,r in roster.items():
  require(file_sha(src/n)==r['post_sha256'],'exact header postimage '+n)
  (src/n).chmod(r['mode']);require(mode(src/n)==r['mode'],'exact header mode '+n)
 subprocess.run(['git','apply','-R','--check',str(patch)],cwd=src,check=True)
 native.write_bytes(updated);require(mode(native)==384,'renderer mode changed')
 replacements={n:(r['post_sha256'],r['mode']) for n,r in roster.items()};replacements[RENDERER]=(sha(updated),384)
 after=[[n,*replacements.get(n,(h,m))] for n,h,m in rows];inventory(src,after)
 report.mkdir(parents=True,exist_ok=True)
 out=report/'semantic-source-postimages.json';require(not out.exists(),'stale semantic source inventory');out.write_text(json.dumps(after,indent=2)+'\n')
 receipt={'schema':'sandium-spc-semantic-source-admission-v2','base_source_inventory_sha256':PRE_INVENTORY,'actual_source_inventory_sha256':file_sha(out),'actual_paths':len(after),'changed_paths':sorted(replacements),'renderer_full_pre_sha256':EXPECTED_PRE,'renderer_full_post_sha256':sha(updated),'renderer_mode':384,'raw_js_sha256':NEW_JS,'css_unchanged_sha256':CSS,'exact_inverse_verified':True,'all_other_admitted_source_identities_unchanged':True,'actual_runtime_verified':False}
 (report/'semantic-source-admission.json').write_text(json.dumps(receipt,indent=2)+'\n');return receipt
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--src',type=Path,required=True);a.add_argument('--data',type=Path,default=D);a.add_argument('--report',type=Path,required=True);x=a.parse_args();print(json.dumps(apply(x.src,x.data,x.report),indent=2))
