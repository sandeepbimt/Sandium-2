"""Seed defaults at the actual Android native Home owner; preserve existing grids."""
from pathlib import Path

F = "chrome/browser/ntp_tiles/"
C = "components/ntp_tiles/custom_links_manager_impl.cc"
B = "chrome/browser/android/ntp/most_visited_sites_bridge.cc"
M = F + "chrome_most_visited_sites_factory"
L = F + "chrome_custom_links_manager_factory"


def splice(text, before, after):
    if text.count(before) != 1:
        raise ValueError("Expected one exact native Home anchor: " + before)
    return text.replace(before, after, 1)


def declaration(text):
    return splice(text, "      Profile* profile);",
                  "      Profile* profile, bool raws_native_home = false);")


def most_visited_factory(text):
    text = splice(text, "ChromeMostVisitedSitesFactory::NewForProfile(Profile* profile) {",
                  "ChromeMostVisitedSitesFactory::NewForProfile(Profile* profile,\n"
                  "                                          bool raws_native_home) {")
    return splice(text, "ChromeCustomLinksManagerFactory::NewForProfile(profile),",
                  "ChromeCustomLinksManagerFactory::NewForProfile(profile, raws_native_home),")


def bridge(text):
    return splice(text, "    : most_visited_(ChromeMostVisitedSitesFactory::NewForProfile(profile)),",
                  "    : most_visited_(ChromeMostVisitedSitesFactory::NewForProfile(\n"
                  "          profile, IsRawSManualShortcutProfile(profile))),")


def factory(text):
    text = splice(text, "ChromeCustomLinksManagerFactory::NewForProfile(Profile* profile) {",
                  "ChromeCustomLinksManagerFactory::NewForProfile(Profile* profile,\n"
                  "                                               bool raws_native_home) {")
    text = splice(text,
                  "  if (base::FeatureList::IsEnabled(chrome::android::kUseWebUiNtpAndroid)) {",
                  "  if (!raws_native_home &&\n"
                  "      base::FeatureList::IsEnabled(chrome::android::kUseWebUiNtpAndroid)) {")
    return splice(text, '''  if (scope == ntp_tiles::CustomLinksScope::kMobile && max_links == 200 &&
      !profile->IsOffTheRecord()) {
    manager->InitializeStarterLinks(
        {{GURL("https://www.instagram.com/"), u"Instagram", false},
         {GURL("https://www.facebook.com/"), u"Facebook", false},
         {GURL("https://x.com/"), u"X", false}});''', '''  if (raws_native_home && scope == ntp_tiles::CustomLinksScope::kMobile &&
      max_links == 200 && !profile->IsOffTheRecord()) {
    manager->InitializeStarterLinks(
        {{GURL("https://www.facebook.com/"), u"Facebook", false},
         {GURL("https://www.instagram.com/"), u"Instagram", false},
         {GURL("https://x.com/"), u"X", false},
         {GURL("https://chromewebstore.google.com/category/extensions"),
          u"Chrome Extensions", false}});''')


def manager(text):
    text = splice(text, "namespace ntp_tiles {\n", '''namespace ntp_tiles {
namespace {
constexpr char kSandiumStarterGridV2[] = "raws.home.starter_grid_v2_applied";
}  // namespace
''')
    text = splice(text, '''          base::FeatureList::IsEnabled(ntp_features::kNtpShortcutsRedesign)
              ? ntp_features::GetMaxShortcutsInExpandedState()''',
        '''          (options.scope != CustomLinksScope::kMobile || options.max_links != 200) &&
                  base::FeatureList::IsEnabled(ntp_features::kNtpShortcutsRedesign)
              ? ntp_features::GetMaxShortcutsInExpandedState()''')
    start = text.index("bool CustomLinksManagerImpl::InitializeStarterLinks(")
    end = text.index("bool CustomLinksManagerImpl::Initialize(const NTPTilesVector&", start)
    text = text[:start] + '''bool CustomLinksManagerImpl::InitializeStarterLinks(std::vector<Link> links) {
  if (custom_links_initialized_pref_ != prefs::kCustomLinksInitializedMobile ||
      links.empty() || links.size() > max_links_ || !current_links_.empty()) {
    return false;
  }
  const bool initialized = IsInitialized();
  // A stored list, even an empty one, belongs to the user. An explicit false
  // without a list is the existing Reset/Undo-first-add shape; leave it alone.
  if (prefs_->FindPreference(store_.list_pref_name())->HasUserSetting() ||
      (!initialized &&
       prefs_->FindPreference(custom_links_initialized_pref_)->HasUserSetting())) {
    return false;
  }
  // A legacy marker is not evidence that tiles were saved: older code
  // could set it without persisting the row. An absent list is recoverable,
  // including a profile with only a true initialization flag.
  current_links_ = std::move(links);
  previous_links_.reset();
  StoreLinks();
  {
    base::AutoReset<bool> auto_reset(&updating_preferences_, true);
    prefs_->SetBoolean(custom_links_initialized_pref_, true);
  }
  prefs_->SetBoolean(kSandiumStarterGridV2, true);
  return true;
}

''' + text[end:]
    return splice(text, "  CustomLinksStore::RegisterProfilePrefs(user_prefs);",
                  "  user_prefs->RegisterBooleanPref(kSandiumStarterGridV2, false);\n"
                  "  CustomLinksStore::RegisterProfilePrefs(user_prefs);")


def stage(root):
    edits = ((L + ".cc", factory), (L + ".h", declaration),
             (M + ".cc", most_visited_factory), (M + ".h", declaration),
             (B, bridge), (C, manager))
    pending = []
    for name, transform in edits:
        path = Path(root) / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Unexpected native Home owner: " + name)
        pending.append((path, transform(path.read_text())))
    for path, changed in pending:
        path.write_text(changed)
