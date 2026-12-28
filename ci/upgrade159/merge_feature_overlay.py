#!/usr/bin/env python3
"""Fail-closed read-only migration plan for the exact final M158 source overlay."""
from __future__ import annotations
import argparse, hashlib, json, re, stat, subprocess, tempfile, zipfile
from pathlib import Path, PurePosixPath
OLD='52bdd21723d5db0c9ab11716d38feac74828cf84'
PRODUCT='5b15a87df6afb4fdbbe5482f4f9fdc461911e91c'
TARGET='d5259508ce2741a8a95a777bc5322901f84ffbf2'
OLD_BUILD='c1cb098c0c0860403cb5ddc70d99365b14469647ce150477efdd7099db1414a7'
BASE_RECIPE='ba0755150c15aba8ed53278aef717dcace3239235e7f6ae352fd74b768d79774'
PARTIAL_SHA='0472daf2e9b2f4829b55f9803ec665bc5bda34ef299ccea1c4413e573593811a'
REVIEW_MISSING={'cc/base/features.cc','cc/input/browser_controls_offset_manager.cc','cc/mojo_embedder/async_layer_tree_frame_sink.cc','cc/paint/color_filter.cc','cc/paint/color_filter.h','cc/scheduler/scheduler.cc','testing/variations/fieldtrial_testing_config.json'}
HEX=re.compile(r'[a-f0-9]{64}\Z'); MAX_BLOB=64*1024*1024

def require(v,m):
    if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def file_sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def safe_path(root,name):
    require(isinstance(name,str) and name and '\\' not in name and '\0' not in name,'invalid source path')
    rel=PurePosixPath(name)
    require(not rel.is_absolute() and rel.as_posix()==name and not any(x in {'.','..','.git','out'} for x in rel.parts),'invalid source path: '+name)
    p=root
    for part in rel.parts:
        p=p/part;require(not p.is_symlink(),'symlink traversal: '+name)
    require(p.resolve().is_relative_to(root.resolve()),'source path escapes checkout')
    return p

def git_head(p):return subprocess.check_output(['git','-C',str(p),'rev-parse','HEAD'],text=True,timeout=60).strip()
def blob(z,d):
    if d is None:return None
    require(isinstance(d,str) and HEX.fullmatch(d),'invalid source blob digest')
    i=z.getinfo('blobs/'+d);require(i.file_size<=MAX_BLOB and not i.is_dir(),'invalid source blob size/kind')
    raw=z.read(i);require(sha(raw)==d,'source blob digest mismatch');return raw

def validate_mode(m,b):require((b is None and m is None) or (b is not None and m in (0o644,0o755,0o664,0o775,0o444,0o555,0o600,0o700)),'unreviewed source mode')
def decide(old,new,current,oldmode,newmode,curmode):
    if current==new and curmode==newmode:return 'already_present',new,newmode,None
    if current==old and curmode==oldmode:return 'exact_preimage',new,newmode,None
    if old is None or new is None or current is None:return 'conflict',None,None,'add/delete collision'
    if curmode!=oldmode and newmode!=oldmode and curmode!=newmode:return 'conflict',None,None,'concurrent mode change'
    mode=newmode if newmode!=oldmode else curmode
    if new==old:return 'mode_only',current,mode,None
    if current==old:return 'exact_bytes',new,mode,None
    if any(b'\0' in v for v in (old,new,current)):return 'conflict',None,None,'binary upstream change'
    try:
        for b in (old,new,current):b.decode('utf-8')
    except UnicodeError:return 'conflict',None,None,'non-UTF8 upstream change'
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)
        for name,data in [('upstream',current),('base',old),('feature',new)]:(p/name).write_bytes(data)
        r=subprocess.run(['git','merge-file','-p','--diff3','-L','M159 upstream','-L','M158 preimage','-L','Sandium M158 feature',str(p/'upstream'),str(p/'base'),str(p/'feature')],capture_output=True,timeout=60)
    if r.returncode:
        require(0<r.returncode<=127,'merge-file infrastructure failure')
        return 'conflict',r.stdout,mode,'overlapping source edits'
    return 'three_way_clean',r.stdout,mode,None

def plan(src,archive,reportdir,expected_zip,recipepath=None,fixture=False,review_partial=False):
    require(file_sha(archive)==expected_zip,'overlay archive digest mismatch')
    if not fixture:require(git_head(src)==TARGET and not (src/'out').exists(),'wrong M159 source checkout')
    reportdir.mkdir(parents=True,exist_ok=False);merged=reportdir/'merged-blobs';merged.mkdir();cdir=reportdir/'conflict-blobs';cdir.mkdir()
    def put(d,b):
        if b is None:return None
        h=sha(b);p=d/h
        if p.exists():require(file_sha(p)==h,'local blob drift')
        else:p.write_bytes(b)
        return h
    result=[];conflicts=[];coverage=[]
    with zipfile.ZipFile(archive) as z:
        names=z.namelist();require(len(names)==len(set(names)) and 'manifest.json' in names,'duplicate/missing overlay manifest')
        require(z.getinfo('manifest.json').file_size<=32*1024*1024,'oversize manifest')
        m=json.loads(z.read('manifest.json'))
        require(m['schema']=='sandium-m158-feature-overlay-v1' and m['exact_product_parent']==PRODUCT and m['old_build_sha256']==OLD_BUILD and m['source_only'] is True and m['apk_produced'] is False and (m['complete'] is True and not m['unresolved'] or review_partial and expected_zip==PARTIAL_SHA and m['complete'] is False and len(m['unresolved'])==7 and {x['path'] for x in m['unresolved']}==REVIEW_MISSING and len(m['files'])==2506),'incomplete or wrong product overlay')
        seen=set();expected_names={'manifest.json'};rows={}
        for row in m['files']:
            name=row['path'];require(name not in seen,'duplicate source path');seen.add(name);rows[name]=row
            if row['old_repo']=='':require(row['old_repo_head']==OLD,'wrong old Chromium preimage revision')
            p=safe_path(src,name);require(not p.exists() or p.is_file(),'upstream type collision: '+name)
            old=blob(z,row['old_sha256']);new=blob(z,row['new_sha256'])
            for h in (row['old_sha256'],row['new_sha256']):
                if h is not None:expected_names.add('blobs/'+h)
            validate_mode(row['old_mode'],old);validate_mode(row['new_mode'],new);require(old is not None or new is not None,'empty source delta')
            require(not p.exists() or p.stat().st_size<=MAX_BLOB,'upstream file exceeds gate')
            current=p.read_bytes() if p.exists() else None;curmode=stat.S_IMODE(p.stat().st_mode) if p.exists() else None
            validate_mode(curmode,current)
            kind,output,mode,reason=decide(old,new,current,row['old_mode'],row['new_mode'],curmode)
            e={'path':name,'classification':kind,'old_sha256':row['old_sha256'],'feature_sha256':row['new_sha256'],'upstream_sha256':sha(current) if current is not None else None,'upstream_mode':curmode,'merged_mode':mode,'merged_sha256':None}
            if kind=='conflict':e.update({'reason':reason,'review_blobs':{'old':put(cdir,old),'feature':put(cdir,new),'upstream':put(cdir,current),'conflict_markup':put(cdir,output)}});conflicts.append(name)
            else:e['merged_sha256']=put(merged,output)
            result.append(e)
        require(set(names)==expected_names,'unexpected overlay ZIP member')
        if recipepath:
            require(fixture or file_sha(recipepath)==BASE_RECIPE,'wrong exact base recipe')
            base=json.loads(recipepath.read_text())['files'];require(fixture or len(base)==2032,'wrong base recipe inventory count')
            for name,pins in sorted(base.items()):
                row=rows.get(name)
                # If the final overlay omits an originally modified path, require explicit
                # source-stage evidence of a deliberate reversal; never silently call it safe.
                if row is None:status='review_final_absent'
                elif row['old_sha256']!=pins['before_sha256']:status='review_preimage_difference'
                else:status='accounted'
                coverage.append({'path':name,'status':status,'base_before_sha256':pins['before_sha256'],'base_after_sha256':pins.get('after_sha256'),'final_feature_sha256':row['new_sha256'] if row else None})
    counts={}
    for r in result:counts[r['classification']]=counts.get(r['classification'],0)+1
    report={'schema':'sandium-m159-feature-merge-plan-v2','product_parent':PRODUCT,'target':TARGET,'overlay_sha256':expected_zip,'review_only_incomplete_source':review_partial,'unresolved_export_paths':sorted(REVIEW_MISSING) if review_partial else [],'source_modified':False,'compile_attempted':False,'apk_produced':False,'counts':counts,'conflicts':conflicts,'base_recipe_coverage':coverage,'base_paths_requiring_review':[r['path'] for r in coverage if r['status']!='accounted'],'files':result}
    (reportdir/'merge-plan.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('M159_MERGE_PLAN '+json.dumps(counts,sort_keys=True)+' base_review='+str(len(report['base_paths_requiring_review'])),flush=True);return report

def selftest():
    a=b'first\nsecond\nthird\nfourth\nfifth\n';b=b'first\nsecond\nthird\nfourth\nFEATURE\n';c=b'UPSTREAM\nsecond\nthird\nfourth\nfifth\n'
    assert decide(a,b,a,0o644,0o644,0o644)[0]=='exact_preimage'
    assert decide(a,b,c,0o644,0o644,0o644)[:2]==('three_way_clean',b'UPSTREAM\nsecond\nthird\nfourth\nFEATURE\n')
    assert decide(a,b,b'first\nsecond\nthird\nfourth\nOTHER\n',0o644,0o644,0o644)[0]=='conflict'
    assert decide(None,b,c,None,0o644,0o644)[0]=='conflict'
    assert decide(a,None,c,0o644,None,0o644)[0]=='conflict'
    assert decide(b'a\0',b'b\0',b'c\0',0o644,0o644,0o644)[0]=='conflict'
    with tempfile.TemporaryDirectory() as d:
        r=Path(d);src=r/'src';src.mkdir();(src/'a').write_bytes(c);z=r/'overlay.zip';old,new=sha(a),sha(b)
        m={'schema':'sandium-m158-feature-overlay-v1','exact_product_parent':PRODUCT,'old_build_sha256':OLD_BUILD,'source_only':True,'apk_produced':False,'complete':True,'unresolved':[],'files':[{'path':'a','old_repo':'','old_repo_head':OLD,'old_sha256':old,'new_sha256':new,'old_mode':0o644,'new_mode':0o644}]}
        with zipfile.ZipFile(z,'w') as f:f.writestr('manifest.json',json.dumps(m));f.writestr('blobs/'+old,a);f.writestr('blobs/'+new,b)
        rec=r/'base.json';rec.write_text(json.dumps({'files':{'a':{'before_sha256':old},'missing':{'before_sha256':None}}}))
        p=plan(src,z,r/'result',file_sha(z),rec,True);assert p['counts']=={'three_way_clean':1} and (src/'a').read_bytes()==c and p['base_paths_requiring_review']==['missing']
        for name in ('../escape','/abs','.git/config','a/../b'):
            try:safe_path(src,name)
            except ValueError:pass
            else:raise AssertionError('unsafe path accepted')
    print('M159_MERGE_PLAN_SELFTEST_PASS')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['selftest','plan']);p.add_argument('--source',type=Path);p.add_argument('--overlay',type=Path);p.add_argument('--overlay-sha');p.add_argument('--recipe',type=Path);p.add_argument('--report',type=Path);p.add_argument('--review-partial',action='store_true');a=p.parse_args()
    if a.mode=='selftest':selftest()
    else:
        require(a.recipe is not None,'exact base recipe is mandatory');plan(a.source,a.overlay,a.report,a.overlay_sha,a.recipe,review_partial=a.review_partial)
