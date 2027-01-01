"""Held separate current Java validator: exact DEX/map/profile equivalence before stock package admission.
Only real pinned Profgen on actual retained current DEX can create the success receipt. No signer.
"""
from pathlib import Path
import hashlib,json,os,re,subprocess,zipfile,runpy
PRIOR='7f68691942715bb8495c5095d65fd1935ae75e3d22e87e9b682e9c7c13a99d68'
PROFILE='0cd2d45345f3100bcc77b2c5e14f4cfcbcac814e2c623f2c51572ca228abf331'
ART_TOOL_BLOB='f3c1fea9477f2de1c4253d7653fa9c24fb6041fe'
HRF='70a77aba773a3125ed25a7f121c9ed5bfd3d6930e3bb3235f24920715d6fe56d'
PROVENANCE='30da0ff3291eec192540784e2fa552ae68fddbcbb5ee946b1ad51ef7c78d8eda'
RESOURCE='90a5e8e6f02cea6690949573fd04b8dce84488a3b28eda59004764ba1116f1ba'
SOURCE='f7155829a03cdc366d46ded06e8f10e9e3d953fb9308835c533b5e9bfd51134a'
GRAPH='027793f19beb64706fb573ac94a2f8a6de1a2d7c88c838b4a062c980ae73ba39'
JAR='obj/chrome/android/chrome_public_apk/chrome_public_apk.r8dex.jar';MAP='apks/ChromePublic.apk.mapping'
ABOUT='chrome/android/java/res/xml/about_chrome_preferences.xml'
ART_DERIVATION='chrome/android/sandium_art_profile_derivation.json'
ART_EXACT='chrome/android/sandium_art_profile_derived_exact_dex.json'
ART_HRF='chrome/android/sandium_art_profile_derived.txt'
ART_EQ='db8164836c87110842eed7a24cb4931cbcb6d7106cbf2e9718c28e98bb44a540'
ABOUT_BEFORE='dc26725b912b5ce88b70ae5752c255f449c441304e9244109cdb43e6b510360f'
EXPECTED_OLD_ART={ART_DERIVATION:'c1474c028be2c915830e5c15b615380bc96caeeffc42852ffea180fe412a8bfd',ART_EXACT:'378e4b26f3307b6ebc0649c55455011b7224af3c3eafa2567a3697a4b60e0458',ART_HRF:HRF}
EXPECTED_FINAL_ART={ART_DERIVATION:ART_EQ,ART_EXACT:PROVENANCE,ART_HRF:HRF}
def need(v,msg):
 if not v:raise ValueError(msg)
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def j(p):return json.loads(Path(p).read_bytes())
def write(p,v):
 p=Path(p);need(not p.exists() and not p.is_symlink(),'stale validator result');p.write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def dex_entries(p):
 with zipfile.ZipFile(p) as z:
  names=[n for n in z.namelist() if re.fullmatch(r'classes(?:[2-9]|[1-9][0-9]+)?\.dex',n)];need(len(names)==len(set(names)) and names,'invalid actual DEX jar roster')
  return {n:{'sha256':hashlib.sha256(z.read(n)).hexdigest(),'bytes':z.getinfo(n).file_size} for n in names}

def final_source_gate(capture,proof):
 """The old exact source roster and dynamically staged About/ART roster must differ only as reviewed."""
 proof=Path(proof);prepath=proof/'actual-source-postimages.json';postpath=proof/'final-actual-source-postimages.json';admpath=proof/'about-source-admission.json'
 need(all(x.is_file() and not x.is_symlink() for x in (prepath,postpath,admpath)) and sha(prepath)==SOURCE==capture['actual_source_inventory_sha256'] and sha(postpath)==capture['actual_final_source_inventory_sha256'] and sha(admpath)==capture['about_source_admission_sha256'],'wrong exact pre/final source admission hashes')
 pre=j(prepath);post=j(postpath);a=j(admpath)
 need(len(pre)==len(post)==2572 and all(isinstance(row,list) and len(row)==3 for row in pre+post) and len({r[0] for r in pre})==len(pre) and [(r[0],r[2]) for r in pre]==[(r[0],r[2]) for r in post],'final source inventory path/mode/order/uniqueness drift')
 old={n:h for n,h,m in pre};new={n:h for n,h,m in post};changed={n:h for n,h in new.items() if h!=old[n]}
 need(old[ABOUT]==ABOUT_BEFORE and all(old[n]==h for n,h in EXPECTED_OLD_ART.items()) and all(new[n]==h for n,h in EXPECTED_FINAL_ART.items()) and set(changed)=={ABOUT,ART_DERIVATION,ART_EXACT} and isinstance(new[ABOUT],str) and re.fullmatch(r'[0-9a-f]{64}',new[ABOUT]),'unexpected final About/ART-only path/hash delta')
 need(a['schema']=='sandium-final-about-art-source-admission-v1' and all(a[k]==capture[k] for k in ('checkout','pipeline','workflow')) and a['pre_source_inventory_sha256']==SOURCE and a['final_source_inventory_sha256']==sha(postpath) and a['actual_changed_paths']==changed and a['numbered_about_inverse_verified'] is True and a['exact_about_art_inverse_verified'] is True,'actual numbered About/ART source admission mismatch')
 return {'pre_source_inventory_sha256':SOURCE,'actual_final_source_inventory_sha256':sha(postpath),'about_source_admission_sha256':sha(admpath),'actual_changed_paths':changed,'exact_about_art_inverse_verified':True}

def resource_gate(capture,proof,pre_private,post_resource_zip):
 """Independently compare actual retained compiled resource ZIPs; only exact About flat may change."""
 proof=Path(proof);pre_private=Path(pre_private);post_resource_zip=Path(post_resource_zip)
 oldproof=proof/'pre-about-java-resource-proof.json';postproof=proof/'java-resource-proof.json';delta=proof/'pre-post-about-resource-zip.json'
 need(all(p.is_file() and not p.is_symlink() for p in (oldproof,postproof,delta,post_resource_zip)) and sha(oldproof)==RESOURCE and 0<post_resource_zip.stat().st_size<=512*1024**2,'actual pre/final resource proof or bounded ZIP missing')
 stage=runpy.run_path(str(Path(__file__).with_name('pre_about_stage.py')))
 pre=stage['verify_pre'](pre_private,{k:capture[k] for k in ('checkout','pipeline','workflow','native_job_number','native_checkpoint_proof_sha256')},oldproof)
 before=pre['actual_java_resource_proof'];after=j(postproof)
 for n,key in ((stage['JAR'],'java_jar_sha256'),(stage['ZIP'],'resource_zip_sha256'),(stage['INFO'],'resource_info_sha256'),(stage['RTXT'],'r_text_sha256')):
  need(pre['files'][n]['sha256']==before[key] and 0<pre['files'][n]['bytes']<=512*1024**2,'actual retained pre-About file not bound to exact prior Java/resource proof '+n)
 need(set(before)==set(after) and all(before[k]==after[k] for k in before if k!='resource_zip_sha256'),'actual final About changed Java classes/symbols/resource info')
 oldzip=pre_private/'outputs'/stage['ZIP']
 for zpath in (oldzip,post_resource_zip):
  with zipfile.ZipFile(zpath) as z:
   members=z.infolist();need(0<len(members)<=200000 and sum(x.file_size for x in members)<=2*1024**3,'bounded actual compiled resources ZIP expansion exceeded')
 a=stage['zip_inventory'](oldzip);b=stage['zip_inventory'](post_resource_zip)
 need(set(a)==set(b),'actual pre/final About resource ZIP entry roster changed')
 changed={n for n in a if a[n]!=b[n]};match={n for n in a if Path(n).name==stage['FLAT']}
 need(len(match)==1 and changed==match and before['resource_zip_sha256']==sha(oldzip) and after['resource_zip_sha256']==sha(post_resource_zip),'actual pre/final resource ZIP delta not exactly one compiled About flat')
 actual={'schema':'sandium-exact-pre-post-about-resource-zip-v1','before_zip_sha256':before['resource_zip_sha256'],'after_zip_sha256':after['resource_zip_sha256'],'entries':len(a),'changed_entries':sorted(changed),'all_other_payload_entries_byte_identical':True,'all_other_java_resource_proof_fields_identical':True,'physical_about_flat_path_verified':True,'final_named_resource_and_original17_required':True}
 need(actual==j(delta),'actual independently replayed About resource ZIP receipt differs')
 return {'pre_about_capture_receipt_sha256':sha(pre_private/'pre-about-capture-receipt.json'),'pre_about_java_resource_proof_sha256':sha(oldproof),'final_java_resource_proof_sha256':sha(postproof),'pre_post_about_resource_zip_sha256':sha(delta),'actual_final_resource_zip_sha256':sha(post_resource_zip),'actual_about_only_resource_zip_delta_verified':True}

def output_equivalence(*,capture,retained_outputs,proof,prior_dex,pre_private,post_resource_zip):
 """Hash actual retained output files including exported DEX; old action digest is not bytes evidence."""
 proof=Path(proof);retained_outputs=Path(retained_outputs);prior_dex=Path(prior_dex);need(sha(prior_dex)==PRIOR,'wrong actual #2150 old DEX proof')
 old=j(prior_dex);current=j(proof/'dex-export-receipt.json');ex=j(proof/'dex-export-status.json');need(ex['complete'] is True and ex['attempted'] is True and ex['output_equivalence_verified'] is False,'actual export not complete')
 need(current['checkout']==capture['checkout'] and current['actual_source_postimages_sha256']==capture['actual_final_source_inventory_sha256'] and current['dex_graph_receipt_sha256']==GRAPH==capture['actual_dex_graph_sha256'] and current['apk_produced'] is False and current['signing_attempted'] is False,'current exact source/graph/export identity')
 final_source_gate(capture,proof);resource_gate(capture,proof,pre_private,post_resource_zip)
 for n,v in capture['actual_output_files'].items():
  p=retained_outputs/n;need(p.is_file() and not p.is_symlink() and p.stat().st_size==v['bytes'] and sha(p)==v['sha256'],'actual captured output bytes changed '+n)
 need(current['jar_inputs']=={JAR:sha(retained_outputs/JAR)} and current['r8_mapping_sha256']==sha(retained_outputs/MAP)==sha(proof/'r8-mapping.txt') and current['dex_archive_sha256']==sha(proof/'dex-code.zip'),'actual jar/map/archive export binding')
 inner=dex_entries(retained_outputs/JAR);exported=dex_entries(proof/'dex-code.zip');need(inner==exported and {n:v['sha256'] for n,v in inner.items()}==current['dex_sha256'] and all(current['dex_records'][n]['bytes']==v['bytes'] and current['dex_records'][n]['sha256']==v['sha256'] for n,v in inner.items()),'actual R8 jar and exported DEX inner bytes differ')
 different={k for k in set(current)|set(old) if k not in ('checkout','actual_source_postimages_sha256') and current.get(k)!=old.get(k)}
 return current,old,sorted(different)

def validate(*,capture,retained_outputs,proof,prior_dex,prior_art,src,art_tool,validation_dir,identity,cumulative_receipt_sha256,capture_receipt_sha256,pre_private,post_resource_zip):
 """All inputs must be from independently authenticated actual persistence. Writes hold or success before signing."""
 proof=Path(proof);prior_art=Path(prior_art);src=Path(src).resolve();art_tool=Path(art_tool);validation_dir=Path(validation_dir);need(not validation_dir.exists() and not validation_dir.is_symlink(),'stale validation directory');validation_dir.mkdir()
 need(set(identity)=={'checkout','pipeline','workflow','validator_job_number','validator_job_uuid','java_job_number','java_job_uuid','native_job_number'} and all(identity[k]==capture[k] for k in ('checkout','pipeline','workflow','java_job_number','java_job_uuid','native_job_number')) and identity['validator_job_number'] not in (identity['java_job_number'],identity['native_job_number']) and identity['validator_job_uuid']!=identity['java_job_uuid'],'separate same-workflow actual validator identity')
 current,old,different=output_equivalence(capture=capture,retained_outputs=retained_outputs,proof=proof,prior_dex=prior_dex,pre_private=pre_private,post_resource_zip=post_resource_zip)
 final_source=final_source_gate(capture,proof);resource=resource_gate(capture,proof,pre_private,post_resource_zip)
 common={'schema':'sandium-current-java-independent-validation-v1',**identity,**final_source,**resource,'cumulative_checkpoint_receipt_sha256':cumulative_receipt_sha256,'java_capture_receipt_sha256':capture_receipt_sha256,'actual_current_r8_root':capture['actual_current_r8_root'],'actual_prior_r8_digest_equal':capture['prior_root_digest_equal'],'current_dex_export_receipt_sha256':sha(proof/'dex-export-receipt.json'),'actual_current_dex_sha256':current['dex_sha256'],'actual_current_map_sha256':current['r8_mapping_sha256'],'actual_current_archive_sha256':current['dex_archive_sha256'],'apk_produced':False,'signing_attempted':False}
 if different:
  write(validation_dir/'java-validation-rejected.json',{**common,'verified':False,'actual_prior_dex_equivalence_differences':different,'current_outputs_retained_for_review':True});raise ValueError('HOLD: current actual DEX/map/tool/output bytes differ; preserved for independent review')
 # Exact historical artist provenance only if all actual DEX output bytes match. Generate independent binary now, before sign.
 need(sha(prior_art/'derived-profile.txt')==HRF and sha(prior_art/'derived-exact-dex.json')==PROVENANCE and sha(prior_art/'baseline.prof')==PROFILE and j(prior_art/'derived-exact-dex.json')['dex_sha256']==current['dex_sha256'],'wrong exact admitted profile source')
 b=art_tool.read_bytes();need(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==ART_TOOL_BLOB,'wrong pinned stock ART tool')
 java=src/'third_party/jdk/current/bin/java';classpath=src/'third_party/android_sdk/public/cmdline-tools/latest/lib/profgen-classpath.jar';need(java.is_file() and classpath.is_file() and sha(src/'third_party/jdk/current/release')==current['jdk_release_sha256'],'actual pinned JDK/Profgen missing')
 for n,h in current['profgen_jars_sha256'].items():
  p=(src/n.removeprefix('//')).resolve();need(n.startswith('//') and p.is_relative_to(src) and p.is_file() and sha(p)==h,'actual pinned Profgen dependency differs '+n)
 env={k:v for k,v in os.environ.items() if not any(x in k.upper() for x in ('TOKEN','PASSWORD','SECRET','API_KEY','CREDENTIAL','AUTH','KEYSTORE','SIGNING','SSH_'))}
 binary=validation_dir/'baseline.prof';roundtrip=validation_dir/'profile-roundtrip.json';command=[os.sys.executable,str(art_tool),'build','--profile',str(prior_art/'derived-profile.txt'),'--provenance',str(prior_art/'derived-exact-dex.json'),'--java',str(java),'--classpath',str(classpath),'--dex',str(proof/'dex-code.zip'),'--output',str(binary),'--report',str(roundtrip)]
 subprocess.run(command,env=env,cwd=src,check=True,timeout=180)
 x=j(roundtrip);need(sha(binary)==PROFILE==x['profile_sha256'] and x['dex_sha256']==current['dex_sha256'] and x['methods']==238 and x['classes']==56 and x['roundtrip_coverage']==1.0 and x['flags_lost']==0,'actual pre-sign independent profile byte/roundtrip mismatch')
 result={**common,'verified':True,'actual_prior_dex_equivalence_differences':[],'actual_prior_jar_map_archive_inner_dex_and_tool_bytes_exact':True,'actual_independent_pre_sign_profile_sha256':sha(binary),'actual_pre_sign_roundtrip_sha256':sha(roundtrip),'actual_roundtrip_coverage':1.0,'actual_flags_lost':0,'actual_current_profile_regenerated':True,'stock_signing_requires_original17_and_full_payload_gates':True}
 write(validation_dir/'java-validation-success.json',result);return result

def package_admit(*,validation_dir,expected_validation_sha256,expected_identity,capture,proof,cumulative_receipt_sha256,capture_receipt_sha256,pre_private,post_resource_zip):
 """Independent mandatory receipt gate before invoking unchanged stock signing stage."""
 validation_dir=Path(validation_dir);proof=Path(proof);r=validation_dir/'java-validation-success.json';need(r.is_file() and not r.is_symlink() and sha(r)==expected_validation_sha256,'missing/stale actual Java validator success receipt')
 final_source=final_source_gate(capture,proof);resource=resource_gate(capture,proof,pre_private,post_resource_zip)
 v=j(r);need(all(v[k]==x for k,x in {**final_source,**resource}.items()),'actual final-source/About-resource validation receipt drift');need(v['schema']=='sandium-current-java-independent-validation-v1' and all(v[k]==x for k,x in expected_identity.items()) and v['verified'] is True and v['actual_current_r8_root']==capture['actual_current_r8_root'] and v['cumulative_checkpoint_receipt_sha256']==cumulative_receipt_sha256 and v['java_capture_receipt_sha256']==capture_receipt_sha256 and v['current_dex_export_receipt_sha256']==sha(proof/'dex-export-receipt.json') and v['actual_prior_dex_equivalence_differences']==[] and v['actual_prior_jar_map_archive_inner_dex_and_tool_bytes_exact'] is True and v['actual_current_profile_regenerated'] is True and v['actual_independent_pre_sign_profile_sha256']==PROFILE==sha(validation_dir/'baseline.prof') and v['actual_pre_sign_roundtrip_sha256']==sha(validation_dir/'profile-roundtrip.json') and v['actual_roundtrip_coverage']==1.0 and v['actual_flags_lost']==0 and v['stock_signing_requires_original17_and_full_payload_gates'] is True and v['apk_produced'] is False and v['signing_attempted'] is False,'actual Java validator receipt/content/provenance mismatch')
 return v
