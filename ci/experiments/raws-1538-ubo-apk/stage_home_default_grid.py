"""Place the permanent Web Store shortcut and default sites in the native Home grid."""
from pathlib import Path

FACTORY = "chrome/browser/ntp_tiles/chrome_custom_links_manager_factory.cc"
MANAGER = "components/ntp_tiles/custom_links_manager_impl.cc"


def splice(s, before, after):
    if s.count(before) != 1:
        raise ValueError("Expected one exact Home grid anchor: " + before)
    return s.replace(before, after, 1)


def factory(s):
    return splice(s, '''    manager->InitializeStarterLinks(
        {{GURL("https://www.instagram.com/"), u"Instagram", false},
         {GURL("https://www.facebook.com/"), u"Facebook", false},
         {GURL("https://x.com/"), u"X", false}});''', '''    manager->InitializeStarterLinks(
        {{GURL("https://www.facebook.com/"), u"Facebook", false},
         {GURL("https://www.instagram.com/"), u"Instagram", false},
         {GURL("https://x.com/"), u"X", false},
         {GURL("https://chromewebstore.google.com/category/extensions"),
          u"Chrome Extensions", false}});''')


def manager(s):
    s = splice(s, "namespace ntp_tiles {\n", """namespace ntp_tiles {
namespace {
constexpr char kSandiumStarterGridV2[] = "raws.home.starter_grid_v2_applied";

// Match known root aliases only, never a user's deep link to a profile or post.
bool SameSandiumStarterShortcut(const GURL& saved, const GURL& starter) {
  if (saved == starter) {
    return true;
  }
  if (!saved.SchemeIsHTTPOrHTTPS() || saved.has_username() ||
      saved.has_password() || saved.has_port() || saved.has_query() ||
      saved.has_ref() || saved.path() != "/") {
    return false;
  }
  if (starter.host() == "www.facebook.com") {
    return saved.host() == "facebook.com" || saved.host() == "www.facebook.com" ||
           saved.host() == "m.facebook.com";
  }
  if (starter.host() == "www.instagram.com") {
    return saved.host() == "instagram.com" || saved.host() == "www.instagram.com";
  }
  if (starter.host() == "x.com") {
    return saved.host() == "x.com" || saved.host() == "www.x.com" ||
           saved.host() == "twitter.com" || saved.host() == "www.twitter.com";
  }
  return false;
}
}  // namespace
""")
    start=s.index("bool CustomLinksManagerImpl::InitializeStarterLinks(")
    end=s.index("bool CustomLinksManagerImpl::Initialize(const NTPTilesVector&", start)
    s=s[:start]+"""bool CustomLinksManagerImpl::InitializeStarterLinks(std::vector<Link> links) {
  if (custom_links_initialized_pref_ != prefs::kCustomLinksInitializedMobile ||
      prefs_->GetBoolean(kSandiumStarterGridV2) || links.empty() ||
      links.size() > max_links_) {
    return false;
  }
  const bool initialized = IsInitialized();
  if ((!initialized &&
       (prefs_->FindPreference(custom_links_initialized_pref_)->HasUserSetting() ||
        prefs_->FindPreference(store_.list_pref_name())->HasUserSetting())) ||
      (initialized && current_links_.empty())) {
    // An explicitly reset or emptied grid is not a new profile.
    prefs_->SetBoolean(kSandiumStarterGridV2, true);
    return false;
  }

  if (initialized) {
    // Apply the new row once; preserve titles/URLs of matching user pins,
    // all custom links, and the relative order of links outside the new row.
    std::vector<Link> remaining = current_links_;
    std::vector<Link> merged;
    size_t free_slots = remaining.size() < max_links_ ? max_links_ - remaining.size() : 0;
    for (const auto& starter : links) {
      auto existing = std::find_if(remaining.begin(), remaining.end(), [&](const Link& link) {
        return SameSandiumStarterShortcut(link.url, starter.url);
      });
      if (existing != remaining.end()) {
        merged.push_back(*existing);
        merged.back().is_most_visited = false;
        remaining.erase(existing);
      } else if (free_slots > 0) {
        merged.push_back(starter);
        --free_slots;
      }
    }
    merged.insert(merged.end(), remaining.begin(), remaining.end());
    current_links_ = std::move(merged);
  } else {
    current_links_ = std::move(links);
    base::AutoReset<bool> auto_reset(&updating_preferences_, true);
    prefs_->SetBoolean(custom_links_initialized_pref_, true);
  }
  previous_links_.reset();
  StoreLinks();
  prefs_->SetBoolean(kSandiumStarterGridV2, true);
  return true;
}

"""+s[end:]
    return splice(s, "  CustomLinksStore::RegisterProfilePrefs(user_prefs);",
        "  user_prefs->RegisterBooleanPref(kSandiumStarterGridV2, false);\n"
        "  CustomLinksStore::RegisterProfilePrefs(user_prefs);")


def stage(root):
    pending = []
    for name, transform in ((FACTORY, factory), (MANAGER, manager)):
        path = Path(root) / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Unexpected Home grid owner: " + name)
        pending.append((path, transform(path.read_text())))
    for path, result in pending:
        path.write_text(result)
