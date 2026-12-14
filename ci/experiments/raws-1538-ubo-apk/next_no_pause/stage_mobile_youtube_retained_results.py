"""Route trusted Android mobile video taps to a linked player tab."""
from hashlib import sha256
from pathlib import Path
import sys

RENDERER = Path("chrome/renderer/chrome_content_renderer_client.cc")
PREIMAGE = "e64329b92bcf583efa63ed473fcaad0188fb5bbcb56ecec41a553b67b06c6f43"
JS = r'''
(() => {
  "use strict";
  const origin = "https://m.youtube.com";
  if (window !== window.top || location.origin !== origin) return;
  const openPlayer = window.open.bind(window);
  const controls = 'button,input,select,textarea,[role="button"],[role="menuitem"],[contenteditable]:not([contenteditable="false"])';
  window.addEventListener("click", event => {
    if (location.pathname !== "/results" || !event.isTrusted || event.defaultPrevented
        || !event.cancelable || event.button !== 0
        || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    let link;
    for (const node of event.composedPath()) {
      if (!(node instanceof Element)) continue;
      if (node instanceof HTMLAnchorElement) { link = node; break; }
      if (node.matches(controls)) return;
    }
    if (!link || !link.isConnected || link.ownerDocument !== document
        || link.hasAttribute("download") || link.getAttribute("aria-disabled") === "true") return;
    // Leave links with an explicit referrer contract to Chromium/site behavior.
    if (link.hasAttribute("referrerpolicy") || link.relList.contains("noreferrer")) return;
    const target = link.getAttribute("target") || document.querySelector("base[target]")?.getAttribute("target");
    if (target && target.toLowerCase() !== "_self") return;
    let url;
    try { url = new URL(link.href); } catch { return; }
    if (url.origin !== origin || url.username || url.password || url.pathname !== "/watch"
        || url.searchParams.getAll("v").length !== 1
        || !/^[A-Za-z0-9_-]{11}$/.test(url.searchParams.get("v") || "")) return;
    let player;
    try {
      // With a synchronous trusted tap, Chromium creates a normal linked tab.
      // Null means popup creation was denied; retain the proven same-tab path.
      player = openPlayer(url.href, "_blank");
    } catch {}
    if (player) {
      // This only severs the DOM reference; the browser owns tab parentage.
      // No opened document gets to script the retained results through opener.
      player.opener = null;
    } else {
      try { location.assign(url.href); } catch { return; }
    }
    event.preventDefault();
    event.stopImmediatePropagation();
  }, {capture:true,passive:false});
})();

'''
INCLUDE = '#include "third_party/blink/public/web/web_local_frame.h"'
ANCHOR = '    const GURL url(document.Url());\n    const auto host_piece = url.host();'
HOOK = '''    // Keep mobile results alive in the opener tab during direct playback.
    // The handler only acts on trusted ordinary search-result video taps.
    if (url.SchemeIs("https") && url.host() == "m.youtube.com" &&
        url.EffectiveIntPort() == 443 && !url.has_username() &&
        !url.has_password()) {
      static constexpr char kSandiumDirectWatch[] = R"SANDIUMWATCH(
''' + JS + ''')SANDIUMWATCH";
      frame->ExecuteScript(blink::WebScriptSource(
          blink::WebString::FromUtf8(kSandiumDirectWatch)));
    }
'''


def once(text, old, new):
    if text.count(old) != 1 or new in text:
        raise ValueError("Unknown YouTube renderer anchor: " + old)
    return text.replace(old, new, 1)


def transform(raw):
    if sha256(raw).hexdigest() != PREIMAGE:
        raise ValueError("Unexpected post-Google-template renderer source")
    if ')SANDIUMWATCH"' in JS:
        raise ValueError("Raw script delimiter")
    source = raw.decode("utf-8")
    source = once(source, INCLUDE,
                  INCLUDE + '\n#include "third_party/blink/public/web/web_script_source.h"')
    a, b = ANCHOR.split('\n')
    return once(source, ANCHOR, a + '\n' + HOOK + b).encode("utf-8")


def stage(root):
    path = Path(root) / RENDERER
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected regular reviewed renderer source")
    path.write_bytes(transform(path.read_bytes()))
    print("SANDIUM_YOUTUBE_RETAINED_RESULTS_STAGED", flush=True)


if __name__ == "__main__":
    stage(sys.argv[1])
