"""Place Sandium toolbar customization and its native position row together."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

JAVA = Path('chrome/android/java/src/org/chromium/chrome/browser/appearance/settings/AppearanceSettingsFragment.java')
XML = Path('chrome/android/java/res/xml/appearance_preferences.xml')
AN = '{http://schemas.android.com/apk/res/android}'

def once(source, before, after):
    if source.count(before) != 1:
        raise ValueError(f'Unexpected toolbar settings anchor: {before!r}')
    return source.replace(before, after, 1)

def navigation_order(layout):
    nodes = {e.get(AN+'key'): e for e in ET.fromstring(layout)}
    nav = int(nodes['raws_parity_navigation'].attrib[AN+'order'])
    address = int(nodes['address_bar'].attrib[AN+'order'])
    general = int(nodes['raws_parity_general'].attrib[AN+'order'])
    if not nav < address < general:
        raise ValueError('Address bar row is no longer in Appearance → Navigation')
    if nodes['address_bar'].get(AN+'fragment') != (
            'org.chromium.chrome.browser.toolbar.settings.AddressBarSettingsFragment'):
        raise ValueError('Unexpected address-bar settings target')
    return address

def transform(source, order):
    source = once(source, '''    private void addRawSToolbarPreference() {
        var context = requireContext();
        if (!"io.github.sandeepbimt.raws".equals(context.getPackageName())
                || org.chromium.ui.base.DeviceFormFactor.isNonMultiDisplayContextOnTablet(context)
                || DeviceInfo.isDesktop()) return;
        var entry = new Preference(context);''', '''    private static boolean supportsRawSToolbarPage(Context context) {
        return "io.github.sandeepbimt.raws".equals(context.getPackageName())
                && !org.chromium.ui.base.DeviceFormFactor.isNonMultiDisplayContextOnTablet(context)
                && !DeviceInfo.isDesktop();
    }

    private void addRawSToolbarPreference() {
        var context = requireContext();
        if (!supportsRawSToolbarPage(context)) return;
        Preference addressBar = findPreference(PREF_ADDRESS_BAR);
        if (addressBar != null) getPreferenceScreen().removePreference(addressBar);
        var entry = new org.chromium.components.browser_ui.settings.ChromeBasePreference(context);
        entry.setOrder('''+str(order)+''');
        entry.setIcon(R.drawable.sandium_setting_address);''')
    source = once(source, '''        var screen = getPreferenceManager().createPreferenceScreen(context);
        setPreferenceScreen(screen);
        var visible''', '''        // Reuse the existing native Top/Bottom settings entry, including its icon and target.
        SettingsUtils.addPreferencesFromResource(this, R.xml.appearance_preferences);
        initAddressBarPref();
        Preference addressBar = findPreference(PREF_ADDRESS_BAR);
        if (addressBar != null) getPreferenceScreen().removePreference(addressBar);
        var screen = getPreferenceManager().createPreferenceScreen(context);
        setPreferenceScreen(screen);
        if (addressBar != null) {
            addressBar.setOrder(0);
            screen.addPreference(addressBar);
            updateAddressBarPref();
        }
        var visible''')
    source = once(source, '''        initBookmarkBarPref();
        initAddressBarPref();''', '''        initBookmarkBarPref();
        if (!supportsRawSToolbarPage(requireContext())) initAddressBarPref();''')
    source = once(source, '''        super.onStart();
        if (isRawSToolbarPage()) return;''', '''        super.onStart();
        if (isRawSToolbarPage()) {
            updateAddressBarPref();
            return;
        }''')
    # Keep the position row at the top regardless of category insertion order.
    for name, order in (('visible', 1), ('glide', 2), ('reset', 3), ('help', 4)):
        anchor = f'        screen.addPreference({name});'
        source = once(source, anchor, f'        {name}.setOrder({order});\n' + anchor)
    # Don't leave a search result highlighting a row no longer present in Appearance.
    source = once(source, '''                    if (!shouldShowAddressBarPref(context)) {''',
                  '''                    if (supportsRawSToolbarPage(context)
                            || !shouldShowAddressBarPref(context)) {''')
    return source

def stage(root):
    java, xml = root/JAVA, root/XML
    if java.is_symlink() or xml.is_symlink():
        raise ValueError('Unexpected Appearance settings source symlink')
    java.write_text(transform(java.read_text(), navigation_order(xml.read_text())))
    print('SANDIUM_TOOLBAR_NAVIGATION_SETTINGS_STAGED', flush=True)

if __name__ == '__main__':
    stage(Path(sys.argv[1]))
