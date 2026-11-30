"""Replace the Welcome uBO info dialog with a short inline disclosure."""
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
        // Install is an explicit grant, so keep the key permissions visible
        // without adding a dialog, button, or separate card.
        var permissions = text(R.string.raws_setup_ublock_inline_permissions, 12, SECONDARY);
        permissions.setPaddingRelative(dp(12), 0, dp(12), dp(8));
        group.addView(permissions, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        refreshWelcomeUblockCard();
    }''')
    x = replace(x, '<string name="raws_setup_ublock_title">uBlock Origin</string>',
                '<string name="raws_setup_ublock_title">uBlock Origin (recommended)</string>')
    x = replace(x, '    <string name="raws_setup_ublock_permissions_icon" translatable="false">ⓘ</string>\n', '')
    x = replace(x, '    <string name="raws_setup_ublock_permissions_title">uBlock Origin permissions</string>\n', '')
    x = replace(x, '''    <string name="raws_setup_ublock_permissions">Optional content blocker. It can read and change data on all websites, access your tabs and browsing activity, block or redirect requests, change privacy settings, and store data. Tap Install to allow these permissions.</string>''',
                '''    <string name="raws_setup_ublock_inline_permissions">Can read and change data on all sites and access tabs, activity, and privacy settings.</string>''')
    java.write_text(j)
    xml.write_text(x)
