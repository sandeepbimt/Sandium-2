#!/usr/bin/env python3
"""Held independent binary-profile verification; no signing or APK mutation.
Run with pinned M159 SDK/JDK checkout and actual fresh DEX export/derivation.
"""
import argparse, hashlib,json,pathlib,subprocess,sys
HELPER_SHA='a7816817e7099c516dfe6830f8fb16112c08664d3fa7970151c40cae4d46592f'
AUDIT_SHA='38945eed6dd3dc6094bb287aa881348a5c99ae187ffee720d9dcd9b6c74df956'
def need(v,m):
    if not v:raise ValueError(m)
def sha(p):
    need(p.is_file() and not p.is_symlink(),'expected regular exact file')
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def local(root,n):
    need(n.startswith('//'),'bad tool dependency path')
    q=root/n[2:]
    need(q.resolve().is_relative_to(root.resolve()),'tool dependency escape');return q
def main():
    p=argparse.ArgumentParser();p.add_argument('--source-root',required=True,type=pathlib.Path);p.add_argument('--helper',required=True,type=pathlib.Path);p.add_argument('--dex-archive',required=True,type=pathlib.Path);p.add_argument('--receipt',required=True,type=pathlib.Path);p.add_argument('--final-proof',required=True,type=pathlib.Path);p.add_argument('--derived-dir',required=True,type=pathlib.Path);p.add_argument('--output-dir',required=True,type=pathlib.Path);a=p.parse_args()
    r=json.loads(a.receipt.read_bytes());need(r['schema']=='sandium-m159-ui-dex-export-v1' and r['target_kind']=='unsigned_dex_only' and r['apk_produced'] is False and r['signing_attempted'] is False and r['dex_archive_sha256']==sha(a.dex_archive),'wrong actual DEX export')
    d=a.derived_dir;ep=d/'equivalence-report.json';audit=json.loads(ep.read_bytes());profile=d/'derived-profile.txt';prov=d/'derived-exact-dex.json';m=json.loads(prov.read_bytes())
    f=json.loads(a.final_proof.read_bytes());need(f['schema']=='sandium-m159-ui-dex-final-proof-v1' and f['checkout']==r['checkout']=='ead7564c5b471694e2c37ea16b5350f21784f160' and f['parent']=='483c3d730766ab951b104b2ef3c71522a28dc9fd' and f['ui_compile_checkout']=='2bf54247705a371d6d534ae2da2c6e972feeef2b' and str(f['pipeline'])=='2125' and sha(a.final_proof)=='8b84a02e375f8742e15853529cb5696bae3d9658fe126dad2cacb4687b7fb2a1' and sha(a.receipt)=='8aaa8e7c359723b2384076c30d870d0d9a2cf9ffd3fc01605afd4d9dfca25427' and f['strict_remote_audits_sha256']==r['remote_audits_sha256']=='a9f25a0a16a478b92687c1a1780e49ad9e341cbf27403e40a649d89b2ab22d8d' and f['ui_dex_export_receipt_sha256']==sha(a.receipt) and f['dex_sha256']==r['dex_sha256'] and f['reproduced_ui_compiled_outputs'] is True and f['dex_export_verified'] is True and f['original_apk_unchanged'] is True and f['apk_produced'] is False and f['signing_attempted'] is False and audit['candidate_final_dex_proof_sha256']==sha(a.final_proof),'missing exact successful #2125 final DEX proof')
    need(audit['schema']=='sandium-conservative-direct-dex-equivalence-v1' and audit['audit_source_sha256']==AUDIT_SHA and audit['baseline_rehearsal'] is False and audit['rule_subset_of_source'] and audit['flags_lost']==0 and audit['fault_assertions_passed']==20 and audit['target_dex_sha256']==r['dex_sha256'] and audit['derived_profile_sha256']==sha(profile) and audit['candidate_dex_receipt_sha256']==sha(a.receipt),'wrong fresh candidate audit')
    need(m['equivalence_report_sha256']==sha(ep) and m['profile_sha256']==sha(profile) and m['diagnostic_dex_receipt_sha256']==sha(a.receipt) and m['dex_sha256']==r['dex_sha256'],'wrong exact candidate provenance')
    need(sha(a.helper)==HELPER_SHA,'wrong unchanged Profgen helper')
    source=a.source_root.resolve();cp=source/'third_party/android_sdk/public/cmdline-tools/latest/lib/profgen-classpath.jar';jdk=source/'third_party/jdk/current';java=jdk/'bin/java'
    need(sha(jdk/'release')==r['jdk_release_sha256'],'JDK differs from candidate export')
    paths=json.loads(subprocess.check_output([sys.executable,str(a.helper),'list-jars','--classpath',str(cp),'--source-root',str(source)],text=True,timeout=60))
    need(len(paths)==len(set(paths)) and {n:sha(local(source,n)) for n in paths}==r['profgen_jars_sha256'],'actual Profgen jars differ from candidate export')
    a.output_dir.mkdir(parents=True,exist_ok=False);output=a.output_dir/'baseline.prof';report=a.output_dir/'profile-roundtrip.json'
    subprocess.run([sys.executable,str(a.helper),'build','--profile',str(profile),'--provenance',str(prov),'--java',str(java),'--classpath',str(cp),'--dex',str(a.dex_archive),'--output',str(output),'--report',str(report)],check=True,timeout=240)
    result=json.loads(report.read_bytes())
    need(output.read_bytes().startswith(b'pro\0' + b'015\0') and result['profile_sha256']==sha(output) and result['dex_sha256']==r['dex_sha256'] and result['roundtrip_coverage']==1.0 and result['flags_lost']==0 and result['methods']==audit['methods'] and result['classes']==audit['owner_classes'] and result['inline_cache_annotations_omitted']==0 and result['array_class_rules_not_representable']==0,'candidate profile roundtrip does not cover all verified rules and flags')
    print('HELD_CANDIDATE_PROFGEN_EXACT_ROUNDTRIP_VERIFIED',sha(report))
if __name__=='__main__':main()
