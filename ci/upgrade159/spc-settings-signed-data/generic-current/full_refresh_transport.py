"""One-time Full refresh continuation; same stock codec, current workflow only.

No creation of new state for routine Fast. Archive only clean partial / complete
unsigned state needing another slice, or final verified compiled seed once.
"""
from pathlib import Path
import hashlib,json,os,re,stat,shutil,subprocess,sys,time,runpy
GIB=1024**3
STOCK_SHA='7c249480ea0c67776dc103c7a58dfc47a178251c299e460c744491e175b0ba3e'
CUMULATIVE_SHA='62d5dfdbd807ccbdef7f52b9b996607065c8873dd49f047661a8c140ab2fcbf0'
SOURCE='e644a76b2e920f246bf6d9a5a9e3c64813057987c9f6adc6d75a03540c464338'
ARGS='a507108637e45b5ca1043ba7b006b6f332e5c13ecc60065067c8ed351765d640'
SIGNER='32a2fc74d731105859e5a85df16d95f102d85b22099b8064c5d8915c61dad1e0'
LAST=4
ARCHIVE_RESERVE=19*60
COMPLETED_PUBLICATION_RESERVE=2*60
UPLOAD_RESERVE=4*60
BASE={'spc-pre-ui-source-postimages.json','next-ui-merged-owner-plan.json','actual-source-postimages.json','native-production-reachable.json','direct-action-graph.json','dex-graph.json','actual-native-owner-edges.json','fresh-output-proof.json','fresh-native-absent-before.json','generated-before.json','fresh-forced-output-roster.json','source-mtime-proof.json','checkpoint-literal-path-preflight.json','standard-transport-log-admission.json','full-refresh-status.json','canonical-partial-budget-proof.json','remote-audits.json'}
def need(v,m):
 if not v:raise ValueError(m)
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def j(p):return json.loads(Path(p).read_bytes())
def write(p,v):
 p=Path(p);need(not p.exists() and not p.is_symlink(),'stale exact Full receipt');p.write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def identity(head,number,slice_number,config):
 wf=os.environ['CIRCLE_WORKFLOW_ID'];pid=os.environ['M159_PIPELINE_ID']
 need(re.fullmatch(r'[0-9a-f]{40}',head) and re.fullmatch(r'[0-9a-f]{40}',config) and re.fullmatch(r'[1-9][0-9]*',number) and re.fullmatch(r'[0-9a-f-]{36}',wf) and re.fullmatch(r'[0-9a-f-]{36}',pid) and 1<=slice_number<=LAST,'invalid Full context')
 return {'checkout':head,'pipeline':number,'pipeline_id':pid,'workflow':wf,'slice':slice_number,'config_blob':config,'source_sha256':SOURCE,'args_sha256':ARGS}
def mods(here,root):
 g=Path(here)/'spc-settings-signed-data/generic-current';s=g/'native_checkpoint_workspace.py';c=g/'cumulative_java_checkpoint.py'
 need(sha(s)==STOCK_SHA and sha(c)==CUMULATIVE_SHA,'actual Full stock transport helper pin drift')
 stock=runpy.run_path(str(s));cum=runpy.run_path(str(c));need(cum['NATIVE_HELPER_SHA']==STOCK_SHA,'actual stock transitive pin drift')
 tp,codec=stock['stock_codec'](root)
 return stock,cum,tp,codec
def stage(root,n):return Path(root)/'.spc-full-slices'/f'stage-{n}'
def status(phase,n,exits,remaining,metrics,prior_receipt):
 need(phase in ('slice_expired','compiler_complete','review_hold') and 1<=n<=LAST and len(exits)==len(metrics) and exits and all(x in (0,124) for x in exits),'invalid Full phase/metrics')
 need(all(p.name==f'metrics-slice-{i}.jsonl' for i,p in enumerate(metrics,1)) and all(p.is_file() and not p.is_symlink() and p.stat().st_size>0 for p in metrics),'exact cumulative metric roster')
 need((phase=='slice_expired' and exits[-1]==124 and remaining>0) or (phase!='slice_expired' and exits[-1]==0 and remaining==0),'Full clean interruption/completion status')
 return {'schema':'sandium-full-refresh-compiler-status-v1','phase':phase,'slice':n,'exits':list(exits),'remaining_steps':remaining,'metrics':[p.name for p in metrics],'prior_receipt_sha256':prior_receipt,'compiler_complete':phase!='slice_expired','apk_produced':False,'signing_attempted':False}
def proof_names(status):
 return BASE|({'current-full-r8-output-capture.json'} if status['compiler_complete'] else set())|set(status['metrics'])|{p.replace('metrics-','compile-').replace('.jsonl','.log') for p in status['metrics']}
def check_r8_capture(cap,man,dex_graph):
 expected={n.removeprefix('//out/SandiumM159Full/') for n in j(dex_graph)['outputs']}
 need(cap['actual_source_inventory_sha256']==SOURCE and cap['actual_current_dex_graph_sha256']==sha(dex_graph) and cap['output_equivalence_verified'] is False and cap['signing_attempted'] is False and set(cap['actual_output_files'])==expected and len(expected)==6,'wrong complete unadmitted R8 capture')
 for n,v in cap['actual_output_files'].items():
  r=man['entries'].get(n,{});need(r.get('type')=='file' and all(r.get(k)==v[k] for k in ('sha256','bytes','mode')),'actual complete unadmitted R8 output changed '+n)
def copy_proof(report,proof,names):
 rows={}
 for n in sorted(names):
  p=report/n;need(p.is_file() and not p.is_symlink(),'missing exact Full proof '+n);q=proof/n;shutil.copyfile(p,q);rows[n]={'sha256':sha(q),'bytes':q.stat().st_size};need(sha(p)==rows[n]['sha256'],'Full proof copy drift '+n)
 return rows
def check_checkout_link_scope(links):
 for spec in links:
  q=Path(spec['target']);pieces=q.parts
  need(not q.is_absolute() and len(pieces)>=2 and '..' not in pieces and pieces[0] in ('src','depot_tools') and '.git' not in pieces and (not(pieces[0]=='src' and pieces[1]=='out') or (len(pieces)>3 and pieces[:3]==('src','out','SandiumM159Full'))),'Full checkout link target is not genuine source/tool input')
def archive(*,out,src,report,dest,root,here,deadline,idn,phase,required,backup,ninja,proof_nameset,final=False):
 """Stock PAX transport and independently hash-bound complete tree; no partial ABI claim."""
 out=Path(out).resolve();src=Path(src).resolve();source=src.parent;report=Path(report);dest=Path(dest)
 stock,cum,tp,codec=mods(here,root);need(not dest.exists() and not dest.is_symlink(),'stale Full archive destination')
 prep=deadline-UPLOAD_RESERVE;need(time.monotonic()<prep-420,'HOLD: insufficient Full pack/upload reserve')
 desk=cum['prepare_archive_disk'](root,stock);dest.mkdir(parents=True);proof=dest/'proof';proof.mkdir()
 # The exact same reviewed WebP and stock transient-log policy already passed in #2175.
 literal=stock['checkpoint_literal_path_preflight'](out,required,report);links,aliases=stock['diagnostic_admission'](out,source,backup,codec,ninja,report,required,prep);check_checkout_link_scope(links)
 t=time.monotonic();man=stock['inventory'](out,source,prep,aliases);stock['literal_receipt_check'](man,literal,required);stock['payload_manifest_ok'](man,out,source)
 mf=dest/'output-tree-manifest.json';write(mf,man);need(mf.stat().st_size<=stock['MAX_MANIFEST'],'Full output manifest bound')
 # Full seed must contain all verified production inputs plus signed APK; partial may legitimately be incomplete.
 if final:need(set(required)<=set(man['entries']) and all(man['entries'][n]['type']=='file' for n in required),'completed seed required output absent')
 inventory_elapsed=time.monotonic()-t
 rows=copy_proof(report,proof,proof_nameset)
 if not final and phase!='slice_expired':check_r8_capture(j(proof/'current-full-r8-output-capture.json'),man,proof/'dex-graph.json')
 need(time.monotonic()+420<=prep,'HOLD: insufficient remaining exact stock archive reserve')
 desk['free_before_archive']=shutil.disk_usage(dest.parent).free;need(desk['free_before_archive']>=8*GIB,'HOLD: actual stock packer 8GiB minimum free space');cap=cum['archive_cap'](desk['free_before_archive']);tr=dest/'transport'
 code="""import sys,resource,runpy,json
from pathlib import Path
cap=int(sys.argv[6]);resource.setrlimit(resource.RLIMIT_FSIZE,(cap,cap))
r=runpy.run_path(sys.argv[1]);r['save'](Path(sys.argv[2]),Path(sys.argv[3]),json.loads(sys.argv[4]),sys.argv[7],Path(sys.argv[5]))
"""
 t=time.monotonic()
 with (report/'full-refresh-archive.log').open('xb') as log:
  subprocess.run([sys.executable,'-c',code,str(tp),str(out),str(tr),json.dumps(idn),str(source),str(cap),'compiled_apk' if final else 'slice_expired'],stdout=log,stderr=log,check=True,timeout=max(1,int(prep-time.monotonic())))
 sr=j(tr/'receipt.json');arc=tr/'output.tar.zst';need(sr['status']==('compiled_apk' if final else 'slice_expired') and all(sr[k]==v for k,v in idn.items()) and sr['checkout_links']==links and arc.is_file() and not arc.is_symlink() and 0<arc.stat().st_size==sr['bytes']<=cap and sha(arc)==sr['sha256'],'actual stock Full archive bytes/identity')
 desk['free_after_archive']=shutil.disk_usage(dest.parent).free
 r={'schema':'sandium-stock-full-refresh-state-v1',**idn,'phase':phase,'completed_verified_seed':final,'stock_transport_codec_sha256':stock['TRANSPORT_SHA'],'stock_transport_receipt_sha256':sha(tr/'receipt.json'),'output_tree_manifest_sha256':sha(mf),'archive_sha256':sr['sha256'],'archive_bytes':sr['bytes'],'archive_hard_cap_bytes':cap,'entry_count':man['entry_count'],'archive_uncompressed_regular_bytes':man['regular_bytes'],'actual_inventory_seconds':round(inventory_elapsed,3),'actual_pack_readback_seconds':round(time.monotonic()-t,3),'actual_upload_reserve_seconds':int(deadline-time.monotonic()),'required_upload_reserve_seconds':UPLOAD_RESERVE,'proof_files':rows,'disk':desk,'only_reviewed_stock_diagnostics_excluded':True,'original_restore_out_excluded':True,'signature_verified_before_completed_seed':final}
 if final:
  a=j(proof/'apk-receipt.json');c=j(proof/'candidate-receipt.json');live=out/'apks/ChromePublic.apk';need(c['checkout']==idn['checkout'] and c['pipeline_number']==int(idn['pipeline']) and a['checkout']==idn['checkout'] and a['apk_signature_verified'] is True and a['apk_signer_sha256']==SIGNER and a['all_reviewed_feature_proofs_verified'] is True and len(a['verified_feature_gate_ids'])==17 and sha(live)==c['apk_sha256']==a['apk_sha256'] and man['entries']['apks/ChromePublic.apk']['sha256']==a['apk_sha256'],'completed Full seed lacks actual original signer/17/APK bytes')
  r.update(physical_completed_cache_key='sandium-m159-compiled-v1-d5259508ce2741a8a95a777bc5322901f84ffbf2-'+idn['checkout']+'-'+idn['pipeline_id'],final_source_inventory_sha256=sha(proof/'final-actual-source-postimages.json'),final_apk_receipt_sha256=sha(proof/'apk-receipt.json'),candidate_receipt_sha256=sha(proof/'candidate-receipt.json'),apk_sha256=a['apk_sha256'],independent_readback_verified=False,runtime_verified=False)
 cum['verify_archive_disk_receipt'](r);need(r['actual_upload_reserve_seconds']>=UPLOAD_RESERVE,'HOLD: Full archive consumed upload reserve')
 write(dest/'checkpoint-receipt.json',r);write(report/'full-refresh-checkpoint-receipt.json',r);return r
def check(dest,idn,root,here,out,source,previous):
 stock,cum,tp,codec=mods(here,root);dest=Path(dest);out=Path(out).absolute();source=Path(source).absolute()
 need(dest.is_dir() and not dest.is_symlink() and {x.name for x in dest.iterdir()}=={'proof','transport','output-tree-manifest.json','checkpoint-receipt.json'},'wrong Full slice workspace tree')
 r=j(dest/'checkpoint-receipt.json');need(r['schema']=='sandium-stock-full-refresh-state-v1' and all(r[k]==v for k,v in idn.items()) and r['phase'] in ('slice_expired','compiler_complete','review_hold') and not r['completed_verified_seed'] and r['stock_transport_codec_sha256']==stock['TRANSPORT_SHA'] and r['only_reviewed_stock_diagnostics_excluded'] is True and r['original_restore_out_excluded'] is True and r['actual_upload_reserve_seconds']>=UPLOAD_RESERVE,'wrong current Full slice receipt')
 cap=cum['verify_archive_disk_receipt'](r);tr=dest/'transport';ar=tr/'output.tar.zst';srp=tr/'receipt.json';mf=dest/'output-tree-manifest.json';need(tr.is_dir() and not tr.is_symlink() and {x.name for x in tr.iterdir()}=={'receipt.json','output.tar.zst'} and all(p.is_file() and not p.is_symlink() for p in (ar,srp,mf)) and 0<ar.stat().st_size==r['archive_bytes']<=cap and mf.stat().st_size<=stock['MAX_MANIFEST'] and sha(ar)==r['archive_sha256'] and sha(srp)==r['stock_transport_receipt_sha256'] and sha(mf)==r['output_tree_manifest_sha256'],'current Full slice archive drift')
 sr=j(srp);need(sr['status']=='slice_expired' and all(sr[k]==v for k,v in idn.items()) and sr['sha256']==r['archive_sha256'] and sr['bytes']==r['archive_bytes'],'wrong stock Full continuation identity')
 man=j(mf);stock['payload_manifest_ok'](man,out,source);need(man['entry_count']==r['entry_count'] and man['regular_bytes']==r['archive_uncompressed_regular_bytes'],'Full manifest byte/entry count drift')
 check_checkout_link_scope(sr['checkout_links'])
 for spec in sr['checkout_links']:
  stock['safe_rel'](spec['path']);stock['safe_rel'](spec['target']);v=man['entries'].get(spec['path'],{});need(v.get('type')=='symlink' and v['target']==spec['link'] and v['mtime_ns']==spec['mtime_ns'],'Full checkout-link metadata drift')
 proof=dest/'proof';need(proof.is_dir() and not proof.is_symlink(),'missing private Full proof');s=j(proof/'full-refresh-status.json');need(s['schema']=='sandium-full-refresh-compiler-status-v1' and s['slice']==idn['slice'] and s['phase']==r['phase'] and s['prior_receipt_sha256']==previous and s['signing_attempted'] is False and s['apk_produced'] is False,'Full continuation phase/chain drift')
 names=proof_names(s);need(set(p.name for p in proof.iterdir())==set(r['proof_files'])==names,'Full private proof roster drift')
 for n,v in r['proof_files'].items():
  p=proof/n;need(p.is_file() and not p.is_symlink() and p.stat().st_size==v['bytes'] and sha(p)==v['sha256'],'Full proof artifact drift '+n)
 need(sha(proof/'actual-source-postimages.json')==SOURCE and s==status(s['phase'],s['slice'],s['exits'],s['remaining_steps'],[proof/p for p in s['metrics']],previous),'actual Full source and clean continuation status drift')
 mt=j(proof/'source-mtime-proof.json');need(mt['source_inventory_sha256']==SOURCE and mt['source_roster_count']==len(j(proof/'actual-source-postimages.json')),'actual same-workflow source metadata inventory identity drift')
 partial=j(proof/'canonical-partial-budget-proof.json');need(partial['actual_raw_metric_sha256']=={n:r['proof_files'][n]['sha256'] for n in s['metrics']} and partial['actual_slice_exits']==s['exits'] and partial['total_reachable_objects']==39697 and partial['full_canonical_abi_or_dex_admitted'] is False and partial['signing_attempted'] is False and partial['apk_produced'] is False,'Full actual compiler status/partial evidence drift')

 reach=j(proof/'native-production-reachable.json');gen=j(proof/'direct-action-graph.json');dex=j(proof/'dex-graph.json')
 required=set(reach['objects'])|{n.removeprefix('//out/SandiumM159Full/') for n in gen['generated']+gen['native_output']+dex['outputs']}|{'apks/ChromePublic.apk'}
 stock['literal_receipt_check'](man,j(proof/'checkpoint-literal-path-preflight.json'),required)
 if s['compiler_complete']:check_r8_capture(j(proof/'current-full-r8-output-capture.json'),man,proof/'dex-graph.json')
 d=j(proof/'standard-transport-log-admission.json');need(d['stock_codec_sha256']==stock['TRANSPORT_SHA'] and d['no_build_state_removed'] is True and not (set(d['stock_exact_tmp_aliases'])|set(d['original_stock_regular_diagnostics_isolated']))&set(man['entries']),'Full exact stock diagnostic exclusion drift')
 return {'record':r,'manifest':man,'stock':sr,'status':s,'workspace':dest,'receipt_sha256':sha(dest/'checkpoint-receipt.json')}
def select(root,here,head,number,n,config,out,source):
 """Verify same-workflow chain before any original source restore; discard only verified superseded local archive copies."""
 selected=None;prev=None
 for i in range(1,n):
  q=check(stage(root,i),identity(head,number,i,config),root,here,out,source,prev);prev=q['receipt_sha256']
  if selected is not None:
   old=selected['workspace']/'transport/output.tar.zst';need(old.is_file() and not old.is_symlink() and old.stat().st_size==selected['record']['archive_bytes'],'wrong local superseded Full archive');old.unlink()
  selected=q
 need((n==1 and selected is None) or (n>1 and selected and selected['status']['phase']!='review_hold'),'HOLD: prior Full compiler evidence requires review; no retry/sign')
 return selected
def restore(selected,out,src,root,here,deadline):
 stock,cum,tp,codec=mods(here,root);out=Path(out).resolve();src=Path(src).resolve();source=src.parent
 need(sorted(x.name for x in out.iterdir())==['args.gn'],'Full continuation must restore into fresh args-only output')
 need(sha(out/'args.gn')==ARGS,'Full continuation actual args drift')
 man=selected['manifest'];rec=selected['record'];ar=selected['workspace']/'transport/output.tar.zst';need(ar.is_file() and not ar.is_symlink() and sha(ar)==rec['archive_sha256'],'selected Full archive drift')
 free=shutil.disk_usage(out.parent).free;floor=max(15*GIB,man['regular_bytes']+2*GIB)
 if free<floor:
  p=Path(root)/'.m159-full-workspace.shards';need(p.is_dir() and not p.is_symlink(),'HOLD: insufficient current Full restore disk');shutil.rmtree(p);free=shutil.disk_usage(out.parent).free
 need(free>=floor,'HOLD: insufficient current Full restore disk including original stock 15GiB floor')
 t=time.monotonic();code="""import sys,json,runpy
from pathlib import Path
r=runpy.run_path(sys.argv[1]);out=Path(sys.argv[2]);r['restore'](out,Path(sys.argv[3]),json.loads(Path(sys.argv[4]).read_text()),(out/'args.gn').read_bytes(),Path(sys.argv[5]))
"""
 subprocess.run([sys.executable,'-c',code,str(tp),str(out),str(selected['workspace']/'transport'),str(selected['workspace']/'transport/receipt.json'),str(source)],check=True,timeout=max(1,int(deadline-time.monotonic())))
 modes=stock['verify_tree_after_stock_restore'](out,source,man,deadline);links,aliases=codec['outside_links'](out,source);check_checkout_link_scope(links);need(links==selected['stock']['checkout_links'] and not aliases,'actual restored stock checkout-link scope drift')
 # Only exact authenticated, now redundant local archive; original workspace remains private and intact.
 need(ar.stat().st_size==rec['archive_bytes'],'selected Full archive changed after verification');ar.unlink()
 return {'schema':'sandium-stock-full-refresh-restore-v1','exact_same_workflow_archive_sha256':rec['archive_sha256'],'prior_receipt_sha256':selected['receipt_sha256'],'whole_current_output_verified':True,'exact_producer_modes_restored':modes,'actual_restore_seconds':round(time.monotonic()-t,3),'verified_local_archive_discarded':True,'remote_workspace_unchanged':True}
def carry_proof(selected,report):
 p=selected['workspace']/'proof';s=selected['status'];names=set(s['metrics'])|{n.replace('metrics-','compile-').replace('.jsonl','.log') for n in s['metrics']}
 for n in sorted(names):
  q=report/n;need(not q.exists(),'stale Full raw proof');shutil.copyfile(p/n,q);need(sha(q)==selected['record']['proof_files'][n]['sha256'],'carried raw metric drift')
 return [report/n for n in s['metrics']],list(s['exits'])
def skip_completed(root,head,number,n,config):
 """Prior done prevents duplicate compile; not an APK admission on this worker."""
 if n==1:return False
 for i in range(n-1,0,-1):
  p=stage(root,i)
  if (p/'done.json').is_file():
   r=j(p/'done.json');need(set(x.name for x in p.iterdir())=={'done.json'} and all(r[k]==v for k,v in identity(head,number,i,config).items()) and r['schema']=='sandium-stock-full-refresh-done-v1' and r['signed_apk_verified'] is True and r['gate_count']==17 and r['signer']==SIGNER and re.fullmatch(r'[0-9a-f]{64}',r['candidate_receipt_sha256']),'wrong genuine Full done marker')
   return True
  if (p/'checkpoint-receipt.json').is_file():
   r=j(p/'checkpoint-receipt.json');need(i==n-1 and all(r[k]==v for k,v in identity(head,number,i,config).items()),'missing immediate Full continuation or wrong state')
   if r.get('phase')=='review_hold':raise ValueError('HOLD: prior actual completed compiler proof retained for review; no signer or repeat')
   return False
 raise ValueError('missing prior actual Full continuation or done state')
def mark_done(root,head,number,n,config,report):
 report=Path(report);p=stage(root,n);need(not p.exists(),'stale Full done state');r=j(report/'verified/candidate-receipt.json');a=j(report/'apk-receipt.json');apk=report/'verified'/f'Sandium-{number}.apk'
 need(r['checkout']==head and r['pipeline_number']==int(number) and apk.is_file() and not apk.is_symlink() and apk.stat().st_size==r['apk_bytes'] and sha(apk)==r['apk_sha256']==a['apk_sha256'] and a['all_reviewed_feature_proofs_verified'] is True and a['apk_signature_verified'] is True and len(a['verified_feature_gate_ids'])==17 and a['apk_signer_sha256']==SIGNER,'Full stock candidate not verified')
 p.mkdir(parents=True);write(p/'done.json',{'schema':'sandium-stock-full-refresh-done-v1',**identity(head,number,n,config),'signed_apk_verified':True,'gate_count':17,'signer':SIGNER,'apk_sha256':r['apk_sha256'],'candidate_receipt_sha256':sha(report/'verified/candidate-receipt.json')})
