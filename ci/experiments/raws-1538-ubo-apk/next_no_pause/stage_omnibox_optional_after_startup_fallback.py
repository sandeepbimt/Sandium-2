#!/usr/bin/env python3
"""Exact #1954 successor: leave optional hidden dropdown on existing 1500 ms fallback.

Deferred startup follows load-stop, not presented FCP. Actual on-demand,
focus, autocomplete prefetch, prefs and all native/extension code unchanged.
This is a candidate, not a claimed speed improvement; new DEX/ART required.
"""
import argparse, hashlib, importlib.util
from pathlib import Path

BASE = Path("chrome/browser/ui/android/omnibox/java/src/org/chromium/chrome/browser/omnibox")
TARGET = BASE/"LocationBarCoordinator.java"
AUTO = BASE/"suggestions/AutocompleteCoordinator.java"
PRE = "ff2d2b2460159fd02459177763febfb350b91f7d7307393d924b433d99e543c5"
POST = "53671f6f9ced4472820cbbff7ff4121a5625dc50b54b9fd11a9f2bc2acf25502"
AUTO_EXACT = "69bdbf2626585ce48865f877863123f0d2489296e6a0d5677d277076ebb99e88"
PRIOR_STAGE = "77a83ea97aa8b70c2727339bb4feb4c00ba2cd5283b5f8affafbbc55326853bc"
OLD = b"""    public void onDeferredStartup() {
        assert mNativeInitialized;
        maybePrewarmSuggestionsAfterNavigation();
        startAutocompletePrefetch();
    }
"""
NEW = b"""    public void onDeferredStartup() {
        assert mNativeInitialized;
        // The optional hidden dropdown stays on the existing bounded idle fallback.
        // Deferred startup can run after onload but before first contentful paint.
        startAutocompletePrefetch();
    }
"""
FALLBACK = b"""            PostTask.postDelayedTask(
                    TaskTraits.UI_BEST_EFFORT, this::maybePrewarmSuggestionsAfterNavigation, 1500);
"""
FOCUS = b"""        if (mLocationBarMediator.isUrlBarFocused()) {
            mAutocompleteCoordinator.maybePrewarmSuggestionsDropdown();
        } else {
"""
LIFECYCLE = b"""    private void maybePrewarmSuggestionsAfterNavigation() {
        if (mDestroyed || !mNativeInitialized || !mLocationBarLayout.isAttachedToWindow()) return;
        Tab tab = mLocationBarMediator.getLocationBarDataProvider().getTab();
        if (tab != null && tab.isLoading()) return;
        mAutocompleteCoordinator.maybePrewarmSuggestionsDropdown();
    }
"""
PREFETCH = b"""    public void startAutocompletePrefetch() {
        if (!mNativeInitialized) return;
        mLocationBarMediator.hintZeroSuggestRefresh();
    }
"""
def sha(raw): return hashlib.sha256(raw).hexdigest()

def transform(raw, auto):
    if sha(raw)!=PRE or sha(auto)!=AUTO_EXACT:
        raise ValueError("Unexpected exact #1954 omnibox input")
    if any(raw.count(x)!=1 for x in (OLD,FALLBACK,FOCUS,LIFECYCLE,PREFETCH)) or NEW in raw:
        raise ValueError("Unexpected focus/fallback/prefetch guard")
    if auto.count(b"LazyConstructionPropertyMcp.create(")!=1 or auto.count(b"mViewProvider.setForceSyncInflate(true);")!=1:
        raise ValueError("Actual autocomplete demand paths changed")
    out=raw.replace(OLD,NEW,1)
    if sha(out)!=POST or out.replace(NEW,OLD,1)!=raw or any(out.count(x)!=1 for x in (FALLBACK,FOCUS,LIFECYCLE,PREFETCH)): raise ValueError("Exact one-call reversal failed")
    return out

def stage(root,check):
    target,auto=(root/TARGET),(root/AUTO)
    if any(p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(root.resolve()) for p in (target,auto)):
        raise ValueError("Unexpected source path")
    out=transform(target.read_bytes(),auto.read_bytes())
    if not check: target.write_bytes(out)
    print("SANDIUM_OMNIBOX_OPTIONAL_FALLBACK_ONLY",PRE,POST,"check="+str(check),flush=True)

def selftest(folder):
    prior=folder/"stage_deferred_omnibox_prewarm_r2.py"
    assert sha(prior.read_bytes())==PRIOR_STAGE
    spec=importlib.util.spec_from_file_location("exact_1954_prior",prior)
    prev=importlib.util.module_from_spec(spec);spec.loader.exec_module(prev)
    loc=(folder/"LocationBarCoordinator.java").read_bytes()
    pasted=prev.once(loc.decode(),prev.PASTE_ANCHOR,prev.PASTE+prev.PASTE_ANCHOR).encode()
    raw=prev.transform(prev.LOCATION,pasted)
    a=prev.transform(prev.AUTO,(folder/"AutocompleteCoordinator-production.java").read_bytes())
    out=transform(raw,a)
    assert out.replace(NEW,OLD,1)==raw and sha(out)==POST
    for wrong,wrong_auto in ((raw+b"\n",a),(raw,a+b"\n"),(out,a)):
        try: transform(wrong,wrong_auto)
        except ValueError: pass
        else: raise AssertionError("nonexact input accepted")
    class S:
        def __init__(self):
            self.native=False; self.focus=False; self.loading=True; self.attached=True
            self.destroyed=False; self.requested=False; self.stub=True
            self.fallback_scheduled=False; self.inflate=0;self.autocomplete=0
        def demand(self):
            if self.stub and not self.requested:
                self.requested=True;self.inflate+=1
        def optional(self): self.demand()
        def on_native(self):
            self.native=True
            if self.focus: self.optional()
            else: self.fallback_scheduled=True
        def deferred(self):
            assert self.native
            self.autocomplete+=1
        def fallback(self):
            if self.fallback_scheduled and self.native and self.attached and not self.destroyed and not self.loading:
                self.optional()
    # External cold first content pending: page load ends early but optional still deferred.
    q=S();q.on_native();q.loading=False;q.deferred();assert(q.inflate,q.autocomplete)==(0,1)
    q.fallback();assert(q.inflate,q.autocomplete)==(1,1)
    # Actual user demand wins even before fallback/while page loading, including focused search launch.
    q=S();q.on_native();q.demand();q.deferred();q.loading=False;q.fallback();assert q.inflate==1
    q=S();q.focus=True;q.on_native();q.deferred();assert q.inflate==1 and not q.fallback_scheduled
    q=S();q.demand();q.on_native();q.loading=False;q.deferred();q.fallback();assert q.inflate==1
    # Long navigation prevents optional work, actual demand remains valid thereafter.
    q=S();q.on_native();q.deferred();q.fallback();assert q.inflate==0;q.demand();assert q.inflate==1
    # Detached/destroyed or missing stub: fallback no-op, no retry loop.
    for attr in ("destroyed","attached","stub"):
        q=S();q.on_native();q.loading=False;setattr(q,attr,attr=="destroyed");q.deferred();q.fallback();assert q.inflate==0
    print("PASS exact #1954 replay/inverse; 3 negative source inputs; focus, on-demand, fallback, lifecycle cases. New DEX/ART needed; not compiled or device-tested.")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("root",type=Path);p.add_argument("--check",action="store_true");p.add_argument("--self-test",action="store_true");a=p.parse_args()
    if a.self_test: selftest(a.root)
    else: stage(a.root,a.check)