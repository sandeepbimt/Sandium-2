"""Only move and tint the browser-owned multi-element picker card."""
from pathlib import Path
from xml.etree import ElementTree
from stage_lens_header import JAVA, STRINGS

def replace(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Element picker expected one anchor: ' + old[:100])
    return s.replace(old, new, 1)

def controller(s):
    start = "    private static final class PickerPanel {"
    if s.count(start) != 1:
        raise ValueError("Expected the multi-element picker panel")
    pre, panel = s.split(start)
    panel, post = panel.split("\n    private void close() {", 1)
    panel = replace(panel, "        private final Button mPreview;", """        private final Button mPreview;
        private float mDragStartX;
        private float mDragStartY;
        private float mDragOffsetX;
        private float mDragOffsetY;
        private boolean mDragging;
        private boolean mTrackingHandle;""")
    panel = replace(panel, "mCard.setOrientation(LinearLayout.HORIZONTAL);",
                           "mCard.setOrientation(LinearLayout.VERTICAL);")
    panel = replace(panel, "            mCancel = button(activity, android.R.string.cancel, false, true);",
        """            // Tint only the drawable: button and label contrast stays unchanged.
            var rim = mCard.getBackground();
            if (rim != null) rim.mutate().setAlpha(216);

            var handle = new TextView(activity);
            handle.setText("•••");
            handle.setGravity(Gravity.CENTER);
            handle.setContentDescription(activity.getString(R.string.raws_ad_picker_move));
            handle.setFilterTouchesWhenObscured(true);
            handle.setOnClickListener(view -> {
                // Also offer a keyboard/TalkBack action, without changing the four buttons.
                if (mClosing || mClosed || mSettleAnimator != null) return;
                float targetY = mViewport.getTranslationY() < 0
                        ? 0 : -((float) mHost.getHeight());
                movePanel(0, targetY);
            });
            handle.setOnTouchListener(this::dragHandle);
            var handleParams = new LinearLayout.LayoutParams(dp(72), dp(40));
            handleParams.gravity = Gravity.CENTER_HORIZONTAL;
            mCard.addView(handle, handleParams);

            var actions = new LinearLayout(activity);
            actions.setOrientation(LinearLayout.HORIZONTAL);
            mCard.addView(actions, new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
            mCancel = button(activity, android.R.string.cancel, false, true);
            handle.setTextColor(mCancel.getTextColors());""")
    panel = replace(panel, "                mCard.addView(action, params);",
                           "                actions.addView(action, params);")
    panel = replace(panel, "        private void updateBounds() {", """        private boolean dragHandle(View view, android.view.MotionEvent event) {
            switch (event.getActionMasked()) {
                case android.view.MotionEvent.ACTION_DOWN:
                    mTrackingHandle = !mClosing && !mClosed && mSettleAnimator == null;
                    mDragging = false;
                    mDragStartX = event.getRawX();
                    mDragStartY = event.getRawY();
                    mDragOffsetX = mViewport.getTranslationX();
                    mDragOffsetY = mViewport.getTranslationY();
                    view.getParent().requestDisallowInterceptTouchEvent(true);
                    return true;
                case android.view.MotionEvent.ACTION_MOVE:
                    if (!mTrackingHandle || mClosing || mClosed) return true;
                    float dx = event.getRawX() - mDragStartX;
                    float dy = event.getRawY() - mDragStartY;
                    int slop = android.view.ViewConfiguration.get(view.getContext())
                            .getScaledTouchSlop();
                    if (mDragging || dx * dx + dy * dy > slop * slop) {
                        mDragging = true;
                        movePanel(mDragOffsetX + dx, mDragOffsetY + dy);
                    }
                    return true;
                case android.view.MotionEvent.ACTION_UP:
                    // A touch on the handle never activates a page element or button.
                    mTrackingHandle = false;
                    view.getParent().requestDisallowInterceptTouchEvent(false);
                    return true;
                case android.view.MotionEvent.ACTION_POINTER_DOWN:
                case android.view.MotionEvent.ACTION_CANCEL:
                    mTrackingHandle = false;
                    view.getParent().requestDisallowInterceptTouchEvent(false);
                    return true;
                default:
                    return true;
            }
        }

        private void movePanel(float x, float y) {
            if (mViewport.getWidth() <= 0 || mViewport.getHeight() <= 0) return;
            int left = mHost.getPaddingLeft();
            int top = mHost.getPaddingTop();
            int right = mHost.getWidth() - mHost.getPaddingRight();
            var insets = ViewCompat.getRootWindowInsets(mHost);
            if (insets != null) {
                var system = insets.getInsets(WindowInsetsCompat.Type.systemBars()
                        | WindowInsetsCompat.Type.displayCutout());
                left = Math.max(left, system.left);
                top = Math.max(top, system.top);
                right = Math.min(right, mHost.getWidth() - system.right);
            }
            if (mToolbar != null && mToolbar.isShown() && mToolbar.getHeight() > 0) {
                mHost.getLocationInWindow(mHostLocation);
                mToolbar.getLocationInWindow(mToolbarLocation);
                int toolbarTop = mToolbarLocation[1] - mHostLocation[1];
                if (toolbarTop < mHost.getHeight() / 2) {
                    top = Math.max(top, toolbarTop + mToolbar.getHeight());
                }
            }
            float minX = left - mViewport.getLeft();
            float maxX = right - mViewport.getRight();
            float minY = top - mViewport.getTop();
            mViewport.setTranslationX(minX <= maxX
                    ? Math.max(minX, Math.min(maxX, x)) : 0);
            mViewport.setTranslationY(minY <= 0 ? Math.max(minY, Math.min(0, y)) : 0);
        }

        private void updateBounds() {""")
    panel = replace(panel, "            if (mClosing || mShown || height <= 0) return;",
        """            movePanel(mViewport.getTranslationX(), mViewport.getTranslationY());
            if (mClosing || mShown || height <= 0) return;""")
    panel = replace(panel, "                mViewport.setLayoutParams(params);",
        """                mViewport.setLayoutParams(params);
            } else {
                movePanel(mViewport.getTranslationX(), mViewport.getTranslationY());""")
    return pre + start + panel + "\n    private void close() {" + post

def stage(src: Path):
    java, strings = src/JAVA, src/STRINGS
    for path in (java, strings):
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"Missing regular picker input: {path}")
    next_java = controller(java.read_text())
    next_strings = replace(strings.read_text(), "</resources>",
        '    <string name="raws_ad_picker_move">Move picker</string>\n</resources>')
    assert next_strings.count('name="raws_ad_picker_move"') == 1
    ElementTree.fromstring(next_strings)
    java.write_text(next_java)
    strings.write_text(next_strings)
