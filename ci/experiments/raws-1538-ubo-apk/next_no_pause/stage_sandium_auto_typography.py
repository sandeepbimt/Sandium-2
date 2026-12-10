"""Stage Sandium Auto Typography on the existing first-layout text path."""
from pathlib import Path
import sys

JAVA = "chrome/android/java/src/org/chromium/chrome/browser/appearance/settings/"
PREF = JAVA + "RawSPageText.java"
DIALOG = JAVA + "RawSPageTextDialog.java"
STRINGS = "chrome/android/java/res/values/raws_main_settings_strings.xml"
CLIENT = "chrome/browser/chrome_content_browser_client.cc"
PAGE = "content/browser/renderer_host/page_impl.h"
SETTINGS = "third_party/blink/renderer/build/scripts/templates/settings_base.h.tmpl"
DOCUMENT = "third_party/blink/renderer/core/dom/document.cc"

# Reuse the pre-layout user stylesheet. Only regular article paragraphs, never
# embedded documents or UI-like regions. No selectors outside article bodies.
ARTICLE = (":where(article,[role=article],[itemprop~=articleBody],"
           ".article-body,.article-content,.story-body,.story_details,"
           ".story-with-main-sec .field--name-body) p")
EXCLUDE = ("nav,header,footer,aside,form,button,textarea,input,select,figure,"
           "table,pre,code,[role=navigation],[role=button],[role=textbox],"
           "[role=dialog],[contenteditable]:not([contenteditable=false]),"
           "[aria-hidden=true],[hidden],[inert],.comments,#comments,.paywall,"
           ".ie-premium-content-block")
RULE = (ARTICLE + ":not(:where(" + EXCLUDE + "))"
        ":not(:where(" + EXCLUDE + ") *){font-size:16px !important;}")

# Match a primary article headline, not every H1. The structural fallback needs
# article metadata and a single, direct top-level heading. Explicit headline
# semantics and the known infinite-scroll article layout are separate paths.
HEADLINE_CANDIDATES = (
    ":is(:where(main,[role=main]):not(:has(> :not(:where(article,[role=article])) :where(article,[role=article]))) > :where(article,[role=article]), :where(main,[role=main]) > :only-child > :where(article,[role=article])):nth-child(1 of :where(article,[role=article])):not(:has(~ :where(article,[role=article]))) > header:not(header ~ header):not(:has(~ header)) > :is(h1,[role=heading][aria-level='1'])[itemprop~='headline']:not(:is(h1,[role=heading][aria-level='1'])[itemprop~='headline'] ~ :is(h1,[role=heading][aria-level='1'])[itemprop~='headline']):not(:has(~ :is(h1,[role=heading][aria-level='1'])[itemprop~='headline']))",
    ":is(:where(main,[role=main]):not(:has(> :not(:where(article,[role=article])) :where(article,[role=article]))) > :where(article,[role=article]), :where(main,[role=main]) > :only-child > :where(article,[role=article])):nth-child(1 of :where(article,[role=article])):not(:has(~ :where(article,[role=article]))) > header:not(header ~ header):not(:has(~ header)):not(:has(> :is(h1,[role=heading][aria-level='1'])[itemprop~='headline'])) > :nth-child(1 of :has(> :is(h1,[role=heading][aria-level='1'])[itemprop~='headline'])):nth-last-child(1 of :has(> :is(h1,[role=heading][aria-level='1'])[itemprop~='headline'])) > :is(h1,[role=heading][aria-level='1'])[itemprop~='headline']:not(:is(h1,[role=heading][aria-level='1'])[itemprop~='headline'] ~ :is(h1,[role=heading][aria-level='1'])[itemprop~='headline']):not(:has(~ :is(h1,[role=heading][aria-level='1'])[itemprop~='headline']))",
    "head:has(> meta[property='og:type'][content='article' i]) + body :is(:where(main,[role=main]):not(:has(> :not(:where(article,[role=article])) :where(article,[role=article]))) > :where(article,[role=article]), :where(main,[role=main]) > :only-child > :where(article,[role=article])):nth-child(1 of :where(article,[role=article])):not(:has(~ :where(article,[role=article]))) > header:not(header ~ header):not(:has(~ header)):not(:has(:is(h1,[role=heading][aria-level='1'])[itemprop~='headline'])) > :is(h1,[role=heading][aria-level='1']):not(:is(h1,[role=heading][aria-level='1']) ~ :is(h1,[role=heading][aria-level='1'])):not(:has(~ :is(h1,[role=heading][aria-level='1'])))",
    "head:has(> meta[property='og:type'][content='article' i]) + body :is(:where(main,[role=main]):not(:has(> :not(:where(article,[role=article])) :where(article,[role=article]))) > :where(article,[role=article]), :where(main,[role=main]) > :only-child > :where(article,[role=article])):nth-child(1 of :where(article,[role=article])):not(:has(~ :where(article,[role=article]))):not(:has(> header :is(h1,[role=heading][aria-level='1']), :is(h1,[role=heading][aria-level='1'])[itemprop~='headline'])) > :is(h1,[role=heading][aria-level='1']):not(:is(h1,[role=heading][aria-level='1']) ~ :is(h1,[role=heading][aria-level='1'])):not(:has(~ :is(h1,[role=heading][aria-level='1'])))",
    ".article_wrapper > .article_consum_wrapper:nth-child(1 of .article_consum_wrapper) > .page_left_wrapper > h1.article_title:not(h1.article_title ~ h1.article_title):not(:has(~ h1.article_title))",
)
HEADLINE_EXCLUSIONS = ":not(:where(nav,aside,footer,form,button,figure,table,[role=navigation],[role=dialog],[itemprop~=author],[itemprop~=name],[contenteditable]:not([contenteditable=false]),[aria-hidden=true],[hidden],[inert],.related-posts-container,.related-articles,.comments,.paywall,.ad)):not(:where(nav,aside,footer,form,button,figure,table,[role=navigation],[role=dialog],[itemprop~=author],[itemprop~=name],[contenteditable]:not([contenteditable=false]),[aria-hidden=true],[hidden],[inert],.related-posts-container,.related-articles,.comments,.paywall,.ad) *)"
HEADLINE_RULE = (":is(" + ",".join(HEADLINE_CANDIDATES) + ")" + HEADLINE_EXCLUSIONS
                 + "{font-size:20px !important;line-height:1.25 !important;}")

def once(text, anchor, result):
    if text.count(anchor) != 1:
        raise ValueError(f"Auto Typography anchor mismatch: {anchor!r}")
    return text.replace(anchor, result, 1)

def stage(root):
    changes = {}
    def edit(name, anchor, result):
        path = root / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Unsafe Auto Typography input: {name}")
        original = changes[path] if path in changes else path.read_text(encoding="utf-8")
        changes[path] = once(original, anchor, result)

    java_key = '    private static final String PREF = "sandium.page_text.policy_v2";'
    edit(PREF, java_key, java_key + '\n    private static final String AUTO_PREF = "sandium.page_text.auto_typography";')
    old_can_write = '        return canRead(profile) && !UserPrefs.get(profile).isManagedPreference(PREF);'
    edit(PREF, old_can_write, '''        return canRead(profile)
                && !UserPrefs.get(profile).isManagedPreference(PREF)
                && !UserPrefs.get(profile).isManagedPreference(AUTO_PREF);
    }

    static boolean auto(Profile profile) {
        return !canRead(profile) || UserPrefs.get(profile).getBoolean(AUTO_PREF);''')
    edit(PREF, '    static boolean save(Profile profile, int scale, boolean justify) {',
               '    static boolean save(Profile profile, int scale, boolean justify, boolean auto) {')
    edit(PREF, '        return read(profile) == packed;',
               '        UserPrefs.get(profile).setBoolean(AUTO_PREF, auto);\n'
               '        return read(profile) == packed && auto(profile) == auto;')

    edit(DIALOG, 'import android.widget.CheckBox;', 'import android.view.View;\nimport android.widget.CheckBox;')
    edit(DIALOG, 'import android.widget.SeekBar;', 'import android.widget.SeekBar;\nimport android.widget.Switch;')
    edit(DIALOG, '        TextView size = new TextView(context);', '''        Switch autoTypography = new Switch(context);
        autoTypography.setText(R.string.sandium_auto_typography_title);
        autoTypography.setChecked(RawSPageText.auto(profile));
        body.addView(autoTypography);

        TextView autoSummary = new TextView(context);
        autoSummary.setText(R.string.sandium_auto_typography_summary);
        body.addView(autoSummary);

        TextView size = new TextView(context);''')
    edit(DIALOG, '        Runnable preview = () -> {\n            int percent',
                 '        Runnable preview = () -> {\n'
                 '            boolean auto = autoTypography.isChecked();\n'
                 '            scale.setVisibility(auto ? View.GONE : View.VISIBLE);\n'
                 '            justify.setVisibility(auto ? View.GONE : View.VISIBLE);\n'
                 '            size.setVisibility(auto ? View.GONE : View.VISIBLE);\n'
                 '            int percent')
    edit(DIALOG, '            size.setText(percent == RawSPageText.DEFAULT',
                 '            size.setText(auto || percent == RawSPageText.DEFAULT')
    edit(DIALOG, '            sample.setTextSize(16f * percent / RawSPageText.DEFAULT);',
                 '            sample.setTextSize(auto ? 16f : 16f * percent / RawSPageText.DEFAULT);')
    edit(DIALOG, '            sample.setJustificationMode(justify.isChecked()',
                 '            sample.setJustificationMode(!auto && justify.isChecked()')
    edit(DIALOG, '        justify.setOnCheckedChangeListener((view, checked) -> preview.run());',
                 '        autoTypography.setOnCheckedChangeListener((view, checked) -> preview.run());\n'
                 '        justify.setOnCheckedChangeListener((view, checked) -> preview.run());')
    edit(DIALOG, '                    if (!RawSPageText.save(profile, percent, justify.isChecked())) {',
                 '                    if (!RawSPageText.save(\n'
                 '                            profile, percent, justify.isChecked(), autoTypography.isChecked())) {')

    row = '    <string name="raws_page_text_title">Webpage text</string>'
    edit(STRINGS, row, row + '\n'
         '    <string name="sandium_auto_typography_title">Sandium Auto Typography</string>\n'
         '    <string name="sandium_auto_typography_summary">Use 20 px for recognized article headlines and 16 px for article text without changing its alignment. Manual text controls apply when this is off.</string>')
    key = 'constexpr char kRawSPageTextPolicy[] = "sandium.page_text.policy_v2";'
    edit(CLIENT, key, key + '\nconstexpr char kSandiumAutoTypography[] = "sandium.page_text.auto_typography";\n'
                           'constexpr int kSandiumAutoTypographyPolicy = 100 | (1 << 9);')
    register = '  registry->RegisterIntegerPref(kRawSPageTextPolicy, 90 | (1 << 8));'
    edit(CLIENT, register, register + '\n  registry->RegisterBooleanPref(kSandiumAutoTypography, true);')
    edit(CLIENT, '    return prefs->GetInteger(kRawSPageTextPolicy);',
         '    if (prefs->GetBoolean(kSandiumAutoTypography))\n'
         '      return kSandiumAutoTypographyPolicy;\n'
         '    return prefs->GetInteger(kRawSPageTextPolicy);')

    for file in (PAGE, SETTINGS):
        edit(file, '(policy & ~511) == 0 && scale >= 75 && scale <= 150 && scale % 5 == 0',
             '(policy == (100 | (1 << 9)) ||\n'
             '           ((policy & ~511) == 0 && scale >= 75 && scale <= 150 && scale % 5 == 0))')
    flag = '  bool RawSPageTextJustify() const { return (raws_page_text_policy_ & 256) != 0; }'
    edit(SETTINGS, flag, flag + '\n  bool SandiumAutoTypography() const { return (raws_page_text_policy_ & 512) != 0; }')
    edit(DOCUMENT, '// the browser may supply only a bounded scale and a single justify bit.',
         '// the browser supplies either the manual text policy or Auto Typography.')
    edit(DOCUMENT, '                   settings->RawSPageTextJustify()) &&',
         '                   settings->RawSPageTextJustify() ||\n'
         '                   settings->SandiumAutoTypography()) &&')
    edit(DOCUMENT, '    if (settings->RawSPageTextScalePercent() != 100 &&',
         '    if (settings->SandiumAutoTypography() && GetFrame()->IsMainFrame()) {\n'
         '      css.Append(R"sandium(' + RULE + ')sandium");\n'
         '      css.Append(R"sandium(' + HEADLINE_RULE + ')sandium");\n'
         '    }\n'
         '    if (settings->RawSPageTextScalePercent() != 100 &&')
    for path, content in changes.items():
        path.write_bytes(content.encode("utf-8"))
    print("SANDIUM_AUTO_TYPOGRAPHY_STAGED", flush=True)

if __name__ == "__main__":
    stage(Path(sys.argv[1]))
