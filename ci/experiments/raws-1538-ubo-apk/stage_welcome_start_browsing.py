"""Complete Sandium's own launcher setup without recording Google terms acceptance."""
import hashlib
from pathlib import Path

BASE = 'chrome/android/java/src/org/chromium/chrome/browser/firstrun/'
FRAGMENT = BASE + 'RawSSetupFirstRunFragment.java'
ACTIVITY = BASE + 'FirstRunActivity.java'
SEQUENCER = BASE + 'FirstRunFlowSequencer.java'
PALETTE = 'chrome/android/java/res/values/raws_welcome_palette.xml'
INPUTS = {
    FRAGMENT: '692f5ddfafc8bcaf97eb8e85d8c0fb4a06fbd1a7feb12939fce445239b601c5c',
    ACTIVITY: '7558f625125ac33d4e13c89045d1def0b68d7c02d95af702258a7eeb86cb6be3',
    SEQUENCER: '58f5040029360f1828c6f9dfecc792641ebcfadcc91dd1ed38a66eebab8c5e43',
    PALETTE: 'c3146813a97220036e94ddb8aaa40ca9a231d3ff78e83cf9db7c976189ff3b1d',
}


def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Sandium Welcome anchor drift: " + repr(old))
    return s.replace(old, new, 1)


def fragment(s):
    s = once(s, '''        TextView terms = createTermsDisclosure();
        mTermsDisclosure = terms;
        body.addView(terms);''', '''        if (requiresGoogleTermsForThisSetup()) {
            TextView terms = createTermsDisclosure();
            mTermsDisclosure = terms;
            body.addView(terms);
        }''')
    s = once(s, '    private TextView createTermsDisclosure() {', '''    private boolean requiresGoogleTermsForThisSetup() {
        return !FirstRunUtils.isFirstRunEulaAccepted()
                && (!(getActivity() instanceof FirstRunActivity activity)
                        || !activity.canFinishSandiumLauncherSetupWithoutGoogleTerms());
    }

    private TextView createTermsDisclosure() {''')
    if s.count('boolean requiresConsent = !FirstRunUtils.isFirstRunEulaAccepted();') != 2:
        raise ValueError("Welcome button and tap must resolve the same disclosure requirement")
    s = s.replace('boolean requiresConsent = !FirstRunUtils.isFirstRunEulaAccepted();',
                  'boolean requiresConsent = requiresGoogleTermsForThisSetup();')
    s = once(s, 'return restart ? R.string.raws_setup_restart : R.string.raws_setup_start;',
             'return R.string.raws_setup_start;')
    if s.count('!FirstRunUtils.isFirstRunEulaAccepted() && !mTermsConsentForSetup') != 2:
        raise ValueError("Welcome must check consent at both start and finish")
    s = s.replace('!FirstRunUtils.isFirstRunEulaAccepted() && !mTermsConsentForSetup',
                  'requiresGoogleTermsForThisSetup() && !mTermsConsentForSetup')
    s = once(s, '''        mConfirmed = true;
        mTermsConsentForSetup = false;
        if (!FirstRunUtils.isFirstRunEulaAccepted()) {
            // Explicit agreement, still-current setup, and successful settings writes
            // are all required. Preserve Chromium's single acceptance owner.
            delegate.acceptTermsOfService(/* allowMetricsAndCrashUploading= */ false);
        }
        startQueuedWelcomeUblock(profile);
        delegate.advanceToNextPage();''', '''        if (activity.canFinishSandiumLauncherSetupWithoutGoogleTerms()) {
            if (!activity.markSandiumLauncherSetupSaved()) {
                showSaveFailure();
                return;
            }
        } else if (!FirstRunUtils.isFirstRunEulaAccepted()) {
            // Preserve the old explicit pathway outside Sandium's personal launcher setup.
            delegate.acceptTermsOfService(/* allowMetricsAndCrashUploading= */ false);
        }
        mConfirmed = true;
        mTermsConsentForSetup = false;
        startQueuedWelcomeUblock(profile);
        delegate.advanceToNextPage();''')
    s = once(s, '''            // The tap opts in once. Wait for Welcome's existing terms acceptance
            // before connecting to the package server, without a second install tap.''',
             '''            // The Install tap opts in. Dispatch after Welcome saves successfully,
            // without requiring a second tap or recording Google terms acceptance.''')
    s = once(s, '        if (!mWelcomeUblockRequested || !FirstRunUtils.isFirstRunEulaAccepted()) return;',
             '''        if (!mWelcomeUblockRequested || !mConfirmed || requiresGoogleTermsForThisSetup()) {
            return;
        }''')
    return s


def activity(s):
    s = once(s, 'import org.chromium.chrome.browser.metrics.UmaUtils;',
             '''import org.chromium.chrome.browser.metrics.ChangeMetricsReportingStateCalledFrom;
import org.chromium.chrome.browser.metrics.UmaSessionStats;
import org.chromium.chrome.browser.metrics.UmaUtils;''')
    s = once(s, '    private boolean mRawSSetupFirst;',
             '    private boolean mRawSSetupFirst;\n    private boolean mSandiumLauncherSetupSaved;')
    s = once(s, '    // FirstRunPageDelegate:',
             '''    /** Personal Sandium launcher setup has no Google account or terms step. */
    boolean canFinishSandiumLauncherSetupWithoutGoogleTerms() {
        return usesRawSLauncherSetup() && mRawSSetupFirst && !mRawSChildAccount
                && Boolean.FALSE.equals(getPolicyLoadListener().get());
    }

    /** Called only after the current Sandium page successfully saves the user's options. */
    boolean markSandiumLauncherSetupSaved() {
        if (!canFinishSandiumLauncherSetupWithoutGoogleTerms() || !isRawSSetupCurrent()) {
            return false;
        }
        UmaSessionStats.changeMetricsReportingState(
                false, ChangeMetricsReportingStateCalledFrom.UI_FIRST_RUN);
        flushPersistentData();
        mSandiumLauncherSetupSaved = true;
        return true;
    }

    // FirstRunPageDelegate:''')
    s = once(s, '        if (usesRawSLauncherSetup() && !FirstRunUtils.isFirstRunEulaAccepted()) return;',
             '''        boolean sandiumSetup = canFinishSandiumLauncherSetupWithoutGoogleTerms();
        if (sandiumSetup && !mSandiumLauncherSetupSaved) return;
        if (!sandiumSetup && usesRawSLauncherSetup() && !FirstRunUtils.isFirstRunEulaAccepted()) {
            return;
        }''')
    return once(s, '        FirstRunFlowSequencer.markFlowAsCompleted();',
                '        FirstRunFlowSequencer.markFlowAsCompleted(!sandiumSetup);')


def sequencer(s):
    s = once(s, '    public static void markFlowAsCompleted() {',
             '''    public static void markFlowAsCompleted() {
        markFlowAsCompleted(true);
    }

    static void markFlowAsCompleted(boolean recordEula) {''')
    return once(s, '        if (!FirstRunUtils.isFirstRunEulaAccepted()) {',
                '        if (recordEula && !FirstRunUtils.isFirstRunEulaAccepted()) {')


def palette(s):
    return once(s, '<string name="raws_setup_start">Start Browsing</string>',
                '<string name="raws_setup_start">Start browsing</string>')


def stage(src):
    changes = []
    for name, transform in ((FRAGMENT, fragment), (ACTIVITY, activity),
                            (SEQUENCER, sequencer), (PALETTE, palette)):
        target = Path(src) / name
        if target.is_symlink() or not target.is_file():
            raise ValueError("Unexpected Welcome source: " + name)
        data = target.read_bytes()
        if hashlib.sha256(data).hexdigest() != INPUTS[name]:
            raise ValueError("Wrong exact Welcome source: " + name)
        changes.append((target, transform(data.decode("utf-8"))))
    for target, edited in changes:
        target.write_text(edited)
