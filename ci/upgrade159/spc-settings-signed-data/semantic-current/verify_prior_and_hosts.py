"""Held exact prior #2150 and controlled host proofs; no signing or native build."""
from pathlib import Path
import json,hashlib,gzip,zipfile,re
PRE='c929bfa7bb221351c384b624c48f87b0c9637b42'
APK='d096d40725ae0f3868a96944a970111a7a8fb88a7ee536bf08a261bc5cd346d2'
SIGNER='32a2fc74d731105859e5a85df16d95f102d85b22099b8064c5d8915c61dad1e0'
JS='30023210957a6d2d77dbae7c37072d6221e75e0bef455ca21d03578381cde365'
CSS='812e1e208b653e98b4c7232213db98c3545dbc18556b7a1671f29f190dda2291'
LEGACY='d78aecfbfa8afac17916dbcef7994a0d21523ca8dfe68e5a6405086fbf0db0a1'
PICKER='b3c355184e903a9658620224f46875940f5e4bb9795fb9d7f6246ff3a550640e'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def j(p):return json.loads(p.read_bytes())
def need(ok,msg):
 if not ok:raise ValueError(msg)
def verify(data):
 c=j(data/'prior-2150-candidate-receipt.json');a=j(data/'prior-2150-apk-receipt.json');r=j(data/'prior-2150-incremental.json');p=j(data/'prior-2150-art-final.json');d=j(data/'prior-2150-dex-export-receipt.json')
 need(c['checkout']==a['checkout']==r['checkout']==d['checkout']==PRE and c['pipeline_number']==2150 and str(r['pipeline'])=='2150' and c['apk_sha256']==a['apk_sha256']==p['apk_sha256']==APK and c['apk_bytes']==341011305,'actual prior #2150 lineage')
 need(c['master_incremental_reproduction_sha256']==sha(data/'prior-2150-incremental.json') and c['final_apk_receipt_sha256']==sha(data/'prior-2150-apk-receipt.json') and a['exact_final_art_receipt_sha256']==sha(data/'prior-2150-art-final.json') and r['dex_export_receipt_sha256']==sha(data/'prior-2150-dex-export-receipt.json') and r['source_inventory_sha256']==sha(data/'prior-2150-source-postimages.json'),'prior actual receipt hashes')
 need(a['all_reviewed_feature_proofs_verified'] is True and len(a['verified_feature_gate_ids'])==17 and a['apk_signature_verified'] is True and a['apk_signer_sha256']==SIGNER and p['independent_regeneration_byte_equal'] is True,'prior original gate and ART regression')
 need(c['native_link_sha256']==r['native_link_sha256']=='095050893bc07a3d743f6dd7742136e075fff8481b1078b20fed079b57887d63' and d['dex_archive_sha256']=='4e4301a7ae223d6545e193c96d68fc114074ca6a6027592b5a72a6709fabf796' and d['r8_mapping_sha256']=='3eabe01ecc203dcc331b54ce76a7bc47b69b5baf95e66dc76a81337aceec8fe5','prior native and current DEX proven output identities')
 need(p['profile_sha256']=='0cd2d45345f3100bcc77b2c5e14f4cfcbcac814e2c623f2c51572ca228abf331','prior actual ART payload')
 final=j(data/'prior-2150-independent-final-verification.json')
 need(final['schema']=='sandium-2150-independently-verified-actual-test-apk-v1' and final['verified'] is True and final['runtime_verified'] is False and final['checkout']==PRE and final['pipeline']==2150 and final['apk_sha256']==APK and final['apk_bytes']==341011305 and final['original_signer']==SIGNER and final['verified_original_gate_ids']==a['verified_feature_gate_ids'] and final['art_profile_sha256']==p['profile_sha256'] and final['native_sha256']==r['native_link_sha256'] and final['exact_apk_delta']==['lib/arm64-v8a/libchrome.so','res/ScI.xml'] and final['exact_named_resource_delta']==['res/xml/about_chrome_preferences.xml'],'prior independently verified APK delta/proof')
 need(final['actual_artifacts']['candidate-resources-named.apk']['sha256']=='f620467f7b1ba19b1063cdf98b245113552755082cf9629d7d23f3af93ce6b2d' and final['actual_artifacts']['candidate-resources-named.apk']['bytes']==36948107 and final['actual_artifacts']['final-actual-source-postimages.json']['sha256']==sha(data/'prior-2150-final-source-postimages.json'),'prior named archive and final source evidence')
 old=j(data/'prior-2150-source-postimages.json');new=j(data/'prior-2150-final-source-postimages.json')
 need(len(old)==len(new)==2572 and all(a[:1]+a[2:]==b[:1]+b[2:] for a,b in zip(old,new)) and {a[0] for a,b in zip(old,new) if a!=b}=={'chrome/android/java/res/xml/about_chrome_preferences.xml','chrome/android/sandium_art_profile_derivation.json','chrome/android/sandium_art_profile_derived_exact_dex.json'},'prior expected About and ART-only source postimages')
 pre=j(data/'2152-preflight.json');pick=j(data/'2152-host-picker-receipt.json')
 need(pre['head']=='2aabd103253939fd3395284a689a6d87095dedfc' and pre['parent']=='335e1017027a6ec32aab3e1d8b6fdaba2c88d4c3' and pre['inputs']['picker-extracted.js']==pick['picker_sha256']==PICKER and pre['inputs']['post-master-renderer-js.js']==pick['engine_sha256']==JS and pre['inputs']['master_engine.css']==CSS,'semantic controlled picker preflight')
 need(pick['pass'] is True and len(pick['fixtures'])==10 and pick['errors']==[] and pick['external_requests']==0 and pick['host_only'] is True and pick['native_browser_commit_not_exercised'] is True,'actual 2152 semantic fixture proof')
 first=pick['fixtures'][:3];last=pick['fixtures'][3:]
 need([(x['app'],x['share'],x['protected']) for x in first]==[(True,True,False),(False,False,False),(True,False,True)] and all(x['preview_undo_cancel_downgrade_verified'] is True for x in first) and first[0]['wire'].startswith('!2:') and '\n!3:' in first[0]['wire'] and all('!2:' not in x['wire'] and '!3:' not in x['wire'] for x in first[1:]),'actual typed picker cases incomplete')
 expected=[(True,0,False,True,False,True),(True,0,False,True,False,False),(True,8,False,True,True,False),(False,8,False,True,False,False),(True,0,True,True,True,False),(True,8,True,True,True,False),(True,8,False,False,False,False)]
 need([(x['destination_share'],x['master_mask'],x['builtin_already_queued'],x['obstructs_reading'],x['expected_marker'],x['prior_2150_baseline']) for x in last]==expected,'actual destination case roster')
 for x in last:
  want=x['expected_marker']
  need(x['actual_hidden'] is want and bool(x['actual_marker']) is want and x['ordinary_control_physical_hit_count'] is True and x['protected_articles']==15 and x['before']['readingRows']==x['after']['readingRows'] and x['after']['markerWrites']==int(want) and x['after']['readingHit'] is want and x['after']['ownerHit'] is not want,'actual destination protection/effect witness mismatch')
 pre=j(data/'2153-preflight.json');term=j(data/'2153-terminal-result.json');acq=j(data/'2153-acquisition-result.json')
 need(pre['head']=='ea0a7e9bb85ab5ce8f54ce86d0fdc394a2c2cd81' and pre['parent']=='70591486a0a08eb20b32a51cc740b7a052fb1943' and pre['inputs']['master_engine_combined_candidate.js']==JS and pre['inputs']['master_engine.js']==LEGACY and pre['inputs']['master_engine.css']==CSS and pre['native_or_apk_build'] is pre['public_site_test'] is pre['signing'] is False and j(data/'2153-test-exits.json')=={'terminal_exit':0,'acquisition_exit':0},'actual 2153 exact controlled scope')
 need(term['sha']=={'candidate':JS,'legacy':LEGACY,'css':CSS} and acq['hashes']=={'master_engine_combined_candidate.js':JS,'master_engine.js':LEGACY,'master_engine.css':CSS},'actual exact program and unchanged CSS')
 need(len(term['checks'])==83 and len(acq['checks'])==77 and all(x['pass'] is True and not x['errors'] and x['external_requests']==0 and all(q['pass'] is True for q in x['checks']) for x in (term,acq)),'actual 2153 160/160 failed')
 return d
def check_current_dex(data,report):
 d=verify(data);actual=j(report/'dex-export-receipt.json')
 need({k:v for k,v in actual.items() if k not in ('checkout','actual_source_postimages_sha256')}=={k:v for k,v in d.items() if k not in ('checkout','actual_source_postimages_sha256')} and actual['actual_source_postimages_sha256']==sha(report/'actual-source-postimages.json') and sha(report/'dex-code.zip')==d['dex_archive_sha256'] and sha(report/'r8-mapping.txt')==d['r8_mapping_sha256'],'current actual DEX/map/tool identity differs from #2150')
def check_apk_payload(data,apk):
 r=gzip.decompress((data/'prior-2150-apk-entry-inventory.json.gz').read_bytes())
 need(hashlib.sha256(r).hexdigest()=='a96a91650d1fe689877019d8fd02ba943fbcd053a70c91464ef756f2c1af8ba9','exact prior APK entry inventory content hash')
 i=json.loads(r)
 need(i['apk_sha256']==APK and i['apk_bytes']==341011305 and len(i['entries'])==4421,'wrong exact actual #2150 APK inventory')
 with zipfile.ZipFile(apk) as z:
  names=z.namelist();need(len(names)==len(set(names))==4421,'actual candidate archive roster')
  new={n:hashlib.sha256(z.read(n)).hexdigest() for n in names}
 old=i['entries'];need(set(new)==set(old) and {n for n in old if new[n]!=old[n]}=={'lib/arm64-v8a/libchrome.so','res/ScI.xml'},'actual candidate changed unexpected APK payload')
 return {'prior_apk_sha256':APK,'candidate_apk_sha256':sha(apk),'all_entry_count':4421,'changed_entries':['lib/arm64-v8a/libchrome.so','res/ScI.xml'],'all_other_payloads_identical':True}
