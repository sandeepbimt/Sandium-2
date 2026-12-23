"""Strict post-migration, source-only numeric startup owner witness; Android ATrace."""
import argparse, hashlib, json
from pathlib import Path

REL = Path("chrome/browser/chrome_content_browser_client_navigation_throttles.cc")
SOURCE = Path(r"D:\SandiumOvernight-20261219\overnight-speed-dec23\ubo-1782-review-r1\native-migration-postimages\post__chrome__browser__chrome_content_browser_client_navigation_throttles.cc")
PREIMAGE = "ed64ed39702a06019b436c1b2cc8e2999ff372634f41c4a802728e12fd0304a9"
POSTIMAGE = "596f2888bcda718b31dda23a2385225b73e6cea26c45e7602abd37f3f9956ecc"
def sha(data): return hashlib.sha256(data).hexdigest()
def edit(source, anchor, replacement):
    if source.count(anchor) != 1:
        raise ValueError("anchor not unique: " + anchor[:80])
    return source.replace(anchor, replacement, 1)

def transform(raw):
    text = raw.decode("utf-8")
    text = edit(text, '#include "content/public/browser/navigation_throttle_registry.h"\n', '#include "content/public/browser/navigation_throttle_registry.h"\n#include "content/public/browser/render_process_host.h"\n')
    text = edit(text, '    Trace("SandiumUboStartupGate.Deferred");\n', '''    Trace("SandiumUboStartupGate.Deferred");
    TraceNumber("SandiumUbo.OwnerNavStart.", navigation_handle()->GetNavigationId());
    TraceRendererOwner(context, current.process);
''')
    text = edit(text, '''  void OnPreference(extensions::StorageFrontend::GetResult result) {
    if (!waiting_) {
      return;
    }
''', '''  static void TraceNumber(const char* prefix, int64_t value) {
    if (!ATrace_isEnabled() || value <= 0) {
      return;
    }
    // Locally assigned numeric identifiers only: no URL, profile, extension
    // name, web content, or request data. Keep allocation in tracing mode.
    const std::string label = std::string(prefix) + std::to_string(value);
    ATrace_beginSection(label.c_str());
    ATrace_endSection();
  }

  static void TraceRendererOwner(
      content::BrowserContext* context,
      std::optional<content::ChildProcessId> process) {
    if (!ATrace_isEnabled() || !process) {
      return;
    }
    auto* host = content::RenderProcessHost::FromID(*process);
    if (!host || host->GetBrowserContext() != context ||
        !host->GetProcess().IsValid()) {
      return;
    }
    TraceNumber("SandiumUbo.OwnerRendererPid.", host->GetProcess().Pid());
  }

  void OnPreference(extensions::StorageFrontend::GetResult result) {
    if (!waiting_) {
      return;
    }
    Trace("SandiumUboStartupGate.PreferenceCallback");
''')
    text = edit(text, '''    if (state.process && !last_process_) {
      last_process_ = state.process;
    }
''', '''    if (state.process && !last_process_) {
      last_process_ = state.process;
      TraceRendererOwner(context, state.process);
    }
''')
    text = edit(text, '''      case SandiumUboGateDecision::kReady:
        Finish("SandiumUboStartupGate.Ready");
''', '''      case SandiumUboGateDecision::kReady:
        TraceRendererOwner(context, state.process);
        Finish("SandiumUboStartupGate.Ready");
''')
    text = edit(text, '''    Trace(phase);
    // Resume is last: the throttle may be destroyed by navigation callbacks.
''', '''    TraceNumber("SandiumUbo.OwnerNavFinish.", navigation_handle()->GetNavigationId());
    Trace(phase);
    // Resume is last: the throttle may be destroyed by navigation callbacks.
''')
    return text.encode("utf-8")
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--src", type=Path)
    ap.add_argument("--self-test", action="store_true")
    args=ap.parse_args()
    if args.self_test:
        before=SOURCE.read_bytes()
        assert sha(before)==PREIMAGE
        after=transform(before)
        assert sha(after)==POSTIMAGE
        assert after.count(b'OwnerNavStart.')==1 and after.count(b'OwnerNavFinish.')==1
        assert after.count(b'OwnerRendererPid.')==1 and after.count(b'TraceRendererOwner(context,')==3
        assert b'Resume is last' in after and after.count(b'return DEFER;')==before.count(b'return DEFER;')
        print(json.dumps({"self_test": "pass","pre": PREIMAGE,"post":POSTIMAGE}))
        return
    if not args.src:
        ap.error("--src required")
    target=args.src/REL
    before=target.read_bytes()
    if sha(before)!=PREIMAGE:
        raise SystemExit("strict post-migration preimage mismatch; refusing to write")
    after=transform(before)
    if sha(after)!=POSTIMAGE:
        raise SystemExit("postimage mismatch; refusing to write")
    target.write_bytes(after)
    print(json.dumps({"stage":"numeric gate owner trace","pre":PREIMAGE,"post":POSTIMAGE}))
if __name__ == "__main__": main()
