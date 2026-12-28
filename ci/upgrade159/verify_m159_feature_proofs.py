#!/usr/bin/env python3
"""Final proof: all admitted source bytes + actual owning Android object edges + retained linked markers."""
import argparse,hashlib,io,json,os,re,stat,struct,subprocess,sys,zipfile,importlib.util
from pathlib import Path,PurePosixPath
PRIOR_GATES='bdd57e4776dbf30bad9f3aea16837ee661246fd99eb1ada2399e6da94dbabd9f'
PRODUCT='5b15a87df6afb4fdbbe5482f4f9fdc461911e91c'
CHROMIUM='d5259508ce2741a8a95a777bc5322901f84ffbf2'
SIGNER='32a2fc74d731105859e5a85df16d95f102d85b22099b8064c5d8915c61dad1e0'
ABOUT='chrome/android/java/res/xml/about_chrome_preferences.xml'
GATES=['all_reviewed_postimages','dynamic_about_source','original_67_native_markers_plus_he3_cookie','original_20_forbidden_markers_absent','original_3_omnibox_dex_markers','signed_ubo_exact_crx_mv2','original_2_crx_webui_markers','native_owner_edges','base64_exact_0_22_stock_0_23_and_native_graph','m159_controls_style_exact_body_relocation','m159_omnibox_scrim_exact_provider_correction','m159_extensions_menu_exact_nested_type','m159_sequence_token_exact_width','m159_sheet_back_exact_api','m159_client_hint_map_exact_api','m159_orderfile_link_and_apk','independent_signer_version_fresh_art']
def need(v,m):
 if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def file_sha(p):
 need(p.is_file() and not p.is_symlink(),'unsafe missing file '+str(p))
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def safe(root,name):
 r=PurePosixPath(name);need(isinstance(name,str) and r.as_posix()==name and not r.is_absolute() and not any(x in {'.','..','.git'} for x in r.parts),'unsafe path '+name)
 p=root
 for t in r.parts:
  p=p/t;need(not p.is_symlink(),'symlink '+str(p))
 need(p.resolve().is_relative_to(root.resolve()),'escape '+name)
 return p
def stream_gate(f,pos,neg):
 pos={x.encode('ascii') for x in pos};neg={x.encode('ascii') for x in neg};overlap=max(map(len,pos|neg))-1;tail=b''
 while b:=f.read(1024*1024):
  buf=tail+b;bad={x for x in neg if x in buf};need(not bad,'linked rolled-back marker '+repr(bad))
  pos={x for x in pos if x not in buf};tail=buf[-overlap:] if overlap else b''
 need(not pos,'missing original required linked marker '+repr(pos))
def asset_gate(z,g):
 names=z.namelist();need(len(names)==len(set(names)) and z.testzip() is None,'bad APK inventory')
 crx=z.read('assets/sandium/ublock_origin.crx')
 need(z.getinfo('assets/sandium/ublock_origin.crx').compress_type==zipfile.ZIP_STORED and len(crx)==4451091 and sha(crx)==g['signed_ubo_crx_sha256'],'publisher-signed CRX differs from authenticated #2017 exact bytes')
 magic,ver,hlen=struct.unpack_from('<4sII',crx);need(magic==b'Cr24' and ver==3 and 0<hlen<len(crx)-12,'wrong CRX3 format')
 with zipfile.ZipFile(io.BytesIO(crx[12+hlen:])) as cz:
  manifest=cz.read('manifest.json');m=json.loads(manifest)
  need(sha(manifest)==g['ubo_manifest_sha256'] and m['version']==g['ubo_version'] and m['manifest_version']==2,'wrong exact uBO MV2 manifest')
 for name,h in {'assets/sandium/LICENSE-uBlock-Origin.txt':'e73d33841f942fa73aa5a63d4a6399cc39a29564db1dbca0915485842fcb236d','assets/sandium/NOTICE-uBlock-Origin.txt':'1c179a7a10a893b5a0ea77f7e18e8331243eb95ed42d7e5156970fad065b4a79'}.items():
  need(sha(z.read(name))==h,'uBO license/notice changed')
 with z.open('lib/arm64-v8a/libchrome.so') as f:stream_gate(f,g['linked_native_required']+['AttemptManager::TcpUnblockedSlowQuic','fanboy-cookiemonster'],g['linked_native_forbidden'])
 dex=set(x.encode('ascii') for x in g['linked_dex_required'])
 for n in names:
  if re.fullmatch(r'classes(?:[2-9]|[1-9][0-9]+)?\.dex',n):
   b=z.read(n);dex={x for x in dex if x not in b}
 need(not dex,'missing original omnibox DEX marker '+repr(dex))
 return {'ubo_crx_sha256':sha(crx),'ubo_manifest_sha256':sha(manifest),'native_positive_markers':len(g['linked_native_required'])+2,'native_negative_markers':len(g['linked_native_forbidden']),'dex_markers':len(g['linked_dex_required'])}
M159_SHEET_BACK_COMPAT=[{'path': 'chrome/android/java/src/org/chromium/chrome/browser/settings/RawsGlobalShieldSheet.java', 'pre_sha256': '03499ae5f61d2999c4936a59c5fcdcd881382c1421f2b136d7b440d6681b37e6', 'post_sha256': 'cb17f448ceb975d4f825361fe6bae58f64fe7306cd355940e26dd4922464d867', 'mode': 436, 'changes': [{'old': 'import org.chromium.components.browser_ui.bottomsheet.BottomSheetController;\n', 'new': 'import org.chromium.components.browser_ui.bottomsheet.BottomSheetController;\nimport org.chromium.components.browser_ui.bottomsheet.BottomSheetType;\n'}, {'old': '    @Override public int getPriority() { return ContentPriority.LOW; }\n', 'new': '    @Override public int getPriority() { return ContentPriority.LOW; }\n    @Override public BottomSheetType getSheetType() { return new BottomSheetType.Builder().build(); }\n'}]}, {'path': 'chrome/android/java/src/org/chromium/chrome/browser/toolbar/ToolbarManager.java', 'pre_sha256': 'ca3b029904ebe56045f50c6a68faf880df19b4233dee1b5bd4494f266b69f490', 'post_sha256': 'bab2c6d2c92882d7f841792c8e30d353f9927e044bf7fd990c1eb9b0e2393b48', 'mode': 436, 'changes': [{'old': '                // If Home committed during the gesture, cancel the old web preview before Back.\n                mHandler.onBackCancelled(mIsGestureMode);\n', 'new': '                // If Home committed during the gesture, cancel the old web preview before Back.\n                mHandler.onBackCancelled();\n'}]}]
M159_CLIENT_HINT_MAP_COMPAT=[{'path': 'content/browser/client_hints/client_hints.cc', 'pre_sha256': '564d09348849564a4c8ec356ea6055b8ba3b1b27f1ff548b31a726744301e169', 'post_sha256': '36317c96b80e6d8f45ff117285403f3bfd0f17ad9c5d4738c982ea83c6022839', 'mode': 384, 'changes': [{'old': '    for (const auto& item : network::GetClientHintToNameMap()) {\n', 'new': '    for (const auto& item : network::kClientHintToNameMap) {\n'}]}, {'path': 'content/browser/renderer_host/navigation_request.cc', 'pre_sha256': '97665554dc20ae137ab3196a73418fdf7950615b26cc95e7757291a0568431e3', 'post_sha256': '0cdb8ca61a28564dd61a91436190a1309e15d52e841add5ee1903502d8a302fd', 'mode': 384, 'changes': [{'old': '  for (const auto& item : network::GetClientHintToNameMap()) {\n', 'new': '  for (const auto& item : network::kClientHintToNameMap) {\n'}]}]
M159_SEQUENCE_TOKEN_COMPAT={'path': 'base/task/thread_pool/task_tracker.cc', 'pre_sha256': '15469532c5e6b54721430de369e743c7bfdb18995ebf2b24ab48086973798920', 'post_sha256': 'e427900fca8c728bfb49072181b66b5fea55aab6257cfd69d3a59f1503246c79', 'mode': 436, 'changes': [{'old': '#include <atomic>\n', 'new': '#include <atomic>\n#include <cstdint>\n'}, {'old': '  int token_ = -1;\n', 'new': '  int64_t token_ = -1;\n'}]}
M159_EXTENSIONS_MENU_COMPAT={'path': 'chrome/browser/ui/android/toolbar/java/src/org/chromium/chrome/browser/toolbar/extensions/ExtensionsMenuMediator.java', 'pre_sha256': 'bc6ab67719991d5155d2d51a6fca0614e1cbe933c96a5c0b4cb8163a55a14b93', 'post_sha256': '05acfff489a67bd5057616f31d6f22181c21620fc01a81d819a511cacc3b9114', 'mode': 436, 'old': 'import org.chromium.chrome.browser.ui.extensions.MenuEntryState;\n', 'new': 'import org.chromium.chrome.browser.ui.extensions.ExtensionsMenuTypes.MenuEntryState;\n'}
M159_OMNIBOX_SCRIM_COMPAT={'path': 'chrome/browser/ui/android/omnibox/java/src/org/chromium/chrome/browser/omnibox/LocationBarFocusScrimHandler.java', 'pre_sha256': 'dd18c6f89e41f7454059f00bb78872d450681f69e4d3137e25983d92583b0fc7', 'post_sha256': '6cd81f502e4deaa80d19d34c057f32d9fa38e70bc11707d6822344e6014bca8d', 'mode': 436, 'old': '                && !mLocationBarDataProvider.isIncognitoBranded()\n', 'new': '                && !mResourceProvider.isIncognito()\n'}
M159_STYLE_COMPAT=[{'path': 'cc/input/browser_controls_offset_manager_client.h', 'pre_sha256': 'ca0b4dfba7c4db1a8cf735d56cd6a1d9aa683231ed1d2610e883a1d22d4ea358', 'post_sha256': 'eeb2c94fdb5236480a9793f3af258c03d531a85a157df88e655bc2cc756d1640', 'overlay_mode': 436, 'stock_git_blob': None, 'old': '  virtual base::TimeDelta CurrentFrameInterval() const { return {}; }\n', 'new': '  virtual base::TimeDelta CurrentFrameInterval() const;\n'}, {'path': 'cc/input/browser_controls_offset_manager.cc', 'pre_sha256': '3279efbc161e2936a46929ec10c1f3f217fb191fdb7e68a56e733b0b634b6756', 'post_sha256': '0b2adca68c1d88dfdbb821a7d31e280aa32cfa926959e098a0fc0286fd013e8c', 'overlay_mode': 436, 'stock_git_blob': None, 'old': '}  // namespace\n\n// static\nstd::unique_ptr<BrowserControlsOffsetManager>', 'new': '}  // namespace\n\nbase::TimeDelta BrowserControlsOffsetManagerClient::CurrentFrameInterval() const {\n  return {};\n}\n\n// static\nstd::unique_ptr<BrowserControlsOffsetManager>'}, {'path': 'cc/trees/layer_tree_host_impl.h', 'pre_sha256': '8a50237074125dc7db1f03ca159b0ac8b8ae18a33bccd2dd8d4b9e675946f1e0', 'post_sha256': 'a32bc8deafaf94e828cb5789dbcbc2248d9e0149cffdb45f301259517a7cb0e0', 'overlay_mode': 436, 'stock_git_blob': None, 'old': '  base::TimeDelta CurrentFrameInterval() const override {\n    return CurrentBeginFrameInterval();\n  }\n', 'new': '  base::TimeDelta CurrentFrameInterval() const override;\n'}, {'path': 'cc/trees/layer_tree_host_impl.cc', 'pre_sha256': 'bbc3c5dd87f12c3c54948246dab02dc3d5b73488c7a5bb149a3da945fdc412cf', 'post_sha256': '7137165430f2affc8541e263cfe600565562c3f0f97cdaa4e72470b837223cb9', 'overlay_mode': None, 'stock_git_blob': '1b88721d6ea675528326309ed8f54795500d6dbd', 'old': 'base::TimeDelta LayerTreeHostImpl::CurrentBeginFrameInterval() const {\n  return current_begin_frame_tracker_.Interval();\n}\n\n', 'new': 'base::TimeDelta LayerTreeHostImpl::CurrentBeginFrameInterval() const {\n  return current_begin_frame_tracker_.Interval();\n}\n\nbase::TimeDelta LayerTreeHostImpl::CurrentFrameInterval() const {\n  return CurrentBeginFrameInterval();\n}\n\n'}]
SUPPLEMENTAL_NATIVE_OWNER='cc/trees/layer_tree_host_impl.cc'
BASE64_ARCHIVE='f0a89acb1ba599d34cd7cc35aa36a789a04b1301658a4c6d58071487ec5d5d6b'
BASE64_MANIFEST='b0b686a915f05bad9713b5c0f5d532e101226583a289fb1f37d785a0567189e8'
BASE64_VENDOR_TREE='112a8043bf2e14211c527faba34ce2c38d2bbe70'
BASE64_WRAPPER='brave/third_party/rust/base64/v0_22/BUILD.gn'
BASE64_LOCAL_VENDOR='brave/third_party/rust/chromium_crates_io/vendor/base64-v0_22/'
BASE64_README='brave/third_party/rust/base64/v0_22/README.chromium'
BASE64_WRAPPER_PRE='5bc8c194a191b320c5e7123a46a4bedabf9b35d25adeb5c420f7364be1c1cba6'
BASE64_WRAPPER_POST='c4917b05f3187a4ab6be547d007dcb6bb4ebd6829827b7d9fec14140e8db55dc'
BASE64_README_PRE='279cd7861ae5c5730287a77ed56201e15e0381bc9613039dd82a0b8b990a3964'
BASE64_README_POST='0de07231b99facaaa5591b8fab44c5966868e1064e97601a70f532662318523c'
BASE64_STOCK_TREES={'third_party/rust/base64/v0_23':'2cbf7316edfaeee2b7338210c154b82dc74c3cf6','third_party/rust/chromium_crates_io/vendor/base64-v0_23':'e61895f790cc112eb52fb6e1086c1a1afa806511'}
BASE64_LABEL='//brave/third_party/rust/base64/v0_22:lib'
BASE64_RUST_OWNER='//brave/components/brave_shields/core/common/adblock/rs:rust_lib'
BASE64_APK='//chrome/android:chrome_public_apk'

def git_blob(raw):return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()

def stock_tree_proof(src,trees=BASE64_STOCK_TREES):
    # Bind every actual regular file to the exact independently confirmed
    # upstream Git tree, not merely git status or an expected version string.
    result={}
    for rel,expected_tree in trees.items():
        root=safe(src,rel);need(root.is_dir(),'missing stock base64 0.23 tree '+rel)
        actual_tree=subprocess.check_output(['git','-C',str(src),'rev-parse','HEAD:'+rel],text=True,timeout=60).strip()
        need(actual_tree==expected_tree,'wrong exact stock 0.23 upstream tree '+rel)
        entries=subprocess.check_output(['git','-C',str(src),'ls-tree','-r','-z','HEAD','--',rel],timeout=60)
        files={}
        for row in entries.split(b'\0'):
            if not row:continue
            meta,name=row.split(b'\t',1);mode,typ,oid=meta.decode('ascii').split(' ');name=name.decode('utf-8')
            need(typ=='blob' and mode in ('100644','100755') and name.startswith(rel+'/') and name not in files,'unexpected stock base64 tree member '+name)
            p=safe(src,name);need(p.is_file() and not p.is_symlink() and bool(p.stat().st_mode&0o111)==(mode=='100755') and git_blob(p.read_bytes())==oid,'stock 0.23 actual source modified '+name)
            files[name]=oid
        observed=set()
        for p in root.rglob('*'):
            need(not p.is_symlink(),'unexpected link in exact stock base64 tree')
            if p.is_dir():continue
            need(p.is_file(),'unexpected nonfile in exact stock base64 tree')
            observed.add(p.relative_to(src).as_posix())
        need(files and observed==set(files),'stock base64 0.23 file inventory changed '+rel)
        result[rel]={'tree_git_sha1':actual_tree,'file_count':len(files),'inventory_sha256':sha(json.dumps(files,sort_keys=True,separators=(',',':')).encode())}
    return result

def base64_package_proof(root,src,artifact,a,post):
    v=a['m159_base64_compatibility']
    expected={'id':'m159_base64_v0_22_exact_compat','archive_path':'ci/upgrade159/base64-v0_22-reviewed.zip','archive_sha256':BASE64_ARCHIVE,'archive_bytes':106615,'manifest_sha256':BASE64_MANIFEST,'vendor_tree_git_sha1':BASE64_VENDOR_TREE,'existing_wrapper_sha256':BASE64_WRAPPER_PRE,'existing_wrapper_post_sha256':BASE64_WRAPPER_POST,'existing_readme_sha256':BASE64_README_PRE,'existing_readme_post_sha256':BASE64_README_POST,'added_source_paths':40,'product_entry_count':42}
    need(v==expected and a['compatibility_additions_count']==40 and a['overlay_file_count']==2517 and a['style_compatibility_added_paths']==1 and len(post)==2558,'wrong exact Base64 supplemental source admission')
    archive=safe(root,v['archive_path']);need(file_sha(archive)==a['pinned_files'][v['archive_path']]==BASE64_ARCHIVE and archive.stat().st_size==106615,'wrong exact reviewed Base64 package')
    with zipfile.ZipFile(archive) as z:
        names=z.namelist();need(len(names)==len(set(names))==43 and z.testzip() is None,'wrong exact Base64 archive inventory')
        raw=z.read('review-manifest.json');need(sha(raw)==BASE64_MANIFEST,'wrong exact reviewed Base64 manifest')
        manifest=json.loads(raw);need(manifest['vendor_tree_git_sha1']==BASE64_VENDOR_TREE and manifest['existing_wrapper_sha256']==BASE64_WRAPPER_PRE,'wrong exact Base64 old provenance')
        products=manifest['files'];need(len(products)==len({r['path'] for r in products})==42 and set(names)=={'review-manifest.json',*(r['path'] for r in products)},'wrong exact Base64 product inventory')
        need(sum(r['path'].startswith(BASE64_LOCAL_VENDOR) for r in products)==40 and {r['path'] for r in products if not r['path'].startswith(BASE64_LOCAL_VENDOR)}=={BASE64_WRAPPER,BASE64_README},'wrong exact Base64 source scope')
        need(sum(r['pre_sha256'] is None for r in products)==41,'wrong immutable Base64 package preimage inventory')
        for r in products:
            name=r['path'];body=z.read(name);p=safe(src,name)
            need(r['mode'] in (0o600,0o644,0o664,0o755) and len(body)==r['bytes'] and sha(body)==r['sha256']==post[name] and git_blob(body)==r['git_blob'] and file_sha(p)==r['sha256'] and stat.S_IMODE(p.stat().st_mode)==r['mode'],'wrong exact Base64 actual product bytes '+name)
            if name==BASE64_WRAPPER:need(r['pre_sha256']==BASE64_WRAPPER_PRE and r['sha256']==BASE64_WRAPPER_POST,'wrong exact replaced Base64 wrapper')
            elif name==BASE64_README:need(r['pre_sha256'] is None and r['sha256']==BASE64_README_POST,'wrong exact replaced Base64 README')
            else:need(r['pre_sha256'] is None and name.startswith(BASE64_LOCAL_VENDOR),'unexpected additional Base64 overwrite')
    stage=json.loads((artifact/'m159-base64-compatibility.json').read_text())
    need(stage=={'archive_sha256':BASE64_ARCHIVE,'manifest_sha256':BASE64_MANIFEST,'vendor_tree_git_sha1':BASE64_VENDOR_TREE,'existing_wrapper_replaced':1,'existing_readme_replaced':1,'existing_readme_pre_sha256':BASE64_README_PRE,'existing_readme_post_sha256':BASE64_README_POST,'added_source_paths':40,'entries':products},'wrong exact actual Base64 staging receipt')
    return {'archive_sha256':BASE64_ARCHIVE,'manifest_sha256':BASE64_MANIFEST,'source_paths_verified':42,'new_source_paths':40,'stock_0_23':stock_tree_proof(src)}

def graph_strings(v):
    if isinstance(v,str):yield v
    elif isinstance(v,list):
        for x in v:yield from graph_strings(x)
    elif isinstance(v,dict):
        for k,x in v.items():yield k;yield from graph_strings(x)

def base64_graph_from_payload(src,out,row,owner_graph,apk_graph,outputs=None,compiled=False):
    need(isinstance(row,dict) and set(row)=={BASE64_LABEL} and row[BASE64_LABEL].get('type')=='rust_library','wrong actual Base64 Rust library owner')
    info=row[BASE64_LABEL];toolchain=info.get('toolchain');local_root='//'+BASE64_LOCAL_VENDOR+'src/lib.rs'
    need(local_root in info.get('sources',[]) and all(isinstance(p,str) and p.startswith('//'+BASE64_LOCAL_VENDOR) for p in info['sources']),'wrong actual Base64 0.22 Rust sources')
    if 'crate_root' in info:need(info['crate_root']==local_root,'wrong actual Base64 crate root')
    def present(graph,label):
        return any(x==label or (isinstance(toolchain,str) and x==label+'('+toolchain+')') for x in graph_strings(graph))
    need(present(owner_graph,BASE64_LABEL),'actual adblock Rust owner does not depend on exact Base64 0.22')
    need(present(apk_graph,BASE64_RUST_OWNER) and present(apk_graph,BASE64_LABEL),'actual APK GN graph lacks exact adblock/Base64 0.22 dependency')
    # Resolve actual generated Rust artifact path rather than guessing a name.
    # All default-toolchain output paths must remain inside isolated build dir.
    vals=info.get('outputs',outputs)
    if isinstance(vals,dict):need(set(vals)=={BASE64_LABEL},'wrong actual Rust outputs label');vals=vals[BASE64_LABEL]
    need(isinstance(vals,list) and all(isinstance(p,str) for p in vals),'missing actual Rust output graph')
    prefix='//out/'+out.name+'/'
    rlibs=[v for v in vals if v.endswith('.rlib')]
    need(len(rlibs)==1 and rlibs[0].startswith(prefix),'wrong actual exact Base64 Rust output')
    rel=rlibs[0][len(prefix):];p=safe(out,rel)
    need(rel.startswith('obj/') and 'base64' in p.name,'unexpected actual Base64 Rust output location')
    result={'schema':'sandium-m159-base64-native-graph-v1','owner':BASE64_RUST_OWNER,'base64_target':BASE64_LABEL,'production_root':BASE64_APK,
            'base64_graph_sha256':sha(json.dumps(row,sort_keys=True,separators=(',',':')).encode()),
            'adblock_graph_sha256':sha(json.dumps(owner_graph,sort_keys=True,separators=(',',':')).encode()),
            'apk_graph_sha256':sha(json.dumps(apk_graph,sort_keys=True,separators=(',',':')).encode()),
            'rlib':rel}
    if compiled:
        need(p.is_file() and not p.is_symlink() and p.stat().st_size>8,'exact local Base64 rlib not built')
        with p.open('rb') as f:need(f.read(8)==b'!<arch>\n','invalid actual local Base64 Rust archive')
        result.update(rlib_sha256=file_sha(p),rlib_bytes=p.stat().st_size)
    return result

def base64_graph_proof(src,out,compiled=False):
    gn=src.parent/'depot_tools/gn';need(gn.is_file(),'missing exact GN graph tool')
    def query(label,*args):return json.loads(subprocess.check_output([str(gn),'desc',str(out),label,*args,'--format=json'],cwd=src,text=True,timeout=120))
    row=query(BASE64_LABEL);owner=query(BASE64_RUST_OWNER,'deps','--all');apk=query(BASE64_APK,'deps','--all')
    outputs=query(BASE64_LABEL,'outputs') if isinstance(row,dict) and not row.get(BASE64_LABEL,{}).get('outputs') else None
    return base64_graph_from_payload(src,out,row,owner,apk,outputs,compiled)


def style_compatibility_proof(src,artifact,a,post):
    need(a['m159_style_compatibility']==M159_STYLE_COMPAT and a['style_compatibility_added_paths']==1 and len(post)==2558,'wrong exact M159 style compatibility admission')
    proof=[]
    for v in M159_STYLE_COMPAT:
        name=v['path'];p=safe(src,name);mode=stat.S_IMODE(p.stat().st_mode);raw=p.read_bytes();old=v['old'].encode();new=v['new'].encode()
        need(post[name]==v['post_sha256']==sha(raw) and raw.count(new)==1,'wrong actual M159 style postimage '+name)
        before=raw.replace(new,old,1);need(sha(before)==v['pre_sha256'] and before.count(old)==1 and before.replace(old,new,1)==raw,'style inverse/source drift '+name)
        if v['stock_git_blob'] is None:need(mode==v['overlay_mode'],'wrong reviewed style source mode '+name)
        else:
            need(mode in (0o644,0o664) and git_blob(before)==v['stock_git_blob'],'wrong supplemental stock source preimage '+name)
            actual=subprocess.check_output(['git','-C',str(src),'ls-tree','HEAD','--',name],text=True,timeout=60).strip()
            need(actual.split('\t',1)[0]=='100644 blob '+v['stock_git_blob'],'wrong actual official stock owner Git identity '+name)
        proof.append(dict(path=name,pre_sha256=v['pre_sha256'],post_sha256=v['post_sha256'],mode=mode,stock_git_blob=v['stock_git_blob'],exact_inverse=True))
    need(json.loads((artifact/'m159-style-compatibility.json').read_text())==proof,'wrong exact style stage proof receipt')
    return {'source_paths_verified':4,'supplemental_stock_owner_paths':1,'exact_body_relocation':True,'entries':proof}

def omnibox_scrim_compatibility_proof(src,artifact,a,post):
    v=a['m159_omnibox_scrim_compatibility'];need(v==M159_OMNIBOX_SCRIM_COMPAT,'wrong exact M159 scrim provider admission')
    name=v['path'];p=safe(src,name);raw=p.read_bytes();old=v['old'].encode();new=v['new'].encode()
    need(post[name]==v['post_sha256']==sha(raw) and stat.S_IMODE(p.stat().st_mode)==v['mode'] and raw.count(new)==1,'wrong actual M159 scrim source postimage')
    before=raw.replace(new,old,1)
    need(sha(before)==v['pre_sha256'] and before.count(old)==1 and before.count(b'mLocationBarDataProvider')==1 and before.replace(old,new,1)==raw,'scrim provider exact inverse/source drift')
    expected=dict(v,exact_inverse=True)
    need(json.loads((artifact/'m159-omnibox-scrim-compatibility.json').read_text())==expected,'wrong exact M159 scrim stage proof')
    return expected

def extensions_menu_compatibility_proof(src,artifact,a,post):
    v=a['m159_extensions_menu_compatibility'];need(v==M159_EXTENSIONS_MENU_COMPAT,'wrong exact M159 extensions menu type admission')
    name=v['path'];p=safe(src,name);raw=p.read_bytes();old=v['old'].encode();new=v['new'].encode()
    need(post[name]==v['post_sha256']==sha(raw) and stat.S_IMODE(p.stat().st_mode)==v['mode'] and raw.count(new)==1,'wrong actual M159 extensions menu source postimage')
    before=raw.replace(new,old,1)
    need(sha(before)==v['pre_sha256'] and before.count(old)==1 and new not in before and before.replace(old,new,1)==raw,'extensions menu exact inverse/source drift')
    expected=dict(v,exact_inverse=True)
    need(json.loads((artifact/'m159-extensions-menu-compatibility.json').read_text())==expected,'wrong exact M159 extensions menu stage proof')
    return expected

def sequence_token_compatibility_proof(src,artifact,a,post):
    v=a['m159_sequence_token_compatibility'];need(v==M159_SEQUENCE_TOKEN_COMPAT,'wrong exact M159 sequence token admission')
    name=v['path'];p=safe(src,name);raw=p.read_bytes()
    need(post[name]==v['post_sha256']==sha(raw) and stat.S_IMODE(p.stat().st_mode)==v['mode'],'wrong actual sequence token source postimage')
    before=raw
    for c in reversed(v['changes']):
        old=c['old'].encode();new=c['new'].encode()
        need(before.count(new)==1,'wrong exact new sequence token anchor')
        before=before.replace(new,old,1)
    need(sha(before)==v['pre_sha256'],'wrong exact sequence token inverse preimage')
    after=before
    for c in v['changes']:
        old=c['old'].encode();new=c['new'].encode()
        need(after.count(old)==1 and new not in after,'wrong exact old sequence token anchor')
        after=after.replace(old,new,1)
    need(after==raw,'sequence token replay/source drift')
    expected=dict(v,exact_inverse=True)
    need(json.loads((artifact/'m159-sequence-token-compatibility.json').read_text())==expected,'wrong exact M159 sequence token stage proof')
    return expected

def sheet_back_compatibility_proof(src,artifact,a,post):
    need(a['m159_sheet_back_compatibility']==M159_SHEET_BACK_COMPAT,'wrong exact M159 sheet/back admission')
    expected=[]
    for v in M159_SHEET_BACK_COMPAT:
        name=v['path'];p=safe(src,name);raw=p.read_bytes()
        need(post[name]==v['post_sha256']==sha(raw) and stat.S_IMODE(p.stat().st_mode)==v['mode'],'wrong actual sheet/back source postimage '+name)
        before=raw
        for c in reversed(v['changes']):
            old=c['old'].encode();new=c['new'].encode()
            need(before.count(new)==1,'wrong exact new sheet/back anchor '+name)
            before=before.replace(new,old,1)
        need(sha(before)==v['pre_sha256'],'wrong exact sheet/back inverse preimage '+name)
        after=before
        for c in v['changes']:
            old=c['old'].encode();new=c['new'].encode()
            need(after.count(old)==1 and new not in after,'wrong exact old sheet/back anchor '+name)
            after=after.replace(old,new,1)
        need(after==raw,'sheet/back replay/source drift '+name)
        expected.append(dict(v,exact_inverse=True))
    need(json.loads((artifact/'m159-sheet-back-compatibility.json').read_text())==expected,'wrong sheet/back exact stage proof')
    return expected

def client_hint_map_compatibility_proof(src,artifact,a,post):
    need(a['m159_client_hint_map_compatibility']==M159_CLIENT_HINT_MAP_COMPAT,'wrong exact M159 client hint map admission')
    expected=[]
    for v in M159_CLIENT_HINT_MAP_COMPAT:
        name=v['path'];p=safe(src,name);raw=p.read_bytes()
        need(post[name]==v['post_sha256']==sha(raw) and stat.S_IMODE(p.stat().st_mode)==v['mode'],'wrong actual client hint map source postimage '+name)
        before=raw
        for c in reversed(v['changes']):
            old=c['old'].encode();new=c['new'].encode()
            need(before.count(new)==1,'wrong exact new client hint map anchor '+name)
            before=before.replace(new,old,1)
        need(sha(before)==v['pre_sha256'],'wrong exact client hint map inverse preimage '+name)
        after=before
        for c in v['changes']:
            old=c['old'].encode();new=c['new'].encode()
            need(after.count(old)==1 and new not in after,'wrong exact old client hint map anchor '+name)
            after=after.replace(old,new,1)
        need(after==raw,'client hint map replay/source drift '+name)
        expected.append(dict(v,exact_inverse=True))
    need(json.loads((artifact/'m159-client-hint-map-compatibility.json').read_text())==expected,'wrong client hint map exact stage proof')
    return expected

def postimages(src,artifact,a):
 entries=json.loads((artifact/'admitted-overlay-postimages.json').read_text())
 need(a['overlay_file_count']==2517 and a['compatibility_additions_count']==40 and a['style_compatibility_added_paths']==1 and len(entries)==2558==a['overlay_file_count']+a['compatibility_additions_count']+a['style_compatibility_added_paths'] and len({r[0] for r in entries})==len(entries),'wrong final postimage coverage')
 found={}
 for name,h,mode in entries:
  p=safe(src,name)
  if name==ABOUT:
   need(h==a['about_stage']['merged_pre_sha256'] and p.is_file() and stat.S_IMODE(p.stat().st_mode)==mode,'bad expected About preimage');found[name]=file_sha(p);continue
  need((p.is_file() and file_sha(p)==h and stat.S_IMODE(p.stat().st_mode)==mode) if h is not None else not p.exists(),'admitted source drift '+name)
  found[name]=h
 return found
def owner_edge_proofs(src,out,g,post):
 # GN Ninja outputs derive evidence from actual generated cxx compile edges.
 # No filesystem filename-only verification or arbitrary object substitution.
 expected={str((src/p).resolve()):p for p in g['required_owner_sources']};found={}
 for graph in sorted((out/'obj').rglob('*.ninja')):
  if graph.is_symlink() or graph.stat().st_size>64*1024*1024:raise ValueError('unexpected Ninja graph '+str(graph))
  raw=graph.read_bytes()
  for line in re.sub(rb'\$\r?\n[ \t]*',b'',raw).splitlines():
   if not line.startswith(b'build ') or b'.cc' not in line:continue
   parts=line.split()
   if len(parts)<4 or not parts[1].endswith(b'.o:') or not re.fullmatch(rb'[A-Za-z_0-9]*cxx[A-Za-z_0-9]*',parts[2]):continue
   rel=parts[3].decode('utf-8')
   if not any(rel.endswith('/'+Path(p).name) or rel.endswith('/'+p) for p in expected.values()):continue
   path=expected.get(str((out/rel).resolve()))
   if not path:continue
   obj_rel=parts[1][:-1].decode('utf-8');obj=safe(out,obj_rel)
   if not obj.is_file():continue
   with obj.open('rb') as f:head=f.read(16)
   need(len(head)==16 and head.startswith((b'\x7fELF',b'BC\xc0\xde',b'\xde\xc0\x17\x0b')),'invalid production native object '+obj_rel)
   need(path in post and post[path] is not None and file_sha(src/path)==post[path],'owner missing actual reviewed postimage '+path)
   sha_obj=file_sha(obj);record={'target':obj_rel,'source_sha256':post[path],'object_sha256':sha_obj,'object_bytes':obj.stat().st_size,'graph':graph.relative_to(out).as_posix(),'graph_sha256':sha(raw),'edge_sha256':sha(line)}
   found.setdefault(path,[]).append(record)
 missing=set(g['required_owner_sources'])-set(found);need(not missing,'missing exact compiled owner edges '+repr(missing))
 return found
def verify_webui(out,g):
 markers={x.encode('ascii') for x in g['generated_webui_required']};seen=set();result={}
 root=safe(out,'gen/chrome/browser/resources/extensions')
 for p in sorted(root.rglob('*.js')):
  if p.is_symlink() or p.stat().st_size>32*1024*1024:raise ValueError('unexpected generated WebUI JS')
  raw=p.read_bytes();hits={x for x in markers if x in raw}
  if hits:seen.update(hits);result[p.relative_to(out).as_posix()]=sha(raw)
 need(seen==markers,'missing original generated CRX install WebUI markers')
 return result
def main():
 q=argparse.ArgumentParser();q.add_argument('--source',type=Path,required=True);q.add_argument('--out',type=Path,required=True);q.add_argument('--apk',type=Path,required=True);q.add_argument('--admission',type=Path,required=True);q.add_argument('--report',type=Path,required=True);o=q.parse_args()
 src=o.source.resolve();out=o.out.resolve();art=o.report.parent;root=o.admission.resolve().parents[2];a=json.loads(o.admission.read_text());need(a['approved'] is True and a['mode']=='full' and a['product_parent']==PRODUCT and a['chromium']==CHROMIUM,'wrong full build admission')
 verifier=a['final_verifier'];need(verifier['required_feature_gate_ids']==GATES,'wrong exact final proof gates');gpath=safe(root,verifier['prior_gates_path']);need(file_sha(gpath)==PRIOR_GATES,'wrong prior gate manifest');g=json.loads(gpath.read_text())
 post=postimages(src,art,a);number=os.environ['M159_PIPELINE']
 about=safe(root,a['about_stage']['path']);need(file_sha(about)==a['about_stage']['sha256'],'wrong About stage')
 subprocess.run([sys.executable,str(about),'--source',str(src),'--pipeline-number',number,'--admission',str(o.admission),'--verify'],check=True,timeout=60)
 with zipfile.ZipFile(o.apk) as z:proof=asset_gate(z,g)
 # Reuse the exact original publisher RSA proof; no new publisher trust or signing.
 kit=safe(root,'ci/experiments/raws-1538-ubo-apk')
 pins={'next_no_pause/stage_ubo_beta_1783b2.py':'1f07682987b1bcf1348d716eae8e925822dc29fde179dffba57fb704fe6ed041','sandium_bundle/check_bundle.py':'cc8323f35bc7f4e42bb44ba568b5ff1e382fe4cc0bceb13bbd6cef3db468c9ff','sandium_bundle/reviewed-release.json':'0ecabb70a7772ee8367ccdbd6c0be32dc0017e6eb0a7dff3911e7f6288ef067d','sandium_bundle/payload/NOTICE-uBlock-Origin.txt':'0ad7d999b0443d963c783d2df54aa428fdf217336b5d325ad296d17d017fe843'}
 for path,h in pins.items():need(file_sha(safe(kit,path))==h,'publisher verifier pin drift '+path)
 spec=importlib.util.spec_from_file_location('reviewed_ubo_beta_verifier',kit/'next_no_pause/stage_ubo_beta_1783b2.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
 need(module.verify_apk(kit,o.apk) is True,'publisher RSA verification failed');proof['publisher_rsa_verified']=True
 need(len(g['required_owner_sources'])==len(set(g['required_owner_sources']))==13 and SUPPLEMENTAL_NATIVE_OWNER not in g['required_owner_sources'],'wrong original compiled owner inventory')
 g=dict(g);g['required_owner_sources']=g['required_owner_sources']+[SUPPLEMENTAL_NATIVE_OWNER]
 owners=owner_edge_proofs(src,out,g,post);webui=verify_webui(out,g)
 style=style_compatibility_proof(src,art,a,post)
 scrim=omnibox_scrim_compatibility_proof(src,art,a,post)
 menu=extensions_menu_compatibility_proof(src,art,a,post)
 sequence=sequence_token_compatibility_proof(src,art,a,post)
 sheet=sheet_back_compatibility_proof(src,art,a,post)
 hintmap=client_hint_map_compatibility_proof(src,art,a,post)
 base64=base64_package_proof(root,src,art,a,post)
 graph=base64_graph_proof(src,out,compiled=True);pre=json.loads((art/'base64-native-owner-graph.json').read_text())
 need({k:v for k,v in graph.items() if k not in ('rlib_sha256','rlib_bytes')}==pre,'actual Base64 production graph drift after compile');base64['native_graph']=graph
 order=safe(root,'ci/upgrade159/stage_public_arm64_orderfile_m159.py');need(file_sha(order)==a['pinned_files']['ci/upgrade159/stage_public_arm64_orderfile_m159.py'],'orderfile verifier drift')
 need('SANDIUM_ARM64_ORDERFILE_LINK_FLAGS_VERIFIED=1' in (art/'orderfile-gn.log').read_text(),'missing actual orderfile linker proof')
 subprocess.run([sys.executable,str(order),str(src),'--verify-apk',str(o.apk)],check=True,timeout=120)
 # Independent driver has already verified signature, package, DEX, About, ART.
 # Bind these exact proof artifacts to the actual APK, not merely receipt booleans.
 apk_sha=file_sha(o.apk);signer=(art/'signer.log').read_text();need('SANDIUM_VERIFIED_APK_SIGNER_SHA256='+SIGNER in signer,'missing independent exact authenticated signer')
 artproof=json.loads((art/'art-profile-final-verified.json').read_text());need(artproof['apk_sha256']==apk_sha and artproof['dex_sha256']==a['art']['dex_sha256'] and artproof['roundtrip_coverage']==1.0 and artproof['flags_lost']==0,'missing independent exact final ART proof')
 checkout=os.environ['CIRCLE_SHA1'];need(subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True,timeout=60).strip()==checkout,'checkout mismatch')
 need(subprocess.check_output(['git','-C',str(src),'rev-parse','HEAD'],text=True,timeout=60).strip()==CHROMIUM,'Chromium mismatch')
 receipt={'schema':'sandium-m159-full-feature-proof-v1','checkout':checkout,'chromium':CHROMIUM,'apk_sha256':apk_sha,'apk_signature_verified':True,'apk_signer_sha256':SIGNER,'apk_package':'io.github.sandeepbimt.raws','apk_abis':['arm64-v8a'],'apk_version':'159.0.8154.113','native_art_exact_dex_verified':True,'native_art_roundtrip_coverage':1.0,'native_art_flags_lost':0,'all_reviewed_feature_proofs_verified':True,'official_release':False,'runtime_verified':False,'sandium_about_pipeline_number':int(number),'verified_feature_gate_ids':GATES,'reviewed_source_paths':len(post),'linked_asset_proof':proof,'compiled_native_owners':owners,'base64_compatibility_proof':base64,'style_compatibility_proof':style,'omnibox_scrim_compatibility_proof':scrim,'extensions_menu_compatibility_proof':menu,'sequence_token_compatibility_proof':sequence,'sheet_back_compatibility_proof':sheet,'client_hint_map_compatibility_proof':hintmap,'generated_webui_sha256':webui,'exact_final_art_receipt_sha256':file_sha(art/'art-profile-final-verified.json'),'admitted_postimages_sha256':file_sha(art/'admitted-overlay-postimages.json')}
 o.report.write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n');print('M159_ALL_REVIEWED_SOURCE_AND_LINKED_FEATURE_GATES_VERIFIED',flush=True)
if __name__=='__main__':main()
