"""Keep the Welcome uBlock row compact; the explicit Install tap opts in."""
from pathlib import Path

JAVA = ('chrome/android/java/src/org/chromium/chrome/browser/firstrun/'
        'RawSSetupFirstRunFragment.java')
XML = 'chrome/android/java/res/values/raws_welcome_palette.xml'

def replace(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Welcome uBO row has drifted: " + repr(old))
    return s.replace(old, new, 1)

def stage(src):
    java, xml = (Path(src)/x for x in [JAVA, XML])
    j, x = java.read_text(), xml.read_text()
    j = replace(j, 'text(R.string.raws_setup_terms_consent,', 'text(R.string.raws_setup_terms_link,')
    j = replace(j, 'getString(R.string.raws_setup_terms_consent)',
                'getString(R.string.raws_setup_terms_link)')
    j = replace(j, 'var title = text(R.string.raws_setup_ublock_title, 16, TEXT);',
                'var title = text(R.string.raws_setup_ublock_title, 15, TEXT);')
    j = replace(j, '''        var info = rowButton(row, R.string.raws_setup_ublock_permissions_icon,
                this::showWelcomeUblockPermissions);
        info.setLayoutParams(new LinearLayout.LayoutParams(dp(48), dp(48)));
        info.setPaddingRelative(0, 0, 0, 0);
        info.setGravity(Gravity.CENTER);
        info.setTextSize(19);
        info.setContentDescription(getString(R.string.raws_setup_ublock_permissions_title));
''','')
    j = replace(j, '''        mWelcomeUblockButton = button;
        refreshWelcomeUblockCard();
    }

    private void showWelcomeUblockPermissions() {
        if (!isResumed() || mConfirmed) return;
        new AlertDialog.Builder(requireContext())
                .setTitle(R.string.raws_setup_ublock_permissions_title)
                .setMessage(R.string.raws_setup_ublock_permissions)
                .setPositiveButton(android.R.string.ok, null)
                .show();
    }''','''        mWelcomeUblockButton = button;
        refreshWelcomeUblockCard();
    }''')
    if j.count('R.string.raws_setup_ublock_install, this::onWelcomeUblockTap') != 1:
        raise ValueError("Welcome Install must directly call the opt-in handler")
    x = replace(x, '<string name="raws_setup_ublock_title">uBlock Origin</string>',
                '<string name="raws_setup_ublock_title">uBlock Origin (recommended)</string>')
    x = replace(x, '    <string name="raws_setup_ublock_permissions_icon" translatable="false">ⓘ</string>\n', '')
    x = replace(x, '    <string name="raws_setup_ublock_permissions_title">uBlock Origin permissions</string>\n', '')
    x = replace(x, '''    <string name="raws_setup_ublock_permissions">Optional content blocker. It can read and change data on all websites, access your tabs and browsing activity, block or redirect requests, change privacy settings, and store data. Tap Install to allow these permissions.</string>''',
                '''    <string name="raws_setup_terms_link">&lt;TOS_LINK&gt;Google Terms of Service&lt;/TOS_LINK&gt;</string>''')
    j = replace(j, '        LinearLayout readiness = card(body);\n',
                '        LinearLayout readiness = card(body);\n'
                '        // Filter list refresh is background-only on Welcome.\n'
                '        readiness.setVisibility(View.GONE);\n')
    failure_start = ('    private void showSaveFailure() {\n'
                     '        mTermsConsentForSetup = false;\n'
                     '        mSaveFailed = true;')
    j = replace(j, failure_start, failure_start + '\n'
                '        android.widget.Toast.makeText(requireContext(), R.string.raws_setup_save_failed,\n'
                '                android.widget.Toast.LENGTH_SHORT).show();')
    j = replace(j, '''    private void showBlurPicker(Button blur) {
        CharSequence[] labels = new CharSequence[BLUR_VALUES.length];
        for (int i = 0; i < labels.length; i++) labels[i] = getString(BLUR_LABELS[i]);
        new AlertDialog.Builder(requireContext())
                .setTitle(R.string.raws_setup_blur)
                .setSingleChoiceItems(labels, blurIndex(mStagedBlur), (dialog, which) -> {''',
                '''    private android.widget.PopupMenu createWelcomePicker(Button anchor) {
        dismissInlineDnsPicker();
        var context = new android.view.ContextThemeWrapper(
                anchor.getContext(), R.style.RawSWelcomeDropdownTheme);
        var popup = new android.widget.PopupMenu(context, anchor);
        mDnsPopup = popup;
        return popup;
    }

    private void showBlurPicker(Button blur) {
        if (!isResumed() || mConfirmed || mAdsWritePending || mCountdownEnd != 0
                || !blur.isEnabled()) return;
        var popup = createWelcomePicker(blur);
        int selected = blurIndex(mStagedBlur);
        for (int i = 0; i < BLUR_LABELS.length; i++) {
            popup.getMenu().add(1, i + 1, i, BLUR_LABELS[i])
                    .setCheckable(true).setChecked(i == selected);
        }
        popup.getMenu().setGroupCheckable(1, true, true);
        popup.setOnMenuItemClickListener(item -> {
            if (!isResumed() || mConfirmed || mAdsWritePending || mCountdownEnd != 0) return true;
            int which = item.getItemId() - 1;
            if (which < 0 || which >= BLUR_VALUES.length) return true;''')
    j = replace(j, '''                    dialog.dismiss();
                })
                .setNegativeButton(android.R.string.cancel, null).show();
    }''', '''            return true;
        });
        popup.setOnDismissListener(dismissed -> {
            if (mDnsPopup == dismissed) mDnsPopup = null;
        });
        popup.show();
    }''')
    selection_start = j.index('                    mStagedBlur = BLUR_VALUES[which];')
    selection_end = j.index('            return true;', selection_start)
    j = (j[:selection_start]
         + ''.join(line[8:] if line.startswith('                    ') else line
                   for line in j[selection_start:selection_end].splitlines(keepends=True))
         + j[selection_end:])
    j = replace(j, '            if (mDnsPopup != null) mDnsPopup.dismiss();\n', '')
    j = replace(j, '''            var popup = new android.widget.PopupMenu(host, choice);
            mDnsPopup = popup;''', '            var popup = createWelcomePicker(choice);')
    j = j.replace('mDnsPopup', 'mWelcomePicker').replace(
            'dismissInlineDnsPicker', 'dismissWelcomePicker')
    x = replace(x, '</resources>', '''    <style name="RawSWelcomeDropdownTheme">
        <item name="android:popupMenuStyle">@style/RawSWelcomeDropdownWindow</item>
        <item name="android:textAppearanceLargePopupMenu">@style/RawSWelcomeDropdownText</item>
        <item name="android:textAppearanceSmallPopupMenu">@style/RawSWelcomeDropdownText</item>
        <item name="android:textColorPrimary">#FAFAFA</item>
        <item name="android:textColorSecondary">#BDBDBD</item>
        <item name="android:colorAccent">#A8C7FA</item>
        <item name="android:colorControlNormal">#BDBDBD</item>
        <item name="android:colorControlActivated">#A8C7FA</item>
        <item name="android:colorControlHighlight">#26A8C7FA</item>
    </style>
    <style name="RawSWelcomeDropdownWindow" parent="@android:style/Widget.Material.PopupMenu">
        <item name="android:popupBackground">@drawable/raws_welcome_dropdown_surface</item>
    </style>
    <style name="RawSWelcomeDropdownText" parent="@android:style/TextAppearance.Material.Subhead">
        <item name="android:textColor">#FAFAFA</item>
    </style>
</resources>''')
    gn = Path(src) / 'chrome/android/chrome_java_resources.gni'
    g = replace(gn.read_text(), '  "java/res/values/raws_welcome_palette.xml",',
                '  "java/res/values/raws_welcome_palette.xml",\n'
                '  "java/res/drawable/raws_welcome_dropdown_surface.xml",')
    surface = Path(src) / 'chrome/android/java/res/drawable/raws_welcome_dropdown_surface.xml'
    if surface.exists() or surface.is_symlink():
        raise ValueError('Unexpected existing Welcome dropdown drawable')
    surface.write_text('''<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android">
    <solid android:color="#1A1A1A" />
    <corners android:radius="16dp" />
    <stroke android:width="1dp" android:color="#454545" />
    <padding android:top="4dp" android:bottom="4dp" />
</shape>
''')
    gn.write_text(g)
    java.write_text(j)
    xml.write_text(x)
