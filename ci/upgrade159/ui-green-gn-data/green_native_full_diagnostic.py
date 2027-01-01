"""Current full fresh native production closure diagnostic. No R8/APK/signing/activation."""
import json,hashlib,re,base64,time
from pathlib import Path

def need(x,m):
 if not x:raise ValueError(m)
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def write(p,v):Path(p).write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def root_witness(metrics,gen,dex):
 prefix='//out/SandiumM159Full/';wanted={x.removeprefix(prefix) for x in gen['native_output']};r8={x.removeprefix(prefix) for x in dex['outputs']};need(wanted=={'libchrome.so','libchrome.so.TOC','lib.unstripped/libchrome.so','lib.unstripped/libchrome.so.map.gz'},'actual stock native root output roster drift');roots=[];forbid=[];failed=[]
 for p in metrics:
  for line in Path(p).open():
   if not line.strip():continue
   a=json.loads(line)
   if not a.get('step_id'):continue
   if any(a.get(k) is True for k in ('err','scandeps_err','deps_log_err')):failed.append({'step_id':a['step_id'],'action':a.get('action'),'rule':a.get('rule')})
   if a.get('no_exec') is True:continue
   outs=a.get('outputs',[])
   if not isinstance(outs,list):continue
   if set(outs)&r8 or any(x.endswith(('.apk','.idsig','.r8dex.jar')) for x in outs):forbid.append(a['step_id'])
   if set(outs)&wanted:
    valid=set(outs)==wanted and len(outs)==len(wanted) and a.get('action')=='solink' and a.get('rule')=='clang/solink' and a.get('gn_target')=='chrome/android:libchrome' and (a.get('is_remote') is True or a.get('cached') is True) and a.get('is_local') is not True and isinstance(a.get('digest'),str) and bool(re.fullmatch(r'[0-9a-f]{64}/[0-9]+',a['digest'])) and not any(a.get(k) is True for k in ('err','scandeps_err','deps_log_err'))
    try:valid=valid and len(base64.b64decode(a['cmdhash'],validate=True))==32
    except (KeyError,ValueError,TypeError):valid=False
    roots.append({**{k:a.get(k) for k in ('step_id','action','rule','gn_target','outputs','digest','cmdhash','is_remote','cached')},'actual_current_root_valid':bool(valid)})
 return {'actual_native_root_actions':roots,'actual_native_root_verified':len(roots)==1 and roots[0]['actual_current_root_valid'] is True and not failed and not forbid,'actual_failed_actions':failed,'actual_forbidden_R8_APK_materializations':forbid}
def plan(src,out,report,reach,gen,dex,direct_prior,local_graph,expected_direct_proof_sha):
 src=Path(src);out=Path(out);report=Path(report);p=Path(direct_prior);need(sha(p)==expected_direct_proof_sha,'wrong independently reviewed exact #2176 direct proof');old=json.loads(p.read_bytes());need(old['exact_direct_native_diagnostic_pass'] is True and len(old['actual_postimages'])==68 and old['actual_requested_objects_count']==44 and old['actual_requested_generated_count']==24,'actual #2176 direct object proof incomplete');direct=set(old['actual_postimages']);generated={x for x in direct if x.startswith('gen/')};objects=direct-generated;need(len(objects)==44 and len(generated)==24 and objects<=set(reach) and set(n.removeprefix('//out/'+out.name+'/') for n in gen['generated'])<=generated and len(reach)==39702 and set(local_graph)<=set(reach)|generated and len(local_graph)==172,'actual fresh full production closure and prior direct scope mismatch');required=set(reach)|generated;root={n.removeprefix('//out/'+out.name+'/') for n in gen['native_output']};need(len(root)==4 and not any((out/n).exists() or (out/n).is_symlink() for n in required|root),'current full native output absence required');targets=sorted(direct|{'libchrome.so'});need(len(targets)==69,'exact bounded native link + independent direct target list');r={'schema':'sandium-green-current-full-native-diagnostic-plan-v1','actual_current_required_reachable_objects':len(reach),'actual_current_generated_outputs':sorted(generated),'actual_current_required_output_count':len(required),'actual_current_local_output_count':len(local_graph),'actual_current_exact_direct_targets':sorted(direct),'actual_requested_targets':targets,'actual_prior_direct_proof_sha256':expected_direct_proof_sha,'fresh_all_required_outputs_absent':True,'R8_APK_requested':False,'signing_attempted':False};write(report/'full-native-diagnostic-plan.json',r);return r

def finalize(out,report,reach,gen,dex,metrics,plan,local_graph,prior_objproof,full_fresh_materialization,fresh_closure,zero,seal_ok,elf):
 out=Path(out);report=Path(report);generated=set(plan['actual_current_generated_outputs']);required=set(reach)|generated;raw=root_witness(metrics,gen,dex);write(report/'full-native-root-actions.json',raw);need(raw['actual_native_root_verified'],'actual native link missing or failed or forbidden R8/APK action')
 for mp in metrics:
  for line in Path(mp).open():
   if not line.strip():continue
   a=json.loads(line)
   if a.get('no_exec') is True or not a.get('step_id') or not isinstance(a.get('outputs'),list):continue
   hits=required&set(a['outputs'])
   if hits-set(local_graph):need(a.get('is_local') is not True and (a.get('is_remote') is True or a.get('cached') is True) and isinstance(a.get('digest'),str) and bool(re.fullmatch(r'[0-9a-f]{64}/[0-9]+',a['digest'])),'actual non-local required native/generated producer not strict remote/cache')
 w=full_fresh_materialization(metrics,reach,generated,local_graph,out);write(report/'full-fresh-materialization.json',w);missing=sorted(n for n in required if not (out/n).is_file() or (out/n).is_symlink() or (out/n).stat().st_size<=0);write(report/'full-fresh-output-completeness.json',{'total':len(required),'present':len(required)-len(missing),'missing_files':missing});need(not missing and not w['missing'] and not w['duplicate'] and set(w['outputs'])==required,'actual full current native closure incomplete');old=json.loads(Path(prior_objproof).read_bytes())['actual_postimages'];post={n:{'sha256':sha(out/n),'bytes':(out/n).stat().st_size} for n in old};write(report/'full-native-direct-object-postimages.json',post);need(post==old,'independently witnessed #2176 direct/required generated object bytes differ in current full link');lib=out/'libchrome.so';unstripped=out/'lib.unstripped/libchrome.so';elf(lib);elf(unstripped);native=sha(lib);unstripped_sha=sha(unstripped);need(native!='030f71518c8b0e6388221313e74f2333f775543801afa6091ee54e67f8f1b33e' and unstripped_sha!='608ad32965f288271afaa4183e37641b589fd310edcdf0d5a453858c0e8dd998','new current source cannot reuse stale prior native root bytes');z=zero(native,{n:v['sha256'] for n,v in post.items()});write(report/'offline-native-reuse.json',z);closure=fresh_closure(reach,generated,w,missing,z['zero_action_reuse_verified'],raw['actual_native_root_verified'],seal_ok());write(report/'abi-closure.json',closure);need(closure['abi_safe_link_verified'] and sha(lib)==native and sha(unstripped)==unstripped_sha,'actual full current native zero-action/seal invalid');proof={'schema':'sandium-green-current-full-native-diagnostic-v1','actual_native_full_link_verified':True,'actual_abi_safe_link_verified':True,'actual_native_reachable_objects':len(reach),'actual_generated_outputs':len(generated),'actual_all_required_output_witness_count':len(w['outputs']),'actual_local_output_count':len(local_graph),'actual_direct_68_previous_postimages_match':True,'actual_native_sha256':native,'actual_native_unstripped_sha256':unstripped_sha,'actual_native_link_action':raw['actual_native_root_actions'][0],'actual_metrics_sha256':{Path(p).name:sha(p) for p in metrics},'actual_abi_closure_sha256':sha(report/'abi-closure.json'),'actual_full_materialization_sha256':sha(report/'full-fresh-materialization.json'),'actual_direct_postimages_sha256':sha(report/'full-native-direct-object-postimages.json'),'actual_no_R8_APK_materialization':True,'signing_attempted':False,'Green_runtime_verified':False};write(report/'full-native-diagnostic-proof.json',proof);return proof
