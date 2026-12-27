#!/usr/bin/env python3
"""Exact M158 #2004 metrics-only stale cookie-cache read change.
Do not change IdentityManager's global default, network init, cookie listener,
Google website/browser sign-in, Sync or any auth/security source.
"""
import argparse
from pathlib import Path
import hashlib

PRE = {
  "components/signin/core/browser/account_investigator.cc": "cb5ee1cbca8c8d99330125db8c41b12146f43e8195bbd65248edfd72bc622dca",
  "components/sync/service/sync_session_durations_metrics_recorder.cc": "4a5d001a3c5106bcc0bbc940dad0f89c6d5044afd20dc60fcdd72e96776cc6a6"
}
POST = {
  "components/signin/core/browser/account_investigator.cc": "93cd5d84a36ecf4baf07370bdbdccd0c93ccc695e9bf138c3738eb2504c93907",
  "components/sync/service/sync_session_durations_metrics_recorder.cc": "469fc6ad204ff62fe64b2ae86a3531f2feed3e3896f66b4de0d31a5357607b16"
}
EDITS = {
  "components/signin/core/browser/account_investigator.cc": [
    [
      "  auto accounts_in_cookie_jar_info =\n      identity_manager_->GetAccountsInCookieJar();\n",
      "  // Metrics reporting must not trigger a network fetch solely to refresh the\n  // account cookie cache. Actual sign-in and sync keep their normal fetch paths.\n  auto accounts_in_cookie_jar_info =\n      identity_manager_->GetCachedAccountsInCookieJar();\n"
    ]
  ],
  "components/sync/service/sync_session_durations_metrics_recorder.cc": [
    [
      "  // Check if we already know the signed in cookies. This will trigger a fetch\n  // if we don't have them yet.\n  signin::AccountsInCookieJarInfo accounts_in_cookie_jar_info =\n      identity_manager_->GetAccountsInCookieJar();\n",
      "  // Session-duration metrics can use already-known cookie state without\n  // starting a network fetch. The identity observer handles later updates.\n  signin::AccountsInCookieJarInfo accounts_in_cookie_jar_info =\n      identity_manager_->GetCachedAccountsInCookieJar();\n"
    ]
  ]
}
def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def transform(rel,raw,verify=False):
    pairs=EDITS[rel]
    expected=POST[rel] if verify else PRE[rel]
    result=PRE[rel] if verify else POST[rel]
    if sha(raw)!=expected:
        raise ValueError("Exact reviewed metrics caller mismatch: "+rel)
    s=raw.decode("utf-8")
    if verify:pairs=[(new,old) for old,new in reversed(pairs)]
    for old,new in pairs:
        if s.count(old)!=1:
            raise ValueError("Metrics-only anchor mismatch: "+rel)
        s=s.replace(old,new,1)
    r=s.encode()
    if sha(r)!=result:
        raise ValueError("Metrics-only result mismatch: "+rel)
    return r

def stage(root,check=False,verify=False):
    root=root.resolve(strict=True)
    records=[]
    for rel in PRE:
        path=root/rel
        if path.is_symlink() or not path.is_file() or path.resolve(strict=True).relative_to(root).as_posix()!=rel:
            raise ValueError("Unexpected metrics-only source path: "+rel)
        raw=path.read_bytes()
        result=transform(rel,raw,verify)
        if transform(rel,result,not verify)!=raw:
            raise ValueError("Exact inverse mismatch: "+rel)
        records.append((path,raw,result))
    if not check and not verify:
        try:
            for path,raw,result in records:
                path.write_bytes(result)
                if path.read_bytes()!=result:
                    raise ValueError("Metrics-only write drift")
        except BaseException:
            for path,raw,result in records:
                path.write_bytes(raw)
                if path.read_bytes()!=raw:
                    raise ValueError("Metrics-only rollback drift")
            raise
    print("SANDIUM_METRICS_ONLY_CACHE_READ_VERIFIED",flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("src",type=Path)
    g=p.add_mutually_exclusive_group()
    g.add_argument("--check",action="store_true")
    g.add_argument("--verify",action="store_true")
    a=p.parse_args()
    stage(a.src,a.check,a.verify)
if __name__=="__main__":main()
