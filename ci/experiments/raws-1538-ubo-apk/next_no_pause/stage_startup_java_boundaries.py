"""Bounded Android startup markers only; keep every original lifecycle and routing step."""
import argparse
import difflib
from pathlib import Path

JAVA = "chrome/android/java/src/org/chromium/chrome/browser/"
TAG = "SandiumStartupGate"
HELPER = """
    // Test build startup diagnostics. Static phase labels only, never request or profile data.
    private static int sSandiumStartupMarkersRemaining = 48;

    private static void sandiumStartupMark(String phase) {
        if (sSandiumStartupMarkersRemaining > 0) {
            sSandiumStartupMarkersRemaining--;
            android.util.Log.i("SandiumStartupGate", phase);
        }
    }
"""

# A single precise anchor per method keeps the stage fail-closed on source layout changes.
HOOKS = {
    JAVA + "compositor/CompositorView.java": (
        "                WindowAndroid.SelectionHandlesObserver {\n",
        (
            ("            WindowAndroid windowAndroid, TabContentManager tabContentManager) {\n", "surface_init_native_enter", 8),
            ("        mIsSurfaceControlEnabled = CompositorViewJni.get().isSurfaceControlEnabled();\n", "surface_native_created", 8),
            ("        // re-request the surface now.\n", "surface_request_after_native", 8),
            ("    public void surfaceChanged(Surface surface, int format, int width, int height) {\n"
             "        if (mNativeCompositorView == 0) return;\n", "surface_changed_callback", 8),
        ),
    ),
    JAVA + "LaunchIntentDispatcher.java": (
        '    private static final String TAG = "ActivityDispatcher";\n',
        (
            ("    private @Action int dispatchToTabbedActivity() {\n", "dispatch_tabbed_enter", 8),
            ("        maybePrefetchDnsInBackground();\n\n        Intent newIntent = new Intent(mIntent);\n", "dispatch_after_dns_prefetch_schedule", 8),
            ("            mActivity.startActivity(newIntent);\n", "dispatch_started_tabbed_activity", 12),
        ),
    ),
    JAVA + "ChromeTabbedActivity.java": (
        '    private static final String TAG = "ChromeTabbedActivity";\n',
        (
            ('        try (TraceEvent e = TraceEvent.scoped("ChromeTabbedActivity.onNewIntent")) {\n', "activity_new_intent_enter", 12),
            ("                            intentForDispatching, DispatchedBy.ON_NEW_INTENT);\n", "activity_after_explicit_dispatch", 12),
            ("    private boolean maybeHandleSingleUrlIntent(Intent intent) {\n", "activity_handle_single_enter", 8),
            ('            @Nullable String glicConversationId) {\n        if (isActivityFinishingOrDestroyed()) {\n', None, 8),
        ),
    ),
}

def insert(text, anchor, addition, key, before=False):
    count = text.count(anchor)
    if count != 1:
        raise ValueError(f"{key}: expected one source anchor, found {count}")
    return text.replace(anchor, addition + anchor if before else anchor + addition, 1)

def expected_changes(root):
    result = []
    for name, (field, hooks) in HOOKS.items():
        f = root / name
        text = f.read_text(encoding="utf-8")
        if TAG in text or "sandiumStartupMark(" in text:
            raise ValueError(f"{name}: already staged")
        out = insert(text, field, HELPER, name + ":helper")
        for anchor, event, indent in hooks:
            if event is None:
                # Entry probe must run before checking Activity finishing; don't place it in that branch.
                gate = "        if (isActivityFinishingOrDestroyed()) {\n"
                anchor = anchor.removesuffix(gate)
                event = "activity_route_classified_enter"
            out = insert(out, anchor, " " * indent + f'sandiumStartupMark("{event}");\n', name + ":" + event)
        result.append((f, text, out))
    return result

def main():
    p = argparse.ArgumentParser()
    p.add_argument("source_root", type=Path)
    p.add_argument("--check", action="store_true", help="Print the expected diff without changing files.")
    a = p.parse_args()
    # Validate every file and hook before writing any file.
    for f, before, after in expected_changes(a.source_root):
        if a.check:
            print("".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                              str(f), str(f))), end="")
        else:
            f.write_text(after, encoding="utf-8")
    print("SANDIUM_STARTUP_JAVA_BOUNDARIES_READY=1")

if __name__ == "__main__":
    main()
