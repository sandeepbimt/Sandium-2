#!/usr/bin/env python3
"""Held direct static audit driver. Actual receipt authentication is external.
Produces candidate evidence, NOT signing approval or verified runtime ART.
"""
import argparse,collections,hashlib,json,pathlib,re,subprocess,zipfile
HERE=pathlib.Path(__file__).resolve().parent
PINS={"dexlib2-2.5.2.jar":"5a5c8982d8bd7d6e3bb1a0713049e3c78b719ec32b20f6b619885cec30a0dd61",
      "guava-27.1-android.jar":"686404f2d1d4d221911f96bd627ff60dac2226a5dfa6fb8ba517073eb97ec0ef",
      "jsr305-3.0.2.jar":"766ad2a0783f2687962c8ad74ceecc38a28b9f72a2d085ee438b7813e928d0c7"}
JAVA_SHA="38945eed6dd3dc6094bb287aa881348a5c99ae187ffee720d9dcd9b6c74df956"
SOURCE_SHA="d89df18b6fe178dac284f4f87f4d780e530d814b6cfcda0792a6ec2deed4eac1"
SOURCE_DEX={"classes.dex":"35b28f04f498790adfa60102a0710ab5eddd3240bd6becc2ddb0b483d9d6c108","classes2.dex":"116683ba83baecef3dd8a1c853d49e6735aa4088330986ec4a18d80e35be6281"}
PROFILE_SHA="9d773b8a155fa03cb95f813b5293c5a460d9a5294db0aaf65f495c5b0dd8caa0"
BASELINE_DEX={"classes.dex":"3e294d0b3bf5fc517e2cadc54c79d8beb8cbe189a355d7e38be72804e722cbd3","classes2.dex":"fa916646b986529a163a0d0f7b9ccfcbb449bdc3ac7b968a489f8f059718631f"}
BASELINE_DERIVED="70a77aba773a3125ed25a7f121c9ed5bfd3d6930e3bb3235f24920715d6fe56d"
def need(x,m):
    if not x:raise ValueError(m)
def sha(p):
    need(p.is_file() and not p.is_symlink(),'expected regular input')
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def digest(x):return hashlib.sha256(x).hexdigest()
def dex(p):
    with zipfile.ZipFile(p) as z:
        names=z.namelist();need(len(names)==len(set(names)),'duplicate ZIP entry')
        rows={n:digest(z.read(n)) for n in names if re.fullmatch(r'classes(?:[2-9]|[1-9][0-9]+)?\.dex',n)}
        need(rows and set(rows)=={'classes'+(str(i+1) if i else '')+'.dex' for i in range(len(rows))},'wrong DEX roster');return rows
def write(p,rows):
    with p.open('x') as f:json.dump(rows,f,indent=2,sort_keys=True);f.write('\n')
def rules(p):
    values={}
    for s in p.read_text().splitlines():
        if not s.strip() or s.startswith('#'):continue
        flags,key=s[:s.index('L')],s[s.index('L'):]
        need(re.fullmatch('[HSP]*',flags) and len(set(flags))==len(flags) and key not in values,'invalid duplicate/profile flag')
        values[key]=flags
    return values
def main():
    p=argparse.ArgumentParser();p.add_argument('--source',required=True,type=pathlib.Path);p.add_argument('--observed',required=True,type=pathlib.Path);p.add_argument('--candidate',required=True,type=pathlib.Path);p.add_argument('--out',required=True,type=pathlib.Path);p.add_argument('--receipt',type=pathlib.Path);p.add_argument('--mapping',type=pathlib.Path);p.add_argument('--final-proof',type=pathlib.Path);p.add_argument('--baseline-rehearsal',action='store_true');p.add_argument('--source-root',required=True,type=pathlib.Path);p.add_argument('--helper',required=True,type=pathlib.Path);p.add_argument('--output-dir',required=True,type=pathlib.Path);p.add_argument('--checkout',required=True);p.add_argument('--native-proof',required=True,type=pathlib.Path);p.add_argument('--dex-proof',required=True,type=pathlib.Path);a=p.parse_args()
    need(sha(a.source)==SOURCE_SHA and dex(a.source)==SOURCE_DEX and sha(a.observed)==PROFILE_SHA,'wrong observed APK/profile lineage')
    target=dex(a.candidate);target_sha=sha(a.candidate)
    if a.baseline_rehearsal:
        need(False,'combined actual candidate only')
        need(a.receipt is None and a.mapping is None and a.final_proof is None and target==BASELINE_DEX,'wrong baseline rehearsal inputs')
    else:
        need(a.receipt and a.mapping and a.final_proof,'actual unsigned candidate receipt + final successful DEX proof + R8 mapping required')
        r=json.loads(a.receipt.read_bytes());f=json.loads(a.final_proof.read_bytes())
        need(r['schema']=='sandium-m159-spc-unsigned-dex-v1' and r['target_kind']=='unsigned_dex_only' and r['checkout']==f['checkout']==a.checkout and re.fullmatch('[0-9a-f]{40}',a.checkout) and f['schema']=='sandium-m159-spc-master-split-unsigned-v1' and f['actual_two_successful_lanes_verified'] is True and f['native_full_link_verified'] is True and f['abi_safe_link_verified'] is True and f['actual_reachable_output_count']==39720 and f['original_apk_unchanged'] is True and r['apk_produced'] is f['apk_produced'] is False and r['signing_attempted'] is f['signing_attempted'] is False and f['dex_export_receipt_sha256']==sha(a.receipt) and f['source_inventory_sha256']==r['actual_source_postimages_sha256'] and r['dex_sha256']==f['dex_sha256']==target and r['dex_archive_sha256']==target_sha and r['r8_mapping_sha256']==sha(a.mapping),'wrong genuine fresh master unsigned DEX/ABI proof')
        native=json.loads(a.native_proof.read_bytes());dexlane=json.loads(a.dex_proof.read_bytes())
        need(f['native_lane_proof_sha256']==sha(a.native_proof) and f['dex_lane_proof_sha256']==sha(a.dex_proof) and native['schema']=='sandium-m159-spc-master-fresh-native-only-v1' and dexlane['schema']=='sandium-m159-spc-master-fresh-dex-only-v1' and native['checkout']==dexlane['checkout']==f['checkout'] and native['pipeline']==dexlane['pipeline']==f['pipeline'] and native['native_full_link_verified'] is native['abi_safe_link_verified'] is True and native['actual_reachable_output_count']==39720 and native['dex_export_attempted'] is False and dexlane['native_link_attempted'] is False and dexlane['dex_export_verified'] is True and dexlane['dex_export_receipt_sha256']==sha(a.receipt) and dexlane['dex_sha256']==r['dex_sha256'],'wrong genuine two-lane fresh native/DEX proofs')
        for k in ('source_inventory_sha256','direct_action_graph_sha256','dex_graph_sha256','native_reachable_sha256','shared_jni_outputs_sha256','generated_output_inventory_sha256','args_sha256','restore_apk_sha256'):
            need(native[k]==dexlane[k]==f[k],'cross-lane exact master proof mismatch '+k)
        need(native['own_lane_fresh_canonical'] is dexlane['own_lane_fresh_canonical'] is True and all(native[k] is dexlane[k] is False for k in ('apk_produced','signing_attempted','runtime_verified')) and native['original_apk_unchanged'] is dexlane['original_apk_unchanged'] is True,'actual source lanes not genuine unsigned fresh')
        need(r['chromium']=='d5259508ce2741a8a95a777bc5322901f84ffbf2' and r['depot']=='f16280dcfa3b87960a46ddd57f019f0f6a66c683' and r['args_sha256']=='a507108637e45b5ca1043ba7b006b6f332e5c13ecc60065067c8ed351765d640' and r['original_apk_sha256']=='31134010109afec7297d3c93d3d8ef4efe4bd7ee62d0bd13b9c304c717d856a6','wrong interim M159 product/toolchain input')
        need(sha(a.helper)=='a7816817e7099c516dfe6830f8fb16112c08664d3fa7970151c40cae4d46592f','wrong pinned Profgen helper')
        jdk=a.source_root/'third_party/jdk/current'
        need(sha(jdk/'release')==r['jdk_release_sha256'],'candidate JDK drift')

    java=HERE/'ConservativeDexAudit.java';need(sha(java)==JAVA_SHA,'reviewed audit source mismatch')
    deps=[HERE/'lib'/n for n in PINS];need({q.name:sha(q) for q in deps}==PINS,'reviewed audit tool drift')
    cp=':'.join(map(str,deps))
    cmd=[str(jdk/'bin/java'),'-Xmx3g','--class-path',cp,str(java)]
    selftest=subprocess.check_output(cmd+['--self-test'],text=True,timeout=90)
    need(selftest.strip()=='20 fault/positive semantic assertions PASS','fault suite did not pass')
    subprocess.run(cmd+[str(a.source),str(a.candidate),str(a.observed),str(a.out)],check=True,timeout=300)
    observed=rules(a.observed);derived=rules(a.out/'derived-profile.txt')
    need(len(observed)==11875 and derived and all(observed[k]==v for k,v in derived.items()),'derived not exact observed subset')
    statuses={};counts=collections.Counter()
    for row in (a.out/'audit.tsv').read_text().splitlines():
        flags,key,status=row.split('\t')
        need(key not in statuses and observed[key]==flags,'audit stale or wrong flags');statuses[key]=status;counts[status]+=1
    need(set(statuses)==set(observed) and set(k for k,v in statuses.items() if v=='matched')==set(derived),'incorrect rule coverage')
    if a.baseline_rehearsal:need(sha(a.out/'derived-profile.txt')==BASELINE_DERIVED and len(derived)==294,'baseline reproduction differs')
    result={'schema':'sandium-conservative-direct-dex-equivalence-v1','profile_origin':'derived_static_dex_equivalence_not_runtime_observed_on_candidate',
        'selection':'direct','audit_source_sha256':JAVA_SHA,'audit_dependencies_sha256':PINS,'normalization':'exact direct descriptors and typed symbolic operands, owner declaration/annotations/values, specified opcode/format/width/registers/literals/branch/payloads, exact try block and ordered handlers; class full bodies; unsupported references/instructions fail closed; no transitive equivalence claim',
        'source_apk_sha256':SOURCE_SHA,'source_dex_sha256':SOURCE_DEX,'observed_source_commit':'c850598ee8eaacce34cdb26e027b7e45bc0d62c2','observed_profile_sha256':PROFILE_SHA,'target_dex_archive_sha256':target_sha,'target_dex_sha256':target,'observed_rules':len(observed),'methods':sum(bool(v) for v in derived.values()),'owner_classes':sum(not v for v in derived.values()),'counts':dict(counts),'flags_lost':0,'rule_subset_of_source':True,'private_urls_or_content':False,'derived_profile_sha256':sha(a.out/'derived-profile.txt'),'per_rule_audit_sha256':sha(a.out/'audit.tsv'),'baseline_rehearsal':a.baseline_rehearsal,'fault_assertions_passed':20,'runtime_verified':False,'profgen_roundtrip_verified':False,'signing_attempted':False}
    if not a.baseline_rehearsal:result['candidate_dex_receipt_sha256']=sha(a.receipt);result['candidate_r8_mapping_sha256']=sha(a.mapping);result['candidate_final_dex_proof_sha256']=sha(a.final_proof)
    ep=a.out/'equivalence-report.json';write(ep,result)
    if not a.baseline_rehearsal:
        manifest={'schema':'sandium-m159-art-profile-input-v1','target_kind':'unsigned_dex_only','profile_sha256':result['derived_profile_sha256'],'diagnostic_dex_archive_sha256':target_sha,'diagnostic_dex_receipt_sha256':sha(a.receipt),'diagnostic_checkout':r['checkout'],'dex_sha256':target,'r8_mapping_sha256':sha(a.mapping),'observed_source_commit':result['observed_source_commit'],'observed_profile_sha256':PROFILE_SHA,'equivalence_report_sha256':sha(ep)}
        write(a.out/'derived-exact-dex.json',manifest)
    source=a.source_root.resolve();classpath=source/'third_party/android_sdk/public/cmdline-tools/latest/lib/profgen-classpath.jar'
    paths=json.loads(subprocess.check_output(['python3',str(a.helper),'list-jars','--classpath',str(classpath),'--source-root',str(source)],text=True,timeout=60))
    need(len(paths)==len(set(paths)) and all(n.startswith('//') and (source/n[2:]).resolve().is_relative_to(source) for n in paths) and {n:sha(source/n[2:]) for n in paths}==r['profgen_jars_sha256'],'actual Profgen tool drift')
    a.output_dir.mkdir(parents=True,exist_ok=False)
    output=a.output_dir/'baseline.prof';report=a.output_dir/'profile-roundtrip.json'
    subprocess.run(['python3',str(a.helper),'build','--profile',str(a.out/'derived-profile.txt'),'--provenance',str(a.out/'derived-exact-dex.json'),'--java',str(jdk/'bin/java'),'--classpath',str(classpath),'--dex',str(a.candidate),'--output',str(output),'--report',str(report)],check=True,timeout=240)
    roundtrip=json.loads(report.read_bytes())
    need(output.read_bytes().startswith(b'pro\0'+b'015\0') and roundtrip['profile_sha256']==sha(output) and roundtrip['dex_sha256']==target and roundtrip['roundtrip_coverage']==1.0 and roundtrip['flags_lost']==0 and roundtrip['methods']==result['methods'] and roundtrip['classes']==result['owner_classes'] and roundtrip['unique_nonarray_rules']==result['methods']+result['owner_classes'] and roundtrip['inline_cache_annotations_omitted']==roundtrip['array_class_rules_not_representable']==0,'interim candidate exact roundtrip failed')
    write(a.output_dir/'profgen-final.json',{'schema':'sandium-master-profgen-final-v1','checkout':a.checkout,'candidate_export_receipt_sha256':sha(a.receipt),'candidate_final_proof_sha256':sha(a.final_proof),'candidate_dex_sha256':target_sha,'candidate_dex_inner_sha256':target,'equivalence_report_sha256':sha(ep),'profile_sha256':sha(output),'roundtrip_sha256':sha(report),'profgen_roundtrip_verified':True,'runtime_verified':False,'source_observed_rules':len(observed),'methods':result['methods'],'classes':result['owner_classes'],'roundtrip_coverage':1.0,'flags_lost':0})
    print('MASTER_EXACT_PROFILE_ROUNDTRIP_VERIFIED',sha(report))

if __name__=='__main__':main()
