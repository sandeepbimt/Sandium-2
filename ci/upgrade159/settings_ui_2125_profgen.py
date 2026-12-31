#!/usr/bin/env python3
"""Exact #2125 unsigned DEX-only artifact; independently verified Profgen binary, no signing or compile."""
import os,sys,subprocess,urllib.request,hashlib,json
from pathlib import Path
import full_workspace_backup as b
import reconstructed_readback as rr
ROOT=Path(__file__).resolve().parents[2]
PARENT='ead7564c5b471694e2c37ea16b5350f21784f160'
PARENT_TREE='f108c2df7f7d0b9a64f45f59adcd64fda986dbff'
BRANCH='experiment/sandium-m159-settings-ui-final-dex-dec31'
JOB='m159-settings-ui-profgen'
CONFIG='0de2d5cc255943e923681efcb424366246dfd46c'
PINS={'ci/upgrade159/settings-ui-2125-art/ui-dex-final-proof.json': '8b84a02e375f8742e15853529cb5696bae3d9658fe126dad2cacb4687b7fb2a1', 'ci/upgrade159/settings-ui-2125-art/verify_candidate_profgen.py': 'e2357265a80888a3dd81c58563733ed5922b7d9964aedeba05a4d66e7f8eacff', 'ci/upgrade159/settings-ui-2125-art/ui-dex-export-receipt.json': '8aaa8e7c359723b2384076c30d870d0d9a2cf9ffd3fc01605afd4d9dfca25427', 'ci/upgrade159/settings-ui-2125-art/derived-profile.txt': '70a77aba773a3125ed25a7f121c9ed5bfd3d6930e3bb3235f24920715d6fe56d', 'ci/upgrade159/settings-ui-2125-art/derived-exact-dex.json': '11c1dde98f755e8fca3237a5c0dc6d77760e3d73392afe0650a4c10460851f7b', 'ci/upgrade159/settings-ui-2125-art/equivalence-report.json': '002f0f4c9461ae1d70093ac11c7915ae05d98d0056add5c1d42d86ba8e2d936f'}
DELTA={'M\t.circleci/config.yml','A\tci/upgrade159/settings_ui_2125_profgen.py'}|{'A\t'+n for n in PINS}
DEX_URL='https://output.circle-artifacts.com/output/job/7591bb8d-e198-4c61-b0f4-bf4481943324/artifacts/0/sandium-settings-ui-final-dex/dex-code.zip'
DEX_SHA='3474823072d34805e479f9bbe552873fb0d4d1c42ee4d0a3167a9860a67e8b16'
REPORT=ROOT/'artifacts/settings-ui-2125-profgen'
INPUT=ROOT/'ci/upgrade159/settings-ui-2125-art'
def gate():
    b.need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB')==JOB,'wrong isolated candidate profile lane')
    b.need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'signing credentials prohibited')
    os.environ.pop('BUILDBUDDY_API_KEY',None)
    head=b.git(ROOT,'rev-parse','HEAD')
    b.need(head==os.environ['CIRCLE_SHA1'] and b.git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,PARENT] and b.git(ROOT,'rev-parse',PARENT+'^{tree}')==PARENT_TREE and b.git(ROOT,'rev-parse',PARENT+':.circleci/config.yml')=='66965bb609167380fc5932610032161464194621' and b.git(ROOT,'rev-parse',head+':.circleci/config.yml')==CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',PARENT,head).splitlines())==DELTA,'wrong exact profile-only child')
    b.need(b.git(ROOT,'rev-list','--parents','-n','1',PARENT).split()==[PARENT,'483c3d730766ab951b104b2ef3c71522a28dc9fd'],'wrong #2125 ancestry')
    subprocess.run(['git','merge-base','--is-ancestor','2bf54247705a371d6d534ae2da2c6e972feeef2b',PARENT],cwd=ROOT,check=True,timeout=30)
    b.need(all(b.sha(ROOT/n)==v for n,v in PINS.items()),'wrong candidate evidence/tool bytes')
    b.need(b.sha(Path(rr.__file__))=='57204e5d623f6bba449d23b1e5a2e6a8801d2ffbc973f028296cd2069c228bbf' and b.sha(Path(b.__file__))==rr.HELPER_SHA and b.sha(Path(rr.reconstruction.__file__))=='cef619f11adebe681ca21f22f1600869fb20242b2362ae947829e9637ddfe970' and b.sha(rr.PINS)==rr.PINS_SHA and b.sha(rr.RECEIPT_PATH)==rr.RECEIPT_SHA,'wrong original authenticated restore tooling')
    b.need(b.sha(ROOT/'ci/upgrade159/settings_ui_final_dex.py')=='664e21e284b51b8ac752df5c849d55f2c85816487857b78e931dd5a8e1d07bcc','wrong #2125 exact final driver')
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
        data=response.read(13420161)
        b.need(len(data)==13420160,'wrong exact DEX artifact size')
        f.write(data)
    b.need(b.sha(d)==DEX_SHA,'wrong actual candidate DEX archive')
    env={k:v for k,v in os.environ.items() if not any(x in k.upper() for x in ('TOKEN','PASSWORD','SECRET','API_KEY','CREDENTIAL','AUTH','KEYSTORE','SIGNING'))}
    subprocess.run([sys.executable,str(INPUT/'verify_candidate_profgen.py'),'--source-root',str(src),'--helper',str(ROOT/'ci/upgrade159/sandium_m159_art_profile.py'),'--dex-archive',str(d),'--receipt',str(INPUT/'ui-dex-export-receipt.json'),'--final-proof',str(INPUT/'ui-dex-final-proof.json'),'--derived-dir',str(INPUT),'--output-dir',str(REPORT/'binary-proof')],check=True,env=env,timeout=360)
    b.need(b.sha(apk)==rr.APK_SHA,'original APK changed')
    rr.verified_folder(r)
    binary=REPORT/'binary-proof'
    b.write(REPORT/'candidate-profgen-final-proof.json',{'schema':'sandium-settings-ui-2125-profgen-v1','checkout':head,'parent':PARENT,'pipeline':os.environ.get('M159_PIPELINE'),'candidate_dex_sha256':DEX_SHA,'candidate_final_proof_sha256':b.sha(INPUT/'ui-dex-final-proof.json'),'candidate_export_receipt_sha256':b.sha(INPUT/'ui-dex-export-receipt.json'),'equivalence_report_sha256':b.sha(INPUT/'equivalence-report.json'),'profile_sha256':b.sha(binary/'baseline.prof'),'roundtrip_report_sha256':b.sha(binary/'profile-roundtrip.json'),'profgen_roundtrip_verified':True,'original_apk_unchanged':True,'compile_attempted':False,'apk_produced':False,'signing_attempted':False,'runtime_verified':False})
    print('SANDIUM_SETTINGS_2125_CANDIDATE_ART_PROFILE_VERIFIED',flush=True)
if __name__=='__main__':
    h,r=gate()
    if sys.argv[1:]==['preflight']:
        for p in (rr.WORK,ROOT/b.SHARDS,ROOT/b.MANIFEST,ROOT/b.RECEIPT):b.need(not p.exists() and not p.is_symlink(),'fresh worker required')
    elif sys.argv[1:]==['verify']:run(h,r)
    else:raise ValueError('unknown mode')
