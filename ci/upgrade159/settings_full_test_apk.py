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
BRANCH='experiment/sandium-m159-page-cleanup-video-wrapper-test-apk-dec31'
PARENT='6762908f9733442269a3e84386205d3c899f10e3'
OLD_HYBRID_NATIVE_CHECKOUT='de2b2696289dc250562231e6690c1fe53d31f851'
OLD_NATIVE_CHECKOUT='0c1d5beeba5c858c91840a9255d5cf861ebc5ef0'
PARENT_TREE='a71d3a1364d43af17fe576d8b6bca94fc15e2ae8'
CONFIG='6c5efd9430e04147628d674ab894025b0612fff0'
DELTA=set(['A\tci/upgrade159/settings-ui-final-data/baseline.prof', 'A\tci/upgrade159/settings-ui-final-data/derived-exact-dex.json', 'A\tci/upgrade159/settings-ui-final-data/derived-profile.txt', 'A\tci/upgrade159/settings-ui-final-data/dex-final.json', 'A\tci/upgrade159/settings-ui-final-data/dex-graph.json', 'A\tci/upgrade159/settings-ui-final-data/dex-receipt.json', 'A\tci/upgrade159/settings-ui-final-data/equivalence-report.json', 'A\tci/upgrade159/settings-ui-final-data/profgen-final.json', 'A\tci/upgrade159/settings-ui-final-data/profgen-roundtrip.json', 'A\tci/upgrade159/settings-ui-final-data/signed_settings_helpers.py', 'A\tci/upgrade159/settings-ui-final-data/ui-compiled-outputs.json', 'A\tci/upgrade159/settings-ui-final-data/ui-hashes.json', 'A\tci/upgrade159/settings-ui-final-data/ui-targets.json', 'A\tci/upgrade159/settings-ui-final-data/ui.patch', 'A\tci/upgrade159/settings-ui-final-data/ui_owner_verifier.py', 'A\tci/upgrade159/settings-ui-final-data/verify_resource_delta.py', 'A\tci/upgrade159/settings-ui-final-data/wrapper-candidate.json', 'A\tci/upgrade159/settings-ui-final-data/wrapper-final.json', 'A\tci/upgrade159/settings_full_test_apk.py', 'M\t.circleci/config.yml'])
PATCH=HERE/'sat2b-byline-native.patch'
DIAG=HERE/'sat2b-byline-native-proof.json'
PATCH_SHA='af087ea7228ba5bb26d7835086299a644223c8f44fcbe66dcfd8a31919c331e2'
DIAG_SHA='1115fd9da7a1a6f181b47c4cb3ed1954b0340e76251bca39316f997f2579133a'
FILES={
 'third_party/blink/renderer/core/dom/document.cc':('88848af5dfbd1444d1437c6a988f648883271bb5b2ef562c5545579268608e08','0c8ed36a9b7e83ab659c8978f558adbd69cc3c0d623e300358899acf44170d6c'),
 'third_party/blink/renderer/core/dom/document.h':('cfd96cbea44b18de5e6e684b3325977ee26623fecf3ecdfa0f2e308b46a930c5','654049b4e9d8c5ea10b63793417a6840ff56a08c0acbb90385b56ecddd674697')}
REPORT=ROOT/'artifacts/settings-full-test-apk'
UI_DATA=HERE/'settings-ui-final-data'
UI_PINS={'ci/upgrade159/settings-ui-final-data/baseline.prof': 'f163af6196116f0213fc393eabef6f13f92209c5b44a18854eaa2ff22297425a', 'ci/upgrade159/settings-ui-final-data/derived-exact-dex.json': '11c1dde98f755e8fca3237a5c0dc6d77760e3d73392afe0650a4c10460851f7b', 'ci/upgrade159/settings-ui-final-data/derived-profile.txt': '70a77aba773a3125ed25a7f121c9ed5bfd3d6930e3bb3235f24920715d6fe56d', 'ci/upgrade159/settings-ui-final-data/dex-final.json': '8b84a02e375f8742e15853529cb5696bae3d9658fe126dad2cacb4687b7fb2a1', 'ci/upgrade159/settings-ui-final-data/dex-graph.json': '027793f19beb64706fb573ac94a2f8a6de1a2d7c88c838b4a062c980ae73ba39', 'ci/upgrade159/settings-ui-final-data/dex-receipt.json': '8aaa8e7c359723b2384076c30d870d0d9a2cf9ffd3fc01605afd4d9dfca25427', 'ci/upgrade159/settings-ui-final-data/equivalence-report.json': '002f0f4c9461ae1d70093ac11c7915ae05d98d0056add5c1d42d86ba8e2d936f', 'ci/upgrade159/settings-ui-final-data/profgen-final.json': '25a5f0307fd1f13bc5ad0577f5017483be155ca3182ab6b39f84f60be3f46317', 'ci/upgrade159/settings-ui-final-data/profgen-roundtrip.json': '5b8406299406727a651e1a2d927e0a4c4f685a4d607aee869f5f2d0c5225876a', 'ci/upgrade159/settings-ui-final-data/signed_settings_helpers.py': '7c818c89cec60ed24c38e56d70a5fb3780f4732316e72c8f3e1c2dba2de1ca38', 'ci/upgrade159/settings-ui-final-data/ui-compiled-outputs.json': '1fa5dedb5584bd21be91c00156b33ed3ce2506be0c7dfefcaa19f08e0e8686ac', 'ci/upgrade159/settings-ui-final-data/ui-hashes.json': 'aba66d144b83566feb02288bf29f481af6f065bb74c5439bef9ff94d678b4578', 'ci/upgrade159/settings-ui-final-data/ui-targets.json': 'ee71803fc992986c86d5f0c3037e3f77760c6145cafd96935a0f627448459374', 'ci/upgrade159/settings-ui-final-data/ui.patch': 'cf71205fcce7f49bdcc6b32e9b3856ab80961db1652e43a653050d367a15a304', 'ci/upgrade159/settings-ui-final-data/ui_owner_verifier.py': '664e21e284b51b8ac752df5c849d55f2c85816487857b78e931dd5a8e1d07bcc', 'ci/upgrade159/settings-ui-final-data/verify_resource_delta.py': '752f89b8026c67b2ebe94d00059e281630e97e200c5f79148cf50f6a834d3190', 'ci/upgrade159/settings-ui-final-data/wrapper-candidate.json': 'f9d0ef0a81ccf0324bbad5e078c6b03cc394c4f17bebf479c264c5833ca47cb0', 'ci/upgrade159/settings-ui-final-data/wrapper-final.json': '41b238e3ce0440fcd3329c6461c2f362b0e2ce0fc624f2e7e1192b10f5f2e264'}
WRAPPER_URL='https://output.circle-artifacts.com/output/job/6b41eb74-6c86-4811-8e33-8425075bbdc7/artifacts/0/sandium-page-cleanup-video-wrapper-test-apk/verified/Sandium-2124.apk'
WRAPPER_SHA='9303fba734f2a90bb0f6cbed7d2511737b7bd6973b559e47497a3bc1e31fc0a7'
WRAPPER_BYTES=340784679

EXT_PATCH=HERE/'page-cleanup-video-wrapper-native.patch'
EXT_PATCH_SHA='19006efd7ba38a1cdcff80f706f35d3bd4dbcb3f6edff868f9a260ec1a37d858'
EXT_PROOF=HERE/'page-cleanup-video-wrapper-native-proof.json'
EXT_PROOF_SHA='7c2105e0f856f088cdb842b274cfab628fdb23cdc4b5fd0a69801c665b23784c'
EXT_SOURCE='chrome/renderer/chrome_render_frame_observer.cc'
EXT_PRE='6268a3def78c278fdda06d4831efd14246d668ebf6d1ebfdcbc88d1753042916'
EXT_POST='dfca0832075951c3b79dff0810acf045b29f2b815c577534c6f5651006eee98a'
EXT_TARGET='obj/chrome/renderer/renderer/chrome_render_frame_observer.o'
EXT_OLD='22ab475304cecce9943b72c086cf382f482519fc283dece605a8782f8e77d7a7'
EXT_NEW='0486210568e5344c85c56bbcbfaa5e48a1df1bc6933f4476bcc87cf21640706f'
EXT_BYTES=1620044
EXT_REQUIRED=['sandium-smart-blank-box-v1', 'data-sandium-blank-wrapper-v2', 'exclusivePlayback']
GENERAL=HERE/'sat-general-roles-native.patch'
GENERAL_SHA='b60d725a662e19a777e944fa966c7686fbd8af6f8ce678ff58551de904dc693c'
GENERAL_FILES={'third_party/blink/renderer/core/dom/document.cc':('9b42bd1fb083489a57f2cd5d6df9ed6bb7470bce5ff8d8cf350d1234a1e3c25d','586b5dd3f80eb580a499fb9f20146495d749af61929d6e043ed0d4a81ae1e70c'), 'third_party/blink/renderer/core/css/resolver/style_resolver.cc':('58f2b50aa524306581eddcabdc6ab0163696f314b57dd6b3ab64d9835297d882','f92137f1856b4667a095e4ccbb55cd598a2a5312f2da9aec702594226fdcd2a7')}
GENERAL_NATIVE=HERE/'sat-general-roles-native-proof.json'
GENERAL_NATIVE_SHA='ef37816c595016d4c43a837d00f4375b12e906c68e5174b141c501eb8bfc93a6'
GENERAL_REQUIRED=['SandiumSATGeneralRoleAdmitted','SandiumSATGeneralRoleVetoed','SandiumSATGeneralAtomicDisposition']

SCOPE=HERE/'sat2b-hybrid-scope-native.patch'
SCOPE_SHA='4b24030e839253da698eec54f8a2b3a9dedad310ebf9d0964075d6505f9ff85e'
SCOPE_POST='9b42bd1fb083489a57f2cd5d6df9ed6bb7470bce5ff8d8cf350d1234a1e3c25d'
SCOPE_DIAG=HERE/'sat2b-hybrid-scope-native-proof.json'
SCOPE_DIAG_SHA='ee433d419e440ea430765f9f051042517806f70f15665e62b4823cb79967a173'
SCOPE_REQUIRED=['ScriptForbiddenScope forbid_sat_script;']
ENTRY=HERE/'sat2b-hybrid-entry-native.patch'
ENTRY_SHA='e59d80e8d8998b65696522bfc5a39694ee90bf5c2a81c4e98ad5e036baa7d100'
ENTRY_POST='de8462007d9c1a6ca4e0bd44ba2224be18136d1ece2a1c694c4182e68a9e1735'
ENTRY_DIAG=HERE/'sat2b-hybrid-entry-native-proof.json'
ENTRY_DIAG_SHA='88b369e0128e72c6bd16ad4db6e4c98e618e6abfd1ff6ed86e35c829761d2640'
ENTRY_REQUIRED=['SandiumSATHybridEntryGateSnapshot']
HYBRID=HERE/'sat2b-hybrid-admission-native.patch'
HYBRID_SHA='68e0a838ea953d73244198a11b42acdbc37060b47430d89fa6c99593e3a6861e'
HYBRID_POST='a22c700b1f422dc5a9d85ae34acfacd5827cb44148eb784b9ec688b0db7a6104'
HYBRID_DIAG=HERE/'sat2b-hybrid-admission-native-proof.json'
HYBRID_DIAG_SHA='68719e55fbaf6dc5c3f708ad516cffd4f847b3618cb5aa9fb339106d1545670b'
HYBRID_REQUIRED=['SandiumSATHybridAdmissionSeal','SandiumSATHybridAdmissionDiscovery','SandiumSATHybridAdmissionTitleRejected','SandiumSATHybridAdmissionPreflight','SandiumSATHybridAdmissionFinish']
ABOUT='chrome/android/java/res/xml/about_chrome_preferences.xml'

TRACE=HERE/'sat2b-old-admission-2064-native.patch'
TRACE_SHA='f51decf47dcea79a4d6fd2c04f35f3c940000e1d42df2300b29d0f329257a1d5'
TRACE_DIAG=HERE/'sat2b-old-admission-2064-native-proof.json'
TRACE_DIAG_SHA='b51fb7d4989ff037da5bbf8641fa2a53ba4f7faabf82874e3133957e6cb0e704'
TRACE_PRE='0c8ed36a9b7e83ab659c8978f558adbd69cc3c0d623e300358899acf44170d6c'
TRACE_POST='359bfd9dac215d1da1f39987457824383c4ad8cfbbfee068e96b04db6bd49cf8'
TRACE_DOC='third_party/blink/renderer/core/dom/document.cc'
TRACE_REQUIRED=['SandiumSATDeclaredBodyByline', 'SandiumSATHybridDiscovery', 'SandiumSATHybridProse', 'SandiumSATHybridAuthorPreflight', 'SandiumSATHybridProbeCount', 'SandiumSATLegacyAdmissionAttempt', 'SandiumSATLegacyAdmissionOutcome', 'SandiumSATLegacyAdmissionWitness', 'SandiumSATLegacyAdmissionCap', 'SandiumSATLegacyAdmissionFirstPaint', 'SandiumSATLegacyEditorialFirstStyle', 'SandiumSATLegacyProseRoleApplied']
TRACE_FORBIDDEN=['SandiumSATNormalLifecycleTransaction', 'SandiumSATNormalLifecycleGate', 'SandiumSATNormalLifecyclePrepared', 'SandiumSATNormalLifecycleFirstPaint', 'SandiumSATLifecyclePathEntry', 'SandiumSATHybridGate', 'SandiumSATHybridFirstPaintGate', 'SandiumSATPostInitialStyleGate', 'SandiumSATPostInitialStylePrepared', 'SandiumSATPostInitialStylePreflight', 'SandiumSATPostInitialStyleTransaction', 'SandiumSATLegacyMapIdentity', 'SandiumSATLegacyMapFonts', 'SandiumSATExplicitMapIdentity', 'SandiumSATExplicitMapFonts', 'SandiumSATLegacyRetention', 'SandiumSATLegacyCredential', 'SandiumSATOldMapAuthorVeto', 'SandiumSATLegacyRebind', 'SandiumSATLegacyRebindResult']
BASELINE_CANDIDATE=HERE/'sat2b-old-admission-2064-baseline-candidate.json'
BASELINE_FINAL=HERE/'sat2b-old-admission-2064-baseline-final.json'
BASELINE_CANDIDATE_SHA='99ab8500660c4cf3714808b2e4459c7b3b25c71d5714911b1e5cc8af3c8b802f'
BASELINE_FINAL_SHA='013196bfcf44db14e5696dba6e9f35368b0a0ee8b0cebffd2bc61adada25b750'
BASELINE_APK_SHA='03a244a4e369569be97c2c3d28108f9868ebcc7efb197dd4a2abdad65582e79e'
BASELINE_CHECKOUT='f82708c02f720aab73ffeec7266a4dfe8a7c298e'
BASELINE_NATIVE_SHA='1115fd9da7a1a6f181b47c4cb3ed1954b0340e76251bca39316f997f2579133a'

def gate():
    b.need(isinstance(DIAG_SHA,str) and re.fullmatch(r'[a-f0-9]{64}',DIAG_SHA),'HOLD: actual #2063 native receipt not reviewed and pinned')
    b.need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB')=='m159-settings-full-test-apk','wrong isolated test lane')
    b.need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'release signing credentials prohibited')
    head=b.git(ROOT,'rev-parse','HEAD')
    b.need(head==os.environ['CIRCLE_SHA1'] and b.git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,PARENT] and b.git(ROOT,'rev-parse',PARENT+'^{tree}')==PARENT_TREE,'wrong reviewed direct parent')
    b.need(b.git(ROOT,'rev-parse',PARENT+':.circleci/config.yml')=='156eda8421c89ba61890dabab8a35d557342dbd4' and b.git(ROOT,'rev-parse',head+':.circleci/config.yml')==CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',PARENT,head).splitlines())==DELTA,'wrong reviewed successor delta/config')
    pins={'ci/upgrade159/reconstructed_readback.py':'57204e5d623f6bba449d23b1e5a2e6a8801d2ffbc973f028296cd2069c228bbf',
          'ci/upgrade159/reconstruct_full_backup.py':'cef619f11adebe681ca21f22f1600869fb20242b2362ae947829e9637ddfe970',
          'ci/upgrade159/full_workspace_backup.py':rr.HELPER_SHA,
          'ci/upgrade159/full_mode.py':'a85e23033a99d5b691554b992587c0cb3b45742caa31758babba2793edcb477e',
          'ci/upgrade159/full_admission.json':'566917731554d171d01c961eed80e3570b8f4084f1b3d60885bf9d10bf22e6d2',
          'ci/upgrade159/reconstruction-proof-pins.json':rr.PINS_SHA,
          'ci/upgrade159/reconstructed-producer-receipt.json':rr.RECEIPT_SHA,
          'ci/upgrade159/sat2b-byline-native.patch':PATCH_SHA,
          'ci/upgrade159/sat2b-byline-native-proof.json':DIAG_SHA}
    for name,h in pins.items():b.need(b.sha(b.safe(ROOT,name))==h,'wrong exact admission input '+name)
    a=b.js(HERE/'full_admission.json');b.need(a['approved'] is True and a['mode']=='full' and a['chromium']==b.CHROMIUM,'wrong original full product admission')
    for name,h in a['pinned_files'].items():b.need(b.sha(b.safe(ROOT,name))==h,'wrong retained original pin '+name)
    for row in (a['about_stage'],a['about_binary_verifier'],a['signing_graph_verifier'],a['final_verifier'],a['final_verifier']['owner_resolver']):
        b.need(b.sha(b.safe(ROOT,row['path']))==row['sha256'],'wrong original verifier pin '+row['path'])
    b.need(b.sha(HERE/'sat2b-retry-native-compile.patch')=='688bc3faed8feae64ec4726115c245cc695670e44d1f198828762fdf88fbfa2d' and b.sha(HERE/'sat2b-native-proof.json')=='6f7bb66686dc16d0e3d71c640a404f481bc9f8ab20032d4663cfd436f6e20c45','wrong exact retained prior SAT2B evidence')
    d=b.js(DIAG)
    b.need(d['schema']=='sandium-sat2b-byline-native-diagnostic-v1' and d['parent']=='4d73572fdbdb53c88a02500aa2da91ca960e59a9' and d['target']=='obj/third_party/blink/renderer/core/core_hot/document.o' and d['old_object_sha256']=='5b7bd532cb3b9dce05bb9e608628b386e63a88c24bacbe2b9df016d0be51f150' and re.fullmatch(r'[a-f0-9]{64}',d['new_object_sha256']) and d['new_object_sha256']!=d['old_object_sha256'] and type(d['new_object_bytes']) is int and d['new_object_bytes']>0 and d['runtime_verified'] is False and d['quality_gate_complete'] is False,'wrong exact #2063 actual native object/lineage proof')
    b.need(d['checkout']=='561355efbe4f04370ca6fe6475733ed0de4a6200' and d['patch_sha256']==PATCH_SHA and d['source_postimages']=={k:list(v) for k,v in FILES.items()} and d['native_compile_verified'] is True and d['original_apk_sha256']==rr.APK_SHA and d['original_apk_unchanged'] is True and d['apk_produced'] is False and d['signing_attempted'] is False,'wrong independent native compile receipt')
    b.need(b.sha(TRACE)==TRACE_SHA and b.sha(TRACE_DIAG)==TRACE_DIAG_SHA and b.sha(BASELINE_CANDIDATE)==BASELINE_CANDIDATE_SHA and b.sha(BASELINE_FINAL)==BASELINE_FINAL_SHA,'wrong exact numeric trace or baseline signed receipt')
    t=b.js(TRACE_DIAG);bc=b.js(BASELINE_CANDIDATE);bf=b.js(BASELINE_FINAL)
    b.need(bc['checkout']==bf['checkout']==BASELINE_CHECKOUT and bc['apk_sha256']==bf['apk_sha256']==BASELINE_APK_SHA and bc['final_apk_receipt_sha256']==BASELINE_FINAL_SHA and bc['native_compile_receipt_sha256']==BASELINE_NATIVE_SHA and bc['native_compile_object_match'] is True and bc['runtime_verified'] is False and bc['quality_gate_complete'] is False and bc['test_only'] is True and bf['apk_signature_verified'] is True and bf['apk_signer_sha256']=='32a2fc74d731105859e5a85df16d95f102d85b22099b8064c5d8915c61dad1e0' and bf['all_reviewed_feature_proofs_verified'] is True and len(bf['verified_feature_gate_ids'])==17 and bf['runtime_verified'] is False and bf['official_release'] is False,'wrong exact signed baseline proof')
    b.need(t['schema']=='sandium-sat2b-old-admission-2064-native-diagnostic-v1' and t['checkout']==OLD_NATIVE_CHECKOUT and t['parent']==BASELINE_CHECKOUT and t['baseline_signed_apk_sha256']==BASELINE_APK_SHA and t['baseline_candidate_receipt_sha256']==BASELINE_CANDIDATE_SHA and t['baseline_final_receipt_sha256']==BASELINE_FINAL_SHA and t['baseline_native_receipt_sha256']==BASELINE_NATIVE_SHA and t['trace_patch_sha256']==TRACE_SHA and t['trace_source_pre_sha256']==TRACE_PRE and t['trace_source_post_sha256']==TRACE_POST and t['trace_only'] is True and t['native_compile_verified'] is True and t['original_apk_sha256']==rr.APK_SHA and t['original_apk_unchanged'] is True and t['apk_produced'] is False and t['signing_attempted'] is False and t['runtime_verified'] is False and t['quality_gate_complete'] is False,'wrong exact independently compiled numeric trace proof')
    trace_files=dict(FILES);b.need(FILES[TRACE_DOC][1]==TRACE_PRE,'wrong exact prior source trace preimage')
    trace_files[TRACE_DOC]=(FILES[TRACE_DOC][0],TRACE_POST)
    b.need(t['source_postimages']=={k:list(v) for k,v in trace_files.items()} and bc['source_postimages']=={k:list(v) for k,v in FILES.items()},'wrong exact trace-only source roster')
    b.need(t['target']==d['target']=='obj/third_party/blink/renderer/core/core_hot/document.o' and t['old_object_sha256']==d['old_object_sha256'] and t['new_object_sha256']=='b7ceee2e2daa7f9f8bd480e6e3e4ed60d3345538ad5450118cd44531a87c4a06' and t['new_object_bytes']==6667844 and t['new_object_sha256']!=d['new_object_sha256'] and bc['native_candidate_object_sha256']==d['new_object_sha256'],'wrong exact new independent Document object')
    b.need(re.fullmatch(r'[a-f0-9]{64}',HYBRID_DIAG_SHA) and b.sha(HYBRID_DIAG)==HYBRID_DIAG_SHA and b.sha(HYBRID)==HYBRID_SHA,'HOLD: exact #2092 native proof and patch not verified')
    h=b.js(HYBRID_DIAG)
    hybrid_files=dict(trace_files);hybrid_files[TRACE_DOC]=(FILES[TRACE_DOC][0],HYBRID_POST)
    b.need(h['schema']=='sandium-sat2b-hybrid-admission-native-diagnostic-v1' and h['checkout']==OLD_HYBRID_NATIVE_CHECKOUT and h['parent']=='030bdb73dad4e088fde0ed1e7b53fa10a6bb2064' and h['hybrid_patch_sha256']==HYBRID_SHA and h['hybrid_source_pre_sha256']==TRACE_POST and h['hybrid_source_post_sha256']==HYBRID_POST and h['source_postimages']=={k:list(v) for k,v in hybrid_files.items()} and h['prior_native_receipt_sha256']==TRACE_DIAG_SHA and h['prior_object_sha256']==t['new_object_sha256'] and h['trace_only'] is True and h['native_compile_verified'] is True and h['original_apk_sha256']==rr.APK_SHA and h['original_apk_unchanged'] is True and h['apk_produced'] is False and h['signing_attempted'] is False and h['runtime_verified'] is False and h['quality_gate_complete'] is False,'wrong exact hybrid native proof')
    b.need(h['target']==t['target'] and h['old_object_sha256']==t['old_object_sha256'] and re.fullmatch(r'[a-f0-9]{64}',h['new_object_sha256']) and h['new_object_sha256'] not in (t['old_object_sha256'],t['new_object_sha256'],d['new_object_sha256']) and type(h['new_object_bytes']) is int and h['new_object_bytes']>0,'wrong exact hybrid native object')
    b.need(re.fullmatch(r'[a-f0-9]{64}',ENTRY_DIAG_SHA) and b.sha(ENTRY_DIAG)==ENTRY_DIAG_SHA and b.sha(ENTRY)==ENTRY_SHA,'HOLD exact #2095 native proof or patch unverified')
    ep=b.js(ENTRY_DIAG)
    entry_files=dict(hybrid_files);entry_files[TRACE_DOC]=(FILES[TRACE_DOC][0],ENTRY_POST)
    b.need(ep['schema']=='sandium-sat2b-hybrid-entry-native-diagnostic-v1' and ep['checkout']=='bbd93290ffa17995be9d45dbdb1a4094eadfd68c' and ep['parent']=='a62dad409840e6a0bc93e3216d90105ee3688fb2' and ep['entry_patch_sha256']==ENTRY_SHA and ep['entry_source_pre_sha256']==HYBRID_POST and ep['entry_source_post_sha256']==ENTRY_POST and ep['source_postimages']=={k:list(v) for k,v in entry_files.items()} and ep['entry_prior_native_receipt_sha256']==HYBRID_DIAG_SHA and ep['entry_prior_object_sha256']==h['new_object_sha256'] and ep['trace_only'] is True and ep['native_compile_verified'] is True and ep['original_apk_sha256']==rr.APK_SHA and ep['original_apk_unchanged'] is True and ep['apk_produced'] is False and ep['signing_attempted'] is False and ep['runtime_verified'] is False and ep['quality_gate_complete'] is False,'wrong exact entry native proof')
    b.need(ep['target']==h['target'] and ep['old_object_sha256']==h['old_object_sha256'] and re.fullmatch(r'[a-f0-9]{64}',ep['new_object_sha256']) and ep['new_object_sha256'] not in (h['old_object_sha256'],h['new_object_sha256'],t['new_object_sha256'],d['new_object_sha256']) and type(ep['new_object_bytes']) is int and ep['new_object_bytes']>0,'wrong exact entry native object')
    b.need(re.fullmatch(r'[a-f0-9]{64}',SCOPE_DIAG_SHA) and b.sha(SCOPE_DIAG)==SCOPE_DIAG_SHA and b.sha(SCOPE)==SCOPE_SHA,'HOLD exact #2097 native proof or patch unverified')
    sp=b.js(SCOPE_DIAG)
    scope_files=dict(entry_files);scope_files[TRACE_DOC]=(FILES[TRACE_DOC][0],SCOPE_POST)
    b.need(sp['schema']=='sandium-sat2b-hybrid-scope-native-candidate-v1' and sp['checkout']=='ea1c9f42b9ea5837a953762f080caa47dc50e6bd' and sp['parent']=='26ae5cba835625230edd963dc543d9c78fe1c51e' and sp['scope_patch_sha256']==SCOPE_SHA and sp['scope_source_pre_sha256']==ENTRY_POST and sp['scope_source_post_sha256']==SCOPE_POST and sp['source_postimages']=={k:list(v) for k,v in scope_files.items()} and sp['scope_prior_native_receipt_sha256']==ENTRY_DIAG_SHA and sp['scope_prior_object_sha256']==ep['new_object_sha256'] and sp['trace_only'] is False and sp['behavior_candidate'] is True and sp['native_compile_verified'] is True and sp['original_apk_sha256']==rr.APK_SHA and sp['original_apk_unchanged'] is True and sp['apk_produced'] is False and sp['signing_attempted'] is False and sp['runtime_verified'] is False and sp['quality_gate_complete'] is False,'wrong exact scope native proof')
    b.need(re.fullmatch(r'[a-f0-9]{64}',GENERAL_SHA) and b.sha(GENERAL)==GENERAL_SHA and re.fullmatch(r'[a-f0-9]{64}',GENERAL_NATIVE_SHA) and b.sha(GENERAL_NATIVE)==GENERAL_NATIVE_SHA,'HOLD exact general patch/native proof not reviewed')
    g=b.js(GENERAL_NATIVE)
    b.need(g['schema']=='sandium-sat-general-roles-native-candidate-v1' and g['checkout']=='0a98c7ccfd9ea879492bcf23e2f04b9c67d6fbf9' and g['parent']=='e91612b1e23c8dd208c8b405949aabc0ead9d9dc' and g['general_patch_sha256']==GENERAL_SHA and g['general_source_postimages']=={k:list(v) for k,v in GENERAL_FILES.items()} and g['general_prior_native_receipt_sha256']==SCOPE_DIAG_SHA and g['general_prior_document_object_sha256']==sp['new_object_sha256'] and g['native_compile_verified'] is True and g['original_apk_sha256']==rr.APK_SHA and g['original_apk_unchanged'] is True and g['apk_produced'] is False and g['signing_attempted'] is False and g['runtime_verified'] is False and g['quality_gate_complete'] is False,'wrong exact independently compiled general native proof')
    b.need(g['previous_general_native_receipt_sha256']=='154093c1e0e4c732078445a93c5496b4338a45570f7ebb627d6e32ab01ee736a' and g['previous_general_document_object_sha256']=='aa79a41bc45f4804c49c0bc233f71ce560c8070296f25a24ad7d9cdf57d52557' and g['previous_general_style_object_sha256']=='73a661ec28270203658df6f5dc44b53f7ff2af5733e8f32e06a6c256eef7e362','wrong prior general native object proof')
    b.need(len(g['general_owners'])==len(GENERAL_FILES) and {o['source'] for o in g['general_owners']}==set(GENERAL_FILES) and all(o['new_object_sha256']!=o['old_object_sha256'] and o['new_object_bytes']>0 for o in g['general_owners']),'wrong general owner object evidence')
    r=b.js(rr.RECEIPT_PATH)
    b.need(r['producer_checkout']==rr.PRODUCER and r['reconstruction_checkout']==rr.RECOVERY and r['physical_key']==rr.KEY and r['output_proof']['apk_sha256']==rr.APK_SHA and r['workspace_absolute_path']==str(rr.WORK),'wrong exact restored receipt')
    b.need(b.sha(EXT_PATCH)==EXT_PATCH_SHA and b.sha(EXT_PROOF)==EXT_PROOF_SHA,'wrong independent added feature proof')
    ex=b.js(EXT_PROOF)
    b.need(ex['checkout']=='6965607ffb444d6f4f88259550a0405f43c4715b' and ex['schema']=='sandium-page-cleanup-video-wrapper-native-v1' and ex['source_pre_sha256']==EXT_PRE and ex['source_post_sha256']==EXT_POST and ex['source']==EXT_SOURCE and ex['target']==EXT_TARGET and ex['old_object_sha256']==EXT_OLD and ex['new_object_sha256']==EXT_NEW and ex['new_object_bytes']==EXT_BYTES and ex['native_compile_verified'] is True and ex['original_apk_unchanged'] is True and ex['apk_produced'] is False and ex['signing_attempted'] is False,'wrong exact added feature source/owner proof')
    b.need(all(b.sha(b.safe(ROOT,n))==h for n,h in UI_PINS.items()),'wrong actual candidate admission evidence')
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
    b.need(b.sha(apk)==rr.APK_SHA and b.sha(b.safe(out,d['target']))==d['old_object_sha256'],'wrong exact authenticated prior outputs')
    ui=runpy.run_path(str(UI_DATA/'signed_settings_helpers.py'))
    ui['capture_resources'](src,out,rr.WORK/'depot_tools/gn',dict(os.environ,PATH=str(rr.WORK/'depot_tools')+os.pathsep+os.environ['PATH'],DEPOT_TOOLS_UPDATE='0'),apk,REPORT,b)
    modes={}
    for name,(pre,post) in FILES.items():
        source=b.safe(src,name);b.need(b.sha(source)==pre,'wrong reviewed SAT source preimage '+name);modes[name]=stat.S_IMODE(source.stat().st_mode)
    subprocess.run(['git','apply','--check','--whitespace=nowarn',str(PATCH)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply','--whitespace=nowarn',str(PATCH)],cwd=src,check=True,timeout=30)
    for name,(pre,post) in FILES.items():
        source=b.safe(src,name);b.need(b.sha(source)==post,'wrong exact SAT source postimage '+name)
        if stat.S_IMODE(source.stat().st_mode)!=modes[name]:source.chmod(modes[name])
        b.need(stat.S_IMODE(source.stat().st_mode)==modes[name],'wrong exact source mode '+name)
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
    h=b.js(HYBRID_DIAG)
    b.need(b.sha(source)==TRACE_POST,'wrong exact hybrid source preimage')
    subprocess.run(['git','apply','--check','--whitespace=nowarn',str(HYBRID)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply','--whitespace=nowarn',str(HYBRID)],cwd=src,check=True,timeout=30)
    b.need(b.sha(source)==HYBRID_POST and stat.S_IMODE(source.stat().st_mode)==modes[TRACE_DOC],'wrong hybrid source postimage/mode')
    raw=source.read_bytes();b.need(all(x.encode() in raw for x in TRACE_REQUIRED+HYBRID_REQUIRED) and all(x.encode() not in raw for x in TRACE_FORBIDDEN),'wrong hybrid markers')
    trace_files[TRACE_DOC]=(FILES[TRACE_DOC][0],HYBRID_POST)
    entry_proof=b.js(ENTRY_DIAG)
    b.need(b.sha(source)==HYBRID_POST,'wrong exact entry source preimage')
    subprocess.run(['git','apply','--check','--whitespace=nowarn',str(ENTRY)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply','--whitespace=nowarn',str(ENTRY)],cwd=src,check=True,timeout=30)
    b.need(b.sha(source)==ENTRY_POST and stat.S_IMODE(source.stat().st_mode)==modes[TRACE_DOC],'wrong entry source postimage/mode')
    raw=source.read_bytes();b.need(all(x.encode() in raw for x in TRACE_REQUIRED+HYBRID_REQUIRED+ENTRY_REQUIRED) and all(x.encode() not in raw for x in TRACE_FORBIDDEN),'wrong entry trace marker scope')
    scope_proof=b.js(SCOPE_DIAG)
    b.need(b.sha(source)==ENTRY_POST,'wrong scope patch preimage')
    subprocess.run(['git','apply','--check','--whitespace=nowarn',str(SCOPE)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply','--whitespace=nowarn',str(SCOPE)],cwd=src,check=True,timeout=30)
    b.need(b.sha(source)==SCOPE_POST and stat.S_IMODE(source.stat().st_mode)==modes[TRACE_DOC],'wrong scope source postimage/mode')
    raw=source.read_bytes();b.need(all(x.encode() in raw for x in TRACE_REQUIRED+HYBRID_REQUIRED+ENTRY_REQUIRED+SCOPE_REQUIRED) and all(x.encode() not in raw for x in TRACE_FORBIDDEN),'wrong scope candidate source and retained marker scope')
    trace_files[TRACE_DOC]=(FILES[TRACE_DOC][0],SCOPE_POST)
    general_proof=b.js(GENERAL_NATIVE)
    for name,(pre,post) in GENERAL_FILES.items():
        p=b.safe(src,name);b.need(b.sha(p)==pre and stat.S_IMODE(p.stat().st_mode)==0o664,'wrong exact general preimage/mode '+name)
    subprocess.run(['git','apply','--check',str(GENERAL)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply',str(GENERAL)],cwd=src,check=True,timeout=30)
    for name,(pre,post) in GENERAL_FILES.items():
        p=b.safe(src,name);b.need(b.sha(p)==post and stat.S_IMODE(p.stat().st_mode)==0o664,'wrong exact general postimage/mode '+name)
        trace_files[name]=(FILES[name][0] if name in FILES else pre,post)
    # Independently reviewed additional native change, disjoint from SAT.
    ex=b.js(EXT_PROOF); ext=b.safe(src,EXT_SOURCE)
    ext_mode=stat.S_IMODE(ext.stat().st_mode)
    ext_rows=[x for x in b.js(proof/'actual-source-postimages.json') if x[0]==EXT_SOURCE]
    b.need(len(ext_rows)==1 and ext_rows[0][1]==EXT_PRE and ext_rows[0][2]==ext_mode and b.sha(ext)==EXT_PRE and b.sha(b.safe(out,EXT_TARGET))==EXT_OLD,'added feature exact source/mode/object preimage differs')
    subprocess.run(['git','apply','--check',str(EXT_PATCH)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply',str(EXT_PATCH)],cwd=src,check=True,timeout=30)
    b.need(b.sha(ext)==EXT_POST,'added feature postimage differs')
    if stat.S_IMODE(ext.stat().st_mode)!=ext_mode: ext.chmod(ext_mode)
    b.need(stat.S_IMODE(ext.stat().st_mode)==ext_mode,'added feature mode differs')
    trace_files[EXT_SOURCE]=(EXT_PRE,EXT_POST)
    ui_state=ui['stage'](src,proof,UI_DATA,b)
    trace_files.update(ui_state['legacy_changes'])
    sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'ci/experiments/raws-1538-ubo-apk')]
    from ci_remote import configure,remote_command,run_logged,audit
    pre_env=dict(os.environ,PATH=str(rr.WORK/'depot_tools')+os.pathsep+os.environ['PATH'],DEPOT_TOOLS_UPDATE='0')
    pre_env,pre_remote=configure(src,rr.WORK/'depot_tools',pre_env)
    b.write(REPORT/'ui-pre-about-remote-configuration.json',pre_remote)
    ui['pre_about'](src,out,rr.WORK/'depot_tools',UI_DATA,REPORT,b,pre_env,ui_state)
    about=runpy.run_path(str(b.safe(ROOT,a['about_stage']['path'])))
    p=b.safe(src,ABOUT);stock=about['verify'](p.read_bytes(),'2046');new=stock.replace(about['ANCHOR'],about['entry'](number)+about['ANCHOR'],1)
    b.need(about['verify'](new,number)==stock,'About inverse/reapply identity failed');p.write_bytes(new)
    posts={k:v[1] for k,v in trace_files.items()}
    def reviewed_rows(name,actual):
        rows=b.js(REPORT/name)
        required=set(trace_files)-set(ui_state['art_changes'])
        b.need(required<=set(x[0] for x in rows) and (not actual or set(trace_files)<=set(x[0] for x in rows)),'missing old source inventory rows')
        revised=[[path,posts[path] if path in posts else (b.sha(p) if path==ABOUT and actual else digest),mode] for path,digest,mode in rows]
        b.need({x[0] for x,y in zip(revised,rows) if x!=y}==(set(trace_files)&{x[0] for x in rows})|({ABOUT} if actual else set()),'unexpected source postimage roster delta')
        (REPORT/name).write_text(json.dumps(revised,separators=(',',':'))+'\n')
    reviewed_rows('admitted-overlay-postimages.json',False)
    reviewed_rows('actual-source-postimages.json',True)
    sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'ci/experiments/raws-1538-ubo-apk')]
    from ci_remote import configure,remote_command,run_logged,audit
    env=dict(os.environ,PATH=str(rr.WORK/'depot_tools')+os.pathsep+os.environ['PATH'],DEPOT_TOOLS_UPDATE='0')
    # Use established strict remote build contract, no changes to signing or key.
    env,remote=pre_env,pre_remote
    b.write(REPORT/'remote-configuration.json',remote)
    f.verify_overlay_postimages(src,b.js(REPORT/'actual-source-postimages.json'));ui['verify_extensions'](src,ui_state,b)
    gn=rr.WORK/'depot_tools/gn'
    run_logged([str(gn),'gen',str(out)],REPORT/'ui-gn-gen.log',phase='settings-exact-gn',cwd=src,env=env,check=True)
    ui_owners=ui['verify_owners'](src,out,gn,env,UI_DATA,REPORT,b,'before')
    ui['verify_dex_graph'](src,out,rr.WORK/'depot_tools',HERE,UI_DATA,b)
    signing=a['signing_graph_verifier']
    run_logged([sys.executable,str(b.safe(ROOT,signing['path'])),'--source',str(src),'--out',str(out),'--gn',str(gn),'--report',str(REPORT/'stock-signing-graph.json')],REPORT/'signing-graph.log',phase='sat2b-stock-apk-action',cwd=src,env=env,check=True)
    b.need(b.js(REPORT/'stock-signing-graph.json')==b.js(proof/'stock-signing-graph.json'),'stock APK signing graph changed')
    order=b.safe(ROOT,'ci/upgrade159/stage_public_arm64_orderfile_m159.py')
    run_logged([sys.executable,str(order),str(src),'--verify-gn',str(gn),'--out',str(out)],REPORT/'orderfile-gn.log',phase='sat2b-orderfile-link',cwd=src,env=env,check=True)
    # Actual full target and all original owning native compile edges, no manual patching APK.
    owners=runpy.run_path(str(b.safe(ROOT,a['final_verifier']['owner_resolver']['path'])))['resolve'](src,out,rr.WORK/'depot_tools',b.safe(ROOT,a['final_verifier']['prior_gates_path']))
    b.need(owners['targets'] and d['target'] in owners['targets'],'SAT native compile target missing from actual production graph')
    b.write(REPORT/'native-owner-graph.json',owners)
    helper=runpy.run_path(str(b.safe(ROOT,a['final_verifier']['owner_resolver']['path'])))
    edges=helper['graph_edges'](src,out,list(GENERAL_FILES))
    import tempfile
    with tempfile.TemporaryFile() as inputs:
        subprocess.run([str(rr.WORK/'depot_tools/ninja'),'-C',str(out),'-t','inputs','chrome_public_apk'],cwd=src,stdout=inputs,check=True,timeout=180)
        b.need(inputs.tell()<=512*1024**2,'APK input graph exceeded bound');inputs.seek(0)
        general_owners=helper['reachable_owners'](inputs,edges,list(GENERAL_FILES))
    expected=[{k:v for k,v in o.items() if k not in ('old_object_sha256','new_object_sha256','new_object_bytes')} for o in general_proof['general_owners']]
    b.need(general_owners==expected,'general native owner graph differs from compile-only proof')
    for o in general_proof['general_owners']:
        b.need(b.sha(b.safe(out,o['target']))==o['old_object_sha256'],'general restore object differs from compile-only proof')
    b.need(EXT_TARGET in owners['targets'],'added feature not an original production owner')
    # Original full verifier resolves actual native ownership; explicitly repeat
    # signed-target reachability and exact objects against independent proof.
    ext_edges=helper['graph_edges'](src,out,[EXT_SOURCE])
    with tempfile.TemporaryFile() as ext_inputs:
        subprocess.run([str(rr.WORK/'depot_tools/ninja'),'-C',str(out),'-t','inputs','chrome_public_apk'],cwd=src,stdout=ext_inputs,check=True,timeout=180)
        b.need(ext_inputs.tell()<=512*1024**2,'APK input graph exceeds bound');ext_inputs.seek(0)
        ext_owners=helper['reachable_owners'](ext_inputs,ext_edges,[EXT_SOURCE])
    b.need(ext_owners==[ex['owner']],'added feature exact owning graph differs')
    build_targets=sorted(set(owners['targets'])|{o['target'] for o in general_owners}|{EXT_TARGET})

    verifier=b.safe(ROOT,a['final_verifier']['path'])
    v=runpy.run_path(str(verifier))
    b.need(v['base64_graph_proof'](src,out)==b.js(REPORT/'base64-native-owner-graph.json'),'Base64 graph differs from #2046')
    # Two bounded strict-remote slices; the second resumes the same verified worker
    # only after a clean timeout with no failed actions and work remaining.
    audits=[]
    for index in (1,2):
        metrics=REPORT/('metrics-slice-'+str(index)+'.jsonl')
        log=REPORT/('compile-slice-'+str(index)+'.log')
        build=run_logged(remote_command(out,str(metrics),'chrome_public_apk',2400,m159_extended=True)+build_targets,log,phase='sat2b-complete-apk-slice-'+str(index),cwd=src,env=env)
        if build.returncode==124:
            summaries=re.findall(r'Build Failure: \d+ done, (\d+) failed, (\d+) remaining',log.read_text())
            b.need(index==1 and summaries and summaries[-1][0]=='0' and int(summaries[-1][1])>0,'cannot prove clean bounded time-limit interruption')
            audits.append(audit(metrics,require_fresh=False))
            f.verify_overlay_postimages(src,b.js(REPORT/'actual-source-postimages.json'));ui['verify_extensions'](src,ui_state,b)
            continue
        build.check_returncode()
        audits.append(audit(metrics,require_fresh=False))
        break
    b.need(build.returncode==0,'bounded strict-remote APK build incomplete')
    b.write(REPORT/'full-remote-audit.json',{k:sum(row[k] for row in audits) for k in audits[-1]})
    b.write(REPORT/'slice-remote-audits.json',audits)
    b.need(b.sha(apk)!=rr.APK_SHA,'original APK reused without candidate result')
    f.verify_overlay_postimages(src,b.js(REPORT/'actual-source-postimages.json'));ui['verify_extensions'](src,ui_state,b)
    b.need(b.sha(out/'args.gn')==base['args_sha256'],'wrong final build args')
    b.need(b.sha(b.safe(out,d['target']))!=d['old_object_sha256'],'SAT native object was not rebuilt')
    candidate_object=b.sha(b.safe(out,d['target']))
    b.need(candidate_object==general_proof['new_object_sha256'] and b.safe(out,general_proof['target']).stat().st_size==general_proof['new_object_bytes'],'independent general Document native object mismatch')
    for o in general_proof['general_owners']:
        fobj=b.safe(out,o['target'])
        b.need(b.sha(fobj)==o['new_object_sha256'] and fobj.stat().st_size==o['new_object_bytes'],'independently compiled general object differs '+o['target'])
    b.write(REPORT/'general-native-owner-proof.json',general_proof['general_owners'])
    ext_obj=b.safe(out,EXT_TARGET)
    b.need(b.sha(ext_obj)==EXT_NEW and ext_obj.stat().st_size==EXT_BYTES,'independent added feature object mismatch')
    b.write(REPORT/'added-native-owner-proof.json',ex)
    # Actual compiled UI ownership, exact #2125 R8 outputs and resources.
    ui['verify_owners'](src,out,gn,env,UI_DATA,REPORT,b,'after')
    ui['verify_actual_dex'](src,out,rr.WORK/'depot_tools',HERE,UI_DATA,b)
    ui['verify_compiler_outputs'](src,out,ui_owners,UI_DATA,REPORT,b)
    changed=ui['compare_apks'](src,out,gn,env,apk,WRAPPER_URL,WRAPPER_SHA,WRAPPER_BYTES,UI_DATA,REPORT,b)
    with zipfile.ZipFile(apk) as z:
        with z.open('lib/arm64-v8a/libchrome.so') as stream:v['stream_gate'](stream,TRACE_REQUIRED+HYBRID_REQUIRED+ENTRY_REQUIRED+GENERAL_REQUIRED+EXT_REQUIRED,TRACE_FORBIDDEN)
    # Candidate-specific data admission, immutable original admission unchanged.
    a,ui_admission=ui['candidate_admission'](a,HERE,UI_DATA,b)
    # Re-run original independent package, signer, About, ART and feature gates.
    f.ART=REPORT
    f.independent_apk_gate(apk,a,env)
    run_logged([sys.executable,str(verifier),'--source',str(src),'--out',str(out),'--apk',str(apk),'--admission',str(ui_admission),'--report',str(REPORT/'apk-receipt.json')],REPORT/'final-verifier.log',phase='sat2b-full-feature-native-art-proof',cwd=src,env=env,check=True)
    final=f.validate_final_receipt(head,a,apk)
    ui['verify_final_profile'](apk,UI_DATA,REPORT,b)
    b.need(final['runtime_verified'] is False and final['all_reviewed_feature_proofs_verified'] is True,'wrong final candidate receipt')
    result={'schema':'sandium-m159-sat2b-byline-isolated-test-apk-v1','checkout':head,'parent':PARENT,'pipeline_number':int(number),'baseline_apk_sha256':rr.APK_SHA,'patch_sha256':PATCH_SHA,'native_compile_receipt_sha256':DIAG_SHA,'native_candidate_object_sha256':candidate_object,'native_compile_object_match':candidate_object==general_proof['new_object_sha256'],'source_postimages':trace_files,'changed_apk_entries':changed,'final_apk_receipt_sha256':b.sha(REPORT/'apk-receipt.json'),'apk_sha256':b.sha(apk),'apk_bytes':apk.stat().st_size,'runtime_verified':False,'quality_gate_complete':False,'test_only':True}
    result.update(schema='sandium-m159-sat2b-old-admission-2064-isolated-diagnostic-apk-v1',trace_only=True,baseline_signed_apk_sha256=BASELINE_APK_SHA,baseline_candidate_receipt_sha256=BASELINE_CANDIDATE_SHA,baseline_final_receipt_sha256=BASELINE_FINAL_SHA,baseline_native_receipt_sha256=BASELINE_NATIVE_SHA,native_compile_receipt_sha256=TRACE_DIAG_SHA,trace_patch_sha256=TRACE_SHA,trace_source_pre_sha256=TRACE_PRE,trace_source_post_sha256=TRACE_POST)
    result.update(schema='sandium-m159-sat2b-hybrid-admission-isolated-diagnostic-apk-v1',native_compile_receipt_sha256=HYBRID_DIAG_SHA,hybrid_patch_sha256=HYBRID_SHA,hybrid_source_pre_sha256=TRACE_POST,hybrid_source_post_sha256=HYBRID_POST,prior_native_receipt_sha256=TRACE_DIAG_SHA)
    result.update(schema='sandium-m159-sat2b-hybrid-entry-isolated-diagnostic-apk-v1',native_compile_receipt_sha256=ENTRY_DIAG_SHA,entry_patch_sha256=ENTRY_SHA,entry_source_pre_sha256=HYBRID_POST,entry_source_post_sha256=ENTRY_POST,entry_prior_native_receipt_sha256=HYBRID_DIAG_SHA)
    result.update(schema='sandium-m159-sat2b-hybrid-scope-isolated-test-apk-v1',trace_only=False,behavior_candidate=True,native_compile_receipt_sha256=SCOPE_DIAG_SHA,scope_patch_sha256=SCOPE_SHA,scope_source_pre_sha256=ENTRY_POST,scope_source_post_sha256=SCOPE_POST,scope_prior_native_receipt_sha256=ENTRY_DIAG_SHA)
    result.update(schema='sandium-m159-sat-general-roles-isolated-test-apk-v1',native_compile_receipt_sha256=GENERAL_NATIVE_SHA,general_patch_sha256=GENERAL_SHA,general_source_postimages=GENERAL_FILES,general_prior_native_receipt_sha256=SCOPE_DIAG_SHA,general_owners=general_proof['general_owners'])
    result.update(schema='sandium-m159-page-cleanup-video-wrapper-isolated-test-apk-v1', added_feature_native_proof_sha256=EXT_PROOF_SHA, added_feature_patch_sha256=EXT_PATCH_SHA, added_feature_source=EXT_SOURCE, added_feature_source_pre_sha256=EXT_PRE, added_feature_source_post_sha256=EXT_POST, added_feature_object_sha256=EXT_NEW, added_feature_object_match=True, retained_sat_parent_sha='2715fa07b6ebeff2211f2cf52b8be751341d6b6e')
    result.update(schema='sandium-m159-settings-full-isolated-test-apk-v1', wrapper_reference_sha256=WRAPPER_SHA, ui_dex_final_sha256=b.sha(UI_DATA/'dex-final.json'), profgen_proof_sha256=b.sha(UI_DATA/'profgen-final.json'), ui_resource_delta_sha256=b.sha(REPORT/'resource-delta.json'))
    # Stage both verified outputs outside the
    # store_artifacts source. Publish the complete pair by directory rename.
    import tempfile
    release=REPORT/'verified'
    b.need(not release.exists() and not release.is_symlink(),'candidate output already exists')
    with tempfile.TemporaryDirectory(prefix='.sat-publish-',dir=REPORT.parent) as tmp:
        stage=Path(tmp)/'verified';stage.mkdir()
        published=stage/('Sandium-'+number+'.apk')
        shutil.copyfile(apk,published);b.need(b.sha(published)==result['apk_sha256'],'candidate artifact copy drift')
        b.write(stage/'candidate-receipt.json',result)
        b.need(b.js(stage/'candidate-receipt.json')==json.loads(json.dumps(result)),'candidate receipt copy drift')
        stage.rename(release)
    print('SAT_GENERAL_ROLES_SIGNED_ISOLATED_TEST_APK_VERIFIED_RUNTIME_NOT_TESTED',flush=True)

if __name__=='__main__':
    head,a,d,r,n=gate()
    if sys.argv[1:]==['preflight']:
        for p in (rr.WORK,ROOT/b.SHARDS,ROOT/b.MANIFEST,ROOT/b.RECEIPT):
            b.need(not p.exists() and not p.is_symlink(),'fresh candidate worker required')
    elif sys.argv[1:]==['run']:run(head,a,d,r,n)
    else:raise ValueError('unknown isolated SAT candidate mode')
