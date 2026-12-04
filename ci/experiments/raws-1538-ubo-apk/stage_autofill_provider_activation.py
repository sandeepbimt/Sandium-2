"""Restore the opt-in path without exposing a misleading provider selector."""
from pathlib import Path

from stage_autofill_display import MEDIATOR, STRINGS, UTILS

COORDINATOR = MEDIATOR.replace("Mediator.java", "Coordinator.java")


def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Expected one Autofill activation anchor: " + old[:150])
    return s.replace(old, new, 1)


def utils(s):
    return once(s, """        var context = ContextUtils.getApplicationContext();
        @Nullable String packageName =
                getAutofillServicePackage(context.getSystemService(AutofillManager.class));
        if (packageName == null || packageName.isEmpty()) return null;""",
                """        return getAndroidAutofillServiceLabel(getSelectedAndroidAutofillServicePackage());
    }

    /** The OS-selected provider's package, used to detect changes during confirmation. */
    public static @Nullable String getSelectedAndroidAutofillServicePackage() {
        var context = ContextUtils.getApplicationContext();
        return getAutofillServicePackage(context.getSystemService(AutofillManager.class));
    }

    public static @Nullable CharSequence getAndroidAutofillServiceLabel(
            @Nullable String packageName) {
        if (packageName == null || packageName.isEmpty()) return null;
        var context = ContextUtils.getApplicationContext();""")


def mediator(s):
    s = once(s, "    private boolean mIsRestartConfirmationShown;\n",
                """    private boolean mIsRestartConfirmationShown;
    private @Nullable String mSandiumPendingAutofillPackage;
""")
    s = once(s, """            case ModalDialogProperties.ButtonType.POSITIVE:
                RecordHistogram.recordBooleanHistogram(HISTOGRAM_RESTART_ACCEPTED, true);""",
                """            case ModalDialogProperties.ButtonType.POSITIVE:
                if (isSandium()) {
                    @Nullable String pendingPackage = mSandiumPendingAutofillPackage;
                    if (pendingPackage == null
                            || !mModel.get(THIRD_PARTY_AUTOFILL_ENABLED)
                            || !canEnableSandiumAutofill()
                            || !pendingPackage.equals(AutofillClientProviderUtils
                                    .getSelectedAndroidAutofillServicePackage())) {
                        // Never send data to a different provider or override a new policy.
                        ModalDialogManager dialogManager = mModalDialogManagerSupplier.get();
                        mSandiumPendingAutofillPackage = null;
                        mIsRestartConfirmationShown = false;
                        if (dialogManager != null) {
                            dialogManager.dismissDialog(restartConfirmationModel,
                                    DialogDismissalCause.NEGATIVE_BUTTON_CLICKED);
                        } else {
                            updateToggleStateFromPref();
                        }
                        return;
                    }
                    mSandiumPendingAutofillPackage = null;
                }
                RecordHistogram.recordBooleanHistogram(HISTOGRAM_RESTART_ACCEPTED, true);""")
    s = once(s, """    public void onDismiss(PropertyModel restartConfirmationModel, int dismissalCause) {
        mIsRestartConfirmationShown = false;""",
                """    public void onDismiss(PropertyModel restartConfirmationModel, int dismissalCause) {
        mSandiumPendingAutofillPackage = null;
        mIsRestartConfirmationShown = false;""")
    s = once(s, """    private void onThirdPartyToggleChanged(boolean optIntoThirdPartyFilling) {
        if (mModel.get(THIRD_PARTY_AUTOFILL_ENABLED) == optIntoThirdPartyFilling) {""",
                """    private void onThirdPartyToggleChanged(boolean optIntoThirdPartyFilling) {
        if (isSandium()) return; // Sandium uses the explicit selected-provider link instead.
        if (mModel.get(THIRD_PARTY_AUTOFILL_ENABLED) == optIntoThirdPartyFilling) {""")
    s = once(s, """    private SpannableString getHintSummary() {
        if ("io.github.sandeepbimt.raws".equals(mContext.getPackageName())) {
            CharSequence provider =
                    AutofillClientProviderUtils.getSelectedAndroidAutofillServiceLabel();""",
                """    private boolean isSandium() {
        return "io.github.sandeepbimt.raws".equals(mContext.getPackageName());
    }

    private boolean canEnableSandiumAutofill() {
        PrefService prefService = prefs();
        return !mProfile.isOffTheRecord()
                && !prefService.isManagedPreference(Pref.AUTOFILL_USING_PLATFORM_AUTOFILL)
                && !prefService.isManagedPreference(
                        Pref.AUTOFILL_THIRD_PARTY_PACKAGE_USED_FOR_PLATFORM_AUTOFILL)
                && AutofillClientProviderUtils.getAndroidAutofillFrameworkAvailability(prefService)
                        == AndroidAutofillAvailabilityStatus.SETTING_TURNED_OFF;
    }

    private void onEnableSandiumAutofillClicked(String expectedPackage) {
        if (mIsRestartConfirmationShown || !canEnableSandiumAutofill()
                || !expectedPackage.equals(AutofillClientProviderUtils
                        .getSelectedAndroidAutofillServicePackage())) {
            updateToggleStateFromPref();
            return;
        }
        mSandiumPendingAutofillPackage = expectedPackage;
        mModel.set(THIRD_PARTY_AUTOFILL_ENABLED, true);
        showRestartConfirmation();
        if (!mIsRestartConfirmationShown) {
            mSandiumPendingAutofillPackage = null; // No dialog, no possible opt-in.
        }
    }

    private SpannableString getHintSummary() {
        if (isSandium()) {
            @Nullable String providerPackage =
                    AutofillClientProviderUtils.getSelectedAndroidAutofillServicePackage();
            @Nullable CharSequence provider =
                    AutofillClientProviderUtils.getAndroidAutofillServiceLabel(providerPackage);""")
    return once(s, """            return SpannableString.valueOf(mContext.getString(
                    active ? R.string.sandium_current_autofill_service""",
                """            if (!active && providerPackage != null && canEnableSandiumAutofill()) {
                return SpanApplier.applySpans(
                        mContext.getString(R.string.sandium_enable_selected_autofill_service,
                                provider),
                        new SpanApplier.SpanInfo("<link>", "</link>",
                                new ChromeClickableSpan(mContext, unused ->
                                        onEnableSandiumAutofillClicked(providerPackage))));
            }
            return SpannableString.valueOf(mContext.getString(
                    active ? R.string.sandium_current_autofill_service""")


def coordinator(s):
    s = once(s, """    private PropertyModel buildRestartConfirmationDialog() {
        PropertyModel.Builder builder =""",
                """    private PropertyModel buildRestartConfirmationDialog() {
        boolean isSandium = "io.github.sandeepbimt.raws".equals(
                mFragment.requireContext().getPackageName());
        PropertyModel.Builder builder =""")
    s = once(s, "getString(R.string.autofill_options_confirm_restart))",
                "getString(isSandium ? R.string.sandium_autofill_restart_button\n"
                "                                        : R.string.autofill_options_confirm_restart))")
    return once(s, """        builder.with(
                        ModalDialogProperties.TITLE,
                        getString(R.string.autofill_options_change_autofill_service_title))""",
                """        if (isSandium) {
            return builder
                    .with(ModalDialogProperties.TITLE,
                            getString(R.string.sandium_autofill_restart_title))
                    .with(ModalDialogProperties.MESSAGE_PARAGRAPHS,
                            new ArrayList<>(Arrays.asList(
                                    getString(R.string.sandium_autofill_restart_message))))
                    .build();
        }
        builder.with(
                        ModalDialogProperties.TITLE,
                        getString(R.string.autofill_options_change_autofill_service_title))""")


def strings(s):
    marker = '      <message name="IDS_SANDIUM_CURRENT_AUTOFILL_SERVICE"'
    entries = """      <message name="IDS_SANDIUM_ENABLE_SELECTED_AUTOFILL_SERVICE" desc="Status and opt-in link when the selected Android provider is available but not active in Sandium." formatter_data="android_java">
        Autofill service: <ph name="SERVICE_NAME">%1$s<ex>Google</ex></ph> (not active in Sandium). <ph name="LINK_BEGIN">&lt;link&gt;</ph>Enable in Sandium<ph name="LINK_END">&lt;/link&gt;</ph>
      </message>
      <message name="IDS_SANDIUM_AUTOFILL_RESTART_TITLE" desc="Title for confirming the selected Android Autofill service in Sandium." formatter_data="android_java">
        Use your selected autofill service?
      </message>
      <message name="IDS_SANDIUM_AUTOFILL_RESTART_BUTTON" desc="Button to enable Android Autofill and relaunch Sandium." formatter_data="android_java">
        Restart Sandium
      </message>
      <message name="IDS_SANDIUM_AUTOFILL_RESTART_MESSAGE" desc="Confirmation that Android Autofill applies after Sandium restarts." formatter_data="android_java">
        Sandium will restart and use the autofill service selected in Android. Your tabs will reopen.
      </message>
"""
    return once(s, marker, entries + marker)


def stage(root):
    writes = []
    for name, transform in ((UTILS, utils), (MEDIATOR, mediator),
                            (COORDINATOR, coordinator), (STRINGS, strings)):
        p = Path(root) / name
        if p.is_symlink() or not p.is_file():
            raise ValueError("Unexpected Autofill activation owner: " + name)
        writes.append((p, transform(p.read_text())))
    for p, updated in writes:
        p.write_text(updated)
