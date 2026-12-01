"""Keep Welcome compact while preserving explicit setup and extension consent."""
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
    j = replace(j, '    private @Nullable Button mWelcomeUblockButton;',
                '    private @Nullable Button mWelcomeUblockButton;\n'
                '    private @Nullable LinearLayout mWelcomeUblockDisclosure;')
    j = replace(j, '        mWelcomeUblockButton = null;',
                '        mWelcomeUblockButton = null;\n'
                '        mWelcomeUblockDisclosure = null;')
    j = replace(j, '        super.onPause();',
                '        closeWelcomeUblockDisclosure();\n        super.onPause();')
    j = replace(j, 'R.string.raws_setup_ublock_install, this::onWelcomeUblockTap',
                'R.string.raws_setup_ublock_install, this::toggleWelcomeUblockDisclosure')
    j = replace(j, '    private void onWelcomeUblockTap() {', '''    private void toggleWelcomeUblockDisclosure() {
        var disclosure = mWelcomeUblockDisclosure;
        if (disclosure == null || !isResumed() || mConfirmed
                || mAdsWritePending || mCountdownEnd != 0) return;
        if (disclosure.isShown()) {
            closeWelcomeUblockDisclosure();
            return;
        }
        disclosure.setVisibility(View.VISIBLE);
        disclosure.announceForAccessibility(getString(R.string.raws_setup_ublock_inline_permissions));
    }

    private void closeWelcomeUblockDisclosure() {
        var disclosure = mWelcomeUblockDisclosure;
        if (disclosure != null) disclosure.setVisibility(View.GONE);
    }

    private void onWelcomeUblockTap() {
        var disclosure = mWelcomeUblockDisclosure;
        if (disclosure == null || !disclosure.isShown()) return;''')
    j = replace(j, '        if (FirstRunUtils.isFirstRunEulaAccepted()) {\n'
                   '            installer.requestFromWelcome(profile);',
                '        closeWelcomeUblockDisclosure();\n'
                '        if (FirstRunUtils.isFirstRunEulaAccepted()) {\n'
                '            installer.requestFromWelcome(profile);')
    j = replace(j, '        if (state == mRenderedWelcomeUblockState) return;',
                '        if (state != WelcomeUblockState.INSTALL && state != WelcomeUblockState.RETRY) {\n'
                '            closeWelcomeUblockDisclosure();\n'
                '        }\n'
                '        if (state == mRenderedWelcomeUblockState) return;')
    j = replace(j, 'text(R.string.raws_setup_terms_consent,', 'text(R.string.raws_setup_terms_link,')
    j = replace(j, 'getString(R.string.raws_setup_terms_consent)',
                'getString(R.string.raws_setup_terms_link)')
    j = replace(j, '''            // The tap opts in once. Wait for Welcome's existing terms acceptance
            // before connecting to the package server, without a second install tap.''',
                '''            // The confirmed install waits for the existing setup agreement
            // before connecting to the package server.''')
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
        var disclosure = new LinearLayout(requireContext());
        disclosure.setOrientation(LinearLayout.VERTICAL);
        disclosure.setVisibility(View.GONE);
        var permissions = text(R.string.raws_setup_ublock_inline_permissions, 12, SECONDARY);
        permissions.setPaddingRelative(dp(12), 0, dp(12), dp(4));
        disclosure.addView(permissions, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        var actions = new LinearLayout(requireContext());
        actions.setGravity(Gravity.END);
        rowButton(actions, android.R.string.cancel, this::closeWelcomeUblockDisclosure);
        rowButton(actions, R.string.raws_setup_ublock_confirm_install, this::onWelcomeUblockTap);
        disclosure.addView(actions);
        group.addView(disclosure, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        mWelcomeUblockDisclosure = disclosure;
        refreshWelcomeUblockCard();
    }''')
    x = replace(x, '<string name="raws_setup_ublock_title">uBlock Origin</string>',
                '<string name="raws_setup_ublock_title">uBlock Origin (recommended)</string>')
    x = replace(x, '    <string name="raws_setup_ublock_permissions_icon" translatable="false">ⓘ</string>\n', '')
    x = replace(x, '    <string name="raws_setup_ublock_permissions_title">uBlock Origin permissions</string>\n', '')
    x = replace(x, '''    <string name="raws_setup_ublock_permissions">Optional content blocker. It can read and change data on all websites, access your tabs and browsing activity, block or redirect requests, change privacy settings, and store data. Tap Install to allow these permissions.</string>''',
                '''    <string name="raws_setup_ublock_inline_permissions">Can read and change data on all sites and access tabs, activity, and privacy settings.</string>
    <string name="raws_setup_ublock_confirm_install">Confirm install</string>
    <string name="raws_setup_terms_link">&lt;TOS_LINK&gt;Google Terms of Service&lt;/TOS_LINK&gt;</string>''')
    java.write_text(j)
    xml.write_text(x)
