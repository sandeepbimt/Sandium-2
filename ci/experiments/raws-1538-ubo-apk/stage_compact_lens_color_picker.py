"""Compact Lens element-color chooser with bounded detection and manual override."""
from hashlib import sha256
from pathlib import Path
import xml.etree.ElementTree as ET

APP = "chrome/android/java/"
CHOOSER = APP + "src/org/chromium/chrome/browser/settings/RawSColorChooser.java"
JAVA_CTL = APP + "src/org/chromium/chrome/browser/settings/RawSElementColorController.java"
STRINGS = APP + "res/values/raws_lens_strings.xml"
SESSION = "chrome/browser/raws/raws_color_session.h"
SESSION_CC = "chrome/browser/raws/raws_color_session.cc"
MOJOM = "chrome/common/chrome_render_frame.mojom"
RENDER = "chrome/renderer/chrome_render_frame_observer.cc"
RENDER_H = "chrome/renderer/raws_color_renderer.h"
COLORS = "third_party/blink/renderer/core/dom/sandium_element_colors.cc"
PINS = {'chrome/android/java/res/values/raws_lens_strings.xml': ('86227376f2a30a2b2f1198588c171dd3a4ac738171956f1b3b8de195d278c26e',
                                                          '555f80218f62dea0411b43701da984f3fb9b2ac68922374b8e3b81bba7d86579'),
 'chrome/android/java/src/org/chromium/chrome/browser/settings/RawSColorChooser.java': ('6998974efba6873b8df5086b4fce4a8ec831ebf9c6b6cae582450ec3b6b699b6',
                                                                                        '1a7d366367eddaf1462f5d0f5b898946f8e187d710ddf6209e5f117af1dd24ed'),
 'chrome/android/java/src/org/chromium/chrome/browser/settings/RawSElementColorController.java': ('eb322effe6096066b500b599913d6914d4c80333192c198e4adb8014c3b8e646',
                                                                                                  'ddeafbea80a49bb3f76bb907e218503e5664bf22aa5379f3b245f8399beb0ba7')}


def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Unexpected Lens color anchor: " + repr(old[:115]))
    return s.replace(old, new, 1)


MODE = """    /** A suggested one-of-three choice. Changing it never changes the page. */
    private static final class ModePicker {
        private static final int OFF_WHITE = 0xf4f0e8;
        private static final int CHARCOAL = 0x41464e;
        private static final int[] ORDER = {2, 0, 1};
        private final Activity mActivity;
        private final TextView mState;
        private final TextView mValue;
        private final Button mChange;
        private final int mRgb;
        private int mProperty;
        private @Nullable AlertDialog mDropdown;

        ModePicker(Activity activity, LinearLayout body, int suggestion, boolean darkPage) {
            mActivity = activity;
            mProperty = suggestion;
            mRgb = darkPage ? OFF_WHITE : CHARCOAL;
            var row = new LinearLayout(activity);
            row.setGravity(Gravity.CENTER_VERTICAL);
            var summary = new LinearLayout(activity);
            summary.setOrientation(LinearLayout.VERTICAL);
            summary.setPaddingRelative(0, dp(activity, 5), dp(activity, 8), dp(activity, 5));
            mState = label(activity, R.string.raws_lens_color_detected);
            mState.setPadding(0, 0, 0, 0);
            mState.setTextSize(12);
            mValue = label(activity, labelFor(mProperty));
            mValue.setPadding(0, 0, 0, 0);
            mValue.setTextSize(16);
            mValue.setTextColor(activity.getColor(R.color.raws_shields_text));
            mValue.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
            mValue.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
            summary.addView(mState);
            summary.addView(mValue);
            row.addView(summary, new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
            mChange = button(activity, R.string.raws_lens_color_change, false, true);
            mChange.setOnClickListener(view -> showDropdown());
            row.addView(mChange);
            body.addView(row, new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        }

        private static int labelFor(int property) {
            return switch (property) {
                case 2 -> R.string.raws_shields_color_artwork;
                case 1 -> R.string.raws_shields_color_background;
                default -> R.string.raws_shields_color_text;
            };
        }

        private void showDropdown() {
            if (mDropdown != null || !mChange.isEnabled()
                    || mActivity.isFinishing() || mActivity.isDestroyed()) return;
            // Use the same Lens card, typography, row rhythm and selected tint as Secure DNS.
            var card = new LinearLayout(mActivity);
            card.setOrientation(LinearLayout.VERTICAL);
            int inset = dp(mActivity, 16);
            card.setPaddingRelative(inset, dp(mActivity, 8), inset, dp(mActivity, 4));
            card.setBackgroundResource(R.drawable.raws_frozen_shields_card);
            var title = label(mActivity, R.string.raws_lens_color_dropdown_title);
            title.setTextColor(mActivity.getColor(R.color.raws_shields_text));
            title.setTextSize(20);
            title.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
            title.setGravity(Gravity.CENTER_VERTICAL);
            title.setMinHeight(dp(mActivity, 48));
            title.setAccessibilityHeading(true);
            card.addView(title);
            var states = new int[][] {{android.R.attr.state_checked}, {}};
            var tint = new ColorStateList(states, new int[] {
                    RawsGlobalShieldSheet.pickerAccent(mActivity),
                    mActivity.getColor(R.color.raws_shields_secondary)});
            var menu = new AlertDialog.Builder(mActivity).setView(card).create();
            for (int property : ORDER) {
                RawsGlobalShieldSheet.addPickerDivider(card);
                var row = new RadioButton(mActivity);
                row.setText(labelFor(property));
                row.setTextColor(mActivity.getColor(R.color.raws_shields_text));
                row.setTextSize(16);
                row.setMinHeight(dp(mActivity, 48));
                row.setButtonTintList(tint);
                row.setChecked(property == mProperty);
                row.setOnClickListener(view -> {
                    if (mDropdown != menu || !mChange.isEnabled()) return;
                    mProperty = property;
                    mState.setText(R.string.raws_lens_color_selected);
                    mValue.setText(labelFor(property));
                    closeMenu();
                });
                card.addView(row, new LinearLayout.LayoutParams(
                        ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
            }
            mDropdown = menu;
            menu.setOnDismissListener(ignored -> {
                if (mDropdown == menu) mDropdown = null;
            });
            menu.setCanceledOnTouchOutside(true);
            menu.show();
            var window = menu.getWindow();
            if (window != null) {
                window.setBackgroundDrawable(new ColorDrawable(Color.TRANSPARENT));
                window.setGravity(Gravity.BOTTOM);
            }
        }

        int property() { return mProperty; }
        int rgb() { return mRgb; }

        void closeMenu() {
            var dropdown = mDropdown;
            mDropdown = null;
            if (dropdown != null) dropdown.dismiss();
        }

        void setEnabled(boolean enabled) {
            mChange.setEnabled(enabled);
            if (!enabled) closeMenu();
        }
    }

"""


def chooser(s):
    s = once(s, """    public static Handle show(Activity activity, boolean artwork, Actions callbacks) {
        return show(activity, artwork, false, callbacks);
    }

    public static Handle show(Activity activity, boolean artwork, boolean editorAtTop,
            Actions callbacks) {""", """    public static Handle show(Activity activity, int suggestedProperty, boolean darkPage,
            boolean editorAtTop, Actions callbacks) {""")
    s = once(s, """        body.addView(title);
        RawsGlobalShieldSheet.addPickerDivider(body);
        var choices = new ModePicker(activity, body, artwork);""",
             """        var header = new LinearLayout(activity);
        header.setGravity(Gravity.CENTER_VERTICAL);
        header.addView(title, new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
        Button pickAgain = button(activity, 0, false, true);
        pickAgain.setText("\\u2316");
        pickAgain.setTextSize(23);
        pickAgain.setContentDescription(activity.getString(R.string.raws_lens_pick_color_again));
        header.addView(pickAgain, new LinearLayout.LayoutParams(dp(activity, 48), dp(activity, 48)));
        Button cancel = button(activity, 0, false, true);
        cancel.setText("\\u00d7");
        cancel.setTextSize(23);
        cancel.setContentDescription(activity.getString(android.R.string.cancel));
        header.addView(cancel, new LinearLayout.LayoutParams(dp(activity, 48), dp(activity, 48)));
        body.addView(header);
        RawsGlobalShieldSheet.addPickerDivider(body);
        var choices = new ModePicker(activity, body, suggestedProperty, darkPage);""")
    s = once(s, """        Button pickAgain = button(activity, 0, false, false);
        pickAgain.setText(R.string.raws_lens_pick_color_again);
        actions.addView(pickAgain, weightedAction(activity));
        actions.addView(preview, weightedAction(activity));
        actions.addView(save, weightedAction(activity));
        body.addView(actions);
        Button reset = button(activity, R.string.raws_shields_color_reset, false, false);
        var resetParams = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        resetParams.bottomMargin = dp(activity, 8);
        body.addView(reset, resetParams);
        RawsGlobalShieldSheet.addPickerDivider(body);
        Button cancel = button(activity, android.R.string.cancel, false, true);
        var cancelParams = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        cancelParams.gravity = Gravity.END;
        body.addView(cancel, cancelParams);""",
             """        Button reset = button(activity, R.string.raws_lens_color_reset_short, false, true);
        actions.addView(reset, weightedAction(activity));
        actions.addView(preview, weightedAction(activity));
        actions.addView(save, weightedAction(activity));
        body.addView(actions);""")
    a = s.index('    /** All three native modes')
    b = s.index('    public static final class Handle', a)
    s = s[:a] + MODE + s[b:]
    if s.count("            dismissClearConfirmation();\n") != 2:
        raise ValueError("Unexpected chooser dismissal paths")
    return s.replace("            dismissClearConfirmation();\n",
                     "            dismissClearConfirmation();\n            mChoices.closeMenu();\n")


def java_controller(s):
    s = once(s, """                boolean image = "image".equals(result) || "image-top".equals(result);
                boolean surface = "surface".equals(result) || "surface-top".equals(result);
                if (!image && !surface) {
                    finish();
                    return;
                }
                mChooser = RawSColorChooser.show(mActivity, image, result.endsWith("-top"), this);""",
             """                int selection = decodePickerSelection(result);
                if (selection < 0) {
                    finish();
                    return;
                }
                mChooser = RawSColorChooser.show(mActivity, selection & 3,
                        (selection & 4) != 0, (selection & 8) != 0, this);""")
    start = "    public static boolean canStart(Tab tab) {"
    return once(s, start, """    // The renderer passes a suggestion and appearance, not page text or a
    // selector. Accept only the full native tokens; stale/cancel closes as before.
    static int decodePickerSelection(String result) {
        boolean top = result.endsWith("-top");
        String kind = top ? result.substring(0, result.length() - 4) : result;
        boolean dark = kind.endsWith("-dark");
        int end = kind.length() - (dark ? 5 : 6);
        if (end <= 0 || (!dark && !kind.endsWith("-light"))) return -1;
        int property = switch (kind.substring(0, end)) {
            case "text" -> 0;
            case "background" -> 1;
            case "artwork" -> 2;
            default -> -1;
        };
        return property < 0 ? -1 : property | (dark ? 4 : 0) | (top ? 8 : 0);
    }

""" + start)


def strings(s):
    result = once(s, "</resources>", """    <string name="raws_lens_color_detected">Detected</string>
    <string name="raws_lens_color_selected">Selected</string>
    <string name="raws_lens_color_change">Change</string>
    <string name="raws_lens_color_dropdown_title">What to correct</string>
    <string name="raws_lens_color_reset_short">Reset</string>
</resources>""")
    ET.fromstring(result)
    return result


TRANSFORMS = {CHOOSER: chooser, JAVA_CTL: java_controller, STRINGS: strings}


def stage(src):
    edits = []
    for name, transform in TRANSFORMS.items():
        p = Path(src) / name
        if p.is_symlink() or not p.is_file():
            raise ValueError("Invalid compact picker staging input: " + name)
        before, after = PINS[name]
        raw = p.read_bytes()
        if sha256(raw).hexdigest() != before:
            raise ValueError("Wrong #1671 compact chooser preimage: " + name)
        result = transform(raw.decode("utf-8")).encode("utf-8")
        if sha256(result).hexdigest() != after:
            raise ValueError("Wrong reviewed compact chooser postimage: " + name)
        edits.append((p, result))
    for p, result in edits:
        p.write_bytes(result)
