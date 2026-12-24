#!/usr/bin/env python3
"""Exact held 1.78.2 critical module frontier experiment.
No CRX edits, no new script execution, no ad protection/readiness change.
Apply ONLY after exact late-awaited resource stage; native/Oppo QA required.
"""
from pathlib import Path
import argparse, hashlib, io, json, re, zipfile

CHROME = Path("chrome/browser/chrome_content_browser_client.cc")
PIN = Path("extensions/browser/raws_pinned_ubo.h")
PRE_SHA = "4623d250cfbd7a8e694e297cda3534c21982e0c0275dac5fe6dace8cf1fde10d"
POST_SHA = "870b015a31ef53316189ec581f70978a1d18dc9c3dd0a6ae732196a3fdabb76b"
PIN_SHA = "b3a286d2e47716a0420daeafa051f37b3eb33f42533734552b49cf226ddba5cc"
CRX_SHA = "c72ff916ad89b734a95c9b958306a2433c70456dacc0665036939904e7815590"
MANIFEST_SHA = "80b4be9b2a809cee03231baf427e6515b588187d9f0f01f776c8d6020441b89c"
HTML_SHA = "664e305400a632d3df64ed9ef8e4b6d2a4c60219352dcadd85e8e9c31dbd4ac1"
ROOT_SHA = "fed43e14dbc36d701c305e8b9ccf0dd502a63c9f5483b856d7a9abf9d77090da"
GRAPH_SHA = "f327ae79cd02c3ab60effe7cef3d330262d4a669fe38cdc3bc719b16a561a982"
GRAPH_FILES_SHA = "7a4d8c896e4a69b9abdebc16aacbc4d4bed5c5d9f51d314bf8318792d9dec77c"
GRAPH = """js/arglist-parser.js
js/assets.js
js/background.js
js/biditrie.js
js/broadcast.js
js/cachestorage.js
js/commands.js
js/console.js
js/contextmenu.js
js/cosmetic-filtering.js
js/dynamic-net-filtering.js
js/filtering-context.js
js/filtering-engines.js
js/hnswitches.js
js/hntrie.js
js/html-filtering.js
js/httpheader-filtering.js
js/i18n.js
js/jsonpath.js
js/logger.js
js/make-scriptlets.js
js/make-utils.js
js/messaging.js
js/mrucache.js
js/pagestore.js
js/publicsuffix.js
js/redirect-engine.js
js/redirect-resources.js
js/regex-analyzer.js
js/resources/abort-current-script.js
js/resources/attribute.js
js/resources/base.js
js/resources/cookie.js
js/resources/create-html.js
js/resources/href-sanitizer.js
js/resources/json-edit.js
js/resources/json-prune.js
js/resources/localstorage.js
js/resources/noeval.js
js/resources/object-prune.js
js/resources/parse-replace.js
js/resources/prevent-addeventlistener.js
js/resources/prevent-bab.js
js/resources/prevent-clipboard-write.js
js/resources/prevent-dialog.js
js/resources/prevent-fetch.js
js/resources/prevent-innerHTML.js
js/resources/prevent-navigation.js
js/resources/prevent-settimeout.js
js/resources/prevent-xhr.js
js/resources/proxy-apply.js
js/resources/replace-argument.js
js/resources/run-at.js
js/resources/safe-self.js
js/resources/scriptlets.js
js/resources/set-constant.js
js/resources/shared.js
js/resources/spoof-css.js
js/resources/stack-trace.js
js/resources/utils.js
js/resources/vod.js
js/reverselookup.js
js/s14e-serializer.js
js/safe-replace.js
js/scriptlet-filtering-core.js
js/scriptlet-filtering.js
js/start.js
js/static-ext-filtering-db.js
js/static-ext-filtering.js
js/static-filtering-io.js
js/static-filtering-parser.js
js/static-net-filtering.js
js/storage.js
js/tab.js
js/tasks.js
js/text-encode.js
js/text-utils.js
js/traffic.js
js/trusted-sites.js
js/trusted-tokens.js
js/ublock.js
js/uri-utils.js
js/url-net-filtering.js
js/urlskip.js
js/utils.js
js/vapi-background-ext.js
js/vapi-background.js
js/vapi-common.js
js/vapi-contexts.js
js/vapi-network.js
js/vapi-scripting.js
js/vapi-toolbar.js
js/webext.js
lib/csstree/css-tree.js
lib/punycode.js
lib/regexanalyzer/regex.js""".splitlines()
# Two direct root parents selected from exact #1959 compiled graph replay.
FRONTIER = (
    ('js/scriptlet-filtering.js', 'c5097231dfc8955f6a3f6a00a0f5913273ae5707edd116d759a055d3c1d8f556', 11638),
    ('js/messaging.js', '27b1a8f666dda05d4723ae03e8d3f59e53959d6c9684a72792f9adaa5d184b36', 62312),
)
ROOT_LINK = "</js/start.js>; rel=modulepreload; as=script"
LATE_LINKS = (
    "</js/scriptlet-begin.template.js>; rel=preload; as=fetch; crossorigin=anonymous",
    "</js/scriptlet.template.js>; rel=preload; as=fetch; crossorigin=anonymous",
    "</js/scriptlet-end.template.js>; rel=preload; as=fetch; crossorigin=anonymous",
    "</lib/publicsuffixlist/publicsuffixlist.js>; rel=modulepreload; as=script; crossorigin=anonymous",
)
FRONTIER_LINKS = tuple(f"</{p}>; rel=modulepreload; as=script" for p,_,_ in FRONTIER)
def need(x, why):
    if not x: raise ValueError(why)
def sha(x): return hashlib.sha256(x).hexdigest()
def path_ok(p):
    return re.fullmatch(r"(?:js|lib)/[A-Za-z0-9_./-]+\.js",p) is not None and all(x not in ("",".","..") for x in p.split("/"))
def header(late, frontier):
    return ", ".join((ROOT_LINK,) + (LATE_LINKS if late else ()) + (FRONTIER_LINKS if frontier else ()))
def validate_link(h,late,frontier):
    # Strict model of the exact comma-separated syntax consumed by M158
    # LinkHeaderSet, not a claim to have run Chromium's native parser.
    want=(ROOT_LINK,) + (LATE_LINKS if late else ()) + (FRONTIER_LINKS if frontier else ())
    need(h.isascii() and len(h.encode()) < 1024 and tuple(h.split(", ")) == want, "link grammar/order/size")
    parts=[]
    for s in h.split(", "):
        m=re.fullmatch(r"</([^<>]+)>; rel=(modulepreload|preload); as=(script|fetch)(; crossorigin=anonymous)?",s)
        need(m is not None and path_ok(m.group(1)), "unsafe link path")
        p=m.group(1);parts.append(p)
        need((m.group(2),m.group(3)) == (("preload","fetch") if p.endswith(".template.js") else ("modulepreload","script")),"unexpected destination")
    need(len(set(parts))==len(parts),"duplicate hints")
    for p,_,_ in FRONTIER:
        need((p in parts)==frontier,"frontier/rollback mismatch")
    return h
def verify_crx_bytes(raw):
    need(len(raw)==4450487 and sha(raw)==CRX_SHA, "wrong authenticated CRX")
    need(raw[:4]==b"Cr24" and int.from_bytes(raw[4:8],"little")==3, "wrong CRX envelope")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist()
        need(len(names)==791 and len(set(names))==791, "duplicate or wrong archive shape")
        m=z.read("manifest.json");manifest=json.loads(m)
        need(sha(m)==MANIFEST_SHA and manifest["version"]=="1.78.2"
             and manifest["manifest_version"]==2 and manifest["background"]=={"page":"background.html"}
             and manifest.get("content_security_policy")=="script-src 'self'; object-src 'self'", "manifest identity changed")
        need(sha(z.read("background.html"))==HTML_SHA and sha(z.read("js/start.js"))==ROOT_SHA,"background root changed")
        need(GRAPH==sorted(set(GRAPH)) and len(GRAPH)==96 and all(path_ok(x) for x in GRAPH)
             and sha(("\n".join(GRAPH)+"\n").encode())==GRAPH_SHA, "graph path pin drift")
        rows=[];total=0
        for p in GRAPH:
            b=z.read(p);rows.append(f"{p}\t{sha(b)}\t{len(b)}\n");total+=len(b)
        need(total==1816006 and sha("".join(rows).encode())==GRAPH_FILES_SHA,"graph file integrity drift")
        for p,h,n in FRONTIER:
            b=z.read(p);need(p in GRAPH and sha(b)==h and len(b)==n,"frontier member changed")
        need(sum(x[2] for x in FRONTIER)==73950,"unexpected preload byte budget")
        need(all(validate_link(header(l,f),l,f) for l in (False,True) for f in (False,True)), "link verification failed")
    return True

OLD_FEATURE = '''BASE_FEATURE(kSandiumPinnedUboLateAwaitPreload,
             base::FEATURE_ENABLED_BY_DEFAULT);'''
def cpp_lit(name, late, frontier):
    # Each header is compile-time literal; no dynamic URL, no extra header.
    parts=validate_link(header(late,frontier),late,frontier).split(", ")
    lines="\n".join('    "'+s+(', ' if i+1<len(parts) else '')+'"' for i,s in enumerate(parts))
    return f"constexpr char {name}[] =\n{lines};\nstatic_assert(sizeof({name}) <= 1024);"
NAMES = (
    ("kSandiumUboRootLink",False,False),
    ("kSandiumUboRootLateLinks",True,False),
    ("kSandiumUboRootFrontierLinks",False,True),
    ("kSandiumUboRootLateFrontierLinks",True,True),
)
NEW_FEATURE = OLD_FEATURE + '''
// A two-parent signed 1.78.2 dependency frontier, not the previous
// full-graph preload. No priority override or script evaluation.
BASE_FEATURE(kSandiumPinnedUboCriticalTwoParentPreload,
             base::FEATURE_ENABLED_BY_DEFAULT);
''' + "\n".join(cpp_lit(*p) for p in NAMES)
OLD_CTOR = '''  SandiumPinnedUboModulePreloadThrottle(const GURL& expected_url,
                                       bool late_await_preload)
      : expected_url_(expected_url), late_await_preload_(late_await_preload) {}'''
NEW_CTOR = '''  SandiumPinnedUboModulePreloadThrottle(const GURL& expected_url,
                                       bool late_await_preload,
                                       bool critical_frontier_preload)
      : expected_url_(expected_url),
        late_await_preload_(late_await_preload),
        critical_frontier_preload_(critical_frontier_preload) {}'''
OLD_BODY = '''    if (late_await_preload_) {
      response_head->headers->SetHeader(
          "Link", "</js/start.js>; rel=modulepreload; as=script, "
                  "</js/scriptlet-begin.template.js>; rel=preload; as=fetch; "
                  "crossorigin=anonymous, "
                  "</js/scriptlet.template.js>; rel=preload; as=fetch; "
                  "crossorigin=anonymous, "
                  "</js/scriptlet-end.template.js>; rel=preload; as=fetch; "
                  "crossorigin=anonymous, "
                  "</lib/publicsuffixlist/publicsuffixlist.js>; "
                  "rel=modulepreload; as=script; crossorigin=anonymous");
      if (ATrace_isEnabled()) {
        ATrace_beginSection("SandiumUbo.LateAwaitPreloadHeader");
        ATrace_endSection();
      }
    } else {
      response_head->headers->SetHeader(
          "Link", "</js/start.js>; rel=modulepreload; as=script");
    }'''
NEW_BODY = '''    const char* links =
        late_await_preload_
            ? (critical_frontier_preload_ ? kSandiumUboRootLateFrontierLinks
                                          : kSandiumUboRootLateLinks)
            : (critical_frontier_preload_ ? kSandiumUboRootFrontierLinks
                                          : kSandiumUboRootLink);
    response_head->headers->SetHeader("Link", links);
    if (late_await_preload_ && ATrace_isEnabled()) {
      ATrace_beginSection("SandiumUbo.LateAwaitPreloadHeader");
      ATrace_endSection();
    }
    if (critical_frontier_preload_ && ATrace_isEnabled()) {
      ATrace_beginSection("SandiumUbo.CriticalFrontierHeader.002");
      ATrace_endSection();
    }'''
OLD_FIELD = '''  const bool late_await_preload_;
  bool redirected_ = false;'''
NEW_FIELD = '''  const bool late_await_preload_;
  const bool critical_frontier_preload_;
  bool redirected_ = false;'''
OLD_RETURN = '''  return std::make_unique<SandiumPinnedUboModulePreloadThrottle>(
      request.url,
      extension->version().GetString() == extensions::raws_pinned_ubo::kVersion &&
          base::FeatureList::IsEnabled(kSandiumPinnedUboLateAwaitPreload));'''
NEW_RETURN = '''  const bool exact_current =
      extension->version().GetString() == extensions::raws_pinned_ubo::kVersion;
  return std::make_unique<SandiumPinnedUboModulePreloadThrottle>(
      request.url,
      exact_current &&
          base::FeatureList::IsEnabled(kSandiumPinnedUboLateAwaitPreload),
      exact_current &&
          base::FeatureList::IsEnabled(
              kSandiumPinnedUboCriticalTwoParentPreload));'''
EDITS=((OLD_FEATURE,NEW_FEATURE),(OLD_CTOR,NEW_CTOR),(OLD_BODY,NEW_BODY),(OLD_FIELD,NEW_FIELD),(OLD_RETURN,NEW_RETURN))
def transform(raw, verify_post=True):
    need(sha(raw)==PRE_SHA,"exact late-preload C++ preimage mismatch")
    out=raw
    for a,b in EDITS:
        a,b=a.encode(),b.encode()
        need(out.count(a)==1,"non-unique C++ preimage")
        out=out.replace(a,b,1)
    rev=out
    for a,b in reversed(EDITS):
        a,b=a.encode(),b.encode()
        need(rev.count(b)==1,"non-unique reverse proof")
        rev=rev.replace(b,a,1)
    need(rev==raw,"unexpected mutation outside reviewed source")
    need(out.count(b'response_head->headers->SetHeader("Link", links);')==1 and
         out.count(b'SandiumUbo.CriticalFrontierHeader.002')==1 and
         raw.count(b'response_head->headers->HasHeader("Link")')==out.count(b'response_head->headers->HasHeader("Link")')==1,
         "expected single-header and existing-header guard")
    if verify_post:need(sha(out)==POST_SHA,"exact candidate postimage mismatch")
    return out
def protected_path(root,rel):
    p=root/rel
    need(p.is_file() and not p.is_symlink() and p.resolve(strict=True).relative_to(root)==rel,"unexpected source path")
    return p
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--src",type=Path,required=True);ap.add_argument("--crx",type=Path,required=True);ap.add_argument("--check",action="store_true");a=ap.parse_args()
    need(a.crx.is_file() and not a.crx.is_symlink(),"wrong CRX path")
    verify_crx_bytes(a.crx.read_bytes());root=a.src.resolve(strict=True);p=protected_path(root,CHROME);pin=protected_path(root,PIN)
    need(sha(pin.read_bytes())==PIN_SHA,"pinned extension identity drift")
    out=transform(p.read_bytes())
    if not a.check: p.write_bytes(out)
    print("SANDIUM_UBO_CRITICAL_FRONTIER_SOURCE_REVIEWED="+sha(out),flush=True)
if __name__=="__main__":main()
