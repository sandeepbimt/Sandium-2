"""Match the standard Lens scrim below Menu without relying on popup window flags."""
from hashlib import sha256
from pathlib import Path
import sys

MENU = Path("chrome/browser/ui/android/appmenu/internal/java/src/org/chromium/chrome/browser/ui/appmenu/AppMenu.java")
PREIMAGE = "1f6c8232704de73231d2161adfb7ad726889a524509b15b4309129ce34bd0246"


def once(text, anchor, replacement):
    if text.count(anchor) != 1:
        raise ValueError("Unexpected Menu dim anchor: " + anchor[:100])
    return text.replace(anchor, replacement, 1)


def transform(s):
    s = once(s, "        showPopup(anchorView, popupPosition);", """        showPopup(anchorView, popupPosition);
        showSandiumMenuPageDim(popup, anchorView);""")
    s = once(s, """        popup.setOnDismissListener(
                () -> {
                    recordTimeToTakeActionHistogram();""", """        popup.setOnDismissListener(
                () -> {
                    dismissSandiumMenuPageDim(popup);
                    recordTimeToTakeActionHistogram();""")
    marker = "    private void showPopup(View anchorView, int[] popupPosition) {"
    return once(s, marker, """    private @Nullable SandiumMenuPageDim mSandiumMenuPageDim;

    private void showSandiumMenuPageDim(PopupWindow popup, View anchor) {
        var previous = mSandiumMenuPageDim;
        if (previous != null) previous.clear();
        if (mSandiumMenu == null || mSandiumReadOnlyPrivateMenu || !popup.isShowing()) return;
        View owner = anchor.getRootView();
        if (!owner.isAttachedToWindow()
                || !(owner.getLayoutParams() instanceof WindowManager.LayoutParams params)
                || (params.flags & WindowManager.LayoutParams.FLAG_SECURE) != 0) {
            return;
        }
        var dim = new SandiumMenuPageDim(popup, owner);
        mSandiumMenuPageDim = dim;
        dim.open();
    }

    private void dismissSandiumMenuPageDim(PopupWindow popup) {
        var dim = mSandiumMenuPageDim;
        if (dim != null && dim.mPopup == popup) dim.close();
    }

    private final class SandiumMenuPageDim implements View.OnLayoutChangeListener,
            View.OnAttachStateChangeListener {
        final PopupWindow mPopup;
        private final View mOwner;
        private final ColorDrawable mShade;
        private final int mTargetAlpha;
        private @Nullable ValueAnimator mAnimator;
        private boolean mCleared;

        SandiumMenuPageDim(PopupWindow popup, View owner) {
            mPopup = popup;
            mOwner = owner;
            // Same theme-independent color resource as the standard Lens scrim.
            int color = owner.getContext().getColor(org.chromium.ui.R.color.default_scrim_color);
            mTargetAlpha = Color.alpha(color);
            mShade = new ColorDrawable(color | 0xff000000);
            mShade.setAlpha(0);
        }

        void open() {
            mShade.setBounds(0, 0, mOwner.getWidth(), mOwner.getHeight());
            mOwner.getOverlay().add(mShade);
            mOwner.addOnLayoutChangeListener(this);
            mOwner.addOnAttachStateChangeListener(this);
            animateTo(mTargetAlpha, 160, false);
        }

        void close() {
            if (!mCleared) animateTo(0, 190, true);
        }

        void clear() {
            if (mCleared) return;
            mCleared = true;
            stopAnimation();
            mOwner.getOverlay().remove(mShade);
            mOwner.removeOnLayoutChangeListener(this);
            mOwner.removeOnAttachStateChangeListener(this);
            if (mSandiumMenuPageDim == this) mSandiumMenuPageDim = null;
        }

        private void stopAnimation() {
            var animator = mAnimator;
            mAnimator = null;
            if (animator == null) return;
            animator.removeAllListeners();
            animator.removeAllUpdateListeners();
            animator.cancel();
        }

        private void animateTo(int alpha, long duration, boolean closing) {
            stopAnimation();
            ValueAnimator animator = ValueAnimator.ofInt(mShade.getAlpha(), alpha);
            mAnimator = animator;
            animator.setDuration(duration);
            animator.addUpdateListener(value -> mShade.setAlpha((int) value.getAnimatedValue()));
            if (closing) {
                animator.addListener(new android.animation.AnimatorListenerAdapter() {
                    @Override public void onAnimationEnd(android.animation.Animator animation) {
                        if (mAnimator == animation) clear();
                    }
                });
            }
            animator.start();
        }

        @Override
        public void onLayoutChange(View view, int l, int t, int r, int b,
                int oldL, int oldT, int oldR, int oldB) {
            mShade.setBounds(0, 0, r - l, b - t);
        }

        @Override public void onViewAttachedToWindow(View view) {}
        @Override public void onViewDetachedFromWindow(View view) { clear(); }
    }

""" + marker)


def stage(root):
    p = Path(root) / MENU
    if not p.is_file() or p.is_symlink() or sha256(p.read_bytes()).hexdigest() != PREIMAGE:
        raise ValueError("Unexpected reviewed #1801 Menu preimage")
    p.write_text(transform(p.read_text()))
    print("SANDIUM_MENU_MATCHES_LENS_PAGE_DIM", flush=True)


if __name__ == "__main__":
    stage(sys.argv[1])
