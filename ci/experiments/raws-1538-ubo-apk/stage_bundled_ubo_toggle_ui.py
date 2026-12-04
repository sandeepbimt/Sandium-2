"""Sandium-owned Lens/Welcome UI for a real, separately registered uBlock package."""
from hashlib import sha256
from pathlib import Path
import xml.etree.ElementTree as ET

APP = "chrome/android/java/"
WELCOME = APP + "src/org/chromium/chrome/browser/firstrun/RawSSetupFirstRunFragment.java"
LENS = APP + "src/org/chromium/chrome/browser/settings/RawsGlobalShieldSheet.java"
STRINGS = APP + "res/values/raws_lens_strings.xml"
FACADE = "chrome/browser/ui/android/extensions/java/src/org/chromium/chrome/browser/ui/extensions/"
UI = FACADE + "ExtensionUi.java"
BACKEND = FACADE + "ExtensionUiBackend.java"
IMPL = FACADE + "ExtensionUiBackendImpl.java"

PINS = {
    WELCOME: "1cf68abdfbb5a5ee40e2c099db4af353a22cd68c9cec88f213f53791eee5dee3",
    LENS: "ea5661190ac31b88f8f135f4da5e7398f329849fded11fd20989a9f384e2bb41",
    STRINGS: "555f80218f62dea0411b43701da984f3fb9b2ac68922374b8e3b81bba7d86579",
    UI: "38a80b9efadae6f9590dd11f16f36d1a0754264618f2715134a9a05491e7cfdd",
    BACKEND: "d3be30169083858aaf126e971abed89b74089584f11ea9db4be8914946dccff4",
    IMPL: "6f6f46507d114ec481f05d09b89be12b73da0356055b83d5e79faf0172502b11",
}

def once(s, a, b):
    if s.count(a) != 1:
        raise ValueError("Expected one uBlock UI anchor: " + a[:120])
    return s.replace(a, b, 1)

FACADE_API = """    // Browser-private state for the single bundled, removable uBlock package.
    public static final int BUNDLED_UBLOCK_UNAVAILABLE = 0;
    public static final int BUNDLED_UBLOCK_SETTING_UP = 1;
    public static final int BUNDLED_UBLOCK_DISABLED = 2;
    public static final int BUNDLED_UBLOCK_ENABLED = 3;
    public static final int BUNDLED_UBLOCK_NOT_INSTALLED = 4;

    public static int getBundledUblockState(Profile profile) {
        return sBackend == null ? BUNDLED_UBLOCK_UNAVAILABLE
                : sBackend.getBundledUblockState(profile);
    }

    public static boolean setBundledUblockEnabled(Profile profile, boolean enabled) {
        return sBackend != null && sBackend.setBundledUblockEnabled(profile, enabled);
    }

"""

BACKEND_API = """    default int getBundledUblockState(Profile profile) {
        return ExtensionUi.BUNDLED_UBLOCK_UNAVAILABLE;
    }

    default boolean setBundledUblockEnabled(Profile profile, boolean enabled) {
        return false;
    }

"""

IMPL_API = """    @Override
    public int getBundledUblockState(Profile profile) {
        return ExtensionUtilBridge.getBundledUblockState(profile);
    }

    @Override
    public boolean setBundledUblockEnabled(Profile profile, boolean enabled) {
        return ExtensionUtilBridge.setBundledUblockEnabled(profile, enabled);
    }

"""

STRINGS_BODY = """    <string name="sandium_ubo_toggle_title">uBlock Origin (recommended)</string>
    <string name="sandium_ubo_setting_up">Setting up…</string>
    <string name="sandium_ubo_not_installed">Not installed</string>
    <string name="sandium_ubo_unavailable">Unavailable</string>
    <string name="sandium_ubo_disable_title">Disable uBlock Origin?</string>
    <string name="sandium_ubo_disable_message">For the best ad blocking and page loading experience, we recommend keeping uBlock Origin on. Do you still want to disable it?</string>
    <string name="sandium_ubo_keep_enabled">Keep enabled</string>
    <string name="sandium_ubo_disable">Disable</string>
    <string name="sandium_ubo_change_failed">Could not change uBlock Origin. Check Manage Extensions.</string>
"""

# The shared control has no install, storage, or shadow-preference code.
CONTROL = """    /** Same live extension state and confirmation in Lens and Welcome. */
    public static final class UblockToggle {
        private final Profile mProfile;
        private final SwitchCompat mSwitch;
        private final TextView mStatus;
        private final java.util.function.BooleanSupplier mCanInteract;
        private final Runnable mStateChanged;
        private final Runnable mPoll = this::refresh;
        private @Nullable AlertDialog mConfirmation;
        private int mState = -1;
        private boolean mRendering;
        private boolean mClosed;
        private boolean mPolling;

        public UblockToggle(Profile profile, SwitchCompat control, TextView status,
                java.util.function.BooleanSupplier canInteract, Runnable stateChanged) {
            mProfile = profile;
            mSwitch = control;
            mStatus = status;
            mCanInteract = canInteract;
            mStateChanged = stateChanged;
            control.setContentDescription(
                    control.getContext().getString(R.string.sandium_ubo_toggle_title));
            status.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
            control.setOnCheckedChangeListener((view, checked) -> onRequested(checked));
        }

        private int currentState() {
            if (!mProfile.isNativeInitialized() || mProfile.isOffTheRecord()) {
                return ExtensionUi.BUNDLED_UBLOCK_UNAVAILABLE;
            }
            return ExtensionUi.getBundledUblockState(mProfile);
        }

        public void refresh() {
            mSwitch.removeCallbacks(mPoll);
            if (mClosed) return;
            int state = currentState();
            final boolean enabled = state == ExtensionUi.BUNDLED_UBLOCK_ENABLED;
            final boolean disabled = state == ExtensionUi.BUNDLED_UBLOCK_DISABLED;
            mRendering = true;
            try {
                mSwitch.setChecked(enabled);
                mSwitch.setEnabled(enabled || disabled);
                int status = switch (state) {
                    case ExtensionUi.BUNDLED_UBLOCK_SETTING_UP -> R.string.sandium_ubo_setting_up;
                    case ExtensionUi.BUNDLED_UBLOCK_NOT_INSTALLED -> R.string.sandium_ubo_not_installed;
                    case ExtensionUi.BUNDLED_UBLOCK_ENABLED,
                            ExtensionUi.BUNDLED_UBLOCK_DISABLED -> 0;
                    default -> R.string.sandium_ubo_unavailable;
                };
                if (status != 0) mStatus.setText(status);
                mStatus.setVisibility(status == 0 ? View.GONE : View.VISIBLE);
            } finally {
                mRendering = false;
            }
            if (state != mState) {
                mState = state;
                mStateChanged.run();
            }
            if (mPolling && !mClosed && state == ExtensionUi.BUNDLED_UBLOCK_SETTING_UP
                    && mSwitch.isAttachedToWindow()) {
                mSwitch.postDelayed(mPoll, 750);
            }
        }

        private boolean canInteract() {
            return !mClosed && mSwitch.isAttachedToWindow() && mCanInteract.getAsBoolean();
        }

        private void onRequested(boolean checked) {
            if (mRendering || mClosed) return;
            // The Android widget toggles optimistically; only the live registry
            // is allowed to change the value shown to the user.
            refresh();
            if (!canInteract() || mConfirmation != null) return;
            if (checked && mState == ExtensionUi.BUNDLED_UBLOCK_DISABLED) {
                apply(true);
            } else if (!checked && mState == ExtensionUi.BUNDLED_UBLOCK_ENABLED) {
                showDisableConfirmation();
            }
        }

        private void apply(boolean enabled) {
            int expected = enabled ? ExtensionUi.BUNDLED_UBLOCK_DISABLED
                    : ExtensionUi.BUNDLED_UBLOCK_ENABLED;
            if (!canInteract() || currentState() != expected) {
                refresh();
                return;
            }
            if (!ExtensionUi.setBundledUblockEnabled(mProfile, enabled)) {
                Toast.makeText(mSwitch.getContext(), R.string.sandium_ubo_change_failed,
                        Toast.LENGTH_SHORT).show();
            }
            refresh();
        }

        private void showDisableConfirmation() {
            Context context = mSwitch.getContext();
            var dialog = new AlertDialog.Builder(context, R.style.ThemeOverlay_BrowserUI_AlertDialog)
                    .setTitle(R.string.sandium_ubo_disable_title)
                    .setMessage(R.string.sandium_ubo_disable_message)
                    .setPositiveButton(R.string.sandium_ubo_keep_enabled, null)
                    .setNegativeButton(R.string.sandium_ubo_disable,
                            (ignored, which) -> apply(false))
                    .create();
            mConfirmation = dialog;
            dialog.setCanceledOnTouchOutside(true);
            dialog.setOnDismissListener(ignored -> {
                if (mConfirmation == dialog) mConfirmation = null;
                refresh();
            });
            dialog.show();
            var window = dialog.getWindow();
            if (window != null) window.setBackgroundDrawableResource(R.drawable.raws_lens_section);
            dialog.getButton(android.content.DialogInterface.BUTTON_POSITIVE)
                    .setTextColor(context.getColor(R.color.raws_lens_inline_accent));
        }

        public void resume() {
            mPolling = true;
            refresh();
        }

        public void pause() {
            mPolling = false;
            mSwitch.removeCallbacks(mPoll);
            dismissConfirmation();
        }

        private void dismissConfirmation() {
            var dialog = mConfirmation;
            mConfirmation = null;
            if (dialog != null) dialog.dismiss();
        }

        public void close() {
            mClosed = true;
            mSwitch.setOnCheckedChangeListener(null);
            pause();
        }
    }

"""

LENS_ROW = """    private void configureBundledUblockToggle() {
        var tab = mOpeningTab;
        if (tab == null || tab.isDestroyed() || tab.getProfile().isOffTheRecord()) return;
        Context context = mContent.getContext();
        float density = context.getResources().getDisplayMetrics().density;
        LinearLayout section = mContent.findViewById(R.id.raws_group_ads);
        var row = new LinearLayout(context);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setMinimumHeight(Math.round(48 * density));
        row.setPaddingRelative(Math.round(8 * density), 0, Math.round(8 * density), 0);
        row.setBackgroundResource(R.drawable.raws_lens_tile);
        var labels = new LinearLayout(context);
        labels.setOrientation(LinearLayout.VERTICAL);
        row.addView(labels, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        var title = new TextView(context);
        title.setText(R.string.sandium_ubo_toggle_title);
        title.setTextSize(14);
        title.setTextColor(context.getColor(R.color.raws_shields_text));
        title.setCompoundDrawablesRelativeWithIntrinsicBounds(R.drawable.raws_lens_ublock, 0, 0, 0);
        title.setCompoundDrawablePadding(Math.round(6 * density));
        title.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        labels.addView(title);
        var status = new TextView(context);
        status.setTextColor(context.getColor(R.color.raws_shields_secondary));
        status.setTextSize(11);
        labels.addView(status);
        var control = new com.google.android.material.materialswitch.MaterialSwitch(context);
        control.setShowText(false);
        control.setThumbTintList(context.getColorStateList(R.color.raws_sandium_switch_thumb));
        control.setTrackTintList(context.getColorStateList(R.color.raws_sandium_switch_track));
        row.addView(control, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, Math.round(48 * density)));
        var layout = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        layout.topMargin = Math.round(4 * density);
        // Section heading remains first. Site controls stay a separate action
        // and keep using the existing Sandium extension popup container.
        section.addView(row, 1, layout);
        var toggle = new UblockToggle(tab.getProfile(), control, status,
                () -> isCurrent() && !tab.isDestroyed() && !tab.isHidden()
                        && ContextUtils.activityFromContext(context) instanceof ChromeActivity activity
                        && ElementAction.isResumed(activity),
                this::configureUblockSiteControls);
        mBundledUblockToggle = toggle;
        row.addOnAttachStateChangeListener(new View.OnAttachStateChangeListener() {
            @Override public void onViewAttachedToWindow(View view) { toggle.resume(); }
            @Override public void onViewDetachedFromWindow(View view) { toggle.pause(); }
        });
        toggle.refresh();
    }

"""

def lens(s):
    s = once(s, "import org.chromium.chrome.browser.tab.TabObserver;\n",
             "import org.chromium.chrome.browser.tab.TabObserver;\n"
             "import org.chromium.chrome.browser.ui.extensions.ExtensionUi;\n")
    s = once(s, "    private boolean mLensUblockAvailable;\n",
             "    private boolean mLensUblockAvailable;\n"
             "    private @Nullable UblockToggle mBundledUblockToggle;\n")
    s = once(s, "        configureUblockSiteControls();\n",
             "        configureUblockSiteControls();\n"
             "        configureBundledUblockToggle();\n")
    s = once(s, "    private void configureUblockSiteControls() {\n",
             CONTROL + LENS_ROW + "    private void configureUblockSiteControls() {\n"
             "        TextView row = mContent.findViewById(R.id.raws_shields_ublock_site_controls);\n"
             "        row.setVisibility(View.GONE);\n"
             "        row.setOnClickListener(null);\n"
             "        mLensUblockAvailable = false;\n"
             "        renderLensEngine();\n")
    s = once(s, "        TextView row = mContent.findViewById(R.id.raws_shields_ublock_site_controls);\n"
             "        row.setVisibility(View.VISIBLE);\n", "        row.setVisibility(View.VISIBLE);\n")
    s = once(s, "    @Override public void destroy() {\n        if (mDestroyed) return;\n"
             "        mDestroyed = true;\n",
             "    @Override public void destroy() {\n        if (mDestroyed) return;\n"
             "        mDestroyed = true;\n"
             "        var ublockToggle = mBundledUblockToggle;\n"
             "        mBundledUblockToggle = null;\n"
             "        if (ublockToggle != null) ublockToggle.close();\n")
    return s

WELCOME_TOGGLE = """        var status = text(0, 11, SECONDARY);
        status.setVisibility(View.GONE);
        labels.addView(status);
        var control = new com.google.android.material.materialswitch.MaterialSwitch(requireContext());
        control.setShowText(false);
        var context = requireContext();
        control.setThumbTintList(context.getColorStateList(R.color.raws_sandium_switch_thumb));
        control.setTrackTintList(context.getColorStateList(R.color.raws_sandium_switch_track));
        row.addView(control, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, dp(48)));
        var profile = mProfile;
        if (profile == null) return;
        var toggle = new UblockToggle(profile, control, status,
                () -> mProfile == profile && isResumed() && !mConfirmed
                        && !mAdsWritePending && mCountdownEnd == 0
                        && getActivity() instanceof FirstRunActivity activity
                        && activity.isRawSSetupCurrent(), () -> {});
        mWelcomeUblockToggle = toggle;
        refreshWelcomeUblockCard();
    }

    private void refreshWelcomeUblockCard() {
        var toggle = mWelcomeUblockToggle;
        if (toggle != null && !mConfirmed && !mAdsWritePending && mCountdownEnd == 0) {
            toggle.refresh();
        }
    }

"""

def welcome(s):
    s = once(s, "import org.chromium.chrome.browser.ui.extensions.ExtensionUi;\n",
             "import org.chromium.chrome.browser.settings.RawsGlobalShieldSheet.UblockToggle;\n")
    # Scope removal to the obsolete installer adapter and its single accessor.
    start = s.index("    private @Nullable LinearLayout mWelcomeUblockCard;")
    end = s.index("        return PINNED_WELCOME_UBLOCK_INSTALLER;\n    }", start)
    end += len("        return PINNED_WELCOME_UBLOCK_INSTALLER;\n    }\n")
    s = s[:start] + "    private @Nullable UblockToggle mWelcomeUblockToggle;\n" + s[end:]
    start = s.index("        if (getWelcomeUblockInstaller() != null)")
    end = s.index("addWelcomeUblockCard(", start)
    line_end = s.index("\n", end)
    call = s[end:line_end]
    if not s[line_end:].startswith("\n        }\n"):
        raise ValueError("Unexpected Welcome uBlock tile owner")
    s = s[:start] + "        " + call + "\n" + s[line_end + len("\n        }\n"):]
    s = once(s, '        if (mWelcomeUblockRequested) state.putBoolean("raws_welcome_ublock_requested", true);\n', "")
    s = once(s, "    public void onPause() {\n", "    public void onPause() {\n"
             "        var ublockToggle = mWelcomeUblockToggle;\n"
             "        if (ublockToggle != null) ublockToggle.pause();\n")
    s = once(s, "        super.onResume();\n", "        super.onResume();\n"
             "        var ublockToggle = mWelcomeUblockToggle;\n"
             "        if (ublockToggle != null) ublockToggle.resume();\n")
    s = once(s, "        mWelcomeUblockCard = null;\n        mWelcomeUblockButton = null;\n"
             "        mRenderedWelcomeUblockState = null;\n",
             "        var ublockToggle = mWelcomeUblockToggle;\n"
             "        mWelcomeUblockToggle = null;\n"
             "        if (ublockToggle != null) ublockToggle.close();\n")
    s = once(s, "        startQueuedWelcomeUblock(profile);\n", "")
    start = s.index("    private void addWelcomeUblockCard(")
    end = s.index("    private Button rowButton(", start)
    block = s[start:end]
    block = once(block, "        group.setVisibility(View.GONE);\n", "")
    block = once(block, "        row.addView(title, new LinearLayout.LayoutParams(\n"
                 "                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));\n",
                 "        var labels = column();\n"
                 "        title.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);\n"
                 "        labels.addView(title);\n"
                 "        row.addView(labels, new LinearLayout.LayoutParams(\n"
                 "                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));\n")
    # text(int) only accepts real Android resource IDs.
    tail = WELCOME_TOGGLE.replace("var status = text(0, 11, SECONDARY);",
            "var status = text(R.string.sandium_ubo_unavailable, 11, SECONDARY);")
    s = s[:start] + block[:block.index("        mWelcomeUblockCard = group;")] + tail + s[end:]
    for stale in ("requestWelcomeUblockInstall", "mWelcomeUblockRequested",
                  "mWelcomeUblockButton", "getWelcomeUblockInstaller"):
        if stale in s:
            raise ValueError("Left behind deferred installation action: " + stale)
    return s

def stage(src):
    src = Path(src)
    edited = {}
    transforms = {
        WELCOME: welcome, LENS: lens,
        STRINGS: lambda s: once(s, "</resources>", STRINGS_BODY + "</resources>"),
        UI: lambda s: once(s, "    /** Injects a backend for testing. */",
                           FACADE_API + "    /** Injects a backend for testing. */"),
        BACKEND: lambda s: once(s, "    default int getWelcomeUblockState(Profile profile) {",
                                BACKEND_API + "    default int getWelcomeUblockState(Profile profile) {"),
        IMPL: lambda s: once(s, "    @Override\n    public int getWelcomeUblockState(Profile profile) {",
                             IMPL_API + "    @Override\n    public int getWelcomeUblockState(Profile profile) {"),
    }
    for name, transform in transforms.items():
        p = src / name
        if p.is_symlink() or not p.is_file():
            raise ValueError("Expected regular uBlock UI source: " + name)
        raw = p.read_bytes()
        if sha256(raw).hexdigest() != PINS[name]:
            raise ValueError("Wrong #1671 uBlock UI preimage: " + name)
        edited[p] = transform(raw.decode())
    if sha256(edited[src / STRINGS].encode()).hexdigest() != "be7b6c9cdc611476679d08f56036e0af70802cdacfb6abff0671eb78df6ff7fd":
        raise ValueError("Wrong reviewed uBlock Lens resource result")
    ET.fromstring(edited[src / STRINGS])
    for path, value in edited.items():
        path.write_text(value)
