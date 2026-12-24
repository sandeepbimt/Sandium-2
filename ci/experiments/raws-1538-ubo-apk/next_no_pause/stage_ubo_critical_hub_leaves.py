#!/usr/bin/env python3
# Exact signed #1961 uBO 1.78.2 critical dependency frontier addendum.
# No CRX changes, early execution, priority override, protection/gate changes.
# Existing two-parent header is preserved when new feature is disabled.
from pathlib import Path
import argparse, hashlib, io, runpy, zipfile
PRE_SHA="870b015a31ef53316189ec581f70978a1d18dc9c3dd0a6ae732196a3fdabb76b"
POST_SHA="b40bf864c9ae4e8f815c949fdab99566da4cb4b1438fc82fb9bb2ac582e1bbbf"
PARENT_STAGE_SHA="28edcdaf31fcca73289838a54a1b5619e1761e96e71533fb639d3d199aead0c9"
EXTRA=(
    ("js/resources/scriptlets.js", "64a78f0ba08d9aba641e77e67e8dfea6b7031b69097c14042ae51ca4b676c0ee", 74035),
    ("js/resources/parse-replace.js", "fca20f23d68dfc906a02838330e26d1123dce48fcdaa086b37dba5c0d5b38e57", 1935),
    ("js/resources/shared.js", "26b04fa095d81230f46ac90addf6810a01bbf096f06afd14304dfbb9001995e2", 1448),
)
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,why):
    if not ok: raise ValueError(why)
def parent():
    p=Path(__file__).resolve().with_name("stage_ubo_critical_two_parent.py")
    need(p.is_file() and not p.is_symlink() and sha(p.read_bytes())==PARENT_STAGE_SHA,"wrong prior two-parent stage")
    return runpy.run_path(str(p))
def header(p,late,frontier,extra):
    need(not extra or frontier,"extra requires exact current prior frontier")
    h=p["header"](late,frontier)
    if extra:h += ", " + ", ".join(f"</{name}>; rel=modulepreload; as=script" for name,_,_ in EXTRA)
    want=p["header"](late,frontier).split(", ")+([f"</{name}>; rel=modulepreload; as=script" for name,_,_ in EXTRA] if extra else [])
    parts=h.split(", ")
    need(h.isascii() and len(h.encode())<1024 and parts==want and len(set(parts))==len(parts),"header grammar, size, or duplicates")
    names=[x[2:x.index(">")] for x in parts]
    need(len(names)==len(set(names)),"duplicate module path")
    need(all(p["path_ok"](name) for name in names),"unsafe path")
    return h
def verify_crx_bytes(raw,p):
    need(p["verify_crx_bytes"](raw),"prior exact CRX verification")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for name,digest,size in EXTRA:
            b=z.read(name);need(name in p["GRAPH"] and sha(b)==digest and len(b)==size,"wrong signed frontier member")
        need(sum(r[2] for r in EXTRA)==77418 and sum(r[2] for r in p["FRONTIER"]+EXTRA)==151368,"frontier byte budget")
        need(len(set(r[0] for r in p["FRONTIER"]+EXTRA))==5,"duplicate frontier")
        need(all(header(p,l,f,e) for l in (False,True) for f,e in ((False,False),(True,False),(True,True))),"header verification")
    return True
def cpp_lit(name,h):
    parts=h.split(", ")
    lines="\n".join('    "'+s+(', ' if i+1<len(parts) else '')+'"' for i,s in enumerate(parts))
    return f"constexpr char {name}[] =\n{lines};\nstatic_assert(sizeof({name}) <= 1024);"
def edits(p):
    anchor="""BASE_FEATURE(kSandiumPinnedUboCriticalTwoParentPreload,
             base::FEATURE_ENABLED_BY_DEFAULT);"""
    extra_feature=anchor+"""
// Bounded critical-tail overlap for exact signed 1.78.2 only. Its disabled state
// preserves the original two-parent header, not an unprotected navigation.
BASE_FEATURE(kSandiumPinnedUboCriticalHubLeavesPreload,
             base::FEATURE_ENABLED_BY_DEFAULT);
"""+"\n".join((cpp_lit("kSandiumUboRootFiveFrontierLinks",header(p,False,True,True)),cpp_lit("kSandiumUboRootLateFiveFrontierLinks",header(p,True,True,True))))
    old_ctor=p["NEW_CTOR"];new_ctor="""  SandiumPinnedUboModulePreloadThrottle(const GURL& expected_url,
                                       bool late_await_preload,
                                       bool critical_frontier_preload,
                                       bool critical_hub_leaves_preload)
      : expected_url_(expected_url),
        late_await_preload_(late_await_preload),
        critical_frontier_preload_(critical_frontier_preload),
        critical_hub_leaves_preload_(critical_frontier_preload &&
                                      critical_hub_leaves_preload) {}"""
    old_body=p["NEW_BODY"];new_body="""    const char* links =
        critical_hub_leaves_preload_
            ? (late_await_preload_ ? kSandiumUboRootLateFiveFrontierLinks
                                   : kSandiumUboRootFiveFrontierLinks)
            : (late_await_preload_
                   ? (critical_frontier_preload_ ? kSandiumUboRootLateFrontierLinks
                                                 : kSandiumUboRootLateLinks)
                   : (critical_frontier_preload_ ? kSandiumUboRootFrontierLinks
                                                 : kSandiumUboRootLink));
    response_head->headers->SetHeader("Link", links);
    if (late_await_preload_ && ATrace_isEnabled()) {
      ATrace_beginSection("SandiumUbo.LateAwaitPreloadHeader");
      ATrace_endSection();
    }
    if (critical_frontier_preload_ && ATrace_isEnabled()) {
      ATrace_beginSection("SandiumUbo.CriticalFrontierHeader.002");
      ATrace_endSection();
    }
    if (critical_hub_leaves_preload_ && ATrace_isEnabled()) {
      ATrace_beginSection("SandiumUbo.CriticalFrontierHeader.005");
      ATrace_endSection();
    }"""
    new_field="""  const bool late_await_preload_;
  const bool critical_frontier_preload_;
  const bool critical_hub_leaves_preload_;
  bool redirected_ = false;"""
    new_return="""  const bool exact_current =
      extension->version().GetString() == extensions::raws_pinned_ubo::kVersion;
  return std::make_unique<SandiumPinnedUboModulePreloadThrottle>(
      request.url,
      exact_current &&
          base::FeatureList::IsEnabled(kSandiumPinnedUboLateAwaitPreload),
      exact_current &&
          base::FeatureList::IsEnabled(
              kSandiumPinnedUboCriticalTwoParentPreload),
      exact_current &&
          base::FeatureList::IsEnabled(
              kSandiumPinnedUboCriticalHubLeavesPreload));"""
    return ((anchor,extra_feature),(old_ctor,new_ctor),(old_body,new_body),(p["NEW_FIELD"],new_field),(p["NEW_RETURN"],new_return))
def transform(raw,p,verify=True):
    need(sha(raw)==PRE_SHA,"exact #1961 frontier source preimage")
    out=raw
    for a,b in edits(p):
        a,b=a.encode(),b.encode();need(out.count(a)==1,"nonunique source anchor");out=out.replace(a,b,1)
    rev=out
    for a,b in reversed(edits(p)):
        a,b=a.encode(),b.encode();need(rev.count(b)==1,"nonunique reverse anchor");rev=rev.replace(b,a,1)
    need(rev==raw,"unexpected source mutation")
    for token in (b'response_head->headers->SetHeader("Link", links);',b'response_head->headers->HasHeader("Link")',b'SandiumUbo.CriticalFrontierHeader.002',b'SandiumUbo.CriticalFrontierHeader.005'):
        need(out.count(token)==1,"wrong single header or marker")
    need(out.count(b'critical_frontier_preload &&\n                                      critical_hub_leaves_preload')==1,"rollback coupling missing")
    if verify: need(sha(out)==POST_SHA,"wrong exact postimage")
    return out
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--src",type=Path,required=True);ap.add_argument("--crx",type=Path,required=True);ap.add_argument("--check",action="store_true");a=ap.parse_args()
    p=parent();need(a.crx.is_file() and not a.crx.is_symlink(),"wrong CRX path");verify_crx_bytes(a.crx.read_bytes(),p)
    root=a.src.resolve(strict=True);source=p["protected_path"](root,p["CHROME"]);pin=p["protected_path"](root,p["PIN"])
    need(sha(pin.read_bytes())==p["PIN_SHA"],"pinned identity drift")
    out=transform(source.read_bytes(),p)
    if not a.check: source.write_bytes(out)
    print("SANDIUM_UBO_CRITICAL_HUB_LEAVES_SOURCE_REVIEWED="+sha(out),flush=True)
if __name__=="__main__":main()
