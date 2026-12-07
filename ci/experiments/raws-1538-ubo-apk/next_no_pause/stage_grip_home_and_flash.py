"""Keep the Frosted gesture in one window and anchor Home to live browser controls."""
from pathlib import Path
import sys

CHROME = Path('chrome/android/java/src/org/chromium/chrome/browser')
ACTIVITY = CHROME / 'ChromeTabbedActivity.java'
DRAWER = CHROME / 'SandiumFrostedTabsDrawer.java'


def one(source, before, after):
    if source.count(before) != 1:
        raise ValueError(f'Unexpected grip source anchor: {before!r}')
    return source.replace(before, after, 1)


def activity(s):
    s = one(s, '        private @Nullable View mToolbar;',
            '        private @Nullable View mToolbar;\n        private @Nullable View mHomeControls;')
    s = one(s, '            boolean eligible = canUseRawSTabGrip() && (drawer == null || !drawer.isOpen() || mPreview);',
            '''            boolean eligible = canUseRawSTabGrip()
                    && (drawer == null || mPreview || !drawer.blocksGrip());''')
    s = one(s, '''            if (toolbar == null || !toolbar.isShown()
                    || !toolbar.getGlobalVisibleRect(mToolbarBounds) || mHost.getWidth() == 0
                    || mToolbarBounds.height() < dp(24)) {
                if (mTracking || mPreview) cancelNow();
                if (getVisibility() != INVISIBLE) setVisibility(INVISIBLE);
                return true;
            }
            boolean top = org.chromium.chrome.browser.toolbar.ToolbarPositionController
                    .shouldShowToolbarOnTop(getActivityTab());''', '''            var controls = getBrowserControlsManager();
            if (controls == null || mHost.getWidth() == 0) {
                if (mTracking || mPreview) cancelNow();
                if (getVisibility() != INVISIBLE) setVisibility(INVISIBLE);
                return true;
            }
            boolean top = controls.getControlsPosition()
                    == BrowserControlsStateProvider.ControlsPosition.TOP;
            if (isTabRegularNtp(getActivityTab())) {
                View home = mHomeControls;
                if (home == null || !home.isAttachedToWindow()) {
                    home = ChromeTabbedActivity.this.findViewById(R.id.control_container);
                    mHomeControls = home;
                }
                // Native Home's visible bar is owned by the browser controls container.
                // A whole-screen container is not a valid toolbar anchor.
                if (hasGripAnchor(home) && mToolbarBounds.height() <= dp(112)) toolbar = home;
            }
            if (!hasGripAnchor(toolbar) || toolbar == null) {
                if (mTracking || mPreview) cancelNow();
                if (getVisibility() != INVISIBLE) setVisibility(INVISIBLE);
                return true;
            }''')
    s = one(s, '''        @Override
        protected void onDraw(android.graphics.Canvas canvas)''', '''        private boolean hasGripAnchor(@Nullable View view) {
            return view != null && view.isShown() && view.getGlobalVisibleRect(mToolbarBounds)
                    && mToolbarBounds.height() >= dp(24);
        }

        @Override
        protected void onDraw(android.graphics.Canvas canvas)''')
    return s


def drawer(s):
    s = one(s, '    public void open() {', '''    boolean blocksGrip() {
        // Keep it out of the closing animation too, not just the open state.
        return mOpen || (mRoot != null && mRoot.getVisibility() == View.VISIBLE);
    }

    public void open() {''')
    s = one(s, '''        hostRoot(root, !isSecure() && glassWanted());
        root.requestApplyInsets();
        finishGripOrRegularOpen();''', '''        if (mGlass && isSecure()) {
            dismissNow();
            return;
        }
        setGlassPreviewTouchMode(false);
        finishGripOrRegularOpen();''')
    s = one(s, '''        // A separate glass window would steal the grip's in-flight touch. Rehost
        // only after release commits the drag, using the existing secure-window rule.
        hostRoot(root, !gripPreview && !selector.getCurrentModel().isIncognito()
                && !isSecure() && glassWanted());''', '''        // Keep one host through the pull and release. While dragging, the glass
        // window is not touchable: the activity retains the grip's touch stream.
        hostRoot(root, !selector.getCurrentModel().isIncognito()
                && !isSecure() && glassWanted(), gripPreview);''')
    s = one(s, '        if (mGripPreviewModel != currentModel()) {',
            '        if (mGripPreviewModel != currentModel() || (mGlass && isSecure())) {')
    s = one(s, '''    private void hostRoot(FrameLayout root, boolean glass) {''', '''    private void setGlassPreviewTouchMode(boolean preview) {
        Dialog dialog = mGlassWindow;
        Window window = dialog == null ? null : dialog.getWindow();
        if (window == null) return;
        window.setFlags(preview ? WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE : 0,
                WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE);
    }

    private void hostRoot(FrameLayout root, boolean glass, boolean gripPreview) {''')
    s = one(s, '            if (glass && mGlassWindow != null && !mGlassWindow.isShowing()) mGlassWindow.show();',
            '''            if (glass && mGlassWindow != null) {
                setGlassPreviewTouchMode(gripPreview);
                if (!mGlassWindow.isShowing()) mGlassWindow.show();
            }''')
    s = one(s, '        setBlur(mProgress);\n        window.show();',
            '        setGlassPreviewTouchMode(gripPreview);\n        setBlur(mProgress);\n        window.show();')
    return s


def stage(root):
    files = [(root / path, fn) for path, fn in [(ACTIVITY, activity), (DRAWER, drawer)]]
    if any(path.is_symlink() for path, _ in files):
        raise ValueError('Unexpected grip Java source symlink')
    updated = [(path, fn(path.read_text())) for path, fn in files]
    for path, data in updated:
        path.write_text(data)
    print('SANDIUM_GRIP_HOME_AND_FLASH_STAGED', flush=True)


if __name__ == '__main__':
    stage(Path(sys.argv[1]))
