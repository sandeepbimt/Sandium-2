"""Exact reviewed dormant Green follow-on source replay; no capability enable."""
import hashlib,json,re,stat,subprocess,tempfile,shutil
from pathlib import Path
def need(x,m):
 if not x:raise ValueError(m)
def digest(x):return hashlib.sha256(x).hexdigest()
def sha(p):return digest(Path(p).read_bytes())
def canon(v):return json.dumps(v,ensure_ascii=False,separators=(',',':')).encode()
def write(p,v):Path(p).write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def safe(src,n):
 q=Path(n);need(not q.is_absolute() and q.as_posix()==n and '..' not in q.parts and '\\' not in n,'unsafe source path')
 p=src/q;need(p.resolve().is_relative_to(src) and not p.is_symlink() and not any(x.is_symlink() for x in p.parents if x.is_relative_to(src)),'unsafe contained source');return p
def transform(raw,edits,reverse=False):
 for e in reversed(edits) if reverse else edits:
  a,b=e['a'].encode(),e['b'].encode()
  if reverse:a,b=b,a
  need(a and b and a!=b and raw.count(a)==e['n'],'exact counted literal anchor mismatch')
  raw=raw.replace(a,b)
 return raw
def literal_pair(raw,row,overlap):
 need(digest(raw)==row['pre'],'wrong exact common preimage '+row['p'])
 previous=transform(raw,row['edits']);need(digest(previous)==row['post'] and transform(previous,row['edits'],True)==raw,'prior30 forward/inverse mismatch '+row['p'])
 if not overlap:return previous
 need(overlap['pre_common']==row['pre'] and overlap['pre_combined30']==row['post'],'wrong exact overlap lineage');result=transform(previous,overlap['edits']);need(digest(result)==overlap['post'] and transform(result,overlap['edits'],True)==previous,'exact overlap forward/inverse mismatch');return result
def apply(src,inventory,spec,history_patch,report,expected_spec_sha,expected_history_sha):
 src=Path(src).resolve();report=Path(report);spec=Path(spec);history_patch=Path(history_patch)
 need(sha(spec)==expected_spec_sha and sha(history_patch)==expected_history_sha,'wrong exact held follow-on inputs');z=json.loads(spec.read_bytes());m=z['manifest'];prior=z['parts'];overlap={r['p']:r for r in z['overlap']};need(len(m)==41 and len(prior)==30 and len(overlap)==2 and sum(len(r['edits']) for r in prior)==158 and sum(len(r['edits']) for r in overlap.values())==3 and digest(canon(m))=='bf2085dde07a7818aaf7057ec3688583ad6be76cb04a13d53d02bcf9cc3f9942','wrong current exact 41 source specification')
 rows={r['p']:r for r in m};p30={r['p']:r for r in prior};need(len(rows)==41 and len(p30)==30 and set(p30)<=set(rows) and set(overlap)<=set(p30),'exact literal/overlap roster')
 hist=set(rows)-set(p30);before={n:(h,mode) for n,h,mode in inventory};need(len(before)==len(inventory)==2616 and digest((json.dumps(inventory,sort_keys=True,indent=2)+'\n').encode())=='3af1efa68e28e263becba289f8ee765bdc2ba0e9a80edeba93c2238146ba6572','wrong actual #2179 corrected base inventory')
 old={};modes={};stock={}
 for n,r in rows.items():
  q=safe(src,n);need(q.is_file() and not q.is_symlink(),'missing exact current source '+n);raw=q.read_bytes();mode=stat.S_IMODE(q.stat().st_mode);need(digest(raw)==r['pre'],'exact current source hash mismatch '+n);old[n]=raw;modes[n]=mode
  if 'stock_pin' in r:
   pin=r['stock_pin'];blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest();need(n not in before and pin['sha256']==r['pre'] and pin['ref']=='159.0.8154.113' and blob==pin['git_blob'] and mode in (0o644,0o664),'exact stock Git/mode preimage mismatch '+n);stock[n]={'git_blob':blob,'sha256':r['pre'],'actual_mode':mode}
  else:need(before.get(n)==(r['pre'],r['mode_decimal']) and mode==r['mode_decimal'],'exact actual baseline inventory/mode mismatch '+n)
 need(len(stock)==6 and len(hist)==11,'exact six stock and eleven history-exclusive paths')
 current={}
 for n,row in p30.items():
  need(row['pre']==rows[n]['pre'] and row['mode_decimal']==rows[n]['mode_decimal'],'exact prior30 common lineage')
  current[n]=literal_pair(old[n],row,overlap.get(n))
 # Exact unified history-exclusive hunks; no offset/fuzz accepted. All
 # forward, inverse, forward hashes checked in scratch before worker write.
 with tempfile.TemporaryDirectory(prefix='green-followon-history-inverse-') as t:
  q=Path(t)
  for n in sorted(hist):p=q/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(old[n])
  for rev in (False,True,False):
   proc=subprocess.run(['patch','--batch','--reverse' if rev else '--forward','--fuzz=0','-p1','-i',str(history_patch.resolve())],cwd=q,check=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=90);need(not re.search(rb'\b(?:offset|fuzz)\b',proc.stdout,re.I),'history patch offset/fuzz forbidden')
   need({p.relative_to(q).as_posix() for p in q.rglob('*') if p.is_file() or p.is_symlink()}==hist,'history exact exclusive source scope')
   for n in hist:need(sha(q/n)==rows[n]['pre' if rev else 'post'],'history exact scratch forward/inverse mismatch '+n)
  for n in hist:current[n]=(q/n).read_bytes()
 need(set(current)==set(rows) and all(digest(current[n])==r['post'] for n,r in rows.items()),'exact all41 source postimages mismatch')
 for n in sorted(rows):q=safe(src,n);need(sha(q)==rows[n]['pre'] and stat.S_IMODE(q.stat().st_mode)==modes[n],'source changed before exact transform');q.write_bytes(current[n]);q.chmod(modes[n])
 after=dict(before)
 for n,r in rows.items():after[n]=(r['post'],modes[n])
 for n,(h,mode) in after.items():
  q=safe(src,n);need((q.is_file() and sha(q)==h and stat.S_IMODE(q.stat().st_mode)==mode) if h is not None else not q.exists(),'actual final source/untouched inventory drift '+n)
 result=[[n,*after[n]] for n in before]+[[n,*after[n]] for n in sorted(set(after)-set(before))];write(report/'actual-candidate-source-postimages.json',result);receipt={'schema':'sandium-green-followon41-exact-source-replay-v1','candidate_manifest_sha256':expected_spec_sha,'candidate_history_patch_sha256':expected_history_sha,'actual_base_inventory_sha256':'3af1efa68e28e263becba289f8ee765bdc2ba0e9a80edeba93c2238146ba6572','actual_current_source_inventory_sha256':sha(report/'actual-candidate-source-postimages.json'),'exact_changed_paths':sorted(rows),'actual_pinned_stock_preimages':stock,'exact_forward_reverse_no_fuzz':True,'source_roster_count':len(result),'actual_capability_enabled':False,'signing_attempted':False};write(report/'source-replay-proof.json',receipt);return result,{'files':{n:{'pre_sha256':r['pre'],'post_sha256':r['post'],'mode':modes[n]} for n,r in rows.items()}}
