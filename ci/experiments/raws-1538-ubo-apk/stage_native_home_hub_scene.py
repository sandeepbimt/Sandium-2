"""Use the Sandium Home palette in both Hub compositor and zoom surrogate."""
import hashlib
from pathlib import Path

PATH = "chrome/android/java/src/org/chromium/chrome/browser/hub/HubLayout.java"
BEFORE = "ea85191f8c92eeed10f2f2fe832640666cff2c652490fe0896170c6ae9dba37d"

ANIMATOR = ("chrome/browser/hub/internal/android/java/src/org/chromium/chrome/browser/"
            "hub/ShrinkExpandHubLayoutAnimatorProvider.java")
ANIMATOR_BEFORE = "e98de0ac328a69e06f18ae5d6296fe3a09883958083bad2546e0bfdd4a133c43"

PROVIDER = ("chrome/browser/hub/android/java/src/org/chromium/chrome/browser/"
            "hub/HubLayoutAnimatorProvider.java")
PROVIDER_BEFORE = "20a8f46a941f3949f5389cd5b1d311e39da951390bddf63abdf88f84d12419d7"

def once(source, before, after):
    if source.count(before) != 1:
        raise ValueError("Unexpected Hub animation anchor: " + before)
    return source.replace(before, after, 1)

def transform(source):
    import_anchor = "import org.chromium.chrome.browser.tabmodel.TabModelUtils;\n"
    if source.count(import_anchor) != 1:
        raise ValueError("Unexpected native Home Hub import anchor")
    source = source.replace(import_anchor, import_anchor +
        "import org.chromium.chrome.browser.toolbar.top.ToolbarControlContainer;\n", 1)
    old = """        mTabSceneLayer.update(layoutTab);
    }

    @Override
    public boolean forceHideBrowserControlsAndroidView()"""
    new = """        // The temporary static tab scene owns the pixels not covered by Home's
        // thumbnail. Its background must match the live toolbar where that thumbnail
        // excludes bottom controls, even if the toolbar's transition ended first.
        int browsingBacking = layoutTab.get(LayoutTab.BACKGROUND_COLOR);
        var selector = mTabModelSelector;
        if (selector != null && selector.getCurrentTabId() == layoutTab.get(LayoutTab.TAB_ID)) {
            var tab = selector.getCurrentTab();
            if (tab != null
                    && !tab.isOffTheRecord()
                    && browserControls.getControlsPosition()
                            == BrowserControlsStateProvider.ControlsPosition.BOTTOM
                    && "io.github.sandeepbimt.raws".equals(getContext().getPackageName())) {
                var page = tab.getNativePage();
                if (page != null && org.chromium.components.embedder_support.util.UrlConstants
                        .NTP_HOST.equals(page.getHost())) {
                    View controls = mRootView.getRootView().findViewById(R.id.control_container);
                    int color = controls instanceof ToolbarControlContainer container
                            ? container.getRawSNativeHomeHubSceneColor()
                            : Color.TRANSPARENT;
                    if (Color.alpha(color) != 255) {
                        color = mHubController.getBackgroundColor(
                                mPaneManager.getFocusedPaneSupplier().get());
                    }
                    layoutTab.set(LayoutTab.BACKGROUND_COLOR, color);
                }
            }
        }
        try {
            mTabSceneLayer.update(layoutTab);
        } finally {
            // LayoutTab can outlive the zoom. Never carry the Hub color back to browsing.
            layoutTab.set(LayoutTab.BACKGROUND_COLOR, browsingBacking);
        }
    }

    @Override
    public boolean forceHideBrowserControlsAndroidView()"""
    if source.count(old) != 1:
        raise ValueError("Unexpected native Home Hub scene anchor")
    source = source.replace(old, new, 1)
    source = once(source, """            HubLayoutAnimatorProvider animatorProvider = createShowAnimatorProvider(containerView);
""", """            HubLayoutAnimatorProvider animatorProvider = createShowAnimatorProvider(containerView);
            if (previousLayoutType == LayoutType.BROWSING && !isXrFullSpaceMode) {
                setRawSHomeZoomBottomColor(animatorProvider, mTabModelSelector.getCurrentTab());
            }
""")
    source = once(source, """            HubLayoutAnimatorProvider animatorProvider = createHideAnimatorProvider(containerView);
""", """            HubLayoutAnimatorProvider animatorProvider = createHideAnimatorProvider(containerView);
            if (nextLayoutType == LayoutType.BROWSING && !isXrFullSpaceMode) {
                setRawSHomeZoomBottomColor(animatorProvider, currentTab);
            }
""")
    return once(source, """    // Visible for testing or spying
""", """    private void setRawSHomeZoomBottomColor(
            HubLayoutAnimatorProvider provider, @Nullable Tab tab) {
        if (tab == null || tab.isOffTheRecord()
                || !"io.github.sandeepbimt.raws".equals(getContext().getPackageName())) {
            return;
        }
        var page = tab.getNativePage();
        if (page == null || !org.chromium.components.embedder_support.util.UrlConstants
                .NTP_HOST.equals(page.getHost())) {
            return;
        }
        View controls = mRootView.getRootView().findViewById(R.id.control_container);
        if (controls instanceof ToolbarControlContainer container) {
            provider.setBottomControlsTransitionColor(container.getRawSNativeHomeHubSceneColor());
        }
    }

    // Visible for testing or spying
""")


def animator(source):
    source = once(source, """    private @Nullable View mFakeBottomControlsView;
""", """    private @Nullable View mFakeBottomControlsView;
    private @ColorInt int mBottomControlsTransitionColor = android.graphics.Color.TRANSPARENT;
    private boolean mCanTintFakeBottomControls;
""")
    source = once(source, """    private void supplyAnimator() {
""", """    /** Set an optional palette for the visual-only bottom controls in this animation. */
    @Override
    public void setBottomControlsTransitionColor(@ColorInt int color) {
        mBottomControlsTransitionColor = color;
        if (mCanTintFakeBottomControls && mFakeBottomControlsView != null
                && android.graphics.Color.alpha(color) == 255) {
            mFakeBottomControlsView.setBackgroundColor(color);
        }
    }

    private void supplyAnimator() {
""")
    return once(source, """            mFakeBottomControlsView.setBackgroundColor(onSurfaceColor);
""", """            // Keep the zoom and scale timing unchanged. Only a regular Sandium
            // native Home provides an opaque override; the stock color is retained
            // for private, web, top-toolbar and all other animations.
            mCanTintFakeBottomControls = !mIsIncognito && !animationData.isTopToolbar();
            if (mCanTintFakeBottomControls
                    && android.graphics.Color.alpha(mBottomControlsTransitionColor) == 255) {
                onSurfaceColor = mBottomControlsTransitionColor;
            }
            mFakeBottomControlsView.setBackgroundColor(onSurfaceColor);
""")


def provider(source):
    anchor = "public interface HubLayoutAnimatorProvider {\n"
    return once(source, anchor, anchor + """
    /** Optional color for a visual-only bottom controls surrogate, if supported. */
    default void setBottomControlsTransitionColor(int color) {}
""")


def stage(root):
    changes = []
    for name, expected, fn in ((PATH, BEFORE, transform),
                               (ANIMATOR, ANIMATOR_BEFORE, animator),
                               (PROVIDER, PROVIDER_BEFORE, provider)):
        path = Path(root) / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Unexpected native Home Hub scene input: " + name)
        source = path.read_bytes()
        if hashlib.sha256(source).hexdigest() != expected:
            raise ValueError("Unexpected native Home Hub scene input: " + name)
        changes.append((path, fn(source.decode("utf-8")).encode("utf-8")))
    for path, result in changes:
        path.write_bytes(result)
