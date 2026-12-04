"""Provider-only Sandium Android Autofill screen. No preference changes."""
from pathlib import Path

AUTOFILL = ("chrome/browser/autofill/android/java/src/org/chromium/chrome/browser/autofill/")
FRAGMENT = AUTOFILL + "settings/options/AutofillOptionsFragment.java"
MEDIATOR = AUTOFILL + "settings/options/AutofillOptionsMediator.java"
UTILS = AUTOFILL + "AutofillClientProviderUtils.java"
STRINGS = "chrome/browser/ui/android/strings/android_chrome_strings.grd"


def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Expected one provider-display anchor: " + old[:160])
    return s.replace(old, new, 1)


def fragment(s):
    s = once(s, "        AutofillAiPreference autofillAiPreference = findPreference(PREF_AUTOFILL_AI_SWITCH);",
        """        if ("io.github.sandeepbimt.raws".equals(requireContext().getPackageName())) {
            getThirdPartyFillingOption().setVisible(false);
        }

        AutofillAiPreference autofillAiPreference = findPreference(PREF_AUTOFILL_AI_SWITCH);""")
    return once(s, "                    indexData.removeEntry(getUniqueId(PREF_THIRD_PARTY_TOGGLE_HINT));",
        """                    indexData.removeEntry(getUniqueId(PREF_THIRD_PARTY_TOGGLE_HINT));
                    if ("io.github.sandeepbimt.raws".equals(context.getPackageName())) {
                        indexData.removeEntry(getUniqueId(PREF_AUTOFILL_THIRD_PARTY_FILLING));
                        indexData.removeEntry(getUniqueId(PREF_AUTOFILL_AI_SWITCH));
                        indexData.removeEntry(getUniqueId(PREF_AUTOFILL_AI_AUTHENTICATION_SWITCH));
                        indexData.removeEntry(getUniqueId(PREF_AUTOFILL_AI_CATEGORY));
                        indexData.removeEntry(getUniqueId(PREF_AUTOFILL_SERVICE_PROVIDER_CETEGORY));
                        return;
                    }""")


def mediator(s):
    s = once(s, "        return referrer != AutofillOptionsReferrer.DEEP_LINK_TO_SETTINGS && isAutofillAiEnabled();",
        """        return !"io.github.sandeepbimt.raws".equals(mContext.getPackageName())
                && referrer != AutofillOptionsReferrer.DEEP_LINK_TO_SETTINGS
                && isAutofillAiEnabled();""")
    return once(s, "    private SpannableString getHintSummary() {",
        """    private SpannableString getHintSummary() {
        if ("io.github.sandeepbimt.raws".equals(mContext.getPackageName())) {
            CharSequence provider =
                    AutofillClientProviderUtils.getSelectedAndroidAutofillServiceLabel();
            if (provider == null) {
                return SpannableString.valueOf(mContext.getString(
                        R.string.sandium_current_autofill_service,
                        mContext.getString(R.string.sandium_no_autofill_service)));
            }
            boolean active =
                    AutofillClientProviderUtils.isPlatformAutofillEnabledForProfile(mProfile);
            return SpannableString.valueOf(mContext.getString(
                    active ? R.string.sandium_current_autofill_service
                           : R.string.sandium_inactive_autofill_service,
                    provider));
        }""")


def utils(s):
    return once(s, "    private AutofillClientProviderUtils() {}",
        """    /** Read-only label for Android's selected provider, not a claim that it is active. */
    public static @Nullable CharSequence getSelectedAndroidAutofillServiceLabel() {
        var context = ContextUtils.getApplicationContext();
        @Nullable String packageName =
                getAutofillServicePackage(context.getSystemService(AutofillManager.class));
        if (packageName == null || packageName.isEmpty()) return null;
        if ("com.google.android.gms".equals(packageName)) return "Google";
        var pm = context.getPackageManager();
        try {
            CharSequence label = pm.getApplicationLabel(pm.getApplicationInfo(packageName, 0));
            return TextUtils.isEmpty(label) ? packageName : label;
        } catch (android.content.pm.PackageManager.NameNotFoundException e) {
            // Package visibility may hide the app label, but not the selected component.
            return packageName;
        }
    }

    private AutofillClientProviderUtils() {}""")


def strings(s):
    anchor = '<message name="IDS_SANDIUM_AUTOFILL_SETTINGS_LABEL"'
    offset = s.index(anchor)
    start = s.rfind("\n", 0, offset) + 1
    indent = s[start:offset]
    if s.count(anchor) != 1 or not indent.isspace() or "IDS_SANDIUM_CURRENT_AUTOFILL_SERVICE" in s:
        raise ValueError("Expected one staged Sandium Autofill string anchor")
    entries = (
        '<message name="IDS_SANDIUM_CURRENT_AUTOFILL_SERVICE" desc="Read-only status of the selected Android autofill service." formatter_data="android_java">\n'
        '  Autofill service: <ph name="SERVICE_NAME">%1$s<ex>Google</ex></ph>\n'
        '</message>\n'
        '<message name="IDS_SANDIUM_INACTIVE_AUTOFILL_SERVICE" desc="Selected Android autofill service when it is not active in Sandium." formatter_data="android_java">\n'
        '  Autofill service: <ph name="SERVICE_NAME">%1$s<ex>Google</ex></ph> (not active in Sandium)\n'
        '</message>\n'
        '<message name="IDS_SANDIUM_NO_AUTOFILL_SERVICE" desc="Value when there is no Android autofill service." formatter_data="android_java">\n'
        '  None\n'
        '</message>\n'
    )
    return s[:start] + "".join(indent + line for line in entries.splitlines(True)) + s[start:]


def stage(root):
    pending = []
    for name, fn in ((FRAGMENT, fragment), (MEDIATOR, mediator), (UTILS, utils), (STRINGS, strings)):
        p = Path(root) / name
        if p.is_symlink() or not p.is_file():
            raise ValueError("Unexpected provider-display owner: " + name)
        pending.append((p, fn(p.read_text())))
    for p, result in pending:
        p.write_text(result)
