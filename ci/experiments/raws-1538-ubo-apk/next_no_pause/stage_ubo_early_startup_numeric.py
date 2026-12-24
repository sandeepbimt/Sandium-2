#!/usr/bin/env python3
"""Exact source-only Android startup diagnostic; no policy or scheduling change."""
from pathlib import Path
import argparse, hashlib
REG='base/trace_event/builtin_categories.h'
REG_SHA='be0f6e2ca61218eba67761736ab372a460a575dd4c38cff66a885d4b63aecef3'
CHROMIUM='52bdd21723d5db0c9ab11716d38feac74828cf84'
PARENT='e306c78c259d54222be5e7cc220edcb0bbcba53e'
FENCE_STAGE_SHA='546bfccfda6682e25ce687dc8fbfe435558b4bb944453f327848e222759a3443'
CRX_SHA='c72ff916ad89b734a95c9b958306a2433c70456dacc0665036939904e7815590'
CATEGORY='disabled-by-default-sandium_ubo_idb_numeric'
EXTENSION='fkgkibajhfbepljeaefdnfnegdcjomkh'
BG='chrome-extension://'+EXTENSION+'/background.html'
SHARED='extensions/renderer/shared_l10n_map.cc'
BROWSER='extensions/browser/renderer_startup_helper.cc'
V8='third_party/blink/renderer/bindings/core/v8/v8_script_runner.cc'
PRE={SHARED:'b40d6813cc69c2ed9e8773581ba98db46a3386f695063ec29bf0ce449cce243d',BROWSER:'6ca1bb75acc79ffbb2b44d3ac6fe0f190c5cc2766e7fe7eddd4169b9620ae958',V8:'a34351890034aac2b23553c256881a98f9c7bdc93aab816d608988c80e8bcfdf'}
POST={'extensions/renderer/shared_l10n_map.cc': 'ae27aed5e48f831f6a981f0213e4dfd878ef92a849c37306da95a159c409470c', 'extensions/browser/renderer_startup_helper.cc': '1af99f2c421afe2888442f21be72add2b4d111424230c78c2aac64feb4c89f0d', 'third_party/blink/renderer/bindings/core/v8/v8_script_runner.cc': 'd0e071bc0d4a0bb5b340e0654ef14ff2e82c8c4519b0a3752250c19f82c36bfe'}
MODULES=[['js/arglist-parser.js', 5], ['js/assets.js', 7], ['js/background.js', 8], ['js/biditrie.js', 11], ['js/broadcast.js', 12], ['js/cachestorage.js', 13], ['js/commands.js', 21], ['js/console.js', 22], ['js/contextmenu.js', 25], ['js/cosmetic-filtering.js', 26], ['js/dynamic-net-filtering.js', 35], ['js/filtering-context.js', 38], ['js/filtering-engines.js', 39], ['js/hnswitches.js', 40], ['js/hntrie.js', 41], ['js/html-filtering.js', 42], ['js/httpheader-filtering.js', 43], ['js/i18n.js', 44], ['js/jsonpath.js', 46], ['js/logger.js', 49], ['js/make-scriptlets.js', 51], ['js/make-utils.js', 52], ['js/messaging.js', 53], ['js/mrucache.js', 54], ['js/pagestore.js', 55], ['js/publicsuffix.js', 57], ['js/redirect-engine.js', 58], ['js/redirect-resources.js', 59], ['js/regex-analyzer.js', 60], ['js/resources/abort-current-script.js', 61], ['js/resources/attribute.js', 62], ['js/resources/base.js', 63], ['js/resources/cookie.js', 64], ['js/resources/create-html.js', 65], ['js/resources/href-sanitizer.js', 66], ['js/resources/json-edit.js', 67], ['js/resources/json-prune.js', 68], ['js/resources/localstorage.js', 69], ['js/resources/noeval.js', 70], ['js/resources/object-prune.js', 71], ['js/resources/parse-replace.js', 72], ['js/resources/prevent-addeventlistener.js', 73], ['js/resources/prevent-bab.js', 74], ['js/resources/prevent-clipboard-write.js', 75], ['js/resources/prevent-dialog.js', 76], ['js/resources/prevent-fetch.js', 77], ['js/resources/prevent-innerHTML.js', 78], ['js/resources/prevent-navigation.js', 79], ['js/resources/prevent-settimeout.js', 80], ['js/resources/prevent-xhr.js', 81], ['js/resources/proxy-apply.js', 82], ['js/resources/replace-argument.js', 83], ['js/resources/run-at.js', 84], ['js/resources/safe-self.js', 85], ['js/resources/scriptlets.js', 86], ['js/resources/set-constant.js', 87], ['js/resources/shared.js', 88], ['js/resources/spoof-css.js', 89], ['js/resources/stack-trace.js', 90], ['js/resources/utils.js', 91], ['js/resources/vod.js', 92], ['js/reverselookup.js', 94], ['js/s14e-serializer.js', 95], ['js/safe-replace.js', 96], ['js/scriptlet-filtering-core.js', 99], ['js/scriptlet-filtering.js', 100], ['js/start.js', 120], ['js/static-ext-filtering-db.js', 122], ['js/static-ext-filtering.js', 123], ['js/static-filtering-io.js', 124], ['js/static-filtering-parser.js', 125], ['js/static-net-filtering.js', 126], ['js/storage.js', 127], ['js/tab.js', 129], ['js/tasks.js', 130], ['js/text-encode.js', 131], ['js/text-utils.js', 132], ['js/traffic.js', 134], ['js/trusted-sites.js', 135], ['js/trusted-tokens.js', 136], ['js/ublock.js', 137], ['js/uri-utils.js', 138], ['js/url-net-filtering.js', 139], ['js/urlskip.js', 140], ['js/utils.js', 141], ['js/vapi-background-ext.js', 142], ['js/vapi-background.js', 143], ['js/vapi-common.js', 145], ['js/vapi-contexts.js', 146], ['js/vapi-network.js', 147], ['js/vapi-scripting.js', 148], ['js/vapi-toolbar.js', 149], ['js/webext.js', 151], ['lib/csstree/css-tree.js', 169], ['lib/publicsuffixlist/publicsuffixlist.js', 176], ['lib/punycode.js', 177], ['lib/regexanalyzer/regex.js', 178]]
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,m):
 if not ok:raise ValueError(m)
def one(s,a,b):
 need(s.count(a)==1,'source anchor not unique: '+repr(a[:90]))
 return s.replace(a,b,1)
def shared(s):
 s=one(s,'#include "base/no_destructor.h"','#include "base/no_destructor.h"\n#include "base/trace_event/typed_macros.h"\n#include "build/build_config.h"')
 return one(s,'''  ipc_target->GetMessageBundle(extension_id, &table);
  l10n_messages = L10nMessagesMap(table.begin(), table.end());''','''#if BUILDFLAG(IS_ANDROID)
  // ID-scoped cache miss; actual signed identity, process, and background window
  // must be independently corroborated by the browser and the trace parser.
  const perfetto::DynamicCategory sandium_bundle_category(
      "disabled-by-default-sandium_ubo_idb_numeric");
  const bool sandium_bundle_trace =
      TRACE_EVENT_CATEGORY_ENABLED(sandium_bundle_category) &&
      extension_id == "fkgkibajhfbepljeaefdnfnegdcjomkh";
  if (sandium_bundle_trace) {
    TRACE_EVENT_BEGIN(sandium_bundle_category, "SandiumUbo.L10nSync");
  }
#endif
  [[maybe_unused]] const bool sandium_bundle_received =
      ipc_target->GetMessageBundle(extension_id, &table);
#if BUILDFLAG(IS_ANDROID)
  if (sandium_bundle_trace) {
    TRACE_EVENT_END(sandium_bundle_category, "success",
                    static_cast<int>(sandium_bundle_received));
    TRACE_EVENT_BEGIN(sandium_bundle_category, "SandiumUbo.L10nMapInstall");
  }
#endif
  l10n_messages = L10nMessagesMap(table.begin(), table.end());
#if BUILDFLAG(IS_ANDROID)
  if (sandium_bundle_trace) {
    TRACE_EVENT_END(sandium_bundle_category);
  }
#endif''')
def browser(s):
 s=one(s,'#include "base/task/thread_pool.h"','#include "base/task/thread_pool.h"\n#include "base/trace_event/typed_macros.h"\n#include "build/build_config.h"')
 s=one(s,'#include "content/public/browser/browser_context.h"','#include "content/public/browser/browser_context.h"\n#include "content/public/browser/browser_thread.h"')
 s=one(s,'#include "extensions/browser/network_permissions_updater.h"','#include "extensions/browser/network_permissions_updater.h"\n#if BUILDFLAG(IS_ANDROID)\n#include "extensions/browser/raws_pinned_ubo.h"\n#endif')
 s=one(s,'#include "extensions/common/mojom/renderer.mojom.h"','#include "extensions/common/mojom/manifest.mojom-shared.h"\n#include "extensions/common/mojom/renderer.mojom.h"')
 s=one(s,'namespace extensions {\n\nnamespace {\n','''namespace extensions {

namespace {

// Numeric only; never record the extension URL, locale, catalog, or message.
// Phases 1..5: queue posted, worker entry, worker complete, UI reply, sent.
void SandiumUboBundleMark([[maybe_unused]] int bundle_id,
                          [[maybe_unused]] int renderer_pid,
                          [[maybe_unused]] int phase) {
#if BUILDFLAG(IS_ANDROID)
  if (bundle_id == 0)
    return;
  const perfetto::DynamicCategory category(
      "disabled-by-default-sandium_ubo_idb_numeric");
  TRACE_EVENT_INSTANT(category, "SandiumUbo.L10nBrowser",
                      "bundle_id", bundle_id, "owner_pid", renderer_pid,
                      "phase", phase);
#endif
}
''')
 s=one(s,'''  // This blocks tab loading. Priority is inherited from the calling context.
  base::ThreadPool::PostTaskAndReplyWithResult(''','''  // Preserve the stock scheduler, paths, locale selection and reply.
  int sandium_bundle_id = 0;
  int sandium_renderer_pid = 0;
#if BUILDFLAG(IS_ANDROID)
  const perfetto::DynamicCategory sandium_bundle_category(
      "disabled-by-default-sandium_ubo_idb_numeric");
  if (TRACE_EVENT_CATEGORY_ENABLED(sandium_bundle_category) &&
      !browser_context->IsOffTheRecord() &&
      extension->id() == raws_pinned_ubo::kExtensionId &&
      extension->is_extension() &&
      extension->manifest_version() == 2 &&
      (extension->location() == mojom::ManifestLocation::kInternal ||
       (extension->location() == mojom::ManifestLocation::kExternalPref &&
        extension->was_installed_by_default())) &&
      BackgroundInfo::HasPersistentBackgroundPage(extension) &&
      BackgroundInfo::GetBackgroundURL(extension).spec() ==
          "chrome-extension://fkgkibajhfbepljeaefdnfnegdcjomkh/background.html" &&
      extension->version().GetString() == raws_pinned_ubo::kVersion &&
      extension->public_key() == raws_pinned_ubo::kSigningPublicKey &&
      imports.empty()) {
    DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
    auto* sandium_host =
        content::RenderProcessHost::FromID(receivers_.current_context());
    static int sandium_next_bundle_id = 0;
    if (sandium_host && sandium_host->GetProcess().IsValid() &&
        sandium_host->GetBrowserContext() == browser_context &&
        sandium_next_bundle_id < 16) {
      sandium_renderer_pid = sandium_host->GetProcess().Pid();
      if (sandium_renderer_pid > 0) {
        sandium_bundle_id = ++sandium_next_bundle_id;
        SandiumUboBundleMark(sandium_bundle_id, sandium_renderer_pid, 1);
      }
    }
  }
#endif
  // This blocks tab loading. Priority is inherited from the calling context.
  base::ThreadPool::PostTaskAndReplyWithResult(''')
 old='''             extension_l10n_util::GzippedMessagesPermission gzip_permission) {
            return l10n_file_util::LoadMessageBundleSubstitutionMapFromPaths(
                extension_paths, main_extension_id, default_locale,
                gzip_permission);
          },
          paths_to_load, extension_id, default_locale,
          extension_l10n_util::GetGzippedMessagesPermissionForExtension(
              extension)),
      base::BindOnce(
          [](GetMessageBundleCallback callback,
             std::unique_ptr<MessageBundle::SubstitutionMap> dictionary_map) {
            std::move(callback).Run(ToFlatMap(*dictionary_map));
          },
          std::move(callback)));'''
 new='''             extension_l10n_util::GzippedMessagesPermission gzip_permission,
             int sandium_bundle_id, int sandium_renderer_pid) {
            SandiumUboBundleMark(sandium_bundle_id, sandium_renderer_pid, 2);
            auto dictionary =
                l10n_file_util::LoadMessageBundleSubstitutionMapFromPaths(
                    extension_paths, main_extension_id, default_locale,
                    gzip_permission);
            SandiumUboBundleMark(sandium_bundle_id, sandium_renderer_pid, 3);
            return dictionary;
          },
          paths_to_load, extension_id, default_locale,
          extension_l10n_util::GetGzippedMessagesPermissionForExtension(
              extension),
          sandium_bundle_id, sandium_renderer_pid),
      base::BindOnce(
          [](GetMessageBundleCallback callback, int sandium_bundle_id,
             int sandium_renderer_pid,
             std::unique_ptr<MessageBundle::SubstitutionMap> dictionary_map) {
            SandiumUboBundleMark(sandium_bundle_id, sandium_renderer_pid, 4);
            std::move(callback).Run(ToFlatMap(*dictionary_map));
            SandiumUboBundleMark(sandium_bundle_id, sandium_renderer_pid, 5);
          },
          std::move(callback), sandium_bundle_id, sandium_renderer_pid));'''
 return one(s,old,new)
def v8(s):
 entries=''.join('    {"chrome-extension://'+EXTENSION+'/'+p+'", '+str(o)+'},\n' for p,o in MODULES)
 helper='''namespace {

#if BUILDFLAG(IS_ANDROID)
// The fixed public startup graph uses exactly the same ordinals as the existing
// cache fence. Neither input URLs nor code/cache contents are emitted.
struct SandiumUboModuleScope {
  const char* url;
  int ordinal;
};
constexpr SandiumUboModuleScope kSandiumUboStartupModules[] = {
'''+entries+'''};

int SandiumUboStartupModuleOrdinal(v8::Isolate* isolate, const KURL& url) {
  if (!url.ProtocolIs("chrome-extension"))
    return 0;
  if (isolate->GetCurrentContext().IsEmpty())
    return 0;
  ScriptState* state =
      ScriptState::MaybeFrom(isolate, isolate->GetCurrentContext());
  if (!state || !state->World().IsMainWorld())
    return 0;
  ExecutionContext* context = ExecutionContext::From(state);
  if (!context || !context->IsWindow() || context->Url().GetString() !=
          "chrome-extension://fkgkibajhfbepljeaefdnfnegdcjomkh/background.html") {
    return 0;
  }
  for (const auto& module : kSandiumUboStartupModules) {
    if (url.GetString() == module.url)
      return module.ordinal;
  }
  return 0;
}
#endif

// Used to throw an exception'''
 s=one(s,'namespace {\n\n// Used to throw an exception',helper)
 s=one(s,'''  const String file_name = params.SourceURL();
  constexpr const char* kTraceEventCategoryGroup = "v8,devtools.timeline";''','''#if BUILDFLAG(IS_ANDROID)
  const perfetto::DynamicCategory sandium_compile_category(
      "disabled-by-default-sandium_ubo_idb_numeric");
  const int sandium_module_ordinal =
      TRACE_EVENT_CATEGORY_ENABLED(sandium_compile_category)
          ? SandiumUboStartupModuleOrdinal(isolate, params.SourceURL())
          : 0;
  int sandium_cache_accepted = -1;  // -1: not observed, 0: rejected, 1: accepted.
  if (sandium_module_ordinal != 0) {
    TRACE_EVENT_BEGIN(sandium_compile_category, "SandiumUbo.ModuleCompile",
                      "ordinal", sandium_module_ordinal);
  }
#endif
  const String file_name = params.SourceURL();
  constexpr const char* kTraceEventCategoryGroup = "v8,devtools.timeline";''')
 s=one(s,'''        cache_handler->DidUseCodeCache(cached_data->rejected);
        if (cached_data->rejected) {''','''        cache_handler->DidUseCodeCache(cached_data->rejected);
#if BUILDFLAG(IS_ANDROID)
        if (sandium_module_ordinal != 0)
          sandium_cache_accepted = static_cast<int>(!cached_data->rejected);
#endif
        if (cached_data->rejected) {''')
 s=one(s,'''            params.NotStreamingReason());
      });
  return script;
}''','''            params.NotStreamingReason());
      });
#if BUILDFLAG(IS_ANDROID)
  if (sandium_module_ordinal != 0) {
    TRACE_EVENT_END(sandium_compile_category, "streamed",
                    static_cast<int>(streamer != nullptr), "cache_accepted",
                    sandium_cache_accepted, "success",
                    static_cast<int>(!script.IsEmpty()));
  }
#endif
  return script;
}''')
 s=one(s,'''    v8::MaybeLocal<v8::Value> maybe_result =
        (phase == v8::ModuleImportPhase::kDefer)
            ? record->EvaluateForImportDefer(script_state->GetContext())
            : record->Evaluate(script_state->GetContext());

    if (!try_catch.CanContinue())''','''#if BUILDFLAG(IS_ANDROID)
    // The root Evaluate call includes synchronous dependency evaluation, not
    // subsequent Promise continuations or top-level-await completion.
    const perfetto::DynamicCategory sandium_eval_category(
        "disabled-by-default-sandium_ubo_idb_numeric");
    const int sandium_eval_ordinal =
        TRACE_EVENT_CATEGORY_ENABLED(sandium_eval_category)
            ? SandiumUboStartupModuleOrdinal(isolate, module_script->SourceUrl())
            : 0;
    const bool sandium_eval_trace =
        phase == v8::ModuleImportPhase::kEvaluation &&
        (sandium_eval_ordinal == 120 || sandium_eval_ordinal == 176);
    if (sandium_eval_trace) {
      TRACE_EVENT_BEGIN(sandium_eval_category, "SandiumUbo.ModuleEvaluate",
                        "ordinal", sandium_eval_ordinal);
    }
#endif
    v8::MaybeLocal<v8::Value> maybe_result =
        (phase == v8::ModuleImportPhase::kDefer)
            ? record->EvaluateForImportDefer(script_state->GetContext())
            : record->Evaluate(script_state->GetContext());
#if BUILDFLAG(IS_ANDROID)
    if (sandium_eval_trace) {
      TRACE_EVENT_END(sandium_eval_category, "success",
                      static_cast<int>(!maybe_result.IsEmpty()));
    }
#endif

    if (!try_catch.CanContinue())''')
 return s
TRANS={SHARED:shared,BROWSER:browser,V8:v8}
def transform(rel,b,check_post=True):
 need(sha(b)==PRE[rel],'source preimage mismatch '+rel)
 out=TRANS[rel](b.decode('utf-8')).encode('utf-8')
 if check_post:need(sha(out)==POST[rel],'source postimage mismatch '+rel)
 return out
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument('--check',action='store_true')
 ap.add_argument('source_root',type=Path)
 root=ap.parse_args().source_root
 registry=root/REG
 need(registry.is_file() and not registry.is_symlink() and sha(registry.read_bytes())==REG_SHA,'static category registry drift')
 prepared={}
 for rel in PRE:
  p=root/rel
  need(p.is_file() and not p.is_symlink(),'missing or symlinked source '+rel)
  prepared[p]=transform(rel,p.read_bytes())
 if ap.parse_args().check:
  print("SANDIUM_EARLY_STARTUP_OWNER_TRACE_SOURCE_CHECK=1")
  return
 for p,b in prepared.items():p.write_bytes(b)
 need(sha(registry.read_bytes())==REG_SHA,'registry changed')
 print('SANDIUM_EARLY_STARTUP_OWNER_TRACE_READY=1')
 for rel in PRE:print(rel,POST[rel])
if __name__=='__main__':main()
