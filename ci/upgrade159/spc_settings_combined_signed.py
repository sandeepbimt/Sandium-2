#!/usr/bin/env python3
"""One-time current-source Full refresh, stock compile/continuation and verified APK."""
import os,re,stat,json,sys,subprocess,shutil,zipfile,runpy,hashlib,gzip,tempfile,struct,time
from pathlib import Path
import full_workspace_backup as b
import reconstructed_readback as rr
import full_mode as f
import resolve_native_owners as resolver

ROOT=Path(__file__).resolve().parents[2]
HERE=ROOT/'ci/upgrade159'
BRANCH='experiment/sandium-m159-spc-settings-combined-signed-dec31'
FULL_PARENT='c8776e3baa73310d0dae5a609600617302b61aff'
FULL_PARENT_TREE='02cb7b97d39f637a3e1cefbb5b6fba045be833fb'
FULL_CONFIG='531a57d7fbc47b60dc2f8acd572c1f0d75366525'
FULL_DELTA={'M\t.circleci/config.yml','M\tci/upgrade159/spc_settings_combined_signed.py','M\tci/upgrade159/spc-settings-signed-data/master_signed_stage.py','A\tci/upgrade159/spc-settings-signed-data/generic-current/full_refresh_transport.py'}
FULL_HELPER_SHA='456b32ef69586ac91c4cb3e7808067741cc47f8f8b63929735f34804ac2ef671'
FRESH_MASTER='d669ea31da73052253e1e8064ff5b8473e6d4a18'
POST_MASTER_BODY=True
PRIOR_2140='7e64bc1b3f0f28f074e3028f671d18c84d6ef53e'
PRIOR_2150='c929bfa7bb221351c384b624c48f87b0c9637b42'
FRESH_SEMANTIC='7fd6b7d4bd7090e9ce66cdcf61f4f6c747a254a9'
FAILED_INCREMENTAL='c375e34d06c12ade31b3210b6e36745621d0e14d'
FAILED_2161='a70b3bb51ee8fa899cd36f5c9bbc8b554c4b619f'
FAILED_2162='b8847a86d4d6fe8c2e1cc24035c2b04e606e7b70'
FAILED_2163='3d7f9fe946afd25a65fc75c0230668b24ba7b94d'
FAILED_2166='a0a983e43871a8233c92667ac9958dc57c313b37'
FAILED_2167='a2f55da07a711f42e4983f73600c002465a7308b'
SIGNED_PARENT='8cbf35ffd97fff3db56761aefa25a8e34594efb8'
PARENT_STOCK_CONFIG='2353da90e4761ee9ac422dffd0a29e838baac008'
SPLIT_CONFIG='41bd4429935f55b890bf93c43fa7888382a59a4e'
PARENT='e1c2b43429064de25971eddc5a79a5fb9d57862e'
BASE_2136='f153ad94a23cfe34ac17c76621428d3380f74abc'
BASE_2135='626fd9bb562c6c56fae3fc3cc7a80d3a5712df48'
BASE_2134='e689433251364bd1712554363429dd1a1db60b6a'
BASE_2133='e0a05268e0c7ae77a1d681484681a929e0ff1db7'
BASE_2132='662a588b97c0b6b48c00777b3b126598747cd008'
BASE_2130='96b40d232b0b4993a86cb69d57d72fa490b66b6b'
BASE_2126='ded03d19f18ff73f953c19ba66addf409ead5c7f'
BASE_2123='6965607ffb444d6f4f88259550a0405f43c4715b'
OLD_HYBRID_NATIVE_CHECKOUT='de2b2696289dc250562231e6690c1fe53d31f851'
OLD_NATIVE_CHECKOUT='0c1d5beeba5c858c91840a9255d5cf861ebc5ef0'
PARENT_TREE='d3e446288f3193fd0f861631a5f1e64363e21a8a'
CONFIG='50ce7f80532b2f0319d2505cb82cd228eb772930'
PRIOR_SIGNED_CONFIG='50ce7f80532b2f0319d2505cb82cd228eb772930'
DELTA=set(['A\tci/upgrade159/spc-settings-signed-data/generic-current/capture_current_r8.py', 'A\tci/upgrade159/spc-settings-signed-data/generic-current/cumulative_java_checkpoint.py', 'A\tci/upgrade159/spc-settings-signed-data/generic-current/java_retention_worker.py', 'A\tci/upgrade159/spc-settings-signed-data/generic-current/pre_about_stage.py', 'A\tci/upgrade159/spc-settings-signed-data/generic-current/validate_current_java.py', 'M\t.circleci/config.yml', 'M\tci/upgrade159/spc-settings-signed-data/master_signed_stage.py', 'M\tci/upgrade159/spc_settings_combined_signed.py'])
PATCH=HERE/'sat2b-byline-native.patch'
DIAG=HERE/'sat2b-byline-native-proof.json'
PATCH_SHA='af087ea7228ba5bb26d7835086299a644223c8f44fcbe66dcfd8a31919c331e2'
DIAG_SHA='1115fd9da7a1a6f181b47c4cb3ed1954b0340e76251bca39316f997f2579133a'
FILES={
 'third_party/blink/renderer/core/dom/document.cc':('88848af5dfbd1444d1437c6a988f648883271bb5b2ef562c5545579268608e08','0c8ed36a9b7e83ab659c8978f558adbd69cc3c0d623e300358899acf44170d6c'),
 'third_party/blink/renderer/core/dom/document.h':('cfd96cbea44b18de5e6e684b3325977ee26623fecf3ecdfa0f2e308b46a930c5','654049b4e9d8c5ea10b63793417a6840ff56a08c0acbb90385b56ecddd674697')}
REPORT=ROOT/'artifacts/spc-settings-combined-signed'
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
    ns=int(os.environ.get('M159_FULL_SLICE','0'));b.need(1<=ns<=4 and os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB') in ('m159-spc-full-refresh','m159-spc-full-refresh-'+str(ns)),'wrong exact Full refresh lane')
    b.need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'release signing credentials prohibited')
    prior_full='6c3f540a20daf94bbee1b53092eeabd0772161e2'
    prior_combined='8afb83fc78a1132b66f5b4fd5031d7eaa9462b67'
    actual_head=b.git(ROOT,'rev-parse','HEAD');b.need(actual_head==os.environ['CIRCLE_SHA1'] and b.git(ROOT,'rev-list','--parents','-n','1',actual_head).split()==[actual_head,prior_combined] and b.git(ROOT,'rev-parse',prior_combined+'^{tree}')=='71583b61e133353a413c635995c19d257a2d800d' and b.git(ROOT,'rev-parse',prior_combined+':ci/upgrade159/spc_settings_combined_signed.py')=='921adbd2d1a1e3ef742bce6d17cb16f8b2560997' and b.git(ROOT,'rev-parse',actual_head+':.circleci/config.yml')==FULL_CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',prior_combined,actual_head).splitlines())=={'M\tci/upgrade159/spc-settings-signed-data/generic-current/full_refresh_transport.py', 'M\tci/upgrade159/spc_settings_combined_signed.py', 'M\tci/upgrade159/spc-settings-signed-data/generic-current/cumulative_java_checkpoint.py', 'M\tci/upgrade159/spc-settings-signed-data/generic-current/native_checkpoint_workspace.py'},'wrong exact current expanded source-mtime retry direct child')
    actual_head=b.git(ROOT,'rev-parse','HEAD');b.need(actual_head==os.environ['CIRCLE_SHA1'] and b.git(ROOT,'rev-list','--parents','-n','1',prior_combined).split()==[prior_combined,prior_full] and b.git(ROOT,'rev-parse',prior_full+'^{tree}')=='3fc31f5929f10ff7c04cbf5f0aa8ffa80c678cf3' and b.git(ROOT,'rev-parse',prior_full+':ci/upgrade159/spc_settings_combined_signed.py')=='440cac4729b6e6c392aa373b875d4cdd2163f685' and b.git(ROOT,'rev-parse',prior_combined+':.circleci/config.yml')==FULL_CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',prior_full,prior_combined).splitlines())=={'A\tci/upgrade159/spc-settings-signed-data/next-ui/prior-2190/candidate-receipt.json', 'A\tci/upgrade159/spc-settings-signed-data/combined-full-ui/combined_ui_admission.py', 'A\tci/upgrade159/spc-settings-signed-data/fast-ui/actual-2179-selected-owner-evidence.json', 'A\tci/upgrade159/spc-settings-signed-data/fast-ui/changed-source-resource-symbols.json', 'A\tci/upgrade159/spc-settings-signed-data/fast-ui/prior-2150-apk-entry-inventory.json.gz', 'A\tci/upgrade159/spc-settings-signed-data/fast-ui/prior-2150-independent-final-verification.json', 'A\tci/upgrade159/spc-settings-signed-data/fast-ui/prior-2150-incremental-root-actions.json', 'A\tci/upgrade159/spc-settings-signed-data/next-ui/prior-2190/apk-receipt.json', 'A\tci/upgrade159/spc-settings-signed-data/fast-ui/fast-confident-ui.patch', 'A\tci/upgrade159/spc-settings-signed-data/next-ui/prior-2190/actual-source-postimages.json', 'A\tci/upgrade159/spc-settings-signed-data/next-ui/prior-2190/incremental-local-output-bytes.json', 'A\tci/upgrade159/spc-settings-signed-data/next-ui/next-ui-source-manifest.json', 'A\tci/upgrade159/spc-settings-signed-data/next-ui/prior-2190/generated-after.json', 'A\tci/upgrade159/spc-settings-signed-data/next-ui/prior-2190/resource-delta.json', 'A\tci/upgrade159/spc-settings-signed-data/next-ui/prior-2190/incremental-root-actions.json', 'A\tci/upgrade159/spc-settings-signed-data/fast-ui/prior-2150-generated-after.json', 'A\tci/upgrade159/spc-settings-signed-data/combined-full-ui/starter-input/starter-source-admission.json', 'A\tci/upgrade159/spc-settings-signed-data/combined-full-ui/starter-input/starter-defaults.json', 'A\tci/upgrade159/spc-settings-signed-data/fast-ui/fast_ui_gate.py', 'A\tci/upgrade159/spc-settings-signed-data/combined-full-ui/starter-input/manifest.json', 'A\tci/upgrade159/spc-settings-signed-data/combined-full-ui/derive_full_ui_art.py', 'M\t.circleci/config.yml', 'A\tci/upgrade159/spc-settings-signed-data/next-ui/prior-2190/final-actual-source-postimages.json', 'A\tci/upgrade159/spc-settings-signed-data/fast-ui/prior-2150-native-object-postimages.json', 'A\tci/upgrade159/spc-settings-signed-data/fast-ui/manifest.json', 'M\tci/upgrade159/spc-settings-signed-data/master_signed_stage.py', 'M\tci/upgrade159/spc-settings-signed-data/generic-current/full_refresh_transport.py', 'A\tci/upgrade159/spc-settings-signed-data/fast-ui/derive_fast_ui_wrapper.py', 'A\tci/upgrade159/spc-settings-signed-data/fast-ui/prior-2150-source-postimages.json', 'A\tci/upgrade159/spc-settings-signed-data/fast-ui/prior-2150-incremental.json', 'M\tci/upgrade159/spc_settings_combined_signed.py', 'A\tci/upgrade159/spc-settings-signed-data/combined-full-ui/derive_full_ui_wrapper.py', 'A\tci/upgrade159/spc-settings-signed-data/fast-ui/prior-2150-incremental-local-output-bytes.json', 'A\tci/upgrade159/spc-settings-signed-data/next-ui/next_ui_gate.py', 'A\tci/upgrade159/spc-settings-signed-data/fast-ui/derive_fast_ui_art.py', 'A\tci/upgrade159/spc-settings-signed-data/fast-ui/prior-2150-apk-receipt.json', 'A\tci/upgrade159/spc-settings-signed-data/next-ui/prior-2190/native-object-postimages.json', 'A\tci/upgrade159/spc-settings-signed-data/combined-full-ui/apply_full_ui.py', 'A\tci/upgrade159/spc-settings-signed-data/combined-full-ui/native_starter_admission.py', 'A\tci/upgrade159/spc-settings-signed-data/combined-full-ui/expected-combined-source-postimages.json', 'A\tci/upgrade159/spc-settings-signed-data/next-ui/prior-2190/master-incremental-reproduction.json', 'A\tci/upgrade159/spc-settings-signed-data/next-ui/next-ui.patch', 'A\tci/upgrade159/spc-settings-signed-data/combined-full-ui/starter-input/starter15.patch'},'wrong exact current combined Full fallback direct parent/config/delta')
    actual_head=b.git(ROOT,'rev-parse','HEAD');b.need(actual_head==os.environ['CIRCLE_SHA1'] and b.git(ROOT,'rev-list','--parents','-n','1',prior_full).split()==[prior_full,FULL_PARENT] and b.git(ROOT,'rev-parse',FULL_PARENT+'^{tree}')==FULL_PARENT_TREE and b.git(ROOT,'rev-parse',FULL_PARENT+':.circleci/config.yml')==SPLIT_CONFIG and b.git(ROOT,'rev-parse',FULL_PARENT+':ci/upgrade159/spc_settings_combined_signed.py')=='1c266f24bcaae0896b857a45d09ca459ab21ec31' and b.git(ROOT,'rev-parse',prior_full+':.circleci/config.yml')=='202e69961c6d6b576cd32a861204916c907b4a96' and set(b.git(ROOT,'diff','--no-renames','--name-status',FULL_PARENT,prior_full).splitlines())==FULL_DELTA,'wrong exact Full refresh direct-parent/config/delta')
    historical_head=FULL_PARENT;pin_parent='25b035ef2fa2d818d10f3dfcc08871bba8769b63';speed_parent='46cadbb98e94cb87bc38165aec7dbe41abefee0c';head='5663871d66b436f869e34e049d4fe12a8f67ccc9';retry_parent='853fe9aa671be97a0acbafd11da6705919e9b1ed'
    b.need(b.git(ROOT,'rev-list','--parents','-n','1',historical_head).split()==[historical_head,pin_parent] and b.git(ROOT,'rev-parse',pin_parent+'^{tree}')=='9e25c2a3d551809053c816ba7eb6154f9068c755' and b.git(ROOT,'rev-list','--parents','-n','1',pin_parent).split()==[pin_parent,speed_parent] and b.git(ROOT,'rev-parse',pin_parent+':.circleci/config.yml')==SPLIT_CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',pin_parent,historical_head).splitlines())==set(['M\tci/upgrade159/spc-settings-signed-data/generic-current/cumulative_java_checkpoint.py', 'M\tci/upgrade159/spc_settings_combined_signed.py']) and b.git(ROOT,'rev-parse',speed_parent+'^{tree}')=='e2042c05a90042c55664e3cb7bfac2caaf85be2a' and b.git(ROOT,'rev-list','--parents','-n','1',speed_parent).split()==[speed_parent,retry_parent] and b.git(ROOT,'rev-parse',speed_parent+':.circleci/config.yml')==SPLIT_CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',speed_parent,pin_parent).splitlines())==set(['M\tci/upgrade159/spc-settings-signed-data/generic-current/cumulative_java_checkpoint.py', 'M\tci/upgrade159/spc-settings-signed-data/generic-current/java_retention_worker.py', 'M\tci/upgrade159/spc-settings-signed-data/generic-current/native_checkpoint_workspace.py', 'M\tci/upgrade159/spc_settings_combined_signed.py']) and b.git(ROOT,'rev-parse',retry_parent+'^{tree}')=='efc7ab076e578d77f1eb8aaa8147a23815fb8dda' and b.git(ROOT,'rev-list','--parents','-n','1',retry_parent).split()==[retry_parent,head] and b.git(ROOT,'rev-parse',head+'^{tree}')=='a4e9b5e605bd07998b6de6c946e0e5aa532a4355' and all(b.git(ROOT,'rev-parse',v+':.circleci/config.yml')==SPLIT_CONFIG for v in (historical_head,retry_parent,head)) and set(b.git(ROOT,'diff','--no-renames','--name-status',retry_parent,speed_parent).splitlines())==set(['M\tci/upgrade159/spc-settings-signed-data/generic-current/native_checkpoint_workspace.py', 'M\tci/upgrade159/spc-settings-signed-data/generic-current/cumulative_java_checkpoint.py', 'M\tci/upgrade159/spc_settings_combined_signed.py', 'M\tci/upgrade159/spc-settings-signed-data/generic-current/java_retention_worker.py']) and set(b.git(ROOT,'diff','--no-renames','--name-status',head,retry_parent).splitlines())==set(['M\tci/upgrade159/spc-settings-signed-data/generic-current/cumulative_java_checkpoint.py', 'M\tci/upgrade159/spc-settings-signed-data/generic-current/java_retention_worker.py', 'M\tci/upgrade159/spc-settings-signed-data/generic-current/native_checkpoint_workspace.py', 'M\tci/upgrade159/spc_settings_combined_signed.py']),'wrong exact #2181 transitive-pin-only retry parent/config/delta')
    b.need(head=='5663871d66b436f869e34e049d4fe12a8f67ccc9' and b.git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,SIGNED_PARENT] and b.git(ROOT,'rev-parse',SIGNED_PARENT+'^{tree}')==PARENT_TREE and b.git(ROOT,'rev-list','--parents','-n','1',SIGNED_PARENT).split()==[SIGNED_PARENT,FAILED_2167] and b.git(ROOT,'rev-list','--parents','-n','1',FAILED_2167).split()==[FAILED_2167,FAILED_2166] and b.git(ROOT,'rev-list','--parents','-n','1',FAILED_2166).split()==[FAILED_2166,FAILED_2163] and b.git(ROOT,'rev-list','--parents','-n','1',FAILED_2163).split()==[FAILED_2163,FAILED_2162] and b.git(ROOT,'rev-list','--parents','-n','1',FAILED_2162).split()==[FAILED_2162,FAILED_2161] and b.git(ROOT,'rev-list','--parents','-n','1',FAILED_2161).split()==[FAILED_2161,FAILED_INCREMENTAL] and b.git(ROOT,'rev-list','--parents','-n','1',FAILED_INCREMENTAL).split()==[FAILED_INCREMENTAL,FRESH_SEMANTIC] and b.git(ROOT,'rev-list','--parents','-n','1',FRESH_SEMANTIC).split()==[FRESH_SEMANTIC,PRIOR_2150] and b.git(ROOT,'rev-list','--parents','-n','1',PRIOR_2150).split()==[PRIOR_2150,PRIOR_2140] and b.git(ROOT,'rev-list','--parents','-n','1',PRIOR_2140).split()==[PRIOR_2140,FRESH_MASTER] and b.git(ROOT,'rev-list','--parents','-n','1',FRESH_MASTER).split()==[FRESH_MASTER,'33f39cde2532f9de2476e2c67f3373e6c24b7ed0'] and b.git(ROOT,'rev-list','--parents','-n','1','33f39cde2532f9de2476e2c67f3373e6c24b7ed0').split()==['33f39cde2532f9de2476e2c67f3373e6c24b7ed0',PARENT],'wrong reviewed direct parent')
    b.need(b.git(ROOT,'rev-parse',BASE_2130+':.circleci/config.yml')=='7ece339ad63cc06d18d42e7befbc2824b4a8d0a4' and b.git(ROOT,'rev-parse',BASE_2132+':.circleci/config.yml')==PRIOR_SIGNED_CONFIG and b.git(ROOT,'rev-parse',PARENT+':.circleci/config.yml')==PRIOR_SIGNED_CONFIG and b.git(ROOT,'rev-parse',SIGNED_PARENT+':.circleci/config.yml')=='8a5896b3f1a55e0b0f5a6569a17fef03a405fe35' and b.git(ROOT,'rev-parse',head+':.circleci/config.yml')==SPLIT_CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',SIGNED_PARENT,head).splitlines())==DELTA,'wrong reviewed successor delta/config')
    pins={'ci/upgrade159/reconstructed_readback.py':'57204e5d623f6bba449d23b1e5a2e6a8801d2ffbc973f028296cd2069c228bbf',
          'ci/upgrade159/reconstruct_full_backup.py':'cef619f11adebe681ca21f22f1600869fb20242b2362ae947829e9637ddfe970',
          'ci/upgrade159/full_workspace_backup.py':rr.HELPER_SHA,
          'ci/experiments/raws-1538-ubo-apk/slice_state.py':'e91edcf9ed44b4b1846e6bd14b82b4819fde0ab9bd7644a866acc3df9d7f20c7',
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
    b.need(sp['checkout']==BASE_2126 and str(sp['pipeline'])=='2126' and sp['native_full_link_verified'] is True and sp['original_apk_unchanged'] is True and not sp['apk_produced'] and not sp['signing_attempted'] and sp['integrated_roster_sha256']==SPC_PINS['spc-integrated-hashes.json'],'SPC actual prior receipt not verified')
    b.need(q['pipeline']=='2120' and q['java_resource_compile_verified'] and not q['apk_produced'] and not q['signing_attempted'] and fproof['pipeline']=='2125' and fproof['dex_export_verified'] and fproof['reproduced_ui_compiled_outputs'] and fproof['ui_compile_receipt_sha256']==COMBINED_PINS['settings-2120-compile.json'] and fproof['ui_dex_export_receipt_sha256']==COMBINED_PINS['settings-2125-dex-receipt.json'] and dexproof['dex_sha256']==fproof['dex_sha256'] and artproof['pipeline']=='2127' and artproof['profgen_roundtrip_verified'] and artproof['candidate_final_proof_sha256']==COMBINED_PINS['settings-2125-final.json'] and artproof['candidate_export_receipt_sha256']==COMBINED_PINS['settings-2125-dex-receipt.json'],'wrong authenticated settings compile/DEX/ART lineage; no prior profile reused')
    b.need(hashlib.sha256(subprocess.check_output(['git','-C',str(ROOT),'show',BASE_2130+':ci/upgrade159/spc_settings_combined_unsigned.py'],timeout=60)).hexdigest()=='056a3739767fa62d119af040655db75207b43fda59f0cb8901b9819bc3afc3f7','wrong exact #2130 parent driver')
    b.need(hashlib.sha256(subprocess.check_output(['git','-C',str(ROOT),'show',BASE_2132+':ci/upgrade159/spc_settings_combined_signed.py'],timeout=60)).hexdigest()=='31847db3e6b9cfcd33c6c0e7c9c8cd254594fa45058d857389b3b0b67f33725c' and b.git(ROOT,'rev-list','--parents','-n','1',BASE_2132).split()==[BASE_2132,BASE_2130],'wrong exact #2132 parent driver or #2130 lineage')
    b.need(hashlib.sha256(subprocess.check_output(['git','-C',str(ROOT),'show',BASE_2133+':ci/upgrade159/spc_settings_combined_signed.py'],timeout=60)).hexdigest()=='e799ecaeab1884b02fec67175755a46b706ded2435a86e50ebb3998c855ecc60' and b.git(ROOT,'rev-list','--parents','-n','1',BASE_2133).split()==[BASE_2133,BASE_2132],'wrong exact #2133 parent driver or lineage')
    b.need(hashlib.sha256(subprocess.check_output(['git','-C',str(ROOT),'show',BASE_2134+':ci/upgrade159/spc_settings_combined_signed.py'],timeout=60)).hexdigest()=='15573c409899fd11220bbfdabe14c927b5ca1b42dcdfe419c2a5478da11d80d3' and b.git(ROOT,'rev-list','--parents','-n','1',BASE_2134).split()==[BASE_2134,BASE_2133],'wrong exact timed-out #2134 parent or prior lineage')
    b.need(hashlib.sha256(subprocess.check_output(['git','-C',str(ROOT),'show',BASE_2135+':ci/upgrade159/spc_settings_combined_signed.py'],timeout=60)).hexdigest()=='5a9e4a77dd70f012783fbc2aa367690061ee3438258f37e9ae1712928aff5983' and b.git(ROOT,'rev-list','--parents','-n','1',BASE_2135).split()==[BASE_2135,BASE_2134],'wrong exact #2135 diagnostic-failed parent or prior lineage')
    b.need(hashlib.sha256(subprocess.check_output(['git','-C',str(ROOT),'show',BASE_2136+':ci/upgrade159/spc_settings_combined_signed.py'],timeout=60)).hexdigest()=='22ca874847a74268f9e7659750314bcd14e791e2472f94bf9a1f77d59d7335c7' and b.git(ROOT,'rev-list','--parents','-n','1',BASE_2136).split()==[BASE_2136,BASE_2135],'wrong exact successful #2136 parent')
    b.need(hashlib.sha256(subprocess.check_output(['git','-C',str(ROOT),'show',PARENT+':ci/upgrade159/spc_settings_combined_signed.py'],timeout=60)).hexdigest()=='ccbf79ccd1fbfdc81c6e0d65ee8bb71fa0e55fff48d45b82a1834777ee2110e2' and b.git(ROOT,'rev-list','--parents','-n','1',PARENT).split()==[PARENT,BASE_2136],'wrong exact successful #2137 parent')
    for n,h in SIGNED_PINS.items():
        b.need(b.sha(b.safe(HERE/'spc-settings-signed-data',n))==h,'actual signed data pin differs '+n)
    verify_current_transport_code(ROOT,HERE)
    full_transport()['mods'](HERE,ROOT);full_transport()['identity'](actual_head,number,ns,FULL_CONFIG)
    new=b.js(HERE/'spc-settings-signed-data/unsigned-proof.json')
    b.need(new['checkout']==BASE_2130 and str(new['pipeline'])=='2130' and new['abi_safe_link_verified'] is True and new['native_full_link_verified'] is True and not new['apk_produced'] and not new['signing_attempted'],'actual fresh combined unsigned proof invalid')
    b.need(b.sha(HERE/'spc-settings-signed-data/admitted-2130-source-postimages.json')==new['source_inventory_sha256']=='3730fc004b86939bdb61d62f97591fd82d091bb8b70949e9379fb0c67b0df9b4','prior exact #2130 source receipt binding drift')
    prior_abi=b.js(HERE/'spc-settings-signed-data/abi-closure.json')
    b.need(b.sha(HERE/'spc-settings-signed-data/abi-closure.json')==new['abi_closure_sha256'] and prior_abi['proof_kind']=='fresh_canonical_output_full_production_graph_materialization' and prior_abi['abi_safe_link_verified'] is True and prior_abi['all_required_outputs_materialized'] is True and prior_abi['zero_action_reuse_verified'] is True and prior_abi['actual_link_action_verified'] is True and prior_abi['original_sealed_unchanged'] is True and prior_abi['witnessed_count']==39719 and not prior_abi['hold_reasons'],'actual independently reviewed #2130 fresh ABI proof incomplete')
    dd=HERE/'spc-settings-signed-data'
    pc=b.js(dd/'prior-2136-candidate-receipt.json');pa=b.js(dd/'prior-2136-apk-receipt.json');pi=b.js(dd/'prior-2136-spc-settings-incremental-exact-reproduction.json')
    b.need(pc['checkout']==pa['checkout']==pi['checkout']==BASE_2136 and pc['pipeline_number']==2136 and pc['apk_sha256']==pa['apk_sha256']=='e4802f4bdc083dd92efc53d7612cb74162933cd44474e9f0d61f3ef0da562346' and pa['all_reviewed_feature_proofs_verified'] is True and pa['verified_feature_gate_ids']==a['final_verifier']['required_feature_gate_ids'] and pa['apk_signature_verified'] is True and pa['apk_signer_sha256']=='32a2fc74d731105859e5a85df16d95f102d85b22099b8064c5d8915c61dad1e0','wrong actual signed #2136 admission')
    b.need(pc['final_apk_receipt_sha256']==b.sha(dd/'prior-2136-apk-receipt.json') and pc['incremental_exact_reproduction_sha256']==b.sha(dd/'prior-2136-spc-settings-incremental-exact-reproduction.json') and pc['resource_delta_sha256']==b.sha(dd/'prior-2136-resource-delta.json') and pi['exact_output_reproduction_verified'] is True and pi['independent_fresh_abi_proof_sha256']==new['abi_closure_sha256'],'prior signed lineage receipt drift')
    pc7=b.js(dd/'prior-2137-candidate-receipt.json');pa7=b.js(dd/'prior-2137-apk-receipt.json');pi7=b.js(dd/'prior-2137-spc-settings-interim-scoped-reproduction.json');pd7=b.js(dd/'prior-2137-dex-receipt.json');pf7=b.js(dd/'prior-2137-profgen-final.json')
    b.need(pc7['checkout']==pa7['checkout']==pi7['checkout']==pd7['checkout']==pf7['checkout']==PARENT and pc7['pipeline_number']==2137 and pc7['apk_sha256']==pa7['apk_sha256']=='430e00c380f1a07927bc0948f936c0e9dbd8fcbe287c47bcc7c23cc6ce57ceb4' and pa7['all_reviewed_feature_proofs_verified'] is True and pa7['verified_feature_gate_ids']==a['final_verifier']['required_feature_gate_ids'] and pa7['apk_signature_verified'] is True and pa7['apk_signer_sha256']=='32a2fc74d731105859e5a85df16d95f102d85b22099b8064c5d8915c61dad1e0','wrong actual signed #2137 admission')
    b.need(pc7['final_apk_receipt_sha256']==b.sha(dd/'prior-2137-apk-receipt.json') and pc7['interim_scoped_reproduction_sha256']==b.sha(dd/'prior-2137-spc-settings-interim-scoped-reproduction.json') and pc7['resource_delta_sha256']==b.sha(dd/'prior-2137-resource-delta.json') and pc7['combined_art_proof_sha256']==b.sha(dd/'prior-2137-profgen-final.json') and pi7['source_inventory_sha256']==b.sha(dd/'prior-2137-actual-source-postimages.json') and pi7['current_root_action_receipt_sha256']==b.sha(dd/'prior-2137-incremental-root-actions.json') and pi7['java_resource_proof_sha256']==b.sha(dd/'prior-2137-java-resource-proof.json') and pi7['affected_abi_unchanged_verified'] is True and pi7['independent_fresh_abi_proof_sha256']==new['abi_closure_sha256'],'prior #2137 exact scoped lineage proof drift')
    b.need(pi7['dex_export_receipt_sha256']==pf7['candidate_export_receipt_sha256']==b.sha(dd/'prior-2137-dex-receipt.json') and pf7['candidate_final_proof_sha256']==pc7['interim_scoped_reproduction_sha256'] and pf7['candidate_dex_sha256']==pd7['dex_archive_sha256'] and pf7['candidate_dex_inner_sha256']==pd7['dex_sha256'] and pf7['profgen_roundtrip_verified'] is True and pf7['roundtrip_coverage']==1.0 and pf7['flags_lost']==0 and pf7['profile_sha256']==b.sha(dd/'prior-2137-baseline.prof') and pf7['equivalence_report_sha256']==b.sha(dd/'prior-2137-equivalence-report.json') and pf7['roundtrip_sha256']==b.sha(dd/'prior-2137-profile-roundtrip.json'),'prior actual #2137 ART provenance drift')
    b.need(hashlib.sha256(subprocess.check_output(['git','-C',str(ROOT),'show',FRESH_MASTER+':ci/upgrade159/spc_master_fresh_unsigned.py'],timeout=60)).hexdigest()=='04e9fb54ccc5681120198fe91b2fb91e31ad6c8f6fa3a6c5f5c258fc44f43e7c','wrong actual split fresh driver')
    b.need(b.git(ROOT,'rev-parse',FRESH_MASTER+':.circleci/config.yml')=='b4dfcb36a997db2ea5c7d4be5ea72a4378dc2203','wrong split config blob')
    fresh=b.js(dd/'admitted-master-unsigned-proof.json');abi=b.js(dd/'admitted-master-abi-closure.json')
    n=b.js(dd/'admitted-master-native-lane-proof.json');d_lane=b.js(dd/'admitted-master-dex-lane-proof.json')
    b.need(fresh['schema']=='sandium-m159-spc-master-split-unsigned-v1' and fresh['checkout']==n['checkout']==d_lane['checkout']==FRESH_MASTER and int(fresh['pipeline'])==int(n['pipeline'])==int(d_lane['pipeline'])==2139 and fresh['abi_safe_link_verified'] is True and fresh['native_full_link_verified'] is True and fresh['actual_reachable_output_count']==39720 and fresh['original_apk_unchanged'] is True and not fresh['signing_attempted'] and not fresh['apk_produced'],'actual split composite admission drift')
    index=b.js(dd/'admitted-master-artifact-index.json')
    b.need(index['actual_ci_success_verified'] is True and fresh['actual_two_successful_lanes_verified'] is True and index['checkout']==FRESH_MASTER and index['sha256']['spc-master-unsigned-proof.json']==b.sha(dd/'admitted-master-unsigned-proof.json') and index['pipeline_id']=='35923c9c-c7eb-4d30-8768-1b7e8e0d9eda' and index['workflow']=='e697f854-75ff-42c1-9d58-4c1baeea971f' and index['native_job_uuid']==fresh['native_lane_job_uuid']=='0ce0ff00-6373-4bd5-81d4-c4856fb27357' and index['dex_job_uuid']==fresh['dex_lane_job_uuid']=='ce1cd532-e578-49b4-a293-093136942e35' and index['native_job_number']==fresh['native_lane_job_number']==6241 and index['dex_job_number']==fresh['dex_lane_job_number']==6242,'wrong actual successful split lane identity')
    b.need(fresh['native_lane_proof_sha256']==b.sha(dd/'admitted-master-native-lane-proof.json') and fresh['dex_lane_proof_sha256']==b.sha(dd/'admitted-master-dex-lane-proof.json') and n['native_full_link_verified'] is True and n['abi_safe_link_verified'] is True and n['dex_export_attempted'] is False and d_lane['dex_export_verified'] is True and d_lane['native_link_attempted'] is False,'actual independent split lanes drift')
    b.need(fresh['abi_closure_sha256']==n['abi_closure_sha256']==b.sha(dd/'admitted-master-abi-closure.json') and abi['abi_safe_link_verified'] is True and abi['witnessed_count']==39720 and abi['proof_kind']=='fresh_canonical_output_full_production_graph_materialization' and abi['all_required_outputs_materialized'] is True and abi['zero_action_reuse_verified'] is True and abi['actual_link_action_verified'] is True and abi['original_sealed_unchanged'] is True,'actual independent master ABI evidence drift')
    for field,name in {'source_inventory_sha256':'admitted-master-source-postimages.json','direct_action_graph_sha256':'admitted-master-action-graph.json','dex_graph_sha256':'admitted-master-dex-graph.json','native_reachable_sha256':'admitted-master-native-reachable.json','generated_output_inventory_sha256':'admitted-master-generated.json','shared_jni_outputs_sha256':'admitted-master-shared-jni.json'}.items():b.need(n[field]==d_lane[field]==b.sha(dd/name),'actual shared split artifact binding drift '+field)
    b.need(fresh['current_root_action_receipt_sha256']==b.sha(dd/'admitted-master-root-action-union.json') and b.js(dd/'admitted-master-root-action-union.json')=={**b.js(dd/'admitted-master-native-root-actions.json'),**b.js(dd/'admitted-master-dex-root-actions.json')},'derived split root-action union mismatch')
    b.need(n['current_root_action_receipt_sha256']==b.sha(dd/'admitted-master-native-root-actions.json') and d_lane['current_root_action_receipt_sha256']==b.sha(dd/'admitted-master-dex-root-actions.json') and fresh['dex_export_receipt_sha256']==d_lane['dex_export_receipt_sha256']==b.sha(dd/'admitted-master-dex-receipt.json') and d_lane['java_resource_proof_sha256']==b.sha(dd/'admitted-master-java-resource.json'),'actual distinct lane outputs differ')
    b.need(b.git(ROOT,'rev-parse',PRIOR_2140+':.circleci/config.yml')==CONFIG and b.git(ROOT,'rev-parse',PRIOR_2140+':ci/upgrade159/spc_settings_combined_signed.py')=='158d69ec10198c75eb76193ebb540c5553e4599b' and b.git(ROOT,'rev-parse',PRIOR_2150+':.circleci/config.yml')==CONFIG and b.git(ROOT,'rev-parse',PRIOR_2150+':ci/upgrade159/spc_settings_combined_signed.py')=='4b8c6d156e5c32c72b4fcf4a8ab191a99ee2d1ac' and b.git(ROOT,'rev-parse',FRESH_SEMANTIC+':.circleci/config.yml')=='71a5ec95ff92bf713a083601c7150fd632a81306' and b.git(ROOT,'rev-parse',FAILED_INCREMENTAL+':.circleci/config.yml')==CONFIG and b.git(ROOT,'rev-parse',FAILED_INCREMENTAL+':ci/upgrade159/spc_settings_combined_signed.py')=='97654ad097fd7b23f27298319d89d1fe5310a2cf' and b.git(ROOT,'rev-parse',FAILED_2161+':.circleci/config.yml')==CONFIG and b.git(ROOT,'rev-parse',FAILED_2161+':ci/upgrade159/spc_settings_combined_signed.py')=='866027dcec1a472a76658498f9fac931f1273b48' and b.git(ROOT,'rev-parse',FAILED_2167+':.circleci/config.yml')==PARENT_STOCK_CONFIG and b.git(ROOT,'rev-parse',FAILED_2167+':ci/upgrade159/spc_settings_combined_signed.py')=='d25393bce7ab72c26f671a77298410665476c4b4' and b.git(ROOT,'rev-parse',SIGNED_PARENT+':ci/upgrade159/spc_settings_combined_signed.py')=='7d956fe663a40809ee4128e76f14ed58c8ccf698','wrong exact #2140 original signed parent')
    rr2140=b.js(dd/'post-master-renderer-review.json');ii=b.js(dd/'post-master-renderer-input.json')
    b.need(rr2140['host_review_passed'] is True and rr2140['candidate_js_sha256']==ii['new_js_sha256']==b.sha(dd/'post-master-renderer-js.js'),'HOLD: actual integrated source/host gate not independently admitted')
    b.need(rr2140['controlled_host_only'] is True and rr2140['actual_ci_success_verified'] is True and rr2140['pipeline']==2149 and rr2140['job_uuid']=='921d04fa-de11-4887-be40-ed3666598b6e' and rr2140['checkout']=='70591486a0a08eb20b32a51cc740b7a052fb1943','wrong exact integrated actual CI proof identity')
    for name in ('preflight.json','test-exits.json','terminal-result.json','acquisition-result.json'):
        b.need(rr2140['sha256'][name]==b.sha(dd/('integrated-2149-'+name)),'actual host result pin drift '+name)
    hostpf=b.js(dd/'integrated-2149-preflight.json');hosttr=b.js(dd/'integrated-2149-terminal-result.json');hostar=b.js(dd/'integrated-2149-acquisition-result.json')
    b.need(hostpf['head']==rr2140['checkout'] and hostpf['inputs']['master_engine_combined_candidate.js']==ii['new_js_sha256'] and hostpf['inputs']['master_engine.js']==ii['old_js_sha256'] and hostpf['inputs']['master_engine.css']==ii['css_sha256'] and b.js(dd/'integrated-2149-test-exits.json')=={'terminal_exit':0,'acquisition_exit':0},'exact host preflight/exits drift')
    b.need(len(hosttr['checks'])==83 and len(hostar['checks'])==77 and all(x['pass'] is True and not x['errors'] and x['external_requests']==0 and all(z['pass'] is True for z in x['checks']) for x in (hosttr,hostar)) and hosttr['sha']=={'candidate':ii['new_js_sha256'],'legacy':ii['old_js_sha256'],'css':ii['css_sha256']} and hostar['hashes']=={'master_engine_combined_candidate.js':ii['new_js_sha256'],'master_engine.js':ii['old_js_sha256'],'master_engine.css':ii['css_sha256']},'exact integrated controlled host proof incomplete')
    old=b.js(dd/'prior-2140-candidate-receipt.json');oldapk=b.js(dd/'prior-2140-apk-receipt.json');oldinc=b.js(dd/'prior-2140-incremental.json')
    b.need(old['checkout']==oldapk['checkout']==oldinc['checkout']==PRIOR_2140 and old['pipeline_number']==2140 and old['apk_sha256']==oldapk['apk_sha256']=='180745959c7f6850bc8d87a74356d9a557ad08826e78acf37f01e91d74f2be50' and old['final_apk_receipt_sha256']==b.sha(dd/'prior-2140-apk-receipt.json') and old['master_incremental_reproduction_sha256']==b.sha(dd/'prior-2140-incremental.json') and old['unsigned_proof_sha256']==b.sha(dd/'admitted-master-unsigned-proof.json'),'wrong actual successful #2140 lineage')
    semantic=dd/'semantic-current';native=runpy.run_path(str(semantic/'admit_genuine_native.py'))['gate'](semantic);runpy.run_path(str(semantic/'verify_prior_and_hosts.py'))['verify'](semantic)
    b.need(native['checkout']==FRESH_SEMANTIC and native['parent']==PRIOR_2150 and native['tree']=='5da66934fb21ebf936f6f9968d4e6f1c3edf951a' and native['config_blob']==b.git(ROOT,'rev-parse',FRESH_SEMANTIC+':.circleci/config.yml'),'actual fresh native Git checkpoint identity mismatch')
    generic=dd/'generic-current';runpy.run_path(str(generic/'verify_generic_hosts.py'))['verify'](generic)
    return actual_head,a,d,r,number

def verify_current_transport_code(root,here):
    # Imports only: exact current transitive helper pins and callable contracts
    # are checked in every job's actual preflight, before any compiler/restore.
    g=here/'spc-settings-signed-data/generic-current';worker=runpy.run_path(str(g/'java_retention_worker.py'));gg,c,cap,val=worker['mods'](here);b.need(gg==g,'wrong exact current Java helper root')
    stock=c['load_stock_helper'](g/'native_checkpoint_workspace.py');b.need(c['NATIVE_HELPER_SHA']==SIGNED_PINS['generic-current/native_checkpoint_workspace.py']==b.sha(g/'native_checkpoint_workspace.py'),'actual transitive native transport helper pin drift')
    tp,codec=stock['stock_codec'](root);b.need(b.sha(tp)==stock['TRANSPORT_SHA']=='e91edcf9ed44b4b1846e6bd14b82b4819fde0ab9bd7644a866acc3df9d7f20c7','actual exact stock codec transitive pin drift')
    pre=worker['pre_mod'](here);stage=runpy.run_path(str(here/'spc-settings-signed-data/master_signed_stage.py'));native=runpy.run_path(str(g/'native_checkpoint_verify.py'))
    for module,functions in ((stock,('check_workspace','restore','verify_tree_after_stock_restore','verify_native_subset','source_mtime_restore')),(codec,('save','restore')),(c,('save_cumulative','check_cumulative','restore_cumulative','load_stock_helper')),(worker,('java_slice','final_about_step','archive_step','validator_step','package_current','verify_package_r8')),(pre,('closure','capture_pre','verify_pre','verify_after')),(cap,('capture','verify_capture')),(val,('validate','package_admit')),(stage,('stage_art_about','signed_finish')),(native,('admit',))):
        b.need(all(callable(module.get(n)) for n in functions),'actual current transport call contract drift')
    print('CURRENT_CHECKPOINT_TRANSITIVE_HELPER_PINS_AND_CALLABLES_VERIFIED',flush=True)

SPC_PINS={'spc-lens-native-ui.patch': '3c3b27152382cfb2aacbcadadf9d866350e629bd2a5682aaaf479e96ffa5c5e5', 'spc-expanded-renderer.patch': '6d60c6abcd650f5a71c07e060c8a380b4267350157c85b67e3b02dfb07a3a625', 'spc-integrated-hashes.json': '0166a7a487d75e57d1eafe51cb2d8ecafdb5bb0f50c811b2a53fdc4b3cebdb6b', 'spc-integrated-replay-receipt.json': 'd7faed036d52756e605efd629fe64ef4e51b089119944725e8611d0d7cec287d', 'page-cleanup-video-wrapper-native-proof.json': '7c2105e0f856f088cdb842b274cfab628fdb23cdc4b5fd0a69801c665b23784c'}
COMBINED_PINS={'settings-on-spc.patch': '5d7b4dccfb0d286781a95a012fc40654b455a0553a0fd428e1d43f3f4b50608e', 'spc-settings-combined-hashes.json': '3ea6843f0970ae234da91fec6e3cd78daa93b3bd38c61bb741498ad0c51c49f1', 'spc-2126-proof.json': '1cbc053683d07fdac8323362d642dcba281ecbd37b9c3e28b7349b26c729c450', 'settings-2120-compile.json': '28507de68afa247f2b23537c6e7fe16914a984866c4f68567e78e76fd75a3594', 'settings-2125-final.json': '8b84a02e375f8742e15853529cb5696bae3d9658fe126dad2cacb4687b7fb2a1', 'settings-2125-dex-receipt.json': '8aaa8e7c359723b2384076c30d870d0d9a2cf9ffd3fc01605afd4d9dfca25427', 'settings-2127-art-proof.json': '25a5f0307fd1f13bc5ad0577f5017483be155ca3182ab6b39f84f60be3f46317'}
SIGNED_PINS={'ConservativeDexAudit.java': '38945eed6dd3dc6094bb287aa881348a5c99ae187ffee720d9dcd9b6c74df956', 'abi-closure.json': 'bad2bb2c2a02e51f90d5f8cf50411bcfc368630f4067408dfdb4ed412a2fceec', 'admitted-2130-native-reachable.json': 'dd216c99ea52bc0ff1ee5721a0191b7df429c8e4a0c9f57629ca08fa1e143833', 'admitted-2130-source-postimages.json': '3730fc004b86939bdb61d62f97591fd82d091bb8b70949e9379fb0c67b0df9b4', 'admitted-master-abi-closure.json': '4b943d29ad198293dee34c68f6c9429f1c4b2b72d07ee26aa093903488e4f1f7', 'admitted-master-action-graph.json': 'a6e9f7386e82042d97e005b69f816d0433b6dfe014449591af10fa30b49a736c', 'admitted-master-artifact-index.json': '3f47e79c3468df6020f6e2b6f439d97d111f149680579692d0cbcfa6af370b18', 'admitted-master-completeness.json': '681f9f1f403e55778957c2d230256f701a9c6c60c919e9515e859b2c94ad9d84', 'admitted-master-dex-generated-witness.json': '2e59c43b58a6eb8d723010984725fb5c688fdb0e821e41a881f024629107b535', 'admitted-master-dex-graph.json': '027793f19beb64706fb573ac94a2f8a6de1a2d7c88c838b4a062c980ae73ba39', 'admitted-master-dex-lane-proof.json': '553e3983431eba2e0cf1b602312199d10336936914614af8b26aea6b4df24b2e', 'admitted-master-dex-receipt.json': 'a4a25033ac063a07e423f7015263a6132e10f9c06477580e22b36053467f1a37', 'admitted-master-dex-root-actions.json': '763336bce0e15bbb1e94269d75a0e81b9554cc995b6c4bbcafa2a5455e239571', 'admitted-master-generated.json': '13181c2f5cc8e9081441a4472fda6171e439b808b4ceae2fe1db1515eb26585c', 'admitted-master-java-resource.json': '90a5e8e6f02cea6690949573fd04b8dce84488a3b28eda59004764ba1116f1ba', 'admitted-master-local-bytes.json': 'bbf9d250a5823f2477874b6b30978c8a9e6cc780855e0b75ac28b3c6fd730a00', 'admitted-master-local-owners.json': '740267a6f6813fbd58d03d7ffa5be7bf53753ef0fdabec1ee9a39c3b927c6734', 'admitted-master-native-lane-proof.json': 'd486ceeffabab0ee6e293f7274d786a9c6051f9bd06c8313124dfa9bb8865d3a', 'admitted-master-native-objects.json': '5155e1e9d14892ae3e374109f047c533423840b9050165c475c210437c819887', 'admitted-master-native-reachable.json': 'dd216c99ea52bc0ff1ee5721a0191b7df429c8e4a0c9f57629ca08fa1e143833', 'admitted-master-native-root-actions.json': '2158459b49af8b51460327bbf18f1164eef957c925913f900f2d5ccd3770e2f1', 'admitted-master-offline-reuse.json': 'bd5da97d64199f4a193ebf11e7d4d102ac7fd6c570fbaf0e93a9d8dfba501ef6', 'admitted-master-owner-edges.json': '1f6b3571244b53f9a584be4b9d4f50adf4d07afe4ee65ae72deb335649a45107', 'admitted-master-root-action-union.json': '32e450dfabc4fc464c672a75fc4a10893458fdf0669fbdd0cf448ad303bfc78f', 'admitted-master-shared-jni.json': '67684357e10f99099987f81d415292cc1204f56f77c359e9bbb206da823f4a4a', 'admitted-master-source-postimages.json': '94d1697d31e72d5fb7323dc36e009a9c33b3740c9b0732c95ee87a1841c4c01f', 'admitted-master-unsigned-proof.json': '75dd76377031cc8cdcf5362605ab7f82e06d8f49fa9b45042044b8a7319f737c', 'allowed-resource-delta.json': '8f4dd8b18e28226da4fea475c3da7aa1cd820d4322dcc970914dd01f18ebd0a6', 'baseline.prof': 'a9a50cc35873e0c0e266d13e1de32e79576bd93f2cfc773d0924bba55c811945', 'compatibility_projection.py': 'fdad7aee215ece8b579ae0d1676c8e38ff8fad064354300938688427d3f00412', 'derive-current-art.py': '32b28d292f87b8951b2bb7baf4ccd3e97732615d76ff45e11edabc89122e4420', 'derive_interim_art.py': '13d6fc3017eb2eafc0d5de53954c57a8c8f9fac0b0b9ef71ae8cb980c40d7245', 'derive_master_split_art.py': '030c4e07bd6999904758fc21639438920b0186d69f9122889d037039fa5e8514', 'derived-exact-dex.json': '6080f74e6366198bc360803e456454b20aac27f0008485cc16c40a3eef84e0ec', 'derived-profile.txt': '70a77aba773a3125ed25a7f121c9ed5bfd3d6930e3bb3235f24920715d6fe56d', 'dex-graph.json': '027793f19beb64706fb573ac94a2f8a6de1a2d7c88c838b4a062c980ae73ba39', 'dex-receipt.json': '50b46deaf6623f6bee7a7c2ab4807d435d8b5e8f867376b446cdb94ba2abe2df', 'direct-action-graph.json': '7b178a484b64dfa06a924b0f6110ec76e16d10cf036a9ac5adf06b9353e9348d', 'equivalence-report.json': 'a312c9085e4554f3b79cc87e04b51afa718f063635e95bbffe9cff4bd4c85430', 'generated-after.json': '7d35a709b688d2b321ea57ab0fa7ccbb34570ed706db76fe56556b48103e750a', 'generic-current/2160-acquisition-result.json': '3969b7d63d1d330ced0e99635023efc15857881252825bbf0c90d8c77d227b0f', 'generic-current/2160-integrated-exits.json': '1b00a648328a0ca26bcbd80c90aa67e37db1cd37960854b4bc0a7db1ba5aa2a7', 'generic-current/2160-integrated-preflight.json': '656be031321378e3cc9c0981a3ef704c94ba3b25656105dad4937edc5bd96853', 'generic-current/2160-semantic-exit.json': '9d6cc6a323af8672664a0d6e1c94af5f2796a571aa43d8109933487ab2f46602', 'generic-current/2160-semantic-preflight.json': 'fb764509d92b37ff44e3787242761e702b7bbba8c1728b18ebdb606c3046e50a', 'generic-current/2160-semantic-result.json': 'ece9461e0a61e47ccbb974610d7d6ffc3ef8331211056b6ece21d343391da7e8', 'generic-current/2160-terminal-result.json': '38c751f2f05c2a36fb58b8b81d0c6f51e71c4fe4eb4df50a2594d9cacdd674bc', 'generic-current/actual-2157-index.json': '83c96109d1ffd7ed735414613bff5d38278777cb0abf90d6916d4dc9155b8451', 'generic-current/actual-2157-reduction.json': '0a6665651f9d1f95772e02a2ae6536a2dfffbc947e53013ecb1326f0bf69f94b', 'generic-current/actual-2158-index.json': '64c1d045f2ef1cb6b6c854d79a435c95d000952d053d6aa090ac65ef438c21f7', 'generic-current/actual-2158-reduction.json': 'be5266fd05aad149f6ecf8b021b7571d962039d34856dd07d6e9d69f87a88cb0', 'generic-current/actual-2160-index.json': '3587c17484bc2d77d4d71517d88b3ebc2df86c1df67bfc126ce0beea0e05a1d7', 'generic-current/actual-2161-combined-source-admission.json': 'ab9f071c9ea596205267d51addfb8d358f511e88826ea1c38c6b318e709a3fc0', 'generic-current/actual-2161-source-postimages.json': 'f7155829a03cdc366d46ded06e8f10e9e3d953fb9308835c533b5e9bfd51134a', 'generic-current/apply_generic_source.py': 'a851c52d5f819695414c587e794b8dc14f98caf3bd81f68864c8e8ac13819f16', 'generic-current/generic-batch-proof.json': '983777a5c5b30788b38db8276345a5684dacb400b38623b8cc0a3e515afa13c2', 'generic-current/generic-renderer.js': '830a2411c00a41ee308e79688cbecc3dffe77ee01b74d12881d845adf2c6d2a2', 'generic-current/generic-source-review.json': 'e140b89c615833eaba2b23db81e5489234ac927eeb303edd0866458ab80e2355', 'generic-current/local-expected.json': '7eb9e2bef88dee2c777ef5be718e8aef8300e7b2f5602a734e73113b5d964955', 'generic-current/native_checkpoint_verify.py': '1e14f6ee257d1524ab6cdfd4ee55d8e968139789810e3c8bd43595d739537ff2', 'generic-current/native_checkpoint_workspace.py': '7c249480ea0c67776dc103c7a58dfc47a178251c299e460c744491e175b0ba3e', 'generic-current/actual-2162-native-proof.json':'a5309324b7ae015d4a6b5beef68844e1f712d9b40c61a95855e5c55a95de38fe','generic-current/prior-2162-independent-native-index.json':'d8f6ec04bdc325f6e7463a13a97aa88b8f7b362f11b686dbcc10a51cb9f1b46f','generic-current/prior-2162-native-root-actions.json':'c62a812782923ae55ebee2d862668b42b6a6e1facd21112a58776651f7cd6887','generic-current/prior-2162-native-object-postimages.json':'360b2be406de535c50fb72a6bd33e74760e585ba2e66cccc32d086b545e4f164','generic-current/prior-2162-abi-closure.json':'91f114dfbc3ea31b8f1ba9d09599cb6bcd46f2cb1dfde4bd31b9ba385f41f8ba', 'generic-current/verify_generic_hosts.py': '0fa1b07b9d651e964b18dbbc68390f46c0c6e4e371d7b03043dc5e842ed6e0e3', 'integrated-2149-acquisition-result.json': '1bb5fdb23d50454d14fed5f1c02fc1a1436ca67d8263cf4d0e6e5de5f70302f0', 'integrated-2149-preflight.json': 'c9ff5fa774238ae66bfb1f222fa92224a5739304c750092382595d141b87520e', 'integrated-2149-terminal-result.json': '2a6528ed15207606248e1516741fa505b795c1a4f6a95538a33271323fda728f', 'integrated-2149-test-exits.json': '1b00a648328a0ca26bcbd80c90aa67e37db1cd37960854b4bc0a7db1ba5aa2a7', 'interim-help.patch': '3029f00eb677b7a1bc8dcfc39e503ffd5c1a09dba6354141096c4f664e486e7b', 'interim-renderer.patch': '21e79ab3e2ae3cc5d952baa5439b1a608c1fc3565aa1fd576e5aebef01e09120', 'interim-source-hashes.json': '79fc46a1521e3a2132f29e3cabedd6f6fa70943cd70602cf18a5f2db274059d3', 'java-resource-proof.json': '2b541edde3147ed33bcfca714d16594da57c5e2c5eb1f315821d8d8f1bd2d89a', 'linked_resource_gate.py': 'f3a97b26ad56fb9c71aeb9307a8dc6abf8839a816b4b497da785204102ca1769', 'master-allowed-resource-delta.json': 'f6f58cbd3679ec56acd699975e8d91f162d82b42d225634c291ac794b2b7b01b', 'master-minimal-two-modules-hashes.json': 'bc0af9e236a72b2012efe530913636cb564c6783cbcd1387c385803297476b7b', 'master-minimal-two-modules-host-receipt.json': '15db53caed24acb22cd95ad4f13cdb9ce448beca2a2d4efa218cf1a551d75ec1', 'master-minimal-two-modules.patch': '9e2c31ab76a7ae26f12fca513e45f795ac08aa3dc53121e4e77c35dfe91280b5', 'master-source-hashes.json': '5e1bd55049f966914318f1f41c6028adf6c3d2464907a384d0c20f38da082ba8', 'master.patch': '80dab044435b76403458be4b403ec7a84abe26278edcb807f939af6b7f4a69b2', 'master_compatibility_projection.py': '851222c75a8d6ab0bfcbdce879b22d146fd8faf5f41397b00aea61a302a8be23', 'master_signed_stage.py': '8940644e353a77548cd7f4ec5f0ae9865f563e265a44ed205e2226b964311fc9', 'generic-current/full_refresh_transport.py': '456b32ef69586ac91c4cb3e7808067741cc47f8f8b63929735f34804ac2ef671', 'master_split_art_adapter.py': '3186fae3376c7459480cb7f0fd5371d22007beab97eafecd04bfc50ad1fef157', 'native-object-postimages.json': '446b9cb34de1ffc6daf250f06cca6e62b557c639844fdf49cc00c205684ec9e3', 'post-master-renderer-input.json': '18a78aa394291c9d725d532b7341679e64e90c37258c3454e84fb8ef49f25a43', 'post-master-renderer-js.js': '0a2bdc395c9fb4ae26154526349aa813efb5921e54018a29b6cf097c00fe7794', 'post-master-renderer-review.json': 'fe6c9791cc3777bcff7a7f5ab36baf57d8007d18de0fea159e6d836fed64c522', 'prior-2136-apk-receipt.json': '8a3b692fb921c714eb6fd5c75d21d8c259e569c2c0951e888d18254571e00b9e', 'prior-2136-candidate-receipt.json': 'e7ba87baa3085cbaebd922aa20c245d57e8b44ae2b0bbaac95975f3b19f95a4b', 'prior-2136-resource-delta.json': '4e2bdde3af47de0c87ddc6086d5b282ede5fac2a97ee23a11c4fb6bb743fad18', 'prior-2136-spc-settings-incremental-exact-reproduction.json': '632b320d4353bb714ae2e2bf5f9d46a5df4e181b87c54a41aaecb13a39f6cbdf', 'prior-2137-actual-source-postimages.json': '25798e96c5535854fbc19af430ab62f4a39cf73f3eec3408e29a15dbf4869ac2', 'prior-2137-apk-receipt.json': 'b753bb2a29e95030e8ba86bf1bf646514761f62338472a6a5edd9340814e9214', 'prior-2137-baseline.prof': 'ded83f9695755ddbbab54cf11bbd7221613ade2eff6047ec37b01d97d2519c03', 'prior-2137-candidate-receipt.json': '026ecee4d1899e540a73739fabe66d0e0591aa22ef18011fb1dbb3d3c7bdbe86', 'prior-2137-derived-exact-dex.json': '95dc35ed9d72f50556c05c84286798787f8ba93ec694a8516d0f25f722fe33c0', 'prior-2137-derived-profile.txt': '70a77aba773a3125ed25a7f121c9ed5bfd3d6930e3bb3235f24920715d6fe56d', 'prior-2137-dex-receipt.json': '97cce4d08ea7ed2281b6e9d26706b5b219ecf4cdeb83922bf678c933975fb586', 'prior-2137-equivalence-report.json': '94a0cf2a0342cc370d59850b9271d93016622e02df12fc5963177c07c955f79d', 'prior-2137-incremental-root-actions.json': '30dd0a9fb44f6c6532af9eb2baf842eb06d358781187bf013b898465b24b0210', 'prior-2137-java-resource-proof.json': '867a032ec230247addff06e8fafccb40e71ad25e669015a504b9af051e4e014d', 'prior-2137-native-object-postimages.json': '3a86b28c2293a4913fb3fc04bb9943434fc9177165d467410349cf5266285f76', 'prior-2137-profgen-final.json': 'e80c369bd075da106e21f67b2df7858190ba8c5c9a7958c1107c1be43254e483', 'prior-2137-profile-roundtrip.json': 'ac95050454aa7117565a329601e8d55c268a09f95f3191e35bbe1919fe6de948', 'prior-2137-resource-delta.json': '64fbd7163ac2d5f88e1bdffb7df6c26ec7c45026977b8a6704105bd1841eda75', 'prior-2137-spc-settings-interim-scoped-reproduction.json': '63489da41f7413690790f6ba9b4702314118c8632251f7f2571b1bb2c1619ed1', 'prior-2140-apk-entry-inventory.json.gz': '0d1ce2db87915c6cd3c61f7f648684e710736e7eaa034b263bc88eaa4b1f21cb', 'prior-2140-apk-receipt.json': '646c2550781b8bd6981b8800c2b3010bfe7b0ac0cebcfdbed8baa4a066a33abb', 'prior-2140-art-final.json': '44d7749fa230a96c6e30d3f202bce1ef4f04ae6c025d5e07684cae128226d6be', 'prior-2140-candidate-receipt.json': 'fc815745f24d553120032f4d59240abdc9309670da1bd80409d2db73b1659d44', 'prior-2140-current-art/audit.tsv': 'd744f34c993fa4ce24aa593635613af7a26bc91792d329f8c741b97f88561a1b', 'prior-2140-current-art/baseline.prof': '0cd2d45345f3100bcc77b2c5e14f4cfcbcac814e2c623f2c51572ca228abf331', 'prior-2140-current-art/derived-exact-dex.json': '30da0ff3291eec192540784e2fa552ae68fddbcbb5ee946b1ad51ef7c78d8eda', 'prior-2140-current-art/derived-profile.txt': '70a77aba773a3125ed25a7f121c9ed5bfd3d6930e3bb3235f24920715d6fe56d', 'prior-2140-current-art/dex-receipt.json': 'a4a25033ac063a07e423f7015263a6132e10f9c06477580e22b36053467f1a37', 'prior-2140-current-art/equivalence-report.json': 'db8164836c87110842eed7a24cb4931cbcb6d7106cbf2e9718c28e98bb44a540', 'prior-2140-current-art/profgen-final.json': '15fa24a1b3ac2942d49ef4fd688cb3315ad857ae83e6022ab501aec03395be2b', 'prior-2140-current-art/profile-roundtrip.json': 'e101c957a91f5ef26260c27a70d6e00e36a25ba176edff58945b6c22c744521c', 'prior-2140-incremental.json': '7f9b5ec1804c978b9813ade6cfe32cdc6b20083859b79189ef9fa653efe8329b', 'profgen-final.json': '20a7210413e5839a4a1079e216b2ffc52de825ac30faf286fdde39f588fd37da', 'profgen-roundtrip.json': '1a9f2ae619b3bc45fd513e64186577d4efd827179bde933ef103a79055dd0b4c', 'repair-renderer.patch': 'c2f639c4197f1de22e2a9d0e54e1bc6f7ac75aa434ab46758f8efb0440221776', 'repair-source-hashes.json': '04173c1eb70ebf43ee087ff19db4c7b4f506c6f5b479f99c346c9ff565a9405a', 'replace_held_literal.py': '74391ed6c82e847bca4a666fccfb8faf4f099b93ebce651fb31a5ffef7bef251', 'reuse_2140_art.py': 'd168606ad33409712c37132ac06e720c94e65ca4d9c5d9da4db00dd443643099', 'reviewed-local-action-owners.json': 'ac6500c222aba91c2011978c5a9dca75d8e282c716ea6e77e567364f425b54d8', 'reviewed-local-output-bytes.json': 'f87835502dd1f8acfd6b7a3ab80c33664d14d90a37ed1a63069a71253b20451c', 'reviewed-unsigned-artifact-pins.json': '4f1757788e3884848e3bab6147f2d6c16337bdc3907e79178a1535f9bb97aec5', 'semantic-current/2152-host-picker-receipt.json': 'bd6d5b9fd98b56fe24444a79ad5de403f444f033ea700ee8c4c10152d8efb5c9', 'semantic-current/2152-preflight.json': '32a284715d1f401f6e1d8150a2014e24162c3f5bbbf9d637b5dbd8a763ee4f3e', 'semantic-current/2153-acquisition-result.json': '3c2421f26c73afee33ce11c9437a6ae408731836e3a0407a65cd34c7d1258bc5', 'semantic-current/2153-preflight.json': '5ee777e0a0814cfa8b8e1b18325c555ff359123ebdfd9081e88e1b98e451b992', 'semantic-current/2153-terminal-result.json': 'b74290d7f75e4a1698516dfbf5d53dcd09d6fa88ed92eef5cc2c0942fce8d238', 'semantic-current/2153-test-exits.json': '1b00a648328a0ca26bcbd80c90aa67e37db1cd37960854b4bc0a7db1ba5aa2a7', 'semantic-current/abi-closure.json': '4b943d29ad198293dee34c68f6c9429f1c4b2b72d07ee26aa093903488e4f1f7', 'semantic-current/actual-2150-source-postimages.json': '67e280fdccf665e9825fa226b7755b7ed5d6c0acdcd9a016a8029a564722611f', 'semantic-current/actual-native-owner-edges.json': '1f6b3571244b53f9a584be4b9d4f50adf4d07afe4ee65ae72deb335649a45107', 'semantic-current/actual-source-postimages.json': 'ac6d7297314f05b4cc68bbd0ed933c1bdce953e6dc4ea86f1cd198c710572e96', 'semantic-current/admit_genuine_native.py': 'b8fe3d623cd613a4166533ca5ec019f793d69958a04faff31b614668ddfa3697', 'semantic-current/admit_semantic_source.py': '109ee1132a53ae318b93f18c03a587d1faf19732e30160795e4581dd74772f99', 'semantic-current/dex-graph.json': '027793f19beb64706fb573ac94a2f8a6de1a2d7c88c838b4a062c980ae73ba39', 'semantic-current/direct-action-graph.json': 'a6e9f7386e82042d97e005b69f816d0433b6dfe014449591af10fa30b49a736c', 'semantic-current/generated-after.json': '13181c2f5cc8e9081441a4472fda6171e439b808b4ceae2fe1db1515eb26585c', 'semantic-current/header-roster.json': 'dd10e21d4e27efb7246a6cd7f83690a4a35cacb0d9fc0690a9b2498e88bdadfa', 'semantic-current/incremental-local-output-bytes.json': 'c37aee25c571417da3350b3af8609f4f38e404f9b4bec636ec32408f1affb8b2', 'semantic-current/master-root-actions.json': '306b09c598dc6da5b97f8f179801413fb3224d6128c2f6502666e8f61bd37dd9', 'semantic-current/native-actual-index.json': 'a84f8b3abe196c31aa86dcddca586987375470a2dbf22f96ae28b6a0d8bd847d', 'semantic-current/native-actual-raw-reduction.json': '88862d854c73999629764c3fb2e2b6ab40d036a6b8fdfd136a51bb0cbc75991b', 'semantic-current/native-object-postimages.json': '91e807dcbff56ac81479c3fc2cb2da7aac9c4f8300935993335c550d4e6e1f96', 'semantic-current/native-production-reachable.json': 'dd216c99ea52bc0ff1ee5721a0191b7df429c8e4a0c9f57629ca08fa1e143833', 'semantic-current/offline-native-reuse.json': 'dade0b24529d03d51e527e10353cb2d1d69c52acf06936d780f2bfcfbad34fde', 'semantic-current/post-master-renderer-js.js': '30023210957a6d2d77dbae7c37072d6221e75e0bef455ca21d03578381cde365', 'semantic-current/prior-2150-apk-entry-inventory.json.gz': '2dc115c2923a86c352680269c6dcd19c5c8137156400d588a25bb0f112adb05d', 'semantic-current/prior-2150-apk-receipt.json': 'c06f9f11b6d61ef0ca6bb66f43231d6163a73046a943e3e8b16cf72fdb7200d9', 'semantic-current/prior-2150-art-final.json': 'caf73e47c2f545d9cdde95aeae355a21208f4328e0cd7d8e86cbf9b9f6f7db6d', 'semantic-current/prior-2150-candidate-receipt.json': '4567b85f41461969c84e7c134e2e4cf907d26f3e99f5e0187e33442ca8e517a6', 'semantic-current/prior-2150-dex-export-receipt.json': '7f68691942715bb8495c5095d65fd1935ae75e3d22e87e9b682e9c7c13a99d68', 'semantic-current/prior-2150-final-source-postimages.json': '0d0512a728d8e2b70f06e24669ef565b17df93c29315588f9a27722d0ebf9d22', 'semantic-current/prior-2150-generated-after.json': '13181c2f5cc8e9081441a4472fda6171e439b808b4ceae2fe1db1515eb26585c', 'semantic-current/prior-2150-incremental-local-output-bytes.json': 'c37aee25c571417da3350b3af8609f4f38e404f9b4bec636ec32408f1affb8b2', 'semantic-current/prior-2150-incremental-root-actions.json': 'ad7cef57de6cc05efbe8711ef73c45656af2a99c921f5ba35362e95645d057f4', 'semantic-current/prior-2150-incremental.json': 'cd4c93ea7bd83019316d1d4576e21c3e9133fceded7b14642ff1c38421bf04d4', 'semantic-current/prior-2150-independent-final-verification.json': '686fb6da3e0f604c269627e39572b458a359a79455b843221c7a7fd092174ed1', 'semantic-current/prior-2150-native-object-postimages.json': '7cb4ee6c96967111aa413e41ca1088e57d15250f99b30c2abfecc081b8580619', 'semantic-current/prior-2150-source-postimages.json': '67e280fdccf665e9825fa226b7755b7ed5d6c0acdcd9a016a8029a564722611f', 'semantic-current/remote-audits.json': '5c3041f8dbfe545603fc865ce60575ead72fe589024500eadec782895b1d7ba3', 'semantic-current/reviewed-local-action-owners.json': '740267a6f6813fbd58d03d7ffa5be7bf53753ef0fdabec1ee9a39c3b927c6734', 'semantic-current/semantic-actual-mandatory-delta.json': '0691258d9167df21360be274f632855d07ec822d95efb812eeccaa3808c4b3c5', 'semantic-current/semantic-picker.patch': '6b6af25a2056ba282a9ef1e7ccc1fbeb4c4c01600cc92ac37be3f0604c076a50', 'semantic-current/semantic-source-admission.json': '66c8ffe1ffef64bc4a42e297880a2abf26ff3e391c24e3422a136d17695c6ad5', 'semantic-current/shared-jni-outputs.json': '67684357e10f99099987f81d415292cc1204f56f77c359e9bbb206da823f4a4a', 'semantic-current/spc-semantic-native-only-proof.json': '53117bf39265f12a19d63998a4fc9b608b2cf58bca82fab14bf750a2c991ded4', 'semantic-current/verify_prior_and_hosts.py': 'c4c2b3560c545c7123b78cfb8b914ea421ab92dcf5c4922d8d856e0a3d363a6a', 'signed_stage.py': 'd22e3a25d511d501d926c2c647870b3754a4edb6d91ac81788f3ddcae71c211c', 'unsigned-proof.json': 'b1ee51ed2199e8ed7f0f89b7a08a1b18a5767b07022412258e29b57ae256598b', 'verify_resource_delta.py': 'dbcc3fb1da1e994c96296aed6efd8ce75dda3b53f5334b0423efb596dd469824'}
REMOTE_PIN='935073af8fba037d454cc5579a2a4d00f5c612478972299259d724277ca8f7c8'
SOURCE_COMPAT_PIN='6e638131fdccf5317e031d15cf007399a66338a1c396df97640e4c83d4cbdd30'
EXPORTER_PIN='fcda12d06295db5a25d73df7a715a214ccbd0e443860f9575d1b20c7b1b6fb2c'
SIGNED_PINS.update({'generic-current/capture_current_r8.py': 'b3c8bcaf93bbbf8daafb52529655130bc7567412b612cfe5959ea4601f197402', 'generic-current/cumulative_java_checkpoint.py': '62d5dfdbd807ccbdef7f52b9b996607065c8873dd49f047661a8c140ab2fcbf0', 'generic-current/validate_current_java.py': '84db2e6cfe28812421d830adb7fd8b5a734d7b256e79d236c31e7c253449feac', 'generic-current/java_retention_worker.py': 'c3ade4c16f617ec3e54e0374c736f0d7a79003fe9e9c25c3d235ee33379e495f', 'generic-current/pre_about_stage.py': '245b6d3be5b25ee313b9fd279a577a5092c5dfff2c086400f3a8082aa2c35a25', 'master_signed_stage.py': '8940644e353a77548cd7f4ec5f0ae9865f563e265a44ed205e2226b964311fc9'})
PROFGEN_PIN='a7816817e7099c516dfe6830f8fb16112c08664d3fa7970151c40cae4d46592f'
RESOLVER_PIN='567828ce7ec713c0c3bb37574e67e33657a54840266835094284511dde751d06'
BACKEND_SOURCE_SHA='51f1fb45513ae50f988109b255256efe61bfe2cd8810a202a6ad0a5709a19238'
WORKER_IMAGE='docker://gcr.io/chops-public-images-prod/rbe/siso-chromium/linux@sha256:2ab815965d0886100cec5495c53757698d7c73fa21b344b42ff182234391e47a'
TARGET='libchrome.so'
UNSTRIPPED='lib.unstripped/libchrome.so'
MAX_JOURNAL_BYTES=512*1024**2
MAX_COMPRESSED_JOURNAL_BYTES=128*1024**2
OBJ=re.compile(r"obj/[A-Za-z0-9_./+-]+\.o\Z")

SIGNED_PINS.update({'combined-full-ui/derive_full_ui_art.py': 'a914bdce26e272b3f1989ad2aa23e8ce6724fef0f601fcfbf636fa0dd24924f7', 'combined-full-ui/combined_ui_admission.py': 'fa40bf4d3c1d3233fce601028dab39a972428eb97fc5c4af95e9e372adae72a0', 'combined-full-ui/expected-combined-source-postimages.json': 'e644a76b2e920f246bf6d9a5a9e3c64813057987c9f6adc6d75a03540c464338', 'combined-full-ui/apply_full_ui.py': '28c905da4b18a6dd1738325ec93308a64368df0690e901e79d0c4570ebb8c06d', 'combined-full-ui/native_starter_admission.py': '3fb5bedcca66d30bdc37a47adca207193cfe264337b09efd6eee33a0e7c8f7df', 'combined-full-ui/derive_full_ui_wrapper.py': '03856faa00d8586f157ad24a72a8598b35dc5203e8453171d22b2d6955c976fc', 'next-ui/next_ui_gate.py': '249093f289b69d36bcda4bfdee1e2b14f5325b28bbceae3d21ed1663da8b7d71', 'next-ui/next-ui-source-manifest.json': '83f7c7cffd4c9d40c903d08d1a9bf6e59387cbfd54b0b2fdf91ecba3992c15ba', 'next-ui/next-ui.patch': '1766da81c0057ea862edafc9e4725365cc716e519ab6c4fae511082b184c8411', 'fast-ui/actual-2179-selected-owner-evidence.json': 'c7e11eb81be7eb4417d510c99f83288d00c8413404cc58240f37b8fb6c41b57d', 'fast-ui/prior-2150-incremental-root-actions.json': 'ad7cef57de6cc05efbe8711ef73c45656af2a99c921f5ba35362e95645d057f4', 'fast-ui/fast_ui_gate.py': '9da9bca4d8d6bb86a192477a734708190b5b2b4b3b77a8b9d3e3f8386e2b5b7f', 'fast-ui/prior-2150-incremental-local-output-bytes.json': 'c37aee25c571417da3350b3af8609f4f38e404f9b4bec636ec32408f1affb8b2', 'fast-ui/prior-2150-native-object-postimages.json': '7cb4ee6c96967111aa413e41ca1088e57d15250f99b30c2abfecc081b8580619', 'fast-ui/prior-2150-generated-after.json': '13181c2f5cc8e9081441a4472fda6171e439b808b4ceae2fe1db1515eb26585c', 'fast-ui/derive_fast_ui_wrapper.py': '914dfb91713eb87d0c5fd7a747860a774213da20ec31f4bdb42205689701389a', 'fast-ui/derive_fast_ui_art.py': '5abc859f5d1ba42fb08ba24080d7edc793d4ca855c39b5615b9c5a18d0259712', 'fast-ui/changed-source-resource-symbols.json': 'c3379a76e6bc56f9fe92cfa43539b7726a983199851c0b2fa8acabc99035fe37', 'fast-ui/prior-2150-apk-entry-inventory.json.gz': '2dc115c2923a86c352680269c6dcd19c5c8137156400d588a25bb0f112adb05d', 'fast-ui/prior-2150-source-postimages.json': '67e280fdccf665e9825fa226b7755b7ed5d6c0acdcd9a016a8029a564722611f', 'fast-ui/prior-2150-apk-receipt.json': 'c06f9f11b6d61ef0ca6bb66f43231d6163a73046a943e3e8b16cf72fdb7200d9', 'fast-ui/fast-confident-ui.patch': '22477a864d6a1e52380c23badd2f2e98de914152bff78a263ba386c3f78e819f', 'fast-ui/prior-2150-incremental.json': 'cd4c93ea7bd83019316d1d4576e21c3e9133fceded7b14642ff1c38421bf04d4', 'fast-ui/manifest.json': '89d0c4793d8c2c46856106071c001100f6bc1bd6b1bc04da6d373b3da1f6c3c7', 'fast-ui/prior-2150-independent-final-verification.json': '686fb6da3e0f604c269627e39572b458a359a79455b843221c7a7fd092174ed1', 'combined-full-ui/starter-input/starter-defaults.json': '34f6b11881965c4a6322e4ffe0a7bceebb62b19656f5165e290278156430605b', 'combined-full-ui/starter-input/starter-source-admission.json': '8e5faf94064748e97ba28db4d95768d2e1e2e9de3a5791a7e61f52d6e767a089', 'combined-full-ui/starter-input/manifest.json': 'b23a6594b9a28a5686b8dc261d43b4c0d83c8d9237712450d46d18b23de88f44', 'combined-full-ui/starter-input/starter15.patch': '6bade357069779303cd8f8aa7d8e5be4f5e169bd4c2b14e70a4879367bf698c4', 'next-ui/prior-2190/master-incremental-reproduction.json': '8e899f85f9b1461f13c85839ce9362069a0451370cf6fef2713b7e17293e4a84', 'next-ui/prior-2190/apk-receipt.json': '16a424f457e399c49e8d5e1099ed6920d72f8be85486e840d6b2f5594e71685d', 'next-ui/prior-2190/final-actual-source-postimages.json': '5c1f33a17d2d59e38f483dc6b6eb951e20b96b5307d7d0e59341282a31a7a4c7', 'next-ui/prior-2190/candidate-receipt.json': 'cb9ae1a2b7a5c6712ff445189c56621bdca6d5aac4c876b20c24df56c48cac93', 'next-ui/prior-2190/actual-source-postimages.json': '5901cbb03a185adb3d4c57b5ffb1c559ebe22c20d8c6087db8a43a54912645e6', 'next-ui/prior-2190/generated-after.json': '13181c2f5cc8e9081441a4472fda6171e439b808b4ceae2fe1db1515eb26585c', 'next-ui/prior-2190/native-object-postimages.json': '7cb4ee6c96967111aa413e41ca1088e57d15250f99b30c2abfecc081b8580619', 'next-ui/prior-2190/resource-delta.json': '367d4469c3efbbc7b74a9cfbc3507eebc5504d102688506cb7ce75fe00aa99fa', 'next-ui/prior-2190/incremental-local-output-bytes.json': 'c37aee25c571417da3350b3af8609f4f38e404f9b4bec636ec32408f1affb8b2', 'next-ui/prior-2190/incremental-root-actions.json': '6c63859bb8a1f9bc05770ead9af098f6d8fa659ece06d15280dccc2f793b8b29'})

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
                if row.get("no_exec") is True:continue
                b.need(remote or hit,"local noncached C/C++ or link action forbidden")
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

def zero_action_reuse(src,out,native_hash,object_hashes,apk_before,args_before,sealed_out,*,log_name="offline-native-dryrun.log"):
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
        b.need(log_name in ("offline-native-dryrun.log","pre-stock-offline-native-dryrun.log"),"wrong exact zero-action log name");log=REPORT/log_name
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
    rows={**b.js(HERE/'spc-settings-combined-hashes.json'),**b.js(HERE/'spc-settings-signed-data/master-source-hashes.json')}
    jnames={n for n in rows if n.endswith('.java')};rnames={n for n in rows if n.endswith('.xml')}
    b.need(len(jnames)==10 and len(rnames)==9,'wrong Java/resource source counts')
    b.need(all(jr['inputs'].count('//'+n)==1 for n in jnames) and all(rs['sources'].count('//'+n)==1 for n in rnames),'actual Java/resource actions omit reviewed input')
    manifests={'chrome_java.sources':jnames,'chrome_app_java_resources.res.sources':rnames}
    mproof={}
    for name,required in manifests.items():
        p=b.safe(out,'gen/chrome/android/'+name);paths={(out/x).resolve() for x in p.read_text().splitlines()}
        b.need({(src/n).resolve() for n in required}<=paths,'actual action manifest missing reviewed sources')
        mproof[name]=b.sha(p);shutil.copyfile(p,art/name)
    jni=single(ds[JNI],JNI)
    jsrc='//chrome/android/java/src/org/chromium/chrome/browser/settings/RawsProtectionCopy.java'
    master_jni='//chrome/android/java/src/org/chromium/chrome/browser/settings/RawSAdRuleBackupSettings.java'
    b.need(jni['type']=='action' and all(n in jni.get('sources',[])+jni.get('inputs',[]) for n in (jsrc,master_jni)),'exact JNI action missing reviewed Java sources')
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
    master_header={n for n in jni.get('outputs',[]) if n.endswith('RawSAdRuleBackupSettings_jni.h')}
    b.need(len(master_header)==1,'missing actual generated master JNI backup header')
    generated|=genjni|master_header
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
      'manifest_sha256':mproof,'generated':sorted(generated),'jni_header':next(iter(genjni)),'master_jni_header':next(iter(master_header)),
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
    b.need(b'ResetSpcMaster' in logical_file(src,out,graph['master_jni_header']).read_bytes(),'generated master JNI method missing')
    # JNI Zero may represent methods through a generated multiplexing class or
    # per-class source. Read actual generated srcjar contents, not inferred names.
    found=set()
    for n in graph['jni_srcjars']:
      with zipfile.ZipFile(logical_file(src,out,n)) as z:
        for f in z.namelist():
          if f.endswith('.java'):
            raw=z.read(f)
            for marker in (b'pageCleanupState',b'setPageCleanupEnabled',b'resetSpcMaster'):
              if marker in raw:found.add(marker)
    b.need(found=={b'pageCleanupState',b'setPageCleanupEnabled',b'resetSpcMaster'},'generated Java JNI bridge missing reviewed methods')
    return {'compiled_class_names':sorted(expected_classes),'resource_symbols':sorted([list(x) for x in expected]),'java_jar_sha256':b.sha(java),'resource_zip_sha256':b.sha(res),'resource_info_sha256':b.sha(res.with_name(res.name+'.info')),'r_text_sha256':b.sha(rtxt)}

def export_final_dex(src,out,graph,exporter,env,head,source_sha,original_apk):
    jars=[exporter.safe(out,n) for n in graph['jar_paths']]
    mapping=exporter.safe(out,graph['mapping_path'])
    b.need(mapping.is_file() and mapping.stat().st_size<=256*1024**2,'missing bounded R8 mapping')
    m=mapping.read_bytes();b.need(re.search(rb'(?m)^\S+ -> \S+:$',m),'invalid R8 mapping')
    b.need(b'org.chromium.chrome.browser.settings.RawsProtectionCopy' in m and b'pageCleanupState' in m and b'setPageCleanupEnabled' in m and b'resetSpcMaster' in m,'R8 mapping missing reviewed bridge/class methods')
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

LOCAL_EXPECTED={'gen/chrome/android/chrome_jni_headers.srcjar': {'action': '__chrome_android_chrome_jni_headers__action___build_toolchain_android_android_clang_arm64__rule', 'actual_output_count': 429, 'actual_output_roster_sha256': 'f25a5588f6354e0686d421dda7417fd85d506af3e0a78ee03b91a52ae7706647', 'actual_previous_step_id': 'a6c22150-7d0b-4de0-9dcd-55bdbb764030', 'cmdhash': 'Sqnn3XvEgSVNGeElvcLlDCtPqx8jwktXJEJmps58daQ=', 'gn_target': 'chrome/android:chrome_jni_headers__action', 'rule': None}, 'gen/chrome/android/chrome_jni_headers_placeholder.srcjar': {'action': '__chrome_android_chrome_jni_headers__action___build_toolchain_android_android_clang_arm64__rule', 'actual_output_count': 429, 'actual_output_roster_sha256': 'f25a5588f6354e0686d421dda7417fd85d506af3e0a78ee03b91a52ae7706647', 'actual_previous_step_id': 'a6c22150-7d0b-4de0-9dcd-55bdbb764030', 'cmdhash': 'Sqnn3XvEgSVNGeElvcLlDCtPqx8jwktXJEJmps58daQ=', 'gn_target': 'chrome/android:chrome_jni_headers__action', 'rule': None}, 'gen/chrome/android/libchrome__jni_registration.srcjar': {'action': '__chrome_android_libchrome__jni_registration___build_toolchain_android_android_clang_arm64__rule', 'actual_output_count': 2, 'actual_output_roster_sha256': 'd9f6945f85d91f8880f79028a3565c62b15cf01b6e24df3f30c8b664d7042d27', 'actual_previous_step_id': '8366afa2-f585-4a32-8c4f-525eec180167', 'cmdhash': 'w7UrloxRYIR0eik01Pw4WA/6L9T4rq5GEUrpxRxvljY=', 'gn_target': 'chrome/android:libchrome__jni_registration', 'rule': None}, 'gen/jni_headers/chrome/android/chrome_jni_headers/RawsProtectionCopy_jni.h': {'action': '__chrome_android_chrome_jni_headers__action___build_toolchain_android_android_clang_arm64__rule', 'actual_output_count': 429, 'actual_output_roster_sha256': 'f25a5588f6354e0686d421dda7417fd85d506af3e0a78ee03b91a52ae7706647', 'actual_previous_step_id': 'a6c22150-7d0b-4de0-9dcd-55bdbb764030', 'cmdhash': 'Sqnn3XvEgSVNGeElvcLlDCtPqx8jwktXJEJmps58daQ=', 'gn_target': 'chrome/android:chrome_jni_headers__action', 'rule': None}, 'gen/jni_headers/chrome/android/libchrome__jni_registration.cc': {'action': '__chrome_android_libchrome__jni_registration___build_toolchain_android_android_clang_arm64__rule', 'actual_output_count': 2, 'actual_output_roster_sha256': 'd9f6945f85d91f8880f79028a3565c62b15cf01b6e24df3f30c8b664d7042d27', 'actual_previous_step_id': '8366afa2-f585-4a32-8c4f-525eec180167', 'cmdhash': 'w7UrloxRYIR0eik01Pw4WA/6L9T4rq5GEUrpxRxvljY=', 'gn_target': 'chrome/android:libchrome__jni_registration', 'rule': None}, 'obj/buildtools/third_party/libunwind/libunwind/UnwindRegistersRestore.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '1d575a916a52bf0ed689fd2437d1729bac5dace556e7ed5a9a7fa44f8856b8d7', 'actual_previous_step_id': '84e33c62-d088-4ae8-bdae-5a14260e9c28', 'cmdhash': 'P2Bs3mJEsu56iPXkfxELXtsJWU6b4w8bXm5HofvOfPg=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/buildtools/third_party/libunwind/libunwind/UnwindRegistersSave.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '6cfd1c2171a929207035aca69eb6a9261d4399cc6f4456f470732be9a73a1b00', 'actual_previous_step_id': '6a4ae52d-6578-4167-8de5-950afb391f4e', 'cmdhash': 'iW2VqFMSFQ4cNpvb5N4C4yNWrHMcUWMW3sl108U0+Tg=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/aes-gcm-avx2-x86_64-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '9bfeb329625b42c98f53fb5c53d620b2a52d082952b2d6e92ac3de0089415e0c', 'actual_previous_step_id': 'f342131d-5e84-4fa1-a23d-6f2045febd23', 'cmdhash': 'A9kGIW/cj5rYEeFVjuHavWBwQaVjrO8/HfuY+JnbQiE=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/aes-gcm-avx2-x86_64-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '259554e790009ea97ebbb4d770849ecbd3e87136ffe628894437fd6a7505366d', 'actual_previous_step_id': '1198f4e3-e172-43d4-aa6e-f1cd176db777', 'cmdhash': 'RheGSrEtZj8HT789yj+y/P1oHOTCSuSTmzSG0zRBeVc=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/aes-gcm-avx512-x86_64-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '8bfb8d84442d3387728aa5aa175cdcf96da7ebe3d2cd128c8ff051297152c2de', 'actual_previous_step_id': 'f739af0f-ae67-42e9-819c-67474f15a114', 'cmdhash': 'PuTcA4whvRMyJyI8UHfSMM5B0sT5aKrniVBqeNt3gCQ=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/aes-gcm-avx512-x86_64-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '6cf2d6ec064606cc78acda66360c1021015f38b4f74c7e1fab84a66122b32fd9', 'actual_previous_step_id': '9563dda3-1340-4dd8-96c3-259bd7d536fa', 'cmdhash': 'GMO8CPx9Q0qXHUQbMu11t2vF7slnpLv1TVhff8X4748=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/aes128gcmsiv-x86_64-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'b4acc6947e8863c272422ea06da924969bc9c470b4022d24a6b1a8f413358791', 'actual_previous_step_id': 'c92450ae-4e8c-4f87-8e6f-0174b5d9b80d', 'cmdhash': 'br/V11LvQ6s8UyYSxWYeFFfk/sHCGZfsn8KFyIvEXq0=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/aes128gcmsiv-x86_64-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'd6009ab3d169c8731c0ef1f5c8acbf2183eba2b0b1afa6ebc7bbc384e6dcef57', 'actual_previous_step_id': '5fa3010d-5f89-4b1b-a4a9-e01cb74d47e7', 'cmdhash': '+IjTR/07OLTQpyZXlcPekuCWMwF17EpaT8PN3ahUVcg=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/aesni-gcm-x86_64-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '7f40490eaeaf61285304850f43f4609aea2a5955209f0c3a765cf97cfa33b98d', 'actual_previous_step_id': '3359f5d3-0780-4b29-bd05-63eed4e228ae', 'cmdhash': '+znAIt9czjYfmuMfV9AGqxLEK3nYXPg+SaZUnJt0Ikk=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/aesni-gcm-x86_64-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '01be8ca7e9105d94c9b6bee0d110d9c057bed90145b049c801c48c16411dc8ca', 'actual_previous_step_id': '43ebffc3-23a1-4163-87b1-319139e4f3d2', 'cmdhash': 'V1k0HBuiZQsa0k/CGCkfubazcDYB83E4W0yjcczrtqI=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/aesni-x86-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '58ce98268b8329e0a5d62dab742954dfe07086acd2151a348d7b109e448cc8b3', 'actual_previous_step_id': 'dd08ba4d-6d57-4458-b847-269d96fb4854', 'cmdhash': 'z22gGOZ78PIzHZBi+8woCpGBE7tjj/EVJ20azwfu5N4=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/aesni-x86-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '018b8a066e0dc1c266fcc7a2574bd619ed99d210c0760b2416ef762e243be1b6', 'actual_previous_step_id': '7b172345-a3f3-4794-8ef3-d21bd5f8c11e', 'cmdhash': 'HEVdA138oqgk6jib6DCTeblMPxKeOceUxqEl9mrWEHk=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/aesni-x86_64-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '94cc55720c604dd7a54fb5581d74dc4739297873107bbaea39b72ffc0fa90b8e', 'actual_previous_step_id': 'ce2af972-ae65-426c-8c66-c42a23789287', 'cmdhash': 'NeGFGBekl6hWuaX1NcwXpDoiXp72MQB/SIs2iPqggOo=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/aesni-x86_64-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '5c4f52ffd1ef9ec0aaba234c8d8ff4c183f8c8e857c3f37a95ee55dbd9339047', 'actual_previous_step_id': '229b30be-4cbb-40ac-a0ea-2c131ba4ca33', 'cmdhash': 't7IEvm9/g2wGQJ0IdOjqdZuwIsTvFPU0j6YqlFBPTCg=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/aesv8-armv7-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '73cf42cc2738fe1e1188900c0aae79cf285838ed2ecebc20d79cfb266941188b', 'actual_previous_step_id': '82d0fc1d-7e2b-430a-810b-2b0f3944dd40', 'cmdhash': 'jRq7cQbnMVhkO6tRqvdf+CyFNs6HZOXzc8kSLJ+WFRM=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/aesv8-armv8-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'eac69dc638b7cbb1223c96647680dd4ff602ddfb5d21c4dedbf2ef20ad396b1b', 'actual_previous_step_id': '514c68b5-7351-4e1c-a1ce-bc6bbf9c84bf', 'cmdhash': 'XgB81tTQK/AZp/1Ly66DAsKQu9Mjc+0pCG9PGdow7To=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/aesv8-armv8-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'a08af9cf2af262efb9034f3243d2f820d9cfab12a1d5d3ed2f5e7dde82e9de23', 'actual_previous_step_id': '60c3de16-d40b-4fbe-a024-c3fc7a0f3b24', 'cmdhash': 'h2b+fEpr/PykW4rmdUxYALwmHi/FLnKU7DA5jNNiRZM=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/aesv8-armv8-win.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '47ece4538ee8a233ad8e307676b834b124b0f3f62c1cbb0407af0b7b3c346a68', 'actual_previous_step_id': 'a86295c5-06bf-4388-add9-40371aa2f7e1', 'cmdhash': 'gJeEcsQgyvwMJRF3fCR504gSa99SWjBTeYtX5BKt1lQ=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/aesv8-gcm-armv8-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'ce911b6c1091b0a6239efd59e10e1aaf6be22515320d05865bebdb5d95b82965', 'actual_previous_step_id': '7a578bfe-f293-45c1-a035-c05700c40854', 'cmdhash': 'KHlBaTonh8QdrUDWCX0Zp4QyAXbEbBYV34oT+rgcfL0=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/aesv8-gcm-armv8-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '3c75f75e496b48addbbf31c998f737a1e152eb7cd7541c4b65b0eb8ce624abcb', 'actual_previous_step_id': 'fdce777a-6bd6-4147-b4f2-9c2e4b92b448', 'cmdhash': 'csh67ABiu66ZIcCg2A4uNXPTBr/TXQbOOYsNHcXCmzE=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/aesv8-gcm-armv8-win.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '1ac5aea830f0df110331f442e1b2e6e09f3c0193a87016dedfe20455878b2e14', 'actual_previous_step_id': 'b0e3f70f-5fdc-4235-8d65-a8305b34a2ce', 'cmdhash': 'qDtfSkPrKNPRV38enEb+XK27TzSZSfDACEJ3UMgHhcw=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/armv4-mont-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'd45b25c55aa20b1398abaee66dc45bee732ef6adbab2859df8992b614b359d05', 'actual_previous_step_id': '76d19dcb-b6fe-4345-95f1-dc86c75d4adc', 'cmdhash': 'Iqdrj+NUWLkFJteJ3ie4wvj52mYeLdD7jBtSBdQaK7M=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/armv8-mont-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'bb70b8598767da2d97669cf4234b2433ab072878bf83a258ff6eb0b61e5544b9', 'actual_previous_step_id': '5d0c20ec-9132-415b-b1ec-e20bc3794d1e', 'cmdhash': 'a8kWNjXYY4MBvWOoNxtercB03hEeKoe2v0iGHvVowUo=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/armv8-mont-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'd6c62edd6888dd572df2d3ba26b8ef192ba44739b38bbacfa8ce954345e8c805', 'actual_previous_step_id': '29f909f0-f232-423a-bb50-a46e77906581', 'cmdhash': 'yd+3oiyjU1K+Xv5tHjrjUVewJKyn0qWPVlz4hlEZL9E=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/armv8-mont-win.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'ff52816dec25b930ffb732055bd89200b12a5e66e7229ebc2d89a6554644a252', 'actual_previous_step_id': 'b8d2c823-4b33-4909-b9a4-17a55c964e8f', 'cmdhash': 'Sz9bbvxzv4gk3QyC/Tx1GXEAXDbUu7INo6ZeiJfzDQM=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/bn-586-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '6405c217fef9807e3a1e3e4a18887b19012de267a0f3fabfcd4780053ad0de55', 'actual_previous_step_id': '2c928db2-fd37-46aa-b528-ad8793c20f62', 'cmdhash': '6lb8nS7VfgNGKtcmrDz+yXmn9B6+eYhFc9sjgmzZTWQ=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/bn-586-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'd3d23f0107c0fef76225cc5e6acd3b51390546fa5a0d7ae569588ca5d1df0212', 'actual_previous_step_id': '89df0a9a-6e3e-4d69-9971-3efe7b34c319', 'cmdhash': 'srVmgHEibR4mu2uOphFgzhenAiUvKoBz0aesVmS3zLU=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/bn-armv8-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'a9e575915bb8b61f2321b7702079d2de7cb65b37f6179155a0bf4ee9d92c2476', 'actual_previous_step_id': '792d90b6-adbe-4487-91cb-687b33accd50', 'cmdhash': 'd5F0cUcMWjGfPWMJkxip0ZUD5YKWWMqUyrpUTQ03Tk8=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/bn-armv8-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '08eec7fa1899bc14a0f50e14cb79b024b0ccef0a3147d747174088bbed4f5010', 'actual_previous_step_id': 'cb3750ae-7df2-4a28-ac01-7aa8fb25e5a1', 'cmdhash': 'PawQpfbjudk64UGANskT956TN63mS2fbm9E9gkNMmBw=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/bn-armv8-win.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '3574c0dfbb170415b93d822392121efc63082d6977ca5110d50c1300e7c07905', 'actual_previous_step_id': '24ddcdf0-308c-4a7a-ae6a-973d59ecd103', 'cmdhash': '0WQaYYPr/n5REHzbl8Z5TARLIxSD0jXmw5QEdE7Ng2Q=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/bsaes-armv7-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'aea6d725f9358e2b58d3256941d29c98be8e25cc8f270770c4a501ec1bb66d78', 'actual_previous_step_id': 'd0e8ce67-b40f-4077-b209-b774c98966ee', 'cmdhash': 'UVcqBOjcXKtUFZ33oeMt5H2cYfhRK5pabZ3Vj55vUBA=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/chacha-armv4-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '1f53296eef0676d57565d6f96b65088d0868755e160ecc16a30dc8caad14c6ad', 'actual_previous_step_id': 'fcccc985-3716-4678-b769-451e98d127e9', 'cmdhash': 'lg4ltkiIWzdTXAlinxw7/4YgXI8ttcc9fQ7uKO8SgZw=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/chacha-armv8-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'da349a33985629b8bb8fd16a5c4f2f7714e44e097b5c39f4719a7c723683952f', 'actual_previous_step_id': '7e7616da-0e53-4932-8369-3e0f00fed85f', 'cmdhash': '4eaXRovPijgUk0T5f75Vi9SxKDgNoaoV3q4GPdBn+e4=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/chacha-armv8-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '65c6985190905b8af0be2881c978b9debc25994d13911682de8ba72fb633fe9c', 'actual_previous_step_id': 'de3734ee-4957-4939-8e97-7c6c35991f29', 'cmdhash': 'mXS40MvtEAbs7IBaoq3Aj+iVbIt4U+Tmg5EKpHLHKeI=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/chacha-armv8-win.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '3e5f3d10ae73c91c5d7819700e8ec9a97d869b120e6ac4cdd77b76f5cbcc2409', 'actual_previous_step_id': 'ca0622b9-0c1e-4a7b-8ebc-41dabfe32134', 'cmdhash': 'qSsr1aWC3ipK7swwI+ecJYz45ctv/bg0Xqf4mMS0udo=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/chacha-x86-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '771e1b8b74565d2190cd1cca00a1716cbfa1455da31592829ab3521bad9309e7', 'actual_previous_step_id': 'e825f669-f4bc-47bc-978a-e3162a3e4a0a', 'cmdhash': 'tVB0ad1ny6441jhL6CVG71xpNjt2G+PF6cxkTqkwEH4=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/chacha-x86-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '8089a3b780c832b5d602b4b5df26d6c91b02f1f853f3be404b94816398816bd6', 'actual_previous_step_id': '8eccaa77-0ad4-4a78-b821-2b54cc30f7e7', 'cmdhash': 'HHhTOr/tOoDMV0EDcWjoZ0Y3vzyuct+n6GwwimzAZCw=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/chacha-x86_64-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '9143457f1b42256994ee61365e5f8644ac1a81d7ffca8926cb076902bbf84b4b', 'actual_previous_step_id': '35f67ef1-5585-4ffc-a11b-72e9d04d6a48', 'cmdhash': 'PsGcege80Y/FLEhlsAgvdMubjmFKH/hnrHKa6Zw4e+4=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/chacha-x86_64-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'b9ae9f7b390d35f79fd71a9075101347369f2ca399ffb2de5cf0fe01d18b88b7', 'actual_previous_step_id': '43be1298-ad3c-4bb6-9d68-de7b9da6fe53', 'cmdhash': '+GTXYBHLYf5DLgPjqV0OAH4CdLkhbO6wlijzU7N7eEI=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/chacha20_poly1305_armv8-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '26942365aa50d39a622f566b652e606f53be61ebbd3aa6de355d720e10099752', 'actual_previous_step_id': 'b2ec04ea-6c98-43f8-85ba-9e38f40b3a0b', 'cmdhash': '/eh2iixu+Ps9JqYNAGptefJvH/+05hHdktHOh2iQirQ=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/chacha20_poly1305_armv8-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '80e490870af59c23aaccb24a8a554182be5d6a1a1a42e511c87b197a75d823ef', 'actual_previous_step_id': 'deedcee5-9b1c-4431-833e-2a53ccd2f244', 'cmdhash': 'VjibO1AEDwqM4+vaq20vg+wEE/bmzEzswn9iRIRVvVA=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/chacha20_poly1305_armv8-win.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '76a820cfdf46c8314f5fbf1a9634c810c2a33537895fa11b56efbd01fec6db06', 'actual_previous_step_id': '173c80a6-0acf-4f9f-99e9-774db3d1a072', 'cmdhash': '6ppjssKeZj1HI90n3BzHx1OU5CcJuwdNiSaT2+K3ojE=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/chacha20_poly1305_x86_64-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'f30087d67aa00345e70b79b8e0fb02641ec0203a2107fb3e9f77e5018881a3d0', 'actual_previous_step_id': '7ce1507b-da1b-4457-9e66-4814980becd4', 'cmdhash': 'G60JarxmaTttoy5lN2Bp2R0Ml65MC/UG/Htrd2KgieA=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/chacha20_poly1305_x86_64-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '02d5dbaa496b4ffcc3996417d052726d839a1c2f9a5aa919cbb004b0e7fafb55', 'actual_previous_step_id': '99b4ff2f-86d5-4744-83a1-2b90dfc0174a', 'cmdhash': 'Z1V6rdRvY0u95yQqmszdgRXMfEvVkbFob1P3HfSydPQ=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/co-586-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '78196948c882ce21ccc080fbe2fc311cc4a2a8dedebe36c1ee55a309f334c9b5', 'actual_previous_step_id': 'c0c0844b-9868-417d-91c1-b62f78b43e89', 'cmdhash': 'qCAOp9BchaRP6dvLfdyg89xrVJtXYxV9uSqYps+m7b8=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/co-586-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '21fb6697991ffc1744a7ed3afdde75871ae23a0c790852370e1d10360c37bf6a', 'actual_previous_step_id': '921d6d28-9406-4163-83ae-4df01efc6647', 'cmdhash': 'L1yqdF5KTblLwsOTjL67p+0taqucdisahMFeOQPymrk=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/fiat_curve25519_adx_mul.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '31ed3455ed74e581d82ce9324b6963c4f5017058e7eb23e9d24f0ca6f9871aa3', 'actual_previous_step_id': 'a87fbcab-9a14-478e-8936-94594f829712', 'cmdhash': 'YMKTZAwPp/OvGzU64BiuZ29hbITLOYxc4wJVm0W5uws=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/fiat_curve25519_adx_square.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '34c7065d631db707c7413dfabc18a269e3569a9e6da61466d031136bd63ec5ac', 'actual_previous_step_id': '089949ca-4fc8-4507-a7fe-60c8409ce606', 'cmdhash': 'W3r8Mprl6l30dqh7bboZ76pcJX4eRjVYXvc56JcqqCo=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/fiat_p256_adx_mul.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '2d1bd0691cf9688cfd26c54924f334ce33cfe6057893adf6aea354bc7a0a179e', 'actual_previous_step_id': '27bd906b-855e-42d2-9bca-a680eb52e3cc', 'cmdhash': 'ec/1IuA0SGQZM0S52gYWyL2TjVMRvOJcbc7vq0Jb1Mw=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/fiat_p256_adx_sqr.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '044de43299014b08b88dc264c0e04a09e501a572cccfd2b5f37776cff3dd1545', 'actual_previous_step_id': '1901e645-676d-47c8-9cdf-f782149f0978', 'cmdhash': 'b28B9gDujnRmRu42G96JEmloWBGlAHPHBwyf/8xDx9g=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/ghash-armv4-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '326aec890e149e7866ef847efee873929cf729e3cac74d034f754dcf851aafa1', 'actual_previous_step_id': '7cb89696-61a2-4733-9c31-7c9b2962a2c3', 'cmdhash': 'AqJ1CcCpOJEVa6mkVfynRRnbmMsr/yOKsR7LwZdlxMc=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/ghash-neon-armv8-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'e043aa6fa3c4bba89c7e28a9ef985a69ed66d53073a063c699af378ee937850f', 'actual_previous_step_id': '12ae5a32-683a-404d-aac1-adb945bf7a17', 'cmdhash': 'BKXR3bsxwmI4o09E60lVaVe1ahCdaMVRZcBasqpDyJk=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/ghash-neon-armv8-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '8f870c037ecaad8f9bdbd78012006bcff8cbe6e5d4a66023809244027428884d', 'actual_previous_step_id': '10f5f246-3ae7-4daf-8eb4-c4660035dc47', 'cmdhash': 'vLut9v0HXNYHZOfFee7tjI3fcOgVaMdv1SJzOtbzlkI=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/ghash-neon-armv8-win.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '71e7540841828f7fcfffbb102cca35024fbe021cfc1dfc33f0a39e0702deebfa', 'actual_previous_step_id': 'cc7929c9-3b7a-41a0-9863-0bbc2101d3d5', 'cmdhash': 'BdBloJHB+gubE/oOxfGMWk/bqvFp6JOqeZtGhI7DwNo=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/ghash-ssse3-x86-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'c3036a2d3574bbd0b238f6bd464bcc88581f61bfc16e698d8c20819ff8cd61ed', 'actual_previous_step_id': 'eb44d34f-13fb-497f-82e4-1df341b6d585', 'cmdhash': 'Tee8Bc9EAM0N42rrph6zeKZrQpLwYVTom9eL9qcjfbQ=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/ghash-ssse3-x86-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '3ddc0f28e1813036a954c30e188d64a30bad2359f9d1cd760370da15b45c08d3', 'actual_previous_step_id': 'ae3c8dc5-b2c9-484c-a1ed-1f7b139ea52e', 'cmdhash': 'GHZYYHeyHd2ZW4en8gsfsAc1Tl+OuqddBaEJAKAYZm4=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/ghash-ssse3-x86_64-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'fc9ab27fd26b56f81fc2105937b39ee9c0a5b7c93a890e1adfb59c7413ff269a', 'actual_previous_step_id': '9f26d9db-4053-4aa5-9eda-3754273326ff', 'cmdhash': 'oaCDMy9rHoTPI7NaqzKh/4D3dXS5s262XZI9on2oAwA=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/ghash-ssse3-x86_64-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '6cfded06534922ca20f37cbf3da90078fdd27dfbdc2d04d744e2e6ddb7688a3e', 'actual_previous_step_id': 'cc9817c7-c857-4703-a921-464ec6db158c', 'cmdhash': 'J65sev+SpH7mVoUDWeMUcQvzV9mwGGshiBOVk/8R53s=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/ghash-x86-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '6c7da56009e7a637c2e46385253f1ce88ab4daeee3d63ed10c9d7a4517764ddb', 'actual_previous_step_id': 'e7ce8c1d-bb18-4ee9-9e08-9d0dd52a6291', 'cmdhash': 'DrxJAuSiAFZyUrN+VQ5LL6OwRUZ8Imi0dLeST0lcjkU=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/ghash-x86-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'f53e8adf1213ddf657c499121b31d01c0e53678087d577c5a965a1e802ee5358', 'actual_previous_step_id': '9d2754de-2c6a-44ae-bef6-7526626a4703', 'cmdhash': 'xNxggCQEua+rfZN8D1II2jgiQ30JVznFBgXP+/IEFDg=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/ghash-x86_64-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '2875f55c100d0206f408641b75f5d6d8cc1536714ade4859aa4e45b50533fd99', 'actual_previous_step_id': 'b878413a-04b1-4e87-832e-c5b89c9a1d2b', 'cmdhash': 'wYTB38+w2Oxpct4LxPwKDDmfVuO6lSRHeeiixISSh1k=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/ghash-x86_64-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '2c70d3efa34cf445ad0bd706d39c3951509199295af6c82c19e7d560381a3b19', 'actual_previous_step_id': 'a5a6946e-9ca0-41a4-90e6-57b3b0f7cf84', 'cmdhash': 'V9xry92X36N1fO0ayWhpjEjzsPbmnY2qtC8qZREa0tE=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/ghashv8-armv7-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '0597cdee217fd13e8b2b5b9d20c5972349b92c71a5cba7e360f824994dfff323', 'actual_previous_step_id': 'd80b3598-3461-49f8-9f9d-cff1bbe155a7', 'cmdhash': '6zRDG4/OGN/ZLDp4guu0n7Rk7WvwgW6x32yW7yphDPI=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/ghashv8-armv8-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '55c2a0a874d8f46236212e7b5bd6fce075a1404bbd683fa2618743d2ffd88bde', 'actual_previous_step_id': '3f8d7542-67bd-4ee5-8d28-f5ef2bd7d49b', 'cmdhash': 'Xk5tyW3eNB4gfRIlhUuzz7swab0Z904oxW+7fhJtS6c=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/ghashv8-armv8-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'a2a81b5fcb642a9d65e2ca67c57312bc426bb44218fe77b2920cee1bcbcae52b', 'actual_previous_step_id': 'bd78c31a-b31e-468b-96fa-181c04797aa1', 'cmdhash': '+C0CD9Zv1feXW87VYEr4wUt5I3g+na5LW2+MpUP+/sw=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/ghashv8-armv8-win.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'b8de0f815cbb8cf145e737a21e9715a5727f32cf1ab6be180d9ab51537f057e8', 'actual_previous_step_id': 'b60ce44b-cdaa-40c1-bae5-4b37bee52bef', 'cmdhash': 'm/R1USKTdUuvryTiYGFi4FgzZyQYhZrWQsQmboGhg+8=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/md5-586-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '8ba804fd34e39132d8cdc624769cde2e5143fcae9329ef8354d7c62fa1498233', 'actual_previous_step_id': '43e144a3-4ca7-47bb-926e-b592649a6480', 'cmdhash': '2wd6uWJIkwZN4At7mlqyYB1wdg8Exbq8rLm1M64nBdA=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/md5-586-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '2096bbdc46549bb412d038d8cba3b3991a60f6c66a7b14845180cf2a9513285e', 'actual_previous_step_id': '2c3a3fea-99e6-4aaa-b5ba-f113504af54b', 'cmdhash': 'U6mB16XwBEhtQ2nA7mTSDHd9RQJ7DrqLGm54BNu9Sdg=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/md5-x86_64-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'f3f7da82ba8b750f4d0c956d3a376cd3aaf7dd72fb1069eb39ff38f068e47ea5', 'actual_previous_step_id': 'b289833c-44c5-4fe9-8564-6fae4c72b906', 'cmdhash': 'CUP7E04pjfkUrl1fux9U0nF7tjuACrvwY0Rtx1R8US8=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/md5-x86_64-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'e3a1e5d22ac201b65c733e77c1cf434053d5094f739d46812dc19f1027cb1222', 'actual_previous_step_id': '19b2ccbf-169b-4eaf-81df-bc0199971129', 'cmdhash': '8FYOwjapgeo0h3o7MijK4w96tLrAAhaYhYN0AV2FrmM=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/p256-armv8-asm-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '36b2bbb8e76543df9415161623e8ea390e452a73ef7640be02110afabb5f33e7', 'actual_previous_step_id': 'fea11b59-742b-43cb-82ab-d8b02eb273ea', 'cmdhash': 'a5ntPGL3d7tiUIws3L2A6Yc1FgPtOSfDsMaBXyo7Q00=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/p256-armv8-asm-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'ef61d8ccdb04d932c2b19008919e65544a604230c2c54bacbcc2426e897ecb85', 'actual_previous_step_id': 'c23b9dec-7ca1-47f1-a55a-8c77e9539cf0', 'cmdhash': '8944Q5SuVzy47VKGOh64/cxWpaj4qzEvVR4spcpr7Bs=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/p256-armv8-asm-win.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '01f2f1d37534654e3b6634e537d4f5280e91452d0153c8b212696097aba0d5be', 'actual_previous_step_id': 'a965cd82-abc7-4660-be2f-beaac68b417c', 'cmdhash': 'e4ihDzmgd9+iypQ9EijpFM1mMFy7ZrNEoQyqi3oD3sU=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/p256-x86_64-asm-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'e8cb387d0b752e6b351eef773a828c8554ab0079f16779aa9b3a285caaa7c8bf', 'actual_previous_step_id': '4bca164d-571b-49d2-b2e9-d27e8bc11c9e', 'cmdhash': 'GU6nuaY/naNaZhPv+BW+Y8om4bg1PgzyyaeOOi6J6I0=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/p256-x86_64-asm-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '19d249486037e1f068108b8b10016d8953a3220975c52d764c03a13858b32c87', 'actual_previous_step_id': '7fd7ff59-a6f1-4267-82fc-deea44bc60ec', 'cmdhash': 'yMiaxzwfQdNRaUVR94u3rUI42T5bULxIhNTNlDJjtAM=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/p256_beeu-armv8-asm-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '9d938c0796cb626c53184420310095d7e71ff051d4083487b8b946fab68b3fd8', 'actual_previous_step_id': 'f6260e53-e038-4a4f-a3f1-c1058d8f60c3', 'cmdhash': 'aPO7HTGywGVQn7WKvDiz6d8VlfB6U5g2923eRri04f8=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/p256_beeu-armv8-asm-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '08a64280fa24fb25934e9e4dd5996ef27b59b9e1c259a3b3cb5f1297644e5d76', 'actual_previous_step_id': 'b66a1358-c473-4376-a082-d8c164c75624', 'cmdhash': 'xiwFH5pCiv1obX1LFgabLqqfCbaiOe3Ct1mL2LIwXVU=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/p256_beeu-armv8-asm-win.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '1e187ab0a333e83f08190cceede2c6a2efc58f2d7a5fa6fe4e4f35b053ec7732', 'actual_previous_step_id': 'd6a730cf-ad86-403f-b04a-3c58de8150be', 'cmdhash': 'r0mD58u+I8jUXmiFV5HVoIV0WdRCPdiz03JpegjwOrM=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/p256_beeu-x86_64-asm-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '279c4e672c6ba7ba160fecda737e73991dc21a7ef51976ba09bad4a5ac6e243b', 'actual_previous_step_id': '72354527-4451-415e-badf-703fdf90cb61', 'cmdhash': 'Ef+5qQoTEohuh9/rSwzCZXmZamlNVZk8mEtL0AxTFsQ=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/p256_beeu-x86_64-asm-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'fc682ae5ba23a4e6e289f2fe6d1cd28350f20c93ce50407dbc02aee423c0f48b', 'actual_previous_step_id': '474a30df-94df-4a71-9835-b5c58933e756', 'cmdhash': 'iGil+tq+sXP7b2SfI5HwYoIe+xI3BZTeeBEQ3EYTGQM=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/poly1305_arm_asm.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'd032756b55f5251c1c78e0e2050a74a55e59cf7425321e2d5f20a38990f9c436', 'actual_previous_step_id': '2d533dc0-2dd5-491d-a8db-c2c2bdc16f13', 'cmdhash': 'tb9QfuRvWOW9XkFASbLA6CzwsUAQXWXsXpG+3oUbUKU=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/poly_rq_mul.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'd1dea5f7532d9e66e08416d1c4472542bf20e77c7848081def7b1d5256f862e6', 'actual_previous_step_id': '6359a782-c833-4fb3-9c6b-1e79ee800650', 'cmdhash': 'NnDEn9GJMV4M264Xf/jOafmrf0nHclB6iJMzL6acLD4=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/rdrand-x86_64-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '3c632d4a77e50362d3097cad2277965dc8673df9b56f7c14b27e2111c34e53cf', 'actual_previous_step_id': '7675a6ed-191c-4edd-aa99-758c1f111305', 'cmdhash': 'giHfPgVsdHA2tsJtq3HVc0S7z/8NJxxDurt7NWQ6d+U=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/rdrand-x86_64-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'b5ec56d301ab47c6dcdc7d746b3b80235b13e96236137d4c69cb72477be0818c', 'actual_previous_step_id': '93f76570-a90d-419f-8dbd-d3401d6bf02c', 'cmdhash': 'BxArkPukxr8KJNKy+OsgViR3tWB3Wpy1G0/pG0Awruk=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/rsaz-avx2-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '82d1297c3182a7bff72db44317143f7947996b7a2970db2f7bcd6a10b0232d26', 'actual_previous_step_id': '5d9d9c9e-df50-447b-8bed-13d284227829', 'cmdhash': 'sp40ZwdNPy8z+XqbWS5Oh0tr5HfCwZroxzGRQN9nFlM=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/rsaz-avx2-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'ce74307aa5358f842d7238ebb4c330668ab8bfd06d503ee7435f70c32dcaf1ec', 'actual_previous_step_id': '988ba4e9-34ca-4e22-99dd-e32c49a10d1f', 'cmdhash': '6xfBeILi+rB0keN+VSQh0wMxD5xPm+Aa/RNR8QCVVJs=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/sha1-586-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '580eb70f42d621b435a3bee9694ccca1484952a909a3ada78598c527c0e2ec0a', 'actual_previous_step_id': 'c77540dc-5ff1-4920-a3f9-1124a2a648f2', 'cmdhash': 'wCM7n1n8ih+n0mMEsrFyJ1EcejxzGCEkGztm+W+p+vw=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/sha1-586-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'a7c4d681ff06eb78d1eb7e7c260ed0fafc095852df3f0029b49d48ece70d9725', 'actual_previous_step_id': '582b3c2b-8318-4c4a-aec4-2f2922c82ee3', 'cmdhash': '+TqQ8awaOB+yhDNuPH/V8aQcn7r0fnp90Pgj5J+2pDs=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/sha1-armv4-large-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'e79437a28a2d61e7d3977ba7c24ff0ba37b15d720ea2280899162e515c2005b5', 'actual_previous_step_id': '9b32720f-4adf-40e1-ac61-eb3cab6744b4', 'cmdhash': 'bV59viRH5uD3wZbGtUlZVLPBb7BQjF6ODKZZcdXPWtg=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/sha1-armv8-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'dd9cdf5897370cfc871680c8d4edb8b8cd65f24a236033dc9b37c9867018b58e', 'actual_previous_step_id': 'ea83b51c-18af-4637-9a6d-4407d468fd4b', 'cmdhash': 'VKNeM4RdDClAPCjbLEQjbhGwe0nji/waflwZe6SxrHc=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/sha1-armv8-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '921d401e9b5a925e4d00752ece3a507ea81ef6692ed29b1d75a14b69c75cb60a', 'actual_previous_step_id': '19c8716e-b088-45e5-bf6f-e05f4be51623', 'cmdhash': 'isqQo7J8If4Yz6ofui1NRg/B1yNAuSOa8usF5eg6yb0=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/sha1-armv8-win.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'd5cdb5cc1fbca7864d43664814751c6894842c5e5d8b6fe8332aff77e08c75e5', 'actual_previous_step_id': '0c71962e-7014-4b32-821a-34fd6bf38a4e', 'cmdhash': 'kpIlvU7G4qK4WmYp1Ycu4FTvAtTCdTtkw14Q2+MyKS0=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/sha1-x86_64-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'bf3ee5222951b7392ff1c124064cabfdb3d21276a6fe03baf72e4e8ba586bfd8', 'actual_previous_step_id': '1d74263c-55d1-40d2-a118-83a065c0a5b0', 'cmdhash': 'UMgsB1dOFuPP8+IYIvl8xC9GEF4tL9uy7jvAEKaBajI=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/sha1-x86_64-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '905f32c6a9fa560e703deb1bc1b986335f9f1d3a355fe0fe0f950c7b72b42c99', 'actual_previous_step_id': '869f2f9c-1e3d-4350-ad83-b21b5368e6e7', 'cmdhash': 'YlDKqmkKS8Cvc8qiBYJ0zQeGRunXfVOQ01pi27cM4Gc=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/sha256-586-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '6e6fe50c2de5b3743ec19f9d95e45e8099838e97463fb6848ac65b2d213cfe59', 'actual_previous_step_id': '07975a81-097e-4bbc-a7ec-b5b18eb41fe9', 'cmdhash': '20cUXgLy/NwUxkdkS+m7SrtHL9bKsJW+mGdhjyoPw0A=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/sha256-586-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '251cc92e6c5fd60830b3826ba8fe59efed8bfd4ffff8328b009aa3d42b92f643', 'actual_previous_step_id': '7bf06a68-2934-4a93-a069-7778cec3e93d', 'cmdhash': 'FRL6z0ZVH0csFS2n4B/vyeXLXwSIrRSsQFQPXnPj5UE=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/sha256-armv4-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '195d39e73968d6079d697d7c8c1964b6f6d698a2d1bace80ec8d32380d297452', 'actual_previous_step_id': '2b41c070-d1ad-4111-98e0-57b69e60af08', 'cmdhash': '6Loz6KfuZtevuXgM9Lmqv/pf/oGqnR7jTGm04F8EFig=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/sha256-armv8-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '8d521454965afac47213769ed2aa4fb83ce0c14a5052cb08569396721bf6ae6a', 'actual_previous_step_id': 'd9fa9a03-1796-4a98-83e3-bc239956085a', 'cmdhash': 'ZUK1Fyu5Xfe8CVjeTcTPAHHz5aX0PKvqczxxEn7M9Zk=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/sha256-armv8-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '7a456aa2ffb51278ae30234da8b9fe374838f031cb65609329cac450a5055e5a', 'actual_previous_step_id': '3f899e4c-705a-4b33-aa27-03433dc3e0fe', 'cmdhash': 'iTmcYxI+iKkKjW87zlkSMabg/U1cNKfjaF1D9trzSjc=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/sha256-armv8-win.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'a799dc4881436782ab199718c8bdd0a8a9cdbb2bc9dc30414cd30a41d484c9e2', 'actual_previous_step_id': '98b18db5-8fce-4a62-a490-abf7c409a927', 'cmdhash': 'Cd32/REVlgGqzOX0+AQX5Stf7tb2W92uhQrcFjVXmlk=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/sha256-x86_64-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'e65a32b95fa1f16a687d38a678f18e4c7aba6b973ba791bd5a1c4ba441c9bb11', 'actual_previous_step_id': 'bbdae9fc-00fc-4be9-9156-da0242d9cf6c', 'cmdhash': '18anJvo94GwZMXw2vShHo73U2wlT/Ge7qeoewNLxTrQ=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/sha256-x86_64-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '64805a4de45e53d47d3c9023807f6510c713dbb49a630a03b1a9ce8bae0cc07d', 'actual_previous_step_id': 'cc9c220b-bfce-4783-a5d6-758b5b156f41', 'cmdhash': 'QMmf3Z2aZmRiuF04g2AUWswTDBIdHMUGpSF/vXLGIMY=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/sha512-586-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '7ba7ddb9b80c33793cfee3bcac192dce754e2067f582c528fa48cb3a1b4348f9', 'actual_previous_step_id': 'c4a3f98d-1c9d-4c02-bac7-9377929211cb', 'cmdhash': '+pyldZoG1ipYNsndKz7gPn+V1+lYSfJMnfVOnGB9JLQ=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/sha512-586-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'e116fc2d2ca423ef6ed0eac47f4406a1eaeb7a3b62fe57cea4041307b3510dd9', 'actual_previous_step_id': '10628079-5261-432b-ac09-b8d3d740b78d', 'cmdhash': 'TLZDFFoZWxfBwPnuF8vB3MERqtvgwz/IngTZ7l9sBhY=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/sha512-armv4-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '822c3e060bffc6217a24dfd5c23aba59b9b0f73d483ae95f93847e567658684c', 'actual_previous_step_id': 'd34de3d3-b7aa-46aa-b468-29450123d9d5', 'cmdhash': 'wjxbLPS72nRp47nAhfTmlEqo+i7wiWCQIYnzWTDWGG0=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/sha512-armv8-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '6d6e93ceebd75944284e2c9d919c7ba47c2a6afbb5fc521b71489018fe0cb995', 'actual_previous_step_id': 'cf68ced5-ba32-46d1-b116-e9e4ce1a7693', 'cmdhash': 'vpCrS5oFpI4SqKGwUFp0oRFFXCIf+OuE9whWVERiXyM=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/sha512-armv8-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '973e308d684092841410dcc1988cf7a3b9aa2345cd554285218f3e6ca018b437', 'actual_previous_step_id': 'd807ad33-1ba8-4759-8bd9-9ef0ce91bee2', 'cmdhash': 'ryvACx+HN8wQp5ncqdm8/SmA37nIc+L8yCyx4TPzUMo=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/sha512-armv8-win.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '3b9139b061c83e45ae281d9b8209163607e49ba2fdf16e5bd7ee920ebe7f60b9', 'actual_previous_step_id': 'adf6f684-957e-4d51-93ab-e40370798705', 'cmdhash': 'tjP8t8sWbcm7h6ZqBr+iRYEwKu9/VRciidIUyTdZxs8=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/sha512-x86_64-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '62f1427813f9aa7bd6cad95447b949c6cb6cceef424ca949927dfb2b0feb8f10', 'actual_previous_step_id': '702682f0-b7e0-4c60-be9d-b578fe649941', 'cmdhash': 'LiHm2a2xwnRysxS3kheTSZfkJJFBCGPGt7NMVml9mWU=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/sha512-x86_64-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'bedf141752bb01cba6b33d464a38456f02b9ae22e4b34a6992479836820f4b16', 'actual_previous_step_id': '5c1bae52-4078-48c0-99ff-36fcc90afb4a', 'cmdhash': 'KymUo8vjY9X4+OPwuqIRgNsW8lFlYPKb3thqAPiIM34=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/vpaes-armv7-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'e1bf829395b4159b3c867677e3ca245faf4fed0f4a867fdd60f520edf57b8aec', 'actual_previous_step_id': '9dd4b03e-ce29-4a6f-b8d4-542e94b55221', 'cmdhash': '2oe7s3/ntlhfWBG3+GfoNilKDwgUyx+yPoUIvNxFfLI=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/vpaes-armv8-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'f40a8ea388f57e6bee99e4fbcb33b43816995e1a3c5a178db5089a90e6c27f71', 'actual_previous_step_id': '4ec25e56-6b49-4064-9732-ea64e3f22c52', 'cmdhash': 'xKpgjeQVfh6OmNnVub0ujtZ1i5iG/OYlfAi1EUrgNBI=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/vpaes-armv8-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '9203483c0c6ceec06bd7206a02376fb1d946b2e6121cb2ca1a8d9e5d81754333', 'actual_previous_step_id': '2df9d5db-5dca-468f-b2e5-b1871778dd71', 'cmdhash': '7Xx7br3x02rGjOUbIym1C9LwWertrXnzyYfktcJdiVk=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/vpaes-armv8-win.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '20f0ae092d7b6fcedf4f9f0bc50c6aeee99d3e57375291593024214f2cd6c2a9', 'actual_previous_step_id': '29981056-d60f-41bf-be3a-4ede0a0d2237', 'cmdhash': 'nFp1eQpRPPeVwgmFL19a4likMuWTAWbFuuWDQSOjCk0=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/vpaes-x86-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'fe98e708596c471622673245ac768fdcd9211f57b17c12bbb015a5582a1f5bdb', 'actual_previous_step_id': 'dd58693c-0a81-4f4b-b7a2-f62d3ca9ba1b', 'cmdhash': '1vP6Un1mFp7CdqLhBOq77ULj5CZER89YG6+Q2lAI8rg=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/vpaes-x86-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '6a0274741b4327d2dc8080051dc291c9ef87fa914f8b0336160ac3b9d0ac929b', 'actual_previous_step_id': '2993174d-c972-429f-a472-71c8dd5e39ed', 'cmdhash': 'bM8fHa7/imocNPIvqit/K6hykIem/hv2IIpRNO7AU7s=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/vpaes-x86_64-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '434dce058eb1d41036093b6cca8b422e431fc2145b5419a9ca84d63dedb59348', 'actual_previous_step_id': 'c63c3008-4111-43ad-ae9e-e2fd6a6ca6fe', 'cmdhash': 'QOGrvkwB7qEVB0K7+MperXuNAErfFEr8Larsbzf7Or0=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/vpaes-x86_64-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '9a6cfd108dcb48da9cea640326065bf2de9d4d6bce510d08b1bca3bdb45b6eb3', 'actual_previous_step_id': '5a5037e3-1e98-49a3-b80e-97fe707f159c', 'cmdhash': 'p6nrfzyn/R0oyfab0tZHRWsqfOjzt7YRhEbanj8L/oM=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/x25519-asm-arm.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'a57d1446ab7d6b6485716333df9d6466af0d16a1357fcdf10086c6605a0c770f', 'actual_previous_step_id': '18f84bdb-95c9-4fa1-9b9f-78009e8bf32d', 'cmdhash': 'vc21J4/FnJcIxyxxC0C6vmvu2hyN0Tr4pcNjZBufi98=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/x86-mont-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'c619025d04db8aa05d973a14c978328594e1f83d35fe504e0f5dc185900f0251', 'actual_previous_step_id': '5e25e01d-4378-4e27-8522-2b1d28762bf0', 'cmdhash': 'GPvIwR+5syIg71tR6U45oLb6cdx+cORF8EKr2MJs7D4=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/x86-mont-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '428d237c57f61ef0cbde7eb36458d290a545cf0bb62879a428ab1ede0f83329a', 'actual_previous_step_id': 'df768c35-b23e-4fc3-8cb0-2f8602f26220', 'cmdhash': 'G9AbJSM2wcKpjz9DNG9rZi1NCW66H+lydxocUmlOKY4=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/x86_64-mont-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'd14f9bcbe253809e947f9083a4eaf3789fb658a66d27b9f62d3bdc6eb2db38e3', 'actual_previous_step_id': 'dc0dc24a-53bb-4f87-9f11-04e04be6291a', 'cmdhash': 'DeR8tp1JnijUqNspUeVvQxxZOA8xfvvajYQT2adjjhQ=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/x86_64-mont-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'c1aec7880c851fd348d5fe21d6e476585cbf10c91fe3cd75bec3e92523749283', 'actual_previous_step_id': '9c6590cd-7a1f-44b3-9c44-70d6b4dc6e4f', 'cmdhash': 'sDiqjFqAmK4hMHEVwZ/CYAFRbEoO2XQ0OlYBclzuoRI=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/x86_64-mont5-apple.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'cf05f17e81640b78b7ffea18363aeb2016abbcae74e06620884dbc1b2b84d5a0', 'actual_previous_step_id': '737e7956-ea81-4e2d-a673-4dcecce17840', 'cmdhash': 'WpWegcVCNrDJFLa4/XwJjdkkgykMLqeChWczMlq98lU=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/boringssl/boringssl_asm/x86_64-mont5-linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'd1a0cb41968a74e259fc0a8e1fbd94cb2815f95058bf34520f2d7a039593841d', 'actual_previous_step_id': '0785561e-4fbc-41b8-a3fd-6f531e0fc10f', 'cmdhash': 'oP9b8y32dNR+x/1YS9q/TlkC5NC6j9+VoLoveX4XV0k=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'obj/third_party/crashpad/crashpad/client/common/crashpad_info_note.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'eb5ad45960cbfc53f1e718c9247b86271cf3807a29a4741917ad74f0368ea758', 'actual_previous_step_id': '0be3fa3c-e243-4b88-ae94-e9f0d03d595c', 'cmdhash': '0BirX8MwnRp9Rlp/Cv55SJVcEmqfij8PFUFbxrUSo+4=', 'gn_target': 'third_party/crashpad/crashpad/client:common', 'rule': 'clang/asm'}, 'obj/third_party/crashpad/crashpad/util/util/capture_context_linux.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'a9b2b0b0ad6795edd3ebb8634fbdf059d23885d08a1267ff79a425b2e79494e5', 'actual_previous_step_id': '0eacd89a-7d81-4c97-851d-233cdc460617', 'cmdhash': 'iajo+943WvZfAxfB0I6S+7CvxDGJaxWEPB3Qyr/m5zs=', 'gn_target': 'third_party/crashpad/crashpad/util:util', 'rule': 'clang/asm'}, 'obj/third_party/dav1d/dav1d_arm/cdef.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '9f531779aeca815abe46f03357bfe3c70a2de3e07e135a3c48ccd5583157ef35', 'actual_previous_step_id': '4dbd5a20-a734-4c47-be6f-9ff248f047dd', 'cmdhash': 'QK6q4DeNoZe7YMOJLwFi1uogTdMsq8udiAd4yBjWbIc=', 'gn_target': 'third_party/dav1d:dav1d_arm', 'rule': 'clang/asm'}, 'obj/third_party/dav1d/dav1d_arm/cdef16.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'f67f20fb803f95b1ee949f7dfb6d4f3b96a807ba080933849b9af7ba7c9403c4', 'actual_previous_step_id': '4edc7aa5-b700-4440-b6a8-5cbfaa0f9bfa', 'cmdhash': 'NRLqWSIPcc+EJAnRh+V7N3kjqekSX2BcKv7uVfuTedU=', 'gn_target': 'third_party/dav1d:dav1d_arm', 'rule': 'clang/asm'}, 'obj/third_party/dav1d/dav1d_arm/filmgrain.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '29d5abcbd0fb67c8639c92228c9d61602045a2a628ecbb37fc20e3754eaf4b4a', 'actual_previous_step_id': 'e0e3a1af-c60d-4700-9a84-91bba53146bb', 'cmdhash': '4LBEmlJNdVz1HqXaJPi9HRy89cFNO128yckVT5ke/g8=', 'gn_target': 'third_party/dav1d:dav1d_arm', 'rule': 'clang/asm'}, 'obj/third_party/dav1d/dav1d_arm/filmgrain16.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '770317a804d4016325fb7419a352a578e03f4c2da99196afd6d74a8934612558', 'actual_previous_step_id': '9808437b-7c44-4a67-a7ac-6bd03fc0c45e', 'cmdhash': 'OCnWa8S6UwB9Lbql6wdo9qEbZh9uKg1yps4VE1XPE8k=', 'gn_target': 'third_party/dav1d:dav1d_arm', 'rule': 'clang/asm'}, 'obj/third_party/dav1d/dav1d_arm/ipred.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '48a609aef31c8c3c5c8169131a10044605d69435e71afa1c4b88c9fd5207161c', 'actual_previous_step_id': '2b7ba952-5fc9-4c1b-8ddf-9066a8b296c8', 'cmdhash': 'DCuwptoHNQQMJv/2QqyKAltITfU16H/aQg+Iek5aNoU=', 'gn_target': 'third_party/dav1d:dav1d_arm', 'rule': 'clang/asm'}, 'obj/third_party/dav1d/dav1d_arm/ipred16.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '8bc515fe87e03e0aae9366d05b33c2710ef2add7291e91c6d6c322d526a253f3', 'actual_previous_step_id': '5e5c342b-9458-4f88-85be-34f384f3429a', 'cmdhash': 'qiseQqQEUaWry439x1SkrY79v9fRaE6ltWpkEAAvplQ=', 'gn_target': 'third_party/dav1d:dav1d_arm', 'rule': 'clang/asm'}, 'obj/third_party/dav1d/dav1d_arm/itx.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '877d0639b3d4901631a59640f76337a027bdc26e3f2d00770fb614d496be6dca', 'actual_previous_step_id': '413ff881-b51b-438d-aac0-6a785df19834', 'cmdhash': 'sW/L/66/zSye26kAh7JA3vqcIusJO7qHzbkdGu66AqQ=', 'gn_target': 'third_party/dav1d:dav1d_arm', 'rule': 'clang/asm'}, 'obj/third_party/dav1d/dav1d_arm/itx16.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'df60a6d239f3241f424511e4943559bb95d039bb00cf7e1e627af793976beb69', 'actual_previous_step_id': 'c6a5132a-114c-4828-8275-120f582b81e8', 'cmdhash': 'Xfc582zoUTqJ2NXlYbRYFCyD8IpcSlRZg3/jQ1LwswI=', 'gn_target': 'third_party/dav1d:dav1d_arm', 'rule': 'clang/asm'}, 'obj/third_party/dav1d/dav1d_arm/lf_mask.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'a5b9dc1d39f1deec71c9c5275b31371cf74faa279c662e2c1586fe4ef7bf072f', 'actual_previous_step_id': '5d8563a6-b905-41ca-a147-9da7441b381f', 'cmdhash': '0BOUpCbUtpcxRf8bd9vb2nmQ89n+WnA6pPj2PaPNFA4=', 'gn_target': 'third_party/dav1d:dav1d_arm', 'rule': 'clang/asm'}, 'obj/third_party/dav1d/dav1d_arm/loopfilter.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '7963835ca1c68d73289686a447f0a5fd611afd0a381fe568f74691aade53ea82', 'actual_previous_step_id': 'a052ad71-5b3a-43c1-b455-e13a4a8aa1e0', 'cmdhash': '6G6wc/WKjPcWx/C522EtHmdDzsmnRY6SRnTkUA0rBQE=', 'gn_target': 'third_party/dav1d:dav1d_arm', 'rule': 'clang/asm'}, 'obj/third_party/dav1d/dav1d_arm/loopfilter16.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'ef6f1bd34b36d503cfdf10fc78d187cea60f2d482c89e0cd664a5294a8b1461d', 'actual_previous_step_id': '5e72efe6-f40a-4aef-bd10-896ceaf64164', 'cmdhash': '17g/6WwherDy+fHc8sEgA46hCKKCAC+UGrU6+yOu9UA=', 'gn_target': 'third_party/dav1d:dav1d_arm', 'rule': 'clang/asm'}, 'obj/third_party/dav1d/dav1d_arm/looprestoration.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '4c614b8c6014b27fb00df1d5b3cfa4573c3daddb6c3a89f473e3b249a9a18f5e', 'actual_previous_step_id': '91921073-70d8-41fa-abc4-467c3f49ec8a', 'cmdhash': 'bGHIX3eVBEMZ3/thn2Z3WLu8jAZA2lVnt3xdnmTgJPk=', 'gn_target': 'third_party/dav1d:dav1d_arm', 'rule': 'clang/asm'}, 'obj/third_party/dav1d/dav1d_arm/looprestoration16.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '2989df1487f24b26b9291a73490e44dc1712401504c1fb653e133f33b8690491', 'actual_previous_step_id': 'c36d9ee5-c259-4849-b03c-fb752e10bb40', 'cmdhash': 'luQObLuG8PoHcDr0xv674+V7cbF/YkbjSb32bZm+RNY=', 'gn_target': 'third_party/dav1d:dav1d_arm', 'rule': 'clang/asm'}, 'obj/third_party/dav1d/dav1d_arm/looprestoration_common.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '72fa116847f26325b13c1b92a758931fbe8b8bbdee555b9a1124643be49a2c73', 'actual_previous_step_id': '7ee2c31f-9009-4a8f-8a8e-181ac1c18fa7', 'cmdhash': 'tER1Mh1Q4bcLYq2rkhGNtxO9EnEeRNwQyUGrZzwUU5g=', 'gn_target': 'third_party/dav1d:dav1d_arm', 'rule': 'clang/asm'}, 'obj/third_party/dav1d/dav1d_arm/mc.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'bd228ef7ff3237e679b0a19b7c34b177ca4390c7dd4d5ed686ff5e8b9ee167e2', 'actual_previous_step_id': '0b18ef8c-a991-431d-95a9-8dbd7ac91457', 'cmdhash': 'ujSkPpIqURXPuuQc8mB3H1eTnyClhAsShY2AbAMXl5U=', 'gn_target': 'third_party/dav1d:dav1d_arm', 'rule': 'clang/asm'}, 'obj/third_party/dav1d/dav1d_arm/mc16.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'bb81e3d780aca8f4d8a74ceed8db4435eb56cd82fc48a892da254a0b74fcfe7f', 'actual_previous_step_id': 'bf7910ba-6095-4fac-ba03-b4415c94cbdc', 'cmdhash': 'FNw/lGZDj3N0i12eviNyG5k2fsPZVunwk4yCFvRFNtU=', 'gn_target': 'third_party/dav1d:dav1d_arm', 'rule': 'clang/asm'}, 'obj/third_party/dav1d/dav1d_arm/mc16_sve.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'ecf46635bacf5a0773e279a1232293ccf221cfe10fab5e8797ab1a0c2f4cf2af', 'actual_previous_step_id': 'fd3372bc-b1f3-4d7a-9646-0ea17b02874d', 'cmdhash': 'al9YtmjtlqZPVTEweh8GVq/uYI9DJAYcWYYSEG2G7vk=', 'gn_target': 'third_party/dav1d:dav1d_arm', 'rule': 'clang/asm'}, 'obj/third_party/dav1d/dav1d_arm/mc_dotprod.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'cb0f9a4baddc49c60427faef2f0be4edaa217ba8348cce04218d315fb71f0f4a', 'actual_previous_step_id': '6d4923de-3186-4010-a9d3-e596f95d20a5', 'cmdhash': 'OsBwxNaMFuhEO8UhB0FhuNBsGsvJXxRohZde6EbWi1o=', 'gn_target': 'third_party/dav1d:dav1d_arm', 'rule': 'clang/asm'}, 'obj/third_party/dav1d/dav1d_arm/msac.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '5ae0e23882202dbbfbd7fd1f1781a2142e69ad1c45b8fad63a667f7755a9139c', 'actual_previous_step_id': '97992ada-fc06-4dd6-a94c-24f951bdce02', 'cmdhash': '3a2enKpujFP0seMMpfFNh4B28j9AXEzpaxNsebOrEOk=', 'gn_target': 'third_party/dav1d:dav1d_arm', 'rule': 'clang/asm'}, 'obj/third_party/dav1d/dav1d_arm/refmvs.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'a42f108a28a4f84f30b8cb034df3e87f0271c4675825d926e85f02385633f228', 'actual_previous_step_id': '7eef0c4f-197b-473e-ba6c-fcbbee85c83b', 'cmdhash': 'CUAcYIVgxZpprVu0DIC9hHhsB97p06adPxb3TD0WD+k=', 'gn_target': 'third_party/dav1d:dav1d_arm', 'rule': 'clang/asm'}, 'obj/third_party/ffmpeg/ffmpeg_internal/aes.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'c70e1c4ea14861f846f20f8d03338225fdb84d1ce19e51ad2f5ea5e4da502dca', 'actual_previous_step_id': 'c376bdc6-0796-4bea-9eb9-02d50b4e8fb0', 'cmdhash': 'XPEJU+tasuHwTgdhqmb/g/wAjZ/S7L6JmCB+o55rd5I=', 'gn_target': 'third_party/ffmpeg:ffmpeg_internal', 'rule': 'clang/asm'}, 'obj/third_party/ffmpeg/ffmpeg_internal/autorename_libavcodec_aarch64_aacpsdsp_neon.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '3e93659233589b7cf624323e59f9dc95ca9c82a0668f4f4e2d357d717e91effb', 'actual_previous_step_id': 'd94eb644-13a3-442f-9575-07138c5f46dd', 'cmdhash': 'sEBb8GfAYvCRknvW+SNDrfizBufIuNNVV0j1eehWARA=', 'gn_target': 'third_party/ffmpeg:ffmpeg_internal', 'rule': 'clang/asm'}, 'obj/third_party/ffmpeg/ffmpeg_internal/autorename_libavcodec_aarch64_h264cmc_neon.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'ca049c8f1684904636c2f9aa5001278fd1d2e0b266630fd7c1898ca7958bd01a', 'actual_previous_step_id': '7c8a5af8-514f-4b7b-8a3f-166a825bb688', 'cmdhash': '03PctPM1dNZsMXnXb8wGhXvOsCh+ijosoDhLyXA1jKo=', 'gn_target': 'third_party/ffmpeg:ffmpeg_internal', 'rule': 'clang/asm'}, 'obj/third_party/ffmpeg/ffmpeg_internal/autorename_libavcodec_aarch64_h264dsp_neon.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '1e5d2d2362798ab89ec3728ac519e7b2fc199159a6e400de32975be8fe19ecf9', 'actual_previous_step_id': 'fc024e96-e683-4913-8fd3-6c056ba0dc20', 'cmdhash': 'iz+8sN7pk4NU+GUBRQps+R2ZF4mbCmzhnQikzrpfVQk=', 'gn_target': 'third_party/ffmpeg:ffmpeg_internal', 'rule': 'clang/asm'}, 'obj/third_party/ffmpeg/ffmpeg_internal/autorename_libavcodec_aarch64_h264idct_neon.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '4163c3facb67a7183db35659fcedc9f3393ac5ac567841853ca3e700babb85a6', 'actual_previous_step_id': '866bcfcb-409a-4593-9589-8975a801f57e', 'cmdhash': 'DPQiKFEUAPAb4DpSIwT4V6RqwoXqwC2V9D3JPWKQFMo=', 'gn_target': 'third_party/ffmpeg:ffmpeg_internal', 'rule': 'clang/asm'}, 'obj/third_party/ffmpeg/ffmpeg_internal/autorename_libavcodec_aarch64_h264pred_neon.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '557aac08eae4845dc7084484a1e33051913e944d126dd897f87e79df9b788cba', 'actual_previous_step_id': '2d0f1bfc-554f-4783-8495-0eb3c9c8fae3', 'cmdhash': 'asGQIRaCiQvXCuPCwWZLh2bpE32JeKF4dx8LHehxBGU=', 'gn_target': 'third_party/ffmpeg:ffmpeg_internal', 'rule': 'clang/asm'}, 'obj/third_party/ffmpeg/ffmpeg_internal/autorename_libavcodec_aarch64_h264qpel_neon.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '863d8ac661d9a8e1425668895c852fcc8bd4208072095761df508f3812537986', 'actual_previous_step_id': '4b7ec6df-4393-4e9f-9504-5d2efeeae761', 'cmdhash': 'aDZbdCVeS8CXimfwQpdh3FE4vU6oo9o4H0ak0XzhrcA=', 'gn_target': 'third_party/ffmpeg:ffmpeg_internal', 'rule': 'clang/asm'}, 'obj/third_party/ffmpeg/ffmpeg_internal/autorename_libavcodec_aarch64_hpeldsp_neon.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '17f47cbb3765ac5469895a58394237ac1020483de53f0dd84b0b0c54fc630557', 'actual_previous_step_id': '85dac353-7d23-486d-9144-3f03c71000bb', 'cmdhash': 'fw6/d5bN6KEUc03wnOo9EDE8Irmtcj2ZvOfh08IsDUs=', 'gn_target': 'third_party/ffmpeg:ffmpeg_internal', 'rule': 'clang/asm'}, 'obj/third_party/ffmpeg/ffmpeg_internal/autorename_libavcodec_aarch64_sbrdsp_neon.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'b3365d4d8c5687093dd376d9a64f66663279ba5440a3f8f8da65b84bdae0d9dc', 'actual_previous_step_id': '1b53b682-7202-40f9-b649-fe58c67556cf', 'cmdhash': '2s43GkhcuKY7MGq/EUxdV0agiZUxIq75K34HmdOL+F0=', 'gn_target': 'third_party/ffmpeg:ffmpeg_internal', 'rule': 'clang/asm'}, 'obj/third_party/ffmpeg/ffmpeg_internal/autorename_libavcodec_aarch64_vorbisdsp_neon.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'c38101f5023f1e0b4fac9ff7515d28543ff5c6e157ec9dca8eb9390aece08327', 'actual_previous_step_id': 'd087293a-41c3-48d2-8fd1-42e1f210eb25', 'cmdhash': 'gFQFGN7upPvYY50ecpZ/Xusn6Xy0B3fGkntEj4hHO5s=', 'gn_target': 'third_party/ffmpeg:ffmpeg_internal', 'rule': 'clang/asm'}, 'obj/third_party/ffmpeg/ffmpeg_internal/autorename_libavutil_aarch64_float_dsp_neon.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '8fbe01bbe5bc76226cd3b614c00fd44475d7055cee0bd9bd779d164f83643dc0', 'actual_previous_step_id': 'e1bcc819-b84f-4ae7-9693-54c125c55c48', 'cmdhash': 'q0BFOSruauQlGqfehtbzPTujcOUsmR1i0JUliFKlcxM=', 'gn_target': 'third_party/ffmpeg:ffmpeg_internal', 'rule': 'clang/asm'}, 'obj/third_party/ffmpeg/ffmpeg_internal/base64.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '684bfd95ec536e3613d4753f5ef4d39307337708e4c6d10301e41fa0b7aa539a', 'actual_previous_step_id': '6987c7f7-d714-4200-a22b-f375b4811fc1', 'cmdhash': 'pN6Lt9K1MLWv718oo1ZI1RWTEtV07FmJOKR7iv/8C2A=', 'gn_target': 'third_party/ffmpeg:ffmpeg_internal', 'rule': 'clang/asm'}, 'obj/third_party/ffmpeg/ffmpeg_internal/cpu_sme.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '21266468b4e32b36553b4d60b7efa9515f3ab9df9b2e86e7a1fd59ea2e085114', 'actual_previous_step_id': 'cd08b102-29e0-44f7-9968-5ecde09f8d6b', 'cmdhash': 'TVOCi15k4rMqGoOLbzlwRbPs68P55T6QjFgkmxdM+TM=', 'gn_target': 'third_party/ffmpeg:ffmpeg_internal', 'rule': 'clang/asm'}, 'obj/third_party/ffmpeg/ffmpeg_internal/cpu_sve.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '9b92242ac039abf2a91b80f99cc0e0090b04854c17212b5a9ef782cc41512ec7', 'actual_previous_step_id': 'f0adff84-f88f-491c-a2bd-e55438adf67a', 'cmdhash': '+QfdIUCq/ud8rLdrHShEUIp94bTjbc/0ALHw5QAA73s=', 'gn_target': 'third_party/ffmpeg:ffmpeg_internal', 'rule': 'clang/asm'}, 'obj/third_party/ffmpeg/ffmpeg_internal/crc.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'f6bade5e883cd2b317c8dfcebdd390f841d01bd7114bb37275fd8c6072687e62', 'actual_previous_step_id': '696f023a-ab36-480d-bfca-7afaee89324a', 'cmdhash': 'NczuM6hB+h6gVDxMpJ8VMz84XDRhids+2yxlNpARmms=', 'gn_target': 'third_party/ffmpeg:ffmpeg_internal', 'rule': 'clang/asm'}, 'obj/third_party/ffmpeg/ffmpeg_internal/mpegaudiodsp_neon.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '30c9d6c4864adc3d55071fcb4e0a8c56cfa8cdc8917d460e123d22fc535f5f2a', 'actual_previous_step_id': '2a88d212-dd4c-429b-8caf-b7589e92a5b9', 'cmdhash': 'SMlSke9zrHfAgu8FT9C8cMMTJRrPne9v7L4dNoG9WJw=', 'gn_target': 'third_party/ffmpeg:ffmpeg_internal', 'rule': 'clang/asm'}, 'obj/third_party/ffmpeg/ffmpeg_internal/tx_float_neon.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '6cb4b30d9af77c98a1096de72361c1b6d8f317d910d33d4f3d540514ebc148db', 'actual_previous_step_id': '64f452a9-f1a3-45a6-923b-5aa6f3c590b0', 'cmdhash': 'EfvIqSRYrNu6h1gPU0oH4dU0oW2hDSnTtW27rkQBbZ0=', 'gn_target': 'third_party/ffmpeg:ffmpeg_internal', 'rule': 'clang/asm'}, 'obj/third_party/ffmpeg/ffmpeg_internal/videodsp.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': 'e8d67fa33bda57d59e4a0b091c504c5f276e645239fb22d983d51c446ad237bb', 'actual_previous_step_id': '65073555-f50a-44a2-86b0-3cb9cfe81990', 'cmdhash': 'rZtZCkNqPW4VqbP57PuukqLMg9Mkw5nMmw36nfLjKAI=', 'gn_target': 'third_party/ffmpeg:ffmpeg_internal', 'rule': 'clang/asm'}, 'obj/v8/v8_snapshot/embedded.o': {'action': 'asm', 'actual_output_count': 1, 'actual_output_roster_sha256': '66c251347c8896fc224def8d1b8a18f9915ccabd7c8883ddd086255a50ea4f3b', 'actual_previous_step_id': 'dd662f17-18fb-467d-94a2-5bc1b7fc0234', 'cmdhash': 'ZL5NsPW4GKf+d/ikLk3rM1XhPD6jFcwWy/I3w7VPstY=', 'gn_target': 'android_webview:system_webview_pak_allowlist_inputs', 'rule': 'clang/asm'}, 'gen/jni_headers/chrome/android/chrome_jni_headers/RawSAdRuleBackupSettings_jni.h': {'action': '__chrome_android_chrome_jni_headers__action___build_toolchain_android_android_clang_arm64__rule', 'actual_output_count': 429, 'actual_output_roster_sha256': 'f25a5588f6354e0686d421dda7417fd85d506af3e0a78ee03b91a52ae7706647', 'actual_previous_step_id': 'ec45b716-8329-4ddd-a399-49518991f100', 'cmdhash': 'Sqnn3XvEgSVNGeElvcLlDCtPqx8jwktXJEJmps58daQ=', 'gn_target': 'chrome/android:chrome_jni_headers__action', 'rule': None}}
LOCAL_HISTORICAL_ROSTER_SHA='f7acadd247f4e46fa8f88b29d2ea27eee20b7b7527488a5f2e1043b2c8838e3d'
def output_digest(names):
    return hashlib.sha256(json.dumps(sorted(names),separators=(',',':')).encode()).hexdigest()

def review_local_graph(out,gen,reachable,generated):
    """Pin exact historical local class roster and independently resolve actual assembly producer edges."""
    asm={n for n,v in LOCAL_EXPECTED.items() if v['action']=='asm'}
    jni=set(LOCAL_EXPECTED)-asm
    b.need(len(asm)==166 and len(jni)==6 and asm<=set(reachable) and jni<=set(generated),'observed exact local producer roster not reachable')
    required_jni={
      '//chrome/android:chrome_jni_headers__action':'128979ed4fbc39cb5c06c9cdf6e6dc565414502cbb1f1dafa8b75f549a905d93',
      '//chrome/android:libchrome__jni_registration':'767c57512690be6c34e563055df267294b842b527c4800e3ee5889c43ed9addf',
      '//chrome/android:libchrome__jni_registration_source_set':'a83674bd118953076a908c808d4350e62742029b91c9e3b0dc57d9b294409a40'}
    b.need(all(gen['descriptor_sha256'].get(k)==v for k,v in required_jni.items()),'actual JNI producer GN descriptor drift')
    found={}
    # Use actual default ARM64 generated Ninja edges, not incidental GN metric attribution.
    for graph in sorted((out/'obj').rglob('*.ninja')):
      b.need(not graph.is_symlink() and graph.stat().st_size<=64*1024*1024,'unexpected Ninja graph '+str(graph))
      raw=graph.read_bytes()
      for line in re.sub(rb'\$\r?\n[ \t]*',b'',raw).splitlines():
        if not line.startswith(b'build '):continue
        parts=line.split()
        if len(parts)<4 or not parts[1].endswith(b'.o:'):continue
        name=parts[1][:-1].decode()
        if name not in asm:continue
        rule=parts[2].decode();source=parts[3].decode()
        b.need(re.fullmatch(r'(?:[A-Za-z0-9_]+_)?asm',rule) and Path(source).suffix in ('.S','.s','.asm') and name not in found,'not exact unique assembler producer edge '+name)
        found[name]={'type':'asm','rule':rule,'source':source,'graph':graph.relative_to(out).as_posix(),'graph_sha256':hashlib.sha256(raw).hexdigest(),'edge_sha256':hashlib.sha256(line).hexdigest()}
    b.need(set(found)==asm,'missing actual assembler graph edges '+str(sorted(asm-set(found))))
    for n in jni:
      owner='//'+LOCAL_EXPECTED[n]['gn_target']
      b.need(owner in required_jni,'unplanned JNI owner')
      found[n]={'type':'jni','gn_action':owner,'actual_descriptor_sha256':required_jni[owner]}
    return found

def local_witness(row,name,edge):
    import base64
    prev=LOCAL_EXPECTED[name]
    b.need(row.get('is_local') is True and row.get('is_remote') is not True and row.get('cached') is not True and row.get('no_exec') is not True and not any(row.get(k) is True for k in ('err','scandeps_err','deps_log_err')),'local action not fresh successful '+name)
    b.need(row.get('action')==prev['action'] and row.get('rule')==prev['rule'],'local action/rule differs '+name)
    b.need(len(row['outputs'])==prev['actual_output_count'] and len(set(row['outputs']))==len(row['outputs']) and output_digest(row['outputs'])==prev['actual_output_roster_sha256'],'local producer full output set differs '+name)
    b.need(row.get('cmdhash')==prev['cmdhash'] and len(base64.b64decode(row['cmdhash'],validate=True))==32,'local command hash differs '+name)
    b.need(row.get('exec_nanos',0)>0 and row.get('run_nanos',0)>0 and row.get('action_end_nanos',0)>row.get('action_start_nanos',0)>0 and any(v.get('name')=='exec-local-run' and v.get('duration_ns',0)>0 and v.get('start_ns',0)>0 for v in row.get('spans',[]) if isinstance(v,dict)),'missing successful local execution span '+name)
    if edge['type']=='asm':
      b.need(row.get('action')=='asm' and row.get('rule')=='clang/asm','local action not reviewed assembler')
    else:
      b.need(row.get('gn_target')==prev['gn_target'] and '//'+row['gn_target']==edge['gn_action'],'local JNI action not actual reviewed owner')
    return {'step_id':row['step_id'],'action':row['action'],'rule':row.get('rule'),'local':True,'cmdhash':row['cmdhash'],'output_roster_sha256':output_digest(row['outputs']),'execution_span_verified':True,'owner':edge}

def full_fresh_materialization(metrics,reachable,generated,local_edges,out):
    required=set(reachable)|set(generated);seen={};duplicate=[]
    b.need(set(local_edges)==set(LOCAL_EXPECTED),'exact local scope missing')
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
          action=row.get('action');remote=row.get('is_remote') is True;cached=row.get('cached') is True;digest=row.get('digest')
          good_digest=isinstance(action,str) and isinstance(digest,str) and re.fullmatch(r'[0-9a-f]{64}/[0-9]+',digest)
          if action in ('cc','cxx','solink','link'):
            b.need(remote or cached,'C/C++/link executed without remote/cache')
          for name in hits:
            if name in LOCAL_EXPECTED:
              witness=local_witness(row,name,local_edges[name])
              p=b.safe(out,name);b.need(p.is_file() and p.stat().st_size>0,'local exact fresh action output absent '+name)
              witness['output_sha256']=b.sha(p);witness['output_bytes']=p.stat().st_size;witness['slice']=index
            else:
              if not good_digest:continue
              if action in ('cc','cxx','asm','solink','link'):b.need(remote or cached,'unreviewed local native action')
              witness={'slice':index,'step_id':row['step_id'],'action':action,'remote':remote,'cached':cached,'digest':digest}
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

STARTER_TARGETS={'obj/chrome/browser/ntp_tiles/impl/chrome_custom_links_manager_factory.o','obj/components/ntp_tiles/ntp_tiles/custom_links_manager_impl.o'}
def verify_starter_current(witness,owners,new_obj,lib,dd,v,b):
    starter=b.js(dd/'combined-full-ui/starter-input/starter-source-admission.json');expected={n:r[2] for n,r in runpy.run_path(str(dd/'combined-full-ui/native_starter_admission.py'))['EXPECTED'].items()};prior={'obj/chrome/browser/ntp_tiles/impl/chrome_custom_links_manager_factory.o':'e233a26cbe1ec9847ef2152195ede4d1c0fe7296f87d23fa968bf012ac977da7/355','obj/components/ntp_tiles/ntp_tiles/custom_links_manager_impl.o':'0e44b314e4ee73ec2f7de3e4d5591d1df26b3a5dc9eb3be9402813a6a1a4eee6/355'}
    b.need({x['source']:x['target'] for x in owners if x['target'] in STARTER_TARGETS}==expected and set(prior)==STARTER_TARGETS,'wrong actual two native starter source owners')
    actual={n:witness['outputs'][n] for n in STARTER_TARGETS}
    b.need(all(r['action']=='cxx' and (r['cached'] is True or r['remote'] is True) and r['digest']!=prior[n] and r['step_id'] for n,r in actual.items()),'current two native starter actual strict materialization did not change from verified #2162 input digest')
    urls=[x['url'] for x in starter['starter_sites']];b.need(len(urls)==15,'wrong reviewed starter roster')
    with lib.open('rb') as stream:v['stream_gate'](stream,urls,[])
    b.write(REPORT/'starter-native-current-proof.json',{'actual_strict_current_starter_owner_actions_verified':True,'current':actual,'prior_digests':prior,'actual_objects':{n:new_obj[n] for n in STARTER_TARGETS},'actual_current_link_sha256':b.sha(lib)})

def reviewed_root_actions(metrics,dex,gen):
    specs={
      'native':{'action':'solink','rule':'clang/solink','gn_target':'chrome/android:libchrome','outputs':{n.removeprefix('//out/SandiumM159Full/') for n in gen['native_output']},'digest':'7869bdfac464408d00f941d1bff575e72dd4327e296aa46cfd4ea0d2d1d83b31/354','cmdhash':'x8IakDUr3K+MXMFugCau8FgwOAd0GgsKtSXg83iGi+o='},
      'r8':{'action':'__chrome_android_chrome_public_apk__final_dex___build_toolchain_android_android_clang_arm64__rule','rule':'android/proguard','gn_target':'chrome/android:chrome_public_apk__final_dex','outputs':{n.removeprefix('//out/SandiumM159Full/') for n in dex['outputs']},'digest':'8f4cc5387fec5aee27202556f5af1da102f9dc25f98491c9abc05a200d37266a/353','cmdhash':'+qGDby6bm4Pw3pPkG9UPmUIwSv2W3xwY+Gq33eKv9cw='}}
    admitted={**b.js(HERE/'spc-settings-signed-data/admitted-master-native-root-actions.json'),**b.js(HERE/'spc-settings-signed-data/admitted-master-dex-root-actions.json')}
    native_current=b.js(HERE/'spc-settings-signed-data/semantic-current/master-root-actions.json');b.need(set(native_current)=={'native'},'actual admitted native-only root roster')
    admitted['native']=native_current['native']
    for key,expected in specs.items():
        row=admitted[key];b.need(set(row['outputs'])==expected['outputs'] and all(row[k]==expected[k] for k in ('action','rule','gn_target','cmdhash')),'prior actual master root identity drift')
        expected['digest']=row['digest']
    actual={}
    for mp in metrics:
      with mp.open() as stream:
        for line in stream:
          row=json.loads(line) if line.strip() else {}
          outputs=row.get('outputs')
          if not isinstance(outputs,list):continue
          for key,expected in specs.items():
            if not (set(outputs)&expected['outputs']):continue
            if row.get('no_exec') is True:
                b.need(len(outputs)==len(expected['outputs']) and set(outputs)==expected['outputs'] and not any(row.get(k) is True for k in ('err','scandeps_err','deps_log_err')) and all(row.get(k) in (None,expected[k]) for k in ('action','rule','gn_target','cmdhash')),'invalid exact Full root no-exec line');continue
            b.need(not any(row.get(k) is True for k in ('err','scandeps_err','deps_log_err')) and (row.get('is_remote') is True or row.get('cached') is True) and row.get('is_local') is not True,'actual required link/R8 action was not successful strict remote/cache materialization '+key)
            b.need(key not in actual and len(outputs)==len(expected['outputs']) and set(outputs)==expected['outputs'] and all(row.get(k)==v for k,v in expected.items() if k not in ('outputs','digest')) and re.fullmatch(r'[0-9a-f]{64}/[0-9]+',row.get('digest','')) and ((row['digest']!='4d14c682de43786eb1ee6a0873b7cc142477ef41c0dda92bdcfc193a16ce280f/354' and row['digest']!=expected['digest']) if key=='native' else type(row.get('inputs')) is int and row['inputs']==8616) and row.get('step_id'),'actual current strict fresh root action identity differs '+key)
            actual[key]={k:row.get(k) for k in ('step_id','action','rule','gn_target','outputs','digest','cmdhash','is_remote','cached','inputs')}
    b.need(set(actual)==set(specs),'current genuine link/R8 action materialization absent')
    return actual

def admitted_inventory_order(actual,prior):
    # The settings patch has a set loop for new file insertions, so its
    # resulting row order is not stable across Python hash seeds. Never
    # compare only counts or silently trust a prior inventory: verify each
    # complete unique actual path/hash/mode triple first, then serialize the
    # actual triples in the authenticated #2130 row order.
    def mapped(rows):
        b.need(isinstance(rows,list) and len(rows)==2572,'wrong exact source row count')
        result={}
        for row in rows:
            b.need(isinstance(row,list) and len(row)==3,'invalid source inventory row')
            path,digest,mode=row
            b.need(isinstance(path,str) and path and not Path(path).is_absolute() and '..' not in Path(path).parts and path not in result,'nonunique/unsafe source inventory path')
            b.need((digest is None and mode is None) or (isinstance(digest,str) and re.fullmatch(r'[0-9a-f]{64}',digest) and type(mode) is int and 0<=mode<=0o7777),'invalid exact source hash/mode row '+path)
            result[path]=row
        return result
    current,expected=mapped(actual),mapped(prior)
    b.need(current==expected,'source inventory content/hash/mode differs from reviewed #2130')
    canonical=lambda rows:hashlib.sha256(json.dumps(sorted(rows),separators=(',',':')).encode()).hexdigest()
    b.need(canonical(actual)==canonical(prior)=='02d39f9f9e447416dac329452973d93c9376aa32c8df43297af5c9e22b1b903f','actual canonical source roster differs')
    ordered=[current[r[0]] for r in prior]
    return ordered


def record_partial_canonical(out,metrics,reach,gen,dex,exits,worker_deadline):
    # A truthful non-admission report if the current worker hits its budget.
    seen=set();roots={}
    nativeout={n.removeprefix('//out/SandiumM159Full/') for n in gen['native_output']}
    r8out={n.removeprefix('//out/SandiumM159Full/') for n in dex['outputs']}
    for mp in metrics:
        with mp.open() as stream:
            for line in stream:
                row=json.loads(line) if line.strip() else {};outs=row.get('outputs')
                if not isinstance(outs,list) or row.get('no_exec') is True or any(row.get(k) is True for k in ('err','scandeps_err','deps_log_err')):continue
                if row.get('is_remote') is True or row.get('cached') is True:seen|=set(outs)&reach
                for name,roster in [('native',nativeout),('r8',r8out)]:
                    if set(outs)==roster and len(outs)==len(roster) and (row.get('is_remote') is True or row.get('cached') is True) and row.get('is_local') is not True:
                        roots[name]={'actual_digest':row.get('digest'),'actual_step':row.get('step_id'),'all_declared_outputs_present':all(b.safe(out,n).is_file() for n in roster)}
    if 'native' in roots and roots['native']['all_declared_outputs_present'] and roots['native']['actual_digest']=='4d14c682de43786eb1ee6a0873b7cc142477ef41c0dda92bdcfc193a16ce280f/354':
        native=b.sha(b.safe(out,TARGET));unstripped=b.sha(b.safe(out,UNSTRIPPED));roots['native'].update(native_sha256=native,unstripped_sha256=unstripped,exact_prior_native_bytes_equal=native=='030f71518c8b0e6388221313e74f2333f775543801afa6091ee54e67f8f1b33e' and unstripped=='608ad32965f288271afaa4183e37641b589fd310edcdf0d5a453858c0e8dd998')
    b.write(REPORT/'canonical-partial-budget-proof.json',{'current_strict_remote_or_cache_reachable_objects':len(seen),'total_reachable_objects':len(reach),'actual_root_witnesses':roots,'actual_raw_metric_sha256':{p.name:b.sha(p) for p in metrics},'actual_slice_exits':exits,'remaining_seconds':int(worker_deadline-time.monotonic()),'full_canonical_abi_or_dex_admitted':False,'signing_attempted':False,'apk_produced':False})

def run(head,a,d,r,number):
    ft=full_transport();ns=int(os.environ['M159_FULL_SLICE']);rootpath=rr.WORK/'src'/'out'/b.OUTPUT
    selected=ft['select'](ROOT,HERE,head,number,ns,FULL_CONFIG,rootpath,rr.WORK)
    start_file=ROOT/'.spc-current-job-start';b.need(start_file.is_file() and not start_file.is_symlink(),'missing actual job timing boundary')
    elapsed=time.time()-int(start_file.read_text().strip());b.need(0<=elapsed<58*60,'invalid/exhausted actual job time budget')
    worker_deadline=time.monotonic()+58*60-elapsed;sign_reserve=9*60;proof_reserve=4*60;archive_reserve=ft['ARCHIVE_RESERVE'];public_reserve=ft['COMPLETED_PUBLICATION_RESERVE']
    rr.restore(r);src,proof,_,base=rr.verified_folder(r);out=src/'out'/b.OUTPUT
    apk_before=apk_inventory(out);args=b.sha(out/'args.gn')
    b.need(apk_before['apks/ChromePublic.apk']['sha256']==rr.APK_SHA and args==base['args_sha256'],'wrong original APK or GN args')
    baseline_lib=b.sha(b.safe(out,TARGET));original_unstripped=b.sha(b.safe(out,UNSTRIPPED)) if b.safe(out,UNSTRIPPED).is_file() else None
    b.need(b.sha(b.safe(out,d['target']))==d['old_object_sha256'],'wrong original SAT native object')
    resource=runpy.run_path(str(HERE/'spc-settings-signed-data/linked_resource_gate.py'))
    baseline_capture=rr.WORK/'spc-original-resource-capture'
    baseline_capture.mkdir(exist_ok=False)
    resource['capture_resources'](src,out,rr.WORK/'depot_tools/gn',os.environ.copy(),out/'apks/ChromePublic.apk',baseline_capture,b)
    retained=replay_retained(src,proof,out,d);inventory,rows,verify=replay_spc(src,proof,retained)
    inventory,rows,verify=apply_settings(src,inventory,rows,verify)
    verify()
    current_inventory=inventory
    prior_inventory_path=HERE/'spc-settings-signed-data/admitted-2130-source-postimages.json'
    inventory=admitted_inventory_order(current_inventory,b.js(prior_inventory_path))
    prior_ordered_inventory=inventory
    dd=HERE/'spc-settings-signed-data';changes=b.js(dd/'interim-source-hashes.json')
    before={n:(h,m) for n,h,m in inventory}
    b.need(set(changes)=={'chrome/renderer/chrome_render_frame_observer.cc','chrome/android/java/src/org/chromium/chrome/browser/settings/RawSInlineHelp.java'},'interim source scope differs')
    for n,row in changes.items():
        p=b.safe(src,n);b.need(before[n]==(row['pre_sha256'],row['mode']) and b.sha(p)==row['pre_sha256'] and stat.S_IMODE(p.stat().st_mode)==row['mode'],'wrong exact #2136 interim preimage '+n)
    for n in ('interim-renderer.patch','interim-help.patch'):exact_patch(src,dd/n)
    for n,row in changes.items():
        p=b.safe(src,n);b.need(b.sha(p)==row['post_sha256'],'wrong exact interim postimage '+n);p.chmod(row['mode'])
    inventory=[[n,changes[n]['post_sha256'] if n in changes else h,m] for n,h,m in inventory]
    rows={**rows,**{n:{**rows[n],'post_sha256':v['post_sha256']} for n,v in changes.items()}}
    prior7=b.js(dd/'prior-2137-actual-source-postimages.json')
    b.need(inventory==prior7,'exact actual prior #2137 ordered source inventory replay differs')
    prior7inventory=inventory
    repair=b.js(dd/'repair-source-hashes.json')
    name='chrome/renderer/chrome_render_frame_observer.cc'
    b.need(set(repair)=={name} and repair[name]['pre_sha256']==changes[name]['post_sha256'] and repair[name]['mode']==changes[name]['mode']==384,'wrong native-only repair admission')
    p=b.safe(src,name);b.need(b.sha(p)==repair[name]['pre_sha256'] and stat.S_IMODE(p.stat().st_mode)==repair[name]['mode'],'native-only prior #2137 source drift')
    exact_patch(src,dd/'repair-renderer.patch');b.need(b.sha(p)==repair[name]['post_sha256'],'wrong native-only postimage');p.chmod(repair[name]['mode'])
    inventory=[[n,repair[n]['post_sha256'] if n in repair else h,m] for n,h,m in inventory]
    rows={**rows,name:{**rows[name],'post_sha256':repair[name]['post_sha256']}}
    master=b.js(dd/'master-source-hashes.json')
    before={n:(h,m) for n,h,m in inventory}
    b.need(len(master)==19 and set(master)-set(rows)=={'chrome/android/java/res/values/raws_global_shield_strings.xml','chrome/android/java/src/org/chromium/chrome/browser/settings/RawSAdRuleBackupSettings.java','chrome/browser/raws/raw_element_rules.h','chrome/browser/raws/raw_user_network_rules_profile.h'},'wrong exact typed master source scope')
    for n,row in master.items():
        p=b.safe(src,n);b.need(before[n]==(row['pre_sha256'],row['mode']) and b.sha(p)==row['pre_sha256'] and stat.S_IMODE(p.stat().st_mode)==row['mode'],'exact master preimage differs '+n)
    exact_patch(src,dd/'master.patch')
    for n,row in master.items():
        p=b.safe(src,n);b.need(b.sha(p)==row['post_sha256'],'exact master postimage differs '+n);p.chmod(row['mode'])
    inventory=[[n,master[n]['post_sha256'] if n in master else h,m] for n,h,m in inventory]
    rows={**rows,**master}
    n='chrome/renderer/chrome_render_frame_observer.cc';p=b.safe(src,n);minimal=b.js(dd/'master-minimal-two-modules-hashes.json')
    b.need(set(minimal)=={n} and minimal[n]['pre_sha256']==master[n]['post_sha256']==b.sha(p) and minimal[n]['mode']==384==stat.S_IMODE(p.stat().st_mode),'initial split minimal renderer preimage mismatch')
    original=p.read_bytes();exact_patch(src,dd/'master-minimal-two-modules.patch');b.need(b.sha(p)==minimal[n]['post_sha256'],'initial split minimal renderer postimage mismatch');p.chmod(384)
    def outside_minimal(raw):
        pattern=rb'R"SANDIUMCLEANJS\(.*?\)SANDIUMCLEANJS"'
        b.need(len(re.findall(pattern,raw,re.S))==1,'wrong exact minimal cleanup raw literal')
        return re.sub(pattern,b'<JS>',raw,flags=re.S)
    b.need(outside_minimal(original)==outside_minimal(p.read_bytes()),'initial split minimal renderer changed outside isolated cleanup JS')
    inventory=[[n,minimal[n]['post_sha256'] if n in minimal else h,m] for n,h,m in inventory]
    rows={**rows,**minimal}
    frozen_inventory=b.js(dd/'admitted-master-source-postimages.json')
    b.need(inventory==frozen_inventory,'exact #2138 source inventory differs')
    if POST_MASTER_BODY:
        n='chrome/renderer/chrome_render_frame_observer.cc';p=b.safe(src,n);spec=b.js(dd/'post-master-renderer-input.json')
        b.need(spec['base_full_sha256']==minimal[n]['post_sha256']==b.sha(p)=='76df0009b07ea2dac3dc4abf93160f59eec58f761a559fa4f041f9587fcb420d' and spec['mode']==384==stat.S_IMODE(p.stat().st_mode) and spec['post_full_sha256'] is None and spec['actual_worker_computes_post_full_sha256'] is True,'wrong exact #2140 renderer full source preimage/mode')
        original=p.read_bytes();new_js=(dd/'post-master-renderer-js.js').read_bytes();b.need(b.digest(new_js)==spec['new_js_sha256'],'wrong exact admitted JS bytes')
        replace=runpy.run_path(str(dd/'replace_held_literal.py'));new=replace['transform'](original,new_js)
        p.write_bytes(new);h=b.sha(p);b.need(p.read_bytes()==new and h!=spec['base_full_sha256'] and stat.S_IMODE(p.stat().st_mode)==384,'wrong updated renderer bytes/mode')
        body={n:{'pre_sha256':spec['base_full_sha256'],'post_sha256':h,'mode':384}}
        renderer_materialization={'schema':'sandium-exact-renderer-literal-transform-v1','source':n,'pre_sha256':spec['base_full_sha256'],'post_sha256':h,'old_js_sha256':spec['old_js_sha256'],'new_js_sha256':spec['new_js_sha256'],'css_sha256':spec['css_sha256'],'only_raw_js_changed':True,'full_reverse_verified':True,'mode':384}
        inventory=[[n,body[n]['post_sha256'] if n in body else h,m] for n,h,m in inventory]
        rows={**rows,**body}
    semantic=dd/'semantic-current';native_proof=runpy.run_path(str(semantic/'admit_genuine_native.py'))['gate'](semantic)
    b.need(inventory==b.js(semantic/'prior-2150-source-postimages.json'),'exact pre-About prior #2150 source replay mismatch')
    semtmp=rr.WORK/'semantic-source-evidence'
    b.need(not semtmp.exists(),'stale semantic source proof')
    helper=runpy.run_path(str(semantic/'admit_semantic_source.py'))
    result=helper['apply'](src,semantic,semtmp)
    b.need(b.sha(semtmp/'semantic-source-admission.json')==b.sha(semantic/'semantic-source-admission.json') and b.sha(semtmp/'semantic-source-postimages.json')==b.sha(semantic/'actual-source-postimages.json'),'current exact source transform differs from independent fresh native checkpoint')
    inventory=b.js(semtmp/'semantic-source-postimages.json');header_rows=b.js(semantic/'header-roster.json')
    semantic_renderer={'pre_sha256':result['renderer_full_pre_sha256'],'post_sha256':result['renderer_full_post_sha256'],'mode':result['renderer_mode']}
    rows={**rows,**header_rows,'chrome/renderer/chrome_render_frame_observer.cc':semantic_renderer}
    generic=dd/'generic-current';gtemp=rr.WORK/'combined-source-evidence';b.need(not gtemp.exists(),'stale combined source proof')
    combined=runpy.run_path(str(generic/'apply_generic_source.py'))['apply'](src,generic,semantic,gtemp)
    inventory=b.js(gtemp/'combined-source-postimages.json')
    rows={**rows,'chrome/renderer/chrome_render_frame_observer.cc':{'pre_sha256':combined['renderer_full_pre_sha256'],'post_sha256':combined['renderer_full_post_sha256'],'mode':384}}
    spc_inventory=inventory
    uihelper=runpy.run_path(str(dd/'combined-full-ui/apply_full_ui.py'));inventory,uirows=uihelper['apply'](src,inventory,dd,b,exact_patch);rows={**rows,**uirows}
    def verify():
        for n,h,m in inventory:
            p=b.safe(src,n);b.need((p.is_file() and b.sha(p)==h and stat.S_IMODE(p.stat().st_mode)==m) if h is not None else not p.exists(),'interim unexpected product source drift '+n)
    verify()
    source_order_receipt={'schema':'sandium-exact-source-inventory-order-v1','prior_raw_sha256':b.sha(prior_inventory_path),'actual_original_order_sha256':hashlib.sha256((json.dumps(current_inventory,sort_keys=True,indent=2)+'\n').encode()).hexdigest(),'canonical_sorted_sha256':'02d39f9f9e447416dac329452973d93c9376aa32c8df43297af5c9e22b1b903f','unique_path_hash_mode_rows':len(spc_inventory),'only_order_normalized':True,'actual_source_verified':True}
    sealed_out=rr.WORK/'sealed-original-M159-output'
    b.need(not sealed_out.exists() and not sealed_out.is_symlink(),'unexpected sealed original directory')
    arg_bytes=(out/'args.gn').read_bytes();arg_mode=stat.S_IMODE((out/'args.gn').stat().st_mode)
    out.rename(sealed_out);out.mkdir()
    (out/'args.gn').write_bytes(arg_bytes);(out/'args.gn').chmod(arg_mode)
    b.need(list(out.iterdir())==[out/'args.gn'] and b.sha(out/'args.gn')==args,'fresh canonical output not only args')
    restore_result=ft['restore'](selected,out,src,ROOT,HERE,worker_deadline-archive_reserve-120) if selected else None
    def seal_ok():
        return apk_inventory(sealed_out)==apk_before and fresh_apk_empty(out) and b.sha(sealed_out/TARGET)==baseline_lib and b.sha(sealed_out/'args.gn')==args
    b.need(seal_ok(),'sealed original outputs differ')
    REPORT.mkdir(parents=True,exist_ok=False)
    if restore_result:b.write(REPORT/'full-refresh-restore.json',restore_result)
    b.write(REPORT/'actual-post-master-renderer-materialization.json',renderer_materialization)
    for fn in ('semantic-source-admission.json','semantic-source-postimages.json'):shutil.move(str(semtmp/fn),REPORT/fn)
    semtmp.rmdir()
    for fn in ('combined-source-admission.json','combined-source-postimages.json'):shutil.move(str(gtemp/fn),REPORT/fn)
    gtemp.rmdir()
    for pth in baseline_capture.iterdir():
        b.need(pth.is_file() and not pth.is_symlink(),'invalid baseline resource evidence')
        shutil.move(str(pth),REPORT/pth.name)
    baseline_capture.rmdir()
    initial={'canonical_out':str(out),'sealed_original_out':str(sealed_out),'only_args_initial':True,'args_sha256':args,'sealed_apk':apk_before,'sealed_native_sha256':baseline_lib,'no_restored_local_output_state_reused':True}
    if selected:b.need(b.js(selected['workspace']/'proof/fresh-output-proof.json')==initial,'same-current-workflow original fresh absence proof differs')
    b.write(REPORT/'fresh-output-proof.json',initial)
    b.write(REPORT/'prior-2136-source-postimages.json',prior_ordered_inventory)
    b.write(REPORT/'prior-2137-source-postimages.json',prior7inventory)
    b.need(b.sha(REPORT/'prior-2137-source-postimages.json')==b.sha(dd/'prior-2137-actual-source-postimages.json'),'prior #2137 exact raw source serialization differs')
    b.write(REPORT/'spc-pre-ui-source-postimages.json',spc_inventory);b.write(REPORT/'actual-source-postimages.json',inventory)
    cp=b.js(generic/'actual-2162-native-proof.json');ci=b.js(generic/'prior-2162-independent-native-index.json')
    b.need(ci['proof']==cp and ci['native_compile_all_gates_verified'] is True and ci['transport_verified'] is False and ci['raw']['witnessed_count']==39720 and ci['raw']['local_count']==172 and ci['raw']['remote_count']==39548 and cp['checkout']==FAILED_2162 and cp['abi_safe_link_verified'] is True and cp['native_full_link_verified'] is True and cp['source_inventory_sha256']==b.sha(REPORT/'spc-pre-ui-source-postimages.json')==b.sha(generic/'actual-2161-source-postimages.json') and cp['combined_source_admission_sha256']==b.sha(REPORT/'combined-source-admission.json')==b.sha(generic/'actual-2161-combined-source-admission.json') and cp['args_sha256']==args,'exact actual same-source prior #2162 full native proof drift')

    b.need(b.sha(REPORT/'spc-pre-ui-source-postimages.json')==combined['actual_source_inventory_sha256']==b.sha(REPORT/'combined-source-postimages.json') and b.sha(REPORT/'actual-source-postimages.json')==b.sha(dd/'combined-full-ui/expected-combined-source-postimages.json'),'actual combined source inventory serialization differs')
    source_order_receipt['actual_admitted_order_sha256']=b.sha(REPORT/'prior-2136-source-postimages.json')
    b.need(source_order_receipt['actual_admitted_order_sha256']==source_order_receipt['prior_raw_sha256'],'source inventory exact admitted serialization differs')
    b.write(REPORT/'source-inventory-order-proof.json',source_order_receipt)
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
    if not selected:run_logged([str(gn),'gen',str(out)],REPORT/'gn-gen.log',phase='spc-gn-regenerate',cwd=src,env=env,check=True)
    else:
        stock,_,_,_=ft['mods'](HERE,ROOT);mtime_result=stock['source_mtime_restore'](src,inventory,b.js(selected['workspace']/'proof/source-mtime-proof.json'),expected_source_sha256=ft['SOURCE']);b.write(REPORT/'source-mtime-restore.json',mtime_result)
    b.need(b.sha(out/'args.gn')==args,'GN modified exact arguments')
    order=b.safe(ROOT,'ci/upgrade159/stage_public_arm64_orderfile_m159.py')
    run_logged([sys.executable,str(order),str(src),'--verify-gn',str(gn),'--out',str(out)],REPORT/'orderfile-gn.log',phase='spc-orderfile-link',cwd=src,env=env,check=True)
    gen=action_graph(src,out,env,REPORT/'graph-before');b.write(REPORT/'direct-action-graph.json',gen)
    dex=exporter.resolve_graph(src,out,rr.WORK/'depot_tools');b.write(REPORT/'dex-graph.json',dex)
    b.need(dex['compile_target'].endswith('.r8dex.jar') and dex['compile_target'] in dex['jar_paths'],'wrong exact final R8 target')
    ensure_no_apk_inputs(src,out,[TARGET,dex['compile_target']])
    before_gen=generated_roster(src,out,gen,True)
    if selected:
        for n,v in before_gen.items():
            x=n.removeprefix('//out/SandiumM159Full/');prior=selected['manifest']['entries'].get(x);b.need((v is None and prior is None) or (v is not None and prior is not None and v['sha256']==prior['sha256'] and v['bytes']==prior['bytes']),'actual restored generated checkpoint drift '+n)
        before_gen=b.js(selected['workspace']/'proof/generated-before.json')
    b.need(all(v is None for v in before_gen.values()),'first current canonical output already has generated ABI files');b.write(REPORT/'generated-before.json',before_gen)

    direct_sources=sorted({p for p in rows if p.endswith('.cc')}|{p for p in retained if p.endswith('.cc')})
    b.need(len(direct_sources)==13,'wrong 9 SPC + 2 retained SAT native source count')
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
    prior_reach=b.js(dd/'admitted-master-native-reachable.json')
    b.need(prior_reach==b.js(semantic/'native-production-reachable.json') and prior_reach['root']==TARGET and prior_reach['input_sha256']==input_sha and prior_reach['objects']==sorted(reach) and set(requested)==set(prior_reach['required_targets'])|STARTER_TARGETS,'master actual full native owner topology differs unexpectedly')
    absent={'root':TARGET,'reachable_count':len(reach),'all_absent':True,'reachable_sha256':b.digest(json.dumps(sorted(reach),separators=(',',':')).encode())}
    if selected:
        b.need(b.js(selected['workspace']/'proof/fresh-native-absent-before.json')==absent,'actual first fresh absence proof drift')
    else:b.need(all(not b.safe(out,n).exists() for n in reach),'fresh reachable object existed before build')
    old_obj={n:b.sha(b.safe(sealed_out,n)) if b.safe(sealed_out,n).is_file() else None for n in mandatory}
    b.write(REPORT/'fresh-native-absent-before.json',absent);b.write(REPORT/'native-object-preimages.json',old_obj)
    b.write(REPORT/'native-production-reachable.json',{'root':TARGET,'input_sha256':input_sha,'objects':sorted(reach),'required_targets':requested})
    forced=set(mandatory)|{n.removeprefix('//out/'+out.name+'/') for n in gen['native_output']+dex['outputs']+gen['generated']}
    fast=runpy.run_path(str(dd/'fast-ui/fast_ui_gate.py'));next_ui=runpy.run_path(str(dd/'next-ui/next_ui_gate.py'));uiplan=fast['plan'](src,out,env,gn_desc,single,dd/'fast-ui',REPORT);next_plan=next_ui['extend_plan'](src,out,env,gn,gn_desc,single,dd/'next-ui',REPORT,uiplan);b.write(REPORT/'next-ui-merged-owner-plan.json',uiplan)
    ui_outputs={n for v in uiplan['owners'].values() for n in v['outputs']};b.need(not forced&ui_outputs,'UI owner output overlap with current native/R8');forced|=ui_outputs
    if selected:
        b.need(b.js(selected['workspace']/'proof/fresh-forced-output-roster.json')==sorted(forced),'actual initial forced output proof drift')
        for name in ('actual-source-postimages.json','native-production-reachable.json','direct-action-graph.json','dex-graph.json','actual-native-owner-edges.json','fresh-output-proof.json','fresh-native-absent-before.json','generated-before.json','spc-pre-ui-source-postimages.json','next-ui-merged-owner-plan.json'):
            b.need(b.sha(REPORT/name)==b.sha(selected['workspace']/'proof'/name),'actual current Full continuation static graph/source drift '+name)
    else:b.need(all(not b.safe(out,n).exists() for n in forced),'fresh native/R8/generated output unexpectedly already exists')
    b.write(REPORT/'fresh-forced-output-roster.json',sorted(forced))
    required=set(reach)|forced|{'apks/ChromePublic.apk'}
    metrics,exits=ft['carry_proof'](selected,REPORT) if selected else ([],[])
    audit_rows=[audit(mp,require_fresh=False) for mp in metrics]
    if selected:b.need(audit_rows==b.js(selected['workspace']/'proof/remote-audits.json'),'actual cumulative prior strict remote audit differs')
    prev=selected['receipt_sha256'] if selected else None
    def retain(phase,remaining):
        verify();b.need(seal_ok(),'private unsigned current Full source/seal drift')
        record_partial_canonical(out,metrics,reach,gen,dex,exits,worker_deadline)
        if not (REPORT/'remote-audits.json').exists():b.write(REPORT/'remote-audits.json',audit_rows)
        st=ft['status'](phase,ns,exits,remaining,metrics,prev);b.write(REPORT/'full-refresh-status.json',st)
        b.need(ns<ft['LAST'],'HOLD: bounded last Full slice incomplete; actual compact progress retained, no signer')
        stock,_,_,_=ft['mods'](HERE,ROOT);b.write(REPORT/'source-mtime-proof.json',stock['source_mtime_capture'](src,inventory,expected_source_sha256=ft['SOURCE']))
        ft['archive'](out=out,src=src,report=REPORT,dest=ft['stage'](ROOT,ns),root=ROOT,here=HERE,deadline=worker_deadline,idn=ft['identity'](head,number,ns,FULL_CONFIG),phase=phase,required=required,backup=b,ninja=rr.WORK/'depot_tools/ninja',proof_nameset=ft['proof_names'](st))
    targets=[dex['compile_target']]+requested+sorted(n.removeprefix('//out/'+out.name+'/') for n in gen['generated'])+sorted({n for v in uiplan['owners'].values() for n in v['targets']})
    if selected and selected['status']['phase']=='compiler_complete':
        # Prior unique actual materializations and whole output state are authenticated.
        # Require a genuine no-action dry-run in this worker, never count it as compilation.
        full_offline_zero(src,out,[TARGET]+targets,REPORT,b)
        b.need(exits[-1]==0,'prior compiler complete receipt lacks actual successful invocation')
    else:
        i=len(metrics)+1;mp=REPORT/('metrics-slice-'+str(i)+'.jsonl');lp=REPORT/('compile-slice-'+str(i)+'.log')
        reserve=archive_reserve if ns<ft['LAST'] else public_reserve+sign_reserve+proof_reserve
        budget=min(2400,int(worker_deadline-time.monotonic()-reserve));b.need(budget>=120,'HOLD: no measured stock Full compile/persistence reserve')
        result=run_logged(remote_command(out,str(mp),TARGET,budget,m159_extended=True)+targets,lp,phase='spc-stock-full-refresh-slice-'+str(ns),cwd=src,env=env)
        remaining=0
        if result.returncode==124:
            summaries=re.findall(r'Build Failure: \d+ done, (\d+) failed, (\d+) remaining',lp.read_text());b.need(summaries and summaries[-1][0]=='0' and int(summaries[-1][1])>0,'not a clean bounded strict Full continuation');remaining=int(summaries[-1][1])
        else:result.check_returncode()
        audit_rows.append(audit(mp,require_fresh=False));metrics.append(mp);exits.append(result.returncode)
        verify();b.need(seal_ok() and b.sha(out/'args.gn')==args,'current Full compile altered original APK or args')
        if result.returncode==124:retain('slice_expired',remaining);return
    b.write(REPORT/'remote-audits.json',audit_rows)
    outrows={}
    for n in sorted(x.removeprefix('//out/'+out.name+'/') for x in dex['outputs']):
        q=b.safe(out,n);st=q.lstat();b.need(stat.S_ISREG(st.st_mode) and not q.is_symlink() and 0<=st.st_size<=512*1024**2,'actual Full R8 output unsafe/missing '+n);outrows[n]={'sha256':b.sha(q),'bytes':st.st_size,'mode':stat.S_IMODE(st.st_mode)}
    b.need(len(outrows)==6 and sum(v['bytes'] for v in outrows.values())<=2*1024**3,'actual current Full R8 output roster/size')
    b.write(REPORT/'current-full-r8-output-capture.json',{'actual_source_inventory_sha256':b.sha(REPORT/'actual-source-postimages.json'),'actual_current_dex_graph_sha256':b.sha(REPORT/'dex-graph.json'),'actual_output_files':outrows,'output_equivalence_verified':False,'signing_attempted':False})
    if selected and selected['status']['compiler_complete']:b.need(b.sha(REPORT/'current-full-r8-output-capture.json')==b.sha(selected['workspace']/'proof/current-full-r8-output-capture.json'),'restored complete actual R8 capture drift')
    # Full producer only: a genuinely finished compiler state may be continued
    # on the next stock slice if stock sign + completed cache reserve is too small.
    stock_deadline=worker_deadline-public_reserve
    if stock_deadline-time.monotonic()<sign_reserve+proof_reserve and ns<ft['LAST'] and worker_deadline-time.monotonic()>=archive_reserve:
        retain('compiler_complete',0);return
    b.need(stock_deadline-time.monotonic()>=sign_reserve+proof_reserve,'HOLD: measured remaining worker time insufficient even for safe original stock verification')
    try:
        lib=b.safe(out,TARGET);unstripped=b.safe(out,UNSTRIPPED)
        native_sha=b.sha(lib);unstripped_sha=b.sha(unstripped)
        b.need(native_sha!=baseline_lib and unstripped_sha!=original_unstripped,'full native link did not change')
        elf=elf64_arm64_shared(lib);elf64_arm64_shared(unstripped)
        material=metric_materialization(metrics,reach);b.write(REPORT/'native-materialization.json',material)
        b.need(material['native_link_output_actions'],'no actual full native link output action witnessed')
        new_obj={t:b.sha(b.safe(out,t)) for t in mandatory}
        b.write(REPORT/'native-object-postimages.json',new_obj)
        b.need(native_sha!=cp['native_link_sha256'] and unstripped_sha!=cp['unstripped_sha256'] and {n:h for n,h in new_obj.items() if n not in STARTER_TARGETS}==b.js(generic/'prior-2162-native-object-postimages.json') and b.sha(generic/'prior-2162-native-object-postimages.json')==cp['native_object_postimages_sha256'] and STARTER_TARGETS<=set(new_obj),'actual exact complete #2162 same-source native bytes or mandatory objects differ')
    
        direct_targets={x['target'] for x in owners if x['source'] in direct_sources}
        b.need(mandatory<=set(material['materialized_objects']),'mandatory exact direct/generated owners failed to materialize')
        # A generated implementation can compile to identical bytes when only its
        # generated header changed; exact new input/action digest materialization,
        # not binary inequality alone, is required for those generated owners.
        # Retained SAT source bytes and linked markers are exact. ABI header changes
        # can alter their object bytes; don't require prior object equality blindly.
        prior=b.js(b.safe(ROOT,a['final_verifier']['prior_gates_path']))
        positive=prior['linked_native_required']+['AttemptManager::TcpUnblockedSlowQuic','fanboy-cookiemonster']+TRACE_REQUIRED+HYBRID_REQUIRED+ENTRY_REQUIRED+GENERAL_REQUIRED+EXT_REQUIRED+['sandium.site_page_cleanup_disabled','data-sandium-page-cleanup-v1','sandium.spc_learned_master']
        with lib.open('rb') as stream:v['stream_gate'](stream,positive,prior['linked_native_forbidden']+TRACE_FORBIDDEN)
        after_gen=generated_roster(src,out,gen);b.write(REPORT/'generated-after.json',after_gen)
        changed_gen=set(after_gen)
        mojo_headers={n for n in gen['generated'] if '/navigation/navigation_params.mojom' in n and n.endswith('.h')}
        b.need(any(n in changed_gen and b'raws_page_cleanup_policy' in logical_file(src,out,n).read_bytes() for n in mojo_headers),'generated Mojom bool not observed')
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
        generated_targets={n.removeprefix('//out/'+out.name+'/') for n in gen['generated']}
        local_edges=review_local_graph(out,gen,reach,generated_targets);b.write(REPORT/'reviewed-local-action-owners.json',local_edges)
        b.need(local_edges==b.js(dd/'admitted-master-local-owners.json'),'actual 172 local ASM/JNI owner graph differs')
        local_bytes={n:{'output_sha256':b.sha(b.safe(out,n)),'output_bytes':b.safe(out,n).stat().st_size} for n in local_edges}
        b.need(local_bytes==b.js(dd/'admitted-master-local-bytes.json')==b.js(semantic/'native-actual-raw-reduction.json')['local_output_bytes'] and local_edges==b.js(semantic/'reviewed-local-action-owners.json'),'actual 172 local ASM/JNI output bytes differ')
        b.write(REPORT/'incremental-local-output-bytes.json',local_bytes)
        present={x for x in reach|generated_targets if b.safe(out,x).is_file() and b.safe(out,x).stat().st_size>0}
        missing_files=(reach|generated_targets)-present
        b.write(REPORT/'full-fresh-output-completeness.json',{'total':len(reach|generated_targets),'present':len(present),'missing_files':sorted(missing_files)})
        witness=full_fresh_materialization(metrics,reach,generated_targets,local_edges,out);b.write(REPORT/'full-fresh-materialization.json',witness)
        b.need(not missing_files and len(reach)==39697 and len(generated_targets)==23 and len(present)==39720,'actual master production graph files incomplete')
        actions=reviewed_root_actions(metrics,dex,gen);b.write(REPORT/'incremental-root-actions.json',actions);verify_starter_current(witness,owners,new_obj,lib,dd,v,b)
        prev=b.js(dd/'admitted-master-unsigned-proof.json');pdex=b.js(dd/'admitted-master-dex-receipt.json')
        prior_obj=b.js(dd/'admitted-master-native-objects.json');renderer='obj/chrome/renderer/renderer/chrome_render_frame_observer.o'
        previous=b.js(semantic/'native-object-postimages.json');b.need(set(new_obj)==set(prior_obj)|STARTER_TARGETS and set(prior_obj)==set(previous) and {n for n in previous if new_obj[n]!=previous[n]}=={renderer},'actual fresh combined changed beyond exact renderer mandatory object')
        b.write(REPORT/'combined-mandatory-object-delta.json',{'changed':[renderer],'all_other_mandatory_object_bytes_equal_fresh_2154':True,'prior':previous,'current':new_obj})
        b.need(native_sha!=native_proof['native_link_sha256'] and unstripped_sha!=native_proof['unstripped_sha256'] and args==native_proof['args_sha256'],'actual combined fresh native did not change or args drift')
        b.need(after_gen==b.js(dd/'admitted-master-generated.json')==b.js(semantic/'generated-after.json') and gen==b.js(dd/'admitted-master-action-graph.json')==b.js(semantic/'direct-action-graph.json') and [x for x in owners if x['target'] not in STARTER_TARGETS]==b.js(dd/'admitted-master-owner-edges.json')==b.js(semantic/'actual-native-owner-edges.json'),'actual master generated/owner graph differs')
        b.need(dex==b.js(dd/'admitted-master-dex-graph.json')==b.js(semantic/'dex-graph.json'),'actual current R8 graph differs');current_ui=fast['verify_owners'](src,out,uiplan,metrics,dd/'fast-ui',b,REPORT);next_ui['verify_new_outputs'](src,out,dd/'next-ui',next_plan,current_ui,fast,b,REPORT)
        b.need(dexproof['actual_source_postimages_sha256']==b.sha(REPORT/'actual-source-postimages.json') and all(dexproof[k]==pdex[k] for k in ('jdk_release_sha256','profgen_jars_sha256','args_sha256','chromium','depot')),'actual current DEX source/tool identity differs')
        zero=zero_action_reuse(src,out,native_sha,new_obj,apk_before,args,sealed_out);b.write(REPORT/'offline-native-reuse.json',zero)
        closure=fresh_closure(reach,generated_targets,witness,missing_files,zero['zero_action_reuse_verified'],bool(material['native_link_output_actions']),seal_ok());b.write(REPORT/'abi-closure.json',closure)
        b.need(closure['abi_safe_link_verified'],'HOLD: current same-worker full fresh native graph closure incomplete')
        verify();b.need(zero['zero_action_reuse_verified'] and seal_ok() and b.sha(out/'args.gn')==args and b.sha(lib)==native_sha and b.sha(unstripped)==unstripped_sha and all(b.sha(b.safe(out,t))==h for t,h in new_obj.items()),'actual native/DEX or immutable original seal drift')
        b.write(REPORT/'master-incremental-reproduction.json',{'schema':'sandium-m159-spc-full-refresh-stock-reproduction-v1','prior_2162_native_proof_sha256':b.sha(generic/'actual-2162-native-proof.json'),'prior_2162_independent_index_sha256':b.sha(generic/'prior-2162-independent-native-index.json'),'actual_current_starter_native_link_and_protected_spc_objects_verified':True,'checkout':head,'parent':FULL_PARENT,'pipeline':number,'fresh_full_graph_replayed_current_workflow':True,'actual_full_refresh_slices':ns,'actual_compiler_invocations':len(metrics),'actual_fresh_stock_link_and_r8_materialized':True,'prior_semantic_native_checkpoint':native_proof['checkout'],'prior_semantic_native_proof_sha256':b.sha(semantic/native_proof['native_lane_proof_filename']),'native_actual_index_sha256':b.sha(semantic/'native-actual-index.json'),'current_fresh_abi_proof_sha256':b.sha(REPORT/'abi-closure.json'),'fresh_materialization_sha256':b.sha(REPORT/'full-fresh-materialization.json'),'combined_source_admission_sha256':b.sha(REPORT/'combined-source-admission.json'),'actual_reachable_output_count':len(present),'zero_action_reuse_verified':True,'current_root_action_receipt_sha256':b.sha(REPORT/'incremental-root-actions.json'),'actual_local_output_bytes_sha256':b.sha(REPORT/'incremental-local-output-bytes.json'),'source_inventory_sha256':b.sha(REPORT/'actual-source-postimages.json'),'native_link_sha256':native_sha,'unstripped_sha256':unstripped_sha,'dex_export_receipt_sha256':b.sha(REPORT/'dex-export-receipt.json'),'dex_sha256':dexproof['dex_sha256'],'original_apk_unchanged':True,'apk_produced':False,'signing_attempted':False,'runtime_verified':False})
        remaining=int(stock_deadline-time.monotonic());b.write(REPORT/'fresh-stock-budget-checkpoint.json',{'remaining_seconds_before_stock':remaining,'stock_reserve_seconds':sign_reserve,'actual_full_canonical_native_and_r8_verified':True,'stock_signing_admissible_by_deadline':remaining>=sign_reserve,'signing_attempted':False})
        # Deadline-only shortage is handled outside the proof exception path.
    except (ValueError,OSError,subprocess.CalledProcessError) as exc:
        print('FULL_CURRENT_COMPILER_PROOF_HELD '+type(exc).__name__+': '+str(exc)[:1000],flush=True)
        if ns<ft['LAST'] and worker_deadline-time.monotonic()>=archive_reserve:
            retain('review_hold',0);return
        raise
    if remaining<sign_reserve:
        if ns<ft['LAST'] and worker_deadline-time.monotonic()>=archive_reserve:retain('compiler_complete',0);return
        raise ValueError('HOLD: insufficient original stock signer reserve and no safe continuation')
    b.write(REPORT/'full-ui-dex-admission.json',{'schema':'sandium-spc-full-ui-current-dex-admission-v1','checkout':head,'actual_current_full_spc_native_graph_and_exact_link_bytes_verified':True,'actual_native_owners_JNI_local_unchanged':True,'actual_current_r8_root_verified':True,'actual_source_resource_delta_verified':True,'original_apk_unchanged':True,'apk_produced':False,'signing_attempted':False,'dex_export_receipt_sha256':b.sha(REPORT/'dex-export-receipt.json'),'source_inventory_sha256':b.sha(REPORT/'actual-source-postimages.json'),'dex_sha256':dexproof['dex_sha256']})
    current_art=HERE/'spc-settings-current-art'
    b.need(not current_art.exists(),'stale current ART data')
    derive=runpy.run_path(str(dd/'combined-full-ui/derive_full_ui_wrapper.py'))
    derive['derive_current'](src=src,root=ROOT,here=HERE,report=REPORT,data=dd,current=current_art,b=b,env=env)
    art_export=REPORT/'current-art';art_export.mkdir(exist_ok=False)
    art_names={'derived-profile.txt','derived-exact-dex.json','equivalence-report.json','audit.tsv','baseline.prof','profile-roundtrip.json','profgen-final.json','dex-receipt.json'}
    b.need({p.name for p in current_art.iterdir()}==art_names,'wrong current ART output roster')
    for n in sorted(art_names):
        p=b.safe(current_art,n);dest=art_export/n;shutil.copyfile(p,dest);b.need(b.sha(p)==b.sha(dest),'current ART export copy drift')
    if stock_deadline-time.monotonic()<10*60:
        if ns<ft['LAST'] and worker_deadline-time.monotonic()>=archive_reserve:retain('compiler_complete',0);return
        raise ValueError('HOLD: insufficient post-ART original stock signer reserve')
    def verify_pre_stock_native():
        receipt=zero_action_reuse(src,out,native_sha,new_obj,apk_before,args,sealed_out,log_name='pre-stock-offline-native-dryrun.log')
        b.need(receipt['zero_action_reuse_verified'] is True and receipt['sealed_outputs_unchanged'] is True and int(stock_deadline-time.monotonic())>=7*60,'HOLD: actual pre-stock zero-action/native deadline proof failed')
        b.write(REPORT/'pre-stock-offline-native-reuse.json',receipt);return receipt
    signed=runpy.run_path(str(dd/'master_signed_stage.py'))
    signed['signed_finish'](src=src,out=out,sealed_out=sealed_out,proof=proof,inventory=inventory,original=a,here=HERE,root=ROOT,report=REPORT,number=number,head=head,env=env,b=b,f=f,gen=gen,dex=dex,new_obj=new_obj,native_sha=native_sha,unstripped_sha=unstripped_sha,verify=verify,seal_ok=seal_ok,source_rows=rows,original_unsigned=REPORT/'master-incremental-reproduction.json',current_art=current_art,metric_materialization=metric_materialization,remote_command=remote_command,run_logged=run_logged,audit=audit,action_graph=action_graph,prior_verifier=b.safe(ROOT,a['final_verifier']['path']),worker_deadline=stock_deadline,verify_pre_stock_native=verify_pre_stock_native)
    ft['mark_done'](ROOT,head,number,ns,FULL_CONFIG,REPORT)


def full_transport():
    p=HERE/'spc-settings-signed-data/generic-current/full_refresh_transport.py';b.need(b.sha(p)==FULL_HELPER_SHA,'wrong exact Full helper');return runpy.run_path(str(p))

def full_offline_zero(src,out,targets,report,b):
    env={k:v for k,v in os.environ.items() if not any(x in k.upper() for x in ('TOKEN','PASSWORD','SECRET','API_KEY','CREDENTIAL','AUTH','KEYSTORE','SIGNING','SSH_'))};env['DEPOT_TOOLS_UPDATE']='0'
    binary=b.safe(src,'third_party/siso/cipd/siso')
    with tempfile.TemporaryDirectory(prefix='stock-full-offline-') as logs:
        q=subprocess.run([str(binary),'ninja','-C',str(out),'-offline','-n','-config','googlechrome,remote-link','-log_dir',os.path.relpath(logs,out)]+list(dict.fromkeys(targets)),cwd=src,env=env,text=True,capture_output=True,timeout=180)
    raw=q.stdout+'\n'+q.stderr;b.need(q.returncode==0 and len(raw.encode())<=4*1024**2,'actual resumed current compiler offline dryrun failed')
    b.zero_steps_proof(raw);(report/'full-refresh-complete-offline.log').write_text(raw)
    b.write(report/'full-refresh-complete-offline.json',{'offline':True,'no_actions':True,'targets':targets,'raw_sha256':b.digest(raw.encode())})

def public_full_report():
    pub=ROOT/'spc-java-public-report';b.need(not pub.exists() and not pub.is_symlink(),'stale public Full report')
    if (REPORT/'verified/candidate-receipt.json').is_file():
        runpy.run_path(str(HERE/'spc-settings-signed-data/generic-current/java_retention_worker.py'))['public_report'](ROOT,'package',os.environ['M159_PIPELINE']);return
    pub.mkdir()
    for n in ('canonical-partial-budget-proof.json','full-refresh-status.json','full-refresh-checkpoint-receipt.json','full-refresh-restore.json','current-full-r8-output-capture.json','source-mtime-restore.json'):
        q=REPORT/n
        if q.is_file() and not q.is_symlink():b.need(q.stat().st_size<=4*1024**2,'bound public Full receipt');shutil.copyfile(q,pub/n)
    b.write(pub/'public-report-scope.json',{'schema':'sandium-full-refresh-public-receipt-v1','no_unadmitted_binary_map_or_native':True,'stock_verified_apk':False})

def save_completed_full(head,a,number):
    ft=full_transport();ns=int(os.environ['M159_FULL_SLICE']);p=ft['stage'](ROOT,ns)
    if not (p/'done.json').is_file():
        b.need((p/'checkpoint-receipt.json').is_file(),'missing actual clean partial Full state')
        subprocess.run(['circleci-agent','step','halt'],check=True);return
    start=int((ROOT/'.spc-current-job-start').read_text().strip());elapsed=time.time()-start;deadline=time.monotonic()+58*60-elapsed
    report=ROOT/'spc-java-public-report';src=rr.WORK/'src';out=src/'out'/b.OUTPUT;rows=b.js(report/'final-actual-source-postimages.json')
    b.need((report/'verified/candidate-receipt.json').is_file(),'missing actual verified Full candidate artifact');candidate=b.js(report/'verified/candidate-receipt.json');final=b.js(report/'apk-receipt.json');apk=out/'apks/ChromePublic.apk'
    b.need(candidate['checkout']==head and candidate['pipeline_number']==int(number) and b.sha(apk)==candidate['apk_sha256']==final['apk_sha256'] and final['apk_signature_verified'] is True and final['all_reviewed_feature_proofs_verified'] is True and final['verified_feature_gate_ids']==a['final_verifier']['required_feature_gate_ids'],'completed Full seed exact stock final admission missing')
    if deadline-time.monotonic()<ft['ARCHIVE_RESERVE']:
        print('HOLD_COMPLETED_SEED_NOT_PUBLISHED: actual verified APK already posted; insufficient real archive/upload reserve; prior seed preserved',flush=True)
        subprocess.run(['circleci-agent','step','halt'],check=True);return
    stock,_,_,_=ft['mods'](HERE,ROOT);b.write(report/'source-mtime-proof.json',stock['source_mtime_capture'](src,rows,expected_source_sha256=b.sha(report/'final-actual-source-postimages.json')));shutil.copyfile(report/'verified/candidate-receipt.json',report/'candidate-receipt.json')
    reach=b.js(report/'native-production-reachable.json');gen=b.js(report/'direct-action-graph.json');dex=b.js(report/'dex-graph.json')
    required=set(reach['objects'])|{n.removeprefix('//out/'+out.name+'/') for n in gen['generated']+gen['native_output']+dex['outputs']}|{'apks/ChromePublic.apk'}
    names={'actual-source-postimages.json','final-actual-source-postimages.json','apk-receipt.json','candidate-receipt.json','source-mtime-proof.json','native-production-reachable.json','direct-action-graph.json','dex-graph.json','actual-native-owner-edges.json','generated-after.json','native-object-postimages.json','incremental-root-actions.json','stock-current-root-repeat-proof.json','abi-closure.json','full-fresh-materialization.json','dex-export-receipt.json','art-profile-final-verified.json','art-profile-independent-regeneration.json','resource-delta.json','master-incremental-reproduction.json','current-full-r8-output-capture.json','remote-audits.json','signed-remote-audits.json','checkpoint-literal-path-preflight.json','standard-transport-log-admission.json'}
    names|={x.name for x in report.glob('metrics-slice-*.jsonl')}|{x.name for x in report.glob('signed-metrics-*.jsonl')}
    ft['archive'](out=out,src=src,report=report,dest=ROOT/'.m159-full-refresh-completed',root=ROOT,here=HERE,deadline=deadline,idn=ft['identity'](head,number,ns,FULL_CONFIG),phase='compiled_apk',required=required,backup=b,ninja=rr.WORK/'depot_tools/ninja',proof_nameset=names,final=True)

if __name__=='__main__':
    # Safe report emission mirrors current public-only receipt gate; no compile or sign.
    if sys.argv[1:]==['public-report-full']:
        n=int(os.environ.get('M159_FULL_SLICE','0'));b.need(1<=n<=4 and os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB') in ('m159-spc-full-refresh','m159-spc-full-refresh-'+str(n)),'wrong Full public report context');public_full_report();raise SystemExit(0)
    h,a,d,r,num=gate()
    ns=int(os.environ['M159_FULL_SLICE'])
    if sys.argv[1:]==['preflight']:
        for p in (rr.WORK,ROOT/b.SHARDS,ROOT/b.MANIFEST,ROOT/b.RECEIPT):b.need(not p.exists() and not p.is_symlink(),'fresh Full worker required')
    elif sys.argv[1:]==['skip-if-done']:
        if full_transport()['skip_completed'](ROOT,h,num,ns,FULL_CONFIG):subprocess.run(['circleci-agent','step','halt'],check=True)
    elif sys.argv[1:]==['compile']:run(h,a,d,r,num)
    elif sys.argv[1:]==['save-completed']:raise ValueError('completed-cache publication not requested for this combined APK')
    else:raise SystemExit('exact one-time Full refresh only')
