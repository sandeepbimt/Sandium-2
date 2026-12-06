"""Match the bundled Ad blocker Welcome row to Night mode on build #1692."""
import argparse
import hashlib
from pathlib import Path

APP = "chrome/android/java/src/org/chromium/chrome/browser/"
WELCOME = APP + "firstrun/RawSSetupFirstRunFragment.java"
LENS = APP + "settings/RawsGlobalShieldSheet.java"
WELCOME_BEFORE = "7a193a3c1bf8687e4faaf4b2cb4045f63544ef5edc57353151ecbaacd93da9fc"

def single(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Expected one reviewed block: {old[:80]}")
    return text.replace(old, new, 1)

def style_welcome(text):
    if hashlib.sha256(text.encode()).hexdigest() != WELCOME_BEFORE:
        raise ValueError("Welcome must be the exact #1692 bundled source postimage")
    text = single(text, """        var row = new LinearLayout(requireContext());
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setPaddingRelative(dp(8), 0, dp(5), 0);
        row.setMinimumHeight(dp(48));
        addWelcomeIcon(row, R.drawable.raws_setup_icon_ubo, 17);
        group.addView(row, welcomeRowSize(0f));""", """        var row = newWelcomeSwitchRow();
        addWelcomeIcon(row, R.drawable.raws_setup_icon_ubo, 17);
        // Fill the available tile height; the optional status still wraps below.
        group.addView(row, welcomeRowSize(1f));""")
    text = single(text, """        var control = new com.google.android.material.materialswitch.MaterialSwitch(requireContext());
        control.setShowText(false);
        var context = requireContext();
        control.setThumbTintList(context.getColorStateList(R.color.raws_sandium_switch_thumb));
        control.setTrackTintList(context.getColorStateList(R.color.raws_sandium_switch_track));
        row.addView(control, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, dp(48)));""", """        var control = newWelcomeSwitch();
        row.addView(control);""")
    text = single(text, """    private Switch addSwitch(LinearLayout parent, int name, int summary, boolean checked,
            boolean enabled, java.util.function.Consumer<Boolean> listener) {
        LinearLayout row = new LinearLayout(requireContext());
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setPaddingRelative(dp(8), dp(3), dp(8), dp(3));
        row.setMinimumHeight(dp(48));
""", """    private LinearLayout newWelcomeSwitchRow() {
        LinearLayout row = new LinearLayout(requireContext());
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setPaddingRelative(dp(8), dp(3), dp(8), dp(3));
        row.setMinimumHeight(dp(48));
        return row;
    }

    private Switch addSwitch(LinearLayout parent, int name, int summary, boolean checked,
            boolean enabled, java.util.function.Consumer<Boolean> listener) {
        LinearLayout row = newWelcomeSwitchRow();
""")
    start = text.index("        Switch toggle = new Switch(requireContext());")
    last = text.index("        toggle.setOnCheckedChangeListener((view, on) -> listener.accept(on));", start)
    original = text[start:last]
    create = original.replace("""        toggle.setContentDescription(getString(name));
        toggle.setChecked(checked);
        toggle.setEnabled(enabled);
""", "", 1)
    text = single(text, original, """        Switch toggle = newWelcomeSwitch();
        toggle.setContentDescription(getString(name));
        toggle.setChecked(checked);
        toggle.setEnabled(enabled);
""")
    return single(text, "    private Switch addSwitch(", "    private Switch newWelcomeSwitch() {\n" + create + "        return toggle;\n    }\n\n    private Switch addSwitch(")

def generalize_control(text):
    text = single(text, "        private final SwitchCompat mSwitch;",
                       "        private final android.widget.CompoundButton mSwitch;")
    return single(text, "public UblockToggle(Profile profile, SwitchCompat control, TextView status,",
                        "public UblockToggle(Profile profile, android.widget.CompoundButton control, TextView status,")

def align_lens_status(text):
    # Mirror the title's actual start drawable width and drawable gap. Using
    # relative padding keeps the label column aligned in both LTR and RTL.
    start = text.index("    private void configureBundledUblockToggle() {")
    end = text.index("        var control = new com.google.android.material.materialswitch.MaterialSwitch(context);", start)
    row = text[start:end]
    row = single(row, "        labels.addView(status);", """        var startIcon = title.getCompoundDrawablesRelative()[0];
        int textInset = title.getPaddingStart()
                + (startIcon == null ? 0 : startIcon.getBounds().width()
                        + title.getCompoundDrawablePadding());
        status.setPaddingRelative(textInset, status.getPaddingTop(),
                status.getPaddingEnd(), status.getPaddingBottom());
        labels.addView(status);""")
    return text[:start] + row + text[end:]

def stage(root):
    welcome = root / WELCOME
    lens = root / LENS
    welcome_new = style_welcome(welcome.read_text())
    lens_new = align_lens_status(generalize_control(lens.read_text()))
    welcome.write_text(welcome_new)
    lens.write_text(lens_new)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    stage(parser.parse_args().source)
