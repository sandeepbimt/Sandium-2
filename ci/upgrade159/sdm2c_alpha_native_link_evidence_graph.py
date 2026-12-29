#!/usr/bin/env python3
"""Unsigned SDM2C native link evidence-only diagnostic on immutable authenticated #2046 restore.

Only reviewed SDM patch + dynamic About are admitted; stock M159 APK action
and all original feature, ART, signature gates remain required. No release
signing or key changes; no cache publication or daily-base promotion.
"""
import os,re,stat,json,sys,subprocess,shutil,runpy,struct,hashlib
from pathlib import Path
import full_workspace_backup as b
import reconstructed_readback as rr
import full_mode as f

ROOT=Path(__file__).resolve().parents[2]
HERE=ROOT/'ci/upgrade159'
BRANCH='experiment/sandium-m159-sdm2c-alpha-native-link-evidence-graph-dec29'
PARENT='30948f8040b0cfe41e2b466f2fda36dbd8e97b38'
PARENT_TREE='deaa73ed543c62a60dbe6307927bed912ff9a140'
CONFIG='2e33cd52a0f9a60d9dd5724cd3d1ebf199a73ce4'
DELTA={'A\tci/upgrade159/sdm2c_alpha_native_link_evidence_graph.py', 'M\t.circleci/config.yml'}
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
REPORT=ROOT/'artifacts/sdm2c-alpha-native-link-evidence-graph'
ABOUT='chrome/android/java/res/xml/about_chrome_preferences.xml'
ALPHA_PATCH=HERE/'sdm2c-alpha-witness-trace-only.patch'
ALPHA_DIAG=HERE/'sdm2c-alpha-witness-trace-native-proof.json'
ALPHA_SHA='13e0ee3afdf436f43a0e0c537238274289eb87ac11c7e47dac838b8a7fd8badb'
ALPHA_DIAG_SHA='ebea5ed01260860878e54cf793b1fe48a9a0e8ba305d5af43551a7c78ef47e45'
ALPHA_FILES={'third_party/blink/renderer/core/paint/image_painter.cc': ('b0055d722e10fc5bcb8210ec0800d9b47a4f98060f96edbdf4e5137e977d49a3', '49e723b23a98c2970de51ce65815cee37e71e4948e2192c4848209db9c73afc3'), 'third_party/blink/renderer/platform/graphics/bitmap_image.cc': ('4b6fac97ea3ea692ef08cfb6dba9ca4adc06b63d036d5c02ef43b247442452cf', '79effc55b42ebdbffda201edd1594ed89103e44b96700050b40d299b4da83203'), 'third_party/blink/renderer/platform/graphics/bitmap_image.h': ('fa01a2fbf22953c2e866432aeaa05f2fe45ed56283d3ee9a4a6ca3f82c3d5c5b', 'f6bd6ece06ef6d120ab459bd21cd5b848b1f2edb02978a0c9e035222089fae95'), 'third_party/blink/renderer/platform/graphics/deferred_image_decoder.cc': ('49b39b9a7da92701da46da83761828c75747b28e973588e5b2c755c317570920', '58d7c4a02792c8e9dba3438d79b8428a760e70d103600cfc5b420e3a3496caea'), 'third_party/blink/renderer/platform/graphics/deferred_image_decoder.h': ('6e84ed1f0763b595611c9144e14edb94325cc24f5219e37fc05fb426eae49316', '1c199c2fd60bb59433130a1b29e52dcfd10a9539865c3ee64531a05dcc8d1a6f'), 'third_party/blink/renderer/platform/graphics/image_decoder_wrapper.cc': ('96b19d4f002da173187f0797d25f8089ffdcdb906e561d174af822a0c01c60a7', 'f15a65c7a22ab1af223ec1738e3f9dc9371718cab1df302cac5695c3e5f9ee70'), 'third_party/blink/renderer/platform/graphics/image_frame_generator.cc': ('7ffa1463018c118df174e093f001f5d0936559badb1ffbc60f781aace27a81b0', '8be4f4f4601f6a445fe9949ccbd95a757ce8ba749e111b55ffc09a62763da1c2'), 'third_party/blink/renderer/platform/graphics/image_frame_generator.h': ('dbe7c8935635a4fb52260f5b5e1f6471f235fdf1404fbdc18626df522938e12d', 'b35bab7938a991c2353b947102aa4b80d2346ac792931a20910ed2029cf10e4f')}
ALPHA_SOURCES={name for name in ALPHA_FILES if name.endswith('.cc')}
SUPPLEMENTAL_STOCK={name for name in ALPHA_FILES if name!=PAINTER}
def gate():
    b.need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB')=='m159-sdm2c-alpha-native-link-evidence-graph','wrong isolated test lane')
    b.need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'release signing credentials prohibited')
    head=b.git(ROOT,'rev-parse','HEAD')
    b.need(head==os.environ['CIRCLE_SHA1'] and b.git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,PARENT] and b.git(ROOT,'rev-parse',PARENT+'^{tree}')==PARENT_TREE,'wrong reviewed direct parent')
    b.need(b.git(ROOT,'rev-parse',PARENT+':.circleci/config.yml')=='8476fc0c7251bc6f964ea85317d5b5992ff1272e' and b.git(ROOT,'rev-parse',head+':.circleci/config.yml')==CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',PARENT,head).splitlines())==DELTA,'wrong reviewed successor delta/config')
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
          'ci/upgrade159/sdm2c_alpha_witness_trace_test_apk.py':'04b3c09b186c86d730a09062cdeb08e75ba05f63d7430bf475c8a67fe6b04869',
          'ci/upgrade159/sdm2c_alpha_native_link_evidence.py':'075babbefc1055a487f13893823b521135b87dda602e0e5ee5b97058a2cd36b0'}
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
    r=b.js(rr.RECEIPT_PATH)
    b.need(r['producer_checkout']==rr.PRODUCER and r['reconstruction_checkout']==rr.RECOVERY and r['physical_key']==rr.KEY and r['output_proof']['apk_sha256']==rr.APK_SHA and r['workspace_absolute_path']==str(rr.WORK),'wrong exact restored receipt')
    number=os.environ['M159_PIPELINE'];b.need(re.fullmatch(r'[1-9][0-9]{0,9}',number),'missing real pipeline number')
    return head,a,d,alpha,r,number

def run(head,a,d,alpha,r,number):
    rr.restore(r)
    src,proof,_,base=rr.verified_folder(r)
    out=src/'out'/b.OUTPUT
    apk=out/'apks/ChromePublic.apk'
    REPORT.mkdir(parents=True,exist_ok=False)
    # Copy only authenticated prior proof inputs, never the old signed APK/receipt.
    for name in ('admitted-overlay-postimages.json','actual-source-postimages.json','base64-native-owner-graph.json','m159-base64-compatibility.json','m159-style-compatibility.json','m159-compatibility-fixes.json','m159-omnibox-scrim-compatibility.json','m159-extensions-menu-compatibility.json','m159-sequence-token-compatibility.json','m159-sheet-back-compatibility.json','m159-client-hint-map-compatibility.json'):
        shutil.copyfile(proof/name,REPORT/name)
    native=b.safe(out,'libchrome.so');b.need(native.is_file(),'missing restored native link output');old_native_sha=b.sha(native)
    b.need(b.sha(apk)==rr.APK_SHA and all(b.sha(b.safe(out,t))==h for t,h in d['old_objects'].items()) and all(b.sha(b.safe(out,t))==h for t,h in alpha['old_objects'].items()),'wrong exact authenticated prior outputs')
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
    posts={k:v[1] for k,v in FILES.items()};posts[PAINTER]=ALPHA_FILES[PAINTER][1]
    def reviewed_rows(name,actual):
        rows=b.js(REPORT/name)
        b.need(set(FILES)<=set(x[0] for x in rows) and not SUPPLEMENTAL_STOCK.intersection(x[0] for x in rows),'wrong exact original source inventory; supplemental rows must remain separate')
        revised=[[path,posts[path] if path in posts else digest,mode] for path,digest,mode in rows]
        b.need({x[0] for x,y in zip(revised,rows) if x!=y}==set(FILES),'unexpected source postimage roster delta')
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
    run_logged([sys.executable,str(b.safe(ROOT,signing['path'])),'--source',str(src),'--out',str(out),'--gn',str(gn),'--report',str(REPORT/'stock-signing-graph.json')],REPORT/'signing-graph.log',phase='sdm2c-alpha-native-link-evidence-stock-apk-action',cwd=src,env=env,check=True)
    b.need(b.js(REPORT/'stock-signing-graph.json')==b.js(proof/'stock-signing-graph.json'),'stock APK signing graph changed')
    order=b.safe(ROOT,'ci/upgrade159/stage_public_arm64_orderfile_m159.py')
    run_logged([sys.executable,str(order),str(src),'--verify-gn',str(gn),'--out',str(out)],REPORT/'orderfile-gn.log',phase='sdm2c-alpha-native-link-evidence-orderfile-link',cwd=src,env=env,check=True)
    # Actual full target and all original owning native compile edges, no manual patching APK.
    owners=runpy.run_path(str(b.safe(ROOT,a['final_verifier']['owner_resolver']['path'])))['resolve'](src,out,rr.WORK/'depot_tools',b.safe(ROOT,a['final_verifier']['prior_gates_path']))
    b.need(owners['targets'],'missing original production graph')
    resolver=runpy.run_path(str(b.safe(ROOT,a['final_verifier']['owner_resolver']['path'])))
    sources=[row['source'] for row in d['owners']]
    edges=resolver['graph_edges'](src,out,sources)
    alpha_sources=[row['source'] for row in alpha['owners']]
    alpha_edges=resolver['graph_edges'](src,out,alpha_sources)
    import tempfile
    def graph_label_trace(graph,root):
        graph.seek(0);digest=hashlib.sha256();labels=[];matched=0;lines=0
        for raw in graph:
            digest.update(raw);lines+=1
            value=raw.decode('utf-8',errors='replace').rstrip('\r\n')
            if 'libchrome' in value.lower() and len(value)<=4096:
                matched+=1
                if len(labels)<64:labels.append(value)
        return {'root_argument':root,'input_list_sha256':digest.hexdigest(),'input_line_count':lines,'matching_libchrome_labels':labels,'matching_count':matched,'labels_truncated':matched>len(labels),'literal_root_output_label_required':False}
    with tempfile.TemporaryFile() as graph:
        subprocess.run([str(rr.WORK/'depot_tools/ninja'),'-C',str(out),'-t','inputs','chrome_public_apk'],cwd=src,stdout=graph,check=True,timeout=180)
        b.need(graph.tell()<=512*1024**2,'production graph input bound');graph.seek(0)
        actual=resolver['reachable_owners'](graph,edges,sources)
        graph.seek(0);alpha_actual=resolver['reachable_owners'](graph,alpha_edges,alpha_sources)
        apk_input_trace=graph_label_trace(graph,'chrome_public_apk')
    b.write(REPORT/'apk-input-label-evidence.json',apk_input_trace)
    b.need(actual==d['owners'] and [x['target'] for x in actual]==d['targets'] and set(d['targets'])==set(d['old_objects'])==set(d['new_objects']),'SDM exact production target graph differs')
    b.need(alpha_actual==alpha['owners'] and [x['target'] for x in alpha_actual]==alpha['targets'],'wrong exact independently compiled #2076 reachable alpha owner graph')
    b.write(REPORT/'sdm-native-owner-graph.json',{'owners':actual,'targets':d['targets']})
    b.write(REPORT/'alpha-native-owner-graph.json',{'owners':alpha_actual,'targets':alpha['targets']})
    b.write(REPORT/'native-owner-graph.json',owners)
    requested=sorted(set(owners['targets']+d['targets']+alpha['targets']))
    with tempfile.TemporaryFile() as graph:
        subprocess.run([str(rr.WORK/'depot_tools/ninja'),'-C',str(out),'-t','inputs','libchrome.so'],cwd=src,stdout=graph,check=True,timeout=180)
        b.need(graph.tell()<=512*1024**2,'native graph input bound');graph.seek(0)
        native_actual=resolver['reachable_owners'](graph,edges,sources)
        graph.seek(0);native_alpha=resolver['reachable_owners'](graph,alpha_edges,alpha_sources)
        graph.seek(0);reachable={line.decode('utf-8').rstrip('\r\n') for line in graph}
        native_input_trace=graph_label_trace(graph,'libchrome.so')
    b.write(REPORT/'native-input-label-evidence.json',native_input_trace)
    b.need(native_actual==actual and native_alpha==alpha_actual and set(requested)<=reachable,'native link lacks exact production owner closure')
    b.write(REPORT/'native-link-graph.json',{'target':'libchrome.so','exact_selected_owners_apk_reachable':True,'exact_selected_owners_native_link_reachable':True,'requested_native_owners':requested,'alpha_owners':native_alpha,'prior_safety_owners':native_actual,'all_requested_reachable':True,'stock_signing_graph_sha256':b.sha(REPORT/'stock-signing-graph.json'),'apk_input_label_evidence_sha256':b.sha(REPORT/'apk-input-label-evidence.json'),'native_input_label_evidence_sha256':b.sha(REPORT/'native-input-label-evidence.json'),'literal_root_output_label_required':False,'independent_full_header_closure_proven':False})
    verifier=b.safe(ROOT,a['final_verifier']['path'])
    v=runpy.run_path(str(verifier))
    b.need(v['base64_graph_proof'](src,out)==b.js(REPORT/'base64-native-owner-graph.json'),'Base64 graph differs from #2046')
    # Preserve the original bounded strict-remote slice cap and audit both slices.
    audits=[]
    for index in (1,2):
        metrics=REPORT/('metrics-slice-'+str(index)+'.jsonl')
        log=REPORT/('compile-slice-'+str(index)+'.log')
        build=run_logged(remote_command(out,str(metrics),'libchrome.so',2400,m159_extended=True)+requested,log,phase='sdm2c-alpha-native-link-evidence-complete-native-link-slice-'+str(index),cwd=src,env=env)
        if build.returncode==124:
            summaries=re.findall(r'Build Failure: \d+ done, (\d+) failed, (\d+) remaining',log.read_text())
            b.need(index==1 and summaries and summaries[-1][0]=='0' and int(summaries[-1][1])>0,'cannot prove clean bounded time-limit interruption')
            audits.append(audit(metrics,require_fresh=False))
            verify_all_sources()
            continue
        build.check_returncode()
        audits.append(audit(metrics,require_fresh=False))
        break
    b.need(build.returncode==0,'bounded strict-remote native link incomplete')
    b.write(REPORT/'full-remote-audit.json',{k:sum(row[k] for row in audits) for k in audits[-1]})
    b.write(REPORT/'slice-remote-audits.json',audits)
    b.need(b.sha(apk)==rr.APK_SHA,'original signed APK changed in native-only lane')
    verify_all_sources()
    b.need(b.sha(out/'args.gn')==base['args_sha256'],'wrong final build args')
    # Collect exact evidence before any equality decision. This lane has no
    # APK creation, signing, or publication code, even if every hash matches.
    alpha_want=alpha['new_objects'];remaining_want={t:h for t,h in d['new_objects'].items() if t not in alpha_want}
    expected={**remaining_want,**alpha_want};old={**d['old_objects'],**alpha['old_objects']}
    b.need(len(expected)==9 and len(remaining_want)==4 and set(expected)==set(old),'wrong exact nine expected owner identities')
    owner_map={row['target']:row for row in actual+alpha_actual}
    def section_fingerprint(path):
        # Bounded object-only ELF64/LE section fingerprints; no unrelated files.
        if path.stat().st_size>64*1024**2:return {'status':'oversize'}
        data=path.read_bytes()
        if len(data)<64 or data[:6]!=b'\x7fELF\x02\x01':return {'status':'not_elf64_le','magic':data[:4].hex()}
        try:
            start=struct.unpack_from('<Q',data,40)[0];entsize,num,strings=struct.unpack_from('<HHH',data,58)
            if entsize!=64 or not 0<num<=8192 or strings>=num or start+num*entsize>len(data):return {'status':'unsupported_section_table'}
            rows=[struct.unpack_from('<IIQQQQIIQQ',data,start+i*entsize) for i in range(num)]
            ns=rows[strings];names=data[ns[4]:ns[4]+ns[5]];result=[]
            for n,typ,flags,address,off,size,link,info,align,entry in rows:
                stop=names.find(b'\0',n);name=names[n:stop if stop>=0 else len(names)].decode('utf-8',errors='replace')
                if typ!=8 and off+size>len(data):return {'status':'invalid_section_bounds'}
                result.append({'name':name,'type':typ,'flags':flags,'size':size,'sha256':None if typ==8 else hashlib.sha256(data[off:off+size]).hexdigest()})
            return {'status':'ok','machine':struct.unpack_from('<H',data,18)[0],'sections':result,'fingerprint_sha256':hashlib.sha256(json.dumps(result,sort_keys=True,separators=(',',':')).encode()).hexdigest()}
        except (struct.error,ValueError,IndexError):return {'status':'invalid_elf'}
    comparison=[];captured=0;objects_dir=REPORT/'mismatching-native-objects'
    with tempfile.TemporaryFile() as commands:
        # Read-only stock wrapper; unsupported -t commands is reported honestly.
        try:
            command_result=subprocess.run([str(rr.WORK/'depot_tools/ninja'),'-C',str(out),'-t','commands']+sorted(expected),cwd=src,stdout=commands,stderr=subprocess.STDOUT,timeout=120)
            command_proof={'available':command_result.returncode==0,'exit':command_result.returncode,'bytes':commands.tell()}
            if commands.tell()<=512*1024**2:
                commands.seek(0);command_proof['sha256']=hashlib.file_digest(commands,'sha256').hexdigest()
        except subprocess.TimeoutExpired:command_proof={'available':False,'reason':'timeout'}
    for t in sorted(expected):
        p=b.safe(out,t);actual_sha=b.sha(p);size=p.stat().st_size
        row={'target':t,'source':owner_map[t]['source'],'graph':owner_map[t]['graph'],'graph_sha256':owner_map[t]['graph_sha256'],'edge_sha256':owner_map[t]['edge_sha256'],'expected_independent_sha256':expected[t],'expected_receipt':'#2076' if t in alpha_want else '#2070','baseline_sha256':old[t],'actual_native_link_sha256':actual_sha,'actual_bytes':size,'exact_independent_match':actual_sha==expected[t],'equals_baseline':actual_sha==old[t],'elf':section_fingerprint(p)}
        if actual_sha!=expected[t] and size<=32*1024**2 and captured+size<=96*1024**2:
            objects_dir.mkdir(exist_ok=True);dest=objects_dir/(Path(t).name+'-'+actual_sha[:16]+'.o');shutil.copyfile(p,dest);b.need(b.sha(dest)==actual_sha,'mismatch object copy drift');captured+=size;row['captured_object']=dest.relative_to(REPORT).as_posix()
        comparison.append(row)
    b.write(REPORT/'owner-comparison.json',{'rows':comparison,'command_proof':command_proof,'args_sha256':b.sha(out/'args.gn'),'mismatch_count':sum(not x['exact_independent_match'] for x in comparison),'all_nine_exact_match':all(x['exact_independent_match'] for x in comparison),'captured_mismatch_bytes':captured,'native_link_target':'libchrome.so','no_apk_or_signing':True})
    print('SDM native link exact owner comparisons:',[(x['target'],x['exact_independent_match']) for x in comparison],flush=True)
    b.need(b.sha(native)!=old_native_sha,'restored native link reused unchanged')
    b.need(v['base64_graph_proof'](src,out)==b.js(REPORT/'base64-native-owner-graph.json'),'Base64 graph differs after native link')
    feature=b.js(b.safe(ROOT,a['final_verifier']['prior_gates_path']))
    positives=feature['linked_native_required']+['AttemptManager::TcpUnblockedSlowQuic','fanboy-cookiemonster','SandiumSDMAlphaPaint','SandiumSDMAlphaDecode'];negatives=feature['linked_native_forbidden']+['SandiumSDMDoubleGate']
    with native.open('rb') as stream:v['stream_gate'](stream,positives,negatives)
    verify_all_sources()
    b.need(b.sha(apk)==rr.APK_SHA,'original signed APK changed after native evidence collection')
    b.need(not any(p.suffix=='.apk' for p in REPORT.rglob('*')),'forbidden APK artifact in native evidence lane')
    result={'schema':'sandium-m159-sdm2c-alpha-native-link-evidence-v1','checkout':head,'parent':PARENT,'pipeline_number':int(number),'baseline_apk_sha256':rr.APK_SHA,'original_apk_unchanged':True,'patch_sha256':ALPHA_SHA,'hidden_safety_patch_sha256':SAFETY_SHA,'base_patch_sha256':PATCH_SHA,'native_compile_receipt_sha256':ALPHA_DIAG_SHA,'hidden_native_receipt_sha256':DIAG_SHA,'source_postimages':ALPHA_FILES,'prior_product_source_postimages':FILES,'supplemental_stock_source_receipt_sha256':supplemental_sha,'supplemental_stock_source_count':len(supplemental_rows),'owner_comparison_sha256':b.sha(REPORT/'owner-comparison.json'),'native_link_graph_sha256':b.sha(REPORT/'native-link-graph.json'),'native_link_sha256':b.sha(native),'native_link_bytes':native.stat().st_size,'native_link_completed':True,'native_positive_markers_verified':len(positives),'native_forbidden_markers_absent':len(negatives),'mismatch_count':sum(not x['exact_independent_match'] for x in comparison),'all_nine_exact_match':all(x['exact_independent_match'] for x in comparison),'full_feature_apk_gate_run':False,'independent_full_header_closure_proven':False,'abi_safe_link_verified':False,'apk_produced':False,'signing_attempted':False,'apk_published':False,'runtime_verified':False,'quality_gate_complete':False,'evidence_only':True,'trace_only':True}
    b.write(REPORT/'native-link-evidence.json',result)
    print('SDM2C_ALPHA_NATIVE_LINK_EVIDENCE_CAPTURED_NO_APK_NO_SIGNING_NO_PROMOTION',flush=True)

if __name__=='__main__':
    head,a,d,alpha,r,n=gate()
    if sys.argv[1:]==['preflight']:
        for p in (rr.WORK,ROOT/b.SHARDS,ROOT/b.MANIFEST,ROOT/b.RECEIPT):
            b.need(not p.exists() and not p.is_symlink(),'fresh candidate worker required')
    elif sys.argv[1:]==['run']:run(head,a,d,alpha,r,n)
    else:raise ValueError('unknown isolated SDM candidate mode')
