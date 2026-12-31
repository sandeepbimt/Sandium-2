#!/usr/bin/env python3
"""Unsigned SPC production-native link + final R8 only, exact #2046 restore. No APK/sign/cache write.
"""
import os,re,stat,json,sys,subprocess,shutil,zipfile,runpy,hashlib,gzip,tempfile,struct
from pathlib import Path
import full_workspace_backup as b
import reconstructed_readback as rr
import full_mode as f
import resolve_native_owners as resolver

ROOT=Path(__file__).resolve().parents[2]
HERE=ROOT/'ci/upgrade159'
BRANCH='experiment/sandium-m159-spc-settings-combined-unsigned-dec31'
PARENT='ded03d19f18ff73f953c19ba66addf409ead5c7f'
BASE_2123='6965607ffb444d6f4f88259550a0405f43c4715b'
OLD_HYBRID_NATIVE_CHECKOUT='de2b2696289dc250562231e6690c1fe53d31f851'
OLD_NATIVE_CHECKOUT='0c1d5beeba5c858c91840a9255d5cf861ebc5ef0'
PARENT_TREE='4aff283e48892b58931589690df9627658882080'
CONFIG='7ece339ad63cc06d18d42e7befbc2824b4a8d0a4'
DELTA={'A\tci/upgrade159/settings-2125-final.json', 'A\tci/upgrade159/settings-2125-dex-receipt.json', 'A\tci/upgrade159/spc_settings_combined_unsigned.py', 'A\tci/upgrade159/settings-2120-compile.json', 'A\tci/upgrade159/spc-settings-combined-hashes.json', 'A\tci/upgrade159/settings-2127-art-proof.json', 'A\tci/upgrade159/spc-2126-proof.json', 'M\t.circleci/config.yml', 'A\tci/upgrade159/settings-on-spc.patch'}
PATCH=HERE/'sat2b-byline-native.patch'
DIAG=HERE/'sat2b-byline-native-proof.json'
PATCH_SHA='af087ea7228ba5bb26d7835086299a644223c8f44fcbe66dcfd8a31919c331e2'
DIAG_SHA='1115fd9da7a1a6f181b47c4cb3ed1954b0340e76251bca39316f997f2579133a'
FILES={
 'third_party/blink/renderer/core/dom/document.cc':('88848af5dfbd1444d1437c6a988f648883271bb5b2ef562c5545579268608e08','0c8ed36a9b7e83ab659c8978f558adbd69cc3c0d623e300358899acf44170d6c'),
 'third_party/blink/renderer/core/dom/document.h':('cfd96cbea44b18de5e6e684b3325977ee26623fecf3ecdfa0f2e308b46a930c5','654049b4e9d8c5ea10b63793417a6840ff56a08c0acbb90385b56ecddd674697')}
REPORT=ROOT/'artifacts/spc-settings-combined-unsigned'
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
    b.need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB')=='m159-spc-settings-combined-unsigned','wrong isolated test lane')
    b.need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'release signing credentials prohibited')
    head=b.git(ROOT,'rev-parse','HEAD')
    b.need(head==os.environ['CIRCLE_SHA1'] and b.git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,PARENT] and b.git(ROOT,'rev-parse',PARENT+'^{tree}')==PARENT_TREE,'wrong reviewed direct parent')
    b.need(b.git(ROOT,'rev-parse',PARENT+':.circleci/config.yml')=='7d9440910a1283558cd1ab2099a79458f2eaf0ea' and b.git(ROOT,'rev-parse',head+':.circleci/config.yml')==CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',PARENT,head).splitlines())==DELTA,'wrong reviewed successor delta/config')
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
    b.need(ex['checkout']==BASE_2123 and ex['schema']=='sandium-page-cleanup-video-wrapper-native-v1' and ex['source_pre_sha256']==EXT_PRE and ex['source_post_sha256']==EXT_POST and ex['source']==EXT_SOURCE and ex['target']==EXT_TARGET and ex['old_object_sha256']==EXT_OLD and ex['new_object_sha256']==EXT_NEW and ex['new_object_bytes']==EXT_BYTES and ex['native_compile_verified'] is True and ex['original_apk_unchanged'] is True and ex['apk_produced'] is False and ex['signing_attempted'] is False,'wrong exact added feature source/owner proof')
    number=os.environ['M159_PIPELINE'];b.need(re.fullmatch(r'[1-9][0-9]{0,9}',number),'missing real pipeline number')
    b.need(bool(os.environ.get('BUILDBUDDY_API_KEY')),'missing authorized strict remote credential')
    for name,h in SPC_PINS.items():
        b.need(b.sha(b.safe(HERE,name))==h,'wrong held SPC input '+name)
    rec=b.js(HERE/'spc-integrated-replay-receipt.json')
    b.need(rec['engine_sha256']=='5687fcb5b1dae32cae825de8d8dae3ee7d15c59947514b95012117ef46baf119' and rec['renderer_sha256']=='1812504eed0f4fc83e22afc8290d95ebada750ea60d6ca4a30dfb77ae34e1c01' and rec['renderer_patch_sha256']==SPC_PINS['spc-expanded-renderer.patch'] and rec['lens_patch_sha256']==SPC_PINS['spc-lens-native-ui.patch'] and rec['integrated_roster_sha256']==SPC_PINS['spc-integrated-hashes.json'] and rec['paths']==22 and rec['no_extraneous_product_changes'] is True and rec['actual_native_jni_dex_link_verified'] is False,'wrong held exact integrated replay evidence')
    b.need(b.sha(ROOT/'tools/ci_remote.py')==REMOTE_PIN and b.sha(ROOT/'tools/source_compat.py')==SOURCE_COMPAT_PIN and b.sha(HERE/'export_m159_dex.py')==EXPORTER_PIN and b.sha(HERE/'sandium_m159_art_profile.py')==PROFGEN_PIN and b.sha(HERE/'resolve_native_owners.py')==RESOLVER_PIN,'wrong established build/export adapter')
    for name,h in COMBINED_PINS.items():
        b.need(b.sha(b.safe(HERE,name))==h,'combined approved evidence pin differs '+name)
    sp=b.js(HERE/'spc-2126-proof.json');q=b.js(HERE/'settings-2120-compile.json');fproof=b.js(HERE/'settings-2125-final.json');dexproof=b.js(HERE/'settings-2125-dex-receipt.json');artproof=b.js(HERE/'settings-2127-art-proof.json')
    b.need(sp['checkout']==PARENT and str(sp['pipeline'])=='2126' and sp['native_full_link_verified'] is True and sp['original_apk_unchanged'] is True and not sp['apk_produced'] and not sp['signing_attempted'] and sp['integrated_roster_sha256']==SPC_PINS['spc-integrated-hashes.json'],'SPC actual prior receipt not verified')
    b.need(q['pipeline']=='2120' and q['java_resource_compile_verified'] and not q['apk_produced'] and not q['signing_attempted'] and fproof['pipeline']=='2125' and fproof['dex_export_verified'] and fproof['reproduced_ui_compiled_outputs'] and fproof['ui_compile_receipt_sha256']==COMBINED_PINS['settings-2120-compile.json'] and fproof['ui_dex_export_receipt_sha256']==COMBINED_PINS['settings-2125-dex-receipt.json'] and dexproof['dex_sha256']==fproof['dex_sha256'] and artproof['pipeline']=='2127' and artproof['profgen_roundtrip_verified'] and artproof['candidate_final_proof_sha256']==COMBINED_PINS['settings-2125-final.json'] and artproof['candidate_export_receipt_sha256']==COMBINED_PINS['settings-2125-dex-receipt.json'],'wrong authenticated settings compile/DEX/ART lineage; no prior profile reused')
    return head,a,d,r,number

SPC_PINS={'spc-lens-native-ui.patch': '3c3b27152382cfb2aacbcadadf9d866350e629bd2a5682aaaf479e96ffa5c5e5', 'spc-expanded-renderer.patch': '6d60c6abcd650f5a71c07e060c8a380b4267350157c85b67e3b02dfb07a3a625', 'spc-integrated-hashes.json': '0166a7a487d75e57d1eafe51cb2d8ecafdb5bb0f50c811b2a53fdc4b3cebdb6b', 'spc-integrated-replay-receipt.json': 'd7faed036d52756e605efd629fe64ef4e51b089119944725e8611d0d7cec287d', 'page-cleanup-video-wrapper-native-proof.json': '7c2105e0f856f088cdb842b274cfab628fdb23cdc4b5fd0a69801c665b23784c'}
COMBINED_PINS={'settings-on-spc.patch': '5d7b4dccfb0d286781a95a012fc40654b455a0553a0fd428e1d43f3f4b50608e', 'spc-settings-combined-hashes.json': '3ea6843f0970ae234da91fec6e3cd78daa93b3bd38c61bb741498ad0c51c49f1', 'spc-2126-proof.json': '1cbc053683d07fdac8323362d642dcba281ecbd37b9c3e28b7349b26c729c450', 'settings-2120-compile.json': '28507de68afa247f2b23537c6e7fe16914a984866c4f68567e78e76fd75a3594', 'settings-2125-final.json': '8b84a02e375f8742e15853529cb5696bae3d9658fe126dad2cacb4687b7fb2a1', 'settings-2125-dex-receipt.json': '8aaa8e7c359723b2384076c30d870d0d9a2cf9ffd3fc01605afd4d9dfca25427', 'settings-2127-art-proof.json': '25a5f0307fd1f13bc5ad0577f5017483be155ca3182ab6b39f84f60be3f46317'}
REMOTE_PIN='935073af8fba037d454cc5579a2a4d00f5c612478972299259d724277ca8f7c8'
SOURCE_COMPAT_PIN='6e638131fdccf5317e031d15cf007399a66338a1c396df97640e4c83d4cbdd30'
EXPORTER_PIN='fcda12d06295db5a25d73df7a715a214ccbd0e443860f9575d1b20c7b1b6fb2c'
PROFGEN_PIN='a7816817e7099c516dfe6830f8fb16112c08664d3fa7970151c40cae4d46592f'
RESOLVER_PIN='567828ce7ec713c0c3bb37574e67e33657a54840266835094284511dde751d06'
BACKEND_SOURCE_SHA='51f1fb45513ae50f988109b255256efe61bfe2cd8810a202a6ad0a5709a19238'
WORKER_IMAGE='docker://gcr.io/chops-public-images-prod/rbe/siso-chromium/linux@sha256:2ab815965d0886100cec5495c53757698d7c73fa21b344b42ff182234391e47a'
TARGET='libchrome.so'
UNSTRIPPED='lib.unstripped/libchrome.so'
MAX_JOURNAL_BYTES=512*1024**2
MAX_COMPRESSED_JOURNAL_BYTES=128*1024**2
OBJ=re.compile(r"obj/[A-Za-z0-9_./+-]+\.o\Z")

def apk_inventory(out):
    """Seal existing APK/idsig outputs; no creation/signing/publication."""
    folder=b.safe(out,"apks")
    b.need(folder.is_dir(),"missing existing APK output directory")
    paths=sorted(p.relative_to(out).as_posix() for p in folder.rglob("*")
                 if p.suffix in (".apk",".idsig"))
    b.need("apks/ChromePublic.apk" in paths and len(paths)<=32,"wrong bounded original APK roster")
    return {k:{"bytes":b.safe(out,k).stat().st_size,"sha256":b.sha(b.safe(out,k))} for k in paths}

def native_reachable(src,out,archive=None):
    """Read-only exact default native object labels from the real root."""
    with tempfile.TemporaryFile() as f:
        subprocess.run([str(rr.WORK/"depot_tools/ninja"),"-C",str(out),"-t","inputs",TARGET],
                       cwd=src,stdout=f,check=True, timeout=180)
        b.need(f.tell()<=512*1024**2,"native production input list exceeds bound")
        f.seek(0);digest=hashlib.sha256();objects=set()
        for raw in f:
            digest.update(raw);value=raw.decode("utf-8",errors="strict").rstrip("\r\n")
            if OBJ.fullmatch(value):
                objects.add(resolver.target_name(value))
        if archive is not None:
            # Raw production root input list is needed to independently
            # demonstrate the exact default reachable roster, not merely a count.
            f.seek(0)
            with archive.open("xb") as dest:
                with gzip.GzipFile(filename="",mode="wb",fileobj=dest,mtime=0,compresslevel=1) as compressed:
                    shutil.copyfileobj(f,compressed,length=1024*1024)
            b.need(0<archive.stat().st_size<=MAX_COMPRESSED_JOURNAL_BYTES,
                   "production graph input archive exceeds artifact bound")
    b.need(objects and len(objects)<=100000,"unexpected bounded production object roster")
    return objects,digest.hexdigest()

def metric_materialization(metrics,reachable):
    """Count actual strict remote/cache action outputs, not no-exec or progress."""
    objects=set();fresh=set();cached=set();links=[]
    for index,path in enumerate(metrics,1):
        b.need(path.is_file() and 0<path.stat().st_size<=512*1024**2,
               "missing or oversized strict metrics")
        with path.open() as f:
            for line in f:
                if not line.strip():continue
                row=json.loads(line)
                if not isinstance(row,dict) or not row.get("step_id"):continue
                if any(row.get(k) is True for k in ("err","scandeps_err","deps_log_err")):
                    raise ValueError("strict metric reports failed action")
                action=row.get("action")
                if action not in ("cc","cxx","solink","link"):continue
                remote=row.get("is_remote") is True;hit=row.get("cached") is True
                b.need(remote or hit,"local noncached C/C++ or link action forbidden")
                if row.get("no_exec") is True:continue
                # Pin to a recorded action digest, not merely a plausible
                # output label. Existing exact strict metrics use hash/size.
                if not isinstance(row.get("digest"),str) or not re.fullmatch(
                        r"[0-9a-f]{64}/[0-9]+",row["digest"]):
                    continue
                outputs=row.get("outputs")
                if not isinstance(outputs,list) or not all(isinstance(x,str) for x in outputs):
                    continue  # no exact output labels => no coverage witness
                if action in ("solink","link") and (TARGET in outputs or UNSTRIPPED in outputs):
                    links.append({"slice":index,"step_id":row["step_id"],"action":action,
                                  "cached":hit,"remote":remote,"action_digest":row["digest"]})
                if action not in ("cc","cxx"):continue
                for t in outputs:
                    if t in reachable:
                        objects.add(t)
                        (cached if hit else fresh).add(t)
    return {"materialized_objects":sorted(objects),"fresh_remote_objects":sorted(fresh),
            "cache_action_objects":sorted(cached),"native_link_output_actions":links}

def parse_dependency_rows(lines,src,out,reachable,headers):
    """Conservative coverage of EVERY default reachable object.

    Duplicate, malformed, stale or missing rows cannot establish exhaustive
    header closure. Only exact normalized paths of admitted headers are stored.
    """
    wanted={str((src/k).resolve()):k for k in headers}
    records={};duplicates=set();malformed=set();current=None
    def end():
        nonlocal current
        if current is None:return
        t,status,declared,actual,hits=current
        if t in reachable:
            if t in records:duplicates.add(t)
            else:records[t]=(status,hits)
            if declared!=actual:malformed.add(t)
        current=None
    digest=hashlib.sha256();count=0
    for raw in lines:
        digest.update(raw);count+=len(raw)
        b.need(count<=MAX_JOURNAL_BYTES,"dependency journal byte bound exceeded")
        line=raw.decode("utf-8",errors="replace").rstrip("\r\n")
        if not line.startswith((" ","\t")):
            if not line.strip():continue
            end()
            m=re.fullmatch(r"(.+): #deps (\d+), deps mtime .+ \((VALID|STALE)\)",line)
            if m:
                current=[m.group(1),m.group(3),int(m.group(2)),0,set()]
            continue
        if current is not None and line.strip():
            current[3]+=1
            if current[0] in reachable:
                key=wanted.get(os.path.normpath(os.path.join(str(out),line.strip())))
                if key is not None:current[4].add(key)
    end()
    invalid=duplicates|malformed
    valid={t for t,(status,_) in records.items() if status=="VALID" and t not in invalid}
    stale={t for t,(status,_) in records.items() if status=="STALE"}
    hits={k:sorted(t for t in valid if k in records[t][1]) for k in sorted(headers)}
    return {"journal_readable":bool(records),"raw_journal_captured":False,
            "journal_sha256":digest.hexdigest(),
            "journal_bytes":count,"reachable_valid_targets":sorted(valid),
            "reachable_stale_targets":sorted(stale),"duplicate_targets":sorted(duplicates),
            "malformed_targets":sorted(malformed),"missing_valid_targets":sorted(reachable-valid),
            "changed_header_dependents":hits,
            "fallback_reason":None if records else "no parsed reachable dependency rows"}

def journal_capability_probe(src,out,one_target):
    """Bounded, read-only wrapper capability signal before expensive link."""
    with tempfile.TemporaryFile() as f:
        try:
            ret=subprocess.run([str(rr.WORK/"depot_tools/ninja"),"-C",str(out),"-t","deps",one_target],
                               cwd=src,stdout=f,stderr=subprocess.STDOUT,timeout=60)
        except subprocess.TimeoutExpired:
            return {"target":one_target,"query_timed_out":True,"wrapper_access_observed":False}
        size=f.tell()
        if size>4*1024**2:
            return {"target":one_target,"query_bytes":size,"wrapper_access_observed":False,
                    "reason":"single-record query exceeded bound"}
        f.seek(0);raw=f.read()
        return {"target":one_target,"query_exit":ret.returncode,"query_bytes":size,
                "query_sha256":b.digest(raw),"wrapper_access_observed":ret.returncode==0}
        
def dependency_closure(src,out,reachable,headers):
    """Use ONLY the pinned wrapper; no Siso state bypass."""
    fallback={"journal_readable":False,"raw_journal_captured":False,"reachable_valid_targets":[],"reachable_stale_targets":[],
              "duplicate_targets":[],"malformed_targets":[],"missing_valid_targets":sorted(reachable),
              "changed_header_dependents":{k:[] for k in sorted(headers)}}
    with tempfile.TemporaryFile() as f:
        try:
            ret=subprocess.run([str(rr.WORK/"depot_tools/ninja"),"-C",str(out),"-t","deps"],
                               cwd=src,stdout=f,stderr=subprocess.STDOUT,timeout=180)
        except subprocess.TimeoutExpired:
            return {**fallback,"fallback_reason":"pinned dependency journal query timed out"}
        if ret.returncode!=0:
            return {**fallback,"fallback_reason":"pinned wrapper did not permit/read journal",
                    "journal_tool_exit":ret.returncode}
        if f.tell()>MAX_JOURNAL_BYTES:
            return {**fallback,"fallback_reason":"dependency journal exceeded byte bound"}
        f.seek(0)
        journal=parse_dependency_rows(f,src,out,reachable,headers)
        # Only a potentially exhaustive journal warrants preserving the
        # actual raw bounded dependency output for independent re-parsing.
        # A compact summary alone cannot authorize header/ABI closure.
        valid=set(journal["reachable_valid_targets"])
        if (journal["journal_readable"] and valid==reachable and
                not journal["reachable_stale_targets"] and
                not journal["duplicate_targets"] and not journal["malformed_targets"]):
            raw_path=REPORT/"postlink-dependency-journal-raw.txt.gz"
            b.need(not raw_path.exists() and not raw_path.is_symlink(),"unexpected raw journal output")
            f.seek(0)
            with raw_path.open("xb") as dest:
                with gzip.GzipFile(filename="",mode="wb",fileobj=dest,mtime=0,compresslevel=1) as compressed:
                    shutil.copyfileobj(f,compressed,length=1024*1024)
            if raw_path.stat().st_size>MAX_COMPRESSED_JOURNAL_BYTES:
                raw_path.unlink()
                journal["fallback_reason"]="raw independent journal archive exceeded artifact bound"
            else:
                journal.update({"raw_journal_captured":True,
                                "raw_journal_gzip_sha256":b.sha(raw_path),
                                "raw_journal_gzip_bytes":raw_path.stat().st_size,
                                "source_root":str(src.resolve()),"output_root":str(out.resolve())})
        return journal

def closure_decision(journal,material,reachable,headers,mandatory_materialization,zero_steps,exact_objects,required_headers):
    """No fallback success: all default objects' valid rows and affected actions."""
    valid=set(journal["reachable_valid_targets"])
    reported_header_sets=journal["changed_header_dependents"]
    b.need(set(reported_header_sets)==set(headers),"wrong changed header evidence roster")
    affected=set().union(*(set(v) for v in reported_header_sets.values()))
    b.need(affected<=valid<=reachable,"unexpected header dependent outside valid production graph")
    seen=set(material["materialized_objects"])
    b.need(seen<=reachable,"unexpected compiled object outside native production graph")
    required_actions=affected|mandatory_materialization
    b.need(required_actions<=reachable,"closure required action outside native graph")
    missing=required_actions-seen
    b.need(required_headers<=set(headers),"required header not in exact roster")
    headers_present=all(reported_header_sets[k] for k in required_headers)
    exhaustive=(journal["journal_readable"] is True and journal["raw_journal_captured"] is True and
                not journal["fallback_reason"] and
                valid==reachable and not journal["reachable_stale_targets"] and
                not journal["duplicate_targets"] and not journal["malformed_targets"] and
                not journal["missing_valid_targets"] and headers_present and not missing)
    abi=exhaustive and zero_steps and exact_objects and bool(material["native_link_output_actions"])
    reasons=[]
    if not journal["journal_readable"]:reasons.append("pinned journal unavailable")
    if not journal["raw_journal_captured"]:reasons.append("complete raw journal not captured for independent verification")
    if valid!=reachable:reasons.append("not every production default object has one valid dependency row")
    if not headers_present:reasons.append("one or more changed headers lack observed consumers")
    if journal["reachable_stale_targets"] or journal["duplicate_targets"] or journal["malformed_targets"]:
        reasons.append("stale/duplicate/malformed dependency rows")
    if missing:reasons.append("affected/mandatory objects lack successful exact remote/cache output action")
    if not zero_steps:reasons.append("offline post-link zero-action reuse not proved")
    if not exact_objects:reasons.append("one or more independent #2107 objects differ after full native link")
    return {"independent_full_header_closure_proven":exhaustive,
            "abi_safe_link_verified":abi,
            "signed_followup_admissible":abi,
            "required_affected_or_mandatory_targets":sorted(required_actions),
            "missing_materialization_targets":sorted(missing),
            "reachable_default_count":len(reachable),
            "valid_default_count":len(valid),
            "affected_header_count":len(affected),
            "all_changed_headers_seen":headers_present,
            "hold_reasons":reasons}

def zero_action_reuse(src,out,native_hash,object_hashes,apk_before,args_before,sealed_out):
    """Pinned offline dry-run, no compilation. Failure is a held gate."""
    binary=b.safe(src,"third_party/siso/cipd/siso")
    env={k:v for k,v in os.environ.items() if not any(x in k.upper() for x in
         ("TOKEN","PASSWORD","SECRET","API_KEY","CREDENTIAL","AUTH","KEYSTORE","SIGNING","SSH_"))}
    env["DEPOT_TOOLS_UPDATE"]="0"
    try:
        with tempfile.TemporaryDirectory(prefix="sdm-shadow-native-offline-reuse-") as logs:
            result=subprocess.run([str(binary),"ninja","-C",str(out),"-offline","-n",
                                  "-config","googlechrome,remote-link","-log_dir",os.path.relpath(logs,out),TARGET],
                                  cwd=src,env=env,text=True,capture_output=True,timeout=180)
        raw=result.stdout+"\n"+result.stderr
        b.need(len(raw.encode())<=4*1024**2,"offline dry-run evidence exceeds byte bound")
        log=REPORT/"offline-native-dryrun.log"
        b.need(not log.exists() and not log.is_symlink(),"unexpected offline dry-run log")
        log.write_text(raw)
        b.need(result.returncode==0,"bounded offline Siso dry-run exited nonzero")
        evidence=b.zero_steps_proof(raw);evidence["target"]=TARGET
        evidence.update({"zero_action_reuse_verified":True,"output_sha256":b.digest(raw.encode())})
    except (subprocess.TimeoutExpired,ValueError) as exc:
        evidence={"target":TARGET,"offline":True,"dry_run":True,
                  "zero_action_reuse_verified":False,"reason":str(exc)}
    b.need(b.sha(b.safe(out,TARGET))==native_hash and b.sha(b.safe(out,"args.gn"))==args_before and
           apk_inventory(sealed_out)==apk_before and fresh_apk_empty(out) and all(b.sha(b.safe(out,t))==v for t,v in object_hashes.items()),
           "offline dry-run changed sealed native/APK/object/args outputs")
    evidence["sealed_outputs_unchanged"]=True
    return evidence

def elf64_arm64_shared(path):
    with path.open("rb") as f:raw=f.read(64)
    b.need(len(raw)==64 and raw[:6]==b"\x7fELF\x02\x01" and
           struct.unpack_from("<HH",raw,16)==(3,183),"linked output not ARM64 ELF64 shared object")
    return {"elf64_le":True,"type":"ET_DYN","machine":183}


def replay_retained(src,proof,out,d):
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
    return trace_files

def exact_patch(src,path):
    for check in (['--check'],[]):
        subprocess.run(['git','apply',*check,'--whitespace=nowarn',str(path)],cwd=src,check=True,timeout=60)

def replay_spc(src,proof,retained):
    rows=b.js(HERE/'spc-integrated-hashes.json');original=b.js(proof/'actual-source-postimages.json')
    orig={x[0]:x[1:] for x in original};b.need(len(orig)==len(original) and len(rows)==22,'wrong exact source rosters')
    b.need(b.sha(proof/'actual-source-postimages.json')=='0a177a7d9c28ea8d865c7109ec77ff185c0aaf9b0c69ec2f0c316d73ba59bf12','original authenticated inventory differs')
    b.need(set(retained)&set(rows)=={EXT_SOURCE},'SPC overlaps retained SAT unexpectedly')
    for name,v in rows.items():
        p=b.safe(src,name)
        if v['pre_sha256'] is None:
            b.need(name not in orig and not p.exists() and not p.is_symlink(),'new resource exists')
        else:
            expect=orig[name] if name!=EXT_SOURCE else [EXT_POST,orig[name][1]]
            b.need(expect==[v['pre_sha256'],v['mode']] and b.sha(p)==v['pre_sha256'] and stat.S_IMODE(p.stat().st_mode)==v['mode'],'exact restored input differs '+name)
    for n in ('spc-lens-native-ui.patch','spc-expanded-renderer.patch'):
        exact_patch(src,HERE/n)
    for name,v in rows.items():
        p=b.safe(src,name)
        b.need(b.sha(p)==v['post_sha256'],'exact SPC postimage differs '+name)
        p.chmod(v['mode'])
    posts={k:v[1] for k,v in retained.items()};posts.update({k:v['post_sha256'] for k,v in rows.items()})
    expected=[[p,posts.get(p,old),m] for p,old,m in original]
    expected.extend([p,v['post_sha256'],v['mode']] for p,v in rows.items() if v['pre_sha256'] is None)
    b.need(len(expected)==len(original)+1 and len(posts)==25,'wrong exact retained+SPC inventory delta')
    def verify():
        for p,digest,mode in expected:
            fpath=b.safe(src,p)
            b.need((fpath.is_file() and b.sha(fpath)==digest and stat.S_IMODE(fpath.stat().st_mode)==mode) if digest is not None else not fpath.exists(),'unexpected product source drift '+p)
    verify()
    return expected,rows,verify

def labels(obj):
    if isinstance(obj,str):return {obj.split('(',1)[0]} if obj.startswith('//') and ':' in obj else set()
    if isinstance(obj,list):return set().union(*(labels(x) for x in obj))
    if isinstance(obj,dict):return labels(list(obj.keys()))|labels(list(obj.values()))
    return set()

def gn_desc(src,out,env,label,art,*extra):
    cmd=[str(rr.WORK/'depot_tools/gn'),'desc',str(out),label,*extra,'--format=json']
    raw=subprocess.check_output(cmd,cwd=src,env=env,timeout=180)
    b.need(len(raw)<=64*1024**2,'GN descriptor exceeds bound '+label)
    name=label.split(':')[-1]+('-deps' if extra else '')+'.json'
    (art/name).write_bytes(raw)
    return json.loads(raw)

def single(table,label):
    b.need(len(table)==1,'ambiguous actual action '+label)
    k,v=next(iter(table.items()));b.need(k.split('(',1)[0]==label,'wrong GN label '+label)
    return v

def logical_file(src,out,n):
    prefix='//out/'+out.name+'/'
    b.need(isinstance(n,str) and n.startswith(prefix),'generated output outside exact out '+str(n))
    return b.safe(out,n[len(prefix):])

def action_graph(src,out,env,art):
    art.mkdir()
    NATIVE='//chrome/android:libchrome'
    APK='//chrome/android:chrome_public_apk'
    DEX='//chrome/android:chrome_public_apk__final_dex'
    JAVA='//chrome/android:chrome_java__compile_java'
    RES='//chrome/android:chrome_app_java_resources__prepare'
    JNI='//chrome/android:chrome_jni_headers__action'
    REG='//chrome/android:libchrome__jni_registration'
    REGS='//chrome/android:libchrome__jni_registration_source_set'
    prefix='//third_party/blink/public/mojom:'
    mojolabels=[prefix+n for n in ('mojom_core__parser_action','mojom_core__generator','mojom_core_blink__generator','mojom_core_shared__generator')]
    ds={k:gn_desc(src,out,env,k,art) for k in [NATIVE,JAVA,RES,JNI,REG,REGS,*mojolabels]}
    deps={k:gn_desc(src,out,env,k,art,'deps','--all') for k in (APK,NATIVE,DEX)}
    apklabels=labels(deps[APK]);nativelabels=labels(deps[NATIVE]);dexlabels=labels(deps[DEX])
    b.need({NATIVE,JAVA,RES,JNI,REG,REGS,*mojolabels,DEX}<=apklabels,'required generated/direct action not APK reachable')
    b.need({JNI,REG,REGS,*mojolabels}<=nativelabels and {JAVA,RES,JNI}<=dexlabels,'required JNI/Java/resource/Mojo paths not reachable from actual unsigned build targets')
    for k in (NATIVE,DEX):
        dep=deps[k];raw=json.dumps(dep)
        b.need(not any(t in raw for t in ('chrome_public_apk__create','ChromePublic.apk.idsig','__sandium_art_profile')),'unsigned target depends on APK/sign/profile')
    jr=single(ds[JAVA],JAVA);rs=single(ds[RES],RES)
    b.need(jr['type']=='action' and jr['script']=='//build/android/gyp/compile_java.py' and rs['type']=='action' and rs['script']=='//build/android/gyp/prepare_resources.py','wrong direct Java/resource scripts')
    rows=b.js(HERE/'spc-settings-combined-hashes.json')
    jnames={n for n in rows if n.endswith('.java')};rnames={n for n in rows if n.endswith('.xml')}
    b.need(len(jnames)==9 and len(rnames)==8,'wrong Java/resource source counts')
    b.need(all(jr['inputs'].count('//'+n)==1 for n in jnames) and all(rs['sources'].count('//'+n)==1 for n in rnames),'actual Java/resource actions omit reviewed input')
    manifests={'chrome_java.sources':jnames,'chrome_app_java_resources.res.sources':rnames}
    mproof={}
    for name,required in manifests.items():
        p=b.safe(out,'gen/chrome/android/'+name);paths={(out/x).resolve() for x in p.read_text().splitlines()}
        b.need({(src/n).resolve() for n in required}<=paths,'actual action manifest missing reviewed sources')
        mproof[name]=b.sha(p);shutil.copyfile(p,art/name)
    jni=single(ds[JNI],JNI)
    jsrc='//chrome/android/java/src/org/chromium/chrome/browser/settings/RawsProtectionCopy.java'
    b.need(jni['type']=='action' and jsrc in jni.get('sources',[])+jni.get('inputs',[]),'exact JNI action missing Java source')
    mj=single(ds[mojolabels[0]],mojolabels[0])
    mojo='//third_party/blink/public/mojom/navigation/navigation_params.mojom'
    b.need(mojo in mj.get('sources',[])+mj.get('inputs',[]),'Mojom parser does not consume reviewed source')
    generated=set()
    for name in mojolabels[1:]:
        row=single(ds[name],name)
        b.need(row['type']=='action','wrong generator action '+name)
        found={n for n in row.get('outputs',[]) if '/navigation/navigation_params.mojom' in n}
        b.need(found,'Mojo generator missing actual navigation outputs '+name)
        generated|=found
    genjni={n for n in jni.get('outputs',[]) if n.endswith('RawsProtectionCopy_jni.h')}
    b.need(len(genjni)==1,'missing exact generated JNI header')
    generated|=genjni
    reg=single(ds[REG],REG);regs=single(ds[REGS],REGS)
    reg_outputs={n for n in reg.get('outputs',[]) if n.endswith(('.cc','.h','.srcjar'))}
    reg_sources={n for n in regs.get('sources',[]) if n.startswith('//out/') and n.endswith(('.cc','.h'))}
    b.need(reg.get('type')=='action' and reg_outputs and reg_sources,'actual native JNI registration source/action missing')
    generated|=reg_outputs|reg_sources
    # A JNI generator may list hundreds of additional headers. Only exact
    # generated RawsProtectionCopy header and registration outputs are captured.
    jni_srcjars={n for n in jni.get('outputs',[]) if n.endswith('.srcjar')}
    b.need(jni_srcjars,'actual JNI action missing generated Java srcjar')
    generated|=jni_srcjars
    java_out=[n for n in jr['outputs'] if n.endswith('.javac.jar')]
    res_out=[n for n in rs['outputs'] if n.endswith('.resources.zip')]
    rtxt=[n for n in rs['outputs'] if n.endswith('_R.txt')]
    b.need(len(java_out)==len(res_out)==len(rtxt)==1,'wrong exact action output cardinality')
    native_out=single(ds[NATIVE],NATIVE).get('outputs',[])
    b.need(any(n.endswith('/libchrome.so') for n in native_out),'actual GN libchrome output missing')
    for name in generated|set(java_out+res_out+rtxt):logical_file(src,out,name)
    return {'descriptor_sha256':{k:b.digest(json.dumps(v,sort_keys=True,separators=(',',':')).encode()) for k,v in ds.items()},
      'dependency_sha256':{k:b.digest(json.dumps(v,sort_keys=True,separators=(',',':')).encode()) for k,v in deps.items()},
      'manifest_sha256':mproof,'generated':sorted(generated),'jni_header':next(iter(genjni)),
      'jni_srcjars':sorted(jni_srcjars),'java_jar':java_out[0],'resources_zip':res_out[0],'rtxt':rtxt[0],
      'native_output':native_out,'registration_sources':sorted(reg_sources),'java_sources':sorted(jnames),'resource_sources':sorted(rnames)}

def generated_roster(src,out,graph,allow_absent=False):
    result={}
    for name in graph['generated']:
        p=logical_file(src,out,name)
        if p.is_file():result[name]={'sha256':b.sha(p),'bytes':p.stat().st_size}
        else:
            b.need(allow_absent,'missing generated output '+name);result[name]=None
    return result

def direct_owners(src,out,required,root):
    edges=resolver.graph_edges(src,out,required)
    with tempfile.TemporaryFile() as fobj:
        subprocess.run([str(rr.WORK/'depot_tools/ninja'),'-C',str(out),'-t','inputs',root],cwd=src,stdout=fobj,check=True,timeout=180)
        b.need(fobj.tell()<=512*1024**2,'reachable input list bound exceeded');fobj.seek(0)
        return resolver.reachable_owners(fobj,edges,required)

def ensure_no_apk_inputs(src,out,targets):
    for target in targets:
        with tempfile.TemporaryFile() as fobj:
            subprocess.run([str(rr.WORK/'depot_tools/ninja'),'-C',str(out),'-t','inputs',target],cwd=src,stdout=fobj,check=True,timeout=180)
            b.need(fobj.tell()<=512*1024**2,'target input list exceeds bound');fobj.seek(0)
            for raw in fobj:
                value=raw.rstrip(b'\r\n')
                b.need(not value.endswith((b'.apk',b'.idsig')),'unsigned target includes APK/sign input '+str(value[:150]))

def java_resource_proof(src,out,graph):
    import xml.etree.ElementTree as ET
    java=logical_file(src,out,graph['java_jar']);res=logical_file(src,out,graph['resources_zip']);rtxt=logical_file(src,out,graph['rtxt'])
    expected_classes={n.split('/java/src/',1)[1][:-5]+'.class' for n in graph['java_sources']}
    with zipfile.ZipFile(java) as z:
        names=z.namelist();b.need(len(names)==len(set(names)) and expected_classes<=set(names),'actual Java JAR lacks reviewed classes')
        target=[n for n in expected_classes if n.endswith('RawsProtectionCopy.class')]
        b.need(len(target)==1,'wrong exact bridge class')
        raw=z.read(target[0]);b.need(all(x in raw for x in (b'pageCleanupState',b'setPageCleanupEnabled')),'actual javac class missing Page Cleanup methods')
    expected=set()
    for n in graph['resource_sources']:
        p=Path(n);kind=p.parent.name.split('-',1)[0]
        if kind=='values':
            expected|={('string',el.attrib['name']) for el in ET.parse(src/n).getroot() if el.tag=='string'}
        else:expected.add((kind,p.stem))
    symbols={(r.split()[1],r.split()[2]) for r in rtxt.read_text().splitlines() if len(r.split())>=3 and r.split()[0] in ('int','int[]')}
    b.need(expected<=symbols and ('drawable','raws_lens_cleanup') in symbols and ('id','raws_page_cleanup') in symbols,'actual resource symbols missing reviewed SPC resources')
    with zipfile.ZipFile(res) as z:
        names=z.namelist();b.need(len(names)==len(set(names)) and any(n.endswith('drawable_raws_lens_cleanup.xml.flat') for n in names) and any(n.endswith('layout_raws_global_shield_sheet.xml.flat') for n in names),'actual resource ZIP lacks SPC flat outputs')
    header=logical_file(src,out,graph['jni_header']).read_bytes()
    b.need(all(x in header for x in (b'PageCleanupState',b'SetPageCleanupEnabled')),'actual generated C++ bridge missing reviewed methods')
    # JNI Zero may represent methods through a generated multiplexing class or
    # per-class source. Read actual generated srcjar contents, not inferred names.
    found=set()
    for n in graph['jni_srcjars']:
      with zipfile.ZipFile(logical_file(src,out,n)) as z:
        for f in z.namelist():
          if f.endswith('.java'):
            raw=z.read(f)
            for marker in (b'pageCleanupState',b'setPageCleanupEnabled'):
              if marker in raw:found.add(marker)
    b.need(found=={b'pageCleanupState',b'setPageCleanupEnabled'},'generated Java JNI bridge missing reviewed methods')
    return {'compiled_class_names':sorted(expected_classes),'resource_symbols':sorted([list(x) for x in expected]),'java_jar_sha256':b.sha(java),'resource_zip_sha256':b.sha(res),'resource_info_sha256':b.sha(res.with_name(res.name+'.info')),'r_text_sha256':b.sha(rtxt)}

def export_final_dex(src,out,graph,exporter,env,head,source_sha,original_apk):
    jars=[exporter.safe(out,n) for n in graph['jar_paths']]
    mapping=exporter.safe(out,graph['mapping_path'])
    b.need(mapping.is_file() and mapping.stat().st_size<=256*1024**2,'missing bounded R8 mapping')
    m=mapping.read_bytes();b.need(re.search(rb'(?m)^\S+ -> \S+:$',m),'invalid R8 mapping')
    b.need(b'org.chromium.chrome.browser.settings.RawsProtectionCopy' in m and b'pageCleanupState' in m and b'setPageCleanupEnabled' in m,'R8 mapping missing reviewed bridge/class methods')
    dest=REPORT/'dex-code.zip';records={}
    with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_STORED) as z:
        for n,raw,proof in exporter.merge_dex(jars):
            i=zipfile.ZipInfo(n,date_time=(1980,1,1,0,0,0));i.compress_type=zipfile.ZIP_STORED;i.external_attr=0o100644<<16
            z.writestr(i,raw);records[n]=proof
    (REPORT/'r8-mapping.txt').write_bytes(m)
    cp=src/'third_party/android_sdk/public/cmdline-tools/latest/lib/profgen-classpath.jar'
    clean={k:v for k,v in env.items() if k not in ('BUILDBUDDY_API_KEY','SISO_CREDENTIAL_HELPER')}
    refs=json.loads(subprocess.check_output(['python3',str(HERE/'sandium_m159_art_profile.py'),'list-jars','--classpath',str(cp),'--source-root',str(src)],text=True,env=clean,timeout=60))
    b.need(refs and len(refs)==len(set(refs)) and all(x.startswith('//') for x in refs),'wrong Profgen dependencies')
    return {'schema':'sandium-m159-spc-unsigned-dex-v1','checkout':head,'chromium':exporter.CHROMIUM,'depot':exporter.DEPOT,'product_parent':exporter.PRODUCT,'target_kind':'unsigned_dex_only',
      'apk_produced':False,'signing_attempted':False,'original_apk_sha256':original_apk,'actual_source_postimages_sha256':source_sha,'args_sha256':b.sha(out/'args.gn'),
      'gn_action_graph_sha256':graph['action_graph_sha256'],'dex_dependency_graph_sha256':graph['dependency_graph_sha256'],'dex_graph_receipt_sha256':b.sha(REPORT/'dex-graph.json'),
      'jar_inputs':{n:b.sha(exporter.safe(out,n)) for n in graph['jar_paths']},'dex_records':records,'dex_sha256':{n:row['sha256'] for n,row in records.items()},
      'dex_archive_sha256':b.sha(dest),'r8_mapping_sha256':b.sha(REPORT/'r8-mapping.txt'),'profgen_jars_sha256':{n:b.sha(exporter.safe(src,n[2:])) for n in refs},'jdk_release_sha256':b.sha(src/'third_party/jdk/current/release'),
      'clang_revision':(src/'third_party/llvm-build/Release+Asserts/cr_build_revision').read_text().strip()}


def apply_settings(src,inventory,spc_rows,verify_spc):
    verify_spc()
    final=b.js(HERE/'spc-settings-combined-hashes.json')
    inv={v[0]:v[1:] for v in inventory}
    shared='chrome/android/chrome_java_resources.gni'
    changed={k for k,v in final.items() if k not in spc_rows or v!=spc_rows[k]}
    b.need(len(final)==35 and len(changed)==14 and set(spc_rows)&changed=={shared},'unexpected combined settings overlap')
    for n in changed:
        p=b.safe(src,n)
        want=spc_rows[n]['post_sha256'] if n in spc_rows else final[n]['pre_sha256']
        b.need((p.is_file() and b.sha(p)==want and stat.S_IMODE(p.stat().st_mode)==final[n]['mode']) if want else not p.exists(),'wrong settings-on-SPC source preimage '+n)
    exact_patch(src,HERE/'settings-on-spc.patch')
    for n in changed:
        p=b.safe(src,n);b.need(b.sha(p)==final[n]['post_sha256'],'wrong combined source '+n);p.chmod(final[n]['mode'])
        inv[n]=[final[n]['post_sha256'],final[n]['mode']]
    expected=[[n,*v] for n,v in inv.items()]
    def verify():
        for n,h,m in expected:
            p=b.safe(src,n);b.need((p.is_file() and b.sha(p)==h and stat.S_IMODE(p.stat().st_mode)==m) if h is not None else not p.exists(),'combined product source drift '+n)
    verify()
    return expected,final,verify


def fresh_apk_empty(out):
    folder=out/'apks'
    return not folder.exists() or not any(p.suffix in ('.apk','.idsig') for p in folder.rglob('*') if p.is_file())

def full_fresh_materialization(metrics,reachable,generated):
    required=set(reachable)|set(generated);seen={};duplicate=[]
    for index,path in enumerate(metrics,1):
        b.need(path.is_file() and 0<path.stat().st_size<=512*1024**2,'missing bounded fresh action metrics')
        with path.open() as fobj:
            for line in fobj:
                row=json.loads(line) if line.strip() else {}
                if not isinstance(row,dict) or not row.get('step_id'):continue
                b.need(not any(row.get(k) is True for k in ('err','scandeps_err','deps_log_err')),'fresh action reports failure')
                if row.get('no_exec') is True:continue
                outputs=row.get('outputs')
                if not isinstance(outputs,list) or not all(isinstance(x,str) for x in outputs):continue
                hits=set(outputs)&required
                if not hits:continue
                action=row.get('action');remote=row.get('is_remote') is True;cached=row.get('cached') is True
                digest=row.get('digest')
                if not isinstance(action,str) or not isinstance(digest,str) or not re.fullmatch(r'[0-9a-f]{64}/[0-9]+',digest):continue
                if action in ('cc','cxx','asm','solink','link'):
                    b.need(remote or cached,'native fresh action ran locally')
                # Utility/generator actions can be local under established strict
                # policy; their actual successful output action and digest are
                # still required. No file-existence-only evidence.
                witness={'slice':index,'step_id':row['step_id'],'action':action,'remote':remote,'cached':cached,'digest':digest}
                for name in hits:
                    if name in seen and seen[name]!=witness:duplicate.append(name)
                    else:seen[name]=witness
    return {'required_count':len(required),'witnessed_count':len(seen),'outputs':seen,'missing':sorted(required-set(seen)),'duplicate':sorted(set(duplicate))}

def fresh_closure(reachable,generated,witness,missing_files,zero,link,sealed):
    required=set(reachable)|set(generated)
    seen=set(witness['outputs']);b.need(seen<=required,'witness outside exact fresh output roster')
    complete=(seen==required and not witness['missing'] and not witness['duplicate'] and not missing_files)
    reasons=[]
    if not complete:reasons.append('missing/duplicate fresh reachable output materialization or missing artifact')
    if not zero:reasons.append('zero-action offline repeat not established')
    if not link:reasons.append('actual native link output action absent')
    if not sealed:reasons.append('sealed original artifacts changed')
    return {'abi_safe_link_verified':complete and zero and link and sealed,'proof_kind':'fresh_canonical_output_full_production_graph_materialization',
      'actual_reachable_count':len(reachable),'generated_output_count':len(generated),'witnessed_count':len(seen),
      'all_required_outputs_materialized':complete,'zero_action_reuse_verified':zero,'actual_link_action_verified':link,'original_sealed_unchanged':sealed,'hold_reasons':reasons}

def run(head,a,d,r,number):
    rr.restore(r);src,proof,_,base=rr.verified_folder(r);out=src/'out'/b.OUTPUT
    apk_before=apk_inventory(out);args=b.sha(out/'args.gn')
    b.need(apk_before['apks/ChromePublic.apk']['sha256']==rr.APK_SHA and args==base['args_sha256'],'wrong original APK or GN args')
    baseline_lib=b.sha(b.safe(out,TARGET));original_unstripped=b.sha(b.safe(out,UNSTRIPPED)) if b.safe(out,UNSTRIPPED).is_file() else None
    b.need(b.sha(b.safe(out,d['target']))==d['old_object_sha256'],'wrong original SAT native object')
    retained=replay_retained(src,proof,out,d);inventory,rows,verify=replay_spc(src,proof,retained)
    inventory,rows,verify=apply_settings(src,inventory,rows,verify)
    sealed_out=rr.WORK/'sealed-original-M159-output'
    b.need(not sealed_out.exists() and not sealed_out.is_symlink(),'unexpected sealed original directory')
    arg_bytes=(out/'args.gn').read_bytes();arg_mode=stat.S_IMODE((out/'args.gn').stat().st_mode)
    out.rename(sealed_out)
    out.mkdir()
    (out/'args.gn').write_bytes(arg_bytes);(out/'args.gn').chmod(arg_mode)
    b.need(list(out.iterdir())==[out/'args.gn'] and b.sha(out/'args.gn')==args,'fresh output not empty/args differ')
    def seal_ok():
        return apk_inventory(sealed_out)==apk_before and fresh_apk_empty(out) and b.sha(sealed_out/TARGET)==baseline_lib and b.sha(sealed_out/'args.gn')==args
    b.need(seal_ok(),'sealed original outputs differ')
    REPORT.mkdir(parents=True,exist_ok=False)
    b.write(REPORT/'fresh-output-proof.json',{'canonical_out':str(out),'sealed_original_out':str(sealed_out),'only_args_initial':True,'args_sha256':args,'sealed_apk':apk_before,'sealed_native_sha256':baseline_lib})
    b.write(REPORT/'actual-source-postimages.json',inventory)
    b.write(REPORT/'sealed-apk-before.json',apk_before)
    sys.path.insert(0,str(ROOT/'tools'))
    from ci_remote import configure,remote_command,run_logged,audit
    import ci_remote,source_compat,export_m159_dex as exporter
    for mod,pin in ((ci_remote,REMOTE_PIN),(source_compat,SOURCE_COMPAT_PIN),(exporter,EXPORTER_PIN),(resolver,RESOLVER_PIN)):
        b.need(b.sha(Path(mod.__file__))==pin,'wrong loaded adapter '+mod.__name__)
    env={k:v for k,v in os.environ.items() if k=='BUILDBUDDY_API_KEY' or not any(x in k.upper() for x in ('TOKEN','PASSWORD','SECRET','API_KEY','CREDENTIAL','AUTH','KEYSTORE','SIGNING','SSH_'))}
    env.update(PATH=str(rr.WORK/'depot_tools')+os.pathsep+env['PATH'],DEPOT_TOOLS_UPDATE='0')
    b.need(b.sha(b.safe(src,'build/config/siso/backend_config/google.star'))==BACKEND_SOURCE_SHA,'wrong pinned remote backend')
    env,remote=configure(src,rr.WORK/'depot_tools',env)
    b.need(remote=={'address':'remote.buildbuddy.io:443','instance':'default','worker_image':WORKER_IMAGE,'limits':'local=8,remote=80','strict_remote':True},'wrong strict remote contract')
    b.write(REPORT/'remote-configuration.json',remote);verify()
    gn=rr.WORK/'depot_tools/gn'
    run_logged([str(gn),'gen',str(out)],REPORT/'gn-gen.log',phase='spc-gn-regenerate',cwd=src,env=env,check=True)
    b.need(b.sha(out/'args.gn')==args,'GN modified exact arguments')
    order=b.safe(ROOT,'ci/upgrade159/stage_public_arm64_orderfile_m159.py')
    run_logged([sys.executable,str(order),str(src),'--verify-gn',str(gn),'--out',str(out)],REPORT/'orderfile-gn.log',phase='spc-orderfile-link',cwd=src,env=env,check=True)
    gen=action_graph(src,out,env,REPORT/'graph-before');b.write(REPORT/'direct-action-graph.json',gen)
    dex=exporter.resolve_graph(src,out,rr.WORK/'depot_tools');b.write(REPORT/'dex-graph.json',dex)
    b.need(dex['compile_target'].endswith('.r8dex.jar') and dex['compile_target'] in dex['jar_paths'],'wrong exact final R8 target')
    ensure_no_apk_inputs(src,out,[TARGET,dex['compile_target']])
    before_gen=generated_roster(src,out,gen,True);b.write(REPORT/'generated-before.json',before_gen)
    b.need(all(v is None for v in before_gen.values()),'fresh graph already holds generated Mojo/JNI outputs')
    direct_sources=sorted({p for p in rows if p.endswith('.cc')}|{p for p in retained if p.endswith('.cc')})
    b.need(len(direct_sources)==11,'wrong 9 SPC + 2 retained SAT native source count')
    generated_cc={n[2:] for n in gen['generated'] if n.endswith(('/navigation/navigation_params.mojom.cc','/navigation/navigation_params.mojom-blink.cc','/navigation/navigation_params.mojom-shared.cc'))}
    generated_cc|={n[2:] for n in gen['registration_sources'] if n.endswith('.cc')}
    b.need(len(generated_cc)>=3,'generated Mojo/registration source owners missing')
    owners=direct_owners(src,out,direct_sources+sorted(generated_cc),TARGET)
    feature_graph=resolver.resolve(src,out,rr.WORK/'depot_tools',b.safe(ROOT,a['final_verifier']['prior_gates_path']))
    prior_feature=b.js(proof/'native-owner-graph.json')
    b.need({(v['source'],v['target']) for v in feature_graph['owners']}=={(v['source'],v['target']) for v in prior_feature['owners']},'prior original native feature owner identities changed')
    v=runpy.run_path(str(b.safe(ROOT,a['final_verifier']['path'])))
    b.need(v['base64_graph_proof'](src,out)==b.js(proof/'base64-native-owner-graph.json'),'original exact Base64 graph differs')
    b.write(REPORT/'actual-native-owner-edges.json',owners)
    reach,input_sha=native_reachable(src,out,REPORT/'native-production-inputs-raw.txt.gz')
    mandatory={x['target'] for x in owners}
    requested=sorted(mandatory|set(feature_graph['targets']))
    b.need(mandatory<=reach and set(requested)<=reach and len(requested)<=64,'actual mandatory native owners not full link reachable')
    b.need(all(not b.safe(out,t).exists() for t in reach),'a reachable native object existed before fresh build')
    old_obj={t:b.sha(b.safe(sealed_out,t)) if b.safe(sealed_out,t).is_file() else None for t in mandatory}
    b.write(REPORT/'fresh-native-absent-before.json',{'root':TARGET,'reachable_count':len(reach),'all_absent':True,'reachable_sha256':b.digest(json.dumps(sorted(reach),separators=(',',':')).encode())})
    b.write(REPORT/'native-object-preimages.json',old_obj)
    b.write(REPORT/'native-production-reachable.json',{'root':TARGET,'input_sha256':input_sha,'objects':sorted(reach),'required_targets':requested})
    # One strict build invocation requests the actual full native root, final R8
    # output and mandatory owners; both independent graphs run in parallel.
    audit_rows=[];metrics=[];exits=[]
    for i in (1,2,3):
        mp=REPORT/('metrics-slice-'+str(i)+'.jsonl');lp=REPORT/('compile-slice-'+str(i)+'.log')
        targets=[dex['compile_target']]+requested
        result=run_logged(remote_command(out,str(mp),TARGET,2400,m159_extended=True)+targets,lp,phase='spc-unsigned-native-r8-slice-'+str(i),cwd=src,env=env)
        if result.returncode==124:
            summaries=re.findall(r'Build Failure: \d+ done, (\d+) failed, (\d+) remaining',lp.read_text())
            b.need(i<3 and summaries and summaries[-1][0]=='0' and int(summaries[-1][1])>0,'not a clean bounded strict continuation')
        else:result.check_returncode()
        audit_rows.append(audit(mp,require_fresh=False));metrics.append(mp);exits.append(result.returncode)
        verify();b.need(seal_ok() and b.sha(out/'args.gn')==args,'unsigned action changed original APK or args')
        if result.returncode==0:break
    b.need(exits[-1]==0,'bounded strict unsigned link/R8 incomplete')
    b.write(REPORT/'remote-audits.json',audit_rows)
    lib=b.safe(out,TARGET);unstripped=b.safe(out,UNSTRIPPED)
    native_sha=b.sha(lib);unstripped_sha=b.sha(unstripped)
    b.need(native_sha!=baseline_lib and unstripped_sha!=original_unstripped,'full native link did not change')
    elf=elf64_arm64_shared(lib);elf64_arm64_shared(unstripped)
    material=metric_materialization(metrics,reach);b.write(REPORT/'native-materialization.json',material)
    b.need(material['native_link_output_actions'],'no actual full native link output action witnessed')
    new_obj={t:b.sha(b.safe(out,t)) for t in mandatory}
    b.write(REPORT/'native-object-postimages.json',new_obj)
    direct_targets={x['target'] for x in owners if x['source'] in direct_sources}
    b.need(mandatory<=set(material['materialized_objects']),'mandatory exact direct/generated owners failed to materialize')
    # A generated implementation can compile to identical bytes when only its
    # generated header changed; exact new input/action digest materialization,
    # not binary inequality alone, is required for those generated owners.
    # Retained SAT source bytes and linked markers are exact. ABI header changes
    # can alter their object bytes; don't require prior object equality blindly.
    prior=b.js(b.safe(ROOT,a['final_verifier']['prior_gates_path']))
    positive=prior['linked_native_required']+['AttemptManager::TcpUnblockedSlowQuic','fanboy-cookiemonster']+TRACE_REQUIRED+HYBRID_REQUIRED+ENTRY_REQUIRED+GENERAL_REQUIRED+EXT_REQUIRED+['sandium.site_page_cleanup_disabled','data-sandium-page-cleanup-v1']
    with lib.open('rb') as stream:v['stream_gate'](stream,positive,prior['linked_native_forbidden']+TRACE_FORBIDDEN)
    after_gen=generated_roster(src,out,gen);b.write(REPORT/'generated-after.json',after_gen)
    changed_gen={n for n,row in after_gen.items() if before_gen[n]!=row}
    mojo_headers={n for n in gen['generated'] if '/navigation/navigation_params.mojom' in n and n.endswith('.h')}
    b.need(any(n in changed_gen and b'raws_page_cleanup_enabled' in logical_file(src,out,n).read_bytes() for n in mojo_headers),'generated Mojom bool not observed')
    b.need(gen['jni_header'] in changed_gen,'JNI generator did not rebuild reviewed header')
    b.need(set(gen['jni_srcjars'])&changed_gen,'JNI srcjar not regenerated')
    ui=java_resource_proof(src,out,gen);b.write(REPORT/'java-resource-proof.json',ui)
    b.need(exporter.resolve_graph(src,out,rr.WORK/'depot_tools')==dex,'final R8 graph changed')
    dexproof=export_final_dex(src,out,dex,exporter,env,head,b.sha(REPORT/'actual-source-postimages.json'),rr.APK_SHA)
    b.write(REPORT/'dex-export-receipt.json',dexproof)
    b.need(action_graph(src,out,env,REPORT/'graph-after')==gen,'actual action graph drift')
    reach_after,input_after=native_reachable(src,out)
    b.need(reach_after==reach and input_after==input_sha and direct_owners(src,out,direct_sources+sorted(generated_cc),TARGET)==owners,'production native owner/graph drift')
    b.need(v['base64_graph_proof'](src,out)==b.js(proof/'base64-native-owner-graph.json'),'original Base64 graph changed')
    # Include every changed product header and regenerated native header in ABI
    # journal verification. If wrapper journal is not exhaustive, HOLD, never
    # infer closure from link alone. Preserve independently useful DEX evidence.
    headers=sorted({p for p in rows if p.endswith('.h')}|{p for p in retained if p.endswith('.h')}|{n[2:] for n in changed_gen if n.endswith('.h')})
    # No prior build state, every production object absent before compile. All
    # reachable outputs must have actual action evidence and materialize now.
    generated_targets={n.removeprefix('//out/'+out.name+'/') for n in gen['generated']}
    witness=full_fresh_materialization(metrics,reach,generated_targets)
    b.write(REPORT/'full-fresh-materialization.json',witness)
    present={x for x in reach|generated_targets if b.safe(out,x).is_file() and b.safe(out,x).stat().st_size>0}
    missing_files=(reach|generated_targets)-present
    b.write(REPORT/'full-fresh-output-completeness.json',{'total':len(reach|generated_targets),'present':len(present),'missing_files':sorted(missing_files)})
    zero=zero_action_reuse(src,out,native_sha,new_obj,apk_before,args,sealed_out);b.write(REPORT/'offline-native-reuse.json',zero)
    closure=fresh_closure(reach,generated_targets,witness,missing_files,zero['zero_action_reuse_verified'],bool(material['native_link_output_actions']),seal_ok())
    # New SPC is not independently compiled before this lane; "exact_objects"
    # above means actual mandatory object hashes and successful materialization,
    # not equality to a prior object whose ABI changed.
    closure['signed_followup_admissible']=False # exact ART derivation and independent review remain separate.
    b.write(REPORT/'abi-closure.json',closure)
    verify();b.need(seal_ok() and b.sha(out/'args.gn')==args and b.sha(lib)==native_sha and b.sha(unstripped)==unstripped_sha and all(b.sha(b.safe(out,t))==h for t,h in new_obj.items()),'final original APK or sealed native output drift')
    sp=b.js(HERE/'spc-2126-proof.json')
    b.write(REPORT/'prior-spc-native-comparison.json',{'prior_native_sha256':sp['native_link_sha256'],'actual_native_sha256':native_sha,'prior_unstripped_sha256':sp['unstripped_sha256'],'actual_unstripped_sha256':unstripped_sha,'exact_link_reproduced':sp['native_link_sha256']==native_sha and sp['unstripped_sha256']==unstripped_sha,'prior_abi_safe':sp['abi_safe_link_verified'],'combined_abi_safe':closure['abi_safe_link_verified'],'note':'Same native source; new Java/resource/JNI graph must independently prove full closure even if bytes match.'})
    b.write(REPORT/'spc-settings-unsigned-proof.json',{'schema':'sandium-m159-spc-settings-unsigned-v1','checkout':head,'parent':PARENT,'pipeline':number,
       'source_inventory_sha256':b.sha(REPORT/'actual-source-postimages.json'),'integrated_roster_sha256':COMBINED_PINS['spc-settings-combined-hashes.json'],'restore_apk_sha256':rr.APK_SHA,'args_sha256':args,'native_link_sha256':native_sha,'unstripped_sha256':unstripped_sha,'native_elf':elf,
       'native_full_link_verified':True,'mandatory_native_owner_count':len(mandatory),'java_resource_proof_sha256':b.sha(REPORT/'java-resource-proof.json'),'dex_export_receipt_sha256':b.sha(REPORT/'dex-export-receipt.json'),'dex_sha256':dexproof['dex_sha256'],
       'abi_closure_sha256':b.sha(REPORT/'abi-closure.json'),'abi_safe_link_verified':closure['abi_safe_link_verified'],'original_apk_unchanged':True,'apk_produced':False,'signing_attempted':False,'runtime_verified':False,'signed_followup_admissible':False})
    b.need(closure['abi_safe_link_verified'],'HOLD: fresh full native link + DEX exported, but every reachable object/generated producer action not independently witnessed')
    print('SANDIUM_SPC_UNSIGNED_NATIVE_DEX_VERIFIED',flush=True)

if __name__=='__main__':
    h,a,d,r,num=gate()
    if sys.argv[1:]==['preflight']:
        for p in (rr.WORK,ROOT/b.SHARDS,ROOT/b.MANIFEST,ROOT/b.RECEIPT):b.need(not p.exists() and not p.is_symlink(),'fresh worker required')
    elif sys.argv[1:]==['compile']:run(h,a,d,r,num)
    else:raise SystemExit('unsigned only: preflight or compile')
