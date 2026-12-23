#!/usr/bin/env python3
"""Exact #1924 follow-on: skip unneeded eager quota ledger for pinned unlimited dict Sets.

The previous stage's LocalValueStoreCache opt-in is pinned ID, MV2, exact
version and signing public key, and actual kUnlimitedStorage permission.
WeakUnlimitedSettingsStorage already passes IGNORE_QUOTA to Set. No new
permission, no reorder, no skipped write, no altered storage backend.
"""
import argparse
import hashlib
import json
from pathlib import Path

DIR = Path("extensions/browser/api/storage")
CC = DIR / "settings_storage_quota_enforcer.cc"
HH = DIR / "settings_storage_quota_enforcer.h"
CACHE = DIR / "local_value_store_cache.cc"
PIN = Path("extensions/browser/raws_pinned_ubo.h")
PRE = {
    CC: "c8034adc19a14819b0647a8c35bd14f8057cf6e0cd3c55100bf20584f6fdc8e2",
    HH: "06acfb3065dbecd727e6f620f4ac9a2284004c9ae19e6bb01848baabcd1219a9",
    CACHE: "9388768ae9338e162ff8625c2878aa2cb7d5ce252a4ff952e395bf626a3da5fb",
    PIN: "504738ffc9c04a764d4224dc09d0232018c6ac72f07739656a819ed063782b7e",
}
POST = "3b1325afdd88b3ac84830635f9f9de197a36289cc3254f596ce3f39b7b388fdd"
OLD = '''  // An already-unlimited, pinned uBO refresh of its single managed-cache
  // key does not require a quota decision. Keep writes and callbacks on the
  // original sequence, and calculate current usage on the next actual query.
  // Other keys, writes that enforce limits, and an initialized ledger use
  // the original path below.
  if (defer_pinned_admin_cache_accounting_ && !usage_calculated_ &&
      (options & IGNORE_QUOTA) && values.size() == 1 &&
      values.Find("cachedManagedStorage")) {
#if BUILDFLAG(IS_ANDROID)
    const bool tracing = ATrace_isEnabled();
    if (tracing) {
      ATrace_beginSection("SandiumUbo.AdminCacheWrite.DeferredAccounting");
    }
#endif
    WriteResult result = HandleResult(delegate_->Set(options, values));
#if BUILDFLAG(IS_ANDROID)
    if (tracing) {
      ATrace_endSection();
    }
#endif
    return result;
  }
'''
NEW = '''  // The existing opt-in is set only for pinned signed, already-unlimited
  // uBO. An IGNORE_QUOTA dictionary write does not need a quota decision.
  // Keep the actual write, result, restore handling and dispatch sequence
  // unchanged. An uninitialized ledger is calculated from current storage
  // before any later usage query, enforced write, removal or clear.
  // An initialized ledger and all other paths retain original accounting.
  if (defer_pinned_admin_cache_accounting_ && !usage_calculated_ &&
      (options & IGNORE_QUOTA) && !values.empty()) {
    DCHECK_EQ(0u, used_total_);
    DCHECK(used_per_setting_.empty());
#if BUILDFLAG(IS_ANDROID)
    const bool tracing = ATrace_isEnabled();
    if (tracing) {
      // Fixed numeric-duration witness; never record any key or value.
      const bool admin_cache =
          values.size() == 1 && values.Find("cachedManagedStorage");
      ATrace_beginSection(
          admin_cache ? "SandiumUbo.AdminCacheWrite.DeferredAccounting"
                      : "SandiumUbo.UnlimitedDictSet.DeferredAccounting");
    }
#endif
    WriteResult result = HandleResult(delegate_->Set(options, values));
#if BUILDFLAG(IS_ANDROID)
    if (tracing) {
      ATrace_endSection();
    }
#endif
    return result;
  }
'''

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def transform(raw, check_post=True):
    if digest(raw) != PRE[CC]:
        raise ValueError("Unexpected existing accounting preimage " + digest(raw))
    s = raw.decode("utf-8")
    if s.count(OLD) != 1:
        raise ValueError("Expected unique old exact dict Set shortcut")
    result = s.replace(OLD, NEW, 1)
    if result.count(NEW) != 1 or result.replace(NEW, OLD, 1) != s:
        raise ValueError("Modification outside exact shortcut")
    out = result.encode("utf-8")
    if check_post and digest(out) != POST:
        raise ValueError("Unexpected postimage " + digest(out))
    return out

def stage(root, check=False):
    files = {}
    for rel, expected in PRE.items():
        path = root / rel
        if path.is_symlink() or not path.is_file():
            raise ValueError("Missing exact input " + str(rel))
        raw = path.read_bytes()
        if digest(raw) != expected:
            raise ValueError("Wrong exact input " + str(rel) + " " + digest(raw))
        files[rel] = raw
    out = transform(files[CC])
    if not check:
        (root / CC).write_bytes(out)
    print("SANDIUM_PINNED_UNLIMITED_DICT_ACCOUNTING_READY=1",
          PRE[CC], digest(out), flush=True)

# Model semantic ledger and backend interactions. Real Chromium tests still
# required; never claim this substitutes for native compilation/device timings.
class M:
    def __init__(self, pinned=True, unlimited=True, new=True, limit=1000, data=None):
        self.opt = pinned and unlimited
        self.new = new
        self.limit = limit
        self.data = dict(data or {"existing": "q" * 30})
        self.ledger = None
        self.scans = 0
        self.backend_writes = 0
        self.markers = []

    def sizes(self, data):
        return {k: len(k.encode()) + len(json.dumps(v, separators=(",", ":")).encode())
                for k, v in data.items()}

    def calc(self):
        if self.ledger is None:
            self.scans += 1
            self.ledger = self.sizes(self.data)

    def result(self, changes, fail=False, restore=False):
        self.backend_writes += 1
        if restore:
            self.data.clear()
            self.ledger = None
        if fail:
            return False
        self.data.update(changes)
        return True

    def set(self, changes, ignore=True, dictionary=True, fail=False, restore=False):
        admin = list(changes) == ["cachedManagedStorage"]
        skip = (self.opt and self.ledger is None and ignore and dictionary
                and bool(changes) and (self.new or admin))
        if skip:
            self.markers.append("admin" if admin else "general")
            return self.result(changes, fail, restore)
        self.calc()
        projected = dict(self.ledger)
        projected.update(self.sizes(changes))
        if not ignore and (sum(projected.values()) > self.limit or
                           any(x > self.limit for x in projected.values())):
            return False
        ok = self.result(changes, fail, restore)
        if ok and self.ledger is not None:
            self.ledger = projected
        return ok

    def bytes(self):
        self.calc()
        return sum(self.ledger.values())

    def remove(self, key, fail=False, restore=False):
        self.calc()
        if not self.result({}, fail, restore):
            return False
        self.data.pop(key, None)
        if self.ledger is not None:
            self.ledger.pop(key, None)
        return True

    def clear(self, fail=False, restore=False):
        self.calc()
        if not self.result({}, fail, restore):
            return False
        self.data.clear()
        if self.ledger is not None:
            self.ledger.clear()
        return True

def semantic_tests():
    # General non-admin write: same result/store, no needless eager scan.
    old, new = M(new=False), M()
    for m in (old, new):
        assert m.set({"cachedManagedStorage": {"x": 1}})
        assert m.set({"availableFilterLists": {"sample": 1}, "other": 8})
    assert old.data == new.data and old.backend_writes == new.backend_writes == 2
    assert old.scans == 1 and new.scans == 0 and new.ledger is None
    assert new.markers == ["admin", "general"]
    assert old.bytes() == new.bytes() == sum(new.sizes(new.data).values())
    assert new.scans == 1
    # Existing initialized ledger retains incrementally updated correct usage.
    assert new.set({"other": 125}) and new.scans == 1
    assert new.markers == ["admin", "general"]
    assert new.bytes() == sum(new.sizes(new.data).values())
    # Actual query after several ignored writes computes current store, not old values.
    m = M(); assert m.set({"a": 1}) and m.set({"a": "new"})
    assert m.scans == 0 and m.bytes() == sum(m.sizes(m.data).values())
    # IGNORE_QUOTA disabled: quota enforcement before mutation.
    m = M(limit=40); assert m.set({"temporary": "x"*50})
    before = dict(m.data)
    assert not m.set({"new": "z"*100}, ignore=False)
    assert m.data == before and m.scans == 1 and m.backend_writes == 1
    # Enforced success after deferred writes accounts for actual current state.
    m = M(); assert m.set({"a": 1}) and m.set({"b": 2}, ignore=False)
    assert m.scans == 1 and m.bytes() == sum(m.sizes(m.data).values())
    # Other permission/identity, empty dict and single-key overload remain old path.
    for kwargs,changes,dictionary in [
        ({"pinned": False},{"a": 1},True),
        ({"unlimited": False},{"a": 1},True),
        ({},{},True),
        ({},{"a": 1},False),
    ]:
        m=M(**kwargs); assert m.set(changes,dictionary=dictionary)
        assert m.scans==1 and m.markers==[]
    # Failure returns exact backend failure and does not fabricate ledger/changes.
    m=M(); before=dict(m.data)
    assert not m.set({"a": 1},fail=True)
    assert m.data==before and m.ledger is None and m.backend_writes==1 and m.scans==0
    assert m.bytes()==sum(m.sizes(m.data).values())
    # Backend restore always invalidates ledger, unchanged handling for both results.
    for fail in (True,False):
        m=M(); assert m.set({"a": 1},restore=True,fail=fail) is (not fail)
        assert m.ledger is None and m.scans==0
        assert m.bytes()==sum(m.sizes(m.data).values())
        assert m.scans==1
    # Remove/Clear do not get a new bypass and initialize usage when needed.
    m=M(); assert m.set({"a":1}); assert m.remove("a")
    assert m.scans==1 and m.markers==["general"] and "a" not in m.data
    assert m.bytes()==sum(m.sizes(m.data).values())
    m=M(); assert m.set({"a":1}); assert m.clear()
    assert m.scans==1 and m.markers==["general"] and m.bytes()==0
    m=M(); assert m.set({"a":1}); before=dict(m.data); assert not m.remove("a", fail=True)
    assert m.scans==1 and m.data==before
    m=M(); assert m.set({"a":1}); before=dict(m.data); assert not m.clear(fail=True)
    assert m.scans==1 and m.data==before
    # Initialized ledger restore remains reset and next query sees actual state.
    m=M(); m.bytes(); assert m.set({"a": 1},restore=True)
    assert m.ledger is None and m.bytes()==sum(m.sizes(m.data).values())
    print("PASS semantic ledger tests: pinned/permission/IGNORE, empty/single, initialized, "
          "GetBytes/enforced quota, failure/restoration, Remove/Clear and no reorder")

if __name__ == "__main__":
    a=argparse.ArgumentParser()
    a.add_argument("root",nargs="?",type=Path)
    a.add_argument("--check",action="store_true")
    a.add_argument("--self-test",action="store_true")
    q=a.parse_args()
    if q.self_test:
        semantic_tests()
    else:
        if q.root is None:
            a.error("root required")
        stage(q.root, q.check)
