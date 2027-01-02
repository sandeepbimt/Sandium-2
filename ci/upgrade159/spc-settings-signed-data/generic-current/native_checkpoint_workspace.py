"""Exact bounded current native output checkpoint; no older local dependency state.
The workspace is private to this workflow; do not publish the output archive as an artifact.
"""
from pathlib import Path,PurePosixPath
import hashlib,json,os,stat,shutil,subprocess,tarfile,time,gzip,runpy,sys,tempfile,re
GIB=1024**3
MAX_RAW=32*GIB
MAX_ARCHIVE=12*GIB
MAX_MANIFEST=128*1024**2
MAX_ENTRIES=600000
UPLOAD_RESERVE=4*60
BASE_PROOF={'native-checkpoint-proof.json','actual-source-postimages.json','combined-source-admission.json','combined-source-postimages.json','semantic-source-admission.json','semantic-source-postimages.json','fresh-output-proof.json','fresh-native-absent-before.json','full-fresh-output-completeness.json','full-fresh-materialization.json','abi-closure.json','native-object-postimages.json','combined-mandatory-object-delta.json','native-production-reachable.json','actual-native-owner-edges.json','direct-action-graph.json','dex-graph.json','generated-after.json','reviewed-local-action-owners.json','incremental-local-output-bytes.json','native-lane-root-actions.json','offline-native-reuse.json','offline-native-dryrun.log','remote-audits.json','source-mtime-proof.json','standard-transport-log-admission.json','checkpoint-literal-path-preflight.json'}
def need(ok,msg):
 if not ok:raise ValueError(msg)
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def js(p):return json.loads(Path(p).read_bytes())
def write(p,obj):
 p=Path(p);need(not p.exists() and not p.is_symlink(),'stale checkpoint output '+str(p));p.write_text(json.dumps(obj,sort_keys=True,indent=2)+'\n')
# Only ordinary regular single-link files may use literal POSIX separator-like
# filename bytes. All parents/link metadata/required graph names stay strict.
# PAX + stock Linux Path/data_filter retain these names as data, not commands.
SPECIAL_NAME_CHARS=('\n','\r','\\')
# Exact observed Chromium d5259508... WebP optional cache names: producer
# stringifies cwebp version bytes, preserving the literal backslash-n/colon.
# No other colon-containing or increased-count literal filename is admitted.
GENERAL_LITERAL_MAX=128
WEBP_LITERAL_MAX=16384
WEBP_LITERAL_FILE_MAX=32*1024**2
WEBP_LITERAL_TOTAL_MAX=1024**3
WEBP_PREPARE_SHA='203fa7dbaad40b1506372fd3872bd6cebbe63987b03c2cc09225c4c01ecee656'
WEBP_RULES_SHA='99d1d50f994ebfab3b863971956a5a83122d7cafaa937b4e6493d6fa8598645f'
WEBP_RAW_NAME=re.compile(r"obj/android-webp-cache/[0-9a-f]{40}-b'1\.6\.0\\nlibsharpyuv: 0\.4\.2'--m6-q100-lossless")
def known_webp_name(n):return isinstance(n,str) and WEBP_RAW_NAME.fullmatch(n) is not None
def webp_producer_proof(root):
 src=Path(root).resolve().parent.parent;prepare=src/'build/android/gyp/prepare_resources.py';rules=src/'build/config/android/internal_rules.gni'
 for p,h in ((prepare,WEBP_PREPARE_SHA),(rules,WEBP_RULES_SHA)):
  need(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(src) and sha(p)==h,'actual exact Chromium WebP cache producer source differs')
 need(b"'{}-{}-{}'.format(sha1_hash, cwebp_version, ''.join(quality_args))" in prepare.read_bytes() and b"quality_args = ['-m', '6', '-q', '100', '-lossless']" in prepare.read_bytes() and b'--webp-cache-dir=obj/android-webp-cache' in rules.read_bytes(),'actual exact WebP cache producer grammar/GN path not observed')
 return {'prepare_resources_sha256':WEBP_PREPARE_SHA,'internal_rules_actual_modified_sha256':WEBP_RULES_SHA,'exact_cache_path':'obj/android-webp-cache','exact_generated_name_grammar_verified':True,'only_literal_cache_bytes_retained':True}
def webp_metadata_ok(n,mode,size):return not known_webp_name(n) or mode==0o600 and 0<size<=WEBP_LITERAL_FILE_MAX

def special_name(n):return any(c in n for c in SPECIAL_NAME_CHARS)
def literal_aliases(n):
 p=PurePosixPath(n);leaf=p.name
 # Reject portable traversal, absolute-drive spelling, hidden separator or
 # ambiguity with another actual output path; never normalize for extraction.
 out=set()
 for slash in (True,False):
  alt=leaf.replace('\\','/' if slash else '').replace('\n','/' if slash else '').replace('\r','/' if slash else '')
  if not alt or any(x in ('','.','..') for x in alt.split('/')) or (':' in alt and not known_webp_name(n)):return None
  out.add(str(p.parent/alt))
 return out-{n}
def literal_name_ok(n):
 if not (os.name=='posix' and sys.platform.startswith('linux') and os.sep=='/' and os.altsep is None) or '\x00' in n:return False
 p=PurePosixPath(n)
 if p.is_absolute() or '..' in p.parts or str(p)!=n or len(p.parts)<2 or special_name(str(p.parent)) or not special_name(p.name):return False
 try:raw=os.fsencode(n);n.encode('utf-8','strict')
 except UnicodeError:return False
 if not (0<len(raw)<=4096 and os.fsdecode(raw)==n and all(ord(c)>=32 or c in ('\n','\r') for c in n) and '\x7f' not in n):return False
 return literal_aliases(n) is not None

def literal_alias_check(names,literals):
 names=set(names);seen={}
 for n in literals:
  aliases=literal_aliases(n)
  need(aliases is not None,'unsupported portable literal path spelling')
  for q in aliases:
   need(q not in names and q not in seen,'ambiguous literal checkpoint path alias')
   seen[q]=n

def checkpoint_literal_path_preflight(out,required,report):
 root=Path(out).resolve();report=Path(report);required=set(required);names=set();observed=[];literals=[];bad=[];general=0;webp=0;webp_bytes=0;scan_complete=True
 need(root.is_dir() and not Path(out).is_symlink() and all(not special_name(n) for n in required),'special filename in exact native graph or unsafe output root')
 for cur,dirs,files in os.walk(root,topdown=True,followlinks=False):
  p=Path(cur);dirs.sort();files.sort()
  for name in dirs+files:
   q=p/name;n=q.relative_to(root).as_posix();names.add(n)
   if len(names)>MAX_ENTRIES:scan_complete=False;break
   if not special_name(n):continue
   st=q.lstat();is_file=stat.S_ISREG(st.st_mode);mode=stat.S_IMODE(st.st_mode);kind='file' if is_file else ('directory' if stat.S_ISDIR(st.st_mode) else ('symlink' if stat.S_ISLNK(st.st_mode) else 'other'));known=known_webp_name(n)
   if known:webp+=1;webp_bytes+=st.st_size
   else:general+=1
   okay=is_file and st.st_nlink==1 and mode<=0o777 and '\x00' not in n and literal_name_ok(n) and n not in required and webp_metadata_ok(n,mode,st.st_size)
   observed.append({'escaped_relative_path':ascii(n),'raw_path_sha256':hashlib.sha256(os.fsencode(n)).hexdigest(),'escaped_parent':ascii(str(PurePosixPath(n).parent)),'path_class':['backslash']*('\\' in n)+['newline']*('\n' in n)+['carriage_return']*('\r' in n),'type':kind,'nlink':st.st_nlink,'mode':mode,'bytes':st.st_size,'independently_required_native_output':n in required,'literal_posix_regular_admitted':okay,'exact_observed_webp_cache_name':known})
   if okay:literals.append(n)
   else:bad.append(n)
   if general>GENERAL_LITERAL_MAX or webp>WEBP_LITERAL_MAX or webp_bytes>WEBP_LITERAL_TOTAL_MAX:scan_complete=False;break
  if not scan_complete:break
 alias_ok=scan_complete
 try:literal_alias_check(names,literals)
 except ValueError:alias_ok=False
 producer=None;producer_error=None
 if webp:
  try:producer=webp_producer_proof(root)
  except (ValueError,OSError) as e:producer_error=type(e).__name__
 record={'schema':'sandium-checkpoint-literal-posix-path-preflight-v2','actual_observed_special_name_count':len(observed),'actual_observed_special_names':observed,'actual_full_filename_scan_completed':scan_complete,'actual_general_literal_name_count':general,'actual_exact_webp_cache_literal_name_count':webp,'actual_exact_webp_cache_literal_bytes':webp_bytes,'actual_webp_producer_proof':producer,'actual_webp_producer_error':producer_error,'all_actual_special_names_single_link_regular_leaf_files':not bad and scan_complete,'canonical_raw_path_alias_check_verified':alias_ok,'exact_required_native_names_unchanged':True,'raw_names_never_used_in_graph_or_shell':True,'no_path_removed_or_renamed':True,'checkpoint_literal_path_admitted':not bad and alias_ok and scan_complete and producer_error is None}
 write(report/'checkpoint-literal-path-preflight.json',record)
 print('CHECKPOINT_LITERAL_POSIX_PATH_PREFLIGHT count='+str(len(observed))+' exact_webp='+str(webp)+' general='+str(general)+' admitted='+str(record['checkpoint_literal_path_admitted']),flush=True)
 need(record['checkpoint_literal_path_admitted'],'HOLD: unsupported actual literal checkpoint filename; scoped escaped receipt retained')
 return record
def literal_receipt_check(man,record,required):
 need(record['schema']=='sandium-checkpoint-literal-posix-path-preflight-v2' and record['checkpoint_literal_path_admitted'] is True and record['actual_full_filename_scan_completed'] is True and record['all_actual_special_names_single_link_regular_leaf_files'] is True and record['canonical_raw_path_alias_check_verified'] is True and record['no_path_removed_or_renamed'] is True,'missing admitted literal path preflight')
 rows={hashlib.sha256(os.fsencode(n)).hexdigest():(n,v) for n,v in man['entries'].items() if special_name(n)};seen={x['raw_path_sha256']:x for x in record['actual_observed_special_names']};webp={h for h,(n,v) in rows.items() if known_webp_name(n)};general=len(rows)-len(webp);webp_bytes=sum(rows[h][1]['bytes'] for h in webp)
 need(len(seen)==len(record['actual_observed_special_names'])==record['actual_observed_special_name_count']==len(rows) and set(seen)==set(rows) and general==record['actual_general_literal_name_count']<=GENERAL_LITERAL_MAX and len(webp)==record['actual_exact_webp_cache_literal_name_count']<=WEBP_LITERAL_MAX and webp_bytes==record['actual_exact_webp_cache_literal_bytes']<=WEBP_LITERAL_TOTAL_MAX,'actual literal filename inventory/preflight differs')
 expected_producer={'prepare_resources_sha256':WEBP_PREPARE_SHA,'internal_rules_actual_modified_sha256':WEBP_RULES_SHA,'exact_cache_path':'obj/android-webp-cache','exact_generated_name_grammar_verified':True,'only_literal_cache_bytes_retained':True} if webp else None
 need(record['actual_webp_producer_proof']==expected_producer and record['actual_webp_producer_error'] is None,'actual WebP producer proof missing or changed')
 for h,(n,v) in rows.items():
  x=seen[h];need(v['type']=='file' and n not in required and x['escaped_relative_path']==ascii(n) and x['escaped_parent']==ascii(str(PurePosixPath(n).parent)) and x['literal_posix_regular_admitted'] is True and x['exact_observed_webp_cache_name']==(h in webp) and x['nlink']==1 and x['bytes']==v['bytes'] and x['mode']==v['mode'] and webp_metadata_ok(n,v['mode'],v['bytes']),'actual literal filename preflight metadata changed')
 literal_alias_check(man['entries'],[n for n,v in rows.values()]);return True
def safe_rel(n,literal_regular=False):
 need(isinstance(n,str) and n and '\x00' not in n,'unsafe checkpoint path')
 need(not special_name(n) or (literal_regular and literal_name_ok(n)),'unsafe checkpoint literal path')
 p=PurePosixPath(n)
 need(not p.is_absolute() and '..' not in p.parts and (n=='.' or str(p)==n),'unsafe checkpoint relative path '+ascii(n))
 return p
def contained_link(root,src,p,target):
 need(target and '\x00' not in target and not special_name(target),'unsafe symlink target')
 q=Path(target)
 lexical=Path(os.path.abspath(str(q if q.is_absolute() else p.parent/q)))
 need(lexical.is_relative_to(src),'symlink target escapes exact authenticated source root '+str(p))
 # At producer and completed consumer verify actual resolved chain too.
 need((p.parent/q if not q.is_absolute() else q).resolve().is_relative_to(src),'resolved symlink escapes exact authenticated source root '+str(p))
def entry(root,src,p,deadline,hash_content=True):
 need(time.monotonic()<deadline,'HOLD: checkpoint inventory exhausted reserved preparation time')
 n='.' if p==root else p.relative_to(root).as_posix();st=p.lstat();safe_rel(n,literal_regular=stat.S_ISREG(st.st_mode) and st.st_nlink==1);mode=stat.S_IMODE(st.st_mode)
 need(mode<=0o777,'unexpected special mode '+ascii(n));v={'mode':mode,'mtime_ns':st.st_mtime_ns}
 need(webp_metadata_ok(n,mode,st.st_size),'unsafe exact WebP cache regular file metadata')
 if stat.S_ISDIR(st.st_mode):v['type']='directory'
 elif stat.S_ISREG(st.st_mode):
  v.update(type='file',bytes=st.st_size)
  if hash_content:v['sha256']=sha(p)
  after=p.lstat();need((after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_mode)==(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_mode),'checkpoint changed during readback '+ascii(n))
 elif stat.S_ISLNK(st.st_mode):
  t=os.readlink(p);contained_link(root,src,p,t);v.update(type='symlink',target=t)
 else:raise ValueError('unsupported checkpoint node '+ascii(n))
 return n,v
def inventory(out,src,deadline,ignored=(),hash_content=True):
 root=Path(out).resolve();src=Path(src).resolve();need(root.is_relative_to(src) and not Path(out).is_symlink() and root.is_dir(),'unsafe exact canonical output root')
 ignored=set(ignored);need(all(Path(n).name==n for n in ignored),'diagnostic root aliases only')
 result=dict([entry(root,src,root,deadline,hash_content)]);total=0
 for cur,dirs,files in os.walk(root,topdown=True,followlinks=False):
  p=Path(cur);dirs.sort();files.sort()
  for name in dirs[:]:
   q=p/name;n,v=entry(root,src,q,deadline,hash_content);need(n not in result,'checkpoint duplicate path');result[n]=v
   if v['type']=='symlink':dirs.remove(name)
  for name in files:
   if p==root and name in ignored:continue
   q=p/name;n,v=entry(root,src,q,deadline,hash_content);need(n not in result,'checkpoint duplicate path');result[n]=v
   if v['type']=='file':total+=v['bytes']
  need(len(result)<=MAX_ENTRIES and total<=MAX_RAW,'HOLD: canonical output tree exceeds bounded checkpoint size')
 literal_alias_check(result,[n for n in result if special_name(n)])
 return {'schema':'sandium-current-native-output-tree-v1','source_root':str(src),'canonical_out':str(root),'entry_count':len(result),'regular_bytes':total,'entries':result}
def payload_manifest_ok(man,root,src):
 need(man['schema']=='sandium-current-native-output-tree-v1' and man['source_root']==str(src) and man['canonical_out']==str(root) and 1<=man['entry_count']==len(man['entries'])<=MAX_ENTRIES,'checkpoint output manifest identity/count')
 rows=man['entries'];need(rows.get('.',{}).get('type')=='directory','checkpoint missing root')
 total=0
 for n,v in rows.items():
  q=safe_rel(n,literal_regular=v['type']=='file');need(type(v['mode']) is int and 0<=v['mode']<=0o777 and type(v['mtime_ns']) is int and v['mtime_ns']>=0,'checkpoint metadata '+ascii(n))
  if n!='.':
   parent=str(q.parent);need(parent in rows and rows[parent]['type']=='directory','checkpoint path parent not actual directory '+ascii(n))
  if v['type']=='file':
   need(webp_metadata_ok(n,v['mode'],v['bytes']),'unsafe manifest exact WebP cache metadata')
   need(type(v['bytes']) is int and v['bytes']>=0 and isinstance(v['sha256'],str) and len(v['sha256'])==64 and all(c in '0123456789abcdef' for c in v['sha256']),'checkpoint file metadata '+ascii(n));total+=v['bytes']
  elif v['type']=='symlink':
   need(isinstance(v['target'],str) and v['target'] and '\x00' not in v['target'] and not special_name(v['target']),'unsafe manifest symlink target');t=Path(v['target']);lexical=Path(os.path.abspath(str(t if t.is_absolute() else (root/n).parent/t)));need(lexical.is_relative_to(src),'checkpoint symlink target escapes source '+n)
  else:need(v['type']=='directory','unknown checkpoint type '+ascii(n))
 literal_alias_check(rows,[n for n in rows if special_name(n)])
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

# Existing stock experiment continuation codec, used by actual earlier
# successfully recovered checkpoints and exact #2046 stock workspace backup.
TRANSPORT_SHA='e91edcf9ed44b4b1846e6bd14b82b4819fde0ab9bd7644a866acc3df9d7f20c7'
TRANSPORT_PATH='ci/experiments/raws-1538-ubo-apk/slice_state.py'
def stock_codec(root):
 p=Path(root)/TRANSPORT_PATH
 need(p.is_file() and not p.is_symlink() and sha(p)==TRANSPORT_SHA,'wrong exact inherited continuation codec')
 return p,runpy.run_path(str(p))
def diagnostic_admission(out,source,backup,codec,ninja,report,required,deadline):
 # Use exact old stock alias predicate (actual /tmp Siso diagnostic aliases)
 # and original backup diagnostic roster; neither guesses /tmp subdirectories
 # nor admits arbitrary external links.
 links,aliases=codec['outside_links'](out,source);aliases=set(aliases)
 named=set(backup.transient_remote_logs(out,sorted(aliases)))
 need(aliases<=named and all(codec['transient_log'](out,out/n) for n in aliases),'actual standard Siso transient alias scope')
 need(not set(required)&named and all(Path(n).name==n for n in named),'diagnostic unexpectedly required native file')
 regular=named-aliases
 for n in regular:
  x=out/n;need(x.is_file() and not x.is_symlink(),'non-alias diagnostic is not ordinary disposable output '+n)
 # No diagnostic is a real target/input of the actual native/R8/stock graph.
 graph={}
 for args in [['targets','all'],['inputs','libchrome.so'],['inputs','obj/chrome/android/chrome_public_apk/chrome_public_apk.r8dex.jar'],['inputs','apks/ChromePublic.apk']]:
  with tempfile.TemporaryFile() as f:
   need(time.monotonic()<deadline,'HOLD: diagnostic graph proof deadline')
   subprocess.run([str(ninja),'-C',str(out),'-t',*args],cwd=out.parent.parent,stdout=f,stderr=subprocess.DEVNULL,check=True,timeout=max(1,min(180,int(deadline-time.monotonic()))))
   need(0<f.tell()<=512*1024**2,'actual diagnostic graph roster size')
   f.seek(0);dig=hashlib.sha256();count=0
   for b in f:
    dig.update(b);count+=1;row=b.decode('utf-8',errors='strict')
    need(not any(n in row for n in named),'diagnostic is a recorded real graph input/output')
   graph[' '.join(args)]={'sha256':dig.hexdigest(),'rows':count}
 # Preserve diagnostics privately outside the transferred tree, never publish
 # raw log contents; stock save itself excludes the verified dangling aliases.
 quarantine=report.parent/'.native-standard-diagnostic-scratch'
 need(not quarantine.exists() and not quarantine.is_symlink(),'stale private diagnostic scratch')
 quarantine.mkdir(mode=0o700)
 for n in sorted(regular):
  src=out/n;need(src.is_file() and not src.is_symlink(),'changed diagnostic before isolation')
  src.rename(quarantine/n)
 need(all(not (out/n).exists() and not (out/n).is_symlink() for n in regular),'diagnostic isolation incomplete')
 evidence={'schema':'sandium-standard-native-transport-log-admission-v1','stock_codec_sha256':TRANSPORT_SHA,'stock_exact_tmp_aliases':{n:{'target_basename':Path(os.readlink(out/n)).name,'raw_target_sha256':hashlib.sha256(os.readlink(out/n).encode()).hexdigest()} for n in sorted(aliases)},'original_stock_regular_diagnostics_isolated':sorted(regular),'actual_graph_non_input_output_proof':graph,'checkout_bound_link_count':len(links),'no_build_state_removed':True,'no_diagnostic_contents_transferred':True}
 write(report/'standard-transport-log-admission.json',evidence)
 return links,aliases
def create(out,src,report,workspace,root,deadline,identity,required,backup,ninja):
 out=Path(out).resolve();src=Path(src).resolve();source=src.parent;report=Path(report);workspace=Path(workspace)
 need(not workspace.exists() and not workspace.is_symlink(),'stale native checkpoint workspace')
 workspace.mkdir();proof=workspace/'proof';proof.mkdir()
 prep_deadline=deadline-UPLOAD_RESERVE;need(time.monotonic()<prep_deadline,'HOLD: no checkpoint upload reserve')
 disk=free_worker_restore_shards_if_needed(root);tp,codec=stock_codec(root)
 literal=checkpoint_literal_path_preflight(out,required,report);links,aliases=diagnostic_admission(out,source,backup,codec,ninja,report,required,prep_deadline);t=time.monotonic()
 man=inventory(out,source,prep_deadline,aliases);literal_receipt_check(man,literal,required);mf=workspace/'output-tree-manifest.json';write(mf,man);need(mf.stat().st_size<=MAX_MANIFEST,'HOLD: output-tree manifest exceeds bound')
 need(len(required)==len(set(required)) and set(required)<=set(man['entries']) and all(man['entries'][n]['type']=='file' for n in required),'exact required native checkpoint file roster')
 subset={n:man['entries'][n] for n in sorted(required)};subset_raw=(json.dumps(subset,sort_keys=True,indent=2)+'\n').encode();subset_payload=hashlib.sha256(json.dumps({n:v['sha256'] for n,v in subset.items()},sort_keys=True,separators=(',',':')).encode()).hexdigest()
 (report/'checkpoint-native-subset.json.gz').write_bytes(gzip.compress(subset_raw,mtime=0))
 inventory_seconds=time.monotonic()-t;print('NATIVE_STANDARD_CHECKPOINT_INVENTORY bytes='+str(man['regular_bytes'])+' entries='+str(man['entry_count'])+' elapsed='+str(round(inventory_seconds,2)),flush=True)
 names=proof_roster(report);proof_hashes={}
 for n in sorted(names):
  x=report/n;need(x.is_file() and not x.is_symlink(),'actual native proof artifact absent '+n);y=proof/n;shutil.copyfile(x,y);proof_hashes[n]={'sha256':sha(y),'bytes':y.stat().st_size};need(proof_hashes[n]['sha256']==sha(x),'actual proof copy changed '+n)
 t=time.monotonic();transport=workspace/'transport';arc=transport/'output.tar.zst';log=report/'checkpoint-archive.log'
 # Stock save has its original seven-minute timeout. The enclosing job
 # preserves actual four-minute upload reserve and local hard file-size cap.
 need(t+7*60<=prep_deadline,'HOLD: insufficient time for bounded stock archive and upload reserve')
 code="""import sys,resource,runpy,json
from pathlib import Path
resource.setrlimit(resource.RLIMIT_FSIZE,(12*1024**3,12*1024**3))
r=runpy.run_path(sys.argv[1]);r['save'](Path(sys.argv[2]),Path(sys.argv[3]),json.loads(sys.argv[4]),'slice_expired',Path(sys.argv[5]))
"""
 with log.open('xb') as lf:
  subprocess.run([sys.executable,'-c',code,str(tp),str(out),str(transport),json.dumps(identity),str(source)],stdout=lf,stderr=lf,check=True,timeout=max(1,int(prep_deadline-time.monotonic())))
 sr=js(transport/'receipt.json')
 need(sr['status']=='slice_expired' and all(sr[k]==v for k,v in identity.items()) and sr['checkout_links']==links and arc.is_file() and not arc.is_symlink() and 0<arc.stat().st_size==sr['bytes']<=MAX_ARCHIVE and sha(arc)==sr['sha256'],'actual standard stock archive receipt/path/hash mismatch')
 compression_seconds=time.monotonic()-t;integrity_start=time.monotonic()
 # prior output state remains exact; stock save is read-only apart from its workspace.
 need(all(n not in man['entries'] for n in aliases),'external diagnostic alias in build-state manifest')
 rec={'schema':'sandium-current-native-standard-slice-checkpoint-v1',**identity,'stock_transport_codec_sha256':TRANSPORT_SHA,'stock_transport_receipt_sha256':sha(transport/'receipt.json'),'output_tree_manifest_sha256':sha(mf),'archive_sha256':sr['sha256'],'archive_bytes':sr['bytes'],'archive_uncompressed_regular_bytes':man['regular_bytes'],'entry_count':man['entry_count'],'inventory_seconds':round(inventory_seconds,3),'compression_seconds':round(compression_seconds,3),'actual_upload_reserve_seconds':int(deadline-time.monotonic()),'required_upload_reserve_seconds':UPLOAD_RESERVE,'proof_files':proof_hashes,'native_checkpoint_proof_sha256':proof_hashes['native-checkpoint-proof.json']['sha256'],'required_native_subset_count':len(required),'required_native_subset_sha256':hashlib.sha256(subset_raw).hexdigest(),'required_native_subset_payload_sha256':subset_payload,'required_native_subset_gzip_sha256':sha(report/'checkpoint-native-subset.json.gz'),'all_current_canonical_build_state_entries_included':True,'only_exact_stock_classified_diagnostics_excluded':True,'no_original_restore_out_or_source_included':True,'disk':disk}
 rec['archive_integrity_seconds']=round(time.monotonic()-integrity_start,3);need(rec['actual_upload_reserve_seconds']>=UPLOAD_RESERVE,'HOLD: actual stock archive integrity exhausted upload reserve')
 x=workspace/'checkpoint-receipt.json';write(x,rec);shutil.copyfile(x,report/'checkpoint-receipt.json')
 print('NATIVE_STANDARD_CHECKPOINT_READY bytes='+str(rec['archive_bytes'])+' reserve_seconds='+str(rec['actual_upload_reserve_seconds']),flush=True)
 return rec
def check_workspace(workspace,out,src,identity):
 workspace=Path(workspace);root=Path(out).absolute();source=Path(src).resolve().parent
 need(workspace.is_dir() and not workspace.is_symlink() and set(p.name for p in workspace.iterdir())=={'proof','output-tree-manifest.json','transport','checkpoint-receipt.json'},'standard workspace exact tree missing/stale')
 rec=js(workspace/'checkpoint-receipt.json');need(rec['schema']=='sandium-current-native-standard-slice-checkpoint-v1' and all(rec[k]==v for k,v in identity.items()) and rec['stock_transport_codec_sha256']==TRANSPORT_SHA and rec['all_current_canonical_build_state_entries_included'] is True and rec['only_exact_stock_classified_diagnostics_excluded'] is True and rec['no_original_restore_out_or_source_included'] is True and rec['actual_upload_reserve_seconds']>=UPLOAD_RESERVE and rec['required_upload_reserve_seconds']==UPLOAD_RESERVE,'wrong actual same-workflow standard native checkpoint')
 transport=workspace/'transport';need(transport.is_dir() and not transport.is_symlink() and set(p.name for p in transport.iterdir())=={'receipt.json','output.tar.zst'},'wrong stock transport exact tree')
 arc=transport/'output.tar.zst';mf=workspace/'output-tree-manifest.json';srpath=transport/'receipt.json';need(all(p.is_file() and not p.is_symlink() for p in (arc,mf,srpath,workspace/'checkpoint-receipt.json')) and 0<arc.stat().st_size==rec['archive_bytes']<=MAX_ARCHIVE and mf.stat().st_size<=MAX_MANIFEST and sha(arc)==rec['archive_sha256'] and sha(mf)==rec['output_tree_manifest_sha256'] and sha(srpath)==rec['stock_transport_receipt_sha256'],'workspace stock native archive/hash/size drift')
 sr=js(srpath);need(sr['status']=='slice_expired' and all(sr[k]==v for k,v in identity.items()) and sr['sha256']==rec['archive_sha256'] and sr['bytes']==rec['archive_bytes'],'stock continuation receipt identity')
 man=js(mf);payload_manifest_ok(man,root,source);need(rec['entry_count']==man['entry_count'] and rec['archive_uncompressed_regular_bytes']==man['regular_bytes'],'stock manifest/receipt drift')
 for spec in sr['checkout_links']:
  n=spec['path'];safe_rel(n);safe_rel(spec['target']);row=man['entries'].get(n,{})
  need(row.get('type')=='symlink' and row['target']==spec['link'] and row['mtime_ns']==spec['mtime_ns'],'stock checkout-bound link metadata differs from exact output manifest')
 proof=workspace/'proof';need(proof.is_dir() and not proof.is_symlink() and set(p.name for p in proof.iterdir())==set(rec['proof_files'])==proof_roster(proof),'workspace exact actual native proof roster')
 for n,v in rec['proof_files'].items():
  q=proof/n;need(q.is_file() and not q.is_symlink() and q.stat().st_size==v['bytes'] and sha(q)==v['sha256'],'workspace proof artifact drift '+n)
 need(rec['native_checkpoint_proof_sha256']==rec['proof_files']['native-checkpoint-proof.json']['sha256'],'native checkpoint proof receipt mismatch')
 current_reach=js(proof/'native-production-reachable.json');current_gen=js(proof/'direct-action-graph.json');required=set(current_reach['objects'])|{n.removeprefix('//out/SandiumM159Full/') for n in current_gen['generated']+current_gen['native_output']};need(len(required)==rec['required_native_subset_count'],'actual graph-bound native subset count');literal_receipt_check(man,js(proof/'checkpoint-literal-path-preflight.json'),required)
 diag=js(proof/'standard-transport-log-admission.json')
 need(diag['stock_codec_sha256']==TRANSPORT_SHA and diag['no_build_state_removed'] is True and diag['no_diagnostic_contents_transferred'] is True and not (set(diag['stock_exact_tmp_aliases'])|set(diag['original_stock_regular_diagnostics_isolated']))&set(man['entries']),'stock diagnostic exclusion proof drift')
 return rec,man,sr
def verify_tree_after_stock_restore(out,source,man,deadline):
 # Authenticated archive extraction already used stock path/link safety.
 # Before touching only ordinary producer modes, independently prove the
 # complete actual metadata/size/link roster (no content hash in this pass).
 # Then hash every file AFTER all mode restoration; final full manifest
 # equality is unchanged and no previous content hash is used as evidence.
 need(not Path(out).is_symlink() and Path(out).is_dir(),'unsafe restored canonical root');out=Path(out).resolve();source=Path(source).resolve();payload_manifest_ok(man,out,source)
 begin=time.monotonic();obs=inventory(out,source,deadline,hash_content=False);want=man['entries'];got=obs['entries']
 need(set(want)==set(got) and obs['regular_bytes']==man['regular_bytes'],'actual restored output path/size roster differs')
 for n,v in want.items():
  q=got[n];need({k:x for k,x in q.items() if k!='mode'}=={k:x for k,x in v.items() if k not in ('mode','sha256')},'actual restored output type/link/size/mtime differs '+ascii(n))
 metadata_seconds=time.monotonic()-begin;modes_changed=0
 for n,v in want.items():
  if got[n]['mode']!=v['mode']:
   need(time.monotonic()<deadline and v['type'] in ('file','directory'),'stock symlink mode drift or deadline');p=out if n=='.' else out/n
   st=p.lstat();need(p.resolve().is_relative_to(out) and (stat.S_ISREG(st.st_mode) if v['type']=='file' else stat.S_ISDIR(st.st_mode)) and stat.S_IMODE(st.st_mode)==got[n]['mode'] and st.st_mtime_ns==v['mtime_ns'] and (v['type']!='file' or st.st_size==v['bytes']),'actual contained mode restoration precondition '+ascii(n))
   flags=os.O_RDONLY|os.O_NOFOLLOW|(os.O_DIRECTORY if v['type']=='directory' else 0);fd=os.open(p,flags)
   try:
    fs=os.fstat(fd);need((fs.st_dev,fs.st_ino,fs.st_mode,fs.st_mtime_ns,fs.st_size)==(st.st_dev,st.st_ino,st.st_mode,st.st_mtime_ns,st.st_size),'checkpoint inode changed before mode restoration '+ascii(n));need(v['type']!='file' or fs.st_nlink==1,'HOLD: mode change on multiply-linked regular file requires separate containment proof');os.fchmod(fd,v['mode'])
   finally:os.close(fd)
   modes_changed+=1
 hash_start=time.monotonic();need(inventory(out,source,deadline)==man,'actual complete restored output metadata/byte identity differs')
 print('SANDIUM_RESTORE_EXACT_METADATA_PRECHECK_SECONDS='+str(round(metadata_seconds,3))+' FINAL_ALL_CONTENT_SHA_SECONDS='+str(round(time.monotonic()-hash_start,3))+' MODE_CHANGES='+str(modes_changed),flush=True)
 return modes_changed

def restore(workspace,out,src,root,identity,deadline):
 started=time.monotonic();workspace=Path(workspace);out=Path(out).absolute();src=Path(src).resolve();source=src.parent;rec,man,sr=check_workspace(workspace,out,src,identity);verified=time.monotonic()
 need(verified<deadline,'HOLD: stock workspace integrity exhausted downstream deadline')
 need(not out.exists() and not out.is_symlink(),'stock restore destination must be freshly absent never merge')
 free=shutil.disk_usage(out.parent).free;free_before=free;discarded=False
 if free<man['regular_bytes']+2*GIB:
  p=Path(root).resolve()/'.m159-full-workspace.shards';need(p.is_dir() and not p.is_symlink(),'HOLD: insufficient fresh stock workspace restore disk')
  shutil.rmtree(p);discarded=True;free=shutil.disk_usage(out.parent).free
 need(free>=man['regular_bytes']+2*GIB,'HOLD: insufficient stock workspace restore disk')
 # Exact source already replayed; seed just reviewed args from sealed baseline.
 args=source/'sealed-original-M159-output'/'args.gn';prior=js(workspace/'proof/native-checkpoint-proof.json')
 need(args.is_file() and not args.is_symlink() and sha(args)==prior['args_sha256']==man['entries']['args.gn']['sha256'],'stock source replay args identity')
 out.mkdir(mode=0o700);shutil.copy2(args,out/'args.gn')
 tp,_=stock_codec(root);unpack_start=time.monotonic()
 code="""import sys,json,runpy
from pathlib import Path
r=runpy.run_path(sys.argv[1]);out=Path(sys.argv[2]);r['restore'](out,Path(sys.argv[3]),json.loads(Path(sys.argv[4]).read_text()),(out/'args.gn').read_bytes(),Path(sys.argv[5]))
"""
 subprocess.run([sys.executable,'-c',code,str(tp),str(out),str(workspace/'transport'),str(workspace/'transport/receipt.json'),str(source)],check=True,timeout=max(1,int(deadline-time.monotonic())))
 # Whole-tree SHA/modes/mtime and exact symlink identity, not just archive hash.
 modes=verify_tree_after_stock_restore(out,source,man,deadline)
 metrics={'archive_integrity_and_proof_readback_seconds':round(verified-started,3),'unpack_and_file_hash_verification_seconds':round(time.monotonic()-unpack_start,3),'total_restore_seconds':round(time.monotonic()-started,3),'disk_free_before':free_before,'disk_free_before_unpack':free,'disk_free_after_unpack':shutil.disk_usage(out.parent).free,'only_local_temporary_restore_shards_discarded':discarded,'remote_cache_modified':False,'stock_codec_sha256':TRANSPORT_SHA,'complete_restored_output_sha_mode_mtime_links_verified':True,'exact_producer_modes_restored_after_byte_verification':modes}
 need(time.monotonic()<deadline,'HOLD: downstream stock checkpoint restore exhausted time reserve')
 return rec,man,metrics
def verify_native_subset(out,man,required):
 out=Path(out);rows=man['entries'];need(len(required)==len(set(required)) and set(required)<=set(rows),'native checkpoint subset roster')
 for n in required:
  v=rows[n];p=out/n;need(v['type']=='file' and p.is_file() and not p.is_symlink() and p.stat().st_size==v['bytes'] and stat.S_IMODE(p.stat().st_mode)==v['mode'] and sha(p)==v['sha256'],'actual native checkpoint output byte/mode changed '+n)
 return {'actual_exact_native_checkpoint_files_verified':len(required),'native_checkpoint_required_files_sha256':hashlib.sha256(json.dumps({n:rows[n]['sha256'] for n in sorted(required)},sort_keys=True,separators=(',',':')).encode()).hexdigest(),'all_native_checkpoint_required_files_byte_equal':True}


# Restore only metadata for exact authenticated replayed source files and the
# three deterministic Siso config files recreated by the pinned adapter.
SOURCE_CONFIG_EXTRAS={'build/config/siso/.sisorc','build/config/siso/.sisoenv','build/config/siso/backend_config/backend.star'}
def authenticated_source_roster(rows,expected_source_sha256=None):
 # Legacy 2572-row callers retain exactly the historical roster contract.
 # A current expanded roster requires its independently admitted exact SHA,
 # including row order, every path/hash/mode and absent entry. No count-only
 # expansion or unbound caller supplied rows are accepted.
 if expected_source_sha256 is None:
  need(len(rows)==2572 and len({n for n,h,m in rows})==2572,'exact admitted source roster')
  return len(rows)
 need(isinstance(rows,list) and 0<len(rows)<=10000 and all(isinstance(row,list) and len(row)==3 for row in rows) and len({n for n,h,m in rows})==len(rows),'exact unique authenticated current source roster')
 regular=hashlib.sha256((json.dumps(rows,sort_keys=True,indent=2)+'\n').encode()).hexdigest()
 need(re.fullmatch('[0-9a-f]{64}',expected_source_sha256 or '') and regular==expected_source_sha256,'exact current source inventory SHA drift')
 return len(rows)
def source_mtime_capture(src,rows,*,expected_source_sha256=None):
 src=Path(src).resolve();count=authenticated_source_roster(rows,expected_source_sha256)
 expected={n:(h,m) for n,h,m in rows if h is not None};absent=[n for n,h,m in rows if h is None]
 need(absent==['chrome/android/java/src/org/chromium/chrome/browser/undo_tab_close_snackbar/UndoBarController.java'],'wrong admitted absent source roster')
 result={}
 for n in sorted(set(expected)|SOURCE_CONFIG_EXTRAS):
  safe_rel(n);p=src/n;need(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(src),'unsafe authenticated source metadata path '+n)
  st=p.stat();v={'sha256':sha(p),'mode':stat.S_IMODE(st.st_mode),'mtime_ns':st.st_mtime_ns}
  if n in expected:need((v['sha256'],v['mode'])==expected[n],'source metadata actual admitted bytes/mode mismatch '+n)
  need(v['mtime_ns']>=0 and v['mode']<=0o777,'invalid source metadata '+n);result[n]=v
 for n in absent:need(not (src/n).exists() and not (src/n).is_symlink(),'admitted absent source exists')
 proof={'schema':'sandium-native-checkpoint-exact-source-mtimes-v1','source_roster_count':count,'absent':absent,'deterministic_siso_config_paths':sorted(SOURCE_CONFIG_EXTRAS),'files':result,'file_contents_not_exported':True,'no_external_credential_file_included':True}
 if expected_source_sha256 is not None:proof['source_inventory_sha256']=expected_source_sha256
 return proof
def source_mtime_restore(src,rows,producer,*,expected_source_sha256=None):
 src=Path(src).resolve();count=authenticated_source_roster(rows,expected_source_sha256)
 need(producer['schema']=='sandium-native-checkpoint-exact-source-mtimes-v1' and producer['source_roster_count']==count and producer.get('source_inventory_sha256')==expected_source_sha256 and producer['file_contents_not_exported'] is True and producer['no_external_credential_file_included'] is True,'actual source mtime proof scope')
 current=source_mtime_capture(src,rows,expected_source_sha256=expected_source_sha256)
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
 need(source_mtime_capture(src,rows,expected_source_sha256=expected_source_sha256)==producer,'exact source metadata replay drift')
 return {'source_paths_verified':len(current['files']),'source_mtimes_restored':changed,'source_bytes_and_modes_unchanged':True,'only_admitted_source_and_exact_three_deterministic_siso_config_paths':True}
