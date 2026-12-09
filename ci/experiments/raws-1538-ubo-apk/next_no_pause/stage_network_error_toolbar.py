#!/usr/bin/env python3
"""Keep the Sandium toolbar shell on ordinary network errors, not interstitials."""
import argparse
import json
import re
from pathlib import Path

SOURCE = Path("chrome/browser/ui/android/toolbar/java/src/org/chromium/chrome/browser/toolbar/top/ToolbarPhone.java")
HELPER = "    // A network error still belongs to the attempted web page. Keep Chromium's\n    // native status/omnibox and never treat a dangerous interstitial as a normal\n    // Sandium page. This affects outer toolbar presentation only.\n    private boolean canUseRawSNetworkErrorToolbar(Tab tab) {\n        if (!tab.isShowingErrorPage() || tab.isNativePage()) return false;\n        var contents = tab.getWebContents();\n        if (contents == null || contents.isDestroyed()\n                || !\"chrome-error\".equals(contents.getLastCommittedUrl().getScheme())\n                || !(UrlUtilities.isHttpOrHttps(tab.getUrl())\n                        || UrlUtilities.isHttpOrHttps(contents.getVisibleUrl()))) {\n            return false;\n        }\n        return !org.chromium.components.security_state.SecurityStateModel\n                .isContentDangerous(contents);\n    }\n\n"
EDITS = json.loads(r'''[["canUseRawSPageActions","                || tab.isDestroyed() || tab.isShowingErrorPage()) {","                || tab.isDestroyed()) {"],["canUseRawSPageActions","        if (tab.isNativePage()) {","        if (tab.isShowingErrorPage()) return canUseRawSNetworkErrorToolbar(tab);\n        if (tab.isNativePage()) {"],["canPaintRawSFlatBar","return tab != null && !tab.isDestroyed() && !tab.isShowingErrorPage();","return tab != null && !tab.isDestroyed()\n                && (!tab.isShowingErrorPage() || canUseRawSPageActions());"],["updateRawSPageToolbarActions","            layout.setRawSUnifiedRowMode(usePageRow, home);","            // An error page retains Chromium's native site/status indicator and URL input.\n            layout.setRawSUnifiedRowMode(usePageRow && tab != null && !tab.isShowingErrorPage(), home);"]]''')

def span(source, name):
    match = list(re.finditer(r"^    private [^\n]*\b" + re.escape(name) + r"\([^\n]*\) \{\n", source, re.M))
    if len(match) != 1:
        raise ValueError("Missing or ambiguous method: " + name)
    start = match[0].start()
    end = source.index("\n    }\n", start) + len("\n    }\n")
    return start, end

def transform(source):
    if "private boolean canUseRawSNetworkErrorToolbar(" in source:
        raise ValueError("Already staged")
    start, end = span(source, "canShowRawSAddressShield")
    if "isShowingErrorPage()" not in source[start:end]:
        raise ValueError("Preserve the verified error-page shield exclusion")
    for name, before, after in EDITS:
        start, end = span(source, name)
        body = source[start:end]
        if body.count(before) != 1:
            raise ValueError("Unexpected error-toolbar anchor: " + name)
        source = source[:start] + body.replace(before, after, 1) + source[end:]
    start, _ = span(source, "canUseRawSPageActions")
    return source[:start] + HELPER + source[start:]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source_root", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    path = args.source_root / SOURCE
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected regular ToolbarPhone.java")
    output = transform(path.read_bytes().decode("utf-8"))
    if not args.check:
        path.write_bytes(output.encode("utf-8"))
    print("SANDIUM_NETWORK_ERROR_TOOLBAR_STAGED")

if __name__ == "__main__":
    main()
