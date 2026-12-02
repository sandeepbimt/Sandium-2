"""Color the Hub compositor's exposed native-Home backing, not the toolbar."""
import hashlib
from pathlib import Path

PATH = "chrome/android/java/src/org/chromium/chrome/browser/hub/HubLayout.java"
BEFORE = "ea85191f8c92eeed10f2f2fe832640666cff2c652490fe0896170c6ae9dba37d"

def transform(source):
    old = """        mTabSceneLayer.update(layoutTab);
    }

    @Override
    public boolean forceHideBrowserControlsAndroidView()"""
    new = """        // During a native Home zoom, the thumbnail has no browser controls.
        // Match the exposed backing to the surrounding Hub, rather than painting
        // a second, solid browsing-toolbar-colored strip beneath the thumbnail.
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
                    layoutTab.set(LayoutTab.BACKGROUND_COLOR,
                            mHubController.getBackgroundColor(mPaneManager.getFocusedPaneSupplier().get()));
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
