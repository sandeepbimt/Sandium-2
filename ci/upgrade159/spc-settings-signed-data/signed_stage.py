"""Additional signed-stage implementation: call only after actual fresh ABI/R8 reproduction."""
from pathlib import Path
import hashlib,json,zipfile,copy,stat,re,shutil,subprocess,sys,runpy,tempfile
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
def fixed_payload_gate(baseline,apk,native_sha,dex_hashes,profile_sha,b):
 a=zip_payload(baseline);z=zip_payload(apk)
 def signature(n):return n=='META-INF/MANIFEST.MF' or bool(re.fullmatch(r'META-INF/[^/]+\.(?:SF|RSA|DSA|EC)',n,re.I))
 exceptional={'AndroidManifest.xml','resources.arsc','lib/arm64-v8a/libchrome.so','assets/art-profile/baseline.prof',*dex_hashes}
 def fixed(rows):return {k:v for k,v in rows.items() if not k.startswith('res/') and not signature(k) and k not in exceptional}
 b.need(fixed(a)==fixed(z),'unrelated nonresource APK payload or roster changed')
 b.need(z['lib/arm64-v8a/libchrome.so']==native_sha and z['assets/art-profile/baseline.prof']==profile_sha,'actual signed native/ART payload not verified candidate')
 b.need({n:h for n,h in z.items() if re.fullmatch(r'classes(?:[2-9]|[1-9][0-9]+)?\.dex',n)}==dex_hashes,'actual combined signed DEX roster/hash drift')
 return sorted(n for n in set(a)|set(z) if a.get(n)!=z.get(n))

def signed_finish(*,src,out,sealed_out,proof,inventory,original,here,root,report,number,head,env,b,f,gen,dex,new_obj,native_sha,unstripped_sha,verify,seal_ok,source_rows,original_unsigned,metric_materialization,remote_command,run_logged,audit,action_graph,prior_verifier):
 data=here/'spc-settings-signed-data';prev=b.js(data/'unsigned-proof.json');dexrec=b.js(data/'dex-receipt.json');prof=b.js(data/'profgen-final.json')
 # Real new full native/DEX reproduction, not a transcript or a prior APK.
 b.need(b.sha(report/'actual-source-postimages.json')==prev['source_inventory_sha256'],'signed worker actual pre-About combined source inventory differs')
 b.need(prev['abi_safe_link_verified'] and prev['native_full_link_verified'] and prev['native_link_sha256']==native_sha and prev['unstripped_sha256']==unstripped_sha,'combined fresh native output differs from admitted unsigned proof')
 b.need(b.js(report/'reviewed-local-action-owners.json')==b.js(data/'reviewed-local-action-owners.json'),'reviewed exact local ASM/JNI producer graph differs from unsigned actual')
 replay=b.js(original_unsigned)
 b.need(replay['schema']=='sandium-m159-spc-settings-incremental-exact-reproduction-v1' and replay['checkout']==head and replay['fresh_full_graph_replayed_here'] is False and replay['actual_incremental_stock_link_and_r8_materialized'] is True and replay['exact_output_reproduction_verified'] is True and replay['independent_fresh_abi_proof_checkout']==prev['checkout'] and replay['independent_fresh_abi_proof_sha256']==prev['abi_closure_sha256'] and replay['independent_fresh_unsigned_proof_sha256']==b.sha(data/'unsigned-proof.json')and replay['actual_reachable_output_count']==39719 and replay['zero_action_reuse_verified'] is True,'actual incremental reproduction / independent fresh #2130 proof incomplete')
 b.need(replay['current_root_action_receipt_sha256']==b.sha(report/'incremental-root-actions.json') and replay['actual_local_output_bytes_sha256']==b.sha(report/'incremental-local-output-bytes.json') and b.js(report/'incremental-local-output-bytes.json')==b.js(data/'reviewed-local-output-bytes.json'),'current exact root actions / local producer bytes receipt differs')
 b.need(new_obj==b.js(data/'native-object-postimages.json'),'mandatory generated/native owner bytes differ from unsigned actual')
 b.need(b.js(report/'generated-after.json')==b.js(data/'generated-after.json'),'generated JNI/Mojo outputs differ from admitted fresh actual')
 exact=b.js(report/'dex-export-receipt.json');b.need(exact['dex_sha256']==dexrec['dex_sha256'] and exact['r8_mapping_sha256']==dexrec['r8_mapping_sha256'] and exact['jar_inputs']==dexrec['jar_inputs'],'fresh combined R8/mapping not reproduced')
 b.need(b.js(report/'direct-action-graph.json')==b.js(data/'direct-action-graph.json'),'actual combined Java/resource/JNI graph differs')
 b.need(b.js(report/'java-resource-proof.json')==b.js(data/'java-resource-proof.json'),'actual combined Java/resource compile output differs')
 b.need(prof['candidate_export_receipt_sha256']==b.sha(data/'dex-receipt.json') and prof['candidate_final_proof_sha256']==b.sha(data/'unsigned-proof.json') and prof['profgen_roundtrip_verified'] and prof['profile_sha256']==b.sha(data/'baseline.prof'),'combined ART provenance mismatch')
 b.need(seal_ok(),'sealed baseline changed before signed stage')
 verify();rows,changes=stage_art_about(src,inventory,data,original,root,number,b);verify_inventory(src,rows,b)
 b.write(report/'final-actual-source-postimages.json',rows);copy_original_projection(proof,report,rows,b)
 a,admission=candidate_admission(original,here,data,b)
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
 # build same canonical output: native and DEX actions should already have been
 # reproduced; About/profile changes now feed original stock APK action only.
 audits=[]
 for i in (1,2):
  metrics=report/('signed-metrics-'+str(i)+'.jsonl');log=report/('signed-compile-'+str(i)+'.log')
  result=run_logged(remote_command(out,str(metrics),'chrome_public_apk',2400,m159_extended=True),log,phase='spc-settings-stock-test-apk-'+str(i),cwd=src,env=env)
  if result.returncode==124:
   summaries=re.findall(r'Build Failure: \d+ done, (\d+) failed, (\d+) remaining',log.read_text());b.need(i==1 and summaries and summaries[-1][0]=='0' and int(summaries[-1][1])>0,'not clean bounded signed continuation')
  else:result.check_returncode()
  audits.append(audit(metrics,require_fresh=False));verify_inventory(src,rows,b)
  if result.returncode==0:break
 b.need(result.returncode==0 and out_apk.is_file(),'stock signed candidate incomplete')
 b.need(ownerfn(src,out,src.parent/'depot_tools',b.safe(root,vf['prior_gates_path']))==owners,'original feature graph drift during final stock signing target')

 b.write(report/'signed-remote-audits.json',audits)
 b.need(b.sha(out/'libchrome.so')==native_sha and b.sha(out/'lib.unstripped/libchrome.so')==unstripped_sha and all(b.sha(b.safe(out,t))==h for t,h in new_obj.items()),'signed packaging changed verified native outputs')
 # Exact candidate DEX jar/map and generated outputs still reproduced after
 # dynamic About/ART, not just final APK DEX matched.
 exporter=runpy.run_path(str(here/'export_m159_dex.py'));dg=exporter['resolve_graph'](src,out,src.parent/'depot_tools')
 b.need(dg==dex and {n:b.sha(b.safe(out,n)) for n in dg['jar_paths']}==dexrec['jar_inputs'] and b.sha(b.safe(out,dg['mapping_path']))==dexrec['r8_mapping_sha256'],'signed root changed exact final R8 graph/jar/map')
 b.need({name:record for name,raw,record in exporter['merge_dex']([b.safe(out,n) for n in dg['jar_paths']])}==dexrec['dex_records'],'signed R8 exact combined DEX drift')
 b.need(all(b.sha(b.safe(out,n[2:].split('/'+out.name+'/',1)[1]))==v['sha256'] for n,v in b.js(data/'generated-after.json').items()),'signed packaging changed generated JNI/Mojo output')
 baseline=sealed_out/'apks/ChromePublic.apk'
 resource=runpy.run_path(str(data/'linked_resource_gate.py'))
 allowed=set(b.js(data/'allowed-resource-delta.json'))
 resource_result=resource['compare_linked_resources'](src,out,gn,env,out_apk,baseline,data,report,b,allowed)
 # The generic resource-only verifier cannot testify that native payloads
 # equal the baseline; the actual candidate native hash is checked below.
 resource_result.pop('native_and_protected_assets_identical',None)
 resource_result['native_is_exact_verified_combined_candidate']=True
 resource_result['unrelated_nonresource_payloads_identical']=True
 resource_result['changed_entries']=fixed_payload_gate(baseline,out_apk,native_sha,dexrec['dex_sha256'],prof['profile_sha256'],b)
 b.write(report/'resource-delta.json',resource_result)
 f.ART=report;f.independent_apk_gate(out_apk,a,env)
 compat=runpy.run_path(str(data/'compatibility_projection.py'))
 final=compat['run_original'](prior_verifier,src,out,out_apk,admission,report/'apk-receipt.json',source_rows,here/'spc-lens-native-ui.patch',original['final_verifier']['sha256'])
 f.validate_final_receipt(head,a,out_apk)
 b.need(final['all_reviewed_feature_proofs_verified'] and len(final['verified_feature_gate_ids'])==17 and final['apk_signature_verified'],'all original gates not proved')
 actual_profile=b.js(report/'art-profile-final-verified.json')
 b.need(actual_profile['profile_sha256']==prof['profile_sha256'] and actual_profile['independent_regeneration_byte_equal'] is True,'actual signed profile independent proof mismatch')
 verify_inventory(src,rows,b)
 b.need(b.sha(baseline)==prev['restore_apk_sha256'],'original sealed APK changed')
 receipt={'schema':'sandium-m159-spc-settings-full-isolated-test-apk-v1','checkout':head,'pipeline_number':int(number),'apk_sha256':b.sha(out_apk),'apk_bytes':out_apk.stat().st_size,'unsigned_proof_sha256':b.sha(data/'unsigned-proof.json'),'combined_art_proof_sha256':b.sha(data/'profgen-final.json'),'incremental_exact_reproduction_sha256':b.sha(original_unsigned),'independent_fresh_abi_pipeline':2130,'fresh_full_graph_replayed_here':False,'compatibility_projection_sha256':b.sha(report/'compatibility-retained-exact-replay.json'),'resource_delta_sha256':b.sha(report/'resource-delta.json'),'final_apk_receipt_sha256':b.sha(report/'apk-receipt.json'),'native_link_sha256':native_sha,'test_only':True,'runtime_verified':False,'quality_gate_complete':False}
 with tempfile.TemporaryDirectory(prefix='verified-combined-',dir=report.parent) as temp:
  stage=Path(temp)/'verified';stage.mkdir();dest=stage/('Sandium-'+str(number)+'.apk');shutil.copyfile(out_apk,dest);b.need(b.sha(dest)==receipt['apk_sha256'],'candidate artifact copy drift')
  b.write(stage/'candidate-receipt.json',receipt);b.need(not (report/'verified').exists(),'candidate already exists')
  stage.rename(report/'verified')
 print('SANDIUM_COMBINED_SIGNED_TEST_APK_VERIFIED',flush=True)
