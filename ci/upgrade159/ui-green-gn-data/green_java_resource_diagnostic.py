"""Current exact Java/UI resource compile diagnostic; no native .o/link, R8, APK, signing."""
import hashlib,json,re,subprocess,tempfile,time,zipfile,xml.etree.ElementTree as ET
from pathlib import Path

def need(x,m):
 if not x:raise ValueError(m)
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def canon(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def write(p,v):Path(p).write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def sourcesymbols(n,raw):
 need(b'<!DOCTYPE' not in raw and b'<!ENTITY' not in raw and '/res/' in n,'unexpected resource source XML');e=ET.fromstring(raw);kind=n.split('/res/',1)[1].split('/')[0].split('-')[0];keys=set()
 if kind=='values':
  need(e.tag=='resources','not actual values XML')
  for child in e:
   name=child.attrib.get('name');typ=child.attrib.get('type') if child.tag=='item' else child.tag
   if typ in ('string-array','integer-array'):typ='array'
   need(name and typ and re.fullmatch(r'[A-Za-z0-9_]+',name) and re.fullmatch(r'[A-Za-z0-9_-]+',typ),'unclassified resource source symbol');keys.add(typ+'/'+name)
 else:keys.add(kind+'/'+Path(n).stem)
 keys|={'id/'+x.decode() for x in re.findall(rb'@\+id/([A-Za-z0-9_]+)',raw)};return sorted(keys)
def safeout(out,n):
 need(re.fullmatch(r'[A-Za-z0-9_./+-]+',n) and not n.startswith('/') and '..' not in Path(n).parts and Path(n).as_posix()==n,'unsafe exact Java target path');p=out/n;need(p.resolve().is_relative_to(out) and not p.is_symlink(),'Java target escapes output');return p

def plan(src,out,gn,ninja,env,m,gen,dex,reach,report,deadline):
 src=Path(src);out=Path(out);report=Path(report);prefix='//out/'+out.name+'/';sources=sorted(n for n in m['files'] if n.endswith(('.java','.xml')));need(len(sources)==35 and len([n for n in sources if n.endswith('.java')])==21,'wrong exact current diagnostic Java/XML source roster')
 p=subprocess.run([str(gn),'refs',str(out)]+['//'+n for n in sources],cwd=src,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120);need(p.returncode==0 and 0<len(p.stdout)<=4*1024**2 and len(p.stderr)<=1024**2,'actual Java/XML GN refs failed');labels=sorted(x.strip() for x in p.stdout.decode().splitlines() if x.strip());need(len(labels)==len(set(labels)) and all(x.startswith('//') and ':' in x for x in labels) and len(labels)<=256,'wrong actual Java/XML GN refs union');selected=[x for x in labels if '(' not in x and (x.endswith('__compile_java') or x.endswith('__prepare'))];need(0<len(selected)<=48 and not any('__create' in x or 'signing' in x.lower() for x in selected),'actual Java/XML exact owner labels exceed safe bound');desc={};errors=[]
 for label in selected:
  budget=min(45,int(deadline-time.monotonic())-120)
  if budget<2:errors.append(label);continue
  try:
   r=subprocess.run([str(gn),'desc',str(out),label,'--format=json'],cwd=src,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=budget);need(r.returncode==0 and 0<len(r.stdout)<=64*1024**2,'actual source owner desc failed');obj=json.loads(r.stdout);need(len(obj)==1,'ambiguous actual source owner descriptor');k,v=next(iter(obj.items()));need(k==label and v['type']=='action' and v.get('script') in ('//build/android/gyp/compile_java.py','//build/android/gyp/prepare_resources.py'),'unexpected actual owner descriptor type/script');desc[label]=v
  except (ValueError,subprocess.TimeoutExpired,KeyError) as e:errors.append(label)
 owners={n:[] for n in sources};required={};all_outputs=set()
 for label,d in desc.items():
  paths=set(d.get('sources',[])+d.get('inputs',[]));owned=[n for n in sources if '//'+n in paths];outs=d.get('outputs',[]);need(outs and all(x.startswith(prefix) for x in outs),'noncanonical owner outputs');norm=[x.removeprefix(prefix) for x in outs];need(len(norm)==len(set(norm)),'duplicate actual owner outputs');kind='java' if d['script'].endswith('compile_java.py') else 'resource'
  relevant=[n for n in owned if n.endswith('.java' if kind=='java' else '.xml')]
  if not relevant:continue
  wanted=[x for x in norm if x.endswith('.javac.jar')] if kind=='java' else [x for x in norm if x.endswith('.resources.zip') or x.endswith('_R.txt')]
  need((len(wanted)==1 if kind=='java' else len(wanted)==2 and sum(x.endswith('_R.txt') for x in wanted)==1),'actual owner output roster ambiguous '+label)
  required[label]={'script':d['script'],'kind':kind,'actual_descriptor_sha256':canon(d),'actual_outputs':sorted(norm),'actual_output_roster_sha256':canon(sorted(norm)),'actual_requested_targets':sorted(wanted)};all_outputs.update(norm)
  for n in relevant:owners[n].append({'label':label,'targets':sorted(wanted)})
 targets={x for d in required.values() for x in d['actual_requested_targets']};targets|={gen[k].removeprefix(prefix) for k in ('java_jar','resources_zip','rtxt')};targets|={n.removeprefix(prefix) for n in gen['jni_srcjars']};targets|={gen[k].removeprefix(prefix) for k in ('jni_header','master_jni_header')}
 result={'schema':'sandium-green-current-java-resource-diagnostic-plan-v1','actual_sources':sources,'actual_source_refs_union':labels,'actual_source_refs_sha256':hashlib.sha256(p.stdout).hexdigest(),'actual_exact_owner_descriptor_failures':errors,'actual_per_source_owners':owners,'actual_owner_producers':required,'actual_owner_required_outputs':sorted(all_outputs),'actual_targets':sorted(targets),'actual_current_all_source_owners_resolved':not errors and all(owners.values()),'native_link_R8_APK_requested':False,'signing_attempted':False};write(report/'java-diagnostic-plan.json',result);need(result['actual_current_all_source_owners_resolved'] and len(targets)<=80,'actual Java/XML source owners unresolved; plan retained')
 forbidden=set(reach)|{n.removeprefix(prefix) for n in gen['native_output']+dex['outputs']}
 with tempfile.TemporaryFile() as f:
  subprocess.run([str(ninja),'-C',str(out),'-t','inputs']+sorted(targets),cwd=src,stdout=f,stderr=subprocess.PIPE,timeout=180,check=True);need(0<f.tell()<=256*1024**2,'actual Java input union bound');f.seek(0);raw=f.read();inputs=raw.decode('utf-8','strict').splitlines()
 norm_inputs={x.removeprefix(prefix) for x in inputs};need(not norm_inputs&forbidden and not any(x.endswith(('.apk','.idsig','.r8dex.jar')) for x in norm_inputs),'actual Java target requires production native object/link/R8/APK');need(all(not safeout(out,n).exists() for n in targets|all_outputs),'fresh Java requested output already present')
 result.update(actual_static_target_input_sha256=hashlib.sha256(raw).hexdigest(),actual_static_target_input_rows=len(inputs),actual_native_link_R8_APK_inputs_excluded=True,actual_fresh_owner_outputs_absent=True);write(report/'java-diagnostic-plan.json',result);return result

def verify_outputs(src,out,plan,metrics,gen,dex,reach,exitcode):
 src=Path(src);out=Path(out);prefix='//out/'+out.name+'/';forbidden=set(reach)|{n.removeprefix(prefix) for n in gen['native_output']+dex['outputs']};owners=plan['actual_owner_producers'];w={};errors=[];forbid=[];dup=[];rows=0
 for path in metrics:
  need(Path(path).is_file() and 0<Path(path).stat().st_size<=512*1024**2,'actual Java compiler raw metrics missing')
  for line in Path(path).open():
   if not line.strip():continue
   a=json.loads(line);rows+=1
   if not a.get('step_id'):continue
   if any(a.get(k) is True for k in ('err','scandeps_err','deps_log_err')):errors.append({'step_id':a['step_id'],'action':a.get('action'),'rule':a.get('rule')})
   outs=a.get('outputs',[])
   if a.get('no_exec') is True or not isinstance(outs,list):continue
   if set(outs)&forbidden or any(x.endswith(('.apk','.idsig','.r8dex.jar')) for x in outs):forbid.append(a['step_id'])
   hits=[k for k,d in owners.items() if set(d['actual_requested_targets'])&set(outs)]
   for label in hits:
    d=owners[label];valid=not any(a.get(k) is True for k in ('err','scandeps_err','deps_log_err')) and a.get('gn_target','').removeprefix('//').split('(',1)[0]==label.removeprefix('//') and len(outs)==len(set(outs)) and sorted(outs)==d['actual_outputs'] and bool(a.get('cmdhash'))
    remote=a.get('is_remote') is True or a.get('cached') is True;local=a.get('is_local') is True
    if local:
     valid=valid and not remote and a.get('rule')==('android/compile_java' if d['kind']=='java' else None) and a.get('exec_nanos',0)>0 and a.get('run_nanos',0)>0 and a.get('action_end_nanos',0)>a.get('action_start_nanos',0)>0 and any(x.get('name')=='exec-local-run' and x.get('duration_ns',0)>0 for x in a.get('spans',[]) if isinstance(x,dict))
    else:valid=valid and remote and isinstance(a.get('digest'),str) and bool(re.fullmatch(r'[0-9a-f]{64}/[0-9]+',a['digest']))
    if label in w:dup.append(label)
    else:w[label]={k:a.get(k) for k in ('step_id','action','rule','gn_target','cmdhash','digest','is_remote','cached','is_local','inputs','outputs')};w[label]['actual_owner_witness_valid']=bool(valid)
 proofs={};missing=[];file_cache={};zip_cache={};rt_cache={}
 for n,entries in plan['actual_per_source_owners'].items():
  proofs[n]=[]
  for e in entries:
   label=e['label'];d=owners[label];files={}
   try:
    for x in d['actual_outputs']:
     q=safeout(out,x);need(q.is_file(),'actual owner output missing '+x)
     if x not in file_cache:file_cache[x]={'sha256':sha(q),'bytes':q.stat().st_size}
     files[x]=file_cache[x]
    if n.endswith('.java'):
     jar=e['targets'][0];source=(src/n).read_text();pkg=re.search(r'^\s*package\s+([\w.]+);',source,re.M);need(pkg is not None,'missing actual Java package');klass=pkg[1].replace('.','/')+'/'+Path(n).stem+'.class'
     with zipfile.ZipFile(out/jar) as z:
      members=z.namelist();need(len(members)==len(set(members)) and klass in members,'actual class missing '+n);raw=z.read(klass);need(raw.startswith(b'\xca\xfe\xba\xbe'),'invalid class byte magic')
     q={'actual_class':klass,'actual_class_sha256':hashlib.sha256(raw).hexdigest(),'actual_jar':jar}
    else:
     zipn=next(x for x in e['targets'] if x.endswith('.resources.zip'));rt=next(x for x in e['targets'] if x.endswith('_R.txt'));keys=sourcesymbols(n,(src/n).read_bytes());found=rt_cache.setdefault(rt,{x[1]+'/'+x[2] for l in (out/rt).read_text().splitlines() if len(x:=l.split())>=3 and x[0] in ('int','int[]')});need(set(keys)<=found,'missing actual compiled resource symbols '+repr(sorted(set(keys)-found)))
     if zipn not in zip_cache:
      with zipfile.ZipFile(out/zipn) as z:members=z.namelist();need(len(members)==len(set(members)) and bool(members),'actual resources ZIP invalid');zip_cache[zipn]=len(members)
     q={'actual_resource_symbols':keys,'actual_rtxt':rt,'actual_resource_zip':zipn,'actual_resource_zip_entries':zip_cache[zipn]}
    proofs[n].append({'label':label,'actual_owner_output_bytes':files,**q})
   except (ValueError,OSError,StopIteration,zipfile.BadZipFile) as exc:missing.append({'source':n,'label':label,'error':str(exc)[:300]})
 bad=sorted(k for k,v in w.items() if not v['actual_owner_witness_valid']);complete=exitcode==0 and not(errors or forbid or dup or bad or missing) and set(w)==set(owners) and all(len(proofs[n])==len(plan['actual_per_source_owners'][n]) for n in proofs)
 return {'schema':'sandium-green-current-java-resource-diagnostic-proof-v1','actual_compiler_exit':exitcode,'actual_raw_metrics_sha256':{Path(p).name:sha(p) for p in metrics},'actual_raw_metric_rows':rows,'actual_owner_witnesses':w,'actual_current_source_output_proofs':proofs,'actual_failed_actions':errors,'actual_forbidden_materializations':forbid,'actual_duplicate_owner_witnesses':dup,'actual_invalid_owner_witnesses':bad,'actual_missing_or_invalid_source_outputs':missing,'actual_current_java_resource_diagnostic_pass':complete,'actual_native_link_R8_APK_verified':False,'signing_attempted':False,'Green_runtime_verified':False}
