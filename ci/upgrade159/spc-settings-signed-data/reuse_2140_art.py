"""Reuse authenticated actual #2140 ART only after actual current DEX graph, map and archive reproduce byte-for-byte."""
from pathlib import Path
import shutil
def derive_current(*,src,root,here,report,data,current,b,env):
 old=data/'prior-2140-current-art';current=Path(current);need=b.need
 c=b.js(data/'prior-2140-candidate-receipt.json');final=b.js(data/'prior-2140-art-final.json');apk=b.js(data/'prior-2140-apk-receipt.json');prof=b.js(old/'profgen-final.json');r=b.js(old/'dex-receipt.json');actual=b.js(report/'dex-export-receipt.json')
 need(c['apk_sha256']==final['apk_sha256']==apk['apk_sha256']=='180745959c7f6850bc8d87a74356d9a557ad08826e78acf37f01e91d74f2be50' and c['final_apk_receipt_sha256']==b.sha(data/'prior-2140-apk-receipt.json') and apk['exact_final_art_receipt_sha256']==b.sha(data/'prior-2140-art-final.json') and apk['all_reviewed_feature_proofs_verified'] is True and len(apk['verified_feature_gate_ids'])==17 and apk['apk_signature_verified'] is True and apk['apk_signer_sha256']=='32a2fc74d731105859e5a85df16d95f102d85b22099b8064c5d8915c61dad1e0' and c['combined_art_proof_sha256']==b.sha(old/'profgen-final.json') and c['unsigned_proof_sha256']==b.sha(data/'admitted-master-unsigned-proof.json') and final['independent_regeneration_byte_equal'] is True,'wrong actual prior #2140 verified receipt')
 need(prof['candidate_export_receipt_sha256']==b.sha(old/'dex-receipt.json')==b.sha(data/'admitted-master-dex-receipt.json') and prof['candidate_final_proof_sha256']==c['unsigned_proof_sha256'] and prof['candidate_dex_sha256']==r['dex_archive_sha256'] and prof['candidate_dex_inner_sha256']==r['dex_sha256'] and prof['profile_sha256']==final['profile_sha256']==b.sha(old/'baseline.prof') and prof['roundtrip_sha256']==b.sha(old/'profile-roundtrip.json') and prof['equivalence_report_sha256']==b.sha(old/'equivalence-report.json') and prof['roundtrip_coverage']==1.0 and prof['flags_lost']==0 and prof['profgen_roundtrip_verified'] is True,'wrong exact prior profile proof')
 need({k:v for k,v in actual.items() if k not in ('checkout','actual_source_postimages_sha256')}=={k:v for k,v in r.items() if k not in ('checkout','actual_source_postimages_sha256')} and b.sha(report/'dex-code.zip')==r['dex_archive_sha256'] and b.sha(report/'r8-mapping.txt')==r['r8_mapping_sha256'],'current exact DEX/map/toolchain differs from verified profile')
 eq=b.js(old/'equivalence-report.json');prov=b.js(old/'derived-exact-dex.json')
 need(eq['observed_rules']==11875 and eq['flags_lost']==0 and eq['fault_assertions_passed']==20 and eq['per_rule_audit_sha256']==b.sha(old/'audit.tsv') and eq['derived_profile_sha256']==prov['profile_sha256']==b.sha(old/'derived-profile.txt') and prov['equivalence_report_sha256']==b.sha(old/'equivalence-report.json') and prov['dex_sha256']==r['dex_sha256'],'wrong exact static profile source')
 current.mkdir(exist_ok=False);names={'derived-profile.txt','derived-exact-dex.json','equivalence-report.json','audit.tsv','baseline.prof','profile-roundtrip.json','profgen-final.json','dex-receipt.json'}
 need({p.name for p in old.iterdir()}==names,'prior evidence roster differs')
 for n in names:
  shutil.copyfile(old/n,current/n);need(b.sha(current/n)==b.sha(old/n),'exact prior profile copy drift')
 # Final stock original verifier independently regenerates ART from signed DEX bytes.
 return prof
