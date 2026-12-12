"""Replay the signed input stages and check the Chevron settings and event lanes."""
from pathlib import Path
import runpy
import sys
import tempfile
import xml.etree.ElementTree as ET

KIT = Path(__file__).resolve().parent
REPO = KIT.parents[3]
posts = REPO/'raws-adblock/production-postimages'
load = lambda f: runpy.run_path(str(KIT/f))
swipe = load('chevron-swipe-settings/stage_chevron_swipe_settings.py')
hold = load('stage_chevron_navigation.py')
gesture = (KIT/'chevron-tabs-gesture/chevron.java.in').read_text()
act = swipe['activity'](gesture) + '    private boolean showSandiumFrostedTabs() { return false; }\n'
act = load('stage_chevron_hitbox_and_release.py')['transform'](act)
new_act = hold['activity'](act)
assert act.count('mRawSChevronHoldConsumed') == 0
assert new_act.count('launchNtp(TabLaunchType.FROM_CHROME_UI)') == 1
assert 'travel * travel + cross * cross >= mSlop * mSlop' in new_act
assert 'Math.max(500,' in new_act and 'ViewConfiguration.getLongPressTimeout()' in new_act
assert '(!mSwipeEnabled && !holdEnabled)' in new_act and 'if (mSwipeEnabled && opens' in new_act
assert new_act.index('else if (mRawSChevronHoldConsumed)') < new_act.index('else if (swipe.ownsStream())')
assert '            reset();\n            button.performHapticFeedback' in new_act
assert '        void begin(android.view.MotionEvent e) {\n            cancelHold();' in new_act

custom = runpy.run_path(str(KIT.parent/'custom_toolbar/stage_customize_toolbar.py'))
settings = custom['settings_text']((posts/'0e3703a594d5703dea4c852119c822eb35816f27f69df59fe9e52efe54ee74b5').read_text())
nav = load('stage_toolbar_navigation_settings.py')
layout = (posts/'f2f72f1a546df18105758b9a853044108b04592ae99cd55e6717e26ab7364707').read_text()
settings = nav['transform'](settings, nav['navigation_order'](layout))
settings = load('tab_switcher_grip/stage_tab_switcher_grip.py')['settings'](settings)
with tempfile.TemporaryDirectory() as temp:
    base = Path(temp)
    group = load('stage_toolbar_button_group.py')
    for rel, text in ((group['JAVA'],settings),(group['RES'],'<resources></resources>')):
        (base/rel).parent.mkdir(parents=True,exist_ok=True)
        (base/rel).write_text(text)
    group['stage'](base)
    settings=(base/group['JAVA']).read_text()
settings=load('stage_grip_position_slider.py')['settings'](settings)
settings=load('stage_toolbar_buttons_page.py')['transform'](settings)
settings=load('chevron-tabs-gesture/stage_chevron_tabs.py')['settings'](settings)
settings=swipe['settings'](settings)
new_settings=hold['settings'](settings)
assert 'swipe.setIcon(org.chromium.chrome.browser.toolbar.R.drawable.raws_page_toolbar_forward)' in new_settings
entry = new_settings[new_settings.index('    private void buildRawSChevronPage() {'):new_settings.index('    private void showRawSChevronSwipeSettings() {')]
assert entry.count('screen.addPreference(')==2
assert 'SwipeSettings();' in entry and 'setRawSChevronHoldEnabled(context' in entry
assert 'sandium_toolbar_chevron_swipe' in new_settings and 'buttons.setOrder(2);' in new_settings
strings=hold['strings'](swipe['strings']('<resources></resources>'))
assert [n.text for n in ET.fromstring(strings) if n.get('name')=='raws_chevron_navigation_title']==['Chevron navigation']
if len(sys.argv)>1:
    out=Path(sys.argv[1])
    out.mkdir(parents=True,exist_ok=True)
    (out/'ChromeTabbedActivity.java').write_text('class ChromeTabbedActivity extends Activity {\n'+new_act+'\n}\n')
    (out/'AppearanceSettingsFragment.java').write_text(new_settings)
print('PASS: signed gesture preimage, Appearance stage chain, two entries, shared icon, independent hold settings')
