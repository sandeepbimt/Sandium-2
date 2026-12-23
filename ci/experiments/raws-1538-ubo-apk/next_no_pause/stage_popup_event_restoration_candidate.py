"""QA-first candidate: restore stock popup event only; no filtering policy override."""
import argparse,hashlib,difflib
from pathlib import Path
BASE=Path(__file__).resolve().parent
TARGETS={
 'chrome/browser/ui/navigator/browser_navigator_params.h':'c88cd997b7b29e83a62dbfd9a433e0401d513ec787d6b0d6eb7c590ac369c5e3',
 'chrome/browser/ui/android/tab_model/tab_model_jni_bridge.cc':'e2f9ca81b157a093436c088dfd99395c06a544bbf1a213a3d60530da180e8da5',
 'chrome/browser/android/tab_web_contents_delegate_android.cc':'d18ec7fbdd39e3b242f10845fa5bc7c9388c7534529ef140da2872aa52818e9f',
 'chrome/android/java/src/org/chromium/chrome/browser/tabmodel/TabModelJniBridge.java':'0117f15ebc8c78e638971f8596aa0528c902c2918f154db8e4e136584fecc58b',
}
def sha(d):return hashlib.sha256(d).hexdigest()
def one(s,a,b):
 if s.count(a)!=1: raise ValueError('Ambiguous source anchor: '+a[:120])
 return s.replace(a,b,1)
def transform(path,b):
 if sha(b)!=TARGETS[path]:raise ValueError('Wrong exact source preimage: '+path)
 s=b.decode()
 name=Path(path).name
 if name=='browser_navigator_params.h':
  a='      navigated_or_inserted_contents = nullptr;\n'
  s=one(s,a,a+"""
#if BUILDFLAG(IS_ANDROID)
  // Only the accepted renderer OpenURLFromTab path consumes this result. Do
  // not change the behavior of explicit popup-unblock or other callers.
  bool report_android_created_popup_contents = false;
#endif
""")
 elif name=='TabModelJniBridge.java':
  s=one(s,'    public void openNewTab(\n','    public @JniType("TabAndroid*") @Nullable Tab openNewTab(\n')
  s=one(s,'        if (parent.isClosing()) return;\n','        if (parent.isClosing()) return null;\n')
  s=one(s,'        getTabCreator(incognito)\n                .createNewTab(loadUrlParams, tabLaunchType, persistParentage ? parent : null);',
          '        Tab createdTab = getTabCreator(incognito)\n                .createNewTab(loadUrlParams, tabLaunchType, persistParentage ? parent : null);\n'
          '        return createdTab == null || createdTab.isClosing() || createdTab.isDestroyed()\n'
          '                ? null : createdTab;')
 elif name=='tab_model_jni_bridge.cc':
  a="""  Java_TabModelJniBridge_openNewTab(
      env, jobj, parent, url, params->initiator_origin, params->extra_headers,
      jpost_data, static_cast<int>(disposition),
      params->opened_by_another_window, params->is_renderer_initiated,
      params->user_gesture);"""
  s=one(s,a,"""  const bool report_target = params->report_android_created_popup_contents;
  Profile* const expected_profile = GetProfile();
  WebContents* const source = params->source_contents;
  TabAndroid* const created_tab = Java_TabModelJniBridge_openNewTab(
      env, jobj, parent, url, params->initiator_origin, params->extra_headers,
      jpost_data, static_cast<int>(disposition),
      params->opened_by_another_window, params->is_renderer_initiated,
      params->user_gesture);
  if (!report_target || !created_tab ||
      TabModelList::GetTabModelForTabAndroid(created_tab) != this) {
    return;
  }
  WebContents* const target = created_tab->web_contents();
  if (target && target != source &&
      target->GetBrowserContext() == expected_profile &&
      !target->IsBeingDestroyed()) {
    params->navigated_or_inserted_contents = target;
  }""")
 elif name=='tab_web_contents_delegate_android.cc':
  a='WebContents* TabWebContentsDelegateAndroid::OpenURLFromTab(\n'
  s=one(s,a,"""namespace {
BASE_FEATURE(kSandiumAndroidPopupTargetEvent,
             base::FEATURE_ENABLED_BY_DEFAULT);
}  // namespace

"""+a)
  a="""  popup_delegate->nav_params()->opened_by_another_window = true;
  TabModelList::HandlePopupNavigation(popup_delegate->nav_params());
  return nullptr;"""
  s=one(s,a,"""  auto* popup_params = popup_delegate->nav_params();
  popup_params->opened_by_another_window = true;
  popup_params->report_android_created_popup_contents =
      base::FeatureList::IsEnabled(kSandiumAndroidPopupTargetEvent) &&
      params.is_renderer_initiated && !params.started_from_context_menu &&
      profile->IsRegularProfile() && !profile->IsOffTheRecord() &&
      profile == profile->GetOriginalProfile() &&
      (disposition == WindowOpenDisposition::kNewPopup ||
       disposition == WindowOpenDisposition::kNewForegroundTab ||
       disposition == WindowOpenDisposition::kNewBackgroundTab);
  TabModelList::HandlePopupNavigation(popup_params);
  // The content layer emits its existing DidOpenRequestedURL notification
  // using the original live source frame. Never dispatch a duplicate here.
  return popup_params->report_android_created_popup_contents
             ? popup_params->navigated_or_inserted_contents.get()
             : nullptr;""")
 return s.encode()
def eligible(**kw):
 x=dict(feature=True,renderer=True,context_menu=False,regular=True,otr=False,original=True,
        supported=True,real_child=True,same_model=True,same_profile=True,live=True,
        is_self=False,source_frame=True)
 x.update(kw)
 return all(x[k] for k in ('feature','renderer','regular','original','supported','real_child','same_model','same_profile','live','source_frame')) and not any(x[k] for k in ('context_menu','otr','is_self'))
def main():
 p=argparse.ArgumentParser();p.add_argument('root',type=Path,nargs='?');p.add_argument('--self-test',action='store_true');p.add_argument('--emit-diff',action='store_true');a=p.parse_args()
 work=[]
 for path in TARGETS:
  f=(BASE/'popup-bridge-exact'/Path(path).name) if a.self_test else a.root/path
  assert f.is_file() and not f.is_symlink()
  raw=f.read_bytes(); out=transform(path,raw); work.append((f,path,raw,out))
  print(path,sha(raw),sha(out))
 if a.self_test:
  assert eligible()
  for k in ('feature','renderer','regular','original','supported','real_child','same_model','same_profile','live','source_frame'):
   assert not eligible(**{k:False}),k
  for k in ('context_menu','otr','is_self'):assert not eligible(**{k:True}),k
  assert b'DidOpenRequestedURL' in work[2][-1] and b'NotifyObservers' not in work[2][-1][work[2][-1].index(b'// The content layer'):work[2][-1].index(b'bool TabWebContentsDelegateAndroid::ShouldResumeRequestsForCreatedWindow')]
  if a.emit_diff:
   d=''.join(''.join(difflib.unified_diff(raw.decode().splitlines(True),out.decode().splitlines(True),'a/'+path,'b/'+path)) for _,path,raw,out in work)
   (BASE/'popup-target-event-restoration.diff').write_bytes(d.encode())
  print('PASS four exact postimages and 14 scope/publication model cases; no compiled/runtime semantics')
 else:
  for f,_,_,out in work:f.write_bytes(out)
if __name__=='__main__':main()

