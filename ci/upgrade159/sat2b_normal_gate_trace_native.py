#!/usr/bin/env python3
"""Compile-only experimental SAT2B retry source delta against independently verified M159 backup.
This is not an APK build, release, signing admission or backup publication.
"""
import hashlib,json,os,stat,subprocess,sys,tempfile
from pathlib import Path
import full_workspace_backup as b
import reconstructed_readback as rr
ROOT=Path(__file__).resolve().parents[2]
PARENT='b4ff518a1199fc886cc27fbb63f696573799191a'
PARENT_TREE='de8a10e4bf1c22ff57bd6504ac800a706916a687'
BRANCH='experiment/sandium-m159-sat2b-normal-gate-trace-native-dec29'
CONFIG='6ebcbea45d9d2859b974d951f8aca7cae0adfcc9'
PATCH=ROOT/'ci/upgrade159/sat2b-byline-native.patch'
PATCH_SHA='af087ea7228ba5bb26d7835086299a644223c8f44fcbe66dcfd8a31919c331e2'
DELTA={'M\t.circleci/config.yml','A\tci/upgrade159/sat2b_normal_gate_trace_native.py','A\tci/upgrade159/sat2b-normal-gate-trace-native.patch'}
FILES={
'third_party/blink/renderer/core/dom/document.cc':('88848af5dfbd1444d1437c6a988f648883271bb5b2ef562c5545579268608e08','0c8ed36a9b7e83ab659c8978f558adbd69cc3c0d623e300358899acf44170d6c'),
'third_party/blink/renderer/core/dom/document.h':('cfd96cbea44b18de5e6e684b3325977ee26623fecf3ecdfa0f2e308b46a930c5','654049b4e9d8c5ea10b63793417a6840ff56a08c0acbb90385b56ecddd674697')}
BASE_FILES=FILES
SCOPE_PATCH=ROOT/'ci/upgrade159/sat2b-scope-native.patch'
SCOPE_SHA='4f96f4a853393f2ef3ae1187ad67955b64347ee5295936f1ee36652a9294a13d'
BASE_PROOF=ROOT/'ci/upgrade159/sat2b-byline-native-proof.json'
BASE_PROOF_SHA='1115fd9da7a1a6f181b47c4cb3ed1954b0340e76251bca39316f997f2579133a'
DOC='third_party/blink/renderer/core/dom/document.cc'
SCOPE_POST='b23c007af4e41c0561dec0e4f0408b8cbfd57e867e3cdb64e0ab709e6c773844'
FILES=dict(BASE_FILES)
FILES[DOC]=(BASE_FILES[DOC][0],SCOPE_POST)
SCOPE_FILES=FILES
TRACE_PATCH=ROOT/'ci/upgrade159/sat2b-normal-gate-trace-native.patch'
TRACE_SHA='d3b0fc0140d170bbfc22aa992f3d13ebcc5b93408aa487861f2ec683503660bc'
SCOPE_PROOF=ROOT/'ci/upgrade159/sat2b-scope-native-proof.json'
SCOPE_PROOF_SHA='372c87ef5bf8271900a00bcb7315d7bb551730d4e4c0499316af17a22da6556a'
FILES=dict(SCOPE_FILES)
FILES[DOC]=(BASE_FILES[DOC][0],'64b38e697a76400ec26f8361dc06a8c9d18b219368749f5bc1d94eb689287605')
TARGET='obj/third_party/blink/renderer/core/core_hot/document.o'
OBJECT_PRE='5b7bd532cb3b9dce05bb9e608628b386e63a88c24bacbe2b9df016d0be51f150'
REPORT=ROOT/'artifacts/sat2b-normal-gate-trace-native'
def gate():
    b.need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB')=='m159-sat2b-normal-gate-trace-native','wrong isolated compile-only lane')
    b.need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'signing credentials prohibited')
    os.environ.pop('BUILDBUDDY_API_KEY',None)
    head=b.git(ROOT,'rev-parse','HEAD')
    b.need(head==os.environ['CIRCLE_SHA1'] and b.git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,PARENT] and b.git(ROOT,'rev-parse',PARENT+'^{tree}')==PARENT_TREE,'wrong exact compile ancestry')
    b.need(b.git(ROOT,'rev-parse',PARENT+':.circleci/config.yml')=='4ad39ce6173d0682a507184560986917e9076f1e' and b.git(ROOT,'rev-parse',head+':.circleci/config.yml')==CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',PARENT,head).splitlines())==DELTA,'wrong exact reviewed compile delta')
    b.need(b.sha(PATCH)==PATCH_SHA and b.sha(Path(rr.__file__))=='57204e5d623f6bba449d23b1e5a2e6a8801d2ffbc973f028296cd2069c228bbf','wrong exact diagnostic patch or readback helper')
    b.need(b.sha(Path(b.__file__))==rr.HELPER_SHA and b.sha(Path(rr.reconstruction.__file__))=='cef619f11adebe681ca21f22f1600869fb20242b2362ae947829e9637ddfe970' and b.sha(rr.PINS)==rr.PINS_SHA and b.sha(rr.RECEIPT_PATH)==rr.RECEIPT_SHA,'wrong pinned verification tools or receipt')
    b.need(b.sha(ROOT/'ci/upgrade159/sat2b-retry-native-compile.patch')=='688bc3faed8feae64ec4726115c245cc695670e44d1f198828762fdf88fbfa2d' and b.sha(ROOT/'ci/upgrade159/sat2b-native-proof.json')=='6f7bb66686dc16d0e3d71c640a404f481bc9f8ab20032d4663cfd436f6e20c45','wrong exact retained prior SAT2B evidence')
    b.need(b.sha(SCOPE_PATCH)==SCOPE_SHA and b.sha(BASE_PROOF)==BASE_PROOF_SHA,'wrong reviewed product scope patch or #2063 native receipt')
    d=b.js(BASE_PROOF)
    b.need(d['checkout']=='561355efbe4f04370ca6fe6475733ed0de4a6200' and d['patch_sha256']==PATCH_SHA and d['source_postimages']=={k:list(v) for k,v in BASE_FILES.items()} and d['native_compile_verified'] is True and d['original_apk_sha256']==rr.APK_SHA and d['original_apk_unchanged'] is True and d['apk_produced'] is False and d['signing_attempted'] is False and d['new_object_sha256']=='c697bc76f9f3b80bdc6e6b9dd39656991b9feb2028f8b90e0ef3799f5c02773d','wrong exact prior #2063 compile proof')
    b.need(b.sha(TRACE_PATCH)==TRACE_SHA and b.sha(SCOPE_PROOF)==SCOPE_PROOF_SHA,'wrong exact trace or #2069 native proof')
    scope=b.js(SCOPE_PROOF)
    b.need(scope['schema']=='sandium-sat2b-scope-native-diagnostic-v1' and scope['checkout']=='dd0873f33652b8aee702c66ef4ff5cd0dae1662f' and scope['parent']=='561355efbe4f04370ca6fe6475733ed0de4a6200' and scope['patch_sha256']==SCOPE_SHA and scope['base_patch_sha256']==PATCH_SHA and scope['base_native_receipt_sha256']==BASE_PROOF_SHA and scope['source_postimages']=={k:list(v) for k,v in SCOPE_FILES.items()} and scope['normal_lifecycle_scope_candidate'] is True and scope['trace_only'] is False and scope['native_compile_verified'] is True and scope['original_apk_sha256']==rr.APK_SHA and scope['original_apk_unchanged'] is True and scope['apk_produced'] is False and scope['signing_attempted'] is False and scope['target']==TARGET and scope['old_object_sha256']==OBJECT_PRE and scope['new_object_sha256']=='04c333c3c2fdd10be18dd4f755117e26b32bc232f049eae45e90d11891da5dfa' and scope['new_object_bytes']==6623720,'wrong exact prior #2069 independent scope native proof')
    r=b.js(rr.RECEIPT_PATH)
    b.need(r['producer_checkout']==rr.PRODUCER and r['reconstruction_checkout']==rr.RECOVERY and r['physical_key']==rr.KEY and r['output_proof']['apk_sha256']==rr.APK_SHA and r['workspace_absolute_path']==str(rr.WORK),'wrong exact reconstructed receipt')
    return head,r
def run(head,r):
    # Original authenticated restoration, no weakening of its source/output checks.
    rr.restore(r)
    src,proof,_,outputs=rr.verified_folder(r)
    out=src/'out'/b.OUTPUT
    orig_apk=out/'apks/ChromePublic.apk';obj=b.safe(out,TARGET)
    b.need(b.sha(orig_apk)==rr.APK_SHA and b.sha(obj)==OBJECT_PRE,'original output differs')
    receipt=b.js(proof/'apk-receipt.json')
    old_proof=receipt['compiled_native_owners']['third_party/blink/renderer/core/dom/document.cc']
    b.need(len(old_proof)==1 and old_proof[0]['target']==TARGET and old_proof[0]['object_sha256']==OBJECT_PRE,'wrong native compile target')
    modes={}
    for path,(pre,post) in FILES.items():
        p=b.safe(src,path);b.need(p.is_file() and b.sha(p)==pre,'wrong exact preimage '+path);modes[path]=stat.S_IMODE(p.stat().st_mode)
    subprocess.run(['git','apply','--check',str(PATCH)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply',str(PATCH)],cwd=src,check=True,timeout=30)
    for path,(_,post) in BASE_FILES.items():
        p=b.safe(src,path);b.need(b.sha(p)==post,'wrong exact postimage '+path)
        if stat.S_IMODE(p.stat().st_mode)!=modes[path]:p.chmod(modes[path])
        b.need(stat.S_IMODE(p.stat().st_mode)==modes[path],'wrong exact restored mode '+path)
    subprocess.run(['git','apply','--check',str(SCOPE_PATCH)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply',str(SCOPE_PATCH)],cwd=src,check=True,timeout=30)
    for path,(_,post) in SCOPE_FILES.items():
        p=b.safe(src,path);b.need(b.sha(p)==post,'wrong exact scope postimage '+path)
        if stat.S_IMODE(p.stat().st_mode)!=modes[path]:p.chmod(modes[path])
        b.need(stat.S_IMODE(p.stat().st_mode)==modes[path],'wrong exact restored mode '+path)
    raw=b.safe(src,DOC).read_bytes()
    b.need(all(x in raw for x in (b'SandiumSATDeclaredBodyByline',b'SandiumSATNormalLifecycleTransaction')),'missing exact product scope source marker')
    subprocess.run(['git','apply','--check',str(TRACE_PATCH)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply',str(TRACE_PATCH)],cwd=src,check=True,timeout=30)
    for path,(_,post) in FILES.items():
        p=b.safe(src,path);b.need(b.sha(p)==post,'wrong exact trace-only postimage '+path)
        if stat.S_IMODE(p.stat().st_mode)!=modes[path]:p.chmod(modes[path])
        b.need(stat.S_IMODE(p.stat().st_mode)==modes[path],'wrong exact restored mode '+path)
    trace=b.safe(src,DOC).read_bytes()
    b.need(all(x in trace for x in (b'SandiumSATLifecyclePathEntry',b'SandiumSATNormalLifecycleGate',b'SandiumSATNormalLifecyclePrepared',b'SandiumSATNormalLifecycleFirstPaint',b'SandiumSATHybridGate')),'missing exact numeric normal lifecycle trace markers')
    REPORT.mkdir(parents=True,exist_ok=True)
    env={k:v for k,v in os.environ.items() if not any(x in k.upper() for x in ('TOKEN','PASSWORD','SECRET','API_KEY','CREDENTIAL','AUTH'))}
    env['DEPOT_TOOLS_UPDATE']='0';env['PATH']=str(rr.WORK/'depot_tools')+os.pathsep+env.get('PATH','')
    binary=src/'third_party/siso/cipd/siso'
    b.need(binary.is_file() and os.access(binary,os.X_OK),'missing pinned Siso')
    # Compile precisely the authenticated native object, never an APK/linker/signing target.
    with tempfile.TemporaryDirectory(prefix='sat2-native-siso-') as logs, (REPORT/'native-compile.log').open('w') as log:
        cmd=[str(binary),'ninja','-C',str(out),'-offline','-config','googlechrome,remote-link','-j','4','-log_dir',os.path.relpath(logs,out),TARGET]
        result=subprocess.run(cmd,cwd=src,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=1200)
    b.need(b.sha(orig_apk)==rr.APK_SHA,'original APK unexpectedly changed')
    b.need(result.returncode==0,'native Document object compile failed; inspect native-compile.log')
    b.need(obj.is_file() and b.sha(obj)!=OBJECT_PRE,'native Document object not rebuilt')
    b.need(b.sha(obj)!='c697bc76f9f3b80bdc6e6b9dd39656991b9feb2028f8b90e0ef3799f5c02773d','normal scope object unexpectedly unchanged from byline product')
    b.need(b.sha(obj)!='04c333c3c2fdd10be18dd4f755117e26b32bc232f049eae45e90d11891da5dfa','trace-only object unexpectedly identical to #2069 scope product')
    # The only product source differences admitted are the two reviewed postimages.
    for name,digest,mode in b.js(proof/'actual-source-postimages.json'):
        p=b.safe(src,name)
        expected=FILES[name][1] if name in FILES else digest
        b.need((p.is_file() and b.sha(p)==expected and stat.S_IMODE(p.stat().st_mode)==mode) if expected is not None else not p.exists(),'unexpected source drift '+name)
    r={'schema':'sandium-sat2b-normal-gate-trace-native-diagnostic-v1','checkout':head,'parent':PARENT,'pipeline':os.environ.get('CIRCLE_PIPELINE_NUMBER'),'target':TARGET,'original_apk_sha256':rr.APK_SHA,'original_apk_unchanged':True,'old_object_sha256':OBJECT_PRE,'new_object_sha256':b.sha(obj),'new_object_bytes':obj.stat().st_size,'source_postimages':FILES,'patch_sha256':TRACE_SHA,'scope_patch_sha256':SCOPE_SHA,'scope_native_receipt_sha256':SCOPE_PROOF_SHA,'base_patch_sha256':PATCH_SHA,'base_native_receipt_sha256':BASE_PROOF_SHA,'trace_only':True,'normal_lifecycle_scope_candidate':True,'native_compile_verified':True,'apk_produced':False,'signing_attempted':False,'runtime_verified':False,'quality_gate_complete':False}
    b.write(REPORT/'native-compile-proof.json',r)
    print('SAT2B_NORMAL_GATE_TRACE_NATIVE_COMPILE_DIAGNOSTIC_VERIFIED',flush=True)
if __name__=='__main__':
    head,r=gate()
    if sys.argv[1:]==['preflight']:
        for p in (rr.WORK,ROOT/b.SHARDS,ROOT/b.MANIFEST,ROOT/b.RECEIPT):b.need(not p.exists() and not p.is_symlink(),'fresh compile worker required')
    elif sys.argv[1:]==['compile']:run(head,r)
    else:raise ValueError('unknown compile-only mode')
