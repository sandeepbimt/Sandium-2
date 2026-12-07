"""Keep the phone's Find results strip below the Find toolbar."""
from pathlib import Path
import sys

FIND = 'chrome/android/java/src/org/chromium/chrome/browser/findinpage/FindToolbar.java'
ANCHOR = '    private void setResultsBarVisibility(boolean visibility) {\n'
OPEN = '                mResultBar.setLayoutParams(lp);\n            }\n        } else if (!visibility) {\n'
METHOD = """    @Override
    protected void onLayout(boolean changed, int left, int top, int right, int bottom) {
        super.onLayout(changed, left, top, right, bottom);
        positionPhoneFindResultBar();
    }

    private void positionPhoneFindResultBar() {
        FindResultBar resultBar = mResultBar;
        if (!(this instanceof FindToolbarPhone)
                || resultBar == null
                || getVisibility() != VISIBLE
                || !isLaidOut()
                || !(resultBar.getParent() instanceof FrameLayout parent)
                || !parent.isLaidOut()) {
            return;
        }
        // The end-aligned strip consumes touch even without any matches.
        // With bottom browser controls, webpage content may extend behind this
        // top toolbar. Keep both the drawing and touch area below its true bounds.
        var lp = (FrameLayout.LayoutParams) resultBar.getLayoutParams();
        var location = new int[2];
        getLocationInWindow(location);
        int toolbarBottomInWindow = location[1] + getHeight();
        parent.getLocationInWindow(location);
        int overlap = toolbarBottomInWindow - location[1] - parent.getPaddingTop();
        int existingSidePanelInset =
                AndroidSidePanelEnabledFn.isEnabled()
                        ? (mAnchorView != null
                                ? mAnchorView.getBottom()
                                : mBrowserControlsStateProvider.getContentOffset())
                        : 0;
        int topMargin = Math.max(existingSidePanelInset, overlap);
        if (lp.topMargin != topMargin) {
            lp.topMargin = topMargin;
            resultBar.setLayoutParams(lp);
        }
    }

"""


def stage(src: Path) -> None:
    target = src / FIND
    if target.is_symlink() or not target.is_file():
        raise ValueError('Find toolbar source missing or not a regular file')
    old = target.read_text()
    if old.count(ANCHOR) != 1 or old.count(OPEN) != 1 or 'positionPhoneFindResultBar' in old:
        raise ValueError('Unexpected Find toolbar staging preimage')
    new = old.replace(ANCHOR, METHOD + ANCHOR, 1)
    new = new.replace(OPEN, OPEN.replace('        } else', '            post(this::positionPhoneFindResultBar);\n        } else'), 1)
    target.write_text(new)


if __name__ == '__main__':
    stage(Path(sys.argv[1]))
