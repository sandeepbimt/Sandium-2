"""Scoped global settings/menu adjustments after the approved RawS UI patch series."""
from pathlib import Path
import re
import xml.etree.ElementTree as ET

BASE = "chrome/android/java/"
PRIV = BASE + "src/org/chromium/chrome/browser/privacy/settings/PrivacySettings.java"
LENS = BASE + "src/org/chromium/chrome/browser/settings/RawsProtectionSettings.java"
MAIN = BASE + "res/xml/main_preferences.xml"
PRIV_XML = BASE + "res/xml/privacy_preferences.xml"
LENS_XML = BASE + "res/xml/raws_protection_preferences.xml"
STRINGS = BASE + "res/values/raws_global_shield_strings.xml"
MENU = ("chrome/browser/ui/android/appmenu/internal/java/src/org/chromium/chrome/"
        "browser/ui/appmenu/SandiumPagedMenu.java")
ANDROID = "{http://schemas.android.com/apk/res/android}"

def once(s, a, b):
    if s.count(a) != 1:
        raise ValueError(f"Expected precisely one source anchor: {a[:170]}")
    return s.replace(a, b, 1)

def match(s, pattern):
    out = list(re.finditer(pattern, s, re.MULTILINE | re.DOTALL))
    if len(out) != 1:
        raise ValueError(f"Expected precisely one source signature: {pattern}")
    return out[0].group()

def remove_row(xml, key):
    pattern = rf'^    <[\w.]+\s+(?:(?!/>).)*?android:key="{re.escape(key)}"(?:(?!/>).)*?/>\n'
    return once(xml, match(xml, pattern), "")

def organized(privacy, lens):
    imports = [
        "org.chromium.chrome.browser.RawSClearOnExit",
        "org.chromium.components.user_prefs.UserPrefs",
    ]
    cookie = "org.chromium.chrome.browser.privacy.settings.RawSCookieSettingsEntry"
    for path in imports[0], "org.chromium.chrome.browser.privacy.secure_dns.SecureDnsSettings":
        privacy = once(privacy, f"import {path};\n", "")
    const = '    private static final String PREF_RAWS_NO_HISTORY_ALL_SITES = "raws.no_history.all_sites";\n'
    privacy = once(privacy, const, "")
    privacy = once(privacy, '    private static final String PREF_SECURE_DNS = "secure_dns";\n', "")
    body = match(privacy, r'^        var noHistory = new ChromeSwitchPreference.*?(?=\n        Preference privacyGuidePreference)')
    clear = match(privacy, r'^        if \(RawSClearOnExit.isAvailable[^\n]+\n'
                           r'            var screen = getPreferenceScreen\(\);.*?^        \}\n')
    dns = match(privacy, r'^        Preference secureDnsPref = findPreference\(PREF_SECURE_DNS\);.*?^        \}\n\n')
    for piece in body, clear, dns:
        privacy = once(privacy, piece, "")
    for path in imports + [cookie]:
        if "import "+path+";\n" not in lens:
            lens = once(lens, "import org.chromium.chrome.R;\n",
                        f"import org.chromium.chrome.R;\nimport {path};\n")
    cls = 'public final class RawsProtectionSettings extends ChromeBaseSettingsFragment {\n'
    lens = once(lens, cls, cls+const)
    anchor = '        SettingsUtils.addPreferencesFromResource(this, R.xml.raws_protection_preferences);\n'
    lens = once(lens, anchor, anchor + '        addSandiumPrivacyControls();\n')
    helper = '    private void addSandiumPrivacyControls() {\n'
    helper += body.strip('\n') + '\n' + clear + '    }\n\n'
    lens = once(lens, '    private static final String EXTRA_CONTENT_FILTERS',
                helper+'    private static final String EXTRA_CONTENT_FILTERS')
    return privacy, lens

def remove_global_lens_status(xml, java):
    xml = remove_row(xml, "raws_global_protection_status")
    status = match(java,
        r'^        Preference status = findPreference\("raws_global_protection_status"\);\n'
        r'        if \(status != null\) \{\n'
        r'            status\.setSummary\(globalAds == 0 \? R\.string\.raws_global_ads_off\n'
        r'                    : globalAds < 0 \? R\.string\.raws_ui_unknown\n'
        r' +: RawsProtectionCopy\.currentStatusStringId\(\)\);\n'
        r'        \}\n')
    return xml, once(java, status, "")


def stage(src, menu=True):
    paths = [PRIV, LENS, MAIN, PRIV_XML, LENS_XML, STRINGS] + ([MENU] if menu else [])
    notes = {n: (src/n).read_text() for n in paths}
    notes[PRIV], notes[LENS] = organized(notes[PRIV], notes[LENS])
    notes[PRIV_XML] = remove_row(notes[PRIV_XML], "secure_dns")
    notes[LENS_XML] = remove_row(notes[LENS_XML], "raws_protection_privacy")
    notes[LENS_XML], notes[LENS] = remove_global_lens_status(notes[LENS_XML], notes[LENS])
    label = '        android:title="@string/raws_ui_shields_and_privacy"/>'
    notes[MAIN] = once(notes[MAIN], label, label + '''
     
    <org.chromium.components.browser_ui.settings.ChromeBasePreference
        android:fragment="org.chromium.chrome.browser.privacy.settings.PrivacySettings"
        android:key="raws_main_privacy_security"
        android:order="12"
        android:title="@string/prefs_privacy_security"/>'''.replace("\n     \n", "\n\n"))
    notes[STRINGS] = once(notes[STRINGS],
        match(notes[STRINGS], r'^    <string name="raws_ui_shields_and_privacy">[^<]+</string>'),
        '    <string name="raws_ui_shields_and_privacy">Global Lens controls</string>')
    if menu:
        anchor = '''    private Set<String> directoryAvailable() {
        Set<String> available = editableKeys();
'''
        notes[MENU] = once(notes[MENU], anchor, anchor + '''        available.removeAll(Set.of("back_menu_id", "forward_menu_id", "help_id",
                "help_parent_menu_id", "home_menu_id", "homepage_menu_id"));
''')
    for name in (MAIN, PRIV_XML, LENS_XML, STRINGS):
        ET.fromstring(notes[name])
    route = "org.chromium.chrome.browser.privacy.settings.PrivacySettings"
    assert notes[MAIN].count(route) == 1 and route not in notes[LENS_XML]
    assert "raws_protection_secure_dns" in notes[LENS_XML] and 'android:key="secure_dns"' not in notes[PRIV_XML]
    for n, data in notes.items():
        if data != (src/n).read_text():
            (src/n).write_text(data)

if __name__ == "__main__":
    import sys
    stage(Path(sys.argv[1]), "--fixture-without-menu" not in sys.argv)
