"""Verify the exact effective AppMenu source and isolate the Sandium-only branch."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from test_sandium_frosted_blur_steps import KIT, module

ROOT = KIT.parents[2]
STAGE = module("next_no_pause/stage_menu_skip_overwritten_geometry.py")
COMPACT = module("stage_compact_sheet_dismiss.py")


class MenuGeometryTest(unittest.TestCase):
    def exact_source(self):
        recipe = json.loads((ROOT / "raws-adblock/production-restore-recipe.json").read_text())
        commit = recipe["files"][str(STAGE.TARGET)]["after_sha256"]
        raw = (ROOT / "raws-adblock/production-postimages" / commit).read_bytes()
        self.assertEqual(sha256(raw).hexdigest(), commit)
        return COMPACT.host(raw.decode("utf-8"))

    def test_exact_effective_menu_and_owned_scope(self):
        source = self.exact_source()
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            menu = root / STAGE.TARGET
            menu.parent.mkdir(parents=True)
            menu.write_text(source)
            STAGE.stage(root)
            changed = menu.read_text()
            with self.assertRaisesRegex(ValueError, "preimage"):
                STAGE.stage(root)
        marker = "        // SANDIUM_PAGED_MENU_V1"
        start = changed.index(marker)
        legacy_start = changed.index("        } else {\n            int popupHeight =",
                                     start)
        common_end = "        popup.setContentView(contentView);"
        end = changed.index(common_end, legacy_start)
        sandium, legacy = changed[start:legacy_start], changed[legacy_start:end]
        self.assertIn("calculateMenuHeight(/* measureItems= */ false);", sandium)
        self.assertNotIn("getPopupPosition(", sandium)
        self.assertIn("new int[] {x, visibleDisplayFrame.bottom - inset - height}", sandium)
        self.assertIn("int popupHeight = calculateMenuHeight();", legacy)
        self.assertIn("popup.setHeight(popupHeight);", legacy)
        self.assertIn("getPopupPosition(", legacy)
        original_begin = source.index("        int popupHeight = calculateMenuHeight();")
        original_end = source.index(marker)
        reverted_legacy = "\n".join(line[4:] for line in legacy.splitlines()[1:-1])
        self.assertEqual(source[original_begin:original_end].strip(),
                         reverted_legacy.replace("popupPosition =", "int[] popupPosition =", 1).strip())
        self.assertEqual(source[:original_begin], changed[:changed.index("        int[] popupPosition;")])
        self.assertEqual(source.split(common_end)[1].split("    private int calculateMenuHeight()")[0],
                         changed.split(common_end)[1].split("    private int calculateMenuHeight()")[0])

    def test_diagnostics_happen_before_early_return_and_native_still_measures(self):
        revised = STAGE.transform(self.exact_source())
        body = revised.split("    private int calculateMenuHeight() {", 1)[1]
        order = (
            "return calculateMenuHeight(/* measureItems= */ true);",
            "sExceptionReporter.onResult",
            "if (!measureItems) return 0;",
            "new int[itemCount]",
            "mInitialSizingHelper.getInitialHeightForView(i)",
        )
        self.assertEqual([body.index(x) for x in order], sorted(body.index(x) for x in order))
        self.assertIn("mHeightAnimator = ValueAnimator.ofInt(mainPopup.getHeight(), calculateMenuHeight());",
                      revised)


if __name__ == "__main__":
    unittest.main()
