"""Keep Home wallpaper from resurfacing while a dark omnibox search is submitted."""
import hashlib
from pathlib import Path
from stage_home_search_backing import TAB, once

BEFORE = "fe20377e2d7546b755392791de5f2b7156f88e9be6b1838fdb6152dde4586214"

def transform(text):
    text = once(text, "import android.view.View;",
                "import android.graphics.drawable.ColorDrawable;\nimport android.view.View;")
    text = once(text, "    private long mRawSHomeBackingNavigation;", """    private long mRawSHomeBackingNavigation;
    private @Nullable View mRawSSearchCoverView;
    private @Nullable ColorDrawable mRawSSearchCover;
    private final View.OnLayoutChangeListener mRawSSearchCoverLayout =
            (view, l, t, r, b, ol, ot, or, ob) -> {
                var cover = mRawSSearchCover;
                if (mRawSSearchCoverView == view && cover != null) {
                    cover.setBounds(0, 0, view.getWidth(), view.getHeight());
                }
            };
    private final OnAttachStateChangeListener mRawSSearchCoverAttach =
            new OnAttachStateChangeListener() {
                @Override
                public void onViewAttachedToWindow(View view) {}

                @Override
                public void onViewDetachedFromWindow(View view) {
                    if (mRawSSearchCoverView == view) rawsClearSearchCover();
                }
            };""")
    text = once(text, """        mRawSHomeBackingNavigation = navigation.getNavigationId();
    }

    void rawsOnTopLevelNavigationFinishing""", """        mRawSHomeBackingNavigation = navigation.getNavigationId();
        if ((navigation.pageTransition() & PageTransition.CORE_MASK) == PageTransition.GENERATED) {
            var home = mNativePage;
            if (home instanceof NewTabPage) rawsInstallSearchCover(home);
        }
    }

    private void rawsInstallSearchCover(NativePage home) {
        View view = home.getView();
        if (!view.isAttachedToWindow() || view.getWidth() == 0 || view.getHeight() == 0) return;
        int color = home.getBackgroundColor();
        var cover = new ColorDrawable(Color.alpha(color) == 255 && Color.luminance(color) < 0.35f
                ? color : 0xff121212);
        mRawSSearchCoverView = view;
        mRawSSearchCover = cover;
        cover.setBounds(0, 0, view.getWidth(), view.getHeight());
        view.getOverlay().add(cover);
        view.addOnLayoutChangeListener(mRawSSearchCoverLayout);
        view.addOnAttachStateChangeListener(mRawSSearchCoverAttach);
        ThreadUtils.postOnUiThreadDelayed(
                () -> {
                    if (mRawSSearchCover == cover) rawsClearSearchCover();
                },
                500);
    }

    private void rawsClearSearchCover() {
        var view = mRawSSearchCoverView;
        var cover = mRawSSearchCover;
        mRawSSearchCoverView = null;
        mRawSSearchCover = null;
        if (view == null || cover == null) return;
        view.removeOnLayoutChangeListener(mRawSSearchCoverLayout);
        view.removeOnAttachStateChangeListener(mRawSSearchCoverAttach);
        view.getOverlay().remove(cover);
    }

    void rawsOnTopLevelNavigationFinishing""")
    text = once(text, "    private void hideNativePage(boolean notify, @Nullable Runnable postHideTask) {",
                "    private void hideNativePage(boolean notify, @Nullable Runnable postHideTask) {\n"
                "        rawsClearSearchCover();")
    text = once(text, "    public void stopLoading() {",
                "    public void stopLoading() {\n        rawsClearSearchCover();")
    return once(text, "    void rawsClearHomeBacking(boolean readDestinationColor) {",
                "    void rawsClearHomeBacking(boolean readDestinationColor) {\n"
                "        rawsClearSearchCover();")

def stage(root):
    path = Path(root) / TAB
    if path.is_symlink() or not path.is_file():
        raise ValueError("Missing Home search cover owner")
    source = path.read_bytes()
    if hashlib.sha256(source).hexdigest() != BEFORE:
        raise ValueError("Unexpected native Home search cover input")
    path.write_bytes(transform(source.decode("utf-8")).encode("utf-8"))
