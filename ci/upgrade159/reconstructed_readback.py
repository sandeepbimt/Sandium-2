#!/usr/bin/env python3
"""Independent, no-compile verification of reconstructed #2046 full backup."""
import os,sys,json,hashlib,subprocess
from pathlib import Path
import full_workspace_backup as b
import reconstruct_full_backup as reconstruction

ROOT=Path(__file__).resolve().parents[2]
BRANCH='experiment/sandium-m159-reconstructed-readback-dec29'
PRODUCER='44714e69e51d418290024970f31e7413a9451d09'
PRODUCER_TREE='5b34cea6273b85fa7d8ea8daf164a413d3c7cc26'
PRODUCER_CONFIG='2ac3d55f6ce799dd3efe096c54ef2376a91ad918'
RECOVERY='f4810e59d43cd87ccb5b94070867afc5b3005a38'
RECOVERY_TREE='f41f2961c1fee18bc476a012664fac5e6fc89394'
RECOVERY_CONFIG='53206dda62b33403d03eb8ec6aebdee91ff586e6'
CONFIG='81721cc893e25bf5b7f9a3a3836654e157d243b5'
HELPER_SHA='d1c836bb6479a0cd3a2386441525482db6c9301a4672f0e708d8dceb6761a7ee'
RECEIPT_SHA='4af57be093b2252cde1951bedc948cbff36515b8196a11d3d81a3b3b95cac8a2'
APK_SHA='31134010109afec7297d3c93d3d8ef4efe4bd7ee62d0bd13b9c304c717d856a6'
COMPILED_SHA='cdc582387ab548a2aaadc6441d3ff2944584a39628efac6eb6d5f80796934d43'
APK_RECEIPT_SHA='725b7db1470de3bd8bada5976ae2003a056e208917fed9632f913fa36861dc89'
KEY='sandium-m159-reconstructed-v1-'+b.CHROMIUM+'-'+RECOVERY
PINS_SHA='73bfb1f1ead4d226eaa7de79da01e14ae444a457dbfb6607f95cbfa800fd3e79'
PINS=ROOT/'ci/upgrade159/reconstruction-proof-pins.json'
RECEIPT_PATH=ROOT/'ci/upgrade159/reconstructed-producer-receipt.json'
WORK=ROOT/'work/source'
REPORT=ROOT/'artifacts/m159-reconstructed-readback'
DELTA={'M\t.circleci/config.yml','A\tci/upgrade159/reconstructed_readback.py','A\tci/upgrade159/reconstructed-producer-receipt.json'}
def gate():
    b.need(RECEIPT_SHA is not None,'HOLD: no exact reconstructed producer receipt admitted')
    b.need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB')=='m159-reconstructed-readback','wrong isolated readback lane')
    b.need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'signing credentials prohibited')
    os.environ.pop('BUILDBUDDY_API_KEY',None)
    head=b.git(ROOT,'rev-parse','HEAD')
    b.need(head==os.environ['CIRCLE_SHA1'] and b.git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,RECOVERY] and b.git(ROOT,'rev-parse',RECOVERY+'^{tree}')==RECOVERY_TREE,'wrong exact reconstruction ancestry')
    b.need(b.git(ROOT,'rev-parse',RECOVERY+':.circleci/config.yml')==RECOVERY_CONFIG and b.git(ROOT,'rev-parse',PRODUCER+'^{tree}')==PRODUCER_TREE and b.git(ROOT,'rev-parse',PRODUCER+':.circleci/config.yml')==PRODUCER_CONFIG,'wrong original producer lineage')
    b.need(b.git(ROOT,'rev-parse',head+':.circleci/config.yml')==CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',RECOVERY,head).splitlines())==DELTA,'wrong readback-only reviewed delta')
    b.need(b.sha(Path(b.__file__))==HELPER_SHA and b.sha(Path(reconstruction.__file__))=='cef619f11adebe681ca21f22f1600869fb20242b2362ae947829e9637ddfe970' and b.sha(PINS)==PINS_SHA and b.sha(RECEIPT_PATH)==RECEIPT_SHA,'wrong exact helper or admitted receipt')
    r=b.js(RECEIPT_PATH)
    expected={'schema':'sandium-m159-full-workspace-receipt-v1','producer_checkout':PRODUCER,'producer_tree':PRODUCER_TREE,'producer_config_blob':PRODUCER_CONFIG,'producer_pipeline_number':2046,'reconstruction_checkout':RECOVERY,'physical_key':KEY,'chromium':b.CHROMIUM,'depot':b.DEPOT,'v8':b.V8,'output_name':b.OUTPUT,'completed_output_receipt_sha256':COMPILED_SHA,'final_apk_receipt_sha256':APK_RECEIPT_SHA,'full_workspace_archive_created':True,'fresh_worker_readback_verified':False,'runtime_verified':False,'original_worker_snapshot':False}
    b.need(all(r.get(k)==v for k,v in expected.items()) and r['output_proof']['apk_sha256']==APK_SHA and r['workspace_absolute_path']==str(WORK),'wrong exact reconstructed receipt identity')
    return r

def verified_folder(r):
    src=b.source_identity(WORK)
    folder,meta=b.verify_bundle(WORK,r['proof_bundle_sha256'])
    b.need(meta['checkout']==PRODUCER and meta['tree']==PRODUCER_TREE and meta['config_blob']==PRODUCER_CONFIG and meta['reconstruction_checkout']==RECOVERY and meta['original_worker_snapshot'] is False and meta['apk_sha256']==APK_SHA,'wrong reconstructed proof bundle lineage')
    # Cross-verify each original producer artifact against independent pins.
    pins=b.js(PINS)
    for name,row in pins.items():
        dest='completed-output-receipt.json' if name=='completed-checkpoint.json' else name
        p=b.safe(folder,dest)
        b.need(b.sha(p)==row['sha256'] and p.stat().st_size==row['bytes'],'wrong original producer proof '+name)
    b.need(b.sha(ROOT/'ci/upgrade159/full_mode.py')==meta['driver_sha256'] and b.sha(ROOT/'ci/upgrade159/full_admission.json')==meta['admission_sha256'] and b.sha(folder/'full-admission.json')==meta['admission_sha256'],'restore driver/admission changed')
    b.need(b.sha(folder/'reconstruction-proof.json')=='3b5b24516c76f89024f899a344f8fd90b08fef63373765ebd2ed0008518b5b08','wrong independently fetched reconstruction proof')
    report=b.js(folder/'reconstruction-proof.json')
    b.need(report['original_worker_snapshot'] is False and report['reconstruction_checkout']==RECOVERY and report['producer_checkout']==PRODUCER and report['compile_attempted'] is False and report['signing_attempted'] is False and report['output_proof']==r['output_proof'],'wrong actual reconstruction proof')
    import full_mode
    full_mode.verify_clang_package(src/'third_party/llvm-build/Release+Asserts')
    b.need(b.credential_free_workspace(WORK)==meta['credential_free_git_configs_verified'],'restored Git config audit differs')
    count=b.check_postimages(src,folder);outputs=b.check_outputs(src,folder,APK_SHA)
    b.need(count==r['source_postimages_verified'] and outputs==r['output_proof'],'restored exact source/native output proof differs')
    sys.path.insert(0,str(ROOT/'ci/experiments/raws-1538-ubo-apk'))
    import slice_state
    links,ignored=slice_state.outside_links(src/'out'/b.OUTPUT,WORK)
    b.need(links==meta['checkout_bound_output_links'] and not ignored and not b.transient_remote_logs(src/'out'/b.OUTPUT,ignored),'wrong restored source-bound output links or transient logs')
    return src,folder,count,outputs

def restore(r):
    b.need(not WORK.exists() and not WORK.is_symlink(),'fresh worker required')
    b.need(b.sha(ROOT/b.RECEIPT)==RECEIPT_SHA and b.sha(ROOT/b.MANIFEST)==r['manifest_sha256'],'wrong immutable restored receipt or manifest')
    codec=b.load_codec(ROOT);manifest,_=codec.load_manifest(ROOT)
    b.need(manifest['checkpoint_manifest']['PRODUCT']==b.PRODUCT and manifest['checkpoint_manifest']['APK_SHA256']==APK_SHA and manifest['archive_bytes']==r['archive_bytes'] and len(manifest['shards'])==r['shard_count'],'wrong reconstructed manifest')
    codec.restore(ROOT,8)
    src,folder,count,outputs=verified_folder(r)
    signer=reconstruction.verify_signing(src,src/'out'/b.OUTPUT/'apks/ChromePublic.apk')
    result={'schema':'sandium-m159-reconstructed-readback-data-v1','producer_checkout':PRODUCER,'reconstruction_checkout':RECOVERY,'producer_receipt_sha256':RECEIPT_SHA,'physical_key':KEY,'manifest_sha256':r['manifest_sha256'],'archive_bytes':r['archive_bytes'],'shard_count':r['shard_count'],'source_postimages_verified':count,'output_proof':outputs,'apk_signer_sha256':signer,'fresh_worker_data_restore_verified':True,'original_worker_snapshot':False,'compile_attempted':False,'signing_attempted':False,'runtime_verified':False,'unchanged_target_reuse_verified':False}
    REPORT.mkdir(parents=True,exist_ok=True);b.write(REPORT/'readback-data-proof.json',result)
    print('M159_RECONSTRUCTED_FULL_WORKSPACE_DATA_RESTORED_VERIFIED',flush=True)

def dryrun(r):
    result=b.js(REPORT/'readback-data-proof.json')
    b.need(result['fresh_worker_data_restore_verified'] is True and result['producer_receipt_sha256']==RECEIPT_SHA and result['output_proof']==r['output_proof'],'missing prior independent restore proof')
    src,folder,_,outputs=verified_folder(r)
    result['unchanged_target_reuse']=b.verify_unchanged_target_reuse(src,folder,APK_SHA)
    result['unchanged_target_reuse_verified']=True
    result['fresh_worker_readback_verified']=True
    result['schema']='sandium-m159-reconstructed-readback-v1'
    b.write(REPORT/'readback-proof.json',result)
    print('M159_RECONSTRUCTED_FULL_WORKSPACE_FRESH_READBACK_VERIFIED',flush=True)

def main():
    r=gate()
    if sys.argv[1:]==['preflight']:
        for p in (WORK,ROOT/b.SHARDS,ROOT/b.MANIFEST,ROOT/b.RECEIPT):b.need(not p.exists() and not p.is_symlink(),'not a fresh verification worker')
    elif sys.argv[1:]==['restore']:restore(r)
    elif sys.argv[1:]==['dryrun']:dryrun(r)
    else:raise ValueError('unknown readback-only mode')
if __name__=='__main__':main()
