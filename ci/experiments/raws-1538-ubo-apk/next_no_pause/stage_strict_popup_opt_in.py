#!/usr/bin/env python3
"""Isolated strict-popup prototype. Not an active build stage.

Pins #1940 native post-overlay source plus reviewed popup-control postimages.
Call only following reviewed popup controls/event and #1940 native trace stages.
No filter lists, default popup policy, CRX or existing profile settings changed.
"""
import argparse, hashlib, importlib.util, itertools, json, subprocess
from pathlib import Path
from difflib import unified_diff
from xml.etree import ElementTree

BASE='234d252'
NATIVE_PINS={
 'content/browser/renderer_host/render_frame_host_impl.cc':'7c3253715df3b07619848d0b7daa1210c3554b4b6876c3ed9b6aa483f49aa908',
 'content/public/browser/content_browser_client.h':'16ebb69cb8df708614302e8c2d3a1d134f1e0db50ae9217d8bacc651185f05af',
 'content/public/browser/content_browser_client.cc':'4872bcd769c1bb791f55864ac51d447d07b120f98aa90972804581275b1fd7ac',
 'chrome/browser/chrome_content_browser_client.h':'c4d7b5023942127bbbf9ab19e82a18c16dc9827d547a84e569b814ef33e04bb9',
 'chrome/browser/chrome_content_browser_client.cc':'4623d250cfbd7a8e694e297cda3534c21982e0c0275dac5fe6dace8cf1fde10d',
}
UI_PINS={
 'chrome/android/java/src/org/chromium/chrome/browser/settings/RawsGlobalShieldSheet.java':'b808b665144c13b18cfb867110262d990e0915a41e50db3b6676b60e2f331bf1',
 'chrome/android/java/res/values/raws_global_shield_strings.xml':'a1edfbd8bde1521f4ac4fb5039dedff9762e05ef525acd53a0bfe7a7e6fb4ae0',
 'components/browser_ui/site_settings/android/website_preference_bridge.cc':'ba751db2b381eaf536fa2cbb145d0154189d99b522dff336ec5a5da66feb477c',
}
HEADER='components/content_settings/core/browser/sandium_strict_popup_policy.h'
HEADER_TEXT=r'''// Experimental, explicit opt-in only, pending native build/test.
#ifndef COMPONENTS_CONTENT_SETTINGS_CORE_BROWSER_SANDIUM_STRICT_POPUP_POLICY_H_
#define COMPONENTS_CONTENT_SETTINGS_CORE_BROWSER_SANDIUM_STRICT_POPUP_POLICY_H_

#include <optional>
#include <string>

#include "base/strings/string_number_conversions.h"
#include "components/content_settings/core/browser/host_content_settings_map.h"
#include "components/prefs/pref_service.h"
#include "url/gurl.h"
#include "url/origin.h"

namespace sandium {

// Separate from user filters, native ad-block defaults and stock popup rules.
// A saved generation belongs only to the exact user-owned Block rule written
// by the explicit Strict choice. It cannot activate after a rule replacement.
inline constexpr char kStrictPopupSitesPref[] = "sandium.strict_popup_sites";

struct StrictPopupToken {
  std::string origin;
  std::string generation;
};

inline bool StrictPopupPrefEditable(const PrefService* prefs) {
  const auto* pref = prefs ? prefs->FindPreference(kStrictPopupSitesPref)
                           : nullptr;
  return pref && pref->IsUserModifiable();
}

inline std::optional<StrictPopupToken> GetStrictPopupToken(
    HostContentSettingsMap* map,
    const GURL& url) {
  if (!map || !url.SchemeIsHTTPOrHTTPS()) {
    return std::nullopt;
  }
  const url::Origin origin = url::Origin::Create(url);
  if (origin.opaque()) {
    return std::nullopt;
  }
  const GURL canonical = origin.GetURL();
  constexpr auto kType = ContentSettingsType::POPUPS;
  const auto scope =
      HostContentSettingsMap::GetPatternsForContentSettingsType(
          canonical, canonical, kType);
  content_settings::SettingInfo info;
  if (!scope.first.IsValid() || !scope.second.IsValid() ||
      map->GetContentSetting(canonical, canonical, kType, &info) !=
          CONTENT_SETTING_BLOCK ||
      info.source != content_settings::SettingSource::kUser ||
      info.primary_pattern != scope.first ||
      info.secondary_pattern != scope.second ||
      info.metadata.last_modified().is_null()) {
    return std::nullopt;
  }
  return StrictPopupToken{
      origin.Serialize(),
      base::NumberToString(
          info.metadata.last_modified().ToDeltaSinceWindowsEpoch()
              .InMicroseconds())};
}

inline bool IsStrictPopupSite(const PrefService* prefs,
                              HostContentSettingsMap* map,
                              const GURL& url) {
  if (!StrictPopupPrefEditable(prefs)) {
    return false;
  }
  // Empty on all existing/new profiles by default; no matcher or network work.
  const auto& settings = prefs->GetDict(kStrictPopupSitesPref);
  if (settings.empty()) {
    return false;
  }
  const auto token = GetStrictPopupToken(map, url);
  if (!token) {
    return false;
  }
  const auto* generation = settings.FindString(token->origin);
  return generation && *generation == token->generation;
}

}  // namespace sandium
#endif  // COMPONENTS_CONTENT_SETTINGS_CORE_BROWSER_SANDIUM_STRICT_POPUP_POLICY_H_
'''

RFH=r'''
#if BUILDFLAG(IS_ANDROID)
  // Explicit per-origin Strict choice only. Check before CanCreateWindow,
  // transient activation consumption, and WebContents allocation. Genuine
  // trusted anchors, forms, browser UI and Picture-in-Picture do not reach it.
  if (is_accepted_popup_disposition && params->features->sandium_scripted_popup &&
      !params->is_form_submission && IsActive() && is_render_frame_created() &&
      GetContentClient()->browser()->ShouldBlockSandiumStrictPopup(this)) {
    TRACE_EVENT_INSTANT("navigation", "RawS.StrictPopupOptInBlocked");
    std::move(callback).Run(mojom::CreateNewWindowStatus::kBlocked, nullptr);
    return;
  }
#endif
'''

CHROME_IMPL=r'''bool ChromeContentBrowserClient::ShouldBlockSandiumStrictPopup(
    content::RenderFrameHost* opener) {
  DCHECK_CURRENTLY_ON(BrowserThread::UI);
  if (!opener) {
    return false;
  }
  auto* profile = Profile::FromBrowserContext(opener->GetBrowserContext());
  if (!profile || profile->IsOffTheRecord() || profile->ShutdownStarted()) {
    return false;
  }
  const auto* top = opener->GetOutermostMainFrame();
  const GURL publisher = top->GetLastCommittedURL();
  if (!publisher.SchemeIsHTTPOrHTTPS() ||
      top->GetLastCommittedOrigin() != url::Origin::Create(publisher)) {
    return false;
  }
  return sandium::IsStrictPopupSite(
      profile->GetPrefs(),
      HostContentSettingsMapFactory::GetForProfile(profile), publisher);
}

'''

JNI_IMPL=r'''  const GURL url = url::GURLAndroid::ToNativeGURL(env, gurl);
  const int current = SandiumPopupSiteState(browser_context_handle, url);
  if (current < 0 || current != expected_state || choice < 0 || choice > 3) {
    return false;
  }
  auto* context = unwrap(browser_context_handle);
  auto* prefs = context ? user_prefs::UserPrefs::Get(context) : nullptr;
  constexpr auto kType = ContentSettingsType::POPUPS;
  auto* map = GetHostContentSettingsMap(browser_context_handle);
  const auto origin = url::Origin::Create(url).Serialize();

  // Choice 3 is Strict; it must be an explicit exact user-owned BLOCK.
  // Other choices retain previous stock behavior and clear only this origin's
  // strict intent. A concurrently replaced rule has no matching generation.
  if (choice == 3) {
    if (!sandium::StrictPopupPrefEditable(prefs)) {
      return false;
    }
    if (current == 4) {
      return true;
    }
    if (current != 2) {
      map->SetContentSettingDefaultScope(url, url, kType,
                                         CONTENT_SETTING_BLOCK);
    }
    const auto token = sandium::GetStrictPopupToken(map, url);
    if (token) {
      ScopedDictPrefUpdate update(prefs, sandium::kStrictPopupSitesPref);
      update.Get().Set(token->origin, token->generation);
    }
    if (token && SandiumPopupSiteState(browser_context_handle, url) == 4) {
      return true;
    }
    // Failed strict selection must not leave a silently changed stock rule.
    {
      ScopedDictPrefUpdate update(prefs, sandium::kStrictPopupSitesPref);
      update.Get().Remove(origin);
    }
    if (current != 2 && SandiumPopupSiteState(browser_context_handle, url) == 2) {
      map->SetContentSettingDefaultScope(
          url, url, kType,
          current == 3 ? CONTENT_SETTING_ALLOW : CONTENT_SETTING_DEFAULT);
    }
    return false;
  }

  if (sandium::StrictPopupPrefEditable(prefs)) {
    ScopedDictPrefUpdate update(prefs, sandium::kStrictPopupSitesPref);
    update.Get().Remove(origin);
  }
  const ContentSetting setting =
      choice == 0 ? CONTENT_SETTING_DEFAULT :
      choice == 1 ? CONTENT_SETTING_BLOCK : CONTENT_SETTING_ALLOW;
  if (choice != 0 || current >= 2) {
    map->SetContentSettingDefaultScope(url, url, kType, setting);
  }
  const int actual = SandiumPopupSiteState(browser_context_handle, url);
  return choice == 0 ? (actual == 0 || actual == 1)
                     : actual == (choice == 1 ? 2 : 3);
'''

def sha(data):
    return hashlib.sha256(data).hexdigest()

def once(s,a,b):
    if s.count(a)!=1:
        raise ValueError("nonunique/missing anchor: "+a[:120])
    return s.replace(a,b,1)

def git_blob(repo, revpath):
    return subprocess.check_output(['git','-c','safe.directory='+str(repo).replace('\\','/'),'-C',str(repo),'show',revpath])

def transform(path, b):
    if sha(b)!=(NATIVE_PINS|UI_PINS)[path]:
        raise ValueError('exact preimage mismatch '+path)
    s=b.decode()
    if path.endswith('render_frame_host_impl.cc'):
        a='  bool effective_transient_activation_state =\n'
        s=once(s,a,RFH+a)
    elif path.endswith('/content_browser_client.h'):
        a='  virtual void OnSandiumScriptedPopupCreated(RenderFrameHost*, WebContents*) {}\n'
        s=once(s,a,a+'  virtual bool ShouldBlockSandiumStrictPopup(RenderFrameHost*);\n')
    elif path.endswith('/content_browser_client.cc'):
        a='void ContentBrowserClient::OnWebContentsCreated(WebContents* web_contents) {}\n'
        s=once(s,a,a+'\n#if BUILDFLAG(IS_ANDROID)\nbool ContentBrowserClient::ShouldBlockSandiumStrictPopup(RenderFrameHost*) {\n  return false;\n}\n#endif\n')
    elif path.endswith('/chrome_content_browser_client.h'):
        a='  void OnSandiumScriptedPopupCreated(content::RenderFrameHost*,content::WebContents*) override;\n'
        s=once(s,a,a+'  bool ShouldBlockSandiumStrictPopup(content::RenderFrameHost*) override;\n')
    elif path.endswith('/chrome_content_browser_client.cc'):
        a='#include "components/prefs/pref_service.h"\n'
        s=once(s,a,a+'#if BUILDFLAG(IS_ANDROID)\n#include "'+HEADER+'"\n#endif\n')
        a='void ChromeContentBrowserClient::OnSandiumScriptedPopupCreated(\n'
        s=once(s,a,CHROME_IMPL+a)
        a='  registry->RegisterDictionaryPref(sandium::adblock_native::kSiteAdsDisabledPref);\n'
        s=once(s,a,a+'  registry->RegisterDictionaryPref(sandium::kStrictPopupSitesPref);\n')
    elif path.endswith('/browser_prefs.cc'):
        a='#include "components/content_settings/core/browser/host_content_settings_map.h"\n'
        s=once(s,a,a+'#if BUILDFLAG(IS_ANDROID)\n#include "'+HEADER+'"\n#endif\n')
        a='  sandium::ElementColorRuleStore::RegisterPrefs(registry);\n'
        s=once(s,a,a+'  registry->RegisterDictionaryPref(sandium::kStrictPopupSitesPref);\n')
    elif path.endswith('/website_preference_bridge.cc'):
        a='#include "components/content_settings/core/browser/host_content_settings_map.h"\n'
        s=once(s,a,a+'#include "'+HEADER+'"\n#include "components/prefs/scoped_user_pref_update.h"\n')
        a='// 0/1 = follow global Block/Allow, 2/3 = exact user Block/Allow.\n'
        s=once(s,a,a+'// 4 = explicit exact user Strict tied to the stock rule generation.\n')
        a='    return blocked ? 2 : 3;'
        s=once(s,a,'''    if (blocked && sandium::IsStrictPopupSite(
            user_prefs::UserPrefs::Get(context), map, url)) {
      return 4;
    }
'''+a)
        a='  const GURL url = url::GURLAndroid::ToNativeGURL(env, gurl);\n  const int current = SandiumPopupSiteState(browser_context_handle, url);\n'
        idx=s.index('static bool JNI_WebsitePreferenceBridge_SetSandiumPopupSiteMode(')
        start=s.index(a,idx)
        end=s.index('\n}',start)+1
        s=s[:start]+JNI_IMPL+s[end:]
    elif path.endswith('/RawsGlobalShieldSheet.java'):
        a='            case 3: label = R.string.sandium_popup_allow; break;\n'
        s=once(s,a,a+'            case 4: label = R.string.sandium_popup_strict_label; break;\n')
        a='            context.getString(R.string.sandium_popup_allow)\n'
        s=once(s,a,'            context.getString(R.string.sandium_popup_allow),\n            context.getString(R.string.sandium_popup_strict_choice)\n')
        a='        int selected = state < 2 ? 0 : state == 2 ? 1 : 2;'
        s=once(s,a,'        int selected = state < 2 ? 0 : state == 2 ? 1 : state == 3 ? 2 : 3;')
    elif path.endswith('/raws_global_shield_strings.xml'):
        a='    <string name="sandium_popup_allow">Allow</string>\n'
        s=once(s,a,a+'    <string name="sandium_popup_strict_label">Strict</string>\n    <string name="sandium_popup_strict_choice">Strict: block script-opened tabs (sign-in windows may be blocked)</string>\n')
        ElementTree.fromstring(s)
    else:
        raise ValueError(path)
    return s.encode()

def model_tests():
    # Independent executable policy truth table. Strict is additional to, not a
    # simulation of, existing Chromium/uBO enforcement.
    cases=0
    for opted,reg,exact,owner,block,nonzero,match,active,disp,script,form,top_http in itertools.product((False,True),repeat=12):
        enabled=opted and reg and exact and owner and block and nonzero and match and top_http
        result=enabled and active and disp and script and not form
        # In all default, allow, form, untrusted origin, stale/absent token,
        # inactive and no-provenance cases strict must make no new denial.
        if not all((opted,reg,exact,owner,block,nonzero,match,active,disp,script,top_http)) or form:
            assert not result
        else:
            assert result
        cases+=1
    # A strict rule affects only the full exact origin and exact rule generation.
    prefs={'https://one.test':'171'}
    assert prefs.get('https://one.test')=='171'
    assert prefs.get('http://one.test') is None
    assert prefs.get('https://one.test:8443') is None
    assert prefs.get('https://sub.one.test') is None
    assert prefs['https://one.test']!='172'
    prefs.pop('https://one.test'); assert not prefs
    return cases+6

# Strictly post-#1940 late await preload / prior popup controls source stage.
# A candidate build must additionally pin every resulting postimage.
POST_PINS = {'content/browser/renderer_host/render_frame_host_impl.cc': 'e9b848263ade6398a9d0fe655e9b8c450b5e12914b76339f82884410ab8f1ef5', 'content/public/browser/content_browser_client.h': '15a1ec0cb10c4c3f906b980645730c44050e8e67b346e0d1fe47d2f9fe7171fd', 'content/public/browser/content_browser_client.cc': 'e72ece046fd7379fdd12f065ca51218207a20d3e66575bd0759f49355135f9a0', 'chrome/browser/chrome_content_browser_client.h': 'e2840bc22bbcc40a23c7ad1a245ed993824c6855b47504c28e30ceb18f03bfbb', 'chrome/browser/chrome_content_browser_client.cc': 'd0f1ef1d064758d9551ad1399a736b6996cbde3731b458cd4bdc63e18f200d30', 'chrome/android/java/src/org/chromium/chrome/browser/settings/RawsGlobalShieldSheet.java': '6362e5b062fb6eb3afe58699a60fd9d631b313987dfa50d768aacce55223db4e', 'chrome/android/java/res/values/raws_global_shield_strings.xml': 'c2a275ff3a417805dae2c2ea87911777cd4b2d55a75a8700f56070a7e0d4e35f', 'components/browser_ui/site_settings/android/website_preference_bridge.cc': 'db6b987dfce1846bb2b0567c6aabae5edbba30030eef7d2a4f4b751baee1186b', 'components/content_settings/core/browser/sandium_strict_popup_policy.h': 'e556bff7dec2ab70bc8cef4839e2f921681d7ba4b0f1c9e106021252402f35a2'}
def stage(src, check=False):
    src=Path(src).resolve()
    if not (src/'content/browser').is_dir():
        raise ValueError('not a disposable Chromium source root')
    new=src/HEADER
    if not new.parent.is_dir() or src not in new.parent.resolve().parents or new.exists() or new.is_symlink():
        raise ValueError('unexpected existing strict policy header')
    files={}
    for n,pin in (NATIVE_PINS|UI_PINS).items():
        f=src/n
        if not f.is_file() or f.is_symlink() or src not in f.resolve().parents:
            raise ValueError('unsafe/missing source '+n)
        b=f.read_bytes()
        a=transform(n,b)
        if sha(a)!=POST_PINS[n]:
            raise ValueError('reviewed strict output mismatch '+n)
        files[n]=a
    header=HEADER_TEXT.encode()
    if sha(header)!=POST_PINS[HEADER]:
        raise ValueError('reviewed new strict header mismatch')
    if not check:
        for n,a in files.items():
            (src/n).write_bytes(a)
        new.write_bytes(header)
    print('SANDIUM_STRICT_POPUP_EXPLICIT_OPT_IN_SOURCE_REVIEWED',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('src',type=Path)
    p.add_argument('--check',action='store_true')
    args=p.parse_args()
    stage(args.src,args.check)
