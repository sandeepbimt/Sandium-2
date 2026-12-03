"""Match the categorized Sandium Welcome mock on the exact #1658 launcher path."""

import hashlib
from pathlib import Path
import xml.etree.ElementTree as ET

from stage_welcome_start_browsing import FRAGMENT, PALETTE, once

RESOURCES = "chrome/android/chrome_java_resources.gni"
INPUTS = {
    FRAGMENT: "4f6c7443ca95a66062cb7205b3b605ddde37ce8d2b30e4271907b52bc51d95e8",
    PALETTE: "913729f62584c60ab48d2d9159618425f86f77f48fce230aca7dc63114519a45",
}
ICONS = {
    "shield": "M12,2 L21,6 V11 C21,16 17,20 12,22 C7,20 3,16 3,11 V6 Z M7,12 L10.5,15 L17,8.5",
    "ubo": "M12,2 L21,6 V11 C21,16 17,20 12,22 C7,20 3,16 3,11 V6 Z M7,9 V12 Q7,14 9,14 H10 V9 M13,8 V14 H15 Q17,14 17,12.5 Q17,11 15,11 H13 M13,8 H15 Q17,8 17,9.5 Q17,11 15,11",
    "brush": "M4,20 L6,14 L16,4 Q18,2 20,4 Q22,6 20,8 L10,18 Z M6,14 L10,18",
    "night": "M19,16 C11,18 6,11 9,4 C4,5 2,10 3,15 C5,22 14,24 19,16 Z",
    "blur": "M12,3 L21,8 L12,13 L3,8 Z M3,12 L12,17 L21,12 M3,16 L12,21 L21,16",
    "lock": "M7,10 V7 C7,4.25 9.25,2 12,2 C14.75,2 17,4.25 17,7 V10 M6,10 H18 Q20,10 20,12 V20 Q20,22 18,22 H6 Q4,22 4,20 V12 Q4,10 6,10 Z",
    "wifi": "M2,8 Q12,-1 22,8 M5,11.5 Q12,5.25 19,11.5 M8,15 Q12,11.5 16,15 M11.8,19 H12.2",
    "cookie": "M21,12 C16,13 12,9 13,3 C7,2 2,6 2,12 C2,18 7,22 12,22 C17,22 21,18 21,12 Z M8,8 H8.3 M6,13 H6.3 M12,16 H12.3",
    "bell": "M12,3 C8,3 6,6 6,10 V14 L3,17 H21 L18,14 V10 C18,6 16,3 12,3 Z M9,20 Q12,23 15,20",
    "chevron": "M9,6 L15,12 L9,18",
}


def replace_range(s, start, end, value):
    if s.count(start) != 1 or s.count(end) != 1:
        raise ValueError("Welcome layout owner drift")
    a, b = s.index(start), s.index(end)
    if b <= a:
        raise ValueError("Welcome layout ordering drift")
    return s[:a] + value + s[b:]


def style_fragment(s):
    colors = {
        "BACKGROUND": (0xFF0F0C13, 0xFF0B0C0E),
        "CARD": (0xFF1A1A1A, 0xFF17191E),
        "SEPARATOR": (0xFF454545, 0xFF50525A),
        "PRIMARY": (0xFF198CFF, 0xFFA8C7FA),
        "TEXT": (0xFFFAFAFA, 0xFFF1F2F6),
        "SECONDARY": (0xFFBDBDBD, 0xFFB7BBC5),
        "START_READY": (0xFFEEECE5, 0xFFA8C7FA),
        "PRIMARY_TEXT": (0xFF080F18, 0xFF10233F),
    }
    for name, (old, new) in colors.items():
        s = once(s, f"{name} = 0x{old:08X};", f"{name} = 0x{new:08X};")
    s = once(s, "    private static final int CARD = 0xFF17191E;", """    private static final int CARD = 0xFF17191E;
    private static final int CARD_STROKE = 0xFF3C404B;
    private static final int TILE = 0xFF222428;
    private static final int TILE_STROKE = 0xFF343842;
    private static final int INSTALL_SURFACE = 0xFF27374E;""")
    # Preserve the live accessible heading; the mock doesn't contain the old shield animation.
    s = once(s, "    private @Nullable SandiumBalancedTracer mTracer;\n", "")
    s = once(s, "        if (mTracer != null) mTracer.close();\n", "")
    s = once(s, "        mTracer = null;\n", "")
    for line in s.splitlines(keepends=True):
        if line.startswith("import ") and "SandiumBalancedTracer;" in line:
            s = once(s, line, "")
    s = once(s, "        scroll.setFillViewport(true);", """        // A normal portrait viewport fills with the cards, without forcing
        // clipped controls on small screens or larger accessibility text.
        scroll.setFillViewport(true);
        scroll.setVerticalScrollBarEnabled(false);
        scroll.setOverScrollMode(View.OVER_SCROLL_IF_CONTENT_SCROLLS);""")
    s = once(s, "        body.setPadding(dp(16), dp(12), dp(16), dp(16));",
             "        body.setPaddingRelative(dp(13), dp(8), dp(13), dp(12));")
    s = replace_range(s, "        LinearLayout heading = new LinearLayout(host);\n",
                      "        LinearLayout readiness = card(body);\n", """        LinearLayout heading = column();
        heading.setPaddingRelative(dp(8), dp(3), dp(8), dp(5));
        TextView title = text(R.string.raws_setup_title, 28, TEXT);
        title.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        title.setIncludeFontPadding(false);
        title.setAccessibilityHeading(true);
        String titleText = getString(R.string.raws_setup_title);
        var headingText = new android.text.SpannableString(titleText);
        int titleBreak = titleText.indexOf('\\n');
        if (titleBreak >= 0 && titleBreak + 1 < titleText.length()) {
            headingText.setSpan(new android.text.style.RelativeSizeSpan(1.28f),
                    titleBreak + 1, titleText.length(), android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        }
        title.setText(headingText);
        mHeader = title;
        heading.addView(title);
        TextView subtitle = text(R.string.raws_setup_choose, 15, SECONDARY);
        subtitle.setPaddingRelative(0, dp(4), 0, 0);
        heading.addView(subtitle);
        body.addView(heading);

""")
    start = "        LinearLayout settings = card(body);\n"
    end = "        if (requiresGoogleTermsForThisSetup()) {\n"
    a, b = s.index(start), s.index(end, s.index(start))
    controls = s[a:b]
    boundaries = (
        start,
        "        divider(settings);\n        addSwitch(settings, R.string.raws_setup_night,",
        "        divider(settings);\n        addInlineDnsPicker(settings, host);",
        "        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU",
        "        divider(settings);\n        addSwitch(settings, R.string.raws_setup_cookie_block,",
        "        if (getWelcomeUblockInstaller() != null)",
        "        TextView later = text(R.string.raws_setup_later,",
    )
    indices = [controls.index(anchor) for anchor in boundaries]
    if indices != sorted(set(indices)):
        raise ValueError("Welcome controls shifted")
    ads, appearance, dns, notifications, privacy, ublock, _ = [
        controls[i:j] for i,j in zip(indices, indices[1:] + [len(controls)])
    ]

    def compact(original, parent, summary=None):
        result = "".join(line for line in original.splitlines(keepends=True)
                         if line.strip() != "divider(settings);")
        result = result.replace("addSwitch(settings,", f"addSwitch({parent},").replace(
            "addInlineDnsPicker(settings,", f"addInlineDnsPicker({parent},")
        if summary is not None:
            result = once(result, f"R.string.raws_setup_{summary}_summary", "0")
        return result.rstrip() + "\n"

    # Move original settings and consent/installer closures intact.
    layout = """        LinearLayout adBlocking = welcomeSection(
                body, R.string.raws_setup_section_ad_blocking, R.drawable.raws_setup_icon_shield, 2);
"""
    layout += compact(ads[len(start):], "adBlocking", "ads")
    layout += once(ublock, "addWelcomeUblockCard(body);", "addWelcomeUblockCard(adBlocking);").rstrip() + "\n"
    layout += """
        boolean twoAppearanceTiles = useTwoAppearanceTiles();
        LinearLayout appearance = welcomeSection(
                body, R.string.raws_setup_section_appearance, R.drawable.raws_setup_icon_brush,
                twoAppearanceTiles ? 1 : 2);
        LinearLayout appearanceTiles = new LinearLayout(host);
        appearanceTiles.setOrientation(
                twoAppearanceTiles ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
        appearance.addView(appearanceTiles, welcomeRowSize(1f));
"""
    layout += compact(appearance, "appearanceTiles", "night").replace(
        "addInlineChoice(settings, R.string.raws_setup_blur, 0)",
        "addWelcomeBlurChoice(appearanceTiles)")
    layout += """
        LinearLayout privacy = welcomeSection(
                body, R.string.raws_setup_section_privacy, R.drawable.raws_setup_icon_lock, 1);
"""
    layout += compact(privacy, "privacy", "cookie")
    layout += """
        LinearLayout connection = welcomeSection(
                body, R.string.raws_setup_section_connection, R.drawable.raws_setup_icon_wifi, 1);
"""
    layout += compact(dns, "connection")
    layout += "\n" + compact(notifications, "body", "notifications") + "\n"
    # Do not remap permissions or remove required managed/child terms disclosures.
    s = s[:a] + layout + s[b:]
    s = once(s, "        start.setMinimumHeight(dp(52));", """        start.setMinimumHeight(dp(52));
        start.setTypeface(Typeface.DEFAULT, Typeface.BOLD);""")
    s = once(s, "        body.addView(start);", """        var startLayout = welcomeRowSize(0f);
        startLayout.topMargin = dp(12);
        body.addView(start, startLayout);""")
    s = once(s, "    private GradientDrawable rounded(int color, int radius) {", """    private boolean useTwoAppearanceTiles() {
        var config = getResources().getConfiguration();
        return config.screenWidthDp >= 380 && config.fontScale <= 1.1f;
    }

    private LinearLayout welcomeSection(LinearLayout parent, int title, int icon, int rows) {
        LinearLayout section = card(parent);
        section.setBackground(welcomeBorder(CARD, CARD_STROKE, 19));
        section.setPaddingRelative(dp(7), dp(6), dp(7), dp(7));
        LinearLayout.LayoutParams size = (LinearLayout.LayoutParams) section.getLayoutParams();
        size.weight = rows;
        section.setLayoutParams(size);
        LinearLayout heading = new LinearLayout(parent.getContext());
        heading.setGravity(Gravity.CENTER_VERTICAL);
        heading.setPaddingRelative(dp(6), 0, dp(6), dp(5));
        addWelcomeIcon(heading, icon, 17);
        TextView label = text(title, 17, TEXT);
        label.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        label.setAccessibilityHeading(true);
        heading.addView(label, new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        section.addView(heading);
        return section;
    }

    private GradientDrawable welcomeBorder(int fill, int stroke, int radius) {
        GradientDrawable shape = rounded(fill, radius);
        shape.setStroke(dp(1), stroke);
        return shape;
    }

    private LinearLayout.LayoutParams welcomeRowSize(float weight) {
        return new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, weight);
    }

    private void attachWelcomeTile(LinearLayout parent, View tile, boolean standalone) {
        tile.setBackground(welcomeBorder(TILE, TILE_STROKE, 15));
        LinearLayout.LayoutParams size;
        if (parent.getOrientation() == LinearLayout.HORIZONTAL) {
            size = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1f);
            if (parent.getChildCount() > 0) size.setMarginStart(dp(6));
        } else {
            size = welcomeRowSize(standalone ? 0f : 1f);
            size.topMargin = standalone ? dp(9) : dp(3);
        }
        parent.addView(tile, size);
    }

    private void addWelcomeIcon(LinearLayout row, int drawable, int dimension) {
        ImageView icon = new ImageView(row.getContext());
        icon.setImageResource(drawable);
        icon.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        LinearLayout.LayoutParams size = new LinearLayout.LayoutParams(
                dp(dimension), dp(dimension));
        size.setMarginEnd(dp(7));
        row.addView(icon, size);
    }

    private GradientDrawable rounded(int color, int radius) {""")
    s = replace_range(s, "    private Button addInlineChoice(LinearLayout parent, int title, int summary) {",
                      "    private void addInlineDnsPicker(", """    private Button newWelcomeChoice(LinearLayout parent) {
        Button choice = new Button(parent.getContext(), null, android.R.attr.borderlessButtonStyle);
        choice.setAllCaps(false);
        choice.setMinWidth(0);
        choice.setMinimumWidth(0);
        choice.setMinimumHeight(dp(48));
        choice.setTextSize(13);
        choice.setTextColor(PRIMARY);
        choice.setCompoundDrawablePadding(dp(5));
        return choice;
    }

    private Button addWelcomeBlurChoice(LinearLayout parent) {
        Button blur = newWelcomeChoice(parent);
        blur.setGravity(Gravity.START | Gravity.CENTER_VERTICAL);
        blur.setPaddingRelative(dp(8), dp(2), dp(7), dp(2));
        blur.setCompoundDrawablesRelativeWithIntrinsicBounds(
                R.drawable.raws_setup_icon_blur, 0, R.drawable.raws_setup_icon_chevron, 0);
        attachWelcomeTile(parent, blur, false);
        return blur;
    }

    private Button addWelcomeDnsChoice(LinearLayout parent) {
        LinearLayout row = new LinearLayout(parent.getContext());
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setPaddingRelative(dp(11), 0, dp(5), 0);
        row.setMinimumHeight(dp(48));
        TextView label = text(R.string.raws_setup_dns, 15, TEXT);
        label.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        row.addView(label, new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        Button choice = newWelcomeChoice(parent);
        choice.setGravity(Gravity.END | Gravity.CENTER_VERTICAL);
        choice.setPaddingRelative(dp(6), 0, dp(5), 0);
        choice.setMinWidth(dp(48));
        choice.setMaxWidth(dp(128));
        choice.setMaxLines(2);
        choice.setEllipsize(TextUtils.TruncateAt.END);
        choice.setCompoundDrawablesRelativeWithIntrinsicBounds(
                0, 0, R.drawable.raws_setup_icon_chevron, 0);
        row.addView(choice);
        // One focus target and one native action; tapping the tile also opens it.
        row.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        row.setOnClickListener(view -> {
            if (choice.isEnabled()) choice.performClick();
        });
        attachWelcomeTile(parent, row, false);
        return choice;
    }

""")
    s = once(s, """        Button choice =
                addInlineChoice(parent, R.string.raws_setup_dns, R.string.raws_setup_dns_global);""",
             "        Button choice = addWelcomeDnsChoice(parent);")
    s = once(s, "        blur.setText(selected);",
             """        String title = getString(R.string.raws_setup_blur);
        var copy = new android.text.SpannableString(title + "\\n" + selected);
        copy.setSpan(new android.text.style.ForegroundColorSpan(TEXT),
                0, title.length(), android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        copy.setSpan(new android.text.style.RelativeSizeSpan(1.08f),
                0, title.length(), android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        blur.setText(copy);""")
    s = once(s, """    private void addWelcomeUblockCard(LinearLayout body) {
        var group = card(body);
        group.setVisibility(View.GONE);
        var row = new LinearLayout(requireContext());
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        group.addView(row, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));""",
             """    private void addWelcomeUblockCard(LinearLayout parent) {
        var group = column();
        attachWelcomeTile(parent, group, false);
        group.setVisibility(View.GONE);
        var row = new LinearLayout(requireContext());
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setPaddingRelative(dp(8), 0, dp(5), 0);
        row.setMinimumHeight(dp(48));
        addWelcomeIcon(row, R.drawable.raws_setup_icon_ubo, 17);
        group.addView(row, welcomeRowSize(1f));""")
    s = once(s, """        title.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        title.setPaddingRelative(dp(12), 0, 0, 0);
        title.setSingleLine(true);
        title.setEllipsize(android.text.TextUtils.TruncateAt.END);
        title.setAccessibilityHeading(true);""",
             """        title.setPaddingRelative(0, 0, dp(5), 0);
        String label = getString(R.string.raws_setup_ublock_title);
        String brand = "uBlock Origin";
        if (label.startsWith(brand) && label.length() > brand.length()) {
            var copy = new android.text.SpannableString(label);
            copy.setSpan(new android.text.style.StyleSpan(Typeface.BOLD),
                    0, brand.length(), android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
            copy.setSpan(new android.text.style.ForegroundColorSpan(SECONDARY),
                    brand.length(), label.length(), android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
            copy.setSpan(new android.text.style.RelativeSizeSpan(0.88f),
                    brand.length(), label.length(), android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
            title.setText(copy);
        }""")
    s = once(s, """        button.setGravity(Gravity.CENTER);
        button.setSingleLine(true);
        button.setTextSize(14);
        button.setAccessibilityLiveRegion""", """        button.setGravity(Gravity.CENTER);
        button.setMinWidth(dp(62));
        button.setMaxWidth(dp(100));
        button.setMaxLines(2);
        button.setTextSize(13);
        button.setTextColor(PRIMARY);
        button.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        button.setBackground(rounded(INSTALL_SURFACE, 18));
        button.setAccessibilityLiveRegion""")
    s = once(s, """        row.setPaddingRelative(dp(12), dp(5), dp(12), dp(5));
        row.setMinimumHeight(dp(48));
        LinearLayout labels = column();
        labels.addView(text(name, 16, TEXT));
        labels.addView(text(summary, 13, SECONDARY));""",
             """        row.setPaddingRelative(dp(8), dp(3), dp(8), dp(3));
        row.setMinimumHeight(dp(48));
        int icon = name == R.string.raws_setup_ads ? R.drawable.raws_setup_icon_shield
                : name == R.string.raws_setup_night ? R.drawable.raws_setup_icon_night
                : name == R.string.raws_setup_cookie_block ? R.drawable.raws_setup_icon_cookie
                : name == R.string.raws_setup_notifications ? R.drawable.raws_setup_icon_bell : 0;
        if (icon != 0) addWelcomeIcon(row, icon, 17);
        LinearLayout labels = column();
        labels.addView(text(name, 15, TEXT));
        if (summary != 0) labels.addView(text(summary, 13, SECONDARY));""")
    s = once(s, """        parent.addView(row);
        return toggle;""", """        attachWelcomeTile(parent, row, name == R.string.raws_setup_notifications);
        return toggle;""")
    return s


def style_palette(s):
    copy = {
        "title": ("Setup Sandium", "Welcome to\\nSandium"),
        "choose": ("Choose your browsing preferences.", "Make Sandium yours."),
        "ads": ("Block ads", "Sandium ad blocker"),
        "night": ("Night Mode", "Night mode"),
        "blur": ("Page transition blur", "Transition blur"),
        "blur_value": ("Page transition blur: %1$s", "Transition blur: %1$s"),
        "dns": ("Secure DNS", "Use secure DNS"),
    }
    for key, (old, new) in copy.items():
        s = once(s, f'<string name="raws_setup_{key}">{old}</string>',
                 f'<string name="raws_setup_{key}">{new}</string>')
    titles = {
        "ad_blocking": "Ad blocking", "appearance": "Appearance",
        "privacy": "Privacy", "connection": "Connection",
    }
    return once(s, "</resources>", "".join(
        f'    <string name="raws_setup_section_{key}">{title}</string>\n'
        for key, title in titles.items()
    ) + "</resources>")


def stage(src):
    root = Path(src)
    java, palette, resource_list = (root / name for name in (FRAGMENT, PALETTE, RESOURCES))
    for name, expected in INPUTS.items():
        target = root / name
        if target.is_symlink() or not target.is_file():
            raise ValueError("Unexpected Welcome owner: " + name)
        if hashlib.sha256(target.read_bytes()).hexdigest() != expected:
            raise ValueError("Wrong #1658 Welcome preimage: " + name)
    j = style_fragment(java.read_text())
    x = style_palette(palette.read_text())
    ET.fromstring(x)
    vectors = {}
    for name, path in ICONS.items():
        size = 13 if name == "chevron" else 17
        ink = "#A8C7FA" if name == "chevron" else "#F1F2F6"
        vectors[f"java/res/drawable/raws_setup_icon_{name}.xml"] = f"""<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="{size}dp" android:height="{size}dp"
    android:viewportWidth="24" android:viewportHeight="24"
    android:autoMirrored="{str(name == 'chevron').lower()}">
    <path android:fillColor="#00000000" android:strokeColor="{ink}"
        android:strokeWidth="1.6" android:strokeLineCap="round" android:strokeLineJoin="round"
        android:pathData="{path}" />
</vector>
"""
    gn = resource_list.read_text()
    anchor = '  "java/res/drawable/raws_welcome_dropdown_surface.xml",'
    gn = once(gn, anchor, anchor + "".join(f'\n  "{path}",' for path in sorted(vectors)))
    for name in vectors:
        p = root / "chrome/android" / name
        if p.exists() or p.is_symlink():
            raise ValueError(f"Unexpected existing Welcome artwork: {name}")
    for path, value in [(java, j), (palette, x), (resource_list, gn)]:
        path.write_text(value)
    for name, value in vectors.items():
        (root / "chrome/android" / name).write_text(value)
