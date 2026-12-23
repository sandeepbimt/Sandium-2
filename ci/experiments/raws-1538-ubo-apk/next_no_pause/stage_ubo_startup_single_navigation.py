#!/usr/bin/env python3
"""Exact M158 Android browser-side bounded startup gate for pinned signed uBO 1.78.
Do not alter uBO, its rules, URL, existing throttle order or opt-out preference.
Stage after stage_ubo_readiness_trace and stage_reviewed_ubo_1780.
"""
import argparse
import hashlib
from pathlib import Path

NAV = Path("chrome/browser/chrome_content_browser_client_navigation_throttles.cc")
ROUTER_H = Path("extensions/browser/api/web_request/extension_web_request_event_router.h")
ROUTER_CC = Path("extensions/browser/api/web_request/extension_web_request_event_router.cc")
PIN = Path("extensions/browser/raws_pinned_ubo.h")
BROWSER_GN = Path("chrome/browser/BUILD.gn")
PRE = {
    NAV: "5e031dfe651134b6b602b5b4d9cfa0c37ee7c0c9f5480b03652c9fadb6231bba",
    ROUTER_H: "6ebe9b24c531cf0d7a8458f23d515e201461de6ddf71be8dd94a6739657e98bf",
    ROUTER_CC: "a3f5e50433e64ac1661579a1426921dbe7429e9d09aabe85ad5970e3a5b92220",
}
PIN_SHA = "504738ffc9c04a764d4224dc09d0232018c6ac72f07739656a819ed063782b7e"
NAV_INCLUDES = """
#if BUILDFLAG(IS_ANDROID) && BUILDFLAG(ENABLE_EXTENSIONS_CORE)
#include <android/trace.h>

#include <optional>
#include <string>
#include <vector>

#include "base/location.h"
#include "base/memory/scoped_refptr.h"
#include "base/memory/weak_ptr.h"
#include "base/task/bind_post_task.h"
#include "base/time/time.h"
#include "base/timer/timer.h"
#include "extensions/browser/api/storage/storage_area_namespace.h"
#include "extensions/browser/api/storage/storage_frontend.h"
#include "extensions/browser/api/web_request/extension_web_request_event_router.h"
#include "extensions/browser/extension_registry.h"
#include "extensions/browser/raws_pinned_ubo.h"
#include "extensions/common/extension.h"
#endif

"""
ROUTER_DECL = """  // Active persistent-background listeners only, never lazy registrations.
  // A matching live process must own both events to be considered ready.
  struct StartupListenerState {
    std::optional<content::ChildProcessId> process;
    bool ready = false;
    bool ambiguous = false;
  };
  StartupListenerState GetActiveStartupListenerState(
      content::BrowserContext* browser_context,
      const ExtensionId& extension_id) const;

"""
ROUTER_BODY = """WebRequestEventRouter::StartupListenerState
WebRequestEventRouter::GetActiveStartupListenerState(
    content::BrowserContext* browser_context,
    const ExtensionId& extension_id) const {
  DCHECK_CURRENTLY_ON(BrowserThread::UI);
  StartupListenerState state;
  const auto context = data_.find(GetBrowserContextID(browser_context));
  if (context == data_.end()) {
    return state;
  }
  const auto& active = context->second.active_listeners;
  const auto before = active.find(web_request::OnBeforeRequest::kEventName);
  if (before == active.end()) {
    return state;
  }
  const auto live_blocking = [&](const EventListener& listener) {
    const auto& id = listener.id;
    if (id.extension_id != extension_id ||
        id.browser_context.get() != browser_context ||
        id.web_view_instance_id != 0 || id.render_process_id.is_null() ||
        id.service_worker_version_id !=
            blink::mojom::kInvalidServiceWorkerVersionId ||
        !(listener.extra_info_spec & ExtraInfoSpec::BLOCKING)) {
      return false;
    }
    auto* host = content::RenderProcessHost::FromID(id.render_process_id);
    return host && host->IsInitializedAndNotDead() &&
           host->GetBrowserContext() == browser_context;
  };
  for (const auto& listener : before->second) {
    if (!live_blocking(*listener)) {
      continue;
    }
    const auto process = listener->id.render_process_id;
    if (state.process && *state.process != process) {
      // Unexpected multiple live owners: stock behavior.
      state.ambiguous = true;
      state.ready = false;
      return state;
    }
    state.process = process;
  }
  if (!state.process) {
    return state;
  }
  const auto headers = active.find(keys::kOnHeadersReceivedEvent);
  if (headers == active.end()) {
    return state;
  }
  // The pinned 1.78 startup registers an early DNS-prefetch-control
  // headers listener scoped to main_frame/sub_frame. Only the unrestricted
  // later listener follows frameManager.start(), the real before-request
  // delegate swap and unsuspend().
  for (const auto& listener : headers->second) {
    if (live_blocking(*listener) &&
        listener->id.render_process_id == *state.process &&
        (listener->extra_info_spec & ExtraInfoSpec::RESPONSE_HEADERS) &&
        listener->filter.types.empty() &&
        listener->filter.tab_id == -1 && listener->filter.window_id == -1) {
      state.ready = true;
      break;
    }
  }
  return state;
}

"""
NAV_BODY = """#if BUILDFLAG(IS_ANDROID) && BUILDFLAG(ENABLE_EXTENSIONS_CORE)
// The exact signed uBO 1.78 Chromium wrapper passes main_frame but cancels
// early subresources and reloads the tab after startup. Holding the primary
// main request until its live filtering delegates are installed avoids that
// incomplete first navigation. Any uncertainty falls back to stock behavior.
enum class SandiumUboGateDecision { kWait, kReady, kStock };

constexpr SandiumUboGateDecision SandiumUboDecide(
    bool pinned_enabled,
    bool ready,
    bool process_changed,
    std::optional<bool> suspend_preference) {
  if (!pinned_enabled || process_changed) {
    return SandiumUboGateDecision::kStock;
  }
  if (ready) {
    return SandiumUboGateDecision::kReady;
  }
  if (suspend_preference && !*suspend_preference) {
    return SandiumUboGateDecision::kStock;
  }
  return SandiumUboGateDecision::kWait;
}

static_assert(SandiumUboDecide(true, true, false, std::nullopt) ==
              SandiumUboGateDecision::kReady);
static_assert(SandiumUboDecide(true, false, false, true) ==
              SandiumUboGateDecision::kWait);
static_assert(SandiumUboDecide(true, false, false, false) ==
              SandiumUboGateDecision::kStock);
static_assert(SandiumUboDecide(false, true, false, true) ==
              SandiumUboGateDecision::kStock);
static_assert(SandiumUboDecide(true, true, true, true) ==
              SandiumUboGateDecision::kStock);
static_assert(SandiumUboDecide(true, false, false, std::nullopt) ==
              SandiumUboGateDecision::kWait);

class SandiumUboStartupThrottle final : public content::NavigationThrottle {
 public:
  explicit SandiumUboStartupThrottle(content::NavigationThrottleRegistry& registry)
      : content::NavigationThrottle(registry) {}

  static void MaybeCreateAndAdd(content::NavigationThrottleRegistry& registry) {
    auto& handle = registry.GetNavigationHandle();
    if (!Eligible(handle)) {
      return;
    }
    auto* context = handle.GetWebContents()->GetBrowserContext();
    if (!PinnedEnabled(context) || ListenerState(context).ready) {
      return;
    }
    registry.AddThrottle(std::make_unique<SandiumUboStartupThrottle>(registry));
  }

  ThrottleCheckResult WillStartRequest() override {
    if (!Eligible(*navigation_handle())) {
      return PROCEED;
    }
    auto* context = Context();
    const auto* extension = PinnedEnabled(context);
    if (!extension) {
      return PROCEED;
    }
    const auto current = ListenerState(context);
    if (current.ready || current.ambiguous) {
      return PROCEED;
    }
    auto* storage = extensions::StorageFrontend::Get(context);
    if (!storage ||
        !storage->IsStorageEnabled(extensions::settings_namespace::LOCAL)) {
      return PROCEED;
    }

    // No indefinite hold, even if the extension storage or renderer fails.
    // An unconfirmed preference never gets the full readiness budget.
    waiting_ = true;
    start_ = base::TimeTicks::Now();
    last_process_ = current.process;
    Trace("SandiumUboStartupGate.Deferred");
    deadline_.Start(FROM_HERE, kPreferenceBudget,
                    base::BindOnce(&SandiumUboStartupThrottle::Finish,
                                   weak_factory_.GetWeakPtr(),
                                   "SandiumUboStartupGate.PreferenceTimeout"));
    poll_.Start(FROM_HERE, kPollInterval,
                base::BindRepeating(&SandiumUboStartupThrottle::Poll,
                                    weak_factory_.GetWeakPtr()));
    // Get only the existing local Boolean. Use a posted callback even if the
    // storage backend ever replies synchronously, so Resume cannot occur
    // before this method returns DEFER.
    storage->GetValues(
        base::WrapRefCounted(extension),
        extensions::StorageAreaNamespace::kLocal,
        std::vector<std::string>{"suspendUntilListsAreLoaded"},
        base::BindPostTaskToCurrentDefault(
            base::BindOnce(&SandiumUboStartupThrottle::OnPreference,
                           weak_factory_.GetWeakPtr())));
    return DEFER;
  }

  const char* GetNameForLogging() override {
    return "SandiumUboStartupThrottle";
  }

 private:
  static constexpr base::TimeDelta kPreferenceBudget = base::Milliseconds(120);
  static constexpr base::TimeDelta kTotalBudget = base::Milliseconds(450);
  static constexpr base::TimeDelta kPollInterval = base::Milliseconds(16);

  static bool Eligible(content::NavigationHandle& handle) {
    if (!handle.IsInPrimaryMainFrame() || handle.IsSameDocument() ||
        handle.IsPost() || !handle.GetURL().SchemeIsHTTPOrHTTPS()) {
      return false;
    }
    auto* profile = Profile::FromBrowserContext(
        handle.GetWebContents()->GetBrowserContext());
    return profile && profile->IsRegularProfile() && !profile->IsOffTheRecord();
  }

  static const extensions::Extension* PinnedEnabled(
      content::BrowserContext* context) {
    const auto* registry = extensions::ExtensionRegistry::Get(context);
    const auto* extension = registry
        ? registry->enabled_extensions().GetByID(extensions::raws_pinned_ubo::kExtensionId)
        : nullptr;
    if (!extension || !extension->is_extension() ||
        extension->manifest_version() != 2 ||
        extension->version().GetString() != extensions::raws_pinned_ubo::kVersion ||
        extension->public_key() != extensions::raws_pinned_ubo::kSigningPublicKey) {
      return nullptr;
    }
    return extension;
  }

  static extensions::WebRequestEventRouter::StartupListenerState ListenerState(
      content::BrowserContext* context) {
    auto* router = extensions::WebRequestEventRouter::Get(context);
    return router ? router->GetActiveStartupListenerState(
                        context, extensions::raws_pinned_ubo::kExtensionId)
                  : extensions::WebRequestEventRouter::StartupListenerState{};
  }

  content::BrowserContext* Context() const {
    return navigation_handle()->GetWebContents()->GetBrowserContext();
  }

  static void Trace(const char* phase) {
    if (ATrace_isEnabled()) {
      ATrace_beginSection(phase);
      ATrace_endSection();
    }
  }

  void OnPreference(extensions::StorageFrontend::GetResult result) {
    if (!waiting_) {
      return;
    }
    suspend_preference_ = result.status.success && result.data &&
        result.data->FindBool("suspendUntilListsAreLoaded").value_or(false);
    if (*suspend_preference_) {
      const auto remaining = start_ + kTotalBudget - base::TimeTicks::Now();
      if (remaining <= base::TimeDelta()) {
        Finish("SandiumUboStartupGate.Timeout");
        return;
      }
      deadline_.Start(FROM_HERE, remaining,
                      base::BindOnce(&SandiumUboStartupThrottle::Finish,
                                     weak_factory_.GetWeakPtr(),
                                     "SandiumUboStartupGate.Timeout"));
    }
    Poll();
  }

  void Poll() {
    if (!waiting_) {
      return;
    }
    auto* context = Context();
    const bool pinned_enabled = PinnedEnabled(context) != nullptr;
    const auto state = pinned_enabled ? ListenerState(context)
        : extensions::WebRequestEventRouter::StartupListenerState{};
    const bool process_changed = state.ambiguous ||
        (last_process_ && state.process != last_process_);
    if (state.process && !last_process_) {
      last_process_ = state.process;
    }
    switch (SandiumUboDecide(pinned_enabled, state.ready, process_changed,
                           suspend_preference_)) {
      case SandiumUboGateDecision::kReady:
        Finish("SandiumUboStartupGate.Ready");
        return;
      case SandiumUboGateDecision::kStock:
        Finish("SandiumUboStartupGate.Stock");
        return;
      case SandiumUboGateDecision::kWait:
        return;
    }
  }

  void Finish(const char* phase) {
    if (!waiting_) {
      return;
    }
    waiting_ = false;
    poll_.Stop();
    deadline_.Stop();
    weak_factory_.InvalidateWeakPtrs();
    Trace(phase);
    // Resume is last: the throttle may be destroyed by navigation callbacks.
    Resume();
  }

  bool waiting_ = false;
  base::TimeTicks start_;
  std::optional<bool> suspend_preference_;
  std::optional<content::ChildProcessId> last_process_;
  base::RepeatingTimer poll_;
  base::OneShotTimer deadline_;
  base::WeakPtrFactory<SandiumUboStartupThrottle> weak_factory_{this};
};
#endif

"""
NAV_CALL = """#if BUILDFLAG(IS_ANDROID) && BUILDFLAG(ENABLE_EXTENSIONS_CORE)
  // Last: metrics and all ordinary policy/security throttles keep their order.
  SandiumUboStartupThrottle::MaybeCreateAndAdd(registry);
#endif
"""

def sha(data):
    return hashlib.sha256(data).hexdigest()

def replace(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Expected one reviewed anchor: {old[:140]!r}")
    return source.replace(old, new, 1)

def transform(path, data):
    if sha(data) != PRE[path]:
        raise ValueError(f"Unexpected reviewed preimage {path}: {sha(data)}")
    text = data.decode("utf-8")
    edits = []
    def insert(anchor, content, before=False):
        nonlocal text
        new = content + anchor if before else anchor + content
        text = replace(text, anchor, new)
        edits.append((new, anchor))
    def rewrite(anchor, new):
        nonlocal text
        text = replace(text, anchor, new)
        edits.append((new, anchor))
    if path == NAV:
        # RawS manager + options patches already modify this namespace and
        # include Bind/NavigationThrottle. Preserve their exact C++ behavior.
        insert('namespace {\n#if BUILDFLAG(IS_ANDROID)\n// An address-bar-free manager', NAV_INCLUDES, before=True)
        insert('namespace {\n', NAV_BODY)
        insert('}\n\nvoid CreateAndAddChromeThrottlesForCommitWithoutUrlLoader(', NAV_CALL, before=True)
    elif path == ROUTER_H:
        insert('  // Called when a BrowserContext is being destroyed.\n', ROUTER_DECL, before=True)
    elif path == ROUTER_CC:
        insert('void WebRequestEventRouter::AddListenerToList(\n', ROUTER_BODY, before=True)
        rewrite(
            "// For pinned uBO 1.77.4, onBeforeRequest is registered by the early wrapper;\n"
            "// onHeadersReceived is registered after filters and the real delegate are ready.",
            "// For pinned uBO 1.78, the early wrapper registers onBeforeRequest;\n"
            "// scoped headers listeners can appear early; general headers follow readiness.")
        # The earlier trace-only stage predates 1.78's DNS-prefetch marker.
        # Differentiate registrations with the exact same predicate as the gate.
        rewrite(
            "int extra_info_spec,\n                             int web_view_instance_id) {",
            "int extra_info_spec,\n                             int web_view_instance_id,\n"
            "                             bool general_filter) {")
        rewrite('    phase = "SandiumUbo.WebRequestReady";',
                '    phase = general_filter ? "SandiumUbo.WebRequestReady"\n'
                '                           : "SandiumUbo.WebRequestHeadersScoped";')
        insert(
            "  AddListenerToList(browser_context,\n"
            "                    data_[browser_context_id].active_listeners[event_name],",
            "#if BUILDFLAG(IS_ANDROID)\n"
            "  const bool sandium_general_filter = listener->filter.types.empty() &&\n"
            "      listener->filter.tab_id == -1 && listener->filter.window_id == -1;\n"
            "#endif\n", before=True)
        rewrite(
            "  TraceSandiumUboListener(browser_context, extension_id, event_name,\n"
            "                         extra_info_spec, web_view_instance_id);",
            "  TraceSandiumUboListener(browser_context, extension_id, event_name,\n"
            "                         extra_info_spec, web_view_instance_id,\n"
            "                         sandium_general_filter);")
    else:
        raise ValueError(path)
    reverse = text
    for new, anchor in reversed(edits):
        reverse = replace(reverse, new, anchor)
    if reverse.encode("utf-8") != data:
        raise ValueError("Non-reversible edit")
    return text.encode("utf-8")

def transform_gn(data):
    # Other reviewed Sandium overlays add source files/deps elsewhere in this
    # large GN file; pin this exact, unmodified extension-core dependency
    # neighborhood instead of pretending the entire file is pristine.
    source = data.decode("utf-8")
    old = """      "//extensions/browser:crx_installer",
      "//extensions/browser/updater",
    ]
  }
  if (enable_extensions) {
"""
    new = """      "//extensions/browser:crx_installer",
      "//extensions/browser/updater",
    ]
    if (is_android) {
      deps += [ "//extensions/browser" ]
    }
  }
  if (enable_extensions) {
"""
    changed = replace(source, old, new)
    if replace(changed, new, old).encode("utf-8") != data:
        raise ValueError("Non-reversible GN dependency insertion")
    return changed.encode("utf-8")

def stage(root, check=False):
    pinned = root / PIN
    if pinned.is_symlink() or sha(pinned.read_bytes()) != PIN_SHA:
        raise ValueError("Wrong exact signed uBO 1.78.0 pin")
    staged = {}
    for file in PRE:
        src = root / file
        if src.is_symlink():
            raise ValueError(f"Symlink refused: {file}")
        staged[file] = transform(file, src.read_bytes())
    gn = root / BROWSER_GN
    if gn.is_symlink() or not gn.is_file():
        raise ValueError("Missing reviewed browser GN file")
    staged[BROWSER_GN] = transform_gn(gn.read_bytes())
    for file, data in staged.items():
        if not check:
            (root/file).write_bytes(data)
        print("SANDIUM_UBO_STARTUP_GATE_READY=1", file, sha(data), flush=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--check", action="store_true")
    opts = parser.parse_args()
    stage(opts.root, opts.check)
