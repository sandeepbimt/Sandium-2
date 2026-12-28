#!/usr/bin/env python3
"""Reconstruct exact #2017 M158 product source only and emit a reviewed merge input."""
from __future__ import annotations
import argparse, ast, hashlib, json, os, stat, subprocess, sys, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
KIT=ROOT/'ci/experiments/raws-1538-ubo-apk'
ORIGINAL=KIT/'build.py'
OLD_HASH='c1cb098c0c0860403cb5ddc70d99365b14469647ce150477efdd7099db1414a7'
PARENT='5b15a87df6afb4fdbbe5482f4f9fdc461911e91c'
TREE='4edc77b42f8e1768ab7993f40a3e1cd06d8b354b'
BRANCH='experiment/sandium-m159-overlay-export-dec28'
EXPORT_PARENT='5e7b6a9334350fd100f6434748dff099d284b53f'
EXPORT_PARENT_TREE='abe4937ed7cc960e79c327bb888ef4a32b81ccdc'
PRIOR_EXPORT='2b0dc037c26f8aef668d398038f93ce8ecff0ad7'
PRIOR_EXPORT_TREE='ccbed71dba2e0d75db76326b7922ff144ec27414'
FIRST_EXPORT='d6c735260e423e306b60ececf64c155fd4347eff'
FIRST_EXPORT_TREE='48745f5ac5bbe06c919981ea882659e4a54cea2e'
DRAW_STAGE='stage_startup_draw_hint_owner.py'
DRAW_HASH='3ff3af73d7524a269c6c8cad77111d8d03a8a9687f1f783b0e6dccd57a68146d'
SRC=ROOT/'work/source/src'
ART=ROOT/'artifacts/m159-overlay'
LIMIT=64*1024*1024
ALLOWED_TOP={'base','build','brave','chrome','chromeos','components','content','extensions','gpu','media','net','services','third_party','ui','v8','pdf','printing','device','tools'}

# Exact seven reviewed paths flagged by #2026, no broad root or file-kind relaxation.
EXACT_EXTRA_SOURCE_PATHS={'cc/paint/color_filter.h', 'cc/base/features.cc', 'cc/input/browser_controls_offset_manager.cc', 'cc/mojo_embedder/async_layer_tree_frame_sink.cc', 'cc/scheduler/scheduler.cc', 'testing/variations/fieldtrial_testing_config.json', 'cc/paint/color_filter.cc'}

def need(v,m):
    if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def git(root,*args,raw=False,timeout=120):
    r=subprocess.run(['git','-C',str(root),*args],check=True,capture_output=True,timeout=timeout)
    return r.stdout if raw else r.stdout.decode().strip()
def gate():
    need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB')=='m158-exact-feature-source-export','wrong source-only job')
    need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'signing credentials prohibited')
    head=git(ROOT,'rev-parse','HEAD')
    need(head==os.environ.get('CIRCLE_SHA1'),'wrong checkout')
    need(git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,EXPORT_PARENT] and git(ROOT,'rev-parse',EXPORT_PARENT+'^{tree}')==EXPORT_PARENT_TREE and git(ROOT,'rev-list','--parents','-n','1',EXPORT_PARENT).split()==[EXPORT_PARENT,PRIOR_EXPORT] and git(ROOT,'rev-parse',PRIOR_EXPORT+'^{tree}')==PRIOR_EXPORT_TREE and git(ROOT,'rev-list','--parents','-n','1',PRIOR_EXPORT).split()==[PRIOR_EXPORT,FIRST_EXPORT] and git(ROOT,'rev-parse',FIRST_EXPORT+'^{tree}')==FIRST_EXPORT_TREE and git(ROOT,'rev-list','--parents','-n','1',FIRST_EXPORT).split()==[FIRST_EXPORT,PARENT] and git(ROOT,'rev-parse',PARENT+'^{tree}')==TREE,'wrong exact source export parent')
    need(set(git(ROOT,'diff','--no-renames','--name-status',EXPORT_PARENT,head).splitlines())=={'M\tci/upgrade159/export_feature_source.py'},'unexpected inventory-only delta')
    need(set(git(ROOT,'diff','--no-renames','--name-status',PARENT,head).splitlines())=={'M\t.circleci/config.yml','A\tci/upgrade159/export_feature_source.py'},'unexpected source-only delta')
    need(sha(ORIGINAL.read_bytes())==OLD_HASH,'verified old product recipe drift')
    need(os.environ.get('RAWS_PIPELINE_NUMBER')=='2017','source materialization must use exact #2017 About source')
def module():
    sys.path.insert(0,str(KIT))
    import build as b
    need(Path(b.__file__).resolve()==ORIGINAL.resolve(),'wrong source recipe import')
    d=b.ro.full.D;d.operation_budget=1100
    return b

def stage_prefix(text):
    """Extract only exact reviewed pre-GN source materialization; never native compile."""
    need(sha(text.encode())==OLD_HASH,'wrong exact source recipe')
    f=next(x for x in ast.parse(text).body if isinstance(x,ast.FunctionDef) and x.name=='compile_apk')
    need(f.body[0].lineno==2583 and f.body[476].end_lineno==3466 and f.body[477].lineno==3467 and f.body[478].lineno==3468 and 'install_experiment_host_and_hooks' in ast.unparse(f.body[478]),'source preparation boundary drift')
    # Exact 477 source-prep statements, including every source/pin check, but no
    # hooks, GN, native compilation, ART staging, cache save or signer.
    f.name='materialize_m158_only';f.body=f.body[:477]+[ast.Return(value=ast.Tuple(elts=[ast.Name(id='src',ctx=ast.Load()),ast.Name(id='args',ctx=ast.Load())],ctx=ast.Load()))]
    return compile(ast.fix_missing_locations(ast.Module(body=[f],type_ignores=[])),'<exact-reviewed-M158-source-preparation>','exec')

def inventory(root):
    files={};repos={''}
    for here,dirs,fnames in os.walk(root,followlinks=False):
        h=Path(here);rel=h.relative_to(root).as_posix()
        if '.git' in dirs or '.git' in fnames:repos.add('' if rel=='.' else rel)
        for name in list(dirs):
            p=h/name
            if name=='.git' or (h==root and name=='out'):
                dirs.remove(name);continue
            if p.is_symlink():
                dirs.remove(name);fnames.append(name)
        for name in fnames:
            if name=='.git' or (h==root and name=='out'):continue
            p=h/name;s=p.lstat();kind='file' if stat.S_ISREG(s.st_mode) else 'link' if stat.S_ISLNK(s.st_mode) else 'special'
            files[p.relative_to(root).as_posix()]=(kind,s.st_size,s.st_mtime_ns,s.st_ctime_ns,stat.S_IMODE(s.st_mode))
    return files,repos

def related_repo(path,repos):
    p=Path(path)
    for a in p.parents:
        k=a.as_posix()
        if k=='.':return ''
        if k in repos:return k
    return ''

def tracked_delta(root,repos):
    modified=set(); heads={}
    for i,repo in enumerate(sorted(repos)):
        path=root/repo
        if i==0 or i%25==0:print('M158_TRACKED_INVENTORY repo=%d/%d'%(i+1,len(repos)),flush=True)
        heads[repo]=git(path,'rev-parse','HEAD')
        for raw in git(path,'-c','core.preloadindex=true','-c','core.fsmonitor=false','diff','--ignore-submodules=all','--no-renames','--no-ext-diff','--name-only','-z','HEAD','--',raw=True,timeout=600).split(b'\0'):
            if raw: modified.add((Path(repo)/os.fsdecode(raw)).as_posix())
    return modified,heads

def export(root,before,repos,post,archive,prechanged=None,tracked_new=None):
    prechanged=prechanged or {}
    rows=[];missing=[];seen=set();heads={}
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
        def put(blob):
            h=sha(blob)
            if h not in seen:z.writestr('blobs/'+h,blob);seen.add(h)
            return h
        changed=[k for k in sorted(before.keys()|post.keys()) if before.get(k)!=post.get(k)]
        for name in sorted((tracked_new or set())-set(changed)):
            # Directory-level Gitlinks are not silently accepted as file modifications.
            missing.append({'path':name,'reason':'tracked Git change is missing from metadata inventory'})
        for name in changed:
            a,b=before.get(name),post.get(name);p=root/name
            if (Path(name).parts[0] not in ALLOWED_TOP and name not in EXACT_EXTRA_SOURCE_PATHS) or (a and a[0]!='file') or (b and b[0]!='file') or (a and a[1]>LIMIT) or (b and b[1]>LIMIT):
                missing.append({'path':name,'reason':'non-source root, size or kind requires explicit review'});continue
            repo=related_repo(name,repos);repo_path=root/repo;rel=str(Path(name).relative_to(repo_path.relative_to(root))) if repo else name
            if repo not in heads:heads[repo]=git(repo_path,'rev-parse','HEAD')
            old=None
            if a:
                try:old=prechanged[name] if name in prechanged else git(repo_path,'show','HEAD:'+rel,raw=True)
                except (subprocess.CalledProcessError,subprocess.TimeoutExpired):missing.append({'path':name,'reason':'preexisting untracked source requires actual original preimage'});continue
                if len(old)!=a[1]:missing.append({'path':name,'reason':'old tracked preimage size mismatch'});continue
            new=p.read_bytes() if b else None
            if new is not None:need(len(new)==b[1],'source changed during export')
            if old==new and a and b and a[4]==b[4]:continue
            row={'path':name,'old_repo':repo,'old_repo_head':heads[repo],'old_path':rel,'old_sha256':put(old) if old is not None else None,'new_sha256':put(new) if new is not None else None,'old_mode':a[4] if a else None,'new_mode':b[4] if b else None}
            rows.append(row)
        report={'schema':'sandium-m158-feature-overlay-v1','exact_product_parent':PARENT,'old_build_sha256':OLD_HASH,'changed_metadata_paths':len(changed),'files':rows,'unresolved':missing,'old_repo_heads':heads,'complete':not missing,'source_only':True,'compile_attempted':False,'apk_produced':False,'old_out_and_ART_not_exported':True}
        z.writestr('manifest.json',json.dumps(report,sort_keys=True,indent=2)+'\n')
    return report

def draw_stage_program(path):
    raw=path.read_bytes()
    need(sha(raw)==DRAW_HASH,'wrong exact startup draw ownership audit stage')
    tree=ast.parse(raw)
    func=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='audit_tracked')
    calls=[x for x in ast.walk(func) if isinstance(x,ast.Call) and ast.unparse(x.func)=='subprocess.run']
    need(len(calls)==1 and [ast.unparse(x) for x in calls[0].args]==['cmd'],'unexpected ownership audit invocation')
    kw=[x for x in calls[0].keywords if x.arg=='timeout']
    need(len(kw)==1 and isinstance(kw[0].value,ast.Constant) and kw[0].value.value==35,'wrong original audit timeout')
    prior=ast.dump(tree,include_attributes=False)
    kw[0].value.value=600
    code=compile(ast.fix_missing_locations(tree),str(path),'exec')
    kw[0].value.value=35
    need(ast.dump(tree,include_attributes=False)==prior,'unexpected source audit AST drift')
    return code

def install_readonly_timeout_adapter(b):
    original=b.apply_no_pause_candidate
    def apply(src,name,digest,*extra_args):
        if name!=DRAW_STAGE:return original(src,name,digest,*extra_args)
        path=KIT/'next_no_pause'/name
        need(not path.is_symlink() and digest==DRAW_HASH and not extra_args and sha(path.read_bytes())==DRAW_HASH,'wrong exact reviewed draw stage input')
        # Only source-export run; same Git grep query, validation, writes and source hashes.
        # Extend its read-only timeout, never skip the caller audit.
        code=draw_stage_program(path)
        argv=sys.argv
        try:
            sys.argv=[str(path),str(src)]
            print('M158_DRAW_OWNER_READONLY_AUDIT_TIMEOUT_600',flush=True)
            exec(code,{'__name__':'__main__','__file__':str(path)})
        finally:sys.argv=argv
        print('SANDIUM_REVIEWED_CANDIDATE_STAGED='+name,flush=True)
    b.apply_no_pause_candidate=apply

def materialize():
    b=module();d=b.ro.full.D
    need(git(SRC,'rev-parse','HEAD')=='52bdd21723d5db0c9ab11716d38feac74828cf84','wrong exact old Chromium')
    old,roots=inventory(SRC)
    prechanged={}
    # Existing tracked modifications in restored root (e.g. strict Siso adapter)
    # are preserved as actual preimages if the source stage touches them.
    baseline_modified,baseline_heads=tracked_delta(SRC,roots)
    for name in baseline_modified:
        if name in old and old[name][0]=='file' and old[name][1]<=LIMIT:prechanged[name]=(SRC/name).read_bytes()
    print('M158_BASE_SOURCE_INVENTORY files=%d repos=%d'%(len(old),len(roots)),flush=True)
    install_readonly_timeout_adapter(b)
    exec(stage_prefix(ORIGINAL.read_text()),b.__dict__)
    src,args=b.materialize_m158_only()
    need(src.resolve()==SRC.resolve(),'wrong materialized tree')
    new,new_roots=inventory(SRC)
    need(new_roots==roots,'nested Git inventory changed during feature staging')
    final_modified,final_heads=tracked_delta(SRC,roots)
    need(final_heads==baseline_heads,'nested Git revisions changed during feature staging')
    ART.mkdir(parents=True,exist_ok=True)
    report=export(SRC,old,roots,new,ART/'overlay.zip',prechanged,final_modified-baseline_modified)
    (ART/'overlay-manifest.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
    (ART/'m158-effective-args-reference.txt').write_bytes(args)
    with (ART/'overlay.zip').open('rb') as f:archive_sha=hashlib.file_digest(f,'sha256').hexdigest()
    receipt={'schema':'sandium-m158-feature-export-receipt-v1','checkout':os.environ['CIRCLE_SHA1'],'product_parent':PARENT,'sha256':archive_sha,'bytes':(ART/'overlay.zip').stat().st_size,'files':len(report['files']),'unresolved':len(report['unresolved']),'complete':report['complete'],'source_only':True,'apk_produced':False}
    (ART/'overlay-receipt.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
    print('M158_FEATURE_SOURCE_EXPORT '+json.dumps(receipt,sort_keys=True),flush=True)
    need(report['complete'],'unresolved preimages require review; partial overlay cannot be admitted')

def selftest():
    import tempfile
    stage_prefix(ORIGINAL.read_text())
    draw_stage_program(KIT/'next_no_pause'/DRAW_STAGE)
    with tempfile.TemporaryDirectory() as td:
        t=Path(td);subprocess.run(['git','init','-q',str(t)],check=True);(t/'chrome').mkdir();(t/'chrome/a').write_text('old');(t/'chrome/b').write_text('delete')
        subprocess.run(['git','-C',str(t),'add','chrome'],check=True)
        subprocess.run(['git','-C',str(t),'-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','fixture'],check=True)
        a,repos=inventory(t);(t/'chrome/a').write_text('new');(t/'chrome/b').unlink();(t/'chrome/c').write_text('added');b,_=inventory(t)
        result=export(t,a,repos,b,t/'test.zip');need(result['complete'] and len(result['files'])==3,'fixture export failure')
        modified,heads=tracked_delta(t,repos);need(modified=={'chrome/a','chrome/b'},'fixture tracked diff failed')
        known=t/'cc/base/features.cc';known.parent.mkdir(parents=True);known.write_text('known');unlisted=t/'cc/unreviewed.cc';unlisted.write_text('new');before2,rr=inventory(t);known.write_text('new');unlisted.write_text('changed');subprocess.run(['git','-C',str(t),'add','cc/base/features.cc'],check=True);subprocess.run(['git','-C',str(t),'-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','known'],check=True);known.write_text('final');before2,rr=inventory(t);known.write_text('updated');unlisted.write_text('changed again');after2,_=inventory(t);res=export(t,before2,rr,after2,t/'fixture2.zip',{'cc/base/features.cc':b'final'});need(any(x['path']=='cc/base/features.cc' for x in res['files']) and any(x['path']=='cc/unreviewed.cc' for x in res['unresolved']),'exact additional path guard failed')
        nested=t/'third_party'/'nested';nested.mkdir(parents=True);subprocess.run(['git','init','-q',str(nested)],check=True);(nested/'x').write_text('old');subprocess.run(['git','-C',str(nested),'add','x'],check=True);subprocess.run(['git','-C',str(nested),'-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','nested'],check=True);(nested/'x').write_text('new');_,nr=inventory(t);delta,_=tracked_delta(t,nr);need('third_party/nested/x' in delta,'nested tracked delta missing')
    print('M158_FEATURE_EXPORT_SELFTEST_PASS')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['selftest','select','restore','materialize']);a=p.parse_args()
    if a.action=='selftest':selftest()
    else:
        gate();b=module()
        if a.action=='select':b.select()
        elif a.action=='restore':b.ro.full.f.restore_base();b.ro.full.f.restore_finish()
        else:materialize()
