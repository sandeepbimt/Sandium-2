#!/usr/bin/env python3
"""Trace-only diagnostics for the legacy next-cold-tab hint and store ownership."""

import argparse
import difflib
import hashlib
from pathlib import Path

BASE = Path("chrome/android/java/src/org/chromium/chrome/browser")
STORE = BASE/"tabmodel/TabPersistentStoreImpl.java"
FACTORY = BASE/"app/tabmodel/TabPersistentStoreFactory.java"
PINS = {
    STORE: "a81acd7fad9a3dad505e863398278b51c35b0dfc9697658a77877f884228fc64",
    FACTORY: "589a0c8111e1d1788b8de0666d8459183ec3f8ff9b132c4360e28d9ae213cd68",
}

HELPER = """    // Test trace: only fixed categories. No IDs, URL, window or profile fields.
    private static @Nullable String sSandiumPrefWriterRole;
    private static @Nullable String sSandiumPrefLastWrite;
    private static @Nullable String sSandiumPrefLastRead;
    private static int sSandiumPrefRemainingWrites = 12;
    private static int sSandiumPrefRemainingReads = 4;

    private static boolean sandiumCanTraceHint() {
        return android.os.Trace.isEnabled()
                && android.os.Looper.myLooper() == android.os.Looper.getMainLooper();
    }

    private @Nullable String sandiumLegacyPrefWriterRole() {
        if (mOrchestratorType == TabOrchestratorType.TABBED) {
            return mIsAuthoritative ? "NormalAuthoritative" : "NormalShadow";
        }
        if (mOrchestratorType == TabOrchestratorType.ARCHIVED) {
            return mIsAuthoritative ? "ArchiveAuthoritative" : "ArchiveShadow";
        }
        return null;
    }

    private static String sandiumHintStateName(@ActiveTabState int state) {
        return switch (state) {
            case ActiveTabState.EMPTY -> "Empty";
            case ActiveTabState.NTP -> "Ntp";
            case ActiveTabState.OTHER -> "Other";
            default -> "Unexpected";
        };
    }

    private static void sandiumTraceHintApplied(@ActiveTabState int state) {
        if (sSandiumPrefRemainingWrites == 0 || !sandiumCanTraceHint()) return;
        final @Nullable String role = sSandiumPrefWriterRole;
        final String label = "SandiumStartupPref.AppliedInMemory."
                + (role == null ? "Unscoped" : role) + "." + sandiumHintStateName(state);
        if (label.equals(sSandiumPrefLastWrite)) return;
        sSandiumPrefLastWrite = label;
        --sSandiumPrefRemainingWrites;
        android.os.Trace.beginSection(label);
        android.os.Trace.endSection();
    }

    private static void sandiumTraceHintRead(boolean present, @ActiveTabState int state) {
        if (sSandiumPrefRemainingReads == 0) return;
        final String label = "SandiumStartupPref.Read."
                + (present ? "Present." + sandiumHintStateName(state) : "Absent");
        if (label.equals(sSandiumPrefLastRead)) return;
        sSandiumPrefLastRead = label;
        --sSandiumPrefRemainingReads;
        android.os.Trace.beginSection(label);
        android.os.Trace.endSection();
    }

"""

METHOD = """    private TabModelSelectorMetadata extractTabMetadata() throws IOException {
"""
RETURN = """        return extractTabMetadataFromSelector(
                mTabModelSelector, tabsToRestore, mPersistencePolicy.isRecreating());
"""
SCOPED_RETURN = """        if (!sandiumCanTraceHint() || sSandiumPrefRemainingWrites == 0) {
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
WRITE = """        editor.putInt(ChromePreferenceKeys.APP_LAUNCH_LAST_KNOWN_ACTIVE_TAB_STATE, activeTabState);
        editor.apply();
"""
READ = """    public static @ActiveTabState int readLastKnownActiveTabStatePref() {
        return ChromeSharedPreferences.getInstance()
                .readInt(
                        ChromePreferenceKeys.APP_LAUNCH_LAST_KNOWN_ACTIVE_TAB_STATE,
                        ActiveTabState.EMPTY);
    }
"""
READ_TRACE = """    public static @ActiveTabState int readLastKnownActiveTabStatePref() {
        var preferences = ChromeSharedPreferences.getInstance();
        final @ActiveTabState int state =
                preferences.readInt(
                        ChromePreferenceKeys.APP_LAUNCH_LAST_KNOWN_ACTIVE_TAB_STATE,
                        ActiveTabState.EMPTY);
        if (sandiumCanTraceHint() && sSandiumPrefRemainingReads != 0) {
            sandiumTraceHintRead(
                    preferences.contains(ChromePreferenceKeys.APP_LAUNCH_LAST_KNOWN_ACTIVE_TAB_STATE),
                    state);
        }
        return state;
    }
"""
FACTORY_CLASS = "public class TabPersistentStoreFactory {\n"
FACTORY_HELPER = """
    // Test trace: one instance-level category per backend/orchestrator combination.
    private static int sSandiumStartupBackendMask;

    private static void sandiumTraceStartupBackend(
            @TabOrchestratorType int orchestratorType, @StoreType int backend) {
        if (!android.os.Trace.isEnabled()
                || android.os.Looper.myLooper() != android.os.Looper.getMainLooper()) {
            return;
        }
        boolean normal = orchestratorType == TabOrchestratorType.TABBED;
        if (!normal && orchestratorType != TabOrchestratorType.ARCHIVED) return;
        boolean legacy = backend == StoreType.LEGACY;
        if (!legacy && backend != StoreType.TAB_STATE_STORE) return;
        int bit = 1 << ((normal ? 0 : 2) + (legacy ? 0 : 1));
        if ((sSandiumStartupBackendMask & bit) != 0) return;
        sSandiumStartupBackendMask |= bit;
        final String label = normal
                ? (legacy ? "SandiumStartupPref.Backend.Normal.Legacy"
                          : "SandiumStartupPref.Backend.Normal.TabStateStore")
                : (legacy ? "SandiumStartupPref.Backend.Archive.Legacy"
                          : "SandiumStartupPref.Backend.Archive.TabStateStore");
        android.os.Trace.beginSection(label);
        android.os.Trace.endSection();
    }
"""
FACTORY_CALL = """        recordStoreTypeHistogram("Tabs.TabPersistentStore.AuthoritativeStoreType", storeType);
"""

def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def once(s, a, b):
    if s.count(a) != 1:
        raise ValueError(f"Expected unique protected source anchor: {a.strip()[:95]}")
    return s.replace(a, b, 1)


STORE_EDITS = (
    (METHOD, HELPER + METHOD),
    (RETURN, SCOPED_RETURN),
    (WRITE, WRITE + "        sandiumTraceHintApplied(activeTabState);\n"),
    (READ, READ_TRACE),
)
FACTORY_EDITS = (
    (FACTORY_CLASS, FACTORY_CLASS + FACTORY_HELPER),
    (FACTORY_CALL, FACTORY_CALL + "        sandiumTraceStartupBackend(orchestratorType, storeType);\n"),
)


def patch(rel, before):
    if digest(before) != PINS[rel]:
        raise ValueError(f"{rel}: exact observed preimage hash mismatch {digest(before)}")
    orig = before.decode("utf-8")
    s = orig
    edits = STORE_EDITS if rel == STORE else FACTORY_EDITS
    for a, b in edits:
        s = once(s, a, b)
    recovered = s
    for a, b in reversed(edits):
        recovered = once(recovered, b, a)
    if recovered != orig:
        raise ValueError("Diagnostic diff must be exactly reversible")
    return s.encode("utf-8")


def main():
    p=argparse.ArgumentParser()
    p.add_argument("src",type=Path)
    p.add_argument("--check",action="store_true")
    a=p.parse_args()
    changes=[]
    for rel in PINS:
        f=a.src/rel
        if f.is_symlink() or not f.is_file():
            raise ValueError(f"Expected plain pinned source: {rel}")
        old=f.read_bytes()
        changes.append((f,rel,old,patch(rel,old)))
    for f,rel,old,new in changes:
        if a.check:
            x=rel.as_posix()
            print("".join(difflib.unified_diff(
                old.decode().splitlines(keepends=True),new.decode().splitlines(keepends=True),
                f"a/{x}",f"b/{x}")),end="")
        else:
            if f.read_bytes()!=old:
                raise ValueError("Source changed during local trace staging")
            f.write_bytes(new)
        print(f"SANDIUM_STARTUP_PREF_TRACE {rel.as_posix()} {digest(old)} -> {digest(new)}")

if __name__=="__main__":
    main()
