"""Independent actual fresh native closure verifier (no synthetic success)."""
from pathlib import Path
import hashlib,json,re,base64
H=re.compile(r'[0-9a-f]{64}')
D=re.compile(r'[0-9a-f]{64}/[0-9]+')
def must(ok,msg):
 if not ok:raise ValueError(msg)
def j(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def roster_sha(names):return hashlib.sha256(json.dumps(sorted(names),separators=(',',':')).encode()).hexdigest()
def verify(data,local_expected):
 data=Path(data);local=j(local_expected)
 reach=j(data/'native-production-reachable.json');gen=j(data/'generated-after.json');local_edges=j(data/'reviewed-local-action-owners.json');allw=j(data/'full-fresh-materialization.json');abi=j(data/'abi-closure.json')
 prefix='//out/SandiumM159Full/'
 must(all(n.startswith(prefix) for n in gen),'generated path namespace')
 obj=set(reach['objects']);generated={n.removeprefix(prefix) for n in gen}
 must(len(obj)==len(reach['objects'])==39697 and len(generated)==23 and not obj&generated and len(local)==len(local_edges)==172 and set(local)==set(local_edges) and set(local)<=obj|generated,'exact native closure roster')
 required=obj|generated
 witness=allw['outputs']
 must(len(witness)==allw['required_count']==allw['witnessed_count']==39720 and set(witness)==required and not allw['missing'] and not allw['duplicate'],'raw full proof count')
 must(abi['proof_kind']=='fresh_canonical_output_full_production_graph_materialization' and abi['abi_safe_link_verified'] is True and abi['witnessed_count']==39720 and abi['actual_reachable_count']==39697 and abi['generated_output_count']==23 and all(abi[k] is True for k in ('all_required_outputs_materialized','zero_action_reuse_verified','actual_link_action_verified','original_sealed_unchanged')) and not abi['hold_reasons'],'actual fresh ABI closure incomplete')
 roots=j(data/'native-lane-root-actions.json');must(set(roots)=={'native'},'native-only proof contains nonnative root')
 root=roots['native'];roots_out={'libchrome.so','libchrome.so.TOC','lib.unstripped/libchrome.so','lib.unstripped/libchrome.so.map.gz'}
 must(set(root['outputs'])==roots_out and root['action']=='solink' and root['rule']=='clang/solink' and root['gn_target']=='chrome/android:libchrome' and root['cmdhash']=='x8IakDUr3K+MXMFugCau8FgwOAd0GgsKtSXg83iGi+o=' and D.fullmatch(root['digest']),'actual native root identity')
 r8={n.removeprefix(prefix) for n in j(data/'dex-graph.json')['outputs']};must(len(r8)==6 and any(n.endswith('.r8dex.jar') for n in r8),'actual exact R8 graph output roster')
 actual={};rootrows=[];metrics=sorted(data.glob('metrics-slice-*.jsonl'));must(bool(metrics),'no actual fresh raw metrics')
 for index,p in enumerate(metrics,1):
  must(p.stat().st_size>0 and p.stat().st_size<=512*1024**2,'raw metric size')
  with p.open() as stream:
   for line in stream:
    row=json.loads(line) if line.strip() else {}
    if not isinstance(row,dict) or not row.get('step_id'):continue
    must(not any(row.get(k) is True for k in ('err','scandeps_err','deps_log_err')),'actual raw failed action')
    outputs=row.get('outputs')
    if row.get('no_exec') is True or not isinstance(outputs,list) or not all(isinstance(n,str) for n in outputs):continue
    remote=row.get('is_remote') is True;cached=row.get('cached') is True
    if roots_out&set(outputs):
     must(set(outputs)==roots_out and len(outputs)==len(roots_out) and (remote or cached),'root not strict remote/cache')
     must(row.get('is_local') is not True and all(row.get(k)==root[k] for k in ('step_id','action','rule','gn_target','outputs','digest','cmdhash','is_remote','cached')),'raw native root differs from receipt')
     rootrows.append(row['step_id'])
    # A DEX-only compile action is prohibited in this native lane.
    must(not (r8&set(outputs)),'unexpected actual R8 output materialization in native-only lane')
    for n in required&set(outputs):
     w=witness[n]
     if n in local:
      old=local[n];edge=local_edges[n]
      must(row.get('is_local') is True and not remote and not cached and row.get('action')==old['action'] and row.get('rule')==old['rule'] and row.get('cmdhash')==old['cmdhash'] and len(base64.b64decode(row['cmdhash'],validate=True))==32,'raw local exact action mismatch '+n)
      must(len(outputs)==len(set(outputs))==old['actual_output_count'] and roster_sha(outputs)==old['actual_output_roster_sha256'],'raw local output roster mismatch '+n)
      must(row.get('exec_nanos',0)>0 and row.get('run_nanos',0)>0 and row.get('action_end_nanos',0)>row.get('action_start_nanos',0)>0 and any(s.get('name')=='exec-local-run' and s.get('duration_ns',0)>0 and s.get('start_ns',0)>0 for s in row.get('spans',[]) if isinstance(s,dict)),'raw local execution witness '+n)
      must((edge['type']=='asm' and row['action']=='asm' and row['rule']=='clang/asm') or (edge['type']=='jni' and row.get('gn_target')==old['gn_target'] and edge['gn_action']=='//'+old['gn_target']),'raw local producer ownership '+n)
      must(w['local'] is True and w['execution_span_verified'] is True and w['owner']==edge and H.fullmatch(w['output_sha256']) and w['output_bytes']>0 and w['cmdhash']==row['cmdhash'] and w['output_roster_sha256']==roster_sha(outputs) and w['action']==row['action'] and w['rule']==row.get('rule'),'raw local reduction mismatch '+n)
     else:
      if not D.fullmatch(row.get('digest') or ''):continue
      must((remote or cached) and row.get('is_local') is not True,'unreviewed local or nonremote output '+n)
      must(w['digest']==row['digest'] and w['remote'] is remote and w['cached'] is cached and w['action']==row['action'],'raw remote reduction mismatch '+n)
     must(w['slice']==index and w['step_id']==row['step_id'],'raw slice/step mismatch '+n)
     must(n not in actual or actual[n]==(index,row['step_id']),'duplicate raw producer '+n)
     actual[n]=(index,row['step_id'])
 must(set(actual)==required and rootrows==[root['step_id']],'actual raw full materialization incomplete')
 local_bytes={n:{k:witness[n][k] for k in ('output_sha256','output_bytes')} for n in local}
 must(local_bytes==j(data/'incremental-local-output-bytes.json'),'independent raw local bytes reduction differs from actual output inventory')
 return {'required_count':len(required),'witnessed_count':len(actual),'local_count':len(local),'remote_count':len(actual)-len(local),'actual_native_root':root,'local_output_bytes':local_bytes,'raw_metric_sha256':{p.name:sha(p) for p in metrics}}


def admit(data,local_expected,identity):
 data=Path(data);proof=j(data/'native-checkpoint-proof.json')
 must(proof['schema']=='sandium-current-combined-native-checkpoint-proof-v1' and all(proof[k]==v for k,v in identity.items()) and proof['native_full_link_verified'] is True and proof['abi_safe_link_verified'] is True and proof['fresh_canonical_only_args'] is True and proof['actual_reachable_output_count']==39720 and proof['original_apk_unchanged'] is True and proof['apk_produced'] is False and proof['dex_export_attempted'] is False and proof['signing_attempted'] is False and proof['runtime_verified'] is False,'actual current native checkpoint producer scope')
 bindings={'source_inventory_sha256':'actual-source-postimages.json','combined_source_admission_sha256':'combined-source-admission.json','semantic_source_admission_sha256':'semantic-source-admission.json','direct_action_graph_sha256':'direct-action-graph.json','dex_graph_sha256':'dex-graph.json','native_reachable_sha256':'native-production-reachable.json','native_object_postimages_sha256':'native-object-postimages.json','mandatory_delta_sha256':'combined-mandatory-object-delta.json','native_owner_edges_sha256':'actual-native-owner-edges.json','generated_output_inventory_sha256':'generated-after.json','local_owner_graph_sha256':'reviewed-local-action-owners.json','local_output_bytes_sha256':'incremental-local-output-bytes.json','native_root_action_receipt_sha256':'native-lane-root-actions.json','abi_closure_sha256':'abi-closure.json','fresh_materialization_sha256':'full-fresh-materialization.json','remote_audits_sha256':'remote-audits.json','zero_action_receipt_sha256':'offline-native-reuse.json','fresh_output_proof_sha256':'fresh-output-proof.json','fresh_absence_proof_sha256':'fresh-native-absent-before.json','fresh_completeness_proof_sha256':'full-fresh-output-completeness.json','source_mtime_proof_sha256':'source-mtime-proof.json'}
 must(all(proof[k]==sha(data/n) for k,n in bindings.items()),'actual native producer checkpoint proof artifact binding')
 must(proof['source_inventory_sha256']=='f7155829a03cdc366d46ded06e8f10e9e3d953fb9308835c533b5e9bfd51134a' and proof['combined_source_admission_sha256']=='ab9f071c9ea596205267d51addfb8d358f511e88826ea1c38c6b318e709a3fc0','exact actual #2161 selected source inventory/transform')
 current=j(data/'combined-source-admission.json')
 must(current['renderer_full_post_sha256']=='2412154ccd0dfbc8d7d59ca6274d84b29422d7c155cdc6189ddeb77e8a908d62' and current['new_js_sha256']=='830a2411c00a41ee308e79688cbecc3dffe77ee01b74d12881d845adf2c6d2a2' and current['css_unchanged_sha256']=='812e1e208b653e98b4c7232213db98c3545dbc18556b7a1671f29f190dda2291' and current['exact_inverse_verified'] is True,'exact stable source worker transform')
 fresh=j(data/'fresh-output-proof.json');absent=j(data/'fresh-native-absent-before.json');complete=j(data/'full-fresh-output-completeness.json');zero=j(data/'offline-native-reuse.json')
 must(fresh['only_args_initial'] is True and fresh['no_restored_local_output_state_reused'] is True and absent['all_absent'] is True and absent['reachable_count']==39697 and complete=={'total':39720,'present':39720,'missing_files':[]} and zero['zero_action_reuse_verified'] is True and zero['sealed_outputs_unchanged'] is True and zero['output_sha256']==sha(data/'offline-native-dryrun.log'),'actual canonical absence/presence/zero-action/immutable proof')
 raw=verify(data,local_expected)
 must(raw['actual_native_root']['digest'] not in ('ded81abc4a2643b5dc8609f6cdffe6d51cd3692e6647b1b0489b7ff702c22a13/354','a7ef8ee9939fdf0153f013a749d1c50d262c11f60448e28a797bdb6b0e7570b1/354') and raw['witnessed_count']==39720 and raw['local_count']==172 and raw['remote_count']==39548,'actual new root and all raw actual native witnesses')
 must(proof['raw_metrics_sha256']==raw['raw_metric_sha256'] and H.fullmatch(proof['native_link_sha256']) and H.fullmatch(proof['unstripped_sha256']),'actual metrics/hash receipt')
 return proof,raw
