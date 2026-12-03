"""Use the original Lens and Menu closing paths for compact downward swipes."""
from pathlib import Path

LENS = ("chrome/android/java/src/org/chromium/chrome/browser/settings/"
        "RawsGlobalShieldSheet.java")
MENU = ("chrome/browser/ui/android/appmenu/internal/java/src/org/chromium/chrome/"
        "browser/ui/appmenu/")
PAGED, HOST = MENU + "SandiumPagedMenu.java", MENU + "AppMenu.java"

def once(source, before, after):
    if source.count(before) != 1:
        raise ValueError(f"Compact dismissal anchor changed: {before[:100]!r}")
    return source.replace(before, after, 1)

def lens(s):
    s = once(s, "        adaptLensTileRows(context);\n",
             "        adaptLensTileRows(context);\n"
             "        mContent.setCompactDismissAction(this::dismissCompactLens);\n")
    s = once(s, "    private void expandLens() {",
             """    private void dismissCompactLens() {
        if (!mExpanded && isCurrent()) close(true);
    }

    private void expandLens() {""")
    s = once(s, "        private boolean mSwipeUp;",
             """        private @Nullable Runnable mCompactDismissAction;
        private boolean mDownAtTop;
        private boolean mSwipeUp;""")
    s = once(s, "        private void disallowParentIntercept(boolean disallow) {",
             """        private void setCompactDismissAction(@Nullable Runnable action) {
            mCompactDismissAction = action;
        }

        private void disallowParentIntercept(boolean disallow) {""")
    s = once(s, """                mTrackingSwipe = mSectionSwipeAction != null
                        && (mSwipeUp || !canScrollVertically(-1));""",
             """                mDownAtTop = !canScrollVertically(-1);
                mTrackingSwipe = mSectionSwipeAction != null && (mSwipeUp || mDownAtTop);""")
    s = once(s, """                float vertical = (mSwipeUp ? 1f : -1f) * (mDownY - event.getY());
                float horizontal = Math.abs(mDownX - event.getX());
                Runnable change = mSectionSwipeAction;
                boolean atBoundary = mSwipeUp || !canScrollVertically(-1);
                if (change != null && atBoundary
                        && vertical > mTouchSlop && vertical > horizontal * 1.25f) {""",
             """                float up = mDownY - event.getY();
                float horizontal = Math.abs(mDownX - event.getX());
                boolean atTop = mDownAtTop && !canScrollVertically(-1);
                boolean compactDismiss = mSwipeUp && up < 0;
                Runnable change = compactDismiss ? mCompactDismissAction : mSectionSwipeAction;
                boolean eligible = change != null && (mSwipeUp && !compactDismiss || atTop);
                float travel = mSwipeUp && !compactDismiss ? up : -up;
                if (eligible && travel > mTouchSlop && travel > horizontal * 1.25f) {""")
    s = once(s, """                if (!atBoundary || vertical < -mTouchSlop
                        || (horizontal > mTouchSlop && horizontal > Math.abs(vertical))) {""",
             """                if ((!eligible && Math.abs(up) > mTouchSlop) || travel < -mTouchSlop
                        || (horizontal > mTouchSlop && horizontal > Math.abs(up))) {""")
    return once(s, "        mContent.setSectionSwipe(null, true);",
                "        mContent.setSectionSwipe(null, true);\n"
                "        mContent.setCompactDismissAction(null);")

def menu(s):
    s = once(s, "    private int mDirectorySwipeDirection;",
             """    // 1 = up only, -1 = down only, 2 = either from compact.
    private int mDirectorySwipeDirection;
    private Runnable mCompactDismiss;""")
    s = once(s, "    void setResizeListener(Runnable resize) { mResize = resize; }",
             """    void setResizeListener(Runnable resize) { mResize = resize; }
    void setCompactDismiss(Runnable dismiss) { mCompactDismiss = dismiss; }""")
    s = once(s, """            mDirectorySwipeDirection = isCompactMenu() ? 1
                    : canCloseAllMenu() && atTop ? -1 : 0;""",
             """            mDirectorySwipeDirection = isCompactMenu()
                    ? (atTop && mCompactDismiss != null ? 2 : 1)
                    : (canCloseAllMenu() && atTop ? -1 : 0);""")
    s = once(s, """            boolean opening = mDirectorySwipeDirection > 0;
            float travel = mDirectorySwipeDirection * (mDirectoryDownY - event.getY());
            float sideways = Math.abs(event.getX() - mDirectoryDownX);
            int slop = android.view.ViewConfiguration.get(getContext()).getScaledTouchSlop();
            boolean eligible = opening ? isCompactMenu() : canCloseAllMenu()
                    && mScroll != null && !mScroll.canScrollVertically(-1);""",
             """            float up = mDirectoryDownY - event.getY();
            boolean compactDismiss = mDirectorySwipeDirection == 2 && up < 0;
            boolean opening = mDirectorySwipeDirection > 0 && !compactDismiss;
            float travel = opening ? up : -up;
            float sideways = Math.abs(event.getX() - mDirectoryDownX);
            int slop = android.view.ViewConfiguration.get(getContext()).getScaledTouchSlop();
            Runnable dismiss = mCompactDismiss;
            boolean eligible = opening ? isCompactMenu()
                    : (compactDismiss ? isCompactMenu() && dismiss != null : canCloseAllMenu())
                            && mScroll != null && !mScroll.canScrollVertically(-1);
""".rstrip())
    return once(s, """                if (opening) openAllMenu();
                else closeAllMenu();""",
                """                if (opening) openAllMenu();
                else if (compactDismiss && dismiss != null) dismiss.run();
                else closeAllMenu();""")

def host(s):
    return once(s, "            mSandiumMenu = menu;",
                """            mSandiumMenu = menu;
            menu.setCompactDismiss(() -> {
                if (mSandiumMenu == menu && popup.isShowing()) dismiss();
            });""")

def stage(src: Path):
    paths = [src/p for p in (LENS, PAGED, HOST)]
    if any(p.is_symlink() or not p.is_file() for p in paths):
        raise ValueError("Missing regular Lens or Menu dismissal source")
    outputs = [f(p.read_text()) for p, f in zip(paths, (lens, menu, host), strict=True)]
    for p, s in zip(paths, outputs, strict=True):
        p.write_text(s)
