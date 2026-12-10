#!/usr/bin/env python3
"""Exact post-#1752 extension popup traces and independently gated FinishNative spans."""
import argparse
import os
from pathlib import Path
import tempfile

from stage_cold_owner_trace_1752 import sha, unique

EXT = Path("chrome/browser/ui/android/toolbar/java/src/org/chromium/chrome/browser/toolbar/extensions/ExtensionsMenuCoordinator.java")
ACT = Path("chrome/android/java/src/org/chromium/chrome/browser/ChromeTabbedActivity.java")
EXT_HASH = "2709dee09abf0a9bb480593cdc4c937153b25819103d666dc9bc5678f77131ed"
EXT_FIELD = "    private final View mContentView;\n"
EXT_FIELD_REPLACE = EXT_FIELD + "    private static int sSandiumColdMenuSpansRemaining = 4;\n"
EXT_LINE = "        mContentView = LayoutInflater.from(mContext).inflate(R.layout.extensions_menu, null, false);\n"
EXT_REPLACE = """        final boolean sandiumColdMenuTrace =
                sSandiumColdMenuSpansRemaining != 0 && android.os.Trace.isEnabled();
        if (sandiumColdMenuTrace) {
            sSandiumColdMenuSpansRemaining--;
            android.os.Trace.beginSection("SandiumColdUi.ExtensionsMenu.MainInflate");
        }
        try {
            mContentView = LayoutInflater.from(mContext).inflate(R.layout.extensions_menu, null, false);
        } finally {
            if (sandiumColdMenuTrace) android.os.Trace.endSection();
        }
"""
ACT_BLOCK = """            super.finishNativeInitialization();
            installRawSChevronTabsGesture();
            getWindow().getDecorView().post(this::flushSandiumTabSwitcherRequest);

            TabbedStartupCoordinator.onNativeInitialized(originalProfile);
"""
ACT_REPLACE = """            try (var ignored =
                    SandiumStartupATraceSpan.start("SandiumColdUi.FinishNative.Super")) {
                super.finishNativeInitialization();
            }
            try (var ignored =
                    SandiumStartupATraceSpan.start("SandiumColdUi.FinishNative.InstallChevron")) {
                installRawSChevronTabsGesture();
            }
            getWindow().getDecorView().post(this::flushSandiumTabSwitcherRequest);
            try (var ignored =
                    SandiumStartupATraceSpan.start("SandiumColdUi.FinishNative.TabbedCoordinator")) {
                TabbedStartupCoordinator.onNativeInitialized(originalProfile);
            }
"""
PROBE = "    private static final class SandiumStartupATraceSpan implements AutoCloseable {\n"

def extension(before):
    if sha(before) != EXT_HASH:
        raise ValueError("ExtensionsMenuCoordinator full-byte pin mismatch or already staged")
    old = before.decode()
    out = unique(unique(old, EXT_FIELD, EXT_FIELD_REPLACE), EXT_LINE, EXT_REPLACE)
    if unique(unique(out, EXT_REPLACE, EXT_LINE), EXT_FIELD_REPLACE, EXT_FIELD) != old:
        raise ValueError("Extension popup stage not byte reversible")
    return out.encode()

def activity(before):
    old = before.decode()
    if old.count(PROBE) != 1:
        raise ValueError("Expected exact ATrace helper from #1752")
    entry = "    public void finishNativeInitialization() {\n"
    end = old.index("\n    }\n", old.index(entry)) + len("\n    }\n")
    start = old.index(entry)
    part = old[start:end]
    if old.count(ACT_BLOCK) != 1 or part.count(ACT_BLOCK) != 1:
        raise ValueError("FinishNative exact statement block mismatch or already staged")
    out = unique(old, ACT_BLOCK, ACT_REPLACE)
    if unique(out, ACT_REPLACE, ACT_BLOCK) != old:
        raise ValueError("FinishNative stage not byte reversible")
    return out.encode()

def stage(root, part, apply):
    root = root.resolve(strict=True)
    rel, morph = {"extension": (EXT, extension), "finish": (ACT, activity)}[part]
    f = root / rel
    if f.is_symlink() or not f.is_file() or f.resolve(strict=True) != f:
        raise ValueError(f"{rel}: expected nonsymlink regular file")
    before = f.read_bytes()
    after = morph(before)
    if apply:
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(dir=f.parent, prefix=".cold-ui-", delete=False) as t:
                tmp = Path(t.name)
                t.write(after)
                t.flush()
                os.fsync(t.fileno())
            os.chmod(tmp, f.stat().st_mode & 0o777)
            if f.read_bytes() != before:
                raise ValueError("Source changed during staging")
            os.replace(tmp, f)
        finally:
            if tmp:
                tmp.unlink(missing_ok=True)
    print("COLD_UI_TRACE", part, "applied=" + str(apply), "pre=" + sha(before), "post=" + sha(after))

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("part", choices=["extension", "finish"])
    p.add_argument("--apply", action="store_true")
    a = p.parse_args()
    stage(a.root, a.part, a.apply)
