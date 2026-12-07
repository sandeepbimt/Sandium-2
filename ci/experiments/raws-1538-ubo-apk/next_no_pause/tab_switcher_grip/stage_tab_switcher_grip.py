"""Wire an optional-next Sandium grip against the reviewed #1705 browser UI."""
from pathlib import Path
import hashlib
import sys
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
CHROME = Path('chrome/android/java/src/org/chromium/chrome/browser')
ACTIVITY = CHROME/'ChromeTabbedActivity.java'
DRAWER = CHROME/'SandiumFrostedTabsDrawer.java'
LAYOUT_MANAGER = CHROME/'compositor/layouts/LayoutManagerChrome.java'
SETTINGS = CHROME/'appearance/settings/AppearanceSettingsFragment.java'
STRINGS = Path('chrome/android/java/res/values/raws_main_settings_strings.xml')
FILES = (ACTIVITY, DRAWER, LAYOUT_MANAGER, SETTINGS, STRINGS)

PINNED_TEMPLATES = {'activity.java.in': '165ffc0d2849ed4f36022e6cf5c03925bff2bca5406a5bb40fe575989f5d03e1', 'settings.java.in': 'b1e38abe785861774be3dd41979d23851e940d38721c033fc08c0c22cbaafe08'}

def template(name):
    p = HERE/name
    if p.is_symlink() or not p.is_file():
        raise ValueError(f'Unsafe reviewed grip template: {name}')
    data = p.read_bytes()
    if hashlib.sha256(data).hexdigest() != PINNED_TEMPLATES[name]:
        raise ValueError(f'Unexpected reviewed grip template: {name}')
    return data.decode('utf-8') + '\n'

def one(text, before, after):
    if text.count(before) != 1:
        raise ValueError(f'Tab grip anchor count {text.count(before)}: {before!r}')
    return text.replace(before, after, 1)

def activity(s):
    anchor='    private boolean showSandiumFrostedTabs() {'
    s=one(s, anchor, template('activity.java.in') + anchor)
    s=one(s, anchor+'''
        if (isFinishing()''', anchor+'''
        var drawer = getOrCreateSandiumFrostedTabs();
        if (drawer == null) return false;
        drawer.open();
        return drawer.isOpen();
    }

    private @Nullable SandiumFrostedTabsDrawer getOrCreateSandiumFrostedTabs() {
        if (isFinishing()''')
    start=s.index('    private @Nullable SandiumFrostedTabsDrawer getOrCreateSandiumFrostedTabs() {')
    end=s.index('    private void onTabSwitcherClicked()',start)
    body=s[start:end]
    if body.count('return false;')!=2:
        raise ValueError('Unexpected drawer eligibility checks')
    body=body.replace('return false;', 'return null;')
    body=one(body, '''        mSandiumFrostedTabs.open();
        return mSandiumFrostedTabs.isOpen();''', '''        return mSandiumFrostedTabs;''')
    s=s[:start]+body+s[end:]
    s=one(s, '''            super.finishNativeInitialization();
            getWindow().getDecorView().post(this::flushSandiumTabSwitcherRequest);''',
          '''            super.finishNativeInitialization();
            installRawSTabGrip();
            getWindow().getDecorView().post(this::flushSandiumTabSwitcherRequest);''')
    s=one(s, '''        super.onWindowFocusChanged(hasFocus);
        if (hasFocus && mSandiumTabSwitcherRequested)''',
          '''        super.onWindowFocusChanged(hasFocus);
        var grip = mRawSTabGrip;
        if (grip != null) {
            if (hasFocus) grip.reloadStyle();
            else grip.cancelNow();
        }
        if (hasFocus && mSandiumTabSwitcherRequested)''')
    s=one(s, '    public void onPauseWithNative() {', '''    public void onPauseWithNative() {
        var grip = mRawSTabGrip;
        if (grip != null) grip.cancelNow();''')
    return one(s, '''    public void onDestroyInternal() {
        if (mSandiumFrostedTabs != null)''', '''    public void onDestroyInternal() {
        var grip = mRawSTabGrip;
        mRawSTabGrip = null;
        if (grip != null) {
            grip.cancelNow();
            if (grip.getParent() instanceof ViewGroup parent) parent.removeView(grip);
        }
        if (mSandiumFrostedTabs != null)''')

def drawer(s):
    s=one(s,'    private boolean mOpen;', '''    private boolean mOpen;
    private @Nullable TabModel mGripPreviewModel;''')
    s=one(s,'    public void open() {', '''    public void open() {
        openInternal(false);
    }

    boolean beginGripPreview() {
        TabModel model = currentModel();
        if (mOpen || model == null || model.isIncognito()) return false;
        mGripPreviewModel = model;
        openInternal(true);
        if (!mOpen) mGripPreviewModel = null;
        return mGripPreviewModel != null;
    }

    void setGripProgress(float value) {
        if (!mOpen || mGripPreviewModel == null) return;
        if (mGripPreviewModel != currentModel()) {
            dismissNow();
            return;
        }
        applyProgress(value);
    }

    void finishGripPreview(boolean open) {
        TabModel model = mGripPreviewModel;
        if (model == null) return;
        if (!mOpen || currentModel() != model || model.isIncognito()) {
            dismissNow();
            return;
        }
        if (!open) {
            // Do not dispatch the regular close path: a short pull must not create Home
            // or produce the normal fold haptic. Keep the preview inaccessible until gone.
            animateTo(0f, this::dismissNow);
            return;
        }
        mGripPreviewModel = null;
        FrameLayout root = mRoot;
        if (root == null) {
            dismissNow();
            return;
        }
        root.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_AUTO);
        hostRoot(root, !isSecure() && glassWanted());
        root.requestApplyInsets();
        finishGripOrRegularOpen();
    }

    void abortGripPreview() {
        if (mGripPreviewModel != null) dismissNow();
    }

    private void openInternal(boolean gripPreview) {''')
    s=one(s, '''        hostRoot(root, !selector.getCurrentModel().isIncognito() && !isSecure() && glassWanted());
        root.setVisibility(View.VISIBLE);
        // Native''', '''        // A separate glass window would steal the grip's in-flight touch. Rehost
        // only after release commits the drag, using the existing secure-window rule.
        hostRoot(root, !gripPreview && !selector.getCurrentModel().isIncognito()
                && !isSecure() && glassWanted());
        root.setImportantForAccessibility(gripPreview
                ? View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
                : View.IMPORTANT_FOR_ACCESSIBILITY_AUTO);
        root.setVisibility(View.VISIBLE);
        root.requestApplyInsets();
        if (gripPreview) {
            applyProgress(0f);
            if (mBackCallback != null) mBackCallback.setEnabled(true);
            return;
        }
        finishGripOrRegularOpen();
    }

    private void finishGripOrRegularOpen() {
        FrameLayout root = mRoot;
        if (root == null) return;
        // Native''')
    s=one(s, '''    public void close() {
''', '''    public void close() {
        if (mGripPreviewModel != null) {
            dismissNow();
            return;
        }
''')
    s=one(s, '    public void dismissNow() {', '''    public void dismissNow() {
        mGripPreviewModel = null;''')
    return one(s, '''                new FrameLayout(mActivity) {
                    @Override
                    protected void onSizeChanged''', '''                new FrameLayout(mActivity) {
                    @Override
                    public boolean dispatchTouchEvent(MotionEvent event) {
                        if (mGripPreviewModel != null) return true;
                        return super.dispatchTouchEvent(event);
                    }

                    @Override
                    protected void onSizeChanged''')

def layout_manager(s):
    s=one(s, '    private @Nullable Runnable mSandiumTabSwitcherAction;', '''    private @Nullable Runnable mSandiumTabSwitcherAction;
    private boolean mSandiumTabGripInstalled;

    public void setSandiumTabGripInstalled() {
        mSandiumTabGripInstalled = true;
    }''')
    return one(s, '''            return direction == showTabSwitcherScrollDirection && mSupportsSwipeToShowTabSwitcher;''',
               '''            return !mSandiumTabGripInstalled && direction == showTabSwitcherScrollDirection
                    && mSupportsSwipeToShowTabSwitcher;''')

def settings(s):
    anchor='    private void buildRawSToolbarPage() {'
    s=one(s,anchor,template('settings.java.in')+anchor)
    s=one(s, '        var visible = new androidx.preference.PreferenceCategory(context);',
          '        addRawSTabGripPreference(screen);\n        var visible = new androidx.preference.PreferenceCategory(context);')
    for var,old in [('visible',1),('glide',2),('reset',3),('help',4)]:
        s=one(s, f'        {var}.setOrder({old});', f'        {var}.setOrder({old+1});')
    return s

def strings(s):
    values={
        'title':'Tab switcher grip',
        'position':'Position',
        'position_number':'Position %1$d',
        'thickness':'Thickness',
        'transparency':'Transparency',
        'color':'Color',
        'color_value':'Color: %1$s',
        'reset':'Reset to default',
        'apply':'Apply',
        'blue':'Sandium blue',
        'white':'Soft white',
        'charcoal':'Charcoal',
        'mint':'Mint',
        'amber':'Amber',
        'lilac':'Lilac',
    }
    values_xml=''.join(f'    <string name="raws_tab_grip_{k}">{escape(v)}</string>\n' for k,v in values.items())
    out=one(s,'</resources>', values_xml+'</resources>')
    ET.fromstring(out)
    return out

def stage(root):
    updates={}
    for p,transform in zip(FILES,(activity,drawer,layout_manager,settings,strings),strict=True):
        f=root/p
        if f.is_symlink() or not f.is_file():
            raise ValueError(f'Unexpected #1705 source: {p}')
        updates[f]=transform(f.read_text())
    for f,s in updates.items():
        f.write_text(s)
    print('SANDIUM_TAB_SWITCHER_GRIP_STAGED', flush=True)

if __name__=='__main__':
    stage(Path(sys.argv[1]))
