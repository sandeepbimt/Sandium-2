#!/usr/bin/env python3
"""Trace-only #1934 popup route chain. Apply only after exact popup bridge. No URL data, policy changes, untrusted CRX modifications, or verdict override."""
import argparse,difflib,hashlib,re
from pathlib import Path

HASHES={
 'chrome/browser/android/tab_web_contents_delegate_android.cc':'6f223b8bc50a63f4419bc4a34add5d85981bcb512d281c74a81a20926164a179',
 'chrome/browser/ui/android/tab_model/tab_model_jni_bridge.cc':'7af52d65a0bd2a33022f4fb0866907cb0e227f6067edf91a7308f04e565706b5',
 'chrome/browser/extensions/api/web_navigation/web_navigation_tab_observer.cc':'efde8dbdccf76ef9f148e7e7952b968859df0b5d1dffc12dcfb34744b379a389',
 'chrome/browser/extensions/api/web_navigation/web_navigation_event_router.cc':'04ddb781cc4b974717e0faeb74d2797c5cc45d9518e442e7bd61965106399ea2',
 'chrome/browser/extensions/api/web_navigation/web_navigation_api_helpers.cc':'8303772ae0f77acec615bf2f536a20212d85e3bede0b235e3f25307d84ed3da4',
 'chrome/browser/extensions/api/web_navigation/web_navigation_api.cc':'bd874f9542bac2a3b8f4c4314d82b4163a3338735d89ec7b288edf6a20038869',
 'chrome/browser/extensions/api/tabs/tabs_api.cc':'9e684c4cbe29f3e2404fd37bf02d4a22369aabd765d43b14fbb7b824620e9b58',
}

def sha(b):return hashlib.sha256(b).hexdigest()

def transform(p,b):
 if sha(b)!=HASHES[p]:raise ValueError('Exact #1934 preimage mismatch '+p)
 s=b.decode();original=s;edits=[];fn=Path(p).name
 def one(a,z):
  nonlocal s
  if s.count(a)!=1:raise ValueError('Anchor count '+str(s.count(a))+': '+fn+' '+a[:120])
  s=s.replace(a,z,1);edits.append((z,a))
 def before(a,z):one(a,z+a)
 def after(a,z):one(a,a+z)
 def func_edit(start,end,pairs):
  nonlocal s
  i=s.index(start);j=s.index(end,i+len(start));old=s[i:j];new=old
  for a,z in pairs:
   if new.count(a)!=1:raise ValueError('Function anchor '+fn+' '+a[:120])
   new=new.replace(a,z,1)
  one(old,new)
 # Keep tracing entirely in the diagnostic executable, never in signed uBO.
 own='#include "'+p[:-2]+'h"\n'
 # tabs_api.cc and .cc => .h (p[:-2] removes cc and keeps dot)
 if own not in s:raise ValueError('Missing own header '+own)
 inc=''
 if '#include "build/build_config.h"' not in s:inc+='\n#include "build/build_config.h"\n'
 if '#include "base/strings/stringprintf.h"' not in s:inc+='\n#include "base/strings/stringprintf.h"\n'
 inc+='\n#if BUILDFLAG(IS_ANDROID)\n#include <android/trace.h>\n#endif\n'
 pinned=fn in ('web_navigation_api.cc','tabs_api.cc')
 if pinned:
  if '#include "extensions/common/extension.h"' not in s:inc+='\n#include "extensions/common/extension.h"\n'
  inc+='\n#if BUILDFLAG(IS_ANDROID)\n#include "extensions/browser/raws_pinned_ubo.h"\n#endif\n'
 after(own,inc)
 helper='''\nnamespace {
// QA-only numeric milestones. No URLs, filter text, or identifiers from web
// content. Ephemeral integer Chromium tab/frame identifiers correlate events.
void TraceSandiumPopupQA(const char* stage, int a = -1, int b = -1,
                         int c = -1, int d = -1) {
#if BUILDFLAG(IS_ANDROID)
  if (!ATrace_isEnabled()) {
    return;
  }
  const auto name = base::StringPrintf("SandiumPopupQA.%s:%d:%d:%d:%d",
                                       stage, a, b, c, d);
  ATrace_beginSection(name.c_str());
  ATrace_endSection();
#else
  (void)stage;
  (void)a;
  (void)b;
  (void)c;
  (void)d;
#endif
}
'''
 if pinned:helper+='''\nvoid TraceSandiumPopupPinnedUboQA(const extensions::Extension* extension,
                                   const char* stage, int tab, int frame = -1,
                                   int detail = -1) {
#if BUILDFLAG(IS_ANDROID)
  if (ATrace_isEnabled() && extension &&
      extension->id() == extensions::raws_pinned_ubo::kExtensionId &&
      extension->version().GetString() ==
          extensions::raws_pinned_ubo::kVersion &&
      extension->public_key() == extensions::raws_pinned_ubo::kSigningPublicKey) {
    TraceSandiumPopupQA(stage, tab, frame, detail);
  }
#else
  (void)extension;
  TraceSandiumPopupQA(stage, tab, frame, detail);
#endif
}
'''
 helper+='}  // namespace\n\n'
 if fn.startswith('tab_model') or fn.startswith('tab_web_'):anchor='using base::android::AttachCurrentThread;\n'
 else: anchor='namespace extensions {\n'
 before(anchor,helper)
 if fn=='tab_web_contents_delegate_android.cc':
  func_edit('WebContents* TabWebContentsDelegateAndroid::OpenURLFromTab(', 'bool TabWebContentsDelegateAndroid::ShouldResumeRequestsForCreatedWindow()',[
   ('  WindowOpenDisposition disposition = params.disposition;\n','  WindowOpenDisposition disposition = params.disposition;\n  TraceSandiumPopupQA("OpenRoute", static_cast<int>(disposition),\n                       params.is_renderer_initiated, params.started_from_context_menu,\n                       params.user_gesture);\n'),
   ('    if (!popup_delegate) {\n      return nullptr;','    if (!popup_delegate) {\n      TraceSandiumPopupQA("OpenNativeBlocked", static_cast<int>(disposition));\n      return nullptr;'),
   ('  TabModelList::HandlePopupNavigation(popup_params);\n','  TabModelList::HandlePopupNavigation(popup_params);\n  TraceSandiumPopupQA("OpenReturned", static_cast<int>(disposition),\n                       popup_params->report_android_created_popup_contents,\n                       popup_params->navigated_or_inserted_contents != nullptr);\n'),
  ])
  func_edit('WebContents* TabWebContentsDelegateAndroid::AddNewContents(', 'void TabWebContentsDelegateAndroid::OnDidBlockNavigation(',[
   ('  // No code for this yet.\n','  TraceSandiumPopupQA("AddRoute", static_cast<int>(disposition),\n                       user_gesture, target_url.IsAboutBlank(), source != nullptr);\n  // No code for this yet.\n'),
   ('  // When handled is |true|, ownership has been passed to java, which in turn\n','  TraceSandiumPopupQA("AddReturned", static_cast<int>(disposition), handled);\n  // When handled is |true|, ownership has been passed to java, which in turn\n'),
  ])
 elif fn=='tab_model_jni_bridge.cc':
  before('  if (!report_target || !created_tab ||\n','  TraceSandiumPopupQA("JniCreated", report_target, created_tab != nullptr);\n')
  after('  WebContents* const target = created_tab->web_contents();\n','  TraceSandiumPopupQA("JniModelMatched", target != nullptr, target != source);\n')
  after('    params->navigated_or_inserted_contents = target;\n','    TraceSandiumPopupQA("JniTargetAccepted");\n')
 elif fn=='web_navigation_tab_observer.cc':
  func_edit('void WebNavigationTabObserver::DidOpenRequestedURL(', 'void WebNavigationTabObserver::DispatchCachedOnBeforeNavigate()',[
   ('  auto* navigation_state =\n','  TraceSandiumPopupQA("Observer", ExtensionTabUtil::GetTabId(web_contents()),\n                       -1, static_cast<int>(disposition), renderer_initiated);\n  auto* navigation_state =\n'),
   ('  if (!navigation_state || !navigation_state->CanSendEvents()) {\n','  if (!navigation_state || !navigation_state->CanSendEvents()) {\n    TraceSandiumPopupQA("ObserverNoState",\n                         ExtensionTabUtil::GetTabId(web_contents()));\n'),
   ('      disposition != WindowOpenDisposition::kOffTheRecord) {\n','      disposition != WindowOpenDisposition::kOffTheRecord) {\n    TraceSandiumPopupQA("ObserverDispositionIgnored", static_cast<int>(disposition));\n'),
   ('  if (!api) {\n','  if (!api) {\n    TraceSandiumPopupQA("ObserverNoApi");\n'),
   ('  if (!router) {\n','  if (!router) {\n    TraceSandiumPopupQA("ObserverNoRouter");\n'),
   ('  router->RecordNewWebContents(\n','  TraceSandiumPopupQA("ObserverRouting",\n                       ExtensionTabUtil::GetTabId(web_contents()),\n                       new_contents_is_present_in_tabstrip, new_contents != nullptr);\n  router->RecordNewWebContents(\n'),
  ])
 elif fn=='web_navigation_event_router.cc':
  func_edit('void WebNavigationEventRouter::RecordNewWebContents(', 'void WebNavigationEventRouter::TabAdded(',[
   ('  if (source_render_frame_id == 0) {\n','  TraceSandiumPopupQA("RouterEntered",\n                       ExtensionTabUtil::GetTabId(source_web_contents),\n                       source_render_frame_id, not_yet_in_tabstrip);\n  if (source_render_frame_id == 0) {\n    TraceSandiumPopupQA("RouterZeroFrame");\n'),
   ('  if (!tab_observer) {\n','  if (!tab_observer) {\n    TraceSandiumPopupQA("RouterNoObserver");\n'),
   ('  if (!frame_navigation_state || !frame_navigation_state->CanSendEvents()) {\n','  if (!frame_navigation_state || !frame_navigation_state->CanSendEvents()) {\n    TraceSandiumPopupQA("RouterFrameStateRejected");\n'),
   ('  if (not_yet_in_tabstrip) {\n','  if (not_yet_in_tabstrip) {\n    TraceSandiumPopupQA("RouterQueued", source_tab_id, source_extension_frame_id);\n'),
   ('  } else {\n    web_navigation_api_helpers::DispatchOnCreatedNavigationTarget(\n','  } else {\n    TraceSandiumPopupQA("RouterImmediate", source_tab_id,\n                         source_extension_frame_id);\n    web_navigation_api_helpers::DispatchOnCreatedNavigationTarget(\n'),
  ])
  after('  auto iter = pending_web_contents_.find(tab);\n','  TraceSandiumPopupQA("TabAdded", ExtensionTabUtil::GetTabId(tab),\n                       iter != pending_web_contents_.end());\n')
  after('  const PendingWebContents& pending_tab = iter->second;\n','  TraceSandiumPopupQA("QueuedDispatch", pending_tab.source_tab_id(),\n                       ExtensionTabUtil::GetTabId(tab),\n                       pending_tab.source_extension_frame_id());\n')
 elif fn=='web_navigation_api_helpers.cc':
  func_edit('void DispatchOnCreatedNavigationTarget(', 'void DispatchOnErrorOccurred(',[
   ('  details.time_stamp = base::Time::Now().InMillisecondsFSinceUnixEpoch();\n','  details.time_stamp = base::Time::Now().InMillisecondsFSinceUnixEpoch();\n  TraceSandiumPopupQA("NativeEventDispatch", details.source_tab_id,\n                       details.tab_id, details.source_frame_id);\n'),
   ('  DispatchEvent(browser_context, std::move(event), target_url);\n','  DispatchEvent(browser_context, std::move(event), target_url);\n  TraceSandiumPopupQA("NativeEventDispatchReturned", details.source_tab_id,\n                       details.tab_id, details.source_frame_id);\n'),
  ])
 elif fn=='web_navigation_api.cc':
  func_edit('ExtensionFunction::ResponseAction WebNavigationGetFrameFunction::Run()', 'ExtensionFunction::ResponseAction WebNavigationGetAllFramesFunction::Run()',[
   ('    frame_id = *params->details.frame_id;\n','    frame_id = *params->details.frame_id;\n    TraceSandiumPopupPinnedUboQA(extension(), "GetFrame", tab_id, frame_id);\n'),
   ('        !web_contents) {\n','        !web_contents) {\n      TraceSandiumPopupPinnedUboQA(extension(), "GetFrameTabMissing", tab_id, frame_id);\n'),
   ('  if (!frame_navigation_state) {\n','  if (!frame_navigation_state) {\n    TraceSandiumPopupPinnedUboQA(extension(), "GetFrameStateMissing", tab_id, frame_id);\n'),
   ('  if (!FrameNavigationState::IsValidUrl(frame_url)) {\n','  if (!FrameNavigationState::IsValidUrl(frame_url)) {\n    TraceSandiumPopupPinnedUboQA(extension(), "GetFrameURLInvalid", tab_id, frame_id);\n'),
   ('  return RespondNow(ArgumentList(GetFrame::Results::Create(frame_details)));\n','  TraceSandiumPopupPinnedUboQA(extension(), "GetFrameReturned", tab_id, frame_id,\n                               frame_url.IsAboutBlank());\n  return RespondNow(ArgumentList(GetFrame::Results::Create(frame_details)));\n'),
  ])
 elif fn=='tabs_api.cc':
  func_edit('bool TabsRemoveFunction::RemoveTab(', 'void TabsRemoveFunction::TabDestroyed()',[
   ('  WindowController* window = nullptr;\n','  TraceSandiumPopupPinnedUboQA(extension(), "TabsRemove", tab_id);\n  WindowController* window = nullptr;\n'),
   ('      !window) {\n','      !window) {\n    TraceSandiumPopupPinnedUboQA(extension(), "TabsRemoveWindowMissing", tab_id);\n'),
   ('  if (!ExtensionTabUtil::IsTabStripEditable(*window->profile())) {\n','  if (!ExtensionTabUtil::IsTabStripEditable(*window->profile())) {\n    TraceSandiumPopupPinnedUboQA(extension(), "TabsRemoveNotEditable", tab_id);\n'),
   ('  contents->Close();\n','  TraceSandiumPopupPinnedUboQA(extension(), "TabsRemoveClose", tab_id);\n  contents->Close();\n'),
  ])
  after('void TabsRemoveFunction::TabDestroyed() {\n','  TraceSandiumPopupPinnedUboQA(extension(), "TabsRemoveDestroyed", -1, -1,\n                               remaining_tabs_count_);\n')
 else:raise AssertionError(fn)
 # Exact reversibility: every changed byte accounted for by trace insertions.
 undo=s
 for post,pre in reversed(edits):
  assert undo.count(post)==1,(fn,post[:80]);undo=undo.replace(post,pre,1)
 assert undo==original
 assert s!=original
 return s.encode()

def main():
 a=argparse.ArgumentParser();a.add_argument('src',type=Path,nargs='?');a.add_argument('--self-test',action='store_true');a.add_argument('--emit-diff',type=Path);x=a.parse_args()
 if not x.self_test and not x.src:raise ValueError('Explicit Chromium src root required')
 base=Path(__file__).resolve().parent
 if not x.self_test and x.src.resolve()==base:raise ValueError('Cannot alter scratch source root')
 work=[]
 for p in HASHES:
  f=(base/'exact'/Path(p).name) if x.self_test else x.src/p
  if not f.is_file() or f.is_symlink():raise ValueError('Invalid source '+str(f))
  b=f.read_bytes();z=transform(p,b);work.append((p,f,b,z));print(p,sha(b),sha(z))
 if x.emit_diff:
  x.emit_diff.write_bytes(''.join(''.join(difflib.unified_diff(b.decode().splitlines(True),z.decode().splitlines(True),'a/'+p,'b/'+p)) for p,_,b,z in work).encode())
 if not x.self_test:
  for p,f,b,z in work:f.write_bytes(z)
 print('PASS exact 7 trace-only source transforms/reverse recovery; native compilation and runtime still unverified.')

if __name__=='__main__':main()
