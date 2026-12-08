"""Check exact Frosted source and the Java callback lifecycle using host stubs."""
from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from test_sandium_frosted_blur_steps import KIT, module

STAGE = module("next_no_pause/stage_frosted_runtime_contrast.py")


def assemble(root):
    target = STAGE.TARGET.as_posix()
    patch = (KIT / "sandium-combined-followup.patch").read_text()
    block = patch.split(f"diff --git a/{target} b/{target}\n", 1)[1].split("\ndiff --git ", 1)[0]
    source = "".join(line[1:] for line in block.splitlines(keepends=True)
                     if line.startswith("+") and not line.startswith("+++"))
    drawer = root / STAGE.TARGET
    drawer.parent.mkdir(parents=True)
    drawer.write_text(source.rstrip("\n") + "\n")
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
    compact = module("next_no_pause/stage_frosted_compact_settle.py")
    drawer.write_bytes(compact.transform(effective.encode()))
    return drawer


class FrostedRuntimeContrastTest(unittest.TestCase):
    def test_exact_source_and_runtime_callback(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            drawer = assemble(root)
            old = drawer.read_text()
            updated = STAGE.transform(old)
            self.assertEqual(sha256(old.encode()).hexdigest(), STAGE.BEFORE)
            self.assertEqual(sha256(updated.encode()).hexdigest(), STAGE.AFTER)
            STAGE.stage(root)
            self.assertEqual(drawer.read_text(), updated)
            self.assertIn("private void releaseObservers() {\n        stopGlassSupportObservation();", updated)
            self.assertIn("if (!glass) stopGlassSupportObservation();", updated)
            self.assertIn("if (glass && mGlassWindow != null)", updated)
            self.assertEqual(updated.count("window.show();"), old.count("window.show();"))
            self.assertEqual(updated.count("setBackgroundBlurRadius(radius);"), 1)
            with self.assertRaisesRegex(ValueError, "preimage"):
                STAGE.stage(root)
            methods = updated[updated.index("    private void startGlassSupportObservation()"):
                              updated.index("    private void hostRoot(")]
            field = next(line.strip() for line in updated.splitlines()
                         if line.strip().endswith(" mGlassSupportListener;")
                         and line.strip().startswith("private "))
            probe = root / "Probe.java"
            probe.write_text("""import java.util.function.Consumer;
import java.util.concurrent.Executor;
class Probe {
    @java.lang.annotation.Target(java.lang.annotation.ElementType.TYPE_USE)
    @interface Nullable {}
    static class Build {
        static class VERSION { static int SDK_INT = 31; }
        static class VERSION_CODES { static final int S = 31; }
    }
    static class WindowManager {
        Consumer<Boolean> callback; int additions, removals;
        void addCrossWindowBlurEnabledListener(Executor e, Consumer<Boolean> c) {
            callback = c; additions++;
        }
        void removeCrossWindowBlurEnabledListener(Consumer<Boolean> c) {
            check(callback == c); callback = null; removals++;
        }
    }
    static class TabModel { boolean priv; boolean isIncognito() { return priv; } }
    final WindowManager wm = new WindowManager();
    final TabModel model = new TabModel();
    final class Activity {
        WindowManager getSystemService(Class<WindowManager> c) { return wm; }
        Executor getMainExecutor() { return Runnable::run; }
    }
    final Activity mActivity = new Activity();
    boolean mGlass = true, mGlassEnabled = true, secure;
    int mGlassSupportGeneration, draw, blur, dismissed;
    float mProgress = 1f;
""" + field + """
    TabModel currentModel() { return model; }
    boolean isSecure() { return secure; }
    void updateGlassAppearance() { draw++; }
    void setBlur(float p) { blur++; }
    void dismissNow() { dismissed++; stopGlassSupportObservation(); }
""" + methods + """
    static void check(boolean v) { if (!v) throw new AssertionError(); }
    public static void main(String[] args) {
        Probe p = new Probe();
        Build.VERSION.SDK_INT = 30;
        p.startGlassSupportObservation(); check(p.wm.additions == 0);
        Build.VERSION.SDK_INT = 31;
        p.mGlass = false; p.startGlassSupportObservation(); check(p.wm.additions == 0);
        p.mGlass = true; p.startGlassSupportObservation(); p.startGlassSupportObservation();
        check(p.wm.additions == 1);
        var first = p.wm.callback;
        first.accept(true); check(p.draw == 0);
        first.accept(false); check(!p.mGlassEnabled && p.draw == 1 && p.blur == 1);
        first.accept(true); check(p.mGlassEnabled && p.draw == 2 && p.blur == 2);
        p.stopGlassSupportObservation(); check(p.wm.removals == 1);
        first.accept(false); check(p.mGlassEnabled && p.draw == 2);
        p.startGlassSupportObservation();
        first.accept(false); check(p.mGlassEnabled && p.draw == 2);
        p.secure = true; p.wm.callback.accept(false);
        check(p.dismissed == 1 && p.wm.callback == null && p.wm.removals == 2);
        p.secure = false; p.model.priv = true;
        p.startGlassSupportObservation(); p.wm.callback.accept(true);
        check(p.dismissed == 2 && p.wm.callback == null);
    }
}
""")
            subprocess.run(["java", str(probe)], check=True)


if __name__ == "__main__":
    unittest.main()
