#!/usr/bin/env python3
"""Trace only: predicted normal tab class versus actual selection and release."""

import argparse
import difflib
import hashlib
from pathlib import Path

BASE = Path("chrome/android/java/src/org/chromium/chrome/browser")
DRAW = BASE / "ui/AppLaunchDrawBlocker.java"
CTA = BASE / "ChromeTabbedActivity.java"
# Input AppLaunch is the exact postimage of the signed #1878 predicate-only stage.
DRAW_INPUT = "2b044c6c1eb35846ee8651464793ecbaac7d41e8e4f164b5d0a464949a09f779"
# Pinned Chromium 52bdd21723d5db0c9ab11716d38feac74828cf84 after the existing
# startup intent overlay and reviewed stage_pre_traversal_atrace.py transformations.
# Exact generated initializeState + unchanged createInitialTab method digest gates
# allow unrelated generated overlays outside these methods, never changed startup semantics.
INIT = (
    "    public void initializeState() {",
    "    private void recordFirstAppLaunchTimestampIfNeeded() {",
    "0e63628d509c7735cd61ad6db754ba51152461fc789bb448fecbbe563ba1de61",
)
CREATE = (
    "    private void createInitialTab() {",
    "    private void recordExternalIntentSourceUMA(Intent intent) {",
    "751417ce2f1ec0b94b6087ba90d84653204013198ad8f46fb4390fd1b73486e1",
)

DRAW_FIELD = """    // One trace marker per Activity; this records only a normal-model predictor enum.
    private boolean mSandiumInitialHintTraced;
"""
DRAW_HINT = """        if (!mSandiumInitialHintTraced && android.os.Trace.isEnabled()) {
            mSandiumInitialHintTraced = true;
            final String marker;
            switch (tabState) {
                case ActiveTabState.EMPTY:
                    marker = "SandiumInitRole.Hint.Empty";
                    break;
                case ActiveTabState.NTP:
                    marker = "SandiumInitRole.Hint.Ntp";
                    break;
                case ActiveTabState.OTHER:
                    marker = "SandiumInitRole.Hint.Other";
                    break;
                default:
                    marker = "SandiumInitRole.Hint.Unrecognized";
                    break;
            }
            android.os.Trace.beginSection(marker);
            android.os.Trace.endSection();
        }
"""

CTA_HELPER = """
    // Fixed categories only, no URL, tab/profile ID, or private-tab state in the trace.
    private enum SandiumInitialRole {
        RESTORE_ENTER("SandiumInitRole.Normal.RestoreEnter"),
        RESTORE_RETURN("SandiumInitRole.Normal.RestoreReturn"),
        SELECTED_EMPTY("SandiumInitRole.Normal.SelectedEmpty"),
        SELECTED_REGULAR_WEB("SandiumInitRole.Normal.SelectedRegularWeb"),
        SELECTED_REGULAR_OTHER("SandiumInitRole.Normal.SelectedRegularOther"),
        SELECTED_WEB_UI_NTP("SandiumInitRole.Normal.SelectedWebUiNtp"),
        SELECTED_NATIVE_NTP_PENDING("SandiumInitRole.Normal.SelectedNativeNtpPending"),
        SELECTED_NATIVE_NTP_READY("SandiumInitRole.Normal.SelectedNativeNtpReady"),
        PARTNER_WAIT("SandiumInitRole.Normal.PartnerHomeWait"),
        PARTNER_CALLBACK("SandiumInitRole.Normal.PartnerHomeCallbackOrTimeout"),
        INITIAL_NTP("SandiumInitRole.Normal.CreatedNtp"),
        INITIAL_NON_NTP("SandiumInitRole.Normal.CreatedNonNtp"),
        RELEASE_IMMEDIATE("SandiumInitRole.Normal.ReleaseImmediate"),
        RELEASE_CONTENT_OBSERVER("SandiumInitRole.Normal.ReleaseContentObserver"),
        RELEASE_INITIAL_CREATION("SandiumInitRole.Normal.ReleaseInitialCreation");

        final String marker;

        SandiumInitialRole(String marker) {
            this.marker = marker;
        }
    }

    private int mSandiumInitialRoleTraceMask;

    private boolean canTraceSandiumRegularInitialModel() {
        return android.os.Trace.isEnabled()
                && mSupportedProfileType != SupportedProfileType.OFF_THE_RECORD
                && !mTabModelSelector.isIncognitoSelected();
    }

    private void traceSandiumInitialRole(SandiumInitialRole role) {
        final int bit = 1 << role.ordinal();
        if ((mSandiumInitialRoleTraceMask & bit) != 0) return;
        mSandiumInitialRoleTraceMask |= bit;
        android.os.Trace.beginSection(role.marker);
        android.os.Trace.endSection();
    }

    private void traceSandiumSelectedRegularTab(Tab tab, boolean ntp, boolean webUiNtp) {
        if (ntp) {
            traceSandiumInitialRole(
                    webUiNtp ? SandiumInitialRole.SELECTED_WEB_UI_NTP
                            : tab.isNativePage() ? SandiumInitialRole.SELECTED_NATIVE_NTP_READY
                                                : SandiumInitialRole.SELECTED_NATIVE_NTP_PENDING);
            return;
        }
        GURL url = tab.getUrl();
        if (url.isEmpty()) {
            traceSandiumInitialRole(SandiumInitialRole.SELECTED_EMPTY);
        } else {
            String scheme = url.getScheme();
            traceSandiumInitialRole(
                    ("http".equals(scheme) || "https".equals(scheme))
                            ? SandiumInitialRole.SELECTED_REGULAR_WEB
                            : SandiumInitialRole.SELECTED_REGULAR_OTHER);
        }
    }
"""

# Only insert diagnostic text around pre-existing control-flow lines.
INIT_ADDITIONS = (
    ("""            try (var ignored =
                    SandiumStartupATraceSpan.start("SandiumInit.TabRestore")) {
                mTabModelOrchestrator.restoreTabs(activeTabBeingRestored);
            }
""", """
            if (canTraceSandiumRegularInitialModel()) {
                traceSandiumInitialRole(SandiumInitialRole.RESTORE_ENTER);
            }
%s            if (canTraceSandiumRegularInitialModel()) {
                traceSandiumInitialRole(SandiumInitialRole.RESTORE_RETURN);
            }
""".lstrip("\n")),
    ("                mPendingInitialTabCreation = true;\n", """%s                if (canTraceSandiumRegularInitialModel()) {
                    if (getActivityTab() == null) {
                        traceSandiumInitialRole(SandiumInitialRole.SELECTED_EMPTY);
                    }
                    traceSandiumInitialRole(SandiumInitialRole.PARTNER_WAIT);
                }
"""),
    ("                                        createInitialTab();\n", """                                        if (canTraceSandiumRegularInitialModel()) {
                                            traceSandiumInitialRole(
                                                    SandiumInitialRole.PARTNER_CALLBACK);
                                        }
%s"""),
    ("                assumeNonNull(currentTab);\n", """%s                if (android.os.Trace.isEnabled() && !currentTab.isIncognito()) {
                    traceSandiumSelectedRegularTab(currentTab, isTabNtp, isTabWebUiNtp);
                }
"""),
    ("                                    mAppLaunchDrawBlocker.onActiveTabAvailable();\n", """                                    if (android.os.Trace.isEnabled() && !tab.isIncognito()) {
                                        traceSandiumInitialRole(
                                                SandiumInitialRole.RELEASE_CONTENT_OBSERVER);
                                    }
%s"""),
    ("                } else {\n                    mAppLaunchDrawBlocker.onActiveTabAvailable();\n", """
                } else {
                    if (android.os.Trace.isEnabled() && !currentTab.isIncognito()) {
                        traceSandiumInitialRole(SandiumInitialRole.RELEASE_IMMEDIATE);
                    }
                    mAppLaunchDrawBlocker.onActiveTabAvailable();
""".lstrip("\n")),
)
CREATE_ADDITION = (
    "        mAppLaunchDrawBlocker.onActiveTabAvailable();\n",
    """        if (android.os.Trace.isEnabled() && !incognito) {
            traceSandiumInitialRole(
                    UrlUtilities.isNtpUrl(url) ? SandiumInitialRole.INITIAL_NTP
                                                : SandiumInitialRole.INITIAL_NON_NTP);
            traceSandiumInitialRole(SandiumInitialRole.RELEASE_INITIAL_CREATION);
        }
%s""",
)

def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def only(text, anchor, replacement):
    if text.count(anchor) != 1:
        raise ValueError(f"Expected exactly one source anchor: {anchor.strip()[:80]}")
    return text.replace(anchor, replacement, 1)


def block(text, args):
    start, end, expected = args
    if text.count(start) != 1 or text.count(end) != 1 or text.index(end) <= text.index(start):
        raise ValueError("Startup method boundary absent or ambiguous")
    original = text[text.index(start):text.index(end)]
    if digest(original) != expected:
        raise ValueError(f"Startup method changed: {start.strip()} {digest(original)}")
    return original


def substitute(text, entry):
    anchor, insertion = entry
    return only(text, anchor, insertion % anchor if "%s" in insertion else insertion)


def patches(draw, activity):
    if digest(draw) != DRAW_INPUT:
        raise ValueError("Need exact #1878 AppLaunchDrawBlocker postimage")
    init = block(activity, INIT)
    create = block(activity, CREATE)
    newer = init
    for addition in INIT_ADDITIONS:
        newer = substitute(newer, addition)
    activity = only(activity, init, newer)
    activity = only(activity, create, substitute(create, CREATE_ADDITION))
    anchor = "    private final AppLaunchDrawBlocker mAppLaunchDrawBlocker;\n"
    activity = only(activity, anchor, anchor + CTA_HELPER)
    anchor = "    private int mSandiumDrawGateTraceMask;\n"
    draw = only(draw, anchor, anchor + DRAW_FIELD)
    anchor = (
        "        @ActiveTabState int tabState = "
        "TabPersistentStoreImpl.readLastKnownActiveTabStatePref();\n"
    )
    draw = only(draw, anchor, anchor + DRAW_HINT)
    return draw, activity


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("src", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    files = [args.src / DRAW, args.src / CTA]
    if any(p.is_symlink() or not p.is_file() for p in files):
        raise ValueError("Expected plain generated Chromium source files")
    original = [p.read_bytes().decode("utf-8") for p in files]
    replaced = patches(*original)
    for f, before, after in zip((DRAW, CTA), original, replaced):
        print(f"{f}: {digest(before)} -> {digest(after)}")
        if args.check:
            print("".join(
                difflib.unified_diff(
                    before.splitlines(keepends=True), after.splitlines(keepends=True),
                    f"a/{f.as_posix()}", f"b/{f.as_posix()}",
                )
            ), end="")
    if not args.check:
        for f, after in zip(files, replaced):
            f.write_bytes(after.encode("utf-8"))


if __name__ == "__main__":
    main()
