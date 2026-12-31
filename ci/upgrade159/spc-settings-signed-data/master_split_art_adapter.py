"""Held same-worker static audit + exact Profgen adapter. No signing."""
import hashlib,json,pathlib,shutil,subprocess,sys,tempfile,urllib.request
from pathlib import Path
ADAPTER_SHA='030c4e07bd6999904758fc21639438920b0186d69f9122889d037039fa5e8514'
JAVA_SHA='38945eed6dd3dc6094bb287aa881348a5c99ae187ffee720d9dcd9b6c74df956'
SOURCE_SHA='d89df18b6fe178dac284f4f87f4d780e530d814b6cfcda0792a6ec2deed4eac1'
SOURCE_URL='https://output.circle-artifacts.com/output/job/12e7f497-dd0f-41af-a8c0-d0aeea765d39/artifacts/0/raws-1538-ubo-experiment/RawS-Extensions-MV2-test.apk'
SOURCE_SIZE=338247970
OBSERVED='ci/experiments/raws-1538-ubo-apk/next_no_pause/1908-startup-only-profile.txt'
OBSERVED_SHA='9d773b8a155fa03cb95f813b5293c5a460d9a5294db0aaf65f495c5b0dd8caa0'
MAVEN='https://repo.maven.apache.org/maven2/'
JARS={
 'dexlib2-2.5.2.jar':('org/smali/dexlib2/2.5.2/dexlib2-2.5.2.jar','5a5c8982d8bd7d6e3bb1a0713049e3c78b719ec32b20f6b619885cec30a0dd61',1103473),
 'guava-27.1-android.jar':('com/google/guava/guava/27.1-android/guava-27.1-android.jar','686404f2d1d4d221911f96bd627ff60dac2226a5dfa6fb8ba517073eb97ec0ef',2603938),
 'jsr305-3.0.2.jar':('com/google/code/findbugs/jsr305/3.0.2/jsr305-3.0.2.jar','766ad2a0783f2687962c8ad74ceecc38a28b9f72a2d085ee438b7813e928d0c7',19936)}
def need(ok,msg):
 if not ok:raise ValueError(msg)
def sha(p):
 need(p.is_file() and not p.is_symlink(),'expected regular file')
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def fetch(url,p,expected,size):
 need(not p.exists(),'stale download path')
 h=hashlib.sha256();n=0
 with urllib.request.urlopen(url,timeout=90) as response,p.open('xb') as output:
  while raw:=response.read(1024*1024):
   n+=len(raw);need(n<=size,'historical download exceeds reviewed size')
   h.update(raw);output.write(raw)
 need(n==size and h.hexdigest()==expected,'historical APK/tool byte fingerprint mismatch')
 return p
def derive_current(*,src,root,here,report,data,current,b,env):
 data=Path(data);current=Path(current);report=Path(report);root=Path(root);here=Path(here)
 current.mkdir(parents=True,exist_ok=True)
 needed={'derived-profile.txt','derived-exact-dex.json','equivalence-report.json','audit.tsv','baseline.prof','profile-roundtrip.json','profgen-final.json','dex-receipt.json'}
 need(not any((current/n).exists() for n in needed),'stale interim ART output')
 proof=data/'admitted-master-unsigned-proof.json'
 receipt=data/'admitted-master-dex-receipt.json';r=json.loads(receipt.read_bytes())
 prior=json.loads(proof.read_bytes())
 actual=json.loads((report/'dex-export-receipt.json').read_bytes())
 native_proof=data/'admitted-master-native-lane-proof.json';dex_proof=data/'admitted-master-dex-lane-proof.json'
 need(prior['native_lane_proof_sha256']==sha(native_proof) and prior['dex_lane_proof_sha256']==sha(dex_proof),'missing exact genuine two-lane proofs')
 need(prior['schema']=='sandium-m159-spc-master-split-unsigned-v1' and prior['actual_two_successful_lanes_verified'] is True and prior['abi_safe_link_verified'] is True and prior['actual_reachable_output_count']==39720 and prior['dex_export_receipt_sha256']==sha(receipt),'wrong independently fresh admitted master proof')
 keys=('dex_sha256','dex_records','dex_archive_sha256','jar_inputs','r8_mapping_sha256','dex_dependency_graph_sha256','dex_graph_receipt_sha256','gn_action_graph_sha256','jdk_release_sha256','profgen_jars_sha256','args_sha256','chromium','depot')
 need(all(r[k]==actual[k] for k in keys) and sha(report/'dex-code.zip')==r['dex_archive_sha256'] and sha(report/'r8-mapping.txt')==r['r8_mapping_sha256'],'current signed-worker DEX/R8/toolchain not exact fresh master candidate')
 need(sha(data/'derive_master_split_art.py')==ADAPTER_SHA and sha(data/'ConservativeDexAudit.java')==JAVA_SHA and sha(root/OBSERVED)==OBSERVED_SHA,'interim audit code/profile pin drift')
 with tempfile.TemporaryDirectory(prefix='sandium-master-observed-art-') as directory:
  temp=Path(directory);lib=temp/'lib';lib.mkdir()
  for name in ('derive_master_split_art.py','ConservativeDexAudit.java'):shutil.copyfile(data/name,temp/name)
  source=fetch(SOURCE_URL,temp/'observed-1908.apk',SOURCE_SHA,SOURCE_SIZE)
  for name,(rel,h,n) in JARS.items():fetch(MAVEN+rel,lib/name,h,n)
  clean={k:v for k,v in env.items() if k not in ('BUILDBUDDY_API_KEY','SISO_CREDENTIAL_HELPER') and not any(x in k.upper() for x in ('KEYSTORE','PASSWORD','TOKEN','SECRET','CREDENTIAL','AUTH','SIGNING'))}
  subprocess.run([sys.executable,str(temp/'derive_master_split_art.py'),'--source',str(source),'--observed',str(root/OBSERVED),'--candidate',str(report/'dex-code.zip'),'--receipt',str(receipt),'--mapping',str(report/'r8-mapping.txt'),'--final-proof',str(proof),'--out',str(temp/'derived'),'--source-root',str(src),'--helper',str(here/'sandium_m159_art_profile.py'),'--output-dir',str(temp/'binary'),'--checkout',r['checkout'],'--native-proof',str(native_proof),'--dex-proof',str(dex_proof)],check=True,env=clean,timeout=600)
  out=json.loads((temp/'binary/profgen-final.json').read_bytes())
  need(out['checkout']==r['checkout'] and out['candidate_export_receipt_sha256']==sha(receipt) and out['candidate_final_proof_sha256']==sha(proof) and out['candidate_dex_sha256']==r['dex_archive_sha256'] and out['candidate_dex_inner_sha256']==r['dex_sha256'] and out['profgen_roundtrip_verified'] is True and out['roundtrip_coverage']==1.0 and out['flags_lost']==0,'interim genuine profile report mismatch')
  for n in needed-{'dex-receipt.json'}:
   source_file=(temp/'derived'/n) if (temp/'derived'/n).exists() else temp/'binary'/n
   shutil.copyfile(source_file,current/n)
  shutil.copyfile(receipt,current/'dex-receipt.json')
 return out
