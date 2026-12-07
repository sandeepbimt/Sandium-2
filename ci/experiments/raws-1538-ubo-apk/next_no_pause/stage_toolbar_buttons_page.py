"""Open the toolbar button editor from a native Settings parent row."""
from pathlib import Path
import sys

JAVA = Path('chrome/android/java/src/org/chromium/chrome/browser/appearance/settings/AppearanceSettingsFragment.java')


def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError(f'Unexpected toolbar editor anchor: {old!r}')
    return s.replace(old, new, 1)


def transform(s):
    s = once(s, '    private static final String RAWS_TOOLBAR_PAGE = "sandium.toolbar.edit";',
            '''    private static final String RAWS_TOOLBAR_PAGE = "sandium.toolbar.edit";
    private static final String RAWS_TOOLBAR_BUTTONS_PAGE = "sandium.toolbar.buttons";''')
    s = once(s, '''        if (isRawSToolbarPage()) {
            buildRawSToolbarPage();
            return;
        }''', '''        if (isRawSToolbarPage()) {
            var arguments = getArguments();
            if (arguments != null && arguments.getBoolean(RAWS_TOOLBAR_BUTTONS_PAGE)) {
                buildRawSToolbarButtonsPage();
            } else {
                buildRawSToolbarPage();
            }
            return;
        }''')
    s = once(s, '''        addRawSTabGripPreference(screen);
        var buttons = new androidx.preference.PreferenceCategory(context);
        buttons.setKey("sandium_toolbar_buttons");
        buttons.setTitle(org.chromium.chrome.browser.toolbar.R.string.raws_toolbar_buttons);
        buttons.setOrder(2);
        screen.addPreference(buttons);''', '''        addRawSTabGripPreference(screen);
        var buttons = new org.chromium.components.browser_ui.settings.ChromeBasePreference(context);
        buttons.setKey("sandium_toolbar_buttons");
        buttons.setTitle(org.chromium.chrome.browser.toolbar.R.string.raws_toolbar_buttons);
        buttons.setIcon(R.drawable.sandium_setting_lower_bar);
        buttons.setOrder(2);
        buttons.setFragment(AppearanceSettingsFragment.class.getName());
        buttons.getExtras().putBoolean(RAWS_TOOLBAR_PAGE, true);
        buttons.getExtras().putBoolean(RAWS_TOOLBAR_BUTTONS_PAGE, true);
        screen.addPreference(buttons);
    }

    private void buildRawSToolbarButtonsPage() {
        var context = requireContext();
        mPageTitle.set(context.getString(org.chromium.chrome.browser.toolbar.R.string.raws_toolbar_buttons));
        var screen = getPreferenceManager().createPreferenceScreen(context);
        setPreferenceScreen(screen);''')
    for indent, name in ((12, 'row'), (8, 'reset'), (8, 'help')):
        s = once(s, ' ' * indent + f'buttons.addPreference({name});',
                 ' ' * indent + f'screen.addPreference({name});')
    s = once(s, '''        if (isRawSToolbarPage()) {
            updateAddressBarPref();
            return;
        }''', '''        if (isRawSToolbarPage()) {
            if (findPreference(PREF_ADDRESS_BAR) != null) updateAddressBarPref();
            return;
        }''')
    return s


def stage(root):
    p = root / JAVA
    if p.is_symlink():
        raise ValueError('Unexpected Appearance source symlink')
    p.write_text(transform(p.read_text()))
    print('SANDIUM_TOOLBAR_BUTTONS_PAGE_STAGED', flush=True)


if __name__ == '__main__':
    stage(Path(sys.argv[1]))
