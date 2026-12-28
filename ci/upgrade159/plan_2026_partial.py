#!/usr/bin/env python3
"""Read-only review of exact 2506-row partial #2026 export while seven-path correction builds."""
import hashlib,json,os,subprocess,sys,urllib.request,zipfile
from pathlib import Path
import source_readback_2021 as rb
import merge_feature_overlay as mp
ROOT=Path(__file__).resolve().parents[2];HERE=ROOT/'ci/upgrade159';ART=ROOT/'artifacts/m159-merge-review'
PARENT='981bcb9c315275aaf79f560e38900188d858ca19';TREE='dc26ca3cb5b8889b6ca8094dff797548ff553c2a';BRANCH='experiment/sandium-m159-merge-review-dec28'
PROOF=HERE/'source_readback_2025.json';PROOF_SHA='9bcb6a973d109a424751ab9b2bdaf47e81cedfe8ed9b6e4e6eed5a104c7db7f9'
PARTIAL_URL='https://output.circle-artifacts.com/output/job/34de749a-269c-4cbc-a694-63e1acd4609b/artifacts/0/sandium-m159-overlay/overlay.zip';PARTIAL_BYTES=23475931

def gate():
    rb.need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB')=='m159-merge-review-only','wrong review job')
    rb.need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'signing credentials prohibited')
    head=rb.git(ROOT,'rev-parse','HEAD');rb.need(head==os.environ['CIRCLE_SHA1'] and rb.git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,PARENT] and rb.git(ROOT,'rev-parse',PARENT+'^{tree}')==TREE,'wrong exact readback parent')
    rb.need(set(rb.git(ROOT,'diff','--no-renames','--name-status',PARENT,head).splitlines())=={'M\t.circleci/config.yml','A\tci/upgrade159/source_readback_2025.json','A\tci/upgrade159/merge_feature_overlay.py','A\tci/upgrade159/plan_2026_partial.py'},'unexpected review-only delta')
    rec,lock=rb.trusted_inputs();rb.need(rb.sha(PROOF)==PROOF_SHA,'wrong source readback proof')
    p=json.loads(PROOF.read_text());rb.need(p['audit_checkout']==PARENT and p['producer_checkout']==rb.PRODUCER and p['physical_key']==rb.KEY and p['manifest_sha256']==rec['manifest_sha256'] and p['verified'] is True and p['fresh_worker_restored'] is True and not p['apk_produced'],'invalid immutable source proof')
    return rec,lock

def merge(rec,lock):
    rb.need(not rb.WORK.exists() and rb.sha(rb.MANIFEST)==rec['manifest_sha256'],'wrong archive or pre-existing worktree')
    subprocess.run([sys.executable,'-u',str(HERE/'source_shards.py'),'restore','--root',str(ROOT)],check=True,timeout=1200)
    src=rb.WORK/'src'
    for path,revision in [(src,rb.TARGET),(rb.WORK/'depot_tools',rb.DEPOT),(src/'v8',rb.V8)]:rb.need(rb.git(path,'rev-parse','HEAD')==revision,'source head mismatch')
    for row in lock['reviewed_source_files']:rb.need(rb.sha(src/row['path'])==row['sha256'],'review source hash mismatch')
    rb.need(not (src/'out').exists() and not (src/'brave').exists(),'unexpected build/feature output')
    ART.mkdir(parents=True,exist_ok=False);overlay=ART/'input-overlay.zip'
    with urllib.request.urlopen(PARTIAL_URL,timeout=180) as response,overlay.open('xb') as f:
        total=0
        while b:=response.read(1024*1024):
            total+=len(b);rb.need(total<=PARTIAL_BYTES,'oversize exact overlay');f.write(b)
    rb.need(total==PARTIAL_BYTES and rb.sha(overlay)==mp.PARTIAL_SHA,'wrong exact historical partial export bytes')
    result=ART/'review';report=mp.plan(src,overlay,result,mp.PARTIAL_SHA,ROOT/'raws-adblock/production-restore-recipe.json',review_partial=True)
    output=ART/'merge-review.zip'
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
        for p in sorted(result.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(result).as_posix())
    print('M159_PARTIAL_REVIEW_COMPLETE (NOT BUILD ADMISSION) '+json.dumps(report['counts'],sort_keys=True)+' sha='+rb.sha(output),flush=True)

if __name__=='__main__':
    if sys.argv[1:]==['preflight']:
        gate();rb.preflight()
    elif sys.argv[1:]==['review']:
        merge(*gate())
    else:raise ValueError('invalid mode')
