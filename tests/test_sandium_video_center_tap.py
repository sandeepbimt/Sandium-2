"""Recreate the exact experiment Java preimages and exercise fullscreen gesture policy."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / "ci/experiments/raws-1538-ubo-apk"
sys.path[:0] = [str(KIT / "next_no_pause"), str(KIT)]
import stage_fullscreen_sound as sound
import stage_fullscreen_live_levels as levels
import stage_video_center_tap as center
import stage_video_seek_sensitivity as sense


def assemble(out):
    manifests = [
        json.loads((KIT / (name + ".json")).read_text())
        for name in ("next-ui-pins", "phone-ui-followups")
    ]
    for name, pins in manifests[0]["paths"].items():
        if name.endswith(tuple(sense.PINS)):
            path = out / name
            path.parent.mkdir(parents=True, exist_ok=True)
            image = (ROOT / "raws-adblock/production-postimages" / pins["before"]).read_bytes()
            assert hashlib.sha256(image).hexdigest() == pins["before"]
            path.write_bytes(image)
    patches = [p["name"] for m in manifests for p in m["patches"]]
    patches += re.findall(r"\('(raws-[^']+\.patch)', '[0-9a-f]{64}'\)",
                          (KIT / "build.py").read_text())
    for name in patches:
        path = KIT / name
        if any(n in path.read_text() for n in sense.PINS):
            subprocess.run(["git", "apply", "--whitespace=error",
                            "--include=*/sandium/video/SandiumVideo*.java", str(path)],
                           cwd=out, check=True)
    for name, transform in ((sound.VIDEO, sound.java_adapter), (levels.ADAPTER, levels.adapter),
                            (levels.VIEW, levels.gesture_view)):
        path = out / name
        path.write_text(transform(path.read_text()))
    sense.stage(out)


class CenterTapTest(unittest.TestCase):
    def test_exact_preimages_and_gesture_policy(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            assemble(out)
            center.stage(out)
            source = out / center.DIR
            view = (source / center.VIEW).read_text()
            self.assertIn("case CENTER_TAP: mHost.togglePlayback();", view)
            self.assertIn("case TAP: performClick();", view)
            self.assertIn("mGeneration != mHost.generation()", view)
            probe = out / "Probe.java"
            probe_source = """class Probe {
    static final SandiumVideoGestureState g = new SandiumVideoGestureState(10, 24);
    static SandiumVideoGestureState.Result tap(int x, long time, boolean seekable) {
        if (!g.down(x, 300, 1200, 600, time)) throw new AssertionError("down");
        return g.up(x, 300, time + 30, seekable);
    }
    static void check(boolean result) { if (!result) throw new AssertionError(); }
    public static void main(String[] args) {
        var center = tap(600, 100, true);
        check(center.kind == CENTER_TAP && center.commit);
        check(tap(600, 200, false).kind == CENTER_TAP);
        check(tap(310, 500, false).kind == TAP);
        check(tap(900, 1000, true).kind == PENDING_TAP);
        var skip = tap(900, 1200, true);
        check(skip.kind == DOUBLE_TAP_SEEK && skip.delta == 10000 && skip.commit);
        check(tap(300, 1800, true).kind == PENDING_TAP);
        skip = tap(300, 2000, true);
        check(skip.kind == DOUBLE_TAP_SEEK && skip.delta == -10000);
        check(tap(300, 2400, true).kind == PENDING_TAP);
        check(tap(600, 2500, true).kind == CENTER_TAP);
        check(tap(300, 2600, true).kind == PENDING_TAP);
        check(g.down(600, 300, 1200, 600, 3000));
        check(g.up(600, 300, 3500, true).kind == NONE);
    }
}
"""
            probe_source = re.sub(r"(?<=kind == )([A-Z_]+)",
                                  r"SandiumVideoGestureState.Kind.\1", probe_source)
            state_source = re.sub(r"^package [^;]+;\n", "", (source / center.STATE).read_text(),
                                  flags=re.MULTILINE)
            probe.write_text(probe_source + state_source)
            subprocess.run(["java", str(probe)], check=True)
            with self.assertRaisesRegex(ValueError, "preimage"):
                center.stage(out)


if __name__ == "__main__":
    unittest.main()
