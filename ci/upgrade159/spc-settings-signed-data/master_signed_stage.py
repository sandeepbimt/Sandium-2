"""Additional signed-stage implementation: call only after actual fresh ABI/R8 reproduction."""
from pathlib import Path
import hashlib,json,zipfile,copy,stat,re,shutil,subprocess,sys,runpy,tempfile,gzip,time
OLD_ART={
'chrome/android/sandium_art_profile_derivation.json':('c1474c028be2c915830e5c15b615380bc96caeeffc42852ffea180fe412a8bfd','equivalence-report.json'),
'chrome/android/sandium_art_profile_derived.txt':('70a77aba773a3125ed25a7f121c9ed5bfd3d6930e3bb3235f24920715d6fe56d','derived-profile.txt'),
'chrome/android/sandium_art_profile_derived_exact_dex.json':('378e4b26f3307b6ebc0649c55455011b7224af3c3eafa2567a3697a4b60e0458','derived-exact-dex.json')}
def candidate_admission(original,here,data,b):
 a=copy.deepcopy(original);art=a['art'];root=here.parents[1];keys=set(art)
 for field,n in {'profile_path':'derived-profile.txt','exact_profile_input_path':'derived-exact-dex.json','derivation_path':'equivalence-report.json','equivalence_report_path':'equivalence-report.json','dex_receipt_path':'dex-receipt.json'}.items():
  p=data/n;rel=p.relative_to(root).as_posix();art[field]=rel;a['pinned_files'][rel]=b.sha(p)
 art['exact_profile_input_sha256']=b.sha(data/'derived-exact-dex.json')
 art['target_dex_receipt_sha256']=b.sha(data/'dex-receipt.json')
 art['dex_sha256']=b.js(data/'dex-receipt.json')['dex_sha256']
 b.need(set(art)==keys and all(a[k]==original[k] for k in original if k not in ('art','pinned_files')) and all(a['pinned_files'][k]==v for k,v in original['pinned_files'].items()),'original admission gates changed')
 dst=here/'spc-settings-combined-final-admission.json';b.need(not dst.exists(),'stale signed admission file');b.write(dst,a);return a,dst
def stage_art_about(src,inventory,data,original,root,number,b):
 before={n:(h,m) for n,h,m in inventory};changes={}
 for n,(old,fn) in OLD_ART.items():
  p=b.safe(src,n);b.need(before[n]==(old,stat.S_IMODE(p.stat().st_mode)) and b.sha(p)==old,'wrong old ART source '+n)
  p.write_bytes((data/fn).read_bytes());h=b.sha(data/fn)
  b.need(b.sha(p)==h and stat.S_IMODE(p.stat().st_mode)==before[n][1],'wrong final ART source/mode '+n);changes[n]=h
 about=runpy.run_path(str(b.safe(root,original['about_stage']['path'])))
 n='chrome/android/java/res/xml/about_chrome_preferences.xml';p=b.safe(src,n)
 b.need(before[n][0]==b.sha(p),'wrong baseline About input')
 raw=p.read_bytes();stock=about['verify'](raw,'2046');new=stock.replace(about['ANCHOR'],about['entry'](number)+about['ANCHOR'],1)
 b.need(about['verify'](new,number)==stock,'About inverse/reapply mismatch')
 p.write_bytes(new);changes[n]=b.sha(p)
 rows=[[n,changes.get(n,h),m] for n,h,m in inventory]
 return rows,changes
def verify_inventory(src,rows,b):
 for n,h,m in rows:
  p=b.safe(src,n);b.need((p.is_file() and b.sha(p)==h and stat.S_IMODE(p.stat().st_mode)==m) if h is not None else not p.exists(),'signed actual source drift '+n)
def copy_original_projection(proof,report,final_inventory,b):
 # Original verifier requires exactly its retained 2558-source admitted list,
 # with original baseline About preimage; the separately verified full actual
 # roster carries 6 new resources/classes and dynamic About/ART data.
 changes={n:h for n,h,m in final_inventory}
 for name in ('admitted-overlay-postimages.json','base64-native-owner-graph.json','m159-base64-compatibility.json','m159-style-compatibility.json','m159-compatibility-fixes.json','m159-omnibox-scrim-compatibility.json','m159-extensions-menu-compatibility.json','m159-sequence-token-compatibility.json','m159-sheet-back-compatibility.json','m159-client-hint-map-compatibility.json'):
  orig=proof/name;dest=report/name
  if name=='admitted-overlay-postimages.json':
   rows=b.js(orig);b.need(len(rows)==2558,'original overlay count changed')
   out=[[n,h if n=='chrome/android/java/res/xml/about_chrome_preferences.xml' else changes.get(n,h),m] for n,h,m in rows]
   b.write(dest,out)
  else:shutil.copyfile(orig,dest)
def zip_payload(path):
 with zipfile.ZipFile(path) as z:
  names=z.namelist()
  if len(names)!=len(set(names)):raise ValueError('duplicate APK entry')
  return {n:hashlib.sha256(z.read(n)).hexdigest() for n in names}
PRIOR_2162_PROOF='a5309324b7ae015d4a6b5beef68844e1f712d9b40c61a95855e5c55a95de38fe'
PRIOR_2162_INDEX='d8f6ec04bdc325f6e7463a13a97aa88b8f7b362f11b686dbcc10a51cb9f1b46f'
NATIVE_2162='030f71518c8b0e6388221313e74f2333f775543801afa6091ee54e67f8f1b33e'
UNSTRIPPED_2162='608ad32965f288271afaa4183e37641b589fd310edcdf0d5a453858c0e8dd998'
ROOT_2162='4d14c682de43786eb1ee6a0873b7cc142477ef41c0dda92bdcfc193a16ce280f/354'
SOURCE_2162='f7155829a03cdc366d46ded06e8f10e9e3d953fb9308835c533b5e9bfd51134a'
MANDATORY_2162='360b2be406de535c50fb72a6bd33e74760e585ba2e66cccc32d086b545e4f164'
def verify_prior_2162(data,report,out,b,native_sha,unstripped_sha):
 generic=data/'generic-current';p=generic/'actual-2162-native-proof.json';q=generic/'prior-2162-independent-native-index.json'
 b.need(b.sha(p)==PRIOR_2162_PROOF and b.sha(q)==PRIOR_2162_INDEX,'exact independent #2162 native proof/index changed')
 prior=b.js(p);idx=b.js(q);raw=idx['raw'];root=raw['actual_native_root']
 b.need(idx['actual_ci_success_verified'] is False and idx['native_compile_all_gates_verified'] is True and idx['transport_verified'] is False and idx['proof']==prior and idx['artifacts']['native-checkpoint-proof.json']['sha256']==PRIOR_2162_PROOF,'prior #2162 native proof is not exact independently verified compile-only receipt')
 b.need(prior['checkout']=='b8847a86d4d6fe8c2e1cc24035c2b04e606e7b70' and prior['native_job_number']==6274 and prior['native_job_uuid']=='3f937fd7-d91c-4778-9f74-a09148a06ac3' and prior['native_full_link_verified'] is True and prior['abi_safe_link_verified'] is True and prior['fresh_canonical_only_args'] is True and prior['actual_reachable_output_count']==39720 and raw['witnessed_count']==39720 and raw['local_count']==172 and raw['remote_count']==39548 and raw['required_count']==39720 and not prior['apk_produced'] and not prior['signing_attempted'] and not prior['dex_export_attempted'],'prior #2162 independently verified canonical native closure differs')
 b.need(prior['native_link_sha256']==NATIVE_2162!=native_sha==b.sha(out/'libchrome.so') and prior['unstripped_sha256']==UNSTRIPPED_2162!=unstripped_sha==b.sha(out/'lib.unstripped/libchrome.so') and prior['source_inventory_sha256']==SOURCE_2162==b.sha(report/'spc-pre-ui-source-postimages.json') and prior['native_object_postimages_sha256']==MANDATORY_2162==b.sha(generic/'prior-2162-native-object-postimages.json') and b.js(report/'starter-native-current-proof.json')['actual_strict_current_starter_owner_actions_verified'] is True,'current native/source/mandatory bytes not exact previous full fresh result')
 roots=b.js(report/'incremental-root-actions.json');current=roots['native']
 keys=('digest','action','rule','gn_target','cmdhash','outputs')
 b.need(root['digest']==ROOT_2162 and all(current[k]==root[k] for k in keys if k!='digest') and current['digest']!=root['digest'] and (current.get('is_remote') is True or current.get('cached') is True) and set(roots)=={'native','r8'},'actual current remote native link root differs from exact prior fresh root')
 b.need(prior['combined_source_admission_sha256']==b.sha(report/'combined-source-admission.json') and prior['direct_action_graph_sha256']==b.sha(report/'direct-action-graph.json') and prior['dex_graph_sha256']==b.sha(report/'dex-graph.json') and prior['generated_output_inventory_sha256']==b.sha(report/'generated-after.json') and prior['local_output_bytes_sha256']==b.sha(report/'incremental-local-output-bytes.json') and prior['args_sha256']==b.sha(out/'args.gn'),'actual same-source graph/gen/local/args differs from fully verified #2162')
 return prior

def signed_finish(*,src,out,sealed_out,proof,inventory,original,here,root,report,number,head,env,b,f,gen,dex,new_obj,native_sha,unstripped_sha,verify,seal_ok,source_rows,original_unsigned,metric_materialization,remote_command,run_logged,audit,action_graph,prior_verifier,current_art,worker_deadline,verify_pre_stock_native):
 data=here/'spc-settings-signed-data';prev=b.js(data/'admitted-master-unsigned-proof.json');dexrec=b.js(current_art/'dex-receipt.json');prof=b.js(current_art/'profgen-final.json')
 semantic=data/'semantic-current';native=runpy.run_path(str(semantic/'admit_genuine_native.py'))['gate'](semantic)
 replay=b.js(original_unsigned)
 b.need(replay['schema']=='sandium-m159-spc-full-refresh-stock-reproduction-v1' and replay['checkout']==head and replay['fresh_full_graph_replayed_current_workflow'] is True and replay['actual_fresh_stock_link_and_r8_materialized'] is True and replay['prior_semantic_native_checkpoint']==native['checkout'] and replay['prior_semantic_native_proof_sha256']==b.sha(semantic/native['native_lane_proof_filename']) and replay['actual_reachable_output_count']==39720 and replay['zero_action_reuse_verified'] is True,'current full canonical combined proof incomplete')
 prior2162=verify_prior_2162(data,report,out,b,native_sha,unstripped_sha)
 b.need(replay['prior_2162_native_proof_sha256']==PRIOR_2162_PROOF and replay['prior_2162_independent_index_sha256']==PRIOR_2162_INDEX and replay['actual_current_starter_native_link_and_protected_spc_objects_verified'] is True,'fresh actual exact prior complete native byte proof missing')
 closure=b.js(report/'abi-closure.json')
 b.need(closure['proof_kind']=='fresh_canonical_output_full_production_graph_materialization' and closure['abi_safe_link_verified'] is True and closure['actual_reachable_count']==39697 and closure['generated_output_count']==23 and closure['witnessed_count']==39720 and all(closure[k] is True for k in ('all_required_outputs_materialized','zero_action_reuse_verified','actual_link_action_verified','original_sealed_unchanged')) and not closure['hold_reasons'] and replay['current_fresh_abi_proof_sha256']==b.sha(report/'abi-closure.json') and replay['fresh_materialization_sha256']==b.sha(report/'full-fresh-materialization.json'),'current fresh canonical actual closure incomplete')
 b.need(replay['combined_source_admission_sha256']==b.sha(report/'combined-source-admission.json') and b.js(report/'combined-source-admission.json')['actual_source_inventory_sha256']==b.sha(report/'spc-pre-ui-source-postimages.json') and b.sha(report/'actual-source-postimages.json')==b.sha(data/'combined-full-ui/expected-combined-source-postimages.json'),'current combined source admission drift')
 b.need(replay['source_inventory_sha256']==b.sha(report/'actual-source-postimages.json') and replay['native_link_sha256']==native_sha and replay['unstripped_sha256']==unstripped_sha and replay['dex_export_receipt_sha256']==b.sha(report/'dex-export-receipt.json'),'current master actual output bindings differ')
 b.need(b.js(report/'incremental-local-output-bytes.json')==b.js(semantic/'native-actual-raw-reduction.json')['local_output_bytes'],'actual fresh native local output bytes differ')
 b.need(replay['current_root_action_receipt_sha256']==b.sha(report/'incremental-root-actions.json') and replay['actual_local_output_bytes_sha256']==b.sha(report/'incremental-local-output-bytes.json') and b.js(report/'incremental-local-output-bytes.json')==b.js(data/'admitted-master-local-bytes.json'),'current master local/root production evidence drift')
 b.need(b.js(report/'generated-after.json')==b.js(data/'admitted-master-generated.json') and b.js(report/'direct-action-graph.json')==b.js(data/'admitted-master-action-graph.json'),'actual master generated graph differs')
 b.need(prof['checkout']==head and prof['candidate_export_receipt_sha256']==b.sha(current_art/'dex-receipt.json')==b.sha(report/'dex-export-receipt.json') and prof['candidate_final_proof_sha256']==b.sha(report/'full-ui-dex-admission.json') and prof['candidate_dex_sha256']==dexrec['dex_archive_sha256'] and prof['candidate_dex_inner_sha256']==dexrec['dex_sha256'] and prof['equivalence_report_sha256']==b.sha(current_art/'equivalence-report.json') and prof['roundtrip_sha256']==b.sha(current_art/'profile-roundtrip.json') and prof['profgen_roundtrip_verified'] is True and prof['roundtrip_coverage']==1.0 and prof['flags_lost']==0 and prof['profile_sha256']==b.sha(current_art/'baseline.prof'),'actual master ART provenance mismatch')
 b.need(seal_ok(),'sealed baseline changed before signed stage')
 verify();rows,changes=stage_art_about(src,inventory,current_art,original,root,number,b);verify_inventory(src,rows,b)
 b.write(report/'final-actual-source-postimages.json',rows);copy_original_projection(proof,report,rows,b)
 a,admission=candidate_admission(original,here,current_art,b)
 # Only stock already-reviewed test signing action. No key/password supplied,
 # no signing graph changes, no signing fallback. Existing graph verifier must
 # produce exact same graph as authenticated #2046 prior.
 gn=out.parent.parent.parent/'depot_tools/gn'
 # Caller passes actual pinned depot via existing env PATH; derive from source
 # root's parent exactly as pinned M159 source workspace.
 gn=src.parent/'depot_tools/gn'
 run_logged([str(gn),'gen',str(out)],report/'signed-gn-gen.log',phase='spc-settings-numbered-about-art-gn',cwd=src,env=env,check=True)
 b.need(b.sha(out/'args.gn')==prev['args_sha256'],'final GN args drift')
 signing=original['signing_graph_verifier']
 run_logged([sys.executable,str(b.safe(root,signing['path'])),'--source',str(src),'--out',str(out),'--gn',str(gn),'--report',str(report/'stock-signing-graph.json')],report/'signing-graph.log',phase='stock-existing-test-signer-graph',cwd=src,env=env,check=True)
 b.need(b.js(report/'stock-signing-graph.json')==b.js(proof/'stock-signing-graph.json'),'stock signing graph changed')
 order=b.safe(root,'ci/upgrade159/stage_public_arm64_orderfile_m159.py')
 run_logged([sys.executable,str(order),str(src),'--verify-gn',str(gn),'--out',str(out)],report/'orderfile-gn.log',phase='spc-settings-final-orderfile',cwd=src,env=env,check=True)
 # Re-resolve the exact original 14-source feature-owner graph on the
 # actual final GN graph, using the pinned original resolver rather than
 # the new SPC-only mandatory object receipt. The original final verifier
 # and full_mode.validate_final_receipt both need actual owner identities.
 vf=original['final_verifier'];resolver=b.safe(root,vf['owner_resolver']['path'])
 b.need(b.sha(resolver)==vf['owner_resolver']['sha256'],'original owner resolver pin drift')
 ownerfn=runpy.run_path(str(resolver))['resolve']
 owners=ownerfn(src,out,src.parent/'depot_tools',b.safe(root,vf['prior_gates_path']))
 prior_owner=b.js(proof/'native-owner-graph.json')
 b.need(owners['targets'] and len(owners['targets'])==len(set(owners['targets'])) and {(x['source'],x['target']) for x in owners['owners']}=={(x['source'],x['target']) for x in prior_owner['owners']},'actual final original feature native owner identities drift')
 b.need(all(b.safe(out,t).is_file() and b.safe(out,t).stat().st_size>0 for t in owners['targets']),'actual original owning compiled object missing')
 b.write(report/'native-owner-graph.json',owners)
 out_apk=out/'apks/ChromePublic.apk';b.need(not out_apk.exists(),'unexpected preexisting candidate APK')
 b.need(time.monotonic()<worker_deadline-7*60,'HOLD: inadequate stock signing and final verification reserve')
 offline=verify_pre_stock_native()
 b.need(offline['zero_action_reuse_verified'] is True and offline['sealed_outputs_unchanged'] is True and offline==b.js(report/'pre-stock-offline-native-reuse.json') and b.sha(out/'libchrome.so')==native_sha and b.sha(out/'lib.unstripped/libchrome.so')==unstripped_sha,'actual pre-stock exact native zero-action or bytes drift')

 # build same canonical output: native and DEX actions should already have been
 # reproduced; About/profile changes now feed original stock APK action only.
 audits=[]
 for i in (1,2):
  metrics=report/('signed-metrics-'+str(i)+'.jsonl');log=report/('signed-compile-'+str(i)+'.log')
  budget=min(2400,int(worker_deadline-time.monotonic()-4*60));b.need(budget>=120,'HOLD: insufficient stock packaging and final independent verification reserve')
  result=run_logged(remote_command(out,str(metrics),'chrome_public_apk',budget,m159_extended=True),log,phase='spc-settings-stock-test-apk-'+str(i),cwd=src,env=env)
  if result.returncode==124:
   summaries=re.findall(r'Build Failure: \d+ done, (\d+) failed, (\d+) remaining',log.read_text());b.need(i==1 and summaries and summaries[-1][0]=='0' and int(summaries[-1][1])>0,'not clean bounded signed continuation')
  else:result.check_returncode()
  audits.append(audit(metrics,require_fresh=False));verify_inventory(src,rows,b)
  if result.returncode==0:break
 b.need(result.returncode==0 and out_apk.is_file(),'stock signed candidate incomplete')
 b.need(ownerfn(src,out,src.parent/'depot_tools',b.safe(root,vf['prior_gates_path']))==owners,'original feature graph drift during final stock signing target')

 b.write(report/'signed-remote-audits.json',audits)
 root_actions=b.js(report/'incremental-root-actions.json');root_repeats={};actual_stock_r8=[]
 reach=b.js(report/'native-production-reachable.json');native_required=set(reach['objects'])|{n.removeprefix('//out/SandiumM159Full/') for n in gen['generated']+gen['native_output']}
 for mp in sorted(report.glob('signed-metrics-*.jsonl')):
  with mp.open() as stream:
   for line in stream:
    row=json.loads(line) if line.strip() else {};outs=row.get('outputs')
    if not isinstance(outs,list) or row.get('no_exec') is True:continue
    b.need(not (set(outs)&native_required),'stock packaging rematerialized independently verified native output')
    for name,expected in root_actions.items():
     if set(outs)&set(expected['outputs']):
      b.need(name=='r8' and len(outs)==len(expected['outputs']) and set(outs)==set(expected['outputs']) and all(row.get(k)==expected[k] for k in ('action','rule','gn_target','cmdhash')) and re.fullmatch(r'[0-9a-f]{64}/[0-9]+',row.get('digest','')) and row.get('step_id') and (row.get('is_remote') is True or row.get('cached') is True) and row.get('is_local') is not True and not any(row.get(k) is True for k in ('err','scandeps_err','deps_log_err')),'actual stock rematerialized incorrect native/R8 root')
      root_repeats[name]=root_repeats.get(name,0)+1;actual_stock_r8.append({k:row.get(k) for k in ('step_id','action','rule','gn_target','cmdhash','digest','outputs','inputs','is_remote','cached')})
 b.need(root_repeats.get('r8',0)<=1,'duplicate stock R8 materialization')


 b.need(b.sha(out/'libchrome.so')==native_sha and b.sha(out/'lib.unstripped/libchrome.so')==unstripped_sha and all(b.sha(b.safe(out,t))==h for t,h in new_obj.items()),'signed packaging changed verified native outputs')
 # Exact candidate DEX jar/map and generated outputs still reproduced after
 # dynamic About/ART, not just final APK DEX matched.
 exporter=runpy.run_path(str(here/'export_m159_dex.py'));dg=exporter['resolve_graph'](src,out,src.parent/'depot_tools')
 b.need(dg==dex and {n:b.sha(b.safe(out,n)) for n in dg['jar_paths']}==dexrec['jar_inputs'] and b.sha(b.safe(out,dg['mapping_path']))==dexrec['r8_mapping_sha256'],'signed root changed exact final R8 graph/jar/map')
 b.need({name:record for name,raw,record in exporter['merge_dex']([b.safe(out,n) for n in dg['jar_paths']])}==dexrec['dex_records'],'signed R8 exact combined DEX drift')
 b.write(report/'stock-current-root-repeat-proof.json',{'actual_stock_root_repeats':root_repeats,'all_actual_stock_root_action_descriptors_exact':True,'actual_stock_r8_roots':actual_stock_r8,'actual_stock_r8_jar_map_inner_dex_exact':True,'no_native_materialization':True,'raw_metric_sha256':{p.name:b.sha(p) for p in sorted(report.glob('signed-metrics-*.jsonl'))}})
 b.need(all(b.sha(b.safe(out,n[2:].split('/'+out.name+'/',1)[1]))==v['sha256'] for n,v in b.js(data/'admitted-master-generated.json').items()),'signed packaging changed generated JNI/Mojo output')
 baseline=sealed_out/'apks/ChromePublic.apk'
 resource=runpy.run_path(str(data/'linked_resource_gate.py'))
 paths,graphs=resource['resource_paths'](src,out,gn,env)
 b.write(report/'resource-candidate-action-graphs.json',graphs)
 with zipfile.ZipFile(out_apk) as apkz,zipfile.ZipFile(paths['optimized']) as optz:
  b.need(resource['resource_entries'](apkz,True)==resource['resource_entries'](optz,True),'actual signed APK resource/manifest payload differs from current optimizer')
 aapt=src/'third_party/android_sdk/public/build-tools/37.0.0/aapt2'
 current_named=report/'candidate-resources-named.apk'
 subprocess.run([str(aapt),'convert','--output-format','binary','-o',str(current_named),str(paths['proto'])],check=True,timeout=180)
 with zipfile.ZipFile(out_apk) as apkz,zipfile.ZipFile(current_named) as named:
  b.need(apkz.read('AndroidManifest.xml')==named.read('AndroidManifest.xml'),'actual signed manifest not exact current named linked archive')
 verifier=runpy.run_path(str(data/'verify_resource_delta.py'))
 current_dump=subprocess.check_output([str(aapt),'dump','resources',str(current_named)],text=True,timeout=180)
 current_symbols,current_ids=verifier['parse'](current_dump)
 current_binding=verifier['linked_symbol_proof'](current_dump,paths['emitted_ids'].read_text(),paths['rtxt'].read_text())
 resource_result={'schema':'sandium-fast-current-linked-resource-proof-v1','actual_signed_resources_match_current_optimizer':True,'actual_signed_manifest_matches_current_named_archive':True,'actual_linked_symbol_bindings':[current_binding],'actual_optimizer_output_sha256':b.sha(paths['optimized']),'actual_optimizer_proto_sha256':b.sha(paths['proto']),'actual_link_rtxt_sha256':b.sha(paths['rtxt']),'actual_link_emitted_ids_sha256':b.sha(paths['emitted_ids']),'actual_resource_pathmap_sha256':b.sha(paths['pathmap']),'historical_apk_comparison_performed':False}
 # Only current APK bytes: exact current native, current final R8/DEX and
 # independently derived current ART. No old APK path/resource comparison.
 payload=zip_payload(out_apk)
 b.need(payload['lib/arm64-v8a/libchrome.so']==native_sha and payload['assets/art-profile/baseline.prof']==prof['profile_sha256'],'actual signed native/current ART payload drift')
 b.need({n:h for n,h in payload.items() if re.fullmatch(r'classes(?:[2-9]|[1-9][0-9]+)?\.dex',n)}==dexrec['dex_sha256'],'actual signed current DEX payload drift')
 resource_result['actual_current_native_dex_art_bytes_verified']=True
 b.write(report/'resource-delta.json',resource_result)
 with zipfile.ZipFile(out_apk) as actual_apk:b.need(actual_apk.testzip() is None,'actual signed APK ZIP CRC failure')
 f.ART=report;f.independent_apk_gate(out_apk,a,env)
 compat=runpy.run_path(str(data/'master_compatibility_projection.py'))
 final=compat['run_original'](prior_verifier,src,out,out_apk,admission,report/'apk-receipt.json',source_rows,here/'spc-lens-native-ui.patch',original['final_verifier']['sha256'],data/'master.patch',b.js(data/'master-source-hashes.json'))
 f.validate_final_receipt(head,a,out_apk)
 b.need(final['all_reviewed_feature_proofs_verified'] and len(final['verified_feature_gate_ids'])==17 and final['apk_signature_verified'],'all original gates not proved')
 b.need(final['verified_feature_gate_ids']==a['final_verifier']['required_feature_gate_ids'] and final['apk_signer_sha256']=='32a2fc74d731105859e5a85df16d95f102d85b22099b8064c5d8915c61dad1e0' and final['apk_package']=='io.github.sandeepbimt.raws' and final['apk_version']=='159.0.8154.113' and final['apk_abis']==['arm64-v8a'],'actual stock signer/package/version/17 feature gates changed')
 actual_profile=b.js(report/'art-profile-final-verified.json')
 b.need(actual_profile['profile_sha256']==prof['profile_sha256'] and actual_profile['independent_regeneration_byte_equal'] is True,'actual signed profile independent proof mismatch')
 verify_inventory(src,rows,b)
 b.need(b.sha(baseline)==prev['restore_apk_sha256'],'original sealed APK changed')
 receipt={'schema':'sandium-m159-spc-settings-full-isolated-test-apk-v1','checkout':head,'pipeline_number':int(number),'apk_sha256':b.sha(out_apk),'apk_bytes':out_apk.stat().st_size,'unsigned_proof_sha256':b.sha(data/'admitted-master-unsigned-proof.json'),'combined_art_proof_sha256':b.sha(current_art/'profgen-final.json'),'master_incremental_reproduction_sha256':b.sha(original_unsigned),'prior_semantic_native_pipeline':native['pipeline'],'native_semantic_proof_sha256':b.sha(semantic/native['native_lane_proof_filename']),'native_actual_index_sha256':b.sha(semantic/'native-actual-index.json'),'current_fresh_abi_pipeline':int(number),'historical_apk_resource_or_path_comparison_performed':False,'prior_2162_native_proof_sha256':PRIOR_2162_PROOF,'prior_2162_independent_index_sha256':PRIOR_2162_INDEX,'actual_current_starter_native_link_and_protected_spc_objects_verified':True,'stock_current_root_repeat_proof_sha256':b.sha(report/'stock-current-root-repeat-proof.json'),'pre_stock_native_zero_action_sha256':b.sha(report/'pre-stock-offline-native-reuse.json'),'current_fresh_abi_proof_sha256':b.sha(report/'abi-closure.json'),'current_fresh_materialization_sha256':b.sha(report/'full-fresh-materialization.json'),'combined_source_admission_sha256':b.sha(report/'combined-source-admission.json'),'fresh_full_graph_replayed_current_workflow':True,'actual_full_refresh_slices':replay['actual_full_refresh_slices'],'compatibility_projection_sha256':b.sha(report/'compatibility-retained-exact-replay.json'),'resource_delta_sha256':b.sha(report/'resource-delta.json'),'final_apk_receipt_sha256':b.sha(report/'apk-receipt.json'),'native_link_sha256':native_sha,'test_only':True,'runtime_verified':False,'quality_gate_complete':False}
 with tempfile.TemporaryDirectory(prefix='verified-combined-',dir=report.parent) as temp:
  stage=Path(temp)/'verified';stage.mkdir();dest=stage/('Sandium-'+str(number)+'.apk');shutil.copyfile(out_apk,dest);b.need(b.sha(dest)==receipt['apk_sha256'],'candidate artifact copy drift')
  b.write(stage/'candidate-receipt.json',receipt);b.need(not (report/'verified').exists(),'candidate already exists')
  stage.rename(report/'verified')
 print('SANDIUM_COMBINED_SIGNED_TEST_APK_VERIFIED',flush=True)
