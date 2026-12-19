#!/usr/bin/env python3
"""Add bounded Android-atrace diagnostics without changing any startup draw gate."""
import argparse
import difflib
import hashlib
from pathlib import Path

DIRECTORY = Path("chrome/android/java/src/org/chromium/chrome/browser/ui")
TARGET = DIRECTORY / "AppLaunchDrawBlocker.java"
LISTENER = DIRECTORY / "ViewDrawBlocker.java"
# Chromium 52bdd21723d5db0c9ab11716d38feac74828cf84, verified before all writes.
BEFORE = "05fb2ad70ecab8016e189ab674ed6adc47706d1a9da99f51d9a4b5fd73836821"
LISTENER_BEFORE = "2e47c31d143c8a9bd681dc389ed1f179831e78f6ed7669e1e5402ad20eb9e463"
AFTER = "2b044c6c1eb35846ee8651464793ecbaac7d41e8e4f164b5d0a464949a09f779"
ANCHOR = "    private final long mStartTime;\n"
HELPER = """    // Android atrace diagnostics only. No tab/profile information is emitted.
    private static final int SANDIUM_DRAW_GATE_INITIAL_TAB = 0;
    private static final int SANDIUM_DRAW_GATE_RECREATION = 1;
    private static final int SANDIUM_DRAW_GATE_INCOGNITO_RESTORE = 2;
    private static final int SANDIUM_DRAW_GATE_TAB_LAYOUT = 3;
    // Two outcomes per predicate per Activity, recorded only while tracing is enabled.
    private int mSandiumDrawGateTraceMask;

    private boolean traceSandiumDrawGate(boolean ready, int gate) {
        final int bit = 1 << (gate * 2 + (ready ? 1 : 0));
        if ((mSandiumDrawGateTraceMask & bit) != 0 || !android.os.Trace.isEnabled()) return ready;
        final String marker;
        switch (gate) {
            case SANDIUM_DRAW_GATE_INITIAL_TAB:
                marker =
                        ready ? "SandiumDrawGate.InitialTab.Ready" : "SandiumDrawGate.InitialTab.Hold";
                break;
            case SANDIUM_DRAW_GATE_RECREATION:
                marker =
                        ready ? "SandiumDrawGate.Recreation.Ready" : "SandiumDrawGate.Recreation.Hold";
                break;
            case SANDIUM_DRAW_GATE_INCOGNITO_RESTORE:
                marker =
                        ready
                                ? "SandiumDrawGate.IncognitoRestore.Ready"
                                : "SandiumDrawGate.IncognitoRestore.Hold";
                break;
            case SANDIUM_DRAW_GATE_TAB_LAYOUT:
                marker =
                        ready ? "SandiumDrawGate.TabLayout.Ready" : "SandiumDrawGate.TabLayout.Hold";
                break;
            default:
                // Trace instrumentation cannot affect an unrecognized predicate.
                return ready;
        }
        mSandiumDrawGateTraceMask |= bit;
        android.os.Trace.beginSection(marker);
        android.os.Trace.endSection();
        return ready;
    }
"""
EDITS = (
    (ANCHOR, ANCHOR + "\n" + HELPER),
    ("                mViewSupplier.get(), () -> !mBlockDrawForIncognitoRestore);",
     """                mViewSupplier.get(),
                () ->
                        traceSandiumDrawGate(
                                !mBlockDrawForIncognitoRestore, SANDIUM_DRAW_GATE_INCOGNITO_RESTORE));"""),
    ("                mViewSupplier.get(), () -> !mBlockDrawForRecreation);",
     """                mViewSupplier.get(),
                () ->
                        traceSandiumDrawGate(
                                !mBlockDrawForRecreation, SANDIUM_DRAW_GATE_RECREATION));"""),
    ("        ViewDrawBlocker.blockViewDrawUntilReady(view, () -> !mBlockDrawForTabLayout);",
     """        ViewDrawBlocker.blockViewDrawUntilReady(
                view, () -> traceSandiumDrawGate(!mBlockDrawForTabLayout, SANDIUM_DRAW_GATE_TAB_LAYOUT));"""),
    ("                    mViewSupplier.get(), () -> !mBlockDrawForInitialTab);",
     """                    mViewSupplier.get(),
                    () ->
                            traceSandiumDrawGate(!mBlockDrawForInitialTab, SANDIUM_DRAW_GATE_INITIAL_TAB));"""),
)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def replace_unique(text, a, b):
    if text.count(a) != 1:
        raise ValueError("Non-unique reviewed predicate anchor: " + repr(a))
    return text.replace(a, b, 1)

def transform(raw):
    if digest(raw) != BEFORE:
        raise ValueError("Post-overlay AppLaunchDrawBlocker does not match verified Chromium preimage")
    text = raw.decode("utf-8")
    for a, b in EDITS:
        text = replace_unique(text, a, b)
    reverse = text
    for a, b in reversed(EDITS):
        reverse = replace_unique(reverse, b, a)
    if reverse.encode("utf-8") != raw:
        raise ValueError("Draw diagnostic is not exactly reversible")
    return text.encode("utf-8")

def stage(root, check=False, show_patch=False):
    root = root.resolve(strict=True)
    a,b = root / TARGET,root / LISTENER
    if any(not p.is_file() or p.is_symlink() or p.resolve(strict=True)!=p for p in (a,b)):
        raise ValueError("Expected two ordinary files in reviewed source paths")
    if digest(b.read_bytes())!=LISTENER_BEFORE:
        raise ValueError("Post-overlay ViewDrawBlocker listener implementation drift")
    before = a.read_bytes()
    after = transform(before)
    if digest(after)!=AFTER:
        raise ValueError("Draw diagnostic postimage drift")
    if show_patch:
        old,new = before.decode("utf-8"),after.decode("utf-8")
        print("diff --git a/"+str(TARGET.as_posix())+" b/"+str(TARGET.as_posix()))
        print("".join(difflib.unified_diff(
            old.splitlines(keepends=True),new.splitlines(keepends=True),
            "a/"+TARGET.as_posix(),"b/"+TARGET.as_posix())),end="")
    elif not check:
        a.write_bytes(after)
    return digest(after)

if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("src",type=Path)
    p.add_argument("--check",action="store_true")
    p.add_argument("--emit-patch",action="store_true")
    ns=p.parse_args()
    post=stage(ns.src,ns.check,ns.emit_patch)
    if not ns.emit_patch: print("SANDIUM_STARTUP_DRAW_PREDICATE_TRACE_READY=1", post)
