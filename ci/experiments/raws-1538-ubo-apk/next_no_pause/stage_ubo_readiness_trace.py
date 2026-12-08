#!/usr/bin/env python3
"""Android-only tracing, not a first-request behavior change.

Chromium 52bdd21723d5db0c9ab11716d38feac74828cf84. Source pins cover whole
preimages so unrelated overlays cannot change the meaning of the anchors.
"""
import argparse
import hashlib
from pathlib import Path

HOST = Path("extensions/browser/extension_host.cc")
ROUTER = Path("extensions/browser/api/web_request/extension_web_request_event_router.cc")
PIN = Path("extensions/browser/raws_pinned_ubo.h")
PREIMAGES = {
    HOST: "a8e16cce607b3ae9bcc44a058ac520c0dc0b66b70c128898f2537eba0270ee02",
    ROUTER: "5b100789694f5abd7866ceeee37f4a6cb04196414f251c2e4b6c7cb163c25495",
}
TRACE_INCLUDES = """#if BUILDFLAG(IS_ANDROID)
#include <android/trace.h>

#include "extensions/browser/raws_pinned_ubo.h"
#endif

"""
HOST_HELP = """#if BUILDFLAG(IS_ANDROID)
// Fixed milestones only; never records request URLs, profiles, or extension data.
void TraceSandiumUboHost(const Extension* extension, const char* phase) {
  if (!ATrace_isEnabled() || !extension ||
      extension->id() != raws_pinned_ubo::kExtensionId ||
      extension->version().GetString() != raws_pinned_ubo::kVersion ||
      extension->public_key() != raws_pinned_ubo::kSigningPublicKey) {
    return;
  }
  ATrace_beginSection(phase);
  ATrace_endSection();
}
#endif

"""
ROUTER_HELP = """#if BUILDFLAG(IS_ANDROID)
// A live registration is different from a lazy listener persisted in prefs.
// For pinned uBO 1.77.4, onBeforeRequest is registered by the early wrapper;
// onHeadersReceived is registered after filters and the real delegate are ready.
// These trace-only labels are observational, never request-gating signals.
void TraceSandiumUboListener(content::BrowserContext* context,
                             const ExtensionId& id,
                             const std::string& event_name,
                             int extra_info_spec,
                             int web_view_instance_id) {
  if (!ATrace_isEnabled() || web_view_instance_id ||
      id != raws_pinned_ubo::kExtensionId) {
    return;
  }
  const char* phase = nullptr;
  if ((extra_info_spec & ExtraInfoSpec::BLOCKING) &&
      event_name == web_request::OnBeforeRequest::kEventName) {
    phase = "SandiumUbo.WebRequestEarly";
  } else if ((extra_info_spec & ExtraInfoSpec::BLOCKING) &&
             (extra_info_spec & ExtraInfoSpec::RESPONSE_HEADERS) &&
             event_name == keys::kOnHeadersReceivedEvent) {
    phase = "SandiumUbo.WebRequestReady";
  } else if ((extra_info_spec & ExtraInfoSpec::REQUEST_HEADERS) &&
             event_name == keys::kOnSendHeadersEvent) {
    phase = "SandiumUbo.PostReadySendHeaders";
  }
  if (!phase) {
    return;
  }
  const auto* registry = ExtensionRegistry::Get(context);
  const auto* extension = registry ? registry->enabled_extensions().GetByID(id)
                                   : nullptr;
  if (!extension ||
      extension->version().GetString() != raws_pinned_ubo::kVersion ||
      extension->public_key() != raws_pinned_ubo::kSigningPublicKey) {
    return;
  }
  ATrace_beginSection(phase);
  ATrace_endSection();
}
#endif

"""
ROUTER_LAST = """  AddListenerToList(browser_context,
                    data_[browser_context_id].active_listeners[event_name],
                    std::move(listener),
                    is_reactivated ? ListenerCountUpdate::kAlreadyCounted
                                   : ListenerCountUpdate::kIncrement);
"""
ROUTER_CALL = """#if BUILDFLAG(IS_ANDROID)
  TraceSandiumUboListener(browser_context, extension_id, event_name,
                         extra_info_spec, web_view_instance_id);
#endif
"""

def unique(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Unexpected trace insertion anchor: {old!r}")
    return source.replace(old, new, 1)

def add(source, edits, anchor, addition, before=False):
    new = (addition + anchor) if before else (anchor + addition)
    edits.append((new, anchor))
    return unique(source, anchor, new)

def host_call(phase, indent="  "):
    return (
        "#if BUILDFLAG(IS_ANDROID)\n"
        f"{indent}if (extension_host_type_ == mojom::ViewType::kExtensionBackgroundPage) {{\n"
        f'{indent}  TraceSandiumUboHost(extension_.get(),\n'
        f'{indent}                      "{phase}");\n'
        f"{indent}}}\n"
        "#endif\n"
    )

def transform(file, data):
    source = data.decode("utf-8")
    edits = []
    if file == HOST:
        source = add(source, edits,
                     '#include "base/timer/elapsed_timer.h"\n',
                     '#include "build/build_config.h"\n')
        source = add(source, edits, 'using content::RenderProcessHost;\n',
                     TRACE_INCLUDES, before=True)
        source = add(source, edits, 'namespace {\n\n', HOST_HELP)
        source = add(source, edits,
                     'void ExtensionHost::CreateRendererSoon() {\n',
                     host_call("SandiumUbo.HostScheduled"))
        source = add(source, edits,
                     '  is_renderer_creation_pending_ = false;\n  LoadInitialURL();\n',
                     host_call("SandiumUbo.BackgroundNavigation"), before=True)
        source = add(source, edits,
                     'void ExtensionHost::NotifyRenderProcessReady() {\n',
                     host_call("SandiumUbo.RendererProcessReady"))
    elif file == ROUTER:
        source = add(source, edits, '#include "base/trace_event/trace_event.h"\n',
                     '#include "build/build_config.h"\n')
        source = add(source, edits, '#include "extensions/common/extension_features.h"\n',
                     '#include "extensions/common/extension.h"\n', before=True)
        source = add(source, edits, '#if BUILDFLAG(ENABLE_GUEST_VIEW)\n#include ',
                     TRACE_INCLUDES, before=True)
        source = add(source, edits, 'namespace web_request = api::web_request;\n\n',
                     ROUTER_HELP)
        source = add(source, edits, ROUTER_LAST, ROUTER_CALL)
    else:
        raise ValueError(f"Unknown source: {file}")
    restored = source
    for new, old in reversed(edits):
        restored = unique(restored, new, old)
    if restored.encode() != data:
        raise ValueError("Unexpected source change outside trace anchors")
    return source.encode()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    pin = args.root / PIN
    if pin.is_symlink():
        raise SystemExit("uBO pin is a symlink")
    pin_text = pin.read_text()
    if ('kVersion[] = "1.77.4";' not in pin_text
            or 'kExtensionId[] = "fkgkibajhfbepljeaefdnfnegdcjomkh";' not in pin_text):
        raise SystemExit("Unexpected uBO pin; marker semantics must be reviewed")
    updates = {}
    for file, digest in PREIMAGES.items():
        path = args.root / file
        if path.is_symlink():
            raise SystemExit(f"Refusing symlink: {file}")
        data = path.read_bytes()
        if sha(data) != digest:
            raise SystemExit(f"Exact uBO trace preimage mismatch: {file}")
        updates[file] = transform(file, data)
    for file, post in updates.items():
        if not args.check:
            (args.root / file).write_bytes(post)
        print("SANDIUM_UBO_READINESS_TRACE_READY=1", file, sha(post), flush=True)

if __name__ == "__main__":
    main()
