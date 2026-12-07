"""Do not present first-run preparation as a countdown to a process restart."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
JAVA = Path('chrome/android/java/src/org/chromium/chrome/browser/firstrun/RawSSetupFirstRunFragment.java')
XML = Path('chrome/android/java/res/values/raws_welcome_palette.xml')

def once(source, before, after):
    if source.count(before) != 1:
        raise ValueError(f'Unexpected Welcome source anchor: {before!r}')
    return source.replace(before, after, 1)

def transform(java):
    java = once(java, '        beginCountdown();', '        beginSetup();')
    java = once(java, '    private void beginCountdown() {', '    private void beginSetup() {')
    java = once(java, '''        // Restore the previous countdown; only the actual restart uses Restarting.
        if (!ValueAnimator.areAnimatorsEnabled()) {
            finishSetup();
            return;
        }
        mRenderedButtonText = 0;''', '''        showSetupHandoffLabel(R.string.raws_setup_opening_browser);
        finishSetup();
    }

    private void showSetupHandoffLabel(int label) {
        Button start = mStart;
        if (start == null) return;
        mRenderedButtonText = 0;
        start.setText(label);
        start.setContentDescription(getString(label));
    }

    private void beginRestartCountdown(Button start) {
        mRenderedButtonText = 0;''')
    java = once(java, '    private static final int COUNTDOWN_STEPS = 5;',
                '    private static final int COUNTDOWN_STEPS = 2;')
    java = once(java, '    private static final long COUNTDOWN_STEP_MS = 300;',
                '    private static final long COUNTDOWN_STEP_MS = 1000;')
    java = once(java, '''            String label = getString(restartNeeded() ? R.string.raws_setup_restarting
                                                    : R.string.raws_setup_starting,
                    remainingCountdownSteps(elapsed));''', '''            String label = getString(R.string.raws_setup_restarting,
                    remainingCountdownSteps(elapsed));''')
    java = once(java, '''        mCountdownEnd = 0;
        finishSetup();
    }''', '''        mCountdownEnd = 0;
        showSetupHandoffLabel(R.string.raws_setup_relaunching_browser);
        finishSetup(/* restartCountdownCompleted= */ true);
    }''')
    java = once(java, '''    // The existing legal acceptance and pending-intent launch stay in FirstRunActivity.''', '''    private void finishSetup() {
        finishSetup(/* restartCountdownCompleted= */ false);
    }

    // The existing legal acceptance and pending-intent launch stay in FirstRunActivity.''')
    java = once(java, '''    @android.annotation.SuppressLint("ApplySharedPref")
    private void finishSetup() {''', '''    @android.annotation.SuppressLint("ApplySharedPref")
    private void finishSetup(boolean restartCountdownCompleted) {''')
    java = once(java, '''        if (mWelcomeUblockPreapproval && !finishBundledUblockChoice(profile)) return;
        if (RawSDarkPages''', '''        // This wait may take several seconds. Never leave a countdown on screen during it.
        if (!restartCountdownCompleted) {
            showSetupHandoffLabel(R.string.raws_setup_opening_browser);
        }
        if (mWelcomeUblockPreapproval && !finishBundledUblockChoice(profile)) return;
        Button start = mStart;
        if (!restartCountdownCompleted && restartNeeded() && start != null
                && ValueAnimator.areAnimatorsEnabled()) {
            beginRestartCountdown(start);
            return;
        }
        if (restartNeeded()) showSetupHandoffLabel(R.string.raws_setup_relaunching_browser);
        if (RawSDarkPages''')
    return java

def stage(root):
    java, xml = root / JAVA, root / XML
    if java.is_symlink() or xml.is_symlink():
        raise ValueError('Unexpected Welcome source symlink')
    output = transform(java.read_text())
    strings = once(xml.read_text(), '</resources>',
        '    <string name="raws_setup_opening_browser">Starting…</string>\n'
        '    <string name="raws_setup_relaunching_browser">Restarting…</string>\n</resources>')
    ET.fromstring(strings)
    java.write_text(output)
    xml.write_text(strings)

if __name__ == '__main__':
    stage(Path(sys.argv[1]))
