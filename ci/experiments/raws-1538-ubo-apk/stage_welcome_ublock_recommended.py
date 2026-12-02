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
    java.write_text(j)
    xml.write_text(x)
