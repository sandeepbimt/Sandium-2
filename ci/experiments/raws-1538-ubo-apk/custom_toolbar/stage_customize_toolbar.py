"""Overlay Glass toolbar custom slots on the reviewed Sandium phone UI."""
import json
import re
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
CHROME = Path("chrome/android/java/src/org/chromium/chrome/browser")
TOOLBAR = Path("chrome/browser/ui/android/toolbar/java")
PHONE = TOOLBAR / "src/org/chromium/chrome/browser/toolbar/top/ToolbarPhone.java"
MANAGER = CHROME / "toolbar/ToolbarManager.java"
SETTINGS = CHROME / "appearance/settings/AppearanceSettingsFragment.java"
RES = TOOLBAR / "res/values/raws_address_controls.xml"

def one(text, before, after):
    if text.count(before) != 1:
        raise ValueError(f"Unexpected toolbar source anchor: {before[:110]}")
    return text.replace(before, after, 1)

def between(text, first, last, insertion):
    start = text.index(first)
    end = text.index(last, start)
    return text[:start] + insertion + text[end:]

def catalog():
    data = json.loads((HERE / "action_catalog.json").read_text())
    assert data["default"] == ["home", "forward", "new_tab", "tabs"]
    assert len({row["key"] for row in data["actions"]}) == len(data["actions"])
    return data["actions"]

def toolbar_text(text, actions):
    java_array = lambda c: ", ".join(json.dumps(a[c], ensure_ascii=False) for a in actions)
    titles = ", ".join("R.string.raws_toolbar_action_" + a["key"] for a in actions)
    arrays = ("private static final String[] KEYS = {" + java_array("key") + "};\n"
              "        private static final int[] TITLES = {" + titles + "};")
    support = (HERE / "toolbar.java.in").read_text().replace("@CATALOG@", arrays)
    support += (HERE / "glyphs.java.in").read_text()
    anchor = "    private void dismissRawSQuickActions() {"
    text = one(text, anchor, support + anchor)
    observer = "    private final TabObserver mRawSPageHistoryObserver =\n            new TabObserver() {"
    text = one(text, observer, observer + '''
                @Override
                public void onLoadStarted(Tab tab, boolean toDifferentDocument) {
                    if (tab == mRawSPageObservedTab) updateRawSPageToolbarActions();
                }

                @Override
                public void onLoadStopped(Tab tab, boolean toDifferentDocument) {
                    if (tab == mRawSPageObservedTab) updateRawSPageToolbarActions();
                }
''')

    text = one(text, "        updateRawSQuickForward();\n        if (usePageRow) {",
               "        updateRawSPopupShortcuts();\n        updateRawSHomeShortcut(usePageRow);\n        if (usePageRow) {")
    text, n = re.subn(r"    private void updateRawSQuickForward\(\) \{\n[^}]+\n    \}\n\n", "", text)
    if n != 1:
        raise ValueError("Missing Forward-only update method")
    # Keep the panel geometry, positioning, animation, and accessibility.
    text = one(text, "        var row = new LinearLayout(getContext()) {",
               "        var layout = rawSShortcutLayout();\n        var row = new LinearLayout(getContext()) {")
    text = between(text, "                // Paint all line glyphs",
                   "                canvas.restoreToCount(save);",
                   '''                for (int i = 1; i < layout.length; i++) {
                    String key = layout[i];
                    var button = mRawSPopupShortcuts.get(key);
                    paintRawSShortcut(canvas, mPaint, rawSShortcutGlyph(key), width / 2f,
                            (i - 0.5f) * targetHeight,
                            getResources().getDisplayMetrics().density, ink,
                            button != null && button.isEnabled() ? 255 : 143,
                            key.equals("tabs") ? rawSTabCountMark() : "");
                }
''')
    text = between(text, "        var forward = makeRawSQuickButton(",
                   "        var popup = new PopupWindow(row, width, height",
                   '''        for (int i = 1; i < layout.length; i++) {
            String key = layout[i];
            var button = makeRawSQuickButton(RawSShortcuts.title(key), ink);
            mRawSPopupShortcuts.put(key, button);
            row.addView(button, new LinearLayout.LayoutParams(width, targetHeight));
        }
        updateRawSPopupShortcuts();

''')
    text = one(text, "            mRawSQuickForward = null;\n"
                    "            if (countSupplier != null) countSupplier.removeObserver(countObserver);",
               "            mRawSPopupShortcuts.clear();")
    text = one(text, "        if (countSupplier != null && mRawSQuickActionsPopup == popup) {\n"
                    "            countSupplier.addSyncObserverAndPostIfNonNull(countObserver);\n        }\n", "")
    text = between(text, "        add.setOnClickListener(",
                   "        mRawSQuickActionsPopup = popup;",
                   '''        mRawSPopupShortcuts.forEach((key, button) -> button.setOnClickListener(v -> {
            if (mRawSQuickActionsPopup != popup || mRawSQuickActionsClosing) return;
            popup.dismiss();
            if (tab == mRawSPageObservedTab) runRawSShortcut(key, controller);
        }));

''')
    text = one(text, "    private @Nullable Button mRawSQuickForward;\n", "")
    text = text.replace("        mRawSQuickForward = null;\n", "")
    # Tab count changes while another tab is selected also update the assigned slots.
    text = one(text, "        mTabCountSupplier = tabCountSupplier;",
               '''        var previous = mTabCountSupplier;
        if (previous != null) previous.removeObserver(mRawSSlotCountObserver);
        mTabCountSupplier = tabCountSupplier;
        tabCountSupplier.addSyncObserver(mRawSSlotCountObserver);''')
    text = one(text, "    public void destroy() {", '''    public void destroy() {
        var shortcutCountSupplier = mTabCountSupplier;
        if (shortcutCountSupplier != null) shortcutCountSupplier.removeObserver(mRawSSlotCountObserver);''')
    text = one(text, "        return quick != null && quick.getVisibility() == VISIBLE ? 1 : 0;",
               '''        if (quick == null || quick.getVisibility() != VISIBLE) return 0;
        var key = mRawSVisibleAction;
        if (key == null) return 1;
        int count = key.equals("tabs") ? rawSTabCountMark().hashCode() : 0;
        return java.util.Objects.hash(rawSShortcutGlyph(key), rawSCanRun(key), count);''')
    if "mRawSQuickForward" in text or "updateRawSQuickForward" in text:
        raise ValueError("Unhandled legacy Forward reference")
    return text

def manager_text(text, actions):
    cases = "\n".join(
        f'                            case "{a["key"]}": id = R.id.{a["menu"]}; break;'
        for a in actions if "menu" in a)
    text = one(text, "                    openGridTabSwitcherHandler::run);",
               '''                    openGridTabSwitcherHandler::run);
            phone.setRawSExtraActions(
                    () -> runOrDeferAfterHubExit(mToolbarTabController::openHomepage),
                    action -> {
                        if (!(mActivity instanceof org.chromium.components.browser_ui.widget.MenuOrKeyboardActionController chrome)) {
                            return;
                        }
                        int id;
                        switch (action) {
''' + cases + '''
                            default: return;
                        }
                        chrome.onMenuOrKeyboardAction(id, false, null, null);
                    });''')
    return one(text, '''                                if (ntpDelegate.isCurrentlyVisible()) {''',
               '''                                if (metaState == 0
                                        && !MotionEventUtils.isTertiaryButton(buttonState)
                                        && mToolbarLayout instanceof ToolbarPhone phone
                                        && phone.runRawSCustomVisible(mToolbarTabController)) {
                                    return;
                                }
                                if (ntpDelegate.isCurrentlyVisible()) {''')

def settings_text(text):
    text = one(text, "    private boolean mUseProfileUserPrefs;",
               "    private boolean mUseProfileUserPrefs;\n\n" +
               (HERE / "settings.java.in").read_text().rstrip())
    text = one(text, "        mPageTitle.set(getTitle(getContext()));",
               '''        if (isRawSToolbarPage()) {
            buildRawSToolbarPage();
            return;
        }
        mPageTitle.set(getTitle(getContext()));''')
    # Insert after AndroidX loads the screen, not after a Chromium entry Sandium removes.
    screen = "        SettingsUtils.addPreferencesFromResource(this, R.xml.appearance_preferences);"
    text = one(text, screen, screen + "\n        addRawSToolbarPreference();")
    text = one(text, "        super.onStart();", "        super.onStart();\n        if (isRawSToolbarPage()) return;")
    return one(text, "        super.onStop();", "        super.onStop();\n        if (isRawSToolbarPage()) return;")

def strings(rows):
    return "".join(f'  <string name="{key}">{escape(value)}</string>\n'
                   for key, value in rows)

def stage(root):
    actions = catalog()
    res = (root / RES).read_text()
    edited = {
        PHONE: toolbar_text((root / PHONE).read_text(), actions),
        MANAGER: manager_text((root / MANAGER).read_text(), actions),
        SETTINGS: settings_text((root / SETTINGS).read_text()),
        RES: one(res, "</resources>", strings([
            ("raws_toolbar_action_" + row["key"], row["label"]) for row in actions
        ] + [
            ("raws_customize_toolbar", "Customize toolbar"),
            ("raws_toolbar_always_visible", "Always visible"),
            ("raws_toolbar_reload", "Reload"),
            ("raws_toolbar_stop", "Stop loading"),
            ("raws_toolbar_glide_up", "Glide Up"),
            ("raws_toolbar_replace", "Replace %1$s"),
            ("raws_toolbar_reset", "Reset to default"),
            ("raws_toolbar_edit_help", "Hold and drag to move. Tap to replace."),
        ]) + "</resources>"),
    }
    for path, content in edited.items():
        (root / path).write_text(content)

if __name__ == "__main__":
    import sys
    stage(Path(sys.argv[1]))
