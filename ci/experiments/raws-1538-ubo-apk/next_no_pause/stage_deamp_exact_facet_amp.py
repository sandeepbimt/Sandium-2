#!/usr/bin/env python3
"""Held source-only exact facet=amp precommit canonical admission.
The sole newly accepted query transformation is removal of the exact singleton
facet=amp from a positively identified AMP document to the otherwise identical
canonical URL (same scheme, authority, path; no target query or fragment).
Existing validation, loop/entry guards, opt-out, native body deadline and
original source-fragment restoration are unchanged.
"""
from pathlib import Path
import argparse, hashlib, tempfile
TARGET=Path("chrome/browser/sandium_deamp/handler.cc")
PRE="eb99aca63866a09f20b1c8e498853ee36f4fb1f74a8847f4e2553a6c6e90410b"
POST="89c5e0ad8e98d271d34ade04e72094221571e5e04bada1130504f2b45164a8d4"
EDITS=(
 (b"""bool AmpQuery(std::string_view s) {
  return s == "amp=1" || s == "amp=true" || s == "platform=amp" || s == "output=amp";
}
}  // namespace
""", b"""bool AmpQuery(std::string_view s) {
  return s == "amp=1" || s == "amp=true" || s == "platform=amp" || s == "output=amp";
}

// This is not a general query-strip rule. Admit the exact singleton only
// when the already validated canonical is otherwise the same source URL.
bool ExactFacetAmpCanonical(const GURL& source, const GURL& target) {
  if (source.query() != "facet=amp" || target.has_query() || target.has_ref())
    return false;
  GURL::Replacements replacement;
  replacement.ClearQuery();
  replacement.ClearRef();
  return target == source.ReplaceComponents(replacement);
}
}  // namespace
"""),
 (b"""  GURL target = response_url_.Resolve(href);
  if (!EligibleUrl(target)""", b"""  GURL target = response_url_.Resolve(href);
  const bool exact_facet_amp = ExactFacetAmpCanonical(response_url_, target);
  if (!EligibleUrl(target)"""),
 (b"""      (target.query() != response_url_.query() &&
       !(target.query().empty() && AmpQuery(response_url_.query()))))
""", b"""      (target.query() != response_url_.query() &&
       !(target.query().empty() && AmpQuery(response_url_.query())) &&
       !exact_facet_amp))
"""),
 (b"""  if (queued) {
    TRACE_EVENT_INSTANT("navigation", "SandiumDeAmp.CanonicalQueued");
  }
""", b"""  if (queued) {
    TRACE_EVENT_INSTANT("navigation", "SandiumDeAmp.CanonicalQueued");
    if (exact_facet_amp)
      TRACE_EVENT_INSTANT("navigation", "SandiumDeAmp.ExactFacetCanonicalQueued");
  }
"""),
)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def rewrite_unpinned(raw):
    if sha(raw)!=PRE:raise ValueError("exact preexisting C78/C79 De-AMP handler mismatch")
    out=raw
    for old,new in EDITS:
        if out.count(old)!=1:raise ValueError("exact De-AMP facet source anchor drift")
        out=out.replace(old,new,1)
    rev=out
    for old,new in reversed(EDITS):
        if rev.count(new)!=1:raise ValueError("exact De-AMP facet reverse anchor drift")
        rev=rev.replace(new,old,1)
    if rev!=raw:raise ValueError("exact preimage inverse failed")
    return out
def rewrite(raw):
    out=rewrite_unpinned(raw)
    if sha(out)!=POST:raise ValueError("reviewed exact De-AMP facet postimage mismatch")
    return out
def undo(raw):
    if sha(raw)!=POST:raise ValueError("exact final De-AMP facet source drift")
    out=raw
    for old,new in reversed(EDITS):
        if out.count(new)!=1:raise ValueError("exact De-AMP facet inverse anchor drift")
        out=out.replace(new,old,1)
    if sha(out)!=PRE or rewrite(out)!=raw:raise ValueError("exact final source did not reconstruct prior C78 native handler")
    return out
def stage(root,check=False,verify=False):
    root=root.resolve(strict=True);p=root/TARGET
    if p.is_symlink() or not p.is_file() or any(x.is_symlink() for x in p.parents if x!=root and x.is_relative_to(root)) or not p.resolve().is_relative_to(root):
        raise ValueError("unsafe exact source path")
    raw=p.read_bytes()
    if verify:
        undo(raw);print("SANDIUM_DEAMP_EXACT_FACET_FINAL_VERIFIED",PRE,POST,flush=True);return
    out=rewrite(raw)
    if undo(out)!=raw:raise ValueError("source inverse mismatch")
    print("SANDIUM_DEAMP_EXACT_FACET_SOURCE_PIN",PRE,"->",POST,flush=True)
    if not check:
        with tempfile.NamedTemporaryFile(dir=p.parent,prefix=".sandium-facet-",delete=False) as f:
            name=Path(f.name);f.write(out)
        try:
            if p.read_bytes()!=raw:raise ValueError("exact source changed during staging")
            name.replace(p)
        finally:name.unlink(missing_ok=True)
        undo(p.read_bytes());print("SANDIUM_DEAMP_EXACT_FACET_STAGED",flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("root",type=Path);m=p.add_mutually_exclusive_group()
    m.add_argument("--check",action="store_true");m.add_argument("--verify",action="store_true");a=p.parse_args();stage(a.root,a.check,a.verify)

