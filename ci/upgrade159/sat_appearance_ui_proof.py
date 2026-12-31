#!/usr/bin/env python3
"""UI compile-only candidate: exact M159 restore, Java/resources, no APK/link/sign."""
import os,sys,stat,subprocess,tempfile,json
from pathlib import Path
import full_workspace_backup as b
import reconstructed_readback as rr
ROOT=Path(__file__).resolve().parents[2]
PARENT='2715fa07b6ebeff2211f2cf52b8be751341d6b6e'
PARENT_TREE='dea15fd7068b82e9f456c1c9c18d339fbe550d12'
BRANCH='experiment/sandium-m159-sat-appearance-ui-proof-dec31'
JOB='m159-sat-appearance-ui-proof'
CONFIG='b8e668b65be500296922aa1b3915579cf572700a'
DELTA={'M\t.circleci/config.yml','A\tci/upgrade159/sat-appearance-toggle.patch','A\tci/upgrade159/sat_appearance_ui_proof.py','A\tci/upgrade159/sat-appearance-toggle-hashes.json'}
PATCH=ROOT/'ci/upgrade159/sat-appearance-toggle.patch'
PATCH_SHA='18f62efbc714a9988ada6b0f8555485bd33dd0838fcbf6b0ee556bea52478a2c'
HASHES=ROOT/'ci/upgrade159/sat-appearance-toggle-hashes.json'
HASHES_SHA='f0014f73e964f591b5da2f3d1975b9cea6746c1d4dce91c6565f6e95df6b1731'
REPORT=ROOT/'artifacts/sat-appearance-ui-proof'
JAVA_LABEL='//chrome/android:chrome_java'
RES_LABEL='//chrome/android:chrome_app_java_resources'
TARGETS=['chrome_java','chrome_app_java_resources']

def gate():
    b.need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB')==JOB,'wrong isolated UI compile lane')
    b.need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'signing credentials prohibited')
    os.environ.pop('BUILDBUDDY_API_KEY',None)
    head=b.git(ROOT,'rev-parse','HEAD')
    b.need(head==os.environ['CIRCLE_SHA1'] and b.git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,PARENT] and b.git(ROOT,'rev-parse',PARENT+'^{tree}')==PARENT_TREE,'wrong direct reviewed ancestry')
    b.need(b.git(ROOT,'rev-parse',PARENT+':.circleci/config.yml')=='8a4741badae730deb3120ebe8dcaf8cb5946e567' and b.git(ROOT,'rev-parse',head+':.circleci/config.yml')==CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',PARENT,head).splitlines())==DELTA,'wrong reviewed exact four-file delta')
    b.need(b.sha(PATCH)==PATCH_SHA and b.sha(HASHES)==HASHES_SHA and b.sha(Path(rr.__file__))=='57204e5d623f6bba449d23b1e5a2e6a8801d2ffbc973f028296cd2069c228bbf','wrong exact patch/hash roster/readback helper')
    b.need(b.sha(Path(b.__file__))==rr.HELPER_SHA and b.sha(Path(rr.reconstruction.__file__))=='cef619f11adebe681ca21f22f1600869fb20242b2362ae947829e9637ddfe970' and b.sha(rr.PINS)==rr.PINS_SHA and b.sha(rr.RECEIPT_PATH)==rr.RECEIPT_SHA,'wrong original verification tooling')
    r=b.js(rr.RECEIPT_PATH)
    b.need(r['producer_checkout']==rr.PRODUCER and r['reconstruction_checkout']==rr.RECOVERY and r['physical_key']==rr.KEY and r['output_proof']['apk_sha256']==rr.APK_SHA and r['workspace_absolute_path']==str(rr.WORK),'wrong exact authenticated M159 receipt')
    return head,r

def run(head,r):
    rr.restore(r);src,proof,_,base=rr.verified_folder(r);out=src/'out'/b.OUTPUT;apk=out/'apks/ChromePublic.apk'
    b.need(b.sha(apk)==rr.APK_SHA,'original APK mismatch')
    files=b.js(HASHES);b.need(len(files)==7,'wrong seven reviewed files')
    modes={}
    for name,v in files.items():
        p=b.safe(src,name)
        if v['pre'] is None:b.need(not p.exists() and not p.is_symlink(),'new icon already exists')
        else:
            b.need(p.is_file() and b.sha(p)==v['pre'],'reviewed source preimage differs '+name)
            modes[name]=stat.S_IMODE(p.stat().st_mode)
    subprocess.run(['git','apply','--check',str(PATCH)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply',str(PATCH)],cwd=src,check=True,timeout=30)
    for name,v in files.items():
        p=b.safe(src,name);b.need(p.is_file() and b.sha(p)==v['post'],'reviewed postimage differs '+name)
        if name in modes:b.need(stat.S_IMODE(p.stat().st_mode)==modes[name],'source mode drift '+name)
    REPORT.mkdir(parents=True,exist_ok=False)
    env={k:v for k,v in os.environ.items() if not any(x in k.upper() for x in ('TOKEN','PASSWORD','SECRET','API_KEY','CREDENTIAL','AUTH'))}
    env['DEPOT_TOOLS_UPDATE']='0';env['PATH']=str(rr.WORK/'depot_tools')+os.pathsep+env.get('PATH','')
    gn=rr.WORK/'depot_tools/gn';ninja=rr.WORK/'depot_tools/ninja'
    args=b.sha(out/'args.gn')
    with (REPORT/'gn-gen.log').open('w') as log:
        subprocess.run([str(gn),'gen',str(out)],cwd=src,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=420)
    b.need(b.sha(out/'args.gn')==args==base['args_sha256'],'GN args changed')
    desc={}
    for label in (JAVA_LABEL,RES_LABEL):
        raw=subprocess.check_output([str(gn),'desc',str(out),label,'--format=json'],cwd=src,env=env,timeout=120)
        table=json.loads(raw)
        b.need(isinstance(table,dict) and len(table)==1,'ambiguous target desc '+label)
        desc[label]=next(iter(table.values()))
    java=set(desc[JAVA_LABEL].get('sources',[]));resources=set(desc[RES_LABEL].get('sources',[]))
    for name in files:
        if name.endswith('.java'):b.need('//'+name in java,'reviewed Java owner missing '+name)
        elif name.endswith('.xml'):b.need('//'+name in resources,'reviewed Android resource owner missing '+name)
    b.write(REPORT/'reviewed-ui-targets.json',{k:{'type':v.get('type'),'outputs':v.get('outputs'),'reviewed_sources':[x for x in v.get('sources',[]) if x.lstrip('/') in files]} for k,v in desc.items()})
    binary=src/'third_party/siso/cipd/siso';b.need(binary.is_file() and os.access(binary,os.X_OK),'missing pinned Siso')
    # Only independent Java/resource library targets; no APK action.
    with tempfile.TemporaryDirectory(prefix='sat-appearance-ui-siso-') as logs,(REPORT/'ui-compile.log').open('w') as log:
        result=subprocess.run([str(binary),'ninja','-C',str(out),'-offline','-config','googlechrome,remote-link','-j','4','-log_dir',os.path.relpath(logs,out)]+TARGETS,cwd=src,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=1500)
    b.need(b.sha(apk)==rr.APK_SHA,'original APK changed')
    b.need(result.returncode==0,'Java/resource compile failed; inspect ui-compile.log')
    for name,digest,mode in b.js(proof/'actual-source-postimages.json'):
        p=b.safe(src,name);expected=files[name]['post'] if name in files else digest
        b.need((p.is_file() and b.sha(p)==expected and stat.S_IMODE(p.stat().st_mode)==mode) if expected is not None else not p.exists(),'unexpected source drift '+name)
    result={'schema':'sandium-sat-appearance-ui-proof-v1','checkout':head,'parent':PARENT,'pipeline':os.environ.get('M159_PIPELINE'),'patch_sha256':PATCH_SHA,'source_hashes':files,'hashes_sha256':HASHES_SHA,'targets':TARGETS,'reviewed_ui_targets_sha256':b.sha(REPORT/'reviewed-ui-targets.json'),'original_apk_sha256':rr.APK_SHA,'original_apk_unchanged':True,'java_resource_compile_verified':True,'apk_produced':False,'signing_attempted':False,'runtime_verified':False}
    b.write(REPORT/'ui-compile-proof.json',result)
    print('SANDIUM_SAT_APPEARANCE_UI_COMPILE_VERIFIED',flush=True)

if __name__=='__main__':
    h,r=gate()
    if sys.argv[1:]==['preflight']:
        for p in (rr.WORK,ROOT/b.SHARDS,ROOT/b.MANIFEST,ROOT/b.RECEIPT):b.need(not p.exists() and not p.is_symlink(),'fresh UI worker required')
    elif sys.argv[1:]==['compile']:run(h,r)
    else:raise ValueError('unknown UI proof mode')
