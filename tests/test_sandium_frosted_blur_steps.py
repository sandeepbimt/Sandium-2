"""Verify the Frosted blur candidate against the staged drawer and Java behavior."""
from pathlib import Path
import hashlib
import importlib.util
import shutil
import subprocess
import tempfile
import unittest


KIT = Path(__file__).resolve().parents[1] / "ci/experiments/raws-1538-ubo-apk"


def module(path):
    spec = importlib.util.spec_from_file_location(Path(path).stem, KIT / path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


class FrostedBlurStepsTest(unittest.TestCase):
    def test_stage_and_android_setter_inputs(self):
        stage = module("next_no_pause/stage_frosted_blur_steps.py")
        target = stage.DRAWER.as_posix()
        full = (KIT / "sandium-combined-followup.patch").read_text()
        block = full.split(f"diff --git a/{target} b/{target}\n", 1)[1]
        block = block.split("\ndiff --git ", 1)[0]
        initial = "".join(
            line[1:]
            for line in block.splitlines(keepends=True)
            if line.startswith("+") and not line.startswith("+++")
        )
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            drawer = root / stage.DRAWER
            drawer.parent.mkdir(parents=True)
            drawer.write_text(initial.rstrip("\n") + "\n")
            subprocess.run(
                ["git", "apply", "--include=" + target,
                 str(KIT / "sandium_classic_final/classic-final.patch")],
                cwd=root,
                check=True,
            )
            close_home = module("next_no_pause/stage_close_all_home.py")
            self.assertEqual(hashlib.sha256(drawer.read_bytes()).hexdigest(), close_home.BASE)
            original = close_home.transform(drawer.read_text())
            original = module("next_no_pause/stage_close_all_one_tap.py").transform(original)
            original = module("next_no_pause/tab_switcher_grip/stage_tab_switcher_grip.py").drawer(original)
            original = module("next_no_pause/stage_grip_home_and_flash.py").drawer(original)
            drawer.write_text(original)
            stage.stage(root)
            revised = drawer.read_text()
            self.assertEqual(revised.count("w.setBackgroundBlurRadius(radius);"), 1)
            self.assertIn("mGlassWindow = window;\n            mBlurRadius = -1;", revised)
            for method in ("private void animateTo(", "private void applyProgress("):
                self.assertEqual(
                    original.split(method, 1)[1].split("\n    }\n", 1)[0],
                    revised.split(method, 1)[1].split("\n    }\n", 1)[0],
                )
            for rule in ("!selector.getCurrentModel().isIncognito()", "if (mGlass && isSecure())"):
                self.assertEqual(original.count(rule), revised.count(rule))
                self.assertGreater(revised.count(rule), 0)
            with self.assertRaisesRegex(ValueError, "preimage"):
                stage.transform(revised)
            if not shutil.which("java"):
                self.skipTest("Java source runtime unavailable")
            method = revised.split("    private void setBlur(", 1)[1].split("\n    }\n", 1)[0]
            runner = root / "Probe.java"
            runner.write_text("""
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
class Probe {
    static final float GLASS_BLUR_DP = 22f;
    static final int GLASS_BLUR_STEPS = 6;
    static class Build {
        static class VERSION { static int SDK_INT = 31; }
        static class VERSION_CODES { static final int S = 31; }
    }
    static class Window {
        final List<Integer> calls = new ArrayList<>();
        void setBackgroundBlurRadius(int radius) { calls.add(radius); }
    }
    static class Dialog {
        final Window window = new Window();
        Window getWindow() { return window; }
    }
    int dp(float value) { return Math.round(value * 3f); }
    boolean mGlass = true;
    Dialog mGlassWindow = new Dialog();
    int mBlurRadius = -1;
    private void setBlur(""" + method + """
    }
    static void check(boolean b) { if (!b) throw new AssertionError(); }
    public static void main(String[] args) {
        Probe p = new Probe();
        List<Integer> calls = p.mGlassWindow.window.calls;
        for (int i = 0; i <= 100; i++) p.setBlur(i / 100f);
        check(calls.equals(List.of(0, 11, 22, 33, 44, 55, 66)));
        List<Integer> opening = List.copyOf(calls);
        for (int i = 100; i >= 0; i--) p.setBlur(i / 100f);
        List<Integer> decreasing = new ArrayList<>(opening.subList(0, 6));
        Collections.reverse(decreasing);
        check(calls.subList(7, 13).equals(decreasing));
        p.setBlur(-4f);
        check(calls.size() == 13 && p.mBlurRadius == 0);
        p.mGlass = false;
        p.setBlur(1f);
        Build.VERSION.SDK_INT = 30;
        p.mGlass = true;
        p.setBlur(1f);
        check(calls.size() == 13);
        Build.VERSION.SDK_INT = 31;
        p.setBlur(4f);
        check(calls.getLast() == 66);
        p.mGlassWindow = new Dialog();
        p.mBlurRadius = -1;
        p.setBlur(1f);
        p.setBlur(1f);
        check(p.mGlassWindow.window.calls.equals(List.of(66)));
    }
}
""")
            subprocess.run(["java", str(runner)], check=True)


if __name__ == "__main__":
    unittest.main()
