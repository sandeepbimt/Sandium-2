#!/usr/bin/env python3
"""M159 full workspace backup helper. No build, signing, or key access.

Archive only the already authenticated signed output. Readback is separate
and requires a pinned actual producer receipt and fresh checkout/workspace.
"""
from __future__ import annotations
import hashlib,importlib.util,json,os,re,shutil,stat,subprocess,sys,tempfile,zipfile
from pathlib import Path,PurePosixPath
from urllib.parse import urlsplit

CODEC='c2269e1e3bf350d8530648401195385ade4a63ed016457ae3be1a432a2ea3b0f'
CHROMIUM='d5259508ce2741a8a95a777bc5322901f84ffbf2'
DEPOT='f16280dcfa3b87960a46ddd57f019f0f6a66c683'
V8='ac27cdef9f6b34eb0df0842974001cc4fcca4dbc'
PRODUCT='SandiumM159Full'
SHARDS='.m159-full-workspace.shards'
MANIFEST='.m159-full-workspace.manifest.json'
RECEIPT='.m159-full-workspace-receipt.json'
FOLDER='m159-full-proof'
SIGNER='32a2fc74d731105859e5a85df16d95f102d85b22099b8064c5d8915c61dad1e0'
PACKAGE='io.github.sandeepbimt.raws'
OUTPUT='SandiumM159Full'
HEX=re.compile(r'[a-f0-9]{64}\Z')
PROOF_FILES=('admitted-overlay-postimages.json','actual-source-postimages.json','apk-receipt.json',
 'art-profile-final-verified.json','art-profile-independent-regeneration.json','native-owner-graph.json',
 'base64-native-owner-graph.json','m159-base64-compatibility.json','m159-style-compatibility.json',
 'm159-compatibility-fixes.json','m159-omnibox-scrim-compatibility.json','m159-extensions-menu-compatibility.json','m159-sequence-token-compatibility.json','m159-sheet-back-compatibility.json','m159-client-hint-map-compatibility.json','stock-signing-graph.json','full-remote-audit.json')

def need(v,m):
 if not v:raise ValueError(m)
def digest(b):return hashlib.sha256(b).hexdigest()
def sha(p):
 need(p.is_file() and not p.is_symlink(),'missing regular backup file '+str(p))
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def js(p):return json.loads(p.read_bytes())
def write(p,x):
 with p.open('x') as f:json.dump(x,f,sort_keys=True,indent=2);f.write('\n')
def git(p,*a):return subprocess.check_output(['git','-C',str(p),*a],text=True,timeout=120).strip()
def safe(root,name):
 r=PurePosixPath(name);need(isinstance(name,str) and r.as_posix()==name and not r.is_absolute() and not any(x in ('.','..') for x in r.parts),'unsafe backup path '+str(name))
 p=root
 for x in r.parts:
  p=p/x;need(not p.is_symlink(),'backup proof path symlink '+name)
 need(p.resolve().is_relative_to(root.resolve()),'backup proof path escapes root');return p
def copy_proof(src,dest):
 dest.parent.mkdir(parents=True,exist_ok=True);need(not dest.exists() and not dest.is_symlink(),'unexpected proof overwrite')
 h=sha(src);shutil.copyfile(src,dest);need(sha(dest)==h,'proof copy drift')
 return {'sha256':h,'bytes':dest.stat().st_size}

def load_codec(root,ignored_logs=()):
 path=root/'.circleci/scripts/sandium-checkpoint-shards.py';need(sha(path)==CODEC,'wrong exact maintained shard codec')
 spec=importlib.util.spec_from_file_location('m159_full_workspace_codec',path);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)
 need(m.WORK_NAME=='work/source' and m.OUTPUT_NAME=='RawSandium','wrong base codec namespace')
 m.OUTPUT_NAME=OUTPUT;m.SHARD_DIR_NAME=SHARDS;m.MANIFEST_NAME=MANIFEST
 # Original snapshot preserves source+output namespace with immutable hardlinks.
 # Remove only the explicitly validated external transient output log aliases
 # from the temporary snapshot, never source/build products or the live OUT.
 original=m.create_hardlink_snapshot
 def snapshot(work,snapshot_work,*args,**kw):
  result=original(work,snapshot_work,*args,**kw)
  for name in ignored_logs:
   p=snapshot_work/'src/out'/OUTPUT/name
   need(p.is_file() or p.is_symlink(),'transient output log changed during snapshot');p.unlink()
  result['excluded_validated_external_log_aliases']=list(ignored_logs)
  return result
 m.create_hardlink_snapshot=snapshot
 return m

def key(head):
 need(re.fullmatch(r'[a-f0-9]{40}',head),'wrong exact producer checkout')
 return 'sandium-m159-full-workspace-v1-'+CHROMIUM+'-'+head

def source_identity(work):
 src=work/'src';depot=work/'depot_tools'
 for repo,expected in [(src,CHROMIUM),(depot,DEPOT),(src/'v8',V8)]:
  need(git(repo,'rev-parse','HEAD')==expected,'wrong actual restored source/toolchain Git identity')
  remote=git(repo,'config','--get','remote.origin.url')
  u=urlsplit(remote);need(u.scheme=='https' and u.username is None and u.password is None and u.netloc,'refuse credentials in workspace public-source remote')
 return src

def credential_free_workspace(work):
 # BuildBuddy helper executable lives outside work/source and reads the
 # process environment; never archive env, auth helper or any config with
 # credentials. Inspect only Git config key names and public remote URLs.
 forbidden_names={'.git-credentials','.gitcookies','.netrc','.ssh','credentials.json','application_default_credentials.json'}
 for parent in (work,work/'src',work/'depot_tools'):
  need(not any((parent/n).exists() or (parent/n).is_symlink() for n in forbidden_names),'unexpected credential location in workspace root')
 seen=set();configs=0
 for directory,dirs,files in os.walk(work,followlinks=False):
  path=Path(directory)
  if path==work/'src/out':dirs[:]=[];continue
  gitdir=None
  if '.git' in dirs:
   gitdir=path/'.git';dirs.remove('.git')
  elif '.git' in files:
   marker=path/'.git';need(not marker.is_symlink(),'unexpected Git pointer symlink')
   raw=marker.read_text().strip();need(raw.startswith('gitdir: '),'unexpected Git pointer format');gitdir=(path/raw[8:]).resolve()
  if gitdir is None:continue
  need(gitdir.resolve().is_relative_to(work.resolve()) and gitdir.is_dir() and not gitdir.is_symlink(),'external Git metadata directory')
  if gitdir in seen:continue
  seen.add(gitdir);cfg=gitdir/'config';need(cfg.is_file() and not cfg.is_symlink(),'missing exact source Git config')
  names=subprocess.check_output(['git','config','--no-includes','--file',str(cfg),'--name-only','--list'],text=True,timeout=60).splitlines()
  # Reject auth-bearing configuration and includes, never print values/keys.
  for name in names:
   k=name.lower();need(not (k.startswith(('credential.','include.','includeif.','url.','alias.','user.')) or k.endswith(('.extraheader','.cookiefile','.savecookies','.proxy','.proxycommand','.sslkey','.sslcert','.pushurl','.sshcommand','.signingkey'))),'source Git contains credential-capable config; refuse full backup')
  proc=subprocess.run(['git','config','--no-includes','--file',str(cfg),'--get-regexp',r'^remote\..*\.url$'],text=True,capture_output=True,timeout=60)
  need(proc.returncode in (0,1),'cannot verify public Git remote URLs')
  for line in proc.stdout.splitlines():
   _,sep,value=line.partition(' ');u=urlsplit(value);need(sep and u.scheme=='https' and u.netloc and u.username is None and u.password is None and not u.query and not u.fragment,'nonpublic or credential-bearing Git remote; refuse full backup')
  need(not any((gitdir/n).exists() or (gitdir/n).is_symlink() for n in forbidden_names),'unexpected Git credential file')
  configs+=1
 need(configs>=3,'incomplete source Git config audit')
 siso=work/'src/build/config/siso/.sisoenv';need(siso.is_file() and not siso.is_symlink(),'missing expected Siso environment metadata')
 for line in siso.read_text().splitlines():
  key,sep,value=line.partition('=')
  if not sep:continue
  if key=='SISO_CREDENTIAL_HELPER':need(value=='/tmp/raws-buildbuddy-credential-helper.py','unexpected credential helper location')
  else:need(not any(x in key.upper() for x in ('API_KEY','TOKEN','PASSWORD','SECRET','AUTH','CREDENTIAL')),'credential-like Siso environment setting; refuse full backup')
 return configs

def transient_remote_logs(out,known_aliases):
 # Only top-level runtime diagnostics are omitted from the temporary
 # snapshot; all reusable Ninja/Siso state, generated products and objects
 # remain. No raw remote logs are copied into proof metadata.
 names=set(known_aliases)
 exact={'siso_output','siso_explain','siso_localexec','siso_metadata.json','siso_metrics.json','siso_trace.json','siso_build.pprof','rbe_metrics.txt','rbe_metrics.pb'}
 for p in out.iterdir():
  n=p.name
  if n in exact or re.fullmatch(r'siso(?:[._-][A-Za-z0-9._-]+)?\.(?:log|trace)(?:\.json)?(?:\.gz)?',n,re.I) or re.fullmatch(r'siso(?:_trace|_metrics|_profile|_stats)(?:\.[A-Za-z0-9._-]+)?',n,re.I) or re.fullmatch(r'siso\.(INFO|WARNING|ERROR|FATAL)',n):
   need(p.is_file() or p.is_symlink(),'unexpected nonfile transient Siso diagnostic');names.add(n)
 return sorted(names)

def check_postimages(src,proof):
 rows=js(proof/'actual-source-postimages.json')
 need(len(rows)>=2558 and len(rows)==len({r[0] for r in rows}),'wrong actual final source postimage inventory')
 for name,h,mode in rows:
  p=safe(src,name)
  need((p.is_file() and sha(p)==h and stat.S_IMODE(p.stat().st_mode)==mode) if h is not None else not p.exists(),'restored source/toolchain postimage drift '+name)
 return len(rows)

def check_outputs(src,proof,apksha):
 out=src/'out'/OUTPUT;apk=out/'apks/ChromePublic.apk';r=js(proof/'apk-receipt.json')
 a=js(proof/'full-admission.json');art=js(proof/'art-profile-final-verified.json')
 need(r['apk_sha256']==sha(apk)==apksha and r['apk_signature_verified'] is True and r['apk_signer_sha256']==SIGNER and r['all_reviewed_feature_proofs_verified'] is True and r['runtime_verified'] is False,'wrong authenticated APK in full workspace')
 need(r['reviewed_source_paths']>=2558 and sha(out/'args.gn')==a['args_sha256'],'wrong final approved build arguments or source count')
 scrim=dict(a['m159_omnibox_scrim_compatibility'],exact_inverse=True);need(r['omnibox_scrim_compatibility_proof']==scrim==js(proof/'m159-omnibox-scrim-compatibility.json'),'wrong restored exact omnibox scrim source proof')
 menu=dict(a['m159_extensions_menu_compatibility'],exact_inverse=True);need(r['extensions_menu_compatibility_proof']==menu==js(proof/'m159-extensions-menu-compatibility.json'),'wrong restored exact extensions menu source proof')
 sequence=dict(a['m159_sequence_token_compatibility'],exact_inverse=True);need(r['sequence_token_compatibility_proof']==sequence==js(proof/'m159-sequence-token-compatibility.json'),'wrong restored exact sequence token source proof')
 sheet=[dict(v,exact_inverse=True) for v in a['m159_sheet_back_compatibility']];need(r['sheet_back_compatibility_proof']==sheet==js(proof/'m159-sheet-back-compatibility.json'),'wrong restored exact sheet/back source proof')
 hintmap=[dict(v,exact_inverse=True) for v in a['m159_client_hint_map_compatibility']];need(r['client_hint_map_compatibility_proof']==hintmap==js(proof/'m159-client-hint-map-compatibility.json'),'wrong restored exact client hint map source proof')
 need((out/'build.ninja').is_file() and (out/'obj').is_dir() and (out/'gen').is_dir() and any(out.glob('.siso*')),'missing reusable GN/generated/native/Siso state')
 need(r['exact_final_art_receipt_sha256']==sha(proof/'art-profile-final-verified.json') and art['apk_sha256']==apksha and art['independent_regeneration_byte_equal'] is True and art['independent_regeneration_sha256']==sha(proof/'art-profile-independent-regeneration.json'),'wrong exact final DEX/ART proof')
 with zipfile.ZipFile(apk) as z:
  names=z.namelist();need(len(names)==len(set(names)) and 'AndroidManifest.xml' in names,'wrong APK inventory')
  ds={n:digest(z.read(n)) for n in names if re.fullmatch(r'classes(?:[2-9]|[1-9][0-9]+)?\.dex',n)}
  need(ds==a['art']['dex_sha256']==art['dex_sha256'] and digest(z.read('assets/art-profile/baseline.prof'))==art['profile_sha256'],'restored exact signed APK DEX/ART drift')
  need(digest(z.read('assets/sandium/ublock_origin.crx'))==r['linked_asset_proof']['ubo_crx_sha256'],'restored embedded publisher CRX drift')
  need({n.split('/')[1] for n in names if n.startswith('lib/') and n.endswith('.so')}=={'arm64-v8a'},'wrong restored APK ABI')
 count=0
 for name,objects in r['compiled_native_owners'].items():
  need(objects,'missing compiled owner proof '+name)
  for o in objects:
   p=safe(out,o['target']);g=safe(out,o['graph'])
   need(sha(p)==o['object_sha256'] and p.stat().st_size==o['object_bytes'] and sha(g)==o['graph_sha256'] and sha(safe(src,name))==o['source_sha256'],'restored native object/graph drift '+name);count+=1
 b=r['base64_compatibility_proof']['native_graph'];p=safe(out,b['rlib'])
 need(sha(p)==b['rlib_sha256'] and p.stat().st_size==b['rlib_bytes'],'restored exact linked Rust archive drift')
 for name,h in r['generated_webui_sha256'].items():need(sha(safe(out,name))==h,'restored generated WebUI drift')
 sdk=src/'third_party/android_sdk/public/build-tools/37.0.0'
 verifier={name:sha(sdk/name) for name in ('apksigner','lib/apksigner.jar','aapt2')}
 verifier['jdk_release']=sha(src/'third_party/jdk/current/release');verifier['siso_binary']=sha(src/'third_party/siso/cipd/siso')
 return {'apk_sha256':apksha,'apk_bytes':apk.stat().st_size,'args_sha256':sha(out/'args.gn'),'build_ninja_sha256':sha(out/'build.ninja'),'native_owner_objects_verified':count,'native_owner_paths_verified':len(r['compiled_native_owners']),'art_profile_sha256':art['profile_sha256'],'dex_sha256':ds,'base64_rlib_sha256':b['rlib_sha256'],'sdk_verifier_sha256':verifier}

def verify_bundle(work,bundle_sha):
 folder=work/'.sandium'/FOLDER;manifest=folder/'manifest.json';need(sha(manifest)==bundle_sha,'wrong archived full proof-bundle manifest')
 b=js(manifest);need(b['schema']=='sandium-m159-full-proof-bundle-v1','wrong full proof-bundle schema')
 members=b['files'];need(set(p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file())==set(members)|{'manifest.json'},'unexpected full proof-bundle files')
 for name,row in members.items():
  p=safe(folder,name);need(sha(p)==row['sha256'] and p.stat().st_size==row['bytes'],'archived proof bundle drift '+name)
 return folder,b

def archive(driver,head,n,a):
 """Called only by the existing exact full-mode gate on signed-success worker."""
 root=driver.ROOT;work=driver.WORK;src=driver.SRC;out=driver.OUT;art=driver.ART
 need(root.resolve()==root and work==root/'work/source' and out==src/'out'/OUTPUT,'wrong full workspace root')
 need(git(root,'rev-parse','HEAD')==head==os.environ['CIRCLE_SHA1'] and a['mode']=='full' and a['approved'] is True,'wrong exact signed build lane')
 need(a['full_workspace_backup']=={'approved':True,'schema':'sandium-m159-full-workspace-v1','workers':8},'full workspace backup not admitted')
 r=driver.validate_final_receipt(head,a,out/'apks/ChromePublic.apk');apksha=r['apk_sha256']
 done=js(driver.COMPLETED/'receipt.json');need(done['status']=='compiled_apk' and done['checkout']==head and done['apk_sha256']==apksha and done['final_apk_receipt_sha256']==sha(art/'apk-receipt.json'),'missing exact completed output checkpoint')
 need(sha(driver.COMPLETED/'output.tar.zst')==done['sha256'] and (driver.COMPLETED/'output.tar.zst').stat().st_size==done['bytes'],'wrong completed output checkpoint bytes')
 need(not any((root/x).exists() or (root/x).is_symlink() for x in (SHARDS,MANIFEST,RECEIPT)),'refuse prior full backup overwrite')
 need(shutil.disk_usage(root).free>=32*1024**3,'under 32GiB free for full workspace backup; signed APK and completed output already preserved')
 source_identity(work);driver.verify_clang_package(src/'third_party/llvm-build/Release+Asserts')
 git_configs_audited=credential_free_workspace(work)
 # Existing strict output link validation; only log aliases may be external.
 sys.path.insert(0,str(root/'ci/experiments/raws-1538-ubo-apk'));import slice_state
 links,ignored=slice_state.outside_links(out,work);ignored=transient_remote_logs(out,ignored)
 folder=work/'.sandium'/FOLDER;need(not folder.exists() and not folder.is_symlink(),'prior full proof bundle exists');folder.mkdir(parents=True)
 files={}
 for name in (*PROOF_FILES,f'official-inputs-{n}.json'):
  files[name]=copy_proof(art/name,folder/name)
 files['full-admission.json']=copy_proof(root/'ci/upgrade159/full_admission.json',folder/'full-admission.json')
 files['completed-output-receipt.json']=copy_proof(driver.COMPLETED/'receipt.json',folder/'completed-output-receipt.json')
 files['source-origin-checkpoint-manifest.txt']=copy_proof(work/'.sandium/checkpoint-manifest.txt',folder/'source-origin-checkpoint-manifest.txt')
 metadata={'schema':'sandium-m159-full-proof-bundle-v1','checkout':head,'tree':git(root,'rev-parse',head+'^{tree}'),'config_blob':git(root,'rev-parse',head+':.circleci/config.yml'),
           'driver_sha256':sha(root/'ci/upgrade159/full_mode.py'),'admission_sha256':sha(root/'ci/upgrade159/full_admission.json'),'pipeline_number':int(os.environ['M159_PIPELINE']),
           'apk_sha256':apksha,'source_origin_manifest_sha256':driver.SOURCE_MANIFEST,'checkout_bound_output_links':links,'excluded_transient_output_logs':ignored,'credential_free_git_configs_verified':git_configs_audited,
           'files':files}
 write(folder/'manifest.json',metadata);bundle_sha=sha(folder/'manifest.json')
 postcount=check_postimages(src,folder);outputs=check_outputs(src,folder,apksha)
 marker=work/'.sandium/checkpoint-manifest.txt'
 marker.write_text('PRODUCT='+PRODUCT+'\nCHROMIUM='+CHROMIUM+'\nDEPOT='+DEPOT+'\nV8='+V8+'\nCHECKOUT='+head+'\nOUTPUT='+OUTPUT+'\nAPK_SHA256='+apksha+'\nPROOF_BUNDLE_SHA256='+bundle_sha+'\n')
 codec=load_codec(root,ignored);codec.archive(root,8)
 manifest=js(root/MANIFEST);need(manifest['checkpoint_manifest']['PRODUCT']==PRODUCT and manifest['checkpoint_manifest']['APK_SHA256']==apksha and manifest['checkpoint_manifest']['PROOF_BUNDLE_SHA256']==bundle_sha,'wrong actual completed full-workspace manifest')
 receipt={'schema':'sandium-m159-full-workspace-receipt-v1','producer_checkout':head,'producer_tree':metadata['tree'],'producer_config_blob':metadata['config_blob'],
          'producer_pipeline_number':metadata['pipeline_number'],'producer_job_number':os.environ['CIRCLE_BUILD_NUM'],'producer_workflow':os.environ['CIRCLE_WORKFLOW_ID'],'physical_key':key(head),
          'workspace_absolute_path':str(work),'chromium':CHROMIUM,'depot':DEPOT,'v8':V8,'output_name':OUTPUT,'manifest_sha256':sha(root/MANIFEST),
          'archive_bytes':manifest['archive_bytes'],'shard_count':len(manifest['shards']),'proof_bundle_sha256':bundle_sha,'completed_output_receipt_sha256':files['completed-output-receipt.json']['sha256'],
          'final_apk_receipt_sha256':files['apk-receipt.json']['sha256'],'source_postimages_verified':postcount,'output_proof':outputs,
          'full_workspace_archive_created':True,'fresh_worker_readback_verified':False,'runtime_verified':False}
 write(root/RECEIPT,receipt)
 print('M159_FULL_WORKSPACE_ARCHIVE_CREATED_PENDING_FRESH_READBACK',flush=True)
 return receipt

def verify_signing(src,apk):
 sdk=src/'third_party/android_sdk/public/build-tools/37.0.0'
 signer=sdk/'apksigner';aapt=sdk/'aapt2';need(signer.is_file() and aapt.is_file(),'missing archived SDK verifier')
 jdk=src/'third_party/jdk/current';env=dict(os.environ,JAVA_HOME=str(jdk),PATH=str(jdk/'bin')+os.pathsep+os.environ['PATH'])
 result=subprocess.check_output([str(signer),'verify','--verbose','--print-certs',str(apk)],text=True,timeout=180,stderr=subprocess.STDOUT,env=env)
 certs=re.findall(r'^Signer #\d+ certificate SHA-256 digest: ([a-fA-F0-9]{64})$',result,re.M)
 need([x.lower() for x in certs]==[SIGNER] and 'Verified using v3.1 scheme (APK Signature Scheme v3.1): true' not in result,'wrong actual restored signed APK certificate')
 badging=subprocess.check_output([str(aapt),'dump','badging',str(apk)],text=True,timeout=120)
 m=re.search(r"^package: name='([^']+)' versionCode='([^']+)' versionName='([^']+)'",badging,re.M)
 need(m is not None and m.groups()==(PACKAGE,'815411302','159.0.8154.113'),'wrong restored signed package/version')
 return SIGNER

def zero_steps_proof(output):
 # Exact pinned Siso's normal dry-run success summary reports unskipped
 # steps. Refuse a missing/multiple summary or any planned progress action.
 text=re.sub(r'\x1b\[[0-9;]*[A-Za-z]','',output)
 summaries=re.findall(r'Build Succeeded:\s*(\d+) steps',text)
 need(summaries==['0'] and not re.search(r'\[\d+/\d+\].*?(?: CXX | ACTION | SOLINK | LINK | RUST | STAMP | COPY )',text) and not re.search(r'Build Failure|Infra failure',text),'dry-run did not prove zero planned actions')
 return {'offline':True,'dry_run':True,'planned_steps':0,'target':'chrome_public_apk'}

def verify_unchanged_target_reuse(src,proof,apksha):
 # No fallback to remote or normal compilation is permitted. Exact DEPS
 # Siso 59d84e3... supports -offline and -n. No environment credentials or
 # raw diagnostic output leave this readback worker.
 out=src/'out'/OUTPUT;binary=src/'third_party/siso/cipd/siso'
 need(binary.is_file() and not binary.is_symlink() and os.access(binary,os.X_OK),'missing exact archived Siso executable')
 before=check_outputs(src,proof,apksha)
 with tempfile.TemporaryDirectory(prefix='m159-offline-dryrun-') as logs:
  # Explicitly omit credential-like environment keys; -offline also turns
  # off remote credentials and -n prevents compiler/action execution.
  env={k:v for k,v in os.environ.items() if not any(x in k.upper() for x in ('TOKEN','PASSWORD','SECRET','API_KEY','CREDENTIAL','AUTH'))}
  env['DEPOT_TOOLS_UPDATE']='0'
  result=subprocess.run([str(binary),'ninja','-C',str(out),'-offline','-n','-config','googlechrome,remote-link','-log_dir',os.path.relpath(logs,out),'chrome_public_apk'],cwd=src,env=env,text=True,capture_output=True,timeout=180)
  need(result.returncode==0,'bounded offline Siso dry-run failed; no actual compilation attempted')
  proof_result=zero_steps_proof(result.stdout+'\n'+result.stderr)
 after=check_outputs(src,proof,apksha)
 need(before==after,'offline dry-run changed authenticated APK or compiled owner/graph proof')
 proof_result['siso_binary_sha256']=before['sdk_verifier_sha256']['siso_binary'];proof_result['apk_and_native_proofs_unchanged']=True
 return proof_result

def readback(root,receipt_path,receipt_sha,producer,report):
 """Independent no-compile restoration; caller gates exact readback branch."""
 work=root/'work/source';need(not work.exists() and not work.is_symlink(),'fresh worker restore requires absent work/source')
 need(sha(receipt_path)==receipt_sha,'wrong actual producer full backup receipt');r=js(receipt_path)
 need(r['schema']=='sandium-m159-full-workspace-receipt-v1' and r['producer_checkout']==producer and r['physical_key']==key(producer) and r['chromium']==CHROMIUM and r['depot']==DEPOT and r['v8']==V8 and r['output_name']==OUTPUT and r['full_workspace_archive_created'] is True and r['fresh_worker_readback_verified'] is False and r['runtime_verified'] is False,'wrong exact producer full workspace identity')
 need(str(work)==r['workspace_absolute_path'],'different absolute workspace path; refuse broken checkout-bound output links')
 need(git(root,'rev-parse',producer+'^{tree}')==r['producer_tree'] and git(root,'rev-parse',producer+':.circleci/config.yml')==r['producer_config_blob'],'wrong exact backup producer ancestry')
 need(sha(root/MANIFEST)==r['manifest_sha256'],'wrong restored full workspace manifest')
 codec=load_codec(root);manifest,_=codec.load_manifest(root)
 need(manifest['checkpoint_manifest']['PRODUCT']==PRODUCT and manifest['archive_bytes']==r['archive_bytes'] and len(manifest['shards'])==r['shard_count'],'wrong restored complete manifest scope')
 codec.restore(root,8)
 src=source_identity(work);folder,b=verify_bundle(work,r['proof_bundle_sha256'])
 need(b['checkout']==producer and b['tree']==r['producer_tree'] and b['config_blob']==r['producer_config_blob'] and b['apk_sha256']==r['output_proof']['apk_sha256'] and sha(folder/'apk-receipt.json')==r['final_apk_receipt_sha256'] and sha(folder/'completed-output-receipt.json')==r['completed_output_receipt_sha256'],'wrong archived complete proof lineage')
 need(sha(root/'ci/upgrade159/full_mode.py')==b['driver_sha256'] and sha(root/'ci/upgrade159/full_admission.json')==b['admission_sha256'],'readback source driver/admission differs from producer')
 import full_mode
 full_mode.verify_clang_package(src/'third_party/llvm-build/Release+Asserts')
 need(credential_free_workspace(work)==b['credential_free_git_configs_verified'],'restored source Git config audit differs')
 count=check_postimages(src,folder);outputs=check_outputs(src,folder,r['output_proof']['apk_sha256'])
 need(count==r['source_postimages_verified'] and outputs==r['output_proof'],'restored exact compiled/full source proof differs')
 sys.path.insert(0,str(root/'ci/experiments/raws-1538-ubo-apk'));import slice_state
 links,ignored=slice_state.outside_links(src/'out'/OUTPUT,work)
 need(links==b['checkout_bound_output_links'] and not ignored and not transient_remote_logs(src/'out'/OUTPUT,ignored),'restored checkout-bound output links differ or transient runner logs leaked')
 signer=verify_signing(src,src/'out'/OUTPUT/'apks/ChromePublic.apk')
 reuse=verify_unchanged_target_reuse(src,folder,r['output_proof']['apk_sha256'])
 result={'schema':'sandium-m159-full-workspace-readback-v1','producer_checkout':producer,'producer_receipt_sha256':receipt_sha,'physical_key':r['physical_key'],'manifest_sha256':r['manifest_sha256'],
         'archive_bytes':r['archive_bytes'],'shard_count':r['shard_count'],'source_postimages_verified':count,'output_proof':outputs,'apk_signer_sha256':signer,'fresh_worker_readback_verified':True,
         'unchanged_target_reuse':reuse,'compile_attempted':False,'signing_attempted':False,'runtime_verified':False}
 report.parent.mkdir(parents=True,exist_ok=True);write(report,result);print('M159_FULL_WORKSPACE_FRESH_READBACK_VERIFIED',flush=True);return result
