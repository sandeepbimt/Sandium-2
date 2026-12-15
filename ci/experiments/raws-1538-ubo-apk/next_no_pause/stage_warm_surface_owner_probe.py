#!/usr/bin/env python3
"""Trace-only Android SurfaceView redraw/swap/callback ownership for exact #1820."""

import argparse
from hashlib import sha256
from pathlib import Path

PATH = Path("chrome/android/java/src/org/chromium/chrome/browser/compositor/CompositorView.java")
PRE = "ed4213ceba5ac0101649bceed8971fb82e39e6580e950a22d1ef08a2e99f9a7e"
POST = "b1641c5685b9fbe80b5e3a8c8c26a18f3641c9b9d20a027b9fc4502d3bb812d9"
PREFIX = "SandiumWarmSurface."
REDRAW = "    public void surfaceRedrawNeededAsync(Runnable drawingFinished) {\n"
SWAP = "    private void didSwapBuffers(boolean swappedCurrentSize) {\n"
CALLBACK = "    private void runDrawFinishedCallbackMaybeNotOnUiThread() {\n"
HELP = """    // Fixed diagnostic labels; never transmit tab/window/request identifiers.
    private static void sandiumWarmSurfaceMark(String name) {
        if (!android.os.Trace.isEnabled()) return;
        android.os.Trace.beginSection(name);
        android.os.Trace.endSection();
    }

"""


def mark(label, spaces):
    return " " * spaces + 'sandiumWarmSurfaceMark("' + PREFIX + label + '");\n'


def exact(src, old, new):
    if src.count(old) != 1:
        raise ValueError("Warm surface anchor missing or duplicated: " + repr(old[:125]))
    return src.replace(old, new, 1)


def inside(edits, signature, source, old, new):
    if source.count(signature) != 1:
        raise ValueError("Warm surface method missing: " + signature)
    a = source.index(signature)
    b = source.index("\n    }\n", a) + len("\n    }\n")
    prior = source[a:b]
    following = exact(prior, old, new)
    edits.append((following, prior))
    return source[:a] + following + source[b:]


def replay(source):
    if PREFIX in source:
        raise ValueError("Already staged")
    edits = []
    def top(s, old, new):
        edits.append((new, old))
        return exact(s, old, new)
    s = top(source, REDRAW, REDRAW + mark("RedrawEntry", 8))
    di = "        if (mIsDrawPaused) {\n"
    s = inside(edits, REDRAW, s, di, di + mark("RedrawPausedImmediate", 12))
    fluid = "        if (isFluidResizeEnabledAndLff()) {\n"
    s = inside(edits, REDRAW, s, fluid, fluid + mark("RedrawFluidWait", 12))
    retain = "            if (mHaveSwappedFramesSinceSurfaceCreated) {\n"
    s = inside(edits, REDRAW, s, retain, retain + mark("RedrawRetainedImmediate", 16))
    fresh = """                runDrawFinishedCallbackMaybeNotOnUiThread();
            }
        }
        updateNeedsDidSwapBuffersCallback();
"""
    s = inside(edits, REDRAW, s, fresh,
               fresh.replace("            }\n        }\n",
                             "            } else {\n" + mark("RedrawFreshWait", 16) +
                             "            }\n        }\n", 1))
    composite = "            CompositorViewJni.get().setNeedsComposite(mNativeCompositorView);\n"
    s = inside(edits, REDRAW, s, composite, mark("RedrawRequestComposite", 12) + composite)
    s = top(s, SWAP, SWAP +
            '        sandiumWarmSurfaceMark(swappedCurrentSize\n'
            f'                ? "{PREFIX}SwapCurrentSize"\n'
            f'                : "{PREFIX}SwapWrongSize");\n')
    for name, label in (
        ("surfaceCreated(Surface surface)", "SurfaceCreated"),
        ("surfaceDestroyed(Surface surface, boolean androidSurfaceDestroyed)", "SurfaceDestroyed"),
        ("surfaceChanged(Surface surface, int format, int width, int height)", "SurfaceChanged"),
    ):
        anchor = f"    public void {name} {{\n        if (mNativeCompositorView == 0) return;\n"
        s = top(s, anchor, anchor + mark(label, 8))
    call = "            runnable.run();\n"
    s = inside(edits, CALLBACK, s, call,
               '            final boolean trace = android.os.Trace.isEnabled();\n'
               f'            if (trace) android.os.Trace.beginSection("{PREFIX}CompleteStored");\n'
               '            try {\n'
               '    ' + call +
               '            } finally {\n'
               '                if (trace) android.os.Trace.endSection();\n'
               '            }\n')
    s = top(s, CALLBACK, HELP + CALLBACK)
    undo = s
    for newer, older in reversed(edits):
        undo = exact(undo, newer, older)
    if undo != source:
        raise ValueError("Exact whole-file reverse replay failed")
    return s


def transform(data):
    if sha256(data).hexdigest() != PRE:
        raise ValueError("Expected exactly generated #1820 CompositorView.java")
    out = replay(data.decode("utf-8")).encode("utf-8")
    if sha256(out).hexdigest() != POST:
        raise ValueError("Unreviewed warm trace probe result")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    parser.add_argument("--apply", action="store_true", help="Default: verify only.")
    args = parser.parse_args()
    root = args.source_root.resolve(strict=True)
    f = root / PATH
    if not f.is_file() or f.resolve(strict=True) != f:
        raise ValueError("Warm trace source isn't a regular nonsymlink file")
    before = f.read_bytes()
    out = transform(before)
    if args.apply:
        if f.read_bytes() != before:
            raise ValueError("Warm trace source changed during review")
        f.write_bytes(out)
    print("SANDIUM_WARM_SURFACE_TRACE", "applied" if args.apply else "checked", PRE, POST)


if __name__ == "__main__":
    main()
