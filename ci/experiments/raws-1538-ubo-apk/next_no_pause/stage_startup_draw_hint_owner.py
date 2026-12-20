#!/usr/bin/env python3
"""Owner-scope the existing legacy startup draw hint on exact v2-generated source."""
import argparse
from pathlib import Path
import difflib
import hashlib
import re
import subprocess

STORE = Path("chrome/android/java/src/org/chromium/chrome/browser/tabmodel/TabPersistentStoreImpl.java")
READER = Path("chrome/android/java/src/org/chromium/chrome/browser/ui/AppLaunchDrawBlocker.java")
PIN = "32f30d4e5d9c31244c6cbd53433bdf4320439595aff6943c2d1ac9a5a890e145"

METHOD_BEFORE = """    private TabModelSelectorMetadata extractTabMetadata() throws IOException {
"""
OWNER = """    // Archived and shadow stores serialize their own model, not the next tabbed window's UI.
    private boolean ownsStartupDrawHint() {
        return mIsAuthoritative && mOrchestratorType == TabOrchestratorType.TABBED;
    }

"""
CALLS_BEFORE = """        if (!sandiumCanTraceHint() || sSandiumPrefRemainingWrites == 0) {
            return extractTabMetadataFromSelector(
                    mTabModelSelector, tabsToRestore, mPersistencePolicy.isRecreating());
        }
        final @Nullable String previousRole = sSandiumPrefWriterRole;
        sSandiumPrefWriterRole = sandiumLegacyPrefWriterRole();
        try {
            return extractTabMetadataFromSelector(
                    mTabModelSelector, tabsToRestore, mPersistencePolicy.isRecreating());
        } finally {
            sSandiumPrefWriterRole = previousRole;
        }
"""
CALLS_AFTER = """        final boolean writeDrawHint = ownsStartupDrawHint();
        if (!sandiumCanTraceHint() || sSandiumPrefRemainingWrites == 0) {
            return extractTabMetadataFromSelector(
                    mTabModelSelector, tabsToRestore, mPersistencePolicy.isRecreating(),
                    writeDrawHint);
        }
        final @Nullable String previousRole = sSandiumPrefWriterRole;
        sSandiumPrefWriterRole = sandiumLegacyPrefWriterRole();
        try {
            return extractTabMetadataFromSelector(
                    mTabModelSelector, tabsToRestore, mPersistencePolicy.isRecreating(),
                    writeDrawHint);
        } finally {
            sSandiumPrefWriterRole = previousRole;
        }
"""
PUBLIC_EXTRACT = """    @VisibleForTesting
    public static TabModelSelectorMetadata extractTabMetadataFromSelector(
            TabModelSelector selector,
            @Nullable List<TabRestoreDetails> tabsBeingRestored,
            boolean isRecreating) {
"""
EXTRACT_AFTER = PUBLIC_EXTRACT + """        // Retain the explicit test-fixture entry point. Production passes verified ownership.
        return extractTabMetadataFromSelector(
                selector, tabsBeingRestored, isRecreating, /* writeDrawHint= */ true);
    }

    private static TabModelSelectorMetadata extractTabMetadataFromSelector(
            TabModelSelector selector,
            @Nullable List<TabRestoreDetails> tabsBeingRestored,
            boolean isRecreating,
            boolean writeDrawHint) {
"""
CALL_WRITE = """        // TODO(https://crbug.com/445197903): This is a modification to shared prefs that may not be
        // correct if this store isn't authoritative. Move this into an observer.
        saveTabModelPrefs(activeTabId, activeTabState);
"""
CALL_WRITE_AFTER = """        saveTabModelPrefs(activeTabId, activeTabState, writeDrawHint);
"""
SAVE = """    @VisibleForTesting
    public static void saveTabModelPrefs(
            @TabId int activeTabId, @ActiveTabState int activeTabState) {
        // Always override the existing value in case there is no active tab.
        SharedPreferences.Editor editor = ChromeSharedPreferences.getInstance().getEditor();
        editor.putInt(ChromePreferenceKeys.TABMODEL_ACTIVE_TAB_ID, activeTabId);
        editor.putInt(ChromePreferenceKeys.APP_LAUNCH_LAST_KNOWN_ACTIVE_TAB_STATE, activeTabState);
        editor.apply();
        sandiumTraceHintApplied(activeTabState);
    }
"""
SAVE_AFTER = """    @VisibleForTesting
    public static void saveTabModelPrefs(
            @TabId int activeTabId, @ActiveTabState int activeTabState) {
        // Seed both values for explicit test fixtures, never used by production callers.
        saveTabModelPrefs(activeTabId, activeTabState, /* writeDrawHint= */ true);
    }

    private static void saveTabModelPrefs(
            @TabId int activeTabId, @ActiveTabState int activeTabState, boolean writeDrawHint) {
        // Keep the legacy restore-ID write/Editor.apply cadence exactly as before.
        SharedPreferences.Editor editor = ChromeSharedPreferences.getInstance().getEditor();
        editor.putInt(ChromePreferenceKeys.TABMODEL_ACTIVE_TAB_ID, activeTabId);
        if (writeDrawHint) {
            editor.putInt(
                    ChromePreferenceKeys.APP_LAUNCH_LAST_KNOWN_ACTIVE_TAB_STATE, activeTabState);
        }
        editor.apply();
        sandiumTraceHintWriteResult(activeTabState, writeDrawHint);
    }
"""
TRACE = """    private static void sandiumTraceHintApplied(@ActiveTabState int state) {
        if (sSandiumPrefRemainingWrites == 0 || !sandiumCanTraceHint()) return;
        final @Nullable String role = sSandiumPrefWriterRole;
        final String label = "SandiumStartupPref.AppliedInMemory."
                + (role == null ? "Unscoped" : role) + "." + sandiumHintStateName(state);
"""
TRACE_AFTER = """    private static void sandiumTraceHintWriteResult(@ActiveTabState int state, boolean wroteHint) {
        if (sSandiumPrefRemainingWrites == 0 || !sandiumCanTraceHint()) return;
        final @Nullable String role = sSandiumPrefWriterRole;
        final String label = (wroteHint ? "SandiumStartupPref.AppliedInMemory."
                                        : "SandiumStartupPref.SkippedDrawHint.")
                + (role == null ? "Unscoped" : role) + "." + sandiumHintStateName(state);
"""
EDITS=((METHOD_BEFORE,OWNER+METHOD_BEFORE),(CALLS_BEFORE,CALLS_AFTER),
       (PUBLIC_EXTRACT,EXTRACT_AFTER),(CALL_WRITE,CALL_WRITE_AFTER),
       (SAVE,SAVE_AFTER),(TRACE,TRACE_AFTER))

KEY = "APP_LAUNCH_LAST_KNOWN_ACTIVE_TAB_STATE"
SOURCE_PATTERN = (
    "extractTabMetadataFromSelector|saveTabModelPrefs|readLastKnownActiveTabStatePref|"
    + KEY + "|TABMODEL_ACTIVE_TAB_CONTENT_STATE"
)
PREFERENCE_KEY_FILES = ("ChromePreferenceKeys.java","ChromePreferenceKeyRegistry.java",
                        "ChromePreferenceRegistry.java","ChromeSharedPreferences.java")

def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def replace_once(s,a,b):
    if s.count(a)!=1:
        raise ValueError("Required exact ownership anchor changed: "+a.strip()[:95])
    return s.replace(a,b,1)


def patch(old):
    if sha(old)!=PIN:
        raise ValueError("Exact post-v2 TabPersistentStoreImpl preimage mismatch: "+sha(old))
    original=s=old.decode("utf-8")
    for a,b in EDITS:
        s=replace_once(s,a,b)
    recovered=s
    for a,b in reversed(EDITS):
        recovered=replace_once(recovered,b,a)
    if recovered!=original:
        raise ValueError("Draw hint owner patch must reverse to exact v2 input")
    return s.encode("utf-8")


def verify_source_callers(rows):
    store_reader=False
    for row in rows:
        file,line,body=row.split(":",2)
        if not line.isdecimal() or not bool(re.search(SOURCE_PATTERN,body)):
            raise ValueError("Unexpected git-grep caller row")
        f=Path(file)
        if f==STORE:
            continue
        if f==READER and "readLastKnownActiveTabStatePref" in body:
            store_reader=True
            continue
        if any(part in ("javatests","junit","java_tests","test","tests") for part in f.parts):
            continue
        if KEY in body and f.name in PREFERENCE_KEY_FILES and not re.search(
            r"\b(?:put|write|remove|get)\w*\s*\(",body
        ):
            continue
        raise ValueError(f"Unaudited production startup-draw hint consumer/writer: {file}:{line}")
    if not store_reader:
        raise ValueError("No exact AppLaunchDrawBlocker read found in tracked Chromium tree")


def audit_tracked(src):
    cmd=["git","-C",str(src),"grep","-n","-w","-E",SOURCE_PATTERN,
         "--","chrome","components"]
    q=subprocess.run(cmd,capture_output=True,encoding="utf-8",timeout=35)
    if q.returncode!=0:
        raise ValueError("Could not audit tracked Chromium startup-draw hint call sites")
    verify_source_callers(q.stdout.splitlines())


def main():
    p=argparse.ArgumentParser()
    p.add_argument("src",type=Path)
    p.add_argument("--check",action="store_true")
    a=p.parse_args()
    f=a.src/STORE
    if f.is_symlink() or not f.is_file():
        raise ValueError("Expected exact plain startup tab store")
    old=f.read_bytes()
    new=patch(old)
    audit_tracked(a.src)
    if a.check:
        print("".join(difflib.unified_diff(old.decode().splitlines(keepends=True),
              new.decode().splitlines(keepends=True), "a/"+STORE.as_posix(),
              "b/"+STORE.as_posix())),end="")
    else:
        if f.read_bytes()!=old:
            raise ValueError("Source changed during ownership stage")
        f.write_bytes(new)
    print(f"SANDIUM_STARTUP_DRAW_HINT_OWNER {STORE.as_posix()} {sha(old)} -> {sha(new)}")

if __name__=="__main__":
    main()
