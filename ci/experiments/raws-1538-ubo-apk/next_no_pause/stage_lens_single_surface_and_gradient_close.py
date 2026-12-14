"""One Lens panel surface, and gradual live blur bound to native sheet motion."""
from pathlib import Path
from xml.etree import ElementTree
import sys

LENS = Path("chrome/android/java/src/org/chromium/chrome/browser/settings/RawsGlobalShieldSheet.java")
LAYOUT = Path("chrome/android/java/res/layout/raws_global_shield_sheet.xml")
BASE = Path("components/browser_ui/bottomsheet/android")
PKG = Path("src/org/chromium/components/browser_ui/bottomsheet")
CONTENT = BASE / "java" / PKG / "BottomSheetContent.java"
COORD = BASE / "internal/java" / PKG / "BottomSheetCoordinator.java"
VIEW = COORD.with_name("BottomSheetView.java")
MENU_EXIT = Path("chrome/browser/ui/android/appmenu/internal/java/res/anim/raws_panel_exit.xml")
ANDROID = "{http://schemas.android.com/apk/res/android}"


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Unexpected Lens single-surface anchor: " + old[:110])
    return text.replace(old, new, 1)


def transform(src):
    exit_anim = ElementTree.fromstring(src[MENU_EXIT])
    if (exit_anim.tag, exit_anim.get(ANDROID + "duration"),
            exit_anim.get(ANDROID + "interpolator")) != (
            "translate", "250", "@interpolator/raws_panel_emphasized"):
        raise ValueError("Menu exit motion differs from the reviewed native window animation")

    lens = once(src[LENS], "        private final Dialog mDialog;\n        private final FrameLayout mRoot;",
        """        private final Dialog mDialog;
        private final android.view.Window mWindow;
        private final int mFullBlurRadiusPx;
        private int mLastBlurRadiusPx;
        private final FrameLayout mRoot;""")
    lens = once(lens, "            mDialog = dialog;\n            mActivitySheet = activitySheet;",
        """            mDialog = dialog;
            mWindow = window;
            mFullBlurRadiusPx =
                    Math.round(22f * activity.getResources().getDisplayMetrics().density);
            mActivitySheet = activitySheet;""")
    lens = once(lens, """            attrs.setBlurBehindRadius(Math.round(
                    22f * activity.getResources().getDisplayMetrics().density));""",
        """            // The native sheet reports its visible height each animation frame.
            attrs.setBlurBehindRadius(0);""")
    lens = once(lens, """        private final BottomSheetObserver mSheetObserver = new BottomSheetObserver() {
            @Override public void onSheetContentChanged""",
        """        private final BottomSheetObserver mSheetObserver = new BottomSheetObserver() {
            @Override public void onSheetOffsetChanged(float heightFraction, float offsetPx) {
                updateBackdropBlur(heightFraction);
            }

            @Override public void onSheetContentChanged""")
    lens = once(lens, "        private boolean present(Context context, Tab tab) {",
        """        static int visibleBlurRadius(int fullRadiusPx, float visibleFraction) {
            if (!Float.isFinite(visibleFraction)) return 0;
            return Math.round(fullRadiusPx * Math.max(0f, Math.min(visibleFraction, 1f)));
        }

        private void updateBackdropBlur(float visibleFraction) {
            if (mClosed || !mDialog.isShowing()) return;
            int radius = visibleBlurRadius(mFullBlurRadiusPx, visibleFraction);
            if (radius == mLastBlurRadiusPx) return;
            mLastBlurRadiusPx = radius;
            var attrs = mWindow.getAttributes();
            attrs.setBlurBehindRadius(radius);
            mWindow.setAttributes(attrs);
        }

        private boolean present(Context context, Tab tab) {""")
    lens = once(lens, """                    // Do not destroy the native controller inside its observer dispatch.
                    mRoot.post(() -> {""",
        """                    updateBackdropBlur(0f);
                    // Do not destroy the native controller inside its observer dispatch.
                    mRoot.post(() -> {""")
    lens = once(lens, """        // Blend the native host into our surface, leaving only the existing soft rim visible.
        return mContent.getContext().getColor(R.color.raws_shields_panel);
    }""",
        """        // Stock tint remains available for the keyboard curtain.
        return mContent.getContext().getColor(R.color.raws_shields_panel);
    }

    @Override
    public int getSandiumOwnedSheetSurface() {
        return R.drawable.raws_frozen_shields_rim;
    }""")
    xml = src[LAYOUT]
    root = ElementTree.fromstring(xml)
    if (root.tag != "view"
            or not root.get("class", "").endswith("RawsGlobalShieldSheet$LensScrollView")
            or len(root) != 1
            or root[0].get(ANDROID + "background") != "@drawable/raws_frozen_shields_rim"):
        raise ValueError("Lens rim no longer belongs to its original scroll child")
    xml = once(xml, ' android:background="@drawable/raws_frozen_shields_rim"', '')

    sig = "    boolean swipeToDismissEnabled();"
    content = once(src[CONTENT], sig, sig + """

    /** Optional owned decorative surface; zero keeps the normal sheet background and shadow. */
    default int getSandiumOwnedSheetSurface() {
        return 0;
    }""")

    coord = once(src[COORD], """    private void configureSheetAppearanceForContent(@Nullable BottomSheetContent content) {
        updateSheetLayoutMode(resolveSheetLayoutMode());""",
        """    private void configureSheetAppearanceForContent(@Nullable BottomSheetContent content) {
        mView.setSandiumOwnedSheetSurface(
                content == null ? 0 : content.getSandiumOwnedSheetSurface());
        updateSheetLayoutMode(resolveSheetLayoutMode());""")
    coord = once(coord, "Math.round(distance * (closing ? 190 : 240))",
                        "Math.round(distance * (closing ? 250 : 240))")
    view = once(src[VIEW], "    private View mSheetBackground;",
        """    private View mSheetBackground;
    private int mSandiumOwnedSheetSurface;
    private @Nullable ColorStateList mSandiumSavedBackgroundTint;""")
    view = once(view, """        if (mSheetBackground != null) {
            mSheetBackground.setBackgroundTintList(tintList);
        }
        if (mKeyboardCurtain != null) {""",
        """        mSandiumSavedBackgroundTint = tintList;
        if (mSheetBackground != null && mSandiumOwnedSheetSurface == 0) {
            mSheetBackground.setBackgroundTintList(tintList);
        }
        if (mKeyboardCurtain != null) {""")
    fn = """    /** Set a single decorative surface without painting the native shadow underneath it. */
    void setSandiumOwnedSheetSurface(int surfaceRes) {
        if (surfaceRes == mSandiumOwnedSheetSurface) return;
        mSandiumOwnedSheetSurface = surfaceRes;
        if (mShadowLayer != null) mShadowLayer.setAlpha(surfaceRes == 0 ? 1f : 0f);
        if (mFallbackShadowLayer != null) {
            mFallbackShadowLayer.setAlpha(surfaceRes == 0 ? 1f : 0f);
        }
        if (mSheetBackground == null) return;
        if (surfaceRes != 0) {
            applySandiumOwnedSheetSurface();
        } else {
            boolean desktop = mLayoutMode == SheetLayoutMode.DESKTOP_POPUP;
            mSheetBackground.setBackgroundResource(desktop
                    ? R.drawable.bottom_sheet_desktop_background : R.drawable.bottom_sheet_background);
            mSheetBackground.setClipToOutline(desktop);
            mSheetBackground.setBackgroundTintList(mSandiumSavedBackgroundTint);
        }
    }

    private void applySandiumOwnedSheetSurface() {
        if (mSheetBackground == null || mSandiumOwnedSheetSurface == 0) return;
        mSheetBackground.setBackgroundTintList(null);
        mSheetBackground.setBackgroundResource(mSandiumOwnedSheetSurface);
        mSheetBackground.setClipToOutline(false);
    }

"""
    marker = "    /**\n     * Sets the accessibility pane title for the sheet view."
    view = once(view, marker, fn + marker)
    marker = """                mHandlebar.setPointerIcon(null);
            }
        }
    }

    /**
     * Sets the height of the keyboard curtain view."""
    view = once(view, marker, marker.replace("        }\n    }", "        }\n        applySandiumOwnedSheetSurface();\n    }", 1))
    return {LENS: lens, LAYOUT: xml, CONTENT: content, COORD: coord, VIEW: view}


def stage(root):
    root = Path(root)
    rels = (LENS, LAYOUT, CONTENT, COORD, VIEW, MENU_EXIT)
    for rel in rels:
        p = root / rel
        if p.is_symlink() or not p.is_file():
            raise ValueError("Missing reviewed surface/animation input: " + str(rel))
    out = transform({rel: (root / rel).read_text() for rel in rels})
    for rel, text in out.items():
        (root / rel).write_text(text)
    print("SANDIUM_LENS_SINGLE_RIM_AND_PROGRESSIVE_CLOSE_STAGED", flush=True)


if __name__ == "__main__":
    stage(sys.argv[1])
