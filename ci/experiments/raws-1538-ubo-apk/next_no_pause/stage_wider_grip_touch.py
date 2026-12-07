"""Expand horizontal grip swipe starts, without making nearby taps into dead taps."""
from pathlib import Path
import sys

ACTIVITY = Path('chrome/android/java/src/org/chromium/chrome/browser/ChromeTabbedActivity.java')


def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError(f'Unexpected widened grip anchor: {old!r}')
    return s.replace(old, new, 1)


def transform(s):
    anchor = '    private @Nullable RawSTabGripView mRawSTabGrip;'
    s = once(s, anchor, anchor + '''

    private android.view.@Nullable MotionEvent mRawSGripWingDown;
    private @Nullable Tab mRawSGripWingTab;
    private org.chromium.url.@Nullable GURL mRawSGripWingUrl;
    private boolean mRawSGripWingTop;
    private boolean mRawSGripWingOwnsTouch;

    private void clearRawSGripWingDown() {
        var down = mRawSGripWingDown;
        mRawSGripWingDown = null;
        mRawSGripWingTab = null;
        mRawSGripWingUrl = null;
        if (down != null) down.recycle();
    }

    @Override
    public boolean dispatchTouchEvent(android.view.MotionEvent event) {
        var grip = mRawSTabGrip;
        int action = event.getActionMasked();
        if (action == android.view.MotionEvent.ACTION_DOWN) {
            clearRawSGripWingDown();
            mRawSGripWingOwnsTouch = false;
            var tab = grip == null ? null : getActivityTab();
            if (grip != null && tab != null && canUseRawSTabGrip()
                    && event.getToolType(0) == android.view.MotionEvent.TOOL_TYPE_FINGER
                    && grip.inWideSwipeWing(event.getRawX(), event.getRawY())) {
                // Observe the edge of the swipe target, but leave taps with their normal view.
                mRawSGripWingDown = android.view.MotionEvent.obtain(event);
                mRawSGripWingTab = tab;
                mRawSGripWingUrl = tab.getUrl();
                mRawSGripWingTop = grip.mTop;
            }
        } else if (mRawSGripWingOwnsTouch) {
            if (grip != null) grip.onTouchEvent(event);
            if (action == android.view.MotionEvent.ACTION_UP
                    || action == android.view.MotionEvent.ACTION_CANCEL) {
                mRawSGripWingOwnsTouch = false;
            }
            return true;
        } else {
            var down = mRawSGripWingDown;
            if (down != null) {
                var tab = getActivityTab();
                if (grip == null || grip.getVisibility() != View.VISIBLE
                        || !canUseRawSTabGrip() || grip.mTop != mRawSGripWingTop
                        || tab == null || tab != mRawSGripWingTab
                        || !tab.getUrl().equals(mRawSGripWingUrl) || event.getPointerCount() != 1
                        || action == android.view.MotionEvent.ACTION_CANCEL) {
                    clearRawSGripWingDown();
                } else if (action == android.view.MotionEvent.ACTION_MOVE) {
                    float travel = (grip.mTop ? 1f : -1f)
                            * (event.getRawY() - down.getRawY()) / grip.mDensity;
                    float cross = (event.getRawX() - down.getRawX()) / grip.mDensity;
                    float min = Math.max(4f, grip.mSlop / grip.mDensity);
                    if (RawSTabGripPolicy.begins(travel, cross, min)) {
                        // Only a qualified vertical pull cancels the page gesture. Do not
                        // replay touches to the webpage or open the drawer on an edge tap.
                        var start = android.view.MotionEvent.obtain(down);
                        clearRawSGripWingDown();
                        var cancel = android.view.MotionEvent.obtain(event);
                        try {
                            cancel.setAction(android.view.MotionEvent.ACTION_CANCEL);
                            super.dispatchTouchEvent(cancel);
                            mRawSGripWingOwnsTouch = true;
                            if (mRawSTabGrip == grip && grip.onTouchEvent(start)) {
                                grip.onTouchEvent(event);
                            }
                        } finally {
                            cancel.recycle();
                            start.recycle();
                        }
                        return true;
                    }
                    if (Math.abs(cross) > min || travel < -min) clearRawSGripWingDown();
                } else if (action == android.view.MotionEvent.ACTION_UP) {
                    clearRawSGripWingDown();
                }
            }
        }
        return super.dispatchTouchEvent(event);
    }
''')
    s = once(s, '''        int dp(float v) { return Math.round(v * mDensity); }''',
            '''        int dp(float v) { return Math.round(v * mDensity); }

        boolean inWideSwipeWing(float x, float y) {
            if (getVisibility() != VISIBLE || !isShown() || getWidth() == 0) return false;
            // The established center hit box keeps its size. Add 14dp on each side,
            // in a short band around the pill and never in the OS back gesture insets.
            getLocationOnScreen(mGripScreenPosition);
            mHost.getLocationOnScreen(mOrigin);
            float left = mGripScreenPosition[0];
            float localY = y - mGripScreenPosition[1];
            float inkY = mTop ? dp(8) : getHeight() - dp(8);
            return RawSTabGripPolicy.inWing(x, localY, left, left + getWidth(),
                    Math.max(left - dp(14), mOrigin[0] + mSafeInsets.left),
                    Math.min(left + getWidth() + dp(14),
                            mOrigin[0] + mHost.getWidth() - mSafeInsets.right),
                    inkY, dp(10), getHeight());
        }''')
    s = once(s, '        private final int[] mToolbarOrigin = new int[2];',
            '        private final int[] mToolbarOrigin = new int[2];\n        private final int[] mGripScreenPosition = new int[2];')
    s = once(s, '        private static final float DISTANCE_DP = 112f;',
            '''        private static final float DISTANCE_DP = 112f;

        static boolean inWing(float x, float y, float left, float right,
                float safeLeft, float safeRight, float inkY, float yRadius, float height) {
            return (x < left || x >= right) && x >= safeLeft && x < safeRight
                    && y >= 0f && y < height && Math.abs(y - inkY) <= yRadius;
        }''')
    s = once(s, '    public void onPauseWithNative() {',
            '    public void onPauseWithNative() {\n        clearRawSGripWingDown();')
    s = once(s, '    public void onDestroyInternal() {',
            '    public void onDestroyInternal() {\n        clearRawSGripWingDown();')
    return s


def stage(root):
    p = root / ACTIVITY
    if p.is_symlink():
        raise ValueError('Unexpected activity symlink')
    p.write_text(transform(p.read_text()))
    print('SANDIUM_WIDER_GRIP_TOUCH_STAGED', flush=True)


if __name__ == '__main__':
    stage(Path(sys.argv[1]))
