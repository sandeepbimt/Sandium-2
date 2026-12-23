"""Scratch only: native popup preference bridge and Lens/global UI. No policy rewrite.
Uses Chromium TOP_ORIGIN_ONLY_SCOPE POPUPS and immutable UBO. Stage only after all existing UI layers.
--check runs transforms and prints input/output hashes without writing. Candidate is NOT native-compiled.
"""
import argparse, hashlib, re, xml.etree.ElementTree as ET
from pathlib import Path
from difflib import unified_diff

ROOT='chrome/android/java/'
SHEET=ROOT+'src/org/chromium/chrome/browser/settings/RawsGlobalShieldSheet.java'
GLOBAL=ROOT+'src/org/chromium/chrome/browser/settings/RawsProtectionSettings.java'
LAYOUT=ROOT+'res/layout/raws_global_shield_sheet.xml'
PREFS=ROOT+'res/xml/raws_protection_preferences.xml'
STRINGS=ROOT+'res/values/raws_global_shield_strings.xml'
BRIDGE='components/browser_ui/site_settings/android/java/src/org/chromium/components/browser_ui/site_settings/WebsitePreferenceBridge.java'
NATIVE='components/browser_ui/site_settings/android/website_preference_bridge.cc'
TARGETS=(SHEET,GLOBAL,LAYOUT,PREFS,STRINGS,BRIDGE,NATIVE)
PINS={SHEET:'03499ae5f61d2999c4936a59c5fcdcd881382c1421f2b136d7b440d6681b37e6',
      GLOBAL:'697d83e28fa033632b8472493ca74410d64b6bf310319825b95c59d81392f631',
      LAYOUT:'d647e33d268a4541e785f0b2e8c8abeebda13fe4b165b8b1ef079f5716386313',
      PREFS:'481ff2318705e1574848659904fd98715215b1467ac310cdae75b0b89010be62',
      STRINGS:'0cb0865de30adcc17ade23d540b0b401d5377711aea97b938cdd7c5effb255d2',
      BRIDGE:'53a99aac24ab9abcbd1ef008bd843306e52f86eac4f90183da4c7d510ca31623',
      NATIVE:'93eb7b5568bfe26f5cfa1f70d66fe29abe6495cfc3b4251a6759049e62f82362'}
NS='{http://schemas.android.com/apk/res/android}'

def sha(b): return hashlib.sha256(b).hexdigest()
def once(s,a,b):
    if s.count(a)!=1: raise ValueError("Wrong/ambiguous anchor: "+a[:200])
    return s.replace(a,b,1)
def add_import(s, name):
    token='import '+name+';\n'
    return s if token in s else once(s,'import org.chromium.chrome.R;\n','import org.chromium.chrome.R;\n'+token)

CXX=r'''
namespace {

// Return the effective popup setting AND ownership; no parallel pref store.
// 0/1 = follow global Block/Allow, 2/3 = exact user Block/Allow.
// -2/-3 = existing broader or managed Block/Allow; -1 = unavailable.
// Do not write a wider exception or pretend that an inherited rule was reset.
int SandiumPopupSiteState(const JavaRef<jobject>& browser_context_handle,
                          const GURL& url) {
  BrowserContext* context = unwrap(browser_context_handle);
  if (!context || context->IsOffTheRecord() || !url.SchemeIsHTTPOrHTTPS()) {
    return -1;
  }
  auto* map = GetHostContentSettingsMap(browser_context_handle);
  constexpr auto kType = ContentSettingsType::POPUPS;
  const auto scope =
      HostContentSettingsMap::GetPatternsForContentSettingsType(url, url, kType);
  if (!scope.first.IsValid() || !scope.second.IsValid()) {
    return -1;
  }
  content_settings::SettingInfo info;
  const ContentSetting effective = map->GetContentSetting(url, url, kType, &info);
  if (effective != CONTENT_SETTING_BLOCK && effective != CONTENT_SETTING_ALLOW) {
    return -1;
  }
  const bool blocked = effective == CONTENT_SETTING_BLOCK;
  if (info.source != content_settings::SettingSource::kUser ||
      !IsContentSettingUserModifiable(browser_context_handle, kType)) {
    return blocked ? -2 : -3;
  }
  if (info.primary_pattern == ContentSettingsPattern::Wildcard() &&
      info.secondary_pattern == ContentSettingsPattern::Wildcard()) {
    return blocked ? 0 : 1;
  }
  if (info.primary_pattern == scope.first &&
      info.secondary_pattern == scope.second) {
    return blocked ? 2 : 3;
  }
  return blocked ? -2 : -3;
}

}  // namespace

static int JNI_WebsitePreferenceBridge_GetSandiumPopupSiteState(
    JNIEnv* env,
    const JavaRef<jobject>& browser_context_handle,
    const JavaRef<jobject>& gurl) {
  return SandiumPopupSiteState(browser_context_handle,
                               url::GURLAndroid::ToNativeGURL(env, gurl));
}

static bool JNI_WebsitePreferenceBridge_SetSandiumPopupSiteMode(
    JNIEnv* env,
    const JavaRef<jobject>& browser_context_handle,
    const JavaRef<jobject>& gurl,
    int expected_state,
    int choice) {
  DCHECK_CURRENTLY_ON(BrowserThread::UI);
  const GURL url = url::GURLAndroid::ToNativeGURL(env, gurl);
  const int current = SandiumPopupSiteState(browser_context_handle, url);
  if (current < 0 || current != expected_state || choice < 0 || choice > 2) {
    return false;
  }
  constexpr auto kType = ContentSettingsType::POPUPS;
  auto* map = GetHostContentSettingsMap(browser_context_handle);
  const ContentSetting setting =
      choice == 0 ? CONTENT_SETTING_DEFAULT :
      choice == 1 ? CONTENT_SETTING_BLOCK : CONTENT_SETTING_ALLOW;
  // A Follow reset removes ONLY the default-scope exact rule. Never clear
  // security state, policy, broader domains, Safe Browsing or filter rules.
  if (choice != 0 || current >= 2) {
    map->SetContentSettingDefaultScope(url, url, kType, setting);
  }
  const int actual = SandiumPopupSiteState(browser_context_handle, url);
  return choice == 0 ? (actual == 0 || actual == 1)
                     : actual == (choice == 1 ? 2 : 3);
}

'''

JB=r'''
    /** Sandium Lens state for stock popups; other protections remain independent. */
    public static int getSandiumPopupSiteState(
            BrowserContextHandle browserContextHandle, GURL url) {
        return WebsitePreferenceBridgeJni.get()
                .getSandiumPopupSiteState(browserContextHandle, url);
    }

    /** Exact current user rule only; checked again in native before writing. */
    public static boolean setSandiumPopupSiteMode(
            BrowserContextHandle browserContextHandle, GURL url,
            int expectedState, int choice) {
        return WebsitePreferenceBridgeJni.get()
                .setSandiumPopupSiteMode(browserContextHandle, url, expectedState, choice);
    }

'''
JN=r'''
        int getSandiumPopupSiteState(BrowserContextHandle browserContextHandle, GURL url);
        boolean setSandiumPopupSiteMode(BrowserContextHandle browserContextHandle,
                GURL url, int expectedState, int choice);

'''

GL=r'''
    private void bindSandiumPopupBlocker() {
        ChromeSwitchPreference row = findPreference("sandium_popup_blocker");
        if (row == null) return;
        Profile profile = getProfile();
        boolean available = profile.isNativeInitialized() && !profile.isOffTheRecord();
        row.setEnabled(available && WebsitePreferenceBridge.isContentSettingUserModifiable(
                profile, ContentSettingsType.POPUPS));
        if (!available) return;
        row.setChecked(!WebsitePreferenceBridge.isContentSettingEnabled(
                profile, ContentSettingsType.POPUPS));
        row.setOnPreferenceChangeListener((pref, value) -> {
            if (getProfile() != profile || !profile.isNativeInitialized()
                    || profile.isOffTheRecord()
                    || !WebsitePreferenceBridge.isContentSettingUserModifiable(
                            profile, ContentSettingsType.POPUPS)) return false;
            boolean block = (boolean) value;
            WebsitePreferenceBridge.setContentSettingEnabled(
                    profile, ContentSettingsType.POPUPS, !block);
            return block == !WebsitePreferenceBridge.isContentSettingEnabled(
                    profile, ContentSettingsType.POPUPS);
        });
    }

'''
LENS=r'''
    private void configureSandiumPopupBlocker() {
        TextView row = mContent.findViewById(R.id.sandium_lens_popup_blocker);
        var tab = mSiteTab;
        var contents = mSiteWebContents;
        var url = mCommittedSiteUrl;
        int state = -1;
        if (tab != null && contents != null && url != null && stillOwnsSite()
                && tab.getProfile().isNativeInitialized()
                && !tab.getProfile().isOffTheRecord()) {
            state = WebsitePreferenceBridge.getSandiumPopupSiteState(tab.getProfile(), url);
        }
        row.setText(sandiumPopupRowLabel(state));
        row.setContentDescription(row.getText());
        row.setFilterTouchesWhenObscured(true);
        row.setEnabled(state >= 0);
        row.setFocusable(state >= 0);
        row.setAlpha(state >= 0 ? 1f : 0.55f);
        row.setOnClickListener(state >= 0 ? view -> showSandiumPopupBlocker() : null);
    }

    private String sandiumPopupRowLabel(int state) {
        int label;
        switch (state) {
            case 0: label = R.string.sandium_popup_follow_on; break;
            case 1: label = R.string.sandium_popup_follow_off; break;
            case 2: label = R.string.sandium_popup_block; break;
            case 3: label = R.string.sandium_popup_allow; break;
            case -2: label = R.string.sandium_popup_existing_block; break;
            case -3: label = R.string.sandium_popup_existing_allow; break;
            default: label = R.string.sandium_popup_unavailable;
        }
        return mContent.getContext().getString(R.string.sandium_popup_row,
                mContent.getContext().getString(label));
    }

    private void showSandiumPopupBlocker() {
        var tab = mSiteTab;
        var contents = mSiteWebContents;
        var url = mCommittedSiteUrl;
        if (!isCurrent() || !stillOwnsSite() || tab == null || contents == null
                || url == null || mSandiumPopupDialog != null
                || !url.equals(contents.getVisibleUrl())) return;
        var profile = tab.getProfile();
        if (!profile.isNativeInitialized() || profile.isOffTheRecord()) return;
        String document = RawsProtectionCopy.elementDocumentToken(contents);
        if (document.isEmpty()) return;
        int state = WebsitePreferenceBridge.getSandiumPopupSiteState(profile, url);
        if (state < 0) {
            configureSandiumPopupBlocker();
            return;
        }
        var context = mContent.getContext();
        CharSequence[] choices = {
            context.getString(R.string.sandium_popup_follow),
            context.getString(R.string.sandium_popup_block),
            context.getString(R.string.sandium_popup_allow)
        };
        int selected = state < 2 ? 0 : state == 2 ? 1 : 2;
        AlertDialog dialog = new AlertDialog.Builder(context,
                R.style.ThemeOverlay_BrowserUI_AlertDialog)
                .setTitle(R.string.sandium_popup_site_title)
                .setSingleChoiceItems(choices, selected, (dlg, which) -> {
                    if (isCurrent() && stillOwnsSite() && mSiteTab == tab
                            && tab.getProfile() == profile && profile.isNativeInitialized()
                            && !profile.isOffTheRecord()
                            && contents == mSiteWebContents && !contents.isDestroyed()
                            && url.equals(contents.getVisibleUrl())
                            && document.equals(RawsProtectionCopy.elementDocumentToken(contents))) {
                        boolean changed = WebsitePreferenceBridge.setSandiumPopupSiteMode(
                                profile, url, state, which);
                        if (!changed) {
                            Toast.makeText(context, R.string.sandium_popup_not_changed,
                                    Toast.LENGTH_SHORT).show();
                        }
                        configureSandiumPopupBlocker();
                    }
                    dlg.dismiss();
                })
                .setNegativeButton(android.R.string.cancel, null)
                .create();
        mSandiumPopupDialog = dialog;
        dialog.setOnDismissListener(dlg -> {
            if (mSandiumPopupDialog == dialog) mSandiumPopupDialog = null;
        });
        dialog.show();
    }

'''

STR=r'''    <string name="sandium_popup_title">Popup blocker</string>
    <string name="sandium_popup_summary">Block unwanted new tabs. Site exceptions and uBlock rules still apply.</string>
    <string name="sandium_popup_site_title">Popup blocker (uBlock rules still apply)</string>
    <string name="sandium_popup_row">Popup blocker · %1$s</string>
    <string name="sandium_popup_follow">Follow global</string>
    <string name="sandium_popup_follow_on">Follow global (On)</string>
    <string name="sandium_popup_follow_off">Follow global (Off)</string>
    <string name="sandium_popup_block">Block</string>
    <string name="sandium_popup_allow">Allow</string>
    <string name="sandium_popup_existing_block">Existing rule: Block</string>
    <string name="sandium_popup_existing_allow">Existing rule: Allow</string>
    <string name="sandium_popup_unavailable">Unavailable</string>
    <string name="sandium_popup_not_changed">Existing rule still applies. Review Site settings.</string>
'''
PREF=r'''    <org.chromium.components.browser_ui.settings.ChromeSwitchPreference
        android:key="sandium_popup_blocker"
        android:icon="@drawable/sandium_setting_lens"
        android:title="@string/sandium_popup_title"
        android:summary="@string/sandium_popup_summary"
        android:enabled="false"
        android:persistent="false" />
'''
ROW=r'''            <TextView
                android:id="@+id/sandium_lens_popup_blocker"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:minHeight="48dp"
                android:layout_marginTop="4dp"
                android:gravity="start|center_vertical"
                android:paddingHorizontal="7dp"
                android:paddingVertical="4dp"
                android:text="@string/sandium_popup_title"
                android:textSize="12sp"
                android:textColor="@color/raws_shields_text"
                android:fontFamily="sans-serif"
                android:background="@drawable/raws_lens_tile"
                android:foreground="?android:attr/selectableItemBackground"
                android:clipToOutline="true"
                android:drawableStart="@drawable/raws_lens_shield"
                android:drawableEnd="@drawable/raws_lens_chevron"
                android:drawablePadding="4dp"
                android:maxLines="2"
                android:enabled="false" />
'''

def transform(name,b):
    if name in PINS and sha(b)!=PINS[name]: raise ValueError("Unexpected exact Chromium source input: "+name)
    s=b.decode('utf-8')
    if 'sandium_popup_title' in s or 'bindSandiumPopupBlocker' in s or 'configureSandiumPopupBlocker' in s or 'SandiumPopupSite' in s or 'sandium_lens_popup_blocker' in s:
        raise ValueError("Already staged: "+name)
    if name==NATIVE:
        anchor='static bool JNI_WebsitePreferenceBridge_IsContentSettingGlobal(\n'
        return once(s,anchor,CXX+anchor).encode()
    if name==BRIDGE:
        anchor='    public static boolean isContentSettingGlobal(\n'
        # Insert new methods before existing javadoc (not split doc from method).
        # Better anchor exact doc immediately preceding existing stock API.
        a=s.rfind('    /**',0,s.index(anchor))
        s=s[:a]+JB+s[a:]
        anchor='        boolean isContentSettingGlobal(\n'
        s=once(s,anchor,JN+anchor)
    elif name==SHEET:
        s=add_import(s,'org.chromium.components.browser_ui.site_settings.WebsitePreferenceBridge')
        for a in ('private final @Nullable WebContents mSiteWebContents;',
                  'private final @Nullable GURL mCommittedSiteUrl;',
                  'private final @Nullable Tab mSiteTab;',
                  'private boolean stillOwnsSite()', 'private boolean isCurrent()',
                  'RawsProtectionCopy.elementDocumentToken(', 'import androidx.appcompat.app.AlertDialog;'):
            if a not in s: raise ValueError('Missing verified Lens owner '+a)
        a='    private @Nullable AlertDialog mClearConfirmation;\n'
        s=once(s,a,a+'    private @Nullable AlertDialog mSandiumPopupDialog;\n')
        a='        configureCookies();\n'
        s=once(s,a,a+'        configureSandiumPopupBlocker();\n')
        a='    private void configureCookies() {\n'
        s=once(s,a,LENS+a)
        a='        var dns = mDnsProviderDialog;\n'
        s=once(s,a,'''        var popup = mSandiumPopupDialog;
        mSandiumPopupDialog = null;
        if (popup != null) popup.dismiss();
'''+a)
    elif name==GLOBAL:
        s=add_import(s,'org.chromium.components.browser_ui.site_settings.WebsitePreferenceBridge')
        s=add_import(s,'org.chromium.components.content_settings.ContentSettingsType')
        a='    private void updateStatus() {\n'
        s=once(s,a,GL+a+'        bindSandiumPopupBlocker();\n')
    elif name==LAYOUT:
        # The Clear site data control is a direct child of the privacy/site controls section.
        xml=ET.fromstring(s)
        ident='@+id/raws_shields_shred'
        parents=[p for p in xml.iter() if any(c.get(NS+'id')==ident for c in p)]
        if len(parents)!=1 or not parents[0].tag.endswith('LinearLayout'):
            raise ValueError('Unexpected Lens privacy section structure')
        matches=list(re.finditer(r'(?m)^[ \t]*<TextView\b[^<>]*?android:id="@\+id/raws_shields_shred"[^<>]*?/>',s))
        if len(matches)!=1: raise ValueError('Unexpected Clear site data row')
        parent=parents[0]
        if parent.get(NS+'orientation')!='horizontal' or list(parent)[-1].get(NS+'id')!=ident:
            raise ValueError('Unexpected compact site row')
        grandparents=[p for p in xml.iter() if parent in list(p)]
        if len(grandparents)!=1 or grandparents[0].get(NS+'orientation')!='vertical':
            raise ValueError('Popup row must be independent of existing horizontal controls')
        tail=s[matches[0].end():]
        closing=re.match(r'\s*</LinearLayout>[ \t]*\n',tail)
        if not closing:
            raise ValueError('Unexpected compact row closing')
        at=matches[0].end()+closing.end()
        s=s[:at]+ROW+s[at:]
    elif name==PREFS:
        xml=ET.fromstring(s)
        if xml.tag!='PreferenceScreen':
            raise ValueError("Unexpected global preference root")
        # Adjacent to De-AMP, not a separate settings store.
        m=list(re.finditer(r'(?m)^[ \t]*<org\.chromium\.components\.browser_ui\.settings\.ChromeSwitchPreference\b[^<>]*?android:key="raws_google_de_amp"[^<>]*?/>',s))
        if len(m)!=1: raise ValueError("Unexpected global De-AMP preference row")
        at=m[0].start()
        s=s[:at]+PREF+s[at:]
    elif name==STRINGS:
        s=once(s,'</resources>',STR+'</resources>')
    else:
        raise ValueError(name)
    if name.endswith('.xml'): ET.fromstring(s)
    return s.encode('utf-8')

def main():
    p=argparse.ArgumentParser()
    p.add_argument('src',type=Path)
    p.add_argument('--check',action='store_true')
    p.add_argument('--emit-diff',type=Path)
    args=p.parse_args()
    changes={}
    for n in TARGETS:
        f=args.src/n
        if not f.is_file() or f.is_symlink(): raise ValueError('Missing/unsafe input '+n)
        b=f.read_bytes()
        out=transform(n,b)
        print(n,sha(b),sha(out))
        changes[n]=(b,out)
    if args.emit_diff:
        args.emit_diff.write_bytes(''.join(''.join(unified_diff(b.decode().splitlines(True),o.decode().splitlines(True),'a/'+n,'b/'+n)) for n,(b,o) in changes.items()).encode())
    if not args.check:
        for n,(_,o) in changes.items(): (args.src/n).write_bytes(o)
    print("PASS 7 source transformations; not compiled or run")

if __name__=='__main__': main()
