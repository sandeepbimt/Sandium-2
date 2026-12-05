"""Show the Android provider at Settings > Autofill; keep the existing activation flow."""
from pathlib import Path
import hashlib
import json
import xml.etree.ElementTree as ET

from stage_autofill_settings import FRAGMENT as LEGACY, MAIN as MAIN_XML, STRINGS
from stage_autofill_display import FRAGMENT, MEDIATOR
from stage_open_links import MAIN

OPEN_SETTINGS = "IDS_SANDIUM_OPEN_ANDROID_AUTOFILL_SETTINGS"
OPTION = 'org.chromium.chrome.browser.autofill.settings.options.AutofillOptionsFragment'
LEGACY_CLASS = 'org.chromium.chrome.browser.autofill.settings.AutofillAndPasswordsFragment'
PKG = 'io.github.sandeepbimt.raws'


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Expected unique flat Autofill anchor: {old[:180]!r}")
    return source.replace(old, new, 1)


def main(source):
    source = once(source, f'import org.chromium.chrome.browser.autofill.settings.SettingsNavigationHelper;\n',
        f'import org.chromium.chrome.browser.autofill.settings.SettingsNavigationHelper;\n'
        f'import {OPTION};\n'
        'import org.chromium.chrome.browser.autofill.settings.options.AutofillOptionsReferrer;\n')
    old = '                    return SettingsNavigationHelper.showAutofillAndPasswordsSettings(getContext());'
    return once(source, old, f'''                    if ("{PKG}".equals(requireContext().getPackageName())) {{
                        SettingsNavigationFactory.createSettingsNavigation(requireContext())
                                .startSettings(
                                        requireContext(),
                                        AutofillOptionsFragment.class,
                                        AutofillOptionsFragment.createRequiredArgs(
                                                AutofillOptionsReferrer.AUTOFILL_AND_PASSWORDS_FRAGMENT),
                                        /* addToBackStack= */ true);
                        return true;
                    }}
{old}''')


def main_xml(source):
    tag = f'android:fragment="{LEGACY_CLASS}"\n        android:key="autofill_and_passwords"'
    return once(source, tag, tag.replace(LEGACY_CLASS, OPTION))


def legacy(source):
    source = once(source, '''            Preference payments = findPreference(PREF_AUTOFILL_PAYMENTS);
            payments.setTitle(R.string.raws_autofill_payments_row);
            payments.setOrder(3);
            Preference addresses = findPreference(PREF_AUTOFILL_ADDRESSES);
            addresses.setTitle(R.string.raws_autofill_addresses_row);
            addresses.setOrder(4);''', '''            findPreference(PREF_AUTOFILL_PAYMENTS).setVisible(false);
            findPreference(PREF_AUTOFILL_ADDRESSES).setVisible(false);''')
    return once(source, '''                        indexData.updateEntryForKey(
                                getPrefFragmentName(), PREF_AUTOFILL_PAYMENTS,
                                R.string.raws_autofill_payments_row);
                        indexData.updateEntryForKey(
                                getPrefFragmentName(), PREF_AUTOFILL_ADDRESSES,
                                R.string.raws_autofill_addresses_row);''',
        '''                        indexData.removeEntry(getUniqueId(PREF_AUTOFILL_PAYMENTS));
                        indexData.removeEntry(getUniqueId(PREF_AUTOFILL_ADDRESSES));
                        // Main Settings already indexes the direct Autofill page.
                        indexData.removeEntry(autofillSettingsEntryId);''')


def fragment(source):
    source = once(source, 'import org.chromium.chrome.browser.autofill.R;\n',
        'import org.chromium.chrome.browser.autofill.AutofillClientProviderUtils;\n'
        'import org.chromium.chrome.browser.autofill.R;\n')
    source = once(source, 'import org.chromium.components.browser_ui.settings.ChromeSwitchPreference;\n',
        'import org.chromium.components.browser_ui.settings.ChromeBasePreference;\n'
        'import org.chromium.components.browser_ui.settings.ChromeSwitchPreference;\n')
    source = once(source, '    private @AutofillOptionsReferrer int mReferrer;\n',
        '    private @AutofillOptionsReferrer int mReferrer;\n'
        '    private @Nullable Preference mAndroidAutofillSettings;\n')
    source = once(source, f'''        if ("{PKG}".equals(requireContext().getPackageName())) {{
            getThirdPartyFillingOption().setVisible(false);
        }}''', f'''        if ("{PKG}".equals(requireContext().getPackageName())) {{
            getThirdPartyFillingOption().setVisible(false);
            Preference row = new ChromeBasePreference(getPreferenceManager().getContext());
            row.setPersistent(false);
            row.setOrder(1);
            row.setSummary(R.string.sandium_open_android_autofill_settings);
            row.setOnPreferenceClickListener(preference -> {{
                AutofillOptionsMediator.openAndroidAutofillSettings(requireContext());
                return true;
            }});
            mAndroidAutofillSettings = row;
            refreshAndroidAutofillSettings();
            getPreferenceScreen().addPreference(row);
        }}''')
    source = once(source, '    public SettableMonotonicObservableSupplier<String> getPageTitle() {',
        '''    public void onResume() {
        super.onResume();
        refreshAndroidAutofillSettings();
    }

    private void refreshAndroidAutofillSettings() {
        Preference row = mAndroidAutofillSettings;
        if (row == null) return;
        CharSequence provider = AutofillClientProviderUtils.getSelectedAndroidAutofillServiceLabel();
        row.setTitle(getString(R.string.sandium_current_autofill_service,
                provider != null ? provider : getString(R.string.sandium_no_autofill_service)));
    }

    @Override
    public SettableMonotonicObservableSupplier<String> getPageTitle() {''')
    return once(source, '''        Bundle extras = getArguments();
        assert extras.containsKey(AUTOFILL_OPTIONS_REFERRER)''', f'''        Bundle extras = getArguments();
        if ("{PKG}".equals(requireContext().getPackageName())
                && (extras == null || !extras.containsKey(AUTOFILL_OPTIONS_REFERRER))) {{
            // Main Settings search can use the XML route without passing a bundle.
            return AutofillOptionsReferrer.SETTINGS_SEARCH;
        }}
        assert extras != null && extras.containsKey(AUTOFILL_OPTIONS_REFERRER)''')


def mediator(source):
    source = once(source, '        return isAutofillAiEnabled()\n                ? context.getString(R.string.autofill_settings_title)',
        f'''        if ("{PKG}".equals(context.getPackageName())) {{
            return context.getString(R.string.sandium_autofill_settings_label);
        }}
        return isAutofillAiEnabled()
                ? context.getString(R.string.autofill_settings_title)''')
    source = once(source, '''    private void onLinkToAndroidSettingsClicked(View unusedView) {
        IntentUtils.safeStartActivity(mContext, createAutofillServiceChangeIntent());
    }''', '''    private void onLinkToAndroidSettingsClicked(View unusedView) {
        openAndroidAutofillSettings(mContext);
    }

    static void openAndroidAutofillSettings(Context context) {
        IntentUtils.safeStartActivity(context, createAutofillServiceChangeIntent());
    }''')
    start = source.index('        if (isSandium()) {', source.index('    private SpannableString getHintSummary() {'))
    end = source.index('        if (AutofillClientProviderUtils.getAndroidAutofillFrameworkAvailability', start)
    region = source[start:end]
    source = once(source, region, '''        if (isSandium()) {
            @Nullable String providerPackage =
                    AutofillClientProviderUtils.getSelectedAndroidAutofillServicePackage();
            if (AutofillClientProviderUtils.getAndroidAutofillFrameworkAvailability(prefs())
                    == AndroidAutofillAvailabilityStatus.NOT_ALLOWED_BY_POLICY) {
                return SpannableString.valueOf(getString(R.string.autofill_options_hint_policy));
            }
            if (providerPackage != null
                    && !AutofillClientProviderUtils.isPlatformAutofillEnabledForProfile(mProfile)
                    && canEnableSandiumAutofill()) {
                return SpanApplier.applySpans(
                        mContext.getString(R.string.sandium_enable_autofill_action),
                        new SpanApplier.SpanInfo("<link>", "</link>",
                                new ChromeClickableSpan(mContext, unused ->
                                        onEnableSandiumAutofillClicked(providerPackage))));
            }
            // The provider card replaces the normal status-only hint.
            return SpannableString.valueOf("");
        }
''')
    return source

BINDER = FRAGMENT.replace("Fragment.java", "ViewBinder.java")


def binder(source):
    return once(source, '''            view.getHint().setVisible(model.get(THIRD_PARTY_TOGGLE_HINT) != null);''',
        '''            CharSequence hint = model.get(THIRD_PARTY_TOGGLE_HINT);
            view.getHint().setVisible(hint != null && hint.length() != 0);''')


def strings(source):
    a = '      <message name="IDS_SANDIUM_CURRENT_AUTOFILL_SERVICE"'
    if OPEN_SETTINGS in source:
        raise ValueError("Duplicate Android Autofill link")
    added = '''      <message name="IDS_SANDIUM_OPEN_ANDROID_AUTOFILL_SETTINGS" desc="Action to open the Android operating system screen to choose an autofill service." formatter_data="android_java">
        Open Android Autofill settings
      </message>
      <message name="IDS_SANDIUM_ENABLE_AUTOFILL_ACTION" desc="Link to activate the selected Android autofill service in Sandium." formatter_data="android_java">
        <ph name="LINK_BEGIN">&lt;link&gt;</ph>Enable in Sandium<ph name="LINK_END">&lt;/link&gt;</ph>
      </message>
'''
    return once(source,a,added+a)


TRANSFORMS = {MAIN: main, MAIN_XML: main_xml, LEGACY: legacy, FRAGMENT: fragment,
              MEDIATOR: mediator, BINDER: binder, STRINGS: strings}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def stage(root: Path):
    pins = json.loads((Path(__file__).with_name("flat-sandium-autofill-pins.json")).read_text())
    if set(pins) != set(TRANSFORMS):
        raise ValueError("Unexpected flat Autofill pin manifest")
    writes = {}
    for rel, transform in TRANSFORMS.items():
        p = root / rel
        if p.is_symlink() or not p.is_file():
            raise ValueError("Unexpected flat Autofill source: " + rel)
        before = p.read_bytes()
        if sha(before) != pins[rel]["before"]:
            raise ValueError("Flat Autofill input drift: " + rel)
        after = transform(before.decode())
        if p.suffix in {".xml", ".grd"}:
            ET.fromstring(after)
        if sha(after.encode()) != pins[rel]["after"]:
            raise ValueError("Flat Autofill output drift: " + rel)
        writes[p] = after
    for p, after in writes.items():
        p.write_bytes(after.encode())
