"""Do not turn a vertical drag across Sandium's resting URL field into a tap."""
from pathlib import Path
import sys

URL_BAR = Path("chrome/browser/ui/android/omnibox/java/src/org/chromium/chrome/browser/omnibox/UrlBar.java")


def transform(s):
    anchor = """    @Override
    public boolean onTouchEvent(MotionEvent event) {
        int action = event.getActionMasked();
"""
    out = """    private boolean mRawSRestingUrlTouch;
    private boolean mRawSRestingUrlSwipe;
    private float mRawSUrlTouchX;
    private float mRawSUrlTouchY;
    private int mRawSUrlTouchSlop;

    private static boolean isRawSVerticalUrlSwipe(float dx, float dy, float touchSlop) {
        return Math.abs(dy) > touchSlop && Math.abs(dy) >= 1.25f * Math.abs(dx);
    }

    private boolean suppressRawSRestingUrlSwipe(MotionEvent event, int action) {
        if (action == MotionEvent.ACTION_DOWN) {
            mRawSRestingUrlTouch =
                    !mFocused && !isFocused()
                    && event.getToolType(0) == MotionEvent.TOOL_TYPE_FINGER
                    && "io.github.sandeepbimt.raws".equals(getContext().getPackageName());
            mRawSRestingUrlSwipe = false;
            if (mRawSRestingUrlTouch) {
                mRawSUrlTouchX = event.getRawX();
                mRawSUrlTouchY = event.getRawY();
                mRawSUrlTouchSlop =
                        android.view.ViewConfiguration.get(getContext()).getScaledTouchSlop();
            }
            return false;
        }
        if (!mRawSRestingUrlTouch) return false;
        boolean end = action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL;
        if (end) mRawSRestingUrlTouch = false;
        if (mRawSRestingUrlSwipe) return true;
        if (mFocused || isFocused() || mLongPressPerformed) {
            mRawSRestingUrlTouch = false;
            return false;
        }
        if ((action != MotionEvent.ACTION_MOVE && action != MotionEvent.ACTION_UP)
                || !isRawSVerticalUrlSwipe(event.getRawX() - mRawSUrlTouchX,
                        event.getRawY() - mRawSUrlTouchY, mRawSUrlTouchSlop)) {
            return false;
        }
        // Cancel the original TextView gesture before the UP-to-performClick path below.
        // This does not forward the swipe to the Tabs grip or change any other controls.
        mRawSRestingUrlSwipe = true;
        mPointerDragActive = false;
        MotionEvent cancel = MotionEvent.obtain(event);
        try {
            cancel.setAction(MotionEvent.ACTION_CANCEL);
            super.onTouchEvent(cancel);
        } finally {
            cancel.recycle();
        }
        return true;
    }

""" + anchor + """        if (suppressRawSRestingUrlSwipe(event, action)) return true;
"""
    if s.count(anchor) != 1 or 'if (!isFocused() && action == MotionEvent.ACTION_UP && !mLongPressPerformed)' not in s:
        raise ValueError('Unexpected Sandium UrlBar focus gesture')
    return s.replace(anchor, out, 1)


def stage(root):
    p = root / URL_BAR
    if p.is_symlink():
        raise ValueError('Unexpected UrlBar source symlink')
    p.write_text(transform(p.read_text()))
    print('SANDIUM_URL_SWIPE_NO_EDIT_STAGED', flush=True)


if __name__ == '__main__':
    stage(Path(sys.argv[1]))
