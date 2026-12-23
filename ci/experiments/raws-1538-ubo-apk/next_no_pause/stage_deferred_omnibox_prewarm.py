#!/usr/bin/env python3
"""M158 defer optional omnibox dropdown prewarm to existing deferred startup.

Leaves mediator/native startup, actual session-triggered LazyConstructionPropertyMcp,
and explicit synchronous getSuggestionsContainer() unchanged. No filtering/network edits.
One best-effort fallback at 1500ms only when the selected tab is not loading.
Exact reviewed source guard includes the production AC postimage (Sandium IME)
and the pre-existing native paste overlay for LocationBarCoordinator.
"""
import argparse
from hashlib import sha1, sha256
from pathlib import Path

DIR = Path("chrome/browser/ui/android/omnibox/java/src/org/chromium/chrome/browser/omnibox")
AUTO = DIR / "suggestions/AutocompleteCoordinator.java"
LOCATION = DIR / "LocationBarCoordinator.java"
PRE = {
    AUTO: "3e135892eb811c19c66b8b1c6024b07be7da4a5d",
    LOCATION: "4ad5a22a044645d33c8d7452f9decfd77c6d2327",
}
AC_PRODUCTION_SHA = "a83be1f1925902979cf65d0324399ac9efafbabd0df4102cad0ff2982cadbd07"
AC_PRODUCTION_BLOB = "340e7f020b8dbc33fd002d08f29887eea89813d3"
# From exact #1925 raws-adblock/production-restore-recipe.json and production-postimages.
PASTE = """    @Override
    public void pasteIntoFocusedUrlBar() {
        if (mUrlCoordinator != null) mUrlCoordinator.pasteIntoFocusedUrlBar();
    }

"""
PASTE_ANCHOR = """    @Override
    public void setKeyboardVisibility(boolean shouldShow) {
"""
AUTO_EDITS = [
    ("""        private boolean mForceSyncInflate;
        private final ModelList mListItems;
""", """        private boolean mForceSyncInflate;
        // Tracks a real demand or a completed optional prewarm, not readiness.
        private boolean mInflationRequested;
        private final ModelList mListItems;
"""),
    ("""            AsyncViewStub stub = mLocationBarEmbedder.getSuggestionsContainerStub();
            if (stub == null) return;

            stub.setShouldInflateOnBackgroundThread(!mForceSyncInflate);
""", """            AsyncViewStub stub = mLocationBarEmbedder.getSuggestionsContainerStub();
            if (stub == null) return;

            mInflationRequested = true;
            android.os.Trace.beginSection("SandiumOmniboxDeferredPrewarm.InflateRequested");
            android.os.Trace.endSection();
            stub.setShouldInflateOnBackgroundThread(!mForceSyncInflate);
"""),
    ("""        void setForceSyncInflate(boolean forceSyncInflate) {
""", """        boolean hasRequestedInflation() {
            return mInflationRequested;
        }

        void setForceSyncInflate(boolean forceSyncInflate) {
"""),
    ("""    public void onNativeInitialized() {
        mMediator.onNativeInitialized();
        mViewProvider.inflate();
    }
""", """    public void onNativeInitialized() {
        mMediator.onNativeInitialized();
        android.os.Trace.beginSection("SandiumOmniboxDeferredPrewarm.NativeDeferred");
        android.os.Trace.endSection();
        // Do not allocate hidden suggestion views on the page-load critical path.
        // The existing visible-session and explicit synchronous paths remain live.
    }

    /** Starts optional prewarming at most once; actual UI requests remain authoritative. */
    public void maybePrewarmSuggestionsDropdown() {
        if (mContainer == null && !mViewProvider.hasRequestedInflation()) {
            android.os.Trace.beginSection("SandiumOmniboxDeferredPrewarm.OptionalRequested");
            android.os.Trace.endSection();
            mViewProvider.inflate();
        }
    }
"""),
]
LOCATION_EDITS = [
    ("""import org.chromium.base.supplier.SettableMonotonicObservableSupplier;
""", """import org.chromium.base.supplier.SettableMonotonicObservableSupplier;
import org.chromium.base.task.PostTask;
import org.chromium.base.task.TaskTraits;
"""),
    ("""        mNativeInitialized = true;
    }

    /**
     * Runs logic that can't be invoked until after native is initialized but shouldn't be on the
""", """        mNativeInitialized = true;
        // If the user already focused the URL bar (e.g. search entry), do not
        // defer its hidden-view prewarm. Existing demand paths still run first.
        if (mLocationBarMediator.isUrlBarFocused()) {
            mAutocompleteCoordinator.maybePrewarmSuggestionsDropdown();
        } else {
            // Some activities never report a page-load completion. One bounded,
            // non-repeating fallback may warm the UI only when no page is loading.
            PostTask.postDelayedTask(
                    TaskTraits.UI_BEST_EFFORT, this::maybePrewarmSuggestionsAfterNavigation, 1500);
        }
    }

    private void maybePrewarmSuggestionsAfterNavigation() {
        if (mDestroyed || !mNativeInitialized || !mLocationBarLayout.isAttachedToWindow()) return;
        Tab tab = mLocationBarMediator.getLocationBarDataProvider().getTab();
        if (tab != null && tab.isLoading()) return;
        mAutocompleteCoordinator.maybePrewarmSuggestionsDropdown();
    }

    /**
     * Runs logic that can't be invoked until after native is initialized but shouldn't be on the
"""),
    ("""    public void onDeferredStartup() {
        assert mNativeInitialized;
        startAutocompletePrefetch();
    }
""", """    public void onDeferredStartup() {
        assert mNativeInitialized;
        maybePrewarmSuggestionsAfterNavigation();
        startAutocompletePrefetch();
    }
"""),
]

def git_blob(raw):
    return sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Missing or duplicate reviewed anchor: " + repr(old[:120]))
    return s.replace(old, new, 1)

def transform(rel, raw):
    t = raw.decode("utf-8")
    pinned = git_blob(raw) == PRE[rel]
    if rel == AUTO and not pinned:
        pinned = sha256(raw).hexdigest() == AC_PRODUCTION_SHA and git_blob(raw) == AC_PRODUCTION_BLOB
    if rel == LOCATION and not pinned and t.count(PASTE + PASTE_ANCHOR) == 1:
        pinned = git_blob(once(t, PASTE + PASTE_ANCHOR, PASTE_ANCHOR).encode("utf-8")) == PRE[rel]
    if not pinned:
        raise ValueError("Unexpected preimage " + str(rel) + " sha256=" + sha256(raw).hexdigest())
    edits = AUTO_EDITS if rel == AUTO else LOCATION_EDITS
    changed = t
    for old, new in edits:
        changed = once(changed, old, new)
    reverse = changed
    for old, new in reversed(edits):
        reverse = once(reverse, new, old)
    if reverse.encode("utf-8") != raw:
        raise AssertionError("unexpected edit scope")
    return changed.encode("utf-8")

def stage(root, check):
    outputs = []
    for rel in PRE:
        f = root / rel
        if f.is_symlink() or not f.is_file():
            raise ValueError("Unexpected source: " + str(f))
        raw = f.read_bytes()
        outputs.append((rel, f, raw, transform(rel, raw)))
    for rel, f, raw, output in outputs:
        if not check: f.write_bytes(output)
        print("SANDIUM_DEFERRED_OMNIBOX_PREWARM", rel, sha256(raw).hexdigest(), sha256(output).hexdigest(), flush=True)

def selftest(folder):
    for rel in PRE:
        data = (folder / rel.name).read_bytes()
        output = transform(rel, data)
        assert output != data
        try:
            transform(rel, data+b"\n")
        except ValueError:
            pass
        else:
            raise AssertionError("Unknown preimage admitted")
        if rel == LOCATION:
            prior = once(data.decode("utf-8"), PASTE_ANCHOR, PASTE+PASTE_ANCHOR).encode()
            assert PASTE.encode() in transform(rel, prior)
        print("Reviewed source",rel,git_blob(data),sha256(data).hexdigest(),sha256(output).hexdigest())
    actual = (folder / "AutocompleteCoordinator-production.java").read_bytes()
    assert sha256(actual).hexdigest() == AC_PRODUCTION_SHA and git_blob(actual) == AC_PRODUCTION_BLOB
    actual_out = transform(AUTO, actual)
    # The exact existing IME observer and demand paths must remain byte-for-byte.
    start = actual.index(b"        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {")
    stop = actual.index(b"        LazyConstructionPropertyMcp.create(", start)
    assert actual[start:stop] in actual_out
    print("Reviewed production AutocompleteCoordinator", AC_PRODUCTION_SHA, sha256(actual_out).hexdigest())
    initial_location = (folder / LOCATION.name).read_bytes()
    post_paste = once(initial_location.decode("utf-8"), PASTE_ANCHOR, PASTE+PASTE_ANCHOR).encode()
    print("Reviewed native-paste LocationBarCoordinator", sha256(post_paste).hexdigest(), sha256(transform(LOCATION, post_paste)).hexdigest())
    # Model only the new optional work predicates. The actual production demand path is untouched.
    class State:
        def __init__(self):
            self.destroyed=False; self.native=False; self.attached=True
            self.loading=False; self.requested=False; self.container=False; self.stub=True; self.calls=0
        def demand(self):
            if self.stub:
                self.requested=True; self.calls+=1
        def optional(self):
            if not self.container and not self.requested: self.demand()
        def deferred(self):
            if not self.destroyed and self.native and self.attached and not self.loading:
                self.optional()
    # No speculative work before native.
    q=State(); q.deferred(); assert q.calls==0
    # Cold external tab: active loading prevents both deferred and fallback speculative work.
    q.native=True; q.loading=True; q.deferred(); q.deferred(); assert q.calls==0
    # User focus remains independent while loading.
    q.demand(); assert q.calls==1
    # Deferred callback in-flight and after completion never duplicates user-started inflation.
    q.loading=False; q.deferred(); q.container=True; q.deferred(); assert q.calls==1
    # Normal deferred prewarm, later fallback, already populated container.
    q=State(); q.native=True; q.deferred(); q.deferred(); assert q.calls==1
    # No optional action after destruction or while detached.
    for prop in ("destroyed","attached"):
        q=State(); q.native=True; setattr(q,prop,prop=="destroyed"); q.deferred(); assert q.calls==0
    # User demand before native is not repeated by delayed callbacks.
    q=State(); q.demand(); q.native=True; q.deferred(); assert q.calls==1
    # Stub unavailable: a later genuine attempt is allowed.
    q=State(); q.native=True; q.stub=False; q.deferred(); assert not q.requested
    q.stub=True; q.deferred(); assert q.calls==1
    print("7 lifecycle scenarios and exact/reversible source guards passed; not Android compilation/device proof")

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--check",action="store_true")
    p.add_argument("--self-test", action="store_true")
    a=p.parse_args()
    if a.self_test: selftest(a.root)
    else: stage(a.root,a.check)
