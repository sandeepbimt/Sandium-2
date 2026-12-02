"""Apply the exact-route Web Store Desktop policy; Home uses the grid."""
from pathlib import Path

DESKTOP = ("chrome/browser/ui/android/desktop_site/java/src/org/chromium/chrome/browser/"
           "desktop_site/DesktopSiteUtils.java")
OBSERVER = ("chrome/browser/content_settings/"
            "request_desktop_site_web_contents_observer_android.cc")

def insert(s, anchor, value, after=False):
    if s.count(anchor) != 1:
        raise ValueError("Expected exactly one Home Web Store anchor: " + anchor)
    return s.replace(anchor, anchor + value if after else value + anchor, 1)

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
    pending = []
    for name, transform in ((DESKTOP, desktop), (OBSERVER, native_desktop)):
        p = Path(root) / name
        if p.is_symlink() or not p.is_file():
            raise ValueError("Unexpected Web Store source: " + name)
        pending.append((p, transform(p.read_text())))
    for p, result in pending:
        p.write_text(result)
