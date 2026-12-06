"""Restore legacy Welcome countdown wording; annotate only enabled changes that restart."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

JAVA = Path('chrome/android/java/src/org/chromium/chrome/browser/firstrun/RawSSetupFirstRunFragment.java')
RES = Path('chrome/android/java/res/values/raws_welcome_palette.xml')

def once(text, before, after):
    if text.count(before) != 1:
        raise ValueError('Unexpected Welcome countdown anchor: ' + before)
    return text.replace(before, after, 1)

def transform(java):
    java = once(java, """        // Ordinary setup already uses the browser-launch fade. Only a genuine
        // blur restart needs the existing countdown and restart feedback.
        if (!restartNeeded() || !ValueAnimator.areAnimatorsEnabled()) {""",
        """        // Restore the previous countdown; only the actual restart uses Restarting.
        if (!ValueAnimator.areAnimatorsEnabled()) {""")
    java = once(java, '        var copy = new android.text.SpannableString(title + "\\n" + selected);',
        '''        boolean showRestartHint = restartNeeded() && blurIndex(mStagedBlur) > 0;
        String hint = showRestartHint ? getString(R.string.raws_setup_needs_restart) : "";
        String choiceLabel = title + "\\n" + selected;
        var copy = new android.text.SpannableString(
                showRestartHint ? choiceLabel + "\\n" + hint : choiceLabel);''')
    java = once(java, '''        blur.setText(copy);
        blur.setContentDescription(getString(R.string.raws_setup_blur_value, selected));''',
        '''        if (showRestartHint) {
            int hintStart = choiceLabel.length() + 1;
            copy.setSpan(new android.text.style.RelativeSizeSpan(0.82f),
                    hintStart, copy.length(), android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
            copy.setSpan(new android.text.style.ForegroundColorSpan(welcomeColor(SECONDARY)),
                    hintStart, copy.length(), android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        }
        blur.setText(copy);
        String description = getString(R.string.raws_setup_blur_value, selected);
        blur.setContentDescription(showRestartHint ? description + ". " + hint : description);''')
    return java

def stage(root):
    java, res = root / JAVA, root / RES
    if java.is_symlink() or res.is_symlink():
        raise ValueError('Unexpected symlink')
    newjava = transform(java.read_text())
    newres = once(res.read_text(), '</resources>',
        '    <string name="raws_setup_needs_restart">Needs restart</string>\n</resources>')
    ET.fromstring(newres)
    java.write_text(newjava)
    res.write_text(newres)
    print('SANDIUM_WELCOME_COUNTDOWN_HINT_STAGED', flush=True)

if __name__ == '__main__':
    stage(Path(sys.argv[1]))
