"""Match the exposed native-Home Hub compositor backing to the live toolbar."""
import hashlib
from pathlib import Path

PATH = "chrome/android/java/src/org/chromium/chrome/browser/hub/HubLayout.java"
BEFORE = "ea85191f8c92eeed10f2f2fe832640666cff2c652490fe0896170c6ae9dba37d"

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
    return source.replace(old, new, 1)

def stage(root):
    path = Path(root) / PATH
    source = path.read_bytes()
    if path.is_symlink() or hashlib.sha256(source).hexdigest() != BEFORE:
        raise ValueError("Unexpected native Home Hub scene input")
    path.write_bytes(transform(source.decode("utf-8")).encode("utf-8"))
