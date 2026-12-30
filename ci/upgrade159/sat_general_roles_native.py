#!/usr/bin/env python3
"""Compile-only experimental SAT2B retry source delta against independently verified M159 backup.
This is not an APK build, release, signing admission or backup publication.
"""
import hashlib,json,os,re,stat,subprocess,sys,tempfile,runpy
from pathlib import Path
import full_workspace_backup as b
import reconstructed_readback as rr
ROOT=Path(__file__).resolve().parents[2]
PARENT='bc592155d0f9fffb0626c2a2741deef4721f8ae9'
BASELINE_CHECKOUT='f82708c02f720aab73ffeec7266a4dfe8a7c298e'
PARENT_TREE='feb45fe0da7200dea863ba9abae8e3f442e77c43'
BRANCH='experiment/sandium-m159-sat-general-roles-native-r3-dec31'
CONFIG='59715413f7367dddd94e90d158870e975450f616'
PATCH=ROOT/'ci/upgrade159/sat2b-byline-native.patch'
PATCH_SHA='af087ea7228ba5bb26d7835086299a644223c8f44fcbe66dcfd8a31919c331e2'
DELTA={'M\t.circleci/config.yml', 'M\tci/upgrade159/sat-general-roles-native.patch', 'M\tci/upgrade159/sat_general_roles_native.py'}
FILES={
'third_party/blink/renderer/core/dom/document.cc':('88848af5dfbd1444d1437c6a988f648883271bb5b2ef562c5545579268608e08','0c8ed36a9b7e83ab659c8978f558adbd69cc3c0d623e300358899acf44170d6c'),
'third_party/blink/renderer/core/dom/document.h':('cfd96cbea44b18de5e6e684b3325977ee26623fecf3ecdfa0f2e308b46a930c5','654049b4e9d8c5ea10b63793417a6840ff56a08c0acbb90385b56ecddd674697')}
TARGET='obj/third_party/blink/renderer/core/core_hot/document.o'
OBJECT_PRE='5b7bd532cb3b9dce05bb9e608628b386e63a88c24bacbe2b9df016d0be51f150'
REPORT=ROOT/'artifacts/sat-general-roles-native'
GENERAL=ROOT/'ci/upgrade159/sat-general-roles-native.patch'
GENERAL_SHA='c37e24bc29283274ab0bb15fbaf61b0c2d0c1093ce94d564893935b5c8a251bc'
GENERAL_FILES={'third_party/blink/renderer/core/dom/document.cc':('9b42bd1fb083489a57f2cd5d6df9ed6bb7470bce5ff8d8cf350d1234a1e3c25d','ddf7aaf4b3f41ef2485b580ae81cf97392161aa9f281664193935fc6a4e093b2'), 'third_party/blink/renderer/core/css/resolver/style_resolver.cc':('58f2b50aa524306581eddcabdc6ab0163696f314b57dd6b3ab64d9835297d882','f92137f1856b4667a095e4ccbb55cd598a2a5312f2da9aec702594226fdcd2a7')}
PREVIOUS_GENERAL_PROOF=ROOT/'ci/upgrade159/sat-general-roles-native-proof.json'
PREVIOUS_GENERAL_PROOF_SHA='1511fb6a0724b5acb8997a7ef3ea8bcb540267d9b31918451a1968e275711946'
PREVIOUS_GENERAL_DOC='d6e62eb46ec48cc63d9441e3081f7deb6fa3f472ccc5f732d9337682bd239788'
PREVIOUS_GENERAL_STYLE='73a661ec28270203658df6f5dc44b53f7ff2af5733e8f32e06a6c256eef7e362'
SCOPE_PROOF=ROOT/'ci/upgrade159/sat2b-hybrid-scope-native-proof.json'
SCOPE_PROOF_SHA='ee433d419e440ea430765f9f051042517806f70f15665e62b4823cb79967a173'
SCOPE_OBJECT='13d9f0725225ddf345c4fdf096372f2cf37f21c4c631dabcfcf27fd8b3831c79'
OWNER_HELPER=ROOT/'ci/upgrade159/resolve_native_owners.py'
OWNER_HELPER_SHA='567828ce7ec713c0c3bb37574e67e33657a54840266835094284511dde751d06'
SCOPE=ROOT/'ci/upgrade159/sat2b-hybrid-scope-native.patch'
SCOPE_SHA='4b24030e839253da698eec54f8a2b3a9dedad310ebf9d0964075d6505f9ff85e'
SCOPE_POST='9b42bd1fb083489a57f2cd5d6df9ed6bb7470bce5ff8d8cf350d1234a1e3c25d'
SCOPE_PRIOR=ROOT/'ci/upgrade159/sat2b-hybrid-entry-native-proof.json'
SCOPE_PRIOR_SHA='88b369e0128e72c6bd16ad4db6e4c98e618e6abfd1ff6ed86e35c829761d2640'
SCOPE_PRIOR_OBJECT='648e987fecd9056bb9c36d51c4923dedbaa47109f5200021aedbaaab0a5d5b5f'
ENTRY=ROOT/'ci/upgrade159/sat2b-hybrid-entry-native.patch'
ENTRY_SHA='e59d80e8d8998b65696522bfc5a39694ee90bf5c2a81c4e98ad5e036baa7d100'
ENTRY_POST='de8462007d9c1a6ca4e0bd44ba2224be18136d1ece2a1c694c4182e68a9e1735'
ENTRY_PRIOR_PROOF=ROOT/'ci/upgrade159/sat2b-hybrid-admission-native-proof.json'
ENTRY_PRIOR_PROOF_SHA='68719e55fbaf6dc5c3f708ad516cffd4f847b3618cb5aa9fb339106d1545670b'
ENTRY_PRIOR_OBJECT='808e34bc95ede4466b2906f3d895266948d0fed59506203ab22d4642933c2061'
ENTRY_REQUIRED=('SandiumSATHybridEntryGateSnapshot',)
HYBRID=ROOT/'ci/upgrade159/sat2b-hybrid-admission-native.patch'
HYBRID_SHA='68e0a838ea953d73244198a11b42acdbc37060b47430d89fa6c99593e3a6861e'
HYBRID_POST='a22c700b1f422dc5a9d85ae34acfacd5827cb44148eb784b9ec688b0db7a6104'
PRIOR_TRACE_PROOF=ROOT/'ci/upgrade159/sat2b-old-admission-2064-native-proof.json'
PRIOR_TRACE_PROOF_SHA='b51fb7d4989ff037da5bbf8641fa2a53ba4f7faabf82874e3133957e6cb0e704'
PRIOR_TRACE_OBJECT='b7ceee2e2daa7f9f8bd480e6e3e4ed60d3345538ad5450118cd44531a87c4a06'
HYBRID_REQUIRED=('SandiumSATHybridAdmissionSeal','SandiumSATHybridAdmissionDiscovery','SandiumSATHybridAdmissionTitleRejected','SandiumSATHybridAdmissionPreflight','SandiumSATHybridAdmissionFinish')

TRACE=ROOT/'ci/upgrade159/sat2b-old-admission-2064-native.patch'
TRACE_SHA='f51decf47dcea79a4d6fd2c04f35f3c940000e1d42df2300b29d0f329257a1d5'
TRACE_POST='359bfd9dac215d1da1f39987457824383c4ad8cfbbfee068e96b04db6bd49cf8'
TRACE_PRE='0c8ed36a9b7e83ab659c8978f558adbd69cc3c0d623e300358899acf44170d6c'
TRACE_REQUIRED=('SandiumSATDeclaredBodyByline', 'SandiumSATHybridDiscovery', 'SandiumSATHybridProse', 'SandiumSATHybridAuthorPreflight', 'SandiumSATHybridProbeCount', 'SandiumSATLegacyAdmissionAttempt', 'SandiumSATLegacyAdmissionOutcome', 'SandiumSATLegacyAdmissionWitness', 'SandiumSATLegacyAdmissionCap', 'SandiumSATLegacyAdmissionFirstPaint', 'SandiumSATLegacyEditorialFirstStyle', 'SandiumSATLegacyProseRoleApplied')
TRACE_FORBIDDEN=('SandiumSATNormalLifecycleTransaction', 'SandiumSATNormalLifecycleGate', 'SandiumSATNormalLifecyclePrepared', 'SandiumSATNormalLifecycleFirstPaint', 'SandiumSATLifecyclePathEntry', 'SandiumSATHybridGate', 'SandiumSATHybridFirstPaintGate', 'SandiumSATPostInitialStyleGate', 'SandiumSATPostInitialStylePrepared', 'SandiumSATPostInitialStylePreflight', 'SandiumSATPostInitialStyleTransaction', 'SandiumSATLegacyMapIdentity', 'SandiumSATLegacyMapFonts', 'SandiumSATExplicitMapIdentity', 'SandiumSATExplicitMapFonts', 'SandiumSATLegacyRetention', 'SandiumSATLegacyCredential', 'SandiumSATOldMapAuthorVeto', 'SandiumSATLegacyRebind', 'SandiumSATLegacyRebindResult')
BASE_CANDIDATE=ROOT/'ci/upgrade159/sat2b-old-admission-2064-baseline-candidate.json'
BASE_FINAL=ROOT/'ci/upgrade159/sat2b-old-admission-2064-baseline-final.json'
BASE_CANDIDATE_SHA='99ab8500660c4cf3714808b2e4459c7b3b25c71d5714911b1e5cc8af3c8b802f'
BASE_FINAL_SHA='013196bfcf44db14e5696dba6e9f35368b0a0ee8b0cebffd2bc61adada25b750'
BASE_APK_SHA='03a244a4e369569be97c2c3d28108f9868ebcc7efb197dd4a2abdad65582e79e'
BASE_NATIVE=ROOT/'ci/upgrade159/sat2b-byline-native-proof.json'
BASE_NATIVE_SHA='1115fd9da7a1a6f181b47c4cb3ed1954b0340e76251bca39316f997f2579133a'
BASE_DOC_OBJECT='c697bc76f9f3b80bdc6e6b9dd39656991b9feb2028f8b90e0ef3799f5c02773d'

def gate():
    b.need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB')=='m159-sat-general-roles-native','wrong isolated compile-only lane')
    b.need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'signing credentials prohibited')
    os.environ.pop('BUILDBUDDY_API_KEY',None)
    head=b.git(ROOT,'rev-parse','HEAD')
    b.need(head==os.environ['CIRCLE_SHA1'] and b.git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,PARENT] and b.git(ROOT,'rev-parse',PARENT+'^{tree}')==PARENT_TREE,'wrong exact compile ancestry')
    b.need(b.git(ROOT,'rev-parse',PARENT+':.circleci/config.yml')=='0e2060ba4ec08452c9927d25767e0d0155b5defc' and b.git(ROOT,'rev-parse',head+':.circleci/config.yml')==CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',PARENT,head).splitlines())==DELTA,'wrong exact reviewed compile delta')
    b.need(b.sha(PATCH)==PATCH_SHA and b.sha(Path(rr.__file__))=='57204e5d623f6bba449d23b1e5a2e6a8801d2ffbc973f028296cd2069c228bbf','wrong exact diagnostic patch or readback helper')
    b.need(b.sha(Path(b.__file__))==rr.HELPER_SHA and b.sha(Path(rr.reconstruction.__file__))=='cef619f11adebe681ca21f22f1600869fb20242b2362ae947829e9637ddfe970' and b.sha(rr.PINS)==rr.PINS_SHA and b.sha(rr.RECEIPT_PATH)==rr.RECEIPT_SHA,'wrong pinned verification tools or receipt')
    b.need(b.sha(ROOT/'ci/upgrade159/sat2b-retry-native-compile.patch')=='688bc3faed8feae64ec4726115c245cc695670e44d1f198828762fdf88fbfa2d' and b.sha(ROOT/'ci/upgrade159/sat2b-native-proof.json')=='6f7bb66686dc16d0e3d71c640a404f481bc9f8ab20032d4663cfd436f6e20c45','wrong exact retained prior SAT2B evidence')
    b.need(isinstance(TRACE_SHA,str) and re.fullmatch(r'[0-9a-f]{64}',TRACE_SHA) and isinstance(TRACE_POST,str) and re.fullmatch(r'[0-9a-f]{64}',TRACE_POST) and TRACE_REQUIRED,'HOLD exact trace suffix not reviewed')
    b.need(b.sha(TRACE)==TRACE_SHA and b.sha(BASE_CANDIDATE)==BASE_CANDIDATE_SHA and b.sha(BASE_FINAL)==BASE_FINAL_SHA and b.sha(BASE_NATIVE)==BASE_NATIVE_SHA,'wrong exact baseline receipt or trace patch')
    c=b.js(BASE_CANDIDATE);f=b.js(BASE_FINAL);native=b.js(BASE_NATIVE)
    b.need(c['checkout']==BASELINE_CHECKOUT and c['apk_sha256']==BASE_APK_SHA and c['final_apk_receipt_sha256']==BASE_FINAL_SHA and c['native_compile_receipt_sha256']==BASE_NATIVE_SHA and c['native_compile_object_match'] is True and c['runtime_verified'] is False and c['quality_gate_complete'] is False and c['test_only'] is True,'wrong exact prior signed baseline candidate')
    b.need(f['checkout']==BASELINE_CHECKOUT and f['apk_sha256']==BASE_APK_SHA and f['apk_signature_verified'] is True and f['apk_signer_sha256']=='32a2fc74d731105859e5a85df16d95f102d85b22099b8064c5d8915c61dad1e0' and len(f['verified_feature_gate_ids'])==17 and f['all_reviewed_feature_proofs_verified'] is True and f['runtime_verified'] is False and f['official_release'] is False,'wrong exact prior signed baseline final proof')
    b.need(native['native_compile_verified'] is True and native['original_apk_unchanged'] is True and native['apk_produced'] is False and native['signing_attempted'] is False and c['source_postimages']==native['source_postimages'],'wrong native proof/source lineage')
    owner=f['compiled_native_owners']['third_party/blink/renderer/core/dom/document.cc']
    b.need(len(owner)==1 and owner[0]['object_sha256']==BASE_DOC_OBJECT and owner[0]['source_sha256']==TRACE_PRE and owner[0]['target']==TARGET and owner[0]['graph_sha256']=='1b558b3526e3e0731562c3d6341d893dca6cd3f27639fc325b065cbe6b97352a' and owner[0]['edge_sha256']=='8f8b1fef32856cfee37eee0ae6d232f5c17e3d8a56553e24d72d52662693f46d','wrong prior signed Document owner')
    b.need(native['new_object_sha256']==c['native_candidate_object_sha256']==BASE_DOC_OBJECT,'wrong exact #2063 object')
    b.need(c['source_postimages']['third_party/blink/renderer/core/dom/document.cc'][1]==TRACE_PRE,'wrong signed baseline trace preimage')
    b.need(b.sha(HYBRID)==HYBRID_SHA and b.sha(PRIOR_TRACE_PROOF)==PRIOR_TRACE_PROOF_SHA,'wrong exact new hybrid trace patch or prior native proof')
    prior=b.js(PRIOR_TRACE_PROOF)
    b.need(prior['checkout']=='0c1d5beeba5c858c91840a9255d5cf861ebc5ef0' and prior['new_object_sha256']==PRIOR_TRACE_OBJECT and prior['trace_source_post_sha256']==TRACE_POST and prior['native_compile_verified'] is True and prior['apk_produced'] is False and prior['signing_attempted'] is False,'wrong previously verified native trace lineage')
    b.need(b.sha(ENTRY)==ENTRY_SHA and b.sha(ENTRY_PRIOR_PROOF)==ENTRY_PRIOR_PROOF_SHA,'wrong entry trace patch or #2092 proof')
    ep=b.js(ENTRY_PRIOR_PROOF)
    b.need(ep['schema']=='sandium-sat2b-hybrid-admission-native-diagnostic-v1' and ep['checkout']=='de2b2696289dc250562231e6690c1fe53d31f851' and ep['new_object_sha256']==ENTRY_PRIOR_OBJECT and ep['hybrid_source_post_sha256']==HYBRID_POST and ep['native_compile_verified'] is True and ep['apk_produced'] is False and ep['signing_attempted'] is False,'wrong exact #2092 binary proof')
    b.need(b.sha(SCOPE)==SCOPE_SHA and b.sha(SCOPE_PRIOR)==SCOPE_PRIOR_SHA,'wrong scope candidate patch or exact #2095 proof')
    sp=b.js(SCOPE_PRIOR)
    b.need(sp['schema']=='sandium-sat2b-hybrid-entry-native-diagnostic-v1' and sp['checkout']=='bbd93290ffa17995be9d45dbdb1a4094eadfd68c' and sp['entry_source_post_sha256']==ENTRY_POST and sp['new_object_sha256']==SCOPE_PRIOR_OBJECT and sp['native_compile_verified'] is True and sp['original_apk_unchanged'] is True and sp['apk_produced'] is False and sp['signing_attempted'] is False,'wrong exact #2095 proof lineage')
    b.need(re.fullmatch(r'[a-f0-9]{64}',GENERAL_SHA) and b.sha(GENERAL)==GENERAL_SHA and b.sha(SCOPE_PROOF)==SCOPE_PROOF_SHA and b.sha(OWNER_HELPER)==OWNER_HELPER_SHA,'HOLD exact reviewed general patch or owner helper')
    g=b.js(SCOPE_PROOF)
    b.need(g['checkout']=='ea1c9f42b9ea5837a953762f080caa47dc50e6bd' and g['scope_source_post_sha256']==SCOPE_POST and g['new_object_sha256']==SCOPE_OBJECT and g['native_compile_verified'] is True and g['apk_produced'] is False and g['signing_attempted'] is False,'wrong exact prior native scope proof')
    b.need(b.sha(PREVIOUS_GENERAL_PROOF)==PREVIOUS_GENERAL_PROOF_SHA,'wrong #2100 preceding native proof')
    pg=b.js(PREVIOUS_GENERAL_PROOF)
    b.need(pg['checkout']=='561a05c049343c9cb2a1931f3b55d4d03749f4c3' and pg['new_object_sha256']==PREVIOUS_GENERAL_DOC and pg['general_patch_sha256']=='d36c02d2f418bc0cd26b63cd2caf469c04797149e320896acca011b70d28dc93' and pg['native_compile_verified'] is True and pg['apk_produced'] is False and pg['signing_attempted'] is False and len(pg['general_owners'])==2 and any(o['new_object_sha256']==PREVIOUS_GENERAL_STYLE and o['source'].endswith('/style_resolver.cc') for o in pg['general_owners']),'wrong exact #2100 general receipt')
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
    b.need(len(old_proof)==1 and old_proof[0]['target']==TARGET and old_proof[0]['object_sha256']==OBJECT_PRE and old_proof[0]['graph_sha256']=='1b558b3526e3e0731562c3d6341d893dca6cd3f27639fc325b065cbe6b97352a' and old_proof[0]['edge_sha256']=='8f8b1fef32856cfee37eee0ae6d232f5c17e3d8a56553e24d72d52662693f46d','wrong native compile target/graph/edge')
    modes={}
    for path,(pre,post) in FILES.items():
        p=b.safe(src,path);b.need(p.is_file() and b.sha(p)==pre,'wrong exact preimage '+path);modes[path]=stat.S_IMODE(p.stat().st_mode)
    subprocess.run(['git','apply','--check',str(PATCH)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply',str(PATCH)],cwd=src,check=True,timeout=30)
    for path,(_,post) in FILES.items():
        p=b.safe(src,path);b.need(b.sha(p)==post and stat.S_IMODE(p.stat().st_mode)==modes[path],'wrong exact postimage '+path)
    b.need(b'SandiumSATDeclaredBodyByline' in b.safe(src,'third_party/blink/renderer/core/dom/document.cc').read_bytes(),'missing reviewed declared-body byline source marker')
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
    b.need(b.sha(path)==TRACE_POST,'wrong hybrid trace preimage')
    subprocess.run(['git','apply','--check',str(HYBRID)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply',str(HYBRID)],cwd=src,check=True,timeout=30)
    b.need(b.sha(path)==HYBRID_POST and stat.S_IMODE(path.stat().st_mode)==modes[doc],'wrong hybrid trace postimage or mode')
    raw=path.read_bytes()
    b.need(all(x.encode() in raw for x in TRACE_REQUIRED+HYBRID_REQUIRED) and all(x.encode() not in raw for x in TRACE_FORBIDDEN),'wrong exact hybrid diagnostic marker scope')
    b.need(b.sha(path)==HYBRID_POST,'wrong exact entry preimage')
    subprocess.run(['git','apply','--check',str(ENTRY)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply',str(ENTRY)],cwd=src,check=True,timeout=30)
    b.need(b.sha(path)==ENTRY_POST and stat.S_IMODE(path.stat().st_mode)==modes[doc],'wrong entry source postimage or mode')
    raw=path.read_bytes()
    b.need(all(x.encode() in raw for x in TRACE_REQUIRED+HYBRID_REQUIRED+ENTRY_REQUIRED) and all(x.encode() not in raw for x in TRACE_FORBIDDEN),'wrong exact entry diagnostic marker scope')
    b.need(b.sha(path)==ENTRY_POST,'wrong scope candidate preimage')
    subprocess.run(['git','apply','--check',str(SCOPE)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply',str(SCOPE)],cwd=src,check=True,timeout=30)
    b.need(b.sha(path)==SCOPE_POST and stat.S_IMODE(path.stat().st_mode)==modes[doc],'wrong scope candidate source postimage/mode')
    raw=path.read_bytes()
    b.need(all(x.encode() in raw for x in TRACE_REQUIRED+HYBRID_REQUIRED+ENTRY_REQUIRED) and all(x.encode() not in raw for x in TRACE_FORBIDDEN) and b'ScriptForbiddenScope forbid_sat_script;' in raw,'wrong scope candidate source/retained markers')
    trace_files=dict(FILES);trace_files[doc]=(FILES[doc][0],SCOPE_POST)
    originals={name:b.safe(src,name) for name in GENERAL_FILES}
    general_modes={name:stat.S_IMODE(path.stat().st_mode) for name,path in originals.items()}
    for name,(pre,post) in GENERAL_FILES.items():
        b.need(b.sha(originals[name])==pre and re.fullmatch(r'[a-f0-9]{64}',post) and general_modes[name]==0o664,'wrong exact general source preimage/mode '+name)
    subprocess.run(['git','apply','--check',str(GENERAL)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply',str(GENERAL)],cwd=src,check=True,timeout=30)
    for name,(pre,post) in GENERAL_FILES.items():
        b.need(b.sha(originals[name])==post and stat.S_IMODE(originals[name].stat().st_mode)==general_modes[name],'wrong general source postimage/mode '+name)
        trace_files[name]=(FILES[name][0] if name in FILES else pre,post)
    owner=runpy.run_path(str(OWNER_HELPER))
    edges=owner['graph_edges'](src,out,list(GENERAL_FILES))
    with tempfile.TemporaryFile() as inputs:
        subprocess.run([str(rr.WORK/'depot_tools/ninja'),'-C',str(out),'-t','inputs','chrome_public_apk'],cwd=src,stdout=inputs,check=True,timeout=180)
        b.need(inputs.tell()<=512*1024**2,'APK input graph exceeded bound');inputs.seek(0)
        owners=owner['reachable_owners'](inputs,edges,list(GENERAL_FILES))
    b.need(len(owners)==len(GENERAL_FILES) and len({o['source'] for o in owners})==len(GENERAL_FILES) and TARGET in [o['target'] for o in owners],'wrong exact reachable general native owners')
    targets=[o['target'] for o in owners]
    old_objects={o['target']:b.sha(b.safe(out,o['target'])) for o in owners}
    REPORT.mkdir(parents=True,exist_ok=True)
    env={k:v for k,v in os.environ.items() if not any(x in k.upper() for x in ('TOKEN','PASSWORD','SECRET','API_KEY','CREDENTIAL','AUTH'))}
    env['DEPOT_TOOLS_UPDATE']='0';env['PATH']=str(rr.WORK/'depot_tools')+os.pathsep+env.get('PATH','')
    binary=src/'third_party/siso/cipd/siso'
    b.need(binary.is_file() and os.access(binary,os.X_OK),'missing pinned Siso')
    # Compile precisely the authenticated native object, never an APK/linker/signing target.
    with tempfile.TemporaryDirectory(prefix='sat2-native-siso-') as logs, (REPORT/'native-compile.log').open('w') as log:
        cmd=[str(binary),'ninja','-C',str(out),'-offline','-config','googlechrome,remote-link','-j','4','-log_dir',os.path.relpath(logs,out)]+targets
        result=subprocess.run(cmd,cwd=src,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=1200)
    b.need(b.sha(orig_apk)==rr.APK_SHA,'original APK unexpectedly changed')
    b.need(result.returncode==0,'native general text role object compile failed; inspect native-compile.log')
    for o in owners:
        result_object=b.safe(out,o['target']);o.update(old_object_sha256=old_objects[o['target']],new_object_sha256=b.sha(result_object),new_object_bytes=result_object.stat().st_size)
        b.need(o['new_object_sha256']!=o['old_object_sha256'] and o['new_object_bytes']>0,'general role object was not rebuilt '+o['target'])
    b.need(b.sha(obj)!=SCOPE_OBJECT and b.sha(obj)!=PREVIOUS_GENERAL_DOC,'new scoped Document object unchanged from #2097/#2100')
    b.need(sum(o['new_object_sha256']==PREVIOUS_GENERAL_STYLE and o['source'].endswith('/style_resolver.cc') for o in owners)==1,'unchanged resolver does not match verified #2100 compile')
    b.need(obj.is_file() and b.sha(obj) not in (BASE_DOC_OBJECT,PRIOR_TRACE_OBJECT,ENTRY_PRIOR_OBJECT,SCOPE_PRIOR_OBJECT),'trace object unchanged from exact prior product or diagnostic')
    b.need(obj.is_file() and b.sha(obj)!=OBJECT_PRE,'native Document object not rebuilt')
    # The only product source differences admitted are the two reviewed postimages.
    for name,digest,mode in b.js(proof/'actual-source-postimages.json'):
        p=b.safe(src,name)
        expected=trace_files[name][1] if name in trace_files else digest
        b.need((p.is_file() and b.sha(p)==expected and stat.S_IMODE(p.stat().st_mode)==mode) if expected is not None else not p.exists(),'unexpected source drift '+name)
    r={'schema':'sandium-sat2b-byline-native-diagnostic-v1','checkout':head,'parent':PARENT,'pipeline':os.environ.get('CIRCLE_PIPELINE_NUMBER'),'target':TARGET,'original_apk_sha256':rr.APK_SHA,'original_apk_unchanged':True,'old_object_sha256':OBJECT_PRE,'new_object_sha256':b.sha(obj),'new_object_bytes':obj.stat().st_size,'source_postimages':trace_files,'patch_sha256':PATCH_SHA,'native_compile_verified':True,'apk_produced':False,'signing_attempted':False,'runtime_verified':False,'quality_gate_complete':False}
    r.update(schema='sandium-sat2b-old-admission-2064-native-diagnostic-v1',trace_only=True,baseline_signed_apk_sha256=BASE_APK_SHA,baseline_candidate_receipt_sha256=BASE_CANDIDATE_SHA,baseline_final_receipt_sha256=BASE_FINAL_SHA,baseline_native_receipt_sha256=BASE_NATIVE_SHA,trace_patch_sha256=TRACE_SHA,trace_source_pre_sha256=TRACE_PRE,trace_source_post_sha256=TRACE_POST)
    r.update(schema='sandium-sat2b-hybrid-admission-native-diagnostic-v1',hybrid_patch_sha256=HYBRID_SHA,hybrid_source_pre_sha256=TRACE_POST,hybrid_source_post_sha256=HYBRID_POST,prior_native_receipt_sha256=PRIOR_TRACE_PROOF_SHA,prior_object_sha256=PRIOR_TRACE_OBJECT)
    r.update(schema='sandium-sat2b-hybrid-entry-native-diagnostic-v1',entry_patch_sha256=ENTRY_SHA,entry_source_pre_sha256=HYBRID_POST,entry_source_post_sha256=ENTRY_POST,entry_prior_native_receipt_sha256=ENTRY_PRIOR_PROOF_SHA,entry_prior_object_sha256=ENTRY_PRIOR_OBJECT)
    r.update(schema='sandium-sat2b-hybrid-scope-native-candidate-v1',trace_only=False,behavior_candidate=True,scope_patch_sha256=SCOPE_SHA,scope_source_pre_sha256=ENTRY_POST,scope_source_post_sha256=SCOPE_POST,scope_prior_native_receipt_sha256=SCOPE_PRIOR_SHA,scope_prior_object_sha256=SCOPE_PRIOR_OBJECT)
    r.update(schema='sandium-sat-general-roles-native-candidate-v1', general_patch_sha256=GENERAL_SHA, general_source_postimages=GENERAL_FILES, general_prior_native_receipt_sha256=SCOPE_PROOF_SHA,general_prior_document_object_sha256=SCOPE_OBJECT, general_owners=owners, previous_general_native_receipt_sha256=PREVIOUS_GENERAL_PROOF_SHA, previous_general_document_object_sha256=PREVIOUS_GENERAL_DOC, previous_general_style_object_sha256=PREVIOUS_GENERAL_STYLE)
    b.write(REPORT/'native-compile-proof.json',r)
    print('SAT_GENERAL_ROLES_NATIVE_CANDIDATE_VERIFIED',flush=True)
if __name__=='__main__':
    head,r=gate()
    if sys.argv[1:]==['preflight']:
        for p in (rr.WORK,ROOT/b.SHARDS,ROOT/b.MANIFEST,ROOT/b.RECEIPT):b.need(not p.exists() and not p.is_symlink(),'fresh compile worker required')
    elif sys.argv[1:]==['compile']:run(head,r)
    else:raise ValueError('unknown compile-only mode')
