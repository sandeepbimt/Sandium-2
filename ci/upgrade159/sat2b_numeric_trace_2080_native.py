#!/usr/bin/env python3
"""Compile-only experimental SAT2B retry source delta against independently verified M159 backup.
This is not an APK build, release, signing admission or backup publication.
"""
import hashlib,json,os,re,stat,subprocess,sys,tempfile
from pathlib import Path
import full_workspace_backup as b
import reconstructed_readback as rr
import resolve_native_owners as resolver
ROOT=Path(__file__).resolve().parents[2]
PARENT='c244bbae589f80633ea433a1a28e3d4f31a1d919'
PARENT_TREE='061b023550b4f6c0f7d6d67b4fd411eeeeb82898'
BRANCH='experiment/sandium-m159-sat2b-numeric-trace-2080-native-dec30'
CONFIG='646d844f2a49dac3a7002d2dfd3cd3a3f1b18af6'
PATCH=ROOT/'ci/upgrade159/sat2b-byline-native.patch'
PATCH_SHA='af087ea7228ba5bb26d7835086299a644223c8f44fcbe66dcfd8a31919c331e2'
DELTA={'M\t.circleci/config.yml', 'A\tci/upgrade159/sat2b-numeric-trace-2080-baseline-final.json', 'A\tci/upgrade159/sat2b-numeric-trace-2080-baseline-candidate.json', 'A\tci/upgrade159/sat2b-numeric-trace-2080-native.patch', 'A\tci/upgrade159/sat2b_numeric_trace_2080_native.py'}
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
PRELAYOUT_PATCH=ROOT/'ci/upgrade159/sat2b-post-initial-style-native.patch'
PRELAYOUT_SHA='e1034b2ada7070ac84697d6a07ecb9a8de402abc9a7f786a73b379b941cba643'
SCOPE_PROOF=ROOT/'ci/upgrade159/sat2b-scope-native-proof.json'
SCOPE_PROOF_SHA='372c87ef5bf8271900a00bcb7315d7bb551730d4e4c0499316af17a22da6556a'
DOC_HEADER='third_party/blink/renderer/core/dom/document.h'
FRAME='third_party/blink/renderer/core/frame/local_frame_view.cc'
FRAME_HEADER='third_party/blink/renderer/core/frame/local_frame_view.h'
STOCK_FRAME_BLOBS={FRAME:'3acca6ccb1476f633c3ea47236808ebf296420e7',FRAME_HEADER:'c314787a653aa75b6976af410cbb9ec34b0edcc2'}
PRELAYOUT_FILES={
 DOC:(SCOPE_FILES[DOC][1],'2217840e0f196f1e5ae0ae262295b12d3aaad1991aced7b0848fb0e79589b367'),
 DOC_HEADER:(SCOPE_FILES[DOC_HEADER][1],'cc4ea63bfd5c5b58e90b857ac146c35be597dab639207f9adfe4f8bb5ef842b4'),
 FRAME:('33e7f2362144f92db8070ea9a132e7e46a7d1fde66431d7844f831bbcc341f4d','e795eb276f0d237a182d986571f2902a3d9bfa60dea1a3a99ac61466dbc585e0'),
 FRAME_HEADER:('10c2df7b9091979cd614869c1a5ca873769e6b3368f68a82937e6ea9144bdf36','af4de8c344d9d06774a1079a48a8578db0ac75ac4656ea3d2b505a54c8540a07')}
FILES={k:((SCOPE_FILES[k][0] if k in SCOPE_FILES else pre),post) for k,(pre,post) in PRELAYOUT_FILES.items()}
POST_STYLE_FILES=FILES
SAFETY_PATCH=ROOT/'ci/upgrade159/sat2b-remove-pre-style-native.patch'
SAFETY_SHA='9a5fe3ff403cd4ac8013321c87e33a642fc3bc79ded0fdd732f12e0932861ec5'
POST_STYLE_PROOF=ROOT/'ci/upgrade159/sat2b-post-initial-style-native-proof.json'
POST_STYLE_PROOF_SHA='6ddc2bb37de41175b00fddd74376d9873512800f7daec7984a5db8997f82af48'
SAFETY_DOC_POST='4fa7a170e5d8ab82fd5ddaac2d94d0c26adf3922b45201777b46a2835eaf0ce5'
FILES=dict(POST_STYLE_FILES)
FILES[DOC]=(POST_STYLE_FILES[DOC][0],SAFETY_DOC_POST)
SOURCES=[DOC,FRAME]
RESOLVER_SHA='567828ce7ec713c0c3bb37574e67e33657a54840266835094284511dde751d06'
TARGET='obj/third_party/blink/renderer/core/core_hot/document.o'
OBJECT_PRE='5b7bd532cb3b9dce05bb9e608628b386e63a88c24bacbe2b9df016d0be51f150'
REPORT=ROOT/'artifacts/sat2b-numeric-trace-2080-native'

TRACE=ROOT/'ci/upgrade159/sat2b-numeric-trace-2080-native.patch'
TRACE_SHA='4c990c5b13898a86c66e16eb16d2c10c393946b3b142a95b1688a35cc56cb3b7'
TRACE_POST='6fa465ecd870b57eb1f3493e8c3e57b5f8ed9642a903bd0fe8765539708a6656'
TRACE_PRE='4fa7a170e5d8ab82fd5ddaac2d94d0c26adf3922b45201777b46a2835eaf0ce5'
TRACE_REQUIRED=('SandiumSATLegacyMapIdentity', 'SandiumSATLegacyMapFonts', 'SandiumSATExplicitMapIdentity', 'SandiumSATExplicitMapFonts', 'SandiumSATLegacyRetention', 'SandiumSATLegacyCredential', 'SandiumSATOldMapAuthorVeto', 'SandiumSATLegacyRebind', 'SandiumSATLegacyRebindResult', 'SandiumSATDeclaredBodyByline', 'SandiumSATHybridDiscovery', 'SandiumSATHybridProse', 'SandiumSATHybridAuthorPreflight', 'SandiumSATHybridProbeCount', 'SandiumSATPostInitialStyleGate', 'SandiumSATPostInitialStylePrepared', 'SandiumSATPostInitialStylePreflight', 'SandiumSATPostInitialStyleTransaction')
TRACE_FORBIDDEN=('SandiumSATNormalLifecycleTransaction', 'SandiumSATNormalLifecycleGate', 'SandiumSATNormalLifecyclePrepared', 'SandiumSATNormalLifecycleFirstPaint', 'SandiumSATLifecyclePathEntry', 'SandiumSATHybridGate', 'SandiumSATHybridFirstPaintGate')
BASE_CANDIDATE=ROOT/'ci/upgrade159/sat2b-numeric-trace-2080-baseline-candidate.json'
BASE_FINAL=ROOT/'ci/upgrade159/sat2b-numeric-trace-2080-baseline-final.json'
BASE_CANDIDATE_SHA='01aa5de6e7cb02fa28be5bb94df37de8683a166e3d278e3e1fa4b37ad51e9839'
BASE_FINAL_SHA='79cd74da43d1abe6c81e7cc70d187d4bd46ab5cf3989f1e25bafc765106bf6ab'
BASE_APK_SHA='b2fb13a680c70307692c8dad411daf38331b0bfed0dcaa0afd0205af5612d958'
BASE_NATIVE=ROOT/'ci/upgrade159/sat2b-remove-pre-style-native-proof.json'
BASE_NATIVE_SHA='46d641d53fbe0448fd7ee8bd032c897074c9f91ae37c2fa81017678af400d321'
BASE_DOC_OBJECT='ede0a46879bc8ac793a964378ee183d26cd34e0458fe2057ad1e3a1418f2f853'

def gate():
    b.need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB')=='m159-sat2b-numeric-trace-2080-native','wrong isolated compile-only lane')
    b.need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'signing credentials prohibited')
    os.environ.pop('BUILDBUDDY_API_KEY',None)
    head=b.git(ROOT,'rev-parse','HEAD')
    b.need(head==os.environ['CIRCLE_SHA1'] and b.git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,PARENT] and b.git(ROOT,'rev-parse',PARENT+'^{tree}')==PARENT_TREE,'wrong exact compile ancestry')
    b.need(b.git(ROOT,'rev-parse',PARENT+':.circleci/config.yml')=='036b3ecc960d0f9b0566ab3d1b3e4eab0aa01e5e' and b.git(ROOT,'rev-parse',head+':.circleci/config.yml')==CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',PARENT,head).splitlines())==DELTA,'wrong exact reviewed compile delta')
    b.need(b.sha(PATCH)==PATCH_SHA and b.sha(Path(rr.__file__))=='57204e5d623f6bba449d23b1e5a2e6a8801d2ffbc973f028296cd2069c228bbf','wrong exact diagnostic patch or readback helper')
    b.need(b.sha(Path(b.__file__))==rr.HELPER_SHA and b.sha(Path(rr.reconstruction.__file__))=='cef619f11adebe681ca21f22f1600869fb20242b2362ae947829e9637ddfe970' and b.sha(rr.PINS)==rr.PINS_SHA and b.sha(rr.RECEIPT_PATH)==rr.RECEIPT_SHA,'wrong pinned verification tools or receipt')
    b.need(b.sha(ROOT/'ci/upgrade159/sat2b-retry-native-compile.patch')=='688bc3faed8feae64ec4726115c245cc695670e44d1f198828762fdf88fbfa2d' and b.sha(ROOT/'ci/upgrade159/sat2b-native-proof.json')=='6f7bb66686dc16d0e3d71c640a404f481bc9f8ab20032d4663cfd436f6e20c45','wrong exact retained prior SAT2B evidence')
    b.need(b.sha(SCOPE_PATCH)==SCOPE_SHA and b.sha(BASE_PROOF)==BASE_PROOF_SHA,'wrong reviewed product scope patch or #2063 native receipt')
    d=b.js(BASE_PROOF)
    b.need(d['checkout']=='561355efbe4f04370ca6fe6475733ed0de4a6200' and d['patch_sha256']==PATCH_SHA and d['source_postimages']=={k:list(v) for k,v in BASE_FILES.items()} and d['native_compile_verified'] is True and d['original_apk_sha256']==rr.APK_SHA and d['original_apk_unchanged'] is True and d['apk_produced'] is False and d['signing_attempted'] is False and d['new_object_sha256']=='c697bc76f9f3b80bdc6e6b9dd39656991b9feb2028f8b90e0ef3799f5c02773d','wrong exact prior #2063 compile proof')
    b.need(b.sha(PRELAYOUT_PATCH)==PRELAYOUT_SHA and b.sha(SCOPE_PROOF)==SCOPE_PROOF_SHA and b.sha(Path(resolver.__file__))==RESOLVER_SHA,'wrong exact prelayout patch, #2069 proof, or owner resolver')
    scope=b.js(SCOPE_PROOF)
    b.need(scope['schema']=='sandium-sat2b-scope-native-diagnostic-v1' and scope['checkout']=='dd0873f33652b8aee702c66ef4ff5cd0dae1662f' and scope['parent']=='561355efbe4f04370ca6fe6475733ed0de4a6200' and scope['patch_sha256']==SCOPE_SHA and scope['base_patch_sha256']==PATCH_SHA and scope['base_native_receipt_sha256']==BASE_PROOF_SHA and scope['source_postimages']=={k:list(v) for k,v in SCOPE_FILES.items()} and scope['normal_lifecycle_scope_candidate'] is True and scope['trace_only'] is False and scope['native_compile_verified'] is True and scope['original_apk_sha256']==rr.APK_SHA and scope['original_apk_unchanged'] is True and scope['apk_produced'] is False and scope['signing_attempted'] is False and scope['target']==TARGET and scope['old_object_sha256']==OBJECT_PRE and scope['new_object_sha256']=='04c333c3c2fdd10be18dd4f755117e26b32bc232f049eae45e90d11891da5dfa' and scope['new_object_bytes']==6623720,'wrong exact prior #2069 independent scope native proof')
    b.need(b.sha(SAFETY_PATCH)==SAFETY_SHA and b.sha(POST_STYLE_PROOF)==POST_STYLE_PROOF_SHA,'wrong exact pre-style removal patch or #2074 native receipt')
    post_style=b.js(POST_STYLE_PROOF)
    b.need(post_style['schema']=='sandium-sat2b-post-initial-style-native-diagnostic-v1' and post_style['checkout']=='16264b8d33f90d704ba5b2a2ca46326b26ad70c0' and post_style['parent']=='b4ff518a1199fc886cc27fbb63f696573799191a' and post_style['patch_sha256']==PRELAYOUT_SHA and post_style['scope_patch_sha256']==SCOPE_SHA and post_style['scope_native_receipt_sha256']==SCOPE_PROOF_SHA and post_style['base_patch_sha256']==PATCH_SHA and post_style['base_native_receipt_sha256']==BASE_PROOF_SHA and post_style['source_postimages']=={k:list(v) for k,v in POST_STYLE_FILES.items()} and post_style['stock_frame_git_blobs']==STOCK_FRAME_BLOBS and post_style['stock_frame_modes']=={k:436 for k in STOCK_FRAME_BLOBS} and post_style['post_initial_style_candidate'] is True and post_style['trace_only'] is False and post_style['native_compile_verified'] is True and post_style['original_apk_sha256']==rr.APK_SHA and post_style['original_apk_unchanged'] is True and post_style['apk_produced'] is False and post_style['signing_attempted'] is False and post_style['runtime_verified'] is False and post_style['quality_gate_complete'] is False,'wrong exact prior #2074 independent product native proof')
    b.need(post_style['owners']==[{'edge_sha256': '3f7186f9820260011c6c766d57bf453c91bfde4f774ad6bf7997ff5bec0efb17', 'graph': 'obj/third_party/blink/renderer/core/core.ninja', 'graph_sha256': '008a743113789da9822ff927dbbf430365e47863a3f4cb5446593688d206dd6a', 'source': 'third_party/blink/renderer/core/frame/local_frame_view.cc', 'target': 'obj/third_party/blink/renderer/core/core/local_frame_view.o'}, {'edge_sha256': '8f8b1fef32856cfee37eee0ae6d232f5c17e3d8a56553e24d72d52662693f46d', 'graph': 'obj/third_party/blink/renderer/core/core_hot.ninja', 'graph_sha256': '1b558b3526e3e0731562c3d6341d893dca6cd3f27639fc325b065cbe6b97352a', 'source': 'third_party/blink/renderer/core/dom/document.cc', 'target': 'obj/third_party/blink/renderer/core/core_hot/document.o'}] and post_style['old_objects']=={'obj/third_party/blink/renderer/core/core/local_frame_view.o': '3a6e8adde553926e7425c2714fc6625710daebd4a2227f8d04fcd319bca35202', 'obj/third_party/blink/renderer/core/core_hot/document.o': '5b7bd532cb3b9dce05bb9e608628b386e63a88c24bacbe2b9df016d0be51f150'} and post_style['new_objects']=={'obj/third_party/blink/renderer/core/core/local_frame_view.o': '89d8ec251fce6e52dc090e071ef0336d1f53994213e519ead74a0da38a56644e', 'obj/third_party/blink/renderer/core/core_hot/document.o': '79de1be6e196e312d25cf5a8c406fb0dadf5536b13ee2e21ee50364754c106dc'} and post_style['new_object_bytes']=={'obj/third_party/blink/renderer/core/core/local_frame_view.o': 4092944, 'obj/third_party/blink/renderer/core/core_hot/document.o': 6642164} and post_style['targets']==['obj/third_party/blink/renderer/core/core/local_frame_view.o', 'obj/third_party/blink/renderer/core/core_hot/document.o'],'wrong exact #2074 owner/object digests and sizes')
    b.need(isinstance(TRACE_SHA,str) and re.fullmatch(r'[0-9a-f]{64}',TRACE_SHA) and isinstance(TRACE_POST,str) and re.fullmatch(r'[0-9a-f]{64}',TRACE_POST) and TRACE_REQUIRED,'HOLD exact trace suffix not reviewed')
    b.need(b.sha(TRACE)==TRACE_SHA and b.sha(BASE_CANDIDATE)==BASE_CANDIDATE_SHA and b.sha(BASE_FINAL)==BASE_FINAL_SHA and b.sha(BASE_NATIVE)==BASE_NATIVE_SHA,'wrong exact baseline receipt or trace patch')
    c=b.js(BASE_CANDIDATE);f=b.js(BASE_FINAL);native=b.js(BASE_NATIVE)
    b.need(c['checkout']==PARENT and c['apk_sha256']==BASE_APK_SHA and c['final_apk_receipt_sha256']==BASE_FINAL_SHA and c['native_compile_receipt_sha256']==BASE_NATIVE_SHA and c['native_compile_object_match'] is True and c['runtime_verified'] is False and c['quality_gate_complete'] is False and c['test_only'] is True,'wrong exact prior signed baseline candidate')
    b.need(f['checkout']==PARENT and f['apk_sha256']==BASE_APK_SHA and f['apk_signature_verified'] is True and f['apk_signer_sha256']=='32a2fc74d731105859e5a85df16d95f102d85b22099b8064c5d8915c61dad1e0' and len(f['verified_feature_gate_ids'])==17 and f['all_reviewed_feature_proofs_verified'] is True and f['runtime_verified'] is False and f['official_release'] is False,'wrong exact prior signed baseline final proof')
    b.need(native['native_compile_verified'] is True and native['original_apk_unchanged'] is True and native['apk_produced'] is False and native['signing_attempted'] is False and c['source_postimages']==native['source_postimages'],'wrong native proof/source lineage')
    owner=f['compiled_native_owners']['third_party/blink/renderer/core/dom/document.cc']
    b.need(len(owner)==1 and owner[0]['object_sha256']==BASE_DOC_OBJECT and owner[0]['source_sha256']==TRACE_PRE and owner[0]['target']==TARGET and owner[0]['graph_sha256']=='1b558b3526e3e0731562c3d6341d893dca6cd3f27639fc325b065cbe6b97352a' and owner[0]['edge_sha256']=='8f8b1fef32856cfee37eee0ae6d232f5c17e3d8a56553e24d72d52662693f46d','wrong prior signed Document owner')
    b.need(native['new_objects']==c['native_candidate_objects'] and native['new_objects'][TARGET]==BASE_DOC_OBJECT,'wrong exact #2077 object pair')
    b.need(c['source_postimages']['third_party/blink/renderer/core/dom/document.cc'][1]==TRACE_PRE,'wrong signed baseline trace preimage')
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
    # Resolve both actual production CXX objects; never infer LocalFrameView target by name.
    edges=resolver.graph_edges(src,out,SOURCES)
    with tempfile.TemporaryFile() as result:
        subprocess.run([str(rr.WORK/'depot_tools'/'ninja'),'-C',str(out),'-t','inputs','chrome_public_apk'],cwd=src,stdout=result,check=True,timeout=180)
        b.need(result.tell()<=512*1024**2,'production graph inputs exceed bound')
        result.seek(0);owners=resolver.reachable_owners(result,edges,SOURCES)
    b.need(len(owners)==2 and {x['source'] for x in owners}==set(SOURCES),'wrong exact two reachable owner edges')
    obj_by_source={x['source']:x['target'] for x in owners}
    targets=[x['target'] for x in owners]
    doc_owner=next(x for x in owners if x['source']==DOC)
    b.need(obj_by_source[DOC]==TARGET and all(doc_owner[k]==old_proof[0][k] for k in ('target','graph','graph_sha256','edge_sha256')) and len(set(targets))==2,'wrong original Document graph / owner scope')
    old_objects={t:b.sha(b.safe(out,t)) for t in targets}
    b.need(old_objects[TARGET]==OBJECT_PRE,'wrong original Document object SHA')
    post_style=b.js(POST_STYLE_PROOF)
    b.need(owners==post_style['owners'] and targets==post_style['targets'] and old_objects==post_style['old_objects'],'wrong exact authenticated #2074 prior owner graph or original objects')
    # LocalFrameView's stock paths are not in the prior modified-source roster.
    # Authenticate stock Git blobs, exact restored bytes, actual non-exec mode,
    # independently of the known original 2558-row overlay inventory.
    original_rows=b.js(proof/'actual-source-postimages.json')
    b.need(not ({x[0] for x in original_rows}&set(STOCK_FRAME_BLOBS)),'stock supplemental source path unexpectedly modified in original baseline')
    b.need(b.git(src,'rev-parse','HEAD')==b.CHROMIUM,'wrong exact M159 stock source checkout')
    for name,blob in STOCK_FRAME_BLOBS.items():
        p=b.safe(src,name)
        b.need(b.git(src,'rev-parse','HEAD:'+name)==blob and b.git(src,'ls-tree','HEAD','--',name).split()==['100644','blob',blob,name] and b.sha(p)==FILES[name][0] and stat.S_IMODE(p.stat().st_mode) in (0o644,0o664),'wrong exact M159 stock frame source/blob/mode '+name)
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
    for name,(pre,_) in PRELAYOUT_FILES.items():
        p=b.safe(src,name);b.need(b.sha(p)==pre and stat.S_IMODE(p.stat().st_mode)==modes[name],'wrong exact prelayout intermediate source '+name)
    subprocess.run(['git','apply','--check',str(PRELAYOUT_PATCH)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply',str(PRELAYOUT_PATCH)],cwd=src,check=True,timeout=30)
    for name,(_,post) in POST_STYLE_FILES.items():
        p=b.safe(src,name);b.need(b.sha(p)==post,'wrong exact prelayout final source '+name)
        if stat.S_IMODE(p.stat().st_mode)!=modes[name]:p.chmod(modes[name])
        b.need(stat.S_IMODE(p.stat().st_mode)==modes[name],'wrong exact prelayout mode '+name)
    raw=b.safe(src,DOC).read_bytes()
    b.need(all(x in raw for x in (b'SandiumSATPostInitialStylePreflight',b'SandiumSATPostInitialStyleTransaction',b'SandiumSATNormalLifecycleTransaction',b'SandiumSATDeclaredBodyByline')) and b'SandiumSATNormalLifecycleGate' not in raw and b'SandiumSATHybridFirstPaintGate' not in raw,'wrong exact product/trace marker scope')
    b.need(b.sha(b.safe(src,DOC))==POST_STYLE_FILES[DOC][1],'wrong exact pre-style removal input')
    subprocess.run(['git','apply','--check',str(SAFETY_PATCH)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply',str(SAFETY_PATCH)],cwd=src,check=True,timeout=30)
    for name,(_,post) in FILES.items():
        p=b.safe(src,name);b.need(b.sha(p)==post,'wrong exact pre-style removal final source '+name)
        if stat.S_IMODE(p.stat().st_mode)!=modes[name]:p.chmod(modes[name])
        b.need(stat.S_IMODE(p.stat().st_mode)==modes[name],'wrong exact final source mode '+name)
    raw=b.safe(src,DOC).read_bytes()
    b.need(all(x in raw for x in (b'SandiumSATPostInitialStylePreflight',b'SandiumSATPostInitialStyleTransaction',b'SandiumSATDeclaredBodyByline')) and all(x not in raw for x in (b'SandiumSATNormalLifecycleTransaction',b'SandiumSATNormalLifecycleGate',b'SandiumSATHybridFirstPaintGate')),'wrong exact preserved post-initial style marker scope')


    doc='third_party/blink/renderer/core/dom/document.cc'
    path=b.safe(src,doc)
    b.need(b.sha(path)==TRACE_PRE and stat.S_IMODE(path.stat().st_mode)==modes[doc],'wrong exact trace suffix input')
    subprocess.run(['git','apply','--check',str(TRACE)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply',str(TRACE)],cwd=src,check=True,timeout=30)
    b.need(b.sha(path)==TRACE_POST,'wrong exact trace suffix output')
    if stat.S_IMODE(path.stat().st_mode)!=modes[doc]:path.chmod(modes[doc])
    b.need(stat.S_IMODE(path.stat().st_mode)==modes[doc],'wrong exact trace suffix mode')
    raw=path.read_bytes()
    b.need(all(x.encode() in raw for x in TRACE_REQUIRED) and all(x.encode() not in raw for x in TRACE_FORBIDDEN),'wrong exact trace marker scope')
    trace_files=dict(FILES);trace_files[doc]=(FILES[doc][0],TRACE_POST)
    REPORT.mkdir(parents=True,exist_ok=True)
    env={k:v for k,v in os.environ.items() if not any(x in k.upper() for x in ('TOKEN','PASSWORD','SECRET','API_KEY','CREDENTIAL','AUTH'))}
    env['DEPOT_TOOLS_UPDATE']='0';env['PATH']=str(rr.WORK/'depot_tools')+os.pathsep+env.get('PATH','')
    binary=src/'third_party/siso/cipd/siso'
    b.need(binary.is_file() and os.access(binary,os.X_OK),'missing pinned Siso')
    # Compile precisely the two authenticated production native owners, never an APK/linker/signing target.
    with tempfile.TemporaryDirectory(prefix='sat2-native-siso-') as logs, (REPORT/'native-compile.log').open('w') as log:
        cmd=[str(binary),'ninja','-C',str(out),'-offline','-config','googlechrome,remote-link','-j','4','-log_dir',os.path.relpath(logs,out)]+targets
        result=subprocess.run(cmd,cwd=src,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=1200)
    b.need(b.sha(orig_apk)==rr.APK_SHA,'original APK unexpectedly changed')
    b.need(result.returncode==0,'native Document object compile failed; inspect native-compile.log')
    new_objects={t:b.sha(b.safe(out,t)) for t in targets}
    b.need(all(new_objects[t]!=old_objects[t] for t in targets),'one exact native owner was not rebuilt')
    frame_target=obj_by_source[FRAME]
    b.need(new_objects[frame_target]==post_style['new_objects'][frame_target] and b.safe(out,frame_target).stat().st_size==post_style['new_object_bytes'][frame_target],'unchanged LocalFrameView differs from independently compiled #2074 object')
    b.need(new_objects[TARGET]!=BASE_DOC_OBJECT,'trace object unchanged from exact signed product')
    b.need(new_objects[TARGET]!=post_style['new_objects'][TARGET],'Document unexpectedly unchanged from prior speculative scope product')
    b.need(new_objects[TARGET]!='04c333c3c2fdd10be18dd4f755117e26b32bc232f049eae45e90d11891da5dfa','post-initial-style Document unchanged from #2069 native scope product')
    b.need(all(b.safe(out,t).is_file() and b.safe(out,t).stat().st_size>0 for t in targets),'missing exact native object bytes')
    b.need(b.sha(obj)!='c697bc76f9f3b80bdc6e6b9dd39656991b9feb2028f8b90e0ef3799f5c02773d','normal scope object unexpectedly unchanged from byline product')
    # The only product source differences admitted are the two reviewed postimages.
    for name,digest,mode in original_rows:
        p=b.safe(src,name)
        expected=trace_files[name][1] if name in trace_files else digest
        b.need((p.is_file() and b.sha(p)==expected and stat.S_IMODE(p.stat().st_mode)==mode) if expected is not None else not p.exists(),'unexpected source drift '+name)
    for name,(_,post) in trace_files.items():
        p=b.safe(src,name);b.need(b.sha(p)==post and stat.S_IMODE(p.stat().st_mode)==modes[name],'final four-path source/mode drift '+name)
    r={'schema':'sandium-sat2b-remove-pre-style-native-diagnostic-v1','checkout':head,'parent':PARENT,'pipeline':os.environ.get('CIRCLE_PIPELINE_NUMBER'),'targets':targets,'owners':owners,'old_objects':old_objects,'new_objects':new_objects,'new_object_bytes':{t:b.safe(out,t).stat().st_size for t in targets},'stock_frame_git_blobs':STOCK_FRAME_BLOBS,'stock_frame_modes':{k:modes[k] for k in STOCK_FRAME_BLOBS},'original_apk_sha256':rr.APK_SHA,'original_apk_unchanged':True,'source_postimages':trace_files,'patch_sha256':SAFETY_SHA,'post_initial_style_patch_sha256':PRELAYOUT_SHA,'post_initial_style_native_receipt_sha256':POST_STYLE_PROOF_SHA,'scope_patch_sha256':SCOPE_SHA,'scope_native_receipt_sha256':SCOPE_PROOF_SHA,'base_patch_sha256':PATCH_SHA,'base_native_receipt_sha256':BASE_PROOF_SHA,'trace_only':True,'post_initial_style_candidate':True,'pre_style_scope_removed':True,'frame_owner_matches_prior_native':True,'native_compile_verified':True,'apk_produced':False,'signing_attempted':False,'runtime_verified':False,'quality_gate_complete':False}
    r.update(schema='sandium-sat2b-numeric-trace-2080-native-diagnostic-v1',trace_only=True,baseline_signed_apk_sha256=BASE_APK_SHA,baseline_candidate_receipt_sha256=BASE_CANDIDATE_SHA,baseline_final_receipt_sha256=BASE_FINAL_SHA,baseline_native_receipt_sha256=BASE_NATIVE_SHA,trace_patch_sha256=TRACE_SHA,trace_source_pre_sha256=TRACE_PRE,trace_source_post_sha256=TRACE_POST)
    b.write(REPORT/'native-compile-proof.json',r)
    print('SAT2B_REMOVE_PRE_STYLE_NATIVE_COMPILE_DIAGNOSTIC_VERIFIED',flush=True)
if __name__=='__main__':
    head,r=gate()
    if sys.argv[1:]==['preflight']:
        for p in (rr.WORK,ROOT/b.SHARDS,ROOT/b.MANIFEST,ROOT/b.RECEIPT):b.need(not p.exists() and not p.is_symlink(),'fresh compile worker required')
    elif sys.argv[1:]==['compile']:run(head,r)
    else:raise ValueError('unknown compile-only mode')
