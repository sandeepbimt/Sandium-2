"""Optional source-only numeric PID witness for reviewed bundled uBO host."""
import argparse, hashlib, json, sys
from pathlib import Path
REL = Path("extensions/browser/extension_host.cc")
ROOT = Path(r"D:\SandiumOvernight-20261219\overnight-speed-dec23")
STAGES = Path(r"D:\SandiumOvernight-20261219\ci-orderfile-art-dec23\ci\experiments\raws-1538-ubo-apk\next_no_pause")
PREIMAGE = "cbec89f5c27ec0cfe3d192d2bc63a2c85a6d5242941d273daacc15f6f7d378d8"
POSTIMAGE = "970ffe4d15ed7e2934c3309eb3de3b7d60d18561e3f9f8406afc7b6fa8fdcea9"
def sha(b): return hashlib.sha256(b).hexdigest()
def edit(s,a,b):
    if s.count(a)!=1: raise ValueError("unexpected anchor: " + a[:80])
    return s.replace(a,b,1)
def transform(raw):
    t=raw.decode()
    t=edit(t,'#include <memory>\n','#include <memory>\n#include <string>\n')
    t=edit(t,'#include "extensions/browser/raws_pinned_ubo.h"\n','#include "extensions/browser/raws_pinned_ubo.h"\n#include "extensions/common/mojom/manifest.mojom-shared.h"\n')
    t=edit(t,'''void TraceSandiumUboHost(const Extension* extension, const char* phase) {
''','''void TraceSandiumUboHostOwner(const Extension* extension,
                              content::BrowserContext* context,
                              content::RenderProcessHost* host,
                              const char* prefix) {
  if (!ATrace_isEnabled() || !extension || !context ||
      context->IsOffTheRecord() || !host ||
      host->GetBrowserContext() != context ||
      !host->GetProcess().IsValid() ||
      !raws_pinned_ubo::IsCurrentOrReviewed1780InstalledManifest(
          extension->manifest_version(),
          extension->is_extension() &&
              (extension->location() == mojom::ManifestLocation::kInternal ||
               (extension->location() ==
                    mojom::ManifestLocation::kExternalPref &&
                extension->was_installed_by_default())),
          extension->id(), extension->version().GetString(),
          extension->public_key())) {
    return;
  }
  const auto* registry = ExtensionRegistry::Get(context);
  if (!registry || registry->enabled_extensions().GetByID(extension->id()) !=
                       extension) {
    return;
  }
  const auto pid = host->GetProcess().Pid();
  if (pid <= 0) {
    return;
  }
  // The raw trace contains only a locally assigned numeric process ID.
  const std::string label = std::string(prefix) + std::to_string(pid);
  ATrace_beginSection(label.c_str());
  ATrace_endSection();
}

void TraceSandiumUboHost(const Extension* extension, const char* phase) {
''')
    t=edit(t,'''  LoadInitialURL();
  if (IsBackgroundPage()) {
''','''  LoadInitialURL();
#if BUILDFLAG(IS_ANDROID)
  if (extension_host_type_ == mojom::ViewType::kExtensionBackgroundPage) {
    TraceSandiumUboHostOwner(extension_.get(), browser_context(),
                             render_process_host(),
                             "SandiumUbo.OwnerBackgroundPid.");
  }
#endif
  if (IsBackgroundPage()) {
''')
    t=edit(t,'''    TraceSandiumUboHost(extension_.get(),
                        "SandiumUbo.RendererProcessReady");
''','''    TraceSandiumUboHost(extension_.get(),
                        "SandiumUbo.RendererProcessReady");
    TraceSandiumUboHostOwner(extension_.get(), browser_context(),
                             render_process_host(),
                             "SandiumUbo.OwnerHostReadyPid.");
''')
    return t.encode()
def original_post():
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(STAGES))
    import stage_ubo_readiness_trace as prev
    raw=(ROOT/'native-extension_host.cc').read_bytes()
    assert sha(raw)==prev.PREIMAGES[prev.HOST]
    return prev.transform(prev.HOST,raw)
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--src",type=Path)
    ap.add_argument("--self-test",action="store_true")
    args=ap.parse_args()
    if args.self_test:
        before=original_post()
        assert sha(before)==PREIMAGE
        after=transform(before)
        assert sha(after)==POSTIMAGE
        assert after.count(b'OwnerHostReadyPid.')==1 and after.count(b'OwnerBackgroundPid.')==1
        print(json.dumps({"self_test":"pass","pre":PREIMAGE,"post":POSTIMAGE}))
    else:
        if not args.src: ap.error("--src required")
        p=args.src/REL
        before=p.read_bytes()
        if sha(before)!=PREIMAGE: raise SystemExit("strict preimage mismatch")
        after=transform(before)
        if sha(after)!=POSTIMAGE: raise SystemExit("strict postimage mismatch")
        p.write_bytes(after)
        print(json.dumps({"stage":"numeric host pid trace","pre":PREIMAGE,"post":POSTIMAGE}))
if __name__=="__main__": main()
