"""Source-pinned candidate: compositor blur behind Sandium's existing popup, with no captures."""
from hashlib import sha256
from pathlib import Path
import sys

MENU = Path('chrome/browser/ui/android/appmenu/internal/java/src/org/chromium/chrome/browser/ui/appmenu/AppMenu.java')
PREIMAGE = '1f6c8232704de73231d2161adfb7ad726889a524509b15b4309129ce34bd0246'
POSTIMAGE = '2c809571acb6621a9098adf1643d285ddb660c9db5ccf08a2027b40c9faae2f9'
SHOW = '        showPopup(anchorView, popupPosition);'
RESIZE = '                popup.update(x, visibleDisplayFrame.bottom - inset - nextHeight, width, nextHeight);'
HELPER = '''    private void applySandiumMenuBackdrop(PopupWindow popup, View anchor) {
        if (android.os.Build.VERSION.SDK_INT < android.os.Build.VERSION_CODES.S
                || mSandiumMenu == null || mSandiumReadOnlyPrivateMenu || !popup.isShowing()) {
            return;
        }
        var activityRoot = anchor.getRootView();
        if (!(activityRoot.getLayoutParams() instanceof WindowManager.LayoutParams ownerParams)
                || (ownerParams.flags & WindowManager.LayoutParams.FLAG_SECURE) != 0) {
            return;
        }
        var content = popup.getContentView();
        if (content == null || !content.isAttachedToWindow()) return;
        var root = content.getRootView();
        if (root == activityRoot
                || !(root.getLayoutParams() instanceof WindowManager.LayoutParams params)) {
            return;
        }
        var manager = root.getContext().getSystemService(WindowManager.class);
        if (manager == null || !manager.isCrossWindowBlurEnabled()) return;
        // Same nominal radius as the frosted switcher. Apply to the window behind the menu,
        // not to the panel's views, and keep its existing focus/input policy.
        int radius = Math.round(22f * root.getResources().getDisplayMetrics().density);
        final int oldFlags = params.flags;
        final int oldRadius = params.getBlurBehindRadius();
        if ((oldFlags & WindowManager.LayoutParams.FLAG_BLUR_BEHIND) != 0
                && oldRadius == radius) return;
        params.flags = oldFlags | WindowManager.LayoutParams.FLAG_BLUR_BEHIND;
        params.setBlurBehindRadius(radius);
        try {
            manager.updateViewLayout(root, params);
        } catch (IllegalArgumentException | WindowManager.BadTokenException e) {
            // A closing / detached popup keeps its normal appearance.
            params.flags = oldFlags;
            params.setBlurBehindRadius(oldRadius);
        }
    }

'''

def once(s, a, b):
    if s.count(a) != 1:
        raise ValueError('menu backdrop anchor not unique: ' + a)
    return s.replace(a, b, 1)

def transform(s):
    if 'private void applySandiumMenuBackdrop(' in s:
        raise ValueError('menu backdrop already staged')
    s = once(s, SHOW, SHOW + '''
        var sandiumBackdropMenu = mSandiumMenu;
        if (sandiumBackdropMenu != null && popup.isShowing()) {
            // Re-check ownership after attachment; a stale callback cannot change a newer menu.
            sandiumBackdropMenu.post(() -> {
                if (mSandiumMenu == sandiumBackdropMenu) {
                    applySandiumMenuBackdrop(popup, anchorView);
                }
            });
        }''')
    s = once(s, RESIZE, RESIZE + '\n                if (mSandiumMenu == menu) applySandiumMenuBackdrop(popup, anchorView);')
    anchor = '    private void showPopup(View anchorView, int[] popupPosition) {'
    return once(s, anchor, HELPER + anchor)

def stage(root):
    path = root / MENU
    if not path.is_file() or path.is_symlink():
        raise ValueError('invalid AppMenu source')
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != PREIMAGE:
        raise ValueError('Unexpected reviewed Sandium Menu source')
    updated = transform(raw.decode('utf-8')).encode('utf-8')
    if sha256(updated).hexdigest() != POSTIMAGE:
        raise ValueError('Unexpected Sandium Menu blur output')
    path.write_bytes(updated)
    print('SANDIUM_MENU_LIVE_BACKDROP_STAGED', flush=True)

if __name__ == '__main__':
    stage(Path(sys.argv[1]))
