"""Held actual Java-output retention stage component; no CI, signing or output admission.
Integrate only in reviewed current same-workflow Java producer before old-digest or output-identity gate.
"""
from pathlib import Path,PurePosixPath
import hashlib,json,os,re,shutil,stat
MAX_FILE=512*1024**2
MAX_TOTAL=2*1024**3
ROOT_KEYS=('step_id','action','rule','gn_target','outputs','digest','cmdhash','is_remote','cached','inputs')
EXPECTED_OUTPUTS={'obj/chrome/android/chrome_public_apk/chrome_public_apk.r8dex.jar','apks/ChromePublic.apk.mapping','gen/chrome/android/chrome_public_apk__final_dex.keepradius.html','obj/chrome/android/chrome_public_apk.shrunk.proto.ap_','obj/chrome/android/chrome_public_apk.shrunk.proto.ap_.log','gen/chrome/android/chrome_public_apk__final_dex.tracerefs.json'}
OLD_DIGEST='98457e3614fdfa7d9a9f83830666b51a962253fdc9f9eae6ab1947a880756cad/353'
SOURCE='f7155829a03cdc366d46ded06e8f10e9e3d953fb9308835c533b5e9bfd51134a'
DEX_GRAPH='027793f19beb64706fb573ac94a2f8a6de1a2d7c88c838b4a062c980ae73ba39'
NATIVE_SUBSET='cb551756dadd1c7ad78d6f03a59425a1a924b9905e6ee16fe87b45c0c7ada98a'
def require(v,msg):
 if not v:raise ValueError(msg)
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def j(p):return json.loads(Path(p).read_bytes())
def write(p,v):
 p=Path(p);require(not p.exists() and not p.is_symlink(),'stale capture output');p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def safe(root,n):
 q=PurePosixPath(n);require(not q.is_absolute() and '..' not in q.parts and str(q)==n and '\\' not in n,'unsafe actual output path');root=Path(root).resolve();p=root/n;require(p.resolve().is_relative_to(root) and not p.is_symlink(),'non-contained actual output');return p

def root_witness(metrics,dex,old,required_native):
 expected={n.removeprefix('//out/SandiumM159Full/') for n in dex['outputs']}
 required_native=set(required_native)
 require(expected==EXPECTED_OUTPUTS==set(old['outputs']) and old['digest']==OLD_DIGEST and len(required_native)==39724 and not expected&set(required_native),'wrong exact current/old root or native exclusion roster')
 matches=[];counts={};seen=set();reuse=[]
 for p in metrics:
  p=Path(p);require(p.is_file() and not p.is_symlink() and re.fullmatch(r'metrics-slice-[1-9][0-9]*\.jsonl',p.name) and p.name not in counts,'invalid actual metric input')
  count=0
  with p.open() as f:
   for line in f:
    if not line.strip():continue
    r=json.loads(line);count+=1;outs=r.get('outputs')
    if not isinstance(outs,list):continue
    if not r.get('no_exec'):require(not set(outs)&required_native,'downstream native materialization')
    if not set(outs)&expected:continue
    if r.get('no_exec') is True:
     require(set(outs)==expected and len(outs)==len(expected) and not any(r.get(k) is True for k in ('err','scandeps_err','deps_log_err')) and all(r.get(k) in (None,old[k]) for k in ('action','rule','gn_target','cmdhash')),'invalid current R8 noexec reuse row');reuse.append(r.get('step_id'));continue
    require(not r.get('no_exec') and not any(r.get(k) is True for k in ('err','scandeps_err','deps_log_err')) and (r.get('is_remote') is True or r.get('cached') is True) and r.get('is_local') is not True and len(outs)==len(expected) and set(outs)==expected and all(r.get(k)==old[k] for k in ('action','rule','gn_target','cmdhash')) and re.fullmatch(r'[0-9a-f]{64}/[0-9]+',r.get('digest','')) and re.fullmatch(r'[0-9a-f-]{36}',r.get('step_id','')) and type(r.get('inputs')) is int and r['inputs']>0,'current R8 root actual witness invalid')
    require(r['step_id'] not in seen,'duplicate R8 root');seen.add(r['step_id']);matches.append({k:r.get(k) for k in ROOT_KEYS})
  require(count>0,'empty metric');counts[p.name]={'sha256':sha(p),'rows':count}
 require(len(matches)==1,'current R8 root actual materialization not unique')
 if reuse:counts['actual_r8_noexec_reuse_rows']={'count':len(reuse),'actual_materialization_count':1}
 return matches[0],counts

def capture(*,out,report,private,metrics,dex,old,required_native,identity):
 """Capture actual current root/outputs *before* old-digest or DEX-equality gate.
 Caller must already have authenticated checkout/source/graph/current native and successful R8 target.
 This output is unadmitted compiler evidence; private must persist before separate validation.
 """
 out=Path(out).resolve();report=Path(report);private=Path(private)
 require(not private.exists() and not private.is_symlink(),'stale private Java capture')
 require(set(identity)=={'checkout','pipeline','workflow','java_job_number','java_job_uuid','native_job_number','native_checkpoint_proof_sha256','prior_slice_checkpoint_sha256'} and (identity['prior_slice_checkpoint_sha256'] is None or re.fullmatch(r'[0-9a-f]{64}',identity['prior_slice_checkpoint_sha256'])) and re.fullmatch(r'[0-9a-f]{40}',identity['checkout']) and re.fullmatch(r'[0-9a-f-]{36}',identity['workflow']) and re.fullmatch(r'[0-9a-f-]{36}',identity['java_job_uuid']) and type(identity['java_job_number']) is int and type(identity['native_job_number']) is int and identity['java_job_number']!=identity['native_job_number'],'invalid exact same-workflow identity')
 require(sha(report/'actual-source-postimages.json')==SOURCE and sha(report/'dex-graph.json')==DEX_GRAPH and j(report/'dex-graph.json')==dex and sha(report/'native-checkpoint-proof.json')==identity['native_checkpoint_proof_sha256'],'actual source/graph/native proof mismatch')
 final_source=sha(report/'final-actual-source-postimages.json');about=j(report/'about-source-admission.json');require(about['pre_source_inventory_sha256']==SOURCE and about['final_source_inventory_sha256']==final_source and about['exact_about_art_inverse_verified'] is True,'actual final About source identity');before=j(report/'native-checkpoint-before-r8.json');native_subset=j(report/'checkpoint-receipt.json')['required_native_subset_payload_sha256'];require(before['actual_exact_native_checkpoint_files_verified']==39724 and before['all_native_checkpoint_required_files_byte_equal'] is True and before['native_checkpoint_required_files_sha256']==native_subset,'wrong admitted current native byte subset')
 root,metrics_proof=root_witness(metrics,dex,old,required_native)
 private.mkdir(parents=True);rows={};total=0
 for n in sorted(EXPECTED_OUTPUTS):
  f=safe(out,n);s=f.lstat();require(stat.S_ISREG(s.st_mode) and 0<=s.st_size<=MAX_FILE ,'missing/bounded actual R8 output '+n)
  total+=s.st_size;require(total<=MAX_TOTAL,'actual six output storage budget')
  target=private/'outputs'/n;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(f,target);h=sha(f);after=f.lstat()
  require((s.st_ino,s.st_size,s.st_mtime_ns,s.st_mode)==(after.st_ino,after.st_size,after.st_mtime_ns,after.st_mode) and target.stat().st_size==s.st_size and sha(target)==h,'actual capture copy drift '+n)
  rows[n]={'sha256':h,'bytes':s.st_size,'mode':stat.S_IMODE(s.st_mode)}
 proof={'schema':'sandium-current-r8-capture-v1',**identity,'actual_source_inventory_sha256':SOURCE,'actual_final_source_inventory_sha256':final_source,'about_source_admission_sha256':sha(report/'about-source-admission.json'),'actual_dex_graph_sha256':DEX_GRAPH,'native_required_subset_sha256':native_subset,'actual_native_materializations':0,'actual_current_r8_root':root,'prior_r8_root_digest':OLD_DIGEST,'prior_root_digest_equal':root['digest']==OLD_DIGEST,'actual_raw_metrics':metrics_proof,'actual_output_files':rows,'total_private_output_bytes':total,'output_equivalence_verified':False,'apk_produced':False,'signing_attempted':False,'private_capture_requires_persistence_before_validator':True}
 write(private/'capture-receipt.json',proof);write(report/'current-r8-capture-receipt.json',proof)
 return proof

def verify_capture(*,private,report,receipt_sha256,expected_identity):
 """Separate fresh validator readback of the six exact contents and provenance.
 This alone is not an output equivalence or package admission.
 """
 private=Path(private);report=Path(report);r=private/'capture-receipt.json';require(sha(r)==receipt_sha256==sha(report/'current-r8-capture-receipt.json'),'actual retained capture receipt drift')
 p=j(r);require(p['schema']=='sandium-current-r8-capture-v1' and all(p[k]==v for k,v in expected_identity.items()) and p['output_equivalence_verified'] is False and p['apk_produced'] is False and p['signing_attempted'] is False and set(p['actual_output_files'])==EXPECTED_OUTPUTS,'wrong actual capture provenance/scope')
 root=private/'outputs';actual={x.relative_to(root).as_posix() for x in root.rglob('*') if x.is_file() or x.is_symlink()};require(actual==EXPECTED_OUTPUTS,'retained actual six file roster')
 for n,v in p['actual_output_files'].items():
  x=safe(root,n);require(x.is_file() and x.stat().st_size==v['bytes'] and sha(x)==v['sha256'],'retained actual output changed '+n)
 return p
