"""Public overlay anchors and an isolated staging/rejection fixture."""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from test_sandium_frosted_blur_steps import KIT, module

STAGE = module("next_no_pause/stage_menu_glide_compact_motion.py")
MENU = """
    private static final int PANEL_ENTER_MS = 350;
    private static final int PANEL_EXIT_MS = 250;
    private void startPanelMotion(View outgoing) {
        if (!canAnimatePanel()) return;
        animator.setDuration(remainingMotionMs(mPanelOffset, target,
                opening ? PANEL_ENTER_MS : PANEL_EXIT_MS));
        animator.addUpdateListener(current -> {
            if (mPanelAnimator != current) return;
        });
    }
"""
GLIDE = """
    private void settleRawSQuickActions(PopupWindow popup, boolean close) {
        row.animate().cancel();
        float distance = rawSDp(12);
        float targetY = close ? (mRawSQuickActionsOpensBelow ? -distance : distance) : 0f;
        if (!ValueAnimator.areAnimatorsEnabled() || remaining < 0.01f) {
            if (close) popup.dismiss();
            return;
        }
        long duration = Math.round((close ? 145 : 195) * Math.min(1f, remaining));
        // Real owner checks both generation and popup.
        if (mRawSQuickActionsMotionGeneration == generation) popup.dismiss();
    }
    private void toggleRawSQuickActions(ImageView anchor, ToolbarTabController controller) {
        if (ValueAnimator.areAnimatorsEnabled()) {
            row.setTranslationY(below ? -rawSDp(12) : rawSDp(12));
        }
        button.setOnClickListener(v -> runRawSShortcut(key, controller));
    }
"""


sys.path[:0] = [str(KIT), str(KIT / "next_no_pause"), str(KIT / "custom_toolbar")]


def assemble(out):
    r=KIT.parents[2]; k=KIT; s=STAGE; files=(s.MENU,s.GLIDE)
    def digest(path):return hashlib.sha256((out/path).read_bytes()).hexdigest()
    def patch(name):
     f=k/name;t=f.read_text()
     if not any(str(x) in t for x in files):return
     subprocess.run(['git','apply','--whitespace=error',*['--include='+str(x) for x in files],str(f)],cwd=out,check=True)
    for step in ('next-ui-pins','phone-ui-followups'):
     m=json.loads((k/(step+'.json')).read_text())
     for path in files:
      before=m['paths'][str(path)]['before']
      if step=='next-ui-pins':
       f=out/path;f.parent.mkdir(exist_ok=True,parents=True);f.write_bytes((r/'raws-adblock/production-postimages'/before).read_bytes());before=[before]
      assert digest(path) in before
     for p in m['patches']:patch(p['name'])
     for path in files:
      after=m['paths'][str(path)]['after']
      assert digest(path) in ([after] if isinstance(after,str) else after),(path,digest(path),after)
    build=(k/'build.py').read_text()
    ordered=build.split('# Exact, ordered successor patch set;',1)[1].split('    for filename, digest in (',1)[0]
    for name in re.findall(r"\('([^']+\.patch)',",ordered):patch(name)
    from organize_settings_and_menu import once
    from stage_menu_lens_boxes import adjust
    from stage_compact_sheet_dismiss import menu as compact
    from stage_menu_header_grey import recolor
    from stage_icon_colors import menu as color
    from stage_flat_menu_edit import transform as flat
    from stage_save_page_pdf import menu as pdf
    from stage_1627_live_ui import repaint
    from stage_native_home_hub_toolbar import toolbar as home, TOOLBAR_BEFORE
    from stage_home_tab_bar_continuity import toolbar as continuity, PREIMAGES
    from stage_native_home_hub_flat_owner import toolbar as flat_home, PREIMAGES as FLAT_PRE
    from stage_customize_toolbar import toolbar_text,catalog
    from stage_ui_interruptible_motion import PINS
    def change(path,f):
     a=out/path
     a.write_text(f(a.read_text()))
    def organize(text):
     a='    private Set<String> directoryAvailable() {\n        Set<String> available = editableKeys();\n'
     return once(text,a,a+'        available.removeAll(Set.of("back_menu_id", "forward_menu_id", "help_id",\n                "help_parent_menu_id", "home_menu_id", "homepage_menu_id"));\n')
    change(s.MENU,organize)
    change(s.GLIDE,repaint)
    assert digest(s.GLIDE)==TOOLBAR_BEFORE
    change(s.GLIDE,home)
    change(s.MENU,lambda t:adjust(t,(17,1,'0xFFF0F2F6','0xFF17191E','0xFFD5DBE4','0xFF393B43')))
    change(s.MENU,compact)
    assert digest(s.GLIDE)==PREIMAGES[str(s.GLIDE)]
    change(s.GLIDE,continuity)
    assert digest(s.GLIDE)==FLAT_PRE[str(s.GLIDE)]
    change(s.GLIDE,flat_home)
    assert digest(s.MENU)==PINS[str(s.MENU)]['before']
    patch('raws-ui-interruptible-motion.patch')
    assert digest(s.MENU)==PINS[str(s.MENU)]['after']
    change(s.MENU,recolor)
    comb=json.loads((k/'sandium-combined-followup.json').read_text())['paths'][str(s.MENU)]
    assert digest(s.MENU)==comb['before']
    patch('sandium-combined-followup.patch')
    assert digest(s.MENU)==comb['after']
    patch('menu-shortcut-labels.patch')
    for block in (json.loads((k/'sandium-next-visual-layers.json').read_text()),):
     match=next(x for x in block if x['path']==str(s.MENU)); assert digest(s.MENU)==match['after']
    change(s.MENU,color)
    change(s.MENU,flat)
    change(s.GLIDE,lambda t:toolbar_text(t,catalog()))
    change(s.MENU,pdf)


class MotionTest(unittest.TestCase):
    def test_full_exact_effective_source(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            assemble(root)
            old = {path: (root / path).read_text() for path in STAGE.PINS}
            STAGE.stage(root)
            for path, edits in ((STAGE.MENU, STAGE.MENU_EDITS), (STAGE.GLIDE, STAGE.GLIDE_EDITS)):
                revised = (root / path).read_text()
                for before, after in edits:
                    revised = revised.replace(after, before, 1)
                self.assertEqual(revised, old[path])
            with self.assertRaisesRegex(ValueError, "preimage"):
                STAGE.stage(root)


    def test_exact_repository_overlay_evidence(self):
        for path, evidence in (
            ("raws-ui-interruptible-motion.patch", STAGE.MENU_EDITS),
            ("raws-overlay-motion.patch", STAGE.GLIDE_EDITS[:2]),
            ("raws-video-ToolbarPhone-top-parity.patch", STAGE.GLIDE_EDITS[2:]),
        ):
            source = (KIT / path).read_text()
            for before, _ in evidence:
                self.assertIn(before, source)
        self.assertIn("+        animator.setDuration(remainingMotionMs(mPanelOffset, target,",
                      (KIT / "raws-main-menu-motion.patch").read_text())
        later = (KIT / "raws-menu-edit-vertical.patch").read_text()
        self.assertIn("-    private void slidePage(View oldPage, int direction)", later)

    def test_only_reviewed_literals_change_and_bad_peer_prevents_all_writes(self):
        for source, rewrite, edits in ((MENU, STAGE.transform_menu, STAGE.MENU_EDITS),
                                        (GLIDE, STAGE.transform_glide, STAGE.GLIDE_EDITS)):
            revised = rewrite(source)
            for before, after in edits:
                self.assertEqual(revised.count(after), 1)
                revised = revised.replace(after, before, 1)
            self.assertEqual(revised, source)
        with self.assertRaisesRegex(ValueError, "anchor"):
            STAGE.transform_glide(GLIDE.replace("mRawSQuickActionsMotionGeneration == generation", "true"))
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            assemble(root)
            menu, glide = root / STAGE.MENU, root / STAGE.GLIDE
            glide.write_text(glide.read_text() + "\n")
            before = menu.read_bytes()
            with self.assertRaisesRegex(ValueError, "preimage"):
                STAGE.stage(root)
            self.assertEqual(menu.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
