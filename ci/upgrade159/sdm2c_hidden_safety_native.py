#!/usr/bin/env python3
"""Compile-only experimental SDM2C source delta against independently verified M159 backup.
This is not an APK build, release, signing admission or backup publication.
"""
import hashlib,json,os,stat,subprocess,sys,tempfile
from pathlib import Path
import full_workspace_backup as b
import reconstructed_readback as rr
import resolve_native_owners as resolver
ROOT=Path(__file__).resolve().parents[2]
PARENT='effa32e0c387aeb87f56cfc1760ea017f6b70918'
PARENT_TREE='50b484963c6769aff7fd2f27e22296e0d43783bf'
BRANCH='experiment/sandium-m159-sdm2c-hidden-safety-native-dec29'
CONFIG='51e157541c96f392c8c8deabd1ff3344319bc2ba'
PATCH=ROOT/'ci/upgrade159/sdm2c-native-compile.patch'
PATCH_SHA='224dfbbac9fdf6dc42caca5b2f1504fbfaf4d661d88dfc3d993933875a936882'
DELTA={'M\t.circleci/config.yml','A\tci/upgrade159/sdm2c_hidden_safety_native.py','A\tci/upgrade159/sdm2c-hidden-safety-native.patch'}
FILES={
'third_party/blink/renderer/core/paint/sandium_brand_contrast.h':('76a179fedf341b3531c6f8932cb9f193c2dd8ab4e63001c6336822eed997cf79','0d4bd23a1b5c53b70f88522c62eb3d58679604da8d0c0b2357470a7e92de96d8'),
 'third_party/blink/renderer/core/paint/image_painter.cc':('aa8796cbae3b4be762d723ebc09e0f67b05ae9dd4a0c0456f5cb7b76d668f035','b0055d722e10fc5bcb8210ec0800d9b47a4f98060f96edbdf4e5137e977d49a3')}
BASE_FILES=FILES
SAFETY_PATCH=ROOT/'ci/upgrade159/sdm2c-hidden-safety-native.patch'
SAFETY_SHA='65bf2a757ff95e6a83700cb80b41ef2bdc142f59653cc4a1cbd16c2b787e8534'
BASE_PROOF=ROOT/'ci/upgrade159/sdm2c-native-proof.json'
BASE_PROOF_SHA='86ce3767c08a97d0574cfea0b3ec77f6f53a50ad85f730ca5124df12f7bd8e75'
HEADER='third_party/blink/renderer/core/paint/sandium_brand_contrast.h'
PAINTER='third_party/blink/renderer/core/paint/image_painter.cc'
FILES={HEADER:(BASE_FILES[HEADER][0],'103775c6d8df9dab3067d9f84e686cb9882ebe1d765c7164d9da015a932ad441'),PAINTER:(BASE_FILES[PAINTER][0],'b0055d722e10fc5bcb8210ec0800d9b47a4f98060f96edbdf4e5137e977d49a3')}
SOURCES=['third_party/blink/renderer/core/paint/'+name+'.cc' for name in ('box_painter_base','image_painter','svg_image_painter','svg_root_painter','svg_shape_painter')]
RESOLVER_SHA='567828ce7ec713c0c3bb37574e67e33657a54840266835094284511dde751d06'
REPORT=ROOT/'artifacts/sdm2c-hidden-safety-native'
def gate():
    b.need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB')=='m159-sdm2c-hidden-safety-native','wrong isolated compile-only lane')
    b.need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'signing credentials prohibited')
    os.environ.pop('BUILDBUDDY_API_KEY',None)
    head=b.git(ROOT,'rev-parse','HEAD')
    b.need(head==os.environ['CIRCLE_SHA1'] and b.git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,PARENT] and b.git(ROOT,'rev-parse',PARENT+'^{tree}')==PARENT_TREE,'wrong exact compile ancestry')
    b.need(b.git(ROOT,'rev-parse',PARENT+':.circleci/config.yml')=='07a28df9836db74f1a7698b0e7575ff36e0bc41b' and b.git(ROOT,'rev-parse',head+':.circleci/config.yml')==CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',PARENT,head).splitlines())==DELTA,'wrong exact reviewed compile delta')
    b.need(b.sha(PATCH)==PATCH_SHA and b.sha(Path(rr.__file__))=='57204e5d623f6bba449d23b1e5a2e6a8801d2ffbc973f028296cd2069c228bbf','wrong exact diagnostic patch or readback helper')
    b.need(b.sha(Path(b.__file__))==rr.HELPER_SHA and b.sha(Path(rr.reconstruction.__file__))=='cef619f11adebe681ca21f22f1600869fb20242b2362ae947829e9637ddfe970' and b.sha(rr.PINS)==rr.PINS_SHA and b.sha(rr.RECEIPT_PATH)==rr.RECEIPT_SHA,'wrong pinned verification tools or receipt')
    b.need(b.sha(Path(resolver.__file__))==RESOLVER_SHA,'wrong exact owner-graph resolver')
    b.need(b.sha(SAFETY_PATCH)==SAFETY_SHA and b.sha(BASE_PROOF)==BASE_PROOF_SHA,'wrong reviewed safety patch or #2060 native receipt')
    d=b.js(BASE_PROOF)
    b.need(d['schema']=='sandium-sdm2c-native-compile-diagnostic-v1' and d['checkout']=='c880277f8778e168782d6175b7b9041d27495f3d' and d['patch_sha256']==PATCH_SHA and d['source_postimages']=={k:list(v) for k,v in BASE_FILES.items()} and d['native_compile_verified'] is True and d['original_apk_sha256']==rr.APK_SHA and d['original_apk_unchanged'] is True and d['apk_produced'] is False and d['signing_attempted'] is False,'wrong exact prior #2060 native compile receipt')
    b.need(len(d['owners'])==len(d['targets'])==len(d['old_objects'])==len(d['new_objects'])==5 and set(d['targets'])==set(d['old_objects'])==set(d['new_objects']) and {x['source'] for x in d['owners']}==set(SOURCES),'wrong exact #2060 object/owner scope')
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
    d=b.js(BASE_PROOF)
    b.need(owners==d['owners'] and targets==d['targets'] and before==d['old_objects'],'wrong exact authenticated baseline five production paint objects or graph')
    modes={}
    for path,(pre,post) in FILES.items():
        p=b.safe(src,path);b.need(p.is_file() and b.sha(p)==pre,'wrong exact preimage '+path);modes[path]=stat.S_IMODE(p.stat().st_mode)
    subprocess.run(['git','apply','--check','--whitespace=nowarn',str(PATCH)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply','--whitespace=nowarn',str(PATCH)],cwd=src,check=True,timeout=30)
    for path,(_,post) in BASE_FILES.items():
        p=b.safe(src,path);b.need(b.sha(p)==post,'wrong exact postimage bytes '+path)
        # git apply recreates files with 0644 even when the authenticated restore has 0664.
        # Restore the original verified permissions; do not admit any new mode.
        if stat.S_IMODE(p.stat().st_mode)!=modes[path]:p.chmod(modes[path])
        b.need(stat.S_IMODE(p.stat().st_mode)==modes[path],'wrong exact postimage mode '+path)
    subprocess.run(['git','apply','--check','--whitespace=nowarn',str(SAFETY_PATCH)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply','--whitespace=nowarn',str(SAFETY_PATCH)],cwd=src,check=True,timeout=30)
    for path,(_,post) in FILES.items():
        p=b.safe(src,path);b.need(b.sha(p)==post,'wrong exact safety postimage bytes '+path)
        if stat.S_IMODE(p.stat().st_mode)!=modes[path]:p.chmod(modes[path])
        b.need(stat.S_IMODE(p.stat().st_mode)==modes[path],'wrong exact safety mode '+path)
    b.need(b'NonRenderedLogoDuplicateProof' in b.safe(src,HEADER).read_bytes() and b'SandiumSDMDoubleGate' not in b.safe(src,PAINTER).read_bytes(),'wrong exact safety source/trace marker')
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
    image=next(x['target'] for x in owners if x['source']==PAINTER)
    # The B rollback intentionally restores historical backdrop behavior.
    # Other paint owners may legitimately regain baseline object bytes.
    b.need(after[image]!=before[image] and after[image]!=d['new_objects'][image],'safety image object unexpectedly identical to baseline or C product object')
    # The only product source differences admitted are the two reviewed postimages.
    for name,digest,mode in b.js(proof/'actual-source-postimages.json'):
        p=b.safe(src,name)
        expected=FILES[name][1] if name in FILES else digest
        b.need((p.is_file() and b.sha(p)==expected and stat.S_IMODE(p.stat().st_mode)==mode) if expected is not None else not p.exists(),'unexpected source drift '+name)
    r={'schema':'sandium-sdm2c-hidden-safety-native-diagnostic-v1','checkout':head,'parent':PARENT,'pipeline':os.environ.get('CIRCLE_PIPELINE_NUMBER'),'targets':targets,'owners':owners,'original_apk_sha256':rr.APK_SHA,'original_apk_unchanged':True,'old_objects':before,'new_objects':after,'source_postimages':FILES,'patch_sha256':SAFETY_SHA,'base_patch_sha256':PATCH_SHA,'base_native_receipt_sha256':BASE_PROOF_SHA,'safety_experimental_only':True,'native_compile_verified':True,'apk_produced':False,'signing_attempted':False,'runtime_verified':False,'quality_gate_complete':False}
    b.write(REPORT/'native-compile-proof.json',r)
    print('SDM2C_HIDDEN_SAFETY_NATIVE_COMPILE_DIAGNOSTIC_VERIFIED',flush=True)
if __name__=='__main__':
    head,r=gate()
    if sys.argv[1:]==['preflight']:
        for p in (rr.WORK,ROOT/b.SHARDS,ROOT/b.MANIFEST,ROOT/b.RECEIPT):b.need(not p.exists() and not p.is_symlink(),'fresh compile worker required')
    elif sys.argv[1:]==['compile']:run(head,r)
    else:raise ValueError('unknown compile-only mode')
