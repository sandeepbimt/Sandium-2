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
BRANCH='experiment/sandium-m159-sat2b-normal-gate-trace-test-apk-dec29'
PARENT='d4a1a217431f87b19993bf70e5bf2fcf7c72949d'
PARENT_TREE='4f44f4469028fecb25ee8412e695dae778ff2369'
CONFIG='1490b6c0c11aff0ac34ea1dcb031a2be43cc6a06'
DELTA={'M\t.circleci/config.yml','A\tci/upgrade159/sat2b_normal_gate_trace_test_apk.py','A\tci/upgrade159/sat2b-normal-gate-trace-native-proof.json'}
PATCH=HERE/'sat2b-byline-native.patch'
BASE_DIAG=HERE/'sat2b-byline-native-proof.json'
SCOPE_DIAG=HERE/'sat2b-scope-native-proof.json'
DIAG=HERE/'sat2b-normal-gate-trace-native-proof.json'
PATCH_SHA='af087ea7228ba5bb26d7835086299a644223c8f44fcbe66dcfd8a31919c331e2'
BASE_DIAG_SHA='1115fd9da7a1a6f181b47c4cb3ed1954b0340e76251bca39316f997f2579133a'
SCOPE_DIAG_SHA='372c87ef5bf8271900a00bcb7315d7bb551730d4e4c0499316af17a22da6556a'
DIAG_SHA='c1f25f20d2206c969512a98701278ec6a523f845e4fe729fa19c711edd0a325e'
TRACE_PATCH=HERE/'sat2b-normal-gate-trace-native.patch'
TRACE_SHA='d3b0fc0140d170bbfc22aa992f3d13ebcc5b93408aa487861f2ec683503660bc'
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
FILES=dict(SCOPE_FILES)
FILES[DOC]=(BASE_FILES[DOC][0],'64b38e697a76400ec26f8361dc06a8c9d18b219368749f5bc1d94eb689287605')
REPORT=ROOT/'artifacts/sat2b-normal-gate-trace-test-apk'
ABOUT='chrome/android/java/res/xml/about_chrome_preferences.xml'
def gate():
    b.need(isinstance(DIAG_SHA,str) and re.fullmatch(r'[a-f0-9]{64}',DIAG_SHA),'HOLD: actual #2073 native receipt not reviewed and pinned')
    b.need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB')=='m159-sat2b-normal-gate-trace-test-apk','wrong isolated test lane')
    b.need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'release signing credentials prohibited')
    head=b.git(ROOT,'rev-parse','HEAD')
    b.need(head==os.environ['CIRCLE_SHA1'] and b.git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,PARENT] and b.git(ROOT,'rev-parse',PARENT+'^{tree}')==PARENT_TREE,'wrong reviewed direct parent')
    b.need(b.git(ROOT,'rev-parse',PARENT+':.circleci/config.yml')=='6ebcbea45d9d2859b974d951f8aca7cae0adfcc9' and b.git(ROOT,'rev-parse',head+':.circleci/config.yml')==CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',PARENT,head).splitlines())==DELTA,'wrong reviewed successor delta/config')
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
          'ci/upgrade159/sat2b-normal-gate-trace-native.patch':TRACE_SHA,
          'ci/upgrade159/sat2b-normal-gate-trace-native-proof.json':DIAG_SHA}
    for name,h in pins.items():b.need(b.sha(b.safe(ROOT,name))==h,'wrong exact admission input '+name)
    a=b.js(HERE/'full_admission.json');b.need(a['approved'] is True and a['mode']=='full' and a['chromium']==b.CHROMIUM,'wrong original full product admission')
    for name,h in a['pinned_files'].items():b.need(b.sha(b.safe(ROOT,name))==h,'wrong retained original pin '+name)
    for row in (a['about_stage'],a['about_binary_verifier'],a['signing_graph_verifier'],a['final_verifier'],a['final_verifier']['owner_resolver']):
        b.need(b.sha(b.safe(ROOT,row['path']))==row['sha256'],'wrong original verifier pin '+row['path'])
    b.need(b.sha(HERE/'sat2b-retry-native-compile.patch')=='688bc3faed8feae64ec4726115c245cc695670e44d1f198828762fdf88fbfa2d' and b.sha(HERE/'sat2b-native-proof.json')=='6f7bb66686dc16d0e3d71c640a404f481bc9f8ab20032d4663cfd436f6e20c45','wrong exact retained prior SAT2B evidence')
    prior=b.js(BASE_DIAG)
    b.need(prior['checkout']=='561355efbe4f04370ca6fe6475733ed0de4a6200' and prior['patch_sha256']==PATCH_SHA and prior['source_postimages']=={k:list(v) for k,v in BASE_FILES.items()} and prior['native_compile_verified'] is True and prior['original_apk_unchanged'] is True and prior['original_apk_sha256']==rr.APK_SHA and prior['apk_produced'] is False and prior['signing_attempted'] is False and prior['new_object_sha256']=='c697bc76f9f3b80bdc6e6b9dd39656991b9feb2028f8b90e0ef3799f5c02773d','wrong exact prior #2063 independent native proof')
    scope=b.js(SCOPE_DIAG)
    d=b.js(DIAG)
    b.need(scope['schema']=='sandium-sat2b-scope-native-diagnostic-v1' and scope['parent']=='561355efbe4f04370ca6fe6475733ed0de4a6200' and scope['target']=='obj/third_party/blink/renderer/core/core_hot/document.o' and scope['old_object_sha256']=='5b7bd532cb3b9dce05bb9e608628b386e63a88c24bacbe2b9df016d0be51f150' and re.fullmatch(r'[a-f0-9]{64}',scope['new_object_sha256']) and scope['new_object_sha256']!=scope['old_object_sha256'] and scope['new_object_sha256']=='04c333c3c2fdd10be18dd4f755117e26b32bc232f049eae45e90d11891da5dfa' and type(scope['new_object_bytes']) is int and scope['new_object_bytes']==6623720 and scope['trace_only'] is False and scope['normal_lifecycle_scope_candidate'] is True and scope['base_patch_sha256']==PATCH_SHA and scope['base_native_receipt_sha256']==BASE_DIAG_SHA and scope['runtime_verified'] is False and scope['quality_gate_complete'] is False,'wrong exact #2069 actual native object/lineage proof')
    b.need(d['schema']=='sandium-sat2b-normal-gate-trace-native-diagnostic-v1' and d['parent']=='b4ff518a1199fc886cc27fbb63f696573799191a' and d['target']=='obj/third_party/blink/renderer/core/core_hot/document.o' and d['old_object_sha256']=='5b7bd532cb3b9dce05bb9e608628b386e63a88c24bacbe2b9df016d0be51f150' and re.fullmatch(r'[a-f0-9]{64}',d['new_object_sha256']) and d['new_object_sha256']!=d['old_object_sha256'] and d['new_object_sha256']=='36f82b228508996c960299f8e10a6c8b163f942aa67b1b182912ee2a83c5eba8' and type(d['new_object_bytes']) is int and d['new_object_bytes']==6695508 and d['trace_only'] is True and d['normal_lifecycle_scope_candidate'] is True and d['scope_patch_sha256']==SCOPE_SHA and d['scope_native_receipt_sha256']==SCOPE_DIAG_SHA and d['base_patch_sha256']==PATCH_SHA and d['base_native_receipt_sha256']==BASE_DIAG_SHA and d['runtime_verified'] is False and d['quality_gate_complete'] is False,'wrong exact #2073 actual native object/lineage proof')
    b.need(scope['checkout']=='dd0873f33652b8aee702c66ef4ff5cd0dae1662f' and scope['patch_sha256']==SCOPE_SHA and scope['source_postimages']=={k:list(v) for k,v in SCOPE_FILES.items()} and scope['native_compile_verified'] is True and scope['original_apk_sha256']==rr.APK_SHA and scope['original_apk_unchanged'] is True and scope['apk_produced'] is False and scope['signing_attempted'] is False,'wrong exact prior scope native compile receipt')
    b.need(d['checkout']==PARENT and d['patch_sha256']==TRACE_SHA and d['source_postimages']=={k:list(v) for k,v in FILES.items()} and d['native_compile_verified'] is True and d['original_apk_sha256']==rr.APK_SHA and d['original_apk_unchanged'] is True and d['apk_produced'] is False and d['signing_attempted'] is False,'wrong independent native compile receipt')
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
    b.need(b.sha(apk)==rr.APK_SHA and b.sha(b.safe(out,d['target']))==d['old_object_sha256'],'wrong exact authenticated prior outputs')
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
    subprocess.run(['git','apply','--check','--whitespace=nowarn',str(TRACE_PATCH)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply','--whitespace=nowarn',str(TRACE_PATCH)],cwd=src,check=True,timeout=30)
    for name,(pre,post) in FILES.items():
        source=b.safe(src,name);b.need(b.sha(source)==post,'wrong exact trace-only source postimage '+name)
        if stat.S_IMODE(source.stat().st_mode)!=modes[name]:source.chmod(modes[name])
        b.need(stat.S_IMODE(source.stat().st_mode)==modes[name],'wrong exact trace-only source mode '+name)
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
    run_logged([sys.executable,str(b.safe(ROOT,signing['path'])),'--source',str(src),'--out',str(out),'--gn',str(gn),'--report',str(REPORT/'stock-signing-graph.json')],REPORT/'signing-graph.log',phase='sat2b-stock-apk-action',cwd=src,env=env,check=True)
    b.need(b.js(REPORT/'stock-signing-graph.json')==b.js(proof/'stock-signing-graph.json'),'stock APK signing graph changed')
    order=b.safe(ROOT,'ci/upgrade159/stage_public_arm64_orderfile_m159.py')
    run_logged([sys.executable,str(order),str(src),'--verify-gn',str(gn),'--out',str(out)],REPORT/'orderfile-gn.log',phase='sat2b-orderfile-link',cwd=src,env=env,check=True)
    # Actual full target and all original owning native compile edges, no manual patching APK.
    owners=runpy.run_path(str(b.safe(ROOT,a['final_verifier']['owner_resolver']['path'])))['resolve'](src,out,rr.WORK/'depot_tools',b.safe(ROOT,a['final_verifier']['prior_gates_path']))
    b.need(owners['targets'] and d['target'] in owners['targets'],'SAT native compile target missing from actual production graph')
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
        build=run_logged(remote_command(out,str(metrics),'chrome_public_apk',2400,m159_extended=True)+owners['targets'],log,phase='sat2b-complete-apk-slice-'+str(index),cwd=src,env=env)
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
    b.need(b.sha(b.safe(out,d['target']))!=d['old_object_sha256'],'SAT native object was not rebuilt')
    candidate_object=b.sha(b.safe(out,d['target']))
    b.need(candidate_object==d['new_object_sha256'],'independent native object mismatch')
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
        with z.open('lib/arm64-v8a/libchrome.so') as stream:v['stream_gate'](stream,['SandiumSATHybridDiscovery','SandiumSATHybridProse','SandiumSATHybridAuthorPreflight','SandiumSATHybridProbeCount','SandiumSATDeclaredBodyByline','SandiumSATNormalLifecycleTransaction','SandiumSATLifecyclePathEntry','SandiumSATNormalLifecycleGate','SandiumSATNormalLifecyclePrepared','SandiumSATNormalLifecycleFirstPaint','SandiumSATHybridGate'],['SandiumSATHybridFirstPaintGate'])
    # Re-run original independent package, signer, About, ART and feature gates.
    f.ART=REPORT
    f.independent_apk_gate(apk,a,env)
    run_logged([sys.executable,str(verifier),'--source',str(src),'--out',str(out),'--apk',str(apk),'--admission',str(HERE/'full_admission.json'),'--report',str(REPORT/'apk-receipt.json')],REPORT/'final-verifier.log',phase='sat2b-full-feature-native-art-proof',cwd=src,env=env,check=True)
    final=f.validate_final_receipt(head,a,apk)
    b.need(final['runtime_verified'] is False and final['all_reviewed_feature_proofs_verified'] is True,'wrong final candidate receipt')
    result={'schema':'sandium-m159-sat2b-normal-gate-trace-isolated-diagnostic-apk-v1','checkout':head,'parent':PARENT,'pipeline_number':int(number),'baseline_apk_sha256':rr.APK_SHA,'patch_sha256':TRACE_SHA,'scope_patch_sha256':SCOPE_SHA,'scope_native_receipt_sha256':SCOPE_DIAG_SHA,'base_patch_sha256':PATCH_SHA,'base_native_receipt_sha256':BASE_DIAG_SHA,'trace_only':True,'normal_lifecycle_scope_candidate':True,'native_compile_receipt_sha256':DIAG_SHA,'native_candidate_object_sha256':candidate_object,'native_compile_object_match':candidate_object==d['new_object_sha256'],'source_postimages':FILES,'changed_apk_entries':changed,'final_apk_receipt_sha256':b.sha(REPORT/'apk-receipt.json'),'apk_sha256':b.sha(apk),'apk_bytes':apk.stat().st_size,'runtime_verified':False,'quality_gate_complete':False,'test_only':True}
    published=REPORT/('Sandium-'+number+'.apk')
    shutil.copyfile(apk,published);b.need(b.sha(published)==result['apk_sha256'],'candidate artifact copy drift')
    b.write(REPORT/'candidate-receipt.json',result)
    print('SAT2B_NORMAL_GATE_TRACE_SIGNED_DIAGNOSTIC_APK_VERIFIED_RUNTIME_NOT_TESTED',flush=True)

if __name__=='__main__':
    head,a,d,r,n=gate()
    if sys.argv[1:]==['preflight']:
        for p in (rr.WORK,ROOT/b.SHARDS,ROOT/b.MANIFEST,ROOT/b.RECEIPT):
            b.need(not p.exists() and not p.is_symlink(),'fresh candidate worker required')
    elif sys.argv[1:]==['run']:run(head,a,d,r,n)
    else:raise ValueError('unknown isolated SAT candidate mode')
