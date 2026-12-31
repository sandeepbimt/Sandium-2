"""Retain original M159 compatibility gate on exact reversible projection.
No alteration of actual product source, linked objects or original verifier bytes.
"""
import hashlib,json,stat,subprocess,tempfile,shutil,importlib.util,sys
from pathlib import Path
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def need(v,m):
 if not v:raise ValueError(m)
JAVA='chrome/android/java/src/org/chromium/chrome/browser/settings/RawsGlobalShieldSheet.java'
NAV='content/browser/renderer_host/navigation_request.cc'
CH='content/browser/client_hints/client_hints.cc'
TOOLBAR='chrome/android/java/src/org/chromium/chrome/browser/toolbar/ToolbarManager.java'
SCOPES={
JAVA:[('    @Override public View getContentView()', '    @Override public void destroy()')],
NAV:[('bool NavigationRequest::IsSandiumSearchWireUaActiveForClientHints(', 'std::string NavigationRequest::GetUserAgentOverride() {')]
}
def extract(raw,a,b):
 a=a.encode();b=b.encode()
 need(raw.count(a)==1 and raw.count(b)==1,'ambiguous compatibility block')
 begin=raw.index(a);end=raw.index(b,begin);return raw[begin:end]
def projection(src,patch,roster,projected,stock,master_patch,master_roster):
 changed={JAVA,NAV};others={CH,TOOLBAR}
 records={}
 need(set(stock)==changed|others,'wrong exact original compatibility scope')
 master_nav=master_roster[NAV]
 need(master_nav['pre_sha256']=='2836996f09947640f236f265c05a4681d953a7d08fa250809bf607c2775af4dc' and master_nav['mode']==stock[NAV]['mode'] and master_nav['post_sha256']==roster[NAV]['post_sha256'],'wrong exact master navigation transport lineage')
 for n in changed|others:
  p=src/n;need(p.is_file() and not p.is_symlink(),'bad candidate compatibility source')
  q=projected/n;q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,q)
  original=stock[n]
  need(original['path']==n and type(original['mode']) is int,'wrong exact original compatibility admission '+n)
  if n in changed:
   row=roster[n];need(sha(p)==row['post_sha256'] and stat.S_IMODE(p.stat().st_mode)==row['mode']==original['mode'] and row['pre_sha256']==(master_nav['pre_sha256'] if n==NAV else original['post_sha256']),'actual final compatibility source drift '+n)
  else:
   need(sha(p)==original['post_sha256'] and stat.S_IMODE(p.stat().st_mode)==original['mode'],'untouched compatibility source drift '+n)
  need(sha(q)==sha(p) and stat.S_IMODE(q.stat().st_mode)==stat.S_IMODE(p.stat().st_mode),'scratch compatibility copy drift '+n)
 # Reverse only the new Master transport change in the scratch navigation
 # file first. Exact prior SPC1/#2137 hash and original mode are required.
 args=['git','apply','-R','--include='+NAV,str(master_patch)]
 subprocess.run(args[:2]+['--check']+args[2:],cwd=projected,check=True,timeout=30)
 subprocess.run(args,cwd=projected,check=True,timeout=30)
 q=projected/NAV
 need(q.is_file() and not q.is_symlink() and sha(q)==master_nav['pre_sha256'],'exact intermediate SPC navigation source differs')
 master_inverse_observed_mode=stat.S_IMODE(q.stat().st_mode)
 q.chmod(master_nav['mode'])
 need(stat.S_IMODE(q.stat().st_mode)==master_nav['mode'],'intermediate scratch navigation mode drift')
 args=['git','apply','-R',*[f'--include={n}' for n in sorted(changed)],str(patch)]
 subprocess.run(args[:2]+['--check']+args[2:],cwd=projected,check=True,timeout=30)
 subprocess.run(args,cwd=projected,check=True,timeout=30)
 for n in changed:
  raw=(src/n).read_bytes();old=(projected/n).read_bytes();row=roster[n]
  q=projected/n
  need(q.is_file() and not q.is_symlink() and sha(q)==stock[n]['post_sha256'] and (n==NAV or row['pre_sha256']==stock[n]['post_sha256']),'exact reversed compatibility preimage differs '+n)
  # git apply recreates non-executable files using its process umask and
  # cannot represent 0600 versus 0664 in patch metadata. Restore only the
  # scratch projection mode from the exact original independently pinned
  # compatibility admission, after proving the real candidate mode and
  # exact inverse bytes. Never change actual candidate source permissions.
  inverse_apply_mode=stat.S_IMODE(q.stat().st_mode)
  q.chmod(stock[n]['mode'])
  need(stat.S_IMODE(q.stat().st_mode)==stock[n]['mode'],'scratch original compatibility mode differs '+n)
  preserve=[]
  for a,b in SCOPES[n]:
   v=extract(raw,a,b);oldv=extract(old,a,b);need(v==oldv,'actual compatibility behavior block changed '+n)
   preserve.append(hashlib.sha256(v).hexdigest())
  if n==JAVA:
   anchor=b'import org.chromium.components.browser_ui.bottomsheet.BottomSheetType;'
   need(raw.count(anchor)==old.count(anchor)==1,'actual required BottomSheetType import changed')
  records[n]={'actual_candidate_sha256':sha(src/n),'projected_stock_sha256':sha(projected/n),'mode':row['mode'],'inverse_git_apply_observed_mode':inverse_apply_mode,'projected_exact_stock_mode':stat.S_IMODE(q.stat().st_mode),'retained_exact_behavior_block_sha256':preserve}
 records[NAV]['master_inverse_intermediate_sha256']=master_nav['pre_sha256']
 records[NAV]['master_inverse_observed_mode']=master_inverse_observed_mode
 # Separate temp forward replay; candidate directory is never mutated.
 with tempfile.TemporaryDirectory() as d:
  forward=Path(d);shutil.copytree(projected,forward,dirs_exist_ok=True)
  subprocess.run(['git','apply',*[f'--include={n}' for n in sorted(changed)],str(patch)],cwd=forward,check=True,timeout=30)
  q=forward/NAV
  need(sha(q)==master_nav['pre_sha256'],'forward exact intermediate SPC navigation source drift')
  q.chmod(master_nav['mode'])
  need(stat.S_IMODE(q.stat().st_mode)==master_nav['mode'],'forward intermediate scratch mode drift')
  subprocess.run(['git','apply','--include='+NAV,str(master_patch)],cwd=forward,check=True,timeout=30)
  for n in changed:
   q=forward/n;p=src/n
   need(q.is_file() and not q.is_symlink() and sha(q)==sha(p)==roster[n]['post_sha256'],'forward replay differs actual compatibility source '+n)
   records[n]['forward_git_apply_observed_mode']=stat.S_IMODE(q.stat().st_mode)
   q.chmod(roster[n]['mode'])
   need(stat.S_IMODE(q.stat().st_mode)==stat.S_IMODE(p.stat().st_mode)==stock[n]['mode'],'scratch forward replay mode differs actual candidate '+n)
   records[n]['forward_exact_candidate_mode']=stat.S_IMODE(q.stat().st_mode)
 return records

def run_original(verifier,src,out,apk,admission,report,roster,patch,expected_verifier_sha,master_patch,master_roster):
 need(sha(verifier)==expected_verifier_sha,'original verifier pin differs')
 spec=importlib.util.spec_from_file_location('unchanged_m159_feature_verifier',verifier)
 mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
 originals={'sheet_back_compatibility_proof':mod.sheet_back_compatibility_proof,'client_hint_map_compatibility_proof':mod.client_hint_map_compatibility_proof}
 with tempfile.TemporaryDirectory(prefix='compatibility-lineage-') as d:
  stock={v['path']:v for v in mod.M159_SHEET_BACK_COMPAT+mod.M159_CLIENT_HINT_MAP_COMPAT}
  need(len(stock)==len(mod.M159_SHEET_BACK_COMPAT)+len(mod.M159_CLIENT_HINT_MAP_COMPAT)==4,'wrong original compatibility admission roster')
  projected=Path(d);records=projection(src,patch,roster,projected,stock,master_patch,master_roster);invocations={}
  def wrapped(name,changed):
   def proof(actual_src,artifact,a,post):
    need(Path(actual_src).resolve()==src.resolve(),'original gate actual source identity differs')
    row=records[changed];need(post[changed]==row['actual_candidate_sha256'] and sha(src/changed)==post[changed] and stat.S_IMODE((src/changed).stat().st_mode)==row['mode'],'actual final postimage or mode changed')
    context=dict(post);context[changed]=row['projected_stock_sha256']
    result=originals[name](projected,artifact,a,context)
    invocations[name]={'original_function_ran_on_inverse_projection':True,'result':result,'actual_candidate_behavior_preserved':True}
    return result
   return proof
  mod.sheet_back_compatibility_proof=wrapped('sheet_back_compatibility_proof',JAVA)
  mod.client_hint_map_compatibility_proof=wrapped('client_hint_map_compatibility_proof',NAV)
  # All other functions including actual final source map and actual owner edges
  # are invoked by unchanged original main on actual canonical source and out.
  old=sys.argv[:]
  try:
   sys.argv=[str(verifier),'--source',str(src),'--out',str(out),'--apk',str(apk),'--admission',str(admission),'--report',str(report)]
   mod.main()
  finally:sys.argv=old
  need(set(invocations)==set(originals),'one or more original compatibility checks not actually invoked')
  final=json.loads(report.read_bytes());need(final['verified_feature_gate_ids']==mod.GATES and len(mod.GATES)==17,'original verifier gate roster differs')
  for n,row in records.items():need(sha(src/n)==row['actual_candidate_sha256'] and stat.S_IMODE((src/n).stat().st_mode)==row['mode'],'actual candidate bytes or mode changed during projection')
  (report.parent/'compatibility-retained-exact-replay.json').write_text(json.dumps({'schema':'sandium-m159-compatibility-retained-v1','original_verifier_sha256':expected_verifier_sha,'projection_only_for_exact_identity_subgates':True,'actual_candidate_source_untouched':True,'paths':records,'invocations':invocations},indent=2)+'\n')
 return final
