#!/usr/bin/env python3
"""Carry already-corroborated main-landmark editorial identity through one
equivalent detached DOM hydration. No new admission lane or late authored
element restyling: the exact H1 metadata, exact URL, owner/parent safety,
detached original, one-handoff and author matched-sizing constraints remain.
"""
from pathlib import Path
import argparse
import hashlib

D=Path("third_party/blink/renderer/core/dom/document.cc")
H=D.with_suffix(".h")
EDITS = [('                                   bool semantic_article,\n                                   const String& saved_title,', '                                   bool verified_editorial_owner,\n                                   const String& saved_title,'), ('         semantic_article && !saved_title.empty() && !saved_url.empty() &&\n', '         verified_editorial_owner && !saved_title.empty() && !saved_url.empty() &&\n'), ('            const bool semantic_article =\n                owner->HasTagName(html_names::kArticleTag);\n            const bool title_connected', '            const bool semantic_article =\n                owner->HasTagName(html_names::kArticleTag);\n            // The main-landmark fallback has its own strict, independent\n            // article metadata corroboration below. A framework may hydrate\n            // an equivalent wrapper without a literal <article> element.\n            // Do not broaden the existing split-owner or arbitrary-main lanes.\n            const bool verified_main_owner =\n                !semantic_article && !split_owner && !path.article &&\n                path.in_main &&\n                SandiumEditorialTitleOwner(element, path) == owner;\n            const bool rebind_capable =\n                semantic_article || verified_main_owner;\n            const bool title_connected'), ('            const bool could_rebind =\n                semantic_article && !title_connected && !owner_connected &&\n                !sandium_editorial_rebound_ &&\n                !sandium_editorial_identity_title_.empty();', '            const bool could_rebind =\n                rebind_capable &&\n                verified_main_owner == sandium_editorial_identity_main_fallback_ &&\n                !title_connected && !owner_connected &&\n                !sandium_editorial_rebound_ &&\n                !sandium_editorial_identity_title_.empty();'), ('            const String identity_title = (initial || could_rebind) &&\n                    semantic_article ? SandiumEditorialIdentityTitle(element)\n                                     : String();', '            const String identity_title = (initial || could_rebind) &&\n                    rebind_capable ? SandiumEditorialIdentityTitle(element)\n                                   : String();'), ('                    owner_connected, semantic_article,\n                    sandium_editorial_identity_title_,', '                    owner_connected, rebind_capable,\n                    sandium_editorial_identity_title_,'), ('                if (semantic_article && !identity_title.empty() &&\n                    identity_url.length() <= 2048) {', '                if (rebind_capable && !identity_title.empty() &&\n                    !identity_url.empty() && identity_url.length() <= 2048) {'), ('                  sandium_editorial_identity_url_ = identity_url;\n', '                  sandium_editorial_identity_url_ = identity_url;\n                  sandium_editorial_identity_main_fallback_ = verified_main_owner;\n')]
HEDIT = ('  bool sandium_editorial_rebound_ = false;', '  bool sandium_editorial_identity_main_fallback_ = false;\n  bool sandium_editorial_rebound_ = false;')

def once(s,a,b):
    if s.count(a)!=1 or b in s:
        raise ValueError("Unexpected SAT hydration input: "+a[:75])
    return s.replace(a,b,1)

def transform(cc,hh):
    # Match the existing verified main-wrapper branch and split-body route.
    # Do not permit rebind unless the exact existing metadata gate is present.
    for a in ("Element* split_owner = SandiumSplitTitleOwner(element, *document_body, path);",
              "const bool initial = !sandium_editorial_title_ &&",
              "(initial || rebind) &&",
              "SandiumMatchesEditorialTitle(element, *head(), !path.article,"):
        if cc.count(a)!=1:
            raise ValueError("Unexpected SAT editorial guard: "+a)
    for a,b in EDITS:
        cc=once(cc,a,b)
    hh=once(hh,*HEDIT)
    return cc,hh

def stage(root,check=False):
    paths=[root/D,root/H]
    if any(p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(root.resolve()) for p in paths):
        raise ValueError("Missing reviewed SAT source")
    raw=[p.read_bytes() for p in paths]
    new=[t.encode() for t in transform(*(b.decode() for b in raw))]
    for p,b,n in zip(paths,raw,new):
        print(f"SANDIUM_HYDRATION_PIN {p.name} {hashlib.sha256(b).hexdigest()} -> {hashlib.sha256(n).hexdigest()}",flush=True)
    if not check:
        for p,b,n in zip(paths,raw,new):
            if p.read_bytes()!=b:
                raise ValueError("SAT source drift")
        for p,n in zip(paths,new):
            p.write_bytes(n)
    print("SANDIUM_SAT_HYDRATION_MAIN_OWNER_STAGED check="+str(check),flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--check",action="store_true")
    a=parser.parse_args()
    stage(a.root,a.check)
