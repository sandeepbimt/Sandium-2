"""Exact source admission for an explicit stock Full product compile only.
No changes to actual Full stage transport, timeout, cache or signing policy.
The caller pins this script and the exact layer manifest in the reviewed checkout.
"""
from pathlib import Path
import hashlib,json,re,stat,subprocess,os
RAW=re.compile(rb'R"SANDIUMCLEANJS\((.*?)\)SANDIUMCLEANJS"',re.S)
def need(x,m):
 if not x:raise ValueError(m)
def digest(b):return hashlib.sha256(b).hexdigest()
def sha(p):need(p.is_file() and not p.is_symlink(),'not regular '+str(p));return digest(p.read_bytes())
def canonical(rows):return digest((json.dumps(rows,sort_keys=True,indent=2)+'\n').encode())
def safe(src,name):
 need(isinstance(name,str) and name and '\\' not in name and '\n' not in name and '\r' not in name and '\0' not in name and not name.startswith('/'),'invalid source path')
 p=Path(name);need(p.as_posix()==name and '.' not in p.parts and '..' not in p.parts,'invalid normalized source path')
 parent=src
 for c in p.parts[:-1]:
  parent=parent/c;need(not parent.is_symlink(),'symlink in source path '+name)
 dest=src/p;need(not dest.is_symlink(),'symlink source '+name)
 need(dest.resolve().is_relative_to(src.resolve()),'source escape '+name)
 return dest
def apply(src,rows,data,manifest_path,exact_patch,receipt_path=None):
 src=Path(src);data=Path(data);m=json.loads(Path(manifest_path).read_bytes())
 need(m['schema']=='sandium-exact-full-product-delta-v1' and canonical(rows)==m['baseline_inventory_sha256'],'wrong baseline Full source inventory')
 table={n:(h,mode) for n,h,mode in rows};need(len(table)==len(rows),'duplicate baseline inventory paths')
 order=[n for n,_,_ in rows]; newcomers=set(); touched=set(); stock_mode_readback={}
 def verify_pre(path,record):
  f=safe(src,path);pre=record['pre_sha256'];mode=record['mode']
  need(mode in (384,420,436,493,509),'unsupported source mode '+path)
  if pre is None:need(not f.exists() and path not in table,'new file already exists '+path)
  else:
   need(re.fullmatch('[0-9a-f]{64}',pre) and sha(f)==pre,'source exact preimage mismatch '+path)
   actual_mode=stat.S_IMODE(f.stat().st_mode)
   if 'pre_modes' in record:
    # Explicit reviewed exceptions for untracked regular non-executable
    # stock source only; never relax a tracked source inventory mode.
    need(path not in table and record['pre_modes']==[420,436] and mode==436 and actual_mode in record['pre_modes'],'unadmitted stock file mode '+path)
    stock_mode_readback[path]={'sha256':pre,'pre_mode':actual_mode,'final_mode':mode}
   else:need(actual_mode==mode,'source exact mode mismatch '+path)
   if path in table:need(table[path]==(pre,mode),'tracked inventory mismatch '+path)
  need(re.fullmatch('[0-9a-f]{64}',record['post_sha256']) and record['post_sha256']!=pre,'wrong postimage '+path)
  return f
 def finish(path,record):
  f=safe(src,path);need(sha(f)==record['post_sha256'],'source exact postimage mismatch '+path);f.chmod(record['mode'])
  if path not in table:newcomers.add(path)
  table[path]=(record['post_sha256'],record['mode']);touched.add(path)
 for layer in m['steps']:
  if layer['type']=='patch':
   n=layer['patch'];need(Path(n).name==n and n.endswith('.patch'),'invalid patch name')
   patch=data/n;need(sha(patch)==layer['patch_sha256'],'exact patch bytes mismatch '+n)
   files=layer['files'];need(files and len(files)<=250,'wrong reviewed source scope')
   # Reject renamed files, deletion, binary changes and undeclared paths.
   observed=subprocess.check_output(['git','apply','--numstat','-z',str(patch.resolve())],cwd=src,timeout=60)
   paths=[]
   for raw in observed.rstrip(b'\x00').split(b'\x00'):
    fields=raw.decode('utf-8').split('\t')
    need(len(fields)==3 and fields[0].isdigit() and fields[1].isdigit() and fields[2],'unsupported patch record')
    paths.append(fields[2])
   need(len(paths)==len(set(paths)) and set(paths)==set(files),'patch path roster drift')
   for name,record in files.items():verify_pre(name,record)
   exact_patch(src,patch)
   for name,record in files.items():finish(name,record)
  elif layer['type']=='renderer_literal':
   name=layer['path'];need(name=='chrome/renderer/chrome_render_frame_observer.cc','wrong renderer literal path')
   f=verify_pre(name,layer);raw=f.read_bytes();matches=list(RAW.finditer(raw));need(len(matches)==1 and digest(matches[0].group(1))==layer['old_js_sha256'],'wrong original renderer literal')
   n=layer['new_js_file'];need(Path(n).name==n,'wrong renderer input name');content=(data/n).read_bytes()
   need(digest(content)==layer['new_js_sha256'] and b')SANDIUMCLEANJS"' not in content,'wrong renderer new raw literal')
   x=matches[0];new=raw[:x.start(1)]+content+raw[x.end(1):];need(digest(new)==layer['post_sha256'],'wrong exact transformed C++ sha');f.write_bytes(new);finish(name,layer)
  else:raise ValueError('unknown explicit full product step')
 need(touched,'empty product delta');result=[[n,*table[n]] for n in order+sorted(newcomers)]
 for n in touched:need(sha(safe(src,n))==table[n][0] and stat.S_IMODE(safe(src,n).stat().st_mode)==table[n][1],'actual resulting inventory mismatch')
 need(canonical(result)==m['expected_result_inventory_sha256'],'wrong resulting product inventory')
 if receipt_path is not None:
  p=Path(receipt_path);need(not p.exists(),'stale full admission receipt')
  p.write_text(json.dumps({'source_inventory_sha256':canonical(result),'paths':sorted(touched),'stock_mode_readback':stock_mode_readback},sort_keys=True,indent=2)+'\n')
 return result,sorted(touched)
