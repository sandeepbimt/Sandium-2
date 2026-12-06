"""Use a transparent resting Edit menu action with a bounded press/focus ripple."""
from pathlib import Path
import sys

MENU = Path('chrome/browser/ui/android/appmenu/internal/java/src/org/chromium/chrome/browser/ui/appmenu/SandiumPagedMenu.java')

BEFORE = '''        GradientDrawable surface = shape(mGroupColor, 18);
        surface.setStroke(dp(1), mGroupStrokeColor);
        GradientDrawable pressed = shape(mGroupStrokeColor, 18);
        pressed.setStroke(dp(1), mHeaderActionColor);
        android.graphics.drawable.StateListDrawable states =
                new android.graphics.drawable.StateListDrawable();
        states.addState(new int[] {android.R.attr.state_pressed}, pressed);
        GradientDrawable focused = shape(mGroupColor, 18);
        focused.setStroke(dp(1), mHeaderActionColor);
        states.addState(new int[] {android.R.attr.state_focused}, focused);
        states.addState(new int[] {}, surface);
        edit.setBackground(new android.graphics.drawable.InsetDrawable(states, 0, dp(6), 0, dp(6)));'''
AFTER = '''        var ink = android.content.res.ColorStateList.valueOf(
                (mHeaderActionColor & 0x00ffffff) | 0x26000000);
        var mask = shape(android.graphics.Color.WHITE, 18);
        var ripple = new android.graphics.drawable.RippleDrawable(ink, null, mask);
        edit.setBackground(new android.graphics.drawable.InsetDrawable(ripple, 0, dp(6), 0, dp(6)));'''

def transform(text):
    if text.count(BEFORE) != 1:
        raise ValueError('Unexpected Edit menu background')
    return text.replace(BEFORE, AFTER, 1)

if __name__ == '__main__':
    path = Path(sys.argv[1]) / MENU
    if path.is_symlink():
        raise ValueError('Unexpected Edit menu symlink')
    path.write_text(transform(path.read_text()))
    print('SANDIUM_FLAT_EDIT_MENU_STAGED', flush=True)
