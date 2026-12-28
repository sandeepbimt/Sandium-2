#!/usr/bin/env python3
"""M159 source-only migration lane. No old output, compile, signing or APK publication."""
from __future__ import annotations
import argparse, hashlib, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / 'ci/upgrade159'
WORK = ROOT / 'work/source'
ART = ROOT / 'artifacts/m159-source'
PARENT = '5b15a87df6afb4fdbbe5482f4f9fdc461911e91c'
PARENT_TREE = '4edc77b42f8e1768ab7993f40a3e1cd06d8b354b'
BRANCH = 'experiment/sandium-m159-port-dec28'
TARGET = 'd5259508ce2741a8a95a777bc5322901f84ffbf2'
DEPOT = 'f16280dcfa3b87960a46ddd57f019f0f6a66c683'
VERSION = '159.0.8154.113'
CHROMIUM = 'https://chromium.googlesource.com/chromium/src.git'
DEPOT_URL = 'https://chromium.googlesource.com/chromium/tools/depot_tools.git'
PROD_RECIPE_SHA = 'ba0755150c15aba8ed53278aef717dcace3239235e7f6ae352fd74b768d79774'
OLD_BUILD_SHA = 'c1cb098c0c0860403cb5ddc70d99365b14469647ce150477efdd7099db1414a7'
EXPECTED_DIFF = {
 'M\t.circleci/config.yml',
 'A\tci/upgrade159/source_preflight.py',
 'A\tci/upgrade159/source_lock.json',
 'A\tci/upgrade159/README.md',
 'A\tci/upgrade159/source_shards.py',
}
SHARDS = HERE / 'source_shards.py'
AUDIT_PARENT='9c47eeec47fdc764dbbe4720f75f2246ec17c2fc'
AUDIT_PARENT_TREE='8c5b8d018e9b9c36e91d65c18ca8935ed2afabcb'
MANIFEST = ROOT / 'raw-workspace-checkpoint.manifest.json'
SHARD_DIR = ROOT / 'raw-workspace-checkpoint.shards'
START = time.monotonic()

def need(v, reason):
    if not v: raise ValueError(reason)

def digest(p):
    need(p.is_file() and not p.is_symlink(), 'missing exact regular file: ' + str(p))
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def run(args, *, cwd=ROOT, timeout=120, env=None, capture=False):
    return subprocess.run(args,cwd=cwd,env=env,timeout=timeout,check=True,text=True,
                          capture_output=capture).stdout if capture else subprocess.run(args,cwd=cwd,env=env,timeout=timeout,check=True)

def git(cwd,*args):
    return run(['git',*args],cwd=cwd,capture=True).strip()

def write_json(p,o):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(o,sort_keys=True,indent=2)+'\n')

def safe_path(root, name):
    rel=Path(name)
    need(not rel.is_absolute() and '..' not in rel.parts and name != '', 'invalid source path')
    p=root/rel
    need(p.resolve().is_relative_to(root.resolve()), 'source path escapes checkout')
    return p

def gate():
    need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2','wrong project/branch')
    need(os.environ.get('CIRCLE_JOB') in ('m159-source-bootstrap','m159-source-readback'),'wrong source-only job')
    need(not any(k.startswith('RAWS_') and any(t in k for t in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'signing material prohibited')
    head=git(ROOT,'rev-parse','HEAD')
    need(head==os.environ.get('CIRCLE_SHA1') and git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,AUDIT_PARENT],'wrong exact migration parent')
    need(git(ROOT,'rev-parse',PARENT+'^{tree}')==PARENT_TREE and git(ROOT,'rev-parse',AUDIT_PARENT+'^{tree}')==AUDIT_PARENT_TREE and git(ROOT,'rev-list','--parents','-n','1',AUDIT_PARENT).split()==[AUDIT_PARENT,PARENT],'wrong parent tree')
    need(set(git(ROOT,'diff','--no-renames','--name-status',AUDIT_PARENT,head).splitlines())=={'M\tci/upgrade159/source_preflight.py','A\tci/upgrade159/source_shards.py'},'unexpected source-only correction')
    need(set(git(ROOT,'diff','--no-renames','--name-status',PARENT,head).splitlines())==EXPECTED_DIFF,'unexpected change outside source-only lane')
    need(digest(ROOT/'raws-adblock/production-restore-recipe.json')==PROD_RECIPE_SHA,'old recipe drift')
    need(digest(ROOT/'ci/experiments/raws-1538-ubo-apk/build.py')==OLD_BUILD_SHA,'old verified product recipe drift')
    lock=json.loads((HERE/'source_lock.json').read_text())
    need(lock['chromium']['revision']==TARGET and lock['chromium']['version']==VERSION and lock['depot_tools']['revision']==DEPOT and lock['gclient_custom_vars']=={'checkout_pgo_profiles':True},'wrong upstream lock')
    need(lock['chromium']['repository']==CHROMIUM and lock['depot_tools']['repository']==DEPOT_URL,'wrong upstream host')
    return lock

def verify_source(lock):
    src=WORK/'src'
    need(git(src,'rev-parse','HEAD')==TARGET and git(WORK/'depot_tools','rev-parse','HEAD')==DEPOT,'wrong upstream source/tool checkout')
    need(not git(src,'diff','HEAD','--name-only'),'upstream tracked source unexpectedly modified')
    need(not (src/'brave').exists() and not (src/'out').exists(),'unexpected feature or build output')
    for row in lock['reviewed_source_files']:
        need(digest(safe_path(src,row['path']))==row['sha256'],'upstream blob mismatch: '+row['path'])
    need((src/'chrome/VERSION').read_text()=='MAJOR=159\nMINOR=0\nBUILD=8154\nPATCH=113\n','VERSION mismatch')

def compare_recipe(src, recipe):
    rows=[]; counts={}
    for name, old in sorted(recipe['files'].items()):
        p=safe_path(src,name)
        pre=old['before_sha256']
        if p.is_symlink():
            state='symlink_review'
        elif not p.exists():
            state='new_absent' if pre is None else 'upstream_missing'
        elif not p.is_file():
            state='type_conflict'
        elif pre is None:
            state='new_collision'
        else:
            state='unchanged_preimage' if digest(p)==pre else 'upstream_changed'
        counts[state]=counts.get(state,0)+1
        if state not in ('new_absent','unchanged_preimage'):
            rows.append({'path':name,'status':state,'old_preimage_sha256':pre,'m159_sha256':digest(p) if p.is_file() and not p.is_symlink() else None})
    return {'base_recipe_entries':len(recipe['files']),'status_counts':counts,'review_paths':rows,'scope':'exact base restore overlay only; later #2017 stages need separate materialization/three-way port','apk_produced':False}

def bootstrap(lock):
    ART.mkdir(parents=True,exist_ok=True)
    need(shutil.disk_usage(ROOT).free>=100*1024**3,'100 GiB free required for clean engine sync')
    need(not WORK.exists() and not MANIFEST.exists() and not SHARD_DIR.exists(),'source-only lane must start from empty workspace')
    ref='refs/tags/'+VERSION
    refs=run(['git','ls-remote',CHROMIUM,ref,ref+'^{}'],capture=True,timeout=90).splitlines()
    vals={p.split()[1]:p.split()[0] for p in refs if len(p.split())==2}
    need(vals.get(ref+'^{}',vals.get(ref))==TARGET,'canonical tag mismatch')
    WORK.mkdir(parents=True)
    (WORK/'.raw-sandium-workspace').touch()
    depot=WORK/'depot_tools'
    run(['git','init',str(depot)])
    run(['git','-C',str(depot),'remote','add','origin',DEPOT_URL])
    run(['git','-C',str(depot),'fetch','--depth=1','--no-tags','origin',DEPOT],timeout=180)
    run(['git','-C',str(depot),'checkout','--detach',DEPOT])
    need(git(depot,'rev-parse','HEAD')==DEPOT,'depot_tools pin mismatch')
    env=dict(os.environ,PATH=str(depot)+os.pathsep+os.environ['PATH'],DEPOT_TOOLS_UPDATE='0',GIT_TERMINAL_PROMPT='0')
    cfg='solutions = '+repr([{'name':'src','url':CHROMIUM,'managed':False,'custom_deps':{},'custom_vars':lock['gclient_custom_vars']}])+"\ntarget_os = ['android']\n"
    (WORK/'.gclient').write_text(cfg)
    run(['timeout','--signal=TERM','--kill-after=30s','25m',str(depot/'gclient'),'sync','--nohooks','--no-history','--revision','src@'+TARGET],cwd=WORK,env=env,timeout=1590)
    verify_source(lock)
    recipe=json.loads((ROOT/'raws-adblock/production-restore-recipe.json').read_text())
    need(recipe['chromium_revision']=='52bdd21723d5db0c9ab11716d38feac74828cf84','wrong old base')
    report=compare_recipe(WORK/'src',recipe)
    write_json(ART/'base-overlay-drift.json',report)
    print('M159_SOURCE_VERIFIED '+json.dumps(report['status_counts'],sort_keys=True),flush=True)
    meta=WORK/'.sandium';meta.mkdir()
    (meta/'checkpoint-manifest.txt').write_text('PRODUCT=SandiumM159SourceOnly\nCHROMIUM='+TARGET+'\nDEPOT_TOOLS='+DEPOT+'\nLOCK_SHA256='+digest(HERE/'source_lock.json')+'\n')
    remaining=int(3300-(time.monotonic()-START)-180)
    need(remaining>=180,'insufficient source archive budget')
    run(['timeout','--kill-after=30s',str(remaining),sys.executable,'-u',str(SHARDS),'archive','--root',str(ROOT),'--workers','8'],timeout=remaining+40)
    run([sys.executable,'-u',str(SHARDS),'verify','--root',str(ROOT)],timeout=240)
    rec={'schema':'sandium-m159-source-v1','checkout':os.environ['CIRCLE_SHA1'],'parent':PARENT,'chromium':TARGET,'version':VERSION,'depot_tools':DEPOT,'lock_sha256':digest(HERE/'source_lock.json'),'manifest_sha256':digest(MANIFEST),'base_overlay_drift_sha256':digest(ART/'base-overlay-drift.json'),'source_only':True,'compile_attempted':False,'apk_produced':False}
    write_json(ART/'source-receipt.json',rec)
    print('M159_SOURCE_ARCHIVE_READY '+rec['manifest_sha256'],flush=True)

def readback(lock):
    rec=json.loads((ART/'source-receipt.json').read_text())
    need(rec['checkout']==os.environ['CIRCLE_SHA1'] and rec['parent']==PARENT and rec['chromium']==TARGET and rec['depot_tools']==DEPOT and rec['lock_sha256']==digest(HERE/'source_lock.json') and rec['source_only'] is True and rec['apk_produced'] is False,'wrong source receipt')
    need(digest(MANIFEST)==rec['manifest_sha256'],'restored manifest digest mismatch')
    need(not WORK.exists(),'source readback requires fresh worker')
    run([sys.executable,'-u',str(SHARDS),'restore','--root',str(ROOT)],timeout=900)
    verify_source(lock)
    write_json(ART/'readback-proof.json',{'source_receipt_sha256':digest(ART/'source-receipt.json'),'manifest_sha256':digest(MANIFEST),'physical_key':'sandium-m159-source-v1-'+TARGET+'-'+os.environ['CIRCLE_SHA1'],'verified':True,'compile_attempted':False,'apk_produced':False})
    print('M159_SOURCE_FRESH_READBACK_PASS',flush=True)

def selftest():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        r=Path(d); (r/'same').write_bytes(b'a'); (r/'changed').write_bytes(b'b'); (r/'collision').write_bytes(b'x')
        h=hashlib.sha256(b'a').hexdigest()
        out=compare_recipe(r,{'files':{'same':{'before_sha256':h},'changed':{'before_sha256':h},'missing':{'before_sha256':h},'new':{'before_sha256':None},'collision':{'before_sha256':None}}})
        need(out['status_counts']=={'upstream_changed':1,'new_collision':1,'upstream_missing':1,'new_absent':1,'unchanged_preimage':1},'self-test mismatch')
        try:safe_path(r,'../escaped');raise AssertionError('path escape accepted')
        except ValueError:pass
    print('M159_SOURCE_PREFLIGHT_SELFTEST_PASS')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['selftest','bootstrap','readback']);a=p.parse_args()
    if a.mode=='selftest':selftest()
    else:
        l=gate()
        if a.mode=='bootstrap':bootstrap(l)
        else:readback(l)
