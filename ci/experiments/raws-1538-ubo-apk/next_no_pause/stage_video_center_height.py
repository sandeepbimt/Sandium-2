"""Keep the fullscreen playback toggle in the central rectangle."""
from pathlib import Path
import sys

SOURCE = ('chrome/android/java/src/org/chromium/chrome/browser/sandium/video/'
          'SandiumVideoGestureState.java')

BEFORE = """        } else if (singleTap && zone == 0) {
            result = new Result(Kind.CENTER_TAP, 0, true);
            forgetTap();
"""
AFTER = """        } else if (singleTap && zone == 0) {
            // The top and bottom of the center column should only show controls.
            // Use the original down point, as for the left/right tap zones.
            boolean middleHeight = mY >= mHeight / 3f && mY <= mHeight * 2f / 3f;
            result = new Result(middleHeight ? Kind.CENTER_TAP : Kind.TAP, 0, true);
            forgetTap();
"""


def transform(source):
    if (source.count(BEFORE) != 1 or 'float mX, mY, mWidth, mHeight;' not in source
            or source.count('mHeight = height;') != 1
            or 'middleHeight ? Kind.CENTER_TAP' in source):
        raise ValueError('Unexpected fullscreen tap preimage')
    return source.replace(BEFORE, AFTER, 1)


def stage(root):
    path = Path(root) / SOURCE
    if path.is_symlink() or not path.is_file():
        raise ValueError('Fullscreen gesture state source missing')
    path.write_text(transform(path.read_text()))


if __name__ == '__main__':
    stage(Path(sys.argv[1]))
