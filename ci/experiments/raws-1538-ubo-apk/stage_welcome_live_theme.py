"""Paint the #1662 Sandium Welcome in both palettes without rebuilding its View tree."""
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET

from stage_welcome_start_browsing import FRAGMENT, PALETTE, once
from stage_welcome_lens_cards import RESOURCES, replace_range

INPUTS = {
    FRAGMENT: "f6dc9109fcf0df1c9ea132e68591bf124e689bd75ddc1cb23fde91c4322bb392",
    PALETTE: "5c04d149aa59d44cff7598a8becc28a46cc5fdb32f5e7b3d2653d52ff4f2746e",
}
DRAWABLE = "java/res/drawable/raws_welcome_dropdown_surface_light.xml"
STAGED_DRAWABLE = """<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android">
    <solid android:color="#FFFFFF" />
    <corners android:radius="16dp" />
    <stroke android:width="1dp" android:color="#D8E2EF" />
    <padding android:top="4dp" android:bottom="4dp" />
</shape>
"""


def java(s):
    s = once(s, "    private boolean mStagedDarkPages;", """    private boolean mStagedDarkPages;
    private final java.util.ArrayList<Runnable> mWelcomePaletteBindings =
            new java.util.ArrayList<>();

    private void bindWelcomePalette(Runnable apply) {
        mWelcomePaletteBindings.add(apply);
        apply.run();
    }

    private void setWelcomeNightMode(boolean night) {
        if (mStagedDarkPages == night) return;
        mStagedDarkPages = night;
        dismissWelcomePicker();
        for (Runnable apply : mWelcomePaletteBindings) apply.run();
        // Paint the current action, without changing its label, enabled state or timer.
        Button start = mStart;
        if (start != null && mCountdownEnd == 0) {
            paintWelcomeAction(start, start.isEnabled());
            if (start.getText() instanceof Spanned
                    && mRenderedButtonText == R.string.raws_setup_preparing_button) {
                start.setText(R.string.raws_setup_preparing_dots);
            }
        }
    }

    private int welcomeColor(int dark) {
        if (mStagedDarkPages) return dark;
        return switch (dark) {
            case BACKGROUND -> 0xFFF6F8FC;
            case CARD -> 0xFFEDF2FA;
            case CARD_STROKE, TILE_STROKE -> 0xFFD8E2EF;
            case TILE -> 0xFFFFFFFF;
            case INSTALL_SURFACE -> 0xFFDCE9FF;
            case SEPARATOR -> 0xFF687891;
            case TEXT -> 0xFF17253A;
            case SECONDARY -> 0xFF4B5A70;
            case START_DISABLED -> 0xFFE3EAF5;
            case DIM_DOT -> 0xFF687891;
            default -> dark;
        };
    }

    private int welcomeAccent() {
        return mStagedDarkPages ? PRIMARY : 0xFF28569A;
    }

    private void paintWelcomeAction(Button start, boolean ready) {
        start.setBackground(rounded(welcomeColor(ready ? START_READY : START_DISABLED), 28));
        start.setTextColor(welcomeColor(ready ? PRIMARY_TEXT : SECONDARY));
    }

    private void tintWelcomeCompoundIcons(TextView view) {
        var icons = view.getCompoundDrawablesRelative();
        if (icons[0] != null) icons[0].mutate().setTint(welcomeColor(TEXT));
        if (icons[2] != null) icons[2].mutate().setTint(welcomeAccent());
        view.invalidate();
    }""")
    s = once(s, "        scroll.setBackgroundColor(BACKGROUND);",
             "        bindWelcomePalette(() -> scroll.setBackgroundColor(welcomeColor(BACKGROUND)));")
    s = replace_range(s, "        String titleText = getString(R.string.raws_setup_title);",
                      "        TextView subtitle =", """        title.setText(getString(R.string.raws_setup_title).replace('\n', ' '));
        title.setMaxLines(1);
        title.setHorizontallyScrolling(false);
        title.setEllipsize(TextUtils.TruncateAt.END);
        title.setAutoSizeTextTypeUniformWithConfiguration(
                16, 28, 1, android.util.TypedValue.COMPLEX_UNIT_SP);
        mHeader = title;
        heading.addView(title, welcomeRowSize(0f));
""".replace("replace('\n', ' ')", "replace('\\n', ' ')"))
    s = once(s, "                checked -> mStagedDarkPages = checked);",
             "                this::setWelcomeNightMode);")
    s = once(s, "        updateBlurLabel(blur);\n        blur.setOnClickListener(",
             "        bindWelcomePalette(() -> updateBlurLabel(blur));\n        blur.setOnClickListener(")
    s = once(s, "    public void onDestroyView() {\n", """    public void onDestroyView() {
        mWelcomePaletteBindings.clear();
""")
    s = once(s, "ForegroundColorSpan(TEXT)", "ForegroundColorSpan(welcomeColor(TEXT))")
    s = once(s, "anchor.getContext(), R.style.RawSWelcomeDropdownTheme);", """anchor.getContext(), mStagedDarkPages
                        ? R.style.RawSWelcomeDropdownTheme : R.style.RawSWelcomeDropdownThemeLight);""")
    s = once(s, """            start.setBackground(rounded(ready ? START_READY : START_DISABLED, 28));
            start.setTextColor(ready ? PRIMARY_TEXT : SECONDARY);""", "            paintWelcomeAction(start, ready);")
    s = once(s, "new ForegroundColorSpan(i == mDotPhase ? SECONDARY : DIM_DOT)",
             "new ForegroundColorSpan(welcomeColor(i == mDotPhase ? SECONDARY : DIM_DOT))")
    s = once(s, "        card.setBackground(rounded(CARD, 24));\n", "")
    s = once(s, "        section.setBackground(welcomeBorder(CARD, CARD_STROKE, 19));",
             """        bindWelcomePalette(() -> section.setBackground(
                welcomeBorder(welcomeColor(CARD), welcomeColor(CARD_STROKE), 19)));""")
    s = once(s, "        tile.setBackground(welcomeBorder(TILE, TILE_STROKE, 15));",
             """        bindWelcomePalette(() -> tile.setBackground(
                welcomeBorder(welcomeColor(TILE), welcomeColor(TILE_STROKE), 15)));""")
    s = once(s, "        icon.setImageResource(drawable);",
             """        icon.setImageResource(drawable);
        bindWelcomePalette(() -> icon.setImageTintList(
                android.content.res.ColorStateList.valueOf(welcomeColor(TEXT))));""")
    s = once(s, "        t.setTextColor(color);",
             "        bindWelcomePalette(() -> t.setTextColor(welcomeColor(color)));")
    s = once(s, "        choice.setTextColor(PRIMARY);", """        bindWelcomePalette(() -> {
            choice.setTextColor(welcomeAccent());
            tintWelcomeCompoundIcons(choice);
        });""")
    for name, final in (("blur", "R.drawable.raws_setup_icon_blur, 0, R.drawable.raws_setup_icon_chevron, 0);"),
                        ("choice", "0, 0, R.drawable.raws_setup_icon_chevron, 0);")):
        s = once(s, "                "+final, "                "+final+f"\n        tintWelcomeCompoundIcons({name});")
    s = once(s, "        line.setBackgroundColor(SEPARATOR);",
             "        bindWelcomePalette(() -> line.setBackgroundColor(welcomeColor(SEPARATOR)));")
    start = "        String label = getString(R.string.raws_setup_ublock_title);"
    end = "        row.addView(title, new LinearLayout.LayoutParams("
    a = s.index(start)
    b = s.index(end, a)
    s = s[:a] + "        bindWelcomePalette(() -> {\n" + "".join(
        "    " + line if line.strip() else line
        for line in s[a:b].replace("ForegroundColorSpan(SECONDARY)",
                                  "ForegroundColorSpan(welcomeColor(SECONDARY))").splitlines(keepends=True)
    ) + "        });\n" + s[b:]
    s = once(s, "        button.setTextColor(PRIMARY);",
             "        bindWelcomePalette(() -> button.setTextColor(welcomeAccent()));")
    s = once(s, "        button.setBackground(rounded(INSTALL_SURFACE, 18));",
             "        bindWelcomePalette(() -> button.setBackground(rounded(welcomeColor(INSTALL_SURFACE), 18)));")
    s = once(s, "        button.setTextColor(TEXT);",
             "        bindWelcomePalette(() -> button.setTextColor(welcomeColor(TEXT)));")
    s = once(s, "        terms.setMovementMethod(LinkMovementMethod.getInstance());",
             """        bindWelcomePalette(() -> terms.setLinkTextColor(welcomeAccent()));
        terms.setMovementMethod(LinkMovementMethod.getInstance());""")
    s = once(s, """        toggle.setThumbTintList(android.content.res.ColorStateList.valueOf(Color.WHITE));
        toggle.setTrackTintList(new android.content.res.ColorStateList(
                new int[][] {{-android.R.attr.state_enabled}, {android.R.attr.state_checked}, {}},
                new int[] {START_DISABLED, PRIMARY, SEPARATOR}));""", """        bindWelcomePalette(() -> {
            toggle.setThumbTintList(android.content.res.ColorStateList.valueOf(Color.WHITE));
            toggle.setTrackTintList(new android.content.res.ColorStateList(
                    new int[][] {{-android.R.attr.state_enabled},
                            {android.R.attr.state_checked}, {}},
                    mStagedDarkPages ? new int[] {START_DISABLED, PRIMARY, SEPARATOR}
                                    : new int[] {0xFFD8DFEA, 0xFF507DC7, 0xFF7B8AA1}));
        });""")
    return s


def xml(s):
    s = once(s, 'Welcome to\\nSandium</string>', 'Welcome to Sandium</string>')
    return once(s, "</resources>", """    <style name="RawSWelcomeDropdownThemeLight">
        <item name="android:popupMenuStyle">@style/RawSWelcomeDropdownWindowLight</item>
        <item name="android:textAppearanceLargePopupMenu">@style/RawSWelcomeDropdownTextLight</item>
        <item name="android:textAppearanceSmallPopupMenu">@style/RawSWelcomeDropdownTextLight</item>
        <item name="android:textColorPrimary">#17253A</item>
        <item name="android:textColorSecondary">#4B5A70</item>
        <item name="android:colorAccent">#28569A</item>
        <item name="android:colorControlNormal">#4B5A70</item>
        <item name="android:colorControlActivated">#28569A</item>
        <item name="android:colorControlHighlight">#2628569A</item>
    </style>
    <style name="RawSWelcomeDropdownWindowLight" parent="@android:style/Widget.Material.PopupMenu">
        <item name="android:popupBackground">@drawable/raws_welcome_dropdown_surface_light</item>
    </style>
    <style name="RawSWelcomeDropdownTextLight" parent="@android:style/TextAppearance.Material.Subhead">
        <item name="android:textColor">#17253A</item>
    </style>
</resources>""")


def stage(src):
    root = Path(src)
    for name, expected in INPUTS.items():
        p = root / name
        if p.is_symlink() or not p.is_file() or sha256(p.read_bytes()).hexdigest() != expected:
            raise ValueError("Wrong #1662 Welcome source: " + name)
    target = root / "chrome/android" / DRAWABLE
    if target.exists() or target.is_symlink():
        raise ValueError("Unexpected light Welcome popup resource")
    j = java((root / FRAGMENT).read_text())
    x = xml((root / PALETTE).read_text())
    ET.fromstring(x)
    ET.fromstring(STAGED_DRAWABLE)
    gn = root / RESOURCES
    anchor = '  "java/res/drawable/raws_welcome_dropdown_surface.xml",'
    g = once(gn.read_text(), anchor, anchor + f'\n  "{DRAWABLE}",')
    (root / FRAGMENT).write_text(j)
    (root / PALETTE).write_text(x)
    gn.write_text(g)
    target.write_text(STAGED_DRAWABLE)
