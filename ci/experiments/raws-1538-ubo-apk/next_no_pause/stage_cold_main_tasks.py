"""Bounded diagnostic markers for the Android first-frame wait. No scheduling changes."""
import argparse
from pathlib import Path

JAVA = "chrome/android/java/src/org/chromium/chrome/browser/"
PUMP = "base/message_loop/message_pump_android.cc"
ACT = JAVA + "ChromeTabbedActivity.java"
VIEW = JAVA + "compositor/CompositorViewHolder.java"

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Expected unique reviewed anchor: " + repr(old))
    return s.replace(old, new, 1)

def edit_method(text, start, end, mutate):
    if text.count(start) != 1 or text.count(end) != 1:
        raise ValueError("Expected unique reviewed method boundaries")
    a = text.index(start)
    b = text.index(end)
    if a >= b:
        raise ValueError("Unexpected method boundary order")
    return text[:a] + mutate(text[a:b]) + text[b:]

ACT_TASKS = (
    ("initializeCompositorContent", "COMPOSITOR"),
    ("initializeToolbarManager", "TOOLBAR"),
    ("maybeCreateIncognitoTabSnapshotController", "SNAPSHOT_CONTROLLER"),
    ("initializeBackPressHandlers", "BACK_HANDLERS"),
    ("maybeGetFeedAppLifecycleAndMaybeCreatePageViewObserver", "FEED_OBSERVER"),
    ("maybeInitializeXrSceneCoreSession", "XR_SESSION"),
    ("finishNativeInitialization", "FINISH_NATIVE"),
)
ACT_HELPER = """    // Test APK only. Bounded, static labels with no request or profile data.
    private static int sSandiumColdStartupTasksRemaining = 16;

    private static void sandiumTraceColdStartupTask(String label, Runnable task) {
        if (sSandiumColdStartupTasksRemaining <= 0) {
            task.run();
            return;
        }
        sSandiumColdStartupTasksRemaining--;
        android.util.Log.i("SandiumColdFrameTask", label + "_BEGIN");
        try {
            task.run();
        } finally {
            android.util.Log.i("SandiumColdFrameTask", label + "_END");
        }
    }

"""
ACT_START = "    @Override\n    public void startNativeInitialization() {\n"
ACT_END = "    @Override\n    public void finishNativeInitialization() {\n"

def activity(s):
    def process(method):
        for m, label in ACT_TASKS:
            ref = "this::" + m
            method = once(method, ref,
                          '() -> sandiumTraceColdStartupTask("' + label + '", ' + ref + ")")
        return ACT_HELPER + method
    return edit_method(s, ACT_START, ACT_END, process)

VIEW_START = "    private void setTab(@Nullable Tab tab) {\n"
VIEW_END = "    private void updateViewStateListener(@Nullable ContentView newContentView) {\n"
VIEW_HELPER = """    // Test APK only; keep this independent of navigation and tab state.
    private static int sSandiumColdPhaseRowsRemaining = 64;

    private static void sandiumColdPhase(boolean enabled, String event) {
        if (!enabled || sSandiumColdPhaseRowsRemaining <= 0) return;
        sSandiumColdPhaseRowsRemaining--;
        android.util.Log.i("SandiumColdMainGate", event);
    }

"""
VIEW_HOOKS = (
    ("        if (mView == newView && mTabVisible == tab) return;\n", "VISIBLE_TAB_SELECTION", "after"),
    ("        updateContentOverlayVisibility(false);\n", "OLD_VIEW_OVERLAY_UPDATED", "after"),
    ("        mTabVisible = tab;\n", "TAB_AND_VIEW_LISTENERS_UPDATED", "before"),
    ("        updateContentOverlayVisibility(mContentOverlayVisiblity);\n", "SELECTED_VIEW_OVERLAY_UPDATED", "after"),
    ("        if (mTabVisible != null) initializeTab(mTabVisible);\n", "SELECTED_TAB_INITIALIZED", "after"),
    ("        if (mOnscreenContentProvider == null) {\n", "CONTENT_PROVIDER_ENTER", "before"),
)

def holder(s):
    def process(method):
        for anchor, label, when in VIEW_HOOKS:
            event = '        sandiumColdPhase(sandiumColdPhaseEligible, "' + label + '");\n'
            if label == "VISIBLE_TAB_SELECTION":
                event = "        boolean sandiumColdPhaseEligible = tab != null && newView != null;\n" + event
            method = once(method, anchor, (event + anchor if when == "before" else anchor + event))
        tail = "        }\n    }\n\n"
        if not method.endswith(tail):
            raise ValueError("Unreviewed setTab tail")
        method = method[:-len(tail)] + (
            '        }\n        sandiumColdPhase(sandiumColdPhaseEligible, '
            '"CONTENT_PROVIDER_EXIT_AND_SET_TAB_RETURN");\n    }\n\n'
        )
        return VIEW_HELPER + method
    return edit_method(s, VIEW_START, VIEW_END, process)

PUMP_HELPER = """// Temporary ATrace in the experimental APK, only for explicitly traced
// process-main Android Looper work. No callbacks, IDs or profile data.
class ScopedSandiumColdPumpTrace {
 public:
  explicit ScopedSandiumColdPumpTrace(const char* label) {
    if (!ATrace_isEnabled() || gettid() != getpid())
      return;
    static thread_local unsigned remaining = 256;
    if (remaining == 0)
      return;
    --remaining;
    ATrace_beginSection(label);
    active_ = true;
  }
  ScopedSandiumColdPumpTrace(const ScopedSandiumColdPumpTrace&) = delete;
  ScopedSandiumColdPumpTrace& operator=(const ScopedSandiumColdPumpTrace&) = delete;
  ~ScopedSandiumColdPumpTrace() {
    if (active_)
      ATrace_endSection();
  }

 private:
  bool active_ = false;
};

"""

def pump(s):
    s = once(s, "#include <android/looper.h>\n",
             "#include <android/looper.h>\n#include <android/trace.h>\n")
    ns = "namespace base {\n\nnamespace {\n\n"
    s = once(s, ns, ns + PUMP_HELPER)
    for method, label in (("DoDelayedLooperWork()", "Delayed"),
                          ("DoNonDelayedLooperWork(bool do_idle_work)", "NonDelayed")):
        anchor = "void MessagePumpAndroid::" + method + " {\n"
        s = once(s, anchor, anchor + '  const ScopedSandiumColdPumpTrace trace("SandiumColdPump.' + label + '");\n')
    return s

def main():
    p = argparse.ArgumentParser()
    p.add_argument("source_root", type=Path)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    pending = []
    for rel, transform in ((ACT, activity), (VIEW, holder), (PUMP, pump)):
        target = args.source_root / rel
        if target.is_symlink() or not target.is_file():
            raise ValueError("Unexpected input file: " + rel)
        text = target.read_text(encoding="utf-8")
        if "SandiumColdFrameTask" in text or "SandiumColdMainGate" in text or "ScopedSandiumColdPumpTrace" in text:
            raise ValueError("Diagnostics already staged: " + rel)
        pending.append((target, transform(text)))
    if not args.check:
        for path, updated in pending:
            path.write_text(updated, encoding="utf-8")
    print("SANDIUM_COLD_MAIN_TASKS_READY=3", flush=True)

if __name__ == "__main__":
    main()
