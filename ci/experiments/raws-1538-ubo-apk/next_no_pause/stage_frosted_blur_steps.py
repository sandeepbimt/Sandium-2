#!/usr/bin/env python3
"""Reduce Frosted tab drawer compositor blur changes without retiming motion."""
from pathlib import Path
import sys


DRAWER = Path("chrome/android/java/src/org/chromium/chrome/browser/SandiumFrostedTabsDrawer.java")


def once(source, before, after):
    if source.count(before) != 1:
        raise ValueError("Unexpected Frosted blur drawer preimage: " + before.strip())
    return source.replace(before, after, 1)


def transform(source):
    source = once(
        source,
        "    private static final float GLASS_BLUR_DP = 22f;\n",
        "    private static final float GLASS_BLUR_DP = 22f;\n"
        "    private static final int GLASS_BLUR_STEPS = 6;\n",
    )
    source = once(
        source,
        "            mGlassWindow = window;\n",
        "            mGlassWindow = window;\n"
        "            mBlurRadius = -1; // A new window has not received the cached radius.\n",
    )
    return once(
        source,
        "        int radius = Math.round(dp(GLASS_BLUR_DP) * progress);\n",
        "        // Translation and scrim remain continuous. Change the blur filter less often.\n"
        "        // Use the same buckets in either direction and preserve exact endpoints.\n"
        "        float clamped = Math.max(0f, Math.min(1f, progress));\n"
        "        int step = Math.round(clamped * GLASS_BLUR_STEPS);\n"
        "        int radius = Math.round(dp(GLASS_BLUR_DP) * (step / (float) GLASS_BLUR_STEPS));\n",
    )


def stage(root):
    path = root / DRAWER
    if path.is_symlink() or not path.is_file():
        raise ValueError("Unexpected Frosted blur drawer source kind")
    path.write_text(transform(path.read_text()))
    print("SANDIUM_FROSTED_BLUR_STEPS_STAGED", flush=True)


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
