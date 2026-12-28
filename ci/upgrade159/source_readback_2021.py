#!/usr/bin/env python3
"""Verify immutable #2021 M159 source on a fresh worker, without syncing or compiling."""
import hashlib,json,os,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; HERE=ROOT/'ci/upgrade159'; WORK=ROOT/'work/source'
PRODUCER='0e761798912093dc26a1def5232b0d05ea8146ba'; TREE='8ca62d89790c0af1cddc7f8a206a1b9f9436b5f7'
TARGET='d5259508ce2741a8a95a777bc5322901f84ffbf2'; DEPOT='f16280dcfa3b87960a46ddd57f019f0f6a66c683'; V8='ac27cdef9f6b34eb0df0842974001cc4fcca4dbc'
PARENT='5b15a87df6afb4fdbbe5482f4f9fdc461911e91c'; BRANCH='experiment/sandium-m159-source-readback-dec28'
KEY='sandium-m159-source-v1-'+TARGET+'-'+PRODUCER
RECEIPT=HERE/'source_receipt_2021.json'; MANIFEST=ROOT/'raw-workspace-checkpoint.manifest.json'; SHARDS=ROOT/'raw-workspace-checkpoint.shards'
PINS={'source_preflight.py':'15ebaaa4788b6220733db57e467b4acf06521d1a694ccf92895a43b3b4f508b0','source_shards.py':'db715f563b46a62848d5b42ce1849f28d535da8188aa72ca5d5ab14b924f291c','source_lock.json':'3c305af9e83b20330d402396bf5ab6c18b9b99ae109f2530c573f769a13e899d','source_receipt_2021.json':'8cb927fc38397c6bccebf3d5e4bd55689bbbf08aa3c319efdf008572f9ed36dd'}

def need(v,m):
    if not v:raise ValueError(m)
def sha(p):
    need(p.is_file() and not p.is_symlink(),'expected regular file: '+str(p))
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def git(root,*args,timeout=120):return subprocess.check_output(['git','-C',str(root),*args],text=True,timeout=timeout).strip()
def tracked_clean(src):
    # Gitlink targets are verified through exact source archive SHA and explicit V8/depot pins.
    # Do not duplicate recursively expensive nested repo scans after extraction.
    return not git(src,'-c','core.preloadindex=true','-c','core.fsmonitor=false','diff','--ignore-submodules=all','--no-renames','--no-ext-diff','HEAD','--name-only','--',timeout=600)
def trusted_inputs():
    for n,h in PINS.items():need(sha(HERE/n)==h,'immutable source input mismatch: '+n)
    rec=json.loads(RECEIPT.read_text());lock=json.loads((HERE/'source_lock.json').read_text())
    need(rec=={'apk_produced':False,'base_overlay_drift_sha256':'c792556a68f20daa12ca58f5f601f7b13d9a1125302959bc75f421f9c6ef8eae','checkout':PRODUCER,'chromium':TARGET,'compile_attempted':False,'depot_tools':DEPOT,'lock_sha256':PINS['source_lock.json'],'manifest_sha256':'f84204de72b8e9ff065c02fde68dd244f58bbc269f52addd9f18ef728ba80a4c','parent':PARENT,'schema':'sandium-m159-source-v1','source_only':True,'version':'159.0.8154.113'},'wrong immutable producer receipt')
    return rec,lock

def gate():
    need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB')=='m159-source-readback-only','wrong readback job')
    need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'signing credentials prohibited')
    head=git(ROOT,'rev-parse','HEAD');need(head==os.environ['CIRCLE_SHA1'] and git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,PRODUCER] and git(ROOT,'rev-parse',PRODUCER+'^{tree}')==TREE,'wrong exact parent')
    need(set(git(ROOT,'diff','--no-renames','--name-status',PRODUCER,head).splitlines())=={'M\t.circleci/config.yml','A\tci/upgrade159/source_readback_2021.py','A\tci/upgrade159/source_receipt_2021.json'},'unexpected readback delta')
    return head,*trusted_inputs()

def preflight():
    for p in (WORK,MANIFEST,SHARDS):need(not p.exists() and not p.is_symlink(),'fresh worker already has source/cache')
    print('M159_READBACK_FRESH_WORKER_PRE_RESTORE_ABSENT',flush=True)

def readback(head,rec,lock):
    need(not WORK.exists(),'fresh worker source already extracted')
    need(sha(MANIFEST)==rec['manifest_sha256'],'archive manifest mismatch')
    subprocess.run([sys.executable,'-u',str(HERE/'source_shards.py'),'restore','--root',str(ROOT)],check=True,timeout=1200)
    src=WORK/'src'
    for path,revision in [(src,TARGET),(WORK/'depot_tools',DEPOT),(src/'v8',V8)]:need(git(path,'rev-parse','HEAD')==revision,'source repository head mismatch: '+str(path))
    need(not (src/'out').exists() and not (src/'brave').exists(),'non-stock output/overlay exists')
    print('M159_READBACK_CANONICAL_HEADS_VERIFIED',flush=True)
    need(tracked_clean(src),'upstream tracked source modified')
    for row in lock['reviewed_source_files']:
        p=src/row['path'];need(p.resolve().is_relative_to(src.resolve()) and sha(p)==row['sha256'] and p.stat().st_size==row['bytes'],'source blob mismatch: '+row['path'])
    need((src/'chrome/VERSION').read_text()=='MAJOR=159\nMINOR=0\nBUILD=8154\nPATCH=113\n','VERSION mismatch')
    proof={'schema':'sandium-m159-source-readback-v2','audit_checkout':head,'producer_checkout':PRODUCER,'chromium':TARGET,'depot_tools':DEPOT,'v8':V8,'source_receipt_sha256':PINS['source_receipt_2021.json'],'manifest_sha256':rec['manifest_sha256'],'physical_key':KEY,'verified':True,'fresh_worker_restored':True,'root_tracked_clean':True,'compile_attempted':False,'apk_produced':False}
    p=ROOT/'artifacts/m159-source/readback-proof.json';p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(proof,sort_keys=True,indent=2)+'\n');print('M159_SOURCE_FRESH_READBACK_PASS',flush=True)

def selftest():
    trusted_inputs()
    with tempfile.TemporaryDirectory() as d:
        p=Path(d);subprocess.run(['git','init','-q',str(p)],check=True);(p/'x').write_text('a');subprocess.run(['git','-C',str(p),'add','x'],check=True);subprocess.run(['git','-C',str(p),'-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','fixture'],check=True);need(tracked_clean(p),'clean fixture failed');(p/'x').write_text('b');need(not tracked_clean(p),'mutated tracked bytes not rejected')
    print('M159_READBACK_SELFTEST_PASS')
if __name__=='__main__':
    if sys.argv[1:]==['selftest']:selftest()
    else:
        head,rec,lock=gate()
        if sys.argv[1:]==['preflight']:preflight()
        elif sys.argv[1:]==['readback']:readback(head,rec,lock)
        else:raise ValueError('invalid mode')
