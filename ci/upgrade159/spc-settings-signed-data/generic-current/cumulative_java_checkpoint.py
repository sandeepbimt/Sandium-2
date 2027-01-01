"""Held cumulative current native+Java checkpoint transport adapter.
Uses exact already-proven stock slice codec and native full-tree verifier. Not production-wired.
"""
from pathlib import Path
import hashlib,json,re,shutil,subprocess,sys,time,runpy
GIB=1024**3; CAP=12*GIB; RESERVE=240; MIN_FREE_AFTER_ARCHIVE=2*GIB; PRIOR_ACTUAL_NATIVE_ARCHIVE_BYTES=5610663655
NATIVE_HELPER_SHA='283988dfa34ce5e4caa4f8884423097d440a9e61e23a1e37d72c2e3d1aa6d853'
NATIVE_SUBSET='cb551756dadd1c7ad78d6f03a59425a1a924b9905e6ee16fe87b45c0c7ada98a'
BASE={'actual-source-postimages.json','dex-graph.json','direct-action-graph.json','native-checkpoint-proof.json','checkpoint-receipt.json','native-checkpoint-before-r8.json','native-checkpoint-after-r8.json','r8-no-native-actions.json','remote-audits.json','source-mtime-proof.json','java-slice-status.json','standard-transport-log-admission.json','checkpoint-literal-path-preflight.json'}
PRE_DONE={'pre-about-capture-receipt.json','pre-about-java-resource-proof.json','pre-about-target-closure.json','pre-about-raw.json'}
ABOUT_STAGED={'final-actual-source-postimages.json','about-source-admission.json','pre-about-capture-receipt.json','pre-about-java-resource-proof.json','pre-about-target-closure.json','pre-about-raw.json'}
COMPLETE={'current-r8-capture-receipt.json','r8-lane-root-actions.json','dex-export-status.json'}
EXPORT={'dex-export-receipt.json','dex-code.zip','r8-mapping.txt','java-resource-proof.json','pre-post-about-resource-zip.json'}
def need(v,msg):
 if not v:raise ValueError(msg)
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def j(p):return json.loads(Path(p).read_bytes())
def write(p,v):
 p=Path(p);need(not p.exists() and not p.is_symlink(),'stale cumulative output');p.write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def load_stock_helper(path):
 path=Path(path);need(path.is_file() and not path.is_symlink() and sha(path)==NATIVE_HELPER_SHA,'wrong exact proven native transport helper');return runpy.run_path(str(path))
def archive_cap(free):
 need(type(free) is int and free>=0,'invalid measured current disk free')
 cap=min(CAP,free-MIN_FREE_AFTER_ARCHIVE)
 need(cap>=PRIOR_ACTUAL_NATIVE_ARCHIVE_BYTES,'HOLD: measured archive cap smaller than actual prior native compressed checkpoint')
 return cap

def prepare_archive_disk(root,stock):
 root=Path(root).resolve();before=shutil.disk_usage(root).free;p=root/'.m159-full-workspace.shards';discarded=False
 # Reuse original authorized cleanup only for the exact known local temporary directory.
 if before<CAP+MIN_FREE_AFTER_ARCHIVE and p.is_dir() and not p.is_symlink() and p.parent==root:
  try:result=stock['free_worker_restore_shards_if_needed'](root);discarded=result['only_local_temporary_restore_shards_discarded'] is True
  except ValueError as exc:
   # Original helper may delete exact local temp then reject the 12GiB worst-case cap.
   # No arbitrary failures are swallowed; dynamic actual cap below still must fit measured free.
   need(str(exc)=='HOLD: insufficient disk for bounded workspace archive' and not p.exists() and not p.is_symlink(),'HOLD: original exact local cleanup did not complete');discarded=True
 after=shutil.disk_usage(root).free;archive_cap(after)
 return {'free_before':before,'free_after':after,'only_local_temporary_restore_shards_discarded':discarded,'remote_cache_modified':False,'minimum_disk_reserve_bytes':MIN_FREE_AFTER_ARCHIVE}

def verify_archive_disk_receipt(receipt):
 d=receipt['disk'];cap=receipt['archive_hard_cap_bytes'];need(type(cap) is int and cap==archive_cap(d['free_before_archive']) and 0<receipt['archive_bytes']<=cap and d['minimum_disk_reserve_bytes']==MIN_FREE_AFTER_ARCHIVE and d['free_after_archive']>=MIN_FREE_AFTER_ARCHIVE and d['remote_cache_modified'] is False,'actual dynamic archive disk cap/receipt drift')
 return cap

def status_admit(report,phase):
 r=j(report/'java-slice-status.json');need(r['schema']=='sandium-current-java-slice-status-v1' and r['phase']==phase and r['no_native_materializations'] is True and r['apk_produced'] is False and r['signing_attempted'] is False,'wrong truthful current slice status')
 if phase in ('pre_about_partial','final_about_partial'):need(r['exit']==124 and r['failed_steps']==0 and type(r['remaining_steps']) is int and r['remaining_steps']>0 and r['r8_target_complete'] is False,'not a clean current Java partial checkpoint')
 elif phase=='pre_about_complete':need(r['exit']==0 and r['failed_steps']==0 and r['remaining_steps']==0 and r['r8_target_complete'] is False,'not a complete pre-About Java/resource checkpoint')
 else:need(phase=='complete_unadmitted' and r['exit']==0 and r['failed_steps']==0 and r['remaining_steps']==0 and r['r8_target_complete'] is True,'not a complete current final R8 compiler checkpoint')
 return r

def proof_names(report,phase):
 r=status_admit(report,phase);metrics=set(r['raw_metric_names']);need(metrics and len(metrics)<=4 and all(re.fullmatch(r'metrics-slice-[1-4]\.jsonl',n) for n in metrics),'wrong exact retained Java slice metrics');names=BASE|metrics
 if phase in ('pre_about_complete','final_about_partial','complete_unadmitted'):names|=PRE_DONE
 if phase in ('final_about_partial','complete_unadmitted'):names|=ABOUT_STAGED
 if (report/'pre-about-complete-no-action-readback.json').is_file():names.add('pre-about-complete-no-action-readback.json')
 if phase=='complete_unadmitted':
  names|=COMPLETE;ex=j(report/'dex-export-status.json');need(ex['schema']=='sandium-current-java-export-status-v1' and ex['attempted'] is True and type(ex['complete']) is bool and ex['output_equivalence_verified'] is False,'wrong truthful actual DEX export status')
  if ex['complete']:names|=EXPORT
 return names

def save_cumulative(*,out,src,report,workspace,root,deadline,identity,required_native,phase,stock_helper_path,backup,ninja):
 """Capture private whole cumulative output tree before later equivalence-validation exit.
 Caller already validated current source and successful or clean bounded partial Java action set.
 Complete R8 root capture must exist as private sibling workspace before calling this method.
 """
 out=Path(out).resolve();src=Path(src).resolve();source=src.parent;report=Path(report);workspace=Path(workspace);stock=load_stock_helper(stock_helper_path);required_native=set(required_native)
 need(not workspace.exists() and not workspace.is_symlink() and len(required_native)==39724,'wrong current cumulative destination/native roster')
 need(set(identity)=={'checkout','pipeline','workflow','java_job_number','java_job_uuid','native_job_number','native_checkpoint_proof_sha256','prior_slice_checkpoint_sha256'} and (identity['prior_slice_checkpoint_sha256'] is None or re.fullmatch(r'[0-9a-f]{64}',identity['prior_slice_checkpoint_sha256'])) and re.fullmatch(r'[0-9a-f]{40}',identity['checkout']) and re.fullmatch(r'[0-9a-f-]{36}',identity['workflow']) and re.fullmatch(r'[0-9a-f-]{36}',identity['java_job_uuid']) and identity['java_job_number']!=identity['native_job_number'],'wrong current cumulative identity')
 st=status_admit(report,phase);need(sha(report/'native-checkpoint-proof.json')==identity['native_checkpoint_proof_sha256'],'current native proof identity')
 before=j(report/'native-checkpoint-before-r8.json');native_subset=j(report/'checkpoint-receipt.json')['required_native_subset_payload_sha256'];after=j(report/'native-checkpoint-after-r8.json');need(before==after and before['actual_exact_native_checkpoint_files_verified']==39724 and before['all_native_checkpoint_required_files_byte_equal'] is True and before['native_checkpoint_required_files_sha256']==native_subset,'current complete native subset changed')
 need(j(report/'r8-no-native-actions.json')=={'actual_downstream_native_materializations':0,'required_native_checkpoint_outputs':39724},'current Java raw native exclusion incomplete')
 workspace.mkdir();(workspace/'proof').mkdir();prep=deadline-RESERVE;need(time.monotonic()<prep,'HOLD: missing cumulative upload reserve')
 disk=prepare_archive_disk(root,stock);tp,codec=stock['stock_codec'](root)
 literal=stock['checkpoint_literal_path_preflight'](out,required_native,report);links,aliases=stock['diagnostic_admission'](out,source,backup,codec,ninja,report,required_native,prep)
 start=time.monotonic();man=stock['inventory'](out,source,prep,aliases);stock['literal_receipt_check'](man,literal,required_native);stock['payload_manifest_ok'](man,out,source);m=workspace/'output-tree-manifest.json';write(m,man);need(m.stat().st_size<=stock['MAX_MANIFEST'],'HOLD: cumulative manifest bound')
 need(required_native<=set(man['entries']) and all(man['entries'][n]['type']=='file' for n in required_native),'current cumulative native subset incomplete')
 subset={n:man['entries'][n]['sha256'] for n in required_native};payload=hashlib.sha256(json.dumps(subset,sort_keys=True,separators=(',',':')).encode()).hexdigest();need(payload==native_subset,'current cumulative native subset changed during inventory')
 if phase=='complete_unadmitted':
  cap=j(report/'current-r8-capture-receipt.json');need(cap['output_equivalence_verified'] is False and cap['signing_attempted'] is False and all(cap[k]==v for k,v in identity.items()),'actual current capture not bound to same Java producer')
  for n,v in cap['actual_output_files'].items():
   f=man['entries'].get(n,{});need(f.get('type')=='file' and f['sha256']==v['sha256'] and f['bytes']==v['bytes'] and f['mode']==v['mode'],'actual retained R8 output differs in cumulative tree '+n)
 inventory_seconds=time.monotonic()-start
 names=proof_names(report,phase);rows={}
 for n in sorted(names):
  p=report/n;q=workspace/'proof'/n;need(p.is_file() and not p.is_symlink(),'missing bounded current proof '+n);shutil.copyfile(p,q);rows[n]={'sha256':sha(q),'bytes':q.stat().st_size};need(rows[n]['sha256']==sha(p),'current proof copy changed '+n)
 start=time.monotonic();need(start+420<=prep,'HOLD: insufficient stock pack and upload reserve');need(workspace.parent.resolve()==Path(root).resolve(),'archive destination not on reviewed worker root');disk['free_before_archive']=shutil.disk_usage(workspace.parent).free;hard_cap=archive_cap(disk['free_before_archive']);archive_dir=workspace/'transport';log=report/'java-cumulative-archive.log'
 code="""import sys,resource,runpy,json
from pathlib import Path
cap=int(sys.argv[6]);resource.setrlimit(resource.RLIMIT_FSIZE,(cap,cap))
r=runpy.run_path(sys.argv[1]);r['save'](Path(sys.argv[2]),Path(sys.argv[3]),json.loads(sys.argv[4]),'slice_expired',Path(sys.argv[5]))
"""
 with log.open('xb') as f:subprocess.run([sys.executable,'-c',code,str(tp),str(out),str(archive_dir),json.dumps(identity),str(source),str(hard_cap)],stdout=f,stderr=f,check=True,timeout=max(1,int(prep-time.monotonic())))
 sr=j(archive_dir/'receipt.json');arc=archive_dir/'output.tar.zst';need(sr['status']=='slice_expired' and all(sr[k]==v for k,v in identity.items()) and sr['checkout_links']==links and arc.is_file() and not arc.is_symlink() and 0<arc.stat().st_size==sr['bytes']<=hard_cap and sha(arc)==sr['sha256'],'actual stock cumulative archive receipt/path/hash mismatch')
 disk['free_after_archive']=shutil.disk_usage(workspace.parent).free;receipt={'schema':'sandium-current-native-java-cumulative-checkpoint-v1',**identity,'phase':phase,'current_compiler_complete':phase=='complete_unadmitted','output_equivalence_verified':False,'signing_attempted':False,'stock_transport_codec_sha256':stock['TRANSPORT_SHA'],'stock_transport_receipt_sha256':sha(archive_dir/'receipt.json'),'output_tree_manifest_sha256':sha(m),'archive_sha256':sr['sha256'],'archive_bytes':sr['bytes'],'archive_hard_cap_bytes':hard_cap,'archive_uncompressed_regular_bytes':man['regular_bytes'],'entry_count':man['entry_count'],'actual_inventory_seconds':round(inventory_seconds,3),'actual_pack_readback_seconds':round(time.monotonic()-start,3),'actual_upload_reserve_seconds':int(deadline-time.monotonic()),'required_upload_reserve_seconds':RESERVE,'proof_files':rows,'native_subset_payload_sha256':payload,'actual_native_subset_count':39724,'no_original_restore_out_or_source_included':True,'disk':disk}
 verify_archive_disk_receipt(receipt);need(receipt['actual_upload_reserve_seconds']>=RESERVE,'HOLD: cumulative archive exhausted upload reserve');write(workspace/'checkpoint-receipt.json',receipt);write(report/'java-cumulative-checkpoint-receipt.json',receipt)
 return receipt

def check_cumulative(workspace,out,src,identity,required_native,stock_helper_path):
 """Fresh independent receipt/archive/proof roster admission; no output equivalence."""
 workspace=Path(workspace);out=Path(out).absolute();source=Path(src).resolve().parent;stock=load_stock_helper(stock_helper_path)
 need(workspace.is_dir() and not workspace.is_symlink() and set(x.name for x in workspace.iterdir())=={'proof','output-tree-manifest.json','transport','checkpoint-receipt.json'},'wrong cumulative workspace tree')
 r=j(workspace/'checkpoint-receipt.json');need(r['schema']=='sandium-current-native-java-cumulative-checkpoint-v1' and all(r[k]==v for k,v in identity.items()) and r['phase'] in ('pre_about_partial','pre_about_complete','final_about_partial','complete_unadmitted') and r['current_compiler_complete']==(r['phase']=='complete_unadmitted') and r['output_equivalence_verified'] is False and r['signing_attempted'] is False and r['actual_upload_reserve_seconds']>=RESERVE and r['stock_transport_codec_sha256']==stock['TRANSPORT_SHA'],'wrong actual current cumulative receipt');hard_cap=verify_archive_disk_receipt(r)
 tr=workspace/'transport';ar=tr/'output.tar.zst';srp=tr/'receipt.json';mf=workspace/'output-tree-manifest.json';need(tr.is_dir() and not tr.is_symlink() and set(x.name for x in tr.iterdir())=={'receipt.json','output.tar.zst'} and all(x.is_file() and not x.is_symlink() for x in (ar,srp,mf,workspace/'checkpoint-receipt.json')) and 0<ar.stat().st_size==r['archive_bytes']<=hard_cap and mf.stat().st_size<=stock['MAX_MANIFEST'] and sha(ar)==r['archive_sha256'] and sha(srp)==r['stock_transport_receipt_sha256'] and sha(mf)==r['output_tree_manifest_sha256'],'cumulative archive/receipt hash drift')
 sr=j(srp);need(sr['status']=='slice_expired' and all(sr[k]==v for k,v in identity.items()) and sr['sha256']==r['archive_sha256'] and sr['bytes']==r['archive_bytes'],'stock cumulative actual receipt identity');m=j(mf);stock['payload_manifest_ok'](m,out,source);need(r['entry_count']==m['entry_count'] and r['archive_uncompressed_regular_bytes']==m['regular_bytes'],'actual cumulative manifest drift')
 required_native=set(required_native);need(len(required_native)==39724 and required_native<=set(m['entries']) and all(m['entries'][n]['type']=='file' for n in required_native),'actual cumulative native output roster');stock['literal_receipt_check'](m,j(workspace/'proof/checkpoint-literal-path-preflight.json'),required_native)
 payload=hashlib.sha256(json.dumps({n:m['entries'][n]['sha256'] for n in required_native},sort_keys=True,separators=(',',':')).encode()).hexdigest();need(payload==r['native_subset_payload_sha256']==j(workspace/'proof/checkpoint-receipt.json')['required_native_subset_payload_sha256'],'actual cumulative native subset drift')
 proof=workspace/'proof';need(proof.is_dir() and not proof.is_symlink() and set(x.name for x in proof.iterdir())==set(r['proof_files'])==proof_names(proof,r['phase']),'actual cumulative proof roster')
 for n,v in r['proof_files'].items():
  q=proof/n;need(q.is_file() and not q.is_symlink() and q.stat().st_size==v['bytes'] and sha(q)==v['sha256'],'actual cumulative proof drift '+n)
 return r,m,sr

def restore_cumulative(*,workspace,out,src,root,identity,required_native,stock_helper_path,deadline,prechecked=None):
 """Restore verified complete cumulative state in fresh worker only, exact same paths.
 Caller still must verify exact source metadata, current graph, zero-action and current byte gates.
 """
 start=time.monotonic();workspace=Path(workspace);out=Path(out).absolute();src=Path(src).resolve();source=src.parent;stock=load_stock_helper(stock_helper_path)
 r,manifest,sr=check_cumulative(workspace,out,src,identity,required_native,stock_helper_path) if prechecked is None else prechecked;need(all(r[k]==v for k,v in identity.items()) and sha(workspace/'output-tree-manifest.json')==r['output_tree_manifest_sha256'] and sha(workspace/'transport/receipt.json')==r['stock_transport_receipt_sha256'] and (workspace/'transport/output.tar.zst').stat().st_size==r['archive_bytes'],'prechecked cumulative receipt drift');verified=time.monotonic();need(verified<deadline,'HOLD: cumulative archive integrity exhausted restore deadline')
 need(not out.exists() and not out.is_symlink(),'cumulative restore destination must be freshly absent')
 for spec in sr['checkout_links']:
  n=spec['path'];stock['safe_rel'](n);stock['safe_rel'](spec['target']);v=manifest['entries'].get(n,{});need(v.get('type')=='symlink' and v['target']==spec['link'] and v['mtime_ns']==spec['mtime_ns'],'cumulative stock source-bound link metadata mismatch')
 diag=j(workspace/'proof/standard-transport-log-admission.json');need(diag['stock_codec_sha256']==stock['TRANSPORT_SHA'] and diag['no_build_state_removed'] is True and diag['no_diagnostic_contents_transferred'] is True and not (set(diag['stock_exact_tmp_aliases'])|set(diag['original_stock_regular_diagnostics_isolated']))&set(manifest['entries']),'current cumulative diagnostic scope drift')
 free=shutil.disk_usage(out.parent).free;free_before=free;discarded=False
 if free<manifest['regular_bytes']+2*GIB:
  p=Path(root).resolve()/'.m159-full-workspace.shards';need(p.is_dir() and not p.is_symlink(),'HOLD: insufficient exact cumulative restore disk');shutil.rmtree(p);discarded=True;free=shutil.disk_usage(out.parent).free
 need(free>=manifest['regular_bytes']+2*GIB,'HOLD: insufficient cumulative restore disk')
 args=source/'sealed-original-M159-output'/'args.gn';prior=j(workspace/'proof/native-checkpoint-proof.json');need(args.is_file() and not args.is_symlink() and sha(args)==prior['args_sha256']==manifest['entries']['args.gn']['sha256'],'actual cumulative source replay args identity')
 out.mkdir(mode=0o700);shutil.copy2(args,out/'args.gn');tp,_=stock['stock_codec'](root);unpack=time.monotonic()
 code="""import sys,json,runpy
from pathlib import Path
r=runpy.run_path(sys.argv[1]);out=Path(sys.argv[2]);r['restore'](out,Path(sys.argv[3]),json.loads(Path(sys.argv[4]).read_text()),(out/'args.gn').read_bytes(),Path(sys.argv[5]))
"""
 subprocess.run([sys.executable,'-c',code,str(tp),str(out),str(workspace/'transport'),str(workspace/'transport/receipt.json'),str(source)],check=True,timeout=max(1,int(deadline-time.monotonic())))
 modes=stock['verify_tree_after_stock_restore'](out,source,manifest,deadline)
 if r['phase']=='complete_unadmitted':
  cap=j(workspace/'proof/current-r8-capture-receipt.json');need(cap['output_equivalence_verified'] is False and all(cap[k]==v for k,v in identity.items()),'actual current R8 capture provenance drift')
  for n,v in cap['actual_output_files'].items():
   x=out/n;need(x.is_file() and not x.is_symlink() and x.stat().st_size==v['bytes'] and sha(x)==v['sha256'],'actual restored R8 output differs '+n)
 need(time.monotonic()<deadline,'HOLD: cumulative readback exhausted time reserve')
 metrics={'archive_integrity_proof_seconds':round(verified-start,3),'unpack_whole_tree_sha_mode_mtime_links_seconds':round(time.monotonic()-unpack,3),'total_restore_seconds':round(time.monotonic()-start,3),'disk_free_before':free_before,'disk_free_before_unpack':free,'disk_free_after_unpack':shutil.disk_usage(out.parent).free,'only_local_temporary_restore_shards_discarded':discarded,'complete_restored_output_sha_mode_mtime_links_verified':True,'actual_exact_producer_modes_restored':modes,'source_metadata_and_zero_action_required_next':True,'output_equivalence_verified':False}
 return r,manifest,metrics
