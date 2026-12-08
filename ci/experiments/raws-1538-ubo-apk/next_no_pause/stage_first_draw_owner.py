#!/usr/bin/env python3
"""Opt-in fixed-name Android trace scopes for synchronous first-draw suspects."""
import argparse
import hashlib
from pathlib import Path

SOURCE = Path("chrome/android/java/src/org/chromium/chrome/browser/app/ChromeActivity.java")
SOURCE_SHA = "413bc5fee4bbc489bab0131226513594fb6d5948b91990c131620846f3a7116b"
ANCHOR = "    public final void postDeferredStartupIfNeeded() {\n"
HELPER = """    // Diagnostic only: use static names, no tab, URL or profile information.
    private static final class SandiumFirstDrawSpan implements AutoCloseable {
        private static final SandiumFirstDrawSpan DISABLED = new SandiumFirstDrawSpan(false);
        private final boolean mEnabled;

        private SandiumFirstDrawSpan(boolean enabled) {
            mEnabled = enabled;
        }

        static SandiumFirstDrawSpan start(String label) {
            if (!android.os.Trace.isEnabled()) return DISABLED;
            android.os.Trace.beginSection(label);
            return new SandiumFirstDrawSpan(true);
        }

        @Override
        public void close() {
            if (mEnabled) android.os.Trace.endSection();
        }
    }

"""
SCOPES = (
    ("SandiumDraw.PageFinish", """                    public void onPageLoadFinished(Tab tab, GURL url) {
                        postDeferredStartupIfNeeded();
                        OfflinePageUtils.showOfflineSnackbarIfNecessary(tab);
                    }
"""),
    ("SandiumDraw.LoadStopped", """                    public void onLoadStopped(Tab tab, boolean toDifferentDocument) {
                        postDeferredStartupIfNeeded();
                    }
"""),
    ("SandiumDraw.Crash", """                    public void onCrash(Tab tab) {
                        postDeferredStartupIfNeeded();
                    }
"""),
    ("SandiumDraw.OfflineSnackbar", "                            OfflinePageUtils.showOfflineSnackbarIfNecessary(tab);\n"),
    ("SandiumDraw.DeferredDispatch", "            onDeferredStartup();\n"),
    ("SandiumDraw.DeferredActivity", "                            initDeferredStartupForActivity();\n"),
    ("SandiumDraw.DeferredProcess", """                            ProcessInitializationHandler.getInstance()
                                    .initializeDeferredStartupTasks(profile);
"""),
    ("SandiumDraw.DeferredProfile", """                            ProcessInitializationHandler.getInstance()
                                    .initializeProfileDependentDeferredStartupTasks(
                                            profileProvider.getOriginalProfile());
"""),
    ("SandiumDraw.DeferredIdleEnqueue", "                            DeferredStartupHandler.getInstance().queueDeferredTasksOnIdleHandler();\n"),
)
def replace_one(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Expected exactly one marker: {old!r}")
    return text.replace(old, new, 1)

def wrap(text, name):
    first, *rest = text.splitlines(keepends=True)
    if first.rstrip().endswith("{"):
        return first + wrap("".join(rest[:-1]), name) + rest[-1]
    indent = first[:len(first) - len(first.lstrip())]
    inner = "".join("    " + line for line in [first, *rest])
    return (indent + "try (var sandiumDraw" + name.rsplit(".", 1)[1] + " =\n"
            + indent + '        SandiumFirstDrawSpan.start("' + name + '")) {\n'
            + inner + indent + "}\n")

def stage(raw):
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA:
        raise ValueError("ChromeActivity did not match the reviewed pinned source")
    text = raw.decode("utf-8")
    for name, old in SCOPES:
        text = replace_one(text, old, wrap(old, name))
    return replace_one(text, ANCHOR, HELPER + ANCHOR).encode("utf-8")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("src", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    file = args.src / SOURCE
    if file.is_symlink() or not file.is_file():
        raise ValueError("Missing exact Chromium source file")
    staged = stage(file.read_bytes())
    if not args.check:
        file.write_bytes(staged)
    print("SANDIUM_FIRST_DRAW_OWNER_TRACE_READY=1", hashlib.sha256(staged).hexdigest())

if __name__ == "__main__":
    main()
