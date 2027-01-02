"""Next UI-only Fast source admission against ACTUAL #2190, current GN owners.

No APK-history comparisons. All source/owner/JNI/native proof precedes signing.
"""
from pathlib import Path
import hashlib,json,re,subprocess,stat,zipfile,os
CHECKOUT='9a9f28ccd0f542160d99989d42d6fef4a1174333'
PRE_SOURCE='5901cbb03a185adb3d4c57b5ffb1c559ebe22c20d8c6087db8a43a54912645e6'
FINAL_SOURCE='5c1f33a17d2d59e38f483dc6b6eb951e20b96b5307d7d0e59341282a31a7a4c7'
APK_SHA='c2e636aab5891a68d8fdc6019ac71164533c49eae565c7acaa3b311112a4e15c'
NATIVE='095050893bc07a3d743f6dd7742136e075fff8481b1078b20fed079b57887d63'
SIGNER='32a2fc74d731105859e5a85df16d95f102d85b22099b8064c5d8915c61dad1e0'
def need(v,m):
 if not v:raise ValueError(m)
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def j(p):return json.loads(Path(p).read_bytes())
def write(p,v):Path(p).write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def canon(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def admit(data):
 data=Path(data);prior=data/'prior-2190';m=j(data/'next-ui-source-manifest.json')
 need(m['base_checkout']==CHECKOUT and m['base_pre_about_source_sha256']==PRE_SOURCE==sha(prior/'actual-source-postimages.json') and m['base_final_source_sha256']==FINAL_SOURCE==sha(prior/'final-actual-source-postimages.json') and m['patch_sha256']==sha(data/'next-ui.patch'),'wrong actual 2190 source/approved patch')
 c=j(prior/'candidate-receipt.json');a=j(prior/'apk-receipt.json');i=j(prior/'master-incremental-reproduction.json')
 need(c['checkout']==a['checkout']==i['checkout']==CHECKOUT and c['pipeline_number']==2190 and c['apk_sha256']==a['apk_sha256']==APK_SHA and c['final_apk_receipt_sha256']==sha(prior/'apk-receipt.json') and c['master_incremental_reproduction_sha256']==sha(prior/'master-incremental-reproduction.json') and c['resource_delta_sha256']==sha(prior/'resource-delta.json') and a['apk_signature_verified'] is True and a['apk_signer_sha256']==SIGNER and a['all_reviewed_feature_proofs_verified'] is True and len(a['verified_feature_gate_ids'])==17 and i['source_inventory_sha256']==PRE_SOURCE and i['native_link_sha256']==NATIVE==c['native_link_sha256'],'wrong actual signed 2190 lineage')
 old={n:(h,mode) for n,h,mode in j(prior/'actual-source-postimages.json')};final={n:(h,mode) for n,h,mode in j(prior/'final-actual-source-postimages.json')};files=m['files'];need(files and len(files)<=40,'bounded exact UI source scope')
 for n,r in files.items():
  need(not Path(n).is_absolute() and '..' not in Path(n).parts and n.endswith(('.java','.xml')) and r['pre_sha256'] and r['post_sha256']!=r['pre_sha256'] and r['mode'] in (0o600,0o644,0o664),'non-Java/XML or added/native/GN path prohibited in this scoped Fast continuation '+n)
  if n in m.get('stock_existing_source',{}):
   q=m['stock_existing_source'][n];need(n=='chrome/android/java/src/org/chromium/chrome/browser/suggestions/tile/Tile.java' and n not in old and n not in final and q=={'chromium_tag':'159.0.8154.113','pre_sha256':'29e38130e8ca7b3168dfcc8f78d7fd811205725cf21f182b25a8a0758e50788f','git_blob':'e4831a1b9583fcd94a2c7dbd0c8f83692d71735c','allowed_worker_modes':[420,436]} and r['pre_sha256']==q['pre_sha256'],'exact existing stock Tile.java admission drift')
  else:need(old.get(n)==final.get(n)==(r['pre_sha256'],r['mode']),'exact reviewed 2190 pre-About/final source not admitted '+n)
 return m
def apply(src,data,inventory,b,exact_patch):
 m=admit(data);need(inventory==j(Path(data)/'prior-2190/actual-source-postimages.json'),'actual pre-About #2190 source replay differs')
 for n,r in m['files'].items():
  p=b.safe(src,n);need(p.is_file() and not p.is_symlink() and sha(p)==r['pre_sha256'] and stat.S_IMODE(p.stat().st_mode)==r['mode'],'next exact source preimage '+n)
 exact_patch(src,Path(data)/'next-ui.patch')
 for n,r in m['files'].items():
  p=b.safe(src,n);need(p.is_file() and not p.is_symlink() and sha(p)==r['post_sha256'],'next exact source postimage bytes '+n)
  if stat.S_IMODE(p.stat().st_mode)!=r['mode']:p.chmod(r['mode'])
  need(sha(p)==r['post_sha256'] and stat.S_IMODE(p.stat().st_mode)==r['mode'],'next exact source postimage bytes/mode '+n)
 return [[n,m['files'][n]['post_sha256'] if n in m['files'] else h,mode] for n,h,mode in inventory],m['files']
def extend_plan(src,out,env,gn,gn_desc,single,data,report,plan):
 m=admit(data);files=sorted(m['files']);prefix='//out/'+out.name+'/';art=report/'next-ui-graph';art.mkdir()
 # Actual GN source references on this very checkout, not guessed legacy
 # owners. Only existing Java compiler/resource prepare actions are admitted.
 raw=subprocess.check_output([str(gn),'refs',str(out)]+['//'+n for n in files],cwd=src,env=env,timeout=120,text=True)
 labels=sorted(set(raw.splitlines()));need(len(labels)<=256,'actual UI GN source refs exceeds bound')
 selected=[n for n in labels if n.startswith('//') and '(' not in n and n.endswith(('__compile_java','__prepare'))]
 need(selected and len(selected)<=32,'actual UI existing Java/resource owners absent or excessive')
 new={n:[] for n in files}
 for label in selected:
  d=single(gn_desc(src,out,env,label,art),label);inputs=set(d.get('sources',[])+d.get('inputs',[]));owned=[n for n in files if '//'+n in inputs]
  if not owned:continue
  kind='java' if d.get('script')=='//build/android/gyp/compile_java.py' else 'resource'
  script='//build/android/gyp/compile_java.py' if kind=='java' else '//build/android/gyp/prepare_resources.py'
  need(d['type']=='action' and d['script']==script and all(n.endswith('.java' if kind=='java' else '.xml') for n in owned),'unexpected actual UI owner action/source '+label)
  rawouts=d['outputs'];need(rawouts and all(n.startswith(prefix) for n in rawouts),'noncanonical actual UI owner output')
  outs=sorted(n.removeprefix(prefix) for n in rawouts);need(len(outs)==len(set(outs)),'duplicate actual UI owner outputs')
  targets=[n for n in outs if n.endswith('.javac.jar' if kind=='java' else ('.resources.zip','_R.txt'))];need(len(targets)==(1 if kind=='java' else 2),'actual UI exact primary target roster')
  rec={'paths':owned,'outputs':outs,'kind':kind,'script':script,'descriptor_sha256':canon(d),'targets':targets}
  if label in plan['owners']:
   p=plan['owners'][label];need(all(rec[k]==p[k] for k in rec if k!='paths'),'old/current UI owner descriptor mismatch '+label);p['paths']=sorted(set(p['paths'])|set(owned))
  else:plan['owners'][label]=rec
  for n in owned:new[n].append(label)
 need(all(new.values()),'actual next UI source not in a genuine Java/resource owner: '+repr([n for n,v in new.items() if not v]))
 plan['files']=sorted(set(plan['files'])|set(files))
 proof={'schema':'sandium-next-fast-ui-actual-owner-plan-v1','sources':new,'actual_owner_count':len({l for ls in new.values() for l in ls}),'all_new_sources_bound_before_compile':True,'owners':{l:plan['owners'][l] for ls in new.values() for l in ls}}
 write(report/'next-ui-owner-plan.json',proof);return proof
def verify_new_outputs(src,out,data,proof,combined_owner_proof,fast,b,report):
 m=admit(data);w=combined_owner_proof['actual_current_owner_witnesses'];actual={}
 for n,labels in proof['sources'].items():
  need(sha(b.safe(src,n))==m['files'][n]['post_sha256'],'actual next source changed before verification')
  rows=[]
  for label in labels:
   need(label in w,'actual next owner witness absent '+label);d=proof['owners'][label];physical={p:{'sha256':sha(b.safe(out,p)),'bytes':b.safe(out,p).stat().st_size} for p in d['outputs']}
   if n.endswith('.java'):
    raw=b.safe(src,n).read_bytes();match=re.search(rb'(?m)^package\s+([A-Za-z0-9_.]+)\s*;',raw);need(match is not None,'no exact Java source package '+n)
    klass=match.group(1).decode().replace('.','/')+'/'+Path(n).stem+'.class';jar=next(p for p in d['targets'] if p.endswith('.javac.jar'))
    with zipfile.ZipFile(b.safe(out,jar)) as z:
     need(len(z.namelist())==len(set(z.namelist())) and klass in z.namelist() and z.read(klass).startswith(b'\xca\xfe\xba\xbe'),'actual next UI class absent '+n)
     item={'class':klass,'class_sha256':hashlib.sha256(z.read(klass)).hexdigest()}
   else:
    rtxt=next(p for p in d['targets'] if p.endswith('_R.txt'));rz=next(p for p in d['targets'] if p.endswith('.resources.zip'));keys=fast['symbols'](n,b.safe(src,n).read_bytes());symbols={q[1]+'/'+q[2] for line in b.safe(out,rtxt).read_text().splitlines() if len(q:=line.split())>=3 and q[0] in ('int','int[]')};need(keys<=symbols,'actual next UI resource symbols absent '+n)
    with zipfile.ZipFile(b.safe(out,rz)) as z:need(z.namelist() and len(z.namelist())==len(set(z.namelist())),'actual next UI resource ZIP invalid')
    item={'symbols':sorted(keys)}
   rows.append({'owner':label,'actual_outputs':physical,**item})
  actual[n]=rows
 result={'schema':'sandium-next-fast-ui-current-compiled-output-v1','actual_all_reviewed_source_outputs_verified':True,'source_output_proofs':actual,'actual_current_owner_plan_sha256':sha(report/'next-ui-owner-plan.json')}
 write(report/'next-ui-current-output-proof.json',result);return result
