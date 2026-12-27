#!/usr/bin/env python3
"""C85 candidate: regular Google Search GET network UA only, guarded De-AMP pref.

Never set WebContents, renderer, global network or extension UA state; redirect
headers are re-evaluated after stock regeneration. Accepted alternate identity
is intentionally wire-only and therefore not equivalent to CDP JS emulation.
"""
from pathlib import Path
import argparse, hashlib, json, tempfile

PRE = {
    "content/browser/renderer_host/navigation_request.cc": "ad2c65d941fc0df1d742ec1b91db9e09c9dee36f098319e0ce870a5dcfd2ea23",
    "content/browser/renderer_host/navigation_request.h": "aaceba61fa85cff430a4a872ae66ad99dba389ad90f617b70876f5750f172640",
    "content/browser/client_hints/client_hints.cc": "75cc721c03e71eae36aac609d138dcaa4444544fe1ed8929ce42e971714000cf",
    "content/public/browser/content_browser_client.h": "16ebb69cb8df708614302e8c2d3a1d134f1e0db50ae9217d8bacc651185f05af",
    "chrome/browser/chrome_content_browser_client.h": "c4d7b5023942127bbbf9ab19e82a18c16dc9827d547a84e569b814ef33e04bb9",
    "chrome/browser/chrome_content_browser_client.cc": "870b015a31ef53316189ec581f70978a1d18dc9c3dd0a6ae732196a3fdabb76b",
    "content/public/browser/content_browser_client.cc": "4872bcd769c1bb791f55864ac51d447d07b120f98aa90972804581275b1fd7ac"
}
# Exact generated postimages reconstructed from pinned baseline/stage genealogy.
POST = {
    "content/public/browser/content_browser_client.h": "1e82683c7105406a763c705c81bfd69102f98cdd8c13bab338f9cb5f4ac650d1",
    "chrome/browser/chrome_content_browser_client.h": "9b34ead5fa73bf0130cb544819c4bc7c2bdaad7a5825d0fb21c45c9ccdbacd2a",
    "chrome/browser/chrome_content_browser_client.cc": "ac2d95793d2c57918794a2a2eb4f6ae660c7aa9e34c6e980798717cf8900aef1",
    "content/browser/renderer_host/navigation_request.h": "272b526e1f622e4c3cc06eb2ea3541d52f2557845c622bbce6c94769c5cfde4a",
    "content/browser/renderer_host/navigation_request.cc": "1cc4705334a62234112a50428ae3180a5a4a56db1bbdcd1926539e02e13bf481",
    "content/browser/client_hints/client_hints.cc": "e55c0a849614c4c4877105e87535ce0938e4c149f003bf2272cf41d6baf1cc59",
    "content/public/browser/content_browser_client.cc": "673966a49fef2d626e04acbd5f7490016a6bc55c3fe6f4ae2fbf1916a64489bd"
}
EDITS = {
    "content/public/browser/content_browser_client.h": [
        [
            "  virtual std::string GetUserAgent();\n",
            "  virtual std::string GetUserAgent();\n\n  // Optional navigation-owned wire User-Agent; never a renderer override.\n  virtual std::string GetSandiumSearchWireUserAgent(\n      WebContents*, const GURL&);\n"
        ]
    ],
    "chrome/browser/chrome_content_browser_client.h": [
        [
            "  std::string GetUserAgent() override;\n",
            "  std::string GetUserAgent() override;\n  std::string GetSandiumSearchWireUserAgent(\n      content::WebContents* contents, const GURL& url) override;\n"
        ]
    ],
    "chrome/browser/chrome_content_browser_client.cc": [
        [
            "std::string ChromeContentBrowserClient::GetUserAgent() {\n  return embedder_support::GetUserAgent();\n}\n",
            "std::string ChromeContentBrowserClient::GetUserAgent() {\n  return embedder_support::GetUserAgent();\n}\n\nstd::string ChromeContentBrowserClient::GetSandiumSearchWireUserAgent(\n    content::WebContents* contents, const GURL& url) {\n#if BUILDFLAG(IS_ANDROID)\n  // Only ordinary Google text search in a regular Sandium tab.\n  if (embedder_support::GetUserAgentFromCommandLine().has_value() ||\n      !contents || !TabAndroid::FromWebContents(contents) ||\n      !contents->GetDelegate() || !url.SchemeIs(\"https\") ||\n      url.host() != \"www.google.com\" || url.path() != \"/search\" ||\n      url.has_username() || url.has_password() || url.has_port() ||\n      url.has_ref()) {\n    return std::string();\n  }\n  auto* delegate = static_cast<android::TabWebContentsDelegateAndroid*>(\n      contents->GetDelegate());\n  if (delegate->IsCustomTab())\n    return std::string();\n  auto* profile = Profile::FromBrowserContext(contents->GetBrowserContext());\n  if (profile->IsOffTheRecord() ||\n      !profile->GetPrefs()->GetBoolean(\n          sandium::adblock_native::kRawSGoogleDeAmpPref)) {\n    return std::string();\n  }\n  std::string query;\n  if (!net::GetValueForKeyInQuery(url, \"q\", &query) || query.empty() ||\n      net::GetValueForKeyInQuery(url, \"tbm\", nullptr) ||\n      net::GetValueForKeyInQuery(url, \"udm\", nullptr) ||\n      net::GetValueForKeyInQuery(url, \"kgmid\", nullptr) ||\n      net::GetValueForKeyInQuery(url, \"ibp\", nullptr)) {\n    return std::string();\n  }\n  // Exact Firefox Android wire UA used in the #1998 controlled A/B.\n  return \"Mozilla/5.0 (Android 17; Mobile; rv:164.0) Gecko/164.0 Firefox/164.0\";\n#else\n  return std::string();\n#endif\n}\n"
        ]
    ],
    "content/browser/renderer_host/navigation_request.h": [
        [
            "  bool is_overriding_user_agent() const {\n    return commit_params_->is_overriding_user_agent;\n  }\n",
            "  bool is_overriding_user_agent() const {\n    return commit_params_->is_overriding_user_agent;\n  }\n\n  bool IsSandiumSearchWireUaActiveForClientHints(\n      const url::Origin& origin) const;\n"
        ],
        [
            "  std::string GetUserAgentOverride();\n",
            "  std::string GetUserAgentOverride();\n\n  void ApplySandiumSearchWireUserAgent(net::HttpRequestHeaders* headers);\n"
        ],
        [
            "  bool devtools_user_agent_override_ = false;\n",
            "  bool devtools_user_agent_override_ = false;\n  bool sandium_search_wire_ua_active_ = false;\n"
        ]
    ],
    "content/browser/renderer_host/navigation_request.cc": [
        [
            "    headers.MergeFrom(headers_update_params_.modified_headers);\n    headers_update_params_.Clear();\n    begin_params_->headers = headers.ToString();\n",
            "    headers.MergeFrom(headers_update_params_.modified_headers);\n    headers_update_params_.Clear();\n    ApplySandiumSearchWireUserAgent(&headers);\n    begin_params_->headers = headers.ToString();\n"
        ],
        [
            "  // Removes all Client Hints from the request, that were passed on from the\n  // previous one.\n",
            "  // Rebuild destination metadata under stock policy first. Even a\n  // same-origin redirect to a different Google path does not inherit it.\n  const bool had_sandium_search_wire_ua = sandium_search_wire_ua_active_;\n  sandium_search_wire_ua_active_ = false;\n  if (had_sandium_search_wire_ua) {\n    // Remove the navigation-owned hardware capability before every hop.\n    // An eligible destination may re-establish it after stock header rebuild.\n    headers_update_params.removed_headers.push_back(\"X-Search-Subdivision\");\n  }\n\n  // Removes all Client Hints from the request, that were passed on from the\n  // previous one.\n"
        ],
        [
            "  loader_->FollowRedirect(std::move(headers_update_params));\n",
            "  // Cover the no-client-hints-delegate case too before following a redirect.\n  if (had_sandium_search_wire_ua &&\n      !headers_update_params.modified_headers.HasHeader(\n          net::HttpRequestHeaders::kUserAgent)) {\n    headers_update_params.modified_headers.SetHeader(\n        net::HttpRequestHeaders::kUserAgent,\n        ComputeUserAgentValue(GetUserAgentOverride()));\n  }\n  ApplySandiumSearchWireUserAgent(&headers_update_params.modified_headers);\n  loader_->FollowRedirect(std::move(headers_update_params));\n"
        ],
        [
            "std::string NavigationRequest::GetUserAgentOverride() {\n",
            "bool NavigationRequest::IsSandiumSearchWireUaActiveForClientHints(\n    const url::Origin& origin) const {\n  return sandium_search_wire_ua_active_ &&\n         url::Origin::Create(common_params_->url).IsSameOriginWith(origin);\n}\n\nvoid NavigationRequest::ApplySandiumSearchWireUserAgent(\n    net::HttpRequestHeaders* headers) {\n  sandium_search_wire_ua_active_ = false;\n#if BUILDFLAG(IS_ANDROID)\n  if (!IsInPrimaryMainFrame() || IsSameDocument() || IsPageActivation() ||\n      common_params_->method != \"GET\" || is_overriding_user_agent() ||\n      devtools_user_agent_override_ || !GetWebContents()) {\n    return;\n  }\n  auto* browser = GetContentClient()->browser();\n  // Do not replace an explicit caller-supplied capability or UA.\n  if (headers->HasHeader(\"X-Search-Subdivision\") ||\n      headers->GetHeader(net::HttpRequestHeaders::kUserAgent).value_or(\"\") !=\n          browser->GetUserAgent()) {\n    return;\n  }\n  const std::string user_agent = browser->GetSandiumSearchWireUserAgent(\n      GetWebContents(), common_params_->url);\n  if (user_agent.empty())\n    return;\n  headers->SetHeader(net::HttpRequestHeaders::kUserAgent, user_agent);\n  // Mozilla computes this one-bit device capability from integer MiB,\n  // with a strict > 1024 threshold. Send only the actual capability, not\n  // memory size, and only from this already-authorized Search navigation.\n  headers->SetHeader(\n      \"X-Search-Subdivision\",\n      base::SysInfo::AmountOfTotalPhysicalMemory().InMiB() > 1024 ? \"1\" : \"0\");\n  for (const auto& item : network::GetClientHintToNameMap()) {\n    if (base::StartsWith(item.second, \"Sec-CH-UA\",\n                         base::CompareCase::INSENSITIVE_ASCII)) {\n      headers->RemoveHeader(item.second);\n    }\n  }\n  sandium_search_wire_ua_active_ = true;\n  TRACE_EVENT_INSTANT(\"navigation\", \"SandiumSearchWireUA.Applied\");\n#endif\n}\n\nstd::string NavigationRequest::GetUserAgentOverride() {\n"
        ]
    ],
    "content/browser/client_hints/client_hints.cc": [
        [
            "#include \"content/browser/client_hints/client_hints.h\"\n",
            "#include \"content/browser/client_hints/client_hints.h\"\n#include \"content/browser/renderer_host/navigation_request.h\"\n"
        ],
        [
            "  AddRequestClientHintsHeaders(\n      origin, headers, context, delegate, is_ua_override_on, frame_tree_node,\n      container_policy, /*ftn_for_devtools_override=*/frame_tree_node);\n}\n",
            "  AddRequestClientHintsHeaders(\n      origin, headers, context, delegate, is_ua_override_on, frame_tree_node,\n      container_policy, /*ftn_for_devtools_override=*/frame_tree_node);\n  // ALPS Accept-CH and Critical-CH restart paths call this same function.\n  if (auto* navigation = frame_tree_node->navigation_request();\n      navigation &&\n      navigation->IsSandiumSearchWireUaActiveForClientHints(origin)) {\n    for (const auto& item : network::GetClientHintToNameMap()) {\n      if (base::StartsWith(item.second, \"Sec-CH-UA\",\n                           base::CompareCase::INSENSITIVE_ASCII)) {\n        headers->RemoveHeader(item.second);\n      }\n    }\n  }\n}\n"
        ]
    ],
    "content/public/browser/content_browser_client.cc": [
        [
            "std::string ContentBrowserClient::GetUserAgent() {\n  return std::string();\n}\n",
            "std::string ContentBrowserClient::GetUserAgent() {\n  return std::string();\n}\n\nstd::string ContentBrowserClient::GetSandiumSearchWireUserAgent(\n    WebContents*, const GURL&) {\n  return std::string();\n}\n"
        ]
    ]
}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def rewrite(path, raw):
    if sha(raw) != PRE[path]:
        raise ValueError("Exact prior source pin drift: " + path)
    out=raw
    for old,new in EDITS[path]:
        old,new=old.encode(),new.encode()
        if out.count(old)!=1:
            raise ValueError("Exact UA anchor drift: "+path)
        out=out.replace(old,new,1)
    if path in POST and sha(out)!=POST[path]:
        raise ValueError("Exact known post pin drift: "+path)
    return out

def undo(path, raw):
    out=raw
    for old,new in reversed(EDITS[path]):
        old,new=old.encode(),new.encode()
        if out.count(new)!=1:
            raise ValueError("Exact UA inverse anchor drift: "+path)
        out=out.replace(new,old,1)
    if sha(out)!=PRE[path] or rewrite(path,out)!=raw:
        raise ValueError("Exact prior source could not be reconstructed: "+path)
    return out

def source_path(root,name):
    p=root/name
    if not p.is_file() or any(x.is_symlink() for x in (p,*p.parents)
                              if x!=root and x.is_relative_to(root)):
        raise ValueError("Unexpected exact source path: "+name)
    return p

def stage(root, check=False, verify=False):
    root=root.resolve(strict=True)
    plans={}
    for name in PRE:
        p=source_path(root,name)
        raw=p.read_bytes()
        if verify:
            orig=undo(name,raw)
            plans[name]=(p,orig,raw)
        else:
            out=rewrite(name,raw)
            if undo(name,out)!=raw:
                raise ValueError("Exact source roundtrip failed: "+name)
            plans[name]=(p,raw,out)
    if not check and not verify:
        for name,(p,raw,out) in plans.items():
            if p.read_bytes()!=raw:
                raise ValueError("Source changed while applying: "+name)
            with tempfile.NamedTemporaryFile(dir=p.parent,prefix=".sandium-search-ua-",delete=False) as f:
                temp=Path(f.name); f.write(out)
            try:
                temp.replace(p)
            finally:
                temp.unlink(missing_ok=True)
            if undo(name,p.read_bytes())!=raw:
                raise ValueError("Written source inverse mismatch: "+name)
    receipt={name:{"pre_sha256":sha(raw),"post_sha256":sha(out)}
             for name,(_,raw,out) in plans.items()}
    print(json.dumps(receipt,sort_keys=True),flush=True)
    return receipt

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    group=p.add_mutually_exclusive_group()
    group.add_argument("--check",action="store_true")
    group.add_argument("--verify",action="store_true")
    a=p.parse_args()
    stage(a.root,a.check,a.verify)
