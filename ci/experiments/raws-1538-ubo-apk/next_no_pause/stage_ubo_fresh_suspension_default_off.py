#!/usr/bin/env python3
"""Exact final native fresh-install suspension default OFF.

This is a one-literal post-1.78.2 migration change. Preserve every existing
signed CRX, manifest/admission/registry/storage/registration predicate,
selected filter list, update path and startup throttle. No existing store
rewrite or authoritative readiness/preference shortcut. Only the explicit
new-install preset, on the existing successful empty storage snapshot,
changes bool true to false.
"""
import argparse
import hashlib
from pathlib import Path

REL = "extensions/browser/crx_installer.cc"
PRE = "19d84816f41199895237c6122b5fae731bb628188fd0b664d6639b978d8b4348"
POST = "bb1ba98b23a73c8c9e762b2d3ef9d4a093d28545bb2e32fc0d326e95271c8aab"
CRX_SHA = "c72ff916ad89b734a95c9b958306a2433c70456dacc0665036939904e7815590"
OLD = b'                    defaults.Set("suspendUntilListsAreLoaded", true);\n'
NEW = b'                    defaults.Set("suspendUntilListsAreLoaded", false);\n'
SCOPE = "fresh_install_only_pinned_empty_store_before_registration"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def transform(raw):
    if sha(raw) != PRE or raw.count(OLD)!=1 or raw.count(NEW)!=0:
        raise ValueError("Unexpected exact post-1.78.2 installer preimage")
    out=raw.replace(OLD,NEW,1)
    if (sha(out)!=POST or out.count(NEW)!=1 or out.count(OLD)!=0
            or out.replace(NEW,OLD,1)!=raw):
        raise ValueError("Unexpected installer default postimage/inverse")
    return out

def exact_path(src,rel):
    root=src.resolve(strict=True)
    path=root/rel
    if path.is_symlink() or not path.is_file() or path.resolve(strict=True).relative_to(root).as_posix()!=rel:
        raise ValueError("Wrong owned installer path")
    return path

def stage(src,crx,check=False):
    if crx.is_symlink() or not crx.is_file() or sha(crx.read_bytes())!=CRX_SHA:
        raise ValueError("Wrong signed publisher CRX")
    path=exact_path(src,REL)
    old=path.read_bytes()
    new=transform(old)
    if not check:
        try:
            path.write_bytes(new)
            if sha(path.read_bytes())!=POST:
                raise ValueError("Installer source write drift")
        except BaseException:
            path.write_bytes(old)
            if sha(path.read_bytes())!=PRE:
                raise ValueError("Installer source restore drift")
            raise
    print("SANDIUM_FRESH_INSTALL_UBLOCK_SUSPENSION_DEFAULT_OFF="+sha(new),flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("src",type=Path)
    p.add_argument("--crx",type=Path,required=True)
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    stage(args.src,args.crx,args.check)

if __name__=="__main__":main()
