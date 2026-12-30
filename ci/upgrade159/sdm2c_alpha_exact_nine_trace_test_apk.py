#!/usr/bin/env python3
"""Isolated SDM2C alpha witness trace-only diagnostic APK on immutable authenticated #2046 restore.

Only reviewed SDM patch + dynamic About are admitted; stock M159 APK action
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
BRANCH='experiment/sandium-m159-sdm2c-alpha-exact-nine-trace-test-apk-dec30'
PARENT='cde7d9c432cdd0ca3f47bb74a0142d4712e4fb36'
PARENT_TREE='7b982a5834c9f8cb1d9c75b51904d2a4eb928f8a'
CONFIG='bc356c48548197edd4c5e723363e43a722fb6eee'
DELTA={'M\t.circleci/config.yml', 'A\tci/upgrade159/sdm2c_alpha_exact_nine_trace_test_apk.py', 'A\tci/upgrade159/sdm2c-alpha-box-owner-native-proof.json'}
PATCH=HERE/'sdm2c-native-compile.patch'
BASE_DIAG=HERE/'sdm2c-native-proof.json'
SAFETY_PATCH=HERE/'sdm2c-hidden-safety-native.patch'
DIAG=HERE/'sdm2c-hidden-safety-native-proof.json'
PATCH_SHA='224dfbbac9fdf6dc42caca5b2f1504fbfaf4d661d88dfc3d993933875a936882'
BASE_DIAG_SHA='86ce3767c08a97d0574cfea0b3ec77f6f53a50ad85f730ca5124df12f7bd8e75'
SAFETY_SHA='65bf2a757ff95e6a83700cb80b41ef2bdc142f59653cc4a1cbd16c2b787e8534'
DIAG_SHA='14d8c016ee43b1c2e72030057c737291b113808006289a2880563cb6bd9a64a0'
BASE_FILES={'third_party/blink/renderer/core/paint/image_painter.cc': ('aa8796cbae3b4be762d723ebc09e0f67b05ae9dd4a0c0456f5cb7b76d668f035', 'b0055d722e10fc5bcb8210ec0800d9b47a4f98060f96edbdf4e5137e977d49a3'), 'third_party/blink/renderer/core/paint/sandium_brand_contrast.h': ('76a179fedf341b3531c6f8932cb9f193c2dd8ab4e63001c6336822eed997cf79', '0d4bd23a1b5c53b70f88522c62eb3d58679604da8d0c0b2357470a7e92de96d8')}
HEADER='third_party/blink/renderer/core/paint/sandium_brand_contrast.h'
PAINTER='third_party/blink/renderer/core/paint/image_painter.cc'
FILES={HEADER:(BASE_FILES[HEADER][0],'103775c6d8df9dab3067d9f84e686cb9882ebe1d765c7164d9da015a932ad441'),PAINTER:BASE_FILES[PAINTER]}
SOURCES={'third_party/blink/renderer/core/paint/'+name+'.cc' for name in ('box_painter_base','image_painter','svg_image_painter','svg_root_painter','svg_shape_painter')}
REPORT=ROOT/'artifacts/sdm2c-alpha-exact-nine-trace-test-apk'
ABOUT='chrome/android/java/res/xml/about_chrome_preferences.xml'
ALPHA_PATCH=HERE/'sdm2c-alpha-witness-trace-only.patch'
ALPHA_DIAG=HERE/'sdm2c-alpha-witness-trace-native-proof.json'
ALPHA_SHA='13e0ee3afdf436f43a0e0c537238274289eb87ac11c7e47dac838b8a7fd8badb'
ALPHA_DIAG_SHA='ebea5ed01260860878e54cf793b1fe48a9a0e8ba305d5af43551a7c78ef47e45'
ALPHA_FILES={'third_party/blink/renderer/core/paint/image_painter.cc': ('b0055d722e10fc5bcb8210ec0800d9b47a4f98060f96edbdf4e5137e977d49a3', '49e723b23a98c2970de51ce65815cee37e71e4948e2192c4848209db9c73afc3'), 'third_party/blink/renderer/platform/graphics/bitmap_image.cc': ('4b6fac97ea3ea692ef08cfb6dba9ca4adc06b63d036d5c02ef43b247442452cf', '79effc55b42ebdbffda201edd1594ed89103e44b96700050b40d299b4da83203'), 'third_party/blink/renderer/platform/graphics/bitmap_image.h': ('fa01a2fbf22953c2e866432aeaa05f2fe45ed56283d3ee9a4a6ca3f82c3d5c5b', 'f6bd6ece06ef6d120ab459bd21cd5b848b1f2edb02978a0c9e035222089fae95'), 'third_party/blink/renderer/platform/graphics/deferred_image_decoder.cc': ('49b39b9a7da92701da46da83761828c75747b28e973588e5b2c755c317570920', '58d7c4a02792c8e9dba3438d79b8428a760e70d103600cfc5b420e3a3496caea'), 'third_party/blink/renderer/platform/graphics/deferred_image_decoder.h': ('6e84ed1f0763b595611c9144e14edb94325cc24f5219e37fc05fb426eae49316', '1c199c2fd60bb59433130a1b29e52dcfd10a9539865c3ee64531a05dcc8d1a6f'), 'third_party/blink/renderer/platform/graphics/image_decoder_wrapper.cc': ('96b19d4f002da173187f0797d25f8089ffdcdb906e561d174af822a0c01c60a7', 'f15a65c7a22ab1af223ec1738e3f9dc9371718cab1df302cac5695c3e5f9ee70'), 'third_party/blink/renderer/platform/graphics/image_frame_generator.cc': ('7ffa1463018c118df174e093f001f5d0936559badb1ffbc60f781aace27a81b0', '8be4f4f4601f6a445fe9949ccbd95a757ce8ba749e111b55ffc09a62763da1c2'), 'third_party/blink/renderer/platform/graphics/image_frame_generator.h': ('dbe7c8935635a4fb52260f5b5e1f6471f235fdf1404fbdc18626df522938e12d', 'b35bab7938a991c2353b947102aa4b80d2346ac792931a20910ed2029cf10e4f')}
ALPHA_SOURCES={name for name in ALPHA_FILES if name.endswith('.cc')}
SUPPLEMENTAL_STOCK={name for name in ALPHA_FILES if name!=PAINTER}
LINK_PROOF=HERE/'sdm2c-alpha-native-link-evidence-proof.json'
LINK_SHA='430f137d335d796eee629bd41834a75f18816dc5a5381dab75caa48a9c41d0b4'
CMP_PROOF=HERE/'sdm2c-alpha-owner-comparison-proof.json'
CMP_SHA='be37a13d97283611b2b0ef92670b45a616f754ca3f48330345b2aaf2b98b7047'
BOX='third_party/blink/renderer/core/paint/box_painter_base.cc'
BOX_SOURCE_SHA='75a82cabf731ef0d0acd6e9ff1c3316c494ec6cd976baa140287532c35e42789'
BOX_MODE=436
BOX_TARGET='obj/third_party/blink/renderer/core/core/box_painter_base.o'
BOX_OLD='23da00b171b093172079d5eb32b22f7c599d72e9cd0f056c0b855a49aa43e540'
BOX_PRIOR='de9549c69d3d179e6e14cf02731fd272ba825715fe8a6132614c91e62eb655b2'
BOX_EXPECTED='9183b5b54073a4b9b0f9997de0d316c6afad13c101d112d891d2bac71a21c53a'
BOX_BYTES=769904
BOX_PROOF=HERE/'sdm2c-alpha-box-owner-native-proof.json'
BOX_PROOF_SHA='5671eff7568892a866455990b8c58b6900dc2b8414c2631ebe53c651da17d7f5'
def validate_exact_nine(d,alpha,link,cmp,box,apk_sha):

    b.need(link['schema']=='sandium-m159-sdm2c-alpha-native-link-evidence-v1' and link['checkout']=='ec33eea408c6af3d4cbcdc6a4f0f67b1793aa24b' and link['parent']=='30948f8040b0cfe41e2b466f2fda36dbd8e97b38' and link['pipeline_number']==2083 and link['patch_sha256']==ALPHA_SHA and link['native_compile_receipt_sha256']==ALPHA_DIAG_SHA and link['hidden_native_receipt_sha256']==DIAG_SHA and link['hidden_safety_patch_sha256']==SAFETY_SHA and link['base_patch_sha256']==PATCH_SHA and link['source_postimages']==alpha['source_postimages'] and link['prior_product_source_postimages']==alpha['prior_product_source_postimages'] and link['owner_comparison_sha256']==CMP_SHA and link['native_link_completed'] is True and link['baseline_apk_sha256']==apk_sha,'wrong exact #2083 native link evidence lineage')
    b.need(link['original_apk_unchanged'] is True and link['evidence_only'] is True and link['trace_only'] is True and link['apk_produced'] is False and link['apk_published'] is False and link['signing_attempted'] is False and link['full_feature_apk_gate_run'] is False and link['native_positive_markers_verified']==71 and link['native_forbidden_markers_absent']==21 and link['mismatch_count']==1 and link['all_nine_exact_match'] is False and link['abi_safe_link_verified'] is False and link['independent_full_header_closure_proven'] is False,'wrong independent native link result')
    expected={**d['new_objects'],**alpha['new_objects']};baseline={**d['old_objects'],**alpha['old_objects']};owners={x['target']:x for x in d['owners']+alpha['owners']}
    b.need(len(expected)==len(baseline)==len(owners)==9 and len(cmp['rows'])==9 and {x['target'] for x in cmp['rows']}==set(expected) and cmp['mismatch_count']==1 and cmp['all_nine_exact_match'] is False and cmp['no_apk_or_signing'] is True and cmp['native_link_target']=='libchrome.so','wrong exact nine owner comparison')
    for row in cmp['rows']:
        t=row['target'];owner=owners[t]
        b.need(row['source']==owner['source'] and row['graph']==owner['graph'] and row['graph_sha256']==owner['graph_sha256'] and row['edge_sha256']==owner['edge_sha256'] and row['expected_independent_sha256']==expected[t] and row['baseline_sha256']==baseline[t],'wrong owner comparison provenance '+t)
        if t==BOX_TARGET:
            b.need(row['actual_native_link_sha256']==BOX_EXPECTED and row['actual_bytes']==BOX_BYTES and row['baseline_sha256']==BOX_OLD and row['expected_independent_sha256']==BOX_PRIOR and row['exact_independent_match'] is False and row['equals_baseline'] is False and row['elf']=={'magic':'4243c0de','status':'not_elf64_le'},'wrong sole exact box mismatch')
        else:b.need(row['actual_native_link_sha256']==expected[t] and row['exact_independent_match'] is True,'unexpected additional owner mismatch '+t)
    b.need(box['schema']=='sandium-m159-sdm2c-alpha-box-owner-native-diagnostic-v1' and box['checkout']==PARENT and box['parent']=='ec33eea408c6af3d4cbcdc6a4f0f67b1793aa24b' and box['pipeline'] is None and box['targets']==[BOX_TARGET] and box['owners']==[owners[BOX_TARGET]],'wrong independent exact #2086 box proof lineage/owner')
    b.need(box['original_apk_sha256']==apk_sha and box['original_apk_unchanged'] is True and box['old_objects']=={BOX_TARGET:BOX_OLD} and box['new_objects']=={BOX_TARGET:BOX_EXPECTED} and box['object_bytes']==BOX_BYTES and box['box_source_sha256']==BOX_SOURCE_SHA and box['box_source_mode']==BOX_MODE and box['box_source_direct_bitmap_header_dependency'] is True and box['box_owner_matches_native_link_evidence'] is True,'wrong independent exact box evidence')
    b.need(box['source_postimages']==alpha['source_postimages'] and box['prior_product_source_postimages']==alpha['prior_product_source_postimages'] and box['patch_sha256']==ALPHA_SHA and box['hidden_safety_patch_sha256']==SAFETY_SHA and box['hidden_native_receipt_sha256']==DIAG_SHA and box['base_patch_sha256']==PATCH_SHA and box['base_native_receipt_sha256']==BASE_DIAG_SHA and box['alpha_native_receipt_sha256']==ALPHA_DIAG_SHA and box['native_link_evidence_sha256']==LINK_SHA and box['owner_comparison_sha256']==CMP_SHA,'wrong independent exact box source and receipt chain')
    b.need(box['trace_only'] is True and box['native_compile_verified'] is True and box['all_reachable_header_dependents_proven'] is False and box['abi_safe_link_verified'] is False and box['apk_produced'] is False and box['signing_attempted'] is False and box['runtime_verified'] is False and box['quality_gate_complete'] is False,'wrong independent exact box proof safety scope')
    expected[BOX_TARGET]=BOX_EXPECTED
    b.need(expected=={row['target']:row['actual_native_link_sha256'] for row in cmp['rows']},'independent nine proof differs from full native link evidence')
    return expected

def gate():
    b.need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB')=='m159-sdm2c-alpha-exact-nine-trace-test-apk','wrong isolated test lane')
    b.need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'release signing credentials prohibited')
    head=b.git(ROOT,'rev-parse','HEAD')
    b.need(head==os.environ['CIRCLE_SHA1'] and b.git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,PARENT] and b.git(ROOT,'rev-parse',PARENT+'^{tree}')==PARENT_TREE,'wrong reviewed direct parent')
    b.need(b.git(ROOT,'rev-parse',PARENT+':.circleci/config.yml')=='f0616af7e7e83a1546856bf880ec0f3b4ee611b9' and b.git(ROOT,'rev-parse',head+':.circleci/config.yml')==CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',PARENT,head).splitlines())==DELTA,'wrong reviewed successor delta/config')
    pins={'ci/upgrade159/reconstructed_readback.py':'57204e5d623f6bba449d23b1e5a2e6a8801d2ffbc973f028296cd2069c228bbf',
          'ci/upgrade159/reconstruct_full_backup.py':'cef619f11adebe681ca21f22f1600869fb20242b2362ae947829e9637ddfe970',
          'ci/upgrade159/full_workspace_backup.py':rr.HELPER_SHA,
          'ci/upgrade159/full_mode.py':'a85e23033a99d5b691554b992587c0cb3b45742caa31758babba2793edcb477e',
          'ci/upgrade159/full_admission.json':'566917731554d171d01c961eed80e3570b8f4084f1b3d60885bf9d10bf22e6d2',
          'ci/upgrade159/reconstruction-proof-pins.json':rr.PINS_SHA,
          'ci/upgrade159/reconstructed-producer-receipt.json':rr.RECEIPT_SHA,
          'ci/upgrade159/sdm2c-native-compile.patch':PATCH_SHA,
          'ci/upgrade159/sdm2c-native-proof.json':BASE_DIAG_SHA,
          'ci/upgrade159/sdm2c-hidden-safety-native.patch':SAFETY_SHA,
          'ci/upgrade159/sdm2c-hidden-safety-native-proof.json':DIAG_SHA,
          'ci/upgrade159/sdm2c-alpha-witness-trace-only.patch':ALPHA_SHA,
          'ci/upgrade159/sdm2c-alpha-witness-trace-native-proof.json':ALPHA_DIAG_SHA,
          'ci/upgrade159/sdm2c-alpha-native-link-evidence-proof.json':LINK_SHA,
          'ci/upgrade159/sdm2c-alpha-owner-comparison-proof.json':CMP_SHA,
          'ci/upgrade159/sdm2c-alpha-box-owner-native-proof.json':BOX_PROOF_SHA}
    for name,h in pins.items():b.need(b.sha(b.safe(ROOT,name))==h,'wrong exact admission input '+name)
    a=b.js(HERE/'full_admission.json');b.need(a['approved'] is True and a['mode']=='full' and a['chromium']==b.CHROMIUM,'wrong original full product admission')
    for name,h in a['pinned_files'].items():b.need(b.sha(b.safe(ROOT,name))==h,'wrong retained original pin '+name)
    for row in (a['about_stage'],a['about_binary_verifier'],a['signing_graph_verifier'],a['final_verifier'],a['final_verifier']['owner_resolver']):
        b.need(b.sha(b.safe(ROOT,row['path']))==row['sha256'],'wrong original verifier pin '+row['path'])
    base_diag=b.js(BASE_DIAG)
    b.need(base_diag['schema']=='sandium-sdm2c-native-compile-diagnostic-v1' and base_diag['checkout']=='c880277f8778e168782d6175b7b9041d27495f3d' and base_diag['patch_sha256']==PATCH_SHA and base_diag['source_postimages']=={k:list(v) for k,v in BASE_FILES.items()} and base_diag['native_compile_verified'] is True and base_diag['original_apk_sha256']==rr.APK_SHA and base_diag['original_apk_unchanged'] is True and base_diag['apk_produced'] is False and base_diag['signing_attempted'] is False,'wrong exact prior #2060 native compile receipt')
    d=b.js(DIAG)
    b.need(d['schema']=='sandium-sdm2c-hidden-safety-native-diagnostic-v1' and d['checkout']=='db0eba09a8ac5f0f8001b449a349f4c099e9fa2a' and d['parent']=='effa32e0c387aeb87f56cfc1760ea017f6b70918' and d['patch_sha256']==SAFETY_SHA and d['base_patch_sha256']==PATCH_SHA and d['base_native_receipt_sha256']==BASE_DIAG_SHA and d['source_postimages']=={k:list(v) for k,v in FILES.items()} and d['native_compile_verified'] is True and d['original_apk_sha256']==rr.APK_SHA and d['original_apk_unchanged'] is True and d['apk_produced'] is False and d['signing_attempted'] is False and d['safety_experimental_only'] is True and d['runtime_verified'] is False and d['quality_gate_complete'] is False,'wrong independent #2070 native safety receipt')
    b.need(len(d['targets'])==len(d['owners'])==len(d['old_objects'])==len(d['new_objects'])==5 and set(d['targets'])==set(d['old_objects'])==set(d['new_objects']) and {x['source'] for x in d['owners']}==SOURCES and d['owners']==base_diag['owners'] and d['targets']==base_diag['targets'] and d['old_objects']==base_diag['old_objects'],'wrong independent five safety objects, graph or authenticated baseline')
    image_target=next(x['target'] for x in d['owners'] if x['source']==PAINTER)
    b.need(d['new_objects'][image_target]!=d['old_objects'][image_target] and d['new_objects'][image_target]!=base_diag['new_objects'][image_target],'safety image object unexpectedly identical to baseline or C product object')
    alpha=b.js(ALPHA_DIAG)
    b.need(alpha['schema']=='sandium-sdm2c-alpha-witness-trace-native-diagnostic-v1' and alpha['checkout']=='c004bfe69721e63c5f5eb440231e54df6c3580f2' and alpha['parent']=='ee2d00485c62df432d5860eea9412a0465872304' and alpha['patch_sha256']==ALPHA_SHA and alpha['hidden_safety_patch_sha256']==SAFETY_SHA and alpha['hidden_native_receipt_sha256']==DIAG_SHA and alpha['base_patch_sha256']==PATCH_SHA and alpha['base_native_receipt_sha256']==BASE_DIAG_SHA,'wrong exact independent #2076 alpha native receipt')
    b.need(alpha['source_postimages']=={k:list(v) for k,v in ALPHA_FILES.items()} and alpha['prior_product_source_postimages']=={k:list(v) for k,v in FILES.items()} and alpha['native_compile_verified'] is True and alpha['original_apk_sha256']==rr.APK_SHA and alpha['original_apk_unchanged'] is True and alpha['apk_produced'] is False and alpha['signing_attempted'] is False and alpha['trace_only'] is True and alpha['runtime_verified'] is False and alpha['quality_gate_complete'] is False,'wrong exact alpha source/experiment proof')
    b.need(alpha['all_reachable_header_dependents_proven'] is False and alpha['abi_safe_link_verified'] is False and alpha['compiled_extra_targets']==[] and alpha['dependency_audit']['journal_readable'] is False and alpha['dependency_audit']['full_header_closure_proven'] is False and alpha['dependency_audit']['tool_exit']==1,'unexpected native closure claim')
    b.need(len(alpha['targets'])==len(alpha['owners'])==len(alpha['old_objects'])==len(alpha['new_objects'])==5 and alpha['targets']==alpha['direct_targets'] and set(alpha['targets'])==set(alpha['old_objects'])==set(alpha['new_objects']) and {row['source'] for row in alpha['owners']}==ALPHA_SOURCES,'wrong exact alpha five direct object/owner proof')
    b.need([row for row in alpha['owners'] if row['source']==PAINTER]==[row for row in d['owners'] if row['source']==PAINTER] and alpha['old_objects'][image_target]==d['old_objects'][image_target] and alpha['new_objects'][image_target]!=d['new_objects'][image_target] and all(alpha['old_objects'][t]!=alpha['new_objects'][t] for t in alpha['targets']),'wrong baseline/independent alpha object equality')
    exact_nine=validate_exact_nine(d,alpha,b.js(LINK_PROOF),b.js(CMP_PROOF),b.js(BOX_PROOF),rr.APK_SHA)
    r=b.js(rr.RECEIPT_PATH)
    b.need(r['producer_checkout']==rr.PRODUCER and r['reconstruction_checkout']==rr.RECOVERY and r['physical_key']==rr.KEY and r['output_proof']['apk_sha256']==rr.APK_SHA and r['workspace_absolute_path']==str(rr.WORK),'wrong exact restored receipt')
    number=os.environ['M159_PIPELINE'];b.need(re.fullmatch(r'[1-9][0-9]{0,9}',number),'missing real pipeline number')
    return head,a,d,alpha,exact_nine,r,number

def run(head,a,d,alpha,exact_nine,r,number):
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
    b.need(b.sha(apk)==rr.APK_SHA and all(b.sha(b.safe(out,t))==h for t,h in d['old_objects'].items()) and all(b.sha(b.safe(out,t))==h for t,h in alpha['old_objects'].items()),'wrong exact authenticated prior outputs')
    box_source=b.safe(src,BOX);b.need(b.sha(box_source)==BOX_SOURCE_SHA and stat.S_IMODE(box_source.stat().st_mode)==BOX_MODE and b'#include "third_party/blink/renderer/platform/graphics/bitmap_image.h"' in box_source.read_bytes(),'wrong box dependency source')
    modes={}
    for name,(pre,post) in FILES.items():
        source=b.safe(src,name);b.need(b.sha(source)==pre,'wrong reviewed SDM source preimage '+name);modes[name]=stat.S_IMODE(source.stat().st_mode)
    # All additional stock graphics files were absent from the original reviewed overlay.
    for name in sorted(SUPPLEMENTAL_STOCK):
        source=b.safe(src,name);b.need(b.sha(source)==ALPHA_FILES[name][0],'wrong exact supplemental stock preimage '+name);modes[name]=stat.S_IMODE(source.stat().st_mode)
    subprocess.run(['git','apply','--check','--whitespace=nowarn',str(PATCH)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply','--whitespace=nowarn',str(PATCH)],cwd=src,check=True,timeout=30)
    for name,(pre,post) in BASE_FILES.items():
        source=b.safe(src,name);b.need(b.sha(source)==post,'wrong exact C source postimage '+name)
        if stat.S_IMODE(source.stat().st_mode)!=modes[name]:source.chmod(modes[name])
        b.need(stat.S_IMODE(source.stat().st_mode)==modes[name],'wrong exact C source mode '+name)
    subprocess.run(['git','apply','--check','--whitespace=nowarn',str(SAFETY_PATCH)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply','--whitespace=nowarn',str(SAFETY_PATCH)],cwd=src,check=True,timeout=30)
    for name,(pre,post) in FILES.items():
        source=b.safe(src,name);b.need(b.sha(source)==post,'wrong exact safety source postimage '+name)
        if stat.S_IMODE(source.stat().st_mode)!=modes[name]:source.chmod(modes[name])
        b.need(stat.S_IMODE(source.stat().st_mode)==modes[name],'wrong exact safety source mode '+name)
    b.need(b'NonRenderedLogoDuplicateProof' in b.safe(src,HEADER).read_bytes() and b'SandiumSDMDoubleGate' not in b.safe(src,PAINTER).read_bytes(),'wrong exact safety source/trace marker')
    # Replay exact native-only independent alpha postimages on top of #2072.
    for name,(pre,post) in ALPHA_FILES.items():
        b.need(b.sha(b.safe(src,name))==pre,'wrong exact alpha trace preimage '+name)
    subprocess.run(['git','apply','--check','--whitespace=nowarn',str(ALPHA_PATCH)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply','--whitespace=nowarn',str(ALPHA_PATCH)],cwd=src,check=True,timeout=30)
    for name,(pre,post) in ALPHA_FILES.items():
        source=b.safe(src,name);b.need(b.sha(source)==post,'wrong exact alpha trace postimage '+name)
        if stat.S_IMODE(source.stat().st_mode)!=modes[name]:source.chmod(modes[name])
        b.need(stat.S_IMODE(source.stat().st_mode)==modes[name],'wrong exact supplemental/alpha source mode '+name)
    b.need(b'SandiumSDMAlphaPaint' in b.safe(src,PAINTER).read_bytes() and b'SandiumSDMAlphaDecode' in b.safe(src,'third_party/blink/renderer/platform/graphics/image_decoder_wrapper.cc').read_bytes() and b'SandiumSDMDoubleGate' not in b.safe(src,PAINTER).read_bytes(),'wrong alpha trace source markers')
    supplemental_rows=[[name,ALPHA_FILES[name][1],modes[name]] for name in sorted(SUPPLEMENTAL_STOCK)]
    b.write(REPORT/'supplemental-trace-source-postimages.json',supplemental_rows)
    supplemental_sha=b.sha(REPORT/'supplemental-trace-source-postimages.json')
    about=runpy.run_path(str(b.safe(ROOT,a['about_stage']['path'])))
    p=b.safe(src,ABOUT);stock=about['verify'](p.read_bytes(),'2046');new=stock.replace(about['ANCHOR'],about['entry'](number)+about['ANCHOR'],1)
    b.need(about['verify'](new,number)==stock,'About inverse/reapply identity failed');p.write_bytes(new)
    posts={k:v[1] for k,v in FILES.items()};posts[PAINTER]=ALPHA_FILES[PAINTER][1]
    def reviewed_rows(name,actual):
        rows=b.js(REPORT/name)
        b.need(set(FILES)<=set(x[0] for x in rows) and not SUPPLEMENTAL_STOCK.intersection(x[0] for x in rows),'wrong exact original source inventory; supplemental rows must remain separate')
        revised=[[path,posts[path] if path in posts else (b.sha(p) if path==ABOUT and actual else digest),mode] for path,digest,mode in rows]
        b.need({x[0] for x,y in zip(revised,rows) if x!=y}==set(FILES)|({ABOUT} if actual else set()),'unexpected source postimage roster delta')
        (REPORT/name).write_text(json.dumps(revised,separators=(',',':'))+'\n')
    reviewed_rows('admitted-overlay-postimages.json',False)
    reviewed_rows('actual-source-postimages.json',True)
    def verify_all_sources():
        # Original stock feature inventory plus exact independent stock-source
        # supplement. Never add/drop rows from the original 17-gate contract.
        f.verify_overlay_postimages(src,b.js(REPORT/'actual-source-postimages.json'))
        b.need(b.sha(REPORT/'supplemental-trace-source-postimages.json')==supplemental_sha,'supplemental stock source receipt drift')
        f.verify_overlay_postimages(src,b.js(REPORT/'supplemental-trace-source-postimages.json'))
        b.need(b.sha(b.safe(src,HEADER))==FILES[HEADER][1] and b.sha(b.safe(src,PAINTER))==ALPHA_FILES[PAINTER][1],'exact prior safety/header or trace painter drift')
    sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'ci/experiments/raws-1538-ubo-apk')]
    from ci_remote import configure,remote_command,run_logged,audit
    env=dict(os.environ,PATH=str(rr.WORK/'depot_tools')+os.pathsep+os.environ['PATH'],DEPOT_TOOLS_UPDATE='0')
    # Use established strict remote build contract, no changes to signing or key.
    env,remote=configure(src,rr.WORK/'depot_tools',env)
    b.write(REPORT/'remote-configuration.json',remote)
    verify_all_sources()
    gn=rr.WORK/'depot_tools/gn'
    signing=a['signing_graph_verifier']
    run_logged([sys.executable,str(b.safe(ROOT,signing['path'])),'--source',str(src),'--out',str(out),'--gn',str(gn),'--report',str(REPORT/'stock-signing-graph.json')],REPORT/'signing-graph.log',phase='sdm2c-alpha-trace-stock-apk-action',cwd=src,env=env,check=True)
    b.need(b.js(REPORT/'stock-signing-graph.json')==b.js(proof/'stock-signing-graph.json'),'stock APK signing graph changed')
    order=b.safe(ROOT,'ci/upgrade159/stage_public_arm64_orderfile_m159.py')
    run_logged([sys.executable,str(order),str(src),'--verify-gn',str(gn),'--out',str(out)],REPORT/'orderfile-gn.log',phase='sdm2c-alpha-trace-orderfile-link',cwd=src,env=env,check=True)
    # Actual full target and all original owning native compile edges, no manual patching APK.
    owners=runpy.run_path(str(b.safe(ROOT,a['final_verifier']['owner_resolver']['path'])))['resolve'](src,out,rr.WORK/'depot_tools',b.safe(ROOT,a['final_verifier']['prior_gates_path']))
    b.need(owners['targets'],'missing original production graph')
    resolver=runpy.run_path(str(b.safe(ROOT,a['final_verifier']['owner_resolver']['path'])))
    sources=[row['source'] for row in d['owners']]
    edges=resolver['graph_edges'](src,out,sources)
    alpha_sources=[row['source'] for row in alpha['owners']]
    alpha_edges=resolver['graph_edges'](src,out,alpha_sources)
    import tempfile
    with tempfile.TemporaryFile() as graph:
        subprocess.run([str(rr.WORK/'depot_tools/ninja'),'-C',str(out),'-t','inputs','chrome_public_apk'],cwd=src,stdout=graph,check=True,timeout=180)
        b.need(graph.tell()<=512*1024**2,'production graph input bound');graph.seek(0)
        actual=resolver['reachable_owners'](graph,edges,sources)
        graph.seek(0);alpha_actual=resolver['reachable_owners'](graph,alpha_edges,alpha_sources)
    b.need(actual==d['owners'] and [x['target'] for x in actual]==d['targets'] and set(d['targets'])==set(d['old_objects'])==set(d['new_objects']),'SDM exact production target graph differs')
    b.need(alpha_actual==alpha['owners'] and [x['target'] for x in alpha_actual]==alpha['targets'],'wrong exact independently compiled #2076 reachable alpha owner graph')
    b.write(REPORT/'sdm-native-owner-graph.json',{'owners':actual,'targets':d['targets']})
    b.write(REPORT/'alpha-native-owner-graph.json',{'owners':alpha_actual,'targets':alpha['targets']})
    b.write(REPORT/'native-owner-graph.json',owners)
    verifier=b.safe(ROOT,a['final_verifier']['path'])
    v=runpy.run_path(str(verifier))
    b.need(v['base64_graph_proof'](src,out)==b.js(REPORT/'base64-native-owner-graph.json'),'Base64 graph differs from #2046')
    # Preserve the original bounded strict-remote slice cap and audit both slices.
    audits=[]
    for index in (1,2):
        metrics=REPORT/('metrics-slice-'+str(index)+'.jsonl')
        log=REPORT/('compile-slice-'+str(index)+'.log')
        build=run_logged(remote_command(out,str(metrics),'chrome_public_apk',2400,m159_extended=True)+sorted(set(owners['targets']+d['targets']+alpha['targets'])),log,phase='sdm2c-alpha-trace-complete-apk-slice-'+str(index),cwd=src,env=env)
        if build.returncode==124:
            summaries=re.findall(r'Build Failure: \d+ done, (\d+) failed, (\d+) remaining',log.read_text())
            b.need(index==1 and summaries and summaries[-1][0]=='0' and int(summaries[-1][1])>0,'cannot prove clean bounded time-limit interruption')
            audits.append(audit(metrics,require_fresh=False))
            verify_all_sources()
            continue
        build.check_returncode()
        audits.append(audit(metrics,require_fresh=False))
        break
    b.need(build.returncode==0,'bounded strict-remote APK build incomplete')
    b.write(REPORT/'full-remote-audit.json',{k:sum(row[k] for row in audits) for k in audits[-1]})
    b.write(REPORT/'slice-remote-audits.json',audits)
    b.need(b.sha(apk)!=rr.APK_SHA,'original APK reused without candidate result')
    verify_all_sources()
    b.need(b.sha(out/'args.gn')==base['args_sha256'],'wrong final build args')
    # Full stock chrome_public_apk graph completed, including normal Siso
    # incremental dependency checks and the explicit exact native owners.
    # The #2076 native-only proof did not establish complete header closure;
    # never turn it into an ABI-safe claim. Require hard exact five alpha
    # object equality plus all four remaining independent #2070 paint owners.
    candidate_objects={t:b.sha(b.safe(out,t)) for t in alpha['targets']}
    remaining_expected={t:h for t,h in exact_nine.items() if t not in set(alpha['targets'])}
    b.need(len(remaining_expected)==4,'wrong four unaffected #2070 paint owners')
    remaining_objects={t:b.sha(b.safe(out,t)) for t in remaining_expected}
    b.write(REPORT/'exact-nine-owner-comparison.json',{'expected':exact_nine,'actual':{**candidate_objects,**remaining_objects},'all_match':{**candidate_objects,**remaining_objects}==exact_nine})
    b.need({**candidate_objects,**remaining_objects}==exact_nine and b.safe(out,BOX_TARGET).stat().st_size==BOX_BYTES,'exact nine independently proven native object mismatch')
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
        with z.open('lib/arm64-v8a/libchrome.so') as stream:v['stream_gate'](stream,['SandiumSDMAlphaPaint','SandiumSDMAlphaDecode'],['SandiumSDMDoubleGate'])
    # Re-run original independent package, signer, About, ART and feature gates.
    f.ART=REPORT
    f.independent_apk_gate(apk,a,env)
    run_logged([sys.executable,str(verifier),'--source',str(src),'--out',str(out),'--apk',str(apk),'--admission',str(HERE/'full_admission.json'),'--report',str(REPORT/'apk-receipt.json')],REPORT/'final-verifier.log',phase='sdm2c-alpha-trace-full-feature-native-art-proof',cwd=src,env=env,check=True)
    final=f.validate_final_receipt(head,a,apk)
    b.need(final['runtime_verified'] is False and final['all_reviewed_feature_proofs_verified'] is True,'wrong final candidate receipt')
    verify_all_sources()
    b.need({t:b.sha(b.safe(out,t)) for t in exact_nine}==exact_nine and b.safe(out,BOX_TARGET).stat().st_size==BOX_BYTES,'exact nine native objects changed after final verifier')
    b.need(b.sha(box_source)==BOX_SOURCE_SHA and stat.S_IMODE(box_source.stat().st_mode)==BOX_MODE,'box source/mode drift after final verifier')
    result={'schema':'sandium-m159-sdm2c-alpha-witness-trace-test-apk-v1','checkout':head,'parent':PARENT,'pipeline_number':int(number),'baseline_apk_sha256':rr.APK_SHA,'patch_sha256':ALPHA_SHA,'hidden_safety_patch_sha256':SAFETY_SHA,'base_patch_sha256':PATCH_SHA,'base_native_compile_receipt_sha256':BASE_DIAG_SHA,'hidden_native_receipt_sha256':DIAG_SHA,'native_compile_receipt_sha256':ALPHA_DIAG_SHA,'independent_box_native_receipt_sha256':BOX_PROOF_SHA,'native_link_evidence_receipt_sha256':LINK_SHA,'native_link_owner_comparison_sha256':CMP_SHA,'all_nine_independent_native_objects_sha256':exact_nine,'all_nine_independent_native_match':True,'exact_nine_owner_comparison_sha256':b.sha(REPORT/'exact-nine-owner-comparison.json'),'native_candidate_objects_sha256':candidate_objects,'native_compile_object_match':candidate_objects==alpha['new_objects'],'prior_safety_other_objects_sha256':remaining_objects,'prior_safety_other_object_match':remaining_objects==remaining_expected,'source_postimages':ALPHA_FILES,'prior_product_source_postimages':FILES,'supplemental_stock_source_receipt_sha256':supplemental_sha,'supplemental_stock_source_count':len(supplemental_rows),'changed_apk_entries':changed,'final_apk_receipt_sha256':b.sha(REPORT/'apk-receipt.json'),'apk_sha256':b.sha(apk),'apk_bytes':apk.stat().st_size,'stock_full_incremental_apk_graph_completed':True,'native_only_header_closure_proven':False,'independent_full_header_closure_proven':False,'native_only_abi_safe_link_verified':False,'runtime_verified':False,'quality_gate_complete':False,'test_only':True,'safety_experimental_only':True,'trace_only':True}
    published=REPORT/('Sandium-'+number+'.apk')
    shutil.copyfile(apk,published);b.need(b.sha(published)==result['apk_sha256'],'candidate artifact copy drift')
    b.write(REPORT/'candidate-receipt.json',result)
    print('SDM2C_ALPHA_WITNESS_TRACE_SIGNED_DIAGNOSTIC_APK_VERIFIED_RUNTIME_NOT_TESTED_NO_INDEPENDENT_HEADER_CLOSURE_CLAIM',flush=True)

if __name__=='__main__':
    head,a,d,alpha,exact_nine,r,n=gate()
    if sys.argv[1:]==['preflight']:
        for p in (rr.WORK,ROOT/b.SHARDS,ROOT/b.MANIFEST,ROOT/b.RECEIPT):
            b.need(not p.exists() and not p.is_symlink(),'fresh candidate worker required')
    elif sys.argv[1:]==['run']:run(head,a,d,alpha,exact_nine,r,n)
    else:raise ValueError('unknown isolated SDM candidate mode')
