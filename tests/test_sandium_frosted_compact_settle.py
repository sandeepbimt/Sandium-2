"""Rebuild the exact drawer at the A/B insertion point; verify retiming only."""
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

from test_sandium_frosted_blur_steps import KIT, module


def position_time(fraction):
    """Invert the exact Android PathInterpolator by its y dimension."""
    lo, hi = 0.0, 1.0
    for _ in range(50):
        p = (lo + hi) / 2
        q = 1 - p
        y = 3 * q * q * p * .8 + 3 * q * p * p + p ** 3
        if y < fraction:
            lo = p
        else:
            hi = p
    return 3 * q * q * p * .2 + 3 * q * p * p * .2 + p ** 3


class CompactSettleTest(unittest.TestCase):
    def test_exact_effective_drawer_and_motion_curve(self):
        stage = module("next_no_pause/stage_frosted_compact_settle.py")
        target = stage.DRAWER.as_posix()
        patch = (KIT / "sandium-combined-followup.patch").read_text()
        block = patch.split(f"diff --git a/{target} b/{target}\n", 1)[1].split(
            "\ndiff --git ", 1)[0]
        initial = "".join(line[1:] for line in block.splitlines(keepends=True)
                          if line.startswith("+") and not line.startswith("+++"))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            drawer = root / stage.DRAWER
            drawer.parent.mkdir(parents=True)
            drawer.write_text(initial.rstrip("\n") + "\n")
            subprocess.run(["git", "apply", "--whitespace=error", "--include=" + target,
                            str(KIT / "sandium_classic_final/classic-final.patch")],
                           cwd=root, check=True)
            effective = drawer.read_text()
            for path, method in (
                ("stage_close_all_home.py", "transform"),
                ("stage_close_all_one_tap.py", "transform"),
                ("tab_switcher_grip/stage_tab_switcher_grip.py", "drawer"),
                ("stage_grip_home_and_flash.py", "drawer"),
                ("stage_frosted_blur_steps.py", "transform"),
            ):
                effective = getattr(module("next_no_pause/" + path), method)(effective)
            drawer.write_text(effective)
            stage.stage(root)
            changed = drawer.read_text()
            self.assertEqual(effective, changed.replace("DURATION_MS = 240;", "DURATION_MS = 380;"))
            self.assertIn("new PathInterpolator(0.2f, 0.8f, 0.2f, 1f)", changed)
            self.assertIn("target == 0f ? 180 : DURATION_MS", changed)
            self.assertIn("Math.round(duration * Math.abs(target - mProgress))", changed)
            self.assertIn("ValueAnimator.ofFloat(mProgress, target)", changed)
            self.assertNotIn("withLayer()", changed)
            before, after = [int(re.search("DURATION_MS = ([0-9]+);", src)[1])
                             for src in (effective, changed)]
            self.assertEqual([round(d * position_time(.95)) for d in (before, after)],
                             [195, 123])
            self.assertEqual([round(d * position_time(.99)) for d in (before, after)],
                             [280, 177])
            with self.assertRaisesRegex(ValueError, "preimage"):
                stage.stage(root)


if __name__ == "__main__":
    unittest.main()
