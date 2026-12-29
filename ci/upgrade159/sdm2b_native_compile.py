#!/usr/bin/env python3
"""Compile-only experimental SDM2B source delta against independently verified M159 backup.
This is not an APK build, release, signing admission or backup publication.
"""
import hashlib,json,os,stat,subprocess,sys,tempfile
from pathlib import Path
import full_workspace_backup as b
import reconstructed_readback as rr
import resolve_native_owners as resolver
ROOT=Path(__file__).resolve().parents[2]
PARENT='eade9c17a727b446f857b83f57c848d97f1c3220'
PARENT_TREE='decb473b972af71528cd5f26125bd3933144da03'
BRANCH='experiment/sandium-m159-sdm2b-native-compile-dec29'
CONFIG='dbb345377c5b19f3ea41406965041188156fce0c'
PATCH=ROOT/'ci/upgrade159/sdm2b-native-compile.patch'
PATCH_SHA='5879e8dbf9f633003f6af467b9182773d6af031b16ca2452088410593ec44276'
DELTA={'M\t.circleci/config.yml','A\tci/upgrade159/sdm2b_native_compile.py','A\tci/upgrade159/sdm2b-native-compile.patch'}
FILES={
'third_party/blink/renderer/core/paint/sandium_brand_contrast.h':('76a179fedf341b3531c6f8932cb9f193c2dd8ab4e63001c6336822eed997cf79','7d4ed6a1f3f95f4011decf34542ace535e992ef74442d1d31c9c443f8cd58d72')}
SOURCES=['third_party/blink/renderer/core/paint/'+name+'.cc' for name in ('box_painter_base','image_painter','svg_image_painter','svg_root_painter','svg_shape_painter')]
RESOLVER_SHA='567828ce7ec713c0c3bb37574e67e33657a54840266835094284511dde751d06'
REPORT=ROOT/'artifacts/sdm2b-native-compile'
def gate():
    b.need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB')=='m159-sdm2b-native-compile','wrong isolated compile-only lane')
    b.need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'signing credentials prohibited')
    os.environ.pop('BUILDBUDDY_API_KEY',None)
    head=b.git(ROOT,'rev-parse','HEAD')
    b.need(head==os.environ['CIRCLE_SHA1'] and b.git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,PARENT] and b.git(ROOT,'rev-parse',PARENT+'^{tree}')==PARENT_TREE,'wrong exact compile ancestry')
    b.need(b.git(ROOT,'rev-parse',PARENT+':.circleci/config.yml')=='727876a28170527b1e93d0945ed2586afa692af1' and b.git(ROOT,'rev-parse',head+':.circleci/config.yml')==CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',PARENT,head).splitlines())==DELTA,'wrong exact reviewed compile delta')
    b.need(b.sha(PATCH)==PATCH_SHA and b.sha(Path(rr.__file__))=='57204e5d623f6bba449d23b1e5a2e6a8801d2ffbc973f028296cd2069c228bbf','wrong exact diagnostic patch or readback helper')
    b.need(b.sha(Path(b.__file__))==rr.HELPER_SHA and b.sha(Path(rr.reconstruction.__file__))=='cef619f11adebe681ca21f22f1600869fb20242b2362ae947829e9637ddfe970' and b.sha(rr.PINS)==rr.PINS_SHA and b.sha(rr.RECEIPT_PATH)==rr.RECEIPT_SHA,'wrong pinned verification tools or receipt')
    b.need(b.sha(Path(resolver.__file__))==RESOLVER_SHA,'wrong exact owner-graph resolver')
    r=b.js(rr.RECEIPT_PATH)
    b.need(r['producer_checkout']==rr.PRODUCER and r['reconstruction_checkout']==rr.RECOVERY and r['physical_key']==rr.KEY and r['output_proof']['apk_sha256']==rr.APK_SHA and r['workspace_absolute_path']==str(rr.WORK),'wrong exact reconstructed receipt')
    return head,r
def run(head,r):
    # Original authenticated restoration, no weakening of its source/output checks.
    rr.restore(r)
    src,proof,_,outputs=rr.verified_folder(r)
    out=src/'out'/b.OUTPUT
    orig_apk=out/'apks/ChromePublic.apk'
    b.need(b.sha(orig_apk)==rr.APK_SHA,'original output differs')
    # Resolve exact CXX edges and prove they are in the authenticated APK graph.
    edges=resolver.graph_edges(src,out,SOURCES)
    with tempfile.TemporaryFile() as result:
        subprocess.run([str(rr.WORK/'depot_tools'/'ninja'),'-C',str(out),'-t','inputs','chrome_public_apk'],cwd=src,stdout=result,check=True,timeout=180)
        b.need(result.tell()<=512*1024**2,'production graph inputs exceed bound')
        result.seek(0);owners=resolver.reachable_owners(result,edges,SOURCES)
    targets=[r['target'] for r in owners]
    before={t:b.sha(b.safe(out,t)) for t in targets}
    modes={}
    for path,(pre,post) in FILES.items():
        p=b.safe(src,path);b.need(p.is_file() and b.sha(p)==pre,'wrong exact preimage '+path);modes[path]=stat.S_IMODE(p.stat().st_mode)
    subprocess.run(['git','apply','--check',str(PATCH)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply',str(PATCH)],cwd=src,check=True,timeout=30)
    for path,(_,post) in FILES.items():
        p=b.safe(src,path);b.need(b.sha(p)==post and stat.S_IMODE(p.stat().st_mode)==modes[path],'wrong exact postimage '+path)
    REPORT.mkdir(parents=True,exist_ok=True)
    env={k:v for k,v in os.environ.items() if not any(x in k.upper() for x in ('TOKEN','PASSWORD','SECRET','API_KEY','CREDENTIAL','AUTH'))}
    env['DEPOT_TOOLS_UPDATE']='0';env['PATH']=str(rr.WORK/'depot_tools')+os.pathsep+env.get('PATH','')
    binary=src/'third_party/siso/cipd/siso'
    b.need(binary.is_file() and os.access(binary,os.X_OK),'missing pinned Siso')
    # Compile precisely the authenticated native paint objects, never an APK/linker/signing target.
    with tempfile.TemporaryDirectory(prefix='sdm2-native-siso-') as logs, (REPORT/'native-compile.log').open('w') as log:
        cmd=[str(binary),'ninja','-C',str(out),'-offline','-config','googlechrome,remote-link','-j','4','-log_dir',os.path.relpath(logs,out)]+targets
        result=subprocess.run(cmd,cwd=src,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=1200)
    b.need(b.sha(orig_apk)==rr.APK_SHA,'original APK unexpectedly changed')
    b.need(result.returncode==0,'native paint object compile failed; inspect native-compile.log')
    after={t:b.sha(b.safe(out,t)) for t in targets}
    b.need(any(after[t]!=before[t] for t in targets),'no native paint object changed')
    # The only product source differences admitted are the two reviewed postimages.
    for name,digest,mode in b.js(proof/'actual-source-postimages.json'):
        p=b.safe(src,name)
        expected=FILES[name][1] if name in FILES else digest
        b.need((p.is_file() and b.sha(p)==expected and stat.S_IMODE(p.stat().st_mode)==mode) if expected is not None else not p.exists(),'unexpected source drift '+name)
    r={'schema':'sandium-sdm2b-native-compile-diagnostic-v1','checkout':head,'parent':PARENT,'pipeline':os.environ.get('CIRCLE_PIPELINE_NUMBER'),'targets':targets,'owners':owners,'original_apk_sha256':rr.APK_SHA,'original_apk_unchanged':True,'old_objects':before,'new_objects':after,'source_postimages':FILES,'patch_sha256':PATCH_SHA,'native_compile_verified':True,'apk_produced':False,'signing_attempted':False,'runtime_verified':False,'quality_gate_complete':False}
    b.write(REPORT/'native-compile-proof.json',r)
    print('SDM2B_NATIVE_PAINT_COMPILE_DIAGNOSTIC_VERIFIED',flush=True)
if __name__=='__main__':
    head,r=gate()
    if sys.argv[1:]==['preflight']:
        for p in (rr.WORK,ROOT/b.SHARDS,ROOT/b.MANIFEST,ROOT/b.RECEIPT):b.need(not p.exists() and not p.is_symlink(),'fresh compile worker required')
    elif sys.argv[1:]==['compile']:run(head,r)
    else:raise ValueError('unknown compile-only mode')
