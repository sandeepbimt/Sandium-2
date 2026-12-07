"""Restore Sandium Home when dismissing the empty regular Frosted drawer."""
from pathlib import Path
import hashlib
import sys

TARGET = "chrome/android/java/src/org/chromium/chrome/browser/SandiumFrostedTabsDrawer.java"
BASE = "878fe59ffd35627094b8e1f478e00a7357fe22b3241b46c74577bb96ca424d6c"


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Unexpected Frosted drawer source")
    return text.replace(old, new, 1)


def transform(text):
    text = once(text, """    private boolean mOpen;
""", """    private boolean mOpen;
    private boolean mOpeningHomeFromEmpty;
""")
    text = once(text, """    public void close() {
        if (!mOpen) return;
        mOpen = false;
""", """    public void close() {
        if (!mOpen || mOpeningHomeFromEmpty) return;
        TabModelSelector selector = mSelectorSupplier.get();
        TabModel model = currentModel();
        if (model != null && !model.isIncognito() && model.getCount() == 0) {
            TabCreatorManager creators = mCreatorsSupplier.get();
            if (selector == null || creators == null
                    || mActivity.isFinishing() || mActivity.isDestroyed()) {
                animateTo(1f, null);
                return;
            }
            // Sandium Home belongs to a real NTP tab. Keep the drawer covering the
            // no-tab Chromium surface until there is a selected tab behind it.
            mOpeningHomeFromEmpty = true;
            creators.getTabCreator(false).launchNtp(TabLaunchType.FROM_CHROME_UI);
            if (!mOpen) return;
            if (!finishOpenHome(selector)) animateTo(1f, null);
            return;
        }
        closeAnimated();
    }

    private boolean finishOpenHome(TabModelSelector selector) {
        Tab tab = selector.getCurrentTab();
        if (tab == null || tab.isClosing() || tab.isDestroyed() || tab.isIncognito()) return false;
        closeAnimated();
        return true;
    }

    private void closeAnimated() {
        if (!mOpen) return;
        mOpeningHomeFromEmpty = false;
        mOpen = false;
""")
    text = once(text, """    public void dismissNow() {
        mOpen = false;
""", """    public void dismissNow() {
        mOpeningHomeFromEmpty = false;
        mOpen = false;
""")
    text = once(text, """                    if (mOpen) refresh();
""", """                    if (!mOpen) return;
                    TabModelSelector selector = mSelectorSupplier.get();
                    if (mOpeningHomeFromEmpty && selector != null && finishOpenHome(selector)) {
                        return;
                    }
                    refresh();
""")
    text = once(text, """        creators.getTabCreator(model.isIncognito()).launchNtp(TabLaunchType.FROM_CHROME_UI);
        close();
""", """        if (mOpeningHomeFromEmpty) return;
        if (!model.isIncognito() && model.getCount() == 0) {
            close();
            return;
        }
        creators.getTabCreator(model.isIncognito()).launchNtp(TabLaunchType.FROM_CHROME_UI);
        closeAnimated();
""")
    # Preserve the private drawer's existing synchronous dismissal/redaction.
    text = once(text, """                    dismissNow();
                    model.getTabRemover().closeTabs(
""", """                    if (model.isIncognito()) dismissNow();
                    model.getTabRemover().closeTabs(
""")
    return text


def stage(src):
    path = src / TARGET
    if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != BASE:
        raise ValueError("Unexpected #1701 Frosted drawer preimage")
    path.write_text(transform(path.read_text()))


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
