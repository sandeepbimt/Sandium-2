"""Two exact source-only starter defaults changes on genuine current SPC seed.
No native declaration/GN change, no stale object transplant; actual owner and
dependent link are materialized and verified on the current worker.
"""
import json,hashlib,stat,re,subprocess
from pathlib import Path
EXPECTED={
'chrome/browser/ntp_tiles/chrome_custom_links_manager_factory.cc':('7ec4396151530e701df98a9003c6f39e6dd0019e5bd10080bf27f6d11f11b2f7',436,'obj/chrome/browser/ntp_tiles/impl/chrome_custom_links_manager_factory.o'),
'components/ntp_tiles/custom_links_manager_impl.cc':('65eaf4ff88bdaab25e5765944128bb5c50a665f583ad7df852f2cc975078963d',436,'obj/components/ntp_tiles/ntp_tiles/custom_links_manager_impl.o')}
def need(v,m):
 if not v:raise ValueError(m)
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def j(p):return json.loads(Path(p).read_bytes())
def write(p,v):Path(p).write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def admit(data,inventory):
 data=Path(data);m=j(data/'starter-source-admission.json')
 need(m['schema']=='sandium-starter15-exact-native-source-v1' and m['original_manifest_sha256']==sha(data/'manifest.json')=='b23a6594b9a28a5686b8dc261d43b4c0d83c8d9237712450d46d18b23de88f44' and m['defaults_sha256']==sha(data/'starter-defaults.json') and m['starter_sites']==[{'url':x['url'],'name':x['title']} for x in j(data/'starter-defaults.json')] and m['patch_sha256']==sha(data/'starter15.patch') and m['files']=={r['path']:{k:r[k] for k in ('pre_sha256','post_sha256','mode')} for r in j(data/'manifest.json')['paths']} and set(m['files'])==set(EXPECTED) and m['existing_cc_only'] is True and m['no_header_gn_jni_mojo_change'] is True,'wrong exact starter native source scope')
 old={n:(h,mode) for n,h,mode in inventory}
 for n,r in m['files'].items():
  exp=EXPECTED[n];need(old[n]==(r['pre_sha256'],r['mode'])==exp[:2] and r['post_sha256']!=r['pre_sha256'],'source preimage differs current SPC seed '+n)
 need(len(m['starter_sites'])==15 and len({x['url'] for x in m['starter_sites']})==15 and all(isinstance(x['url'],str) and x['url'].startswith('https://') and x['name'] for x in m['starter_sites']),'wrong exact starter site roster')
 return m
def apply(src,inventory,data,b,exact_patch):
 m=admit(data,inventory);files=m['files']
 for n,r in files.items():
  p=b.safe(src,n);need(p.is_file() and not p.is_symlink() and sha(p)==r['pre_sha256'] and stat.S_IMODE(p.stat().st_mode)==r['mode'],'current native starter source preimage '+n)
 exact_patch(src,Path(data)/'starter15.patch')
 for n,r in files.items():
  p=b.safe(src,n);need(p.is_file() and not p.is_symlink() and sha(p)==r['post_sha256'],'current native starter exact source postimage '+n)
  if stat.S_IMODE(p.stat().st_mode)!=r['mode']:p.chmod(r['mode'])
  need(sha(p)==r['post_sha256'] and stat.S_IMODE(p.stat().st_mode)==r['mode'],'current native starter source bytes/mode '+n)
 rows=[[n,files[n]['post_sha256'] if n in files else h,v] for n,h,v in inventory]
 return rows,files
def plan(src,out,env,gn,ninja,direct_owners,gn_desc,single,reachable,seed_proof,seed_manifest,report,b):
 sources=sorted(EXPECTED);edges=direct_owners(src,out,sources,'libchrome.so')
 need(len(edges)==2 and {x['source']:x['target'] for x in edges}=={n:v[2] for n,v in EXPECTED.items()} and all(x['target'] in reachable for x in edges),'actual unique starter native source owner/reach differs')
 # Real current GN labels and source membership, not a guessed owner list.
 raw=subprocess.check_output([str(gn),'refs',str(out)]+['//'+n for n in sources],cwd=src,env=env,text=True,timeout=120)
 labels=sorted({x.strip() for x in raw.splitlines() if x.strip()});need(labels and len(labels)<=64,'actual native starter GN refs exceeds bound')
 art=report/'starter-native-gn';art.mkdir();owner_labels={}
 for edge in edges:
  n=edge['source'];graph=Path(edge['graph']);need(graph.parts[0]=='obj' and graph.suffix=='.ninja','unsafe actual native owner graph path')
  label='//'+graph.parent.relative_to('obj').as_posix()+':'+graph.stem
  need(label in labels,'actual Ninja owner graph label absent in live GN source refs '+n)
  d=single(gn_desc(src,out,env,label,art),label)
  need('//'+n in d.get('sources',[]),'actual production GN owner source membership missing '+n)
  owner_labels[n]={'label':label,'descriptor_sha256':hashlib.sha256(json.dumps(d,sort_keys=True,separators=(',',':')).encode()).hexdigest()}
 need(set(owner_labels)==set(sources),'actual direct reachable GN owners incomplete')
 # Actual prior current SPC raw action witness from verified cache proof.
 # Bind exact source action output set/rule/cmdhash/target to changed-source
 # current action, requiring current different input digest and actual output.
 old={};expected_targets={v[2] for v in EXPECTED.values()}
 for mp in sorted(Path(seed_proof).glob('metrics-slice-*.jsonl')):
  for line in mp.open():
   a=json.loads(line) if line.strip() else {};outs=a.get('outputs')
   if not isinstance(outs,list) or a.get('no_exec') is True:continue
   for n in expected_targets&set(outs):
    need(n not in old and outs==[n] and a.get('action')=='cxx' and a.get('rule')=='clang/cxx' and a.get('is_local') is not True and (a.get('is_remote') is True or a.get('cached') is True) and re.fullmatch(r'[0-9a-f]{64}/[0-9]+',a.get('digest') or '') and a.get('cmdhash') and a.get('step_id') and not any(a.get(k) is True for k in ('err','scandeps_err','deps_log_err')),'actual prior starter source action witness invalid '+n)
    old[n]={k:a.get(k) for k in ('step_id','action','rule','gn_target','cmdhash','outputs','digest','is_remote','cached')}
 need(set(old)==expected_targets,'actual current SPC seed starter owner raw witnesses missing')
 for n in expected_targets:
  v=seed_manifest['entries'].get(n,{});p=b.safe(out,n);need(v.get('type')=='file' and p.is_file() and not p.is_symlink() and sha(p)==v['sha256'] and p.stat().st_size==v['bytes'],'current verified SPC seed direct object identity differs '+n)
 # Actual Ninja direct source query provides an independent exact consumer
 # view; raw graph resolver above remains authoritative for exact compiled owner.
 queries={}
 for n in sources:
  q=subprocess.check_output([str(ninja),'-C',str(out),'-t','query',os_relative(src/n,out)],cwd=src,text=True,timeout=60)
  need(len(q.encode())<=1024*1024 and EXPECTED[n][2] in q,'actual Ninja source consumer missing exact changed-owner object '+n)
  queries[n]=hashlib.sha256(q.encode()).hexdigest()
 result={'schema':'sandium-starter15-current-native-owner-plan-v1','source_owners':edges,'owner_labels':owner_labels,'seed_current_raw_owner_witnesses':old,'actual_direct_source_query_sha256':queries,'targets':sorted(expected_targets),'actual_only_existing_source_owner_changes':True}
 write(report/'starter15-native-owner-plan.json',result);return result
def os_relative(p,base):
 import os
 return os.path.relpath(p,base)
