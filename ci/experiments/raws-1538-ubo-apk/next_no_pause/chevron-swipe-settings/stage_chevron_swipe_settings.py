"""Expose one chevron gesture switch and a brief actual-toolbar demonstration."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

BASE=Path('chrome/android/java/src/org/chromium/chrome/browser')
ACTIVITY=BASE/'ChromeTabbedActivity.java'
SETTINGS=BASE/'appearance/settings/AppearanceSettingsFragment.java'
STRINGS=Path('chrome/android/java/res/values/raws_main_settings_strings.xml')
HERE=Path(__file__).resolve().parent

def once(s,a,b):
    if s.count(a)!=1:
        raise ValueError(f'Unexpected chevron settings anchor: {a[:95]!r}')
    return s.replace(a,b,1)

def activity(s):
    s=once(s,'    private void installRawSChevronTabsGesture() {','''    @SuppressWarnings("UseSharedPreferencesManagerFromChromeCheck")
    private static android.content.SharedPreferences rawsChevronPreferences(android.content.Context context) {
        return context.getSharedPreferences("sandium-toolbar", android.content.Context.MODE_PRIVATE);
    }

    public static boolean isRawSChevronSwipeEnabled(android.content.Context context) {
        return rawsChevronPreferences(context).getBoolean("sandium.toolbar.chevron_swipe", true);
    }

    public static void setRawSChevronSwipeEnabled(android.content.Context context, boolean enabled) {
        rawsChevronPreferences(context).edit().putBoolean("sandium.toolbar.chevron_swipe", enabled).apply();
    }

    private void installRawSChevronTabsGesture() {''')
    return once(s,'''            if (e.getToolType(0) != android.view.MotionEvent.TOOL_TYPE_FINGER || !available()) return;''',
                '''            if (e.getToolType(0) != android.view.MotionEvent.TOOL_TYPE_FINGER
                    || !isRawSChevronSwipeEnabled(ChromeTabbedActivity.this) || !available()) return;''')

def settings(s):
    s=once(s,'        screen.addPreference(addressBar);\n','''        screen.addPreference(addressBar);
        var swipe = new org.chromium.components.browser_ui.settings.ChromeBasePreference(context);
        swipe.setKey("sandium_toolbar_chevron_swipe");
        swipe.setTitle(R.string.raws_chevron_swipe_title);
        swipe.setIcon(R.drawable.sandium_setting_tabs);
        swipe.setOrder(1);
        swipe.setOnPreferenceClickListener(v -> {
            showRawSChevronSwipeSettings();
            return true;
        });
        screen.addPreference(swipe);
''')
    s=once(s,'        buttons.setOrder(1);','        buttons.setOrder(2);')
    return once(s,'    private void buildRawSToolbarPage() {',
                (HERE/'demo.java.in').read_text()+'    private void buildRawSToolbarPage() {')

def strings(s):
    s=once(s,'</resources>','''    <string name="raws_chevron_swipe_title">Tab switcher swipe</string>
    <string name="raws_chevron_swipe_toggle">Swipe to open tabs</string>
    <string name="raws_chevron_swipe_top">Start anywhere in the chevron column of the address bar and swipe down. Tap the chevron for Glide Up.</string>
    <string name="raws_chevron_swipe_bottom">Start anywhere in the chevron column of the address bar and swipe up. Tap the chevron for Glide Up.</string>
    <string name="raws_chevron_swipe_preview_hint">Search or type URL</string>
    <string name="raws_chevron_swipe_done">Done</string>
</resources>''')
    ET.fromstring(s)
    return s

def stage(root):
    out={}
    for rel,fn in ((ACTIVITY,activity),(SETTINGS,settings),(STRINGS,strings)):
        path=root/rel
        if path.is_symlink():
            raise ValueError('Unexpected symlink: '+str(rel))
        out[path]=fn(path.read_text())
    for p,s in out.items():
        p.write_text(s)
    print('SANDIUM_CHEVRON_SWIPE_TOGGLE_AND_DEMO_STAGED',flush=True)

if __name__=='__main__':
    stage(Path(sys.argv[1]))
