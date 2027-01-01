"""Exact held same-workflow current Java retention orchestration. No signing here."""
from pathlib import Path
import json,os,stat,shutil,time,re,runpy,subprocess,tempfile

def mods(here):
 g=here/'spc-settings-signed-data/generic-current';return g,runpy.run_path(str(g/'cumulative_java_checkpoint.py')),runpy.run_path(str(g/'capture_current_r8.py')),runpy.run_path(str(g/'validate_current_java.py'))
def need(v,msg):
 if not v:raise ValueError(msg)
def sha(p):
 import hashlib
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def j(p):return json.loads(Path(p).read_bytes())
def write(p,v):
 p=Path(p);need(not p.exists() and not p.is_symlink(),'stale Java worker output');p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def layer(root,i):return root/f'spc-java-capture-slice-{i}'
def cumulative(root,i):return root/f'spc-java-cumulative-slice-{i}'
def required_from(proof):
 d=j(proof/'direct-action-graph.json');return set(j(proof/'native-production-reachable.json')['objects'])|{n.removeprefix('//out/SandiumM159Full/') for n in d['generated']+d['native_output']}
def check_candidate(root,here,identity,src,out,i):
 g,c,_,_=mods(here);w=cumulative(root,i);p=j(w/'checkpoint-receipt.json');id={k:p[k] for k in ('checkout','pipeline','workflow','java_job_number','java_job_uuid','native_job_number','native_checkpoint_proof_sha256','prior_slice_checkpoint_sha256')};need(all(id[k]==identity[k] for k in ('checkout','pipeline','workflow')),'wrong actual Java workspace workflow');up=root/'spc-native-checkpoint-workspace/proof';native=j(up/'native-checkpoint-proof.json');need(id['native_job_number']==native['native_job_number'] and id['native_checkpoint_proof_sha256']==sha(up/'native-checkpoint-proof.json') and all(native[k]==identity[k] for k in ('checkout','pipeline','workflow')),'current cumulative actual upstream native identity');required=required_from(up);r,m,sr=c['check_cumulative'](w,out,src,id,required,g/'native_checkpoint_workspace.py');need(r['java_job_number']==p['java_job_number'],'actual cumulative producer identity');return {'workspace':w,'receipt':r,'manifest':m,'transport_receipt':sr,'identity':id,'required':required,'slice':i}
def select_checkpoint(root,here,identity,src,out,mode):
 first=check_candidate(root,here,identity,src,out,1)
 if mode=='slice2':need(first['receipt']['phase'] in ('pre_about_partial','pre_about_complete') and first['identity']['prior_slice_checkpoint_sha256'] is None,'slice 2 requires actual retained pre-About first state');return first
 chosen=check_candidate(root,here,identity,src,out,2);need(chosen['identity']['prior_slice_checkpoint_sha256']==sha(first['workspace']/'checkpoint-receipt.json') and first['identity']['prior_slice_checkpoint_sha256'] is None,'second actual cumulative lineage mismatch');chosen['earlier']=first;need(chosen['receipt']['phase']=='complete_unadmitted','HOLD: bounded two Java slices incomplete; retained checkpoint, no signing');return chosen

def passthrough_if_complete(root,here,rr,b,identity):
 src=rr.WORK/'src';out=src/'out'/b.OUTPUT;raw=j(cumulative(root,1)/'checkpoint-receipt.json');need(all(raw[k]==v for k,v in identity.items()),'wrong first actual workspace');
 if raw['phase']=='partial':return False
 first=check_candidate(root,here,identity,src,out,1)
 need(first['receipt']['phase']=='complete_unadmitted','wrong first slice phase');r={**identity,'same_workflow_first_complete_receipt_sha256':sha(first['workspace']/'checkpoint-receipt.json'),'no_second_java_compilation':True};p=layer(root,2);p.mkdir(exist_ok=False);write(p/'passthrough.json',r);print('JAVA_SLICE2_NO_REBUILD_FIRST_COMPLETE',flush=True);return True

def restore_selected(selected,root,here,src,out,deadline):
 g,c,_,_=mods(here);r,m,metrics=c['restore_cumulative'](workspace=selected['workspace'],out=out,src=src,root=root,identity=selected['identity'],required_native=selected['required'],stock_helper_path=g/'native_checkpoint_workspace.py',deadline=deadline,prechecked=(selected['receipt'],selected['manifest'],selected['transport_receipt']));need(r==selected['receipt'] and m==selected['manifest'],'actual cumulative restore identity drift');return metrics

def copy_checked(src,dst):
 dst=Path(dst);dst.parent.mkdir(parents=True,exist_ok=True);need(not dst.exists(),'stale current evidence copy');shutil.copyfile(src,dst);need(sha(src)==sha(dst),'actual current evidence copy changed')
def pre_mod(here):return runpy.run_path(str(here/'spc-settings-signed-data/generic-current/pre_about_stage.py'))
def pre_private(root,i):return layer(root,i)/'pre-about-capture'
def final_layer(root):return root/'spc-java-final-capture'
def java_id(identity,cp,report,selected=None):
 return {**identity,'java_job_number':int(os.environ['CIRCLE_BUILD_NUM']),'java_job_uuid':os.environ['CIRCLE_WORKFLOW_JOB_ID'],'native_job_number':cp['native_job_number'],'native_checkpoint_proof_sha256':sha(report/'native-checkpoint-proof.json'),'prior_slice_checkpoint_sha256':sha(selected['workspace']/'checkpoint-receipt.json') if selected else None}
def compile_result(result,lp):
 if result.returncode==124:
  rows=re.findall(r'Build Failure: \d+ done, (\d+) failed, (\d+) remaining',lp.read_text());need(rows and rows[-1][0]=='0' and int(rows[-1][1])>0,'not a clean bounded current continuation');return int(rows[-1][1])
 result.check_returncode();return 0

def retain_unadmitted_raw_outputs(out,layer_path,report,paths,metrics,exitcode,identity):
 # First actual compiler-return witness, BEFORE reducers/equivalence. No admission.
 out=Path(out).resolve();d=Path(layer_path)/'raw-capture';d.mkdir(exist_ok=False);rows={};total=0
 for n in sorted(set(paths)):
  q=out/n;need(q.resolve().is_relative_to(out) and not q.is_symlink(),'unsafe raw capture output path')
  if not q.is_file():rows[n]={'present':False};continue
  size=q.stat().st_size;total+=size;need(size<=512*1024**2 and total<=2*1024**3,'raw unadmitted capture size bound');target=d/'outputs'/n;copy_checked(q,target);rows[n]={'present':True,'bytes':size,'sha256':sha(target)}
 raw={}
 for mp in metrics:
  mp=Path(mp)
  if mp.is_file() and not mp.is_symlink():
   need(mp.stat().st_size<=512*1024**2,'raw actual metric bound');target=d/'metrics'/mp.name;copy_checked(mp,target);raw[mp.name]={'sha256':sha(target),'bytes':target.stat().st_size}
 receipt={'schema':'sandium-unadmitted-actual-compiler-return-capture-v1',**identity,'actual_exit_code':exitcode,'actual_present_or_absent_outputs':rows,'raw_metric_files':raw,'raw_witness_verified':False,'output_equivalence_verified':False,'apk_produced':False,'signing_attempted':False};write(d/'raw-capture-receipt.json',receipt);write(report/'raw-capture-receipt.json',receipt)

def preserve_failed_capture(root,report,i,exc,final=False):
 # Only a real compiler-return capture can turn a later validation exception into
 # persistence success; archive step then deliberately fails, no signing dependency satisfied.
 import hashlib
 d=final_layer(root) if final else layer(root,i);r=d/'raw-capture/raw-capture-receipt.json'
 if not r.is_file():raise exc
 q={'schema':'sandium-actual-capture-retained-late-gate-hold-v1','raw_capture_receipt_sha256':sha(r),'error_type':type(exc).__name__,'error_sha256':hashlib.sha256(str(exc).encode()).hexdigest(),'output_equivalence_verified':False,'signing_attempted':False,'archive_admission_permitted':False};write(d/'capture-rejected.json',q);write(report/'capture-rejected.json',q);print('HOLD_PERSIST_UNADMITTED_ACTUAL_COMPILER_BYTES_BEFORE_ARCHIVE_REJECTION',flush=True)

def java_slice(glo,mode,selected,src,out,report,root,here,rr,b,env,identity,cp,dex,semantic,required,initial,workspace_manifest,checkpoint,verify,seal_ok,native_sha,new_obj,apk_before,args,sealed_out,inventory,gen,owners,direct_sources,generated_cc,reach,input_sha,prior_verifier,proof,deadline,reserve,run_logged,remote_command,audit,exporter):
 i=1 if mode=='slice1' else 2;pre=pre_mod(here);layer_path=layer(root,i);layer_path.mkdir(exist_ok=False);metrics=[];audits=[];actual_id=java_id(identity,cp,report,selected)
 need(all(not b.safe(out,n.removeprefix('//out/'+out.name+'/')).exists() for n in dex['outputs']),'pre-About state unexpectedly contains final R8 outputs')
 if i==2:
  up=selected['workspace']/'proof';st=j(up/'java-slice-status.json');need(st['phase'] in ('pre_about_partial','pre_about_complete'),'wrong current pre-About first stage')
  for name in st['raw_metric_names']:
   q=report/name;copy_checked(up/name,q);need(sha(q)==selected['receipt']['proof_files'][name]['sha256'],'prior pre-About slice raw metric drift');metrics.append(q)
  audits=j(up/'remote-audits.json')
 else:st=None
 target_proof=pre['closure'](src,out,rr.WORK/'depot_tools/ninja',gen,dex,required);write(report/'pre-about-target-closure.json',target_proof)
 # Continue only pre-About target closure; no final R8 invocation.
 if st and st['phase']=='pre_about_complete':
  remaining=0;exitcode=0;pc_slice=1;pc=pre_private(root,1);precap=j(pc/'pre-about-capture-receipt.json');need(precap['actual_target_closure']==target_proof and precap==j(up/'pre-about-capture-receipt.json'),'actual pre-About proof/closure drift')
  java_proof=glo['java_resource_proof'](src,out,gen);need(java_proof==precap['actual_java_resource_proof'],'actual restored pre-About outputs changed');write(report/'pre-about-java-resource-proof.json',java_proof);write(report/'pre-about-capture-receipt.json',precap)
 else:
  budget=min(2400,int(deadline-time.monotonic()-reserve-(360 if i==2 else 0)));print('PRE_ABOUT_TARGET_BUDGET seconds='+str(budget),flush=True);need(budget>=180,'HOLD: insufficient pre-About targets and final/cumulative reserve')
  name=f'metrics-slice-{i}.jsonl';mp=report/name;lp=report/f'compile-slice-{i}.log';ts=sorted(pre['TARGETS']);result=run_logged(remote_command(out,str(mp),ts[0],budget,m159_extended=True)+ts[1:],lp,phase=f'checkpoint-first-pre-about-slice-{i}',cwd=src,env=env);retain_unadmitted_raw_outputs(out,layer_path,report,{pre['JAR'],pre['ZIP'],pre['INFO'],pre['RTXT']},metrics+[mp],result.returncode,actual_id);remaining=compile_result(result,lp);exitcode=result.returncode;metrics.append(mp);audits.append(audit(mp,require_fresh=False));pc_slice=i
  if remaining==0:
   raw_pre=pre['raw_pre'](metrics,required,dex);java_proof=glo['java_resource_proof'](src,out,gen);write(report/'pre-about-java-resource-proof.json',java_proof);precap=pre['capture_pre'](out,pre_private(root,i),report,java_proof,raw_pre,target_proof,actual_id)
 prior_complete_no_action=bool(i==2 and st is not None and st['phase']=='pre_about_complete')
 phase='pre_about_partial' if remaining else 'pre_about_complete';write(report/'remote-audits.json',audits);raw_pre=pre['raw_pre'](metrics,required,dex);write(report/'pre-about-raw.json',raw_pre);write(report/'r8-no-native-actions.json',glo['reject_native_materialization'](metrics,required));verify();need(seal_ok() and sha(out/'args.gn')==args,'pre-About target changed original sealed outputs')
 st={'schema':'sandium-current-java-slice-status-v1','phase':phase,'exit':exitcode,'failed_steps':0,'remaining_steps':remaining,'r8_target_complete':False,'no_native_materializations':True,'raw_metric_names':[p.name for p in metrics],'apk_produced':False,'signing_attempted':False};write(report/'java-slice-status.json',st)
 after=None;post_pass=True;post_error=None
 try:
  if prior_complete_no_action:
   # No compiler invocation on this branch. Current restored all39724
   # native bytes, actual generated/owner/graph, source and offline zero
   # were already verified in this same job immediately before java_slice.
   # Intervening steps only read exact input graphs, Java resource bytes,
   # retained metrics and source, and write proof files outside out.
   need(metrics and exitcode==0 and remaining==0 and pc_slice==1 and initial==j(report/'native-checkpoint-before-r8.json') and initial['actual_exact_native_checkpoint_files_verified']==39724 and initial['all_native_checkpoint_required_files_byte_equal'] is True and seal_ok(),'HOLD: completed pre-About no-action proof precondition')
   prior_zero=j(report/'pre-r8-offline-native-reuse.json');need(prior_zero['zero_action_reuse_verified'] is True and prior_zero['planned_steps']==0 and prior_zero['sealed_outputs_unchanged'] is True,'HOLD: actual current zero-action native gate missing')
   after=initial;write(report/'native-checkpoint-after-r8.json',after);write(report/'post-java-offline-native-reuse.json',prior_zero)
   write(report/'pre-about-complete-no-action-readback.json',{'schema':'sandium-pre-about-complete-same-job-no-action-readback-v1','actual_compiler_invocations_in_this_stage':0,'actual_prior_pre_about_capture_sha256':sha(pc/'pre-about-capture-receipt.json'),'actual_current_pre_native_full_byte_receipt_sha256':sha(report/'native-checkpoint-before-r8.json'),'actual_current_pre_native_zero_action_receipt_sha256':sha(report/'pre-r8-offline-native-reuse.json'),'no_second_native_hash_or_graph_pass_before_actual_final_R8':True,'actual_post_final_R8_full_native_verification_required':True,'signing_attempted':False})
  else:
   after=checkpoint['verify_native_subset'](out,workspace_manifest,required);need(after==initial,'pre-About target changed native subset');write(report/'native-checkpoint-after-r8.json',after)
   need(glo['generated_roster'](src,out,gen)==j(root/'spc-native-checkpoint-workspace/proof/generated-after.json') and glo['action_graph'](src,out,env,report/'graph-after-pre-about')==gen and exporter.resolve_graph(src,out,rr.WORK/'depot_tools')==dex,'pre-About target graph/ABI drift')
   rr2,inp=glo['native_reachable'](src,out);need(rr2==reach and inp==input_sha and glo['direct_owners'](src,out,direct_sources+sorted(generated_cc),glo['TARGET'])==owners and prior_verifier['base64_graph_proof'](src,out)==j(proof/'base64-native-owner-graph.json'),'pre-About target native/base64 graph drift')
   zero=glo['zero_action_reuse'](src,out,native_sha,new_obj,apk_before,args,sealed_out,log_name='post-java-offline-native-dryrun.log');need(zero['zero_action_reuse_verified'] is True and seal_ok(),'pre-About native zero-action failed');write(report/'post-java-offline-native-reuse.json',zero)
  write(report/'source-mtime-proof.json',checkpoint['source_mtime_capture'](src,inventory))
 except Exception as exc:
  import hashlib
  post_pass=False;post_error={'type':type(exc).__name__,'sha256':hashlib.sha256(str(exc).encode()).hexdigest()}
 state={'schema':'sandium-java-capture-before-validation-v1','identity':actual_id,'phase':phase,'slice':i,'pre_private_slice':pc_slice if phase=='pre_about_complete' else None,'pre_capture_sha256':sha(pre_private(root,pc_slice)/'pre-about-capture-receipt.json') if phase=='pre_about_complete' else None,'native_subset_sha256':after['native_checkpoint_required_files_sha256'] if after is not None else None,'slice_status_sha256':sha(report/'java-slice-status.json'),'post_current_integrity_checks_passed':post_pass,'post_current_integrity_error':post_error,'output_equivalence_verified':False,'signing_attempted':False}
 write(layer_path/'slice-state.json',state);write(report/'java-stage-state.json',state)
 for n in ('pre-about-capture-receipt.json','pre-about-java-resource-proof.json','pre-about-target-closure.json','pre-about-raw.json','actual-source-postimages.json','dex-graph.json','direct-action-graph.json','native-checkpoint-proof.json','checkpoint-receipt.json','native-checkpoint-before-r8.json','native-checkpoint-after-r8.json','r8-no-native-actions.json','remote-audits.json','java-slice-status.json','post-java-offline-native-reuse.json','pre-about-complete-no-action-readback.json')+tuple(p.name for p in metrics):
  p=report/n
  if p.is_file():copy_checked(p,layer_path/'exports'/n)
 print('PRE_ABOUT_PRIVATE_CAPTURE_READY_BEFORE_EQUIVALENCE '+phase,flush=True)

def verify_inventory(src,rows,b):
 for n,h,m in rows:
  p=b.safe(src,n);need((p.is_file() and sha(p)==h and stat.S_IMODE(p.stat().st_mode)==m) if h is not None else not p.exists(),'actual staged source inventory drift '+n)
def stage_about(src,inventory,data,original,root,num,b,stage,report,identity):
 verify_inventory(src,inventory,b);rows,changes=stage['stage_art_about'](src,inventory,data,original,root,num,b);verify_inventory(src,rows,b)
 changed={x[0]:y[1] for x,y in zip(inventory,rows) if x!=y};need(len(inventory)==len(rows)==2572 and all(x[:1]+x[2:]==y[:1]+y[2:] for x,y in zip(inventory,rows)) and set(changed)=={'chrome/android/java/res/xml/about_chrome_preferences.xml','chrome/android/sandium_art_profile_derivation.json','chrome/android/sandium_art_profile_derived_exact_dex.json'},'actual About/ART final source delta differs')
 p=report/'final-actual-source-postimages.json';write(p,rows);r={'schema':'sandium-final-about-art-source-admission-v1',**identity,'pre_source_inventory_sha256':sha(report/'actual-source-postimages.json'),'final_source_inventory_sha256':sha(p),'actual_changed_paths':changed,'numbered_about_inverse_verified':True,'exact_about_art_inverse_verified':True};write(report/'about-source-admission.json',r);return rows,r

def final_about_step(glo,root,here,rr,b,head,num,original):
 # Same worker as completed pre-About target stage 2. The private pre capture was already persisted.
 import sys
 g,c,cap,val=mods(here);pre=pre_mod(here);report=root/'artifacts/spc-settings-combined-signed';st=j(layer(root,2)/'slice-state.json');identity={'checkout':head,'pipeline':str(num),'workflow':os.environ['CIRCLE_WORKFLOW_ID']};need(st==j(report/'java-stage-state.json') and all(st['identity'][k]==v for k,v in identity.items()) and st['identity']['java_job_number']==int(os.environ['CIRCLE_BUILD_NUM']) and st['identity']['java_job_uuid']==os.environ['CIRCLE_WORKFLOW_JOB_ID'] and st['post_current_integrity_checks_passed'] is True and st['phase'] in ('pre_about_partial','pre_about_complete'),'HOLD: actual pre-About producer invalid; private capture/state preserved')
 if st['phase']=='pre_about_partial' or 58*60-(time.time()-int((root/'.spc-current-job-start').read_text().strip()))<23*60:
  capture_layer=final_layer(root);capture_layer.mkdir(exist_ok=False);copy_checked(layer(root,2)/'slice-state.json',capture_layer/'slice-state.json');print('HOLD_FINAL_R8_NOT_ATTEMPTED_RETAIN_CURRENT_PRE_ABOUT_STATE',flush=True);return
 if st['pre_private_slice']==1:
  q=j(report/'pre-about-complete-no-action-readback.json');need(q==j(layer(root,2)/'exports/pre-about-complete-no-action-readback.json') and q['actual_compiler_invocations_in_this_stage']==0 and q['actual_post_final_R8_full_native_verification_required'] is True and q['actual_current_pre_native_full_byte_receipt_sha256']==sha(report/'native-checkpoint-before-r8.json') and q['actual_current_pre_native_zero_action_receipt_sha256']==sha(report/'pre-r8-offline-native-reuse.json'),'HOLD: explicit same-job no-action readback proof missing')
 pc=pre_private(root,st['pre_private_slice']);r=j(pc/'pre-about-capture-receipt.json');pid={k:r[k] for k in ('checkout','pipeline','workflow','java_job_number','java_job_uuid','native_job_number','native_checkpoint_proof_sha256','prior_slice_checkpoint_sha256')};need(all(pid[k]==v for k,v in identity.items()) and sha(pc/'pre-about-capture-receipt.json')==st['pre_capture_sha256'],'actual pre-About capture identity');before=pre['verify_pre'](pc,pid,g.parent/'admitted-master-java-resource.json')
 # Only now stage exact original About/ART input; no signer access/action.
 src=rr.WORK/'src';out=src/'out'/b.OUTPUT;inventory=j(report/'actual-source-postimages.json');gen=j(report/'direct-action-graph.json');dex=j(report/'dex-graph.json');native_proof=j(report/'native-checkpoint-proof.json');native_manifest=j(root/'spc-native-checkpoint-workspace/output-tree-manifest.json');required=required_from(root/'spc-native-checkpoint-workspace/proof');checkpoint=runpy.run_path(str(g/'native_checkpoint_workspace.py'));need(checkpoint['verify_native_subset'](out,native_manifest,required)==j(report/'native-checkpoint-before-r8.json'),'actual native subset before final About staging')
 for n,v in before['files'].items():need(sha(out/n)==v['sha256'],'actual live pre-About output differs from retained '+n)
 stage=runpy.run_path(str(here/'spc-settings-signed-data/master_signed_stage.py'));final_rows,about=stage_about(src,inventory,g.parent/'prior-2140-current-art',original,root,num,b,stage,report,identity)
 sys.path.insert(0,str(root/'tools'));from ci_remote import configure,remote_command,run_logged,audit;import export_m159_dex as exporter
 env={k:v for k,v in os.environ.items() if k=='BUILDBUDDY_API_KEY' or not any(x in k.upper() for x in ('TOKEN','PASSWORD','SECRET','API_KEY','CREDENTIAL','AUTH','KEYSTORE','SIGNING','SSH_'))};env.update(PATH=str(rr.WORK/'depot_tools')+os.pathsep+env['PATH'],DEPOT_TOOLS_UPDATE='0');env,remote=configure(src,rr.WORK/'depot_tools',env);need(remote==j(report/'remote-configuration.json'),'actual final About strict remote config drift')
 run_logged([str(rr.WORK/'depot_tools/gn'),'gen',str(out)],report/'final-about-gn.log',phase='checkpoint-first-final-about-gn',cwd=src,env=env,check=True);need(sha(out/'args.gn')==native_proof['args_sha256'] and glo['action_graph'](src,out,env,report/'graph-before-final-about')==gen and exporter.resolve_graph(src,out,rr.WORK/'depot_tools')==dex,'final About current GN graph differs')
 # Keep immutable prior pre-About report and evidence files. Current final R8 is invoked only here.
 for n in ('java-slice-status.json','remote-audits.json','r8-no-native-actions.json','native-checkpoint-after-r8.json','post-java-offline-native-reuse.json','source-mtime-proof.json','java-stage-state.json'):
  (report/n).rename(report/('pre-about-'+n))
 prior_status=j(report/'pre-about-java-slice-status.json');metrics=[report/n for n in prior_status['raw_metric_names']];audits=j(report/'pre-about-remote-audits.json')
 deadline=time.monotonic()+58*60-(time.time()-int((root/'.spc-current-job-start').read_text().strip()));budget=min(2400,int(deadline-time.monotonic()-19*60));print('FINAL_ABOUT_R8_BUDGET seconds='+str(budget),flush=True);need(budget>=180,'HOLD: pre-About capture safe, insufficient actual final R8/pack reserve')
 need(all(not b.safe(out,n.removeprefix('//out/'+out.name+'/')).exists() for n in dex['outputs']),'final R8 root unexpectedly existed before single invocation')
 capture_layer=final_layer(root);capture_layer.mkdir(exist_ok=False);actual_id=st['identity'];need(actual_id['prior_slice_checkpoint_sha256']==sha(cumulative(root,1)/'checkpoint-receipt.json'),'actual final Java job prior cumulative identity');
 if (report/'raw-capture-receipt.json').is_file():(report/'raw-capture-receipt.json').rename(report/'pre-about-raw-capture-receipt.json')
 mp=report/'metrics-slice-3.jsonl';lp=report/'compile-final-about-r8.log';result=run_logged(remote_command(out,str(mp),dex['compile_target'],budget,m159_extended=True),lp,phase='checkpoint-first-single-final-about-r8',cwd=src,env=env);retain_unadmitted_raw_outputs(out,capture_layer,report,cap['EXPECTED_OUTPUTS']|{pre['ZIP']},metrics+[mp],result.returncode,actual_id);remaining=compile_result(result,lp);metrics.append(mp);audits.append(audit(mp,require_fresh=False));write(report/'remote-audits.json',audits);write(report/'r8-no-native-actions.json',glo['reject_native_materialization'](metrics,required));phase='final_about_partial' if remaining else 'complete_unadmitted'
 if not remaining:
  current=cap['capture'](out=out,report=report,private=capture_layer/'r8-capture',metrics=metrics,dex=dex,old=j(g.parent/'semantic-current/prior-2150-incremental-root-actions.json')['r8'],required_native=required,identity=actual_id);write(report/'r8-lane-root-actions.json',{'r8':{k:v for k,v in current['actual_current_r8_root'].items() if k!='inputs'}})
  copy_checked(out/pre['ZIP'],capture_layer/'post-resource.zip')
  try:
   post=glo['java_resource_proof'](src,out,gen);write(report/'java-resource-proof.json',post);resource=pre['verify_after'](pc,out,before,post);write(report/'pre-post-about-resource-zip.json',resource)
   dx=glo['export_final_dex'](src,out,dex,exporter,env,head,sha(report/'final-actual-source-postimages.json'),rr.APK_SHA);write(report/'dex-export-receipt.json',dx);write(report/'dex-export-status.json',{'schema':'sandium-current-java-export-status-v1','attempted':True,'complete':True,'output_equivalence_verified':False})
  except Exception as exc:
   import hashlib
   write(report/'dex-export-status.json',{'schema':'sandium-current-java-export-status-v1','attempted':True,'complete':False,'output_equivalence_verified':False,'error_type':type(exc).__name__,'error_sha256':hashlib.sha256(str(exc).encode()).hexdigest()})
 status={'schema':'sandium-current-java-slice-status-v1','phase':phase,'exit':result.returncode,'failed_steps':0,'remaining_steps':remaining,'r8_target_complete':not remaining,'no_native_materializations':True,'raw_metric_names':[x.name for x in metrics],'apk_produced':False,'signing_attempted':False};write(report/'java-slice-status.json',status)
 after=None;post_pass=True;post_error=None
 try:
  verify_inventory(src,final_rows,b);after=checkpoint['verify_native_subset'](out,native_manifest,required);need(after==j(report/'native-checkpoint-before-r8.json'),'actual final About R8 changed native subset');write(report/'native-checkpoint-after-r8.json',after)
  need(glo['generated_roster'](src,out,gen)==j(root/'spc-native-checkpoint-workspace/proof/generated-after.json') and glo['action_graph'](src,out,env,report/'graph-after-final-about')==gen and exporter.resolve_graph(src,out,rr.WORK/'depot_tools')==dex,'actual final About graph drift');sealed=rr.WORK/'sealed-original-M159-output';need(glo['fresh_apk_empty'](out) and sha(sealed/'apks/ChromePublic.apk')==rr.APK_SHA,'original sealed APK changed before final retention');zero=glo['zero_action_reuse'](src,out,native_proof['native_link_sha256'],j(report/'native-object-postimages.json'),j(report/'sealed-apk-before.json'),native_proof['args_sha256'],sealed,log_name='post-final-about-offline-native.log');need(zero['zero_action_reuse_verified'] is True,'actual post-final native zero-action failed');write(report/'post-java-offline-native-reuse.json',zero);write(report/'source-mtime-proof.json',checkpoint['source_mtime_capture'](src,final_rows))
 except Exception as exc:
  import hashlib
  post_pass=False;post_error={'type':type(exc).__name__,'sha256':hashlib.sha256(str(exc).encode()).hexdigest()}
 state={'schema':'sandium-java-capture-before-validation-v1','identity':actual_id,'phase':phase,'slice':2,'pre_private_slice':st['pre_private_slice'],'pre_capture_sha256':st['pre_capture_sha256'],'native_subset_sha256':after['native_checkpoint_required_files_sha256'] if after else None,'slice_status_sha256':sha(report/'java-slice-status.json'),'post_current_integrity_checks_passed':post_pass,'post_current_integrity_error':post_error,'output_equivalence_verified':False,'signing_attempted':False}
 write(capture_layer/'slice-state.json',state);write(report/'java-stage-state.json',state)
 for n in ('current-r8-capture-receipt.json','dex-export-status.json','dex-export-receipt.json','dex-code.zip','r8-mapping.txt','java-resource-proof.json','pre-post-about-resource-zip.json','pre-about-java-resource-proof.json','pre-about-capture-receipt.json','about-source-admission.json','actual-source-postimages.json','final-actual-source-postimages.json','dex-graph.json','direct-action-graph.json','native-checkpoint-proof.json','checkpoint-receipt.json','native-checkpoint-before-r8.json','native-checkpoint-after-r8.json','r8-no-native-actions.json','remote-audits.json','java-slice-status.json')+tuple(x.name for x in metrics):
  q=report/n
  if q.is_file():copy_checked(q,capture_layer/'exports'/n)
 print('FINAL_ABOUT_R8_CAPTURE_READY_BEFORE_EQUIVALENCE '+phase,flush=True)

def archive_step(root,here,rr,b,head,num,i):
 g,c,_,_=mods(here);report=root/'artifacts/spc-settings-combined-signed';p=layer(root,i) if i==1 else final_layer(root);identity={'checkout':head,'pipeline':str(num),'workflow':os.environ['CIRCLE_WORKFLOW_ID']};w=cumulative(root,i)
 need(not (p/'capture-rejected.json').exists(),'HOLD: actual unadmitted compiler bytes persisted, prior current gate rejected; no archive/signing')
 if (p/'passthrough.json').is_file():need(i==2,'invalid first pass-through');w.mkdir(exist_ok=False);write(w/'passthrough.json',j(p/'passthrough.json'));return
 state=j(p/'slice-state.json');need(state==j(report/'java-stage-state.json') and all(state['identity'][k]==v for k,v in identity.items()) and state['identity']['java_job_number']==int(os.environ['CIRCLE_BUILD_NUM']) and state['identity']['java_job_uuid']==os.environ['CIRCLE_WORKFLOW_JOB_ID'] and state['slice_status_sha256']==sha(report/'java-slice-status.json'),'same actual Java worker stage identity');need(state['post_current_integrity_checks_passed'] is True,'HOLD: preserved private Java capture but post-current integrity checks failed')
 start=int((root/'.spc-current-job-start').read_text().strip());deadline=time.monotonic()+58*60-(time.time()-start);need(deadline>time.monotonic(),'HOLD: actual Java archive deadline');src=rr.WORK/'src';out=src/'out'/b.OUTPUT
 for n,h,mode in j(report/('actual-source-postimages.json' if state['phase'] in ('pre_about_partial','pre_about_complete') else 'final-actual-source-postimages.json')):
  q=b.safe(src,n);need((q.is_file() and sha(q)==h and stat.S_IMODE(q.stat().st_mode)==mode) if h is not None else not q.exists(),'current archive source drift '+n)
 required=required_from(root/'spc-native-checkpoint-workspace/proof');c['save_cumulative'](out=out,src=src,report=report,workspace=w,root=root,deadline=deadline,identity=state['identity'],required_native=required,phase=state['phase'],stock_helper_path=g/'native_checkpoint_workspace.py',backup=b,ninja=rr.WORK/'depot_tools/ninja')

def validator_step(root,here,rr,b,head,num,restore_receipt):
 g,c,cap,val=mods(here);identity={'checkout':head,'pipeline':str(num),'workflow':os.environ['CIRCLE_WORKFLOW_ID']};report=root/'artifacts/spc-settings-combined-signed';report.mkdir(exist_ok=False,parents=True);src=rr.WORK/'src';out=src/'out'/b.OUTPUT
 selected=select_checkpoint(root,here,identity,src,out,'package');p=selected['workspace']/'proof';lay=final_layer(root);state=j(lay/'slice-state.json');pre_private_path=pre_private(root,state['pre_private_slice']);need(sha(pre_private_path/'pre-about-capture-receipt.json')==state['pre_capture_sha256'],'actual retained pre-About capture hash drift');cap_sha=sha(p/'current-r8-capture-receipt.json');capture=cap['verify_capture'](private=lay/'r8-capture',report=p,receipt_sha256=cap_sha,expected_identity=selected['identity']);raw,rawrows=cap['root_witness']([p/n for n in j(p/'java-slice-status.json')['raw_metric_names']],j(p/'dex-graph.json'),j(g.parent/'semantic-current/prior-2150-incremental-root-actions.json')['r8'],selected['required']);need(raw==capture['actual_current_r8_root'] and rawrows==capture['actual_raw_metrics'],'actual independent R8 root/raw witness drift');need(j(lay/'slice-state.json')['identity']==selected['identity'],'current private output layer identity')
 for n in ('dex-export-status.json','dex-export-receipt.json','dex-code.zip','r8-mapping.txt','java-resource-proof.json','pre-about-java-resource-proof.json','pre-post-about-resource-zip.json','about-source-admission.json','final-actual-source-postimages.json'):
  need((p/n).is_file() and (lay/'exports'/n).is_file() and sha(p/n)==sha(lay/'exports'/n),'retained actual export missing/differs '+n)
 # All cumulative and original transport receipts verified before deleting only local disposable archives.
 native_helper=runpy.run_path(str(g/'native_checkpoint_workspace.py'));old,_,_=native_helper['check_workspace'](root/'spc-native-checkpoint-workspace',out,src,identity);removed=discard_verified_old_local_archive(root,old,selected);q=selected['workspace']/'transport/output.tar.zst';need(q.is_file() and not q.is_symlink() and q.stat().st_size==selected['receipt']['archive_bytes'],'wrong validated final local archive copy');q.unlink();removed['final_local_archive_bytes']=selected['receipt']['archive_bytes'];removed['final_archive_sha256']=selected['receipt']['archive_sha256'];write(report/'validator-local-archive-discard.json',removed)
 rr.restore(restore_receipt);src,_,_,_=rr.verified_folder(restore_receipt)
 id2={**identity,'validator_job_number':int(os.environ['CIRCLE_BUILD_NUM']),'validator_job_uuid':os.environ['CIRCLE_WORKFLOW_JOB_ID'],'java_job_number':selected['identity']['java_job_number'],'java_job_uuid':selected['identity']['java_job_uuid'],'native_job_number':selected['identity']['native_job_number']};vdir=root/'spc-java-validation-workspace'
 try:result=val['validate'](capture=capture,retained_outputs=lay/'r8-capture/outputs',proof=p,prior_dex=g.parent/'semantic-current/prior-2150-dex-export-receipt.json',prior_art=g.parent/'prior-2140-current-art',src=src,art_tool=here/'sandium_m159_art_profile.py',validation_dir=vdir,identity=id2,cumulative_receipt_sha256=sha(selected['workspace']/'checkpoint-receipt.json'),capture_receipt_sha256=cap_sha,pre_private=pre_private_path,post_resource_zip=lay/'post-resource.zip')
 finally:
  if vdir.exists():
   for n in ('java-validation-success.json','java-validation-rejected.json','profile-roundtrip.json','baseline.prof'):
    q=vdir/n
    if q.is_file():shutil.copyfile(q,report/n)
 need(result['verified'] is True,'actual current Java validator did not pass')

def package_current(glo,selected,root,here,report,src,out,dex,required,identity,deadline):
 g,c,cap,val=mods(here);p=selected['workspace']/'proof';lay=final_layer(root);state=j(lay/'slice-state.json');pre_private_path=pre_private(root,state['pre_private_slice']);need(sha(pre_private_path/'pre-about-capture-receipt.json')==state['pre_capture_sha256'],'actual retained pre-About capture hash drift');cap_sha=sha(p/'current-r8-capture-receipt.json');capture=cap['verify_capture'](private=lay/'r8-capture',report=p,receipt_sha256=cap_sha,expected_identity=selected['identity']);raw,rawrows=cap['root_witness']([p/n for n in j(p/'java-slice-status.json')['raw_metric_names']],j(p/'dex-graph.json'),j(g.parent/'semantic-current/prior-2150-incremental-root-actions.json')['r8'],selected['required']);need(raw==capture['actual_current_r8_root'] and rawrows==capture['actual_raw_metrics'],'actual independent R8 root/raw witness drift');vr=root/'spc-java-validation-workspace';v=j(vr/'java-validation-success.json');id2={**identity,'validator_job_number':v['validator_job_number'],'validator_job_uuid':v['validator_job_uuid'],'java_job_number':selected['identity']['java_job_number'],'java_job_uuid':selected['identity']['java_job_uuid'],'native_job_number':selected['identity']['native_job_number']};need(v['validator_job_number']!=int(os.environ['CIRCLE_BUILD_NUM']) and v['validator_job_uuid']!=os.environ['CIRCLE_WORKFLOW_JOB_ID'],'same job cannot validate and package')
 val['package_admit'](validation_dir=vr,expected_validation_sha256=sha(vr/'java-validation-success.json'),expected_identity=id2,capture=capture,proof=p,cumulative_receipt_sha256=sha(selected['workspace']/'checkpoint-receipt.json'),capture_receipt_sha256=cap_sha,pre_private=pre_private_path,post_resource_zip=lay/'post-resource.zip')
 for n in ('r8-lane-root-actions.json','r8-no-native-actions.json','dex-export-receipt.json','dex-code.zip','r8-mapping.txt','java-resource-proof.json','pre-about-java-resource-proof.json','pre-about-capture-receipt.json','pre-post-about-resource-zip.json','current-r8-capture-receipt.json'):
  q=report/n;shutil.copyfile(p/n,q);need(sha(q)==sha(p/n),'actual package proof copy drift '+n)
 need(sha(report/'final-actual-source-postimages.json')==sha(p/'final-actual-source-postimages.json') and sha(report/'about-source-admission.json')==sha(p/'about-source-admission.json'),'actual replayed final About source differs from validated producer');shutil.copyfile(vr/'java-validation-success.json',report/'java-validation-success.json');shutil.copyfile(vr/'profile-roundtrip.json',report/'pre-sign-independent-profile-roundtrip.json');shutil.copyfile(selected['workspace']/'checkpoint-receipt.json',report/'java-cumulative-checkpoint-receipt.json')
 pre=pre_mod(here);pre_roots=set(x for v in pre['ROOTS'].values() for x in v['outputs']);root_files={n:selected['manifest']['entries'][n] for n in pre_roots};need(all(v['type']=='file' for v in root_files.values()),'actual final pre-target roots absent from cumulative manifest');final_resource=j(p/'java-resource-proof.json');need(all(root_files[n]['sha256']==final_resource[k] for n,k in ((pre['JAR'],'java_jar_sha256'),(pre['ZIP'],'resource_zip_sha256'),(pre['INFO'],'resource_info_sha256'),(pre['RTXT'],'r_text_sha256'))),'actual final cumulative Java/resource root files differ from validated proof');result={'capture':capture,'r8_actions':j(report/'r8-lane-root-actions.json'),'compile_target':dex['compile_target'],'actual_final_pre_target_root_files':root_files};verify_package_r8(result,src,out,report,glo['b'],pre=True,suffix='before-stock-setup')
 return result

def verify_package_r8(package,src,out,report,b,pre,metrics=(),suffix=None):
 current=package['capture'];required=set(current['actual_output_files'])|set(package['actual_final_pre_target_root_files'])
 for n,v in package['actual_final_pre_target_root_files'].items():
  p=b.safe(out,n);need(p.is_file() and not p.is_symlink() and p.stat().st_size==v['bytes'] and sha(p)==v['sha256'],'stock package current pre-target Java/resource output changed '+n)
 for n,v in current['actual_output_files'].items():
  p=b.safe(out,n);need(p.is_file() and not p.is_symlink() and p.stat().st_size==v['bytes'] and sha(p)==v['sha256'],'stock package current R8 output changed '+n)
 if not pre:
  for p in metrics:
   with Path(p).open() as f:
    for l in f:
     if not l.strip():continue
     row=json.loads(l);outs=row.get('outputs');need(not(isinstance(outs,list) and not row.get('no_exec') and set(outs)&required),'stock packager unexpectedly rematerialized current R8')
 else:
  binary=b.safe(src,'third_party/siso/cipd/siso');env={k:v for k,v in os.environ.items() if not any(x in k.upper() for x in ('TOKEN','PASSWORD','SECRET','API_KEY','CREDENTIAL','AUTH','KEYSTORE','SIGNING','SSH_'))};env['DEPOT_TOOLS_UPDATE']='0'
  with tempfile.TemporaryDirectory(prefix='spc-java-offline-reuse-') as logs:
   r=subprocess.run([str(binary),'ninja','-C',str(out),'-offline','-n','-config','googlechrome,remote-link','-log_dir',os.path.relpath(logs,out),package['compile_target']],cwd=src,env=env,text=True,capture_output=True,timeout=180)
  raw=r.stdout+'\n'+r.stderr;need(r.returncode==0 and len(raw.encode())<=4*1024**2,'actual R8 zero-action dry run failed');proof=b.zero_steps_proof(raw);need(proof['planned_steps']==0,'actual R8 current output requires rebuild');write(report/('r8-zero-action-'+(suffix or 'pre-stock')+'.json'),proof)
 write(report/('r8-retained-byte-'+(suffix or ('pre-stock' if pre else 'post-stock'))+'.json'),{'all_six_actual_current_r8_output_bytes_verified':True,'all_six_actual_final_pre_target_java_resource_root_output_bytes_verified':True,'actual_native_java_rematerialization_permitted':False,'actual_current_r8_root':current['actual_current_r8_root']})

def public_report(root,mode,pipeline):
 """Only safe receipt/hash evidence on failure; historical full report only for actual fully verified stock candidate."""
 report=root/'artifacts/spc-settings-combined-signed';pub=root/'spc-java-public-report';need(not pub.exists() and not pub.is_symlink(),'stale public report')
 if mode=='package' and (report/'verified/candidate-receipt.json').is_file():
  c=j(report/'verified/candidate-receipt.json');a=j(report/'apk-receipt.json');apk=report/'verified'/f'Sandium-{pipeline}.apk'
  need(c['checkout']==os.environ['CIRCLE_SHA1'] and c['pipeline_number']==int(pipeline) and apk.is_file() and not apk.is_symlink() and apk.stat().st_size==c['apk_bytes'] and sha(apk)==c['apk_sha256']==a['apk_sha256'] and a['all_reviewed_feature_proofs_verified'] is True and len(a['verified_feature_gate_ids'])==17 and a['apk_signature_verified'] is True and a['apk_signer_sha256']=='32a2fc74d731105859e5a85df16d95f102d85b22099b8064c5d8915c61dad1e0','actual signed candidate not admitted for full artifact exposure')
  report.rename(pub);return
 pub.mkdir();allowed={'java-slice-status.json','java-stage-state.json','current-r8-capture-receipt.json','dex-export-status.json','java-cumulative-checkpoint-receipt.json','r8-no-native-actions.json','native-checkpoint-before-r8.json','native-checkpoint-after-r8.json','post-java-offline-native-reuse.json','workspace-restore-receipt.json','java-validation-success.json','java-validation-rejected.json','profile-roundtrip.json','r8-zero-action-before-stock-setup.json','r8-retained-byte-before-stock-setup.json','r8-retained-byte-pre-stock.json','r8-retained-byte-post-stock.json','pre-sign-independent-profile-roundtrip.json','about-r8-capture-receipt.json','about-r8-validation-receipt.json','pre-about-capture-receipt.json','pre-about-target-closure.json','pre-about-raw.json','about-source-admission.json','pre-post-about-resource-zip.json','raw-capture-receipt.json','capture-rejected.json','checkpoint-literal-path-preflight.json','pre-about-complete-no-action-readback.json'}
 for n in sorted(allowed):
  p=report/n
  if p.is_file() and not p.is_symlink():
   # The exact literal path diagnostic may contain the bounded observed WebP
   # roster. Other public receipt bounds and exposure policy remain unchanged.
   cap=16*1024**2 if n=='checkpoint-literal-path-preflight.json' else 4*1024**2
   need(p.stat().st_size<cap,'public receipt size bound');shutil.copyfile(p,pub/n)
 write(pub/'public-report-scope.json',{'schema':'sandium-compact-public-diagnostic-v1','only_reviewed_receipt_hash_metadata':True,'no_unadmitted_binary_or_map':True,'stock_verified_apk':False})


def discard_verified_old_local_archive(root,workspace_receipt,selected):
 old=root/'spc-native-checkpoint-workspace/transport/output.tar.zst';need(old.is_file() and not old.is_symlink() and old.stat().st_size==workspace_receipt['archive_bytes'],'wrong earlier local native archive')
 # Caller just fully rehashed original and selected archives through stock check_workspace/check_cumulative. Keep original proof and manifest.
 need(selected['receipt']['native_checkpoint_proof_sha256']==sha(root/'spc-native-checkpoint-workspace/proof/native-checkpoint-proof.json'),'new selected current state not bound to earlier native proof')
 old.unlink();removed={'native_local_archive_bytes':workspace_receipt['archive_bytes'],'native_archive_sha256':workspace_receipt['archive_sha256'],'original_native_proof_and_manifest_retained':True,'remote_workspace_unchanged':True}
 earlier=selected.get('earlier')
 if earlier:
  q=earlier['workspace']/'transport/output.tar.zst';need(q.is_file() and not q.is_symlink() and q.stat().st_size==earlier['receipt']['archive_bytes'],'wrong earlier local Java archive');q.unlink();removed['earlier_java_local_archive_bytes']=earlier['receipt']['archive_bytes'];removed['earlier_java_archive_sha256']=earlier['receipt']['archive_sha256']
 return removed


def run_final_about_guarded(glo,root,here,rr,b,head,num,original):
 try:final_about_step(glo,root,here,rr,b,head,num,original)
 except Exception as exc:preserve_failed_capture(root,root/'artifacts/spc-settings-combined-signed',2,exc,final=True)
