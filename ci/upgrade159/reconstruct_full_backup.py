#!/usr/bin/env python3
"""Reconstruct exact reviewed M159 source with original compiled checkpoint.
This lane never invokes target build, remote execution, or signing. It is not
a byte-for-byte capture of the original worker; its receipt says reconstructed.
"""
import hashlib, json, os, shutil, stat, subprocess, sys, urllib.request, tempfile, re
from pathlib import Path
import full_mode as f
import full_workspace_backup as b

PRODUCER='44714e69e51d418290024970f31e7413a9451d09'
PRODUCER_TREE='5b34cea6273b85fa7d8ea8daf164a413d3c7cc26'
PRODUCER_CONFIG='2ac3d55f6ce799dd3efe096c54ef2376a91ad918'
DRIVER_SHA='a85e23033a99d5b691554b992587c0cb3b45742caa31758babba2793edcb477e'
HELPER_SHA='d1c836bb6479a0cd3a2386441525482db6c9301a4672f0e708d8dceb6761a7ee'
PINS_SHA='73bfb1f1ead4d226eaa7de79da01e14ae444a457dbfb6607f95cbfa800fd3e79'
CONFIG_BLOB='53206dda62b33403d03eb8ec6aebdee91ff586e6'
BRANCH='experiment/sandium-m159-reconstruct-backup-dec29'
BASE='https://output.circle-artifacts.com/output/job/b05ddc4c-2529-4e66-b526-57e651eaedb5/artifacts/0/sandium-m159-full/'
APK_SHA='31134010109afec7297d3c93d3d8ef4efe4bd7ee62d0bd13b9c304c717d856a6'
PARENT='a3f7e829cd9cf2a918fac7d17fbca0d9ee6eab14'
PARENT_TREE='df348a29002656d9e6d0b22d1d4634b3089c5a58'
EXPECT_DELTA={'M\tci/upgrade159/reconstruct_full_backup.py'}
PINS=f.HERE/'reconstruction-proof-pins.json'
PROOF=f.ROOT/'artifacts/m159-recovery-proof'
ORIGINAL=PROOF/'original'
def gate():
    f.need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB')=='m159-reconstruct-backup','wrong reconstruction lane')
    f.need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'recovery must not receive signing credentials')
    # Project-scoped BuildBuddy variables may be injected into all jobs;
    # strip the key before creating subprocess environments. No remote calls.
    os.environ.pop('BUILDBUDDY_API_KEY',None)
    head=f.git(f.ROOT,'rev-parse','HEAD')
    f.need(head==os.environ['CIRCLE_SHA1'] and f.git(f.ROOT,'rev-list','--parents','-n','1',head).split()==[head,PARENT] and f.git(f.ROOT,'rev-parse',PARENT+'^{tree}')==PARENT_TREE and f.git(f.ROOT,'rev-parse',PRODUCER+'^{tree}')==PRODUCER_TREE,'wrong exact producer lineage')
    f.need(f.git(f.ROOT,'rev-parse',head+':.circleci/config.yml')==CONFIG_BLOB and set(f.git(f.ROOT,'diff','--no-renames','--name-status',PARENT,head).splitlines())==EXPECT_DELTA,'wrong reconstruction-only delta')
    f.need(f.sha(Path(f.__file__))==DRIVER_SHA and f.sha(Path(b.__file__))==HELPER_SHA and f.sha(PINS)==PINS_SHA,'wrong original helper or proof pins')
    a=f.load_json(f.HERE/'full_admission.json')
    f.need(f.sha(f.HERE/'full_admission.json')==f.ADMISSION_SHA and a['approved'] and a['mode']=='full','wrong exact original admission')
    for path,h in a['pinned_files'].items():f.need(f.sha(f.safe_path(f.ROOT,path))==h,'original input hash drift '+path)
    return head,a

def fetch_original():
    ORIGINAL.mkdir(parents=True,exist_ok=False)
    pins=f.load_json(PINS)
    expect=set(b.PROOF_FILES)|{'official-inputs-2.json','completed-checkpoint.json'}
    f.need(set(pins)==expect,'wrong exact proof inventory')
    for name, row in pins.items():
        with urllib.request.urlopen(BASE+name,timeout=45) as stream:
            payload=stream.read(row['bytes']+1)
        f.need(len(payload)==row['bytes'] and f.digest(payload)==row['sha256'],'original artifact drift '+name)
        json.loads(payload)
        (ORIGINAL/name).write_bytes(payload)
    shutil.copyfile(f.HERE/'full_admission.json',ORIGINAL/'full-admission.json')

def configured_source(env):
    """Replay only the exact public Siso configuration, no helper execution."""
    import ci_remote as cr
    original=subprocess.check_output(['git','-C',str(f.SRC),'show','HEAD:'+cr.SISO_MAIN],text=True)
    cr.apply_siso(f.SRC,original)
    folder=f.SRC/'build/config/siso'
    backend=folder/'backend_config/google.star'
    helper='/tmp/raws-buildbuddy-credential-helper.py'
    # The public configure script writes this path into .sisoenv; no real
    # credential or helper is supplied, and there is no remote build here.
    env=dict(env,SISO_CREDENTIAL_HELPER=helper,SISO_LIMITS=cr.LIMITS,SISO_REAPI_ADDRESS=cr.ADDRESS,SISO_REAPI_INSTANCE=cr.INSTANCE)
    subprocess.run([sys.executable,str(folder/'configure_siso.py'),'--reapi_instance',cr.INSTANCE,'--reapi_address',cr.ADDRESS,'--reapi_backend_config_path',str(backend),'--credential-helper',helper],cwd=f.SRC,env=env,check=True,timeout=120)
    rc=folder/'.sisorc';rc.write_text(cr.configure_rc(rc.read_text() if rc.is_file() else 'ninja\n'))
    lines=(folder/'.sisoenv').read_text().splitlines()
    f.need(all(x in lines for x in (f'SISO_REAPI_ADDRESS={cr.ADDRESS}',f'SISO_REAPI_INSTANCE={cr.INSTANCE}',f'SISO_CREDENTIAL_HELPER={helper}')) and f.sha(f.SRC/'build/config/siso/main.star')==f.SISO_POST,'wrong exact reconstructed Siso metadata')
    return env

JAVA_SOURCE='import com.android.apksig.ApkVerifier;\nimport java.io.File;\nimport java.security.MessageDigest;\nimport java.util.HexFormat;\nclass VerifyM159Signer {\n  public static void main(String[] args) throws Exception {\n    var result = new ApkVerifier.Builder(new File(args[0])).build().verify();\n    if (!result.isVerified() || result.isVerifiedUsingV31Scheme() || result.getSignerCertificates().size()!=1)\n      throw new IllegalArgumentException("Unexpected APK signer or rotation");\n    String actual=HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(result.getSignerCertificates().get(0).getEncoded()));\n    if (!actual.equals(args[1])) throw new IllegalArgumentException("Unexpected verified signer");\n    System.out.println("SANDIUM_VERIFIED_APK_SIGNER_SHA256="+actual);\n  }\n}\n'

def verify_signing(src,apk):
    # Reuse the exact successful #2046 structured apksig certificate gate.
    # The SDK CLI human-readable digest output is not a stable protocol.
    f.need(f.sha(apk)==APK_SHA,'wrong exact original APK')
    sdk=src/'third_party/android_sdk/public/build-tools/37.0.0'
    jdk=src/'third_party/jdk/current'
    env=dict(os.environ,JAVA_HOME=str(jdk),PATH=str(jdk/'bin')+os.pathsep+os.environ['PATH'])
    subprocess.run([str(sdk/'apksigner'),'verify',str(apk)],env=env,check=True,timeout=120)
    with tempfile.TemporaryDirectory(prefix='m159-verify-reconstructed-signer-') as d:
        java=Path(d)/'VerifyM159Signer.java'
        java.write_text(JAVA_SOURCE,encoding='ascii')
        result=subprocess.check_output([str(jdk/'bin/java'),'--class-path',str(sdk/'lib/apksigner.jar'),str(java),str(apk),f.SIGNER],env=env,text=True,timeout=120)
        f.need(result.strip()=='SANDIUM_VERIFIED_APK_SIGNER_SHA256='+f.SIGNER,'wrong structured verified signer result')
    badging=subprocess.check_output([str(sdk/'aapt2'),'dump','badging',str(apk)],env=env,text=True,timeout=120)
    fields=re.search(r"^package: name='([^']+)' versionCode='([^']+)' versionName='([^']+)'",badging,re.M)
    f.need(fields is not None and fields.groups()==(f.PACKAGE,f.VERSION_CODE,'159.0.8154.113'),'wrong actual reconstructed package/version')
    print('M159_RECONSTRUCTED_SIGNER_AND_VERSION_VERIFIED',flush=True)
    return f.SIGNER

def reconstruct(head,a):
    sys.path[:0]=[str(f.ROOT/'tools'),str(f.ROOT/'ci/experiments/raws-1538-ubo-apk')]
    from ci_remote import bootstrap_depot,run_logged
    from ci_compile import install_host_and_hooks
    from ci_official import verify_official
    import slice_state
    fetch_original()
    f.need(f.sha(f.COMPLETED/'receipt.json')==f.sha(ORIGINAL/'completed-checkpoint.json'),'wrong restored compiled checkpoint receipt')
    done=f.load_json(ORIGINAL/'completed-checkpoint.json')
    expected={'status':'compiled_apk','checkout':PRODUCER,'apk_sha256':APK_SHA,'final_apk_receipt_sha256':f.sha(ORIGINAL/'apk-receipt.json'),'chromium':f.CHROMIUM,'depot':f.DEPOT_PIN,'v8':f.V8,'args_sha256':f.ARGS_SHA,'source_manifest':f.SOURCE_MANIFEST,'admission_sha256':f.ADMISSION_SHA,'overlay_sha256':a['reviewed_overlay']['sha256'],'target':f.APK_TARGET,'output':f.OUT.name}
    f.need(all(done.get(k)==v for k,v in expected.items()),'original compiled receipt differs from reviewed admission')
    f.trusted_source(a)
    f.ART.mkdir(parents=True,exist_ok=False)
    overlay=f.ART/'admitted-overlay.zip';f.download_overlay(a,overlay);rows=f.apply_reviewed_overlay(f.SRC,overlay,a);overlay.unlink()
    for fn in (f.apply_m159_compat_fixes,f.apply_m159_base64_compat,f.apply_m159_style_compat,f.apply_m159_omnibox_scrim_compat,f.apply_m159_extensions_menu_compat,f.apply_m159_sequence_token_compat,f.apply_m159_sheet_back_compat,f.apply_m159_client_hint_map_compat):
        rows=fn(f.SRC,rows,a,f.ART)
    (f.ART/'admitted-overlay-postimages.json').write_text(json.dumps(rows,separators=(',',':'))+'\n')
    f.need(f.sha(f.ART/'admitted-overlay-postimages.json')==f.sha(ORIGINAL/'admitted-overlay-postimages.json'),'reconstructed reviewed source roster differs')
    for name in b.PROOF_FILES:
        if name.startswith('m159-') and (f.ART/name).is_file():
            f.need(f.sha(f.ART/name)==f.sha(ORIGINAL/name),'reconstructed exact compatibility proof differs '+name)
    args=(f.ROOT/'ci/args.gn').read_bytes().rstrip(b'\n')+b'\n\n'+(f.ROOT/'ci/experiments/raws-1538-ubo-apk/args.gn.fragment').read_bytes()
    f.need(f.digest(args)==a['args_sha256'] and not f.OUT.exists(),'wrong reconstructed output args')
    f.OUT.mkdir(parents=True);(f.OUT/'args.gn').write_bytes(args)
    env=dict(os.environ,PATH=str(f.DEPOT)+os.pathsep+os.environ['PATH'],DEPOT_TOOLS_UPDATE='0')
    install_host_and_hooks(1,env,f.ART)
    env=bootstrap_depot(f.DEPOT,f.DEPOT_PIN,env,f.ART,1)
    f.verify_overlay_postimages(f.SRC,rows)
    about=a['about_stage']
    run_logged([sys.executable,str(f.safe_path(f.ROOT,about['path'])),'--source',str(f.SRC),'--pipeline-number','2046','--admission',str(f.HERE/'full_admission.json')],f.ART/'about-stage.log',phase='m159-reconstruct-about',cwd=f.SRC,env=env,check=True)
    f.verify_clang_package(f.SRC/'third_party/llvm-build/Release+Asserts')
    env=configured_source(env)
    run_logged([sys.executable,str(f.HERE/'stage_public_arm64_orderfile_m159.py'),str(f.SRC)],f.ART/'orderfile.log',phase='m159-reconstruct-orderfile',cwd=f.SRC,env=env,check=True)
    stage=a['art']['stage']
    run_logged([sys.executable,str(f.safe_path(f.ROOT,stage['path'])),'--source',str(f.SRC),'--admission',str(f.HERE/'full_admission.json')],f.ART/'art-stage.log',phase='m159-reconstruct-art',cwd=f.SRC,env=env,check=True)
    # Original actual source roster is pinned by externally fetched receipt.
    count=b.check_postimages(f.SRC,ORIGINAL)
    slice_state.restore(f.OUT,f.COMPLETED,done,args,f.WORK)
    outputs=b.check_outputs(f.SRC,ORIGINAL,APK_SHA)
    signer=verify_signing(f.SRC,f.OUT/'apks/ChromePublic.apk')
    official=verify_official(f.SRC,f.DEPOT,f.OUT,env,f.ART,2)
    f.need(official==f.load_json(ORIGINAL/'official-inputs-2.json'),'actual reconstructed official compiler/profile settings differ')
    f.need(f.sha(f.ART/'official-inputs-2.json')==f.sha(ORIGINAL/'official-inputs-2.json'),'official inputs serialized proof differs')
    b.source_identity(f.WORK);configs=b.credential_free_workspace(f.WORK)
    links,ignored=slice_state.outside_links(f.OUT,f.WORK)
    f.need(links==done['checkout_links'],'original output link roster differs')
    ignored=b.transient_remote_logs(f.OUT,ignored)
    report={'schema':'sandium-m159-reconstructed-recovery-v1','producer_checkout':PRODUCER,'producer_tree':PRODUCER_TREE,'producer_config_blob':PRODUCER_CONFIG,'reconstruction_checkout':head,'original_pipeline_number':2046,'source_postimages_verified':count,'output_proof':outputs,'apk_signer_sha256':signer,'original_compiled_receipt_sha256':f.sha(ORIGINAL/'completed-checkpoint.json'),'original_apk_receipt_sha256':f.sha(ORIGINAL/'apk-receipt.json'),'credential_free_git_configs_verified':configs,'checkout_bound_output_links':links,'excluded_transient_output_logs':ignored,'compile_attempted':False,'signing_attempted':False,'runtime_verified':False,'original_worker_snapshot':False}
    b.write(PROOF/'reconstruction-proof.json',report)
    print('M159_ORIGINAL_SOURCE_AND_COMPILED_OUTPUT_RECONSTRUCTED_VERIFIED',flush=True)

def archive(head,a):
    report=f.load_json(PROOF/'reconstruction-proof.json')
    f.need(report['reconstruction_checkout']==head and report['output_proof']==b.check_outputs(f.SRC,ORIGINAL,APK_SHA) and report['source_postimages_verified']==b.check_postimages(f.SRC,ORIGINAL),'reconstructed verification changed')
    f.need(shutil.disk_usage(f.ROOT).free>=32*1024**3,'under 32GiB free for reconstructed archive')
    folder=f.WORK/'.sandium'/b.FOLDER;folder.mkdir(parents=True,exist_ok=False)
    proof_files={name:b.copy_proof(ORIGINAL/name,folder/name) for name in (*b.PROOF_FILES,'official-inputs-2.json','full-admission.json')}
    proof_files['completed-output-receipt.json']=b.copy_proof(ORIGINAL/'completed-checkpoint.json',folder/'completed-output-receipt.json')
    proof_files['source-origin-checkpoint-manifest.txt']=b.copy_proof(f.WORK/'.sandium/checkpoint-manifest.txt',folder/'source-origin-checkpoint-manifest.txt')
    proof_files['reconstruction-proof.json']=b.copy_proof(PROOF/'reconstruction-proof.json',folder/'reconstruction-proof.json')
    metadata={'schema':'sandium-m159-full-proof-bundle-v1','checkout':PRODUCER,'tree':PRODUCER_TREE,'config_blob':PRODUCER_CONFIG,'driver_sha256':DRIVER_SHA,'admission_sha256':f.ADMISSION_SHA,'pipeline_number':2046,'apk_sha256':APK_SHA,'source_origin_manifest_sha256':f.SOURCE_MANIFEST,'checkout_bound_output_links':report['checkout_bound_output_links'],'excluded_transient_output_logs':report['excluded_transient_output_logs'],'credential_free_git_configs_verified':report['credential_free_git_configs_verified'],'files':proof_files,'reconstruction_checkout':head,'original_worker_snapshot':False}
    b.write(folder/'manifest.json',metadata);bundle_sha=f.sha(folder/'manifest.json')
    marker=f.WORK/'.sandium/checkpoint-manifest.txt'
    marker.write_text('PRODUCT='+b.PRODUCT+'\nCHROMIUM='+b.CHROMIUM+'\nDEPOT='+b.DEPOT+'\nV8='+b.V8+'\nCHECKOUT='+PRODUCER+'\nOUTPUT='+b.OUTPUT+'\nAPK_SHA256='+APK_SHA+'\nPROOF_BUNDLE_SHA256='+bundle_sha+'\n')
    codec=b.load_codec(f.ROOT,report['excluded_transient_output_logs']);codec.archive(f.ROOT,8)
    manifest=f.load_json(f.ROOT/b.MANIFEST)
    f.need(manifest['checkpoint_manifest']['APK_SHA256']==APK_SHA and manifest['checkpoint_manifest']['PROOF_BUNDLE_SHA256']==bundle_sha,'wrong reconstructed archive manifest')
    receipt={'schema':'sandium-m159-full-workspace-receipt-v1','producer_checkout':PRODUCER,'producer_tree':PRODUCER_TREE,'producer_config_blob':PRODUCER_CONFIG,'producer_pipeline_number':2046,'reconstruction_checkout':head,'reconstruction_job_number':os.environ['CIRCLE_BUILD_NUM'],'reconstruction_workflow':os.environ['CIRCLE_WORKFLOW_ID'],'physical_key':'sandium-m159-reconstructed-v1-'+b.CHROMIUM+'-'+head,'workspace_absolute_path':str(f.WORK),'chromium':b.CHROMIUM,'depot':b.DEPOT,'v8':b.V8,'output_name':b.OUTPUT,'manifest_sha256':f.sha(f.ROOT/b.MANIFEST),'archive_bytes':manifest['archive_bytes'],'shard_count':len(manifest['shards']),'proof_bundle_sha256':bundle_sha,'completed_output_receipt_sha256':report['original_compiled_receipt_sha256'],'final_apk_receipt_sha256':report['original_apk_receipt_sha256'],'source_postimages_verified':report['source_postimages_verified'],'output_proof':report['output_proof'],'full_workspace_archive_created':True,'fresh_worker_readback_verified':False,'runtime_verified':False,'original_worker_snapshot':False}
    b.write(f.ROOT/b.RECEIPT,receipt)
    print('M159_RECONSTRUCTED_FULL_ARCHIVE_CREATED_PENDING_FRESH_READBACK',flush=True)

def main():
    head,a=gate()
    command=sys.argv[1:]
    if command==['preflight']:
        f.need(not f.WORK.exists() and not PROOF.exists(),'fresh worker required')
    elif command==['reconstruct']:reconstruct(head,a)
    elif command==['archive']:archive(head,a)
    else:raise ValueError('unknown reconstruction mode')
if __name__=='__main__':main()
