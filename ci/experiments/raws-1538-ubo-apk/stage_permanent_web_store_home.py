"""Install the permanent Web Store entry and exact-route Desktop policy."""
from pathlib import Path
from xml.etree import ElementTree

NTP = "chrome/android/java/src/org/chromium/chrome/browser/ntp/NewTabPage.java"
DESKTOP = ("chrome/browser/ui/android/desktop_site/java/src/org/chromium/chrome/browser/"
           "desktop_site/DesktopSiteUtils.java")
OBSERVER = ("chrome/browser/content_settings/"
            "request_desktop_site_web_contents_observer_android.cc")
STRINGS = "chrome/android/java/res/values/raws_main_settings_strings.xml"

def insert(s, anchor, value, after=False):
    if s.count(anchor) != 1:
        raise ValueError("Expected exactly one Home Web Store anchor: " + anchor)
    return s.replace(anchor, anchor + value if after else value + anchor, 1)

def home(s):
    s = insert(s, "        sTotalCount++;\n", """        if ("io.github.sandeepbimt.raws".equals(activity.getPackageName())
                && !profile.isOffTheRecord()) {
            addSandiumWebStoreShortcut(activity);
        }

""")
    return insert(s, "        TraceEvent.end(TAG);\n    }\n", """
    private void addSandiumWebStoreShortcut(Context context) {
        var shortcut =
                new android.widget.Button(context, null, android.R.attr.borderlessButtonStyle);
        shortcut.setText(R.string.sandium_home_web_store);
        shortcut.setAllCaps(false);
        shortcut.setCompoundDrawablesRelativeWithIntrinsicBounds(
                R.drawable.ic_extension_24dp, 0, 0, 0);
        shortcut.setCompoundDrawablePadding(
                Math.round(8 * context.getResources().getDisplayMetrics().density));
        shortcut.setOnClickListener(view -> {
            if (!mIsDestroyed) {
                mTab.loadUrl(new LoadUrlParams(
                        "https://chromewebstore.google.com/category/extensions"));
            }
        });
        View tileTray = mNewTabPageLayout.findViewById(R.id.mv_tiles_container);
        int trayIndex = mNewTabPageLayout.indexOfChild(tileTray);
        var params = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        params.gravity = android.view.Gravity.CENTER_HORIZONTAL;
        mNewTabPageLayout.addView(shortcut, Math.max(0, trayIndex), params);
    }
""", after=True)

def desktop(s):
    anchor = """    public static boolean shouldOverrideDesktopSite(
            Profile profile, @Nullable GURL url, Context context) {
"""
    return insert(s, anchor, """        // Apply at the shared navigation decision, regardless of entry point.
        if ("io.github.sandeepbimt.raws".equals(
                        ContextUtils.getApplicationContext().getPackageName())
                && url != null && url.isValid()
                && ("https".equals(url.getScheme()) || "http".equals(url.getScheme()))
                && ("chromewebstore.google.com".equals(url.getHost())
                        || ("chrome.google.com".equals(url.getHost())
                                && ("/webstore".equals(url.getPath())
                                        || url.getPath().startsWith("/webstore/"))))) {
            return true;
        }

""", after=True)

def native_desktop(s):
    s = insert(s, '#include "base/android/android_info.h"\n',
               '#include "base/android/apk_info.h"\n', after=True)
    s = insert(s, '#include "ui/display/screen.h"\n',
               '#include "url/gurl.h"\n', after=True)
    s = insert(s, "namespace rds_web_contents_observer {\n", """namespace {

bool ShouldForceSandiumWebStoreDesktop(const GURL& url) {
  if (!url.is_valid() || !url.SchemeIsHTTPOrHTTPS() ||
      base::android::apk_info::package_name() != "io.github.sandeepbimt.raws") {
    return false;
  }
  return url.host() == "chromewebstore.google.com" ||
         (url.host() == "chrome.google.com" &&
          (url.path() == "/webstore" || url.path().starts_with("/webstore/")));
}

}  // namespace

""")
    return insert(s, "  content_settings::SettingInfo setting_info;\n", """  // Java handles browser-initiated loads. Match its policy for page links.
  if (navigation_handle->IsRendererInitiated() &&
      ShouldForceSandiumWebStoreDesktop(url)) {
    navigation_handle->SetIsOverridingUserAgent(true);
    return;
  }
""")

def stage(root):
    ready = []
    for name, transform in ((NTP, home), (DESKTOP, desktop),
                            (OBSERVER, native_desktop), (STRINGS, lambda s: insert(
            s, "</resources>", '    <string name="sandium_home_web_store">Chrome Web Store</string>\n'))):
        p = Path(root) / name
        if p.is_symlink() or not p.is_file() or "sandium_home_web_store" in p.read_text():
            raise ValueError("Unexpected Web Store source: " + name)
        new = transform(p.read_text())
        if p.suffix == ".xml":
            ElementTree.fromstring(new)
        ready.append((p, new))
    for p, new in ready:
        p.write_text(new)
