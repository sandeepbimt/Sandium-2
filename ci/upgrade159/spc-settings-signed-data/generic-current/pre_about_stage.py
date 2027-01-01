"""Exact pre-About target and resource byte preservation for one final R8 route."""
from pathlib import Path
import hashlib,json,subprocess,tempfile,zipfile,shutil,re
OLD_PROOF='90a5e8e6f02cea6690949573fd04b8dce84488a3b28eda59004764ba1116f1ba'
JAR='obj/chrome/android/chrome_java.javac.jar';ZIP='obj/chrome/android/chrome_app_java_resources.resources.zip';RTXT='gen/chrome/android/chrome_app_java_resources_R.txt';INFO=ZIP+'.info'
ABOUT='chrome/android/java/res/xml/about_chrome_preferences.xml';FLAT='xml_about_chrome_preferences.xml.flat'
ROOTS={ZIP:{'action':'__chrome_android_chrome_app_java_resources__prepare___build_toolchain_android_android_clang_arm64__rule','rule':None,'gn_target':'chrome/android:chrome_app_java_resources__prepare','cmdhash':'ryH6Nf5lvjYjoSjizUYkf7FJWINjXhXjkbuoiePd3G4=','outputs':[ZIP,INFO,RTXT]},JAR:{'action':'__chrome_android_chrome_java__compile_java___build_toolchain_android_android_clang_arm64__rule','rule':'android/compile_java','gn_target':'chrome/android:chrome_java__compile_java','cmdhash':'9ajXKPCu8Xlm8aeliUKUIKEuqK5EazlmUucLQpHRh70=','outputs':[JAR,JAR+'.info','obj/chrome/android/chrome_java.compliment.jar']}}
TARGETS={JAR,ZIP,RTXT,'gen/jni_headers/chrome/android/chrome_jni_headers/RawsProtectionCopy_jni.h','gen/jni_headers/chrome/android/chrome_jni_headers/RawSAdRuleBackupSettings_jni.h','gen/chrome/android/chrome_jni_headers.srcjar','gen/chrome/android/chrome_jni_headers_placeholder.srcjar'}
def need(v,msg):
 if not v:raise ValueError(msg)
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def j(p):return json.loads(Path(p).read_bytes())
def write(p,v):
 p=Path(p);need(not p.exists() and not p.is_symlink(),'stale pre-About proof');p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def closure(src,out,ninja,graph,dex,required_native):
 src=Path(src);out=Path(out);prefix='//out/'+out.name+'/'
 targets={graph[k].removeprefix(prefix) for k in ('java_jar','resources_zip','rtxt','jni_header','master_jni_header')}|{n.removeprefix(prefix) for n in graph['jni_srcjars']};need(targets==TARGETS,'actual pre-About target roster changed')
 r8={n.removeprefix(prefix) for n in dex['outputs']};need(not targets&r8 and len(required_native)==39724,'actual pre-About targets include R8/native scope mismatch')
 rows={};
 for n in sorted(targets):
  with tempfile.TemporaryFile() as f:
   subprocess.run([str(ninja),'-C',str(out),'-t','inputs',n],cwd=src,stdout=f,check=True,timeout=180);need(0<f.tell()<=256*1024**2,'actual bounded pre-target closure');f.seek(0);h=hashlib.sha256();count=0
   for line in f:
    h.update(line);count+=1;rel=line.decode('utf-8',errors='strict').rstrip('\r\n');norm=rel.removeprefix('//out/'+out.name+'/');need(norm not in r8 and not norm.endswith(('.apk','.idsig','.r8dex.jar')),'pre-About target unexpectedly depends on final R8/APK/signing')
   rows[n]={'input_graph_sha256':h.hexdigest(),'rows':count}
 srcs=out/'gen/chrome/android/chrome_app_java_resources.res.sources';need(sha(srcs)=='a58e41fe78366465013d304a070bcdf7252e28a834476b1842eb68ea8ed533c6' and srcs.read_text().splitlines().count('../../'+ABOUT)==1,'actual exact resource source does not include About once')
 return {'schema':'sandium-pre-about-target-closure-v1','exact_targets':sorted(targets),'actual_input_graphs':rows,'about_source_member':ABOUT,'no_final_r8_apk_sign_inputs':True}
def raw_pre(metrics,required,dex):
 required=set(required);r8={n.removeprefix('//out/SandiumM159Full/') for n in dex['outputs']};rows={};witness={};incomplete=[]
 for p in metrics:
  p=Path(p);count=0
  with p.open() as f:
   for l in f:
    if not l.strip():continue
    a=json.loads(l);count+=1;o=a.get('outputs')
    if not isinstance(o,list):continue
    if not a.get('no_exec'):need(not set(o)&(required|r8),'pre-About raw unexpected native/final R8 action')
    for n in (JAR,ZIP):
     if n not in o or a.get('no_exec'):continue
     need(not any(a.get(k) is True for k in ('err','scandeps_err','deps_log_err')) and a.get('step_id') and all(a.get(k)==v for k,v in ROOTS[n].items()),'wrong exact current pre-target root identity')
     if not (a.get('is_local') is True and a.get('is_remote') is not True and a.get('cached') is not True and a.get('exec_nanos',0)>0 and a.get('run_nanos',0)>0 and a.get('action_end_nanos',0)>a.get('action_start_nanos',0)>0 and any(q.get('name')=='exec-local-run' and q.get('duration_ns',0)>0 for q in a.get('spans',[]) if isinstance(q,dict))):
      incomplete.append({'output':n,'step_id':a['step_id']});continue
     need(n not in witness,'duplicate actual completed pre-target root')
     witness[n]={k:a.get(k) for k in ('step_id','action','rule','gn_target','cmdhash','digest','outputs','is_remote','cached','is_local','inputs')}
  rows[p.name]={'sha256':sha(p),'rows':count}
 return {'schema':'sandium-pre-about-raw-v1','actual_root_witnesses':witness,'incomplete_root_rows_not_counted':incomplete,'actual_raw_metrics':rows,'actual_native_or_r8_materializations':0}
def capture_pre(out,private,report,proof,raw,closure_proof,identity):
 out=Path(out);private=Path(private);report=Path(report);need(not private.exists() and not private.is_symlink(),'stale pre-About private capture');private.mkdir(parents=True)
 need(set(raw['actual_root_witnesses'])=={JAR,ZIP} and raw['actual_native_or_r8_materializations']==0,'actual pre-About Java/resource roots not both materialized')
 files={}
 for n,key in ((JAR,'java_jar_sha256'),(ZIP,'resource_zip_sha256'),(INFO,'resource_info_sha256'),(RTXT,'r_text_sha256')):
  f=out/n;need(f.is_file() and not f.is_symlink() and 0<f.stat().st_size<=512*1024**2 and sha(f)==proof[key],'actual pre-About compile output binding '+n);q=private/'outputs'/n;q.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(f,q);need(sha(q)==proof[key],'private pre-About copy drift');files[n]={'sha256':sha(q),'bytes':q.stat().st_size}
 r={'schema':'sandium-pre-about-private-capture-v1',**identity,'files':files,'actual_java_resource_proof':proof,'actual_pre_target_raw':raw,'actual_target_closure':closure_proof,'old_output_equivalence_verified':False,'final_r8_attempted':False,'signing_attempted':False}
 write(private/'pre-about-capture-receipt.json',r);write(report/'pre-about-capture-receipt.json',r);return r

def verify_pre(private,expected_identity,old_proof):
 private=Path(private);need(sha(old_proof)==OLD_PROOF,'wrong exact admitted pre-About Java/resource proof');r=j(private/'pre-about-capture-receipt.json');need(r['schema']=='sandium-pre-about-private-capture-v1' and all(r[k]==v for k,v in expected_identity.items()) and r['actual_java_resource_proof']==j(old_proof) and r['old_output_equivalence_verified'] is False and r['final_r8_attempted'] is False and r['signing_attempted'] is False and set(r['files'])=={JAR,ZIP,INFO,RTXT},'actual pre-About outputs not exact prior proof')
 for n,v in r['files'].items():
  f=private/'outputs'/n;need(f.is_file() and not f.is_symlink() and f.stat().st_size==v['bytes'] and sha(f)==v['sha256'],'actual pre-About capture bytes drift '+n)
 return r

def zip_inventory(p):
 with zipfile.ZipFile(p) as z:
  rows={}
  for a in z.infolist():
   need(a.filename not in rows and not a.filename.startswith('/') and '..' not in Path(a.filename).parts,'unsafe/duplicate resource ZIP entry');rows[a.filename]={'bytes':a.file_size,'sha256':hashlib.sha256(z.read(a)).hexdigest()}
  return rows

def verify_after(private,out,pre,post):
 private=Path(private);out=Path(out);before=pre['actual_java_resource_proof'];need(set(before)==set(post) and all(before[k]==post[k] for k in before if k!='resource_zip_sha256'),'actual About change modified Java classes/symbols/resource info')
 a=zip_inventory(private/'outputs'/ZIP);b=zip_inventory(out/ZIP);need(set(a)==set(b),'actual About resource ZIP entry roster changed');changed={n for n in a if a[n]!=b[n]};match={n for n in a if Path(n).name==FLAT};need(len(match)==1 and changed==match,'actual resource ZIP delta is not exactly one About compiled flat');need(post['resource_zip_sha256']==sha(out/ZIP) and before['resource_zip_sha256']==sha(private/'outputs'/ZIP),'actual resource ZIP hash binding')
 return {'schema':'sandium-exact-pre-post-about-resource-zip-v1','before_zip_sha256':before['resource_zip_sha256'],'after_zip_sha256':post['resource_zip_sha256'],'entries':len(a),'changed_entries':sorted(changed),'all_other_payload_entries_byte_identical':True,'all_other_java_resource_proof_fields_identical':True,'physical_about_flat_path_verified':True,'final_named_resource_and_original17_required':True}
