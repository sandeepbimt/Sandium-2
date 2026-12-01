"""Remove the unusable Passwords entry and identify the chosen Google autofill provider."""
from pathlib import Path
import re
import sys

CHROME = "chrome/android/java/src/org/chromium/chrome/browser/"
AUTOFILL = ("chrome/browser/autofill/android/java/src/org/chromium/chrome/browser/autofill/")
FRAGMENT = CHROME + "autofill/settings/AutofillAndPasswordsFragment.java"
UTILS = AUTOFILL + "AutofillClientProviderUtils.java"
MEDIATOR = AUTOFILL + "settings/options/AutofillOptionsMediator.java"
STRINGS = "chrome/browser/ui/android/strings/android_chrome_strings.grd"
MAIN = "chrome/android/java/res/xml/main_preferences.xml"

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError(f"Expect one autofill settings source anchor: {old[:180]!r}")
    return s.replace(old, new, 1)

def adjust_passwords(s):
    s = once(s, "import org.chromium.chrome.browser.password_manager.ManagePasswordsReferrer;\n",
             "import org.chromium.chrome.browser.password_manager.LoginDbDeprecationUtilBridge;\n"
             "import org.chromium.chrome.browser.password_manager.ManagePasswordsReferrer;\n")
    s = once(s, "import org.chromium.chrome.browser.password_manager.PasswordManagerLauncher;\n",
             "import org.chromium.chrome.browser.password_manager.PasswordManagerLauncher;\n"
             "import org.chromium.chrome.browser.password_manager.PasswordManagerUtilBridge;\n")
    s = once(s, "        passwordsPreference.setProfile(getProfile());\n",
                "        passwordsPreference.setProfile(getProfile());\n"
                "        passwordsPreference.setVisible(shouldShowPasswords(getProfile()));\n")
    s = once(s, "    private static boolean shouldShowAutofillAiSettings() {",
        """    private static boolean shouldShowPasswords(Profile profile) {
        // Never hide the entry if upstream may use it to recover exported legacy credentials.
        return PasswordManagerUtilBridge.isPasswordManagerAvailable()
                || LoginDbDeprecationUtilBridge.hasPasswordsInCsv(profile);
    }

    private static boolean shouldShowAutofillAiSettings() {""")
    s = once(s, "mPageTitle.set(getString(R.string.autofill_and_passwords_settings_title));",
             "mPageTitle.set(getString(R.string.sandium_autofill_settings_label));")
    # Keep the index and the UI in agreement. A removed entry cannot be renamed.
    s = once(s, """                        indexData.updateEntryForKey(
                                getPrefFragmentName(), PREF_PASSWORDS,
                                R.string.raws_autofill_passwords_row);""",
        """                        if (shouldShowPasswords(profile)) {
                            indexData.updateEntryForKey(
                                    getPrefFragmentName(), PREF_PASSWORDS,
                                    R.string.raws_autofill_passwords_row);
                        } else {
                            indexData.removeEntry(getUniqueId(PREF_PASSWORDS));
                        }""")
    return once(s, "                    if (!shouldShowAutofillAiSettings()) {",
        """                    if (!shouldShowPasswords(profile)) {
                        indexData.removeEntry(getUniqueId(PREF_PASSWORDS));
                    }
                    if (!shouldShowAutofillAiSettings()) {""")

def adjust_utils(s):
    if "AWG_PACKAGE_NAME" in s:
        raise ValueError("Apply the RawS Android Google provider patch before the settings polish.")
    return once(s, "    private AutofillClientProviderUtils() {}",
        """    /** Whether Google is the Android-selected autofill service (not necessarily active in RawS). */
    public static boolean isGoogleSelectedAsAndroidAutofillService() {
        AutofillManager manager =
                ContextUtils.getApplicationContext().getSystemService(AutofillManager.class);
        return "com.google.android.gms".equals(getAutofillServicePackage(manager));
    }

    private AutofillClientProviderUtils() {}""")

def adjust_hint(s):
    old = """        return SpanApplier.applySpans(
                getString(
                        should3pToggleBeReadOnly()
                                ? R.string.autofill_options_hint_3p_setting_disabled
                                : R.string.autofill_options_hint_3p_setting_ready),"""
    new = """        boolean readOnly = should3pToggleBeReadOnly();
        int hintRes = readOnly ? R.string.autofill_options_hint_3p_setting_disabled
                : R.string.autofill_options_hint_3p_setting_ready;
        if (!readOnly && AutofillClientProviderUtils.isGoogleSelectedAsAndroidAutofillService()) {
            hintRes = AutofillClientProviderUtils.isPlatformAutofillEnabledForProfile(mProfile)
                    ? R.string.sandium_autofill_google_provider_active
                    : R.string.sandium_autofill_google_provider_selected;
        }
        return SpanApplier.applySpans(
                getString(hintRes),"""
    return once(s, old, new)

def preference_row(s, key):
    pattern = (r'(?m)^    <[\w.]+\s+(?:(?!/>).)*?android:key="'
               + re.escape(key) + r'"(?:(?!/>).)*?/>\n')
    found = re.findall(pattern, s, re.DOTALL)
    if len(found) != 1:
        raise ValueError(f"Expected one Settings entry: {key}")
    return found[0]

def move_autofill_to_general(s):
    section = preference_row(s, "raws_parity_autofill")
    entry = preference_row(s, "autofill_and_passwords")
    default_browser = preference_row(s, "default_browser")
    general = preference_row(s, "basics_section")
    display = preference_row(s, "advanced_section")
    if (not s.index(general) < s.index(default_browser) < s.index(display)
            or 'android:order="31"' in s
            or "AutofillAndPasswordsFragment" not in entry):
        raise ValueError("Expected current General settings structure")
    updated = re.sub(r'android:order="\d+"', 'android:order="31"', entry)
    updated = once(updated, "@string/autofill_and_passwords_settings_title",
                   "@string/sandium_autofill_settings_label")
    s = once(s, section, "")
    s = once(s, entry, "")
    # Keep the original key and fragment, preserving navigation and Settings search.
    return once(s, default_browser, default_browser + "\n" + updated)

def move_rate_to_about(s):
    support = preference_row(s, "raws_parity_support")
    rate = preference_row(s, "raws_parity_rate")
    about = preference_row(s, "raws_parity_about")
    about_app = preference_row(s, "about_chrome")
    developer = preference_row(s, "developer")
    if not s.index(support) < s.index(rate) < s.index(about) < s.index(about_app):
        raise ValueError("Expected existing Support and About sections")
    if s.count('android:order="93"') != 1 or 'android:order="94"' in s:
        raise ValueError("Expected free About ordering after Developer options is moved")
    rate = once(rate, 'android:order="81"', 'android:order="93"')
    s = once(s, developer, once(developer, 'android:order="93"', 'android:order="94"'))
    s = once(s, support, "")
    s = once(s, preference_row(s, "raws_parity_rate"), "")
    return once(s, about_app, about_app + "\n" + rate)

def organize_main(s):
    return move_rate_to_about(move_autofill_to_general(s))

def adjust_strings(s):
    found = list(re.finditer(
        r'(?m)^([ \t]*)<message\s+name="IDS_AUTOFILL_OPTIONS_HINT_3P_SETTING_READY"(?=\s|>)',
        s))
    if len(found) != 1 or "IDS_SANDIUM_AUTOFILL_GOOGLE_PROVIDER_" in s:
        raise ValueError("Missing or duplicate Autofill GRIT anchor")
    ind = found[0].group(1)
    rows = [
        ("IDS_SANDIUM_AUTOFILL_SETTINGS_LABEL",
         "Sandium Settings item and page title for password and form autofill preferences.",
         "Autofill"),
        ("IDS_SANDIUM_AUTOFILL_GOOGLE_PROVIDER_SELECTED",
         "Shown when Android uses Google as the selected provider but browser autofill is off.",
         "Google is selected in <ph name=\"LINK_BEGIN\">&lt;link&gt;</ph>Android settings<ph name=\"LINK_END\">&lt;/link&gt;</ph>. Turn on autofill here to use it."),
        ("IDS_SANDIUM_AUTOFILL_GOOGLE_PROVIDER_ACTIVE",
         "Shown when browser autofill is using the Google service selected in Android.",
         "Autofill service: Google. Change in <ph name=\"LINK_BEGIN\">&lt;link&gt;</ph>Android settings<ph name=\"LINK_END\">&lt;/link&gt;</ph>."),
    ]
    xml = "".join(f'{ind}<message name="{key}" desc="{desc}" formatter_data="android_java">\n'
                  f'{ind}  {label}\n{ind}</message>\n' for key, desc, label in rows)
    pos = found[0].start()
    return s[:pos] + xml + s[pos:]

PARTS = {FRAGMENT: adjust_passwords, UTILS: adjust_utils, MEDIATOR: adjust_hint, STRINGS: adjust_strings, MAIN: organize_main}

def stage(src):
    out = {}
    for name, fn in PARTS.items():
        path = src / name
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"Expected a regular file for Autofill settings: {name}")
        out[path] = fn(path.read_text())
    for path, s in out.items():
        path.write_text(s)

if __name__ == "__main__":
    stage(Path(sys.argv[1]))
