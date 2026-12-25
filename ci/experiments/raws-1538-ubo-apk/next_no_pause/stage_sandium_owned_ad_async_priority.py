#!/usr/bin/env python3
"""Held M158 exact source transformation. Native compile and device test pending."""
import argparse,difflib,hashlib,json
from pathlib import Path
CORE='third_party/blink/renderer/core/script/'
FETCH='third_party/blink/renderer/platform/loader/fetch/'
PRE={CORE+'script_loader.cc':'a381893c48aafbf3bcb56dbdb1df8113a568ad37fb5f8fc1410c30ba55ee1572',CORE+'classic_pending_script.cc':'eaf68892751a4f97f3957079be77784b6e82914e9a1fa32c3c2ea6748c52480f',CORE+'classic_pending_script.h':'b5a2812bf3d346def46796f9ca57d28a284de03b896bdf99fd789976000c302b',FETCH+'fetch_parameters.h':'77fd4951bab831938fa34e44dcd5f6481db725ba9b9071fe571d03d66a786d91',FETCH+'resource_request_utils.cc':'281a9153e364a97c40bb7882d35c148a532865ca8acbf6833c64b36799c4cc0e',FETCH+'resource_fetcher.cc':'f40cad198f9d32c17cc69949532f53a0d74b90d42a82aed703c817b3293638f0',FETCH+'resource.h':'56de80c7026462f8f94de69bb946d2692600957b065d70352c19662aaab49d6f',FETCH+'resource.cc':'3cf4704e2ecd772255339d9389cf69b40debb925a28aeef739cd5523c1a8457b',FETCH+'resource_loader.h':'72e22177c5aec6335fbc8b519f11786630ff19890bfb5a420405a0517ee8a54d',FETCH+'resource_loader.cc':'e693eb38f990865aa7bcf117b5b3fee4e6ab411a54f423b18e1e150ee9745691'}

def sha(b): return hashlib.sha256(b).hexdigest()
def edits(path):
 if path==CORE+'script_loader.cc': return [(
'''        ClassicPendingScript* pending_script = ClassicPendingScript::Fetch(
            url, element_document, options, cross_origin, encoding, element_,
            defer, CaptureCurrentTaskState(context_window));''',
'''        // Current author's explicit low fetch hint, external classic async.
        const bool sandium_author_low_async =
            parser_inserted_ && element_->AsyncAttributeValue() &&
            !element_->DeferAttributeValue() && !is_in_document_write &&
            !potentially_render_blocking && nonce.empty() &&
            integrity_attr.empty() &&
            fetch_priority_hint == mojom::blink::FetchPriorityHint::kLow;
        ClassicPendingScript* pending_script = ClassicPendingScript::Fetch(
            url, element_document, options, cross_origin, encoding, element_,
            defer, CaptureCurrentTaskState(context_window),
            sandium_author_low_async);''')]
 if path==CORE+'classic_pending_script.h': return [(
'''      scheduler::TaskAttributionInfo* task_state);

  // For an inline script.''',
'''      scheduler::TaskAttributionInfo* task_state,
      bool sandium_author_low_async = false);

  // For an inline script.''')]
 if path==CORE+'classic_pending_script.cc': return [(
'''#include "base/system/sys_info.h"
''','''#include "base/system/sys_info.h"
#include "base/time/time.h"
#include "build/build_config.h"
'''),(
'''#include "third_party/blink/renderer/core/page/page.h"
''','''#include "third_party/blink/renderer/core/page/page.h"
#include "third_party/blink/renderer/core/paint/timing/paint_timing.h"
'''),(
'''    scheduler::TaskAttributionInfo* task_state) {
  ExecutionContext* context = element_document.GetExecutionContext();''',
'''    scheduler::TaskAttributionInfo* task_state,
    bool sandium_author_low_async) {
  ExecutionContext* context = element_document.GetExecutionContext();'''),(
'''      cross_origin, encoding, defer, context));

  ClassicPendingScript* pending_script =''',
'''      cross_origin, encoding, defer, context));

#if BUILDFLAG(IS_ANDROID)
  if (sandium_author_low_async &&
      options.FetchPriorityHint() == mojom::blink::FetchPriorityHint::kLow &&
      IsA<HTMLDocument>(element_document) && element_document.IsActive() &&
      element_document.IsPageVisible() &&
      element_document.IsInOutermostMainFrame() &&
      !element_document.IsPrerendering() && element_document.GetFrame() &&
      !element_document.GetFrame()->HasStickyUserActivation() &&
      element_document.Loader() &&
      !element_document.Loader()->IsReloadedOrFormSubmitted() &&
      element_document.GetStartTime().Elapsed() <= base::Seconds(3) &&
      element && element->IsConnected() &&
      &element->GetDocument() == &element_document &&
      element->GetScriptElementType() ==
          ScriptElementBase::Type::kHTMLScriptElement &&
      !element->IsPotentiallyRenderBlocking() && url.ProtocolIsInHttpFamily()) {
    // Const From() does not create a paint-timing supplement.
    const PaintTiming* timing =
        PaintTiming::From(static_cast<const Document&>(element_document));
    LCPCriticalPathPredictor* lcpp = LcppScriptObserverEnabled()
                                        ? element_document.GetFrame()->GetLCPP()
                                        : nullptr;
    // Missing predictor data does not prove nonessential work. Never override
    // positive known LCP influence. The bounded priority window is separate.
    if ((!timing || timing->FirstContentfulPaintRenderedButNotPresentedAsMonotonicTime().is_null()) &&
        (!lcpp || !lcpp->IsLcpInfluencerScript(url))) {
      params.SetSandiumAuthorLowAsyncCandidate();
    }
  }
#else
  (void)sandium_author_low_async;
#endif

  ClassicPendingScript* pending_script =''')]
 if path==FETCH+'fetch_parameters.h': return [(
'''  void Trace(Visitor* visitor) const { visitor->Trace(options_); }''',
'''  // Owned marker is confined to the current fetch, not cached Resources.
  void SetSandiumAuthorLowAsyncCandidate() {
    sandium_author_low_async_candidate_ = true;
  }
  bool SandiumAuthorLowAsyncCandidate() const {
    return sandium_author_low_async_candidate_;
  }
  void ClearSandiumFreshDirectAdUrl() {
    sandium_fresh_direct_ad_url_ = String();
  }
  void SetSandiumFreshDirectAdUrl(const KURL& url) {
    sandium_fresh_direct_ad_url_ = url.GetString();
  }
  bool SandiumFreshDirectAdUrlMatches() const {
    return !sandium_fresh_direct_ad_url_.empty() &&
           sandium_fresh_direct_ad_url_ == Url().GetString();
  }
  void InvalidateSandiumDirectAdUrlIfChanged() {
    if (!sandium_fresh_direct_ad_url_.empty() &&
        !SandiumFreshDirectAdUrlMatches())
      sandium_fresh_direct_ad_url_ = String();
  }

  void Trace(Visitor* visitor) const { visitor->Trace(options_); }'''),(
'''  bool is_potentially_lcp_influencer_ = false;
};''',
'''  bool is_potentially_lcp_influencer_ = false;
  bool sandium_author_low_async_candidate_ = false;
  String sandium_fresh_direct_ad_url_;
};''')]
 if path==FETCH+'resource_request_utils.cc': return [(
'''#include "base/feature_list.h"''','''#include <variant>

#include "base/feature_list.h"'''),(
'''  context.UpgradeResourceRequestForLoader(
      resource_type, params.GetResourceWidth(), resource_request, options);

  DCHECK(params.Url().IsValid());''',
'''  context.UpgradeResourceRequestForLoader(
      resource_type, params.GetResourceWidth(), resource_request, options);
  params.InvalidateSandiumDirectAdUrlIfChanged();

  DCHECK(params.Url().IsValid());'''),(
'''  context.AddAdditionalRequestHeaders(resource_request);

  resource_request_context.RecordTrace();''',
'''  context.AddAdditionalRequestHeaders(resource_request);
  params.InvalidateSandiumDirectAdUrlIfChanged();

  resource_request_context.RecordTrace();'''),(
'''  context.PrepareRequest(resource_request, params.MutableOptions(),
                         virtual_time_pauser, resource_type);
  DCHECK(params.Url().IsValid());''',
'''  context.PrepareRequest(resource_request, params.MutableOptions(),
                         virtual_time_pauser, resource_type);
  params.InvalidateSandiumDirectAdUrlIfChanged();
  DCHECK(params.Url().IsValid());'''),(
'''  if (std::optional<AdProvenance> ad_provenance =
          context
              .CalculateResourceAnnotations(
                  resource_request, /*alias_url=*/std::nullopt, resource_type,
                  options.initiator_info, /*scan_javascript_stack=*/true)
              .ad_provenance) {
    resource_request.SetIsAdResource(std::move(*ad_provenance));
  }
  if (blocked_reason) {''',
'''  // Use the existing first classification only, not an inherited ad bit.
  if (params.SandiumAuthorLowAsyncCandidate())
    params.ClearSandiumFreshDirectAdUrl();
  const bool sandium_can_use_fresh_rule =
      params.SandiumAuthorLowAsyncCandidate() && !blocked_reason &&
      !resource_request.GetAdProvenance() &&
      !resource_request.GetRedirectInfo() &&
      resource_type == ResourceType::kScript;
  if (std::optional<AdProvenance> ad_provenance =
          context
              .CalculateResourceAnnotations(
                  resource_request, /*alias_url=*/std::nullopt, resource_type,
                  options.initiator_info, /*scan_javascript_stack=*/true)
              .ad_provenance) {
    if (sandium_can_use_fresh_rule) {
      const auto* rule =
          std::get_if<subresource_filter::ScopedRule>(&*ad_provenance);
      if (rule && rule->IsValid() && rule->IsSubdomainRule())
        params.SetSandiumFreshDirectAdUrl(resource_request.Url());
    }
    resource_request.SetIsAdResource(std::move(*ad_provenance));
  }
  if (blocked_reason) {'''),(
'''  context.WillSendRequest(resource_request);
  if (!resource_request.Url().IsValid()) {''',
'''  context.WillSendRequest(resource_request);
  params.InvalidateSandiumDirectAdUrlIfChanged();
  if (!resource_request.Url().IsValid()) {''')]
 if path==FETCH+'resource_fetcher.cc': return [(
'''#include "services/network/public/mojom/link_header.mojom-blink.h"''','''#include "services/network/public/mojom/fetch_api.mojom-shared.h"
#include "services/network/public/mojom/link_header.mojom-blink.h"'''),(
'''#include "third_party/blink/renderer/platform/network/encoded_form_data.h"''','''#include "third_party/blink/renderer/platform/network/encoded_form_data.h"
#include "third_party/blink/renderer/platform/network/http_names.h"'''),(
'''    case RevalidationPolicy::kLoad:
      resource = CreateResourceForLoading(params, factory);
      break;
    case RevalidationPolicy::kRevalidate:''',
'''    case RevalidationPolicy::kLoad: {
      // Only a newly allocated author-low async classic request. No request
      // is blocked; normal dispatch and resource promotion remain intact.
      bool sandium_demoted = false;
      if (params.SandiumFreshDirectAdUrlMatches() &&
          policy == RevalidationPolicy::kLoad && !resource &&
          !in_cached_resources_map && !is_static_data &&
          !is_preloaded_response_candidate_present && !is_stale_revalidation &&
          defer_policy == DeferPolicy::kNoDefer &&
          preloads_.find(PreloadKey(params.Url(), resource_type)) == preloads_.end() &&
          resource_type == ResourceType::kScript &&
          params.GetScriptType() == mojom::blink::ScriptType::kClassic &&
          params.Defer() == FetchParameters::kLazyLoad &&
          params.GetRenderBlockingBehavior() == RenderBlockingBehavior::kNonBlocking &&
          !params.IsSpeculativePreload() && !params.IsLinkPreload() &&
          !params.IsPotentiallyLCPElement() && !params.IsPotentiallyLCPInfluencer() &&
          properties_->IsOutermostMainFrame() && !properties_->IsPaused() &&
          !properties_->IsDetached() &&
          properties_->FreezeMode() == LoaderFreezeMode::kNone &&
          properties_->GetControllerServiceWorkerMode() ==
              mojom::ControllerServiceWorkerMode::kNoController &&
          !Context().IsPrerendering() &&
          resource_request.Url().ProtocolIsInHttpFamily() &&
          resource_request.Url().User().empty() &&
          resource_request.Url().Pass().empty() &&
          resource_request.HttpMethod() == http_names::kGET &&
          resource_request.GetRequestDestination() ==
              network::mojom::RequestDestination::kScript &&
          resource_request.GetFetchPriorityHint() == mojom::blink::FetchPriorityHint::kLow &&
          resource_request.Priority() == ResourceLoadPriority::kLow &&
          !resource_request.GetRedirectInfo() && !resource_request.GetKeepalive() &&
          !resource_request.IsDownloadToNetworkCacheOnly() &&
          !resource_request.IsConditional() &&
          !resource_request.HttpHeaderFields().Contains(http_names::kAuthorization) &&
          resource_request.GetCredentialsMode() != network::mojom::CredentialsMode::kInclude &&
          params.Options().synchronous_policy == kRequestAsynchronously &&
          params.Options().cache_aware_loading_enabled != kIsCacheAwareLoadingEnabled &&
          resource_request.RequestorOrigin() &&
          !resource_request.RequestorOrigin()->IsOpaque() &&
          !SecurityOrigin::Create(resource_request.Url())->IsSameSiteWith(
              resource_request.RequestorOrigin().get())) {
        resource_request.SetPriority(ResourceLoadPriority::kVeryLow,
                                     resource_request.IntraPriorityValue());
        sandium_demoted = true;
      }
      resource = CreateResourceForLoading(params, factory);
      if (sandium_demoted) {
        resource->SetSandiumOwnedLowAsyncPriority();
        // Local trace witness only, no URLs or telemetry uploads.
        TRACE_EVENT_INSTANT("blink", "SandiumDirectAdLowAsyncDemoted");
      }
      break;
    }
    case RevalidationPolicy::kRevalidate:''')]
 if path==FETCH+'resource.h': return [(
'''  void DidChangePriority(ResourceLoadPriority, int intra_priority_value);''',
'''  void DidChangePriority(ResourceLoadPriority, int intra_priority_value);
  void SetSandiumOwnedLowAsyncPriority() {
    sandium_owned_low_async_priority_ = true;
  }
  bool TakeSandiumOwnedLowAsyncPriority() {
    bool owned = sandium_owned_low_async_priority_;
    sandium_owned_low_async_priority_ = false;
    return owned;
  }'''),(
'''  bool is_preloaded_by_early_hints_ = false;
''','''  bool is_preloaded_by_early_hints_ = false;
  bool sandium_owned_low_async_priority_ = false;
''')]
 if path==FETCH+'resource.cc': return [(
'''  error_ = error;
  revalidation_status_ = RevalidationStatus::kNoRevalidatingOrFailed;''',
'''  if (TakeSandiumOwnedLowAsyncPriority() &&
      resource_request_.Priority() == ResourceLoadPriority::kVeryLow) {
    resource_request_.SetPriority(ResourceLoadPriority::kLow,
                                  resource_request_.IntraPriorityValue());
  }
  error_ = error;
  revalidation_status_ = RevalidationStatus::kNoRevalidatingOrFailed;'''),(
'''  DCHECK(!IsCacheValidator());
  load_response_end_ = load_response_end;''',
'''  if (TakeSandiumOwnedLowAsyncPriority() &&
      resource_request_.Priority() == ResourceLoadPriority::kVeryLow) {
    resource_request_.SetPriority(ResourceLoadPriority::kLow,
                                  resource_request_.IntraPriorityValue());
  }
  DCHECK(!IsCacheValidator());
  load_response_end_ = load_response_end;'''),(
'''void Resource::SetRevalidatingRequest(const ResourceRequestHead& request) {
  SECURITY_CHECK''',
'''void Resource::SetRevalidatingRequest(const ResourceRequestHead& request) {
  sandium_owned_low_async_priority_ = false;
  SECURITY_CHECK'''),(
'''void Resource::DidChangePriority(ResourceLoadPriority load_priority,
                                 int intra_priority_value) {
  resource_request_.SetPriority''',
'''void Resource::DidChangePriority(ResourceLoadPriority load_priority,
                                 int intra_priority_value) {
  // Independent request/priority updates own the new priority.
  sandium_owned_low_async_priority_ = false;
  resource_request_.SetPriority''')]
 if path==FETCH+'resource_loader.h': return [(
'''  void StartFetch();''','''  void StartFetch();
  void RestoreSandiumOwnedLowAsyncPriority();'''),(
'''  bool finished_ = false;''','''  bool finished_ = false;
  bool sandium_owned_low_async_priority_ = false;''')]
 if path==FETCH+'resource_loader.cc': return [(
'''void ResourceLoader::Release(
    ResourceLoadScheduler::ReleaseOption option,
    const ResourceLoadScheduler::TrafficReportHints& hints) {
  DCHECK_NE(ResourceLoadScheduler::kInvalidClientId, scheduler_client_id_);''',
'''void ResourceLoader::Release(
    ResourceLoadScheduler::ReleaseOption option,
    const ResourceLoadScheduler::TrafficReportHints& hints) {
  // A load may finish before the weak restoration task. Reset cached
  // request metadata only, never issue IPC/priority changes for a finished
  // transfer. Independent promotion has already consumed ownership.
  if (sandium_owned_low_async_priority_) {
    sandium_owned_low_async_priority_ = false;
    // The GC-only Dispose release is not a live terminal callback.
    if (option == ResourceLoadScheduler::ReleaseOption::kReleaseAndSchedule) {
      auto& request = resource_->resource_request_;
      if (request.Priority() == ResourceLoadPriority::kVeryLow) {
        request.SetPriority(ResourceLoadPriority::kLow,
                            request.IntraPriorityValue());
      }
    }
  }
  DCHECK_NE(ResourceLoadScheduler::kInvalidClientId, scheduler_client_id_);'''),(
'''  DCHECK(resource_);
  DCHECK(fetcher_);

  // Some requests''',
'''  DCHECK(resource_);
  DCHECK(fetcher_);
  sandium_owned_low_async_priority_ = resource_->TakeSandiumOwnedLowAsyncPriority();

  // Some requests'''),(
'''  scheduler_->Request(this, throttle_option, request.Priority(),
                      request.IntraPriorityValue(), &scheduler_client_id_);
}''',
'''  // One weak restoration task, only for actually admitted requests. Restore
  // normal priority after 100 ms or sooner on redirect/independent promotion.
  // Request() may synchronously dispatch/destruct, so it must be last.
  if (sandium_owned_low_async_priority_) {
    fetcher_->GetUnfreezableTaskRunner()->PostDelayedTask(
        FROM_HERE,
        BindOnce(&ResourceLoader::RestoreSandiumOwnedLowAsyncPriority,
                 WrapWeakPersistent(this)),
        base::Milliseconds(100));
  }
  scheduler_->Request(this, throttle_option, request.Priority(),
                      request.IntraPriorityValue(), &scheduler_client_id_);
}'''),(
'''void ResourceLoader::DidChangePriority(ResourceLoadPriority load_priority,
                                       int intra_priority_value) {
  if (scheduler_->IsRunning(scheduler_client_id_)) {''',
'''void ResourceLoader::DidChangePriority(ResourceLoadPriority load_priority,
                                       int intra_priority_value) {
  if (sandium_owned_low_async_priority_) {
    sandium_owned_low_async_priority_ = false;
    // The pending network snapshot was prepared before scheduling. Update
    // before SetPriority can synchronously dispatch it.
    if (network_resource_request_) {
      network_resource_request_->priority =
          WebURLRequest::ConvertToNetPriority(load_priority);
    }
  }
  if (scheduler_->IsRunning(scheduler_client_id_)) {'''),(
'''void ResourceLoader::ScheduleCancel() {''',
'''void ResourceLoader::RestoreSandiumOwnedLowAsyncPriority() {
  if (!sandium_owned_low_async_priority_ || !IsLoading() ||
      resource_->Loader() != this ||
      scheduler_client_id_ == ResourceLoadScheduler::kInvalidClientId) {
    return;
  }
  const auto& request = resource_->GetResourceRequest();
  if (request.Priority() != ResourceLoadPriority::kVeryLow) {
    sandium_owned_low_async_priority_ = false;
    return;
  }
  // Consume ownership via DidChangePriority. Never downgrade a promotion.
  TRACE_EVENT_INSTANT("blink", "SandiumDirectAdLowAsyncRestored");
  resource_->DidChangePriority(ResourceLoadPriority::kLow,
                               request.IntraPriorityValue());
}

void ResourceLoader::ScheduleCancel() {'''),(
'''  std::unique_ptr<ResourceRequest> new_request =
      resource_->LastResourceRequest().CreateRedirectRequest(''',
'''  // The original direct rule cannot authorize the redirect destination.
  RestoreSandiumOwnedLowAsyncPriority();
  std::unique_ptr<ResourceRequest> new_request =
      resource_->LastResourceRequest().CreateRedirectRequest(''')]
 raise ValueError(path)

def transform(path,data,inverse=False):
 s=data.decode('utf-8')
 if not inverse and sha(data)!=PRE[path]: raise ValueError(f'{path}: preimage hash mismatch')
 pairs=edits(path)
 if inverse: pairs=[(b,a) for a,b in reversed(pairs)]
 for a,b in pairs:
  n=s.count(a)
  if n!=1: raise ValueError(f'{path}: anchor count {n}: {a[:120]!r}')
  s=s.replace(a,b,1)
 r=s.encode('utf-8')
 if inverse and sha(r)!=PRE[path]: raise ValueError(f'{path}: reverse hash mismatch')
 return r

def prepare(src):
 docs={}
 for path in PRE:
  a=(src/path).read_bytes(); b=transform(path,a)
  assert transform(path,b,inverse=True)==a
  docs[path]=(a,b)
 return docs

def main():
 p=argparse.ArgumentParser(); p.add_argument('--src',type=Path,required=True)
 mode=p.add_mutually_exclusive_group(required=True)
 mode.add_argument('--check',action='store_true');mode.add_argument('--apply',action='store_true');mode.add_argument('--verify-post',action='store_true');mode.add_argument('--reverse',action='store_true');mode.add_argument('--emit-patch',type=Path)
 args=p.parse_args()
 if args.verify_post or args.reverse:
  rev={}
  for path in PRE:
   b=(args.src/path).read_bytes(); a=transform(path,b,True)
   if transform(path,a)!=b: raise ValueError(path+' exact postimage mismatch')
   rev[path]=a
  if args.reverse:
   for path,a in rev.items(): (args.src/path).write_bytes(a)
  print('Verified exact postimage' if args.verify_post else 'Restored exact preimages');return
 docs=prepare(args.src)
 manifest={k:{'pre':sha(a),'post':sha(b)} for k,(a,b) in docs.items()}
 if args.emit_patch:
  patch=''.join(''.join(difflib.unified_diff(a.decode().splitlines(True),b.decode().splitlines(True),'a/'+k,'b/'+k)) for k,(a,b) in docs.items())
  args.emit_patch.write_text(patch,encoding='utf-8',newline='\n')
 if args.apply:
  for path,(a,b) in docs.items(): (args.src/path).write_bytes(b)
 print(json.dumps(manifest,indent=2))
if __name__=='__main__': main()
