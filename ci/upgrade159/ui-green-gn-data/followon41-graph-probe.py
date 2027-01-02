"""Current immutable dormant candidate GN and Ninja static graph only.
No build, no signing, no raw signing arguments/artifact bytes.
"""
import hashlib,json,re,subprocess,tempfile,gzip,stat,shutil,time
from pathlib import Path

def need(x,m):
 if not x:raise ValueError(m)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def digest(x):return hashlib.sha256(x).hexdigest()
def write(p,v):Path(p).write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def canonical(src,n):
 p=Path(n);need(not p.is_absolute() and '..' not in p.parts and p.as_posix()==n and '\\' not in n,'unsafe exact source path');q=src/p;need(q.resolve().is_relative_to(src) and not q.is_symlink() and not any(z.is_symlink() for z in q.parents if z.is_relative_to(src)),'non-contained source path');return q

def apply_source(src,inventory,manifest,patch,manifest_sha,patch_sha,report):
 src=Path(src).resolve();m=json.loads(Path(manifest).read_bytes());need(sha(manifest)==manifest_sha and sha(patch)==patch_sha==m['combined_patch_sha256'] and m['base_commit']=='5663871d66b436f869e34e049d4fe12a8f67ccc9' and m['full_exact_forward_reverse'] is True and m['Android_compiled'] is False and m['runtime_verified'] is False,'wrong independently composed dormant source manifest');need(len(m['files'])==m['paths'] and 30<=m['paths']<=180,'invalid dormant source roster')
 before={n:(h,mode) for n,h,mode in inventory};need(len(before)==len(inventory),'duplicate actual parent source map');stock=m.get('stock_preimage_pins_needing_worker_mode_readback',{});untracked_existing={n for n,v in m['files'].items() if n not in before and v['pre_sha256'] is not None};need(set(stock)==untracked_existing,'exact pinned stock preimage roster differs from old actual modified source inventory');stock_observed={};worker_mode={}
 for n,v in m['files'].items():
  q=canonical(src,n);h=v['pre_sha256'];mode=v['mode'];need(mode in (0o600,0o644,0o664),'wrong admitted source mode')
  if n in stock:
   pin=stock[n];need(q.is_file() and not q.is_symlink() and sha(q)==h==pin['pre_sha256'] and pin['checkout_mode_preserve_verified_on_worker'] is True and re.fullmatch(r'[a-f0-9]{40}',pin['git_blob']),'actual pinned new stock source preimage mismatch '+n);raw=q.read_bytes();blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest();mode=stat.S_IMODE(q.stat().st_mode);need(blob==pin['git_blob'] and mode in (0o644,0o664),'actual exact stock git blob or non-executable mode mismatch '+n);stock_observed[n]={'pre_sha256':h,'git_blob':blob,'actual_worker_mode':mode,'mode_preserved':True}
  else:
   need(before.get(n,(None,None))[0]==h and (n not in before or h is None or before[n][1]==mode),'actual parent source roster mismatch '+n)
   need(((q.is_file() and sha(q)==h and stat.S_IMODE(q.stat().st_mode)==mode) if h is not None else not q.exists()),'actual source preimage/absence mismatch '+n)
  worker_mode[n]=mode
 # Scratch exact forward/reverse replay before mutation; no source outside review.
 with tempfile.TemporaryDirectory(prefix='green-dormant-source-inverse-') as t:
  scratch=Path(t)
  for n,v in m['files'].items():
   q=scratch/n;q.parent.mkdir(parents=True,exist_ok=True)
   if v['pre_sha256'] is not None:shutil.copy2(src/n,q)
  for rev in (False,True,False):
   subprocess.run(['patch','--batch','--reverse' if rev else '--forward','--fuzz=0','-p1','-i',str(Path(patch).resolve())],cwd=scratch,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=90)
   for n,v in m['files'].items():
    q=scratch/n;h=v['pre_sha256'] if rev else v['post_sha256'];need((q.is_file() and sha(q)==h) if h is not None else not q.exists(),'exact no-fuzz scratch inverse/forward mismatch '+n)
  actual=set(x.relative_to(scratch).as_posix() for x in scratch.rglob('*') if x.is_file() or x.is_symlink());need(actual==set(m['files']),'scratch exact source roster differs after forward patch')
 subprocess.run(['patch','--batch','--forward','--fuzz=0','-p1','-i',str(Path(patch).resolve())],cwd=src,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=90)
 after=dict(before)
 for n,v in m['files'].items():
  q=canonical(src,n);need(q.is_file() and not q.is_symlink() and sha(q)==v['post_sha256'],'actual postimage hash mismatch '+n);q.chmod(worker_mode[n]);after[n]=(v['post_sha256'],worker_mode[n])
 for n,(h,mode) in after.items():
  q=canonical(src,n);need((q.is_file() and sha(q)==h and stat.S_IMODE(q.stat().st_mode)==mode) if h is not None else not q.exists(),'unexpected actual untouched product source drift '+n)
 result=[[n,*after[n]] for n in before]+[[n,*after[n]] for n in sorted(set(after)-set(before))];report=Path(report);write(report/'actual-candidate-source-postimages.json',result);write(report/'source-replay-proof.json',{'schema':'sandium-green-dormant-gn-source-replay-v1','candidate_manifest_sha256':manifest_sha,'candidate_patch_sha256':patch_sha,'source_roster_count':len(result),'exact_changed_paths':sorted(m['files']),'exact_prior_source_roster_replayed':True,'actual_additional_pinned_stock_preimages':stock_observed,'actual_additional_stock_mode_readback_count':len(stock_observed),'exact_forward_reverse_no_fuzz':True,'actual_current_source_inventory_sha256':sha(report/'actual-candidate-source-postimages.json'),'dormant_diagnostic_only':True,'Green_full_runtime_implementation_admitted':False,'compile_attempted':False,'signing_attempted':False});return result

def query_gn(src,out,gn,env,m,report,deadline=None):
 report=Path(report);cache={};refs={};owners={};candidate_generated={};path_seen={};partial=[];deadline=deadline or (time.monotonic()+600)
 def remaining(cap=60):return max(1,min(cap,int(deadline-time.monotonic())))
 def desc(label):
  if label in cache:return cache[label]
  need('__create' not in label and 'signing' not in label.lower(),'signing args not requested')
  need(time.monotonic()<deadline,'bounded graph descriptor deadline');p=subprocess.run([str(gn),'desc',str(out),label,'--format=json'],cwd=src,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=remaining());need(p.returncode==0 and 0<len(p.stdout)<=64*1024**2,'actual GN owner descriptor failed '+label);v=json.loads(p.stdout);need(len(v)==1,'ambiguous actual GN owner '+label);k,q=next(iter(v.items()));outputs=q.get('outputs',[]);normalized=[x.removeprefix('//out/'+out.name+'/') for x in outputs];row={'label':k,'type':q.get('type'),'script':q.get('script'),'descriptor_sha256':digest(p.stdout),'canonical_descriptor_sha256':digest(json.dumps(v,sort_keys=True,separators=(',',':')).encode()),'canonical_target_row_sha256':digest(json.dumps(q,sort_keys=True,separators=(',',':')).encode()),'actual_args_sha256':digest(json.dumps(q.get('args',[]),sort_keys=True,separators=(',',':')).encode()),'actual_output_roster_sha256':digest(json.dumps(sorted(normalized),separators=(',',':')).encode()),'actual_output_count':len(outputs),'sources':q.get('sources',[]),'inputs':q.get('inputs',[]),'public':q.get('public',[]),'data':q.get('data',[]),'outputs':outputs};need(len(cache)<512,'bounded exact current source owner descriptors exceeded');cache[label]=row;return row
 # Existing legacy GN descriptors plus current actual JNI output roster. Do not
 # treat raw all JNI source/header outputs as admitted future build scope yet.
 extra={}
 for label in ('//chrome/android:chrome_jni_headers__action','//chrome/android:libchrome__jni_registration','//chrome/android:libchrome__jni_registration_source_set','//third_party/blink/public/mojom:mojom_core__parser_action','//third_party/blink/public/mojom:mojom_core__generator','//third_party/blink/public/mojom:mojom_core_blink__generator','//third_party/blink/public/mojom:mojom_core_shared__generator', '//chrome/common:mojo_bindings__parser_action', '//chrome/common:mojo_bindings_shared__generator', '//chrome/common:mojo_bindings__generator', '//chrome/common:mojo_bindings__generate_message_ids'):
  if time.monotonic()>=deadline:partial.append({'label':label,'reason':'bounded_legacy_descriptor_deadline'});continue
  try:r=desc(label)
  except (subprocess.TimeoutExpired,ValueError) as e:partial.append({'label':label,'reason':type(e).__name__});continue
  extra[label]={'type':r['type'],'script':r['script'],'descriptor_sha256':r['descriptor_sha256'],'canonical_descriptor_sha256':r['canonical_descriptor_sha256'],'actual_args_sha256':r['actual_args_sha256'],'actual_output_roster_sha256':r['actual_output_roster_sha256'],'actual_output_count':r['actual_output_count'],'outputs':r['outputs'],'sources':r['sources'],'inputs':r['inputs']}
  for n in m['files']:
   basename=Path(n).stem
   hits=[x for x in r['outputs'] if x.startswith('//out/'+out.name+'/') and (n.endswith('.java') and basename+'_jni.h' in x or n.endswith('.mojom') and basename+'.mojom' in x)]
   if hits:candidate_generated.setdefault(label,set()).update(hits)
 resource_graphs={}
 for role,label in (('link','//chrome/android:chrome_public_apk__compile_resources'),('optimizer','//chrome/android:chrome_public_apk__optimize_resources')):
  if time.monotonic()>=deadline:partial.append({'label':label,'reason':'bounded_resource_descriptor_deadline'});continue
  try:r=desc(label);resource_graphs[role]=r['canonical_target_row_sha256']
  except (subprocess.TimeoutExpired,ValueError) as e:partial.append({'label':label,'reason':type(e).__name__})
 # GN refs accepts a list of source paths and returns the union of target
 # labels. Reconstruct per-source membership from each actual exact-label
 # descriptor; a union hit alone is never a per-source owner witness.
 sources=sorted(m['files']);batch={'schema':'sandium-gn-source-refs-union-v1','exact_requested_sources':sources,'source_roster_sha256':digest(json.dumps(sources,separators=(',',':')).encode()),'labels':[],'exit':None,'status':'not_run','per_source_labels_from_descriptor_membership_only':True,'skipped_signing_descriptors':[]};labels=[]
 if time.monotonic()<deadline:
  try:
   p=subprocess.run([str(gn),'refs',str(out)]+['//'+n for n in sources],cwd=src,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=remaining(120));need(len(p.stdout)<=4*1024**2 and len(p.stderr)<=1024**2,'bounded exact GN batched refs');ls=[x.strip() for x in p.stdout.decode('utf-8','strict').splitlines() if x.strip()];batch.update(exit=p.returncode,stdout_sha256=digest(p.stdout),stderr_sha256=digest(p.stderr));need(p.returncode==0 and bool(ls) and all(x.startswith('//') and ':' in x for x in ls) and len(ls)==len(set(ls)) and len(ls)<=512,'invalid or unbounded actual GN batched refs response');labels=sorted(ls);batch.update(labels=labels,status='pass')
  except (subprocess.TimeoutExpired,ValueError,UnicodeError) as e:batch['status']='fail';partial.append({'reason':'actual_batched_refs_'+type(e).__name__})
 else:partial.append({'reason':'bounded_batched_refs_deadline'})
 write(report/'candidate-batch-source-refs.json',batch)
 for n in sources:owners[n]=[]
 for label in labels:
  if '__create' in label or 'signing' in label.lower():batch['skipped_signing_descriptors'].append(label);continue
  # Deliberately do not expand unrelated all-toolchain descriptors in this
  # limited current direct-object diagnostic. The broad graph stays incomplete.
  if label not in cache:partial.append({'label':label,'reason':'explicitly_not_expanded_in_direct_object_diagnostic'});continue
  try:r=desc(label)
  except (subprocess.TimeoutExpired,ValueError,UnicodeError) as e:partial.append({'label':label,'reason':type(e).__name__});continue
  for n in sources:
   path='//'+n;relation=[k for k in ('inputs','sources','public','data','outputs') if isinstance(r.get(k),list) and path in r[k]]
   if not relation:continue
   present=bool(set(relation)&{'inputs','sources'});rec={k:r[k] for k in ('label','type','script','descriptor_sha256','canonical_descriptor_sha256','canonical_target_row_sha256','actual_args_sha256','actual_output_roster_sha256','actual_output_count','outputs')};rec['exact_source_is_direct_input']=present;rec['actual_exact_descriptor_relations']=relation;owners[n].append(rec)
   if present:
    basename=Path(n).stem
    generated=[x for x in r['outputs'] if x.startswith('//out/'+out.name+'/') and (basename+'_jni.h' in x or (n.endswith('.mojom') and basename+'.mojom' in x))]
    if generated:candidate_generated.setdefault(r['label'],set()).update(generated)
 for n in sources:refs[n]={'labels':sorted(x['label'] for x in owners[n]),'derived_from_exact_descriptor_membership_only':True,'union_query_complete':batch['status']=='pass','unresolved_or_indirect':not any(x['exact_source_is_direct_input'] for x in owners[n])}
 write(report/'candidate-batch-source-refs.json',batch)
 write(report/'candidate-direct-source-owners.json',{'source_refs':refs,'actual_batch_source_refs_sha256':sha(report/'candidate-batch-source-refs.json'),'actual_batch_source_refs_status':batch['status'],'owner_descriptors':owners,'selected_actual_generated_candidate_outputs':{k:sorted(v) for k,v in candidate_generated.items()},'current_legacy_JNI_Mojo_descriptors':extra,'unresolved_or_indirect':sorted(n for n,r in owners.items() if not any(x['exact_source_is_direct_input'] for x in r)),'actual_stock_resource_action_graph_sha256':resource_graphs,'actual_partial_or_timed_out_queries':partial,'graph_probe_complete_within_budget':not partial,'pending_independent_review':True,'compile_attempted':False})
 return owners

def inputs(src,out,ninja,target):
 with tempfile.TemporaryFile() as f:
  subprocess.run([str(ninja),'-C',str(out),'-t','inputs',target],cwd=src,stdout=f,stderr=subprocess.DEVNULL,check=True,timeout=180);need(0<f.tell()<=256*1024**2,'actual static root input inventory bound');f.seek(0);raw=f.read()
 paths=set()
 for n in raw.decode('utf-8','strict').splitlines():
  if not n:continue
  p=(src/n[2:] if n.startswith('//') else out/n).resolve()
  if p.is_relative_to(src):paths.add(p.relative_to(src).as_posix())
 return {'sha256':digest(raw),'bytes':len(raw),'rows':len(raw.splitlines())},paths

def graph_roots(src,out,ninja,dex,m,report):
 report=Path(report);all_roots={};scopes={}
 for label,target in (('native','libchrome.so'),('dex',dex['compile_target']),('apk','apks/ChromePublic.apk')):
  all_roots[label],scopes[label]=inputs(src,out,ninja,target)
 write(report/'source-root-input-closure.json',{'actual_static_root_inputs':all_roots,'actual_changed_source_reach':{n:{k:n in v for k,v in scopes.items()} for n in sorted(m['files'])},'indirect_headers_or_GN_require_review':sorted(n for n in m['files'] if not any(n in v for v in scopes.values())),'actual_current_compile_attempted':False,'actual_current_R8_attempted':False,'signing_attempted':False})
 return scopes

def check_header_visibility(src,out,gn,env,m,report,deadline=None):
 """Actual stock targeted GN include check; no compiler. Capture exact bounded failure evidence."""
 report=Path(report);deadline=deadline or (time.monotonic()+180);labels=('//chrome/browser:raws_green_mode_public_headers','//chrome/browser/extensions:chrome_extensions_browser_client','//chrome/browser/history:impl','//chrome/browser:core','//chrome/browser/translate:impl','//components/history/core/browser:browser','//components/translate/content/browser:browser','//chrome/renderer:renderer','//content/browser:browser','//content/public/browser:browser_sources','//extensions/browser:browser_sources','//third_party/blink/renderer/core:core','//chrome/common:mojo_bindings');rows={}
 for index,label in enumerate(labels):
  budget=min(90,max(0,int(deadline-time.monotonic())//(len(labels)-index)));start=time.monotonic()
  if budget<2:rows[label]={'status':'not_run','reason':'bounded_total_check_deadline'};continue
  try:
   p=subprocess.run([str(gn),'check',str(out),label],cwd=src,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=budget);raw=p.stdout;status='pass' if p.returncode==0 else 'fail';exitcode=p.returncode
  except subprocess.TimeoutExpired as e:raw=e.stdout or b'';status='timeout';exitcode=None
  raw_size=len(raw);raw_hash=digest(raw);truncated=raw_size>4*1024**2;status='bounded_output_exceeded' if truncated else status;text=raw[:4*1024**2].decode('utf-8','replace');text=re.sub(r'\x1b\[[0-9;]*[A-Za-z]','',text);paths=sorted(set(re.findall(r'//[A-Za-z0-9_@./+-]+',text)));changed=sorted(n for n in m['files'] if '//'+n in paths or n in text);lines=[x[:240] for x in text.splitlines() if re.search(r'ERROR|Include not allowed|You have a dependency|not in any dependency|check failed|Checked|Found',x,re.I)][:30]
  rows[label]={'status':status,'exit':exitcode,'actual_elapsed_seconds':round(time.monotonic()-start,3),'actual_output_sha256':raw_hash,'actual_output_bytes':raw_size,'sanitized_output_truncated':truncated,'actual_mentioned_changed_sources':changed,'actual_diagnostic_source_paths':paths[:128],'sanitized_diagnostic_lines':lines,'baseline_equivalent_check':'not_independently_run; no claim this is preexisting'}
 receipt={'schema':'sandium-current-dormant-green-targeted-gn-check-v1','actual_checks':rows,'actual_all_current_targeted_checks_passed':all(x['status']=='pass' for x in rows.values()),'actual_baseline_equivalent_check_verified':False,'include_dependency_failures_not_admitted_as_preexisting':True,'native_compile_attempted':False,'signing_attempted':False};write(report/'targeted-header-visibility-gn-check.json',receipt);return receipt
