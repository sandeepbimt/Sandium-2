"""One stock uBlock permission offer from the completed fresh Sandium launcher setup."""
from hashlib import sha256
from pathlib import Path

from stage_bundled_ubo_toggle_ui import (
    WELCOME, STRINGS, UI, BACKEND, IMPL, once,
)

APP = "chrome/android/java/src/org/chromium/chrome/browser/"
FIRST = APP + "firstrun/FirstRunActivity.java"
TAB = APP + "ChromeTabbedActivity.java"

STRINGS_NEW = """    <string name="sandium_ubo_first_run_disclosure">Block ads for faster browsing. Requires browser approval.</string>
"""

# The baton is not persisted and is never read from an Intent. Only genuinely
# completed, eligible Sandium launcher setup can create it.
FRAGMENT_BATON = """    private static final String UBLOCK_CHOICE_KEY = "sandium_welcome_ubo_requested";
    private static final long UBLOCK_HANDOFF_MS = 8_000;
    private static @Nullable Profile sUblockHandoffProfile;
    private static long sUblockHandoffDeadline;
    private boolean mWelcomeUblockPreapproval;
    private boolean mWelcomeUblockRequested = true;
    private android.widget.@Nullable CompoundButton mWelcomeUblockChoiceControl;
    private @Nullable TextView mWelcomeUblockChoiceStatus;

    static void armFirstRunUblock(Profile profile) {
        if (!ExtensionUi.canOfferFirstRunUblockInstall(profile)) return;
        sUblockHandoffProfile = profile;
        sUblockHandoffDeadline = android.os.SystemClock.uptimeMillis() + UBLOCK_HANDOFF_MS;
    }

    static void cancelFirstRunUblock(Profile profile) {
        if (sUblockHandoffProfile == profile) sUblockHandoffProfile = null;
    }

    /** Called only by the browser's first zero-tabs startup path, never on a restored tab. */
    public static long takeFirstRunUblockHandoff(Profile profile) {
        if (sUblockHandoffProfile != profile) return 0;
        sUblockHandoffProfile = null;
        return sUblockHandoffDeadline > android.os.SystemClock.uptimeMillis()
                ? sUblockHandoffDeadline : 0;
    }

"""

FRAGMENT_CARD = """        mWelcomeUblockChoiceControl = control;
        mWelcomeUblockChoiceStatus = status;
        if (mWelcomeUblockPreapproval) {
            renderWelcomeUblockPreapproval(control, status);
            return;
        }
"""

FRAGMENT_READINESS = """    private void renderWelcomeUblockPreapproval(
            android.widget.CompoundButton control, TextView status) {
        status.setText(R.string.sandium_ubo_first_run_disclosure);
        status.setVisibility(View.VISIBLE);
        control.setContentDescription(getString(R.string.sandium_ubo_toggle_title));
        control.setOnCheckedChangeListener(null);
        control.setEnabled(true);
        control.setChecked(mWelcomeUblockRequested);
        control.setOnCheckedChangeListener((view, enabled) -> {
            if (!mConfirmed && !mAdsWritePending && mCountdownEnd == 0) {
                // This is only a choice to see the stock prompt, not an install approval.
                mWelcomeUblockRequested = enabled;
            }
        });
    }

"""

FACADE_API = """    public static boolean canOfferFirstRunUblockInstall(Profile profile) {
        return sBackend != null && sBackend.canOfferFirstRunUblockInstall(profile);
    }

    public static boolean requestFirstRunUblockInstall(Profile profile, WebContents contents) {
        return sBackend != null && sBackend.requestFirstRunUblockInstall(profile, contents);
    }

"""

BACKEND_API = """    default boolean canOfferFirstRunUblockInstall(Profile profile) {
        return false;
    }

    default boolean requestFirstRunUblockInstall(Profile profile, WebContents contents) {
        return false;
    }

"""

IMPL_API = """    @Override
    public boolean canOfferFirstRunUblockInstall(Profile profile) {
        return ExtensionUtilBridge.canOfferFirstRunUblockInstall(profile);
    }

    @Override
    public boolean requestFirstRunUblockInstall(Profile profile, WebContents contents) {
        return ExtensionUtilBridge.requestFirstRunUblockInstall(profile, contents);
    }

"""

TAB_START = """        Tab startupTab = getTabCreator(incognito).launchUrl(url, TabLaunchType.FROM_STARTUP);
        long ublockDeadline = RawSSetupFirstRunFragment.takeFirstRunUblockHandoff(profile);
        if (ublockDeadline > 0 && !incognito && startupTab != null
                && !startupTab.isIncognito() && UrlUtilities.isNtpUrl(new GURL(url))) {
            mFirstRunUblockInitialTab = startupTab;
            mFirstRunUblockDeadline = ublockDeadline;
            getWindow().getDecorView().postDelayed(() -> {
                if (mFirstRunUblockInitialTab == startupTab) mFirstRunUblockInitialTab = null;
            }, Math.max(0, ublockDeadline - SystemClock.uptimeMillis()));
            observeRawSSetupHome();
        }
"""

# Reuse the trusted, already foreground-and-NTP-gated Home pre-draw observer.
# The native job revalidates the tab/document/deadline before requesting the
# standard permission; Java never uses the verified explicit install path.
TAB_DELIVER = """        var initialTab = mFirstRunUblockInitialTab;
        mFirstRunUblockInitialTab = null; // Consume before invoking native; no retry.
        var prefs = org.chromium.base.ContextUtils.getAppSharedPreferences();
        if (prefs == null) return;
        if (!prefs.getBoolean(RawSSetupFirstRunFragment.RESTART_PENDING, false)
                && initialTab != null && initialTab == getActivityTab()
                && !initialTab.isDestroyed() && !initialTab.isIncognito()
                && SystemClock.uptimeMillis() < mFirstRunUblockDeadline
                && UrlUtilities.isNtpUrl(initialTab.getUrl())) {
            var contents = initialTab.getWebContents();
            if (contents != null && !contents.isDestroyed()) {
                org.chromium.chrome.browser.ui.extensions.ExtensionUi
                        .requestFirstRunUblockInstall(initialTab.getProfile(), contents);
            }
        }
"""

def welcome(s):
    s = once(s,
             "import org.chromium.chrome.browser.settings.RawsGlobalShieldSheet.UblockToggle;\n",
             "import org.chromium.chrome.browser.settings.RawsGlobalShieldSheet.UblockToggle;\n"
             "import org.chromium.chrome.browser.ui.extensions.ExtensionUi;\n")
    anchor = "    private @Nullable UblockToggle mWelcomeUblockToggle;\n"
    s = once(s, anchor, anchor + FRAGMENT_BATON)
    # Native eligibility and the personal launcher owner are both required.
    s = once(s, "        mProfile = profile;\n", """        mProfile = profile;
        mWelcomeUblockPreapproval = host.canFinishSandiumLauncherSetupWithoutGoogleTerms()
                && ExtensionUi.canOfferFirstRunUblockInstall(profile);
        mWelcomeUblockRequested = state == null || state.getBoolean(UBLOCK_CHOICE_KEY, true);
""")
    s = once(s, "        super.onSaveInstanceState(state);\n",
             "        super.onSaveInstanceState(state);\n"
             "        state.putBoolean(UBLOCK_CHOICE_KEY, mWelcomeUblockRequested);\n")
    s = once(s, "        mConfirmed = true;\n        mTermsConsentForSetup = false;\n"
             "        delegate.advanceToNextPage();",
             "        mConfirmed = true;\n        mTermsConsentForSetup = false;\n"
             "        if (mWelcomeUblockPreapproval && mWelcomeUblockRequested && !restartNeeded()) {\n"
             "            activity.noteFirstRunUblockChoice(profile);\n"
             "        }\n"
             "        delegate.advanceToNextPage();")
    s = once(s, "        var toggle = new UblockToggle(profile, control, status,\n",
             FRAGMENT_CARD + "        var toggle = new UblockToggle(profile, control, status,\n")
    s = once(s, "    private void refreshWelcomeUblockCard() {\n",
             FRAGMENT_READINESS + """    private void refreshWelcomeUblockCard() {
        var profile = mProfile;
        var control = mWelcomeUblockChoiceControl;
        var status = mWelcomeUblockChoiceStatus;
        if (!mWelcomeUblockPreapproval && profile != null && control != null && status != null
                && isResumed() && !mConfirmed && !mAdsWritePending && mCountdownEnd == 0
                && getActivity() instanceof FirstRunActivity activity
                && activity.canFinishSandiumLauncherSetupWithoutGoogleTerms()
                && ExtensionUi.canOfferFirstRunUblockInstall(profile)) {
            // Extension System readiness may arrive after the first Welcome draw.
            // The choice is only armed after this disclosure has been bound.
            var previous = mWelcomeUblockToggle;
            mWelcomeUblockToggle = null;
            if (previous != null) previous.close();
            mWelcomeUblockPreapproval = true;
            renderWelcomeUblockPreapproval(control, status);
            return;
        }
""")
    s = once(s, "    public void onDestroyView() {\n",
             "    public void onDestroyView() {\n"
             "        var choice = mWelcomeUblockChoiceControl;\n"
             "        if (choice != null) choice.setOnCheckedChangeListener(null);\n"
             "        mWelcomeUblockChoiceControl = null;\n"
             "        mWelcomeUblockChoiceStatus = null;\n")

    return s


def first(s):
    anchor = "    private boolean mSandiumLauncherSetupSaved;\n"
    s = once(s, anchor, anchor + "    private @Nullable Profile mFirstRunUblockChoice;\n")
    anchor = "    /** Personal Sandium launcher setup has no Google account or terms step. */"
    s = once(s, anchor, """    void noteFirstRunUblockChoice(Profile profile) {
        if (mSandiumLauncherSetupSaved && isRawSSetupCurrent()) mFirstRunUblockChoice = profile;
    }

""" + anchor)
    anchor = "        FirstRunFlowSequencer.markFlowAsCompleted(!sandiumSetup);\n"
    s = once(s, anchor, anchor + """        var ublockChoice = mFirstRunUblockChoice;
        mFirstRunUblockChoice = null;
        if (sandiumSetup && ublockChoice != null) {
            RawSSetupFirstRunFragment.armFirstRunUblock(ublockChoice);
        }
""")
    s = once(s, "        launchPendingIntentAndFinish();\n    }\n\n    @Override\n    public void exitFirstRun() {",
             "        launchPendingIntentAndFinish(ublockChoice);\n    }\n\n    @Override\n    public void exitFirstRun() {")
    anchor = "    private void launchPendingIntentAndFinish() {\n        if (!sendFirstRunCompleteIntent()) {\n"
    s = once(s, anchor, """    private void launchPendingIntentAndFinish() {
        launchPendingIntentAndFinish(null);
    }

    private void launchPendingIntentAndFinish(@Nullable Profile ublockChoice) {
        if (!sendFirstRunCompleteIntent()) {
            if (ublockChoice != null) RawSSetupFirstRunFragment.cancelFirstRunUblock(ublockChoice);
""")
    return s


def tab(s):
    s = once(s, "    private boolean mPendingInitialTabCreation;\n",
             "    private boolean mPendingInitialTabCreation;\n"
             "    private @Nullable Tab mFirstRunUblockInitialTab;\n"
             "    private long mFirstRunUblockDeadline;\n")
    s = once(s, "        getTabCreator(incognito).launchUrl(url, TabLaunchType.FROM_STARTUP);\n",
             TAB_START)
    s = once(s, "    public void onNewIntent(Intent intent) {\n",
             "    public void onNewIntent(Intent intent) {\n        mFirstRunUblockInitialTab = null;\n")
    s = once(s, "    @Override\n    public void onPauseWithNative() {\n",
             "    @Override\n    public void onUserInteraction() {\n"
             "        mFirstRunUblockInitialTab = null;\n"
             "        super.onUserInteraction();\n    }\n\n"
             "    @Override\n    public void onPauseWithNative() {\n")
    s = once(s, "    public void onPauseWithNative() {\n",
             "    public void onPauseWithNative() {\n        mFirstRunUblockInitialTab = null;\n")
    s = once(s, "        if (prefs == null || !prefs.getBoolean(RawSSetupFirstRunFragment.RESTART_PENDING, false)) return;\n",
             """        boolean restart = prefs != null
                && prefs.getBoolean(RawSSetupFirstRunFragment.RESTART_PENDING, false);
        if (!restart && mFirstRunUblockInitialTab == null) return;
""")
    s = once(s, "        var prefs = org.chromium.base.ContextUtils.getAppSharedPreferences();\n"
             "        if (prefs == null) return;\n"
             "        if (prefs.getBoolean(RawSSetupFirstRunFragment.RESTART_PENDING, false)) {",
             TAB_DELIVER + "        if (prefs.getBoolean(RawSSetupFirstRunFragment.RESTART_PENDING, false)) {")
    return s


def transform(name,s):
    if name == WELCOME: return welcome(s)
    if name == FIRST: return first(s)
    if name == TAB: return tab(s)
    if name == STRINGS: return once(s, "</resources>", STRINGS_NEW + "</resources>")
    if name == UI:
        a = "    public static int getBundledUblockState(Profile profile) {"
        return once(s,a,FACADE_API+a)
    if name == BACKEND:
        a = "    default int getBundledUblockState(Profile profile) {"
        return once(s,a,BACKEND_API+a)
    if name == IMPL:
        a = "    @Override\n    public int getBundledUblockState(Profile profile) {"
        return once(s,a,IMPL_API+a)
    raise ValueError("Unrecognized first-run uBlock target: " + name)


def stage(src):
    src = Path(src)
    edited = {}
    for name in (WELCOME,FIRST,TAB,STRINGS,UI,BACKEND,IMPL):
        p=src/name
        if p.is_symlink() or not p.is_file():
            raise ValueError("Invalid first-run uBlock source: " + name)
        raw = p.read_text()
        if name == STRINGS and sha256(raw.encode()).hexdigest() != "be7b6c9cdc611476679d08f56036e0af70802cdacfb6abff0671eb78df6ff7fd":
            raise ValueError("Expected reviewed uBlock Lens resources before first setup")
        edited[p] = transform(name, raw)
        if name == STRINGS and sha256(edited[p].encode()).hexdigest() != "281d2d31b62733553d4d0946bb938f949fa7b1c61ce5318b686ad0a195bb3372":
            raise ValueError("Wrong reviewed uBlock first-setup resource result")
    for p,value in edited.items():
        p.write_text(value)
