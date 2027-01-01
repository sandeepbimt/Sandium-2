"""Exact actual controlled stable generic host acceptance. No dense-footer or device claim."""
from pathlib import Path
import hashlib,json
JS='830a2411c00a41ee308e79688cbecc3dffe77ee01b74d12881d845adf2c6d2a2'
OLD='30023210957a6d2d77dbae7c37072d6221e75e0bef455ca21d03578381cde365'
CSS='812e1e208b653e98b4c7232213db98c3545dbc18556b7a1671f29f190dda2291'
LEG='d78aecfbfa8afac17916dbcef7994a0d21523ca8dfe68e5a6405086fbf0db0a1'
HEAD='4a0c08787c66eff2b6b0d09bb92dd0c3f72f56cf'
PICKER='b3c355184e903a9658620224f46875940f5e4bb9795fb9d7f6246ff3a550640e'
BATCH='983777a5c5b30788b38db8276345a5684dacb400b38623b8cc0a3e515afa13c2'
def need(ok,msg):
 if not ok:raise ValueError(msg)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def j(p):return json.loads(p.read_bytes())
def verify(data):
 d=Path(data);review=j(d/'generic-source-review.json');proof=j(d/'generic-batch-proof.json');idx=j(d/'actual-2160-index.json')
 need(review['actual_controlled_host_proof_verified'] is True and review['actual_runtime_verified'] is False and review['source_scope']=='renderer-raw-js-only' and review['old_js_sha256']==OLD and review['new_js_sha256']==JS==sha(d/'generic-renderer.js') and review['css_sha256']==CSS and review['generic_batch_proof_sha256']==BATCH==sha(d/'generic-batch-proof.json') and review['prior170_artifact_index_sha256']==sha(d/'actual-2160-index.json'),'exact stable generic source and actual host proof binding')
 need(proof['schema']=='sandium-stable-generic-actual-owned-proof-v1' and proof['candidate_js_sha256']==JS and proof['css_sha256']==CSS and proof['actual_runtime_verified'] is False and proof['prior_2157_positive_regressions']==0,'actual prior generic proof mismatch')
 def expect(total,required,extension,extension_total,clicks):return {'pages':total,'normal_restore':total,'required_pass':required,'required_total':required,'extension_pass':extension,'extension_total':extension_total,'candidate_physical_clicks':clicks,'baseline_physical_clicks':clicks,'protected_failure_count':0,'external_requests':0}
 for n,h,count in [('2157','3ad4783e3885afa520a50c0cd4a1a41827e711b6',32),('2158','946276f085243d7359ab00d788a741b70522bd3e',48)]:
  b=proof['batches'][n];need(b['actual_ci_success_verified'] is True and b['checkout']==h and b['raw_artifact_count']==count and b['artifact_index_sha256']==sha(d/f'actual-{n}-index.json') and b['actual_reduction_sha256']==sha(d/f'actual-{n}-reduction.json'),'actual confirmed generic batch receipt mismatch')
 need(proof['batches']['2157']['results']=={'result.json':expect(136,100,10,36,1056)} and proof['batches']['2158']['results']=={'result.json':expect(136,100,26,36,1056),'extension-result.json':expect(72,48,8,24,620)},'actual stable required/coverage/protection results differ')
 names={'2160-semantic-exit.json','2160-semantic-result.json','2160-semantic-preflight.json','2160-integrated-exits.json','2160-integrated-preflight.json','2160-acquisition-result.json','2160-terminal-result.json'}
 need(set(idx)==names and all(sha(d/n)==v['sha256'] and ('58d159ee-c2f7-4996-93b8-09a3481d88ab' if 'semantic' in n else '73e68a7e-1105-414d-9e11-dd19b16a2469') in v['url'] for n,v in idx.items()) and review['prior170_checkout']==HEAD and review['prior170_pipeline']==2160 and review['prior170_actual_success_verified'] is True,'actual exact final stable prior170 artifact index mismatch')
 pre=j(d/'2160-integrated-preflight.json');sem=j(d/'2160-semantic-preflight.json')
 need(all(x['head']==HEAD and x['selected_source_sha256']==JS and x['pass'] is True and x['native_or_apk_build'] is x['public_site_test'] is x['signing'] is False for x in (pre,sem)) and pre['inputs']==sem['inputs'] and pre['inputs']['ci/spc-integrated-geometry-jan1/master_engine_combined_candidate.js']==JS and pre['inputs']['ci/spc-semantic-master-jan1/post-master-renderer-js.js']==JS and pre['inputs']['ci/spc-semantic-master-jan1/picker-extracted.js']==PICKER and pre['inputs']['ci/spc-integrated-geometry-jan1/master_engine.css']==CSS and pre['inputs']['ci/spc-integrated-geometry-jan1/master_engine.js']==LEG,'actual exact prior170 final source/CSS/picker preflight')
 need(j(d/'2160-integrated-exits.json')=={'terminal_exit':0,'acquisition_exit':0} and j(d/'2160-semantic-exit.json')=={'semantic_exit':0},'actual prior170 exit failure')
 term=j(d/'2160-terminal-result.json');acq=j(d/'2160-acquisition-result.json');pick=j(d/'2160-semantic-result.json')
 need(term['sha']=={'candidate':JS,'legacy':LEG,'css':CSS} and acq['hashes']=={'master_engine_combined_candidate.js':JS,'master_engine.js':LEG,'master_engine.css':CSS} and len(term['checks'])==83 and len(acq['checks'])==77 and all(x['pass'] is True and not x['errors'] and x['external_requests']==0 and all(v['pass'] is True for v in x['checks']) for x in (term,acq)),'actual stable prior160 proof incomplete')
 need(pick['engine_sha256']==JS and pick['picker_sha256']==PICKER and pick['pass'] is True and len(pick['fixtures'])==10 and pick['errors']==[] and pick['external_requests']==0 and pick['host_only'] is True and pick['native_browser_commit_not_exercised'] is True,'actual stable prior semantic10 proof incomplete')
 first=pick['fixtures'][:3];last=pick['fixtures'][3:]
 need([(x['app'],x['share'],x['protected']) for x in first]==[(True,True,False),(False,False,False),(True,False,True)] and all(x['preview_undo_cancel_downgrade_verified'] is True for x in first) and first[0]['wire'].startswith('!2:') and '\n!3:' in first[0]['wire'] and all('!2:' not in x['wire'] and '!3:' not in x['wire'] for x in first[1:]),'actual stable picker type/protection cases incomplete')
 expected=[(True,0,False,True,False,True),(True,0,False,True,False,False),(True,8,False,True,True,False),(False,8,False,True,False,False),(True,0,True,True,True,False),(True,8,True,True,True,False),(True,8,False,False,False,False)]
 need([(x['destination_share'],x['master_mask'],x['builtin_already_queued'],x['obstructs_reading'],x['expected_marker'],x['prior_2150_baseline']) for x in last]==expected,'actual stable destination case roster')
 for x in last:
  want=x['expected_marker']
  need(x['actual_hidden'] is want and bool(x['actual_marker']) is want and x['ordinary_control_physical_hit_count'] is True and x['protected_articles']==15 and x['before']['readingRows']==x['after']['readingRows'] and x['after']['markerWrites']==int(want) and x['after']['readingHit'] is want and x['after']['ownerHit'] is not want,'actual stable destination protection/effect witness mismatch')
 return review
