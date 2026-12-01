"""Stage the Sandium app-link policy after existing RawS overlays."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

A = "chrome/android/java/"
J = A + "src/org/chromium/chrome/browser/"
C = "components/external_intents/android/java/src/org/chromium/components/external_intents/"
KEYS = ("chrome/browser/preferences/android/java/src/org/chromium/chrome/browser/"
        "preferences/ChromePreferenceKeys.java")
MAIN = J + "settings/MainSettings.java"
PREFS = A + "res/xml/main_preferences.xml"
STRINGS = A + "res/values/raws_main_settings_strings.xml"
DELEGATE = J + "externalnav/ExternalNavigationDelegateImpl.java"
INTERFACE = C + "ExternalNavigationDelegate.java"
HANDLER = C + "ExternalNavigationHandler.java"

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError(f"App links: expected one source anchor: {old[:180]!r}")
    return s.replace(old, new, 1)

def prepend(s, old, new):
    return once(s, old, new + old)

def keys(s):
    # Place the declaration immediately after the class opening, with its own documentation.
    s = once(s, 'public final class ChromePreferenceKeys {\n',
        '''public final class ChromePreferenceKeys {
    /** User policy for eligible webpage links that would open another Android app. */
    public static final String SANDIUM_OPEN_LINKS_IN_APPS = "Chrome.Sandium.OpenLinksInApps";
''')
    return prepend(s, '                SEGMENTATION_FEED_ACTIVE_USER,\n',
                   '                SANDIUM_OPEN_LINKS_IN_APPS,\n')

def add_prefs(s):
    anchor = '        android:key="basics_section"'
    if s.count(anchor) != 1:
        raise ValueError("App links: missing General section")
    # Put the row after Default browser (29), before the next category (40).
    if 'android:order="30"' in s:
        raise ValueError("App links: order 30 is already used")
    start = s.index('        android:key="default_browser"')
    if s.count('android:key="sandium_open_links_in_apps"'):
        raise ValueError("App links: preference already added")
    tail = s.index('/>', start) + 2
    return s[:tail] + '''

    <androidx.preference.ListPreference
        android:key="sandium_open_links_in_apps"
        android:order="30"
        android:title="@string/sandium_open_links_title"
        android:dialogTitle="@string/sandium_open_links_title"
        android:entries="@array/sandium_open_links_modes"
        android:entryValues="@array/sandium_open_links_values"
        android:persistent="false"
        app:useSimpleSummaryProvider="true" />''' + s[tail:]

def add_strings(s):
    return prepend(s, "</resources>", '''    <string name="sandium_open_links_title">Open links in apps</string>
    <string-array name="sandium_open_links_modes">
        <item>Follow Android</item>
        <item>Ask first</item>
        <item>Stay in Sandium</item>
    </string-array>
    <string-array name="sandium_open_links_values" translatable="false">
        <item>android</item>
        <item>ask</item>
        <item>stay</item>
    </string-array>
    <string name="sandium_app_link_prompt_title">Open this link in an app?</string>
    <string name="sandium_app_link_prompt_body">This link can open an installed app.</string>
    <string name="sandium_app_link_prompt_open">Open app</string>
    <string name="sandium_app_link_prompt_stay">Stay in Sandium</string>
''')

def add_main(s):
    if 'import androidx.preference.ListPreference;\n' not in s:
        s = prepend(s, 'import androidx.preference.Preference;\n',
                    'import androidx.preference.ListPreference;\n')
    if 'import org.chromium.chrome.browser.preferences.ChromeSharedPreferences;\n' not in s:
        s = once(s, 'import org.chromium.chrome.browser.preferences.ChromePreferenceKeys;\n',
                    'import org.chromium.chrome.browser.preferences.ChromePreferenceKeys;\n'
                    'import org.chromium.chrome.browser.preferences.ChromeSharedPreferences;\n')
    if 'import org.chromium.chrome.browser.externalnav.ExternalNavigationDelegateImpl;\n' not in s:
        s = prepend(s, 'import org.chromium.chrome.browser.flags.ChromeFeatureList;\n',
                    'import org.chromium.chrome.browser.externalnav.ExternalNavigationDelegateImpl;\n')
    return once(s, '        SettingsUtils.addPreferencesFromResource(this, R.xml.main_preferences);\n', '''        SettingsUtils.addPreferencesFromResource(this, R.xml.main_preferences);
        ListPreference appLinks = assumeNonNull(findPreference("sandium_open_links_in_apps"));
        appLinks.setValue(ExternalNavigationDelegateImpl.getSandiumAppLinkMode());
        appLinks.setOnPreferenceChangeListener((preference, value) -> {
            if (!(value instanceof String mode) || appLinks.findIndexOfValue(mode) < 0) {
                return false;
            }
            ChromeSharedPreferences.getInstance().writeString(
                    ChromePreferenceKeys.SANDIUM_OPEN_LINKS_IN_APPS, mode);
            return true;
        });
''')

def add_interface(s):
    anchor = '    /** Adds a window id to the intent, if necessary. */'
    return prepend(s, anchor, '''    /** Whether a webpage handoff should remain in this browser. */
    default boolean shouldKeepAppLinkInBrowser(
            ExternalNavigationParams params, Intent intent, GURL fallback) {
        return false;
    }

    /** Browser-local text (title, description, open and stay) or null for the stock handoff. */
    default @Nullable String[] getAppLinkConfirmationText(
            ExternalNavigationParams params, Intent intent, GURL fallback) {
        return null;
    }

''')

def add_delegate(s):
    if 'import org.chromium.chrome.R;' not in s:
        s = prepend(s, 'import org.chromium.chrome.browser.ChromeTabbedActivity2;\n',
                    'import org.chromium.chrome.R;\n')
    if 'import org.chromium.chrome.browser.ChromeTabbedActivity;' not in s:
        s = prepend(s, 'import org.chromium.chrome.browser.ChromeTabbedActivity2;\n',
                    'import org.chromium.chrome.browser.ChromeTabbedActivity;\n')
    for imp in ['ChromePreferenceKeys', 'ChromeSharedPreferences']:
        line = f'import org.chromium.chrome.browser.preferences.{imp};\n'
        if line not in s:
            s = prepend(s, 'import org.chromium.chrome.browser.profiles.Profile;\n', line)
    return prepend(s, '    @Override\n    public boolean isApplicationInForeground() {', '''
    /** Follow Android unless this installation has explicitly selected another policy. */
    public static String getSandiumAppLinkMode() {
        @Nullable String mode = ChromeSharedPreferences.getInstance().readString(
                ChromePreferenceKeys.SANDIUM_OPEN_LINKS_IN_APPS, "android");
        return "ask".equals(mode) || "stay".equals(mode) ? mode : "android";
    }

    private boolean isSandiumWebAppLink(
            ExternalNavigationParams params, Intent intent, GURL fallback) {
        // Custom Tabs, installed web-app windows and embedded authentication flows retain upstream
        // routing. Explicit non-web actions (tel, mailto, etc.) are not web app links.
        @Nullable String targetScheme = intent.getScheme();
        if ("tel".equals(targetScheme) || "sms".equals(targetScheme)
                || "smsto".equals(targetScheme) || "mailto".equals(targetScheme)
                || "geo".equals(targetScheme)) {
            return false;
        }
        return ContextUtils.activityFromContext(getContext()) instanceof ChromeTabbedActivity
                && params.isMainFrame()
                && (UrlUtilities.isHttpOrHttps(params.getUrl())
                        || (UrlUtilities.hasIntentScheme(params.getUrl()) && !fallback.isEmpty()));
    }

    @Override
    public boolean shouldKeepAppLinkInBrowser(
            ExternalNavigationParams params, Intent intent, GURL fallback) {
        return isSandiumWebAppLink(params, intent, fallback)
                && "stay".equals(getSandiumAppLinkMode());
    }

    @Override
    public @Nullable String[] getAppLinkConfirmationText(
            ExternalNavigationParams params, Intent intent, GURL fallback) {
        if (!isSandiumWebAppLink(params, intent, fallback)
                || !"ask".equals(getSandiumAppLinkMode())) {
            return null;
        }
        Context context = getAvailableContext();
        return new String[] {
            context.getString(R.string.sandium_app_link_prompt_title),
            context.getString(R.string.sandium_app_link_prompt_body),
            context.getString(R.string.sandium_app_link_prompt_open),
            context.getString(R.string.sandium_app_link_prompt_stay),
        };
    }

''')

def add_handler(s):
    cls = '    // A delegate responsible for showing a confirmation dialog in Incognito session, which upon'
    s = prepend(s, cls, '''    private final class SandiumAppLinkDialog extends InterstitialDialogDelegate {
        private final ExternalNavigationParams mParams;
        private final GURL mWebUrl;
        private final String[] mLabels;
        private boolean mChoseStay;

        SandiumAppLinkDialog(Context context, ExternalNavigationParams params, Intent intent,
                GURL webUrl, String[] labels) {
            super(context, params.getNavigationId(), intent);
            mParams = params;
            mWebUrl = webUrl;
            mLabels = labels;
        }

        @Override
        protected PropertyModel buildPropertyModel() {
            return buildPropertyModelBase(mLabels[0], mLabels[1], mLabels[2], mLabels[3]);
        }

        @Override
        public void onClick(
                @Nullable PropertyModel model, @ModalDialogProperties.ButtonType int buttonType) {
            mChoseStay = buttonType == ModalDialogProperties.ButtonType.NEGATIVE;
            super.onClick(model, buttonType);
        }

        @Override
        protected void onConfirmed() {
            var callback = mParams.getRequiredAsyncActionTakenCallback();
            if (callback == null) return;
            if (!mDelegate.hasValidTab() || !mDelegate.isApplicationInForeground()) {
                callback.onResult(AsyncActionTakenParams.forNoAction());
                return;
            }
            if (mDelegate.shouldKeepAppLinkInBrowser(mParams, mIntent, mWebUrl)) {
                continueInBrowser();
                return;
            }
            OverrideUrlLoadingResult result = startActivity(mIntent, mParams);
            if (result.getResultType() == OverrideUrlLoadingResultType.OVERRIDE_WITH_EXTERNAL_INTENT) {
                callback.onResult(AsyncActionTakenParams.forExternalIntentLaunched(
                        mDelegate.canCloseTabOnIntentLaunch(), mParams));
            } else {
                continueInBrowser();
            }
        }

        @Override
        protected void onCancelled() {
            if (mChoseStay) {
                continueInBrowser();
            } else {
                var callback = mParams.getRequiredAsyncActionTakenCallback();
                if (callback != null) callback.onResult(AsyncActionTakenParams.forNoAction());
            }
        }

        private void continueInBrowser() {
            var callback = mParams.getRequiredAsyncActionTakenCallback();
            if (callback == null) return;
            if (mParams.getRedirectHandler().isOnNavigation()) {
                mParams.getRedirectHandler().setShouldNotOverrideUrlLoadingOnCurrentRedirectChain();
            }
            callback.onResult(AsyncActionTakenParams.forNavigate(mWebUrl, mParams));
        }

        @Override
        public void onDismiss(PropertyModel model, int dismissalCause) {
            if (mSandiumAppLinkDialog == this) mSandiumAppLinkDialog = null;
            super.onDismiss(model, dismissalCause);
        }
    }

''')
    s = prepend(s, '    private final ModalDialogManager mModalDialogManager;',
                '    private @Nullable SandiumAppLinkDialog mSandiumAppLinkDialog;\n')
    anchor = '        if (externalIntentRequestsDisabledForUrl(params, targetIntent)) {'
    s = prepend(s, anchor, '''        if (!isDigitalCredentialsIntent(params.getUrl(), targetIntent)
                && mDelegate.shouldKeepAppLinkInBrowser(params, targetIntent, browserFallbackUrl)) {
            return OverrideUrlLoadingResult.forNoOverride();
        }

''')
    s = once(s, '''        if (resolvingInfos.get().isEmpty()) {
            return handleUnresolvableIntent(''', '''        if (resolvingInfos.get().isEmpty()) {
            if (!browserFallbackUrl.isEmpty()
                    && mDelegate.getAppLinkConfirmationText(
                            params, targetIntent, browserFallbackUrl) != null) {
                canLaunchExternalFallbackResult.set(false);
            }
            return handleUnresolvableIntent(''')
    anchor = '''        return startActivity(
                targetIntent,
                params,
                requiresIntentChooser,'''
    s = prepend(s, anchor, '''        // This policy can only restrict a handoff that passed upstream checks. Do not replace
        // trusted auth routing or security choosers.
        if (navigationChainResult == NavigationChainResult.ALLOWED && !requiresIntentChooser) {
            @Nullable String[] labels =
                    mDelegate.getAppLinkConfirmationText(params, targetIntent, browserFallbackUrl);
            if (labels != null) {
                canLaunchExternalFallbackResult.set(false);
                GURL webUrl = UrlUtilities.isHttpOrHttps(params.getUrl())
                        ? params.getUrl() : browserFallbackUrl;
                Context context = ContextUtils.activityFromContext(mDelegate.getContext());
                // The required callback does not exist until the outer handler observes
                // forAsyncAction() and calls params.onAsyncActionStarted().
                if (context == null || !mDelegate.hasValidTab() || webUrl.isEmpty()) {
                    return OverrideUrlLoadingResult.forNoOverride();
                }
                mSandiumAppLinkDialog =
                        new SandiumAppLinkDialog(context, params, targetIntent, webUrl, labels);
                mSandiumAppLinkDialog.showDialog();
                return OverrideUrlLoadingResult.forAsyncAction();
            }
        }

''')
    anchor = '    private void cancelDialogs() {\n'
    s = once(s, anchor, anchor + '''        if (mSandiumAppLinkDialog != null) {
            mSandiumAppLinkDialog.cancelDialog();
        }
''')
    for suffix in ('Started', 'Finished'):
        anchor = f'    public void onNavigation{suffix}(long navigationId) {{\n'
        s = once(s, anchor, anchor + f'''        if (mSandiumAppLinkDialog != null) {{
            mSandiumAppLinkDialog.onNavigation{suffix}(navigationId);
        }}
''')
    return s

TRANSFORMS = {KEYS: keys, MAIN: add_main, PREFS: add_prefs, STRINGS: add_strings,
              DELEGATE: add_delegate, INTERFACE: add_interface, HANDLER: add_handler}

def stage(root):
    changed = {}
    for name, transform in TRANSFORMS.items():
        p = root / name
        if not p.is_file() or p.is_symlink():
            raise ValueError(f"App links: expected regular file {name}")
        new = transform(p.read_text())
        if p.suffix == ".xml":
            ET.fromstring(new)
        changed[p] = new
    # Validate all anchors and resources before writing anything.
    for p, s in changed.items():
        p.write_text(s)

if __name__ == "__main__":
    stage(Path(sys.argv[1]))
