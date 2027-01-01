"""Exact selected generic raw renderer literal applied on actual #2154 semantic native source.
No candidate can be admitted until reviewed actual generic host receipt is supplied.
"""
from pathlib import Path
import hashlib,json,re,stat
PRE_FULL='11bdd2cdffe3d0036cbb23495cb98e8ffb2e7387a6f2c888792398299fd6d1d3'
PRE_JS='30023210957a6d2d77dbae7c37072d6221e75e0bef455ca21d03578381cde365'
CSS='812e1e208b653e98b4c7232213db98c3545dbc18556b7a1671f29f190dda2291'
PRE_INV='ac6d7297314f05b4cc68bbd0ed933c1bdce953e6dc4ea86f1cd198c710572e96'
RENDERER='chrome/renderer/chrome_render_frame_observer.cc'
PAT=rb'R"SANDIUMCLEANJS\((.*?)\)SANDIUMCLEANJS"'
CPAT=rb'  static constexpr char kCleanupCss([0-9]+)\[\] = R"SANDIUMCLEANCSS\((.*?)\)SANDIUMCLEANCSS";\n'
def need(ok,msg):
 if not ok:raise ValueError(msg)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def fsha(p):return sha(p.read_bytes())
def j(p):return json.loads(p.read_bytes())
def inventory(src,rows):
 need(len(rows)==2572 and len({n for n,h,m in rows})==2572,'exact admitted current inventory')
 for n,h,m in rows:
  p=src/n;need(not p.is_symlink() and p.resolve().is_relative_to(src.resolve()),'unsafe source path '+n)
  if h is None:need(m is None and not p.exists(),'admitted absent source exists '+n)
  else:need(p.is_file() and fsha(p)==h and stat.S_IMODE(p.stat().st_mode)==m,'actual source identity differs '+n)
def transform(before,after_js,expected):
 need(sha(before)==PRE_FULL and sha(after_js)==expected and expected!=PRE_JS,'exact current fresh renderer/new reviewed source hashes')
 old=list(re.finditer(PAT,before,re.S));css=list(re.finditer(CPAT,before,re.S))
 need(len(old)==1 and sha(old[0][1])==PRE_JS and [int(m[1]) for m in css]==list(range(11)) and sha(b'0123456789abcdef0123456789abcdef'.join(m[2] for m in css))==CSS,'exact current raw JS and unchanged CSS fragments')
 need(b')SANDIUMCLEANJS"' not in after_js and b'R"SANDIUMCLEANJS(' not in after_js,'raw literal delimiter collision')
 a,z=old[0].span(1);result=before[:a]+after_js+before[z:];got=list(re.finditer(PAT,result,re.S))
 need(len(got)==1 and got[0][1]==after_js,'exact generic raw literal postimage');a,z=got[0].span(1)
 need(result[:a]+old[0][1]+result[z:]==before,'exact invertible raw JS-only source edit')
 return result
def apply(src,data,semantic,report):
 src=Path(src);data=Path(data);semantic=Path(semantic);report=Path(report)
 spec=j(data/'generic-source-review.json');need(spec['actual_controlled_host_proof_verified'] is True and spec['source_scope']=='renderer-raw-js-only' and spec['old_js_sha256']==PRE_JS and spec['css_sha256']==CSS and re.fullmatch(r'[0-9a-f]{64}',spec['new_js_sha256']) and spec['actual_runtime_verified'] is False,'HOLD selected exact actual generic source proof invalid')
 oldpath=semantic/'actual-source-postimages.json';need(fsha(oldpath)==PRE_INV,'exact fresh #2154 prior source inventory')
 old=j(oldpath);inventory(src,old);mp={n:(h,m) for n,h,m in old};need(mp[RENDERER]==(PRE_FULL,384),'exact fresh #2154 renderer identity')
 p=src/RENDERER;new=transform(p.read_bytes(),(data/'generic-renderer.js').read_bytes(),spec['new_js_sha256'])
 p.write_bytes(new);need(stat.S_IMODE(p.stat().st_mode)==384,'renderer mode changed')
 rows=[[n,sha(new) if n==RENDERER else h,m] for n,h,m in old];inventory(src,rows)
 report.mkdir(parents=True,exist_ok=True);q=report/'combined-source-postimages.json';need(not q.exists(),'stale combined inventory')
 q.write_text(json.dumps(rows,indent=2)+'\n')
 rec={'schema':'sandium-spc-semantic-generic-source-admission-v1','prior_2154_source_inventory_sha256':PRE_INV,'actual_source_inventory_sha256':fsha(q),'source_count':2572,'changed_paths':[RENDERER],'renderer_full_pre_sha256':PRE_FULL,'renderer_full_post_sha256':sha(new),'old_js_sha256':PRE_JS,'new_js_sha256':spec['new_js_sha256'],'css_unchanged_sha256':CSS,'exact_inverse_verified':True,'all_other_admitted_source_identities_unchanged':True,'actual_runtime_verified':False}
 (report/'combined-source-admission.json').write_text(json.dumps(rec,sort_keys=True,indent=2)+'\n');return rec
