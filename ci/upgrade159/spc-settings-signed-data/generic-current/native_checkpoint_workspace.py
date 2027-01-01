"""Exact bounded current native output checkpoint; no older local dependency state.
The workspace is private to this workflow; do not publish the output archive as an artifact.
"""
from pathlib import Path,PurePosixPath
import hashlib,json,os,stat,shutil,subprocess,tarfile,time,gzip,re,tempfile
GIB=1024**3
MAX_RAW=32*GIB
MAX_ARCHIVE=12*GIB
MAX_MANIFEST=128*1024**2
MAX_ENTRIES=600000
UPLOAD_RESERVE=4*60
BASE_PROOF={'native-checkpoint-proof.json','actual-source-postimages.json','combined-source-admission.json','combined-source-postimages.json','semantic-source-admission.json','semantic-source-postimages.json','fresh-output-proof.json','fresh-native-absent-before.json','full-fresh-output-completeness.json','full-fresh-materialization.json','abi-closure.json','native-object-postimages.json','combined-mandatory-object-delta.json','native-production-reachable.json','actual-native-owner-edges.json','direct-action-graph.json','dex-graph.json','generated-after.json','reviewed-local-action-owners.json','incremental-local-output-bytes.json','native-lane-root-actions.json','offline-native-reuse.json','offline-native-dryrun.log','remote-audits.json','source-mtime-proof.json','checkpoint-log-symlink-proof.json','same-source-native-reproduction.json'}
def need(ok,msg):
 if not ok:raise ValueError(msg)
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def js(p):return json.loads(Path(p).read_bytes())
def write(p,obj):
 p=Path(p);need(not p.exists() and not p.is_symlink(),'stale checkpoint output '+str(p));p.write_text(json.dumps(obj,sort_keys=True,indent=2)+'\n')
def safe_rel(n):
 need(isinstance(n,str) and n and not any(c in n for c in ('\x00','\n','\r','\\')),'unsafe checkpoint path')
 p=PurePosixPath(n)
 need(not p.is_absolute() and '..' not in p.parts and (n=='.' or str(p)==n),'unsafe checkpoint relative path '+n)
 return p
def contained_link(root,src,p,target):
 need(target and '\x00' not in target and '\n' not in target and '\r' not in target,'unsafe symlink target')
 q=Path(target)
 lexical=Path(os.path.abspath(str(q if q.is_absolute() else p.parent/q)))
 need(lexical.is_relative_to(src),'symlink target escapes exact authenticated source root '+str(p))
 # At producer and completed consumer verify actual resolved chain too.
 need((p.parent/q if not q.is_absolute() else q).resolve().is_relative_to(src),'resolved symlink escapes exact authenticated source root '+str(p))

# Siso -log_dir is a temporary diagnostic directory, not a build dependency.
# Validate the real target while it exists; unlink a confirmed root log alias only.
LOG_ALIASES={'siso.INFO','siso.WARNING','siso.ERROR','siso.FATAL'}
def ephemeral_log_cleanup(out,src,logs,ninja,roots,deadline):
 out=Path(out).resolve();src=Path(src).resolve();logs=Path(logs).resolve()
 need(out.is_relative_to(src) and logs.is_dir() and not logs.is_relative_to(src) and logs.name.startswith('sdm-shadow-native-offline-reuse-'),'wrong private Siso dry-run logdir')
 need(set(roots)=={'libchrome.so','obj/chrome/android/chrome_public_apk/chrome_public_apk.r8dex.jar','apks/ChromePublic.apk'},'exact graph root roster')
 # Enumerate ALL symlinks before any unlink; unknown external targets hard fail.
 links=[];aliases={}
 for cur,dirs,files in os.walk(out,topdown=True,followlinks=False):
  need(time.monotonic()<deadline,'HOLD: symlink check timed out')
  for n in dirs+files:
   p=Path(cur)/n
   if not p.is_symlink():continue
   rel=p.relative_to(out).as_posix();t=os.readlink(p);links.append(rel)
   q=Path(t);target=Path(os.path.abspath(str(q if q.is_absolute() else p.parent/q)))
   if target.is_relative_to(src) and target.resolve().is_relative_to(src):continue
   need(rel in LOG_ALIASES and target.parent==logs and target.resolve()==target and target.is_file() and not target.is_symlink(),'unknown external output symlink '+rel)
   severity=n.split('.')[1]
   need(re.fullmatch(r'siso\.[A-Za-z0-9_.-]+\.log\.'+severity+r'\.[0-9]{8}-[0-9]{6}\.[0-9]+',target.name),'unrecognized actual Siso logging basename '+rel)
   aliases[rel]={'target_basename':target.name,'link_target_sha256':hashlib.sha256(t.encode()).hexdigest(),'file_type':'ordinary_file_in_exact_private_dryrun_logdir','link_inode':p.lstat().st_ino,'target':t}
 # Check direct output roster and exact actual reachable root inputs; do not log graph contents.
 graph={}
 forbidden=set(aliases)|{v['target_basename'] for v in aliases.values()}
 for args in [['targets','all']]+[['inputs',r] for r in sorted(roots)]+[['deps']]:
  with tempfile.TemporaryFile() as f:
   subprocess.run([str(ninja),'-C',str(out),'-t',*args],cwd=src,stdout=f,stderr=subprocess.DEVNULL,check=True,timeout=max(1,min(180,int(deadline-time.monotonic()))))
   need(0<=f.tell()<=512*1024**2 and (f.tell()>0 or args==['deps']),'actual graph roster size')
   f.seek(0);dig=hashlib.sha256();count=0
   for b in f:
    dig.update(b);count+=1
    row=b.decode('utf-8',errors='strict')
    need(not any(n in row for n in forbidden),'ephemeral log is a recorded graph input/output/dependency')
   graph[' '.join(args)]={'sha256':dig.hexdigest(),'rows':count}
 for rel,v in aliases.items():
  p=out/rel
  need(p.is_symlink() and p.lstat().st_ino==v['link_inode'] and os.readlink(p)==v['target'],'dry-run log link changed before cleanup')
  p.unlink()
  del v['target'];del v['link_inode']
  need(not p.exists() and not p.is_symlink(),'dry-run log alias removal failed')
 return {'schema':'sandium-siso-transient-log-alias-proof-v1','all_symlinks_inspected_count':len(links),'removed_aliases':aliases,'graph_non_input_output_dependency_proofs':graph,'no_external_log_contents_copied':True,'no_build_dependency_state_removed':True}

def entry(root,src,p,deadline):
 need(time.monotonic()<deadline,'HOLD: checkpoint inventory exhausted reserved preparation time')
 n='.' if p==root else p.relative_to(root).as_posix();safe_rel(n);st=p.lstat();mode=stat.S_IMODE(st.st_mode)
 need(mode<=0o777,'unexpected special mode '+n);v={'mode':mode,'mtime_ns':st.st_mtime_ns}
 if stat.S_ISDIR(st.st_mode):v['type']='directory'
 elif stat.S_ISREG(st.st_mode):v.update(type='file',bytes=st.st_size,sha256=sha(p));after=p.lstat();need((after.st_ino,after.st_size,after.st_mtime_ns,after.st_mode)==(st.st_ino,st.st_size,st.st_mtime_ns,st.st_mode),'checkpoint changed during hash '+n)
 elif stat.S_ISLNK(st.st_mode):
  t=os.readlink(p);contained_link(root,src,p,t);v.update(type='symlink',target=t)
 else:raise ValueError('unsupported checkpoint node '+n)
 return n,v
def inventory(out,src,deadline):
 root=Path(out).resolve();src=Path(src).resolve();need(root.is_relative_to(src) and not Path(out).is_symlink() and root.is_dir(),'unsafe exact canonical output root')
 result=dict([entry(root,src,root,deadline)]);total=0
 for cur,dirs,files in os.walk(root,topdown=True,followlinks=False):
  p=Path(cur);dirs.sort();files.sort()
  for name in dirs[:]:
   q=p/name;n,v=entry(root,src,q,deadline);need(n not in result,'checkpoint duplicate path');result[n]=v
   if v['type']=='symlink':dirs.remove(name)
  for name in files:
   q=p/name;n,v=entry(root,src,q,deadline);need(n not in result,'checkpoint duplicate path');result[n]=v
   if v['type']=='file':total+=v['bytes']
  need(len(result)<=MAX_ENTRIES and total<=MAX_RAW,'HOLD: canonical output tree exceeds bounded checkpoint size')
 return {'schema':'sandium-current-native-output-tree-v1','source_root':str(src),'canonical_out':str(root),'entry_count':len(result),'regular_bytes':total,'entries':result}
def payload_manifest_ok(man,root,src):
 need(man['schema']=='sandium-current-native-output-tree-v1' and man['source_root']==str(src) and man['canonical_out']==str(root) and 1<=man['entry_count']==len(man['entries'])<=MAX_ENTRIES,'checkpoint output manifest identity/count')
 rows=man['entries'];need(rows.get('.',{}).get('type')=='directory','checkpoint missing root')
 total=0
 for n,v in rows.items():
  q=safe_rel(n);need(type(v['mode']) is int and 0<=v['mode']<=0o777 and type(v['mtime_ns']) is int and v['mtime_ns']>=0,'checkpoint metadata '+n)
  if n!='.':
   parent=str(q.parent);need(parent in rows and rows[parent]['type']=='directory','checkpoint path parent not actual directory '+n)
  if v['type']=='file':
   need(type(v['bytes']) is int and v['bytes']>=0 and isinstance(v['sha256'],str) and len(v['sha256'])==64 and all(c in '0123456789abcdef' for c in v['sha256']),'checkpoint file metadata '+n);total+=v['bytes']
  elif v['type']=='symlink':
   t=Path(v['target']);lexical=Path(os.path.abspath(str(t if t.is_absolute() else (root/n).parent/t)));need(lexical.is_relative_to(src),'checkpoint symlink target escapes source '+n)
  else:need(v['type']=='directory','unknown checkpoint type '+n)
 need(total==man['regular_bytes']<=MAX_RAW,'checkpoint uncompressed bytes bound')
def proof_roster(report):
 report=Path(report);metrics={p.name for p in report.glob('metrics-slice-*.jsonl') if p.is_file() and not p.is_symlink()}
 need(metrics and metrics<= {'metrics-slice-1.jsonl','metrics-slice-2.jsonl','metrics-slice-3.jsonl'},'actual native metrics missing/wrong')
 return BASE_PROOF|metrics
def free_worker_restore_shards_if_needed(root):
 """Only remove disposable local restore-shard copy, never remote cache or sealed sources."""
 root=Path(root).resolve();before=shutil.disk_usage(root).free;discarded=False
 p=root/'.m159-full-workspace.shards'
 if before<MAX_ARCHIVE+2*GIB:
  need(p.parent==root and p.is_dir() and not p.is_symlink(),'HOLD: insufficient archive space and no exact local temporary restore shards')
  shutil.rmtree(p);discarded=True
 after=shutil.disk_usage(root).free
 need(after>=MAX_ARCHIVE+2*GIB,'HOLD: insufficient disk for bounded workspace archive')
 return {'free_before':before,'free_after':after,'only_local_temporary_restore_shards_discarded':discarded,'remote_cache_modified':False}
def create(out,src,report,workspace,root,deadline,identity,required):
 out=Path(out);src=Path(src);report=Path(report);workspace=Path(workspace)
 need(not workspace.exists() and not workspace.is_symlink(),'stale native checkpoint workspace')
 workspace.mkdir();proof=workspace/'proof';proof.mkdir()
 prep_deadline=deadline-UPLOAD_RESERVE;need(time.monotonic()<prep_deadline,'HOLD: no checkpoint upload reserve')
 disk=free_worker_restore_shards_if_needed(root);t=time.monotonic()
 man=inventory(out,src,prep_deadline);mf=workspace/'output-tree-manifest.json';write(mf,man);need(mf.stat().st_size<=MAX_MANIFEST,'HOLD: output-tree manifest exceeds bound')
 need(len(required)==len(set(required)) and set(required)<=set(man['entries']) and all(man['entries'][n]['type']=='file' for n in required),'exact required native checkpoint file roster')
 subset={n:man['entries'][n] for n in sorted(required)};subset_raw=(json.dumps(subset,sort_keys=True,indent=2)+'\n').encode();subset_payload=hashlib.sha256(json.dumps({n:v['sha256'] for n,v in subset.items()},sort_keys=True,separators=(',',':')).encode()).hexdigest()
 (report/'checkpoint-native-subset.json.gz').write_bytes(gzip.compress(subset_raw,mtime=0))
 inventory_seconds=time.monotonic()-t;print('NATIVE_CHECKPOINT_INVENTORY bytes='+str(man['regular_bytes'])+' entries='+str(man['entry_count'])+' elapsed='+str(round(inventory_seconds,2)),flush=True)
 names=proof_roster(report);proof_hashes={}
 for n in sorted(names):
  p=report/n;need(p.is_file() and not p.is_symlink(),'actual native proof artifact absent '+n);q=proof/n;shutil.copyfile(p,q);proof_hashes[n]={'sha256':sha(q),'bytes':q.stat().st_size};need(proof_hashes[n]['sha256']==sha(p),'actual proof copy changed '+n)
 t=time.monotonic();tmp=workspace/'native-out.tar.zst.part';arc=workspace/'native-out.tar.zst';log=report/'checkpoint-archive.log'
 with log.open('xb') as lf:
  tar=subprocess.Popen(['tar','--format=pax','--hard-dereference','-C',str(out),'-cf','-','.'],stdout=subprocess.PIPE,stderr=lf)
  z=subprocess.Popen(['zstd','-q','-1','-T4','-o',str(tmp)],stdin=tar.stdout,stdout=lf,stderr=lf);tar.stdout.close()
  try:
   while z.poll() is None or tar.poll() is None:
    need(time.monotonic()<prep_deadline,'HOLD: checkpoint compression exhausted actual upload reserve')
    need(not tmp.exists() or tmp.stat().st_size<=MAX_ARCHIVE,'HOLD: checkpoint compressed archive exceeds 12GiB cap')
    time.sleep(1)
   need(tar.returncode==0 and z.returncode==0 and tmp.is_file() and 0<tmp.stat().st_size<=MAX_ARCHIVE,'HOLD: canonical output archive failed')
  except Exception:
   for proc in (z,tar):
    if proc.poll() is None:proc.kill()
   for proc in (z,tar):proc.wait()
   if tmp.exists():tmp.unlink()
   raise
 tmp.rename(arc);compression_seconds=time.monotonic()-t;integrity_start=time.monotonic()
 receipt={'schema':'sandium-current-native-workspace-checkpoint-v1',**identity,'output_tree_manifest_sha256':sha(mf),'archive_sha256':sha(arc),'archive_bytes':arc.stat().st_size,'archive_uncompressed_regular_bytes':man['regular_bytes'],'entry_count':man['entry_count'],'inventory_seconds':round(inventory_seconds,3),'compression_seconds':round(compression_seconds,3),'actual_upload_reserve_seconds':int(deadline-time.monotonic()),'required_upload_reserve_seconds':UPLOAD_RESERVE,'proof_files':proof_hashes,'native_checkpoint_proof_sha256':proof_hashes['native-checkpoint-proof.json']['sha256'],'required_native_subset_count':len(required),'required_native_subset_sha256':hashlib.sha256(subset_raw).hexdigest(),'required_native_subset_payload_sha256':subset_payload,'required_native_subset_gzip_sha256':sha(report/'checkpoint-native-subset.json.gz'),'all_current_canonical_out_entries_included':True,'no_original_restore_out_or_source_included':True,'disk':disk}
 receipt['archive_integrity_seconds']=round(time.monotonic()-integrity_start,3)
 need(receipt['actual_upload_reserve_seconds']>=UPLOAD_RESERVE,'HOLD: actual archive integrity verification exhausted upload reserve')
 p=workspace/'checkpoint-receipt.json';write(p,receipt);shutil.copyfile(p,report/'checkpoint-receipt.json')
 print('NATIVE_CHECKPOINT_READY bytes='+str(receipt['archive_bytes'])+' reserve_seconds='+str(receipt['actual_upload_reserve_seconds']),flush=True)
 return receipt
def check_workspace(workspace,out,src,identity):
 workspace=Path(workspace);root=Path(out).absolute();src=Path(src).resolve()
 need(workspace.is_dir() and not workspace.is_symlink() and set(p.name for p in workspace.iterdir())=={'proof','output-tree-manifest.json','native-out.tar.zst','checkpoint-receipt.json'},'workspace checkpoint exact tree missing/stale')
 rec=js(workspace/'checkpoint-receipt.json');need(rec['schema']=='sandium-current-native-workspace-checkpoint-v1' and all(rec[k]==v for k,v in identity.items()) and rec['all_current_canonical_out_entries_included'] is True and rec['no_original_restore_out_or_source_included'] is True and rec['actual_upload_reserve_seconds']>=UPLOAD_RESERVE and rec['required_upload_reserve_seconds']==UPLOAD_RESERVE,'wrong actual same-workflow native checkpoint provenance')
 arc=workspace/'native-out.tar.zst';mf=workspace/'output-tree-manifest.json';need(all(p.is_file() and not p.is_symlink() for p in (arc,mf,workspace/'checkpoint-receipt.json')) and 0<arc.stat().st_size==rec['archive_bytes']<=MAX_ARCHIVE and mf.stat().st_size<=MAX_MANIFEST and sha(arc)==rec['archive_sha256'] and sha(mf)==rec['output_tree_manifest_sha256'],'workspace native archive/hash/size drift')
 man=js(mf);payload_manifest_ok(man,root,src);need(rec['entry_count']==man['entry_count'] and rec['archive_uncompressed_regular_bytes']==man['regular_bytes'],'checkpoint manifest/receipt drift')
 proof=workspace/'proof';need(proof.is_dir() and not proof.is_symlink() and set(p.name for p in proof.iterdir())==set(rec['proof_files'])==proof_roster(proof),'workspace exact actual native proof roster')
 for n,v in rec['proof_files'].items():
  p=proof/n;need(p.is_file() and not p.is_symlink() and p.stat().st_size==v['bytes'] and sha(p)==v['sha256'],'workspace proof artifact drift '+n)
 need(rec['native_checkpoint_proof_sha256']==rec['proof_files']['native-checkpoint-proof.json']['sha256'],'native checkpoint proof receipt mismatch')
 log=js(proof/'checkpoint-log-symlink-proof.json')
 need(log['schema']=='sandium-siso-transient-log-alias-proof-v1' and log['no_external_log_contents_copied'] is True and log['no_build_dependency_state_removed'] is True and set(log['removed_aliases'])<=LOG_ALIASES and log['all_symlinks_inspected_count']>=len(log['removed_aliases']) and set(log['graph_non_input_output_dependency_proofs'])=={'targets all','deps','inputs libchrome.so','inputs obj/chrome/android/chrome_public_apk/chrome_public_apk.r8dex.jar','inputs apks/ChromePublic.apk'},'actual diagnostic-only log alias proof scope')
 native=js(proof/'native-checkpoint-proof.json');same=js(proof/'same-source-native-reproduction.json')
 need(same['prior_2162_proof_sha256']=='a5309324b7ae015d4a6b5beef68844e1f712d9b40c61a95855e5c55a95de38fe' and same['current_native_link_sha256']==native['native_link_sha256']=='030f71518c8b0e6388221313e74f2333f775543801afa6091ee54e67f8f1b33e' and same['current_unstripped_sha256']==native['unstripped_sha256']=='608ad32965f288271afaa4183e37641b589fd310edcdf0d5a453858c0e8dd998' and same['native_bytes_and_all_mandatory_objects_equal'] is True and same['prior_transport_not_admitted'] is True,'actual same-source native reproduction proof')

 return rec,man
def parent_dirs(root,rows,n):
 q=PurePosixPath(n)
 for i in range(1,len(q.parts)):
  k='/'.join(q.parts[:i]);p=root/k;need(rows.get(k,{}).get('type')=='directory','archive path parent not exact directory '+k)
  if not p.exists():p.mkdir()
  need(p.is_dir() and not p.is_symlink(),'archive path symlink parent '+k)
def normalize_tar(n):
 while n.startswith('./'):n=n[2:]
 return '.' if not n else str(safe_rel(n.rstrip('/')))
def restore(workspace,out,src,root,identity,deadline):
 started=time.monotonic();workspace=Path(workspace);out=Path(out).absolute();src=Path(src).resolve();rec,man=check_workspace(workspace,out,src,identity);verified=time.monotonic()
 need(verified<deadline,'HOLD: workspace integrity readback exhausted downstream restore deadline')
 need(not out.exists() and not out.is_symlink(),'restore destination must be freshly absent, never merge')
 # At this point source replay and original baseline sealing have already occurred.
 free=shutil.disk_usage(out.parent).free;free_before=free;discarded=False
 if free<man['regular_bytes']+2*GIB:
  p=Path(root).resolve()/'.m159-full-workspace.shards';need(p.is_dir() and not p.is_symlink(),'HOLD: insufficient fresh workspace restore disk')
  shutil.rmtree(p);discarded=True;free=shutil.disk_usage(out.parent).free
 need(free>=man['regular_bytes']+2*GIB,'HOLD: insufficient workspace restore disk')
 unpack_start=time.monotonic();out.mkdir(mode=0o700);rows=man['entries'];seen=set();deferred=[]
 z=subprocess.Popen(['zstd','-q','-d','-c',str(workspace/'native-out.tar.zst')],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
 try:
  with tarfile.open(fileobj=z.stdout,mode='r|') as tar:
   for m in tar:
    need(time.monotonic()<deadline,'HOLD: downstream checkpoint unpack exhausted actual time reserve')
    n=normalize_tar(m.name);need(n in rows and n not in seen,'unexpected/duplicate archive entry '+n);seen.add(n);v=rows[n];p=out if n=='.' else out/n
    need(m.mode&0o777==v['mode'] and not m.mode&~0o777,'archive mode differs '+n)
    if n!='.':parent_dirs(out,rows,n)
    if m.isdir():
     need(v['type']=='directory','archive directory type drift '+n)
     if not p.exists():p.mkdir()
     need(p.is_dir() and not p.is_symlink(),'archive directory collision '+n)
    elif m.isreg():
     need(v['type']=='file' and m.size==v['bytes'] and not p.exists() and not p.is_symlink(),'archive file type/size collision '+n);h=hashlib.sha256();count=0
     with tar.extractfile(m) as r,p.open('xb') as f:
      while block:=r.read(1024*1024):
       need(time.monotonic()<deadline,'HOLD: downstream checkpoint file unpack exhausted time reserve');count+=len(block);need(count<=v['bytes'],'archive entry exceeds manifest '+n);h.update(block);f.write(block)
     need(count==v['bytes'] and h.hexdigest()==v['sha256'],'archive exact file bytes differ '+n);p.chmod(v['mode']);os.utime(p,ns=(v['mtime_ns'],v['mtime_ns']))
    elif m.issym():
     need(v['type']=='symlink' and m.linkname==v['target'] and not p.exists() and not p.is_symlink(),'archive symlink type/target collision '+n);deferred.append((p,v))
    else:raise ValueError('unsupported archive node '+n)
  z.stdout.close();need(z.wait()==0 and seen==set(rows),'archive decompression or complete exact roster failed')
 except Exception:
  if z.poll() is None:z.kill()
  z.wait();raise
 for p,v in deferred:
  t=Path(v['target']);lexical=Path(os.path.abspath(str(t if t.is_absolute() else p.parent/t)));need(lexical.is_relative_to(src),'archive symlink escapes source')
  p.symlink_to(v['target']);os.utime(p,ns=(v['mtime_ns'],v['mtime_ns']),follow_symlinks=False)
 for p,v in deferred:contained_link(out,src,p,v['target'])
 for n,v in sorted(rows.items(),key=lambda x:len(PurePosixPath(x[0]).parts),reverse=True):
  if v['type']=='directory':
   p=out if n=='.' else out/n;p.chmod(v['mode']);os.utime(p,ns=(v['mtime_ns'],v['mtime_ns']))
 metrics={'archive_integrity_and_proof_readback_seconds':round(verified-started,3),'unpack_and_file_hash_verification_seconds':round(time.monotonic()-unpack_start,3),'total_restore_seconds':round(time.monotonic()-started,3),'disk_free_before':free_before,'disk_free_before_unpack':free,'disk_free_after_unpack':shutil.disk_usage(out.parent).free,'only_local_temporary_restore_shards_discarded':discarded,'remote_cache_modified':False}
 need(time.monotonic()<deadline,'HOLD: downstream checkpoint restoration exhausted actual time reserve')
 return rec,man,metrics
def verify_native_subset(out,man,required):
 out=Path(out);rows=man['entries'];need(len(required)==len(set(required)) and set(required)<=set(rows),'native checkpoint subset roster')
 for n in required:
  v=rows[n];p=out/n;need(v['type']=='file' and p.is_file() and not p.is_symlink() and p.stat().st_size==v['bytes'] and stat.S_IMODE(p.stat().st_mode)==v['mode'] and sha(p)==v['sha256'],'actual native checkpoint output byte/mode changed '+n)
 return {'actual_exact_native_checkpoint_files_verified':len(required),'native_checkpoint_required_files_sha256':hashlib.sha256(json.dumps({n:rows[n]['sha256'] for n in sorted(required)},sort_keys=True,separators=(',',':')).encode()).hexdigest(),'all_native_checkpoint_required_files_byte_equal':True}


# Restore only metadata for exact authenticated replayed source files and the
# three deterministic Siso config files recreated by the pinned adapter.
SOURCE_CONFIG_EXTRAS={'build/config/siso/.sisorc','build/config/siso/.sisoenv','build/config/siso/backend_config/backend.star'}
def source_mtime_capture(src,rows):
 src=Path(src).resolve();need(len(rows)==2572 and len({n for n,h,m in rows})==2572,'exact admitted source roster')
 expected={n:(h,m) for n,h,m in rows if h is not None};absent=[n for n,h,m in rows if h is None]
 need(absent==['chrome/android/java/src/org/chromium/chrome/browser/undo_tab_close_snackbar/UndoBarController.java'],'wrong admitted absent source roster')
 result={}
 for n in sorted(set(expected)|SOURCE_CONFIG_EXTRAS):
  safe_rel(n);p=src/n;need(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(src),'unsafe authenticated source metadata path '+n)
  st=p.stat();v={'sha256':sha(p),'mode':stat.S_IMODE(st.st_mode),'mtime_ns':st.st_mtime_ns}
  if n in expected:need((v['sha256'],v['mode'])==expected[n],'source metadata actual admitted bytes/mode mismatch '+n)
  need(v['mtime_ns']>=0 and v['mode']<=0o777,'invalid source metadata '+n);result[n]=v
 for n in absent:need(not (src/n).exists() and not (src/n).is_symlink(),'admitted absent source exists')
 return {'schema':'sandium-native-checkpoint-exact-source-mtimes-v1','source_roster_count':2572,'absent':absent,'deterministic_siso_config_paths':sorted(SOURCE_CONFIG_EXTRAS),'files':result,'file_contents_not_exported':True,'no_external_credential_file_included':True}
def source_mtime_restore(src,rows,producer):
 src=Path(src).resolve();need(producer['schema']=='sandium-native-checkpoint-exact-source-mtimes-v1' and producer['source_roster_count']==2572 and producer['file_contents_not_exported'] is True and producer['no_external_credential_file_included'] is True,'actual source mtime proof scope')
 current=source_mtime_capture(src,rows)
 need(current['absent']==producer['absent'] and current['deterministic_siso_config_paths']==producer['deterministic_siso_config_paths'] and set(current['files'])==set(producer['files']),'exact source metadata roster drift')
 changed=0
 # All paths and all bytes/modes validated before changing any mtime.
 for n,v in current['files'].items():
  old=producer['files'][n];need((v['sha256'],v['mode'])==(old['sha256'],old['mode']) and type(old['mtime_ns']) is int and old['mtime_ns']>=0,'authenticated source metadata byte mismatch '+n)
 for n,v in current['files'].items():
  p=src/n;old=producer['files'][n]
  if v['mtime_ns']!=old['mtime_ns']:
   st=p.stat();os.utime(p,ns=(st.st_atime_ns,old['mtime_ns']));changed+=1
  need(p.stat().st_mtime_ns==old['mtime_ns'] and stat.S_IMODE(p.stat().st_mode)==old['mode'],'source mtime restore failed '+n)
 # Content identity verified before and after metadata only; no source content or mode is written.
 need(source_mtime_capture(src,rows)==producer,'exact source metadata replay drift')
 return {'source_paths_verified':len(current['files']),'source_mtimes_restored':changed,'source_bytes_and_modes_unchanged':True,'only_admitted_source_and_exact_three_deterministic_siso_config_paths':True}
