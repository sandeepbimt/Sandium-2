"""Defer unused Android context-sharing UI on restored or inserted tabs."""
from hashlib import sha256
from pathlib import Path
import sys

REL = Path("chrome/browser/context_sharing/tab_bottom_sheet/android")
PIN = {
    "cc": "42ede10244bf709d57e91f0898f6172ddb73f9d90e219feda35fc938e56031dd",
    "h": "16258a5743988e04245c4a8b7de25aba909f8b777e2d6350dd4d67c065023abb",
}

def only(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Unexpected source anchor {old!r}")
    return text.replace(old, new, 1)

def transform(cc, h):
    cc = only(cc, """bool CoBrowseViewsBridge::CreateCoBrowseViews(
    content::WebContents* web_contents,
    bool request_focus) {
  TabAndroid* tab_android""", """bool CoBrowseViewsBridge::CreateCoBrowseViews(
    content::WebContents* web_contents,
    bool request_focus) {
  views_requested_ = true;
  TabAndroid* tab_android""")
    cc = only(cc, """CoBrowseViewsBridge::GetCoBrowseViews() {
  if (!java_co_browse_views_) {
    return nullptr;
  }
""", """CoBrowseViewsBridge::GetCoBrowseViews() {
  views_requested_ = true;
  if (!java_co_browse_views_) {
    TabAndroid* tab_android = GetTabAndroid();
    content::WebContents* tab_contents =
        tab_android ? tab_android->GetContents() : nullptr;
    if (!tab_contents || tab_android->IsOffscreenRendering() ||
        !tab_contents->GetTopLevelNativeWindow() ||
        !CreateCoBrowseViews(guest_web_contents_, /*request_focus=*/false)) {
      return nullptr;
    }
  }
""")
    cc = only(cc, """void CoBrowseViewsBridge::OnTabInserted(tabs::TabInterface* tab) {
  TabAndroid* tab_android""", """void CoBrowseViewsBridge::OnTabInserted(tabs::TabInterface* tab) {
  if (!views_requested_) {
    return;
  }
  TabAndroid* tab_android""")
    h = only(h, """  raw_ptr<ui::WindowAndroid> window_android_ = nullptr;
""", """  // Ordinary tab restore does not need the optional context-sharing view.
  // Once a caller requests it, keep the existing reparenting behavior.
  bool views_requested_ = false;
  raw_ptr<ui::WindowAndroid> window_android_ = nullptr;
""")
    return cc, h

def main(src):
    targets = [Path(src) / REL / f"co_browse_views_bridge.{ext}" for ext in ("cc", "h")]
    values = []
    for f in targets:
        if f.is_symlink():
            raise ValueError(f"Unexpected symlink: {f}")
        raw = f.read_bytes()
        if sha256(raw).hexdigest() != PIN[f.suffix[1:]]:
            raise ValueError(f"Unexpected pinned Chromium source: {f}")
        values.append(raw.decode())
    for f, new in zip(targets, transform(*values), strict=True):
        f.write_bytes(new.encode())

if __name__ == "__main__":
    main(sys.argv[1])
