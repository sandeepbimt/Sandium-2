"""Skip the redundant Frosted confirmation; animate ordinary bulk dismissal."""
from pathlib import Path
import sys

TARGET = Path('chrome/android/java/src/org/chromium/chrome/browser/SandiumFrostedTabsDrawer.java')

def once(s, before, after):
    if s.count(before) != 1:
        raise ValueError(f'Unexpected Frosted Close all anchor: {before!r}')
    return s.replace(before, after, 1)

def transform(s):
    begin = s.index('    private void closeAllTabs() {')
    end = s.index('    // Views for the rows.', begin)
    old = s[begin:end]
    if ('AlertDialog.Builder' not in old or 'if (model.isIncognito()) dismissNow();' not in old
            or 'TabClosingSource.GRID_TAB_SWITCHER' not in old):
        raise ValueError('Expected #1705 Close all implementation')
    s = s[:begin] + '''    private void closeAllTabs() {
        TabModel model = currentModel();
        if (!mOpen || mOpeningHomeFromEmpty || model == null || model.getCount() == 0
                || mActivity.isFinishing() || mActivity.isDestroyed()) return;
        boolean privateModel = model.isIncognito();
        if (privateModel) dismissNow();
        // No Sandium confirmation for ordinary tabs. Keep Chromium's own protection
        // for actions affecting shared/saved groups.
        model.getTabRemover().closeTabs(
                TabClosureParams.closeAllTabs()
                        .tabClosingSource(TabClosingSource.GRID_TAB_SWITCHER)
                        .build(),
                /* allowDialog= */ true);
        if (!privateModel && mOpen && currentModel() == model && model.getCount() == 0) {
            mCloseAllMotion = true;
            close(); // The #1705 empty-drawer path puts Sandium Home behind the animation.
        }
    }

''' + s[end:]
    s = once(s, '    private boolean mOpeningHomeFromEmpty;',
             '    private boolean mOpeningHomeFromEmpty;\n    private boolean mCloseAllMotion;')
    s = once(s, '        mOpen = true;\n        mObservedSelector = selector;',
             '        mOpen = true;\n        mCloseAllMotion = false;\n        mObservedSelector = selector;')
    s = once(s, '    public void dismissNow() {\n        mOpeningHomeFromEmpty = false;',
             '    public void dismissNow() {\n        mCloseAllMotion = false;\n        mOpeningHomeFromEmpty = false;')
    s = once(s, '        animator.setDuration(Math.round(DURATION_MS * Math.abs(target - mProgress)));', '''        long duration = mCloseAllMotion && !mOpen && target == 0f ? 180 : DURATION_MS;
        animator.setDuration(Math.round(duration * Math.abs(target - mProgress)));''')
    s = once(s, '        if (panel != null) panel.setTranslationX(-mSide * (1f - mProgress) * (mPanelWidth > 0 ? mPanelWidth : panel.getWidth()));', '''        if (panel != null) {
            panel.setAlpha(mCloseAllMotion && !mOpen ? mProgress : 1f);
            panel.setTranslationX(-mSide * (1f - mProgress)
                    * (mPanelWidth > 0 ? mPanelWidth : panel.getWidth()));
        }''')
    return s

def stage(root):
    f = root/TARGET
    if f.is_symlink():
        raise ValueError('Unexpected Frosted drawer symlink')
    f.write_text(transform(f.read_text()))
    print('SANDIUM_CLOSE_ALL_ONE_TAP_STAGED', flush=True)

if __name__ == '__main__':
    stage(Path(sys.argv[1]))
