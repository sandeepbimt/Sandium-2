"""Exact 29 existing Java/XML-only Fast source admission and actual owner outputs."""
from pathlib import Path
import hashlib,json,re,subprocess,stat,zipfile,xml.etree.ElementTree as ET
PARENT='c929bfa7bb221351c384b624c48f87b0c9637b42'
SOURCE='67e280fdccf665e9825fa226b7755b7ed5d6c0acdcd9a016a8029a564722611f'
NATIVE='095050893bc07a3d743f6dd7742136e075fff8481b1078b20fed079b57887d63'
UNSTRIPPED='ea29ea187d657a1be151075ca81a4eb468b08b19c94dded3b71badd61836b826'
SIGNER='32a2fc74d731105859e5a85df16d95f102d85b22099b8064c5d8915c61dad1e0'
def need(v,m):
 if not v:raise ValueError(m)
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def j(p):return json.loads(Path(p).read_bytes())
def write(p,r):Path(p).write_text(json.dumps(r,sort_keys=True,indent=2)+'\n')
def canon(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def admit(data):
 data=Path(data);m=j(data/'manifest.json');ev=j(data/'actual-2179-selected-owner-evidence.json');sy=j(data/'changed-source-resource-symbols.json');old=j(data/'prior-2150-source-postimages.json')
 need(m['base_commit']==PARENT and m['base_source_roster_sha256']==SOURCE==sha(data/'prior-2150-source-postimages.json') and m['patch_sha256']==sha(data/'fast-confident-ui.patch') and m['selected_2179_owner_evidence_sha256']==sha(data/'actual-2179-selected-owner-evidence.json') and m['source_symbol_delta_sha256']==sha(data/'changed-source-resource-symbols.json') and m['native_source_changed'] is False and m['actual_2179_compiled_full_current_sources_verified'] is True,'wrong actual 2150/2179 source scope')
 files=m['files'];before={n:(h,mode) for n,h,mode in old};need(len(files)==29 and len([n for n in files if n.endswith('.java')])==19 and len([n for n in files if n.endswith('.xml')])==10 and set(ev)==set(files) and set(sy)=={n for n in files if n.endswith('.xml')} and len({k for v in sy.values() for k in v})==35,'wrong exact Fast file/owner/logical resource scope')
 for n,r in files.items():
  need(not Path(n).is_absolute() and '..' not in Path(n).parts and before[n]==(r['pre_sha256'],r['mode']) and r['post_sha256']!=r['pre_sha256'] and ev[n],'wrong exact prior source/mode change '+n)
 a=j(data/'prior-2150-apk-receipt.json');v=j(data/'prior-2150-independent-final-verification.json');i=j(data/'prior-2150-incremental.json')
 need(a['checkout']==v['checkout']==i['checkout']==PARENT and a['apk_sha256']==v['apk_sha256']=='d096d40725ae0f3868a96944a970111a7a8fb88a7ee536bf08a261bc5cd346d2' and v['verified'] is True and a['apk_signature_verified'] is True and a['apk_signer_sha256']==SIGNER and a['all_reviewed_feature_proofs_verified'] is True and len(a['verified_feature_gate_ids'])==17 and i['native_link_sha256']==v['native_sha256']==NATIVE and i['unstripped_sha256']==UNSTRIPPED and i['source_inventory_sha256']==SOURCE,'prior actual signed Fast native/signature lineage')
 return m,ev,sy
def apply(src,data,inventory,b,exact_patch):
 m,ev,sy=admit(data);need(inventory==j(data/'prior-2150-source-postimages.json'),'actual stock 2150 prior source replay differs')
 for n,r in m['files'].items():
  p=b.safe(src,n);need(p.is_file() and not p.is_symlink() and sha(p)==r['pre_sha256'] and stat.S_IMODE(p.stat().st_mode)==r['mode'],'Fast exact preimage '+n)
 exact_patch(src,data/'fast-confident-ui.patch')
 for n,r in m['files'].items():
  p=b.safe(src,n);need(p.is_file() and not p.is_symlink() and sha(p)==r['post_sha256'],'Fast exact postimage content mismatch '+n)
  # git apply rewrites ordinary modes according to the worker umask.
  if stat.S_IMODE(p.stat().st_mode)!=r['mode']:p.chmod(r['mode'])
  need(stat.S_IMODE(p.stat().st_mode)==r['mode'] and sha(p)==r['post_sha256'],'Fast exact restored postimage mode/content mismatch '+n)
 return [[n,m['files'][n]['post_sha256'] if n in m['files'] else h,mode] for n,h,mode in inventory],m['files']
def plan(src,out,env,gn_desc,single,data,report):
 m,ev,sy=admit(data);prefix='//out/'+out.name+'/';groups={};art=report/'fast-ui-graph';art.mkdir()
 for n,rows in ev.items():
  for row in rows:
   label=row['label'];rec=groups.setdefault(label,{'paths':[],'outputs':sorted(row['actual_owner_output_bytes'])})
   need(rec['outputs']==sorted(row['actual_owner_output_bytes']),'prior compiled owner roster inconsistent');rec['paths'].append(n)
 need(len(groups)==10,'wrong exact Fast owner count')
 for label,rec in groups.items():
  d=single(gn_desc(src,out,env,label,art),label);kind='java' if label.endswith('__compile_java') else 'resource'
  script='//build/android/gyp/compile_java.py' if kind=='java' else '//build/android/gyp/prepare_resources.py'
  inputs=set(d.get('sources',[])+d.get('inputs',[]));outs=d['outputs'];need(d['type']=='action' and d['script']==script and all('//'+n in inputs for n in rec['paths']) and all(x.startswith(prefix) for x in outs) and sorted(x.removeprefix(prefix) for x in outs)==rec['outputs'],'actual Fast GN owner inputs/outputs differ '+label)
  rec.update(kind=kind,script=script,descriptor_sha256=canon(d),targets=[x for x in rec['outputs'] if x.endswith('.javac.jar' if kind=='java' else ('.resources.zip','_R.txt'))])
  need(len(rec['targets'])==(1 if kind=='java' else 2),'actual Fast primary owner targets differ')
 result={'schema':'sandium-fast-ui-current-owner-plan-v1','files':sorted(m['files']),'owners':groups,'all_current_sources_bound_to_exact_reviewed_owners':True}
 write(report/'fast-ui-owner-plan.json',result);return result
def symbols(n,raw):
 need(b'<!DOCTYPE' not in raw and b'<!ENTITY' not in raw,'invalid resource XML');e=ET.fromstring(raw);kind=n.split('/res/',1)[1].split('/')[0].split('-')[0];keys=set()
 if kind=='values':
  for child in e:
   name=child.attrib.get('name');typ=child.attrib.get('type') if child.tag=='item' else child.tag
   if typ in ('string-array','integer-array'):typ='array'
   need(name and typ,'invalid named resource');keys.add(typ+'/'+name)
 else:keys.add(kind+'/'+Path(n).stem)
 keys|={'id/'+x.decode() for x in re.findall(rb'@\+id/([A-Za-z0-9_]+)',raw)};return keys
def owner_action_name(label):
 return '__'+label.removeprefix('//').replace('/','_').replace(':','_')+'___build_toolchain_android_android_clang_arm64__rule'
def owner_witness(r,label,d):
 outs=r.get('outputs')
 need(isinstance(outs,list) and all(isinstance(x,str) for x in outs) and len(outs)==len(set(outs)) and sorted(outs)==d['outputs'] and r.get('gn_target','').removeprefix('//').split('(',1)[0]==label.removeprefix('//') and r.get('action')==owner_action_name(label) and isinstance(r.get('cmdhash'),str) and re.fullmatch(r'[A-Za-z0-9+/]{43}=',r['cmdhash']) and isinstance(r.get('step_id'),str) and re.fullmatch(r'[0-9a-f-]{36}',r['step_id']) and r.get('no_exec') is not True and not any(r.get(k) is True for k in ('err','scandeps_err','deps_log_err')),'actual Fast owner witness identity/error '+label)
 remote=r.get('is_remote') is True or r.get('cached') is True
 if r.get('is_local') is True:
  # Actual #2179 and #2150 prove 7 local javac and 3 local resource-prepare
  # actions, whose rule is null (GN action), not android/compile_java.
  kind=d['kind'];script=d['script'];rule='android/compile_java' if kind=='java' else None
  need((kind,script) in (('java','//build/android/gyp/compile_java.py'),('resource','//build/android/gyp/prepare_resources.py')) and not remote and r.get('rule')==rule and r.get('exec_nanos',0)>0 and r.get('run_nanos',0)>0 and r.get('action_end_nanos',0)>r.get('action_start_nanos',0)>0,'actual Fast local producer type/timing invalid '+label)
  spans=r.get('spans',[]);step='step:../../'+script.removeprefix('//')
  need(any(x.get('name')==step and x.get('duration_ns',0)>0 for x in spans if isinstance(x,dict)) and any(x.get('name')=='exec-local-run' and x.get('duration_ns',0)>0 for x in spans if isinstance(x,dict)),'actual Fast local producer script/execution span invalid '+label)
 else:
  need(remote and re.fullmatch(r'[0-9a-f]{64}/[0-9]+',r.get('digest') or ''),'actual Fast remote/cache owner witness invalid '+label)
 return True
def safe_owner_summary(r,label,d):
 # Only known exact producer metadata, booleans and timing; never raw command,
 # input paths, environment, unadmitted Java/DEX bytes, or arbitrary log text.
 spans=r.get('spans',[]);step='step:../../'+d['script'].removeprefix('//')
 flags={k:r.get(k) is True for k in ('is_local','is_remote','cached','no_exec','err','scandeps_err','deps_log_err')}
 timing={k:r.get(k) if type(r.get(k)) is int else None for k in ('exec_nanos','run_nanos','action_end_nanos','action_start_nanos')}
 return {'expected_label':label,'expected_script':d['script'],'expected_kind':d['kind'],'expected_action':owner_action_name(label),'actual_action_matches':r.get('action')==owner_action_name(label),'actual_target_matches':isinstance(r.get('gn_target'),str) and r['gn_target'].removeprefix('//').split('(',1)[0]==label.removeprefix('//'),'actual_rule':r.get('rule') if r.get('rule') in (None,'android/compile_java') else 'other','actual_outputs_exact':isinstance(r.get('outputs'),list) and all(isinstance(x,str) for x in r['outputs']) and sorted(r['outputs'])==d['outputs'],'actual_output_count':len(r['outputs']) if isinstance(r.get('outputs'),list) else None,'actual_cmdhash':r.get('cmdhash') if isinstance(r.get('cmdhash'),str) and re.fullmatch(r'[A-Za-z0-9+/]{43}=',r['cmdhash']) else None,'actual_digest':r.get('digest') if isinstance(r.get('digest'),str) and re.fullmatch(r'[0-9a-f]{64}/[0-9]+',r['digest']) else None,'actual_step_id':r.get('step_id') if isinstance(r.get('step_id'),str) and re.fullmatch(r'[0-9a-f-]{36}',r['step_id']) else None,'flags':flags,'timing':timing,'script_span_nanos':[x['duration_ns'] for x in spans if isinstance(x,dict) and x.get('name')==step and type(x.get('duration_ns')) is int],'exec_local_run_nanos':[x['duration_ns'] for x in spans if isinstance(x,dict) and x.get('name')=='exec-local-run' and type(x.get('duration_ns')) is int]}
def verify_owner_metrics(owners,metrics,out=None,b=None,report=None):
 candidates={label:[] for label in owners};w={};summaries={label:[] for label in owners}
 for mp in metrics:
  for l in mp.open():
   if not l.strip():continue
   r=json.loads(l);outs=r.get('outputs')
   if not isinstance(outs,list) or not all(isinstance(x,str) for x in outs):continue
   for label,d in owners.items():
    if not set(outs)&set(d['outputs']):continue
    summaries[label].append(safe_owner_summary(r,label,d))
    if r.get('no_exec') is not True:candidates[label].append(r)
 if report is not None:
  evidence={}
  for label,d in owners.items():
   evidence[label]={}
   for n in d['outputs']:
    p=b.safe(out,n)
    evidence[label][n]={'ordinary_file':p.is_file() and not p.is_symlink()}
    if evidence[label][n]['ordinary_file']:evidence[label][n].update(bytes=p.stat().st_size,sha256=sha(p))
  write(report/'fast-ui-owner-witness-summary.json',{'schema':'sandium-fast-ui-sanitized-owner-witness-v1','actual_raw_metrics_sha256':{p.name:sha(p) for p in metrics},'observed_owner_rows':summaries,'physical_owner_output_metadata':evidence,'owner_admission_not_yet_decided':True,'contains_raw_commands_inputs_or_binary_bytes':False})
 for label,d in owners.items():
  need(len(candidates[label])==1,'missing or duplicate actual Fast owner materialization '+label);r=candidates[label][0];owner_witness(r,label,d)
  if out is not None:
   need(all(b.safe(out,n).is_file() and not b.safe(out,n).is_symlink() for n in d['outputs']),'actual Fast owner output missing or unsafe '+label)
  w[label]={k:r.get(k) for k in ('step_id','gn_target','cmdhash','digest','is_remote','cached','is_local','outputs')}
 return w
def verify_owners(src,out,plan,metrics,data,b,report):
 m,ev,sy=admit(data);owners=plan['owners'];proofs={}
 w=verify_owner_metrics(owners,metrics,out,b,report)
 for n,rows in ev.items():
  proofs[n]=[]
  for x in rows:
   label=x['label'];f={q:{'sha256':sha(b.safe(out,q)),'bytes':b.safe(out,q).stat().st_size} for q in owners[label]['outputs']}
   if n.endswith('.java'):
    jar=x['actual_jar'];klass=x['actual_class']
    with zipfile.ZipFile(b.safe(out,jar)) as z:
     names=z.namelist();need(len(names)==len(set(names)) and klass in names and z.read(klass).startswith(b'\xca\xfe\xba\xbe'),'actual Fast class absent '+n);k={'actual_class':klass,'class_sha256':hashlib.sha256(z.read(klass)).hexdigest()}
   else:
    rtxt=x['actual_rtxt'];rz=x['actual_resource_zip'];keys=symbols(n,(src/n).read_bytes());actual={q[1]+'/'+q[2] for l in b.safe(out,rtxt).read_text().splitlines() if len(q:=l.split())>=3 and q[0] in ('int','int[]')};need(keys<=actual,'actual Fast resource symbols absent '+n)
    with zipfile.ZipFile(b.safe(out,rz)) as z:need(len(z.namelist())==len(set(z.namelist())) and z.namelist(),'actual Fast resources zip invalid')
    k={'actual_resource_symbols':sorted(keys)}
   proofs[n].append({'label':label,'actual_owner_output_bytes':f,**k})
 z={'schema':'sandium-fast-ui-current-compiled-output-proof-v1','actual_current_owner_witnesses':w,'actual_source_output_proofs':proofs,'actual_all_29_source_owner_outputs_verified':True,'actual_raw_metrics_sha256':{p.name:sha(p) for p in metrics}}
 write(report/'fast-ui-current-output-proof.json',z);return z
