import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PILL = ROOT / "ci/experiments/raws-1538-ubo-apk/next_no_pause/stage_pill_inline_preview_orientation.py"
SPEC = importlib.util.spec_from_file_location("stage_inline_preview", PILL)
stage = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(stage)


class PreviewOrientation(unittest.TestCase):
    def test_exact_hosts_and_recognized_preview_ancestors(self):
        harness = """
let document = {location:{hostname:'m.youtube.com'}};
const assert = require('node:assert/strict');
const regular = {closest: () => null, getRootNode: () => ({})};
const preview = {closest: seen => seen.includes('ytm-video-preview') ? {} : null};
const nested = {closest: () => null, getRootNode: () => ({host:preview})};
assert.equal(keepYouTubePreviewOrientation(regular), false);
assert.equal(keepYouTubePreviewOrientation(preview), true);
assert.equal(keepYouTubePreviewOrientation(nested), true);
document.location.hostname = 'www.youtube.com';
assert.equal(keepYouTubePreviewOrientation(preview), true);
document.location.hostname = 'm.youtube.com.example.test';
assert.equal(keepYouTubePreviewOrientation(preview), false);
document.location.hostname = 'example.test';
assert.equal(keepYouTubePreviewOrientation(preview), false);
"""
        subprocess.run(["node", "-e", stage.PREVIEW + harness], check=True)

    def test_stage_preserves_request_and_guards_only_requested_orientation(self):
        before = (
            'void ChromeRenderFrameObserver::InstallRawSFullscreenPill(\n'
            + stage.ORIENTATION + '\n  }\n'
            + stage.TARGET + "    await wanted.requestFullscreen({navigationUI:'hide'});\n"
            + stage.LOCK + "    }\n"
            + '    Promise.resolve(screen.orientation.lock(orientation)).catch(() => {});\n'
            + ')RAWSVIDEO"'
        )
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / stage.RENDERER
            target.parent.mkdir(parents=True)
            target.write_text(before)
            stage.stage(Path(d))
            after = target.read_text()
            self.assertIn(stage.LOCK_AFTER, after)
            self.assertEqual(after.count("await wanted.requestFullscreen("), 1)
            self.assertEqual(after.count("screen.orientation.lock(orientation)"), 1)
            with self.assertRaises(ValueError):
                stage.stage(Path(d))


if __name__ == "__main__":
    unittest.main()
