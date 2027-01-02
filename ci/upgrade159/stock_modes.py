"""Held traditional one-job-or-sliced Full / Fast / Restore controller.
No current workflow changes. Render exact input pins before publication.
"""
from pathlib import Path
import hashlib,json,os,re,runpy,shutil,stat,subprocess,sys,time,tempfile,zipfile
ROOT=Path(__file__).resolve().parents[2];HERE=ROOT/'ci/upgrade159';DATA=HERE/'stock-mode-data';DD=HERE/'spc-settings-signed-data';G=DD/'generic-current'
PARENT='5471a5dc20290d7edfd4771ab97970de0d451df8';TREE='aeec7709cd1ea652e1e5469fc098299b6dc83a82';PARENT_CONFIG='ad22e9f5db032005190f1332bea0ed4b1b355a28';PARENT_STOCK_DRIVER_BLOB='ba5bf4223119e507cb50cd6b8023e197bdd7ede3';PARENT_DRIVER='fe7de2c247190ef679b2841dd10ba5cb27327a8b25d4ed17702b86d98261142b'
CONFIG='92121da56aaa50b55c02f5a90d697a0d55014253';PINS={'ci/upgrade159/stock-mode-data/derive_full_ui_art.py': '02cc24bdccd43ab8118e8d2da04f89ba659ed550a5061285cd43d2544d1f471c', 'ci/upgrade159/stock-mode-data/current-home-fix.json': '20389df34d7a17bc01efd4af72ee1ba709b52027d996fc8962dd78dbc0326d7c', 'ci/upgrade159/stock-mode-data/replay_spc_source.py': '83cad883d9b9f6853823cd6c9a4223f782a4eaaff6d4c45d1504747bda200524', 'ci/upgrade159/stock-mode-data/derive_full_ui_wrapper.py': 'b97b2829e615adc6dbf74410fef4a44b1ca5a3477090f2438c1e404255e47780', 'ci/upgrade159/stock-mode-data/current-home-fix.patch': '96866474c79ea4b41715130e1cb56be1bf211af6a053c47b03a0ca134184475b', 'ci/upgrade159/stock-mode-data/seed-admission.json': '483c3cc8ab20694725966d0a0702e21f41b540cd5d2b44428626ec0d0e474df9', 'ci/upgrade159/stock-mode-data/delta-manifest.json': '368c015076530bd52e25d219043c8a4f84a94f547fe583195b841bc819e8caa6', 'ci/upgrade159/stock-mode-data/fast_delta.py': '2a4bd2e9ed1f724d534e0f866603ba40931330a60230eb9f5561ebc5594d121d', 'ci/upgrade159/stock-mode-data/alignment.patch': 'f993a05ed70f9474fedf6c04c37cfe488ef995d7e54c472647eb22846fa2facf', 'ci/upgrade159/stock-mode-data/spc-current-reviewed.js': 'a2bd35eb267094813e343db24d8d2d023b726d65d11656be08e0c2145788ff65', 'ci/upgrade159/stock-mode-data/home2194-artwork-clip.patch': '3caefe459b66ba04b6408d7511eb3c995b105f1575802b7197e8a03bdc961c6f', 'ci/upgrade159/stock-mode-data/help-frozen-direct.patch': 'add312352a2c050ab0f9386b0b7c02a602e4f1d4ff0f0d3b3281acb510a57a5a', 'ci/upgrade159/stock-mode-data/finger-list.patch': 'a2bcad0ce5f09074d196a1a9de5b99ed440dc7aef995ca1f48550287ac342dff', 'ci/upgrade159/stock-mode-data/home-all-scroll.patch': '4987a1757253ce5d7650e476beadbb3a6ec162e2154a2cab007e28aa5b07b22c', 'ci/upgrade159/stock-mode-data/home-artwork.patch': 'b0ebc669913eb821e1e0cf0febddab5625317169a9ee59374256af2b67108928', 'ci/upgrade159/stock-mode-data/smart-wordmarks.patch': 'b51c77d2801ac8868be83a69012a5bff472eb57cef731f916796c3ba6606a345', 'ci/upgrade159/stock-mode-data/full_product_delta.py': '1b6945b12e0b89013b0bb970738eb08c3e026b326996145fbf6e9a0c64668c9a', 'ci/upgrade159/stock-mode-data/home-fade-actual.patch': 'eb39ac3f6722151b4a757a90dc0f442e5cb50270fd39f5e08cb017a088830f1a', 'ci/upgrade159/stock-mode-data/green-sitewide-ui-status.patch': 'a315d44f682b434850041e6e65b76346b74aa8034fc74e5479c99998b5abd065', 'ci/upgrade159/stock-mode-data/home-art-actual.patch': 'b325fd801352bf5c000486e0b59c142260a24d9a8961c39d5e31d1217ff58595', 'ci/upgrade159/stock-mode-data/green-sitewide-core.patch': '1db42982daf1f25838da1492b3b4070b64e921dc0f760472a95d8e882cbd338d', 'ci/upgrade159/stock-mode-data/lens-coordinated-motion-green.patch': '51c1addce0c463bf5ef2e4b47feda649473796680ebcd5b3eb30314d5f67c264', 'ci/upgrade159/stock-mode-data/full-product-manifest.json': '616573fb21a4b01ed65cd9624aa801df6c7ab010ab32e2c8673a8b715d52651d'};DELTA=['A\tci/upgrade159/stock-mode-data/full-product-manifest.json', 'A\tci/upgrade159/stock-mode-data/full_product_delta.py', 'A\tci/upgrade159/stock-mode-data/green-sitewide-core.patch', 'A\tci/upgrade159/stock-mode-data/green-sitewide-ui-status.patch', 'A\tci/upgrade159/stock-mode-data/home-art-actual.patch', 'A\tci/upgrade159/stock-mode-data/home-fade-actual.patch', 'A\tci/upgrade159/stock-mode-data/lens-coordinated-motion-green.patch', 'M\t.circleci/config.yml', 'M\tci/upgrade159/stock-mode-data/spc-current-reviewed.js', 'M\tci/upgrade159/stock_modes.py'];SOURCE_SHA='efc2e38d53d15bedc828d04347b780ec4a8d202a8bda6ccdd97fa87817f3b007';SEED_INDEX_SHA='483c3cc8ab20694725966d0a0702e21f41b540cd5d2b44428626ec0d0e474df9';FULL_SOURCE_SHA='e657e0cc3fda2943c8eac9dd11a46656992acfb05f7d760214388c7065653e24'
SIGNER='32a2fc74d731105859e5a85df16d95f102d85b22099b8064c5d8915c61dad1e0';SOURCE_KEY='sandium-m159-source-v1-d5259508ce2741a8a95a777bc5322901f84ffbf2-0e761798912093dc26a1def5232b0d05ea8146ba'
BRANCH='experiment/sandium-m159-stock-full-fast-jan2';HANDOFF=ROOT/'.stock-slices';PUB=ROOT/'stock-apk-public';COMPLETE=ROOT/'.stock-completed';START=ROOT/'.stock-job-start';MAX=58*60;ARCHIVE=12*60;SEED_RESERVE=19*60;SEED_MIN=15*60;LAST=4
def need(ok,msg):
 if not ok:raise ValueError(msg)
def sha(p):
 p=Path(p);need(p.is_file() and not p.is_symlink(),'expected regular file '+str(p.name))
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def j(p):return json.loads(Path(p).read_bytes())
def write(p,v):p=Path(p);need(not p.exists() and not p.is_symlink(),'stale receipt');p.write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def canonical(v):return hashlib.sha256((json.dumps(v,sort_keys=True,indent=2)+'\n').encode()).hexdigest()
def git(*a):return subprocess.check_output(['git','-C',str(ROOT),*a],text=True,timeout=60).strip()
def envmode():
 mode=os.environ['M159_MODE'];n=int(os.environ['M159_SLICE']);num=os.environ['M159_PIPELINE'];h=os.environ['CIRCLE_SHA1'];pid=os.environ['M159_PIPELINE_ID'];wf=os.environ['CIRCLE_WORKFLOW_ID']
 need(mode in ('fast','full','restore') and 1<=n<=LAST and (mode=='full' or n==1) and re.fullmatch('[1-9][0-9]*',num),'wrong mode/slice')
 return mode,n,num,h,pid,wf
def gate():
 need(CONFIG and PINS and DELTA and SOURCE_SHA,'HOLD unrendered exact current product source/config')
 mode,n,num,h,pid,wf=envmode();need(os.environ['CIRCLE_BRANCH']==BRANCH and os.environ['CIRCLE_PROJECT_REPONAME']=='Sandium-2' and git('rev-parse','HEAD')==h and git('rev-list','--parents','-n','1',h).split()==[h,PARENT] and git('rev-parse',PARENT+'^{tree}')==TREE and git('rev-parse',PARENT+':.circleci/config.yml')==PARENT_CONFIG and git('rev-parse',PARENT+':ci/upgrade159/stock_modes.py')==PARENT_STOCK_DRIVER_BLOB and git('rev-parse',h+':.circleci/config.yml')==CONFIG and set(git('diff','--name-status','--no-renames',PARENT,h).splitlines())==set(DELTA),'wrong exact reviewed stock-mode checkout/config')
 need(sha(HERE/'spc_settings_combined_signed.py')==PARENT_DRIVER,'wrong reviewed source/tool driver')
 for n0,s in PINS.items():need(sha(ROOT/n0)==s,'wrong exact current reviewed input '+n0)
 need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'release credentials prohibited')
 need(mode=='full','one-off explicit Full product commit; do not start Fast here')
 if mode!='full':
  need(SEED_INDEX_SHA and sha(DATA/'seed-admission.json')==SEED_INDEX_SHA,'HOLD no actual completed current seed')
  ix=j(DATA/'seed-admission.json');need(ix['actual_cache_save_verified'] is True and ix['physical_key']==os.environ['M159_SEED_KEY'],'wrong independently admitted actual seed key')
 return mode,n,num,h,pid,wf
def identity(n):
 mode,_,num,h,pid,wf=envmode();return {'checkout':h,'pipeline':num,'pipeline_id':pid,'workflow':wf,'slice':n,'config_blob':CONFIG,'source_sha256':FULL_SOURCE_SHA,'args_sha256':'a507108637e45b5ca1043ba7b006b6f332e5c13ecc60065067c8ed351765d640'}
def halt():subprocess.run(['circleci-agent','step','halt'],check=True)
def deadline():return time.monotonic()+MAX-(time.time()-int(START.read_text()))
def load_runtime():
 sys.path[:0]=[str(HERE),str(ROOT/'tools'),str(ROOT/'ci/experiments/raws-1538-ubo-apk')]
 d=runpy.run_path(str(HERE/'spc_settings_combined_signed.py'));b=d['b'];f=d['f'];m=runpy.run_path(str(G/'native_checkpoint_workspace.py'));cp,codec=m['stock_codec'](ROOT)
 return d,b,f,m,codec
def prepare_source(d,b,f):
 """Exact source-only original #2046 replay, never import old compiled output."""
 from ci_remote import bootstrap_depot,run_logged,configure
 from ci_compile import install_host_and_hooks
 oldpath=HERE/'reconstruct_full_backup.py';need(sha(oldpath)=='cef619f11adebe681ca21f22f1600869fb20242b2362ae947829e9637ddfe970','wrong original source restore helper');old=runpy.run_path(str(oldpath));old['fetch_original']();original=old['ORIGINAL'];a=b.js(HERE/'full_admission.json')
 f.trusted_source(a);f.ART.mkdir(parents=True,exist_ok=False)
 overlay=f.ART/'admitted-overlay.zip';f.download_overlay(a,overlay);rows=f.apply_reviewed_overlay(f.SRC,overlay,a);overlay.unlink()
 for fn in (f.apply_m159_compat_fixes,f.apply_m159_base64_compat,f.apply_m159_style_compat,f.apply_m159_omnibox_scrim_compat,f.apply_m159_extensions_menu_compat,f.apply_m159_sequence_token_compat,f.apply_m159_sheet_back_compat,f.apply_m159_client_hint_map_compat):rows=fn(f.SRC,rows,a,f.ART)
 (f.ART/'admitted-overlay-postimages.json').write_text(json.dumps(rows,separators=(',',':'))+'\n');need(sha(f.ART/'admitted-overlay-postimages.json')==sha(original/'admitted-overlay-postimages.json'),'original exact source replay drift')
 for n in b.PROOF_FILES:
  if n.startswith('m159-') and (f.ART/n).is_file():need(sha(f.ART/n)==sha(original/n),'original compatibility source drift '+n)
 args=(ROOT/'ci/args.gn').read_bytes().rstrip(b'\n')+b'\n\n'+(ROOT/'ci/experiments/raws-1538-ubo-apk/args.gn.fragment').read_bytes();need(f.digest(args)==a['args_sha256'] and not f.OUT.exists(),'wrong pristine source output args');f.OUT.mkdir(parents=True);(f.OUT/'args.gn').write_bytes(args)
 env={k:v for k,v in os.environ.items() if k=='BUILDBUDDY_API_KEY' or not any(x in k.upper() for x in ('TOKEN','PASSWORD','SECRET','API_KEY','CREDENTIAL','AUTH','KEYSTORE','SIGNING','SSH_'))};env.update(PATH=str(f.DEPOT)+os.pathsep+env['PATH'],DEPOT_TOOLS_UPDATE='0')
 install_host_and_hooks(1,env,f.ART);env=bootstrap_depot(f.DEPOT,f.DEPOT_PIN,env,f.ART,1);f.verify_overlay_postimages(f.SRC,rows)
 about=a['about_stage'];run_logged([sys.executable,str(f.safe_path(ROOT,about['path'])),'--source',str(f.SRC),'--pipeline-number','2046','--admission',str(HERE/'full_admission.json')],f.ART/'about-stage.log',phase='stock-source-baseline-about',cwd=f.SRC,env=env,check=True)
 f.verify_clang_package(f.SRC/'third_party/llvm-build/Release+Asserts');env=old['configured_source'](env)
 run_logged([sys.executable,str(HERE/'stage_public_arm64_orderfile_m159.py'),str(f.SRC)],f.ART/'orderfile.log',phase='stock-source-orderfile',cwd=f.SRC,env=env,check=True)
 stage=a['art']['stage'];run_logged([sys.executable,str(f.safe_path(ROOT,stage['path'])),'--source',str(f.SRC),'--admission',str(HERE/'full_admission.json')],f.ART/'art-stage.log',phase='stock-source-baseline-art',cwd=f.SRC,env=env,check=True)
 b.check_postimages(f.SRC,original)
 replay=runpy.run_path(str(DATA/'replay_spc_source.py'));inv,_=replay['replay_current_source_only'](f.SRC,original,d)
 inv,_=runpy.run_path(str(DD/'combined-full-ui/apply_full_ui.py'))['apply'](f.SRC,inv,DD,b,d['exact_patch'])
 fix=j(DATA/'current-home-fix.json');rows={q['path']:q for q in fix['paths']};need(sha(DATA/'current-home-fix.patch')==fix['relative_patch_sha256'] and len(rows)==3,'wrong exact reviewed Java compiler fix')
 before={k:(h,m) for k,h,m in inv}
 for k,r in rows.items():
  p=b.safe(f.SRC,k);need(before[k]==(r['pre_sha256'],r['mode']) and sha(p)==r['pre_sha256'] and stat.S_IMODE(p.stat().st_mode)==r['mode'],'wrong current Java compiler fix preimage '+k)
 d['exact_patch'](f.SRC,DATA/'current-home-fix.patch')
 for k,r in rows.items():
  p=b.safe(f.SRC,k);need(sha(p)==r['post_sha256'],'wrong exact Java compiler fix postimage '+k);p.chmod(r['mode'])
 inv=[[k,rows[k]['post_sha256'] if k in rows else h,m] for k,h,m in inv];need(canonical(inv)==SOURCE_SHA,'wrong exact current product source')
 need(envmode()[0]=='full','one-off explicit Full product commit only')
 full=runpy.run_path(str(DATA/'full_product_delta.py'));inv,changed=full['apply'](f.SRC,inv,DATA,DATA/'full-product-manifest.json',d['exact_patch'],f.ART/'full-product-admission-receipt.json');need(canonical(inv)==FULL_SOURCE_SHA,'wrong reviewed full resulting source inventory')
 env,remote=configure(f.SRC,f.DEPOT,env);need(remote=={'address':'remote.buildbuddy.io:443','instance':'default','worker_image':d['WORKER_IMAGE'],'limits':'local=8,remote=80','strict_remote':True},'wrong stock remote setup')
 return a,env,args,inv
def state_receipt(folder,n,codec):
 r=codec['receipt_at'](folder,identity(n));s=j(folder/'state.json') if r['status']!='done' else None
 if s is not None:
  need(r['state_sha256']==sha(folder/'state.json') and s['source_mtime_sha256']==sha(folder/'source-mtime-proof.json'),'private checkpoint state/metadata drift')
  for name,h in s['profile_pins'].items():need(sha(folder/'profile'/name)==h,'private current profile drift')
 return r,s
def stage_about_profile(d,b,f,inv,a,profile,num):
 s=runpy.run_path(str(DD/'master_signed_stage.py'));rows,_=s['stage_art_about'](f.SRC,inv,profile,a,ROOT,num,b);s['verify_inventory'](f.SRC,rows,b);return rows
def gn_and_sign_graph(d,b,f,a,env,report,final=False):
 from ci_remote import run_logged
 name='stock-final-gn.log' if final else 'stock-gn.log';run_logged([str(f.DEPOT/'gn'),'gen',str(f.OUT),'--fail-on-unused-args'],report/name,phase='stock-gn',cwd=f.SRC,env=env,check=True)
 if final:
  sg=a['signing_graph_verifier'];p=f.safe_path(ROOT,sg['path']);need(sha(p)==sg['sha256']==f.SIGNING_GRAPH_SHA,'wrong stock signing graph verifier')
  run_logged([sys.executable,str(p),'--source',str(f.SRC),'--out',str(f.OUT),'--gn',str(f.DEPOT/'gn'),'--report',str(report/'stock-signing-graph.json')],report/'signing-graph.log',phase='stock-signing-graph',cwd=f.SRC,env=env,check=True)
  run_logged([sys.executable,str(HERE/'stage_public_arm64_orderfile_m159.py'),str(f.SRC),'--verify-gn',str(f.DEPOT/'gn'),'--out',str(f.OUT)],report/'orderfile-gn.log',phase='stock-orderfile',cwd=f.SRC,env=env,check=True)
def compile_target(f,env,report,target,phase,seconds,extra_targets=()):
 from ci_remote import remote_command,run_logged,audit
 need(seconds>=120,'insufficient stock compile budget');log=report/(phase+'.log');metrics=report/(phase+'.jsonl')
 r=run_logged(remote_command(f.OUT,str(metrics),target,min(2400,int(seconds)),m159_extended=True)+list(extra_targets),log,phase=phase,cwd=f.SRC,env=env)
 if r.returncode==124:
  m=re.findall(r'Build Failure: \d+ done, (\d+) failed, (\d+) remaining',log.read_text());need(m and m[-1][0]=='0' and int(m[-1][1])>0,'not a clean bounded compiler interruption');return False
 r.check_returncode();write(report/(phase+'-audit.json'),audit(metrics,require_fresh=False));return True
def prepare_current_profile(d,b,f,a,env,report,inv):
 import export_m159_dex as exporter
 graph=exporter.resolve_graph(f.SRC,f.OUT,f.DEPOT);write(report/'dex-graph.json',graph)
 dexproof=d['export_final_dex'](f.SRC,f.OUT,graph,exporter,env,os.environ['CIRCLE_SHA1'],canonical(inv),d['rr'].APK_SHA);write(report/'dex-export-receipt.json',dexproof)
 write(report/'full-ui-dex-admission.json',{'schema':'sandium-stock-current-dex-admission-v1','checkout':os.environ['CIRCLE_SHA1'],'actual_stock_r8_compiler_success_verified':True,'source_inventory_sha256':canonical(inv),'dex_sha256':dexproof['dex_sha256'],'dex_export_receipt_sha256':sha(report/'dex-export-receipt.json'),'apk_produced':False,'signing_attempted':False})
 art=HERE/'stock-current-art';runpy.run_path(str(DATA/'derive_full_ui_wrapper.py'))['derive_current'](src=f.SRC,root=ROOT,here=HERE,report=report,data=DD,current=art,b=b,env=env);return art
def archive_current(d,b,f,m,codec,report,folder,n,rows,phase,profile,until,final=False):
 # Old stock transport: SHA,size, identity, stock tar containment only.
 # Preserve exact known source mtimes and genuine current profile source bytes.
 need(time.monotonic()+11*60<until,'insufficient actual stock archive/upload reserve');need(not folder.exists(),'stale stock checkpoint');finalrows=canonical(rows)
 mt=m['source_mtime_capture'](f.SRC,rows,expected_source_sha256=finalrows);temp=report/'transport';temp.mkdir();write(temp/'source-mtime-proof.json',mt)
 if profile is not None:
  names={'equivalence-report.json','derived-profile.txt','derived-exact-dex.json','profgen-final.json','profile-roundtrip.json','baseline.prof','dex-receipt.json','audit.tsv'};need({p.name for p in profile.iterdir()}==names,'wrong current ART profile roster');shutil.copytree(profile,temp/'profile');pins={x:sha(temp/'profile'/x) for x in sorted(names)}
 else:pins={}
 extra={}
 if phase=='r8-ready':
  q=report/'r8-ready.json';need(q.is_file(),'missing genuine current R8 completion evidence');shutil.copyfile(q,temp/q.name);extra['r8_ready_sha256']=sha(q)
 write(temp/'state.json',{'phase':phase,'source_inventory_sha256':finalrows,'source_mtime_sha256':sha(temp/'source-mtime-proof.json'),'profile_pins':pins,'actual_source_sha256':FULL_SOURCE_SHA,**extra})
 # Reuse exact successful historical diagnostic scope, only in the archive
 # case; no whole output manifest or file rehash pass.
 links,aliases=m['diagnostic_admission'](f.OUT,f.WORK,b,codec,f.DEPOT/'ninja',temp,{'libchrome.so','apks/ChromePublic.apk'},until-4*60)
 need(all(Path(x['target']).parts[0] in ('src','depot_tools') for x in links),'archive link target outside actual checkout')
 ident={**identity(n),'state_sha256':sha(temp/'state.json')}
 if final:
  c=j(PUB/'apk-receipt.json');ident.update(apk_sha256=c['apk_sha256'],apk_receipt_sha256=sha(PUB/'apk-receipt.json'),original_signer=SIGNER,completed_verified_seed=True,physical_key=physical_key())
 free=shutil.disk_usage(folder.parent if folder.parent.exists() else ROOT).free;cap=min(12*1024**3,free-2*1024**3);need(free>=8*1024**3 and cap>0,'stock archive disk reserve')
 code="import sys,resource,json,runpy;from pathlib import Path;cap=int(sys.argv[6]);resource.setrlimit(resource.RLIMIT_FSIZE,(cap,cap));runpy.run_path(sys.argv[1])['save'](Path(sys.argv[2]),Path(sys.argv[3]),json.loads(sys.argv[4]),sys.argv[5],Path(sys.argv[7]))"
 subprocess.run([sys.executable,'-c',code,str(ROOT/m['TRANSPORT_PATH']),str(f.OUT),str(folder),json.dumps(ident),'compiled_apk' if final else 'slice_expired',str(cap),str(f.WORK)],check=True,timeout=max(1,int(until-time.monotonic()-4*60)))
 for name in ('state.json','source-mtime-proof.json','profile','r8-ready.json'):
  q=temp/name
  if q.is_dir():shutil.copytree(q,folder/name)
  elif q.is_file():shutil.copyfile(q,folder/name)
 r=j(folder/'receipt.json');need(r['state_sha256']==sha(folder/'state.json') and r['checkout_links']==links and (folder/'output.tar.zst').stat().st_size==r['bytes']<=cap and time.monotonic()+4*60<until,'old stock archive or upload deadline invalid')
def ix_key():return j(DATA/'seed-admission.json')['physical_key']
def physical_key():
 mode,n,num,h,pid,wf=envmode();job=os.environ['CIRCLE_BUILD_NUM'];need(re.fullmatch('[1-9][0-9]*',job),'wrong actual job');return 'sandium-m159-compiled-v2-d5259508ce2741a8a95a777bc5322901f84ffbf2-'+h+'-'+pid+'-'+job+'-end'
def apk_gate(f,b,a,env,apk,report,num,profile):
 # Standard current APK integrity only: no historical APK path/resource/feature counts.
 expected=j(profile/'dex-receipt.json')['dex_sha256'];need(expected and all(re.fullmatch(r'classes(?:[2-9]|[1-9][0-9]+)?\.dex',n) for n in expected),'wrong actual current DEX receipt')
 with zipfile.ZipFile(apk) as z:
  names=z.namelist();need(len(names)==len(set(names)) and z.testzip() is None and 'AndroidManifest.xml' in names,'invalid current APK ZIP');need({n.split('/')[1] for n in names if n.startswith('lib/') and n.endswith('.so')}=={'arm64-v8a'},'wrong current APK ABI')
  actual={n:hashlib.sha256(z.read(n)).hexdigest() for n in names if re.fullmatch(r'classes(?:[2-9]|[1-9][0-9]+)?\.dex',n)}
  need(actual==expected and hashlib.sha256(z.read('assets/art-profile/baseline.prof')).hexdigest()==sha(profile/'baseline.prof') and hashlib.sha256(z.read('lib/arm64-v8a/libchrome.so')).hexdigest()==sha(f.OUT/'libchrome.so'),'actual current APK DEX/native/ART integrity')
 sdk=f.SRC/'third_party/android_sdk/public/build-tools/37.0.0';badging=subprocess.check_output([str(sdk/'aapt2'),'dump','badging',str(apk)],env=env,text=True,timeout=120);q=re.search(r"^package: name='([^']+)' versionCode='([^']+)' versionName='([^']+)'",badging,re.M);need(q and q.groups()==(f.PACKAGE,str(a['version_code']),'159.0.8154.113'),'wrong actual current stock package/version')
 # Exact original structured ApkVerifier: one existing test signer, no rotation.
 old=HERE/'reconstruct_full_backup.py';need(sha(old)=='cef619f11adebe681ca21f22f1600869fb20242b2362ae947829e9637ddfe970','wrong existing structured signer verifier')
 with tempfile.TemporaryDirectory(prefix='stock-signer-') as t:
  java=Path(t)/'VerifyM159Signer.java';java.write_text(runpy.run_path(str(old))['JAVA_SOURCE'],encoding='ascii');subprocess.run([str(f.SRC/'third_party/jdk/current/bin/java'),'--class-path',str(sdk/'lib/apksigner.jar'),str(java),str(apk),SIGNER],env=env,check=True,timeout=120)
 about=a['about_binary_verifier'];p=f.safe_path(ROOT,about['path']);need(sha(p)==about['sha256']==f.ABOUT_VERIFIER_SHA,'wrong existing compiled About verifier');subprocess.run([sys.executable,str(p),'--apk',str(apk),'--pipeline-number',str(num)],env=env,check=True,timeout=120)
 return {'schema':'sandium-stock-standard-signed-apk-v1','checkout':os.environ['CIRCLE_SHA1'],'pipeline_number':int(num),'apk_sha256':sha(apk),'apk_bytes':apk.stat().st_size,'apk_signer_sha256':SIGNER,'apk_signature_verified':True,'package':q[1],'version_code':q[2],'version':q[3],'abi':['arm64-v8a'],'zip_crc_verified':True,'actual_current_dex_native_art_and_about_verified':True,'runtime_verified':False,'historical_apk_path_comparison':False}
def seed_restore(d,b,f,m,codec,a,env,args,inv,report):
 ix=j(DATA/'seed-admission.json');r=j(COMPLETE/'receipt.json');s=j(COMPLETE/'state.json');need(sha(COMPLETE/'receipt.json')==ix['actual_receipt_sha256'] and ix['actual_cache_save_verified'] is True and r['status']=='compiled_apk' and r['completed_verified_seed'] is True and r['original_signer']==SIGNER and r['source_sha256']==SOURCE_SHA and r['state_sha256']==sha(COMPLETE/'state.json') and r['apk_sha256']==ix['apk_sha256'] and r['checkout']==ix['actual_producer_checkout'] and r['pipeline_id']==ix['actual_producer_pipeline_id'] and r['workflow']==ix['actual_producer_workflow'] and r['sha256']==ix['archive_sha256'] and r['bytes']==ix['archive_bytes'],'actual current seed physical identity/receipt mismatch')
 # A renewal may carry identical archive+receipt bytes; independently pinned
 # index binds the actual saved generation, and this exact original receipt.
 need(r['physical_key']==ix['physical_key'] or (ix.get('renewal_receipt_sha256') and sha(COMPLETE/'renewal.json')==ix['renewal_receipt_sha256'] and j(COMPLETE/'renewal.json')['physical_key']==ix['physical_key'] and j(COMPLETE/'renewal.json')['original_receipt_sha256']==sha(COMPLETE/'receipt.json') and ix['actual_renewal_cache_save_verified'] is True and ix['independent_readback_completed'] is True and j(COMPLETE/'renewal.json')['actual_unchanged_targets_zero_actions'] is True and j(COMPLETE/'renewal.json')['no_compile_or_sign'] is True and j(COMPLETE/'renewal.json')['archive_sha256']==r['sha256'] and j(COMPLETE/'renewal.json')['apk_sha256']==r['apk_sha256']),'wrong exact current physical seed')
 profile=COMPLETE/'profile';need(all(sha(profile/n)==h for n,h in s['profile_pins'].items()),'actual current seed ART source drift');rows=stage_about_profile(d,b,f,inv,a,profile,r['pipeline']);need(canonical(rows)==s['source_inventory_sha256'] and s['source_mtime_sha256']==sha(COMPLETE/'source-mtime-proof.json'),'actual current seed source metadata drift')
 m['source_mtime_restore'](f.SRC,rows,j(COMPLETE/'source-mtime-proof.json'),expected_source_sha256=canonical(rows));codec['restore'](f.OUT,COMPLETE,r,args,f.WORK)
 apk=f.OUT/'apks/ChromePublic.apk';actual=apk_gate(f,b,a,env,apk,report,r['pipeline'],profile);need(actual['apk_sha256']==r['apk_sha256'],'actual restored prior signed APK identity drift')
 import export_m159_dex as exporter
 graph=exporter.resolve_graph(f.SRC,f.OUT,f.DEPOT);d['full_offline_zero'](f.SRC,f.OUT,['libchrome.so',graph['compile_target'],'chrome_public_apk'],report,b)
 return r,profile,rows
def run():
 mode,n,num,h,pid,wf=envmode();end=deadline();d,b,f,m,codec=load_runtime();report=d['REPORT'];report.mkdir(parents=True,exist_ok=False);PUB.mkdir(exist_ok=False);a,env,args,inv=prepare_source(d,b,f);profile=None;phase='r8';rows=inv
 if mode=='full' and n>1:
  old=HANDOFF/f'stage-{n-1}';r,s=state_receipt(old,n-1,codec);need(r['status']=='slice_expired' and s['actual_source_sha256']==FULL_SOURCE_SHA,'wrong actual prior stock partial')
  phase=s['phase'];need(phase in ('r8','r8-ready','apk'),'wrong partial phase')
  if phase=='apk':profile=old/'profile';rows=stage_about_profile(d,b,f,inv,a,profile,num)
  need(canonical(rows)==s['source_inventory_sha256'],'current exact source replay drift');m['source_mtime_restore'](f.SRC,rows,j(old/'source-mtime-proof.json'),expected_source_sha256=canonical(rows));codec['restore'](f.OUT,old,r,args,f.WORK)
  # Stock codec just verified exact archive SHA/size and successfully extracted.
  # Delete only this consumed LOCAL download; original remote workflow layer is unchanged.
  consumed=old/'output.tar.zst';need(consumed.is_file() and not consumed.is_symlink() and consumed.stat().st_size==r['bytes'],'wrong consumed local archive');consumed.unlink()
  if phase=='r8-ready':
   need(s['r8_ready_sha256']==sha(old/'r8-ready.json'),'actual retained current R8 evidence drift');shutil.copyfile(old/'r8-ready.json',report/'r8-ready.json')
 elif mode in ('fast','restore'):
  r,profile,rows=seed_restore(d,b,f,m,codec,a,env,args,inv,report)
  if mode=='fast':
   consumed=COMPLETE/'output.tar.zst';need(consumed.is_file() and not consumed.is_symlink() and consumed.stat().st_size==r['bytes'],'wrong consumed local seed archive');consumed.unlink()
  if mode=='restore':
   # Same actual immutable bytes, explicit new-generation proof; no compilation.
   p=COMPLETE/'renewal.json';p.unlink(missing_ok=True);write(p,{'schema':'sandium-stock-cache-renewal-v1','physical_key':physical_key(),'original_receipt_sha256':sha(COMPLETE/'receipt.json'),'archive_sha256':r['sha256'],'archive_bytes':r['bytes'],'apk_sha256':r['apk_sha256'],'actual_stock_signer_verified':SIGNER,'actual_final_source_inventory_sha256':canonical(rows),'actual_unchanged_targets_zero_actions':j(report/'full-refresh-complete-offline.json')['no_actions'] is True,'offline_zero_action_receipt_sha256':sha(report/'full-refresh-complete-offline.json'),'actual_original_seed_physical_key':ix_key(),'no_compile_or_sign':True});write(PUB/'renewal.json',j(p));return
  # Actual verified immutable current seed restored, no stale output transplant.
  fast_delta=runpy.run_path(str(DATA/'fast_delta.py'));before_native=fast_delta['initial_native_state'](d,b,f.SRC,f.OUT,env,report);rows,delta=fast_delta['apply'](f.SRC,rows,DATA,b,d['exact_patch'],report)
  # Numbered About change remains the ordinary stock pipeline label.
  apk=f.OUT/'apks/ChromePublic.apk';apk.unlink();about=runpy.run_path(str(f.safe_path(ROOT,a['about_stage']['path'])));n0='chrome/android/java/res/xml/about_chrome_preferences.xml';p=f.SRC/n0;base=about['verify'](p.read_bytes(),r['pipeline']);raw=base.replace(about['ANCHOR'],about['entry'](num)+about['ANCHOR'],1);need(about['verify'](raw,num)==base,'numbered About inverse');p.write_bytes(raw);rows=[[k,sha(p) if k==n0 else v,md] for k,v,md in rows];phase='apk'
 if mode=='fast':
  # Exact current changes from actual readback; normal Siso compiles affected
  # source owners and dependent targets in this one worker (no archive).
  gn_and_sign_graph(d,b,f,a,env,report,final=False)
  import export_m159_dex as exporter
  live=exporter.resolve_graph(f.SRC,f.OUT,f.DEPOT);target='libchrome.so' if delta['renderer_js_body_changed'] else live['compile_target'];extra=[live['compile_target']] if delta['renderer_js_body_changed'] and delta['java_or_resource_changed'] else []
  budget=end-time.monotonic()-(12*60 if delta['java_or_resource_changed'] else 6*60)
  need(compile_target(f,env,report,target,'fast-current-affected',budget,extra_targets=extra),'actual Fast affected compiler slice incomplete; no automatic Full')
  fast_delta['verify_current_native'](d,b,f.SRC,f.OUT,env,report,before_native,delta['renderer_js_body_changed'],report/'fast-current-affected.jsonl')
  if delta['java_or_resource_changed']:
   current=prepare_current_profile(d,b,f,a,env,report,rows);rows=fast_delta['replace_current_art'](f.SRC,rows,profile,current,b);profile=current
  gn_and_sign_graph(d,b,f,a,env,report,final=True)
 else:gn_and_sign_graph(d,b,f,a,env,report,final=phase=='apk')
 if phase in ('r8','r8-ready'):
  import export_m159_dex as exporter
  g=exporter.resolve_graph(f.SRC,f.OUT,f.DEPOT);reserve=ARCHIVE if n<LAST else 10*60
  if phase=='r8':
   if not compile_target(f,env,report,g['compile_target'],'stock-r8',end-time.monotonic()-reserve):
    need(n<LAST,'last stock Full slice incomplete');archive_current(d,b,f,m,codec,report,HANDOFF/f'stage-{n}',n,rows,phase,profile,end);write(PUB/'partial.json',{'phase':phase,'actual_clean_timeout':True,'apk_produced':False});return
   files={x.removeprefix('//out/'+f.OUT.name+'/'):sha(f.OUT/x.removeprefix('//out/'+f.OUT.name+'/')) for x in g['outputs']};need(len(files)==6,'actual R8 output roster');write(report/'r8-ready.json',{'graph_sha256':canonical(g),'actual_output_sha256':files,'actual_stock_r8_success_metrics_sha256':sha(report/'stock-r8.jsonl')});phase='r8-ready'
  else:
   q=j(report/'r8-ready.json');need(q['graph_sha256']==canonical(g) and all(sha(f.OUT/k)==h for k,h in q['actual_output_sha256'].items()) and len(q['actual_output_sha256'])==6,'actual retained current stock R8 bytes/graph drift')
  if end-time.monotonic()<ARCHIVE+11*60 and n<LAST:
   archive_current(d,b,f,m,codec,report,HANDOFF/f'stage-{n}',n,rows,phase,profile,end);write(PUB/'partial.json',{'phase':phase,'actual_r8_target_complete':True,'apk_produced':False});return
  profile=prepare_current_profile(d,b,f,a,env,report,inv);rows=stage_about_profile(d,b,f,inv,a,profile,num);phase='apk';gn_and_sign_graph(d,b,f,a,env,report,final=True)
 reserve=SEED_RESERVE if mode=='full' and n<LAST else 4*60
 if end-time.monotonic()-reserve<120 and mode=='full' and n<LAST:
  archive_current(d,b,f,m,codec,report,HANDOFF/f'stage-{n}',n,rows,phase,profile,end);write(PUB/'partial.json',{'phase':phase,'actual_current_profile_prepared':True,'apk_produced':False});return
 if not compile_target(f,env,report,'chrome_public_apk','stock-apk',end-time.monotonic()-reserve):
  need(mode=='full' and n<LAST,'Fast/last Full bounded stock compiler incomplete');archive_current(d,b,f,m,codec,report,HANDOFF/f'stage-{n}',n,rows,phase,profile,end);write(PUB/'partial.json',{'phase':phase,'actual_clean_timeout':True,'apk_produced':False});return
 apk=f.OUT/'apks/ChromePublic.apk';r=apk_gate(f,b,a,env,apk,report,num,profile)
 dest=PUB/f'Sandium-{num}.apk';shutil.copyfile(apk,dest);need(sha(dest)==r['apk_sha256'],'current artifact copy integrity');write(PUB/'apk-receipt.json',r)
 if mode=='full':codec['save'](f.OUT,HANDOFF/f'stage-{n}',{**identity(n),'apk_sha256':r['apk_sha256']},'done',f.WORK)
 # Small same-job source proof for optional completed save only.
 write(report/'final-source.json',rows);write(report/'profile-location.json',{'path':str(profile)})
def save_completed():
 mode,n,num,h,pid,wf=envmode();need(mode=='full','only explicit stock Full can create seed');end=deadline();need((PUB/'apk-receipt.json').is_file() and time.monotonic()+SEED_MIN<end,'APK already published; optional completed seed budget unavailable');d,b,f,m,codec=load_runtime();rows=j(d['REPORT']/'final-source.json');profile=Path(j(d['REPORT']/'profile-location.json')['path']);archive_current(d,b,f,m,codec,d['REPORT'],COMPLETE,n,rows,'apk',profile,end,final=True)
def main():
 mode,n,num,h,pid,wf=gate();cmd=sys.argv[1:];need(len(cmd)==1,'wrong stock mode command')
 if cmd==['preflight']:
  # Redundant exact local admin-only guard if the VCS skip tag was ignored.
  if mode=='fast' and git('log','-1','--format=%s')=='Pin verified M159 Fast seed [skip ci]':halt();return
  START.write_text(str(int(time.time()))+'\n');return
 if cmd==['skip-if-done']:
  _,_,_,_,c=load_runtime()
  for i in range(1,n):
   p=HANDOFF/f'stage-{i}'
   if (p/'receipt.json').is_file() and c['receipt_at'](p,identity(i))['status']=='done':halt();return
  return
 if cmd==['run']:run();return
 if cmd==['save-completed']:save_completed();return
 raise ValueError('wrong stock mode command')
if __name__=='__main__':main()
