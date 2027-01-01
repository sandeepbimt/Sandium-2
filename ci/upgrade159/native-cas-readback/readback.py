"""Bounded read-only exact cache result for previously verified native source.
No compile, action execution, cache writes, source mutation beyond existing local client configuration,
signing, APK creation, raw debug or credential publication.
"""
from pathlib import Path
import os,sys,subprocess,hashlib,json,re,struct,tempfile,time,runpy
ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'ci/upgrade159'))
import full_workspace_backup as b
import reconstructed_readback as rr
sys.path.insert(0,str(ROOT/'tools'))
import ci_remote
PARENT='d54a305b65db36871e5158df3b0dacbf74914001'
PARENT_TREE='53a9af926b8af576f658308d45915767e8f8a3b5'
CONFIG='37f6bcf671e130e9daf7a378ac97e2980d91baa6'
BRANCH='experiment/sandium-spc-native-cas-readback-jan1'
PATHS={'libchrome.so','libchrome.so.TOC','lib.unstripped/libchrome.so','lib.unstripped/libchrome.so.map.gz'}
ACTION='4d14c682de43786eb1ee6a0873b7cc142477ef41c0dda92bdcfc193a16ce280f/354'
EXPECTED={'libchrome.so':'030f71518c8b0e6388221313e74f2333f775543801afa6091ee54e67f8f1b33e','lib.unstripped/libchrome.so':'608ad32965f288271afaa4183e37641b589fd310edcdf0d5a453858c0e8dd998'}
PINS={'ci/upgrade159/full_workspace_backup.py':rr.HELPER_SHA,'ci/upgrade159/reconstructed_readback.py':'57204e5d623f6bba449d23b1e5a2e6a8801d2ffbc973f028296cd2069c228bbf','tools/ci_remote.py':'935073af8fba037d454cc5579a2a4d00f5c612478972299259d724277ca8f7c8','ci/upgrade159/reconstruct_full_backup.py':'cef619f11adebe681ca21f22f1600869fb20242b2362ae947829e9637ddfe970','ci/upgrade159/spc-settings-signed-data/generic-current/actual-2162-native-proof.json':'a5309324b7ae015d4a6b5beef68844e1f712d9b40c61a95855e5c55a95de38fe','ci/upgrade159/native-cas-readback/prior-root-actions.json':'c62a812782923ae55ebee2d862668b42b6a6e1facd21112a58776651f7cd6887','ci/upgrade159/native-cas-readback/representative-five.json':'5838eecbd020c94bf1b0f282f5f764fb91d6da6bdcb732d70a42ce6201a15cdc'}
DELTA=set(['A\tci/upgrade159/native-cas-readback/action_result_proto.py', 'M\tci/upgrade159/native-cas-readback/readback.py'])
PINS['ci/upgrade159/native-cas-readback/action_result_proto.py']='72fa0cfb6eb5c91259847a9cea6df4b065506fc4d227dc848a9d24b774a57796'
REPORT=ROOT/'artifacts/spc-native-cas-readback'
def need(ok,msg):
 if not ok:raise ValueError(msg)
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def gate():
 head=b.git(ROOT,'rev-parse','HEAD')
 need(head==os.environ['CIRCLE_SHA1'] and os.environ['CIRCLE_BRANCH']==BRANCH and os.environ['CIRCLE_PROJECT_REPONAME']=='Sandium-2' and os.environ['CIRCLE_JOB']=='m159-spc-native-cas-readback','wrong isolated diagnostic')
 need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'release signing credentials prohibited')
 need(b.git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,PARENT] and b.git(ROOT,'rev-parse',PARENT+'^{tree}')==PARENT_TREE and b.git(ROOT,'rev-parse',head+':.circleci/config.yml')==CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',PARENT,head).splitlines())==DELTA,'wrong exact read-only ancestry/config/delta')
 need(all(sha(ROOT/n)==h for n,h in PINS.items()) and sha(rr.PINS)==rr.PINS_SHA and sha(rr.RECEIPT_PATH)==rr.RECEIPT_SHA,'immutable restore / actual native receipt pins')
 original=b.js(ROOT/'ci/upgrade159/spc-settings-signed-data/generic-current/actual-2162-native-proof.json')
 root=b.js(HERE/'prior-root-actions.json')['native']
 need(original['checkout']=='b8847a86d4d6fe8c2e1cc24035c2b04e606e7b70' and original['native_job_number']==6274 and original['native_full_link_verified'] is True and original['abi_safe_link_verified'] is True and original['actual_reachable_output_count']==39720 and original['native_root_action_receipt_sha256']==sha(HERE/'prior-root-actions.json') and original['source_inventory_sha256']=='f7155829a03cdc366d46ded06e8f10e9e3d953fb9308835c533b5e9bfd51134a' and original['native_link_sha256']==EXPECTED['libchrome.so'] and original['unstripped_sha256']==EXPECTED['lib.unstripped/libchrome.so'] and root['digest']==ACTION and set(root['outputs'])==PATHS and root['action']=='solink','actual #2162 real source/native root proof')
 return head
def result_rows(payload,expected):
 need(type(payload.get('exitCode',0)) is int and payload.get('exitCode',0)==0,'remote ActionResult unsuccessful')
 need(not any(payload.get(k) for k in ('outputDirectories','outputFileSymlinks','outputDirectorySymlinks','outputSymlinks')),'unexpected remote ActionResult output type')
 files=payload.get('outputFiles');need(isinstance(files,list) and len(files)==len(expected),'wrong remote output file count')
 result={}
 for r in files:
  p=r.get('path');need(isinstance(p,str),'missing output path')
  path=p.removeprefix('out/SandiumM159Full/')
  need(path in expected and path not in result and p in (path,'out/SandiumM159Full/'+path),'unexpected/duplicate remote output path')
  h=r.get('digest',{}).get('hash');v=r.get('digest',{}).get('sizeBytes')
  need(isinstance(h,str) and re.fullmatch('[0-9a-f]{64}',h) and isinstance(v,(str,int)) and not isinstance(v,bool) and str(v).isdigit() and 0<int(v)<=4*1024**3,'invalid remote file digest')
  result[path]={'remote_path':p,'sha256':h,'bytes':int(v),'is_executable':r.get('isExecutable',False)}
 need(set(result)==expected,'exact remote output roster')
 return result
def safe_fetch(binary,src,env,digest,kind,dest,deadline):
 need(re.fullmatch('[0-9a-f]{64}/[1-9][0-9]*',digest),'wrong exact cache digest syntax')
 t=time.monotonic()
 with dest.open('xb') as f:
  # Siso fetch is a read-only API. No shell, no execute/recall, no credentials in args.
  args=[str(binary),'fetch','-reapi_address','remote.buildbuddy.io:443','-reapi_instance','default','-type',kind]
  if kind=='result':args+=['-format','proto']
  args.append(digest)
  try:
   result=subprocess.run(args,cwd=src,env=env,stdout=f,stderr=subprocess.PIPE,timeout=max(1,min(360,int(deadline-time.monotonic()))))
  except subprocess.TimeoutExpired:
   raise ValueError('bounded Siso fetch timed out: '+kind) from None
 need(result.returncode==0,'Siso read-only fetch returned nonzero: '+kind+' exit '+str(result.returncode))
 need(dest.stat().st_size>0 and dest.stat().st_size<=4*1024**3,'remote cache output size outside cap')
 print('SISO_READ_ONLY_FETCH type='+kind+' elapsed_seconds='+str(round(time.monotonic()-t,2)),flush=True)
def arm64(p):
 with p.open('rb') as f:h=f.read(64)
 need(len(h)==64 and h[:6]==b'\x7fELF\x02\x01' and struct.unpack_from('<H',h,16)[0]==3 and struct.unpack_from('<H',h,18)[0]==183,'native output is not ARM64 ELF64 shared object')
def fetch_main(head):
 deadline=time.monotonic()+17*60
 r=b.js(rr.RECEIPT_PATH)
 need(r['physical_key']==rr.KEY and r['output_proof']['apk_sha256']==rr.APK_SHA and r['workspace_absolute_path']==str(rr.WORK),'wrong exact immutable receipt')
 rr.restore(r);src,_,_,_=rr.verified_folder(r)
 binary=b.safe(src,'third_party/siso/cipd/siso')
 need(binary.is_file() and os.access(binary,os.X_OK),'pinned restored Siso executable absent')
 env={k:v for k,v in os.environ.items() if k=='BUILDBUDDY_API_KEY' or not any(x in k.upper() for x in ('TOKEN','PASSWORD','SECRET','API_KEY','CREDENTIAL','AUTH','KEYSTORE','SIGNING','SSH_'))}
 env.update(PATH=str(rr.WORK/'depot_tools')+os.pathsep+env['PATH'],DEPOT_TOOLS_UPDATE='0')
 need(sha(b.safe(src,'build/config/siso/backend_config/google.star'))=='51f1fb45513ae50f988109b255256efe61bfe2cd8810a202a6ad0a5709a19238','wrong pinned tool backend')
 env,remote=ci_remote.configure(src,rr.WORK/'depot_tools',env)
 need(remote=={'address':'remote.buildbuddy.io:443','instance':'default','worker_image':'docker://gcr.io/chops-public-images-prod/rbe/siso-chromium/linux@sha256:2ab815965d0886100cec5495c53757698d7c73fa21b344b42ff182234391e47a','limits':'local=8,remote=80','strict_remote':True},'wrong exact permitted backend')
 env.update(REAPI_ADDRESS=remote['address'],REAPI_INSTANCE=remote['instance'])
 report={'schema':'sandium-exact-native-cas-readback-v1','checkout':head,'actual_ci_job':os.environ['CIRCLE_BUILD_NUM'],'prior_2162_native_proof_sha256':'a5309324b7ae015d4a6b5beef68844e1f712d9b40c61a95855e5c55a95de38fe','prior_2162_source_inventory_sha256':'f7155829a03cdc366d46ded06e8f10e9e3d953fb9308835c533b5e9bfd51134a','native_root_action_digest':ACTION,'actual_restored_siso_sha256':sha(binary),'exact_immutable_restore_verified':True,'read_only_api':True,'compile_attempted':False,'cache_write_attempted':False,'action_execution_attempted':False,'signing_attempted':False,'apk_produced':False,'raw_binary_published':False,'runtime_verified':False}
 REPORT.mkdir(parents=True,exist_ok=False)
 with tempfile.TemporaryDirectory(prefix='sandium-exact-cas-readback-') as d:
  d=Path(d)
  adapter=runpy.run_path(str(HERE/'action_result_proto.py'))
  parse=adapter['load_pinned_runtime'](d/'pinned-protobuf')
  def parse_result(p):
   raw=p.read_bytes();print('SISO_ACTION_RESULT_TEXT bytes='+str(len(raw))+' sha256='+hashlib.sha256(raw).hexdigest()+' parser=pinned-reapi-protobuf-text',flush=True)
   return parse(raw)
  help=subprocess.run([str(binary),'fetch','-help'],cwd=src,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=20)
  h=help.stdout.decode(errors='replace');need(all(x in h for x in ('-type','-format','result','raw','reapi_address','reapi_instance')),'restored Siso fetch CLI not compatible')
  result=d/'result.json';safe_fetch(binary,src,env,ACTION,'result',result,deadline)
  need(result.stat().st_size<=4*1024**2,'remote ActionResult too large')
  rows=result_rows(parse_result(result),PATHS)
  need(all(rows[n]['sha256']==v for n,v in EXPECTED.items()),'actual remote ActionResult hash differs from independent native source proof')
  for i,(n,v) in enumerate(sorted(rows.items())):
   p=d/('native-'+str(i));safe_fetch(binary,src,env,v['sha256']+'/'+str(v['bytes']),'raw',p,deadline)
   need(p.stat().st_size==v['bytes'] and sha(p)==v['sha256'],'actual CAS file content digest mismatch')
   if n in EXPECTED:arm64(p)
   v['actual_bytes_sha256_verified']=True
  report.update(action_result_parser='strict-pinned-reapi-protobuf-text',action_result_response_sha256=sha(result),action_result_response_bytes=result.stat().st_size,parser_schema_sha256=adapter['SCHEMA_SHA'],protobuf_wheel_sha256=adapter['WHEEL_SHA'],native_outputs=rows,all_four_actual_cas_outputs_verified=True,exact_2162_native_stripped_unstripped_bytes_reproduced=True)
  b.write(REPORT/'native-cas-verification.json',report)
  # Additional exact current action-result readbacks are cache-only, not stale-state invalidation or new compilation.
  sample=b.js(HERE/'representative-five.json')['samples'];samples={}
  need(len(sample)==5,'exact sample roster')
  for i,(name,row) in enumerate(sorted(sample.items())):
   p=d/('sample-'+str(i)+'.json')
   try:
    need(time.monotonic()<deadline-10,'optional sample skipped: diagnostic deadline')
    safe_fetch(binary,src,env,row['expected_digest'],'result',p,deadline)
    need(p.stat().st_size<=4*1024**2,'sample ActionResult size')
    rr0=result_rows(parse_result(p),{name})[name]
    samples[name]={'expected_current_action_digest':row['expected_digest'],'output':rr0,'actual_read_only_action_result_verified':True}
   except (ValueError,OSError,subprocess.TimeoutExpired):
    samples[name]={'expected_current_action_digest':row['expected_digest'],'actual_read_only_action_result_verified':False,'status':'optional cache query unavailable or unverified'}
  b.write(REPORT/'representative-five-cas-action-results.json',{'all_five_current_action_results_verified':all(v['actual_read_only_action_result_verified'] for v in samples.values()),'samples':samples,'current_dependency_computation_not_tested':True,'compile_attempted':False,'cache_write_attempted':False,'primary_native_cas_verification_preserved':True})
 print('EXACT_CURRENT_NATIVE_CAS_READBACK_COMPLETE_NO_COMPILE_NO_SIGN',flush=True)
if __name__=='__main__':
 head=gate()
 if sys.argv[1:]==['preflight']:print('EXACT_NATIVE_CAS_READ_ONLY_PREFLIGHT_PASS',flush=True)
 elif sys.argv[1:]==['fetch']:fetch_main(head)
 else:raise SystemExit('only exact diagnostic preflight/fetch')
