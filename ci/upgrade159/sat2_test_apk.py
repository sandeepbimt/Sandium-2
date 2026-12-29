#!/usr/bin/env python3
"""Isolated SAT2A test APK on immutable authenticated #2046 restore.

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
BRANCH='experiment/sandium-m159-sat2a-test-apk-dec29'
PARENT='86367d3082b1342e200f14ab764f21907600fe39'
PARENT_TREE='871f0d4a3c9b4d836caabf95399bf02e51890a35'
CONFIG='ebc8687cd954d2dbca66ecf9d871fe9f7743d430'
DELTA={'M\t.circleci/config.yml','A\tci/upgrade159/sat2_test_apk.py','A\tci/upgrade159/sat2a-native-proof.json'}
PATCH=HERE/'sat2-native-compile.patch'
DIAG=HERE/'sat2a-native-proof.json'
PATCH_SHA='797e481fe2c8c0f2a69dab9144be57c545b6af30b904f169f9d2d2f8c212f532'
DIAG_SHA='e49ecd4a7c15692f2bc2ba59e5b0f5f12509c2a53dd508ad1632a53fdaa9f821'
FILES={
 'third_party/blink/renderer/core/dom/document.cc':('88848af5dfbd1444d1437c6a988f648883271bb5b2ef562c5545579268608e08','41c9616b4315b18c1e60b85ad501f7282495e06880c791c5cfc0ecd7831e9843'),
 'third_party/blink/renderer/core/dom/document.h':('cfd96cbea44b18de5e6e684b3325977ee26623fecf3ecdfa0f2e308b46a930c5','654049b4e9d8c5ea10b63793417a6840ff56a08c0acbb90385b56ecddd674697')}
REPORT=ROOT/'artifacts/sat2-test-apk'
ABOUT='chrome/android/java/res/xml/about_chrome_preferences.xml'
def gate():
    b.need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB')=='m159-sat2-test-apk','wrong isolated test lane')
    b.need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'release signing credentials prohibited')
    head=b.git(ROOT,'rev-parse','HEAD')
    b.need(head==os.environ['CIRCLE_SHA1'] and b.git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,PARENT] and b.git(ROOT,'rev-parse',PARENT+'^{tree}')==PARENT_TREE,'wrong reviewed direct parent')
    b.need(b.git(ROOT,'rev-parse',PARENT+':.circleci/config.yml')=='bba2dae994e295cbd78fc0ff9c2cd125ba91664c' and b.git(ROOT,'rev-parse',head+':.circleci/config.yml')==CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',PARENT,head).splitlines())==DELTA,'wrong reviewed successor delta/config')
    pins={'ci/upgrade159/reconstructed_readback.py':'57204e5d623f6bba449d23b1e5a2e6a8801d2ffbc973f028296cd2069c228bbf',
          'ci/upgrade159/reconstruct_full_backup.py':'cef619f11adebe681ca21f22f1600869fb20242b2362ae947829e9637ddfe970',
          'ci/upgrade159/full_workspace_backup.py':rr.HELPER_SHA,
          'ci/upgrade159/full_mode.py':'a85e23033a99d5b691554b992587c0cb3b45742caa31758babba2793edcb477e',
          'ci/upgrade159/full_admission.json':'566917731554d171d01c961eed80e3570b8f4084f1b3d60885bf9d10bf22e6d2',
          'ci/upgrade159/reconstruction-proof-pins.json':rr.PINS_SHA,
          'ci/upgrade159/reconstructed-producer-receipt.json':rr.RECEIPT_SHA,
          'ci/upgrade159/sat2-native-compile.patch':PATCH_SHA,
          'ci/upgrade159/sat2a-native-proof.json':DIAG_SHA}
    for name,h in pins.items():b.need(b.sha(b.safe(ROOT,name))==h,'wrong exact admission input '+name)
    a=b.js(HERE/'full_admission.json');b.need(a['approved'] is True and a['mode']=='full' and a['chromium']==b.CHROMIUM,'wrong original full product admission')
    for name,h in a['pinned_files'].items():b.need(b.sha(b.safe(ROOT,name))==h,'wrong retained original pin '+name)
    for row in (a['about_stage'],a['about_binary_verifier'],a['signing_graph_verifier'],a['final_verifier'],a['final_verifier']['owner_resolver']):
        b.need(b.sha(b.safe(ROOT,row['path']))==row['sha256'],'wrong original verifier pin '+row['path'])
    d=b.js(DIAG)
    b.need(d['checkout']==PARENT and d['patch_sha256']==PATCH_SHA and d['source_postimages']=={k:list(v) for k,v in FILES.items()} and d['native_compile_verified'] is True and d['original_apk_sha256']==rr.APK_SHA and d['original_apk_unchanged'] is True and d['apk_produced'] is False and d['signing_attempted'] is False,'wrong independent native compile receipt')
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
    for name,(pre,post) in FILES.items():b.need(b.sha(b.safe(src,name))==pre,'wrong reviewed SAT source preimage '+name)
    subprocess.run(['git','apply','--check',str(PATCH)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply',str(PATCH)],cwd=src,check=True,timeout=30)
    for name,(pre,post) in FILES.items():b.need(b.sha(b.safe(src,name))==post,'wrong exact SAT source postimage '+name)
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
    run_logged([sys.executable,str(b.safe(ROOT,signing['path'])),'--source',str(src),'--out',str(out),'--gn',str(gn),'--report',str(REPORT/'stock-signing-graph.json')],REPORT/'signing-graph.log',phase='sat2a-stock-apk-action',cwd=src,env=env,check=True)
    b.need(b.js(REPORT/'stock-signing-graph.json')==b.js(proof/'stock-signing-graph.json'),'stock APK signing graph changed')
    order=b.safe(ROOT,'ci/upgrade159/stage_public_arm64_orderfile_m159.py')
    run_logged([sys.executable,str(order),str(src),'--verify-gn',str(gn),'--out',str(out)],REPORT/'orderfile-gn.log',phase='sat2a-orderfile-link',cwd=src,env=env,check=True)
    # Actual full target and all original owning native compile edges, no manual patching APK.
    owners=runpy.run_path(str(b.safe(ROOT,a['final_verifier']['owner_resolver']['path'])))['resolve'](src,out,rr.WORK/'depot_tools',b.safe(ROOT,a['final_verifier']['prior_gates_path']))
    b.need(owners['targets'] and d['target'] in owners['targets'],'SAT native compile target missing from actual production graph')
    b.write(REPORT/'native-owner-graph.json',owners)
    verifier=b.safe(ROOT,a['final_verifier']['path'])
    v=runpy.run_path(str(verifier))
    b.need(v['base64_graph_proof'](src,out)==b.js(REPORT/'base64-native-owner-graph.json'),'Base64 graph differs from #2046')
    metrics=REPORT/'metrics.jsonl'
    run_logged(remote_command(out,str(metrics),'chrome_public_apk',2400,m159_extended=True)+owners['targets'],REPORT/'compile.log',phase='sat2a-complete-apk',cwd=src,env=env,check=True)
    b.write(REPORT/'full-remote-audit.json',audit(metrics,require_fresh=False))
    b.need(b.sha(apk)!=rr.APK_SHA,'original APK reused without candidate result')
    f.verify_overlay_postimages(src,b.js(REPORT/'actual-source-postimages.json'))
    b.need(b.sha(out/'args.gn')==base['args_sha256'],'wrong final build args')
    b.need(b.sha(b.safe(out,d['target']))!=d['old_object_sha256'],'SAT native object was not rebuilt')
    candidate_object=b.sha(b.safe(out,d['target']))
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
        with z.open('lib/arm64-v8a/libchrome.so') as stream:v['stream_gate'](stream,['SandiumSATHybridDiscovery','SandiumSATHybridProse'],[])
    # Re-run original independent package, signer, About, ART and feature gates.
    f.ART=REPORT
    f.independent_apk_gate(apk,a,env)
    run_logged([sys.executable,str(verifier),'--source',str(src),'--out',str(out),'--apk',str(apk),'--admission',str(HERE/'full_admission.json'),'--report',str(REPORT/'apk-receipt.json')],REPORT/'final-verifier.log',phase='sat2a-full-feature-native-art-proof',cwd=src,env=env,check=True)
    final=f.validate_final_receipt(head,a,apk)
    b.need(final['runtime_verified'] is False and final['all_reviewed_feature_proofs_verified'] is True,'wrong final candidate receipt')
    result={'schema':'sandium-m159-sat2a-isolated-test-apk-v1','checkout':head,'parent':PARENT,'pipeline_number':int(number),'baseline_apk_sha256':rr.APK_SHA,'patch_sha256':PATCH_SHA,'native_compile_receipt_sha256':DIAG_SHA,'native_candidate_object_sha256':candidate_object,'native_compile_object_match':candidate_object==d['new_object_sha256'],'source_postimages':FILES,'changed_apk_entries':changed,'final_apk_receipt_sha256':b.sha(REPORT/'apk-receipt.json'),'apk_sha256':b.sha(apk),'apk_bytes':apk.stat().st_size,'runtime_verified':False,'quality_gate_complete':False,'test_only':True}
    published=REPORT/('Sandium-'+number+'.apk')
    shutil.copyfile(apk,published);b.need(b.sha(published)==result['apk_sha256'],'candidate artifact copy drift')
    b.write(REPORT/'candidate-receipt.json',result)
    print('SAT2A_SIGNED_ISOLATED_TEST_APK_VERIFIED_RUNTIME_NOT_TESTED',flush=True)

if __name__=='__main__':
    head,a,d,r,n=gate()
    if sys.argv[1:]==['preflight']:
        for p in (rr.WORK,ROOT/b.SHARDS,ROOT/b.MANIFEST,ROOT/b.RECEIPT):
            b.need(not p.exists() and not p.is_symlink(),'fresh candidate worker required')
    elif sys.argv[1:]==['run']:run(head,a,d,r,n)
    else:raise ValueError('unknown isolated SAT candidate mode')
