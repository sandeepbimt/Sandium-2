#include "chrome/browser/sandium_deamp/handler.h"

#include <algorithm>
#include <string_view>
#include <utility>


#include "base/functional/bind.h"
#include "base/notreached.h"
#include "base/strings/string_util.h"
#include "base/task/sequenced_task_runner.h"
#include "base/trace_event/trace_event.h"
#include "chrome/browser/sandium_deamp/amp_head.h"
#include "chrome/browser/sandium_deamp/pending_url.h"
#include "chrome/browser/sandium_deamp/publisher_origin.h"
#include "content/public/browser/navigation_controller.h"
#include "content/public/browser/navigation_entry.h"
#include "content/public/browser/page_navigator.h"
#include "content/public/browser/render_frame_host.h"
#include "net/base/registry_controlled_domains/registry_controlled_domain.h"
#include "net/http/http_response_headers.h"
#include "services/network/public/mojom/url_response_head.mojom.h"
#include "ui/base/page_transition_types.h"
#include "ui/base/window_open_disposition.h"

namespace sandium_deamp {
namespace {
bool EligibleUrl(const GURL& u) {
  return u.is_valid() && u.SchemeIs("https") && !u.has_username() &&
         !u.has_password() && !u.has_port();
}
bool SamePublisherForAmp(const GURL& source, const GURL& target) {
  if (source.DeprecatedGetOriginAsURL().EqualsIgnoringRef(
          target.DeprecatedGetOriginAsURL())) {
    return true;
  }
  // The only cross-origin exception is a publisher's conventional AMP sibling
  // to its standard www host. Never carry query data to a different origin.
  if (!EligibleUrl(source) || !EligibleUrl(target) || source.has_query() ||
      target.has_query() || !source.host().starts_with("amp.") ||
      !target.host().starts_with("www.")) {
    return false;
  }
  namespace psl = net::registry_controlled_domains;
  const auto source_registry = psl::GetRegistry(
      source, psl::EXCLUDE_UNKNOWN_REGISTRIES, psl::INCLUDE_PRIVATE_REGISTRIES);
  const auto target_registry = psl::GetRegistry(
      target, psl::EXCLUDE_UNKNOWN_REGISTRIES, psl::INCLUDE_PRIVATE_REGISTRIES);
  if (!source_registry || source_registry->empty() || !target_registry ||
      target_registry->empty()) {
    return false;
  }
  return IsConventionalPublisherHop(
      source, target,
      psl::GetDomainAndRegistry(source, psl::INCLUDE_PRIVATE_REGISTRIES),
      psl::GetDomainAndRegistry(target, psl::INCLUDE_PRIVATE_REGISTRIES));
}
bool AmpQuery(std::string_view s) {
  return s == "amp=1" || s == "amp=true" || s == "platform=amp" || s == "output=amp";
}
}  // namespace

Handler::Handler(const network::ResourceRequest& request, content::WebContents::Getter getter,
                 base::RepeatingCallback<bool(content::WebContents*)> enabled)
    : request_(request), getter_(std::move(getter)), enabled_(std::move(enabled)) {}
Handler::~Handler() = default;
bool Handler::OnRequest(network::ResourceRequest*) { return true; }

bool Handler::ShouldProcess(const GURL& url, network::mojom::URLResponseHead* head,
                            bool* defer) {
  auto* contents = getter_.Run();
  if (!contents || !enabled_.Run(contents) || !EligibleUrl(url) || !head ||
      !head->headers || head->headers->response_code() != 200 ||
      !base::EqualsCaseInsensitiveASCII(head->mime_type, "text/html"))
    return false;
  auto* pending = contents->GetController().GetPendingEntry();
  if (!pending || pending->IsViewSourceMode() ||
      !MatchesPendingNavigation(pending->GetURL(), request_.url, url,
                                request_.navigation_redirect_chain)) {
    TRACE_EVENT_INSTANT("navigation", "SandiumDeAmp.PendingEntryRejected",
                        "has_entry", !!pending,
                        "redirect_count", request_.navigation_redirect_chain.size());
    return false;
  }
  if (!pending->GetURL().EqualsIgnoringRef(url) &&
      !pending->GetURL().EqualsIgnoringRef(request_.url)) {
    TRACE_EVENT_INSTANT("navigation", "SandiumDeAmp.PendingEntryFromRedirectChain",
                        "redirect_count", request_.navigation_redirect_chain.size());
  }
  // Any canonical redirect we initiate carries this transition; do not chain it.
  if ((pending->GetTransitionType() & ui::PAGE_TRANSITION_CLIENT_REDIRECT) != 0)
    return false;
  pending_entry_id_ = pending->GetUniqueID();
  response_url_ = url;
  *defer = true;
  return true;
}

Handler::Action Handler::OnBodyUpdated(const std::string& body, bool complete) {
  auto read = ScanHead(body);
  if (!read.canonical) {
    return complete || read.done || body.size() >= (read.amp ? kAmpHeadLimit : kMarkerLimit)
               ? Action::kComplete : Action::kContinue;
  }
  std::string_view href = *read.canonical;
  if (href.size() > 4096 || std::ranges::any_of(href, [](unsigned char c) {
        return c <= 32 || c == 127 || c == '\\' || c == '&';
      }))
    return Action::kComplete;
  GURL target = response_url_.Resolve(href);
  if (!EligibleUrl(target) || !SamePublisherForAmp(response_url_, target) ||
      target.has_ref() || target.EqualsIgnoringRef(response_url_) ||
      target.EqualsIgnoringRef(request_.url) || target.EqualsIgnoringRef(request_.referrer) ||
      (std::ranges::find(request_.navigation_redirect_chain, target) != request_.navigation_redirect_chain.end()) ||
      (target.query() != response_url_.query() &&
       !(target.query().empty() && AmpQuery(response_url_.query()))))
    return Action::kComplete;
  if (response_url_.has_ref()) {
    GURL::Replacements replacements;
    replacements.SetRefStr(response_url_.ref());
    target = target.ReplaceComponents(replacements);
  }

  auto* contents = getter_.Run();
  if (!contents || !enabled_.Run(contents))
    return Action::kComplete;
  auto& controller = contents->GetController();
  auto* pending = controller.GetPendingEntry();
  if (!pending || pending->GetUniqueID() != pending_entry_id_ ||
      !MatchesPendingNavigation(pending->GetURL(), request_.url, response_url_,
                                request_.navigation_redirect_chain)) {
    TRACE_EVENT_INSTANT("navigation", "SandiumDeAmp.PendingEntryChanged");
    return Action::kComplete;
  }
  const bool renderer = request_.request_initiator.has_value();
  content::OpenURLParams params(
      target, content::Referrer::SanitizeForRequest(target, pending->GetReferrer()),
      contents->GetPrimaryMainFrame()->GetFrameTreeNodeId(),
      WindowOpenDisposition::kCurrentTab, ui::PAGE_TRANSITION_CLIENT_REDIRECT, renderer);
  params.initiator_origin = request_.request_initiator;
  params.user_gesture = request_.has_user_gesture;
  params.redirect_chain = request_.navigation_redirect_chain;
  if (!params.redirect_chain.empty()) params.redirect_chain.pop_back();

  auto* current = controller.GetLastCommittedEntry();
  const int current_id = current ? current->GetUniqueID() : 0;
  const bool queued = base::SequencedTaskRunner::GetCurrentDefault()->PostTask(
      FROM_HERE, base::BindOnce(
        [](base::WeakPtr<content::WebContents> wc, int entry_id, int committed_id,
           base::RepeatingCallback<bool(content::WebContents*)> enabled,
           content::OpenURLParams params) {
          if (!wc || !enabled.Run(wc.get())) return;
          auto& c = wc->GetController();
          auto* p = c.GetPendingEntry();
          auto* committed = c.GetLastCommittedEntry();
          if ((p && p->GetUniqueID() != entry_id) ||
              (committed ? committed->GetUniqueID() : 0) != committed_id) return;
          wc->OpenURL(params, /*navigation_handle_callback=*/{});
        }, contents->GetWeakPtr(), pending_entry_id_, current_id, enabled_, std::move(params)));
  if (queued) {
    TRACE_EVENT_INSTANT("navigation", "SandiumDeAmp.CanonicalQueued");
  }
  return queued ? Action::kCancel : Action::kComplete;
}
bool Handler::IsTransformer() const { return false; }
void Handler::Transform(std::string, base::OnceCallback<void(std::string)>) {
  NOTREACHED();
}
}  // namespace sandium_deamp
