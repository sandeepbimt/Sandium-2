"""Rebrand allowlisted Sandium-owned Android UI copy, not product integrations."""
from pathlib import Path
import re
import sys
from xml.etree import ElementTree as ET

MESSAGE = re.compile(r'(<message\b(?:[^>"\']|"[^"]*"|\'[^\']*\')*?>)(.*?)(</message>)', re.S)
NAME = re.compile(r'\bname\s*=\s*["\']([^"\']+)["\']')
PH = re.compile(r'(<ph\b[^>]*>.*?</ph>|<[^>]+>)', re.S)
BRAND = re.compile(
    r'(?<![\w./@-])(?:Google Chrome|Chrome|Chromium)\b'
    r'(?![./@-]\w|\s+(?:Web Store|for Testing|DevTools|Enterprise|'
    r'Browser Cloud Management|Password Manager|Sync|Projects|Authors)\b)')
CATALOGUES = {'chrome/app/chromium_strings.grd': {'IDS_ACCNAME_APP': None,
                                     'IDS_APP_MENU_PRODUCT_NAME': None,
                                     'IDS_CANT_WRITE_USER_DIRECTORY_SUMMARY': None,
                                     'IDS_EXTENSIONS_INCOGNITO_WARNING': None,
                                     'IDS_EXTENSIONS_ITEM_SHOW_ACCESS_REQUESTS_IN_TOOLBAR': None,
                                     'IDS_EXTENSIONS_MENU_ZERO_STATE_DESC': None,
                                     'IDS_EXTENSIONS_SAFETY_CHECK_NO_PRIVACY_PRACTICES': None,
                                     'IDS_EXTENSIONS_SAFETY_CHECK_OFFSTORE': None,
                                     'IDS_EXTENSIONS_SAFETY_CHECK_OFFSTORE_OFF': None,
                                     'IDS_EXTENSIONS_SAFETY_CHECK_OFFSTORE_ON': None,
                                     'IDS_EXTENSIONS_SAFETY_CHECK_PRIMARY_LABEL': None,
                                     'IDS_EXTENSIONS_SC_DESCRIPTION': None,
                                     'IDS_EXTENSIONS_UNINSTALL': None,
                                     'IDS_EXTENSION_INSTALLED_HEADING': None,
                                     'IDS_EXTENSION_INSTALLED_MANAGE_INFO_IN_MAIN_MENU': None,
                                     'IDS_HISTORY_HISTORY_MENU_ITEM': None,
                                     'IDS_MESSAGE_MISSING_AR_CAMERA_PERMISSION_TEXT': None,
                                     'IDS_MESSAGE_MISSING_CAMERA_PERMISSION_TEXT': None,
                                     'IDS_MESSAGE_MISSING_HAND_TRACKING_PERMISSION_TEXT': None,
                                     'IDS_MESSAGE_MISSING_LOCAL_NETWORK_PERMISSION_TEXT': None,
                                     'IDS_MESSAGE_MISSING_LOCATION_PERMISSION_TEXT': None,
                                     'IDS_MESSAGE_MISSING_MICROPHONE_CAMERA_PERMISSIONS_TEXT': None,
                                     'IDS_MESSAGE_MISSING_MICROPHONE_PERMISSION_TEXT': None,
                                     'IDS_MESSAGE_MISSING_XR_PERMISSION_TEXT': None,
                                     'IDS_NTP_CUSTOMIZE_BUTTON_LABEL': None,
                                     'IDS_PASSWORD_MANAGER_TITLE_BRAND': None,
                                     'IDS_PENDING_CHANGE_WARNING': None,
                                     'IDS_PREFERENCES_CORRUPT_ERROR': None,
                                     'IDS_PRODUCT_NAME': None,
                                     'IDS_PROMPT_DOWNLOAD_CHANGES_SETTINGS': None,
                                     'IDS_PROMPT_MALICIOUS_DOWNLOAD_CONTENT': None,
                                     'IDS_PROMPT_MALICIOUS_DOWNLOAD_URL': None,
                                     'IDS_SAFETY_CHECK_EXTENSIONS_MALWARE': None,
                                     'IDS_SAFETY_CHECK_EXTENSIONS_POLICY_VIOLATION': None,
                                     'IDS_SAFETY_CHECK_EXTENSIONS_UNPUBLISHED': None,
                                     'IDS_SHORT_PRODUCT_NAME': None},
 'chrome/app/generated_resources.grd': {'IDS_CHROME_NO_LONGER_SHOW_WARNINGS_NOTIFICATION_BODY': None,
                                        'IDS_CLEAR_BROWSING_DATA_HISTORY_NOTICE_TITLE': None,
                                        'IDS_DOWNLOAD_LOCAL_DECRYPTION_PROMPT_ALERT': None,
                                        'IDS_EXTENSIONS_BLOCKLISTED_POTENTIALLY_UNWANTED': None,
                                        'IDS_GEOLOCATION_QUIET_PERMISSION_BUBBLE_PREDICTION_SERVICE_DESCRIPTION': None,
                                        'IDS_NEAR_OOM_REDUCTION_MESSAGE_DESCRIPTION': None,
                                        'IDS_NOTIFICATIONS_QUIET_PERMISSION_BUBBLE_PREDICTION_SERVICE_DESCRIPTION': None,
                                        'IDS_SETTINGS_SAFETY_HUB_REVOKED_PERMISSIONS_MENU_NOTIFICATION': None},
 'chrome/browser/ui/android/strings/android_chrome_strings.grd': {'IDS_ACCESSIBILITY_CUSTOM_TAB_MENU_WITH_DOT': None,
                                                                  'IDS_ANDROID_APP_HISTORY_OPEN_FULL': None,
                                                                  'IDS_ANDROID_APP_HISTORY_OPEN_FULL_OTHER_FORMS': None,
                                                                  'IDS_ANDROID_HISTORY_FROM_OTHER_APPS': None,
                                                                  'IDS_ANDROID_HISTORY_FROM_OTHER_APPS_OTHER_FORMS_OF_HISTORY': None,
                                                                  'IDS_AUTOFILL_OPTIONS_CONFIRM_RESTART': None,
                                                                  'IDS_AUTOFILL_OPTIONS_RESTART_PROMPT_PARAGRAPH_1_TEXT': None,
                                                                  'IDS_AUTOFILL_OPTIONS_RESTART_PROMPT_PARAGRAPH_2_TEXT': None,
                                                                  'IDS_AUTO_DARK_MESSAGE_TITLE': None,
                                                                  'IDS_BOTTOM_BAR_EDUCATION_BODY': None,
                                                                  'IDS_BOTTOM_BAR_EDUCATION_TITLE_OPT_IN': None,
                                                                  'IDS_CHROME_HISTORY': None,
                                                                  'IDS_CLEAR_BROWSING_DATA_HISTORY_DIALOG_TITLE': None,
                                                                  'IDS_CONTEXTMENU_OPEN_IN_CHROME_WINDOW': None,
                                                                  'IDS_CONTEXTMENU_OPEN_IN_NEW_CHROME_TAB': None,
                                                                  'IDS_CRASH_RECOVERY_DIALOG_MESSAGE': None,
                                                                  'IDS_CSV_DOWNLOAD_DIALOG_PARAGRAPH2': None,
                                                                  'IDS_CUSTOM_TAB_HISTORY_IPH_BUBBLE_TEXT': None,
                                                                  'IDS_DEFAULT_BROWSER_PROMO_CARD_DESCRIPTION': None,
                                                                  'IDS_DEFAULT_BROWSER_PROMO_MESSAGE_TITLE': None,
                                                                  'IDS_DOWNLOAD_WARNING_BYPASS_DIALOG_ACTION_LEARN_MORE_ACCESSIBILITY_DESCRIPTION': None,
                                                                  'IDS_EXTENSIONS_MENU_MANAGE_APP_MENU_IPH': None,
                                                                  'IDS_FRE_ACTIVITY_LABEL': None,
                                                                  'IDS_FRE_WELCOME': None,
                                                                  'IDS_HISTORY_MANAGER_APP_SPECIFIC_EMPTY_STATE_DESCRIPTION': None,
                                                                  'IDS_HISTORY_MANAGER_EMPTY_STATE_VIEW_OR_OPEN_MORE_HISTORY': None,
                                                                  'IDS_HISTORY_OPEN_IN_CHROME': None,
                                                                  'IDS_HISTORY_OPEN_IN_INCOGNITO_CHROME': 'Open in a '
                                                                                                          'new private '
                                                                                                          'tab',
                                                                  'IDS_IMPROVE_SEARCH_SUGGESTIONS_SUMMARY': None,
                                                                  'IDS_INCOGNITO_REAUTH_LOCK_ACTION_TEXT': 'Turn on '
                                                                                                           'private '
                                                                                                           'tab lock',
                                                                  'IDS_INCOGNITO_REAUTH_PROMO_DESCRIPTION': 'Use your '
                                                                                                            'screen '
                                                                                                            'lock to '
                                                                                                            'open '
                                                                                                            'private '
                                                                                                            'tabs',
                                                                  'IDS_INCOGNITO_REAUTH_PROMO_TITLE': 'Lock private '
                                                                                                      'tabs when you '
                                                                                                      'leave Sandium',
                                                                  'IDS_INCOGNITO_REAUTH_SNACKBAR_TEXT': 'Private tabs '
                                                                                                        'will be '
                                                                                                        'locked when '
                                                                                                        'you leave '
                                                                                                        'Sandium',
                                                                  'IDS_INCOGNITO_WINDOW_REAUTH_PROMO_DESCRIPTION': 'Use '
                                                                                                                   'your '
                                                                                                                   'screen '
                                                                                                                   'lock '
                                                                                                                   'to '
                                                                                                                   'open '
                                                                                                                   'private '
                                                                                                                   'windows',
                                                                  'IDS_INCOGNITO_WINDOW_REAUTH_PROMO_TITLE': 'Lock '
                                                                                                             'private '
                                                                                                             'windows '
                                                                                                             'when you '
                                                                                                             'leave '
                                                                                                             'Sandium',
                                                                  'IDS_IPH_INSTANCE_SWITCHER_TEXT': None,
                                                                  'IDS_KEYBOARD_SHORTCUT_CHROME_FEATURE_GROUP_HEADER': None,
                                                                  'IDS_KEYBOARD_SHORTCUT_OPEN_MENU': None,
                                                                  'IDS_KEYBOARD_SHORTCUT_QUIT_CHROME': None,
                                                                  'IDS_LANGUAGES_SNACKBAR_RESTART': None,
                                                                  'IDS_LANGUAGES_SRP_TITLE': None,
                                                                  'IDS_MENU_CUSTOMIZE_CHROME': None,
                                                                  'IDS_MISSING_STORAGE_PERMISSION_DOWNLOAD_EDUCATION_TEXT': None,
                                                                  'IDS_NOTIFICATION_PERMISSION_RATIONALE_DIALOG_TITLE': None,
                                                                  'IDS_NOTIFICATION_WARNING_BODY': None,
                                                                  'IDS_OFFLINE_PAGES_AUTO_FETCH_IN_PROGRESS_NOTIFICATION_TEXT': None,
                                                                  'IDS_OPEN_FULL_CHROME_HISTORY': None,
                                                                  'IDS_OPTIONS_HOMEPAGE_CHROME_HOMEPAGE': None,
                                                                  'IDS_PASSWORDS_LEAK_DETECTION_SWITCH_SUMMARY': None,
                                                                  'IDS_PASSWORDS_NOT_SECURE_FILLING_DETAILS': None,
                                                                  'IDS_PRELOAD_PAGES_EXTENDED_PRELOADING_BULLET_ONE': None,
                                                                  'IDS_PRELOAD_PAGES_EXTENDED_PRELOADING_BULLET_THREE': None,
                                                                  'IDS_PRELOAD_PAGES_EXTENDED_PRELOADING_BULLET_TWO': None,
                                                                  'IDS_PRELOAD_PAGES_STANDARD_PRELOADING_BULLET_ONE': None,
                                                                  'IDS_PRELOAD_PAGES_STANDARD_PRELOADING_BULLET_THREE': None,
                                                                  'IDS_PRELOAD_PAGES_STANDARD_PRELOADING_BULLET_TWO': None,
                                                                  'IDS_PRELOAD_PAGES_SUMMARY': None,
                                                                  'IDS_RDS_WINDOW_SETTING_MESSAGE_TITLE': None,
                                                                  'IDS_SAFETY_CHECK_DESCRIPTION': None,
                                                                  'IDS_SAFETY_CHECK_PASSWORDS_ERROR': None,
                                                                  'IDS_SAFETY_HUB_ABUSIVE_NOTIFICATION_PERMISSIONS_SUBLABEL': None,
                                                                  'IDS_SAFETY_HUB_AUTOREVOCATION_TOGGLE_SUMMARY': None,
                                                                  'IDS_SAFETY_HUB_DESCRIPTION': None,
                                                                  'IDS_SAFETY_HUB_PERMISSIONS_OK_SUMMARY': None,
                                                                  'IDS_SAFETY_HUB_REMOVED_FOUR_OR_MORE_PERMISSIONS_SUBLABEL': None,
                                                                  'IDS_SAFETY_HUB_REMOVED_ONE_PERMISSION_SUBLABEL': None,
                                                                  'IDS_SAFETY_HUB_REMOVED_THREE_PERMISSIONS_SUBLABEL': None,
                                                                  'IDS_SAFETY_HUB_REMOVED_TWO_PERMISSIONS_SUBLABEL': None,
                                                                  'IDS_SAFETY_HUB_REUSED_PASSWORDS_SUMMARY': None,
                                                                  'IDS_SAFETY_HUB_SAFETY_TIPS_INCOGNITO_TITLE': 'Sandium '
                                                                                                                'private '
                                                                                                                'browsing',
                                                                  'IDS_SAFETY_HUB_SAFETY_TIPS_SAFETY_TOOLS_SUMMARY': None,
                                                                  'IDS_SAFETY_HUB_SAFETY_TIPS_SAFETY_TOOLS_TITLE': None,
                                                                  'IDS_SAFETY_HUB_SAFETY_TIPS_SAFE_BROWSING_SUMMARY': None,
                                                                  'IDS_SAFETY_HUB_SAFETY_TIPS_SECTION_HEADER': None,
                                                                  'IDS_SAFETY_HUB_SAFE_BROWSING_ENHANCED_SUMMARY': None,
                                                                  'IDS_SAFETY_HUB_SUSPICIOUS_NOTIFICATION_PERMISSIONS_SUBLABEL': None,
                                                                  'IDS_SAFETY_HUB_UNSUBSCRIBED_DISRUPTIVE_AND_SUSPICIOUS_NOTIFICATIONS_NOTIFICATION_MESSAGE': None,
                                                                  'IDS_SAFETY_HUB_UNSUBSCRIBED_DISRUPTIVE_NOTIFICATIONS_NOTIFICATION_MESSAGE': None,
                                                                  'IDS_SAFETY_HUB_UNSUBSCRIBED_SUSPICIOUS_NOTIFICATIONS_NOTIFICATION_MESSAGE': None,
                                                                  'IDS_SAFETY_HUB_WEAK_PASSWORDS_SUMMARY': None,
                                                                  'IDS_SAFE_BROWSING_ENHANCED_PROTECTION_BULLET_ONE': None,
                                                                  'IDS_SAFE_BROWSING_STANDARD_PROTECTION_SUMMARY_PROXY': None,
                                                                  'IDS_SEARCH_WIDGET_DESCRIPTION': None,
                                                                  'IDS_SETTINGS_INCOGNITO_TAB_LOCK_SUMMARY_ANDROID_SETTING_ON': 'Use '
                                                                                                                                'your '
                                                                                                                                'screen '
                                                                                                                                'lock '
                                                                                                                                'to '
                                                                                                                                'open '
                                                                                                                                'private '
                                                                                                                                'tabs',
                                                                  'IDS_SETTINGS_INCOGNITO_TAB_LOCK_TITLE': 'Lock '
                                                                                                           'private '
                                                                                                           'tabs when '
                                                                                                           'you leave '
                                                                                                           'Sandium',
                                                                  'IDS_SETTINGS_INCOGNITO_WINDOW_LOCK_SUMMARY_ANDROID_SETTING_ON': 'Use '
                                                                                                                                   'your '
                                                                                                                                   'screen '
                                                                                                                                   'lock '
                                                                                                                                   'to '
                                                                                                                                   'open '
                                                                                                                                   'private '
                                                                                                                                   'windows',
                                                                  'IDS_SETTINGS_INCOGNITO_WINDOW_LOCK_TITLE': 'Lock '
                                                                                                              'private '
                                                                                                              'windows '
                                                                                                              'when '
                                                                                                              'you '
                                                                                                              'leave '
                                                                                                              'Sandium',
                                                                  'IDS_SET_CHROME_AS_YOUR_DEFAULT': None,
                                                                  'IDS_SITE_SEARCH_EXTENSIONS_DESCRIPTION': None,
                                                                  'IDS_SITE_SEARCH_SITE_SEARCH_DESCRIPTION': None,
                                                                  'IDS_STORAGE_MANAGEMENT_ALL_STORAGE_DESCRIPTION': None,
                                                                  'IDS_STORAGE_MANAGEMENT_CLEAR_UNIMPORTANT_DIALOG_TEXT': None,
                                                                  'IDS_STORAGE_MANAGEMENT_RESET_APP_DIALOG_TEXT': None,
                                                                  'IDS_STORAGE_MANAGEMENT_UNIMPORTANT_SITE_DATA_DESCRIPTION': None,
                                                                  'IDS_TWA_CLEAR_DATA_DIALOG_MESSAGE': None,
                                                                  'IDS_TWA_CLEAR_DATA_DIALOG_TITLE': None,
                                                                  'IDS_TWA_POST_UNINSTALL_NOTIFICATION_TEXT': None,
                                                                  'IDS_TWA_RUNNING_IN_CHROME': None,
                                                                  'IDS_TWA_RUNNING_IN_CHROME_V2': None,
                                                                  'IDS_UNSUPPORTED_NUMBER_OF_WINDOWS': None,
                                                                  'IDS_USAGE_STATS_REVOCATION_EXPLANATION': None,
                                                                  'IDS_USAGE_STATS_REVOCATION_PROMPT': None,
                                                                  'IDS_USAGE_STATS_SETTING_TITLE': None},
 'components/browser_ui/strings/android/browser_ui_strings.grd': {'IDS_EDUCATIONAL_TIP_DEFAULT_BROWSER_BOTTOM_SHEET_DESCRIPTION': None,
                                                                  'IDS_EDUCATIONAL_TIP_DEFAULT_BROWSER_BOTTOM_SHEET_THIRD_STEP': None,
                                                                  'IDS_EDUCATIONAL_TIP_DEFAULT_BROWSER_BOTTOM_SHEET_THIRD_STEP_ACCESSIBILITY': None,
                                                                  'IDS_EDUCATIONAL_TIP_DEFAULT_BROWSER_DESCRIPTION': None,
                                                                  'IDS_NTP_CUSTOMIZATION_CHROME_COLORS_BOTTOM_SHEET_OPENED_FULL': None,
                                                                  'IDS_NTP_CUSTOMIZATION_CHROME_COLORS_BOTTOM_SHEET_OPENED_HALF': None,
                                                                  'IDS_NTP_CUSTOMIZATION_THEME_BOTTOM_SHEET_CHROME_COLORS_OPTION': None,
                                                                  'IDS_NTP_CUSTOMIZATION_THEME_BOTTOM_SHEET_DEFAULT_OPTION': None,
                                                                  'IDS_PAGE_INFO_COOKIES_BLOCKING_RESTART_TODAY_TITLE': None,
                                                                  'IDS_PAGE_INFO_COOKIES_BLOCKING_RESTART_TRACKING_PROTECTION_TITLE': None,
                                                                  'IDS_PAGE_ZOOM_INCLUDE_OS_ADJUSTMENT_SUMMARY': None,
                                                                  'IDS_USE_CHROME_BY_DEFAULT': None},
 'components/browser_ui/strings/android/site_settings.grdp': {'IDS_SETTINGS_PRIVACY_AND_SECURITY_ADVANCED_PROTECTION_SECTION_MESSAGE': None,
                                                              'IDS_WEBSITE_SETTINGS_CATEGORY_AUTO_DARK_ALLOWED': None,
                                                              'IDS_WEBSITE_SETTINGS_CATEGORY_JAVASCRIPT_OPTIMIZER_A11Y': None,
                                                              'IDS_WEBSITE_SETTINGS_CATEGORY_JAVASCRIPT_OPTIMIZER_PAGE_DESCRIPTION': None,
                                                              'IDS_WEBSITE_SETTINGS_CATEGORY_JAVASCRIPT_OPTIMIZER_TOGGLE': None,
                                                              'IDS_WEBSITE_SETTINGS_JAVASCRIPT_OPTIMIZER_ALLOWED': None,
                                                              'IDS_WEBSITE_SETTINGS_JAVASCRIPT_OPTIMIZER_BLOCKED': None,
                                                              'IDS_WEBSITE_SETTINGS_SINGLE_WEBSITE_JAVASCRIPT_OPTIMIZER_TOGGLE': None},
 'components/components_chromium_strings.grd': {'IDS_ERRORPAGES_SUMMARY_BLOCKED_BY_CLIENT': None},
 'components/error_page_strings.grdp': {'IDS_ERRORPAGES_CANCEL_SAVE_PAGE_BUTTON': None},
 'components/new_or_sad_tab_strings.grdp': {'IDS_SAD_TAB_RELOAD_RESTART_BROWSER': None},
 'components/omnibox_pedal_ui_strings.grdp': {'IDS_ACC_OMNIBOX_PEDAL_MANAGE_CHROME_SETTINGS': None,
                                              'IDS_ACC_OMNIBOX_PEDAL_MANAGE_CHROME_SETTINGS_SUFFIX': None,
                                              'IDS_ACC_OMNIBOX_PEDAL_MANAGE_SITE_SETTINGS': None,
                                              'IDS_ACC_OMNIBOX_PEDAL_MANAGE_SITE_SETTINGS_SUFFIX': None,
                                              'IDS_ACC_OMNIBOX_PEDAL_VIEW_CHROME_HISTORY': None,
                                              'IDS_ACC_OMNIBOX_PEDAL_VIEW_CHROME_HISTORY_SUFFIX': None,
                                              'IDS_OMNIBOX_PEDAL_MANAGE_CHROME_SETTINGS_SUGGESTION_CONTENTS': None,
                                              'IDS_OMNIBOX_PEDAL_MANAGE_SITE_SETTINGS_SUGGESTION_CONTENTS': None,
                                              'IDS_OMNIBOX_PEDAL_VIEW_CHROME_HISTORY_HINT': None,
                                              'IDS_OMNIBOX_PEDAL_VIEW_CHROME_HISTORY_SUGGESTION_CONTENTS': None},
 'components/omnibox_strings.grdp': {'IDS_ACC_OMNIBOX_ACTION_HISTORY_CLUSTERS_SEARCH': None,
                                     'IDS_ACC_OMNIBOX_ACTION_HISTORY_CLUSTERS_SEARCH_SUFFIX': None,
                                     'IDS_OMNIBOX_ACTION_HISTORY_CLUSTERS_SEARCH_SUGGESTION_CONTENTS': None},
 'components/password_manager_strings.grdp': {'IDS_PASSWORD_MANAGER_LEAK_HELP_MESSAGE': None},
 'components/permissions_strings.grdp': {'IDS_LOCATION_QUIET_PERMISSION_MESSAGE_UI_PREDICTION_SERVICE': None,
                                         'IDS_NOTIFICATION_QUIET_PERMISSION_INFOBAR_PREDICTION_SERVICE_MESSAGE': None},
 'components/privacy_sandbox_strings.grd': {'IDS_PRIVACY_GUIDE_COOKIE_SETTINGS_ALLOW_THINGS_TO_CONSIDER_BULLET_TWO': None,
                                            'IDS_SETTINGS_COOKIES_BLOCK_THIRD_PARTY_SETTINGS_ALLOW_BULLET_THREE': None},
 'components/security_interstitials_strings.grdp': {'IDS_ABH_PROMPT_SITE_ENGAGEMENT_PRIMARY_PARAGRAPH': None,
                                                    'IDS_ABH_PROMPT_TYPICALLY_SECURE_BROWSING_PRIMARY_PARAGRAPH': None,
                                                    'IDS_CLOCK_ERROR_EXPLANATION': None,
                                                    'IDS_HARMFUL_V3_EXPLANATION_PARAGRAPH': None,
                                                    'IDS_HARMFUL_V3_PRIMARY_PARAGRAPH': None,
                                                    'IDS_HTTPS_ONLY_MODE_FOR_TYPICALLY_SECURE_BROWSING_PRIMARY_PARAGRAPH': None,
                                                    'IDS_HTTPS_ONLY_MODE_WITH_SITE_ENGAGEMENT_PRIMARY_PARAGRAPH': None,
                                                    'IDS_MALWARE_V3_EXPLANATION_PARAGRAPH': None,
                                                    'IDS_MALWARE_V3_PRIMARY_PARAGRAPH': None,
                                                    'IDS_MITM_SOFTWARE_HEADING': None,
                                                    'IDS_PHISHING_V4_EXPLANATION_PARAGRAPH': None,
                                                    'IDS_PHISHING_V4_PRIMARY_PARAGRAPH': None,
                                                    'IDS_SSL_NONOVERRIDABLE_INVALID': None,
                                                    'IDS_SSL_NONOVERRIDABLE_MORE': None},
 'ui/android/java/strings/android_ui_strings.grd': {'IDS_ACCESSIBILITY_TOOLBAR_BTN_MENU': None}}


def rewritten(source, approved):
    seen = set()
    touched = set()

    def relocate(m):
        hit = NAME.search(m[1])
        if not hit or hit[1] not in approved:
            return m[0]
        name, old = hit[1], m[2]
        seen.add(name)
        explicit = approved[name]
        parts = PH.split(old)
        if explicit is not None:
            if len(parts) != 1:
                raise ValueError(f"Unexpected placeholder in fixed wording {name}")
            core = old.strip()
            if core == explicit:
                return m[0]
            if not re.fullmatch(
                    r"(?:Lock (?:Incognito|private) (?:tabs|windows) when you leave (?:Chrome|Chromium|Sandium)|"
                    r"Use (?:your )?screen lock to (?:see|open) (?:open )?(?:Incognito|private) (?:tabs|windows)|"
                    r"Turn on (?:Incognito|private tab) lock|(?:Incognito|Private) tabs will be locked when you leave "
                    r"(?:Chrome|Chromium|Sandium)|Open in Incognito (?:Chrome|Chromium|Sandium) tab|"
                    r"(?:Chrome|Chromium|Sandium) Incognito)", core):
                raise ValueError(f"Unexpected wording for {name}: {core!r}")
            new = old.replace(core, explicit, 1)
        else:
            new = ''.join(BRAND.sub('Sandium', part) if i % 2 == 0 else part
                          for i, part in enumerate(parts))
        if new != old:
            touched.add(name)
        return m[1] + new + m[3]

    updated = MESSAGE.sub(relocate, source)
    ET.fromstring(updated)
    return updated, seen, touched


def stage(root):
    changes = {}
    count = 0
    for rel, approved in CATALOGUES.items():
        path = root / rel
        if path.is_symlink():
            raise ValueError(f"Unexpected symlink: {rel}")
        old = path.read_text()
        new, seen, touched = rewritten(old, approved)
        required = {name for name, val in approved.items() if val is not None}
        if missing := required - seen:
            raise ValueError(f"Missing reviewed Private tab resources: {sorted(missing)}")
        if len(seen) < len(approved) * 0.80:
            raise ValueError(f"Unexpected Android branding catalogue version: {rel}")
        if new != old:
            changes[path] = new
        count += len(touched)
    for path, source in changes.items():
        path.write_text(source)
    print(f"SANDIUM_CHROME_BRANDING_AUDITED={count} updated message IDs across {len(changes)} catalogues",
          flush=True)


if __name__ == '__main__':
    stage(Path(sys.argv[1]))
