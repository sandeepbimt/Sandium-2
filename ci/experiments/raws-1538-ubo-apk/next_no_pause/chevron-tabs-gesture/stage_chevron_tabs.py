"""Replace the painted grip and editor with the existing full-height chevron column."""
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

BASE=Path('chrome/android/java/src/org/chromium/chrome/browser')
ACTIVITY=BASE/'ChromeTabbedActivity.java'
SETTINGS=BASE/'appearance/settings/AppearanceSettingsFragment.java'
LAYOUT=BASE/'compositor/layouts/LayoutManagerChrome.java'
STRINGS=Path('chrome/android/java/res/values/raws_main_settings_strings.xml')
HERE=Path(__file__).resolve().parent

def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f'Unexpected chevron gesture anchor: {old[:95]!r}')
    return source.replace(old,new,1)

def activity(s):
    start=s.index('    // Sandium\'s tab-grip hit box belongs')
    old_begin=s.index('    private boolean canUseRawSTabGrip()', start)
    old_end=s.index('    public record RawSTabGripStyle(', old_begin)
    eligibility=s[old_begin:old_end].replace('canUseRawSTabGrip','canUseRawSChevronTabs')
    end=s.index('    private boolean showSandiumFrostedTabs()', old_end)
    s=s[:start]+eligibility+(HERE/'chevron.java.in').read_text()+s[end:]
    s=once(s, '            installRawSTabGrip();','            installRawSChevronTabsGesture();')
    s=once(s,'''        var grip = mRawSTabGrip;
        if (grip != null) {
            if (hasFocus) grip.reloadStyle();
            else grip.cancelNow();
        }''','''        if (!hasFocus && mRawSChevronTabs != null) mRawSChevronTabs.cancel();''')
    s=once(s,'''        clearRawSGripWingDown();
        var grip = mRawSTabGrip;
        if (grip != null) grip.cancelNow();''','''        if (mRawSChevronTabs != null) mRawSChevronTabs.cancel();''')
    s=once(s,'''        clearRawSGripWingDown();
        var grip = mRawSTabGrip;
        mRawSTabGrip = null;
        if (grip != null) {
            grip.cancelNow();
            if (grip.getParent() instanceof ViewGroup parent) parent.removeView(grip);
        }''','''        if (mRawSChevronTabs != null) mRawSChevronTabs.cancel();
        mRawSChevronTabs = null;''')
    assert 'RawSTabGrip' not in s and 'mRawSGripWing' not in s
    return s

def settings(s):
    start=s.index('    private void addRawSTabGripPreference(')
    end=s.index('    private void buildRawSToolbarPage()',start)
    s=s[:start]+s[end:]
    s=once(s,'        addRawSTabGripPreference(screen);\n','')
    s=once(s,'        buttons.setOrder(2);','        buttons.setOrder(1);')
    assert 'RawSTabGrip' not in s and 'GripToolbarPreview' not in s
    return s

def layout(s):
    assert 'setSandiumTabGripInstalled' in s and 'mSandiumTabGripInstalled' in s
    s=s.replace('setSandiumTabGripInstalled','setSandiumChevronSwipeInstalled').replace(
        'mSandiumTabGripInstalled','mSandiumChevronSwipeInstalled')
    # The normal route already checks eligibility before dispatching, but also
    # gate the shared endpoint so no direct handler can open from outside the
    # chevron. This flag stays set even when the new gesture preference is off.
    return once(s, '        private void showTabSwitcherFromSwipe() {\n',
                '        private void showTabSwitcherFromSwipe() {\n'
                '            if (mSandiumChevronSwipeInstalled) return;\n')

def strings(s):
    out,n=re.subn(r'^    <string name="raws_tab_grip_[^"]+">[^\n]*</string>\n','',s,flags=re.M)
    if n < 10 or 'name="raws_tab_grip_' in out:
        raise ValueError('Grip settings resources do not match')
    ET.fromstring(out)
    return out

def stage(root):
    methods=((ACTIVITY,activity),(SETTINGS,settings),(LAYOUT,layout),(STRINGS,strings))
    changes={}
    for rel,fn in methods:
        p=root/rel
        if p.is_symlink():
            raise ValueError('Unexpected symlink: '+str(p))
        changes[p]=fn(p.read_text())
    for p,s in changes.items():
        p.write_text(s)
    print('SANDIUM_FULL_HEIGHT_CHEVRON_TABS_STAGED',flush=True)

if __name__=='__main__':
    stage(Path(sys.argv[1]))
