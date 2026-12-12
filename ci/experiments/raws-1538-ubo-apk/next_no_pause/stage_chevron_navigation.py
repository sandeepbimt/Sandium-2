"""Group Chevron navigation settings; reserve a stationary hold for New tab."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

JAVA = Path('chrome/android/java/src/org/chromium/chrome/browser')
ACTIVITY = JAVA/'ChromeTabbedActivity.java'
SETTINGS = JAVA/'appearance/settings/AppearanceSettingsFragment.java'
STRINGS = Path('chrome/android/java/res/values/raws_main_settings_strings.xml')

def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f'Unexpected Chevron navigation source anchor: {old[:100]!r}')
    return source.replace(old, new, 1)

def activity(s):
    s = once(s, '    private void installRawSChevronTabsGesture() {', '''    public static boolean isRawSChevronHoldEnabled(android.content.Context context) {
        return rawsChevronPreferences(context).getBoolean("sandium.toolbar.chevron_hold", true);
    }

    public static void setRawSChevronHoldEnabled(android.content.Context context, boolean enabled) {
        rawsChevronPreferences(context).edit().putBoolean("sandium.toolbar.chevron_hold", enabled).apply();
    }

    // This belongs to the window stream, not the page/tab being replaced.
    private boolean mRawSChevronHoldConsumed;

    private void installRawSChevronTabsGesture() {''')
    s = once(s, '''        if (action == android.view.MotionEvent.ACTION_DOWN) {
            swipe.cancel();
            swipe.arm(event);
        } else if (swipe.ownsStream()) {''', '''        if (action == android.view.MotionEvent.ACTION_DOWN) {
            mRawSChevronHoldConsumed = false;
            swipe.cancel();
            swipe.arm(event);
        } else if (mRawSChevronHoldConsumed) {
            if (action == android.view.MotionEvent.ACTION_UP
                    || action == android.view.MotionEvent.ACTION_CANCEL) {
                mRawSChevronHoldConsumed = false;
            }
            return true;
        } else if (swipe.ownsStream()) {''')
    s = once(s, '''        private boolean mTop, mOwned, mPreview;

        boolean ownsStream()''', '''        private boolean mTop, mOwned, mPreview;
        private boolean mSwipeEnabled;
        private @Nullable View mHoldButton;
        private long mHoldDownTime;
        private final Runnable mHold = this::openNewTabFromHold;

        private void cancelHold() {
            var button = mHoldButton;
            mHoldButton = null;
            if (button != null) button.removeCallbacks(mHold);
        }

        private void openNewTabFromHold() {
            var button = mHoldButton;
            cancelHold();
            if (button == null || mOwned || mRawSChevronHoldConsumed || !samePage()
                    || !isRawSChevronHoldEnabled(ChromeTabbedActivity.this)
                    || !button.isAttachedToWindow() || !button.isShown() || !button.isEnabled()
                    || !button.isPressed()) {
                return;
            }
            mRawSChevronHoldConsumed = true;
            var cancel = android.view.MotionEvent.obtain(mHoldDownTime,
                    android.os.SystemClock.uptimeMillis(), android.view.MotionEvent.ACTION_CANCEL,
                    mX, mY, 0);
            try {
                ChromeTabbedActivity.super.dispatchTouchEvent(cancel);
            } finally {
                cancel.recycle();
            }
            reset();
            button.performHapticFeedback(android.view.HapticFeedbackConstants.LONG_PRESS);
            getCurrentTabCreator().launchNtp(TabLaunchType.FROM_CHROME_UI);
        }

        boolean ownsStream()''')
    s = once(s, '''            if (e.getToolType(0) != android.view.MotionEvent.TOOL_TYPE_FINGER
                    || !isRawSChevronSwipeEnabled(ChromeTabbedActivity.this) || !available()) {''', '''            mSwipeEnabled = isRawSChevronSwipeEnabled(ChromeTabbedActivity.this);
            boolean holdEnabled = isRawSChevronHoldEnabled(ChromeTabbedActivity.this);
            if (e.getToolType(0) != android.view.MotionEvent.TOOL_TYPE_FINGER
                    || (!mSwipeEnabled && !holdEnabled) || !available()) {''')
    s = once(s, '''            traceRawSChevron("armed");
        }''', '''            traceRawSChevron("armed");
            if (holdEnabled && RawSChevronSwipePolicy.inColumn(x, y,
                        mChevron.left, mChevron.right, mChevron.top, mChevron.bottom)) {
                mHoldButton = button;
                mHoldDownTime = e.getDownTime();
                button.postDelayed(mHold, Math.max(500,
                        android.view.ViewConfiguration.getLongPressTimeout()));
            }
        }''')
    s = once(s, '''            float travel = travel(e), cross = cross(e);
            if (action == android.view.MotionEvent.ACTION_MOVE) {
                if (RawSChevronSwipePolicy.begins(travel, cross, mSlop)) return true;''', '''            float travel = travel(e), cross = cross(e);
            if (action == android.view.MotionEvent.ACTION_MOVE) {
                if (mHoldButton != null && travel * travel + cross * cross >= mSlop * mSlop) {
                    cancelHold();
                }
                if (mSwipeEnabled && RawSChevronSwipePolicy.begins(travel, cross, mSlop)) return true;''')
    s = once(s, '                if (opens(e, tracker)) return true;',
             '                cancelHold();\n                if (mSwipeEnabled && opens(e, tracker)) return true;')
    s = once(s, '        void begin(android.view.MotionEvent e) {',
             '        void begin(android.view.MotionEvent e) {\n            cancelHold();')
    # Limit reset edit to the chevron gesture class, not another nested class.
    start = s.index('    private final class RawSChevronTabsGesture {')
    end = s.index('    private boolean showSandiumFrostedTabs()', start)
    return s[:start] + once(s[start:end], '        private void reset() {',
             '        private void reset() {\n            cancelHold();') + s[end:]

def settings(s):
    s = once(s, '    private static final String RAWS_TOOLBAR_BUTTONS_PAGE = "sandium.toolbar.buttons";',
             '''    private static final String RAWS_TOOLBAR_BUTTONS_PAGE = "sandium.toolbar.buttons";
    private static final String RAWS_CHEVRON_PAGE = "sandium.toolbar.chevron";''')
    s = once(s, '''            if (arguments != null && arguments.getBoolean(RAWS_TOOLBAR_BUTTONS_PAGE)) {
                buildRawSToolbarButtonsPage();''', '''            if (arguments != null && arguments.getBoolean(RAWS_CHEVRON_PAGE)) {
                buildRawSChevronPage();
            } else if (arguments != null && arguments.getBoolean(RAWS_TOOLBAR_BUTTONS_PAGE)) {
                buildRawSToolbarButtonsPage();''')
    s = once(s, '''        swipe.setTitle(R.string.raws_chevron_swipe_title);
        swipe.setIcon(R.drawable.sandium_setting_tabs);
        swipe.setOrder(1);
        swipe.setOnPreferenceClickListener(v -> {
            showRawSChevronSwipeSettings();
            return true;
        });''', '''        swipe.setTitle(R.string.raws_chevron_navigation_title);
        swipe.setIcon(org.chromium.chrome.browser.toolbar.R.drawable.raws_page_toolbar_forward);
        swipe.setOrder(1);
        swipe.setFragment(AppearanceSettingsFragment.class.getName());
        swipe.getExtras().putBoolean(RAWS_TOOLBAR_PAGE, true);
        swipe.getExtras().putBoolean(RAWS_CHEVRON_PAGE, true);''')
    return once(s, '    private void showRawSChevronSwipeSettings() {', '''    private void buildRawSChevronPage() {
        var context = requireContext();
        mPageTitle.set(context.getString(R.string.raws_chevron_navigation_title));
        var screen = getPreferenceManager().createPreferenceScreen(context);
        setPreferenceScreen(screen);

        var swipe = new org.chromium.components.browser_ui.settings.ChromeBasePreference(context);
        swipe.setKey("sandium_chevron_swipe_option");
        swipe.setTitle(AddressBarPreference.isToolbarConfiguredToShowOnTop()
                ? R.string.raws_chevron_navigation_swipe_down
                : R.string.raws_chevron_navigation_swipe_up);
        swipe.setSummary(R.string.raws_chevron_navigation_switch_tabs);
        swipe.setOrder(0);
        swipe.setOnPreferenceClickListener(v -> {
            showRawSChevronSwipeSettings();
            return true;
        });
        screen.addPreference(swipe);

        var hold = new androidx.preference.SwitchPreferenceCompat(context);
        hold.setKey("sandium_chevron_hold_option");
        hold.setTitle(R.string.raws_chevron_navigation_long_press);
        hold.setSummary(R.string.raws_chevron_navigation_new_tab);
        hold.setOrder(1);
        hold.setPersistent(false);
        hold.setChecked(org.chromium.chrome.browser.ChromeTabbedActivity
                .isRawSChevronHoldEnabled(context));
        hold.setOnPreferenceChangeListener((preference, enabled) -> {
            org.chromium.chrome.browser.ChromeTabbedActivity
                    .setRawSChevronHoldEnabled(context, (Boolean) enabled);
            return true;
        });
        screen.addPreference(hold);
    }

    private void showRawSChevronSwipeSettings() {''')

def strings(s):
    s = once(s, '</resources>', '''    <string name="raws_chevron_navigation_title">Chevron navigation</string>
    <string name="raws_chevron_navigation_swipe_up">Swipe up</string>
    <string name="raws_chevron_navigation_swipe_down">Swipe down</string>
    <string name="raws_chevron_navigation_switch_tabs">Open the tab switcher</string>
    <string name="raws_chevron_navigation_long_press">Long press</string>
    <string name="raws_chevron_navigation_new_tab">Hold the chevron to open a new tab</string>
</resources>''')
    ET.fromstring(s)
    return s

def stage(root):
    updated = {}
    for rel, transform in ((ACTIVITY, activity), (SETTINGS, settings), (STRINGS, strings)):
        path = root/rel
        if not path.is_file() or path.is_symlink():
            raise ValueError(f'Unexpected Chevron stage file: {rel}')
        updated[path] = transform(path.read_text(encoding='utf-8'))
    for path, text in updated.items():
        path.write_text(text, encoding='utf-8')
    print('SANDIUM_CHEVRON_NAVIGATION_STAGED', flush=True)

if __name__ == '__main__':
    stage(Path(sys.argv[1]))
