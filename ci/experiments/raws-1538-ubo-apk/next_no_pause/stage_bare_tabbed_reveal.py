#!/usr/bin/env python3
"""Limit the Bare-style reveal to visible ordinary Android browser tabs."""
import hashlib
from pathlib import Path
import sys

ROOT = Path("chrome/browser/ui/android/tab_contents")
CPP = ROOT / "chrome_web_contents_view_delegate_android.cc"
GN = ROOT / "BUILD.gn"
PRE_CPP = "c2f8a231393ebb9db1a16ed179e73c491b3d024cfc9921f2ed5d3328c6e732b1"
PRE_GN = "6cfea7274cd0fad34363c0656a2dbe02a3f9b28b343c6ffee7066567c7b8dec4"


def load(root, path, pin):
    file = root / path
    if file.is_symlink() or not file.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Invalid source target: {path}")
    raw = file.read_bytes()
    if hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError(f"Unexpected navigation reveal input: {path}")
    return raw.decode()


def one(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Invalid navigation reveal anchor: {old}")
    return text.replace(old, new, 1)


def main(root):
    cpp = load(root, CPP, PRE_CPP)
    gn = load(root, GN, PRE_GN)
    for old, new in (
        ('#include "base/notreached.h"\n', '#include "base/notreached.h"\n#include "base/trace_event/trace_event.h"\n'),
        ('#include "chrome/browser/ui/android/context_menu_helper.h"\n', '#include "chrome/browser/ui/android/context_menu_helper.h"\n#include "chrome/browser/ui/browser_window/public/browser_window_interface.h"\n'),
        ('#include "components/search_engines/template_url_service.h"\n', '#include "components/search_engines/template_url_service.h"\n#include "components/tabs/public/tab_interface.h"\n#include "content/public/browser/browser_context.h"\n'),
        ('namespace {\n', '''namespace {

bool IsNormalTabbedBrowser(const content::WebContents* contents) {
  const tabs::TabInterface* tab = tabs::TabInterface::MaybeGetFromContents(contents);
  const BrowserWindowInterface* window =
      tab ? tab->GetBrowserWindowInterface() : nullptr;
  return window && window->GetType() == BrowserWindowInterface::TYPE_NORMAL;
}
'''),
        ('''      url.host() != last_committed_url.host()) {
    return false;
  }''', '''      url.host() != last_committed_url.host() &&
      web_contents_->GetVisibility() == content::Visibility::VISIBLE &&
      !web_contents_->GetBrowserContext()->IsOffTheRecord() &&
      IsNormalTabbedBrowser(web_contents_.get())) {
    TRACE_EVENT_INSTANT("navigation", "SandiumBare.DirectReveal");
    return false;
  }'''),
    ):
        cpp = one(cpp, old, new)
    gn = one(gn, '    "//chrome/browser/ui/android:context_menu_helper",\n', '    "//chrome/browser/ui/android:context_menu_helper",\n    "//chrome/browser/ui/browser_window",\n')
    gn = one(gn, '    "//components/search_engines",\n', '    "//components/search_engines",\n    "//components/tabs:impl",\n')
    (root / CPP).write_bytes(cpp.encode())
    (root / GN).write_bytes(gn.encode())
    print("SANDIUM_BARE_TABBED_DIRECT_REVEAL_STAGED", flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
