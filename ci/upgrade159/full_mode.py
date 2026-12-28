#!/usr/bin/env python3
"""Held M159 driver. Refuse all execution until fully reviewed exact admission exists."""
from __future__ import annotations
import argparse, copy, hashlib, json, os, re, runpy, shutil, stat, subprocess, sys, time, urllib.request, zipfile
from pathlib import Path, PurePosixPath

ROOT=Path(__file__).resolve().parents[2]
HERE=ROOT/'ci/upgrade159'
WORK=ROOT/'work/source'
SRC=WORK/'src'
DEPOT=WORK/'depot_tools'
OUT=SRC/'out/SandiumM159Full'
ART=ROOT/'artifacts/m159-full'
HANDOFF=ROOT/'.m159-slices'
COMPLETED=ROOT/'.m159-completed'
JOB_START=ROOT/'.m159-job-start.json'
PRODUCT='5b15a87df6afb4fdbbe5482f4f9fdc461911e91c'
CHROMIUM='d5259508ce2741a8a95a777bc5322901f84ffbf2'
DEPOT_PIN='f16280dcfa3b87960a46ddd57f019f0f6a66c683'
V8='ac27cdef9f6b34eb0df0842974001cc4fcca4dbc'
SOURCE_RECEIPT='8cb927fc38397c6bccebf3d5e4bd55689bbbf08aa3c319efdf008572f9ed36dd'
SOURCE_MANIFEST='f84204de72b8e9ff065c02fde68dd244f58bbc269f52addd9f18ef728ba80a4c'
SOURCE_READBACK='9bcb6a973d109a424751ab9b2bdaf47e81cedfe8ed9b6e4e6eed5a104c7db7f9'
SOURCE_CACHE='sandium-m159-source-v1-'+CHROMIUM+'-0e761798912093dc26a1def5232b0d05ea8146ba'
MERGE_PARENT='5fc80bef32f4bc92a5fe1d358d1da48dffbd1187'
MERGE_PARENT_TREE='35ab12ac9aa0ca8c0df7360d278f216c0d894bf3'
ARGS_SHA='a507108637e45b5ca1043ba7b006b6f332e5c13ecc60065067c8ed351765d640'
ORDER_STAGE_SHA='ee9d9cfa9aef8c3b361a909859a8f721b965b362f1f86a4ce7b54eb005d1de6b'
SISO_POST='f13ef05b9e26b7f8d242cf5a5cfec7ef566c4b9041965f289c8f7f90f5215dcc'
CLANG='llvmorg-24-init-17044-gc3223914-1'
CLANG_STAMP=CLANG
# M159 uses first-class GCS dependencies, not legacy update.py stamps.
CLANG_PACKAGE_FILES={
    'cr_build_revision':(34,'babf184944698d45ec10dd9d4a46fee40d978bd9959930397d2cc8208bea8fe1'),
    'bin/clang':(112477112,'ce651efa75057a5563ef0ef94e7c0926177cebae1509bde47f115c64910be8f0'),
    'bin/lld':(79076592,'1325ada79528daf49ce22e3481d1b018c671578e3306dd404619324c0aa7724d'),
    'lib/clang/24/lib/linux/libclang_rt.builtins-aarch64-android.a':(1373486,'56e5802ce18a25e093ded98df672337fbca5c5b2202104d7a2169fa79e58fb3b'),
    'lib/clang/24/lib/linux/libclang_rt.asan-aarch64-android.so':(4510448,'f006b33740667ce61ca715a9f590dca44e562e25c89250dcd05fe814864f61f7'),
}
DEPS_SHA='2a585ee0d898b23218933f253fcd25f1910466e1b53921ac36c695dfdf00db9e'
PGO_TOKEN='KMLBYI5RSGeQI-UkbFzNRoitso6HABIzACTi7fW24LcC'
ORDERFILE_COMPILER_POST='7c53cdb496bce85874d556922616a593d5220343bd9c32bba431e5573a05a425'
ABOUT_REL='chrome/android/java/res/xml/about_chrome_preferences.xml'
SIGNER='32a2fc74d731105859e5a85df16d95f102d85b22099b8064c5d8915c61dad1e0'
PACKAGE='io.github.sandeepbimt.raws'
VERSION_CODE='815411374'
SIGNING_GRAPH_SHA='e463c070a8f099ca1e5372337defa685ce726f391e6b1ded8a8ffeb0cf9c2c33'
ABOUT_STAGE_SHA='f358a6053b0b8213c7cf9bb654fe6d071b1aaa0ab0d9d408be0824de20468c3c'
ABOUT_VERIFIER_SHA='cb37adcf8d8c13898ce8b3c36b04a24ff3162a47891ae47fb3e565be648c6fa5'
DEX_EXPORT_SHA='fcda12d06295db5a25d73df7a715a214ccbd0e443860f9575d1b20c7b1b6fb2c'
ART_HELPER_SHA='a7816817e7099c516dfe6830f8fb16112c08664d3fa7970151c40cae4d46592f'
ART_STAGE_SHA='50d32f8a11e2c63ddfb314299c42c52d240e9f2c0fd45267be7af184234a3b29'
OWNER_RESOLVER_SHA='567828ce7ec713c0c3bb37574e67e33657a54840266835094284511dde751d06'
FULL_WORKSPACE_BACKUP_SHA='d1c836bb6479a0cd3a2386441525482db6c9301a4672f0e708d8dceb6761a7ee'
FINAL_VERIFIER_SHA='75e2d64260f2f5e5a641d42b28ec74b4a7db23efa648e6dc38ec3d19ac133516'
PRIOR_GATES_SHA='bdd57e4776dbf30bad9f3aea16837ee661246fd99eb1ada2399e6da94dbabd9f'
BRANCH='experiment/sandium-m159-full-dec28'
DEX_JOB='m159-dex-only'
FULL_JOB='m159-full-slice'
DEX_TARGET='//chrome/android:chrome_public_apk__final_dex'
APK_TARGET='chrome_public_apk'
LAST=4
# Intentionally impossible until complete #2027 export, all reviewed conflicts,
# #2028 successor admission, and exact feature/ART verification are available.
ADMISSION_SHA='566917731554d171d01c961eed80e3570b8f4084f1b3d60885bf9d10bf22e6d2'
CONFIG_BLOB='2ac3d55f6ce799dd3efe096c54ef2376a91ad918'
APPROVED_PARENT='5765465e29ff8aae6462c4347276d7a60b840327'
APPROVED_DEX_DIAGNOSTIC='c33fe569d1a2ee3114af38da0b95e0f8341bdcb5'
APPROVED_PARENT_TREE='edfd3f95489b69264e62705b5ebcc0aebc6924fc'
ALLOWED_DELTA={'M\tci/upgrade159/full_admission.json', 'M\tci/upgrade159/full_mode.py', 'M\tci/upgrade159/full_workspace_backup.py'}
M159_COMPAT_FIXES=[{'id': 'm159_adblock_cxx_crate_name_api', 'path': 'brave/components/brave_shields/core/common/adblock/rs/BUILD.gn', 'pre_sha256': '05b9eed72605aba3e4c91412d397428cee954e6bce43168d69a535a8ed4c04ee', 'post_sha256': 'd035302ffb0180890585384b335ac412c6505f836b4537164a7e780cb803ecbe', 'mode': 420, 'crate': 'adblock_cxx'}]
M159_BASE64_COMPAT={'id': 'm159_base64_v0_22_exact_compat', 'archive_path': 'ci/upgrade159/base64-v0_22-reviewed.zip', 'archive_sha256': 'f0a89acb1ba599d34cd7cc35aa36a789a04b1301658a4c6d58071487ec5d5d6b', 'archive_bytes': 106615, 'manifest_sha256': 'b0b686a915f05bad9713b5c0f5d532e101226583a289fb1f37d785a0567189e8', 'vendor_tree_git_sha1': '112a8043bf2e14211c527faba34ce2c38d2bbe70', 'existing_wrapper_sha256': '5bc8c194a191b320c5e7123a46a4bedabf9b35d25adeb5c420f7364be1c1cba6', 'existing_wrapper_post_sha256': 'c4917b05f3187a4ab6be547d007dcb6bb4ebd6829827b7d9fec14140e8db55dc', 'added_source_paths': 40, 'product_entry_count': 42, 'existing_readme_sha256': '279cd7861ae5c5730287a77ed56201e15e0381bc9613039dd82a0b8b990a3964', 'existing_readme_post_sha256': '0de07231b99facaaa5591b8fab44c5966868e1064e97601a70f532662318523c'}
M159_STYLE_COMPAT=[{'path': 'cc/input/browser_controls_offset_manager_client.h', 'pre_sha256': 'ca0b4dfba7c4db1a8cf735d56cd6a1d9aa683231ed1d2610e883a1d22d4ea358', 'post_sha256': 'eeb2c94fdb5236480a9793f3af258c03d531a85a157df88e655bc2cc756d1640', 'overlay_mode': 436, 'stock_git_blob': None, 'old': '  virtual base::TimeDelta CurrentFrameInterval() const { return {}; }\n', 'new': '  virtual base::TimeDelta CurrentFrameInterval() const;\n'}, {'path': 'cc/input/browser_controls_offset_manager.cc', 'pre_sha256': '3279efbc161e2936a46929ec10c1f3f217fb191fdb7e68a56e733b0b634b6756', 'post_sha256': '0b2adca68c1d88dfdbb821a7d31e280aa32cfa926959e098a0fc0286fd013e8c', 'overlay_mode': 436, 'stock_git_blob': None, 'old': '}  // namespace\n\n// static\nstd::unique_ptr<BrowserControlsOffsetManager>', 'new': '}  // namespace\n\nbase::TimeDelta BrowserControlsOffsetManagerClient::CurrentFrameInterval() const {\n  return {};\n}\n\n// static\nstd::unique_ptr<BrowserControlsOffsetManager>'}, {'path': 'cc/trees/layer_tree_host_impl.h', 'pre_sha256': '8a50237074125dc7db1f03ca159b0ac8b8ae18a33bccd2dd8d4b9e675946f1e0', 'post_sha256': 'a32bc8deafaf94e828cb5789dbcbc2248d9e0149cffdb45f301259517a7cb0e0', 'overlay_mode': 436, 'stock_git_blob': None, 'old': '  base::TimeDelta CurrentFrameInterval() const override {\n    return CurrentBeginFrameInterval();\n  }\n', 'new': '  base::TimeDelta CurrentFrameInterval() const override;\n'}, {'path': 'cc/trees/layer_tree_host_impl.cc', 'pre_sha256': 'bbc3c5dd87f12c3c54948246dab02dc3d5b73488c7a5bb149a3da945fdc412cf', 'post_sha256': '7137165430f2affc8541e263cfe600565562c3f0f97cdaa4e72470b837223cb9', 'overlay_mode': None, 'stock_git_blob': '1b88721d6ea675528326309ed8f54795500d6dbd', 'old': 'base::TimeDelta LayerTreeHostImpl::CurrentBeginFrameInterval() const {\n  return current_begin_frame_tracker_.Interval();\n}\n\n', 'new': 'base::TimeDelta LayerTreeHostImpl::CurrentBeginFrameInterval() const {\n  return current_begin_frame_tracker_.Interval();\n}\n\nbase::TimeDelta LayerTreeHostImpl::CurrentFrameInterval() const {\n  return CurrentBeginFrameInterval();\n}\n\n'}]
M159_OMNIBOX_SCRIM_COMPAT={'path': 'chrome/browser/ui/android/omnibox/java/src/org/chromium/chrome/browser/omnibox/LocationBarFocusScrimHandler.java', 'pre_sha256': 'dd18c6f89e41f7454059f00bb78872d450681f69e4d3137e25983d92583b0fc7', 'post_sha256': '6cd81f502e4deaa80d19d34c057f32d9fa38e70bc11707d6822344e6014bca8d', 'mode': 436, 'old': '                && !mLocationBarDataProvider.isIncognitoBranded()\n', 'new': '                && !mResourceProvider.isIncognito()\n'}
M159_SHEET_BACK_COMPAT=[{'path': 'chrome/android/java/src/org/chromium/chrome/browser/settings/RawsGlobalShieldSheet.java', 'pre_sha256': '03499ae5f61d2999c4936a59c5fcdcd881382c1421f2b136d7b440d6681b37e6', 'post_sha256': 'cb17f448ceb975d4f825361fe6bae58f64fe7306cd355940e26dd4922464d867', 'mode': 436, 'changes': [{'old': 'import org.chromium.components.browser_ui.bottomsheet.BottomSheetController;\n', 'new': 'import org.chromium.components.browser_ui.bottomsheet.BottomSheetController;\nimport org.chromium.components.browser_ui.bottomsheet.BottomSheetType;\n'}, {'old': '    @Override public int getPriority() { return ContentPriority.LOW; }\n', 'new': '    @Override public int getPriority() { return ContentPriority.LOW; }\n    @Override public BottomSheetType getSheetType() { return new BottomSheetType.Builder().build(); }\n'}]}, {'path': 'chrome/android/java/src/org/chromium/chrome/browser/toolbar/ToolbarManager.java', 'pre_sha256': 'ca3b029904ebe56045f50c6a68faf880df19b4233dee1b5bd4494f266b69f490', 'post_sha256': 'bab2c6d2c92882d7f841792c8e30d353f9927e044bf7fd990c1eb9b0e2393b48', 'mode': 436, 'changes': [{'old': '                // If Home committed during the gesture, cancel the old web preview before Back.\n                mHandler.onBackCancelled(mIsGestureMode);\n', 'new': '                // If Home committed during the gesture, cancel the old web preview before Back.\n                mHandler.onBackCancelled();\n'}]}]
M159_CLIENT_HINT_MAP_COMPAT=[{'path': 'content/browser/client_hints/client_hints.cc', 'pre_sha256': '564d09348849564a4c8ec356ea6055b8ba3b1b27f1ff548b31a726744301e169', 'post_sha256': '36317c96b80e6d8f45ff117285403f3bfd0f17ad9c5d4738c982ea83c6022839', 'mode': 384, 'changes': [{'old': '    for (const auto& item : network::GetClientHintToNameMap()) {\n', 'new': '    for (const auto& item : network::kClientHintToNameMap) {\n'}]}, {'path': 'content/browser/renderer_host/navigation_request.cc', 'pre_sha256': '97665554dc20ae137ab3196a73418fdf7950615b26cc95e7757291a0568431e3', 'post_sha256': '0cdb8ca61a28564dd61a91436190a1309e15d52e841add5ee1903502d8a302fd', 'mode': 384, 'changes': [{'old': '  for (const auto& item : network::GetClientHintToNameMap()) {\n', 'new': '  for (const auto& item : network::kClientHintToNameMap) {\n'}]}]
M159_SEQUENCE_TOKEN_COMPAT={'path': 'base/task/thread_pool/task_tracker.cc', 'pre_sha256': '15469532c5e6b54721430de369e743c7bfdb18995ebf2b24ab48086973798920', 'post_sha256': 'e427900fca8c728bfb49072181b66b5fea55aab6257cfd69d3a59f1503246c79', 'mode': 436, 'changes': [{'old': '#include <atomic>\n', 'new': '#include <atomic>\n#include <cstdint>\n'}, {'old': '  int token_ = -1;\n', 'new': '  int64_t token_ = -1;\n'}]}
M159_EXTENSIONS_MENU_COMPAT={'path': 'chrome/browser/ui/android/toolbar/java/src/org/chromium/chrome/browser/toolbar/extensions/ExtensionsMenuMediator.java', 'pre_sha256': 'bc6ab67719991d5155d2d51a6fca0614e1cbe933c96a5c0b4cb8163a55a14b93', 'post_sha256': '05acfff489a67bd5057616f31d6f22181c21620fc01a81d819a511cacc3b9114', 'mode': 436, 'old': 'import org.chromium.chrome.browser.ui.extensions.MenuEntryState;\n', 'new': 'import org.chromium.chrome.browser.ui.extensions.ExtensionsMenuTypes.MenuEntryState;\n'}
HEX=re.compile(r'[a-f0-9]{64}\Z')
MODESET={0o600,0o644,0o664,0o755}
PORT_ONLY_EXPECTED={
    'chrome/browser/tab_ui/android/java/src/org/chromium/chrome/browser/tab_ui/undo_tab_close_snackbar/UndoBarController.java',
    'cc/input/browser_controls_offset_manager.h',
    'cc/input/browser_controls_offset_manager_client.h',
    'cc/trees/layer_tree_host_impl.h',
}
COMPANION_SUPPORT='cc/input/browser_controls_offset_manager.cc'


def need(v,m):
    if not v:raise ValueError(m)
def digest(b):return hashlib.sha256(b).hexdigest()
def sha(p):
    need(p.is_file() and not p.is_symlink(),'expected regular file: '+str(p))
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def verify_clang_package(root):
    need(root.is_dir() and not root.is_symlink(),'missing official M159 first-class GCS toolchain')
    for rel,(size,digest) in CLANG_PACKAGE_FILES.items():
        p=root/rel
        need(p.is_file() and not p.is_symlink() and p.stat().st_size==size and sha(p)==digest,'wrong exact M159 Clang/Android runtime file '+rel)
    for rel,target in {'bin/clang++':'clang','bin/ld.lld':'lld'}.items():
        p=root/rel
        need(p.is_symlink() and os.readlink(p)==target and p.resolve()==root/'bin'/target,'wrong exact M159 Clang/linker alias '+rel)
    need((root/'cr_build_revision').read_text()==CLANG+'\n','wrong official M159 GCS stamp')
    print('M159_CLANG_GCS_HOST_AND_ANDROID_RUNTIME_VERIFIED '+CLANG,flush=True)
def git(p,*a,timeout=120):
    return subprocess.check_output(['git','-C',str(p),*a],text=True,timeout=timeout).strip()
def safe_path(root,name):
    need(isinstance(name,str) and name and '\\' not in name and '\0' not in name,'invalid source path')
    r=PurePosixPath(name)
    need(not r.is_absolute() and r.as_posix()==name and not any(x in {'.','..','.git','out'} for x in r.parts),'unsafe source path '+name)
    p=root
    for part in r.parts:
        p=p/part;need(not p.is_symlink(),'symlink traversal '+name)
    need(p.resolve().is_relative_to(root.resolve()),'path escapes checkout')
    return p

def load_json(p):
    return json.loads(p.read_bytes())

def gate():
    need(ADMISSION_SHA and CONFIG_BLOB and APPROVED_PARENT and APPROVED_PARENT_TREE and ALLOWED_DELTA,'HOLD: exact reviewed M159 build admission is not pinned')
    need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2','wrong experiment project/branch')
    need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'signing credentials prohibited')
    mode=os.environ.get('M159_MODE');n=int(os.environ.get('M159_SLICE','0'))
    job=os.environ.get('CIRCLE_JOB')
    need((mode=='dex' and n==1 and job in (DEX_JOB,'m159-build')) or (mode=='full' and 1<=n<=LAST and job in (FULL_JOB,FULL_JOB+'-'+str(n),'m159-build')),'wrong build mode/slice/job')
    head=git(ROOT,'rev-parse','HEAD');need(head==os.environ['CIRCLE_SHA1'] and git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,APPROVED_PARENT] and git(ROOT,'rev-parse',APPROVED_PARENT+'^{tree}')==APPROVED_PARENT_TREE,'wrong reviewed direct parent')
    need(git(ROOT,'rev-parse',head+':.circleci/config.yml')==CONFIG_BLOB and set(git(ROOT,'diff','--no-renames','--name-status',APPROVED_PARENT,head).splitlines())==ALLOWED_DELTA,'wrong config/reviewed file delta')
    path=HERE/'full_admission.json';need(sha(path)==ADMISSION_SHA,'wrong exact build admission')
    a=load_json(path)
    need(a['schema']=='sandium-m159-full-admission-v1' and a['approved'] is True and a['mode']==mode and a['product_parent']==PRODUCT and a['chromium']==CHROMIUM and a['source_readback_sha256']==SOURCE_READBACK and a['source_receipt_sha256']==SOURCE_RECEIPT and a['source_manifest_sha256']==SOURCE_MANIFEST,'wrong exact admission provenance')
    need(a['overlay_complete'] is True and not a['unresolved_export_paths'] and a['all_conflicts_reviewed'] is True and a['base_coverage_reviewed'] is True and a['original_export_file_count']==2513,'incomplete overlay is not build admission')
    recpath=safe_path(ROOT,a['reviewed_overlay']['receipt_path']);need(sha(recpath)==a['reviewed_overlay']['receipt_sha256'],'wrong exact reviewed overlay package receipt')
    rec=load_json(recpath)
    expected={'schema':'sandium-m159-reviewed-overlay-package-v1','feature_export_sha256':a['feature_export_sha256'],'merge_plan_sha256':a['merge_plan_sha256'],'resolution_sha256':a['resolution_sha256'],'original_complete_merge_plan_sha256':a['original_complete_merge_plan_sha256'],'overlay_sha256':a['reviewed_overlay']['sha256'],'overlay_bytes':a['reviewed_overlay']['bytes'],'source_paths':a['overlay_file_count'],'original_source_paths':2513,'conflicts_resolved':a['conflict_count'],'base_path_count':2032,'port_only_paths':a['port_only_paths'],'compile_attempted':False,'apk_produced':False}
    need(all(rec.get(k)==v for k,v in expected.items()),'wrong exact complete reviewed overlay receipt')
    need(a['m159_compatibility_fixes']==M159_COMPAT_FIXES,'unreviewed M159 compatibility correction')
    need(a['m159_base64_compatibility']==M159_BASE64_COMPAT and a['compatibility_additions_count']==40,'unreviewed exact Base64 compatibility package')
    need(a['m159_style_compatibility']==M159_STYLE_COMPAT and a['style_compatibility_added_paths']==1,'unreviewed exact M159 style compatibility')
    need(a['m159_omnibox_scrim_compatibility']==M159_OMNIBOX_SCRIM_COMPAT,'unreviewed exact M159 omnibox scrim provider correction')
    need(a['m159_extensions_menu_compatibility']==M159_EXTENSIONS_MENU_COMPAT,'unreviewed exact M159 extensions menu nested type correction')
    need(a['m159_sequence_token_compatibility']==M159_SEQUENCE_TOKEN_COMPAT,'unreviewed exact M159 sequence token width correction')
    need(a['m159_sheet_back_compatibility']==M159_SHEET_BACK_COMPAT,'unreviewed exact M159 sheet and back API correction')
    need(a['m159_client_hint_map_compatibility']==M159_CLIENT_HINT_MAP_COMPAT,'unreviewed exact M159 client hint map API correction')
    minimum={'upstream.lock.json','ci/args.gn','ci/experiments/raws-1538-ubo-apk/args.gn.fragment','ci/experiments/raws-1538-ubo-apk/slice_state.py','tools/ci_remote.py','tools/source_compat.py','tools/ci_official.py','tools/ci_compile.py','tools/raw.py','ci/upgrade159/source_readback_2021.py','ci/upgrade159/source_shards.py','ci/upgrade159/source_preflight.py','ci/upgrade159/source_lock.json','ci/upgrade159/source_receipt_2021.json','ci/upgrade159/source_readback_2025.json','.circleci/scripts/sandium-checkpoint-shards.py','ci/upgrade159/merge_feature_overlay.py','ci/upgrade159/stage_public_arm64_orderfile_m159.py'}
    need(minimum<=set(a['pinned_files']),'missing exact infrastructure pins')
    for name,h in a['pinned_files'].items():need(HEX.fullmatch(h) and sha(safe_path(ROOT,name))==h,'wrong reviewed build input '+name)
    need(a['args_sha256']==ARGS_SHA and str(a['version_code'])==VERSION_CODE,'unreviewed effective GN args/versionCode')
    need(a['about_stage']['sha256']==ABOUT_STAGE_SHA and a['about_stage']['merged_pre_sha256']=='289a66df57ac176671b3e597524970d0644c81ceda377f972427cb3185815963','wrong exact M159 About adapter')
    if mode=='full':
        need(a['art']['approved'] is True and a['art']['target_dex_receipt_sha256'] and a['art']['exact_profile_input_sha256'],'HOLD: fresh M159 DEX/ART proof absent')
        need(a['final_verifier']['approved'] is True and a['final_verifier']['sha256']==FINAL_VERIFIER_SHA and a['final_verifier']['owner_resolver']['sha256']==OWNER_RESOLVER_SHA and a['pinned_files'][a['final_verifier']['prior_gates_path']]==PRIOR_GATES_SHA,'HOLD: all-feature production verifier absent or drifted')
        need(a.get('full_workspace_backup')=={'approved':True,'schema':'sandium-m159-full-workspace-v1','workers':8} and a['pinned_files']['ci/upgrade159/full_workspace_backup.py']==FULL_WORKSPACE_BACKUP_SHA,'HOLD: full workspace backup is not reviewed/admitted')
        need(a['art']['embedded_profile_policy']=='independent_candidate_dex_regeneration' and a['art']['diagnostic_checkout']==APPROVED_DEX_DIAGNOSTIC,'wrong fresh candidate-derived ART admission')
        need(a['signing_graph_verifier']['sha256']==SIGNING_GRAPH_SHA and a['art']['stage']['sha256']==ART_STAGE_SHA and a['pinned_files'][a['art']['helper_path']]==ART_HELPER_SHA and a['about_binary_verifier']['sha256']==ABOUT_VERIFIER_SHA,'wrong exact M159 signing/ART/About verification adapters')
    else:
        need(a['dex_export']['verifier']['sha256']==DEX_EXPORT_SHA and a['dex_export']['profile_helper']['sha256']==ART_HELPER_SHA,'wrong exact M159 DEX export adapters')
    return head,mode,n,a


def trusted_source(a):
    import source_readback_2021 as rb
    rec,lock=rb.trusted_inputs()
    p=HERE/'source_readback_2025.json';need(sha(p)==SOURCE_READBACK,'wrong #2025 exact verified readback proof')
    proof=load_json(p)
    need(proof['verified'] is True and proof['fresh_worker_restored'] is True and proof['root_tracked_clean'] is True and not proof['compile_attempted'] and proof['physical_key']==SOURCE_CACHE and proof['manifest_sha256']==SOURCE_MANIFEST and proof['source_receipt_sha256']==SOURCE_RECEIPT,'wrong source readback identity')
    need(not WORK.exists() and sha(rb.MANIFEST)==SOURCE_MANIFEST,'wrong immutable source archive or preexisting checkout')
    subprocess.run([sys.executable,'-u',str(HERE/'source_shards.py'),'restore','--root',str(ROOT)],check=True,timeout=1200)
    for p,h in [(SRC,CHROMIUM),(DEPOT,DEPOT_PIN),(SRC/'v8',V8)]:need(git(p,'rev-parse','HEAD')==h,'source head mismatch')
    for row in lock['reviewed_source_files']:
        p=safe_path(SRC,row['path']);need(sha(p)==row['sha256'] and p.stat().st_size==row['bytes'],'source pin mismatch '+row['path'])
    need(not (SRC/'out').exists() and not (SRC/'brave').exists(),'source checkpoint is not pristine M159')
    # Full stock root cleanliness is already independently proven by #2025;
    # the exact #2021 manifest and all shard hashes are verified upon restore.
    print('M159_VERIFIED_IMMUTABLE_SOURCE_RESTORED',flush=True)
    # Only local downloaded archive files can be removed after exact restore;
    # remote cache remains immutable. Avoid doubling disk use during build.
    shutil.rmtree(rb.SHARDS);rb.MANIFEST.unlink()
    return rec,lock


def download_overlay(a,dest):
    src=a['reviewed_overlay']
    url=src['url'];size=src['bytes'];h=src['sha256']
    need(re.fullmatch(r'https://output\.circle-artifacts\.com/output/job/[a-f0-9-]{36}/artifacts/0/[A-Za-z0-9_.\-/]+\.zip',url) and isinstance(size,int) and 0<size<=512*1024**2 and HEX.fullmatch(h),'invalid reviewed overlay artifact pin')
    with urllib.request.urlopen(url,timeout=180) as response,dest.open('xb') as f:
        total=0
        while b:=response.read(1024*1024):
            total+=len(b);need(total<=size,'oversize reviewed overlay');f.write(b)
    need(total==size and sha(dest)==h,'wrong reviewed overlay bytes')



def original_plan_proof(plan,a,fixture=False):
    count=a['original_export_file_count'] if fixture else 2513
    ports=plan['port_only_paths']
    need(plan['original_export_file_count']==count and plan['original_complete_merge_plan_sha256']==a['original_complete_merge_plan_sha256'] and ports==a['port_only_paths'] and len(ports)==len(set(ports)),'wrong exact original plan/port-only provenance')
    need(set(ports)=={v['path'] for v in plan['files'] if v['classification']=='port_only_compatibility'} and len(plan['files'])==count+len(ports),'wrong original/port-only path inventory')
    if not fixture:need(set(ports)==PORT_ONLY_EXPECTED,'unexpected exact M159 port-only companion set')
    actual={}
    for v in plan['files']:actual[v['classification']]=actual.get(v['classification'],0)+1
    need(actual==plan['counts'],'wrong exact plan classification counts')
    original=copy.deepcopy(plan)
    original['files']=[v for v in original['files'] if v['classification']!='port_only_compatibility']
    for k in ('original_export_file_count','original_complete_merge_plan_sha256','port_only_paths'):del original[k]
    original['counts'].pop('port_only_compatibility',None)
    raw=(json.dumps(original,sort_keys=True,indent=2)+'\n').encode()
    need(digest(raw)==a['original_complete_merge_plan_sha256'],'original complete plan bytes not exactly reconstructed')


def verify_port_only(src,row,review,allrows,conflicts,fixture=False):
    name=row['path'];need(row['old_sha256'] is None and row['feature_sha256'] is None and row.get('evidence'),'wrong explicit port-only row '+name)
    need(review['decision'] in ('reviewed_owner_relocation','reviewed_api_companion') and review['upstream_sha256']==row['upstream_sha256'] and review['merged_sha256']==row['merged_sha256'],'wrong exact port-only review '+name)
    if row['upstream_sha256'] is not None:
        blob=review.get('upstream_git_blob');need(isinstance(blob,str) and re.fullmatch(r'[a-f0-9]{40}',blob),'missing exact port-only stock Git blob '+name)
        if not fixture:
            actual=git(src,'ls-tree','HEAD','--',name)
            need(actual.split('\t',1)[0] in ('100644 blob '+blob,'100755 blob '+blob),'wrong actual stock port-only Git identity '+name)
    else:
        need(review.get('upstream_git_blob') is None,'unexpected absent port-only Git blob')
        if not fixture:need(not git(src,'ls-tree','HEAD','--',name),'port-only addition collides with stock Git entry')
    if review['decision']=='reviewed_owner_relocation':
        old=review['supersedes']
        need(row['supersedes_export_path']==old and old in allrows and old in conflicts and conflicts[old]['merged_sha256'] is None and conflicts[old]['merged_mode'] is None,'old relocated owner was not explicitly removed '+name)
    else:
        supported=review['supports_export_path']
        need(row['supports_export_path']==supported and supported in allrows and allrows[supported]['classification']!='port_only_compatibility' and row['upstream_sha256'] is not None and row['merged_sha256'] is not None,'wrong existing-owner companion support '+name)
        if not fixture:need(supported==COMPANION_SUPPORT and name in PORT_ONLY_EXPECTED,'wrong exact native companion relationship')
        need(review.get('evidence') or row.get('evidence'),'missing reviewed companion evidence '+name)


def apply_reviewed_overlay(src,zpath,a,fixture=False):
    """Consume complete merge plan plus explicit conflict/base review; never infer a conflict."""
    need(sha(zpath)==a['reviewed_overlay']['sha256'],'wrong overlay package')
    with zipfile.ZipFile(zpath) as z:
        names=z.namelist();need(len(names)==len(set(names)) and {'merge-plan.json','resolutions.json'}<=set(names),'wrong overlay inventory')
        for k in ('merge-plan.json','resolutions.json'):need(z.getinfo(k).file_size<=32*1024**2,'oversize overlay metadata')
        raw=z.read('merge-plan.json');rraw=z.read('resolutions.json')
        need(digest(raw)==a['merge_plan_sha256'] and digest(rraw)==a['resolution_sha256'],'wrong exact reviewed merge/resolution bytes')
        p=json.loads(raw);r=json.loads(rraw)
        need(p['schema']=='sandium-m159-feature-merge-plan-v2' and p['product_parent']==PRODUCT and p['target']==CHROMIUM and p['overlay_sha256']==a['feature_export_sha256'] and p['review_only_incomplete_source'] is False and not p['unresolved_export_paths'] and not p['source_modified'] and not p['compile_attempted'] and not p['apk_produced'],'incomplete/wrong merge plan')
        need(r['schema']=='sandium-m159-reviewed-resolutions-v1' and r['merge_plan_sha256']==a['merge_plan_sha256'] and r['feature_export_sha256']==a['feature_export_sha256'],'wrong resolution provenance')
        original_plan_proof(p,a,fixture)
        need(set(r['port_only_reviews'])==set(a['port_only_paths']),'missing/extra exact port-only review')
        allrows={v['path']:v for v in p['files']}
        for name in a['port_only_paths']:verify_port_only(src,allrows[name],r['port_only_reviews'][name],allrows,r['conflicts'],fixture)
        need(set(r['conflicts'])==set(p['conflicts'])=={v['path'] for v in p['files'] if v['classification']=='conflict'} and set(r['base_reviews'])==set(p['base_paths_requiring_review'])=={v['path'] for v in p['base_recipe_coverage'] if v['status']!='accounted'},'missing/extra conflict or base review')
        need(sum(x.file_size for x in z.infolist())<=1024**3,'oversize uncompressed approved overlay')
        need(len(p['base_recipe_coverage'])==(a['base_path_count'] if fixture else 2032) and len({v['path'] for v in p['base_recipe_coverage']})==len(p['base_recipe_coverage']),'wrong base feature coverage')
        for k,v in r['base_reviews'].items():need(v['decision'] in ('retained','explicit_reviewed_reversal') and v['evidence'],'unreviewed base feature '+k)
        need(len(p['files'])==a['overlay_file_count'] and len({v['path'] for v in p['files']})==len(p['files']),'wrong complete overlay inventory')
        expected={'merge-plan.json','resolutions.json'};rows=[]
        for v in p['files']:
            name=v['path'];dest=safe_path(src,name);up=v['upstream_sha256'];upmode=v['upstream_mode']
            need((dest.is_file() and sha(dest)==up and stat.S_IMODE(dest.stat().st_mode)==upmode) if up is not None else not dest.exists(),'upstream preimage/mode mismatch '+name)
            if v['classification']=='conflict':
                chosen=r['conflicts'][name];need(chosen['decision']=='resolved' and chosen['evidence'],'unreviewed conflict '+name)
                final,mode=chosen['merged_sha256'],chosen['merged_mode']
            else:
                need(name not in r['conflicts'],'unexpected conflict substitution '+name)
                final,mode=v['merged_sha256'],v['merged_mode']
            if final is not None:
                need(HEX.fullmatch(final) and mode in MODESET,'wrong merged hash/mode '+name)
                member='blobs/'+final;expected.add(member);need(z.getinfo(member).file_size<=64*1024**2 and digest(z.read(member))==final,'wrong merged blob '+name)
            else:need(mode is None,'deletion has unexpected mode '+name)
            rows.append((name,dest,final,mode))
        need(set(names)==expected,'extra/unreferenced overlay member')
        # All source preimages and final bytes validated before first write.
        for name,dest,final,mode in rows:
            if final is None:
                if dest.exists():dest.unlink()
            else:
                dest.parent.mkdir(parents=True,exist_ok=True);safe_path(src,name)
                tmp=dest.with_name(dest.name+'.m159-admitted.tmp');need(not tmp.exists() and not tmp.is_symlink(),'unexpected staging path')
                with tmp.open('xb') as f:f.write(z.read('blobs/'+final))
                tmp.chmod(mode);tmp.replace(dest)
        for name,dest,final,mode in rows:
            need((dest.is_file() and sha(dest)==final and stat.S_IMODE(dest.stat().st_mode)==mode) if final is not None else not dest.exists(),'merged postimage mismatch '+name)
    print('M159_COMPLETE_REVIEWED_OVERLAY_APPLIED '+str(len(rows)),flush=True)
    return [(name,final,mode) for name,_,final,mode in rows]


def apply_m159_base64_compat(src,rows,a,artifact,archive=None):
    v=a['m159_base64_compatibility'];need(v==M159_BASE64_COMPAT and a['compatibility_additions_count']==40,'wrong exact Base64 compatibility manifest')
    archive=archive or safe_path(ROOT,v['archive_path'])
    need(archive.stat().st_size==v['archive_bytes'] and sha(archive)==v['archive_sha256'],'wrong exact Base64 package bytes')
    prior={n:(h,m) for n,h,m in rows};fixed=list(rows);proof=[]
    wrapper='brave/third_party/rust/base64/v0_22/BUILD.gn'
    vendor='brave/third_party/rust/chromium_crates_io/vendor/base64-v0_22/'
    readme='brave/third_party/rust/base64/v0_22/README.chromium'
    with zipfile.ZipFile(archive) as z:
        names=z.namelist();need(len(names)==len(set(names)) and len(names)==v['product_entry_count']+1 and z.testzip() is None,'wrong Base64 archive inventory')
        mraw=z.read('review-manifest.json');need(digest(mraw)==v['manifest_sha256'],'wrong exact Base64 source review manifest')
        m=json.loads(mraw);need(m['vendor_tree_git_sha1']==v['vendor_tree_git_sha1'] and m['existing_wrapper_sha256']==v['existing_wrapper_sha256'],'wrong Base64 old source identity')
        products=m['files'];need(len(products)==v['product_entry_count'] and len({r['path'] for r in products})==len(products) and set(names)=={'review-manifest.json',*(r['path'] for r in products)},'wrong Base64 product paths')
        need(sum(r['path'].startswith(vendor) for r in products)==40 and {r['path'] for r in products if not r['path'].startswith(vendor)}=={wrapper,readme},'wrong exact Base64 destination scope')
        # Validate every path, extracted hash, Git blob identity, and actual preimage before write.
        staged=[]
        for r in products:
            name=r['path'];dest=safe_path(src,name);b=z.read(name)
            need(r['mode'] in MODESET and len(b)==r['bytes'] and digest(b)==r['sha256'],'wrong Base64 source blob '+name)
            need(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==r['git_blob'],'wrong reviewed Base64 Git blob '+name)
            if name==wrapper:
                need(r['pre_sha256']==v['existing_wrapper_sha256'] and r['sha256']==v['existing_wrapper_post_sha256'] and prior.get(name)==(r['pre_sha256'],r['mode']) and sha(dest)==r['pre_sha256'] and stat.S_IMODE(dest.stat().st_mode)==r['mode'],'wrong admitted Base64 wrapper preimage')
            elif name==readme:
                # The package originally tagged README as new, but the exact
                # admitted overlay already contains reviewed licensing metadata.
                # Admit only the exact known preimage and reviewed corrected
                # provenance/LICENSE path, never a generic overwrite.
                need(r['pre_sha256'] is None and r['sha256']==v['existing_readme_post_sha256'] and prior.get(name)==(v['existing_readme_sha256'],r['mode']) and sha(dest)==v['existing_readme_sha256'] and stat.S_IMODE(dest.stat().st_mode)==r['mode'],'wrong admitted Base64 README preimage')
            else:
                need(r['pre_sha256'] is None and name.startswith(vendor) and name not in prior and not dest.exists(),'Base64 compatibility would overwrite existing source '+name)
            staged.append((r,dest,b))
        for r,dest,b in staged:
            name=r['path'];dest.parent.mkdir(parents=True,exist_ok=True);safe_path(src,name)
            tmp=dest.with_name(dest.name+'.m159-base64.tmp');need(not tmp.exists() and not tmp.is_symlink(),'unexpected Base64 staging path')
            with tmp.open('xb') as f:f.write(b)
            tmp.chmod(r['mode']);tmp.replace(dest)
            need(sha(dest)==r['sha256'] and stat.S_IMODE(dest.stat().st_mode)==r['mode'],'Base64 postimage drift')
            if name==wrapper:fixed[fixed.index((name,r['pre_sha256'],r['mode']))]=(name,r['sha256'],r['mode'])
            elif name==readme:fixed[fixed.index((name,v['existing_readme_sha256'],r['mode']))]=(name,r['sha256'],r['mode'])
            else:fixed.append((name,r['sha256'],r['mode']))
            proof.append(r)
    need(len(fixed)==len(rows)+v['added_source_paths'] and len({x[0] for x in fixed})==len(fixed),'wrong Base64 supplemental source coverage')
    (artifact/'m159-base64-compatibility.json').write_text(json.dumps({'archive_sha256':v['archive_sha256'],'manifest_sha256':v['manifest_sha256'],'vendor_tree_git_sha1':v['vendor_tree_git_sha1'],'existing_wrapper_replaced':1,'existing_readme_replaced':1,'existing_readme_pre_sha256':v['existing_readme_sha256'],'existing_readme_post_sha256':v['existing_readme_post_sha256'],'added_source_paths':40,'entries':proof},sort_keys=True,indent=2)+'\n')
    print('M159_EXACT_BASE64_0_22_1_COMPATIBILITY_STAGED 42',flush=True)
    return sorted(fixed,key=lambda r:r[0])

def apply_m159_style_compat(src, rows, a, artifact, fixture=False):
    need(a['m159_style_compatibility']==M159_STYLE_COMPAT and a['style_compatibility_added_paths']==1,'wrong exact M159 style compatibility')
    fixed=list(rows); prior={n:(h,m) for n,h,m in fixed}; staged=[]; proof=[]
    need(len(prior)==len(fixed),'duplicate admitted source paths')
    # The strict Chromium plugin requires nonempty virtual methods to live
    # out-of-line. Relocate only their identical bodies in existing cc owners.
    for v in M159_STYLE_COMPAT:
        name=v['path']; p=safe_path(src,name)
        mode=stat.S_IMODE(p.stat().st_mode); pre=v['pre_sha256']; post=v['post_sha256']
        need(sha(p)==pre,'wrong style-correction source preimage '+name)
        if v['stock_git_blob'] is None:
            need(prior.get(name)==(pre,v['overlay_mode']) and mode==v['overlay_mode'],'wrong already-reviewed style source path '+name)
        else:
            need(name not in prior and mode in (0o644,0o664),'unexpected stock owner path/mode '+name)
            if not fixture:
                need(git(src,'ls-tree','HEAD','--',name).split('\t',1)[0]=='100644 blob '+v['stock_git_blob'],'wrong exact stock owner Git identity '+name)
        raw=p.read_bytes(); old=v['old'].encode(); new=v['new'].encode()
        need(raw.count(old)==1,'style source anchor missing/ambiguous '+name)
        out=raw.replace(old,new,1)
        need(digest(out)==post and out.replace(new,old,1)==raw,'style postimage or inverse mismatch '+name)
        staged.append((v,p,mode,out))
    for v,p,mode,out in staged:
        name=v['path']; p.write_bytes(out)
        need(sha(p)==v['post_sha256'] and stat.S_IMODE(p.stat().st_mode)==mode,'style postimage drift '+name)
        row=(name,v['post_sha256'],mode)
        if name in prior:fixed[fixed.index((name,*prior[name]))]=row
        else:fixed.append(row)
        proof.append(dict(path=name,pre_sha256=v['pre_sha256'],post_sha256=v['post_sha256'],mode=mode,stock_git_blob=v['stock_git_blob'],exact_inverse=True))
    need(len(fixed)==len(rows)+1 and len({x[0] for x in fixed})==len(fixed),'wrong supplemental style source coverage')
    (artifact/'m159-style-compatibility.json').write_text(json.dumps(proof,sort_keys=True,indent=2)+'\n')
    print('M159_CHROMIUM_STYLE_OUT_OF_LINE_VIRTUALS_VERIFIED 4',flush=True)
    return sorted(fixed,key=lambda r:r[0])


def apply_m159_omnibox_scrim_compat(src, rows, a, artifact):
    v=a['m159_omnibox_scrim_compatibility']
    need(v==M159_OMNIBOX_SCRIM_COMPAT,'wrong exact M159 omnibox scrim provider review')
    name=v['path'];p=safe_path(src,name);mode=v['mode'];pre=v['pre_sha256'];post=v['post_sha256']
    fixed=list(rows);need(fixed.count((name,pre,mode))==1 and sha(p)==pre and stat.S_IMODE(p.stat().st_mode)==mode,'wrong exact M159 scrim preimage')
    raw=p.read_bytes();old=v['old'].encode();new=v['new'].encode()
    need(raw.count(old)==1 and raw.count(b'mLocationBarDataProvider')==1,'wrong exact old scrim provider reference')
    out=raw.replace(old,new,1)
    need(digest(out)==post and out.replace(new,old,1)==raw,'scrim provider correction inverse/postimage failure')
    p.write_bytes(out);need(sha(p)==post and stat.S_IMODE(p.stat().st_mode)==mode,'scrim provider postimage drift')
    fixed[fixed.index((name,pre,mode))]=(name,post,mode)
    (artifact/'m159-omnibox-scrim-compatibility.json').write_text(json.dumps(dict(v,exact_inverse=True),sort_keys=True,indent=2)+'\n')
    print('M159_OMNIBOX_SCRIM_PROVIDER_COMPATIBILITY_VERIFIED',flush=True)
    return fixed


def apply_m159_extensions_menu_compat(src, rows, a, artifact):
    v=a['m159_extensions_menu_compatibility']
    need(v==M159_EXTENSIONS_MENU_COMPAT,'wrong exact M159 extensions menu type review')
    name=v['path'];p=safe_path(src,name);mode=v['mode'];pre=v['pre_sha256'];post=v['post_sha256']
    fixed=list(rows);need(fixed.count((name,pre,mode))==1 and sha(p)==pre and stat.S_IMODE(p.stat().st_mode)==mode,'wrong exact M159 menu preimage')
    raw=p.read_bytes();old=v['old'].encode();new=v['new'].encode()
    need(raw.count(old)==1 and new not in raw,'wrong exact old extensions menu import')
    out=raw.replace(old,new,1)
    need(digest(out)==post and out.replace(new,old,1)==raw,'menu import correction inverse/postimage failure')
    p.write_bytes(out);need(sha(p)==post and stat.S_IMODE(p.stat().st_mode)==mode,'menu import postimage drift')
    fixed[fixed.index((name,pre,mode))]=(name,post,mode)
    (artifact/'m159-extensions-menu-compatibility.json').write_text(json.dumps(dict(v,exact_inverse=True),sort_keys=True,indent=2)+'\n')
    print('M159_EXTENSIONS_MENU_NESTED_TYPE_COMPATIBILITY_VERIFIED',flush=True)
    return fixed






def apply_m159_compat_fixes(src,rows,a,artifact,fixture=False):
    need(a['m159_compatibility_fixes']==M159_COMPAT_FIXES,'wrong exact supplemental M159 compatibility inputs')
    fixed=list(rows);proof=[]
    for v in a['m159_compatibility_fixes']:
        path=v['path'];pre=v['pre_sha256'];post=v['post_sha256'];mode=v['mode']
        need(fixed.count((path,pre,mode))==1,'compatibility source not exact admitted overlay preimage')
        p=safe_path(src,path);raw=p.read_bytes()
        need(sha(p)==pre and stat.S_IMODE(p.stat().st_mode)==mode,'wrong actual compatibility preimage')
        # Only this first-party downstream crate uses the old explicit name.
        # Check all changed GN files and stock GN tree; leave third-party names alone.
        hits=[]
        for n,h,_ in fixed:
            if h is not None and n.endswith(('.gn','.gni')) and b'adblock_cxx' in safe_path(src,n).read_bytes():hits.append(n)
        need(hits==[path],'another changed GN file refers to unique crate name '+repr(hits))
        if not fixture:
            g=subprocess.run(['git','-C',str(src),'grep','-n','-F','adblock_cxx','HEAD','--','*.gn','*.gni'],capture_output=True,text=True,timeout=600)
            need(g.returncode==1 and not g.stdout,'stock M159 GN crate name collision or Git audit failure')
        old=b'  crate_name = "adblock_cxx"\n';new=b'  unsafe_globally_unique_crate_name = "adblock_cxx"\n'
        need(raw.count(old)==1 and new not in raw,'wrong exact M159 GN anchor')
        out=raw.replace(old,new,1);need(digest(out)==post and out.replace(new,old,1)==raw,'compatibility inverse/postimage failure')
        p.write_bytes(out);need(sha(p)==post and stat.S_IMODE(p.stat().st_mode)==mode,'compatibility source write drift')
        fixed[fixed.index((path,pre,mode))]=(path,post,mode)
        proof.append(dict(v,stock_gn_name_collision=False,all_overlay_gn_unique=True,exact_inverse=True))
    (artifact/'m159-compatibility-fixes.json').write_text(json.dumps(proof,sort_keys=True,indent=2)+'\n')
    return fixed

def apply_m159_sequence_token_compat(src, rows, a, artifact):
    v=a['m159_sequence_token_compatibility']
    need(v==M159_SEQUENCE_TOKEN_COMPAT,'wrong exact M159 sequence token review')
    name=v['path'];p=safe_path(src,name);mode=v['mode'];pre=v['pre_sha256'];post=v['post_sha256']
    fixed=list(rows);need(fixed.count((name,pre,mode))==1 and sha(p)==pre and stat.S_IMODE(p.stat().st_mode)==mode,'wrong exact M159 sequence token preimage')
    raw=p.read_bytes();out=raw
    for change in v['changes']:
        old=change['old'].encode();new=change['new'].encode()
        need(out.count(old)==1 and new not in out,'wrong exact old sequence token anchor')
        out=out.replace(old,new,1)
    back=out
    for change in reversed(v['changes']):
        back=back.replace(change['new'].encode(),change['old'].encode(),1)
    need(digest(out)==post and back==raw,'sequence token correction inverse/postimage failure')
    p.write_bytes(out);need(sha(p)==post and stat.S_IMODE(p.stat().st_mode)==mode,'sequence token postimage drift')
    fixed[fixed.index((name,pre,mode))]=(name,post,mode)
    (artifact/'m159-sequence-token-compatibility.json').write_text(json.dumps(dict(v,exact_inverse=True),sort_keys=True,indent=2)+'\n')
    print('M159_SEQUENCE_TOKEN_64_BIT_COMPATIBILITY_VERIFIED',flush=True)
    return fixed


def apply_m159_sheet_back_compat(src, rows, a, artifact):
    need(a['m159_sheet_back_compatibility']==M159_SHEET_BACK_COMPAT,'wrong exact M159 sheet and back API review')
    fixed=list(rows);staged=[];proof=[]
    for v in M159_SHEET_BACK_COMPAT:
        name=v['path'];p=safe_path(src,name);mode=v['mode'];pre=v['pre_sha256'];post=v['post_sha256']
        need(fixed.count((name,pre,mode))==1 and sha(p)==pre and stat.S_IMODE(p.stat().st_mode)==mode,'wrong exact M159 sheet/back preimage '+name)
        raw=p.read_bytes();out=raw
        for change in v['changes']:
            old=change['old'].encode();new=change['new'].encode()
            need(out.count(old)==1 and new not in out,'wrong exact old sheet/back anchor '+name)
            out=out.replace(old,new,1)
        back=out
        for change in reversed(v['changes']):
            back=back.replace(change['new'].encode(),change['old'].encode(),1)
        need(digest(out)==post and back==raw,'sheet/back correction inverse/postimage failure '+name)
        staged.append((v,p,out))
    for v,p,out in staged:
        name=v['path'];mode=v['mode'];pre=v['pre_sha256'];post=v['post_sha256']
        p.write_bytes(out);need(sha(p)==post and stat.S_IMODE(p.stat().st_mode)==mode,'sheet/back postimage drift '+name)
        fixed[fixed.index((name,pre,mode))]=(name,post,mode)
        proof.append(dict(v,exact_inverse=True))
    (artifact/'m159-sheet-back-compatibility.json').write_text(json.dumps(proof,sort_keys=True,indent=2)+'\n')
    print('M159_SHEET_AND_BACK_API_COMPATIBILITY_VERIFIED 2',flush=True)
    return fixed


def apply_m159_client_hint_map_compat(src, rows, a, artifact):
    need(a['m159_client_hint_map_compatibility']==M159_CLIENT_HINT_MAP_COMPAT,'wrong exact M159 client hint map API review')
    fixed=list(rows);staged=[];proof=[]
    for v in M159_CLIENT_HINT_MAP_COMPAT:
        name=v['path'];p=safe_path(src,name);mode=v['mode'];pre=v['pre_sha256'];post=v['post_sha256']
        need(fixed.count((name,pre,mode))==1 and sha(p)==pre and stat.S_IMODE(p.stat().st_mode)==mode,'wrong exact M159 client hint map preimage '+name)
        raw=p.read_bytes();out=raw
        for change in v['changes']:
            old=change['old'].encode();new=change['new'].encode()
            need(out.count(old)==1 and new not in out,'wrong exact old client hint map anchor '+name)
            out=out.replace(old,new,1)
        back=out
        for change in reversed(v['changes']):
            back=back.replace(change['new'].encode(),change['old'].encode(),1)
        need(digest(out)==post and back==raw,'client hint map correction inverse/postimage failure '+name)
        staged.append((v,p,out))
    for v,p,out in staged:
        name=v['path'];mode=v['mode'];pre=v['pre_sha256'];post=v['post_sha256']
        p.write_bytes(out);need(sha(p)==post and stat.S_IMODE(p.stat().st_mode)==mode,'client hint map postimage drift '+name)
        fixed[fixed.index((name,pre,mode))]=(name,post,mode)
        proof.append(dict(v,exact_inverse=True))
    (artifact/'m159-client-hint-map-compatibility.json').write_text(json.dumps(proof,sort_keys=True,indent=2)+'\n')
    print('M159_CLIENT_HINT_MAP_COMPATIBILITY_VERIFIED 2',flush=True)
    return fixed


def verify_overlay_postimages(src,rows):
    for name,final,mode in rows:
        p=safe_path(src,name)
        need((p.is_file() and sha(p)==final and stat.S_IMODE(p.stat().st_mode)==mode) if final is not None else not p.exists(),'overlay drift after host hooks '+name)


def identity(head,n,a):
    return {'schema':3,'stage':n,'workflow':os.environ['CIRCLE_WORKFLOW_ID'],'checkout':head,'chromium':CHROMIUM,'depot':DEPOT_PIN,'v8':V8,'source_manifest':SOURCE_MANIFEST,'admission_sha256':ADMISSION_SHA,'overlay_sha256':a['reviewed_overlay']['sha256'],'args_sha256':a['args_sha256']}


def prepare(head,mode,n,a):
    sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'ci/experiments/raws-1538-ubo-apk')]
    from ci_remote import bootstrap_depot,configure,run_logged,smoke
    from ci_compile import install_host_and_hooks
    from ci_official import verify_official
    import slice_state
    trusted_source(a)
    ART.mkdir(parents=True,exist_ok=True)
    overlay=ART/'admitted-overlay.zip';download_overlay(a,overlay);rows=apply_reviewed_overlay(SRC,overlay,a);overlay.unlink()
    rows=apply_m159_compat_fixes(SRC,rows,a,ART)
    rows=apply_m159_base64_compat(SRC,rows,a,ART)
    rows=apply_m159_style_compat(SRC,rows,a,ART)
    rows=apply_m159_omnibox_scrim_compat(SRC,rows,a,ART)
    rows=apply_m159_extensions_menu_compat(SRC,rows,a,ART)
    rows=apply_m159_sequence_token_compat(SRC,rows,a,ART)
    rows=apply_m159_sheet_back_compat(SRC,rows,a,ART)
    rows=apply_m159_client_hint_map_compat(SRC,rows,a,ART)
    (ART/'admitted-overlay-postimages.json').write_text(json.dumps(rows,separators=(',',':'))+'\n')
    args=(ROOT/'ci/args.gn').read_bytes().rstrip(b'\n')+b'\n\n'+(ROOT/'ci/experiments/raws-1538-ubo-apk/args.gn.fragment').read_bytes()
    need(digest(args)==a['args_sha256'] and not OUT.exists(),'wrong exact new output/args')
    OUT.mkdir(parents=True);(OUT/'args.gn').write_bytes(args)
    env=dict(os.environ,PATH=str(DEPOT)+os.pathsep+os.environ['PATH'],DEPOT_TOOLS_UPDATE='0')
    # Exact established host/hook procedure, now against M159 source and pins.
    install_host_and_hooks(1,env,ART)
    env=bootstrap_depot(DEPOT,DEPOT_PIN,env,ART,1)
    verify_overlay_postimages(SRC,rows)
    # The historical export may contain a fixed #2017 About label. Only a
    # separately reviewed M159 dynamic stage may update it to this pipeline ID.
    about=a['about_stage'];need(sha(safe_path(ROOT,about['path']))==about['sha256'],'wrong reviewed About stage')
    run_logged([sys.executable,str(safe_path(ROOT,about['path'])),'--source',str(SRC),'--pipeline-number',os.environ['M159_PIPELINE'],'--admission',str(HERE/'full_admission.json')],ART/'about-stage.log',phase='m159-dynamic-about',cwd=SRC,env=env,check=True)
    clang=SRC/'third_party/llvm-build/Release+Asserts/cr_build_revision'
    verify_clang_package(clang.parent)
    actual=subprocess.check_output([sys.executable,str(SRC/'tools/clang/scripts/update.py'),'--print-revision'],cwd=SRC,env=env,text=True,timeout=60).strip()
    need(actual==CLANG,'wrong official M159 clang package revision')
    env,remote=configure(SRC,DEPOT,env);need(sha(SRC/'build/config/siso/main.star')==SISO_POST,'wrong M159 Siso adapter')
    stage=HERE/'stage_public_arm64_orderfile_m159.py';need(sha(stage)==ORDER_STAGE_SHA,'wrong exact reviewed native orderfile stage')
    run_logged([sys.executable,str(stage),str(SRC)],ART/'orderfile.log',phase='m159-native-orderfile',cwd=SRC,env=env,check=True)
    need('_sandium_art_target' not in (SRC/'build/config/android/rules.gni').read_text() and not (SRC/'chrome/android/sandium_art_profile_derived.txt').exists(),'obsolete ART stage/profile already present in overlay')
    if mode=='full':
        # Reviewed fresh M159 profile stage only. Its input pins and final
        # verifier are required by admission; no M158 DEX/profile allowed.
        stage=a['art']['stage'];need(sha(safe_path(ROOT,stage['path']))==stage['sha256'],'wrong M159 ART stage')
        run_logged([sys.executable,str(safe_path(ROOT,stage['path'])),'--source',str(SRC),'--admission',str(HERE/'full_admission.json')],ART/'art-stage.log',phase='m159-fresh-art-stage',cwd=SRC,env=env,check=True)
    if n>1:
        previous=HANDOFF/f'stage-{n-1}';proof=slice_state.receipt_at(previous,identity(head,n-1,a));need(proof['status']=='slice_expired','prior output not resumable')
        slice_state.restore(OUT,previous,proof,args,WORK)
    run_logged(['timeout','--kill-after=30s','5m',str(DEPOT/'gn'),'gen',str(OUT),'--fail-on-unused-args'],ART/'gn.log',phase='m159-gn',cwd=SRC,env=env,check=True)
    official=verify_official(SRC,DEPOT,OUT,env,ART,n)
    need(official['chromium']['revision']==CHROMIUM and official['chromium']['version']=='159.0.8154.113' and official['depot_tools']['revision']==DEPOT_PIN and official['profile_mode']=='pgo' and official['clang_revision']==CLANG_STAMP and official['args_sha256']==a['args_sha256'] and official['deps_sha256']==DEPS_SHA and official['arm64_orderfile_pin']==PGO_TOKEN,'wrong actual official M159 build configuration')
    pgo=SRC/'chrome/android/orderfiles/arm64/pgo_profile.arm64.profdata'
    need(official['profile']['path']=='chrome/android/orderfiles/arm64/pgo_profile.arm64.profdata' and official['profile']['bytes']==241974336 and official['profile']['sha256']==sha(pgo),'wrong actual M159 PGO profile input')
    run_logged([sys.executable,str(HERE/'stage_public_arm64_orderfile_m159.py'),str(SRC),'--verify-gn',str(DEPOT/'gn'),'--out',str(OUT)],ART/'orderfile-gn.log',phase='m159-orderfile-link',cwd=SRC,env=env,check=True)
    if mode=='full':
        # Stock Chromium signs directly in chrome_public_apk__create. This
        # verifies real generated packaging action/input identity; no private
        # release key, alternate signing command or allowlist changes.
        sg=a['signing_graph_verifier'];need(sha(safe_path(ROOT,sg['path']))==SIGNING_GRAPH_SHA,'wrong signing graph verifier')
        run_logged([sys.executable,str(safe_path(ROOT,sg['path'])),'--source',str(SRC),'--out',str(OUT),'--gn',str(DEPOT/'gn'),'--report',str(ART/'stock-signing-graph.json')],ART/'signing-graph.log',phase='m159-stock-signed-apk-graph',cwd=SRC,env=env,check=True)
    # Known exact post-overlay edits only: dynamic About, Siso + native
    # orderfile, and the separately admitted ART stage in final mode.
    run_logged([sys.executable,str(safe_path(ROOT,about['path'])),'--source',str(SRC),'--pipeline-number',os.environ['M159_PIPELINE'],'--admission',str(HERE/'full_admission.json'),'--verify'],ART/'about-source-final.log',phase='m159-final-about-source',cwd=SRC,env=env,check=True)
    overrides={ABOUT_REL:sha(SRC/ABOUT_REL),'build/config/siso/main.star':SISO_POST,'build/config/compiler/BUILD.gn':ORDERFILE_COMPILER_POST}
    if mode=='full':
        overrides.update({'build/config/android/rules.gni':a['art']['rules_post_sha256'],'build/config/android/internal_rules.gni':a['art']['internal_post_sha256'],
            'build/android/gyp/sandium_art_profile.py':a['pinned_files'][a['art']['helper_path']],
            'chrome/android/sandium_art_profile_derived.txt':a['pinned_files'][a['art']['profile_path']],
            'chrome/android/sandium_art_profile_derived_exact_dex.json':a['art']['exact_profile_input_sha256'],
            'chrome/android/sandium_art_profile_derivation.json':a['pinned_files'][a['art']['derivation_path']]})
    need(any(name==ABOUT_REL and final=='289a66df57ac176671b3e597524970d0644c81ceda377f972427cb3185815963' for name,final,_ in rows),'missing exact historical About overlay row')
    actual_rows={name:(overrides.get(name,final),modebits) for name,final,modebits in rows}
    for name,h in overrides.items():
        path=safe_path(SRC,name);need(sha(path)==h,'wrong explicit infrastructure postimage '+name)
        if name not in actual_rows:actual_rows[name]=(h,stat.S_IMODE(path.stat().st_mode))
    actual_rows=[(name,h,bits) for name,(h,bits) in sorted(actual_rows.items())]
    verify_overlay_postimages(SRC,actual_rows)
    (ART/'actual-source-postimages.json').write_text(json.dumps(actual_rows,separators=(',',':'))+'\n')
    # Fresh remote smoke only on first worker; later slices retain exact
    # workflow identity and need actual compile/link remote metrics.
    if n==1:smoke(SRC,OUT,env,ART,n,600)
    return args,env,official,remote


def dex_export(head,a,env,started):
    from ci_remote import remote_command,run_logged,audit
    # Resolve the exact production R8 target and output paths from live GN,
    # cross-check action script/flags/deps; never guess a mapping path.
    export=a['dex_export']['verifier'];need(sha(safe_path(ROOT,export['path']))==export['sha256'],'wrong reviewed DEX exporter')
    mod=runpy.run_path(str(safe_path(ROOT,export['path'])))
    graph=mod['resolve_graph'](SRC,OUT,DEPOT)
    (ART/'dex-graph.json').write_text(json.dumps(graph,sort_keys=True,indent=2)+'\n')
    target=graph['compile_target']
    budget=min(2400,int(a['dex_export']['budget_seconds']),int(3300-(time.time()-started)-250))
    need(budget>=120,'insufficient reviewed DEX budget')
    metrics=ART/'dex-metrics.jsonl';run_logged(remote_command(OUT,str(metrics),target,budget,m159_extended=True),ART/'dex-compile.log',phase='m159-dex-only',cwd=SRC,env=env,check=True)
    need(not (OUT/'apks/ChromePublic.apk').exists(),'DEX-only lane unexpectedly produced APK')
    (ART/'dex-remote-audit.json').write_text(json.dumps(audit(metrics,require_fresh=False),sort_keys=True)+'\n')
    # Reviewed adapter verifies actual DEX jars, mapping, normalized code
    # provenance and exports only code archive; no signed artifact permitted.
    export=a['dex_export']['verifier'];need(sha(safe_path(ROOT,export['path']))==export['sha256'],'wrong reviewed DEX export verifier')
    run_logged([sys.executable,str(safe_path(ROOT,export['path'])),'--out',str(OUT),'--artifact',str(ART),'--checkout',head,'--admission',str(HERE/'full_admission.json')],ART/'dex-export.log',phase='m159-dex-export',cwd=SRC,env=env,check=True)


def full_compile(head,n,a,args,env,started):
    from ci_remote import remote_command,run_logged,audit
    import slice_state
    # One strict graph, no duplicate focused full graph. The reviewed final
    # verifier must admit all exact production owner targets; never a guessed list.
    vf=a['final_verifier'];resolver=safe_path(ROOT,vf['owner_resolver']['path'])
    need(sha(resolver)==OWNER_RESOLVER_SHA,'wrong exact native owner graph resolver')
    graph=runpy.run_path(str(resolver))['resolve'](SRC,OUT,DEPOT,safe_path(ROOT,vf['prior_gates_path']))
    owners=graph['targets'];need(owners and len(owners)==len(set(owners)) and APK_TARGET not in owners,'missing exact reviewed production native owner targets')
    (ART/'native-owner-graph.json').write_text(json.dumps(graph,sort_keys=True,indent=2)+'\n')
    final_verifier=safe_path(ROOT,vf['path']);need(sha(final_verifier)==FINAL_VERIFIER_SHA,'wrong exact final Base64 graph verifier')
    base64_graph=runpy.run_path(str(final_verifier))['base64_graph_proof'](SRC,OUT)
    (ART/'base64-native-owner-graph.json').write_text(json.dumps(base64_graph,sort_keys=True,indent=2)+'\n')
    cap=min(2400,int(3300-(time.time()-started)-850))
    need(cap>=120,'insufficient bounded compile budget')
    metrics=ART/'metrics.jsonl';log=ART/'compile.log'
    result=run_logged(remote_command(OUT,str(metrics),APK_TARGET,cap,m159_extended=True)+owners,log,phase='m159-full-apk',cwd=SRC,env=env)
    target=HANDOFF/f'stage-{n}'
    if result.returncode==124:
        need(n<LAST,'final bounded M159 slice expired without APK')
        summaries=re.findall(r'Build Failure: \d+ done, (\d+) failed, (\d+) remaining',log.read_text())
        need(summaries and summaries[-1][0]=='0' and int(summaries[-1][1])>0,'cannot prove clean time-limit interruption')
        slice_state.save(OUT,target,identity(head,n,a),'slice_expired',WORK)
        return
    result.check_returncode()
    (ART/'full-remote-audit.json').write_text(json.dumps(audit(metrics,require_fresh=False),sort_keys=True)+'\n')
    apk=OUT/'apks/ChromePublic.apk';need(apk.is_file() and not apk.is_symlink(),'no completed APK')
    verify_overlay_postimages(SRC,load_json(ART/'actual-source-postimages.json'))
    independent_apk_gate(apk,a,env)
    verifier=a['final_verifier'];need(sha(safe_path(ROOT,verifier['path']))==verifier['sha256'],'wrong exact all-feature verifier')
    run_logged([sys.executable,str(safe_path(ROOT,verifier['path'])),'--source',str(SRC),'--out',str(OUT),'--apk',str(apk),'--admission',str(HERE/'full_admission.json'),'--report',str(ART/'apk-receipt.json')],ART/'final-verifier.log',phase='m159-all-feature-native-art-signature-proof',cwd=SRC,env=env,check=True)
    r=validate_final_receipt(head,a,apk)
    number=os.environ['M159_PIPELINE'];need(re.fullmatch(r'[1-9][0-9]{0,9}',number),'invalid pipeline number')
    published=ART/('Sandium-'+number+'.apk');shutil.copyfile(apk,published);need(sha(published)==r['apk_sha256'],'artifact copy drift')
    proof=identity(head,n,a);proof.update(apk_sha256=r['apk_sha256'],output_dir=str(OUT))
    slice_state.save(OUT,target,proof,'done',WORK)
    print('M159_SIGNED_TEST_APK_VERIFIED_RUNTIME_NOT_TESTED',flush=True)



def independent_apk_gate(apk,a,env):
    import tempfile
    from ci_remote import run_logged
    expected_dex=a['art']['dex_sha256']
    need(isinstance(expected_dex,dict) and 'classes.dex' in expected_dex and all(re.fullmatch(r'classes(?:[2-9]|[1-9][0-9]+)?\.dex',k) and HEX.fullmatch(v) for k,v in expected_dex.items()) and set(expected_dex)=={'classes'+(str(i+1) if i else '')+'.dex' for i in range(len(expected_dex))},'missing fresh exact contiguous ART DEX pins')
    with zipfile.ZipFile(apk) as z:
        names=z.namelist();need(len(names)==len(set(names)) and z.testzip() is None and 'AndroidManifest.xml' in names,'invalid APK ZIP/manifest')
        abis={n.split('/')[1] for n in names if n.startswith('lib/') and n.endswith('.so')};need(abis=={'arm64-v8a'},'wrong APK ABI')
        actual={n:digest(z.read(n)) for n in names if re.fullmatch(r'classes(?:[2-9]|[1-9][0-9]+)?\.dex',n)}
        need(actual==expected_dex,'final signed DEX differs from fresh M159 derivation')
        need(names.count('assets/art-profile/baseline.prof')==1,'missing exact fresh embedded ART profile')
        embedded=z.read('assets/art-profile/baseline.prof');need(embedded.startswith(b'pro\0'+b'015\0'),'wrong embedded ART format')
        prof=digest(embedded)
    sdk=SRC/'third_party/android_sdk/public/build-tools/37.0.0'
    need((sdk/'apksigner').is_file() and (sdk/'aapt2').is_file() and (sdk/'lib/apksigner.jar').is_file(),'wrong pinned M159 SDK signer/badging tools')
    subprocess.run([str(sdk/'apksigner'),'verify',str(apk)],env=env,check=True,timeout=120)
    badging=subprocess.check_output([str(sdk/'aapt2'),'dump','badging',str(apk)],env=env,text=True,timeout=120)
    fields=re.search(r"^package: name='([^']+)' versionCode='([^']+)' versionName='([^']+)'",badging,re.M)
    print('M159_SIGNED_PACKAGE_VERSION_ACTUAL='+repr(fields.groups() if fields else None),flush=True)
    need(fields is not None and fields.groups()==(PACKAGE,str(a['version_code']),'159.0.8154.113'),'wrong actual signed package/version')
    with tempfile.TemporaryDirectory() as d:
        java=Path(d)/'VerifyM159Signer.java'
        java.write_text("""import com.android.apksig.ApkVerifier;
import java.io.File;
import java.security.MessageDigest;
import java.util.HexFormat;
class VerifyM159Signer {
  public static void main(String[] args) throws Exception {
    var result = new ApkVerifier.Builder(new File(args[0])).build().verify();
    if (!result.isVerified() || result.isVerifiedUsingV31Scheme() || result.getSignerCertificates().size()!=1)
      throw new IllegalArgumentException("Unexpected APK signer or rotation");
    String actual=HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(result.getSignerCertificates().get(0).getEncoded()));
    if (!actual.equals(args[1])) throw new IllegalArgumentException("Unexpected verified signer");
    System.out.println("SANDIUM_VERIFIED_APK_SIGNER_SHA256="+actual);
  }
}
""",encoding='ascii')
        run_logged([str(SRC/'third_party/jdk/current/bin/java'),'--class-path',str(sdk/'lib/apksigner.jar'),str(java),str(apk),SIGNER],ART/'signer.log',phase='m159-authenticated-signer',cwd=SRC,env=env,check=True)
    about=a['about_binary_verifier'];need(sha(safe_path(ROOT,about['path']))==ABOUT_VERIFIER_SHA,'wrong exact compiled About verifier')
    run_logged([sys.executable,str(safe_path(ROOT,about['path'])),'--apk',str(apk),'--pipeline-number',os.environ['M159_PIPELINE']],ART/'about-apk.log',phase='m159-final-about-binary',cwd=SRC,env=env,check=True)
    art=a['art'];helper=safe_path(ROOT,art['helper_path']);need(sha(helper)==ART_HELPER_SHA,'wrong exact M159 final ART helper')
    profile=safe_path(ROOT,art['profile_path']);provenance=safe_path(ROOT,art['exact_profile_input_path']);report=ART/'art-profile-final-verified.json'
    need(sha(profile)==a['pinned_files'][art['profile_path']] and sha(provenance)==art['exact_profile_input_sha256'],'wrong exact M159 final ART inputs')
    java=SRC/'third_party/jdk/current/bin/java';cp=SRC/'third_party/android_sdk/public/cmdline-tools/latest/lib/profgen-classpath.jar'
    rec=load_json(safe_path(ROOT,art['dex_receipt_path']))
    jars=json.loads(subprocess.check_output([sys.executable,str(helper),'list-jars','--classpath',str(cp),'--source-root',str(SRC)],text=True,timeout=30))
    need({j:sha(safe_path(SRC,j[2:])) for j in jars}==rec['profgen_jars_sha256'] and sha(SRC/'third_party/jdk/current/release')==rec['jdk_release_sha256'],'final actual Profgen/JDK differs from diagnostic')
    # Independently regenerate from authenticated final root DEX, not generated action profile.
    common=['--profile',str(profile),'--provenance',str(provenance),'--java',str(java),'--classpath',str(cp)]
    with tempfile.TemporaryDirectory(prefix='m159-final-profile-') as d:
        d=Path(d);dexzip=d/'signed-dex.zip';fresh=d/'baseline.prof'
        with zipfile.ZipFile(apk) as source,zipfile.ZipFile(dexzip,'x',compression=zipfile.ZIP_STORED) as dest:
            for name,h in sorted(expected_dex.items()):
                raw=source.read(name);need(digest(raw)==h,'signed DEX drift before independent ART generation');dest.writestr(name,raw)
        fresh_report=ART/'art-profile-independent-regeneration.json'
        run_logged([sys.executable,str(helper),'build',*common,'--dex',str(dexzip),'--output',str(fresh),'--report',str(fresh_report)],ART/'art-profile-independent-regeneration.log',phase='m159-independent-final-art-regeneration',cwd=SRC,env=env,check=True)
        need(fresh.read_bytes()==embedded,'signed ART bytes differ from independent generation from authenticated final DEX')
        regen=load_json(fresh_report)
        need(regen['profile_sha256']==prof and regen['dex_sha256']==expected_dex and regen['roundtrip_coverage']==1.0 and regen['flags_lost']==0,'wrong independent profile regeneration proof')
    run_logged([sys.executable,str(helper),'verify','--apk',str(apk),*common,'--report',str(report)],ART/'art-profile-final.log',phase='m159-exact-final-art-roundtrip',cwd=SRC,env=env,check=True)
    v=load_json(report);derived=load_json(safe_path(ROOT,art['derivation_path']))
    need(v['apk_sha256']==sha(apk) and v['dex_sha256']==expected_dex and v['profile_sha256']==prof and v['roundtrip_coverage']==1.0 and v['flags_lost']==0 and v['methods']==derived['methods'] and v['classes']==derived['owner_classes'] and v['inline_cache_annotations_omitted']==0 and v['array_class_rules_not_representable']==0,'wrong exact M159 ART roundtrip receipt')
    v['independent_regeneration_sha256']=sha(fresh_report)
    v['independent_regeneration_byte_equal']=True
    report.write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
    print('M159_AUTHENTICATED_SIGNER_FRESH_ART_DEX_PACKAGE_ABOUT_VERIFIED',flush=True)


def validate_final_receipt(head,a,apk):
    verifier=a['final_verifier']
    r=load_json(ART/'apk-receipt.json');need(r['checkout']==head and r['chromium']==CHROMIUM and r['apk_sha256']==sha(apk) and r['apk_signature_verified'] is True and r['apk_signer_sha256']==SIGNER and r['apk_package']==PACKAGE and r['apk_abis']==['arm64-v8a'] and r['apk_version']=='159.0.8154.113' and r['native_art_exact_dex_verified'] is True and r['native_art_roundtrip_coverage']==1.0 and r['native_art_flags_lost']==0 and r['all_reviewed_feature_proofs_verified'] is True and r['official_release'] is False and r['runtime_verified'] is False and r['sandium_about_pipeline_number']==int(os.environ['M159_PIPELINE']),'M159 final proof is incomplete')
    need(r['verified_feature_gate_ids']==verifier['required_feature_gate_ids'],'missing reviewed production feature gate')
    graph=load_json(ART/'native-owner-graph.json')
    need(graph['prior_gates_sha256']==PRIOR_GATES_SHA and graph['root']==APK_TARGET,'wrong production owner graph receipt')
    for row in graph['owners']:
        matches=[x for x in r['compiled_native_owners'].get(row['source'],[]) if x['target']==row['target'] and x['graph']==row['graph'] and x['graph_sha256']==row['graph_sha256'] and x['edge_sha256']==row['edge_sha256']]
        need(len(matches)==1 and HEX.fullmatch(matches[0]['object_sha256']) and matches[0]['object_bytes']>0,'production reachable exact owner lacks final object proof '+row['source'])
    b=r['base64_compatibility_proof'];need(b['archive_sha256']==M159_BASE64_COMPAT['archive_sha256'] and b['manifest_sha256']==M159_BASE64_COMPAT['manifest_sha256'] and b['source_paths_verified']==42 and b['new_source_paths']==40 and len(b['stock_0_23'])==2 and HEX.fullmatch(b['native_graph']['rlib_sha256']) and b['native_graph']['rlib_bytes']>8,'missing final exact Base64 compatibility proof')
    s=r['style_compatibility_proof'];need(s['source_paths_verified']==4 and s['supplemental_stock_owner_paths']==1 and s['exact_body_relocation'] is True and len(s['entries'])==4 and 'cc/trees/layer_tree_host_impl.cc' in r['compiled_native_owners'],'missing exact M159 controls style compatibility/native proof')
    need(r['omnibox_scrim_compatibility_proof']==dict(M159_OMNIBOX_SCRIM_COMPAT,exact_inverse=True),'missing exact M159 omnibox scrim provider proof')
    need(r['extensions_menu_compatibility_proof']==dict(M159_EXTENSIONS_MENU_COMPAT,exact_inverse=True),'missing exact M159 extensions menu nested type proof')
    need(r['sequence_token_compatibility_proof']==dict(M159_SEQUENCE_TOKEN_COMPAT,exact_inverse=True),'missing exact M159 sequence token width proof')
    need(r['sheet_back_compatibility_proof']==[dict(v,exact_inverse=True) for v in M159_SHEET_BACK_COMPAT],'missing exact M159 sheet/back API proof')
    need(r['client_hint_map_compatibility_proof']==[dict(v,exact_inverse=True) for v in M159_CLIENT_HINT_MAP_COMPAT],'missing exact M159 client hint map API proof')
    v=load_json(ART/'art-profile-final-verified.json')
    need(v['apk_sha256']==r['apk_sha256'] and v['independent_regeneration_byte_equal'] is True and v['independent_regeneration_sha256']==sha(ART/'art-profile-independent-regeneration.json') and r['exact_final_art_receipt_sha256']==sha(ART/'art-profile-final-verified.json'),'missing independent final ART regeneration proof')
    return r


def save_completed(head,n,a):
    sys.path.insert(0,str(ROOT/'ci/experiments/raws-1538-ubo-apk'));import slice_state
    done=slice_state.receipt_at(HANDOFF/f'stage-{n}',identity(head,n,a))
    if done['status']=='slice_expired':
        subprocess.run(['circleci-agent','step','halt'],check=True);return
    need(done['status']=='done','no signed completed output')
    apk=OUT/'apks/ChromePublic.apk';r=validate_final_receipt(head,a,apk)
    number=os.environ['M159_PIPELINE']
    published=ART/('Sandium-'+number+'.apk')
    need(sha(published)==r['apk_sha256']==done['apk_sha256'] and done['output_dir']==str(OUT),'artifact/output receipt drift')
    need(sha(OUT/'args.gn')==a['args_sha256'] and not COMPLETED.exists() and not COMPLETED.is_symlink(),'wrong output args or prior completed archive')
    # Reuse the exact same-job signed proof, source/native/ART verification
    # already done by the pinned final verifier, and verify its bound APK
    # bytes again. No alternate duplicate inverse implementation.
    info={'schema':1,'checkout':head,'chromium':CHROMIUM,'depot':DEPOT_PIN,'v8':V8,
          'target':APK_TARGET,'output':OUT.name,'source_manifest':SOURCE_MANIFEST,
          'admission_sha256':ADMISSION_SHA,'overlay_sha256':a['reviewed_overlay']['sha256'],
          'args_sha256':a['args_sha256'],'apk_sha256':r['apk_sha256'],
          'final_apk_receipt_sha256':sha(ART/'apk-receipt.json')}
    slice_state.save(OUT,COMPLETED,info,'compiled_apk',WORK)
    print('M159_COMPLETED_OUTPUT_ARCHIVED_PENDING_INDEPENDENT_READBACK',flush=True)


def skip_if_done(head,n,a):
    if n==1:return
    sys.path.insert(0,str(ROOT/'ci/experiments/raws-1538-ubo-apk'));import slice_state
    for i in range(n-1,0,-1):
        folder=HANDOFF/f'stage-{i}'
        if (folder/'receipt.json').is_file():
            r=slice_state.receipt_at(folder,identity(head,i,a))
            if r['status']=='done':subprocess.run(['circleci-agent','step','halt'],check=True);return
            need(i==n-1 and r['status']=='slice_expired','immediate M159 prior slice missing/drifted');return
    raise ValueError('M159 handoff missing')


def main():
    head,mode,n,a=gate()
    context={'checkout':head,'mode':mode,'slice':n,'workflow':os.environ['CIRCLE_WORKFLOW_ID'],'job':os.environ['CIRCLE_JOB']}
    if sys.argv[1:]==['preflight']:
        for p in (WORK,ART,JOB_START,ROOT/'raw-workspace-checkpoint.manifest.json',ROOT/'raw-workspace-checkpoint.shards'):
            need(not p.exists() and not p.is_symlink(),'fresh worker has existing source/artifacts/cache')
        with JOB_START.open('x') as f:json.dump({**context,'epoch':time.time()},f)
        return
    need(JOB_START.is_file() and not JOB_START.is_symlink(),'missing pre-restore job timing receipt')
    timing=load_json(JOB_START);maximum_elapsed=5400 if sys.argv[1:]==['save-full-backup'] else 3600
    need(all(timing.get(k)==v for k,v in context.items()) and isinstance(timing.get('epoch'),(float,int)) and 0<=time.time()-timing['epoch']<=maximum_elapsed,'wrong job timing receipt')
    start=timing['epoch']
    if sys.argv[1:]==['skip-if-done']:skip_if_done(head,n,a);return
    if sys.argv[1:]==['save-completed']:
        need(mode=='full','code-only lane cannot archive compiled APK');save_completed(head,n,a);return
    if sys.argv[1:]==['save-full-backup']:
        need(mode=='full','code-only lane cannot archive full workspace')
        import full_workspace_backup
        need(sha(Path(full_workspace_backup.__file__))==FULL_WORKSPACE_BACKUP_SHA,'wrong exact full workspace backup helper')
        full_workspace_backup.archive(sys.modules[__name__],head,n,a);return
    need(sys.argv[1:]==['run'],'unknown mode')
    args,env,_,_=prepare(head,mode,n,a)
    if mode=='dex':dex_export(head,a,env,start)
    else:full_compile(head,n,a,args,env,start)


if __name__=='__main__':main()
