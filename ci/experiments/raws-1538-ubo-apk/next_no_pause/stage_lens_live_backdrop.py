"""Noninteractive blur window above the native Lens sheet.

The Lens remains in the activity and continues to own input, dismissal and focus.
The blur window deliberately ends above the sheet so that the sheet stays sharp.
"""
from pathlib import Path
import sys

REL = Path('chrome/android/java/src/org/chromium/chrome/browser/settings/RawsGlobalShieldSheet.java')
ANCHOR = '    private final View.OnAttachStateChangeListener mHeaderLifetime ='
OPEN = '        mContent.addOnAttachStateChangeListener(mHeaderLifetime);'
CLASS = '''    // Owned by this presentation; the window is visual only, with no input or focus.
    private @Nullable Dialog mBackdrop;
    private @Nullable ViewTreeObserver mBackdropTree;
    private final Rect mBackdropVisible = new Rect();
    private final int[] mBackdropPosition = new int[2];
    private final Rect mBackdropBounds = new Rect();
    private boolean mBackdropDisabled;
    private final View.OnAttachStateChangeListener mBackdropLifetime =
            new View.OnAttachStateChangeListener() {
                @Override public void onViewAttachedToWindow(View view) {
                    startSandiumBackdrop(view);
                }

                @Override public void onViewDetachedFromWindow(View view) {
                    stopSandiumBackdrop();
                    view.removeOnAttachStateChangeListener(this);
                }
            };
    private final ViewTreeObserver.OnPreDrawListener mBackdropFrame = () -> {
        updateSandiumBackdrop();
        return true;
    };

    private void startSandiumBackdrop(View view) {
        if (android.os.Build.VERSION.SDK_INT < android.os.Build.VERSION_CODES.S
                || mOpeningTab == null || mOpeningTab.isIncognito()) {
            return;
        }
        var activity = ContextUtils.activityFromContext(view.getContext());
        if (activity == null || activity.isInMultiWindowMode() || activity.isFinishing()
                || activity.isDestroyed()) {
            return;
        }
        var window = activity.getWindow();
        var manager = activity.getSystemService(android.view.WindowManager.class);
        if ((window.getAttributes().flags & android.view.WindowManager.LayoutParams.FLAG_SECURE) != 0
                || manager == null || !manager.isCrossWindowBlurEnabled()) {
            return;
        }
        stopSandiumBackdrop();
        mBackdropTree = view.getViewTreeObserver();
        mBackdropTree.addOnPreDrawListener(mBackdropFrame);
    }

    private void updateSandiumBackdrop() {
        // The existing close path destroys the action handlers before its reverse motion.
        // Keep the visual companion only while the native controller still owns this view.
        if (mBackdropDisabled || !mContent.isAttachedToWindow() || !mContent.isShown()
                || mController.getCurrentSheetContent() != this) {
            hideSandiumBackdrop();
            return;
        }
        var activity =
                ContextUtils.activityFromContext(mContent.getContext());
        if (activity == null || activity.isFinishing() || activity.isDestroyed()
                || activity.isInMultiWindowMode()
                || (activity.getWindow().getAttributes().flags
                        & android.view.WindowManager.LayoutParams.FLAG_SECURE) != 0) {
            stopSandiumBackdrop();
            return;
        }
        View root = activity.getWindow().getDecorView();
        root.getWindowVisibleDisplayFrame(mBackdropVisible);
        mContent.getLocationOnScreen(mBackdropPosition);
        // Leave the last pixel above the sheet unblurred to avoid overlap after rounding.
        int bottom = Math.min(mBackdropVisible.bottom, mBackdropPosition[1] - 1);
        int width = mBackdropVisible.width();
        // Round down, never across the moving sheet edge, and avoid relayout on every pixel.
        int height = (bottom - mBackdropVisible.top) / 8 * 8;
        bottom = mBackdropVisible.top + height;
        if (width <= 0 || height <= 0) {
            hideSandiumBackdrop();
            return;
        }
        try {
            var dialog = mBackdrop;
            if (dialog == null) {
                dialog = new Dialog(
                        activity, android.R.style.Theme_Translucent_NoTitleBar);
                View inert = new View(activity);
                inert.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);
                dialog.setContentView(inert);
                var window = dialog.getWindow();
                if (window == null) {
                    mBackdropDisabled = true;
                    return;
                }
                window.setWindowAnimations(0);
                window.setBackgroundDrawable(new android.graphics.drawable.ColorDrawable(Color.TRANSPARENT));
                window.clearFlags(android.view.WindowManager.LayoutParams.FLAG_DIM_BEHIND);
                // The paired flags keep this non-editor behind, not above, the IME.
                window.addFlags(android.view.WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE
                        | android.view.WindowManager.LayoutParams.FLAG_ALT_FOCUSABLE_IM
                        | android.view.WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE
                        | android.view.WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN);
                window.setBackgroundBlurRadius(
                        Math.round(22f * root.getResources().getDisplayMetrics().density));
                mBackdrop = dialog;
            }
            var window = dialog.getWindow();
            if (window == null) {
                stopSandiumBackdrop();
                return;
            }
            if (mBackdropBounds.left != mBackdropVisible.left
                    || mBackdropBounds.top != mBackdropVisible.top
                    || mBackdropBounds.right != mBackdropVisible.right
                    || mBackdropBounds.bottom != bottom) {
                var attrs = window.getAttributes();
                attrs.gravity = Gravity.TOP | Gravity.LEFT;
                attrs.setFitInsetsTypes(0);
                attrs.x = mBackdropVisible.left;
                attrs.y = mBackdropVisible.top;
                attrs.width = width;
                attrs.height = height;
                window.setAttributes(attrs);
                mBackdropBounds.set(mBackdropVisible.left, mBackdropVisible.top,
                        mBackdropVisible.right, bottom);
            }
            if (!dialog.isShowing()) dialog.show();
        } catch (IllegalArgumentException | android.view.WindowManager.BadTokenException e) {
            mBackdropDisabled = true;
            stopSandiumBackdrop();
        }
    }

    private void hideSandiumBackdrop() {
        var backdrop = mBackdrop;
        mBackdrop = null;
        mBackdropBounds.setEmpty();
        if (backdrop != null && backdrop.isShowing()) backdrop.dismiss();
    }

    private void stopSandiumBackdrop() {
        var tree = mBackdropTree;
        mBackdropTree = null;
        if (tree != null && tree.isAlive()) tree.removeOnPreDrawListener(mBackdropFrame);
        hideSandiumBackdrop();
    }

'''


def once(source, anchor, replacement):
    if source.count(anchor) != 1 or replacement in source:
        raise ValueError(f'Unknown Lens window staging anchor {anchor!r}')
    return source.replace(anchor, replacement, 1)


def transform(source):
    source = once(source, 'import android.app.Activity;\n',
                  'import android.app.Activity;\nimport android.app.Dialog;\n')
    source = once(source, 'import android.view.ViewGroup;\n',
                  'import android.view.ViewGroup;\nimport android.view.ViewTreeObserver;\n')
    source = once(source, ANCHOR, CLASS + ANCHOR)
    # An independent visual lifetime preserves reverse motion and never owns dismissal.
    return once(source, OPEN, OPEN
                + '\n        mContent.addOnAttachStateChangeListener(mBackdropLifetime);')


if __name__ == '__main__':
    path = Path(sys.argv[1]) / REL
    if path.is_symlink() or not path.is_file():
        raise ValueError('Lens source is not a regular file')
    path.write_text(transform(path.read_text()))
    print("SANDIUM_LENS_CLIPPED_BACKDROP_STAGED", flush=True)
