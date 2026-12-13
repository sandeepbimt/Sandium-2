"""Add an early rule-based path to the existing De-AMP setting."""
from pathlib import Path
import sys

CLIENT = Path('chrome/browser/chrome_content_browser_client.cc')
THROTTLE = r'''
#if BUILDFLAG(IS_ANDROID)
namespace {

// Extend with replay-verified publisher URL shapes only. The document-side
// De-AMP handler remains the fallback when no safe URL-only rule matches.
struct SandiumPreCommitDeAmpRule {
  std::string_view publisher;
  std::string_view article_prefix;
  std::string_view exact_variant_query;
};

constexpr SandiumPreCommitDeAmpRule kSandiumPreCommitDeAmpRules[] = {
    {"www.cricinfo.com", "/story/", "platform=amp"},
};

GURL SandiumPreCommitDeAmpTarget(const GURL& url) {
  if (!url.SchemeIs("https") || url.has_port() || url.has_username() ||
      url.has_password()) {
    return GURL();
  }
  for (const auto& rule : kSandiumPreCommitDeAmpRules) {
    if (url.query() == rule.exact_variant_query &&
        url.host() == rule.publisher &&
        url.path().starts_with(rule.article_prefix) &&
        url.path().size() > rule.article_prefix.size()) {
      GURL::Replacements replacement;
      replacement.ClearQuery();
      return url.ReplaceComponents(replacement);
    }
  }
  return GURL();
}

class SandiumPreCommitDeAmpThrottle final : public blink::URLLoaderThrottle {
 public:
  // A known publisher variant can be converted before requesting its AMP
  // document. Chromium turns this same-origin GET into an internal redirect.
  explicit SandiumPreCommitDeAmpThrottle(GURL direct_target)
      : direct_target_(std::move(direct_target)) {}

  void WillStartRequest(network::ResourceRequest* request, bool*) override {
    if (direct_target_.is_valid()) {
      request->url = std::move(direct_target_);
      saw_redirect_ = true;
    }
  }

  void WillRedirectRequest(
      net::RedirectInfo* redirect_info,
      const network::mojom::URLResponseHead&,
      bool*,
      network::HttpRequestHeadersUpdateParams*) override {
    if (saw_redirect_) {
      return;
    }
    saw_redirect_ = true;
    if (redirect_info->status_code != 302 ||
        redirect_info->new_method != "GET") {
      return;
    }
    GURL target = SandiumPreCommitDeAmpTarget(redirect_info->new_url);
    if (target.is_valid()) {
      redirect_info->new_url = std::move(target);
    }
  }

 private:
  GURL direct_target_;
  bool saw_redirect_ = false;
};

}  // namespace
#endif

'''
INSTALL = r'''#if BUILDFLAG(IS_ANDROID)
  if (navigation_id && request.is_outermost_main_frame &&
      request.destination == network::mojom::RequestDestination::kDocument &&
      request.method == "GET") {
    const GURL& url = request.url;
    const bool google_goto =
        url.SchemeIs("https") && url.host() == "www.google.com" &&
        !url.has_port() && !url.has_username() && !url.has_password() &&
        url.path() == "/goto";
    GURL direct_target;
    if (!google_goto && url.has_query()) {
      direct_target = SandiumPreCommitDeAmpTarget(url);
    }
    if ((google_goto || direct_target.is_valid()) &&
        profile->GetPrefs()->GetBoolean(
            sandium::adblock_native::kRawSGoogleDeAmpPref)) {
      result.push_back(std::make_unique<SandiumPreCommitDeAmpThrottle>(
          std::move(direct_target)));
    }
  }
#endif

'''

def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f'Unexpected Cricinfo replay anchor: {old!r}')
    return text.replace(old, new, 1)

def stage(root):
    client = root / CLIENT
    text = client.read_text(encoding='utf-8')
    anchor = '#include "services/network/public/cpp/resource_request.h"'
    text = replace_once(text, anchor, '#include "net/url_request/redirect_info.h"\n' + anchor)
    anchor = ('std::vector<std::unique_ptr<blink::URLLoaderThrottle>>\n'
              'ChromeContentBrowserClient::CreateURLLoaderThrottles(')
    text = replace_once(text, anchor, THROTTLE + anchor)
    start = text.index(anchor)
    end = text.index('ChromeContentBrowserClient::CreateURLLoaderThrottlesForKeepAlive(', start)
    marker = '  ChromeNavigationUIData* chrome_navigation_ui_data =\n'
    text = text[:start] + replace_once(text[start:end], marker, INSTALL + marker) + text[end:]
    client.write_text(text, encoding='utf-8')
    print('SANDIUM_PRECOMMIT_DEAMP_STAGED', flush=True)

if __name__ == '__main__':
    stage(Path(sys.argv[1]))
