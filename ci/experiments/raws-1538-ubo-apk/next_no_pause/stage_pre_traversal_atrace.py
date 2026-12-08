"""Opt-in ATrace subspans for the existing ChromeTabbedActivity startup work."""
import argparse
import hashlib
from pathlib import Path

SOURCE = 'chrome/android/java/src/org/chromium/chrome/browser/ChromeTabbedActivity.java'
SCOPE = '''    // Test APK only; static names, no URL, profile, tab data, or changes to task ordering.
    private static final class SandiumStartupATraceSpan implements AutoCloseable {
        private static final SandiumStartupATraceSpan DISABLED =
                new SandiumStartupATraceSpan(false);

        private final boolean mActive;

        private SandiumStartupATraceSpan(boolean active) {
            mActive = active;
        }

        static SandiumStartupATraceSpan start(String fixedName) {
            if (!android.os.Trace.isEnabled()) return DISABLED;
            android.os.Trace.beginSection(fixedName);
            return new SandiumStartupATraceSpan(true);
        }

        @Override
        public void close() {
            if (mActive) android.os.Trace.endSection();
        }
    }

'''
HELPER = '    private static void sandiumTraceColdStartupTask(String label, Runnable task) {\n'
WRAPPER = '''        if (!android.os.Trace.isEnabled()) {
            sandiumLogColdStartupTask(label, task);
            return;
        }
        try (var ignored = SandiumStartupATraceSpan.start("SandiumInit.Task." + label)) {
            sandiumLogColdStartupTask(label, task);
        }
    }

    private static void sandiumLogColdStartupTask(String label, Runnable task) {
'''
D = (
    ('            mUndoBarPopupController.initialize();\n', 'SandiumInit.ToolbarUndo'),
    ('''            toolbarManager.initializeWithNative(
                    mLayoutManager,
                    mLayoutManager.getStripLayoutHelperManager(),
                    this::onTabSwitcherClicked,
                    bookmarkClickHandler,
                    /* customTabsBackClickHandler= */ null,
                    archivedTabCountSupplier,
                    mTabModelNotificationDotManager.getNotificationDotObservableSupplier(),
                    mUndoBarPopupController,
                    contextMenuPopulatorFactory,
                    new ChromeSelectionDropdownMenuDelegate());
''','SandiumInit.ToolbarNative'),
    ('''                mTabModelOrchestrator.loadState(
                        ignoreIncognitoFiles, ignoreRegularFiles, onStandardActiveIndexRead);
''','SandiumInit.TabStateLoad'),
    ('''                    isIntentWithEffect =
                            isLaunchingDraggedTabOrGroup || sandiumHandleInitialUrlIntent(intent);
''','SandiumInit.InitialNavigation'),
    ('''            mTabModelOrchestrator.restoreTabs(activeTabBeingRestored);
''','SandiumInit.TabRestore'),
)
def once(src, old, new):
    if src.count(old)!=1:
        raise ValueError(f"Expected exact unique anchor {old!r}")
    return src.replace(old,new,1)

def wrapped(old, name):
    spaces=' '*(len(old)-len(old.lstrip()))
    inner=''.join('    '+line for line in old.splitlines(keepends=True))
    return (spaces+'try (var ignored =\n'+spaces+'        SandiumStartupATraceSpan.start("'+name+'")) {\n'+inner+spaces+'}\n')

def transform(t):
    if 'SandiumStartupATraceSpan' in t or 'sandiumLogColdStartupTask' in t:
        raise ValueError("Source already has startup ATrace")
    if 'SandiumColdFrameTask' not in t or 'sandiumHandleInitialUrlIntent' not in t:
        raise ValueError("Expected exact #1727 startup predecessor scopes")
    t=once(t,HELPER,SCOPE+HELPER+WRAPPER)
    for old,name in D:
        t=once(t,old,wrapped(old,name))
    return t

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('--check',action='store_true')
    x=p.parse_args()
    f=x.root/SOURCE
    if f.is_symlink() or not f.is_file():
        raise ValueError("Invalid source path")
    out=transform(f.read_bytes().decode()).encode()
    if not x.check:
        f.write_bytes(out)
    print('SANDIUM_PRE_TRAVERSAL_ATRACE_READY=1',SOURCE,hashlib.sha256(out).hexdigest())
if __name__=='__main__':
    main()

