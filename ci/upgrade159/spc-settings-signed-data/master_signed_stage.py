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
def fixed_payload_gate(baseline,apk,native_sha,dex_hashes,profile_sha,b):
 a=zip_payload(baseline);z=zip_payload(apk)
 def signature(n):return n=='META-INF/MANIFEST.MF' or bool(re.fullmatch(r'META-INF/[^/]+\.(?:SF|RSA|DSA|EC)',n,re.I))
 exceptional={'AndroidManifest.xml','resources.arsc','lib/arm64-v8a/libchrome.so','assets/art-profile/baseline.prof',*dex_hashes}
 def fixed(rows):return {k:v for k,v in rows.items() if not k.startswith('res/') and not signature(k) and k not in exceptional}
 b.need(fixed(a)==fixed(z),'unrelated nonresource APK payload or roster changed')
 b.need(z['lib/arm64-v8a/libchrome.so']==native_sha and z['assets/art-profile/baseline.prof']==profile_sha,'actual signed native/ART payload not verified candidate')
 b.need({n:h for n,h in z.items() if re.fullmatch(r'classes(?:[2-9]|[1-9][0-9]+)?\.dex',n)}==dex_hashes,'actual combined signed DEX roster/hash drift')
 return sorted(n for n in set(a)|set(z) if a.get(n)!=z.get(n))


# The #2162 transport FAILED; independently verified full current native build
# proof is retained. Reproducing the exact native binary is admission, never
# claiming this incremental worker itself replayed all 39,720 actions.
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
 b.need(prior['native_link_sha256']==native_sha==NATIVE_2162==b.sha(out/'libchrome.so') and prior['unstripped_sha256']==unstripped_sha==UNSTRIPPED_2162==b.sha(out/'lib.unstripped/libchrome.so') and prior['source_inventory_sha256']==SOURCE_2162==b.sha(report/'actual-source-postimages.json') and prior['native_object_postimages_sha256']==MANDATORY_2162==b.sha(report/'native-object-postimages.json'),'current native/source/mandatory bytes not exact previous full fresh result')
 roots=b.js(report/'incremental-root-actions.json');current=roots['native']
 keys=('digest','action','rule','gn_target','cmdhash','outputs')
 b.need(root['digest']==ROOT_2162 and all(current[k]==root[k] for k in keys) and (current.get('is_remote') is True or current.get('cached') is True) and set(roots)=={'native','r8'},'actual current remote native link root differs from exact prior fresh root')
 b.need(prior['combined_source_admission_sha256']==b.sha(report/'combined-source-admission.json') and prior['direct_action_graph_sha256']==b.sha(report/'direct-action-graph.json') and prior['dex_graph_sha256']==b.sha(report/'dex-graph.json') and prior['generated_output_inventory_sha256']==b.sha(report/'generated-after.json') and prior['local_output_bytes_sha256']==b.sha(report/'incremental-local-output-bytes.json') and prior['args_sha256']==b.sha(out/'args.gn'),'actual same-source graph/gen/local/args differs from fully verified #2162')
 return prior
def verify_targeted(data,report,out,b):
 generic=data/'generic-current';helper=runpy.run_path(str(generic/'diagnostic_scope.py'));five=helper['scope'](generic/'representative-five.json','five');full=helper['scope'](generic/'targeted-scope.json','all')
 b.need(len(five)==5 and len(full)==719 and set(five)<=set(full) and all(five[n]==full[n] for n in five),'exact sample/719 current action scope mismatch')
 def actual(name,rows):
  p=report/name;rec=b.js(p);raw=rec['raw_metric_sha256']
  b.need(isinstance(raw,dict) and raw and all(Path(n).name==n and re.fullmatch(r'[A-Za-z0-9_.-]+\.jsonl',n) and (report/n).is_file() and not (report/n).is_symlink() and b.sha(report/n)==h for n,h in raw.items()),'actual bounded targeted metric receipt hash/roster')
  rerun=helper['verify_actual']([report/n for n in sorted(raw)],rows,out=out)
  keys=('schema','actual_requested_count','actual_witness_count','wrong_current_action_digest_or_identity','duplicate','missing','build_failures','all_sample_actions_exact','raw_metric_sha256','outputs','full_abi_or_native_link_admitted','signing_attempted')
  b.need(all(rec[k]==rerun[k] for k in keys) and rec['all_sample_actions_exact'] is True and rec['actual_witness_count']==len(rows) and not rec['full_abi_or_native_link_admitted'] and not rec['signing_attempted'],'actual targeted current action proof failed independent re-reduction')
  return rec
 x=actual('targeted-five-current-native-actions.json',five);y=actual('targeted-full-current-native-actions.json',full)
 b.need(all(y['outputs'][n]==x['outputs'][n] for n in five),'five sample evidence differs from full targeted union')
 return {'actual_targeted_scope_count':719,'actual_five_sample_count':5,'all_current_action_digests_and_file_bytes_verified':True,'targeted_five_receipt_sha256':b.sha(report/'targeted-five-current-native-actions.json'),'targeted_full_receipt_sha256':b.sha(report/'targeted-full-current-native-actions.json'),'full_fresh_graph_replayed_here':False}
def verify_stock_targeted_metrics(metrics,data,report,b):
 generic=data/'generic-current';helper=runpy.run_path(str(generic/'diagnostic_scope.py'));rows=helper['scope'](generic/'targeted-scope.json','all')
 roots=b.js(report/'incremental-root-actions.json');rootout=set(roots['native']['outputs']);r8out=set(roots['r8']['outputs']);tracked=set(rows);materialized=0
 for p in metrics:
  b.need(p.is_file() and 0<p.stat().st_size<=512*1024**2,'stock raw action metrics missing')
  with p.open() as f:
   for l in f:
    row=json.loads(l) if l.strip() else {};outputs=row.get('outputs')
    if not isinstance(outputs,list) or row.get('no_exec') is True:continue
    for n in set(outputs)&tracked:
     w=rows[n];b.need(outputs==w['outputs'] and row.get('digest')==w['expected_digest'] and all(row.get(k)==w[k] for k in ('action','rule','cmdhash')) and (row.get('is_remote') is True or row.get('cached') is True) and row.get('is_local') is not True,'stock action rematerialized tracked object with stale digest')
     materialized+=1
    for root,group in ((roots['native'],rootout),(roots['r8'],r8out)):
     if group&set(outputs):
      b.need(set(outputs)==group and len(outputs)==len(group) and all(row.get(k)==root[k] for k in ('digest','action','rule','cmdhash','gn_target','outputs')) and (row.get('is_remote') is True or row.get('cached') is True) and row.get('is_local') is not True,'stock action root drifted from verified exact current root')
 return {'stock_tracked_object_materializations':materialized,'all_stock_tracked_or_root_action_materializations_exact':True,'raw_metric_sha256':{p.name:b.sha(p) for p in metrics}}

def signed_finish(*,src,out,sealed_out,proof,inventory,original,here,root,report,number,head,env,b,f,gen,dex,new_obj,native_sha,unstripped_sha,verify,seal_ok,source_rows,original_unsigned,metric_materialization,remote_command,run_logged,audit,action_graph,prior_verifier,current_art,worker_deadline,verify_pre_stock_native):
 data=here/'spc-settings-signed-data';prev=b.js(data/'admitted-master-unsigned-proof.json');dexrec=b.js(current_art/'dex-receipt.json');prof=b.js(current_art/'profgen-final.json')
 semantic=data/'semantic-current';native=runpy.run_path(str(semantic/'admit_genuine_native.py'))['gate'](semantic)
 replay=b.js(original_unsigned)
 b.need(replay['schema']=='sandium-m159-spc-targeted-stock-reproduction-v1' and replay['checkout']==head and replay['fresh_full_graph_replayed_here'] is False and replay['actual_targeted_scope_reproduced'] is True and replay['prior_2162_native_proof_sha256']==PRIOR_2162_PROOF and replay['prior_2162_independent_index_sha256']==PRIOR_2162_INDEX and replay['zero_action_reuse_verified'] is True,'current exact targeted stock/native proof incomplete')
 prior2162=verify_prior_2162(data,report,out,b,native_sha,unstripped_sha)
 targeted=verify_targeted(data,report,out,b)
 b.need(replay['targeted_five_receipt_sha256']==targeted['targeted_five_receipt_sha256'] and replay['targeted_full_receipt_sha256']==targeted['targeted_full_receipt_sha256'],'actual targeted proof receipts differ')
 b.need(replay['combined_source_admission_sha256']==b.sha(report/'combined-source-admission.json') and b.js(report/'combined-source-admission.json')['actual_source_inventory_sha256']==b.sha(report/'actual-source-postimages.json'),'current combined source admission drift')
 b.need(replay['source_inventory_sha256']==b.sha(report/'actual-source-postimages.json') and replay['native_link_sha256']==native_sha and replay['unstripped_sha256']==unstripped_sha and replay['dex_export_receipt_sha256']==b.sha(report/'dex-export-receipt.json'),'current master actual output bindings differ')
 b.need(b.js(report/'incremental-local-output-bytes.json')==b.js(semantic/'native-actual-raw-reduction.json')['local_output_bytes'],'actual fresh native local output bytes differ')
 b.need(replay['current_root_action_receipt_sha256']==b.sha(report/'incremental-root-actions.json') and replay['actual_local_output_bytes_sha256']==b.sha(report/'incremental-local-output-bytes.json') and b.js(report/'incremental-local-output-bytes.json')==b.js(data/'admitted-master-local-bytes.json'),'current master local/root production evidence drift')
 b.need(b.js(report/'generated-after.json')==b.js(data/'admitted-master-generated.json') and b.js(report/'direct-action-graph.json')==b.js(data/'admitted-master-action-graph.json'),'actual master generated graph differs')
 b.need(prof['checkout']==prev['checkout'] and prof['candidate_export_receipt_sha256']==b.sha(current_art/'dex-receipt.json')==prev['dex_export_receipt_sha256'] and prof['candidate_final_proof_sha256']==b.sha(data/'admitted-master-unsigned-proof.json') and prof['candidate_dex_sha256']==dexrec['dex_archive_sha256'] and prof['candidate_dex_inner_sha256']==dexrec['dex_sha256'] and prof['equivalence_report_sha256']==b.sha(current_art/'equivalence-report.json') and prof['roundtrip_sha256']==b.sha(current_art/'profile-roundtrip.json') and prof['profgen_roundtrip_verified'] is True and prof['roundtrip_coverage']==1.0 and prof['flags_lost']==0 and prof['profile_sha256']==b.sha(current_art/'baseline.prof'),'actual master ART provenance mismatch')
 runpy.run_path(str(semantic/'verify_prior_and_hosts.py'))['check_current_dex'](semantic,report)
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
 b.need(time.monotonic()<worker_deadline-7*60,'HOLD: inadequate stock packaging/final verification reserve')
 offline=verify_pre_stock_native()
 b.need(offline['zero_action_reuse_verified'] is True and offline['sealed_outputs_unchanged'] is True and b.js(report/'pre-stock-offline-native-reuse.json')==offline,'stock pre-sign actual native zero-action proof missing')
 b.need(b.sha(out/'libchrome.so')==NATIVE_2162 and b.sha(out/'lib.unstripped/libchrome.so')==UNSTRIPPED_2162 and verify_targeted(data,report,out,b)==targeted,'pre-stock actual targeted/native bytes drift')
 b.write(report/'pre-stock-targeted-native-verification.json',dict(targeted,verified_native_sha256=native_sha,verified_unstripped_sha256=unstripped_sha,zero_action_receipt_sha256=b.sha(report/'pre-stock-offline-native-reuse.json')))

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
 after=verify_targeted(data,report,out,b);b.need(after==targeted,'actual targeted current file/digest proof changed during stock')
 stock=verify_stock_targeted_metrics(sorted(report.glob('signed-metrics-*.jsonl')),data,report,b)
 b.write(report/'post-stock-targeted-native-verification.json',dict(after,verified_native_sha256=b.sha(out/'libchrome.so'),verified_unstripped_sha256=b.sha(out/'lib.unstripped/libchrome.so'),stock_raw_actions=stock))

 b.need(b.sha(out/'libchrome.so')==native_sha and b.sha(out/'lib.unstripped/libchrome.so')==unstripped_sha and all(b.sha(b.safe(out,t))==h for t,h in new_obj.items()),'signed packaging changed verified native outputs')
 # Exact candidate DEX jar/map and generated outputs still reproduced after
 # dynamic About/ART, not just final APK DEX matched.
 exporter=runpy.run_path(str(here/'export_m159_dex.py'));dg=exporter['resolve_graph'](src,out,src.parent/'depot_tools')
 b.need(dg==dex and {n:b.sha(b.safe(out,n)) for n in dg['jar_paths']}==dexrec['jar_inputs'] and b.sha(b.safe(out,dg['mapping_path']))==dexrec['r8_mapping_sha256'],'signed root changed exact final R8 graph/jar/map')
 b.need({name:record for name,raw,record in exporter['merge_dex']([b.safe(out,n) for n in dg['jar_paths']])}==dexrec['dex_records'],'signed R8 exact combined DEX drift')
 b.need(all(b.sha(b.safe(out,n[2:].split('/'+out.name+'/',1)[1]))==v['sha256'] for n,v in b.js(data/'admitted-master-generated.json').items()),'signed packaging changed generated JNI/Mojo output')
 baseline=sealed_out/'apks/ChromePublic.apk'
 resource=runpy.run_path(str(data/'linked_resource_gate.py'))
 allowed=set(b.js(data/'master-allowed-resource-delta.json'))
 resource_result=resource['compare_linked_resources'](src,out,gn,env,out_apk,baseline,data,report,b,allowed)
 # The generic resource-only verifier cannot testify that native payloads
 # equal the baseline; the actual candidate native hash is checked below.
 resource_result.pop('native_and_protected_assets_identical',None)
 resource_result['native_is_exact_verified_combined_candidate']=True
 resource_result['unrelated_nonresource_payloads_identical']=True
 resource_result['changed_entries']=fixed_payload_gate(baseline,out_apk,native_sha,dexrec['dex_sha256'],prof['profile_sha256'],b)
 b.write(report/'resource-delta.json',resource_result)
 import urllib.request
 with tempfile.TemporaryDirectory(prefix='sandium-2150-named-resource-') as tmp:
  prior_named=Path(tmp)/'prior-named.apk'
  url='https://output.circle-artifacts.com/output/job/b5fc87b0-1d46-4d02-9038-d1e77f36ebca/artifacts/0/sandium-spc-settings-combined-signed/candidate-resources-named.apk'
  size=36948107;digest=hashlib.sha256();count=0
  with urllib.request.urlopen(url,timeout=90) as remote,prior_named.open('xb') as file:
   while raw:=remote.read(1024*1024):
    count+=len(raw);b.need(count<=size,'prior named resource archive exceeded exact size');digest.update(raw);file.write(raw)
  b.need(count==size and digest.hexdigest()=='f620467f7b1ba19b1063cdf98b245113552755082cf9629d7d23f3af93ce6b2d','wrong actual prior #2150 named resource archive')
  verifier=runpy.run_path(str(data/'verify_resource_delta.py'))
  aapt=src/'third_party/android_sdk/public/build-tools/37.0.0/aapt2'
  prior_allowed=set()
  prior_result=verifier['verify'](aapt,prior_named,report/'candidate-resources-named.apk',prior_allowed,resource_only=True)
  b.need(prior_result['candidate_resources']==prior_result['baseline_resources'],'native-only named resource identity count differs')
  old_named=zip_payload(prior_named);new_named=zip_payload(report/'candidate-resources-named.apk')
  b.need(set(old_named)==set(new_named) and {n for n in old_named if old_named[n]!=new_named[n]}=={'res/xml/about_chrome_preferences.xml'},'native-only named resource delta not exact About only')
  b.write(report/'prior-2150-about-only-resource-delta.json',prior_result)
 f.ART=report;f.independent_apk_gate(out_apk,a,env)
 compat=runpy.run_path(str(data/'master_compatibility_projection.py'))
 final=compat['run_original'](prior_verifier,src,out,out_apk,admission,report/'apk-receipt.json',source_rows,here/'spc-lens-native-ui.patch',original['final_verifier']['sha256'],data/'master.patch',b.js(data/'master-source-hashes.json'))
 f.validate_final_receipt(head,a,out_apk)
 b.need(final['all_reviewed_feature_proofs_verified'] and len(final['verified_feature_gate_ids'])==17 and final['apk_signature_verified'],'all original gates not proved')
 old_final=b.js(data/'prior-2140-apk-receipt.json')
 b.need(final['verified_feature_gate_ids']==old_final['verified_feature_gate_ids'] and final['apk_signer_sha256']==old_final['apk_signer_sha256']=='32a2fc74d731105859e5a85df16d95f102d85b22099b8064c5d8915c61dad1e0' and final['apk_package']==old_final['apk_package'] and final['apk_version']==old_final['apk_version'] and final['apk_abis']==old_final['apk_abis'],'actual final original signer, package, version or gates changed')
 prior_raw=gzip.decompress((data/'prior-2140-apk-entry-inventory.json.gz').read_bytes());b.need(hashlib.sha256(prior_raw).hexdigest()=='3428aeaab8a6db172cc1a57060db4f111a3ae5f8f5a9038bee507a7caee1ce6e','actual prior APK inventory content hash drift')
 old_inv=json.loads(prior_raw);b.need(old_inv['apk_sha256']==old_final['apk_sha256'] and old_inv['apk_bytes']==340945769 and len(old_inv['entries'])==4421,'wrong exact #2140 entry inventory')
 prior_payload={n:v['sha256'] for n,v in old_inv['entries'].items()};new_payload=zip_payload(out_apk)
 b.need(set(prior_payload)==set(new_payload) and {n for n in prior_payload if prior_payload[n]!=new_payload[n]}=={'lib/arm64-v8a/libchrome.so','res/ScI.xml'},'native-only actual final APK entry scope not exactly native/About')
 b.write(report/'prior-2140-exact-apk-delta.json',{'prior_apk_sha256':old_inv['apk_sha256'],'candidate_apk_sha256':b.sha(out_apk),'all_entry_count':len(new_payload),'changed_entries':['lib/arm64-v8a/libchrome.so','res/ScI.xml'],'all_other_payloads_identical':True,'original_signer_and_all_17_gates_verified':True})
 extra=runpy.run_path(str(semantic/'verify_prior_and_hosts.py'))['check_apk_payload'](semantic,out_apk);extra['original_signer_and_all_17_gates_verified']=True
 b.write(report/'prior-2150-exact-apk-delta.json',extra)
 actual_profile=b.js(report/'art-profile-final-verified.json')
 b.need(actual_profile['profile_sha256']==prof['profile_sha256'] and actual_profile['independent_regeneration_byte_equal'] is True,'actual signed profile independent proof mismatch')
 verify_inventory(src,rows,b)
 b.need(b.sha(baseline)==prev['restore_apk_sha256'],'original sealed APK changed')
 receipt={'schema':'sandium-m159-spc-settings-full-isolated-test-apk-v1','checkout':head,'pipeline_number':int(number),'apk_sha256':b.sha(out_apk),'apk_bytes':out_apk.stat().st_size,'unsigned_proof_sha256':b.sha(data/'admitted-master-unsigned-proof.json'),'combined_art_proof_sha256':b.sha(current_art/'profgen-final.json'),'master_incremental_reproduction_sha256':b.sha(original_unsigned),'prior_2150_about_only_resource_delta_sha256':b.sha(report/'prior-2150-about-only-resource-delta.json'),'prior_2140_exact_apk_delta_sha256':b.sha(report/'prior-2140-exact-apk-delta.json'),'prior_semantic_native_pipeline':native['pipeline'],'native_semantic_proof_sha256':b.sha(semantic/native['native_lane_proof_filename']),'native_actual_index_sha256':b.sha(semantic/'native-actual-index.json'),'independent_full_abi_pipeline':2162,'prior_2162_native_proof_sha256':PRIOR_2162_PROOF,'prior_2162_independent_index_sha256':PRIOR_2162_INDEX,'prior_2162_full_abi_closure_sha256':prior2162['abi_closure_sha256'],'prior_2162_full_materialization_sha256':prior2162['fresh_materialization_sha256'],'targeted_five_receipt_sha256':targeted['targeted_five_receipt_sha256'],'targeted_full_receipt_sha256':targeted['targeted_full_receipt_sha256'],'pre_stock_targeted_native_verification_sha256':b.sha(report/'pre-stock-targeted-native-verification.json'),'post_stock_targeted_native_verification_sha256':b.sha(report/'post-stock-targeted-native-verification.json'),'combined_source_admission_sha256':b.sha(report/'combined-source-admission.json'),'prior_2150_exact_apk_delta_sha256':b.sha(report/'prior-2150-exact-apk-delta.json'),'fresh_full_graph_replayed_here':False,'compatibility_projection_sha256':b.sha(report/'compatibility-retained-exact-replay.json'),'resource_delta_sha256':b.sha(report/'resource-delta.json'),'final_apk_receipt_sha256':b.sha(report/'apk-receipt.json'),'native_link_sha256':native_sha,'test_only':True,'runtime_verified':False,'quality_gate_complete':False}
 with tempfile.TemporaryDirectory(prefix='verified-combined-',dir=report.parent) as temp:
  stage=Path(temp)/'verified';stage.mkdir();dest=stage/('Sandium-'+str(number)+'.apk');shutil.copyfile(out_apk,dest);b.need(b.sha(dest)==receipt['apk_sha256'],'candidate artifact copy drift')
  b.write(stage/'candidate-receipt.json',receipt);b.need(not (report/'verified').exists(),'candidate already exists')
  stage.rename(report/'verified')
 print('SANDIUM_COMBINED_SIGNED_TEST_APK_VERIFIED',flush=True)
