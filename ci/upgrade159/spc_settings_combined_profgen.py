#!/usr/bin/env python3
"""Exact #2125 unsigned DEX-only artifact; independently verified Profgen binary, no signing or compile."""
import os,sys,subprocess,urllib.request,hashlib,json
from pathlib import Path
import full_workspace_backup as b
import reconstructed_readback as rr
ROOT=Path(__file__).resolve().parents[2]
PARENT='96b40d232b0b4993a86cb69d57d72fa490b66b6b'
PARENT_TREE='a288421af69a2680d7724e1a925f46689a35d9b9'
BRANCH='experiment/sandium-m159-spc-settings-combined-unsigned-dec31'
JOB='m159-spc-settings-combined-profgen'
CONFIG='784eb4836e907f3043ab62f2af7d79039de2b97e'
PINS={'ci/upgrade159/spc-settings-combined-art/abi-closure.json': 'bad2bb2c2a02e51f90d5f8cf50411bcfc368630f4067408dfdb4ed412a2fceec', 'ci/upgrade159/spc-settings-combined-art/derived-exact-dex.json': '6080f74e6366198bc360803e456454b20aac27f0008485cc16c40a3eef84e0ec', 'ci/upgrade159/spc-settings-combined-art/derived-profile.txt': '70a77aba773a3125ed25a7f121c9ed5bfd3d6930e3bb3235f24920715d6fe56d', 'ci/upgrade159/spc-settings-combined-art/dex-export-receipt.json': '50b46deaf6623f6bee7a7c2ab4807d435d8b5e8f867376b446cdb94ba2abe2df', 'ci/upgrade159/spc-settings-combined-art/equivalence-report.json': 'a312c9085e4554f3b79cc87e04b51afa718f063635e95bbffe9cff4bd4c85430', 'ci/upgrade159/spc-settings-combined-art/independent-combined-artifacts.json': '5790dae4fc8f2e64e15f40f0a257945aff15d29cb5c985d15831addebfbc8486', 'ci/upgrade159/spc-settings-combined-art/java-resource-proof.json': '2b541edde3147ed33bcfca714d16594da57c5e2c5eb1f315821d8d8f1bd2d89a', 'ci/upgrade159/spc-settings-combined-art/spc-settings-unsigned-proof.json': 'b1ee51ed2199e8ed7f0f89b7a08a1b18a5767b07022412258e29b57ae256598b', 'ci/upgrade159/spc-settings-combined-art/verify_candidate_profgen.py': 'b3c3756cd1639f9bfce53347740ee182ad2c1c7adf5972628c58d727e43689cd'}
DELTA={'M\t.circleci/config.yml','A\tci/upgrade159/spc_settings_combined_profgen.py'}|{'A\t'+n for n in PINS}
DEX_URL='https://output.circle-artifacts.com/output/job/ef61ca7a-5082-494b-9afb-e12b730dce99/artifacts/0/sandium-spc-lens-unsigned/dex-code.zip'
DEX_SHA='6ca14bffdacd94b83f8e3025ae84214fa391a6a060fc4cda96bab52b2376fb45'
REPORT=ROOT/'artifacts/spc-settings-combined-profgen'
INPUT=ROOT/'ci/upgrade159/spc-settings-combined-art'
def gate():
    b.need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB')==JOB,'wrong isolated candidate profile lane')
    b.need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'signing credentials prohibited')
    os.environ.pop('BUILDBUDDY_API_KEY',None)
    head=b.git(ROOT,'rev-parse','HEAD')
    b.need(head==os.environ['CIRCLE_SHA1'] and b.git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,PARENT] and b.git(ROOT,'rev-parse',PARENT+'^{tree}')==PARENT_TREE and b.git(ROOT,'rev-parse',PARENT+':.circleci/config.yml')=='7ece339ad63cc06d18d42e7befbc2824b4a8d0a4' and b.git(ROOT,'rev-parse',head+':.circleci/config.yml')==CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',PARENT,head).splitlines())==DELTA,'wrong exact profile-only child')
    b.need(b.git(ROOT,'rev-list','--parents','-n','1',PARENT).split()==[PARENT,'9d47ac60a628f4a192510dd29b3f08a4441e178e'],'wrong #2130 ancestry')
    b.need(b.sha(ROOT/'ci/upgrade159/spc-settings-combined-hashes.json')=='3ea6843f0970ae234da91fec6e3cd78daa93b3bd38c61bb741498ad0c51c49f1','wrong actual combined roster')
    b.need(all(b.sha(ROOT/n)==v for n,v in PINS.items()),'wrong candidate evidence/tool bytes')
    b.need(b.sha(Path(rr.__file__))=='57204e5d623f6bba449d23b1e5a2e6a8801d2ffbc973f028296cd2069c228bbf' and b.sha(Path(b.__file__))==rr.HELPER_SHA and b.sha(Path(rr.reconstruction.__file__))=='cef619f11adebe681ca21f22f1600869fb20242b2362ae947829e9637ddfe970' and b.sha(rr.PINS)==rr.PINS_SHA and b.sha(rr.RECEIPT_PATH)==rr.RECEIPT_SHA,'wrong original authenticated restore tooling')
    b.need(b.sha(ROOT/'ci/upgrade159/spc_settings_combined_unsigned.py')=='056a3739767fa62d119af040655db75207b43fda59f0cb8901b9819bc3afc3f7','wrong #2130 exact unsigned driver')
    b.need(b.sha(ROOT/'ci/upgrade159/sandium_m159_art_profile.py')=='a7816817e7099c516dfe6830f8fb16112c08664d3fa7970151c40cae4d46592f','wrong unchanged Profgen helper')
    r=b.js(rr.RECEIPT_PATH)
    b.need(r['producer_checkout']==rr.PRODUCER and r['reconstruction_checkout']==rr.RECOVERY and r['physical_key']==rr.KEY and r['output_proof']['apk_sha256']==rr.APK_SHA and r['workspace_absolute_path']==str(rr.WORK),'wrong immutable M159 receipt')
    return head,r
def run(head,r):
    rr.restore(r);src,proof,_,base=rr.verified_folder(r)
    apk=src/'out'/b.OUTPUT/'apks/ChromePublic.apk'
    b.need(b.sha(apk)==rr.APK_SHA,'wrong original APK')
    REPORT.mkdir(parents=True,exist_ok=False)
    d=REPORT/'dex-code.zip'
    with urllib.request.urlopen(DEX_URL,timeout=180) as response, d.open('xb') as f:
        data=response.read(13421129)
        b.need(len(data)==13421128,'wrong exact DEX artifact size')
        f.write(data)
    b.need(b.sha(d)==DEX_SHA,'wrong actual candidate DEX archive')
    env={k:v for k,v in os.environ.items() if not any(x in k.upper() for x in ('TOKEN','PASSWORD','SECRET','API_KEY','CREDENTIAL','AUTH','KEYSTORE','SIGNING'))}
    subprocess.run([sys.executable,str(INPUT/'verify_candidate_profgen.py'),'--source-root',str(src),'--helper',str(ROOT/'ci/upgrade159/sandium_m159_art_profile.py'),'--dex-archive',str(d),'--receipt',str(INPUT/'dex-export-receipt.json'),'--final-proof',str(INPUT/'spc-settings-unsigned-proof.json'),'--derived-dir',str(INPUT),'--output-dir',str(REPORT/'binary-proof')],check=True,env=env,timeout=360)
    b.need(b.sha(apk)==rr.APK_SHA,'original APK changed')
    rr.verified_folder(r)
    binary=REPORT/'binary-proof'
    b.write(REPORT/'candidate-profgen-final-proof.json',{'schema':'sandium-spc-settings-combined-profgen-v1','checkout':head,'parent':PARENT,'pipeline':os.environ.get('M159_PIPELINE'),'candidate_dex_sha256':DEX_SHA,'candidate_final_proof_sha256':b.sha(INPUT/'spc-settings-unsigned-proof.json'),'candidate_export_receipt_sha256':b.sha(INPUT/'dex-export-receipt.json'),'equivalence_report_sha256':b.sha(INPUT/'equivalence-report.json'),'profile_sha256':b.sha(binary/'baseline.prof'),'roundtrip_report_sha256':b.sha(binary/'profile-roundtrip.json'),'profgen_roundtrip_verified':True,'original_apk_unchanged':True,'compile_attempted':False,'apk_produced':False,'signing_attempted':False,'runtime_verified':False})
    print('SANDIUM_SPC_SETTINGS_COMBINED_ART_PROFILE_VERIFIED',flush=True)
if __name__=='__main__':
    h,r=gate()
    if sys.argv[1:]==['preflight']:
        for p in (rr.WORK,ROOT/b.SHARDS,ROOT/b.MANIFEST,ROOT/b.RECEIPT):b.need(not p.exists() and not p.is_symlink(),'fresh worker required')
    elif sys.argv[1:]==['verify']:run(h,r)
    else:raise ValueError('unknown mode')
