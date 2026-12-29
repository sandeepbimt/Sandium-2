#!/usr/bin/env python3
"""Compile-only alpha witness diagnostic; no product policy, APK, link or signing change.
This is not an APK build, release, signing admission or backup publication.
"""
import hashlib,json,os,stat,subprocess,sys,tempfile,re
from pathlib import Path
import full_workspace_backup as b
import reconstructed_readback as rr
import resolve_native_owners as resolver
ROOT=Path(__file__).resolve().parents[2]
PARENT='ee2d00485c62df432d5860eea9412a0465872304'
PARENT_TREE='106370c268be1298a36d5a77b0a920d62f14e6ce'
BRANCH='experiment/sandium-m159-sdm2c-alpha-witness-trace-native-dec29'
CONFIG='b84562460ddcd8567b00e7bf939209e42ffd6d33'
PATCH=ROOT/'ci/upgrade159/sdm2c-native-compile.patch'
PATCH_SHA='224dfbbac9fdf6dc42caca5b2f1504fbfaf4d661d88dfc3d993933875a936882'
DELTA={'M\t.circleci/config.yml','A\tci/upgrade159/sdm2c_alpha_witness_trace_native.py','A\tci/upgrade159/sdm2c-alpha-witness-trace-only.patch'}
FILES={
'third_party/blink/renderer/core/paint/sandium_brand_contrast.h':('76a179fedf341b3531c6f8932cb9f193c2dd8ab4e63001c6336822eed997cf79','0d4bd23a1b5c53b70f88522c62eb3d58679604da8d0c0b2357470a7e92de96d8'),
 'third_party/blink/renderer/core/paint/image_painter.cc':('aa8796cbae3b4be762d723ebc09e0f67b05ae9dd4a0c0456f5cb7b76d668f035','b0055d722e10fc5bcb8210ec0800d9b47a4f98060f96edbdf4e5137e977d49a3')}
BASE_FILES=FILES
SAFETY_PATCH=ROOT/'ci/upgrade159/sdm2c-hidden-safety-native.patch'
SAFETY_SHA='65bf2a757ff95e6a83700cb80b41ef2bdc142f59653cc4a1cbd16c2b787e8534'
BASE_PROOF=ROOT/'ci/upgrade159/sdm2c-native-proof.json'
BASE_PROOF_SHA='86ce3767c08a97d0574cfea0b3ec77f6f53a50ad85f730ca5124df12f7bd8e75'
HEADER='third_party/blink/renderer/core/paint/sandium_brand_contrast.h'
PAINTER='third_party/blink/renderer/core/paint/image_painter.cc'
FILES={HEADER:(BASE_FILES[HEADER][0],'103775c6d8df9dab3067d9f84e686cb9882ebe1d765c7164d9da015a932ad441'),PAINTER:(BASE_FILES[PAINTER][0],'b0055d722e10fc5bcb8210ec0800d9b47a4f98060f96edbdf4e5137e977d49a3')}
SOURCES=['third_party/blink/renderer/core/paint/'+name+'.cc' for name in ('box_painter_base','image_painter','svg_image_painter','svg_root_painter','svg_shape_painter')]
RESOLVER_SHA='567828ce7ec713c0c3bb37574e67e33657a54840266835094284511dde751d06'
REPORT=ROOT/'artifacts/sdm2c-alpha-witness-trace-native'
ALPHA_PATCH=ROOT/'ci/upgrade159/sdm2c-alpha-witness-trace-only.patch'
ALPHA_SHA='13e0ee3afdf436f43a0e0c537238274289eb87ac11c7e47dac838b8a7fd8badb'
ALPHA_FILES={'third_party/blink/renderer/platform/graphics/image_frame_generator.h': ('dbe7c8935635a4fb52260f5b5e1f6471f235fdf1404fbdc18626df522938e12d', 'b35bab7938a991c2353b947102aa4b80d2346ac792931a20910ed2029cf10e4f'), 'third_party/blink/renderer/platform/graphics/image_frame_generator.cc': ('7ffa1463018c118df174e093f001f5d0936559badb1ffbc60f781aace27a81b0', '8be4f4f4601f6a445fe9949ccbd95a757ce8ba749e111b55ffc09a62763da1c2'), 'third_party/blink/renderer/platform/graphics/image_decoder_wrapper.cc': ('96b19d4f002da173187f0797d25f8089ffdcdb906e561d174af822a0c01c60a7', 'f15a65c7a22ab1af223ec1738e3f9dc9371718cab1df302cac5695c3e5f9ee70'), 'third_party/blink/renderer/platform/graphics/deferred_image_decoder.h': ('6e84ed1f0763b595611c9144e14edb94325cc24f5219e37fc05fb426eae49316', '1c199c2fd60bb59433130a1b29e52dcfd10a9539865c3ee64531a05dcc8d1a6f'), 'third_party/blink/renderer/platform/graphics/deferred_image_decoder.cc': ('49b39b9a7da92701da46da83761828c75747b28e973588e5b2c755c317570920', '58d7c4a02792c8e9dba3438d79b8428a760e70d103600cfc5b420e3a3496caea'), 'third_party/blink/renderer/platform/graphics/bitmap_image.h': ('fa01a2fbf22953c2e866432aeaa05f2fe45ed56283d3ee9a4a6ca3f82c3d5c5b', 'f6bd6ece06ef6d120ab459bd21cd5b848b1f2edb02978a0c9e035222089fae95'), 'third_party/blink/renderer/platform/graphics/bitmap_image.cc': ('4b6fac97ea3ea692ef08cfb6dba9ca4adc06b63d036d5c02ef43b247442452cf', '79effc55b42ebdbffda201edd1594ed89103e44b96700050b40d299b4da83203'), 'third_party/blink/renderer/core/paint/image_painter.cc': ('b0055d722e10fc5bcb8210ec0800d9b47a4f98060f96edbdf4e5137e977d49a3', '49e723b23a98c2970de51ce65815cee37e71e4948e2192c4848209db9c73afc3')}
HIDDEN_PROOF=ROOT/'ci/upgrade159/sdm2c-hidden-safety-native-proof.json'
HIDDEN_PROOF_SHA='14d8c016ee43b1c2e72030057c737291b113808006289a2880563cb6bd9a64a0'
ALPHA_SOURCES=sorted(k for k in ALPHA_FILES if k.endswith('.cc'))
ALPHA_HEADERS={k for k in ALPHA_FILES if k.endswith('.h')}
MAX_DISCOVERED_TARGETS=64
def gate():
    b.need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB')=='m159-sdm2c-alpha-witness-trace-native','wrong isolated compile-only lane')
    b.need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'signing credentials prohibited')
    os.environ.pop('BUILDBUDDY_API_KEY',None)
    head=b.git(ROOT,'rev-parse','HEAD')
    b.need(head==os.environ['CIRCLE_SHA1'] and b.git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,PARENT] and b.git(ROOT,'rev-parse',PARENT+'^{tree}')==PARENT_TREE,'wrong exact compile ancestry')
    b.need(b.git(ROOT,'rev-parse',PARENT+':.circleci/config.yml')=='7590549feae4d898c1cd3e206f6042a8c0a7cace' and b.git(ROOT,'rev-parse',head+':.circleci/config.yml')==CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',PARENT,head).splitlines())==DELTA,'wrong exact reviewed compile delta')
    b.need(b.sha(PATCH)==PATCH_SHA and b.sha(Path(rr.__file__))=='57204e5d623f6bba449d23b1e5a2e6a8801d2ffbc973f028296cd2069c228bbf','wrong exact diagnostic patch or readback helper')
    b.need(b.sha(Path(b.__file__))==rr.HELPER_SHA and b.sha(Path(rr.reconstruction.__file__))=='cef619f11adebe681ca21f22f1600869fb20242b2362ae947829e9637ddfe970' and b.sha(rr.PINS)==rr.PINS_SHA and b.sha(rr.RECEIPT_PATH)==rr.RECEIPT_SHA,'wrong pinned verification tools or receipt')
    b.need(b.sha(Path(resolver.__file__))==RESOLVER_SHA,'wrong exact owner-graph resolver')
    b.need(b.sha(SAFETY_PATCH)==SAFETY_SHA and b.sha(BASE_PROOF)==BASE_PROOF_SHA,'wrong reviewed safety patch or #2060 native receipt')
    d=b.js(BASE_PROOF)
    b.need(d['schema']=='sandium-sdm2c-native-compile-diagnostic-v1' and d['checkout']=='c880277f8778e168782d6175b7b9041d27495f3d' and d['patch_sha256']==PATCH_SHA and d['source_postimages']=={k:list(v) for k,v in BASE_FILES.items()} and d['native_compile_verified'] is True and d['original_apk_sha256']==rr.APK_SHA and d['original_apk_unchanged'] is True and d['apk_produced'] is False and d['signing_attempted'] is False,'wrong exact prior #2060 native compile receipt')
    b.need(len(d['owners'])==len(d['targets'])==len(d['old_objects'])==len(d['new_objects'])==5 and set(d['targets'])==set(d['old_objects'])==set(d['new_objects']) and {x['source'] for x in d['owners']}==set(SOURCES),'wrong exact #2060 object/owner scope')
    b.need(b.sha(ALPHA_PATCH)==ALPHA_SHA and b.sha(HIDDEN_PROOF)==HIDDEN_PROOF_SHA,'wrong exact alpha trace patch or independent #2070 safety receipt')
    h=b.js(HIDDEN_PROOF)
    b.need(h['schema']=='sandium-sdm2c-hidden-safety-native-diagnostic-v1' and h['checkout']=='db0eba09a8ac5f0f8001b449a349f4c099e9fa2a' and h['parent']=='effa32e0c387aeb87f56cfc1760ea017f6b70918' and h['patch_sha256']==SAFETY_SHA and h['base_patch_sha256']==PATCH_SHA and h['base_native_receipt_sha256']==BASE_PROOF_SHA and h['source_postimages']=={k:list(v) for k,v in FILES.items()} and h['native_compile_verified'] is True and h['original_apk_sha256']==rr.APK_SHA and h['original_apk_unchanged'] is True and h['apk_produced'] is False and h['signing_attempted'] is False and h['safety_experimental_only'] is True and h['runtime_verified'] is False and h['quality_gate_complete'] is False,'wrong exact prior safety native receipt')
    b.need(h['owners']==d['owners'] and h['targets']==d['targets'] and h['old_objects']==d['old_objects'] and set(h['new_objects'])==set(h['targets']),'wrong safety object/owner graph proof')
    r=b.js(rr.RECEIPT_PATH)
    b.need(r['producer_checkout']==rr.PRODUCER and r['reconstruction_checkout']==rr.RECOVERY and r['physical_key']==rr.KEY and r['output_proof']['apk_sha256']==rr.APK_SHA and r['workspace_absolute_path']==str(rr.WORK),'wrong exact reconstructed receipt')
    return head,r
def dependency_audit(ninja,src,out,reachable,direct):
    # Optional read-only journal inspection. The pinned depot_tools wrapper may
    # reject -t deps under Siso state; do not bypass it or claim total closure.
    report={'method':'pinned ninja -t deps (read-only, optional)', 'full_header_closure_proven':False,'all_reachable_header_dependents_proven':False,'journal_readable':False,'matching_objects':{},'valid_records':0,'stale_records':0,'reachable_object_records':0,'direct_records':[], 'fallback_reason':None}
    header_abs={str((src/k).resolve()):k for k in ALPHA_HEADERS}
    with tempfile.TemporaryFile() as journal:
        try:
            p=subprocess.run([str(ninja),'-C',str(out),'-t','deps'],cwd=src,stdout=journal,stderr=subprocess.STDOUT,timeout=180)
        except subprocess.TimeoutExpired:
            report['fallback_reason']='dependency journal query timed out';return report,[]
        if p.returncode!=0:
            report['fallback_reason']='pinned wrapper did not permit or could not read dependency journal';report['tool_exit']=p.returncode;return report,[]
        if journal.tell()>512*1024**2:
            report['fallback_reason']='dependency journal exceeded byte bound';return report,[]
        report['journal_bytes']=journal.tell();journal.seek(0);digest=hashlib.sha256();current=None;matched={};seen=set();header_counts={k:0 for k in ALPHA_HEADERS}
        for raw in journal:
            digest.update(raw)
            line=raw.decode('utf-8',errors='replace').rstrip('\r\n')
            if not line.startswith((' ','\t')):
                current=None
                m=re.fullmatch(r'(.+): #deps (\d+), deps mtime .+ \((VALID|STALE)\)',line)
                if not m:continue
                t=m.group(1)
                if m.group(3)=='VALID':report['valid_records']+=1
                else:report['stale_records']+=1
                if t in reachable:
                    current=t;seen.add(t)
                continue
            if current is not None:
                dep=line.strip()
                key=header_abs.get(os.path.normpath(os.path.join(str(out),dep)))
                if key is not None:matched.setdefault(current,set()).add(key)
        report['journal_sha256']=digest.hexdigest();report['reachable_object_records']=len(seen);report['direct_records']=sorted(set(direct)&seen);report['matching_objects']={k:sorted(v) for k,v in sorted(matched.items())};report['journal_readable']=bool(report['valid_records'] or report['stale_records'])
        for v in matched.values():
            for k in v:header_counts[k]+=1
        report['matching_header_counts']=header_counts
        if not report['journal_readable']:
            report['fallback_reason']='no parsed dependency records (Siso may use a different journal)';return report,[]
        if set(report['direct_records'])!=set(direct):
            report['fallback_reason']='dependency journal lacks some direct owner records; no closure claim';return report,[]
        extras=sorted(set(matched)-set(direct))
        if len(set(direct)|set(extras))>MAX_DISCOVERED_TARGETS:
            report['fallback_reason']='discovered reachable dependents exceed bounded native-only compile scope';return report,[]
        for t in extras:resolver.target_name(t)
        return report,extras

def run(head,r):
    rr.restore(r)
    src,proof,_,outputs=rr.verified_folder(r)
    out=src/'out'/b.OUTPUT;orig_apk=out/'apks/ChromePublic.apk'
    b.need(b.sha(orig_apk)==rr.APK_SHA,'original output differs')
    ninja=rr.WORK/'depot_tools'/'ninja'
    edges=resolver.graph_edges(src,out,ALPHA_SOURCES)
    prior_edges=resolver.graph_edges(src,out,SOURCES)
    with tempfile.TemporaryFile() as result:
        subprocess.run([str(ninja),'-C',str(out),'-t','inputs','chrome_public_apk'],cwd=src,stdout=result,check=True,timeout=180)
        b.need(result.tell()<=512*1024**2,'production graph inputs exceed bound')
        result.seek(0);owners=resolver.reachable_owners(result,edges,ALPHA_SOURCES)
        result.seek(0);prior_owners=resolver.reachable_owners(result,prior_edges,SOURCES)
        result.seek(0);reachable=set()
        for raw in result:
            value=raw.decode('utf-8',errors='strict').rstrip('\r\n')
            if re.fullmatch(r'obj/[A-Za-z0-9_./+-]+\.o',value):reachable.add(resolver.target_name(value))
    direct=[e['target'] for e in owners]
    h=b.js(HIDDEN_PROOF)
    b.need(prior_owners==h['owners'] and {t:b.sha(b.safe(out,t)) for t in h['targets']}==h['old_objects'],'wrong authentic prior production paint graph or baseline objects')
    b.need({e['source'] for e in owners}==set(ALPHA_SOURCES) and len(direct)==len(set(direct))==len(ALPHA_SOURCES),'wrong exact direct alpha owner scope')
    audit,extras=dependency_audit(ninja,src,out,reachable,direct)
    targets=sorted(set(direct)|set(extras));audit['reachable_object_count']=len(reachable);audit['direct_targets']=direct;audit['selected_extra_targets']=extras;audit['compiled_all_discovered_matches']=set(audit['matching_objects'])<=set(targets) and audit['journal_readable'] and not audit['fallback_reason']
    b.need(len(targets)<=MAX_DISCOVERED_TARGETS and set(targets)<=reachable,'unsafe or unbounded native compile targets')
    before={t:b.sha(b.safe(out,t)) for t in targets}
    all_paths=set(BASE_FILES)|set(ALPHA_FILES);modes={}
    for name in all_paths:
        p=b.safe(src,name);pre=BASE_FILES[name][0] if name in BASE_FILES else ALPHA_FILES[name][0]
        b.need(p.is_file() and b.sha(p)==pre,'wrong exact restore preimage '+name);modes[name]=stat.S_IMODE(p.stat().st_mode)
    def apply_exact(patch,files):
        for name,(pre,_) in files.items():b.need(b.sha(b.safe(src,name))==pre,'wrong patch preimage '+name)
        subprocess.run(['git','apply','--check','--whitespace=nowarn',str(patch)],cwd=src,check=True,timeout=30)
        subprocess.run(['git','apply','--whitespace=nowarn',str(patch)],cwd=src,check=True,timeout=30)
        for name,(_,post) in files.items():
            p=b.safe(src,name);b.need(b.sha(p)==post,'wrong exact patch postimage '+name)
            if stat.S_IMODE(p.stat().st_mode)!=modes[name]:p.chmod(modes[name])
            b.need(stat.S_IMODE(p.stat().st_mode)==modes[name],'wrong exact patch mode '+name)
    apply_exact(PATCH,BASE_FILES)
    # This prior safety patch only changes the header, not image painter.
    apply_exact(SAFETY_PATCH,{HEADER:(BASE_FILES[HEADER][1],FILES[HEADER][1])})
    for name,(_,post) in FILES.items():b.need(b.sha(b.safe(src,name))==post,'wrong exact #2072 safety postimage '+name)
    apply_exact(ALPHA_PATCH,ALPHA_FILES)
    b.need(b'SandiumSDMAlphaPaint' in b.safe(src,PAINTER).read_bytes() and b'SandiumSDMAlphaDecode' in b.safe(src,'third_party/blink/renderer/platform/graphics/image_decoder_wrapper.cc').read_bytes() and b'SandiumSDMDoubleGate' not in b.safe(src,PAINTER).read_bytes(),'wrong exact diagnostic source markers')
    REPORT.mkdir(parents=True,exist_ok=True);b.write(REPORT/'dependency-audit.json',audit)
    print('SDM alpha native scope: direct',len(direct),'discovered extra',len(extras),'full closure NOT claimed',flush=True)
    env={k:v for k,v in os.environ.items() if not any(x in k.upper() for x in ('TOKEN','PASSWORD','SECRET','API_KEY','CREDENTIAL','AUTH'))};env['DEPOT_TOOLS_UPDATE']='0';env['PATH']=str(rr.WORK/'depot_tools')+os.pathsep+env.get('PATH','')
    binary=src/'third_party/siso/cipd/siso';b.need(binary.is_file() and os.access(binary,os.X_OK),'missing pinned Siso')
    with tempfile.TemporaryDirectory(prefix='sdm2-alpha-trace-siso-') as logs,(REPORT/'native-compile.log').open('w') as log:
        cmd=[str(binary),'ninja','-C',str(out),'-offline','-config','googlechrome,remote-link','-j','4','-log_dir',os.path.relpath(logs,out)]+targets
        result=subprocess.run(cmd,cwd=src,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=1800)
    b.need(b.sha(orig_apk)==rr.APK_SHA,'original APK unexpectedly changed')
    b.need(result.returncode==0,'native alpha trace object compile failed; inspect native-compile.log')
    after={t:b.sha(b.safe(out,t)) for t in targets}
    b.need(all(after[t]!=before[t] for t in direct),'one or more direct alpha objects did not change from authenticated baseline')
    image=next(e['target'] for e in owners if e['source']==PAINTER)
    b.need(after[image]!=h['new_objects'][image],'alpha tracer image owner identical to #2070 product')
    # Assert every original reviewed source plus all stock alpha postimages.
    final={name:pair[1] for name,pair in FILES.items()};final.update({name:pair[1] for name,pair in ALPHA_FILES.items()})
    for name,digest,mode in b.js(proof/'actual-source-postimages.json'):
        p=b.safe(src,name);expected=final.get(name,digest)
        b.need((p.is_file() and b.sha(p)==expected and stat.S_IMODE(p.stat().st_mode)==mode) if expected is not None else not p.exists(),'unexpected source drift '+name)
    for name,post in final.items():
        p=b.safe(src,name);b.need(b.sha(p)==post and stat.S_IMODE(p.stat().st_mode)==modes[name],'exact final alpha source/mode drift '+name)
    receipt={'schema':'sandium-sdm2c-alpha-witness-trace-native-diagnostic-v1','checkout':head,'parent':PARENT,'pipeline':os.environ.get('CIRCLE_PIPELINE_NUMBER'),'targets':targets,'owners':owners,'direct_targets':direct,'compiled_extra_targets':extras,'dependency_audit_sha256':b.sha(REPORT/'dependency-audit.json'),'dependency_audit':audit,'all_reachable_header_dependents_proven':False,'abi_safe_link_verified':False,'original_apk_sha256':rr.APK_SHA,'original_apk_unchanged':True,'old_objects':before,'new_objects':after,'source_postimages':ALPHA_FILES,'prior_product_source_postimages':FILES,'patch_sha256':ALPHA_SHA,'hidden_safety_patch_sha256':SAFETY_SHA,'hidden_native_receipt_sha256':HIDDEN_PROOF_SHA,'base_patch_sha256':PATCH_SHA,'base_native_receipt_sha256':BASE_PROOF_SHA,'trace_only':True,'native_compile_verified':True,'apk_produced':False,'signing_attempted':False,'runtime_verified':False,'quality_gate_complete':False}
    b.write(REPORT/'native-compile-proof.json',receipt);print('SDM2C_ALPHA_WITNESS_TRACE_NATIVE_OWNERS_VERIFIED_NO_APK_NO_FULL_CLOSURE_CLAIM',flush=True)
if __name__=='__main__':
    head,r=gate()
    if sys.argv[1:]==['preflight']:
        for p in (rr.WORK,ROOT/b.SHARDS,ROOT/b.MANIFEST,ROOT/b.RECEIPT):b.need(not p.exists() and not p.is_symlink(),'fresh compile worker required')
    elif sys.argv[1:]==['compile']:run(head,r)
    else:raise ValueError('unknown compile-only mode')
