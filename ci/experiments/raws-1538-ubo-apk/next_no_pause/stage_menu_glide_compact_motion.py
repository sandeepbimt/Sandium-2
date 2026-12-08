"""Opt-in timing-only experiment for the native Menu and Glide Up."""
from hashlib import sha256
from pathlib import Path
import sys

MENU = Path("chrome/browser/ui/android/appmenu/internal/java/src/org/chromium/chrome/browser/ui/appmenu/SandiumPagedMenu.java")
GLIDE = Path("chrome/browser/ui/android/toolbar/java/src/org/chromium/chrome/browser/toolbar/top/ToolbarPhone.java")
PINS = {
    MENU: ("c3b2873636ea217d1115ca2f7b608dadba80fb0c3f480026a3ff5c60a74c701b",
           "5556514268eaca142bfbfbf4ce22ea03b93b576fd848117d85e9e78e3be4dcd7"),
    GLIDE: ("3f98a60a0221776023dda23670121d0771e5ca74b2a1909fe6aae5ae57b86f64",
            "0db2d8ea8ec36e83861469cb13bb70fdffad91addb9df06f0346f401af2316e2"),
}
MENU_EDITS = (
    ("PANEL_ENTER_MS = 350;", "PANEL_ENTER_MS = 240;"),
    ("PANEL_EXIT_MS = 250;", "PANEL_EXIT_MS = 190;"),
)
GLIDE_EDITS = (
    ("float distance = rawSDp(12);", "float distance = rawSDp(8);"),
    ("(close ? 145 : 195) * Math.min(1f, remaining)", "(close ? 120 : 150) * Math.min(1f, remaining)"),
    ("row.setTranslationY(below ? -rawSDp(12) : rawSDp(12));",
     "row.setTranslationY(below ? -rawSDp(8) : rawSDp(8));"),
)


def require(source, expressions):
    for expression in expressions:
        if source.count(expression) != 1:
            raise ValueError("Unexpected motion anchor: " + expression)


def replace(source, edits):
    require(source, [old for old, _ in edits])
    for old, new in edits:
        source = source.replace(old, new, 1)
    return source


def transform_menu(source):
    require(source, (
        "animator.setDuration(remainingMotionMs(mPanelOffset, target,",
        "opening ? PANEL_ENTER_MS : PANEL_EXIT_MS",
        "if (!canAnimatePanel()) return;",
        "animator.addUpdateListener(current -> {\n            if (mPanelAnimator != current) return;",
    ))
    return replace(source, MENU_EDITS)


def transform_glide(source):
    start = "    private void settleRawSQuickActions(PopupWindow popup, boolean close) {"
    stop = "    private void toggleRawSQuickActions(ImageView anchor, ToolbarTabController controller) {"
    require(source, (start, stop))
    split = source.index(start)
    end = source.index(stop, split)
    settle = source[split:end]
    require(settle, (
        "row.animate().cancel();",
        "mRawSQuickActionsOpensBelow ? -distance : distance",
        "if (!ValueAnimator.areAnimatorsEnabled() || remaining < 0.01f)",
        "mRawSQuickActionsMotionGeneration == generation",
    ))
    require(source[end:], ("if (ValueAnimator.areAnimatorsEnabled()) {\n"
                           "            row.setTranslationY(below ? -rawSDp(12) : rawSDp(12));",))
    return (source[:split] + replace(settle, GLIDE_EDITS[:2])
            + replace(source[end:], GLIDE_EDITS[2:]))


def stage(root):
    outputs = []
    for rel, transform in ((MENU, transform_menu), (GLIDE, transform_glide)):
        target = Path(root) / rel
        if target.is_symlink() or not target.is_file():
            raise ValueError("Unexpected motion source file: " + str(rel))
        raw = target.read_bytes()
        pre, post = PINS[rel]
        if sha256(raw).hexdigest() != pre:
            raise ValueError("Unexpected motion preimage: " + str(rel))
        result = transform(raw.decode("utf-8")).encode("utf-8")
        if sha256(result).hexdigest() != post:
            raise ValueError("Unexpected motion postimage: " + str(rel))
        outputs.append((target, result))
    for path, raw in outputs:
        path.write_bytes(raw)


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
