"""Receipt-fed UI 29+14 on a genuine current SPC compiled seed.
Do not use before actual completed producer/readback admission.
"""
from pathlib import Path
import hashlib,json,stat,re
PRE_SPC='f7155829a03cdc366d46ded06e8f10e9e3d953fb9308835c533b5e9bfd51134a'
SOURCE_29_MANIFEST='89d0c4793d8c2c46856106071c001100f6bc1bd6b1bc04da6d373b3da1f6c3c7'
SOURCE_29_PATCH='22477a864d6a1e52380c23badd2f2e98de914152bff78a263ba386c3f78e819f'
SOURCE_14_MANIFEST='83f7c7cffd4c9d40c903d08d1a9bf6e59387cbfd54b0b2fdf91ecba3992c15ba'
SOURCE_14_PATCH='1766da81c0057ea862edafc9e4725365cc716e519ab6c4fae511082b184c8411'
SIGNER='32a2fc74d731105859e5a85df16d95f102d85b22099b8064c5d8915c61dad1e0'
def need(v,m):
 if not v:raise ValueError(m)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def j(p):return json.loads(Path(p).read_bytes())
def write(p,v):
 p=Path(p);need(not p.exists(),'stale combined receipt');p.write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def verify_seed_pin(seed,readback,actual_checkpoint_receipt_sha256,actual_readback_receipt_sha256):
 """Real downloaded and independently verified producer/readback receipts only.
 Actual keys are not guessed; caller pins exact registered immutable artifacts."""
 seed=Path(seed);readback=Path(readback);need(re.fullmatch('[0-9a-f]{64}',actual_checkpoint_receipt_sha256) and sha(seed)==actual_checkpoint_receipt_sha256 and sha(readback)==actual_readback_receipt_sha256,'actual seed/readback pin drift')
 s=j(seed);r=j(readback)
 need(s['schema']=='sandium-stock-full-refresh-state-v1' and s['phase']=='compiled_apk' and s['completed_verified_seed'] is True and s['signature_verified_before_completed_seed'] is True and s['source_sha256']==PRE_SPC and r['schema']=='sandium-completed-full-generation-fresh-readback-v1' and r['actual_checkout']==s['checkout'] and r['actual_pipeline_id']==s['pipeline_id'] and r['actual_physical_key']==s['physical_completed_cache_key'] and r['actual_producer_receipt_sha256']==actual_checkpoint_receipt_sha256 and r['actual_output_manifest_sha256']==s['output_tree_manifest_sha256'] and r['actual_archive_sha256']==s['archive_sha256'] and r['actual_final_source_inventory_sha256']==s['final_source_inventory_sha256'] and r['actual_apk_sha256']==s['apk_sha256'] and r['actual_original_signer_verified']==SIGNER and r['independent_full_tree_readback_verified'] is True and r['unchanged_target_zero_actions_verified'] is True and r['compile_attempted'] is False and r['signing_attempted'] is False,'actual completed SPC checkpoint lacks independent readback/stock signature/zero-action proof')
 return s,r
def load_ui(oldmanifest,oldpatch,newmanifest,newpatch):
 need(sha(oldmanifest)==SOURCE_29_MANIFEST and sha(oldpatch)==SOURCE_29_PATCH and sha(newmanifest)==SOURCE_14_MANIFEST and sha(newpatch)==SOURCE_14_PATCH,'wrong frozen UI source inputs')
 a=j(oldmanifest)['files'];b=j(newmanifest)['files']
 need(len(a)==29 and len(b)==15 and all(n.endswith(('.java','.xml')) and Path(n).as_posix()==n and '..' not in Path(n).parts and not Path(n).is_absolute() for n in set(a)|set(b)),'wrong exact existing UI lane scope')
 return a,b
def plan_roster(base,layers):
 """Ordered source identity transformation only, no physical mutation."""
 rows=list(base);table={n:(h,mode) for n,h,mode in rows};need(len(rows)==len(table),'source roster duplicate')
 for changes in layers:
  for n,r in changes.items():
   need(table.get(n)==(r['pre_sha256'],r['mode']),'exact SPC-to-UI successive preimage drift '+n)
  table.update({n:(r['post_sha256'],r['mode']) for n,r in changes.items()})
 return [[n,*table[n]] for n,h,m in rows]
def apply(src,base_roster,seed_receipt,layers,patches,b,exact_patch,report):
 """Exact actual source replay first, only then apply reviewed UI files.
 This must execute before the current GN/R8, never inspect an old APK."""
 src=Path(src);base_roster=Path(base_roster);s=seed_receipt
 need(sha(base_roster)==s['final_source_inventory_sha256'],'wrong actual signed SPC seed source roster')
 before=j(base_roster)
 stock='chrome/android/java/src/org/chromium/chrome/browser/suggestions/tile/Tile.java';need(stock not in {n for n,h,m in before} and stock not in layers[0] and stock in layers[1],'wrong stock Tile.java source admission')
 p=b.safe(src,stock);r=layers[1][stock];need(p.is_file() and not p.is_symlink() and sha(p)==r['pre_sha256']=='29e38130e8ca7b3168dfcc8f78d7fd811205725cf21f182b25a8a0758e50788f','wrong actual exact stock Tile.java bytes')
 raw=p.read_bytes();need(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()=='e4831a1b9583fcd94a2c7dbd0c8f83692d71735c','wrong pinned Chromium Tile.java Git blob')
 mode=stat.S_IMODE(p.stat().st_mode);need(mode in (420,436),'unsafe actual stock Tile.java mode');r['mode']=mode
 before.append([stock,r['pre_sha256'],mode]);expected=plan_roster(before,layers)
 for n,h,m in before:
  p=b.safe(src,n);need((p.is_file() and not p.is_symlink() and sha(p)==h and stat.S_IMODE(p.stat().st_mode)==m) if h is not None else not p.exists(),'actual SPC source seed drift '+n)
 for changes,patch in zip(layers,patches,strict=True):
  for n,r in changes.items():
   p=b.safe(src,n);need(p.is_file() and not p.is_symlink() and sha(p)==r['pre_sha256'] and stat.S_IMODE(p.stat().st_mode)==r['mode'],'UI exact physical preimage '+n)
  exact_patch(src,patch)
  for n,r in changes.items():
   p=b.safe(src,n);need(p.is_file() and not p.is_symlink() and sha(p)==r['post_sha256'],'UI exact physical postimage '+n)
   if stat.S_IMODE(p.stat().st_mode)!=r['mode']:p.chmod(r['mode'])
   need(sha(p)==r['post_sha256'] and stat.S_IMODE(p.stat().st_mode)==r['mode'],'UI postimage mode/bytes '+n)
 for n,h,m in expected:
  p=b.safe(src,n);need((p.is_file() and not p.is_symlink() and sha(p)==h and stat.S_IMODE(p.stat().st_mode)==m) if h is not None else not p.exists(),'actual combined source roster drift '+n)
 write(report/'actual-combined-ui-source-postimages.json',expected)
 result={'schema':'sandium-spc-seed-plus-current-ui-source-v1','actual_seed_checkout':s['checkout'],'actual_seed_pipeline_id':s['pipeline_id'],'actual_seed_final_source_sha256':s['final_source_inventory_sha256'],'actual_current_full_source_sha256':sha(report/'actual-combined-ui-source-postimages.json'),'first_ui_layer_paths':len(layers[0]),'second_ui_layer_paths':len(layers[1]),'unique_changed_ui_paths':len(set(layers[0])|set(layers[1])),'actual_all_source_hashes_modes_verified':True,'actual_stock_existing_tile_java_preimage_verified':True,'actual_stock_existing_tile_java_mode':mode,'ui_native_gn_source_change':False,'old_apk_comparison_performed':False}
 write(report/'combined-ui-source-admission.json',result);return expected,result
