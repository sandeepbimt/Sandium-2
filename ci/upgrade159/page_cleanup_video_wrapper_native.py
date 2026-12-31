#!/usr/bin/env python3
"""Isolated native proof; no signing, link, APK or cache writes."""
import os,sys,stat,subprocess,tempfile,runpy
from pathlib import Path
import full_workspace_backup as b
import reconstructed_readback as rr
ROOT=Path(__file__).resolve().parents[2]
PARENT='6825b20e25c12cba944dd86e0d2272ec155a5cff'
PARENT_TREE='3dc89787f811db9470f7403d32fe508dea5996ee'
BRANCH='experiment/sandium-m159-page-cleanup-video-wrapper-native-dec31'
JOB='m159-page-cleanup-video-wrapper-native'
CONFIG='a0445abfa4831c6bb36e5dd474bf1c23793898b8'
DELTA={'M\t.circleci/config.yml','A\tci/upgrade159/page_cleanup_video_wrapper_native.py','A\tci/upgrade159/page-cleanup-video-wrapper-native.patch'}
PATCH=ROOT/'ci/upgrade159/page-cleanup-video-wrapper-native.patch'
PATCH_SHA='19006efd7ba38a1cdcff80f706f35d3bd4dbcb3f6edff868f9a260ec1a37d858'
SOURCE='chrome/renderer/chrome_render_frame_observer.cc'
PRE='6268a3def78c278fdda06d4831efd14246d668ebf6d1ebfdcbc88d1753042916'
POST='dfca0832075951c3b79dff0810acf045b29f2b815c577534c6f5651006eee98a'
TARGET='obj/chrome/renderer/renderer/chrome_render_frame_observer.o'
OBJECT_PRE='22ab475304cecce9943b72c086cf382f482519fc283dece605a8782f8e77d7a7'
GRAPH='d60ca1f3f72dd187b1a45c4d9163c63fedb6f8648ee4cec3c25e3ba126bc3dd0'
EDGE='6f17b182249f7c2844914578827236be06df377fdb2fa5b44f67ab14803364cc'
OWNER_HELPER=ROOT/'ci/upgrade159/resolve_native_owners.py'
OWNER_HELPER_SHA='567828ce7ec713c0c3bb37574e67e33657a54840266835094284511dde751d06'
REPORT=ROOT/'artifacts/page-cleanup-video-wrapper-native'

def gate():
    b.need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB')==JOB,'wrong isolated compile lane')
    b.need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'signing credentials prohibited')
    os.environ.pop('BUILDBUDDY_API_KEY',None)
    head=b.git(ROOT,'rev-parse','HEAD')
    b.need(head==os.environ['CIRCLE_SHA1'] and b.git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,PARENT] and b.git(ROOT,'rev-parse',PARENT+'^{tree}')==PARENT_TREE,'wrong reviewed ancestry')
    b.need(b.git(ROOT,'rev-parse',PARENT+':.circleci/config.yml')=='f70f38c0535697775970bae7f417a27c7de6f75c' and b.git(ROOT,'rev-parse',head+':.circleci/config.yml')==CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',PARENT,head).splitlines())==DELTA,'wrong exact combined direct-child delta')
    b.need(b.sha(PATCH)==PATCH_SHA and b.sha(Path(rr.__file__))=='57204e5d623f6bba449d23b1e5a2e6a8801d2ffbc973f028296cd2069c228bbf','wrong exact patch/readback helper')
    b.need(b.sha(Path(b.__file__))==rr.HELPER_SHA and b.sha(Path(rr.reconstruction.__file__))=='cef619f11adebe681ca21f22f1600869fb20242b2362ae947829e9637ddfe970' and b.sha(rr.PINS)==rr.PINS_SHA and b.sha(rr.RECEIPT_PATH)==rr.RECEIPT_SHA and b.sha(OWNER_HELPER)==OWNER_HELPER_SHA,'wrong original verification tooling')
    r=b.js(rr.RECEIPT_PATH)
    b.need(r['producer_checkout']==rr.PRODUCER and r['reconstruction_checkout']==rr.RECOVERY and r['physical_key']==rr.KEY and r['output_proof']['apk_sha256']==rr.APK_SHA and r['workspace_absolute_path']==str(rr.WORK),'wrong exact M159 receipt')
    return head,r

def run(head,r):
    rr.restore(r)
    src,proof,_,outputs=rr.verified_folder(r)
    out=src/'out'/b.OUTPUT
    apk=out/'apks/ChromePublic.apk';obj=b.safe(out,TARGET);source=b.safe(src,SOURCE)
    b.need(b.sha(apk)==rr.APK_SHA and b.sha(obj)==OBJECT_PRE and b.sha(source)==PRE,'exact restored preimages differ')
    receipt=b.js(proof/'apk-receipt.json')
    old=receipt['compiled_native_owners'][SOURCE]
    b.need(len(old)==1 and old[0]['target']==TARGET and old[0]['object_sha256']==OBJECT_PRE and old[0]['source_sha256']==PRE and old[0]['graph_sha256']==GRAPH and old[0]['edge_sha256']==EDGE,'original compiled owner mismatch')
    mode=stat.S_IMODE(source.stat().st_mode)
    rows=[row for row in b.js(proof/'actual-source-postimages.json') if row[0]==SOURCE]
    b.need(len(rows)==1 and rows[0][1]==PRE and rows[0][2]==mode,'source mode/preimage differs from authenticated restore inventory')
    subprocess.run(['git','apply','--check',str(PATCH)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply',str(PATCH)],cwd=src,check=True,timeout=30)
    b.need(b.sha(source)==POST,'postimage mismatch')
    if stat.S_IMODE(source.stat().st_mode)!=mode: source.chmod(mode)
    b.need(stat.S_IMODE(source.stat().st_mode)==mode,'postimage mode mismatch')
    owner=runpy.run_path(str(OWNER_HELPER));edges=owner['graph_edges'](src,out,[SOURCE])
    with tempfile.TemporaryFile() as inputs:
        subprocess.run([str(rr.WORK/'depot_tools/ninja'),'-C',str(out),'-t','inputs','chrome_public_apk'],cwd=src,stdout=inputs,check=True,timeout=180)
        b.need(inputs.tell()<=512*1024**2,'APK input graph exceeded bound');inputs.seek(0)
        owners=owner['reachable_owners'](inputs,edges,[SOURCE])
    b.need(len(owners)==1 and owners[0]['target']==TARGET and owners[0]['source']==SOURCE,'wrong reachable owner')
    REPORT.mkdir(parents=True,exist_ok=True)
    env={k:v for k,v in os.environ.items() if not any(x in k.upper() for x in ('TOKEN','PASSWORD','SECRET','API_KEY','CREDENTIAL','AUTH'))}
    env['DEPOT_TOOLS_UPDATE']='0';env['PATH']=str(rr.WORK/'depot_tools')+os.pathsep+env.get('PATH','')
    binary=src/'third_party/siso/cipd/siso'
    b.need(binary.is_file() and os.access(binary,os.X_OK),'missing pinned Siso')
    with tempfile.TemporaryDirectory(prefix='smart-box-native-siso-') as logs,(REPORT/'native-compile.log').open('w') as log:
        result=subprocess.run([str(binary),'ninja','-C',str(out),'-offline','-config','googlechrome,remote-link','-j','4','-log_dir',os.path.relpath(logs,out),TARGET],cwd=src,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=1200)
    b.need(b.sha(apk)==rr.APK_SHA,'original APK changed')
    b.need(result.returncode==0,'native owner compile failed; inspect native-compile.log')
    b.need(obj.is_file() and b.sha(obj)!=OBJECT_PRE and obj.stat().st_size>0,'native owner did not rebuild')
    for name,digest,oldmode in b.js(proof/'actual-source-postimages.json'):
        p=b.safe(src,name); expected=POST if name==SOURCE else digest
        b.need((p.is_file() and b.sha(p)==expected and stat.S_IMODE(p.stat().st_mode)==oldmode) if expected is not None else not p.exists(),'unexpected source drift '+name)
    report={'schema':'sandium-page-cleanup-video-wrapper-native-v1','checkout':head,'parent':PARENT,'pipeline':os.environ.get('M159_PIPELINE'),'source':SOURCE,'source_pre_sha256':PRE,'source_post_sha256':POST,'patch_sha256':PATCH_SHA,'owner':owners[0],'target':TARGET,'old_object_sha256':OBJECT_PRE,'new_object_sha256':b.sha(obj),'new_object_bytes':obj.stat().st_size,'original_apk_sha256':rr.APK_SHA,'original_apk_unchanged':True,'native_compile_verified':True,'apk_produced':False,'signing_attempted':False,'runtime_verified':False,'quality_gate_complete':False,'note':'Isolated changed object against restored M159 baseline; signed successor must replay exact retained #2110 SAT sources and prove link.'}
    b.write(REPORT/'native-compile-proof.json',report)
    print('SANDIUM_PAGE_CLEANUP_VIDEO_WRAPPER_NATIVE_VERIFIED',flush=True)

if __name__=='__main__':
    h,r=gate()
    if sys.argv[1:]==['preflight']:
        for p in (rr.WORK,ROOT/b.SHARDS,ROOT/b.MANIFEST,ROOT/b.RECEIPT):b.need(not p.exists() and not p.is_symlink(),'fresh compile worker required')
    elif sys.argv[1:]==['compile']:run(h,r)
    else:raise ValueError('unknown compile-only mode')
