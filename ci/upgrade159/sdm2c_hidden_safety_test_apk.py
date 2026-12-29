#!/usr/bin/env python3
"""Isolated SDM2C hidden-sibling safety test APK on immutable authenticated #2046 restore.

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
BRANCH='experiment/sandium-m159-sdm2c-hidden-safety-test-apk-dec29'
PARENT='db0eba09a8ac5f0f8001b449a349f4c099e9fa2a'
PARENT_TREE='8e5a14afb2e2841872622076e5e4572d0c76dfc4'
CONFIG='7590549feae4d898c1cd3e206f6042a8c0a7cace'
DELTA={'M\t.circleci/config.yml','A\tci/upgrade159/sdm2c_hidden_safety_test_apk.py','A\tci/upgrade159/sdm2c-hidden-safety-native-proof.json'}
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
REPORT=ROOT/'artifacts/sdm2c-hidden-safety-test-apk'
ABOUT='chrome/android/java/res/xml/about_chrome_preferences.xml'
def gate():
    b.need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB')=='m159-sdm2c-hidden-safety-test-apk','wrong isolated test lane')
    b.need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'release signing credentials prohibited')
    head=b.git(ROOT,'rev-parse','HEAD')
    b.need(head==os.environ['CIRCLE_SHA1'] and b.git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,PARENT] and b.git(ROOT,'rev-parse',PARENT+'^{tree}')==PARENT_TREE,'wrong reviewed direct parent')
    b.need(b.git(ROOT,'rev-parse',PARENT+':.circleci/config.yml')=='51e157541c96f392c8c8deabd1ff3344319bc2ba' and b.git(ROOT,'rev-parse',head+':.circleci/config.yml')==CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',PARENT,head).splitlines())==DELTA,'wrong reviewed successor delta/config')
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
          'ci/upgrade159/sdm2c-hidden-safety-native-proof.json':DIAG_SHA}
    for name,h in pins.items():b.need(b.sha(b.safe(ROOT,name))==h,'wrong exact admission input '+name)
    a=b.js(HERE/'full_admission.json');b.need(a['approved'] is True and a['mode']=='full' and a['chromium']==b.CHROMIUM,'wrong original full product admission')
    for name,h in a['pinned_files'].items():b.need(b.sha(b.safe(ROOT,name))==h,'wrong retained original pin '+name)
    for row in (a['about_stage'],a['about_binary_verifier'],a['signing_graph_verifier'],a['final_verifier'],a['final_verifier']['owner_resolver']):
        b.need(b.sha(b.safe(ROOT,row['path']))==row['sha256'],'wrong original verifier pin '+row['path'])
    base_diag=b.js(BASE_DIAG)
    b.need(base_diag['schema']=='sandium-sdm2c-native-compile-diagnostic-v1' and base_diag['checkout']=='c880277f8778e168782d6175b7b9041d27495f3d' and base_diag['patch_sha256']==PATCH_SHA and base_diag['source_postimages']=={k:list(v) for k,v in BASE_FILES.items()} and base_diag['native_compile_verified'] is True and base_diag['original_apk_sha256']==rr.APK_SHA and base_diag['original_apk_unchanged'] is True and base_diag['apk_produced'] is False and base_diag['signing_attempted'] is False,'wrong exact prior #2060 native compile receipt')
    d=b.js(DIAG)
    b.need(d['schema']=='sandium-sdm2c-hidden-safety-native-diagnostic-v1' and d['checkout']==PARENT and d['parent']=='effa32e0c387aeb87f56cfc1760ea017f6b70918' and d['patch_sha256']==SAFETY_SHA and d['base_patch_sha256']==PATCH_SHA and d['base_native_receipt_sha256']==BASE_DIAG_SHA and d['source_postimages']=={k:list(v) for k,v in FILES.items()} and d['native_compile_verified'] is True and d['original_apk_sha256']==rr.APK_SHA and d['original_apk_unchanged'] is True and d['apk_produced'] is False and d['signing_attempted'] is False and d['safety_experimental_only'] is True and d['runtime_verified'] is False and d['quality_gate_complete'] is False,'wrong independent #2070 native safety receipt')
    b.need(len(d['targets'])==len(d['owners'])==len(d['old_objects'])==len(d['new_objects'])==5 and set(d['targets'])==set(d['old_objects'])==set(d['new_objects']) and {x['source'] for x in d['owners']}==SOURCES and d['owners']==base_diag['owners'] and d['targets']==base_diag['targets'] and d['old_objects']==base_diag['old_objects'],'wrong independent five safety objects, graph or authenticated baseline')
    image_target=next(x['target'] for x in d['owners'] if x['source']==PAINTER)
    b.need(d['new_objects'][image_target]!=d['old_objects'][image_target] and d['new_objects'][image_target]!=base_diag['new_objects'][image_target],'safety image object unexpectedly identical to baseline or C product object')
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
    b.need(b.sha(apk)==rr.APK_SHA and all(b.sha(b.safe(out,t))==h for t,h in d['old_objects'].items()),'wrong exact authenticated prior outputs')
    modes={}
    for name,(pre,post) in FILES.items():
        source=b.safe(src,name);b.need(b.sha(source)==pre,'wrong reviewed SDM source preimage '+name);modes[name]=stat.S_IMODE(source.stat().st_mode)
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
    about=runpy.run_path(str(b.safe(ROOT,a['about_stage']['path'])))
    p=b.safe(src,ABOUT);stock=about['verify'](p.read_bytes(),'2046');new=stock.replace(about['ANCHOR'],about['entry'](number)+about['ANCHOR'],1)
    b.need(about['verify'](new,number)==stock,'About inverse/reapply identity failed');p.write_bytes(new)
    posts={k:v[1] for k,v in FILES.items()}
    def reviewed_rows(name,actual):
        rows=b.js(REPORT/name)
        b.need(set(FILES)<=set(x[0] for x in rows),'missing old source inventory rows')
        revised=[[path,posts[path] if path in posts else (b.sha(p) if path==ABOUT and actual else digest),mode] for path,digest,mode in rows]
        b.need({x[0] for x,y in zip(revised,rows) if x!=y}==set(FILES)|({ABOUT} if actual else set()),'unexpected source postimage roster delta')
        (REPORT/name).write_text(json.dumps(revised,separators=(',',':'))+'\n')
    reviewed_rows('admitted-overlay-postimages.json',False)
    reviewed_rows('actual-source-postimages.json',True)
    sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'ci/experiments/raws-1538-ubo-apk')]
    from ci_remote import configure,remote_command,run_logged,audit
    env=dict(os.environ,PATH=str(rr.WORK/'depot_tools')+os.pathsep+os.environ['PATH'],DEPOT_TOOLS_UPDATE='0')
    # Use established strict remote build contract, no changes to signing or key.
    env,remote=configure(src,rr.WORK/'depot_tools',env)
    b.write(REPORT/'remote-configuration.json',remote)
    f.verify_overlay_postimages(src,b.js(REPORT/'actual-source-postimages.json'))
    gn=rr.WORK/'depot_tools/gn'
    signing=a['signing_graph_verifier']
    run_logged([sys.executable,str(b.safe(ROOT,signing['path'])),'--source',str(src),'--out',str(out),'--gn',str(gn),'--report',str(REPORT/'stock-signing-graph.json')],REPORT/'signing-graph.log',phase='sdm2c-hidden-safety-stock-apk-action',cwd=src,env=env,check=True)
    b.need(b.js(REPORT/'stock-signing-graph.json')==b.js(proof/'stock-signing-graph.json'),'stock APK signing graph changed')
    order=b.safe(ROOT,'ci/upgrade159/stage_public_arm64_orderfile_m159.py')
    run_logged([sys.executable,str(order),str(src),'--verify-gn',str(gn),'--out',str(out)],REPORT/'orderfile-gn.log',phase='sdm2c-hidden-safety-orderfile-link',cwd=src,env=env,check=True)
    # Actual full target and all original owning native compile edges, no manual patching APK.
    owners=runpy.run_path(str(b.safe(ROOT,a['final_verifier']['owner_resolver']['path'])))['resolve'](src,out,rr.WORK/'depot_tools',b.safe(ROOT,a['final_verifier']['prior_gates_path']))
    b.need(owners['targets'],'missing original production graph')
    resolver=runpy.run_path(str(b.safe(ROOT,a['final_verifier']['owner_resolver']['path'])))
    sources=[row['source'] for row in d['owners']]
    edges=resolver['graph_edges'](src,out,sources)
    import tempfile
    with tempfile.TemporaryFile() as graph:
        subprocess.run([str(rr.WORK/'depot_tools/ninja'),'-C',str(out),'-t','inputs','chrome_public_apk'],cwd=src,stdout=graph,check=True,timeout=180)
        b.need(graph.tell()<=512*1024**2,'production graph input bound');graph.seek(0)
        actual=resolver['reachable_owners'](graph,edges,sources)
    b.need(actual==d['owners'] and [x['target'] for x in actual]==d['targets'] and set(d['targets'])==set(d['old_objects'])==set(d['new_objects']),'SDM exact production target graph differs')
    b.write(REPORT/'sdm-native-owner-graph.json',{'owners':actual,'targets':d['targets']})
    b.write(REPORT/'native-owner-graph.json',owners)
    verifier=b.safe(ROOT,a['final_verifier']['path'])
    v=runpy.run_path(str(verifier))
    b.need(v['base64_graph_proof'](src,out)==b.js(REPORT/'base64-native-owner-graph.json'),'Base64 graph differs from #2046')
    # Preserve the original bounded strict-remote slice cap and audit both slices.
    audits=[]
    for index in (1,2):
        metrics=REPORT/('metrics-slice-'+str(index)+'.jsonl')
        log=REPORT/('compile-slice-'+str(index)+'.log')
        build=run_logged(remote_command(out,str(metrics),'chrome_public_apk',2400,m159_extended=True)+sorted(set(owners['targets']+d['targets'])),log,phase='sdm2c-hidden-safety-complete-apk-slice-'+str(index),cwd=src,env=env)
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
    candidate_objects={t:b.sha(b.safe(out,t)) for t in d['targets']}
    # Restoring the historical B policy may legitimately regain baseline
    # object bytes. Require exact independent #2070 receipt equality for all
    # five owners, not an artificial 'all objects differ' assertion.
    b.need(candidate_objects==d['new_objects'],'native safety object proof mismatch: all five independently compiled #2070 objects required before publication')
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
        with z.open('lib/arm64-v8a/libchrome.so') as stream:v['stream_gate'](stream,[],['SandiumSDMDoubleGate'])
    # Re-run original independent package, signer, About, ART and feature gates.
    f.ART=REPORT
    f.independent_apk_gate(apk,a,env)
    run_logged([sys.executable,str(verifier),'--source',str(src),'--out',str(out),'--apk',str(apk),'--admission',str(HERE/'full_admission.json'),'--report',str(REPORT/'apk-receipt.json')],REPORT/'final-verifier.log',phase='sdm2c-hidden-safety-full-feature-native-art-proof',cwd=src,env=env,check=True)
    final=f.validate_final_receipt(head,a,apk)
    b.need(final['runtime_verified'] is False and final['all_reviewed_feature_proofs_verified'] is True,'wrong final candidate receipt')
    b.need({t:b.sha(b.safe(out,t)) for t in d['targets']}==d['new_objects'],'native safety object proof changed after final verifier')
    result={'schema':'sandium-m159-sdm2c-hidden-safety-test-apk-v1','checkout':head,'parent':PARENT,'pipeline_number':int(number),'baseline_apk_sha256':rr.APK_SHA,'patch_sha256':SAFETY_SHA,'base_patch_sha256':PATCH_SHA,'base_native_compile_receipt_sha256':BASE_DIAG_SHA,'native_compile_receipt_sha256':DIAG_SHA,'native_candidate_objects_sha256':candidate_objects,'native_compile_object_match':candidate_objects==d['new_objects'],'source_postimages':FILES,'changed_apk_entries':changed,'final_apk_receipt_sha256':b.sha(REPORT/'apk-receipt.json'),'apk_sha256':b.sha(apk),'apk_bytes':apk.stat().st_size,'runtime_verified':False,'quality_gate_complete':False,'test_only':True,'safety_experimental_only':True}
    published=REPORT/('Sandium-'+number+'.apk')
    shutil.copyfile(apk,published);b.need(b.sha(published)==result['apk_sha256'],'candidate artifact copy drift')
    b.write(REPORT/'candidate-receipt.json',result)
    print('SDM2C_HIDDEN_SAFETY_SIGNED_TEST_APK_VERIFIED_RUNTIME_NOT_TESTED',flush=True)

if __name__=='__main__':
    head,a,d,r,n=gate()
    if sys.argv[1:]==['preflight']:
        for p in (rr.WORK,ROOT/b.SHARDS,ROOT/b.MANIFEST,ROOT/b.RECEIPT):
            b.need(not p.exists() and not p.is_symlink(),'fresh candidate worker required')
    elif sys.argv[1:]==['run']:run(head,a,d,r,n)
    else:raise ValueError('unknown isolated SDM candidate mode')
