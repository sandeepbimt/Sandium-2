"""Project-local Settings UI decorations for native module and runtime preferences."""
import re

PROGUARD = "chrome/android/proguard/main.flags"
ACTIVITY = "chrome/android/java/src/org/chromium/chrome/browser/settings/SettingsActivity.java"
AUTOFILL = ("chrome/browser/autofill/android/java/src/org/chromium/chrome/browser/"
            "autofill/settings/options/AutofillOptionsFragment.java")
AUTOFILL_KEY = "sandium_android_autofill_service_icon"
CHROME = "org.chromium.chrome.browser."
COMP = "org.chromium.components.browser_ui."
# Explicit owner and preference keys only. Never decorate arbitrary provider/website
# records, generic controls, radio options, headers, summaries or accounts.
PAGES = {
    CHROME+"download.settings.DownloadSettings": {
        "location_change": "folder", "location_prompt_enabled": "prompt",
        "auto_open_pdf_enabled": "document",
    },
    CHROME+"autofill.settings.options.AutofillOptionsFragment": {
        AUTOFILL_KEY: "autofill", "autofill_ai_switch": "sparkle",
        "autofill_ai_authentication_switch": "lock",
    },
    CHROME+"settings.RawsProtectionSettings": {
        "raws.fingerprint.enabled": "fingerprint", "raws_cookie_control": "cookie_rules",
    },
    CHROME+"privacy.settings.PrivacySettings": {
        "clear_browsing_data": "delete", "privacy_guide": "guide", "third_party_cookies": "cookie",
        "do_not_track": "eye_off", "universal_opt_out": "stop", "preload_pages": "amp",
        "incognito_lock": "lock", "safe_browsing": "safe_browsing", "password_leak_detection": "key",
        "https_first_mode": "lock", "https_first_mode_legacy": "lock", "secure_dns": "network",
        "javascript_optimizer": "code", "can_make_payment": "payment",
    },
    CHROME+"about_settings.AboutChromeSettings": {
        "application_version": "app_version", "os_version": "phone",
        "legal_information": "document",
    },
    CHROME+"ssl.HttpsFirstModeSettingsFragment": {"https_first_mode_switch": "lock"},
    CHROME+"image_descriptions.ImageDescriptionsSettings": {
        "image_descriptions_switch": "image_description",
    },
    CHROME+"toolbar.adaptive.settings.AdaptiveToolbarSettingsFragment": {
        "toolbar_shortcut_switch": "shortcut",
    },
    CHROME+"contextualsearch.ContextualSearchSettingsFragment": {
        "contextual_search_switch": "context_search", "see_better_results_switch": "sparkle",
    },
    COMP+"site_settings.SiteSettings": {
        "all_sites":"globe", "device_location":"pin", "camera":"camera", "microphone":"mic",
        "notifications":"bell", "storage_access":"folder", "sensors":"trace", "nfc":"network",
        "usb":"usb", "serial_port":"code", "hid_devices":"widget", "file_editing":"list_edit",
        "clipboard":"clipboard", "bluetooth":"bluetooth", "bluetooth_scanning":"bluetooth",
        "virtual_reality":"headset", "augmented_reality":"camera", "hand_tracking":"accessibility",
        "idle_detection":"clock", "window_management":"tabs", "auto_picture_in_picture":"pip",
        "local_network":"network", "loopback_network":"network", "third_party_cookies":"cookie",
        "javascript":"code", "popups":"tabs", "sound":"speaker", "ads":"lens",
        "protected_content":"lock", "federated_identity_api":"key", "anti_abuse":"lens",
        "site_data":"folder", "request_desktop_site":"browser", "auto_dark_web_content":"moon",
        "background_sync":"sync", "automatic_downloads":"download", "javascript_optimizer":"code",
        "zoom":"zoom", "use_storage":"archive", "permission_autorevocation":"undo",
    },
    COMP+"site_settings.SingleCategorySettings": {
        "binary_toggle":"sliders", "add_exception":"plus", "notifications_vibrate":"bell",
        "notifications_quiet_ui":"bell", "desktop_site_window":"browser", "cookie_toggle":"cookie",
    },
    CHROME+"about_settings.LegalInformationSettings": {
        "open_source_license":"code", "google_terms_of_service":"document",
        "chrome_additional_terms_of_service":"document", "privacy_policy":"lock",
    },
    CHROME+"homepage.settings.HomepageSettings": {"homepage_switch":"home"},
    CHROME+"appearance.settings.TabPositionSettingsFragment": {"expand_tabs_on_hover_switch":"tabs"},
    CHROME+"privacy.settings.DoNotTrackSettings": {"do_not_track_switch":"eye_off"},
    CHROME+"privacy.settings.UniversalOptOutSettings": {"universal_opt_out_switch":"stop"},
    CHROME+"privacy.secure_dns.SecureDnsSettings": {"secure_dns_switch":"lock", "secure_dns_provider":"network"},
    CHROME+"language.settings.LanguageSettings": {
        "app_language_preference":"language", "content_languages_preference":"globe",
        "preferred_languages":"globe", "translate_switch":"translate",
        "translate_settings_target_language":"language", "translate_settings_always_languages":"translate",
        "translate_settings_never_languages":"stop",
    },
    CHROME+"safe_browsing.settings.StandardProtectionSettingsFragment": {"extended_reporting":"lens"},
    CHROME+"tracing.settings.TracingSettings": {
        "default_categories":"trace", "non_default_categories":"sliders", "mode":"list_edit",
        "start_recording":"record", "share_trace":"external",
    },
    CHROME+"browsing_data.ClearBrowsingDataFragment": {
        "time_period_spinner":"clock", "clear_history_checkbox":"history_off",
        "clear_cookies_checkbox":"cookie", "clear_cache_checkbox":"archive", "clear_tabs_checkbox":"tabs",
        "clear_passwords_checkbox":"key", "clear_form_data_checkbox":"autofill",
        "clear_site_settings_checkbox":"sliders", "password_manager_link_out":"key",
        "search_history_link_out_other_dse":"search", "search_history_link_out":"search", "my_activity_link_out":"trace",
    },
    CHROME+"tasks.tab_management.TabsSettings": {
        "archive_settings_entrypoint":"archive", "auto_open_synced_tab_groups_switch":"sync",
        "share_titles_and_urls_with_os_switch":"external", "chrome_suggestions_in_other_apps_switch":"sparkle",
        "cct_always_open_in_browser":"browser",
    },
    CHROME+"tasks.tab_management.archived_tabs.TabArchiveSettingsFragment": {
        "tab_archive_time_delta":"clock", "tab_archive_include_duplicate_tabs":"tabs",
        "tab_archive_allow_autodelete":"delete",
    },
    COMP+"site_settings.SingleWebsiteSettings": {
        "os_permissions_warning":"lock", "os_permissions_warning_extra":"lock",
        "clear_data":"delete", "reset_site_button":"undo",
    },
    COMP+"accessibility.AccessibilitySettings": {
        "page_zoom_default_zoom":"zoom", "zoom_info":"info", "page_zoom_include_os_adjustment":"accessibility",
        "page_zoom_always_show":"zoom", "force_enable_zoom":"zoom", "reader_for_accessibility":"guide",
        "reader_enable_links":"external", "caret_browsing":"cursor", "captions":"caption",
        "image_descriptions":"camera", "touchpad_overscroll_history_navigation":"undo",
    },
}
ART = {
    "cookie_rules":"M20.5 12.5 A8.5 8.5 0 1 1 11.5 3.5 Q11 8 15.5 8 L15.5 9 M7 10 H7.1 M7.5 14 H7.6 M12 19 L14.5 21.5 L21 15",
    "safe_browsing":"M12 2.8 L20 6.3 V11.6 C20 16.3 16.8 19.5 12 21.2 C7.2 19.5 4 16.3 4 11.6 V6.3 Z M15.8 11.5 A3.8 3.8 0 1 1 8.2 11.5 A3.8 3.8 0 1 1 15.8 11.5 Z M8.6 10 H15.4 M9 13 H15 M12 7.8 Q9.5 11.5 12 15.2 Q14.5 11.5 12 7.8",
    "payment":"M4 5 H20 A1 1 0 0 1 21 6 V18 A1 1 0 0 1 20 19 H4 A1 1 0 0 1 3 18 V6 A1 1 0 0 1 4 5 Z M3 9 H21 M7 14 H11 M15 14 H17",
    "fingerprint":"M4 10 Q5 3 12 3 Q19 3 20 10 M3 14 Q3 7 12 7 Q20 7 20 14 V17 M7 20 Q8 16 8 12 Q8 10 12 10 Q16 10 16 14 Q16 18 18 20 M11 22 Q13 19 12 14",
    "app_version":"M5 7 H19 V19 H5 Z M8 7 V4 H16 V7 M9 13 L11.5 15.5 L15.5 11.5",
    "phone":"M8 3 H16 A2 2 0 0 1 18 5 V19 A2 2 0 0 1 16 21 H8 A2 2 0 0 1 6 19 V5 A2 2 0 0 1 8 3 Z M10 17.5 H14",
    "image_description":"M3 5 H21 V15 H3 Z M4 13 L8 9 L12 13 L16 10 L20 13 M5 19 H15 M18 19 H21",
    "shortcut":"M5 5 H19 V19 H5 Z M8 16 L16 8 M11 8 H16 V13",
    "context_search":"M6 4 H3 V7 M18 4 H21 V7 M3 17 V20 H6 M21 17 V20 H18 M14.2 13.8 L17.5 17 M15.3 10.8 A4.5 4.5 0 1 1 6.3 10.8 A4.5 4.5 0 1 1 15.3 10.8 Z",
    "record":"M21 12 A9 9 0 1 1 3 12 A9 9 0 1 1 21 12 Z M15 12 A3 3 0 1 1 9 12 A3 3 0 1 1 15 12 Z",
    "cursor":"M9 4 H15 M12 4 V20 M9 20 H15 M4 8 V5 H6 M18 5 H20 V8",
    "caption":"M3 5 H21 V19 H3 Z M10 10 C6 7 5 17 10 14 M17 10 C13 7 12 17 17 14",
    "search":"M15.8 15.8 L21 21 M17.5 10.5 A7 7 0 1 1 3.5 10.5 A7 7 0 1 1 17.5 10.5 Z",
    "translate":"M3 6 H13 M8 3 V6 M11 6 C10.5 10 8 13.2 4 16 M6 9 C7 11.5 8.7 13.3 11 15 M12 21 L16 11 L20 21 M13.5 17 H18.5",

    "prompt":"M4 4 H20 V16 H11 L7 20 V16 H4 Z M9.4 8 A2.6 2.4 0 0 1 14.5 8 C14.5 9.5 12 10.3 12 11.8 M12 14 H12.1",
    "document":"M6 3 H14 L18 7 V21 H6 Z M14 3 V8 H18 M9 12 H15 M9 16 H15",
    "guide":"M12 5 C8.5 2.9 5.9 3.4 3.5 4.7 V18.3 C6.8 17 9 17.2 12 19 V5 Z M12 5 C15.5 2.9 18.1 3.4 20.5 4.7 V18.3 C17.2 17 15 17.2 12 19",
    "eye_off":"M4 4 L20 20 M9 5 C10 4.6 11 4.4 12 4.4 C16.2 4.4 19.3 7.2 21 12 C20.4 13.5 19.6 14.8 18.6 15.8 M15.3 18.6 C14.2 19.1 13.1 19.4 12 19.4 C7.8 19.4 4.7 16.6 3 12 C3.8 10.1 4.8 8.4 6.1 7.2",
    "stop":"M8 3 H16 L21 8 V16 L16 21 H8 L3 16 V8 Z M8 12 H16",
    "key":"M14 11 A5 5 0 1 0 9.5 6.2 L3 12.7 V17 H7 L8.5 15.5 V13 H11 L14 10 M15 6 H15.1",
    "globe":"M21 12 A9 9 0 1 1 3 12 A9 9 0 1 1 21 12 Z M3.7 12 H20.3 M12 3 C7 8 7 16 12 21 C17 16 17 8 12 3 Z",
    "pin":"M12 21 C7 16 5.5 13.9 5.5 10 A6.5 6.5 0 1 1 18.5 10 C18.5 13.9 17 16 12 21 Z M14 10 A2 2 0 1 1 10 10 A2 2 0 1 1 14 10 Z",
    "camera":"M3 7 H7 L9 4 H15 L17 7 H21 V20 H3 Z M16 13 A4 4 0 1 1 8 13 A4 4 0 1 1 16 13 Z",
    "mic":"M9 5 A3 3 0 0 1 15 5 V11 A3 3 0 0 1 9 11 Z M6 10 V11 A6 6 0 0 0 18 11 V10 M12 17 V21 M9 21 H15",
    "usb":"M12 21 V3 L9.5 5.5 M12 3 L14.5 5.5 M12 15 L6.5 11 V8 M12 17 L17.5 12 V9 M16 6 H19 V9 H16 Z",
    "clipboard":"M8 5 H5 V21 H19 V5 H16 M9 3 H15 V8 H9 Z M8 13 H16 M8 17 H14",
    "bluetooth":"M12 3 V21 L17 16.5 L7 7.5 M12 3 L17 7.5 L7 16.5",
    "headset":"M3 13 H8 V19 H5 L3 17 V11 A9 9 0 0 1 21 11 V17 L19 19 H16 V13 H21",
    "clock":"M21 12 A9 9 0 1 1 3 12 A9 9 0 1 1 21 12 Z M12 7 V12 L16 14",
    "pip":"M3 4 H21 V20 H3 Z M13 11 H19 V17 H13 Z",
    "speaker":"M4 9 H8 L13 5 V19 L8 15 H4 Z M16 9 A4 4 0 0 1 16 15 M18 5.5 A8 8 0 0 1 18 18.5",
    "sync":"M4 10 A8 8 0 0 1 18 6 L20 8 M20 4 V8 H16 M20 14 A8 8 0 0 1 6 18 L4 16 M4 20 V16 H8",
    "zoom":"M15.8 15.8 L21 21 M17.5 10.5 A7 7 0 1 1 3.5 10.5 A7 7 0 1 1 17.5 10.5 Z M7.5 10.5 H13.5 M10.5 7.5 V13.5",
    "plus":"M12 4 V20 M4 12 H20",
}
def required_glyphs():
    return {glyph for rows in PAGES.values() for glyph in rows.values()}

def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Expected exact native Settings anchor: {old[:150]}")
    return source.replace(old, new)

def decorate_autofill(source):
    return once(source, "            mAndroidAutofillSettings = row;\n",
                f'            row.setKey("{AUTOFILL_KEY}");\n'
                "            mAndroidAutofillSettings = row;\n")

def emit_map():
    result=[]
    for owner, entries in PAGES.items():
        result.append(f'            case "{owner}" -> switch (key) {{')
        for key, glyph in entries.items():
            result.append(f'                case "{key}" -> R.drawable.sandium_setting_{glyph};')
        result.extend(["                default -> 0;", "            };"])
    return "\n".join(result)

def decorate_activity(source):
    marker = "        mContainmentHelper.registerCallbacks(fragmentManager);\n"
    source = once(source, marker, """        fragmentManager.registerFragmentLifecycleCallbacks(
                new FragmentManager.FragmentLifecycleCallbacks() {
                    @Override
                    public void onFragmentViewCreated(
                            FragmentManager fm, Fragment fragment, View view, @Nullable Bundle state) {
                        if (fragment instanceof PreferenceFragmentCompat preferences) {
                            decorateSandiumNestedSettings(preferences);
                        }
                    }
                },
                /* recursive= */ true);
""" + marker)
    marker = """    public void onPreferencesUpdated(PreferenceFragmentCompat fragment) {
        mContainmentHelper.postUpdateContainmentOnLayout(fragment);
    }
"""
    owners = ",\n                ".join(f'"{owner}"' for owner in PAGES)
    payload = """    public void onPreferencesUpdated(PreferenceFragmentCompat fragment) {
        decorateSandiumNestedSettings(fragment);
        mContainmentHelper.postUpdateContainmentOnLayout(fragment);
    }

    private void decorateSandiumNestedSettings(PreferenceFragmentCompat fragment) {
        if (!"io.github.sandeepbimt.raws".equals(getPackageName())) {
            // Sandium flavors use their own package identifier.
            return;
        }
        String owner = fragment.getClass().getName();
        boolean eligibleOwner = switch (owner) {
            case """ + owners + """ -> true;
            default -> false;
        };
        if (!eligibleOwner) return;
        var screen = fragment.getPreferenceScreen();
        if (screen == null) return;
        decorateSandiumSettingsGroup(screen, owner);
    }

    private void decorateSandiumSettingsGroup(androidx.preference.PreferenceGroup group, String owner) {
        for (int i = 0; i < group.getPreferenceCount(); ++i) {
            Preference row = group.getPreference(i);
            if (row instanceof androidx.preference.PreferenceGroup child) {
                decorateSandiumSettingsGroup(child, owner);
                continue;
            }
            String key = row.getKey();
            if (key == null) continue;
            int icon = sandiumNestedSettingsIcon(owner, key);
            if (icon != 0 && row.getIcon() == null) row.setIcon(icon);
        }
    }

    private static int sandiumNestedSettingsIcon(String owner, String key) {
        return switch (owner) {
""" + emit_map() + """
            default -> 0;
        };
    }
"""
    return once(source, marker, payload)
