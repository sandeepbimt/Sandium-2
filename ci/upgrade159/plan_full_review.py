#!/usr/bin/env python3
"""Complete source review/packing; no compile or APK creation."""
import base64,io,json,os,subprocess,sys,urllib.request,zipfile
from pathlib import Path
import source_readback_2021 as rb
import merge_feature_overlay as mp
import pack_reviewed_overlay as pack
ROOT=Path(__file__).resolve().parents[2];HERE=ROOT/'ci/upgrade159';ART=ROOT/'artifacts/m159-full-review'
PARENT='5fc80bef32f4bc92a5fe1d358d1da48dffbd1187';TREE='35ab12ac9aa0ca8c0df7360d278f216c0d894bf3';BRANCH='experiment/sandium-m159-merge-review-dec28'
FULL_URL='https://output.circle-artifacts.com/output/job/1e26c909-fa07-4f4f-804a-9408f346bfe1/artifacts/0/sandium-m159-overlay/overlay.zip';FULL_BYTES=23677595;FULL_SHA='6cac86367d70b94d7f5dd3921a986bbca53cd49d7b737212a5138ca76233a45c'
PRIOR_URL='https://output.circle-artifacts.com/output/job/3f51a081-7872-48fa-be60-2ab3f0e3b66c/artifacts/0/sandium-m159-merge-review/merge-review.zip';PRIOR_BYTES=22084244;PRIOR_SHA='179b248385d5e4d44c9e5f8852a0d0aef4460d416992564c6065d9e646cdadb1'
PROOF_SHA='9bcb6a973d109a424751ab9b2bdaf47e81cedfe8ed9b6e4e6eed5a104c7db7f9'
INPUTS_SHA='0d050b3ae307778092d2bb422bda57c58c6efbeb431965e0713c35bd7c9d532e'
ALLOWED_DELTA={'M\t.circleci/config.yml','A\tci/upgrade159/plan_full_review.py','A\tci/upgrade159/pack_reviewed_overlay.py','A\tci/upgrade159/review-inputs.b64'}
def gate():
    rb.need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB')=='m159-full-source-review','wrong review job')
    rb.need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'signing credentials prohibited')
    head=rb.git(ROOT,'rev-parse','HEAD');rb.need(head==os.environ['CIRCLE_SHA1'] and rb.git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,PARENT] and rb.git(ROOT,'rev-parse',PARENT+'^{tree}')==TREE,'wrong exact partial-review parent')
    rb.need(set(rb.git(ROOT,'diff','--no-renames','--name-status',PARENT,head).splitlines())==ALLOWED_DELTA,'unexpected review-only delta')
    rec,lock=rb.trusted_inputs();p=HERE/'source_readback_2025.json';rb.need(rb.sha(p)==PROOF_SHA,'wrong source readback proof')
    p=json.loads(p.read_text());rb.need(p['audit_checkout']=='981bcb9c315275aaf79f560e38900188d858ca19' and p['producer_checkout']==rb.PRODUCER and p['physical_key']==rb.KEY and p['manifest_sha256']==rec['manifest_sha256'] and p['verified'] is True and p['fresh_worker_restored'] is True and not p['apk_produced'],'invalid immutable source proof')
    return rec,lock
def download(url,path,size,h):
    with urllib.request.urlopen(url,timeout=180) as response,path.open('xb') as f:
        total=0
        while b:=response.read(1024*1024):
            total+=len(b);rb.need(total<=size,'oversize exact artifact');f.write(b)
    rb.need(total==size and rb.sha(path)==h,'wrong exact artifact bytes')
def extract_inputs(dest):
    payload=base64.b64decode((HERE/'review-inputs.b64').read_text().strip(),validate=True)
    rb.need(pack.sha(payload)==INPUTS_SHA,'wrong review inputs')
    expected={'stability-resolutions.json','native-resolutions.json','added-seven-resolutions.json','java/assigned.json','java/resolve_java.py','java/port_undo.py','java/undo-m159-upstream.java'}
    with zipfile.ZipFile(io.BytesIO(payload)) as z:
        rb.need(len(z.namelist())==len(expected) and set(z.namelist())==expected,'wrong owned review inputs')
        for name in sorted(expected):
            f=dest/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(z.read(name))
def review(rec,lock):
    rb.need(not rb.WORK.exists() and rb.sha(rb.MANIFEST)==rec['manifest_sha256'],'wrong archive or pre-existing worktree')
    subprocess.run([sys.executable,'-u',str(HERE/'source_shards.py'),'restore','--root',str(ROOT)],check=True,timeout=1200)
    src=rb.WORK/'src'
    for path,revision in [(src,rb.TARGET),(rb.WORK/'depot_tools',rb.DEPOT),(src/'v8',rb.V8)]:rb.need(rb.git(path,'rev-parse','HEAD')==revision,'source head mismatch')
    for row in lock['reviewed_source_files']:rb.need(rb.sha(src/row['path'])==row['sha256'],'review source hash mismatch')
    rb.need(not (src/'out').exists() and not (src/'brave').exists(),'unexpected build/feature output')
    ART.mkdir(parents=True,exist_ok=False);overlay=ART/'input-overlay.zip';prior=ART/'prior-review.zip'
    download(FULL_URL,overlay,FULL_BYTES,FULL_SHA);download(PRIOR_URL,prior,PRIOR_BYTES,PRIOR_SHA)
    result=ART/'review';report=mp.plan(src,overlay,result,FULL_SHA,ROOT/'raws-adblock/production-restore-recipe.json')
    # Preserve exact plan and conflict material even if a newly detected conflict blocks packing.
    with zipfile.ZipFile(ART/'merge-review.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
        for p in sorted(result.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(result).as_posix())
    print('M159_COMPLETE_MERGE_PLAN '+json.dumps(report['counts'],sort_keys=True),flush=True)
    inputs=ART/'inputs';extract_inputs(inputs)
    pack.pack(src,result,prior,inputs,ART/'reviewed-overlay.zip')
if __name__=='__main__':
    if sys.argv[1:]==['preflight']:gate();rb.preflight()
    elif sys.argv[1:]==['review']:review(*gate())
    else:raise ValueError('invalid mode')
