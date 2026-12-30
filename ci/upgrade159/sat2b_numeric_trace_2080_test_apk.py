#!/usr/bin/env python3
"""Isolated SAT2B test APK on immutable authenticated #2046 restore.

Only reviewed SAT patch + dynamic About are admitted; stock M159 APK action
and all original feature, ART, signature gates remain required. No release
signing or key changes; no cache publication or daily-base promotion.
"""
import os,re,stat,json,sys,subprocess,shutil,zipfile,runpy
from pathlib import Path
import full_workspace_backup as b
import reconstructed_readback as rr
import full_mode as f

ROOT=Path(__file__).resolve().parents[2]
HERE=ROOT/'ci/upgrade159'
BRANCH='experiment/sandium-m159-sat2b-numeric-trace-2080-test-apk-dec30'
PARENT='d0d4eb48103c8e9e4f28fa8ea05a2b8ba3f135b9'
PARENT_CONFIG='646d844f2a49dac3a7002d2dfd3cd3a3f1b18af6'
TRACE_RUNTIME_REVIEW_SHA='b46480cc72c61de96c6acee8ad1e26068608ba9611f93314c0ec504f34ce61ff'
PARENT_TREE='8342219a7d21e35b82b6c3147dc9953f65994d85'
CONFIG='816bb3a59cfee3ba48d270428f20da9ffba49a6e'
DELTA={'A\tci/upgrade159/sat2b-numeric-trace-2080-native-proof.json', 'M\t.circleci/config.yml', 'A\tci/upgrade159/sat2b_numeric_trace_2080_test_apk.py'}
PATCH=HERE/'sat2b-byline-native.patch'
BASE_DIAG=HERE/'sat2b-byline-native-proof.json'
SCOPE_DIAG=HERE/'sat2b-scope-native-proof.json'
POST_STYLE_DIAG=HERE/'sat2b-post-initial-style-native-proof.json'
DIAG=HERE/'sat2b-remove-pre-style-native-proof.json'
TRACE_RUNTIME_REVIEW=HERE/'sat2b-remove-pre-style-trace-runtime-review.json'
PATCH_SHA='af087ea7228ba5bb26d7835086299a644223c8f44fcbe66dcfd8a31919c331e2'
BASE_DIAG_SHA='1115fd9da7a1a6f181b47c4cb3ed1954b0340e76251bca39316f997f2579133a'
SCOPE_DIAG_SHA='372c87ef5bf8271900a00bcb7315d7bb551730d4e4c0499316af17a22da6556a'
POST_STYLE_DIAG_SHA='6ddc2bb37de41175b00fddd74376d9873512800f7daec7984a5db8997f82af48'
DIAG_SHA='46d641d53fbe0448fd7ee8bd032c897074c9f91ae37c2fa81017678af400d321'
SAFETY_PATCH=HERE/'sat2b-remove-pre-style-native.patch'
SAFETY_SHA='9a5fe3ff403cd4ac8013321c87e33a642fc3bc79ded0fdd732f12e0932861ec5'
PRELAYOUT_PATCH=HERE/'sat2b-post-initial-style-native.patch'
PRELAYOUT_SHA='e1034b2ada7070ac84697d6a07ecb9a8de402abc9a7f786a73b379b941cba643'
SCOPE_PATCH=HERE/'sat2b-scope-native.patch'
SCOPE_SHA='4f96f4a853393f2ef3ae1187ad67955b64347ee5295936f1ee36652a9294a13d'
FILES={
 'third_party/blink/renderer/core/dom/document.cc':('88848af5dfbd1444d1437c6a988f648883271bb5b2ef562c5545579268608e08','0c8ed36a9b7e83ab659c8978f558adbd69cc3c0d623e300358899acf44170d6c'),
 'third_party/blink/renderer/core/dom/document.h':('cfd96cbea44b18de5e6e684b3325977ee26623fecf3ecdfa0f2e308b46a930c5','654049b4e9d8c5ea10b63793417a6840ff56a08c0acbb90385b56ecddd674697')}
BASE_FILES=FILES
DOC='third_party/blink/renderer/core/dom/document.cc'
FILES=dict(BASE_FILES)
FILES[DOC]=(BASE_FILES[DOC][0],'b23c007af4e41c0561dec0e4f0408b8cbfd57e867e3cdb64e0ab709e6c773844')
SCOPE_FILES=FILES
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
FILES=dict(POST_STYLE_FILES)
FILES[DOC]=(POST_STYLE_FILES[DOC][0],'4fa7a170e5d8ab82fd5ddaac2d94d0c26adf3922b45201777b46a2835eaf0ce5')
SOURCES=[DOC,FRAME]
RESOLVER_SHA='567828ce7ec713c0c3bb37574e67e33657a54840266835094284511dde751d06'
REPORT=ROOT/'artifacts/sat2b-numeric-trace-2080-test-apk'
ABOUT='chrome/android/java/res/xml/about_chrome_preferences.xml'
def verify_trace_runtime_review(v):
    # Actual #2075 externally retained receipt hashes; only an isolated test APK
    # is approved. The candidate's runtime/quality gates remain false.
    b.need(v['schema']=='sandium-sat2b-remove-pre-style-trace-runtime-review-v1' and v['diagnostic_checkout']=='54c0c4f06ded1085d94ef709d3dd44906053799f' and v['diagnostic_apk_sha256']=='7dd8da5fc23f65f5a407817113b4966124e18e1648391d1b9927df6503e3c395' and v['diagnostic_candidate_receipt_sha256']=='da31bf0cb233ee13cc60edabb544aa1392ca6c302a81b85c0795c69342e9bdf7' and v['diagnostic_final_receipt_sha256']=='6139fd20289f7909d56338280cf636c07d0ffae3bbc26e9a5d5bc417bb11e55c' and v['independent_cloud_proof_sha256']=='39e20e1709b4418c49668a27851d21ef21aedd46e8aa5b226a4061e55fe0d457' and v['native_product_checkout']=='01c0e384e5909c1979b24302d36c4f5ffee5dd2f' and v['native_product_receipt_sha256']==DIAG_SHA and v['post_initial_style_patch_sha256']==PRELAYOUT_SHA and v['remove_pre_style_patch_sha256']==SAFETY_SHA,'wrong actual diagnostic/product trace lineage')
    for key in ('android_apksig_verified_by_root','windows_apk_bytes_hash_independently_verified','diagnostic_runtime_tested','ddnews_normal_reason30_hybrid_reason4_confirmed','owned_positive_original_hybrid_commit_confirmed','p016_speculative_normal_scope_not_entered','p022_20_16_passed','root_approved_isolated_test_apk_only'):
        b.need(v[key] is True,'unverified diagnostic/isolated review '+key)
    for key in ('p016_regression_causality_resolved','p016_20_16_passed','product_runtime_verified','quality_gate_complete','official_release','daily_promotion'):
        b.need(v[key] is False,'review falsely claims acceptance '+key)
    rows=v['trace_receipts']
    expected=[('ddnews','2b1d54cc82401f4457f0ef0d0228b6a2eb2089f47078b78d9029b629242ceac5',5,5,0),('normal-positive','10d987ee9d28361e53a8351ad1af953d1576d1990a1fad8de8e73bc384ff05ad',1,0,0),('P016','413605574fb94575d4c3d00ffeb175e82048c8b0bcb351438dbc2f534c896238',1,1,0),('P022','1990f97d1f6dba5e8574c99ce4372870eb64ebe661497d40f1382103ceb08217',1,1,2)]
    b.need(len(rows)==len(expected),'wrong diagnostic trace roster')
    for row,(role,digest,normal,hybrid,wrong) in zip(rows,expected):
        b.need(row['role']==role and row['raw_receipt_sha256']==digest and row['exact_target_and_loader_mapping_verified'] is True and row['exact_frame_fcp_verified'] is True and row['trace_complete_no_reported_data_loss_or_overflow'] is True and row['prebind_marker_count']==0 and row['same_process_other_frame_observed'] is False and row['wrong_loader_paints_excluded']==wrong and row['normal_transaction_count']==0 and row['normal_reason30_pre_fcp_count']==normal and row['hybrid_reason4_pre_fcp_count']==hybrid,'wrong exact mapped trace proof '+role)
        es=row['pre_fcp_markers']
        b.need(all(0<=e['relative_us']<row['pre_fcp_us'] for e in es) and all(es[j]['relative_us']<=es[j+1]['relative_us'] for j in range(len(es)-1)),'wrong marker/FCP phase order '+role)
        b.need(not any(any(k in e['name'] for k in ('Prepared','Transaction','Rollback')) for e in es),'unexpected speculative scope/rollback '+role)
        nr=[e for e in es if e['name']=='SandiumSATNormalLifecycleGate' and e['args']['reason']==30]
        hr=[e for e in es if e['name']=='SandiumSATHybridGate' and e['args']['reason']==4]
        fp=[e for e in es if e['name']=='SandiumSATNormalLifecycleFirstPaint']
        b.need(len(nr)==normal and len(hr)==hybrid and fp,'missing exact gate/paint witnesses '+role)
        if role=='normal-positive':
            names=('SandiumSATHybridDiscovery','SandiumSATHybridProse','SandiumSATHybridAuthorPreflight','SandiumSATHybridProbeCount','SandiumSATScopedPrepaintPlanned','SandiumSATScopedPrepaintCommitted')
            seq=[[e for e in es if e['name']==name] for name in names]
            b.need(all(len(x)==1 for x in seq),'missing exact owned positive commit path')
            seq=[x[0] for x in seq]
            b.need(all(seq[j]['relative_us']<seq[j+1]['relative_us'] for j in range(5)) and seq[2]['args']['members']==4 and seq[3]['args']['css']==7 and seq[4]['args']['members']==seq[5]['args']['members']==5 and len(fp)==1 and fp[0]['args']=={'attempts':1,'old_lanes':5123,'flags':2} and seq[-1]['relative_us']<fp[0]['relative_us'],'wrong owned positive exact commit proof')
        else:
            old=0 if role=='ddnews' else 3
            final_old={'ddnews':0,'P016':1551,'P022':1555}[role]
            b.need(all(e['args']['flags']==0 and e['args']['attempts']==0 and e['args']['old_lanes']==old for e in nr+hr) and all(e['args']=={'attempts':0,'old_lanes':final_old,'flags':2} for e in fp) and not any(any(k in e['name'] for k in ('Discovery','Prose','Preflight','ProbeCount','Planned','Committed')) for e in es),'wrong no-attempt diagnostic/control witness '+role)
    b.need(v['numeric_receipt_sha256']=='b6215a2e9724436e170d7bdf9e7cd4e337169829cf86498066d5621c82f5202a' and v['numeric_results']==[{'role':'P016','samples':4,'title_px':20,'body_px':18,'body_count':13,'consistent_roles':True,'consistent_fonts':True,'all_four_20_16':False},{'role':'P022','samples':4,'title_px':20,'body_px':16,'body_count':14,'consistent_roles':True,'consistent_fonts':True,'all_four_20_16':True}],'wrong observed numeric regression/control; do not promote')


TRACE=HERE/'sat2b-numeric-trace-2080-native.patch'
TRACE_SHA='4c990c5b13898a86c66e16eb16d2c10c393946b3b142a95b1688a35cc56cb3b7'
TRACE_DIAG=HERE/'sat2b-numeric-trace-2080-native-proof.json'
TRACE_DIAG_SHA='2c9c964049ee20728bbd3032575ffc528766c564967b3686ad1a70c15ae40d93'
TRACE_PRE='4fa7a170e5d8ab82fd5ddaac2d94d0c26adf3922b45201777b46a2835eaf0ce5'
TRACE_POST='6fa465ecd870b57eb1f3493e8c3e57b5f8ed9642a903bd0fe8765539708a6656'
TRACE_DOC='third_party/blink/renderer/core/dom/document.cc'
TRACE_REQUIRED=['SandiumSATDeclaredBodyByline', 'SandiumSATHybridDiscovery', 'SandiumSATHybridProse', 'SandiumSATHybridAuthorPreflight', 'SandiumSATHybridProbeCount', 'SandiumSATLegacyMapIdentity', 'SandiumSATLegacyMapFonts', 'SandiumSATExplicitMapIdentity', 'SandiumSATExplicitMapFonts', 'SandiumSATLegacyRetention', 'SandiumSATLegacyCredential', 'SandiumSATOldMapAuthorVeto', 'SandiumSATLegacyRebind', 'SandiumSATLegacyRebindResult', 'SandiumSATPostInitialStyleGate', 'SandiumSATPostInitialStylePrepared', 'SandiumSATPostInitialStylePreflight', 'SandiumSATPostInitialStyleTransaction']
TRACE_FORBIDDEN=['SandiumSATNormalLifecycleTransaction', 'SandiumSATNormalLifecycleGate', 'SandiumSATNormalLifecyclePrepared', 'SandiumSATNormalLifecycleFirstPaint', 'SandiumSATLifecyclePathEntry', 'SandiumSATHybridGate', 'SandiumSATHybridFirstPaintGate']
BASELINE_CANDIDATE=HERE/'sat2b-numeric-trace-2080-baseline-candidate.json'
BASELINE_FINAL=HERE/'sat2b-numeric-trace-2080-baseline-final.json'
BASELINE_CANDIDATE_SHA='01aa5de6e7cb02fa28be5bb94df37de8683a166e3d278e3e1fa4b37ad51e9839'
BASELINE_FINAL_SHA='79cd74da43d1abe6c81e7cc70d187d4bd46ab5cf3989f1e25bafc765106bf6ab'
BASELINE_APK_SHA='b2fb13a680c70307692c8dad411daf38331b0bfed0dcaa0afd0205af5612d958'
BASELINE_CHECKOUT='c244bbae589f80633ea433a1a28e3d4f31a1d919'
BASELINE_NATIVE_SHA='46d641d53fbe0448fd7ee8bd032c897074c9f91ae37c2fa81017678af400d321'

def gate():
    b.need(all(isinstance(x,str) and re.fullmatch(r'[a-f0-9]{40}',x) for x in (PARENT,PARENT_TREE,PARENT_CONFIG)) and all(isinstance(x,str) and re.fullmatch(r'[a-f0-9]{64}',x) for x in (DIAG_SHA,TRACE_RUNTIME_REVIEW_SHA)),'HOLD: #2077 native proof and actual trace runtime review not independently pinned')
    b.need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB')=='m159-sat2b-numeric-trace-2080-test-apk','wrong isolated test lane')
    b.need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'release signing credentials prohibited')
    head=b.git(ROOT,'rev-parse','HEAD')
    b.need(head==os.environ['CIRCLE_SHA1'] and b.git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,PARENT] and b.git(ROOT,'rev-parse',PARENT+'^{tree}')==PARENT_TREE,'wrong reviewed direct parent')
    b.need(b.git(ROOT,'rev-parse',PARENT+':.circleci/config.yml')==PARENT_CONFIG and b.git(ROOT,'rev-parse',head+':.circleci/config.yml')==CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',PARENT,head).splitlines())==DELTA,'wrong reviewed successor delta/config')
    pins={'ci/upgrade159/reconstructed_readback.py':'57204e5d623f6bba449d23b1e5a2e6a8801d2ffbc973f028296cd2069c228bbf',
          'ci/upgrade159/reconstruct_full_backup.py':'cef619f11adebe681ca21f22f1600869fb20242b2362ae947829e9637ddfe970',
          'ci/upgrade159/full_workspace_backup.py':rr.HELPER_SHA,
          'ci/upgrade159/full_mode.py':'a85e23033a99d5b691554b992587c0cb3b45742caa31758babba2793edcb477e',
          'ci/upgrade159/full_admission.json':'566917731554d171d01c961eed80e3570b8f4084f1b3d60885bf9d10bf22e6d2',
          'ci/upgrade159/reconstruction-proof-pins.json':rr.PINS_SHA,
          'ci/upgrade159/reconstructed-producer-receipt.json':rr.RECEIPT_SHA,
          'ci/upgrade159/sat2b-byline-native.patch':PATCH_SHA,
          'ci/upgrade159/sat2b-byline-native-proof.json':BASE_DIAG_SHA,
          'ci/upgrade159/sat2b-scope-native.patch':SCOPE_SHA,
          'ci/upgrade159/sat2b-scope-native-proof.json':SCOPE_DIAG_SHA,
          'ci/upgrade159/sat2b-post-initial-style-native.patch':PRELAYOUT_SHA,
          'ci/upgrade159/sat2b-post-initial-style-native-proof.json':POST_STYLE_DIAG_SHA,
          'ci/upgrade159/sat2b-remove-pre-style-native.patch':SAFETY_SHA,
          'ci/upgrade159/sat2b-remove-pre-style-native-proof.json':DIAG_SHA,
          'ci/upgrade159/sat2b-remove-pre-style-trace-runtime-review.json':TRACE_RUNTIME_REVIEW_SHA}
    for name,h in pins.items():b.need(b.sha(b.safe(ROOT,name))==h,'wrong exact admission input '+name)
    a=b.js(HERE/'full_admission.json');b.need(a['approved'] is True and a['mode']=='full' and a['chromium']==b.CHROMIUM,'wrong original full product admission')
    for name,h in a['pinned_files'].items():b.need(b.sha(b.safe(ROOT,name))==h,'wrong retained original pin '+name)
    for row in (a['about_stage'],a['about_binary_verifier'],a['signing_graph_verifier'],a['final_verifier'],a['final_verifier']['owner_resolver']):
        b.need(b.sha(b.safe(ROOT,row['path']))==row['sha256'],'wrong original verifier pin '+row['path'])
    b.need(b.sha(HERE/'sat2b-retry-native-compile.patch')=='688bc3faed8feae64ec4726115c245cc695670e44d1f198828762fdf88fbfa2d' and b.sha(HERE/'sat2b-native-proof.json')=='6f7bb66686dc16d0e3d71c640a404f481bc9f8ab20032d4663cfd436f6e20c45','wrong exact retained prior SAT2B evidence')
    prior=b.js(BASE_DIAG)
    b.need(prior['checkout']=='561355efbe4f04370ca6fe6475733ed0de4a6200' and prior['patch_sha256']==PATCH_SHA and prior['source_postimages']=={k:list(v) for k,v in BASE_FILES.items()} and prior['native_compile_verified'] is True and prior['original_apk_unchanged'] is True and prior['original_apk_sha256']==rr.APK_SHA and prior['apk_produced'] is False and prior['signing_attempted'] is False and prior['new_object_sha256']=='c697bc76f9f3b80bdc6e6b9dd39656991b9feb2028f8b90e0ef3799f5c02773d','wrong exact prior #2063 independent native proof')
    scope=b.js(SCOPE_DIAG)
    post_style=b.js(POST_STYLE_DIAG)
    d=b.js(DIAG)
    b.need(scope['schema']=='sandium-sat2b-scope-native-diagnostic-v1' and scope['parent']=='561355efbe4f04370ca6fe6475733ed0de4a6200' and scope['target']=='obj/third_party/blink/renderer/core/core_hot/document.o' and scope['old_object_sha256']=='5b7bd532cb3b9dce05bb9e608628b386e63a88c24bacbe2b9df016d0be51f150' and re.fullmatch(r'[a-f0-9]{64}',scope['new_object_sha256']) and scope['new_object_sha256']!=scope['old_object_sha256'] and scope['new_object_sha256']=='04c333c3c2fdd10be18dd4f755117e26b32bc232f049eae45e90d11891da5dfa' and type(scope['new_object_bytes']) is int and scope['new_object_bytes']==6623720 and scope['trace_only'] is False and scope['normal_lifecycle_scope_candidate'] is True and scope['base_patch_sha256']==PATCH_SHA and scope['base_native_receipt_sha256']==BASE_DIAG_SHA and scope['runtime_verified'] is False and scope['quality_gate_complete'] is False,'wrong exact #2069 actual native object/lineage proof')
    b.need(scope['checkout']=='dd0873f33652b8aee702c66ef4ff5cd0dae1662f' and scope['patch_sha256']==SCOPE_SHA and scope['source_postimages']=={k:list(v) for k,v in SCOPE_FILES.items()} and scope['native_compile_verified'] is True and scope['original_apk_sha256']==rr.APK_SHA and scope['original_apk_unchanged'] is True and scope['apk_produced'] is False and scope['signing_attempted'] is False,'wrong exact prior scope native compile receipt')
    b.need(post_style['schema']=='sandium-sat2b-post-initial-style-native-diagnostic-v1' and post_style['checkout']=='16264b8d33f90d704ba5b2a2ca46326b26ad70c0' and post_style['parent']=='b4ff518a1199fc886cc27fbb63f696573799191a' and post_style['patch_sha256']==PRELAYOUT_SHA and post_style['scope_patch_sha256']==SCOPE_SHA and post_style['scope_native_receipt_sha256']==SCOPE_DIAG_SHA and post_style['base_patch_sha256']==PATCH_SHA and post_style['base_native_receipt_sha256']==BASE_DIAG_SHA and post_style['source_postimages']=={k:list(v) for k,v in POST_STYLE_FILES.items()} and post_style['post_initial_style_candidate'] is True and post_style['trace_only'] is False and post_style['native_compile_verified'] is True and post_style['original_apk_sha256']==rr.APK_SHA and post_style['original_apk_unchanged'] is True and post_style['apk_produced'] is False and post_style['signing_attempted'] is False and post_style['runtime_verified'] is False and post_style['quality_gate_complete'] is False,'wrong exact #2074 actual native proof')
    b.need(len(post_style['owners'])==len(post_style['targets'])==len(post_style['old_objects'])==len(post_style['new_objects'])==len(post_style['new_object_bytes'])==2 and set(post_style['targets'])==set(post_style['old_objects'])==set(post_style['new_objects'])==set(post_style['new_object_bytes']) and {x['source'] for x in post_style['owners']}==set(SOURCES) and all(re.fullmatch(r'[a-f0-9]{64}',x) for x in post_style['new_objects'].values()) and all(post_style['new_objects'][k]!=post_style['old_objects'][k] for k in post_style['targets']) and all(type(x) is int and x>0 for x in post_style['new_object_bytes'].values()),'wrong exact two independent production native owners')
    b.need(post_style['stock_frame_git_blobs']==STOCK_FRAME_BLOBS and set(post_style['stock_frame_modes'])==set(STOCK_FRAME_BLOBS) and all(x==436 for x in post_style['stock_frame_modes'].values()),'wrong exact supplemental stock frame proof')
    b.need(post_style['new_objects']=={'obj/third_party/blink/renderer/core/core/local_frame_view.o': '89d8ec251fce6e52dc090e071ef0336d1f53994213e519ead74a0da38a56644e', 'obj/third_party/blink/renderer/core/core_hot/document.o': '79de1be6e196e312d25cf5a8c406fb0dadf5536b13ee2e21ee50364754c106dc'} and post_style['new_object_bytes']=={'obj/third_party/blink/renderer/core/core/local_frame_view.o': 4092944, 'obj/third_party/blink/renderer/core/core_hot/document.o': 6642164} and post_style['old_objects']=={'obj/third_party/blink/renderer/core/core/local_frame_view.o': '3a6e8adde553926e7425c2714fc6625710daebd4a2227f8d04fcd319bca35202', 'obj/third_party/blink/renderer/core/core_hot/document.o': '5b7bd532cb3b9dce05bb9e608628b386e63a88c24bacbe2b9df016d0be51f150'} and post_style['owners']==[{'edge_sha256': '3f7186f9820260011c6c766d57bf453c91bfde4f774ad6bf7997ff5bec0efb17', 'graph': 'obj/third_party/blink/renderer/core/core.ninja', 'graph_sha256': '008a743113789da9822ff927dbbf430365e47863a3f4cb5446593688d206dd6a', 'source': 'third_party/blink/renderer/core/frame/local_frame_view.cc', 'target': 'obj/third_party/blink/renderer/core/core/local_frame_view.o'}, {'edge_sha256': '8f8b1fef32856cfee37eee0ae6d232f5c17e3d8a56553e24d72d52662693f46d', 'graph': 'obj/third_party/blink/renderer/core/core_hot.ninja', 'graph_sha256': '1b558b3526e3e0731562c3d6341d893dca6cd3f27639fc325b065cbe6b97352a', 'source': 'third_party/blink/renderer/core/dom/document.cc', 'target': 'obj/third_party/blink/renderer/core/core_hot/document.o'}],'wrong exact independently compiled two object digests, byte sizes or owner edge proof')
    b.need(d['schema']=='sandium-sat2b-remove-pre-style-native-diagnostic-v1' and d['checkout']=='01c0e384e5909c1979b24302d36c4f5ffee5dd2f' and d['parent']=='16264b8d33f90d704ba5b2a2ca46326b26ad70c0' and d['patch_sha256']==SAFETY_SHA and d['post_initial_style_patch_sha256']==PRELAYOUT_SHA and d['post_initial_style_native_receipt_sha256']==POST_STYLE_DIAG_SHA and d['scope_patch_sha256']==SCOPE_SHA and d['scope_native_receipt_sha256']==SCOPE_DIAG_SHA and d['base_patch_sha256']==PATCH_SHA and d['base_native_receipt_sha256']==BASE_DIAG_SHA and d['source_postimages']=={k:list(v) for k,v in FILES.items()} and d['post_initial_style_candidate'] is True and d['pre_style_scope_removed'] is True and d['frame_owner_matches_prior_native'] is True and d['trace_only'] is False and d['native_compile_verified'] is True and d['original_apk_sha256']==rr.APK_SHA and d['original_apk_unchanged'] is True and d['apk_produced'] is False and d['signing_attempted'] is False and d['runtime_verified'] is False and d['quality_gate_complete'] is False,'wrong exact #2077 actual native proof')
    b.need(d['stock_frame_git_blobs']==STOCK_FRAME_BLOBS and d['stock_frame_modes']=={k:436 for k in STOCK_FRAME_BLOBS} and d['owners']==post_style['owners'] and d['old_objects']==post_style['old_objects'] and d['targets']==post_style['targets'],'wrong exact #2077 original owner/stock proof')
    b.need(d['new_objects']=={'obj/third_party/blink/renderer/core/core/local_frame_view.o': '89d8ec251fce6e52dc090e071ef0336d1f53994213e519ead74a0da38a56644e', 'obj/third_party/blink/renderer/core/core_hot/document.o': 'ede0a46879bc8ac793a964378ee183d26cd34e0458fe2057ad1e3a1418f2f853'} and d['new_object_bytes']=={'obj/third_party/blink/renderer/core/core/local_frame_view.o': 4092944, 'obj/third_party/blink/renderer/core/core_hot/document.o': 6636696},'wrong exact #2077 independent native object digests and sizes')
    frame_target=next(x['target'] for x in d['owners'] if x['source']==FRAME)
    doc_target=next(x['target'] for x in d['owners'] if x['source']==DOC)
    b.need(d['new_objects'][frame_target]==post_style['new_objects'][frame_target] and d['new_object_bytes'][frame_target]==post_style['new_object_bytes'][frame_target] and d['new_objects'][doc_target]!=post_style['new_objects'][doc_target],'wrong #2077 unchanged frame/changed Document proof')
    verify_trace_runtime_review(json.loads(TRACE_RUNTIME_REVIEW.read_bytes()))
    b.need(b.sha(TRACE)==TRACE_SHA and b.sha(TRACE_DIAG)==TRACE_DIAG_SHA and b.sha(BASELINE_CANDIDATE)==BASELINE_CANDIDATE_SHA and b.sha(BASELINE_FINAL)==BASELINE_FINAL_SHA,'wrong exact numeric trace or baseline signed receipt')
    t=b.js(TRACE_DIAG);bc=b.js(BASELINE_CANDIDATE);bf=b.js(BASELINE_FINAL)
    b.need(bc['checkout']==bf['checkout']==BASELINE_CHECKOUT and bc['apk_sha256']==bf['apk_sha256']==BASELINE_APK_SHA and bc['final_apk_receipt_sha256']==BASELINE_FINAL_SHA and bc['native_compile_receipt_sha256']==BASELINE_NATIVE_SHA and bc['native_compile_object_match'] is True and bc['runtime_verified'] is False and bc['quality_gate_complete'] is False and bc['test_only'] is True and bf['apk_signature_verified'] is True and bf['apk_signer_sha256']=='32a2fc74d731105859e5a85df16d95f102d85b22099b8064c5d8915c61dad1e0' and bf['all_reviewed_feature_proofs_verified'] is True and len(bf['verified_feature_gate_ids'])==17 and bf['runtime_verified'] is False and bf['official_release'] is False,'wrong exact signed baseline proof')
    b.need(t['schema']=='sandium-sat2b-numeric-trace-2080-native-diagnostic-v1' and t['checkout']==PARENT and t['parent']==BASELINE_CHECKOUT and t['baseline_signed_apk_sha256']==BASELINE_APK_SHA and t['baseline_candidate_receipt_sha256']==BASELINE_CANDIDATE_SHA and t['baseline_final_receipt_sha256']==BASELINE_FINAL_SHA and t['baseline_native_receipt_sha256']==BASELINE_NATIVE_SHA and t['trace_patch_sha256']==TRACE_SHA and t['trace_source_pre_sha256']==TRACE_PRE and t['trace_source_post_sha256']==TRACE_POST and t['trace_only'] is True and t['native_compile_verified'] is True and t['original_apk_sha256']==rr.APK_SHA and t['original_apk_unchanged'] is True and t['apk_produced'] is False and t['signing_attempted'] is False and t['runtime_verified'] is False and t['quality_gate_complete'] is False,'wrong exact independently compiled numeric trace proof')
    trace_files=dict(FILES);b.need(FILES[TRACE_DOC][1]==TRACE_PRE,'wrong exact prior source trace preimage')
    trace_files[TRACE_DOC]=(FILES[TRACE_DOC][0],TRACE_POST)
    b.need(t['source_postimages']=={k:list(v) for k,v in trace_files.items()} and bc['source_postimages']=={k:list(v) for k,v in FILES.items()},'wrong exact trace-only source roster')
    b.need(t['owners']==d['owners'] and t['targets']==d['targets'] and t['old_objects']==d['old_objects'] and t['stock_frame_git_blobs']==d['stock_frame_git_blobs'] and t['stock_frame_modes']==d['stock_frame_modes'] and t['new_objects']=={'obj/third_party/blink/renderer/core/core/local_frame_view.o': '89d8ec251fce6e52dc090e071ef0336d1f53994213e519ead74a0da38a56644e', 'obj/third_party/blink/renderer/core/core_hot/document.o': '30cff33d8404103b34d66004a85230cbb8b55534a21d0ae4ff69824abfaf2fa5'} and t['new_object_bytes']=={'obj/third_party/blink/renderer/core/core/local_frame_view.o': 4092944, 'obj/third_party/blink/renderer/core/core_hot/document.o': 6764352} and t['new_objects']['obj/third_party/blink/renderer/core/core/local_frame_view.o']==d['new_objects']['obj/third_party/blink/renderer/core/core/local_frame_view.o'] and t['new_object_bytes']['obj/third_party/blink/renderer/core/core/local_frame_view.o']==d['new_object_bytes']['obj/third_party/blink/renderer/core/core/local_frame_view.o'] and t['new_objects']['obj/third_party/blink/renderer/core/core_hot/document.o']!=d['new_objects']['obj/third_party/blink/renderer/core/core_hot/document.o'] and bc['native_candidate_objects']==d['new_objects'],'wrong exact new Document/unchanged frame object proof')
    r=b.js(rr.RECEIPT_PATH)
    b.need(r['producer_checkout']==rr.PRODUCER and r['reconstruction_checkout']==rr.RECOVERY and r['physical_key']==rr.KEY and r['output_proof']['apk_sha256']==rr.APK_SHA and r['workspace_absolute_path']==str(rr.WORK),'wrong exact restored receipt')
    number=os.environ['M159_PIPELINE'];b.need(re.fullmatch(r'[1-9][0-9]{0,9}',number),'missing real pipeline number')
    return head,a,d,r,number

def run(head,a,d,r,number):
    rr.restore(r)
    src,proof,_,base=rr.verified_folder(r)
    out=src/'out'/b.OUTPUT
    apk=out/'apks/ChromePublic.apk'
    REPORT.mkdir(parents=True,exist_ok=False)
    # Copy only authenticated prior proof inputs, never the old signed APK/receipt.
    for name in ('admitted-overlay-postimages.json','actual-source-postimages.json','base64-native-owner-graph.json','m159-base64-compatibility.json','m159-style-compatibility.json','m159-compatibility-fixes.json','m159-omnibox-scrim-compatibility.json','m159-extensions-menu-compatibility.json','m159-sequence-token-compatibility.json','m159-sheet-back-compatibility.json','m159-client-hint-map-compatibility.json'):
        shutil.copyfile(proof/name,REPORT/name)
    locate=runpy.run_path(str(b.safe(ROOT,a['about_binary_verifier']['path'])))['locate']
    about_entry,_=locate(apk,'2046')
    old_entries={}
    with zipfile.ZipFile(apk) as z:
        for n in z.namelist():
            with z.open(n) as stream:old_entries[n]=b.digest(stream.read()) if z.getinfo(n).file_size<8*1024*1024 else __import__('hashlib').file_digest(stream,'sha256').hexdigest()
    b.need(b.sha(apk)==rr.APK_SHA,'wrong exact authenticated prior APK')
    import tempfile
    import resolve_native_owners as resolver
    b.need(b.sha(Path(resolver.__file__))==RESOLVER_SHA,'wrong exact supplemental owner resolver')
    edges=resolver.graph_edges(src,out,SOURCES)
    with tempfile.TemporaryFile() as result:
        subprocess.run([str(rr.WORK/'depot_tools'/'ninja'),'-C',str(out),'-t','inputs','chrome_public_apk'],cwd=src,stdout=result,check=True,timeout=180)
        b.need(result.tell()<=512*1024**2,'production graph inputs exceed bound')
        result.seek(0);supplemental_owners=resolver.reachable_owners(result,edges,SOURCES)
    targets=[x['target'] for x in supplemental_owners]
    b.need(supplemental_owners==d['owners'] and targets==d['targets'] and {t:b.sha(b.safe(out,t)) for t in targets}==d['old_objects'],'wrong exact authenticated both production owner edges/old objects')
    doc_target=next(x['target'] for x in supplemental_owners if x['source']==DOC)
    b.write(REPORT/'supplemental-native-owner-graph.json',supplemental_owners)
    old_roster=b.js(REPORT/'actual-source-postimages.json')
    b.need(not ({x[0] for x in old_roster}&set(STOCK_FRAME_BLOBS)) and b.git(src,'rev-parse','HEAD')==b.CHROMIUM,'wrong stock supplemental source scope')
    for name,blob in STOCK_FRAME_BLOBS.items():
        p=b.safe(src,name)
        b.need(b.git(src,'rev-parse','HEAD:'+name)==blob and b.git(src,'ls-tree','HEAD','--',name).split()==['100644','blob',blob,name] and b.sha(p)==FILES[name][0] and stat.S_IMODE(p.stat().st_mode)==d['stock_frame_modes'][name],'wrong exact stock frame source preimage/mode '+name)
    modes={}
    for name,(pre,post) in FILES.items():
        source=b.safe(src,name);b.need(b.sha(source)==pre,'wrong reviewed SAT source preimage '+name);modes[name]=stat.S_IMODE(source.stat().st_mode)
    subprocess.run(['git','apply','--check','--whitespace=nowarn',str(PATCH)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply','--whitespace=nowarn',str(PATCH)],cwd=src,check=True,timeout=30)
    for name,(pre,post) in BASE_FILES.items():
        source=b.safe(src,name);b.need(b.sha(source)==post,'wrong exact SAT source postimage '+name)
        if stat.S_IMODE(source.stat().st_mode)!=modes[name]:source.chmod(modes[name])
        b.need(stat.S_IMODE(source.stat().st_mode)==modes[name],'wrong exact source mode '+name)
    subprocess.run(['git','apply','--check','--whitespace=nowarn',str(SCOPE_PATCH)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply','--whitespace=nowarn',str(SCOPE_PATCH)],cwd=src,check=True,timeout=30)
    for name,(pre,post) in SCOPE_FILES.items():
        source=b.safe(src,name);b.need(b.sha(source)==post,'wrong exact scope source postimage '+name)
        if stat.S_IMODE(source.stat().st_mode)!=modes[name]:source.chmod(modes[name])
        b.need(stat.S_IMODE(source.stat().st_mode)==modes[name],'wrong exact scope source mode '+name)
    for name,(pre,_) in PRELAYOUT_FILES.items():
        p=b.safe(src,name);b.need(b.sha(p)==pre and stat.S_IMODE(p.stat().st_mode)==modes[name],'wrong prelayout intermediate source '+name)
    subprocess.run(['git','apply','--check','--whitespace=nowarn',str(PRELAYOUT_PATCH)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply','--whitespace=nowarn',str(PRELAYOUT_PATCH)],cwd=src,check=True,timeout=30)
    for name,(pre,post) in POST_STYLE_FILES.items():
        source=b.safe(src,name);b.need(b.sha(source)==post,'wrong exact product prelayout source postimage '+name)
        if stat.S_IMODE(source.stat().st_mode)!=modes[name]:source.chmod(modes[name])
        b.need(stat.S_IMODE(source.stat().st_mode)==modes[name],'wrong exact prelayout source mode '+name)
    b.need(b.sha(b.safe(src,DOC))==POST_STYLE_FILES[DOC][1],'wrong exact pre-style removal input')
    subprocess.run(['git','apply','--check','--whitespace=nowarn',str(SAFETY_PATCH)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply','--whitespace=nowarn',str(SAFETY_PATCH)],cwd=src,check=True,timeout=30)
    for name,(pre,post) in FILES.items():
        source=b.safe(src,name);b.need(b.sha(source)==post,'wrong exact product removal final source postimage '+name)
        if stat.S_IMODE(source.stat().st_mode)!=modes[name]:source.chmod(modes[name])
        b.need(stat.S_IMODE(source.stat().st_mode)==modes[name],'wrong exact final product source mode '+name)
    t=b.js(TRACE_DIAG)
    trace_files=dict(FILES)
    trace_files[TRACE_DOC]=(FILES[TRACE_DOC][0],TRACE_POST)
    source=b.safe(src,TRACE_DOC)
    b.need(b.sha(source)==TRACE_PRE and stat.S_IMODE(source.stat().st_mode)==modes[TRACE_DOC],'wrong exact numeric trace input')
    subprocess.run(['git','apply','--check','--whitespace=nowarn',str(TRACE)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply','--whitespace=nowarn',str(TRACE)],cwd=src,check=True,timeout=30)
    b.need(b.sha(source)==TRACE_POST,'wrong exact numeric trace output')
    if stat.S_IMODE(source.stat().st_mode)!=modes[TRACE_DOC]:source.chmod(modes[TRACE_DOC])
    raw=source.read_bytes()
    b.need(stat.S_IMODE(source.stat().st_mode)==modes[TRACE_DOC] and all(x.encode() in raw for x in TRACE_REQUIRED) and all(x.encode() not in raw for x in TRACE_FORBIDDEN),'wrong exact numeric trace source/mode/markers')
    about=runpy.run_path(str(b.safe(ROOT,a['about_stage']['path'])))
    p=b.safe(src,ABOUT);stock=about['verify'](p.read_bytes(),'2046');new=stock.replace(about['ANCHOR'],about['entry'](number)+about['ANCHOR'],1)
    b.need(about['verify'](new,number)==stock,'About inverse/reapply identity failed');p.write_bytes(new)
    posts={k:v[1] for k,v in trace_files.items()}
    def reviewed_rows(name,actual):
        rows=b.js(REPORT/name)
        b.need(set(SCOPE_FILES)<=set(x[0] for x in rows) and not ({x[0] for x in rows}&set(STOCK_FRAME_BLOBS)),'wrong historical/supplemental source roster')
        revised=[[path,posts[path] if path in posts else (b.sha(p) if path==ABOUT and actual else digest),mode] for path,digest,mode in rows]
        b.need({x[0] for x,y in zip(revised,rows) if x!=y}==set(SCOPE_FILES)|({ABOUT} if actual else set()),'unexpected source postimage roster delta')
        if actual:revised += [[n,FILES[n][1],modes[n]] for n in STOCK_FRAME_BLOBS]
        (REPORT/name).write_text(json.dumps(revised,separators=(',',':'))+'\n')
    reviewed_rows('admitted-overlay-postimages.json',False)
    reviewed_rows('actual-source-postimages.json',True)
    b.write(REPORT/'supplemental-stock-source-proof.json',{'git_blobs':STOCK_FRAME_BLOBS,'source_postimages':{k:FILES[k] for k in STOCK_FRAME_BLOBS},'modes':{k:modes[k] for k in STOCK_FRAME_BLOBS},'original_overlay_count_unchanged':2558})
    sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'ci/experiments/raws-1538-ubo-apk')]
    from ci_remote import configure,remote_command,run_logged,audit
    env=dict(os.environ,PATH=str(rr.WORK/'depot_tools')+os.pathsep+os.environ['PATH'],DEPOT_TOOLS_UPDATE='0')
    # Use established strict remote build contract, no changes to signing or key.
    env,remote=configure(src,rr.WORK/'depot_tools',env)
    b.write(REPORT/'remote-configuration.json',remote)
    f.verify_overlay_postimages(src,b.js(REPORT/'actual-source-postimages.json'))
    gn=rr.WORK/'depot_tools/gn'
    signing=a['signing_graph_verifier']
    run_logged([sys.executable,str(b.safe(ROOT,signing['path'])),'--source',str(src),'--out',str(out),'--gn',str(gn),'--report',str(REPORT/'stock-signing-graph.json')],REPORT/'signing-graph.log',phase='sat2b-stock-apk-action',cwd=src,env=env,check=True)
    b.need(b.js(REPORT/'stock-signing-graph.json')==b.js(proof/'stock-signing-graph.json'),'stock APK signing graph changed')
    order=b.safe(ROOT,'ci/upgrade159/stage_public_arm64_orderfile_m159.py')
    run_logged([sys.executable,str(order),str(src),'--verify-gn',str(gn),'--out',str(out)],REPORT/'orderfile-gn.log',phase='sat2b-orderfile-link',cwd=src,env=env,check=True)
    # Actual full target and all original owning native compile edges, no manual patching APK.
    owners=runpy.run_path(str(b.safe(ROOT,a['final_verifier']['owner_resolver']['path'])))['resolve'](src,out,rr.WORK/'depot_tools',b.safe(ROOT,a['final_verifier']['prior_gates_path']))
    b.need(owners['targets'] and doc_target in owners['targets'],'SAT native compile target missing from actual production graph')
    b.write(REPORT/'native-owner-graph.json',owners)
    verifier=b.safe(ROOT,a['final_verifier']['path'])
    v=runpy.run_path(str(verifier))
    b.need(v['base64_graph_proof'](src,out)==b.js(REPORT/'base64-native-owner-graph.json'),'Base64 graph differs from #2046')
    # Two bounded strict-remote slices; the second resumes the same verified worker
    # only after a clean timeout with no failed actions and work remaining.
    audits=[]
    for index in (1,2):
        metrics=REPORT/('metrics-slice-'+str(index)+'.jsonl')
        log=REPORT/('compile-slice-'+str(index)+'.log')
        build=run_logged(remote_command(out,str(metrics),'chrome_public_apk',2400,m159_extended=True)+list(dict.fromkeys(owners['targets']+targets)),log,phase='sat2b-complete-apk-slice-'+str(index),cwd=src,env=env)
        if build.returncode==124:
            summaries=re.findall(r'Build Failure: \d+ done, (\d+) failed, (\d+) remaining',log.read_text())
            b.need(index==1 and summaries and summaries[-1][0]=='0' and int(summaries[-1][1])>0,'cannot prove clean bounded time-limit interruption')
            audits.append(audit(metrics,require_fresh=False))
            f.verify_overlay_postimages(src,b.js(REPORT/'actual-source-postimages.json'))
            continue
        build.check_returncode()
        audits.append(audit(metrics,require_fresh=False))
        break
    b.need(build.returncode==0,'bounded strict-remote APK build incomplete')
    b.write(REPORT/'full-remote-audit.json',{k:sum(row[k] for row in audits) for k in audits[-1]})
    b.write(REPORT/'slice-remote-audits.json',audits)
    b.need(b.sha(apk)!=rr.APK_SHA,'original APK reused without candidate result')
    f.verify_overlay_postimages(src,b.js(REPORT/'actual-source-postimages.json'))
    b.need(b.sha(out/'args.gn')==base['args_sha256'],'wrong final build args')
    candidate_objects={t:b.sha(b.safe(out,t)) for t in targets}
    b.need(candidate_objects==t['new_objects'] and {target:b.safe(out,target).stat().st_size for target in targets}==t['new_object_bytes'],'independent native object mismatch for Document/LocalFrameView')
    b.write(REPORT/'supplemental-native-object-equality.json',{'targets':targets,'owners':supplemental_owners,'new_objects':candidate_objects,'native_compile_object_match':True})
    # All unaffected linked payloads must stay byte-identical. Resource and
    # signatures changes are separately checked by original exact About verifier.
    new_about_entry,_=locate(apk,number)
    b.need(new_about_entry==about_entry,'About binary resource identity changed')
    with zipfile.ZipFile(apk) as z:
        names=z.namelist();b.need(len(names)==len(set(names)) and set(names)==set(old_entries),'APK entry inventory differs')
        changed=[]
        for n in names:
            with z.open(n) as stream:h=__import__('hashlib').file_digest(stream,'sha256').hexdigest()
            if h!=old_entries[n]:changed.append(n)
        b.need('lib/arm64-v8a/libchrome.so' in changed and about_entry in changed,'new native code or About not linked')
        b.need(all(n=='lib/arm64-v8a/libchrome.so' or n.startswith('META-INF/') or n=='resources.arsc' or n==about_entry for n in changed),'unexpected linked payload change '+repr(changed))
        with z.open('lib/arm64-v8a/libchrome.so') as stream:v['stream_gate'](stream,TRACE_REQUIRED,TRACE_FORBIDDEN)
    # Re-run original independent package, signer, About, ART and feature gates.
    f.ART=REPORT
    f.independent_apk_gate(apk,a,env)
    run_logged([sys.executable,str(verifier),'--source',str(src),'--out',str(out),'--apk',str(apk),'--admission',str(HERE/'full_admission.json'),'--report',str(REPORT/'apk-receipt.json')],REPORT/'final-verifier.log',phase='sat2b-full-feature-native-art-proof',cwd=src,env=env,check=True)
    final=f.validate_final_receipt(head,a,apk)
    b.need(final['runtime_verified'] is False and final['all_reviewed_feature_proofs_verified'] is True,'wrong final candidate receipt')
    result={'schema':'sandium-m159-sat2b-remove-pre-style-isolated-product-test-apk-v1','checkout':head,'parent':PARENT,'pipeline_number':int(number),'baseline_apk_sha256':rr.APK_SHA,'patch_sha256':SAFETY_SHA,'post_initial_style_patch_sha256':PRELAYOUT_SHA,'post_initial_style_native_receipt_sha256':POST_STYLE_DIAG_SHA,'scope_patch_sha256':SCOPE_SHA,'scope_native_receipt_sha256':SCOPE_DIAG_SHA,'base_patch_sha256':PATCH_SHA,'base_native_receipt_sha256':BASE_DIAG_SHA,'trace_only':False,'post_initial_style_candidate':True,'pre_style_scope_removed':True,'frame_owner_matches_prior_native':True,'trace_runtime_review_sha256':TRACE_RUNTIME_REVIEW_SHA,'supplemental_stock_source_proof_sha256':b.sha(REPORT/'supplemental-stock-source-proof.json'),'supplemental_native_object_equality_sha256':b.sha(REPORT/'supplemental-native-object-equality.json'),'native_compile_receipt_sha256':DIAG_SHA,'native_candidate_objects':candidate_objects,'native_compile_object_match':candidate_objects==t['new_objects'],'source_postimages':trace_files,'changed_apk_entries':changed,'final_apk_receipt_sha256':b.sha(REPORT/'apk-receipt.json'),'apk_sha256':b.sha(apk),'apk_bytes':apk.stat().st_size,'runtime_verified':False,'quality_gate_complete':False,'test_only':True}
    result.update(schema='sandium-m159-sat2b-numeric-trace-2080-isolated-diagnostic-apk-v1',trace_only=True,baseline_signed_apk_sha256=BASELINE_APK_SHA,baseline_candidate_receipt_sha256=BASELINE_CANDIDATE_SHA,baseline_final_receipt_sha256=BASELINE_FINAL_SHA,baseline_native_receipt_sha256=BASELINE_NATIVE_SHA,native_compile_receipt_sha256=TRACE_DIAG_SHA,trace_patch_sha256=TRACE_SHA,trace_source_pre_sha256=TRACE_PRE,trace_source_post_sha256=TRACE_POST)
    published=REPORT/('Sandium-'+number+'.apk')
    shutil.copyfile(apk,published);b.need(b.sha(published)==result['apk_sha256'],'candidate artifact copy drift')
    b.write(REPORT/'candidate-receipt.json',result)
    print('SAT2B_REMOVE_PRE_STYLE_SIGNED_PRODUCT_TEST_APK_VERIFIED_RUNTIME_NOT_TESTED',flush=True)

if __name__=='__main__':
    head,a,d,r,n=gate()
    if sys.argv[1:]==['preflight']:
        for p in (rr.WORK,ROOT/b.SHARDS,ROOT/b.MANIFEST,ROOT/b.RECEIPT):
            b.need(not p.exists() and not p.is_symlink(),'fresh candidate worker required')
    elif sys.argv[1:]==['run']:run(head,a,d,r,n)
    else:raise ValueError('unknown isolated SAT candidate mode')
