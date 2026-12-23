"""M158 protected uBlock startup overlap: one standard modulepreload for exact
signed pinned persistent background document's actual js/start.js script.
No signed CRX changes, no new execution, no gate/policy/CSP/content verifier change.
Scope browser-owned actual primary background WebContents, original normal profile.
Exact source anchors tolerate reviewed unrelated ChromeClient overlays; fail closed.
Feature rollback SandiumPinnedUboBackgroundModulePreload.
"""
from pathlib import Path
from hashlib import sha256
import argparse, json, zipfile

PATH='chrome/browser/chrome_content_browser_client.cc'
M158_SHA='235fbdbfe13d7ce2833017f67d6a899dda5b14131e38e5f7ab53d33958afcb4'
CRX_SHA='5f2c1669a1307f2f9dbac6ff1473dab1f014ddf44cb0a460084a3dd006878d14'
HTML_SHA='664e305400a632d3df64ed9ef8e4b6d2a4c60219352dcadd85e8e9c31dbd4ac1'
START_SHA='fed43e14dbc36d701c305e8b9ccf0dd502a63c9f5483b856d7a9abf9d77090da'
INCLUDE='''
#if BUILDFLAG(IS_ANDROID) && BUILDFLAG(ENABLE_EXTENSIONS_CORE)
#include <android/trace.h>
#include "extensions/browser/raws_pinned_ubo.h"
#include "extensions/browser/view_type_utils.h"
#include "extensions/common/mojom/manifest.mojom-shared.h"
#include "net/http/http_response_headers.h"
#include "services/network/public/mojom/url_response_head.mojom.h"
#endif
'''
# Added at a point AFTER Chrome's normal include list and before the function.
# The ordinary profile and extension includes already exist there.
CLASS='''#if BUILDFLAG(IS_ANDROID) && BUILDFLAG(ENABLE_EXTENSIONS_CORE)
namespace {

BASE_FEATURE(kSandiumPinnedUboBackgroundModulePreload,
             base::FEATURE_ENABLED_BY_DEFAULT);

// The exact reviewed uBO 1.78.0 CRX background.html has no import map, and its
// existing module script is js/start.js (module), following two classic scripts.
// Standard Link modulepreload fetches and compiles that SAME module in the
// document's module map early, without evaluating it. Normal CSP, origin,
// extension protocol and content verification remain exactly as shipped.
class SandiumPinnedUboModulePreloadThrottle final
    : public blink::URLLoaderThrottle {
 public:
  explicit SandiumPinnedUboModulePreloadThrottle(const GURL& expected_url)
      : expected_url_(expected_url) {}

  void WillRedirectRequest(
      net::RedirectInfo* redirect_info,
      const network::mojom::URLResponseHead& response_head,
      bool* defer,
      network::HttpRequestHeadersUpdateParams* headers_update_params) override {
    redirected_ = true;
  }

  void WillProcessResponse(const GURL& response_url,
                           network::mojom::URLResponseHead* response_head,
                           bool* defer) override {
    if (redirected_ || response_url != expected_url_ || !response_head ||
        !response_head->headers || response_head->mime_type != "text/html" ||
        response_head->headers->response_code() != 200 ||
        response_head->headers->HasHeader("Link")) {
      return;
    }
    // Relative URL is resolved against the already-verified extension root.
    // Never add any origins, credentials, scripts, or content bytes.
    response_head->headers->SetHeader(
        "Link", "</js/start.js>; rel=modulepreload; as=script");
    if (ATrace_isEnabled()) {
      ATrace_beginSection("SandiumUbo.ModulePreloadHeader");
      ATrace_endSection();
    }
  }

 private:
  const GURL expected_url_;
  bool redirected_ = false;
};

std::unique_ptr<blink::URLLoaderThrottle> MaybePinnedUboModulePreload(
    const network::ResourceRequest& request,
    Profile* profile,
    content::FrameTreeNodeId frame_tree_node_id,
    std::optional<int64_t> navigation_id) {
  if (!base::FeatureList::IsEnabled(kSandiumPinnedUboBackgroundModulePreload) ||
      !profile || !profile->IsRegularProfile() || profile->IsOffTheRecord() ||
      profile != profile->GetOriginalProfile() || profile->ShutdownStarted() ||
      !navigation_id || request.method != "GET" ||
      !request.is_outermost_main_frame ||
      request.destination != network::mojom::RequestDestination::kDocument ||
      !request.url.SchemeIs(extensions::kExtensionScheme) ||
      request.url.host() != extensions::raws_pinned_ubo::kExtensionId ||
      request.url.path() != "/background.html" || request.url.has_query() ||
      request.url.has_ref()) {
    return nullptr;
  }
  auto* contents = content::WebContents::FromFrameTreeNodeId(frame_tree_node_id);
  if (!contents || contents->GetBrowserContext() != profile ||
      !contents->GetPrimaryMainFrame() ||
      contents->GetPrimaryMainFrame()->GetFrameTreeNodeId() != frame_tree_node_id ||
      extensions::GetViewType(contents) !=
          extensions::mojom::ViewType::kExtensionBackgroundPage ||
      (request.request_initiator &&
       !request.request_initiator->IsSameOriginWith(url::Origin::Create(request.url)))) {
    return nullptr;
  }
  const auto* registry = extensions::ExtensionRegistry::Get(profile);
  const auto* extension = registry ? registry->enabled_extensions().GetByID(
      extensions::raws_pinned_ubo::kExtensionId) : nullptr;
  if (!extension || !registry->ready_extensions().Contains(extension->id()) ||
      !extension->is_extension() || extension->manifest_version() != 2 ||
      extension->version().GetString() != extensions::raws_pinned_ubo::kVersion ||
      extension->public_key() != extensions::raws_pinned_ubo::kSigningPublicKey ||
      !extensions::BackgroundInfo::HasPersistentBackgroundPage(extension) ||
      extensions::BackgroundInfo::GetBackgroundURL(extension) != request.url ||
      !(extension->location() == extensions::mojom::ManifestLocation::kInternal ||
        (extension->location() == extensions::mojom::ManifestLocation::kExternalPref &&
         extension->was_installed_by_default()))) {
    return nullptr;
  }
  return std::make_unique<SandiumPinnedUboModulePreloadThrottle>(request.url);
}

}  // namespace
#endif

'''
ANCHOR='''std::vector<std::unique_ptr<blink::URLLoaderThrottle>>
ChromeContentBrowserClient::CreateURLLoaderThrottles('''
ENTRY='''  DCHECK(browser_context);
  Profile* profile = Profile::FromBrowserContext(browser_context);
  DCHECK(profile);
'''
HOOK='''
#if BUILDFLAG(IS_ANDROID) && BUILDFLAG(ENABLE_EXTENSIONS_CORE)
  if (auto sandium_ubo_preload = MaybePinnedUboModulePreload(
          request, profile, frame_tree_node_id, navigation_id)) {
    result.push_back(std::move(sandium_ubo_preload));
  }
#endif
'''

def once(s,a,b):
    if s.count(a)!=1: raise ValueError('bad source anchor '+a[:100])
    return s.replace(a,b,1)

def transform(raw):
    s=raw.decode('utf-8')
    if 'SandiumPinnedUboModulePreloadThrottle' in s: raise ValueError('already staged')
    for expected in ('#include "build/build_config.h"', '#include "extensions/browser/extension_registry.h"', '#include "extensions/common/manifest_handlers/background_info.h"', '#include "third_party/blink/public/common/loader/url_loader_throttle.h"'):
        if expected not in s: raise ValueError('required source include missing '+expected)
    # Put new includes at the end of the include group, before code. Ensure not
    # introducing duplicate includes if another reviewed stage already used them.
    # Build flags have their definitions near the start; ext buildflags is also
    # already defined in the normal include sequence. Insert after grouped
    # extensions include block; use anchored line BEFORE unrelated declarations.
    inc_anchor='#include "build/build_config.h"\n'
    inc=INCLUDE
    # ENABLE_EXTENSIONS_CORE is defined in extensions/buildflags/buildflags.h;
    # include the additional guarded group after that exact existing header.
    inc_anchor='#include "extensions/buildflags/buildflags.h"\n'
    if s.count(inc_anchor)!=1: raise ValueError('extension flag include unknown')
    filtered=[]
    for line in inc.splitlines(keepends=True):
        if line.startswith('#include') and line.strip() in s: continue
        filtered.append(line)
    inc=''.join(filtered)
    s=once(s,inc_anchor,inc_anchor+inc)
    s=once(s,ANCHOR,CLASS+ANCHOR)
    start=s.index(ANCHOR);end=s.index('ChromeContentBrowserClient::CreateURLLoaderThrottlesForKeepAlive(',start)
    block=s[start:end]
    # Ensure exact M158 signature and browser-owned navigation identity are present.
    if 'const network::ResourceRequest& request,' not in block or 'content::FrameTreeNodeId frame_tree_node_id,' not in block or 'std::optional<int64_t> navigation_id)' not in block:
        raise ValueError('CreateURLLoaderThrottles signature changed')
    s=s[:start]+once(block,ENTRY,ENTRY+HOOK)+s[end:]
    # Exact reverse-diff proves no unrelated fields/source modified.
    reversed_s=once(s,CLASS,'');reversed_s=once(reversed_s,inc_anchor+inc,inc_anchor);reversed_s=once(reversed_s,ENTRY+HOOK,ENTRY)
    assert reversed_s.encode('utf-8')==raw
    return s.encode('utf-8')

def verify_crx(p):
    data=p.read_bytes()
    assert len(data)==4437751 and sha256(data).hexdigest()==CRX_SHA
    with zipfile.ZipFile(p) as z:
        m=json.loads(z.read('manifest.json'))
        assert m['version']=='1.78.0' and m['manifest_version']==2
        assert m['background']['page']=='background.html' and m['background'].get('persistent',True)
        html=z.read('background.html');start=z.read('js/start.js')
        assert sha256(html).hexdigest()==HTML_SHA and sha256(start).hexdigest()==START_SHA
        assert html.count(b'<script src="js/start.js" type="module"></script>')==1
        assert b'importmap' not in html and b'<link' not in html
        assert html.index(b'lib/lz4/lz4-block-codec-any.js') < html.index(b'js/vapi.js') < html.index(b'js/start.js')
    print('Exact reviewed CRX/background document/module digests verified',CRX_SHA)

def selftest():
    defaults=dict(feature=True,regular=True,otr=False,original=True,shutdown=False,navigation=True,get=True,outer=True,document=True,scheme=True,host=True,path=True,query=False,ref=False,contents=True,same_context=True,main=True,bg=True,same_initiator=True,enabled=True,ready=True,ext=True,mv2=True,version=True,key=True,persistent=True,background_url=True,internal=True,default_external=False,redirect=False,same_response=True,headers=True,html=True,status=200,existing_link=False)
    def allowed(**kw):
        x={**defaults,**kw}
        positives=('feature','regular','original','navigation','get','outer','document','scheme','host','path','contents','same_context','main','bg','same_initiator','enabled','ready','ext','mv2','version','key','persistent','background_url','same_response','headers','html')
        negatives=('otr','shutdown','query','ref','redirect','existing_link')
        return all(x[k] for k in positives) and not any(x[k] for k in negatives) and (x['internal'] or x['default_external']) and x['status']==200
    assert allowed() and allowed(internal=False,default_external=True)
    for k,v in defaults.items():
        if k in ('internal','default_external','status'):continue
        assert not allowed(**{k:not v}),k
    assert not allowed(internal=False) and not allowed(status=304) and not allowed(status=500)
    print('36 modeled guard/response cases, including redirect/existing Link negatives: PASS; native/device verification still required')

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('root',type=Path);a.add_argument('--self-test',action='store_true');a.add_argument('--crx',type=Path);opts=a.parse_args()
    src=opts.root/('m158__'+PATH.replace('/','__')) if opts.self_test else opts.root/PATH
    if src.is_symlink() or not src.is_file(): raise ValueError('unexpected source file')
    raw=src.read_bytes();post=transform(raw)
    if opts.self_test:
        if not opts.crx: raise ValueError('exact signed CRX required for self test')
        verify_crx(opts.crx);selftest()
        try:transform(raw.replace(ANCHOR.encode(),b'changed'))
        except ValueError:pass
        else:raise AssertionError('wrong anchor accepted')
        print('source pre/post',sha256(raw).hexdigest(),sha256(post).hexdigest())
    else:
        src.write_bytes(post);print('SANDIUM_PINNED_UBO_MODULEPRELOAD',sha256(raw).hexdigest(),sha256(post).hexdigest())
