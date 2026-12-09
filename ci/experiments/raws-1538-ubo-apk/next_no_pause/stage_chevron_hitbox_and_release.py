#!/usr/bin/env python3
"""Resolve the live Glide Up hitbox and preserve a valid release."""
import argparse
import hashlib
import json
from pathlib import Path

REL = Path("chrome/android/java/src/org/chromium/chrome/browser/ChromeTabbedActivity.java")
EDITS = json.loads(r'''[["        private final int[] mBarRoot = new int[2];","        private final int[] mBarOnScreen = new int[2];\n        private final android.graphics.Point mBarOrigin = new android.graphics.Point();"],["            View bar = findViewById(R.id.toolbar);\n            if (bar == null || !bar.isShown() || !bar.getGlobalVisibleRect(mBar)) return;\n            View button = bar.findViewById(\n                    org.chromium.chrome.browser.toolbar.R.id.raws_page_toolbar_quick_actions);\n            if (button == null || !button.isShown() || !button.isEnabled()\n                    || !button.getGlobalVisibleRect(mChevron)) return;\n\n            // Global visible rects include transformed (top-bar rotated) controls.\n            // Take only the chevron's horizontal span, and the toolbar's full height.\n            bar.getRootView().getLocationOnScreen(mBarRoot);\n            float x = e.getRawX() - mBarRoot[0], y = e.getRawY() - mBarRoot[1];","            // Resolve the actual Glide Up button first. A toolbar ID alone can resolve\n            // to another inflated toolbar during a host/layout handoff.\n            View button = getWindow().getDecorView().findViewById(\n                    org.chromium.chrome.browser.toolbar.R.id.raws_page_toolbar_quick_actions);\n            if (button == null || !button.isShown() || !button.isEnabled()\n                    || !button.getGlobalVisibleRect(mChevron)) return;\n            View bar = button;\n            while (bar.getId() != R.id.toolbar) {\n                if (!(bar.getParent() instanceof View parent)) return;\n                bar = parent;\n            }\n            if (!bar.isShown() || !bar.getGlobalVisibleRect(mBar, mBarOrigin)) return;\n\n            // getGlobalVisibleRect uses unclipped-root coordinates for its origin. Convert\n            // from physical touch coordinates with the same view, not the decor's position.\n            bar.getLocationOnScreen(mBarOnScreen);\n            float x = e.getRawX() - mBarOnScreen[0] + mBarOrigin.x;\n            float y = e.getRawY() - mBarOnScreen[1] + mBarOrigin.y;"],["                if (preview && drawer != null) drawer.finishGripPreview(open);\n                else if (open) showSandiumFrostedTabs();","                if (preview && drawer != null) drawer.finishGripPreview(open);\n                // A valid release may outlive a cancelled preview. Do not lose the\n                // commit just because the presentation-only preview was torn down.\n                if (open && (!preview || drawer == null || !drawer.isOpen())) {\n                    showSandiumFrostedTabs();\n                }"],["    static final class RawSChevronSwipePolicy {","    private static void traceRawSChevron(String outcome) {\n        if (android.os.Build.VERSION.SDK_INT < 29 || !android.os.Trace.isEnabled()) return;\n        android.os.Trace.beginSection(\"SandiumChevron.\" + outcome);\n        android.os.Trace.endSection();\n    }\n\n    static final class RawSChevronSwipePolicy {"],["            if (e.getToolType(0) != android.view.MotionEvent.TOOL_TYPE_FINGER\n                    || !isRawSChevronSwipeEnabled(ChromeTabbedActivity.this) || !available()) return;","            if (e.getToolType(0) != android.view.MotionEvent.TOOL_TYPE_FINGER\n                    || !isRawSChevronSwipeEnabled(ChromeTabbedActivity.this) || !available()) {\n                traceRawSChevron(\"unavailable\");\n                return;\n            }"],["                    mBar.top, mBar.bottom)) return;","                    mBar.top, mBar.bottom)) {\n                traceRawSChevron(\"outsideColumn\");\n                return;\n            }"],["            mTracker = android.view.VelocityTracker.obtain();\n            mTracker.addMovement(e);","            mTracker = android.view.VelocityTracker.obtain();\n            mTracker.addMovement(e);\n            traceRawSChevron(\"armed\");"],["            mOwned = true;\n            if (e.getActionMasked()","            mOwned = true;\n            traceRawSChevron(\"claimed\");\n            if (e.getActionMasked()"],["                boolean open = opens(e, tracker);","                boolean open = opens(e, tracker);\n                traceRawSChevron(open ? \"committed\" : \"shortRelease\");"]]''')
BEFORE = "11e3d562d71ba8d15e09051cc166983aa9e2714ba3132b4dc73a9849e7cca51d"
AFTER = "a2d12413ba834fe1916b083db9449414c07b08da8ef16f0f67e8914faa3dddac"

def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def transform(source):
    start = source.index("    // Observe only the real Glide Up column.")
    end = source.index("    private boolean showSandiumFrostedTabs()", start)
    gesture = source[start:end]
    if digest(gesture) != BEFORE:
        raise ValueError("Unexpected chevron gesture preimage")
    for previous, replacement in EDITS:
        if gesture.count(previous) != 1:
            raise ValueError("Chevron trace anchor mismatch")
        gesture = gesture.replace(previous, replacement, 1)
    if digest(gesture) != AFTER:
        raise ValueError("Unexpected chevron gesture postimage")
    return source[:start] + gesture + source[end:]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source_root", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    path = args.source_root / REL
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected regular ChromeTabbedActivity.java")
    result = transform(path.read_text(encoding="utf-8"))
    if not args.check:
        path.write_bytes(result.encode("utf-8"))
    print("SANDIUM_CHEVRON_HITBOX_AND_RELEASE_STAGED")
    print(AFTER)

if __name__ == "__main__":
    main()
