"""Held bounded native object reconstruction witness; not a dependency-closure proof."""
from pathlib import Path
import hashlib,json,re,subprocess,tempfile
def sha(p):
    with Path(p).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def need(ok,msg):
    if not ok:raise ValueError(msg)
def data(path):return json.loads(Path(path).read_bytes())
SCOPE_SHA='80441c022377b84123355511e0ee1130aa4e2b1c8f5cd6b86f9f1bf816d0ebf2'
SAMPLE_SHA='5838eecbd020c94bf1b0f282f5f764fb91d6da6bdcb732d70a42ce6201a15cdc'
def scope(path,mode):
    p=Path(path);need(mode in ('five','all'),'unknown requested scope')
    need(sha(p)==(SAMPLE_SHA if mode=='five' else SCOPE_SHA),'exact authenticated action scope hash')
    j=data(p);rows=j['samples'] if mode=='five' else j['objects']
    need(len(rows)==(5 if mode=='five' else 719) and all(n.startswith(('obj/chrome/','obj/extensions/','obj/components/','obj/ui/','obj/v8/')) and n.endswith('.o') and '..' not in Path(n).parts and v['outputs']==[n] and v['action']=='cxx' and (v['rule']=='clang/cxx' or (n=='obj/chrome/browser/prefs/impl/browser_prefs.o' and v['rule']=='clang/cxx/exception/slow_scandeps')) for n,v in rows.items()),'exact reviewed native action scope')
    return rows
def ensure_graph_and_clear(out,src,ninja,reachable_path,rows):
    """Call only after production source/arguments and sealed original restore verified."""
    out=Path(out).resolve();src=Path(src).resolve();need(out.is_relative_to(src) and out.name=='SandiumM159Full','wrong canonical mutable out')
    need(sha(reachable_path)=='dd216c99ea52bc0ff1ee5721a0191b7df429c8e4a0c9f57629ca08fa1e143833','exact authenticated production graph receipt')
    reach=data(reachable_path);need(set(rows)<=set(reach['objects']) and len(reach['objects'])==39697,'target outside admitted native root')
    # One exact pinned Ninja graph query; avoid loading the full graph once per target.
    targets={}
    with tempfile.TemporaryFile() as f:
        subprocess.run([str(ninja),'-C',str(out),'-t','targets','all'],cwd=src,stdout=f,stderr=subprocess.DEVNULL,check=True,timeout=90)
        need(0<f.tell()<=512*1024**2,'bounded actual target roster')
        f.seek(0)
        for q in f:
            line=q.decode('utf-8',errors='strict').rstrip('\r\n');n,sep,rule=line.rpartition(': ')
            if n in rows:
                need(sep and n not in targets and re.search(r'(^|[/_])cxx$',rule),'actual target not exact C++ graph producer '+n)
                targets[n]=hashlib.sha256(q).hexdigest()
    need(set(targets)==set(rows),'actual target graph misses reviewed C++ outputs')
    pre={}
    for n in sorted(rows):
        p=out/n;need(p.resolve().is_relative_to(out) and not p.is_symlink() and (not p.exists() or p.is_file()),'unsafe exact object '+n)
        pre[n]={'pre_sha256':sha(p) if p.exists() else None,'actual_ninja_target_edge_sha256':targets[n]}
    for n in pre:
        p=out/n
        need(not p.is_symlink() and (not p.exists() or p.is_file()),'object changed during exact clear '+n)
        if p.exists():p.unlink()
        need(not p.exists() and not p.is_symlink(),'exact output still exists '+n)
    return {'schema':'sandium-exact-targeted-output-absence-v1','cleared':pre,'all_requested_outputs_absent':True,'only_reviewed_current_worker_output_files_unlinked':True,'dependency_db_not_edited':True}
def verify_actual(metrics,rows,*,out=None):
    actual={};duplicates=[];failures=[];raw={};requested=set(rows)
    root_output={'libchrome.so','libchrome.so.TOC','lib.unstripped/libchrome.so','lib.unstripped/libchrome.so.map.gz'}
    for path in metrics:
        p=Path(path);need(p.is_file() and 0<p.stat().st_size<=512*1024**2,'actual raw metrics size')
        raw[p.name]=sha(p)
        for line in p.open():
            r=json.loads(line)
            if not isinstance(r,dict) or not r.get('step_id'):continue
            if any(r.get(x) is True for x in ('err','scandeps_err','deps_log_err')):failures.append('failed action '+r['step_id'])
            outputs=r.get('outputs')
            if not isinstance(outputs,list) or not all(isinstance(x,str) for x in outputs) or r.get('no_exec') is True:continue
            hits=set(outputs)&requested
            if root_output&set(outputs) or any(x.endswith('.apk') or x.endswith('.r8dex.jar') for x in outputs):failures.append('native/R8/APK root materialized during targeted-only diagnostic')
            for n in hits:
                if n in actual:duplicates.append(n);continue
                want=rows[n]
                good=(outputs==want['outputs'] and all(r.get(k)==want[k] for k in ('action','rule','cmdhash')) and r.get('digest')==want['expected_digest'] and (r.get('is_remote') is True or r.get('cached') is True) and r.get('is_local') is not True)
                result={'actual_digest':r.get('digest'),'expected_digest':want['expected_digest'],'old_stale_digest':want['failed_2156_digest'],'actual_step':r['step_id'],'current_exact_remote_or_cache_action_verified':bool(good)}
                if out is not None:
                    t=Path(out)/n;need(t.is_file() and not t.is_symlink() and t.stat().st_size>0,'actual scoped output absent '+n);result['actual_output_sha256']=sha(t)
                actual[n]=result
    missing=sorted(set(rows)-set(actual));mismatch=sorted(n for n,r in actual.items() if not r['current_exact_remote_or_cache_action_verified'])
    return {'schema':'sandium-targeted-current-native-action-diagnostic-v1','actual_requested_count':len(rows),'actual_witness_count':len(actual),'wrong_current_action_digest_or_identity':mismatch,'duplicate':duplicates,'missing':missing,'build_failures':failures,'all_sample_actions_exact':not (missing or mismatch or duplicates or failures),'raw_metric_sha256':raw,'outputs':actual,'full_abi_or_native_link_admitted':False,'signing_attempted':False}
