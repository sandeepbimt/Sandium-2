"""Compatible Fast edits on an authenticated, actual zero-action current seed.
Exact reviewed existing Java/XML and one embedded renderer body only. No Full
fallback, no historical APK comparison, no changes to stock signing.
"""
from pathlib import Path
import hashlib,json,os,re,stat,subprocess
RENDERER='chrome/renderer/chrome_render_frame_observer.cc'
OWNER='obj/chrome/renderer/renderer/chrome_render_frame_observer.o'
RAW=re.compile(rb'R"SANDIUMCLEANJS\((.*?)\)SANDIUMCLEANJS"',re.S)
SIGNER='32a2fc74d731105859e5a85df16d95f102d85b22099b8064c5d8915c61dad1e0'
ART_SOURCES={'chrome/android/sandium_art_profile_derivation.json':'equivalence-report.json','chrome/android/sandium_art_profile_derived.txt':'derived-profile.txt','chrome/android/sandium_art_profile_derived_exact_dex.json':'derived-exact-dex.json'}
def need(ok,msg):
 if not ok:raise ValueError(msg)
def sha(p):
 p=Path(p);need(p.is_file() and not p.is_symlink(),'wrong regular source/output '+str(p.name))
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def h(raw):return hashlib.sha256(raw).hexdigest()
def j(p):return json.loads(Path(p).read_bytes())
def canonical(v):return h((json.dumps(v,sort_keys=True,indent=2)+'\n').encode())
def write(p,v):p=Path(p);need(not p.exists(),'stale current Fast report');p.write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def safe_path(n):
 p=Path(n);return isinstance(n,str) and p.as_posix()==n and not p.is_absolute() and '..' not in p.parts and '\\' not in n and '\n' not in n and '\r' not in n and '\0' not in n
def valid_file(n):return safe_path(n) and (n==RENDERER or n.endswith(('.java','.xml')))
def plan(manifest,rows):
 need(manifest['schema']=='sandium-compatible-current-fast-delta-v1' and manifest['actual_seed_final_source_inventory_sha256']==canonical(rows),'wrong exact independently verified seed final source inventory')
 table={n:(x,mode) for n,x,mode in rows};need(len(table)==len(rows),'duplicate actual source inventory')
 scopes=set();native=False;java=False
 layers=manifest['layers'];literal=manifest.get('renderer_literal');need(isinstance(layers,list) and 0<=len(layers)<=8 and (layers or literal),'wrong exact reviewed delta layer count')
 for layer in layers:
  files=layer['files'];need(files and len(files)<=40 and isinstance(layer['patch'],str) and Path(layer['patch']).name==layer['patch'] and layer['patch'].endswith('.patch'),'wrong explicit reviewed patch scope')
  for n,r in files.items():
   need(valid_file(n) and n not in ART_SOURCES and n!='chrome/android/java/res/xml/about_chrome_preferences.xml' and n in table and table[n]==(r['pre_sha256'],r['mode']) and r['mode'] in (384,420,436) and re.fullmatch('[0-9a-f]{64}',r['post_sha256']) and r['pre_sha256']!=r['post_sha256'],'incompatible exact Fast source scope/preimage '+n)
   if n==RENDERER:
    need(not native and set(r)=={'pre_sha256','post_sha256','mode','old_js_sha256','new_js_sha256'} and all(re.fullmatch('[0-9a-f]{64}',r[k]) for k in ('old_js_sha256','new_js_sha256')),'renderer delta must be a single reviewed raw JS body transform');native=True
   else:
    need(set(r)=={'pre_sha256','post_sha256','mode'},'unexpected Java/XML source metadata');java=True
   table[n]=(r['post_sha256'],r['mode']);scopes.add(n)
 if literal:
  need(not native and literal['path']==RENDERER and set(literal)=={'path','pre_sha256','mode','old_js_sha256','new_js_sha256','new_js_file','expected_post_sha256'} and table.get(RENDERER)==(literal['pre_sha256'],literal['mode']) and literal['mode'] in (384,420,436) and all(re.fullmatch('[0-9a-f]{64}',literal[k]) for k in ('old_js_sha256','new_js_sha256')) and literal['old_js_sha256']!=literal['new_js_sha256'] and safe_path(literal['new_js_file']) and Path(literal['new_js_file']).name==literal['new_js_file'] and (literal['expected_post_sha256'] is None or re.fullmatch('[0-9a-f]{64}',literal['expected_post_sha256'])),'wrong exact reviewed raw renderer materialization')
  native=True;scopes.add(RENDERER)
 need(scopes and len(scopes)<=40,'wrong combined compatible Fast scope')
 return [[n,*table[n]] for n,x,mode in rows],sorted(scopes),java,native
def verify_renderer(before,after,record):
 a=list(RAW.finditer(before));b=list(RAW.finditer(after));need(len(a)==len(b)==1 and h(a[0].group(1))==record['old_js_sha256'] and h(b[0].group(1))==record['new_js_sha256'] and before[:a[0].start(1)]+before[a[0].end(1):]==after[:b[0].start(1)]+after[b[0].end(1):],'only exact embedded renderer JS body may change on Fast')
def apply(src,rows,data,b,exact_patch,report):
 data=Path(data);manifest=j(data/'delta-manifest.json');expected,paths,java,native=plan(manifest,rows)
 for layer in manifest['layers']:
  patch=data/layer['patch'];need(sha(patch)==layer['patch_sha256'],'wrong exact reviewed Fast patch bytes')
  # Git dry-run path roster before applying: exact existing files only, no path escapes/new/deleted files.
  raw=subprocess.check_output(['git','apply','--numstat','-z',str(patch.resolve())],cwd=src,timeout=60)
  statrows=raw.split(b'\0');rs=[]
  for x in statrows:
   if not x:continue
   fields=x.split(b'\t',2);need(len(fields)==3 and fields[0].isdigit() and fields[1].isdigit(),'unsupported Fast binary/rename patch');rs.append(fields[2].decode('utf-8'))
  need(sorted(rs)==sorted(layer['files']),'actual patch source roster differs from explicit reviewed scope')
  pre={}
  for n,r in layer['files'].items():
   p=b.safe(src,n);need(p.is_file() and not p.is_symlink() and sha(p)==r['pre_sha256'] and stat.S_IMODE(p.stat().st_mode)==r['mode'],'actual current seed source preimage '+n)
   if n==RENDERER:pre[n]=p.read_bytes()
  exact_patch(src,patch)
  for n,r in layer['files'].items():
   p=b.safe(src,n);need(p.is_file() and not p.is_symlink() and sha(p)==r['post_sha256'],'wrong actual compatible source postimage '+n)
   if n==RENDERER:verify_renderer(pre[n],p.read_bytes(),r)
   if stat.S_IMODE(p.stat().st_mode)!=r['mode']:p.chmod(r['mode'])
   need(stat.S_IMODE(p.stat().st_mode)==r['mode'],'wrong current Fast source mode '+n)
 literal=manifest.get('renderer_literal')
 if literal:
  p=b.safe(src,RENDERER);need(sha(p)==literal['pre_sha256'] and stat.S_IMODE(p.stat().st_mode)==literal['mode'],'actual seed renderer preimage drift');old=p.read_bytes();m=list(RAW.finditer(old));need(len(m)==1 and h(m[0].group(1))==literal['old_js_sha256'],'actual exact old embedded JS drift')
  newfile=data/literal['new_js_file'];need(sha(newfile)==literal['new_js_sha256'],'wrong exact reviewed new raw JS bytes');raw=newfile.read_bytes();need(b')SANDIUMCLEANJS"' not in raw,'new JS unexpectedly includes C++ raw literal terminator')
  new=old[:m[0].start(1)]+raw+old[m[0].end(1):];verify_renderer(old,new,literal);actual=h(new);need(actual!=literal['pre_sha256'] and (literal['expected_post_sha256'] is None or actual==literal['expected_post_sha256']),'actual renderer full postimage drift');p.write_bytes(new);need(sha(p)==actual and stat.S_IMODE(p.stat().st_mode)==literal['mode'],'renderer full file readback')
  expected=[[n,actual if n==RENDERER else x,mode] for n,x,mode in expected];write(report/'fast-renderer-literal-materialization.json',{'source':RENDERER,'actual_full_pre_sha256':literal['pre_sha256'],'actual_full_post_sha256':actual,'old_raw_js_sha256':literal['old_js_sha256'],'new_raw_js_sha256':literal['new_js_sha256'],'exact_outside_raw_literal_unchanged':True})
 for n,x,mode in expected:
  if n in paths:
   p=b.safe(src,n);need(sha(p)==x and stat.S_IMODE(p.stat().st_mode)==mode,'actual current source changed after exact delta '+n)
 evidence={'schema':'sandium-compatible-fast-current-source-proof-v1','actual_verified_seed_source_sha256':manifest['actual_seed_final_source_inventory_sha256'],'actual_current_source_sha256':canonical(expected),'changed_existing_paths':paths,'java_or_resource_changed':java,'renderer_js_body_changed':native,'shared_header_or_gn_or_mojo_change':False,'old_apk_comparison_performed':False}
 write(report/'fast-current-delta-source.json',evidence);return expected,evidence
def initial_native_state(d,b,src,out,env,report):
 g=d['action_graph'](src,out,env,report/'fast-before-generated-graph');gen=d['generated_roster'](src,out,g);owners=d['direct_owners'](src,out,[RENDERER],'libchrome.so');need(len(owners)==1 and owners[0]['source']==RENDERER and owners[0]['target']==OWNER,'wrong current embedded renderer compile owner')
 return {'graph':g,'generated':gen,'owner':owners,'object_sha256':sha(b.safe(out,OWNER)),'native_sha256':sha(b.safe(out,'libchrome.so'))}
def verify_current_native(d,b,src,out,env,report,before,native,metrics):
 g=d['action_graph'](src,out,env,report/'fast-after-generated-graph');gen=d['generated_roster'](src,out,g);need(g==before['graph'] and gen==before['generated'],'current Java/UI/renderer body delta changed native generator graph or generated JNI/Mojo bytes; explicit incompatible change review required')
 owners=d['direct_owners'](src,out,[RENDERER],'libchrome.so');need(owners==before['owner'],'actual current renderer owner graph changed')
 current_obj=sha(b.safe(out,OWNER));current_native=sha(b.safe(out,'libchrome.so'));verified={}
 if native:
  targets={'object':{OWNER},'link':{n.removeprefix('//out/'+out.name+'/') for n in g['native_output']}}
  for line in metrics.open():
   if not line.strip():continue
   a=json.loads(line);outs=a.get('outputs');
   if not isinstance(outs,list) or a.get('no_exec') is True:continue
   for key,expected in targets.items():
    if not set(outs)&expected:continue
    need(key not in verified and set(outs)==expected and len(outs)==len(expected) and a.get('action')==('cxx' if key=='object' else 'solink') and a.get('rule')==('clang/cxx' if key=='object' else 'clang/solink') and (a.get('cached') is True or a.get('is_remote') is True) and a.get('is_local') is not True and a.get('step_id') and re.fullmatch('[0-9a-f]{64}/[0-9]+',a.get('digest') or '') and not any(a.get(k) is True for k in ('err','scandeps_err','deps_log_err')),'wrong actual current affected renderer compile/link action '+key)
    verified[key]={k:a.get(k) for k in ('step_id','action','rule','gn_target','digest','cmdhash','outputs','cached','is_remote')}
  need(set(verified)==set(targets) and current_obj!=before['object_sha256'] and current_native!=before['native_sha256'],'actual renderer-only JS update did not produce new affected object and current native link')
 else:need(current_obj==before['object_sha256'] and current_native==before['native_sha256'],'Java/UI-only changes unexpectedly changed current native output')
 result={'schema':'sandium-compatible-current-fast-native-proof-v1','actual_current_native_generator_scope_unchanged':True,'actual_current_generated_bytes_unchanged':True,'actual_renderer_owner_graph_unchanged':True,'intentional_renderer_body_change':native,'current_object_sha256':current_obj,'current_native_sha256':current_native,'actual_affected_native_witnesses':verified}
 write(report/'fast-current-native-scope.json',result);return result
def replace_current_art(src,rows,old_profile,new_profile,b):
 table={n:(x,mode) for n,x,mode in rows};result={}
 for n,f in ART_SOURCES.items():
  p=b.safe(src,n);need(table[n]==(sha(p),stat.S_IMODE(p.stat().st_mode)) and sha(p)==sha(old_profile/f),'wrong actual prior exact ART source before current replacement '+n);raw=(new_profile/f).read_bytes();p.write_bytes(raw);need(sha(p)==sha(new_profile/f) and stat.S_IMODE(p.stat().st_mode)==table[n][1],'wrong current exact ART source output '+n);result[n]=sha(p)
 return [[n,result.get(n,x),mode] for n,x,mode in rows]
