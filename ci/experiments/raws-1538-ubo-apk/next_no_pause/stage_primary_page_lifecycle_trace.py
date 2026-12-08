"""Opt-in primary cross-document WebContents timing markers, test build only."""
import argparse
from hashlib import sha256
from pathlib import Path

P = Path("content/browser/web_contents/web_contents_impl.cc")
# The two exact #1729 source chains differ only by the admitted popup hook;
# both must already include its reviewed fullscreen-video successor patch.
PINS = frozenset({
    "67d0d72913697779d5bb8408ba56a8fa5a9a7cead717be57b388f7ce4f04667f",
    "5b975f4b29b87f8d731c097f751ebe78d2088c68af78caa54133432a6ecb1a57",
})
ANDROID = "#if BUILDFLAG(IS_ANDROID)"
INCLUDE = ANDROID + '\n#include <android/trace.h>\n#endif\n'
HELP = ANDROID + """
// Fixed, opt-in app ATrace stages. This helper has no navigation data, creates
// no tasks, and does not change observer ordering. WebContents is UI-owned.
void SandiumTracePageLifecycle(const char* fixed_stage) {
  if (!ATrace_isEnabled()) {
    return;
  }
  static unsigned samples = 0;
  if (samples >= 256) {
    return;
  }
  ++samples;
  ATrace_beginSection(fixed_stage);
  ATrace_endSection();
}
#endif

"""
def mark(cond, body, indent="  "):
    return (ANDROID + "\n" + indent + "if (" + cond + ") {\n" +
            body + indent + "}\n#endif\n")
START = mark("is_in_primary_main_frame && !navigation_handle->IsSameDocument()",
             '    SandiumTracePageLifecycle("SandiumPage.NavigationStart");\n')
FINISH = mark(
    "navigation_handle->IsInPrimaryMainFrame() &&\n"
    "      !navigation_handle->IsSameDocument() &&\n"
    "      navigation_handle->HasCommitted()",
    '    SandiumTracePageLifecycle(navigation_handle->IsErrorPage()\n'
    '                                  ? "SandiumPage.NavigationErrorCommit"\n'
    '                                  : "SandiumPage.NavigationCommit");\n'
)
DOM = mark("render_frame_host == GetPrimaryMainFrame()",
           '    SandiumTracePageLifecycle("SandiumPage.DOMContentLoaded");\n')
LOAD = ANDROID + '\n    SandiumTracePageLifecycle("SandiumPage.DocumentOnLoad");\n#endif\n'
EDITS = (
    ('#include "build/build_config.h"\n', INCLUDE, True),
    ('namespace content {\n\nnamespace {\n\n', HELP, True),
    ('  const bool is_in_primary_main_frame =\n'
     '      navigation_handle->IsInPrimaryMainFrame();\n'
     '  const bool is_renderer_initiated = navigation_handle->IsRendererInitiated();\n',
       START, True),
    ('void WebContentsImpl::DidFinishNavigation(NavigationHandle* navigation_handle) {\n',
       FINISH, True),
    ('void WebContentsImpl::DOMContentLoaded(RenderFrameHostImpl* render_frame_host) {\n',
       DOM, True),
    ('    // Don\'t dispatch DocumentOnLoadCompletedInPrimaryMainFrame for non-primary\n',
       LOAD, False),
)

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError(f"Expected unique exact WebContents source anchor: {old!r}")
    return s.replace(old, new, 1)

def transform(raw):
    s = raw.decode()
    for anchor, added, after in EDITS:
        s = once(s, anchor, anchor+added if after else added+anchor)
    rev = s
    for anchor, added, after in reversed(EDITS):
        rev = once(rev, anchor+added if after else added+anchor, anchor)
    if rev.encode() != raw:
        raise ValueError("Lifecycle edit was not byte reversible")
    return s.encode()

def stage(root, check=False):
    f = root / P
    if f.is_symlink() or not f.is_file():
        raise ValueError("Invalid WebContents source path")
    before = f.read_bytes()
    if sha256(before).hexdigest() not in PINS:
        raise ValueError("Unexpected exact staged WebContents preimage: " +
                         sha256(before).hexdigest())
    out = transform(before)
    if not check:
        f.write_bytes(out)
    print("SANDIUM_PRIMARY_PAGE_LIFECYCLE_TRACE_READY=1", str(P),
          sha256(out).hexdigest(), flush=True)

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    stage(a.root, a.check)
