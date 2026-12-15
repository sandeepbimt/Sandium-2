"""Share one gentle system pulse; keep the chevron tooltip out of the hold."""
from pathlib import Path
import sys

JAVA = Path('chrome/android/java/src/org/chromium/chrome/browser')
ACTIVITY = JAVA / 'ChromeTabbedActivity.java'
DRAWER = JAVA / 'SandiumFrostedTabsDrawer.java'

def one(text, before, after):
    if text.count(before) != 1:
        raise ValueError(f'Unexpected navigation haptics anchor: {before!r}')
    return text.replace(before, after, 1)

def activity(s):
    s = one(s, '        private long mHoldDownTime;', '''        private long mHoldDownTime;
        private @Nullable View mQuietTooltipButton;
        private @Nullable CharSequence mQuietTooltipText;

        private void suppressHoldTooltip(View button) {
            CharSequence tooltip = button.getTooltipText();
            if (tooltip == null) return;
            mQuietTooltipButton = button;
            mQuietTooltipText = tooltip;
            button.setTooltipText(null);
        }

        private void restoreHoldTooltip() {
            var button = mQuietTooltipButton;
            mQuietTooltipButton = null;
            if (button != null && button.getTooltipText() == null) {
                button.setTooltipText(mQuietTooltipText);
            }
            mQuietTooltipText = null;
        }''')
    s = one(s, '                mHoldButton = button;','''                // Before Android dispatches DOWN, remove its separate tooltip long-press.
                suppressHoldTooltip(button);
                mHoldButton = button;''')
    s = one(s, '''                cancel.recycle();
            }
            reset();
            button.performHapticFeedback(android.view.HapticFeedbackConstants.LONG_PRESS);''', '''                cancel.recycle();
                restoreHoldTooltip();
            }
            reset();
            SandiumFrostedTabsDrawer.performSubtleNavigationHaptic(button);''')
    s = one(s, '''            swipe.begin(event);
            return true;
        }
        return super.dispatchTouchEvent(event);
    }''', '''            swipe.restoreHoldTooltip();
            swipe.begin(event);
            return true;
        }
        try {
            return super.dispatchTouchEvent(event);
        } finally {
            if (action == android.view.MotionEvent.ACTION_UP
                    || action == android.view.MotionEvent.ACTION_CANCEL) {
                swipe.restoreHoldTooltip();
            }
        }
    }''')
    return one(s, '''        void cancel() {
            boolean preview = mPreview;''', '''        void cancel() {
            restoreHoldTooltip();
            boolean preview = mPreview;''')

def drawer(s):
    s = one(s, 'if (root != null && !mOpen) foldHaptic(root);',
               'if (root != null && !mOpen) performSubtleNavigationHaptic(root);')
    return one(s, '''    private void foldHaptic(View view) {
        view.performHapticFeedback(
                Build.VERSION.SDK_INT >= Build.VERSION_CODES.R
                        ? HapticFeedbackConstants.GESTURE_END
                        : HapticFeedbackConstants.KEYBOARD_TAP);
    }''', '''    static void performSubtleNavigationHaptic(View view) {
        // One system gesture-end pulse, matching the pre-1797 drawer effect.
        // Respect Android touch feedback settings; never add a second pulse.
        view.performHapticFeedback(
                Build.VERSION.SDK_INT >= Build.VERSION_CODES.R
                        ? HapticFeedbackConstants.GESTURE_END
                        : HapticFeedbackConstants.KEYBOARD_TAP);
    }''')

def stage(root):
    updates = {}
    for rel, transform in ((ACTIVITY, activity), (DRAWER, drawer)):
        path = root / rel
        updates[path] = transform(path.read_text(encoding='utf-8'))
    for path, content in updates.items():
        path.write_text(content, encoding='utf-8')
    print('SANDIUM_SUBTLE_NAVIGATION_HAPTICS_STAGED', flush=True)

if __name__ == '__main__':
    stage(Path(sys.argv[1]))
