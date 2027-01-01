"""Fresh current direct native object-only diagnostic. No full ABI proof or product admission."""
import hashlib,json,re,stat,subprocess,tempfile,time
from pathlib import Path

def need(x,m):
 if not x:raise ValueError(m)
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def write(p,v):Path(p).write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def safe_target(n,kind):
 need(isinstance(n,str) and re.fullmatch(r'[A-Za-z0-9_./+-]+',n) and Path(n).as_posix()==n and '..' not in Path(n).parts and not n.startswith('/') and '\\' not in n,'unsafe exact diagnostic target')
 need((n.startswith('obj/') and n.endswith('.o')) if kind=='object' else n.startswith('gen/'),'outside exact diagnostic target kind');return n

def compile_plan(src,out,ninja,manifest,owner_review,gen,graph,dex,report,direct_owners,reachable):
 src=Path(src).resolve();out=Path(out).resolve();report=Path(report);prefix='//out/'+out.name+'/'
 changed=sorted(n for n in manifest['files'] if n.endswith('.cc'));need(changed and len(changed)<=80 and owner_review['unambiguous_all_reachable'] is True,'actual reviewed changed native owner admission unavailable');rows=[r for r in owner_review['all_actual_direct_owners'] if r['source'] in changed];need(len(rows)==len(changed) and {r['source'] for r in rows}==set(changed),'missing or ambiguous current direct native owner');
 oldgen=gen['generated'];need(len(oldgen)==len(set(oldgen)) and len(oldgen)>=23,'actual mandatory JNI/Mojo roster incomplete')
 more={x for vs in graph['selected_actual_generated_candidate_outputs'].values() for x in vs};fullgen=set(oldgen)|more
 generated={safe_target(n.removeprefix(prefix),'generated') for n in fullgen if n.startswith(prefix)};need(len(generated)==len(fullgen) and 23<=len(generated)<=128,'actual bounded generated target path/roster mismatch')
 def normalized_label(label):return label.removeprefix('//').split('(',1)[0]
 producer_map={n:set() for n in generated}
 descs=graph['current_legacy_JNI_Mojo_descriptors'];selected=graph['selected_actual_generated_candidate_outputs']
 for label,values in [(k,v['outputs']) for k,v in descs.items()]+list(selected.items()):
  for x in set(values)&fullgen:producer_map[x.removeprefix(prefix)].add(normalized_label(label))
 need(all(len(v)==1 for v in producer_map.values()),'actual mandatory generated output has missing or ambiguous graph producer')
 producer_map={n:next(iter(v)) for n,v in producer_map.items()}
 for n in manifest['files']:
  if n.endswith('.mojom'):need(any(Path(n).stem+'.mojom' in x for x in generated),'actual changed Mojo generator missing '+n)
 cc={n[2:] for n in fullgen if n.endswith('.cc')};grows=direct_owners(src,out,sorted(cc),'libchrome.so');need({r['source'] for r in grows}==cc and len(grows)==len(cc),'actual generated C++ owner incomplete');rows+=grows;targets={safe_target(r['target'],'object') for r in rows};need(len(targets)==len(rows) and targets<=set(reachable),'actual direct/gen owner outside native production reachable graph');requested=sorted(targets|generated);need(len(requested)<=208,'diagnostic target bound')
 def forbidden(n):return n in {'libchrome.so','lib.unstripped/libchrome.so',dex['compile_target'],dex['mapping_path']} or n.endswith(('.apk','.idsig','.r8dex.jar'))
 with tempfile.TemporaryFile() as f:
  subprocess.run([str(ninja),'-C',str(out),'-t','inputs']+requested,cwd=src,stdout=f,stderr=subprocess.PIPE,timeout=180,check=True);need(0<f.tell()<=256*1024**2,'actual diagnostic target input list bound');f.seek(0);raw=f.read();inputs=raw.decode('utf-8','strict').splitlines();need(not any(forbidden(n) for n in inputs),'diagnostic target input contains production native link/R8/APK/sign output')
 for n in requested:
  p=out/n;need(p.resolve().is_relative_to(out) and not p.exists() and not p.is_symlink(),'fresh diagnostic requested output already present '+n)
 plan={'schema':'sandium-green-current-direct-object-only-plan-v1','actual_changed_native_sources':changed,'actual_direct_owner_edges':rows,'actual_requested_native_objects':sorted(targets),'actual_requested_generated_outputs':sorted(generated),'actual_generated_producer_GN_labels':producer_map,'actual_requested_targets':requested,'actual_static_target_inputs_sha256':hashlib.sha256(raw).hexdigest(),'actual_static_target_inputs_rows':len(inputs),'fresh_all_requested_outputs_absent':True,'full_native_link_requested':False,'R8_requested':False,'APK_requested':False,'signing_attempted':False};write(report/'direct-object-compile-plan.json',plan);return plan

def reduce_metrics(out,metrics,plan,dex,exitcode):
 out=Path(out);p=Path(metrics);objects=set(plan['actual_requested_native_objects']);generated=set(plan['actual_requested_generated_outputs']);targets=objects|generated;w={};bad=[];forbidden=[];duplicates=[];rows=0
 need(p.is_file() and 0<p.stat().st_size<=512*1024**2,'actual scoped compile raw metrics missing/oversized')
 with p.open() as f:
  for line in f:
   if not line.strip():continue
   x=json.loads(line);need(isinstance(x,dict),'malformed actual compile metric');rows+=1
   if not x.get('step_id'):continue
   if any(x.get(k) is True for k in ('err','scandeps_err','deps_log_err')):bad.append({'step_id':x['step_id'],'action':x.get('action'),'rule':x.get('rule')});continue
   if x.get('no_exec') is True:continue
   outs=x.get('outputs',[]);need(isinstance(outs,list) and all(isinstance(n,str) for n in outs),'invalid actual action outputs')
   if any(n in {'libchrome.so','lib.unstripped/libchrome.so',dex['compile_target'],dex['mapping_path']} or n.endswith(('.apk','.idsig','.r8dex.jar')) for n in outs):forbidden.append(x['step_id'])
   for n in sorted(targets&set(outs)):
    if n in w:duplicates.append(n);continue
    remote=x.get('is_remote') is True or x.get('cached') is True;local=x.get('is_local') is True;digest=x.get('digest','');valid=bool(x.get('gn_target') and x.get('rule') and x.get('cmdhash'))
    if n in objects:valid=valid and x.get('action') in ('cc','cxx') and remote and not local and isinstance(digest,str) and bool(re.fullmatch(r'[0-9a-f]{64}/[0-9]+',digest))
    else:valid=valid and x.get('gn_target','').removeprefix('//').split('(',1)[0]==plan['actual_generated_producer_GN_labels'][n] and ((remote and not local and isinstance(digest,str) and bool(re.fullmatch(r'[0-9a-f]{64}/[0-9]+',digest))) or (local and not remote))
    w[n]={k:x.get(k) for k in ('step_id','action','rule','gn_target','cmdhash','digest','is_remote','cached','is_local')};w[n]['actual_action_witness_valid']=bool(valid)
 post={}
 for n in sorted(targets):
  q=out/n
  if q.is_file() and not q.is_symlink() and q.resolve().is_relative_to(out) and stat.S_ISREG(q.stat().st_mode) and q.stat().st_size>0:post[n]={'sha256':sha(q),'bytes':q.stat().st_size}
 missing=sorted(targets-set(w)|targets-set(post));invalid=sorted(n for n,v in w.items() if not v['actual_action_witness_valid']);complete=exitcode==0 and not (bad or forbidden or duplicates or missing or invalid)
 return {'schema':'sandium-green-current-direct-object-only-proof-v1','actual_compiler_exit':exitcode,'actual_metrics_sha256':sha(p),'actual_metric_rows':rows,'actual_requested_objects_count':len(objects),'actual_requested_generated_count':len(generated),'actual_action_witnesses':w,'actual_postimages':post,'actual_requested_output_missing':missing,'actual_invalid_requested_witnesses':invalid,'actual_duplicate_requested_witnesses':duplicates,'actual_failed_actions':bad,'actual_forbidden_native_link_R8_or_APK_actions':forbidden,'exact_direct_native_diagnostic_pass':complete,'full_native_ABI_or_link_verified':False,'R8_verified':False,'APK_produced':False,'signing_attempted':False,'Green_runtime_verified':False}

def run(src,out,report,plan,dex,env,remote_command,run_logged,deadline):
 report=Path(report);targets=plan['actual_requested_targets'];budget=min(1200,int(deadline-time.monotonic())-120);need(budget>=180,'insufficient real deadline reserve for direct native compile');mp=report/'direct-object-compile-metrics.jsonl';lp=report/'direct-object-compile.log';r=run_logged(remote_command(out,str(mp),targets[0],budget,m159_extended=True)+targets[1:],lp,phase='current-green-direct-native-objects-only',cwd=src,env=env);state={'actual_compiler_exit':r.returncode,'actual_budget_seconds':budget,'actual_compile_log_sha256':sha(lp),'actual_metrics_available':mp.is_file(),'full_native_ABI_or_link_verified':False,'APK_produced':False,'signing_attempted':False};write(report/'direct-object-compile-status.json',state)
 if mp.is_file() and mp.stat().st_size:
  proof=reduce_metrics(out,mp,plan,dex,r.returncode);write(report/'direct-object-compile-proof.json',proof);return proof
 need(False,'actual direct native diagnostic returned without raw metrics; status/log preserved')
